"""Las tablas de estados del robot de notas del SIMED dicen lo que el robot
escribe, ni más ni menos.

POR QUÉ EXISTE. El 23-11-2026 la 338297 salió SIN_CONFIRMACION y ese estado
no estaba en ninguna de las dos tablas que explican el reporte
(`docs/CONTEXTO_DISPENSARIO_NOTAS.md` y `tools/README_cargar_soportes_simed.md`).
Faltaban ocho estados que el robot sí escribe, y había dos (NO_EN_GRILLA y
AMBIGUO) que nunca escribe. Nada lo revisaba. Esta prueba saca los estados
del código y los busca en las dos tablas.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ROBOT = RAIZ / "tools" / "cargar_soportes_simed.py"
TABLAS = {
    "guía del flujo": (RAIZ / "docs" / "CONTEXTO_DISPENSARIO_NOTAS.md", "### Estados posibles"),
    "README del robot": (RAIZ / "tools" / "README_cargar_soportes_simed.md", "## 4) Estados"),
}


def estados_del_codigo() -> set[str]:
    codigo = ROBOT.read_text(encoding="utf-8")
    patrones = (
        r'^\s*return "([A-Z][A-Z_]+)"\s*$',  # los que devuelve el paso del botón verde
        r'^\s*return f"([A-Z][A-Z_]+):',  # RECHAZADA: <motivo>, SIN_CONFIRMAR: <mensaje>
        r'\["estado"\] = "([A-Z][A-Z_]+)"',  # los de procesar_una
        r'"estado": "([A-Z][A-Z_]+)"',  # SIN_CARPETA
        r'^SIN_INTENTAR = "([A-Z][A-Z_]+)"',
    )
    return {m for p in patrones for m in re.findall(p, codigo, flags=re.MULTILINE)}


def estados_de_la_tabla(ruta: Path, titulo: str) -> set[str]:
    texto = ruta.read_text(encoding="utf-8")
    seccion = texto[texto.index(titulo) :]
    seccion = seccion[: seccion.index("\n## ", 1)] if "\n## " in seccion[1:] else seccion
    return set(re.findall(r"^\|\s*`?([A-Z][A-Z_]+)\b", seccion, flags=re.MULTILINE)) - {"Estado"}


def test_el_codigo_tiene_los_estados_que_se_esperan():
    """Si esto falla, cambió la forma de escribir los estados y la prueba no los ve."""
    estados = estados_del_codigo()
    assert {"OK", "YA_PROCESADA", "SIN_CONFIRMACION", "TIMEOUT", "SIN_INTENTAR"} <= estados
    assert {"RECHAZADA", "SIN_CONFIRMAR", "SIN_CARPETA"} <= estados
    assert len(estados) >= 18


@pytest.mark.parametrize("cual", sorted(TABLAS))
def test_la_tabla_trae_todos_los_estados_del_codigo(cual):
    ruta, titulo = TABLAS[cual]
    faltan = estados_del_codigo() - estados_de_la_tabla(ruta, titulo)
    assert not faltan, f"La tabla de la {cual} no explica: {sorted(faltan)}"


@pytest.mark.parametrize("cual", sorted(TABLAS))
def test_la_tabla_no_trae_estados_que_el_robot_no_escribe(cual):
    ruta, titulo = TABLAS[cual]
    sobran = estados_de_la_tabla(ruta, titulo) - estados_del_codigo()
    assert not sobran, (
        f"La tabla de la {cual} trae estados que el robot no escribe: {sorted(sobran)}"
    )
