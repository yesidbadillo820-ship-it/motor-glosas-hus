"""«⚡ Preparar el día» y el texto fijo en lote, con la misma regla de «Analizar».

12-11-2026 — prueba y error de «Analizar glosa» (punto 1 de la nota
`bitacora/2026-11-11_1734_prueba-y-error-de-analizar-glosa-a-fondo.md`). El
botón contesta en bloque las ratificadas y las extemporáneas. En la copia de
prueba cambió 333 glosas en un clic y:

  · contestó como extemporánea una glosa de 19 días hábiles (contaba de lunes
    a viernes sin quitar los festivos del 12-10 y del 02-11);
  · puso RE9501, y la decisión de Yesid es RE9502 (CO-04);
  · contestó una levantada, una anulada y una duplicada oculta;
  · anotó como «fecha de decisión de la entidad» la fecha del clic;
  · no dejó un solo renglón en el registro de actividad.

Cada prueba de abajo se vio fallar contra el código de antes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import AuditLogRecord, GlosaRecord
from app.services.texto_fijo_batch import ACCION_DEL_LOTE, retro_aplicar
from app.services.texto_fijo_detector import (
    _dias_habiles,
    aplicar_texto_fijo_si_corresponde,
    clasificar_texto_fijo,
    lo_que_haria,
    motivo_para_no_tocarla,
)


def _glosa(**kw):
    base = dict(
        id=1,
        eps="ENTIDAD FICTICIA A",
        factura="HUS0000990001",
        estado="PENDIENTE",
        workflow_state="RADICADA",
        radicado_info="",
        referencia="",
        nota_workflow="",
        tipo_glosa_excel="",
        observacion_tecnico="",
        dias_radicacion_dgh=0,
        fecha_radicacion_factura=None,
        fecha_documento_dgh=None,
        fecha_recepcion=None,
        radicado_en=None,
        dictamen="",
        modelo_ia="",
        codigo_respuesta=None,
        decision_eps=None,
        fecha_decision_eps=None,
        dictamen_generado_en=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


# ─── Los días se cuentan con festivos ─────────────────────────────────────


class TestLosDiasSeCuentanConFestivos:
    """Radicada el viernes 09-10-2026. El 12-10 y el 02-11 son festivos."""

    RADICADA = datetime(2026, 10, 9)

    def test_el_caso_de_la_prueba_son_19_dias_y_no_21(self):
        assert _dias_habiles(self.RADICADA, datetime(2026, 11, 9)) == 19

    def test_el_dia_20_y_el_21(self):
        assert _dias_habiles(self.RADICADA, datetime(2026, 11, 10)) == 20
        assert _dias_habiles(self.RADICADA, datetime(2026, 11, 11)) == 21

    def test_cuenta_igual_que_analizar(self):
        """La misma cuenta de `glosa_service._calcular_dias_habiles`."""
        from app.services.glosa_service import GlosaService

        svc = GlosaService(groq_api_key=None, anthropic_api_key=None)
        for hasta in ("2026-11-06", "2026-11-09", "2026-11-10", "2026-11-11", "2026-12-09"):
            esperado = svc._calcular_dias_habiles("2026-10-09", hasta)
            assert _dias_habiles(self.RADICADA, datetime.fromisoformat(hasta)) == esperado, hasta

    def test_una_glosa_que_llego_a_tiempo_no_es_extemporanea(self):
        """Sin los días ya contados, el lote los cuenta: 19, a tiempo."""
        g = _glosa(
            dias_radicacion_dgh=None,
            fecha_radicacion_factura=self.RADICADA,
            fecha_documento_dgh=datetime(2026, 11, 9),
        )
        assert clasificar_texto_fijo(g) is None
        assert aplicar_texto_fijo_si_corresponde(g) is None
        assert g.dictamen == "" and g.estado == "PENDIENTE"

    def test_la_del_dia_21_si_lo_es(self):
        g = _glosa(
            dias_radicacion_dgh=None,
            fecha_radicacion_factura=self.RADICADA,
            fecha_documento_dgh=datetime(2026, 11, 11),
        )
        clase = clasificar_texto_fijo(g)
        assert clase and clase["tipo"] == "EXTEMPORANEA" and clase["dias_extemporaneidad"] == 21


# ─── El código y el escrito ───────────────────────────────────────────────


class TestElCodigoYElEscrito:
    def test_la_extemporanea_va_con_RE9502(self):
        g = _glosa(dias_radicacion_dgh=30)
        aplicar_texto_fijo_si_corresponde(g)
        assert g.codigo_respuesta == "RE9502"

    def test_el_RE9501_viejo_del_lote_se_corrige_al_volver_a_escribir(self):
        """Era extemporánea con el RE9501 que ponía el lote, y la entidad la ratificó."""
        g = _glosa(
            estado="RATIFICADA",
            workflow_state="RATIFICADA",
            dias_radicacion_dgh=30,
            dictamen="<p>ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA</p>",
            modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA",
            codigo_respuesta="RE9501",
        )
        clase = aplicar_texto_fijo_si_corresponde(g)
        assert clase and clase["tipo"] == "RATIFICADA"
        assert "RATIFICADA" in g.dictamen.upper()
        assert g.codigo_respuesta == "RE9901"

    def test_de_extemporanea_a_ratificada_cambia_el_codigo_con_el_texto(self):
        g = _glosa(
            estado="RATIFICADA",
            dias_radicacion_dgh=30,
            dictamen="<p>ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA</p>",
            modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA",
            codigo_respuesta="RE9502",
        )
        aplicar_texto_fijo_si_corresponde(g)
        assert g.codigo_respuesta == "RE9901"

    def test_un_codigo_que_puso_una_persona_no_se_pisa(self):
        g = _glosa(estado="RATIFICADA", codigo_respuesta="RE9702")
        aplicar_texto_fijo_si_corresponde(g)
        assert g.codigo_respuesta == "RE9702"

    def test_el_escrito_muestra_las_dos_fechas_cuando_la_cuenta_sale_de_ellas(self):
        g = _glosa(
            dias_radicacion_dgh=34,
            fecha_radicacion_factura=datetime(2026, 9, 1),
            fecha_recepcion=datetime(2026, 10, 20),
        )
        aplicar_texto_fijo_si_corresponde(g)
        assert "34 DÍAS HÁBILES" in g.dictamen
        assert "(2026-09-01)" in g.dictamen and "(2026-10-20)" in g.dictamen

    def test_si_las_fechas_no_dan_esos_dias_va_el_numero_solo(self):
        """30 días guardados y dos fechas que dan 34: no se escribe una contradicción."""
        g = _glosa(
            dias_radicacion_dgh=30,
            fecha_radicacion_factura=datetime(2026, 9, 1),
            fecha_recepcion=datetime(2026, 10, 20),
        )
        aplicar_texto_fijo_si_corresponde(g)
        assert "30 DÍAS HÁBILES" in g.dictamen
        assert "2026-09-01" not in g.dictamen and "2026-10-20" not in g.dictamen

    def test_sin_fecha_de_recepcion_no_se_afirma_una_notificacion(self):
        g = _glosa(
            dias_radicacion_dgh=34,
            fecha_radicacion_factura=datetime(2026, 9, 1),
            fecha_documento_dgh=datetime(2026, 10, 20),
        )
        aplicar_texto_fijo_si_corresponde(g)
        assert "NOTIFICACIÓN DE LA GLOSA (" not in g.dictamen


# ─── La decisión de la entidad ────────────────────────────────────────────


class TestLaDecisionDeLaEntidad:
    def test_la_extemporanea_no_lleva_fecha_de_decision_de_la_entidad(self):
        g = _glosa(dias_radicacion_dgh=30)
        aplicar_texto_fijo_si_corresponde(g)
        assert g.decision_eps is None
        assert g.fecha_decision_eps is None

    def test_la_ratificada_si_porque_la_entidad_ratifico(self):
        g = _glosa(estado="RATIFICADA")
        aplicar_texto_fijo_si_corresponde(g)
        assert g.decision_eps == "RATIFICADA"
        assert g.fecha_decision_eps is not None

    def test_no_pisa_la_fecha_que_ya_estaba(self):
        cuando = datetime(2026, 10, 30, 10, 0, tzinfo=timezone.utc)
        g = _glosa(estado="RATIFICADA", decision_eps="RATIFICADA", fecha_decision_eps=cuando)
        aplicar_texto_fijo_si_corresponde(g)
        assert g.fecha_decision_eps == cuando


# ─── Las que ya no se contestan ───────────────────────────────────────────


class TestLasQueYaNoSeContestan:
    @pytest.mark.parametrize(
        "estado",
        [
            "LEVANTADA",
            "ACEPTADA",
            "PARCIALMENTE_ACEPTADA",
            "CONCILIADA",
            "ANULADA",
            "DUPLICADA_OCULTA",
        ],
    )
    def test_una_glosa_cerrada_con_30_dias_no_se_toca(self, estado):
        g = _glosa(estado=estado, dias_radicacion_dgh=30)
        assert motivo_para_no_tocarla(g)
        assert lo_que_haria(g) is None
        assert aplicar_texto_fijo_si_corresponde(g) is None
        assert (g.dictamen, g.codigo_respuesta, g.workflow_state) == ("", None, "RADICADA")

    def test_una_ya_radicada_ante_la_entidad_tampoco(self):
        g = _glosa(dias_radicacion_dgh=30, radicado_en=datetime(2026, 11, 1))
        assert "radicó" in motivo_para_no_tocarla(g)
        assert aplicar_texto_fijo_si_corresponde(g) is None

    @pytest.mark.parametrize("estado", ["PENDIENTE", "RADICADA", "EN_REVISION", "BORRADOR"])
    def test_las_abiertas_si(self, estado):
        g = _glosa(estado=estado, dias_radicacion_dgh=30)
        assert motivo_para_no_tocarla(g) == ""
        assert aplicar_texto_fijo_si_corresponde(g) is not None

    def test_no_pisa_un_escrito_hecho_a_mano(self):
        g = _glosa(dias_radicacion_dgh=30, dictamen="<p>ESCRITO A MANO</p>", modelo_ia="manual")
        assert lo_que_haria(g) is None

    def test_respeta_el_no_aplicar_extemporaneidad(self):
        g = _glosa(
            dias_radicacion_dgh=30,
            observacion_tecnico="NO APLICAR EXTEMPORANEIDAD: la entidad notificó a tiempo",
        )
        assert aplicar_texto_fijo_si_corresponde(g) is None


# ─── El lote: ensayo, rastro y «Preparar el día» ──────────────────────────


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()


def _crear(db, **kw):
    base = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        factura="HUS0000990001",
        codigo_glosa="TA0201",
        valor_objetado=100_000,
        estado="PENDIENTE",
        workflow_state="RADICADA",
        creado_en=datetime.now(timezone.utc),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


class TestElLote:
    def _las_de_la_prueba(self, db):
        return {
            "abierta": _crear(db, factura="F-A", dias_radicacion_dgh=30),
            "levantada": _crear(db, factura="F-B", estado="LEVANTADA", dias_radicacion_dgh=30),
            "anulada": _crear(db, factura="F-C", estado="ANULADA", dias_radicacion_dgh=30),
            "a_mano": _crear(
                db,
                factura="F-D",
                dias_radicacion_dgh=30,
                dictamen="<p>ESCRITO A MANO</p>",
                modelo_ia="manual",
            ),
            "ratificada": _crear(db, factura="F-E", estado="RATIFICADA"),
            "a_tiempo": _crear(db, factura="F-F", dias_radicacion_dgh=10),
        }

    def test_el_ensayo_dice_a_cuantas_y_no_cambia_nada(self, db):
        gl = self._las_de_la_prueba(db)
        r = retro_aplicar(db, dry_run=True)
        assert r["se_aplicaria"] == 2
        assert (r["se_aplicaria_extemporanea"], r["se_aplicaria_ratificada"]) == (1, 1)
        assert r["cerradas_que_no_se_tocan"] == 2
        assert r["aplicadas"] == 0
        db.refresh(gl["abierta"])
        assert not gl["abierta"].dictamen
        assert db.query(AuditLogRecord).count() == 0

    def test_al_aplicar_cambia_las_mismas_del_ensayo(self, db):
        gl = self._las_de_la_prueba(db)
        ensayo = retro_aplicar(db, dry_run=True)
        r = retro_aplicar(db, dry_run=False, quien="coordinacion@ejemplo.test", rol="COORDINADOR")
        assert r["aplicadas"] == ensayo["se_aplicaria"] == 2
        for nombre in ("levantada", "anulada", "a_mano", "a_tiempo"):
            db.refresh(gl[nombre])
        assert gl["levantada"].estado == "LEVANTADA" and not gl["levantada"].dictamen
        assert gl["anulada"].workflow_state == "RADICADA" and not gl["anulada"].codigo_respuesta
        assert gl["a_mano"].dictamen == "<p>ESCRITO A MANO</p>"
        assert not gl["a_tiempo"].dictamen

    def test_cada_glosa_que_cambia_deja_su_renglon(self, db):
        gl = self._las_de_la_prueba(db)
        retro_aplicar(db, dry_run=False, quien="coordinacion@ejemplo.test", rol="COORDINADOR")
        filas = db.query(AuditLogRecord).filter(AuditLogRecord.accion == ACCION_DEL_LOTE).all()
        assert {f.registro_id for f in filas} == {gl["abierta"].id, gl["ratificada"].id}
        una = next(f for f in filas if f.registro_id == gl["abierta"].id)
        assert una.usuario_email == "coordinacion@ejemplo.test"
        assert una.tabla == "glosas" and una.campo == "dictamen"
        assert "PENDIENTE" in una.valor_anterior and "RE9502" in una.valor_nuevo

    def test_repetirlo_no_cambia_nada_ni_anota_dos_veces(self, db):
        self._las_de_la_prueba(db)
        retro_aplicar(db, dry_run=False, quien="x@ejemplo.test", rol="COORDINADOR")
        antes = db.query(AuditLogRecord).count()
        r = retro_aplicar(db, dry_run=False, quien="x@ejemplo.test", rol="COORDINADOR")
        assert r["aplicadas"] == 0 and r["se_aplicaria"] == 0
        assert db.query(AuditLogRecord).count() == antes


@pytest.fixture
def cliente(db):
    def con(rol, correo="coordinacion@ejemplo.test"):
        u = SimpleNamespace(id=1, email=correo, nombre="Persona de prueba", rol=rol, activo=1)
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[deps.get_usuario_actual] = lambda: u
        app.dependency_overrides[deps.get_coordinador_o_admin] = lambda: u
        return TestClient(app)

    yield con
    for d in (get_db, deps.get_usuario_actual, deps.get_coordinador_o_admin):
        app.dependency_overrides.pop(d, None)


class TestPrepararElDia:
    def test_el_ensayo_cuenta_y_no_cambia(self, db, cliente):
        g = _crear(db, dias_radicacion_dgh=30)
        _crear(db, factura="F-2", estado="LEVANTADA", dias_radicacion_dgh=30)
        r = cliente("COORDINADOR").post("/autopilot/preparar-dia?ensayo=true")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ensayo"] is True
        assert d["aplicar_texto_fijo"]["aplicadas"] == 1
        assert d["aplicar_texto_fijo"]["extemporaneas"] == 1
        assert d["aplicar_texto_fijo"]["cerradas_que_no_se_tocan"] == 1
        assert "No se cambió nada" in d["resumen_humano"]
        db.refresh(g)
        assert not g.dictamen and g.estado == "PENDIENTE"
        assert db.query(AuditLogRecord).count() == 0

    def test_de_verdad_contesta_y_deja_rastro_a_nombre_de_quien_pulso(self, db, cliente):
        g = _crear(db, dias_radicacion_dgh=30)
        r = cliente("COORDINADOR").post("/autopilot/preparar-dia")
        assert r.status_code == 200, r.text
        assert r.json()["aplicar_texto_fijo"]["aplicadas"] == 1
        db.refresh(g)
        assert g.codigo_respuesta == "RE9502" and g.workflow_state == "RESPONDIDA"
        assert g.fecha_decision_eps is None
        fila = db.query(AuditLogRecord).filter(AuditLogRecord.registro_id == g.id).one()
        assert fila.usuario_email == "coordinacion@ejemplo.test" and fila.accion == ACCION_DEL_LOTE

    def test_el_segundo_paso_no_devuelve_a_respondida_una_glosa_cerrada(self, db, cliente):
        """Tenía el texto fijo, la entidad la levantó y el flujo quedó en otro estado."""
        cerrada = _crear(
            db,
            estado="LEVANTADA",
            workflow_state="EN_REVISION",
            dictamen="<p>ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA</p>",
            modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA",
        )
        abierta = _crear(
            db,
            factura="F-2",
            estado="EXTEMPORANEA",
            workflow_state="BORRADOR",
            dias_radicacion_dgh=30,
            dictamen="<p>ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA</p>",
            modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA",
        )
        r = cliente("COORDINADOR").post("/autopilot/preparar-dia")
        assert r.status_code == 200, r.text
        assert r.json()["marcadas_respondidas"] == 1
        db.refresh(cerrada)
        db.refresh(abierta)
        assert cerrada.workflow_state == "EN_REVISION"
        assert abierta.workflow_state == "RESPONDIDA" and abierta.fecha_decision_eps is None
        fila = db.query(AuditLogRecord).filter(AuditLogRecord.registro_id == abierta.id).one()
        assert fila.campo == "workflow_state" and fila.valor_nuevo == "RESPONDIDA"
