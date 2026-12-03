"""La Pre-auditoría también se disfraza en Halloween y en Navidad (28-10-2026).

Yesid, el 28-10-2026, con una captura de la Pre-auditoría (la cabecera azul
«Pre-auditoría — el consolidado como base de datos», las pestañas, las
tarjetas de cifras y la tabla larga): «que el tema de navidad se coloque desde
el 1 de noviembre hasta el 31 de diciembre y tambien se afecte el apartado de
esta pagina y que halloween tambien se vea en esa pagina porque al momento no
se ve». Está en docs/DECISIONES_DEL_AUDITOR.md, MP-12.

Lo que había: el tema de temporada vivía solo dentro de static/index.html, y la
Pre-auditoría (static/preauditoria.html, en /preauditoria) no cargaba nada de
él. Ahora:

- Qué tema va (la fecha, ?festivo=…, 'off', «Quitar tema», la vista previa),
  el catálogo y los adornos viven en UN archivo, static/temas-festivos.js, que
  usan las dos páginas. Ninguna página tiene su copia.
- La Pre-auditoría carga ese archivo y las hojas de los disfraces, y se viste
  como el motor: la cabecera de noche (Halloween: luna, murciélagos,
  telarañas; Navidad: guirnalda de luces, estrella, nieve y ramas), la pestaña
  elegida, los títulos y los botones con los colores del tema, el fondo con el
  dibujo casi transparente y las tarjetas con el borde del tema. Arriba, el
  letrero del tema con «Quitar tema», en su propio renglón.
- Lo que es dato no se disfraza: la tabla de facturas, las cifras y el rojo de
  «VENCIDA» y de lo vencido quedan con los mismos colores y se leen (4,5 a 1 o
  más). Al imprimir no sale nada del tema.
- 28-10-2026 (revisión): eso se mide en todas las pestañas y en las ventanas
  del oficio y de auditar, con sus enlaces (el número de la factura, el
  radicado), que quedan en el azul de la página. Y ningún botón ni tarjeta toma
  el color de un estado: aquí el rojo es devolver y lo vencido, y el verde es
  radicar.

Las pruebas de navegador abren la página en Chromium, con la API de mentiras
(facturas inventadas, ningún paciente) y la fecha del navegador fija.
"""

from __future__ import annotations

import json
import os
import re
import subprocess

import pytest
from test_el_tema_de_halloween_se_nota import (
    HTML,
    JS_COMPARTIDO,
    STATIC,
    _color,
    _contraste,
    _modulos_de_node,
    _regla,
    _root,
)

PAGINA = STATIC / "preauditoria.html"
TEXTO = PAGINA.read_text(encoding="utf-8")
SKINS = ("halloween", "navidad")


def _hoja(skin: str):
    return STATIC / f"tema-{skin}.css"


# ─── 1. Una sola lógica, cargada por las dos páginas ───────────────────────


def test_la_preauditoria_carga_el_archivo_compartido_y_las_hojas():
    cabeza = TEXTO[: TEXTO.index("</head>")]
    estilos = cabeza.index("</style>")
    # 03-12-2026: las de cada disfraz van en el molde (<template
    # id="hojas-de-disfraz">); temas-festivos.js pone solo la de la temporada.
    enlaces = [
        '<link rel="stylesheet" href="/static/tema-disfraz-comun.css">',
        '<link rel="stylesheet" data-skin="halloween" href="/static/tema-halloween.css">',
        '<link rel="stylesheet" data-skin="navidad" href="/static/tema-navidad.css">',
    ]
    posiciones = [cabeza.index(e) for e in enlaces]
    assert posiciones == sorted(posiciones), "la común va antes de la de cada disfraz"
    assert estilos < posiciones[0], "después de los estilos de la página, para ganarles"
    assert '<script src="/static/temas-festivos.js"></script>' in cabeza
    assert '<body class="pagina-preauditoria">' in TEXTO
    assert '<div class="cabecera-titulo"><h1>' in TEXTO


def test_el_motor_tambien_lo_carga():
    cabeza = HTML[: HTML.index("</head>")]
    assert '<script src="/static/temas-festivos.js"></script>' in cabeza
    # El motor lo usa en vez de su copia (antes vivía en index.html).
    assert "_mostrarTemaFestivo(_temaFestivoDeLaPagina());" in HTML
    assert "_quitarTemaGuardado(window._temaFestivoActual)" in HTML


@pytest.mark.parametrize(
    "definicion",
    [
        "function getTemaFestivoHoy(",
        "function _elegirTemaFestivo(",
        "function _temaFestivoDeLaPagina(",
        "function _quitarTemaGuardado(",
        "function _ponerAdornosDelDisfraz(",
        "var TEMAS_FESTIVOS = {",
        "var _ADORNOS_DISFRAZ = {",
    ],
)
def test_sin_logica_duplicada(definicion):
    """La elección del tema vive en un solo archivo: ninguna página la copia."""
    assert JS_COMPARTIDO.count(definicion) == 1, definicion
    for pagina in sorted(STATIC.glob("*.html")):
        texto = pagina.read_text(encoding="utf-8", errors="ignore")
        assert definicion not in texto, f"{pagina.name} tiene su propia copia de {definicion}"


