r"""Robot que baja de FACTRAMED (NUEVA EPS) el certificado de radicación de cada lote.

QUÉ ES
------
Lo pidió Yesid el 03-12-2026: «necesitamos entrar a la pagina a descargar unos
radicados todos lo que se tengan de 2025 a la fecha, en radicacion buscamos - mis
radicaciones - lote a lote vamos a ir donde dice resumen - luego acciones y descargar
certificado y vamos armando los pdf por carpetas con el numero del lote». Mandó los
pantallazos del camino y el certificado del lote 657906. Después pidió el consolidado
en Excel: lote, número de radicado, número de factura y valor radicado
(consolidar_certificados_nueva_eps.py).

En el portal https://neps.auditoriavco.com/cuentas/ hace lo mismo que una persona:
  1. Usted entra en la ventana del robot con el usuario y la clave de una de las
     cuentas. El robot no escribe, no lee y no guarda claves. Atiende el aviso
     «Confirmo lectura».
  2. Radicación → Mis Radicaciones. Filtra mes por mes, desde el 01-01-2025 hasta hoy,
     y anota todos los lotes de la tabla, con todas sus páginas. Si el portal no deja
     un mes entero, o la tabla llega a 1.000 lotes, parte el mes en dos.
     El último día de cada mes se pide además aparte, con un filtro de dos días: el
     03-12-2026, con las tres cuentas listadas, ningún lote caía en el último día de
     ningún mes, que es lo que pasa si el «Hasta» del portal no incluye ese día. El
     robot dice al final si el portal lo incluye o no, según lo que el portal devolvió.
  3. Lote por lote: «Resumen» → «Acciones» → «Descargar certificado». Guarda el PDF en
     una carpeta con el número del lote:
         <carpeta>\657906\Certificado_Radicacion_657906_<guid>.pdf
     Comprueba que el PDF sea un PDF y que sea de ese lote.
  4. Al final arma el consolidado en Excel en la misma carpeta.

NO GUARDA NADA EN EL PORTAL: solo consulta y descarga.

Lo más lento es el paso 3. Después de dos lotes bajados con el botón, si la dirección
de la descarga lleva el código del lote (el guid), el robot la pide directo para los
demás lotes, sin abrir cada «Resumen». Es la misma dirección que pide el botón, y cada
PDF se comprueba igual. Si algo no cuadra, vuelve al botón. Con --sin-atajo usa siempre
el botón.

SI SE CORTA
-----------
El mismo comando sigue donde iba. Lo ya bajado no se vuelve a bajar: el avance va en
<carpeta>\_robot\avance_<cuenta>.json, y un lote con su certificado en la carpeta cuenta
como hecho, venga de la cuenta que venga. Los meses ya revisados no se vuelven a
filtrar, salvo el mes en curso.

Si el portal cierra la sesión, el robot espera hasta 5 minutos a que usted vuelva a
entrar en la ventana. Si el portal deja de contestar (tiene ventanas de mantenimiento de
12:00 a 12:30 y de 5:00 a 5:30), hace pausas de 10 minutos y sigue.

Las tres cuentas pueden correr al mismo tiempo, cada una en su ventana: cada lote tiene
su propia carpeta.

CÓMO SE CORRE
-------------
Con DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd (doble clic, sesión normal, sin
administrador), que instala lo que falte y muestra el menú. O en PowerShell, parado en
la carpeta del robot:

    py descargar_certificados_nueva_eps.py --piloto
    py descargar_certificados_nueva_eps.py --todos
    py descargar_certificados_nueva_eps.py --lotes 657906,657921
    py descargar_certificados_nueva_eps.py --consolidar

Necesita, en la misma carpeta: consolidar_certificados_nueva_eps.py y
responder_glosas_nueva_eps.py (del que usa la entrada al portal y las esperas).
Lo que baja va a D:\USUARIO CARTERA\Documents\NUEVA EPS CERTIFICADOS DE RADICACION\.
En un PC sin esa carpeta va a Documentos\NUEVA EPS CERTIFICADOS DE RADICACION\.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import importlib.util
import json
import logging
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import unquote

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:  # corre suelto, desde cualquier carpeta
    sys.path.insert(0, str(_AQUI))

import consolidar_certificados_nueva_eps as cons  # noqa: E402
import responder_glosas_nueva_eps as nep  # noqa: E402
from responder_glosas_nueva_eps import ErrorPortal, PlaywrightError  # noqa: E402

VERSION = "03-12-2026-E"

PORTAL_BASE = nep.PORTAL_BASE
RUTA_ENTRADA = "/cuentas/"
RUTA_MIS_RADICACIONES = "/cuentas/Radicacion/Index"
# Así, con las dos barras, la trae el portal (pantallazo del 03-12-2026).
RUTA_RESUMEN = "/cuentas//Radicacion/ResumenRadicadoMasivo/"
MENU_MIS_RADICACIONES = "Mis Radicaciones"
TEXTO_ACCIONES = "Acciones"
TEXTO_CERTIFICADO = "Descargar certificado"
DESDE_POR_DEFECTO = date(2025, 1, 1)

ESPERA_A_MANO_S = 300.0
ESPERA_PANTALLA_S = 45.0
ESPERA_TABLA_S = 90.0
ESPERA_DESCARGA_S = 120.0
ESPERA_SIN_PEDIDO_S = 12.0  # si al oprimir no sale ninguna petición, no hay certificado
TOPE_SOSPECHOSO = 1000
MAX_PAGINAS = 300
MAX_FALLAS_SEGUIDAS = 5
PAUSA_TRAS_FALLAS_S = 600.0
MAX_PAUSAS = 4
MAX_DIAGNOSTICOS = 5
MESES_ATRAS_PILOTO = 24
DIAS_MINIMOS = 1  # un periodo de un solo día ya no se parte

BAJADO = "BAJADO"
YA_ESTABA = "YA_ESTABA"
SIN_CERTIFICADO = "SIN_CERTIFICADO"
ERROR = "ERROR"
HECHOS = {BAJADO, YA_ESTABA}

# Peticiones del portal que corren solas (avisos, campana): no cuentan como respuesta
# al botón.
RE_PETICION_DE_FONDO = re.compile(
    r"signalr|/hub|notifica|heartbeat|keepalive|ping|poll|analytics|google|hotjar|"
    r"\.(?:png|jpe?g|gif|svg|woff2?|ttf|css)(?:\?|$)",
    re.I,
)

logger = logging.getLogger("responder_nueva_eps.certificados")

# Sin pdfplumber el robot baja igual; lo que no hace es leer cada certificado al bajarlo.
HAY_LECTOR_DE_PDF = importlib.util.find_spec("pdfplumber") is not None


class Parar(Exception):
    """Se detiene la corrida. Lo ya bajado queda; el mismo comando sigue después."""


class SesionCerrada(Exception):
    """El portal volvió a la página de entrada en medio de un paso."""


def url_portal(ruta: str) -> str:
    return PORTAL_BASE.rstrip("/") + ruta


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def duracion(segundos: float) -> str:
    segundos = max(0, int(round(segundos)))
    if segundos < 60:
        return f"{segundos} s"
    minutos = segundos // 60
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60} h {minutos % 60:02d} min"


def nombre_seguro(texto: str, defecto: str = "CUENTA") -> str:
    limpio = re.sub(r"[^A-Za-z0-9._-]+", "_", (texto or "").strip()).strip("._-")
    return limpio[:40] or defecto


# ─── Los periodos ───────────────────────────────────────────────────────────


def meses(desde: date, hasta: date) -> list[tuple[date, date]]:
    """Del `desde` al `hasta`, un pedazo por mes calendario."""
    periodos: list[tuple[date, date]] = []
    inicio = desde
    while inicio <= hasta:
        siguiente = date(inicio.year + inicio.month // 12, inicio.month % 12 + 1, 1)
        fin = min(siguiente - timedelta(days=1), hasta)
        periodos.append((inicio, fin))
        inicio = fin + timedelta(days=1)
    return periodos


def partir(inicio: date, fin: date) -> list[tuple[date, date]]:
    mitad = inicio + (fin - inicio) // 2
    return [(inicio, mitad), (mitad + timedelta(days=1), fin)]


# «5/11/2026 7:45:15 a. m.» (Mis Radicaciones: día/mes/año) → datetime. Vive en el
# consolidado, que también lee esa fecha para los lotes de certificado vacío.
fecha_del_portal = cons.fecha_del_portal


def leer_fecha_argumento(texto: str) -> date:
    for formato in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        with contextlib.suppress(ValueError):
            return datetime.strptime(texto.strip(), formato).date()
    raise argparse.ArgumentTypeError(f"fecha no válida: {texto!r} (use DD-MM-AAAA)")


# ─── El avance ──────────────────────────────────────────────────────────────


class Avance:
    """Lo que se sabe de cada lote de una cuenta, para seguir donde iba."""

    def __init__(self, ruta: Path, cuenta: str) -> None:
        self.ruta = ruta
        self.datos: dict[str, Any] = {"cuenta": cuenta, "lotes": {}, "meses": {}, "atajo": {}}
        with contextlib.suppress(OSError, ValueError):
            guardado = json.loads(ruta.read_text(encoding="utf-8"))
            if isinstance(guardado, dict):
                self.datos.update(guardado)
        self.datos["version"] = VERSION

    @property
    def lotes(self) -> dict[str, dict]:
        return self.datos["lotes"]

    def anotar_listado(self, filas: list[dict]) -> int:
        nuevos = 0
        for fila in filas:
            lote = fila["lote"]
            registro = self.lotes.setdefault(lote, {"lote": lote, "estado": ""})
            if not registro.get("estado"):
                nuevos += 1
            for clave in ("fecha", "cantidad", "total", "href", "guid"):
                if fila.get(clave):
                    registro[clave] = fila[clave]
        return nuevos

    def mes_listado(self, inicio: date, fin: date, cuantos: int) -> None:
        self.datos["meses"][f"{inicio:%Y-%m}"] = {
            "desde": inicio.isoformat(),
            "hasta": fin.isoformat(),
            "lotes": cuantos,
            "cuando": datetime.now().isoformat(timespec="seconds"),
            "ultimo_dia_aparte": True,
        }

    def falta_listar(self, inicio: date, fin: date) -> bool:
        """Un mes se vuelve a filtrar si no se ha revisado hasta `fin`, si se revisó antes
        de que terminara (el mes en curso: puede haber lotes nuevos), o si lo revisó una
        versión que no pedía aparte el último día: si el «Hasta» del portal no incluye
        ese día, a ese mes le faltan los lotes de su último día."""
        visto = self.datos["meses"].get(f"{inicio:%Y-%m}")
        if not visto or visto.get("hasta", "") < fin.isoformat():
            return True
        if not visto.get("ultimo_dia_aparte"):
            return True
        return visto.get("cuando", "") < (fin + timedelta(days=1)).isoformat()

    def marcar(self, lote: str, estado: str, **datos: Any) -> None:
        registro = self.lotes.setdefault(lote, {"lote": lote})
        registro.update(datos)
        registro["estado"] = estado
        registro["cuando"] = datetime.now().isoformat(timespec="seconds")

    def guardar(self) -> None:
        self.datos["actualizado"] = datetime.now().isoformat(timespec="seconds")
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_name(self.ruta.name + ".tmp")
        temporal.write_text(json.dumps(self.datos, ensure_ascii=False, indent=1), encoding="utf-8")
        temporal.replace(self.ruta)


def orden_de_lotes(registros: list[dict]) -> list[dict]:
    """Del más viejo al más nuevo: por la fecha de Mis Radicaciones y el número."""

    def clave(r: dict) -> tuple:
        cuando = fecha_del_portal(r.get("fecha", "")) or datetime.max
        return (cuando, int(r["lote"]) if str(r["lote"]).isdigit() else 0)

    return sorted(registros, key=clave)


# ─── El portal: entrada y Mis Radicaciones ──────────────────────────────────

JS_USUARIO_ESCRITO = r"""() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  if (![...document.querySelectorAll("input[type='password']")].some(vis)) return null;
  const campo = [...document.querySelectorAll("input[type='text'], input[type='email'], input:not([type])")]
    .filter(vis).find(i => !/buscar|search/i.test((i.name || '') + (i.id || '') + (i.placeholder || '')));
  return campo ? (campo.value || '').trim() : '';
}"""

JS_HAY_FILTRO = r"""() => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const boton = [...document.querySelectorAll('button, input[type=submit], input[type=button], a')]
    .some(b => vis(b) && norm(b.innerText || b.value || b.textContent) === 'FILTRAR');
  const fechas = [...document.querySelectorAll('input')].filter(vis).length >= 2;
  return boton && fechas;
}"""

JS_PONER_FECHAS = r"""([desde, hasta]) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ').replace(/[:\s]+$/, '').trim().toUpperCase();
  const campoDe = (rotulo, re) => {
    for (const l of document.querySelectorAll('label')) {
      if (norm(l.textContent) !== rotulo) continue;
      if (l.htmlFor) { const el = document.getElementById(l.htmlFor); if (el && el.tagName === 'INPUT') return el; }
      const dentro = l.querySelector('input'); if (dentro) return dentro;
    }
    const rotulos = [...document.querySelectorAll('label, span, div, p, td, th, strong, b, h5, h6')]
      .filter(e => norm(e.textContent) === rotulo);
    for (const e of rotulos) {
      const dentro = e.querySelector('input:not([type=hidden])');
      if (dentro) return dentro;
      const sigue = document.evaluate('following::input[not(@type="hidden")][1]', e, null,
        XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
      if (sigue) return sigue;
    }
    return [...document.querySelectorAll('input:not([type=hidden])')]
      .find(i => re.test(i.id || '') || re.test(i.name || '')) || null;
  };
  const poner = (el, iso) => {
    const [a, m, d] = iso.split('-');
    let valor;
    if (el.type === 'date') valor = iso;
    else if (el.type === 'datetime-local') valor = iso + 'T00:00';
    else if (/^\d{4}-\d{2}-\d{2}/.test(el.value || '')) valor = iso;
    else valor = `${d}/${m}/${a}`;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    el.focus();
    setter.call(el, valor);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
    el.blur();
    try { if (window.jQuery) window.jQuery(el).trigger('change'); } catch (e) {}
    return {tipo: el.type, valor: el.value, pedido: valor, campo: el.id || el.name || ''};
  };
  const de = campoDe('DESDE', /desde|inicio|inicial|from/i);
  const ha = campoDe('HASTA', /hasta|final|^fin|to$/i);
  if (!de) return {ok: false, motivo: 'no encontré el campo «Desde»'};
  if (!ha) return {ok: false, motivo: 'no encontré el campo «Hasta»'};
  if (de === ha) return {ok: false, motivo: '«Desde» y «Hasta» resultaron el mismo campo'};
  const r1 = poner(de, desde), r2 = poner(ha, hasta);
  return {ok: r1.valor === r1.pedido && r2.valor === r2.pedido, desde: r1, hasta: r2};
}"""

_JS_TABLA_LOTES = r"""
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const $ = window.jQuery;
  const esDT = t => { try { return !!($ && $.fn && $.fn.dataTable && $.fn.dataTable.isDataTable(t)); } catch (e) { return false; } };
  const candidatas = [...document.querySelectorAll('table')]
    .filter(t => [...t.querySelectorAll('thead th')].some(th => /lote/i.test(norm(th.textContent))));
  const tabla = candidatas.find(esDT) || candidatas.find(t => t.querySelector('tbody tr td')) || candidatas[0];
