"""La pantalla «Radicar facturas»: los cuatro pasos y el paso 1, Revisar (04-11-2026).

Yesid, 04-11-2026 (RF-10): «Un solo flujo de 4 pasos. Recomiendo esto 100%», y
para el primero, «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el
porqué». Antes de eso: «no veo cambios ni realmente el camino que quiero plasmar
en la pagina».

Se prueba por el texto (el menú la abre, la página carga su archivo, los cuatro
pasos van en su orden) y en un navegador de verdad, con el motor de prueba: las
dos llamadas de la pantalla se contestan con datos inventados, sin tocar
ninguna carpeta del servidor.
"""

from __future__ import annotations

from pathlib import Path

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401

RAIZ = Path(__file__).resolve().parents[2]
V2_HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
PANTALLA = (RAIZ / "static" / "v2" / "v2-radicar-facturas.js").read_text(encoding="utf-8")


def test_el_menu_la_abre_debajo_de_radicacion_y_plazos():
    plazos = V2_HTML.index('href="#/plazos"')
    radicar = V2_HTML.index('href="#/radicar-facturas" data-pantalla="radicar-facturas"')
    assert plazos < radicar < V2_HTML.index('href="#/analizar"')
    assert ">Radicar facturas</span>" in V2_HTML


def test_la_pagina_carga_su_archivo():
    assert '<script src="/static/v2/v2-radicar-facturas.js"></script>' in V2_HTML
    assert "V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas'" in PANTALLA


def test_los_cuatro_pasos_en_su_orden():
    pasos = [
        PANTALLA.index(f"t: '{t}'") for t in ("Revisar", "Armar paquete", "Radicar", "Seguimiento")
    ]
    assert pasos == sorted(pasos)
    # RF-10: la ruta del paquete y el radicador a mano.
    assert "SIIFA\\\\RADICACION\\\\<ENTIDAD>\\\\<fecha>" in PANTALLA
    assert "la radica el radicador, a mano" in PANTALLA


