"""Lo pesado corre por detrás, y la pantalla pregunta cómo va.

23-10-2026. Yesid subió la hoja de trabajo del 22-10 (11.239 renglones) y
recibió otra vez «error 524»: el túnel de Cloudflare corta a los 100 s, y en el
PC de cartera el trabajo pasó de ese tiempo, aunque en el contenedor tarda 19,5 s.
Ahora, con la cabecera `X-Por-Detras: 1`, el motor contesta «empecé» al
instante y la respuesta se baja después, tal cual la habría dado la ruta.

Estas pruebas usan una base SQLite en disco (como la del PC): con la base en
memoria de las demás pruebas, el trabajo y la pantalla comparten una sola
conexión y se deshacen el uno al otro lo que guardan.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.por_detras import PorDetras
from app.database import Base, get_db, registrar_pragmas_sqlite
from app.main import app
from app.models.db import UsuarioRecord
from app.services import por_detras as registro
from tests.test_services.test_la_hoja_de_trabajo_del_22_10 import _hoja, _renglon

PAGINA = Path(__file__).resolve().parents[2] / "static" / "index.html"

HOJA = _hoja(
    _renglon(1, "HUS0000100001", "OBS A", "SERV A", 1000),
    _renglon(2, "HUS0000100002", "OBS B", "SERV B", 2000),
)


def _token(correo: str) -> dict:
    cfg = get_settings()
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": correo}, cfg.secret_key, algorithm=cfg.algorithm)
    }


YESID = _token("aud@hus.gov.co")
OTRO = _token("otro@hus.gov.co")
TERCERO = _token("tercero@hus.gov.co")
CUARTO = _token("cuarto@hus.gov.co")
POR_DETRAS = {"X-Por-Detras": "1"}


@pytest.fixture
def cliente(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    s = Sesion()
    s.add_all(
        [
            UsuarioRecord(email="aud@hus.gov.co", rol="COORDINADOR", activo=1),
            UsuarioRecord(email="otro@hus.gov.co", rol="COORDINADOR", activo=1),
            UsuarioRecord(email="tercero@hus.gov.co", rol="AUDITOR", activo=1),
            UsuarioRecord(email="cuarto@hus.gov.co", rol="SUPER_ADMIN", activo=1),
            # Los que la ruta rechaza: tampoco pueden ir por detrás.
            UsuarioRecord(email="inactivo@hus.gov.co", rol="COORDINADOR", activo=0),
            UsuarioRecord(
                email="temporal@hus.gov.co", rol="COORDINADOR", activo=1, must_change_password=1
            ),
            UsuarioRecord(email="consulta@hus.gov.co", rol="VIEWER", activo=1),
        ]
    )
    s.commit()
    s.close()

    def _db():
        d = Sesion()
        try:
            yield d
        finally:
            d.close()

    registro.reiniciar_para_pruebas()
    app.dependency_overrides[get_db] = _db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        registro.reiniciar_para_pruebas()
        eng.dispose()


def _esperar(cliente, trabajo_id: str, cabeceras=YESID, tope: float = 60) -> dict:
    fin = time.monotonic() + tope
    while time.monotonic() < fin:
        e = cliente.get(f"/por-detras/{trabajo_id}", headers=cabeceras)
        assert e.status_code == 200, e.text
        if e.json()["estado"] == "listo":
            return e.json()
        time.sleep(0.05)
    raise AssertionError("el trabajo no terminó")


def _por_detras(cliente, ruta: str, metodo: str = "post", **kwargs):
    r = getattr(cliente, metodo)(ruta, headers={**YESID, **POR_DETRAS}, **kwargs)
    assert r.status_code == 202, r.text
    trabajo_id = r.headers["x-trabajo-id"]
    assert r.json() == {"trabajo_id": trabajo_id, "estado": "en_curso"}
    _esperar(cliente, trabajo_id)
    return cliente.get(f"/por-detras/{trabajo_id}/respuesta", headers=YESID), trabajo_id


class TestLaRespuestaEsLaDeSiempre:
    def test_abrir_la_mesa(self, cliente):
        r, _ = _por_detras(
            cliente,
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        assert r.status_code == 201, r.text
        mesa = r.json()
        assert [x["factura"] for x in mesa["lineas"]] == ["HUS0000100001", "HUS0000100002"]
        # La mesa quedó guardada: se retoma como cualquier otra.
        assert cliente.get(f"/conciliaciones/mesa/{mesa['id']}", headers=YESID).status_code == 200

    def test_el_acta_en_excel_con_su_nombre_y_su_parte(self, cliente):
        directo = cliente.post(
            "/conciliaciones/acta-excel/armar",
            headers=YESID,
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        r, _ = _por_detras(
            cliente,
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        assert r.status_code == directo.status_code == 200
        for cabecera in ("content-type", "content-disposition", "x-acta-parte"):
            assert r.headers[cabecera] == directo.headers[cabecera]
        assert r.content[:2] == b"PK"  # un .xlsx de verdad

    def test_un_error_llega_con_su_mensaje(self, cliente):
        r, _ = _por_detras(
            cliente,
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("hoja.xlsx", b"esto no es un Excel")},
        )
        assert r.status_code == 400
        # 24-10-2026: el aviso de un archivo que no es .xlsx dejó de ser «No se
        # pudo leer el archivo: File is not a zip file» y dice qué hacer (ver
        # test_mensajes_tecnicos_en_claro.py). Lo que se prueba acá no cambia:
        # que el mensaje de la ruta llegue completo por detrás.
        assert "«hoja.xlsx» no se puede abrir como Excel" in r.json()["detail"]

    def test_ver_que_sale(self, cliente):
        r, _ = _por_detras(
            cliente,
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"solo_revisar": "true"},
        )
        assert r.status_code == 200
        assert r.json()["lineas"] == 2


class TestLasDescargasDeLaMesa:
    """Revisión del 23-10: el acta de la mesa grande tardó 14-16 s y la
    optimizada 29-36 s en el contenedor; en el PC también pasarían de 100."""

    @pytest.mark.parametrize("archivo", ["acta.xlsx", "acta-optimizada.xlsx"])
    def test_bajan_igual_que_directo(self, cliente, archivo):
        mesa = cliente.post(
            "/conciliaciones/mesa/abrir",
            headers=YESID,
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        ).json()
        ruta = f"/conciliaciones/mesa/{mesa['id']}/{archivo}"
        directo = cliente.get(ruta, headers=YESID)
        r, _ = _por_detras(cliente, ruta, metodo="get")
        assert r.status_code == directo.status_code == 200
        assert r.headers["content-disposition"] == directo.headers["content-disposition"]
        assert r.content[:2] == b"PK"

    def test_una_mesa_que_no_existe_da_su_404(self, cliente):
        r, _ = _por_detras(cliente, "/conciliaciones/mesa/999/acta.xlsx", metodo="get")
        assert r.status_code == 404

    def test_la_respuesta_trae_la_marca_del_motor(self, cliente):
        """Revisión del 23-10: un 503 de la ruta («falta el modelo del acta»)
        se confundía con una caída del túnel. La bajada lleva una marca que
        las páginas de error del túnel no traen."""
        r, _ = _por_detras(cliente, "/conciliaciones/mesa/999/acta.xlsx", metodo="get")
        assert r.headers["x-por-detras-respuesta"] == "1"

    def test_la_misma_descarga_se_engancha_a_la_que_ya_corre(self, cliente, monkeypatch):
        """Revisión del 23-10: si la persona recargaba la página y volvía a
        pulsar, recibía «ya tiene un trabajo corriendo» hasta que terminara uno
        que ya no podía bajar. Ahora la misma descarga se engancha a la que
        sigue corriendo; un botón distinto sí recibe el 409."""
        from app.services import mesa_conciliacion as svc_mesa

        mesa = cliente.post(
            "/conciliaciones/mesa/abrir",
            headers=YESID,
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        ).json()
        soltar = threading.Event()
        original = svc_mesa.a_excel

        def lento(*a, **k):
            soltar.wait(30)
            return original(*a, **k)

        monkeypatch.setattr(svc_mesa, "a_excel", lento)
        ruta = f"/conciliaciones/mesa/{mesa['id']}/acta.xlsx"
        try:
            uno = cliente.get(ruta, headers={**YESID, **POR_DETRAS})
            otra_vez = cliente.get(ruta, headers={**YESID, **POR_DETRAS})
            assert uno.status_code == otra_vez.status_code == 202
            assert otra_vez.json()["trabajo_id"] == uno.json()["trabajo_id"]
            assert registro.en_curso() == 1
            distinto = cliente.post(
                "/conciliaciones/acta-excel/armar",
                headers={**YESID, **POR_DETRAS},
                files={"facturas": ("h.xlsx", HOJA)},
            )
            assert distinto.status_code == 409
        finally:
            soltar.set()
        _esperar(cliente, uno.json()["trabajo_id"])


class TestSeGuardaComprimida:
    """Revisión del 23-10: comprimir la mesa de 41 MB al bajarla frenaba el
    hilo que atiende a todos. Se comprime en el hilo del trabajo."""

    def test_la_mesa_se_guarda_comprimida_y_baja_igual(self, cliente):
        r, trabajo_id = _por_detras(
            cliente,
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        guardado = registro.consultar(trabajo_id, "aud@hus.gov.co")
        assert guardado.cuerpo[:2] == b"\x1f\x8b"  # gzip
        assert r.headers["content-encoding"] == "gzip"
        assert len(r.json()["lineas"]) == 2
        # Quien no entiende gzip la recibe sin comprimir.
        plano = cliente.get(
            f"/por-detras/{trabajo_id}/respuesta", headers={**YESID, "Accept-Encoding": "identity"}
        )
        assert "content-encoding" not in plano.headers
        assert json.loads(plano.content)["lineas"] == r.json()["lineas"]

    def test_lo_pequeno_o_ya_comprimido_no_se_toca(self):
        from app.core.por_detras import comprimir_si_conviene

        acepta = {"headers": [(b"accept-encoding", b"gzip, deflate")]}
        assert comprimir_si_conviene(acepta, [], b"{}") == ([], b"{}")
        ya = [(b"content-encoding", b"br")]
        assert comprimir_si_conviene(acepta, ya, b"x" * 5000) == (ya, b"x" * 5000)
        no_acepta = {"headers": []}
        assert comprimir_si_conviene(no_acepta, [], b"x" * 5000) == ([], b"x" * 5000)


class TestSoloParaQuienLoPidio:
    def test_otro_usuario_no_lo_ve(self, cliente):
        _, trabajo_id = _por_detras(
            cliente, "/conciliaciones/acta-excel/armar", files={"facturas": ("h.xlsx", HOJA)}
        )
        assert cliente.get(f"/por-detras/{trabajo_id}", headers=OTRO).status_code == 404
        assert cliente.get(f"/por-detras/{trabajo_id}/respuesta", headers=OTRO).status_code == 404

    def test_sin_sesion_no_se_consulta(self, cliente):
        _, trabajo_id = _por_detras(
            cliente, "/conciliaciones/acta-excel/armar", files={"facturas": ("h.xlsx", HOJA)}
        )
        assert cliente.get(f"/por-detras/{trabajo_id}").status_code == 401

    def test_un_trabajo_que_no_existe_lo_explica(self, cliente):
        r = cliente.get("/por-detras/no-existe", headers=YESID)
        assert r.status_code == 404
        assert "se haya reiniciado" in r.json()["detail"]


class TestLoDemasPasaDerecho:
    def test_sin_la_cabecera_es_como_siempre(self, cliente):
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            headers=YESID,
            files={"facturas": ("h.xlsx", HOJA)},
            data={"solo_revisar": "true"},
        )
        assert r.status_code == 200 and r.json()["lineas"] == 2

    def test_sin_sesion_contesta_la_ruta(self, cliente):
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            headers=POR_DETRAS,
            files={"facturas": ("h.xlsx", HOJA)},
        )
        assert r.status_code == 401
        assert registro.en_curso() == 0

    @pytest.mark.parametrize(
        "correo, estado",
        [
            ("nadie@hus.gov.co", 401),  # no existe
            ("inactivo@hus.gov.co", 401),  # cuenta desactivada
            ("temporal@hus.gov.co", 428),  # no ha cambiado la clave inicial
            ("consulta@hus.gov.co", 403),  # sin el rol
        ],
    )
    def test_quien_la_ruta_rechaza_no_va_por_detras(self, cliente, correo, estado):
        """Revisión del 23-10: con un token bien firmado de una cuenta que la
        ruta rechaza, la capa guardaba el envío en memoria y ocupaba un cupo.
        Ahora pasa derecho y la ruta contesta lo de siempre."""
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            headers={**_token(correo), **POR_DETRAS},
            files={"facturas": ("h.xlsx", HOJA)},
        )
        assert r.status_code == estado
        assert "x-trabajo-id" not in r.headers
        assert registro.en_curso() == 0

    def test_una_ruta_que_no_es_pesada_no_va_por_detras(self, cliente):
        r = cliente.get("/conciliaciones/mesa", headers={**YESID, **POR_DETRAS})
        assert r.status_code == 200 and isinstance(r.json(), list)


class TestMientrasCorre:
    def test_la_ocupacion_lo_cuenta_y_hay_topes(self, cliente, monkeypatch):
        """Mientras corre, el autodespliegue ve al motor ocupado (si se
        reiniciara, el trabajo se perdería). No se aceptan más de MAX_EN_CURSO
        a la vez (en Python los hilos no se reparten los núcleos), ni más de
        uno por persona: un doble clic abría la mesa dos veces."""
        from app.services import acta_conciliacion_armar as armador

        soltar = threading.Event()
        original = armador.preparar_un_archivo

        def lento(*a, **k):
            soltar.wait(30)
            return original(*a, **k)

        monkeypatch.setattr(armador, "preparar_un_archivo", lento)
        quienes = [YESID, OTRO, TERCERO]
        ids = []
        try:
            for quien in quienes:
                inicio = time.monotonic()
                r = cliente.post(
                    "/conciliaciones/acta-excel/armar",
                    headers={**quien, **POR_DETRAS},
                    files={"facturas": ("h.xlsx", HOJA)},
                    data={"solo_revisar": "true"},
                )
                # El trabajo está detenido, y aun así la petición contesta al
                # instante: ninguna conexión espera lo que tarda el trabajo, y
                # el túnel no tiene qué cortar a los 100 s.
                assert time.monotonic() - inicio < 5
                assert r.status_code == 202
                ids.append(r.json()["trabajo_id"])
            o = cliente.get("/sistema/ocupacion").json()
            assert o["trabajos_por_detras_en_curso"] == registro.MAX_EN_CURSO
            assert o["hay_gente_trabajando"] is True
            assert o["analisis_en_curso"] >= registro.MAX_EN_CURSO
            e = cliente.get(f"/por-detras/{ids[0]}", headers=YESID).json()
            assert e["estado"] == "en_curso"
            r = cliente.get(f"/por-detras/{ids[0]}/respuesta", headers=YESID)
            assert r.status_code == 409
            # La misma persona otra vez: 409, con lo que lleva el suyo.
            otra_vez = cliente.post(
                "/conciliaciones/acta-excel/armar",
                headers={**YESID, **POR_DETRAS},
                files={"facturas": ("h.xlsx", HOJA)},
            )
            assert otra_vez.status_code == 409
            assert "Usted ya tiene un trabajo pesado corriendo" in otra_vez.json()["detail"]
            # Otra persona, con los tres cupos ocupados: 503.
            otro = cliente.post(
                "/conciliaciones/acta-excel/armar",
                headers={**CUARTO, **POR_DETRAS},
                files={"facturas": ("h.xlsx", HOJA)},
            )
            assert otro.status_code == 503
            assert "trabajos pesados" in otro.json()["detail"]
        finally:
            soltar.set()
        for trabajo_id, quien in zip(ids, quienes):
            _esperar(cliente, trabajo_id, cabeceras=quien)
        assert cliente.get("/sistema/ocupacion").json()["trabajos_por_detras_en_curso"] == 0

    def test_diagnostico_lo_cuenta_una_vez_con_lo_que_tardo(self, cliente):
        """Revisión del 23-10: el cronómetro anotaba el «empecé» y el trabajo
        anotaba lo que tardó: «Diagnóstico» contaba dos veces cada uno."""
        from app.services import tiempos_peticiones

        tiempos_peticiones.reiniciar()
        _por_detras(
            cliente,
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("h.xlsx", HOJA)},
            data={"solo_revisar": "true"},
        )
        filas = [
            f
            for f in tiempos_peticiones.resumen(100)["por_pantalla"]
            if "acta-excel/armar" in f["ruta"]
        ]
        assert [f["veces"] for f in filas] == [1]
        # Y las preguntas de la pantalla quedan en una sola fila por ruta.
        por_detras = [
            f["ruta"]
            for f in tiempos_peticiones.resumen(100)["por_pantalla"]
            if "por-detras" in f["ruta"]
        ]
        assert all("{id}" in ruta for ruta in por_detras), por_detras


def test_si_la_subida_se_corta_se_contesta_igual():
    """Revisión del 23-10: si la pantalla se iba a mitad de la subida, la capa
    no contestaba y las capas de afuera lo anotaban como una falla del motor
    («No response returned», un 500 en Diagnóstico)."""
    import asyncio

    from app.core import por_detras as capa

    enviado = []

    async def receive():
        return {"type": "http.disconnect"}

    async def send(m):
        enviado.append(m)

    async def ruta(scope, rcv, snd):  # pragma: no cover - no debe llegar
        raise AssertionError("no debía pasar a la ruta")

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/conciliaciones/mesa/abrir",
        "headers": [(b"x-por-detras", b"1"), (b"content-length", b"1000000")],
    }
    original = capa.usuario_que_puede
    capa.usuario_que_puede = lambda s: "aud@hus.gov.co"
    registro.reiniciar_para_pruebas()
    try:
        asyncio.run(capa.PorDetras(ruta)(scope, receive, send))
    finally:
        capa.usuario_que_puede = original
    assert enviado[0]["type"] == "http.response.start" and enviado[0]["status"] == 400
    assert registro.en_curso() == 0


class TestElRegistro:
    def test_lo_viejo_se_olvida_aunque_no_llegue_otro(self, monkeypatch):
        """Revisión del 23-10: la limpieza solo corría al empezar otro trabajo,
        y lo de hace horas seguía en memoria."""
        registro.reiniciar_para_pruebas()
        t = registro.nuevo("a@b", "POST", "/x")
        registro.terminar(t.id, 200, [], b"{}")
        assert registro.consultar(t.id, "a@b") is not None
        reloj = time.monotonic() + registro.SEGUNDOS_GUARDADA + 1
        monkeypatch.setattr(registro.time, "monotonic", lambda: reloj)
        assert registro.consultar(t.id, "a@b") is None
        registro.reiniciar_para_pruebas()

    def test_con_el_tope_de_memoria_se_van_las_respuestas_mas_viejas(self, monkeypatch):
        registro.reiniciar_para_pruebas()
        monkeypatch.setattr(registro, "MAX_BYTES_GUARDADOS", 10)
        viejo = registro.nuevo("a@b", "POST", "/x")
        registro.terminar(viejo.id, 200, [], b"123456")
        nuevo = registro.nuevo("a@b", "POST", "/x")
        corriendo = registro.nuevo("c@d", "POST", "/x")
        registro.terminar(nuevo.id, 200, [], b"123456")
        assert registro.consultar(viejo.id, "a@b") is None
        assert registro.consultar(nuevo.id, "a@b") is not None
        assert registro.consultar(corriendo.id, "c@d") is not None  # lo que corre no se toca
        registro.reiniciar_para_pruebas()

    def test_uno_por_persona(self):
        registro.reiniciar_para_pruebas()
        t = registro.nuevo("a@b", "POST", "/x")
        with pytest.raises(registro.Ocupado) as e:
            registro.puede_empezar("a@b")
        assert e.value.status == 409
        registro.puede_empezar("c@d")  # otra persona sí
        registro.terminar(t.id, 200, [], b"{}")
        registro.puede_empezar("a@b")  # ya terminó el suyo
        registro.reiniciar_para_pruebas()

    def test_la_clave_encuentra_el_mismo_pedido(self):
        """18-12-2026 (Fase 7 del agente): el pedido con la misma clave, de la misma persona
        y por la misma ruta, siga corriendo o ya haya terminado. Nada para otra persona,
        otra ruta, otra clave o sin clave."""
        registro.reiniciar_para_pruebas()
        ruta = "/agente/bandeja/siguiente"
        t = registro.nuevo("a@b", "POST", ruta, clave="clave-0001")
        assert registro.el_de_la_clave("a@b", "POST", ruta, "clave-0001") is t
        assert registro.el_de_la_clave("c@d", "POST", ruta, "clave-0001") is None
        assert (
            registro.el_de_la_clave("a@b", "POST", "/agente/glosas/1/analizar", "clave-0001")
            is None
        )
        assert registro.el_de_la_clave("a@b", "POST", ruta, "clave-0002") is None
        assert registro.el_de_la_clave("a@b", "POST", ruta, None) is None
        registro.terminar(t.id, 200, [], b"{}")
        assert registro.el_de_la_clave("a@b", "POST", ruta, "clave-0001") is t
        assert registro.nuevo("a@b", "POST", ruta).clave is None
        registro.reiniciar_para_pruebas()


def test_la_capa_va_pegada_a_las_rutas():
    """Declarada primero: Starlette la deja como la más cercana a las rutas.
    Así el trabajo de atrás va directo a la ruta y no se comprime dos veces."""
    assert app.user_middleware[-1].cls is PorDetras


# ── La pantalla: corre con Node la función de verdad ──────────────────────

_STUBS = r"""
var TOKEN = 't';
function authH(){ return {'Authorization': 'Bearer ' + TOKEN}; }
var LLAMADAS = [];
function respuesta(status, cuerpo, cabeceras){
  return new Response(JSON.stringify(cuerpo), {status: status, headers: cabeceras || {}});
}
var AVISOS = [];
function toast(titulo, msg){ AVISOS.push(titulo); }
"""


def _funcion(texto: str, nombre: str) -> str:
    i = texto.index(f"function {nombre}(")
    if texto[i - 6 : i] == "async ":
        i -= 6
    return texto[i : texto.index("\n}\n", i) + 3]


def _correr(guion_fetch: str, cuerpo: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    t = PAGINA.read_text(encoding="utf-8")
    i = t.index("var POR_DETRAS_CADA_MS")
    variables = t[i : t.index("\n\n", t.index("var POR_DETRAS_PUDO_SEGUIR"))]
    guion = (
        _STUBS
        + variables
        + "\nPOR_DETRAS_CADA_MS = 0;\n"
        + "".join(
            _funcion(t, n)
            for n in (
                "_servidorNoDisponible",
                "porDetrasAviso",
                "fetchPorDetras",
                "_fetchPorDetras",
                "porDetrasTexto",
            )
        )
        + guion_fetch
        + "\n(async function(){ var RESULTADO;\n"
        + cuerpo
        + "\nconsole.log(JSON.stringify(RESULTADO)); })().catch(function(e){ console.error(e); process.exit(1); });"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# Un motor de mentiras: «empecé», dos veces «en curso», «listo» y la mesa.
_MOTOR = r"""
var VUELTAS = 0;
async function fetch(url, o){
  LLAMADAS.push([url, (o && o.headers) || {}]);
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {trabajo_id: 'abc'}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc'){
    VUELTAS++;
    return respuesta(200, {estado: VUELTAS < 3 ? 'en_curso' : 'listo', segundos: VUELTAS * 40});
  }
  if(url === '/por-detras/abc/respuesta') return respuesta(201, {id: 7, lineas: [1, 2]});
  throw new Error('no esperada: ' + url);
}
"""


class TestLaPantalla:
    def test_pregunta_hasta_que_termina_y_entrega_la_respuesta(self):
        r = _correr(
            _MOTOR,
            """
