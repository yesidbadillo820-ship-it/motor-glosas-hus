"""Fase 0 del agente de IA (17-12-2026): una prueba por cada hallazgo de la auditoría del
piloto del agente de bandeja (A1 a A11, `Auditoria_Piloto_Agente_Bandeja_2026-12-17`).

Las pruebas miran el estado final de la glosa en la base, no solo lo que contesta el
agente. Corren sobre un SQLite en archivo, con dos conexiones de verdad (la del agente y
la de una persona), y con la sesión sin autoflush, como el motor (`app/database.py`).
Sin datos de pacientes: facturas y entidades de juguete.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import (
    AgenteTrabajoRecord,
    AutoPilotBitacoraRecord,
    DictamenVersionRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import agente_bandeja as fachada
from app.services.agente import config, huella, orquestador, repositorio
from app.services.agente.estado import (
    ACTIVOS,
    FINALES,
    EstadoTrabajo,
    TransicionInvalida,
    permitidas,
    transicion,
)
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
LETRERO = "<div>GLOSA REQUIERE SOPORTES — pendiente de análisis con IA.</div>"
COORDINACION = "coordinacion@prueba.local"
AUDITORA = "auditora@prueba.local"
OTRA = "otra@prueba.local"


# ─── El entorno ──────────────────────────────────────────────────────────────────


@pytest.fixture
def Sesion(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'agente.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    fabrica = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    s = fabrica()
    s.add_all(
        [
            UsuarioRecord(
                email=COORDINACION,
                nombre="Coordinación de prueba",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=AUDITORA,
                nombre="Auditora de prueba",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=OTRA, nombre="Otra auditora", rol="AUDITOR", activo=1, must_change_password=0
            ),
        ]
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion, email=COORDINACION) -> UsuarioRecord:
    s = Sesion()
    try:
        u = s.query(UsuarioRecord).filter(UsuarioRecord.email == email).one()
        s.expunge(u)
        return u
    finally:
        s.close()


def _crear_glosa(Sesion, **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        factura="HUS000123456",
        codigo_glosa="TA0201",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=None,
        texto_glosa_original="TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR DE LA CONSULTA 890201.",
        auditor_email=COORDINACION,
        fecha_recepcion=datetime.now(timezone.utc),
    )
    campos.update(kw)
    s = Sesion()
    try:
        g = GlosaRecord(**campos)
        s.add(g)
        s.commit()
        return g.id
    finally:
        s.close()


def _retrato_guardado(Sesion, gid) -> dict:
    s = Sesion()
    try:
        return huella.tomar_retrato(s.get(GlosaRecord, gid))
    finally:
        s.close()


def _bitacoras(Sesion, gid) -> list[AutoPilotBitacoraRecord]:
    s = Sesion()
    try:
        filas = (
            s.query(AutoPilotBitacoraRecord)
            .filter(AutoPilotBitacoraRecord.glosa_id == gid)
            .order_by(AutoPilotBitacoraRecord.id)
            .all()
        )
        for f in filas:
            s.expunge(f)
        return filas
    finally:
        s.close()


def _trabajos(Sesion, gid) -> list[AgenteTrabajoRecord]:
    s = Sesion()
    try:
        filas = (
            s.query(AgenteTrabajoRecord)
            .filter(AgenteTrabajoRecord.glosa_id == gid)
            .order_by(AgenteTrabajoRecord.id)
            .all()
        )
        for f in filas:
            s.expunge(f)
        return filas
    finally:
        s.close()


def _revision(estado="listo", total=2, motivo=None):
    return {
        "estado": estado,
        "total": total,
        "exigidos": 1,
        "citados": 0,
        "exige": ["la historia clínica"],
        "tipos": ["historia_clinica", "rips"],
        "construyendo": estado == "construyendo",
        "motivo": motivo,
        "sin_servidor": None,
    }


def _con_soportes(monkeypatch, **kw):
    monkeypatch.setattr(orquestador, "revisar_soportes", lambda _db, _g: _revision(**kw))


def _analisis(monkeypatch, *, dictamen=RESPUESTA, no_listo=False, durante=None, error=None):
    """El re-análisis del motor, de mentira y en modo borrador: escribe en la fila sin
    guardar, como `_reanalizar_impl(..., modo_borrador=True)`. `durante(gid)` corre
    «mientras piensa la IA» (otra persona que toca la glosa); `error`, lo que lanza
    después de dejar el borrador en la fila."""
    llamadas = []

    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        llamadas.append(kwargs)
        assert kwargs.get("modo_borrador") is True
        if durante is not None:
            durante(glosa_id)
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = dictamen
        g.modelo_ia = "modelo-de-prueba"
        g.confianza_score = 87.0
        g.score = 87.0
        g.codigo_respuesta = "RE9901"
        g.estado = "RESPONDIDA"
        g.workflow_state = "BORRADOR"
        g.dictamen_generado_en = datetime.now(timezone.utc)
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=no_listo,
                motivos_bloqueo=["La cita del contrato no aparece en el contrato."]
                if no_listo
                else [],
                faltan_datos=["La historia clínica del día de la consulta."],
                soportes_citados=None,
            ),
            dictamen,
        )
        if error is not None:
            raise error
        return {
            "glosa_id": glosa_id,
            "soportes_leidos": 2,
            "soportes_en_el_indice": 2,
            "avisos": [],
            "modelo_ia": "modelo-de-prueba",
        }

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
    return llamadas


def _sin_ia(monkeypatch):
    async def _no_debe_llamar(*_a, **_k):  # pragma: no cover — no debe llegar
        raise AssertionError("El agente no debe llamar a la IA en este caso")

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _no_debe_llamar)


def _preparar(Sesion, gid, email=COORDINACION):
    s = Sesion()
    try:
        return asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion, email)))
    finally:
        s.close()


# ─── El camino bueno: un solo commit, la bandeja de aprobación, el trabajo cerrado ──


def test_prepara_deja_el_borrador_en_aprobacion_y_cierra_el_trabajo(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, nota_workflow="La gestora pidió revisar la tarifa.")
    _con_soportes(monkeypatch)
    _analisis(monkeypatch)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "lista_para_revision"
    assert res["veredicto"] == {"estado": "LISTO", "motivos": 0}
    assert res["riesgo"] == "bajo"
    g = _retrato_guardado(Sesion, gid)
    assert g["dictamen"] == RESPUESTA
    assert g["workflow_state"] == ESTADO_CUARENTENA
    assert g["estado"] == "RADICADA", "el agente nunca la deja RESPONDIDA"
    assert g["codigo_respuesta"] == "RE9901"
    # La nota de antes no se borra (observación de A5).
    assert "revisión humana" in g["nota_workflow"]
    assert "La gestora pidió revisar la tarifa." in g["nota_workflow"]
    (t,) = _trabajos(Sesion, gid)
    assert t.estado == EstadoTrabajo.ESPERANDO_APROBACION.value
    assert t.activo == 0
    assert t.estado_glosa_previo == "RADICADA"
    assert t.huella_inicial and len(t.huella_inicial) == 64
    assert t.modo == config.modo()
    resumen = json.loads(t.resultado_json)
    assert resumen["estado"] == "lista_para_revision"
    assert "NO ACEPTA" not in t.resultado_json, "el trabajo no guarda el escrito"
    pasos = [p["a"] for p in json.loads(t.plan_json)["pasos"]]
    assert pasos == [
        "VALIDANDO",
        "PLANIFICANDO",
        "RECOPILANDO",
        "ANALIZANDO",
        "REDACTANDO",
        "VERIFICANDO",
        "ESPERANDO_APROBACION",
    ]
    (b,) = _bitacoras(Sesion, gid)
    assert b.decision == "CANDIDATA"
    assert b.modelo_utilizado == "modelo-de-prueba"
    s = Sesion()
    try:
        v = s.query(DictamenVersionRecord).filter(DictamenVersionRecord.glosa_id == gid).one()
        assert v.accion == "AGENTE_BORRADOR"
    finally:
        s.close()


def test_si_falla_antes_del_commit_la_glosa_no_cambia_y_el_trabajo_se_cierra(Sesion, monkeypatch):
    """Commit único: si algo falla entre el análisis y el commit, no queda nada a medias
    y el trabajo no se queda reclamando la glosa."""
    gid = _crear_glosa(Sesion)
    antes = _retrato_guardado(Sesion, gid)
    _con_soportes(monkeypatch)
    _analisis(monkeypatch)
    original = repositorio.registrar_bitacora

    def _falla(db, glosa, **kw):
        if kw.get("decision") == "CANDIDATA":
            raise RuntimeError("se cayó la bitácora")
        return original(db, glosa, **kw)

    monkeypatch.setattr(repositorio, "registrar_bitacora", _falla)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "error"
    assert _retrato_guardado(Sesion, gid) == antes
    (t,) = _trabajos(Sesion, gid)
    assert t.activo == 0 and t.estado == "ERROR" and t.error_codigo == "INESPERADO"


# ─── A1: SIN_RESPUESTA y los errores dejan la glosa EXACTAMENTE como estaba ──────


def test_a1_sin_escrito_real_deja_todos_los_campos_como_estaban(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, nota_workflow="Nota de la gestora.", score=12.0)
    antes = _retrato_guardado(Sesion, gid)
    _con_soportes(monkeypatch)
    _analisis(monkeypatch, dictamen=LETRERO)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "sin_respuesta"
    assert res["faltan"] == ["La historia clínica del día de la consulta."]
    assert _retrato_guardado(Sesion, gid) == antes, "ni el letrero ni el RE9901 quedan"
    (t,) = _trabajos(Sesion, gid)
    assert t.estado == EstadoTrabajo.ESPERANDO_DATOS.value and t.activo == 0
    (b,) = _bitacoras(Sesion, gid)
    assert b.decision == "SIN_RESPUESTA"


@pytest.mark.parametrize(
    "error, status",
    [
        (HTTPException(422, "Lo aceptado pasa lo objetado."), 422),
        (RuntimeError("se cayó la IA"), 500),
    ],
)
def test_a1_un_error_del_analisis_no_deja_nada_aunque_ya_hubiera_escrito(
    Sesion, monkeypatch, error, status
):
    """El análisis alcanza a dejar el borrador en la fila y después falla: nada queda
    (antes el re-análisis ya había guardado RESPONDIDA y el rollback no lo deshacía)."""
    gid = _crear_glosa(Sesion)
    antes = _retrato_guardado(Sesion, gid)
    _con_soportes(monkeypatch)
    _analisis(monkeypatch, error=error)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "error" and res["status"] == status
    assert _retrato_guardado(Sesion, gid) == antes
    (t,) = _trabajos(Sesion, gid)
    assert t.estado == "ERROR" and t.activo == 0
    (b,) = _bitacoras(Sesion, gid)
    assert b.decision == "ERROR"


def test_a1_el_reanalisis_real_en_modo_borrador_no_guarda_ni_responde(Sesion, monkeypatch):
    """`_reanalizar_impl(..., modo_borrador=True)` con el análisis de verdad del motor (la
    IA de mentira): el escrito queda en la fila de la sesión, sin commit, sin RESPONDIDA,
    sin versión y sin auditoría. Sin el modo, todo sigue como antes."""
    from app.models.db import AuditLogRecord
    from app.models.schemas import GlosaResult
    import app.api.routers.glosas as glosas_router

    class _IA:
        def __init__(self, **_kw):
            pass

        async def analizar(self, *_a, **_kw):
            return GlosaResult(
                tipo="RESPUESTA RE9901",
                resumen="Análisis de prueba",
                dictamen=RESPUESTA,
                codigo_glosa="TA0201",
                valor_objetado="$ 120.000",
                paciente="N/A",
                mensaje_tiempo="EN TÉRMINOS",
                color_tiempo="green",
                score=88.0,
                dias_restantes=10,
                modelo_ia="mock/fase-0",
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
            )

    monkeypatch.setattr(glosas_router, "GlosaService", _IA)
    peticion = glosas_router.ReanalizarRequest(tono="conciliador", modo_respuesta="defender")

    gid = _crear_glosa(Sesion)
    s = Sesion()
    try:
        asyncio.run(
            glosas_router._reanalizar_impl(gid, peticion, s, _usuario(Sesion), modo_borrador=True)
        )
        g = s.get(GlosaRecord, gid)
        assert g.dictamen and "NO ACEPTA" in g.dictamen
        assert g.estado == "RADICADA"
        # Otra conexión no ve nada: no hubo commit.
        assert _retrato_guardado(Sesion, gid)["dictamen"] is None
        s.rollback()
    finally:
        s.close()
    assert _retrato_guardado(Sesion, gid)["dictamen"] is None
    s = Sesion()
    try:
        assert not s.query(DictamenVersionRecord).filter_by(glosa_id=gid).count()
        assert not s.query(AuditLogRecord).filter_by(registro_id=gid).count()
    finally:
        s.close()

    # Sin el modo, como siempre: guarda, versión y auditoría.
    gid2 = _crear_glosa(Sesion, factura="HUS000654321")
    s = Sesion()
    try:
        asyncio.run(glosas_router._reanalizar_impl(gid2, peticion, s, _usuario(Sesion)))
    finally:
        s.close()
    assert "NO ACEPTA" in (_retrato_guardado(Sesion, gid2)["dictamen"] or "")
    s = Sesion()
    try:
        assert s.query(DictamenVersionRecord).filter_by(glosa_id=gid2).count() == 1
    finally:
        s.close()


# ─── A2: una persona cambia la glosa mientras corre la IA ────────────────────────


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("dictamen", "<p>Escrito a mano por la gestora, con su sustento completo.</p>"),
        ("decision_eps", "LEVANTADA"),
        ("workflow_state", "EN_REVISION"),
    ],
)
def test_a2_si_una_persona_cambia_la_glosa_el_agente_no_la_pisa(Sesion, monkeypatch, campo, valor):
    gid = _crear_glosa(Sesion)

    def _la_persona(glosa_id):
        s = Sesion()
        try:
            setattr(s.get(GlosaRecord, glosa_id), campo, valor)
            s.commit()
        finally:
            s.close()

    _con_soportes(monkeypatch)
    _analisis(monkeypatch, durante=_la_persona)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "cambio_durante_el_analisis"
    assert campo in res["campos_cambiados"]
    g = _retrato_guardado(Sesion, gid)
    assert g[campo] == valor, "lo de la persona se queda"
    assert g["workflow_state"] != ESTADO_CUARENTENA or campo == "workflow_state"
    assert g["codigo_respuesta"] is None, "nada del borrador del agente quedó"
    (t,) = _trabajos(Sesion, gid)
    assert t.estado == "BLOQUEADO" and t.error_codigo == "CAMBIO_DURANTE_EL_ANALISIS"
    (b,) = _bitacoras(Sesion, gid)
    assert b.decision == "BLOQUEADA"


def test_a2_la_comparacion_toma_la_fila_y_ve_lo_que_otro_guardo(Sesion):
    gid = _crear_glosa(Sesion)
    s = Sesion()
    try:
        g = s.get(GlosaRecord, gid)
        retrato = huella.tomar_retrato(g)
        assert huella.bloquear_y_comparar(s, g, retrato) == []
        s.rollback()
        otra = Sesion()
        try:
            otra.get(GlosaRecord, gid).valor_aceptado = 5000.0
            otra.commit()
        finally:
            otra.close()
        assert huella.bloquear_y_comparar(s, g, retrato) == ["valor_aceptado"]
        s.rollback()
    finally:
        s.close()


# ─── A3: sin índice listo, o sin soportes, no hay IA ────────────────────────────


@pytest.mark.parametrize(
    "estado_indice, total, esperado",
    [
        ("construyendo", 2, "soportes_en_construccion"),
        ("sin_servidor", 2, "soportes_no_disponibles"),
        ("sin_indice", 0, "soportes_no_disponibles"),
        ("error", 0, "soportes_no_disponibles"),
        ("sin_factura", 0, "soportes_no_disponibles"),
        ("listo", 0, "sin_soportes"),
    ],
)
def test_a3_sin_expediente_no_llama_a_la_ia(Sesion, monkeypatch, estado_indice, total, esperado):
    gid = _crear_glosa(Sesion)
    antes = _retrato_guardado(Sesion, gid)
    _con_soportes(monkeypatch, estado=estado_indice, total=total)
    _sin_ia(monkeypatch)

    res = _preparar(Sesion, gid)

    assert res["estado"] == esperado
    assert _retrato_guardado(Sesion, gid) == antes
    (b,) = _bitacoras(Sesion, gid)
    assert b.decision == "OMITIDA" and b.modelo_utilizado == ""
    (t,) = _trabajos(Sesion, gid)
    assert t.estado == "ESPERANDO_DATOS" and t.activo == 0


def test_a3_revisar_soportes_dice_error_si_el_indice_falla(Sesion, monkeypatch, caplog):
    from app.services import bandeja_glosas

    def _revienta(_db, _g):
        raise OSError(r"no se pudo abrir \\Prime\soportes\HUS000123456\PACIENTE_X.pdf")

    monkeypatch.setattr(bandeja_glosas, "soportes_de_la_glosa", _revienta)
    gid = _crear_glosa(Sesion)
    s = Sesion()
    try:
        with caplog.at_level(logging.DEBUG):
            r = orquestador.revisar_soportes(s, s.get(GlosaRecord, gid))
    finally:
        s.close()
    assert r["estado"] == "error" and r["total"] == 0
    # A7: el registro dice el tipo del error, no la ruta ni el nombre del archivo.
    assert "OSError" in caplog.text
    assert "PACIENTE_X" not in caplog.text and "Prime" not in caplog.text


@pytest.mark.parametrize(
    "stats, esperado",
    [
        ({"construyendo": True, "raiz_existe": True, "facturas_indexadas": 0}, "construyendo"),
        ({"raiz_existe": False, "raiz_motivo": "", "facturas_indexadas": 9}, "sin_servidor"),
        ({"raiz_existe": True, "facturas_indexadas": 0}, "sin_indice"),
        ({"raiz_existe": True, "facturas_indexadas": 9}, "listo"),
    ],
)
def test_a3_soportes_de_dice_en_que_esta_el_indice(monkeypatch, stats, esperado):
    import app.services.soportes_autodiscovery_service as sas
    from app.services import bandeja_glosas

    class _Indice:
        def lookup(self, *_a, **_k):
            return []

        def stats(self):
            return stats

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    assert bandeja_glosas.soportes_de("HUS000123456")["estado_indice"] == esperado


def test_a3_soportes_de_sin_factura_y_con_error(monkeypatch):
    import app.services.soportes_autodiscovery_service as sas
    from app.services import bandeja_glosas

    assert bandeja_glosas.soportes_de(None)["estado_indice"] == "sin_factura"

    def _revienta():
        raise RuntimeError("índice dañado")

    monkeypatch.setattr(sas, "get_indexer", _revienta)
    assert bandeja_glosas.soportes_de("HUS000123456")["estado_indice"] == "error"


# ─── A4: la calificación del motor no se oculta ─────────────────────────────────


def test_a4_un_borrador_no_listo_queda_en_revision_con_la_advertencia(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _con_soportes(monkeypatch)
    _analisis(monkeypatch, no_listo=True)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "lista_para_revision"
    assert res["veredicto"] == {"estado": "NO_LISTO", "motivos": 1}
    assert res["riesgo"] == "alto"
    assert "NO LISTO" in res["mensaje"]
    g = _retrato_guardado(Sesion, gid)
    assert "NO LISTO" in g["nota_workflow"]
    assert g["veredicto_radicar"] == "NO_LISTO"
    (b,) = _bitacoras(Sesion, gid)
    assert b.riesgo == "alto" and "NO LISTO" in b.regla_aplicada
    # El texto de los motivos (puede citar el escrito) no va al trabajo.
    (t,) = _trabajos(Sesion, gid)
    assert "contrato" not in (t.resultado_json or "")


# ─── A5: el código de respuesta no es una decisión de la entidad ─────────────────


def test_a5_codigo_de_un_intento_fallido_no_saca_la_glosa_del_agente(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, codigo_respuesta="RE9901", dictamen=LETRERO)
    s = Sesion()
    try:
        g = orquestador.tomar_de_la_bandeja(s, _usuario(Sesion))
        assert g is not None and g.id == gid
    finally:
        s.close()
    _con_soportes(monkeypatch)
    _analisis(monkeypatch)
    assert _preparar(Sesion, gid)["estado"] == "lista_para_revision"


@pytest.mark.parametrize(
    "campos",
    [
        {"decision_eps": "LEVANTADA"},
        {"numero_nota_credito": "NC-1"},
        {"valor_nota_credito": 1000.0},
        {"radicado_en": datetime(2026, 12, 1, tzinfo=timezone.utc)},
        {"valor_aceptado": 1000.0},
    ],
)
def test_a5_una_decision_real_si_la_saca(Sesion, monkeypatch, campos):
    gid = _crear_glosa(Sesion, **campos)
    _sin_ia(monkeypatch)
    assert _preparar(Sesion, gid)["estado"] == "con_decision_de_la_entidad"
    assert orquestador._decision_ya_tomada(SimpleNamespace(codigo_respuesta="RE9901")) is False


# ─── A6: el servicio mira de quién es la glosa ──────────────────────────────────


def test_a6_el_servicio_no_prepara_la_glosa_de_otra_persona(Sesion, monkeypatch):
    ajena = _crear_glosa(Sesion, auditor_email=OTRA, gestor_nombre="Otra auditora")
    antes = _retrato_guardado(Sesion, ajena)
    _sin_ia(monkeypatch)

    res = _preparar(Sesion, ajena, email=AUDITORA)

    assert res["estado"] == "sin_permiso"
    assert _retrato_guardado(Sesion, ajena) == antes
    assert not _trabajos(Sesion, ajena)


def test_a6_carga_la_glosa_de_la_base_y_no_confia_en_el_objeto(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, dictamen=RESPUESTA)
    _sin_ia(monkeypatch)
    s = Sesion()
    try:
        g = s.get(GlosaRecord, gid)
        g.dictamen = None  # alguien le borró el escrito en memoria, sin guardar
        res = asyncio.run(orquestador.preparar_glosa(s, g, _usuario(Sesion)))
    finally:
        s.close()
    assert res["estado"] == "ya_tiene_respuesta"
    assert _preparar(Sesion, 999999)["estado"] == "no_existe"


# ─── A7: los registros y la bitácora no llevan rutas ni nombres de archivo ───────


def test_a7_el_error_del_analisis_no_deja_rutas_en_la_bitacora_ni_en_el_registro(
    Sesion, monkeypatch, caplog
):
    gid = _crear_glosa(Sesion)
    _con_soportes(monkeypatch)
    _analisis(
        monkeypatch,
        error=HTTPException(
            500, r"No se pudo leer D:\SOPORTES\HUS000123456\PACIENTE_X_HC.pdf del servidor"
        ),
    )
    with caplog.at_level(logging.DEBUG):
        res = _preparar(Sesion, gid)
    (b,) = _bitacoras(Sesion, gid)
    assert "PACIENTE_X" not in b.regla_aplicada and "[ruta]" in b.regla_aplicada
    assert "PACIENTE_X" not in res["mensaje"]
    assert "PACIENTE_X" not in caplog.text
    (t,) = _trabajos(Sesion, gid)
    assert "PACIENTE_X" not in (t.error_mensaje or "")


# ─── A8: la bitácora siempre guarda un JSON válido ──────────────────────────────


def test_a8_muchos_tipos_de_soporte_dan_un_json_valido():
    tipos = [f"tipo_de_soporte_muy_largo_{i:04d}" for i in range(600)]
    texto = repositorio.soportes_para_la_bitacora(tipos)
    assert len(texto) <= config.TOPE_BITACORA
    lista = json.loads(texto)
    assert lista[-1].startswith("…y ") and lista[-1].endswith(" más")
    assert int(lista[-1].split()[1]) == 600 - (len(lista) - 1)
    assert json.loads(repositorio.soportes_para_la_bitacora([])) == []


# ─── A9: el flujo se compara sin mayúsculas ni espacios ─────────────────────────


def test_a9_la_cuarentena_escrita_distinto_tambien_cuenta(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, workflow_state=f"  {ESTADO_CUARENTENA.lower()} ", dictamen=RESPUESTA)
    pendiente_rara = _crear_glosa(
        Sesion, workflow_state=f" {ESTADO_CUARENTENA.lower()}", dictamen=LETRERO
    )
    _sin_ia(monkeypatch)
    assert _preparar(Sesion, gid)["estado"] == "ya_lista_para_revision"
    s = Sesion()
    try:
        ids = [g.id for g in orquestador.candidatas(s, _usuario(Sesion))]
    finally:
        s.close()
    assert gid not in ids and pendiente_rara not in ids


# ─── A10: la reclamación vale entre procesos y la siguiente se intenta ───────────


def _trabajo_activo(Sesion, gid, *, hace=timedelta(minutes=1)):
    s = Sesion()
    try:
        s.add(
            AgenteTrabajoRecord(
                glosa_id=gid,
                modo="asistido",
                estado="ANALIZANDO",
                activo=1,
                iniciado_en=datetime.now(timezone.utc) - hace,
            )
        )
        s.commit()
    finally:
        s.close()


def test_a10_otro_proceso_la_tiene_y_siguiente_pasa_a_la_otra(Sesion, monkeypatch):
    primera = _crear_glosa(Sesion, fecha_recepcion=datetime(2026, 1, 2, tzinfo=timezone.utc))
    segunda = _crear_glosa(
        Sesion, factura="HUS000654321", fecha_recepcion=datetime(2026, 6, 2, tzinfo=timezone.utc)
    )
    s = Sesion()
    try:
        orden = [g.id for g in orquestador.candidatas(s, _usuario(Sesion))]
    finally:
        s.close()
    assert set(orden) == {primera, segunda}
    ocupada, libre = orden[0], orden[1]
    _trabajo_activo(Sesion, ocupada)
    _con_soportes(monkeypatch)
    llamadas = _analisis(monkeypatch)

    assert _preparar(Sesion, ocupada)["estado"] == "en_curso"
    s = Sesion()
    try:
        res = asyncio.run(orquestador.preparar_siguiente(s, _usuario(Sesion)))
    finally:
        s.close()
    assert res["estado"] == "lista_para_revision" and res["glosa_id"] == libre
    assert len(llamadas) == 1
    assert _retrato_guardado(Sesion, ocupada)["workflow_state"] == "RADICADA"


def test_a10_un_trabajo_que_se_cayo_no_bloquea_para_siempre(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _trabajo_activo(Sesion, gid, hace=timedelta(minutes=config.MINUTOS_DE_UN_TRABAJO + 5))
    _con_soportes(monkeypatch)
    _analisis(monkeypatch)

    assert _preparar(Sesion, gid)["estado"] == "lista_para_revision"
    viejo, nuevo = _trabajos(Sesion, gid)
    assert viejo.estado == "ERROR" and viejo.error_codigo == "SE_CAYO" and viejo.activo == 0
    assert nuevo.estado == "ESPERANDO_APROBACION"


def test_a10_el_candado_del_proceso_se_suelta_siempre(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _con_soportes(monkeypatch)
    _analisis(monkeypatch, error=RuntimeError("se cayó"))
    _preparar(Sesion, gid)
    assert gid not in orquestador._EN_CURSO
    assert fachada._EN_CURSO is orquestador._EN_CURSO


def test_siguiente_no_gasta_ia_dos_veces_seguidas_en_la_misma_glosa(Sesion, monkeypatch):
    """Consecuencia de A1 (lo propuso Claude): como la glosa queda intacta cuando el motor
    no escribe, «siguiente» la volvería a tomar de primera. Espera `HORAS_DE_ESPERA`;
    pedida por su número, no espera."""
    gid = _crear_glosa(Sesion)
    _con_soportes(monkeypatch)
    llamadas = _analisis(monkeypatch, dictamen=LETRERO)
    s = Sesion()
    try:
        r1 = asyncio.run(orquestador.preparar_siguiente(s, _usuario(Sesion)))
        r2 = asyncio.run(orquestador.preparar_siguiente(s, _usuario(Sesion)))
    finally:
        s.close()
    assert r1["estado"] == "sin_respuesta" and r1["glosa_id"] == gid
    assert r2["estado"] == "sin_glosas"
    assert len(llamadas) == 1

    assert _preparar(Sesion, gid)["estado"] == "sin_respuesta"
    assert len(llamadas) == 2

    s = Sesion()
    try:
        for t in s.query(AgenteTrabajoRecord).filter_by(glosa_id=gid):
            t.terminado_en = datetime.now(timezone.utc) - timedelta(
                hours=config.HORAS_DE_ESPERA + 1
            )
        s.commit()
        r3 = asyncio.run(orquestador.preparar_siguiente(s, _usuario(Sesion)))
    finally:
        s.close()
    assert r3["glosa_id"] == gid and len(llamadas) == 3


def test_un_indice_caido_no_hace_esperar_a_la_glosa(Sesion, monkeypatch):
    """Un servidor de soportes caído es de todas las glosas: no las saca de «siguiente»."""
    gid = _crear_glosa(Sesion)
    _con_soportes(monkeypatch, estado="sin_servidor")
    _sin_ia(monkeypatch)
    assert _preparar(Sesion, gid)["estado"] == "soportes_no_disponibles"
    s = Sesion()
    try:
        assert [g.id for g in orquestador.candidatas(s, _usuario(Sesion))] == [gid]
    finally:
        s.close()


# ─── A11: la ruta, sin el parámetro que sobraba, y siempre por detrás ───────────


def test_a11_las_rutas_no_piden_request():
    from app.api.routers import agente_bandeja as rutas

    for funcion in (rutas.preparar_siguiente, rutas.preparar_glosa):
        assert "request" not in inspect.signature(funcion).parameters


def test_las_rutas_del_agente_corren_siempre_por_detras():
    """Si alguien renombra una ruta del agente, esta prueba avisa que dejó de correr por
    detrás (observación de la auditoría sobre `RUTAS_SIEMPRE_POR_DETRAS`)."""
    from app.api.routers.agente_bandeja import router
    from app.core.por_detras import RUTAS_SIEMPRE_POR_DETRAS

    rutas = [r for r in router.routes if "POST" in getattr(r, "methods", set())]
    assert len(rutas) == 2
    for r in rutas:
        ejemplo = r.path.replace("{glosa_id:int}", "123")
        assert RUTAS_SIEMPRE_POR_DETRAS["POST"].match(ejemplo), r.path


# ─── Las piezas: estados, huella, nota y el contrato con la bandeja ─────────────


def test_las_transiciones_del_trabajo():
    camino = [
        EstadoTrabajo.RECIBIDO,
        EstadoTrabajo.VALIDANDO,
        EstadoTrabajo.PLANIFICANDO,
        EstadoTrabajo.RECOPILANDO,
        EstadoTrabajo.ANALIZANDO,
        EstadoTrabajo.REDACTANDO,
        EstadoTrabajo.VERIFICANDO,
        EstadoTrabajo.ESPERANDO_APROBACION,
    ]
    for actual, nuevo in zip(camino, camino[1:]):
        assert transicion(actual, nuevo) == nuevo
    with pytest.raises(TransicionInvalida):
        transicion(EstadoTrabajo.RECIBIDO, EstadoTrabajo.ANALIZANDO)
    with pytest.raises(TransicionInvalida):
        transicion(EstadoTrabajo.ESPERANDO_APROBACION, EstadoTrabajo.APROBADO_PARA_RADICAR)
    assert (
        transicion(
            EstadoTrabajo.ESPERANDO_APROBACION,
            EstadoTrabajo.APROBADO_PARA_RADICAR,
            por_humano=True,
        )
        == EstadoTrabajo.APROBADO_PARA_RADICAR
    )
    for final in FINALES:
        assert permitidas(final) == frozenset()
    for activo in ACTIVOS:
        assert {EstadoTrabajo.ERROR, EstadoTrabajo.BLOQUEADO} <= permitidas(activo)
    # RADICADO solo se alcanza desde APROBADO_PARA_RADICAR.
    for estado in EstadoTrabajo:
        if estado != EstadoTrabajo.APROBADO_PARA_RADICAR:
            assert EstadoTrabajo.RADICADO not in permitidas(estado)


def test_la_huella_cambia_con_el_escrito_y_no_con_el_formato():
    a = {"dictamen": "<p>uno</p>", "valor_aceptado": 0, "radicado_en": None, "estado": "X"}
    b = dict(a, valor_aceptado=0.0, radicado_en="")
    assert huella.huella(a) == huella.huella(b)
    assert huella.huella(a) != huella.huella(dict(a, dictamen="<p>dos</p>"))
    assert huella._igual(datetime(2026, 12, 17, 10, 0), "2026-12-17 10:00:00.000000")


def test_el_estado_de_la_glosa_para_revision():
    assert orquestador._estado_para_revision(None) == "RADICADA"
    assert orquestador._estado_para_revision("  ") == "RADICADA"
    assert orquestador._estado_para_revision("RESPONDIDA") == "RADICADA"
    assert orquestador._estado_para_revision("EN_TRAMITE") == "EN_TRAMITE"


def test_la_nota_conserva_la_de_antes_y_cabe():
    nota = "Agente de bandeja: respuesta preparada para revisión humana."
    assert orquestador._con_la_nota_de_antes(nota, None) == nota
    junta = orquestador._con_la_nota_de_antes(nota, "Revisar la tarifa.")
    assert junta.endswith("Nota anterior: Revisar la tarifa.")
    larga = orquestador._con_la_nota_de_antes(nota, "x" * 2000)
    assert len(larga) <= config.TOPE_NOTA and larga.startswith(nota)


def test_el_contrato_con_la_bandeja():
    """El agente usa estas piezas de `bandeja_glosas`; si cambian de nombre, aquí se nota
    (observación de la auditoría sobre las funciones privadas)."""
    from app.services import bandeja_glosas

    for nombre in (
        "_de_quien",
        "_orden_de_la_bandeja",
        "en_juego",
        "es_de_quien",
        "soportes_de_la_glosa",
        "soportes_de",
    ):
        assert callable(getattr(bandeja_glosas, nombre)), nombre
    assert list(inspect.signature(bandeja_glosas.es_de_quien).parameters)[:3] == [
        "db",
        "usuario",
        "glosa_id",
    ]


def test_ningun_servicio_importa_el_paquete_del_agente_salvo_la_fachada():
    """Regla de importación del prompt maestro (sección 4): ningún servicio existente
    importa el paquete del agente, salvo su fachada. Las rutas sí lo llaman (es su
    trabajo: «los routers solo llaman al servicio»)."""
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2] / "app"
    culpables = []
    for carpeta in ("services", "core", "models", "repositories", "arranque"):
        for archivo in (raiz / carpeta).rglob("*.py"):
            relativo = archivo.relative_to(raiz).as_posix()
            if relativo.startswith("services/agente/") or relativo == "services/agente_bandeja.py":
                continue
            texto = archivo.read_text(encoding="utf-8", errors="replace")
            if "app.services.agente." in texto or "from app.services.agente import" in texto:
                culpables.append(relativo)
    assert culpables == []
