"""Lo que salió en la prueba y error de «Validadores» (11-11-2026): la
pantalla (`static/v2/v2-validadores.js`).

Yesid, 11-11-2026: «dale, arregle los diez y siga con Consultar». Se prueba por
el texto (lo que la pantalla y el motor tienen que decir igual) y en un
navegador de verdad, con el motor de prueba: las rutas de la pantalla se
contestan con datos inventados.
"""

from __future__ import annotations

import re
from pathlib import Path

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401

from app.services import validador_adres_service as vas
from app.services import validador_rips as vr

RAIZ = Path(__file__).resolve().parents[2]
PANTALLA = (RAIZ / "static" / "v2" / "v2-validadores.js").read_text(encoding="utf-8")
OTRAS = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
PAGINA = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
DE_SIEMPRE = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
PREAUDITORIA = (RAIZ / "static" / "preauditoria.html").read_text(encoding="utf-8")
ESTILOS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
GUIA = (RAIZ / "docs" / "GUIA_DE_USO_MOTOR_DE_GLOSAS.md").read_text(encoding="utf-8")


def _linea_del_menu(identificador: str) -> str:
    m = re.search(r"\{ id: '" + re.escape(identificador) + r"',[^\n]*\}", BASE)
    assert m, identificador
    return m.group(0)


# ── Por el texto ────────────────────────────────────────────────────────
def test_las_dos_pestanas_son_de_esta_pagina_y_no_son_para_consulta():
    """Punto 7 (cada herramienta una sola vez) y punto 8 (el rol de consulta)."""
    for identificador in ("validador", "validador-adres"):
        linea = _linea_del_menu(identificador)
        assert "propia: true" in linea, linea
        assert "sinConsulta: true" in linea, linea
        assert "gestor: true" in linea, linea
    assert "V2.pantalla('validador', " in PANTALLA and "V2.pantalla('validador-adres', " in PANTALLA
    assert "V2.pantalla('validador'" not in OTRAS
    assert "function validador(" not in OTRAS and "pintarRevision" not in OTRAS
    assert '<script src="/static/v2/v2-validadores.js"></script>' in PAGINA
    # Sigue siendo una sola familia con sus dos pestañas.
    assert (
        "{ t: 'Validadores', ids: ['validador', 'validador-adres'], pestanas: ['RIPS', 'ADRES (FURIPS)'] }"
        in BASE
    )


def test_la_pantalla_no_da_por_vigente_la_resolucion_2275():
    """11-11-2026: el título decía «RIPS de una factura (Res. 2275 de 2023)». A
    esa resolución la derogó la Res. 948 del 14-05-2026 (corpus verificado del
    motor). La pantalla no nombra una norma en el título; lo que se revisó y con
    qué reglas lo dice el resultado, y la guía lo explica."""
    assert "<h2>RIPS de una factura</h2>" in PANTALLA
    assert "2275" not in PANTALLA
    assert "RIPS de una factura (Res. 2275" not in GUIA
    assert "la derogó la Res. 948 del 14 de mayo de 2026" in GUIA


def test_la_pestana_rips_ya_no_usa_la_puerta_del_sistema_de_facturacion():
    """Punto 1 y punto 9: por esa puerta el veredicto era «Se puede radicar» y
    los errores venían escritos para quien integra el sistema."""
    assert "'/validador-rips/revisar'" in PANTALLA
    assert "/pre-auditoria/evaluar" not in PANTALLA
    assert "Se puede radicar" not in PANTALLA
    assert "JSON.parse" not in PANTALLA  # el archivo lo lee el motor, que dice qué es


def test_cada_herramienta_esta_una_sola_vez():
    """Punto 7: el ADRES estaba en las dos pestañas, y las autorizaciones (que
    son de RIPS) en la del ADRES."""
    ini_rips = PANTALLA.index("function validadorRips(cont)")
    ini_adres = PANTALLA.index("function validadorAdres(cont)")
    pintar_rips = PANTALLA[ini_rips : PANTALLA.index("function revisarRips(")]
    pintar_adres = PANTALLA[ini_adres : PANTALLA.index("function validarAdres(")]
    assert 'id="vr-archivo"' in pintar_rips and 'id="vu-archivos"' in pintar_rips
    assert 'id="va-archivos"' not in pintar_rips
    assert 'id="va-archivos"' in pintar_adres
    assert 'id="vu-archivos"' not in pintar_adres and 'id="vr-archivo"' not in pintar_adres
    assert PANTALLA.count("'/validador-adres/validar'") == 1
    assert PANTALLA.count("'/validador-adres/autorizaciones'") == 1


