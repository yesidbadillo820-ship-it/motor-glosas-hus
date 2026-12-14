"""La bandeja que se navega sola (bloque 2 del encargo del 23-11-2026).

El «Encargo para Claude Code · Motor de Glosas · 23-11-2026», bloque 2, pide
responder diez glosas seguidas sin volver a la lista y sin pelear con las pestañas.
Varias tareas ya estaban hechas desde el 20-11 (F0 y F3):
- T2.1, cinco pestañas a la vista y las demás en «Más»;
- T2.2, la entidad con la lista de sugerencias;
- T2.5, «Anterior» y «Siguiente» en la ficha, y las teclas J y K;
- los números de página de T2.4.

Lo nuevo, y lo que se prueba aquí contra el motor de prueba de la bandeja:
- **T2.3.** La glosa de un enlace aparece aunque esté en otra página. El motor dice
  en qué página cae (`/bandeja-glosas/ubicacion`) y la lista va allá. Si no está en
  esa lista, se dice. La prueba del motor está en
  `tests/test_api/test_la_glosa_del_enlace_se_busca_en_su_pagina.py`.
- **T2.4.** «Ir a la página»: se escribe el número. Uno fuera de rango va a la página
  más cercana, y al recargar se mantiene.
- **T2.6.** La lista se recorre con el teclado:
  - las flechas mueven el foco;
  - Inicio y Fin van a la primera y a la última fila;
  - la barra espaciadora o Enter abren la ficha;
  - el lector de pantalla oye la fila (`aria-activedescendant`);
  - Tab sigue igual.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = BANDEJA.index(f"function {nombre}(")
    return BANDEJA[i : BANDEJA.index("\n  }\n", i)]


# ── Por el texto ────────────────────────────────────────────────────────────


def test_t2_3_la_ubicacion_usa_los_filtros_de_la_lista():
    f = _funcion("buscarLaElegida")
    assert (
        "rutaDeLaLista(30, filtros.pagina).replace('/bandeja-glosas?', '/bandeja-glosas/ubicacion?glosa='"
        in f
    )
    assert "if (buscadaEnSuPagina === id) return;" in f, "una sola búsqueda por glosa: sin vueltas"


def test_t2_3_solo_al_entrar_por_un_enlace():
    """Al cambiar de pestaña con una ficha abierta, la lista no salta a la página de esa glosa."""
    assert "if (restaurarFila && elegida && !filtros.q && !d.items.some(" in BANDEJA


def test_t2_6_la_fila_sigue_siendo_un_enlace():
    assert (
        "'<a class=\"bj-fila'" in BANDEJA and "href=\"' + esc(direccion(String(g.id)))" in BANDEJA
    )
    f = _funcion("teclaEnLaLista")
    assert "'Tab'" not in f, "el teclado de la lista no toca el Tab"
    for tecla in ("'ArrowDown'", "'ArrowUp'", "'Home'", "'End'", "' '"):
        assert tecla in f, tecla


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
// «Pág N de M» va solo en su .v2-mono. El texto de todo .v2-paginas sigue con los
// números de los botones pegados («Pág 2 de 3» + «123»), y no sirve para leerlo.
const pagina = (page) => page.evaluate(() => {
  const t = ((document.querySelector('#bj-lista .v2-paginas .v2-mono') || {}).textContent || '').trim();
  const m = t.match(/^Pág (\d+) de (\d+)$/);
  return m ? { pag: Number(m[1]), de: Number(m[2]) } : null;
});

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav, 'coordinador@prueba.local');

  // T2.3: un enlace con pagina=1 y una glosa de la página 3.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&pagina=1&glosa=5');
  await g.waitForSelector('#bj-lista .bj-fila[data-glosa="5"][aria-selected="true"]', { timeout: 30000 });
  await g.waitForTimeout(400);
  salida.enlace = { pagina: await pagina(g), direccion: await g.evaluate(() => location.hash), ficha: await g.textContent('#bj-ficha .fx-factura') };

  // T2.3: con un filtro que la deja por fuera, se dice.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas&causal=SO&glosa=5');
  await g.waitForSelector('#bj-lista .bj-no-esta', { timeout: 30000 });
  salida.no_esta = (await g.textContent('#bj-lista .bj-no-esta')).trim();

  // T2.4: «Ir a la página».
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas');
  await g.waitForSelector('#bj-lista [data-ir-a]', { timeout: 30000 });
  await g.fill('#bj-lista [data-ir-a]', '99');
  await g.press('#bj-lista [data-ir-a]', 'Enter');
  await g.waitForFunction(() => ((document.querySelector('#bj-lista .v2-paginas .v2-mono') || {}).textContent || '').trim() === 'Pág 3 de 3', null, { timeout: 30000 });
  salida.fuera_de_rango = await pagina(g);
  await g.fill('#bj-lista [data-ir-a]', '2');
  await g.press('#bj-lista [data-ir-a]', 'Enter');
  await g.waitForFunction(() => ((document.querySelector('#bj-lista .v2-paginas .v2-mono') || {}).textContent || '').trim() === 'Pág 2 de 3', null, { timeout: 30000 });
  await g.reload();
  await g.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
  await g.waitForTimeout(400);
  salida.al_recargar = await pagina(g);

  // T2.6: el teclado en la lista.
  await g.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=todas');
  await g.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
  await g.waitForTimeout(400);
  await g.focus('#bj-lista .bj-fila >> nth=0');
  const activa = () => g.evaluate(() => {
    const filas = Array.from(document.querySelectorAll('#bj-lista .bj-fila'));
    const lb = document.querySelector('#bj-lista [role="listbox"]');
    return { i: filas.indexOf(document.activeElement), de: filas.length, anunciada: lb.getAttribute('aria-activedescendant'), id: document.activeElement.id };
  });
  await g.keyboard.press('ArrowDown');
  await g.keyboard.press('ArrowDown');
  salida.dos_abajo = await activa();
  await g.keyboard.press('End');
  salida.fin = await activa();
  await g.keyboard.press('Home');
  salida.inicio = await activa();
  await g.keyboard.press('ArrowDown');
  const factura = await g.evaluate(() => document.activeElement.querySelector('.v2-factura').textContent);
  await g.keyboard.press(' ');
  await g.waitForFunction((f) => (document.querySelector('#bj-ficha .fx-factura') || {}).textContent === f, factura, { timeout: 30000 });
  salida.espacio = { abrio: factura, scroll: await g.evaluate(() => window.scrollY) };
  await g.focus('#bj-lista .bj-fila >> nth=0');
  await g.keyboard.press('Tab');
  salida.tab = await activa();

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "bandeja_navegable.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_t2_3_el_enlace_lleva_a_la_pagina_de_su_glosa(salida):
    s = salida["enlace"]
    assert s["pagina"] == {"pag": 3, "de": 3}
    assert "pagina=3" in s["direccion"] and "glosa=5" in s["direccion"]
    assert s["ficha"] == "HUS0000910005"


def test_t2_3_si_no_esta_en_esa_lista_se_dice(salida):
    assert salida["no_esta"].startswith("La glosa #5 no está en «Todas» con estos filtros.")


def test_t2_4_un_numero_fuera_de_rango_va_a_la_ultima(salida):
    assert salida["fuera_de_rango"] == {"pag": 3, "de": 3}


def test_t2_4_al_recargar_se_queda_en_esa_pagina(salida):
    assert salida["al_recargar"] == {"pag": 2, "de": 3}


def test_t2_6_las_flechas_inicio_y_fin(salida):
    assert salida["dos_abajo"]["i"] == 2
    assert salida["fin"]["i"] == salida["fin"]["de"] - 1
    assert salida["inicio"]["i"] == 0


def test_t2_6_el_lector_de_pantalla_oye_la_fila(salida):
    for paso in ("dos_abajo", "fin", "inicio"):
        assert salida[paso]["anunciada"] == salida[paso]["id"] and salida[paso]["id"].startswith(
            "bj-fila-"
        )


def test_t2_6_la_barra_espaciadora_abre_la_ficha_sin_bajar_la_pagina(salida):
    assert salida["espacio"]["abrio"]
    assert salida["espacio"]["scroll"] == 0


def test_t2_6_tab_sigue_su_camino(salida):
    assert salida["tab"]["i"] != 0, "Tab sale de la primera fila, como siempre"
