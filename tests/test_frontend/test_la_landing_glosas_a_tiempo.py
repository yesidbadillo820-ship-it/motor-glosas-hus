"""La landing «Glosas a tiempo» (static/glosas-a-tiempo.html).

04-12-2026: la página se rehizo para vender: el tablero de vencimientos del inicio,
el simulador de plazos con su archivo de calendario, la calculadora de plata en
riesgo, las tres pestañas del sistema, el caso del 17 de noviembre y la barra fija
de WhatsApp en el celular. Lo que se cuida aquí es lo mismo que se cuidó el
03-12-2026, ya sobre la página nueva:

- **Nada de afuera.** Las letras las sirve el motor (static/fuentes/), porque la
  página dice en su propio texto que los datos se tratan según la Ley 1581 de
  2012 y con Google Fonts cada visita le mandaba a Google la IP.
- **El contacto, de un solo sitio.** El WhatsApp y el correo salen del ld+json;
  escritos a mano quedan una sola vez.
- **El teclado.** Todo lo que recibe el foco lo muestra.
- **El celular.** No se corre de lado, las pestañas caben, el menú abre y cierra
  y la barra de WhatsApp aparece al bajar.
- **Lo que calcula, lo dice.** La calculadora y el simulador de plazos.
"""

from __future__ import annotations

import json
import os
import re
import subprocess

import pytest

from tests.test_frontend.test_el_tema_de_halloween_se_nota import STATIC, _modulos_de_node
from tests.test_tools import _entorno

