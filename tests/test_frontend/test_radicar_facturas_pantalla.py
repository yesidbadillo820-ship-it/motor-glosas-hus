"""La pantalla «Radicar facturas»: los cuatro pasos, y los pasos 1, 2 y 3 (04-11-2026).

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
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
PANTALLA = (RAIZ / "static" / "v2" / "v2-radicar-facturas.js").read_text(encoding="utf-8")


def test_el_menu_la_abre_en_facturas_nuevas():
    """09-11-2026 (PN-26): el menú va por etapas. «Radicar facturas nuevas» va en
    «5 · Facturas nuevas», después de la pre-auditoría, y el nombre dice que no
    son las respuestas a glosas («Radicar respuestas…», en «3 · Enviar»)."""
    menu = V2_BASE[V2_BASE.index("var MENU = [") :]
    menu = menu[: menu.index("];")]
    # 11-11-2026 (RF-14): `sinConsulta`, porque el rol de consulta no la puede usar.
    assert (
        "{ id: 'radicar-facturas', g: 'facturas', t: 'Radicar facturas nuevas', ico: 'enviar', todos: true, sinConsulta: true, propia: true, prueba: true }"
        in menu
    )
    assert menu.index("id: 'preauditoria'") < menu.index("id: 'radicar-facturas'")


def test_la_pagina_carga_su_archivo():
    assert '<script src="/static/v2/v2-radicar-facturas.js"></script>' in V2_HTML
    assert "V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas nuevas'" in PANTALLA
    assert "'Radicar facturas nuevas'," in PANTALLA  # el título de arriba de la pantalla


def test_los_cuatro_pasos_en_su_orden():
    pasos = [
        PANTALLA.index(f"t: '{t}'") for t in ("Revisar", "Armar paquete", "Radicar", "Seguimiento")
    ]
    assert pasos == sorted(pasos)
    # RF-10: la ruta del paquete y el radicador a mano. La carpeta es, desde el
    # 17-11-2026, la que Yesid escribió en la tarjeta del paso 2.
    assert "PRUEBAS PILOTOS\\\\RADICACION';" in PANTALLA
    assert "'\\\\<ENTIDAD>\\\\<fecha>. '" in PANTALLA
    assert "El radicador radica a mano" in PANTALLA


def test_el_paso_2_arma_con_sus_rutas_y_tiene_el_piloto():
    """Fase 2 (04-11-2026): «Armar paquete» y el piloto con la factura falsa
    (RF-04). Desde el 17-11-2026, los pilotos de todas las entidades."""
    for ruta in (
        "'/radicar-facturas/armar'",
        "'/radicar-facturas/armar/estado'",
        # 11-11-2026: la lista se baja por entidad.
        "'/radicar-facturas/armar/lista?entidad='",
        "'/radicar-facturas/piloto'",
    ):
        assert ruta in PANTALLA, ruta
    assert "Pilotos con las facturas falsas de todas las entidades" in PANTALLA
    assert "Piloto con la factura falsa (COOSALUD)" not in PANTALLA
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
  await page.route('**/radicar-facturas/opciones**', (ruta) => ruta.fulfill({ json: OPCIONES }));
  // 11-11-2026: «Ver» lo filtra el motor (antes, la pantalla, sobre lo ya recortado).
  await page.route('**/radicar-facturas/revisar**', (ruta) => {
    const ver = new URL(ruta.request().url()).searchParams.get('ver') || '';
    ruta.fulfill({ json: Object.assign({}, REVISAR, { filas: REVISAR.filas.filter((f) => !ver || f.estado === ver) }) });
  });
  let armado = false;
  const LISTO = {
    estado: 'LISTO', avance: 'Listo en 3 s', resultado: {
      entidad: 'NUEVA EPS', mes: '2026-11', facturas: 1, armadas: 1, ya_estaban: 0, revisar: 0, sin_zip: 0,
      carpeta: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\NUEVA EPS\\2026-11-04',
      lista: 'LISTA_PARA_RADICAR_NUEVA_EPS_2026-11-04.xlsx', mensaje: '' } };
  await page.route('**/radicar-facturas/armar/estado', (ruta) =>
    ruta.fulfill({ json: armado ? LISTO : { estado: 'LIBRE', avance: '' } }));
  await page.route('**/radicar-facturas/armar', (ruta) => {
    salida.pedido_armar = ruta.request().postDataJSON();
    armado = true;
    ruta.fulfill({ json: { estado: 'ARMANDO', avance: 'Armando 1 de 1: HUS910001…' } });
  });
  await page.route('**/radicar-facturas/piloto', (ruta) => ruta.fulfill({ json: {
    pilotos: 145, entidades: 145, carpeta: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION', fecha: '2026-11-04',
    para_revisar: 0, fallidas: [],
    ejemplo: { entidad: 'COOSALUD', factura: 'HUS9912345', estado: 'ARMADA',
      archivos: ['HUS9912345.pdf', 'HEV_900006037_HUS9912345.pdf'],
      carpeta: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\COOSALUD\\2026-11-04' } } }));
  // La primera pregunta es la de armar; la segunda, la de los pilotos.
  page.on('dialog', (d) => {
    (salida.preguntas = salida.preguntas || []).push(d.message());
    salida.pregunta = salida.preguntas[0];
    d.accept();
  });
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
  salida.estados = await page.$$eval('#rf-lista tbody tr td:nth-child(6)', (xs) => xs.map((x) => x.textContent.trim()));
  salida.motivos = await page.$$eval('#rf-lista tbody tr td:nth-child(7)', (xs) => xs.map((x) => x.textContent.trim()));
  salida.tarjetas = await page.$$eval('#rf-lista .stat-card-label', (xs) => xs.map((x) => x.textContent.trim()));
  await page.selectOption('#rf-ver', 'LISTA');
  await page.waitForFunction(() => document.querySelectorAll('#rf-lista tbody tr').length === 1, null, { timeout: 15000 });
  salida.solo_listas = await page.$$eval('#rf-lista tbody tr', (xs) => xs.length);
  await page.selectOption('#rf-ver', '');
  await page.waitForFunction(() => document.querySelectorAll('#rf-lista tbody tr').length === 3, null, { timeout: 15000 });
  // Paso 2: sin entidad ni mes no hay botón de armar; con ellos, sí.
  salida.sin_elegir = await page.$('#rf-armar-btn') === null;
  await page.selectOption('#rf-entidad', 'NUEVA EPS');
  await page.waitForSelector('#rf-lista table');
  await page.selectOption('#rf-mes', '2026-11');
  // El botón sale primero apagado, con «Revisando las facturas de…», y cambia
  // cuando llega la respuesta: se espera a que esté prendido antes de leerlo
  // (17-11-2026: con la máquina ocupada, la prueba lo leía antes de tiempo).
  await page.waitForSelector('#rf-armar-btn:not([disabled])', { timeout: 15000 });
  salida.boton_armar = (await page.textContent('#rf-armar-btn')).trim();
  await page.click('#rf-armar-btn');
  await page.waitForSelector('#rf-lista-btn', { timeout: 15000 });
  salida.resultado = (await page.textContent('#rf-armado')).replace(/\s+/g, ' ').trim();
  await page.click('#rf-piloto-btn');
  await page.waitForFunction(() => /Pilotos armados/.test(document.querySelector('#rf-armado').textContent), null, { timeout: 15000 });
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
    assert s["opciones_entidad"][1] == "NUEVA EPS · 3 (1 lista por armar)"
    assert s["estados"] == ["LISTA", "NO LISTA", "NO LISTA"]
    assert s["motivos"][0] == "Completa y a tiempo"
    assert "DE56" in s["motivos"][1]
    assert s["motivos"][2].startswith("LE FALTA UN SOPORTE MÉDICO")
    assert s["tarjetas"] == [
        "Por radicar",
        "LISTAS por armar",
        "Ya armadas o radicadas",
        "NO LISTAS",
    ]
    assert s["solo_listas"] == 1
    # Paso 2.
    assert s["sin_elegir"] is True
    assert s["boton_armar"] == "Armar el paquete de la factura LISTA de NUEVA EPS"
    assert "No se envía nada" in s["pregunta"]
    assert s["pedido_armar"] == {"entidad": "NUEVA EPS", "mes": "2026-11"}
    assert (
        "Quedó en D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\NUEVA EPS\\2026-11-04"
        in s["resultado"]
    )
    # 17-11-2026: los pilotos son de todas las entidades, y antes se pregunta.
    assert (
        "Pilotos armados: 145 facturas FALSAS, una por entidad. Ninguna se radica." in s["piloto"]
    )
    assert "la de COOSALUD es la HUS9912345, con 2 archivos" in s["piloto"]
    assert "sale con la etiqueta PILOTO" in s["piloto"]
    assert "¿Armar los pilotos de" in s["preguntas"][1]
    assert "ninguna se radica" in s["preguntas"][1]


def test_el_paso_3_marca_con_sus_rutas_y_sin_claves():
    """Fase 3 (04-11-2026): el radicador marca lo que ya subió (RF-10, RF-12)."""
    for ruta in (
        "'/radicar-facturas/radicar?entidad='",
        "'/radicar-facturas/radicadas'",
        "'/radicar-facturas/radicadas/' + f.marca.id + '/quitar'",
    ):
        assert ruta in PANTALLA, ruta
    # El enlace del portal se abre aparte y sin darle acceso a esta página.
    assert 'target="_blank" rel="noopener noreferrer"' in PANTALLA
    assert "V2.enlaceSeguro(c.link)" in PANTALLA
    assert "El usuario y la clave no salen en esta pantalla" in PANTALLA


_GUION_PASO_3 = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [], pedidos: [] };
const OPCIONES = {
  hay_informe: true, generado_en: '2026-11-05T08:00:00',
  entidades: [{ nombre: 'COOSALUD', facturas: 1, listas: 1 }],
  meses: [{ clave: '2026-11', texto: 'NOVIEMBRE 2026', facturas: 1, listas: 1 }],
};
const REVISAR = {
  hay_informe: true, generado_en: '2026-11-05T08:00:00', entidad: '', mes: '',
  totales: { facturas: 1, listas: 1, no_listas: 0, valor: 100000, valor_listas: 100000 }, recortadas: 0,
  filas: [{ factura: 'HUS910001', entidad: 'COOSALUD', mes: '2026-11', estado: 'LISTA', motivos: [],
    situacion: 'PENDIENTE', donde: 'En Y:, en la carpeta de Facturación de NOVIEMBRE 2026', valor: 100000,
    f_factura: '2026-10-30', dias_desde_factura: 2, codigos: 'HEV', falta_en_net22: '' }],
};
const CANAL = { ficha: 'COOSALUD ENTIDAD PROMOTORA DE SALUD S.A.', link: 'https://vco.ctamedicas.com/app/radicaciones',
  correo: 'radicacion@coosalud.com\notro@coosalud.com', telefono: '6076000000', contacto: 'Mesa de radicación', estado: 'OPERATIVA' };
const MARCA = { id: 7, fecha_radicacion: '2026-11-04', radicado: 'RAD-55', observacion: 'por el portal',
  marcada_por: 'radicador@hus.gov.co', marcada_en: '2026-11-04T10:00:00' };
function vista(marcada) {
  const filas = [
    { factura: 'HUS910001', valor: 100000, f_factura: '2026-10-30', armado: '2026-11-04', paquete: '2026-11-04\\HUS910001',
      estado_paquete: 'REVISAR', n_archivos: 6, revisar: ['REVISAR: HUS910001.pdf viene en el ZIP de net22 y en Y: con distinto contenido'],
      situacion: marcada ? 'RADICADA SEGÚN EL RADICADOR' : 'POR RADICAR',
      marca: marcada ? Object.assign({}, MARCA, { id: 8, radicado: 'RAD-1' }) : null,
      informe: { estado: 'POR RADICAR', por_que: '', f_radicacion: null } },
    { factura: 'HUS910002', valor: 50000, f_factura: '2026-10-29', armado: '2026-11-03', paquete: '2026-11-03\\HUS910002',
      estado_paquete: 'ARMADA', n_archivos: 5, revisar: [], situacion: 'RADICADA SEGÚN EL RADICADOR', marca: MARCA,
      informe: { estado: 'POR RADICAR', por_que: '', f_radicacion: null } },
    { factura: 'HUS910003', valor: 70000, f_factura: '2026-10-28', armado: '2026-11-03', paquete: '2026-11-03\\HUS910003',
      estado_paquete: 'ARMADA', n_archivos: 5, revisar: [], situacion: 'RADICADA Y CONFIRMADA',
      marca: Object.assign({}, MARCA, { id: 9 }),
      informe: { estado: 'RADICADA', por_que: 'el DGH tiene la fecha de radicación', f_radicacion: '2026-11-04' } },
  ];
  return { entidad: 'COOSALUD', carpeta: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\COOSALUD', canal: CANAL,
    hay_informe: true, informe_generado_en: '2026-11-05T08:00:00', informe_confirma: true,
    totales: { paquetes: 3, por_radicar: marcada ? 0 : 1, marcadas: marcada ? 2 : 1, confirmadas: 1, solo_informe: 0,
      valor_por_radicar: marcada ? 0 : 100000 },
    filas: marcada ? [filas[1], filas[0], filas[2]] : filas, recortadas: 0 };
}
(async () => {
  const nav = await chromium.launch();
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  page.on('dialog', (d) => { salida.dialogo_nativo = d.message(); d.dismiss(); });
  let marcada = false;
  async function rutas(pg) {
    await pg.route('**/radicar-facturas/opciones**', (ruta) => ruta.fulfill({ json: OPCIONES }));
    await pg.route('**/radicar-facturas/revisar**', (ruta) => ruta.fulfill({ json: REVISAR }));
    await pg.route('**/radicar-facturas/armar/estado', (ruta) => ruta.fulfill({ json: { estado: 'LIBRE', avance: '' } }));
    await pg.route((u) => u.pathname === '/radicar-facturas/radicar', (ruta) => {
      salida.pedidos.push(ruta.request().url().split('?')[1]);
      ruta.fulfill({ json: vista(marcada) });
    });
    await pg.route((u) => u.pathname === '/radicar-facturas/radicadas', (ruta) => {
      salida.pedido_marcar = ruta.request().postDataJSON();
      marcada = true;
      ruta.fulfill({ json: { marcadas: ['HUS910001'], ya_estaban: [], rechazadas: [] } });
    });
    await pg.route((u) => /^\/radicar-facturas\/radicadas\/\d+\/quitar$/.test(u.pathname), (ruta) => {
      salida.pedido_quitar = { url: new URL(ruta.request().url()).pathname, cuerpo: ruta.request().postDataJSON() };
      ruta.fulfill({ json: { id: 7, factura: 'HUS910002', quitada: true } });
    });
  }
  async function entrar(pg) {
    await pg.goto(BASE + '/?festivo=off');
    await pg.evaluate(([t, n, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
    }, [s.access_token, s.nombre, s.rol]);
    await pg.goto(BASE + '/?festivo=off&p=rf3#/radicar-facturas');
  }
  await rutas(page);
  await entrar(page);
  await page.waitForSelector('#rf-lista table', { timeout: 30000 });
  salida.sin_entidad = (await page.textContent('#rf-radicar')).trim();
  salida.paso3_activo = await page.$$eval('.rf-pasos .rd-paso', (xs) => xs.map((x) => x.classList.contains('rd-azul')));
  await page.selectOption('#rf-entidad', 'COOSALUD');
  await page.waitForSelector('#rf-radicar table', { timeout: 15000 });
  salida.canal = (await page.textContent('#rf-radicar .rf-canal h3')).trim();
  salida.enlace = await page.$eval('#rf-radicar .rf-canal a', (a) => ({ href: a.href, target: a.target, rel: a.rel }));
  salida.canal_texto = (await page.textContent('#rf-radicar .rf-canal')).replace(/\s+/g, ' ').trim();
  salida.tarjetas = await page.$$eval('#rf-radicar .stat-card-label', (xs) => xs.map((x) => x.textContent.trim()));
  salida.estados = await page.$$eval('#rf-radicar tbody tr td:nth-child(6)', (xs) => xs.map((x) => x.textContent.trim()));
  salida.casillas = await page.$$eval('#rf-radicar input.rf-elegir', (xs) => xs.map((x) => x.value));
  salida.radicacion = await page.$$eval('#rf-radicar tbody tr td:nth-child(7)', (xs) => xs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  salida.boton_antes = { texto: (await page.textContent('#rf-marcar-btn')).trim(), apagado: await page.$eval('#rf-marcar-btn', (b) => b.disabled) };
  await page.check('#rf-radicar input.rf-elegir[value="HUS910001"]');
  salida.boton_despues = { texto: (await page.textContent('#rf-marcar-btn')).trim(), apagado: await page.$eval('#rf-marcar-btn', (b) => b.disabled) };
  salida.elegidas = (await page.textContent('#rf-elegidas')).trim();
  if (process.argv[4]) await page.screenshot({ path: process.argv[4], fullPage: true });
  await page.click('#rf-marcar-btn');
  await page.waitForSelector('.v2-ventana form', { timeout: 10000 });
  salida.ventana = (await page.textContent('.v2-ventana')).replace(/\s+/g, ' ').trim();
  salida.fecha_max = await page.$eval('.v2-ventana input[name="fecha"]', (x) => [x.value, x.max]);
  await page.fill('.v2-ventana input[name="radicado"]', 'RAD-1');
  await page.fill('.v2-ventana textarea[name="obs"]', 'por el portal VCO');
  await page.click('.v2-ventana button[type="submit"]');
  await page.waitForFunction(() => /Marcadas como radicadas: 1/.test(document.querySelector('#rf-marcado').textContent), null, { timeout: 10000 });
  await page.waitForFunction(() => !document.querySelector('#rf-marcar-btn'), null, { timeout: 10000 });
  salida.resultado = (await page.textContent('#rf-marcado')).replace(/\s+/g, ' ').trim();
  salida.estados_despues = await page.$$eval('#rf-radicar tbody tr td:nth-child(6)', (xs) => xs.map((x) => x.textContent.trim()));
  await page.click('#rf-radicar [data-quitar="0"]');
  await page.waitForSelector('.v2-ventana form', { timeout: 10000 });
  salida.ventana_quitar = (await page.textContent('.v2-ventana h2')).trim();
  await page.fill('.v2-ventana input[name="motivo"]', 'Se marcó la que no era');
  await page.click('.v2-ventana button[type="submit"]');
  await page.waitForFunction(() => !document.querySelector('.v2-ventana'), null, { timeout: 10000 });
  if (process.argv[5]) {
    // En el celular, desde el arranque: el paso 3 con lo ya marcado.
    const cel = await nav.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    const p2 = await cel.newPage();
    p2.on('pageerror', (e) => salida.errores.push('celular: ' + String(e.message)));
    await rutas(p2);
    await entrar(p2);
    await p2.waitForSelector('#rf-lista table', { timeout: 30000 });
    await p2.selectOption('#rf-entidad', 'COOSALUD');
    await p2.waitForSelector('#rf-radicar table', { timeout: 15000 });
    salida.celular_desborde = await p2.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    await (await p2.$('#rf-radicar')).screenshot({ path: process.argv[5] });
  }
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); });
"""


