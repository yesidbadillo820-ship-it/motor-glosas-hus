"""La página se recarga sola al llegar una versión nueva del motor (MP-14, 28-10-2026).

Yesid, el 28-10-2026: «como hacemos para que en todos los pc donde esten
trabajando se les reinicie a la fuerza la pagina para que puedan ver las
actualizaciones?». Está en docs/DECISIONES_DEL_AUDITOR.md, MP-14.

Lo que había:
- el motor avisaba «Nueva versión disponible» con «Después» y «↻ Recargar»; la
  gente le daba «Después» y seguía con la versión vieja;
- la Pre-auditoría y las demás páginas ni avisaban;
- y aun al recargar salían estilos viejos: el service worker daba el CSS y el
  JavaScript «del caché primero». Ese día la Pre-auditoría le salió con la
  cabecera azul después de fusionar el tema de Halloween.

Ahora todas las páginas cargan static/version-nueva.js (una sola lógica), que
recarga sola cuando no hay nada a medias, espera cuando hay un análisis
corriendo o texto sin enviar, guarda y devuelve la glosa pegada, y no recarga
en bucle. Y el service worker da el CSS y el JavaScript de /static/ red-primero.

Tres partes:
1. La lógica, corrida de verdad en node con una página y un motor de mentiras
   (la versión la decide la prueba).
2. El service worker real, en node: qué sale de la red y qué del caché.
3. El motor de prueba de verdad en Chromium: se le cambia la versión que
   contesta /sistema/version y se mira que la página se recargue sola y que el
   texto de la caja vuelva.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
JS = STATIC / "version-nueva.js"
SW = STATIC / "sw.js"
INDEX = STATIC / "index.html"
NAVEGADOR = Path(__file__).resolve().parent / "navegador"


def _leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8", errors="ignore")


# ─── 0. Una sola lógica, cargada por todas las páginas ─────────────────────


def _paginas() -> list[Path]:
    return sorted(STATIC.glob("*.html"))


@pytest.mark.parametrize("pagina", _paginas(), ids=lambda p: p.name)
def test_todas_las_paginas_cargan_el_archivo_compartido(pagina):
    texto = _leer(pagina)
    assert '<script src="/static/version-nueva.js"></script>' in texto, pagina.name
    cabeza = texto[: texto.index("</head>")]
    # En la cabeza y sin «defer»: cuenta lo que se le manda al motor desde el
    # principio.
    assert '<script src="/static/version-nueva.js"></script>' in cabeza, pagina.name


def test_nadie_mas_pregunta_la_version():
    """El aviso viejo del motor se fue: la única que pregunta es la compartida."""
    for ruta in sorted(STATIC.glob("*.html")) + sorted(STATIC.glob("*.js")):
        if ruta == JS:
            continue
        assert "/sistema/version" not in _leer(ruta), f"{ruta.name} tiene su propia copia"
    viejo = _leer(INDEX)
    for resto in ("_chequearVersionDeploy", "_mostrarBannerNuevoDeploy", "banner-deploy"):
        assert resto not in viejo, resto
    assert _leer(JS).count("'/sistema/version'") == 1


def test_el_motor_le_dice_que_esperar():
    texto = _leer(INDEX)
    i = texto.index("// ─── VERSIÓN NUEVA: LA PÁGINA SE RECARGA SOLA")
    bloque = texto[i : texto.index("})();", i)]
    for pedazo in (
        "SDS_VERSION.corriendo(",
        "window._lote && window._lote.activo",
        "PA_CONSULTA.enCurso",
        "flecha.disabled",
        "POR_DETRAS_OCUPADO",
        "SDS_VERSION.aMedias(",
        "lastResult",
        "SDS_VERSION.conservar(['f-glosa'], 'la caja de la glosa')",
    ):
        assert pedazo in bloque, pedazo
    # El servidor sabe si hay alguien trabajando, pero no qué tiene a medias
    # esta pestaña: la decisión es de la página.
    assert "/sistema/ocupacion" not in bloque


def test_la_preauditoria_espera_la_ventana_abierta():
    texto = _leer(STATIC / "preauditoria.html")
    assert "SDS_VERSION.aMedias(" in texto
    assert ".modal-fondo.on" in texto


# ─── 1. La lógica, en node ─────────────────────────────────────────────────

_ARNES = r"""
const salida = {};
const eventos = [];
const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));

