"""«Marcar radicada» de una entidad que se contesta por correo (P-160, 26-11-2026).

Yesid, con la ventana de «Marcar radicada» de la HUS0000577566 (FAMISANAR): «no lo
veo que arma un correo que deje el correo listo para copiarlo y pegarlo luego que
pida la evidencia de que se envio el correo y con eso arma el GI con la evidencia
del envio del correo a la entidad».

El correo ya salía en «Radicar respuestas por entidad»; la ventana pedía un «N° de
radicado» que FAMISANAR no da por correo. Ahora, si la entidad se contesta por
correo (`app/data/correo_de_respuesta_de_glosas.json`), la ventana va en tres pasos:
1. el GI que dio el gestor;
2. el correo listo para copiar: para, asunto y texto con el GI, la factura y los
   valores, y el PDF para bajar;
3. la evidencia del envío.

Con eso queda radicada (el GI como número, P-257), con la observación del envío, y
se arma la carpeta del GI con la evidencia y el PDF que se mandó. Las demás
entidades siguen con la ventana de siempre.

Se prueba en el código, en el motor y en el navegador contra el motor de prueba
(sus glosas de FAMISANAR son inventadas, sin pacientes).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.routers.bandeja_glosas import CorreoDeRespuestaOut
from app.services.bandeja_glosas import correo_de_la_glosa
from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
GI = "GI-33-5800-2026"


def _glosa(**kw):
    datos = dict(eps="FAMISANAR EPS", tercero_nombre=None, eps_codigo=None, tercero_nit=None)
    datos.update(kw)
    return SimpleNamespace(**datos)


# ── En el motor ─────────────────────────────────────────────────────────────


def test_la_ficha_de_famisanar_trae_su_correo():
    for g in (_glosa(), _glosa(eps="OTRO NOMBRE", tercero_nit="830003564-7")):
        cr = correo_de_la_glosa(g)
        assert cr and cr["entidad"] == "FAMISANAR", g
        assert "{gi}" in cr["asunto"] and "{facturas}" in cr["texto"]
        # El modelo de la ficha lo acepta tal cual (lo de más se ignora).
        assert CorreoDeRespuestaOut(**cr).para == cr["para"]


def test_las_demas_entidades_no_lo_traen():
    assert correo_de_la_glosa(_glosa(eps="NUEVA EPS S.A.", tercero_nit="900156264")) is None


# ── En el código de la pantalla ─────────────────────────────────────────────


def test_un_solo_molde_para_las_dos_pantallas():
    assert "V2.correoConLosDatos = function (plantilla, gi, facturas, glosado, aceptado)" in BASE
    assert "V2.correoConLosDatos(cr.asunto, gi, factura, v.glosado, v.aceptado)" in BANDEJA
    # 26-11-2026: las cifras de la carátula del PDF, que manda el motor en la ficha.
    assert "var v = cr.valores || { glosado: fv.objetado, aceptado: fv.aceptado };" in BANDEJA


def test_por_correo_el_gi_es_el_numero_y_la_evidencia_es_obligatoria():
    i = BANDEJA.index("function marcarRadicada(")
    f = BANDEJA[i : BANDEJA.index("\n  }\n", i)]
    assert "var gi = datosDelGI(form, !!cr);" in f
    assert "var numero = cr ? gi.consecutivo : form.numero.value.trim();" in f
    pasos = BANDEJA[BANDEJA.index("function pasosDelCorreo(") :][:3500]
    assert 'name="gi"' in pasos and 'name="evidencia"' in pasos
    assert pasos.count("required") >= 2
    assert 'name="con_pdf" checked' in pasos


# ── En el navegador, contra el motor de prueba ──────────────────────────────


@pytest.fixture(scope="module")
def motor_con_famisanar(tmp_path_factory):
    carpetas = tmp_path_factory.mktemp("carpetas_gi")
    yield from arrancar_el_motor_de_la_bandeja(
        tmp_path_factory, BANDEJA_CON_BORRADORES="1", CARPETA_DE_LOS_GI=str(carpetas)
    )


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const GI = process.argv[4];
const salida = { errores: [], radicada: null, carpeta: null };
const limpio = (t) => String(t || '').replace(/\s+/g, ' ').trim();
// Un PNG de 1 × 1, el «pantallazo» del correo enviado.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');

(async () => {
  let nav;
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
    const s = await r.json();
    const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    // Lo que se manda a «marcar-radicada». Lo que llega a la carpeta del GI se mira
    // en el disco: Playwright no deja leer el cuerpo de un envío con archivos.
    page.on('request', (q) => {
      if (q.url().includes('/marcar-radicada')) salida.radicada = JSON.parse(q.postData() || '{}');
    });
    page.on('response', async (q) => {
      if (q.url().includes('/carpeta-gi')) salida.carpeta_estado = q.status();
      if (q.url().includes('/marcar-radicada')) salida.radicada_estado = q.status();
    });
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
      sessionStorage.removeItem('v2_entidad');
    }, [s.access_token, s.nombre, s.rol]);
    await page.goto(BASE + '/?festivo=off&p=1#/bandeja?pestana=aprobar');
    await page.waitForSelector('#bj-lista .bj-fila', { timeout: 30000 });
    await page.click('#bj-lista .bj-fila:has-text("HUS0000940001")');
    await page.waitForSelector('#bj-ficha [data-accion="radicada"]', { timeout: 30000 });
    await page.click('#bj-ficha [data-accion="radicada"]');
    await page.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
    const leer = () => page.evaluate(() => {
      const f = document.querySelector('.v2-ventana .fx-form');
      const t = (sel) => { const x = f.querySelector(sel); return x ? x.textContent.replace(/\s+/g, ' ').trim() : null; };
      return {
        pasos: Array.from(f.querySelectorAll('legend')).map((x) => x.textContent.trim()),
        para: t('[data-correo="para"]'),
        asunto: t('[data-correo="asunto"]'),
        texto: t('[data-correo="texto"]'),
        numero: !!f.querySelector('input[name="numero"]'),
        gi_obligatorio: f.querySelector('input[name="gi"]').required,
        evidencia_obligatoria: f.querySelector('input[name="evidencia"]').required,
        con_pdf: f.querySelector('input[name="con_pdf"]').checked,
        bajar_pdf: !!f.querySelector('[data-bajar-pdf]'),
      };
    });
    salida.antes = await leer();
    await page.fill('.v2-ventana input[name="gi"]', GI.toLowerCase());
    salida.con_gi = await leer();
    await page.setInputFiles('.v2-ventana input[name="evidencia"]', { name: 'correo-enviado.png', mimeType: 'image/png', buffer: PNG });
    await page.click('.v2-ventana .fx-form [type="submit"]');
    await page.waitForFunction(() => !document.querySelector('.v2-ventana .fx-form') || !document.querySelector('.v2-ventana .v2-error[role="alert"]').classList.contains('oculto'), null, { timeout: 30000 });
    salida.error = await page.evaluate(() => { const e = document.querySelector('.v2-ventana .v2-error[role="alert"]'); return e && !e.classList.contains('oculto') ? e.textContent.trim() : null; });
    await page.waitForTimeout(800);
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def salida(motor_con_famisanar):
    return _guion_en_el_navegador(motor_con_famisanar, _GUION, "por_correo.js", GI)


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [] and salida["error"] is None, salida


def test_la_ventana_va_en_tres_pasos(salida):
    antes = salida["antes"]
    assert antes["pasos"] == [
        "1. El GI que le dio el gestor",
        "2. El correo a FAMISANAR, listo para copiar",
        "3. La evidencia del envío",
    ]
    assert antes["numero"] is False, "por correo no se pide un número de radicado"
    assert antes["gi_obligatorio"] and antes["evidencia_obligatoria"]
    assert antes["con_pdf"] and antes["bajar_pdf"]
    assert "respuestaglosas@famisanar.com.co" in antes["para"]


def test_el_asunto_y_el_texto_llevan_el_gi_la_factura_y_los_valores(salida):
    assert (
        salida["antes"]["asunto"]
        == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR GI-__-____-2026"
    )
    c = salida["con_gi"]
    assert c["asunto"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert "facturas HUS0000940001 (" + GI + ")" in c["texto"]
    assert "Valor glosado: $ " in c["texto"] and "Valor aceptado: $ " in c["texto"]


def test_queda_radicada_con_el_gi_y_la_observacion_del_envio(salida):
    r = salida["radicada"]
    assert salida["radicada_estado"] == 200
    assert r["numero_radicado"] == GI
    assert r["observacion"].startswith("Enviado por correo a FAMISANAR el ")
    assert r["observacion"].endswith("Asunto: NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI)


def test_la_carpeta_del_gi_lleva_la_evidencia_y_el_pdf_que_se_mando(salida, motor_con_famisanar):
    assert salida["carpeta_estado"] == 200, salida
    carpeta = Path(motor_con_famisanar["entorno"]["CARPETA_DE_LOS_GI"]) / GI
    soportes = sorted(p.name for p in (carpeta / "SOPORTES").iterdir())
    assert len(soportes) == 2, soportes
    assert any(n.endswith("correo-enviado.png") for n in soportes), soportes
    assert any(n.endswith("HUS0000940001.pdf") for n in soportes), soportes
    assert (carpeta / f"{GI}.pdf").is_file()
