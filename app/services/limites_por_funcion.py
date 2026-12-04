"""Los límites de cada acción automática del motor (F5 del plan único, 02-12-2026).

QUÉ ES. Una tabla (`app/data/limites_por_funcion.json`) con cada acción que el motor
puede hacer por su cuenta, en uno de tres modos:
  - SE_HACE_SOLA: la hace sin preguntar;
  - PREGUNTA_ANTES: solo cuando una persona la pide con un clic;
  - NUNCA: no la hace.

El plan: «una tabla de configuración con cada acción automática (adjuntar, dictar,
radicar, responder, enviar, cambiar código) en "se hace sola", "pregunta antes" o
"nunca". Un test falla si una acción nueva entra sin límite declarado.»

La tabla declara lo que el motor hace hoy. Cambiar un modo es una decisión de Yesid
(plan §7). Las tareas automáticas lo consultan antes de actuar
(`puede_hacerse_sola`): con «dictar» en PREGUNTA_ANTES o NUNCA, el lote de la
recepción y el pre-análisis de las 6 a. m. no escriben nada y dicen por qué.

Si la tabla no se puede leer, las tareas automáticas no actúan: un límite que no se
sabe no se da por permitido.

La prueba `tests/test_services/test_limites_por_funcion.py` falla si una acción nueva
se consulta sin estar en la tabla, o si arranca una tarea automática nueva sin
declararla.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.core.logging_utils import logger

ARCHIVO = Path(__file__).resolve().parents[1] / "data" / "limites_por_funcion.json"

SE_HACE_SOLA = "SE_HACE_SOLA"
PREGUNTA_ANTES = "PREGUNTA_ANTES"
NUNCA = "NUNCA"
MODOS = (SE_HACE_SOLA, PREGUNTA_ANTES, NUNCA)

#: Las seis acciones que nombra el plan.
ACCIONES_DEL_PLAN = ("adjuntar", "dictar", "radicar", "responder", "enviar", "cambiar_codigo")

#: Cómo se dice cada modo en pantalla.
EN_PALABRAS = {
    SE_HACE_SOLA: "se hace sola",
    PREGUNTA_ANTES: "pregunta antes",
    NUNCA: "nunca",
}


class AccionSinLimite(KeyError):
    """Se consultó una acción que la tabla no declara."""


class TablaIlegible(RuntimeError):
    """La tabla no existe o no se puede leer."""


@dataclass(frozen=True)
class Limite:
    accion: str
    modo: str
    que_es: str
    limites: tuple[str, ...] = field(default_factory=tuple)
    donde: tuple[str, ...] = field(default_factory=tuple)
    fuente: str = ""

    @property
    def en_palabras(self) -> str:
        return EN_PALABRAS[self.modo]


def _leer(ruta: Path) -> dict[str, Any]:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise TablaIlegible(f"No se pudo leer {ruta.name}: {e}") from e
    if not isinstance(datos, dict) or not isinstance(datos.get("acciones"), dict):
        raise TablaIlegible(f"{ruta.name} no trae la lista de acciones")
    return datos


def _a_limite(accion: str, d: dict) -> Limite:
    modo = str(d.get("modo") or "").strip().upper()
    if modo not in MODOS:
        raise TablaIlegible(f"La acción «{accion}» tiene un modo que no existe: {modo!r}")
    return Limite(
        accion=accion,
        modo=modo,
        que_es=str(d.get("que_es") or ""),
        limites=tuple(str(x) for x in d.get("limites") or ()),
        donde=tuple(str(x) for x in d.get("donde") or ()),
        fuente=str(d.get("fuente") or ""),
    )


@lru_cache(maxsize=4)
def _tabla(ruta: str) -> tuple[dict[str, Limite], dict[str, str]]:
    datos = _leer(Path(ruta))
    acciones = {a: _a_limite(a, d) for a, d in datos["acciones"].items()}
    otras = {str(k): str(v) for k, v in (datos.get("tareas_que_no_son_acciones") or {}).items()}
    return acciones, otras


def tabla(ruta: Optional[Path] = None) -> dict[str, Limite]:
    """Todas las acciones declaradas, por nombre."""
    return dict(_tabla(str(ruta or ARCHIVO))[0])


def tareas_que_no_son_acciones(ruta: Optional[Path] = None) -> dict[str, str]:
    """Las tareas automáticas que no hacen ninguna de las acciones, con el porqué."""
    return dict(_tabla(str(ruta or ARCHIVO))[1])


def limite_de(accion: str, ruta: Optional[Path] = None) -> Limite:
    """El límite de una acción. Si la tabla no la declara, AccionSinLimite."""
    acciones = tabla(ruta)
    if accion not in acciones:
        raise AccionSinLimite(f"La acción «{accion}» no tiene límite declarado en {ARCHIVO.name}")
    return acciones[accion]


def puede_hacerse_sola(accion: str, ruta: Optional[Path] = None) -> bool:
    """¿La tarea automática puede hacer esta acción sin preguntar?

    False si el modo no es SE_HACE_SOLA, y también si la tabla no se puede leer o no
    declara la acción: un límite que no se sabe no se da por permitido."""
    try:
        return limite_de(accion, ruta).modo == SE_HACE_SOLA
    except (AccionSinLimite, TablaIlegible) as e:
        logger.warning(f"[LIMITES] «{accion}» no se hace sola: {e}")
        return False


def por_que_no(accion: str, ruta: Optional[Path] = None) -> str:
    """La frase que dice una tarea automática cuando no actúa por su límite."""
    try:
        lim = limite_de(accion, ruta)
    except (AccionSinLimite, TablaIlegible) as e:
        return f"No se hizo: {e}."
    return (
        f"No se hizo: «{accion}» está en «{lim.en_palabras}» en la tabla de límites "
        f"({ARCHIVO.name})."
    )


def olvidar() -> None:
    """Vuelve a leer la tabla la próxima vez (pruebas, o después de editarla)."""
    _tabla.cache_clear()
