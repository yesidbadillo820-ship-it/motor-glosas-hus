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
# ya cerró. Por eso se retoman solamente los estados en que la glosa sigue
# esperando a la IA: RADICADA (así la deja el importador), EN_REVISION y
# BORRADOR (los mismos del rescate de las 6 a. m.).
#
# 14-10-2026 (revisión en contra): REQUIERE_SOPORTES y PENDIENTE_MANUAL
# estaban en esta lista y salieron. Su dictamen dice «pendiente de análisis»,
# así que contaban como «por retomar», pero al relanzarlas el detector
# gratuito las devolvía igual sin llamar a la IA —toda glosa de $2.000.000 o
# más vuelve a REQUIERE_SOPORTES, sin condición—, y el botón «Retomar la IA»
# no desaparecía nunca, prometiendo créditos y minutos que no se gastaban
# (11 de las 41 con letrero de la #12 son de $2M o más). Esas glosas esperan
# soportes o al gestor, que las relanza una por una con «Re-analizar con IA»
# cuando sube los soportes: se cuentan aparte (`esperan_gestor`).
ESTADOS_QUE_SE_RETOMAN = frozenset({"RADICADA", "EN_REVISION", "BORRADOR"})
ESTADOS_QUE_ESPERAN_AL_GESTOR = frozenset({"REQUIERE_SOPORTES", "PENDIENTE_MANUAL"})

# El estado de una importación cuyo Excel no trajo ninguna glosa (dañado, hoja
# equivocada o formato que no se reconoce). 14-10-2026 (revisión en contra):
# antes quedaba en LISTO para siempre —no hay lote que la saque de ahí— y la
# pantalla decía «el correo no salió» culpando a un reinicio del motor.
SIN_GLOSAS = "SIN_GLOSAS"

# El estado de una importación que se subió con la casilla «No enviar correos
# de esta importación» (11-11-2026, Yesid: «quiero subir un archivo pero no
# quiero que se envie a los gestores el correo»). No sale ni el resumen ni el
# Excel-respuesta. No es LISTO a propósito: LISTO quiere decir «falta mandar
# el correo», y con él `retomar_ia` lo mandaría al terminar. Tampoco es
# SIN_CORREO_CONFIG, que es cuando el servidor no tiene correo configurado.
SIN_CORREO = "SIN_CORREO_A_PEDIDO"


class ImportacionNoEncontrada(LookupError):
    """No hay importación de recepción con ese número."""


class LoteYaEnCurso(RuntimeError):
    """Esa importación ya tiene un lote de la IA corriendo, o sus glosas ya
    las está trabajando el lote de otra importación (`otras` dice cuáles)."""

    def __init__(self, rec_id: int, otras: Optional[list[int]] = None):
        super().__init__(rec_id)
        self.rec_id = rec_id
        self.otras = sorted(otras or [])


# ───────────────────────── Registro en memoria ─────────────────────────

_CANDADO = threading.Lock()
# rec_id → {"glosas": cuántas lleva, "desde": hora UTC, "ids": cuáles}
_EN_CURSO: dict[int, dict[str, Any]] = {}


def reservar(rec_id: int, glosas: int = 0, ids: Optional[list[int]] = None) -> bool:
    """Anota que la importación `rec_id` tiene un lote corriendo.

    Devuelve False si ya estaba anotada: quien la anotó primero es el dueño y
    el único que la quita. Así dos lotes de la misma importación no pueden
    correr a la vez, y uno no le borra el registro al otro.

    `ids` son las glosas que lleva el lote. 14-10-2026 (revisión en contra):
    el mismo Excel subido dos veces deja las mismas glosas en dos
    importaciones, y el candado por importación dejaba lanzar dos lotes sobre
    ellas; con los ids anotados, «Retomar la IA» no repite las que ya trabaja
    otro lote (`glosas_ocupadas`).
    """
    with _CANDADO:
        if rec_id in _EN_CURSO:
            return False
        _EN_CURSO[rec_id] = {
            "glosas": int(glosas or 0),
            "desde": ahora_utc().isoformat(),
            "ids": frozenset(ids or ()),
        }
        return True


def anotar_glosas(rec_id: int, glosas: int, ids: Optional[list[int]] = None) -> None:
    """Corrige cuántas glosas lleva el lote, y cuáles (se sabe al terminar de
    leer el Excel)."""
    with _CANDADO:
        if rec_id in _EN_CURSO:
            _EN_CURSO[rec_id]["glosas"] = int(glosas or 0)
            if ids is not None:
                _EN_CURSO[rec_id]["ids"] = frozenset(ids)


def soltar(rec_id: int) -> None:
    with _CANDADO:
        _EN_CURSO.pop(rec_id, None)


