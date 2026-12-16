"""D.A.N.Y, el robotcito del motor (20-11-2026, PN-68; el nombre, PN-72 y PN-97).

Se llamó Glosín hasta que Yesid, el mismo 20-11-2026, pidió: «quiero que glosin
se llame DAN». El 02-12-2026, viendo la vista previa en 3D, pidió: «el robot se
llame D.A.N.Y». El código y este archivo siguen diciendo Glosin.

Yesid, 20-11-2026: «como haria para tener una mascota interactiva en la pagina de
motor de glosas». Del prototipo escogió el robot: «me gusta esa mascota sobre todo
el robot con todas esa interaciones pero hazlo mas bonito mas cariñoso que de
ternura no miedo»; lo quiso «encendida» (para todos, con «Esconder» a un clic); le
puso nombre: «Glosín - ese me gusta»; y los colores: «que sus colores sean verde y
azul como el logo de sinac».

El dibujo cambió el 26-11-2026 (PN-83). Yesid: «me gustaria que DAN fuera mas asi
mas vomo amigable mas tierno, claro que de cuerpo completo»; con el boceto: «me
gusta DAN, hazlo así». Cada estado tiene su postura y su boca, y en la barra va de
cuerpo completo (antes se recortaba a la cabeza).

Se prueba sobre el código y en el navegador, contra el motor de verdad (con las
glosas inventadas de tests/test_frontend/navegador/motor_de_la_bandeja.py):
- encendido para todos: de cuerpo completo en la barra de arriba, con gorro en
  Navidad;
- cada estado, con su postura y su boca;
- tocarlo: corazones y lo de hoy, de /vida/saludo; «Otra cosa»; Escape cierra;
  el botón del globo lleva a donde dice;
- piensa y celebra cuando las pantallas se lo piden;
- en «Analizar» se sienta sobre la caja de la glosa y la carita de la barra se
  aparta;
- esconderlo en una página lo esconde en la otra, y «Mi cuenta» lo trae;
- con movimiento reducido, quieto.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import motor_de_la_bandeja  # noqa: F401 — la fixture
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
GLOSIN = (RAIZ / "static" / "glosin.js").read_text(encoding="utf-8")
V2_HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


# ── Por el texto ────────────────────────────────────────────────────────────


def test_las_dos_paginas_lo_cargan():
    """La nueva, antes de v2-base.js (que lo monta), y la de siempre."""
    assert V2_HTML.index('<script src="/static/glosin.js"></script>') < V2_HTML.index(
        '<script src="/static/v2/v2-base.js"></script>'
    )
    assert '<span class="v2-glosin" id="v2-glosin"></span>' in V2_HTML
    assert '<script src="/static/glosin.js"></script>' in CLASICA


def test_los_colores_son_los_de_dan_azul_noche():
    """PN-88 (28-11-2026). Yesid, con el boceto: «Seguimos con dan noche azul hojos
    ámbar». Hasta ese día eran el verde y el azul del logo de SINAC (PN-68): casco
    blanco, visor negro, el azul noche en el cuerpo, y los ojos y la boca en ámbar."""
    for color in ("#24497f", "#0c1d3a", "#0b0f17", "#ffffff"):
        assert color in GLOSIN, color
    assert "--gl-ojo:#ffc46b" in GLOSIN, "los ojos ámbar"
    assert "'.gl .gl-luz{fill:var(--gl-ojo)}'" in GLOSIN
    assert "'.gl .gl-trazo{stroke:var(--gl-ojo);" in GLOSIN
    # El verde de antes ya no está.
    for viejo in ("#34d399", "#4ade80", "#10b981"):
        assert viejo not in GLOSIN.split("var CSS =")[0], viejo


def test_se_queda_quieto_con_movimiento_reducido_y_no_se_imprime():
    i = GLOSIN.index("@media (prefers-reduced-motion:no-preference){")
    j = GLOSIN.index("@media (prefers-reduced-motion:reduce)")
    # Todas las animaciones van dentro del bloque de «sin preferencia».
    assert "animation:" not in GLOSIN[:i] and "animation:" not in GLOSIN[j:].split("@keyframes")[0]
    assert "@media print{.gl{display:none!important}}" in GLOSIN


def test_esconderlo_se_guarda_y_llega_a_la_otra_pagina():
    assert "var CLAVE = 'hus_glosin_escondido';" in GLOSIN
    assert "window.addEventListener('storage'" in GLOSIN


def test_la_pagina_nueva_lo_monta_en_la_barra_y_lo_aparta_en_analizar():
    assert (
        "Glosin.montar(document.getElementById('v2-glosin'), {\n        modo: 'barra'," in V2_BASE
    )
    assert "if (window.Glosin) Glosin.pausar(d.id === 'analizar');" in V2_BASE


def test_la_pagina_de_siempre_lo_sienta_sobre_la_caja_de_la_glosa():
    assert "var cajaGlosa = document.getElementById('pa-caja');" in CLASICA
    assert "modo: 'caja'," in CLASICA


@pytest.mark.parametrize(
    "donde, que",
    [
        ("function glosinPiensa(si){", "if(si) Glosin.estado('pensando');"),
        ("_paLastDictamenSeen = true;", "Glosin.estado('saluda', '¡Listo! Ya está el escrito."),
        ("function mostrarErrorAnalisis(titulo, motivo, otroValor){", "Glosin.estado('preocupada'"),
    ],
)
def test_analizar_le_cuenta_lo_que_pasa(donde, que):
    i = CLASICA.index(donde)
    assert que in CLASICA[i : i + 400], que


@pytest.mark.parametrize(
    "espera",
    [
        "function iniciarNarracion(traceId){",
        "function _esperaEnResultado(titulo){",
        "async function paPreguntarALosSoportes(){",
    ],
)
def test_piensa_en_cada_espera_del_motor(espera):
    """23-11-2026. Yesid: «esta analizando la glosa pero no sale DAN pensando ni
    nada». Pensaba con el clic en la flecha, y el análisis también arranca desde
    la guía, con Ctrl+Enter o con «Analizar todos». Ahora piensa en la espera
    misma (analizar, regenerar, preguntarle a los soportes) y deja de pensar al
    cerrarla."""
    i = CLASICA.index(espera)
    cuerpo = CLASICA[i : CLASICA.index("\n}\n", i)]
    assert "glosinPiensa(true);" in cuerpo and "glosinPiensa(false);" in cuerpo


def test_ya_no_piensa_por_el_clic_de_la_flecha():
    """El único que lo pone a pensar es `glosinPiensa`."""
    assert CLASICA.count("Glosin.estado('pensando')") == 1
    assert "btn.disabled && window.Glosin" not in CLASICA


def test_dejar_de_pensar_no_pisa_lo_que_paso_despues():
    """Si ya dijo que el escrito está listo o que algo falló, no vuelve al reposo."""
    assert "if (caja && estadoActual === 'pensando') ponerEstado('reposo');" in GLOSIN


def test_celebra_lo_radicado_en_la_bandeja():
    i = BANDEJA.index("V2.aviso('Radicación registrada: N° ' + numero + '.', 'ok');")
    assert "Glosin.celebrar('¡Quedó radicada! Una menos.')" in BANDEJA[i : i + 200]


def test_mi_cuenta_tiene_su_casilla():
    assert 'id="toggle-glosin" onchange="toggleGlosin(this.checked)"' in CLASICA
    assert "function toggleGlosin(activado){" in CLASICA
    assert "pintarToggleGlosin();" in CLASICA


def test_se_llama_dany_en_todo_lo_que_se_ve():
    """PN-97. Yesid, 02-12-2026: «el robot se llame D.A.N.Y» (antes, PN-72: «quiero
    que glosin se llame DAN»). Cambia lo mismo que con DAN. El código sigue diciendo
    Glosin, y la preferencia «hus_glosin_escondido» no cambia: quien ya lo escondió
    no lo ve volver."""
    en_glosin = (
        "Esconder a {}",
        "Soy {}.",
        'aria-label="{}, el robotcito del motor: tóquelo para ver lo de hoy"',
        'title="{}"',
        "«Mi cuenta» → «{}, el robotcito»",
        "window.toast('{}', texto, 'info')",
    )
    en_clasica = (
        "<span>🤖 {}, el robotcito</span>",
        "toast('{} volvió', ",
        "toast('{} se fue a descansar', ",
        "toast('{}', texto, 'info');",
    )
    for codigo, textos in ((GLOSIN, en_glosin), (CLASICA, en_clasica)):
        for texto in textos:
            assert texto.format("D.A.N.Y") in codigo, texto
            # El nombre de antes no queda en nada de lo que se ve.
            assert texto.format("DAN") not in codigo, texto
    assert "'hus_glosin_escondido'" in GLOSIN


@pytest.mark.parametrize("archivo", ["glosin.js", "index.html", "v2.html", "v2/v2-base.js"])
def test_ningun_texto_que_se_ve_dice_glosin(archivo):
    """Lo que dice «Glosín» solo queda en los comentarios del código. Sin mirar
    las mayúsculas: el 23-11 el globo todavía decía «GLOSÍN» arriba."""
    codigo = (RAIZ / "static" / archivo).read_text(encoding="utf-8")
    for n, linea in enumerate(codigo.splitlines(), 1):
        if not re.search("glosín", linea, re.IGNORECASE):
            continue
        limpia = linea.strip()
        comentario = limpia.startswith(("//", "/*", "*", "<!--")) or not any(
            c in linea for c in "'\"<>"
        )
        assert comentario, f"{archivo}:{n}: {limpia}"


def test_mide_el_sitio_para_no_quedar_cortado():
    """«no sale glosin cuando estan leyendo una glosa»: encima si cabe; si no,
    al lado; si tampoco, la caja baja lo justo. Se vuelve a medir cuando cambia
    el tamaño (se abre o se cierra una glosa)."""
    i = GLOSIN.index("  function acomodar() {")
    f = GLOSIN[i : GLOSIN.index("\n  }\n", i)]
    assert "if (arriba >= ALTO)" in f and "else if (izquierda >= ANCHO)" in f
    assert "margen = Math.ceil(ALTO - arriba);" in f
    assert "- margenPuesto;" in f  # sin contar su propio margen: no se mece
    assert "new ResizeObserver(" in GLOSIN
    # Al lado, a la izquierda: 92 px con los 80 del plano (02-12-2026: sale de --gl-lado,
    # que el muñeco 3D de Navidad sube).
    assert "'.gl-caja.gl-al-lado{left:calc(-12px - var(--gl-lado));top:-2px}'" in GLOSIN
    assert "'.gl-caja{--gl-lado:80px;" in GLOSIN


def test_no_llama_a_la_ia_ni_a_nada_de_afuera():
    """Lo de hoy sale del saludo que ya existe; ninguna otra ruta."""
    assert GLOSIN.count("fetch(") == 1 and "fetch('/vida/saludo'" in GLOSIN
    assert "http" not in GLOSIN.replace("https://", "").split("*/", 1)[1]


# El estado, la postura de los bracitos y la boca del boceto aprobado (PN-83).
POSTURAS = {
    "reposo": ["gl-pose-abajo", "gl-boca"],
    "saluda": ["gl-pose-saluda", "gl-boca-abierta"],
    "pensando": ["gl-pose-abajo", "gl-boca-o"],
    "celebra": ["gl-pose-arriba", "gl-boca-grande"],
    "preocupada": ["gl-pose-juntos", "gl-boca-ondita"],
    "duerme": ["gl-pose-abajo", "gl-boca-dormida"],
}


def test_en_la_barra_va_de_cuerpo_completo():
    """«claro que de cuerpo completo». La barra recortaba el dibujo a la cabeza
    (viewBox «6 -2 68 60»); ahora la caja y la barra usan el mismo."""
    assert "'6 -2 68 60'" not in GLOSIN
    assert "'<svg viewBox=\"' + VISTA + '\"" in GLOSIN
    assert "'.gl-barra .gl-boton svg{width:31px;height:40px}'" in GLOSIN


@pytest.mark.parametrize("estado", sorted(POSTURAS))
def test_cada_estado_tiene_su_postura_y_su_boca(estado):
    postura, boca = POSTURAS[estado]
    assert f'class="{postura}"' in GLOSIN or f"brazos('{postura}'" in GLOSIN, postura
    assert f'class="{boca}"' in GLOSIN, boca
    if estado != "reposo":
        assert f".gl-{estado} .{boca}" in GLOSIN, boca
        if postura != "gl-pose-abajo":
            assert f".gl-{estado} .{postura}" in GLOSIN, postura


# ── En el navegador, contra el motor de verdad ──────────────────────────────


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
const limpio = (t) => String(t || '').replace(/\s+/g, ' ').trim();

async function entrar(nav, ancho) {
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: ancho || 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  await page.goto(BASE + '/');
  await page.evaluate(([t, nombre, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
    localStorage.removeItem('hus_glosin_escondido');
  }, [s.access_token, s.nombre, s.rol]);
  return page;
}
// La página de siempre, en su marco (la de «Analizar» y «Mi cuenta»).
async function marco(page, selector) {
  const limite = Date.now() + 60000;
  while (Date.now() < limite) {
    for (const f of page.frames()) {
      if ((f.url() || '').includes('clasica')) {
        try { if (await f.$(selector)) return f; } catch (e) {}
      }
    }
    await page.waitForTimeout(250);
  }
  throw new Error('no apareció ' + selector + ' en la página de siempre');
}
// Dónde quedó en «Analizar» y si se ve entero dentro de la pantalla, que
// recorta lo que se sale (#p-analizar).
const enLaCaja = (f) => f.evaluate(() => {
  const x = document.querySelector('#pa-caja #glosin');
  const m = document.getElementById('p-analizar');
  const r = x.getBoundingClientRect(), rm = m.getBoundingClientRect();
  return {
    donde: x.classList.contains('gl-al-lado') ? 'al lado' : 'encima',
    margen: document.getElementById('pa-caja').style.marginTop || '0',
    entero: r.top >= rm.top - 1 && r.left >= rm.left - 1 && r.bottom <= rm.bottom + 1 && r.right <= rm.right + 1,
  };
});
const enLaBarra = (page) => page.evaluate(() => {
  const g = document.querySelector('#v2-glosin #glosin');
  const globo = g && g.querySelector('.gl-globo');
  return g ? { esta: true, visible: !g.hidden && g.offsetParent !== null, estado: g.dataset.estado, globo_abierto: !!globo && !globo.hidden } : { esta: false };
});

let nav;
(async () => {
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const g = await entrar(nav);

  // 1. Encendido para todos: su carita en la barra de arriba.
  await g.goto(BASE + '/?festivo=navidad#/bandeja?pestana=abiertas');
  await g.waitForSelector('#v2-glosin #glosin .gl-boton', { timeout: 30000 });
  await g.waitForTimeout(800);
  salida.al_entrar = await enLaBarra(g);
  salida.nombre = await g.$eval('#v2-glosin .gl-boton', (x) => ({ aria: x.getAttribute('aria-label'), titulo: x.getAttribute('title') }));
  salida.gorro = await g.evaluate(() => getComputedStyle(document.querySelector('#v2-glosin .gl-gorro')).display);
  salida.colores = await g.evaluate(() => [...document.querySelectorAll('#v2-glosin svg [fill]')].map((x) => x.getAttribute('fill').toLowerCase()));
  salida.ojos = await g.evaluate(() => getComputedStyle(document.querySelector('#v2-glosin .gl-abiertos .gl-luz')).fill);
  // De cuerpo completo (26-11-2026): los pies y los ojos, dentro del dibujo.
  salida.cuerpo_completo = await g.evaluate(() => {
    const s = document.querySelector('#v2-glosin svg').getBoundingClientRect();
    const pies = document.querySelector('#v2-glosin .gl-pies').getBoundingClientRect();
    const ojos = document.querySelector('#v2-glosin .gl-ojos').getBoundingClientRect();
    return { pies: pies.bottom <= s.bottom + 1 && pies.top >= s.top - 1, ojos: ojos.top >= s.top - 1, alto: Math.round(s.height) };
  });

  // 2. Tocarlo: le salen corazones y cuenta lo de hoy (de /vida/saludo).
  await g.click('#v2-glosin .gl-boton');
  await g.waitForSelector('#v2-glosin .gl-globo:not([hidden]) .gl-texto', { timeout: 15000 });
  salida.mimos = await g.$$eval('#v2-glosin .gl-mimo', (xs) => xs.length);
  salida.globo = limpio(await g.textContent('#v2-glosin .gl-globo'));
  salida.boton_ir = await g.$eval('#v2-glosin .gl-ir', (x) => ({ texto: x.textContent.trim(), ir: x.getAttribute('data-ir') }));
  await g.click('#v2-glosin [data-gl="otra"]');
  await g.waitForTimeout(400);
  salida.otra = limpio(await g.textContent('#v2-glosin .gl-texto'));
  salida.foco_en_otra = await g.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-gl'));
  await g.keyboard.press('Escape');
  await g.waitForTimeout(300);
  salida.escape = await enLaBarra(g);
  // El botón del globo lleva a donde dice.
  await g.click('#v2-glosin .gl-boton');
  await g.waitForSelector('#v2-glosin .gl-globo:not([hidden]) .gl-ir', { timeout: 15000 });
  await g.click('#v2-glosin .gl-ir');
  await g.waitForTimeout(800);
  salida.ir_llevo_a = await g.evaluate(() => location.hash);

  // 3. Lo que le piden las pantallas: piensa y celebra.
  await g.evaluate(() => Glosin.estado('pensando'));
  salida.pensando = await enLaBarra(g);
  await g.evaluate(() => Glosin.celebrar('¡Quedó radicada! Una menos.'));
  await g.waitForTimeout(200);
  salida.celebra = await enLaBarra(g);
  salida.celebra.texto = limpio(await g.textContent('#v2-glosin .gl-texto'));
  // Cada estado, con su postura y su boca: lo que de verdad se ve.
  salida.posturas = {};
  for (const e of ['reposo', 'saluda', 'pensando', 'celebra', 'preocupada', 'duerme']) {
    await g.evaluate((x) => Glosin.estado(x), e);
    salida.posturas[e] = await g.evaluate(() => [...document.querySelectorAll('#v2-glosin [class^="gl-pose"], #v2-glosin [class^="gl-boca"]')]
      .filter((x) => getComputedStyle(x).display !== 'none').map((x) => x.getAttribute('class')));
  }

  // 4. En «Analizar»: la carita de la barra se aparta y Glosín se sienta sobre la caja.
  await g.goto(BASE + '/?festivo=navidad#/analizar');
  let analizar = await marco(g, '#pa-caja #glosin .gl-boton');
  await g.waitForTimeout(1200);
  salida.analizar = {
    barra: await enLaBarra(g),
    caja: await analizar.evaluate(() => { const x = document.querySelector('#pa-caja #glosin'); return { visible: !x.hidden && x.offsetParent !== null, modo: x.classList.contains('gl-caja') }; }),
  };
  salida.analizar.medida = await enLaCaja(analizar);
  // 4b. Con una glosa abierta el saludo de arriba se esconde y la caja queda
  // pegada al borde: antes solo se le veían los pies (captura de Yesid del
  // 20-11, glosas #5834 y #4675). Ahora se sienta al lado, entero.
  await g.goto(BASE + '/?festivo=navidad&p=abierta#/analizar?responder=40');
  const abierta = await marco(g, '#pa-caja #glosin .gl-boton');
  await g.waitForTimeout(2500);
  salida.glosa_abierta = await enLaCaja(abierta);
  // Y en una pantalla angosta, donde al lado no cabe: la caja baja lo justo.
  const angosta = await entrar(nav, 1100);
  await angosta.goto(BASE + '/?festivo=navidad&p=angosta#/analizar?responder=41');
  const abiertaAngosta = await marco(angosta, '#pa-caja #glosin .gl-boton');
  await angosta.waitForTimeout(2500);
  salida.glosa_abierta_angosta = await enLaCaja(abiertaAngosta);
  await angosta.context().close();
  // 4d. Con el aviso «Borrador no enviado» encima de la caja (captura de Yesid del
  // 02-12-2026, 3:21 p. m.): D.A.N.Y le tapaba la letra. Ahora se sienta al lado, y
  // vuelve encima cuando el aviso se va («Descartar»).
  await g.evaluate(() => localStorage.setItem('hus_draft_glosa_nueva',
    JSON.stringify({ 'f-glosa': 'Glosa de prueba para el aviso del borrador', _ts: Date.now() - 120000 })));
  await g.goto(BASE + '/?festivo=navidad&p=borrador#/analizar');
  const borrador = await marco(g, '#pa-caja #glosin .gl-boton');
  await borrador.waitForSelector('#draft-restore-banner', { timeout: 15000 });
  await g.waitForTimeout(800);
  salida.borrador = {
    con_aviso: await enLaCaja(borrador),
    tapa: await borrador.evaluate(() => {
      const d = document.querySelector('#pa-caja #glosin .gl-boton').getBoundingClientRect();
      const a = document.getElementById('draft-restore-banner').getBoundingClientRect();
      const w = Math.min(d.right, a.right) - Math.max(d.left, a.left), h = Math.min(d.bottom, a.bottom) - Math.max(d.top, a.top);
      return w > 0 && h > 0 ? Math.round(w * h) : 0;
    }),
  };
  await borrador.click('#draft-restore-banner .btn-ghost');
  await g.waitForTimeout(800);
  salida.borrador.sin_aviso = await enLaCaja(borrador);
  await g.evaluate(() => localStorage.removeItem('hus_draft_glosa_nueva'));
  await g.goto(BASE + '/?festivo=navidad&p=otra#/analizar');
  // La página de siempre se volvió a cargar: su marco es otro.
  analizar = await marco(g, '#pa-caja #glosin .gl-boton');
  await g.waitForTimeout(800);
  // 4c. Piensa mientras se analiza, aunque no se haya tocado la flecha: el
  // análisis también arranca desde la guía, con Ctrl+Enter o con «Analizar
  // todos» (Yesid, 23-11-2026). El motor se demora 2,5 s y contesta un error.
  await g.route('**/analizar/async', async (route) => {
    await new Promise((r) => setTimeout(r, 2500));
    await route.fulfill({ status: 422, contentType: 'application/json', body: JSON.stringify({ detail: 'Prueba: el motor no pudo analizar.' }) });
  });
  const estadoDeDan = () => analizar.evaluate(() => document.querySelector('#pa-caja #glosin').dataset.estado);
  salida.analiza = { antes: await estadoDeDan() };
  await analizar.evaluate(() => {
    const sel = document.getElementById('eps-sel');
    if (![...sel.options].some((o) => o.value === 'COOSALUD')) sel.add(new Option('COOSALUD', 'COOSALUD'));
    sel.value = 'COOSALUD';
    document.getElementById('f-glosa').value = 'Glosa por tarifa: el valor cobrado no corresponde al contrato pactado.';
    window.analizar();
  });
  salida.analiza.pensando = await analizar
    .waitForFunction(() => document.querySelector('#pa-caja #glosin').dataset.estado === 'pensando', null, { timeout: 5000 })
    .then(() => true, () => false);
  salida.analiza.con_la_espera = await analizar.evaluate(() => !!document.querySelector('#result-area .res-espera'));
  await analizar
    .waitForFunction(() => document.querySelector('#pa-caja #glosin').dataset.estado !== 'pensando', null, { timeout: 20000 })
    .catch(() => {});
  salida.analiza.despues = await estadoDeDan();
  salida.analiza.globo = limpio(await analizar.textContent('#pa-caja .gl-globo'));
  await g.unroute('**/analizar/async');
  // Una página nueva para lo que sigue: el globo del error queda abierto.
  await g.goto(BASE + '/?festivo=navidad&p=otra2#/analizar');
  analizar = await marco(g, '#pa-caja #glosin .gl-boton');
  await g.waitForTimeout(800);
  // 5. Esconderlo desde la caja lo esconde en las dos páginas.
  await analizar.click('#pa-caja .gl-boton');
  await analizar.waitForSelector('#pa-caja .gl-globo:not([hidden]) [data-gl="esconder"]', { timeout: 15000 });
  await analizar.click('#pa-caja [data-gl="esconder"]');
  await g.waitForTimeout(600);
  salida.escondido = {
    caja: await analizar.evaluate(() => document.querySelector('#pa-caja #glosin').hidden),
    guardado: await g.evaluate(() => localStorage.getItem('hus_glosin_escondido')),
  };
  await g.goto(BASE + '/?festivo=navidad#/bandeja?pestana=abiertas');
  await g.waitForSelector('#v2-glosin #glosin', { state: 'attached', timeout: 30000 });
  await g.waitForTimeout(600);
  salida.escondido.barra_al_volver = await enLaBarra(g);

  // 6. «Mi cuenta» lo trae de vuelta.
  await g.goto(BASE + '/?festivo=navidad#/mi-cuenta');
  const cuenta = await marco(g, '#toggle-glosin');
  await g.waitForTimeout(1500);
  salida.mi_cuenta_antes = await cuenta.evaluate(() => document.getElementById('toggle-glosin').checked);
  await cuenta.click('#toggle-glosin');
  await g.waitForTimeout(800);
  salida.mi_cuenta_despues = {
    guardado: await g.evaluate(() => localStorage.getItem('hus_glosin_escondido')),
    barra: await enLaBarra(g),
  };

  // 7. Con movimiento reducido se queda quieto.
  const ctx2 = await nav.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const q = await ctx2.newPage();
  await q.goto(BASE + '/');
  await q.evaluate((t) => { localStorage.setItem('hus_token', t); localStorage.setItem('hus_rol', 'AUDITOR'); localStorage.setItem('hus_user', 'GESTOR DE PRUEBA'); localStorage.setItem('hus_onboarding_visto', '1'); }, await g.evaluate(() => localStorage.getItem('hus_token')));
  await q.goto(BASE + '/?festivo=off#/bandeja?pestana=abiertas');
  await q.waitForSelector('#v2-glosin #glosin .gl-boton', { timeout: 30000 });
  salida.quieto = await q.evaluate(() => ({
    todo: getComputedStyle(document.querySelector('#v2-glosin .gl-todo')).animationName,
    ojos: getComputedStyle(document.querySelector('#v2-glosin .gl-ojos')).animationName,
  }));
  salida.sin_navidad_gorro = await q.evaluate(() => getComputedStyle(document.querySelector('#v2-glosin .gl-gorro')).display);

  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify(Object.assign(salida, { fallo: String((e && e.stack) || e) }))); })
  .finally(() => { if (nav) return nav.close().catch(() => {}); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_de_la_bandeja):  # noqa: F811
    datos = _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "glosin.js")
    assert not datos.get("fallo"), datos.get("fallo")
    return datos


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_sale_encendido_para_todos_y_con_gorro_en_navidad(salida):
    assert salida["al_entrar"]["visible"] is True
    assert salida["al_entrar"]["estado"] == "saluda"
    assert salida["gorro"] == "inline"
    assert salida["sin_navidad_gorro"] == "none"


def test_usa_los_colores_de_dan_azul_noche(salida):
    """PN-88: el azul noche, el casco blanco, el visor negro y los ojos ámbar."""
    colores = set(salida["colores"])
    assert {"url(#gl-azul)", "url(#gl-casco)", "url(#gl-visor)", "#5b82bd"} <= colores
    assert not {"#34d399", "#10b981", "#4ade80"} & colores, "el verde de antes"
    assert salida["ojos"] == "rgb(255, 196, 107)", "los ojos ámbar (#ffc46b)"


def test_en_la_barra_se_ve_de_cuerpo_completo(salida):
    """«claro que de cuerpo completo» (26-11-2026): antes los pies quedaban por
    fuera del recorte de la barra."""
    assert salida["cuerpo_completo"] == {"pies": True, "ojos": True, "alto": 40}


def test_cada_estado_se_ve_con_su_postura_y_su_boca(salida):
    assert salida["posturas"] == POSTURAS


def test_su_nombre_es_dany_tambien_en_el_navegador(salida):
    assert salida["nombre"] == {
        "aria": "D.A.N.Y, el robotcito del motor: tóquelo para ver lo de hoy",
        "titulo": "D.A.N.Y",
    }


def test_tocarlo_da_corazones_y_lo_de_hoy(salida):
    assert salida["mimos"] == 4
    # El globo empieza con su nombre (el 23-11 todavía decía «GLOSÍN»).
    assert salida["globo"].startswith("D.A.N.Y¡") and "glosín" not in salida["globo"].lower()
    assert "Esconder a D.A.N.Y" in salida["globo"]
    # El saludo depende de la hora de Bogotá (`copy_calido.saludo_por_hora`):
    # «¡Buenos días», «¡Buenas tardes», «¡Buenas noches» o, de 0 a 5 de la
    # mañana, «¡Trabajando temprano» (23-11: antes solo aceptaba «¡Buenas» y en la
    # mañana fallaba; 09-12: sin la madrugada, la batería salía ROJA de 0 a 5).
    assert re.search(r"¡(Buen(os días|as tardes|as noches)|Trabajando temprano), ", salida["globo"])
    assert "Tiene 70 vencidas" in salida["globo"]
    assert salida["boton_ir"] == {"texto": "Ver las vencidas", "ir": "#/bandeja?pestana=vencidas"}
    assert salida["otra"].startswith("Un truquito: en la Bandeja, la tecla J")
    assert salida["foco_en_otra"] == "otra"


def test_piensa_mientras_se_analiza_aunque_no_toquen_la_flecha(salida):
    """23-11-2026. Yesid: «esta analizando la glosa pero no sale DAN pensando ni
    nada». El análisis arrancó sin el clic en la flecha, como desde la guía."""
    a = salida["analiza"]
    assert a["antes"] != "pensando"
    assert a["pensando"] is True and a["con_la_espera"] is True
    # Al terminar con un error, se preocupa y dice qué pasó: no se queda pensando.
    assert a["despues"] == "preocupada"
    assert a["globo"].startswith("D.A.N.YUy, no se pudo analizar")


def test_escape_cierra_el_globo(salida):
    assert salida["escape"]["globo_abierto"] is False


def test_el_boton_del_globo_lleva_a_la_bandeja(salida):
    assert salida["ir_llevo_a"].startswith("#/bandeja?pestana=")


def test_piensa_y_celebra_cuando_se_lo_piden(salida):
    assert salida["pensando"]["estado"] == "pensando"
    assert salida["celebra"]["estado"] == "celebra"
    assert salida["celebra"]["texto"] == "¡Quedó radicada! Una menos."


def test_en_analizar_se_sienta_sobre_la_caja(salida):
    assert salida["analizar"]["barra"]["visible"] is False
    assert salida["analizar"]["caja"] == {"visible": True, "modo": True}


def test_sin_glosa_abierta_se_sienta_encima_y_entero(salida):
    assert salida["analizar"]["medida"] == {"donde": "encima", "margen": "0", "entero": True}


def test_con_una_glosa_abierta_se_sienta_al_lado_y_entero(salida):
    """Yesid, 20-11-2026, con capturas del PC: «no sale glosin cuando estan
    leyendo una glosa». Solo se le veían los pies."""
    assert salida["glosa_abierta"] == {"donde": "al lado", "margen": "0", "entero": True}


def test_no_tapa_el_aviso_del_borrador(salida):
    """Captura de Yesid del 02-12-2026 (3:21 p. m.): D.A.N.Y le tapaba la letra al aviso
    «Borrador no enviado». Ahora se sienta al lado y vuelve encima cuando el aviso se va."""
    b = salida["borrador"]
    assert b["tapa"] == 0, b
    assert b["con_aviso"] == {"donde": "al lado", "margen": "0", "entero": True}, b
    assert b["sin_aviso"]["donde"] == "encima" and b["sin_aviso"]["entero"], b


def test_en_pantalla_angosta_la_caja_baja_y_queda_entero(salida):
    s = salida["glosa_abierta_angosta"]
    assert s["donde"] == "encima" and s["margen"] != "0" and s["entero"] is True


def test_esconderlo_lo_esconde_en_las_dos_paginas(salida):
    e = salida["escondido"]
    assert e["caja"] is True and e["guardado"] == "1"
    assert e["barra_al_volver"]["visible"] is False


def test_mi_cuenta_lo_trae_de_vuelta(salida):
    assert salida["mi_cuenta_antes"] is False
    assert salida["mi_cuenta_despues"]["guardado"] is None
    assert salida["mi_cuenta_despues"]["barra"]["visible"] is True


def test_con_movimiento_reducido_se_queda_quieto(salida):
    assert salida["quieto"] == {"todo": "none", "ojos": "none"}
