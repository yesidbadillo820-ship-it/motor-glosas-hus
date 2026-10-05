"""Lo que comparten las pruebas de los servicios del motor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def banco_hus():
    """Una base en memoria con las plantillas reales de `data/plantillas_hus_base.json`.

    La usan las pruebas de la ARL del caso 5 y las de los regímenes propios de la
    batería del 30-09-2026: el banco de verdad, sin tocar la base del hospital.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base
    from app.models.db import PlantillaGoldRecord

    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    s = Sesion()
    archivo = RAIZ / "data" / "plantillas_hus_base.json"
    for f in json.loads(archivo.read_text(encoding="utf-8"))["plantillas"]:
        s.add(
            PlantillaGoldRecord(
                eps=f["eps"],
                codigo_glosa=f["codigo_glosa"],
                titulo=f["titulo"],
                tipo=f.get("tipo"),
                argumento=f["argumento"],
                activa=1,
                usos=0,
            )
        )
    s.commit()
    s.close()
    try:
        yield Sesion
    finally:
        eng.dispose()
