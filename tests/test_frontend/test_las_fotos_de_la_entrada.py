"""Las fotos de la temporada en la entrada del motor (01-12-2026, PN-95).

Yesid, 01-12-2026, con cinco fotos de Navidad: «SE PODRIAN COLOCAR ESAS FOTOS
AL INICIO DEL MOTOR DE GLOSAS». Con la captura del ingreso de Medifolios:
«QUE QUEDE ALGO ASI COMO ESTA», «PERO EN LA DE NOSOTROS».

Lo hace static/v2/v2-ingreso-fotos.js, con los estilos de static/v2/v2.css.
Aquí se comprueba:

1. Las fotos: están todas, son WebP y pesan poco (la entrada es lo primero
   que se abre cada mañana, también por el túnel).
2. La página las carga, y la letra manuscrita del saludo también (sin ella,
   en Windows salía en Comic Sans).
3. La temporada: del 1-11 al 31-12, aunque el tema esté quitado; una vista
   previa de otro tema no lleva fotos.
4. En un navegador de verdad: los textos salen de la página (no hay frases
   nuevas), las rayitas y la pausa funcionan, la letra se lee sobre el velo,
   con «menos movimiento» no pasan solas, en el celular la caja de entrar no
   baja, y fuera de temporada la entrada queda como siempre.

   El reloj de la página está quieto: las fotos solo pasan cuando la prueba lo
   adelanta (page.clock.runFor). Así lo que se mide no depende de qué tan
   cargado esté el equipo (14-12-2026).
"""

from __future__ import annotations

import html
import json
import re
import shutil
import struct
import subprocess
from pathlib import Path

import pytest
from test_el_tema_de_halloween_se_nota import _modulos_de_node

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
JS = STATIC / "v2" / "v2-ingreso-fotos.js"
CSS = (STATIC / "v2" / "v2.css").read_text(encoding="utf-8")
HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
FESTIVOS = STATIC / "temas-festivos.js"
CARPETA = STATIC / "fotos-ingreso"


def _fotos_del_js() -> list[str]:
    return re.findall(r"archivo: '([a-z0-9-]+)'", JS.read_text(encoding="utf-8"))


