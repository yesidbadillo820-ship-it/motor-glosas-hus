"""Lo que el agente nunca guarda ni muestra: rutas del servidor, nombres de archivo y el
nombre del paciente (17-12-2026, Fase 1 del agente; sección 19 del prompt maestro).

Lo usan los pasos (`ejecutor.py`), la evidencia (`evidencia.py`) y los mensajes de error
(`orquestador.py`). Antes vivía dentro del orquestador (hallazgo A7 de la Fase 0).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

#: Una ruta de Windows (C:\\…, \\\\servidor\\…) o de Linux (/home/…) dentro de un texto.
RUTA = re.compile(r"(?:[A-Za-z]:\\|\\\\)[^\s'\"«»]+|(?<![\w.])/(?:[\w.-]+/)+[\w.-]*")
#: Un nombre de archivo de documento (soporte.pdf, HC_123.docx…).
ARCHIVO = re.compile(r"[\w.-]+\.(?:pdf|docx?|xlsx?|xml|zip|jpe?g|png|tiff?|txt)\b", re.I)
#: Palabras de un nombre que no lo identifican solas.
_DE_ENLACE = frozenset({"de", "del", "la", "las", "los", "y", "san", "santa"})


def sin_rutas(texto: Optional[str]) -> str:
    """El texto con las rutas cambiadas por «[ruta]»."""
    return RUTA.sub("[ruta]", texto or "")


def tiene_ruta_o_archivo(texto: Optional[str]) -> bool:
    return bool(RUTA.search(texto or "") or ARCHIVO.search(texto or ""))


def _normal(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto or "")
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


def nombra_al_paciente(texto: Optional[str], paciente: Optional[str]) -> bool:
    """¿El texto nombra al paciente? Cuenta el nombre completo, o dos de sus palabras de
    tres letras o más (un nombre solo, «María», sale en nombres de clínicas y de calles)."""
    if not texto or not paciente:
        return False
    nombre = _normal(paciente)
    if len(nombre) < 3:
        return False
    limpio = _normal(texto)
    if nombre in limpio:
        return True
    partes = [p for p in re.findall(r"[a-zñ]+", nombre) if len(p) >= 3 and p not in _DE_ENLACE]
    if len(partes) < 2:
        return False
    palabras = set(re.findall(r"[a-zñ]+", limpio))
    return sum(1 for p in set(partes) if p in palabras) >= 2
