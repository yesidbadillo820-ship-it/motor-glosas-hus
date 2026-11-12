"""Retro-aplicación batch del detector de texto fijo (Ronda 22).

Después de desplegar Ronda 21, hay un backlog de glosas pre-existentes
que caen en RATIFICADA o EXTEMPORÁNEA pero no tienen dictamen pre-rellenado
(porque el detector aún no existía cuando entraron). Este módulo recorre
la BD una sola vez y aplica el detector a todas las candidatas.

Modo dry_run (default True):
  Solo reporta qué glosas SERÍAN afectadas sin mutar nada. Útil para que
  el coordinador revise antes de apretar el gatillo.

Modo ejecución (dry_run=False):
  Aplica el detector y persiste los cambios. Respeta la regla idempotente
  de aplicar_texto_fijo_si_corresponde:
    - No sobreescribe dictamen IA válido
    - No reescribe texto fijo del mismo tipo

La función es segura de correr múltiples veces.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from app.core.tz import ahora_utc

from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.models.db import AuditLogRecord, GlosaRecord
from app.services.texto_fijo_detector import (
    aplicar_texto_fijo_si_corresponde,
    clasificar_texto_fijo,
    lo_que_haria,
    motivo_para_no_tocarla,
)

#: Lo que queda anotado en el registro de actividad, un renglón por glosa.
ACCION_DEL_LOTE = "TEXTO_FIJO_LOTE"


def anotar_en_el_registro(
    db: Session, glosa_id: int, *, quien: str, rol: str, campo: str, antes, despues, detalle: str
) -> None:
    """Un renglón del registro de actividad por cada glosa que cambia el lote.

    12-11-2026: «Preparar el día» cambió 333 glosas en la copia de prueba y no
    dejó ninguno. Va en la misma transacción del lote: o queda todo, o nada."""
    db.add(
        AuditLogRecord(
            usuario_email=(quien or "motor")[:200],
            usuario_rol=(rol or "MOTOR")[:50],
            accion=ACCION_DEL_LOTE,
            tabla="glosas",
            registro_id=glosa_id,
            campo=campo,
            valor_anterior=str(antes)[:500] if antes else None,
            valor_nuevo=str(despues)[:500] if despues else None,
            detalle=detalle[:500],
        )
    )


def retro_aplicar(
    db: Session,
    dry_run: bool = True,
    limite: Optional[int] = None,
    ventana_dias: int = 365,
    quien: str = "",
    rol: str = "",
) -> dict:
    """Recorre glosas candidatas y aplica texto fijo donde corresponda.

    Candidatas:
      - creadas dentro de la ventana_dias
      - sin dictamen, O con dictamen pero sin modelo_ia 'texto_fijo'
        (potenciales candidatas a reescritura si ahora aplica RATIFICADA)
      - estado no RESUELTA ni ARCHIVADA

    Retorna stats con contadores por tipo y lista de IDs afectados
    (limitada a 200 para no saturar el response).

    12-11-2026: `se_aplicaria*` dice a cuántas se les pondría de verdad (sin
    las que ya lo tienen, las que tienen un escrito de la IA o de una persona
    y las que ya no se contestan). `cerradas_que_no_se_tocan` cuenta las
    levantadas, aceptadas, anuladas, duplicadas ocultas o ya radicadas que
    antes sí se contestaban. Cada glosa que cambia deja su renglón en el
    registro de actividad, a nombre de `quien`.
    """
    desde = ahora_utc() - timedelta(days=max(1, int(ventana_dias)))

    q = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.creado_en >= desde)
        .filter(~GlosaRecord.estado.in_(["RESUELTA", "ARCHIVADA", "CERRADA"]))
    )
    if limite:
        q = q.limit(int(limite))
    candidatas = q.all()

    stats = {
        "dry_run": bool(dry_run),
        "total_analizadas": len(candidatas),
        "aplicarian_ratificada": 0,
        "aplicarian_extemporanea": 0,
        "se_aplicaria": 0,
        "se_aplicaria_ratificada": 0,
        "se_aplicaria_extemporanea": 0,
        "cerradas_que_no_se_tocan": 0,
        "no_aplican": 0,
        "skip_por_idempotencia": 0,
        "aplicadas": 0,
        "errores": 0,
        "ejemplos_ratificada": [],
        "ejemplos_extemporanea": [],
    }

    for g in candidatas:
        try:
            clase = clasificar_texto_fijo(g)
            if clase is None:
                stats["no_aplican"] += 1
                continue

            tipo = clase["tipo"]
            if tipo == "RATIFICADA":
                stats["aplicarian_ratificada"] += 1
                if len(stats["ejemplos_ratificada"]) < 50:
                    stats["ejemplos_ratificada"].append(
                        {
                            "glosa_id": g.id,
                            "eps": g.eps,
                            "codigo": g.codigo_glosa,
                        }
                    )
            elif tipo == "EXTEMPORANEA":
                stats["aplicarian_extemporanea"] += 1
                if len(stats["ejemplos_extemporanea"]) < 50:
                    stats["ejemplos_extemporanea"].append(
                        {
                            "glosa_id": g.id,
                            "eps": g.eps,
                            "codigo": g.codigo_glosa,
                            "dias": clase.get("dias_extemporaneidad"),
                        }
                    )

            if lo_que_haria(g) is None:
                if motivo_para_no_tocarla(g):
                    stats["cerradas_que_no_se_tocan"] += 1
                elif not dry_run:
                    # Idempotente (ya tenía dictamen IA o mismo tipo)
                    stats["skip_por_idempotencia"] += 1
                continue
            stats["se_aplicaria"] += 1
            stats[
                "se_aplicaria_ratificada" if tipo == "RATIFICADA" else "se_aplicaria_extemporanea"
            ] += 1

            if dry_run:
                continue

            # Ejecución real
            antes = f"{g.estado or '—'} · {g.codigo_respuesta or 'sin código'}"
            r = aplicar_texto_fijo_si_corresponde(g)
            if r is None:
                stats["skip_por_idempotencia"] += 1
            else:
                stats["aplicadas"] += 1
                anotar_en_el_registro(
                    db,
                    g.id,
                    quien=quien,
                    rol=rol,
                    campo="dictamen",
                    antes=antes,
                    despues=f"{g.estado or '—'} · {g.codigo_respuesta or 'sin código'}",
                    detalle=f"Texto fijo de {tipo.lower()} puesto en lote",
                )
        except Exception as e:
            stats["errores"] += 1
            logger.warning(f"[TEXTO-FIJO-BATCH] Glosa {g.id} falló: {e}")
            if not dry_run:
                db.rollback()

    if not dry_run:
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            stats["errores"] += 1
            logger.error(f"[TEXTO-FIJO-BATCH] commit final falló: {e}")

    stats["timestamp"] = ahora_utc().isoformat()
    return stats
