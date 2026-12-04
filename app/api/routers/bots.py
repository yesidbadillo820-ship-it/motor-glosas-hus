"""Los bots del hospital, ADMINISTRADOS desde la plataforma.

Ciclo de vida completo de un trabajo: encolar → reclamar (agente del PC)
→ progreso → finalizar (o error) — con cancelar y reintentar desde la
pantalla. El tablero muestra por bot: estado vivo, cola, última corrida,
equipo, usuario, duración promedio, espera promedio y cuántas van hoy.
Todo queda en la auditoría.

El agente del PC no conoce ningún bot por nombre: recibe el comando desde
el catálogo (bots_hus) al reclamar. Cero if/else por pagador.

07-10-2026. Cada consulta del agente deja su LATIDO (`agentes_pc`): la
pantalla dice qué PC está escuchando y desde cuándo, o que no hay ninguno
—antes los 31 bots decían «nunca ha corrido» y no había cómo saber que el
agente ni siquiera llegaba al servidor—. Y lo que se escribe en el
formulario de cada bot se valida al encolar y viaja como la lista exacta de
argumentos que el bot espera (`bots_hus.armar_argumentos`).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior, get_usuario_actual
from app.api.routers.lotes import ULTIMO_RECHAZO, verificar_token_agente
from app.core.config import get_settings
from app.core.tz import a_utc
from app.database import get_db
from app.models.db import AgentePCRecord, TrabajoBotRecord, UsuarioRecord
from app.core.logging_utils import logger
from app.services import asignacion_de_facturas as asignacion
from app.services import bots_hus, cola_bots, envios_factura

router = APIRouter(prefix="/bots", tags=["bots"])

ESTADOS_ABIERTOS = ("PENDIENTE", "RECLAMADO")

# El agente consulta cada 10 s y, mientras corre un bot, avisa que sigue
# vivo al menos cada 30 s. Sin noticias en 90 s, el PC se da por apagado.
SEGUNDOS_PARA_DARLO_POR_APAGADO = 90

# La llave que trae `.env.example`. Si el servidor sigue con esa, cualquiera
# que haya leído el repositorio puede hacerse pasar por el agente.
LLAVE_DE_EJEMPLO = "CAMBIAR_POR_UNA_CADENA_LARGA_ALEATORIA"


class EjecutarIn(BaseModel):
    parametros: dict = Field(default_factory=dict)


class ReclamarIn(BaseModel):
    equipo: str = Field(..., min_length=2, max_length=200)
    version: str = Field(default="", max_length=40)  # vacía = agente de antes del latido


class LatidoIn(BaseModel):
    equipo: str = Field(..., min_length=2, max_length=200)
    version: str = Field(default="", max_length=40)
    ocupado: str = Field(default="", max_length=300)  # en qué está, si está ocupado


# En qué está cada agente cuando no está corriendo un bot de la cola —hoy,
# subiendo un lote de Excel a un portal— (07-10-2026). Vive en memoria, como
# el último rechazo: el motor corre en un solo proceso, y el agente lo
# repite cada 30 s mientras dure.
OCUPADO: dict[str, tuple[str, datetime]] = {}


class ProgresoIn(BaseModel):
    mensaje: str = Field(..., min_length=1, max_length=1000)


class FinalizarIn(BaseModel):
    exito: bool
    registro: str = Field(default="", max_length=20000)
    error: str = Field(default="", max_length=4000)


def _trabajo_dict(t: TrabajoBotRecord, usuario=None) -> dict:
    """El trabajo como lo ve `usuario`. 20-11-2026 (PN-65): el gestor ve el
    estado de todos (si el robot está ocupado, en cola o falló), pero el
    detalle —parámetros, avance, registro y error, que nombran facturas— solo
    de lo que pidió él. Sin `usuario` (llamadas internas), completo."""
    d = _trabajo_completo(t)
    if usuario is not None and not asignacion.es_de_quien_lo_pidio(usuario, t.pedido_por):
        d.update(
            {
                "parametros": {},
                "progreso": "En curso" if t.estado == "RECLAMADO" else None,
                "error": "Falló" if t.error else None,
                "registro": None,
                "detalle_oculto": asignacion.LO_PIDIO_OTRA_PERSONA,
            }
        )
    return d


def _trabajo_completo(t: TrabajoBotRecord) -> dict:
    return {
        "id": t.id,
        "bot_id": t.bot_id,
        "estado": t.estado,
        "pedido_por": t.pedido_por,
        "equipo": t.equipo,
        "parametros": json.loads(t.parametros or "{}"),
        "progreso": t.progreso,
        # Con la zona (+00:00): sin ella, el navegador las tomaba como hora de
        # Colombia y la tarjeta mostraba la corrida 5 horas después.
        "creado_en": a_utc(t.creado_en).isoformat() if t.creado_en else None,
        "reclamado_en": a_utc(t.reclamado_en).isoformat() if t.reclamado_en else None,
        "terminado_en": a_utc(t.terminado_en).isoformat() if t.terminado_en else None,
        "cancelado_por": t.cancelado_por,
        "error": (t.error or "")[:1000] or None,
        "registro": (t.registro or "")[:4000] or None,
    }


# Vive en `app/services/cola_bots.py` (06-11-2026): «Subir Excel» también encola.
_auditar = cola_bots.auditar


def _gancho(nombre: str, funcion, *args) -> None:
    """Lo que anota el estado de cada factura (`envios_factura`) nunca tumba la
    cola: si falla, se dice en el registro del motor y la cola sigue."""
    try:
        funcion(*args)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[BOTS] No se pudo anotar el estado por factura ({nombre}): {e}")
        try:
            args[0].rollback()
        except Exception:
            pass  # adorno: deshacer lo que ya falló; el aviso va arriba


def _estadisticas(trabajos: list[TrabajoBotRecord]) -> dict:
    """Duración y espera promedio (segundos) + cuántas corridas van hoy."""
    duraciones, esperas = [], []
    hoy = 0
    for t in trabajos:
        if t.reclamado_en and t.terminado_en:
            duraciones.append((a_utc(t.terminado_en) - a_utc(t.reclamado_en)).total_seconds())
        if t.creado_en and t.reclamado_en:
            esperas.append((a_utc(t.reclamado_en) - a_utc(t.creado_en)).total_seconds())
        if t.creado_en and a_utc(t.creado_en).date() == date.today():
            hoy += 1
    return {
        "duracion_promedio_seg": round(sum(duraciones) / len(duraciones)) if duraciones else None,
        "espera_promedio_seg": round(sum(esperas) / len(esperas)) if esperas else None,
        "ejecutadas_hoy": hoy,
    }


def _ficha_viva(b, trabajos: list[TrabajoBotRecord], usuario=None) -> dict:
    pendientes = [t for t in trabajos if t.estado == "PENDIENTE"]
    corriendo = next((t for t in trabajos if t.estado == "RECLAMADO"), None)
    cerrados = [t for t in trabajos if t.estado in ("TERMINADO", "ERROR", "CANCELADO")]
    ultimo = cerrados[0] if cerrados else None
    ultimo_error = next((t for t in cerrados if t.estado == "ERROR"), None)
    if corriendo:
        estado = "CORRIENDO"
    elif pendientes:
        estado = "EN COLA"
    elif ultimo and ultimo.estado == "ERROR":
        estado = "ERROR"
    else:
        estado = "DISPONIBLE"
    ficha = b.como_dict()
    ficha.update(
        {
            "estado": estado,
            "pendientes": len(pendientes),
            "trabajo_corriendo": _trabajo_dict(corriendo, usuario) if corriendo else None,
            "ultima_ejecucion": _trabajo_dict(ultimo, usuario) if ultimo else None,
            "ultimo_error": _trabajo_dict(ultimo_error, usuario) if ultimo_error else None,
            "total_corridas": len(cerrados),
            **_estadisticas(trabajos),
        }
    )
    return ficha


def _lote_dict(lote, tarea, usuario=None) -> dict:
    d = _lote_completo(lote, tarea)
    if usuario is not None and not asignacion.es_de_quien_lo_pidio(usuario, lote.creado_por):
        # PN-65: el lote de otro gestor dice su estado, no sus facturas.
        d.update(
            {
                "archivo": None,
                "tarea_error": "Falló" if d.get("tarea_error") else None,
                "resumen": None,
                "solo_factura": None,
                "detalle_oculto": asignacion.LO_PIDIO_OTRA_PERSONA,
            }
        )
    return d


def _lote_completo(lote, tarea) -> dict:
    return {
        "id": lote.id,
        "archivo": lote.nombre_archivo,
        "estado": lote.estado,
        "total_facturas": lote.total_facturas,
        "total_glosas": lote.total_glosas,
        "creado_por": lote.creado_por,
        "creado_en": a_utc(lote.creado_en).isoformat() if lote.creado_en else None,
        "equipo": tarea.agente if tarea else None,
        "tarea_estado": tarea.estado if tarea else None,
        "tarea_error": (tarea.error or "")[:300] if tarea and tarea.error else None,
        "resumen": json.loads(lote.resumen) if lote.resumen else None,
        "solo_factura": lote.solo_factura,
    }


def _enriquecer_con_lotes(db, b, ficha: dict, usuario=None) -> dict:
    """Los bots que van por Lotes muestran SU cola real en la tarjeta:
    el lote en curso (o el último), sus facturas y en qué equipo corre.
    El estado de la tarjeta sale del lote, no de la cola universal."""
    from sqlalchemy.orm import defer

    from app.models.db import LoteRecord, TareaLoteRecord

    lotes = (
        db.query(LoteRecord)
        # Ronda 31: sin defer, cada lote arrastra su Excel binario (hasta
        # 20 MB) a RAM en cada carga del tablero — reventaba la instancia.
        .options(defer(LoteRecord.excel_archivo))
        .filter(LoteRecord.pagador == b.sistema)
        .order_by(LoteRecord.id.desc())
        .limit(3)
        .all()
    )
    if not lotes:
        ficha["lotes"] = []
        return ficha
    detallados = []
    for lote in lotes:
        tarea = (
            db.query(TareaLoteRecord)
            .filter(TareaLoteRecord.lote_id == lote.id)
            .order_by(TareaLoteRecord.id.desc())
            .first()
        )
        detallados.append(_lote_dict(lote, tarea, usuario))
    ficha["lotes"] = detallados
    ultimo = detallados[0]
    if ultimo["estado"] == "EN_PROCESO" or ultimo["tarea_estado"] == "RECLAMADA":
        ficha["estado"] = "CORRIENDO"
    elif ultimo["estado"] == "EN_COLA" or ultimo["tarea_estado"] == "PENDIENTE":
        # Solo el estado: los pendientes de la cola universal no se tocan,
        # porque Cancelar/Reintentar de esa cola no aplican a los lotes.
        ficha["estado"] = "EN COLA"
    elif ultimo["estado"] == "ERROR" or ultimo["tarea_estado"] == "ERROR":
        ficha["estado"] = "ERROR"
    elif ultimo["estado"] == "COMPLETADO_CON_PENDIENTES":
        # El bot terminó pero quedaron facturas sin responder en el portal:
        # eso NO es una tarjeta verde.
        ficha["estado"] = "CON PENDIENTES"
    return ficha


def _trabajos_por_bot(db) -> dict[str, list[TrabajoBotRecord]]:
    filas = db.query(TrabajoBotRecord).order_by(TrabajoBotRecord.id.desc()).limit(1000).all()
    por_bot: dict[str, list[TrabajoBotRecord]] = {}
    for t in filas:
        por_bot.setdefault(t.bot_id, []).append(t)
    return por_bot


# ─── El latido de los agentes ────────────────────────────────────────────


def _latido(db, equipo: str, version: str | None = None) -> None:
    """Anota que ese PC acaba de dar señales de vida."""
    if not equipo:
        return
    fila = db.query(AgentePCRecord).filter(AgentePCRecord.equipo == equipo[:200]).first()
    if fila is None:
        fila = AgentePCRecord(equipo=equipo[:200])
        db.add(fila)
    if version is not None:
        fila.version = version[:40]
    fila.ultima_consulta = datetime.now(timezone.utc)


def _estado_agentes(db) -> dict:
    """Lo que la pantalla necesita para decir si hay quién corra los bots."""
    token = get_settings().agente_lotes_token or ""
    ahora = datetime.now(timezone.utc)
    equipos = []
    filas = db.query(AgentePCRecord).order_by(AgentePCRecord.ultima_consulta.desc()).limit(10).all()
    for f in filas:
        if not f.ultima_consulta:
            continue
        segundos = max(0, int((ahora - a_utc(f.ultima_consulta)).total_seconds()))
        texto, desde = OCUPADO.get(f.equipo, ("", None))
        ocupado = texto if desde and (ahora - desde).total_seconds() <= 120 else ""
        equipos.append(
            {
                "equipo": f.equipo,
                "version": f.version or "",
                "ultima_consulta": a_utc(f.ultima_consulta).isoformat(),
                "segundos_desde": segundos,
                "conectado": segundos <= SEGUNDOS_PARA_DARLO_POR_APAGADO,
                "version_vieja": (f.version or "") != bots_hus.VERSION_AGENTE,
                "ocupado": ocupado,
            }
        )
    # Un agente que consulta con la llave equivocada no deja latido: se ve
    # por el último rechazo (solo cuándo y desde dónde, nunca la llave).
    rechazo = None
    cuando = ULTIMO_RECHAZO.get("cuando")
    if cuando:
        hace = int((ahora - cuando).total_seconds())
        if 0 <= hace <= 600:
            rechazo = {"segundos_desde": hace, "desde": ULTIMO_RECHAZO.get("desde", "")}
    return {
        "habilitado": bool(token),
        "llave_de_ejemplo": token == LLAVE_DE_EJEMPLO,
        "version_esperada": bots_hus.VERSION_AGENTE,
        "conectados": sum(1 for e in equipos if e["conectado"]),
        "equipos": equipos,
        "rechazo_reciente": rechazo,
    }


# ─── La cola (rutas literales ANTES de /{bot_id}) ────────────────────────


@router.get("/trabajos")
def cola_de_trabajos(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """La cola completa: lo pendiente, lo que corre y lo último cerrado."""
    filas = db.query(TrabajoBotRecord).order_by(TrabajoBotRecord.id.desc()).limit(100).all()
    abiertos = [t for t in filas if t.estado in ESTADOS_ABIERTOS]
    return {
        "abiertos": [_trabajo_dict(t, current_user) for t in abiertos],
        "recientes": [
            _trabajo_dict(t, current_user) for t in filas if t.estado not in ESTADOS_ABIERTOS
        ][:30],
    }


@router.post("/trabajos/reclamar")
def reclamar_trabajo(
    body: ReclamarIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """El agente del PC pide trabajo: se lleva el pendiente más viejo,
    con el comando y los argumentos que dice el catálogo (el agente no sabe
    de pagadores). Cada consulta, haya trabajo o no, cuenta como latido."""
    _latido(db, body.equipo, body.version)
    db.commit()
    t = (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.estado == "PENDIENTE")
        .order_by(TrabajoBotRecord.id)
        .first()
    )
    if t is None:
        return Response(status_code=204)
    b = bots_hus.obtener(t.bot_id)
    parametros = json.loads(t.parametros or "{}")
    try:
        argumentos = bots_hus.armar_argumentos(b, parametros) if b else []
    except bots_hus.ParametrosInvalidos as e:
        # Se validó al encolar; si el catálogo cambió después, el trabajo
        # se cierra con la explicación en vez de correr el bot a medias.
        t.estado = "ERROR"
        t.equipo = body.equipo[:200]
        t.terminado_en = datetime.now(timezone.utc)
        t.error = f"Los datos del trabajo ya no sirven: {e}"
        t.progreso = "No se corrió"
        db.commit()
        return Response(status_code=204)
    t.estado = "RECLAMADO"
    t.equipo = body.equipo[:200]
    t.reclamado_en = datetime.now(timezone.utc)
    t.progreso = f"Reclamado por {t.equipo}"
    db.commit()
    return {
        "trabajo_id": t.id,
        "bot_id": t.bot_id,
        "comando": b.comando_pc if b else "",
        "argumentos": argumentos,
        "parametros": parametros,
        "limite_segundos": (b.limite_minutos if b else 60) * 60,
    }


@router.post("/agentes/latido")
def latido_del_agente(
    body: LatidoIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """«Sigo aquí, y estoy en esto». Lo manda el agente cada 30 s mientras
    sube un lote de Excel a un portal: en ese rato no reclama trabajos de la
    cola, y sin este aviso la pantalla lo daba por apagado a los 90 s."""
    _latido(db, body.equipo, body.version)
    db.commit()
    if body.ocupado.strip():
        OCUPADO[body.equipo[:200]] = (body.ocupado.strip()[:300], datetime.now(timezone.utc))
    else:
        OCUPADO.pop(body.equipo[:200], None)
    return {"ok": True}


@router.get("/trabajos/{trabajo_id}")
def detalle_trabajo(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    t = db.get(TrabajoBotRecord, trabajo_id)
    if not t:
        raise HTTPException(404, "Trabajo no encontrado")
    d = _trabajo_dict(t, current_user)
    if not d.get("detalle_oculto"):
        d["registro"] = (t.registro or "")[:20000] or None  # acá sí completo
    return d


@router.post("/trabajos/{trabajo_id}/progreso")
def reportar_progreso(
    trabajo_id: int,
    body: ProgresoIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    t = db.get(TrabajoBotRecord, trabajo_id)
    if not t:
        raise HTTPException(404, "Trabajo no encontrado")
    if t.estado != "RECLAMADO":
        # El agente lee este 409 como «suelte el trabajo»: así se detiene
        # un bot que alguien canceló desde la pantalla.
        raise HTTPException(409, f"El trabajo está en estado {t.estado}, no RECLAMADO")
    t.progreso = body.mensaje[:1000]
    _latido(db, t.equipo or "")
    db.commit()
    return {"ok": True}


@router.post("/trabajos/{trabajo_id}/finalizar")
def finalizar_trabajo(
    trabajo_id: int,
    body: FinalizarIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    t = db.get(TrabajoBotRecord, trabajo_id)
    if not t:
        raise HTTPException(404, "Trabajo no encontrado")
    if t.estado != "RECLAMADO":
        raise HTTPException(409, f"El trabajo está en estado {t.estado}, no RECLAMADO")
    t.estado = "TERMINADO" if body.exito else "ERROR"
    t.terminado_en = datetime.now(timezone.utc)
    t.registro = body.registro[:20000]
    t.error = (body.error or "")[:4000] or None
    t.progreso = "Terminado" if body.exito else "Falló"
    db.commit()
    _gancho("al terminar", envios_factura.al_terminar, db, t, body.registro)
    _auditar(
        db,
        f"agente@{t.equipo or 'pc'}",
        "AGENTE_PC",
        "BOT_TERMINADO" if body.exito else "BOT_ERROR",
        t,
        (body.error or body.registro or ""),
    )
    return {"ok": True, "estado": t.estado}


# ─── Los bots ────────────────────────────────────────────────────────────


@router.get("")
def tablero_de_bots(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El tablero completo: cada bot del hospital con su estado vivo."""
    por_bot = _trabajos_por_bot(db)
    grupos: dict[str, list[dict]] = {}
    for b in bots_hus.catalogo():
        ficha = _ficha_viva(b, por_bot.get(b.id, []), current_user)
        if b.disparo == "lotes":
            ficha = _enriquecer_con_lotes(db, b, ficha, current_user)
        grupos.setdefault(b.grupo, []).append(ficha)
    abiertos = sum(1 for ts in por_bot.values() for t in ts if t.estado in ESTADOS_ABIERTOS)
    return {
        "total_bots": len(bots_hus.catalogo()),
        "trabajos_abiertos": abiertos,
        "agente": _estado_agentes(db),
        "grupos": [{"nombre": g, "bots": bs} for g, bs in grupos.items()],
    }


