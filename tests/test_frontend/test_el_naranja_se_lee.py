"""El naranja del motor se lee (06-10-2026).

Decisión de Yesid, 06-10: «¿Se oscurece un poco el naranja del motor? sí».

El naranja del motor (`--c-amber`) era #E65100. Como letra daba 3,79 a 1 sobre
blanco y 3,46 sobre su propio fondo claro (#FFF3E0), que es donde más se usa:
la pestaña activa del menú, los días por vencer y el riesgo medio. Para leer
bien hace falta por lo menos 4,5 a 1. Ahora es #C44500: el mismo tono, un poco
más oscuro.

En modo oscuro se queda el de antes, porque sobre fondo oscuro un naranja más
oscuro se lee peor. En el resultado, que también en modo oscuro es papel
claro, va el nuevo. Y las páginas sueltas que cargan `sinac-ds.css` sin la
paleta de la casa lo reciben por el color de respaldo.
"""

from __future__ import annotations

import colorsys
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"
DS = RAIZ / "static" / "sinac-ds.css"
VIEJO = "#E65100"


def _luminancia(color: str) -> float:
    def canal(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(a: str, b: str) -> float:
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _tono_y_luz(color: str) -> tuple[float, float]:
    r, g, b = (int(color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4))
    tono, luz, _ = colorsys.rgb_to_hls(r, g, b)
    return tono * 360, luz


def _token(selector: str, token: str, css: str | None = None) -> list[str]:
    """Los valores de `token` en las reglas cuyo selector es exactamente
    `selector`. El selector es el último renglón antes de la llave: lo de más
    arriba son comentarios, o el HTML que va antes del primer estilo."""
    css = css if css is not None else INDEX.read_text(encoding="utf-8")
    valores = []
    for sel, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        renglones = re.sub(r"/\*.*?\*/", "", sel, flags=re.S).strip().splitlines()
        if renglones and renglones[-1].strip() == selector:
            valores += re.findall(re.escape(token) + r"\s*:\s*(#[0-9A-Fa-f]{6})", cuerpo)
    return valores


def _naranja() -> str:
    valores = _token(":root", "--c-amber")
    assert len(valores) == 1, f"--c-amber en :root: {valores}"
    return valores[0]


def test_se_lee_sobre_blanco_y_sobre_su_fondo_claro():
    naranja = _naranja()
    (fondo_claro,) = _token(":root", "--c-amber-light")
    for fondo in ("#FFFFFF", "#F8FAFC", fondo_claro):
        assert _contraste(naranja, fondo) >= 4.5, (
            f"{naranja} sobre {fondo}: {_contraste(naranja, fondo):.2f} a 1"
        )


def test_el_de_antes_no_se_leia():
    """Se deja medido para que se vea por qué se cambió."""
    assert round(_contraste(VIEJO, "#FFFFFF"), 2) == 3.79


def test_es_el_mismo_tono_un_poco_mas_oscuro():
    tono, luz = _tono_y_luz(_naranja())
    tono_viejo, luz_viejo = _tono_y_luz(VIEJO)
    assert abs(tono - tono_viejo) < 2, "cambió el tono, no solo la luz"
    assert luz_viejo - 0.10 < luz < luz_viejo, "no es «un poco» más oscuro"


def test_en_modo_oscuro_se_queda_el_de_antes():
    assert _token("body.dark", "--c-amber") == [VIEJO]


def test_el_resultado_es_papel_y_lleva_el_nuevo():
    assert _token("body.dark #p-analizar .result-area", "--c-amber") == [_naranja()]


def test_las_paginas_sueltas_lo_reciben_por_el_respaldo():
    ds = DS.read_text(encoding="utf-8")
    m = re.search(r"--sds-amber:\s*var\(--c-amber,\s*(#[0-9A-Fa-f]{6})\)", ds)
    assert m and m.group(1) == _naranja()