"""

JS_INFO_LOTES = (
    "() => {"
    + _JS_TABLA_LOTES
    + r"""
  const r = {hay_tabla: !!tabla, hay_api: false, server_side: null, total: null,
             listo: document.readyState === 'complete'};
  if (tabla && esDT(tabla)) {
    try {
      const pi = $(tabla).DataTable().page.info();
      r.hay_api = true; r.server_side = !!pi.serverSide; r.total = pi.recordsDisplay;
    } catch (e) { r.error = String(e); }
  }
  return r;
}"""
)

JS_LOTES_TODOS = (
    "(largo) => {"
    + _JS_TABLA_LOTES
    + r"""
  if (!tabla || !esDT(tabla)) return false;
  const dt = $(tabla).DataTable();
  dt.search('');
  dt.page.len(largo).draw(false);
  return true;
}"""
)

JS_LOTES_SIGUIENTE = (
    "() => {"
    + _JS_TABLA_LOTES
    + r"""
  if (!tabla || !esDT(tabla)) return false;
  const dt = $(tabla).DataTable(); const pi = dt.page.info();
  if (pi.page >= pi.pages - 1) return false;
  dt.page('next').draw('page');
  return true;
}"""
)

JS_FILAS_LOTES = r"""() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const guidRe = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
  const out = [];
  for (const t of document.querySelectorAll('table')) {
    const ths = [...t.querySelectorAll('thead th')].map(th => norm(th.textContent));
    const idx = re => ths.findIndex(h => re.test(h));
    const iLote = idx(/lote/i);
    if (iLote < 0) continue;
    const iFecha = idx(/fecha/i), iCant = idx(/cantidad/i), iTotal = idx(/total|valor/i);
    for (const tr of t.querySelectorAll('tbody tr')) {
      const tds = [...tr.children].filter(c => c.tagName === 'TD');
      if (tds.length <= iLote) continue;
      const celda = i => (i >= 0 && i < tds.length) ? norm(tds[i].innerText || tds[i].textContent) : '';
      const lote = celda(iLote).replace(/\D/g, '');
      if (!lote) continue;
      const botones = [...tr.querySelectorAll('a, button')];
      const boton = botones.find(b => /resumen/i.test(norm(b.innerText || b.textContent)))
        || botones.find(b => /Resumen/i.test(b.getAttribute('href') || ''));
      let href = boton && boton.href && !/^javascript:|#$/.test(boton.getAttribute('href') || '') ? boton.href : '';
      if (boton && !href) {
        const m = (boton.getAttribute('onclick') || '').match(/['"]([^'"]*Resumen[^'"]*)['"]/i);
        if (m) href = new URL(m[1], location.href).href;
      }
      let guid = '';
      const fuentes = [href];
      if (boton) for (const a of boton.attributes) fuentes.push(a.value);
      fuentes.push(tr.innerHTML);
      for (const f of fuentes) { const m = (f || '').match(guidRe); if (m) { guid = m[0].toLowerCase(); break; } }
      out.push({lote, fecha: celda(iFecha), cantidad: celda(iCant), total: celda(iTotal),
                href, guid, hay_resumen: !!boton});
    }
  }
  return out;
}"""

JS_ITEM_CERTIFICADO = r"""(texto) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const t = norm(texto);
  const el = [...document.querySelectorAll('a, button, [role="menuitem"]')]
    .find(e => norm(e.innerText || e.textContent) === t);
  if (!el) {
    const opciones = [...document.querySelectorAll('.dropdown-menu a, .dropdown-menu button')]
      .map(e => (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim()).filter(Boolean);
    return {hay: false, opciones: opciones.slice(0, 20)};
  }
  const atributos = {};
  for (const a of el.attributes) atributos[a.name] = (a.value || '').slice(0, 300);
  const apagado = !!el.disabled || /\bdisabled\b/.test(el.className || '') ||
    el.getAttribute('aria-disabled') === 'true';
  return {hay: true, etiqueta: el.tagName, href: el.href || '', atributos, apagado};
}"""

JS_CLIC_CERTIFICADO = r"""(texto) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const el = [...document.querySelectorAll('a, button, [role="menuitem"]')]
    .find(e => norm(e.innerText || e.textContent) === norm(texto));
  if (!el) return false;
  el.click();
  return true;
}"""

JS_BLOB_A_BASE64 = r"""async (url) => {
  const r = await fetch(url);
  const b = new Uint8Array(await r.arrayBuffer());
  let s = '';
  for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
  return btoa(s);
}"""


def hay_sesion(page: Any) -> bool:
    try:
        return bool(page.evaluate(nep.JS_HAY_SESION, MENU_MIS_RADICACIONES))
    except PlaywrightError as e:
        if nep._cerrada(e):
            raise
        return False


def pide_clave(page: Any) -> bool:
    try:
        return bool(page.evaluate(nep.JS_PIDE_CLAVE))
    except PlaywrightError as e:
        if nep._cerrada(e):
            raise
        return False


def esperar_entrada(page: Any, segundos: float | None = None) -> str | None:
    """El auditor entra en la ventana del robot. Devuelve el usuario que escribió (para el
    nombre del avance), "" si no se alcanzó a leer, o None si no entró a tiempo."""
    segundos = ESPERA_A_MANO_S if segundos is None else segundos
    visto = {"usuario": ""}

    def adentro() -> bool:
        if hay_sesion(page):
            return True
        with contextlib.suppress(PlaywrightError):
            usuario = page.evaluate(JS_USUARIO_ESCRITO)
            if usuario:
                visto["usuario"] = usuario
        return False

    logger.info(
        "   Entre usted al portal en la ventana del navegador: escriba el usuario y la clave "
        f"y oprima «Ingresar». Lo espero hasta {int(segundos // 60) or 1} minuto(s)."
    )
    with contextlib.suppress(PlaywrightError):
        page.bring_to_front()
    if nep._esperar(page, adentro, segundos, "esperando que usted entre al portal"):
        logger.info("   Adentro.")
        return visto["usuario"]
    return None


def entrar(page: Any) -> str:
    """Abre la página de entrada y espera a que el auditor entre. Devuelve el usuario."""
    logger.info("Abriendo el portal FACTRAMED …")
    nep._ir(page, url_portal(RUTA_ENTRADA))
    if hay_sesion(page):
        logger.info("   Ya había una sesión abierta.")
        usuario = ""
    else:
        usuario = esperar_entrada(page)
        if usuario is None:
            raise Parar(
                "No se entró al portal a tiempo. Vuelva a correr el robot y entre con el "
                "usuario y la clave en la ventana del navegador."
            )
    nep.atender_aviso(page)
    return usuario


def volver_a_entrar(page: Any) -> None:
    logger.warning("   El portal pide entrar otra vez: se cerró la sesión.")
    if esperar_entrada(page) is None:
        raise Parar(
            "El portal cerró la sesión y nadie volvió a entrar en 5 minutos. Lo ya bajado "
            "quedó guardado: corra el mismo comando y sigue donde iba."
        )
    nep.atender_aviso(page, 3)


def ir_a_mis_radicaciones(page: Any) -> None:
    href = nep._evaluar(page, nep.JS_HREF_MENU, MENU_MIS_RADICACIONES) or url_portal(
        RUTA_MIS_RADICACIONES
    )
    nep._ir(page, href)
    if pide_clave(page):
        volver_a_entrar(page)
        nep._ir(page, href)
    nep.atender_aviso(page, 2)
    if not nep._esperar(
        page,
        lambda: nep._evaluar(page, JS_HAY_FILTRO),
        ESPERA_PANTALLA_S,
        "esperando Mis Radicaciones",
    ):
        raise ErrorPortal(
            "No abrió «Mis Radicaciones»: no aparecen las fechas «Desde» y «Hasta» con el "
            "botón «Filtrar»."
        )


# ─── La tabla de lotes ──────────────────────────────────────────────────────


def _tabla_lista(page: Any) -> bool:
    info = nep._evaluar(page, JS_INFO_LOTES) or {}
    return bool(info.get("listo") and info.get("hay_tabla"))


def leer_lotes(page: Any) -> tuple[list[dict], dict]:
    """Todas las filas de la tabla de lotes, no solo la primera página."""
    info = nep._evaluar(page, JS_INFO_LOTES) or {}
    filas: dict[str, dict] = {}

    def juntar() -> None:
        for fila in nep._evaluar(page, JS_FILAS_LOTES) or []:
            filas.setdefault(fila["lote"], fila)

    if info.get("hay_api") and not info.get("server_side"):
        info["modo"] = "la tabla trae todo: se mostró en una sola página"
        nep._evaluar(page, JS_LOTES_TODOS, -1)
        nep._esperar_quieta(page)
        juntar()
    elif info.get("hay_api"):
        info["modo"] = "el servidor pagina: página por página, de a 100"
        antes, avisos = nep._estado_tabla(page), nep.avisos_visibles(page)
        nep._evaluar(page, JS_LOTES_TODOS, 100)
        nep._esperar_cambio(page, antes, avisos, ESPERA_TABLA_S, "esperando la tabla")
        nep._esperar_quieta(page)
        for _ in range(MAX_PAGINAS):
            juntar()
            antes, avisos = nep._estado_tabla(page), nep.avisos_visibles(page)
            if not nep._evaluar(page, JS_LOTES_SIGUIENTE):
                break
            nep._esperar_cambio(page, antes, avisos, ESPERA_TABLA_S, "esperando la página")
            nep._esperar_quieta(page)
    else:
        info["modo"] = "página por página, con el botón «Siguiente»"
        for _ in range(MAX_PAGINAS):
            juntar()
            antes, avisos = nep._estado_tabla(page), nep.avisos_visibles(page)
            if not nep._evaluar(page, nep.JS_SIGUIENTE_BOTON):
                break
            if not nep._esperar_cambio(page, antes, avisos, ESPERA_TABLA_S, "esperando la página"):
                break
            nep._esperar_quieta(page)
    total = info.get("total")
    if isinstance(total, int) and total != len(filas):
        logger.warning(
            f"   OJO: la tabla dice {total} lotes y se leyeron {len(filas)}. Se sigue con los "
            "leídos; el informe lo deja anotado."
        )
        info["no_cuadra"] = True
    return list(filas.values()), info


# Lo que diría el portal si no deja filtrar un periodo tan largo.
RE_AVISO_DE_RANGO = re.compile(
    r"rango|no\s+puede\s+(?:ser\s+)?(?:mayor|superior|superar|exceder)|\d+\s*d[ií]as"
    r"|m[aá]ximo|excede|supera",
    re.I,
)
# Los carteles fijos del portal (pantallazos del 03-12-2026): están en todas las
# páginas y no son la respuesta a «Filtrar», aunque hablen de fechas.
RE_AVISO_FIJO = re.compile(
    r"Recuerde\s+que\s+FACTRAMED|Estimado\s+prestador|Se[ñn]or\s+Prestador"
    r"|ventana\s+de\s+actualizaci",
    re.I,
)


def avisos_nuevos(page: Any) -> list[str]:
    """Los carteles que aparecieron después de marcar los que había (JS_MARCAR_AVISOS),
    sin los fijos del portal. Un cartel igual a uno anterior, pero puesto otra vez,
    cuenta como nuevo."""
    return [
        a for a in nep._evaluar(page, nep.JS_AVISOS_SIN_MARCA) or [] if not RE_AVISO_FIJO.search(a)
    ]


def dia_de(fila: dict) -> date | None:
    """El día del lote, según la fecha que muestra Mis Radicaciones."""
    cuando = fecha_del_portal(fila.get("fecha", ""))
    return cuando.date() if cuando is not None else None


@dataclass
class Filtrado:
    inicio: date
    fin: date
    filas: list[dict]
    info: dict
    aviso: str = ""
    respondio: bool = True  # la tabla cambió (o salió un aviso) después de «Filtrar»
    hasta: date | None = None  # lo que se escribió en «Hasta»: `fin` o el día siguiente

    @property
    def tope(self) -> date:
        return self.hasta or self.fin

    def fuera_del_periodo(self) -> list[str]:
        """Los lotes cuya fecha de Mis Radicaciones cae fuera de lo que se filtró: si los
        hay, el portal no aplicó el filtro (por ejemplo, una fecha fuera de lo que deja
        el campo, que el navegador ataja sin decir nada en la página)."""
        return [
            fila["lote"]
            for fila in self.filas
            if dia_de(fila) is not None and not (self.inicio <= dia_de(fila) <= self.tope)
        ]

    @property
    def portal_no_deja(self) -> bool:
        return bool(self.aviso and RE_AVISO_DE_RANGO.search(self.aviso))


def filtrar(page: Any, inicio: date, fin: date, hasta: date | None = None) -> Filtrado:
    """Filtra Mis Radicaciones y lee toda la tabla. `hasta` es lo que se escribe en el
    campo «Hasta», si no es `fin` (ver `filtrar_el_ultimo_dia`)."""
    hasta = hasta or fin
    if not nep._evaluar(page, JS_HAY_FILTRO):
        # El filtro anterior dejó otra pantalla (un error del portal): se vuelve a entrar.
        ir_a_mis_radicaciones(page)
    puesto = nep._evaluar(page, JS_PONER_FECHAS, [inicio.isoformat(), hasta.isoformat()]) or {}
    if not puesto.get("ok"):
        motivo = puesto.get("motivo") or (
            f"quedaron «{(puesto.get('desde') or {}).get('valor', '')}» y "
            f"«{(puesto.get('hasta') or {}).get('valor', '')}»"
        )
        raise ErrorPortal(f"No pude poner las fechas en «Desde» y «Hasta»: {motivo}.")
    nep.atender_aviso(page, 0)  # si el portal volvió a sacar «Confirmo lectura»
    boton = nep._primer_visible(
        page.locator(
            "button:has-text('Filtrar'), input[type='submit'][value*='Filtrar' i], "
            "input[type='button'][value*='Filtrar' i], a:has-text('Filtrar')"
        )
    )
    if boton is None:
        raise ErrorPortal("No encontré el botón «Filtrar» en Mis Radicaciones.")
    nep._evaluar(page, nep.JS_MARCAR_AVISOS)
    antes = nep._estado_tabla(page)
    boton.click(no_wait_after=True)

    def respondio() -> bool:
        return nep._tabla_cambio(antes, nep._estado_tabla(page)) or bool(avisos_nuevos(page))

    respuesta = nep._esperar(
        page,
        respondio,
        ESPERA_TABLA_S,
        f"esperando los lotes de {inicio:%d-%m-%Y} a {hasta:%d-%m-%Y}",
    )
    if pide_clave(page):
        raise SesionCerrada()
    nep._esperar(page, lambda: _tabla_lista(page), ESPERA_TABLA_S, "esperando la tabla")
    nep._esperar_quieta(page)
    aviso = " | ".join(avisos_nuevos(page))
    filas, info = leer_lotes(page)
    if pide_clave(page):
        raise SesionCerrada()
    return Filtrado(inicio, fin, filas, info, aviso, respondio=bool(respuesta), hasta=hasta)


def filtrar_el_ultimo_dia(page: Any, fin: date, dudas: list[str]) -> list[dict]:
    """Los lotes del último día del periodo, pedidos aparte: de `fin` al día siguiente.

    El 03-12-2026, con las tres cuentas listadas (7.671 lotes en 46 meses), ningún lote
    caía en el último día de ningún mes, ni en ese mismo día; el día 1 traía hasta 65. Es
    lo que pasa si el «Hasta» del portal compara contra las 00:00 de ese día y lo deja
    por fuera: filtrando del 1 al 31, los lotes del 31 no salen en ningún mes.

    El filtro del mes se deja como siempre funcionó en el portal, y el último día se pide
    con este filtro corto, de dos días. No se alarga el del mes: un rango de 32 días nunca
    se le ha pedido al portal, y no se sabe si lo acepta o si devuelve menos sin avisar.
    Si el «Hasta» sí incluye su día, aquí llegan otra vez los lotes de `fin` y los del día
    siguiente; se anotan una sola vez.

    Si el día siguiente es mañana y el portal no lo acepta, no hay cómo pedir los de hoy:
    salen al correr otro día."""
    de_mas = fin + timedelta(days=1)
    motivo = ""
    filtrado: Filtrado | None = None
    try:
        filtrado = filtrar(page, fin, fin, hasta=de_mas)
    except ErrorPortal as e:
        motivo = str(e)
    if filtrado is not None:
        if filtrado.aviso:
            motivo = f"el portal dijo «{filtrado.aviso}»"
        elif not filtrado.respondio:
            motivo = "el portal no respondió a «Filtrar»"
        elif not filtrado.info.get("hay_tabla"):
            motivo = "no apareció la tabla de lotes"
    if motivo:
        if de_mas > date.today():
            logger.info(
                f"   El portal no aceptó filtrar hasta mañana ({motivo}). Si su «Hasta» no "
                "incluye el día, los lotes de hoy salen al correr otro día."
            )
        else:
            logger.warning(f"   No pude filtrar aparte el {fin:%d-%m-%Y} ({motivo}).")
            dudas.append(f"no se pudo filtrar aparte el {fin:%d-%m-%Y}: {motivo}")
        # Lo que haya dejado en la pantalla ese filtro (un cartel, otra página) no puede
        # estorbar el filtro que sigue.
        ir_a_mis_radicaciones(page)
        return []
    fuera = filtrado.fuera_del_periodo()
    if fuera:
        logger.warning(
            f"   Al filtrar aparte el {fin:%d-%m-%Y}, la tabla trae {len(fuera)} lote(s) de "
            "otras fechas. Se anotan igual, y el mes se vuelve a revisar."
        )
        dudas.append(
            f"al filtrar aparte el {fin:%d-%m-%Y} la tabla trajo lotes de otras fechas "
            f"({', '.join(fuera[:5])})"
        )
    if filtrado.info.get("no_cuadra"):
        dudas.append(f"al filtrar aparte el {fin:%d-%m-%Y} la tabla no cuadró")
    return filtrado.filas


def listar_periodo(page: Any, inicio: date, fin: date, dudas: list[str]) -> list[dict]:
    """Los lotes del periodo, con su último día pedido aparte (`filtrar_el_ultimo_dia`).
    Si el portal no deja un periodo tan largo, o la tabla llega al tope (puede que no los
    muestre todos), lo parte en dos. Lo que deje dudas (un aviso que no se esperaba, o
    una tabla que no cuadra) se anota en `dudas`."""
    filtrado = filtrar(page, inicio, fin)
    largo = (fin - inicio).days + 1
    if largo > DIAS_MINIMOS and (filtrado.portal_no_deja or len(filtrado.filas) >= TOPE_SOSPECHOSO):
        razon = (
            f"el portal dijo «{filtrado.aviso}»"
            if filtrado.portal_no_deja
            else f"la tabla llegó a {_miles(len(filtrado.filas))} lotes"
        )
        logger.info(f"   Del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} {razon}: lo parto en dos.")
        filas: list[dict] = []
        for a, b in partir(inicio, fin):
            filas.extend(listar_periodo(page, a, b, dudas))
        return filas
    if filtrado.portal_no_deja:
        raise ErrorPortal(f"El portal no deja filtrar el {inicio:%d-%m-%Y}: «{filtrado.aviso}»")
    if filtrado.aviso:
        logger.warning(f"   El portal dijo: «{filtrado.aviso}»")
        dudas.append(f"del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} el portal dijo «{filtrado.aviso}»")
    if filtrado.info.get("no_cuadra"):
        dudas.append(f"del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} la tabla no cuadró")
    if not filtrado.info.get("hay_tabla"):
        # El portal contestó con otra cosa (un error): cero lotes leídos no son cero lotes.
        logger.warning(
            f"   Al filtrar del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} no apareció la tabla de lotes."
        )
        dudas.append(f"del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} no apareció la tabla de lotes")
    if not filtrado.respondio:
        logger.warning(f"   La tabla no cambió al filtrar del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y}.")
        dudas.append(f"del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} el portal no respondió a «Filtrar»")
    fuera = filtrado.fuera_del_periodo()
    if fuera:
        logger.warning(
            f"   La tabla trae {len(fuera)} lote(s) de otras fechas: parece que el portal no "
            "aplicó el filtro. Se anotan igual, y el mes se vuelve a revisar."
        )
        dudas.append(
            f"del {inicio:%d-%m-%Y} al {fin:%d-%m-%Y} la tabla trajo lotes de otras fechas "
            f"({', '.join(fuera[:5])})"
        )
    return filtrado.filas + filtrar_el_ultimo_dia(page, fin, dudas)


class PistaDelHasta:
    """Si el «Hasta» del portal incluye ese día o no, deducido de lo que el mismo portal
    devuelve. El último día de cada periodo se pide aparte, hasta el día siguiente, que
    es el primer día del periodo que sigue. Si ese día tiene lotes (salen al filtrar su
    propio periodo) y también llegaron con el filtro del periodo anterior, el «Hasta» lo
    incluye. Si solo salen con su propio periodo, no lo incluye, y sin el filtro aparte
    se perdería el último día de cada periodo."""

    SI, NO, A_MEDIAS = "si", "no", "a medias"

    def __init__(self) -> None:
        self.propios: dict[date, int] = {}  # lotes del primer día de un periodo
        self.de_mas: dict[date, int] = {}  # los de ese día que llegaron con el periodo anterior

    def anotar(self, inicio: date, fin: date, filas: list[dict]) -> None:
        siguiente = fin + timedelta(days=1)
        self.propios[inicio] = sum(1 for f in filas if dia_de(f) == inicio)
        self.de_mas[siguiente] = sum(1 for f in filas if dia_de(f) == siguiente)

    def dias(self) -> list[date]:
        """Los días con lotes que se pidieron de las dos formas. Hoy no cuenta: entre un
        filtro y el otro puede entrar un lote nuevo, y parecería que llegó «a medias»."""
        hoy = date.today()
        return sorted(d for d, n in self.propios.items() if n and d in self.de_mas and d != hoy)

    def veredicto(self) -> str:
        """«si», «no», «a medias» (el portal trajo solo una parte de ese día, o contestó
        distinto de un mes a otro) o «» (no hay con qué saberlo)."""
        dias = self.dias()
        if not dias:
            return ""
        if all(self.de_mas[d] == self.propios[d] for d in dias):
            return self.SI
        if not any(self.de_mas[d] for d in dias):
            return self.NO
        return self.A_MEDIAS

    def en_palabras(self) -> str:
        dias = self.dias()
        lotes = sum(self.propios[d] for d in dias)
        veredicto = self.veredicto()
        if veredicto == self.SI:
            return (
                f"El «Hasta» del portal SÍ incluye ese día (comprobado con {len(dias)} día(s) de "
                f"cambio de mes, {_miles(lotes)} lotes)."
            )
        if veredicto == self.NO:
            return (
                f"El «Hasta» del portal NO incluye ese día: en {len(dias)} día(s) de cambio de "
                f"mes, sus {_miles(lotes)} lotes solo salieron al filtrar el mes siguiente. Por "
                "eso el último día de cada mes se pide aparte."
            )
        llegaron = sum(self.de_mas[d] for d in dias)
        return (
            f"OJO: el «Hasta» del portal trajo solo una parte de ese día ({_miles(llegaron)} de "
            f"{_miles(lotes)} lotes, en {len(dias)} día(s) de cambio de mes). Con el último día "
            "pedido aparte no se pierde ninguno."
        )


def completar_href(fila: dict) -> dict:
    if not fila.get("href") and fila.get("guid"):
        fila["href"] = url_portal(RUTA_RESUMEN + fila["guid"])
        fila["href_armado"] = True
    return fila


def listar(
    page: Any,
    avance: Avance,
    desde: date,
    hasta: date,
    hacia_atras: bool = False,
    parar_si: Callable[[list[dict]], bool] | None = None,
    relistar: bool = False,
) -> list[dict]:
    """Filtra mes por mes y anota los lotes en el avance. Devuelve los que encontró.
    `parar_si` recibe lo encontrado hasta ese mes: si dice que sí, no sigue."""
    ir_a_mis_radicaciones(page)
    periodos = meses(desde, hasta)
    if hacia_atras:
        periodos.reverse()
    encontrados: list[dict] = []
    pista = PistaDelHasta()
    for inicio, fin in periodos:
        if not relistar and not avance.falta_listar(inicio, fin):
            continue
        dudas: list[str] = []
        for intento in (1, 2):
            if pide_clave(page):
                volver_a_entrar(page)
                ir_a_mis_radicaciones(page)
            try:
                filas = [completar_href(f) for f in listar_periodo(page, inicio, fin, dudas)]
                break
            except SesionCerrada:
                if intento == 2:
                    raise Parar(
                        "El portal cerró la sesión dos veces seguidas mientras filtraba "
                        f"{inicio:%m-%Y}. Lo ya bajado quedó guardado: corra el mismo comando."
                    ) from None
                logger.warning(f"   Se cerró la sesión mientras filtraba {inicio:%m-%Y}.")
                volver_a_entrar(page)
                ir_a_mis_radicaciones(page)
                dudas.clear()
        # Un lote puede venir dos veces: con su mes y con el filtro aparte del último día.
        filas = list({f["lote"]: f for f in filas}.values())
        sin_resumen = [f["lote"] for f in filas if not f.get("href")]
        if sin_resumen:
            logger.warning(
                f"   OJO: {len(sin_resumen)} lote(s) sin el enlace «Resumen»: "
                + ", ".join(sin_resumen[:10])
            )
        avance.anotar_listado(filas)
        # Los del día siguiente son del otro periodo: se anotan, pero no se cuentan aquí.
        del_periodo = [f for f in filas if dia_de(f) is None or inicio <= dia_de(f) <= fin]
        pista.anotar(inicio, fin, filas)
        if dudas:
            # No se da por revisado: la próxima corrida lo vuelve a filtrar.
            logger.warning(
                f"   {inicio:%m-%Y} se volverá a revisar en la próxima corrida: " + "; ".join(dudas)
            )
        else:
            avance.mes_listado(inicio, fin, len(del_periodo))
        avance.guardar()
        encontrados.extend(del_periodo)
        logger.info(f"   {inicio:%m-%Y}: {_miles(len(del_periodo))} lote(s).")
        if parar_si and parar_si(encontrados):
            break
    veredicto = pista.veredicto()
    if veredicto:
        avance.datos["hasta_incluye_el_dia"] = veredicto
        avance.guardar()
        avisar = logger.warning if veredicto == pista.A_MEDIAS else logger.info
        avisar("   " + pista.en_palabras())
    return encontrados


def en_periodo(registro: dict, desde: date, hasta: date) -> bool:
    """Si Mis Radicaciones dio la fecha del lote, que caiga en el periodo pedido. Sin
    fecha, cuenta."""
    cuando = fecha_del_portal(registro.get("fecha", ""))
    return cuando is None or desde <= cuando.date() <= hasta


def lote_del_piloto(filas: list[dict], salida: Path) -> dict | None:
    """El lote más nuevo que todavía no tiene su certificado en la carpeta. Si todos lo
    tienen, el más nuevo."""
    ordenadas = sorted(filas, key=lambda f: int(f["lote"]), reverse=True)
    for fila in ordenadas:
        if certificado_en_carpeta(salida / fila["lote"]) is None:
            return fila
    return ordenadas[0] if ordenadas else None


# ─── Bajar un certificado ───────────────────────────────────────────────────


def nombre_de_la_descarga(cabecera: str) -> str:
    """El nombre que manda el portal en Content-Disposition."""
    m = re.search(r"filename\*\s*=\s*(?:UTF-8'')?\"?([^\";]+)", cabecera or "", re.I)
    if m:
        return unquote(m.group(1)).strip()
    m = re.search(r"filename\s*=\s*\"?([^\";]+)", cabecera or "", re.I)
    return m.group(1).strip() if m else ""


def nombre_del_pdf(sugerido: str, lote: str) -> str:
    """El nombre del portal si trae el número del lote; si no, uno que sí lo trae."""
    ultimo = re.split(r"[\\/]", sugerido or "")[-1]  # sin carpetas, venga de Windows o no
    limpio = re.sub(r'[<>:"|?*\x00-\x1f]+', "_", ultimo).strip(" .")
    if limpio and lote in limpio:
        return limpio if limpio.lower().endswith(".pdf") else limpio + ".pdf"
    return f"Certificado_Radicacion_{lote}.pdf"


def certificado_en_carpeta(carpeta: Path) -> Path | None:
    """El certificado ya bajado de ese lote, si está y es un PDF."""
    if not carpeta.is_dir():
        return None
    for ruta in sorted(carpeta.glob("*.pdf")):
        with contextlib.suppress(OSError):
            if ruta.stat().st_size > 500 and ruta.read_bytes()[:5] == b"%PDF-":
                return ruta
    return None


def _es_pdf(datos: bytes) -> bool:
    return datos[:5] == b"%PDF-" and len(datos) > 500


def comprobar_y_leer(ruta: Path, lote: str, base: Path) -> dict:
    """Lee el certificado recién bajado. Si es de otro lote, lo dice."""
    if not HAY_LECTOR_DE_PDF:  # se baja igual; el consolidado lo pide después
        return {"leido": False}
    try:
        cert = cons.leer_con_memoria(ruta, base)
    except SystemExit:
        return {"leido": False}
    datos: dict[str, Any] = {
        "leido": not cert.error,
        "facturas": len(cert.radicadas),
        "total": str(cert.total) if cert.total is not None else None,
        "cuadra": cert.cuadra,
        "que_es": cert.que_es,
        "no_radicadas": len(cert.no_radicadas),
    }
    if cert.lote and cert.lote != lote:
        datos["otro_lote"] = cert.lote
    return datos


def lo_que_trae(lectura: dict) -> str:
    """Lo que el registro dice del certificado recién bajado: «18 facturas», o que vino
    vacío, o con todo sin radicar, o que es de notas de ajuste."""
    if not lectura.get("leido"):
        return "sin leer"
    que_es = lectura.get("que_es", "")
    if que_es == "Vacío":
        detalle = "certificado VACÍO: sin facturas"
    elif que_es == "Todas no radicadas":
        detalle = f"{lectura.get('no_radicadas', 0)} facturas, todas NO RADICADAS"
    elif que_es == "Notas de ajuste":
        detalle = f"{lectura['facturas']} notas de ajuste"
    else:
        detalle = f"{lectura['facturas']} facturas"
    return detalle + ("" if lectura.get("cuadra", True) else ", NO CUADRA (ver el consolidado)")


def apartar_el_de_otro_lote(ruta: Path, salida: Path, lote: str, otro: str) -> Path:
    """El PDF que el portal entregó para un lote pero es de otro: va a _robot\\revisar,
    para que la carpeta del lote no tenga un certificado ajeno."""
    revisar = salida / cons.CARPETA_ROBOT / "revisar"
    revisar.mkdir(parents=True, exist_ok=True)
    destino = revisar / f"lote_{lote}_trajo_{otro}.pdf"
    destino.unlink(missing_ok=True)
    ruta.rename(destino)
    return destino


def _guardar_bytes(datos: bytes, carpeta: Path, nombre: str) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / nombre
    temporal = destino.with_name(destino.name + ".parcial")
    temporal.write_bytes(datos)
    temporal.replace(destino)
    return destino


class Captura:
    """Lo que pasa después de oprimir «Descargar certificado»: una descarga, una pestaña
    nueva o una respuesta en PDF. También cuenta las peticiones que siguen en camino."""

    def __init__(self, contexto: Any, page: Any) -> None:
        self.contexto, self.page = contexto, page
        self.descargas: list[Any] = []
        self.pestanas: list[Any] = []
        self.pdfs: list[Any] = []
        self.peticiones: list[dict] = []
        self.en_camino: set[Any] = set()
        self.desde = time.monotonic()
        self._enganchado = [
            (page, "download", self._al_bajar),
            (contexto, "page", self._al_abrir),
            (contexto, "request", self._al_pedir),
            (contexto, "requestfinished", self._al_terminar),
            (contexto, "requestfailed", self._al_terminar),
            (contexto, "response", self._al_responder),
        ]
        for objeto, evento, funcion in self._enganchado:
            objeto.on(evento, funcion)

    def _al_bajar(self, descarga: Any) -> None:
        self.descargas.append(descarga)

    def _al_abrir(self, pestana: Any) -> None:
        self.pestanas.append(pestana)
        with contextlib.suppress(Exception):
            pestana.on("download", self._al_bajar)

    def _al_pedir(self, req: Any) -> None:
        with contextlib.suppress(Exception):
            if req.resource_type not in ("document", "xhr", "fetch", "other"):
                return
            if RE_PETICION_DE_FONDO.search(req.url):
                return
            self.en_camino.add(req)
            self.peticiones.append(
                {"metodo": req.method, "url": nep._url_corta(req.url), "tipo": req.resource_type}
            )

    def _al_terminar(self, req: Any) -> None:
        self.en_camino.discard(req)

    def _al_responder(self, resp: Any) -> None:
        with contextlib.suppress(Exception):
            cabeceras = resp.headers
            tipo = cabeceras.get("content-type", "").lower()
            nombre = cabeceras.get("content-disposition", "").lower()
            if "pdf" in tipo or ".pdf" in nombre:
                self.pdfs.append(resp)

    def soltar(self) -> None:
        for objeto, evento, funcion in self._enganchado:
            with contextlib.suppress(Exception):
                objeto.remove_listener(evento, funcion)

    def esperar(self, segundos: float, lote: str) -> str:
        """«descarga», «respuesta», «pestana», «nada» (el botón no pidió nada) o «tiempo»."""
        fin = self.desde + segundos
        ultimo_aviso = time.monotonic()
        respuesta_vista: float | None = None
        while True:
            ahora = time.monotonic()
            if self.descargas:
                return "descarga"
            if self.pdfs:
                # Si es una descarga, el aviso de la descarga llega enseguida: se le da
                # un momento para preferirla.
                respuesta_vista = respuesta_vista or ahora
                if ahora - respuesta_vista >= 1.5:
                    return "respuesta"
            if self.pestanas and ahora - self.desde >= 3 and not self.en_camino:
                return "pestana"
            if not self.peticiones and ahora - self.desde >= ESPERA_SIN_PEDIDO_S:
                return "nada"
            if ahora >= fin:
                return "tiempo"
            if ahora - ultimo_aviso >= 15:
                logger.info(f"   … esperando el certificado del lote {lote} (sigo esperando)")
                ultimo_aviso = ahora
            self.page.wait_for_timeout(250)


def _guardar_lo_capturado(
    captura: Captura, como: str, carpeta: Path, lote: str, contexto: Any
) -> dict:
    if como == "descarga":
        descarga = captura.descargas[0]
        fallo = descarga.failure()
        if fallo:
            raise ErrorPortal(f"la descarga falló: {fallo}")
        nombre = nombre_del_pdf(descarga.suggested_filename, lote)
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / (nombre + ".parcial")
        descarga.save_as(str(temporal))
        datos = temporal.read_bytes()
        temporal.unlink(missing_ok=True)
        return {"datos": datos, "nombre": nombre, "url": descarga.url}
    if como == "respuesta":
        resp = captura.pdfs[0]
        nombre = nombre_del_pdf(
            nombre_de_la_descarga(resp.headers.get("content-disposition", "")), lote
        )
        try:
            datos = resp.body()
        except PlaywrightError as e:
            # El PDF que se abre en el visor del navegador no siempre deja leer su
            # cuerpo: si fue un GET, se pide otra vez con la misma sesión.
            if nep._cerrada(e) or resp.request.method.upper() != "GET":
                raise
            otra = contexto.request.get(resp.url, timeout=ESPERA_DESCARGA_S * 1000)
            datos = otra.body()
        return {"datos": datos, "nombre": nombre, "url": resp.url}
    if como == "pestana":
        pestana = captura.pestanas[0]
        url = pestana.url
        if url.startswith("blob:"):
            datos = base64.b64decode(pestana.evaluate(JS_BLOB_A_BASE64, url))
            nombre = nombre_del_pdf("", lote)
        else:
            resp = contexto.request.get(url, timeout=ESPERA_DESCARGA_S * 1000)
            datos = resp.body()
            nombre = nombre_del_pdf(
                nombre_de_la_descarga(resp.headers.get("content-disposition", "")), lote
            )
        with contextlib.suppress(Exception):
            pestana.close()
        return {"datos": datos, "nombre": nombre, "url": url}
    raise ValueError(como)


class Diagnostico:
    """Pantallazo y lo que pidió el navegador, de los primeros lotes que fallan."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self.hechos = 0

    def guardar(self, page: Any, lote: str, datos: dict) -> str:
        if self.hechos >= MAX_DIAGNOSTICOS:
            return ""
        self.hechos += 1
        nombre = f"lote_{lote}_{datetime.now():%H%M%S}"
        self.carpeta.mkdir(parents=True, exist_ok=True)
        nep._pantallazo(page, self.carpeta, nombre)
        estructura = nep._evaluar(page, nep.JS_ESTRUCTURA) or {}
        (self.carpeta / f"{nombre}.json").write_text(
            json.dumps(
                {"lote": lote, **datos, "pantalla": estructura}, ensure_ascii=False, indent=1
            ),
            encoding="utf-8",
        )
        return nombre


