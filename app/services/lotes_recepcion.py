"""Los lotes de la IA de cada importación de recepción: cuáles corren, cuántas
glosas tienen respuesta de verdad, y cómo se retoma lo que quedó a medias.

POR QUÉ EXISTE (14-10-2026, importaciones #11 a #13 de Yesid, con capturas y
el Excel real):

1. LA PANTALLA DECÍA «IA: 454/454 LISTAS» cuando la IA sólo había contestado
   1 de 42. Contaba como lista cualquier glosa con algo escrito en el
   dictamen, y el importador deja ahí un letrero («Glosa importada desde
   recepción. Pendiente de análisis…») mientras llega la respuesta. Ahora el
   letrero no cuenta: se reconoce con los mismos patrones que ya usa el
   rescate de las 6 a. m. (`ia_auditora_proactiva.sin_dictamen_de_verdad`).

2. LAS IMPORTACIONES SE QUEDABAN EN «PROCESANDO…» PARA SIEMPRE (todas desde
   el 09-09). El lote de la IA corre dentro del motor, y el autodespliegue
   reinicia el motor cuando entra código nuevo (de 3 a 17 veces por día).
   Antes de reiniciar pregunta `GET /sistema/ocupacion`, pero esa respuesta
   sólo veía a la gente en la pantalla y los «Analizar» sueltos: el lote de
   recepción no aparecía, y el motor se reiniciaba en pleno lote. Ahora cada
   lote queda anotado aquí mientras corre, y la ocupación lo cuenta.

   El registro vive en la memoria del motor a propósito: si el motor se
   apaga, el lote se muere con él, y lo correcto es que el registro también
   desaparezca. Lo que no se sabía era que había quedado a medias; eso lo
   dice ahora la pantalla («la IA se detuvo») y lo arregla el botón.

3. NO HABÍA CÓMO RETOMAR LA IA de las glosas que quedaron sin respuesta.
   `retomar_ia()` relanza esas glosas por el mismo camino del lote, en
   segundo plano (el túnel corta las peticiones de más de ~100 s). Sólo lo
   dispara una persona con el botón: gasta créditos de la IA.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import threading
from typing import Any, Optional

from app.core.logging_utils import logger
from app.core.tz import a_utc, ahora_utc

# Lo que tarda la IA en contestar una glosa, más o menos: es la cifra de
# trabajo del 14-10-2026 (unos 40 s), no una medición hecha en este cambio.
# Sirve sólo para avisarle al auditor cuánto puede demorar retomar un lote; no
# frena ni corta nada. Si en el PC resulta distinta, se corrige aquí.
SEGUNDOS_POR_GLOSA_IA = 40

# Estados en los que una glosa sin respuesta se puede mandar a la IA.
#
# `procesar_glosa_id` no mira el estado: sólo se salta la glosa si el dictamen
# ya es una respuesta de verdad. Si se le mandara una glosa ACEPTADA,
# CONCILIADA o ya radicada en la EPS que todavía tiene el letrero, la IA le
# escribiría un dictamen y la dejaría en RESPONDIDA: reabriría lo que alguien
# ya cerró. Por eso se retoman solamente los estados en que el propio motor
# deja una glosa que sigue esperando respuesta: RADICADA (así la deja el
# importador), EN_REVISION y BORRADOR (los mismos del rescate de las 6 a. m.),
# REQUIERE_SOPORTES (la dejó el detector; si ya subieron los soportes, ahora sí
# va a la IA) y PENDIENTE_MANUAL (la dejó la política IA_SOLO_COMPLEJAS).
ESTADOS_QUE_SE_RETOMAN = frozenset(
    {"RADICADA", "EN_REVISION", "BORRADOR", "REQUIERE_SOPORTES", "PENDIENTE_MANUAL"}
)


class ImportacionNoEncontrada(LookupError):
    """No hay importación de recepción con ese número."""


class LoteYaEnCurso(RuntimeError):
    """Esa importación ya tiene un lote de la IA corriendo."""


# ───────────────────────── Registro en memoria ─────────────────────────

_CANDADO = threading.Lock()
_EN_CURSO: dict[int, dict[str, Any]] = {}


def reservar(rec_id: int, glosas: int = 0) -> bool:
    """Anota que la importación `rec_id` tiene un lote corriendo.

    Devuelve False si ya estaba anotada: quien la anotó primero es el dueño y
    el único que la quita. Así dos lotes de la misma importación no pueden
    correr a la vez, y uno no le borra el registro al otro.
    """
    with _CANDADO:
        if rec_id in _EN_CURSO:
            return False
        _EN_CURSO[rec_id] = {"glosas": int(glosas or 0), "desde": ahora_utc().isoformat()}
        return True


def anotar_glosas(rec_id: int, glosas: int) -> None:
    """Corrige cuántas glosas lleva el lote (se sabe al terminar de leer el Excel)."""
    with _CANDADO:
        if rec_id in _EN_CURSO:
            _EN_CURSO[rec_id]["glosas"] = int(glosas or 0)


def soltar(rec_id: int) -> None:
    with _CANDADO:
        _EN_CURSO.pop(rec_id, None)


def en_curso(rec_id: int) -> Optional[dict[str, Any]]:
    """{'glosas', 'desde'} si la importación tiene un lote corriendo; si no, None."""
    with _CANDADO:
        info = _EN_CURSO.get(rec_id)
        return dict(info) if info else None


def cuantos() -> int:
    """Cuántos lotes de recepción corren ahora mismo (lo pregunta el autodespliegue)."""
    with _CANDADO:
        return len(_EN_CURSO)


def _vaciar_para_pruebas() -> None:
    with _CANDADO:
        _EN_CURSO.clear()


# ───────────────────── Cuántas tienen respuesta de verdad ─────────────────────


def ids_de_la_importacion(rec) -> list[int]:
    """Los números de glosa que guardó la importación (sólo enteros)."""
    try:
        ids = json.loads(rec.glosa_ids or "[]")
    except (ValueError, TypeError):
        return []
    if not isinstance(ids, list):
        return []
    return [int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)]


def _estado_de_las_glosas(db, ids: set[int]) -> dict[int, tuple[Optional[str], bool]]:
    """{id: (estado, sin_respuesta)} de todas las glosas pedidas, en UNA consulta.

    El dictamen no se trae (son varios KB por glosa): la base dice si es el
    letrero con los mismos patrones del rescate de las 6 a. m. Los números van
    escritos dentro de la consulta (`literal_execute`) para no chocar con el
    tope de parámetros de SQLite cuando se juntan las 30 importaciones.
    """
    if not ids:
        return {}
    from sqlalchemy import bindparam, case

    from app.models.db import GlosaRecord
    from app.services.ia_auditora_proactiva import sin_dictamen_de_verdad

    sin_respuesta = case((sin_dictamen_de_verdad(), 1), else_=0)
    filas = (
        db.query(GlosaRecord.id, GlosaRecord.estado, sin_respuesta)
        .filter(GlosaRecord.id.in_(bindparam("ids", expanding=True, literal_execute=True)))
        .params(ids=sorted(ids))
        .all()
    )
    return {gid: (estado, bool(sr)) for gid, estado, sr in filas}


def estado_ia_de_importaciones(db, regs) -> dict[int, dict[str, Any]]:
    """Lo que la pantalla muestra de la IA de cada importación.

    Por importación:
      dictamenes_listos     glosas con respuesta de verdad (texto fijo de
                            extemporánea/ratificada o dictamen de la IA o del
                            gestor). El letrero del importador NO cuenta.
      sin_respuesta         glosas con el letrero o sin dictamen.
      dictamenes_pendientes total de la importación menos las listas (como
                            antes; incluye glosas que ya no existen).
      por_retomar           las sin respuesta que el botón mandaría a la IA.
      lote_en_curso         si ahora mismo corre un lote de esa importación.
    """
    ids_por_rec = {r.id: ids_de_la_importacion(r) for r in regs}
    todas: set[int] = set()
    for ids in ids_por_rec.values():
        todas.update(ids)
    estado = _estado_de_las_glosas(db, todas)

    out: dict[int, dict[str, Any]] = {}
    for rec_id, ids in ids_por_rec.items():
        listos = sin_resp = retomar = 0
        for gid in ids:
            if gid not in estado:
                continue
            est, sin = estado[gid]
            if not sin:
                listos += 1
                continue
            sin_resp += 1
            if (est or "") in ESTADOS_QUE_SE_RETOMAN:
                retomar += 1
        lote = en_curso(rec_id)
        out[rec_id] = {
            "dictamenes_listos": listos,
            "dictamenes_pendientes": max(0, len(ids) - listos),
            "sin_respuesta": sin_resp,
            "por_retomar": retomar,
            "retomar_minutos_aprox": minutos_aprox(retomar),
            "lote_en_curso": lote is not None,
            "lote_glosas": lote["glosas"] if lote else None,
            "lote_desde": lote["desde"] if lote else None,
        }
    return out


def minutos_aprox(glosas: int) -> int:
    """Cuánto tarda la IA con `glosas` glosas: 40 s cada una, de a dos a la vez."""
    from app.services.auto_responder_service import _MAX_CONCURRENCIA

    if glosas <= 0:
        return 0
    return math.ceil(glosas * SEGUNDOS_POR_GLOSA_IA / max(1, _MAX_CONCURRENCIA) / 60)


def hora_utc(dt) -> Optional[str]:
    """La hora con su zona: la base la guarda en UTC sin decirlo, y el navegador
    la leía como hora de Colombia (salía 3:17 p. m. para algo de las 10:17 a. m.)."""
    dt = a_utc(dt)
    return dt.isoformat() if dt else None


# ───────────────────────────── Retomar la IA ─────────────────────────────


def carpeta_recepcion() -> str:
    """Donde quedan el Excel original y el resumen de cada importación."""
    d = os.path.join(os.getenv("SOPORTES_ROOT", "/data"), "recepcion")
    os.makedirs(d, exist_ok=True)
    return d


def _leer_resumen(rec_id: int) -> dict:
    ruta = os.path.join(carpeta_recepcion(), f"{rec_id}.resumen.json")
    try:
        with open(ruta, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _leer_original(ruta: Optional[str]) -> bytes:
    if not ruta:
        return b""
    try:
        with open(ruta, "rb") as fh:
            return fh.read()
    except OSError:
        return b""


def glosas_por_retomar(db, rec) -> list[int]:
    """Las glosas de la importación que siguen sin respuesta y que la IA sí
    va a procesar (no las que `procesar_glosa_id` se saltaría)."""
    from app.models.db import GlosaRecord
    from app.services.auto_responder_service import dictamen_ya_es_respuesta
    from app.services.ia_auditora_proactiva import sin_dictamen_de_verdad

    ids = ids_de_la_importacion(rec)
    if not ids:
        return []
    filas = (
        db.query(GlosaRecord.id, GlosaRecord.dictamen)
        .filter(GlosaRecord.id.in_(ids))
        .filter(GlosaRecord.estado.in_(sorted(ESTADOS_QUE_SE_RETOMAN)))
        .filter(sin_dictamen_de_verdad())
        .order_by(GlosaRecord.id)
        .all()
    )
    return [gid for gid, dictamen in filas if not dictamen_ya_es_respuesta(dictamen)]


def retomar_ia(db, rec_id: int) -> dict[str, Any]:
    """Relanza en segundo plano la IA de las glosas que quedaron sin respuesta.

    - Si la importación sigue en LISTO (el lote nunca terminó y el correo no
      salió), al terminar manda el Excel-respuesta y actualiza el estado,
      como lo habría hecho el lote original.
    - Si ya pasó de LISTO (el correo ya salió, o falló por su cuenta), sólo
      corre la IA: no se vuelve a mandar correo a nadie.

    Levanta ImportacionNoEncontrada (404) o LoteYaEnCurso (409).
    """
    from app.models.db import ImportacionRecepcionRecord

    rec = (
        db.query(ImportacionRecepcionRecord).filter(ImportacionRecepcionRecord.id == rec_id).first()
    )
    if rec is None:
        raise ImportacionNoEncontrada(rec_id)
    if en_curso(rec_id) is not None:
        raise LoteYaEnCurso(rec_id)

    pendientes = glosas_por_retomar(db, rec)
    if not pendientes:
        return {"recepcion_import_id": rec_id, "relanzadas": 0, "manda_correo": False}

    # Se anota YA, antes de contestar: un segundo clic recibe 409 en vez de
    # lanzar la IA dos veces sobre las mismas glosas.
    if not reservar(rec_id, len(pendientes)):
        raise LoteYaEnCurso(rec_id)

    mandar_correo = rec.estado == "LISTO"
    plan = {
        "rec_id": rec_id,
        "ids_ia": pendientes,
        "glosa_ids": ids_de_la_importacion(rec),
        "excel_original": _leer_original(rec.ruta_original) if mandar_correo else b"",
        "resumen": _leer_resumen(rec_id) if mandar_correo else {},
        "mandar_correo": mandar_correo,
    }
    try:
        _lanzar(**plan)
    except Exception:
        soltar(rec_id)
        raise
    logger.info(
        f"[RECEPCION] retomar IA rec_id={rec_id}: {len(pendientes)} glosas "
        f"(correo al terminar: {'sí' if mandar_correo else 'no'})"
    )
    return {
        "recepcion_import_id": rec_id,
        "relanzadas": len(pendientes),
        "manda_correo": mandar_correo,
        "minutos_aprox": minutos_aprox(len(pendientes)),
    }


def _lanzar(**plan) -> None:
    """Crea la tarea en el bucle del motor (no en la petición: el túnel corta
    a los ~100 s). Se guarda referencia fuerte para que no se pierda."""
    from app.services.auto_responder_service import _registrar_bg_task

    tarea = asyncio.get_running_loop().create_task(_correr_lote_retomado(**plan))
    _registrar_bg_task(tarea, f"retomar_ia_recepcion({plan['rec_id']}, {len(plan['ids_ia'])})")


async def _correr_lote_retomado(
    *,
    rec_id: int,
    ids_ia: list[int],
    glosa_ids: list[int],
    excel_original: bytes,
    resumen: dict,
    mandar_correo: bool,
) -> None:
    """El lote retomado. Pase lo que pase, al final se quita del registro."""
    from app.services import auto_responder_service as ar

    try:
        if mandar_correo:
            await ar.procesar_lote_y_enviar_excel(
                glosa_ids, excel_original, resumen, ids_ia=ids_ia, rec_id=rec_id
            )
        else:
            await ar.procesar_lote(ids_ia)
    except Exception as e:
        logger.error(
            f"[RECEPCION] el lote retomado de rec_id={rec_id} falló: {type(e).__name__}: {e}",
            exc_info=True,
        )
    finally:
        soltar(rec_id)
