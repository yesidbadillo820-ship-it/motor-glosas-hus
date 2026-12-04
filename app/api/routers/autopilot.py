"""Router del autopilot de recomendación (Ronda 18).

Expone el servicio `autopilot_service` al frontend:

  GET /autopilot/glosa/{id}
    → evalúa UNA glosa específica y devuelve estado + confianza + razones

  GET /autopilot/bandeja?auditor_email=...
    → evalúa la bandeja (PENDIENTE) del auditor actual (o de otro si es
      coordinador/super_admin). Devuelve conteo por estado + lista completa.

  GET /autopilot/mi-bandeja
    → atajo: fuerza el auditor_email al usuario autenticado.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual, get_coordinador_o_admin, get_auditor_o_superior
from app.database import get_db
from app.models.db import GlosaRecord, UsuarioRecord, ROL_COORDINADOR, ROL_SUPER_ADMIN
from pydantic import BaseModel, Field

from app.services.autopilot_service import (
    evaluar_bandeja,
    evaluar_glosa_autopilot,
)


class BatchAprobarBody(BaseModel):
    """Ronda 34: payload para aprobar en lote glosas LISTA_ENVIAR."""

    ids: list[int] = Field(..., description="IDs de glosas a marcar respondidas")
    confianza_minima: float = Field(0.85, ge=0.0, le=1.0)
    dry_run: bool = False


class BitacoraDecisionDTO(BaseModel):
    """Una fila de la bitácora inmutable del Auto-Pilot (hotfix 03-09-2026:
    incluye `modelo_utilizado` para la trazabilidad del fallback de modelos —
    si el dictamen decidido lo produjo Anthropic o el fallback de Groq)."""

    id: int
    creado_en: Optional[str] = None
    glosa_id: Optional[int] = None
    decision: str = ""
    regla_aplicada: str = ""
    confianza: Optional[float] = None
    riesgo: str = ""
    soportes_analizados: list[str] = Field(default_factory=list)
    actor: str = ""
    modelo_utilizado: str = ""


class BitacoraRespuestaDTO(BaseModel):
    total: int
    decisiones: list[BitacoraDecisionDTO]


from app.services.texto_fijo_detector import (
    aplicar_texto_fijo_si_corresponde,
    clasificar_texto_fijo,
)
from app.services.texto_fijo_batch import retro_aplicar
from app.services.metricas_autopilot import metricas_autopilot

router = APIRouter(prefix="/autopilot", tags=["autopilot"])


@router.get("/glosa/{glosa_id}")
def evaluar_glosa(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Glosa no encontrada")
    # Auditores solo pueden evaluar sus propias glosas
    if current_user.rol not in (ROL_COORDINADOR, ROL_SUPER_ADMIN):
        if g.auditor_email and g.auditor_email != current_user.email:
            raise HTTPException(
                status_code=403,
                detail="Solo podés evaluar glosas asignadas a vos.",
            )
    res = evaluar_glosa_autopilot(db, g)
    # Ronda 40 fix: incluir workflow_state/estado actuales para que el frontend
    # sepa si la glosa ya está cerrada y no muestre el botón one-click.
    wf_actual = (getattr(g, "workflow_state", "") or "").upper()
    estado_actual = (getattr(g, "estado", "") or "").upper()
    ya_cerrada = wf_actual in ("RESPONDIDA", "CONCILIADA", "LEVANTADA") or estado_actual in (
        "RESPONDIDA",
        "CONCILIADA",
        "LEVANTADA",
    )
    # 30-11-2026 (HUS0000570465): con el escrito corregido a mano y LISTO, la confianza
    # de arriba ya no bloquea «Marcar respondida» en «Analizar glosa». Si no se puede
    # mirar, queda en False: el candado sigue como estaba (no se abre por un error).
    try:
        from app.services.respuesta_del_concepto import corregido_a_mano_y_listo

        a_mano = corregido_a_mano_y_listo(db, g)
    except Exception as e:  # noqa: BLE001
        from app.core.logging_utils import logger

        logger.warning(f"[AUTOPILOT] GL-{glosa_id}: no se pudo mirar si se corrigió a mano: {e}")
        a_mano = False
    # 02-12-2026 (HUS0000577354): el texto fijo del motor tampoco depende de esa
    # confianza, y en la glosa del libro se miran los escritos de sus conceptos. Si no
    # se puede mirar, False: el candado sigue como estaba.
    try:
        from app.services.respuesta_del_concepto import listo_sin_la_ia

        sin_la_ia = listo_sin_la_ia(db, g)
    except Exception as e:  # noqa: BLE001
        from app.core.logging_utils import logger

        logger.warning(f"[AUTOPILOT] GL-{glosa_id}: no se pudo mirar si es texto fijo: {e}")
        sin_la_ia = False
    return {
        "glosa_id": glosa_id,
        "estado_autopilot": res.estado,
        "confianza": res.confianza,
        "razones_a_favor": res.razones_a_favor,
        "razones_en_contra": res.razones_en_contra,
        "acciones_sugeridas": res.acciones_sugeridas,
        "detalle": res.detalle,
        "workflow_state": wf_actual,
        "estado": estado_actual,
        "ya_cerrada": ya_cerrada,
        "corregido_a_mano_y_listo": a_mano,
        "listo_sin_la_ia": sin_la_ia,
    }


@router.get("/bandeja")
def bandeja(
    auditor_email: Optional[str] = Query(None),
    limite: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Solo coordinador/super_admin puede mirar bandejas ajenas."""
    return evaluar_bandeja(db, auditor_email=auditor_email, limite=limite)