def test_la_preauditoria_usa_lo_compartido():
    i = TEXTO.index("// ── El tema de temporada")
    bloque = TEXTO[i : TEXTO.index("</script>", i)]
    assert "paPonerTema(_temaFestivoDeLaPagina())" in bloque
    assert "_quitarTemaGuardado(window._temaFestivoActual)" in bloque
    assert "_ponerAdornosDelDisfraz(skin, [['disfraz-adornos', '.cabecera-titulo'" in bloque
    # Ni fechas ni lo guardado se leen aquí: eso es del archivo compartido.
    for propio in ("_festivo_override", "getMonth()", "URLSearchParams"):
        assert propio not in bloque, propio


def test_al_imprimir_no_sale_el_letrero_ni_los_adornos():
    assert (
        "@media print{ #banner-festivo-global, .disfraz-adornos{display:none !important;} }"
        in TEXTO
    )


# ─── 2. Toda la letra del disfraz de la Pre-auditoría se lee ───────────────


def _pares(skin: str) -> list[tuple[str, str, str]]:
    d = f'html[data-skin="{skin}"]'
    raiz = _root(HTML, ":root{")
    paleta = {k: v for k, v in _regla(d, hoja=_hoja(skin)).items() if k.startswith("--")}

    def col(valor: str) -> str:
        return _color(valor, paleta, raiz)

    def regla(sel: str) -> dict[str, str]:
        return _regla(f"{d} .pagina-preauditoria {sel}", hoja=_hoja(skin))

    pestana = regla(".tabs button.on")
    titulo = regla(":is(main h2, .modal h3)")["color"]
    borde = regla(".btn-borde")["color"]
    noche = "--hw-noche-honda" if skin == "halloween" else "--nv-noche-honda"
    return [
        ("pestaña elegida", col(pestana["color"]), col(pestana["background"])),
        ("título sobre la tarjeta blanca", col(titulo), "#ffffff"),
        ("número del paso", "#ffffff", col(regla(".paso")["background"])),
        ("botón azul de siempre", "#ffffff", col(regla(".btn-azul")["background"])),
        ("botón de borde", col(borde), "#ffffff"),
        ("botones de la cabecera", "#ffffff", col(f"var({noche})")),
    ]


@pytest.mark.parametrize(
    "skin,nombre,letra,fondo",
    [(s, *p) for s in SKINS for p in _pares(s)],
    ids=lambda x: x if isinstance(x, str) and not x.startswith("#") else "",
)
def test_la_letra_del_disfraz_se_lee(skin, nombre, letra, fondo):
    assert _contraste(letra, fondo) >= 4.5, (
        f"{skin}, {nombre}: {letra} sobre {fondo} da {_contraste(letra, fondo):.2f}"
    )


