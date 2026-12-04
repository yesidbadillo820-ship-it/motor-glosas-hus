"""La landing «Glosas a tiempo» (static/glosas-a-tiempo.html), arreglos del 03-12-2026.

Lo que se encontró al revisarla, y cómo quedó:
- **Foco visible.** Los botones, el menú, las preguntas y los planes no mostraban
  dónde estaba el foco: quien navega con el teclado iba a ciegas. Ahora el anillo
  azul sale en lo claro, y blanco en lo oscuro.
- **El botón principal en el celular.** «Diagnóstico sin costo» desaparecía de la
  cabecera en pantallas angostas, y había que bajar hasta el final. Ahora queda
  compacto («Diagnóstico» por debajo de 420 px).
- **La calculadora.** Decía «Alcanza, pero justo» siempre que alcanzaba, aun con un
  día de trabajo. Ahora hay tres veredictos: no alcanza (más de 15 días hábiles),
  justo (menos de 5 de margen) y con holgura. El rótulo «Valor que vence cada día
  hábil» no era lo que calculaba (el total entre los días): ahora dice «Valor a
  responder por día hábil».
- **El menú del celular** no se cerraba con Escape ni al tocar fuera, y el icono no
  cambiaba. Ahora sí, y el icono pasa a una X.
- **La recarga sola** (version-nueva.js) recargaba la página de un visitante cada vez
  que se desplegaba el motor: esta página ya no la carga.
- **El contacto, de un solo sitio.** El número de WhatsApp estaba escrito cinco veces
  y el correo tres. Ahora salen de los datos para buscadores (el ld+json); los
  botones, el número y el correo que se ven los arma el script.
- **Las letras** ya no salen de Google Fonts (test_las_letras_son_del_motor.py).
"""

from __future__ import annotations

import json
import os
import re
import subprocess

import pytest