var avances = [];
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()},
  function(s){ avances.push(s); });
RESULTADO = {status: resp.status, cuerpo: await resp.json(), avances: avances, llamadas: LLAMADAS};
""",
        )
        assert r["status"] == 201 and r["cuerpo"] == {"id": 7, "lineas": [1, 2]}
        assert r["avances"] == [40, 80, 120]
        primera = r["llamadas"][0]
        assert primera[1] == {"Authorization": "Bearer t", "X-Por-Detras": "1"}
        assert [u for u, _ in r["llamadas"][1:]] == [
            "/por-detras/abc",
            "/por-detras/abc",
            "/por-detras/abc",
            "/por-detras/abc/respuesta",
        ]

    def test_si_el_motor_no_lo_hace_por_detras_es_lo_de_siempre(self):
        r = _correr(
            r"""
async function fetch(url, o){ LLAMADAS.push(url); return respuesta(422, {detail: 'falta la factura'}); }
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {status: resp.status, cuerpo: await resp.json(), llamadas: LLAMADAS};
""",
        )
        assert r == {
            "status": 422,
            "cuerpo": {"detail": "falta la factura"},
            "llamadas": ["/conciliaciones/mesa/abrir"],
        }

    def test_un_tropiezo_de_la_red_no_lo_tumba(self):
        """El túnel se reinicia o la red se cae un momento: el trabajo sigue en
        el motor, y la pantalla sigue preguntando."""
        r = _correr(
            r"""
