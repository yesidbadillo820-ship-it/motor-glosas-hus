"""«Preparar paquete de radicación» en la pantalla (17-11-2026, RF-17).

Yesid, 17-11-2026: «Cuando seleccione una factura o un grupo de facturas, debe
poder solicitar: Preparar paquete de radicación», y «No declares una
funcionalidad terminada si solamente existe el botón o la interfaz y todavía no
está conectada al proceso real».

Por eso esta prueba no arma respuestas: abre la página en un navegador de
verdad contra el motor de verdad, sobre un servidor de carpetas inventado
(`navegador/motor_de_los_paquetes.py`). El informe se arma con el botón de la
pantalla, el paquete se prepara con el botón de la pantalla, y después se mira
en el disco lo que quedó: la copia organizada, el comprimido y la validación, y
que los originales siguen iguales.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest

from test_la_pagina_se_recarga_sola import (
    NAVEGADOR,
    _guion_en_el_navegador,
    _modulos_de_node,
)

RAIZ = Path(__file__).resolve().parents[2]
ASISTENTE = (RAIZ / "static" / "v2" / "v2-asistente-radicacion.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
E_ASMET = "ASMET SALUD EPS S.A.S"


# ── Por el texto: lo que se ve sin abrir el navegador ───────────────────────


def test_el_boton_esta_conectado_a_las_rutas_del_motor():
    for ruta in (
        "api('/radicacion-y/asistente/paquete', { method: 'POST'",
        "'/radicacion-y/asistente/paquete/estado'",
        "'/radicacion-y/asistente/paquete/de/'",
        "'/radicacion-y/asistente/paquete/zip?'",
        "'/radicacion-y/asistente/paquete/validacion?'",
        "'/radicacion-y/asistente/paquete/informe?'",
        "'/radicacion-y/asistente/paquete/todo?'",
    ):
        assert ruta in ASISTENTE, ruta


def test_dice_lo_que_hace_y_lo_que_no():
    for texto in (
        "Preparar paquete de radicación",
        "Preparar paquete de las marcadas",
        "Los originales de Y: no se tocan y nada se envía a la entidad.",
        "Armar de nuevo desde Y:",
        "se pierde lo que se le haya cambiado a mano al paquete",
        "Bajar el comprimido",
        "Bajar la validación (Excel)",
        "Bajar el informe de validación",
        "Bajar todo (ZIP)",
    ):
        assert texto in ASISTENTE, texto


def test_el_tope_de_la_pantalla_es_el_del_motor():
    from app.services import paquete_radicacion as pr

    assert f"var TOPE_DE_PAQUETES = {pr.TOPE_FACTURAS};" in ASISTENTE


def test_tiene_su_estilo():
    for clase in (".ar-preparar ", ".ar-lote ", ".ar-lote-res ", ".ar-casilla ", ".ar-prep-ya "):
        assert clase in CSS, clase


# ── En el navegador, contra el motor de verdad ──────────────────────────────


def _huellas(raiz: Path) -> dict[str, str]:
    return {
        str(p.relative_to(raiz)): hashlib.sha1(p.read_bytes()).hexdigest()
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    }


@pytest.fixture(scope="module")
def motor_de_los_paquetes(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    carpeta = tmp_path_factory.mktemp("paquetes_pantalla")
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    motor = subprocess.Popen(
        # Puerto 0: el sistema escoge uno libre y el motor escribe cuál fue.
        [sys.executable, str(NAVEGADOR / "motor_de_los_paquetes.py"), str(carpeta), "0"],
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        aviso = carpeta / "puerto.txt"
        limite = time.time() + 300
        while time.time() < limite:
            if motor.poll() is not None:
                pytest.fail("el motor de prueba se cerró al arrancar")
            try:
                base = f"http://127.0.0.1:{int(aviso.read_text(encoding='utf-8'))}"
                urllib.request.urlopen(base + "/", timeout=5)
                if (carpeta / "clave.txt").exists():
                    break
            except Exception:
                time.sleep(1)
        else:
            pytest.fail("el motor de prueba no arrancó en 5 minutos")
        yield {"base": base, "carpeta": carpeta, "modulos": modulos, "entorno": entorno}
    finally:
        motor.terminate()
        try:
            motor.wait(timeout=20)
        except subprocess.TimeoutExpired:  # pragma: no cover
            motor.kill()


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const limpio = (t) => String(t || '').replace(/\s+/g, ' ').trim();
async function entrar(nav, usuario) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: usuario, password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.stack || e.message)));
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
async function abrir(page, numero) {
  await page.fill('#ar-numero', numero);
  await page.click('#ar-buscar button');
  await page.waitForSelector('.ar-ventana #ar-preparar-btn', { timeout: 30000 });
}
async function cerrar(page) {
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('.ar-ventana'), null, { timeout: 5000 });
}
async function bajar(page, selector) {
  const [bajada] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.click(selector)]);
  return bajada.suggestedFilename();
}
const partes = (xs) => xs.map((x) => ({
  titulo: x.querySelector('summary').textContent.trim(), abierto: x.open,
  renglones: [...x.querySelectorAll('li')].map((l) => l.textContent.replace(/\s+/g, ' ').trim()),
}));
(async () => {
  const nav = await chromium.launch();
  const page = await entrar(nav, 'coordinador@prueba.local');
  await page.goto(BASE + '/?festivo=off&p=pq#/plazos');
  await page.waitForSelector('#ar #ar-generar', { timeout: 30000 });
  await page.click('#ar-generar');
  await page.waitForSelector('#ar .ar-grupos', { timeout: 240000 });

  // 1. Una factura: de «Revisar soportes» a su paquete.
  await abrir(page, '920001');
  salida.caja = limpio(await page.textContent('#ar-preparar'));
  salida.puede = await page.$eval('#ar-preparar-btn', (x) => !x.disabled);
  salida.de_nuevo_escondido = await page.$eval('#ar-de-nuevo-l', (x) => getComputedStyle(x).display === 'none');
  await page.click('#ar-preparar-btn');
  await page.waitForSelector('#ar-preparar-resultado .ar-paquete', { timeout: 60000 });
  salida.estado = limpio(await page.textContent('#ar-preparar-resultado .ar-paquete-estado'));
  salida.resultado = limpio(await page.textContent('#ar-preparar-resultado'));
  salida.carpeta = await page.$eval('#ar-preparar-resultado .ar-prep-carpeta [data-copiar]', (x) => x.getAttribute('data-copiar'));
  salida.partes = await page.$$eval('#ar-preparar-resultado details.ar-prep-parte', partes);
  salida.de_nuevo_visible = await page.$eval('#ar-de-nuevo-l', (x) => getComputedStyle(x).display !== 'none');
  await page.waitForFunction(() => !document.querySelector('#ar-preparar-btn').disabled, null, { timeout: 10000 });
  salida.avance_escondido = await page.$eval('#ar-preparar-avance', (x) => getComputedStyle(x).display === 'none');
  salida.zip = await bajar(page, '#ar-preparar-resultado [data-bajar-zip]');
  salida.validacion = await bajar(page, '#ar-preparar-resultado [data-bajar-validacion]');
  await cerrar(page);

  // 2. Al volver a abrirla, dice lo que quedó la última vez, leído de su carpeta.
  await abrir(page, '920001');
  await page.waitForSelector('#ar-preparar-resultado .ar-prep-ya', { timeout: 30000 });
  salida.ya = limpio(await page.textContent('#ar-preparar-resultado'));
  salida.ya_botones = await page.$$eval('#ar-preparar-resultado .ar-prep-botones button', (xs) => xs.map((x) => x.textContent.trim()));
  salida.ya_de_nuevo = await page.$eval('#ar-de-nuevo-l', (x) => getComputedStyle(x).display !== 'none');
  await cerrar(page);

  // 3. La que no tiene el CUV: incompleta y sin comprimido.
  await abrir(page, '920003');
  await page.click('#ar-preparar-btn');
  await page.waitForSelector('#ar-preparar-resultado .ar-paquete', { timeout: 60000 });
  salida.incompleta = limpio(await page.textContent('#ar-preparar-resultado'));
  salida.incompleta_estado = limpio(await page.textContent('#ar-preparar-resultado .ar-paquete-estado'));
  salida.incompleta_sin_zip = (await page.$('#ar-preparar-resultado [data-bajar-zip]')) === null;
  salida.incompleta_validacion = (await page.$('#ar-preparar-resultado [data-bajar-validacion]')) !== null;
  salida.incompleta_partes = await page.$$eval('#ar-preparar-resultado details.ar-prep-parte', partes);
  await cerrar(page);

  // 4. La que no ha llegado a Y: no tiene con qué armarse.
  await abrir(page, '920011');
  salida.sin_archivos_boton = await page.$eval('#ar-preparar-btn', (x) => x.disabled);
  salida.sin_archivos = limpio(await page.textContent('#ar-preparar'));
  await cerrar(page);

  // 5. Varias de una vez, desde la lista.
  await page.click('#ar [data-ver="MAL_NOMBRADOS"]:not(.ar-chip)');
  await page.waitForSelector('#ar-resultados table', { timeout: 30000 });
  salida.lote_antes = limpio(await page.textContent('#ar-lote-cuenta'));
  salida.lote_apagado = await page.$eval('#ar-lote-btn', (x) => x.disabled);
  salida.de_la_lista = await page.$$eval('#ar-resultados tbody tr td:nth-child(2)', (xs) => xs.map((x) => x.childNodes[0].textContent.trim()));
  await page.check('#ar-resultados [data-marcar="HUS920001"]');
  salida.lote_una = limpio(await page.textContent('#ar-lote-cuenta'));
  await page.check('#ar-marcar-todas');
  salida.lote_todas = limpio(await page.textContent('#ar-lote-cuenta'));
  salida.lote_prendido = await page.$eval('#ar-lote-btn', (x) => !x.disabled);
  await page.click('#ar-lote-btn');
  await page.waitForSelector('#ar-lote-resultado .ar-lote-res', { timeout: 120000 });
  salida.lote = limpio(await page.textContent('#ar-lote-resultado .ar-lote-res-cabeza'));
  salida.lote_filas = await page.$$eval('#ar-lote-resultado tbody tr', (xs) => xs.map((x) => [...x.querySelectorAll('td')].slice(0, 4).map((t) => t.textContent.replace(/\s+/g, ' ').trim())));
  salida.lote_botones = await page.$$eval('#ar-lote-resultado tbody tr', (xs) => xs.map((x) => [...x.querySelectorAll('button')].map((b) => b.textContent.trim())));
  salida.lote_informe = await bajar(page, '#ar-lote-informe');
  salida.lote_todo = await bajar(page, '#ar-lote-todo');
  // Las marcas siguen ahí después de preparar, y se pueden quitar.
  salida.siguen_marcadas = await page.$$eval('#ar-resultados [data-marcar]', (xs) => xs.every((x) => x.checked));
  await page.click('#ar-lote-quitar');
  salida.sin_marcas = limpio(await page.textContent('#ar-lote-cuenta'));
  salida.ninguna_marcada = await page.$$eval('#ar-resultados [data-marcar]', (xs) => xs.every((x) => !x.checked));
  // Del resultado se abre la factura.
  await page.click('#ar-lote-resultado [data-factura="HUS920005"]');
  await page.waitForSelector('#ar-preparar-resultado .ar-prep-ya', { timeout: 30000 });
  salida.de_lote_a_factura = limpio(await page.textContent('.ar-ventana .v2-ventana-cabeza h2'));
  salida.incompleta_ya = limpio(await page.textContent('#ar-preparar-resultado'));
  if (process.argv[4]) await page.screenshot({ path: process.argv[4] + '_factura.png' });
  await cerrar(page);

  // 6. En una pantalla más angosta nada se sale.
  await page.setViewportSize({ width: 1024, height: 800 });
  salida.desborda = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
  if (process.argv[4]) await page.screenshot({ path: process.argv[4] + '_lista.png', fullPage: true });
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); });
"""


