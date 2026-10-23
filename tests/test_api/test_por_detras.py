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


def _por_detras(cliente, ruta: str, **kwargs):
    r = cliente.post(ruta, headers={**YESID, **POR_DETRAS}, **kwargs)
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
        assert "No se pudo leer el archivo" in r.json()["detail"]

    def test_ver_que_sale(self, cliente):
        r, _ = _por_detras(
            cliente,
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"solo_revisar": "true"},
        )
        assert r.status_code == 200
        assert r.json()["lineas"] == 2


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

    def test_una_ruta_que_no_es_pesada_no_va_por_detras(self, cliente):
        r = cliente.get("/conciliaciones/mesa", headers={**YESID, **POR_DETRAS})
        assert r.status_code == 200 and isinstance(r.json(), list)


class TestMientrasCorre:
    def test_la_ocupacion_lo_cuenta_y_hay_tope(self, cliente, monkeypatch):
        """Mientras corre, el autodespliegue ve al motor ocupado (si se
        reiniciara, el trabajo se perdería). Y no se aceptan más de
        MAX_EN_CURSO a la vez: en Python los hilos no se reparten los núcleos."""
        from app.services import acta_conciliacion_armar as armador

        soltar = threading.Event()
        original = armador.preparar_un_archivo

        def lento(*a, **k):
            soltar.wait(30)
            return original(*a, **k)

        monkeypatch.setattr(armador, "preparar_un_archivo", lento)
        ids = []
        try:
            for _ in range(registro.MAX_EN_CURSO):
                inicio = time.monotonic()
                r = cliente.post(
                    "/conciliaciones/acta-excel/armar",
                    headers={**YESID, **POR_DETRAS},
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
            otro = cliente.post(
                "/conciliaciones/acta-excel/armar",
                headers={**YESID, **POR_DETRAS},
                files={"facturas": ("h.xlsx", HOJA)},
            )
            assert otro.status_code == 503
            assert "trabajos pesados" in otro.json()["detail"]
        finally:
            soltar.set()
        for trabajo_id in ids:
            _esperar(cliente, trabajo_id)
        assert cliente.get("/sistema/ocupacion").json()["trabajos_por_detras_en_curso"] == 0


class TestElRegistro:
    def test_lo_viejo_se_olvida(self, monkeypatch):
        registro.reiniciar_para_pruebas()
        t = registro.nuevo("a@b", "POST", "/x")
        registro.terminar(t.id, 200, [], b"{}")
        assert registro.consultar(t.id, "a@b") is not None
        reloj = time.monotonic() + registro.SEGUNDOS_GUARDADA + 1
        monkeypatch.setattr(registro.time, "monotonic", lambda: reloj)
        registro.nuevo("a@b", "POST", "/x")  # cada trabajo nuevo limpia lo viejo
        assert registro.consultar(t.id, "a@b") is None
        registro.reiniciar_para_pruebas()

    def test_con_el_tope_de_memoria_se_van_las_respuestas_mas_viejas(self, monkeypatch):
        registro.reiniciar_para_pruebas()
        monkeypatch.setattr(registro, "MAX_BYTES_GUARDADOS", 10)
        viejo = registro.nuevo("a@b", "POST", "/x")
        registro.terminar(viejo.id, 200, [], b"123456")
        nuevo = registro.nuevo("a@b", "POST", "/x")
        corriendo = registro.nuevo("a@b", "POST", "/x")
        registro.terminar(nuevo.id, 200, [], b"123456")
        assert registro.consultar(viejo.id, "a@b") is None
        assert registro.consultar(nuevo.id, "a@b") is not None
        assert registro.consultar(corriendo.id, "a@b") is not None  # lo que corre no se toca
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
  return {status: status, ok: status >= 200 && status < 300,
          headers: {get: function(n){ return (cabeceras || {})[n.toLowerCase()] || null; }},
          json: function(){ return Promise.resolve(cuerpo); }};
}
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
    variables = "\n".join(
        next(linea for linea in t.splitlines() if linea.startswith(v))
        for v in ("var POR_DETRAS_CADA_MS", "var POR_DETRAS_FALLOS")
    )
    guion = (
        _STUBS
        + variables
        + "\nPOR_DETRAS_CADA_MS = 0;\n"
        + _funcion(t, "fetchPorDetras")
        + _funcion(t, "porDetrasTexto")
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

    def test_el_texto_dice_que_sigue_vivo(self):
        assert (
            _correr("", "RESULTADO = porDetrasTexto('Armando la mesa…', 5);")
            == "Armando la mesa… Lleva 5 s."
        )
        largo = _correr("", "RESULTADO = porDetrasTexto('Armando la mesa…', 95);")
        assert "Lleva 95 s" in largo and "No cierre esta página" in largo


def test_los_botones_pesados_esperan_por_detras():
    """Los cinco botones que suben la hoja de trabajo (o las mallas)."""
    t = PAGINA.read_text(encoding="utf-8")
    for ruta in (
        r"'/conciliaciones/acta-excel/armar'",
        r"'/conciliaciones/mesa/abrir'",
        r"'/completar-con-hoja'",
        r"'/completar-con-mallas'",
    ):
        assert not re.search(r"await fetch\([^)]*" + ruta, t), ruta
        assert re.search(r"fetchPorDetras\([^)]*" + ruta, t), ruta
    assert len(re.findall(r"fetchPorDetras\('/conciliaciones/acta-excel/armar'", t)) == 2
