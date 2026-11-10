"""La ruta de las cifras del mes para el Inicio (10-11-2026).

Solo recibe y responde: el trabajo se prueba en
tests/test_services/test_inicio_del_mes.py. Aquí, que la ruta exista, que pida
sesión y que pase la entidad de la barra de arriba.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_bogota
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord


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

    usuario = UsuarioRecord(id=1, email="gestor@hus.test", nombre="Gestor", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_trae_las_tres_piezas(cliente):
    r = cliente.get("/inicio/cifras-del-mes")
    assert r.status_code == 200, r.text
    d = r.json()
    assert {"mes", "etiqueta", "embudo", "normas", "caso"} <= set(d)
    assert d["embudo"]["facturado"]["sin_dato"]


def test_pasa_la_entidad(cliente, db_session):
    # El día de Bogotá, como lo cuenta el motor (no el del contenedor).
    hoy = ahora_bogota().replace(tzinfo=None)
    for eps, valor in (("NUEVA EPS", 100_000), ("SANITAS", 70_000)):
        db_session.add(
            GlosaRecord(eps=eps, factura="HUS1", valor_objetado=valor, fecha_recepcion=hoy)
        )
    db_session.commit()
    todo = cliente.get("/inicio/cifras-del-mes").json()["embudo"]["glosado"]["valor"]
    sanitas = cliente.get("/inicio/cifras-del-mes?entidad=sanitas").json()
    assert sanitas["entidad"] == "sanitas"
    assert sanitas["embudo"]["glosado"]["valor"] == 70_000 and todo == 170_000


def test_sin_sesion_no(db_session):
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    try:
        with TestClient(app) as c:
            assert c.get("/inicio/cifras-del-mes").status_code == 401
    finally:
        app.dependency_overrides.clear()
