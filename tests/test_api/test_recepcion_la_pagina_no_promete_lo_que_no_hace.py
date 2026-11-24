"""La página «Importar recepción» no ofrece lo que la IA no va a hacer, y sus
cuentas cuadran (14-10-2026, revisión en contra de la rama wip/recep-pagina).

LO QUE ENCONTRÓ LA REVISIÓN (cada caso se reprodujo antes de arreglarlo):

1. «Retomar la IA» ofrecía para siempre las glosas que el motor deja en
   REQUIERE_SOPORTES o PENDIENTE_MANUAL. Su dictamen dice «pendiente de
   análisis», así que contaban como «por retomar»; al relanzarlas, el
   detector gratuito las devolvía igual (toda glosa de $2.000.000 o más va a
   REQUIERE_SOPORTES, sin condición) y la IA nunca se llamaba. El botón no
   desaparecía nunca y su aviso prometía IA, créditos y minutos que no se
   gastaban. En los Excel reales de Yesid: 11 de las 41 con letrero de la #12
   son de $2M o más, y 57 de 153 en el segundo archivo.
2. Un Excel sin glosas (dañado, hoja equivocada) se quedaba en LISTO para
   siempre, y la pantalla decía «✗ el correo no salió» con una causa
   inventada (un reinicio del motor).
3. Al retomar la IA de una importación que ya pasó de LISTO (la mayoría), la
   pantalla no decía en ningún lado que la IA estaba trabajando.
4. Dos importaciones con las mismas glosas (el mismo Excel subido dos veces)
   podían lanzar dos lotes sobre las mismas glosas.
5. Con glosas borradas (papelera), «X con respuesta de Y · Z sin respuesta»
   no cuadraba: X + Z ≠ Y.

Las pruebas de la pantalla corren el JavaScript de verdad de
static/importar-recepcion.html con Node, con datos armados.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, ImportacionRecepcionRecord, UsuarioRecord

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "importar-recepcion.html"

DICTAMEN_DE_VERDAD = (
    "<div><b>RESPUESTA A GLOSA</b> La E.S.E. Hospital Universitario de Santander "
    "no acepta la glosa porque el servicio se prestó conforme a lo pactado. "
    + "Texto de la respuesta. " * 20
    + "</div>"
)


def _letrero() -> str:
    from app.services.recepcion_service import dictamen_pendiente

    return dictamen_pendiente()


def _requiere_soportes(valor: float = 3_000_000) -> str:
    """El dictamen que deja el detector gratuito (regla 5: $2M o más)."""
    from app.services.detector_requiere_soportes import evaluar, mensaje_para_dictamen

    ev = evaluar(
        codigo_glosa="TA0201",
        texto_glosa="La tarifa cobrada no corresponde con la pactada en el contrato vigente.",
        valor_objetado=valor,
    )
    assert ev["requiere"], ev
    return mensaje_para_dictamen(ev, codigo_glosa="TA0201")


PENDIENTE_MANUAL = (
    "<div style='background:#eef2ff;'><b>PENDIENTE DE ANÁLISIS MANUAL</b><br/>"
    "Clasificación: SIMPLE. La política institucional (IA_SOLO_COMPLEJAS=1) "
    "reserva la IA para glosas complejas.</div>"
)


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture(autouse=True)
def _registro_limpio():
    from app.services import lotes_recepcion

    lotes_recepcion._vaciar_para_pruebas()
    yield
    lotes_recepcion._vaciar_para_pruebas()


@pytest.fixture
def lanzados(monkeypatch):
    """Lo que se mandó a segundo plano, sin correr la IA de verdad."""
    from app.services import lotes_recepcion

    hechos = []
    monkeypatch.setattr(lotes_recepcion, "_lanzar", lambda **plan: hechos.append(plan))
    return hechos


def _cliente(Session, rol: str = "AUDITOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="a@hus.com", nombre="A", rol=rol, activo=1, password_hash="x")
    app.dependency_overrides[get_db] = lambda: iter([Session()]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return TestClient(app), app


def _historial(Session) -> dict[int, dict]:
    c, app = _cliente(Session)
    try:
        imps = c.get("/glosas/importar-recepcion/historial").json()["importaciones"]
    finally:
        app.dependency_overrides.clear()
    return {i["id"]: i for i in imps}


def _retomar(Session, rec_id: int):
    c, app = _cliente(Session)
    try:
        return c.post(f"/glosas/importar-recepcion/{rec_id}/retomar-ia")
    finally:
        app.dependency_overrides.clear()


def _glosa(gid: int, dictamen, estado: str = "RADICADA", **kw) -> GlosaRecord:
    # PN-58 (19-11-2026): la que está en $0 espera su valor y no va a la IA.
    kw.setdefault("valor_objetado", 125_000)
    return GlosaRecord(
        id=gid,
        eps="NUEVA EPS",
        paciente="N/A",
        factura=f"HUS{gid:07d}",
        estado=estado,
        dictamen=dictamen,
        modelo_ia="importacion_recepcion",
        **kw,
    )


def _importacion(gid_list, rec_id: int = 11, estado: str = "LISTO", **kw):
    return ImportacionRecepcionRecord(
        id=rec_id,
        usuario_email="a@hus.com",
        archivo_nombre="glosas_recepcion.xlsx",
        total_glosas=len(gid_list),
        glosa_ids=json.dumps(gid_list),
        estado=estado,
        **kw,
    )


# ─────────────── 1. Lo que espera soportes o al gestor no se ofrece ───────────────


class TestLoQueEsperaSoportesOAlGestorNoSeOfrece:
    def test_el_historial_las_cuenta_aparte_y_no_las_ofrece(self, Session):
        s = Session()
        s.add_all(
            [
                _glosa(1, _requiere_soportes(), "REQUIERE_SOPORTES"),
                _glosa(2, PENDIENTE_MANUAL, "PENDIENTE_MANUAL"),
                _glosa(3, _letrero()),
                _importacion([1, 2, 3], estado="ENVIADO"),
            ]
        )
        s.commit()
        imp = _historial(Session)[11]
        # Siguen sin respuesta (nadie las ha contestado)…
        assert imp["sin_respuesta"] == 3
        # …pero la IA no las va a tocar: esperan soportes o al gestor.
        assert imp["esperan_gestor"] == 2
        assert imp["por_retomar"] == 1
        from app.services.lotes_recepcion import minutos_aprox

        assert imp["retomar_minutos_aprox"] == minutos_aprox(1)

    def test_la_ruta_no_lanza_las_que_esperan_soportes(self, Session, lanzados):
        s = Session()
        s.add_all(
            [
                _glosa(1, _requiere_soportes(), "REQUIERE_SOPORTES"),
                _glosa(2, PENDIENTE_MANUAL, "PENDIENTE_MANUAL"),
                _importacion([1, 2], estado="ENVIADO"),
            ]
        )
        s.commit()
        r = _retomar(Session, 11)
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 0
        assert lanzados == []

    def test_con_el_procesar_glosa_id_de_verdad_por_retomar_baja_a_cero(self, Session, monkeypatch):
        """El caso de la revisión, con el camino real del lote: una glosa de
        $3.000.000 con el letrero, en una importación ENVIADO, sin soportes.
        Se retoma una vez; el detector la deja en REQUIERE_SOPORTES sin llamar
        a la IA, y desde ahí el botón ya no la vuelve a ofrecer."""
        import app.database as dbmod
        import app.services.auto_responder_service as ar
        import app.services.soportes_autodiscovery_service as sas
        from app.services import lotes_recepcion

        class _SinSoportes:
            def lookup(self, factura):
                return []

        llamadas_ia = []

        async def _ia_de_mentiras(db, glosa, texto=None):
            llamadas_ia.append(glosa.id)
            return {"glosa_id": glosa.id, "estado": "RESPONDIDA"}

        monkeypatch.setattr(dbmod, "SessionLocal", Session)
        monkeypatch.setattr(sas, "get_indexer", lambda: _SinSoportes())
        monkeypatch.setattr(ar, "_ejecutar_ia_y_persistir", _ia_de_mentiras)
        s = Session()
        s.add_all(
            [
                _glosa(
                    1,
                    _letrero(),
                    valor_objetado=3_000_000,
                    codigo_glosa="TA0201",
                    concepto_glosa=(
                        "La tarifa cobrada no corresponde con la pactada en el "
                        "contrato vigente entre las partes para el servicio."
                    ),
                ),
                _importacion([1], rec_id=40, estado="ENVIADO"),
            ]
        )
        s.commit()
        s.close()

        assert _historial(Session)[40]["por_retomar"] == 1

        async def _retomar_y_esperar():
            db = Session()
            try:
                r = lotes_recepcion.retomar_ia(db, 40)
            finally:
                db.close()
            for _ in range(500):
                if lotes_recepcion.en_curso(40) is None:
                    break
                await asyncio.sleep(0.01)
            return r

        r = asyncio.run(_retomar_y_esperar())
        assert r["relanzadas"] == 1
        assert llamadas_ia == []
        s = Session()
        assert s.get(GlosaRecord, 1).estado == "REQUIERE_SOPORTES"
        s.close()

        imp = _historial(Session)[40]
        assert imp["sin_respuesta"] == 1
        assert imp["esperan_gestor"] == 1
        assert imp["por_retomar"] == 0
        # Y una segunda vuelta ya no lanza nada.
        s = Session()
        try:
            assert lotes_recepcion.retomar_ia(s, 40)["relanzadas"] == 0
        finally:
            s.close()


# ─────────────────── 2. Un Excel sin glosas no se queda en LISTO ───────────────────


class TestUnExcelSinGlosasNoQuedaEnListo:
    def test_queda_en_sin_glosas_y_el_historial_dice_por_que(self, Session, monkeypatch, tmp_path):
        import app.database as dbmod
        import app.services.email_service as es
        from app.api.routers import glosas as router_glosas

        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
        monkeypatch.setattr(dbmod, "SessionLocal", Session)

        async def _sin_correo(*a, **k):
            return 0

        monkeypatch.setattr(es, "enviar_resumen_importacion_recepcion", _sin_correo)
        s = Session()
        s.add(_importacion([], rec_id=40, estado="PROCESANDO"))
        s.commit()
        s.close()
        asyncio.run(
            router_glosas._procesar_recepcion_bg(
                40, b"esto no es un excel", "a@hus.com", "AUDITOR", 1, "r"
            )
        )
        s = Session()
        # Antes quedaba en LISTO para siempre: «el correo no salió».
        assert s.get(ImportacionRecepcionRecord, 40).estado == "SIN_GLOSAS"
        s.close()
        imp = _historial(Session)[40]
        assert imp["estado"] == "SIN_GLOSAS"
        assert "inválido" in (imp["motivo_sin_glosas"] or ""), imp


# ──────────── 4. Dos importaciones con las mismas glosas, un solo lote ────────────


class TestLasMismasGlosasNoVanDosVecesALaIA:
    def _dos_importaciones(self, Session, ids_13=(1, 2)):
        s = Session()
        for gid in sorted({1, 2, *ids_13}):
            s.add(_glosa(gid, _letrero()))
        s.add(_importacion([1, 2], rec_id=12, estado="LISTO"))
        s.add(_importacion(list(ids_13), rec_id=13, estado="ENVIADO"))
        s.commit()
        s.close()

    def test_la_segunda_recibe_409_y_dice_cual_las_tiene(self, Session, lanzados):
        self._dos_importaciones(Session)
        assert _retomar(Session, 12).json()["relanzadas"] == 2
        r = _retomar(Session, 13)
        assert r.status_code == 409, r.text
        assert "#12" in r.json()["detail"]
        assert [p["ids_ia"] for p in lanzados] == [[1, 2]]

    def test_el_historial_no_ofrece_las_que_ya_trabaja_otra_importacion(self, Session, lanzados):
        self._dos_importaciones(Session)
        assert _retomar(Session, 12).json()["relanzadas"] == 2
        imps = _historial(Session)
        assert imps[12]["lote_en_curso"] is True
        assert imps[13]["lote_en_curso"] is False
        assert imps[13]["sin_respuesta"] == 2
        assert imps[13]["por_retomar"] == 0

    def test_si_solo_se_cruzan_algunas_lanza_las_demas(self, Session, lanzados):
        self._dos_importaciones(Session, ids_13=(1, 2, 3))
        assert _retomar(Session, 12).json()["relanzadas"] == 2
        r = _retomar(Session, 13)
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 1
        assert [p["ids_ia"] for p in lanzados] == [[1, 2], [3]]

    def test_el_lote_de_la_importacion_anota_sus_glosas(self, monkeypatch):
        """El lote original (al subir el Excel) también deja anotadas sus
        glosas, para que «Retomar la IA» de otra importación no las repita."""
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        visto = {}

        async def _cuerpo_del_lote(glosa_ids, excel, resumen, ids_ia=None, rec_id=None):
            visto["ocupadas"] = lotes_recepcion.glosas_ocupadas()
            return {}

        # El cuerpo de siempre (IA + correo) se cambia por uno que sólo mira
        # el registro mientras corre.
        monkeypatch.setattr(ar, "_procesar_lote_y_enviar_excel", _cuerpo_del_lote)
        asyncio.run(ar.procesar_lote_y_enviar_excel([1, 2, 3], b"x", {}, ids_ia=[2, 3], rec_id=7))
        assert visto["ocupadas"] == {2: 7, 3: 7}
        assert lotes_recepcion.glosas_ocupadas() == {}


# ─────────────────────── 5. Las cuentas cuadran con borradas ───────────────────────


class TestLasCuentasCuadranConGlosasBorradas:
    def test_las_borradas_se_cuentan_aparte(self, Session):
        s = Session()
        s.add_all(
            [
                _glosa(1, DICTAMEN_DE_VERDAD, "RESPONDIDA"),
                _glosa(2, _letrero()),
                # La 3 se movió a la papelera: ya no está en la tabla.
                _importacion([1, 2, 3]),
            ]
        )
        s.commit()
        imp = _historial(Session)[11]
        assert imp["dictamenes_listos"] == 1
        assert imp["sin_respuesta"] == 1
        assert imp["ya_no_existen"] == 1
        assert imp["dictamenes_listos"] + imp["sin_respuesta"] + imp["ya_no_existen"] == 3


# ─────────────────────────────── La pantalla ───────────────────────────────


def _bloque(pagina: str, nombre: str) -> str:
    """Saca una función de la página tal cual está, balanceando llaves."""
    i = pagina.index(nombre)
    prof, k = 0, pagina.index("{", i)
    while k < len(pagina):
        if pagina[k] == "{":
            prof += 1
        elif pagina[k] == "}":
            prof -= 1
            if prof == 0:
                break
        k += 1
    return pagina[i : k + 1]


def _pintar(importaciones: list[dict]) -> str:
    """Corre `cargarHistorial()` de la página con Node y devuelve lo que pinta."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    pagina = PAGINA.read_text(encoding="utf-8")
    piezas = [
        _bloque(pagina, n)
        for n in (
            "function esc(",
            "function horaColombia(",
            "function htmlAvisoRadicable(",
            "async function cargarHistorial(",
        )
    ]
    banco = (
        "var TOKEN = 'x'; var window = {}; var _relojHistorial = null;\n"
        # El aviso de las glosas que el radicable deja por fuera (rama de los
        # radicables, 14-10-2026): la lista lo vuelve a pintar en cada vuelta.
        "var _avisosRadicable = {};\n"
        "var _cont = { innerHTML: '' };\n"
        "var document = { getElementById: function(id){ return id === 'historial-lista' ? _cont : null; } };\n"
        "function sesionExpirada(){}\n"
        "function setTimeout(){ return 1; }\n"
        "function clearTimeout(){}\n"
        f"var DATOS = {json.dumps({'importaciones': importaciones})};\n"
        "async function fetch(url){ return { status: 200, ok: true, json: async function(){ return DATOS; } }; }\n"
    )
    js = (
        "(async function(){\n"
        + banco
        + "\n".join(piezas)
        + "\nawait cargarHistorial(); process.stdout.write(_cont.innerHTML);\n})();"
    )
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _im(**kw) -> dict:
    base = {
        "id": 13,
        "creado_en": "2026-10-14T15:17:00+00:00",
        "usuario_email": "a@hus.com",
        "archivo_nombre": "glosas_recepcion.xlsx",
        "total_glosas": 2,
        "estado": "ENVIADO",
        "descargable": True,
        "dictamenes_listos": 0,
        "dictamenes_pendientes": 2,
        "sin_respuesta": 2,
        "esperan_gestor": 0,
        "ya_no_existen": 0,
        "por_retomar": 2,
        "retomar_minutos_aprox": 1,
        "lote_en_curso": False,
        "lote_glosas": None,
        "lote_desde": None,
        "motivo_sin_glosas": None,
    }
    base.update(kw)
    return base


