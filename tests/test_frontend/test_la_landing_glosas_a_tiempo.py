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
- **La sirve el motor.** La página y sus archivos los pide a la aplicación de
  verdad, por un puerto de este equipo, no a un andamio de la propia prueba.
  Así una ruta que ya no existe, una letra que no se sirve o un tipo de
  contenido mal puesto no pueden pasar en verde (04-12-2026).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from datetime import date, timedelta

import pytest

from app.services.festivos_colombia import dias_habiles_entre, es_habil
from tests.test_frontend.test_el_tema_de_halloween_se_nota import STATIC, _modulos_de_node
from tests.test_tools import _entorno

HTML = (STATIC / "glosas-a-tiempo.html").read_text(encoding="utf-8")

_GUION = r"""
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
// El motor de verdad, que la prueba levanta antes de llamar aquí. La página y
// sus archivos NO los contesta este guion: los contesta la aplicación, con su
// ruta, su tipo y sus cabeceras, como se los va a dar al visitante.
const MOTOR = process.argv[2];
const HOST = new URL(MOTOR).host;
const PAGINA = MOTOR + '/static/glosas-a-tiempo.html';
async function abrir(nav, ancho, alto, reloj) {
  const ctx = await nav.newContext({ viewport: { width: ancho, height: alto } });
  // Con `reloj`, la página cree que hoy es ese día (para el aviso de lo que queda).
  if (reloj) await ctx.clock.setFixedTime(reloj);
  const pedidos = []; const afuera = []; const respuestas = []; const fallidos = [];
  // Aquí solo se cierra la puerta a lo de afuera; lo del motor pasa derecho.
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.host !== HOST) { afuera.push(u.hostname); return route.abort(); }
    return route.continue();
  });
  const page = await ctx.newPage();
  const errores = []; page.on('pageerror', (e) => errores.push(String(e)));
  page.on('response', (r) => {
    const u = new URL(r.url());
    if (u.host !== HOST) return;
    pedidos.push(u.pathname);
    const c = r.headers();
    respuestas.push({
      ruta: u.pathname + u.search,
      estado: r.status(),
      tipo: (c['content-type'] || '').split(';')[0].trim(),
    });
  });
  page.on('requestfailed', (r) => {
    fallidos.push({ ruta: new URL(r.url()).pathname, por: (r.failure() || {}).errorText || '?' });
  });
  await page.goto(PAGINA, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  return { ctx, page, pedidos, afuera, errores, respuestas, fallidos };
}
// Lo que muestra el simulador para una fecha de notificación.
async function simular(page, iso) {
  await page.fill('#fechaGlosa', iso);
  await page.dispatchEvent('#fechaGlosa', 'change');
  return page.evaluate(() => ({
    resp: document.getElementById('fechaResp').textContent,
    grande: document.getElementById('resFecha').textContent,
    alerta: document.getElementById('resAlerta').textContent,
  }));
}
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = {};
  let { ctx, page, pedidos, afuera, errores, respuestas, fallidos } = await abrir(nav, 1280, 900);
  salida.pedidos = pedidos.filter((p) => !p.endsWith('.html'));
  salida.afuera = [...new Set(afuera)];
  salida.respuestas = respuestas;
  salida.fallidos = fallidos;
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
  salida.plazo = await simular(page, base);
  // La alerta se mide contra el día de hoy: con el 4 de diciembre de 2026 fijo, desde
  // el 26 de diciembre la página dice «Ese plazo ya pasó» y la prueba se caía sola.
  // Con la fecha de hoy el plazo siempre está corriendo; con una de 2020, siempre pasó.
  const isoDel = (desfase) => page.evaluate((n) => {
    const d = new Date(); d.setDate(d.getDate() + n);
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }, desfase);
  salida.hoy = await isoDel(0);
  salida.hace_una_semana = await isoDel(-7);
  salida.alerta_de_hoy = (await simular(page, salida.hoy)).alerta;
  salida.alerta_de_la_semana = (await simular(page, salida.hace_una_semana)).alerta;
  salida.alerta_de_2020 = (await simular(page, '2020-01-06')).alerta;
  // Cada día de 2026 a 2028 con el plazo que da la página: la prueba lo compara con
  // la cuenta del motor (festivos_colombia), con Semana Santa y los lunes festivos.
  salida.plazos = await page.evaluate(() => {
    const campo = document.getElementById('fechaGlosa');
    const grande = document.getElementById('resFecha');
    const out = {};
    for (const d = new Date(2026, 0, 1); d.getFullYear() < 2029; d.setDate(d.getDate() + 1)) {
      const iso = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
      campo.value = iso;
      campo.dispatchEvent(new Event('change'));
      out[iso] = grande.textContent;
    }
    return out;
  });
  await simular(page, base);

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
  await page.goto(PAGINA, { waitUntil: 'load' });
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

  // ── Lo que queda, con el reloj puesto el 29-12-2026: el día que vence la del 4-12 ──
  ({ ctx, page } = await abrir(nav, 1280, 900, new Date(2026, 11, 29, 10, 0, 0)));
  salida.con_reloj = {
    vence_hoy: (await simular(page, '2026-12-04')).alerta,
    queda_uno: (await simular(page, '2026-12-07')).alerta,
    ya_paso: (await simular(page, '2026-12-03')).alerta,
  };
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
def la_aplicacion():
    """El motor de verdad, escuchando en un puerto de este equipo.

    04-12-2026: antes la prueba se contestaba sola cada pedido desde `static/`,
    con el dominio inventado `motor.prueba`. Podía estar en verde mientras el
    motor no servía la página, no servía una letra o la servía con otro tipo de
    contenido. Ahora la levanta y le pide todo a él.

    Es el motor completo: el mismo que arranca en el PC y en el servidor, con
    sus capas y su montaje de /static (app/main.py), no una aplicación de
    mentira armada para la prueba.
    """
    import socket
    import threading

    import uvicorn

    from app.main import app

    # Un puerto libre que el sistema da y se suelta enseguida. La carrera es de
    # milisegundos y, si alguien lo toma primero, uvicorn no arranca y se ve.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    servidor = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="warning")
    )
    hilo = threading.Thread(target=servidor.run, name="motor-de-la-prueba", daemon=True)
    hilo.start()
    limite = time.monotonic() + 120
    while not servidor.started and time.monotonic() < limite:
        time.sleep(0.05)
    if not servidor.started:
        pytest.fail("el motor no alcanzó a arrancar para probar la landing")
    yield f"http://127.0.0.1:{puerto}"
    servidor.should_exit = True
    # Se espera a que cierre del todo: si se apaga mientras la prueba termina,
    # su último aviso sale cuando la sesión ya se cerró y ensucia el registro.
    hilo.join(timeout=60)


@pytest.fixture(scope="module")
def en_chromium(tmp_path_factory, la_aplicacion):
    modulos = _modulos_de_node()
    if not modulos:
        _sin_navegador("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("landing") / "landing.js"
    archivo.write_text(_GUION, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo), la_aplicacion],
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


class TestLoQueSirveLaAplicacion:
    """La página y sus archivos los sirve el motor, no esta prueba (04-12-2026).

    Antes, la prueba contestaba ella misma cada pedido desde `static/`, con un
    dominio inventado. Así podía estar en verde con el motor roto: una ruta que
    ya no existe, una letra que no se sirve, o un .js que sale con otro tipo y
    el navegador se niega a ejecutar (el motor manda `nosniff` en toda
    respuesta).
    """

    def test_la_pagina_sale_del_motor_como_pagina(self, en_chromium):
        pagina = [
            r
            for r in en_chromium["respuestas"]
            if r["ruta"].startswith("/static/glosas-a-tiempo.html")
        ]
        assert pagina, "el motor no contestó la página"
        for r in pagina:
            assert r["estado"] == 200, f"el motor no sirve la página: {r}"
            assert r["tipo"] == "text/html", f"la página sale con tipo {r['tipo']}"

    def test_cada_archivo_que_pide_llega_completo(self, en_chromium):
        pedidos = [r for r in en_chromium["respuestas"] if r["ruta"].startswith("/static/")]
        assert pedidos, "la página no pidió ningún archivo del motor"
        for r in pedidos:
            assert r["estado"] == 200, f"el motor no sirve {r['ruta']} (contesta {r['estado']})"
        fallidos = [f for f in en_chromium["fallidos"] if f["ruta"].startswith("/static/")]
        assert not fallidos, f"pedidos que no llegaron: {fallidos}"

    def test_cada_archivo_llega_con_su_tipo(self, en_chromium):
        # El motor manda `X-Content-Type-Options: nosniff`: con el tipo
        # equivocado, el navegador no ejecuta el .js ni aplica el .css y la
        # página se ve armada con pedazos.
        esperado = {".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript"}
        revisados = 0
        for r in en_chromium["respuestas"]:
            ruta = r["ruta"].split("?")[0]
            tipo = esperado.get(os.path.splitext(ruta)[1])
            if tipo is None:
                continue
            revisados += 1
            assert r["tipo"] == tipo, f"{ruta} sale como {r['tipo']} y no como {tipo}"
        assert revisados >= 2, "no se revisó ni el CSS ni el JavaScript"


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


_MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()


def _fecha_de(texto: str) -> date:
    """«mar, 29 de diciembre de 2026» → date(2026, 12, 29)."""
    m = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", texto)
    assert m, texto
    return date(int(m[3]), _MESES.index(m[2]) + 1, int(m[1]))


def _mas_habiles(desde: date, n: int) -> date:
    """La cuenta del motor: n días hábiles después de `desde`, sin festivos."""
    d = desde
    while n:
        d += timedelta(days=1)
        if es_habil(d):
            n -= 1
    return d


class TestElSimuladorDePlazos:
    def test_quince_habiles_sin_los_festivos(self, en_chromium):
        # 4 de diciembre de 2026 + 15 días hábiles: el 8 y el 25 de diciembre son
        # festivos, así que vence el 29. Hasta el 15-12-2026 la página decía el 25.
        assert _mas_habiles(date(2026, 12, 4), 15) == date(2026, 12, 29)
        assert "29 de diciembre de 2026" in en_chromium["plazo"]["grande"]

    def test_el_plazo_de_cada_dia_es_el_del_motor(self, en_chromium):
        """Los 1.096 días de 2026 a 2028: Semana Santa, los lunes de la Ley 51 de
        1983 y diciembre. La página y el motor cuentan los festivos igual."""
        plazos = en_chromium["plazos"]
        assert len(plazos) == 1096
        distintos = [
            (iso, texto, _mas_habiles(date.fromisoformat(iso), 15).isoformat())
            for iso, texto in plazos.items()
            if _fecha_de(texto) != _mas_habiles(date.fromisoformat(iso), 15)
        ]
        assert not distintos, distintos[:5]

    def test_la_alerta_se_mide_contra_el_dia_de_hoy(self, en_chromium):
        """Con la fecha de hoy le quedan días; con una de 2020 el plazo ya pasó.
        Antes se miraba con el 4-12-2026 fijo, y la prueba se caía sola el 26-12-2026."""
        assert "Le quedan 15 días hábiles" in en_chromium["alerta_de_hoy"]
        assert "Ese plazo ya pasó" in en_chromium["alerta_de_2020"]

    def test_lo_que_queda_se_cuenta_desde_hoy(self, en_chromium):
        """Una glosa de hace una semana ya gastó días. Hasta el 15-12-2026 también
        decía «Le quedan 15 días hábiles», porque se contaba desde la notificación."""
        hoy = date.fromisoformat(en_chromium["hoy"])
        semana = date.fromisoformat(en_chromium["hace_una_semana"])
        quedan = dias_habiles_entre(hoy, _mas_habiles(semana, 15))
        assert 10 <= quedan < 15
        assert f"Le quedan {quedan} días hábiles" in en_chromium["alerta_de_la_semana"]

    def test_el_ultimo_dia_y_el_penultimo_lo_dicen_claro(self, en_chromium):
        """Con el reloj en el 29-12-2026: la del 4-12 vence ese día, la del 7-12 al
        siguiente y la del 3-12 ya pasó (venció el 28)."""
        r = en_chromium["con_reloj"]
        assert r["vence_hoy"].startswith("Hoy vence el plazo para responder."), r
        assert r["queda_uno"].startswith("Le queda 1 día hábil para responder."), r
        assert r["ya_paso"].startswith("Ese plazo ya pasó."), r

    def test_la_ayuda_ya_no_pide_sumar_festivos_a_mano(self):
        assert "sin los festivos de Colombia" in HTML
        assert "súmele un día" not in HTML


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
