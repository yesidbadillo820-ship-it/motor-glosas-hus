"""Lo que pasó desde la última visita de la persona (12-11-2026).

Es el aviso que sale abajo a la derecha al abrir la página. Prueba y error de
«Analizar glosa», punto 12 (`bitacora/2026-11-11_1734_…`):

- **Se caía.** Restaba la fecha de vencimiento guardada (sin zona horaria)
  de la hora de ahora (con zona): el motor contestaba con error justo cuando
  la persona tenía algo por vencer, que es cuando el aviso hace falta. La
  pantalla no decía nada: el aviso simplemente no salía.
- **Contaba con una regla propia:** la fecha de vencimiento guardada contra
  «las próximas 24 horas», y solo en tres estados. Vencimientos, la bandeja e
  Inicio cuentan días hábiles con el plazo vivo (PN-24: 15 días hábiles para
  contestar, críticas a 3). Ahora pide esa misma cuenta
  (`bandeja_glosas.abiertas_y_plazos`).
- **Buscaba «las mías» comparando el nombre del gestor con el correo.** Ahora
  usa la regla de «Mis glosas» (`bandeja_glosas._filtro_de_quien`).

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.tz import a_utc, ahora_utc
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

ACCIONES_DE_ASIGNAR = ("ASIGNAR", "BULK_ASIGNAR", "AUTO_ASIGNAR")
#: Cuántos renglones de detalle viajan a la pantalla, como mucho.
TOPE_DE_DETALLE = 10


def _desde_cuando(desde: Optional[str], ahora: datetime) -> datetime:
    """La última visita que manda la página; sin ella o mal escrita, 24 horas."""
    if desde:
        try:
            visita = a_utc(datetime.fromisoformat(str(desde).strip().replace("Z", "+00:00")))
            if visita is not None and visita <= ahora:
                # En hora universal: la base guarda las fechas así, sin zona.
                return visita.astimezone(timezone.utc)
        except (ValueError, TypeError):
            pass  # adorno: sin la última visita, o mal escrita, se cuentan las últimas 24 horas
    return ahora - timedelta(hours=24)


def _iso(momento: Any) -> Optional[str]:
    momento = a_utc(momento) if isinstance(momento, datetime) else None
    return momento.isoformat() if momento else None


def resumen(db: Session, usuario: UsuarioRecord, desde: Optional[str] = None) -> dict:
    """Asignaciones nuevas, decisiones de las entidades y lo que corre contra
    el reloj, de las glosas de la persona. Solo lee."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas
    from app.services.vencimiento_dinamico import umbral_critico

    ahora = ahora_utc()
    visita = _desde_cuando(desde, ahora)
    correo = (usuario.email or "").strip().lower()

    asignaciones: list[AuditLogRecord] = []
    if correo:
        asignaciones = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.timestamp > visita)
            .filter(AuditLogRecord.accion.in_(ACCIONES_DE_ASIGNAR))
            .filter(AuditLogRecord.valor_nuevo.ilike(f"%{correo}%"))
            .order_by(AuditLogRecord.timestamp.desc())
            .limit(50)
            .all()
        )

    # El rol de consulta no tiene glosas a su nombre: no hay «mías» que contar.
    decisiones: list[GlosaRecord] = []
    plazos = {"por_vencer": 0, "vencidas": 0, "umbral_dias": umbral_critico()}
    if usuario.rol != "VIEWER":
        mias = (
            db.query(GlosaRecord)
            .filter(_NO_OCULTA_POR_DUPLICADA)
            .filter(bandeja_glosas._filtro_de_quien(db, usuario))
        )
        decisiones = (
            mias.filter(GlosaRecord.fecha_decision_eps.isnot(None))
            .filter(GlosaRecord.fecha_decision_eps > visita)
            .order_by(GlosaRecord.fecha_decision_eps.desc())
            .limit(30)
            .all()
        )
        plazos = bandeja_glosas.abiertas_y_plazos(mias)

    vencidas, criticas = int(plazos["vencidas"]), int(plazos["por_vencer"])
    if vencidas:
        severidad = "critica"
    elif criticas:
        severidad = "alta"
    elif asignaciones or decisiones:
        severidad = "info"
    else:
        severidad = "ok"

    return {
        "desde": visita.isoformat(),
        "hasta": ahora.isoformat(),
        "severidad": severidad,
        "umbral_dias": int(plazos["umbral_dias"]),
        "totales": {
            "nuevas_asignaciones": len(asignaciones),
            "decisiones_eps": len(decisiones),
            "criticas": criticas,
            "vencidas": vencidas,
        },
        "nuevas_asignaciones": [
            {
                "registro_id": a.registro_id,
                "timestamp": _iso(a.timestamp),
                "asignado_por": (a.usuario_email or "").split("@")[0],
                "accion": a.accion,
            }
            for a in asignaciones[:TOPE_DE_DETALLE]
        ],
        "decisiones_eps": [
            {
                "id": g.id,
                "factura": g.factura,
                "eps": g.eps,
                "decision": g.decision_eps,
                "fecha": _iso(g.fecha_decision_eps),
                "valor_recuperado": float(g.valor_recuperado or 0),
                "valor_objetado": float(g.valor_objetado or 0),
            }
            for g in decisiones[:TOPE_DE_DETALLE]
        ],
    }
