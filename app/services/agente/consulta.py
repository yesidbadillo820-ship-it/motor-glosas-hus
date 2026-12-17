"""Ver un trabajo del agente después de que corrió: su estado, su resultado, sus pasos y
su evidencia (17-12-2026, Fase 1 del agente; sección 16 del prompt maestro:
`GET /agente/trabajos/{id}` y `GET /agente/trabajos/{id}/evidencias`).

La respuesta de «preparar» vive en la memoria del motor (`por_detras`) y se pierde con un
reinicio; el trabajo queda en la base. Aquí se lee, sin datos de pacientes: lo que se
guardó ya salió saneado (`orquestador._resumen`, `evidencia.Registro`, `ejecutor`).

Lo ve quien puede ver la glosa (`bandeja_glosas.es_de_quien`: su gestor y coordinación).
"""

from __future__ import annotations

import json
from typing import Any, Optional

from app.models.db import AgenteEvidenciaRecord, AgentePasoRecord, AgenteTrabajoRecord


class TrabajoNoEncontrado(LookupError):
    """No hay un trabajo con ese número."""


class SinPermiso(PermissionError):
    """El trabajo es de una glosa que no es de quien pregunta."""


def _json(texto: Optional[str], vacio: Any) -> Any:
    if not texto:
        return vacio
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return vacio


def _fecha(valor) -> Optional[str]:
    return valor.isoformat() if valor is not None else None


def _trabajo_visible(db, usuario, trabajo_id: int) -> AgenteTrabajoRecord:
    from app.services import bandeja_glosas

    trabajo = db.get(AgenteTrabajoRecord, trabajo_id)
    if trabajo is None:
        raise TrabajoNoEncontrado(trabajo_id)
    if not bandeja_glosas.es_de_quien(db, usuario, trabajo.glosa_id):
        raise SinPermiso(trabajo_id)
    return trabajo


def ver_trabajo(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """El trabajo: estado, resultado resumido, cómo pasó de estado en estado y sus pasos."""
    trabajo = _trabajo_visible(db, usuario, trabajo_id)
    pasos = (
        db.query(AgentePasoRecord)
        .filter(AgentePasoRecord.trabajo_id == trabajo.id)
        .order_by(AgentePasoRecord.orden, AgentePasoRecord.id)
        .all()
    )
    evidencias = (
        db.query(AgenteEvidenciaRecord.id)
        .filter(AgenteEvidenciaRecord.trabajo_id == trabajo.id)
        .count()
    )
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": trabajo.glosa_id,
        "estado": trabajo.estado,
        "activo": bool(trabajo.activo),
        "modo": trabajo.modo,
        "iniciado_en": _fecha(trabajo.iniciado_en),
        "terminado_en": _fecha(trabajo.terminado_en),
        "confianza": trabajo.confianza,
        "riesgo": trabajo.riesgo,
        "error_codigo": trabajo.error_codigo,
        "error_mensaje": trabajo.error_mensaje,
        "resultado": _json(trabajo.resultado_json, {}),
        "transiciones": _json(trabajo.plan_json, {}).get("pasos", []),
        "pasos": [
            {
                "orden": p.orden,
                "herramienta": p.herramienta,
                "estado": p.estado,
                "duracion_ms": p.duracion_ms,
                "resumen": _json(p.resultado_resumen, {}),
                "error_codigo": p.error_codigo,
                "error_mensaje": p.error_mensaje,
            }
            for p in pasos
        ],
        "evidencias": evidencias,
    }


def evidencias_del_trabajo(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """La evidencia del trabajo, en el orden en que se encontró."""
    trabajo = _trabajo_visible(db, usuario, trabajo_id)
    filas = (
        db.query(AgenteEvidenciaRecord)
        .filter(AgenteEvidenciaRecord.trabajo_id == trabajo.id)
        .order_by(AgenteEvidenciaRecord.id)
        .all()
    )
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": trabajo.glosa_id,
        "evidencias": [
            {
                "id": e.id,
                "tipo": e.tipo,
                "fuente": e.fuente,
                "referencia": e.referencia,
                "pagina": e.pagina,
                "articulo": e.articulo,
                "cita_textual": e.cita_textual,
                "afirmacion_que_sustenta": e.afirmacion_que_sustenta,
                "vigente_hasta": e.vigente_hasta.isoformat() if e.vigente_hasta else None,
                "verificada": bool(e.verificada),
            }
            for e in filas
        ],
    }
