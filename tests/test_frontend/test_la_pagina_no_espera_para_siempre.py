"""La página nueva no se queda esperando para siempre (03-12-2026).

Dos cosas que se veían al abrir el motor:

1. `api()` (static/v2/v2-base.js) no tenía tiempo límite. Si el motor no contestaba,
   la pantalla se quedaba en «Cargando…» para siempre, sin decir nada. Ahora:
   - una consulta de LECTURA (GET, sin descarga) se corta a los 30 segundos, con un
     mensaje que dice qué pasó;
   - lo que manda o baja algo (un POST, un PDF, un Excel) sigue sin tope: un análisis
     con la IA o un lote pueden tardar más, y cortarlos dejaría el trabajo a medias;
   - si la pantalla no atiende ese error, sale un aviso con «Reintentar», uno solo
     aunque fallen varias consultas.
2. Mientras llega el JavaScript (642 KB la primera vez), la página quedaba en blanco.
   Ahora, con la sesión abierta, sale el esqueleto de la bandeja (la barra, el menú y
   cinco barras grises), y se va cuando sale la aplicación. Sin sesión no sale: lo
   que viene es el ingreso.

Se prueba en Chromium, sin el motor: una ruta que nunca contesta, y el JavaScript de
la página que llega con 1,5 segundos de demora.
"""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from tests.test_frontend.test_el_tema_de_halloween_se_nota import STATIC, _modulos_de_node

