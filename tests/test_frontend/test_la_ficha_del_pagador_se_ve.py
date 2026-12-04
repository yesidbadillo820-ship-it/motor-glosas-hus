"""La ficha de la glosa pinta lo que exige la entidad (F3 del plan único).

Lo que se cuida:
  · la tarjeta va en la ficha, debajo de «El caso», con su estado de carga;
  · pide `/bandeja-glosas/{id}/ficha-del-pagador`;
  · debajo de cada dato va el archivo de donde salió;
  · «Sin ficha» se dice, con dónde se buscó: ni tarjeta vacía ni error;
  · si la ruta falla, lo dice en la tarjeta: no se queda callada;
  · todo lo que llega pasa por `esc`, y el CSS no trae colores nuevos.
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


def test_la_tarjeta_va_debajo_de_el_caso_y_arranca_cargando():
    caso = JS.index("<h3>El caso</h3>")
    tarjeta = JS.index('id="fx-pagador"')
    valores = JS.index("<h3>Los valores</h3>")
    assert caso < tarjeta < valores
    trozo = JS[tarjeta:valores]
    assert "V2.cargando('Leyendo la ficha de la entidad…')" in trozo
    assert "cargarFichaDelPagador(caja, f);" in JS


def test_pide_la_ficha_del_pagador_de_la_glosa():
    cargar = _funcion("cargarFichaDelPagador")
    assert "'/bandeja-glosas/' + f.id + '/ficha-del-pagador'" in cargar
    assert "if (!sitio.isConnected) return;" in cargar


def test_debajo_de_cada_dato_va_su_archivo():
    renglon = _funcion("renglonDeLaFicha")
    assert "esc(r.texto)" in renglon
    assert "esc(r.archivo)" in renglon
    assert "esc(r.detalle)" in renglon


def test_sin_ficha_lo_dice_con_donde_se_busco():
    pintar = _funcion("pintarFichaDelPagador")
    assert "if (!d.con_ficha)" in pintar
    assert "esc(d.sin_ficha || 'Sin ficha.')" in pintar
    assert "d.revisados.map(esc)" in pintar
    # Un campo sin renglones dice por qué, no queda en blanco.
    assert "esc(c.sin_dato || 'Sin dato.')" in pintar


def test_si_la_ruta_falla_lo_dice():
    cargar = _funcion("cargarFichaDelPagador")
    assert ".catch(" in cargar
    assert "No se pudo leer la ficha de la entidad" in cargar


def test_los_avisos_van_arriba_y_escapados():
    pintar = _funcion("pintarFichaDelPagador")
    assert "(d.avisos || []).map(function (a)" in pintar
    assert "esc(a)" in pintar


def test_la_tarjeta_no_trae_colores_nuevos():
    bloque = CSS[CSS.index("/* F3 (02-12-2026)") :]
    bloque = bloque[: bloque.index("\n.fx-datos")]
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgb|background|color:", bloque)
