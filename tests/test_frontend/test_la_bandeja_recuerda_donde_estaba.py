"""La bandeja recuerda dónde estaba (F-07, fase F0 de la revisión, 20-11-2026).

La revisión de experiencia que Yesid pegó el 20-11-2026 (PN-67,
docs/REVISION_DE_EXPERIENCIA_20-11-2026.md), hallazgo F-07: «la dirección solo
guarda q y glosa. Pestaña, causal, entidad, alcance y página viven en memoria: al
recargar, al volver de Analizar o al compartir el enlace, el usuario aterriza en
"Abiertas" página 1. Con 7.000 glosas, eso es volver a empezar el triage».

La fase F0 del plan pide tres pruebas, y aquí están, en el navegador y contra el
motor de verdad (con glosas inventadas, tests/test_frontend/navegador/
motor_de_la_bandeja.py):
1. la dirección devuelve el mismo sitio: cada uno de los siete datos de la tabla
   (alcance, pestana, causal, entidad, q, pagina y glosa), todos juntos, al
   recargar y al volver de «Analizar»;
2. la entidad de la barra de arriba manda;
3. los enlaces viejos (?veredicto=LISTO, ?vence=1, ?vencidas=1) siguen entrando.

Y lo de «Atrás»: la dirección se reemplaza, no se acumula, así que «Atrás» sale de
la bandeja.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from test_la_pagina_se_recarga_sola import (
    NAVEGADOR,
    _guion_en_el_navegador,
    _modulos_de_node,
)

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
BASE_JS = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _funcion(texto: str, nombre: str) -> str:
    """El cuerpo de una función del módulo (las del módulo van con dos espacios)."""
    i = texto.index(f"  function {nombre}(")
    return texto[i : texto.index("\n  }\n", i)]


# ── Por el texto: lo que se ve sin abrir el navegador ───────────────────────


def test_la_direccion_lleva_el_sitio_completo():
    """Los siete datos de la tabla de la revisión."""
    f = _funcion(BANDEJA, "direccion")
    for clave in ("pestana", "alcance", "causal", "entidad", "q", "pagina", "glosa"):
        assert f"p.set('{clave}'" in f, clave


def test_se_reemplaza_y_no_se_acumula():
    """«Atrás» sigue saliendo de la bandeja: un clic adentro no suma paradas."""
    assert "history.replaceState(null, '', nueva)" in _funcion(BANDEJA, "fijarDireccion")
    assert "pushState" not in BANDEJA
    assert "location.hash =" not in BANDEJA


@pytest.mark.parametrize(
    "funcion, despues_de",
    [
        ("pintarPestanas", "aplicarPestana(b.getAttribute('data-pestana'));"),
        ("pintarAlcance", "filtros.alcance = b.getAttribute('data-alcance');"),
        ("pintarLista", "filtros.pagina += Number(b.getAttribute('data-pag'));"),
        ("buscarEnTodas", "aplicarPestana('todas');"),
        ("mostrar", "filtros.q = cont.querySelector('#bj-q').value.trim();"),
        ("abrirFicha", "elegida = String(glosaId);"),
    ],
)
def test_cada_cambio_queda_en_la_direccion(funcion, despues_de):
    """La pestaña, el alcance, la página, «Ver en Todas», los filtros y la glosa
    que se abre: cada uno reescribe la dirección enseguida."""
    f = _funcion(BANDEJA, funcion)
    i = f.index(despues_de)
    assert "fijarDireccion();" in f[i : i + 300], funcion


def test_los_enlaces_viejos_se_siguen_leyendo():
    f = _funcion(BANDEJA, "leerLaDireccion")
    for viejo in (
        "params.get('veredicto') === 'LISTO'",
        "params.get('veredicto') === 'NO_LISTO'",
        "params.get('vencidas')",
        "params.get('vence')",
    ):
        assert viejo in f, viejo
    # Y la dirección queda en el formato nuevo apenas se entra.
    mostrar = _funcion(BANDEJA, "mostrar")
    assert mostrar.index("leerLaDireccion(params);") < mostrar.index("fijarDireccion();")


def test_la_barra_de_arriba_avisa_antes_de_pintar():
    """La barra manda: avisa a la bandeja antes de volver a pintar la pantalla,
    para que la dirección ya no traiga la entidad vieja."""
    i = BASE_JS.index("document.getElementById('v2-entidad').addEventListener('change'")
    bloque = BASE_JS[i : BASE_JS.index("});", i)]
    assert bloque.index("v2:entidad-de-arriba") < bloque.index("mostrarLaDeLaDireccion();")
    assert "window.addEventListener('v2:entidad-de-arriba'" in BANDEJA


def test_la_fila_abierta_queda_a_la_vista_al_volver():
    f = _funcion(BANDEJA, "pintarLista")
    i = f.index("if (restaurarFila) {")
    assert "scrollIntoView({ block: 'center' })" in f[i : i + 300]
    assert "restaurarFila = true;" in _funcion(BANDEJA, "mostrar")


# ── En el navegador, contra el motor de verdad ──────────────────────────────


def arrancar_el_motor_de_la_bandeja(tmp_path_factory, **extra: str):
    """El motor de la bandeja (`navegador/motor_de_la_bandeja.py`), con lo que
    pida cada prueba en el entorno (`BANDEJA_CON_BORRADORES="1"`, PN-80)."""
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    carpeta = tmp_path_factory.mktemp("bandeja_direccion")
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    entorno.update(extra)
    motor = subprocess.Popen(
        # Puerto 0: el sistema escoge uno libre y el motor escribe cuál fue.
        [sys.executable, str(NAVEGADOR / "motor_de_la_bandeja.py"), str(carpeta), "0"],
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        aviso = carpeta / "puerto.txt"
        limite = time.time() + 300
        while time.time() < limite:
            if motor.poll() is not None:
                pytest.fail("el motor de prueba se cerró al arrancar")
            try:
                base = f"http://127.0.0.1:{int(aviso.read_text(encoding='utf-8'))}"
                urllib.request.urlopen(base + "/", timeout=5)
                if (carpeta / "clave.txt").exists():
                    break
            except Exception:
                time.sleep(1)
        else:
            pytest.fail("el motor de prueba no arrancó en 5 minutos")
        yield {"base": base, "carpeta": carpeta, "modulos": modulos, "entorno": entorno}
    finally:
        motor.terminate()
        try:
            motor.wait(timeout=20)
        except subprocess.TimeoutExpired:  # pragma: no cover
            motor.kill()


@pytest.fixture(scope="module")
def motor_de_la_bandeja(tmp_path_factory):
    yield from arrancar_el_motor_de_la_bandeja(tmp_path_factory)


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const limpio = (t) => String(t || '').replace(/\s+/g, ' ').trim();
let n = 0;

async function entrar(nav, usuario) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: usuario, password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(usuario + ': ' + String(e.message)));
  page.listas = [];
  page.on('request', (q) => {
    const u = q.url();
    if (u.includes('/bandeja-glosas?') && u.includes('por_pagina=30')) page.listas.push(u.slice(u.indexOf('?') + 1));
  });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, nombre, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
    sessionStorage.removeItem('v2_entidad');
  }, [s.access_token, s.nombre, s.rol]);
  page.token = s.access_token;
  return page;
}
async function pedir(page, ruta) {
  const r = await fetch(BASE + ruta, { headers: { Authorization: 'Bearer ' + page.token } });
  return r.json();
}
// Espera a que el motor reciba un pedido de la lista que cumpla `cumple`.
async function esperarLista(page, cumple) {
  const limite = Date.now() + 30000;
  while (Date.now() < limite) {
    if (page.listas.some(cumple)) return;
    await page.waitForTimeout(100);
  }
  throw new Error('la bandeja no pidió la lista esperada: ' + JSON.stringify(page.listas));
}
// Lo que se ve en la bandeja y lo último que se le pidió al motor.
async function sitio(page) {
  await page.waitForSelector('#bj-lista .bj-fila, #bj-lista [data-vacio]', { timeout: 30000 });
  await page.waitForTimeout(400); // las cifras y el alcance llegan después
  return page.evaluate((listas) => {
    const q = (s) => document.querySelector(s);
    const elegida = q('#bj-lista .bj-elegida');
    const r = elegida && elegida.getBoundingClientRect();
    // Lo que se ve: la parte de la pantalla (#v2-pantalla, que es la que se
    // desplaza) que cabe en la ventana.
    const m = q('#v2-pantalla').getBoundingClientRect();
    const arriba = Math.max(m.top, 0) - 1;
    const abajo = Math.min(m.bottom, innerHeight) + 1;
    const pest = q('#bj-pestanas [aria-selected="true"]');
    const pag = q('#bj-lista .v2-paginas .v2-mono');
    const alcance = q('#bj-alcance [aria-pressed="true"]');
    return {
      direccion: Object.fromEntries(new URLSearchParams((location.hash.split('?')[1]) || '')),
      pantalla: location.hash.split('?')[0],
      pestana: pest ? pest.getAttribute('data-pestana') : null,
      causal: q('#bj-causal').value,
      entidad: q('#bj-entidad').value,
      q: q('#bj-q').value,
      pagina: pag ? pag.textContent.trim() : null,
      alcance_boton: alcance ? alcance.getAttribute('data-alcance') : null,
      elegida: elegida ? elegida.getAttribute('data-glosa') : null,
      a_la_vista: !!(r && r.top >= arriba && r.bottom <= abajo),
      lista: Object.fromEntries(new URLSearchParams(listas[listas.length - 1] || '')),
    };
  }, page.listas);
}
async function ficha(page) {
  await page.waitForSelector('#bj-ficha .fx-factura', { timeout: 30000 });
  return limpio(await page.textContent('#bj-ficha .fx-factura'));
}
// Una carga completa de la página: una recarga, un enlace compartido.
async function ir(page, hash) {
  page.listas.length = 0;
  await page.goto(BASE + '/?festivo=off&p=' + ++n + hash);
  return sitio(page);
}

// El navegador se cierra siempre, también si algo falla: si no, node se
// queda esperando y la prueba no termina hasta su límite.
let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');

  // Las glosas que se van a abrir, escogidas de lo que de verdad trae el motor.
  const p1 = await pedir(g, '/bandeja-glosas?alcance=mias&vista=abiertas&pagina=1&por_pagina=30');
  const abajo = p1.items[28];
  const p2 = await pedir(g, '/bandeja-glosas?alcance=mias&vista=todas&pagina=2&por_pagina=30&vencidas=true&causal=TA&entidad=COOSALUD&q=HUS00009100');
  const de_la_2 = p2.items[17];
  salida.escogidas = {
    abajo: { id: String(abajo.id), factura: abajo.factura },
    de_la_2: { id: String(de_la_2.id), factura: de_la_2.factura },
  };

  // 1. Cada dato de la dirección, uno por uno (las siete de la tabla).
  salida.uno = {};
  salida.uno.pestana = await ir(g, '#/bandeja?pestana=vencidas');
  salida.uno.causal = await ir(g, '#/bandeja?pestana=abiertas&causal=SO');
  salida.uno.entidad = await ir(g, '#/bandeja?pestana=abiertas&entidad=SANITAS');
  salida.uno.q = await ir(g, '#/bandeja?pestana=abiertas&q=HUS0000920002');
  salida.uno.pagina = await ir(g, '#/bandeja?pestana=abiertas&pagina=2');
  salida.uno.glosa = await ir(g, '#/bandeja?pestana=abiertas&glosa=' + abajo.id);
  salida.uno.glosa_ficha = await ficha(g);
  // El gestor no ve «todas» aunque la dirección lo pida: el motor le da las suyas
  // y la dirección queda diciendo lo que se ve.
  salida.uno.alcance_gestor = await ir(g, '#/bandeja?pestana=abiertas&alcance=todas');
  salida.uno.alcance_gestor.pedidos = g.listas.map((x) => Object.fromEntries(new URLSearchParams(x)).alcance);
  const c = await entrar(nav, 'coordinador@prueba.local');
  salida.uno.alcance_coord = await ir(c, '#/bandeja?pestana=abiertas&alcance=mias');

  // 2. Todo junto, y una recarga lo devuelve igual.
  const todo = '#/bandeja?pestana=vencidas&causal=TA&entidad=COOSALUD&q=HUS00009100&pagina=2&glosa=' + de_la_2.id;
  salida.todo = await ir(g, todo);
  salida.todo.ficha = await ficha(g);
  g.listas.length = 0;
  await g.reload();
  salida.todo_recarga = await sitio(g);
  salida.todo_recarga.ficha = await ficha(g);
  // Una página que ya no existe: la última que sí tiene glosas.
  salida.pagina_de_mas = await ir(g, '#/bandeja?pestana=vencidas&pagina=9');

  // 3. Al volver de «Analizar», todo sigue donde estaba.
  await ir(g, todo);
  await ficha(g);
  await g.evaluate((id) => V2.ir('#/analizar?responder=' + id), de_la_2.id);
  await g.waitForFunction(() => location.hash.indexOf('#/analizar') === 0, null, { timeout: 15000 });
  await g.waitForTimeout(1500);
  g.listas.length = 0;
  await g.goBack();
  salida.vuelta_de_analizar = await sitio(g);
  salida.vuelta_de_analizar.ficha = await ficha(g);

  // 4. «Atrás» sale de la bandeja: lo que se hace adentro no suma paradas.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/inicio');
  await g.waitForSelector('#v2-pantalla .page-title', { timeout: 30000 });
  g.listas.length = 0;
  await g.evaluate(() => { location.hash = '#/bandeja?pestana=abiertas'; });
  await sitio(g);
  const antes = await g.evaluate(() => history.length);
  await g.click('#bj-lista .bj-fila >> nth=3');
  await ficha(g);
  await g.click('#bj-pestanas [data-pestana="vencidas"]');
  await esperarLista(g, (x) => x.includes('vencidas=true'));
  await sitio(g);
  await g.click('#bj-lista [data-pag="1"]');
  await esperarLista(g, (x) => x.includes('vencidas=true') && x.includes('pagina=2'));
  await g.waitForFunction(() => /Pág 2/.test((document.querySelector('#bj-lista .v2-paginas') || {}).textContent || ''), null, { timeout: 15000 });
  await g.selectOption('#bj-causal', 'TA');
  await esperarLista(g, (x) => x.includes('causal=TA'));
  salida.atras = { adentro: await sitio(g) };
  salida.atras.paradas_antes = antes;
  salida.atras.paradas_despues = await g.evaluate(() => history.length);
  await g.goBack();
  await g.waitForTimeout(800);
  salida.atras.despues = await g.evaluate(() => location.hash);

  // 5. Los enlaces viejos siguen entrando, y la dirección se reescribe.
  salida.viejos = {};
  salida.viejos.listo = await ir(g, '#/bandeja?veredicto=LISTO');
  salida.viejos.no_listo = await ir(g, '#/bandeja?veredicto=NO_LISTO');
  salida.viejos.vencidas = await ir(g, '#/bandeja?vencidas=1');
  salida.viejos.vence = await ir(g, '#/bandeja?vence=1');
  salida.viejos.glosa = await ir(g, '#/bandeja?glosa=' + abajo.id);
  salida.viejos.glosa_ficha = await ficha(g);
  salida.viejos.q = await ir(g, '#/bandeja?q=HUS0000920002');

  // 6. La barra de arriba manda.
  salida.arriba = {};
  salida.arriba.antes = await ir(g, '#/bandeja?pestana=abiertas&entidad=SANITAS&pagina=1');
  await g.waitForFunction(() => [...document.querySelectorAll('#v2-entidad option')].some((o) => o.value === 'COOSALUD'), null, { timeout: 30000 });
  g.listas.length = 0;
  await g.selectOption('#v2-entidad', 'COOSALUD');
  await esperarLista(g, (x) => x.includes('entidad=COOSALUD'));
  salida.arriba.coosalud = await sitio(g);
  g.listas.length = 0;
  await g.selectOption('#v2-entidad', '');
  await esperarLista(g, (x) => !x.includes('entidad='));
  salida.arriba.todas = await sitio(g);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
def salida(motor_de_la_bandeja):
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_direccion.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


class TestLaDireccionDevuelveElMismoSitio:
    """Prueba 1 de F0: cada dato de la tabla, uno por uno, y todos juntos."""

    def test_la_pestana(self, salida):
        s = salida["uno"]["pestana"]
        assert s["direccion"] == {"pestana": "vencidas"}
        assert s["pestana"] == "vencidas"
        assert s["lista"]["vencidas"] == "true" and s["lista"]["vista"] == "todas"
        assert s["pagina"] == "Pág 1 de 3"

    def test_la_causal(self, salida):
        s = salida["uno"]["causal"]
        assert s["direccion"] == {"pestana": "abiertas", "causal": "SO"}
        assert s["causal"] == "SO" and s["lista"]["causal"] == "SO"

    def test_la_entidad(self, salida):
        s = salida["uno"]["entidad"]
        assert s["direccion"] == {"pestana": "abiertas", "entidad": "SANITAS"}
        assert s["entidad"] == "SANITAS" and s["lista"]["entidad"] == "SANITAS"

    def test_lo_buscado(self, salida):
        """Con algo buscado se abre la primera que lo trae, y la dirección lo dice."""
        s = salida["uno"]["q"]
        assert s["q"] == "HUS0000920002" and s["lista"]["q"] == "HUS0000920002"
        assert s["direccion"]["q"] == "HUS0000920002"
        assert s["direccion"]["glosa"] == s["elegida"]

    def test_la_pagina(self, salida):
        s = salida["uno"]["pagina"]
        assert s["direccion"] == {"pestana": "abiertas", "pagina": "2"}
        assert s["pagina"] == "Pág 2 de 3" and s["lista"]["pagina"] == "2"

    def test_la_glosa_abierta_y_su_fila_a_la_vista(self, salida):
        abajo = salida["escogidas"]["abajo"]
        s = salida["uno"]["glosa"]
        assert s["direccion"] == {"pestana": "abiertas", "glosa": abajo["id"]}
        assert s["elegida"] == abajo["id"]
        assert salida["uno"]["glosa_ficha"] == abajo["factura"]
        # Es la fila 29 de 30: la lista baja hasta ella.
        assert s["a_la_vista"] is True

    def test_el_alcance_de_coordinacion(self, salida):
        s = salida["uno"]["alcance_coord"]
        assert s["direccion"] == {"pestana": "abiertas", "alcance": "mias"}
        assert s["lista"]["alcance"] == "mias" and s["alcance_boton"] == "mias"

    def test_el_gestor_no_ve_todas_aunque_la_direccion_lo_pida(self, salida):
        """El motor le da las suyas y la dirección queda diciendo lo que se ve."""
        s = salida["uno"]["alcance_gestor"]
        assert s["pedidos"] == ["todas"]
        assert s["direccion"] == {"pestana": "abiertas"}
        assert s["pagina"] == "Pág 1 de 3"  # 78 suyas, no las 83 de todos

    def test_todo_junto_y_al_recargar_igual(self, salida):
        de_la_2 = salida["escogidas"]["de_la_2"]
        esperado = {
            "pestana": "vencidas",
            "causal": "TA",
            "entidad": "COOSALUD",
            "q": "HUS00009100",
            "pagina": "2",
            "glosa": de_la_2["id"],
        }
        for clave in ("todo", "todo_recarga"):
            s = salida[clave]
            assert s["direccion"] == esperado, clave
            assert (s["pestana"], s["causal"], s["entidad"], s["q"]) == (
                "vencidas",
                "TA",
                "COOSALUD",
                "HUS00009100",
            ), clave
            assert s["pagina"] == "Pág 2 de 3", clave
            assert s["elegida"] == de_la_2["id"] and s["ficha"] == de_la_2["factura"], clave
            assert s["a_la_vista"] is True, clave
            lista = s["lista"]
            assert (lista["vista"], lista["vencidas"], lista["pagina"]) == ("todas", "true", "2")
            assert (lista["causal"], lista["entidad"], lista["q"]) == (
                "TA",
                "COOSALUD",
                "HUS00009100",
            )

    def test_al_volver_de_analizar_todo_sigue_donde_estaba(self, salida):
        """Lo que pidió la revisión: «cada vuelta de Analizar reinicia el triage»."""
        antes, despues = salida["todo"], salida["vuelta_de_analizar"]
        for clave in (
            "direccion",
            "pestana",
            "causal",
            "entidad",
            "q",
            "pagina",
            "elegida",
            "ficha",
        ):
            assert despues[clave] == antes[clave], clave
        assert despues["a_la_vista"] is True

    def test_una_pagina_que_ya_no_existe_lleva_a_la_ultima(self, salida):
        s = salida["pagina_de_mas"]
        assert s["direccion"] == {"pestana": "vencidas", "pagina": "3"}
        assert s["pagina"] == "Pág 3 de 3"


class TestLaBarraDeArribaManda:
    """Prueba 2 de F0: la entidad de la barra de arriba gana sobre la que traía
    el enlace, y las dos nunca dicen cosas distintas."""

    def test_el_enlace_trae_su_entidad(self, salida):
        s = salida["arriba"]["antes"]
        assert s["entidad"] == "SANITAS" and s["lista"]["entidad"] == "SANITAS"

    def test_al_escoger_otra_arriba_gana_esa(self, salida):
        s = salida["arriba"]["coosalud"]
        assert s["direccion"] == {"pestana": "abiertas", "entidad": "COOSALUD"}
        assert s["entidad"] == "COOSALUD" and s["lista"]["entidad"] == "COOSALUD"

    def test_con_todas_las_entidades_no_queda_ninguna(self, salida):
        s = salida["arriba"]["todas"]
        assert s["direccion"] == {"pestana": "abiertas"}
        assert s["entidad"] == "" and "entidad" not in s["lista"]


class TestLosEnlacesViejosSiguenEntrando:
    """Prueba 3 de F0: los de Inicio y los correos anteriores se entienden al
    entrar, y la dirección se reescribe al formato nuevo."""

    @pytest.mark.parametrize(
        "enlace, pestana, en_la_lista",
        [
            ("listo", "listas", ("veredicto", "LISTO")),
            ("no_listo", "nolistas", ("veredicto", "NO_LISTO")),
            ("vencidas", "vencidas", ("vencidas", "true")),
            ("vence", "vencen", ("vence", "true")),
        ],
    )
    def test_cada_enlace_viejo(self, salida, enlace, pestana, en_la_lista):
        s = salida["viejos"][enlace]
        assert s["pestana"] == pestana
        assert s["direccion"] == {"pestana": pestana}
        assert s["lista"][en_la_lista[0]] == en_la_lista[1]

    def test_el_enlace_a_una_glosa(self, salida):
        """Inicio, «Radicar respuestas» y otras pantallas mandan #/bandeja?glosa=…"""
        abajo = salida["escogidas"]["abajo"]
        s = salida["viejos"]["glosa"]
        assert s["direccion"] == {"pestana": "abiertas", "glosa": abajo["id"]}
        assert salida["viejos"]["glosa_ficha"] == abajo["factura"]
        assert s["a_la_vista"] is True

    def test_el_buscador_de_arriba(self, salida):
        s = salida["viejos"]["q"]
        assert s["q"] == "HUS0000920002" and s["direccion"]["q"] == "HUS0000920002"


class TestAtrasSaleDeLaBandeja:
    def test_lo_que_se_hace_adentro_queda_en_la_direccion(self, salida):
        s = salida["atras"]["adentro"]
        assert s["direccion"]["pestana"] == "vencidas" and s["direccion"]["causal"] == "TA"
        assert s["direccion"]["glosa"] == s["elegida"]

    def test_no_suma_paradas_y_atras_vuelve_al_inicio(self, salida):
        a = salida["atras"]
        assert a["paradas_despues"] == a["paradas_antes"]
        assert a["despues"].startswith("#/inicio")
