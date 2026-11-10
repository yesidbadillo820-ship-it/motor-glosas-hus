"""Las vencidas van aparte en la página nueva (04-11-2026).

El plazo vivo (`vencimiento_dinamico.dias_restantes_hoy`) se topaba en 0, y
Vencimientos solo marca VENCIDA por debajo de 0: en «Radicación y plazos»
salía «Vencidas 0» y lo vencido se sumaba a «Críticas 3.903». La barra de la
izquierda decía «3903 por vencer». Yesid pidió el arreglo «para que no sigan
sumándose por error a las críticas, ya que nunca bajan de 0».

Ahora el número baja de 0. Aquí se prueba, corriendo las funciones con Node,
que la pantalla lo dice en palabras («Vencida hace 3 días», «Vence hoy») y no
como «0 días» o «-3», y que la bandeja, Inicio y la barra de la izquierda
cuentan las vencidas aparte.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

V2 = Path(__file__).resolve().parents[2] / "static" / "v2"
BANDEJA = (V2 / "v2-bandeja.js").read_text(encoding="utf-8")
PANTALLAS = (V2 / "v2-pantallas.js").read_text(encoding="utf-8")
INICIO = (V2 / "v2-inicio.js").read_text(encoding="utf-8")
BASE = (V2 / "v2-base.js").read_text(encoding="utf-8")


def _funcion(fuente: str, firma: str) -> str:
    i = fuente.index("  " + firma)
    return fuente[i : fuente.index("\n  }\n", i) + 4]


def _correr(funcion: str, nombre: str, valores: list, tmp_path: Path) -> list:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = tmp_path / "f.js"
    guion.write_text(
        funcion + f"\nprocess.stdout.write(JSON.stringify({json.dumps(valores)}.map({nombre})));\n",
        encoding="utf-8",
    )
    r = subprocess.run(["node", str(guion)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_bandeja_dice_vencida_hace_y_vence_hoy(tmp_path):
    vencida, hoy, uno, cinco, sin = _correr(
        _funcion(BANDEJA, "function plazo(d) {"), "plazo", [-3, 0, 1, 5, None], tmp_path
    )
    assert ">Vencida hace 3 días<" in vencida and "v2-plazo-rojo" in vencida
    assert ">Vence hoy<" in hoy and "v2-plazo-rojo" in hoy
    assert ">1 día<" in uno
    assert ">5 días<" in cinco
    assert ">Sin fecha<" in sin


def test_lo_que_vence_no_muestra_el_numero_negativo(tmp_path):
    assert _correr(
        _funcion(PANTALLAS, "function diasQueQuedan(d) {"),
        "diasQueQuedan",
        [-12, 0, 4, None],
        tmp_path,
    ) == ["Vencida hace 12", "Vence hoy", "4", "—"]


def test_la_bandeja_tiene_la_pestana_de_vencidas():
    assert "k: 'vencidas', t: 'Vencidas'" in BANDEJA
    assert "return r.por_vencer.vencidas;" in BANDEJA
    assert "(filtros.vencidas ? '&vencidas=true' : '')" in BANDEJA
    assert "params.get('vencidas')" in BANDEJA


def test_inicio_ya_no_resta_las_vencidas_de_las_que_vencen():
    # «por vencer» ya no las trae dentro: restarlas daría menos de lo que es.
    assert "pv.glosas - pv.vencidas" not in INICIO
    assert "'#/bandeja?vencidas=1'" in INICIO
    assert "vence hoy o ya se venció" not in INICIO


def test_el_numero_rojo_dice_lo_que_vence_pronto_y_las_vencidas_van_en_el_aviso():
    """09-11-2026 (PN-26, «sigue con todas las demas implementaciones»): el
    número rojo de la bandeja decía las vencidas, 4490 en el PC, y un número
    que siempre marca miles deja de mirarse. Ahora cuenta las que vencen en 3
    días hábiles o menos (las críticas de PN-24); las vencidas van en el aviso
    del botón y en la pestaña «Vencimientos»."""
    cuerpo = BASE[BASE.index("V2.insigniasDe = function") :][:1800]
    assert "V2.insignia('sn-badge-bandeja', n ? n + ' por vencer' : '');" in cuerpo
    assert "pv.vencidas" in cuerpo and "' ya vencidas'" in cuerpo
    assert "boton.title =" in cuerpo and "pv.umbral_dias || 3" in cuerpo
    assert "vencidas + (vencidas === 1 ? ' vencida' : ' vencidas') : n" not in cuerpo


def test_inicio_dice_vencida_hace_y_no_cero_dias(tmp_path):
    """10-11-2026: en «Lo que vence primero» de Inicio toda vencida decía «0
    días», aunque se hubiera vencido hace meses (PN-23). Ahora dice lo mismo que
    la bandeja."""
    funcion = _funcion(INICIO, "function plazo(dias, umbral) {")
    vencida, ayer, hoy, uno, cinco, sin = _correr(
        funcion + "\nfunction conUmbral(d) { return plazo(d, 3); }",
        "conUmbral",
        [-120, -1, 0, 1, 5, None],
        tmp_path,
    )
    assert ">Vencida hace 120 días<" in vencida and "v2-plazo-rojo" in vencida
    assert ">Vencida hace 1 día<" in ayer
    assert ">Vence hoy<" in hoy and "v2-plazo-rojo" in hoy
    assert ">1 día<" in uno and "v2-plazo-ambar" in uno
    assert ">5 días<" in cinco and "v2-plazo-azul" in cinco
    assert ">Sin fecha<" in sin
    assert ">0 días<" not in "".join([vencida, ayer, hoy])