def test_el_paso_2_arma_con_sus_rutas_y_tiene_el_piloto():
    """Fase 2 (04-11-2026): «Armar paquete» y el piloto con la factura falsa
    de COOSALUD (RF-04)."""
    for ruta in (
        "'/radicar-facturas/armar'",
        "'/radicar-facturas/armar/estado'",
        "'/radicar-facturas/armar/lista'",
        "'/radicar-facturas/piloto'",
    ):
        assert ruta in PANTALLA, ruta
    assert "Piloto con la factura falsa (COOSALUD)" in PANTALLA
    assert "window.confirm(" in PANTALLA  # se pregunta antes de armar


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const OPCIONES = {
  hay_informe: true, generado_en: '2026-11-04T15:41:00',
  entidades: [{ nombre: 'NUEVA EPS', facturas: 3, listas: 1 }],
  meses: [{ clave: '2026-11', texto: 'NOVIEMBRE 2026', facturas: 3, listas: 1 }],
};
const REVISAR = {
  hay_informe: true, generado_en: '2026-11-04T15:41:00', entidad: '', mes: '',
  totales: { facturas: 3, listas: 1, no_listas: 2, valor: 300000, valor_listas: 100000 },
  recortadas: 0,
  filas: [
    { factura: 'HUS910001', entidad: 'NUEVA EPS', mes: '2026-11', estado: 'LISTA', motivos: [],
      situacion: 'PENDIENTE', donde: 'En Y:, en la carpeta de Facturación de NOVIEMBRE 2026',
      valor: 100000, f_factura: '2026-10-30', dias_desde_factura: 2, codigos: 'HEV', falta_en_net22: '' },
    { factura: 'HUS910002', entidad: 'NUEVA EPS', mes: '2026-11', estado: 'NO LISTA',
      motivos: ['PASARON 45 DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por DE56 (más de 22 días hábiles)'],
      situacion: 'PENDIENTE', donde: 'En Y:, en la carpeta de Facturación de NOVIEMBRE 2026',
      valor: 200000, f_factura: '2026-09-01', dias_desde_factura: 45, codigos: 'HEV', falta_en_net22: '' },
    { factura: 'HUS910006', entidad: 'NUEVA EPS', mes: '2026-11', estado: 'NO LISTA',
      motivos: ['LE FALTA UN SOPORTE MÉDICO (está en «Con inconvenientes»)'],
      situacion: 'CON INCONVENIENTES', donde: 'En Y:, en «Con inconvenientes»',
      valor: null, f_factura: null, dias_desde_factura: null, codigos: '', falta_en_net22: '' },
  ],
};
(async () => {
  const nav = await chromium.launch();
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.route('**/radicar-facturas/opciones', (ruta) => ruta.fulfill({ json: OPCIONES }));
  await page.route('**/radicar-facturas/revisar**', (ruta) => ruta.fulfill({ json: REVISAR }));
  let armado = false;
  const LISTO = {
    estado: 'LISTO', avance: 'Listo en 3 s', resultado: {
      entidad: 'NUEVA EPS', mes: '2026-11', facturas: 1, armadas: 1, ya_estaban: 0, revisar: 0, sin_zip: 0,
      carpeta: 'D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\NUEVA EPS\\2026-11-04',
      lista: 'LISTA_PARA_RADICAR_NUEVA_EPS_2026-11-04.xlsx', mensaje: '' } };
  await page.route('**/radicar-facturas/armar/estado', (ruta) =>
    ruta.fulfill({ json: armado ? LISTO : { estado: 'LIBRE', avance: '' } }));
  await page.route('**/radicar-facturas/armar', (ruta) => {
    salida.pedido_armar = ruta.request().postDataJSON();
    armado = true;
    ruta.fulfill({ json: { estado: 'ARMANDO', avance: 'Armando 1 de 1: HUS910001…' } });
  });
  await page.route('**/radicar-facturas/piloto', (ruta) => ruta.fulfill({ json: {
    factura: 'HUS9999999', entidad: 'COOSALUD', estado: 'ARMADA', archivos: ['HUS9999999.pdf', 'HEV_900006037_HUS9999999.pdf'],
    carpeta: 'D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\PILOTO\\COOSALUD\\2026-11-04',
    lista: 'LISTA_PARA_RADICAR_COOSALUD_2026-11-04.xlsx' } }));
  page.on('dialog', (d) => { salida.pregunta = d.message(); d.accept(); });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  await page.goto(BASE + '/?festivo=off&p=rf#/inicio');
  await page.waitForSelector('#sidebar-nav a[data-pantalla="radicar-facturas"]', { timeout: 30000 });
  await page.click('#sidebar-nav a[data-pantalla="radicar-facturas"]');
  await page.waitForSelector('#rf-lista table', { timeout: 30000 });
  salida.url = page.url();
  salida.pasos = await page.$$eval('.rf-pasos .rd-paso .rf-paso-t', (xs) => xs.map((x) => x.textContent.trim()));
  salida.paso_actual = await page.$eval('.rf-pasos [aria-current="step"] .rf-paso-t', (x) => x.textContent.trim());
  salida.opciones_entidad = await page.$$eval('#rf-entidad option', (xs) => xs.map((x) => x.textContent.trim()));
  salida.estados = await page.$$eval('#rf-lista tbody tr td:nth-child(5)', (xs) => xs.map((x) => x.textContent.trim()));
  salida.motivos = await page.$$eval('#rf-lista tbody tr td:nth-child(6)', (xs) => xs.map((x) => x.textContent.trim()));
  salida.tarjetas = await page.$$eval('#rf-lista .stat-card-label', (xs) => xs.map((x) => x.textContent.trim()));
  await page.selectOption('#rf-ver', 'LISTA');
  salida.solo_listas = await page.$$eval('#rf-lista tbody tr', (xs) => xs.length);
  // Paso 2: sin entidad ni mes no hay botón de armar; con ellos, sí.
  salida.sin_elegir = await page.$('#rf-armar-btn') === null;
  await page.selectOption('#rf-entidad', 'NUEVA EPS');
  await page.waitForSelector('#rf-lista table');
  await page.selectOption('#rf-mes', '2026-11');
  await page.waitForSelector('#rf-armar-btn');
  salida.boton_armar = (await page.textContent('#rf-armar-btn')).trim();
  await page.click('#rf-armar-btn');
  await page.waitForSelector('#rf-lista-btn', { timeout: 15000 });
  salida.resultado = (await page.textContent('#rf-armado')).replace(/\s+/g, ' ').trim();
  await page.click('#rf-piloto-btn');
  await page.waitForFunction(() => /Piloto armado/.test(document.querySelector('#rf-armado').textContent), null, { timeout: 15000 });
  salida.piloto = (await page.textContent('#rf-armado')).replace(/\s+/g, ' ').trim();
  if (process.argv[4]) await page.screenshot({ path: process.argv[4], fullPage: true });
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); });
"""


def test_en_el_navegador_revisar_muestra_lista_y_no_lista_con_el_porque(motor_de_prueba):  # noqa: F811
    import os

    s = _guion_en_el_navegador(
        motor_de_prueba, _GUION, "radicar_facturas.js", os.environ.get("FOTO_RADICAR", "")
    )
    assert s["errores"] == [], s["errores"]
    assert s["url"].endswith("#/radicar-facturas")
    assert s["pasos"] == ["Revisar", "Armar paquete", "Radicar", "Seguimiento"]
    assert s["paso_actual"] == "Revisar"
    assert s["opciones_entidad"][1] == "NUEVA EPS · 3 (1 listas)"
    assert s["estados"] == ["LISTA", "NO LISTA", "NO LISTA"]
    assert s["motivos"][0] == "Completa y a tiempo"
    assert "DE56" in s["motivos"][1]
    assert s["motivos"][2].startswith("LE FALTA UN SOPORTE MÉDICO")
    assert s["tarjetas"] == ["Por radicar", "LISTAS", "NO LISTAS"]
    assert s["solo_listas"] == 1
    # Paso 2.
    assert s["sin_elegir"] is True
    assert s["boton_armar"] == "Armar el paquete de la factura LISTA de NUEVA EPS"
    assert "No se envía nada" in s["pregunta"]
    assert s["pedido_armar"] == {"entidad": "NUEVA EPS", "mes": "2026-11"}
    assert (
        "Quedó en D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\NUEVA EPS\\2026-11-04"
        in s["resultado"]
    )
    assert "Piloto armado: factura FALSA HUS9999999 de COOSALUD. No se radica." in s["piloto"]
