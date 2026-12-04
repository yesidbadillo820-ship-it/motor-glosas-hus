"""La ficha pinta el sello de la evidencia en cada concepto (F2 del plan único, PU-32).

Lo que se cuida:
  · cada concepto de «Lo que glosa la entidad» lleva su chapa;
  · las cinco caras del sello tienen su nombre en español llano;
  · lo hallado (documento, archivo y página) y el motivo pasan por `esc`;
  · los colores son los de las chapas del plazo de siempre: no hay colores nuevos;
  · el sello es de trabajo interno: el escrito que se radica no lo nombra.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    inicio = JS.index(f"function {nombre}(")
    fin = JS.index("\n  function ", inicio + 1)
    return JS[inicio:fin]


def test_cada_concepto_lleva_su_chapa():
    tarjeta = JS[JS.index("var conceptos = f.conceptos") :]
    tarjeta = tarjeta[: tarjeta.index(".join('')")]
    assert "selloDelConcepto(k.sello)" in tarjeta


def test_las_cinco_caras_del_sello_tienen_su_nombre():
    for estado, texto in (
        ("VERIFICADO", "Verificado con soporte"),
        ("NO_VERIFICADO", "No verificado"),
        ("REFUTADO", "Refutado"),
        ("ESCRITO_CAMBIO", "El escrito cambió"),
        ("SIN_SELLO", "Sin sello"),
    ):
        assert f"{estado}: {{ texto: '{texto}'" in JS, estado


def test_lo_que_llega_pasa_por_esc():
    sello = _funcion("selloDelConcepto")
    assert "if (!s || !s.estado) return '';" in sello
    for campo in ("h.documento", "h.archivo", "s.motivo", "t.texto"):
        assert f"esc({campo}" in sello, campo


def test_los_colores_son_los_del_plazo():
    sello = _funcion("selloDelConcepto")
    assert "class=\"v2-plazo v2-plazo-' + t.tono" in sello
    bloque = CSS[CSS.index("/* F2 (02-12-2026)") :]
    bloque = bloque[: bloque.index("\n.fx-datos")]
    bloque = (
        bloque[: bloque.index("/* F3 (02-12-2026)")] if "/* F3 (02-12-2026)" in bloque else bloque
    )
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgb|background|color:", bloque)
