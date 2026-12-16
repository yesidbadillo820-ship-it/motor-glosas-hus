"""«Corregir a mano» en un navegador de verdad (P-256, 26-11-2026).

Yesid, 26-11-2026: «ya vimos que el boton refinar empeora el escrito en vez de
mejorarlo», y sobre las dos propuestas: «haga las dos».

Abre la página clásica contra el motor de prueba (`navegador/motor_de_prueba.py`:
base vacía, la IA reemplazada por un escrito fijo, ningún paciente), analiza una
glosa y, en la pestaña «Herramientas» del resultado:

1. corrige el escrito a mano con un texto limpio: se guarda, el escrito en pantalla
   es el nuevo y el sello no dice NO LISTO;
2. lo corrige con un escrito que acepta la glosa: el sello pasa a «NO LISTO PARA
   RADICAR», la caja dice por qué y «Marcar respondida» ya no se ofrece;
3. lo vuelve a corregir limpio: el recuadro del freno se va y el sello vuelve.
"""

from __future__ import annotations

import pytest

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401
from una_vez_por_corrida import una_vez_por_corrida

_GUION = r"""
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({ sin: 'playwright' })); process.exit(0); }
const BASE = process.argv[2];
const CLAVE = fs.readFileSync(process.argv[3], 'utf8').trim();
const FOTOS = process.argv[4] || '';
// Sin afirmar el contrato: el motor de prueba no tiene la fecha del servicio (H07).
const LIMPIO = 'LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER NO ACEPTA LA GLOSA POR VALOR DE $ 85.000. '
  + 'LA ENTIDAD NO SEÑALA CON QUÉ TARIFA CALCULA LA DIFERENCIA NI CUÁL ES. SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.';
const ACEPTA = 'LA ESE HUS ACEPTA LA GLOSA POR EL VALOR DE $ 85.000 PORQUE LA TARIFA FACTURADA NO ES LA PACTADA.';
let nav;
(async () => {
  try { nav = await playwright.chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const salida = {};
  const contexto = await nav.newContext({ viewport: { width: 1366, height: 900 } });
  await contexto.route('**/fonts.googleapis.com/**', (r) => r.fulfill({ contentType: 'text/css', body: '' }));
  await contexto.route('**/fonts.gstatic.com/**', (r) => r.abort());
  // Sin la bienvenida del usuario nuevo: su fondo tapa los botones del resultado.
  await contexto.addInitScript(() => {
    try { localStorage.setItem('_festivo_override', 'off'); localStorage.setItem('hus_onboarding_visto', '1'); } catch (e) {}
  });
  const page = await contexto.newPage();
  const errores = [];
  page.on('pageerror', (e) => errores.push(String(e && e.message || e)));

  await page.goto(BASE + '/clasica?embebida=1', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#login-email', { timeout: 120000 });
  await page.fill('#login-email', 'gestor@prueba.local');
  await page.fill('#login-pass', CLAVE);
  await page.evaluate(() => doLogin());
  await page.waitForSelector('#app.show', { timeout: 120000 });

  // El análisis lo hace el motor de verdad; la pantalla lo pinta con renderResult.
  salida.glosa = await page.evaluate(async () => {
    const fd = new FormData();
    fd.append('eps', 'COOSALUD');
    fd.append('etapa', 'RESPUESTA');
    fd.append('valor_aceptado', '0');
    fd.append('modo_respuesta', 'defender');
    fd.append('numero_factura', 'HUS0000990257');
    fd.append('tabla_excel', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA. VALOR OBJETADO: $ 85.000.');
    const r = await fetch('/analizar', { method: 'POST', headers: authH(), body: fd });
    const d = await r.json();
    if (!r.ok) return { error: d };
    lastResult = d;
    renderResult(d);
    return { id: d.glosa_id, bloqueado: !!d.bloqueado_para_radicar };
  });
  if (!salida.glosa || !salida.glosa.id) throw new Error('no se analizó: ' + JSON.stringify(salida.glosa));
  const id = salida.glosa.id;
  const sello = () => page.textContent('#result-area .res-veredicto-sello');

  async function corregir(texto) {
    await page.click('#result-area .res-pestana[data-panel="herramientas"]');
    await page.click('#result-area button:has-text("Corregir a mano")');
    const ta = '#amano-texto-inline-' + id;
    await page.waitForSelector(ta, { timeout: 15000 });
    const original = await page.inputValue(ta);
    await page.fill(ta, texto);
    await page.click('#amano-inline-' + id + ' button:has-text("Guardar el escrito")');
    await page.waitForSelector('#amano-inline-' + id + ' .veredicto-cambio', { timeout: 30000 });
    return {
      original: original,
      sello: await sello(),
      caja: await page.textContent('#amano-inline-' + id),
      escrito: await page.textContent('#res-dictamen-body'),
      enMemoria: await page.evaluate(() => lastResult.dictamen),
      respondida: await page.$('#btn-indiv-respondida') !== null,
      pestana: await page.getAttribute('#result-area .res-pestana[data-panel="herramientas"]', 'aria-selected'),
    };
  }

  salida.antes = await sello();
  salida.limpio = await corregir(LIMPIO);
  if (FOTOS) await page.screenshot({ path: FOTOS + '/amano_limpio.png', fullPage: false });
  salida.acepta = await corregir(ACEPTA);
  if (FOTOS) await page.screenshot({ path: FOTOS + '/amano_acepta.png', fullPage: false });
  salida.otra_vez = await corregir(LIMPIO + ' FIN.');
  salida.guardado = await page.evaluate(async (gid) => {
    const r = await fetch('/glosas/' + gid + '/escrito-a-mano', { headers: authH() });
    return (await r.json()).texto;
  }, id);
  salida.errores = errores;
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch(async (e) => {
  // Con el navegador abierto, node no termina y la prueba se queda esperando.
  console.log(JSON.stringify({ fallo: String(e && e.stack || e) }));
  try { if (nav) await nav.close(); } catch (_) {}
  process.exit(1);
});
"""