HTML = (STATIC / "glosas-a-tiempo.html").read_text(encoding="utf-8")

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
async function abrir(nav, ancho, alto) {
  const ctx = await nav.newContext({ viewport: { width: ancho, height: alto } });
  const pedidos = []; const afuera = [];
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') { afuera.push(u.hostname); return route.abort(); }
    pedidos.push(u.pathname);
    const a = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!fs.existsSync(a)) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ status: 200, contentType: tipo(a), body: fs.readFileSync(a) });
  });
  const page = await ctx.newPage();
  const errores = []; page.on('pageerror', (e) => errores.push(String(e)));
  await page.goto('http://motor.prueba/static/glosas-a-tiempo.html', { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  return { ctx, page, pedidos, afuera, errores };
}
// Los días hábiles, igual que los cuenta la página: de lunes a viernes.
function habiles(iso, n) {
  const p = iso.split('-').map(Number);
  const d = new Date(Date.UTC(p[0], p[1] - 1, p[2]));
  let c = 0;
  while (c < n) { d.setUTCDate(d.getUTCDate() + 1); const w = d.getUTCDay(); if (w !== 0 && w !== 6) c++; }
  return d;
}
function isoDe(d) { return d.toISOString().slice(0, 10); }
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = {};
  let { ctx, page, pedidos, afuera, errores } = await abrir(nav, 1280, 900);
  salida.pedidos = pedidos.filter((p) => !p.endsWith('.html'));
  salida.afuera = [...new Set(afuera)];
  salida.letras = await page.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family));
  salida.serif = await page.evaluate(() => getComputedStyle(document.querySelector('h1')).fontFamily.split(',')[0].replace(/["']/g, '').trim());
  salida.errores = errores;

  // ── El contacto sale del ld+json ──
  salida.contacto = await page.evaluate(() => ({
    wa: [...document.querySelectorAll('[data-wa]')].map((a) => ({ href: a.href, target: a.target })),
    correo: [...document.querySelectorAll('[data-correo]')].map((a) => a.href),
    numero: document.querySelector('[data-whatsapp-visible]').textContent,
    correo_visible: document.querySelector('[data-correo-visible]').textContent,
  }));
  await page.click('[data-plan]');
  salida.plan = await page.evaluate(() => document.querySelector('.contacto .btn-wa').href);

  // ── La calculadora ──
  const calcula = async (n, c) => {
    await page.evaluate(({ n, c }) => {
      const g = document.getElementById('nGlosas'); const k = document.getElementById('capacidad');
      g.value = String(n); k.value = String(c);
      g.dispatchEvent(new Event('input', { bubbles: true }));
      k.dispatchEvent(new Event('input', { bubbles: true }));
    }, { n, c });
    return page.evaluate(() => {
      const v = document.getElementById('veredicto');
      return { clase: v.className.replace('veredicto', '').trim(), texto: v.textContent,
        total: document.getElementById('outTotal').textContent,
        dias: document.getElementById('outDias').textContent };
    });
  };
  salida.calc = { 5: await calcula(5, 20), 120: await calcula(120, 20), 280: await calcula(280, 20),
    400: await calcula(400, 20), 0: await calcula(0, 20) };
  salida.rotulo = await page.evaluate(() => document.getElementById('outDia').previousElementSibling.textContent);

  // ── El simulador de plazos ──
  const base = '2026-12-04';
  await page.fill('#fechaGlosa', base);
  await page.dispatchEvent('#fechaGlosa', 'change');
  salida.plazo = await page.evaluate(() => ({
    resp: document.getElementById('fechaResp').textContent,
    grande: document.getElementById('resFecha').textContent,
    alerta: document.getElementById('resAlerta').textContent,
  }));
  salida.plazo_esperado = isoDe(habiles(base, 15));

  // ── Las pestañas del sistema ──
  salida.pestanas = await page.evaluate(() => [...document.querySelectorAll('.tab-btn')].map((b) => b.getAttribute('aria-selected')));
  await page.click('#tab-escrito');
  salida.pestanas_despues = await page.evaluate(() => ({
    seleccion: [...document.querySelectorAll('.tab-btn')].map((b) => b.getAttribute('aria-selected')),
    bandeja: document.getElementById('panel-bandeja').hidden,
    escrito: document.getElementById('panel-escrito').hidden,
  }));
  await page.focus('#tab-escrito');
  await page.keyboard.press('ArrowRight');
  salida.pestanas_flecha = await page.evaluate(() => document.activeElement.id);

  // ── El teclado: lo que recibe el foco lo muestra ──
  // Se recorre con Tab de verdad (no con .focus()), que es como lo hace quien
  // navega sin ratón. La página vuelve arriba para empezar el recorrido.
  await page.goto('http://motor.prueba/static/glosas-a-tiempo.html', { waitUntil: 'load' });
  const focos = [];
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press('Tab');
    focos.push(await page.evaluate(() => {
      const e = document.activeElement; const s = getComputedStyle(e);
      return { que: e.tagName + (e.className ? '.' + String(e.className).split(' ')[0] : ''),
        anillo: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== 'none' };
    }));
  }
  salida.focos = focos;
  await ctx.close();

  // ── El celular ──
  for (const [ancho, alto] of [[360, 740], [390, 844], [768, 1024]]) {
    ({ ctx, page, errores } = await abrir(nav, ancho, alto));
    const m = {};
    m.desborde = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    m.pestanas = await page.evaluate(() => {
      const t = [...document.querySelectorAll('.tab-btn')].map((b) => Math.round(b.getBoundingClientRect().top));
      const r = document.querySelector('.tabs').getBoundingClientRect();
      return { filas: new Set(t).size, dentro: r.right <= window.innerWidth };
    });
    m.barra = await page.evaluate(async () => {
      window.scrollTo({ top: 1200, behavior: 'instant' });
      await new Promise((r) => setTimeout(r, 300));
      const b = document.getElementById('ctaMovil');
      const r = b.getBoundingClientRect();
      return { visible: b.classList.contains('visible'), dentro: r.right <= window.innerWidth + 1, ancho: Math.round(r.width) };
    });
    m.tablero = await page.evaluate(() => {
      const t = document.querySelector('.tablero').getBoundingClientRect();
      return { dentro: t.right <= window.innerWidth + 1 };
    });
    if (ancho < 980) {
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
      await page.click('#navToggle');
      m.menu = await page.evaluate(() => ({ open: document.getElementById('menu').classList.contains('open'),
        aria: document.getElementById('navToggle').getAttribute('aria-expanded') }));
      await page.click('#navToggle');
      m.menu_cerrado = await page.evaluate(() => document.getElementById('menu').classList.contains('open'));
    }
    m.errores = errores;
    salida['ancho_' + ancho] = m;
    await ctx.close();
  }
  await nav.close();
  console.log(JSON.stringify(salida));
})();
"""


def _sin_navegador(motivo: str):
    """Se salta en un PC sin navegador; en el CI es un FALLO, no un aviso.

    04-12-2026: en el CI la instalación de Playwright se rompe cualquier día
    (un paquete, el node, la red). Con un `skip` pelado, ese día el job daba
    verde y la página no la había mirado nadie: justo lo que pasaba antes de
    este cambio. La regla es la misma que ya usan LibreOffice y extract-msg
    (`tests/test_tools/_entorno.py`), con `EXIGIR_HERRAMIENTAS_DE_PRUEBA=1`.
    """
    aviso = f"navegador para probar la landing: {motivo}. {_entorno.COMO_INSTALAR}"
    if _entorno.exigido():
        pytest.fail(
            aviso + " — EXIGIR_HERRAMIENTAS_DE_PRUEBA=1 está puesta (esto es el CI): "
            "acá el navegador TIENE que estar, así que esta prueba no se puede saltar."
        )
    pytest.skip(aviso)


@pytest.fixture(scope="module")
def en_chromium(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        _sin_navegador("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("landing") / "landing.js"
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
        _sin_navegador(f"no se pudo abrir ({datos['sin']})")
    return datos


class TestLoQuePide:
    def test_nada_afuera_ni_la_recarga_sola(self, en_chromium):
        assert en_chromium["afuera"] == [], "ni Google Fonts ni nada de afuera"
        assert "/static/version-nueva.js" not in en_chromium["pedidos"]
        assert "/static/fuentes/fuentes.css" in en_chromium["pedidos"]
        assert "/static/sinac-ux.js" in en_chromium["pedidos"]
        assert not en_chromium["errores"]

    def test_las_letras_son_las_del_motor(self, en_chromium):
        assert set(en_chromium["letras"]) == {"Inter", "Source Serif Pro", "JetBrains Mono"}
        assert en_chromium["serif"] == "Source Serif Pro"


class TestElContacto:
    def test_el_numero_y_el_correo_estan_escritos_una_sola_vez(self):
        assert len(re.findall(r"310\s?294\s?4180|3102944180", HTML)) == 1
        assert HTML.count("mercadeo@iaglosassinac.help") == 1
        assert "wa.me/57" not in HTML, "los enlaces de WhatsApp los arma el script"

    def test_los_botones_salen_de_esos_datos(self, en_chromium):
        c = en_chromium["contacto"]
        assert len(c["wa"]) >= 2
        for wa in c["wa"]:
            assert wa["href"].startswith("https://wa.me/573102944180?text="), wa
            assert wa["target"] == "_blank"
        assert c["correo"] == [
            "mailto:mercadeo@iaglosassinac.help?subject=Diagn%C3%B3stico%20Glosas%20a%20tiempo"
        ]
        assert c["numero"] == "310 294 4180"
        assert c["correo_visible"] == "mercadeo@iaglosassinac.help"

    def test_el_plan_escogido_va_en_el_mensaje(self, en_chromium):
        assert en_chromium["plan"].startswith(
            "https://wa.me/573102944180?text=Hola%2C%20me%20interesa%20el%20plan"
        )


class TestLaCalculadora:
    def test_tres_veredictos(self, en_chromium):
        holgura = en_chromium["calc"]["5"]
        assert holgura["clase"] == "bien"
        assert holgura["texto"].startswith("Alcanza con holgura. 1 día hábil de trabajo")
        assert holgura["dias"] == "1 día"

        alcanza = en_chromium["calc"]["120"]
        assert alcanza["clase"] == "bien"
        assert alcanza["texto"].startswith("Alcanza con holgura. 6 días hábiles")
        assert alcanza["dias"] == "6 días"

        justo = en_chromium["calc"]["280"]
        assert justo["clase"] == "justo"
        assert justo["texto"].startswith("Alcanza, pero justo. 14 días hábiles")
        assert "Le queda 1 día hábil de margen" in justo["texto"]

        no = en_chromium["calc"]["400"]
        assert no["clase"] == "alerta"
        assert no["texto"].startswith("No alcanza.")
        assert "20 días hábiles" in no["texto"]

        vacio = en_chromium["calc"]["0"]
        assert vacio["clase"] == ""
        assert vacio["texto"].startswith("Con los datos de arriba")

    def test_el_rotulo_dice_lo_que_calcula(self, en_chromium):
        assert en_chromium["rotulo"] == "Valor a responder por día hábil"
        assert "Se juega por cada día hábil" not in HTML

    def test_la_plata_sale_con_el_formato_del_portal(self, en_chromium):
        total = en_chromium["calc"]["120"]["total"].replace("\u00a0", " ")
        assert total == "$ 102.000.000", total


class TestElSimuladorDePlazos:
    def test_quince_habiles_se_cuentan_como_dias_habiles(self, en_chromium):
        # 4 de diciembre de 2026 + 15 días hábiles = 25 de diciembre de 2026.
        assert en_chromium["plazo_esperado"] == "2026-12-25"
        assert "25 de diciembre de 2026" in en_chromium["plazo"]["grande"]
        assert "días hábiles" in en_chromium["plazo"]["alerta"]


class TestLasPestanas:
    def test_abren_y_cierran_sus_paneles(self, en_chromium):
        assert en_chromium["pestanas"] == ["true", "false", "false"]
        assert en_chromium["pestanas_despues"] == {
            "seleccion": ["false", "true", "false"],
            "bandeja": True,
            "escrito": False,
        }

    def test_las_flechas_del_teclado_cambian_de_pestana(self, en_chromium):
        assert en_chromium["pestanas_flecha"] == "tab-tablero"


class TestElTeclado:
    def test_todo_lo_que_recibe_el_foco_lo_muestra(self, en_chromium):
        sin_anillo = [
            f["que"] for f in en_chromium["focos"] if not f["anillo"] and f["que"] != "BODY"
        ]
        assert not sin_anillo, f"sin foco visible: {sin_anillo}"
        recorridos = [f["que"] for f in en_chromium["focos"]]
        # Desde arriba: primero el salto a la oferta y la marca.
        assert recorridos[0] == "A.skip", recorridos[:8]
        assert recorridos[1] == "A.brand", recorridos[:8]
        assert "A.btn" in recorridos and "SUMMARY" in recorridos and "INPUT" in recorridos


class TestElCelular:
    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_nada_se_sale_de_la_pantalla(self, en_chromium, ancho):
        m = en_chromium[f"ancho_{ancho}"]
        assert m["desborde"] <= 0, "la página no se corre de lado"
        assert m["tablero"]["dentro"], "el tablero del inicio se sale"
        assert m["barra"]["dentro"], "la barra de WhatsApp se sale"
        assert not m["errores"]

    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_las_pestanas_caben_en_una_fila(self, en_chromium, ancho):
        m = en_chromium[f"ancho_{ancho}"]["pestanas"]
        assert m["filas"] == 1, "las pestañas se parten en dos filas"
        assert m["dentro"]

    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_la_barra_de_whatsapp_aparece_al_bajar(self, en_chromium, ancho):
        assert en_chromium[f"ancho_{ancho}"]["barra"]["visible"]

    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_el_menu_abre_y_cierra(self, en_chromium, ancho):
        m = en_chromium[f"ancho_{ancho}"]
        assert m["menu"] == {"open": True, "aria": "true"}
        assert m["menu_cerrado"] is False
