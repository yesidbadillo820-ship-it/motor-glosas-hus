"""La ficha del pagador en la Bandeja (F3 del plan único, 02-12-2026).

`GET /bandeja-glosas/{id}/ficha-del-pagador`:
  · trae los cinco campos (formato, soportes, canal, plazo y cláusula), cada
    renglón con el archivo de donde salió;
  · busca a la entidad con los nombres y el NIT de la glosa, como la ventana de
    «Marcar radicada»;
  · mira el contrato en la fecha de radicación de la factura, si no en la de
    recepción, si no hoy, y lo dice (P-45);
  · la entidad que no está en ningún registro dice «Sin ficha»: ni tarjeta
    vacía ni error;
  · una glosa que no existe, o una copia oculta, da 404.

Las facturas son de juguete. FAMISANAR y su NIT son los reales del motor.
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
from app.models.db import GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)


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
        eps="FAMISANAR",
        tercero_nombre="FAMISANAR S A S",
        tercero_nit="830003564",
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000990401",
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


def test_trae_los_cinco_campos_con_su_archivo(cliente, db_session):
    g = _glosa(db_session)
    r = cliente.get(f"/bandeja-glosas/{g.id}/ficha-del-pagador")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["con_ficha"] is True and d["sin_ficha"] is None
    assert d["nit"] == "830003564"
    assert [c["clave"] for c in d["campos"]] == [
        "formato",
        "soportes",
        "canal",
        "plazo",
        "clausula",
    ]
    for campo in d["campos"]:
        for renglon in campo["renglones"]:
            assert renglon["archivo"], (campo["clave"], renglon)
    canal = next(c for c in d["campos"] if c["clave"] == "canal")
    assert canal["renglones"][0]["texto"] == "Por correo."
    assert "hallada por el NIT" in canal["renglones"][0]["detalle"]


def test_el_contrato_se_mira_en_la_radicacion_y_si_no_en_la_recepcion(cliente, db_session):
    con_radicacion = _glosa(db_session)
    sin_radicacion = _glosa(db_session, factura="HUS0000990402", fecha_radicacion_factura=None)
    for g, dice in (
        (con_radicacion, "03/11/2026, la fecha de radicación de la factura"),
        (sin_radicacion, "20/11/2026, la fecha de recepción de la glosa"),
    ):
        d = cliente.get(f"/bandeja-glosas/{g.id}/ficha-del-pagador").json()
        clausula = next(c for c in d["campos"] if c["clave"] == "clausula")
        assert dice in clausula["renglones"][0]["detalle"]
        assert "no es la fecha del servicio, P-45" in clausula["renglones"][0]["detalle"]


def test_la_entidad_sin_perfil_dice_sin_ficha(cliente, db_session):
    g = _glosa(
        db_session,
        eps="ENTIDAD DE PRUEBA QUE NO EXISTE S.A.S.",
        tercero_nombre="ENTIDAD DE PRUEBA QUE NO EXISTE S.A.S.",
        tercero_nit="",
    )
    r = cliente.get(f"/bandeja-glosas/{g.id}/ficha-del-pagador")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["con_ficha"] is False
    assert d["sin_ficha"].startswith("Sin ficha")
    assert d["campos"] == [] and d["revisados"]


def test_la_glosa_que_no_existe_o_la_copia_oculta_dan_404(cliente, db_session):
    assert cliente.get("/bandeja-glosas/999999/ficha-del-pagador").status_code == 404
    oculta = _glosa(db_session, factura="HUS0000990403", estado="DUPLICADA_OCULTA")
    assert cliente.get(f"/bandeja-glosas/{oculta.id}/ficha-del-pagador").status_code == 404
