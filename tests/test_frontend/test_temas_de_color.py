"""Los temas de color: 15 o más, que se lean, que no cambien lo que avisa, y que se escojan.

POR QUÉ EXISTE (28-11-2026, PN-88). Yesid: «Seguimos con dan noche azul hojos ámbar,
implement al menos 15 temas aparte de los de festividades».

- `tools/temas_de_color.py` arma `static/temas-color.css` y `static/temas-color.js`: 17
  temas (16 de color y uno de alto contraste), aparte de los de festividades.
- Cada color sale de una cuenta, y aquí se vuelve a medir: la letra se lee sobre su fondo
  (4,5 a 1 o más; 7 a 1 la de siempre y los títulos), en claro y en oscuro.
- Los colores que avisan (verde listo, ámbar vence, rojo vencido) no cambian con el tema.
- Se escoge en «Mi cuenta» y queda en el navegador: la página nueva, la de siempre y la
  Pre-auditoría lo ponen. Las festividades se ponen encima, como siempre (MP-12).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import temas_de_color as tc  # noqa: E402

CSS = (RAIZ / "static" / "temas-color.css").read_text(encoding="utf-8")
JS = (RAIZ / "static" / "temas-color.js").read_text(encoding="utf-8")
INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
TEMAS = tc.todos()
POR_ID = {t["id"]: t for t in TEMAS}

#: Los colores que dicen algo: no los toca ningún tema.
DE_ESTADO = ("--st-verde", "--st-ambar", "--st-rojo", "--st-gris", "--c-red", "--c-amber",
             "--c-verde", "--sinac-green")  # fmt: skip


def test_son_quince_o_mas_aparte_de_los_de_festividades():
    assert len(TEMAS) >= 15
    ids = [t["id"] for t in TEMAS]
    assert len(set(ids)) == len(ids), "sin repetidos"
    festivos = (RAIZ / "static" / "temas-festivos.js").read_text(encoding="utf-8")
    for fiesta in ("navidad", "halloween", "madre", "padre", "valentin"):
        assert fiesta not in ids and fiesta in festivos
    # Cada uno se ve distinto: su botón no es el de otro.
    botones = [t["claro"]["--st-azul-boton"] for t in TEMAS]
    assert len(set(botones)) == len(botones)


@pytest.mark.parametrize("tema", TEMAS, ids=lambda t: t["id"])
def test_la_letra_se_lee_en_cada_tema(tema):
    c, r, o = tema["claro"], tema["rampa"], tema["oscuro"]
    k = tc.contraste
    assert k(c["--st-tinta"], c["--st-fondo"]) >= 7
    assert k(c["--st-tinta"], c["--st-papel-max"]) >= 7
    assert k(c["--st-tinta-2"], c["--st-papel-max"]) >= 4.5
    assert k(c["--st-azul"], c["--st-papel-bajo"]) >= 7, "títulos y enlaces"
    assert k("#ffffff", c["--st-azul-boton"]) >= 5, "la letra blanca del botón"
    assert k(c["--st-azul-vivo"], c["--st-fondo"]) >= 4.5, "lo escogido y el foco"
    assert k("#ffffff", r["900"]) >= 9 and k("#ffffff", r["700"]) >= 5, "la página de siempre"
    assert k("#ffffff", c["--cabecera"]) >= 9, "la barra de arriba"
    # En oscuro.
    assert k(o["--st-azul"], tc.TARJETA_OSCURA) >= 7
    assert k("#ffffff", o["--st-azul-boton"]) >= 4.5
    assert k(o["--st-azul-vivo"], tc.FONDO_OSCURO) >= 4.5


def test_lo_que_avisa_no_cambia_con_el_tema():
    for nombre in DE_ESTADO:
        assert nombre not in CSS, f"{nombre}: los colores que avisan no son del tema"


def test_los_archivos_estan_al_dia_con_el_programa():
    """Nadie los edita a mano: si se cambia un tema, se corre tools/temas_de_color.py."""
    assert tc.armar_css(TEMAS) == CSS
    assert tc.armar_js(TEMAS) == JS


def test_cada_tema_tiene_su_claro_y_su_oscuro():
    for t in TEMAS:
        assert f'html[data-tema="{t["id"]}"] {{' in CSS
        assert f'html[data-tema="{t["id"]}"] body.dark {{' in CSS
        assert f'"id": "{t["id"]}"' in JS


def test_el_javascript_compila():
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    r = subprocess.run([node, "--check", str(RAIZ / "static" / "temas-color.js")],
                       capture_output=True, text=True, timeout=60)  # fmt: skip
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize(
    "pagina", ["static/v2.html", "static/index.html", "static/preauditoria.html"]
)
def test_cada_pagina_carga_los_temas_antes_que_las_festividades(pagina):
    html = (RAIZ / pagina).read_text(encoding="utf-8")
    hoja = html.index("/static/temas-color.css")
    assert hoja < html.index("/static/tema-navidad.css"), "las festividades van encima (MP-12)"
    assert "/static/temas-color.js" in html.split("</head>")[0], "en la cabecera: sin parpadeo"


def test_mi_cuenta_trae_el_selector():
    assert 'id="selector-tema-color"' in INDEX
    assert "function pintarTemasColor()" in INDEX and "function elegirTemaColor(id)" in INDEX
    assert re.search(r"if\(id==='mi-cuenta'\)\{[^}]*pintarTemasColor\(\);", INDEX)


# ── En el navegador, contra el motor de prueba ──────────────────────────────


@pytest.fixture(scope="module")
def motor(tmp_path_factory):
    yield from arrancar_el_motor_de_la_bandeja(tmp_path_factory)


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
(async () => {
  let nav;
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
    const s = await r.json();
    const ctx = await nav.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1'); localStorage.setItem('hus_tema_color', 'oceano');
    }, [s.access_token, s.nombre, s.rol]);
    // 1. La página nueva pone el tema guardado.
    // Otra dirección (no solo otro #): la página se vuelve a cargar con el tema guardado.
    await page.goto(BASE + '/?festivo=off&p=2#/inicio');
    await page.waitForFunction(() => window.TemasColor, null, { timeout: 30000 });
    salida.nueva = await page.evaluate(() => {
      const cs = getComputedStyle(document.documentElement);
      return { tema: document.documentElement.getAttribute('data-tema'),
               boton: cs.getPropertyValue('--st-azul-boton').trim(), verde: cs.getPropertyValue('--st-verde').trim(),
               meta: document.querySelector('meta[name="theme-color"]').getAttribute('content') };
    });
    // 2. La de siempre también, y su «Mi cuenta» trae el selector.
    // La de siempre se abre dentro de la nueva (?embebida=1, v2-embebidas.js).
    await page.goto(BASE + '/clasica?embebida=1&festivo=off');
    await page.waitForFunction(() => typeof pintarTemasColor === 'function' && window.TemasColor, null, { timeout: 30000 });
    salida.clasica = await page.evaluate(() => document.documentElement.getAttribute('data-tema'));
    await page.evaluate(() => pintarTemasColor());
    salida.muestras = await page.$$eval('#selector-tema-color .tc-muestra',
      (xs) => xs.map((x) => [x.textContent.trim(), x.getAttribute('aria-pressed')]));
    // 3. Escoger otro, y volver al de siempre.
    await page.evaluate(() => [...document.querySelectorAll('#selector-tema-color .tc-muestra')].find((x) => x.textContent.includes('Lavanda')).click());
    salida.lavanda = await page.evaluate(() => ({ tema: document.documentElement.getAttribute('data-tema'), guardado: localStorage.getItem('hus_tema_color'),
      boton: getComputedStyle(document.documentElement).getPropertyValue('--sinac-blue-700').trim() }));
    await page.evaluate(() => document.querySelector('#selector-tema-color .tc-muestra').click());
    salida.de_siempre = await page.evaluate(() => ({ tema: document.documentElement.getAttribute('data-tema'), guardado: localStorage.getItem('hus_tema_color') }));
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor):
    return _guion_en_el_navegador(motor, _GUION, "temas_de_color.js")


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [], salida["errores"]


def test_la_pagina_nueva_pone_el_tema_guardado(salida):
    n = salida["nueva"]
    assert n["tema"] == "oceano"
    assert n["boton"] == POR_ID["oceano"]["claro"]["--st-azul-boton"]
    assert n["verde"] == "#15803d", "el verde de lo listo no cambia"
    assert n["meta"] == POR_ID["oceano"]["claro"]["--cabecera"]


def test_la_de_siempre_lo_pone_y_mi_cuenta_lo_cambia(salida):
    assert salida["clasica"] == "oceano"
    muestras = salida["muestras"]
    assert len(muestras) == len(TEMAS) + 1
    assert muestras[0][0] == "El de siempre (SINAC)"
    assert [m[0] for m in muestras if m[1] == "true"] == ["Océano"]
    assert salida["lavanda"]["tema"] == "lavanda" and salida["lavanda"]["guardado"] == "lavanda"
    assert salida["lavanda"]["boton"] == POR_ID["lavanda"]["rampa"]["700"]
    assert salida["de_siempre"] == {"tema": None, "guardado": None}