@dataclass
class Atajo:
    """La dirección del certificado, aprendida del botón: la misma, con el guid (o el número)
    de cada lote. Solo se usa cuando dos lotes seguidos la confirman."""

    activo: bool = True
    plantilla: str = ""
    confirmaciones: int = 0
    fallas_seguidas: int = 0

    @staticmethod
    def plantilla_de(url: str, guid: str, lote: str) -> str:
        if not url or url.startswith("blob:"):
            return ""
        plantilla = url
        if guid and guid.lower() in url.lower():
            plantilla = re.sub(re.escape(guid), "{guid}", plantilla, flags=re.I)
        if lote and re.search(rf"(?<![\d]){re.escape(lote)}(?![\d])", plantilla):
            plantilla = re.sub(rf"(?<![\d]){re.escape(lote)}(?![\d])", "{lote}", plantilla)
        return plantilla if plantilla != url else ""

    def aprender(self, url: str, guid: str, lote: str = "") -> None:
        if not self.activo:
            return
        plantilla = self.plantilla_de(url, guid, lote)
        if not plantilla:
            return
        if plantilla == self.plantilla:
            self.confirmaciones += 1
        else:
            self.plantilla, self.confirmaciones = plantilla, 1

    @property
    def listo(self) -> bool:
        return self.activo and bool(self.plantilla) and self.confirmaciones >= 2

    def sirve_para(self, registro: dict) -> bool:
        return self.listo and ("{guid}" not in self.plantilla or bool(registro.get("guid")))

    def url(self, registro: dict) -> str:
        return self.plantilla.replace("{guid}", registro.get("guid", "")).replace(
            "{lote}", registro["lote"]
        )

    def fallo(self) -> None:
        self.fallas_seguidas += 1
        if self.fallas_seguidas >= 3:
            self.activo = False
            logger.warning("   El atajo falló 3 veces seguidas: sigo lote por lote con el botón.")

    def acierto(self) -> None:
        self.fallas_seguidas = 0