var VUELTAS = 0;
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc'){
    VUELTAS++;
    if(VUELTAS === 1) throw new TypeError('Failed to fetch');
    if(VUELTAS === 2) return respuesta(524, {});
    return respuesta(200, {estado: 'listo', segundos: 130});
  }
  return respuesta(201, {id: 7});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = resp.status;
""",
        )
        assert r == 201

    def test_si_el_motor_se_reinicio_lo_dice(self):
        r = _correr(
            r"""
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  return respuesta(404, {detail: 'Ese trabajo ya no está en el motor.'});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {status: resp.status, cuerpo: await resp.json()};
""",
        )
        assert r == {"status": 404, "cuerpo": {"detail": "Ese trabajo ya no está en el motor."}}

    def test_un_doble_clic_no_lanza_dos_trabajos(self):
        r = _correr(
            _MOTOR,
            """
var primero = fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
var segundo = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
var uno = await primero;
var tercero = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {segundo: segundo.status, detalle: (await segundo.json()).detail, primero: uno.status, avisos: AVISOS,
             tercero: tercero.status, arranques: LLAMADAS.filter(function(l){ return l[0] === '/conciliaciones/mesa/abrir'; }).length};
""",
        )
        assert r["segundo"] == 409 and "Ya hay un trabajo pesado corriendo" in r["detalle"]
        assert "Este pedido no se hizo" in r["detalle"]
        assert r["primero"] == 201
        assert r["tercero"] == 201  # terminado el primero, se puede otra vez
        # El rechazo sale también en un aviso aparte: la línea de estado la
        # reescribe el trabajo que sigue corriendo.
        assert r["avisos"] == ["Espere a que termine el otro trabajo"]
        assert r["arranques"] == 2

    def test_un_tropiezo_al_bajar_el_resultado_no_lo_pierde(self):
        """Revisión del 23-10: un solo 502/524 del túnel al bajar el resultado
        se tomaba como error, y al repetir «Abrir mesa» quedaba duplicada."""
        r = _correr(
            r"""
