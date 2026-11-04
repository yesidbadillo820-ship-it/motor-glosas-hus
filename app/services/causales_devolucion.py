"""Las causales de devolución de la Res. 2284 de 2023, con su texto oficial (RF-05).

Yesid, 04-11-2026, con el PDF de la resolución: «para que el motor extraiga el
texto exacto de las 4 causales de devolución y no haya suposiciones en el
filtro». El texto está en `app/data/res2284_causales_devolucion.json`. Sale del
Anexo Técnico No. 3, numeral 1.2, hojas 19 y 20, copiado de la imagen de la
página porque la capa de texto del PDF escaneado traía errores. El PDF quedó en
`docs/normas/Resolucion_2284_de_2023.pdf`.

El anexo dice que «las causas de devolución son taxativas». Lo que no esté en
esta lista no es causal de devolución: si la entidad objeta un soporte, eso es
glosa. Es la base del filtro antes de radicar (fase 1 del ecosistema de
radicación de facturas, RF-01).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

RUTA = Path(__file__).resolve().parents[1] / "data" / "res2284_causales_devolucion.json"


@lru_cache(maxsize=1)
def _datos() -> dict[str, Any]:
    return json.loads(RUTA.read_text(encoding="utf-8"))


def fuente() -> dict[str, str]:
    """De dónde sale el texto: norma, anexo, hojas y el PDF del repositorio."""
    return dict(_datos()["_fuente"])


def definicion() -> str:
    return _datos()["definicion"]


def codigos() -> tuple[str, ...]:
    """Las cuatro causales generales: DE16, DE44, DE50 y DE56."""
    return tuple(c["codigo"] for c in _datos()["causales"])


def codigos_de_aplicacion() -> tuple[str, ...]:
    return tuple(a["codigo"] for c in _datos()["causales"] for a in c["aplicacion"])


def causal(codigo: Optional[str]) -> Optional[dict[str, Any]]:
    """La causal general o el código de aplicación, con su texto y su hoja.

    Un código de aplicación (DE5002) trae también su causal general («general»).
    Lo que no es causal de devolución da None.
    """
    cod = str(codigo or "").strip().upper().replace(" ", "")
    for c in _datos()["causales"]:
        if c["codigo"] == cod:
            return {
                "codigo": c["codigo"],
                "texto": c["nombre"],
                "hoja": c["hoja"],
                "nota": c["nota"],
            }
        for a in c["aplicacion"]:
            if a["codigo"] == cod:
                return {
                    "codigo": a["codigo"],
                    "texto": a["texto"],
                    "hoja": a["hoja"],
                    "general": {"codigo": c["codigo"], "texto": c["nombre"]},
                    "nota": c["nota"],
                }
    return None


def es_causal_de_devolucion(codigo: Optional[str]) -> bool:
    """¿El código es una de las causales taxativas de devolución?"""
    return causal(codigo) is not None
