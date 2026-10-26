"""Historial: lo que encontró el inventario con evidencia del 24-10-2026.

- El filtro de estado no ofrecía «sin responder», «ratificada» ni «conciliada»,
  y la tabla no tenía columna de estado.
- Vacía por un filtro escondido, decía «No se encontraron registros» sin decir
  que había un filtro puesto ni ofrecer quitarlo.
- La fecha cortaba los 10 primeros caracteres del valor en UTC: lo guardado
  después de las 7 p. m. salía en el día siguiente.
- «Semáforo» filtraba el color con que entró la glosa, no el de hoy.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_el_filtro_de_estado_trae_los_que_faltaban():
    i = HTML.index('<select id="h-estado"')
    filtro = HTML[i : HTML.index("</select>", i)]
    for estado in (
        "RADICADA",
        "RATIFICADA",
        "CONCILIADA",
        "REQUIERE_SOPORTES",
        "RESPONDIDA",
        "LEVANTADA",
    ):
        assert f'value="{estado}"' in filtro, estado
    assert ">Sin responder<" in filtro


def test_la_tabla_tiene_columna_de_estado():
    i = HTML.index('<tbody id="hist-body">')
    encabezado = HTML[HTML.rindex("<thead>", 0, i) : i]
    assert "<th>Estado</th>" in encabezado
    assert "histEstado(g.estado)" in _funcion("renderHist")


def test_la_fecha_es_la_de_bogota():
    funcion = _funcion("histFechaBogota")
    r = _node(
        funcion
        + "console.log(JSON.stringify([histFechaBogota('2026-10-24T01:30:00'),"
        + " histFechaBogota('2026-10-24 01:30:00'), histFechaBogota('2026-10-24T01:30:00+00:00'),"
        + " histFechaBogota('2026-10-24T15:00:00Z'), histFechaBogota('')]));"
    )
    assert r == ["2026-10-23", "2026-10-23", "2026-10-23", "2026-10-24", "—"]
    assert "histFechaBogota(g.creado_en)" in _funcion("renderHist")


def test_vacia_con_filtros_lo_dice_y_ofrece_quitarlos():
    cuerpo = _funcion("renderHist")
    assert "_histQueryParams().length > 0" in cuerpo
    assert "histQuitarFiltros()" in cuerpo and "Quitar todos los filtros" in cuerpo
    quitar = _funcion("histQuitarFiltros")
    # También los de arriba, que «Limpiar» no tocaba.
    for campo in ("h-search", "h-eps", "h-estado", "h-desde"):
        assert f"'{campo}'" in quitar
    # Plegados, los filtros avanzados dicen cuántos hay puestos.
    assert "' (' + n + ')'" in _funcion("histMarcarFiltrosAvanzados")


def test_el_semaforo_dice_que_es_el_de_la_importacion():
    assert ">Semáforo al importar</label>" in HTML


def test_el_csv_usa_el_mismo_dia_que_la_pantalla_y_el_filtro():
    """Revisión en contra del 24-10-2026 (arreglo 12). El filtro y la columna
    Fecha pasaron al día de Colombia, pero el botón «CSV» seguía cortando el
    texto: una glosa de las 8:30 p. m. del 24 salía con FECHA DE CARGUE 25."""
    cuerpo = _funcion("exportCSV")
    assert "histFechaBogota(g.creado_en)" in cuerpo
    assert "g.creado_en.substring(0,10)" not in cuerpo
