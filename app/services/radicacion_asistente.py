"""El asistente de «Radicar respuestas a glosas»: qué tiene que hacer cada quien (PN-66).

POR QUÉ EXISTE. Yesid, 20-11-2026, con la pantalla de un gestor: «Quiero una
interfaz orientada a tareas», y del letrero del robot («Ningún PC está escuchando
la cola… abra C:\\motor-glosas\\repo\\tools\\AGENTE_BOTS.cmd») dijo que es
«demasiado técnico para el usuario operativo». Pidió que el gestor sepa qué tiene
pendiente y qué hacer primero, qué responde ya está lista, cuál falta radicar y
cuál quedó radicada, qué falló y cómo arreglarlo, y en qué estado real está el
robot: disponible, ejecutando, esperando, desconectado, con tareas pendientes, con
error en la última ejecución, y cuándo corrió por última vez.

QUÉ HACE. Junta en una respuesta lo que ya existe —el libro de radicación
(`RadicacionEpsRecord`), las respondidas sin radicar (`radicacion_eps.
listas_para_radicar`), la cola de robots (`TrabajoBotRecord`), el latido de los
agentes (`bots._estado_agentes`) y los lotes de Excel (`LoteRecord`)— y lo cuenta
en palabras. No radica nada ni cambia nada: las acciones siguen siendo las rutas de
siempre (encolar, verificar, lanzar el robot). No es un segundo sistema de
radicación.

QUIÉN VE QUÉ. El gestor, solo lo de sus facturas (PN-65, `asignacion_de_facturas`).
Coordinación y administración, todo, y además el detalle técnico del PC (equipo,
versión, llave, el .cmd): «lo técnico queda aparte, para los responsables
técnicos».
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import defer

from app.core.tz import a_utc
from app.models.db import (
    RAD_EN_PORTAL_SIN_CONFIRMAR,
    RAD_FALLIDA,
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_RADICADA,
    RAD_RECLAMADA,
    RAD_VERIFICAR_MANUAL,
    GlosaRecord,
    LoteRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
)
from app.services import asignacion_de_facturas as asignacion
from app.services import radicacion_eps

#: El texto que dio Yesid de ejemplo para cuando no hay un PC escuchando, de
#: «usted» como el resto de la página: «envíe» y «sus» en vez de «envíes» y «tus».
SERVICIO_NO_DISPONIBLE = (
    "El servicio de radicación automática no está disponible en este momento. Las "
    "respuestas que envíe a la cola permanecerán pendientes hasta que el servicio se "
    "encuentre disponible. No es necesario volver a cargar sus archivos."
)

#: Cómo se le dice a un gestor que el problema es del equipo, no suyo.
AVISE_A_COORDINACION = "Si sigue así, avísele a coordinación."

NOMBRE_DEL_PORTAL = {
    "COOSALUD": "COOSALUD",
    "SIMED": "Dispensario (SIMED)",
    "MUTUAL_SER": "MUTUAL SER (Zona Ser)",
    "FOMAG": "FOMAG",
    "NUEVA_EPS": "NUEVA EPS",
    "DGH": "Dinámica Gerencial (DGH)",
    "SALUD_TOTAL": "Salud Total",
    "DESCONOCIDO": "Entidad sin portal conocido",
}

ESTADO_EN_CLARO = {
    RAD_PENDIENTE: "En la cola: espera al robot",
    RAD_RECLAMADA: "El robot la está radicando",
    RAD_EN_PORTAL_SIN_CONFIRMAR: "Enviada sin confirmar: hay que mirar el portal",
    RAD_VERIFICAR_MANUAL: "Hay que mirar el portal",
    RAD_HUMANO_REQUERIDO: "La radica una persona",
    RAD_FALLIDA: "No se pudo radicar: se puede volver a enviar",
    RAD_RADICADA: "Radicada en la entidad",
}

#: Señales de un mensaje técnico (del navegador del robot, de la red, de Python).
_TECNICO = re.compile(
    r"traceback|exception|error:|errno|timeout|timed out|playwright|selector|locator|"
    r"http[s]?://|status code|connection|socket|winerror|\.py\b|line \d+|null|undefined",
    re.IGNORECASE,
)


def error_en_claro(texto: Optional[str]) -> str:
    """El error como lo entiende quien no es técnico. Los mensajes que escribe el
    motor ya van en español claro y pasan tal cual; los del navegador o la red se
    cambian por lo que de verdad le importa al gestor: que no se envió nada y que
    puede volver a intentarlo."""
    t = (texto or "").strip()
    if not t:
        return ""
    if _TECNICO.search(t):
        return (
            "El robot no pudo terminar en el portal y no alcanzó a enviar nada. "
            "Puede volver a enviarla."
        )
    return t[:400]


def _iso(fecha) -> Optional[str]:
    return a_utc(fecha).isoformat() if fecha else None


def _fila(f: RadicacionEpsRecord, g: Optional[GlosaRecord], tecnico: bool) -> dict:
    return {
        "id": f.id,
        "glosa_id": f.glosa_id,
        "factura": (g.factura if g else "") or "",
        "eps": f.eps or (g.eps if g else "") or "",
        "portal": f.portal or "",
        "portal_nombre": NOMBRE_DEL_PORTAL.get(f.portal or "", f.portal or ""),
        "estado": f.estado or "",
        "estado_en_claro": ESTADO_EN_CLARO.get(f.estado or "", f.estado or ""),
        "intentos": int(f.intentos or 0),
        "desde": _iso(f.creado_en),
        "radicado_numero": f.radicado_numero or "",
        "radicado_en": _iso(f.radicado_en),
        "error_en_claro": error_en_claro(f.ultimo_error),
        "detalle_tecnico": (f.ultimo_error or "")[:400] if tecnico else None,
        "valor": float(g.valor_objetado or 0) if g else 0.0,
    }


def _libro_del_usuario(db, usuario, limite: int = 1000) -> list[tuple[Any, Any]]:
    q = db.query(RadicacionEpsRecord, GlosaRecord).outerjoin(
        GlosaRecord, GlosaRecord.id == RadicacionEpsRecord.glosa_id
    )
    if not asignacion.ve_todo(usuario):
        q = asignacion.filtrar(q, usuario)
    return q.order_by(RadicacionEpsRecord.id.desc()).limit(limite).all()


def _robot(
    portal: str,
    trabajos: list[TrabajoBotRecord],
    conectado: bool,
    habilitado: bool,
    usuario,
    en_cola_mias: int,
) -> dict:
    """El estado real de un robot, en palabras. Sale de su cola de trabajos y de si
    hay un PC escuchando; no se adivina nada."""
    corriendo = next((t for t in trabajos if t.estado == "RECLAMADO"), None)
    en_turno = [t for t in trabajos if t.estado == "PENDIENTE"]
    cerrados = [t for t in trabajos if t.estado in ("TERMINADO", "ERROR", "CANCELADO")]
    ultimo = cerrados[0] if cerrados else None
    suyo = lambda t: t is not None and asignacion.es_de_quien_lo_pidio(usuario, t.pedido_por)  # noqa: E731

    if not habilitado or not conectado:
        # El texto largo va una vez, arriba, en el estado del servicio.
        estado = "DESCONECTADO"
        mensaje = (
            "Sin conexión: lo que está en la cola espera aquí y no se pierde."
            if en_cola_mias or en_turno
            else "Sin conexión."
        )
    elif corriendo is not None:
        estado = "EJECUTANDO"
        mensaje = (
            "Está radicando sus respuestas ahora."
            if suyo(corriendo)
            else "Está trabajando en una tarea de otra persona. Lo suyo sigue en la cola; "
            "no tiene que hacer nada."
        )
    elif en_turno:
        estado = "ESPERANDO"
        mensaje = (
            f"Tiene {len(en_turno)} tarea(s) en turno: empieza apenas el servicio termine "
            "la que tiene en curso."
        )
    elif ultimo is not None and ultimo.estado == "ERROR":
        estado = "ERROR"
        motivo = error_en_claro(ultimo.error) if suyo(ultimo) else ""
        # La invitación a reintentar va una sola vez, al final.
        motivo = motivo.replace(" Puede volver a enviarla.", "")
        mensaje = (
            "La última vez no terminó bien"
            + (f": {motivo}" if motivo else ".")
            + " Puede volver a intentarlo: lo que ya quedó radicado no se repite."
        )
    else:
        estado = "DISPONIBLE"
        mensaje = "Listo para radicar: cuando usted lo pida, empieza en segundos."

    ultima = None
    if ultimo is not None:
        ultima = {
            "cuando": _iso(ultimo.terminado_en or ultimo.creado_en),
            "resultado": {
                "TERMINADO": "Terminó bien",
                "ERROR": "Terminó con error",
                "CANCELADO": "Se canceló",
            }.get(ultimo.estado, ultimo.estado),
            "suya": suyo(ultimo),
        }
    return {
        "portal": portal,
        "nombre": NOMBRE_DEL_PORTAL.get(portal, portal),
        "bot_id": radicacion_eps.BOT_DEL_PORTAL.get(portal),
        "estado": estado,
        "mensaje": mensaje,
        "en_cola_suyas": en_cola_mias,
        "tareas_en_turno": len(en_turno),
        "corriendo_suya": suyo(corriendo),
        "ultima_ejecucion": ultima,
        # «Radicar ahora» solo tiene sentido si hay algo suyo en la cola y el
        # robot no está ya con lo suyo. Con el PC apagado se puede pedir igual:
        # queda en turno y nada se pierde.
        "puede_radicar": en_cola_mias > 0 and not suyo(corriendo),
    }


def _servicio(agente: dict, robots: list[dict]) -> dict:
    conectados = int(agente.get("conectados") or 0)
    habilitado = bool(agente.get("habilitado"))
    equipos = agente.get("equipos") or []
    hace = equipos[0].get("segundos_desde") if equipos else None
    if not habilitado or not conectados:
        estado, titulo, mensaje = "DESCONECTADO", "Sin conexión", SERVICIO_NO_DISPONIBLE
    elif any(r["estado"] == "EJECUTANDO" for r in robots) or any(
        e.get("ocupado") for e in equipos if e.get("conectado")
    ):
        estado, titulo = "EJECUTANDO", "Trabajando"
        mensaje = "El servicio de radicación automática está trabajando en este momento."
    elif any(r["estado"] == "ESPERANDO" for r in robots):
        estado, titulo = "ESPERANDO", "Con tareas en turno"
        mensaje = "El servicio está conectado y tiene tareas en turno."
    else:
        estado, titulo = "DISPONIBLE", "Disponible"
        mensaje = "El servicio de radicación automática está disponible."
    return {
        "estado": estado,
        "titulo": titulo,
        "mensaje": mensaje,
        "ultima_senal_hace_seg": hace,
    }


def _tecnico(agente: dict) -> dict:
    """Lo que sirve a quien arregla el PC. Nunca la llave: solo si hay una."""
    return {
        "habilitado": bool(agente.get("habilitado")),
        "llave_de_ejemplo": bool(agente.get("llave_de_ejemplo")),
        "version_esperada": agente.get("version_esperada"),
        "equipos": agente.get("equipos") or [],
        "rechazo_reciente": agente.get("rechazo_reciente"),
        "como_encenderlo": (
            r"En el PC del HUS: C:\motor-glosas\repo\tools\AGENTE_BOTS.cmd "
            "(doble clic, sesión normal, sin administrador), y dejar la ventana abierta."
        ),
        "sin_llave": (
            "Si el motor no deja entrar a ningún agente, falta AGENTE_LOTES_TOKEN en el "
            ".env del motor."
        ),
    }


def armar(db, usuario, agente: dict) -> dict:
    """Todo lo que necesita la pantalla del asistente, de una vez (sin N+1)."""
    ve_todo = asignacion.ve_todo(usuario)
    tecnico = ve_todo and not asignacion.es_gestor(usuario)

    libro = _libro_del_usuario(db, usuario)
    filas = [_fila(f, g, tecnico) for f, g in libro]
    por_estado: dict[str, list[dict]] = {}
    for x in filas:
        por_estado.setdefault(x["estado"], []).append(x)

    # Las que fallaron siguen saliendo en las respondidas sin radicar (para
    # volver a mandarlas desde cualquier pantalla), pero aquí tienen su propia
    # tarea: no se cuentan dos veces.
    fallidas = {x["glosa_id"] for x in filas if x["estado"] == RAD_FALLIDA}
    listas = radicacion_eps.listas_para_radicar(db, limite=5000, usuario=usuario)
    enviar = [g for g in listas["glosas"] if g["glosa_id"] not in fallidas]
    enviar_por_portal: dict[str, int] = {}
    for g in enviar:
        enviar_por_portal[g["portal"]] = enviar_por_portal.get(g["portal"], 0) + 1

    bots = list(radicacion_eps.BOT_DEL_PORTAL.values())
    trabajos = (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id.in_(bots))
        .order_by(TrabajoBotRecord.id.desc())
        .limit(300)
        .all()
    )
    por_bot: dict[str, list[TrabajoBotRecord]] = {}
    for t in trabajos:
        por_bot.setdefault(t.bot_id, []).append(t)

    conectado = int(agente.get("conectados") or 0) > 0
    habilitado = bool(agente.get("habilitado"))
    en_cola = [x for x in filas if x["estado"] in (RAD_PENDIENTE, RAD_RECLAMADA)]
    robots = [
        _robot(
            portal,
            por_bot.get(bot, []),
            conectado,
            habilitado,
            usuario,
            sum(1 for x in en_cola if x["portal"] == portal and x["estado"] == RAD_PENDIENTE),
        )
        for portal, bot in radicacion_eps.BOT_DEL_PORTAL.items()
    ]

    lotes_q = db.query(LoteRecord).options(defer(LoteRecord.excel_archivo))
    if not ve_todo:
        correo = (getattr(usuario, "email", "") or "").strip().lower()
        lotes_q = lotes_q.filter(func.lower(func.trim(LoteRecord.creado_por)) == correo)
    lotes = [
        {
            "id": lo.id,
            "pagador": lo.pagador,
            "archivo": lo.nombre_archivo,
            "estado": lo.estado,
            "facturas": lo.total_facturas,
            "glosas": lo.total_glosas,
            "piloto": lo.solo_factura,
            "subido_por": lo.creado_por,
            "subido_en": _iso(lo.creado_en),
        }
        for lo in lotes_q.order_by(LoteRecord.id.desc()).limit(10).all()
    ]

    q_suyas = asignacion.filtrar(db.query(GlosaRecord), usuario)
    facturas = q_suyas.with_entities(func.count(func.distinct(GlosaRecord.factura))).scalar()

    revisar = por_estado.get(RAD_EN_PORTAL_SIN_CONFIRMAR, []) + por_estado.get(
        RAD_VERIFICAR_MANUAL, []
    )
    con_error = por_estado.get(RAD_FALLIDA, [])
    a_mano = por_estado.get(RAD_HUMANO_REQUERIDO, [])
    radicadas = por_estado.get(RAD_RADICADA, [])

    return {
        "quien": {
            "rol": getattr(usuario, "rol", ""),
            "solo_lo_suyo": not ve_todo,
            "ve_lo_tecnico": tecnico,
        },
        "resumen": {
            "facturas_asignadas": int(facturas or 0),
            "listas_para_enviar": len(enviar),
            "en_cola": len(en_cola),
            "por_revisar": len(revisar),
            "con_error": len(con_error),
            "a_mano": len(a_mano),
            "radicadas": len(radicadas),
        },
        "servicio": _servicio(agente, robots),
        "robots": robots,
        "tareas": {
            # En el orden en que hay que hacerlas: lo que puede radicarse dos
            # veces primero, después lo que falló, lo que es a mano, lo que falta
            # mandar y lo que espera al robot.
            "revisar_en_portal": revisar[:200],
            "corregir": con_error[:200],
            "radicar_a_mano": a_mano[:200],
            "enviar": enviar[:300],
            "enviar_por_portal": enviar_por_portal,
            "en_cola": en_cola[:200],
        },
        "historial": {"radicadas": radicadas[:100], "lotes": lotes},
        "tecnico": _tecnico(agente) if tecnico else None,
        "generado_en": datetime.now(timezone.utc).isoformat(),
    }
