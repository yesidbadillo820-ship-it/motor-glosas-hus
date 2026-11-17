"""Lo que salió en la prueba y error de «Radicar facturas nuevas» (10-11-2026):
la pantalla (`static/v2/v2-radicar-facturas.js`).

Yesid, 11-11-2026: «Sigue con todos los arreglos». Se prueba por el texto (lo
que la pantalla y el motor tienen que decir igual) y en un navegador de
verdad, con el motor de prueba: las rutas de la pantalla se contestan con datos
inventados, sin tocar ninguna carpeta del servidor.
"""

from __future__ import annotations

import re
from pathlib import Path

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401

from app.services import armar_paquete, radicar_marcas
from app.services import radicar_facturas as rf

RAIZ = Path(__file__).resolve().parents[2]
PANTALLA = (RAIZ / "static" / "v2" / "v2-radicar-facturas.js").read_text(encoding="utf-8")
ESTILOS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
GUIA = (RAIZ / "docs" / "GUIA_DE_USO_MOTOR_DE_GLOSAS.md").read_text(encoding="utf-8")


def _texto_js(nombre: str) -> str:
    """El texto de `var nombre = '…' + '…';` de la pantalla, ya junto."""
    m = re.search(rf"var {nombre} =(.*?);\n", PANTALLA, re.S)
    assert m, nombre
    return "".join(re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1))).replace("\\\\", "\\")


def test_la_pantalla_y_el_excel_dicen_lo_mismo_de_que_es_lista():
    """El menor de la prueba: «Completa y a tiempo» no decía qué miró el motor."""
    assert _texto_js("QUE_ES_LISTA") == rf.QUE_ES_LISTA
    assert "No mira los soportes médicos" not in rf.QUE_ES_LISTA  # lo dice con «El motor no mira…»
    assert "El motor no mira los soportes médicos ni lo que pide cada entidad." in rf.QUE_ES_LISTA


def test_la_pantalla_y_el_motor_tienen_los_mismos_numeros_y_nombres():
    # Lo que se marca de una vez: la pantalla parte en tandas de ese tamaño.
    assert re.search(r"var TANDA = (\d+);", PANTALLA).group(1) == str(radicar_marcas.TOPE_POR_MARCA)
    # Lo que se puede pedir en «Ver».
    ver = re.search(r"var VER = \[(.*?)\n  \];", PANTALLA, re.S).group(1)
    assert set(re.findall(r"\['([^']*)',", ver)) == set(rf.VER)
    # La carpeta de los paquetes, por si el motor no dice otra (hasta el
    # 17-11-2026 era la de RF-10, y la variable se llamaba CARPETA_RF10).
    assert _texto_js("CARPETA_PAQUETES") == armar_paquete.RUTA_DEFECTO


def test_cada_excel_baja_con_el_nombre_que_le_pone_el_motor():
    """Antes la lista bajaba siempre como «LISTA_PARA_RADICAR.xlsx», fuera de
    la entidad que fuera."""
    assert "V2.bajar(r.blob, r.nombre || 'LISTA_PARA_RADICAR.xlsx')" in PANTALLA
    assert "V2.bajar(r.blob, r.nombre || 'POR_RADICAR.xlsx')" in PANTALLA
    assert "V2.bajar(r.blob, 'LISTA_PARA_RADICAR.xlsx')" not in PANTALLA
    assert "'/radicar-facturas/revisar/excel'" in PANTALLA


def test_los_estilos_del_aviso_usan_los_colores_del_sistema():
    regla = ESTILOS[ESTILOS.index(".rf-aviso {") :][:260]
    for variable in ("--st-ambar-fondo", "--st-ambar)", "--st-ambar-borde"):
        assert variable in regla, variable
    assert ".rf-casilla" in ESTILOS and ".rf-leyenda" in ESTILOS


def test_la_guia_dice_quien_la_ve_y_lo_nuevo():
    capitulo = GUIA[GUIA.index("### 3.4 Radicar facturas nuevas") :]
    capitulo = capitulo[: capitulo.index("### 3.5 ")]
    assert "**Quién la ve:** gestor, coordinación y administración" in capitulo
    assert "todos los roles" not in capitulo
    for frase in (
        "ARMADA",
        "RADICADA SEGÚN EL RADICADOR",
        "Bajar a Excel",
        "Buscar una factura por su número",
        "_MOTOR_NO_SUBIR",
        "Volver a armar",
    ):
        assert frase in capitulo, frase


