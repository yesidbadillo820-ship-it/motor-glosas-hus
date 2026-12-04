"""IA Auditora Proactiva — Pre-análisis automático de glosas pendientes.

Corre en background dentro del mismo proceso FastAPI (sin cron externo).
Se dispara por dos vías:
  1. Al startup, tarea asyncio que duerme hasta las 6:00 AM y luego cada 24h
  2. Endpoint manual POST /admin/pre-analisis para ejecutar bajo demanda

Para cada glosa pendiente (estado RADICADA/EN_REVISION sin dictamen):
  - Consulta la tarifa pactada (si es TA con CUPS)
  - Llama al motor de análisis solo si no hay match perfecto
  - Guarda el dictamen pre-generado en la BD
  - Cuando el gestor abre la glosa, el dictamen YA está listo

Beneficios:
  - Gestor abre el sistema en la mañana y ve las respuestas ya generadas
  - Llamadas IA se distribuyen en horas de baja demanda (6 AM)
  - Aprovecha caché persistente para glosas idénticas
  - Cero interacción humana requerida para análisis "obvios" (match perfecto)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import or_

from app.core.logging_utils import logger
from app.database import SessionLocal
from app.models.db import GlosaRecord
from app.services.detector_requiere_soportes import PATRONES_PLACEHOLDER_SQL


# Estado global del scheduler
_SCHEDULER_TASK: Optional[asyncio.Task] = None
_ULTIMA_EJECUCION: Optional[datetime] = None
_EJECUCION_EN_CURSO: bool = False


def _segundos_hasta_proximas_6am() -> float:
    """Calcula segundos desde ahora hasta las próximas 6:00 AM."""
    ahora = datetime.now()
    objetivo = ahora.replace(hour=6, minute=0, second=0, microsecond=0)
    if objetivo <= ahora:
        objetivo += timedelta(days=1)
    return (objetivo - ahora).total_seconds()


async def _loop_pre_analisis():
    """Loop infinito que ejecuta pre-análisis una vez por día a las 6 AM.

    Resistente a excepciones: si una iteración falla, espera 1h y reintenta.
    No detiene el servidor bajo ninguna circunstancia.
    """
    # Primera espera: hasta las 6 AM del próximo día
    while True:
        try:
            espera_s = _segundos_hasta_proximas_6am()
            horas = espera_s / 3600
            logger.info(f"[PRE-ANALISIS] Próxima ejecución en {horas:.1f}h")
            await asyncio.sleep(espera_s)
            await ejecutar_pre_analisis_background()
        except asyncio.CancelledError:
            logger.info("[PRE-ANALISIS] Scheduler cancelado (shutdown)")
            break
        except Exception as e:
            logger.error(f"[PRE-ANALISIS] Error en loop: {e}. Reintentando en 1h.")
            await asyncio.sleep(3600)


async def ejecutar_pre_analisis_background(limite: int = 20) -> dict:
    """Corre el pre-análisis de forma segura, serializada.

    Solo una ejecución a la vez (flag _EJECUCION_EN_CURSO). Si ya hay una
    corriendo, retorna inmediatamente sin duplicar trabajo.

    Retorna estadísticas: cuántas procesó, cuántas saltó, cuántas fallaron.
    """
    global _ULTIMA_EJECUCION, _EJECUCION_EN_CURSO
    if _EJECUCION_EN_CURSO:
        return {"skip": "ya hay ejecución en curso"}
    # F5 (02-12-2026): escribir el escrito sin preguntar tiene su límite en la tabla.
    from app.services import limites_por_funcion

    if not limites_por_funcion.puede_hacerse_sola("dictar"):
        motivo = limites_por_funcion.por_que_no("dictar")
        logger.warning(f"[PRE-ANALISIS] {motivo}")
        return {"skip": motivo}
    _EJECUCION_EN_CURSO = True
    try:
        stats = await _procesar_glosas_pendientes(limite=limite)
        _ULTIMA_EJECUCION = datetime.now()
        logger.info(f"[PRE-ANALISIS] Completado: {stats}")
        return stats
    finally:
        _EJECUCION_EN_CURSO = False


# Qué hacer con cada motivo, en palabras del auditor. Un número sin salida
# manda a leer código; una frase manda a resolverlo.
_QUE_HACER: dict[str, str] = {
    "sin_texto_de_la_glosa": (
        "No tienen guardado el texto de la objeción, así que no hay qué "
        "analizar. Ese texto sale de la hoja de CONCEPTOS del export del DGH: "
        "volvé a subir el mismo archivo por «Importar recepción» —no duplica "
        "nada ni pisa lo ya contestado, los renglones entran como duplicados— "
        "y el texto queda compilado. Después corré el rescate otra vez."
    ),
    "para_analisis_manual": (
        "Tienen texto pero no son de resolución automática: las contesta el "
        "gestor desde la pantalla de la glosa."
    ),
}


def _que_hacer_con(motivos: dict[str, int]) -> list[str]:
    return [f"{_QUE_HACER[k]} ({n} glosas)" for k, n in motivos.items() if k in _QUE_HACER]


def sin_dictamen_de_verdad():
    """La condición SQL de «esta glosa no tiene respuesta todavía».

    Son tres casos y los tres cuentan igual: el campo vacío, el campo nulo y
    el campo con el letrero que deja el importador. El tercero es el que
    faltaba, y era el único que aparecía de a cientos.
    """
    return or_(
        GlosaRecord.dictamen.is_(None),
        GlosaRecord.dictamen == "",
        *[GlosaRecord.dictamen.ilike(p) for p in PATRONES_PLACEHOLDER_SQL],
    )


def con_su_valor():
    """La condición SQL de «esta glosa ya tiene su valor» (más de $0).

    19-11-2026 (PN-58). Yesid, sobre P-112, escogió «Sí, saltarlas»: «No van
    a la IA hasta que tengan su valor; quedan con su letrero para
    completarlas». La que llega en una hoja de recepción sin la columna del
    valor entra en $0 con su letrero, y cada escrito de la IA cuesta: ni este
    rescate ni «Retomar la IA» la mandan.
    """
    return GlosaRecord.valor_objetado > 0


def glosas_sin_responder(db, limite: int = 20, dias: int = 30) -> list:
    """Las glosas que esperan respuesta, las más urgentes primero.

    Vive aparte del procesamiento para poder probarla contra una base de
    verdad: el defecto del 17-09-2026 no estaba en cómo se procesaba una
    glosa, sino en cuáles se buscaban.
    """
    desde = datetime.now() - timedelta(days=dias)
    return (
        db.query(GlosaRecord)
        .filter(GlosaRecord.estado.in_(["RADICADA", "EN_REVISION", "BORRADOR"]))
        .filter(GlosaRecord.creado_en >= desde)
        .filter(sin_dictamen_de_verdad())
        .filter(con_su_valor())
        .order_by(
            GlosaRecord.fecha_vencimiento.asc().nullslast(),
            GlosaRecord.creado_en.desc(),
        )
        .limit(limite)
        .all()
    )


async def _procesar_glosas_pendientes(limite: int = 20) -> dict:
    """Busca glosas sin dictamen generado y las pre-analiza.

    Criterio de candidatas:
      - estado IN ('RADICADA', 'EN_REVISION', 'BORRADOR')
      - dictamen IS NULL, vacío, **o el relleno del importador**
      - creado_en dentro de los últimos 30 días
      - ordenadas por fecha_vencimiento ASC (las más urgentes primero)

    17-09-2026 — POR QUÉ DICE «O EL RELLENO DEL IMPORTADOR». Yesid importó
    693 glosas de recepción y exportó el resultado: 690 salieron con el texto
    «Glosa importada desde recepción. Pendiente de análisis y respuesta por el
    gestor asignado.» — **$137.608.356 sin contestar**, once de ellas venciendo
    el 29 de septiembre.

    El lote de IA que corre al importar sí sabe leer ese relleno y no lo
    confunde con una respuesta. Pero corre dentro del proceso del motor: si el
    motor se reinicia —un autodespliegue, por ejemplo— el lote muere a medias
    y nada lo retoma.

    Lo que tenía que retomarlo era esto, y no podía: el filtro pedía
    `dictamen IS NULL o vacío`, y esas glosas **tienen** dictamen — uno falso.
    O sea que las únicas glosas que necesitaban el rescate eran justamente las
    que el rescate no podía ver, y se quedaban así para siempre.

    Retorna dict con estadísticas.
    """
    db = SessionLocal()
    procesadas = 0
    saltadas = 0
    fallidas = 0
    match_perfecto = 0
    # 17-09-2026 — POR QUÉ SE CUENTA EL MOTIVO Y NO SÓLO EL NÚMERO.
    # El rescate contestó «saltadas: 3» y nada más. Tres glosas vistas, tres
    # dejadas, sin decir por qué. Averiguarlo costó leer el código: les
    # faltaba el texto de la objeción, porque se importaron con una versión
    # anterior que no lo compilaba desde los conceptos. Con el motivo a la
    # vista, eso se resolvía en un minuto — y el auditor sabe que la salida
    # es «vuelva a subir el archivo», no «el motor no sirve».
    motivos: dict[str, int] = {}
    try:
        candidatas = glosas_sin_responder(db, limite=limite)
        if not candidatas:
            return {"procesadas": 0, "mensaje": "no hay glosas pendientes"}

        for g in candidatas:
            try:
                # Intento cero: si es RATIFICADA o EXTEMPORÁNEA, aplicar texto
                # fijo. No gasta tokens, respeta la regla de prioridad
                # (RATIFICADA gana sobre EXTEMPORÁNEA y nunca menciona
                # extemporaneidad si ambas aplican). Ronda 21.
                try:
                    from app.services.texto_fijo_detector import (
                        aplicar_texto_fijo_si_corresponde,
                    )

                    clase = aplicar_texto_fijo_si_corresponde(g)
                    if clase is not None:
                        db.commit()
                        match_perfecto += 1
                        procesadas += 1
                        logger.info(
                            f"[PRE-ANALISIS] Glosa {g.id} pre-rellenada como {clase['tipo']}"
                        )
                        continue
                except Exception as _e_tf:
                    logger.warning(f"[PRE-ANALISIS] Glosa {g.id} texto_fijo falló: {_e_tf}")
                    db.rollback()

                # Solo procesamos glosas con texto original disponible
                if not g.texto_glosa_original or len(g.texto_glosa_original) < 20:
                    saltadas += 1
                    motivos["sin_texto_de_la_glosa"] = motivos.get("sin_texto_de_la_glosa", 0) + 1
                    continue
                # Intento rápido: match perfecto de tarifa (sin IA)
                from app.services.tarifa_lookup_service import evaluar_glosa_tarifa
                from app.main import _extraer_cups_servicio, _extraer_valores_glosa

                cups, _ = _extraer_cups_servicio(g.texto_glosa_original, "")
                if cups and (g.codigo_glosa or "").upper().startswith("TA"):
                    vals = _extraer_valores_glosa(g.texto_glosa_original)
                    info = evaluar_glosa_tarifa(
                        db,
                        eps=g.eps or "",
                        cups=cups,
                        valor_facturado=vals.get("facturado", 0.0),
                        valor_objetado=float(g.valor_objetado or 0.0),
                        valor_reconocido=vals.get("reconocido", 0.0),
                    )
                    if info.get("encontrada"):
                        rec = info.get("recomendacion") or {}
                        pact = info.get("valor_pactado_calc") or 0.0
                        fact = vals.get("facturado", 0.0)
                        # Match perfecto → plantilla determinística (0 tokens IA)
                        #
                        # 01-10-2026: «COINCIDE EXACTAMENTE CON LA TARIFA PACTADA»
                        # exige el contrato que regía el día del servicio
                        # (`tarifa_pactada_comprobada`), y la glosa guardada no
                        # trae esa fecha: aquí no se escribe. La glosa queda
                        # para el análisis del auditor, que sí la tiene.
                        from app.services.generador.tarifas import tarifa_pactada_comprobada

                        if (
                            rec.get("accion") == "DEFENDER_TOTAL"
                            and pact > 0
                            and fact > 0
                            and abs(fact - pact) <= 1.0
                            and tarifa_pactada_comprobada(
                                info, eps=g.eps or "", fecha_servicio=None
                            )
                        ):
                            from app.services.glosa_service import generar_texto_tarifa_match

                            dictamen = generar_texto_tarifa_match(
                                codigo_glosa=g.codigo_glosa or "",
                                valor_objetado=float(g.valor_objetado or 0.0),
                                info_tarifa=info,
                            )
                            g.dictamen = dictamen
                            g.modelo_ia = "pre-analisis/texto_fijo"
                            db.commit()
                            match_perfecto += 1
                            procesadas += 1
                            continue
                # El resto se deja al análisis manual del auditor
                # (no invocamos IA aquí para no consumir tokens en background)
                saltadas += 1
                motivos["para_analisis_manual"] = motivos.get("para_analisis_manual", 0) + 1
            except Exception as e:
                fallidas += 1
                logger.warning(f"[PRE-ANALISIS] Glosa {g.id} falló: {e}")
                db.rollback()
                continue
        salida = {
            "procesadas": procesadas,
            "match_perfecto_sin_ia": match_perfecto,
            "saltadas": saltadas,
            "fallidas": fallidas,
            "timestamp": datetime.now().isoformat(),
        }
        if motivos:
            salida["saltadas_por"] = motivos
            salida["que_hacer"] = _que_hacer_con(motivos)
        return salida
    finally:
        db.close()


def iniciar_scheduler() -> None:
    """Arranca el loop en segundo plano. Llamar desde lifespan/startup."""
    global _SCHEDULER_TASK
    if _SCHEDULER_TASK and not _SCHEDULER_TASK.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _SCHEDULER_TASK = loop.create_task(_loop_pre_analisis())
        logger.info("[PRE-ANALISIS] Scheduler iniciado (6 AM diario)")
    except Exception as e:
        logger.warning(f"[PRE-ANALISIS] No se pudo iniciar scheduler: {e}")


def detener_scheduler() -> None:
    """Detiene el loop (para shutdown limpio)."""
    global _SCHEDULER_TASK
    if _SCHEDULER_TASK and not _SCHEDULER_TASK.done():
        _SCHEDULER_TASK.cancel()
    _SCHEDULER_TASK = None


def obtener_estado() -> dict:
    """Estado actual del scheduler para el endpoint admin."""
    return {
        "scheduler_activo": bool(_SCHEDULER_TASK and not _SCHEDULER_TASK.done()),
        "ejecucion_en_curso": _EJECUCION_EN_CURSO,
        "ultima_ejecucion": _ULTIMA_EJECUCION.isoformat() if _ULTIMA_EJECUCION else None,
    }
