"""Una sola página: las pantallas de siempre se abren dentro de la nueva (30-10-2026).

Yesid, con la página nueva abierta: «no quiero que si le doy analizar glosa se
salga y me lleve a otro lado quiero una fusion, union todo en una sola pagina
la unica que van a otras paginas son PREAUDITORIA Y IMPORTAR RECEPCION ESTA
ULTIMA ME GUSTARIA FUSIONARLA, UNIFICARLA Y QUE SE VEA MEJOR TODO EN UNA SOLA
PAGINA» (PN-18 en `docs/DECISIONES_DEL_AUDITOR.md`).

Cómo quedó:
- `static/v2/v2-embebidas.js` muestra la página de siempre (y la de la
  recepción) en un marco DENTRO de la nueva, con la dirección de la nueva
  (#/analizar, #/conciliacion…);
- `static/embebida.js` es el puente: dentro del marco, cada página esconde su
  cabecera y su menú y habla con la nueva solo con mensajes del mismo origen;
- solo `/clasica` y `/importar-recepcion` se dejan meter en un marco, y solo del
  mismo motor (SAMEORIGIN); lo demás sigue con DENY.

Aquí se prueba eso por el texto, y en un navegador de verdad: el menú abre
cada pantalla sin salir de `/`, cambiar de pantalla no recarga el marco, un
enlace viejo (/#vencimientos) se abre dentro, la recepción tiene su marco, el
modo oscuro llega adentro y, si la sesión se cae adentro, la clave se pide
afuera.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
CLASICA = (STATIC / "index.html").read_text(encoding="utf-8")
RECEPCION = (STATIC / "importar-recepcion.html").read_text(encoding="utf-8")
PUENTE = (STATIC / "embebida.js").read_text(encoding="utf-8")
FESTIVOS = (STATIC / "temas-festivos.js").read_text(encoding="utf-8")
V2_HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
V2_BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
MARCOS = (STATIC / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")


# ── Las cabeceras ────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def cliente():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("ruta", ["/clasica", "/importar-recepcion"])
def test_solo_el_motor_puede_meter_estas_dos_en_un_marco(cliente, ruta):
    r = cliente.get(ruta)
    assert r.status_code == 200
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert r.headers["Content-Security-Policy"] == "frame-ancestors 'self'"


@pytest.mark.parametrize("ruta", ["/", "/v2", "/preauditoria", "/health"])
def test_lo_demas_sigue_sin_poderse_meter_en_un_marco(cliente, ruta):
    """El riesgo que tapa el DENY (un sitio ajeno que mete el portal en su
    marco y le roba un clic al auditor) sigue tapado en todo lo demás."""
    assert cliente.get(ruta).headers["X-Frame-Options"] == "DENY"


def test_importar_masiva_se_abre_dentro_de_la_principal(cliente):
    r = cliente.get("/importar-masiva", follow_redirects=False)
    assert r.headers["location"] == "/#/importacion-masiva"


# ── El menú de la nueva ya no sale ───────────────────────────────────────


def _menu_v2() -> str:
    nav = V2_HTML[V2_HTML.index('<nav class="sn-lista">') :]
    return nav[: nav.index("</nav>")]


def _de_siempre() -> set[str]:
    bloque = MARCOS[MARCOS.index("var DE_SIEMPRE = {") :]
    bloque = bloque[: bloque.index("};")]
    return set(re.findall(r"^\s+'?([\w-]+)'?:", bloque, re.M))


def _mas_herramientas() -> set[str]:
    bloque = V2_BASE[V2_BASE.index("var MAS_HERRAMIENTAS = [") :]
    bloque = bloque[: bloque.index("];")]
    return set(re.findall(r"\{ id: '([\w-]+)'", bloque))


def test_el_menu_no_lleva_a_la_pagina_de_siempre():
    menu = _menu_v2()
    assert "/clasica" not in menu
    # La única que sale es la pre-auditoría, que va en su página (PN-13).
    afuera = re.findall(r'<a class="sn-item[^"]*" href="(/[^"#]*)"', menu)
    assert afuera == ["/preauditoria"], afuera
    assert menu.count("↗") == 1


def test_cada_pantalla_del_menu_tiene_quien_la_muestre():
    """Una pantalla del menú que nadie registra cae en Inicio sin avisar."""
    propias = {"inicio", "bandeja", "plazos", "validador", "informes"}
    en_marco = _de_siempre() | (_mas_herramientas() - {"importar-recepcion"})
    for p in re.findall(r'data-pantalla="([\w-]+)"', _menu_v2()):
        assert p in propias or p in en_marco or p == "importar-recepcion", p
    assert "V2.pantalla('importar-recepcion'" in MARCOS


def test_arriba_solo_las_del_dia_a_dia():
    """PN-19 (30-10-2026): «DEJAR ACA LAS MAS IMPORTANTES», y Yesid escogió las
    del día a día. Las otras cuatro siguen a un clic, en «Más herramientas»,
    y cada quien las ve como antes."""
    menu = _menu_v2()
    arriba = re.findall(r'<span class="sn-item-label">([^<]+)</span>', menu)
    assert arriba == [
        "Inicio",
        "Bandeja de glosas",
        "Radicación y plazos",
        "Analizar glosa",
        "Conciliaciones",
        "Objeciones DGH",
        "Pre-auditoría",
        "Importar recepción",
        "Informes",
    ], arriba
    bloque = V2_BASE[V2_BASE.index("var MAS_HERRAMIENTAS = [") :]
    bloque = bloque[: bloque.index("];")]
    for renglon in (
        "{ id: 'validador', t: 'Validador RIPS', ico: 'validador', gestor: true, propia: true }",
        "{ id: 'contratos', t: 'Contratos y tarifas', ico: 'contratos', gestor: true }",
        "{ id: 'consulta-normativa', t: 'Normatividad (Res. 2284)', ico: 'normas', gestor: true }",
        "{ id: 'usuarios', t: 'Configuración', ico: 'configuracion', quien: 'coord' }",
    ):
        assert renglon in bloque, renglon
    assert "importar-recepcion" not in bloque
    # «Importar recepción» es de coordinación, como en la de siempre.
    assert (
        "getElementById('sn-recepcion').classList.toggle('oculto', !V2.esCoordinacion())" in V2_BASE
    )
    assert "if (id === 'importar-recepcion') return V2.esCoordinacion();" in MARCOS
    # El Validador RIPS es de esta página: no va al marco de la de siempre.
    assert "if (!h.propia) DE_SIEMPRE[h.id] = h.t;" in MARCOS


def test_ninguna_pantalla_del_menu_de_siempre_queda_por_fuera():
    nav = CLASICA[CLASICA.index('id="sidebar-nav"') :]
    nav = nav[: nav.index("</aside>")]
    ids = set(re.findall(r"sidebarTab\(this,'([\w-]+)'\)", nav))
    faltan = sorted(ids - _de_siempre() - _mas_herramientas())
    assert not faltan, f"Estas pantallas de siempre no se abren dentro de la nueva: {faltan}"


def test_mas_herramientas_se_abren_aqui_mismo():
    bloque = V2_BASE[V2_BASE.index("function pintarMasHerramientas") :][:2500]
    assert "href=\"#/' + V2.esc(h.id)" in bloque
    assert "CLASICA" not in bloque and "↗" not in bloque
    assert "href: '/importar-recepcion'" not in V2_BASE


def test_los_enlaces_viejos_se_abren_dentro():
    bloque = V2_BASE[V2_BASE.index("var CLASICA = '/clasica';") :][:1400]
    assert "'#/analizar?responder=' + responder[1]" in bloque
    assert "history.replaceState(null, '', location.pathname + destino)" in bloque
    assert "location.replace(CLASICA" not in V2_BASE
    for archivo in (STATIC / "v2").glob("*.js"):
        texto = archivo.read_text(encoding="utf-8")
        assert not re.search(r"['\"]/[#?]", texto), archivo.name
        assert "CLASICA + '" not in texto, archivo.name


# ── El puente ────────────────────────────────────────────────────────────


def test_el_puente_solo_habla_con_la_pagina_de_afuera_y_del_mismo_origen():
    # Adentro: solo se activa en un marco, y solo se escucha al padre.
    assert "params.get('embebida') === '1' && enMarco" in PUENTE
    assert "e.origin !== window.location.origin || e.source !== window.parent" in PUENTE
    assert (
        "postMessage({ motor: 'embebida', tipo: tipo, datos: datos || null }, window.location.origin)"
        in PUENTE
    )
    assert "'*'" not in PUENTE
    # Afuera: solo del mismo origen y de uno de sus marcos.
    assert "if (ev.origin !== location.origin) return;" in MARCOS
    assert "estado[k].el.contentWindow === ev.source" in MARCOS
    assert "location.origin);" in MARCOS and "'*'" not in MARCOS


def test_la_de_siempre_carga_el_puente_antes_que_todo():
    cabeza = CLASICA[: CLASICA.index("</head>")]
    assert cabeza.index('<script src="/static/embebida.js"></script>') < cabeza.index(
        '<script src="/static/temas-festivos.js"></script>'
    )
    assert '<script src="/static/embebida.js"></script>' in RECEPCION[: RECEPCION.index("</head>")]


def test_adentro_no_se_pierden_las_herramientas_de_la_barra():
    """PN-04: lo que se esconde es lo repetido (la marca, el usuario, el modo
    oscuro, «Salir», el menú); las herramientas de la barra se quedan."""
    css = CLASICA[CLASICA.index("/* ═══ DENTRO DE LA PÁGINA NUEVA") :]
    css = css[: css.index("</style>") if "</style>" in css[:4000] else 4000]
    escondido = css[: css.index("{display:none!important}")]
    for herramienta in (
        "hdr-notif-btn",
        "hdr-asistente-btn",
        "asist-fab",
        "td-fab",
        "fb-fab",
        "nota-fab",
        "hdr-progreso-btn",
        "search-trigger",
    ):
        assert herramienta not in escondido, herramienta
    for repetido in (".hdr-left", "#hdr-user", 'onclick="logout()"', ".sidebar-nav"):
        assert repetido in escondido, repetido


def test_adentro_no_se_pone_ni_se_guarda_el_tema_de_temporada():
    """?festivo=off lo guardaría para siempre en el navegador del auditor."""
    bloque = FESTIVOS[FESTIVOS.index("function _temaFestivoDeLaPagina") :][:500]
    assert "if(window.EMBEBIDA && window.EMBEBIDA.activa) return null;" in bloque
    assert bloque.index("return null;") < bloque.index("localStorage")


def test_responder_no_le_quita_a_la_de_siempre_que_esta_adentro():
    bloque = CLASICA[CLASICA.index("responder=(\\d+)") :][:700]
    assert "replace(/[?&]responder=\\d+/, '')" in bloque
    assert "window.location.pathname + resto + window.location.hash" in bloque


def test_la_recepcion_pide_la_clave_afuera():
    """Dentro del marco, ir a «/» metería la página principal dentro de sí misma."""
    assert "function irAlIngreso(" in RECEPCION
    assert "EMBEBIDA.avisar('sin-sesion')" in RECEPCION
    assert (
        "window.location.href = '/';" in RECEPCION[RECEPCION.index("function irAlIngreso(") :][:300]
    )
    assert RECEPCION.count("window.location.href = '/'") == 1
    assert "EMBEBIDA.avisar('lista')" in RECEPCION


# ── En el navegador ──────────────────────────────────────────────────────

_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
(async () => {
  const nav = await chromium.launch();
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  const caminos = [];
  page.on('framenavigated', (f) => { if (f === page.mainFrame()) caminos.push(new URL(f.url()).pathname); });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  await page.goto(BASE + '/?festivo=off&p=1#/inicio');
  await page.waitForSelector('.v2-hoy-lista, .v2-hoy-nada', { timeout: 30000 });

  // Analizar glosa: dentro de la página, en su marco.
  await page.click('#sidebar-nav a[data-pantalla="analizar"]');
  await page.waitForSelector('#v2-marcos iframe[data-marco="clasica"]', { timeout: 15000 });
  const marco = page.frameLocator('#v2-marcos iframe[data-marco="clasica"]');
  await marco.locator('#p-analizar').waitFor({ state: 'visible', timeout: 60000 });
  const f = page.frames().find((x) => x.url().includes('/clasica?embebida=1'));
  salida.analizar = await f.evaluate(() => ({
    embebida: document.documentElement.classList.contains('embebida'),
    marca: getComputedStyle(document.querySelector('.hdr-left')).display,
    menu: getComputedStyle(document.querySelector('.sidebar-nav')).display,
    campana: getComputedStyle(document.getElementById('hdr-notif-btn')).display,
    tema: document.documentElement.dataset.skin || '',
  }));
  salida.hashAnalizar = new URL(page.url()).hash;
  salida.contenidoOculto = await page.$eval('#v2-pantalla', (e) => e.classList.contains('oculto'));
  await f.evaluate(() => { window.__sigueSiendoLaMisma = 1; });

  // Conciliaciones: el mismo marco, sin recargar.
  await page.click('#sidebar-nav a[data-pantalla="conciliacion"]');
  await marco.locator('#p-conciliacion').waitFor({ state: 'visible', timeout: 15000 });
  salida.sinRecargar = await f.evaluate(() => window.__sigueSiendoLaMisma === 1);
  salida.hashConciliacion = new URL(page.url()).hash;
  salida.activa = await page.$eval('#sidebar-nav .sn-item.active', (e) => e.getAttribute('data-pantalla'));

  // Por dentro (un «Responder», un atajo): la dirección de afuera la sigue.
  await f.evaluate(() => sidebarTab(null, 'mis-glosas'));
  await page.waitForFunction(() => location.hash === '#/mis-glosas', null, { timeout: 10000 });
  salida.porDentro = new URL(page.url()).hash;

  // El modo oscuro llega adentro.
  await page.click('#v2-oscuro');
  await f.waitForFunction(() => document.body.classList.contains('dark'), null, { timeout: 5000 });
  salida.oscuroAdentro = true;
  await page.click('#v2-oscuro');

  // Inicio: el marco se esconde y vuelve el contenido.
  await page.click('#sidebar-nav a[data-pantalla="inicio"]');
  await page.waitForSelector('.v2-hoy-lista, .v2-hoy-nada');
  salida.inicio = await page.evaluate(() => ({
    marcos: document.getElementById('v2-marcos').classList.contains('oculto'),
    contenido: document.getElementById('v2-pantalla').classList.contains('oculto'),
  }));

  // La recepción, en su marco.
  await page.goto(BASE + '/?festivo=off&p=2#/importar-recepcion');
  const rec = page.frameLocator('#v2-marcos iframe[data-marco="recepcion"]');
  await rec.locator('#btn').waitFor({ state: 'visible', timeout: 30000 });
  salida.recepcion = await rec.locator('body').evaluate(() => ({
    franja: getComputedStyle(document.querySelector('.sinac-band')).display,
    volver: getComputedStyle(document.querySelector('.back')).display,
    titulo: document.querySelector('h1').textContent,
  }));

  // Un marcador viejo de la de siempre se abre dentro.
  await page.goto(BASE + '/?festivo=off#vencimientos');
  const m2 = page.frameLocator('#v2-marcos iframe[data-marco="clasica"]');
  await m2.locator('#p-vencimientos').waitFor({ state: 'visible', timeout: 60000 });
  salida.marcador = { camino: new URL(page.url()).pathname, hash: new URL(page.url()).hash };

  // Si la sesión se cae adentro, la clave se pide afuera.
  const f2 = page.frames().find((x) => x.url().includes('/clasica?embebida=1'));
  await f2.evaluate(() => logout());
  await page.waitForSelector('#login-screen:not(.oculto)', { timeout: 10000 });
  salida.marcosTrasSalir = await page.$$eval('#v2-marcos iframe', (xs) => xs.length);

  salida.caminos = Array.from(new Set(caminos));
  await nav.close();
  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); })
  // Sin esto, una falla deja el navegador abierto y la prueba esperando 15 minutos.
  .finally(() => process.exit(0));
"""


