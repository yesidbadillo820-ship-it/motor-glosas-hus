"""La mesa en pantalla se une sola con su mesa del calendario (19-11-2026, PN-48).

Yesid, al preguntarle por los pasos 10 y 11 del recorrido (P-222), escogió
«Unirlas solas»: «Al armar la mesa en pantalla, el motor busca la mesa agendada
de esa entidad y esa fecha y las une sola. Y desde la glosa, la pantalla llega
con la entidad puesta».

Lo que se cuida aquí:
- con una sola mesa agendada de esa entidad ese día, se unen al armar la mesa o
  al escribir su fecha y su entidad;
- con varias, no se adivina: se dice;
- la otra fecha, otra entidad, la cancelada, la quitada y la que ya tiene acta
  no cuentan;
- la entidad se reconoce por el NIT (con o sin el dígito de verificación) o,
  sin NIT, por el nombre corto del calendario.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AgendaConciliacionRecord, MesaConciliacionRecord
from app.services import acta_conciliacion_armar as armador
from app.services import agenda_conciliaciones as agenda
from app.services import mesa_conciliacion as svc_mesa
from app.services.acta_conciliacion_excel import Acta, LineaActa

DIA = "2026-11-20"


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


def _agendada(db, entidad="MUTUAL SER", fecha=DIA, nit=None, **campos) -> AgendaConciliacionRecord:
    rec = AgendaConciliacionRecord(
        fecha=fecha,
        hora_inicio="09:00",
        entidad=entidad,
        nit=nit,
        tipo="GLOSAS",
        enlace="https://reunion.example/abc",
        estado=campos.pop("estado", "PROGRAMADA"),
        **campos,
    )
    db.add(rec)
    db.commit()
    return rec


def _mesa(db, razon="MUTUAL SER EPS S.A.S.", nit="", fecha: date | None = date(2026, 11, 20)):
    mesa = MesaConciliacionRecord(
        nit=nit,
        razon_social=razon,
        numero_acta="10",
        fecha_conciliacion=datetime.combine(fecha, datetime.min.time()) if fecha else None,
    )
    db.add(mesa)
    db.commit()
    return mesa


class TestQueEsLaMismaEntidad:
    @pytest.mark.parametrize(
        "de_la_agenda, de_la_mesa",
        [("806008394", "806008394"), ("806008394-7", "806008394"), ("8060083947", "806.008.394-7")],
    )
    def test_por_el_nit_con_o_sin_digito_de_verificacion(self, db, de_la_agenda, de_la_mesa):
        a = AgendaConciliacionRecord(entidad="X", nit=de_la_agenda)
        m = MesaConciliacionRecord(razon_social="OTRO NOMBRE", nit=de_la_mesa)
        assert agenda.es_la_mesa_de_esa_entidad(a, m)

    def test_con_los_dos_nit_manda_el_nit(self, db):
        a = AgendaConciliacionRecord(entidad="MUTUAL SER", nit="806008394")
        m = MesaConciliacionRecord(razon_social="MUTUAL SER EPS", nit="900226715")
        assert not agenda.es_la_mesa_de_esa_entidad(a, m)

    @pytest.mark.parametrize(
        "corto, largo",
        [("MUTUAL SER", "MUTUAL SER EPS S.A.S."), ("COOSALUD EPS S.A.", "COOSALUD")],
    )
    def test_sin_nit_por_el_nombre(self, db, corto, largo):
        a = AgendaConciliacionRecord(entidad=corto)
        m = MesaConciliacionRecord(razon_social=largo)
        assert agenda.es_la_mesa_de_esa_entidad(a, m)

    def test_otro_nombre_no(self, db):
        a = AgendaConciliacionRecord(entidad="NUEVA EPS")
        m = MesaConciliacionRecord(razon_social="MUTUAL SER EPS")
        assert not agenda.es_la_mesa_de_esa_entidad(a, m)


class TestUnirlas:
    def test_una_sola_se_une(self, db):
        rec = _agendada(db)
        mesa = _mesa(db)

        hecho = agenda.unir_con_su_mesa_agendada(db, mesa, "auditor@hus")

        assert hecho == {"estado": "unida", "agenda_id": rec.id, "candidatas": 1}
        db.refresh(rec)
        assert rec.mesa_id == mesa.id and rec.actualizado_por == "auditor@hus"

    def test_la_que_ya_esta_unida_no_se_toca(self, db):
        rec = _agendada(db)
        mesa = _mesa(db)
        agenda.unir_con_su_mesa_agendada(db, mesa)

        assert agenda.unir_con_su_mesa_agendada(db, mesa)["estado"] == "ya_unida"
        db.refresh(rec)
        assert rec.mesa_id == mesa.id

    def test_con_varias_no_adivina_y_lo_dice(self, db):
        a1, a2 = _agendada(db), _agendada(db, entidad="MUTUAL SER EPS")
        mesa = _mesa(db)

        hecho = agenda.unir_con_su_mesa_agendada(db, mesa)

        assert hecho == {"estado": "varias", "agenda_id": None, "candidatas": 2}
        db.refresh(a1)
        db.refresh(a2)
        assert a1.mesa_id is None and a2.mesa_id is None
        dicho = agenda.de_la_mesa(db, mesa)
        assert dicho["unida"] is None
        assert dicho["aviso"] == (
            "Hay 2 mesas agendadas de esta entidad para el 2026-11-20: el motor no adivina cuál "
            "es. Únala a mano desde su ficha en el calendario."
        )

    @pytest.mark.parametrize(
        "campos",
        [
            {"fecha": "2026-11-21"},
            {"entidad": "NUEVA EPS"},
            {"estado": "CANCELADA"},
            {"eliminada_en": datetime(2026, 11, 19)},
        ],
    )
    def test_lo_que_no_cuenta(self, db, campos):
        _agendada(db, **campos)
        mesa = _mesa(db)

        assert agenda.unir_con_su_mesa_agendada(db, mesa)["estado"] == "ninguna"

    def test_la_que_ya_tiene_otra_acta_no_cuenta(self, db):
        otra = _mesa(db)
        _agendada(db, mesa_id=otra.id)
        mesa = _mesa(db)

        assert agenda.unir_con_su_mesa_agendada(db, mesa)["estado"] == "ninguna"

    def test_sin_fecha_no_hay_con_que_buscar(self, db):
        _agendada(db)
        mesa = _mesa(db, fecha=None)

        assert agenda.unir_con_su_mesa_agendada(db, mesa)["estado"] == "sin_fecha"


class TestCuandoSeUnen:
    def test_al_armar_la_mesa(self, db):
        rec = _agendada(db, entidad="COOSALUD", nit="900226715")
        resultado = armador.Resultado(
            acta=Acta(
                nit="900226715-3",
                razon_social="COOSALUD EPS S.A.",
                numero_acta="77",
                lineas=[LineaActa(fila_excel=10, item="1", factura="HUS1", cod_glosa="TA0201")],
            )
        )
        encabezado = armador.Encabezado(
            nit="900226715-3",
            razon_social="COOSALUD EPS S.A.",
            numero_acta="77",
            fecha_conciliacion=date(2026, 11, 20),
        )

        mesa = svc_mesa.abrir_con(db, resultado, encabezado, usuario="auditor@hus")

        db.refresh(rec)
        assert rec.mesa_id == mesa.id
        unida = agenda.de_la_mesa(db, mesa)["unida"]
        assert unida["id"] == rec.id and unida["enlace"] == "https://reunion.example/abc"

    def test_al_escribir_la_fecha_despues(self, db):
        """La hoja de S.O.S. no trae la fecha: se escribe después de abrir."""
        rec = _agendada(db)
        mesa = _mesa(db, fecha=None)

        r = svc_mesa.guardar_encabezado(db, mesa.id, {"fecha_conciliacion": date(2026, 11, 20)})

        db.refresh(rec)
        assert rec.mesa_id == mesa.id
        assert r["agenda"]["unida"]["id"] == rec.id

    def test_si_falla_la_mesa_se_abre_igual(self, db, monkeypatch):
        def _falla(*a, **k):
            raise RuntimeError("la agenda no contesta")

        monkeypatch.setattr(agenda, "unir_con_su_mesa_agendada", _falla)
        mesa = _mesa(db, fecha=None)

        r = svc_mesa.guardar_encabezado(db, mesa.id, {"fecha_conciliacion": date(2026, 11, 20)})

        assert r["estado"] == "guardado"
