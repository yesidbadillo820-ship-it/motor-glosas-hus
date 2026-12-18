"""Las fichas de una misma glosa: cuando una se radica, las demás dejan de correr (18-12-2026).

Primera falla que encontraron las pruebas con casos reales (G-82). La HUS0000576726 de
FAMISANAR salió por correo desde el motor el 02-12 (GI-33-5803-2026) desde la ficha de
«Analizar glosa» (12030), y la ficha del libro de Cartera (12028) siguió contra el reloj:
el 18-12 POR_VENCER la daba por vencida. Las fichas de aquí tienen la forma real de esas
dos, con sus números, fechas, valores y conceptos, sin datos del paciente. La HUS0000572027
de MUTUAL SER (la inicial del 09-10 y la ratificada del 24-11) es el caso que NO se junta.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    RAD_RECLAMADA,
    AuditLogRecord,
    ConceptoGlosaRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    UsuarioRecord,
)
from app.services import fichas_de_la_misma_glosa as F
from app.services import radicacion_eps as R
from app.services.bandeja_glosas import en_juego

GI = "GI-33-5803-2026"
OBSERVACION = (
    "Enviado por el motor desde glosasydevoluciones@hus.gov.co a FAMISANAR el 02/12/2026 a "
    "las 14:30. Asunto: Respuesta a glosas GI-33-5803-2026. Identificador del mensaje: <x@y>"
)
CONCEPTOS_576726 = (
    ("CO0601", 5_800),
    ("CO0601", 21_600),
    ("CO0601", 42_800),
    ("CO0701", 12_600),
    ("CO0701", 4_200),
    ("TA0801", 100),
)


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


class _Quien:
    email = "gestor@hus.gov.co"
    rol = "AUDITOR"


def _guardar(db, **campos) -> GlosaRecord:
    g = GlosaRecord(**campos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _del_libro_576726(db) -> GlosaRecord:
    """La 12028: entró por «Subir Excel», con sus 6 conceptos contestados por «Analizar
    todos» (cada uno con su copia oculta)."""
    libro = _guardar(
        db,
        eps="FAMISANAR EPS",
        tercero_nombre="ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION",
        eps_codigo="C260043",
        gestor_nombre="YESID PEREZ",
        consecutivo_dgh="198691",
        factura="HUS0000576726",
        valor_objetado=87_100,
        valor_aceptado=0,
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        etapa="RESPUESTA A GLOSA",
        etapa_recepcion="INICIAL",
        fecha_recepcion=datetime(2026, 11, 12),
        fecha_documento_dgh=datetime(2026, 11, 12),
        fecha_vencimiento=datetime(2026, 12, 2),
        dictamen="<p>[CONCEPTOS GLOSADOS] seis conceptos</p>",
        veredicto_radicar="LISTO",
    )
    for codigo, valor in CONCEPTOS_576726:
        c = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura="HUS0000576726",
            consecutivo_dgh="198691",
            codigo_glosa=codigo,
            valor_objetado=valor,
            dictamen_html=f"<p>ESE HUS NO ACEPTA LA GLOSA {codigo}.</p>",
            respondido_en=datetime(2026, 12, 2, 19, 10),
        )
        db.add(c)
        db.flush()
        db.add(
            GlosaRecord(
                eps="FAMISANAR EPS",
                factura="HUS0000576726",
                codigo_glosa=codigo,
                valor_objetado=valor,
                estado="DUPLICADA_OCULTA",
                workflow_state="RADICADA",
                etapa="RESPUESTA",
                fecha_recepcion=datetime(2026, 11, 12),
                responde_concepto_id=c.id,
                dictamen=f"<p>ESE HUS NO ACEPTA LA GLOSA {codigo}.</p>",
            )
        )
    db.commit()
    return libro


def _suelta_576726(db, **cambios) -> GlosaRecord:
    """La 12030: la de «Analizar glosa», con la factura entera (tres códigos: «N/A»)."""
    campos = dict(
        eps="FAMISANAR EPS",
        factura="HUS0000576726",
        codigo_glosa="N/A",
        valor_objetado=87_100,
        valor_aceptado=0,
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        etapa="RESPUESTA",
        fecha_recepcion=datetime(2026, 11, 12),
        dictamen="<p>ESE HUS NO ACEPTA LAS GLOSAS CO0601, CO0701 Y TA0801.</p>",
        veredicto_radicar="LISTO",
        codigo_respuesta="RE9901",
    )
    campos.update(cambios)
    return _guardar(db, **campos)


def _en_juego(db) -> set[int]:
    return {g.id for g in db.query(GlosaRecord).filter(en_juego()).all()}


class TestElCasoReal576726:
    def test_la_del_libro_queda_radicada_con_la_del_correo(self, db):
        libro = _del_libro_576726(db)
        suelta = _suelta_576726(db)
        assert {libro.id, suelta.id} <= _en_juego(db)

        R.dejar_radicada(db, suelta, _Quien(), GI, OBSERVACION)

        db.refresh(libro)
        assert libro.workflow_state == R.ESTADO_GLOSA_RADICADA
        assert libro.numero_radicado == GI
        assert libro.radicado_en == suelta.radicado_en
        assert libro.radicado_por == _Quien.email
        assert libro.radicado_observacion.startswith(f"{F.FRASE}{suelta.id} (")
        assert "12/11/2026" in libro.radicado_observacion
        assert OBSERVACION in libro.radicado_observacion
        assert libro.id not in _en_juego(db), "ya no corre contra el reloj"

    def test_no_le_cambia_el_escrito_ni_la_plata(self, db):
        libro = _del_libro_576726(db)
        antes = (libro.dictamen, libro.valor_objetado, libro.valor_aceptado, libro.estado)
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        db.refresh(libro)
        assert (libro.dictamen, libro.valor_objetado, libro.valor_aceptado, libro.estado) == antes
        assert libro.veredicto_radicar == "LISTO"

    def test_queda_su_renglon_en_la_auditoria(self, db):
        libro = _del_libro_576726(db)
        suelta = _suelta_576726(db)
        R.dejar_radicada(db, suelta, _Quien(), GI, OBSERVACION)
        renglon = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.registro_id == libro.id, AuditLogRecord.accion == F.ACCION)
            .one()
        )
        assert renglon.valor_anterior == "RESPONDIDA"
        assert renglon.valor_nuevo == R.ESTADO_GLOSA_RADICADA
        assert f"glosa {suelta.id}" in renglon.detalle
        assert renglon.usuario_email == _Quien.email

    def test_las_copias_ocultas_no_se_tocan(self, db):
        _del_libro_576726(db)
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        copias = db.query(GlosaRecord).filter(GlosaRecord.estado == "DUPLICADA_OCULTA").all()
        assert len(copias) == 6
        assert {c.workflow_state for c in copias} == {"RADICADA"}
        assert all(c.numero_radicado is None for c in copias)

    def test_al_reves_la_del_libro_cierra_la_suelta(self, db):
        libro = _del_libro_576726(db)
        suelta = _suelta_576726(db)
        R.dejar_radicada(db, libro, _Quien(), GI, OBSERVACION)
        db.refresh(suelta)
        assert suelta.workflow_state == R.ESTADO_GLOSA_RADICADA
        assert suelta.radicado_observacion.startswith(f"{F.FRASE}{libro.id} (")

    def test_por_vencer_la_da_por_radicada(self, db):
        from app.services.por_vencer import como_estan

        _del_libro_576726(db)
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        ficha = como_estan(db, ["HUS0000576726"], hoy=date(2026, 12, 18))["facturas"][0]
        assert ficha.corren == []
        assert len(ficha.radicadas) == 1, "el mismo envío no sale dos veces"
        assert ficha.radicadas[0].gi == GI


class TestLasVueltasDeLa572027:
    """La inicial (consecutivo 196125, del 09-10) y la ratificada (199035, del 24-11) son
    de la misma factura y por el mismo valor, pero son dos glosas: ninguna cierra a la otra."""

    def _las_dos(self, db):
        comun = dict(
            eps="MUTUAL SER EPS",
            tercero_nombre="ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS",
            eps_codigo="U220251",
            factura="HUS0000572027",
            valor_objetado=3_986_934,
            etapa="RESPUESTA A GLOSA",
        )
        inicial = _guardar(
            db,
            **comun,
            gestor_nombre="KAREN ORTIZ",
            consecutivo_dgh="196125",
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            etapa_recepcion="INICIAL",
            fecha_recepcion=datetime(2026, 10, 9),
        )
        ratificada = _guardar(
            db,
            **comun,
            gestor_nombre="YESID PEREZ",
            consecutivo_dgh="199035",
            estado="RATIFICADA",
            workflow_state="RATIFICADA",
            etapa_recepcion="RATIFICADA",
            fecha_recepcion=datetime(2026, 11, 24),
        )
        return inicial, ratificada

    def test_radicar_la_ratificada_no_cierra_la_inicial(self, db):
        inicial, ratificada = self._las_dos(db)
        R.dejar_radicada(db, ratificada, _Quien(), "GI-33-5900-2026", "A mano")
        db.refresh(inicial)
        assert inicial.workflow_state == "RESPONDIDA"
        assert inicial.id in _en_juego(db)

    def test_radicar_la_inicial_no_cierra_la_ratificada(self, db):
        inicial, ratificada = self._las_dos(db)
        R.dejar_radicada(db, inicial, _Quien(), "GI-33-5900-2026", "A mano")
        db.refresh(ratificada)
        assert ratificada.workflow_state == "RATIFICADA"

    def test_la_suelta_de_la_ratificada_cierra_solo_la_ratificada(self, db):
        inicial, ratificada = self._las_dos(db)
        suelta = _guardar(
            db,
            eps="MUTUAL SER EPS",
            factura="HUS0000572027",
            valor_objetado=3_986_934,
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            etapa="RESPUESTA A RATIFICACION",
            fecha_recepcion=datetime(2026, 11, 24),
        )
        R.dejar_radicada(db, suelta, _Quien(), "GI-33-5900-2026", "A mano")
        db.refresh(inicial)
        db.refresh(ratificada)
        assert ratificada.workflow_state == R.ESTADO_GLOSA_RADICADA
        assert inicial.workflow_state == "RESPONDIDA"


class TestNoSeAdivina:
    @pytest.mark.parametrize(
        "cambios",
        [
            {"valor_objetado": 87_000},
            {"fecha_recepcion": None},
            {"fecha_recepcion": datetime(2026, 11, 13)},
            {"factura": "HUS0001576726"},
            {"etapa": "RESPUESTA A RATIFICACION"},
        ],
        ids=["otro_valor", "sin_fecha", "otro_dia", "otra_factura", "otra_vuelta"],
    )
    def test_la_del_libro_sigue_en_juego(self, db, cambios):
        libro = _del_libro_576726(db)
        R.dejar_radicada(db, _suelta_576726(db, **cambios), _Quien(), GI, OBSERVACION)
        db.refresh(libro)
        assert libro.workflow_state == "RESPONDIDA"
        assert libro.id in _en_juego(db)

    def test_dos_glosas_del_libro_nunca_se_juntan(self, db):
        libro = _del_libro_576726(db)
        otra = _guardar(
            db,
            eps="FAMISANAR EPS",
            factura="HUS0000576726",
            consecutivo_dgh="198692",
            valor_objetado=87_100,
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            etapa_recepcion="INICIAL",
            fecha_recepcion=datetime(2026, 11, 12),
        )
        R.dejar_radicada(db, libro, _Quien(), GI, OBSERVACION)
        db.refresh(otra)
        assert otra.workflow_state == "RESPONDIDA"

    def test_la_suelta_que_se_parece_a_dos_del_libro_no_cierra_ninguna(self, db):
        libro = _del_libro_576726(db)
        otra = _guardar(
            db,
            eps="FAMISANAR EPS",
            factura="HUS0000576726",
            consecutivo_dgh="198692",
            valor_objetado=87_100,
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            etapa_recepcion="INICIAL",
            fecha_recepcion=datetime(2026, 11, 12),
        )
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        db.refresh(libro)
        db.refresh(otra)
        assert libro.workflow_state == "RESPONDIDA"
        assert otra.workflow_state == "RESPONDIDA"

    def test_la_cerrada_de_otra_manera_no_se_toca(self, db):
        libro = _del_libro_576726(db)
        libro.estado = "ACEPTADA"
        db.commit()
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        db.refresh(libro)
        assert libro.workflow_state == "RESPONDIDA"
        assert libro.numero_radicado is None

    def test_la_oculta_no_se_toca(self, db):
        libro = _del_libro_576726(db)
        libro.estado = "DUPLICADA_OCULTA"
        db.commit()
        R.dejar_radicada(db, _suelta_576726(db), _Quien(), GI, OBSERVACION)
        db.refresh(libro)
        assert libro.workflow_state == "RESPONDIDA"


def test_si_falla_cerrar_las_hermanas_la_glosa_sigue_radicada(db, monkeypatch):
    def revienta(*a, **k):
        raise RuntimeError("falla de prueba")

    monkeypatch.setattr(F, "cerrar_las_de_la_misma_glosa", revienta)
    libro = _del_libro_576726(db)
    suelta = _suelta_576726(db)
    R.dejar_radicada(db, suelta, _Quien(), GI, OBSERVACION)
    db.refresh(suelta)
    db.refresh(libro)
    assert suelta.workflow_state == R.ESTADO_GLOSA_RADICADA
    assert libro.workflow_state == "RESPONDIDA"


def test_cuando_confirma_el_robot_tambien_se_cierran(db):
    libro = _del_libro_576726(db)
    suelta = _suelta_576726(db)
    fila = RadicacionEpsRecord(
        glosa_id=suelta.id,
        clave_idempotencia="prueba-576726",
        eps="FAMISANAR EPS",
        portal="HORUS",
        estado=RAD_RECLAMADA,
        actor="radicador-rpa",
    )
    db.add(fila)
    db.commit()
    r = R.confirmar_radicada(db, fila.id, "RAD-778899")
    assert r["estado"] == R.RAD_RADICADA
    db.refresh(libro)
    assert libro.workflow_state == R.ESTADO_GLOSA_RADICADA
    assert libro.numero_radicado == "RAD-778899"


class TestAlArrancar:
    def test_se_corrige_la_que_ya_salio_y_solo_una_vez(self, db):
        libro = _del_libro_576726(db)
        suelta = _suelta_576726(
            db,
            workflow_state=R.ESTADO_GLOSA_RADICADA,
            numero_radicado=GI,
            radicado_en=datetime(2026, 12, 2, 19, 30),
            radicado_por="gestor@hus.gov.co",
            radicado_observacion=OBSERVACION,
        )
        assert F.corregir_las_que_ya_salieron(db) == 1
        db.refresh(libro)
        assert libro.workflow_state == R.ESTADO_GLOSA_RADICADA
        assert libro.numero_radicado == GI
        assert libro.radicado_observacion.startswith(f"{F.FRASE}{suelta.id} (")
        renglon = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.registro_id == libro.id, AuditLogRecord.accion == F.ACCION)
            .one()
        )
        assert renglon.usuario_email == "motor"
        assert F.corregir_las_que_ya_salieron(db) == 0, "la segunda vez no encuentra nada"

    def test_sin_nada_que_corregir_no_hace_nada(self, db):
        _del_libro_576726(db)
        _suelta_576726(db)
        assert F.corregir_las_que_ya_salieron(db) == 0


class TestElControlDeEnvios:
    def test_el_mismo_envio_sale_una_vez(self, db):
        from app.services.control_de_envios import armar

        _del_libro_576726(db)
        suelta = _suelta_576726(db)
        R.dejar_radicada(db, suelta, _Quien(), GI, OBSERVACION)
        envios = armar(db, facturas=["HUS0000576726"]).envios
        assert [e.glosa for e in envios] == [suelta.id]
        assert envios[0].canal == "Correo, desde el motor"

    def test_si_la_otra_no_sale_esta_lleva_el_canal_y_el_gi_de_la_otra(self, db):
        from app.services.control_de_envios import armar

        libro = _del_libro_576726(db)
        suelta = _suelta_576726(db)
        R.dejar_radicada(db, suelta, _Quien(), GI, OBSERVACION)
        suelta.estado = "DUPLICADA_OCULTA"
        db.commit()
        envios = armar(db, facturas=["HUS0000576726"]).envios
        assert [e.glosa for e in envios] == [libro.id]
        assert envios[0].canal == "Correo, desde el motor"
        assert envios[0].gi == GI


def test_con_cual_lee_la_observacion():
    texto = f"{F.FRASE}12030 (la misma factura, la misma recepción del 12/11/2026 y el mismo valor). {OBSERVACION}"
    assert F.con_cual(texto) == (12030, OBSERVACION)
    assert F.con_cual(OBSERVACION) is None
    assert F.con_cual(None) is None


def test_el_boton_marcar_radicada_tambien_las_cierra(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    libro = _del_libro_576726(db)
    suelta = _suelta_576726(db)
    yo = UsuarioRecord(id=1, email="coord@hus.com", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: yo
    try:
        with TestClient(app) as c:
            r = c.post(f"/glosas/{suelta.id}/marcar-radicada", json={"numero_radicado": GI})
            assert r.status_code == 200, r.text
    finally:
        app.dependency_overrides.clear()
    db.refresh(libro)
    assert libro.workflow_state == R.ESTADO_GLOSA_RADICADA
    assert libro.numero_radicado == GI
