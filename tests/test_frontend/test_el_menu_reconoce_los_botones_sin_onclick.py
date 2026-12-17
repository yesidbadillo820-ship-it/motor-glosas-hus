"""El menú reconoce sus botones también cuando ya no llevan onclick (CSP).

16-12-2026. El PR de la CSP («Analizar glosa: quitar manejadores en línea para la
CSP en modo aviso») le quitó el onclick al botón «Analizar» del menú lateral:
ahora lo abre `data-pa-accion="sidebar-tab"`, con la pantalla en `data-pa-dato`.
Pero varias partes de la página reconocían los botones del menú leyendo su
onclick, y con «Analizar» dejaron de reconocerlo:

  · el menú del gestor («6 arriba, el resto plegado», decisión de Yesid del
    06-10-2026): «Analizar» se iba a «Más herramientas» y, como es la pantalla
    que está abierta, dejaba ese grupo desplegado al entrar;
  · las restricciones del cargo: un botón sin onclick que no es del gestor no
    se escondía (hoy no pasa, pero pasaría con el siguiente que se cambie);
  · Ctrl+K, el buscador («nueva glosa») y los enlaces directos a un panel.

Dos chats lo arreglaron el mismo día. Quedó el arreglo del #1538 (`snPantallaDe`
y `snBotonDe`), y estas pruebas lo comprueban con el menú de verdad.

La última prueba cuida el Enter de la contraseña. Este chat creyó que el PR de
la CSP lo había dañado y lo conectó otra vez en csp-analizar.js. No estaba
dañado: la página lo atiende desde antes (`login-pass` con su addEventListener).
Con los dos, un Enter entraba dos veces. Se quitó el de csp-analizar.js.

Aquí se corre el JavaScript de verdad en node, con botones de mentira hechos de
los atributos que de verdad tiene el menú.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
CSP = (RAIZ / "static" / "csp-analizar.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    """Una función de primer nivel de la página: va hasta su «}» de la columna 0."""
    m = re.search(r"\nfunction\s+" + re.escape(nombre) + r"\s*\(", HTML)
    assert m, f"no existe {nombre} en index.html"
    fin = HTML.index("\n}\n", m.end())
    return HTML[m.start() + 1 : fin + 2]


def _botones_del_menu() -> list[dict]:
    """Los atributos de cada botón del menú lateral, tal como están en la página."""
    menu = HTML.split('id="sidebar-nav"', 1)[1].split("</aside>", 1)[0]
    botones = []
    for etiqueta in re.findall(r'<button\s+class="sn-item[^"]*"[^>]*>', menu):
        botones.append(dict(re.findall(r'([\w-]+)="([^"]*)"', etiqueta)))
    assert len(botones) > 20, "no se encontraron los botones del menú lateral"
    return botones


def _correr(js: str) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


BOTONES_DE_MENTIRA = r"""
function boton(attrs){
  return {
    attrs: attrs,
    style: {},
    getAttribute: function(n){ return Object.prototype.hasOwnProperty.call(attrs, n) ? attrs[n] : null; },
  };
}
"""


def test_reconoce_la_pantalla_con_onclick_y_sin_onclick():
    js = (
        BOTONES_DE_MENTIRA
        + "var BOTONES = [];\n"
        + "var document = { querySelectorAll: function(){ return BOTONES; } };\n"
        + _funcion("snPantallaDe")
        + _funcion("snBotonDe")
        + r"""
var analizar = boton({'class': 'sn-item active', 'data-pa-accion': 'sidebar-tab', 'data-pa-dato': 'analizar'});
var mias = boton({'class': 'sn-item', onclick: "sidebarTab(this,'mis-glosas')"});
var otro = boton({'class': 'sn-item', 'data-pa-accion': 'login'});
var fuera = boton({'class': 'sn-item', onclick: "window.location.href='/importar-recepcion'"});
BOTONES = [analizar, mias, otro, fuera];
console.log(JSON.stringify({
  sin_onclick: snPantallaDe(analizar),
  con_onclick: snPantallaDe(mias),
  otra_accion: snPantallaDe(otro),
  a_otra_pagina: snPantallaDe(fuera),
  boton_analizar: snBotonDe('analizar') === analizar,
  boton_mias: snBotonDe('mis-glosas') === mias,
  ninguno: snBotonDe('no-existe'),
}));
"""
    )
    r = _correr(js)
    assert r == {
        "sin_onclick": "analizar",
        "con_onclick": "mis-glosas",
        "otra_accion": "",
        "a_otra_pagina": "",
        "boton_analizar": True,
        "boton_mias": True,
        "ninguno": None,
    }


def test_las_seis_tareas_del_gestor_se_encuentran_en_el_menu_de_verdad():
    """Lo que se rompió el 16-12: con el menú tal como está en la página, cada
    una de las seis tareas de «Su trabajo diario» tiene su botón."""
    diario = re.search(r"var MENU_DIARIO_GESTOR = (\[[^\]]+\]);", HTML)
    assert diario, "no existe MENU_DIARIO_GESTOR"
    js = (
        BOTONES_DE_MENTIRA
        + "var BOTONES = "
        + json.dumps(_botones_del_menu(), ensure_ascii=False)
        + ".map(boton);\n"
        + "var document = { querySelectorAll: function(){ return BOTONES; } };\n"
        + "var MENU_DIARIO_GESTOR = "
        + diario.group(1)
        + ";\n"
        + _funcion("snPantallaDe")
        + _funcion("snBotonDe")
        + r"""
