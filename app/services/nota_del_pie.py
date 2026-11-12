"""La nota del pie del escrito del motor: de dónde salió (10-11-2026).

Yesid, sobre la prueba en vivo de «Analizar glosa»: «dale, arregle la nota».
El escrito decía siempre «Generado con asistencia de IA», también cuando la IA
no corrió: el texto fijo del área (ratificadas, extemporáneas, TA sin
contrato…), la plantilla, la abstención por falta de elementos o el argumento
que dictó el auditor (`modelo_ia` = texto_fijo, plantilla, abstencion,
directo_auditor). La pantalla ya lo distinguía desde el 09-09
(`_dictamenLoEscribioLaIA` en static/index.html); la nota del papel, no.

La nota es un aviso para el gestor, no para la entidad: los que entregan el
texto (el Excel de DGH, la observación de Salud Total, la de la página vieja,
el aprendizaje y las plantillas gold) la cortan. Todos toman sus comienzos de
aquí (`INICIOS`, `PATRON_INICIO`), para que una nota nueva no se cuele en lo
que se le manda a la EPS.
"""

from __future__ import annotations

import re
from typing import Optional

CON_IA = "Generado con asistencia de IA. Verificar antes de radicar ante la EPS."
SIN_IA = "Texto fijo del área, sin IA. Verificar antes de radicar ante la EPS."

# Los caminos en los que el escrito NO lo escribió la IA (los mismos de
# `_SIN_IA` en static/index.html).
MODELOS_SIN_IA = frozenset({"texto_fijo", "plantilla", "abstencion", "directo_auditor"})

# Cómo empieza la nota en el texto plano, para cortarla antes de entregarlo.
# «Nota: Generado con IA» es de escritos viejos guardados en la base.
INICIOS = (
    "Nota: Generado con asistencia",
    "Nota: Generado con IA",
    "Nota: Texto fijo del área",
)
# Lo mismo, como expresión regular (sin distinguir mayúsculas).
PATRON_INICIO = (
    r"Nota:\s*Generado\s+con\s+asistencia\s+de\s+IA"
    r"|Generado\s+con\s+asistencia\s+de\s+IA"
    r"|Nota:\s*Texto\s+fijo\s+del\s+[áa]rea"
)


def sin_ia(modelo_ia: Optional[str]) -> bool:
    return (modelo_ia or "").strip().lower() in MODELOS_SIN_IA


def texto(modelo_ia: Optional[str]) -> str:
    """La nota que corresponde al camino que escribió el escrito."""
    return SIN_IA if sin_ia(modelo_ia) else CON_IA


# ── Quitarla de lo que se le entrega a la entidad (12-11-2026) ──────────────
#
# Prueba y error de «Analizar glosa», punto 2: «Copiar texto» y las descargas
# en texto se llevaban la nota («Verificar antes de radicar ante la EPS») junto
# con el escrito. La nota va en un recuadro propio, uno por causal.
_LO_QUE_DICE = r"(?:Generado\s+con\s+(?:asistencia\s+de\s+)?IA|Texto\s+fijo\s+del\s+[áa]rea)"
_RECUADRO = re.compile(
    r"<div\b[^>]*>\s*(?:<(?:b|strong)>)?\s*Nota:\s*(?:</(?:b|strong)>)?\s*"
    + _LO_QUE_DICE
    + r"[^<]*</div\s*>",
    re.IGNORECASE,
)
_RENGLON = re.compile(
    r"^[ \t]*(?:\*\*)?Nota:(?:\*\*)?[ \t]*" + _LO_QUE_DICE + r"[^\n]*(?:\n|$)",
    re.IGNORECASE | re.MULTILINE,
)


def quitar(escrito: str) -> str:
    """El escrito sin la nota del pie, venga en HTML o ya en texto plano."""
    if not escrito:
        return escrito or ""
    return _RENGLON.sub("", _RECUADRO.sub("", escrito))
