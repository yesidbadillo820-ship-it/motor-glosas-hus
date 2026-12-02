"""Cada botón de las páginas del motor tiene quién lo atienda.

POR QUÉ EXISTE (B2 y B3 del plan del fin de semana, 27-11-2026). El diagnóstico del
27-11 contó 17 botones «sin manejador» y 34 «ROTO», en un `botones.csv` que no quedó
en el repositorio. `tools/radiografia_botones.py` lo rehace: lee cada página con los
scripts que de verdad carga y dice de cada botón cómo funciona.

Lo que se encontró al rehacerlo: los 762 botones de las seis páginas tienen manejador.
La primera lectura marcó 15 «sin manejador», y todos estaban conectados de dos formas
que la lectura no veía:
- con una marca `data-…` sin valor (`<button data-cancelar>`), que el código busca con
  `querySelector('[data-cancelar]')`;
- por el código que pinta el botón, que justo después lo busca y lo conecta
  (`chip.querySelector('button').addEventListener(...)`).

Con eso, ninguno quedó sin manejador ni ROTO (ninguna función que la página no cargue).
Esta prueba cuida que siga así: un botón nuevo sin manejador, o uno que llame a una
función que su página no carga, la hace fallar.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radiografia_botones as rb  # noqa: E402


def test_ningun_boton_roto_ni_sin_manejador():
    inicio = time.perf_counter()
    botones = rb.radiografia(RAIZ)
    malos = [
        f"{b.archivo}:{b.linea} «{b.texto}» ({b.como}: {b.detalle})"
        for b in botones
        if b.como in ("ROTO", "sin manejador")
    ]
    assert not malos, (
        "Botones que no hacen nada o que llaman a lo que su página no carga: " + "; ".join(malos)
    )
    assert len(botones) > 500, "la lectura no encontró los botones: revise radiografia_botones"
    assert time.perf_counter() - inicio < 20


def test_un_boton_sin_manejador_se_ve(tmp_path):
    (tmp_path / "static").mkdir()
    (tmp_path / "static" / "index.html").write_text(
        "<html><body><button type='button' id='nadie'>Muerto</button>"
        "<button type='button' onclick='noExiste()'>Roto</button>"
        "<button type='button' data-cancelar>Cancelar</button>"
        "<script>document.querySelector('[data-cancelar]').onclick = function(){};</script>"
        "</body></html>",
        encoding="utf-8",
    )
    como = {b.texto: b.como for b in rb.radiografia(tmp_path)}
    assert como == {"Muerto": "sin manejador", "Roto": "ROTO", "Cancelar": "por delegación"}