// ── Una página de mentiras, con lo justo que usa el archivo ──
const oyentesDoc = {};
const oyentesWin = {};
class Nodo {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase(); this.nodeType = 1; this.hijos = [];
    this.attrs = {}; this.style = {}; this.oyentes = {}; this.parentNode = null;
    this.value = ''; this.type = ''; this.textContent = ''; this.className = '';
    this.id = ''; this.disabled = false; this.files = null;
  }
  appendChild(h) { h.parentNode = this; this.hijos.push(h); return h; }
  removeChild(h) { this.hijos = this.hijos.filter((x) => x !== h); h.parentNode = null; return h; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, fn) { (this.oyentes[t] = this.oyentes[t] || []).push(fn); }
  removeEventListener(t, fn) { this.oyentes[t] = (this.oyentes[t] || []).filter((f) => f !== fn); }
  dispatchEvent(ev) {
    const e = { type: ev.type, bubbles: ev.bubbles, target: this, isTrusted: false };
    (this.oyentes[e.type] || []).forEach((f) => f(e));
    if (e.bubbles) (oyentesDoc[e.type] || []).forEach((f) => f(e));
    return true;
  }
  closest(sel) {
    if (sel !== '[data-version-ignora]') return null;
    for (let n = this; n; n = n.parentNode) if (n.attrs && n.attrs['data-version-ignora']) return n;
    return null;
  }
  get isConnected() { for (let n = this; n; n = n.parentNode) if (n === raiz) return true; return false; }
  click() { (this.oyentes.click || []).forEach((f) => f({ type: 'click', target: this, isTrusted: true })); }
}
function texto(n) { return [n.textContent || ''].concat(n.hijos.map(texto)).join(' ').replace(/\s+/g, ' ').trim(); }
function buscar(n, id) { if (n.id === id) return n; for (const h of n.hijos) { const r = buscar(h, id); if (r) return r; } return null; }
const raiz = new Nodo('html');
const cabeza = raiz.appendChild(new Nodo('head'));
const cuerpo = raiz.appendChild(new Nodo('body'));
global.window = global;
global.document = {
  readyState: 'complete', visibilityState: 'visible', head: cabeza, body: cuerpo, documentElement: raiz,
  createElement: (t) => new Nodo(t),
  getElementById: (id) => buscar(raiz, id),
  addEventListener: (t, fn) => { (oyentesDoc[t] = oyentesDoc[t] || []).push(fn); },
};
window.addEventListener = (t, fn) => { (oyentesWin[t] = oyentesWin[t] || []).push(fn); };
const guardado = {};
global.sessionStorage = {
  getItem: (k) => (k in guardado ? guardado[k] : null),
  setItem: (k, v) => { guardado[k] = String(v); },
  removeItem: (k) => { delete guardado[k]; },
};
let recargas = 0;
global.location = { pathname: '/', reload: () => { recargas++; eventos.push('recarga'); salida.al_recargar = texto(cuerpo); } };
Object.defineProperty(global, 'navigator', { configurable: true, writable: true, value: {
  serviceWorker: { getRegistration: async () => ({
    update: async () => { eventos.push('sw-update'); }, installing: null, waiting: null,
  }) },
} });
let preguntaron = 0;
global.confirm = () => true;

// ── El motor de mentiras: la versión la decide la prueba ──
const C1 = '1111111111111111111111111111111111111111';
const C2 = '2222222222222222222222222222222222222222';
const C3 = '3333333333333333333333333333333333333333';
let VERSION = { commit_full: C1, commit: '1111111', proceso_arrancado_en: '2026-10-28 08:00:00' };
function versionNueva(c, proceso) { VERSION = { commit_full: c, commit: c.slice(0, 7), proceso_arrancado_en: proceso }; }
const pendientes = [];
global.fetch = (url, op) => {
  if (String(url).indexOf('/sistema/version') >= 0) {
    preguntaron++;
    const v = VERSION;
    return Promise.resolve({ ok: true, json: async () => v });
  }
  // Lo demás queda «en vuelo» hasta que la prueba lo suelte.
  return new Promise((ok) => pendientes.push(() => ok({ ok: true, json: async () => ({}) })));
};
function soltar() { while (pendientes.length) pendientes.shift()(); }
class FalsoXHR {
  constructor() { this.oyentes = {}; }
  open() {}
  send() {}
  addEventListener(t, fn) { (this.oyentes[t] = this.oyentes[t] || []).push(fn); }
  removeEventListener(t, fn) { this.oyentes[t] = (this.oyentes[t] || []).filter((f) => f !== fn); }
  terminar() { (this.oyentes.loadend || []).slice().forEach((f) => f({})); }
}
global.XMLHttpRequest = FalsoXHR;

// ── Lo que hace la persona (eventos «de verdad») ──
function aDoc(tipo, objetivo, extra) {
  const e = Object.assign({ type: tipo, target: objetivo || cuerpo, isTrusted: true }, extra || {});
  (oyentesDoc[tipo] || []).forEach((f) => f(e));
}
function teclear(el, valor) { el.value = valor; aDoc('input', el); }
function clic(el) { aDoc('click', el || cuerpo); }
function tocar() { aDoc('pointerdown', cuerpo); }
function campo(id, tag, tipo) {
  const el = new Nodo(tag || 'textarea'); el.id = id; if (tipo) el.type = tipo; cuerpo.appendChild(el); return el;
}
function aviso() { const a = document.getElementById('sds-version-aviso'); return a ? texto(a) : null; }

