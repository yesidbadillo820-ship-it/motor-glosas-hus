"""Solo se baja la hoja del disfraz de la temporada (03-12-2026).

Las páginas traían enlazadas las dos hojas de disfraz, `tema-halloween.css` (46 KB) y
`tema-navidad.css` (96 KB), y el navegador las bajaba en cada visita, con el tema que
fuera, o sin ninguno. Ahora vienen en un molde (`<template id="hojas-de-disfraz">`)
que el navegador no baja, y `temas-festivos.js` pone solo la del tema que va:
- al cargar, como si estuviera escrita en la página, para que no haya un instante sin
  disfraz;
- cuando se escoge otro a mano (Usuarios › Tema festivo, `?festivo=…`, la página de
  siempre dentro de la nueva), en ese momento, desde `_ponerAdornosDelDisfraz`.

Aquí se abre cada página en Chromium, sin el motor (las rutas no contestan), y se
mira qué hojas pide con cada tema: Navidad, Halloween, apagado, y por la fecha (el 3
de diciembre, el 28 de octubre y el 10 de enero). Con un token de mentira, para que la
Pre-auditoría no se vaya al ingreso. También se mira que no se pida nada afuera: las
letras ya son del motor (`test_las_letras_son_del_motor.py`).
"""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from tests.test_frontend.test_el_tema_de_halloween_se_nota import STATIC, _modulos_de_node

_GUION = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
function tipo(a) {
  return a.endsWith('.css') ? 'text/css' : a.endsWith('.js') ? 'text/javascript'
    : a.endsWith('.html') ? 'text/html; charset=utf-8' : a.endsWith('.woff2') ? 'font/woff2' : 'application/octet-stream';
}
async function abrir(nav, pagina, guardado, fecha) {
  const ctx = await nav.newContext();
  if (fecha) await ctx.clock.setFixedTime(new Date(fecha));
  await ctx.addInitScript(() => { try { localStorage.setItem('hus_token', 'de-prueba'); } catch (e) {} });
  if (guardado !== null) await ctx.addInitScript((g) => { try { localStorage.setItem('_festivo_override', g); } catch (e) {} }, guardado);
  const pedidas = []; const afuera = [];
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') { afuera.push(u.hostname); return route.abort(); }
    const m = /tema-(halloween|navidad)\.css$/.exec(u.pathname);
    if (m) pedidas.push(m[1]);
    if (!u.pathname.startsWith('/static/')) return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' });
    const a = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!fs.existsSync(a)) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ status: 200, contentType: tipo(a), body: fs.readFileSync(a) });
  });
  const page = await ctx.newPage();
  const errores = []; page.on('pageerror', (e) => errores.push(String(e)));
  await page.goto('http://motor.prueba/static/' + pagina, { waitUntil: 'load' });
  return { ctx, page, pedidas, afuera, errores };
}
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = { casos: [], cambio: null };
  const casos = [['navidad', null], ['halloween', null], ['off', null],
    [null, '2026-12-03T10:00:00'], [null, '2026-10-28T10:00:00'], [null, '2027-01-10T10:00:00']];
  for (const pagina of ['v2.html', 'preauditoria.html']) {
    for (const [guardado, fecha] of casos) {
      const { ctx, page, pedidas, afuera, errores } = await abrir(nav, pagina, guardado, fecha);
      await page.waitForTimeout(500);
      const skin = await page.evaluate(() => document.documentElement.dataset.skin || '');
      salida.casos.push({ pagina, guardado, fecha, skin, pedidas: pedidas.slice(), afuera, errores });
      await ctx.close();
    }
  }
  // La página de siempre pone el disfraz más tarde: se mira solo qué hojas pide.
  for (const guardado of ['navidad', 'off']) {
    const { ctx, page, pedidas, afuera, errores } = await abrir(nav, 'index.html', guardado, null);
    await page.waitForTimeout(500);
    salida.casos.push({ pagina: 'index.html', guardado, fecha: null, skin: null, pedidas: pedidas.slice(), afuera, errores });
    await ctx.close();
  }
  // Escoger otro tema a mano: la hoja llega en ese momento y se aplica.
  {
    const { ctx, page, pedidas } = await abrir(nav, 'v2.html', 'off', null);
    await page.waitForTimeout(300);
    const antes = pedidas.slice();
    await page.evaluate(() => _ponerAdornosDelDisfraz('halloween', []));
    await page.waitForFunction(() => Array.from(document.styleSheets)
      .some((s) => (s.href || '').endsWith('/tema-halloween.css')), null, { timeout: 20000 });
    const reglas = await page.evaluate(() => {
      const hoja = Array.from(document.styleSheets).find((s) => (s.href || '').endsWith('/tema-halloween.css'));
      return hoja.cssRules.length;
    });
    await page.evaluate(() => _ponerAdornosDelDisfraz('halloween', []));
    salida.cambio = { antes, despues: pedidas.slice(), reglas,
      enlaces: await page.evaluate(() => document.querySelectorAll('link[data-skin="halloween"]').length),
      skin: await page.evaluate(() => document.documentElement.dataset.skin) };
    await ctx.close();
  }
  await nav.close();
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def en_chromium(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("disfraz") / "disfraz.js"
    archivo.write_text(_GUION, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo), str(STATIC)],
        capture_output=True,
        text=True,
        timeout=300,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


ESPERADO = {
    ("navidad", None): "navidad",
    ("halloween", None): "halloween",
    ("off", None): "",
    (None, "2026-12-03T10:00:00"): "navidad",
    (None, "2026-10-28T10:00:00"): "halloween",
    (None, "2027-01-10T10:00:00"): "",
}


@pytest.mark.parametrize("pagina", ["v2.html", "preauditoria.html"])
def test_solo_se_baja_la_hoja_del_tema_que_va(en_chromium, pagina):
    for c in en_chromium["casos"]:
        if c["pagina"] != pagina:
            continue
        skin = ESPERADO[(c["guardado"], c["fecha"])]
        assert c["pedidas"] == ([skin] if skin else []), c
        assert c["skin"] == skin, c
        assert not c["errores"], c


def test_la_pagina_de_siempre_tambien(en_chromium):
    casos = {c["guardado"]: c for c in en_chromium["casos"] if c["pagina"] == "index.html"}
    assert casos["navidad"]["pedidas"] == ["navidad"]
    assert casos["off"]["pedidas"] == []


def test_nada_se_pide_afuera(en_chromium):
    afuera = {h for c in en_chromium["casos"] for h in c["afuera"]}
    assert not afuera, f"la página pidió algo a {afuera}"


def test_escoger_otro_tema_trae_su_hoja_una_vez(en_chromium):
    cambio = en_chromium["cambio"]
    assert cambio["antes"] == []
    assert cambio["despues"] == ["halloween"]
    assert cambio["reglas"] > 0 and cambio["skin"] == "halloween"
    assert cambio["enlaces"] == 1, "escogerlo dos veces no la pone dos veces"
