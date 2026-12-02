"""El reloj de los cinco hitos en la ficha de la Bandeja (F1, PU-30).

`GET /bandeja-glosas/{id}/reloj`:
  · con la bandera RELOJ_CINCO_HITOS apagada (PU-30.5) dice «encendido: false»
    y no calcula nada;
  · encendida, toma todas las glosas de la factura sin las copias ocultas, y la
    fecha de la factura de la radicación de cuentas (CxC.Fecha, PU-30.1).

Las facturas y las fechas son de juguete.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, RadicacionCuentaRecord, UsuarioRecord
from app.services import motor_vencimientos as mv

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
FACTURA = "HUS0000990301"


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
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**GESTOR)
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura=FACTURA,
        codigo_glosa="TA0801",
        valor_objetado=150000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RADICADA",
        creado_en=ahora_utc(),
        auditor_email=GESTOR["email"],
        fecha_radicacion_factura=datetime(2026, 11, 3),
        fecha_recepcion=datetime(2026, 11, 20),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def test_con_la_bandera_apagada_no_calcula_nada(cliente, db_session, monkeypatch):
    monkeypatch.delenv(mv.RELOJ_CINCO_HITOS, raising=False)
    g = _glosa(db_session)
    r = cliente.get(f"/bandeja-glosas/{g.id}/reloj")
    assert r.status_code == 200
    assert r.json() == {
        "encendido": False,
        "factura": None,
        "glosas": 0,
        "urgencia": None,
        "texto": None,
        "manda": None,
        "hitos": [],
    }


def test_encendido_trae_la_factura_entera_sin_copias_ocultas(cliente, db_session, monkeypatch):
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, "1")
    g = _glosa(db_session)
    _glosa(db_session, codigo_glosa="SO0101")
    _glosa(db_session, codigo_glosa="SO0101", estado="DUPLICADA_OCULTA")
    _glosa(db_session, factura="HUS0000990999")  # otra factura
    db_session.add(
        RadicacionCuentaRecord(factura=FACTURA, envio="E-1", f_factura=datetime(2026, 10, 28))
    )
    db_session.commit()

    r = cliente.get(f"/bandeja-glosas/{g.id}/reloj")
    assert r.status_code == 200
    d = r.json()
    assert d["encendido"] is True
    assert d["factura"] == FACTURA
    assert d["glosas"] == 2
    assert [h["clave"] for h in d["hitos"]] == [
        "radicar",
        "formular",
        "responder",
        "decidir",
        "pagar",
    ]
    radicar = d["hitos"][0]
    assert radicar["inicio"] == "2026-10-28"  # la fecha de la factura (CxC.Fecha)
    assert radicar["cumplido_en"] == "2026-11-03"
    assert radicar["estado"] == "a_tiempo"
    assert d["hitos"][2]["cuantas"] in ({"corriendo": 2}, {"vencido": 2})


def test_sin_la_fecha_de_la_factura_lo_dice(cliente, db_session, monkeypatch):
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, "1")
    g = _glosa(db_session)
    radicar = cliente.get(f"/bandeja-glosas/{g.id}/reloj").json()["hitos"][0]
    assert radicar["estado"] == "sin_dato"
    assert radicar["texto"] == "Sin fecha de la factura."


def test_la_glosa_que_no_existe_es_404(cliente, db_session, monkeypatch):
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, "1")
    oculta = _glosa(db_session, estado="DUPLICADA_OCULTA")
    assert cliente.get("/bandeja-glosas/99999/reloj").status_code == 404
    assert cliente.get(f"/bandeja-glosas/{oculta.id}/reloj").status_code == 404