def en_curso(rec_id: int) -> Optional[dict[str, Any]]:
    """{'glosas', 'desde'} si la importación tiene un lote corriendo; si no, None."""
    with _CANDADO:
        info = _EN_CURSO.get(rec_id)
        if not info:
            return None
        return {"glosas": info["glosas"], "desde": info["desde"]}


def glosas_ocupadas(excepto: Optional[int] = None) -> dict[int, int]:
    """{glosa: importación} de las glosas que algún lote en curso está
    trabajando, sin contar el lote de la importación `excepto`."""
    with _CANDADO:
        return {
            gid: rec_id
            for rec_id, info in _EN_CURSO.items()
            if rec_id != excepto
            for gid in info.get("ids", ())
        }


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
      esperan_gestor        de las sin respuesta, las que el detector dejó en
                            REQUIERE_SOPORTES o PENDIENTE_MANUAL: la IA no las
                            toca hasta que el gestor suba soportes o decida.
      ya_no_existen         glosas de la importación que se borraron del motor
                            (papelera). Con ellas la cuenta cuadra:
                            listas + sin respuesta + borradas = total.
      dictamenes_pendientes total de la importación menos las listas (como
                            antes; incluye glosas que ya no existen).
      por_retomar           las sin respuesta que el botón mandaría a la IA (no
                            cuenta las que ya trabaja el lote de otra
                            importación).
      lote_en_curso         si ahora mismo corre un lote de esa importación.
      motivo_sin_glosas     si el Excel no trajo glosas, el primer error que
                            dejó la lectura (para que la pantalla diga por qué).
      conceptos_del_dgh     si el Excel no trajo glosas pero sí conceptos del
                            DGH de glosas que ya estaban (02-12-2026), cuántos
                            entraron y de qué facturas; si no, None.
    """
    ids_por_rec = {r.id: ids_de_la_importacion(r) for r in regs}
    todas: set[int] = set()
    for ids in ids_por_rec.values():
        todas.update(ids)
    estado = _estado_de_las_glosas(db, todas)
    ocupadas = glosas_ocupadas()

    out: dict[int, dict[str, Any]] = {}
    for r in regs:
        ids = ids_por_rec[r.id]
        listos = sin_resp = retomar = esperan = borradas = 0
        for gid in ids:
            if gid not in estado:
                borradas += 1
                continue
            est, sin = estado[gid]
            if not sin:
                listos += 1
                continue
            sin_resp += 1
            est = est or ""
            if est in ESTADOS_QUE_ESPERAN_AL_GESTOR:
                esperan += 1
            elif est in ESTADOS_QUE_SE_RETOMAN and ocupadas.get(gid, r.id) == r.id:
                retomar += 1
        lote = en_curso(r.id)
        # Sin glosas, el resumen dice por qué, o qué conceptos del DGH trajo. Se
        # lee una sola vez, y solo para las importaciones que no trajeron glosas.
        sin_glosas = not ids and r.estado in (SIN_GLOSAS, "LISTO") and lote is None
        leido = _leer_resumen(r.id) if sin_glosas else {}
        out[r.id] = {
            "dictamenes_listos": listos,
            "dictamenes_pendientes": max(0, len(ids) - listos),
            "sin_respuesta": sin_resp,
            "esperan_gestor": esperan,
            "ya_no_existen": borradas,
            "por_retomar": retomar,
            "retomar_minutos_aprox": minutos_aprox(retomar),
            "lote_en_curso": lote is not None,
            "lote_glosas": lote["glosas"] if lote else None,
            "lote_desde": lote["desde"] if lote else None,
            "motivo_sin_glosas": _motivo_del_resumen(leido) if sin_glosas else None,
            "conceptos_del_dgh": conceptos_del_dgh(leido) if sin_glosas else None,
        }
    return out


def conceptos_del_dgh(resumen: dict) -> Optional[dict[str, Any]]:
    """Los conceptos del DGH que trajo una importación sin glosas (02-12-2026).

    La exportación del DGH de una sola factura (hoja «CRRPRECEPCIONOBJECION»)
    trae los conceptos de una glosa que ya está en el motor, y ninguna glosa
    nueva. La lista la pintaba «✗ sin glosas: revise el archivo… vuelva a
    subirlo», y subirlo otra vez repetía los conceptos (HUS0000577354, FAMISANAR).
    None si el resumen no trae conceptos.
    """
    if not isinstance(resumen, dict):
        return None

    def _entero(clave: str) -> int:
        try:
            return max(0, int(resumen.get(clave) or 0))
        except (TypeError, ValueError):
            return 0

    huerfanos = resumen.get("conceptos_huerfanos")
    sin_glosa = _entero("conceptos_huerfanos_total") or (
        len(huerfanos) if isinstance(huerfanos, list) else 0
    )
    nuevos = _entero("conceptos_creados")
    ya_estaban = _entero("conceptos_actualizados")
    if not (nuevos or ya_estaban or sin_glosa):
        return None
    facturas = resumen.get("conceptos_facturas")
    facturas = [str(f) for f in facturas][:20] if isinstance(facturas, list) else []
    return {
        "nuevos": nuevos,
        "ya_estaban": ya_estaban,
        "sin_glosa": sin_glosa,
        "facturas": facturas,
        "facturas_total": _entero("conceptos_facturas_total") or len(facturas),
    }


def motivo_sin_glosas(rec_id: int) -> Optional[str]:
    """El primer error (o aviso) que dejó la lectura de un Excel sin glosas.

    Sólo se lee para las importaciones que no trajeron ninguna glosa, así que
    son pocos archivos chicos aunque la página pida el historial cada minuto.
    """
    return _motivo_del_resumen(_leer_resumen(rec_id))


def _motivo_del_resumen(resumen: dict) -> Optional[str]:
    """El primer error (o aviso) de un resumen ya leído."""
    if not isinstance(resumen, dict):
        return None
    for clave in ("errores", "advertencias"):
        lista = resumen.get(clave)
        if isinstance(lista, list) and lista:
            return str(lista[0])[:300]
    if resumen.get("error"):
        return str(resumen["error"])[:300]
    return None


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


def _ruta_recepcion() -> str:
    return os.path.join(os.getenv("SOPORTES_ROOT", "/data"), "recepcion")


def carpeta_recepcion() -> str:
    """Donde quedan el Excel original y el resumen de cada importación."""
    d = _ruta_recepcion()
    os.makedirs(d, exist_ok=True)
    return d


def _leer_resumen(rec_id: int) -> dict:
    # Leer no crea la carpeta: el historial lo llama cada minuto (14-10-2026).
    ruta = os.path.join(_ruta_recepcion(), f"{rec_id}.resumen.json")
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
    va a procesar (no las que `procesar_glosa_id` se saltaría, ni las que
    esperan soportes o al gestor: ver `ESTADOS_QUE_SE_RETOMAN`)."""
    from app.models.db import GlosaRecord
    from app.services.auto_responder_service import dictamen_ya_es_respuesta
    from app.services.ia_auditora_proactiva import con_su_valor, sin_dictamen_de_verdad

    ids = ids_de_la_importacion(rec)
    if not ids:
        return []
    filas = (
        db.query(GlosaRecord.id, GlosaRecord.dictamen)
        .filter(GlosaRecord.id.in_(ids))
        .filter(GlosaRecord.estado.in_(sorted(ESTADOS_QUE_SE_RETOMAN)))
        .filter(sin_dictamen_de_verdad())
        # PN-58: la glosa en $0 espera su valor; no se le paga un escrito.
        .filter(con_su_valor())
        .order_by(GlosaRecord.id)
        .all()
    )
    return [gid for gid, dictamen in filas if not dictamen_ya_es_respuesta(dictamen)]