@pytest.fixture(scope="module")
def pantalla(motor_de_los_paquetes):
    servidor = motor_de_los_paquetes["carpeta"] / "servidor"
    antes = _huellas(servidor)
    foto = os.environ.get("FOTO_PAQUETES", "")
    s = _guion_en_el_navegador(motor_de_los_paquetes, _GUION, "paquetes.js", foto)
    s["originales_iguales"] = _huellas(servidor) == antes and len(antes) > 30
    s["paquetes"] = motor_de_los_paquetes["carpeta"] / "RADICACION"
    return s


def test_sin_errores_en_la_pagina(pantalla):
    assert pantalla["errores"] == []


def test_la_ventana_de_la_factura_ofrece_preparar_su_paquete(pantalla):
    assert pantalla["puede"] is True
    assert "Paquete de radicación" in pantalla["caja"]
    assert "Los originales de Y: no se tocan y nada se envía a la entidad." in pantalla["caja"]
    # «Armar de nuevo» solo se ofrece cuando ya hay un paquete.
    assert pantalla["de_nuevo_escondido"] is True


def test_el_boton_prepara_el_paquete_de_verdad(pantalla):
    assert pantalla["estado"] == "COMPLETO"
    assert pantalla["avance_escondido"] is True
    carpeta = pantalla["paquetes"] / E_ASMET / "2026-11-04" / "HUS920001"
    assert Path(pantalla["carpeta"]) == carpeta
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "EPI_900006037_HUS920001.pdf",
        "HEV_900006037_HUS920001.pdf",
        "HUS920001.pdf",
        "RIPS_CUV_HUS920001.json",
        "RIPS_HUS920001.json",
        "ad0900006037000920001.xml",
    ]
    with zipfile.ZipFile(carpeta.parent / "ZIP" / "900006037_HUS920001.zip") as z:
        assert sorted(z.namelist()) == [
            "EPI_900006037_HUS920001.pdf",
            "HEV_900006037_HUS920001.pdf",
            "HUS920001.pdf",
        ]
    assert (carpeta.parent / "_MOTOR_NO_SUBIR" / "VALIDACION_HUS920001.xlsx").is_file()


