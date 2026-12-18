"""Fase 4 del agente de IA (17-12-2026): la aprobación humana con token de un solo uso,
preparar la radicación y radicar con el flujo de siempre.

Criterio de salida del prompt maestro: ningún camino automático radica sin una aprobación
humana válida; con aprobación válida se usa el flujo existente y se registra el resultado.
Y las pruebas 114 y 115: un token vencido, un escrito cambiado o un usuario sin rol no
liberan ni radican; sin aprobación nunca se radica; si el flujo no es seguro, el agente
contesta `no_disponible`.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import (
    AgenteAprobacionRecord,
    AgenteTrabajoRecord,
    AuditLogRecord,
    AutoPilotBitacoraRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
    UsuarioRecord,
)
from app.services import radicacion_eps
from app.services.agente import aprobacion, consulta, orquestador, radicacion
from app.services.agente.aprobacion import NoSePuede, TokenInvalido
from app.services.agente.estado import EstadoTrabajo, TransicionInvalida, transicion
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
COORDINACION = "coordinacion@prueba.local"
COORDINACION_2 = "coordinacion2@prueba.local"
OTRA = "otra@prueba.local"
PACIENTE = "JUAN PEREZ GOMEZ"
RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def Sesion(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTE_MODO", raising=False)
    eng = create_engine(
        f"sqlite:///{tmp_path / 'fase4.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    fabrica = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    s = fabrica()
    s.add_all(
        [
            UsuarioRecord(email=e, nombre=e, rol="COORDINADOR", activo=1, must_change_password=0)
            for e in (COORDINACION, COORDINACION_2)
        ]
        + [
            UsuarioRecord(
                email=OTRA, nombre="Otra", rol="AUDITOR", activo=1, must_change_password=0
            )
        ]
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion, email=COORDINACION):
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
        paciente=PACIENTE,
        factura="HUS000123456",
        codigo_glosa="CL0101",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        texto_glosa_original="CL0101 PERTINENCIA: NO SE JUSTIFICA LA ESTANCIA.",
        auditor_email=COORDINACION,
        fecha_radicacion_factura=datetime(2026, 11, 2, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, 11, 10, tzinfo=timezone.utc),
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


def _soportes(monkeypatch):
    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": "listo",
            "total": 2,
            "exigidos": 1,
            "citados": 0,
            "exige": [],
            "tipos": ["historia_clinica"],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )


def _analisis(monkeypatch, *, no_listo=False):
    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = RESPUESTA
        g.modelo_ia = "modelo-de-prueba"
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=no_listo,
                motivos_bloqueo=["Un freno del motor."] if no_listo else [],
                faltan_datos=[],
                soportes_citados={
                    "citas": [
                        {
                            "documento": "la historia",
                            "archivo": "HC.pdf",
                            "pagina": 2,
                            "hallado": True,
                        }
                    ]
                },
            ),
            RESPUESTA,
        )
        return {"glosa_id": glosa_id, "soportes_leidos": 1}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)


def _trabajo_listo(Sesion, monkeypatch, *, no_listo=False, **kw) -> tuple[int, int]:
    """Una glosa que el agente dejó en la bandeja de aprobación: (glosa_id, trabajo_id)."""
    gid = _crear_glosa(Sesion, **kw)
    _soportes(monkeypatch)
    _analisis(monkeypatch, no_listo=no_listo)
    s = Sesion()
    try:
        res = asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion)))
    finally:
        s.close()
    assert res["estado"] == "lista_para_revision", res
    return gid, res["resultado"]["trabajo_id"]


def _con(Sesion, funcion, *args, email=COORDINACION, **kw):
    s = Sesion()
    try:
        return funcion(s, _usuario(Sesion, email), *args, **kw)
    finally:
        s.close()


def _fila(Sesion, modelo, id_):
    s = Sesion()
    try:
        f = s.get(modelo, id_)
        s.expunge(f)
        return f
    finally:
        s.close()


def _cambiar(Sesion, modelo, id_, **valores):
    s = Sesion()
    try:
        f = s.get(modelo, id_)
        for k, v in valores.items():
            setattr(f, k, v)
        s.commit()
    finally:
        s.close()


def _aprobar(Sesion, trabajo_id, accion="liberar_borrador", **kw):
    vista = _con(Sesion, aprobacion.para_aprobar, trabajo_id, **kw)
    return _con(
        Sesion,
        aprobacion.aprobar,
        trabajo_id,
        accion=accion,
        huella_vista=vista["huella"],
        **kw,
    )


# ─── Aprobar y liberar ───────────────────────────────────────────────────────────


def test_la_vista_de_aprobacion_trae_el_borrador_y_su_huella(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    vista = _con(Sesion, aprobacion.para_aprobar, tid)
    g = _fila(Sesion, GlosaRecord, gid)
    assert vista["borrador"]["dictamen"] == RESPUESTA
    assert vista["huella"] == aprobacion.huella_del_contenido(g) and len(vista["huella"]) == 64
    assert vista["verificacion"]["bloqueos"] == []
    assert vista["acciones"]["liberar_borrador"]["puede"] is True
    assert vista["acciones"]["radicar"]["puede"] is False
    assert vista["minutos_del_token"] == 10


def test_aprobar_entrega_un_token_que_no_queda_en_claro(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    r = _aprobar(Sesion, tid)
    token = r["token"]
    assert r["estado"] == "aprobada" and len(token) >= 40
    fila = _fila(Sesion, AgenteAprobacionRecord, r["aprobacion_id"])
    assert fila.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert fila.estado == "aprobada" and fila.aprobado_por == COORDINACION
    s = Sesion()
    try:
        textos = [a.detalle or "" for a in s.query(AuditLogRecord).all()]
        textos += [t.resultado_json or "" for t in s.query(AgenteTrabajoRecord).all()]
        textos += [b.regla_aplicada or "" for b in s.query(AutoPilotBitacoraRecord).all()]
    finally:
        s.close()
    assert textos and not any(token in t for t in textos)
    assert any("AGENTE_APROBACION" == a for a in _acciones_de_auditoria(Sesion))


def _acciones_de_auditoria(Sesion) -> list[str]:
    s = Sesion()
    try:
        return [a.accion for a in s.query(AuditLogRecord).order_by(AuditLogRecord.id)]
    finally:
        s.close()


def test_liberar_con_el_token_usa_el_clic_de_siempre_y_sirve_una_vez(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    token = _aprobar(Sesion, tid)["token"]

    r = _con(Sesion, aprobacion.liberar, tid, token)

    assert r["estado"] == "liberada"
    g = _fila(Sesion, GlosaRecord, gid)
    assert g.workflow_state == "RESPONDIDA" and COORDINACION in g.nota_workflow
    t = _fila(Sesion, AgenteTrabajoRecord, tid)
    assert t.estado == "APROBADO_PARA_RADICAR"
    assert t.aprobado_por == COORDINACION
    assert t.aprobacion_token_hash == hashlib.sha256(token.encode()).hexdigest()
    s = Sesion()
    try:
        decisiones = [b.decision for b in s.query(AutoPilotBitacoraRecord).all()]
        (fila,) = s.query(AgenteAprobacionRecord).all()
        assert fila.estado == "usada" and fila.usada_en is not None
    finally:
        s.close()
    assert "LIBERADA_POR_HUMANO" in decisiones
    s = Sesion()
    try:
        t, g = s.get(AgenteTrabajoRecord, tid), s.get(GlosaRecord, gid)
        with pytest.raises(TokenInvalido, match="ya se usó"):
            aprobacion.validar(s, _usuario(Sesion), t, g, token, "liberar_borrador")
    finally:
        s.close()


def test_sin_token_o_con_un_token_vencido_no_se_libera(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    with pytest.raises(TokenInvalido, match="apruebe primero"):
        _con(Sesion, aprobacion.liberar, tid, "")
    r = _aprobar(Sesion, tid)
    _cambiar(
        Sesion,
        AgenteAprobacionRecord,
        r["aprobacion_id"],
        expira_en=datetime.now(timezone.utc) - timedelta(seconds=1),
    )
    with pytest.raises(TokenInvalido, match="venció"):
        _con(Sesion, aprobacion.liberar, tid, r["token"])
    assert _fila(Sesion, GlosaRecord, gid).workflow_state == ESTADO_CUARENTENA
    assert _fila(Sesion, AgenteTrabajoRecord, tid).estado == "ESPERANDO_APROBACION"


def test_si_el_escrito_cambia_la_aprobacion_ya_no_sirve(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    vista = _con(Sesion, aprobacion.para_aprobar, tid)
    r = _aprobar(Sesion, tid)
    _cambiar(Sesion, GlosaRecord, gid, dictamen=RESPUESTA.replace("SUSTENTA", "SUSTENTÓ", 1))
    with pytest.raises(TokenInvalido, match="cambió"):
        _con(Sesion, aprobacion.liberar, tid, r["token"])
    with pytest.raises(NoSePuede) as e:
        _con(
            Sesion,
            aprobacion.aprobar,
            tid,
            accion="liberar_borrador",
            huella_vista=vista["huella"],
        )
    assert e.value.codigo == "CAMBIO_EL_ESCRITO"
    assert _fila(Sesion, GlosaRecord, gid).workflow_state == ESTADO_CUARENTENA


def test_la_aprobacion_es_de_quien_aprobo_y_de_su_accion(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    token = _aprobar(Sesion, tid)["token"]
    with pytest.raises(TokenInvalido, match="otra persona"):
        _con(Sesion, aprobacion.liberar, tid, token, email=COORDINACION_2)
    s = Sesion()
    try:
        t = s.get(AgenteTrabajoRecord, tid)
        g = s.get(GlosaRecord, gid)
        with pytest.raises(TokenInvalido, match="ni de esta acción"):
            aprobacion.validar(s, _usuario(Sesion), t, g, token, "radicar")
    finally:
        s.close()
    # La auditora que no es la gestora no ve el trabajo.
    with pytest.raises(consulta.SinPermiso):
        _con(Sesion, aprobacion.para_aprobar, tid, email=OTRA)
    # Y el token sigue sin usar: lo usa quien aprobó.
    assert _con(Sesion, aprobacion.liberar, tid, token)["estado"] == "liberada"


def test_el_verificador_frena_la_aprobacion_salvo_aprobar_igual(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch, no_listo=True)
    vista = _con(Sesion, aprobacion.para_aprobar, tid)
    assert vista["verificacion"]["bloqueos"]
    with pytest.raises(NoSePuede) as e:
        _con(
            Sesion, aprobacion.aprobar, tid, accion="liberar_borrador", huella_vista=vista["huella"]
        )
    assert e.value.codigo == "BLOQUEOS" and e.value.detalle
    r = _con(
        Sesion,
        aprobacion.aprobar,
        tid,
        accion="liberar_borrador",
        huella_vista=vista["huella"],
        igual=True,
    )
    fila = _fila(Sesion, AgenteAprobacionRecord, r["aprobacion_id"])
    assert r["igual"] is True and r["con_bloqueos"] >= 1
    assert fila.igual == 1 and fila.con_bloqueos >= 1


def test_solo_se_aprueba_el_ultimo_trabajo_de_la_glosa(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    s = Sesion()
    try:
        s.add(AgenteTrabajoRecord(glosa_id=gid, modo="asistido", estado="OMITIDO", activo=0))
        s.commit()
    finally:
        s.close()
    vista = _con(Sesion, aprobacion.para_aprobar, tid)
    assert vista["acciones"]["liberar_borrador"]["puede"] is False
    with pytest.raises(NoSePuede, match="más nuevo"):
        _aprobar(Sesion, tid)


def test_rechazar_devuelve_la_glosa_y_bloquea_el_trabajo(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    with pytest.raises(NoSePuede) as e:
        _con(Sesion, aprobacion.rechazar, tid, "  ")
    assert e.value.codigo == "SIN_MOTIVO"

    r = _con(Sesion, aprobacion.rechazar, tid, f"No sirve, revisar lo de {PACIENTE}")

    assert r["estado"] == "rechazado"
    t = _fila(Sesion, AgenteTrabajoRecord, tid)
    assert t.estado == "BLOQUEADO" and t.error_codigo == "RECHAZADO_POR_HUMANO"
    g = _fila(Sesion, GlosaRecord, gid)
    assert g.workflow_state == "RADICADA"
    s = Sesion()
    try:
        (fila,) = s.query(AgenteAprobacionRecord).all()
        assert fila.estado == "rechazada"
        assert fila.motivo_rechazo == "[el motivo nombraba al paciente: no se guardó]"
        assert "PEREZ" not in (t.error_mensaje or "")
    finally:
        s.close()
    # Ya no hay nada que aprobar.
    with pytest.raises(NoSePuede):
        _aprobar(Sesion, tid)


# ─── Preparar la radicación ──────────────────────────────────────────────────────


def _pdf_de_prueba(monkeypatch):
    import app.services.pdf_radicable as modulo

    monkeypatch.setattr(
        modulo, "pdf_radicable", lambda _db, g, **kw: (b"%PDF-1.4 prueba", f"respuesta_{g.id}.pdf")
    )


def test_preparar_arma_la_lista_y_el_pdf_sin_radicar(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    _pdf_de_prueba(monkeypatch)
    monkeypatch.setattr(radicacion_eps, "motivo_de_calidad", lambda *a, **k: None)
    antes = _fila(Sesion, GlosaRecord, gid)

    r = _con(Sesion, radicacion.preparar, tid)

    assert r["listo"] is True and r["radico"] is False
    assert r["estado_del_trabajo"] == "LISTO_PARA_RADICAR"
    items = {i["clave"]: i["ok"] for i in r["lista_de_chequeo"]}
    assert items["liberada"] is False  # es el paso de la persona
    assert items["pdf"] is True and items["escrito"] is True
    (doc,) = r["documentos"]
    assert doc["sha256"] == hashlib.sha256(b"%PDF-1.4 prueba").hexdigest()
    assert r["puede_radicar"] is False and r["pasos"]
    despues = _fila(Sesion, GlosaRecord, gid)
    assert despues.workflow_state == ESTADO_CUARENTENA
    assert despues.dictamen == antes.dictamen
    s = Sesion()
    try:
        assert s.query(RadicacionEpsRecord).count() == 0
        assert s.query(TrabajoBotRecord).count() == 0
    finally:
        s.close()
    guardado = json.loads(_fila(Sesion, AgenteTrabajoRecord, tid).resultado_json)
    assert guardado["preparacion"]["listo"] is True

    # Si después algo se rompe, el trabajo vuelve a esperar a la persona.
    monkeypatch.setattr(radicacion_eps, "motivo_de_calidad", lambda *a, **k: "Freno de hoy.")
    r2 = _con(Sesion, radicacion.preparar, tid)
    assert r2["listo"] is False and r2["estado_del_trabajo"] == "ESPERANDO_APROBACION"
    assert any("Freno de hoy" in f for f in r2["faltantes"])


def test_el_paso_de_listo_a_esperar_es_del_agente_y_aprobar_de_una_persona():
    E = EstadoTrabajo
    assert transicion(E.ESPERANDO_APROBACION, E.LISTO_PARA_RADICAR) == E.LISTO_PARA_RADICAR
    assert transicion(E.LISTO_PARA_RADICAR, E.ESPERANDO_APROBACION) == E.ESPERANDO_APROBACION
    for desde in (E.ESPERANDO_APROBACION, E.LISTO_PARA_RADICAR):
        with pytest.raises(TransicionInvalida):
            transicion(desde, E.APROBADO_PARA_RADICAR)
    with pytest.raises(TransicionInvalida):
        transicion(E.APROBADO_PARA_RADICAR, E.RADICADO)


# ─── Radicar ─────────────────────────────────────────────────────────────────────


def _liberada(Sesion, monkeypatch, **kw) -> tuple[int, int]:
    gid, tid = _trabajo_listo(Sesion, monkeypatch, **kw)
    token = _aprobar(Sesion, tid)["token"]
    _con(Sesion, aprobacion.liberar, tid, token)
    return gid, tid


def test_en_modo_asistido_no_se_radica_y_se_dice_el_paso(Sesion, monkeypatch):
    gid, tid = _liberada(Sesion, monkeypatch, eps="FOMAG")
    llamadas = []
    import app.services.robot_desde_la_ventana as ventana

    monkeypatch.setattr(ventana, "pedir_al_robot", lambda *a, **k: llamadas.append(1))

    r = _aprobar(Sesion, tid, accion="radicar")
    assert r["estado"] == "no_disponible" and "token" not in r
    assert "asistido" in r["motivo"] and r["pasos"]
    r2 = _con(Sesion, radicacion.radicar, tid, "x" * 40, "GI-33-5882-2026")
    assert r2["estado"] == "no_disponible" and r2["radico"] is False
    assert llamadas == []
    s = Sesion()
    try:
        assert s.query(AgenteAprobacionRecord).filter_by(accion="radicar").count() == 0
        assert s.query(RadicacionEpsRecord).count() == 0
    finally:
        s.close()


def test_en_modo_completo_sin_robot_tampoco(Sesion, monkeypatch):
    monkeypatch.setenv("AGENTE_MODO", "completo")
    gid, tid = _liberada(Sesion, monkeypatch)
    r = _aprobar(Sesion, tid, accion="radicar")
    assert r["estado"] == "no_disponible"
    assert "no tiene un robot" in r["motivo"]


def _robot_de_prueba(monkeypatch):
    import app.services.robot_desde_la_ventana as ventana

    pedidos = []

    def _pedir(db, glosa, usuario, gi, *, ensayo=False, aunque_no_listo=False):
        pedidos.append({"glosa": glosa.id, "gi": gi, "igual": aunque_no_listo, "ensayo": ensayo})
        return {
            "trabajo_id": 77,
            "ensayo": False,
            "gi": gi,
            "portal": "FOMAG",
            "nombre": "Horus (FOMAG)",
            "como_va": {"radicada": False},
        }

    monkeypatch.setattr(ventana, "pedir_al_robot", _pedir)
    monkeypatch.setattr(radicacion_eps, "motivo_no_radicable", lambda *a, **k: None)
    return pedidos


def test_en_modo_completo_con_robot_usa_el_camino_de_la_ventana(Sesion, monkeypatch):
    monkeypatch.setenv("AGENTE_MODO", "completo")
    gid, tid = _liberada(Sesion, monkeypatch, eps="FOMAG")
    pedidos = _robot_de_prueba(monkeypatch)
    r = _aprobar(Sesion, tid, accion="radicar")
    token = r["token"]

    with pytest.raises(NoSePuede) as e:
        _con(Sesion, radicacion.radicar, tid, token, "no es un gi")
    assert e.value.codigo == "GI_MALO" and pedidos == []

    salida = _con(Sesion, radicacion.radicar, tid, token, "gi 33 5882 2026")

    assert salida["estado"] == "pedida_al_robot" and salida["corrida"] == 77
    assert pedidos == [{"glosa": gid, "gi": "GI-33-5882-2026", "igual": False, "ensayo": False}]
    fila = _fila(Sesion, AgenteAprobacionRecord, r["aprobacion_id"])
    assert fila.estado == "usada" and "corrida #77" in fila.resultado
    t = _fila(Sesion, AgenteTrabajoRecord, tid)
    assert t.estado == "APROBADO_PARA_RADICAR"
    assert json.loads(t.resultado_json)["radicacion"]["corrida"] == 77
    assert "AGENTE_RADICACION_PEDIDA" in _acciones_de_auditoria(Sesion)
    with pytest.raises(TokenInvalido, match="ya se usó"):
        _con(Sesion, radicacion.radicar, tid, token, "GI-33-5882-2026")
    assert len(pedidos) == 1


def test_seguimiento_deja_el_trabajo_radicado_con_el_comprobante(Sesion, monkeypatch):
    gid, tid = _liberada(Sesion, monkeypatch)
    r = _con(Sesion, radicacion.seguimiento, tid)
    assert r["radicada"] is False and r["estado_del_trabajo"] == "APROBADO_PARA_RADICAR"

    _cambiar(Sesion, GlosaRecord, gid, workflow_state="RADICADA_EN_EPS", numero_radicado="R-123")
    s = Sesion()
    try:
        s.add(
            RadicacionEpsRecord(
                glosa_id=gid,
                clave_idempotencia="x|y|z|w",
                eps="ENTIDAD FICTICIA",
                portal="FOMAG",
                estado="RADICADA",
                radicado_numero="R-123",
                comprobante_sha256="a" * 64,
                radicado_en=datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc),
            )
        )
        s.commit()
    finally:
        s.close()

    r = _con(Sesion, radicacion.seguimiento, tid)

    assert r["se_cerro_ahora"] is True and r["estado_del_trabajo"] == "RADICADO"
    datos = json.loads(_fila(Sesion, AgenteTrabajoRecord, tid).resultado_json)["radicacion"]
    assert datos["radicado"] == "R-123" and datos["comprobante_sha256"] == "a" * 64


def test_la_radicada_por_fuera_cierra_el_trabajo_que_esperaba(Sesion, monkeypatch):
    gid, tid = _trabajo_listo(Sesion, monkeypatch)
    _cambiar(Sesion, GlosaRecord, gid, workflow_state="RADICADA_EN_EPS")
    r = _con(Sesion, radicacion.seguimiento, tid)
    t = _fila(Sesion, AgenteTrabajoRecord, tid)
    assert r["se_cerro_ahora"] is True
    assert t.estado == "OMITIDO" and t.error_codigo == "RADICADA_POR_FUERA"


# ─── Nada radica sin una aprobación ──────────────────────────────────────────────


def test_el_robot_solo_se_pide_despues_de_gastar_una_aprobacion():
    """Ningún camino automático radica: en el paquete del agente, el robot y el libro de
    radicación solo se tocan en `radicacion.radicar`, después de gastar la aprobación; el
    trabajo del agente (el orquestador) no los toca nunca."""
    carpeta = RAIZ / "app" / "services" / "agente"
    for archivo in carpeta.glob("*.py"):
        texto = archivo.read_text(encoding="utf-8")
        for llamada in ("pedir_al_robot(", "encolar(", "dejar_radicada("):
            if archivo.name != "radicacion.py":
                assert llamada not in texto, f"{archivo.name} llama {llamada}"
    texto = (carpeta / "radicacion.py").read_text(encoding="utf-8")
    assert texto.count("pedir_al_robot(") == 1
    assert "encolar(" not in texto and "dejar_radicada(" not in texto
    cuerpo = texto[texto.index("def radicar(") :]
    assert cuerpo.index("aprobacion.consumir(") < cuerpo.index("pedir_al_robot(")
    orq = (carpeta / "orquestador.py").read_text(encoding="utf-8")
    assert not re.search(r"\bradicacion\.|import radicacion|, radicacion\b", orq)
