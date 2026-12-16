"""La ficha sin trampas (bloque 3 del encargo del 23-11-2026).

El «Encargo para Claude Code · Motor de Glosas · 23-11-2026», bloque 3, pide que la
ficha no deje constancia de algo que no existe ni borre una glosa por un clic errado.
Cómo quedó cada tarea:
- **T3.1** («Marcar radicada» apagado sin escrito) no se hizo: choca con PN-69. Yesid
  escogió el 20-11 «Pedir el motivo»: el botón sigue y, sin respuesta en el motor,
  pide el motivo. El motor también lo exige.
- **T3.2** («Eliminar» con el número de la factura y «Deshacer») va en su propio PR.
- **T3.3:** el menú «Más acciones» deja un solo oyente de «clic afuera» en el
  documento. Antes cada ficha dejaba el suyo: al recorrer 40 glosas con J y K quedaban
  40 vivos hasta el siguiente clic.
- **T3.4:** «Reasignar» y «Eliminar» van debajo de un rótulo, «Zona delicada». No
  cambian de sitio ni de comportamiento.
- **T3.5** (los duplicados de «PDF radicable» y «Copiar el escrito») espera la
  decisión de Yesid. No se tocó.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


# ── Por el texto ────────────────────────────────────────────────────────────


def test_t3_1_marcar_radicada_sigue_como_lo_decidio_yesid():
    """PN-69: el botón sigue para todo el que edita; sin respuesta, pide el motivo."""
    assert (
        "if (editor) principales.push({ k: 'radicada', t: 'Marcar radicada', ico: 'enviar' });"
        in BANDEJA
    )


def test_t3_3_un_solo_oyente_de_clic_afuera():
    assert "var cerrarFuera = null;" in BANDEJA
    i = BANDEJA.index("if (cerrarFuera) document.removeEventListener('click', cerrarFuera);")
    assert i < BANDEJA.index("document.addEventListener('click', cerrarFuera);"), (
        "el de la ficha anterior se quita antes de poner el nuevo"
    )


def test_t3_4_lo_delicado_va_marcado_y_en_el_mismo_orden():
    assert (
        "mas.push({ k: 'reasignar', t: 'Reasignar', ico: 'usuario', delicada: true });" in BANDEJA
    )
    assert (
        "mas.push({ k: 'eliminar', t: 'Eliminar (a la papelera)', ico: 'papelera', peligro: true, delicada: true });"
        in BANDEJA
    )
    assert (
        '<div class="fx-menu-zona" role="separator" aria-label="Zona delicada">Zona delicada</div>'
        in BANDEJA
    )


def test_t3_5_los_duplicados_no_se_tocaron():
    """Esperan la decisión de Yesid (PN-04: no se quita nada sin su visto bueno)."""
    assert (
        "if (tieneEscrito) principales.push({ k: 'pdf', t: 'PDF radicable', ico: 'pdf' });"
        in BANDEJA
    )
    assert (
        "if (tieneEscrito) mas.push({ k: 'copiar', t: 'Copiar el escrito', ico: 'copiar' });"
        in BANDEJA
    )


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
const menu = (page) => page.evaluate(() => Array.from(document.querySelectorAll('#fx-menu > *')).map((x) =>
  x.classList.contains('fx-menu-zona') ? 'ZONA:' + x.textContent.trim() : x.getAttribute('data-accion')));

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }

  // T3.4: coordinación ve el rótulo antes de «Reasignar» y «Eliminar».
  const g = await entrar(nav, 'coordinador@prueba.local');
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&glosa=45');
  await g.waitForSelector('#bj-ficha #fx-mas-btn', { timeout: 30000 });
  await g.waitForTimeout(300);
  await g.click('#bj-ficha #fx-mas-btn');
  salida.menu_coord = await menu(g);
  await g.keyboard.press('Escape');

  // T3.3: recorrer 10 fichas con J no deja oyentes de más en el documento.
  const cdp = await g.context().newCDPSession(g);
  const oyentes = async () => {
    const { result } = await cdp.send('Runtime.evaluate', { expression: 'document' });
    const { listeners } = await cdp.send('DOMDebugger.getEventListeners', { objectId: result.objectId });
    return listeners.filter((l) => l.type === 'click').length;
  };
  await g.click('#bj-lista .bj-fila >> nth=0');
  await g.waitForTimeout(800);
  salida.oyentes_antes = await oyentes();
  for (let i = 0; i < 10; i++) {
    const antes = await g.textContent('#bj-ficha .fx-factura');
    await g.keyboard.press('j');
    await g.waitForFunction((a) => {
      const f = document.querySelector('#bj-ficha .fx-factura');
      return f && f.textContent !== a && document.querySelector('#bj-ficha #fx-mas-btn');
    }, antes, { timeout: 30000 });
  }
  await g.waitForTimeout(500);
  salida.oyentes_despues = await oyentes();
  // El menú sigue cerrándose con un clic afuera.
  await g.click('#bj-ficha #fx-mas-btn');
  salida.abierto = await g.evaluate(() => !document.querySelector('#fx-menu').classList.contains('oculto'));
  await g.click('#bj-ficha .fx-factura');
  salida.cerrado_al_clic_afuera = await g.evaluate(() => document.querySelector('#fx-menu').classList.contains('oculto'));

  // El gestor no tiene acciones delicadas: no ve el rótulo.
  const y = await entrar(nav, 'gestor@prueba.local');
  await y.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&glosa=45');
  await y.waitForSelector('#bj-ficha #fx-mas-btn', { timeout: 30000 });
  await y.waitForTimeout(300);
  await y.click('#bj-ficha #fx-mas-btn');
  salida.menu_gestor = await menu(y);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "ficha_sin_trampas.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_t3_4_coordinacion_ve_el_rotulo_antes_de_lo_delicado(salida):
    m = salida["menu_coord"]
    assert m[-3:] == ["ZONA:Zona delicada", "reasignar", "eliminar"], m
    assert m.count("ZONA:Zona delicada") == 1


def test_t3_4_el_gestor_no_ve_el_rotulo(salida):
    m = salida["menu_gestor"]
    assert m and not any(x.startswith("ZONA:") for x in m), m
    assert "reasignar" not in m and "eliminar" not in m


def test_t3_3_recorrer_diez_fichas_no_deja_oyentes_de_mas(salida):
    assert salida["oyentes_despues"] == salida["oyentes_antes"], (
        f"antes {salida['oyentes_antes']}, después de 10 fichas {salida['oyentes_despues']}"
    )


def test_t3_3_el_menu_sigue_cerrandose_con_un_clic_afuera(salida):
    assert salida["abierto"] is True and salida["cerrado_al_clic_afuera"] is True
