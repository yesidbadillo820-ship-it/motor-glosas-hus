"""«Marcar radicada» sin respuesta pide el motivo (PN-69, 20-11-2026).

Yesid, 20-11-2026, a la pregunta P-238: «Pedir el motivo (Recomendado)».

La revisión de experiencia del 20-11 (F-10, docs/REVISION_DE_EXPERIENCIA_20-11-2026.md):
«"Marcar radicada" aparece siempre que el usuario puede editar, aunque no haya
escrito ni se haya marcado respondida. Permite registrar una radicación sin
respuesta y deja el dato sucio». El botón no se esconde (PN-04; P-192: lo
radicado a mano con una respuesta escrita por fuera del motor solo entra por
ahí): sin respuesta en el motor, pide el porqué y lo deja en la auditoría.

La regla del motor se prueba en tests/test_api/test_marcar_radicada.py. Aquí van
las dos páginas en el navegador, contra el motor de verdad: la Bandeja y la
página de siempre («Mis glosas»).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
MOTIVO = "Se respondió por fuera del motor, en el portal de la entidad."
AVISO_DEL_MOTOR = "no tiene respuesta en el motor"


# ── Por el texto ────────────────────────────────────────────────────────────


def test_el_boton_no_se_esconde():
    """PN-04: «Marcar radicada» sigue para todo el que puede editar."""
    assert "if (editor) principales.push({ k: 'radicada', t: 'Marcar radicada'" in BANDEJA


def test_la_pagina_de_siempre_manda_el_motivo_al_motor():
    i = CLASICA.index("async function marcarRadicadaUI(id){")
    f = CLASICA[i : CLASICA.index("\n}\n", i)]
    assert "if(r.status === 409){" in f and "cuerpo.motivo_sin_respuesta = motivo;" in f


# ── En el navegador, contra el motor de verdad ──────────────────────────────


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const MOTIVO = 'Se respondió por fuera del motor, en el portal de la entidad.';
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
}
// La página de siempre, en su marco (la de «Analizar»).
async function marco(page, selector) {
  const limite = Date.now() + 60000;
  while (Date.now() < limite) {
    for (const f of page.frames()) {
      if ((f.url() || '').includes('clasica')) {
        try { if (await f.$(selector)) return f; } catch (e) {}
      }
    }
    await page.waitForTimeout(250);
  }
  throw new Error('no apareció ' + selector + ' en la página de siempre');
}
// Lo que el navegador mandó a «marcar-radicada» y lo que el motor contestó.
const enviados = [];
function escuchar(page) {
  page.on('response', async (r) => {
    if (!r.url().includes('/marcar-radicada')) return;
    let cuerpo = null;
    try { cuerpo = await r.json(); } catch (e) {}
    enviados.push({ estado: r.status(), pedido: JSON.parse(r.request().postData() || '{}'), respuesta: cuerpo });
  });
}
// La ventana de «Marcar radicada», como la ve la persona.
const ventana = (page) => page.evaluate(() => {
  const f = document.querySelector('.v2-ventana .fx-form');
  if (!f) return null;
  const visible = (x) => !!x && x.offsetParent !== null;
  const aviso = f.querySelector('.fx-aviso-motivo');
  const err = f.querySelector('.v2-error[role="alert"]');
  return {
    aviso: visible(aviso) ? aviso.textContent.trim() : null,
    motivo: visible(f.querySelector('textarea[name="motivo"]')),
    error: err && !err.classList.contains('oculto') ? err.textContent.trim() : null,
    foco: (document.activeElement && document.activeElement.name) || null,
  };
});
async function abrirRadicada(page, id) {
  await ir(page, '#/bandeja?pestana=abiertas&glosa=' + id);
  await page.waitForSelector('#bj-ficha [data-accion="radicada"]', { timeout: 30000 });
  await page.click('#bj-ficha [data-accion="radicada"]');
  await page.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
}
// Enviar y esperar a que se cierre la ventana o salga el error.
async function enviar(page) {
  await page.click('.v2-ventana .fx-form [type="submit"]');
  await page.waitForFunction(() => {
    const f = document.querySelector('.v2-ventana .fx-form');
    return !f || !f.querySelector('.v2-error[role="alert"]').classList.contains('oculto');
  }, null, { timeout: 15000 });
  await page.waitForTimeout(300);
}

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');
  escuchar(g);

  // 1. La Bandeja, una glosa sin respuesta: el aviso y el motivo a la vista.
  await abrirRadicada(g, 45);
  salida.al_abrir = await ventana(g);
  // 2. Sin el motivo no se manda nada.
  await g.fill('.v2-ventana input[name="numero"]', 'RAD-PRUEBA-45');
  await enviar(g);
  salida.sin_motivo = await ventana(g);
  salida.enviados_sin_motivo = enviados.length;
  // 3. Con el motivo queda radicada, y el motivo queda en el motor.
  await g.fill('.v2-ventana textarea[name="motivo"]', MOTIVO);
  await enviar(g);
  salida.con_motivo = { ventana: await ventana(g), enviados: enviados.slice() };

  // 4. La ficha dice que tiene respuesta y el motor sabe que no (alguien borró
  //    el escrito): el motor contesta 409 y el motivo sale ahí mismo.
  const ficha46 = /\/bandeja-glosas\/46(\?|$)/;
  await g.route(ficha46, async (route) => {
    const r = await route.fetch();
    const j = await r.json();
    j.caso.con_respuesta = true;
    await route.fulfill({ response: r, json: j });
  });
  await abrirRadicada(g, 46);
  salida.la_ficha_dice_que_si = await ventana(g);
  await g.fill('.v2-ventana input[name="numero"]', 'RAD-PRUEBA-46');
  const antes = enviados.length;
  await enviar(g);
  salida.el_motor_dice_que_no = await ventana(g);
  await g.fill('.v2-ventana textarea[name="motivo"]', MOTIVO);
  await enviar(g);
  salida.el_motor_dice_que_no_con_motivo = { ventana: await ventana(g), enviados: enviados.slice(antes) };
  await g.unroute(ficha46);

  // 5. La página de siempre: el motor pide el motivo y ella lo pregunta.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/analizar');
  const vieja = await marco(g, '#pa-caja');
  const preguntas = [];
  const respuestas = ['RAD-PRUEBA-47', '', MOTIVO];
  g.on('dialog', async (d) => {
    preguntas.push(d.message());
    await d.accept(respuestas[preguntas.length - 1] || '');
  });
  const antesVieja = enviados.length;
  await vieja.evaluate((id) => marcarRadicadaUI(id), 47);
  await g.waitForTimeout(800);
  salida.vieja = { preguntas, enviados: enviados.slice(antesVieja) };

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "radicada_motivo.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_sin_respuesta_el_aviso_y_el_motivo_salen_al_abrir(salida):
    v = salida["al_abrir"]
    assert v["aviso"].startswith("Esta glosa no tiene respuesta en el motor:")
    assert v["motivo"] is True and v["error"] is None


def test_sin_el_motivo_no_se_manda_nada(salida):
    v = salida["sin_motivo"]
    assert v["error"] == "Escriba el motivo: la glosa no tiene respuesta en el motor."
    assert v["foco"] == "motivo"
    # El aviso de arriba sigue: el error va en su caja, no encima del aviso.
    assert v["aviso"] and v["aviso"].startswith("Esta glosa no tiene respuesta en el motor:")
    assert salida["enviados_sin_motivo"] == 0


def test_con_el_motivo_queda_radicada_y_el_motivo_en_el_motor(salida):
    s = salida["con_motivo"]
    assert s["ventana"] is None
    (e,) = s["enviados"]
    assert e["estado"] == 200 and e["pedido"]["motivo_sin_respuesta"] == MOTIVO
    assert e["respuesta"]["workflow_state"] == "RADICADA_EN_EPS"
    assert e["respuesta"]["observacion"] == f"Sin respuesta en el motor. Motivo: {MOTIVO}"


def test_con_respuesta_no_pide_el_motivo(salida):
    v = salida["la_ficha_dice_que_si"]
    assert v["aviso"] is None and v["motivo"] is False


def test_si_el_motor_dice_que_no_el_motivo_sale_ahi_mismo(salida):
    v = salida["el_motor_dice_que_no"]
    assert AVISO_DEL_MOTOR in v["error"]
    assert v["motivo"] is True and v["foco"] == "motivo"
    s = salida["el_motor_dice_que_no_con_motivo"]
    assert s["ventana"] is None
    primero, segundo = s["enviados"]
    assert primero["estado"] == 409 and "motivo_sin_respuesta" not in primero["pedido"]
    assert segundo["estado"] == 200 and segundo["pedido"]["motivo_sin_respuesta"] == MOTIVO


def test_la_pagina_de_siempre_pregunta_el_motivo_y_lo_manda(salida):
    s = salida["vieja"]
    assert len(s["preguntas"]) == 3
    assert AVISO_DEL_MOTOR in s["preguntas"][2] and s["preguntas"][2].endswith(
        "Motivo (obligatorio):"
    )
    primero, segundo = s["enviados"]
    assert primero["estado"] == 409 and "motivo_sin_respuesta" not in primero["pedido"]
    assert segundo["estado"] == 200 and segundo["pedido"]["motivo_sin_respuesta"] == MOTIVO
    assert segundo["respuesta"]["numero_radicado"] == "RAD-PRUEBA-47"