#: La versión que guarda «Rehacer la IA» antes de reescribir. No cuenta como
#: trabajo de un gestor (`glosas_por_rehacer`).
ACCION_ANTES_DE_REHACER = "ANTES_DE_REHACER"


def glosas_por_rehacer(db, rec) -> list[int]:
    """Las glosas de la importación que escribió el lote y nadie ha tocado.

    03-11-2026 (Yesid: «no voy a poner a re analizar 360 facturas una por
    una»). Quedan por fuera:
    - lo decidido (`auto_responder_service.decision_ya_tomada`);
    - lo que un gestor trabajó: tiene una versión guardada por una persona;
    - lo que no es respuesta del lote: lo que espera soportes o al gestor (la
      regla del coordinador de más de $2 millones va en Analizar) y lo que
      siguió de BORRADOR en el flujo.
    """
    from app.models.db import DictamenVersionRecord, GlosaRecord
    from app.services.auto_responder_service import (
        decision_ya_tomada,
        dictamen_ya_es_respuesta,
    )

    ids = ids_de_la_importacion(rec)
    if not ids:
        return []
    tocadas = {
        gid
        for (gid,) in db.query(DictamenVersionRecord.glosa_id)
        .filter(DictamenVersionRecord.glosa_id.in_(ids))
        .filter(DictamenVersionRecord.accion != ACCION_ANTES_DE_REHACER)
        .distinct()
        .all()
    }
    salida = []
    for g in (
        db.query(GlosaRecord)
        .filter(GlosaRecord.id.in_(ids))
        .filter(GlosaRecord.estado == "RESPONDIDA")
        .order_by(GlosaRecord.id)
        .all()
    ):
        if g.id in tocadas or decision_ya_tomada(g):
            continue
        if (g.workflow_state or "BORRADOR") != "BORRADOR":
            continue
        if dictamen_ya_es_respuesta(g.dictamen):
            salida.append(g.id)
    return salida