def bajar_directo(contexto: Any, url: str, lote: str, carpeta: Path) -> dict | None:
    """La dirección que aprendió el atajo. None si no devolvió el certificado de ese lote."""
    try:
        resp = contexto.request.get(
            url, timeout=ESPERA_DESCARGA_S * 1000, fail_on_status_code=False
        )
    except PlaywrightError as e:
        if nep._cerrada(e):
            raise
        return None
    try:
        if resp.status != 200:
            return None
        datos = resp.body()
        sugerido = nombre_de_la_descarga(resp.headers.get("content-disposition", ""))
    finally:
        with contextlib.suppress(Exception):
            resp.dispose()
    if not _es_pdf(datos) or (sugerido and lote not in sugerido):
        return None
    ruta = _guardar_bytes(datos, carpeta, nombre_del_pdf(sugerido, lote))
    return {"ruta": ruta, "url": url, "como": "directo", "bytes": len(datos)}


def bajar_con_clic(
    page: Any, contexto: Any, registro: dict, carpeta: Path, diagnostico: Diagnostico
) -> dict:
    """Resumen → Acciones → Descargar certificado, como una persona."""
    lote = registro["lote"]
    nep._ir(page, registro["href"])
    if pide_clave(page):
        volver_a_entrar(page)
        nep._ir(page, registro["href"])
    nep.atender_aviso(page, 0)
    boton = nep._esperar(
        page,
        lambda: nep._primer_visible(
            page.locator(f"button:has-text('{TEXTO_ACCIONES}'), a:has-text('{TEXTO_ACCIONES}')")
        ),
        ESPERA_PANTALLA_S,
        "esperando el botón «Acciones»",
    )
    if boton is None:
        if pide_clave(page):
            volver_a_entrar(page)
            return bajar_con_clic(page, contexto, registro, carpeta, diagnostico)
        nombre = diagnostico.guardar(page, lote, {"paso": "Acciones"})
        raise ErrorPortal(f"no apareció el botón «Acciones» ({nombre or 'sin diagnóstico'})")
    item = nep._evaluar(page, JS_ITEM_CERTIFICADO, TEXTO_CERTIFICADO) or {}
    menu_abierto = False
    if not item.get("hay"):
        # Hay menús que arman sus opciones al abrirse.
        boton.click()
        menu_abierto = True
        page.wait_for_timeout(400)
        item = nep._evaluar(page, JS_ITEM_CERTIFICADO, TEXTO_CERTIFICADO) or {}
        if not item.get("hay"):
            opciones = ", ".join(item.get("opciones") or []) or "nada"
            return {
                "estado": SIN_CERTIFICADO,
                "nota": f"«Acciones» no trae «{TEXTO_CERTIFICADO}» (trae: {opciones})",
            }
    if item.get("apagado"):
        return {
            "estado": SIN_CERTIFICADO,
            "nota": f"«{TEXTO_CERTIFICADO}» está apagado en el portal",
        }
    avisos_antes = nep.avisos_visibles(page)
    captura = Captura(contexto, page)
    try:
        if not menu_abierto:
            boton.click()
        opcion = nep._esperar(
            page,
            lambda: nep._primer_visible(
                page.locator("a, button, [role='menuitem']").filter(
                    has_text=re.compile(rf"^\s*{TEXTO_CERTIFICADO}\s*$", re.I)
                )
            ),
            5,
        )
        if opcion is not None:
            opcion.click(no_wait_after=True)
        elif not nep._evaluar(page, JS_CLIC_CERTIFICADO, TEXTO_CERTIFICADO):
            raise ErrorPortal(f"no pude oprimir «{TEXTO_CERTIFICADO}»")
        como = captura.esperar(ESPERA_DESCARGA_S, lote)
        if como in ("nada", "tiempo"):
            aviso = nep._avisos_nuevos(avisos_antes, nep.avisos_visibles(page))
            datos = {
                "paso": TEXTO_CERTIFICADO,
                "como": como,
                "peticiones": captura.peticiones[:30],
                "aviso": aviso,
                "item": item,
            }
            nombre = diagnostico.guardar(page, lote, datos)
            if como == "nada":
                nota = f"el portal no bajó nada al oprimir «{TEXTO_CERTIFICADO}»"
                if aviso:
                    nota += f"; dijo «{aviso}»"
                return {"estado": SIN_CERTIFICADO, "nota": nota, "diagnostico": nombre}
            raise ErrorPortal(
                f"el certificado no llegó en {duracion(ESPERA_DESCARGA_S)}"
                + (f"; el portal dijo «{aviso}»" if aviso else "")
            )
        guardado = _guardar_lo_capturado(captura, como, carpeta, lote, contexto)
    finally:
        captura.soltar()
        for pestana in captura.pestanas:
            with contextlib.suppress(Exception):
                pestana.close()
    if not _es_pdf(guardado["datos"]):
        nombre = diagnostico.guardar(
            page,
            lote,
            {"paso": "PDF", "como": como, "inicio": guardado["datos"][:200].decode("latin-1")},
        )
        raise ErrorPortal(f"lo que bajó no es un PDF ({nombre or 'sin diagnóstico'})")
    ruta = _guardar_bytes(guardado["datos"], carpeta, guardado["nombre"])
    return {
        "estado": BAJADO,
        "ruta": ruta,
        "url": guardado["url"],
        "como": "boton" if como == "descarga" else como,
        "bytes": len(guardado["datos"]),
        "item": item if not registro.get("item_visto") else None,
    }


