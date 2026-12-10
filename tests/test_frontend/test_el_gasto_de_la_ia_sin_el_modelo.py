"""P-208 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54. Hágalas con su prueba y
en PR en borrador»). Aplicar la regla del 06-10: coordinación ve el gasto de la IA
sin el nombre del modelo.

El motor ya no le manda el desglose por modelo a coordinación
(`tests/test_api/test_metricas_ia_endpoint.py`). Estas pruebas miran que la página
no deje el hueco en blanco: dice que ese detalle lo ve administración.
"""

from __future__ import annotations

import re
from pathlib import Path

INDEX = Path(__file__).resolve().parents[2] / "static" / "index.html"
NOTA = "El detalle por modelo de IA lo ve administración."


def _funcion(nombre: str) -> str:
    html = INDEX.read_text(encoding="utf-8")
    m = re.search(r"(?:async\s+)?function\s+" + re.escape(nombre) + r"\s*\(", html)
    assert m, f"no encontré la función {nombre} en static/index.html"
    fin = re.search(r"\n(?:async\s+)?function\s+\w+\s*\(", html[m.end() :])
    return html[m.start() : m.end() + (fin.start() if fin else len(html))]


def test_informes_dice_quien_ve_los_modelos():
    cuerpo = _funcion("cargarMetricasIa")
    assert "d.ve_los_modelos === false" in cuerpo
    assert NOTA in cuerpo


def test_gobierno_de_la_ia_dice_quien_ve_los_modelos():
    cuerpo = _funcion("gobPintar")
    assert "d.ve_los_modelos === false" in cuerpo
    assert NOTA in cuerpo


def test_lo_que_costo_una_glosa_no_pinta_un_signo_de_pregunta():
    # La de administración (`gastoDeIaHtml`) sí trae el modelo: allá se queda igual.
    cuerpo = _funcion("verMetricasIaGlosa")
    assert "/sistema/metricas-ia/por-glosa/" in cuerpo
    assert "escHtml(c.modelo || (d.ve_los_modelos === false ? 'IA' : '?'))" in cuerpo
    assert "escHtml(c.modelo||'?')" not in cuerpo
