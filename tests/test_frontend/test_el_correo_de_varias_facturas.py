"""Un solo correo con las facturas del GI, en la pantalla (PN-87, 26-11-2026).

Yesid, 26-11-2026: «cuando son de la misma entidad y las respondo el mismo dia les coloco
el mismo GI para no tener que estar sacando GI a lo loco». Y luego: «haga las dos
mejoras».

En «Radicar respuestas por entidad», con el motor de prueba apuntando a un servidor de
correo falso (`tests/correo_falso.py`, nada sale del equipo):

1. al abrir FAMISANAR, la caja del correo trae escrito el GI con que el gestor ya radicó
   hoy otra factura de FAMISANAR, y dice de cuál;
2. «Enviar una prueba al buzón» manda UN correo, solo al buzón, con un PDF por factura;
3. «Enviar a FAMISANAR (2 facturas)» pregunta antes, manda UN correo a las cuatro
   direcciones de la plantilla, deja las dos facturas radicadas con el GI y vuelve a abrir
   la entidad, ya sin facturas por enviar.

Las glosas son inventadas, sin paciente de verdad (`navegador/motor_de_la_bandeja.py`,
`BANDEJA_PAQUETE_FAMISANAR`).
"""

from __future__ import annotations

import email
import email.policy

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from tests.correo_falso import CLAVE, USUARIO, ServidorDeCorreoFalso

GI_DE_HOY = "GI-33-5802-2026"
YA_RADICADA = "HUS0000960009"
FACTURAS = ["HUS0000960001", "HUS0000960002"]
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
def motor_del_paquete(tmp_path_factory, servidor_de_correo):
    carpetas = tmp_path_factory.mktemp("carpetas_gi")
    yield from arrancar_el_motor_de_la_bandeja(
        tmp_path_factory,
        BANDEJA_PAQUETE_FAMISANAR="1",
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
      if (q.url().includes('/entidades/enviar-correo')) {
        salida.envios.push({ estado: q.status(), prueba: q.headers()['x-correo-prueba'] || null, tipo: q.headers()['content-type'] || '' });
      }
    });
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
    }, [s.access_token, s.nombre, s.rol]);
    await page.goto(BASE + '/?festivo=off&p=1#/radicar-entidades');
    await page.waitForSelector('#rd-entidades [data-entidad]', { timeout: 30000 });
    const fila = await page.evaluate(() => {
      const filas = Array.from(document.querySelectorAll('#rd-entidades tbody tr'));
      return filas.findIndex((f) => f.cells[0].textContent.trim().toUpperCase().indexOf('FAMISANAR') === 0);
    });
    if (fila < 0) throw new Error('FAMISANAR no salió en la lista de entidades');
    await page.click('#rd-entidades tbody tr:nth-child(' + (fila + 1) + ') [data-entidad]');
    await page.waitForSelector('.rd-envio-motor', { timeout: 30000 });
    const caja = () => page.evaluate(() => {
      const c = document.querySelector('.rd-envio-motor');
      const real = c && c.querySelector('[data-enviar="real"]');
      return {
        texto: c ? c.textContent.replace(/\s+/g, ' ').trim() : '',
        prueba: !!(c && c.querySelector('[data-enviar="prueba"]')),
        real: real ? real.textContent.trim() : null,
        real_apagado: real ? real.disabled : null,
        gi: document.querySelector('#rd-correo-gi').value,
        hoy: ((document.querySelector('.rd-gi-hoy') || {}).textContent || '').replace(/\s+/g, ' ').trim(),
        asunto: document.querySelector('#rd-correo-asunto').textContent,
        correo: document.querySelector('#rd-correo-texto').textContent,
      };
    });
    salida.caja = await caja();
    const error = () => page.evaluate(() => { const e = document.querySelector('#rd-correo-error'); return e && !e.classList.contains('oculto') ? e.textContent.trim() : null; });

    // 1. La prueba al buzón.
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/entidades/enviar-correo'), { timeout: 60000 }),
      page.click('.rd-envio-motor [data-enviar="prueba"]'),
    ]);
    await page.waitForTimeout(500);
    salida.tras_la_prueba = { error: await error() };

    // 2. De verdad: pregunta antes, envía y vuelve a abrir la entidad.
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/entidades/enviar-correo'), { timeout: 60000 }),
      page.click('.rd-envio-motor [data-enviar="real"]'),
    ]);
    await page.waitForFunction(() => {
      const b = document.querySelector('.rd-envio-motor [data-enviar="real"]');
      return b && /\(0 facturas\)/.test(b.textContent);
    }, null, { timeout: 30000 });
    salida.despues = await caja();
    salida.glosas = await page.evaluate(async ([BASE, t]) => {
      const l = await (await fetch(BASE + '/bandeja-glosas?vista=todas&q=HUS000096000', { headers: { Authorization: 'Bearer ' + t } })).json();
      const filas = [];
      for (const it of l.items) {
        const f = await (await fetch(BASE + '/bandeja-glosas/' + it.id, { headers: { Authorization: 'Bearer ' + t } })).json();
        filas.push({ factura: f.caso.factura, workflow: f.caso.workflow_state, radicado: f.caso.radicado });
      }
      return filas;
    }, [BASE, s.access_token]);
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def salida(motor_del_paquete):
    return _guion_en_el_navegador(motor_del_paquete, _GUION, "correo_de_varias.js")


