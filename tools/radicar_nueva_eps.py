#!/usr/bin/env python3
r"""radicar_nueva_eps.py — Robot que radica en FACTRAMED (NUEVA EPS), envío por envío.

QUÉ ES
------
Lo pidió Yesid el 16-12-2026 (sección 5.20 de docs/DECISIONES_DEL_AUDITOR.md): «la
plataforma es nueva eps pero esta no revisa los soportes y eso hace que se radique con
demasiados errores … analizar todo bien antes de radicar sacar el informe de los errores
o de lo que se envia y enviar a radicar». Ese mismo día aprobó las propuestas: «de
acuerdo con sus propuestas, arranque el robot rapido».

Por cada carpeta ENV-… (la de Z:, con RIPS\ y SOPORTES\) hace esto:
  1. La revisión previa (revision_previa_nueva_eps.py): RIPS, CUV, PDF (con OCR) y
     autorizaciones. Deja el Excel REVISION_PREVIA_NUEVA_EPS_<ENV>_<DDMMAAAA>.xlsx.
     Solo se suben las facturas LISTAS; las RETENIDAS se quedan por fuera (NE-16), con
     su «Qué hacer» en ese Excel.
  2. Arma una copia de lo que se sube, en la carpeta de salida: el RIPS (si viene en
     .txt, la copia va en .json: NE-18), el CUV y los PDF de las facturas listas, todos
     en una sola carpeta y con la extensión .pdf en minúscula. En Z: no cambia nada.
  3. En el portal https://neps.auditoriavco.com/cuentas/, como una persona (guía del
     16-12-2026, RADICACION_NUEVA_EPS.docx):
       Radicación → Radicar JSON → «Siguiente» → sube los RIPS y los CUV → lee la tabla
       «Validaciones» completa (todas sus páginas) → «Validar RIPS y FE» → «Guardar».
       Ahí FACTRAMED crea el lote («Resumen lote de radicación…»).
       «Subir soportes» → escoge la carpeta de los PDF → comprueba «Correctos: N | Con
       errores: 0» → «Cargar soportes» → espera que termine la carga.
       «Cerrar radicación» → comprueba que todas las facturas digan «Válido» y que sean
       las que se subieron → «Cerrar radicación» → «Cerra lote».
       «Acciones» → «Descargar certificado»: queda en CERTIFICADOS\<lote>\.
  4. Deja el Excel RADICACION_NUEVA_EPS_<DDMMAAAA>.xlsx: cada factura con su lote, o
     por qué no se subió.

Si el portal marca una factura con error al validar los RIPS, el robot vuelve a empezar
ese envío sin ella (todavía no se ha guardado nada) y la anota. Si algo no cuadra después
de «Guardar» (el lote ya existe), para y deja el lote abierto: no cierra un lote que no
cuadra. Lo que no conoce (una pregunta del portal, un aviso de error) no lo contesta:
toma el pantallazo y para.

NO ESCRIBE, NO LEE Y NO GUARDA USUARIOS NI CLAVES (NE-05): usted entra a mano en la
ventana del robot. En Z: solo lee.

LOS MODOS
---------
  revisar    Solo la revisión previa y su Excel. No abre el portal.
  reconocer  Abre el portal y guarda cómo son las pantallas de «Radicar JSON» y «Mis
             Radicaciones», sin escoger ningún archivo. No sube nada.
  piloto     Una sola factura (G-31): la primera lista, o la de --factura. Antes de
             «Guardar» y antes de cerrar el lote pregunta (S/N). Guarda las pantallas de
             cada paso en _robot\pantallas\.
  masivo     Todas las facturas listas, un lote por envío (NE-12). Exige el piloto
             cerrado HOY.

SI SE CORTA
-----------
El mismo comando sigue donde iba: lo hecho queda en ESTADO_RADICACION_NUEVA_EPS.json, en la
carpeta de salida. Primero termina los lotes que quedaron abiertos (sube los soportes o
los cierra). Una factura que ya está en un lote no se vuelve a subir.

Si se cortó justo después de «Guardar», sin alcanzar a leer el número del lote, el robot
no sigue a ciegas: pide mirar en Radicación → Mis Radicaciones si quedó un lote abierto
con esas facturas, y correr con --lote <número> (si quedó) o con --olvidar (si no).

El portal tiene mantenimiento de 12:00 a 12:30 y de 5:00 a 5:30 de la tarde (pie de
página del portal). El robot no empieza un envío 10 minutos antes de esas horas: espera
y avisa.

CÓMO SE CORRE (PC de NUEVA EPS, PowerShell normal, sin administrador)
---------------------------------------------------------------------
Con RADICAR_NUEVA_EPS.cmd (doble clic, sesión normal), que instala lo que falte y muestra
el menú; la guía es LEEME_radicar_nueva_eps.txt. O, en la carpeta del robot:
    py radicar_nueva_eps.py --modo revisar --carpeta "Z:\...\ENV-241772-OK"
    py radicar_nueva_eps.py --modo piloto  --carpeta "Z:\...\<carpeta de envíos>"
    py radicar_nueva_eps.py --modo masivo  --carpeta "Z:\...\<carpeta de envíos>"
Lo que deja va a D:\USUARIO CARTERA\Documents\RADICACION NUEVA EPS\ (en un PC sin esa
carpeta, a Documentos\RADICACION NUEVA EPS\). Esa carpeta no cambia de un día a otro: ahí
está la memoria de lo ya radicado. Corra siempre en el mismo PC y con la misma carpeta.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import re
import shutil
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from datetime import time as dtime
from pathlib import Path
from typing import Any

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:  # corre suelto, desde cualquier carpeta
    sys.path.insert(0, str(_AQUI))

import descargar_certificados_nueva_eps as dcn  # noqa: E402
import responder_glosas_nueva_eps as nep  # noqa: E402
import revision_previa_nueva_eps as rp  # noqa: E402
from responder_glosas_nueva_eps import ErrorPortal, PlaywrightError  # noqa: E402

VERSION = "16-12-2026 (2)"

PORTAL_BASE = nep.PORTAL_BASE
RUTA_ENTRADA = "/cuentas/"
RUTA_RADICAR_JSON = "/cuentas/Radicacion/RadicarJson"
RUTA_MIS_RADICACIONES = "/cuentas/Radicacion/Index"
MENU_RADICAR_JSON = "Radicar JSON"
MENU_MIS_RADICACIONES = "Mis Radicaciones"

NOMBRE_CARPETA = "RADICACION NUEVA EPS"
ARCHIVO_ESTADO = "ESTADO_RADICACION_NUEVA_EPS.json"
CARPETA_ROBOT = "_robot"
CARPETA_CERTIFICADOS = "CERTIFICADOS"

# Pie de página del portal (pantallazos del 16-12-2026): «ventana de actualización
# periódica en el horario 12:00 a 12:30 pm y 05:00 a 05:30 pm».
MANTENIMIENTOS = ((dtime(12, 0), dtime(12, 30)), (dtime(17, 0), dtime(17, 30)))
MARGEN_ANTES = timedelta(minutes=10)

ESPERA_A_MANO_S = 300.0
ESPERA_PANTALLA_S = 45.0
ESPERA_VALIDACION_S = 600.0  # la tabla «Validaciones» de los RIPS
ESPERA_VISOR_S = 600.0  # «Validar RIPS y FE» hasta el «Visor de Datos RIPS»
ESPERA_GUARDAR_S = 300.0  # «Guardar» hasta el «Resumen lote de radicación…»
ESPERA_SIN_AVANCE_S = 600.0  # la carga de soportes: si nada se mueve en 10 min, para
ESPERA_CIERRE_S = 600.0
PAUSA_S = 0.5
QUIETAS = 4  # lecturas iguales seguidas para dar por quieta una tabla
SIN_CAMBIO_S = 60.0  # la tabla «Validaciones» quieta este tiempo, aunque le falten renglones
MAX_INTENTOS_ENVIO = 3  # el primero, y uno por cada vez que el portal saca una factura
MAX_FALLAS_SEGUIDAS = 2

# Los pasos de un lote, en orden.
GUARDANDO = "GUARDANDO"  # se oprimió «Guardar» y no se alcanzó a leer el número del lote
ABIERTO = "LOTE_ABIERTO"  # el lote existe; faltan los soportes
CARGADO = "SOPORTES_CARGADOS"  # faltan la revisión final y el cierre
CERRANDO = "CERRANDO"  # se oprimió «Cerra lote»
CERRADO = "CERRADO"
PASOS_ABIERTOS = (ABIERTO, CARGADO, CERRANDO)

# Lo que dice cada renglón de «Validaciones».
FILA_OK = "OK"
FILA_ERROR = "ERROR"
FILA_DUDA = "DUDA"

RE_ERROR = re.compile(
    r"error|rechaz|inv[aá]lid|no\s+v[aá]lid|no\s+coincide|no\s+corresponde|no\s+se\s+encontr|"
    r"no\s+existe|no\s+cumple|fall[oóa]|duplicad|ya\s+(?:fue\s+|se\s+encuentra\s+)?radicad|"
    r"ya\s+existe|vencid|incorrect|no\s+permitid|no\s+est[aá]\s+habilitad",
    re.I,
)
RE_OK = re.compile(r"validad[oa]\s+ok|\bok\b|\bv[aá]lid[oa]\b|\bcorrect[oa]\b", re.I)
RE_ESPERA = re.compile(r"validando|cargando|procesando|en\s+proceso|espere|subiendo", re.I)
RE_LOTE = dcn.RE_TITULO_RESUMEN
RE_FACTURA = re.compile(r"\b([A-Z]{2,5}\d{4,12})\b")
RE_CONTADOR_RIPS = re.compile(r"Validaciones\s*\[\s*(\d+)\s*\]", re.I)
RE_CONTADOR_SOPORTES = re.compile(
    r"Validaciones\s*\[\s*(\d+)\s*archivos?\s*\]\s*\[\s*Correctos\s*:?\s*(\d*)\s*\|\s*"
    r"Con\s+errores\s*:?\s*(\d*)\s*\]",
    re.I,
)
RE_VALIDAS_A_RADICAR = re.compile(r"Facturas\s+v[aá]lidas\s+a\s+radicar\s*:?\s*(\d+)", re.I)
RE_CANTIDAD = re.compile(r"Cantidad\s+(?:de\s+)?facturas\s*:?\s*(\d+)", re.I)
RE_PORCENTAJE = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")
RE_CERRANDO = re.compile(r"falta\s+poco|cerrando|procesando|espere|cargando", re.I)

logger = logging.getLogger("responder_nueva_eps.radicar")


class Parar(Exception):
    """Para toda la corrida, con un mensaje claro para el auditor."""


class FallaEnvio(Exception):
    """El envío no se pudo radicar y en el portal no quedó nada guardado: se sigue con
    el siguiente."""


class FallaLote(Exception):
    """Algo no cuadró con un lote ya creado: se para la corrida y el lote queda abierto."""


def url_portal(ruta: str) -> str:
    return PORTAL_BASE.rstrip("/") + ruta


def ahora_texto() -> str:
    return f"{datetime.now():%d-%m-%Y %H:%M:%S}"


def hoy_texto() -> str:
    return f"{date.today():%d-%m-%Y}"


def carpeta_salida_por_defecto() -> Path:
    """Una sola carpeta, siempre la misma: ahí vive la memoria de lo ya radicado."""
    raiz = rp.RAIZ_CARTERA if rp.RAIZ_CARTERA.is_dir() else Path.home() / "Documents"
    return raiz / NOMBRE_CARPETA


# ─── La memoria: lo que ya se hizo en el portal ─────────────────────────────


class Estado:
    """ESTADO_RADICACION_NUEVA_EPS.json: los lotes creados, en qué paso va cada uno, el
    piloto y el envío que se estaba guardando. Se escribe completo cada vez (por un
    archivo .parcial que luego se renombra): nunca queda a medias."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta
        datos: dict[str, Any] = {}
        if ruta.exists():
            try:
                datos = json.loads(ruta.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise Parar(
                    f"No pude leer la memoria del robot ({ruta}): {e}. No la borre: mándela a "
                    "Claude. Sin ella el robot no sabe qué facturas ya se radicaron."
                ) from e
        self.lotes: dict[str, dict] = datos.get("lotes") or {}
        self.piloto: dict = datos.get("piloto") or {}
        self.en_curso: dict = datos.get("en_curso") or {}
        self.rechazos: dict[str, dict] = datos.get("rechazos") or {}

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        datos = {
            "version": VERSION,
            "actualizado": ahora_texto(),
            "piloto": self.piloto,
            "en_curso": self.en_curso,
            "lotes": self.lotes,
            "rechazos": self.rechazos,
        }
        temporal = self.ruta.with_name(self.ruta.name + ".parcial")
        temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        temporal.replace(self.ruta)

    def lote_de(self, factura: str) -> tuple[str, dict] | None:
        for numero, lote in self.lotes.items():
            if factura in lote.get("facturas", []):
                return numero, lote
        return None

    def facturas_en_lotes(self) -> set[str]:
        return {f for lote in self.lotes.values() for f in lote.get("facturas", [])}

    def abiertos(self) -> list[tuple[str, dict]]:
        return [(n, lote) for n, lote in self.lotes.items() if lote.get("paso") in PASOS_ABIERTOS]

    def piloto_hoy(self) -> bool:
        return self.piloto.get("fecha") == hoy_texto() and self.piloto.get("paso") == CERRADO

    def anotar_paso(self, numero: str, paso: str, **datos: Any) -> None:
        lote = self.lotes.setdefault(numero, {})
        lote["paso"] = paso
        lote.setdefault("historia", []).append(f"{ahora_texto()} {paso}")
        lote.update(datos)
        if paso == CERRADO and lote.get("piloto"):
            self.piloto = {
                "fecha": hoy_texto(),
                "lote": numero,
                "envio": lote.get("envio", ""),
                "facturas": lote.get("facturas", []),
                "paso": CERRADO,
            }
        self.guardar()


# ─── El mantenimiento del portal ─────────────────────────────────────────────


def fin_de_mantenimiento(momento: datetime) -> datetime | None:
    """Si `momento` cae en una ventana de mantenimiento, o 10 minutos antes de una,
    devuelve cuándo termina esa ventana. Si no, None."""
    for inicio, fin in MANTENIMIENTOS:
        desde = datetime.combine(momento.date(), inicio) - MARGEN_ANTES
        hasta = datetime.combine(momento.date(), fin)
        if desde <= momento < hasta:
            return hasta
    return None


def esperar_mantenimiento(
    page: Any | None,
    reloj: Callable[[], datetime] = datetime.now,
    dormir: Callable[[float], None] | None = None,
) -> bool:
    """Espera a que pase el mantenimiento, avisando cada minuto. Devuelve True si esperó."""
    fin = fin_de_mantenimiento(reloj())
    if fin is None:
        return False
    hasta = fin + timedelta(minutes=1)
    logger.info(
        f"   El portal tiene mantenimiento hasta las {fin:%H:%M}: no empiezo un envío ahora. "
        f"Espero hasta las {hasta:%H:%M} y sigo solo."
    )
    while True:
        ahora = reloj()
        if ahora >= hasta:
            return True
        faltan = (hasta - ahora).total_seconds()
        logger.info(f"   … mantenimiento del portal: faltan {int(faltan // 60) + 1} min")
        tramo = min(60.0, faltan)
        if dormir is not None:
            dormir(tramo)
        elif page is not None:
            page.wait_for_timeout(int(tramo * 1000))
        else:
            time.sleep(tramo)


# ─── La copia de lo que se sube (Z: no se toca) ──────────────────────────────


@dataclass
class Paquete:
    envio: str
    carpeta: Path
    facturas: list[str] = field(default_factory=list)
    rips: list[Path] = field(default_factory=list)
    cuv: list[Path] = field(default_factory=list)
    soportes: list[Path] = field(default_factory=list)
    carpeta_soportes: Path | None = None
    fuera: dict[str, str] = field(default_factory=dict)  # factura -> por qué no va


def copiar_entero(origen: Path, destino: Path) -> None:
    """Copia por un archivo .parcial y lo renombra al final: nunca deja un archivo a medias."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".parcial")
    shutil.copyfile(origen, temporal)
    if temporal.stat().st_size != origen.stat().st_size:
        temporal.unlink(missing_ok=True)
        raise OSError(f"la copia de {origen.name} quedó incompleta")
    temporal.replace(destino)


def nombre_para_subir(ruta: Path) -> str:
    """El nombre con la extensión .pdf en minúscula (el portal no recibe .PDF)."""
    return ruta.stem + ".pdf" if ruta.suffix.lower() == ".pdf" else ruta.name


def preparar_paquete(env: rp.Envio, facturas: Iterable[rp.Factura], destino: Path) -> Paquete:
    """Copia el RIPS, el CUV y los PDF de esas facturas a `destino`. Solo lee el envío."""
    if destino.exists():
        shutil.rmtree(destino)  # la copia de una corrida anterior: es del robot
    paquete = Paquete(envio=env.nombre, carpeta=destino)
    carpeta_soportes = destino / "SOPORTES" / env.nombre
    nombres_usados: dict[str, str] = {}
    for f in facturas:
        rips, cuv = f.rips_elegido, f.cuv_elegido
        if rips is None or cuv is None:
            paquete.fuera[f.numero] = "le falta el RIPS o el CUV (ver la revisión previa)"
            continue
        propios: dict[str, Path] = {}
        repetido = ""
        for s in f.soportes:
            nombre = nombre_para_subir(s.ruta)
            clave = nombre.upper()
            if clave in propios or clave in nombres_usados:
                repetido = nombre
                break
            propios[clave] = s.ruta
        if repetido:
            paquete.fuera[f.numero] = f"dos PDF quedan con el mismo nombre al subirlos: {repetido}"
            continue
        copiar_entero(rips, destino / "RIPS" / (rips.stem + ".json"))
        copiar_entero(cuv, destino / "CUV" / cuv.name)
        paquete.rips.append(destino / "RIPS" / (rips.stem + ".json"))
        paquete.cuv.append(destino / "CUV" / cuv.name)
        for clave, origen in propios.items():
            final = carpeta_soportes / nombre_para_subir(origen)
            copiar_entero(origen, final)
            paquete.soportes.append(final)
            nombres_usados[clave] = f.numero
        paquete.facturas.append(f.numero)
    paquete.carpeta_soportes = carpeta_soportes if paquete.soportes else None
    return paquete


# ─── Lo que se lee en la pantalla ────────────────────────────────────────────

JS_ARCHIVOS = r"""() => {
  // Las casillas de archivos: la de los RIPS, la de los CUV y la de la carpeta de los
  // soportes. Cada una queda marcada con data-robot-archivo.
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const RELLENO = /ELEGIR ARCHIVOS?|NINGUN ARCHIVO SELECCIONADO|SELECCIONAR ARCHIVOS?|EXAMINAR|BROWSE|NO FILE CHOSEN/g;
  const rolDe = t => /SOPORTE|CARPETA/.test(t) ? 'SOPORTES' : /\bCUV\b/.test(t) && !/\bRIPS\b/.test(t) ? 'CUV'
    : /\bRIPS\b/.test(t) && !/\bCUV\b/.test(t) ? 'RIPS' : '';
  document.querySelectorAll('[data-robot-archivo]').forEach(e => e.removeAttribute('data-robot-archivo'));
  const out = [];
  for (const inp of document.querySelectorAll('input[type=file]')) {
    const carpeta = !!(inp.webkitdirectory || inp.hasAttribute('webkitdirectory') || inp.hasAttribute('directory'));
    const textos = [];
    if (inp.id) { const l = document.querySelector('label[for="' + CSS.escape(inp.id) + '"]'); if (l) textos.push(l.textContent); }
    textos.push(inp.getAttribute('aria-label') || '', inp.getAttribute('title') || '');
    let ant = inp.previousElementSibling;
    for (let i = 0; ant && i < 3; i++, ant = ant.previousElementSibling) textos.push(ant.textContent);
    let caja = inp.parentElement;
    for (let i = 0; caja && i < 4; i++, caja = caja.parentElement) {
      const t = norm(caja.innerText || caja.textContent).replace(RELLENO, '').trim();
      if (t.length >= 3) { textos.push(t); break; }
    }
    let rol = carpeta ? 'SOPORTES' : '';
    for (const t of textos) { if (rol) break; rol = rolDe(norm(t)); }
    if (!rol) { const a = (inp.getAttribute('accept') || '').toLowerCase(); rol = a.includes('txt') ? 'CUV' : a.includes('json') ? 'RIPS' : ''; }
    let visible = vis(inp);
    for (let c = inp.parentElement, i = 0; !visible && c && i < 3; i++, c = c.parentElement) visible = vis(c);
    out.push({rol, texto: norm(textos.join(' | ')).slice(0, 200), multiple: !!inp.multiple, carpeta,
              accept: inp.getAttribute('accept') || '', visible, deshabilitado: !!inp.disabled});
    if (rol && !document.querySelector('[data-robot-archivo="' + rol + '"]')) inp.setAttribute('data-robot-archivo', rol);
  }
  return out;
}"""

JS_MARCAR_BOTON = r"""([patron, marca]) => {
  // El botón cuyo texto es `patron` (sin tildes): ni una pestaña ni un botón de paginar.
  const re = new RegExp(patron, 'i');
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim();
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  document.querySelectorAll('[data-robot-boton="' + marca + '"]').forEach(e => e.removeAttribute('data-robot-boton'));
  const SEL = 'button, a, input[type=button], input[type=submit], [role=button]';
  const texto = el => norm(el.tagName === 'INPUT' ? el.value : (el.innerText || el.textContent));
  const cands = [...document.querySelectorAll(SEL)].filter(el => vis(el) && re.test(texto(el)))
    .filter(el => !el.closest('[role=tablist], .nav-tabs, .nav-pills, .pagination, .dataTables_paginate, .dt-paging')
                  && !el.classList.contains('nav-link') && el.getAttribute('role') !== 'tab'
                  && !el.hasAttribute('data-robot-pestana'))
    .sort((a, b) => texto(a).length - texto(b).length);
  const el = cands[0];
  if (!el) return {hay: false};
  el.setAttribute('data-robot-boton', marca);
  return {hay: true, texto: texto(el).slice(0, 80), etiqueta: el.tagName,
          apagado: !!el.disabled || /\bdisabled\b/.test(el.className || '') || el.getAttribute('aria-disabled') === 'true'};
}"""

JS_VENTANAS = r"""() => {
  // Los diálogos que se ven (SweetAlert, modales de Bootstrap…), con sus botones marcados.
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const SEL = '.swal2-popup, .modal.show, [role=dialog], [role=alertdialog], .bootbox, .jconfirm-box';
  document.querySelectorAll('[data-robot-dialogo]').forEach(e => e.removeAttribute('data-robot-dialogo'));
  const vistos = [];
  const out = [];
  for (const d of document.querySelectorAll(SEL)) {
    if (!vis(d) || vistos.some(v => v.contains(d))) continue;
    vistos.push(d);
    const botones = [];
    for (const b of d.querySelectorAll('button, a.btn, input[type=button], input[type=submit]')) {
      if (!vis(b)) continue;
      const marca = out.length + '-' + botones.length;
      b.setAttribute('data-robot-dialogo', marca);
      botones.push({marca, texto: norm(b.tagName === 'INPUT' ? b.value : (b.innerText || b.textContent)),
                    clase: String(b.className || '').slice(0, 80)});
    }
    out.push({texto: norm(d.innerText || d.textContent).slice(0, 500), botones});
  }
  return out;
}"""

JS_TEXTO = r"""() => ((document.body && document.body.innerText) || '').replace(/[ \t]+/g, ' ')"""

JS_AVISOS_FUERA_DE_TABLAS = r"""() => {
  // Los carteles que se ven (como nep.JS_AVISOS), sin lo que está dentro de una tabla: un
  // renglón en rojo es lo que el portal dice de UNA factura, no un error de la pantalla.
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const sel = '.alert, .swal2-popup, .toast, .toast-message, .modal.show .modal-body, ' +
              '.validation-summary-errors, .field-validation-error, .text-danger, .noty_body';
  return [...new Set([...document.querySelectorAll(sel)].filter(e => vis(e) && !e.closest('table'))
    .map(e => (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 300)).filter(Boolean))];
}"""


def texto_visible(page: Any) -> str:
    return str(nep._evaluar(page, JS_TEXTO) or "")


def avisos(page: Any) -> list[str]:
    """Los carteles de la pantalla, sin los renglones de las tablas."""
    return list(nep._evaluar(page, JS_AVISOS_FUERA_DE_TABLAS) or [])


def _sin_tildes(texto: str) -> str:
    return nep._sin_tildes(texto)


def marcar_boton(page: Any, patron: str, marca: str) -> dict:
    return nep._evaluar(page, JS_MARCAR_BOTON, [patron, marca]) or {"hay": False}


def oprimir(page: Any, patron: str, marca: str, que: str, segundos: float | None = None) -> None:
    """Espera el botón `que` (prendido) y lo oprime."""
    segundos = ESPERA_PANTALLA_S if segundos is None else segundos

    def listo() -> bool:
        info = marcar_boton(page, patron, marca)
        return bool(info.get("hay") and not info.get("apagado"))

    if not nep._esperar(page, listo, segundos, f"esperando el botón «{que}»"):
        info = marcar_boton(page, patron, marca)
        estado = "apagado" if info.get("hay") else "no está"
        raise ErrorPortal(f"el botón «{que}» {estado} en la pantalla")
    page.locator(f'[data-robot-boton="{marca}"]').first.click()


def ventanas(page: Any) -> list[dict]:
    return list(nep._evaluar(page, JS_VENTANAS) or [])


def _boton_de_enterado(boton: dict) -> bool:
    return bool(
        re.fullmatch(
            r"\W*(ok|aceptar|entendido|cerrar|continuar|listo|x|×)\W*", boton["texto"], re.I
        )
    )


def atender_ventanas(page: Any, que: str) -> list[str]:
    """Cierra los avisos de enterado (un solo botón: OK, Aceptar…) y devuelve su texto.
    Una ventana que pregunta algo (trae «Cancelar» o más de un botón) no se toca: para."""
    vistos: list[str] = []
    for v in ventanas(page):
        if "CONFIRMO LECTURA" in _sin_tildes(v["texto"]).upper():
            nep.atender_aviso(page, 0)
            continue
        if RE_CERRANDO.search(v["texto"]) and not v["botones"]:
            continue  # adorno: una ventana de «espere» sin botones; quien llama sigue esperando
        botones = v["botones"]
        if len(botones) == 1 and _boton_de_enterado(botones[0]):
            logger.info(f"   El portal dijo: «{v['texto'][:300]}»")
            with contextlib.suppress(PlaywrightError):
                page.locator(f'[data-robot-dialogo="{botones[0]["marca"]}"]').first.click()
            vistos.append(v["texto"])
            continue
        if botones:
            raise ErrorPortal(
                f"en «{que}» salió una ventana que pregunta algo y no la conozco: "
                f"«{v['texto'][:300]}» (botones: {', '.join(b['texto'] for b in botones)}). "
                "No contesté nada."
            )
    return vistos


def avisos_de_error(textos: Iterable[str]) -> list[str]:
    return [t for t in textos if RE_ERROR.search(t)]


def errores_nuevos(page: Any, antes: Iterable[str]) -> list[str]:
    """Los carteles de error que no estaban en `antes`: un cartel fijo de la página (el
    de las fechas de FACTRAMED, por ejemplo) no es la respuesta del portal a un paso."""
    vistos = set(antes)
    return [a for a in avisos_de_error(avisos(page)) if a not in vistos]


class Pantallas:
    """Las pantallas de cada paso (pantallazo, estructura, esqueleto sin datos y código):
    siempre en el piloto y en el reconocimiento; en el masivo, solo cuando algo falla."""

    def __init__(self, carpeta: Path, siempre: bool) -> None:
        self.carpeta = carpeta
        self.siempre = siempre
        self.n = 0

    def paso(self, page: Any, nombre: str, forzar: bool = False) -> str:
        if not (self.siempre or forzar):
            return ""
        self.n += 1
        etiqueta = f"{datetime.now():%H%M%S}_{self.n:02d}_{re.sub(r'[^A-Za-z0-9_-]+', '_', nombre)}"
        try:
            nep.volcar_pantalla(page, self.carpeta, etiqueta)
        except (PlaywrightError, OSError) as e:
            if nep._cerrada(e):
                raise
            logger.warning(f"   (no pude guardar la pantalla {etiqueta}: {nep._primera_linea(e)})")
            return ""
        return etiqueta


# ─── La entrada al portal (a mano) ───────────────────────────────────────────


def hay_sesion(page: Any) -> bool:
    return dcn.hay_sesion(page)


def esperar_entrada(page: Any, segundos: float | None = None) -> bool:
    """El auditor escribe el usuario y la clave en la ventana del robot. El robot solo
    mira si ya está adentro: no lee lo que se escribe."""
    segundos = ESPERA_A_MANO_S if segundos is None else segundos
    logger.info(
        "   Entre usted al portal en la ventana del navegador: escriba el usuario y la clave "
        f"y oprima «Ingresar». Lo espero hasta {int(segundos // 60) or 1} minuto(s)."
    )
    with contextlib.suppress(PlaywrightError):
        page.bring_to_front()
    if nep._esperar(page, lambda: hay_sesion(page), segundos, "esperando que usted entre"):
        logger.info("   Adentro.")
        return True
    return False


def entrar(page: Any) -> None:
    logger.info("Abriendo el portal FACTRAMED …")
    nep._ir(page, url_portal(RUTA_ENTRADA))
    if hay_sesion(page):
        logger.info("   Ya había una sesión abierta.")
    elif not esperar_entrada(page):
        raise Parar(
            "No se entró al portal a tiempo. Vuelva a correr el robot y entre con el usuario "
            "y la clave en la ventana del navegador."
        )
    nep.atender_aviso(page)


def asegurar_sesion(page: Any, url: str) -> None:
    """Si el portal pidió entrar otra vez, espera a que el auditor entre y vuelve a `url`."""
    if dcn.pide_clave(page) or not hay_sesion(page):
        logger.warning("   El portal pide entrar otra vez: se cerró la sesión.")
        if not esperar_entrada(page):
            raise Parar(
                "El portal cerró la sesión y nadie volvió a entrar en 5 minutos. Lo hecho quedó "
                "anotado: corra el mismo comando y sigue donde iba."
            )
        nep.atender_aviso(page, 3)
        nep._ir(page, url)


# ─── Los pasos en el portal ──────────────────────────────────────────────────


def preguntar(texto: str, args: argparse.Namespace) -> bool:
    if args.si:
        logger.info(f"{texto} S (automático)")
        return True
    try:
        respuesta = input(texto + " ").strip().upper()
    except EOFError:
        return False
    logger.info(f"{texto} {respuesta or '(nada)'}")
    return respuesta.startswith("S")


def ir_a_radicar(page: Any) -> None:
    href = nep._evaluar(page, nep.JS_HREF_MENU, MENU_RADICAR_JSON) or url_portal(RUTA_RADICAR_JSON)
    nep._ir(page, href)
    asegurar_sesion(page, href)
    nep.atender_aviso(page, 0)


def marcar_entradas(page: Any) -> dict[str, dict]:
    roles: dict[str, list[dict]] = {}
    for d in nep._evaluar(page, JS_ARCHIVOS) or []:
        if d.get("rol"):
            roles.setdefault(d["rol"], []).append(d)
    return {rol: lista[0] for rol, lista in roles.items()}


def esperar_entradas_de_rips(page: Any) -> dict[str, dict]:
    """El paso 2 del asistente («Subir RIPS»). Si se ve el paso 1, oprime «Siguiente»."""
    fin = time.monotonic() + ESPERA_PANTALLA_S
    siguiente_oprimido = False
    while True:
        entradas = marcar_entradas(page)
        if entradas.get("RIPS", {}).get("visible") and entradas.get("CUV", {}).get("visible"):
            return entradas
        if not siguiente_oprimido:
            info = marcar_boton(page, r"^\W*siguiente\W*$", "siguiente")
            if info.get("hay") and not info.get("apagado"):
                page.locator('[data-robot-boton="siguiente"]').first.click()
                siguiente_oprimido = True
        if time.monotonic() >= fin:
            if entradas.get("RIPS") and entradas.get("CUV"):
                return entradas  # escondidas detrás de un botón bonito: se llenan igual
            raise ErrorPortal(
                "no encontré las casillas «RIPS (.json)» y «CUV (.json|.txt)» de «Radicar JSON»"
            )
        page.wait_for_timeout(int(PAUSA_S * 1000))


def poner_archivos(page: Any, rol: str, archivos: list[Path], info: dict) -> None:
    if len(archivos) > 1 and not info.get("multiple") and not info.get("carpeta"):
        raise ErrorPortal(f"la casilla de {rol} recibe un solo archivo y van {len(archivos)}")
    page.locator(f'[data-robot-archivo="{rol}"]').first.set_input_files([str(a) for a in archivos])


def leer_tabla_con(page: Any, debe_tener: Iterable[str]) -> dict | None:
    """La tabla de la pantalla (con todas sus páginas) que tiene más renglones con alguno
    de los textos de `debe_tener` (los números de factura)."""
    claves = [c.upper() for c in debe_tener]
    mejor, puntos = None, 0
    for tabla in dcn.leer_tablas_visibles(page):
        n = sum(any(c in " ".join(fila).upper() for c in claves) for fila in tabla["filas"])
        if n > puntos:
            mejor, puntos = tabla, n
    return mejor


def clasificar_fila(texto: str) -> str:
    if RE_ERROR.search(texto):
        return FILA_ERROR
    if RE_OK.search(texto):
        return FILA_OK
    return FILA_DUDA


def factura_de_fila(fila: list[str], facturas: Iterable[str]) -> str:
    texto = " ".join(fila).upper()
    for f in facturas:
        if re.search(rf"(?<![A-Z0-9]){re.escape(f.upper())}(?![0-9])", texto):
            return f
    m = RE_FACTURA.search(texto)
    return m.group(1) if m else ""


@dataclass
class Validacion:
    ok: list[str] = field(default_factory=list)
    errores: dict[str, str] = field(default_factory=dict)
    dudas: dict[str, str] = field(default_factory=dict)
    faltan: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)  # carteles de error fuera de la tabla


def esperar_validacion_rips(
    page: Any, paquete: Paquete, base_espera: int = 0, antes: Iterable[str] = ()
) -> Validacion:
    """Espera que la tabla «Validaciones» tenga un renglón por factura y que la pantalla no
    diga «validando» (más veces que antes de escoger los archivos: `base_espera`). Luego
    la lee completa, UNA vez (si pagina con «Siguiente», leerla dos veces leería solo la
    última página), y dice qué dijo el portal de cada factura."""
    esperadas = len(paquete.facturas)
    inicio = time.monotonic()
    ultimo_aviso = inicio
    ultimo_cambio = inicio
    anterior = ""
    lecturas: list[str] = []
    while True:
        texto = texto_visible(page)
        m = RE_CONTADOR_RIPS.search(texto)
        contador = int(m.group(1)) if m else -1
        ocupado = len(RE_ESPERA.findall(texto)) > base_espera
        malos = errores_nuevos(page, antes)
        firma = f"{contador}|{len(texto)}|{ocupado}|{len(malos)}"
        if firma != anterior:
            ultimo_cambio, anterior = time.monotonic(), firma
        lecturas.append(firma)
        quieta = len(lecturas) >= QUIETAS and len(set(lecturas[-QUIETAS:])) == 1
        # Listo cuando la tabla tiene todas las facturas, cuando el portal sacó un cartel
        # de error, o cuando lleva un minuto sin moverse (lo que falte lo dice la lectura).
        if (
            quieta
            and not ocupado
            and (contador >= esperadas or malos or time.monotonic() - ultimo_cambio >= SIN_CAMBIO_S)
        ):
            break
        if time.monotonic() - inicio >= ESPERA_VALIDACION_S:
            raise FallaEnvio(
                f"el portal no terminó de validar los RIPS en {int(ESPERA_VALIDACION_S // 60)} min "
                f"(la tabla dice {max(contador, 0)} de {esperadas})"
            )
        if time.monotonic() - ultimo_aviso >= 15:
            logger.info(f"   … el portal valida los RIPS: {max(contador, 0)} de {esperadas}")
            ultimo_aviso = time.monotonic()
        page.wait_for_timeout(int(PAUSA_S * 1000))
    tabla = leer_tabla_con(page, paquete.facturas)
    if tabla is None:
        dijo = f": el portal dijo «{' | '.join(malos)[:400]}»" if malos else ""
        raise FallaEnvio(f"no encontré la tabla «Validaciones» con las facturas subidas{dijo}")
    resultado = Validacion(avisos=malos)
    vistas: set[str] = set()
    for fila in tabla["filas"]:
        factura = factura_de_fila(fila, paquete.facturas)
        if not factura:
            continue
        vistas.add(factura)
        texto = " ".join(fila)
        clase = clasificar_fila(texto)
        if clase == FILA_OK and RE_ESPERA.search(texto):
            clase = FILA_DUDA  # «Validando…»: todavía no dijo nada
        if clase == FILA_OK:
            resultado.ok.append(factura)
        elif clase == FILA_ERROR:
            resultado.errores[factura] = texto[:400]
        else:
            resultado.dudas[factura] = texto[:400]
    resultado.faltan = [f for f in paquete.facturas if f not in vistas]
    return resultado


def esperar_visor(page: Any, antes: Iterable[str] = ()) -> None:
    """Después de «Validar RIPS y FE»: el «Visor de Datos RIPS» con su botón «Guardar»."""
    inicio = time.monotonic()
    ultimo_aviso = inicio
    while True:
        atender_ventanas(page, "Validar RIPS y FE")
        malos = errores_nuevos(page, antes)
        if malos:
            raise FallaEnvio(f"el portal no validó los RIPS y la FE: «{' | '.join(malos)[:400]}»")
        info = marcar_boton(page, r"^\W*guardar\W*$", "guardar")
        if info.get("hay") and not info.get("apagado"):
            return
        if time.monotonic() - inicio >= ESPERA_VISOR_S:
            raise FallaEnvio(
                f"después de «Validar RIPS y FE» no salió el botón «Guardar» en "
                f"{int(ESPERA_VISOR_S // 60)} min"
            )
        if time.monotonic() - ultimo_aviso >= 15:
            logger.info("   … el portal valida los RIPS y la FE (sigo esperando)")
            ultimo_aviso = time.monotonic()
        page.wait_for_timeout(int(PAUSA_S * 1000))


def esperar_lote(page: Any, antes: Iterable[str] = ()) -> str:
    """Después de «Guardar»: el «Resumen lote de radicación<N>». Devuelve N."""
    inicio = time.monotonic()
    ultimo_aviso = inicio
    while True:
        m = RE_LOTE.search(texto_visible(page))
        if m:
            return m.group(1)
        atender_ventanas(page, "Guardar")
        malos = errores_nuevos(page, antes)
        if malos:
            raise FallaLote(f"después de «Guardar» el portal dijo: «{' | '.join(malos)[:400]}»")
        if time.monotonic() - inicio >= ESPERA_GUARDAR_S:
            raise FallaLote(
                f"después de «Guardar» no salió el número del lote en "
                f"{int(ESPERA_GUARDAR_S // 60)} min"
            )
        if time.monotonic() - ultimo_aviso >= 15:
            logger.info("   … esperando el número del lote (sigo esperando)")
            ultimo_aviso = time.monotonic()
        page.wait_for_timeout(int(PAUSA_S * 1000))


def cantidad_del_lote(page: Any) -> int | None:
    datos = nep._evaluar(page, dcn.JS_CAMPOS_DEL_LOTE) or {}
    for rotulo, valor in datos.get("campos") or []:
        if re.search(r"cantidad\s+(de\s+)?facturas", rotulo, re.I) and re.fullmatch(r"\d+", valor):
            return int(valor)
    m = RE_CANTIDAD.search(texto_visible(page))
    return int(m.group(1)) if m else None


def abrir_pestana(page: Any, nombre: str) -> None:
    info = dcn.abrir_pestana(page, nombre)
    if not info.get("hay"):
        raise FallaLote(f"no encontré la pestaña «{nombre}» del lote")
    if not info.get("abrio"):
        logger.warning(f"   OJO: no estoy seguro de que la pestaña «{nombre}» haya abierto.")


def subir_soportes(page: Any, paquete: Paquete, pantallas: Pantallas) -> None:
    """Pestaña «Subir soportes»: la carpeta, la revisión del portal y «Cargar soportes»."""
    abrir_pestana(page, "Subir soportes")
    if not nep._esperar(page, lambda: marcar_entradas(page).get("SOPORTES"), ESPERA_PANTALLA_S):
        raise FallaLote("no encontré la casilla «Seleccione carpeta de los soportes»")
    info = marcar_entradas(page)["SOPORTES"]
    esperados = len(paquete.soportes)
    if info.get("carpeta"):
        try:
            page.locator('[data-robot-archivo="SOPORTES"]').first.set_input_files(
                str(paquete.carpeta_soportes)
            )
        except PlaywrightError as e:
            if nep._cerrada(e):
                raise
            logger.warning(
                f"   No pude escoger la carpeta entera ({nep._primera_linea(e)}): escojo los "
                f"{esperados} archivos uno por uno."
            )
            poner_archivos(page, "SOPORTES", paquete.soportes, info)
    else:
        poner_archivos(page, "SOPORTES", paquete.soportes, info)
    # El portal revisa los nombres antes de cargar: «Validaciones [N archivos] [Correctos: N |
    # Con errores: 0]» (pantallazo 10 de la guía).
    lecturas: list[tuple] = []

    def revisados() -> tuple | None:
        m = RE_CONTADOR_SOPORTES.search(texto_visible(page))
        if not m:
            return None
        cifras = tuple(int(x) if x else -1 for x in m.groups())
        lecturas.append(cifras)
        listo = (
            cifras[0] >= esperados and cifras[1] >= 0 and cifras[1] + max(cifras[2], 0) >= cifras[0]
        )
        quieto = len(lecturas) >= QUIETAS and len(set(lecturas[-QUIETAS:])) == 1
        return cifras if listo and quieto else None

    cifras = nep._esperar(page, revisados, ESPERA_VALIDACION_S, "el portal revisa los soportes")
    pantallas.paso(page, "soportes_revisados")
    if not cifras:
        visto = lecturas[-1] if lecturas else None
        raise FallaLote(
            f"el portal no terminó de revisar los {esperados} soportes"
            + (f" (dice {visto[0]} archivos, {visto[1]} correctos)" if visto else "")
        )
    total, correctos, con_errores = cifras
    if total != esperados or correctos != esperados or con_errores > 0:
        malos = []
        tabla = leer_tabla_con(page, [p.name for p in paquete.soportes])
        for fila in (tabla or {}).get("filas", []):
            if RE_ERROR.search(" ".join(fila)):
                malos.append(" ".join(fila)[:200])
        raise FallaLote(
            f"el portal revisó {total} soporte(s): {correctos} correctos y {con_errores} con "
            f"errores; se escogieron {esperados}. "
            + (f"Con error: {' | '.join(malos[:10])}" if malos else "")
        )
    logger.info(f"   El portal revisó los {total} soportes: todos correctos.")
    # Lo que pide el navegador se mira desde ANTES de oprimir: si la carga es corta, ya
    # habría salido y vuelto cuando se empezara a mirar.
    antes = avisos(page)
    trafico = dcn.Trafico(page)
    try:
        oprimir(page, r"^\W*cargar\s+soportes\W*$", "cargar", "Cargar soportes")
        esperar_carga(page, trafico, antes)
    finally:
        trafico.soltar()
    pantallas.paso(page, "soportes_cargados")


def esperar_carga(page: Any, trafico: Any, antes: Iterable[str] = ()) -> None:
    """Hasta que la carga termine: sin «Carga en curso», sin peticiones en camino y con la
    pantalla quieta. Si nada se mueve en 10 minutos, para."""
    inicio = time.monotonic()
    ultimo_cambio = inicio
    ultimo_aviso = inicio
    anterior = None
    quietas = 0
    while True:
        texto = texto_visible(page)
        cargando = bool(re.search(r"carga\s+en\s+curso|cargando|subiendo", texto, re.I))
        porcentajes = RE_PORCENTAJE.findall(texto)
        firma = (cargando, tuple(porcentajes[-1:]), len(trafico.en_camino))
        if firma != anterior:
            ultimo_cambio = time.monotonic()
        anterior = firma
        vistos = atender_ventanas(page, "Cargar soportes")
        malos = avisos_de_error(vistos) + errores_nuevos(page, antes)
        if malos:
            raise FallaLote(f"al cargar los soportes el portal dijo: «{' | '.join(malos)[:400]}»")
        ocupado = cargando or bool(trafico.en_camino)
        quietas = 0 if ocupado else quietas + 1
        if quietas >= QUIETAS and time.monotonic() - inicio >= 2:
            logger.info("   Soportes cargados.")
            return
        if time.monotonic() - ultimo_cambio >= ESPERA_SIN_AVANCE_S:
            raise FallaLote(
                f"la carga de soportes no avanzó en {int(ESPERA_SIN_AVANCE_S // 60)} min"
            )
        if time.monotonic() - ultimo_aviso >= 15:
            avance = f" ({porcentajes[-1]} %)" if porcentajes else ""
            logger.info(f"   … cargando los soportes{avance} (sigo esperando)")
            ultimo_aviso = time.monotonic()
        page.wait_for_timeout(int(PAUSA_S * 1000))


@dataclass
class Revision:
    validas: int | None
    facturas: dict[str, str]  # factura -> lo que dice su renglón


def revisar_cierre(page: Any, facturas: list[str]) -> Revision:
    """Pestaña «Cerrar radicación»: lo que dice el portal de cada factura del lote."""
    abrir_pestana(page, "Cerrar radicación")
    lecturas: list[str] = []

    def quieta() -> bool:
        texto = texto_visible(page)
        m = RE_VALIDAS_A_RADICAR.search(texto)
        lecturas.append(f"{m.group(1) if m else ''}|{len(texto)}")
        return bool(m) and len(lecturas) >= QUIETAS and len(set(lecturas[-QUIETAS:])) == 1

    nep._esperar(page, quieta, ESPERA_PANTALLA_S, "esperando «Facturas válidas a radicar»")
    m = RE_VALIDAS_A_RADICAR.search(texto_visible(page))
    tabla = leer_tabla_con(page, facturas) or {"filas": []}
    renglones: dict[str, str] = {}
    for fila in tabla["filas"]:
        factura = factura_de_fila(fila, facturas)
        if factura:
            renglones[factura] = " ".join(fila)[:300]
    return Revision(validas=int(m.group(1)) if m else None, facturas=renglones)


def problemas_del_cierre(revision: Revision, facturas: list[str]) -> list[str]:
    problemas = []
    for f in facturas:
        renglon = revision.facturas.get(f)
        if renglon is None:
            problemas.append(f"{f}: no sale en «Validación de facturas»")
        elif RE_ERROR.search(renglon) or not re.search(r"\bv[aá]lid[oa]\b", renglon, re.I):
            problemas.append(f"{f}: «{renglon}»")
    sobran = [f for f in revision.facturas if f not in facturas]
    if sobran:
        problemas.append(f"el lote trae facturas que el robot no subió: {', '.join(sobran)}")
    if revision.validas is None:
        problemas.append("no se lee «Facturas válidas a radicar»")
    elif revision.validas != len(facturas):
        problemas.append(
            f"«Facturas válidas a radicar» dice {revision.validas} y en el lote van {len(facturas)}"
        )
    return problemas


def lote_cerrado(page: Any) -> bool:
    """El lote ya no dice «Lote abierto» y ya no trae la pestaña «Subir soportes»."""
    texto = _sin_tildes(texto_visible(page)).upper()
    if "LOTE ABIERTO" in texto:
        return False
    hermanas = ["Lote", "Detalle", "Facturas"]
    subir = nep._evaluar(page, dcn.JS_PESTANA, ["Subir soportes", *hermanas]) or {}
    return not subir.get("hay")


def cerrar_lote(page: Any, numero: str, permiso: dict) -> None:
    """«Cerrar radicación» → «Cerra lote» y espera que el portal lo cierre."""
    oprimir(page, r"^\W*cerrar\s+radicacion\W*$", "cerrar", "Cerrar radicación")

    def la_pregunta() -> dict | None:
        for v in ventanas(page):
            if re.search(r"cerrar\s+(el\s+)?lote", _sin_tildes(v["texto"]), re.I) and v["botones"]:
                return v
        return None

    pregunta = nep._esperar(page, la_pregunta, ESPERA_PANTALLA_S, "esperando «¿Está seguro?»")
    if pregunta is None:
        raise FallaLote(
            "al oprimir «Cerrar radicación» no salió la pregunta «¿Está seguro de cerrar el lote?»"
        )
    boton = next(
        (
            b
            for b in pregunta["botones"]
            if re.fullmatch(
                r"\W*(cerra(r)?\s+(el\s+)?lote|s[ií](,?\s+cerrar(lo)?)?|aceptar|confirmar)\W*",
                b["texto"],
                re.I,
            )
        ),
        None,
    )
    if boton is None:
        raise FallaLote(
            "la pregunta de cerrar el lote no trae el botón «Cerra lote» (trae: "
            + ", ".join(b["texto"] for b in pregunta["botones"])
            + ")"
        )
    antes = avisos(page)
    permiso["cerrar"] = True
    try:
        page.locator(f'[data-robot-dialogo="{boton["marca"]}"]').first.click()
        inicio = time.monotonic()
        ultimo_aviso = inicio
        while True:
            if lote_cerrado(page):
                return
            malos = errores_nuevos(page, antes)
            if malos:
                raise FallaLote(
                    f"al cerrar el lote {numero} el portal dijo: «{' | '.join(malos)[:400]}»"
                )
            if time.monotonic() - inicio >= ESPERA_CIERRE_S:
                raise FallaLote(
                    f"el lote {numero} no terminó de cerrarse en {int(ESPERA_CIERRE_S // 60)} min"
                )
            if time.monotonic() - ultimo_aviso >= 15:
                logger.info(f"   … el portal cierra el lote {numero} (sigo esperando)")
                ultimo_aviso = time.monotonic()
            page.wait_for_timeout(int(PAUSA_S * 1000))
    finally:
        permiso["cerrar"] = False


def politica_de_avisos(permiso: dict) -> Callable[[Any], None]:
    """Los avisos propios del navegador. Una pregunta de cerrar el lote se acepta solo
    en el momento de cerrarlo; las demás preguntas se cancelan."""

    def atender(dialogo: Any) -> None:
        tipo = getattr(dialogo, "type", "")
        mensaje = nep._norm(getattr(dialogo, "message", ""))[:300]
        acepta = tipo in ("alert", "beforeunload") or (
            tipo == "confirm"
            and permiso.get("cerrar")
            and re.search(r"cerrar\s+(el\s+)?lote", _sin_tildes(mensaje), re.I)
        )
        logger.info(
            f"   El navegador preguntó ({tipo}): «{mensaje}» → "
            + ("aceptar" if acepta else "cancelar")
        )
        with contextlib.suppress(PlaywrightError):
            dialogo.accept() if acepta else dialogo.dismiss()

    return atender


# ─── Un envío, de principio a fin ────────────────────────────────────────────


@dataclass
class Contexto:
    page: Any
    contexto: Any
    args: argparse.Namespace
    estado: Estado
    salida: Path
    pantallas: Pantallas
    permiso: dict = field(default_factory=dict)
    diagnostico: Any = None


def subir_rips(ctx: Contexto, paquete: Paquete) -> Validacion:
    page = ctx.page
    ir_a_radicar(page)
    ctx.pantallas.paso(page, f"{paquete.envio}_radicar_json")
    entradas = esperar_entradas_de_rips(page)
    ctx.pantallas.paso(page, f"{paquete.envio}_subir_rips")
    base_espera = len(RE_ESPERA.findall(texto_visible(page)))  # lo que dice siempre
    antes = avisos(page)
    poner_archivos(page, "RIPS", paquete.rips, entradas["RIPS"])
    poner_archivos(page, "CUV", paquete.cuv, entradas["CUV"])
    logger.info(
        f"   Subí {len(paquete.rips)} RIPS y {len(paquete.cuv)} CUV. El portal los valida …"
    )
    validacion = esperar_validacion_rips(page, paquete, base_espera, antes)
    ctx.pantallas.paso(page, f"{paquete.envio}_validaciones")
    return validacion


def radicar_envio(
    ctx: Contexto, env: rp.Envio, facturas: list[rp.Factura], piloto: bool
) -> str | None:
    """Radica esas facturas del envío en un lote. Devuelve el número del lote, o None si
    el auditor dijo que no en el piloto."""
    page, args, estado = ctx.page, ctx.args, ctx.estado
    esperar_mantenimiento(page)
    destino = ctx.salida / CARPETA_ROBOT / "para_subir" / env.nombre
    paquete = preparar_paquete(env, facturas, destino)
    for factura, motivo in paquete.fuera.items():
        logger.warning(f"   {factura} no va: {motivo}")
        estado.rechazos[factura] = {"envio": env.nombre, "motivo": motivo, "hora": ahora_texto()}
    for intento in range(1, MAX_INTENTOS_ENVIO + 1):
        if not paquete.facturas:
            estado.guardar()
            raise FallaEnvio("no quedó ninguna factura para subir")
        logger.info(
            f"{env.nombre}: subo {len(paquete.facturas)} factura(s) (intento {intento}): "
            + ", ".join(paquete.facturas)
        )
        validacion = subir_rips(ctx, paquete)
        if validacion.dudas or validacion.faltan:
            nombre = ctx.pantallas.paso(page, f"{env.nombre}_validacion_rara", forzar=True)
            detalle = "; ".join(f"{f}: «{t}»" for f, t in validacion.dudas.items())
            if validacion.faltan:
                detalle += (
                    ("; " if detalle else "") + "sin renglón: " + ", ".join(validacion.faltan)
                )
            raise FallaEnvio(
                f"no entiendo lo que dijo el portal de algunas facturas ({detalle}). No guardé "
                f"nada. Pantalla: {nombre}"
            )
        if validacion.avisos and not validacion.errores:
            nombre = ctx.pantallas.paso(page, f"{env.nombre}_aviso_rips", forzar=True)
            raise FallaEnvio(
                f"el portal sacó un aviso de error y no dice de qué factura: "
                f"«{' | '.join(validacion.avisos)[:400]}». No guardé nada. Pantalla: {nombre}"
            )
        if not validacion.errores:
            break
        for factura, texto in validacion.errores.items():
            logger.warning(f"   El portal marcó {factura}: «{texto}». La saco del envío.")
            estado.rechazos[factura] = {
                "envio": env.nombre,
                "motivo": f"el portal: {texto}",
                "hora": ahora_texto(),
            }
        estado.guardar()
        quedan = [f for f in facturas if f.numero in validacion.ok]
        paquete = preparar_paquete(env, quedan, destino)
    else:
        raise FallaEnvio(
            f"el portal siguió marcando facturas después de {MAX_INTENTOS_ENVIO} intentos"
        )
    logger.info(f"   El portal validó los {len(paquete.facturas)} RIPS: todos sin error.")
    antes = avisos(page)
    oprimir(page, r"^\W*validar\s+rips\s+y\s+fe\W*$", "validar", "Validar RIPS y FE")
    esperar_visor(page, antes)
    ctx.pantallas.paso(page, f"{env.nombre}_visor")
    if piloto and not preguntar(
        f"PILOTO: el portal validó {', '.join(paquete.facturas)}. ¿Oprimo «Guardar»? "
        "(esto crea el lote en FACTRAMED) S/N:",
        args,
    ):
        logger.info("   No oprimí «Guardar»: en el portal no quedó nada.")
        return None
    estado.en_curso = {
        "envio": env.nombre,
        "carpeta": str(env.carpeta),
        "facturas": list(paquete.facturas),
        "piloto": piloto,
        "hora": ahora_texto(),
    }
    estado.guardar()
    antes = avisos(page)
    oprimir(page, r"^\W*guardar\W*$", "guardar", "Guardar")
    numero = esperar_lote(page, antes)
    estado.en_curso = {}
    estado.anotar_paso(
        numero,
        ABIERTO,
        envio=env.nombre,
        carpeta=str(env.carpeta),
        facturas=list(paquete.facturas),
        url=page.url,
        creado=ahora_texto(),
        piloto=piloto,
    )
    logger.info(f"   Lote {numero} creado con {len(paquete.facturas)} factura(s).")
    ctx.pantallas.paso(page, f"lote_{numero}_creado")
    seguir_lote(ctx, numero, paquete, piloto)
    return numero


def seguir_lote(ctx: Contexto, numero: str, paquete: Paquete, piloto: bool) -> None:
    """Desde el paso en que esté el lote: soportes, revisión, cierre y certificado."""
    page, estado = ctx.page, ctx.estado
    lote = estado.lotes[numero]
    facturas = lote["facturas"]
    if lote["paso"] == ABIERTO:
        cantidad = cantidad_del_lote(page)
        if cantidad is not None and cantidad != len(facturas):
            raise FallaLote(
                f"el lote {numero} dice «Cantidad facturas: {cantidad}» y se subieron {len(facturas)}"
            )
        if set(paquete.facturas) != set(facturas):
            raise FallaLote(
                f"para el lote {numero} no pude preparar los archivos de todas sus facturas "
                f"({', '.join(sorted(set(facturas) - set(paquete.facturas)))})"
            )
        logger.info(f"   Lote {numero}: subo {len(paquete.soportes)} soporte(s) …")
        subir_soportes(page, paquete, ctx.pantallas)
        estado.anotar_paso(numero, CARGADO, soportes=len(paquete.soportes))
    if lote["paso"] in (CARGADO, CERRANDO):
        if lote["paso"] == CERRANDO and lote_cerrado(page):
            estado.anotar_paso(numero, CERRADO, cerrado=ahora_texto())
        else:
            revision = revisar_cierre(page, facturas)
            ctx.pantallas.paso(page, f"lote_{numero}_cerrar")
            problemas = problemas_del_cierre(revision, facturas)
            if problemas:
                raise FallaLote(f"el lote {numero} no se cierra: " + " | ".join(problemas[:10]))
            logger.info(f"   Lote {numero}: las {len(facturas)} facturas salen «Válido».")
            if piloto and not preguntar(
                f"PILOTO: el lote {numero} tiene {len(facturas)} factura(s) válidas. ¿Lo cierro? "
                "(esto radica) S/N:",
                ctx.args,
            ):
                logger.info(
                    f"   No cerré el lote {numero}: queda abierto. El mismo comando lo cierra."
                )
                return
            estado.anotar_paso(numero, CERRANDO)
            cerrar_lote(page, numero, ctx.permiso)
            estado.anotar_paso(numero, CERRADO, cerrado=ahora_texto())
        logger.info(f"   Lote {numero} CERRADO: {', '.join(facturas)} radicada(s).")
        ctx.pantallas.paso(page, f"lote_{numero}_cerrado")
    if estado.lotes[numero]["paso"] == CERRADO and not estado.lotes[numero].get("certificado"):
        bajar_certificado(ctx, numero)


def bajar_certificado(ctx: Contexto, numero: str) -> None:
    lote = ctx.estado.lotes[numero]
    carpeta = ctx.salida / CARPETA_CERTIFICADOS / numero
    ya = dcn.certificado_en_carpeta(carpeta)
    if ya is None:
        try:
            r = dcn.bajar_con_clic(
                ctx.page,
                ctx.contexto,
                {"lote": numero, "href": lote["url"]},
                carpeta,
                ctx.diagnostico,
            )
        except (ErrorPortal, PlaywrightError) as e:
            if nep._cerrada(e):
                raise
            logger.warning(
                f"   No pude bajar el certificado del lote {numero} ({nep._primera_linea(e)}). El "
                "lote sí quedó cerrado: el certificado se baja después con "
                f"descargar_certificados_nueva_eps.py --lotes {numero}."
            )
            return
        if r.get("estado") != dcn.BAJADO:
            logger.warning(f"   El lote {numero} no trajo certificado: {r.get('nota', '')}")
            return
        ya = r["ruta"]
    ctx.estado.anotar_paso(numero, CERRADO, certificado=str(ya))
    logger.info(f"   Certificado del lote {numero}: {ya}")


def retomar_lote(ctx: Contexto, numero: str, envios: dict[str, rp.Envio]) -> None:
    """Un lote que quedó abierto en otra corrida: vuelve a su «Resumen» y sigue."""
    lote = ctx.estado.lotes[numero]
    logger.info(f"Lote {numero} ({lote.get('envio')}): quedó en {lote['paso']}. Sigo con él.")
    esperar_mantenimiento(ctx.page)
    env = envios.get(lote.get("envio", ""))
    if env is None:
        carpeta = Path(lote.get("carpeta", ""))
        if not carpeta.is_dir():
            raise FallaLote(f"no encuentro la carpeta del envío del lote {numero}: {carpeta}")
        env = rp.inventario(carpeta)
    nep._ir(ctx.page, lote["url"])
    asegurar_sesion(ctx.page, lote["url"])
    nep.atender_aviso(ctx.page, 0)
    visto = nep._esperar(
        ctx.page, lambda: RE_LOTE.search(texto_visible(ctx.page)), ESPERA_PANTALLA_S
    )
    if not visto or visto.group(1) != numero:
        raise FallaLote(f"la dirección guardada del lote {numero} no abre su «Resumen»")
    if lote_cerrado(ctx.page):
        # Lo terminó alguien a mano en el portal (o el robot alcanzó a cerrarlo antes de
        # cortarse): se anota cerrado y se baja su certificado.
        nota = "" if lote["paso"] == CERRANDO else "lo cerraron en el portal, fuera del robot"
        if nota:
            logger.warning(f"   OJO: el lote {numero} ya está cerrado: {nota}.")
        ctx.estado.anotar_paso(numero, CERRADO, cerrado=ahora_texto(), nota=nota)
    facturas = [env.facturas[f] for f in lote["facturas"] if f in env.facturas]
    paquete = preparar_paquete(
        env, facturas, ctx.salida / CARPETA_ROBOT / "para_subir" / env.nombre
    )
    seguir_lote(ctx, numero, paquete, bool(lote.get("piloto")))


# ─── El Excel de la corrida ──────────────────────────────────────────────────

_COLORES = {
    "RADICADA": "E2EFDA",
    "EN LOTE ABIERTO": "FFF2CC",
    "RETENIDA": "F8CBAD",
    "NO SUBIÓ": "F8CBAD",
    "LISTA, SIN RADICAR": "D9D9D9",
}


def escribir_excel(
    salida: Path, envios: list[rp.Envio], estado: Estado, hoy: date | None = None
) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill

    hoy = hoy or date.today()
    ruta = salida / f"RADICACION_NUEVA_EPS_{hoy:%d%m%Y}.xlsx"
    wb = Workbook()
    wb.remove(wb.active)
    filas = []
    for env in envios:
        for f in env.facturas.values():
            hallado = estado.lote_de(f.numero)
            if hallado and hallado[1].get("paso") == CERRADO:
                situacion, lote, nota = "RADICADA", hallado[0], hallado[1].get("cerrado", "")
            elif hallado:
                situacion, lote, nota = (
                    "EN LOTE ABIERTO",
                    hallado[0],
                    f"paso: {hallado[1].get('paso')}",
                )
            elif f.veredicto == rp.RETENIDA:
                primero = next((h for h in f.hallazgos if h.nivel == rp.ROJO), None)
                situacion, lote = "RETENIDA", ""
                nota = f"{primero.tipo}: {primero.detalle}" if primero else ""
            elif f.numero in estado.rechazos:
                situacion, lote, nota = "NO SUBIÓ", "", estado.rechazos[f.numero].get("motivo", "")
            else:
                situacion, lote, nota = (
                    "LISTA, SIN RADICAR",
                    "",
                    "pasó la revisión; no se ha subido",
                )
            filas.append([
                env.nombre, f.numero, f.veredicto, f.rojos, f.amarillos,
                f.datos.get("total_rips", ""), situacion, lote, nota[:500],
            ])  # fmt: skip
    ws = rp._hoja(
        wb,
        "FACTURAS",
        ["Envío", "Factura", "Revisión previa", "Rojos", "Amarillos", "Valor RIPS",
         "Situación", "Lote", "Nota"],
        [14, 14, 14, 7, 10, 14, 20, 10, 90],
        filas,
    )  # fmt: skip
    for fila in ws.iter_rows(min_row=2):
        color = _COLORES.get(str(fila[6].value))
        if color:
            for c in fila:
                c.fill = PatternFill("solid", fgColor=color)
    lotes = [
        [
            numero, lote.get("envio", ""), len(lote.get("facturas", [])),
            ", ".join(lote.get("facturas", [])), lote.get("paso", ""), lote.get("creado", ""),
            lote.get("cerrado", ""), lote.get("certificado", ""), "sí" if lote.get("piloto") else "",
        ]
        for numero, lote in sorted(estado.lotes.items())
    ]  # fmt: skip
    rp._hoja(
        wb,
        "LOTES",
        [
            "Lote",
            "Envío",
            "Facturas",
            "Cuáles",
            "Paso",
            "Creado",
            "Cerrado",
            "Certificado",
            "Piloto",
        ],
        [10, 14, 9, 60, 18, 19, 19, 60, 7],
        lotes,
    )
    leeme = wb.create_sheet("LEEME")
    for linea in [
        "RADICACIÓN EN FACTRAMED (NUEVA EPS) — lo que hizo el robot radicar_nueva_eps.py",
        f"Hecho el {ahora_texto()}, versión {VERSION}.",
        "",
        "FACTURAS: cada factura de los envíos revisados en esta corrida.",
        "  RADICADA: va en un lote cerrado (hoja LOTES). LISTA, SIN RADICAR: pasó la revisión",
        "  y todavía no se sube. RETENIDA: tiene al menos un rojo en la revisión previa; el",
        "  detalle y el «Qué hacer» están en REVISION_PREVIA_NUEVA_EPS_<ENV>_<fecha>.xlsx.",
        "  NO SUBIÓ: el portal la marcó al validar el RIPS, o no se pudo preparar.",
        "LOTES: todos los lotes que ha creado el robot desde esta carpeta, con su paso.",
        "  Un lote que no dice CERRADO quedó abierto: el mismo comando sigue con él.",
        "",
        "La memoria del robot es ESTADO_RADICACION_NUEVA_EPS.json, en esta misma carpeta.",
        "No la borre: sin ella el robot no sabe qué facturas ya se radicaron.",
    ]:
        leeme.append([linea])
    leeme.column_dimensions["A"].width = 110
    salida.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


# ─── La corrida ──────────────────────────────────────────────────────────────


def revisar(base: Path, salida: Path, pedidos: set[str], ocr: bool) -> list[rp.Envio]:
    carpetas = rp.buscar_envios(base)
    if pedidos:
        carpetas = [c for c in carpetas if rp.nombre_envio(c.name) in pedidos]
    if not carpetas:
        raise Parar(f"No hallé carpetas ENV-… con RIPS\\ o SOPORTES\\ en {base}.")
    logger.info(f"Revisión previa de {len(carpetas)} envío(s) (en Z: solo se lee) …")
    if ocr and not rp.ade._lang_ocr():
        logger.warning(
            "   OJO: no hay OCR (Tesseract): lo escaneado queda sin leer y sale en amarillo."
        )
    faltan = rp.cae.catalogos_que_faltan()
    if faltan:
        logger.warning(
            f"   OJO: falta el catálogo CUPS ({', '.join(faltan)}) en la carpeta del robot: "
            "un código mal leído por el OCR no se reconoce por su descripción y puede salir "
            "en rojo. Vuelva a descomprimir el ZIP completo."
        )
    lector = rp.Lector(salida, ocr=ocr)
    envios = []
    for carpeta in carpetas:
        env = rp.revisar_envio(carpeta, lector, avisar=logger.info)
        ruta = rp.escribir_excel(env, salida)
        logger.info(
            f"  {env.nombre}: {len(env.facturas)} factura(s): {len(env.listas)} lista(s) y "
            f"{len(env.retenidas)} retenida(s). Excel: {ruta.name}"
        )
        envios.append(env)
    lector.guardar()
    return envios


def trabajo_pendiente(
    envios: list[rp.Envio], estado: Estado
) -> list[tuple[rp.Envio, list[rp.Factura]]]:
    ocupadas = estado.facturas_en_lotes()
    trabajo = []
    for env in envios:
        listas = [f for f in env.listas if f.numero not in ocupadas]
        if listas:
            trabajo.append((env, listas))
    return trabajo


def elegir_piloto(
    trabajo: list[tuple[rp.Envio, list[rp.Factura]]], envios: list[rp.Envio], factura: str
) -> tuple[rp.Envio, list[rp.Factura]]:
    if factura:
        buscada = rp.norm_factura(factura)
        for env in envios:
            f = env.facturas.get(buscada)
            if f is None:
                continue
            if f.veredicto != rp.LISTA:
                primero = next((h for h in f.hallazgos if h.nivel == rp.ROJO), None)
                raise Parar(
                    f"La factura {buscada} está RETENIDA"
                    + (f" ({primero.tipo}: {primero.detalle})" if primero else "")
                    + ". Escoja una lista para el piloto."
                )
            for env2, listas in trabajo:
                if env2 is env and f in listas:
                    return env, [f]
            raise Parar(f"La factura {buscada} ya está en un lote: no se sube otra vez.")
        raise Parar(f"No encontré la factura {buscada} en los envíos revisados.")
    if not trabajo:
        raise Parar("No hay ninguna factura lista para el piloto.")
    env, listas = trabajo[0]
    return env, listas[:1]


def resolver_en_curso(estado: Estado, args: argparse.Namespace) -> None:
    """Un «Guardar» que se oprimió sin alcanzar a leer el lote: lo resuelve el auditor."""
    if not estado.en_curso:
        if args.lote or args.olvidar:
            logger.info(
                "No hay ningún «Guardar» sin resolver: no hacen falta --lote ni --olvidar. Sigo."
            )
        return
    curso = estado.en_curso
    if args.lote:
        numero = re.sub(r"\D", "", args.lote)
        if not numero:
            raise Parar(
                f"«{args.lote}» no es un número de lote. Escriba solo el número que sale en "
                "Mis Radicaciones, por ejemplo 748899."
            )
        logger.info(f"Usted dice que el lote {numero} es el de {curso.get('envio')}: sigo con él.")
        estado.en_curso = {}
        estado.anotar_paso(
            numero,
            ABIERTO,
            envio=curso.get("envio", ""),
            carpeta=curso.get("carpeta", ""),
            facturas=curso.get("facturas", []),
            url=url_portal(dcn.RUTA_RESUMEN),
            creado=curso.get("hora", ""),
            piloto=bool(curso.get("piloto")),
            adoptado=True,
        )
        return
    if args.olvidar:
        logger.info(f"Usted dice que no quedó lote de {curso.get('envio')}: lo olvido.")
        estado.en_curso = {}
        estado.guardar()
        return
    raise Parar(
        f"La vez pasada se oprimió «Guardar» para {curso.get('envio')} ({', '.join(curso.get('facturas', []))}) "
        f"a las {curso.get('hora')}, y el robot no alcanzó a leer el número del lote. Mire en "
        "Radicación → Mis Radicaciones si quedó un lote abierto (PENDIENTE) con esas facturas:\n"
        "  - si quedó, corra el mismo comando con --lote <número del lote>;\n"
        "  - si no quedó, córralo con --olvidar.\n"
        "Con RADICAR_NUEVA_EPS.cmd es la opción 5 del menú."
    )


def buscar_url_del_lote(ctx: Contexto, numero: str) -> None:
    """Un lote adoptado con --lote no trae su dirección: se busca en Mis Radicaciones, en
    lo que muestra al abrir y, si no está, filtrando la última semana."""
    lote = ctx.estado.lotes[numero]
    if not lote.get("adoptado"):
        return
    dcn.ir_a_mis_radicaciones(ctx.page)
    filas, _info = dcn.leer_lotes(ctx.page)
    if not any(str(f.get("lote")) == numero for f in filas):
        hoy = date.today()
        with contextlib.suppress(ErrorPortal, dcn.SesionCerrada):
            filas = dcn.filtrar(ctx.page, hoy - timedelta(days=7), hoy + timedelta(days=1)).filas
    for fila in filas:
        registro = dcn.completar_href(fila)
        if str(registro.get("lote")) == numero and registro.get("href"):
            ctx.estado.anotar_paso(numero, lote["paso"], url=registro["href"], adoptado=False)
            return
    raise FallaLote(
        f"no encontré el lote {numero} en Mis Radicaciones de esta cuenta. Revise el número "
        "y que haya entrado con la cuenta que creó el lote"
    )


def reconocer(ctx: Contexto) -> None:
    """Guarda cómo son las pantallas, sin escoger archivos ni oprimir nada que guarde."""
    page = ctx.page
    ctx.pantallas.paso(page, "inicio")
    ir_a_radicar(page)
    ctx.pantallas.paso(page, "radicar_json_paso_1")
    try:
        entradas = esperar_entradas_de_rips(page)
        logger.info(
            "   Casillas de archivos: "
            + "; ".join(f"{rol}: {d.get('texto', '')[:60]}" for rol, d in entradas.items())
        )
    except ErrorPortal as e:
        logger.warning(f"   {e}")
    ctx.pantallas.paso(page, "radicar_json_paso_2")
    href = nep._evaluar(page, nep.JS_HREF_MENU, MENU_MIS_RADICACIONES) or url_portal(
        RUTA_MIS_RADICACIONES
    )
    nep._ir(page, href)
    nep.atender_aviso(page, 0)
    page.wait_for_timeout(2000)
    ctx.pantallas.paso(page, "mis_radicaciones")
    logger.info(f"   Pantallas guardadas en {ctx.pantallas.carpeta}")


def nada_que_hacer(args: argparse.Namespace, estado: Estado, envios: list[rp.Envio]) -> str:
    """Por qué no hace falta abrir el portal (y pedirle a usted que entre), o "" si sí."""
    if args.modo == "reconocer" or estado.abiertos():
        return ""
    if args.modo == "piloto":
        if estado.piloto_hoy():
            return (
                f"El piloto de hoy ya quedó cerrado (lote {estado.piloto.get('lote')}). "
                "Siga con el masivo."
            )
        # Si no hay factura para el piloto (o la de --factura no sirve), para aquí y dice por qué.
        elegir_piloto(trabajo_pendiente(envios, estado), envios, args.factura)
        return ""
    if not trabajo_pendiente(envios, estado):
        return "No hay facturas listas sin radicar en los envíos revisados: no abro el portal."
    return ""


def correr_portal(
    args: argparse.Namespace, salida: Path, estado: Estado, envios: list[rp.Envio]
) -> int:
    nep._exigir_playwright()
    envios_por_nombre = {e.nombre: e for e in envios}
    pantallas = Pantallas(
        salida / CARPETA_ROBOT / "pantallas" / f"{datetime.now():%Y%m%d_%H%M%S}",
        siempre=args.modo in ("piloto", "reconocer"),
    )
    codigo = 0
    args.con_cabeza = not args.sin_ventana
    with nep.sync_playwright() as p:
        navegador, contexto, page, es_del_auditor = nep.abrir_navegador(p, args)
        permiso: dict = {}
        page.on("dialog", politica_de_avisos(permiso))
        page.set_default_timeout(30000)
        ctx = Contexto(
            page, contexto, args, estado, salida, pantallas, permiso,
            dcn.Diagnostico(salida / CARPETA_ROBOT / "diagnostico"),
        )  # fmt: skip
        try:
            entrar(page)
            if args.modo == "reconocer":
                reconocer(ctx)
                return 0
            for numero, _lote in estado.abiertos():
                buscar_url_del_lote(ctx, numero)
                retomar_lote(ctx, numero, envios_por_nombre)
            if args.modo == "piloto":
                if estado.piloto_hoy():
                    logger.info(
                        f"El piloto de hoy ya quedó cerrado (lote {estado.piloto.get('lote')}). "
                        "Siga con el masivo."
                    )
                    return 0
                trabajo = trabajo_pendiente(envios, estado)
                env, facturas = elegir_piloto(trabajo, envios, args.factura)
                logger.info(f"PILOTO: {env.nombre}, factura {facturas[0].numero}.")
                radicar_envio(ctx, env, facturas, piloto=True)
                return 0
            trabajo = trabajo_pendiente(envios, estado)
            if args.max_envios:
                trabajo = trabajo[: args.max_envios]
            if not trabajo:
                logger.info("No hay facturas listas sin radicar en los envíos revisados.")
            fallas_seguidas = 0
            for i, (env, facturas) in enumerate(trabajo, 1):
                logger.info(
                    f"[{i}/{len(trabajo)}] {env.nombre}: {len(facturas)} factura(s) lista(s)."
                )
                try:
                    radicar_envio(ctx, env, facturas, piloto=False)
                    fallas_seguidas = 0
                except FallaEnvio as e:
                    codigo = 1
                    fallas_seguidas += 1
                    nombre = pantallas.paso(page, f"{env.nombre}_falla", forzar=True)
                    logger.error(
                        f"   {env.nombre} NO se radicó: {str(e).rstrip('. ')}. En el portal no "
                        f"quedó nada guardado. ({nombre})"
                    )
                    for f in facturas:
                        estado.rechazos.setdefault(
                            f.numero,
                            {
                                "envio": env.nombre,
                                "motivo": f"el envío falló: {e}",
                                "hora": ahora_texto(),
                            },
                        )
                    estado.guardar()
                    if fallas_seguidas >= MAX_FALLAS_SEGUIDAS:
                        raise Parar(
                            f"{MAX_FALLAS_SEGUIDAS} envíos seguidos fallaron: paro para que alguien mire."
                        ) from e
            return codigo
        except FallaLote as e:
            nombre = pantallas.paso(page, "falla_lote", forzar=True)
            raise Parar(
                f"{str(e).rstrip('. ')}. El lote queda ABIERTO en el portal, tal como está: no "
                f"lo cierro si no cuadra. Pantalla: {nombre or 'sin pantalla'}. Revise y corra el "
                "mismo comando: el robot sigue con ese lote."
            ) from e
        except (FallaEnvio, ErrorPortal) as e:
            nombre = pantallas.paso(page, "falla", forzar=True)
            raise Parar(f"{str(e).rstrip('. ')}. Pantalla: {nombre or 'sin pantalla'}.") from e
        finally:
            if not es_del_auditor:
                with contextlib.suppress(Exception):
                    navegador.close()


def construir_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Radica en FACTRAMED (NUEVA EPS), envío por envío, con revisión previa (ver el docstring).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--modo", required=True, choices=["revisar", "reconocer", "piloto", "masivo"])
    ap.add_argument(
        "--carpeta", default="", help="un ENV-… de Z: o la carpeta que los contiene (solo se lee)"
    )
    ap.add_argument(
        "--salida", default="", help="carpeta de lo que deja el robot (siempre la misma)"
    )
    ap.add_argument("--envio", nargs="*", default=[], help="solo estos envíos: ENV-241772 …")
    ap.add_argument(
        "--factura", default="", help="piloto: la factura (por defecto, la primera lista)"
    )
    ap.add_argument("--max-envios", type=int, default=0, help="masivo: como máximo N envíos")
    ap.add_argument(
        "--lote", default="", help="el lote que quedó de un «Guardar» sin leer (ver el docstring)"
    )
    ap.add_argument("--olvidar", action="store_true", help="no quedó lote de un «Guardar» sin leer")
    ap.add_argument("--sin-ocr", action="store_true", help="no lee lo escaneado (más rápido)")
    ap.add_argument("--lento", action="store_true", help="más despacio, para mirar")
    ap.add_argument("--canal", choices=["chrome", "msedge"], help="usar el Chrome o el Edge del PC")
    ap.add_argument("--cdp", help="conectarse a un Chrome ya abierto: http://127.0.0.1:9222")
    ap.add_argument("--portal", default="", help=argparse.SUPPRESS)
    ap.add_argument("--si", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sin-ventana", action="store_true", help=argparse.SUPPRESS)
    return ap


def main(argv: list[str] | None = None) -> int:
    global PORTAL_BASE
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    args = construir_parser().parse_args(argv)
    if args.portal:
        PORTAL_BASE = nep.PORTAL_BASE = dcn.PORTAL_BASE = args.portal.rstrip("/")
    salida = Path(args.salida) if args.salida else carpeta_salida_por_defecto()
    salida.mkdir(parents=True, exist_ok=True)
    manejadores = nep._preparar_registro(
        salida / CARPETA_ROBOT / f"registro_{datetime.now():%Y%m%d_%H%M%S}.log"
    )
    try:
        logger.info(
            f"Robot de radicación de NUEVA EPS (FACTRAMED), versión {VERSION}. Modo: {args.modo}."
        )
        logger.info(f"Lo que deja el robot: {salida}")
        estado = Estado(salida / ARCHIVO_ESTADO)
        if args.modo == "masivo" and not estado.piloto_hoy():
            raise Parar(
                "Primero el piloto de una factura (G-31): corra el modo piloto y, cuando su lote "
                "quede cerrado, corra el masivo."
            )
        envios: list[rp.Envio] = []
        if args.modo != "reconocer":
            if not args.carpeta:
                raise Parar("Falta --carpeta: el ENV-… de Z: o la carpeta que los contiene.")
            base = Path(args.carpeta)
            if not base.is_dir():
                raise Parar(f"No encuentro la carpeta: {base}")
            rp.ade._silenciar_mupdf()
            pedidos = {rp.nombre_envio(e) for e in args.envio}
            envios = revisar(base, salida, pedidos, ocr=not args.sin_ocr)
        if args.modo in ("piloto", "masivo"):
            resolver_en_curso(estado, args)
        codigo = 0
        try:
            if args.modo != "revisar":
                motivo = nada_que_hacer(args, estado, envios)
                if motivo:
                    logger.info(motivo)
                else:
                    codigo = correr_portal(args, salida, estado, envios)
        finally:
            if envios:  # aunque el robot pare: lo que alcanzó a hacer queda en el Excel
                ruta = escribir_excel(salida, envios, estado)
                logger.info(f"Excel de la corrida: {ruta}")
        logger.info(
            "Listo."
            if codigo == 0
            else "Terminó con envíos sin radicar: mire el registro y el Excel."
        )
        return codigo
    except (Parar, dcn.Parar) as e:
        logger.error(f"[PARÉ] {e}")
        return 1
    except KeyboardInterrupt:
        logger.error(
            "[PARÉ] Usted detuvo el robot. Lo hecho quedó anotado: el mismo comando sigue."
        )
        return 1
    finally:
        nep._cerrar_registro(manejadores)


if __name__ == "__main__":
    sys.exit(main())