window.SDS_VERSION_TIEMPOS = /*TIEMPOS*/;
/*PREVIO*/
/*CODIGO*/
(async () => {
  /*PASOS*/
  salida.recargas = recargas;
  salida.eventos = eventos;
  salida.guardado = guardado;
  console.log(JSON.stringify(salida));
  process.exit(0);
})().catch((e) => { console.error((e && e.stack) || e); process.exit(1); });
"""

# Tiempos cortos para que cada caso corra en menos de un segundo.
_TIEMPOS = {
    "cada": 100000,
    "confirmar": 15,
    "tic": 10,
    "pausa": 60,
    "aviso": 30,
    "inactivo": 100000,
    "getLargo": 40,
    "envioTrasAccion": 150,
    "foco": 0,
    "esperaSW": 100,
}


def _correr(pasos: str, previo: str = "", **tiempos: int) -> dict:
    """Corre static/version-nueva.js de verdad en node, con la página de mentiras."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _ARNES.replace("/*TIEMPOS*/", json.dumps({**_TIEMPOS, **tiempos}))
        .replace("/*PREVIO*/", previo)
        .replace("/*CODIGO*/", _leer(JS))
        .replace("/*PASOS*/", pasos)
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


# Llega la versión nueva: el motor se reinició con código nuevo.
_LLEGA_C2 = (
    "await espera(30); versionNueva(C2, '2026-10-28 09:00:00'); await SDS_VERSION.revisar();"
)


def test_sin_nada_a_medias_recarga_sola_con_un_aviso_corto():
    s = _correr(_LLEGA_C2 + "await espera(400);salida.base = SDS_VERSION.estado().base;")
    assert s["recargas"] == 1
    assert "El motor se actualizó: recargando…" in s["al_recargar"]
    # Primero se actualiza el service worker, después se recarga.
    assert s["eventos"] == ["sw-update", "recarga"]
    marca = json.loads(s["guardado"]["sds_version_recargo"])
    assert marca["de"].startswith("1111") and marca["a"].startswith("2222")


def test_una_sola_lectura_no_basta():
    """La versión nueva se vuelve a preguntar antes de creerla."""
    s = _correr(
        _LLEGA_C2 + "await espera(150); salida.nueva = SDS_VERSION.estado().nueva;",
        confirmar=100000,
    )
    assert s["recargas"] == 0
    assert s["nueva"] is None


def test_con_un_analisis_corriendo_espera_y_recarga_al_terminar():
    s = _correr(
        "let analizando = true;"
        "SDS_VERSION.corriendo(() => (analizando ? 'el análisis de la glosa' : ''));"
        + _LLEGA_C2
        + "await espera(300); salida.antes = recargas; salida.aviso = aviso();"
        "analizando = false; await espera(300);"
    )
    assert s["antes"] == 0, "recargó con el análisis corriendo"
    assert "↻ El motor se actualizó" in s["aviso"]
    assert "La página se recargará sola apenas termine lo que está haciendo" in s["aviso"]
    assert "el análisis de la glosa" in s["aviso"]
    assert "Recargar ahora" in s["aviso"]
    assert "Después" not in s["aviso"]
    assert s["recargas"] == 1


def test_con_texto_sin_enviar_espera_y_recargar_ahora_guarda_la_glosa():
    glosa = "TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. VALOR OBJETADO: $ 85.000."
    s = _correr(
        "const caja = campo('f-glosa');"
        "SDS_VERSION.conservar(['f-glosa'], 'la caja de la glosa');"
        f"teclear(caja, {json.dumps(glosa)});" + _LLEGA_C2 + "await espera(300);"
        "salida.antes = recargas; salida.aviso = aviso();"
        "document.getElementById('sds-version-recargar').click();"
    )
    assert s["antes"] == 0, "recargó con una glosa pegada sin enviar"
    assert "texto escrito que todavía no se ha enviado" in s["aviso"]
    assert "Lo escrito en la caja de la glosa se conserva." in s["aviso"]
    assert s["recargas"] == 1, "«Recargar ahora» no recargó"
    campos = json.loads(s["guardado"]["sds_version_campos"])
    assert campos["ruta"] == "/"
    assert campos["campos"] == {"f-glosa": glosa}


def test_recargar_ahora_pregunta_si_hay_algo_corriendo():
    s = _correr(
        "SDS_VERSION.corriendo(() => '«Analizar todos» de la factura');"
        "let pregunta = ''; global.confirm = (t) => { pregunta = t; return false; };"
        + _LLEGA_C2
        + "await espera(200); document.getElementById('sds-version-recargar').click();"
        "await espera(50); salida.pregunta = pregunta;"
    )
    assert "«Analizar todos» de la factura" in s["pregunta"]
    assert "se corta" in s["pregunta"]
    assert s["recargas"] == 0, "dijo que no y recargó igual"


def test_si_nadie_toca_la_pantalla_recarga_aunque_haya_texto():
    s = _correr(
        "const caja = campo('f-glosa'); SDS_VERSION.conservar(['f-glosa']);"
        "teclear(caja, 'GLOSA QUE QUEDÓ ESCRITA');" + _LLEGA_C2 + "await espera(600);",
        inactivo=250,
    )
    assert s["recargas"] == 1
    assert json.loads(s["guardado"]["sds_version_campos"])["campos"] == {
        "f-glosa": "GLOSA QUE QUEDÓ ESCRITA"
    }


def test_lo_que_corre_no_se_corta_ni_por_inactividad():
    s = _correr(
        "SDS_VERSION.corriendo(() => 'un trabajo que el motor está haciendo por detrás');"
        + _LLEGA_C2
        + "await espera(600);",
        inactivo=100,
    )
    assert s["recargas"] == 0


