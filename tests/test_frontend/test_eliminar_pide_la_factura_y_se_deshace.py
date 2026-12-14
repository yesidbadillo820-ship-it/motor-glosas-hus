"""«Eliminar» pide el número de la factura y se puede deshacer (T3.2, 23-11-2026).

El encargo del 23-11-2026 («encargo para Claude Code · Motor de Glosas», bloque 3,
«La ficha sin trampas»), y antes la revisión del 20-11 (F3): en la ficha de la
Bandeja, «Eliminar (a la papelera)» ya nombraba la factura, exigía el motivo y
decía que se puede restaurar 30 días. Faltaban dos cosas:
- que un clic errado no baste: hay que escribir el número de la factura (o el de
  la glosa, si no tiene factura);
- volver atrás enseguida: la ruta del borrado ya devuelve `papelera_id`, y la
  pantalla lo ignoraba. Ahora, durante 10 segundos, una barra ofrece «Deshacer»,
  que usa la restauración de la Papelera (POST /papelera/{id}/restaurar).

Lo que el encargo pide no tocar sigue igual: el motivo, los avisos de antes, los
días para restaurar y la ruta del borrado. Aquí se lee el archivo y se recorre en
el navegador, contra el motor de prueba de la bandeja (datos inventados).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _eliminar() -> str:
    ini = BANDEJA.index("  function eliminar(cont, f) {")
    return BANDEJA[ini : BANDEJA.index("\n  }\n", ini) + 5]


# ── Por el texto ────────────────────────────────────────────────────────────


def test_el_numero_se_revisa_antes_de_borrar():
    f = _eliminar()
    assert 'name="confirmar" required' in f
    revisa = f.index("if (!esElMismoNumero(form.confirmar.value, numero)) {")
    borra = f.index("{ method: 'DELETE' }")
    assert revisa < borra, "el número se revisa antes de llamar al borrado"


def test_el_numero_se_compara_sin_espacios_y_sin_mayusculas():
    """Un espacio de más, o escribirlo en minúsculas, no impide borrar."""
    assert (
        "var limpio = function (x) { return String(x || '').replace(/\\s+/g, '').toUpperCase(); };"
        in BANDEJA
    )
    assert "return limpio(escrito) === limpio(numero);" in BANDEJA


def test_deshacer_recarga_la_lista_y_vuelve_a_abrir_la_ficha():
    i = BANDEJA.index("api('/papelera/' + papeleraId + '/restaurar', { method: 'POST' })")
    tramo = BANDEJA[i : BANDEJA.index(".catch(", i)]
    for paso in (
        "elegida = r && r.nuevo_id ? String(r.nuevo_id) : null;",
        "cargarCifras(cont);",
        "cargarLista(cont);",
        "if (elegida) abrirFicha(cont, elegida);",
    ):
        assert paso in tramo, paso


def test_sin_factura_se_confirma_con_el_numero_de_la_glosa():
    """El corte del OCR deja glosas con la factura «N/A»."""
    assert "return factura && factura.toUpperCase() !== 'N/A' ? factura : '#' + f.id;" in BANDEJA


def test_deshacer_usa_la_restauracion_de_la_papelera():
    assert "var SEGUNDOS_PARA_DESHACER = 10;" in BANDEJA
    assert (
        "ofrecerDeshacer(cont, ficha.querySelector('.bj-ficha-vacia'), r && r.papelera_id, numero);"
        in _eliminar()
    )
    assert "api('/papelera/' + papeleraId + '/restaurar', { method: 'POST' })" in BANDEJA


def test_lo_que_el_encargo_pide_no_tocar_sigue_igual():
    f = _eliminar()
    assert "api('/glosas/' + f.id + '/antes-de-eliminar')" in f
    assert 'name="motivo" required minlength="' in f
    assert "Se puede restaurar durante ' + dias + ' días" in f
    assert (
        "api('/glosas/' + f.id + '?motivo=' + encodeURIComponent(motivo), { method: 'DELETE' })"
        in f
    )


# ── En el navegador, contra el motor de verdad ──────────────────────────────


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
    if (u.includes('/glosas/') || u.includes('/papelera/')) salida.pedidos.push(r.method() + ' ' + u.replace(BASE, ''));
  });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, nombre, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
    sessionStorage.removeItem('v2_entidad');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
// Abre la glosa y la ventana de «Eliminar», con el motivo escrito.
async function abrirEliminar(g, id) {
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&glosa=' + id);
  await g.waitForSelector('#bj-ficha #fx-mas-btn', { timeout: 30000 });
  await g.waitForTimeout(300);
  await g.click('#bj-ficha #fx-mas-btn');
  await g.click('#fx-menu [data-accion="eliminar"]');
  await g.waitForSelector('.v2-ventana .fx-form input[name="confirmar"]', { timeout: 10000 });
  await g.fill('.v2-ventana input[name="motivo"]', 'se cargó dos veces el mismo Excel');
}

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'coordinador@prueba.local');

  // 1. La ventana pide el número de la factura.
  await abrirEliminar(g, 45);
  salida.ventana = limpio(await g.textContent('.v2-ventana .fx-form'));

  // 2. Un número equivocado: no borra nada.
  await g.fill('.v2-ventana input[name="confirmar"]', 'HUS0000910046');
  await g.click('.v2-ventana [type="submit"]');
  await g.waitForFunction(() => {
    const e = document.querySelector('.v2-ventana .v2-error[role="alert"]');
    return e && !e.classList.contains('oculto');
  }, null, { timeout: 10000 });
  salida.error_del_numero = limpio(await g.textContent('.v2-ventana .v2-error[role="alert"]'));
  salida.borrados_tras_el_error = salida.pedidos.filter((p) => p.startsWith('DELETE')).length;

  // 3. El número bien, en minúsculas y con espacios: borra, y sale «Deshacer».
  await g.fill('.v2-ventana input[name="confirmar"]', ' hus0000910045 ');
  const borrado = g.waitForResponse((r) => r.request().method() === 'DELETE' && r.url().includes('/glosas/45'), { timeout: 30000 });
  await g.click('.v2-ventana [type="submit"]');
  salida.borrar = (await borrado).status();
  await g.waitForSelector('#bj-ficha .bj-deshacer [data-deshacer]', { timeout: 10000 });
  salida.barra = limpio(await g.textContent('#bj-ficha .bj-deshacer'));
  // La barra va debajo del aviso de «Glosa eliminada», no al lado.
  salida.la_barra_va_debajo = await g.evaluate(() => {
    const caja = document.querySelector('#bj-ficha .bj-ficha-vacia');
    const barra = caja.querySelector('.bj-deshacer');
    const aviso = Array.from(caja.children).find((x) => x !== barra);
    return caja.classList.contains('con-deshacer') && barra.getBoundingClientRect().top >= aviso.getBoundingClientRect().bottom;
  });

  // 4. «Deshacer»: la glosa vuelve, con su mismo número.
  const restaurada = g.waitForResponse((r) => r.url().includes('/papelera/') && r.url().includes('/restaurar'), { timeout: 30000 });
  await g.click('#bj-ficha .bj-deshacer [data-deshacer]');
  const rr = await restaurada;
  salida.restaurar = rr.status();
  salida.restaurada = await rr.json();
  await g.waitForFunction(() => {
    const f = document.querySelector('#bj-ficha');
    return f && f.textContent.includes('HUS0000910045') && f.querySelector('[data-accion]');
  }, null, { timeout: 30000 });
  // La lista se recarga: la fila vuelve, y es la que está abierta.
  await g.waitForSelector('#bj-lista .bj-fila[data-glosa="45"]', { timeout: 30000 });
  salida.despues_de_deshacer = {
    direccion: await g.evaluate(() => location.hash),
    barra: (await g.$('#bj-ficha .bj-deshacer')) !== null,
    fila: await g.getAttribute('#bj-lista .bj-fila[data-glosa="45"]', 'aria-selected'),
  };

  // 5. Otra glosa, con un espacio en medio del número y en minúsculas, y sin tocar
  // «Deshacer»: a los 10 segundos la barra se va.
  await abrirEliminar(g, 46);
  await g.fill('.v2-ventana input[name="confirmar"]', 'hus 0000910046');
  await g.click('.v2-ventana [type="submit"]');
  await g.waitForSelector('#bj-ficha .bj-deshacer', { timeout: 10000 });
  const desde = Date.now();
  await g.waitForSelector('#bj-ficha .bj-deshacer', { state: 'detached', timeout: 20000 });
  salida.la_barra_se_fue_en_ms = Date.now() - desde;
  salida.vacia = limpio(await g.textContent('#bj-ficha'));

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_eliminar.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_la_ventana_pide_el_numero_de_la_factura(salida):
    assert "Para confirmar, escriba el número de la factura: HUS0000910045" in salida["ventana"]
    # Lo de antes sigue: el motivo y los días para restaurar.
    assert "¿Por qué se elimina? (obligatorio)" in salida["ventana"]
    assert "Se puede restaurar durante 30 días" in salida["ventana"]


def test_con_otro_numero_no_se_borra_nada(salida):
    assert "El número no coincide" in salida["error_del_numero"]
    assert "No se borró nada." in salida["error_del_numero"]
    assert salida["borrados_tras_el_error"] == 0


def test_con_el_numero_bien_se_borra_y_se_ofrece_deshacer(salida):
    assert salida["borrar"] == 200
    assert "La glosa de la factura HUS0000910045 quedó en la papelera." in salida["barra"]
    assert "Deshacer" in salida["barra"]
    assert salida["la_barra_va_debajo"] is True


def test_deshacer_la_devuelve_con_su_mismo_numero(salida):
    assert salida["restaurar"] == 200
    assert salida["restaurada"]["nuevo_id"] == 45 and salida["restaurada"]["mismo_numero"] is True
    assert "glosa=45" in salida["despues_de_deshacer"]["direccion"]
    assert salida["despues_de_deshacer"]["barra"] is False
    # La lista se recargó y la fila de la glosa es la abierta.
    assert salida["despues_de_deshacer"]["fila"] == "true"


def test_sin_tocarla_la_barra_se_va_a_los_10_segundos(salida):
    assert 8000 <= salida["la_barra_se_fue_en_ms"] <= 11500
    assert "Glosa eliminada" in salida["vacia"]
    assert "Papelera" in salida["vacia"]
