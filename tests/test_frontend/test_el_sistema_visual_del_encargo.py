"""El sistema visual del encargo del 23-11-2026 (bloque 1): que la pantalla se lea cómoda.

El «Encargo para Claude Code · Motor de Glosas · 23-11-2026», bloque 1, pide que la
pantalla se lea cómoda a la primera sin cambiar nada de sitio. Lo que se hizo:
- **T1.1, la nieve del menú.** Con el tema de Navidad, la capa de cada renglón rayaba
  los nombres. Queda más fina y más transparente, pero sigue (la pidió Yesid el
  06-11). La gruesa del mouse y del elegido sigue de 10 px, porque la prueba del
  menú, que el encargo pide no tocar, la exige.
- **T1.3, el gris tenue.** `--text4` no llegaba a 4,5 : 1 en claro. Aquí se calcula con
  la fórmula de luminancia de WCAG, leyendo los colores de la hoja.
- **T1.4, los botones de trabajo.** Miden 36 px como mínimo, y el normal 40.
- **T1.6, la lista mientras carga.** Muestra renglones de espera del alto de una fila.
  La barra de acciones de la ficha ya se quedaba arriba al bajar; aquí se comprueba.

Lo que no se hizo:
- **T1.2**, la letra de toda la página a 15 px: choca con PN-71 (Yesid, 20-11:
  «Empezar por la Bandeja», «Dejar menú y nombres»).
- **T1.5**, un azul y cuatro tamaños: queda para el final. Sus tamaños parten de la
  base de 15 px de T1.2.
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
NAVIDAD = (RAIZ / "static" / "tema-navidad.css").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _luminancia(color: str) -> float:
    h = color.lstrip("#")
    canales = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]

    def lineal(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lineal(c) for c in canales)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(a: str, b: str) -> float:
    claro, oscuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def _valores(nombre: str) -> list[str]:
    """Los colores que toma la variable, en el orden de la hoja: claro, luego oscuro."""
    return re.findall(rf"--{nombre}:\s*(#[0-9a-fA-F]{{6}})\b", CSS)


# ── T1.1: la nieve del menú ─────────────────────────────────────────────────


def _regla(selector_final: str) -> str:
    i = NAVIDAD.index(selector_final)
    return NAVIDAD[i : NAVIDAD.index("}", i)]


def test_t1_1_la_nieve_fina_ya_no_raya_los_nombres():
    r = _regla(".pagina-v2 .sidebar-nav .sn-item::after {")
    assert "top: -1px;" in r and "height: 3px;" in r and "opacity: 0.22;" in r


def test_t1_1_la_nieve_gruesa_sigue_de_10_y_sigue_creciendo():
    """El encargo la bajaba a 6 px, pero también pedía no tocar
    test_el_menu_v2_no_repite_iconos_y_lleva_nieve, que exige 10 px. Queda de 10: va en
    un solo renglón a la vez y no toca la letra. Al pasar el mouse sigue creciendo."""
    r = _regla(".pagina-v2 .sidebar-nav .sn-item.active::after {")
    assert "height: 10px;" in r and "top: -5px;" in r and "opacity: 0.95;" in r
    fina = _regla(".pagina-v2 .sidebar-nav .sn-item::after {")
    assert int(re.search(r"height: (\d+)px", fina).group(1)) < 10, "crece al pasar el mouse"


# ── T1.3: el gris tenue que cumple ──────────────────────────────────────────


def test_t1_3_el_gris_tenue_cumple_en_claro():
    texto = _valores("text4")[0]
    for fondo in (_valores("st-papel")[0], _valores("st-fondo")[0], _valores("st-papel-bajo")[0]):
        assert _contraste(texto, fondo) >= 4.5, (
            f"{texto} sobre {fondo}: {_contraste(texto, fondo):.2f}"
        )


def test_t1_3_el_gris_tenue_ya_cumplia_en_oscuro():
    texto = _valores("text4")[1]
    fondos = (_valores("bg-card")[0], _valores("bg")[0], _valores("st-papel-bajo")[1])
    for fondo in fondos:
        assert _contraste(texto, fondo) >= 4.5, (
            f"{texto} sobre {fondo}: {_contraste(texto, fondo):.2f}"
        )


def test_t1_3_nadie_usa_el_gris_tenue_de_fondo():
    """El encargo: si --text4 fuera un fondo, no se cambiaría el que se usa de fondo."""
    assert "background: var(--text4)" not in CSS


# ── T1.4: los botones de trabajo ────────────────────────────────────────────


def test_t1_4_los_botones_miden_36_y_el_normal_40():
    assert ".btn-sm { height: 36px;" in CSS
    v2_btn_fila = CSS[CSS.index(".v2-btn-fila {") : CSS.index("}", CSS.index(".v2-btn-fila {"))]
    assert "height: 36px;" in v2_btn_fila
    paginas = CSS[CSS.index(".v2-paginas-botones button {") :]
    assert "width: 36px; height: 36px;" in paginas[: paginas.index("}")]
    normal = CSS[CSS.index(".btn-primary, .btn-secondary, .btn-peligro {") :]
    assert "height: 40px;" in normal[: normal.index("}")]


# ── T1.6: la lista mientras carga ───────────────────────────────────────────


def test_t1_6_la_lista_carga_con_renglones_de_espera():
    assert "V2.cargando('Trayendo las glosas…')" not in BANDEJA
    assert BANDEJA.count("esqueletoDeLaLista()") >= 3  # la función y sus dos usos
    f = BANDEJA[BANDEJA.index("function esqueletoDeLaLista()") :]
    f = f[: f.index("\n  }\n")]
    assert 'class="bj-fila-esqueleto"' in f and 'class="bj-fila"' not in f, (
        "los renglones de espera no se pueden confundir con las filas de verdad"
    )
    assert "Trayendo las glosas…" in f, "el lector de pantalla sigue oyendo el aviso"


def test_t1_6_sin_latido_si_piden_menos_movimiento():
    assert (
        "@media (prefers-reduced-motion: reduce) { .bj-fila-esqueleto span { animation: none; } }"
        in CSS
    )


def test_t1_6_las_acciones_de_la_ficha_se_quedan_arriba():
    acciones = CSS[CSS.index(".fx-acciones {") :]
    acciones = acciones[: acciones.index("}")]
    assert "position: sticky; top: 0;" in acciones and "background: var(--bg-card);" in acciones


# ── En el navegador, contra el motor de verdad ──────────────────────────────


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const FOTOS = process.argv[4] || '';
const salida = { errores: [], desbordes: {} };
let n = 0;

async function entrar(nav, usuario, ancho, alto) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: usuario, password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: ancho, height: alto } });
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
// ¿Se sale algo de su caja, o la página entera hacia los lados?
const desborda = (page, selectores) => page.evaluate((sels) => {
  const fuera = [];
  if (document.documentElement.scrollWidth > window.innerWidth + 1) fuera.push('la página');
  sels.forEach((sel) => {
    document.querySelectorAll(sel).forEach((el) => {
      if (el.scrollWidth > el.clientWidth + 1) fuera.push(sel);
    });
  });
  return fuera;
}, selectores);

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }

  // 1. A 1366 × 768, el tamaño del equipo de cartera.
  const g = await entrar(nav, 'coordinador@prueba.local', 1366, 768);

  // T1.6: los renglones de espera, con la lista demorada a propósito.
  let soltar;
  const espera = new Promise((r) => { soltar = r; });
  // El freno se suelta y se queda puesto: quitarlo con unroute() mientras la petición
  // sigue en el aire hace que su continue() falle y tumbe a Node antes de contestar.
  await g.route('**/bandeja-glosas?**', async (ruta) => { await espera; await ruta.continue().catch(() => {}); });
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&glosa=45');
  await g.waitForSelector('#bj-lista .bj-fila-esqueleto', { timeout: 30000 });
  salida.esqueleto = await g.evaluate(() => {
    const r = Array.from(document.querySelectorAll('#bj-lista .bj-fila-esqueleto'));
    return { renglones: r.length, alto: r[0].getBoundingClientRect().height, filas: document.querySelectorAll('#bj-lista .bj-fila').length };
  });
  soltar();
  await g.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
  await g.waitForSelector('#bj-ficha [data-accion]', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.fila = await g.evaluate(() => {
    const altos = Array.from(document.querySelectorAll('#bj-lista .bj-fila')).map((x) => x.getBoundingClientRect().height);
    altos.sort((a, b) => a - b);
    return { mediana: altos[Math.floor(altos.length / 2)], esqueletos: document.querySelectorAll('#bj-lista .bj-fila-esqueleto').length };
  });
  salida.desbordes.bandeja = await desborda(g, ['.fx-acciones', '.bj-filtros', '#bj-pestanas', '.v2-paginas']);
  if (FOTOS) await g.screenshot({ path: FOTOS + '/bandeja_1366.png' });

  // T1.6: al bajar por la ficha, la barra de acciones se queda arriba.
  salida.acciones = await g.evaluate(() => {
    const ficha = document.querySelector('#bj-ficha');
    const barra = ficha.querySelector('.fx-acciones');
    ficha.scrollTop = 0;
    const antes = barra.getBoundingClientRect().top - ficha.getBoundingClientRect().top;
    ficha.scrollTop = ficha.scrollHeight;
    const despues = barra.getBoundingClientRect().top - ficha.getBoundingClientRect().top;
    return { antes: antes, despues: despues, bajo: ficha.scrollTop };
  });

  // El lote de la bandeja (Calificar sin IA) y la radicación, con sus filas de botones.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=sin');
  await g.waitForSelector('#bj-lista .bj-fila, #bj-lista [data-vacio]', { timeout: 30000 });
  await g.waitForTimeout(500);
  salida.desbordes.bandeja_sin_calificar = await desborda(g, ['#bj-calificar', '.bj-filtros']);
  for (const pantalla of ['inicio', 'plazos', 'radicar-tareas']) {
    await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/' + pantalla);
    await g.waitForSelector('#v2-pantalla .page-title', { timeout: 30000 });
    await g.waitForTimeout(1500);
    salida.desbordes[pantalla] = await desborda(g, []);
    if (FOTOS) await g.screenshot({ path: FOTOS + '/' + pantalla + '_1366.png' });
  }

  // T1.1: con el tema de Navidad, la nieve del menú.
  await g.goto(BASE + '/?festivo=navidad&p=' + ++n + '#/inicio');
  await g.waitForSelector('.sidebar-nav .sn-item', { timeout: 30000 });
  await g.waitForTimeout(800);
  salida.nieve = await g.evaluate(() => {
    const item = document.querySelector('.sidebar-nav .sn-item:not(.active)');
    const d = getComputedStyle(item, '::after');
    return { skin: document.documentElement.getAttribute('data-skin'), top: d.top, height: d.height, opacity: d.opacity, color: d.backgroundImage.indexOf('FFFFFF') >= 0 };
  });
  if (FOTOS) await g.screenshot({ path: FOTOS + '/menu_navidad.png', clip: { x: 0, y: 0, width: 300, height: 768 } });

  // 2. A 1920 × 1080, la bandeja tampoco se desborda.
  const h = await entrar(nav, 'coordinador@prueba.local', 1920, 1080);
  await h.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&glosa=45');
  await h.waitForSelector('#bj-ficha [data-accion]', { timeout: 30000 });
  await h.waitForTimeout(500);
  salida.desbordes.bandeja_1920 = await desborda(h, ['.fx-acciones', '.bj-filtros', '#bj-pestanas', '.v2-paginas']);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    import os

    fotos = os.environ.get("FOTOS_SISTEMA_VISUAL", "")
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "sistema_visual.js", fotos)
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_t1_6_los_renglones_de_espera_tienen_el_alto_de_una_fila(salida):
    e, f = salida["esqueleto"], salida["fila"]
    assert e["renglones"] == 8 and e["filas"] == 0, "mientras carga no hay filas de verdad"
    assert abs(e["alto"] - f["mediana"]) <= 6, (
        f"espera {e['alto']:.1f} px, fila {f['mediana']:.1f} px"
    )
    assert f["esqueletos"] == 0, "al llegar las glosas, los renglones de espera se van"


def test_t1_6_al_bajar_por_la_ficha_las_acciones_siguen_arriba(salida):
    a = salida["acciones"]
    assert a["bajo"] > 0, "la ficha tenía que poder bajar para probarlo"
    assert abs(a["despues"]) <= 2, f"la barra quedó a {a['despues']:.1f} px del borde de arriba"


@pytest.mark.parametrize(
    "pantalla",
    ["bandeja", "bandeja_sin_calificar", "inicio", "plazos", "radicar-tareas", "bandeja_1920"],
)
def test_t1_4_nada_se_desborda(salida, pantalla):
    assert salida["desbordes"][pantalla] == [], (
        f"en {pantalla} se sale: {salida['desbordes'][pantalla]}"
    )


def test_t1_1_la_nieve_sigue_y_es_fina(salida):
    s = salida["nieve"]
    assert s["skin"] == "navidad"
    assert s["top"] == "-1px" and s["height"] == "3px" and s["opacity"] == "0.22"
    assert s["color"] is True, "la nieve sigue siendo blanca"
