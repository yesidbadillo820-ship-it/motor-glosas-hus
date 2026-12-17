"""La bandeja se recorre sin volver a la lista (F3 de la revisión, 20-11-2026).

La revisión de experiencia del 20-11-2026 (PN-67,
docs/REVISION_DE_EXPERIENCIA_20-11-2026.md, secciones 3.3 y 3.4 de la parte 2)
encontró, en la Bandeja:
- «No hay forma de pasar a la siguiente glosa sin volver a la lista» →
  «"Siguiente glosa" y "Anterior", con j/k»;
- «[Las filas] no se pueden recorrer con el teclado» → «filas enfocables + j/k
  para bajar y subir + Enter para abrir»;
- «Paginación ‹ ›: 26 px y sin números de página» → «36 px, con "1 2 3 … 24"».

Se prueba en el navegador, contra el motor de verdad con 78 glosas inventadas del
gestor (tests/test_frontend/navegador/motor_de_la_bandeja.py): tres páginas de 30,
30 y 18.

Lo que no se hizo de esa misma tabla, y por qué: «Marcar radicada» solo con
respuesta choca con P-192 (queda en P-238); que la ficha avance sola al cerrar una
acción cambia lo que pasa después de cada botón y no se hace sin preguntar.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
AYUDA = (RAIZ / "static" / "sinac-ux.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = BANDEJA.index(f"  function {nombre}(")
    return BANDEJA[i : BANDEJA.index("\n  }\n", i)]


# ── Por el texto ────────────────────────────────────────────────────────────


def test_j_y_k_no_se_atrapan_mientras_se_escribe():
    i = BANDEJA.index("document.addEventListener('keydown', function (e) {")
    bloque = BANDEJA[i : BANDEJA.index("\n  });\n", i)]
    assert "tecla !== 'j' && tecla !== 'k'" in bloque
    # Ni con Ctrl, Alt o ⌘ (los atajos de siempre), ni dejando la tecla oprimida.
    assert "e.ctrlKey || e.metaKey || e.altKey || e.repeat" in bloque
    # Ni escribiendo, ni con una ventana abierta, ni fuera de la bandeja.
    assert "INPUT|TEXTAREA|SELECT" in bloque and "isContentEditable" in bloque
    assert ".v2-ventana-fondo" in bloque
    assert "#\\/bandeja" in bloque


def test_la_ficha_trae_anterior_y_siguiente():
    f = _funcion("barraDePaso")
    assert "‹ Anterior" in f and "Siguiente ›" in f
    assert "(tecla K)" in f and "(tecla J)" in f
    assert "barraDePaso(f.id)" in _funcion("pintarFicha")


def test_en_el_borde_de_la_pagina_sigue_con_la_de_al_lado():
    f = _funcion("pasar")
    assert "alPintar = 'primera';" in f and "alPintar = 'ultima';" in f
    assert "fijarDireccion();" in f


def test_los_numeros_de_pagina():
    f = _funcion("numerosDePagina")
    assert "[1, total, actual - 1, actual, actual + 1]" in f
    assert "…" in f and 'aria-current="page"' in f


def test_los_botones_de_pagina_miden_36_px():
    assert (
        ".bj-lista .v2-paginas-botones button { width: auto; min-width: 36px; height: 36px;" in CSS
    )


def test_la_ayuda_de_atajos_dice_j_y_k():
    assert "En la Bandeja: la siguiente / la anterior glosa" in AYUDA


# ── En el navegador, contra el motor de verdad ──────────────────────────────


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
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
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
async function ir(page, hash) {
  page.listas.length = 0;
  await page.goto(BASE + '/?festivo=off&p=' + ++n + hash);
  await page.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
  await page.waitForTimeout(400);
}
// Espera a que la ficha muestre esa factura.
async function fichaDe(page, factura) {
  await page.waitForFunction((f) => {
    const x = document.querySelector('#bj-ficha .fx-factura');
    return x && x.textContent.trim() === f;
  }, factura, { timeout: 30000 });
}
// La ficha abierta, su barra de paso y la fila elegida.
async function estado(page) {
  await page.waitForSelector('#bj-ficha .fx-pasar', { timeout: 30000 });
  return page.evaluate(() => {
    const q = (s) => document.querySelector(s);
    const elegida = q('#bj-lista .bj-elegida');
    const anterior = q('#bj-ficha [data-pasar="-1"]');
    const siguiente = q('#bj-ficha [data-pasar="1"]');
    return {
      ficha: q('#bj-ficha .fx-factura').textContent.trim(),
      paso: q('#bj-ficha .fx-pasar').textContent.replace(/\s+/g, ' ').trim(),
      anterior_apagado: anterior.disabled,
      siguiente_apagado: siguiente.disabled,
      elegida: elegida ? elegida.getAttribute('data-glosa') : null,
      enfocada: document.activeElement && document.activeElement.classList.contains('bj-fila')
        ? document.activeElement.getAttribute('data-glosa') : null,
      direccion: Object.fromEntries(new URLSearchParams((location.hash.split('?')[1]) || '')),
      pagina: (q('#bj-lista .v2-paginas .v2-mono') || {}).textContent || null,
    };
  });
}

// El navegador se cierra siempre, también si algo falla: si no, node se
// queda esperando y la prueba no termina hasta su límite.
let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');
  const ruta = '/bandeja-glosas?alcance=mias&vista=abiertas&por_pagina=30&pagina=';
  const p1 = (await pedir(g, ruta + '1')).items;
  const p2 = (await pedir(g, ruta + '2')).items;
  const p3 = (await pedir(g, ruta + '3')).items;
  salida.cuantas = [p1.length, p2.length, p3.length];

  // 1. Los números de página.
  await ir(g, '#/bandeja?pestana=abiertas');
  salida.numeros = await g.$$eval('#bj-lista [data-ir]', (xs) => xs.map((x) => ({ n: x.textContent.trim(), actual: x.getAttribute('aria-current') === 'page' })));
  salida.alto_boton = await g.$eval('#bj-lista [data-ir="2"]', (x) => Math.round(x.getBoundingClientRect().height));

  // 2. Con la primera abierta: j baja, k sube, y los botones de la ficha hacen lo mismo.
  await g.click('#bj-lista .bj-fila >> nth=0');
  await fichaDe(g, p1[0].factura);
  salida.primera = await estado(g);
  await g.keyboard.press('j');
  await fichaDe(g, p1[1].factura);
  salida.con_j = await estado(g);
  await g.keyboard.press('k');
  await fichaDe(g, p1[0].factura);
  salida.con_k = await estado(g);
  // En la primera de todas, k no hace nada.
  await g.keyboard.press('k');
  await g.waitForTimeout(800);
  salida.k_en_la_primera = await estado(g);
  await g.click('#bj-ficha [data-pasar="1"]');
  await fichaDe(g, p1[1].factura);
  salida.boton_siguiente = await estado(g);
  await g.click('#bj-ficha [data-pasar="-1"]');
  await fichaDe(g, p1[0].factura);
  salida.boton_anterior = await estado(g);

  // 3. Mientras se escribe en el buscador, j es una letra y no mueve la ficha.
  await g.click('#bj-q');
  await g.keyboard.press('j');
  await g.waitForTimeout(1500);
  salida.escribiendo = { q: await g.$eval('#bj-q', (x) => x.value), ficha: limpio(await g.textContent('#bj-ficha .fx-factura')) };

  // 4. Enter sobre una fila la abre.
  await ir(g, '#/bandeja?pestana=abiertas');
  await g.focus('#bj-lista .bj-fila >> nth=4');
  await g.keyboard.press('Enter');
  await fichaDe(g, p1[4].factura);
  salida.enter = await estado(g);

  // 5. En el borde de la página: j sigue con la primera de la página 2, y k vuelve.
  await ir(g, '#/bandeja?pestana=abiertas&glosa=' + p1[29].id);
  await fichaDe(g, p1[29].factura);
  salida.borde = await estado(g);
  g.listas.length = 0;
  await g.keyboard.press('j');
  await fichaDe(g, p2[0].factura);
  salida.pagina_2 = await estado(g);
  salida.pagina_2.pidio = g.listas.slice();
  await g.keyboard.press('k');
  await fichaDe(g, p1[29].factura);
  salida.vuelta_1 = await estado(g);

  // 6. La última de todas: «Siguiente» apagado y j no hace nada.
  await ir(g, '#/bandeja?pestana=abiertas&pagina=3&glosa=' + p3[p3.length - 1].id);
  await fichaDe(g, p3[p3.length - 1].factura);
  salida.ultima = await estado(g);
  await g.keyboard.press('j');
  await g.waitForTimeout(800);
  salida.j_en_la_ultima = await estado(g);

  // 7. Un número de página lleva a esa página.
  await g.click('#bj-lista [data-ir="1"]');
  await g.waitForFunction(() => /Pág 1 de 3/.test((document.querySelector('#bj-lista .v2-paginas') || {}).textContent || ''), null, { timeout: 15000 });
  salida.numero_1 = { pagina: limpio(await g.textContent('#bj-lista .v2-paginas .v2-mono')), direccion: await g.evaluate(() => Object.fromEntries(new URLSearchParams((location.hash.split('?')[1]) || ''))) };

  salida.facturas = { p1_0: p1[0].factura, p1_1: p1[1].factura, p1_4: p1[4].factura, p1_29: p1[29].factura, p2_0: p2[0].factura, p3_ultima: p3[p3.length - 1].factura,
    ids: { p1_0: String(p1[0].id), p1_1: String(p1[1].id), p1_29: String(p1[29].id), p2_0: String(p2[0].id) } };
  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_teclado.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []
    assert salida["cuantas"] == [30, 30, 18]


def test_los_numeros_de_pagina_en_la_pantalla(salida):
    assert salida["numeros"] == [
        {"n": "1", "actual": True},
        {"n": "2", "actual": False},
        {"n": "3", "actual": False},
    ]
    assert salida["alto_boton"] >= 36


def test_j_baja_y_k_sube(salida):
    f = salida["facturas"]
    assert salida["primera"]["ficha"] == f["p1_0"]
    con_j = salida["con_j"]
    assert con_j["ficha"] == f["p1_1"] and "2 de 78" in con_j["paso"]
    assert con_j["direccion"]["glosa"] == f["ids"]["p1_1"]
    # La fila escogida queda marcada y con el foco: Enter y Tab siguen de ahí.
    assert con_j["elegida"] == con_j["enfocada"] == f["ids"]["p1_1"]
    assert salida["con_k"]["ficha"] == f["p1_0"] and "1 de 78" in salida["con_k"]["paso"]


def test_en_la_primera_anterior_esta_apagado_y_k_no_hace_nada(salida):
    assert salida["primera"]["anterior_apagado"] is True
    assert salida["primera"]["siguiente_apagado"] is False
    assert salida["k_en_la_primera"]["ficha"] == salida["facturas"]["p1_0"]


def test_los_botones_de_la_ficha(salida):
    f = salida["facturas"]
    assert salida["boton_siguiente"]["ficha"] == f["p1_1"]
    assert salida["boton_anterior"]["ficha"] == f["p1_0"]


def test_mientras_se_escribe_j_es_una_letra(salida):
    assert salida["escribiendo"] == {"q": "j", "ficha": salida["facturas"]["p1_0"]}


def test_enter_abre_la_fila(salida):
    assert salida["enter"]["ficha"] == salida["facturas"]["p1_4"]
    assert "5 de 78" in salida["enter"]["paso"]


def test_en_el_borde_sigue_con_la_otra_pagina(salida):
    f = salida["facturas"]
    # Abierta desde la dirección: la barra sabe su puesto cuando llega la lista.
    assert "30 de 78" in salida["borde"]["paso"]
    p2 = salida["pagina_2"]
    assert p2["ficha"] == f["p2_0"] and "31 de 78" in p2["paso"]
    assert p2["direccion"] == {"pestana": "abiertas", "pagina": "2", "glosa": f["ids"]["p2_0"]}
    assert p2["pidio"] == ["alcance=mias&vista=abiertas&pagina=2&por_pagina=30"]
    assert p2["pagina"] == "Pág 2 de 3"
    vuelta = salida["vuelta_1"]
    assert vuelta["ficha"] == f["p1_29"] and "30 de 78" in vuelta["paso"]
    assert vuelta["pagina"] == "Pág 1 de 3"


def test_en_la_ultima_siguiente_esta_apagado_y_j_no_hace_nada(salida):
    assert "78 de 78" in salida["ultima"]["paso"]
    assert salida["ultima"]["siguiente_apagado"] is True
    assert salida["j_en_la_ultima"]["ficha"] == salida["facturas"]["p3_ultima"]


def test_un_numero_lleva_a_su_pagina(salida):
    assert salida["numero_1"]["pagina"].strip() == "Pág 1 de 3"
    assert "pagina" not in salida["numero_1"]["direccion"]
