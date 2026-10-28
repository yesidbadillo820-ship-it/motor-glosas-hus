"""Los temas de temporada no dejan los botones ni los títulos sin leerse.

26-10-2026. Del 25 al 31 de octubre la pantalla se pinta con el tema de
Halloween: el botón principal quedaba naranja #ea580c con letra blanca, con
3,56 de contraste (el mínimo es 4,5). Lo encontró
tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py porque ese día
el tema estaba activo; los demás temas no los mira nadie hasta su fecha. El
del 20 de Julio, amarillo #eab308, daba 1,92.

Esta prueba mira todos los temas a la vez: el tono con el que se pintan la
letra y los botones tiene que leerse sobre blanco.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[2] / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
# 28-10-2026: el catálogo de los temas vive en static/temas-festivos.js, que
# usan el motor y la Pre-auditoría.
_JS = (STATIC / "temas-festivos.js").read_text(encoding="utf-8")
_BLOQUE = _JS[
    _JS.index("var TEMAS_FESTIVOS = {") : _JS.index("\n};\n", _JS.index("var TEMAS_FESTIVOS = {"))
]
TEMAS = {
    m.group(1): (m.group(2), m.group(3))
    for m in re.finditer(
        r"^\s{2}(\w+):\s*\{[^\n]*?color:'(#[0-9a-fA-F]{6})'(?:, fuerte:'(#[0-9a-fA-F]{6})')?",
        _BLOQUE,
        re.M,
    )
}


def _luz(h: str) -> float:
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contraste(a: str, b: str = "#ffffff") -> float:
    la, lb = _luz(a), _luz(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_se_leyeron_todos_los_temas():
    assert {"halloween", "independencia", "madre", "navidad", "lanzamiento"} <= set(TEMAS)
    assert len(TEMAS) >= 10


@pytest.mark.parametrize("tema", sorted(TEMAS))
def test_la_letra_y_los_botones_se_leen(tema):
    color, fuerte = TEMAS[tema]
    tono = fuerte or color
    assert _contraste(tono) >= 4.5, f"{tema}: {tono} da {_contraste(tono):.2f} sobre blanco"


def test_los_botones_y_los_titulos_usan_el_tono_fuerte():
    i = HTML.index("function _aplicarColoresTema(")
    cuerpo = HTML[i : HTML.index("\n}\n", i)]
    assert "var f = tema.fuerte || c;" in cuerpo
    assert "'.btn-primary,button.btn-primary{background:' + f" in cuerpo
    assert "'body:not(.dark) .page-title{color:' + f" in cuerpo
    # En modo oscuro el color vivo es el que se lee.
    assert "'body.dark .page-title{color:' + c" in cuerpo