var BAJADAS = 0;
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc') return respuesta(200, {estado: 'listo', segundos: 30});
  BAJADAS++;
  if(BAJADAS === 1) return respuesta(524, {});
  if(BAJADAS === 2) throw new TypeError('Failed to fetch');
  return respuesta(201, {id: 7});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {status: resp.status, bajadas: BAJADAS};
""",
        )
        assert r == {"status": 201, "bajadas": 3}

    def test_si_no_se_puede_bajar_dice_que_si_termino(self):
        r = _correr(
            r"""
POR_DETRAS_SIN_RED_MS = -1;   // se rinde a la primera
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc') return respuesta(200, {estado: 'listo', segundos: 30});
  return respuesta(502, {});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {ok: resp.ok, detalle: (await resp.json()).detail};
""",
        )
        assert r["ok"] is False
        assert "terminó en el motor" in r["detalle"] and "no la abra otra vez" in r["detalle"]

    def test_sin_conexion_avisa_y_al_rendirse_dice_que_pudo_seguir(self):
        r = _correr(
            r"""
POR_DETRAS_SIN_RED_MS = -1;
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  throw new TypeError('Failed to fetch');
}
""",
            """
var avisos = [];
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()},
  function(s, sinRed){ avisos.push(porDetrasTexto('Armando la mesa…', s, sinRed)); });
