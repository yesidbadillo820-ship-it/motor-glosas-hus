"""«Restaurar» devuelve la glosa aunque ya tenga escrito o esté radicada.

12-11-2026, prueba y error de «Auditoría». Para ver si borrar una glosa quedaba
anotado, se borró una en la copia de prueba y se quiso restaurar. El motor
contestó con un error de la base, y el aviso de la pantalla traía la orden SQL
con todos los datos de la glosa, paciente incluido.

El motivo: la papelera guarda las fechas como texto y, para devolverlas, tenía
una lista de siete campos escrita a mano. La glosa ya tiene doce fechas. Las
cinco que faltaban (escrito, radicado, veredicto, nota crédito y objeción)
volvían como texto y la base las rechazaba. En la copia eran 3.496 de 7.912
glosas: las que ya se habían trabajado.

Las pruebas que había restauraban una glosa de dos campos, sin una sola fecha.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Date, DateTime, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import papelera
from app.database import Base, get_db
from app.models.db import (
    ROL_COORDINADOR,
    GlosaEliminadaRecord,
    GlosaRecord,
    UsuarioRecord,
)

CUANDO = datetime(2026, 11, 5, 15, 30, tzinfo=timezone.utc)
# Las cinco que la lista de antes no tenía.
LAS_QUE_FALTABAN = (
    "dictamen_generado_en",
    "radicado_en",
    "veredicto_en",
    "fecha_nota_credito",
    "fecha_objecion_eps",
)


@pytest.fixture()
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


@pytest.fixture()
def cliente(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(
        id=1,
        email="coordinacion@ejemplo.test",
        rol=ROL_COORDINADOR,
        activo=1,
        nombre="Coordinación",
    )
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _glosa(db, **campos) -> GlosaRecord:
    base = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="PACIENTE FICTICIO UNO",
        factura="HUS0000990001",
        codigo_glosa="TA0201",
        valor_objetado=25000.0,
        estado="RESPONDIDA",
        dictamen="<p>ESE HUS NO ACEPTA GLOSA</p>",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _a_la_papelera(db, g: GlosaRecord) -> int:
    """Lo mismo que hace «Eliminar» de la bandeja: guarda la copia y borra."""
    pid = papelera.mover_a_papelera(
        db, g, eliminado_por="coordinacion@ejemplo.test", motivo="prueba"
    )
    db.delete(g)
    db.commit()
    return pid


class TestLaListaDeFechasSaleDelModelo:
    def test_trae_todas_las_fechas_de_la_glosa(self):
        del_modelo = {
            c.name for c in GlosaRecord.__table__.columns if isinstance(c.type, (Date, DateTime))
        }
        assert set(papelera._campos_de_fecha()) == del_modelo
        assert len(del_modelo) >= 12

    @pytest.mark.parametrize("campo", LAS_QUE_FALTABAN)
    def test_trae_las_cinco_que_faltaban(self, campo):
        assert campo in papelera._campos_de_fecha()


class TestRestaurarUnaGlosaTrabajada:
    @pytest.mark.parametrize("campo", LAS_QUE_FALTABAN)
    def test_vuelve_con_cada_fecha_que_antes_la_tumbaba(self, db_session, cliente, campo):
        g = _glosa(db_session, **{campo: CUANDO})
        pid = _a_la_papelera(db_session, g)

        r = cliente.post(f"/papelera/{pid}/restaurar")

        assert r.status_code == 200, r.text
        vuelta = db_session.get(GlosaRecord, r.json()["nuevo_id"])
        guardada = getattr(vuelta, campo)
        assert guardada is not None
        assert guardada.replace(tzinfo=None) == CUANDO.replace(tzinfo=None)

    def test_vuelve_con_todas_las_fechas_y_con_lo_demas(self, db_session, cliente):
        fechas = {campo: CUANDO for campo in papelera._campos_de_fecha() if campo != "creado_en"}
        g = _glosa(db_session, valor_aceptado=5000.0, auditor_email="gestor@ejemplo.test", **fechas)
        pid = _a_la_papelera(db_session, g)

        r = cliente.post(f"/papelera/{pid}/restaurar")

        assert r.status_code == 200, r.text
        vuelta = db_session.get(GlosaRecord, r.json()["nuevo_id"])
        assert vuelta.factura == "HUS0000990001"
        assert vuelta.paciente == "PACIENTE FICTICIO UNO"
        assert vuelta.dictamen == "<p>ESE HUS NO ACEPTA GLOSA</p>"
        assert vuelta.valor_aceptado == 5000.0
        assert vuelta.auditor_email == "gestor@ejemplo.test"
        for campo in fechas:
            assert getattr(vuelta, campo) is not None, campo
        # Y sale de la papelera: no queda en los dos lados.
        assert db_session.query(GlosaEliminadaRecord).count() == 0

    def test_una_fecha_ilegible_no_tumba_la_restauracion(self, db_session, cliente):
        g = _glosa(db_session, radicado_en=CUANDO)
        pid = _a_la_papelera(db_session, g)
        reg = db_session.get(GlosaEliminadaRecord, pid)
        reg.snapshot_json = reg.snapshot_json.replace(CUANDO.isoformat()[:19], "fecha dañada")
        db_session.commit()

        r = cliente.post(f"/papelera/{pid}/restaurar")

        assert r.status_code == 200, r.text
        assert db_session.get(GlosaRecord, r.json()["nuevo_id"]).radicado_en is None


class TestSiNoSePuedeElAvisoNoMuestraLaGlosa:
    def test_el_error_no_trae_la_orden_de_la_base_ni_al_paciente(
        self, db_session, cliente, monkeypatch
    ):
        g = _glosa(db_session, radicado_en=CUANDO)
        pid = _a_la_papelera(db_session, g)
        # La lista de antes: sin la fecha de radicado, la base rechaza el texto.
        # (Desde el 12-11 la regla vive en el servicio; la ruta solo la llama.)
        from app.services import papelera as servicio

        monkeypatch.setattr(servicio, "campos_de_fecha_de_la_glosa", lambda: ("creado_en",))

        r = cliente.post(f"/papelera/{pid}/restaurar")

        assert r.status_code == 500
        detalle = r.json()["detail"]
        assert detalle == papelera.MENSAJE_NO_SE_PUDO_RESTAURAR
        for prohibido in ("INSERT", "SQL", "PACIENTE FICTICIO", "HUS0000990001", "parameters"):
            assert prohibido not in detalle
        # Y la glosa sigue en la papelera: no se perdió.
        assert db_session.query(GlosaEliminadaRecord).count() == 1
        assert db_session.query(GlosaRecord).count() == 0

    def test_el_aviso_dice_que_no_se_perdio(self):
        assert "no se perdió" in papelera.MENSAJE_NO_SE_PUDO_RESTAURAR
        assert "papelera" in papelera.MENSAJE_NO_SE_PUDO_RESTAURAR