def test_lo_enviado_ya_no_esta_a_medias():
    """Escribió, hizo clic y la página le mandó algo al motor: ya se envió."""
    s = _correr(
        "const caja = campo('f-glosa');"
        "teclear(caja, 'GLOSA ESCRITA'); await espera(5);"
        "salida.antes = SDS_VERSION.estado().decision.por;"
        "clic(); fetch('/analizar/async', { method: 'POST' }); soltar(); await espera(10);"
        "salida.despues = SDS_VERSION.estado().decision.por;" + _LLEGA_C2 + "await espera(400);"
    )
    assert "texto escrito que todavía no se ha enviado" in s["antes"]
    assert "texto escrito que todavía no se ha enviado" not in s["despues"]
    assert s["recargas"] == 1


def test_lo_que_la_pagina_manda_sola_no_cuenta_como_enviado():
    """Un clic en la caja y la vista previa que sale sola al escribir no son enviar."""
    s = _correr(
        "const caja = campo('f-glosa');"
        "clic(caja); await espera(5); teclear(caja, 'GLOSA A MEDIO ESCRIBIR');"
        "fetch('/glosas/preview', { method: 'POST' }); soltar(); await espera(10);"
        "salida.por = SDS_VERSION.estado().decision.por;"
    )
    assert "texto escrito que todavía no se ha enviado" in s["por"]


def test_la_busqueda_rapida_y_la_clave_no_cuentan():
    s = _correr(
        "const fondo = new Nodo('div'); fondo.setAttribute('data-version-ignora', '1'); cuerpo.appendChild(fondo);"
        "const paleta = new Nodo('input'); paleta.type = 'text'; fondo.appendChild(paleta);"
        "teclear(paleta, 'mis glosas');"
        "teclear(campo('clave', 'input', 'password'), 'secreta');"
        "teclear(campo('filtro', 'input', 'search'), 'HUS0001');"
        "salida.por = SDS_VERSION.estado().decision.por;"
    )
    assert not any("texto" in p for p in s["por"]), s["por"]


def test_una_consulta_o_una_subida_en_vuelo_detiene_la_recarga():
    s = _correr(
        "fetch('/glosas/12', { method: 'PUT' });" + _LLEGA_C2 + "await espera(200);"
        "salida.consulta = aviso(); salida.r1 = recargas; soltar(); await espera(250);"
        "salida.r2 = recargas;"
    )
    assert s["r1"] == 0
    assert "una respuesta del motor que no ha llegado" in s["consulta"]
    assert s["r2"] == 1

    s = _correr(
        "const x = new XMLHttpRequest(); x.open('POST', '/importar'); x.send(new FormData());"
        + _LLEGA_C2
        + "await espera(200); salida.subida = aviso(); salida.r1 = recargas;"
        "x.terminar(); await espera(250); salida.r2 = recargas;"
    )
    assert s["r1"] == 0
    assert "un archivo que se está subiendo" in s["subida"]
    assert s["r2"] == 1


def test_mientras_la_persona_usa_la_pantalla_espera_una_pausa():
    s = _correr(
        _LLEGA_C2 + "for (let i = 0; i < 12; i++) { tocar(); await espera(20); }"
        "salida.r1 = recargas; salida.aviso = aviso(); await espera(400);",
        pausa=120,
    )
    assert s["r1"] == 0
    assert "lo que está haciendo en la pantalla" in s["aviso"]
    assert s["recargas"] == 1


def test_codigo_nuevo_con_el_motor_viejo_todavia_no_recarga():
    """Entre el git reset y el reinicio, o si solo cambió la documentación."""
    s = _correr(
        "await espera(30); versionNueva(C2, '2026-10-28 08:00:00'); await SDS_VERSION.revisar();"
        "await espera(200); salida.r1 = recargas;"
        "versionNueva(C2, '2026-10-28 09:00:00'); await SDS_VERSION.revisar(); await espera(400);"
    )
    assert s["r1"] == 0
    assert s["recargas"] == 1


def test_dev_o_sin_version_no_es_una_version_nueva():
    s = _correr(
        "await espera(30); VERSION = { commit: 'dev', commit_full: 'dev' }; await SDS_VERSION.revisar();"
        "await espera(30); VERSION = {}; await SDS_VERSION.revisar(); await espera(200);"
    )
    assert s["recargas"] == 0


def test_no_recarga_en_bucle():
    """Ya recargó por C2 y el motor sigue diciendo C1: por C2 no vuelve a recargar."""
    marca = "guardado.sds_version_recargo = JSON.stringify({ de: C1, a: C2, t: Date.now() });"
    s = _correr(_LLEGA_C2 + "await espera(400); salida.nueva = SDS_VERSION.estado().nueva;", marca)
    assert s["recargas"] == 0
    assert s["nueva"]["sinReintento"] is True
    assert "sds_version_recargo" in s["guardado"]
    # Una versión distinta sí se recarga.
    s = _correr(
        "await espera(30); versionNueva(C3, '2026-10-28 10:00:00'); await SDS_VERSION.revisar();"
        "await espera(400);",
        marca,
    )
    assert s["recargas"] == 1


