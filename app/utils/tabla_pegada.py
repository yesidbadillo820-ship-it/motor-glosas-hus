"""La tabla pegada de Excel con encabezado: cuál columna es lo glosado.

10-11-2026 (batería masiva, tanda 2, M136; venía de D11, batería del 28-10).
El auditor pega la tabla tal como la manda la entidad:

    CODIGO GLOSA ⇥ CUPS ⇥ DESCRIPCION ⇥ VALOR FACTURADO ⇥ VALOR GLOSADO ⇥ OBSERVACION
    TA0801 ⇥ 871112 ⇥ RADIOGRAFIA ESTERNON ⇥ 63.200,00 ⇥ 9.100,00 ⇥ MAYOR VALOR…

El motor tomaba la primera cifra de la fila, que es lo FACTURADO, y contestaba
la glosa por $ 63.200 cuando la entidad objetó $ 9.100. El encabezado ya dice
cuál columna es cuál: aquí solo se lee. No se adivina nada: si el encabezado no
nombra una sola columna de lo glosado, o alguna fila no trae su cifra en esa
columna, se devuelve ``None`` y todo sigue como antes.
"""

from __future__ import annotations

import re

_VALOR = r"(?:VALOR|VR|VLR)\.?"
_RE_COLUMNA_DE_LO_GLOSADO = re.compile(
    rf"(?:{_VALOR}\s+)?(?:TOTAL\s+)?(?:GLOSAD[OA]|OBJETAD[OA])"
    rf"|{_VALOR}\s+(?:DE\s+)?(?:LA\s+)?(?:GLOSA|OBJECI[OÓ]N)",
    re.IGNORECASE,
)
_RE_COLUMNA_DE_LO_FACTURADO = re.compile(
    rf"(?:{_VALOR}\s+)?(?:TOTAL\s+)?FACTURAD[OA]", re.IGNORECASE
)
# «9.100,00», «$ 46.400», «196600», «1.234.567,89». La columna ya se sabe cuál
# es, así que una cifra sin puntos también vale.
_RE_CIFRA = re.compile(r"\$?\s*(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?")
_RE_FILA_DE_TOTALES = re.compile(r"\s*(?:SUB)?TOTAL(?:ES)?\b", re.IGNORECASE)


def _celdas(linea: str) -> list[str]:
    return [c.strip() for c in linea.split("\t")]


def _columna(encabezado: list[str], patron: re.Pattern[str]) -> int | None:
    """El número de la única columna cuyo título es `patron`; None si no hay o hay dos."""
    donde = [i for i, titulo in enumerate(encabezado) if patron.fullmatch(titulo)]
    return donde[0] if len(donde) == 1 else None


def filas_de_la_tabla_pegada(texto: str | None) -> list[dict] | None:
    """Las filas de la tabla, cada una con su «glosado» y su «facturado».

    Devuelve una lista de ``{"celdas": [...], "glosado": "9.100,00",
    "facturado": "63.200,00"}`` («facturado» va vacío si el encabezado no trae
    esa columna), o ``None`` si el texto no es una tabla con ese encabezado. La
    fila de totales no cuenta.
    """
    if not texto or "\t" not in texto:
        return None
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    for n, linea in enumerate(lineas):
        if "\t" not in linea:
            continue
        encabezado = _celdas(linea)
        col_glosado = _columna(encabezado, _RE_COLUMNA_DE_LO_GLOSADO)
        if col_glosado is None:
            continue
        col_facturado = _columna(encabezado, _RE_COLUMNA_DE_LO_FACTURADO)
        filas: list[dict] = []
        for fila in lineas[n + 1 :]:
            if "\t" not in fila:
                continue
            celdas = _celdas(fila)
            if any(_RE_FILA_DE_TOTALES.match(c) for c in celdas):
                continue
            if len(celdas) <= col_glosado or not _RE_CIFRA.fullmatch(celdas[col_glosado]):
                return None  # una fila sin su cifra: no se adivina
            facturado = ""
            if col_facturado is not None and len(celdas) > col_facturado:
                if _RE_CIFRA.fullmatch(celdas[col_facturado]):
                    facturado = celdas[col_facturado].lstrip("$").strip()
            filas.append(
                {
                    "celdas": celdas,
                    "glosado": celdas[col_glosado].lstrip("$").strip(),
                    "facturado": facturado,
                }
            )
        return filas or None
    return None
