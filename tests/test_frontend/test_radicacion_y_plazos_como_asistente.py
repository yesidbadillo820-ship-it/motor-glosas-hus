"""«Radicación y plazos» como asistente de trabajo: la pantalla (17-11-2026, RF-16).

Yesid, 17-11-2026: «Quiero que el usuario pueda pasar de un indicador a la lista
concreta de facturas afectadas y de ahí a una acción útil. Evita tablas enormes
como primera pantalla», «Los indicadores estadísticos pueden seguir existiendo,
pero deben tener una jerarquía visual secundaria frente a las tareas», y «No
declares una funcionalidad terminada si solamente existe el botón o la interfaz
y todavía no está conectada al proceso real».

Por eso esta prueba no arma respuestas: abre la página en un navegador de
verdad contra el motor de verdad, sobre un servidor de carpetas inventado
(`navegador/motor_del_asistente.py`). El informe se arma con el botón de la
pantalla, y de ahí sale todo lo demás: lo que hay que resolver, la lista de
cada cosa con sus filtros y sus páginas, la factura documento por documento y
el Excel.

Lo que depende del día en que corra la prueba (qué factura está «a tiempo») no
se mira aquí: eso lo prueban, con el día fijo, las pruebas del servicio.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from test_la_pagina_se_recarga_sola import (
    NAVEGADOR,
    _guion_en_el_navegador,
    _modulos_de_node,
)

RAIZ = Path(__file__).resolve().parents[2]
V2_HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
PANTALLAS = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")
ASISTENTE = (RAIZ / "static" / "v2" / "v2-asistente-radicacion.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


# ── Por el texto: lo que se ve sin abrir el navegador ───────────────────────


def test_la_pagina_carga_el_asistente_antes_de_la_pantalla_que_lo_usa():
    asistente = '<script src="/static/v2/v2-asistente-radicacion.js"></script>'
    assert asistente in V2_HTML
    assert V2_HTML.index(asistente) < V2_HTML.index('<script src="/static/v2/v2-pantallas.js">')
    assert "V2.asistenteRadicacion = { montar: montar, abrirFactura: abrirFactura };" in ASISTENTE
    assert "V2.asistenteRadicacion.montar(cont.querySelector('#ar')" in PANTALLAS


def test_el_asistente_va_arriba_y_las_cifras_plegadas_debajo():
    """«No elimines información importante: reorganízala»."""
    plazos = PANTALLAS[PANTALLAS.index("  function plazos(cont, params) {") :]
    plazos = plazos[: plazos.index("\n  }\n")]
    orden = [
        plazos.index('id="ar"'),
        plazos.index('<details class="v2-caja rd-plegado" id="rd-plegado">'),
        plazos.index("Lo que vence"),
        plazos.index("Cola del robot de radicación"),
    ]
    assert orden == sorted(orden)
    # Las cifras siguen todas: el mismo cuerpo de antes, adentro del plegado.
    for bloque in ("evidenciaDeLoRadicado(", "recorridoCompleto(", "pendienteDeRadicar("):
        assert bloque in PANTALLAS


def test_un_solo_boton_para_actualizar_el_informe():
    """Los dos botones de antes: «Actualizar el informe» pasa al asistente (uno
    solo para lo mismo) y el del Excel dice lo que es."""
    assert PANTALLAS.count("'/radicacion-y/generar'") == 0
    assert ASISTENTE.count("'/radicacion-y/generar'") == 1
    assert "'Actualizar el informe' : 'Armar el informe'" in ASISTENTE
    assert "Bajar el informe completo (Excel)" in PANTALLAS
    assert "'Bajar el Excel</button>'" not in PANTALLAS


def test_cada_cosa_lleva_a_su_lista_y_a_su_excel():
    for ruta in (
        "'/radicacion-y/asistente'",
        "'/radicacion-y/asistente/facturas?'",
        "'/radicacion-y/asistente/facturas/excel?'",
        "'/radicacion-y/asistente/factura/'",
    ):
        assert ruta in ASISTENTE, ruta
    for boton in ("Ver las facturas", "Descargar el listado", "Revisar soportes", "Copiar la ruta"):
        assert boton in ASISTENTE, boton


def test_la_pantalla_no_dice_que_cambia_nada():
    """En Y: solo se lee: los nombres propuestos son una guía. Lo único que se
    le pide al motor que haga es actualizar el informe y, desde el 17-11-2026
    (RF-17), preparar el paquete, que es una copia aparte."""
    assert "En Y: no se cambió nada: los nombres propuestos son una guía." in ASISTENTE
    assert ASISTENTE.count("method: 'POST'") == 2
    assert "api('/radicacion-y/asistente/paquete', { method: 'POST'" in ASISTENTE
    assert "Nada de esto envía ni cambia nada en Y:." in ASISTENTE
    for verbo in ("method: 'DELETE'", "method: 'PUT'", "method: 'PATCH'"):
        assert verbo not in ASISTENTE


def test_tiene_su_estilo_con_las_variables_de_la_pagina():
    for clase in (".ar-item", ".ar-frase", ".ar-chip", ".ar-oblig", ".ar-paquete", ".rd-plegado"):
        assert clase + " " in CSS or clase + "{" in CSS or clase + " >" in CSS, clase
    estilos = CSS[CSS.index("/* ── Radicación y plazos como asistente") :]
    estilos = estilos[: estilos.index("/* 04-11-2026 (RF-10)")]
    assert "var(--st-verde)" in estilos and "var(--border)" in estilos
    # Lo escondido con «hidden» no se ve aunque su clase le ponga display.
    assert ".ar [hidden], .ar-ventana [hidden] { display: none !important; }" in estilos


# ── En el navegador, contra el motor de verdad ──────────────────────────────


@pytest.fixture(scope="module")
def motor_del_asistente(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    carpeta = tmp_path_factory.mktemp("asistente_pantalla")
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    motor = subprocess.Popen(
        # Puerto 0: el sistema escoge uno libre y el motor escribe cuál fue.
        [sys.executable, str(NAVEGADOR / "motor_del_asistente.py"), str(carpeta), "0"],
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
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
(async () => {
  const nav = await chromium.launch();
  const page = await entrar(nav, 'coordinador@prueba.local');
  await page.goto(BASE + '/?festivo=off&p=ar#/plazos');
  await page.waitForSelector('#ar #ar-generar', { timeout: 30000 });

  // 1. Sin informe: lo dice, y el botón es el de armarlo.
  salida.sin_informe = limpio(await page.textContent('#ar'));
  salida.boton_antes = limpio(await page.textContent('#ar-generar'));
  // El informe se arma de verdad, con el botón.
  await page.click('#ar-generar');
  await page.waitForSelector('#ar .ar-grupos', { timeout: 240000 });
  salida.boton_despues = limpio(await page.textContent('#ar-generar'));
  salida.subtitulo = limpio(await page.textContent('#ar .v2-caja-titulo p'));
  salida.grupos = await page.$$eval('#ar .ar-grupo-t .v2-tag', (xs) => xs.map((x) => x.textContent.trim()));
  salida.frases = await page.$$eval('#ar .ar-frase', (xs) => xs.map((x) => x.childNodes[0].textContent.trim()));
  salida.tablas_de_entrada = await page.$$eval('#ar table', (xs) => xs.length);
  salida.cada_una_con_su_accion = await page.$$eval('#ar .ar-item', (xs) =>
    xs.every((x) => x.querySelector('[data-ver]') && x.querySelector('[data-excel]') && x.querySelector('.ar-que-hacer').textContent.trim()));
  salida.cifras_plegadas = await page.$eval('#rd-plegado', (x) => !x.open);
  salida.sin_boton_viejo = (await page.$('#rd-generar')) === null;

  // 2. De la cifra a la lista.
  await page.click('#ar [data-ver="POR_ACLARAR"]:not(.ar-chip)');
  await page.waitForSelector('#ar-resultados table', { timeout: 30000 });
  salida.lista_titulo = limpio(await page.textContent('#ar-lista-t'));
  salida.lista_que_hacer = limpio(await page.textContent('#ar-lista-que'));
  salida.lista_cuenta = limpio(await page.textContent('#ar-resultados .ar-cuenta'));
  salida.filas_pagina_1 = await page.$$eval('#ar-resultados tbody tr', (xs) => xs.length);
  salida.paginas = limpio(await page.textContent('#ar-resultados .v2-paginas'));
  salida.limpiar_escondido = await page.$eval('#ar-limpiar', (x) => getComputedStyle(x).display === 'none');
  salida.arriba = await page.$eval('#ar', (x) => Math.round(x.getBoundingClientRect().top) < 200);
  await page.click('#ar-resultados [data-pag="1"]');
  await page.waitForFunction(() => /Pág 2/.test(document.querySelector('#ar-resultados .v2-paginas').textContent), null, { timeout: 15000 });
  salida.filas_pagina_2 = await page.$$eval('#ar-resultados tbody tr', (xs) => xs.length);
  // Un filtro: quién radicó.
  salida.quienes = await page.$$eval('#ar-filtros select[data-filtro="quien"] option', (xs) => xs.map((x) => x.textContent.trim()));
  await page.selectOption('#ar-filtros select[data-filtro="quien"]', 'KARIN');
  await page.waitForFunction(() => /con lo escogido/.test(document.querySelector('#ar-resultados .ar-cuenta').textContent), null, { timeout: 15000 });
  salida.filtrada = limpio(await page.textContent('#ar-resultados .ar-cuenta'));
  salida.solo_karin = await page.$$eval('#ar-resultados tbody tr td:nth-child(3) .ar-debajo', (xs) => xs.every((x) => /KARIN/.test(x.textContent)));
  salida.pagina_vuelve_a_1 = /Pág 1/.test(await page.textContent('#ar-resultados .v2-paginas'));
  salida.limpiar_visible = await page.$eval('#ar-limpiar', (x) => getComputedStyle(x).display !== 'none');
  await page.click('#ar-limpiar');
  await page.waitForFunction(() => !/con lo escogido/.test(document.querySelector('#ar-resultados .ar-cuenta').textContent), null, { timeout: 15000 });
  // El Excel de la lista.
  const [bajada] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.click('#ar-lista-excel')]);
  salida.excel = bajada.suggestedFilename();

  // 3. De la lista a la factura, documento por documento.
  await page.fill('#ar-q', 'HUS0000910005');
  await page.waitForFunction(() => document.querySelectorAll('#ar-resultados tbody tr').length === 1, null, { timeout: 15000 });
  salida.fila = limpio(await page.textContent('#ar-resultados tbody tr'));
  await page.click('#ar-resultados [data-factura]');
  await page.waitForSelector('.ar-ventana .ar-paquete', { timeout: 30000 });
  salida.ventana_titulo = limpio(await page.textContent('.ar-ventana .v2-ventana-cabeza h2'));
  salida.radicada = limpio(await page.textContent('.ar-ventana .v2-ventana-cuerpo'));
  salida.radicada_docs = await page.$$eval('.ar-ventana .ar-docs tbody tr', (xs) => xs.length);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('.ar-ventana'), null, { timeout: 5000 });

  // 4. Volver, y buscar una factura por su número desde arriba.
  await page.click('#ar-volver');
  await page.waitForSelector('#ar .ar-grupos');
  await page.fill('#ar-numero', '910002');
  await page.click('#ar-buscar button');
  await page.waitForSelector('.ar-ventana .ar-paquete', { timeout: 30000 });
  salida.mal = limpio(await page.textContent('.ar-ventana .ar-paquete'));
  salida.documentos = await page.$$eval('.ar-ventana .ar-docs tbody tr', (xs) => xs.map((x) => {
    const c = [...x.querySelectorAll('td')].map((t) => t.textContent.replace(/\s+/g, ' ').trim());
    return { nombre: x.querySelector('.ar-nombre').textContent.trim(), estado: c[0], documento: c[1], esperado: c[2], por_que: c[3] };
  }));
  salida.obligatorios = await page.$$eval('.ar-ventana .ar-oblig-uno', (xs) => xs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  salida.carpeta = limpio(await page.textContent('.ar-ventana .ar-carpeta-cabeza .ar-ruta'));
  salida.ruta_completa = await page.$eval('.ar-ventana .ar-carpeta-cabeza [data-copiar]', (x) => x.getAttribute('data-copiar'));
  salida.mirar_pdf = limpio(await page.textContent('#ar-mirar-pdf'));
  await page.click('#ar-mirar-pdf');
  await page.waitForFunction(() => document.querySelector('.ar-ventana .ar-paquete') && !document.querySelector('#ar-mirar-pdf'), null, { timeout: 30000 });
  salida.por_dentro = await page.$$eval('.ar-ventana .ar-por-que small', (xs) => xs.map((x) => x.textContent.trim()));
  await page.keyboard.press('Escape');
  // Sin número no se abre nada.
  await page.fill('#ar-numero', 'sin número');
  await page.click('#ar-buscar button');
  salida.sin_numero = (await page.$('.ar-ventana')) === null;

  // 5. Un trozo de la cifra abre la lista ya filtrada.
  await page.click('#ar .ar-chip[data-ver="MAL_NOMBRADOS"]');
  await page.waitForSelector('#ar-resultados table', { timeout: 30000 });
  salida.chip_filtro = await page.$eval('#ar-filtros select[data-filtro="que"]', (x) => x.value);
  salida.chip_cuenta = limpio(await page.textContent('#ar-resultados .ar-cuenta'));

  // 6. Un enlace puede abrir de una vez una lista o una factura.
  await page.goto(BASE + '/?festivo=off&p=ar2#/plazos?hallazgo=SIN_EVIDENCIA');
  await page.waitForSelector('#ar-resultados table', { timeout: 30000 });
  salida.enlace_lista = limpio(await page.textContent('#ar-lista-t'));
  await page.goto(BASE + '/?festivo=off&p=ar3#/plazos?factura=910009');
  await page.waitForSelector('.ar-ventana .ar-paquete', { timeout: 30000 });
  salida.sin_llegar = limpio(await page.textContent('.ar-ventana .v2-ventana-cuerpo'));
  salida.sin_llegar_sin_tres_faltas = (await page.$('.ar-ventana .ar-oblig')) === null;
  await page.keyboard.press('Escape');

  // 7. Las cifras de siempre siguen, plegadas, con su Excel completo.
  await page.click('#rd-plegado > summary');
  await page.waitForSelector('#rd .rd-camino', { timeout: 15000 });
  salida.cifras = limpio(await page.textContent('#rd .rd-camino'));
  salida.excel_completo = limpio(await page.textContent('#rd-excel'));

  // 8. En una pantalla más angosta nada se sale.
  await page.setViewportSize({ width: 1024, height: 800 });
  salida.desborda = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
  if (process.argv[4]) await page.screenshot({ path: process.argv[4], fullPage: true });

  // 9. El perfil de consulta no ve las facturas.
  const consulta = await entrar(nav, 'consulta@prueba.local');
  await consulta.goto(BASE + '/?festivo=off&p=ar4#/plazos');
  await consulta.waitForSelector('#ar .empty-state', { timeout: 30000 });
  salida.consulta = limpio(await consulta.textContent('#ar'));
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); });
"""