def test_despues_de_recargar_con_la_version_nueva_no_vuelve_a_recargar():
    marca = (
        "guardado.sds_version_recargo = JSON.stringify({ de: C1, a: C2, t: Date.now() });"
        "versionNueva(C2, '2026-10-28 09:00:00');"
    )
    s = _correr("await espera(300); salida.base = SDS_VERSION.estado().base;", marca)
    assert s["recargas"] == 0
    assert s["base"]["commit"] == "2" * 40
    assert "sds_version_recargo" not in s["guardado"], "la recarga sí tomó: la marca sobra"


def test_al_volver_restaura_el_texto_y_sigue_contando_como_sin_enviar():
    previo = (
        "const caja = campo('f-glosa'); let oyo = 0; caja.addEventListener('input', () => oyo++);"
        "guardado.sds_version_campos = JSON.stringify({ ruta: '/', t: Date.now(),"
        " campos: { 'f-glosa': 'GLOSA PEGADA ANTES DE RECARGAR', 'no-existe': 'x' } });"
    )
    s = _correr(
        "salida.valor = caja.value; salida.oyo = oyo; salida.por = SDS_VERSION.estado().decision.por;"
        "salida.toast = texto(cuerpo);",
        previo,
    )
    assert s["valor"] == "GLOSA PEGADA ANTES DE RECARGAR"
    assert s["oyo"] == 1, "la página no se enteró del texto (pastillas, entidad)"
    assert "texto escrito que todavía no se ha enviado" in s["por"]
    assert "Se recuperó lo que había escrito" in s["toast"]
    assert "sds_version_campos" not in s["guardado"], "se restauraría dos veces"


@pytest.mark.parametrize(
    "caso,previo",
    [
        (
            "otra página",
            "const caja = campo('f-glosa'); guardado.sds_version_campos = JSON.stringify({ ruta:"
            " '/preauditoria', t: Date.now(), campos: { 'f-glosa': 'DE OTRA PÁGINA' } });",
        ),
        (
            "muy viejo",
            "const caja = campo('f-glosa'); guardado.sds_version_campos = JSON.stringify({ ruta: '/',"
            " t: Date.now() - 3 * 3600 * 1000, campos: { 'f-glosa': 'DE HACE TRES HORAS' } });",
        ),
        (
            "la caja ya tiene algo",
            "const caja = campo('f-glosa'); caja.value = 'LO QUE YA ESTABA';"
            " guardado.sds_version_campos = JSON.stringify({ ruta: '/', t: Date.now(),"
            " campos: { 'f-glosa': 'NO DEBE PISAR' } });",
        ),
    ],
)
def test_no_restaura_lo_que_no_es_de_aqui(caso, previo):
    s = _correr("salida.valor = caja.value;", previo)
    assert s["valor"] in ("", "LO QUE YA ESTABA"), caso


def test_al_volver_a_la_pestana_pregunta_la_version():
    s = _correr(
        "await espera(20); const antes = preguntaron;"
        "(oyentesDoc.visibilitychange || []).forEach((f) => f({}));"
        "await espera(20); (oyentesWin.focus || []).forEach((f) => f({}));"
        "await espera(20); salida.mas = preguntaron - antes;",
    )
    assert s["mas"] == 2


def test_el_numero_de_la_version_solo_lo_ve_el_administrador():
    pasos = (
        "SDS_VERSION.corriendo(() => 'el análisis de la glosa');"
        + _LLEGA_C2
        + "await espera(200); salida.aviso = aviso();"
    )
    assert "2222222" not in _correr(pasos)["aviso"]
    assert "2222222" in _correr("window.USER_ROL = 'SUPER_ADMIN';" + pasos)["aviso"]


# ─── 2. El service worker real, en node ────────────────────────────────────

