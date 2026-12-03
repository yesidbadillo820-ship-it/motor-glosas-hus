"""La ficha de la Bandeja pinta el reloj de los cinco hitos (F1, PU-30).

Lo que se cuida:
  · la ficha pide `/bandeja-glosas/{id}/reloj` y, con la bandera apagada
    («encendido: false»), no pinta nada (PU-30.5);
  · si la ruta falla, lo dice en la ficha: no se queda callada;
  · los plazos de la entidad van en gris: no prenden la alarma del HUS
    (PU-30.3);
  · no se inventan colores: los del reloj son las chapas del plazo de siempre.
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


def test_la_ficha_pide_el_reloj_y_lo_deja_en_su_sitio():
    assert '<div id="fx-reloj"></div>' in JS
    assert "cargarReloj(caja, f);" in JS
    cargar = _funcion("cargarReloj")
    assert "'/bandeja-glosas/' + f.id + '/reloj'" in cargar


def test_con_la_bandera_apagada_no_pinta_nada():
    cargar = _funcion("cargarReloj")
    assert "r && r.encendido ? pintarReloj(r) : ''" in cargar


def test_si_la_ruta_falla_lo_dice():
    cargar = _funcion("cargarReloj")
    assert ".catch(" in cargar
    assert "No se pudo leer el reloj de la factura" in cargar


def test_los_de_la_entidad_van_en_gris():
    chapa = _funcion("chapaDelHito")
    # Solo los del HUS que corren usan el plazo con su color de aviso.
    assert "h.de_quien === 'HUS' && (h.estado === 'corriendo' || h.estado === 'vencido')" in chapa
    assert "'gris'" in chapa


def test_el_reloj_no_trae_colores_nuevos():
    bloque = CSS[CSS.index("/* F1 (02-12-2026)") :]
    bloque = bloque[: bloque.index("\n.fx-datos")]
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgb|background|color:", bloque)


def test_cada_estado_del_hito_tiene_su_nombre():
    for estado in (
        "corriendo",
        "vencido",
        "a_tiempo",
        "tarde",
        "sin_dato",
        "no_aplica",
        "cerrado_sin_fecha",
        "sin_fecha_de_pago",
    ):
        assert f"{estado}: '" in JS, estado