# ─── La corrida ─────────────────────────────────────────────────────────────


@dataclass
class Cifras:
    lotes: int = 0
    bajados: int = 0
    ya_estaban: int = 0
    sin_certificado: int = 0
    errores: int = 0
    pendientes: list[str] = field(default_factory=list)

    def texto(self) -> list[str]:
        return [
            f"Lotes de esta corrida: {_miles(self.lotes)}",
            f"Bajados ahora: {_miles(self.bajados)}",
            f"Ya estaban en la carpeta: {_miles(self.ya_estaban)}",
            f"Sin certificado en el portal: {_miles(self.sin_certificado)}",
            f"Con error (se reintentan al volver a correr): {_miles(self.errores)}",
        ]


def descargar(
    page: Any,
    contexto: Any,
    avance: Avance,
    registros: list[dict],
    salida: Path,
    atajo: Atajo,
    diagnostico: Diagnostico,
) -> Cifras:
    cifras = Cifras(lotes=len(registros))
    pendientes: list[dict] = []
    for registro in registros:
        ya = certificado_en_carpeta(salida / registro["lote"])
        if ya is not None:
            if registro.get("estado") not in HECHOS:
                avance.marcar(registro["lote"], YA_ESTABA, archivo=str(ya.relative_to(salida)))
            cifras.ya_estaban += 1
        else:
            pendientes.append(registro)
    avance.guardar()
    if not pendientes:
        logger.info("Todos los lotes ya tienen su certificado en la carpeta.")
        return cifras
    logger.info(
        f"Por bajar: {_miles(len(pendientes))} certificado(s). Ya estaban: "
        f"{_miles(cifras.ya_estaban)}."
    )
    tiempos: list[float] = []
    fallas_seguidas = 0
    pausas = 0
    i = 0
    while i < len(pendientes):
        registro = pendientes[i]
        lote = registro["lote"]
        carpeta = salida / lote
        inicio = time.monotonic()
        try:
            resultado: dict | None = None
            if atajo.sirve_para(registro):
                resultado = bajar_directo(contexto, atajo.url(registro), lote, carpeta)
                if resultado is None:
                    atajo.fallo()
                else:
                    atajo.acierto()
                    resultado["estado"] = BAJADO
            if resultado is None:
                if not registro.get("href"):
                    raise ErrorPortal("el lote no trae el enlace «Resumen» en Mis Radicaciones")
                resultado = bajar_con_clic(page, contexto, registro, carpeta, diagnostico)
                if resultado.get("estado") == BAJADO and resultado.get("como") == "boton":
                    atajo.aprender(resultado.get("url", ""), registro.get("guid", ""), lote)
                    if atajo.listo and atajo.confirmaciones == 2:
                        logger.info(
                            "   La dirección del certificado lleva el código del lote: desde "
                            "aquí la pido directo (atajo)."
                        )
        except Parar:
            raise
        except Exception as e:  # noqa: BLE001 — un lote que falla no tumba la corrida
            if isinstance(e, PlaywrightError) and nep._cerrada(e):
                raise Parar(
                    "Se cerró la ventana del navegador. Lo ya bajado quedó guardado: corra el "
                    "mismo comando y sigue donde iba."
                ) from e
            que = (
                str(e)
                if isinstance(e, ErrorPortal)
                else f"{type(e).__name__}: {nep._primera_linea(e)}"
            )
            fallas_seguidas += 1
            avance.marcar(lote, ERROR, nota=que[:300])
            avance.guardar()
            logger.warning(f"[{i + 1}/{_miles(len(pendientes))}] Lote {lote}: ERROR. {que}")
            if fallas_seguidas >= MAX_FALLAS_SEGUIDAS:
                if pausas >= MAX_PAUSAS:
                    raise Parar(
                        f"{MAX_FALLAS_SEGUIDAS} lotes seguidos fallaron, aun después de "
                        f"{MAX_PAUSAS} pausas. El portal no está respondiendo. Lo ya bajado quedó "
                        "guardado: corra el mismo comando más tarde y sigue donde iba."
                    ) from e
                pausas += 1
                logger.warning(
                    f"   {MAX_FALLAS_SEGUIDAS} lotes seguidos fallaron. Puede ser la ventana de "
                    "mantenimiento del portal (12:00 a 12:30 y 5:00 a 5:30). Pausa de "
                    f"{duracion(PAUSA_TRAS_FALLAS_S)} ({pausas} de {MAX_PAUSAS}) y vuelvo con "
                    "esos mismos lotes."
                )
                page.wait_for_timeout(int(PAUSA_TRAS_FALLAS_S * 1000))
                i -= fallas_seguidas - 1
                fallas_seguidas = 0
                continue
            i += 1
            continue
        fallas_seguidas = 0
        pausas = 0  # el portal volvió: la próxima ventana de mantenimiento tiene sus pausas
        estado = resultado["estado"]
        if estado == BAJADO:
            ruta: Path = resultado["ruta"]
            lectura = comprobar_y_leer(ruta, lote, salida)
            if lectura.get("otro_lote"):
                apartar_el_de_otro_lote(ruta, salida, lote, lectura["otro_lote"])
                avance.marcar(
                    lote,
                    ERROR,
                    nota=f"el portal entregó el certificado del lote {lectura['otro_lote']}",
                )
                logger.warning(
                    f"[{i + 1}/{_miles(len(pendientes))}] Lote {lote}: ERROR, el PDF es del lote "
                    f"{lectura['otro_lote']}. Quedó aparte en _robot\\revisar."
                )
                i += 1
                avance.guardar()
                continue
            if resultado.get("item"):
                avance.datos["boton_del_certificado"] = resultado["item"]
            avance.marcar(
                lote,
                BAJADO,
                archivo=str(ruta.relative_to(salida)),
                bytes=resultado.get("bytes"),
                como=resultado.get("como"),
                segundos=round(time.monotonic() - inicio, 1),
                lectura=lectura,
                nota="",
            )
            cifras.bajados += 1
            tiempos.append(time.monotonic() - inicio)
            detalle = lo_que_trae(lectura)
            ultimos = tiempos[-20:]
            faltan = (len(pendientes) - i - 1) * (sum(ultimos) / len(ultimos))
            logger.info(
                f"[{i + 1}/{_miles(len(pendientes))}] Lote {lote}: bajado "
                f"({resultado.get('bytes', 0) // 1024} KB, {detalle}, {resultado.get('como')}, "
                f"{tiempos[-1]:.1f} s). Faltan unos {duracion(faltan)}."
            )
        else:
            avance.marcar(
                lote,
                estado,
                nota=resultado.get("nota", ""),
                diagnostico=resultado.get("diagnostico", ""),
            )
            cifras.sin_certificado += 1
            logger.warning(
                f"[{i + 1}/{_miles(len(pendientes))}] Lote {lote}: SIN CERTIFICADO. {resultado.get('nota', '')}"
            )
        avance.datos["atajo"] = {
            "plantilla": atajo.plantilla,
            "confirmaciones": atajo.confirmaciones,
            "activo": atajo.activo,
        }
        avance.guardar()
        i += 1
    cifras.errores += sum(
        1 for r in pendientes if avance.lotes.get(r["lote"], {}).get("estado") == ERROR
    )
    return cifras