def _medidas_webp(ruta: Path) -> tuple[int, int]:
    """Ancho y alto de un WebP, leídos de su cabecera (sin Pillow)."""
    datos = ruta.read_bytes()
    assert datos[:4] == b"RIFF" and datos[8:12] == b"WEBP", f"{ruta.name} no es WebP"
    trozo = datos[12:16]
    if trozo == b"VP8 ":
        ancho, alto = struct.unpack("<HH", datos[26:30])
        return ancho & 0x3FFF, alto & 0x3FFF
    if trozo == b"VP8L":
        b = datos[21:25]
        bits = int.from_bytes(b, "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if trozo == b"VP8X":
        return int.from_bytes(datos[24:27], "little") + 1, int.from_bytes(
            datos[27:30], "little"
        ) + 1
    raise AssertionError(f"{ruta.name}: trozo WebP desconocido {trozo!r}")


# ─── 1. Las fotos ──────────────────────────────────────────────────────────


def test_estan_todas_las_fotos_que_nombra_el_carrusel():
    fotos = _fotos_del_js()
    assert fotos == [f"navidad-{i}" for i in range(1, 6)], (
        "las cinco, en el orden en que las mandó Yesid"
    )
    for f in fotos:
        for ancho in (1600, 800):
            assert (CARPETA / f"{f}-{ancho}.webp").is_file(), f"falta {f}-{ancho}.webp"
    # Y no sobra ninguna: lo que está en la carpeta lo usa alguien.
    en_carpeta = {p.name for p in CARPETA.iterdir()}
    usadas = {f"{f}-{a}.webp" for f in fotos for a in (1600, 800)}
    assert en_carpeta == usadas


def test_las_fotos_tienen_su_tamano_y_pesan_poco():
    total_grandes = 0
    for f in _fotos_del_js():
        for ancho, tope_kb in ((1600, 220), (800, 100)):
            ruta = CARPETA / f"{f}-{ancho}.webp"
            w, h = _medidas_webp(ruta)
            assert w == ancho, f"{ruta.name}: {w} px de ancho"
            assert 1.45 <= w / h <= 1.55, f"{ruta.name}: {w}×{h} no es una foto de 3 × 2"
            kb = ruta.stat().st_size / 1024
            assert kb <= tope_kb, f"{ruta.name} pesa {kb:.0f} KB (tope {tope_kb})"
            if ancho == 1600:
                total_grandes += kb
    assert total_grandes <= 700, f"las cinco grandes pesan {total_grandes:.0f} KB"


# ─── 2. La página las carga ────────────────────────────────────────────────


def test_la_pagina_carga_el_carrusel_despues_de_la_base():
    base = HTML.index('<script src="/static/v2/v2-base.js"></script>')
    fotos = HTML.index('<script src="/static/v2/v2-ingreso-fotos.js"></script>')
    arranque = HTML.index("V2.arrancar();")
    assert base < fotos < arranque


def test_la_entrada_muestra_y_para_las_fotos():
    i = BASE.index("function mostrarIngreso(")
    assert "FotosDelIngreso.mostrar()" in BASE[i : BASE.index("\n  }\n", i)]
    j = BASE.index("function abrirLaAplicacion(")
    assert "FotosDelIngreso.parar()" in BASE[j : BASE.index("paso('menú'", j)]


def test_la_pagina_carga_la_letra_manuscrita_del_saludo():
    """tema-navidad.css y el saludo de las fotos piden Dancing Script. La
    página nueva no la cargaba: el saludo salía en la letra de reemplazo del
    navegador («cursive», que en Windows es Comic Sans).

    03-12-2026: la sirve el motor (static/fuentes/), no Google Fonts."""
    assert '<link rel="stylesheet" href="/static/fuentes/fuentes.css"/>' in HTML
    letras = (RAIZ / "static" / "fuentes" / "fuentes.css").read_text(encoding="utf-8")
    assert "font-family: 'Dancing Script';" in letras and "font-weight: 400 700;" in letras
    assert (RAIZ / "static" / "fuentes" / "dancing-script-latin.woff2").exists()
    assert '"Dancing Script", cursive' in CSS


def test_el_javascript_compila():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "--check", str(JS)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


def test_los_textos_no_se_escriben_con_innerhtml():
    """Los textos van con textContent; innerHTML solo lleva los dos dibujos fijos."""
    codigo = JS.read_text(encoding="utf-8")
    assert codigo.count(".innerHTML") == 1
    assert "pausa.innerHTML = ICONO_PAUSA + ICONO_SEGUIR" in codigo


# ─── 3. La temporada ───────────────────────────────────────────────────────

_TEMPORADA = r"""
const vm = require('vm');
const fs = require('fs');
const [festivos, fotos, casosJson] = process.argv.slice(1);
const _Fecha = Date;
let HOY = [2026, 11, 1];
global.Date = class extends _Fecha {
  constructor(...a) { if (a.length) super(...a); else super(HOY[0], HOY[1], HOY[2], 10, 0, 0); }
  static now() { return new _Fecha(HOY[0], HOY[1], HOY[2], 10).getTime(); }
};
global.window = global;
global.document = { querySelector: () => null, addEventListener: () => {} };
vm.runInThisContext(fs.readFileSync(festivos, 'utf8'));
vm.runInThisContext(fs.readFileSync(fotos, 'utf8'));
const salida = [];
for (const c of JSON.parse(casosJson)) {
  HOY = c.hoy;
  window._temaFestivoActual = c.viendo === 'apagado' ? null : c.viendo ? TEMAS_FESTIVOS[c.viendo] : undefined;
  const t = FotosDelIngreso.temporada();
  salida.push(t ? t.clave : null);
}
console.log(JSON.stringify(salida));
"""

# (hoy con el mes de 0 a 11, el tema que se está viendo, temporada con fotos)
_CASOS = [
    ((2026, 10, 1), None, "navidad"),
    ((2026, 11, 1), None, "navidad"),
    ((2026, 11, 31), None, "navidad"),
    ((2027, 0, 1), None, None),  # Año Nuevo no trae fotos
    ((2026, 9, 31), None, None),  # Halloween tampoco
    ((2027, 5, 15), None, None),
    # El tema quitado en ese navegador: las fotos van por la fecha.
    ((2026, 11, 1), "apagado", "navidad"),
    ((2027, 2, 1), "apagado", None),
    # Una vista previa manda: otro tema en diciembre no lleva fotos, y la
    # Navidad mirada en marzo sí.
    ((2026, 11, 1), "halloween", None),
    ((2027, 2, 1), "navidad", "navidad"),
]


def test_la_temporada_de_las_fotos():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    casos = [{"hoy": list(h), "viendo": v} for h, v, _ in _CASOS]
    r = subprocess.run(
        ["node", "-e", _TEMPORADA, str(FESTIVOS), str(JS), json.dumps(casos)],
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
    )
    assert r.returncode == 0, r.stderr[-1500:]
    obtenido = json.loads(r.stdout.strip().splitlines()[-1])
    for (hoy, viendo, esperado), sale in zip(_CASOS, obtenido):
        assert sale == esperado, f"{hoy} viendo {viendo}: {sale} (esperaba {esperado})"


# ─── 4. En un navegador de verdad ──────────────────────────────────────────

_NAVEGADOR = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
const TIPOS = { '.css': 'text/css', '.js': 'text/javascript', '.html': 'text/html; charset=utf-8',
  '.webp': 'image/webp', '.png': 'image/png', '.svg': 'image/svg+xml' };

async function abrir(nav, o) {
  const ctx = await nav.newContext({ viewport: { width: o.ancho || 1440, height: o.alto || 900 },
    reducedMotion: o.menos ? 'reduce' : 'no-preference' });
  await ctx.addInitScript((g) => { try { if (g) localStorage.setItem('_festivo_override', g); } catch (e) {} }, o.guardado || '');
  const page = await ctx.newPage();
  const errores = [];
  page.on('pageerror', (e) => errores.push(String(e)));
  // El reloj de la página queda quieto desde antes de abrirla: solo avanza cuando
  // la prueba lo dice (runFor). Con install solo, corría con la hora de verdad
  // mientras la página cargaba y mientras la prueba medía, y con el equipo
  // cargado la foto pasaba sola antes de la primera medida (14-12-2026).
  await page.clock.install({ time: new Date(o.fecha) });
  await page.clock.pauseAt(new Date(o.fecha));
  await page.route('**/*', async (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    const archivo = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!u.pathname.startsWith('/static/') || !fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    // Las fotos que nombra o.lentas llegan o.demora ms tarde, como con el equipo cargado.
    if (o.lentas && o.lentas.test(u.pathname)) await new Promise((listo) => setTimeout(listo, o.demora));
    return route.fulfill({ status: 200, contentType: TIPOS[path.extname(archivo)] || 'application/octet-stream',
      body: fs.readFileSync(archivo) });
  });
  const desde = Date.now();
  await page.goto('http://motor.prueba/static/v2.html' + (o.busqueda || ''), { waitUntil: 'load' });
  await page.clock.runFor(300);
  return { ctx, page, errores, desde };
}

const medir = (page) => page.evaluate(() => {
  const panel = document.querySelector('#login-screen .login-hero');
  const p = panel.getBoundingClientRect();
  const cs = (el, x) => getComputedStyle(el, x || null);
  const caja = (el) => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, der: r.right - p.left }; };
  const fotos = Array.from(document.querySelectorAll('.lh-foto'));
  const mensajes = Array.from(document.querySelectorAll('.lh-mensaje'));
  return {
    con_fotos: panel.classList.contains('lh-con-fotos'),
    capa_oculta: document.querySelector('.lh-fotos') ? document.querySelector('.lh-fotos').getAttribute('aria-hidden') : null,
    fotos: fotos.map((f) => ({ src: f.getAttribute('src'), srcset: f.getAttribute('srcset'), activa: f.classList.contains('activa'),
      alt: f.getAttribute('alt') })),
    mensajes: mensajes.map((m) => ({ titulo: m.querySelector('.lh-titulo').textContent, texto: m.querySelector('.lh-texto').textContent,
      activo: m.classList.contains('activo'), oculto: m.getAttribute('aria-hidden'), saludo: m.classList.contains('lh-saludo'),
      titulo_caja: caja(m.querySelector('.lh-titulo')), texto_caja: caja(m.querySelector('.lh-texto')),
      letra: cs(m.querySelector('.lh-titulo')).fontFamily })),
    rayas: Array.from(document.querySelectorAll('.lh-raya')).map((r) => ({ vista: r.classList.contains('vista'),
      actual: r.getAttribute('aria-current'), etiqueta: r.getAttribute('aria-label'), caja: caja(r) })),
    pausa: document.querySelector('.lh-pausa') ? { etiqueta: document.querySelector('.lh-pausa').getAttribute('aria-label'),
      caja: caja(document.querySelector('.lh-pausa')) } : null,
    vivo: document.querySelector('.lh-mensajes') ? document.querySelector('.lh-mensajes').getAttribute('aria-live') : null,
    estado: window.FotosDelIngreso.estado(),
    frase: cs(document.querySelector('.login-hero-subclaim')).display,
    puntos: cs(document.querySelector('.login-hero-bullets')).display,
    adorno: cs(panel, '::after').display,
    saludo_sobre_el_nombre: cs(document.querySelector('.login-hero-claim'), '::before').content,
    alto_panel: p.height,
    ancho_panel: p.width,
    texto_a_la_vista: mensajes.length ? cs(mensajes[0].querySelector('.lh-texto')).display : null,
    fundido: fotos.length ? cs(fotos[0]).transitionDuration : null,
    disfraz: document.documentElement.dataset.skin || null,
  };
});

