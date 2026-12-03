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

03-12-2026: la lectura tenía tres puntos ciegos, y contaba 787 botones. Ahora cuenta
888, todos con manejador:
- 89 botones con su dibujo adentro (un `<svg>`) no se leían: el `</button>` quedaba a
  más de 120 letras. Casi todos son de la cabecera de `index.html`;
- miraba una lista fija de seis páginas: `presentacion-ia.html` y
  `terapia-fisica-paciente-encamado.html` no entraban, ni la que se agregue mañana;
- no veía los botones que el código crea (`createElement('button')`, 9) ni lo que se
  porta como botón (`role="button"`, 2).
Abajo, una prueba de cada uno.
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
    # 888 el 03-12-2026. Sin los 89 que llevan dibujo serían 799: si la lectura vuelve a
    # saltárselos, esto lo dice.
    assert len(botones) >= 800, "la lectura no encontró los botones: revise radiografia_botones"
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


def _pagina(tmp_path, nombre: str, html: str):
    (tmp_path / "static").mkdir(exist_ok=True)
    (tmp_path / "static" / nombre).write_text(html, encoding="utf-8")


def test_un_boton_con_su_dibujo_se_lee(tmp_path):
    """El `</button>` a más de 120 letras: antes no se leía, y no lo decía."""
    dibujo = "<svg viewBox='0 0 24 24'>" + "<path d='M4 7h16M4 12h16'/>" * 12 + "</svg>"
    _pagina(
        tmp_path,
        "index.html",
        f"<button type='button' onclick='noExiste()'>{dibujo}Menú</button>",
    )
    (boton,) = rb.radiografia(tmp_path)
    assert (boton.como, boton.texto) == ("ROTO", "Menú")


def test_una_pagina_nueva_entra_sola(tmp_path):
    _pagina(tmp_path, "pagina-nueva.html", "<button type='button'>Muerto</button>")
    (tmp_path / "static" / "v2").mkdir()
    (tmp_path / "static" / "v2" / "otra.html").write_text(
        "<button type='button'>Otro</button>", encoding="utf-8"
    )
    como = {(b.pagina, b.texto): b.como for b in rb.radiografia(tmp_path)}
    assert como == {
        ("static/pagina-nueva.html", "Muerto"): "sin manejador",
        ("static/v2/otra.html", "Otro"): "sin manejador",
    }


def test_los_botones_que_crea_el_codigo_y_los_de_rol_boton(tmp_path):
    _pagina(
        tmp_path,
        "index.html",
        "<div role='button' tabindex='0' onclick='noExiste()' title='Vencidas'>3</div>"
        "<script>\n"
        "var b = document.createElement('button');\n"
        "b.textContent = 'Reintentar';\n"
        "b.onclick = function () {};\n"
        "var x = document.createElement('button');\n"
        "x.setAttribute('aria-label', 'Cerrar');\n"
        "var y = document.createElement('button');\n"
        "y.textContent = 'Seguir';\n"
        "y.addEventListener('click', function () {});\n"
        "</script>",
    )
    como = {b.texto: b.como for b in rb.radiografia(tmp_path)}
    assert como == {
        "3": "ROTO",
        "Reintentar": "por el código que lo crea",
        "Cerrar": "sin manejador",
        "Seguir": "por el código que lo crea",
    }