def _tono(color: str) -> str:
    """'rojo', 'verde' o '': el tono de un color, si es de los que en esta página
    significan algo (rojo = devolver, borrar, vencido; verde = radicar, OK).

    Se mira el matiz y cuánto color tiene: un color casi gris o casi negro (como la
    noche de pino de la cabecera) no es de ninguno. El naranja de Halloween (20°)
    tampoco es rojo.
    """
    r, g, b = (int(color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    alto, bajo = max(r, g, b), min(r, g, b)
    if alto - bajo < 60:
        return ""
    d = alto - bajo
    if alto == r:
        h = ((g - b) / d) % 6
    elif alto == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    h = (h * 60) % 360
    if 80 <= h <= 170:
        return "verde"
    if h <= 12 or h >= 340:
        return "rojo"
    return ""


def test_el_tono_reconoce_los_colores_que_significan_algo():
    """La regla de abajo, comprobada con los colores de la propia página."""
    raiz = _root(TEXTO, ":root{")
    assert _tono(raiz["--verde"]) == "verde"
    assert _tono(raiz["--rojo"]) == "rojo"
    assert _tono(raiz["--azul"]) == ""
    # Lo que tenía la Navidad antes de la revisión del 28-10 (y que no debe volver):
    # los botones en verde pino y la raya de las tarjetas en rojo vivo.
    assert _tono("#166534") == "verde" and _tono("#dc2626") == "rojo"
    # Lo de ahora y lo de Halloween no es de ninguno.
    assert {_tono(c) for c in ("#0d2b20", "#6d28d9", "#5b21b6", "#ea580c")} == {""}


@pytest.mark.parametrize("skin", SKINS)
def test_los_botones_y_las_tarjetas_no_toman_el_color_de_un_estado(skin):
    """28-10-2026 (revisión): en esta página el rojo es devolver, borrar y lo vencido,
    y el verde es radicar y OK (el botón verde, RADICADA, «OK radicar», el semáforo).

    En Navidad los botones azules pasaban a verde («Dejar pendiente» quedaba del color
    de «✔ … radicar», al lado) y la raya de las tarjetas de cifras era roja, también
    sobre «OK radicar». Ahora van en la noche de pino de la cabecera.
    """
    d = f'html[data-skin="{skin}"]'
    paleta = {k: v for k, v in _regla(d, hoja=_hoja(skin)).items() if k.startswith("--")}

    def regla(sel: str) -> dict[str, str]:
        return _regla(f"{d} .pagina-preauditoria {sel}", hoja=_hoja(skin))

    colores = {
        "fondo del botón azul": regla(".btn-azul")["background"],
        "letra del botón de borde": regla(".btn-borde")["color"],
        "borde del botón de borde": regla(".btn-borde")["border-color"],
    }
    if skin == "navidad":
        colores["raya de las tarjetas de cifras"] = regla(".kpi")["border-top-color"]
    for parte, valor in colores.items():
        color = _color(valor, paleta)
        assert _tono(color) == "", f"{skin}: {parte} es {color}, que aquí es {_tono(color)}"


# ─── 3. En un navegador de verdad ──────────────────────────────────────────

_NAVEGADOR = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];

// Facturas inventadas: ningún paciente, ninguna factura de verdad.
const items = [];
for (let i = 0; i < 12; i++) {
  const vencida = i < 5;
  items.push({ envio: String(229300 + i), factura: 'PRUEBA' + (100 + i), nit: '900000000',
    f_factura: vencida ? '2026-09-1' + i : '2026-10-2' + (i % 8), valor: 150000 + i * 91000,
    entidad: ['EPS UNO', 'EPS DOS', 'EPS TRES'][i % 3], dias_habiles: vencida ? 14 + i : 3 + (i % 8),
    vencida, texto: vencida ? 'VENCIDA' : 'VIGENTE (quedan ' + (9 - (i % 8)) + ' háb.)' });
}
const RESUMEN = { radicacion_facturas: 1200, radicacion_envios: 85, dgreport_facturas: 990,
  radicacion_ultimo_archivo: 'RADICACION_PRUEBA.xlsx', radicacion_ultimo_cargue: '2026-10-27T15:20:00' };
const PENDIENTES = { items, total: 12, vencidas: 5, valor_vencido: 1660000, page: 1, per_page: 50 };

// 28-10-2026 (revisión): las otras pestañas y las dos ventanas, también con datos
// inventados, para medir que sus tablas y sus enlaces no se disfrazan.
const SEMAFOROS = ['VERDE', 'AMARILLO', 'ROJO', 'VENCIDO', 'COMPLETADO'];
const OFICIOS = { page: 1, per_page: 20, total: 5, items: SEMAFOROS.map((s, i) => ({ id: i + 1,
  numero_radicado: 'OF-PRUEBA-' + i, fecha_recibido: '2026-10-2' + i + 'T10:00:00', recepcionado_por: 'GESTOR DE PRUEBA',
  auditores: ['AUDITOR UNO'], semaforo: { estado: s, dias_vencido: 3, dias_habiles_restantes: 4 },
  envios_escritos: [{ envio: '22930' + i, total_facturas: 3, en_este_oficio: 3 }],
  total_facturas: 3, pendientes: 1, radicar: 1, devueltas: 1, tiene_adres: i === 1 })) };
const ESTADOS = ['NUEVA', 'EN_SUBSANACION', 'RADICADA', 'SUBSANADA', 'DEVUELTA_PEND_SUBSANACION', 'NUEVAMENTE_DEVUELTA', 'BLOQUEADA_LIMITE'];
const FACTURAS = ESTADOS.map((e, i) => ({ id: i + 1, factura: 'PRUEBA' + (200 + i), envio: '22940' + i,
  entidad: 'EPS UNO', valor: 100000 * (i + 1), correo_fe: 'SI', estado: e, ronda: 1, num_subsanacion: 0,
  num_devoluciones: i % 3, max_devoluciones: 3, auditor: 'AUDITOR UNO' }));
const CONSOLIDADO = { items: FACTURAS, total: 7, page: 1, per_page: 50 };
const OFICIO_1 = Object.assign({}, OFICIOS.items[0], { devueltas_sin_oficio: 1, facturas: FACTURAS.slice(0, 4) });
const FACTURA_1 = Object.assign({}, FACTURAS[0], { resultado: 'PENDIENTE', observaciones: '' });
const DEVOLUCIONES = { page: 1, per_page: 20, total: 3, items: [0, 1, 2].map((i) => ({ id: i + 1,
  consecutivo: 'DEV-PRUEBA-' + i, fecha_generado: '2026-10-2' + i + 'T10:00:00', oficio_radicado: 'OF-PRUEBA-' + i,
  total_facturas: 2, total_valor: 300000, generado_por: 'GESTOR DE PRUEBA', pdf_url: '/x.pdf' })) };
const ESTADISTICAS = { total_facturas: 40, auditadas: 30, pendientes: 10, radicar: 18, devueltas: 9, subsanadas: 3,
  nuevamente_devueltas: 2, valor_total: 12345678, max_devoluciones: 3,
  semaforo_oficios: { VERDE: 2, AMARILLO: 1, ROJO: 1, VENCIDO: 1, COMPLETADO: 3 },
  por_auditor: [{ auditor: 'AUDITOR UNO', radicar: 9, devueltas: 4, pendientes: 2, valor: 100 }],
  por_entidad: [{ entidad: 'EPS UNO', radicar: 9, devueltas: 5, pendientes: 3, valor: 100 }],
  reincidentes: [{ factura: 'PRUEBA300', veces_devuelta: 3 }, { factura: 'PRUEBA301', veces_devuelta: 1 }] };

async function contexto(nav, opciones) {
  const ctx = await nav.newContext(Object.assign({ viewport: { width: 1440, height: 900 } }, opciones || {}));
  await ctx.addInitScript(() => {
    localStorage.setItem('hus_token', 'token-de-prueba');
    localStorage.setItem('hus_user', 'COORDINADOR DE PRUEBA');
    localStorage.setItem('hus_rol', 'COORDINADOR');
  });
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    if (u.pathname === '/preauditoria') {
      return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync(path.join(STATIC, 'preauditoria.html')) });
    }
    if (u.pathname.startsWith('/static/')) {
      const archivo = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
      if (!fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
      const tipo = archivo.endsWith('.css') ? 'text/css' : archivo.endsWith('.js') ? 'text/javascript'
        : archivo.endsWith('.png') ? 'image/png' : 'application/octet-stream';
      return route.fulfill({ status: 200, contentType: tipo, body: fs.readFileSync(archivo) });
    }
    const json = (d) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(d) });
    if (u.pathname === '/preauditoria/fuentes/resumen') return json(RESUMEN);
    if (u.pathname === '/preauditoria/fuentes/pendientes-facturacion') return json(PENDIENTES);
    if (u.pathname === '/preauditoria/oficios') return json(OFICIOS);
    if (u.pathname === '/preauditoria/oficios/1') return json(OFICIO_1);
    if (u.pathname === '/preauditoria/consolidado') return json(CONSOLIDADO);
    if (u.pathname === '/preauditoria/facturas/1') return json(FACTURA_1);
    if (u.pathname === '/preauditoria/oficios-devolucion') return json(DEVOLUCIONES);
    if (u.pathname === '/preauditoria/estadisticas') return json(ESTADISTICAS);
    return json({});
  });
  return ctx;
}

