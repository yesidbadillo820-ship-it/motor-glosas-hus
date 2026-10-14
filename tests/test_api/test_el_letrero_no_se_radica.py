"""El letrero del importador no se radica como si fuera la respuesta del hospital.

14-10-2026. Al importar un Excel de recepción, cada glosa INICIAL queda con un
letrero en el campo del dictamen mientras llega la respuesta de verdad:

    «Glosa importada desde recepción. Pendiente de análisis y respuesta por el
    gestor asignado.»

Ese letrero NO es un dictamen. Pero los documentos que se radican ante la
entidad solo preguntaban «¿el dictamen está vacío?», y el letrero no está
vacío. El «Excel radicable» de la importación lo escribía en RESPUESTA ESE HUS
con DECISIÓN «NO ACEPTA». En las dos importaciones del 14-10 había 41 + 153
glosas así (todas en estado RADICADA): se le habría radicado a la entidad un
«NO ACEPTA» cuya única razón era «pendiente de análisis».

Lo mismo pasaba con el letrero del detector de soportes («GLOSA REQUIERE
SOPORTES — pendiente de análisis con IA… abrí esta glosa, adjuntá…»): salía
como «NO ACEPTA (VALIDAR SOPORTE HC ANTES DE RADICAR)».

La regla que fijan estas pruebas: **el letrero cuenta igual que el dictamen
vacío en todos los documentos radicables**, con un solo criterio compartido
(`detector_requiere_soportes.sin_dictamen_real`). Una glosa sin respuesta no va
en el radicable; la descarga dice cuántas quedaron por fuera, y si no queda
ninguna con respuesta no baja un archivo vacío.

Datos 100 % ficticios (FAC-LET-*).
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import (
    ConceptoGlosaRecord,
    GlosaRecord,
    ImportacionRecepcionRecord,
    UsuarioRecord,
)
from app.services.detector_requiere_soportes import evaluar, mensaje_para_dictamen
from app.services.recepcion_service import dictamen_pendiente

RAIZ = Path(__file__).resolve().parents[2]

DICTAMEN_REAL = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>'
    "<th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0801</td><td>$40.000</td><td><b>RE9901</b></td></tr></table>"
    "<div>ARGUMENTACIÓN JURÍDICA<br/>La tarifa facturada es la pactada en el anexo.</div>"
)

# Los letreros tal como los escribe el sistema, no copiados a mano: si alguien
# cambia la redacción, la prueba sigue midiendo lo que de verdad queda guardado.
LETRERO_IMPORTADOR = dictamen_pendiente()
LETRERO_IMPORTADOR_CON_NOTA = dictamen_pendiente(
    "<div><b>⚠ Observación técnico:</b> llegó sin soporte de la orden médica</div>"
)
LETRERO_SOPORTES = mensaje_para_dictamen(
    evaluar(codigo_glosa="SO0101", texto_glosa="corto"), codigo_glosa="SO0101"
)


def _hay_letrero(texto: str) -> bool:
    t = (texto or "").upper()
    return "IMPORTADA DESDE RECEPCI" in t or "REQUIERE SOPORTES" in t or "ADJUNTÁ" in t


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="auditor@hus.com", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db, consecutivo: int, **kw) -> GlosaRecord:
    base = dict(
        eps="DISPENSARIO MEDICO",
        paciente="N/A",
        factura=f"FAC-LET-{consecutivo}",
        consecutivo_dgh=str(consecutivo),
        codigo_glosa="TA0801",
        valor_objetado=40000.0,
        valor_factura=100000.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen=DICTAMEN_REAL,
        codigo_respuesta="RE9901",
        score=0.9,
        creado_en=ahora_utc(),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _con_letrero(db, consecutivo: int, **kw) -> GlosaRecord:
    """Así deja el importador una glosa INICIAL (recepcion_service ~1270)."""
    base = dict(
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=LETRERO_IMPORTADOR,
        codigo_respuesta=None,
        score=None,
        modelo_ia="importacion_recepcion",
    )
    base.update(kw)
    return _glosa(db, consecutivo, **base)


def _importacion(db, glosas: list[GlosaRecord], rec_id: int = 1) -> int:
    db.add(
        ImportacionRecepcionRecord(
            id=rec_id,
            usuario_email="auditor@hus.com",
            archivo_nombre="recepcion.xlsx",
            total_glosas=len(glosas),
            glosa_ids="[" + ",".join(str(g.id) for g in glosas) + "]",
            estado="LISTO",
        )
    )
    db.commit()
    return rec_id


def _hoja(contenido: bytes):
    return load_workbook(io.BytesIO(contenido))["RESPUESTA GLOSAS"]


def _filas_de_datos(ws) -> list[list]:
    """Las filas de glosas (de la 4 hasta antes de TOTAL GLOSADO)."""
    filas = []
    for r in range(4, ws.max_row + 1):
        if ws.cell(r, 8).value == "TOTAL GLOSADO":
            break
        filas.append([ws.cell(r, c).value for c in range(1, 13)])
    return filas


def _total(ws):
    for r in range(4, ws.max_row + 1):
        if ws.cell(r, 8).value == "TOTAL GLOSADO":
            return ws.cell(r, 9).value
    return None


def _todo_el_texto(ws) -> str:
    return "\n".join(
        str(c.value) for fila in ws.iter_rows() for c in fila if c.value not in (None, "")
    )


# ─── 1. Un solo criterio ────────────────────────────────────────────────────


class TestUnSoloCriterio:
    @pytest.mark.parametrize(
        "dictamen",
        [None, "", "   ", LETRERO_IMPORTADOR, LETRERO_IMPORTADOR_CON_NOTA, LETRERO_SOPORTES],
    )
    def test_vacio_y_letreros_son_lo_mismo(self, dictamen):
        from app.services.detector_requiere_soportes import sin_dictamen_real

        assert sin_dictamen_real(dictamen) is True

    def test_un_dictamen_de_verdad_no_es_letrero(self):
        from app.services.detector_requiere_soportes import sin_dictamen_real

        assert sin_dictamen_real(DICTAMEN_REAL) is False


# ─── 2. Excel radicable (el generador, el que usan las dos rutas) ──────────


class TestExcelRadicable:
    def test_la_glosa_con_letrero_no_sale_como_no_acepta(self, db_session):
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        real = _glosa(db_session, 1)
        letrero = _con_letrero(db_session, 2)
        contenido, _ = generar_excel_radicable_con_nombre(
            db_session, glosa_ids=[real.id, letrero.id]
        )
        ws = _hoja(contenido)
        filas = _filas_de_datos(ws)

        assert not _hay_letrero(_todo_el_texto(ws)), "El letrero llegó al radicable."
        assert [f[1] for f in filas] == ["FAC-LET-1"], "La glosa sin respuesta va en el archivo."
        assert all(f[10] == "NO ACEPTA" for f in filas)
        # El total es lo que va en el archivo, no lo que quedó por fuera.
        assert _total(ws) == 40000

    def test_el_letrero_cuenta_igual_que_el_dictamen_vacio(self, db_session):
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        ids = [
            _glosa(db_session, 1).id,
            _glosa(db_session, 2, estado="RADICADA", dictamen=None, codigo_respuesta=None).id,
            _glosa(db_session, 3, estado="RADICADA", dictamen="", codigo_respuesta=None).id,
            _con_letrero(db_session, 4).id,
            _con_letrero(db_session, 5, dictamen=LETRERO_IMPORTADOR_CON_NOTA).id,
        ]
        contenido, _ = generar_excel_radicable_con_nombre(db_session, glosa_ids=ids)
        filas = _filas_de_datos(_hoja(contenido))
        assert [f[1] for f in filas] == ["FAC-LET-1"]

    @pytest.mark.parametrize("dictamen", [None, LETRERO_SOPORTES])
    def test_requiere_soportes_sin_respuesta_no_sale_como_no_acepta(self, db_session, dictamen):
        """Antes: «NO ACEPTA (VALIDAR SOPORTE HC…)» sin una sola razón escrita."""
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        real = _glosa(db_session, 1)
        sop = _glosa(
            db_session,
            2,
            estado="REQUIERE_SOPORTES",
            dictamen=dictamen,
            codigo_respuesta=None,
            modelo_ia="detector_pre_ia",
        )
        contenido, _ = generar_excel_radicable_con_nombre(db_session, glosa_ids=[real.id, sop.id])
        ws = _hoja(contenido)
        assert [f[1] for f in _filas_de_datos(ws)] == ["FAC-LET-1"]
        assert not _hay_letrero(_todo_el_texto(ws))

    def test_la_glosa_con_respuesta_sale_igual_que_antes(self, db_session):
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        real = _glosa(db_session, 1)
        solo, _ = generar_excel_radicable_con_nombre(db_session, glosa_ids=[real.id])
        letrero = _con_letrero(db_session, 2)
        con_letrero, _ = generar_excel_radicable_con_nombre(
            db_session, glosa_ids=[real.id, letrero.id]
        )
        ws_solo, ws_mixto = _hoja(solo), _hoja(con_letrero)
        assert _filas_de_datos(ws_mixto) == _filas_de_datos(ws_solo)
        assert _total(ws_mixto) == _total(ws_solo) == 40000
        fila = _filas_de_datos(ws_solo)[0]
        assert fila[10] == "NO ACEPTA"
        assert "La tarifa facturada es la pactada en el anexo." in fila[11]

    def test_concepto_con_respuesta_propia_sale_y_el_otro_no(self, db_session):
        """Glosa con letrero y dos conceptos: solo uno ya tiene su respuesta."""
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        g = _con_letrero(db_session, 1)
        for cid, cups, dictamen in (
            (11, "111111", "<p>Respuesta del concepto.</p>"),
            (12, "222222", None),
        ):
            db_session.add(
                ConceptoGlosaRecord(
                    id=cid,
                    glosa_id=g.id,
                    factura=g.factura,
                    codigo_glosa="TA0801",
                    cups_codigo=cups,
                    valor_objetado=20000.0,
                    dictamen_html=dictamen,
                )
            )
        db_session.commit()
        contenido, _ = generar_excel_radicable_con_nombre(db_session, glosa_ids=[g.id])
        ws = _hoja(contenido)
        filas = _filas_de_datos(ws)
        assert [f[6] for f in filas] == ["111111"]
        assert filas[0][11] == "Respuesta del concepto."
        assert not _hay_letrero(_todo_el_texto(ws))

    def test_si_todas_tienen_letrero_no_baja_un_archivo_vacio(self, db_session):
        from app.services.excel_radicable import generar_excel_radicable_con_nombre

        ids = [_con_letrero(db_session, 1).id, _con_letrero(db_session, 2).id]
        with pytest.raises(ValueError, match=r"2 glosas"):
            generar_excel_radicable_con_nombre(db_session, glosa_ids=ids)


# ─── 3. Las rutas que bajan el Excel radicable ──────────────────────────────


class TestRutaDeLaImportacion:
    def test_dice_cuantas_quedaron_por_fuera(self, client, db_session):
        gl = [_glosa(db_session, 1), _con_letrero(db_session, 2), _con_letrero(db_session, 3)]
        rec = _importacion(db_session, gl)
        r = client.get(f"/glosas/importar-recepcion/{rec}/excel-radicable")
        assert r.status_code == 200, r.text
        assert r.headers.get("x-glosas-sin-respuesta") == "2"
        assert [f[1] for f in _filas_de_datos(_hoja(r.content))] == ["FAC-LET-1"]

    def test_sin_ninguna_respuesta_es_un_error_claro(self, client, db_session):
        rec = _importacion(db_session, [_con_letrero(db_session, 1), _con_letrero(db_session, 2)])
        r = client.get(f"/glosas/importar-recepcion/{rec}/excel-radicable")
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "2 glosas" in detalle
        assert "contéstelas antes de radicar" in detalle

    def test_varias_entidades_la_que_no_tiene_respuestas_no_baja_archivo(self, client, db_session):
        gl = [
            _glosa(db_session, 1),
            _con_letrero(db_session, 2, eps="COOSALUD EPS"),
            _con_letrero(db_session, 3, eps="COOSALUD EPS"),
        ]
        rec = _importacion(db_session, gl)
        r = client.get(f"/glosas/importar-recepcion/{rec}/excel-radicable")
        assert r.status_code == 200, r.text
        assert r.headers.get("x-glosas-sin-respuesta") == "2"
        nombres = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
        assert len(nombres) == 1 and "DMBUG" in nombres[0], nombres


class TestRutaDelHistorial:
    def test_dice_cuantas_quedaron_por_fuera(self, client, db_session):
        _glosa(db_session, 1)
        _con_letrero(db_session, 2)
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 200, r.text
        assert r.headers.get("x-glosas-sin-respuesta") == "1"
        ws = load_workbook(io.BytesIO(r.content)).active
        assert not _hay_letrero(_todo_el_texto(ws))

    def test_sin_ninguna_respuesta_es_un_error_claro(self, client, db_session):
        _con_letrero(db_session, 1)
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 409, r.text
        assert "contéstela antes de radicar" in r.json()["detail"]
        _con_letrero(db_session, 2)
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 409, r.text
        assert "Las 2 glosas" in r.json()["detail"]
        assert "contéstelas antes de radicar" in r.json()["detail"]


# ─── 4. Los PDF radicables ─────────────────────────────────────────────────


class TestPdfRadicables:
    def test_pdf_de_una_glosa_con_letrero_es_404_como_sin_dictamen(self, client, db_session):
        g = _con_letrero(db_session, 1)
        r = client.get(f"/glosas/{g.id}/dictamen.pdf")
        assert r.status_code == 404
        assert "no tiene dictamen" in r.json()["detail"]

    def test_el_generador_del_pdf_tampoco_acepta_el_letrero(self, db_session):
        from app.services.dictamen_pdf import generar_pdf_dictamen

        with pytest.raises(ValueError):
            generar_pdf_dictamen(_con_letrero(db_session, 1))

    def test_zip_omite_la_glosa_con_letrero(self, client, db_session):
        real = _glosa(db_session, 1)
        letrero = _con_letrero(db_session, 2)
        r = client.get(f"/glosas/lote/pdf-zip?ids={real.id},{letrero.id}")
        assert r.status_code == 200, r.text
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        pdfs = [n for n in zf.namelist() if n.endswith(".pdf")]
        assert pdfs == [f"respuesta_glosa_FAC-LET-1_{real.id}.pdf"]
        readme = zf.read("README.txt").decode("utf-8")
        assert "SIN dictamen" in readme and str(letrero.id) in readme

    def test_zip_solo_con_letreros_es_404(self, client, db_session):
        g = _con_letrero(db_session, 1)
        r = client.get(f"/glosas/lote/pdf-zip?ids={g.id}")
        assert r.status_code == 404

    def test_consolidado_lista_el_letrero_como_sin_responder(self, client, db_session):
        import pdfplumber

        real = _glosa(db_session, 1, factura="FAC-LET-CONS")
        letrero = _con_letrero(db_session, 2, factura="FAC-LET-CONS", valor_objetado=55000.0)
        r = client.get(f"/glosas/lote/consolidado.pdf?ids={real.id},{letrero.id}")
        assert r.status_code == 200, r.text
        with pdfplumber.open(io.BytesIO(r.content)) as doc:
            texto = re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in doc.pages))
        assert not _hay_letrero(texto)
        assert "Conceptos en este documento 1" in texto
        assert "55.000" in texto, "El concepto sin responder no sale en la portada."

    def test_consolidado_solo_con_letreros_es_404(self, client, db_session):
        g = _con_letrero(db_session, 1)
        r = client.get(f"/glosas/lote/consolidado.pdf?ids={g.id}")
        assert r.status_code == 404


# ─── 5. El bot de radicación en portales ───────────────────────────────────


def test_el_bot_no_radica_un_letrero(db_session):
    from app.services.radicacion_eps import motivo_no_radicable

    g = _con_letrero(db_session, 1, workflow_state="RESPONDIDA")
    assert "no hay nada que radicar" in (motivo_no_radicable(db_session, g) or "")


# ─── 6. Las pantallas que bajan el radicable avisan ────────────────────────


class TestLasPantallasAvisan:
    def test_importar_recepcion_muestra_cuantas_quedaron_por_fuera(self):
        from app.services.excel_radicable import ENCABEZADO_SIN_RESPUESTA

        html = (RAIZ / "static" / "importar-recepcion.html").read_text(encoding="utf-8")
        assert ENCABEZADO_SIN_RESPUESTA in html
        assert "contéstelas antes de radicar" in html

    def test_el_historial_muestra_cuantas_quedaron_por_fuera(self):
        from app.services.excel_radicable import ENCABEZADO_SIN_RESPUESTA

        html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        inicio = html.index("async function exportXLSX(")
        cuerpo = html[inicio : html.index("\n}\n", inicio)]
        assert ENCABEZADO_SIN_RESPUESTA in cuerpo
        assert "contéstelas antes de radicar" in cuerpo
        # Un 409 trae el porqué en «detail»: la pantalla lo muestra, no solo el número.
        assert "detail" in cuerpo
