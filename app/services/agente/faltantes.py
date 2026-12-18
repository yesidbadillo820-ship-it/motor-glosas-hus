"""Contestar lo que faltaba y seguir (17-12-2026, Fase 3 del agente; secciones 7.6 y 16
del prompt maestro: `preguntar_al_usuario` y `POST /agente/trabajos/{id}/responder-faltantes`).

Cuando un trabajo termina esperando datos (sin soportes, sin escrito real, sin los datos
mínimos de la glosa), su resultado trae un cuestionario numerado. El auditor lo contesta
aquí: dice, pregunta por pregunta, si ya lo consiguió y deja una nota corta.

- El trabajo que esperaba pasa a OMITIDO («contestado»), con las respuestas guardadas.
- Se le quita la espera de 24 horas de «siguiente»: la glosa vuelve a estar disponible.
- Si se pide (lo normal), la glosa se vuelve a preparar enseguida, en un trabajo nuevo.

Las notas se guardan sin rutas del servidor y sin el nombre del paciente: si una lo
nombra, se guarda que la había pero no su texto.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.services.agente.estado import EstadoTrabajo, transicion
from app.services.agente.privacidad import nombra_al_paciente, sin_rutas


class NoEsperaDatos(ValueError):
    """El trabajo no está esperando datos: no hay nada que contestar."""


def _nota(texto: Any, paciente: str | None) -> str:
    limpio = sin_rutas(str(texto or "")).strip()[:300]
    if nombra_al_paciente(limpio, paciente):
        return "[la nota nombraba al paciente: no se guardó]"
    return limpio


async def responder(
    db,
    usuario,
    trabajo_id: int,
    respuestas: list[dict[str, Any]],
    *,
    volver_a_preparar: bool = True,
) -> dict[str, Any]:
    from app.models.db import GlosaRecord
    from app.services.agente import consulta, orquestador

    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    if trabajo.estado != EstadoTrabajo.ESPERANDO_DATOS.value:
        raise NoEsperaDatos(trabajo_id)
    glosa = db.get(GlosaRecord, trabajo.glosa_id)
    paciente = getattr(glosa, "paciente", None) if glosa is not None else None
    limpias = [
        {
            "n": int(r.get("n") or 0),
            "conseguido": bool(r.get("conseguido")),
            "nota": _nota(r.get("respuesta"), paciente),
        }
        for r in respuestas or []
    ][:50]
    try:
        resultado = json.loads(trabajo.resultado_json or "{}")
    except (TypeError, ValueError):
        resultado = {}
    resultado["respuestas_del_auditor"] = limpias
    resultado["contestado_por"] = (getattr(usuario, "email", None) or "")[:200]
    texto = json.dumps(resultado, ensure_ascii=False, default=str)
    trabajo.resultado_json = (
        texto if len(texto) <= 20000 else json.dumps({"recortado": True, "largo": len(texto)})
    )
    trabajo.estado = transicion(EstadoTrabajo.ESPERANDO_DATOS, EstadoTrabajo.OMITIDO).value
    # Contestado: la glosa vuelve a estar disponible para «siguiente» sin esperar.
    trabajo.error_codigo = None
    trabajo.actualizado_en = datetime.now(timezone.utc)
    db.commit()
    salida: dict[str, Any] = {
        "trabajo_id": trabajo_id,
        "glosa_id": trabajo.glosa_id,
        "estado": "contestado",
        "respuestas": len(limpias),
    }
    if volver_a_preparar:
        salida["nuevo"] = await orquestador.preparar_glosa(db, trabajo.glosa_id, usuario)
    return salida