async function abrir(ctx, fecha, busqueda) {
  const page = await ctx.newPage();
  page.on('pageerror', (e) => errores.push(e.message));
  await page.clock.setFixedTime(new Date(fecha + 'T10:00:00'));
  await page.goto('http://motor.prueba/preauditoria' + (busqueda || ''), { waitUntil: 'load' });
  await page.waitForSelector('#tb-pendientes-fact td.num');
  await page.waitForTimeout(700);
  return page;
}

const errores = [];

function estado() {
  const b = document.getElementById('banner-festivo-global');
  const a = document.getElementById('disfraz-adornos');
  return {
    skin: document.documentElement.dataset.skin || null,
    letrero: b ? b.textContent.trim() : null,
    quitar: !!(b && b.querySelector('.bf-boton')),
    adornos_en_el_titulo: !!(a && a.parentNode === document.querySelector('.cabecera-titulo')),
    adornos_ocultos: a ? a.getAttribute('aria-hidden') : null,
    adornos_sin_clic: a ? Array.from(a.querySelectorAll('*')).concat([a]).every((e) => getComputedStyle(e).pointerEvents === 'none') : null,
    guardado: localStorage.getItem('_festivo_override'),
  };
}

// La letra de los datos (lo que nombra `sel`), con su fondo de verdad. En Fuentes:
// la tabla de facturas y las cifras.
const SEL_FUENTES = '#tb-pendientes-fact td, #v-fuentes th, #pf-resumen .kpi .v, #pf-resumen .kpi .l, #src-resumen .kpi .v';
function datos(sel) {
  const rgba = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); const p = m[1].split(',').map(parseFloat); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const fondo = (el) => {
    const capas = [];
    for (let n = el; n; n = n.parentElement) {
      const c = rgba(getComputedStyle(n).backgroundColor);
      if (c.a > 0) { capas.push(c); if (c.a >= 1) break; }
    }
    let base = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = capas.length - 1; i >= 0; i--) {
      const c = capas[i];
      base = { r: c.r * c.a + base.r * (1 - c.a), g: c.g * c.a + base.g * (1 - c.a), b: c.b * c.a + base.b * (1 - c.a), a: 1 };
    }
    return base;
  };
  const hex = (c) => '#' + [c.r, c.g, c.b].map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  const salida = [];
  document.querySelectorAll(sel).forEach((el, i) => {
    const letra = rgba(getComputedStyle(el).color), f = fondo(el);
    const l1 = lum(letra), l2 = lum(f);
    salida.push({ i, texto: el.textContent.trim().slice(0, 24), clase: el.parentElement.className || el.tagName, enlace: el.tagName === 'A',
      letra: hex(letra), fondo: hex(f), contraste: (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05) });
  });
  return salida;
}

