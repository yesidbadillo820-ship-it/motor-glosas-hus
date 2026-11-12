"""Los dos botones de Informes que podían hacer daño están apagados (11-11-2026).

Salieron en la prueba en vivo de «7 · Informes» (P-190, puntos 1 y 2):

· «Export ERP», del Tablero, armaba asientos contables llamando «recuperado» a
  todo lo glosado que no se había aceptado: lo pendiente, lo ratificado, lo
  anulado y lo duplicado. En la prueba llevó $ 2.158.237.151 a «recuperación»
  cuando lo recuperado eran $ 950.000.000. Lo bajaba cualquier rol.
· «Auto-balancear», del Mando, decía «100 glosas sin asignar» y 94 ya tenían
  gestor: se las quitó y las repartió entre todas las cuentas, también las de
  administración.

Yesid, 11-11-2026, sobre lo propuesto: «si algo me recomeindas hazlo de la
mejor manera». Lo propuesto era apagarlos. Las rutas siguen existiendo para
decir por qué; lo que no hacen es bajar un archivo ni mover una glosa.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
CONSULTA = dict(id=10, email="consulta@hus.gov.co", nombre="Consulta", rol="VIEWER", activo=1)
ADMIN = dict(id=11, email="admin@hus.gov.co", nombre="Administración", rol="SUPER_ADMIN", activo=1)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for u in (GESTOR, COORDINACION, CONSULTA, ADMIN):
        s.add(UsuarioRecord(**u))
    for n in range(3):
        s.add(
            GlosaRecord(
                eps="NUEVA EPS",
                paciente="PACIENTE DE PRUEBA",
                factura=f"HUS000099910{n}",
                codigo_glosa="TA0801",
                valor_objetado=100000,
                estado="RADICADA",
                auditor_email=GESTOR["email"],
                gestor_nombre="Gestor Uno",
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    cliente = TestClient(app, raise_server_exceptions=False)

    def _como(usuario: dict):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**usuario)
        return cliente

    yield _como
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


@pytest.mark.parametrize("quien", [GESTOR, COORDINACION, CONSULTA, ADMIN])
def test_export_erp_no_baja_nada_y_dice_por_que(como, db_session, quien):
    r = como(quien).get("/export-erp/recuperaciones?desde=2026-01-01&hasta=2026-12-31")
    assert r.status_code == 409
    assert "text/csv" not in r.headers.get("content-type", "")
    assert "content-disposition" not in r.headers
    aviso = r.json()["detail"]
    assert "apagado" in aviso and "Contabilidad" in aviso
    # Dice dónde está lo recuperado de verdad.
    assert "Informes → Gestión" in aviso
    assert db_session.query(AuditLogRecord).filter_by(accion="EXPORT_ERP").count() == 0


def test_export_erp_sin_sesion_sigue_pidiendo_ingresar():
    from app.main import app

    r = TestClient(app, raise_server_exceptions=False).get("/export-erp/recuperaciones")
    assert r.status_code in (401, 403)


def test_auto_balancear_no_le_quita_la_glosa_a_nadie(como, db_session):
    ids = [g.id for g in db_session.query(GlosaRecord).all()]
    r = como(COORDINACION).post(
        "/glosas/bulk/auto-asignar", json={"glosa_ids": ids, "incluir_carga_actual": True}
    )
    assert r.status_code == 409
    aviso = r.json()["detail"]
    assert "apagado" in aviso and "No se movió nada" in aviso
    # Dice cómo se asigna hoy.
    assert "«Reasignar»" in aviso and "«Asignar a…»" in aviso
    db_session.expire_all()
    for g in db_session.query(GlosaRecord).all():
        assert (g.auditor_email, g.gestor_nombre) == (GESTOR["email"], "Gestor Uno")
    assert db_session.query(AuditLogRecord).filter_by(accion="AUTO_ASIGNAR").count() == 0


def test_auto_balancear_tampoco_corre_sin_cuerpo(como):
    assert como(ADMIN).post("/glosas/bulk/auto-asignar").status_code == 409


@pytest.mark.parametrize("quien", [GESTOR, CONSULTA])
def test_auto_balancear_sigue_siendo_solo_de_coordinacion(como, quien):
    assert como(quien).post("/glosas/bulk/auto-asignar", json={}).status_code == 403
