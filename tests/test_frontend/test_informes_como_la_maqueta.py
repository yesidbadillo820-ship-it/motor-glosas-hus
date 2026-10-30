"""La pantalla Informes de la página nueva, con su maqueta (29-10-2026).

Las cifras vienen de `GET /informes/gestion` (sus pruebas están en
`tests/test_api/test_informe_de_gestion.py`). Aquí se cuida la pantalla:
· PN-04, «no queremos quitar botones»: los informes que ya se bajaban siguen;
· los filtros y el Excel piden la ruta con los mismos filtros;
· la tabla por gestor sale solo si el motor la manda (coordinación);
· cada cifra dice de dónde sale (mandamiento 10);
· la gráfica tiene su lectura con el teclado y su tabla;
· en el SVG la mira se esconde con display: el atributo «hidden» no esconde
  nada en un SVG, y la mira se veía suelta arriba a la izquierda (lo mostró la
  foto del 29-10).
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PANTALLAS = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
INFORMES = PANTALLAS[
    PANTALLAS.index("// ════════ Informes") : PANTALLAS.index("V2.pantalla('plazos'")
]

DE_SIEMPRE = (
    "/glosas/exportar-xlsx",
    "/exportar/dgh",
    "/preauditoria/consolidado/export.xlsx",
    "/preauditoria/estadisticas/informe.xlsx",
    "/radicacion-y/descargar",
    "/agenda-conciliaciones/exportar.xlsx",
    "/informes/ejecutivo-mensual",
)


def test_no_se_quito_ningun_informe_de_los_que_ya_se_bajaban():
    faltan = [r for r in DE_SIEMPRE if r not in INFORMES]
    assert not faltan, f"Informes perdió: {faltan}"


def test_las_cifras_y_el_excel_salen_de_la_misma_ruta_con_los_mismos_filtros():
    assert "api('/informes/gestion?' + consulta(f))" in INFORMES
    assert "api('/informes/gestion.xlsx?' + consulta(f), { blob: true })" in INFORMES
    # La entidad es la de la barra de arriba, como en Inicio y la bandeja.
    assert "poner('entidad', V2.entidad())" in INFORMES
    # El gestor solo lo manda coordinación (el motor tampoco lo aplica a otros).
    assert "if (V2.esCoordinacion()) poner('gestor', f.gestor)" in INFORMES


def test_la_tabla_por_gestor_sale_solo_si_el_motor_la_manda():
    assert "if (d.por_gestor) porGestor(" in INFORMES
    assert '(d.por_gestor ? \'<section class="v2-panel inf-gestores"' in INFORMES


def test_cada_tarjeta_dice_de_donde_sale():
    tarjetas = re.findall(r"V2\.tarjeta\(\{(.*?)\}\)", INFORMES, re.S)
    assert len(tarjetas) == 4
    for t in tarjetas:
        assert "fuente: FUENTE + '" in t, t[:80]
    assert "Cómo se cuenta cada cifra" in INFORMES


def test_la_grafica_se_lee_con_el_teclado_y_tiene_su_tabla():
    assert 'tabindex="0"' in INFORMES and "ArrowLeft" in INFORMES and "ArrowRight" in INFORMES
    assert "Ver como tabla" in INFORMES and "tablaDelTiempo(" in INFORMES
    # La lectura se escribe con textContent (los nombres no se pegan como HTML).
    assert "lectura.textContent = ''" in INFORMES and "titulo.textContent" in INFORMES


def test_la_mira_del_svg_se_esconde_con_display():
    svg = INFORMES[INFORMES.index('\'<svg class="inf-svg"') : INFORMES.index("'</svg>")]
    assert " hidden" not in svg, "en un SVG «hidden» no esconde: se ve la mira suelta"
    assert svg.count('style="display:none"') == 3


def test_las_lineas_tienen_su_color_en_claro_y_en_oscuro():
    assert re.search(r":root \{ --inf-serie-1: #2563eb; --inf-serie-2: #16a34a; \}", CSS)
    assert "body.dark { --inf-serie-1: #3b82f6; }" in CSS