# Cada guion termina con `process.exit(0)` cuando falla: con el navegador
# abierto node no se cierra solo, y la prueba tardaría 15 minutos en decirlo.
_COMUN = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const COO = 'COOSALUD ENTIDAD PROMOTORA DE SALUD S.A.';
const limpio = (t) => (t || '').replace(/\s+/g, ' ').trim();
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
async function sesion() {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  return r.json();
}
async function entrar(page, s, rol, destino) {
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, ro]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', ro);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, rol || s.rol]);
  await page.goto(BASE + '/?festivo=off&p=rfa' + Date.now() + (destino || '#/radicar-facturas'));
}
"""

_GUION_PASOS_1_Y_2 = (
    _COMUN
    + r"""
const FILAS = [
  { factura: 'HUS950001', entidad: COO, mes: '2026-11', estado: 'LISTA', motivos: [], situacion: 'PENDIENTE', donde: 'En Y:', valor: 100000,
    f_factura: '2026-11-03', dias_desde_factura: 5, codigos: 'HEV', falta_en_net22: '', grupo: 'lista', armado: null, marca_fecha: null, marca_radicado: '' },
  { factura: 'HUS950002', entidad: COO, mes: '2026-11', estado: 'LISTA', motivos: [], situacion: 'PENDIENTE', donde: 'En Y:', valor: 200000,
    f_factura: '2026-11-04', dias_desde_factura: 4, codigos: 'HEV', falta_en_net22: '', grupo: 'armada', armado: '2026-11-06', marca_fecha: null, marca_radicado: '' },
  { factura: 'HUS950003', entidad: COO, mes: '2026-11', estado: 'LISTA', motivos: [], situacion: 'PENDIENTE', donde: 'En Y:', valor: 300000,
    f_factura: '2026-11-04', dias_desde_factura: 4, codigos: 'HEV', falta_en_net22: '', grupo: 'marcada', armado: '2026-11-06', marca_fecha: '2026-11-07', marca_radicado: 'RAD-1' },
  { factura: 'HUS950004', entidad: COO, mes: '2026-11', estado: 'NO LISTA', motivos: ['LE FALTA: XML de la factura'], situacion: 'PENDIENTE', donde: 'En Y:', valor: 400000,
    f_factura: '2026-11-04', dias_desde_factura: 4, codigos: 'HEV', falta_en_net22: '', grupo: 'no_lista', armado: '2026-11-05', marca_fecha: null, marca_radicado: '' },
];
const TOTALES = { facturas: 4, listas: 1, armadas: 1, marcadas: 1, no_listas: 1, valor: 1000000, valor_listas: 100000 };
const pedidos = { opciones: [], revisar: [], armar: [], lista: [], excel: [] };
// El armado: lo que el motor contesta lo decide el guion, paso a paso.
let estado = { estado: 'LISTO', avance: 'Listo en 2 s', entidad: 'OTRA EPS', mes: '2026-11', quien: 'Karin Radicadora', fin: '2026-11-11T09:00:00',
  resultado: { entidad: 'OTRA EPS', mes: '2026-11', facturas: 3, armadas: 3, ya_estaban: 0, marcadas: 0, revisar: 0, sin_zip: 0,
    carpeta: 'E:\\RADICACION DE PRUEBA\\OTRA EPS\\2026-11-11', lista: 'x.xlsx', mensaje: '' } };
