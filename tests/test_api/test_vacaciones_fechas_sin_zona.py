"""Las vacaciones con delegado no tumban la asignación ni la lista de vacaciones.

26-10-2026. En el PC, «/usuarios/yo/asistente-proactivo» daba 500 cada 5
minutos con «can't compare offset-naive and offset-aware datetimes»: SQLite
devuelve las fechas sin zona y el código las comparaba contra «ahora» con zona.
El mismo defecto estaba, todavía sin estallar, en otros dos sitios que comparan
las fechas de vacaciones: la asignación en bloque (que manda las glosas al
delegado) y la lista de quién está de vacaciones. La recepción ya se protegía.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import UsuarioRecord


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    # Como las guarda el motor en SQLite: hora universal, sin zona.
    s.add(
        UsuarioRecord(
            email="ana@hus.gov.co",
            nombre="ANA",
            rol="AUDITOR",
            activo=1,
            vacaciones_desde=(ahora_utc() - timedelta(days=1)).replace(tzinfo=None),
            vacaciones_hasta=(ahora_utc() + timedelta(days=5)).replace(tzinfo=None),
            delega_a_email="luis@hus.gov.co",
        )
    )
    s.commit()
    s.expire_all()  # que se lean de la base, sin zona
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


def test_la_asignacion_va_al_delegado(db):
    from app.api.routers.glosas import _resolver_destino_con_vacaciones

    assert _resolver_destino_con_vacaciones(db, "ana@hus.gov.co") == ("luis@hus.gov.co", True)


def test_la_lista_de_vacaciones_contesta(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    coordinador = UsuarioRecord(id=99, email="coord@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: coordinador
    try:
        r = TestClient(app).get("/usuarios/en-vacaciones")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text
    texto = r.text
    assert "ana@hus.gov.co" in texto and '"activa_ahora":true' in texto.replace(" ", "")
