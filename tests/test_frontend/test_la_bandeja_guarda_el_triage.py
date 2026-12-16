"""La bandeja y su enlace no se contradicen (bloque 0 del encargo del 23-11-2026).

El encargo del 23-11-2026 («Encargo para Claude Code · Motor de Glosas», bloque 0,
«La bandeja y su enlace») pide que el enlace de una glosa sea confiable y que la
entidad, la pestaña y el buscador no se contradigan. T0.5 pide una prueba que lo
vigile, con seis comprobaciones. Aquí están, adaptadas al código de hoy, porque el
encargo se escribió sobre una versión anterior (la del PR #1219):

1. El enlace de la fila se arma con la misma función de la dirección, y no a mano.
   En el código se llama `direccion()`; el encargo la llamaba `enlaceAGlosa()`. Ya
   estaba hecho desde el 20-11 (F0).
2. La dirección lleva alcance, pestaña, causal, entidad, lo buscado, la página y la
   glosa abierta. Ya estaba.
3. T0.1: la casilla de la entidad deja la barra de arriba igual. El encargo nombraba
   `V2.fijarEntidad`, que no existía; ahora existe. La barra solo tiene nombres
   completos: con parte de un nombre queda en «Todas las entidades».
4. T0.3: sin pestaña en la dirección (el menú, el buscador de arriba), la bandeja
   abre en «Abiertas». Antes se quedaba en la de esta visita (lo propuso Claude el
   20-11).
5. «Ver en Todas» deja la dirección escrita. Ya estaba.
6. Los enlaces viejos se siguen entendiendo (veredicto=LISTO, veredicto=NO_LISTO,
   vence=true, vencidas=true).

Además se recorre en el navegador, contra el motor de prueba de la bandeja.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _funcion(texto: str, nombre: str) -> str:
    i = texto.index(f"function {nombre}(")
    return texto[i : texto.index("\n  }\n", i)]


# ── Por el texto: las seis del encargo ──────────────────────────────────────


def test_1_la_fila_arma_el_enlace_con_la_funcion_y_no_a_mano():
    assert "href=\"' + esc(direccion(String(g.id))) + '\"" in BANDEJA, (
        "el enlace de la fila tiene que salir de direccion(), la misma de la barra de dirección"
    )
    assert not re.search(r"['\"]#/bandeja\?glosa=['\"]\s*\+", BANDEJA), (
        "nadie arma a mano un enlace #/bandeja?glosa=… en la bandeja"
    )


def test_2_la_direccion_lleva_todo_el_sitio():
    f = _funcion(BANDEJA, "direccion")
    for campo in ("alcance", "pestana", "causal", "entidad", "q", "pagina", "glosa"):
        assert f"p.set('{campo}'" in f, f"la dirección no lleva {campo}"


def test_3_la_casilla_de_la_entidad_deja_la_barra_igual():
    assert "V2.fijarEntidad = function (nombre)" in BASE, "falta la función de la barra"
    assert "igualarLaBarra(cont);" in _funcion(BANDEJA, "cambio"), (
        "al escribir en la casilla, la barra de arriba no se entera"
    )
    f = _funcion(BANDEJA, "igualarLaBarra")
    assert "V2.fijarEntidad('');" in f, "sin entidad, la barra vuelve a «Todas»"
    assert "V2.fijarEntidad(exacto);" in f


def test_4_sin_pestana_en_la_direccion_abre_en_abiertas():
    f = _funcion(BANDEJA, "leerLaDireccion")
    abiertas = f.index("aplicarPestana('abiertas');")
    assert abiertas < f.index("aplicarPestana('listas');"), (
        "«Abiertas» va antes de los enlaces viejos, que la pueden cambiar"
    )


def test_5_ver_en_todas_deja_la_direccion_escrita():
    i = BANDEJA.index("caja.querySelector('#bj-ver-en-todas').onclick = function () {")
    tramo = BANDEJA[i : BANDEJA.index("};", i)]
    assert "aplicarPestana('todas');" in tramo and "fijarDireccion();" in tramo


@pytest.mark.parametrize(
    "condicion, pestana",
    [
        ("params.get('veredicto') === 'LISTO'", "listas"),
        ("params.get('veredicto') === 'NO_LISTO'", "nolistas"),
        ("params.get('vencidas')", "vencidas"),
        ("params.get('vence')", "vencen"),
    ],
)
def test_6_los_enlaces_viejos_se_siguen_entendiendo(condicion, pestana):
    f = _funcion(BANDEJA, "leerLaDireccion")
    i = f.index(condicion)
    assert f"aplicarPestana('{pestana}');" in f[i : i + 200]


# ── En el navegador, contra el motor de verdad ──────────────────────────────


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
let n = 0;

async function entrar(nav, usuario) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: usuario, password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, nombre, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
    sessionStorage.removeItem('v2_entidad');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
const estado = (page) => page.evaluate(() => ({
  pestana: (document.querySelector('#bj-pestanas [aria-selected="true"]') || {}).getAttribute
    ? document.querySelector('#bj-pestanas [aria-selected="true"]').getAttribute('data-pestana') : null,
  direccion: location.hash,
  casilla: (document.querySelector('#bj-entidad') || {}).value || '',
  barra: (document.querySelector('#v2-entidad') || {}).value || '',
  guardada: sessionStorage.getItem('v2_entidad') || '',
}));
async function escribirEntidad(page, texto) {
  await page.fill('#bj-entidad', texto);
  // La casilla espera 300 ms antes de filtrar; la barra se iguala después.
  await page.waitForTimeout(1200);
}

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'coordinador@prueba.local');

  // T0.3: estando en «Vencidas», salir a Inicio y volver por el menú (sin pestaña).
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=vencidas');
  await g.waitForSelector('#bj-pestanas [data-pestana="vencidas"][aria-selected="true"]', { timeout: 30000 });
  await g.evaluate(() => { location.hash = '#/inicio'; });
  await g.waitForSelector('#v2-pantalla .page-title', { timeout: 30000 });
  await g.evaluate(() => { location.hash = '#/bandeja'; });
  await g.waitForSelector('#bj-pestanas [aria-selected="true"]', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.vuelta_por_el_menu = await estado(g);

  // Los enlaces viejos siguen mandando.
  await g.evaluate(() => { location.hash = '#/bandeja?vencidas=true'; });
  await g.waitForSelector('#bj-pestanas [data-pestana="vencidas"][aria-selected="true"]', { timeout: 30000 });
  salida.enlace_viejo = await estado(g);

  // T0.1: la casilla y la barra dicen lo mismo.
  await g.evaluate(() => { location.hash = '#/bandeja?pestana=todas'; });
  await g.waitForSelector('#bj-entidad', { timeout: 30000 });
  await g.waitForFunction(() => document.querySelectorAll('#bj-entidades option').length > 0, null, { timeout: 30000 });
  await g.waitForFunction(() => document.querySelectorAll('#v2-entidad option').length > 1, null, { timeout: 30000 });
  // El camino contrario, que ya existía: la barra manda sobre la casilla. Se hace
  // primero, para que lo de abajo arranque con la barra en COOSALUD: si la casilla
  // no la moviera, la barra seguiría diciendo COOSALUD (lo que pasaba antes).
  await g.selectOption('#v2-entidad', 'COOSALUD');
  await g.waitForFunction(() => (document.querySelector('#bj-entidad') || {}).value === 'COOSALUD', null, { timeout: 30000 });
  salida.desde_la_barra = await estado(g);
  await escribirEntidad(g, 'nueva');
  salida.parte_del_nombre = await estado(g);
  await escribirEntidad(g, '  sanitas ');
  salida.nombre_completo = await estado(g);
  await escribirEntidad(g, '');
  salida.vacia = await estado(g);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_triage.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_t0_3_volver_por_el_menu_abre_en_abiertas(salida):
    s = salida["vuelta_por_el_menu"]
    assert s["pestana"] == "abiertas"
    assert "pestana=vencidas" not in s["direccion"] and "pestana=abiertas" in s["direccion"]


def test_t0_3_los_enlaces_viejos_siguen_mandando(salida):
    assert salida["enlace_viejo"]["pestana"] == "vencidas"


def test_t0_1_con_el_nombre_completo_la_barra_lo_toma(salida):
    s = salida["nombre_completo"]
    assert s["casilla"] == "SANITAS", "la casilla queda con el nombre de la lista"
    assert s["barra"] == "SANITAS" and s["guardada"] == "SANITAS"
    assert "entidad=SANITAS" in s["direccion"]


def test_t0_1_con_parte_del_nombre_la_barra_queda_en_todas(salida):
    s = salida["parte_del_nombre"]
    assert s["casilla"] == "nueva", "la casilla sigue buscando por la parte escrita"
    assert s["barra"] == "" and s["guardada"] == ""


def test_t0_1_sin_entidad_la_barra_queda_en_todas(salida):
    s = salida["vacia"]
    assert s["casilla"] == "" and s["barra"] == "" and s["guardada"] == ""


def test_t0_1_la_barra_sigue_mandando_sobre_la_casilla(salida):
    s = salida["desde_la_barra"]
    assert s["casilla"] == "COOSALUD" and s["barra"] == "COOSALUD" and s["guardada"] == "COOSALUD"