let ocupado = true;
let lenta = false;
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  const preguntas = [];
  let aceptar = false;
  page.on('dialog', (d) => { preguntas.push(d.message()); if (aceptar) d.accept(); else d.dismiss(); });
  await page.route('**/radicar-facturas/opciones**', (ruta) => {
    const q = new URL(ruta.request().url()).searchParams;
    pedidos.opciones.push(q.toString());
    ruta.fulfill({ json: {
      hay_informe: true, generado_en: '2026-10-26T08:00:00', informe_dias: 16, carpeta_paquetes: 'E:\\RADICACION DE PRUEBA',
      // Un enlace con el nombre viejo de la entidad vuelve con el de hoy.
      entidad: q.get('entidad') === 'COOSALUD' ? COO : (q.get('entidad') || ''), mes: q.get('mes') || '',
      entidades: [{ nombre: COO, facturas: 4, listas: 1 }, { nombre: 'OTRA EPS', facturas: 1200, listas: 0 }],
      meses: [{ clave: '2026-11', texto: 'NOVIEMBRE 2026', facturas: 4, listas: 1 }] } });
  });
  await page.route('**/radicar-facturas/revisar/excel**', (ruta) => {
    pedidos.excel.push(new URL(ruta.request().url()).searchParams.toString());
    ruta.fulfill({ body: 'PK', contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      headers: { 'content-disposition': 'attachment; filename="POR_RADICAR_COOSALUD_NOVIEMBRE_2026_11-11-2026.xlsx"', 'access-control-expose-headers': 'content-disposition' } });
  });
  await page.route((u) => u.pathname === '/radicar-facturas/revisar', async (ruta) => {
    const q = new URL(ruta.request().url()).searchParams;
    pedidos.revisar.push(q.toString());
    if (lenta) await dormir(1500);
    const muchas = q.get('buscar') === '96';
    const ver = q.get('ver') || '';
    const filas = muchas ? FILAS.slice(0, 2) : FILAS.filter((f) => !ver || (ver === 'ARMADA' ? ['armada', 'marcada'].includes(f.grupo) : f.estado === ver));
    ruta.fulfill({ json: { hay_informe: true, generado_en: '2026-10-26T08:00:00', informe_dias: 16, entidad: q.get('entidad') || '', mes: q.get('mes') || '',
      totales: TOTALES, filas, encontradas: muchas ? 3200 : filas.length, recortadas: muchas ? 3198 : 0 } });
  });
  await page.route('**/radicar-facturas/armar/estado', (ruta) => ruta.fulfill({ json: estado }));
  await page.route('**/radicar-facturas/armar/lista**', (ruta) => {
    pedidos.lista.push(new URL(ruta.request().url()).searchParams.get('entidad'));
    ruta.fulfill({ body: 'PK', contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      headers: { 'content-disposition': 'attachment; filename="LISTA_PARA_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S.A_2026-11-11.xlsx"' } });
  });
  await page.route((u) => u.pathname === '/radicar-facturas/armar', (ruta) => {
    pedidos.armar.push(ruta.request().postDataJSON());
    if (ocupado) {
      // Otra persona está armando otra entidad: el de aquí no arranca.
      estado = { estado: 'ARMANDO', avance: 'Armando 3 de 40: HUS960003…', entidad: 'OTRA EPS', mes: '2026-11', quien: 'Karin Radicadora', inicio: '2026-11-11T10:15:02' };
      return ruta.fulfill({ status: 409, json: { detail: 'Ahora mismo se está armando el paquete de OTRA EPS (NOVIEMBRE 2026), que pidió Karin Radicadora a las 10:15. El de ' + COO + ' no arrancó: espere a que ese termine y vuelva a oprimir el botón.' } });
    }
    estado = { estado: 'ARMANDO', avance: 'Armando 1 de 2: HUS950001…', entidad: COO, mes: '2026-11', quien: 'Coordinación de prueba' };
    ruta.fulfill({ json: estado });
  });
  await page.route((u) => u.pathname === '/radicar-facturas/radicar', (ruta) => ruta.fulfill({ json: {
    entidad: COO, carpeta: 'E:\\RADICACION DE PRUEBA\\COOSALUD', canal: { ficha: null }, hay_informe: true, informe_generado_en: '2026-10-26T08:00:00',
    informe_confirma: true, lista: null, totales: { paquetes: 0, por_radicar: 0, marcadas: 0, confirmadas: 0, solo_informe: 0, valor_por_radicar: 0 }, filas: [], recortadas: 0 } }));

  // Llega con un enlace viejo: el nombre de la carpeta de Y:.
  await entrar(page, s, null, '#/radicar-facturas?entidad=COOSALUD&mes=2026-11');
  await page.waitForSelector('#rf-lista table', { timeout: 30000 });
  await page.waitForSelector('#rf-armar-btn');
  await dormir(600);
  salida.escogida = await page.$eval('#rf-entidad', (x) => x.value);
  salida.opciones_entidad = await page.$$eval('#rf-entidad option', (xs) => xs.map((x) => x.textContent.trim()));
  salida.opciones_ver = await page.$$eval('#rf-ver option', (xs) => xs.map((x) => [x.value, x.textContent.trim()]));
  salida.aviso_informe = limpio(await page.textContent('#rf-informe-viejo'));
  salida.aviso_es_amarillo = await page.$eval('#rf-informe-viejo .rf-aviso', (x) => getComputedStyle(x).backgroundColor);
  salida.tarjetas = await page.$$eval('#rf-lista .stat-card', (xs) => xs.map((x) => [x.querySelector('.stat-card-label').textContent.trim(), x.querySelector('.stat-card-value').textContent.trim()]));
  salida.pie_de_las_ya_trabajadas = limpio(await page.textContent('#rf-lista .stat-card:nth-child(3) .v2-tarjeta-pie'));
  salida.leyenda = limpio(await page.textContent('#rf-lista .rf-leyenda'));
  salida.estados = await page.$$eval('#rf-lista tbody tr td:nth-child(5)', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim()));
  salida.colores = await page.$$eval('#rf-lista tbody tr td:nth-child(5) .v2-tag', (xs) => xs.map((x) => x.className.replace('v2-tag ', '')));
  salida.paso2_carpeta = limpio(await page.textContent('.rf-pasos li:nth-child(2) small'));
  // El resultado que hay en el motor es de OTRA EPS: aquí no sale.
  salida.resultado_de_otra_entidad = limpio(await page.textContent('#rf-armado'));
  // Paso 2: lo que falta por armar, lo que ya se hizo y la casilla.
  salida.boton = limpio(await page.textContent('#rf-armar-btn'));
  salida.ya_hechas = limpio(await page.textContent('#rf-armar'));
  await page.click('#rf-armar-btn');            // la pregunta, en singular; se dice que no
  await dormir(300);
  salida.pregunta_singular = preguntas[0];
  salida.no_pidio_armar = pedidos.armar.length;
  await page.check('#rf-de-nuevo');
  salida.boton_con_casilla = limpio(await page.textContent('#rf-armar-btn'));
  aceptar = true;
  await page.click('#rf-armar-btn');            // 409: otra persona está armando
  await page.waitForSelector('#rf-armado .rf-aviso', { timeout: 15000 });
  await page.waitForFunction(() => /Armando el paquete de OTRA EPS/.test(document.querySelector('#rf-armado').textContent), null, { timeout: 15000 });
  salida.pregunta_plural = preguntas[1];
  salida.pedido_armar = pedidos.armar[0];
  salida.ocupado = limpio(await page.textContent('#rf-armado .rf-aviso'));
  salida.corriendo_de_otro = limpio(await page.textContent('#rf-armado .v2-estado-cargando'));
  salida.boton_apagado_mientras = await page.$eval('#rf-armar-btn', (b) => b.disabled);
  // Termina el de la otra persona: el aviso se va y el botón vuelve.
  ocupado = false;
  estado = { estado: 'LISTO', avance: 'Listo en 9 s', entidad: 'OTRA EPS', mes: '2026-11', quien: 'Karin Radicadora', fin: '2026-11-11T10:16:00',
    resultado: { entidad: 'OTRA EPS', mes: '2026-11', facturas: 40, armadas: 40, ya_estaban: 0, marcadas: 0, revisar: 0, sin_zip: 0, carpeta: 'E:\\x', lista: 'x.xlsx', mensaje: '' } };
  await page.waitForFunction(() => { const b = document.querySelector('#rf-armar-btn'); return b && !b.disabled; }, null, { timeout: 15000 });
  salida.despues_del_otro = limpio(await page.textContent('#rf-armado'));
  // Ahora sí arma el de aquí.
  await page.check('#rf-de-nuevo');
  await page.click('#rf-armar-btn');
  await page.waitForFunction(() => /Armando el paquete de COOSALUD/.test(document.querySelector('#rf-armado').textContent), null, { timeout: 15000 });
  salida.corriendo_el_mio = limpio(await page.textContent('#rf-armado .v2-estado-cargando'));
  estado = { estado: 'LISTO', avance: 'Listo en 3 s', entidad: COO, mes: '2026-11', quien: 'Coordinación de prueba', fin: '2026-11-11T10:20:00',
    resultado: { entidad: COO, mes: '2026-11', facturas: 3, armadas: 2, ya_estaban: 0, marcadas: 1, revisar: 1, sin_zip: 0,
      carpeta: 'E:\\RADICACION DE PRUEBA\\COOSALUD ENTIDAD PROMOTORA DE SALUD S.A\\2026-11-11', lista: 'x.xlsx', mensaje: '' } };
  await page.waitForSelector('#rf-lista-btn', { timeout: 15000 });
  salida.resultado = limpio(await page.textContent('#rf-armado'));
  salida.tarjetas_del_armado = await page.$$eval('#rf-armado .stat-card-label', (xs) => xs.map((x) => x.textContent.trim()));
  let [baja] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.click('#rf-lista-btn')]);
  salida.lista = { nombre: baja.suggestedFilename(), entidad: pedidos.lista[0] };
  // Con otra entidad escogida, ese resultado ya no sale. Y mientras llegan sus
  // facturas, el botón del paso 2 no usa las cuentas de la entidad anterior.
  lenta = true;
  await page.selectOption('#rf-entidad', 'OTRA EPS');
  await page.waitForFunction(() => /Revisando las facturas de OTRA EPS/.test(document.querySelector('#rf-armar').textContent), null, { timeout: 15000 });
  salida.boton_mientras_llega = { texto: limpio(await page.textContent('#rf-armar-btn')), apagado: await page.$eval('#rf-armar-btn', (b) => b.disabled) };
  lenta = false;
  await page.waitForFunction(() => /Armado de OTRA EPS/.test(document.querySelector('#rf-armado').textContent) || !document.querySelector('#rf-armado').textContent.trim(), null, { timeout: 15000 });
  salida.con_otra_entidad = limpio(await page.textContent('#rf-armado'));
  await page.selectOption('#rf-entidad', COO);
  await page.waitForSelector('#rf-lista table');
  // Buscar, «Ver» y el Excel.
  await page.fill('#rf-buscar', '96');
  await page.waitForFunction(() => /3\.200/.test(document.querySelector('#rf-lista').textContent), null, { timeout: 15000 });
  salida.nota_del_corte = limpio(await page.$eval('#rf-lista > p.v2-tenue:last-child', (x) => x.textContent));
  salida.pidio_buscar = pedidos.revisar[pedidos.revisar.length - 1];
  await page.selectOption('#rf-ver', 'ARMADA');
  // La tabla ya tenía 2 renglones de la búsqueda: esperar los renglones no
  // espera el pedido nuevo. En la batería del 17-11-2026, con la máquina
  // ocupada, se leyó el pedido anterior («…&buscar=96», sin «ver»).
  for (let i = 0; i < 150 && !/ver=ARMADA/.test(pedidos.revisar[pedidos.revisar.length - 1] || ''); i++) {
    await page.waitForTimeout(100);
  }
  await page.waitForFunction(() => document.querySelectorAll('#rf-lista tbody tr').length === 2, null, { timeout: 15000 });
  salida.pidio_ver = pedidos.revisar[pedidos.revisar.length - 1];
  [baja] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.click('#rf-excel')]);
  salida.excel = { nombre: baja.suggestedFilename(), pedido: pedidos.excel[0] };
  await page.fill('#rf-buscar', 'no-existe');
  await page.selectOption('#rf-ver', '');
  await page.route((u) => u.pathname === '/radicar-facturas/revisar', (ruta) => ruta.fulfill({ json: {
    hay_informe: true, generado_en: '2026-10-26T08:00:00', informe_dias: 16, entidad: COO, mes: '2026-11', totales: TOTALES, filas: [], encontradas: 0, recortadas: 0 } }));
  await page.press('#rf-buscar', 'Enter');
  await page.waitForFunction(() => /no-existe/.test(document.querySelector('#rf-lista').textContent), null, { timeout: 15000 });
  salida.sin_resultado = limpio(await page.textContent('#rf-lista .empty-state'));
  salida.opciones_pedidas = pedidos.opciones.slice(0, 2);
  if (process.argv[4]) await page.screenshot({ path: process.argv[4], fullPage: true });
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_los_pasos_1_y_2_con_lo_que_salio_en_la_prueba(motor_de_prueba):  # noqa: F811
    import os

    s = _guion_en_el_navegador(
        motor_de_prueba,
        _GUION_PASOS_1_Y_2,
        "radicar_facturas_arreglos.js",
        os.environ.get("FOTO_RADICAR_ARREGLOS", ""),
    )
    coosalud = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
    assert s["errores"] == [], s["errores"]
    # 4 · el enlace con el nombre viejo escoge la entidad con su nombre de hoy.
    assert s["escogida"] == coosalud
    assert s["opciones_pedidas"] == ["entidad=COOSALUD&mes=2026-11", f"entidad={coosalud.replace(' ', '+')}&mes=2026-11"] or s["opciones_pedidas"][0] == "entidad=COOSALUD&mes=2026-11"  # fmt: skip
    assert s["opciones_entidad"][1] == f"{coosalud} · 4 (1 lista por armar)"
    assert s["opciones_entidad"][2] == "OTRA EPS · 1.200"
    assert s["opciones_ver"] == [
        ["", "Todas"],
        ["LISTA", "Solo las LISTAS por armar"],
        ["ARMADA", "Solo las ya armadas o radicadas"],
        ["NO LISTA", "Solo las NO LISTAS"],
    ]
    # 2 · el informe viejo se avisa, en amarillo.
    assert s["aviso_informe"].startswith("El informe de Y: es de hace 16 días.")
    assert "Los días hábiles sí están contados a hoy" in s["aviso_informe"]
    assert s["aviso_es_amarillo"] == "rgb(254, 243, 199)"
    # 1 · lo ya trabajado no sale como lista.
    assert s["tarjetas"] == [
        ["Por radicar", "4"],
        ["LISTAS por armar", "1"],
        ["Ya armadas o radicadas", "2"],
        ["NO LISTAS", "1"],
    ]
    assert s["pie_de_las_ya_trabajadas"] == "1 con paquete · 1 según el radicador"
    assert s["estados"] == [
        "LISTA",
        "ARMADA Paquete del 06/11/2026",
        "RADICADA SEGÚN EL RADICADOR El 07/11/2026 · N° RAD-1",
        "NO LISTA Tiene paquete del 05/11/2026",
    ]
    assert s["colores"] == ["v2-tag-verde", "v2-tag-azul", "v2-tag-ambar", "v2-tag-rojo"]
    # 8 · qué quiere decir LISTA, la carpeta de verdad y el singular.
    assert s["leyenda"] == rf.QUE_ES_LISTA
    assert "en E:\\RADICACION DE PRUEBA\\<ENTIDAD>\\<fecha>" in s["paso2_carpeta"]
    assert s["boton"] == f"Armar el paquete de la factura LISTA de {coosalud}"
    assert s["pregunta_singular"].startswith(
        f"¿Armar el paquete de la factura LISTA de {coosalud}?"
    )
    assert "Se crea una carpeta por factura en E:\\RADICACION DE PRUEBA." in s["pregunta_singular"]
    assert "Ojo: el informe de Y: es de hace 16 días" in s["pregunta_singular"]
    assert s["no_pidio_armar"] == 0  # se dijo que no: no se pidió nada
    # 1 · lo que ya se hizo, y la casilla para volver a armar.
    assert (
        f"De {coosalud} en ese mes, 1 ya tiene paquete y 1 ya está marcada como radicada: "
        "no se arman otra vez." in s["ya_hechas"]
    )
    assert "Volver a armar también la que ya tiene paquete" in s["ya_hechas"]
    assert s["boton_con_casilla"] == f"Armar el paquete de las 2 facturas LISTAS de {coosalud}"
    assert s["pregunta_plural"].startswith(
        f"¿Armar el paquete de las 2 facturas LISTAS de {coosalud}?"
    )
    # Una sola tenía paquete: lo dice en singular.
    assert "La que ya tenía paquete se arma otra vez, en la carpeta de hoy." in s["pregunta_plural"]
    assert s["pedido_armar"] == {"entidad": coosalud, "mes": "2026-11", "de_nuevo": True}
    # 3 · el armado de otra persona: se dice, y el resultado de otra entidad no sale aquí.
    assert s["resultado_de_otra_entidad"] == ""
    assert s["ocupado"].startswith("Ahora mismo se está armando el paquete de OTRA EPS")
    assert f"El de {coosalud} no arrancó" in s["ocupado"]
    assert s["corriendo_de_otro"] == (
        "Armando el paquete de OTRA EPS (NOVIEMBRE 2026), que pidió Karin Radicadora: "
        "Armando 3 de 40: HUS960003…"
    )
    assert s["boton_apagado_mientras"] is True
    assert s["despues_del_otro"] == ""
    assert s["corriendo_el_mio"].startswith(f"Armando el paquete de {coosalud} (NOVIEMBRE 2026)")
    assert s["resultado"].startswith(
        f"Armado de {coosalud} · NOVIEMBRE 2026 · lo pidió Coordinación de prueba · "
        "terminó el 11/11/2026 10:20"
    )
    assert s["tarjetas_del_armado"] == ["Armadas", "Ya tenían paquete", "REVISAR"]
    assert "1 ya estaba marcada como radicada: no se armó." in s["resultado"]
    assert s["lista"] == {
        "nombre": "LISTA_PARA_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S.A_2026-11-11.xlsx",
        "entidad": coosalud,
    }
    assert s["con_otra_entidad"] == ""
    assert s["boton_mientras_llega"] == {
        "texto": "Revisando las facturas de OTRA EPS…",
        "apagado": True,
    }
    # 5 · buscar, «Ver» y el Excel los resuelve el motor.
    assert s["nota_del_corte"] == (
        "Se muestran 2 de 3.200: busque la factura por su número o baje la tabla a Excel, "
        "que las trae todas."
    )
    assert s["pidio_buscar"].endswith("&buscar=96")
    assert "&ver=ARMADA&buscar=96" in s["pidio_ver"]
    assert s["excel"]["nombre"] == "POR_RADICAR_COOSALUD_NOVIEMBRE_2026_11-11-2026.xlsx"
    assert "mes=2026-11&ver=ARMADA&buscar=96" in s["excel"]["pedido"]
    assert s["sin_resultado"].startswith("Ninguna factura con «no-existe» en el número")