def _politica_de_avisos(registro: list[dict]) -> Callable[[Any], None]:
    """Los avisos propios del navegador. Un «¿Desea descargar…?» se acepta; cualquier otra
    pregunta se cancela: el robot solo baja certificados."""

    def atender(dialogo: Any) -> None:
        tipo = getattr(dialogo, "type", "")
        mensaje = nep._norm(getattr(dialogo, "message", ""))[:300]
        acepta = tipo in ("alert", "beforeunload") or (
            tipo == "confirm" and re.search(r"descarg|certificad|generar", mensaje, re.I)
        )
        registro.append({"tipo": tipo, "mensaje": mensaje, "acepto": bool(acepta)})
        logger.info(
            f"   El portal mostró un aviso ({tipo}): «{mensaje}» → "
            + ("aceptar" if acepta else "cancelar")
        )
        with contextlib.suppress(PlaywrightError):
            dialogo.accept() if acepta else dialogo.dismiss()

    return atender


def _registros_pedidos(avance: Avance, lotes: list[str]) -> list[dict]:
    return [avance.lotes[l] for l in lotes if l in avance.lotes]


def escribir_leeme(salida: Path, cuenta: str, cifras: Cifras | None, excel: Path | None) -> Path:
    ruta = salida / "LEEME - CERTIFICADOS NUEVA EPS.txt"
    lineas = [
        "LEEME - Certificados de radicación de NUEVA EPS (portal FACTRAMED)",
        f"Última corrida: {datetime.now():%d-%m-%Y %H:%M}, cuenta {cuenta}, robot "
        f"descargar_certificados_nueva_eps.py versión {VERSION}.",
        "",
        "QUÉ HAY EN ESTA CARPETA",
        "  - Una carpeta por lote, con su número. Adentro, el certificado de radicación",
        "    que entrega el portal en Mis Radicaciones → Resumen → Acciones → Descargar",
        "    certificado.",
        "  - CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_<fecha>.xlsx: una fila por factura con el",
        "    lote, el número de radicado, el número de factura y el valor radicado. Su hoja",
        "    LEEME dice cómo se armó.",
        "  - _robot: el avance de cada cuenta (para seguir donde iba), el registro de cada",
        "    corrida y los pantallazos de los lotes que fallaron. No se borra mientras falte",
        "    algo por bajar.",
        "",
        "SI FALTA ALGO",
        "  Se vuelve a correr el robot con la misma cuenta: baja solo lo que falta.",
    ]
    if cifras:
        lineas += ["", "LA ÚLTIMA CORRIDA"] + [f"  - {t}" for t in cifras.texto()]
    if excel:
        lineas += ["", f"Consolidado: {excel.name}"]
    salida.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\r\n".join(lineas) + "\r\n", encoding="utf-8")
    return ruta