_ARNES_SW = r"""
const oyentes = {};
global.self = {
  addEventListener: (tipo, fn) => { oyentes[tipo] = fn; },
  location: { origin: 'http://motor' }, skipWaiting: () => {}, clients: { claim: () => {} }, registration: {},
};
const VIEJO = {};
const pedidos = [];
let hayRed = true;
function resp(cuerpo) { return { ok: true, status: 200, cuerpo, clone() { return resp(cuerpo); } }; }
global.caches = {
  open: async () => ({ match: async (r) => VIEJO[r.url], put: async (r, v) => { VIEJO[r.url] = v; }, addAll: async () => {} }),
  match: async (r) => VIEJO[r.url], keys: async () => [], delete: async () => true,
};
global.fetch = async (req, op) => {
  pedidos.push({ url: req.url, cache: (op && op.cache) || null });
  if (!hayRed) throw new TypeError('sin red');
  return resp('nueva');
};
global.Response = { error: () => ({ ok: false, cuerpo: 'error' }) };
/*SW*/
async function pedir(url) {
  let promesa = null;
  oyentes.fetch({
    request: { url, method: 'GET', mode: 'no-cors', headers: { get: () => '*/*' } },
    respondWith: (p) => { promesa = p; }, waitUntil: () => {},
  });
  if (!promesa) return 'red-sin-service-worker';
  const r = await promesa;
  await new Promise((ok) => setTimeout(ok, 5));
  return r ? r.cuerpo : 'nada';
}
(async () => {
  const salida = { cache: CACHE };
  for (const u of ['http://motor/static/sinac-ds.css', 'http://motor/static/version-nueva.js',
                   'http://motor/static/logo.png', 'http://motor/static/vendor/fuente.woff2']) VIEJO[u] = resp('vieja');
  salida.css = await pedir('http://motor/static/sinac-ds.css');
  salida.js = await pedir('http://motor/static/version-nueva.js');
  salida.png = await pedir('http://motor/static/logo.png');
  salida.fuente = await pedir('http://motor/static/vendor/fuente.woff2');
  salida.pedido_css = pedidos.find((p) => p.url.endsWith('.css'));
  salida.copia_css = VIEJO['http://motor/static/sinac-ds.css'].cuerpo;
  VIEJO['http://motor/static/sinac-ds.css'] = resp('vieja');
  hayRed = false;
  salida.css_sin_red = await pedir('http://motor/static/sinac-ds.css');
  salida.js_sin_red_ni_copia = await pedir('http://motor/static/nuevo.js');
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def sw():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = _ARNES_SW.replace("/*SW*/", _leer(SW))
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-1200:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_el_css_y_el_js_de_static_van_red_primero(sw):
    """La cabecera azul del 28-10: la primera recarga traía los estilos viejos."""
    assert sw["css"] == "nueva"
    assert sw["js"] == "nueva"
    # Le pregunta al motor aunque el navegador tenga su copia (304 si no cambió).
    assert sw["pedido_css"]["cache"] == "no-cache"
    # Y se guarda la copia nueva para cuando no haya red.
    assert sw["copia_css"] == "nueva"


def test_sin_red_sale_la_copia(sw):
    assert sw["css_sin_red"] == "vieja"
    assert sw["js_sin_red_ni_copia"] == "error"


def test_las_imagenes_y_las_letras_siguen_del_cache(sw):
    assert sw["png"] == "vieja"
    assert sw["fuente"] == "vieja"


def test_se_sube_la_version_del_cache(sw):
    """El nombre nuevo borra las copias viejas que el v13 seguía sirviendo."""
    numero = int(re.fullmatch(r"hus-glosas-v(\d+)", sw["cache"]).group(1))
    assert numero >= 14
    texto = _leer(SW)
    assert "LA CABECERA AZUL (28-10-2026, MP-14)" in texto


def test_la_pagina_actualiza_el_service_worker_antes_de_recargar():
    texto = _leer(JS)
    assert "reg.update()" in texto
    # El orden lo comprueba test_sin_nada_a_medias_recarga_sola_con_un_aviso_corto.


# ─── 3. El motor de prueba de verdad, en Chromium ──────────────────────────

_NAVEGADOR = r"""
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({ sin: 'playwright' })); process.exit(0); }
const BASE = process.argv[2];
const CLAVE = fs.readFileSync(process.argv[3], 'utf8').trim();
const FOTOS = process.argv[4] || '';
const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));
const GLOSA = 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA. VALOR OBJETADO: $ 85.000.';
const VERSIONES = {
  a: { commit_full: 'a'.repeat(40), commit: 'aaaaaaa', proceso_arrancado_en: '2026-10-28 08:00:00' },
  b: { commit_full: 'b'.repeat(40), commit: 'bbbbbbb', proceso_arrancado_en: '2026-10-28 09:00:00' },
  c: { commit_full: 'c'.repeat(40), commit: 'ccccccc', proceso_arrancado_en: '2026-10-28 10:00:00' },
  d: { commit_full: 'd'.repeat(40), commit: 'ddddddd', proceso_arrancado_en: '2026-10-28 11:00:00' },
};
let version = VERSIONES.a;
// La hoja de estilos lleva una marca que la prueba cambia: así se ve si la
// recarga trajo la hoja nueva o la copia vieja del caché (la cabecera azul).
let marca = 'uno';
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const salida = {};
  const contexto = await nav.newContext({ viewport: { width: 1366, height: 850 } });
  await contexto.route('**/fonts.googleapis.com/**', (r) => r.fulfill({ contentType: 'text/css', body: '' }));
  await contexto.route('**/fonts.gstatic.com/**', (r) => r.abort());
  await contexto.route('**/sistema/version', (r) => r.fulfill({ contentType: 'application/json', body: JSON.stringify(version) }));
  await contexto.route('**/static/sinac-ds.css', async (r) => {
    const resp = await r.fetch();
    const cuerpo = (await resp.text()) + '\n:root{--marca-de-la-prueba:"' + marca + '"}';
    return r.fulfill({ response: resp, body: cuerpo, headers: { ...resp.headers(), 'content-type': 'text/css', etag: '"' + marca + '"' } });
  });
  await contexto.addInitScript(() => {
    window.SDS_VERSION_TIEMPOS = { cada: 1000, confirmar: 300, tic: 250, pausa: 1500, aviso: 1500, foco: 0 };
    try { localStorage.setItem('_festivo_override', 'off'); } catch (e) {}
  });
  const page = await contexto.newPage();
  const errores = [];
  page.on('pageerror', (e) => errores.push(String(e && e.message || e)));
  let cargas = 0;
  page.on('load', () => { cargas++; });
  const base = () => page.evaluate(() => window.SDS_VERSION && SDS_VERSION.estado().base && SDS_VERSION.estado().base.commit).catch(() => null);
  const esperarBase = async (c) => { for (let i = 0; i < 80; i++) { if ((await base()) === c) return true; await espera(250); } return false; };

  await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#login-email', { timeout: 120000 });
  await page.fill('#login-email', 'gestor@prueba.local');
  await page.fill('#login-pass', CLAVE);
  await page.evaluate(() => doLogin());
  await page.waitForSelector('#app.show', { timeout: 120000 });
  salida.base_inicial = await esperarBase(VERSIONES.a.commit_full);
  salida.service_worker = await page.evaluate(async () => {
    try { const r = await navigator.serviceWorker.getRegistration(); return !!r; } catch (e) { return false; }
  });

  // 1. Con la glosa pegada y sin enviar: espera, con el aviso fijo.
  await page.fill('#f-glosa', GLOSA);
  await espera(2500);  // pasa la vista previa que sale sola al escribir
  const cargas1 = cargas;
  version = VERSIONES.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  await espera(3000);
  salida.espero_con_texto = cargas === cargas1;
  salida.aviso = await page.textContent('#sds-version-aviso');
  if (FOTOS) await page.screenshot({ path: FOTOS + '/aviso_fijo_con_glosa.png' });
  salida.aviso_caja = await page.evaluate(() => {
    const r = document.getElementById('sds-version-aviso').getBoundingClientRect();
    return { izq: r.left, der: r.right, ancho: innerWidth, alto: innerHeight, abajo: r.bottom };
  });

  // 2. «Recargar ahora»: recarga y la glosa vuelve a la caja.
  await Promise.all([page.waitForEvent('load', { timeout: 30000 }), page.click('#sds-version-recargar')]);
  salida.recuperado = await page.waitForSelector('#sds-version-recuperado', { timeout: 8000 })
    .then((el) => el.textContent()).catch(() => null);
  await page.waitForSelector('#app.show', { timeout: 120000 });
  salida.recargo_con_el_boton = cargas === cargas1 + 1;
  salida.base_despues = await esperarBase(VERSIONES.b.commit_full);
  salida.glosa_volvio = await page.inputValue('#f-glosa');
  if (FOTOS) await page.screenshot({ path: FOTOS + '/glosa_recuperada.png' });

  // 3. Sin bucle: la versión sigue siendo la misma y no vuelve a recargar.
  const cargas2 = cargas;
  await espera(4000);
  salida.sin_bucle = cargas === cargas2;

  // 4. La glosa recuperada sigue sin enviar: la versión siguiente también la espera.
  version = VERSIONES.c;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  await espera(2500);
  salida.espero_la_recuperada = cargas === cargas2;

  // 5. «Nueva glosa»: ya no hay nada a medias y recarga sola, con el aviso corto.
  const leerMarca = () => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--marca-de-la-prueba').trim()).catch(() => null);
  salida.marca_antes = await leerMarca();
  marca = 'dos';  // la versión nueva trae otra hoja de estilos
  const cargaSola = page.waitForEvent('load', { timeout: 30000 });
  await page.evaluate(() => nuevaGlosa());
  salida.aviso_corto = await page.waitForSelector('#sds-version-recargando', { timeout: 15000 })
    .then((el) => el.textContent()).catch(() => null);
  if (FOTOS) await page.screenshot({ path: FOTOS + '/recargando.png' }).catch(() => null);
  await cargaSola;
  await page.waitForSelector('#app.show', { timeout: 120000 });
  salida.recargo_sola = cargas === cargas2 + 1;
  salida.base_final = await esperarBase(VERSIONES.c.commit_full);
  salida.caja_vacia = (await page.inputValue('#f-glosa')) === '';
  salida.marca_despues = await leerMarca();

  // 6. La Pre-auditoría también se recarga sola.
  const pre = await contexto.newPage();
  let cargasPre = 0;
  pre.on('load', () => { cargasPre++; });
  await pre.goto(BASE + '/preauditoria', { waitUntil: 'domcontentloaded' });
  for (let i = 0; i < 80; i++) {
    const c = await pre.evaluate(() => window.SDS_VERSION && SDS_VERSION.estado().base && SDS_VERSION.estado().base.commit).catch(() => null);
    if (c === VERSIONES.c.commit_full) break;
    await espera(250);
  }
  const antesPre = cargasPre;
  version = VERSIONES.d;
  await pre.waitForEvent('load', { timeout: 30000 }).catch(() => null);
  salida.preauditoria_recargo = cargasPre === antesPre + 1;

  // 7. A 390 px el aviso cabe en la pantalla.
  const cel = await contexto.newPage();
  await cel.setViewportSize({ width: 390, height: 780 });
  await cel.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await cel.waitForSelector('#app.show', { timeout: 120000 });
  await cel.fill('#f-glosa', GLOSA);
  for (let i = 0; i < 80; i++) {
    const c = await cel.evaluate(() => window.SDS_VERSION && SDS_VERSION.estado().base && SDS_VERSION.estado().base.commit).catch(() => null);
    if (c === VERSIONES.d.commit_full) break;
    await espera(250);
  }
  version = VERSIONES.a;
  await cel.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  salida.celular = await cel.evaluate(() => {
    const r = document.getElementById('sds-version-aviso').getBoundingClientRect();
    return { izq: r.left, der: r.right, ancho: innerWidth, desborda: document.documentElement.scrollWidth > innerWidth };
  });
  if (FOTOS) await cel.screenshot({ path: FOTOS + '/aviso_celular.png' });

  salida.errores = errores;
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); });
"""


def _modulos_de_node() -> str | None:
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        return None
    try:
        raiz = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=60)
    except Exception:  # pragma: no cover
        return None
    carpeta = raiz.stdout.strip()
    return carpeta if carpeta and Path(carpeta, "playwright").is_dir() else None


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    carpeta = tmp_path_factory.mktemp("recarga_sola")
    puerto = _puerto_libre()
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    motor = subprocess.Popen(
        [sys.executable, str(NAVEGADOR / "motor_de_prueba.py"), str(carpeta), str(puerto)],
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{puerto}"
    try:
        limite = time.time() + 300
        while time.time() < limite:
            if motor.poll() is not None:
                pytest.fail("el motor de prueba se cerró al arrancar")
            try:
                urllib.request.urlopen(base + "/", timeout=5)
                if (carpeta / "clave.txt").exists():
                    break
            except Exception:
                time.sleep(1)
        else:
            pytest.fail("el motor de prueba no arrancó en 5 minutos")
        guion = carpeta / "recarga.js"
        guion.write_text(_NAVEGADOR, encoding="utf-8")
        fotos = os.environ.get("FOTOS_RECARGA", "")
        r = subprocess.run(
            ["node", str(guion), base, str(carpeta / "clave.txt"), fotos],
            # Sin esto, Playwright no ve lo que pide el service worker y la
            # marca de la hoja de estilos no se podría cambiar.
            env={
                **entorno,
                "NODE_PATH": modulos,
                "PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS": "1",
            },
            capture_output=True,
            text=True,
            timeout=600,
            encoding="utf-8",
        )
    finally:
        motor.terminate()
        try:
            motor.wait(timeout=20)
        except subprocess.TimeoutExpired:  # pragma: no cover
            motor.kill()
    lineas = [x for x in r.stdout.strip().splitlines() if x.startswith("{")]
    assert lineas, (r.stdout[-800:], r.stderr[-800:])
    salida = json.loads(lineas[-1])
    if salida.get("sin"):
        pytest.skip(f"sin {salida['sin']} en este equipo")
    assert "fallo" not in salida, salida.get("fallo")
    return salida


def test_en_el_navegador_con_la_glosa_pegada_espera(en_el_navegador):
    s = en_el_navegador
    assert s["base_inicial"], "la página no tomó la versión con la que abrió"
    assert s["service_worker"], "el service worker no quedó registrado: la prueba no lo cubre"
    assert s["espero_con_texto"], "recargó con la glosa pegada sin enviar"
    assert "La página se recargará sola apenas termine lo que está haciendo" in s["aviso"]
    assert "texto escrito que todavía no se ha enviado" in s["aviso"]
    assert "Recargar ahora" in s["aviso"]
    assert "Después" not in s["aviso"]
    caja = s["aviso_caja"]
    assert caja["izq"] >= 0 and caja["der"] <= caja["ancho"] and caja["abajo"] <= caja["alto"]


def test_en_el_navegador_recargar_ahora_devuelve_la_glosa(en_el_navegador):
    s = en_el_navegador
    assert s["recargo_con_el_boton"]
    assert s["base_despues"]
    assert s["glosa_volvio"].startswith("TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA")
    assert "Se recuperó lo que había escrito" in (s["recuperado"] or "")


def test_en_el_navegador_no_recarga_en_bucle(en_el_navegador):
    assert en_el_navegador["sin_bucle"]
    assert en_el_navegador["espero_la_recuperada"], "la glosa recuperada se perdió en la siguiente"


def test_en_el_navegador_sin_nada_a_medias_recarga_sola(en_el_navegador):
    s = en_el_navegador
    assert (s["aviso_corto"] or "").strip() == "El motor se actualizó: recargando…"
    assert s["recargo_sola"]
    assert s["base_final"]
    assert s["caja_vacia"]


def test_en_el_navegador_la_recarga_trae_la_hoja_de_estilos_nueva(en_el_navegador):
    """La cabecera azul del 28-10: con el CSS «del caché primero», la primera
    recarga traía la hoja vieja. Ahora la recarga sola trae la nueva a la primera."""
    s = en_el_navegador
    assert s["marca_antes"] == '"uno"', s["marca_antes"]
    assert s["marca_despues"] == '"dos"', "la recarga trajo la hoja de estilos vieja"


def test_en_el_navegador_la_preauditoria_tambien(en_el_navegador):
    assert en_el_navegador["preauditoria_recargo"]


def test_en_el_navegador_el_aviso_cabe_en_el_celular(en_el_navegador):
    c = en_el_navegador["celular"]
    assert c["izq"] >= 16 - 1 and c["der"] <= c["ancho"] - 16 + 1, c
    assert not c["desborda"]


def test_en_el_navegador_sin_errores_de_javascript(en_el_navegador):
    propios = [e for e in en_el_navegador["errores"] if "SDS_VERSION" in e or "version-nueva" in e]
    assert not propios, propios