RESULTADO = {detalle: (await resp.json()).detail, avisos: avisos};
""",
        )
        assert "Se perdió la conexión" in r["detalle"] and "Retomar una mesa" in r["detalle"]
        assert r["avisos"] and "Sin conexión con el motor; reintentando" in r["avisos"][-1]

    def test_lo_que_contesto_el_motor_se_entrega_aunque_sea_503(self):
        """Revisión del 23-10: un 503 de la ruta («falta el modelo del acta»)
        se reintentaba 3 minutos como si fuera el túnel, y al final decía que
        «se cayó la conexión». Con la marca del motor se entrega a la primera."""
        r = _correr(
            r"""
var BAJADAS = 0;
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc') return respuesta(200, {estado: 'listo', segundos: 3});
  BAJADAS++;
  return respuesta(503, {detail: 'Falta el modelo del acta en el servidor'}, {'x-por-detras-respuesta': '1'});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {status: resp.status, detalle: (await resp.json()).detail, bajadas: BAJADAS};
""",
        )
        assert r == {
            "status": 503,
            "detalle": "Falta el modelo del acta en el servidor",
            "bajadas": 1,
        }

    def test_un_corte_a_mitad_del_contenido_se_reintenta(self):
        """Revisión del 23-10: si la conexión se caía mientras bajaba el
        contenido (la mesa de 41 MB), el botón decía «Error de conexión» y al
        repetir quedaba la mesa duplicada."""
        r = _correr(
            r"""
