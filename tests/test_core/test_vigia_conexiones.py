"""El vigía de conexiones dice quién tiene tomadas las conexiones a la base.

26-10-2026, caso real en el PC: a las 9:46 se acabaron las 15 conexiones y el
registro no decía quién las tenía. Ver app/core/vigia_conexiones.py.
"""

from __future__ import annotations

import logging

from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool

from app.core.vigia_conexiones import peticion_actual, vigilar


def _motor(tmp_path, tamano=2, extra=1):
    return create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}",
        poolclass=QueuePool,
        pool_size=tamano,
        max_overflow=extra,
        connect_args={"check_same_thread": False},
    )


def test_cuando_se_acaban_dice_quien_las_tiene(tmp_path, caplog):
    eng = _motor(tmp_path, tamano=3, extra=2)  # 5 en total: avisa con 2 ocupadas
    vigia = vigilar(eng, aviso_cada_s=0)
    assert vigia is not None and vigia.capacidad == 5
    conexiones = []
    with caplog.at_level(logging.WARNING, logger="motor_glosas"):
        for ruta in ("GET /inteligencia/diagnostico", "GET /notificaciones/badge"):
            marca = peticion_actual.set(ruta)
            try:
                c = eng.connect()
                c.execute(text("select 1"))
                conexiones.append(c)
            finally:
                peticion_actual.reset(marca)
    avisos = [r.getMessage() for r in caplog.records if "[CONEXIONES]" in r.getMessage()]
    assert avisos, "no avisó con las conexiones por acabarse"
    ultimo = avisos[-1]
    assert "2 de 5 conexiones" in ultimo
    # De la más vieja a la más nueva.
    assert ultimo.index("GET /inteligencia/diagnostico") < ultimo.index("GET /notificaciones/badge")
    for c in conexiones:
        c.close()
    assert vigia.ocupadas() == []
    eng.dispose()


def test_lo_que_no_viene_de_una_peticion_se_nombra_por_su_hilo(tmp_path):
    eng = _motor(tmp_path)
    vigia = vigilar(eng)
    with eng.connect() as c:
        c.execute(text("select 1"))
        ((quien, _),) = vigia.ocupadas()
    assert quien.startswith("tarea de fondo (")
    eng.dispose()


def test_no_llena_el_registro_en_pleno_atasco(tmp_path, caplog):
    eng = _motor(tmp_path, tamano=3, extra=2)
    vigilar(eng, aviso_cada_s=3600)
    conexiones = []
    with caplog.at_level(logging.WARNING, logger="motor_glosas"):
        for _ in range(5):
            c = eng.connect()
            c.execute(text("select 1"))
            conexiones.append(c)
    assert sum("[CONEXIONES]" in r.getMessage() for r in caplog.records) == 1
    for c in conexiones:
        c.close()
    eng.dispose()


def test_un_pool_sin_tamano_fijo_no_se_vigila():
    from sqlalchemy.pool import StaticPool

    eng = create_engine("sqlite://", poolclass=StaticPool)
    assert vigilar(eng) is None


def test_la_marca_de_la_peticion_llega_al_hilo_de_la_ruta():
    """La ruta corre en otro hilo: la marca tiene que viajar con ella."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api.deps import get_usuario_actual
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import UsuarioRecord

    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    vistas = []

    def db_que_anota():
        vistas.append(peticion_actual.get())
        yield sesion

    app.dependency_overrides[get_db] = db_que_anota
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="a@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        r = TestClient(app).get("/analytics/")
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        eng.dispose()
    assert r.status_code == 200, r.text
    assert vistas == ["GET /analytics/"]