def rehacer_ia(db, rec_id: int, quien: str = "") -> dict[str, Any]:
    """Vuelve a escribir con la IA lo que escribió el lote, sin correo.

    Antes guarda el escrito de hoy como versión (`ACCION_ANTES_DE_REHACER`):
    si el nuevo sale peor, se vuelve al de hoy desde las versiones.
    Levanta ImportacionNoEncontrada (404) o LoteYaEnCurso (409).
    """
    from app.models.db import DictamenVersionRecord, GlosaRecord, ImportacionRecepcionRecord

    rec = (
        db.query(ImportacionRecepcionRecord).filter(ImportacionRecepcionRecord.id == rec_id).first()
    )
    if rec is None:
        raise ImportacionNoEncontrada(rec_id)
    if en_curso(rec_id) is not None:
        raise LoteYaEnCurso(rec_id)
    ocupadas = glosas_ocupadas(excepto=rec_id)
    ids = [gid for gid in glosas_por_rehacer(db, rec) if gid not in ocupadas]
    if not ids:
        return {"recepcion_import_id": rec_id, "relanzadas": 0, "manda_correo": False}
    if not reservar(rec_id, len(ids), ids):
        raise LoteYaEnCurso(rec_id)
    try:
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids)).all():
            db.add(
                DictamenVersionRecord(
                    glosa_id=g.id,
                    dictamen_html=g.dictamen or "",
                    accion=ACCION_ANTES_DE_REHACER,
                    autor_email=(f"rehacer en lote ({quien})" if quien else "rehacer en lote")[
                        :200
                    ],
                )
            )
        db.commit()
        _lanzar(
            rec_id=rec_id,
            ids_ia=ids,
            glosa_ids=ids_de_la_importacion(rec),
            excel_original=b"",
            resumen={},
            mandar_correo=False,
            rehacer=True,
        )
    except Exception:
        soltar(rec_id)
        raise
    logger.info(f"[RECEPCION] rehacer IA rec_id={rec_id}: {len(ids)} glosas, sin correo")
    return {
        "recepcion_import_id": rec_id,
        "relanzadas": len(ids),
        "manda_correo": False,
        "minutos_aprox": minutos_aprox(len(ids)),
    }


def retomar_ia(db, rec_id: int) -> dict[str, Any]:
    """Relanza en segundo plano la IA de las glosas que quedaron sin respuesta.

    - Si la importación sigue en LISTO (el lote nunca terminó y el correo no
      salió), al terminar manda el Excel-respuesta y actualiza el estado,
      como lo habría hecho el lote original.
    - Si ya pasó de LISTO (el correo ya salió, o falló por su cuenta), sólo
      corre la IA: no se vuelve a mandar correo a nadie.
    - Si se subió sin correo (`SIN_CORREO`), sólo corre la IA: nunca estuvo en
      LISTO, así que tampoco aquí sale correo.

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

    # 14-10-2026 (revisión en contra): el mismo Excel subido dos veces deja las
    # mismas glosas en dos importaciones. Las que ya está trabajando el lote de
    # otra importación no se vuelven a mandar a la IA; si son todas, 409 con
    # el número de esa importación.
    ocupadas = glosas_ocupadas(excepto=rec_id)
    libres = [gid for gid in pendientes if gid not in ocupadas]
    if not libres:
        raise LoteYaEnCurso(rec_id, otras=list({ocupadas[gid] for gid in pendientes}))
    pendientes = libres

    # Se anota YA, antes de contestar: un segundo clic recibe 409 en vez de
    # lanzar la IA dos veces sobre las mismas glosas.
    if not reservar(rec_id, len(pendientes), pendientes):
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
    rehacer: bool = False,
) -> None:
    """El lote retomado. Pase lo que pase, al final se quita del registro."""
    from app.services import auto_responder_service as ar

    try:
        if mandar_correo:
            await ar.procesar_lote_y_enviar_excel(
                glosa_ids, excel_original, resumen, ids_ia=ids_ia, rec_id=rec_id
            )
        else:
            # Sin «rehacer», la misma llamada de siempre.
            await (ar.procesar_lote(ids_ia, rehacer=True) if rehacer else ar.procesar_lote(ids_ia))
    except Exception as e:
        logger.error(
            f"[RECEPCION] el lote retomado de rec_id={rec_id} falló: {type(e).__name__}: {e}",
            exc_info=True,
        )
    finally:
        soltar(rec_id)
