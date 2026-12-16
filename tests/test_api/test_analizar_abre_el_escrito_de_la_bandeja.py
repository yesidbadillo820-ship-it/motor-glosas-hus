"""«Analizar» abre la glosa con el mismo escrito que muestra la Bandeja.

01-12-2026, HUS0000577048 (PPL). La glosa del libro tenía el letrero de «requiere
soportes» (más de $ 2 millones) y sus seis conceptos ya estaban contestados con la
respuesta de la médica. La ficha de la Bandeja mostraba ese escrito, el de los
conceptos (`bandeja_glosas._escrito_guardado`), y «Abrir en Analizar» pintaba el
letrero. Yesid: «SI YO YA LA TENGO CONTESTADA PORQUE CUANDO SE ABRE EN ANALIZAR SALE
SIN EL CONTENIDO QUE YA TRAE DESDE BANDEJA DE GLOSAS».

`GET /glosas/{id}` trae ahora `escrito_guardado` y `escrito_fuente` con la misma regla
de la ficha, y la pantalla pinta ese escrito cuando viene.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord

LETRERO = (
    "📄 GLOSA REQUIERE SOPORTES — pendiente de análisis con IA\n\nCódigo: —\nMotivo: Glosa de "
    "alta cuantía ($4,791,295, >$2M) — regla del coordinador: requiere verificación manual del "
    "gestor con expediente completo antes de radicar respuesta a la EPS."
)
TEXTO_1 = (
    "<div>ESE HUS NO ACEPTA LA GLOSA CL0101: LA ESTANCIA EN UCI ESTÁ JUSTIFICADA EN LA "
    "EVOLUCIÓN DEL 26 DE SEPTIEMBRE (FOLIO 12).</div>"
)
TEXTO_2 = (
    "<div>ESE HUS NO ACEPTA LA GLOSA CL0801: LA VITAMINA B12 SE PIDIÓ POR LA ANEMIA "
    "DOCUMENTADA EN LA HISTORIA CLÍNICA (FOLIO 30).</div>"
)
HTML = Path(__file__).resolve().parents[2] / "static" / "index.html"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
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

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    c = TestClient(app, raise_server_exceptions=False)
    try:
        yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_usuario_actual, None)


def _libro(db, dictamen: str, generado=None) -> GlosaRecord:
    g = GlosaRecord(
        eps="ENTIDAD DE PRUEBA",
        paciente="N/A",
        factura="HUS0000990077",
        valor_objetado=3_000_000,
        etapa="RESPUESTA A GLOSA",
        estado="REQUIERE_SOPORTES",
        creado_en=ahora_utc(),
        dictamen=dictamen,
        dictamen_generado_en=generado,
    )
    db.add(g)
    db.commit()
    return g


def _concepto(db, libro, codigo: str, valor: float, texto=None, cuando=None) -> None:
    db.add(
        ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=libro.factura,
            codigo_glosa=codigo,
            valor_objetado=valor,
            dictamen_html=texto,
            respondido_en=cuando,
        )
    )
    db.commit()


class TestLaRuta:
    def test_con_el_letrero_trae_el_escrito_de_los_conceptos(self, client, db_session):
        libro = _libro(db_session, LETRERO)
        _concepto(db_session, libro, "CL0101", 2_000_000, TEXTO_1, ahora_utc())
        _concepto(db_session, libro, "CL0801", 1_000_000, TEXTO_2, ahora_utc())
        r = client.get(f"/glosas/{libro.id}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["dictamen"] == LETRERO  # lo de la glosa no se toca
        assert d["escrito_fuente"] == "los conceptos de la glosa"
        assert TEXTO_1 in d["escrito_guardado"] and TEXTO_2 in d["escrito_guardado"]

    def test_con_su_propio_escrito_mas_nuevo_no_trae_otro(self, client, db_session):
        propio = (
            "<div>"
            + "ESCRITO PROPIO DE LA GLOSA, MÁS NUEVO QUE EL DE LOS CONCEPTOS. " * 3
            + "</div>"
        )
        libro = _libro(db_session, propio, generado=ahora_utc())
        _concepto(db_session, libro, "CL0101", 2_000_000, TEXTO_1, ahora_utc() - timedelta(days=2))
        d = client.get(f"/glosas/{libro.id}").json()
        assert d["escrito_fuente"] is None and d["escrito_guardado"] is None
        assert d["dictamen"] == propio

    def test_sin_conceptos_contestados_queda_el_letrero(self, client, db_session):
        libro = _libro(db_session, LETRERO)
        _concepto(db_session, libro, "CL0101", 2_000_000)
        d = client.get(f"/glosas/{libro.id}").json()
        assert d["escrito_fuente"] is None and d["escrito_guardado"] is None


def _responder_glosa() -> str:
    t = HTML.read_text(encoding="utf-8")
    i = t.index("async function responderGlosa(id){")
    return t[i : t.index("\nasync function ", i + 10)]


class TestLaPantalla:
    def test_pinta_el_escrito_de_la_bandeja_cuando_viene(self):
        f = _responder_glosa()
        assert "g.escrito_fuente" in f and "g.escrito_guardado" in f
        assert re.search(r"_dictTxt = \(_escritoDeFuera \? String\(g\.escrito_guardado\)", f)
        # Con ese escrito no sale el letrero de «requiere soportes».
        assert "var _esRequiereSoportes = !_escritoDeFuera &&" in f
        assert "el mismo de la Bandeja" in f

    def test_no_ofrece_corregir_a_mano_el_escrito_de_los_conceptos(self):
        f = _responder_glosa()
        assert (
            "_esRequiereSoportes || _escritoDeFuera ? '' : '<button type=\"button\" class=\"btn-sm ghost\" data-pa-accion=\"abrir-corregir-amano\""
            in f
        )