def consolidar_al_final(salida: Path) -> Path | None:
    try:
        import pdfplumber  # noqa: F401, PLC0415
    except ImportError:
        logger.warning(
            "No armé el consolidado: falta pdfplumber (py -m pip install --user pdfplumber)."
        )
        return None
    logger.info("Armando el consolidado en Excel …")
    try:
        ruta, consolidado = cons.armar_consolidado(salida)
    except Exception as e:  # noqa: BLE001 — los certificados ya quedaron; el Excel se rehace
        logger.warning(f"No pude armar el consolidado: {e}. Se arma después con la opción 4.")
        return None
    for linea in cons.resumen_en_texto(consolidado):
        logger.info(f"   {linea}")
    logger.info(f"   Consolidado: {ruta}")
    return ruta


def construir_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Baja de FACTRAMED (NUEVA EPS) el certificado de radicación de cada lote.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("--piloto", action="store_true", help="baja un solo lote, el más reciente")
    modo.add_argument("--todos", action="store_true", help="baja todos los lotes del periodo")
    modo.add_argument("--lotes", help="solo estos lotes, separados por coma: 657906,657921")
    modo.add_argument(
        "--consolidar", action="store_true", help="solo arma el Excel con lo ya bajado"
    )
    ap.add_argument(
        "--desde",
        type=leer_fecha_argumento,
        default=DESDE_POR_DEFECTO,
        help="primer día del periodo, DD-MM-AAAA (por defecto 01-01-2025)",
    )
    ap.add_argument(
        "--hasta", type=leer_fecha_argumento, default=None, help="último día (por defecto, hoy)"
    )
    ap.add_argument("--salida", type=Path, help=f"carpeta (por defecto {cons.NOMBRE_CARPETA})")
    ap.add_argument("--cuenta", help="nombre corto de la cuenta, para el avance")
    ap.add_argument("--max-lotes", type=int, default=0, help="solo los primeros N lotes pendientes")
    ap.add_argument("--relistar", action="store_true", help="vuelve a filtrar todos los meses")
    ap.add_argument("--sin-atajo", action="store_true", help="siempre con el botón, lote por lote")
    ap.add_argument("--sin-consolidar", action="store_true", help="no arma el Excel al final")
    ap.add_argument("--lento", action="store_true", help="más despacio, para mirar")
    ap.add_argument("--canal", choices=["chrome", "msedge"], help="usar el Chrome o el Edge del PC")
    ap.add_argument("--cdp", help="conectarse a un Chrome ya abierto: http://127.0.0.1:9222")
    ap.add_argument("--sin-ventana", action="store_true", help=argparse.SUPPRESS)
    return ap


