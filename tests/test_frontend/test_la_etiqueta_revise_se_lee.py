"""La etiqueta «Revise» se lee (14-10-2026).

La caja «N puntos para revisar antes de radicar» lleva la etiqueta «Revise»:
letra --sds-revisar sobre --sds-revisar-bg (el ámbar claro --c-amber-light).
Con #A67500 el contraste era 3,71 y el mínimo de la pantalla es 4,5; lo
encontró la prueba de la pantalla de verdad cuando el motor empezó a avisar
«el escrito no dice el valor objetado». Esta prueba no necesita navegador:
lee los colores de las hojas de estilo y hace la cuenta.
"""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _luminancia(hexa: str) -> float:
    hexa = hexa.lstrip("#")
    canales = [int(hexa[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contraste(a: str, b: str) -> float:
    claro, oscuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def _token(texto: str, nombre: str) -> str:
    m = re.search(rf"{re.escape(nombre)}\s*:\s*(#[0-9A-Fa-f]{{6}})", texto)
    assert m, f"no se encontró {nombre}"
    return m.group(1)


def test_revise_tiene_el_contraste_minimo_sobre_su_fondo():
    css = (RAIZ / "static" / "sinac-ds.css").read_text(encoding="utf-8")
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    letra = _token(css, "--sds-revisar")
    assert "--sds-revisar-bg:      var(--sds-amber-bg)" in css
    assert "var(--c-amber-light, #FFF3E0)" in css
    fondo = _token(html, "--c-amber-light")
    assert _contraste(letra, fondo) >= 4.5, (letra, fondo, round(_contraste(letra, fondo), 2))
    assert _contraste(letra, "#FFFFFF") >= 4.5
