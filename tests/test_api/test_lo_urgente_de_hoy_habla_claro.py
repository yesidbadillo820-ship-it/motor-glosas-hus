"""«Lo urgente de hoy» cuenta como Vencimientos y le habla de usted al auditor.

27-10-2026, revisión de la pantalla «Consulta Normativa y Liquidador» (el recuadro
de alertas sale ahí). Comprobado por HTTP:
- contaba las críticas con el `dias_restantes` guardado, que se escribe al
  importar y nadie recalcula: una glosa recibida hace un mes salía tranquila;
- no tenía por cerradas RADICADA_EN_EPS, RESUELTA ni PARCIALMENTE_ACEPTADA, que
  Vencimientos sí (`motor_vencimientos.ESTADOS_CERRADOS`);
- con el mes sin decisiones decía «Pasaste de 100.0% a 0.0%»;
- mezclaba el vos («Cerrá», «Atendé») con el tú y el usted (G-16 manda usted),
  decía «SLA», prometía «se archivan automáticamente» —ningún código lo hace— y
  le mostraba rutas internas («Revisa /yo/eps-mejor-rendimiento»);
- el valor en juego salía con comas: «$10,000,000».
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
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="alice@hus.com", nombre="Alice", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db, **campos):
    datos = dict(
        eps="X",
        paciente="X",
        codigo_glosa="C",
        valor_objetado=1000,
        etapa="X",
        estado="RADICADA",
        creado_en=ahora_utc(),
        gestor_nombre="Alice",
        dias_restantes=10,
    )
    datos.update(campos)
    db.add(GlosaRecord(**datos))
    db.commit()


def _acciones(client) -> dict:
    r = client.get("/usuarios/yo/asistente-proactivo")
    assert r.status_code == 200, r.text
    return {a["tipo"]: a for a in r.json()["acciones"]}


def test_el_plazo_se_cuenta_hoy_y_no_el_dia_que_se_importo(client, db_session):
    # Guardada con 10 días al importarla, recibida hace dos meses: hoy ya se
    # venció. 04-11-2026: antes el plazo vivo se topaba en 0 y esta glosa salía
    # como crítica («IMPORTANTE»), no como vencida. Con 60 días, y no 31, la
    # prueba no depende de los festivos del mes.
    _glosa(db_session, dias_restantes=10, fecha_recepcion=ahora_utc() - timedelta(days=60))
    acciones = _acciones(client)
    assert acciones["URGENTE"]["count"] == 1
    assert "IMPORTANTE" not in acciones


def test_la_radicada_en_la_eps_no_compite_contra_el_reloj(client, db_session):
    _glosa(db_session, dias_restantes=1, estado="RADICADA_EN_EPS")
    _glosa(db_session, dias_restantes=-4, estado="PARCIALMENTE_ACEPTADA")
    assert set(_acciones(client)) == {"OK"}


def test_un_mes_sin_decisiones_no_es_una_caida(client, db_session):
    for n in range(3):
        g = GlosaRecord(
            eps="X",
            paciente="X",
            codigo_glosa="C",
            valor_objetado=1000,
            etapa="X",
            estado="LEVANTADA",
            creado_en=ahora_utc(),
            gestor_nombre="Alice",
            dias_restantes=10,
            factura=f"HUS{n}",
        )
        g.fecha_decision_eps = ahora_utc().replace(day=1) - timedelta(days=3)
        db_session.add(g)
    db_session.commit()
    assert "MEJORAR" not in _acciones(client)


def test_le_habla_de_usted_y_sin_promesas_ni_rutas(client, db_session):
    _glosa(db_session, dias_restantes=-5)
    _glosa(db_session, dias_restantes=2)
    _glosa(db_session, dias_restantes=10, valor_objetado=10_000_000)
    acciones = _acciones(client)
    assert {"URGENTE", "IMPORTANTE", "OPORTUNIDAD"} <= set(acciones)
    texto = " ".join(a["mensaje"] + " " + a["accion_recomendada"] for a in acciones.values())
    for prohibido in (
        "Cerrá",
        "Atendé",
        "SLA",
        "automáticamente",
        "/yo/",
        "/casos-",
        "Tus ",
        "Abre ",
        "Pide ",
    ):
        assert prohibido not in texto, prohibido
    assert "$10.000.000" in acciones["OPORTUNIDAD"]["mensaje"]
