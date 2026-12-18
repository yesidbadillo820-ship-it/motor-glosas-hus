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

from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
JS = STATIC / "version-nueva.js"
SW = STATIC / "sw.js"
INDEX = STATIC / "index.html"
NAVEGADOR = Path(__file__).resolve().parent / "navegador"


def _leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8", errors="ignore")


# ─── 0. Una sola lógica, cargada por todas las páginas ─────────────────────


#: Las páginas que no son para trabajar en el motor. 03-12-2026: la landing
#: comercial (glosas-a-tiempo.html) la lee un visitante: recargarla sola cada vez
#: que se despliega el motor le cambiaba la página mientras leía. MP-14 es para
#: «todos los pc donde esten trabajando».
SIN_RECARGA = {"glosas-a-tiempo.html"}


def _paginas() -> list[Path]:
    return sorted(p for p in STATIC.glob("*.html") if p.name not in SIN_RECARGA)


def test_la_landing_no_se_recarga_sola():
    for nombre in SIN_RECARGA:
        assert '<script src="/static/version-nueva.js"' not in _leer(STATIC / nombre), nombre
    assert len(SIN_RECARGA) == 1, "la lista de excepciones es corta y cada una dice por qué"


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
        # Revisión del 28-10: el lote de importación masiva que se sigue, la
        # vista previa sin confirmar, y al volver, dónde quedó la glosa.
        "_imPollTimer",
        "IM_STATE.preview_data",
        "IM_STATE.archivo",
        "SDS_VERSION.alRecargar(",
        "lastResult.glosa_id",
    ):
        assert pedazo in bloque, pedazo
    # Ya no se guarda solo la caja de la glosa: lo escrito sin enviar, todo.
    assert "conservar" not in bloque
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
    const m = /^\[([\w-]+)\]$/.exec(sel);
    if (!m) return null;
    for (let n = this; n; n = n.parentNode) if (n.attrs && m[1] in n.attrs) return n;
    return null;
  }
  querySelector(sel) {
    if (sel !== 'input[type=file]') return null;
    for (const h of this.hijos) {
      if (h.tagName === 'INPUT' && h.type === 'file') return h;
      const r = h.querySelector(sel); if (r) return r;
    }
    return null;
  }
  contains(otro) { for (let n = otro; n; n = n.parentNode) if (n === this) return true; return false; }
  get classList() {
    const yo = this;
    const lista = () => yo.className.split(/\s+/).filter(Boolean);
    return {
      add: (c) => { if (!lista().includes(c)) yo.className = lista().concat([c]).join(' '); },
      remove: (c) => { yo.className = lista().filter((x) => x !== c).join(' '); },
      contains: (c) => lista().includes(c),
    };
  }
  get isConnected() { for (let n = this; n; n = n.parentNode) if (n === raiz) return true; return false; }
  click() { (this.oyentes.click || []).forEach((f) => f({ type: 'click', target: this, isTrusted: true })); }
}
function valores(n) { return (n.tagName === 'TEXTAREA' ? [n.value] : []).concat(...n.hijos.map(valores)); }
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
const oyentesSW = {};
Object.defineProperty(global, 'navigator', { configurable: true, writable: true, value: {
  serviceWorker: {
    controller: { scriptURL: '/sw.js' },  // la página vino de un service worker
    addEventListener: (t, fn) => { (oyentesSW[t] = oyentesSW[t] || []).push(fn); },
    getRegistration: async () => ({
      update: async () => { eventos.push('sw-update'); }, installing: null, waiting: null,
    }),
  },
} });
// El navegador instala otro service worker y este toma el control.
function cambiaElServiceWorker() { eventos.push('controllerchange'); (oyentesSW.controllerchange || []).forEach((f) => f({})); }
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
  // Lo demás queda «en vuelo» hasta que la prueba lo suelte. ESTADO dice cómo
  // contesta el motor: 200, un rechazo (422, 400, 409) o 0 (sin red).
  const estado = ESTADO;
  return new Promise((ok, mal) => pendientes.push(() => (estado === 0
    ? mal(new TypeError('Failed to fetch'))
    : ok({ ok: estado >= 200 && estado < 300, status: estado, json: async () => ({}) }))));
};
let ESTADO = 200;
function soltar() { while (pendientes.length) pendientes.shift()(); }
class FalsoXHR {
  constructor() { this.oyentes = {}; this.status = 0; }
  open() {}
  send() {}
  addEventListener(t, fn) { (this.oyentes[t] = this.oyentes[t] || []).push(fn); }
  removeEventListener(t, fn) { this.oyentes[t] = (this.oyentes[t] || []).filter((f) => f !== fn); }
  terminar(estado) { this.status = estado == null ? 200 : estado; (this.oyentes.loadend || []).slice().forEach((f) => f({})); }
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
function campo(id, tag, tipo, dentro) {
  const el = new Nodo(tag || 'textarea'); el.id = id; if (tipo) el.type = tipo; (dentro || cuerpo).appendChild(el); return el;
}
function aviso() { const a = document.getElementById('sds-version-aviso'); return a ? texto(a) : null; }
function alVolver() { const a = document.getElementById('sds-version-al-volver'); return a ? texto(a) : null; }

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
    "restaurarEspera": 300,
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
        f"teclear(caja, {json.dumps(glosa)});" + _LLEGA_C2 + "await espera(300);"
        "salida.antes = recargas; salida.aviso = aviso();"
        "document.getElementById('sds-version-recargar').click();"
    )
    assert s["antes"] == 0, "recargó con una glosa pegada sin enviar"
    assert "texto escrito que todavía no se ha enviado" in s["aviso"]
    assert "Lo escrito sin enviar se guarda y vuelve solo al recargar." in s["aviso"]
    assert "habrá que" not in s["aviso"]
    assert s["recargas"] == 1, "«Recargar ahora» no recargó"
    campos = json.loads(s["guardado"]["sds_version_campos"])
    assert campos["ruta"] == "/"
    assert campos["campos"] == {"f-glosa": glosa}
    assert campos["pierde"] == []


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
        "const caja = campo('f-glosa');"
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
        " campos: { 'f-glosa': 'GLOSA PEGADA ANTES DE RECARGAR' } });"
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
    ],
)
def test_no_restaura_lo_que_no_es_de_aqui(caso, previo):
    s = _correr("salida.valor = caja.value;", previo)
    assert s["valor"] == "", caso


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


# ─── 1b. Revisión del 28-10: que no se pierda trabajo ─────────────────────