@router.get("/{bot_id}")
def detalle_bot(
    bot_id: str,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """La ficha viva de UN bot + su historial completo (30 últimas)."""
    b = bots_hus.obtener(bot_id)
    if b is None:
        raise HTTPException(404, f"No existe el bot '{bot_id}'")
    trabajos = (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id == bot_id)
        .order_by(TrabajoBotRecord.id.desc())
        .limit(30)
        .all()
    )
    ficha = _ficha_viva(b, trabajos, current_user)
    if b.disparo == "lotes":
        ficha = _enriquecer_con_lotes(db, b, ficha, current_user)
    ficha["historial"] = [_trabajo_dict(t, current_user) for t in trabajos]
    return ficha


@router.post("/{bot_id}/ejecutar")
def ejecutar_bot(
    bot_id: str,
    data: EjecutarIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Encola el bot. Los de nube remiten a su conversor; los de lotes, a
    «Radicar en portales», donde se sube el Excel de respuestas."""
    b = bots_hus.obtener(bot_id)
    if b is None:
        raise HTTPException(404, f"No existe el bot '{bot_id}'")
    if b.disparo == "automatizacion":
        return {
            "encolado": False,
            "motivo": "nube",
            "mensaje": "Este corre en la nube: usá su tarjeta de conversores (subir archivo → descargar).",
            "automatizacion_id": b.automatizacion_id,
        }
    if b.disparo == "lotes":
        return {
            "encolado": False,
            "motivo": "lotes",
            "mensaje": (
                "Este se dispara desde «Radicar en portales» → «📤 Subir Excel de "
                "respuestas»: el agente del PC lo sube al portal."
            ),
        }

    try:
        t = cola_bots.encolar(db, b, data.parametros, current_user)
    except bots_hus.ParametrosInvalidos as e:
        # Se dice aquí, al pedirlo, y no una hora después desde el PC.
        raise HTTPException(422, str(e))
    _gancho("al encolar", _anotar_al_encolar, db, t, data.parametros, current_user)
    return {"encolado": True, "trabajo_id": t.id, "bot": b.nombre}


def _anotar_al_encolar(db, t, parametros, usuario) -> None:
    if envios_factura.al_encolar(db, t, parametros, usuario):
        db.commit()


@router.post("/{bot_id}/cancelar")
def cancelar_bot(
    bot_id: str,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cancela lo abierto de ese bot (lo pendiente sale de la cola; lo
    reclamado queda marcado y el agente lo abandona al reportar)."""
    if bots_hus.obtener(bot_id) is None:
        raise HTTPException(404, f"No existe el bot '{bot_id}'")
    abiertos = (
        db.query(TrabajoBotRecord)
        .filter(
            TrabajoBotRecord.bot_id == bot_id,
            TrabajoBotRecord.estado.in_(ESTADOS_ABIERTOS),
        )
        .all()
    )
    if not abiertos:
        raise HTTPException(409, "Ese bot no tiene trabajos abiertos para cancelar")
    # PN-65: el gestor cancela lo que pidió él, no lo de otro gestor.
    abiertos = [t for t in abiertos if asignacion.es_de_quien_lo_pidio(current_user, t.pedido_por)]
    if not abiertos:
        raise HTTPException(
            409,
            "Los trabajos abiertos de ese robot los pidió otra persona: no se cancelan desde aquí.",
        )
    for t in abiertos:
        t.estado = "CANCELADO"
        t.terminado_en = datetime.now(timezone.utc)
        t.cancelado_por = current_user.email
        t.progreso = "Cancelado"
        _auditar(db, current_user.email, current_user.rol, "BOT_CANCELADO", t)
    db.commit()
    for t in abiertos:
        _gancho("al cancelar", envios_factura.al_cancelar, db, t)
    return {"ok": True, "cancelados": len(abiertos)}


@router.post("/{bot_id}/reintentar")
def reintentar_bot(
    bot_id: str,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Re-encola el último trabajo fallido o cancelado, con sus mismos
    parámetros."""
    if bots_hus.obtener(bot_id) is None:
        raise HTTPException(404, f"No existe el bot '{bot_id}'")
    fallidos = (
        db.query(TrabajoBotRecord)
        .filter(
            TrabajoBotRecord.bot_id == bot_id,
            TrabajoBotRecord.estado.in_(("ERROR", "CANCELADO")),
        )
        .order_by(TrabajoBotRecord.id.desc())
        .limit(200)
        .all()
    )
    # PN-65: el gestor reintenta el suyo, con sus mismos datos; nunca el de otro.
    ultimo = next(
        (t for t in fallidos if asignacion.es_de_quien_lo_pidio(current_user, t.pedido_por)),
        None,
    )
    if ultimo is None:
        raise HTTPException(409, "Ese bot no tiene un trabajo fallido o cancelado para reintentar")
    t = TrabajoBotRecord(
        bot_id=bot_id,
        parametros=ultimo.parametros,
        pedido_por=current_user.email,
        progreso=f"Reintento del trabajo #{ultimo.id}",
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    _auditar(db, current_user.email, current_user.rol, "BOT_REINTENTADO", t, f"origen #{ultimo.id}")
    _gancho(
        "al reintentar",
        _anotar_al_encolar,
        db,
        t,
        json.loads(ultimo.parametros or "{}"),
        current_user,
    )
    return {"ok": True, "trabajo_id": t.id, "reintenta_a": ultimo.id}


@router.get("/{bot_id}/historial")
def historial_bot(
    bot_id: str,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    if bots_hus.obtener(bot_id) is None:
        raise HTTPException(404, f"No existe el bot '{bot_id}'")
    filas = (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id == bot_id)
        .order_by(TrabajoBotRecord.id.desc())
        .limit(30)
        .all()
    )
    return {"bot_id": bot_id, "trabajos": [_trabajo_dict(t, current_user) for t in filas]}
