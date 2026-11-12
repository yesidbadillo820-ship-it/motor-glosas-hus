"""El aviso de «lo que pasó desde su última visita» (12-11-2026).

Prueba y error de «Analizar glosa», punto 12: el motor contestaba con error
cada vez que entraba una persona con algo por vencer (restaba una fecha sin
zona horaria de otra con zona), contaba con una regla propia («las próximas 24
horas» sobre la fecha guardada) y buscaba «las mías» comparando el nombre del
gestor con el correo.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_bogota, ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import desde_la_ultima_visita
from app.services.vencimiento_dinamico import dias_restantes_hoy, umbral_critico

CORREO = "gestor.prueba@ejemplo.test"
NOMBRE = "Gestor De Prueba"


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


def _gestor(rol="AUDITOR") -> UsuarioRecord:
    return UsuarioRecord(id=5, email=CORREO, nombre=NOMBRE, rol=rol, activo=1)


def _recibida_para_que_queden(dias_buscados: range) -> date:
    """Un día de recepción con el que hoy quedan esos días hábiles del plazo."""
    hoy = ahora_bogota().date()
    for atras in range(0, 80):
        dia = hoy - timedelta(days=atras)
        if dias_restantes_hoy(dia, hoy) in dias_buscados:
            return dia
    raise AssertionError("no hay un día que sirva")


def _glosa(db, recibida: date, **campos) -> GlosaRecord:
    datos = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=10_000,
        etapa="RESPUESTA",
        estado="RADICADA",
        factura="HUS0000990001",
        auditor_email=CORREO,
        fecha_recepcion=datetime(recibida.year, recibida.month, recibida.day, 12, 0),
        # Sin zona horaria, como la deja la base del PC: con esto se caía.
        fecha_vencimiento=datetime.now() + timedelta(hours=5),
        creado_en=ahora_utc(),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


@pytest.fixture
def dias():
    umbral = umbral_critico()
    return {
        "vencida": _recibida_para_que_queden(range(-40, 0)),
        "critica": _recibida_para_que_queden(range(0, umbral + 1)),
        "tranquila": _recibida_para_que_queden(range(umbral + 1, 16)),
    }


class TestNoSeCae:
    def test_con_algo_por_vencer_contesta(self, db, dias):
        from app.api.deps import get_usuario_actual
        from app.main import app

        _glosa(db, dias["critica"])
        app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
        app.dependency_overrides[get_usuario_actual] = _gestor
        try:
            with TestClient(app) as c:
                r = c.get("/usuarios/yo/digest")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["totales"]["criticas"] == 1 and d["severidad"] == "alta"
        assert d["umbral_dias"] == umbral_critico()


class TestCuentaConElRelojDeVencimientos:
    def test_vencidas_criticas_y_tranquilas(self, db, dias):
        _glosa(db, dias["vencida"], factura="HUS1")
        _glosa(db, dias["vencida"], factura="HUS2")
        _glosa(db, dias["critica"], factura="HUS3")
        _glosa(db, dias["tranquila"], factura="HUS4")
        d = desde_la_ultima_visita.resumen(db, _gestor())
        assert d["totales"]["vencidas"] == 2
        assert d["totales"]["criticas"] == 1
        assert d["severidad"] == "critica"

    def test_la_fecha_guardada_ya_no_manda(self, db, dias):
        """Antes: «vence en 24 h» por la fecha guardada, aunque le queden días."""
        _glosa(db, dias["tranquila"], fecha_vencimiento=datetime.now() + timedelta(hours=2))
        d = desde_la_ultima_visita.resumen(db, _gestor())
        assert d["totales"] == {
            "nuevas_asignaciones": 0,
            "decisiones_eps": 0,
            "criticas": 0,
            "vencidas": 0,
        }
        assert d["severidad"] == "ok"

    def test_la_respondida_sin_radicar_sigue_corriendo(self, db, dias):
        """La regla de Vencimientos: compite contra el reloj hasta radicarla."""
        _glosa(db, dias["vencida"], estado="RESPONDIDA", workflow_state="RESPONDIDA")
        assert desde_la_ultima_visita.resumen(db, _gestor())["totales"]["vencidas"] == 1

    @pytest.mark.parametrize("estado", ["LEVANTADA", "ACEPTADA", "ANULADA", "CONCILIADA"])
    def test_las_cerradas_no_cuentan(self, db, dias, estado):
        _glosa(db, dias["vencida"], estado=estado)
        assert desde_la_ultima_visita.resumen(db, _gestor())["totales"]["vencidas"] == 0

    def test_las_escondidas_por_repetidas_tampoco(self, db, dias):
        _glosa(db, dias["vencida"], estado="DUPLICADA_OCULTA")
        assert desde_la_ultima_visita.resumen(db, _gestor())["totales"]["vencidas"] == 0


class TestCualesSonLasMias:
    def test_las_de_otra_persona_no(self, db, dias):
        _glosa(db, dias["vencida"], auditor_email="otra@ejemplo.test")
        assert desde_la_ultima_visita.resumen(db, _gestor())["totales"]["vencidas"] == 0

    def test_las_que_estan_a_mi_nombre_y_sin_correo_si(self, db, dias):
        """La importación de la recepción deja el nombre del gestor, no el correo."""
        _glosa(db, dias["vencida"], auditor_email=None, gestor_nombre=NOMBRE)
        assert desde_la_ultima_visita.resumen(db, _gestor())["totales"]["vencidas"] == 1

    def test_consulta_no_tiene_glosas_a_su_nombre(self, db, dias):
        _glosa(db, dias["vencida"])
        d = desde_la_ultima_visita.resumen(db, _gestor(rol="VIEWER"))
        assert d["totales"]["vencidas"] == 0 and d["totales"]["criticas"] == 0


class TestDesdeCuando:
    def _decidida(self, db, dias, hace_horas: float) -> None:
        _glosa(
            db,
            dias["tranquila"],
            estado="LEVANTADA",
            decision_eps="LEVANTADA",
            valor_recuperado=10_000,
            fecha_decision_eps=ahora_utc() - timedelta(hours=hace_horas),
        )

    def test_solo_lo_de_despues_de_la_ultima_visita(self, db, dias):
        self._decidida(db, dias, hace_horas=2)
        self._decidida(db, dias, hace_horas=50)
        hace_tres_horas = (ahora_utc() - timedelta(hours=3)).isoformat()
        d = desde_la_ultima_visita.resumen(db, _gestor(), hace_tres_horas)
        assert d["totales"]["decisiones_eps"] == 1 and d["severidad"] == "info"
        assert d["decisiones_eps"][0]["decision"] == "LEVANTADA"
        assert d["decisiones_eps"][0]["fecha"].endswith("+00:00")

    @pytest.mark.parametrize("desde", [None, "", "no es una fecha", "2099-01-01T00:00:00Z"])
    def test_sin_fecha_o_con_una_que_no_sirve_son_24_horas(self, db, dias, desde):
        self._decidida(db, dias, hace_horas=2)
        self._decidida(db, dias, hace_horas=50)
        d = desde_la_ultima_visita.resumen(db, _gestor(), desde)
        assert d["totales"]["decisiones_eps"] == 1

    def test_la_hora_de_la_pagina_con_zeta(self, db, dias):
        self._decidida(db, dias, hace_horas=2)
        hace_una_hora = (ahora_utc() - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        d = desde_la_ultima_visita.resumen(db, _gestor(), hace_una_hora)
        assert d["totales"]["decisiones_eps"] == 0

    def test_las_asignaciones_nuevas_a_mi_correo(self, db):
        for correo in (CORREO, "otra@ejemplo.test"):
            db.add(
                AuditLogRecord(
                    usuario_email="coordinacion@ejemplo.test",
                    usuario_rol="COORDINADOR",
                    accion="ASIGNAR",
                    tabla="glosas",
                    registro_id=1,
                    valor_nuevo=correo,
                    timestamp=ahora_utc() - timedelta(hours=1),
                )
            )
        db.commit()
        d = desde_la_ultima_visita.resumen(db, _gestor())
        assert d["totales"]["nuevas_asignaciones"] == 1
        assert d["nuevas_asignaciones"][0]["asignado_por"] == "coordinacion"