@pytest.fixture(scope="module")
def pantalla(motor_del_asistente):
    foto = os.environ.get("FOTO_ASISTENTE", "")
    return _guion_en_el_navegador(motor_del_asistente, _GUION, "asistente.js", foto)


def test_sin_errores_en_la_pagina(pantalla):
    assert pantalla["errores"] == []


def test_sin_informe_lo_dice_y_ofrece_armarlo(pantalla):
    assert "Arme el primer informe" in pantalla["sin_informe"]
    assert pantalla["boton_antes"] == "Armar el informe"


def test_el_boton_arma_el_informe_de_verdad_y_sale_lo_que_hay_que_resolver(pantalla):
    assert pantalla["boton_despues"] == "Actualizar el informe"
    assert pantalla["subtitulo"].startswith("Informe de lo radicado en Y: del ")
    assert (
        "(de hoy)" in pantalla["subtitulo"]
        and "carpetas de Y: recorridas el" in pantalla["subtitulo"]
    )
    assert ".." not in pantalla["subtitulo"]


def test_primero_las_tareas_en_frases_y_ninguna_tabla(pantalla):
    """«Evita tablas enormes como primera pantalla»."""
    grupos = pantalla["grupos"]
    orden = [
        "Se puede resolver ya",
        "Necesita una decisión suya",
        "Para revisar",
        "Depende de Facturación",
        "Para saber",
    ]
    assert grupos == [g for g in orden if g in grupos] and "Para revisar" in grupos
    frases = pantalla["frases"]
    assert "Hay 61 facturas radicadas con una evidencia que no se entiende" in frases
    assert "Hay 1 factura radicada sin la evidencia de que se subió" in frases
    assert any(f.endswith("facturas con soportes mal nombrados") for f in frases)
    assert all(f.startswith(("Hay ", "1 ")) or f[0].isdigit() for f in frases)
    assert pantalla["tablas_de_entrada"] == 0
    assert pantalla["cada_una_con_su_accion"] is True


