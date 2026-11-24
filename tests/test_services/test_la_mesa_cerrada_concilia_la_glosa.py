"""Al cerrar la mesa, la glosa queda CONCILIADA con el valor del acta (19-11-2026, PN-49).

Yesid, al preguntarle qué debe pasar con la glosa al cerrar la mesa (P-113),
escogió «CONCILIADA + valor del acta»: «La glosa pasa a CONCILIADA y su valor
aceptado queda el que aceptó el hospital en el acta. Queda anotado en el
historial».

Hasta ese día la glosa seguía RATIFICADA con el valor de antes, e Inicio decía
que esperaba la mesa (visto en el recorrido del 17-11).

Lo que se cuida aquí:
- lo aceptado es lo que aceptó el hospital: al responder (`valor_aceptado_tramite`)
  más en la mesa (`acepta_ips`), en todos los renglones de la glosa;
- la glosa con un renglón sin decidir no se toca (el acta puede quedar con
  pendientes para otra sesión);
- queda en el registro lo de antes y lo de ahora, sin repetirse si se vuelve
  a cerrar sin cambios;
- si la glosa tiene nota crédito y lo aceptado cambió, se dice;
- si algo falla, la mesa se cierra igual y se dice.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    MESA_CERRADA,
    AuditLogRecord,
    GlosaRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
)
from app.services import inicio_del_mes
from app.services import mesa_conciliacion as svc


@pytest.fixture
def db():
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


def _glosa(db, factura="HUS0000548170", aceptado=0.0, estado="RATIFICADA", **campos):
    g = GlosaRecord(
        eps="MUTUAL SER",
        paciente="P",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=300_000,
        valor_aceptado=aceptado,
        etapa="RATIFICACION",
        estado=estado,
        workflow_state=estado,
        **campos,
    )
    db.add(g)
    db.commit()
    return g


def _mesa(db) -> MesaConciliacionRecord:
    m = MesaConciliacionRecord(nit="806008394", razon_social="MUTUAL SER EPS", numero_acta="899")
    db.add(m)
    db.commit()
    return m


def _renglon(db, mesa, glosa=None, glosa_inicial=300_000.0, tramite=0.0, **mesa_decide):
    linea = MesaLineaRecord(
        mesa_id=mesa.id,
        glosa_id=glosa.id if glosa else None,
        factura=glosa.factura if glosa else "HUS0000999999",
        factura_clave=(glosa.factura if glosa else "HUS0000999999")[-6:],
        cod_glosa="TA0201",
        glosa_inicial=glosa_inicial,
        valor_aceptado_tramite=tramite,
        acepta_ips=mesa_decide.get("acepta", 0.0),
        levanta_entidad=mesa_decide.get("levanta", 0.0),
        ratificado=mesa_decide.get("ratifica", 0.0),
    )
    db.add(linea)
    db.commit()
    return linea


def _cambios(db, glosa_id) -> list[AuditLogRecord]:
    return (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.registro_id == glosa_id)
        .filter(AuditLogRecord.accion == svc.ACCION_CONCILIADA_EN_MESA)
        .order_by(AuditLogRecord.id)
        .all()
    )


class TestLaGlosaQuedaConciliada:
    def test_con_lo_que_acepto_el_hospital_en_el_acta(self, db):
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, tramite=50_000, acepta=100_000, levanta=150_000)

        r = svc.cerrar(db, mesa.id, usuario="auditor@hus")

        db.refresh(g)
        assert r["estado"] == MESA_CERRADA
        assert (g.estado, g.workflow_state, g.valor_aceptado) == (
            "CONCILIADA",
            "CONCILIADA",
            150_000,
        )
        assert r["glosas"] == {
            "conciliadas": 1,
            "valor_aceptado": 150_000,
            "con_pendientes": 0,
            "renglones_sin_glosa": 0,
            "revisar_la_nota": [],
        }

    def test_suma_todos_los_renglones_de_la_glosa(self, db):
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, glosa_inicial=100_000, tramite=10_000, acepta=20_000, levanta=70_000)
        _renglon(db, mesa, g, glosa_inicial=200_000, acepta=200_000)

        svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert g.valor_aceptado == 230_000 and g.estado == "CONCILIADA"

    def test_lo_ratificado_en_la_mesa_no_lo_acepto_el_hospital(self, db):
        g = _glosa(db, aceptado=999)
        mesa = _mesa(db)
        _renglon(db, mesa, g, ratifica=300_000)

        svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert (g.estado, g.valor_aceptado) == ("CONCILIADA", 0)

    def test_inicio_ya_no_la_cuenta_esperando_la_mesa(self, db):
        """Inicio cuenta como «esperan la mesa» las RATIFICADAS."""
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, levanta=300_000)

        svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert g.estado in inicio_del_mes._SIN_DISCUSION


class TestLoQueNoSeToca:
    def test_la_glosa_con_un_renglon_sin_decidir(self, db):
        """El acta puede quedar con pendientes a propósito, para otra sesión."""
        g = _glosa(db, aceptado=5_000)
        mesa = _mesa(db)
        _renglon(db, mesa, g, glosa_inicial=100_000, acepta=100_000)
        _renglon(db, mesa, g, glosa_inicial=200_000)  # sin decidir

        r = svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert (g.estado, g.valor_aceptado) == ("RATIFICADA", 5_000)
        assert r["glosas"]["con_pendientes"] == 1 and r["glosas"]["conciliadas"] == 0
        assert _cambios(db, g.id) == []

    def test_los_renglones_que_el_motor_no_tiene(self, db):
        mesa = _mesa(db)
        _renglon(db, mesa, None, acepta=300_000)

        r = svc.cerrar(db, mesa.id)

        assert r["glosas"]["renglones_sin_glosa"] == 1 and r["glosas"]["conciliadas"] == 0

    def test_otra_glosa_que_no_entro_a_la_mesa(self, db):
        fuera = _glosa(db, factura="HUS0000548171", aceptado=7_000)
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, acepta=300_000)

        svc.cerrar(db, mesa.id)

        db.refresh(fuera)
        assert (fuera.estado, fuera.valor_aceptado) == ("RATIFICADA", 7_000)


class TestQuedaEnElHistorial:
    def test_lo_de_antes_y_lo_de_ahora(self, db):
        g = _glosa(db, aceptado=20_000)
        mesa = _mesa(db)
        _renglon(db, mesa, g, tramite=20_000, acepta=80_000, levanta=200_000)

        svc.cerrar(db, mesa.id, usuario="auditor@hus")

        cambios = _cambios(db, g.id)
        assert [(c.campo, c.valor_anterior, c.valor_nuevo) for c in cambios] == [
            ("estado", "RATIFICADA", "CONCILIADA"),
            ("valor_aceptado", "$20.000", "$100.000"),
        ]
        assert all(c.usuario_email == "auditor@hus" and c.tabla == "glosas" for c in cambios)
        assert cambios[0].detalle == (
            "Se cerró la mesa de conciliación (acta 899). El hospital aceptó $20.000 al "
            "responder y $80.000 en la mesa (PN-49)."
        )

    def test_volver_a_cerrar_sin_cambios_no_lo_repite(self, db):
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, acepta=300_000)
        svc.cerrar(db, mesa.id)
        svc.reabrir(db, mesa.id)

        svc.cerrar(db, mesa.id)

        assert len(_cambios(db, g.id)) == 2  # el estado y lo aceptado, una sola vez

    def test_volver_a_cerrar_con_otro_valor_anota_solo_lo_que_cambio(self, db):
        g = _glosa(db)
        mesa = _mesa(db)
        linea = _renglon(db, mesa, g, acepta=300_000)
        svc.cerrar(db, mesa.id)
        svc.reabrir(db, mesa.id)
        linea.acepta_ips, linea.levanta_entidad = 100_000, 200_000
        db.commit()

        svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert g.valor_aceptado == 100_000
        ultimo = _cambios(db, g.id)[-1]
        assert (ultimo.campo, ultimo.valor_anterior, ultimo.valor_nuevo) == (
            "valor_aceptado",
            "$300.000",
            "$100.000",
        )

    def test_la_auditoria_lo_dice_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert NOMBRE_DE_LA_ACCION["CONCILIADA_EN_MESA"] == (
            "Cerró la mesa de conciliación: la glosa quedó conciliada"
        )


class TestLaNotaCredito:
    def test_si_lo_aceptado_cambio_se_dice(self, db):
        g = _glosa(db, aceptado=50_000, numero_nota_credito="NC-77")
        mesa = _mesa(db)
        _renglon(db, mesa, g, tramite=50_000, acepta=100_000, levanta=150_000)

        r = svc.cerrar(db, mesa.id)

        db.refresh(g)
        assert g.valor_aceptado == 150_000
        assert r["glosas"]["revisar_la_nota"] == [{"glosa_id": g.id, "nota": "NC-77"}]

    def test_si_no_cambio_no_se_dice(self, db):
        g = _glosa(db, aceptado=50_000, numero_nota_credito="NC-77")
        mesa = _mesa(db)
        _renglon(db, mesa, g, tramite=50_000, levanta=250_000)

        r = svc.cerrar(db, mesa.id)

        assert r["glosas"]["revisar_la_nota"] == []


class TestSiFalla:
    def test_la_mesa_se_cierra_igual_y_se_dice(self, db, monkeypatch):
        g = _glosa(db)
        mesa = _mesa(db)
        _renglon(db, mesa, g, acepta=300_000)

        def _falla(*a, **k):
            raise RuntimeError("la base no contesta")

        monkeypatch.setattr(svc, "conciliar_las_glosas", _falla)

        r = svc.cerrar(db, mesa.id)

        db.refresh(mesa)
        assert mesa.estado == MESA_CERRADA and "glosas" not in r
        assert r["aviso_glosas"].startswith(
            "La mesa quedó cerrada, pero las glosas del motor no quedaron conciliadas"
        )