def _exigir_playwright() -> None:
    if nep.sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta Playwright, el componente que maneja el navegador. Instálelo con:\n"
            "    py -m pip install --user playwright openpyxl pdfplumber\n"
            "    py -m playwright install chromium\n"
            "O corra DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd, que lo instala solo.\n"
        )
        raise SystemExit(2)


def main(argv: list[str] | None = None) -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    args = construir_parser().parse_args(argv)
    salida = (args.salida or cons.carpeta_por_defecto()).resolve()
    hasta = args.hasta or date.today()
    if args.desde > hasta:
        print(
            f"ERROR: «desde» ({args.desde:%d-%m-%Y}) queda después de «hasta» ({hasta:%d-%m-%Y})."
        )
        return 2
    if args.consolidar:
        return cons.main([str(salida)])
    pedidos: list[str] = []
    if args.lotes:
        pedidos = [re.sub(r"\D", "", x) for x in args.lotes.split(",") if re.sub(r"\D", "", x)]
        if not pedidos:
            print("ERROR: --lotes no trae ningún número de lote.")
            return 2
    _exigir_playwright()

    robot = salida / cons.CARPETA_ROBOT
    registro_log = robot / f"registro_{datetime.now():%Y%m%d_%H%M%S}.log"
    manejadores = nep._preparar_registro(registro_log)
    cuenta = nombre_seguro(args.cuenta or "")
    cifras: Cifras | None = None
    excel: Path | None = None
    codigo = 0
    try:
        logger.info(f"Robot de certificados de NUEVA EPS, versión {VERSION}.")
        logger.info(f"Carpeta: {salida}")
        logger.info(f"Periodo: del {args.desde:%d-%m-%Y} al {hasta:%d-%m-%Y}.")
        args.con_cabeza = not args.sin_ventana
        with nep.sync_playwright() as p:
            navegador, contexto, page, es_del_auditor = nep.abrir_navegador(p, args)
            avisos: list[dict] = []
            page.on("dialog", _politica_de_avisos(avisos))
            page.set_default_timeout(30000)
            try:
                usuario = entrar(page)
                if not args.cuenta:
                    # Sin el usuario, un nombre que no choque con otra ventana.
                    cuenta = nombre_seguro(usuario, f"CUENTA_{datetime.now():%Y%m%d_%H%M%S}")
                logger.info(f"Cuenta: {cuenta}.")
                avance = Avance(robot / f"avance_{cuenta}.json", cuenta)
                atajo = Atajo(activo=not args.sin_atajo)
                diagnostico = Diagnostico(robot / "diagnostico")
                if args.piloto:
                    logger.info("PILOTO: busco el lote más reciente, de mes en mes hacia atrás.")
                    desde_piloto = max(args.desde, hasta - timedelta(days=31 * MESES_ATRAS_PILOTO))
                    encontrados = listar(
                        page,
                        avance,
                        desde_piloto,
                        hasta,
                        hacia_atras=True,
                        parar_si=bool,
                        relistar=True,
                    )
                    elegido = lote_del_piloto(encontrados, salida)
                    if elegido is None:
                        raise Parar("No encontré ningún lote en Mis Radicaciones de esta cuenta.")
                    logger.info(
                        f"   Lote del piloto: {elegido['lote']} ({elegido.get('fecha', '')})."
                    )
                    registros = [avance.lotes[elegido["lote"]]]
                elif pedidos:

                    def faltan() -> list[str]:
                        return [x for x in pedidos if x not in avance.lotes]

                    if faltan():
                        listar(
                            page,
                            avance,
                            args.desde,
                            hasta,
                            hacia_atras=True,
                            parar_si=lambda _filas: not faltan(),
                        )
                    if faltan():
                        logger.warning(
                            "No están en Mis Radicaciones de esta cuenta, en el periodo: "
                            + ", ".join(faltan())
                        )
                    registros = _registros_pedidos(avance, pedidos)
                else:
                    logger.info("Revisando Mis Radicaciones, mes por mes …")
                    listar(page, avance, args.desde, hasta, relistar=args.relistar)
                    registros = orden_de_lotes(
                        [r for r in avance.lotes.values() if en_periodo(r, args.desde, hasta)]
                    )
                    pendientes = [r for r in registros if r.get("estado") not in HECHOS]
                    logger.info(
                        f"Lotes de la cuenta {cuenta} en el periodo: {_miles(len(registros))}. "
                        f"Ya bajados: {_miles(len(registros) - len(pendientes))}. Por bajar: "
                        f"{_miles(len(pendientes))}."
                    )
                    if pendientes:
                        logger.info(
                            "   Con el botón tarda unos 5 a 10 segundos por lote, menos con el "
                            f"atajo: unos {duracion(len(pendientes) * 5)} a "
                            f"{duracion(len(pendientes) * 10)}. Sigue solo; si se corta, el mismo "
                            "comando sigue donde iba."
                        )
                if args.max_lotes:
                    sin_hacer = [r for r in registros if r.get("estado") not in HECHOS]
                    registros = sin_hacer[: args.max_lotes]
                cifras = descargar(page, contexto, avance, registros, salida, atajo, diagnostico)
                if args.piloto and cifras.bajados:
                    logger.info(
                        "PILOTO BIEN: el certificado quedó en su carpeta. Siga con la opción 2 "
                        "(todos los lotes)."
                    )
                if cifras.errores or cifras.sin_certificado:
                    codigo = 1
            finally:
                if not es_del_auditor:
                    with contextlib.suppress(Exception):
                        navegador.close()
    except Parar as e:
        logger.warning(str(e))
        codigo = 1
    except ErrorPortal as e:
        logger.error(f"El portal no dejó seguir: {e}")
        logger.error("Lo ya bajado quedó guardado. Corra el mismo comando y sigue donde iba.")
        codigo = 1
    except KeyboardInterrupt:
        logger.warning("Detenido a mano. Lo ya bajado quedó guardado; el mismo comando sigue.")
        codigo = 1
    except Exception as e:  # noqa: BLE001 — la corrida va sola: siempre termina diciendo qué pasó
        if isinstance(e, PlaywrightError) and nep._cerrada(e):
            logger.warning("Se cerró la ventana del navegador. Lo ya bajado quedó guardado.")
        else:
            logger.exception(f"El robot se detuvo por un error inesperado: {nep._primera_linea(e)}")
            logger.error(
                "Lo ya bajado quedó guardado. Corra el mismo comando; si se repite, mande la "
                "carpeta _robot (el registro trae el detalle)."
            )
        codigo = 1
    finally:
        if cifras:
            logger.info("Resumen de la corrida:")
            for linea in cifras.texto():
                logger.info(f"   {linea}")
        hay_certificados = salida.is_dir() and bool(cons.buscar_certificados(salida))
        if hay_certificados and not args.sin_consolidar:
            excel = consolidar_al_final(salida)
        with contextlib.suppress(OSError):
            escribir_leeme(salida, cuenta, cifras, excel)
        logger.info(f"Registro de la corrida: {registro_log}")
        nep._cerrar_registro(manejadores)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