def test_dice_que_cambio_y_que_pide_la_entidad(pantalla):
    r = pantalla["resultado"]
    assert "El comprimido: 900006037_HUS920001.zip, con 3 archivos." in r
    assert "Con el nombre y el contenido que pide ASMET SALUD en su instructivo." in r
    assert "Se copió de Y: lo que hay ahora de esta factura. Los originales no se tocaron." in r
    cambios, instructivo = pantalla["partes"]
    assert cambios["titulo"] == "Lo que el motor cambió en la copia (2)" and cambios["abierto"]
    assert any(
        t.startswith("EPI_900006037_ HUS920001.pdf → EPI_900006037_HUS920001.pdf")
        for t in cambios["renglones"]
    )
    assert any("no recibe extensiones en mayúscula" in t for t in cambios["renglones"])
    assert instructivo["titulo"] == "Lo que pide ASMET SALUD, según su instructivo"
    assert not instructivo["abierto"]
    assert any("validador de RIPS" in t for t in instructivo["renglones"])


def test_el_comprimido_y_la_validacion_se_bajan_con_su_nombre(pantalla):
    assert pantalla["zip"] == "900006037_HUS920001.zip"
    assert pantalla["validacion"] == "VALIDACION_HUS920001.xlsx"
    assert pantalla["de_nuevo_visible"] is True


