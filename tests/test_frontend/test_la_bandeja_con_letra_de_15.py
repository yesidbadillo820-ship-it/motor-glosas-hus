"""La letra de la Bandeja pasa de 14 a 15 px (P-236, PN-71, 20-11-2026).

La revisión de experiencia del 20-11 (F-31, docs/REVISION_DE_EXPERIENCIA_20-11-2026.md)
pide la letra más grande; la parte 2 dice 15 px, en la fase F1. Yesid, el
20-11-2026, a la pregunta P-236: «Empezar por la Bandeja (Recomendado)» —pantalla
por pantalla, no toda la página de una vez— y «Dejar menú y nombres
(Recomendado)».

Cómo: en static/v2/v2.css cada tamaño de letra va multiplicado por --letra, que
vale 1 si la pantalla no dice otra cosa. La Bandeja (y sus ventanas) lo pone en
15/14. Aquí se mide la letra de verdad en el navegador, contra el motor de verdad:
la Bandeja crece, y el menú, la barra de arriba e Inicio quedan igual.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


# ── Por el texto ────────────────────────────────────────────────────────────


def test_la_bandeja_pone_la_letra_en_15():
    assert ".bj-letra { --letra: calc(15 / 14); font-size: calc(1rem * var(--letra)); }" in CSS
    assert "'<div class=\"bj-letra\">' +" in BANDEJA


def test_cada_letra_en_rem_va_por_la_escala():
    """Una letra en rem sin --letra no crecería en la Bandeja."""
    sueltas = re.findall(r"font-size:\s*[\d.]+rem", CSS)
    assert sueltas == []


def test_la_pagina_sigue_en_14():
    assert "html { font-size: 14px; }" in CSS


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
// La letra de verdad (en px) de lo que se ve.
const letras = (page) => page.evaluate(() => {
  const px = (sel) => { const x = document.querySelector(sel); return x ? parseFloat(getComputedStyle(x).fontSize) : null; };
  return {
    pagina: px('html'),
    titulo: px('#v2-pantalla .page-title'),
    subtitulo: px('#v2-pantalla .v2-sub'),
    menu: px('.sn-marca-nombre'),
    cabeza_lista: px('#bj-lista .bj-lista-cabeza'),
    pestana: px('#bj-pestanas .bj-pestana'),
    entidad_fila: px('#bj-lista .bj-fila .bj-entidad'),
    ficha: px('#bj-ficha'),
    ventana_campo: px('.v2-ventana .v2-campo'),
    ventana_boton: px('.v2-ventana [type="submit"]'),
  };
});

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'gestor@prueba.local');

  // 1. Inicio: la página como siempre.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/inicio');
  await g.waitForSelector('#v2-pantalla .page-title', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.inicio = await letras(g);

  // 2. La Bandeja, con una glosa abierta.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=abiertas&glosa=45');
  await g.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
  await g.waitForSelector('#bj-ficha [data-accion="radicada"]', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.bandeja = await letras(g);

  // 3. Una ventana de la Bandeja, con la misma letra.
  await g.click('#bj-ficha [data-accion="radicada"]');
  await g.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
  salida.ventana = await letras(g);
  await g.keyboard.press('Escape');

  // 4. Al volver a Inicio, todo queda como estaba.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/inicio');
  await g.waitForSelector('#v2-pantalla .page-title', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.inicio_otra_vez = await letras(g);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_letra.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_la_bandeja_lee_en_15(salida):
    b = salida["bandeja"]
    assert b["pagina"] == 14  # la raíz no cambia
    assert b["ficha"] == pytest.approx(15)
    assert b["cabeza_lista"] == pytest.approx(0.86 * 15, abs=0.01)
    assert b["pestana"] == pytest.approx(0.93 * 15, abs=0.01)
    assert b["entidad_fila"] == pytest.approx(0.86 * 15, abs=0.01)


def test_el_titulo_de_la_bandeja_crece_lo_mismo(salida):
    """El título usa la misma regla en Inicio y en la Bandeja: crece 15/14."""
    assert salida["bandeja"]["titulo"] == pytest.approx(
        salida["inicio"]["titulo"] * 15 / 14, abs=0.01
    )
    assert salida["bandeja"]["subtitulo"] == pytest.approx(
        salida["inicio"]["subtitulo"] * 15 / 14, abs=0.01
    )


def test_el_menu_y_el_inicio_no_cambian(salida):
    """«Dejar menú y nombres»: el menú lee igual en Inicio y en la Bandeja."""
    assert salida["inicio"]["menu"] == pytest.approx(0.9 * 14, abs=0.01)
    assert salida["bandeja"]["menu"] == salida["inicio"]["menu"]
    assert salida["inicio"]["titulo"] == pytest.approx(1.72 * 14, abs=0.01)
    assert salida["inicio_otra_vez"] == salida["inicio"]


def test_las_ventanas_de_la_bandeja_tambien(salida):
    v = salida["ventana"]
    assert v["ventana_boton"] is not None and v["ventana_campo"] is not None
    # El botón tiene la misma regla en todas partes (.btn-primary, .93rem): 13 px
    # fuera de la Bandeja; en sus ventanas, .93 × 15.
    assert v["ventana_boton"] == pytest.approx(0.93 * 15, abs=0.01)