def _adjuntos(datos: bytes) -> list[str]:
    m = email.message_from_bytes(datos, policy=email.policy.default)
    return [p.get_filename() for p in m.walk() if p.get_filename()]


def _asunto(datos: bytes) -> str:
    return email.message_from_bytes(datos, policy=email.policy.default)["Subject"]


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [], salida


def test_la_caja_trae_el_gi_de_hoy_y_los_botones(salida):
    caja = salida["caja"]
    assert caja["gi"] == GI_DE_HOY
    assert YA_RADICADA in caja["hoy"] and "Si este correo va con otro, cámbielo" in caja["hoy"]
    assert caja["prueba"] and caja["real"] == "Enviar a FAMISANAR (2 facturas)"
    assert not caja["real_apagado"]
    assert f"El motor lo puede enviar desde {USUARIO}" in caja["texto"]
    assert caja["asunto"].endswith(GI_DE_HOY)
    # La ya radicada no vuelve al paquete: el correo nombra las dos que faltan.
    assert all(f in caja["correo"] for f in FACTURAS) and YA_RADICADA not in caja["correo"]


def test_la_prueba_va_al_buzon_en_un_solo_correo(salida, servidor_de_correo):
    assert salida["envios"][0] == {"estado": 200, "prueba": "1", "tipo": "application/pdf"}
    assert salida["tras_la_prueba"] == {"error": None}
    primero = servidor_de_correo.recibidos[0]
    assert primero["para"] == [USUARIO]
    assert (
        _asunto(primero["datos"])
        == "[PRUEBA] NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI_DE_HOY
    )
    assert sorted(_adjuntos(primero["datos"])) == [f"{f}.pdf" for f in FACTURAS]


def test_de_verdad_pregunta_envia_un_correo_y_radica_las_dos(salida, servidor_de_correo):
    assert len(salida["confirmaciones"]) == 1
    confirmacion = salida["confirmaciones"][0]
    assert "UN correo" in confirmacion and "Un correo enviado no se puede devolver" in confirmacion
    assert all(f"{f}.pdf" in confirmacion for f in FACTURAS)
    assert salida["envios"][1] == {"estado": 200, "prueba": "0", "tipo": "application/zip"}
    assert len(servidor_de_correo.recibidos) == 2, "un correo de prueba y uno de verdad"
    segundo = servidor_de_correo.recibidos[1]
    assert segundo["para"] == PARA_FAMISANAR
    assert sorted(_adjuntos(segundo["datos"])) == [f"{f}.pdf" for f in FACTURAS]
    radicadas = {g["factura"]: g for g in salida["glosas"]}
    for f in FACTURAS:
        assert (radicadas[f]["workflow"], radicadas[f]["radicado"]) == (
            "RADICADA_EN_EPS",
            GI_DE_HOY,
        )
    # La entidad se volvió a abrir: no queda nada por enviar.
    assert salida["despues"]["real_apagado"] is True