def test_en_el_navegador_el_paso_3_marca_y_quita(motor_de_prueba):  # noqa: F811
    import os

    fotos = os.environ.get("FOTO_RADICAR_PASO3", "")
    s = _guion_en_el_navegador(
        motor_de_prueba,
        _GUION_PASO_3,
        "radicar_facturas_paso3.js",
        *([fotos + "_ancho.png", fotos + "_celular.png"] if fotos else []),
    )
    assert s["errores"] == [], s["errores"]
    assert s["paso3_activo"] == [True, True, True, False]
    assert s["sin_entidad"].startswith("Escoja una entidad en el paso 1")
    assert s["pedidos"][0] == "entidad=COOSALUD"
    assert s["canal"] == "Por dónde se radica ante COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
    assert s["enlace"] == {
        "href": "https://vco.ctamedicas.com/app/radicaciones",
        "target": "_blank",
        "rel": "noopener noreferrer",
    }
    assert "Operativa: tiene portal de radicación" in s["canal_texto"]
    assert "El usuario y la clave no salen en esta pantalla" in s["canal_texto"]
    assert s["tarjetas"] == ["Por radicar", "Según el radicador", "Confirmadas"]
    assert s["estados"] == [
        "Por radicar",
        "Radicada según el radicador",
        "Radicada y confirmada",
    ]
    # Solo la que falta por radicar se puede elegir.
    assert s["casillas"] == ["HUS910001"]
    assert "04/11/2026 · N° RAD-55" in s["radicacion"][1]
    assert "todavía no la ve radicada" in s["radicacion"][1]
    assert (
        "El informe de Y: la ve radicada: el DGH tiene la fecha de radicación" in s["radicacion"][2]
    )
    assert s["boton_antes"] == {"texto": "Marcar como radicadas las elegidas", "apagado": True}
    assert s["boton_despues"] == {
        "texto": "Marcar como radicada la factura elegida",
        "apagado": False,
    }
    assert s["elegidas"] == "1 elegida de 1 por radicar."
    if "celular_desborde" in s:
        assert s["celular_desborde"] <= 0, s["celular_desborde"]
    # La ventana es la pregunta: no hay diálogo del navegador.
    assert "dialogo_nativo" not in s
    assert "Solo queda en el motor: no envía nada" in s["ventana"]
    assert s["fecha_max"][0] == s["fecha_max"][1]  # hoy, y no deja una fecha de mañana
    assert s["pedido_marcar"] == {
        "entidad": "COOSALUD",
        "facturas": ["HUS910001"],
        "fecha_radicacion": s["fecha_max"][0],
        "radicado": "RAD-1",
        "observacion": "por el portal VCO",
    }
    assert "Marcadas como radicadas: 1. HUS910001." in s["resultado"]
    assert s["estados_despues"][:2] == [
        "Radicada según el radicador",
        "Radicada según el radicador",
    ]
    assert s["ventana_quitar"] == "Quitar la marca de HUS910002"
    assert s["pedido_quitar"] == {
        "url": "/radicar-facturas/radicadas/7/quitar",
        "cuerpo": {"motivo": "Se marcó la que no era"},
    }
