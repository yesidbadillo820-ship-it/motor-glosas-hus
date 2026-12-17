"""La bandeja filtra mejor: pestañas, entidad y buscador (F3, 20-11-2026).

La revisión de experiencia del 20-11-2026 (PN-67,
docs/REVISION_DE_EXPERIENCIA_20-11-2026.md, sección 3.3 de la parte 2), sobre la
lista de la Bandeja:
- «9 pestañas […] son nueve y compiten con los filtros de abajo» → «dejar 5
  visibles (Abiertas, Vencidas, Vencen pronto, Listas, Sin calificar) y las demás
  en "Más pestañas"»;
- «Entidad (texto): se escribe a mano: errores de tilde y de nombre» → «selector
  con la lista de entidades, con búsqueda»;
- «Buscar: no busca por código de glosa» → «acepta también #8814 y el NIT».

Ninguna pestaña se quitó (PN-04): las de «Más» siguen ahí, y la escogida se ve
siempre, aunque sea de esas. Desde el 23-11-2026 son diez: «Para aprobar», los
borradores del piloto automático (PN-80), va detrás de «Más» cuando no hay
ninguno y sale a la vista cuando hay (`test_para_aprobar_en_el_navegador.py`). Lo del buscador, en el motor, se prueba también en
tests/test_api/test_bandeja_de_glosas.py.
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


def _funcion(nombre: str) -> str:
    i = BANDEJA.index(f"  function {nombre}(")
    return BANDEJA[i : BANDEJA.index("\n  }\n", i)]


# ── Por el texto ────────────────────────────────────────────────────────────


def test_las_cinco_a_la_vista_son_las_de_la_revision():
    assert "var A_LA_VISTA = ['abiertas', 'vencidas', 'vencen', 'listas', 'sin'];" in BANDEJA


def test_ninguna_pestana_se_quito():
    """PN-04: las nueve siguen en PESTANAS; solo se esconden detrás de «Más».
    La décima, «Para aprobar», llegó el 23-11-2026 (PN-80)."""
    for k in (
        "abiertas",
        "vencidas",
        "vencen",
        "listas",
        "nolistas",
        "sin",
        "aprobar",
        "ratificadas",
        "cerradas",
        "todas",
    ):
        assert f"{{ k: '{k}'," in BANDEJA, k


def test_la_escogida_nunca_se_esconde():
    f = _funcion("pintarPestanas")
    assert "A_LA_VISTA.indexOf(p.k) < 0 && filtros.pestana !== p.k" in f


def test_hidden_le_gana_al_display_de_la_pestana():
    """Sin esto, `.bj-pestana { display: inline-flex }` deja ver las escondidas."""
    assert ".bj-pestana[hidden] { display: none; }" in CSS


def test_la_entidad_trae_su_lista():
    assert 'list="bj-entidades"' in BANDEJA and '<datalist id="bj-entidades"></datalist>' in BANDEJA
    assert "api('/agenda-conciliaciones/entidades')" in _funcion("llenarEntidades")


def test_el_buscador_dice_lo_que_acepta():
    assert 'placeholder="Factura, radicado, paciente, NIT o #glosa"' in BANDEJA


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
async function ir(page, hash) {
  await page.goto(BASE + '/?festivo=off&p=' + ++n + hash);
  await page.waitForSelector('#bj-lista .bj-fila, #bj-lista [data-vacio]', { timeout: 30000 });
  await page.waitForTimeout(500);
}
// Las pestañas que se ven, la escogida y el botón «Más».
async function pestanas(page) {
  return page.evaluate(() => {
    const todas = [...document.querySelectorAll('#bj-pestanas [data-pestana]')];
    const mas = document.querySelector('#bj-mas');
    return {
      a_la_vista: todas.filter((b) => !b.hidden && b.offsetParent !== null).map((b) => b.getAttribute('data-pestana')),
      escondidas: todas.filter((b) => b.hidden).map((b) => b.getAttribute('data-pestana')),
      escogida: (todas.find((b) => b.getAttribute('aria-selected') === 'true') || {}).dataset?.pestana || null,
      mas: mas ? mas.textContent.trim() : null,
      mas_abierto: mas ? mas.getAttribute('aria-expanded') : null,
    };
  });
}
// Lo que trae la lista después de escribir en el buscador.
async function buscar(page, texto) {
  await page.fill('#bj-q', texto);
  await page.waitForFunction((t) => new URLSearchParams(location.hash.split('?')[1] || '').get('q') === t, texto, { timeout: 15000 });
  await page.waitForSelector('#bj-lista .bj-lista-cabeza, #bj-lista [data-vacio]', { timeout: 30000 });
  await page.waitForTimeout(800);
  return page.evaluate(() => ({
    cuenta: ((document.querySelector('#bj-lista .bj-lista-cabeza span') || {}).textContent || '').trim(),
    facturas: [...document.querySelectorAll('#bj-lista .bj-fila .v2-factura')].map((x) => x.textContent.trim()),
    ficha: ((document.querySelector('#bj-ficha .fx-factura') || {}).textContent || '').trim(),
  }));
}

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');

  // 1. Cinco pestañas a la vista y «Más» con las otras cuatro.
  await ir(g, '#/bandeja?pestana=abiertas');
  salida.al_entrar = await pestanas(g);
  // 2. «Más» las muestra todas, y «Menos» las vuelve a esconder.
  await g.click('#bj-mas');
  salida.con_mas = await pestanas(g);
  salida.foco_en_mas = await g.evaluate(() => document.activeElement && document.activeElement.id);
  // 3. Una de las de «Más» escogida se queda a la vista aunque se cierre «Más».
  await g.click('#bj-pestanas [data-pestana="nolistas"]');
  await g.waitForFunction(() => /pestana=nolistas/.test(location.hash), null, { timeout: 15000 });
  await g.click('#bj-mas');
  salida.nolistas_con_menos = await pestanas(g);
  // 4. Un enlace a una de las de «Más» (Inicio manda a «Ratificadas»).
  await ir(g, '#/bandeja?pestana=ratificadas');
  salida.enlace_ratificadas = await pestanas(g);

  // 5. La entidad trae la lista de las que el motor conoce.
  await ir(g, '#/bandeja?pestana=abiertas');
  await g.waitForFunction(() => document.querySelectorAll('#bj-entidades option').length > 0, null, { timeout: 15000 });
  salida.entidades = await g.$$eval('#bj-entidades option', (xs) => xs.map((x) => x.value));
  salida.entidad_lista = await g.$eval('#bj-entidad', (x) => x.getAttribute('list'));

  // 6. El buscador: el número de la glosa con numeral, y el NIT.
  const ficha45 = await (async () => {
    await ir(g, '#/bandeja?pestana=abiertas');
    return buscar(g, '#45');
  })();
  salida.numeral = ficha45;
  await ir(g, '#/bandeja?pestana=abiertas');
  salida.nit = await buscar(g, '900000002');
  salida.placeholder = await g.$eval('#bj-q', (x) => x.placeholder);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_filtros.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_al_entrar_se_ven_cinco_y_mas(salida):
    s = salida["al_entrar"]
    assert s["a_la_vista"] == ["abiertas", "vencidas", "vencen", "listas", "sin"]
    # Sin borradores, «Para aprobar» también va detrás (PN-80).
    assert s["escondidas"] == ["nolistas", "aprobar", "ratificadas", "cerradas", "todas"]
    assert s["mas"] == "Más (5) ▾" and s["mas_abierto"] == "false"


def test_mas_las_muestra_todas_y_deja_el_foco(salida):
    s = salida["con_mas"]
    assert len(s["a_la_vista"]) == 10 and s["escondidas"] == []
    assert s["mas"] == "Menos ▴" and s["mas_abierto"] == "true"
    assert salida["foco_en_mas"] == "bj-mas"


def test_una_de_mas_escogida_se_queda_a_la_vista(salida):
    s = salida["nolistas_con_menos"]
    assert s["escogida"] == "nolistas" and "nolistas" in s["a_la_vista"]
    assert s["mas"] == "Más (4) ▾"


def test_el_enlace_a_ratificadas_la_muestra(salida):
    """Inicio manda a #/bandeja?pestana=ratificadas («Lo primero de hoy»)."""
    s = salida["enlace_ratificadas"]
    assert s["escogida"] == "ratificadas" and "ratificadas" in s["a_la_vista"]


def test_la_entidad_trae_las_que_conoce_el_motor(salida):
    assert salida["entidad_lista"] == "bj-entidades"
    assert {"COOSALUD", "SANITAS", "NUEVA EPS"} <= set(salida["entidades"])


def test_el_buscador_con_numeral_encuentra_la_glosa(salida):
    s = salida["numeral"]
    assert s["cuenta"] == "1 glosa" and s["facturas"] == ["HUS0000910045"]
    assert s["ficha"] == "HUS0000910045"


def test_el_buscador_encuentra_por_nit(salida):
    """El NIT es inventado (tests/test_frontend/navegador/motor_de_la_bandeja.py)."""
    s = salida["nit"]
    assert s["cuenta"] == "8 glosas"
    assert all(f.startswith("HUS0000920") for f in s["facturas"]) and len(s["facturas"]) == 8