def test_las_cifras_quedan_plegadas_y_sin_un_segundo_boton_de_actualizar(pantalla):
    assert pantalla["cifras_plegadas"] is True and pantalla["sin_boton_viejo"] is True
    assert pantalla["cifras"].startswith("Radicadas")
    assert pantalla["excel_completo"] == "Bajar el informe completo (Excel)"


def test_de_la_cifra_a_la_lista_de_facturas(pantalla):
    assert pantalla["lista_titulo"] == (
        "Hay 61 facturas radicadas con una evidencia que no se entiende"
    )
    assert pantalla["lista_que_hacer"].startswith("Qué puede hacer: Abra la factura")
    assert "Dónde se buscó: la carpeta de cada envío" in pantalla["lista_que_hacer"]
    assert pantalla["lista_cuenta"].startswith("61 facturas")
    assert pantalla["arriba"] is True  # la lista queda a la vista, no a la mitad


def test_va_por_paginas(pantalla):
    assert pantalla["filas_pagina_1"] == 50 and pantalla["filas_pagina_2"] == 11
    assert "Mostrando 1–50 de 61" in pantalla["paginas"] and "Pág 1 de 2" in pantalla["paginas"]


def test_los_filtros_funcionan_y_dicen_cuantas_quedan(pantalla):
    assert pantalla["quienes"][0] == "Quién radicó: todos"
    assert "KARIN (20)" in pantalla["quienes"] and "VANESSA (1)" in pantalla["quienes"]
    assert pantalla["filtrada"].startswith("20 de las 61 con lo escogido")
    assert pantalla["solo_karin"] is True and pantalla["pagina_vuelve_a_1"] is True
    # «Quitar filtros» solo se ve cuando hay algo que quitar.
    assert pantalla["limpiar_escondido"] is True and pantalla["limpiar_visible"] is True


