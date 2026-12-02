"""La ficha de la Bandeja trae el sello de cada ítem (F2 del plan único, PU-32).

`GET /bandeja-glosas/{id}`: cada concepto de `conceptos_glosa` lleva su sello
(verificado, no verificado, refutado, el escrito cambió o sin sello). La glosa sin
ítems no lleva sello: no entra en el indicador 3.

Las facturas y los escritos son de juguete.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado as vg

COORDINACION = dict(
    id=3, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
ESCRITO = "<p>Se responde la glosa con la epicrisis, folio 3. Resolución 2284 de 2023.</p>" * 4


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
def cliente(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**COORDINACION)
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="EPS DE PRUEBA",
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000990601",
        codigo_glosa="SO0101",
        valor_objetado=200000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RADICADA",
        creado_en=ahora_utc(),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def test_cada_item_trae_su_sello(cliente, db_session):
    g = _glosa(db_session)
    sellado = ConceptoGlosaRecord(
        glosa_id=g.id,
        factura=g.factura,
        codigo_glosa="SO0101",
        valor_objetado=150000,
        dictamen_html=ESCRITO,
        sello_evidencia=vg.VERIFICADO,
        sello_motivo="Cada soporte que pide la glosa se halló en un PDF radicado.",
        sello_soportes=json.dumps(
            [{"documento": "LA EPICRISIS", "archivo": "FACTURA_PRUEBA_EPI.pdf", "pagina": 3}]
        ),
        sello_huella=vg.huella(ESCRITO),
        sello_en=ahora_utc(),
    )
    viejo = ConceptoGlosaRecord(
        glosa_id=g.id,
        factura=g.factura,
        codigo_glosa="SO0102",
        valor_objetado=50000,
        dictamen_html=ESCRITO,
    )
    db_session.add_all([sellado, viejo])
    db_session.commit()

    r = cliente.get(f"/bandeja-glosas/{g.id}")
    assert r.status_code == 200, r.text
    uno, otro = r.json()["conceptos"]
    assert uno["sello"]["estado"] == vg.VERIFICADO
    assert uno["sello"]["soportes"] == [
        {"documento": "LA EPICRISIS", "archivo": "FACTURA_PRUEBA_EPI.pdf", "pagina": 3}
    ]
    assert otro["sello"]["estado"] == vg.SIN_SELLO


def test_la_glosa_sin_items_no_lleva_sello(cliente, db_session):
    g = _glosa(db_session, factura="HUS0000990602", dictamen=ESCRITO)
    r = cliente.get(f"/bandeja-glosas/{g.id}")
    assert r.status_code == 200, r.text
    (unico,) = r.json()["conceptos"]
    assert unico["sello"] is None