def test_al_volver_a_abrir_la_factura_dice_lo_que_quedo(pantalla):
    assert "Esto es lo que quedó la última vez" in pantalla["ya"]
    assert "lo pidió COORDINADOR DE PRUEBA" in pantalla["ya"]
    assert "COMPLETO" in pantalla["ya"]
    assert pantalla["ya_botones"] == ["Bajar el comprimido", "Bajar la validación (Excel)"]
    assert pantalla["ya_de_nuevo"] is True


def test_la_incompleta_no_sale_completa_ni_con_comprimido(pantalla):
    """«No debe marcar como completo un paquete que tenga documentos
    obligatorios pendientes»."""
    assert pantalla["incompleta_estado"] == "INCOMPLETO"
    assert "Le falta: CUV." in pantalla["incompleta"]
    assert (
        "No se armó el comprimido: al paquete le falta algo obligatorio."
        in (pantalla["incompleta"])
    )
    assert pantalla["incompleta_sin_zip"] is True
    assert pantalla["incompleta_validacion"] is True
    dia = pantalla["paquetes"] / "CAJA DE COMPENSACION FAMILIAR COMPENSAR" / "2026-11-04"
    assert (dia / "HUS920003").is_dir() and not (dia / "ZIP").exists()
    cambios = pantalla["incompleta_partes"][0]
    assert cambios["renglones"][0].startswith("HUS920003.pdf → FV_900006037_HUS920003.pdf")


