"""«Para aprobar» en la Bandeja, en el navegador (PN-80, paso 1 del agente, 23-11-2026).

Yesid, 23-11-2026: «la idea es convertir este motor en un agente de código y
auditoria especializado y 100% practico y funcional». Empezamos por la auditoría
de glosas: los borradores que deja el piloto automático se aprueban en la
Bandeja, en la pestaña «Para aprobar», con «Liberar» y «Devolver a revisión» en
la ficha y lo que decidió el piloto a la vista.

Aquí se recorre de verdad, contra el motor de prueba con borradores
(`navegador/motor_de_la_bandeja.py` con `BANDEJA_CON_BORRADORES=1`): la pestaña sale
a la vista con su cifra, trae solo los del gestor, la ficha ofrece «Liberar» solo
si la glosa tiene escrito (también la que detuvo el corte del OCR con el escrito
de antes), «Liberar» y «Devolver» funcionan, y sin borradores la pestaña vuelve
detrás de «Más».

Las pruebas de las rutas están en `tests/test_api/test_para_aprobar_en_la_bandeja.py`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


# ── Por el texto ────────────────────────────────────────────────────────────


def test_el_estado_es_el_del_piloto():
    """Si cambia `auto_pilot_worker.ESTADO_CUARENTENA`, la ficha no lo vería."""
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    assert f"var BORRADOR_DEL_PILOTO = '{ESTADO_CUARENTENA}';" in BANDEJA


def test_liberar_se_ofrece_con_la_regla_del_motor():
    """La ficha puede mostrar el escrito de los conceptos o de una versión guardada,
    pero se libera el de la glosa: «Liberar» sale con lo que dice el motor
    (`piloto.se_puede_liberar`), no con lo que se ve."""
    assert (
        "var liberable = editor && borrador && !!(f.piloto && f.piloto.se_puede_liberar);"
        in BANDEJA
    )


def test_la_pestana_no_quito_ninguna():
    """PN-04: no se quita nada; «Para aprobar» se suma a las que había."""
    for k in ("abiertas", "vencidas", "vencen", "listas", "nolistas", "sin", "ratificadas"):
        assert f"{{ k: '{k}'," in BANDEJA
    assert "{ k: 'aprobar', t: 'Para aprobar'," in BANDEJA


# ── En el navegador, contra el motor de verdad ──────────────────────────────


@pytest.fixture(scope="module")
def motor_con_borradores(tmp_path_factory):
    yield from arrancar_el_motor_de_la_bandeja(tmp_path_factory, BANDEJA_CON_BORRADORES="1")


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [], pedidos: [] };
const limpio = (t) => String(t || '').replace(/\s+/g, ' ').trim();
let n = 0;

async function entrar(nav, usuario) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: usuario, password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  page.on('request', (r) => {
    const u = r.url();
    if (u.includes('/bandeja-glosas?') || u.includes('/autopilot/')) salida.pedidos.push(r.method() + ' ' + u.replace(BASE, ''));
  });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, nombre, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
    sessionStorage.removeItem('v2_entidad');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
const pestana = (page) => page.evaluate(() => {
  const b = document.querySelector('#bj-pestanas [data-pestana="aprobar"]');
  if (!b) return null;
  const c = b.querySelector('.bj-cifra');
  return { visible: !b.hidden, cifra: c ? c.textContent.trim() : null, elegida: b.getAttribute('aria-selected') === 'true' };
});
const facturas = (page) => page.evaluate(() => Array.from(document.querySelectorAll('#bj-lista .bj-fila .v2-factura')).map((x) => x.textContent.trim()));
const ficha = (page) => page.evaluate(() => {
  const f = document.querySelector('#bj-ficha');
  const piloto = f.querySelector('.fx-piloto');
  const primario = f.querySelector('.btn-primary[data-accion]');
  return {
    acciones: Array.from(f.querySelectorAll('[data-accion]')).map((b) => b.getAttribute('data-accion')),
    primario: primario ? primario.getAttribute('data-accion') : null,
    piloto: piloto ? piloto.textContent.replace(/\s+/g, ' ').trim() : null,
    ocr: !!f.querySelector('.fx-piloto-ocr'),
  };
});
async function abrir(page, factura) {
  await page.click('#bj-lista .bj-fila:has-text("' + factura + '")');
  await page.waitForFunction((fa) => {
    const f = document.querySelector('#bj-ficha');
    return f && f.textContent.includes(fa) && f.querySelector('[data-accion]');
  }, factura, { timeout: 30000 });
  await page.waitForTimeout(300);
}

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');

  // 1. Con borradores, la pestaña sale a la vista, con su cifra.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=abiertas');
  await g.waitForSelector('#bj-pestanas [data-pestana="aprobar"] .bj-cifra', { timeout: 30000 });
  salida.antes = await pestana(g);

  // 2. Trae solo los del gestor.
  await g.click('#bj-pestanas [data-pestana="aprobar"]');
  await g.waitForFunction(() => {
    const fs = Array.from(document.querySelectorAll('#bj-lista .bj-fila .v2-factura')).map((x) => x.textContent);
    return fs.length && fs.every((x) => x.startsWith('HUS000094'));
  }, null, { timeout: 30000 });
  salida.lista = await facturas(g);
  salida.elegida = await pestana(g);

  // 3. La ficha de un borrador con escrito: «Liberar», y lo que decidió el piloto.
  await abrir(g, 'HUS0000940001');
  salida.con_escrito = await ficha(g);

  // 4. La que detuvo el OCR: sin «Liberar».
  await abrir(g, 'HUS0000940002');
  salida.del_ocr = await ficha(g);

  // 4b. La que detuvo el OCR al volver a analizarla: tiene el escrito de antes.
  await abrir(g, 'HUS0000940004');
  salida.del_ocr_con_escrito = await ficha(g);

  // 5. «Liberar» el que tiene escrito.
  await abrir(g, 'HUS0000940001');
  await g.click('#bj-ficha [data-accion="liberar"]');
  await g.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
  salida.ventana_liberar = limpio(await g.textContent('.v2-ventana .fx-form'));
  const liberada = g.waitForResponse((r) => r.url().includes('/autopilot/liberar/'), { timeout: 30000 });
  await g.click('.v2-ventana [type="submit"]');
  salida.liberar = (await liberada).status();
  await g.waitForFunction(() => {
    const f = document.querySelector('#bj-ficha');
    const c = document.querySelector('#bj-pestanas [data-pestana="aprobar"] .bj-cifra');
    return f && f.querySelector('[data-accion]') && !f.querySelector('[data-accion="liberar"]') && c && c.textContent.trim() === '2';
  }, null, { timeout: 30000 });
  salida.despues_de_liberar = { ficha: await ficha(g), pestana: await pestana(g) };

  // 6. «Devolver a revisión» la del OCR, con el porqué.
  await abrir(g, 'HUS0000940002');
  await g.click('#bj-ficha [data-accion="devolver"]');
  await g.waitForSelector('.v2-ventana .fx-form textarea[name="motivo"]', { timeout: 10000 });
  await g.fill('.v2-ventana .fx-form textarea[name="motivo"]', 'Se contesta a mano');
  const devuelta = g.waitForResponse((r) => r.url().includes('/autopilot/devolver/'), { timeout: 30000 });
  await g.click('.v2-ventana [type="submit"]');
  const r = await devuelta;
  salida.devolver = { estado: r.status(), url: r.url().replace(BASE, '') };

  // 6b. «Liberar» la del OCR que tiene el escrito de antes.
  await g.waitForFunction(() => {
    const c = document.querySelector('#bj-pestanas [data-pestana="aprobar"] .bj-cifra');
    return c && c.textContent.trim() === '1';
  }, null, { timeout: 30000 });
  await abrir(g, 'HUS0000940004');
  await g.click('#bj-ficha [data-accion="liberar"]');
  await g.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
  const otra = g.waitForResponse((x) => x.url().includes('/autopilot/liberar/'), { timeout: 30000 });
  await g.click('.v2-ventana [type="submit"]');
  salida.liberar_la_del_ocr = (await otra).status();

  // 7. Sin borradores, la pestaña vuelve detrás de «Más», y vacía lo dice.
  // (escondida detrás de «Más»: se espera que exista, no que se vea).
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=abiertas');
  await g.waitForSelector('#bj-pestanas [data-pestana="aprobar"] .bj-cifra', { state: 'attached', timeout: 30000 });
  salida.al_final = await pestana(g);
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=aprobar');
  await g.waitForSelector('#bj-lista [data-vacio]', { timeout: 30000 });
  salida.vacia = limpio(await g.textContent('#bj-lista [data-vacio]'));

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_con_borradores):
    datos = _guion_en_el_navegador(motor_con_borradores, _GUION, "bandeja_para_aprobar.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_con_borradores_la_pestana_sale_a_la_vista(salida):
    assert salida["antes"] == {"visible": True, "cifra": "3", "elegida": False}


def test_la_pestana_pide_los_borradores_y_trae_solo_los_del_gestor(salida):
    assert any(
        p.startswith("GET /bandeja-glosas?") and "para_aprobar=true" in p for p in salida["pedidos"]
    )
    # No la de la otra persona (HUS0000940003).
    assert sorted(salida["lista"]) == ["HUS0000940001", "HUS0000940002", "HUS0000940004"]
    assert salida["elegida"]["elegida"] is True


def test_la_ficha_con_escrito_ofrece_liberar_y_dice_lo_que_decidio_el_piloto(salida):
    f = salida["con_escrito"]
    assert "liberar" in f["acciones"] and "devolver" in f["acciones"]
    assert f["primario"] == "liberar"
    # «Marcar respondida» no pasa desde este estado: «Liberar» hace eso.
    assert "respondida" not in f["acciones"]
    assert "El piloto automático la dejó para aprobar." in f["piloto"]
    assert "confianza 93 %" in f["piloto"] and "riesgo bajo" in f["piloto"]
    assert "groq/llama-3.3-70b-versatile" in f["piloto"]
    assert f["ocr"] is False


def test_la_del_ocr_no_ofrece_liberar(salida):
    f = salida["del_ocr"]
    assert "liberar" not in f["acciones"]
    assert "devolver" in f["acciones"]
    assert f["ocr"] is True
    assert f["piloto"].startswith("La detuvo el corte del OCR:")
    assert "No tiene escrito" in f["piloto"]


def test_la_del_ocr_con_el_escrito_de_antes_si_se_libera(salida):
    f = salida["del_ocr_con_escrito"]
    assert "liberar" in f["acciones"] and "devolver" in f["acciones"]
    assert f["ocr"] is True
    assert "el que tenía de antes" in f["piloto"]
    assert salida["liberar_la_del_ocr"] == 200


def test_liberar_la_deja_respondida(salida):
    assert "HUS0000940001" in salida["ventana_liberar"]
    assert "respondida" in salida["ventana_liberar"]
    assert salida["liberar"] == 200
    d = salida["despues_de_liberar"]
    assert "liberar" not in d["ficha"]["acciones"] and d["ficha"]["piloto"] is None
    assert d["pestana"]["cifra"] == "2"


def test_devolver_lleva_el_porque(salida):
    assert salida["devolver"]["estado"] == 200
    assert "motivo=Se%20contesta%20a%20mano" in salida["devolver"]["url"]


def test_sin_borradores_la_pestana_vuelve_a_mas(salida):
    assert salida["al_final"] == {"visible": False, "cifra": "0", "elegida": False}
    assert "Nada para aprobar" in salida["vacia"]
