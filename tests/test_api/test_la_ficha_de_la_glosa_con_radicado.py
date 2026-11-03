"""La ficha de la glosa se caía si la glosa importada traía «radicado».

29-10-2026, al armar el plan de la página nueva (`docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`,
sección 3.5). `GET /glosas/{id}` declara en su contrato `radicado_info` como un
diccionario (`GlosaExpedienteOut`), pero la base lo guarda como texto
(`historial.radicado_info`, String(200)), y la importación de recepción escribe
ahí el texto de la columna RADICADO de la hoja (`recepcion_service.py`). Con
cualquier texto, la respuesta no pasaba la validación y el motor contestaba
error 500.

Esa ruta es la que usan «Responder» en Mis glosas y la vista dividida: una glosa
así no se podía abrir. No se sabe si las hojas reales de recepción traen esa
columna; si la traen, el arreglo las destapa.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord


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

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="coordinacion@hus.gov.co", rol="COORDINADOR", activo=1
    )
    # Sin `with`: no se corre el arranque de producción (ver tests/test_api/conftest.py).
    # Los errores del servidor salen como respuesta 500, que es lo que se mide.
    c = TestClient(app, raise_server_exceptions=False)
    try:
        yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_usuario_actual, None)


def _glosa_importada(db, radicado_info):
    """Como la deja la importación de recepción: sin dictamen, sin código en la
    cabecera, con lo que traía la hoja."""
    g = GlosaRecord(
        eps="ENTIDAD DE PRUEBA",
        paciente="N/A",
        factura="HUS0000999001",
        valor_objetado=150000,
        etapa="GLOSA INICIAL",
        estado="PENDIENTE",
        creado_en=ahora_utc(),
        radicado_info=radicado_info,
    )
    db.add(g)
    db.commit()
    return g.id


@pytest.mark.parametrize(
    "radicado",
    [
        "RAD-2026-000123",
        "OBSERVACIÓN: GLOSA RATIFICADA POR LA EPS",
    ],
)
def test_la_glosa_con_radicado_se_abre(client, db_session, radicado):
    glosa_id = _glosa_importada(db_session, radicado)
    r = client.get(f"/glosas/{glosa_id}")
    assert r.status_code == 200, r.text[:300]
    assert r.json()["radicado_info"] == radicado


def test_la_glosa_sin_radicado_sigue_abriendo(client, db_session):
    glosa_id = _glosa_importada(db_session, None)
    r = client.get(f"/glosas/{glosa_id}")
    assert r.status_code == 200, r.text[:300]
    assert r.json()["radicado_info"] is None


def test_el_contrato_dice_lo_mismo_que_la_base():
    """El contrato tiene que aceptar lo que la base guarda: texto."""
    from app.models.schemas import GlosaExpedienteOut

    e = GlosaExpedienteOut.model_validate({"id": 1, "radicado_info": "RAD-2026-000123"})
    assert e.radicado_info == "RAD-2026-000123"
