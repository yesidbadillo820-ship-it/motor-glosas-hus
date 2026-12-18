"""Responder una entidad completa: el lote del agente (18-12-2026, Fase 6 del agente, G-81).

Yesid, 18-12-2026: «que entre el gestor pueda seleccionar digamos sanitas, el motor
previamente ya tiene la ruta con todos los soportes y el excel con todas las glosas que yo
coloco, entonces el gestor sube el excel que envia sanitas el motor empieza su proceso,
ANALIZA - REVISA SOPORTES - ARGUMENTA CON BASES JURIDICAS, ADMINISTRATIVAS Y ASISTENCIALES
UNA BUENA RESPUESTA - ARMA EL EXCEL PARA ENVIAR A SANITAS - CREA EL CORREO Y LO ENVIA - SACA
EL ZIP CON LA EVIDENCIA Y TODO COMO SE ESTA HACIENDO, asi de esta manera el gestor no
tendria que estar haciendolo uno a uno las facturas».

Tres pasos, cada uno con lo que el motor ya tenía:

1. `armar`: las glosas abiertas de la entidad que son del gestor, las mismas de «Radicar
   respuestas» (`radicacion_entidades.lote`). Si la entidad contesta con su Excel
   (SANITAS, 900006037.xlsx), solo las facturas de ese Excel, y el Excel queda en el lote
   para el envío. Dice cuántas pasan por la IA y cuánto cuesta, antes de gastar nada
   (mandamiento 4).
2. `preparar` (por detrás): cada glosa sin escrito pasa por el agente
   (`orquestador.preparar_glosa`: soportes, procedencia, argumentos, redacción y
   verificador), una detrás de otra. Lo hecho queda anotado después de cada una: si el
   motor se reinicia, el lote sigue donde iba (mandamiento 6). Las que ya tienen escrito no
   gastan IA otra vez. `detener` lo para entre una glosa y la siguiente.
3. `enviar`: con el GI que escribe el gestor y UN clic. Antes de tocar nada revisa todo:
   que cada escrito sea el que el gestor vio en el tablero (su huella), que sea del gestor y
   que el verificador no lo frene. Si algo falla, no sale nada. Después libera los
   borradores del agente con la aprobación de la Fase 4 (`aprobacion.aprobar` y `liberar`:
   la aprobación es este clic) y envía por el camino de siempre
   (`envio_de_la_respuesta.enviar_el_paquete`: el Excel de la entidad lleno, un PDF por
   factura, la carpeta del GI y la radicación). Devuelve el ZIP del GI. Las NO LISTO solo
   van si el gestor lo decide («Enviar igual», G-79).

Nada sale a la entidad sin el clic de una persona (sección 25 del prompt maestro): el lote
prepara y arma solo; enviar es la decisión del gestor. No acepta nada (MG-25).
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import (
    AgenteLotePorEntidadRecord,
    AgenteTrabajoRecord,
    AuditLogRecord,
    GlosaRecord,
)

ARMADO = "ARMADO"
PREPARANDO = "PREPARANDO"
PREPARADO = "PREPARADO"
ENVIADO = "ENVIADO"
CANCELADO = "CANCELADO"

#: Lo más que trae un lote. Son las primeras de «Radicar respuestas», la que vence
#: primero arriba.
TOPE_DEL_LOTE = 300
#: Si un lote dice PREPARANDO y no avanza en este tiempo, el trabajo que lo preparaba se
#: cayó (el motor se reinició): se puede volver a lanzar y sigue donde iba.
MINUTOS_SIN_AVANZAR = 20
#: Los días con que se calcula lo que cuesta la IA por glosa.
DIAS_DEL_COSTO = 30
#: Lo que se vuelve a intentar con «Preparar» otra vez: otro trabajo tenía la glosa, o el
#: agente se cortó. Lo demás ya quedó y no gasta IA de nuevo.
SE_REINTENTA = frozenset({"en_curso", "error"})


class NoSePuede(ValueError):
    """Lo que el lote no puede hacer ahora, en una frase para Cartera."""

    def __init__(self, mensaje: str, codigo: str = "NO_SE_PUEDE", detalle: Any = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo
        self.detalle = detalle


def _con_zona(valor) -> Optional[str]:
    """La hora con su zona (18-12-2026): la base del PC la devuelve sin ella y la pantalla
    la mostraba como hora de Colombia, cinco horas corrida."""
    from app.core.tz import a_utc

    return a_utc(valor).isoformat() if valor is not None else None


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _email(usuario: Any) -> str:
    return str(getattr(usuario, "email", "") or "")[:200]


def _ids(lote: AgenteLotePorEntidadRecord) -> list[int]:
    try:
        datos = json.loads(lote.glosa_ids_json or "[]")
    except (TypeError, ValueError):
        return []
    return [int(i) for i in datos if isinstance(i, int) or str(i).isdigit()]


def _avance(lote: AgenteLotePorEntidadRecord) -> dict[str, dict]:
    try:
        datos = json.loads(lote.avance_json or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _auditar(db, usuario: Any, accion: str, lote: AgenteLotePorEntidadRecord, detalle: str) -> None:
    db.add(
        AuditLogRecord(
            usuario_email=_email(usuario),
            usuario_rol=str(getattr(usuario, "rol", "") or "")[:50],
            accion=accion,
            tabla="agente_lotes_por_entidad",
            registro_id=lote.id,
            campo="estado",
            valor_nuevo=lote.estado,
            detalle=f"lote #{lote.id} · {lote.entidad} · {detalle}"[:2000],
        )
    )


def _el_lote(db, usuario: Any, lote_id: int) -> AgenteLotePorEntidadRecord:
    """El lote, si existe y lo puede ver: el de su gestor, o coordinación."""
    from app.services.asignacion_de_facturas import ve_todo

    lote = db.get(AgenteLotePorEntidadRecord, int(lote_id))
    if lote is None:
        raise NoSePuede("Ese lote no existe.", "NO_EXISTE")
    if not ve_todo(usuario) and (lote.creado_por or "").lower() != _email(usuario).lower():
        raise NoSePuede("Ese lote es de otra persona: lo maneja quien lo armó.", "AJENO")
    return lote


# ─── Armar ─────────────────────────────────────────────────────────────────────────


def _correo(glosa: Any) -> dict:
    from app.services.bandeja_glosas import correo_de_la_glosa

    return correo_de_la_glosa(glosa, con_el_motor=False) or {}


def _las_del_excel(db, usuario: Any, entidad: str, excel: bytes) -> tuple[list[int], list[str]]:
    """Las glosas de las facturas del Excel de la entidad, con la misma búsqueda del correo
    de SANITAS (`glosa_del_libro`: la del libro de la factura, la que tiene sus renglones y
    todavía no se radica). Hoy solo SANITAS contesta con su Excel (PN-91). Devuelve (los
    ids de las del gestor, lo que no se encontró o es de otro gestor)."""
    from app.services import asignacion_de_facturas as asignacion
    from app.services import sanitas_desde_la_bandeja as sn
    from app.services.salud_total_desde_la_bandeja import glosa_del_libro

    if not sn.es_de_sanitas(entidad):
        raise NoSePuede(
            f"{entidad} no recibe la respuesta en un Excel: arme el lote sin subirlo.",
            "EXCEL_DE_MAS",
        )
    try:
        numeros = sn.facturas_del_excel(excel)
    except sn.ExcelMalo as e:
        raise NoSePuede(f"{e} No se armó el lote.", "EXCEL_MALO") from e
    if not numeros:
        raise NoSePuede("Ese Excel no trae ninguna factura. No se armó el lote.", "EXCEL_VACIO")
    halladas: dict[str, int] = {}
    for numero in numeros:
        g = glosa_del_libro(db, numero, sn.es_de_sanitas)
        if g is not None:
            halladas[numero] = g.id
    suyas = asignacion.ids_suyos(db, usuario, list(halladas.values()))
    ids = [gid for n, gid in halladas.items() if gid in suyas]
    faltan = [f"HUS{n}" for n in numeros if halladas.get(n) not in suyas]
    return ids, faltan


#: El nombre con que se arma el lote de SANITAS cuando ninguna de sus glosas sale como
#: abierta: las del libro quedan RESPONDIDA al importarse y responden por sus conceptos.
SANITAS = "SANITAS"


def entidades(db, usuario: Any) -> list[dict[str, Any]]:
    """Las entidades que el gestor puede escoger: las de «Radicar respuestas» (sus glosas
    abiertas, con lo mismo que cuenta esa pantalla) y SANITAS siempre, porque su lote sale
    de su Excel y no de lo abierto. `pide_excel` dice cuál pide el Excel de la entidad."""
    from app.services import radicacion_entidades
    from app.services import sanitas_desde_la_bandeja as sn

    filas = [
        {
            "entidad": g["entidad"],
            "abiertas": int(g.get("abiertas") or 0),
            "listas": int(g.get("listas") or 0),
            "pide_excel": sn.es_de_sanitas(g["entidad"]),
        }
        for g in radicacion_entidades.resumen(db, usuario, "todas", "")
    ]
    if not any(f["pide_excel"] for f in filas):
        filas.append({"entidad": SANITAS, "abiertas": 0, "listas": 0, "pide_excel": True})
    return filas


def armar(
    db,
    usuario: Any,
    entidad: str,
    *,
    excel: Optional[bytes] = None,
    nombre_excel: str = "",
) -> dict[str, Any]:
    """Arma el lote de la entidad: con el Excel que mandó la entidad (SANITAS), las
    glosas de sus facturas; sin Excel, las glosas abiertas de la entidad que son del gestor
    (las de «Radicar respuestas»). No gasta IA ni cambia ninguna glosa."""
    from app.services import radicacion_entidades

    entidad = (entidad or "").strip()
    if len(entidad) < 2:
        raise NoSePuede("Escoja la entidad.", "SIN_ENTIDAD")
    faltan: list[str] = []
    if excel:
        ids, faltan = _las_del_excel(db, usuario, entidad, excel)
    else:
        datos = radicacion_entidades.lote(db, usuario, entidad, "todas", "")
        ids = [int(f["id"]) for f in datos.get("glosas") or []]
    ids = ids[:TOPE_DEL_LOTE]
    if not ids:
        donde = " de las facturas de ese Excel" if excel else " abiertas"
        raise NoSePuede(
            f"No hay glosas{donde} de {entidad} en su Bandeja: impórtelas primero."
            + (f" No están: {', '.join(faltan[:10])}." if faltan else ""),
            "SIN_GLOSAS",
        )
    pide_excel = str(_correo(db.get(GlosaRecord, ids[0])).get("excel") or "")
    if pide_excel and not excel:
        raise NoSePuede(
            f"{entidad} recibe la respuesta con su Excel lleno: suba el que mandó ({pide_excel}) "
            "y vuelva a armar el lote.",
            "SIN_EXCEL",
        )
    lote = AgenteLotePorEntidadRecord(
        entidad=entidad[:200],
        creado_por=_email(usuario),
        estado=ARMADO,
        glosa_ids_json=json.dumps(ids),
        avance_json=json.dumps({"_faltan_en_la_bandeja": faltan}),
        excel_nombre=(pide_excel or nombre_excel or "")[:200] if excel else None,
        excel=excel or None,
        actualizado_en=_ahora(),
    )
    db.add(lote)
    db.flush()
    _auditar(db, usuario, "AGENTE_LOTE_ARMADO", lote, f"{len(ids)} glosa(s)")
    db.commit()
    logger.info(f"[AGENTE-LOTE] lote {lote.id}: {entidad}, {len(ids)} glosa(s)")
    return tablero(db, usuario, lote.id)


# ─── El tablero ────────────────────────────────────────────────────────────────────


def _costo(db, por_preparar: int) -> dict[str, Any]:
    """Lo que cuesta pasar `por_preparar` glosas por la IA, con lo que costó cada glosa
    analizada en los últimos días (tabla `ai_calls`, la de lo que se le paga a Claude), y
    cómo va el mes contra el tope (`gasto_de_claude`). Cuando el mes llega al tope, el
    análisis sigue con la IA gratis."""
    from sqlalchemy import func

    from app.models.db import AICallRecord
    from app.services import gasto_de_claude

    desde = _ahora() - timedelta(days=DIAS_DEL_COSTO)
    try:
        glosas, usd = (
            db.query(
                func.count(func.distinct(AICallRecord.glosa_id)), func.sum(AICallRecord.cost_usd)
            )
            .filter(
                AICallRecord.proveedor == "anthropic",
                AICallRecord.glosa_id.isnot(None),
                AICallRecord.creado_en >= desde,
            )
            .one()
        )
        mes = gasto_de_claude.estado_del_mes(db)
    except Exception:  # noqa: BLE001 — sin el costo, el lote se arma igual y lo dice
        logger.exception("[AGENTE-LOTE] el costo de la IA")
        db.rollback()
        return {"glosas_con_ia": por_preparar, "promedio_usd": None, "estimado_usd": None}
    glosas = int(glosas or 0)
    promedio = (float(usd or 0) / glosas) if glosas else None
    return {
        "glosas_con_ia": por_preparar,
        "promedio_usd": round(promedio, 4) if promedio is not None else None,
        "estimado_usd": round(promedio * por_preparar, 2) if promedio is not None else None,
        "glosas_medidas": glosas,
        "dias": DIAS_DEL_COSTO,
        "gastado_mes_usd": mes.get("gastado_usd"),
        "tope_mes_usd": mes.get("tope_usd"),
        "como_se_mide": (
            f"Lo que costó en Claude cada glosa analizada en los últimos {DIAS_DEL_COSTO} "
            "días (registro de llamadas a la IA), por las glosas que van a pasar por la IA. "
            "Cuando el mes llega al tope, el análisis sigue con la IA gratis."
        ),
    }


def _ultimo_trabajo(db, glosa_id: int) -> Optional[AgenteTrabajoRecord]:
    return (
        db.query(AgenteTrabajoRecord)
        .filter(AgenteTrabajoRecord.glosa_id == glosa_id)
        .order_by(AgenteTrabajoRecord.id.desc())
        .first()
    )


def _ultimos_trabajos(db, ids: list[int]) -> dict[int, int]:
    """El número del último trabajo del agente de cada glosa, en UNA consulta (el tablero
    trae hasta 300 glosas: una consulta por glosa sería el N+1 que prohíbe el pilar 3)."""
    from sqlalchemy import func

    if not ids:
        return {}
    filas = (
        db.query(AgenteTrabajoRecord.glosa_id, func.max(AgenteTrabajoRecord.id))
        .filter(AgenteTrabajoRecord.glosa_id.in_(ids))
        .group_by(AgenteTrabajoRecord.glosa_id)
        .all()
    )
    return {int(gid): int(tid) for gid, tid in filas if gid is not None and tid is not None}


def _tiene_respuesta(db, g: GlosaRecord) -> bool:
    """¿La glosa ya tiene lo que se radica? Su escrito, o la respuesta de sus conceptos
    (PN-82, como en el PDF radicable: SANITAS contesta renglón por renglón y el escrito de
    la glosa del libro sigue siendo el letrero de la importación)."""
    from app.services import respuesta_del_concepto as rdc
    from app.services.detector_requiere_soportes import sin_dictamen_real

    if not sin_dictamen_real(getattr(g, "dictamen", None)):
        return True
    try:
        return bool(rdc.lo_contestan_sus_conceptos(db, g))
    except Exception:  # noqa: BLE001 — sin poder mirarlo, se trata como sin respuesta
        logger.exception(f"[AGENTE-LOTE] glosa {g.id}: los conceptos")
        db.rollback()
        return False


def _fila(
    db, g: GlosaRecord, avance: Optional[dict], trabajo_id: Optional[int] = None
) -> dict[str, Any]:
    """Una glosa del tablero: dónde está y por qué. Sin el nombre del paciente."""
    from app.services import envio_de_la_respuesta as er
    from app.services import veredicto_guardado
    from app.services.agente import huella, orquestador
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    tiene_escrito = _tiene_respuesta(db, g)
    veredicto = str(veredicto_guardado.leer(g).get("estado") or veredicto_guardado.SIN_CALIFICAR)
    motivo = ""
    if esta_radicada_ante_la_entidad(g):
        estado = "RADICADA"
        motivo = f"Ya está radicada ante la entidad (N° {g.numero_radicado or 'sin número'})."
    elif not tiene_escrito:
        estado = "SIN_ESCRITO"
        motivo = str((avance or {}).get("mensaje") or "")
    elif veredicto == veredicto_guardado.NO_LISTO:
        estado = "NO_LISTO"
        try:
            motivo = er.lo_que_frena_el_escrito(db, g) or ""
        except Exception:  # noqa: BLE001 — el motivo es una ayuda, no tumba el tablero
            logger.exception(f"[AGENTE-LOTE] glosa {g.id}: el motivo del NO LISTO")
            db.rollback()
            motivo = "El motor lo calificó NO LISTO."
    elif veredicto == veredicto_guardado.LISTO:
        estado = "LISTO"
    elif veredicto == veredicto_guardado.ESCRITO_CAMBIO:
        estado = "SIN_CALIFICAR"
        motivo = (
            "El escrito cambió después de que el motor lo calificó: revíselo antes de enviarlo."
        )
    else:
        estado = "SIN_CALIFICAR"
        motivo = "El escrito no tiene calificación del motor: revíselo antes de enviarlo."
    return {
        "glosa_id": g.id,
        "factura": g.factura,
        "codigo_glosa": g.codigo_glosa,
        "valor_objetado": float(g.valor_objetado or 0),
        "vence": _con_zona(g.fecha_vencimiento),
        "estado": estado,
        "motivo": motivo[:500],
        "borrador_sin_liberar": (g.workflow_state or "") == ESTADO_CUARENTENA,
        "por_preparar": not tiene_escrito and orquestador._por_que_no(g) is None,
        "huella": huella.del_contenido(g) if tiene_escrito else None,
        "preparacion": (avance or {}).get("estado"),
        "trabajo_id": trabajo_id,
    }


def tablero(db, usuario: Any, lote_id: int) -> dict[str, Any]:
    """El lote como lo ve el gestor: cada glosa con su estado, las cuentas, lo que cuesta
    la IA, a quién va el correo y qué falta antes de enviar."""
    lote = _el_lote(db, usuario, lote_id)
    ids = _ids(lote)
    avance = _avance(lote)
    glosas = {g.id: g for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids)).all()}
    trabajos = _ultimos_trabajos(db, ids)
    filas = [_fila(db, glosas[i], avance.get(str(i)), trabajos.get(i)) for i in ids if i in glosas]
    cuentas = Counter(f["estado"] for f in filas)
    por_preparar = sum(1 for f in filas if f["por_preparar"])
    listas = [f for f in filas if f["estado"] == "LISTO"]
    correo: dict[str, Any] = {}
    if filas:
        cr = _correo(glosas[filas[0]["glosa_id"]])
        if cr:
            correo = {
                "entidad": cr.get("entidad"),
                "para": list(cr.get("para") or []),
                "excel": cr.get("excel") or None,
                "por_confirmar": bool(cr.get("por_confirmar")),
            }
    hechas = sum(1 for k in avance if not k.startswith("_"))
    return {
        "lote_id": lote.id,
        "entidad": lote.entidad,
        "estado": lote.estado,
        "creado_por": lote.creado_por,
        "creado_en": _con_zona(lote.creado_en),
        "actualizado_en": _con_zona(lote.actualizado_en),
        "excel": lote.excel_nombre,
        "gi": lote.gi,
        "enviado_en": _con_zona(lote.enviado_en),
        "resultado": lote.resultado,
        "glosas": filas,
        "total": len(filas),
        "cuentas": dict(cuentas),
        "listas": len(listas),
        "valor_listas": round(sum(f["valor_objetado"] for f in listas), 2),
        "por_preparar": por_preparar,
        "preparadas": hechas,
        "costo": _costo(db, por_preparar),
        "correo": correo,
        "por_correo": bool(correo),
        "faltan_en_la_bandeja": list(avance.get("_faltan_en_la_bandeja") or []),
    }


def mis_lotes(db, usuario: Any, limite: int = 20) -> list[dict[str, Any]]:
    """Los últimos lotes del gestor (coordinación: los de todos)."""
    from app.services.asignacion_de_facturas import ve_todo

    q = db.query(AgenteLotePorEntidadRecord)
    if not ve_todo(usuario):
        q = q.filter(AgenteLotePorEntidadRecord.creado_por == _email(usuario))
    filas = (
        q.order_by(AgenteLotePorEntidadRecord.id.desc()).limit(max(1, min(int(limite), 100))).all()
    )
    return [
        {
            "lote_id": x.id,
            "entidad": x.entidad,
            "estado": x.estado,
            "glosas": len(_ids(x)),
            "creado_por": x.creado_por,
            "creado_en": _con_zona(x.creado_en),
            "gi": x.gi,
        }
        for x in filas
    ]


# ─── Preparar ──────────────────────────────────────────────────────────────────────


def _tomar(db, lote_id: int) -> bool:
    """Marca el lote PREPARANDO con un solo UPDATE condicionado: si dos clics llegan a la
    vez, solo uno lo prepara. Un PREPARANDO que no avanzó en MINUTOS_SIN_AVANZAR es de un
    trabajo que se cayó, y se puede volver a tomar."""
    from sqlalchemy import and_, or_

    viejo = _ahora() - timedelta(minutes=MINUTOS_SIN_AVANZAR)
    tomadas = (
        db.query(AgenteLotePorEntidadRecord)
        .filter(
            AgenteLotePorEntidadRecord.id == lote_id,
            or_(
                AgenteLotePorEntidadRecord.estado.in_((ARMADO, PREPARADO)),
                and_(
                    AgenteLotePorEntidadRecord.estado == PREPARANDO,
                    or_(
                        AgenteLotePorEntidadRecord.actualizado_en.is_(None),
                        AgenteLotePorEntidadRecord.actualizado_en < viejo,
                    ),
                ),
            ),
        )
        .update({"estado": PREPARANDO, "actualizado_en": _ahora()}, synchronize_session=False)
    )
    db.commit()
    return tomadas == 1


def _anotar(db, lote_id: int, glosa_id: int, datos: dict) -> str:
    """Anota lo que pasó con una glosa y devuelve el estado del lote en la base (por si
    alguien lo detuvo o lo canceló mientras tanto)."""
    lote = db.get(AgenteLotePorEntidadRecord, lote_id)
    db.refresh(lote)
    avance = _avance(lote)
    avance[str(glosa_id)] = {**datos, "en": _ahora().isoformat()}
    lote.avance_json = json.dumps(avance, ensure_ascii=False)
    lote.actualizado_en = _ahora()
    db.commit()
    return lote.estado


async def preparar(db, usuario: Any, lote_id: int) -> dict[str, Any]:
    """Pasa por el agente, una detrás de otra, las glosas del lote que no tienen escrito.
    Sigue donde iba: las ya anotadas no se repiten. Corre por detrás."""
    from app.services.agente import orquestador

    lote = _el_lote(db, usuario, lote_id)
    if lote.estado in (ENVIADO, CANCELADO):
        raise NoSePuede(f"El lote está {lote.estado}: ya no se prepara.", "CERRADO")
    if not _tomar(db, lote.id):
        raise NoSePuede("El lote ya se está preparando: espere a que termine.", "EN_CURSO")
    lote = db.get(AgenteLotePorEntidadRecord, lote_id)
    db.refresh(lote)
    _auditar(db, usuario, "AGENTE_LOTE_PREPARANDO", lote, "el agente empieza")
    db.commit()
    hechas = _avance(lote)
    for gid in _ids(lote):
        if (hechas.get(str(gid)) or {}).get("estado", "") not in ("", *SE_REINTENTA):
            continue
        g = db.get(GlosaRecord, gid)
        if g is None:
            estado = _anotar(db, lote_id, gid, {"estado": "no_existe"})
        elif _tiene_respuesta(db, g):
            estado = _anotar(db, lote_id, gid, {"estado": "ya_tiene_respuesta", "sin_ia": True})
        else:
            freno = orquestador._por_que_no(g)
            if freno is not None:
                estado = _anotar(db, lote_id, gid, {"estado": freno[0], "sin_ia": True})
            else:
                try:
                    r = await orquestador.preparar_glosa(db, gid, usuario)
                except Exception as exc:  # noqa: BLE001 — una glosa no tumba el lote
                    logger.exception(f"[AGENTE-LOTE] lote {lote_id}, glosa {gid}")
                    db.rollback()
                    r = {
                        "estado": "error",
                        "mensaje": f"El agente se cortó ({type(exc).__name__}).",
                    }
                estado = _anotar(
                    db,
                    lote_id,
                    gid,
                    {
                        "estado": str(r.get("estado") or ""),
                        "trabajo_id": (r.get("resultado") or {}).get("trabajo_id"),
                        "mensaje": str(r.get("mensaje") or "")[:300],
                    },
                )
        if estado != PREPARANDO:
            logger.info(f"[AGENTE-LOTE] lote {lote_id}: detenido ({estado})")
            return tablero(db, usuario, lote_id)
    lote = db.get(AgenteLotePorEntidadRecord, lote_id)
    db.refresh(lote)
    if lote.estado == PREPARANDO:
        lote.estado = PREPARADO
        lote.actualizado_en = _ahora()
        _auditar(db, usuario, "AGENTE_LOTE_PREPARADO", lote, "el agente terminó")
        db.commit()
    return tablero(db, usuario, lote_id)


def detener(db, usuario: Any, lote_id: int) -> dict[str, Any]:
    """Para la preparación entre una glosa y la siguiente. Lo hecho queda; con
    «Preparar» sigue donde iba."""
    lote = _el_lote(db, usuario, lote_id)
    if lote.estado == PREPARANDO:
        lote.estado = PREPARADO
        lote.actualizado_en = _ahora()
        _auditar(db, usuario, "AGENTE_LOTE_DETENIDO", lote, "lo detuvo una persona")
        db.commit()
    return tablero(db, usuario, lote_id)


def cancelar(db, usuario: Any, lote_id: int) -> dict[str, Any]:
    """Deja el lote sin efecto y borra el Excel guardado. No toca ninguna glosa."""
    lote = _el_lote(db, usuario, lote_id)
    if lote.estado == ENVIADO:
        raise NoSePuede("El lote ya se envió: no se cancela.", "CERRADO")
    lote.estado = CANCELADO
    lote.excel = None
    lote.actualizado_en = _ahora()
    _auditar(db, usuario, "AGENTE_LOTE_CANCELADO", lote, "lo canceló una persona")
    db.commit()
    return tablero(db, usuario, lote_id)


# ─── Enviar ────────────────────────────────────────────────────────────────────────


def _las_que_van(tab: dict, incluir_no_listo: bool) -> list[dict]:
    van = ("LISTO", "NO_LISTO", "SIN_CALIFICAR") if incluir_no_listo else ("LISTO",)
    return [f for f in tab["glosas"] if f["estado"] in van]


def _revisar_antes(
    db, usuario: Any, tab: dict, filas: list[dict], vistas: dict, incluir_no_listo: bool
) -> None:
    """Todo lo que frena el envío, revisado ANTES de cambiar nada: si una glosa no pasa,
    no sale ninguna (como el paquete de PN-87).

    El clic envía exactamente lo que el gestor vio: `vistas` trae la huella de cada escrito
    que la pantalla le mostró para enviar. Si uno cambió, si uno ya no está para enviar
    (quedó NO LISTO, se radicó por otro lado) o si hay uno listo que no vio, no sale nada y
    se dice cuál: nunca se deja una por fuera ni se mete una de más en silencio."""
    from app.services import asignacion_de_facturas as asignacion
    from app.services.envio_de_la_respuesta import las_facturas

    por_id = {str(f["glosa_id"]): f for f in tab["glosas"]}
    cambiadas = [
        por_id[k]["factura"] for k, h in vistas.items() if k in por_id and h != por_id[k]["huella"]
    ]
    if cambiadas:
        raise NoSePuede(
            f"El escrito de {las_facturas(cambiadas)} cambió desde que abrió el tablero: "
            "vuelva a cargarlo y revíselo. No salió nada.",
            "CAMBIO_EL_ESCRITO",
        )
    van = {str(f["glosa_id"]) for f in filas}
    se_fueron = [
        (por_id.get(k) or {}).get("factura") or f"glosa {k}" for k in vistas if k not in van
    ]
    nuevas = [f["factura"] for f in filas if str(f["glosa_id"]) not in vistas]
    if se_fueron or nuevas:
        partes = []
        if se_fueron:
            partes.append(
                f"{las_facturas(se_fueron)} ya no está para enviar (quedó NO LISTO o ya se radicó)"
            )
        if nuevas:
            partes.append(f"{las_facturas(nuevas)} está para enviar y no estaba en lo que vio")
        raise NoSePuede(
            "El tablero cambió desde que lo abrió: "
            + "; ".join(partes)
            + ". Vuelva a cargarlo y revíselo. No salió nada.",
            "CAMBIO_EL_TABLERO",
        )
    ids = [f["glosa_id"] for f in filas]
    suyas = asignacion.ids_suyos(db, usuario, ids)
    ajenas = [f["factura"] for f in filas if f["glosa_id"] not in suyas]
    if ajenas:
        raise NoSePuede(
            f"{las_facturas(ajenas)} no es suya: la envía su gestor. No salió nada.", "NO_ES_SUYA"
        )
    frenadas: list[str] = []
    for f in filas:
        if not f["borrador_sin_liberar"]:
            continue
        g = db.get(GlosaRecord, f["glosa_id"])
        trabajo = _ultimo_trabajo(db, g.id)
        if trabajo is None:
            continue  # un borrador del piloto viejo: se libera con el clic de siempre
        from app.services.agente import aprobacion, verificador

        posible = aprobacion.acciones_posibles(db, trabajo, g)["liberar_borrador"]
        if not posible["puede"]:
            frenadas.append(f"{f['factura']}: {posible['motivo']}")
            continue
        bloqueos = list(verificador.revisar_ahora(db, g, usuario).get("bloqueos") or [])
        if bloqueos and not incluir_no_listo:
            frenadas.append(f"{f['factura']}: {bloqueos[0]}")
    if frenadas:
        raise NoSePuede(
            "El verificador frena "
            + ("esta factura" if len(frenadas) == 1 else "estas facturas")
            + ": "
            + " · ".join(frenadas)[:900]
            + ". Corríjalas, o envíe con «Incluir las NO LISTO» si usted así lo decide. No salió nada.",
            "BLOQUEOS",
            detalle=frenadas,
        )


def _liberar(db, usuario: Any, f: dict, huella_vista: str, igual: bool) -> None:
    """Libera un borrador del agente con la aprobación de la Fase 4 (este clic es la
    aprobación de la persona). Un borrador del piloto viejo, sin trabajo del agente, se
    libera con el clic de siempre (`auto_pilot_worker.liberar`)."""
    from app.services import auto_pilot_worker
    from app.services.agente import aprobacion

    trabajo = _ultimo_trabajo(db, f["glosa_id"])
    if trabajo is not None:
        r = aprobacion.aprobar(
            db,
            usuario,
            trabajo.id,
            accion="liberar_borrador",
            huella_vista=huella_vista,
            igual=igual,
        )
        aprobacion.liberar(db, usuario, trabajo.id, r["token"])
        return
    r = auto_pilot_worker.liberar(db, f["glosa_id"], _email(usuario) or "humano")
    if r.get("estado") != "liberada":
        raise NoSePuede(
            f"La {f['factura']} no se pudo liberar ({r.get('estado')}). Lo demás quedó como "
            "estaba: no salió nada.",
            "NO_SE_LIBERO",
        )


def enviar(
    db,
    usuario: Any,
    lote_id: int,
    *,
    gi: str,
    vistas: dict,
    incluir_no_listo: bool = False,
    prueba: bool = False,
    buzon: Any = None,
    contexto_ssl: Any = None,
):
    """UN clic del gestor: libera, envía el correo con el Excel lleno y los PDF, deja
    radicado y devuelve el resultado del envío (el ZIP del GI sale de ahí). En la prueba
    al buzón no libera ni radica nada."""
    from app.services import envio_de_la_respuesta as er
    from app.services.carpeta_del_gi import DatoMalo, consecutivo_valido

    lote = _el_lote(db, usuario, lote_id)
    if lote.estado == PREPARANDO:
        raise NoSePuede(
            "El agente todavía está preparando el lote: espere a que termine o deténgalo.",
            "EN_CURSO",
        )
    if lote.estado in (ENVIADO, CANCELADO) and not prueba:
        raise NoSePuede(f"El lote está {lote.estado}: no se envía otra vez.", "CERRADO")
    try:
        gi_limpio = consecutivo_valido(gi)
    except DatoMalo as e:
        raise NoSePuede(str(e), "GI_MALO") from None
    tab = tablero(db, usuario, lote_id)
    if not tab["por_correo"]:
        raise NoSePuede(
            f"{lote.entidad} no se contesta por correo: radíquela por su canal en «Radicar "
            "respuestas». El lote le dejó los escritos listos.",
            "SIN_CORREO",
        )
    filas = _las_que_van(tab, incluir_no_listo)
    if not filas:
        raise NoSePuede(
            "No hay facturas listas para enviar en este lote. No salió nada.", "SIN_FACTURAS"
        )
    if lote.excel_nombre and len(filas) > er.TOPE_DEL_PAQUETE:
        raise NoSePuede(
            f"Son {len(filas)} facturas y un correo lleva hasta {er.TOPE_DEL_PAQUETE}; el Excel "
            "de la entidad no se puede partir. No salió nada.",
            "MUCHAS",
        )
    vistas = {str(k): str(v or "") for k, v in (vistas or {}).items()}
    _revisar_antes(db, usuario, tab, filas, vistas, incluir_no_listo)
    excel = lote.excel if lote.excel_nombre else None
    if prueba:
        glosas = [db.get(GlosaRecord, f["glosa_id"]) for f in filas]
        return er.enviar_el_paquete(
            db,
            glosas[: er.TOPE_DEL_PAQUETE],
            usuario,
            gi_limpio,
            prueba=True,
            excel=excel,
            aunque_no_listo=incluir_no_listo,
            buzon=buzon,
            contexto_ssl=contexto_ssl,
        )
    for f in filas:
        if f["borrador_sin_liberar"]:
            _liberar(db, usuario, f, vistas.get(str(f["glosa_id"]), ""), incluir_no_listo)
    resultado = None
    enviadas: list[str] = []
    for i in range(0, len(filas), er.TOPE_DEL_PAQUETE):
        tramo = filas[i : i + er.TOPE_DEL_PAQUETE]
        glosas = [db.get(GlosaRecord, f["glosa_id"]) for f in tramo]
        try:
            resultado = er.enviar_el_paquete(
                db,
                glosas,
                usuario,
                gi_limpio,
                prueba=False,
                excel=excel,
                aunque_no_listo=incluir_no_listo,
                buzon=buzon,
                contexto_ssl=contexto_ssl,
            )
        except er.NoSeEnvia as e:
            lote = db.get(AgenteLotePorEntidadRecord, lote_id)
            if enviadas:
                lote.resultado = (
                    f"Salieron {er.las_facturas(enviadas)} con el {gi_limpio}; lo demás no: "
                    f"{e.mensaje}"
                )[:1000]
                lote.actualizado_en = _ahora()
                db.commit()
            raise NoSePuede(
                (f"Ya salieron {er.las_facturas(enviadas)}. " if enviadas else "") + e.mensaje,
                e.motivo,
            ) from None
        enviadas += [f["factura"] for f in tramo]
    lote = db.get(AgenteLotePorEntidadRecord, lote_id)
    lote.estado = ENVIADO
    lote.gi = gi_limpio
    lote.enviado_en = _ahora()
    lote.excel = None
    lote.resultado = (
        f"Enviado a {lote.entidad} con el {gi_limpio}: {len(enviadas)} factura(s)"
        + (" (con NO LISTO, decisión del gestor)" if incluir_no_listo else "")
        + "."
    )[:1000]
    lote.actualizado_en = _ahora()
    _auditar(db, usuario, "AGENTE_LOTE_ENVIADO", lote, lote.resultado)
    db.commit()
    return resultado
