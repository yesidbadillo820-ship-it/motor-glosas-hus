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
        _funcion("_misPendiente")
        + _funcion("_filtrarPorEstado")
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


def test_la_pestana_le_cree_al_motor_sobre_lo_que_esta_pendiente():
    """03-12-2026. El motor dice en cada renglón si está pendiente (`pendiente`), con la
    regla del reloj: una glosa ya radicada en la entidad no lo está, aunque su estado
    siga diciendo «RADICADA» (recibida) o «REQUIERE_SOPORTES»."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    datos = [
        {"estado": "RADICADA", "workflow_state": "RADICADA_EN_EPS", "pendiente": False},
        {"estado": "REQUIERE_SOPORTES", "workflow_state": "RADICADA_EN_EPS", "pendiente": False},
        {"estado": "ANULADA", "pendiente": False},
        {"estado": "RADICADA", "pendiente": True},
        {"estado": "RATIFICADA", "workflow_state": "RESPONDIDA", "pendiente": True},
    ]
    guion = (
        _funcion("_misPendiente")
        + _funcion("_filtrarPorEstado")
        + f"var datos = {json.dumps(datos)};"
        + "window = {_mis_filtro: 'respondidas'}; var resp = _filtrarPorEstado(datos).length;"
        + "window._mis_filtro = 'pendientes'; var pend = _filtrarPorEstado(datos).length;"
        + "window._mis_filtro = 'todas'; var todas = _filtrarPorEstado(datos).length;"
        + "console.log(JSON.stringify([resp, pend, todas]));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [3, 2, 5]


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


def _pintar_con_vista(datos: list[dict], pestana: str) -> str:
    """Corre con Node la función real que pinta la tabla, con la vista puesta."""
    guion = (
        "var _cajas = {};"
        "document = {getElementById: function(id){ return _cajas[id] = _cajas[id] || "
        "{style:{}, textContent:'', innerHTML:''}; }, querySelector: function(){ return null; }};"
        "window = {_mis_filtro: " + json.dumps(pestana) + ", _mis_vista: 'dictamen_obsoleto'};"
        "var USER_ROL = 'AUDITOR';"
        "function escHtml(s){ return String(s); }"
        + _funcion("_misPendiente")
        + _funcion("_filtrarPorEstado")
        + _funcion("_renderMisGlosas")
        + f"_renderMisGlosas({json.dumps(datos)});"
        "console.log(_cajas['mis-body'].innerHTML);"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_la_vista_cuyas_glosas_esconde_la_pestana_lo_dice():
    """Revisión en contra del 24-10-2026 (arreglo 6). «Dictamen obsoleto» trae
    glosas ya respondidas; vista desde «Pendientes», salía «Ninguna glosa en la
    vista» y solo «Quitar la vista». La vista sí tenía glosas."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    tres = [{"estado": "RESPONDIDA", "prioridad": "VERDE"} for _ in range(3)]
    html = _pintar_con_vista(tres, "pendientes")
    assert "no tiene glosas en esta pestaña: tiene 3 en otra" in html
    assert "setMisFiltro('todas')" in html and "Ver las 3 de la vista" in html
    assert "Ninguna glosa en la vista" not in html
    # Y si la vista de verdad no trae nada, se sigue diciendo así.
    vacio = _pintar_con_vista([], "pendientes")
    assert "Ninguna glosa en la vista" in vacio and "setMisFiltro" not in vacio