def test_la_pantalla_y_el_motor_tienen_los_mismos_topes():
    assert re.search(r"var MAX_MB_RIPS = (\d+);", PANTALLA).group(1) == str(vr.MAX_MB)
    aceptadas = re.search(r"var EXT_ADRES = '([^']+)';", PANTALLA).group(1)
    assert set(re.findall(r"\.\w+", aceptadas)) == set(vas.EXT_PERMITIDAS)
    assert f"Máximo {vas.MAX_MB_ARCHIVO} MB por archivo" in PANTALLA
    # Los tres veredictos que manda el motor tienen su color.
    tonos = re.search(r"var TONO = \{([^}]*)\}", PANTALLA).group(1)
    assert set(re.findall(r"(\w+):", tonos)) == set(vr.VEREDICTOS)


def test_el_boton_se_apaga_antes_de_mandar_nada():
    """Punto 3: un doble clic anotaba la misma revisión dos veces."""
    cuerpo = PANTALLA[PANTALLA.index("function revisarRips(") : PANTALLA.index("var TONO")]
    assert cuerpo.index("boton.disabled = true;") < cuerpo.index("api('/validador-rips/revisar'")


def test_los_estilos_usan_los_colores_del_sistema():
    regla = ESTILOS[ESTILOS.index(".vd-error {") :][:260]
    for variable in ("--st-rojo-fondo", "--st-rojo)", "--st-rojo-borde"):
        assert variable in regla, variable
    for clase in (".vd-dos", ".vd-bloque", ".vd-revision", ".vd-resumen", ".vd-archivo"):
        assert clase in ESTILOS, clase


def test_la_pagina_de_siempre_ya_no_habla_del_puerto_y_cuenta_lo_leido():
    panel = DE_SIEMPRE[DE_SIEMPRE.index('id="p-validador-adres"') :][:3500]
    assert "puerto 8010" not in panel
    assert "X-Rips-Leidos" in DE_SIEMPRE and "X-Rips-No-Leidos" in DE_SIEMPRE
    assert "'Informe descargado. Se revisaron '+n+' archivo(s).'" not in DE_SIEMPRE


def test_lo_revisado_a_mano_se_muestra_aparte_en_las_dos_paginas():
    """Punto 3: las cifras de la Pre-auditoría ya no cuentan lo que se revisa
    a mano; se dice cuánto fue, aparte."""
    assert "rips.a_mano" in PREAUDITORIA and "a mano" in PREAUDITORIA
    tarjeta = DE_SIEMPRE[DE_SIEMPRE.index("function preAudPintarResumen(r){") :][:1600]
    assert "r.a_mano" in tarjeta and "que no cuentan en estas cifras" in tarjeta


def test_la_guia_dice_quien_las_ve_y_que_hace_cada_una():
    rips = GUIA[GUIA.index("### 4.3 Validador RIPS") :]
    rips = rips[: rips.index("### 4.4 ")]
    adres = GUIA[GUIA.index("### 4.19 Validador ADRES") :]
    adres = adres[: adres.index("### 4.20 ")]
    for capitulo in (rips, adres):
        assert "**Quién la ve:** gestor, coordinación y administración" in capitulo
        assert "todos los roles" not in capitulo
    for frase in (
        "Sin reparos en lo que se pudo revisar",
        "Hay que corregir antes de radicar",
        "Números de autorización en los RIPS",
        "qué se revisó y qué no",
        "el CUV",
    ):
        assert frase in rips, frase
    assert "ADRES (FURIPS)** | Escoja los archivos" not in rips
    for frase in ("FURIPS 1 y 2", "Bajar el Excel del resultado", "no traen ninguna reclamación"):
        assert frase in adres, frase
    assert "Buscar números de autorización" not in adres