def test_el_listado_se_baja_en_excel(pantalla):
    assert pantalla["excel"].startswith("FACTURAS_POR_ACLARAR_") and pantalla["excel"].endswith(
        ".xlsx"
    )


def test_de_la_lista_a_la_factura(pantalla):
    assert "HUS910005" in pantalla["fila"] and "238762653.pdf" in pantalla["fila"]
    assert pantalla["ventana_titulo"] == "Revisar soportes · HUS910005"
    assert pantalla["radicada_docs"] == 4
    # La evidencia del envío, mirada ahora, con el archivo que no dice qué es.
    assert "La evidencia de que se subió" in pantalla["radicada"]
    assert "POR ACLARAR" in pantalla["radicada"] and "238762653.pdf" in pantalla["radicada"]
    assert "ENV-240003-OK" in pantalla["radicada"]


def test_la_factura_documento_por_documento(pantalla):
    """«Nombre actual del archivo, nombre esperado, tipo documental
    identificado, ruta donde se encuentra, motivo»."""
    docs = {d["nombre"]: d for d in pantalla["documentos"]}
    assert len(docs) == 8
    orden = docs["ORDEN MEDICA HUS910002.pdf"]
    assert orden["estado"] == "MAL NOMBRADO" and "Sin abreviatura" in orden["documento"]
    assert orden["esperado"].startswith("OPF_900006037_HUS910002.pdf")
    assert "Propuesta: el nombre dice «ORDEN MEDICA»" in orden["esperado"]
    assert "16 abreviaturas del Anexo 2" in orden["por_que"]
    repetido = docs["EPICRISIS HUS910002.pdf"]
    assert repetido["estado"] == "DUPLICADO"
    assert "mismo contenido de EPI_900006037_HUS910002.pdf" in repetido["por_que"]
    # El RIPS dice adentro que es de otra factura: lo mira una persona.
    rips = docs["HUS910002.json"]
    assert rips["estado"] == "REVISIÓN HUMANA" and "HUS910009" in rips["por_que"]
    assert docs["HUS910002.xml"]["estado"] == "VALIDADO"
    assert docs["HUS910002.xml"]["esperado"] == "Está bien"
    # El PDF con solo el número: ni se le pone tipo ni se le propone nombre.
    solo = docs["HUS910002.pdf"]
    assert solo["estado"] == "CON OBSERVACIÓN" and "PDF con solo el número" in solo["documento"]
    assert solo["esperado"] == "—"
    assert pantalla["carpeta"].endswith("ENV-240001\\HUS910002")
    assert (
        pantalla["ruta_completa"].endswith("HUS910002")
        and "radicacion_2026" in pantalla["ruta_completa"]
    )


