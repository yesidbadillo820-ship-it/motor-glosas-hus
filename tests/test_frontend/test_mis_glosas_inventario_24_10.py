"""«Mis glosas»: lo que encontró el inventario con evidencia del 24-10-2026.

- El número del menú lateral salía gris sobre rojo (contraste 1,29 a 1), y al
  número de Alertas, que la hoja de estilo deja siempre en rojo, la función lo
  volvía verde con menos de 20.
- La pestaña «Respondidas» contaba tres estados y mostraba uno (decía 86 y
  mostraba 54), y el saludo decía «respondidas hoy» sin mirar la fecha.
- Con una vista puesta que no traía nada, la pantalla decía «Sin glosas
  asignadas… pídale a un administrador que revise su Nombre».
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


def test_el_numero_del_menu_no_pisa_el_color_de_la_hoja_de_estilo():
    cuerpo = _funcion("syncSidebarBadge")
    assert "side.style.background" not in cuerpo
    # Y la hoja de estilo sigue diciendo cómo se pintan.
    assert "#venc-badge-side, #alert-badge-side, #sn-sug-badge{" in HTML


def test_la_pestana_respondidas_muestra_lo_que_cuenta():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    datos = [
        {"estado": "RESPONDIDA"},
        {"estado": "LEVANTADA"},
        {"estado": "CONCILIADA"},
        {"estado": "RADICADA", "workflow_state": "CONCILIADA"},
        {"estado": "RADICADA"},
    ]
    guion = (
        _funcion("_filtrarPorEstado")
        + f"var datos = {json.dumps(datos)};"
        + "window = {_mis_filtro: 'respondidas'}; var resp = _filtrarPorEstado(datos).length;"
        + "window._mis_filtro = 'pendientes'; var pend = _filtrarPorEstado(datos).length;"
        + "console.log(JSON.stringify([resp, pend]));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    respondidas, pendientes = json.loads(r.stdout)
    # El número de la pestaña cuenta las tres; la lista ahora muestra las tres.
    assert (respondidas, pendientes) == (4, 1)
    assert respondidas + pendientes == len(datos)


def test_el_saludo_no_dice_hoy():
    assert "respondidas hoy" not in HTML
    assert "respondidas en su bandeja" in HTML


def test_una_vista_vacia_no_dice_sin_glosas_asignadas():
    i = HTML.index("if(data.length === 0 && window._mis_vista){")
    j = HTML.index("if(data.length === 0){", i)
    bloque = HTML[i:j]
    assert "Ninguna glosa en la vista" in bloque and "aplicarVista(\\'\\')" in bloque
    assert ">Sin glosas asignadas<" not in bloque  # el comentario lo nombra; la pantalla no
    # Con vista puesta, el saludo no habla de «pendientes» con números filtrados.
    assert "if(!window._mis_vista) renderSaludoAsistente(statsAsist);" in HTML