# ── En el navegador ─────────────────────────────────────────────────────
# Cada guion termina con `process.exit(0)` cuando falla: con el navegador
# abierto node no se cierra solo, y la prueba tardaría 15 minutos en decirlo.
_COMUN = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const BASE = process.argv[2];
const CARPETA = path.dirname(process.argv[3]);
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const limpio = (t) => (t || '').replace(/\s+/g, ' ').trim();
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const texto = (page, sel) => page.$eval(sel, (e) => e.innerText).then(limpio).catch(() => '(no está)');
const archivo = (nombre, contenido) => { const r = path.join(CARPETA, nombre); fs.mkdirSync(path.dirname(r), { recursive: true }); fs.writeFileSync(r, contenido); return r; };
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
  await page.goto(BASE + '/?festivo=off&p=vd' + Date.now() + destino);
}
"""

_GUION_RIPS = (
    _COMUN
    + r"""
const REVISION = {
  archivo: 'bueno.json', factura: 'HUS970001', usuarios: 1, servicios: 1, valor: 68000, veredicto: 'SIN_REPAROS',
  titulo: 'Sin reparos en lo que se pudo revisar', estructura: [], estructura_errores: 0, estructura_avisos: 0, coherencia: [],
  cuenta: { status: 'APROBADO', alertas: [], valor_en_riesgo: 0 },
  revisado: ['La estructura del RIPS: campos obligatorios, formato de las fechas y códigos de las tablas, con las reglas del anexo técnico de la Res. 2275 de 2023.'],
  no_revisado: ['La tarifa y el contrato: el RIPS no dice a qué entidad se le cobra.', 'El cruce con el XML de la factura y con el CUV: esta pantalla todavía no los recibe.'],
  con_ia: false, nota_ia: '', evento_id: 1,
};
const MALO = Object.assign({}, REVISION, {
  archivo: 'malo.json', factura: 'HUS970003', veredicto: 'CON_ERRORES', titulo: 'Hay que corregir antes de radicar', estructura_errores: 2,
  estructura: [
    { nivel: 'ERROR', donde: 'Usuario 1 · consulta 1 · codPrestador', que: 'Campo obligatorio que viene vacío (null).', como: '' },
    { nivel: 'ERROR', donde: 'Usuario 1 · fechaNacimiento', que: "La fecha '15/06/1985' no tiene el formato que exige el Ministerio.", como: 'Debe escribirse como AAAA-MM-DD.' },
  ],
  coherencia: [{ nivel: 'AVISO', donde: 'Toda la factura', que: 'Los servicios suman $ 0.', como: 'Confirme que la factura sí va en cero antes de radicarla.' }],
  cuenta: { status: 'BLOQUEO', valor_en_riesgo: 95000, alertas: [{ codigo_glosa: 'FA0801', titulo: 'Procedimiento incompatible con el sexo del paciente',
    detalle: 'Es un error de facturación que se corrige antes de radicar.', severidad: 'BLOQUEO', origen: 'REGLA_DURA', regla: 'cruce_genero', item: '881401', valor_en_riesgo: 95000 }] },
});
const NO_ES = '«cuv.json» no es el RIPS: parece el CUV (la respuesta del Ministerio). Escoja el JSON del RIPS.';
const pedidos = { revisar: [], autorizaciones: [] };
let autorizaciones = 'bien';
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.route('**/validador-rips/revisar', async (ruta) => {
    const cuerpo = ruta.request().postData() || '';
    const nombre = (cuerpo.match(/filename="([^"]+)"/) || [])[1] || '';
    pedidos.revisar.push(nombre);
    await dormir(250);
    if (nombre === 'cuv.json') return ruta.fulfill({ status: 422, json: { detail: NO_ES } });
    ruta.fulfill({ json: nombre === 'malo.json' ? MALO : REVISION });
  });
  await page.route('**/validador-adres/autorizaciones', async (ruta) => {
    const cuerpo = ruta.request().postData() || '';
    pedidos.autorizaciones.push((cuerpo.match(/filename="[^"]+"/g) || []).map((x) => x.slice(10, -1)));
    if (autorizaciones === 'mal') return ruta.fulfill({ status: 400, json: { detail: NO_ES.replace('el RIPS', 'un RIPS') } });
    ruta.fulfill({ status: 200, body: 'libro', headers: {
      'content-type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      'content-disposition': 'attachment; filename="INFORME_AUTORIZACIONES_RIPS_20261111.xlsx"',
      'x-rips-leidos': '2', 'x-rips-no-leidos': '1' } });
  });
  await entrar(page, s, 'AUDITOR', '#/validador');
  await page.waitForSelector('#vr-archivo', { timeout: 60000 });

  salida.paneles = await page.$$eval('.v2-panel h2', (xs) => xs.map((x) => x.innerText.trim()));
  salida.hayAdres = !!(await page.$('#va-archivos'));
  salida.marcos = page.frames().length;

  // Sin archivo: un aviso, y nada al motor.
  await page.click('#vr-revisar');
  await dormir(300);
  salida.sinArchivo = { avisos: await page.$$eval('.v2-aviso', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())), pedidos: pedidos.revisar.length };

  // Doble clic con un archivo: un solo pedido.
  const bueno = archivo('rips/bueno.json', '{}'), malo = archivo('rips/malo.json', '{}'), cuv = archivo('rips/cuv.json', '{}');
  await page.setInputFiles('#vr-archivo', bueno);
  await page.dblclick('#vr-revisar');
  await page.waitForFunction(() => document.querySelector('#vr-resultado details') && !document.querySelector('#vr-resultado .v2-estado-cargando'), null, { timeout: 30000 });
  salida.dobleClic = { pedidos: pedidos.revisar.length, dice: await texto(page, '#vr-resultado'), boton: await page.$eval('#vr-revisar', (b) => b.disabled) };

  // Tres de una vez: uno bueno, uno para corregir y uno que no es un RIPS.
  pedidos.revisar.length = 0;
  await page.setInputFiles('#vr-archivo', [bueno, malo, cuv]);
  await page.click('#vr-revisar');
  await dormir(120);
  salida.mientras = { boton: await page.$eval('#vr-revisar', (b) => b.disabled), dice: await texto(page, '#vr-resultado .v2-estado-cargando') };
  await page.waitForFunction(() => document.querySelectorAll('#vr-resultado details').length === 3 && !document.querySelector('#vr-resultado .v2-estado-cargando'), null, { timeout: 30000 });
  salida.tres = {
    pedidos: pedidos.revisar.slice(),
    resumen: await texto(page, '.vd-resumen'),
    cabezas: await page.$$eval('#vr-resultado details > summary', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())),
    abiertos: await page.$$eval('#vr-resultado details', (xs) => xs.map((x) => x.open)),
  };
  await page.$$eval('#vr-resultado details', (xs) => xs.forEach((x) => { x.open = true; }));
  salida.tres.malo = await texto(page, '#vr-resultado details:nth-of-type(2) .vd-cuerpo');
  salida.tres.noEs = await texto(page, '#vr-resultado details:nth-of-type(3) .vd-cuerpo');
  salida.tres.bueno = await texto(page, '#vr-resultado details:nth-of-type(1) .vd-cuerpo');

  // Se va a otra pantalla y vuelve: lo revisado sigue ahí.
  await page.evaluate(() => { location.hash = '#/inicio'; });
  await dormir(800);
  await page.evaluate(() => { location.hash = '#/validador'; });
  await page.waitForSelector('#vr-archivo', { timeout: 30000 });
  await dormir(300);
  salida.alVolver = { bloques: await page.$$eval('#vr-resultado details', (xs) => xs.length), resumen: await texto(page, '.vd-resumen') };

  // Más de 30 MB: no se manda.
  pedidos.revisar.length = 0;
  await page.setInputFiles('#vr-archivo', { name: 'enorme.json', mimeType: 'application/json', buffer: Buffer.alloc(31 * 1024 * 1024, 32) });
  await page.click('#vr-revisar');
  await page.waitForFunction(() => document.querySelector('#vr-resultado details') && !document.querySelector('#vr-resultado .v2-estado-cargando'), null, { timeout: 30000 });
  salida.enorme = { pedidos: pedidos.revisar.length, dice: await texto(page, '#vr-resultado') };

  // Autorizaciones: una carpeta con dos RIPS que se llaman igual, y un PDF que no viaja.
  archivo('carpeta/OCTUBRE/HUS1/RIPS.json', '{}'); archivo('carpeta/OCTUBRE/HUS2/RIPS.json', '{}'); archivo('carpeta/OCTUBRE/HUS2/FACTURA.pdf', '%PDF');
  await page.click('#vu-buscar');
  await dormir(300);
  salida.autSinNada = { avisos: await page.$$eval('.v2-aviso', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())).then((xs) => xs.slice(-1)), pedidos: pedidos.autorizaciones.length };
  await page.setInputFiles('#vu-carpeta', path.join(CARPETA, 'carpeta'));
  const [bajada] = await Promise.all([page.waitForEvent('download', { timeout: 20000 }).catch(() => null), page.click('#vu-buscar')]);
  await page.waitForFunction(() => { const c = document.querySelector('#vu-estado'); return c && c.innerText.trim() && !c.querySelector('.v2-estado-cargando'); }, null, { timeout: 30000 });
  salida.autBien = { baja: bajada ? bajada.suggestedFilename() : '', dice: await texto(page, '#vu-estado'), nombres: pedidos.autorizaciones[0], boton: await page.$eval('#vu-buscar', (b) => b.disabled) };
  autorizaciones = 'mal';
  const [otra] = await Promise.all([page.waitForEvent('download', { timeout: 2500 }).catch(() => null), page.click('#vu-buscar')]);
  await page.waitForFunction(() => { const c = document.querySelector('#vu-estado'); return c && c.querySelector('.vd-error'); }, null, { timeout: 30000 });
  salida.autMal = { baja: !!otra, dice: await texto(page, '#vu-estado') };

  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_la_pestana_rips_con_lo_que_salio_en_la_prueba(motor_de_prueba):  # noqa: F811
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_RIPS, "validadores_rips.js")
    assert s["errores"] == []
    # Punto 7: en «RIPS», la revisión y las autorizaciones; el ADRES no.
    assert s["paneles"] == [
        "RIPS de una factura",
        "Números de autorización en los RIPS",
    ]
    assert s["hayAdres"] is False and s["marcos"] == 1

    assert s["sinArchivo"] == {"avisos": ["Escoja primero el JSON del RIPS. ✕"], "pedidos": 0}

    # Punto 3: el doble clic.
    assert s["dobleClic"]["pedidos"] == 1 and s["dobleClic"]["boton"] is False
    # Punto 1: el veredicto dice lo que es, y qué no se revisó.
    uno = s["dobleClic"]["dice"]
    assert "Sin reparos en lo que se pudo revisar" in uno and "Se puede radicar" not in uno
    # Menor del 10: sin dos puntos seguidos cuando falta la entidad.
    assert "Factura HUS970001 · 1 servicio · $ 68.000" in uno and "· ·" not in uno
    assert "No se revisó La tarifa y el contrato: el RIPS no dice a qué entidad se le cobra." in uno
    assert "Esta revisión no usó la IA." in uno
    assert "Revisado a las " in uno

    # Menor del 10: varios de una vez.
    assert s["mientras"]["boton"] is True and s["mientras"]["dice"].startswith(
        "Revisando bueno.json (1 de 3)"
    )
    tres = s["tres"]
    assert tres["pedidos"] == ["bueno.json", "malo.json", "cuv.json"]
    assert re.fullmatch(
        r"Revisados a las \d\d:\d\d: 3 archivos · 1 sin reparos · 1 para corregir · 1 archivo que no se pudo revisar",
        tres["resumen"],
    ), tres["resumen"]
    assert [c.split(" Factura")[0].split(" cuv.json")[0] for c in tres["cabezas"]] == [
        "Sin reparos en lo que se pudo revisar",
        "Hay que corregir antes de radicar",
        "No se pudo revisar",
    ]
    assert tres["abiertos"] == [False, True, False]  # se abre el que hay que corregir
    malo = tres["malo"]
    assert "Estructura del RIPS: 2 errores" in malo
    assert "Usuario 1 · consulta 1 · codPrestador Campo obligatorio que viene vacío (null)." in malo
    assert "Lo que no puede ser" in malo and "Aviso Los servicios suman $ 0." in malo
    assert "La cuenta: 1 reparo · en riesgo $ 95.000" in malo
    assert "se corrige antes de radicar." in malo and "Corregir" in malo
    # Punto 9: lo que no es un RIPS, con las palabras del motor y nada más.
    assert (
        tres["noEs"]
        == "«cuv.json» no es el RIPS: parece el CUV (la respuesta del Ministerio). Escoja el JSON del RIPS."
    )
    assert "Sin reparos en la estructura ni en la cuenta." in tres["bueno"]

    # Menor del 10: al volver, lo revisado sigue ahí.
    assert s["alVolver"]["bloques"] == 3 and s["alVolver"]["resumen"] == tres["resumen"]

    assert s["enorme"]["pedidos"] == 0
    assert "El archivo pasa de 30 MB: no parece el RIPS de una factura." in s["enorme"]["dice"]

    # Punto 6: las autorizaciones.
    assert s["autSinNada"] == {
        "avisos": ["Escoja primero los RIPS, el ZIP o la carpeta. ✕"],
        "pedidos": 0,
    }
    bien = s["autBien"]
    assert bien["baja"] == "INFORME_AUTORIZACIONES_RIPS_20261111.xlsx" and bien["boton"] is False
    # De la carpeta viajan solo los .json, cada uno con su subcarpeta.
    assert sorted(bien["nombres"]) == [
        "carpeta/OCTUBRE/HUS1/RIPS.json",
        "carpeta/OCTUBRE/HUS2/RIPS.json",
    ]
    assert re.fullmatch(
        r"Informe descargado Se leyeron 2 RIPS\. 1 archivo no era un RIPS: está al final de la hoja RESUMEN\. \(\d\d:\d\d\)",
        bien["dice"],
    ), bien["dice"]
    assert s["autMal"] == {
        "baja": False,
        "dice": "«cuv.json» no es un RIPS: parece el CUV (la respuesta del Ministerio). Escoja el JSON del RIPS.",
    }


