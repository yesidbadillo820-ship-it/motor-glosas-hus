"""Lotes de portal — Fase 1 de la app unificada (jul-2026).

Orquesta el ciclo de vida de un lote: parsear el Excel consolidado que sube
el auditor (reutilizando el parser canónico de tools/responder_glosas_
coosalud.py, que es el mismo que usa el bot en el PC del hospital), crear
las filas por factura, y manejar la cola de tareas que el agente local
reclama y reporta.
"""

from __future__ import annotations

import json
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.db import (
    FACTURA_LOTE_ESTADOS_EXITO,
    FACTURA_LOTE_ESTADO_PENDIENTE,
    LOTE_ESTADO_COMPLETADO,
    LOTE_ESTADO_COMPLETADO_CON_PENDIENTES,
    LOTE_ESTADO_EN_COLA,
    LOTE_ESTADO_EN_PROCESO,
    LOTE_ESTADO_ERROR,
    TAREA_ESTADO_COMPLETADA,
    TAREA_ESTADO_ERROR,
    TAREA_ESTADO_PENDIENTE,
    TAREA_ESTADO_RECLAMADA,
    FacturaLoteRecord,
    LoteRecord,
    TareaLoteRecord,
)
from app.services import perfiles_lote

logger = logging.getLogger("motor_glosas")


# Qué pagadores se pueden encolar sale del registro de perfiles, no de un
# conjunto escrito acá. Era `{"COOSALUD"}`: los bots de SIMED, SAVIA y los
# demás ya existían en `tools/` y ninguno se podía encolar sin tocar código.
def PAGADORES_SOPORTADOS() -> set[str]:  # noqa: N802 - se conserva el nombre
    return set(perfiles_lote.pagadores())


MAX_EXCEL_BYTES = 20 * 1024 * 1024  # consolidados reales pesan < 5 MB


def parsear_excel(
    perfil: "perfiles_lote.PerfilLote",
    contenido: bytes,
    hoja: str,
    incluir_calidad: bool,
) -> dict[str, "perfiles_lote.FacturaLote"]:
    """Parsea el Excel con el MISMO lector que después usa el bot.

    Que la aplicación lea el archivo distinto de como lo lee el bot sería
    peor que no leerlo: el semáforo de la pantalla mostraría un conteo y el
    bot trabajaría sobre otro. Por eso cada perfil apunta al lector de su
    propio bot, y acá solo se normaliza la forma.

    Los lectores leen de disco, así que lo que sube el auditor pasa por un
    archivo temporal que se borra al terminar.

    Lanza ValueError si falta la hoja o alguna columna obligatoria, si la hoja
    está en blanco o si el archivo no abre como Excel.
    """
    from app.services.errores_de_archivo import mensaje_al_leer_excel, no_abre_como_excel

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp.write(contenido)
        ruta = Path(tmp.name)
    try:
        return perfil.leer(ruta, hoja, incluir_calidad)
    except StopIteration as e:
        # 24-10-2026: los lectores de los bots toman la primera fila con
        # next(); con la hoja en blanco eso salía como «Internal Server Error»
        # y el auditor no sabía si era el archivo o el motor.
        # Se nombra la hoja que de verdad se leyó: el lector de SIMED no usa la
        # que manda la pantalla (revisión en contra del 24-10-2026).
        if hoja and perfil.hoja_por_defecto:
            cual = f"La hoja «{hoja}»"
        elif perfil.hoja_que_lee:
            cual = f"La hoja {perfil.hoja_que_lee}"
        else:
            cual = "La hoja que lee el robot"
        raise ValueError(
            f"{cual} del archivo está en blanco: no trae ni los títulos de las "
            "columnas. ¿Es el consolidado correcto? Revíselo y vuelva a subirlo."
        ) from e
    except Exception as e:
        if no_abre_como_excel(e):
            raise ValueError(mensaje_al_leer_excel(e, None, "")) from e
        raise
    finally:
        ruta.unlink(missing_ok=True)


def factura_del_piloto(facturas: dict[str, "perfiles_lote.FacturaLote"]) -> str:
    """La factura más chica que tenga glosas por responder.

    Una factura que solo trae glosas de calidad (que el robot deja abiertas)
    no sirve de piloto: el robot no haría nada en el portal. Entre las de
    igual tamaño, la primera por número, para que siempre salga la misma.
    """
    return min(facturas, key=lambda f: (facturas[f].glosas == 0, facturas[f].glosas, f))