from tests.test_frontend.test_el_tema_de_halloween_se_nota import STATIC, _modulos_de_node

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
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = {};
  let { ctx, page, pedidos, afuera, errores } = await abrir(nav, 1280, 900);
  salida.pedidos = pedidos.filter((p) => !p.endsWith('.html'));
  salida.afuera = [...new Set(afuera)];
  salida.letras = await page.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family));
  salida.contacto = await page.evaluate(() => ({
    wa: [...document.querySelectorAll('[data-wa]')].map((a) => ({ href: a.href, target: a.target })),
    correo: [...document.querySelectorAll('[data-correo]')].map((a) => a.href),
    numero: document.querySelector('[data-whatsapp-visible]').textContent,
    correo_visible: document.querySelector('[data-correo-visible]').textContent,
  }));
  await page.click('[data-plan]');
  salida.plan = await page.evaluate(() => document.querySelector('.contacto .btn-wa').href);
  const veredicto = async (n, c) => {
    await page.fill('#nGlosas', String(n)); await page.fill('#capacidad', String(c));
    return page.evaluate(() => { const v = document.getElementById('verdict');
      return { clase: v.className.replace('calc-verdict', '').trim(), texto: v.textContent }; });
  };
  salida.calc = { 5: await veredicto(5, 20), 120: await veredicto(120, 20), 260: await veredicto(260, 20),
    280: await veredicto(280, 20), 300: await veredicto(300, 20), 400: await veredicto(400, 20), 0: await veredicto(0, 20) };
  salida.rotulo = await page.evaluate(() => document.getElementById('outDia').previousElementSibling.textContent);
  // El foco: desde arriba, con Tab, todo lo que recibe el foco muestra el anillo.
  // La página otra vez, sin el #contacto que dejó el plan: el recorrido empieza arriba.
  await page.goto('http://motor.prueba/static/glosas-a-tiempo.html', { waitUntil: 'load' });
  const focos = [];
  for (let i = 0; i < 45; i++) {
    await page.keyboard.press('Tab');
    focos.push(await page.evaluate(() => { const e = document.activeElement; const s = getComputedStyle(e);
      return { que: e.tagName + (e.className ? '.' + String(e.className).split(' ')[0] : ''),
        // Las casillas de la calculadora ya tenían el suyo: el borde azul y un halo.
        anillo: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== 'none' }; }));
  }
  salida.focos = focos;
  salida.errores = errores;
  await ctx.close();
  for (const [ancho, alto] of [[360, 740], [390, 844], [768, 1024]]) {
    ({ ctx, page, errores } = await abrir(nav, ancho, alto));
    const m = {};
    m.desborde = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    m.cta = await page.evaluate(() => { const b = document.querySelector('.nav-cta .btn'); const r = b.getBoundingClientRect();
      return { visible: getComputedStyle(b).display !== 'none' && r.width > 0, texto: b.innerText.trim(), dentro: r.right <= window.innerWidth }; });
    if (ancho < 900) {
      await page.click('#navToggle');
      m.abierto = await page.evaluate(() => ({ open: document.getElementById('menu').classList.contains('open'),
        aria: document.getElementById('navToggle').getAttribute('aria-expanded'),
        rotulo: document.getElementById('navToggle').getAttribute('aria-label'),
        x: getComputedStyle(document.querySelector('.ico-cerrar')).display,
        rayas: getComputedStyle(document.querySelector('.ico-abrir')).display }));
      await page.keyboard.press('Escape');
      m.escape = await page.evaluate(() => ({ open: document.getElementById('menu').classList.contains('open'),
        foco: document.activeElement.id, rotulo: document.getElementById('navToggle').getAttribute('aria-label') }));
      await page.click('#navToggle');
      await page.mouse.click(ancho / 2, alto - 40);
      m.fuera = await page.evaluate(() => document.getElementById('menu').classList.contains('open'));
      await page.click('#navToggle');
      await page.click('#menu a[href="#oferta"]');
      m.enlace = await page.evaluate(() => document.getElementById('menu').classList.contains('open'));
    }
    m.errores = errores;
    salida['ancho_' + ancho] = m;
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
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


class TestLoQuePide:
    def test_nada_afuera_ni_la_recarga_sola(self, en_chromium):
        assert en_chromium["afuera"] == [], "ni Google Fonts ni nada de afuera"
        assert "/static/version-nueva.js" not in en_chromium["pedidos"]
        assert "/static/fuentes/fuentes.css" in en_chromium["pedidos"]
        assert set(en_chromium["letras"]) == {"Inter", "Plus Jakarta Sans"}
        assert not en_chromium["errores"]


class TestElContacto:
    def test_el_numero_y_el_correo_estan_escritos_una_sola_vez(self):
        assert len(re.findall(r"310\s?294\s?4180|3102944180", HTML)) == 1
        assert HTML.count("mercadeo@iaglosassinac.help") == 1
        assert "wa.me/57" not in HTML, "los enlaces de WhatsApp los arma el script"

    def test_los_botones_salen_de_esos_datos(self, en_chromium):
        c = en_chromium["contacto"]
        assert len(c["wa"]) == 2
        for wa in c["wa"]:
            assert wa["href"].startswith("https://wa.me/573102944180?text=Hola%2C%20")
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
    @pytest.mark.parametrize(
        "glosas, clase, empieza",
        [
            ("5", "good", "Alcanza con holgura. 1 día hábil de trabajo"),
            ("120", "good", "Alcanza con holgura. 6 días hábiles"),
            ("260", "justo", "Alcanza, pero justo. 13 días hábiles"),
            ("280", "justo", "Alcanza, pero justo. 14 días hábiles"),
            ("300", "justo", "Alcanza, pero justo. 15 días hábiles"),
            ("400", "bad", "No alcanza. A 20 glosas por día necesita 20 días hábiles"),
            ("0", "", "Con los datos de arriba"),
        ],
    )
    def test_tres_veredictos(self, en_chromium, glosas, clase, empieza):
        v = en_chromium["calc"][glosas]
        assert v["clase"] == clase and v["texto"].startswith(empieza), v

    def test_el_margen_se_dice_bien(self, en_chromium):
        assert "Le queda 1 día hábil de margen" in en_chromium["calc"]["280"]["texto"]
        assert "Le quedan 2 días hábiles de margen" in en_chromium["calc"]["260"]["texto"]
        assert "No le queda ni un día de margen." in en_chromium["calc"]["300"]["texto"]

    def test_el_rotulo_dice_lo_que_calcula(self, en_chromium):
        assert en_chromium["rotulo"] == "Valor a responder por día hábil"
        assert "Valor que vence cada día hábil" not in HTML


class TestElTeclado:
    def test_todo_lo_que_recibe_el_foco_lo_muestra(self, en_chromium):
        sin_anillo = [
            f["que"] for f in en_chromium["focos"] if not f["anillo"] and f["que"] != "BODY"
        ]
        assert not sin_anillo, f"sin foco visible: {sin_anillo}"
        recorridos = [f["que"] for f in en_chromium["focos"]]
        # Desde arriba: el salto a la oferta, la marca, el menú y el botón principal.
        assert recorridos[:4] == ["A.skip", "A.brand", "A", "A"], recorridos[:8]
        assert "A.btn" in recorridos and "SUMMARY" in recorridos and "INPUT" in recorridos


class TestElCelular:
    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_el_boton_principal_se_queda_y_nada_se_sale(self, en_chromium, ancho):
        m = en_chromium[f"ancho_{ancho}"]
        assert m["desborde"] <= 0, "la página no se corre de lado"
        assert m["cta"]["visible"] and m["cta"]["dentro"]
        assert m["cta"]["texto"] == ("Diagnóstico" if ancho <= 420 else "Diagnóstico sin costo")
        assert not m["errores"]

    @pytest.mark.parametrize("ancho", [360, 390, 768])
    def test_el_menu_cierra_con_escape_al_tocar_fuera_y_al_escoger(self, en_chromium, ancho):
        m = en_chromium[f"ancho_{ancho}"]
        assert m["abierto"] == {
            "open": True,
            "aria": "true",
            "rotulo": "Cerrar menú",
            "x": "block",
            "rayas": "none",
        }
        assert m["escape"] == {"open": False, "foco": "navToggle", "rotulo": "Abrir menú"}
        assert m["fuera"] is False
        assert m["enlace"] is False
