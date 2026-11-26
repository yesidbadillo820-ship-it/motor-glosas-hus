"""El motor envía la respuesta desde el buzón del hospital, en la pantalla (P-258, 26-11-2026).

Yesid, 26-11-2026: «que se conecte a una cuenta de gmail en este caso la del hus
glosasydevoluciones@hus.gov.co y que desde hay prepare el correo lo envie y saque ella
misma la evidencia de que se envio». Y: «por ahora solo nos vamos a enfocar en que
envie la respuesta de la glosa».

En la ventana de «Marcar radicada» de una glosa de FAMISANAR, con el motor de prueba
apuntando a un servidor de correo falso (`tests/correo_falso.py`, nada sale del equipo):

1. «Enviar una prueba al buzón» sin GI pide el GI;
2. con el GI, la prueba llega solo al buzón y la ventana sigue abierta;
3. «Enviar a FAMISANAR» pregunta antes, envía a las cuatro direcciones de la plantilla,
   cierra la ventana, deja la glosa radicada con el GI y arma la carpeta del GI con la
   constancia, el correo tal cual salió y el PDF.

La glosa es inventada, sin paciente de verdad (`navegador/motor_de_la_bandeja.py`).
"""

from __future__ import annotations

import email
import email.policy
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from tests.correo_falso import CLAVE, USUARIO, ServidorDeCorreoFalso

GI = "GI-33-5801-2026"
FACTURA = "HUS0000950001"
PARA_FAMISANAR = [
    "respuestaglosas@famisanar.com.co",
    "auditoriactasintra@famisanar.com.co",
    "respaldo.glosas@famisanar.com.co",
    "notificacion.glosas@famisanar.com.co",
]


@pytest.fixture(scope="module")
def servidor_de_correo(tmp_path_factory):
    with ServidorDeCorreoFalso(tmp_path_factory.mktemp("servidor_de_correo")) as s:
        yield s


@pytest.fixture(scope="module")
def motor_que_envia(tmp_path_factory, servidor_de_correo):
    carpetas = tmp_path_factory.mktemp("carpetas_gi")
    yield from arrancar_el_motor_de_la_bandeja(
        tmp_path_factory,
        BANDEJA_CON_CORREO="1",
        CARPETA_DE_LOS_GI=str(carpetas),
        GLOSAS_CORREO_USUARIO=USUARIO,
        GLOSAS_CORREO_CLAVE=CLAVE,
        GLOSAS_CORREO_MODO="real",
        GLOSAS_CORREO_SERVIDOR="127.0.0.1",
        GLOSAS_CORREO_PUERTO=str(servidor_de_correo.puerto),
        # El motor confía en el certificado del servidor falso, y en nada más.
        SSL_CERT_FILE=str(servidor_de_correo.ruta_certificado),
    )


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const GI = process.argv[4];
const FACTURA = process.argv[5];
const salida = { errores: [], envios: [], confirmaciones: [] };

