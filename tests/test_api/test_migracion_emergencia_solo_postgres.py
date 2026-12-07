"""POST /admin/migracion-emergencia solo sirve en PostgreSQL, y en SQLite lo dice.

Auditoría de Yesid, 07-12-2026 (hallazgo 4.5): la ruta lee `information_schema` y
hace `ALTER TABLE historial ALTER COLUMN ... TYPE VARCHAR(300)`, que es de
PostgreSQL. El motor del PC corre en SQLite, donde la ruta no podía hacer nada y
respondía 200 con un error adentro: «código muerto que parece vivo». Desde ese día
responde 409 antes de tocar la base, con un mensaje que dice por qué.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_password_hash
from app.database import Base, get_db
from app.models.db import UsuarioRecord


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
    from app.api.deps import get_admin
    from app.main import app

    admin = UsuarioRecord(
        id=1,
        email="root@hus.gov.co",
        rol="SUPER_ADMIN",
        activo=1,
        password_hash=get_password_hash("xxxx"),
    )
    db_session.add(admin)
    db_session.commit()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_admin] = lambda: admin
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_en_sqlite_responde_409_y_dice_por_que(client):
    r = client.post("/admin/migracion-emergencia")
    assert r.status_code == 409, r.text
    detalle = r.json()["detail"]
    assert "solo sirve en PostgreSQL" in detalle and "sqlite" in detalle
    assert "No se cambió nada" in detalle


def test_en_sqlite_no_toca_la_tabla(client, db_session):
    """Las columnas de `historial` quedan como estaban."""
    antes = {
        c["name"]: str(c["type"]) for c in inspect(db_session.get_bind()).get_columns("historial")
    }
    client.post("/admin/migracion-emergencia")
    despues = {
        c["name"]: str(c["type"]) for c in inspect(db_session.get_bind()).get_columns("historial")
    }
    assert despues == antes
