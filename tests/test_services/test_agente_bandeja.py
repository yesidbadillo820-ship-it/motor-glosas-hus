"""Piloto del agente de bandeja: toma una glosa, revisa soportes y deja el
escrito listo para revisión humana sin enviar ni radicar nada."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    AuditLogRecord,
    AutoPilotBitacoraRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import agente_bandeja as agente
from app.services.agente import orquestador
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
TEXTO_GLOSA = "TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR COBRADO EN LA CONSULTA 890201."


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture
def usuario(Session):
    s = Session()
    u = UsuarioRecord(
        email="gestor@prueba.local",
        nombre="Gestor de prueba",
        rol="COORDINADOR",
        activo=1,
        must_change_password=0,
    )
    s.add(u)
    s.commit()
    s.refresh(u)
    s.expunge(u)
    s.close()
    return u


def _crear_glosa(Session, **kw) -> int:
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
        texto_glosa_original=TEXTO_GLOSA,
        auditor_email="gestor@prueba.local",
        fecha_recepcion=datetime.now(timezone.utc),
    )
    campos.update(kw)
    s = Session()
    g = GlosaRecord(**campos)
    s.add(g)
    s.commit()
    gid = g.id
    s.close()
    return gid


def _leer(Session, gid):
    s = Session()
    try:
        g = s.get(GlosaRecord, gid)
        s.expunge(g)
        return g
    finally:
        s.close()


def _revision(estado="listo", total=2):
    """Lo que devuelve `revisar_soportes`: el estado del índice y los conteos (17-12-2026,
    hallazgo A3: el agente solo sigue a la IA con el índice `listo` y algún soporte)."""
    return {
        "estado": estado,
        "total": total,
        "exigidos": 1,
        "citados": 1,
        "exige": ["la historia clínica"],
        "tipos": ["historia_clinica", "rips"],
        "construyendo": estado == "construyendo",
        "motivo": None,
        "sin_servidor": None,
    }


def _reanalizar_falso(dictamen=RESPUESTA):
    """El re-análisis en modo borrador: escribe en la fila y NO guarda (17-12-2026, A1).
    Escribe RESPONDIDA y BORRADOR a propósito: el agente tiene que dejar el estado de antes
    y la bandeja de aprobación aunque el análisis los cambie."""

    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        assert kwargs.get("modo_borrador") is True, "el agente debe pedir el modo borrador"
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = dictamen
        g.modelo_ia = "modelo-de-prueba"
        g.confianza_score = 91.0
        g.codigo_respuesta = "RE9901"
        g.estado = "RESPONDIDA"
        g.workflow_state = "BORRADOR"
        return {
            "glosa_id": glosa_id,
            "soportes_leidos": 2,
            "soportes_en_el_indice": 3,
            "avisos": ["Un soporte no se pudo leer."],
            "modelo_ia": "modelo-de-prueba",
        }

    return _impl


def test_toma_la_siguiente_abierta_y_sin_escrito(Session, usuario):
    cerrada = _crear_glosa(Session, estado="ACEPTADA", dictamen=None)
    en_aprobacion = _crear_glosa(Session, workflow_state=ESTADO_CUARENTENA, dictamen=RESPUESTA)
    con_escrito = _crear_glosa(Session, dictamen=RESPUESTA)
    pendiente = _crear_glosa(Session, dictamen="<p>PENDIENTE DE ANÁLISIS</p>")

    s = Session()
    try:
        g = agente.tomar_de_la_bandeja(s, usuario)
        assert g is not None
        assert g.id == pendiente
        assert g.id not in (cerrada, en_aprobacion, con_escrito)
    finally:
        s.close()


def test_prepara_y_deja_en_aprobacion_humana(Session, usuario, monkeypatch):
    gid = _crear_glosa(Session)
    monkeypatch.setattr(orquestador, "revisar_soportes", lambda _db, _g: _revision())
    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _reanalizar_falso())

    s = Session()
    try:
        g = s.get(GlosaRecord, gid)
        res = asyncio.run(agente.preparar_glosa(s, g, usuario))
    finally:
        s.close()

    assert res["estado"] == "lista_para_revision"
    assert res["workflow_state"] == ESTADO_CUARENTENA
    assert [p["paso"] for p in res["pasos"]] == [
        "tomar_de_bandeja",
        "revisar_soportes",
        "preparar_respuesta",
        "dejar_para_revision",
    ]
    g = _leer(Session, gid)
    assert g.workflow_state == ESTADO_CUARENTENA
    assert g.estado == "RADICADA"
    assert g.dictamen == RESPUESTA
    assert "revisión humana" in (g.nota_workflow or "")

    s = Session()
    try:
        b = (
            s.query(AutoPilotBitacoraRecord)
            .filter(AutoPilotBitacoraRecord.glosa_id == gid)
            .order_by(AutoPilotBitacoraRecord.id.desc())
            .first()
        )
        assert b.decision == "CANDIDATA"
        assert b.actor == "gestor@prueba.local"
        assert b.confianza == pytest.approx(0.91)
        assert "soporte:historia_clinica" in json.loads(b.soportes_analizados)
        assert "No se envió ni se radicó" in b.regla_aplicada
        audit = (
            s.query(AuditLogRecord)
            .filter(
                AuditLogRecord.registro_id == gid,
                AuditLogRecord.accion == "AGENTE_BANDEJA_PREPARAR",
            )
            .first()
        )
        assert audit is not None
    finally:
        s.close()


def test_no_avanza_si_el_indice_de_soportes_se_esta_armando(Session, usuario, monkeypatch):
    gid = _crear_glosa(Session)
    monkeypatch.setattr(
        orquestador, "revisar_soportes", lambda _db, _g: _revision(estado="construyendo")
    )

    async def _no_debe_llamar(*_a, **_k):  # pragma: no cover - no debe llegar
        raise AssertionError("No debe llamar al análisis con el índice a medio armar")

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _no_debe_llamar)

    s = Session()
    try:
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, gid), usuario))
    finally:
        s.close()

    assert res["estado"] == "soportes_en_construccion"
    assert _leer(Session, gid).workflow_state == "RADICADA"
    s = Session()
    try:
        b = s.query(AutoPilotBitacoraRecord).filter(AutoPilotBitacoraRecord.glosa_id == gid).first()
        assert b.decision == "OMITIDA"
    finally:
        s.close()


def test_sin_escrito_real_no_queda_en_aprobacion_humana(Session, usuario, monkeypatch):
    gid = _crear_glosa(Session)
    monkeypatch.setattr(orquestador, "revisar_soportes", lambda _db, _g: _revision())
    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(
        glosas_router,
        "_reanalizar_impl",
        _reanalizar_falso(
            dictamen="<div>GLOSA REQUIERE SOPORTES — pendiente de análisis con IA.</div>"
        ),
    )

    s = Session()
    try:
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, gid), usuario))
    finally:
        s.close()

    assert res["estado"] == "sin_respuesta"
    g = _leer(Session, gid)
    assert g.workflow_state == "RADICADA"
    assert g.estado == "RADICADA"
    # A1 (17-12-2026): nada del intento queda en la fila; antes quedaban el letrero, el
    # código RE9901 y el flujo en BORRADOR, y la glosa no se volvía a tomar nunca.
    assert g.dictamen is None
    assert g.codigo_respuesta is None
    assert g.modelo_ia is None
    s = Session()
    try:
        b = s.query(AutoPilotBitacoraRecord).filter(AutoPilotBitacoraRecord.glosa_id == gid).first()
        assert b.decision == "SIN_RESPUESTA"
    finally:
        s.close()


def test_coordinacion_con_alcance_mias_ve_solo_sus_glosas(Session, usuario):
    ajena = _crear_glosa(
        Session,
        auditor_email="otra@prueba.local",
        gestor_nombre="Otra gestora",
        fecha_recepcion=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    propia = _crear_glosa(
        Session,
        auditor_email=usuario.email,
        gestor_nombre=usuario.nombre,
        fecha_recepcion=datetime(2026, 6, 2, tzinfo=timezone.utc),
    )

    s = Session()
    try:
        con_mias = agente.tomar_de_la_bandeja(s, usuario, alcance="mias")
        con_todas = agente.tomar_de_la_bandeja(s, usuario, alcance="todas")
    finally:
        s.close()

    assert con_mias is not None and con_mias.id == propia
    assert con_mias.id != ajena
    # La coordinación sí puede ver las de todo el equipo cuando pide «todas».
    assert con_todas is not None and con_todas.id == ajena


def test_no_reemplaza_un_escrito_real_que_ya_existe(Session, usuario, monkeypatch):
    gid = _crear_glosa(Session, dictamen=RESPUESTA)

    async def _no_debe_llamar(*_a, **_k):  # pragma: no cover - no debe llegar
        raise AssertionError("No debe re-analizar una glosa con escrito real")

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _no_debe_llamar)

    s = Session()
    try:
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, gid), usuario))
    finally:
        s.close()

    assert res["estado"] == "ya_tiene_respuesta"
    g = _leer(Session, gid)
    assert g.dictamen == RESPUESTA
    assert g.workflow_state == "RADICADA"


def test_no_toma_ni_prepara_glosas_respondidas_o_enviadas(Session, usuario):
    respondida = _crear_glosa(
        Session,
        estado="RESPONDIDA",
        workflow_state="BORRADOR",
        dictamen=None,
        fecha_recepcion=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    enviada = _crear_glosa(
        Session,
        estado="ENVIADA",
        workflow_state="BORRADOR",
        dictamen=None,
        fecha_recepcion=datetime(2026, 1, 3, tzinfo=timezone.utc),
    )
    pendiente = _crear_glosa(
        Session,
        estado="RADICADA",
        dictamen=None,
        fecha_recepcion=datetime(2026, 6, 2, tzinfo=timezone.utc),
    )

    s = Session()
    try:
        g = agente.tomar_de_la_bandeja(s, usuario)
        assert g is not None and g.id == pendiente
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, respondida), usuario))
        assert res["estado"] == "cerrada"
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, enviada), usuario))
        assert res["estado"] == "cerrada"
    finally:
        s.close()

    assert _leer(Session, respondida).workflow_state == "BORRADOR"
    assert _leer(Session, enviada).workflow_state == "BORRADOR"


def test_encuentra_pendiente_aunque_haya_muchas_glosas_con_escrito(Session, usuario):
    for i in range(85):
        _crear_glosa(
            Session,
            factura=f"HUS0001{i:05d}",
            dictamen=RESPUESTA,
            auditor_email=usuario.email,
            fecha_recepcion=datetime(2025, 1, 2, tzinfo=timezone.utc),
        )
    pendiente = _crear_glosa(
        Session,
        factura="HUS000999999",
        dictamen=None,
        auditor_email=usuario.email,
        fecha_recepcion=datetime(2026, 6, 2, tzinfo=timezone.utc),
    )

    s = Session()
    try:
        g = agente.tomar_de_la_bandeja(s, usuario, limite=80)
    finally:
        s.close()

    assert g is not None and g.id == pendiente


def test_no_prepara_dos_veces_la_misma_glosa_a_la_vez(Session, usuario):
    gid = _crear_glosa(Session)
    assert agente._reclamar_glosa(gid)
    s = Session()
    try:
        res = asyncio.run(agente.preparar_glosa(s, s.get(GlosaRecord, gid), usuario))
    finally:
        s.close()
        agente._soltar_glosa(gid)

    assert res["estado"] == "en_curso"
    assert _leer(Session, gid).workflow_state == "RADICADA"


def test_rutas_del_agente():
    from app.api.routers.agente_bandeja import router

    assert router.prefix == "/agente/bandeja"
    rutas = {r.path for r in router.routes}
    assert "/agente/bandeja/siguiente" in rutas
    assert "/agente/bandeja/preparar/{glosa_id:int}" in rutas