def test_un_obligatorio_de_otra_factura_no_sale_en_verde(pantalla):
    rips = next(o for o in pantalla["obligatorios"] if o.startswith("RIPS"))
    assert "ES DE OTRA FACTURA" in rips and "ENCONTRADO" not in rips
    assert pantalla["mal"].startswith("Sus soportesINCOMPLETOS")
    assert "1 soporte mal nombrado." in pantalla["mal"] and "1 mal nombrado" in pantalla["mal"]
    assert "1 mal nombrados" not in pantalla["mal"]


def test_mirar_por_dentro_los_pdf_es_un_boton_aparte(pantalla):
    assert pantalla["mirar_pdf"] == "Mirar por dentro los 3 PDF que no se reconocen"
    assert len(pantalla["por_dentro"]) == 3
    assert all(p.startswith("Por dentro:") for p in pantalla["por_dentro"])


def test_sin_un_numero_no_se_abre_nada(pantalla):
    assert pantalla["sin_numero"] is True


def test_un_trozo_de_la_cifra_abre_la_lista_ya_filtrada(pantalla):
    assert pantalla["chip_filtro"] != ""
    assert "con lo escogido" in pantalla["chip_cuenta"]


def test_un_enlace_abre_una_lista_o_una_factura(pantalla):
    assert pantalla["enlace_lista"] == "Hay 1 factura radicada sin la evidencia de que se subió"


def test_la_que_no_ha_llegado_a_y_no_dice_que_le_faltan_tres_cosas(pantalla):
    texto = pantalla["sin_llegar"]
    assert "Expedida, sin carpeta en Y:" in texto and "SIN ARCHIVOS EN Y:" in texto
    assert "En el servidor de Facturación (net22)" in texto and "el RIPS" in texto
    assert "Mirado ahora en su carpeta de net22." in texto
    assert pantalla["sin_llegar_sin_tres_faltas"] is True


def test_cabe_en_una_pantalla_angosta(pantalla):
    assert pantalla["desborda"] is False


def test_el_perfil_de_consulta_no_ve_las_facturas(pantalla):
    assert "Solo para gestores y coordinación" in pantalla["consulta"]
    assert "Hay " not in pantalla["consulta"]