class TestLaPantalla:
    def test_las_que_esperan_soportes_no_ponen_el_boton(self):
        """Una importación ENVIADO con 11 glosas de $2M o más en
        REQUIERE_SOPORTES: antes salía «Retomar la IA (11 sin respuesta)»."""
        html = _pintar(
            [
                _im(
                    total_glosas=11,
                    dictamenes_pendientes=11,
                    sin_respuesta=11,
                    esperan_gestor=11,
                    por_retomar=0,
                    retomar_minutos_aprox=0,
                )
            ]
        )
        assert "Retomar la IA" not in html
        assert "11 esperan soportes o al gestor" in html

    def test_listo_sin_glosas_no_dice_que_el_correo_no_salio(self):
        for estado in ("LISTO", "SIN_GLOSAS"):
            html = _pintar(
                [
                    _im(
                        id=40,
                        estado=estado,
                        total_glosas=0,
                        dictamenes_pendientes=0,
                        sin_respuesta=0,
                        por_retomar=0,
                        motivo_sin_glosas="Archivo Excel inválido: File is not a zip file",
                    )
                ]
            )
            assert "el correo no salió" not in html, estado
            assert "se reinició" not in html, estado
            assert "sin glosas" in html, estado
            assert "Archivo Excel inválido" in html, estado

    def test_enviado_con_lote_en_curso_dice_que_la_ia_trabaja(self):
        html = _pintar([_im(lote_en_curso=True, lote_glosas=2, por_retomar=2)])
        assert "✓ correo enviado" in html
        assert "IA trabajando…" in html
        assert "Retomar la IA" not in html

    def test_las_borradas_cuadran_la_cuenta(self):
        html = _pintar(
            [
                _im(
                    estado="LISTO",
                    total_glosas=3,
                    dictamenes_listos=1,
                    dictamenes_pendientes=2,
                    sin_respuesta=0,
                    ya_no_existen=2,
                    por_retomar=0,
                )
            ]
        )
        assert "1 con respuesta de 3" in html
        assert "2 borradas" in html
        assert "Todas las glosas tienen respuesta" not in html

    def test_listo_que_solo_espera_al_gestor_no_dice_que_la_ia_se_detuvo(self):
        """La IA ya no tiene nada que hacer: lo que faltó fue el correo."""
        html = _pintar(
            [
                _im(
                    estado="LISTO",
                    sin_respuesta=2,
                    esperan_gestor=2,
                    por_retomar=0,
                )
            ]
        )
        assert "la IA se detuvo" not in html
        assert "el correo no salió" in html