@pytest.fixture(scope="module")
def en_el_navegador(motor_de_prueba):  # noqa: F811
    return _guion_en_el_navegador(motor_de_prueba, _GUION, "una_sola_pagina.js")


def test_en_el_navegador_nunca_se_sale_de_la_pagina(en_el_navegador):
    s = en_el_navegador
    assert s["caminos"] == ["/"], s["caminos"]
    assert not s["errores"], s["errores"]


def test_en_el_navegador_analizar_se_abre_adentro_sin_lo_repetido(en_el_navegador):
    s = en_el_navegador
    assert s["hashAnalizar"] == "#/analizar"
    assert s["contenidoOculto"] is True
    a = s["analizar"]
    assert a["embebida"] is True
    assert a["marca"] == "none" and a["menu"] == "none"
    assert a["campana"] != "none", "las herramientas de la barra se quedan (PN-04)"
    assert a["tema"] == "", "el tema de temporada lo lleva la página de afuera"


def test_en_el_navegador_cambiar_de_pantalla_no_recarga(en_el_navegador):
    s = en_el_navegador
    assert s["sinRecargar"] is True
    assert s["hashConciliacion"] == "#/conciliacion" and s["activa"] == "conciliacion"
    assert s["porDentro"] == "#/mis-glosas"
    assert s["oscuroAdentro"] is True
    assert s["inicio"] == {"marcos": True, "contenido": False}


def test_en_el_navegador_la_recepcion_y_los_marcadores_viejos(en_el_navegador):
    s = en_el_navegador
    assert s["recepcion"]["franja"] == "none" and s["recepcion"]["volver"] == "none"
    assert s["recepcion"]["titulo"] == "Importar recepción"
    assert s["marcador"] == {"camino": "/", "hash": "#/vencimientos"}
    assert s["marcosTrasSalir"] == 0
