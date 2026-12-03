"""«Subir Excel» recibe el ZIP de COOSALUD y muestra el paquete (CO-32, Parte 1, 03-12-2026).

Yesid: «que todo esto no sea aparte que se integre bien con lo que ya tenemos hoy en el
motor». La misma casilla del libro de Cartera recibe el ZIP de VCO; el motor lo arma por
detrás y la pantalla muestra el paquete: cifras, la planilla de VCO verificada, los
plazos, las listas, de dónde salió la radicación, los archivos y «Volver a armar».

Se prueba de tres formas: el cableado por el texto; las funciones puras de la vista en
node; y de punta a punta en un navegador de verdad, con el motor de prueba: se sube el
ZIP por la página, sale el aviso de que falta la hoja de Cartera, se sube la hoja con
«Volver a armar» y la planilla queda en VERDE.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-entrada.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = JS.index(f"  function {nombre}(")
    return JS[i : JS.index("\n  }\n", i) + 5]


def test_la_casilla_recibe_el_zip_y_usa_las_rutas_del_paquete():
    assert 'accept=".xlsx,.xlsm,.zip"' in JS
    assert "/\\.(xlsx|xlsm|zip)$/i.test(archivo.name)" in JS
    for ruta in (
        "'/paquete/zip'",
        "'/paquete/archivo?ruta='",
        "'/paquete'",
        "'/paquete/vco'",
        "'/paquete/objeciones'",
        "'/paquete/base-dgh/buscar'",
        "'/paquete/objeciones/zip'",
        "'/paquete/objeciones/archivo?ruta='",
        "'/paquete/masivo'",
        "'/paquete/masivo/zip'",
        "'/paquete/masivo/archivo?ruta='",
        "'/paquete/gi'",
        "'/paquete/gi/archivo?ruta='",
        "'/paquete/al-pc'",
        "'/paquete/bandeja'",
    ):
        assert ruta.strip("'") in JS, ruta
    # El resultado de un paquete tiene su propia vista, y la del libro sigue igual.
    assert "if (esPaquete(d)) return pintarPaquete(cont, d);" in JS
    assert "Armando el paquete de COOSALUD (proceso " in JS
    assert "tag('Paquete COOSALUD', 'azul')" in JS


_ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var V2 = {
  num: function(n){ return String(n); },
  cop: function(v){ return '$ ' + v; },
  fechaDia: function(v){ return v ? 'DIA(' + v + ')' : '—'; },
  fechaHora: function(v){ return 'FH(' + v + ')'; },
  vacio: function(t, p){ return '<div class="vacio">' + t + ' · ' + p + '</div>'; },
  icono: function(n){ return '[' + n + ']'; },
  hoyISO: function(){ return '2026-12-03'; },
  tarjeta: function(t){ return '<div class="tarjeta" data-tono="' + (t.tono||'') + '"><b>' + t.etiqueta + '</b>:' + t.valor + '</div>'; }
};
"""


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    piezas = "".join(
        _funcion(n)
        for n in (
            "fechaHora",
            "tamano",
            "tag",
            "filasHtml",
            "loteActivo",
            "vcoHtml",
            "pasoObjeciones",
            "buscandoBase",
            "objecionesEnCurso",
            "nombreDeRuta",
            "bajarObj",
            "erroresDghHtml",
            "objecionesHtml",
            "pasoMasivo",
            "masivoEnCurso",
            "bajarMas",
            "masivoHtml",
            "giEnCurso",
            "pasoGi",
            "bajarGi",
            "giHtml",
            "bandejaEnCurso",
            "bandejaHtml",
            "preguntaDeLaBandeja",
            "alPcEnCurso",
            "alPcHtml",
            "pasosPaqueteHtml",
            "paqueteHtml",
        )
    )
    i = JS.index("  var NOMBRE_LOTE = {")
    piezas = JS[i : JS.index("\n  function loteActivo(", i)] + piezas
    j = JS.index("  var NOMBRE_TRABAJO = {")
    piezas = JS[j : JS.index("\n  function pasoObjeciones(", j)] + piezas
    k = JS.index("  var NOMBRE_GRUPO = {")
    piezas = JS[k : JS.index("\n  function pasoMasivo(", k)] + piezas
    r = subprocess.run(
        ["node", "-e", _ENTORNO + piezas + guion],
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _paquete(**cambios):
    resultado = {
        "fecha_cargue": "2026-11-26",
        "facturas": 4,
        "glosas": 7,
        "valor_glosado": 5800,
        "lotes": [{"nombre": "LOTE 01", "facturas": 4, "glosas": 7}],
        "respuestas": {"RE9502": 2, "RE9901": 3, "calidad_medicas": 1, "facturas_extemporaneas": 1},
        "radicacion": {
            "fuentes": [{"etiqueta": "Libro de Cartera PRC-1", "facturas": 3}],
            "con": 3,
            "sin": 1,
            "sin_lista": ["HUS560004"],
            "planilla": True,
        },
        "verificacion": {
            "verde": True,
            "glosas_portal": 7,
            "glosas_planilla": 7,
            "faltan": 0,
            "sobran": 0,
            "distintas": 0,
            "contestadas": 5,
            "lector_del_robot_glosas": 5,
        },
        "plazos": [{"grupo": "VENCEN EL 10-12-2026", "facturas": 2, "glosas": 4, "valor": 3800}],
        "listas": [
            {"numero": "1", "nombre": "VENCEN EL 10-12-2026", "facturas": 2, "archivo": "x"}
        ],
        "piloto": {"factura": "HUS560001", "glosas": 2},
        "soportes": 1,
        "calidad": {"glosas": 1, "facturas": 1, "primera_vence": "2026-12-11"},
        "archivos": [
            {
                "nombre": "LEEME.txt",
                "ruta": "LEEME.txt",
                "bytes": 2048,
                "que_es": "Qué es cada archivo",
            }
        ],
        "avisos": ["OJO: 1 factura con COPAGO"],
    }
    resultado.update(cambios)
    return {"estado": "TERMINADO", "archivo_bytes": 3000, "resultado": resultado}


def test_la_vista_dice_las_cifras_la_verificacion_y_lo_que_falta():
    r = _node(
        f"var D = {json.dumps(_paquete())};"
        "process.stdout.write(JSON.stringify({html: paqueteHtml(D), pasos: pasosPaqueteHtml(D)}));"
    )
    html = r["html"]
    assert "<b>Extemporáneas</b>:2" in html and "<b>A tiempo</b>:3" in html
    assert "<b>Planilla de VCO</b>:VERDE" in html
    # La factura sin radicación se nombra, y se dice por qué no va en ninguna lista.
    assert "1 factura(s) sin la radicación de Cartera." in html and "HUS560004" in html
    assert "Piloto: <b>HUS560001</b>" in html
    assert "Libro de Cartera PRC-1: <b>3</b> factura(s)" in html
    assert 'data-paq-archivo="LEEME.txt"' in html
    assert "OJO: 1 factura con COPAGO" in html
    assert "✓ Planilla de VCO" in r["pasos"] and "Verificada: VERDE" in r["pasos"]


def test_sin_planilla_o_en_rojo_lo_dice_arriba():
    sin = _node(
        f"var D = {json.dumps(_paquete(radicacion={'fuentes': [], 'con': 0, 'sin': 4, 'sin_lista': [], 'planilla': False}))};"
        "process.stdout.write(JSON.stringify({html: paqueteHtml(D)}));"
    )["html"]
    assert "No salió la planilla de VCO." in sin and "«Volver a armar»" in sin
    assert "<b>Planilla de VCO</b>:NO SALIÓ" in sin
    rojo = _node(
        "var D = "
        + json.dumps(
            _paquete(
                verificacion={
                    "verde": False,
                    "glosas_portal": 7,
                    "glosas_planilla": 6,
                    "faltan": 1,
                    "sobran": 0,
                    "distintas": 0,
                    "contestadas": 5,
                    "lector_del_robot_glosas": 4,
                }
            )
        )
        + ";process.stdout.write(JSON.stringify({html: paqueteHtml(D)}));"
    )["html"]
    assert "La planilla de VCO dio ROJO: no la use todavía." in rojo
    assert "faltan 1" in rojo


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const ZIP = process.argv[4];
const HOJA = process.argv[5];
const salida = { errores: [] };
(async () => {
  const nav = await chromium.launch();
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1366, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  await page.goto(BASE + '/?festivo=off&p=paq#/entrada');
  await page.waitForSelector('#eu-archivo', { state: 'attached', timeout: 30000 });
  salida.acepta = await page.getAttribute('#eu-archivo', 'accept');
  // 1. El ZIP, por la misma casilla del libro. No hay libro de Cartera en el motor.
  await page.setInputFiles('#eu-archivo', ZIP);
  await page.waitForSelector('#eu-resultado [aria-label="El paquete de COOSALUD"]', { timeout: 120000 });
  salida.primera = (await page.textContent('#eu-resultado')).replace(/\s+/g, ' ');
  // 2. «Volver a armar» con la hoja de Cartera.
  await page.click('#eu-paq-rearmar');
  await page.waitForSelector('#eu-rearmar');
  salida.fecha_en_la_ventana = await page.inputValue('#eu-rearmar input[name="fecha"]');
  await page.setInputFiles('#eu-rearmar input[name="hojas"]', HOJA);
  await page.click('#eu-rearmar button[type="submit"]');
  await page.waitForFunction(
    () => /Planilla de VCO\s*VERDE/.test((document.querySelector('#eu-resultado') || {}).textContent || ''),
    null, { timeout: 120000 });
  const caja = '#eu-resultado';
  salida.segunda = (await page.textContent(caja)).replace(/\s+/g, ' ');
  salida.tarjetas = await page.$$eval(caja + ' .stat-card-label', (xs) => xs.map((x) => x.textContent.trim()));
  salida.plazos = await page.$$eval('#eu-paq-plazos + .tbl-wrap tbody tr', (xs) => xs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  salida.listas = await page.$$eval('#eu-paq-listas + .tbl-wrap tbody tr', (xs) => xs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  salida.archivos = await page.$$eval('[data-paq-archivo]', (xs) => xs.map((x) => x.getAttribute('data-paq-archivo')));
  salida.en_la_lista = (await page.textContent('#eu-procesos')).replace(/\s+/g, ' ');
  // 3. «Mandar el piloto a VCO»: queda en la cola de Lotes (el robot del PC no corre aquí).
  await page.click('#eu-paq-vco');
  await page.waitForFunction(() => /El robot del PC tiene el lote/.test(document.querySelector('#eu-resultado').textContent), null, { timeout: 30000 });
  salida.vco = (await page.textContent('#eu-paq-vco-t + .tbl-wrap')).replace(/\s+/g, ' ');
  // 4. «Bajar todo» baja el ZIP de la entrega.
  const [descarga] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.click('#eu-paq-zip')]);
  salida.descarga = descarga.suggestedFilename();
  // 5. OBJECIONES para DGH: sin base no salen (CO-16); se sube la base y salen en VERDE.
  salida.sin_base = (await page.textContent('#eu-paq-obj-t')) + ' ' + (await page.$eval('#eu-paq-obj-t', (h) => h.parentElement.textContent)).replace(/\s+/g, ' ');
  await page.click('#eu-obj-subir');
  await page.waitForSelector('#eu-obj-base');
  await page.setInputFiles('#eu-obj-base input[name="base"]', process.argv[6]);
  await page.click('#eu-obj-base button[type="submit"]');
  await page.waitForSelector('[data-obj-archivo*="OBJECIONES COOSALUD"]', { timeout: 120000 });
  salida.objeciones = (await page.$eval('#eu-paq-obj-t', (h) => h.parentElement.textContent)).replace(/\s+/g, ' ');
  salida.pasos = (await page.textContent('.eu-pasos')).replace(/\s+/g, ' ');
  const [obj] = await Promise.all([
    page.waitForEvent('download', { timeout: 30000 }),
    page.click('[data-obj-archivo*="OBJECIONES COOSALUD"]'),
  ]);
  salida.descarga_objeciones = obj.suggestedFilename();
  // 6. El MASIVO para el Ing., con el export de SEGUIMIENTO (CO-25 a CO-30).
  await page.setInputFiles('#eu-mas-form input[name="export"]', process.argv[7]);
  await page.fill('#eu-mas-form input[name="fecha"]', '2026-12-10');
  await page.click('#eu-mas-form button[type="submit"]');
  await page.waitForSelector('[data-mas-archivo*="MASIVO COOSALUD"]', { timeout: 120000 });
  salida.masivo = (await page.$eval('#eu-paq-mas-t', (h) => h.parentElement.textContent)).replace(/\s+/g, ' ');
  salida.correo = await page.inputValue('#eu-mas-correo');
  const [mas] = await Promise.all([
    page.waitForEvent('download', { timeout: 30000 }),
    page.click('[data-mas-archivo*="MASIVO COOSALUD"]'),
  ]);
  salida.descarga_masivo = mas.suggestedFilename();
  salida.pasos_al_final = (await page.textContent('.eu-pasos')).replace(/\s+/g, ' ');
  // 7. El GI y su carpeta (CO-31): se escribe el GI y queda en la cola de Robots del PC.
  await page.fill('#eu-gi-form input[name="gi"]', 'gi 33 5701 2026');
  await page.click('#eu-gi-form button[type="submit"]');
  await page.waitForFunction(() => /En la cola del PC/.test(document.querySelector('#eu-paq-gi-t').parentElement.textContent), null, { timeout: 30000 });
  salida.gi = (await page.$eval('#eu-paq-gi-t', (h) => h.parentElement.textContent)).replace(/\s+/g, ' ');
  salida.gi_valor = await page.inputValue('#eu-gi-form input[name="gi"]');
  salida.gi_apagado = await page.$eval('#eu-gi-form button[type="submit"]', (b) => b.disabled);
  const [gi] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.click('[data-gi-archivo]')]);
  salida.descarga_gi = gi.suggestedFilename();
  salida.pasos_con_gi = (await page.textContent('.eu-pasos')).replace(/\s+/g, ' ');
  // 8. «Guardar en el PC» (CO-02): queda en la cola del robot del PC.
  await page.click('#eu-paq-al-pc');
  await page.waitForFunction(() => /En el PC \(CO-02\), trabajo #/.test(document.querySelector('#eu-paq-arch').parentElement.textContent), null, { timeout: 30000 });
  salida.al_pc = (await page.$eval('#eu-paq-arch', (h) => h.parentElement.textContent)).replace(/\s+/g, ' ');
  salida.al_pc_apagado = await page.$eval('#eu-paq-al-pc', (b) => b.disabled);
  if (process.argv[8]) {
    // Las fotos (FOTO_PAQUETE): las secciones de OBJECIONES y del MASIVO (la página tiene
    // su propio scroll, así que una foto de la página entera no las muestra).
    for (const [id, sufijo] of [['#eu-paq-obj-t', ''], ['#eu-paq-mas-t', '-masivo'], ['#eu-paq-gi-t', '-gi'], ['#eu-paq-ban-t', '-bandeja']]) {
      const sec = await page.evaluateHandle((s) => document.querySelector(s).parentElement, id);
      await sec.screenshot({ path: process.argv[8].replace(/\.png$/, sufijo + '.png') });
    }
  }
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); });
"""


def test_en_el_navegador_de_punta_a_punta(motor_de_prueba):  # noqa: F811
    import os

    from tests.test_services.test_paquete_coosalud import _libro_de_cartera, _zip_vco

    carpeta = motor_de_prueba["carpeta"]
    zip_vco = carpeta / "COOSALUD_25-11-2026.zip"
    zip_vco.write_bytes(_zip_vco())
    hoja = _libro_de_cartera(carpeta / "GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx")
    from tests.test_api.test_subir_excel_paquete_coosalud_api import _base_dgh

    base_dgh = carpeta / "DGReport.xlsx"
    base_dgh.write_bytes(_base_dgh())
    from tests.test_api.test_subir_excel_paquete_coosalud_api import _export_seguimiento

    export = carpeta / "SEGUIMIENTO.xlsx"
    export.write_bytes(_export_seguimiento())
    s = _guion_en_el_navegador(
        motor_de_prueba,
        _GUION,
        "paquete_coosalud.js",
        str(zip_vco),
        str(hoja),
        str(base_dgh),
        str(export),
        os.environ.get("FOTO_PAQUETE", ""),
    )
    assert s["errores"] == [], s["errores"]
    assert ".zip" in s["acepta"]
    # Sin libro de Cartera en el motor: el paquete sale, pero sin planilla (CO-04).
    assert "No salió la planilla de VCO." in s["primera"]
    assert "Paquete COOSALUD" in s["primera"]
    # Con la hoja: VERDE, con sus cifras, plazos, listas y archivos.
    assert s["fecha_en_la_ventana"]
    assert "Planilla de VCO" in s["tarjetas"]
    assert "Hoja subida con el paquete: GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx" in s["segunda"]
    assert "1 factura(s) sin la radicación de Cartera." in s["segunda"]
    assert s["plazos"] and s["listas"]
    assert "LEEME.txt" in s["archivos"]
    assert any(a.startswith("RESPUESTAS GLOSAS COOSALUD ") for a in s["archivos"])
    assert "Paquete COOSALUD" in s["en_la_lista"]
    assert s["descarga"].startswith("COOSALUD ") and s["descarga"].endswith(".zip")
    assert "Piloto: HUS560001" in s["vco"] and "En la cola" in s["vco"]
    # OBJECIONES: sin base no salen (CO-16); con la base, VERDE y se bajan (CO-18, CO-24).
    assert "sin base no se arma (CO-16)" in s["sin_base"]
    assert "DGReport.xlsx" in s["objeciones"] and "VERDE" in s["objeciones"]
    assert "1 factura(s) no están en la base de DGH" in s["objeciones"]
    assert "✓ OBJECIONES para DGH" in s["pasos"]
    # G-01: el nombre y el OBJECIONES llevan la fecha del cargue (la de la ventana).
    a, m, d = s["fecha_en_la_ventana"].split("-")
    assert s["descarga_objeciones"] == f"OBJECIONES COOSALUD {d}-{m}-{a} LOTE 01.xlsx"
    # El MASIVO: VERDE, con su correo para copiar (CO-30) y el archivo para bajar.
    assert (
        "VERDE" in s["masivo"] and "Calidad a tiempo sin respuesta médica (CO-29): 1" in s["masivo"]
    )
    assert s["correo"].startswith("Asunto: Cargue masivo trámite de objeciones - COOSALUD")
    assert "Buen día Ing. Nelson" in s["correo"]
    assert s["descarga_masivo"] == "MASIVO COOSALUD 10122026.xlsx"
    assert "✓ MASIVO para el Ing." in s["pasos_al_final"]
    # El GI: se usa como lo escribió (G-19), queda en la cola del PC y el Excel se baja.
    assert "GI GI-33-5701-2026 para 3 factura(s)" in s["gi"]
    assert "CONSECUTIVO DGH: 3 de 3, del export de SEGUIMIENTO del MASIVO." in s["gi"]
    assert "Robot del PC, trabajo #" in s["gi"] and "En la cola del PC" in s["gi"]
    assert s["gi_valor"] == "GI-33-5701-2026" and s["gi_apagado"] is True
    # El Excel de entrada lleva la fecha del cargue, la de la ventana (G-01).
    assert s["descarga_gi"] == f"3 FACTURAS COOSALUD {d}-{m}-{a}.xlsx"
    assert "GI y su carpetaEn el PC…" in s["pasos_con_gi"]
    # «Guardar en el PC»: en la cola del robot, y el botón se apaga mientras tanto.
    assert "En el PC (CO-02), trabajo #" in s["al_pc"] and "En la cola del PC" in s["al_pc"]
    assert s["al_pc_apagado"] is True


def _vco(**cambios):
    return _node(
        f"var D = {json.dumps(_paquete(**cambios))};"
        "process.stdout.write(JSON.stringify({html: vcoHtml(D.resultado)}));"
    )["html"]


def test_contestar_en_vco_va_por_partes_piloto_revision_y_resto():
    # Sin lotes: el botón del piloto, con su factura (CO-10).
    html = _vco()
    assert 'id="eu-paq-vco"' in html and "Mandar el piloto a VCO (HUS560001)" in html
    # Con el piloto en la cola: no hay botones, dice que el robot lo tiene.
    piloto = {
        "id": 7,
        "piloto": "HUS560001",
        "estado": "EN_COLA",
        "facturas": 1,
        "glosas": 2,
        "listas": 0,
        "pendientes": 1,
        "con_novedad": 0,
    }
    html = _vco(lotes_vco_vivos=[piloto])
    assert "El robot del PC tiene el lote <b>#7</b>" in html and "<button" not in html
    # Terminado el piloto: la casilla de revisión y el resto, apagado hasta marcarla.
    hecho = dict(piloto, estado="COMPLETADO", listas=1, pendientes=0)
    html = _vco(lotes_vco_vivos=[hecho])
    assert (
        'id="eu-paq-vco-revise"' in html
        and "Ya revisé en el portal la factura piloto HUS560001" in html
    )
    assert 'id="eu-paq-vco-resto" disabled' in html
    # Con el resto afuera: lo pendiente se ve en la cola de siempre.
    resto = {
        "id": 8,
        "piloto": None,
        "estado": "COMPLETADO_CON_PENDIENTES",
        "facturas": 3,
        "glosas": 5,
        "listas": 2,
        "pendientes": 0,
        "con_novedad": 1,
    }
    html = _vco(lotes_vco_vivos=[hecho, resto])
    assert 'href="#/radicar"' in html and "Terminado con pendientes" in html
    # Sin planilla en VERDE no se ofrece.
    html = _vco(verificacion={"verde": False})
    assert "Se manda cuando la planilla de VCO esté en VERDE." in html and "<button" not in html


def _obj(**objeciones):
    return _node(
        f"var D = {json.dumps(_paquete(objeciones=objeciones))};"
        "process.stdout.write(JSON.stringify({html: objecionesHtml(D.resultado), "
        "pasos: pasosPaqueteHtml(D), sigue: objecionesEnCurso(D.resultado)}));"
    )


_LOTE = {
    "nombre": "LOTE 01",
    "objeciones": "LOTE 01/OBJECIONES COOSALUD 26-11-2026 LOTE 01.xlsx",
    "revisar": "LOTE 01/REVISAR COOSALUD 26-11-2026 LOTE 01 (no se sube).xlsx",
    "facturas": 3,
    "facturas_lote": 4,
    "filas": 6,
    "valor": 4900,
    "completados": 2,
    "reubicados": 0,
    "ajustados": 1,
    "verde": True,
    "lineas": ["VERIFICADO …: VERDE"],
}


def test_objeciones_para_dgh_segun_como_va():
    # Sin base: lo dice (CO-16) y ofrece buscarla en el PC o subirla; no ofrece armar.
    r = _obj()
    assert "sin base no se arma (CO-16)" in r["html"]
    assert 'id="eu-obj-buscar"' in r["html"] and 'id="eu-obj-subir"' in r["html"]
    assert 'id="eu-obj-armar"' not in r["html"]
    assert "Falta la base de DGH" in r["pasos"] and r["sigue"] is False
    # El robot del PC la está buscando: el botón se apaga y la página pregunta sola.
    r = _obj(
        trabajo_base={"id": 9, "estado": "RECLAMADO", "progreso": "[2 min] Bases DGH halladas: 3"}
    )
    assert "trabajo #9: <b>El robot la está buscando</b>" in r["html"]
    assert 'id="eu-obj-buscar" disabled' in r["html"] and r["sigue"] is True
    # Armando: sin botones, dice en qué va.
    r = _obj(estado="ARMANDO", paso="Leyendo la base de DGH (DGReport.xlsx)…")
    assert "Armando los OBJECIONES…" in r["html"] and "<button" not in r["html"]
    assert r["sigue"] is True
    # No salieron: el motivo arriba.
    r = _obj(
        estado="ERROR",
        error="La base de DGH no sirve",
        base_actual={"nombre": "X.xlsx", "bytes": 10},
    )
    assert "No salieron los OBJECIONES." in r["html"] and "La base de DGH no sirve" in r["html"]
    assert 'id="eu-obj-armar"' in r["html"]


def test_objeciones_listos_con_verde_rojo_y_lo_que_falta():
    base = {"nombre": "DGReport.xlsx", "bytes": 4096}
    faltan = {
        "facturas": 1,
        "valor": 900,
        "desde": "HUS0000560004",
        "hasta": "HUS0000560004",
        "txt": "FALTAN EN LA BASE DE DGH (1).txt",
    }
    rojo = dict(
        _LOTE,
        nombre="LOTE 02",
        verde=False,
        lineas=["VERIFICADO …: ROJO, 1 error(es)", "  - regla 3: …"],
    )
    r = _obj(
        estado="LISTO",
        verde=False,
        base_actual=base,
        lotes=[_LOTE, rojo],
        faltan=faltan,
        no_seleccionables=["HUS0000560001"],
        sacar_no_seleccionables=False,
        errores_dgh=[
            {
                "archivo": "01 LOTE 02 ERRORES.xlsx",
                "lote": "LOTE 02",
                "no_asociados": 1,
                "no_seleccionables": 1,
            }
        ],
        leeme="LEEME OBJECIONES.txt",
    )
    html = r["html"]
    # El VERDE se baja; el ROJO no ofrece su OBJECIONES, solo el REVISAR, y dice por qué.
    assert html.count('data-obj-archivo="LOTE 01/OBJECIONES COOSALUD 26-11-2026 LOTE 01.xlsx"') == 1
    assert 'data-obj-archivo="LOTE 01/OBJECIONES' in html and ">ROJO<" in html
    assert "El LOTE 02 dio ROJO: no se sube a DGH (CO-24)." in html and "regla 3" in html
    assert "2 completados · 1 con valor ajustado" in html
    # CO-21: cuántas no están en la base, cuánto suman y qué rango bajar, con su lista.
    assert "1 factura(s) no están en la base de DGH</b> ($ 900)" in html
    assert 'data-obj-archivo="FALTAN EN LA BASE DE DGH (1).txt"' in html
    # DGH-01: las «no seleccionables» las saca el auditor, con la casilla.
    assert "lo ordena usted (DGH-01, DGH-14)" in html and 'name="sacar"' in html
    assert "<option>LOTE 01</option><option>LOTE 02</option>" in html
    assert (
        "01 LOTE 02 ERRORES.xlsx (LOTE 02): 1 servicio(s) que la cuenta no tiene · 1 no seleccionable(s)"
        in html
    )
    assert 'id="eu-obj-zip"' in html and 'id="eu-obj-armar"' in html
    assert "ROJO" in r["pasos"]
    # Con la orden dada, ya no hay casilla: se dice quién la dio.
    r = _obj(
        estado="LISTO",
        verde=True,
        base_actual=base,
        lotes=[_LOTE],
        orden_sacar_no_seleccionables={"por": "coord@hus.test", "en": "2026-12-03"},
    )
    assert 'name="sacar"' not in r["html"] and "la dio coord@hus.test" in r["html"]
    assert "✓ OBJECIONES para DGH" in r["pasos"] and "VERDE" in r["pasos"]


def _mas(**masivo):
    return _node(
        f"var D = {json.dumps(_paquete(masivo=masivo))};"
        "process.stdout.write(JSON.stringify({html: masivoHtml(D.resultado), "
        "pasos: pasosPaqueteHtml(D), sigue: masivoEnCurso(D.resultado)}));"
    )


def test_el_masivo_para_el_ing_segun_como_va():
    # Sin export: pide subirlo, y sin la radicación guardada, dice que vuelva a armar.
    r = _mas(con_radicacion=False)
    assert 'id="eu-mas-form"' in r["html"] and 'name="export" accept=".xlsx" required' in r["html"]
    assert "no tiene guardada su radicación de Cartera" in r["html"]
    assert "Falta el export de SEGUIMIENTO" in r["pasos"] and r["sigue"] is False
    # Con el export guardado no se exige subirlo otra vez.
    r = _mas(con_radicacion=True, export_actual={"nombre": "SEGUIMIENTO.xlsx", "bytes": 10})
    assert "ya está «SEGUIMIENTO.xlsx»" in r["html"] and "required/>" in r["html"]
    assert 'name="export" accept=".xlsx"/>' in r["html"]
    # Armando: sin formulario, dice en qué va y la página pregunta sola.
    r = _mas(estado="ARMANDO", paso="Leyendo el export…")
    assert "Armando el MASIVO…" in r["html"] and "eu-mas-form" not in r["html"]
    assert r["sigue"] is True
    # No salió: el motivo.
    r = _mas(estado="ERROR", error="Ningún concepto del export es de este paquete")
    assert "No salió el MASIVO." in r["html"] and "Ningún concepto" in r["html"]


def test_el_masivo_listo_con_su_correo_y_lo_que_no_va():
    archivo = {
        "nombre": "MASIVO COOSALUD 10122026.xlsx",
        "ruta": "MASIVO COOSALUD 10122026.xlsx",
        "facturas": 3,
        "conceptos": 6,
        "valor": 4900,
        "verde": True,
        "quejas": [],
    }
    r = _mas(
        estado="LISTO",
        verde=True,
        archivos=[archivo],
        extemporaneas=2,
        a_tiempo=3,
        calidad_sin_respuesta=1,
        no_van={"Sin fecha de radicación de la factura": 1},
        bandeja={
            "conceptos": 6,
            "en_la_bandeja": 2,
            "grupos": {"sin_analizar": 1, "respondida": 1},
        },
        correo="Asunto: Cargue masivo trámite de objeciones - COOSALUD",
        revisar_archivo="MASIVO COOSALUD 10122026 - REVISAR (no se sube).xlsx",
        leame="LEAME MASIVO.txt",
    )
    html = r["html"]
    assert 'data-mas-archivo="MASIVO COOSALUD 10122026.xlsx"' in html and ">VERDE<" in html
    assert "RE9502 (extemporáneas): <b>2</b>" in html and "(CO-29): <b>1</b>" in html
    assert "Sin fecha de radicación de la factura: 1" in html
    assert "están 2 de 6 conceptos: 1 sin analizar, 1 respondidas" in html
    assert "El MASIVO no los cambia: eso se hace en «La bandeja del motor», abajo (P-300)." in html
    assert 'id="eu-mas-correo"' in html and 'id="eu-mas-copiar"' in html
    assert "Volver a armar el MASIVO" in html and "✓ MASIVO para el Ing." in r["pasos"]
    # Un archivo en ROJO no se ofrece, se dice por qué y no hay correo.
    rojo = dict(archivo, verde=False, quejas=["2 Oid repetidos"])
    r = _mas(estado="LISTO", verde=False, archivos=[rojo], correo="Asunto: …")
    assert 'data-mas-archivo="MASIVO COOSALUD 10122026.xlsx"' not in r["html"]
    assert "salió en ROJO: no se manda." in r["html"] and "2 Oid repetidos" in r["html"]
    assert 'id="eu-mas-correo"' not in r["html"] and "ROJO" in r["pasos"]


def _gi(**gi):
    return _node(
        f"var D = {json.dumps(_paquete(gi=gi))};"
        "process.stdout.write(JSON.stringify({html: giHtml(D.resultado), "
        "pasos: pasosPaqueteHtml(D), sigue: giEnCurso(D.resultado)}));"
    )


_PEDIDO = {
    "gi": "GI-33-5701-2026",
    "excel": "3 FACTURAS COOSALUD 26-11-2026.xlsx",
    "facturas": 3,
    "sin_radicacion": 1,
    "con_consecutivo": 0,
    "pedido_por": "coord@hus.test",
    "pedido_en": "2026-12-03T15:00:00",
    "con_facturas": True,
    "resultado": None,
}


def test_el_gi_y_su_carpeta_segun_como_va():
    # Sin GI: el campo vacío y el botón; el paso dice qué falta.
    r = _gi(con_facturas=True)
    assert 'id="eu-gi-form"' in r["html"] and 'value=""' in r["html"]
    assert "Armar la carpeta del GI en el PC" in r["html"] and "se usa tal cual (G-19)" in r["html"]
    assert "GI y su carpeta" in r["pasos"] and "Falta el GI" in r["pasos"] and r["sigue"] is False
    # Un paquete armado antes de guardar lo de cada factura: lo dice y no deja pedirlo.
    r = _gi(con_facturas=False)
    assert "no tiene guardado lo de cada factura" in r["html"]
    assert '<button type="submit" class="btn-primary" disabled>' in r["html"]
    # En la cola del PC: el campo y el botón se apagan, y la página pregunta sola.
    r = _gi(**_PEDIDO, trabajo={"id": 12, "estado": "PENDIENTE", "progreso": "En cola"})
    html = r["html"]
    assert (
        "GI <b>GI-33-5701-2026</b> para <b>3</b> factura(s) (lo dio coord@hus.test el FH(2026-12-03T15:00:00)). "
        in html
    )
    assert "Va sin CONSECUTIVO DGH: no se ha subido el export de SEGUIMIENTO" in html
    assert "1 factura(s) sin la radicación de Cartera no llevan GI" in html
    assert (
        "trabajo #12: <b>En la cola del PC</b>" in html and "Esta parte se actualiza sola." in html
    )
    assert 'name="gi"' in html and "required disabled/>" in html
    assert 'data-gi-archivo="3 FACTURAS COOSALUD 26-11-2026.xlsx"' in html
    assert "En el PC…" in r["pasos"] and r["sigue"] is True
    r = _gi(**_PEDIDO, trabajo={"id": 12, "estado": "RECLAMADO", "progreso": "[1 min] 2 de 3"})
    assert "<b>El robot la está armando</b> · [1 min] 2 de 3" in r["html"] and r["sigue"] is True
    # Con error: lo dice, y deja volver a pedirlo.
    r = _gi(**_PEDIDO, trabajo={"id": 12, "estado": "ERROR", "error": "No encontré la carpeta"})
    assert "<b>Con error</b> · No encontré la carpeta" in r["html"]
    assert "No salió la carpeta" in r["pasos"] and r["sigue"] is False
    assert "required/>" in r["html"]


def test_el_gi_con_la_carpeta_hecha_dice_lo_que_quedo_sin_pantallazo():
    hecho = dict(
        _PEDIDO,
        con_consecutivo=3,
        resultado={
            "con": 2,
            "sin": 1,
            "sin_lista": ["HUS0000560003"],
            "revisar": 0,
            "carpeta_pc": "D:\\USUARIO CARTERA\\Documents\\GI-33-5701-2026",
            "pdf": "GI-33-5701-2026.pdf",
            "control": "FACTURAS DEL PROCESO 7_GI_CONTROL.xlsx",
            "excel_gi": "FACTURAS DEL PROCESO 7_GI.xlsx",
        },
    )
    r = _gi(**hecho, trabajo={"id": 12, "estado": "TERMINADO"})
    html = r["html"]
    assert "CONSECUTIVO DGH: 3 de 3" in html
    # PRI-02: el gestor no ve rutas: el nombre de la carpeta y dónde quedó.
    assert (
        "La carpeta <b>GI-33-5701-2026</b> quedó en el PC, dentro de «Documents», con "
        "<b>GI-33-5701-2026.pdf</b>" in html
    )
    assert "USUARIO CARTERA" not in html
    assert "Con pantallazo de cierre: <b>2</b> · sin él: <b>1</b>" in html
    # La que no tiene pantallazo se nombra, y se dice que el robot no inventa la fecha.
    assert "1 factura(s) sin pantallazo de cierre de VCO." in html and "HUS0000560003" in html
    assert "el robot no los inventa" in html
    assert 'data-gi-archivo="FACTURAS DEL PROCESO 7_GI_CONTROL.xlsx"' in html
    assert 'data-gi-archivo="FACTURAS DEL PROCESO 7_GI.xlsx"' in html
    assert "Volver a armar la carpeta del GI en el PC" in html
    assert "no copia la carpeta a Z: (P-12)" in html
    assert "✓ GI y su carpeta" in r["pasos"] and "GI-33-5701-2026 · 1 sin pantallazo" in r["pasos"]
    assert r["sigue"] is False
    # El cuerpo del paquete la incluye, y la nota de lo que sigue ya no la nombra.
    cuerpo = _node(
        f"var D = {json.dumps(_paquete(gi=hecho))};"
        "process.stdout.write(JSON.stringify({html: paqueteHtml(D)}));"
    )["html"]
    assert 'id="eu-paq-gi-t"' in cuerpo and "el GI y la carpeta." not in cuerpo
    # Lo suelto (Parte 6) está en el Centro de robots, con sus fichas.
    assert '<a href="#/automatizacion">Centro de robots</a>' in cuerpo


def _al_pc(**al_pc):
    return _node(
        f"var D = {json.dumps(_paquete(al_pc=al_pc))};"
        "process.stdout.write(JSON.stringify({html: alPcHtml(D.resultado), "
        "sigue: alPcEnCurso(D.resultado)}));"
    )


def test_guardar_en_el_pc_segun_como_va():
    # Sin pedirla: dice qué hace y dónde queda, sin la ruta (PRI-02).
    r = _al_pc(carpeta="COOSALUD 26-11-2026")
    assert (
        "en «COOSALUD 26-11-2026» (CO-02)" in r["html"]
        and "la copia del PC es la que queda" in r["html"]
    )
    assert "USUARIO CARTERA" not in r["html"] and r["sigue"] is False
    # En la cola, y el robot guardándolo: la página pregunta sola.
    r = _al_pc(
        carpeta="COOSALUD 26-11-2026",
        trabajo={"id": 21, "estado": "PENDIENTE", "progreso": "En cola"},
    )
    assert (
        "trabajo #21: <b>En la cola del PC</b> · En cola. Esta parte se actualiza sola."
        in r["html"]
    )
    assert r["sigue"] is True
    r = _al_pc(carpeta="COOSALUD 26-11-2026", trabajo={"id": 21, "estado": "RECLAMADO"})
    assert "<b>El robot lo está guardando</b>" in r["html"] and r["sigue"] is True
    # Terminó: lo que dijo el robot (la carpeta y cuántos archivos, sin la ruta).
    dijo = "Quedó en «COOSALUD 26-11-2026», dentro de «Documents»: 12 archivo(s) nuevo(s), 0 igual(es) y 0 cambiado(s)."
    r = _al_pc(
        carpeta="COOSALUD 26-11-2026", trabajo={"id": 21, "estado": "TERMINADO", "dijo": dijo}
    )
    assert "<b>Terminó</b> · Quedó en «COOSALUD 26-11-2026», dentro de «Documents»" in r["html"]
    assert r["sigue"] is False
    r = _al_pc(trabajo={"id": 21, "estado": "ERROR", "error": "El bot terminó con código 2"})
    assert "<b>Con error</b> · El bot terminó con código 2" in r["html"]


def _ban(**v):
    return _node(
        f"var D = {json.dumps(_paquete(anotar_bandeja=v))};"
        "process.stdout.write(JSON.stringify({html: bandejaHtml(D.resultado)}));"
    )["html"]


def test_la_bandeja_del_motor_segun_como_va():
    # Sin el MASIVO en VERDE no se ofrece: la respuesta sale de él (CO-25).
    html = _ban(puede=False)
    assert "Se anota cuando el MASIVO esté en VERDE" in html and "<button" not in html
    # Con el MASIVO y sin GI: quedan respondidas; con el GI, radicadas.
    html = _ban(puede=True, bandeja={"conceptos": 6, "en_la_bandeja": 6}, gi="")
    assert "En la bandeja están <b>6</b> de 6 conceptos del MASIVO." in html
    assert "Todavía sin GI: las glosas quedan respondidas." in html
    assert 'id="eu-ban-anotar"' in html and "Anotar en la bandeja" in html
    html = _ban(puede=True, bandeja={}, gi="", gi_pedido="GI-33-5701-2026")
    assert "El <b>GI-33-5701-2026</b> todavía no tiene su carpeta" in html
    html = _ban(puede=True, bandeja={}, gi="GI-33-5701-2026")
    assert "Con el <b>GI-33-5701-2026</b>" in html and "sale del reloj de Vencimientos" in html
    # Ya anotado: lo que hizo, y las facturas que no se radicaron por falta del pantallazo.
    # Anotando: sin botón, dice en qué va, y la página pregunta sola.
    html = _ban(
        puede=True,
        bandeja={},
        gi="",
        hecho={
            "estado": "ARMANDO",
            "paso": "Escribiendo la respuesta de VCO: 25 de 480 conceptos…",
        },
    )
    assert (
        "<b>Anotando en la bandeja…</b> Escribiendo la respuesta de VCO: 25 de 480 conceptos…"
        in html
    )
    assert "<button" not in html
    sigue = _node(
        f"var D = {json.dumps(_paquete(anotar_bandeja={'hecho': {'estado': 'ARMANDO'}}))};"
        "process.stdout.write(JSON.stringify(bandejaEnCurso(D.resultado)));"
    )
    assert sigue is True
    # Se cortó: lo dice, y deja volver a oprimir sin repetir lo ya anotado.
    html = _ban(
        puede=True,
        bandeja={},
        gi="",
        hecho={"estado": "ERROR", "error": "Se cortó mientras se anotaba (el motor se reinició)."},
    )
    assert (
        "No se terminó de anotar la bandeja." in html
        and "Lo que alcanzó a quedar no se repite" in html
    )
    assert "Volver a anotar en la bandeja" in html
    hecho = {
        "estado": "LISTO",
        "hecho_en": "2026-12-03T17:00:00",
        "hecho_por": "coord@hus.test",
        "escritos": 4,
        "radicadas": 1,
        "gi": "GI-33-5701-2026",
        "ya_escritos": 1,
        "para_las_medicas": 1,
        "sin_cierre": ["HUS0000560002"],
        "sin_cierre_total": 1,
    }
    html = _ban(puede=True, bandeja={}, gi="GI-33-5701-2026", hecho=hecho)
    assert (
        "<b>4</b> concepto(s) con la respuesta de VCO · <b>1</b> glosa(s) radicada(s) con el GI-33-5701-2026"
        in html
    )
    assert (
        "1 ya tenían escrito y no se tocaron" in html
        and "1 de calidad a tiempo, para las médicas" in html
    )
    assert "1 factura(s) sin pantallazo de cierre de VCO:" in html and "HUS0000560002" in html
    assert "no se inventa la fecha" in html and "Volver a anotar en la bandeja" in html


def test_la_ventana_dice_lo_que_va_a_hacer_antes_de_anotar():
    def pregunta(plan):
        return _node(
            f"process.stdout.write(JSON.stringify(preguntaDeLaBandeja({json.dumps(plan)})));"
        )

    assert pregunta({"a_escribir": 0, "a_radicar": 0}) is None
    texto = pregunta(
        {
            "a_escribir": 4,
            "a_radicar": 1,
            "gi": "GI-33-5701-2026",
            "ya_escritos": 1,
            "para_las_medicas": 1,
            "sin_cierre_total": 1,
        }
    )
    assert texto.startswith(
        "Se escribe la respuesta de VCO en 4 concepto(s) de la bandeja, y quedan radicadas con el GI-33-5701-2026 1 glosa(s)."
    )
    assert "1 ya tienen escrito y no se tocan." in texto and texto.endswith("¿Seguir?")
