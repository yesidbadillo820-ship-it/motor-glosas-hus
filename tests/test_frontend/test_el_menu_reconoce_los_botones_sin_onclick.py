"""El menú reconoce sus botones también cuando ya no llevan onclick (#1534).

16-12-2026. El #1534 («Analizar glosa: quitar manejadores en línea para la CSP
en modo aviso») le quitó el onclick al botón «Analizar» del menú lateral: ahora
lo abre `data-pa-accion="sidebar-tab"`, con la pantalla en `data-pa-dato`. Pero
varias partes de la página reconocían los botones del menú leyendo su onclick,
y con «Analizar» dejaron de reconocerlo:

  · el menú del gestor («6 arriba, el resto plegado», decisión de Yesid del
    06-10-2026): «Analizar» se iba a «Más herramientas» y, como es la pantalla
    que está abierta, dejaba ese grupo desplegado al entrar;
  · las restricciones del cargo: un botón sin onclick que no es del gestor no
    se escondía (hoy no pasa, pero pasaría con el siguiente que se cambie);
  · Ctrl+K, el buscador («nueva glosa») y los enlaces directos a un panel.

Y Enter en la contraseña dejó de entrar: el #1534 solo lo conectó en el código
de 6 cifras.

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
        + _funcion("_snPantallaDe")
        + _funcion("_snBotonDe")
        + r"""
var analizar = boton({'class': 'sn-item active', 'data-pa-accion': 'sidebar-tab', 'data-pa-dato': 'analizar'});
var mias = boton({'class': 'sn-item', onclick: "sidebarTab(this,'mis-glosas')"});
var otro = boton({'class': 'sn-item', 'data-pa-accion': 'login'});
var fuera = boton({'class': 'sn-item', onclick: "window.location.href='/importar-recepcion'"});
BOTONES = [analizar, mias, otro, fuera];
console.log(JSON.stringify({
  sin_onclick: _snPantallaDe(analizar),
  con_onclick: _snPantallaDe(mias),
  otra_accion: _snPantallaDe(otro),
  a_otra_pagina: _snPantallaDe(fuera),
  boton_analizar: _snBotonDe('analizar') === analizar,
  boton_mias: _snBotonDe('mis-glosas') === mias,
  ninguno: _snBotonDe('no-existe'),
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
        + _funcion("_snPantallaDe")
        + _funcion("_snBotonDe")
        + r"""
var faltan = MENU_DIARIO_GESTOR.filter(function(id){ return !_snBotonDe(id); });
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
        + _funcion("_snPantallaDe")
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
    assert "|| _snBotonDe(destino)" in _funcion("irAPanel")
    assert "if(!target) target = _snBotonDe(id);" in _funcion("navReporte")
    for nombre in ("ejecutarCpItem",):
        assert "|| _snBotonDe(a.tab)" in _funcion(nombre)
    assert HTML.count("|| _snBotonDe(a.tab);") == 2, "Ctrl+K tiene dos lugares que abren el panel"
    assert "var btn = _snBotonDe('analizar');" in HTML
    assert "var tab = _snPantallaDe(btn);" in _funcion("aplicarRestriccionesRol")


def test_cada_busqueda_por_onclick_apunta_a_un_boton_que_todavia_lo_tiene():
    """La guarda para el siguiente botón que pierda su onclick: si se le quita a
    «Mis glosas», la búsqueda del comando de voz deja de encontrarlo. Esta
    prueba lo dice antes de que llegue al PC."""
    nombres = set(re.findall(r"\.sn-item\[onclick\*=(?:\"|')?(?:\\')?([a-z][a-z0-9-]*)", HTML))
    assert {"mis-glosas", "historial", "papelera"} <= nombres
    sin_onclick = sorted(n for n in nombres if f"sidebarTab(this,'{n}')" not in HTML)
    assert not sin_onclick, (
        f"Estos botones del menú ya no tienen onclick y se buscan por él: {sin_onclick}. "
        "Use _snBotonDe('...') en esas búsquedas."
    )


def test_enter_en_la_contrasena_entra():
    """Antes del #1534 la contraseña tenía onkeydown con Enter; ahora lo conecta
    csp-analizar.js, igual que el código de 6 cifras."""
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