_GUION_TANDAS = (
    _COMUN
    + r"""
const FILAS = Array.from({ length: 1200 }, (_, i) => ({
  factura: 'HUS' + (960001 + i), valor: 1000, f_factura: '2026-11-03', armado: '2026-11-10', paquete: '2026-11-10\\HUS' + (960001 + i),
  estado_paquete: 'ARMADA', n_archivos: 7, revisar: [], situacion: 'POR RADICAR', marca: null, informe: { estado: 'POR RADICAR', por_que: '', f_radicacion: null } }));
const tandas = [];
let falla_la_segunda = false;
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.route('**/radicar-facturas/opciones**', (ruta) => ruta.fulfill({ json: { hay_informe: true, generado_en: '2026-11-11T08:00:00', informe_dias: 0,
    carpeta_paquetes: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION', entidad: 'OTRA EPS', mes: '',
    entidades: [{ nombre: 'OTRA EPS', facturas: 1200, listas: 0 }], meses: [{ clave: '2026-11', texto: 'NOVIEMBRE 2026', facturas: 1200, listas: 0 }] } }));
  await page.route((u) => u.pathname === '/radicar-facturas/revisar', (ruta) => ruta.fulfill({ json: { hay_informe: true, generado_en: '2026-11-11T08:00:00', informe_dias: 0,
    entidad: 'OTRA EPS', mes: '', totales: { facturas: 1200, listas: 0, armadas: 1200, marcadas: 0, no_listas: 0, valor: 1200000, valor_listas: 0 }, filas: [], encontradas: 0, recortadas: 0 } }));
  await page.route('**/radicar-facturas/armar/estado', (ruta) => ruta.fulfill({ json: { estado: 'LIBRE', avance: '' } }));
  await page.route('**/radicar-facturas/armar/lista**', (ruta) => ruta.fulfill({ body: 'PK', contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    headers: { 'content-disposition': 'attachment; filename="LISTA_PARA_RADICAR_OTRA_EPS_2026-11-10.xlsx"' } }));
  await page.route((u) => u.pathname === '/radicar-facturas/radicar', (ruta) => ruta.fulfill({ json: {
    entidad: 'OTRA EPS', carpeta: 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\OTRA EPS', canal: { ficha: null }, hay_informe: true,
    informe_generado_en: '2026-11-11T08:00:00', informe_confirma: true, lista: { nombre: 'LISTA_PARA_RADICAR_OTRA_EPS_2026-11-10.xlsx', fecha: '2026-11-10' },
    totales: { paquetes: 1200, por_radicar: 1200, marcadas: 0, confirmadas: 0, solo_informe: 0, valor_por_radicar: 1200000 }, filas: FILAS, recortadas: 0 } }));
  await page.route((u) => u.pathname === '/radicar-facturas/radicadas', (ruta) => {
    const cuerpo = ruta.request().postDataJSON();
    tandas.push(cuerpo.facturas.length);
    if (falla_la_segunda && tandas.length === 2) return ruta.fulfill({ status: 422, json: { detail: 'Alguien más marcó alguna de estas facturas al mismo tiempo.' } });
    ruta.fulfill({ json: { marcadas: cuerpo.facturas, ya_estaban: [], rechazadas: [] } });
  });
  await entrar(page, s, null, '#/radicar-facturas?entidad=OTRA%20EPS');
  await page.waitForSelector('#rf-radicar table', { timeout: 30000 });
  salida.paso2_carpeta = limpio(await page.textContent('.rf-pasos li:nth-child(2) small'));
  salida.boton_de_la_lista = limpio(await page.textContent('#rf-lista-3'));
  const [baja] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.click('#rf-lista-3')]);
  salida.lista = baja.suggestedFilename();
  await page.check('#rf-todas');
  salida.boton = limpio(await page.textContent('#rf-marcar-btn'));
  salida.elegidas = limpio(await page.textContent('#rf-elegidas'));
  await page.click('#rf-marcar-btn');
  await page.waitForSelector('.v2-ventana form', { timeout: 10000 });
  salida.ventana = limpio(await page.textContent('.v2-ventana'));
  await page.click('.v2-ventana button[type="submit"]');
  await page.waitForFunction(() => /Marcadas como radicadas: 1\.200/.test(document.querySelector('#rf-marcado').textContent), null, { timeout: 20000 });
  salida.tandas = tandas.slice();
  salida.marcado = limpio(await page.textContent('#rf-marcado'));
  await page.waitForFunction(() => !document.querySelector('.v2-ventana'), null, { timeout: 10000 });
  // Otra vez, y ahora la segunda tanda falla: lo que sí quedó se dice.
  tandas.length = 0;
  falla_la_segunda = true;
  await page.waitForSelector('#rf-radicar table');
  await page.check('#rf-todas');
  await page.click('#rf-marcar-btn');
  await page.waitForSelector('.v2-ventana form', { timeout: 10000 });
  await page.click('.v2-ventana button[type="submit"]');
  await page.waitForFunction(() => { const e = document.querySelector('.v2-ventana .v2-error'); return e && !e.classList.contains('oculto'); }, null, { timeout: 20000 });
  salida.tandas_con_falla = tandas.slice();
  salida.error_en_la_ventana = limpio(await page.textContent('.v2-ventana .v2-error'));
  salida.marcado_con_falla = limpio(await page.textContent('#rf-marcado'));
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_el_paso_3_marca_mas_de_500_por_tandas(motor_de_prueba):  # noqa: F811
    """Lo que no cuadra 5: «elegir todas» escogía 1.500 y el motor contestaba
    «"facturas" trae demasiados: máximo 500», sin marcar ninguna."""
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_TANDAS, "radicar_facturas_tandas.js")
    assert s["errores"] == [], s["errores"]
    # Con la carpeta de siempre (desde el 17-11-2026, la que escribió Yesid), el
    # paso 2 la dice igual.
    assert (
        "en D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\<ENTIDAD>\\<fecha>"
        in s["paso2_carpeta"]
    )
    # La lista de la entidad se baja desde el paso 3, con su nombre.
    assert s["boton_de_la_lista"] == "Bajar la lista para el radicador (la del 10/11/2026)"
    assert s["lista"] == "LISTA_PARA_RADICAR_OTRA_EPS_2026-11-10.xlsx"
    # Los miles, con punto.
    assert s["boton"] == "Marcar como radicadas las 1.200 facturas elegidas"
    assert s["elegidas"] == "1.200 elegidas de 1.200 por radicar."
    assert "Marcar 1.200 facturas como radicadas" in s["ventana"]
    assert "Se marcan de a 500, una tanda detrás de la otra." in s["ventana"]
    assert "Marcar las 1.200 radicadas" in s["ventana"]
    assert s["tandas"] == [500, 500, 200]
    assert s["marcado"].startswith("Marcadas como radicadas: 1.200. HUS960001, HUS960002")
    assert s["marcado"].endswith("y 1.170 más.")
    # Si una tanda falla, se dice cuántas quedaron y que se puede repetir.
    assert s["tandas_con_falla"] == [500, 500]
    assert s["error_en_la_ventana"] == (
        "Se marcaron 500 de 1.200. Las demás no: Alguien más marcó alguna de estas facturas "
        "al mismo tiempo. Vuelva a intentarlo: las que ya quedaron marcadas no se repiten."
    )
    assert s["marcado_con_falla"].startswith("Marcadas como radicadas: 500.")


_GUION_CONSULTA = (
    _COMUN
    + r"""
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  const pedidas = [];
  page.on('request', (r) => { if (r.url().includes('/radicar-facturas/')) pedidas.push(new URL(r.url()).pathname); });
  await entrar(page, s, 'VIEWER', '#/inicio');
  await page.waitForSelector('#sidebar-nav a[data-pantalla="plazos"]', { timeout: 30000 });
  salida.en_el_menu = await page.$$eval('#sidebar-nav a[data-pantalla="radicar-facturas"]', (xs) => xs.length);
  await page.goto(BASE + '/?festivo=off&p=rfv#/radicar-facturas');
  await page.waitForFunction(() => /Radicar facturas nuevas/.test(document.body.textContent) && /pantalla es de trabajo/.test(document.body.textContent), null, { timeout: 30000 });
  await dormir(800);
  salida.dice = limpio(await page.$eval('.empty-state', (x) => x.textContent));
  salida.pasos_y_botones = await page.$$eval('#rf-filtros, #rf-armar, #rf-radicar, #rf-piloto-btn, .rf-pasos', (xs) => xs.length);
  salida.reintentar = await page.$$eval('button', (xs) => xs.filter((x) => /Reintentar/.test(x.textContent)).length);
  salida.pidio_al_motor = pedidas;
  // El gestor sí la tiene.
  const ctx2 = await nav.newContext({ viewport: { width: 1440, height: 1000 } });
  const p2 = await ctx2.newPage();
  await entrar(p2, s, 'AUDITOR', '#/inicio');
  await p2.waitForSelector('#sidebar-nav a[data-pantalla="plazos"]', { timeout: 30000 });
  salida.el_gestor_la_tiene = await p2.$$eval('#sidebar-nav a[data-pantalla="radicar-facturas"]', (xs) => xs.length);
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_el_rol_de_consulta_no_la_tiene_en_el_menu(motor_de_prueba):  # noqa: F811
    """Lo que no cuadra 7 (RF-14): le salía en el menú y adentro, «No se pudo
    cargar. Se requiere rol AUDITOR o superior», con un «Reintentar» que no
    servía y los pasos 2 y 3 con sus botones."""
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_CONSULTA, "radicar_facturas_consulta.js")
    assert s["errores"] == [], s["errores"]
    assert s["en_el_menu"] == 0
    assert s["dice"].startswith("Esta pantalla es de trabajo")
    assert "gestor, coordinación y administración" in s["dice"]
    assert s["pasos_y_botones"] == 0 and s["reintentar"] == 0
    assert s["pidio_al_motor"] == []  # ni siquiera pregunta lo que no puede ver
    assert s["el_gestor_la_tiene"] == 1