(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = { errores: [] };
  const juntar = (a) => salida.errores.push(...a.errores);

  // En diciembre, con el tema quitado (como lo tenía Yesid). Las dos fotos que se
  // piden al abrir llegan 8 s tarde, más de lo que dura cada foto (7 s).
  let a = await abrir(nav, { fecha: '2026-12-01T10:00:00', guardado: 'off',
    lentas: /\/navidad-[12]-/, demora: 8000 });
  salida.inicio = await medir(a.page);
  salida.inicio_ms = Date.now() - a.desde;  // la hora de verdad, no la de la página
  await a.page.click('.lh-raya >> nth=2');
  salida.tercera = await medir(a.page);
  await a.page.click('.lh-pausa');
  salida.en_pausa = await medir(a.page);
  await a.page.clock.runFor(15000);
  salida.en_pausa_luego = (await medir(a.page)).estado;
  await a.page.click('.lh-pausa');
  // El mouse y el teclado salen del panel: vuelve a pasar sola.
  await a.page.mouse.move(1300, 450);
  await a.page.evaluate(() => document.activeElement.blur());
  await a.page.clock.runFor(7100);
  salida.sola = (await medir(a.page)).estado;
  await a.page.evaluate(() => window.FotosDelIngreso.parar());
  salida.al_entrar = (await medir(a.page)).estado;
  await a.page.evaluate(() => window.FotosDelIngreso.mostrar());
  salida.al_volver = await medir(a.page);
  juntar(a); await a.ctx.close();

  // Una pantalla angosta: el texto llega más lejos dentro del panel.
  a = await abrir(nav, { fecha: '2026-12-01T10:00:00', guardado: 'off', ancho: 1100, alto: 800 });
  salida.angosta = await medir(a.page);
  juntar(a); await a.ctx.close();

  // En diciembre, con el tema puesto.
  a = await abrir(nav, { fecha: '2026-12-01T10:00:00' });
  salida.con_tema = await medir(a.page);
  juntar(a); await a.ctx.close();

  // Fuera de temporada, y con la vista previa de otro tema.
  a = await abrir(nav, { fecha: '2027-02-01T10:00:00' });
  salida.febrero = await medir(a.page);
  juntar(a); await a.ctx.close();
  a = await abrir(nav, { fecha: '2026-12-01T10:00:00', busqueda: '?festivo=halloween' });
  salida.vista_halloween = await medir(a.page);
  juntar(a); await a.ctx.close();

  // Con «menos movimiento» en el equipo.
  a = await abrir(nav, { fecha: '2026-12-01T10:00:00', menos: true });
  salida.menos = await medir(a.page);
  await a.page.clock.runFor(15000);
  salida.menos_luego = (await medir(a.page)).estado;
  juntar(a); await a.ctx.close();

  // En el celular.
  a = await abrir(nav, { fecha: '2026-12-01T10:00:00', ancho: 390, alto: 844 });
  salida.celular = await medir(a.page);
  juntar(a); await a.ctx.close();

  await nav.close();
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("fotos") / "fotos.js"
    archivo.write_text(_NAVEGADOR, encoding="utf-8")
    import os

    r = subprocess.run(
        ["node", str(archivo), str(STATIC)],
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


def test_sin_errores_en_la_pagina(en_el_navegador):
    assert en_el_navegador["errores"] == []


def test_aunque_las_fotos_tarden_la_primera_medida_es_de_la_foto_1(en_el_navegador):
    """14-12-2026: en la verificación completa, con el equipo muy cargado, la
    medida «inicio» ya traía la foto 2 y fallaron las dos pruebas siguientes.
    La página cambia de foto cada CADA ms (7 s), y el reloj de la página corría
    con la hora de verdad mientras abría: si abrir y medir tardaba más de 7 s, la
    primera foto ya había pasado. Ahora el reloj queda quieto hasta que la prueba
    lo adelanta.

    Para que esto no dependa de la suerte, en «inicio» las dos primeras fotos
    llegan 8 s tarde: con el reloj corriendo, esta corrida falla siempre."""
    cada = int(re.search(r"var CADA = (\d+);", JS.read_text(encoding="utf-8")).group(1))
    assert en_el_navegador["inicio_ms"] > cada, (
        f"abrir y medir tardó {en_el_navegador['inicio_ms']} ms, menos que una foto "
        f"({cada} ms): así esta prueba no comprueba nada"
    )
    assert [f["activa"] for f in en_el_navegador["inicio"]["fotos"]] == [
        True,
        False,
        False,
        False,
        False,
    ]


def test_en_diciembre_salen_las_cinco_fotos_aunque_el_tema_este_quitado(en_el_navegador):
    d = en_el_navegador["inicio"]
    assert d["disfraz"] is None, "el tema estaba quitado"
    assert d["con_fotos"] and d["capa_oculta"] == "true"
    assert len(d["fotos"]) == len(d["mensajes"]) == len(d["rayas"]) == 5
    assert [f["activa"] for f in d["fotos"]] == [True, False, False, False, False]
    assert all(f["alt"] == "" for f in d["fotos"]), (
        "las fotos son de adorno: el lector de pantalla no las lee"
    )
    # Se pide la primera y la que sigue; las demás, cuando les toca.
    assert d["fotos"][0]["src"] == "/static/fotos-ingreso/navidad-1-1600.webp"
    assert "navidad-1-800.webp 800w" in d["fotos"][0]["srcset"]
    assert d["fotos"][1]["src"] and not d["fotos"][2]["src"]
    assert d["estado"]["corriendo"] and not d["estado"]["pausado"]
    assert d["pausa"]["etiqueta"] == "Pausar las fotos"
    assert d["vivo"] == "off", "mientras pasan solas, el lector de pantalla no se interrumpe"


def _texto_de_la_entrada() -> str:
    i = HTML.index('<section class="login-hero"')
    seccion = HTML[i : HTML.index("</section>", i)]
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", seccion)))


def test_los_textos_salen_de_la_pagina_y_del_tema(en_el_navegador):
    m = en_el_navegador["inicio"]["mensajes"]
    assert m[0]["saludo"] and m[0]["titulo"] == "¡Feliz Navidad!"
    assert m[0]["texto"].startswith("SINAC SC les desea una feliz Navidad"), (
        "sin el emoji del aviso"
    )
    assert "Dancing Script" in m[0]["letra"]
    assert m[1]["titulo"] == "Las respuestas técnicas y jurídicas a las glosas de las entidades"
    assert m[1]["texto"].startswith("Con la norma colombiana y la Resolución 2284 de 2023.")
    # Ninguna frase nueva: cada título y cada texto (fuera del saludo) está en
    # la entrada de static/v2.html, y el saludo, en el tema.
    entrada = _texto_de_la_entrada().lower()
    festivos = FESTIVOS.read_text(encoding="utf-8")
    assert m[0]["texto"] in festivos
    for x in m[1:]:
        for parte in (x["titulo"], x["texto"]):
            assert parte and parte.lower() in entrada, f"frase que no está en la entrada: {parte}"
    assert [x["titulo"] for x in m[2:]] == [
        "Escritos con las normas verificadas",
        "Cada escrito dice si está listo para radicar y por qué",
        "Los soportes, con su archivo y su página",
    ]
    assert [x["oculto"] for x in m] == [None, "true", "true", "true", "true"]


@pytest.mark.parametrize("caso", ["inicio", "angosta"])
def test_la_letra_se_lee_sobre_el_velo(en_el_navegador, caso):
    """Peor caso: una foto blanca debajo del velo. El velo es más claro a la
    derecha; donde termina cada texto, la letra blanca queda a 4,5 a 1 o más
    (3 a 1 para los títulos, que son letra grande). En una pantalla de 1440 y
    en una angosta de 1100: con el velo medido en porcentaje, en la angosta
    el final del saludo quedaba a 4,47 a 1."""
    paradas = re.search(
        r"linear-gradient\(90deg, rgba\(8, 18, 44, \.(\d+)\) 0, rgba\(8, 18, 44, \.(\d+)\) (\d+)px, "
        r"rgba\(8, 18, 44, \.(\d+)\) 100%\)",
        CSS,
    )
    assert paradas, "no se encontró el velo de las fotos en v2.css"
    a0, a1, hasta, a2 = (
        float("0." + paradas.group(i)) if i != 3 else float(paradas.group(i)) for i in (1, 2, 3, 4)
    )
    ancho = en_el_navegador[caso]["ancho_panel"]

    def opacidad(x: float) -> float:
        if x <= hasta:
            return a0 + (a1 - a0) * x / hasta
        return a1 + (a2 - a1) * (x - hasta) / max(ancho - hasta, 1)

    def luz(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def contraste_sobre_blanco(alfa: float) -> float:
        r, g, b = (alfa * v + (1 - alfa) * 255 for v in (8, 18, 44))
        fondo = 0.2126 * luz(r) + 0.7152 * luz(g) + 0.0722 * luz(b)
        return 1.05 / (fondo + 0.05)

    for m in en_el_navegador[caso]["mensajes"]:
        assert contraste_sobre_blanco(opacidad(m["texto_caja"]["der"])) >= 4.5, m["texto"]
        assert contraste_sobre_blanco(opacidad(m["titulo_caja"]["der"])) >= 3, m["titulo"]


def test_las_rayitas_llevan_a_cada_foto(en_el_navegador):
    d = en_el_navegador["tercera"]
    assert [f["activa"] for f in d["fotos"]] == [False, False, True, False, False]
    assert [r["vista"] for r in d["rayas"]] == [True, True, True, False, False]
    assert [r["actual"] for r in d["rayas"]] == [None, None, "true", None, None]
    assert d["rayas"][2]["etiqueta"] == "Ver la foto 3 de 5"
    assert d["vivo"] == "polite", "la que escoge la persona sí se lee"
    assert d["fotos"][3]["src"], "la siguiente ya se pidió"
    # Se alcanzan con el dedo: 24 × 24 px o más.
    for r in d["rayas"]:
        assert r["caja"]["w"] >= 24 and r["caja"]["h"] >= 24
    assert d["pausa"]["caja"]["w"] >= 24 and d["pausa"]["caja"]["h"] >= 24


def test_la_pausa_las_detiene_y_las_vuelve_a_pasar(en_el_navegador):
    d = en_el_navegador
    assert d["en_pausa"]["pausa"]["etiqueta"] == "Seguir pasando las fotos"
    assert d["en_pausa"]["estado"]["pausado"] and not d["en_pausa"]["estado"]["corriendo"]
    assert d["en_pausa_luego"]["actual"] == 2, "en pausa no cambió en 15 segundos"
    assert not d["sola"]["pausado"] and d["sola"]["actual"] == 3, (
        "sin pausa, a los 7 segundos pasó a la siguiente"
    )


def test_al_entrar_dejan_de_pasar_y_al_volver_siguen(en_el_navegador):
    d = en_el_navegador
    assert not d["al_entrar"]["activo"] and not d["al_entrar"]["corriendo"]
    v = d["al_volver"]
    assert v["estado"]["activo"] and v["estado"]["corriendo"]
    assert len(v["fotos"]) == 5, "volver a la entrada no duplica las fotos"


def test_con_fotos_sobran_los_adornos_y_los_tres_puntos(en_el_navegador):
    for caso in ("inicio", "con_tema"):
        d = en_el_navegador[caso]
        assert d["frase"] == "none" and d["puntos"] == "none", caso
        assert d["adorno"] == "none", f"{caso}: la retícula o el paisaje siguen encima de la foto"
        assert d["saludo_sobre_el_nombre"] in ("none", "normal"), caso
    assert en_el_navegador["con_tema"]["disfraz"] == "navidad"
    assert en_el_navegador["con_tema"]["con_fotos"]


def test_fuera_de_temporada_la_entrada_queda_como_siempre(en_el_navegador):
    for caso in ("febrero", "vista_halloween"):
        d = en_el_navegador[caso]
        assert not d["con_fotos"] and d["fotos"] == [] and d["rayas"] == [], caso
        assert d["frase"] == "block" and d["puntos"] == "flex", caso
        assert not d["estado"]["armado"], caso


def test_con_menos_movimiento_no_pasan_solas(en_el_navegador):
    d = en_el_navegador["menos"]
    assert d["estado"]["pausado"] and not d["estado"]["corriendo"]
    assert d["pausa"]["etiqueta"] == "Seguir pasando las fotos"
    assert d["fundido"] == "0s", "sin fundido"
    assert en_el_navegador["menos_luego"]["actual"] == 0


def test_en_el_celular_la_caja_de_entrar_no_baja(en_el_navegador):
    d = en_el_navegador["celular"]
    assert d["con_fotos"]
    assert d["texto_a_la_vista"] == "none", "en la franja va solo el título de cada foto"
    assert d["alto_panel"] <= 360, f"la franja de arriba mide {d['alto_panel']:.0f} px"