var BAJADAS = 0;
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc') return respuesta(200, {estado: 'listo', segundos: 3});
  BAJADAS++;
  var b = respuesta(201, {id: 7}, {'x-por-detras-respuesta': '1'});
  if(BAJADAS === 1) b.arrayBuffer = function(){ return Promise.reject(new TypeError('network error')); };
  return b;
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = {status: resp.status, cuerpo: await resp.json(), bajadas: BAJADAS};
""",
        )
        assert r == {"status": 201, "cuerpo": {"id": 7}, "bajadas": 2}

    def test_la_clave_temporal_corta_la_espera(self):
        r = _correr(
            r"""
async function fetch(url, o){
  if(url === '/conciliaciones/mesa/abrir') return respuesta(202, {}, {'x-trabajo-id': 'abc'});
  return respuesta(428, {detail: 'Debe cambiar la contraseña inicial'});
}
""",
            """
var resp = await fetchPorDetras('/conciliaciones/mesa/abrir', {method: 'POST', headers: authH()});
RESULTADO = resp.status;
""",
        )
        assert r == 428

    def test_el_texto_dice_que_sigue_vivo(self):
        assert (
            _correr("", "RESULTADO = porDetrasTexto('Armando la mesa…', 5);")
            == "Armando la mesa… Lleva 5 s."
        )
        largo = _correr("", "RESULTADO = porDetrasTexto('Armando la mesa…', 95);")
        assert "Lleva 95 s" in largo and "No cierre esta página" in largo


def test_los_botones_pesados_esperan_por_detras():
    """Los cinco botones que suben la hoja de trabajo (o las mallas), las tres
    descargas de la mesa y los tres del acta en Excel (revisión del 23-10). Y
    desde el 30-11-2026, «Armar el archivo» de Objeciones DGH."""
    t = PAGINA.read_text(encoding="utf-8")
    for ruta in (
        r"'/conciliaciones/acta-excel/armar'",
        r"'/conciliaciones/mesa/abrir'",
        r"'/completar-con-hoja'",
        r"'/completar-con-mallas'",
        r"'/acta\.xlsx'",
        r"'/acta\.pdf'",
        r"'/acta-optimizada\.xlsx'",
        r"'/conciliaciones/acta-excel/revisar'",
        r"'/conciliaciones/acta-excel/optimizar'",
        r"'/conciliaciones/acta-excel/pdf'",
        r"'/objeciones-dgh/procesar'",
    ):
        assert not re.search(r"await fetch\([^)]*" + ruta, t), ruta
        assert re.search(r"fetchPorDetras\([^)]*" + ruta, t), ruta
    assert len(re.findall(r"fetchPorDetras\('/conciliaciones/acta-excel/armar'", t)) == 2


def test_cada_ruta_de_la_pantalla_la_toma_la_capa():
    """Lo que la pantalla pide por detrás, la capa lo reconoce (si no, pasa
    derecho y vuelve el 524 sin que nadie lo note)."""
    from app.core.por_detras import RUTAS_PESADAS

    for metodo, ruta in (
        ("POST", "/conciliaciones/acta-excel/armar"),
        ("POST", "/conciliaciones/acta-excel/revisar"),
        ("POST", "/conciliaciones/acta-excel/optimizar"),
        ("POST", "/conciliaciones/acta-excel/pdf"),
        ("POST", "/conciliaciones/mesa/abrir"),
        ("POST", "/conciliaciones/mesa/12/completar-con-hoja"),
        ("POST", "/conciliaciones/mesa/12/completar-con-mallas"),
        ("GET", "/conciliaciones/mesa/12/acta.xlsx"),
        ("GET", "/conciliaciones/mesa/12/acta.pdf"),
        ("GET", "/conciliaciones/mesa/12/acta-optimizada.xlsx"),
        ("POST", "/objeciones-dgh/procesar"),
    ):
        assert RUTAS_PESADAS[metodo].match(ruta), (metodo, ruta)
    assert not RUTAS_PESADAS["POST"].match("/objeciones-dgh/procesar/otra")
    assert not RUTAS_PESADAS["GET"].match("/objeciones-dgh/entidades")
    assert not RUTAS_PESADAS["GET"].match("/conciliaciones/mesa/12")
    assert "DELETE" not in RUTAS_PESADAS


# ── Objeciones DGH, por detrás (30-11-2026) ───────────────────────────────
#
# Con el lote del Dispensario del 26-11, «Armar el archivo» dijo «Unexpected
# token '<', "<!DOCTYPE "… is not valid JSON». Lo que llegó fue la página de
# error del túnel (o la del motor que se reiniciaba), y la pantalla la leía
# como si fuera la respuesta del motor.

# El DOM de la página, lo justo para `objProcesar`.
_DOM = r"""
var EL = {}, ESTADOS = [], PINTADO = null, OBJ = {};
function el(id){
  return EL[id] || (EL[id] = {files: [], value: '', textContent: '', innerHTML: '', disabled: false});
}
var document = {getElementById: el};
function objPintar(d){ PINTADO = d; }
el('obj-file-entidad').files = [{name: 'DISPENSARIO.xlsx'}];
el('obj-file-dgh').files = [{name: 'SERVICIOS FACTURADOS DGH.xlsx'}];
EL['obj-estado'] = {set textContent(v){ ESTADOS.push(v); }, get textContent(){ return ''; }};
"""


def _con_objprocesar(motor: str) -> str:
    t = PAGINA.read_text(encoding="utf-8")
    return (
        motor
        + _DOM
        + "".join(_funcion(t, n) for n in ("_respuestaSinExplicacion", "objEsc", "objProcesar"))
    )


class TestObjecionesDgh:
    def test_el_cruce_va_por_detras_y_baja_igual(self, cliente):
        from tests.test_api.test_objeciones_dgh import _dgh, _famisanar

        r, _ = _por_detras(
            cliente,
            "/objeciones-dgh/procesar",
            files={
                "archivo_entidad": ("glosas.xlsx", _famisanar()),
                "archivo_dgh": ("dgh.xlsx", _dgh()),
            },
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["entidad_id"], d["objeciones"], d["valor_total"]) == ("famisanar", 1, 5800)
        # El archivo se baja con su llave, como siempre, y es de quien lo armó.
        x = cliente.get(f"/objeciones-dgh/{d['id']}/objeciones.xlsx", headers=YESID)
        assert x.status_code == 200 and x.content[:2] == b"PK"
        assert cliente.get(
            f"/objeciones-dgh/{d['id']}/objeciones.xlsx", headers=OTRO
        ).status_code in (
            403,
            404,
        )

    def test_la_pantalla_espera_y_pinta_el_resultado(self):
        motor = r"""
