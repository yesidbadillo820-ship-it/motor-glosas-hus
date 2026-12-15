"""SALUD MIA: la respuesta va por correo cuando su plataforma no deja (30-11-2026).

Yesid mandó las fotos del portal SAGIS de SALUD MIA con la HUS577180 («Respuesta Glosa
1», envío de respuesta 2026/11/27 en rojo), el correo del 30-01-2026 con que se le
mandó a SALUD MIA el GI-33-4385-2026 («Se hace el envío por éste medio ya que no fue
posible ingresar la factura a la plataforma de la EPS»), y pidió: «ENVIAR CORREO
PORQUE NO DEJA RESPONDER POR LA ENTIDAD COLOCAR LA OPCION EN EL MOTOR DE GLOSAS DE
ENVIO POR CORREO».

SALUD MIA se contesta en su plataforma: no se vuelve una entidad «por correo». Su
correo está en `app/data/correo_de_respuesta_de_glosas.json` con
`solo_si_la_plataforma_no_deja`, y:
- la ventana de «Marcar radicada» sale como siempre, con el número que da la
  plataforma y un botón, «La plataforma no deja: enviarla por correo», que la cambia a
  la del correo (el GI, el correo listo y la evidencia), y otro para volver;
- «Radicar respuestas por entidad» muestra el correo con el aviso de que es solo para
  cuando la plataforma no deja.

Se prueba en el motor, en el código de las pantallas y en el navegador contra el motor
de prueba (su glosa de SALUD MIA es inventada, sin pacientes).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.routers.bandeja_glosas import CorreoDeRespuestaOut
from app.services.bandeja_glosas import correo_de_la_glosa
from app.services.envio_de_la_respuesta import con_los_datos, nombre_del_adjunto
from app.services.radicacion_entidades import canal_de, correo_de_respuesta
from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
RADICACION = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
GI = "GI-33-5900-2026"
FACTURA = "HUS0000980001"
PARA = ["edwinmelgarejo@saludmia.org", "glosasydevoluciones@saludmia.org"]


def _glosa(**kw):
    datos = dict(
        eps="FUNDACION SALUD MIA EPS CONTRIBUTIVO",
        tercero_nombre=None,
        eps_codigo=None,
        tercero_nit="900914254",
    )
    datos.update(kw)
    return SimpleNamespace(**datos)


# ── En el motor ─────────────────────────────────────────────────────────────


class TestElCorreoDeSaludMia:
    def test_es_el_del_30_01_y_va_como_opcion(self):
        cr = correo_de_la_glosa(_glosa(), con_el_motor=False)
        assert cr and cr["entidad"] == "SALUD MIA"
        assert cr["opcional"] is True and "SAGIS" in cr["plataforma"]
        assert cr["para"] == PARA
        asunto = con_los_datos(cr["asunto"], GI, FACTURA, 1044018, 0)
        assert asunto == "NOTIFICACIÓN DE RESPUESTA GLOSA FUNDACION SALUD MIA EPS " + GI
        texto = con_los_datos(cr["texto"], GI, FACTURA, 1044018, 0)
        assert "no fue posible ingresar la factura a la plataforma de la EPS" in texto
        assert "Consecutivo: " + GI in texto

    def test_la_reconoce_por_el_nit_y_por_el_nombre(self):
        for g in (_glosa(eps="OTRO NOMBRE"), _glosa(eps="SALUD MIA EPS", tercero_nit=None)):
            cr = correo_de_la_glosa(g, con_el_motor=False)
            assert cr and cr["entidad"] == "SALUD MIA", g

    def test_la_ventana_recibe_la_opcion(self):
        """El modelo de la ficha descarta lo que no conoce: la opción tiene que pasar."""
        m = CorreoDeRespuestaOut(**correo_de_la_glosa(_glosa(), con_el_motor=False))
        assert m.opcional is True and m.plataforma and "SAGIS" in m.plataforma

    def test_el_pdf_va_como_en_el_correo_del_30_01(self):
        cr = correo_de_respuesta(["FUNDACION SALUD MIA EPS"], ["900914254"])
        nombre = nombre_del_adjunto(SimpleNamespace(factura=FACTURA), cr["nombre_del_pdf"], GI)
        assert nombre == FACTURA + "_RTA GLOSA.pdf"

    def test_las_que_se_contestan_por_correo_siguen_igual(self):
        for nombre, nit in (("FAMISANAR", "830003564"), ("SANITAS", "800251440")):
            cr = correo_de_respuesta([nombre], [nit])
            assert cr and cr["opcional"] is False and cr["plataforma"] == "", nombre

    def test_radicar_por_entidad_lo_muestra_y_dice_que_es_de_plataforma(self):
        c = canal_de("FUNDACION SALUD MIA EPS", "900914254")
        assert c["modo"] == "PORTAL"
        assert c["correo_de_respuesta"] and c["correo_de_respuesta"]["opcional"] is True

    def test_una_entidad_de_plataforma_sin_ese_correo_no_lo_trae(self):
        c = canal_de("NUEVA EMPRESA PROMOTORA DE SALUD S.A.", "900156264")
        assert c["correo_de_respuesta"] is None


# ── En el código de las pantallas ───────────────────────────────────────────


def test_la_ventana_sale_como_siempre_y_ofrece_el_correo():
    i = BANDEJA.index("function marcarRadicada(")
    f = BANDEJA[i : BANDEJA.index("\n  function ", i + 30)]
    assert "var siNoDeja = cr && cr.opcional ? cr : null;" in f
    assert "if (siNoDeja && !f.por_correo) cr = null;" in f
    assert "data-por-correo>La plataforma no deja: enviarla por correo</button>" in f
    assert "data-en-la-plataforma>Sí se pudo en la plataforma</button>" in f
    assert "g.por_correo = porCorreo;" in f and "marcarRadicada(cont, g);" in f
    assert "'La plataforma no dejó responder. '" in f


def test_radicar_por_entidad_avisa_que_es_solo_si_no_deja():
    assert (
        "return c.modo === 'CORREO' || !!(c.correo_de_respuesta && c.correo_de_respuesta.opcional);"
        in RADICACION
    )
    assert (
        "(conCorreo(c) ? correoHtml(c.correo_de_respuesta, listas, d.gi_del_dia) : '')"
        in RADICACION
    )
    assert "Use este correo solo si la plataforma no deja responder." in RADICACION


# ── En el navegador, contra el motor de prueba ──────────────────────────────


@pytest.fixture(scope="module")
def motor_con_salud_mia(tmp_path_factory):
    carpetas = tmp_path_factory.mktemp("carpetas_gi")
    yield from arrancar_el_motor_de_la_bandeja(
        tmp_path_factory, BANDEJA_CON_SALUD_MIA="1", CARPETA_DE_LOS_GI=str(carpetas)
    )


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const GI = process.argv[4];
const FACTURA = process.argv[5];
const salida = { errores: [], radicada: null };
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
    page.on('request', (q) => {
      if (q.url().includes('/marcar-radicada')) salida.radicada = JSON.parse(q.postData() || '{}');
    });
    page.on('response', (q) => {
      if (q.url().includes('/marcar-radicada')) salida.radicada_estado = q.status();
    });
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
      sessionStorage.removeItem('v2_entidad');
    }, [s.access_token, s.nombre, s.rol]);
    await page.goto(BASE + '/?festivo=off&p=1#/bandeja?pestana=todas&q=' + FACTURA);
    await page.waitForSelector('#bj-lista .bj-fila:has-text("' + FACTURA + '")', { timeout: 30000 });
    await page.click('#bj-lista .bj-fila:has-text("' + FACTURA + '")');
    await page.waitForSelector('#bj-ficha [data-accion="radicada"]', { timeout: 30000 });
    await page.click('#bj-ficha [data-accion="radicada"]');
    await page.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
    const leer = () => page.evaluate(() => {
      const fs_ = document.querySelectorAll('.v2-ventana .fx-form');
      const f = fs_[fs_.length - 1];
      const t = (sel) => { const x = f.querySelector(sel); return x ? x.textContent.replace(/\s+/g, ' ').trim() : null; };
      return {
        ventanas: fs_.length,
        numero: !!f.querySelector('input[name="numero"]'),
        gi_obligatorio: !!(f.querySelector('input[name="gi"]') && f.querySelector('input[name="gi"]').required),
        evidencia_obligatoria: !!(f.querySelector('input[name="evidencia"]') && f.querySelector('input[name="evidencia"]').required),
        por_correo: !!f.querySelector('[data-por-correo]'),
        en_la_plataforma: !!f.querySelector('[data-en-la-plataforma]'),
        para: t('[data-correo="para"]'),
        asunto: t('[data-correo="asunto"]'),
        adjunto: t('[data-correo="adjunto"]'),
        aviso: t('.fx-canal'),
      };
    });
    salida.siempre = await leer();
    await page.click('.v2-ventana [data-por-correo]');
    await page.waitForSelector('.v2-ventana [data-en-la-plataforma]', { timeout: 10000 });
    salida.correo = await leer();
    await page.click('.v2-ventana [data-en-la-plataforma]');
    await page.waitForSelector('.v2-ventana [data-por-correo]', { timeout: 10000 });
    salida.de_vuelta = await leer();
    await page.click('.v2-ventana [data-por-correo]');
    await page.waitForSelector('.v2-ventana [data-en-la-plataforma]', { timeout: 10000 });
    await page.fill('.v2-ventana input[name="gi"]', GI);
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
@una_vez_por_corrida
def salida(motor_con_salud_mia):
    return _guion_en_el_navegador(motor_con_salud_mia, _GUION, "salud_mia.js", GI, FACTURA)


def test_la_pagina_no_da_errores(salida):
    assert not salida.get("fallo"), salida.get("fallo")
    assert salida["errores"] == []


def test_la_ventana_sale_como_siempre_con_el_boton_del_correo(salida):
    s = salida["siempre"]
    assert s["numero"] and s["por_correo"] and not s["gi_obligatorio"], s
    assert not s["evidencia_obligatoria"] and s["para"] is None, s
    assert "SAGIS" in (s["aviso"] or ""), s


def test_el_boton_la_cambia_a_la_del_correo_y_se_puede_volver(salida):
    c = salida["correo"]
    assert c["ventanas"] == 1, c
    assert not c["numero"] and c["gi_obligatorio"] and c["evidencia_obligatoria"], c
    assert c["en_la_plataforma"] and not c["por_correo"], c
    assert c["para"] == "; ".join(PARA), c
    v = salida["de_vuelta"]
    assert v["ventanas"] == 1 and v["numero"] and v["por_correo"] and v["para"] is None, v


def test_el_correo_lleva_el_gi_y_el_pdf_como_el_del_30_01(salida):
    c = salida["con_gi"]
    assert c["asunto"] == "NOTIFICACIÓN DE RESPUESTA GLOSA FUNDACION SALUD MIA EPS " + GI, c
    assert c["adjunto"] == FACTURA + "_RTA GLOSA.pdf", c


def test_queda_radicada_con_el_gi_y_dice_que_la_plataforma_no_dejo(salida):
    assert salida.get("error") is None, salida.get("error")
    r = salida["radicada"]
    assert r and r["numero_radicado"] == GI, r
    assert r["observacion"].startswith(
        "La plataforma no dejó responder. Enviado por correo a SALUD MIA"
    ), r
    assert salida.get("radicada_estado") == 200, salida