_GUION_ADRES = (
    _COMUN
    + r"""
const pedidos = { validar: 0, estado: 0, excel: 0 };
let pasos = [];
let validar = { trabajo_id: 't1', archivos: 2, estado: 'EN_COLA', descartados: ['datos.xlsx'] };
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.route('**/validador-adres/validar', (ruta) => { pedidos.validar++; ruta.fulfill({ json: validar }); });
  await page.route('**/validador-adres/estado/**', (ruta) => {
    pedidos.estado++;
    const p = pasos.length > 1 ? pasos.shift() : pasos[0];
    if (p.status) return ruta.fulfill({ status: p.status, json: { detail: p.detail } });
    ruta.fulfill({ json: p });
  });
  await page.route('**/validador-adres/excel/**', (ruta) => { pedidos.excel++; ruta.fulfill({ status: 200, body: 'libro', headers: {
    'content-type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'content-disposition': 'attachment; filename="INFORME_VALIDACION_FURIPS_20261111.xlsx"' } }); });
  await entrar(page, s, 'AUDITOR', '#/validador-adres');
  await page.waitForSelector('#va-archivos', { timeout: 60000 });
  salida.paneles = await page.$$eval('.v2-panel h2', (xs) => xs.map((x) => x.innerText.trim()));
  salida.marcos = page.frames().length;
  salida.hayAutorizaciones = !!(await page.$('#vu-archivos'));

  const f1 = archivo('adres/FURIPS1.txt', 'x'), f2 = archivo('adres/FURIPS2.txt', 'x'), xl = archivo('adres/datos.xlsx', 'x');
  const quieto = () => page.waitForFunction(() => { const c = document.querySelector('#va-estado'); return c && c.innerText.trim() && !c.querySelector('.v2-estado-cargando'); }, null, { timeout: 30000 });

  await page.click('#va-validar');
  await dormir(300);
  salida.sinArchivos = { avisos: await page.$$eval('.v2-aviso', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())), pedidos: pedidos.validar };

  // Valida: en cola → validando → armando el Excel → listo.
  pasos = [
    { estado: 'VALIDANDO', mensaje: 'Validando HUS980003 (3/10)…', progreso: 3, total: 10, facturas: 0 },
    { estado: 'ARMANDO', mensaje: 'Armando el Excel de 10 factura(s)…', progreso: 10, total: 10, facturas: 10 },
    { estado: 'LISTO', mensaje: 'Validación completada.', progreso: 10, total: 10, facturas: 10 },
  ];
  const vistos = [];
  await page.setInputFiles('#va-archivos', [xl, f1, f2]);
  await page.click('#va-validar');
  for (let i = 0; i < 60; i++) {
    const t = await texto(page, '#va-estado');
    if (t && vistos[vistos.length - 1] !== t) vistos.push(t);
    if (/Listo/.test(t)) break;
    await dormir(100);
  }
  salida.recorrido = vistos;
  salida.botonMientras = pedidos.validar;
  const [bajada] = await Promise.all([page.waitForEvent('download', { timeout: 20000 }).catch(() => null), page.click('#va-bajar')]);
  salida.baja = bajada ? bajada.suggestedFilename() : '';

  // Se va a la otra pestaña y vuelve: el resultado sigue, y se puede bajar.
  await page.evaluate(() => { location.hash = '#/validador'; });
  await page.waitForSelector('#vr-archivo', { timeout: 30000 });
  await page.evaluate(() => { location.hash = '#/validador-adres'; });
  await page.waitForSelector('#va-archivos', { timeout: 30000 });
  await dormir(300);
  salida.alVolver = { dice: await texto(page, '#va-estado'), hayBoton: !!(await page.$('#va-bajar')), boton: await page.$eval('#va-validar', (b) => b.disabled) };

  // El FURIPS vacío: error, sin botón de Excel.
  validar = { trabajo_id: 't2', archivos: 2, estado: 'EN_COLA', descartados: [] };
  pasos = [{ estado: 'ERROR', mensaje: 'Los FURIPS que subió no traen ninguna reclamación: están vacíos. Revise que sean los TXT que generó el sistema y vuelva a subirlos.', progreso: 0, total: 0, facturas: 0 }];
  await page.setInputFiles('#va-archivos', [f1, f2]);
  await page.click('#va-validar');
  await quieto();
  salida.vacio = { dice: await texto(page, '#va-estado'), hayBoton: !!(await page.$('#va-bajar')), boton: await page.$eval('#va-validar', (b) => b.disabled) };

  // El motor se reinició: la validación ya no está.
  validar = { trabajo_id: 't3', archivos: 2, estado: 'EN_COLA', descartados: [] };
  pasos = [{ status: 404, detail: 'Esa validación ya no está disponible. Vuelva a subir los archivos y valide otra vez.' }];
  await page.click('#va-validar');
  await quieto();
  salida.yaNoEsta = { dice: await texto(page, '#va-estado'), hayBoton: !!(await page.$('#va-bajar')) };
  salida.pedidos = pedidos;

  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_la_pestana_adres_con_lo_que_salio_en_la_prueba(motor_de_prueba):  # noqa: F811
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_ADRES, "validadores_adres.js")
    assert s["errores"] == []
    # Punto 7: cada herramienta una sola vez, de esta página (sin el marco de la de
    # siempre). Desde el 09-12-2026 la pestaña tiene también el cuadro del FUR en Excel,
    # que es del ADRES (Yesid: «si hagalo porque no encontre esa pantalla de prevalidador»).
    assert s["paneles"] == [
        "Validar las reclamaciones (FURIPS 1 y 2)",
        "Revisar el FUR y el FUR de servicios (Excel)",
    ]
    assert s["marcos"] == 1 and s["hayAutorizaciones"] is False
    assert s["sinArchivos"] == {"avisos": ["Escoja primero los archivos. ✕"], "pedidos": 0}

    recorrido = s["recorrido"]
    # Punto 4: mientras arma el Excel, lo dice.
    assert any(t.startswith("Validando HUS980003 (3/10)… (3 de 10)") for t in recorrido), recorrido
    assert any(t.startswith("Armando el Excel de 10 factura(s)…") for t in recorrido), recorrido
    listo = recorrido[-1]
    assert re.match(r"Listo Validación completada\. · 10 facturas \(\d\d:\d\d\)", listo), listo
    # Menor del 10: lo que no se tuvo en cuenta se dice desde el principio.
    aviso = "No se tuvieron en cuenta: datos.xlsx. Solo se aceptan .txt, .zip, .json, .xml y .pdf."
    assert all(aviso in t for t in recorrido if not t.startswith("Subiendo")), recorrido
    assert listo.endswith("Bajar el Excel del resultado")
    assert s["baja"] == "INFORME_VALIDACION_FURIPS_20261111.xlsx"

    # Menor del 10: al cambiar de pestaña y volver, sigue ahí.
    assert s["alVolver"]["hayBoton"] is True and s["alVolver"]["boton"] is False
    assert s["alVolver"]["dice"] == listo

    # Punto 5: el FURIPS vacío.
    assert s["vacio"] == {
        "dice": (
            "Los FURIPS que subió no traen ninguna reclamación: están vacíos. "
            "Revise que sean los TXT que generó el sistema y vuelva a subirlos."
        ),
        "hayBoton": False,
        "boton": False,
    }
    assert s["yaNoEsta"] == {
        "dice": "Esa validación ya no está disponible. Vuelva a subir los archivos y valide otra vez.",
        "hayBoton": False,
    }
    assert s["pedidos"]["validar"] == 3 and s["pedidos"]["excel"] == 1


_GUION_CONSULTA = (
    _COMUN
    + r"""
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const pedidos = [];
  const mirar = async (rol) => {
    const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    page.on('request', (r) => { if (/validador-|pre-auditoria/.test(r.url())) pedidos.push(rol + ' ' + new URL(r.url()).pathname); });
    await entrar(page, s, rol, '#/inicio');
    await page.waitForSelector('nav a, aside a', { timeout: 60000 });
    await dormir(1500);
    const r = { enMenu: await page.$$eval('nav a, aside a', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim()).filter((t) => /Validador/i.test(t))) };
    for (const pantalla of ['validador', 'validador-adres']) {
      await page.evaluate((p) => { location.hash = '#/' + p; }, pantalla);
      await dormir(1200);
      r[pantalla] = {
        dice: await texto(page, '.empty-state'),
        campos: await page.$$eval('input[type=file]', (xs) => xs.length),
        botones: await page.$$eval('#vr-revisar, #va-validar, #vu-buscar, #vf-revisar', (xs) => xs.length),
        pestanas: await page.$$eval('.v2-pestanas a, .v2-pestanas button, [role="tab"]', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())),
      };
    }
    await ctx.close();
    return r;
  };
  salida.consulta = await mirar('VIEWER');
  salida.gestor = await mirar('AUDITOR');
  salida.pedidos = pedidos;
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def test_en_el_navegador_el_rol_de_consulta_no_tiene_validadores(motor_de_prueba):  # noqa: F811
    """Punto 8: la veía, y la mitad le contestaba «Se requiere rol AUDITOR o
    superior» después de escoger los archivos."""
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_CONSULTA, "validadores_consulta.js")
    assert s["errores"] == []
    consulta, gestor = s["consulta"], s["gestor"]
    assert consulta["enMenu"] == []
    for pantalla in ("validador", "validador-adres"):
        assert consulta[pantalla]["dice"].startswith("Esta pantalla es de trabajo"), consulta[
            pantalla
        ]
        assert "Con el rol de consulta no se validan archivos." in consulta[pantalla]["dice"]
        assert consulta[pantalla]["campos"] == 0 and consulta[pantalla]["botones"] == 0
    assert s["pedidos"] == []  # nada se le pide al motor de esas rutas

    assert len(gestor["enMenu"]) == 1 and gestor["enMenu"][0].startswith("Validadores")
    assert gestor["validador"]["campos"] == 3 and gestor["validador"]["botones"] == 2
    # Los FURIPS en TXT, y desde el 09-12-2026 el FUR y el de servicios en Excel.
    assert gestor["validador-adres"]["campos"] == 3 and gestor["validador-adres"]["botones"] == 2
    assert [p.split(" En prueba")[0] for p in gestor["validador"]["pestanas"]] == [
        "RIPS",
        "ADRES (FURIPS)",
    ]
