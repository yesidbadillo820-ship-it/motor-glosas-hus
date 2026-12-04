"""«Marcar radicada» saca la glosa del reloj de plazos (25-11-2026, tarea 50).

La #9449 (PROTEGER) se marcó radicada el 25-11 y siguió saliendo «crítica» en «Lo
urgente de hoy». El botón le ponía `workflow_state = "RADICADA"`, el estado con que nace
toda glosa («recién recibida, esperando respuesta HUS», `/glosas/estados`, y el valor
por defecto de la columna). El robot de radicación la deja en RADICADA_EN_EPS, que el
reloj sí da por cerrada (`motor_vencimientos.ESTADOS_CERRADOS`). Ahora el botón también.

Las que ya se habían marcado se corrigen al arrancar el motor
(`radicacion_eps.corregir_las_marcadas_a_mano`): una sola vez cada una, con su renglón
en la auditoría. Las glosas son inventadas.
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
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import radicacion_eps as R
from app.services.motor_vencimientos import esta_en_juego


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

    yo = UsuarioRecord(id=1, email="coord@hus.com", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: yo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="PROTEGER EPS S.A.S.",
        factura="HUS0000999949",
        codigo_glosa="TA0101",
        valor_objetado=1_012_500,
        etapa="OBJECION",
        estado="RESPONDIDA",
        workflow_state="RADICADA",
        dictamen="<p>ESE HUS NO ACEPTA LA GLOSA TA0101 Y SOLICITA SU LEVANTAMIENTO.</p>",
        fecha_recepcion=ahora_utc() - timedelta(days=12),
        creado_en=ahora_utc(),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


class TestElBoton:
    def test_la_deja_radicada_en_la_entidad_y_fuera_del_reloj(self, client, db_session):
        g = _glosa(db_session)
        assert esta_en_juego(g), "recién recibida, compite contra el reloj"
        r = client.post(f"/glosas/{g.id}/marcar-radicada", json={"numero_radicado": "NG-9449"})
        assert r.status_code == 200, r.text
        assert r.json()["workflow_state"] == "RADICADA_EN_EPS"
        db_session.refresh(g)
        assert g.workflow_state == R.ESTADO_GLOSA_RADICADA
        assert not esta_en_juego(g)
        assert R.esta_radicada_ante_la_entidad(g)

    def test_la_bandeja_tampoco_la_cuenta_en_el_reloj(self, client, db_session):
        """La misma regla en la consulta de la Bandeja (`bandeja_glosas.en_juego`)."""
        from app.services.bandeja_glosas import en_juego

        g = _glosa(db_session)
        client.post(f"/glosas/{g.id}/marcar-radicada", json={"numero_radicado": "NG-9449"})
        ids = {x.id for x in db_session.query(GlosaRecord).filter(en_juego()).all()}
        assert g.id not in ids

    def test_y_ya_se_puede_armar_su_gi(self, client, db_session):
        g = _glosa(db_session)
        client.post(f"/glosas/{g.id}/marcar-radicada", json={"numero_radicado": "NG-9449"})
        db_session.refresh(g)
        assert R.esta_radicada_ante_la_entidad(g)


class TestLasYaMarcadas:
    def test_se_corrigen_una_vez_y_quedan_en_la_auditoria(self, db_session):
        marcada = _glosa(
            db_session,
            numero_radicado="NG-454-68001",
            radicado_en=ahora_utc(),
            radicado_por="gestor@hus.com",
        )
        assert esta_en_juego(marcada)
        assert R.corregir_las_marcadas_a_mano(db_session) == 1
        db_session.refresh(marcada)
        assert marcada.workflow_state == "RADICADA_EN_EPS"
        assert not esta_en_juego(marcada)
        (log,) = (
            db_session.query(AuditLogRecord)
            .filter_by(accion="ESTADO_CORREGIDO", registro_id=marcada.id)
            .all()
        )
        assert (log.valor_anterior, log.valor_nuevo) == ("RADICADA", "RADICADA_EN_EPS")
        assert "gestor@hus.com" in log.detalle and "NG-454-68001" in log.detalle
        # La segunda pasada no encuentra nada.
        assert R.corregir_las_marcadas_a_mano(db_session) == 0

    @pytest.mark.parametrize(
        "cambios",
        [
            # Recién recibida: nadie la radicó.
            {},
            # Con fecha pero sin quién: no la marcó el botón.
            {"radicado_en": ahora_utc()},
            # En otro estado de trabajo: no se toca.
            {
                "workflow_state": "RESPONDIDA",
                "radicado_en": ahora_utc(),
                "radicado_por": "a@hus.com",
            },
        ],
        ids=["recien_recibida", "sin_autor", "otro_estado"],
    )
    def test_lo_demas_no_se_toca(self, db_session, cambios):
        g = _glosa(db_session, **cambios)
        antes = g.workflow_state
        assert R.corregir_las_marcadas_a_mano(db_session) == 0
        db_session.refresh(g)
        assert g.workflow_state == antes