// Los botones (menos el verde de radicar y el rojo de devolver o borrar) y la raya de
// las tarjetas de cifras no pueden tomar el color de un estado: en esta página el
// rojo es devolver, borrar y lo vencido, y el verde es radicar y OK. Un color casi
// gris o casi negro no es de ninguno, y el naranja de Halloween (20°) no es rojo.
function tonos() {
  const rgba = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(parseFloat); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const tono = (c) => {
    const alto = Math.max(c.r, c.g, c.b), bajo = Math.min(c.r, c.g, c.b), d = alto - bajo;
    if (d < 60) return '';
    let h = alto === c.r ? ((c.g - c.b) / d) % 6 : alto === c.g ? (c.b - c.r) / d + 2 : (c.r - c.g) / d + 4;
    h = (h * 60 + 360) % 360;
    return h >= 80 && h <= 170 ? 'verde' : (h <= 12 || h >= 340) ? 'rojo' : '';
  };
  const malos = [];
  const mirar = (el, parte, valor) => {
    const c = rgba(valor);
    if (!c || c.a < 0.5) return;
    const t = tono(c);
    if (t) malos.push((el.textContent.trim() || el.className) + ' · ' + parte + ' ' + valor + ' (' + t + ')');
  };
  let botones = 0, tarjetas = 0;
  document.querySelectorAll('.btn').forEach((b) => {
    if (b.matches('.btn-verde, .btn-rojo') || /color/.test(b.getAttribute('style') || '')) return;
    botones++;
    const cs = getComputedStyle(b);
    mirar(b, 'fondo', cs.backgroundColor);
    mirar(b, 'letra', cs.color);
    if (cs.borderTopStyle !== 'none' && parseFloat(cs.borderTopWidth) > 0) mirar(b, 'borde', cs.borderTopColor);
  });
  document.querySelectorAll('.kpi').forEach((k) => { tarjetas++; mirar(k, 'raya', getComputedStyle(k).borderTopColor); });
  return { malos, botones, tarjetas };
}

// Lo que se ve al imprimir (o lo que el tema podría cambiar).
function aspecto() {
  const cs = (s, p) => { const e = document.querySelector(s); return e ? getComputedStyle(e, p || null) : null; };
  const b = document.getElementById('banner-festivo-global');
  return {
    pagina: cs('body').backgroundColor + ' ' + cs('body').backgroundImage,
    dibujo: cs('body', '::before').content,
    cabecera: cs('body > header').backgroundColor + ' ' + cs('body > header').backgroundImage,
    raya: cs('body > header', '::after').content,
    cielo: cs('.cabecera-titulo', '::after').content,
    pestana: cs('.tabs button.on').backgroundColor + ' ' + cs('.tabs button.on').color,
    titulo: cs('main h2').color,
    boton: cs('.btn-azul').backgroundColor,
    tarjeta: cs('.kpi').borderTopColor + ' ' + cs('.kpi').borderTopWidth,
    letrero: b ? getComputedStyle(b).display : 'no hay',
  };
}

// El cielo (la luna o la estrella) solo ocupa lo que sobra a la derecha del título.
function cielo() {
  const h = document.querySelector('body > header');
  const caja = document.querySelector('.cabecera-titulo');
  const titulo = caja.querySelector('h1').getBoundingClientRect();
  const real = document.querySelector('.cabecera-titulo .dz-cielo');
  let c;
  if (real) c = real.getBoundingClientRect();
  else {
    const ancho = parseFloat(getComputedStyle(caja, '::after').width) || 0;
    const r = caja.getBoundingClientRect();
    c = { left: titulo.right, right: titulo.right + ancho, top: r.top - 10, bottom: r.bottom + 10, width: ancho };
  }
  const choques = [];
  if (c.width > 0) {
    for (const e of h.querySelectorAll('img, h1, .hd-user, a, button')) {
      const r = e.getBoundingClientRect();
      if (r.left < c.right - 0.5 && c.left < r.right - 0.5 && r.top < c.bottom && c.top < r.bottom) choques.push(e.tagName + '.' + e.className);
    }
  }
  return { ancho: c.width, alto: c.bottom - c.top, cabecera: h.getBoundingClientRect().height, choques };
}

