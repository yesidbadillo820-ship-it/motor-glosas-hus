"""El navegador no traduce el motor (05-10-2026, factura HUS0000549506).

Yesid mandó la pantalla de su prueba y la segunda copia venía traducida por
Chrome: «TAZAS: 903809» (CUPS), «Defensor» (Defender), «F. Radiación», y la
fecha «01-04-2026» de la tabla de soportes convertida en «04-01-2026». Lo grave
es que «Copiar texto» copia lo que se ve en pantalla: lo traducido.

Un escrito que se radica no se traduce. Cada página del motor y cada ventana
de impresión lo declaran: `translate="no"` en la etiqueta <html> y la etiqueta
`<meta name="google" content="notranslate">`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINAS = [
    "static/index.html",
    "static/importar-masiva.html",
    "static/importar-recepcion.html",
    "static/preauditoria.html",
    "static/v2.html",
]


@pytest.mark.parametrize("pagina", PAGINAS)
def test_la_pagina_le_dice_al_navegador_que_no_la_traduzca(pagina):
    cabeza = (RAIZ / pagina).read_text(encoding="utf-8")[:1500]
    assert re.search(r'<html lang="es" translate="no">', cabeza), pagina
    assert '<meta name="google" content="notranslate">' in cabeza, pagina


def test_las_ventanas_de_impresion_tampoco_se_traducen():
    """El PDF radicable y el consolidado salen de ventanas que arma el motor."""
    html = (RAIZ / "static/index.html").read_text(encoding="utf-8")
    ventanas = re.findall(r"""['"](?:<!DOCTYPE html>)?<html[^>]*>""", html)
    # Eran 8 hasta el 06-10-2026; se quitó la del acta «multi-glosa» de
    # Conciliación (pedido de Yesid: un solo camino, el de la mesa). El 08-10
    # se quitó la del botón «📄 PDF» del detalle de la glosa: imprimía el
    # dictamen crudo, con los avisos del motor, y ahora baja el PDF radicable
    # del servidor.
    assert len(ventanas) >= 6, "se esperaban las ventanas de impresión del motor"
    sin_bloqueo = [v for v in ventanas if 'translate="no"' not in v]
    assert not sin_bloqueo, sin_bloqueo
