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


# ── 11-11-2026: lo que salió en la prueba en vivo de «7 · Informes» ─────────
# Yesid: «y sigue con las correciones y mejoras y si algo me recomeindas hazlo
# de la mejor manera». Las cifras se prueban en test_informe_de_gestion.py;
# aquí, lo que se ve. Las funciones se corren con Node tal cual están en la
# página, para que la prueba falle si cambian ellas y no un comentario.

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

import pytest  # noqa: E402

SIN_COMENTARIOS = re.sub(r"^\s*//.*$", "", INFORMES, flags=re.M)


def _de_informes(nombre: str) -> str:
    """Una función de la pantalla (van metidas dos espacios dentro del archivo)."""
    i = INFORMES.index(f"  function {nombre}(")
    fin_del_renglon = INFORMES.index("\n", i)
    if INFORMES[i:fin_del_renglon].rstrip().endswith("}"):  # de un solo renglón
        return INFORMES[i:fin_del_renglon] + "\n"
    return INFORMES[i : INFORMES.index("\n  }\n", i) + 5]


def _lista(nombre: str) -> str:
    i = INFORMES.index(f"  var {nombre} = [")
    return INFORMES[i : INFORMES.index("\n  ];\n", i) + 6]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


_V2_DE_MENTIRAS = """
var SESION = {coordinacion: true, edita: true, entidad: ''};
function esc(v){ return String(v == null ? '' : v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function api(ruta){ return ruta; }
var V2 = {
  esCoordinacion: function(){ return SESION.coordinacion; },
  puedeEditar: function(){ return SESION.edita; },
  entidad: function(){ return SESION.entidad; },
  fechaDia: function(iso){ return iso.split('-').reverse().join('/'); },
};
"""


def test_el_filtro_de_gestor_ofrece_a_todos_los_de_la_tabla():
    # Se llenaba solo con los que tienen correo: los que están por el nombre que
    # vino en el Excel (12 de 20 renglones en la prueba) no se podían escoger.
    assert "if (g.clave) gestoresVistos[g.clave] = g.gestor;" in INFORMES
    assert "gestoresVistos[g.correo]" not in INFORMES
    s = _node(
        _V2_DE_MENTIRAS
        + "var gestoresVistos = {'ana@ejemplo.test': 'Ana', 'nombre:ZOILA <b>': 'Zoila <b>'};\n"
        + _de_informes("opciones")
        + _de_informes("llenarGestores")
        + "var sel = {innerHTML: ''};\n"
        + "llenarGestores(sel, 'nombre:ZOILA <b>');\n"
        + "console.log(JSON.stringify(sel.innerHTML));"
    )
    assert s.startswith('<option value="">Todos los gestores</option>')
    assert '<option value="ana@ejemplo.test">Ana</option>' in s
    assert '<option value="nombre:ZOILA &lt;b&gt;" selected>Zoila &lt;b&gt;</option>' in s
    assert s.index(">Ana<") < s.index(">Zoila")


def _impreso(sesion: dict, filtros: dict, datos: dict) -> list[str]:
    return _node(
        _V2_DE_MENTIRAS
        + f"SESION = {json.dumps(sesion)};\n"
        + "var gestoresVistos = {'nombre:ZOILA': 'Zoila Pérez'};\n"
        + _lista("CAUSALES")
        + "var ESTADOS = [['sin_contestar', 'Sin contestar'], ['contestadas', 'Contestadas'],"
        + " ['ratificadas', 'Ratificadas']];\n"
        + _de_informes("filtrosEnPalabras")
        + f"console.log(JSON.stringify(filtrosEnPalabras({json.dumps(filtros)}, {json.dumps(datos)})));"
    )


def test_lo_impreso_dice_de_que_entidad_gestor_causal_y_estado_es():
    # El papel traía el período, pero no de qué era: los filtros no se imprimen.
    partes = _impreso(
        {"coordinacion": True, "edita": True, "entidad": "NUEVA EPS"},
        {"gestor": "nombre:ZOILA", "familia": "TA", "estado": "sin_contestar"},
        {"desde": "2026-11-01", "hasta": "2026-11-11", "alcance": "todas"},
    )
    assert partes == [
        "Informe de gestión",
        "Período: del 01/11/2026 al 11/11/2026",
        "Entidad: NUEVA EPS",
        "Gestor: Zoila Pérez",
        "Causal: TA · Tarifas",
        "Estado: Sin contestar",
    ]
    assert (
        "'<p class=\"inf-impreso\">' + esc(filtrosEnPalabras(f, d).join(' · ')) + '</p>'"
        in INFORMES
    )


def test_lo_impreso_por_un_gestor_dice_que_son_solo_sus_glosas():
    partes = _impreso(
        {"coordinacion": False, "edita": True, "entidad": ""},
        {"gestor": "", "familia": "", "estado": ""},
        {"desde": "", "hasta": "", "alcance": "mias"},
    )
    assert partes == [
        "Informe de gestión",
        "Período: todo lo guardado",
        "Entidad: todas",
        "Causal: todas",
        "Estado: todos",
        "Solo las glosas de quien lo imprime",
    ]


def test_al_imprimir_no_salen_los_filtros_ni_los_otros_informes():
    assert ".inf-impreso { display: none; }" in CSS
    impresion = CSS[CSS.index(".inf-impreso { display: none; }") :]
    impresion = impresion[impresion.index("@media print {") : impresion.index("}\n}") + 3]
    assert (
        ".inf-filtros, .inf-tabla-vista, .inf-no-imprimir { display: none !important; }"
        in impresion
    )
    assert ".inf-impreso { display: block;" in impresion
    # «Otros informes para bajar» y «Informe ejecutivo del mes» van dentro de lo
    # que no se imprime: eran botones en el papel.
    caja = INFORMES[INFORMES.index("'<div class=\"inf-no-imprimir\">'") :]
    caja = caja[: caja.index("V2.pintarIconos(cont);")]
    assert "Otros informes para bajar" in caja and "Informe ejecutivo del mes" in caja