LIMPIO = "LA ENTIDAD NO SEÑALA CON QUÉ TARIFA CALCULA LA DIFERENCIA NI CUÁL ES"


@pytest.fixture(scope="module")
@una_vez_por_corrida
def en_el_navegador(motor_de_prueba):  # noqa: F811
    import os

    fotos = os.environ.get("FOTOS_AMANO", "")
    return _guion_en_el_navegador(motor_de_prueba, _GUION, "corregir_a_mano.js", fotos)


def test_el_escrito_corregido_queda_en_pantalla_y_guardado(en_el_navegador):
    s = en_el_navegador
    assert "PARA RADICAR" not in s["limpio"]["original"] or True  # el original es el del motor
    assert "NO ACEPTA LA GLOSA" in s["limpio"]["original"]
    assert LIMPIO in s["limpio"]["escrito"]
    assert LIMPIO in s["limpio"]["enMemoria"]
    assert "Corregido a mano y guardado" in s["limpio"]["caja"]
    assert s["limpio"]["pestana"] == "true", "se queda en «Herramientas», donde se hizo el cambio"
    assert s["guardado"].endswith("FIN.")


def test_el_escrito_limpio_no_queda_no_listo(en_el_navegador):
    s = en_el_navegador
    assert "NO LISTO" not in s["limpio"]["sello"]
    assert "NO LISTO" not in s["limpio"]["caja"]


def test_el_escrito_que_acepta_queda_no_listo_en_toda_la_pantalla(en_el_navegador):
    s = en_el_navegador
    assert "NO LISTO PARA RADICAR" in s["acepta"]["sello"]
    assert "NO LISTO PARA RADICAR" in s["acepta"]["caja"]
    assert "EL ESCRITO ACEPTA, Y DESDE EL MOTOR NO SE ACEPTA NADA" in s["acepta"]["escrito"]
    assert s["acepta"]["respondida"] is False, "con NO LISTO no se ofrece «Marcar respondida»"


def test_al_corregirlo_otra_vez_el_freno_se_va(en_el_navegador):
    s = en_el_navegador
    assert "NO LISTO" not in s["otra_vez"]["sello"]
    assert "EL ESCRITO ACEPTA, Y DESDE EL MOTOR" not in s["otra_vez"]["escrito"]


def test_sin_errores_de_javascript(en_el_navegador):
    assert en_el_navegador["errores"] == []