def crear_resto(db: Session, piloto: LoteRecord, creado_por: str) -> LoteRecord:
    """Después de revisar el piloto en el portal: el mismo Excel, todo.

    La factura del piloto va incluida: el robot la encuentra ya respondida y
    sigue de largo. Excluirla exigiría que cada robot supiera saltarse una
    factura, y hoy no todos saben.
    """
    if not piloto.solo_factura:
        raise ValueError("Ese lote no es un piloto: ya llevaba todas las facturas.")
    if piloto.estado in (LOTE_ESTADO_EN_COLA, LOTE_ESTADO_EN_PROCESO):
        raise ValueError("El piloto todavía no ha terminado: revíselo en el portal primero.")
    if piloto.estado == LOTE_ESTADO_ERROR:
        raise ValueError(
            "El piloto terminó con error. Revise qué pasó y suba el Excel de nuevo "
            "como piloto antes de mandar el resto."
        )
    ya = (
        db.query(LoteRecord.id)
        .filter(
            LoteRecord.pagador == piloto.pagador,
            LoteRecord.nombre_archivo == piloto.nombre_archivo,
            LoteRecord.solo_factura.is_(None),
            LoteRecord.estado.in_((LOTE_ESTADO_EN_COLA, LOTE_ESTADO_EN_PROCESO)),
        )
        .first()
    )
    if ya:
        raise ValueError(f"El resto de ese Excel ya está en la cola (lote #{ya[0]}).")
    return crear_lote(
        db,
        contenido=piloto.excel_archivo,
        nombre_archivo=piloto.nombre_archivo,
        pagador=piloto.pagador,
        hoja=piloto.hoja or "",
        incluir_calidad=bool(piloto.incluir_calidad),
        creado_por=creado_por,
    )


def crear_lote(
    db: Session,
    *,
    contenido: bytes,
    nombre_archivo: str,
    pagador: str,
    hoja: str,
    incluir_calidad: bool,
    creado_por: str,
    piloto: bool = False,
    usuario: Any = None,
    factura_piloto: str | None = None,
) -> LoteRecord:
    """Parsea el Excel, crea el lote con sus facturas y encola la tarea.

    Con `piloto`, el lote lleva una sola factura —la más chica con glosas por
    responder— y el robot sube solo esa (`--solo`). El Excel se guarda entero,
    para que «Subir el resto» no pida volver a subirlo. `factura_piloto` escoge
    esa factura cuando ya se sabe cuál es: la del paquete de COOSALUD, pequeña y
    sin calidad ni soportes (CO-10). Si no está en el Excel, se escoge como siempre.

    Con `usuario` gestor (PN-65, 20-11-2026), cada factura del Excel tiene que
    estar asignada a él: si trae alguna ajena no se sube nada y se dice cuáles
    (`asignacion_de_facturas.FacturasAjenas`).
    """
    pagador = pagador.strip().upper()
    perfil = perfiles_lote.obtener(pagador)
    if perfil is None:
        raise ValueError(
            f"Pagador '{pagador}' no soportado todavía. "
            f"Disponibles: {sorted(perfiles_lote.pagadores())}"
        )
    facturas = parsear_excel(perfil, contenido, hoja, incluir_calidad)
    if not facturas:
        raise ValueError("El Excel no tiene facturas con glosas para responder.")
    if usuario is not None:
        from app.services import asignacion_de_facturas as asignacion

        _, ajenas = asignacion.facturas_suyas(db, usuario, facturas.keys())
        if ajenas:
            raise asignacion.FacturasAjenas(ajenas)
    solo = None
    if piloto:
        solo = factura_piloto if factura_piloto in facturas else factura_del_piloto(facturas)
    if solo is not None:
        facturas = {solo: facturas[solo]}

    lote = LoteRecord(
        creado_por=creado_por,
        pagador=pagador,
        nombre_archivo=nombre_archivo,
        hoja=hoja,
        incluir_calidad=1 if incluir_calidad else 0,
        estado=LOTE_ESTADO_EN_COLA,
        total_facturas=len(facturas),
        total_glosas=sum(f.glosas for f in facturas.values()),
        total_calidad=sum(f.calidad for f in facturas.values()),
        excel_archivo=contenido,
        solo_factura=solo,
    )
    db.add(lote)
    db.flush()

    for factura, info in sorted(facturas.items()):
        db.add(
            FacturaLoteRecord(
                lote_id=lote.id,
                factura=factura,
                grupos=info.grupos,
                glosas=info.glosas,
                calidad=info.calidad,
                requiere_soporte=1 if info.requiere_soporte else 0,
                estado=FACTURA_LOTE_ESTADO_PENDIENTE,
            )
        )
    db.add(TareaLoteRecord(lote_id=lote.id, tipo=perfil.tarea))
    db.commit()
    db.refresh(lote)
    logger.info(
        f"Lote {lote.id} creado por {creado_por}: {pagador} '{nombre_archivo}' "
        f"({lote.total_facturas} facturas, {lote.total_glosas} glosas)."
    )
    return lote