@pytest.mark.parametrize(
    "como,pasos",
    [
        ("fetch 422", "ESTADO = 422; fetch('/analizar/async', { method: 'POST' });"),
        ("fetch sin red", "ESTADO = 0; fetch('/usuarios/', { method: 'POST' }).catch(() => {});"),
        (
            "XHR 409",
            "const x = new XMLHttpRequest(); x.open('POST', '/preauditoria/oficios'); x.send('{}');"
            "await espera(5); x.terminar(409);",
        ),
    ],
)
def test_un_envio_rechazado_sigue_sin_enviar(como, pasos):
    """El motor dijo que no y la persona lee el error: lo escrito no se pierde."""
    s = _correr(
        "const caja = campo('f-factura', 'input', 'text'); teclear(caja, 'HUS0000487175');"
        "await espera(5); clic();" + pasos + "soltar(); await espera(20);"
        "salida.por = SDS_VERSION.estado().decision.por;" + _LLEGA_C2 + "await espera(300);"
    )
    assert "texto escrito que todavía no se ha enviado" in s["por"], como
    assert s["recargas"] == 0, f"{como}: recargó y borró lo que el motor rechazó"


def test_la_vista_previa_no_es_enviar():
    """Pegar la glosa y escoger la EPS con un clic: la vista previa sale sola
    450 ms después y no guarda nada. Antes contaba como enviar."""
    s = _correr(
        "const caja = campo('f-glosa'); teclear(caja, 'GLOSA PEGADA'); await espera(5);"
        "clic(); fetch('/analizar/preview', { method: 'POST' });"
        "const x = new XMLHttpRequest(); x.open('POST', '/glosas/importar-masiva/dedupe-check'); x.send('{}');"
        "soltar(); x.terminar(200); await espera(20);"
        "salida.por = SDS_VERSION.estado().decision.por;"
    )
    assert "texto escrito que todavía no se ha enviado" in s["por"]


def test_el_texto_escondido_se_guarda_pero_no_detiene():
    """Un texto viejo en un panel que no está en pantalla (un filtro de otra
    sección, el correo del ingreso) no deja la página esperando todo el día:
    se guarda y vuelve. Un archivo escogido, aunque no se vea, sí detiene."""
    s = _correr(
        "const filtro = campo('mg-filtro', 'input', 'text'); filtro.getClientRects = () => [];"
        "teclear(filtro, 'HUS0001');"
        "salida.por = SDS_VERSION.estado().decision.por;" + _LLEGA_C2 + "await espera(400);"
    )
    assert not any("texto" in p for p in s["por"]), s["por"]
    assert s["recargas"] == 1
    assert json.loads(s["guardado"]["sds_version_campos"])["campos"] == {"mg-filtro": "HUS0001"}
    s = _correr(
        "const hoja = campo('armar-file-fact', 'input', 'file'); hoja.getClientRects = () => [];"
        "hoja.files = [{ name: 'HOJA.xlsx' }]; aDoc('change', hoja);"
        + _LLEGA_C2
        + "await espera(300);"
    )
    assert s["recargas"] == 0


def test_un_envio_aceptado_por_xhr_si_cuenta():
    s = _correr(
        "const caja = campo('f-factura', 'input', 'text'); teclear(caja, 'HUS0000487175');"
        "await espera(5); clic();"
        "const x = new XMLHttpRequest(); x.open('POST', '/glosas'); x.send('{}');"
        "await espera(5); x.terminar(201); await espera(10);"
        "salida.por = SDS_VERSION.estado().decision.por;"
    )
    assert not any("texto" in p for p in s["por"]), s["por"]


def test_sin_enviar_devuelve_lo_escrito_a_sin_enviar():
    """El análisis va en dos tiempos: el motor acepta el envío y falla después.
    La página lo dice con SDS_VERSION.sinEnviar(panel)."""
    s = _correr(
        "const panel = new Nodo('div'); cuerpo.appendChild(panel);"
        "const caja = campo('f-glosa', 'textarea', '', panel); teclear(caja, 'GLOSA');"
        "const otra = campo('u-nombre', 'input', 'text'); teclear(otra, 'MARIA');"
        "await espera(5); clic(); fetch('/analizar/async', { method: 'POST' }); soltar(); await espera(10);"
        "salida.antes = SDS_VERSION.estado().decision.por;"
        "SDS_VERSION.sinEnviar(panel);"
        "salida.despues = SDS_VERSION.estado().decision.por;" + _LLEGA_C2 + "await espera(300);"
        "document.getElementById('sds-version-recargar').click();"
    )
    assert not any("texto" in p for p in s["antes"]), s["antes"]
    assert "texto escrito que todavía no se ha enviado" in s["despues"]
    # Solo vuelve lo del panel: lo de afuera sí se envió.
    assert json.loads(s["guardado"]["sds_version_campos"])["campos"] == {"f-glosa": "GLOSA"}


def test_se_guarda_todo_lo_escrito_sin_enviar_y_se_dice_lo_que_no():
    """Antes solo la caja de la glosa: un formulario de Usuarios se perdía."""
    s = _correr(
        "const nombre = campo('u-nombre', 'input', 'text'); nombre.attrs.placeholder = 'Nombre completo';"
        "const correo = campo('u-email', 'input', 'email');"
        "const sinId = new Nodo('input'); sinId.type = 'text'; sinId.attrs.placeholder = 'Observación'; cuerpo.appendChild(sinId);"
        "const clave = campo('clave-portal', 'input', 'text');"
        "const hoja = campo('armar-file-fact', 'input', 'file');"
        "teclear(nombre, 'MARIA FERNANDA RUEDA'); teclear(correo, 'maria.rueda@hus.gov.co');"
        "teclear(sinId, 'NOTA SUELTA'); teclear(clave, 'secreta');"
        "hoja.files = [{ name: 'HOJA_TRABAJO.xlsx' }]; aDoc('change', hoja);"
        + _LLEGA_C2
        + "await espera(300); salida.aviso = aviso();"
        "document.getElementById('sds-version-recargar').click();"
        "salida.pregunta = PREGUNTA;",
        previo="let PREGUNTA = ''; global.confirm = (t) => { PREGUNTA = t; return true; };",
    )
    assert "Lo escrito sin enviar se guarda y vuelve solo al recargar." in s["aviso"]
    assert "Al recargar habrá que volver a escribir lo de «Observación»" in s["aviso"]
    assert "volver a escoger el archivo «HOJA_TRABAJO.xlsx»" in s["aviso"]
    assert "la caja de la glosa" not in s["aviso"], "decía que se conservaba otra cosa"
    # «Recargar ahora» pregunta antes de perder el archivo.
    assert s["pregunta"].startswith("Si recarga ahora, habrá que"), s["pregunta"]
    assert "volver a escoger el archivo «HOJA_TRABAJO.xlsx»" in s["pregunta"]
    assert "Lo escrito sin enviar se guarda y vuelve solo." in s["pregunta"]
    assert s["recargas"] == 1
    g = json.loads(s["guardado"]["sds_version_campos"])
    assert g["campos"] == {"u-nombre": "MARIA FERNANDA RUEDA", "u-email": "maria.rueda@hus.gov.co"}
    assert g["nombres"]["u-nombre"] == "Nombre completo"
    assert "secreta" not in json.dumps(g), "la clave no se copia al navegador"
    assert any("HOJA_TRABAJO.xlsx" in x for x in g["pierde"])
    assert "volver a escribir lo de «Observación»" in g["pierde"]
    assert "volver a escribir lo de «clave-portal»" in g["pierde"]