(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const salida = { fechas: {}, datos: {}, aspecto: {}, imprimir: {}, celular: {}, cielo: {}, quieto: {}, pestanas: {}, tonos: {} };

  // La fecha elige el tema, como en el motor.
  for (const fecha of ['2026-10-24', '2026-10-28', '2026-10-31', '2026-11-01', '2026-11-15', '2026-12-25', '2026-12-31', '2027-01-01', '2027-01-03']) {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, fecha);
    salida.fechas[fecha] = await page.evaluate(estado);
    await ctx.close();
  }

  // Lo que es dato, con y sin disfraz; y lo que se ve al imprimir.
  for (const [como, fecha, busqueda] of [['sin', '2026-11-15', '?festivo=off'], ['halloween', '2026-10-28', ''], ['navidad', '2026-11-15', '']]) {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, fecha, busqueda);
    salida.datos[como] = await page.evaluate(datos, SEL_FUENTES);
    salida.aspecto[como] = await page.evaluate(aspecto);
    salida.cielo[como] = {};
    for (const ancho of [1024, 1280, 1366, 1440, 1920]) {
      await page.setViewportSize({ width: ancho, height: 900 });
      await page.waitForTimeout(150);
      salida.cielo[como][ancho] = await page.evaluate(cielo);
    }
    await page.emulateMedia({ media: 'print' });
    await page.waitForTimeout(300);
    salida.imprimir[como] = await page.evaluate(aspecto);
    await ctx.close();
  }

  // 28-10-2026 (revisión): las otras pestañas y las dos ventanas. Sus tablas y sus
  // enlaces (el número de la factura, el radicado del oficio, «No soy yo»), con y
  // sin tema; y los botones y las tarjetas de cada una.
  const PESTANAS = [
    ['oficios', '#tb-oficios td.mono a', '#tb-oficios td, #tb-oficios td a, #tb-oficios .sem'],
    ['consolidado', '#tb-consolidado td.mono a', '#tb-consolidado td, #tb-consolidado td a, #tb-consolidado .chip'],
    ['devoluciones', '#tb-devoluciones td.mono', '#tb-devoluciones td'],
    ['stats', '#tb-reincidentes td.mono', '#tb-reincidentes td, #tb-reincidentes .chip, #st-kpis .kpi .v, #st-kpis .kpi .l, #st-semaforo .kpi .v'],
  ];
  for (const [como, fecha, busqueda] of [['sin', '2026-11-15', '?festivo=off'], ['halloween', '2026-10-28', ''], ['navidad', '2026-11-15', '']]) {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, fecha, busqueda);
    const medidas = {};
    const vistas = [await page.evaluate(tonos)];
    for (const [tab, espera, sel] of PESTANAS) {
      await page.click('.tabs button[data-v="' + tab + '"]');
      await page.waitForSelector(espera);
      await page.mouse.move(0, 0);
      await page.waitForTimeout(250);
      medidas[tab] = await page.evaluate(datos, sel);
      vistas.push(await page.evaluate(tonos));
    }
    await page.evaluate(() => abrirOficio(1));
    await page.waitForSelector('#m-oficio.on #mo-cuerpo table td');
    await page.waitForTimeout(250);
    medidas.ventana_oficio = await page.evaluate(datos, '#mo-cuerpo td, #mo-cuerpo td .chip, #mo-cuerpo .sem, #mo-cuerpo .aviso a');
    vistas.push(await page.evaluate(tonos));
    await page.evaluate(() => cerrarModal('m-oficio'));
    await page.evaluate(() => abrirAuditar(1));
    await page.waitForSelector('#m-auditar.on #au-botones');
    await page.waitForTimeout(250);
    medidas.ventana_auditar = await page.evaluate(datos, '#ma-cuerpo .chip, #ma-cuerpo .aviso, #ma-cuerpo .aviso a');
    vistas.push(await page.evaluate(tonos));
    salida.pestanas[como] = medidas;
    salida.tonos[como] = vistas;
    await ctx.close();
  }

  // 'off' (por la dirección) queda guardado: al volver, sigue normal.
  {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, '2026-11-15', '?festivo=off');
    const antes = await page.evaluate(estado);
    await page.goto('http://motor.prueba/preauditoria', { waitUntil: 'load' });
    await page.waitForTimeout(500);
    salida.off = { antes, al_volver: await page.evaluate(estado) };
    await ctx.close();
  }

  // «Quitar tema» en su temporada: queda quitado (aquí y en el motor).
  {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, '2026-11-15');
    await page.click('#banner-festivo-global .bf-boton');
    await page.waitForTimeout(300);
    const despues = await page.evaluate(estado);
    await page.goto('http://motor.prueba/preauditoria', { waitUntil: 'load' });
    await page.waitForTimeout(500);
    salida.quitar = { despues, al_volver: await page.evaluate(estado) };
    await ctx.close();
  }

  // «Quitar tema» sobre una vista previa: vuelve el tema de la fecha.
  {
    const ctx = await contexto(nav);
    const page = await abrir(ctx, '2026-10-28', '?festivo=navidad');
    const antes = await page.evaluate(estado);
    await page.click('#banner-festivo-global .bf-boton');
    await page.waitForTimeout(300);
    salida.vista_previa = { antes, despues: await page.evaluate(estado) };
    await ctx.close();
  }

  // En el celular: sin desplazamiento a los lados, y el letrero no tapa nada.
  for (const [como, fecha, busqueda] of [['sin', '2026-11-15', '?festivo=off'], ['halloween', '2026-10-28', ''], ['navidad', '2026-11-15', '']]) {
    const ctx = await contexto(nav, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    const page = await abrir(ctx, fecha, busqueda);
    salida.celular[como] = await page.evaluate(() => {
      const r = (s) => { const e = document.querySelector(s); return e ? e.getBoundingClientRect() : null; };
      const b = r('#banner-festivo-global'), h = r('body > header'), t = r('.tabs');
      return { ancho: document.documentElement.scrollWidth, letrero_abajo: b ? b.bottom : null,
        cabecera_arriba: h.top, cabecera_abajo: h.bottom, pestanas_arriba: t.top };
    });
    await ctx.close();
  }

  // Con «menos movimiento» nada se mueve.
  for (const [como, fecha] of [['halloween', '2026-10-28'], ['navidad', '2026-11-15']]) {
    const ctx = await contexto(nav, { reducedMotion: 'reduce' });
    const page = await abrir(ctx, fecha);
    salida.quieto[como] = await page.evaluate(() => {
      const movidos = [];
      for (const e of document.querySelectorAll('#disfraz-adornos, #disfraz-adornos *')) {
        const cs = getComputedStyle(e);
        if (cs.display !== 'none' && cs.animationName !== 'none') movidos.push(e.className);
      }
      const raya = getComputedStyle(document.querySelector('body > header'), '::after').animationName;
      if (raya !== 'none') movidos.push('header::after');
      return movidos;
    });
    await ctx.close();
  }

  salida.errores = errores;
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    guion = tmp_path_factory.mktemp("preauditoria") / "preauditoria.js"
    guion.write_text(_NAVEGADOR, encoding="utf-8")
    r = subprocess.run(
        ["node", str(guion), str(STATIC)],
        capture_output=True,
        text=True,
        timeout=300,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


def test_en_el_navegador_la_pagina_no_da_errores(en_el_navegador):
    assert en_el_navegador["errores"] == []


@pytest.mark.parametrize(
    "fecha,skin",
    [
        ("2026-10-24", None),
        ("2026-10-28", "halloween"),
        ("2026-10-31", "halloween"),
        ("2026-11-01", "navidad"),
        ("2026-11-15", "navidad"),
        ("2026-12-25", "navidad"),
        ("2026-12-31", "navidad"),
        ("2027-01-01", None),  # Año Nuevo: no trae disfraz y aquí no cambia nada
        ("2027-01-03", None),
    ],
)
def test_en_el_navegador_la_fecha_elige_el_disfraz(en_el_navegador, fecha, skin):
    e = en_el_navegador["fechas"][fecha]
    assert e["skin"] == skin, f"{fecha}: {e['skin']}"
    if skin:
        assert e["quitar"], "el letrero trae «Quitar tema»"
        assert ("Halloween" if skin == "halloween" else "Navidad") in e["letrero"]
        assert e["adornos_en_el_titulo"] and e["adornos_ocultos"] == "true"
        assert e["adornos_sin_clic"], "los adornos no reciben clics"
    else:
        assert e["letrero"] is None and not e["adornos_en_el_titulo"]


def test_en_el_navegador_off_la_deja_normal(en_el_navegador):
    o = en_el_navegador["off"]
    for momento in ("antes", "al_volver"):
        assert o[momento]["skin"] is None and o[momento]["letrero"] is None, momento
        assert o[momento]["guardado"] == "off", momento


def test_en_el_navegador_quitar_tema_queda_quitado(en_el_navegador):
    q = en_el_navegador["quitar"]
    assert q["despues"]["skin"] is None
    assert q["despues"]["guardado"] == "off:navidad:2026-11-15"
    assert "Tema quitado" in q["despues"]["letrero"], "dice qué pasó"
    assert q["al_volver"]["skin"] is None and q["al_volver"]["letrero"] is None


def test_en_el_navegador_quitar_una_vista_previa_vuelve_a_la_fecha(en_el_navegador):
    v = en_el_navegador["vista_previa"]
    assert v["antes"]["skin"] == "navidad" and v["antes"]["guardado"] == "navidad"
    assert v["despues"]["skin"] == "halloween", "vuelve el tema de la fecha (28-10)"
    assert v["despues"]["guardado"] is None


def test_en_el_navegador_se_ve_disfrazada(en_el_navegador):
    sin, h, n = (en_el_navegador["aspecto"][k] for k in ("sin", "halloween", "navidad"))
    for skin, con in (("halloween", h), ("navidad", n)):
        for parte in ("pagina", "cabecera", "pestana", "titulo", "boton", "tarjeta"):
            assert con[parte] != sin[parte], f"{skin}: {parte} sigue igual que sin tema"
        assert con["dibujo"] == '""', f"{skin}: falta el dibujo del fondo"
        assert con["raya"] == '""', f"{skin}: falta la raya o la guirnalda"
        assert con["tarjeta"].endswith("3px"), f"{skin}: las tarjetas sin el borde del tema"
        assert con["letrero"] == "block"
    assert h["cielo"] == '""', "en Halloween la luna va a la derecha del título"
    # El cielo de la Navidad es un pedazo real (con la nieve adentro), no el ::after.
    assert n["cielo"] == "none"


@pytest.mark.parametrize("skin", SKINS)
def test_en_el_navegador_lo_que_es_dato_no_se_disfraza(en_el_navegador, skin):
    """La tabla, las cifras, «VENCIDA» y el rojo de lo vencido: mismos colores, y se leen."""
    sin, con = en_el_navegador["datos"]["sin"], en_el_navegador["datos"][skin]
    assert len(con) == len(sin) >= 80, "se midió la tabla entera y las cifras"
    vencidas = [c for c in con if c["texto"] == "VENCIDA"]
    assert len(vencidas) == 5
    rojos = [c for c in con if c["letra"] == "#d93025"]
    assert len(rojos) == 2, "las dos cifras de lo vencido van en rojo"
    for a, b in zip(sin, con):
        assert (b["letra"], b["fondo"]) == (a["letra"], a["fondo"]), (
            f"{skin} cambió el dato «{b['texto']}»: {a['letra']}/{a['fondo']} → {b['letra']}/{b['fondo']}"
        )
        assert b["contraste"] >= 4.5, f"{skin}: «{b['texto']}» da {b['contraste']:.2f}"
    # La fila de lo vencido sigue rosada.
    assert {c["fondo"] for c in vencidas} == {"#fde8e6"}


# Cuántos enlaces hay en cada parte: el radicado de los 5 oficios, el número de las 7
# facturas del Consolidado y «No soy yo — cambiar de usuario» en cada ventana.
_ENLACES = {
    "oficios": 5,
    "consolidado": 7,
    "devoluciones": 0,
    "stats": 0,
    "ventana_oficio": 1,
    "ventana_auditar": 1,
}


@pytest.mark.parametrize("donde", list(_ENLACES))
@pytest.mark.parametrize("skin", SKINS)
def test_en_el_navegador_las_tablas_de_cada_pestana_no_se_disfrazan(en_el_navegador, skin, donde):
    """28-10-2026 (revisión): la prueba de arriba solo medía la tabla de Fuentes.

    En el Consolidado y en Oficios, el número de cada factura y el radicado de cada
    oficio son enlaces, y la regla de los enlaces del motor los ponía verdes en
    Navidad (el verde de RADICADA) y morados en Halloween. Ahora se miden todas las
    pestañas y las dos ventanas: mismos colores que sin tema, y el enlace en el azul
    de la página.
    """
    sin = en_el_navegador["pestanas"]["sin"][donde]
    con = en_el_navegador["pestanas"][skin][donde]
    assert len(con) == len(sin) > 0, f"{donde}: no se midió nada"
    for a, b in zip(sin, con):
        assert (b["texto"], b["letra"], b["fondo"]) == (a["texto"], a["letra"], a["fondo"]), (
            f"{skin}, {donde}: «{b['texto']}» {a['letra']}/{a['fondo']} → {b['letra']}/{b['fondo']}"
        )
    enlaces = [c for c in con if c["enlace"]]
    assert len(enlaces) == _ENLACES[donde], f"{donde}: {[e['texto'] for e in enlaces]}"
    for e in enlaces:
        assert e["letra"] == "#0b3d91", (
            f"{skin}, {donde}: el enlace «{e['texto']}» va en {e['letra']}"
        )
        assert e["contraste"] >= 4.5, f"{skin}, {donde}: «{e['texto']}» da {e['contraste']:.2f}"


@pytest.mark.parametrize("como", ["sin", *SKINS])
def test_en_el_navegador_ningun_boton_ni_tarjeta_toma_el_color_de_un_estado(en_el_navegador, como):
    """28-10-2026 (revisión): en Navidad, «Dejar pendiente» quedaba verde al lado de
    «✔ Soportes completos — radicar», y las tarjetas de cifras llevaban una raya roja,
    también «OK radicar». Se miran todas las pestañas y las dos ventanas."""
    vistas = en_el_navegador["tonos"][como]
    assert sum(v["botones"] for v in vistas) >= 40, "se miraron los botones de todas las vistas"
    assert sum(v["tarjetas"] for v in vistas) >= 10, "y las tarjetas de cifras"
    malos = sorted({m for v in vistas for m in v["malos"]})
    assert not malos, f"{como}: {malos}"


@pytest.mark.parametrize("skin", SKINS)
def test_en_el_navegador_al_imprimir_no_sale_nada_del_tema(en_el_navegador, skin):
    sin, con = en_el_navegador["imprimir"]["sin"], en_el_navegador["imprimir"][skin]
    assert con["letrero"] == "none", "el letrero no se imprime"
    for parte in ("pagina", "dibujo", "cabecera", "raya", "cielo", "pestana", "titulo", "boton"):
        assert con[parte] == sin[parte], f"{skin}: al imprimir cambia {parte}"
    assert con["tarjeta"] == sin["tarjeta"]


@pytest.mark.parametrize("skin", SKINS)
def test_en_el_navegador_el_cielo_no_tapa_nada(en_el_navegador, skin):
    """La luna y la estrella van en el espacio que sobra a la derecha del título."""
    for ancho, c in en_el_navegador["cielo"][skin].items():
        assert not c["choques"], f"{skin} a {ancho} px: el cielo queda detrás de {c['choques']}"
    grande = en_el_navegador["cielo"][skin]["1440"]
    assert grande["ancho"] >= 60, f"{skin}: en 1440 px el cielo sí se ve ({grande['ancho']})"
    assert abs(grande["alto"] - grande["cabecera"]) <= 1, "de arriba abajo de la cabecera"
    assert all(c["ancho"] == 0 for c in en_el_navegador["cielo"]["sin"].values())


@pytest.mark.parametrize("como", ["sin", *SKINS])
def test_en_el_navegador_el_celular_no_se_corre_a_los_lados(en_el_navegador, como):
    c = en_el_navegador["celular"][como]
    assert c["ancho"] <= 390, f"{como}: la página mide {c['ancho']} px en un celular de 390"
    assert c["cabecera_abajo"] <= c["pestanas_arriba"], "la cabecera no tapa las pestañas"
    if como != "sin":
        assert c["letrero_abajo"] <= c["cabecera_arriba"], "el letrero no tapa la cabecera"


@pytest.mark.parametrize("skin", SKINS)
def test_en_el_navegador_con_menos_movimiento_nada_se_mueve(en_el_navegador, skin):
    assert en_el_navegador["quieto"][skin] == []


def test_la_hoja_de_cada_disfraz_tiene_su_parte_de_la_preauditoria():
    """Cada disfraz nombra lo de la Pre-auditoría en su sección 12."""
    for skin in SKINS:
        css = _hoja(skin).read_text(encoding="utf-8")
        assert "── 12. La Pre-auditoría (/preauditoria)" in css, skin
        assert re.search(r"\.pagina-preauditoria \.tabs button\.on \{", css), skin
