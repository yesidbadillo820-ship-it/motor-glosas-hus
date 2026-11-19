"""La pestaña Conciliación tiene UN solo camino (06-10-2026).

Pedido de Yesid: «quiero hacer una reestructura en este apartado… primero
quitar esta parte». La pestaña tenía cinco caminos para lo mismo: el
formulario «Nueva Conciliación / Programar Audiencia» con su tabla, la ayuda
vieja «¿Cómo funciona Conciliación?», las cifras Total / Acuerdo / Parcial /
Sin acuerdo, el botón «Generar Acta SINAC (multi-glosa)» con su ventana, y la
mesa. Queda la mesa: hoja de trabajo → mesa → acta.

Las conciliaciones que ya estaban guardadas NO se borraron: siguen en la
base; lo que se quitó es la pantalla vieja.
"""

from __future__ import annotations

from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")
PESTANA = HTML[HTML.index('id="p-conciliacion"') : HTML.index("<!-- PLANTILLAS GOLD -->")]


@pytest.mark.parametrize(
    "viejo",
    [
        "Programar Audiencia",
        'id="concil-body"',
        'id="concil-stats"',
        "¿Cómo funciona Conciliación?",
        "Generar Acta SINAC (multi-glosa)",
        'id="acta-sinac-modal"',
    ],
)
def test_lo_viejo_no_vuelve_a_la_pestana(viejo):
    assert viejo not in PESTANA


@pytest.mark.parametrize(
    "funcion",
    ["loadConciliaciones", "crearConciliacion", "registrarResultadoConciliacion", "abrirActaSinac"],
)
def test_sus_funciones_tampoco_quedan_sueltas(funcion):
    assert f"function {funcion}(" not in HTML


def test_al_entrar_a_la_pestana_se_cargan_las_mesas():
    """Antes cargaba la tabla vieja (`loadConciliaciones`). Desde el 29-10-2026
    también pinta el calendario de las mesas, que vive en esta pestaña. Desde el
    19-11-2026 (PN-48), si se llegó desde la ficha de una glosa, el calendario
    llega filtrado por su entidad."""
    assert "'p-conciliacion': 'mesaListar'" in HTML
    i = HTML.index("if(id==='conciliacion'){")
    al_entrar = HTML[i : HTML.index("\n  }\n", i)]
    assert "mesaListar();" in al_entrar
    assert (
        "if(window.CalendarioConciliacion) "
        "CalendarioConciliacion.mostrar(_entConc ? {entidad: _entConc} : null);" in al_entrar
    )


def test_la_pestana_explica_el_camino_nuevo():
    assert 'class="form-card concil-camino"' in PESTANA
    for paso in ("Suba la hoja de trabajo", "Abra la mesa en pantalla", "Descargue el acta"):
        assert paso in PESTANA


def test_la_mesa_sigue_ahi():
    for pieza in ('id="mesa-card"', "🧰 Armar el acta", 'onclick="mesaAbrir()"'):
        assert pieza in PESTANA
