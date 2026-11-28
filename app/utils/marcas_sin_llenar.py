"""Las marcas sin llenar de un escrito («[ENTIDAD]», «[VALOR REAL]») y lo que no lo es.

11-11-2026 (batería masiva, tanda 2, M150). El escrito de una glosa de tarifa
sobre el CUPS 867301 quedó NO LISTO con «El escrito trae anotaciones del prompt o
marcas sin llenar», y la marca era «[DELAY]»: así se llama el servicio en el
manual de tarifas del hospital, «DIFERIMIENTO DE CUALQUIER COLGAJO [DELAY]». El
detector tomaba por casilla sin llenar todo lo que fuera mayúsculas entre
corchetes.

Los nombres oficiales traen corchetes a cada rato: 72 de los 2.594 servicios del
manual de tarifas propias («INSERCIÓN [IMPLANTACIÓN] DE MARCAPASOS BICAMERAL»,
«OXIGENACIÓN EXTRACORPOREA DE MEMBRANA [ECMO]», «[MANGA GASTRICA]», «[TTP]») y
307 de los 10.024 CUPS de la homologación CUPS–SOAT («[BNP]», «[AFP]», «[DIU]»,
«[DE MANTOUX]»). Con cualquiera de ellos el escrito salía NO LISTO, en el camino
de la IA y en el del texto fijo, que copia el nombre del manual.

Una casilla del prompt nunca sale de esos sitios. Por eso lo que va entre
corchetes NO es una marca sin llenar cuando:

- es «[SIC]», que es legítimo en un escrito;
- viene así, entre corchetes, en el nombre oficial de algún servicio (manual de
  tarifas propias o homologación CUPS–SOAT);
- viene así, entre corchetes, en los textos del caso: la glosa que pegó el
  auditor o los soportes que se leyeron.

No es una red: no cambia el escrito. Es el mismo detector de siempre, que ahora
sabe de dónde salió el corchete.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

# MAYÚSCULAS sostenidas entre corchetes (12-06-2026): no confunde «[sic]».
PATRON_DE_MARCA = re.compile(r"\[([A-ZÁÉÍÓÚÑ_ ]{3,})\]")
_CUALQUIER_CORCHETE = re.compile(r"\[([^\[\]]{1,160})\]")
_DATOS = Path(__file__).resolve().parent.parent / "data"


def _llano(texto: str) -> str:
    """En mayúsculas, sin tildes y con un solo espacio: «[Cérvix ]» = «CERVIX»."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", str(texto or "")) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sin_tildes).strip().upper()


def _textos(dato):
    """Todas las cadenas de un JSON, sin sus claves ni su puntuación."""
    if isinstance(dato, str):
        yield dato
    elif isinstance(dato, dict):
        for valor in dato.values():
            yield from _textos(valor)
    elif isinstance(dato, list):
        for valor in dato:
            yield from _textos(valor)


@lru_cache(maxsize=1)
def corchetes_de_los_nombres_oficiales() -> frozenset[str]:
    """Lo que va entre corchetes en el nombre oficial de algún servicio.

    Sale del manual de tarifas propias del HUS y de la homologación CUPS–SOAT,
    los dos catálogos de nombres que trae el motor. Se lee una sola vez. Si un
    archivo no está, ese catálogo no aporta nada y el detector queda como antes.
    """
    hallados: set[str] = set()
    for archivo, clave in (
        ("tarifas_propias_hus.json.gz", "tarifas"),
        ("cups_soat_homologacion.json.gz", "cups_a_soat"),
    ):
        try:
            with gzip.open(_DATOS / archivo, "rt", encoding="utf-8") as f:
                catalogo = json.load(f).get(clave, {})
        except (OSError, EOFError, ValueError, AttributeError):
            continue  # adorno: sin el catálogo, sus corchetes no se excusan: a lo sumo se marca de más
        for texto in _textos(catalogo):
            if "[" in texto:
                hallados.update(_llano(m.group(1)) for m in _CUALQUIER_CORCHETE.finditer(texto))
    hallados.discard("")
    return frozenset(hallados)


def _corchetes_de(texto: str) -> set[str]:
    return {_llano(m.group(1)) for m in _CUALQUIER_CORCHETE.finditer(texto or "")}


def marcas_sin_llenar(texto: str, textos_del_caso: str = "") -> list[str]:
    """Las marcas «[ASÍ]» del texto que sí son casillas sin llenar, con sus
    corchetes, sin repetir y en el orden en que aparecen.

    `textos_del_caso`: la glosa y los soportes leídos. Lo que el escrito copia de
    ahí con sus corchetes no es una casilla del prompt.
    """
    if not texto or "[" not in texto:
        return []
    del_caso = _corchetes_de(textos_del_caso) if textos_del_caso else set()
    oficiales = corchetes_de_los_nombres_oficiales()
    halladas: list[str] = []
    for m in PATRON_DE_MARCA.finditer(texto):
        contenido = _llano(m.group(1))
        if contenido == "SIC" or contenido in oficiales or contenido in del_caso:
            continue
        if m.group(0) not in halladas:
            halladas.append(m.group(0))
    return halladas