def test_la_que_no_ha_llegado_a_y_no_se_puede_preparar_y_dice_por_que(pantalla):
    assert pantalla["sin_archivos_boton"] is True
    assert "En Y: no hay archivos con el número de esta factura" in pantalla["sin_archivos"]


def test_desde_la_lista_se_preparan_varias_de_una_vez(pantalla):
    assert pantalla["lote_antes"] == "Marque las facturas para preparar su paquete de radicación."
    assert pantalla["lote_apagado"] is True
    # La 920008 y la 920009 están aquí porque un soporte de cada una está
    # guardado en la carpeta de otra factura.
    assert sorted(pantalla["de_la_lista"]) == ["HUS920001", "HUS920005", "HUS920008", "HUS920009"]
    assert pantalla["lote_una"].startswith("1 factura marcada.")
    assert pantalla["lote_todas"].startswith("4 facturas marcadas.")
    assert "los originales de Y: no se tocan y nada se envía" in pantalla["lote_todas"]
    assert pantalla["lote_prendido"] is True
    assert "Se prepararon 4 paquetes: 1 completo 2 para revisar 1 incompleto" in pantalla["lote"]
    assert "Nada se envió a ninguna entidad." in pantalla["lote"]
    filas = {f[0]: f for f in pantalla["lote_filas"]}
    assert filas["HUS920001"][1:] == [E_ASMET, "COMPLETO", "Nada."]
    assert filas["HUS920005"][1:] == [E_ASMET, "INCOMPLETO", "Le falta: RIPS."]
    assert filas["HUS920008"][2] == "PARA REVISAR"
    assert "en Y: está guardado en la carpeta de la HUS920009" in filas["HUS920008"][3]
    botones = dict(zip([f[0] for f in pantalla["lote_filas"]], pantalla["lote_botones"]))
    assert botones["HUS920001"] == ["Comprimido", "Validación", "Revisar soportes"]
    # La incompleta no tiene comprimido que bajar.
    assert botones["HUS920005"] == ["Validación", "Revisar soportes"]


def test_el_pedido_se_baja_con_su_informe_y_todo_junto(pantalla):
    assert pantalla["lote_informe"] == "VALIDACION_DE_PAQUETES_2026-11-04.xlsx"
    assert pantalla["lote_todo"] == "PAQUETES_DE_RADICACION_2026-11-04.zip"
    # La lista del día para el radicador (RF-10) trae también estos paquetes.
    dia = pantalla["paquetes"] / E_ASMET / "2026-11-04"
    assert len(list(dia.glob("LISTA_PARA_RADICAR_*.xlsx"))) == 1


def test_las_marcas_se_conservan_y_se_quitan(pantalla):
    assert pantalla["siguen_marcadas"] is True
    assert pantalla["sin_marcas"] == "Marque las facturas para preparar su paquete de radicación."
    assert pantalla["ninguna_marcada"] is True


def test_del_resultado_se_pasa_a_la_factura(pantalla):
    assert pantalla["de_lote_a_factura"] == "Revisar soportes · HUS920005"
    assert "INCOMPLETO" in pantalla["incompleta_ya"]
    assert "Le falta: RIPS." in pantalla["incompleta_ya"]


def test_los_originales_quedan_como_estaban(pantalla):
    """«Tampoco debe modificar ni eliminar los archivos originales»."""
    assert pantalla["originales_iguales"] is True


def test_cabe_en_una_pantalla_angosta(pantalla):
    assert pantalla["desborda"] is False