def test_recargar_ahora_no_recarga_si_dice_que_no_al_archivo():
    s = _correr(
        "const hoja = campo('armar-file-fact', 'input', 'file');"
        "hoja.files = [{ name: 'HOJA.xlsx' }]; aDoc('change', hoja);"
        + _LLEGA_C2
        + "await espera(300);"
        "document.getElementById('sds-version-recargar').click(); await espera(30);",
        previo="global.confirm = () => false;",
    )
    assert s["recargas"] == 0


def test_lo_ya_enviado_no_vuelve_a_la_caja_y_se_dice_donde_quedo():
    """Una glosa ya analizada no vuelve como «sin enviar»: la analizarían otra vez."""
    s = _correr(
        "const caja = campo('f-glosa'); teclear(caja, 'GLOSA YA ANALIZADA'); await espera(5);"
        "clic(); fetch('/analizar/async', { method: 'POST' }); soltar(); await espera(10);"
        "SDS_VERSION.aMedias(() => 'el dictamen que está en pantalla');"
        "SDS_VERSION.alRecargar(() => 'La glosa #1 que estaba en pantalla quedó guardada: ábrala en «Mis glosas».');"
        + _LLEGA_C2
        + "await espera(400);",
        inactivo=200,
    )
    assert s["recargas"] == 1
    g = json.loads(s["guardado"]["sds_version_campos"])
    assert g["campos"] == {}, "guardó la glosa ya enviada"
    assert g["notas"] == [
        "La glosa #1 que estaba en pantalla quedó guardada: ábrala en «Mis glosas»."
    ]


def test_al_volver_dice_lo_que_hay_que_hacer_y_espera_entendido():
    previo = (
        "const caja = campo('f-glosa');"
        "guardado.sds_version_campos = JSON.stringify({ ruta: '/', t: Date.now(), campos: {}, nombres: {},"
        " pierde: ['volver a escoger el archivo «factura.pdf», «hc.pdf» (en «Soportes»)'],"
        " notas: ['La glosa #1 que estaba en pantalla quedó guardada: ábrala en «Mis glosas».'] });"
    )
    s = _correr(
        "await espera(50); salida.caja = caja.value; salida.antes = alVolver();"
        "document.getElementById('sds-version-entendido').click(); salida.despues = alVolver();",
        previo,
    )
    assert s["caja"] == ""
    assert "La glosa #1 que estaba en pantalla quedó guardada" in s["antes"]
    assert (
        "Hay que volver a escoger el archivo «factura.pdf», «hc.pdf» (en «Soportes»)." in s["antes"]
    )
    assert s["despues"] is None


def test_al_volver_reemplaza_lo_que_la_pagina_puso_sola():
    """La Pre-auditoría pone la fecha y hora de ahora al abrir: la del oficio vuelve."""
    previo = (
        "const fecha = campo('of-fecha', 'input', 'datetime-local'); fecha.value = '2026-10-28T16:43';"
        "guardado.sds_version_campos = JSON.stringify({ ruta: '/', t: Date.now(),"
        " campos: { 'of-fecha': '2026-10-28T09:15' }, nombres: { 'of-fecha': 'Fecha y hora' } });"
    )
    s = _correr("salida.valor = fecha.value; salida.toast = texto(cuerpo);", previo)
    assert s["valor"] == "2026-10-28T09:15"
    assert "Se recuperó lo que había escrito" in s["toast"]


def test_al_volver_espera_el_campo_que_se_pinta_despues_o_lo_muestra_para_copiar():
    previo = (
        "guardado.sds_version_campos = JSON.stringify({ ruta: '/', t: Date.now(),"
        " campos: { 'tarde': 'LLEGA TARDE', 'nunca': 'OBSERVACIÓN QUE NO TIENE DÓNDE VOLVER' },"
        " nombres: { 'tarde': 'Campo tardío', 'nunca': 'Observación' } });"
        "setTimeout(() => campo('tarde', 'input', 'text'), 100);"
    )
    s = _correr(
        "await espera(700); salida.tarde = document.getElementById('tarde').value;"
        "salida.caja = alVolver(); salida.copiar = valores(cuerpo);",
        previo,
        restaurarEspera=400,
    )
    assert s["tarde"] == "LLEGA TARDE"
    assert "Se recuperó lo que había escrito en: «Campo tardío»." in s["caja"]
    assert "No se pudo devolver solo lo escrito en «Observación»" in s["caja"]
    assert "OBSERVACIÓN QUE NO TIENE DÓNDE VOLVER" in s["copiar"]


def test_un_archivo_soltado_cuenta_como_sin_enviar():
    """Arrastrar y soltar no dispara «change»: la casilla 1 de «Armar el acta»."""
    s = _correr(
        "const zona = new Nodo('div'); zona.setAttribute('ondrop', 'armarSoltar(event)'); cuerpo.appendChild(zona);"
        "const rotulo = new Nodo('div'); zona.appendChild(rotulo);"
        "const hoja = campo('armar-file-fact', 'input', 'file', zona);"
        "aDoc('drop', rotulo, { dataTransfer: { files: [{ name: 'HOJA.xlsx' }] } });"
        "hoja.files = [{ name: 'HOJA.xlsx' }];"  # lo que hace la página después
        "salida.por = SDS_VERSION.estado().decision.por;" + _LLEGA_C2 + "await espera(300);"
    )
    assert "un archivo o un texto que todavía no se ha enviado" in s["por"]
    assert s["recargas"] == 0