def _tarjetas_para(edita: bool) -> list[str]:
    return _node(
        _V2_DE_MENTIRAS
        + f"SESION.edita = {json.dumps(edita)};\n"
        + _de_informes("losQueTrabajan")
        + _lista("DESCARGAS")
        + "console.log(JSON.stringify(DESCARGAS.filter(function (d) { return !(d[4] && !d[4]()); })"
        + ".map(function (d) { return d[0]; })));"
    )


def test_al_de_solo_consulta_no_se_le_ofrece_lo_que_el_motor_le_niega():
    # Veía las seis tarjetas, y en dos el motor le contestaba «Se requiere rol
    # AUDITOR o superior».
    todas = _tarjetas_para(True)
    consulta = _tarjetas_para(False)
    assert len(todas) == 6 and len(consulta) == 4
    assert set(todas) - set(consulta) == {"Informe de la pre-auditoría", "Lo radicado en Y:"}
    # La pantalla usa esa misma cuenta al pintar.
    assert "if (d[4] && !d[4]()) return '';" in INFORMES
    assert "function losQueTrabajan() { return V2.puedeEditar(); }" in INFORMES


def test_la_tarjeta_del_formato_dgh_dice_las_columnas_que_el_archivo_trae():
    from app.services.exportar_dgh import COLUMNAS_DGH

    dicho = re.search(r"en las (\d+) columnas que el motor arma para Dinámica Gerencial", INFORMES)
    assert dicho, "la tarjeta «Formato DGH» ya no dice cuántas columnas trae"
    assert int(dicho.group(1)) == len(COLUMNAS_DGH) == 25
    assert "(26 columnas)" not in SIN_COMENTARIOS


def test_cada_cifra_dice_de_donde_sale_en_claro():
    # Decía «GET /informes/gestion · suma de valor_objetado», que no le dice
    # nada a quien no programa.
    assert "var FUENTE = 'las glosas del período';" in INFORMES
    fuentes = re.findall(r"fuente: FUENTE \+ '([^']*)'", INFORMES)
    assert len(fuentes) == 4
    for f in fuentes:
        assert f.startswith(": ")
        for jerga in ("GET", "/informes", "valor_", "_"):
            assert jerga not in f, f
    assert "Pase el mouse sobre una cifra para ver de dónde sale." in INFORMES


def test_las_fechas_al_reves_se_voltean_tambien_en_las_casillas():
    # El motor las voltea y cuenta bien, pero las casillas se quedaban como se
    # escribieron: la pantalla mostraba un período y contaba otro.
    bloque = INFORMES[INFORMES.index("if (d.fechas_volteadas && f.periodo === 'fechas') {") :]
    bloque = bloque[: bloque.index("pintar(cont, cuerpo, d, f);")]
    assert "f.desde = d.desde;" in bloque and "f.hasta = d.hasta;" in bloque
    assert "guardarFiltros(f);" in bloque
    assert "cont.querySelector('#inf-desde').value = f.desde;" in bloque
    assert "cont.querySelector('#inf-hasta').value = f.hasta;" in bloque
    assert "V2.aviso('Las fechas estaban al revés" in bloque


def test_las_anuladas_se_dicen_aparte_y_no_se_suman():
    assert "'Aparte hay ' + V2.num(d.anuladas.glosas)" in INFORMES
    assert "' en ninguna cifra de esta pantalla.'" in INFORMES
    assert "<p class=\"v2-tenue inf-nota inf-anuladas\">' + esc(anuladas) + '</p>" in INFORMES
    # También cuando el período no tiene nada más: no se queda callado.
    vacio = INFORMES[INFORMES.index("if (!t.glosas) {") :]
    assert "(anuladas ? anuladas + ' ' : '')" in vacio[: vacio.index("return;")]


def test_como_se_cuenta_explica_las_cifras_nuevas():
    cuenta = dict(
        re.findall(r"\['([^']+)', '([^']+)'\]", _lista("COMO_SE_CUENTA")),
    )
    assert set(cuenta) >= {
        "Período",
        "Glosado",
        "Anuladas",
        "Contestado",
        "A tiempo",
        "Efectividad",
        "Por gestor",
    }
    assert "aceptada en parte" in cuenta["Contestado"]
    assert "Sin nada decidido, no hay porcentaje" in cuenta["Efectividad"]
    assert "una fila por persona" in cuenta["Por gestor"]


def test_el_informe_ejecutivo_ya_no_cuenta_distinto_que_la_pantalla():
    # La nota decía que el ejecutivo contaba lo recuperado «como glosado menos
    # aceptado». Ahora sale de la misma cuenta, y al gestor le dice que es lo suyo.
    assert "glosado menos aceptado" not in SIN_COMENTARIOS
    assert "con las mismas cifras de esta pantalla para el mes escogido" in INFORMES
    assert (
        "(V2.esCoordinacion() || V2.sesion.rol === 'VIEWER' ? '.' : ': solo sus glosas.')"
        in INFORMES
    )


def test_lo_radicado_en_y_dice_donde_se_arma():
    assert (
        "Se arma con «Generar informe», en 3 · Enviar → Radicar respuestas en portales." in INFORMES
    )
