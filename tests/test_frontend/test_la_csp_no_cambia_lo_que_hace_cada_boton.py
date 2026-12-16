"""La CSP de «Analizar glosa» no cambia lo que hace cada botón (16-12-2026).

El PR #1533 («Analizar glosa: quitar manejadores en línea para la CSP en modo aviso») pasó
los `onclick` de la pantalla a `data-pa-accion`, que atiende `static/csp-analizar.js`. Dijo
«sin cambiar el comportamiento», pero la batería del 16-12 encontró tres daños:
- el menú del gestor dejó de plegarse. Varias partes de la página buscaban el botón del
  menú por el texto de su `onclick`, y el de «Analizar glosa» ya no lo tenía. Por lo mismo,
  el buscador rápido, los atajos y los enlaces no abrían «Analizar glosa»;
- «Detener» y «Seguir con los que faltan» del lote seguían con `onclick`, y la prueba de la
  pantalla de verdad ya los buscaba con `data-pa-accion`;
- al imprimir se esconde `[onclick]`: los botones que pasaron a `data-pa-accion` salían en
  el papel.

Lo que se comprueba aquí:
- cada botón que la página pinta con `data-pa-accion` tiene quién lo atienda en
  `csp-analizar.js`, y lo que busca la prueba de la pantalla de verdad existe en la página;
- los botones que tocan plata o el estado de la glosa llaman a lo mismo de antes, con los
  mismos datos;
- `snPantallaDe` y `snBotonDe` encuentran el botón del menú de las dos formas, y por el
  nombre exacto: «plantillas» no es «plantillas-gold»;
- ninguna parte de la página vuelve a buscar el botón del menú por su `onclick`;
- al imprimir, `[data-pa-accion]` se esconde como `[onclick]`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"
CSP = RAIZ / "static" / "csp-analizar.js"
PANTALLA = Path(__file__).resolve().parent / "navegador" / "pantalla.js"
HTML = INDEX.read_text(encoding="utf-8")
JS = CSP.read_text(encoding="utf-8")


def _hay_node() -> None:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _funcion(nombre: str) -> str:
    """El código de una función de la página, contando llaves."""
    m = re.search(r"(?:async\s+)?function\s+" + re.escape(nombre) + r"\s*\(", HTML)
    assert m, f"no existe {nombre} en index.html"
    nivel, j = 0, HTML.index("{", m.end())
    while j < len(HTML):
        if HTML[j] == "{":
            nivel += 1
        elif HTML[j] == "}":
            nivel -= 1
            if nivel == 0:
                return HTML[m.start() : j + 1]
        j += 1
    raise AssertionError(f"no cierra {nombre}")


def _correr(guion: str, tmp_path: Path) -> list:
    _hay_node()
    archivo = tmp_path / "csp.mjs"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stderr[:2000]
    return json.loads(r.stdout)


# ── Cada botón tiene quién lo atienda ─────────────────────────────────────


def _acciones_atendidas() -> set[str]:
    """Las llaves de ACCIONES (y de CAMBIOS) en csp-analizar.js."""
    return set(re.findall(r"^ {4}'?([a-z0-9-]+)'?: function", JS, re.M))


def test_cada_boton_de_la_pagina_tiene_quien_lo_atienda():
    pintadas = set(re.findall(r'data-pa-accion="([a-z0-9-]+)"', HTML))
    assert pintadas, "la página ya no trae botones con data-pa-accion"
    sin_dueno = sorted(pintadas - _acciones_atendidas())
    assert not sin_dueno, f"botones que nadie atiende en csp-analizar.js: {sin_dueno}"


def test_lo_que_busca_la_pantalla_de_verdad_existe_en_la_pagina():
    """El PR #1533 cambió la prueba de la pantalla para buscar «Detener» y «Seguir» con
    data-pa-accion, pero en la página seguían con onclick."""
    arnes = PANTALLA.read_text("utf-8")
    buscadas = set(re.findall(r'data-pa-accion="([a-z0-9-]+)"', arnes))
    assert {"detener-lote", "seguir-lote", "responder-todos-conceptos"} <= buscadas
    faltan = sorted(b for b in buscadas if f'data-pa-accion="{b}"' not in HTML)
    assert not faltan, f"la prueba de la pantalla busca botones que la página no pinta: {faltan}"
    # Y lo que todavía busca por su onclick, la página lo tiene que traer así.
    viejos = sorted(
        o for o in re.findall(r'\[onclick="([^"]+)"\]', arnes) if f'onclick="{o}"' not in HTML
    )
    assert not viejos, f"la prueba de la pantalla busca onclick que la página ya no trae: {viejos}"


def test_detener_y_seguir_del_lote_ya_no_van_en_linea():
    assert 'onclick="detenerLote()"' not in HTML
    assert 'onclick="seguirLote()"' not in HTML


# ── Cada botón hace lo mismo de antes ─────────────────────────────────────

ARNES = r"""
var llamadas = [];
function anotar(nombre){
  return function(){
    llamadas.push([nombre].concat(Array.prototype.slice.call(arguments).map(function(a){
      return (a && a.__soy) ? a.__soy : a;
    })));
  };
}
__FUNCIONES__.forEach(function(n){ globalThis[n] = anotar(n); });
var manejadores = {};
globalThis.document = {
  readyState: 'complete',
  addEventListener: function(evento, f){ manejadores[evento] = f; },
  getElementById: function(){ return null; },
  querySelector: function(){ return null; },
};
function boton(atributos){
  var el = {
    __soy: 'el botón',
    getAttribute: function(n){
      return Object.prototype.hasOwnProperty.call(atributos, n) ? atributos[n] : null;
    },
  };
  el.closest = function(sel){
    return sel === '[data-pa-accion]' && atributos['data-pa-accion'] ? el : null;
  };
  return el;
}
"""

LLAMADAS = [
    "aplicarRecomendacionIA",
    "marcarFacturaRespondida",
    "confirmarDatosYMarcar",
    "confirmarDatosLoteYMarcar",
    "paVencimientos",
    "detenerLote",
    "seguirLote",
    "responderGlosa",
    "sidebarTab",
]


def _clic(atributos: dict, tmp_path: Path) -> list:
    guion = (
        ARNES.replace("__FUNCIONES__", json.dumps(LLAMADAS))
        + JS
        + "\nmanejadores.click({ target: boton("
        + json.dumps(atributos)
        + ") });\nprocess.stdout.write(JSON.stringify(llamadas));\n"
    )
    return _correr(guion, tmp_path)


@pytest.mark.parametrize(
    "atributos, esperado",
    [
        (
            {
                "data-pa-accion": "aplicar-recomendacion",
                "data-pa-dato": "109800",
                "data-pa-dato2": "ACEPTAR_TOTAL",
            },
            ["aplicarRecomendacionIA", 109800, "ACEPTAR_TOTAL"],
        ),
        (
            {
                "data-pa-accion": "marcar-respondida",
                "data-pa-dato": "4400",
                "data-pa-dato2": "HUS1",
            },
            ["marcarFacturaRespondida", 4400, "HUS1", "el botón"],
        ),
        (
            {
                "data-pa-accion": "marcar-respondida",
                "data-pa-modo": "confirmar",
                "data-pa-dato": "4400",
                "data-pa-dato2": "HUS1",
            },
            ["confirmarDatosYMarcar", 4400, "HUS1", "el botón"],
        ),
        (
            {
                "data-pa-accion": "lote-marcar-respondida",
                "data-pa-dato": "4400",
                "data-pa-dato2": "HUS1",
            },
            ["confirmarDatosLoteYMarcar", 4400, "HUS1", "el botón"],
        ),
        ({"data-pa-accion": "venc-reintentar"}, ["paVencimientos"]),
        ({"data-pa-accion": "detener-lote"}, ["detenerLote"]),
        ({"data-pa-accion": "seguir-lote"}, ["seguirLote"]),
        ({"data-pa-accion": "responder-glosa", "data-pa-dato": "77"}, ["responderGlosa", 77]),
        (
            {"data-pa-accion": "sidebar-tab", "data-pa-dato": "analizar"},
            ["sidebarTab", "el botón", "analizar"],
        ),
    ],
    ids=lambda x: x.get("data-pa-accion", "") if isinstance(x, dict) else "",
)
def test_el_clic_llama_a_lo_mismo_de_antes(atributos, esperado, tmp_path):
    assert _clic(atributos, tmp_path) == [esperado]


def test_un_boton_desconocido_no_hace_nada(tmp_path):
    assert _clic({"data-pa-accion": "no-existe"}, tmp_path) == []


MARCAR_EN_EL_LOTE = r"""
var window = { _faltanDatosLote: __FALTAN__ };
var preguntas = [];
function confirm(t){ preguntas.push(t); return __RESPUESTA__; }
var marcadas = [];
function marcarFacturaRespondida(id, factura, btn){ marcadas.push([id, factura]); }
__FUNCION__
confirmarDatosLoteYMarcar(4400, 'HUS1', null);
process.stdout.write(JSON.stringify([marcadas, preguntas.length]));
"""


@pytest.mark.parametrize(
    "faltan, respuesta, marcadas, preguntas",
    [
        ([], "false", [[4400, "HUS1"]], 0),
        (["el soporte"], "false", [], 1),
        (["el soporte"], "true", [[4400, "HUS1"]], 1),
    ],
    ids=["sin_faltantes_marca_derecho", "con_faltantes_y_no", "con_faltantes_y_si"],
)
def test_el_lote_marca_igual_que_antes(faltan, respuesta, marcadas, preguntas, tmp_path):
    """Antes, la página escogía al pintar: sin datos que faltaran, el botón llamaba a
    marcarFacturaRespondida; con datos que faltaban, a confirmarDatosLoteYMarcar. Desde el
    PR #1533 siempre llama a confirmarDatosLoteYMarcar, que sin faltantes marca derecho."""
    guion = (
        MARCAR_EN_EL_LOTE.replace("__FALTAN__", json.dumps(faltan))
        .replace("__RESPUESTA__", respuesta)
        .replace("__FUNCION__", _funcion("confirmarDatosLoteYMarcar"))
    )
    assert _correr(guion, tmp_path) == [marcadas, preguntas]