def test_el_aviso_se_puede_minimizar_y_sigue_en_pie():
    s = _correr(
        "SDS_VERSION.corriendo(() => 'el análisis de la glosa');" + _LLEGA_C2 + "await espera(200);"
        "const caja = document.getElementById('sds-version-aviso');"
        "const min = document.getElementById('sds-version-minimizar');"
        "salida.antes = [caja.className, min.textContent];"
        "min.click(); salida.min = [caja.className, min.textContent, min.attrs['aria-expanded']];"
        "await espera(100); salida.sigue = !!document.getElementById('sds-version-aviso') &&"
        " document.getElementById('sds-version-aviso').className;"
        "min.click(); salida.abierto = [caja.className, min.textContent];"
    )
    assert s["antes"] == ["sds-version-aviso", "Minimizar"]
    assert s["min"] == ["sds-version-aviso sds-version-min", "Abrir", "false"]
    assert "sds-version-min" in s["sigue"], "al ponerse al día volvió a abrirse"
    assert s["abierto"] == ["sds-version-aviso", "Minimizar"]
    assert "Después" not in json.dumps(s)


def test_el_service_worker_nuevo_recarga_la_pagina_una_vez():
    """La primera vez: la página recargó con el service worker viejo, que dio el
    CSS y el JS de su copia; entra el nuevo y la página se recarga otra vez sola."""
    s = _correr(
        "await espera(30); cambiaElServiceWorker(); await espera(400);"
        "salida.nueva = SDS_VERSION.estado().nueva;"
    )
    assert s["recargas"] == 1
    assert s["eventos"] == ["controllerchange", "recarga"], (
        "pidió otra actualización del service worker"
    )
    assert "sds_version_sw" in s["guardado"]
    assert "sds_version_recargo" not in s["guardado"]
    assert s["nueva"]["sw"] is True


@pytest.mark.parametrize(
    "caso,previo,pasos",
    [
        (
            "ya recargó por eso hace poco",
            "guardado.sds_version_sw = JSON.stringify({ t: Date.now() });",
            "await espera(30); cambiaElServiceWorker(); await espera(400);",
        ),
        (
            "la página no venía de un service worker",
            "navigator.serviceWorker.controller = null;",
            "await espera(30); cambiaElServiceWorker(); await espera(400);",
        ),
        (
            "con algo a medias espera",
            "",
            "SDS_VERSION.corriendo(() => 'el análisis de la glosa');"
            "await espera(30); cambiaElServiceWorker(); await espera(400);",
        ),
    ],
)
def test_el_service_worker_nuevo_no_recarga_en_bucle(caso, previo, pasos):
    assert _correr(pasos, previo)["recargas"] == 0, caso


