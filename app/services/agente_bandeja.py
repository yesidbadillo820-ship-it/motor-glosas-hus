"""Agente piloto de bandeja: fachada de compatibilidad.

Toma una glosa abierta de la bandeja, revisa los soportes de su factura y deja el escrito
listo para revisión humana en el estado de cuarentena que ya usa el piloto automático
(`PENDIENTE_APROBACION_HUMANA`). No envía correos, no radica y nunca deja la glosa en
`RESPONDIDA`.

Desde el 17-12-2026 (Fase 0 del agente de IA, auditoría del piloto del PR #1547) el piloto
vive en el paquete `app/services/agente/`, y el caso de uso en `agente/orquestador.py`.
Este módulo conserva los nombres de antes para que la ruta (`app/api/routers/
agente_bandeja.py`) y quien los use no cambien. Es el único servicio que importa el
paquete nuevo.
"""

from __future__ import annotations

from app.services.agente.orquestador import (  # noqa: F401 — los nombres de siempre
    _EN_CURSO,
    ACTOR_AGENTE,
    _cerrada,
    _consulta_abierta,
    _decision_ya_tomada,
    _estado_para_revision,
    _reclamar_glosa,
    _sin_dictamen_real,
    _soltar_glosa,
    _ya_respondida,
    candidatas,
    preparar_glosa,
    preparar_siguiente,
    revisar_soportes,
    tomar_de_la_bandeja,
)