# ── El botón del menú, de las dos formas ─────────────────────────────────

MENU = r"""
function boton(atributos){
  return { getAttribute: function(n){
    return Object.prototype.hasOwnProperty.call(atributos, n) ? atributos[n] : null;
  }, nombre: atributos.nombre };
}
var BOTONES = [
  boton({nombre: 'gold', onclick: "sidebarTab(this,'plantillas-gold')"}),
  boton({nombre: 'analizar', 'data-pa-accion': 'sidebar-tab', 'data-pa-dato': 'analizar'}),
  boton({nombre: 'plantillas', onclick: "sidebarTab(this,'plantillas')"}),
  boton({nombre: 'pre', onclick: "window.location.href='/preauditoria'"}),
];
var document = { querySelectorAll: function(sel){ return sel === '.sn-item' ? BOTONES : []; } };
__FUNCIONES__
function de(id){ var b = snBotonDe(id); return b ? b.nombre : null; }
process.stdout.write(JSON.stringify({
  analizar: de('analizar'),
  plantillas: de('plantillas'),
  gold: de('plantillas-gold'),
  preauditoria: de('preauditoria'),
  vacio: de(''),
  pantallas: BOTONES.map(snPantallaDe),
}));
"""


def test_el_boton_del_menu_se_encuentra_de_las_dos_formas(tmp_path):
    guion = MENU.replace("__FUNCIONES__", _funcion("snPantallaDe") + "\n" + _funcion("snBotonDe"))
    assert _correr(guion, tmp_path) == {
        "analizar": "analizar",
        "plantillas": "plantillas",
        "gold": "gold",
        "preauditoria": None,
        "vacio": None,
        "pantallas": ["plantillas-gold", "analizar", "plantillas", ""],
    }


def test_nadie_vuelve_a_buscar_el_boton_del_menu_por_su_onclick():
    assert ".sn-item[onclick" not in HTML
    afuera = HTML.replace(_funcion("snPantallaDe"), "")
    assert "getAttribute('onclick')" not in afuera, (
        "una parte de la página lee el onclick de un botón: use snPantallaDe o snBotonDe"
    )


def test_el_menu_del_gestor_y_sus_permisos_leen_la_pantalla_igual():
    assert "return snPantallaDe(btn);" in _funcion("_snPantallaDe")
    assert "var tab = snPantallaDe(btn);" in _funcion("aplicarRestriccionesRol")


# ── Al imprimir ───────────────────────────────────────────────────────────


def test_al_imprimir_se_esconden_tambien_los_botones_sin_onclick():
    impresion = HTML[HTML.index("/* ─── PRINT CSS GLOBAL") :]
    impresion = impresion[: impresion.index("}", impresion.index("{display:none!important"))]
    assert "[onclick]" in impresion
    assert "[data-pa-accion]" in impresion