def test_la_version_nueva_y_su_service_worker_recargan_una_sola_vez():
    # La versión nueva pide el service worker nuevo, y este toma el control.
    s = _correr(_LLEGA_C2 + "await espera(60); cambiaElServiceWorker(); await espera(400);")
    assert s["recargas"] == 1
    assert "sds_version_recargo" in s["guardado"]
    assert "sds_version_sw" not in s["guardado"]
    # Otra pestaña actualizó el service worker antes de que esta confirmara la
    # versión: igual, una sola recarga.
    s = _correr(_LLEGA_C2 + "cambiaElServiceWorker(); await espera(400);")
    assert s["recargas"] == 1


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
  // Con o sin la huella en la dirección (?v=…, app/core/estaticos.py, 30-10-2026).
  await contexto.route(/\/static\/sinac-ds\.css(\?|$)/, async (r) => {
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

  await page.goto(BASE + '/clasica?embebida=1', { waitUntil: 'domcontentloaded' });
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
  await cel.goto(BASE + '/clasica?embebida=1', { waitUntil: 'domcontentloaded' });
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
def motor_de_prueba(tmp_path_factory):
    """El motor de prueba de verdad, uno solo para los dos guiones del navegador."""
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
        yield {"base": base, "carpeta": carpeta, "modulos": modulos, "entorno": entorno}
    finally:
        motor.terminate()
        try:
            motor.wait(timeout=20)
        except subprocess.TimeoutExpired:  # pragma: no cover
            motor.kill()


def _guion_en_el_navegador(motor: dict, texto: str, nombre: str, *extra: str) -> dict:
    carpeta = motor["carpeta"]
    guion = carpeta / nombre
    guion.write_text(texto, encoding="utf-8")
    r = subprocess.run(
        ["node", str(guion), motor["base"], str(carpeta / "clave.txt"), *extra],
        # Sin esto, Playwright no ve lo que pide el service worker y la
        # marca de la hoja de estilos no se podría cambiar.
        env={
            **motor["entorno"],
            "NODE_PATH": motor["modulos"],
            "PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS": "1",
        },
        capture_output=True,
        text=True,
        timeout=900,
        encoding="utf-8",
    )
    lineas = [x for x in r.stdout.strip().splitlines() if x.startswith("{")]
    assert lineas, (r.stdout[-800:], r.stderr[-800:])
    salida = json.loads(lineas[-1])
    if salida.get("sin"):
        pytest.skip(f"sin {salida['sin']} en este equipo")
    assert "fallo" not in salida, salida.get("fallo")
    return salida


@pytest.fixture(scope="module")
@una_vez_por_corrida
def en_el_navegador(motor_de_prueba):
    fotos = os.environ.get("FOTOS_RECARGA", "")
    return _guion_en_el_navegador(motor_de_prueba, _NAVEGADOR, "recarga.js", fotos)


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


# ─── 4. Revisión del 28-10, en Chromium: que la recarga no pierda trabajo ───
# Cada caso con su propia pestaña, con eventos de verdad (el teclado para las
# fechas y un arrastre de verdad para soltar un archivo: los eventos «de
# mentiras» de Playwright no cuentan, igual que en la página). La espera por
# inactividad va acortada (6 a 15 s en vez de 10 min).

_NAVEGADOR_TRABAJO = r"""// MP-14, revisión del 28-10: que la recarga a la fuerza no pierda trabajo.
// Uso: node trabajo.js <base> <clave.txt> <carpeta_temporal> [carpeta_fotos] [escenario...]
const fs = require('fs');
const path = require('path');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({ sin: 'playwright' })); process.exit(0); }
const BASE = process.argv[2];
const CLAVE = fs.readFileSync(process.argv[3], 'utf8').trim();
const TMP = path.resolve(process.argv[4] || path.dirname(process.argv[3]));
const FOTOS = process.argv[5] || '';
const SOLO = process.argv.slice(6);
const foto = (page, nombre) => (FOTOS ? page.screenshot({ path: path.join(FOTOS, nombre) }).catch(() => null) : null);
const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));
const V = {
  a: { commit_full: 'a'.repeat(40), commit: 'aaaaaaa', proceso_arrancado_en: '2026-10-28 08:00:00' },
  b: { commit_full: 'b'.repeat(40), commit: 'bbbbbbb', proceso_arrancado_en: '2026-10-28 09:00:00' },
};
const GLOSA = 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA. VALOR OBJETADO: $ 85.000.';

async function contexto(nav, extra, vista) {
  const estado = { version: V.a };
  // en-US: así se sabe en qué orden se escriben las fechas con el teclado.
  const ctx = await nav.newContext({ locale: 'en-US', viewport: vista || { width: 1366, height: 850 } });
  await ctx.route('**/fonts.googleapis.com/**', (r) => r.fulfill({ contentType: 'text/css', body: '' }));
  await ctx.route('**/fonts.gstatic.com/**', (r) => r.abort());
  await ctx.route('**/sistema/version', (r) => r.fulfill({ contentType: 'application/json', body: JSON.stringify(estado.version) }));
  await ctx.addInitScript((extra) => {
    window.SDS_VERSION_TIEMPOS = Object.assign({ cada: 1000, confirmar: 300, tic: 250, pausa: 1500, aviso: 1500, foco: 0 }, extra || {});
    // 12-11-2026: `hus_onboarding_visto` es la llave que de verdad mira la página.
    // Con la otra sola, el recorrido guiado arrancaba 1,2 s después de entrar, y
    // con el equipo cargado salía después del «Saltar» de `entrar` y tapaba
    // «Analizar» (pasó en la batería de ese día, en dos casos).
    try { localStorage.setItem('_festivo_override', 'off'); localStorage.setItem('onboarding_visto', '1'); localStorage.setItem('hus_onboarding_visto', '1'); } catch (e) {}
  }, extra || {});
  return { ctx, estado };
}
function cargas(page) { const o = { n: 0 }; page.on('load', () => { o.n++; }); return o; }
async function base(page, c) {
  for (let i = 0; i < 80; i++) {
    const b = await page.evaluate(() => window.SDS_VERSION && SDS_VERSION.estado().base && SDS_VERSION.estado().base.commit).catch(() => null);
    if (b === c) return true;
    await espera(250);
  }
  return false;
}
async function entrar(page) {
  await page.goto(BASE + '/clasica?embebida=1', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#login-email', { timeout: 120000 });
  await page.fill('#login-email', 'coordinador@prueba.local');
  await page.fill('#login-pass', CLAVE);
  await page.click('#btn-login');
  await page.waitForSelector('#app.show', { timeout: 120000 });
  await espera(1200);
  await page.evaluate(() => {
    const b = [...document.querySelectorAll('button')].find((x) => /^Saltar$/.test(x.textContent.trim())); if (b) b.click();
    const o = document.getElementById('onboarding-overlay'); if (o) o.remove();
  });
}
// Como una persona: con el teclado. «fill» en un campo de fecha pone el valor
// con un evento de mentiras (isTrusted = false), que la página no cuenta.
async function escribirFecha(page, sel, mmddaaaa, hhmm) {
  await page.focus(sel);
  await page.keyboard.type(mmddaaaa);
  if (hhmm) { await page.keyboard.press('ArrowRight'); await page.keyboard.type(hhmm + 'A'); }
}
// Soltar un archivo de verdad (el evento «drop» de dispatchEvent es de mentiras).
async function soltarArchivo(page, ctx, sel, ruta) {
  // Se suelta donde la persona lo suelta: en la casilla, a la vista. Desde el
  // 29-10-2026 el calendario de las mesas va arriba en «Conciliación» y la
  // casilla de «Armar el acta» quedó más abajo: sin bajar, el archivo caía
  // fuera de la ventana y la prueba no veía ningún archivo.
  await page.locator(sel).scrollIntoViewIfNeeded();
  const caja = await page.locator(sel).boundingBox();
  const x = caja.x + caja.width / 2, y = caja.y + caja.height / 2;
  const cdp = await ctx.newCDPSession(page);
  const data = { items: [], files: [ruta], dragOperationsMask: 1 };
  for (const type of ['dragEnter', 'dragOver', 'drop']) await cdp.send('Input.dispatchDragEvent', { type, x, y, data });
}
const decision = (page) => page.evaluate(() => SDS_VERSION.estado().decision).catch(() => null);
const recargaQueNoLlega = (page, ms) => page.waitForEvent('load', { timeout: ms }).then(() => true, () => false);

const ESC = {};

// 1. Analizar glosa: el motor rechaza el análisis (422). La persona lee el
// error y no toca nada: la página espera; pasado el tope de inactividad
// (aquí 8 s, en la vida real 10 min) recarga y devuelve lo escrito.
ESC.analisis_rechazado = async (nav) => {
  const { ctx, estado } = await contexto(nav, { inactivo: 8000 });
  const page = await ctx.newPage();
  const n = cargas(page);
  await entrar(page);
  const s = { base: await base(page, V.a.commit_full) };
  await ctx.route('**/analizar/async', (r) => r.fulfill({ status: 422, contentType: 'application/json', body: JSON.stringify({ detail: 'La fecha de radicación es posterior a la de recepción' }) }));
  await page.evaluate(() => {
    const sel = document.getElementById('eps-sel');
    if (![...sel.options].some((o) => o.value === 'NUEVA EPS')) { const o = document.createElement('option'); o.value = 'NUEVA EPS'; o.textContent = 'NUEVA EPS'; sel.appendChild(o); }
    sel.value = 'NUEVA EPS';
    const f = document.getElementById('pa-form-clasico'); if (f) f.hidden = false;
  });
  await page.fill('#f-glosa', GLOSA);
  await page.fill('#f-factura', 'HUS0000487175');
  await escribirFecha(page, '#f-rad', '10202026');
  await escribirFecha(page, '#f-rec', '10222026');
  const pdf = path.join(TMP, 'historia_clinica.pdf');
  fs.writeFileSync(pdf, '%PDF-1.4\n%falso\n');
  await page.setInputFiles('#f-pdf', [pdf]);
  await espera(2000);
  await page.click('#btn-analizar');
  await page.waitForSelector('.res-error-titulo', { timeout: 15000 });
  await espera(800);
  s.error = await page.textContent('.res-error-titulo');
  s.decision = await decision(page);
  const n0 = n.n;
  estado.version = V.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  s.aviso = await page.textContent('#sds-version-aviso');
  s.espero = n.n === n0;
  await page.waitForEvent('load', { timeout: 30000 });
  await page.waitForSelector('#app.show', { timeout: 120000 });
  await espera(1500);
  s.recargo = n.n === n0 + 1;
  s.despues = await page.evaluate(() => ({
    glosa: document.getElementById('f-glosa').value, factura: document.getElementById('f-factura').value,
    rad: document.getElementById('f-rad').value, rec: document.getElementById('f-rec').value,
  }));
  s.al_volver = await page.textContent('#sds-version-al-volver').catch(() => null);
  await foto(page, 'analisis_rechazado_al_volver.png');
  await ctx.close();
  return s;
};

// 2. Pre-auditoría: «Registrar oficio» y el motor dice que no (409). La fecha
// del oficio vuelve como estaba, no la hora de ahora que pone la página.
ESC.oficio_rechazado = async (nav) => {
  const { ctx, estado } = await contexto(nav, { inactivo: 6000 });
  const page = await ctx.newPage();
  await entrar(page);
  await ctx.route('**/preauditoria/oficios', (r) => {
    if (r.request().method() === 'POST') return r.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: 'El radicado FHUS-AS-I00877-26 ya está registrado' }) });
    return r.continue();
  });
  const n = cargas(page);
  await page.goto(BASE + '/preauditoria', { waitUntil: 'domcontentloaded' });
  const s = { base: await base(page, V.a.commit_full) };
  await page.click('.tabs button[data-v="oficios"]');
  await page.waitForSelector('#of-radicado', { state: 'visible' });
  await page.fill('#of-radicado', 'FHUS-AS-I00877-26');
  await escribirFecha(page, '#of-fecha', '10282026', '0915');
  await page.click('button[onclick="crearOficio()"]');
  await espera(1000);
  s.msg = await page.textContent('#of-msg');
  s.decision = await decision(page);
  const n0 = n.n;
  estado.version = V.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  s.espero = n.n === n0;
  await page.waitForEvent('load', { timeout: 30000 });
  await espera(1500);
  s.recargo = n.n === n0 + 1;
  s.despues = await page.evaluate(() => ({ rad: document.getElementById('of-radicado').value, fecha: document.getElementById('of-fecha').value }));
  await ctx.close();
  return s;
};

// 3. Importación masiva del motor: la vista previa espera «Confirmar y
// procesar», y el lote que corre se espera hasta que termina.
ESC.importacion_masiva = async (nav) => {
  const { ctx, estado } = await contexto(nav);
  const page = await ctx.newPage();
  const n = cargas(page);
  await entrar(page);
  const s = { base: await base(page, V.a.commit_full) };
  const lote = { estado: 'PROCESANDO', procesadas: 1 };
  await ctx.route('**/glosas/importar-masiva', (r) => {
    if (r.request().method() === 'POST') return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ batch_id: 'BATCH-x2', lote_id: 5, total_filas: 2 }) });
    return r.continue();
  });
  await ctx.route('**/glosas/importar-masiva/lote/5/status', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 5, batch_id: 'BATCH-x2', estado: lote.estado, porcentaje: lote.procesadas * 50, procesadas: lote.procesadas, total_filas: 2, exitosas: lote.procesadas, fallidas: 0, errores: [] }) }));
  await page.evaluate(() => tab(null, 'importacion-masiva'));
  await page.click('#p-importacion-masiva details > summary');
  await page.fill('#im-textarea', 'NUEVA EPS\tHUS0000123\tTA0201\tDIFERENCIA EN TARIFA DE LA CONSULTA\t85000\nNUEVA EPS\tHUS0000124\tSO0101\tFALTA SOPORTE DE LA HISTORIA CLINICA\t120000');
  await page.click('#im-btn-preview');
  await page.waitForSelector('button[onclick="confirmarImportMasiva()"]', { timeout: 15000 });
  await espera(500);
  s.decision_preview = await decision(page);
  const n0 = n.n;
  estado.version = V.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  s.espero_preview = !(await recargaQueNoLlega(page, 5000));
  await page.click('button[onclick="confirmarImportMasiva()"]');
  await espera(2500);
  s.decision_lote = await decision(page);
  s.espero_lote = !(await recargaQueNoLlega(page, 5000)) && n.n === n0;
  lote.estado = 'COMPLETO'; lote.procesadas = 2;
  s.recargo_al_terminar = await recargaQueNoLlega(page, 20000);
  await ctx.close();
  return s;
};

// 4. Importar recepción: mientras se sigue la importación (cada 3 s), espera.
ESC.importar_recepcion = async (nav) => {
  const { ctx, estado } = await contexto(nav);
  const page = await ctx.newPage();
  await entrar(page);
  const imp = { procesando: true };
  await ctx.route('**/glosas/importar-recepcion', (r) => {
    if (r.request().method() === 'POST') return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ recepcion_import_id: 77, procesando: true, estado: 'PROCESANDO', mensaje: 'Procesando el Excel en segundo plano…' }) });
    return r.continue();
  });
  await ctx.route('**/glosas/importar-recepcion/77/status', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(imp.procesando ? { procesando: true, estado: 'PROCESANDO' } : { procesando: false, estado: 'COMPLETADO', resumen: { total: 0, duplicadas: 2 } }) }));
  const n = cargas(page);
  await page.goto(BASE + '/importar-recepcion?embebida=1', { waitUntil: 'domcontentloaded' });
  const s = { base: await base(page, V.a.commit_full) };
  const xlsx = path.join(TMP, 'recepcion.xlsx');
  fs.writeFileSync(xlsx, 'PK falso');
  await page.setInputFiles('#file', xlsx);
  await page.click('#btn');
  await page.waitForSelector('#proc-box', { timeout: 10000 });
  await espera(500);
  s.decision = await decision(page);
  const n0 = n.n;
  estado.version = V.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  s.espero = !(await recargaQueNoLlega(page, 5000)) && n.n === n0;
  imp.procesando = false;
  s.recargo_al_terminar = await recargaQueNoLlega(page, 20000);
  // 14-12-2026: falló una vez con el equipo muy cargado, sin decir por qué. Si
  // vuelve a pasar, la prueba dice qué estaba esperando la página.
  if (!s.recargo_al_terminar) s.decision_final = await decision(page);
  await ctx.close();
  return s;
};

// 5. Conciliación: la hoja de trabajo SOLTADA en la casilla 1 cuenta.
ESC.archivo_soltado = async (nav) => {
  const { ctx, estado } = await contexto(nav);
  const page = await ctx.newPage();
  await entrar(page);
  const s = { base: await base(page, V.a.commit_full) };
  await page.evaluate(() => tab(null, 'conciliacion'));
  await page.waitForSelector('#armar-drop-fact', { state: 'visible' });
  const hoja = path.join(TMP, 'HOJA_TRABAJO_NUEVA_EPS.xlsx');
  fs.writeFileSync(hoja, 'x'.repeat(2048));
  await soltarArchivo(page, ctx, '#armar-drop-fact', hoja);
  await espera(2500);
  s.archivo = await page.evaluate(() => (document.getElementById('armar-file-fact').files[0] || {}).name || null);
  s.decision = await decision(page);
  estado.version = V.b;
  await page.waitForSelector('#sds-version-aviso', { timeout: 15000 });
  s.aviso = await page.textContent('#sds-version-aviso');
  s.espero = !(await recargaQueNoLlega(page, 5000));
  await ctx.close();
  return s;
};

// 6. El dictamen en pantalla: el aviso se minimiza y deja ver los botones; si
// nadie toca nada, recarga, y la glosa ya analizada NO vuelve a la caja: se
// dice dónde quedó.
//
// 10-12-2026: la página cuenta los 15 s sin tocarla desde el último toque, y
// aquí ese toque era el clic en «Analizar». En la batería, con varios
// navegadores a la vez, el análisis tardó tanto que al ir a medir ya habían
// pasado los 15 s: la página había quitado el aviso para recargar, y la prueba
// reventó con «null». Ahora, cuando sale el dictamen, la persona mueve la rueda
// del ratón para leerlo (un toque de verdad: la rueda cuenta y el «scroll» no),
// y los 15 s se cuentan desde ahí, tarde lo que tarde el análisis. En el
// escritorio, además, la persona lee más que el tope antes de mover la rueda:
// si alguien quita la rueda, esa corrida falla siempre, no solo con el equipo
// cargado.
//
// La recarga, por lo mismo, se espera desde antes del clic en «minimizar». La
// prueba empezaba a esperarla después de medir, y con el equipo muy cargado
// las medidas tardaron tanto que la recarga podía llegar antes y perderse.
// También «esperó» se mide con el reloj: la recarga tiene que llegar después
// del tope, contado desde el último toque.
//
// 14-12-2026: la rueda se movía una sola vez, antes de que llegara la versión
// nueva, y el tope corría mientras la página la preguntaba, la confirmaba y
// actualizaba el service worker, y mientras la prueba medía y tomaba la foto.
// Con el equipo cargado (la verificación del PR #1526, con cuatro tandas a la
// vez) eso pasó de 15 s: la página recargó y el clic en «minimizar» se quedó
// sin botón («element was detached»). Ahora la persona mueve la rueda cada 2 s
// mientras espera el aviso, y otra vez antes de medir y antes de cada clic: el
// tope solo corre al final, cuando de verdad nadie toca nada.
const INACTIVO_DICTAMEN = 15000;
ESC.dictamen_en_pantalla = async (nav, ancho, alto, leyendo) => {
  const { ctx, estado } = await contexto(nav, { inactivo: INACTIVO_DICTAMEN }, { width: ancho || 390, height: alto || 780 });
  const page = await ctx.newPage();
  const n = cargas(page);
  await entrar(page);
  const s = { base: await base(page, V.a.commit_full) };
  await page.evaluate(() => {
    const sel = document.getElementById('eps-sel');
    if (![...sel.options].some((o) => o.value === 'NUEVA EPS')) { const o = document.createElement('option'); o.value = 'NUEVA EPS'; o.textContent = 'NUEVA EPS'; sel.appendChild(o); }
    sel.value = 'NUEVA EPS';
    const f = document.getElementById('pa-form-clasico'); if (f) f.hidden = false;
  });
  await page.fill('#f-glosa', GLOSA);
  await page.fill('#f-factura', 'HUS0000487175');
  await page.fill('#f-rad', '2026-10-20');
  await page.fill('#f-rec', '2026-10-22');
  await espera(1500);
  await page.click('#btn-analizar');
  for (let i = 0; i < 240; i++) { if (await page.evaluate(() => typeof lastResult !== 'undefined' && !!lastResult)) break; await espera(500); }
  s.glosa_id = await page.evaluate(() => lastResult && lastResult.glosa_id);
  if (leyendo) await espera(leyendo);
  let ultimoToque = 0;
  const toque = async () => { ultimoToque = Date.now(); await page.mouse.wheel(0, 1); };
  await toque();
  const n0 = n.n;
  estado.version = V.b;
  for (const tope = Date.now() + 30000; !(await page.locator('#sds-version-aviso').count()); ) {
    if (Date.now() > tope) throw new Error('no salió el aviso de la versión nueva en 30 s');
    await espera(250);
    if (Date.now() - ultimoToque >= 2000) await toque();
  }
  const tapados = () => page.evaluate(() => {
    window.scrollTo(0, document.documentElement.scrollHeight);
    document.querySelectorAll('*').forEach((el) => { const cs = getComputedStyle(el); if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 5) el.scrollTop = el.scrollHeight; });
    const a = document.getElementById('sds-version-aviso');
    // Sin el aviso es que la página ya lo quitó para recargar: se dice claro.
    if (!a) return { sin_aviso: true };
    const r = a.getBoundingClientRect();
    const out = [];
    document.querySelectorAll('button, a.btn, [role="button"]').forEach((b) => {
      if (a.contains(b)) return;
      const q = b.getBoundingClientRect();
      if (!q.width || !q.height) return;
      const cx = q.left + q.width / 2, cy = q.top + q.height / 2;
      if (cx < r.left || cx > r.right || cy < r.top || cy > r.bottom) return;
      const encima = document.elementFromPoint(cx, cy);
      if (encima && a.contains(encima)) out.push((b.innerText || b.getAttribute('aria-label') || b.id || '').trim().slice(0, 40));
    });
    return { alto: Math.round(r.height), ancho: Math.round(r.width), tapados: out };
  });
  await toque();
  await espera(600);
  s.abierto = await tapados();
  await foto(page, 'dictamen_aviso_' + (ancho || 390) + '.png');
  const recarga = page.waitForEvent('load', { timeout: 120000 }).then(() => Date.now(), (e) => e);
  await toque();
  await page.click('#sds-version-minimizar');
  await espera(400);
  await toque();
  s.minimizado = await tapados();
  await foto(page, 'dictamen_minimizado_' + (ancho || 390) + '.png');
  s.recargar_visible = await page.isVisible('#sds-version-recargar');
  const horaDeLaRecarga = await recarga;
  if (horaDeLaRecarga instanceof Error) throw horaDeLaRecarga;
  s.espero = horaDeLaRecarga - ultimoToque >= INACTIVO_DICTAMEN;
  await page.waitForSelector('#app.show', { timeout: 120000 });
  await espera(1500);
  s.recargo = n.n === n0 + 1;
  s.caja_despues = await page.inputValue('#f-glosa');
  s.al_volver = await page.textContent('#sds-version-al-volver').catch(() => null);
  await foto(page, 'dictamen_al_volver_' + (ancho || 390) + '.png');
  await ctx.close();
  return s;
};
ESC.dictamen_escritorio = (nav) => ESC.dictamen_en_pantalla(nav, 1366, 768, INACTIVO_DICTAMEN + 1000);

(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  const salida = {};
  for (const nombre of Object.keys(ESC)) {
    if (SOLO.length && !SOLO.includes(nombre)) continue;
    try { salida[nombre] = await ESC[nombre](nav); } catch (e) { salida[nombre] = { fallo: String((e && e.stack) || e).slice(0, 800) }; }
  }
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String((e && e.stack) || e) })); });
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def trabajo_en_el_navegador(motor_de_prueba):
    carpeta = motor_de_prueba["carpeta"]
    fotos = os.environ.get("FOTOS_RECARGA", "")
    salida = _guion_en_el_navegador(
        motor_de_prueba, _NAVEGADOR_TRABAJO, "trabajo.js", str(carpeta), fotos
    )
    return salida


def _caso(salida: dict, nombre: str) -> dict:
    caso = salida.get(nombre)
    assert caso is not None, f"no corrió {nombre}"
    assert "fallo" not in caso, caso.get("fallo")
    assert caso.get("base"), f"{nombre}: la página no tomó la versión con la que abrió"
    return caso


def test_en_el_navegador_el_analisis_rechazado_no_borra_el_formulario(trabajo_en_el_navegador):
    """El motor dijo 422 y la persona lee el error: antes la página se recargaba
    a los 20 s y borraba la factura, las fechas y los PDF."""
    c = _caso(trabajo_en_el_navegador, "analisis_rechazado")
    assert "no pudo analizar" in c["error"]
    assert c["decision"]["recargar"] is False, c["decision"]
    assert c["espero"], "recargó con el formulario rechazado en pantalla"
    # Pasado el tope de inactividad recarga, y lo escrito vuelve.
    assert c["recargo"]
    assert c["despues"] == {
        "glosa": "TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE"
        " A LA PACTADA. VALOR OBJETADO: $ 85.000.",
        "factura": "HUS0000487175",
        "rad": "2026-10-20",
        "rec": "2026-10-22",
    }
    # Lo que no se puede guardar, se dice: el PDF hay que escogerlo otra vez.
    assert "Hay que volver a escoger el archivo «historia_clinica.pdf»" in c["al_volver"]


def test_en_el_navegador_el_oficio_rechazado_vuelve_con_su_fecha(trabajo_en_el_navegador):
    """La Pre-auditoría pone la hora de ahora al abrir: la del oficio vuelve
    como la escribió la persona (el plazo de 3 días hábiles se cuenta con ella)."""
    c = _caso(trabajo_en_el_navegador, "oficio_rechazado")
    assert "ya está registrado" in c["msg"]
    assert c["decision"]["recargar"] is False, c["decision"]
    assert c["espero"]
    assert c["recargo"]
    assert c["despues"] == {"rad": "FHUS-AS-I00877-26", "fecha": "2026-10-28T09:15"}


def test_en_el_navegador_la_importacion_masiva_espera(trabajo_en_el_navegador):
    c = _caso(trabajo_en_el_navegador, "importacion_masiva")
    assert (
        "la vista previa del lote de importación masiva, sin confirmar"
        in c["decision_preview"]["por"]
    )
    assert c["espero_preview"], "recargó con la vista previa sin confirmar"
    assert c["decision_lote"]["corriendo"] is True
    assert "el lote de importación masiva que está corriendo" in c["decision_lote"]["por"]
    assert c["espero_lote"], "recargó con el lote corriendo"
    assert c["recargo_al_terminar"], "terminó el lote y no recargó"


def test_en_el_navegador_importar_recepcion_espera(trabajo_en_el_navegador):
    c = _caso(trabajo_en_el_navegador, "importar_recepcion")
    assert c["decision"]["corriendo"] is True
    assert "la importación que se está procesando" in c["decision"]["por"]
    assert c["espero"], "recargó con la importación procesándose"
    assert c["recargo_al_terminar"], (
        f"terminó la importación y no recargó; la página esperaba: {c.get('decision_final')}"
    )


def test_en_el_navegador_un_archivo_soltado_cuenta(trabajo_en_el_navegador):
    c = _caso(trabajo_en_el_navegador, "archivo_soltado")
    assert c["archivo"] == "HOJA_TRABAJO_NUEVA_EPS.xlsx"
    assert c["decision"]["recargar"] is False, c["decision"]
    assert "volver a escoger el archivo «HOJA_TRABAJO_NUEVA_EPS.xlsx»" in c["aviso"]
    assert c["espero"]


@pytest.mark.parametrize("caso", ["dictamen_en_pantalla", "dictamen_escritorio"])
def test_en_el_navegador_el_aviso_no_tapa_botones(trabajo_en_el_navegador, caso):
    """«Ver detalle» del piloto automático quedaba debajo del aviso (390 y 1366 px)."""
    c = _caso(trabajo_en_el_navegador, caso)
    assert c["glosa_id"], "no salió el dictamen"
    for momento in ("abierto", "minimizado"):
        assert not c[momento].get("sin_aviso"), (
            f"{momento}: al medir ya no estaba el aviso. La página lo quitó para "
            "recargar, porque pasó el tope sin que nadie la tocara."
        )
    assert c["abierto"]["tapados"] == [], c["abierto"]
    assert c["minimizado"]["tapados"] == [], c["minimizado"]
    assert c["minimizado"]["alto"] <= 48, c["minimizado"]
    assert not c["recargar_visible"]
    assert c["espero"]


@pytest.mark.parametrize("caso", ["dictamen_en_pantalla", "dictamen_escritorio"])
def test_en_el_navegador_la_glosa_ya_analizada_no_vuelve_a_la_caja(trabajo_en_el_navegador, caso):
    c = _caso(trabajo_en_el_navegador, caso)
    assert c["recargo"], "no recargó pasado el tope de inactividad"
    assert c["caja_despues"] == "", "la glosa ya analizada volvió como «sin enviar»"
    assert re.search(
        r"La glosa #\d+ que estaba en pantalla quedó guardada: ábrala en «Mis glosas»",
        c["al_volver"] or "",
    ), c["al_volver"]