var faltan = MENU_DIARIO_GESTOR.filter(function(id){ return !snBotonDe(id); });
console.log(JSON.stringify({faltan: faltan, n: MENU_DIARIO_GESTOR.length}));
"""
    )
    r = _correr(js)
    assert r == {"faltan": [], "n": 6}, (
        f"Del menú del gestor no se encuentran {r['faltan']}: se irían a «Más herramientas»."
    )


def test_el_cargo_tambien_esconde_un_boton_sin_onclick():
    """Si mañana «Usuarios» pierde su onclick como «Analizar», el gestor no lo
    puede empezar a ver."""
    js = (
        BOTONES_DE_MENTIRA
        + r"""
var BOTONES = [];
var document = {
  querySelectorAll: function(sel){ return sel === '.sn-item' ? BOTONES : []; },
};
var USER_ROL = 'AUDITOR';
var AUDITOR_TABS_PERMITIDAS = {'analizar': true, 'mis-glosas': true};
"""
        + _funcion("snPantallaDe")
        + _funcion("aplicarRestriccionesRol")
        + r"""
var analizar = boton({'data-pa-accion': 'sidebar-tab', 'data-pa-dato': 'analizar'});
var usuarios = boton({'data-pa-accion': 'sidebar-tab', 'data-pa-dato': 'usuarios'});
var mias = boton({onclick: "sidebarTab(this,'mis-glosas')"});
var mando = boton({onclick: "sidebarTab(this,'mando')"});
var importar = boton({onclick: "window.location.href='/importar-recepcion'"});
BOTONES = [analizar, usuarios, mias, mando, importar];
aplicarRestriccionesRol();
console.log(JSON.stringify(BOTONES.map(function(b){ return b.style.display || 'se ve'; })));
"""
    )
    assert _correr(js) == ["se ve", "none", "se ve", "none", "se ve"]


def test_las_busquedas_por_pantalla_usan_la_ayuda():
    """Ctrl+K, los enlaces a un panel, los informes y «nueva glosa» del buscador
    encuentran el botón aunque no tenga onclick."""
    assert "snBotonDe(destino)" in _funcion("irAPanel")
    assert "sidebarTab(snBotonDe(id), id);" in _funcion("navReporte")
    assert "var btn = snBotonDe(a.tab);" in _funcion("ejecutarCpItem")
    assert HTML.count("var btn = snBotonDe(a.tab);") == 2, (
        "Ctrl+K tiene dos lugares que abren el panel"
    )
    assert "var btn = snBotonDe('analizar');" in HTML
    assert "var tab = snPantallaDe(btn);" in _funcion("aplicarRestriccionesRol")


def test_ninguna_busqueda_lee_el_onclick_del_menu():
    """La guarda para el siguiente botón que pierda su onclick: ninguna parte de
    la página busca un botón del menú por el texto de su onclick."""
    assert not re.findall(r"\.sn-item\[onclick", HTML), (
        "Hay búsquedas de botones del menú por su onclick. Use snBotonDe('...')."
    )


def test_enter_en_la_contrasena_entra_una_sola_vez():
    """La página atiende el Enter de la contraseña. csp-analizar.js atiende solo
    el del código de 6 cifras. Si los dos atendieran la contraseña, un Enter
    llamaría dos veces a doLogin."""
    inicio = HTML.index("document.getElementById('login-pass').addEventListener('keydown'")
    oyente_de_la_pagina = HTML[inicio : HTML.index("\n});\n", inicio) + 5]
    assert "onkeydown" not in HTML.split('id="login-pass"', 1)[1].split(">", 1)[0]
    js = (
        r"""
var elementos = {};
function elemento(id){
  if(!elementos[id]) elementos[id] = {
    oyentes: {},
    addEventListener: function(ev, fn){ (this.oyentes[ev] = this.oyentes[ev] || []).push(fn); },
  };
  return elementos[id];
}
var document = {
  readyState: 'complete',
  getElementById: elemento,
  addEventListener: function(){},
};
var entradas = 0;
function doLogin(){ entradas++; }
function teclear(id, tecla){
  var e = elementos[id];
  if(!e) return;  // nadie lo conectó
  (e.oyentes.keydown || []).forEach(function(f){ f({key: tecla}); });
}
"""
        + oyente_de_la_pagina
        + CSP
        + r"""
teclear('login-pass', 'a');
var conLetra = entradas;
teclear('login-pass', 'Enter');
var conEnterEnLaClave = entradas;
teclear('login-totp', 'Enter');
console.log(JSON.stringify({conLetra: conLetra, conEnterEnLaClave: conEnterEnLaClave, conEnterEnElCodigo: entradas}));
"""
    )
    assert _correr(js) == {"conLetra": 0, "conEnterEnLaClave": 1, "conEnterEnElCodigo": 2}
