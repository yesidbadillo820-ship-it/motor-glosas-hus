"""Cómo están los programadores (los relojes) del motor: corriendo, apagados a propósito o
detenidos.

**Por qué existe (07-12-2026).** La auditoría del motor de Yesid de ese día
(`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 2, punto 1) encontró que el chequeo
«profundo» (`/sistema/healthcheck-profundo`) nunca miraba el programador del
pre-análisis: le pedía `_task` a `app/services/ia_auditora_proactiva.py`, que lo llama
`_SCHEDULER_TASK`. La pregunta fallaba, el error se callaba y la respuesta decía «ok». El
mismo nombre equivocado estaba en otros cinco lugares de `app/api/routers/sistema.py`.

**Lo que faltaba decidir.** Arreglar solo el nombre tenía un problema: con los
programadores apagados a propósito (`DISABLE_SCHEDULERS=1`, como en las pruebas), el
chequeo diría «degradado» siempre. Qué debe decir entonces lo decide Yesid (P-311, punto 2).
*Mientras tanto, lo propuso Claude:* un tercer estado, «apagado a propósito», que no
cuenta como falla ni como «corriendo». Detenido es solo el que debía correr y no corre.
"""

from __future__ import annotations

import os
from typing import Any, Optional

CORRIENDO = "corriendo"
APAGADO_A_PROPOSITO = "apagado a propósito"
DETENIDO = "detenido"


def apagados_a_proposito() -> bool:
    """Si los programadores se apagaron a propósito. La misma regla del arranque
    (`app/arranque/ciclo.py`): `DISABLE_SCHEDULERS` en 1, true o yes."""
    return os.environ.get("DISABLE_SCHEDULERS", "").strip().lower() in ("1", "true", "yes")


def tarea_del_preanalisis() -> Optional[Any]:
    """La tarea del programador del pre-análisis, con el nombre que de verdad tiene."""
    from app.services import ia_auditora_proactiva

    return getattr(ia_auditora_proactiva, "_SCHEDULER_TASK", None)


def estado(tarea: Optional[Any]) -> str:
    """El estado de un programador por su tarea: corriendo si la tarea vive; si no,
    apagado a propósito o detenido."""
    if tarea is not None and not tarea.done():
        return CORRIENDO
    if apagados_a_proposito():
        return APAGADO_A_PROPOSITO
    return DETENIDO