@router.get("/mi-bandeja")
def mi_bandeja(
    limite: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    return evaluar_bandeja(db, auditor_email=current_user.email, limite=limite)


@router.get("/texto-fijo/{glosa_id}")
def previsualizar_texto_fijo(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Muestra qué texto fijo aplicaría (Ronda 21). No muta la BD."""
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Glosa no encontrada")
    clase = clasificar_texto_fijo(g)
    if clase is None:
        return {
            "glosa_id": glosa_id,
            "aplica": False,
            "mensaje": "La glosa no es RATIFICADA ni EXTEMPORÁNEA — requiere análisis IA.",
        }
    return {"glosa_id": glosa_id, "aplica": True, **clase}


def _marcar_respondidas_las_de_texto_fijo(
    db: Session, *, quien: str, rol: str, ensayo: bool
) -> list[int]:
    """Pasa a RESPONDIDA las glosas que ya tienen el texto fijo puesto y seguían
    como pendientes en el flujo. Devuelve las que cambió (o cambiaría).

    12-11-2026 (prueba y error de «Analizar glosa»):
    - no toca las que ya no se contestan (levantada, aceptada, anulada,
      duplicada oculta, ya radicada): antes las devolvía a «respondida»;
    - no anota «fecha de decisión de la entidad»: ponía la fecha del clic, y
      contestar una glosa no es una decisión de la entidad;
    - deja un renglón por glosa en el registro de actividad.
    No hace el commit: lo hace quien la llama."""
    from app.services.texto_fijo_batch import anotar_en_el_registro
    from app.services.texto_fijo_detector import motivo_para_no_tocarla

    candidatas = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.modelo_ia.ilike("%texto_fijo%"))
        .filter(~GlosaRecord.workflow_state.in_(["RESPONDIDA", "CONCILIADA", "LEVANTADA"]))
        .all()
    )
    cambiadas: list[int] = []
    for g in candidatas:
        if motivo_para_no_tocarla(g):
            continue
        cambiadas.append(g.id)
        if ensayo:
            continue
        antes = g.workflow_state
        g.workflow_state = "RESPONDIDA"
        if not (g.nota_workflow or "").strip():
            m = (g.modelo_ia or "").lower()
            tipo = (
                "RATIFICADA"
                if "ratificada" in m
                else ("EXTEMPORANEA" if "extemporanea" in m else "")
            )
            g.nota_workflow = f"Respondida automáticamente: texto fijo {tipo}".strip()
        anotar_en_el_registro(
            db,
            g.id,
            quien=quien,
            rol=rol,
            campo="workflow_state",
            antes=antes,
            despues="RESPONDIDA",
            detalle="Ya tenía el texto fijo: se marcó respondida en lote",
        )
    return cambiadas


@router.post("/preparar-dia")
def preparar_dia(
    ensayo: bool = Query(
        False, description="Si True, dice a cuántas se lo haría y no cambia nada."
    ),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Ronda 37: master action que corre toda la higiene matinal en un
    solo click. Ideal para el coordinador apenas abre el sistema.

    Ejecuta en orden:
      1. Aplicar texto fijo a todas las glosas RATIFICADAS/EXTEMPORÁNEAS
         sin dictamen (Ronda 22).
      2. Marcar RESPONDIDAS las que ya tienen texto fijo pero seguían
         en workflow pendiente (Ronda 34 hotfix).
      3. Contabilizar el impacto total.

    Idempotente. Seguro correrlo muchas veces al día.

    12-11-2026: con `ensayo=true` solo cuenta (la pantalla lo muestra antes de
    pedir la confirmación). El texto fijo sale con la misma regla de
    «Analizar» (días hábiles con festivos, RE9502 en la extemporánea, las dos
    fechas en el escrito), no toca glosas que ya no se contestan y cada cambio
    queda en el registro de actividad a nombre de quien pulsó.
    """
    from datetime import datetime, timezone as _tz
    from app.services.texto_fijo_batch import retro_aplicar

    quien, rol = current_user.email, current_user.rol

    # Paso 1: aplicar texto fijo al backlog
    stats_aplicar = retro_aplicar(db, dry_run=ensayo, ventana_dias=365, quien=quien, rol=rol)

    # Paso 2: marcar respondidas las que tienen texto fijo pero están pendientes
    try:
        marcadas = _marcar_respondidas_las_de_texto_fijo(db, quien=quien, rol=rol, ensayo=ensayo)
        if not ensayo:
            db.commit()
    except Exception as e:
        db.rollback()
        return {
            "error": str(e)[:200],
            "aplicar_texto_fijo": stats_aplicar,
            "marcadas_respondidas": 0,
        }
    marcadas_respondidas = len(marcadas)
    se_aplica = stats_aplicar.get("se_aplicaria" if ensayo else "aplicadas", 0)

    return {
        "ok": True,
        "ensayo": bool(ensayo),
        "timestamp": datetime.now(_tz.utc).isoformat(),
        "aplicar_texto_fijo": {
            "total_analizadas": stats_aplicar.get("total_analizadas", 0),
            "aplicadas": se_aplica,
            "ratificadas": stats_aplicar.get("se_aplicaria_ratificada", 0),
            "extemporaneas": stats_aplicar.get("se_aplicaria_extemporanea", 0),
            "ratificadas_detectadas": stats_aplicar.get("aplicarian_ratificada", 0),
            "extemporaneas_detectadas": stats_aplicar.get("aplicarian_extemporanea", 0),
            "skip_por_idempotencia": stats_aplicar.get("skip_por_idempotencia", 0),
            "cerradas_que_no_se_tocan": stats_aplicar.get("cerradas_que_no_se_tocan", 0),
        },
        "marcadas_respondidas": marcadas_respondidas,
        "resumen_humano": (
            (
                f"Se le pondría el texto fijo a {se_aplica} glosa(s) y se marcarían "
                f"respondidas {marcadas_respondidas} que ya lo tienen. No se cambió nada."
            )
            if ensayo
            else (
                f"Se aplicó texto fijo a {se_aplica} glosa(s). "
                f"Se marcaron como RESPONDIDAS {marcadas_respondidas} que ya tenían el texto. "
                f"Cada cambio quedó en el registro de actividad."
            )
        ),
    }


@router.post("/texto-fijo/marcar-respondidas")
def marcar_respondidas_texto_fijo(
    dry_run: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Hotfix Ronda 34: barre TODAS las glosas que tienen dictamen texto fijo
    aplicado (RATIFICADA o EXTEMPORÁNEA) pero aún están en workflow pendiente,
    y las mueve a RESPONDIDA. Es lo que permite que los casos mecánicos salgan
    de 'Pendientes' sin que el auditor haga click.

    Idempotente — corrida múltiples veces no duplica nada.
    """
    stats = {
        "dry_run": bool(dry_run),
        "total_candidatas": 0,
        "marcadas": 0,
        "errores": 0,
        "ids": [],
    }
    try:
        ids = _marcar_respondidas_las_de_texto_fijo(
            db, quien=current_user.email, rol=current_user.rol, ensayo=dry_run
        )
        stats["total_candidatas"] = len(ids)
        stats["ids"] = ids[:200] if dry_run else ids
        if not dry_run:
            db.commit()
            stats["marcadas"] = len(ids)
    except Exception as e:
        db.rollback()
        return {"error": str(e)[:200], **stats}
    return stats


@router.post("/batch-aprobar")
def batch_aprobar(
    body: BatchAprobarBody,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Aprueba en lote las glosas LISTA_ENVIAR con alta confianza (Ronda 34).

    Revalida cada glosa contra el autopilot. Solo marca RESPONDIDA si:
      - estado_autopilot == 'LISTA_ENVIAR'
      - confianza >= confianza_minima
      - el usuario es dueño de la glosa (o coordinador/super_admin)

    dry_run=True solo reporta qué se HARÍA sin mutar.
    Devuelve estadísticas por id.
    """
    from datetime import datetime, timezone

    resultados = []
    aprobadas = 0
    saltadas = 0
    errores = 0
    es_coord = current_user.rol in (ROL_COORDINADOR, ROL_SUPER_ADMIN)

    for gid in body.ids[:200]:  # safety cap
        g = db.query(GlosaRecord).filter(GlosaRecord.id == gid).first()
        if not g:
            resultados.append({"id": gid, "accion": "no_encontrada"})
            errores += 1
            continue
        if not es_coord and g.auditor_email and g.auditor_email != current_user.email:
            resultados.append({"id": gid, "accion": "sin_permiso"})
            saltadas += 1
            continue
        try:
            res = evaluar_glosa_autopilot(db, g)
        except Exception as e:
            resultados.append({"id": gid, "accion": "error_evaluando", "error": str(e)[:100]})
            errores += 1
            continue

        if res.estado != "LISTA_ENVIAR" or res.confianza < body.confianza_minima:
            resultados.append(
                {
                    "id": gid,
                    "accion": "saltada",
                    "estado_autopilot": res.estado,
                    "confianza": res.confianza,
                }
            )
            saltadas += 1
            continue

        if body.dry_run:
            resultados.append(
                {
                    "id": gid,
                    "accion": "aprobaria",
                    "confianza": res.confianza,
                }
            )
            aprobadas += 1
            continue

        try:
            g.estado = "RESPONDIDA"
            g.workflow_state = "RESPONDIDA"
            g.fecha_decision_eps = g.fecha_decision_eps or datetime.now(timezone.utc)
            g.nota_workflow = "Batch autopilot LISTA_ENVIAR"
            aprobadas += 1
            resultados.append(
                {
                    "id": gid,
                    "accion": "aprobada",
                    "confianza": res.confianza,
                }
            )
        except Exception as e:
            errores += 1
            resultados.append({"id": gid, "accion": "error_mutando", "error": str(e)[:100]})
            db.rollback()

    if not body.dry_run:
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            return {"error": str(e)[:200], "resultados": resultados}

    return {
        "dry_run": body.dry_run,
        "aprobadas": aprobadas,
        "saltadas": saltadas,
        "errores": errores,
        "confianza_minima": body.confianza_minima,
        "total_pedidas": len(body.ids),
        "resultados": resultados[:50],  # no saturar respuesta
    }


@router.get("/metricas")
def metricas(
    periodo: str = Query("hoy", pattern="^(hoy|semana|mes)$"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Impacto del autopilot (Ronda 32): cuántas glosas cerró la IA sola,
    cuánto ahorró en tokens/USD/horas. Sirve para demostrar valor del
    sistema en capacitaciones y comités."""
    return metricas_autopilot(db, periodo=periodo)


@router.post("/texto-fijo/batch")
def batch_texto_fijo(
    dry_run: bool = Query(True, description="Si True, solo reporta — no muta."),
    limite: Optional[int] = Query(None, ge=1, le=5000),
    ventana_dias: int = Query(365, ge=1, le=3650),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Retro-aplica el detector a todas las glosas candidatas (Ronda 22).

    Corre una sola vez después del deploy para limpiar el backlog. Es
    idempotente — corridas posteriores no duplican efectos. Recomendado
    correr primero con dry_run=true para revisar los conteos, y luego
    con dry_run=false para ejecutar.
    """
    return retro_aplicar(
        db,
        dry_run=dry_run,
        limite=limite,
        ventana_dias=ventana_dias,
        quien=current_user.email,
        rol=current_user.rol,
    )


@router.post("/texto-fijo/{glosa_id}/aplicar")
def aplicar_texto_fijo(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Aplica el texto fijo a la glosa (muta). Solo coordinador/super_admin."""
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Glosa no encontrada")
    clase = aplicar_texto_fijo_si_corresponde(g)
    if clase is None:
        return {
            "glosa_id": glosa_id,
            "aplicado": False,
            "mensaje": "No aplica texto fijo para esta glosa (o ya tiene dictamen IA).",
        }
    db.commit()
    return {"glosa_id": glosa_id, "aplicado": True, **clase}


# ══════════════════════════════════════════════════════════════════════════
#  ZERO-TOUCH GOBERNADO (V2, Pilar 2, 03-09-2026) — worker, borradores y
#  liberación humana. Las cuatro salvaguardas viven en auto_pilot_worker:
#  flag apagado por defecto, cuarentena PENDIENTE_APROBACION_HUMANA (la IA
#  jamás escribe RESPONDIDA), bitácora inmutable y reglas estrictas.
# ══════════════════════════════════════════════════════════════════════════


@router.post("/procesar", summary="Correr el worker Zero-Touch (gobernado por AUTO_PILOT_ENABLED)")
def procesar_zero_touch(
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Con el flag apagado (el defecto) devuelve `deshabilitado` sin tocar
    nada. Con el flag activo, evalúa y manda las candidatas a la bandeja de
    borradores — nunca a RESPONDIDA."""
    from app.services.auto_pilot_worker import procesar

    return procesar(db, limite=limite)


@router.get("/borradores", summary="Bandeja de Salida / Borradores del Auto-Pilot")
def borradores_auto_pilot(
    limite: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    from app.models.db import AutoPilotBitacoraRecord
    from app.services import vencimiento_dinamico
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    consulta = db.query(GlosaRecord).filter(GlosaRecord.workflow_state == ESTADO_CUARENTENA)
    # 23-11-2026 (PN-80): el gestor ve los borradores de lo suyo, con la regla de
    # «Las mías» de la Bandeja (PN-70). Antes los veía todos.
    if (getattr(current_user, "rol", "") or "") == "AUDITOR":
        from app.services.bandeja_glosas import _filtro_de_quien

        consulta = consulta.filter(_filtro_de_quien(db, current_user))
    filas = consulta.order_by(GlosaRecord.id.desc()).limit(limite).all()

    # Tablero Kanban (03-09-2026): cada tarjeta muestra la confianza, el
    # riesgo y el modelo que decidió — vienen de la ÚLTIMA fila CANDIDATA
    # de la bitácora, en una sola consulta (nada de N+1).
    ultima_candidata: dict[int, AutoPilotBitacoraRecord] = {}
    ids = [g.id for g in filas]
    if ids:
        for f in (
            db.query(AutoPilotBitacoraRecord)
            .filter(AutoPilotBitacoraRecord.glosa_id.in_(ids))
            .filter(AutoPilotBitacoraRecord.decision == "CANDIDATA")
            .order_by(AutoPilotBitacoraRecord.id.asc())
            .all()
        ):
            ultima_candidata[f.glosa_id] = f  # orden ascendente: la última gana

    def _dias(g) -> Optional[int]:
        try:
            return vencimiento_dinamico.dias_restantes_de(g)
        except Exception:
            return getattr(g, "dias_restantes", None)

    def _fila(g) -> dict:
        b = ultima_candidata.get(g.id)
        return {
            "glosa_id": g.id,
            "factura": g.factura,
            "eps": g.eps,
            "codigo_glosa": g.codigo_glosa,
            "valor_objetado": g.valor_objetado,
            "workflow_state": g.workflow_state,
            # Hotfix 03-09-2026: la nota distingue un borrador normal de
            # una glosa detenida por el cortacircuito OCR (ERROR_OCR).
            "nota_workflow": g.nota_workflow,
            "modelo_ia": g.modelo_ia,
            # Enriquecido para el Kanban (03-09-2026):
            "confianza": b.confianza if b else None,
            "riesgo": (b.riesgo or "") if b else "",
            "modelo_utilizado": (b.modelo_utilizado or "") if b else (g.modelo_ia or ""),
            "regla_aplicada": (b.regla_aplicada or "") if b else "",
            "dias_restantes": _dias(g),
        }

    return {"total": len(filas), "borradores": [_fila(g) for g in filas]}


def _solo_lo_suyo(db: Session, usuario: UsuarioRecord, glosa_id: int) -> None:
    """23-11-2026 (PN-80): el gestor libera o devuelve solo los borradores de lo
    suyo («Las mías», con su equipo, PN-70); coordinación y administración,
    cualquiera. La que no existe sigue con su 404."""
    from app.services.bandeja_glosas import es_de_quien

    if (getattr(usuario, "rol", "") or "") != "AUDITOR":
        return
    existe = db.query(GlosaRecord.id).filter(GlosaRecord.id == glosa_id).first()
    if existe and not es_de_quien(db, usuario, glosa_id):
        raise HTTPException(
            status_code=403,
            detail="Ese borrador es de otra persona: lo libera su gestor o coordinación.",
        )


@router.post("/liberar/{glosa_id}", summary="Clic humano afirmativo: liberar un borrador")
def liberar_borrador(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    from app.services.auto_pilot_worker import liberar

    _solo_lo_suyo(db, current_user, glosa_id)
    resultado = liberar(db, glosa_id, str(getattr(current_user, "email", "") or "humano"))
    if resultado["estado"] == "no_existe":
        raise HTTPException(status_code=404, detail="No existe una glosa con ese id.")
    if resultado["estado"] == "no_esta_en_borradores":
        raise HTTPException(
            status_code=409,
            detail=f"La glosa no está en borradores (estado: {resultado['workflow_state']}).",
        )
    if resultado["estado"] == "sin_escrito":
        raise HTTPException(
            status_code=409,
            detail=(
                "Esta glosa no tiene escrito (la detuvo el corte del OCR): no se puede "
                "liberar. Contéstela en Analizar o devuélvala a revisión."
            ),
        )
    return resultado


@router.post("/devolver/{glosa_id}", summary="Clic humano: devolver un borrador a revisión manual")
def devolver_borrador(
    glosa_id: int,
    motivo: str = Query("", max_length=300),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El botón carmesí del panel de decisión (03-09-2026): la glosa sale de
    la bandeja de borradores SIN radicarse — vuelve a RADICADA para revisión
    manual, con el motivo en la nota y la devolución en la bitácora."""
    from app.services.auto_pilot_worker import devolver

    _solo_lo_suyo(db, current_user, glosa_id)
    resultado = devolver(db, glosa_id, str(getattr(current_user, "email", "") or "humano"), motivo)
    if resultado["estado"] == "no_existe":
        raise HTTPException(status_code=404, detail="No existe una glosa con ese id.")
    if resultado["estado"] == "no_esta_en_borradores":
        raise HTTPException(
            status_code=409,
            detail=f"La glosa no está en borradores (estado: {resultado['workflow_state']}).",
        )
    return resultado


@router.get(
    "/bitacora",
    summary="Bitácora inmutable de decisiones del Auto-Pilot",
    response_model=BitacoraRespuestaDTO,
)
def bitacora_auto_pilot(
    glosa_id: Optional[int] = Query(None),
    limite: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    import json as _json

    from app.models.db import AutoPilotBitacoraRecord

    q = db.query(AutoPilotBitacoraRecord).order_by(AutoPilotBitacoraRecord.id.desc())
    if glosa_id is not None:
        q = q.filter(AutoPilotBitacoraRecord.glosa_id == glosa_id)
    filas = q.limit(limite).all()

    def _soportes(s):
        try:
            return _json.loads(s or "[]")
        except Exception:
            return []

    return BitacoraRespuestaDTO(
        total=len(filas),
        decisiones=[
            BitacoraDecisionDTO(
                id=f.id,
                creado_en=f.creado_en.isoformat() if f.creado_en else None,
                glosa_id=f.glosa_id,
                decision=f.decision or "",
                regla_aplicada=f.regla_aplicada or "",
                confianza=f.confianza,
                riesgo=f.riesgo or "",
                soportes_analizados=_soportes(f.soportes_analizados),
                actor=f.actor or "",
                modelo_utilizado=f.modelo_utilizado or "",
            )
            for f in filas
        ],
    )