V2_BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
V2_HTML = (STATIC / "v2.html").read_text(encoding="utf-8")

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
async function servir(ctx, demora) {
  await ctx.route('**/*', async (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    if (u.pathname === '/lento') return;  // nunca contesta
    if (!u.pathname.startsWith('/static/')) return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' });
    const a = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!fs.existsSync(a)) return route.fulfill({ status: 404, body: '' });
    if (demora && /\/v2\/v2-base\.js$/.test(u.pathname)) await new Promise((r) => setTimeout(r, demora));
    return route.fulfill({ status: 200, contentType: tipo(a), body: fs.readFileSync(a) });
  });
}
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = {};
  for (const conSesion of [true, false]) {
    const ctx = await nav.newContext({ viewport: { width: 1280, height: 800 } });
    if (conSesion) await ctx.addInitScript(() => { try { localStorage.setItem('hus_token', 'de-prueba'); } catch (e) {} });
    await servir(ctx, 1500);
    const page = await ctx.newPage();
    page.goto('http://motor.prueba/static/v2.html').catch(() => {});
    await page.waitForSelector('#v2-esqueleto', { state: 'attached', timeout: 20000 });
    await page.waitForTimeout(400);
    const mientras = await page.evaluate(() => {
      const e = document.getElementById('v2-esqueleto');
      return e ? { display: getComputedStyle(e).display, barras: e.querySelectorAll('.eq-lista i:not(.eq-titulo)').length } : null;
    });
    await page.waitForLoadState('load');
    await page.waitForTimeout(800);
    salida[conSesion ? 'con_sesion' : 'sin_sesion'] = { mientras,
      queda: await page.evaluate(() => !!document.getElementById('v2-esqueleto')) };
    await ctx.close();
  }
  const ctx = await nav.newContext();
  await ctx.addInitScript(() => { try { localStorage.setItem('hus_token', 'de-prueba'); } catch (e) {} });
  await servir(ctx, 0);
  const page = await ctx.newPage();
  const errores = []; page.on('pageerror', (e) => errores.push(String(e)));
  await page.goto('http://motor.prueba/static/v2.html', { waitUntil: 'load' });
  await page.waitForTimeout(400);
  salida.api = await page.evaluate(async () => {
    const tope_normal = V2.TIEMPO_DE_ESPERA;
    V2.TIEMPO_DE_ESPERA = 300;
    const t0 = performance.now();
    const lectura = await V2.api('/lento').then(() => null, (e) => ({ msg: e.message, estado: e.estado, sinRespuesta: !!e.sinRespuesta }));
    const tardo = performance.now() - t0;
    const esperar = (ms) => new Promise((res) => setTimeout(() => res('sigue esperando'), ms));
    const post = await Promise.race([V2.api('/lento', { method: 'POST', body: {} }).then(() => 'contestó', () => 'se cortó'), esperar(900)]);
    const descarga = await Promise.race([V2.api('/lento', { blob: true }).then(() => 'contestó', () => 'se cortó'), esperar(900)]);
    const propio = await V2.api('/lento', { method: 'POST', body: {}, tiempo: 200 }).then(() => null, (e) => e.message);
    const sinTope = await Promise.race([V2.api('/lento', { tiempo: 0 }).then(() => 'contestó', () => 'se cortó'), esperar(900)]);
    let reintentos = 0;
    V2.recargarPantalla = () => { reintentos++; };
    V2.api('/lento'); V2.api('/lento');
    await esperar(800);
    const avisos = [...document.querySelectorAll('#v2-avisos .v2-aviso')].map((a) => a.textContent);
    const boton = document.querySelector('#v2-avisos .v2-aviso-accion');
    const rotulo = boton ? boton.textContent : null;
    if (boton) boton.click();
    return { tope_normal, lectura, tardo, post, descarga, propio, sinTope, avisos, rotulo, reintentos,
      quedan: document.querySelectorAll('#v2-avisos .v2-aviso').length };
  });
  salida.errores = errores;
  await nav.close();
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def en_chromium(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("espera") / "espera.js"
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


class TestElTiempoLimite:
    def test_el_tope_es_de_30_segundos(self, en_chromium):
        assert en_chromium["api"]["tope_normal"] == 30000

    def test_una_lectura_sin_respuesta_se_corta_y_dice_por_que(self, en_chromium):
        api = en_chromium["api"]
        assert api["lectura"]["sinRespuesta"] and api["lectura"]["estado"] == 0
        assert api["lectura"]["msg"].startswith("El motor no contestó en 1 segundos.")
        assert 250 <= api["tardo"] < 3000

    def test_lo_que_manda_o_baja_algo_no_se_corta(self, en_chromium):
        api = en_chromium["api"]
        assert api["post"] == "sigue esperando", "un análisis o un lote pueden tardar más"
        assert api["descarga"] == "sigue esperando", "un PDF o un Excel grande pueden tardar más"
        assert api["sinTope"] == "sigue esperando", "tiempo: 0 es sin tope"

    def test_cada_consulta_puede_poner_su_tope(self, en_chromium):
        assert en_chromium["api"]["propio"].startswith("El motor no contestó")

    def test_si_la_pantalla_no_lo_atiende_sale_un_aviso_con_reintentar(self, en_chromium):
        api = en_chromium["api"]
        assert len(api["avisos"]) == 1, "uno solo, aunque fallen varias consultas"
        assert api["rotulo"] == "Reintentar"
        assert api["reintentos"] == 1 and api["quedan"] == 0
        assert not en_chromium["errores"]


class TestElEsqueleto:
    def test_con_sesion_sale_mientras_llega_el_javascript(self, en_chromium):
        e = en_chromium["con_sesion"]
        assert e["mientras"] == {"display": "grid", "barras": 5}
        assert e["queda"] is False, "se va cuando sale la aplicación"

    def test_sin_sesion_no_sale(self, en_chromium):
        e = en_chromium["sin_sesion"]
        assert e["mientras"]["display"] == "none"
        assert e["queda"] is False

    def test_respeta_reducir_movimiento_y_el_lector_de_pantalla(self):
        assert (
            "@media (prefers-reduced-motion: reduce) { .v2-esqueleto i { animation: none; } }"
            in V2_HTML
        )
        assert '<p class="eq-cargando" role="status">Cargando…</p>' in V2_HTML

    def test_se_quita_al_salir_el_ingreso_o_la_aplicacion(self):
        for funcion in ("function abrirLaAplicacion() {\n    quitarEsqueleto();",
                        "function mostrarIngreso(mensaje) {\n    quitarEsqueleto();"):  # fmt: skip
            assert funcion in V2_BASE
