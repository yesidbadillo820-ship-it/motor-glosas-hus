"""Si el motor puede generar dictámenes hoy, y qué variables de IA le faltan (C3, 27-11-2026).

POR QUÉ. Sin ninguna clave de IA (ni Anthropic, ni Groq, ni Gemini, ni Claude por
Vertex), el motor arranca y todo se ve normal hasta que alguien oprime «Analizar» y el
análisis falla. El plan del fin de semana del 27-11-2026 (tarea C3) pide que lo diga:
`GET /health/detail` lleva lo de aquí, e Inicio muestra «Hoy el motor no puede generar
dictámenes: falta la clave de IA».

LA REGLA. Solo se mira si cada variable está. Lo que sale de aquí son NOMBRES de
variables (`ANTHROPIC_API_KEY`), nunca un valor ni un pedazo de él. El motor no pide,
no muestra y no guarda ninguna clave.
"""

from __future__ import annotations

import os

#: Las claves de IA que se nombran cuando faltan, en el orden en que se dicen.
CLAVES_DE_IA = (
    ("ANTHROPIC_API_KEY", "anthropic_api_key"),
    ("GROQ_API_KEY", "groq_api_key"),
    ("GEMINI_API_KEY", "gemini_api_key"),
)


def _hay(cfg, campo: str) -> bool:
    return bool(str(getattr(cfg, campo, "") or "").strip())


def _claude_por_vertex(cfg) -> bool:
    """Claude por Vertex AI (IA_RUTA_CLAUDE=vertex): proyecto y credenciales de Google."""
    if str(getattr(cfg, "ia_ruta_claude", "") or "").strip().lower() != "vertex":
        return False
    credenciales = _hay(cfg, "google_application_credentials") or bool(
        os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    )
    return _hay(cfg, "vertex_project_id") and credenciales


def estado_de_la_ia(cfg=None) -> dict:
    """{"puede_generar_dictamenes": bool, "faltan": [nombres], "proveedores": {nombre: bool}}.

    Puede generar dictámenes si hay al menos un proveedor. `faltan` nombra las claves
    que no están, aunque haya otro proveedor: es para saber, no para alarmar.
    """
    if cfg is None:
        from app.core.config import get_settings

        cfg = get_settings()
    proveedores = {
        "anthropic": _hay(cfg, "anthropic_api_key") or _claude_por_vertex(cfg),
        "groq": _hay(cfg, "groq_api_key"),
        "gemini": _hay(cfg, "gemini_api_key") or _hay(cfg, "gemini_api_key_dictamen"),
    }
    return {
        "puede_generar_dictamenes": any(proveedores.values()),
        "faltan": [nombre for nombre, campo in CLAVES_DE_IA if not _hay(cfg, campo)],
        "proveedores": proveedores,
    }
