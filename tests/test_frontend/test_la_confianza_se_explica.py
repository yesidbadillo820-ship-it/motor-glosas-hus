"""La «Confianza» de la ficha se explica (P-236, punto 4; PN-79; 23-11-2026).

Yesid, 23-11-2026, a la pregunta P-236 (punto 4): «Explicarla (Recomendado)».

La revisión de experiencia del 20-11 (F-14, docs/REVISION_DE_EXPERIENCIA_20-11-2026.md):
«la "Confianza 82 % · alto" aparece sin definición. No se explica de qué está hecha ni
cómo se usa para decidir». Al lado sale «¿Qué es?»: las siete piezas con su peso, los
niveles y la frase «sirve para priorizar la revisión, no para decidir si se radica».

Las cifras del texto se comparan con las del código que calcula la confianza
(`app/services/confidence_scorer.py`): si alguien cambia un peso o un nivel, esta
prueba lo dice, y la explicación no se queda atrás.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
SCORER = (RAIZ / "app" / "services" / "confidence_scorer.py").read_text(encoding="utf-8")


def _explicacion() -> str:
    i = BANDEJA.index("var QUE_ES_LA_CONFIANZA =")
    return BANDEJA[i : BANDEJA.index("</details>';", i)]


# ── Por el texto, contra el código que la calcula ──────────────────────────


def test_los_pesos_son_los_del_calculo():
    i = SCORER.index("def calcular_confianza(")
    calculo = SCORER[i : SCORER.index("\ndef ", i + 1)]
    pesos_del_codigo = Counter(
        round(float(x) * 100) for x in re.findall(r'"puntos_max":\s*([0-9.]+)', calculo)
    )
    pesos_del_texto = Counter(int(x) for x in re.findall(r"\((\d+)\)[;.]?</li>", _explicacion()))
    assert pesos_del_texto == pesos_del_codigo == Counter({20: 2, 15: 2, 10: 3})


def test_los_niveles_y_el_techo_son_los_del_calculo():
    assert "if score >= 0.70:" in SCORER and "elif score >= 0.50:" in SCORER
    assert "_TECHO_CON_BLOQUEO = 0.69" in SCORER
    texto = _explicacion()
    assert "Alto, desde 70; medio, de 50 a 69; bajo, menos de 50." in texto
    assert "no pasa de 69" in texto


def test_dice_para_que_sirve():
    assert "Sirve para priorizar la revisión, no para decidir si se radica" in _explicacion()


def test_va_al_lado_del_porcentaje():
    assert (
        "' %' + (ver.confianza_nivel ? ' · ' + esc(ver.confianza_nivel) : '') + QUE_ES_LA_CONFIANZA"
        in (BANDEJA)
    )


# ── En el navegador, contra el motor de verdad ──────────────────────────────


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
    const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
    const g = await ctx.newPage();
    g.on('pageerror', (e) => salida.errores.push(String(e.message)));
    await g.goto(BASE + '/?festivo=off');
    await g.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
    }, [s.access_token, s.nombre, s.rol]);
    // Las glosas de prueba no tienen confianza guardada: la ficha de la 45 la trae.
    await g.route(/\/bandeja-glosas\/45(\?|$)/, async (route) => {
      const resp = await route.fetch();
      const j = await resp.json();
      j.veredicto.confianza = 82;
      j.veredicto.confianza_nivel = 'alto';
      await route.fulfill({ response: resp, json: j });
    });
    await g.goto(BASE + '/?festivo=off&p=1#/bandeja?pestana=abiertas&glosa=45');
    await g.waitForSelector('#bj-ficha .fx-confianza .fx-que-es summary', { timeout: 30000 });
    const caja = () => g.evaluate(() => {
      const d = document.querySelector('#bj-ficha .fx-que-es');
      const div = d.querySelector('div');
      const r = div.getBoundingClientRect();
      return { abierto: d.open, visible: div.checkVisibility() && r.width > 0 && r.height > 0, texto: div.textContent.replace(/\s+/g, ' ').trim() };
    });
    salida.cerrado = await caja();
    salida.rotulo = await g.textContent('#bj-ficha .fx-confianza');
    await g.click('#bj-ficha .fx-que-es summary');
    salida.abierto = await caja();
    // Con el teclado también: Enter sobre «¿Qué es?» lo cierra.
    await g.focus('#bj-ficha .fx-que-es summary');
    await g.keyboard.press('Enter');
    salida.con_enter = await caja();
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    console.log(JSON.stringify(salida));
    await nav.close().catch(() => {});
  }
})();
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "confianza.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_al_lado_del_porcentaje_y_cerrado_al_abrir_la_ficha(salida):
    assert salida["rotulo"].startswith("Confianza 82 % · alto")
    assert "¿Qué es?" in salida["rotulo"]
    assert salida["cerrado"]["abierto"] is False and salida["cerrado"]["visible"] is False


def test_al_tocarlo_dice_de_que_esta_hecha_y_para_que_sirve(salida):
    a = salida["abierto"]
    assert a["abierto"] is True and a["visible"] is True
    assert "la cláusula del contrato vigente con la entidad (20)" in a["texto"]
    assert "Sirve para priorizar la revisión, no para decidir si se radica" in a["texto"]


def test_se_maneja_con_el_teclado(salida):
    assert salida["con_enter"]["abierto"] is False