def reclamar_tarea(db: Session, agente: str, acepta_piloto: bool = False) -> TareaLoteRecord | None:
    """Entrega la tarea pendiente más antigua al agente, o None si no hay.

    El claim es un UPDATE condicionado por estado==PENDIENTE: si dos
    agentes piden a la vez, solo uno ve rowcount=1 y el otro reintenta
    con la siguiente (en la práctica hay un solo agente, pero el guard
    evita corridas dobles del mismo lote).

    Un agente abierto antes de que existiera el piloto no sabe leer
    `solo_factura`: si se le entregara un piloto, subiría TODAS las facturas.
    Por eso solo recibe pilotos el agente que dice entenderlos.
    """
    while True:
        consulta = db.query(TareaLoteRecord).filter(
            TareaLoteRecord.estado == TAREA_ESTADO_PENDIENTE
        )
        if not acepta_piloto:
            consulta = consulta.join(LoteRecord, LoteRecord.id == TareaLoteRecord.lote_id).filter(
                LoteRecord.solo_factura.is_(None)
            )
        tarea = consulta.order_by(TareaLoteRecord.id).first()
        if tarea is None:
            return None
        filas = (
            db.query(TareaLoteRecord)
            .filter(
                TareaLoteRecord.id == tarea.id,
                TareaLoteRecord.estado == TAREA_ESTADO_PENDIENTE,
            )
            .update(
                {
                    "estado": TAREA_ESTADO_RECLAMADA,
                    "agente": agente,
                    "reclamada_en": datetime.now(timezone.utc),
                }
            )
        )
        if filas:
            db.query(LoteRecord).filter(LoteRecord.id == tarea.lote_id).update(
                {"estado": LOTE_ESTADO_EN_PROCESO}
            )
            db.commit()
            db.refresh(tarea)
            return tarea
        db.rollback()


def aplicar_resultados(db: Session, lote_id: int, resultados: list[dict]) -> int:
    """Actualiza el estado por factura con lo que reportó el agente.

    Cada resultado es una fila del CSV del bot: {factura, estado, detalle}.
    Facturas desconocidas (p. ej. residuales que el bot encontró en el
    portal pero no estaban en el Excel) se agregan al lote para que la UI
    las muestre en vez de perderlas. Devuelve cuántas filas aplicó.
    """
    aplicadas = 0
    for r in resultados:
        factura = str(r.get("factura", "")).strip()
        estado = str(r.get("estado", "")).strip()
        if not factura or not estado:
            continue
        fila = (
            db.query(FacturaLoteRecord)
            .filter(
                FacturaLoteRecord.lote_id == lote_id,
                FacturaLoteRecord.factura == factura,
            )
            .first()
        )
        if fila is None:
            fila = FacturaLoteRecord(lote_id=lote_id, factura=factura)
            db.add(fila)
        fila.estado = estado
        fila.detalle = str(r.get("detalle", "") or "") or None
        aplicadas += 1
    return aplicadas


def completar_tarea(
    db: Session,
    tarea: TareaLoteRecord,
    *,
    exito: bool,
    resultados: list[dict],
    error: str | None = None,
) -> LoteRecord:
    """Cierra la tarea, aplica los resultados y calcula el estado del lote."""
    aplicar_resultados(db, tarea.lote_id, resultados)
    tarea.estado = TAREA_ESTADO_COMPLETADA if exito else TAREA_ESTADO_ERROR
    tarea.terminada_en = datetime.now(timezone.utc)
    tarea.error = error

    lote = db.query(LoteRecord).filter(LoteRecord.id == tarea.lote_id).first()
    facturas = db.query(FacturaLoteRecord).filter(FacturaLoteRecord.lote_id == tarea.lote_id).all()
    conteo: dict[str, int] = {}
    for f in facturas:
        conteo[f.estado] = conteo.get(f.estado, 0) + 1
    pendientes = sum(n for estado, n in conteo.items() if estado not in FACTURA_LOTE_ESTADOS_EXITO)
    if not exito:
        lote.estado = LOTE_ESTADO_ERROR
    elif pendientes:
        lote.estado = LOTE_ESTADO_COMPLETADO_CON_PENDIENTES
    else:
        lote.estado = LOTE_ESTADO_COMPLETADO
    resumen = {"estados": conteo, "pendientes": pendientes}
    lote.resumen = json.dumps(resumen, ensure_ascii=False)
    tarea.resultado = json.dumps(
        {"filas_reportadas": len(resultados), **resumen}, ensure_ascii=False
    )
    db.commit()
    db.refresh(lote)
    logger.info(
        f"Lote {lote.id} → {lote.estado} "
        f"({len(resultados)} filas del agente, {pendientes} pendientes)."
    )
    return lote
