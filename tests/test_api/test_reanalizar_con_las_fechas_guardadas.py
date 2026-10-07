"""«Re-analizar» con las fechas guardadas de la glosa (decisión de Yesid, 07-10-2026).

«Re-analizar» (`/glosas/{id}/reanalizar`) mandaba la glosa al motor sin sus
fechas: «ya pasaron los chequeos al crear». Desde el 05-10 la fecha también
decide qué contrato rige y, sin ella, el escrito sale NO LISTO por «falta la
fecha del servicio». La repetición de las glosas grabadas del 07-10 lo mostró
en 143 glosas del Dispensario. Ahora va con las guardadas, como el análisis de
pendientes en lote; si con ellas la glosa resulta extemporánea, sale el texto
de extemporaneidad (aprobado).
"""

from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord

TEXTO = (
    "TA0201 - SE LIQUIDA A LA TARIFA DEL CONTRATO - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 16.209"
)


@pytest.fixture
def sesion():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    try:
        yield s
    finally:
        s.close()
        motor.dispose()


def _glosa(sesion, **fechas):
    from app.repositories.glosa_repository import GlosaRepository

    g = GlosaRepository(sesion).crear(
        eps="DISPENSARIO MEDICO",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=16209.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>ANTES</p>",
        dias_restantes=10,
        factura="HUS0000999701",
        texto_glosa_original=TEXTO,
    )
    for campo, valor in fechas.items():
        setattr(g, campo, valor)
    sesion.commit()
    return g


def _reanalizar(sesion, monkeypatch, glosa_id: int) -> list:
    import app.api.routers.glosas as rg
    import app.services.tarifa_lookup_service as tls
    from app.api.deps import get_auditor_o_superior
    from app.main import app
    from app.services.rate_limit_ia import consumir_cupo_ia

    recibido: list = []

    class _Servicio:
        def __init__(self, **k):
            pass

        async def analizar(self, data, *a, **k):
            recibido.append(data)
            return SimpleNamespace(dictamen="<p>NUEVO</p>", tipo="IA", modelo_ia="stub", score=50.0)

    monkeypatch.setattr(rg, "GlosaService", _Servicio)
    monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda **k: None)
    usuario = UsuarioRecord(id=1, email="prueba@prueba.local", nombre="P", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([sesion]).__next__()
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[consumir_cupo_ia] = lambda: None
    try:
        with TestClient(app) as cliente:
            r = cliente.post(f"/glosas/{glosa_id}/reanalizar", json={})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text
    return recibido


def test_va_con_las_fechas_guardadas(sesion, monkeypatch):
    g = _glosa(
        sesion,
        fecha_radicacion_factura=datetime(2026, 9, 15, 0, 1),
        fecha_recepcion=datetime(2026, 10, 1),
    )
    recibido = _reanalizar(sesion, monkeypatch, g.id)
    assert [(d.fecha_radicacion, d.fecha_recepcion) for d in recibido] == [
        (date(2026, 9, 15), date(2026, 10, 1))
    ]


def test_sin_fechas_guardadas_como_antes(sesion, monkeypatch):
    g = _glosa(sesion)
    recibido = _reanalizar(sesion, monkeypatch, g.id)
    assert [(d.fecha_radicacion, d.fecha_recepcion) for d in recibido] == [(None, None)]


def test_fechas_que_no_cuadran_no_impiden_el_reanalisis(sesion, monkeypatch):
    """La recepción antes de la radicación: se re-analiza sin ellas, como antes."""
    g = _glosa(
        sesion,
        fecha_radicacion_factura=datetime(2026, 10, 1),
        fecha_recepcion=datetime(2026, 9, 15),
    )
    recibido = _reanalizar(sesion, monkeypatch, g.id)
    assert [(d.fecha_radicacion, d.fecha_recepcion) for d in recibido] == [(None, None)]


def test_la_fecha_sola_de_una_columna_con_hora():
    from app.api.routers.glosas import _solo_la_fecha

    assert _solo_la_fecha(datetime(2026, 9, 15, 0, 1)) == "2026-09-15"
    assert _solo_la_fecha(date(2026, 9, 15)) == "2026-09-15"
    assert _solo_la_fecha(None) is None