var VUELTAS = 0;
async function fetch(url, o){
  LLAMADAS.push([url, (o && o.headers) || {}]);
  if(url === '/objeciones-dgh/procesar') return respuesta(202, {trabajo_id: 'abc'}, {'x-trabajo-id': 'abc'});
  if(url === '/por-detras/abc'){
    VUELTAS++;
    return respuesta(200, {estado: VUELTAS < 3 ? 'en_curso' : 'listo', segundos: VUELTAS * 40});
  }
  if(url === '/por-detras/abc/respuesta') return respuesta(200, {id: 'r1', objeciones: 14, entidad: 'Dispensario Médico'});
  throw new Error('no esperada: ' + url);
}
"""
        r = _correr(
            _con_objprocesar(motor),
            "await objProcesar(); RESULTADO = {pintado: PINTADO, estados: ESTADOS, primera: LLAMADAS[0], avisos: AVISOS};",
        )
        assert r["pintado"] == {"id": "r1", "objeciones": 14, "entidad": "Dispensario Médico"}
        assert r["primera"][1]["X-Por-Detras"] == "1"
        assert any("Lleva 120 s" in e and "No cierre esta página" in e for e in r["estados"])
        assert r["avisos"] == ["Archivo armado"]

    @pytest.mark.parametrize(
        ("estado", "dice"),
        [
            (524, "tardó más de lo que aguanta la conexión"),
            (502, "estaba caído o reiniciándose"),
        ],
    )
    def test_la_pagina_de_error_del_tunel_se_dice_con_palabras(self, estado, dice):
        motor = (
            "async function fetch(url, o){ return new Response("
            "'<!DOCTYPE html><html><head><title>Error</title></head></html>',"
            f" {{status: {estado}, headers: {{'content-type': 'text/html'}}}}); }}"
        )
        r = _correr(
            _con_objprocesar(motor),
            "await objProcesar(); RESULTADO = {caja: EL['obj-resultado'].innerHTML, pintado: PINTADO};",
        )
        assert r["pintado"] is None
        assert "No se pudo armar el archivo" in r["caja"]
        assert f"error {estado}" in r["caja"] and dice in r["caja"]
        assert "Unexpected token" not in r["caja"] and "JSON" not in r["caja"]


class TestLaClaveDelAgente:
    """18-12-2026 (Fase 7 del agente, sección 18 del prompt maestro): «repetir la misma
    petición devuelve el mismo trabajo, no crea otro».

    Las rutas del agente corren siempre por detrás, con un trabajo por persona. El pedido
    repetido (la pantalla no alcanzó a recibir la respuesta y la persona volvió a oprimir)
    recibía el 409 antes de llegar a la ruta, y la pantalla perdía la respuesta del primero.
    Ahora, con la misma clave, se engancha a ese trabajo y baja su respuesta."""

    RUTA = "/agente/bandeja/siguiente"
    CLAVE = {"Idempotency-Key": "pedido-de-prueba-0001"}

    @staticmethod
    def _agente_lento(monkeypatch):
        from app.services import agente_bandeja as svc

        soltar = threading.Event()
        pedidos = []

        async def lento(db, usuario, *, alcance="mias", clave=None):
            pedidos.append((usuario.email, clave))
            await asyncio.to_thread(soltar.wait, 30)
            return {
                "estado": "lista_para_revision",
                "mensaje": "Listo para revisar.",
                "resultado": {"trabajo_id": 7},
            }

        monkeypatch.setattr(svc, "preparar_siguiente", lento)
        return soltar, pedidos

    def test_el_mismo_pedido_se_engancha_corra_o_haya_terminado(self, cliente, monkeypatch):
        soltar, pedidos = self._agente_lento(monkeypatch)
        try:
            uno = cliente.post(self.RUTA, headers={**YESID, **self.CLAVE})
            otra_vez = cliente.post(self.RUTA, headers={**YESID, **self.CLAVE})
            assert uno.status_code == otra_vez.status_code == 202, otra_vez.text
            tid = uno.json()["trabajo_id"]
            assert otra_vez.json() == {"trabajo_id": tid, "estado": "en_curso"}
            assert registro.en_curso() == 1
            # Otro pedido de la misma persona sigue con el 409 de siempre: uno por persona.
            otra_clave = {"Idempotency-Key": "pedido-de-prueba-0002"}
            assert cliente.post(self.RUTA, headers={**YESID, **otra_clave}).status_code == 409
            assert cliente.post(self.RUTA, headers=YESID).status_code == 409
            # La misma clave en otra persona no se engancha al trabajo ajeno.
            ajeno = cliente.post(self.RUTA, headers={**OTRO, **self.CLAVE})
            assert ajeno.status_code == 202
            assert ajeno.json()["trabajo_id"] != tid
        finally:
            soltar.set()
        _esperar(cliente, tid)
        _esperar(cliente, ajeno.json()["trabajo_id"], cabeceras=OTRO)
        # Ya terminó: el mismo pedido todavía se engancha y baja la misma respuesta.
        despues = cliente.post(self.RUTA, headers={**YESID, **self.CLAVE})
        assert despues.status_code == 202
        assert despues.json()["trabajo_id"] == tid
        r = cliente.get(f"/por-detras/{tid}/respuesta", headers=YESID)
        assert r.json()["resultado"] == {"trabajo_id": 7}
        # El agente corrió una vez por persona, con la clave que mandó la pantalla.
        assert sorted(pedidos) == [
            ("aud@hus.gov.co", "pedido-de-prueba-0001"),
            ("otro@hus.gov.co", "pedido-de-prueba-0001"),
        ]

    def test_dos_iguales_casi_a_la_vez_dan_un_solo_trabajo(self, cliente, monkeypatch):
        """El otro ya había empezado cuando este miró: el cupo de uno por persona lo
        frena, y entonces se engancha al otro en vez de contestar el 409."""
        ya = registro.nuevo("aud@hus.gov.co", "POST", self.RUTA, clave="pedido-de-prueba-0001")
        original = registro.el_de_la_clave
        vistas = []

        def la_primera_no_lo_ve(*args):
            vistas.append(args)
            return None if len(vistas) == 1 else original(*args)

        monkeypatch.setattr(registro, "el_de_la_clave", la_primera_no_lo_ve)
        r = cliente.post(self.RUTA, headers={**YESID, **self.CLAVE})
        assert r.status_code == 202, r.text
        assert r.json()["trabajo_id"] == ya.id
        assert len(vistas) == 2
        registro.terminar(ya.id, 200, [], b"{}")

    def test_una_clave_que_no_sirve_no_se_usa(self):
        from app.core.por_detras import _clave_de_idempotencia

        def pedido(valor: bytes) -> dict:
            return {"headers": [(b"idempotency-key", valor)]}

        assert _clave_de_idempotencia(pedido(b"pedido-de-prueba-0001")) == "pedido-de-prueba-0001"
        assert _clave_de_idempotencia(pedido(b"corta")) is None
        assert _clave_de_idempotencia(pedido(b"con espacios 123")) is None
        assert _clave_de_idempotencia(pedido(b"x" * 101)) is None
        assert _clave_de_idempotencia({"headers": []}) is None