(async () => {
  let nav;
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
    const s = await r.json();
    const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    page.on('dialog', async (d) => { salida.confirmaciones.push(d.message()); await d.accept(); });
    page.on('response', async (q) => {
      if (q.url().includes('/enviar-correo')) {
        salida.envios.push({ estado: q.status(), prueba: q.headers()['x-correo-prueba'] || null, tipo: q.headers()['content-type'] || '' });
      }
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
    await page.waitForSelector('.v2-ventana .fx-envio-motor', { timeout: 10000 });
    salida.caja = await page.evaluate(() => {
      const c = document.querySelector('.v2-ventana .fx-envio-motor');
      return {
        texto: c.textContent.replace(/\s+/g, ' ').trim(),
        prueba: !!c.querySelector('[data-enviar="prueba"]'),
        real: !!c.querySelector('[data-enviar="real"]'),
        real_apagado: c.querySelector('[data-enviar="real"]').disabled,
        intro: document.querySelector('.v2-ventana .fx-form > p').textContent.replace(/\s+/g, ' ').trim(),
      };
    });
    const error = () => page.evaluate(() => { const e = document.querySelector('.v2-ventana .v2-error[role="alert"]'); return e && !e.classList.contains('oculto') ? e.textContent.trim() : null; });

    // 1. Sin GI no se envía nada.
    await page.click('.v2-ventana [data-enviar="prueba"]');
    salida.sin_gi = await error();

    // 2. La prueba, con el GI escrito en minúscula.
    await page.fill('.v2-ventana input[name="gi"]', GI.toLowerCase());
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/enviar-correo'), { timeout: 60000 }),
      page.click('.v2-ventana [data-enviar="prueba"]'),
    ]);
    await page.waitForTimeout(500);
    salida.tras_la_prueba = { ventana: !!(await page.$('.v2-ventana .fx-form')), error: await error() };

    // 3. De verdad: pregunta antes, envía y cierra la ventana.
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/enviar-correo'), { timeout: 60000 }),
      page.click('.v2-ventana [data-enviar="real"]'),
    ]);
    await page.waitForFunction(() => !document.querySelector('.v2-ventana .fx-form'), null, { timeout: 30000 });
    salida.ficha = await page.evaluate(async ([BASE, t, FACTURA]) => {
      const l = await (await fetch(BASE + '/bandeja-glosas?vista=todas&q=' + FACTURA, { headers: { Authorization: 'Bearer ' + t } })).json();
      const id = l.items[0].id;
      const f = await (await fetch(BASE + '/bandeja-glosas/' + id, { headers: { Authorization: 'Bearer ' + t } })).json();
      return { workflow: f.caso.workflow_state, radicado: f.caso.radicado };
    }, [BASE, s.access_token, FACTURA]);
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def salida(motor_que_envia):
    return _guion_en_el_navegador(motor_que_envia, _GUION, "motor_envia.js", GI, FACTURA)


def _partes(datos: bytes):
    m = email.message_from_bytes(datos, policy=email.policy.default)
    adjunto = next((p.get_filename() for p in m.walk() if p.get_filename()), None)
    return m, adjunto


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [], salida


def test_la_ventana_ofrece_el_envio_del_motor(salida):
    caja = salida["caja"]
    assert caja["prueba"] and caja["real"] and not caja["real_apagado"]
    assert f"El motor lo puede enviar desde {USUARIO}" in caja["texto"]
    assert "No hace falta el paso 3" in caja["texto"]
    assert "el motor lo puede enviar con el PDF" in caja["intro"]


def test_sin_gi_no_se_envia(salida):
    assert salida["sin_gi"] and salida["sin_gi"].startswith("Escriba el GI")


def test_la_prueba_llega_solo_al_buzon_y_la_ventana_sigue(salida, servidor_de_correo):
    assert salida["envios"][0] == {"estado": 200, "prueba": "1", "tipo": "application/pdf"}
    assert salida["tras_la_prueba"] == {"ventana": True, "error": None}
    primero = servidor_de_correo.recibidos[0]
    assert primero["para"] == [USUARIO]
    m, adjunto = _partes(primero["datos"])
    assert m["Subject"] == "[PRUEBA] NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert adjunto == f"{FACTURA}.pdf"


def test_de_verdad_pregunta_envia_y_radica(salida, servidor_de_correo, motor_que_envia):
    assert len(salida["confirmaciones"]) == 1
    assert "Un correo enviado no se puede devolver" in salida["confirmaciones"][0]
    assert salida["envios"][1] == {"estado": 200, "prueba": "0", "tipo": "application/zip"}
    assert len(servidor_de_correo.recibidos) == 2
    segundo = servidor_de_correo.recibidos[1]
    assert segundo["para"] == PARA_FAMISANAR
    m, adjunto = _partes(segundo["datos"])
    assert m["Subject"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert adjunto == f"{FACTURA}.pdf"
    assert salida["ficha"] == {"workflow": "RADICADA_EN_EPS", "radicado": GI}
    carpeta = Path(motor_que_envia["entorno"]["CARPETA_DE_LOS_GI"]) / GI
    soportes = sorted(p.name for p in (carpeta / "SOPORTES").iterdir())
    assert len(soportes) == 3, soportes
    eml = next(p for p in (carpeta / "SOPORTES").iterdir() if p.suffix == ".eml")
    assert eml.read_bytes() == segundo["datos"], "lo que se guarda es lo que salió"
    assert (carpeta / f"{GI}.pdf").is_file()
