"""responder_glosas_genesis.py — Respuesta a glosas en GENESIS (PROTEGER EPS, antes CAJACOPI).

Portal: https://genesis.protegereps.com
Ruta (fotos que mandó Yesid el 24-11-2026):
    Cuentas Médicas → Notificación Glosa → «Ver detalle» → «Gestionar»
    → formulario «Gestionar Glosa»: valor aceptado IPS, Observaciones, CUV, el .zip,
      el .json y GUARDAR. Al guardar, el portal pregunta «¿Desea actualizar su correo
      de Notificación de Glosa?» (se le da Cancelar).

POR QUÉ EXISTE. Yesid, 24-11-2026 (G-59): «el motor debe tener ese robot porque la
idea es que todo absolutamente todo se radique desde hay sin entrar a otras
paginas».

ESTADO: v1 — RADICA UNA GLOSA POR CORRIDA (--radicar), y pide permiso antes de GUARDAR.
    Lo arma con los nombres internos del reconocimiento del 24-11-2026 17:13
    (GENESIS_RECONOCIMIENTO_20261124_171338). PENDIENTE DE PILOTO.
    - Abre la NG en «Notificación Glosa», busca la factura en «Ver detalle» y le da
      «Gestionar».
    - Llena el valor aceptado (0 por defecto, MG-25), el escrito en Observaciones
      (hasta 4.000 letras), el CUV, el .zip y el .json, y espera el visto verde con
      el que el portal dice que leyó cada archivo.
    - Toma la foto de lo lleno y PREGUNTA en la consola: solo si usted escribe
      GUARDAR, guarda. Si no, lo deja lleno y sin guardar.
    - A «¿Desea actualizar su correo de Notificación de Glosa?» le dice Cancelar.
    - Comprueba en la lista que la NG ya no esté pendiente, y deja las fotos con el
      nombre del Dispensario (HUS574344_AAAAMMDD_HHMMSS_<etapa>.png): son la
      evidencia para «Marcar radicada» con el GI (G-58).
    Todavía no toma glosas de la cola del motor («Radicar respuestas»): eso va
    después del piloto.

    v0 (--explorar), EL RECONOCIMIENTO. Sigue disponible para volver a calibrar.
    Las fotos del portal no traen lo que un robot necesita para no equivocarse: el
    nombre interno de cada casilla y de cada botón. El reconocimiento lo saca de las
    pantallas de verdad, con el auditor al lado:
    - usted entra a GENESIS a mano, en un Chrome aparte (ABRIR_CHROME_GENESIS.cmd):
      el robot nunca ve ni escribe la clave;
    - el robot se engancha a ese Chrome y, en cada pantalla que usted abra, guarda
      la foto, la página (sin lo escrito en las casillas) y la lista de casillas y
      botones con sus nombres internos;
    - GUARDAR, ENVIAR, RADICAR y FINALIZAR quedan BLOQUEADOS mientras corre: aunque
      se les dé clic, no se guarda nada. Al terminar, el bloqueo se quita.
    Con ese volcado se arma el robot (v1), y después va el piloto de 1 glosa.

USO (PowerShell, sesión normal, sin administrador):
    1) Doble clic en tools\\ABRIR_CHROME_GENESIS.cmd: abre un Chrome aparte, con su
       propio perfil, en GENESIS. Los demás Chrome no se cierran.
    2) En ESA ventana, entre a GENESIS con su usuario y su clave, como siempre.
    3) cd C:\\motor-glosas\\repo
       venv\\Scripts\\python.exe tools\\responder_glosas_genesis.py --explorar
    4) Siga los pasos de la consola. Al final dice dónde quedó el ZIP para subirlo
       al chat (D:\\USUARIO CARTERA\\Documents\\GENESIS_RECONOCIMIENTO).

    RADICAR UNA GLOSA (mismos pasos 1 y 2, y después):
       venv\\Scripts\\python.exe tools\\responder_glosas_genesis.py --radicar ^
           --ng NG-454-68001 --factura HUS0000574344 ^
           --observaciones-archivo "D:\\...\\HUS574344_escrito.txt" ^
           --cuv-de "Z:\\...\\ResultadosDoker_HUS574344_....json" ^
           --adjuntos "D:\\...\\respuesta.pdf" "D:\\...\\ACUERDO_03_DE_2018.pdf" ^
           --json "Z:\\...\\Rips_HUS574344.json"
       (en PowerShell, cada renglón termina en ` y no en ^). Con --zip se le da un
       .zip ya armado en lugar de --adjuntos. Las fotos quedan en
       D:\\USUARIO CARTERA\\Documents\\GENESIS_EVIDENCIA.
       - En el PC de cartera, el share de radicación (\\\\Prime\\radicacion_2026) es
         Z:. Si se le da la ruta con \\\\Prime, como la lista el índice de soportes del
         motor, y no abre, el robot prueba solo la letra que Windows tiene mapeada
         (25-11-2026: el CUV de la HUS0000574344 no abrió por \\\\Prime).
       - Si falta el .txt, un archivo o el Chrome de GENESIS, lo dice en una línea y no
         abre el portal.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import shutil
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

PORTAL = "genesis.protegereps.com"
CDP_POR_DEFECTO = "http://127.0.0.1:9224"
_DOCUMENTOS_DEL_PC = Path(r"D:\USUARIO CARTERA\Documents")
_RAIZ_DEL_REPO = Path(__file__).resolve().parent.parent

# Lo que persiste datos en el portal. Mientras corre el reconocimiento no pasa.
BLOQUEO_JS = r"""
(() => {
  window.__bloqueoMotor = true;
  if (window.__bloqueoMotorPuesto) return;
  window.__bloqueoMotorPuesto = true;
  const PROHIBIDO = /\b(guardar|enviar|radicar|finalizar|grabar)\b/i;
  const textoDe = el => (el.innerText || el.value || el.getAttribute('aria-label') ||
                         el.getAttribute('title') || '').trim();
  const aviso = texto => {
    let caja = document.getElementById('__aviso_motor');
    if (!caja) {
      caja = document.createElement('div');
      caja.id = '__aviso_motor';
      caja.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:2147483647;' +
        'background:#b91c1c;color:#fff;font:bold 15px sans-serif;padding:10px;text-align:center';
      (document.body || document.documentElement).appendChild(caja);
    }
    caja.textContent = texto;
  };
  const frenar = (e, el) => {
    if (!window.__bloqueoMotor || !el || !PROHIBIDO.test(textoDe(el))) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    aviso('Reconocimiento del motor: «' + textoDe(el) + '» está bloqueado. No se guarda nada.');
  };
  document.addEventListener('click', e => {
    const el = e.target && e.target.closest
      ? e.target.closest('button, input[type=submit], input[type=button], a, [role=button]')
      : null;
    frenar(e, el);
  }, true);
  document.addEventListener('submit', e => frenar(e, e.submitter), true);
})();
"""

QUITAR_BLOQUEO_JS = r"""
(() => {
  window.__bloqueoMotor = false;
  const caja = document.getElementById('__aviso_motor');
  if (caja) caja.remove();
})();
"""

# La lista de casillas y botones, con sus nombres internos. Nunca lo escrito en ellas.
INVENTARIO_JS = r"""
() => {
  const corto = (s, n) => (s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const esBoton = el => el.tagName === 'INPUT' &&
    ['button', 'submit', 'reset'].includes((el.getAttribute('type') || '').toLowerCase());
  const atributos = el => {
    const a = {};
    for (const at of el.attributes) {
      if (at.name === 'style') continue;
      if (at.name === 'value' && !esBoton(el)) continue;
      a[at.name] = corto(at.value, 160);
    }
    return a;
  };
  const etiqueta = el => {
    if (el.labels && el.labels.length) return corto(el.labels[0].innerText, 100);
    const id = el.getAttribute('id');
    if (id) {
      const l = document.querySelector('label[for="' + CSS.escape(id) + '"]');
      if (l) return corto(l.innerText, 100);
    }
    const caja = el.closest('label, td, mat-form-field, .form-group, div');
    return caja ? corto(caja.innerText, 100) : '';
  };
  const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const campo = el => ({
    tag: el.tagName.toLowerCase(), atributos: atributos(el), etiqueta: etiqueta(el),
    visible: visible(el),
  });
  const boton = el => ({
    tag: el.tagName.toLowerCase(), atributos: atributos(el),
    texto: corto(el.innerText || (esBoton(el) ? el.value : '') ||
                 el.getAttribute('aria-label') || el.getAttribute('title') || '', 100),
    visible: visible(el),
  });
  const todos = (sel, f) => Array.from(document.querySelectorAll(sel)).slice(0, 400).map(f);
  return {
    url: location.href,
    titulo: document.title,
    campos: todos('input:not([type=button]):not([type=submit]):not([type=reset]), textarea, select, ' +
                  '[contenteditable=true], [role=combobox], [role=textbox]', campo),
    botones: todos('button, [role=button], input[type=button], input[type=submit], a, ' +
                   '[ng-click], [onclick]', boton),
    tablas: Array.from(document.querySelectorAll('table')).slice(0, 8).map(t => ({
      atributos: atributos(t),
      cabeza: Array.from(t.querySelectorAll('th')).map(h => corto(h.innerText, 50)),
      filas: t.querySelectorAll('tr').length,
    })),
    dialogos: todos('[role=dialog], .modal, .modal-dialog, md-dialog, mat-dialog-container', el => ({
      tag: el.tagName.toLowerCase(), atributos: atributos(el), texto: corto(el.innerText, 300),
    })),
  };
}
"""

# La página tal cual, pero sin lo escrito en las casillas ni los scripts.
HTML_SIN_DATOS_JS = r"""
() => {
  const c = document.documentElement.cloneNode(true);
  c.querySelectorAll('input').forEach(i => {
    const t = (i.getAttribute('type') || '').toLowerCase();
    if (!['button', 'submit', 'reset'].includes(t)) i.removeAttribute('value');
  });
  c.querySelectorAll('textarea').forEach(t => { t.textContent = ''; });
  c.querySelectorAll('script').forEach(s => s.remove());
  const aviso = c.querySelector('#__aviso_motor');
  if (aviso) aviso.remove();
  return '<!doctype html>\n' + c.outerHTML;
}
"""

PASOS = (
    (
        "lista",
        "En el Chrome de GENESIS abra Cuentas Médicas → Notificación Glosa, la lista de glosas.",
    ),
    (
        "detalle",
        "Abra «Ver detalle» de una glosa de PROTEGER (por ejemplo, la NG-456-68001).",
    ),
    (
        "gestionar",
        "Dele clic a «Gestionar»: se abre «Gestionar Glosa». NO escriba nada ni "
        "adjunte archivos: solo déjelo abierto.",
    ),
)


def salida_por_defecto() -> Path:
    if _DOCUMENTOS_DEL_PC.is_dir():
        return _DOCUMENTOS_DEL_PC / "GENESIS_RECONOCIMIENTO"
    return Path(tempfile.gettempdir()) / "genesis_reconocimiento"


def instalar_bloqueo(page: Any) -> None:
    """GUARDAR, ENVIAR, RADICAR y FINALIZAR no hacen nada, en la página y en sus marcos,
    y tampoco en lo que se abra después."""
    with contextlib.suppress(Exception):
        page.add_init_script(BLOQUEO_JS)
    for marco in page.frames:
        with contextlib.suppress(Exception):
            marco.evaluate(BLOQUEO_JS)


def quitar_bloqueo(page: Any) -> None:
    for marco in page.frames:
        with contextlib.suppress(Exception):
            marco.evaluate(QUITAR_BLOQUEO_JS)


def volcar_pantalla(page: Any, carpeta: Path, nombre: str) -> dict:
    """La foto, la página de cada marco (sin lo escrito) y la lista de casillas y
    botones. Devuelve el resumen: cuántas casillas y botones vio, por marco."""
    carpeta.mkdir(parents=True, exist_ok=True)
    resumen: dict[str, Any] = {"pantalla": nombre, "url": page.url, "marcos": []}
    with contextlib.suppress(Exception):
        page.screenshot(path=str(carpeta / f"{nombre}.png"), full_page=True)
    inventario = []
    for n, marco in enumerate(page.frames):
        try:
            datos = marco.evaluate(INVENTARIO_JS)
            html = marco.evaluate(HTML_SIN_DATOS_JS)
        except Exception as e:  # noqa: BLE001 — un marco que no se deja leer no tumba nada
            inventario.append({"marco": n, "url": getattr(marco, "url", ""), "error": str(e)[:200]})
            continue
        (carpeta / f"{nombre}_marco{n}.html").write_text(html, encoding="utf-8")
        datos["marco"] = n
        inventario.append(datos)
        resumen["marcos"].append(
            {"marco": n, "campos": len(datos["campos"]), "botones": len(datos["botones"])}
        )
    (carpeta / f"{nombre}.json").write_text(
        json.dumps(inventario, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return resumen


def _pagina_de_genesis(browser: Any) -> Any:
    """La pestaña de GENESIS del Chrome del auditor (o la primera, si no hay)."""
    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
    paginas = list(ctx.pages)
    page = next((p for p in paginas if PORTAL in (p.url or "")), paginas[0] if paginas else None)
    if page is None:
        page = ctx.new_page()
    return page


def conectar_a_genesis(pw, cdp: str):  # noqa: ANN001, ANN201
    """El Chrome que abrió ABRIR_CHROME_GENESIS.cmd. Si no está, lo dice en una línea."""
    from radicador_comun import SesionNoDisponible, conectar_cdp

    try:
        return conectar_cdp(pw, cdp)
    except SesionNoDisponible:
        raise DatoMalo(
            f"No encuentro el Chrome de GENESIS en {cdp}. Ábralo con "
            "tools\\ABRIR_CHROME_GENESIS.cmd (sesión normal), entre a GENESIS y vuelva a "
            "correr el robot."
        ) from None


def explorar(cdp: str, salida: Path, preguntar=input) -> Path:  # noqa: ANN001
    """El reconocimiento guiado. Devuelve el ZIP que hay que subir al chat."""
    from playwright.sync_api import sync_playwright

    sello = time.strftime("%Y%m%d_%H%M%S")
    carpeta = salida / sello
    with sync_playwright() as pw:
        browser = conectar_a_genesis(pw, cdp)
        page = _pagina_de_genesis(browser)
        if PORTAL not in (page.url or ""):
            print(
                f"[OJO] La pestaña que veo no es de GENESIS ({page.url or 'vacía'}). Entre a "
                "GENESIS en el Chrome que abrió ABRIR_CHROME_GENESIS.cmd.",
                flush=True,
            )
        instalar_bloqueo(page)
        print(
            "Listo: GUARDAR, ENVIAR, RADICAR y FINALIZAR quedaron BLOQUEADOS en esa "
            "ventana mientras dure esto. No se guarda nada en el portal.",
            flush=True,
        )
        resumenes = []
        pasos = list(PASOS)
        n = 0
        while True:
            n += 1
            if pasos:
                nombre, texto = pasos.pop(0)
                respuesta = preguntar(f"\nPaso {n}. {texto}\nCuando la vea, presione Enter… ")
            else:
                nombre = f"otra{n}"
                respuesta = preguntar(
                    f"\nPaso {n}. Si quiere que vea otra pantalla, ábrala y presione "
                    "Enter. Para terminar, escriba FIN y Enter… "
                )
            if (respuesta or "").strip().upper() == "FIN":
                break
            page = _pagina_de_genesis(browser)
            instalar_bloqueo(page)
            page.wait_for_timeout(1500)
            r = volcar_pantalla(page, carpeta, f"paso{n}_{nombre}")
            resumenes.append(r)
            marcos = ", ".join(
                f"marco {m['marco']}: {m['campos']} casillas y {m['botones']} botones"
                for m in r["marcos"]
            )
            print(f"   Guardada: {r['url']} ({marcos or 'sin marcos legibles'})", flush=True)
        quitar_bloqueo(page)
    (carpeta / "LEAME.txt").write_text(
        "Reconocimiento de GENESIS para el robot de PROTEGER (G-59).\n"
        f"Hecho el {time.strftime('%d/%m/%Y %H:%M')} con tools/responder_glosas_genesis.py "
        "--explorar.\n\n"
        "Cada paso tiene su foto (.png), la página de cada marco sin lo escrito en las "
        "casillas (.html) y la lista de casillas y botones con sus nombres internos "
        "(.json).\nNo se guardó nada en el portal: GUARDAR, ENVIAR, RADICAR y FINALIZAR "
        "estaban bloqueados.\n\n" + json.dumps(resumenes, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    zip_base = salida / f"GENESIS_RECONOCIMIENTO_{sello}"
    return Path(shutil.make_archive(str(zip_base), "zip", root_dir=carpeta))


# ─── v1: radicar UNA glosa ──────────────────────────────────────────────
# Los nombres salen del reconocimiento del 24-11-2026 17:13
# (GENESIS_RECONOCIMIENTO_20261124_171338): el portal es AngularJS, y los
# atributos ng-* son lo que no cambia entre una glosa y otra.
LISTA_FILAS = 'tr[ng-repeat^="X in listadoNotificacionesTemp"]'
LISTA_FILTRO = 'input[ng-model="filtroNotificaciones"]'
VER_DETALLE = 'i[ng-click^="verNotificacionesDetalle"]'
DETALLE_FILAS = 'tr[ng-repeat^="X in listadoNotificacionesDetalle"]'
GESTIONAR = 'i[ng-click^="obtenerDetalleGlosas"]'
MODAL = "#modalGestion"
FILAS_SERVICIO = 'tr[ng-repeat^="x in modalGestion.listadoServicios"]'
VALOR_ACEPTADO = "#Valor_Glosar_IPS_{n}"
OBSERVACIONES = 'textarea[ng-model="x.COMENTARIO"]'
CASILLA_CUV = 'input[ng-model="modalGestion.cuv"]'
ARCHIVO_ZIP = "#fileSoporte"
ARCHIVO_JSON = "#fileSoporte_JSON"
VISTO_ZIP = 'i[ng-show="modalGestion.soporteB64"]'
VISTO_JSON = 'i[ng-show="modalGestion.soporteB64_JSON"]'
BOTON_GUARDAR = 'input[ng-click="guardarGestion()"]'
REFRESCAR_LISTA = 'i[ng-click="verNotificaciones()"]'
VOLVER_A_LA_LISTA = 'i[ng-click^="Atras"]'
MAXIMO_OBSERVACION = 4000  # el maxlength de la casilla
_NG = re.compile(r"^NG-\d+-\d+$")
_EVIDENCIA_DEL_PC = _DOCUMENTOS_DEL_PC / "GENESIS_EVIDENCIA"

# Las ventanas que el portal abre al guardar (la pregunta del correo, el aviso de
# que quedó). No se sabe todavía cómo son: se buscan las de siempre, y lo que se
# ve queda escrito en el resultado.
VENTANAS_JS = r"""
() => {
  const visible = el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const sel = '.swal2-popup, .sweet-alert, .swal-modal, .jconfirm-box, [role=alertdialog], ' +
              '[role=dialog], .modal.open, #toast-container .toast';
  return Array.from(document.querySelectorAll(sel))
    .filter(el => el.id !== 'modalGestion' && !el.closest('#modalGestion') && visible(el))
    .map(el => ({
      texto: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 500),
      botones: Array.from(el.querySelectorAll('button, a, input[type=button], input[type=submit]'))
        .filter(visible).map(b => (b.innerText || b.value || '').trim()).filter(Boolean),
    }));
}
"""


class DatoMalo(ValueError):
    """Lo que se le dio al robot no sirve para radicar; se dice por qué."""


class PortalNoAcepto(RuntimeError):
    """El portal no dejó el formulario como se llenó; el robot para sin guardar."""


def texto_para_genesis(texto: str) -> str:
    """El escrito como lo recibe la casilla «Observaciones» de GENESIS.

    25-11-2026, piloto de la NG-454-68001: la casilla borró el signo «$» («VALOR
    OBJETADO DE  1.012.500»). Los valores van con «PESOS». El «%» va como «POR
    CIENTO» por precaución: ese día no se alcanzó a ver si también lo borra. El PDF
    que va en el .zip los sigue llevando con su signo.
    """
    t = re.sub(r"\$\s?(\d(?:[\d.,]*\d)?)", r"\1 PESOS", texto or "")
    return re.sub(r"\s?%", " POR CIENTO", t)


def lo_que_cambio(esperado: str, quedo: str) -> str:
    """En palabras, qué le hizo la casilla al escrito."""
    borrados = sorted(set(esperado) - set(quedo))
    if borrados:
        return "GENESIS borró " + ", ".join(f"«{c}»" for c in borrados) + "."
    esperado, quedo = esperado.strip(), quedo.strip()
    if len(quedo) < len(esperado):
        return f"GENESIS lo cortó: quedaron {len(quedo)} de {len(esperado)} letras."
    return "GENESIS lo cambió."


@dataclass
class Respuesta:
    ng: str
    factura: str
    observaciones: str
    cuv: str
    zip: Path
    json: Path
    valor_aceptado: int = 0
    glosa: str = ""


@dataclass
class Resultado:
    estado: str  # RADICADA, POR_VERIFICAR, SIN_GUARDAR o ERROR
    detalle: str
    fotos: list[str] = field(default_factory=list)
    mensajes: list[str] = field(default_factory=list)


def factura_corta(factura: str) -> str:
    """HUS0000574344 → HUS574344, como la escribe GENESIS."""
    m = re.match(r"^\s*HUS0*(\d+)\s*$", str(factura or ""), re.IGNORECASE)
    return f"HUS{m.group(1)}" if m else str(factura or "").strip().upper()


def leer_cuv(ruta: Path) -> str:
    """El CUV de la respuesta del Ministerio (ResultadosDoker_….json)."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise DatoMalo(f"No pude leer el CUV de {ruta}: {e}") from None
    cuv = (
        str((datos or {}).get("CodigoUnicoValidacion") or "").strip()
        if isinstance(datos, dict)
        else ""
    )
    if not cuv:
        raise DatoMalo(f"{Path(ruta).name} no trae el CUV (CodigoUnicoValidacion).")
    return cuv


def ruta_que_abre(ruta: Path) -> Path:
    """La ruta, o la misma por la otra vía del share de radicación si la escrita no abre.

    25-11-2026: el CUV de la HUS0000574344 no abrió por \\\\Prime ([Errno 22]) en la
    sesión de Yesid, y la misma carpeta por Y: sí. Si no abre por ninguna, se devuelve la
    escrita, y el que la lee dice por qué.
    """
    from radicador_comun import rutas_equivalentes

    candidatas = rutas_equivalentes(ruta)
    for c in candidatas:
        try:
            with open(c, "rb"):
                pass
        except (
            OSError
        ):  # adorno: se prueba la ruta siguiente; si ninguna abre, abajo se dice «no abre»
            continue
        if c != str(ruta):
            print(f"{ruta} no abrió; uso {c}", flush=True)
        return Path(c)
    if len(candidatas) > 1:
        print(f"[!] {ruta} no abre, ni por {candidatas[1]}.", file=sys.stderr, flush=True)
    return Path(ruta)


def leer_escrito(ruta: Path) -> str:
    """El escrito para «Observaciones», del .txt que se le da al robot.

    Si el .txt no está o no se deja leer, el robot lo dice en una línea y no abre el
    portal. El 25-11-2026 le llegó una ruta de ejemplo, con corchetes, y soltó un error
    largo de Python.
    """
    ruta = Path(ruta)
    try:
        return ruta.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        pista = (
            " Esa ruta trae corchetes: es un ejemplo, cámbiela por la del .txt."
            if "[" in str(ruta)
            else ""
        )
        raise DatoMalo(
            f"No encuentro el escrito (--observaciones-archivo): {ruta}.{pista}"
        ) from None
    except UnicodeDecodeError:
        raise DatoMalo(
            f"El escrito de {ruta} no está en UTF-8: guárdelo con Set-Content … -Encoding UTF8."
        ) from None
    except OSError as e:
        raise DatoMalo(f"No pude leer el escrito de {ruta}: {e}") from None


def armar_zip(adjuntos: list[Path], destino: Path) -> Path:
    """Los adjuntos en un .zip, con su nombre y sin carpetas."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for a in adjuntos:
            z.write(a, a.name)
    return destino


def validar(r: Respuesta) -> list[str]:
    """Lo que falta o está mal, en palabras. Vacío si se puede radicar."""
    malos = []
    if not _NG.match(r.ng or ""):
        malos.append(f"La NG «{r.ng}» no tiene la forma de GENESIS (NG-454-68001).")
    if not re.match(r"^HUS\d+$", factura_corta(r.factura)):
        malos.append(f"La factura «{r.factura}» no es del hospital (HUS…).")
    texto = (r.observaciones or "").strip()
    if not texto:
        malos.append("El escrito (Observaciones) está vacío.")
    elif len(texto) > MAXIMO_OBSERVACION:
        malos.append(
            f"El escrito tiene {len(texto)} letras y la casilla de GENESIS recibe "
            f"{MAXIMO_OBSERVACION}: no se corta a ciegas."
        )
    if not (r.cuv or "").strip():
        malos.append("Falta el CUV.")
    if r.valor_aceptado < 0:
        malos.append("El valor aceptado no puede ser negativo.")
    for nombre, ruta, ext in (("el .zip", r.zip, ".zip"), ("el .json", r.json, ".json")):
        if not ruta or not Path(ruta).is_file():
            malos.append(f"No encuentro {nombre}: {ruta}")
        elif Path(ruta).suffix.lower() != ext:
            malos.append(f"{Path(ruta).name} no es {ext}.")
    return malos


def _foto(page: Any, carpeta: Path, corta: str, etapa: str, fotos: list[str]) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{corta}_{time.strftime('%Y%m%d_%H%M%S')}_{etapa}.png"
    with contextlib.suppress(Exception):
        page.screenshot(path=str(ruta), full_page=True)
        fotos.append(str(ruta))


def _columna(tabla_filas: Any, encabezado: str) -> int:
    """Qué columna es la de ese encabezado, en la tabla de esas filas."""
    tabla = tabla_filas.first.locator("xpath=ancestor::table[1]")
    cabezas = tabla.locator("thead th").all_inner_texts() or tabla.locator("th").all_inner_texts()
    for n, c in enumerate(cabezas):
        if c.strip().upper() == encabezado:
            return n
    raise RuntimeError(f"La tabla no tiene la columna «{encabezado}»: {cabezas}")


def _ir_a_la_lista(page: Any) -> bool:
    """Deja la pantalla en la lista de pendientes. False si la lista quedó vacía."""
    # El «No existen glosas para mostrar» que deja GENESIS al guardar tapa el botón de
    # volver (25-11-2026): primero se le da OK.
    contestar_ventanas(page, [])
    if "#/notglosa" not in (page.url or ""):
        page.evaluate("location.hash = '#/notglosa'")
    with contextlib.suppress(Exception):
        if page.locator(VOLVER_A_LA_LISTA).first.is_visible():
            page.locator(VOLVER_A_LA_LISTA).first.click()
    try:
        page.locator(LISTA_FILAS).first.wait_for(state="visible", timeout=20000)
        return True
    except Exception:  # noqa: BLE001
        if page.get_by_text("No hay notificaciones para mostrar").first.is_visible():
            return False
        raise


def fila_de_la_ng(page: Any, ng: str) -> Any:
    if not _ir_a_la_lista(page):
        raise DatoMalo(f"La lista de pendientes de GENESIS está vacía: la {ng} no está.")
    filas = page.locator(LISTA_FILAS)
    col = _columna(filas, "NUMERO NG")  # antes de filtrar, mientras hay filas
    with contextlib.suppress(Exception):
        page.locator(LISTA_FILTRO).first.fill(ng)
        page.wait_for_timeout(300)
    for n in range(filas.count()):
        fila = filas.nth(n)
        if not fila.is_visible():
            continue
        if fila.locator("td, th").nth(col).inner_text().strip() == ng:
            return fila
    raise DatoMalo(f"La {ng} no está en la lista de glosas pendientes de GENESIS.")


def fila_de_la_factura(page: Any, factura: str, glosa: str = "") -> Any:
    filas = page.locator(DETALLE_FILAS)
    filas.first.wait_for(state="visible", timeout=30000)
    col_fac = _columna(filas, "FACTURA")
    col_glosa = _columna(filas, "NUMERO GLOSA")
    corta = factura_corta(factura)
    halladas = []
    for n in range(filas.count()):
        fila = filas.nth(n)
        celdas = fila.locator("td, th")
        if factura_corta(celdas.nth(col_fac).inner_text()) != corta:
            continue
        if glosa and celdas.nth(col_glosa).inner_text().strip() != glosa:
            continue
        halladas.append(fila)
    if len(halladas) != 1:
        raise DatoMalo(
            f"En el detalle hay {len(halladas)} glosas de {corta}"
            + (f" con el número {glosa}" if glosa else "")
            + ": el robot no escoge. Dígale cuál con --glosa (FD-…)."
        )
    return halladas[0]


def llenar(page: Any, r: Respuesta) -> None:
    """El formulario «Gestionar Glosa», con el visto verde de cada archivo."""
    modal = page.locator(MODAL)
    servicios = modal.locator(FILAS_SERVICIO)
    servicios.first.wait_for(state="visible", timeout=30000)
    if servicios.count() != 1:
        raise DatoMalo(
            f"Esta glosa trae {servicios.count()} servicios en GENESIS. La v1 del robot "
            "radica las de un solo servicio; esta va a mano por ahora."
        )
    valor = modal.locator(VALOR_ACEPTADO.format(n=0))
    valor.fill(str(int(r.valor_aceptado)))
    valor.dispatch_event("keyup")
    servicios.first.locator(OBSERVACIONES).fill(r.observaciones.strip())
    modal.locator(CASILLA_CUV).fill(r.cuv.strip())
    modal.locator(ARCHIVO_ZIP).set_input_files(str(r.zip))
    modal.locator(ARCHIVO_JSON).set_input_files(str(r.json))
    for visto, nombre in ((VISTO_ZIP, "el .zip"), (VISTO_JSON, "el .json")):
        try:
            modal.locator(visto).wait_for(state="visible", timeout=30000)
        except Exception:  # noqa: BLE001
            raise PortalNoAcepto(
                f"GENESIS no mostró el visto verde de {nombre}: no lo leyó. El robot se "
                "detuvo sin guardar."
            ) from None
    escrito = servicios.first.locator(OBSERVACIONES).input_value()
    if escrito.strip() != r.observaciones.strip():
        raise PortalNoAcepto(
            "El escrito no quedó igual en Observaciones: "
            + lo_que_cambio(r.observaciones, escrito)
            + " El robot se detuvo sin guardar. No oprima GUARDAR en Chrome: recargue la "
            "página (F5)."
        )


# Lo que GENESIS pregunta o avisa al guardar, y qué se le contesta. Lo mostró el piloto
# de la NG-454-68001 (25-11-2026): primero puede preguntar por el correo, después pide
# «Confirmar ¿Guardar gestion realizada?» (Continuar / Cancelar) y, ya guardada, dice
# «No existen glosas para mostrar» (OK). El robot solo llega aquí si la persona escribió
# GUARDAR: contestar «Continuar» es lo que ella autorizó. Ese día el robot no conocía
# esa pregunta y se quedó esperando; el «Continuar» lo dio Yesid a mano.
VENTANAS_AL_GUARDAR = (
    (
        re.compile(r"correo", re.IGNORECASE),
        re.compile(r"cancelar|^\s*no\s*$", re.IGNORECASE),
        "→ El robot le dio Cancelar a la pregunta del correo.",
    ),
    (
        re.compile(r"guardar\s+gesti", re.IGNORECASE),
        re.compile(r"continuar|^\s*s[ií]\s*$|aceptar", re.IGNORECASE),
        "→ El robot le dio Continuar a «¿Guardar gestión realizada?».",
    ),
    (
        re.compile(r"no\s+existen\s+glosas", re.IGNORECASE),
        re.compile(r"^\s*ok\s*$|aceptar|cerrar", re.IGNORECASE),
        "→ GENESIS avisó que la NG ya no tiene glosas pendientes; el robot le dio OK.",
    ),
)
_VENTANAS = (
    ".swal2-popup, .sweet-alert, .swal-modal, .jconfirm-box, [role=alertdialog], "
    "[role=dialog]:not(#modalGestion), .modal.open:not(#modalGestion)"
)


def contestar_ventanas(page: Any, mensajes: list[str]) -> bool:
    """Contesta las ventanas conocidas de GENESIS que estén a la vista. True si contestó."""
    contesto = False
    for patron, boton, nota in VENTANAS_AL_GUARDAR:
        try:
            caja = page.locator(_VENTANAS).filter(has_text=patron)
            if not caja.count() or not caja.first.is_visible():
                continue
            botones = caja.first.locator("button, a, input[type=button]").filter(has_text=boton)
            if not botones.count():
                continue
            botones.first.click(timeout=5000)
        except Exception:  # noqa: BLE001  # adorno: una ventana que se cerró sola no tumba nada; la siguiente se mira igual
            continue
        contesto = True
        if nota not in mensajes:
            mensajes.append(nota)
    return contesto


def guardar(page: Any, esperar_ms: int = 20000) -> list[str]:
    """Guarda, contesta las preguntas de GENESIS y devuelve lo que dijo el portal."""
    mensajes: list[str] = []

    def _dialogo(d: Any) -> None:  # una ventana del navegador (alert o confirm)
        mensajes.append(f"[{d.type}] {d.message}")
        if re.search(r"correo", d.message or "", re.IGNORECASE):
            d.dismiss()
        else:
            d.accept()

    page.on("dialog", _dialogo)
    page.locator(BOTON_GUARDAR).click()
    vistos: set[str] = set()
    fin = time.monotonic() + esperar_ms / 1000
    cerrado_desde = 0.0  # cuándo se cerró el formulario: un rato más para leer el aviso
    while time.monotonic() < fin:
        page.wait_for_timeout(500)
        for v in page.evaluate(VENTANAS_JS) or []:
            texto = v.get("texto") or ""
            if texto and texto not in vistos:
                vistos.add(texto)
                mensajes.append(texto)
        if contestar_ventanas(page, mensajes):
            cerrado_desde = 0.0  # contestó algo: el portal sigue trabajando
            continue
        if page.locator(MODAL).first.is_visible():
            cerrado_desde = 0.0
        elif not cerrado_desde:
            cerrado_desde = time.monotonic()
        elif time.monotonic() - cerrado_desde > 1.5:
            break
    with contextlib.suppress(Exception):
        page.remove_listener("dialog", _dialogo)
    return mensajes


def sigue_pendiente(page: Any, ng: str) -> bool:
    """¿La NG sigue en la lista de pendientes después de refrescarla?"""
    _ir_a_la_lista(page)
    with contextlib.suppress(Exception):
        page.locator(REFRESCAR_LISTA).first.click()
        page.wait_for_timeout(2500)
    try:
        fila_de_la_ng(page, ng)
        return True
    except DatoMalo:
        return False


def radicar_en_pagina(
    page: Any,
    r: Respuesta,
    evidencias: Path,
    preguntar: Callable[[str], str] = input,
) -> Resultado:
    """Toda la radicación de UNA glosa en la pestaña de GENESIS ya abierta."""
    corta = factura_corta(r.factura)
    fotos: list[str] = []
    fila = fila_de_la_ng(page, r.ng)
    fila.locator(VER_DETALLE).first.click()
    fila_de_la_factura(page, r.factura, r.glosa).locator(GESTIONAR).first.click()
    page.locator(MODAL).first.wait_for(state="visible", timeout=30000)
    try:
        llenar(page, r)
    except PortalNoAcepto as e:
        _foto(page, evidencias, corta, "sin_guardar", fotos)
        raise PortalNoAcepto(f"{e} Foto: {fotos[-1]}" if fotos else str(e)) from None
    _foto(page, evidencias, corta, "lleno", fotos)
    respuesta = preguntar(
        f"\nQuedó lleno el formulario de {r.ng} ({corta}). Revíselo en el Chrome de GENESIS.\n"
        "Para GUARDAR escriba GUARDAR y Enter. Con cualquier otra cosa queda lleno y sin "
        "guardar… "
    )
    if (respuesta or "").strip().upper() != "GUARDAR":
        return Resultado(
            "SIN_GUARDAR", "Usted no escribió GUARDAR: quedó lleno, sin guardar.", fotos
        )
    mensajes = guardar(page)
    _foto(page, evidencias, corta, "guardado", fotos)
    if sigue_pendiente(page, r.ng):
        _foto(page, evidencias, corta, "lista", fotos)
        return Resultado(
            "POR_VERIFICAR",
            f"Se le dio Guardar, pero la {r.ng} sigue en la lista de pendientes. Mírela en "
            "el portal antes de volver a intentarlo: radicar dos veces le hace daño al hospital.",
            fotos,
            mensajes,
        )
    _foto(page, evidencias, corta, "lista", fotos)
    return Resultado(
        "RADICADA", f"La {r.ng} ya no está en la lista de pendientes.", fotos, mensajes
    )


def radicar(cdp: str, r: Respuesta, evidencias: Path, preguntar=input) -> Resultado:  # noqa: ANN001
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = conectar_a_genesis(pw, cdp)
        page = _pagina_de_genesis(browser)
        if PORTAL not in (page.url or ""):
            raise DatoMalo(
                f"La pestaña que veo no es de GENESIS ({page.url or 'vacía'}). Entre a GENESIS "
                "en el Chrome que abrió ABRIR_CHROME_GENESIS.cmd."
            )
        return radicar_en_pagina(page, r, evidencias, preguntar)


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--explorar",
        action="store_true",
        help="el reconocimiento guiado del portal (no guarda nada en GENESIS)",
    )
    p.add_argument("--cdp", default=CDP_POR_DEFECTO, help="el Chrome de ABRIR_CHROME_GENESIS.cmd")
    p.add_argument("--salida", default=str(salida_por_defecto()))
    p.add_argument(
        "--radicar", action="store_true", help="radicar UNA glosa (pide permiso antes de guardar)"
    )
    p.add_argument("--ng", default="", help="NG-454-68001")
    p.add_argument("--factura", default="", help="HUS0000574344")
    p.add_argument("--glosa", default="", help="FD-1139-68001, si la NG trae varias de esa factura")
    p.add_argument("--observaciones-archivo", default="", help="el escrito, en un .txt")
    p.add_argument("--valor-aceptado", type=int, default=0)
    p.add_argument("--cuv", default="")
    p.add_argument("--cuv-de", default="", help="ResultadosDoker_….json, de donde se lee el CUV")
    p.add_argument("--zip", default="", help="el .zip ya armado")
    p.add_argument("--adjuntos", nargs="*", default=[], help="o los archivos para armarlo")
    p.add_argument("--json", default="", help="el .json de la factura (RIPS)")
    p.add_argument(
        "--evidencias",
        default=str(_EVIDENCIA_DEL_PC if _DOCUMENTOS_DEL_PC.is_dir() else salida_por_defecto()),
    )
    args = p.parse_args(argv)
    if args.radicar:
        return _main_radicar(p, args)
    if not args.explorar:
        p.error(
            "Diga qué hacer: --explorar (el reconocimiento) o --radicar (una glosa, con su "
            "piloto: G-59)."
        )
    salida = Path(args.salida).resolve()
    if salida == _RAIZ_DEL_REPO or _RAIZ_DEL_REPO in salida.parents:
        p.error("La salida no puede quedar dentro del repositorio del motor.")
    try:
        zip_hecho = explorar(args.cdp, salida)
    except DatoMalo as e:
        print(f"\n[!] {e}", file=sys.stderr, flush=True)
        return 2
    print(f"\nListo. Suba este archivo al chat:\n   {zip_hecho}", flush=True)
    print(
        "El bloqueo de GUARDAR ya se quitó. Si va a seguir a mano en GENESIS, recargue "
        "la página (F5) por si acaso.",
        flush=True,
    )
    return 0


def _main_radicar(p: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    evidencias = Path(args.evidencias).resolve()
    if evidencias == _RAIZ_DEL_REPO or _RAIZ_DEL_REPO in evidencias.parents:
        p.error("Las fotos no pueden quedar dentro del repositorio del motor.")
    try:
        texto = ""
        if args.observaciones_archivo:
            original = leer_escrito(ruta_que_abre(Path(args.observaciones_archivo)))
            texto = texto_para_genesis(original)
            if texto != original:
                print(
                    "En GENESIS los valores van con «PESOS» y el porcentaje con «POR CIENTO»: "
                    "la casilla borra el «$». El PDF del .zip los lleva con su signo.",
                    flush=True,
                )
        cuv = args.cuv or (leer_cuv(ruta_que_abre(Path(args.cuv_de))) if args.cuv_de else "")
        if args.zip and args.adjuntos:
            raise DatoMalo("Dele el .zip armado (--zip) o los archivos (--adjuntos), no los dos.")
        zip_ruta = ruta_que_abre(Path(args.zip)) if args.zip else None
        if args.adjuntos:
            adjuntos = [ruta_que_abre(Path(a)) for a in args.adjuntos]
            faltan = [str(a) for a in adjuntos if not a.is_file()]
            if faltan:
                raise DatoMalo(f"No encuentro estos adjuntos: {faltan}")
            corta = factura_corta(args.factura)
            zip_ruta = armar_zip(
                adjuntos,
                evidencias / f"{corta}_RESPUESTA_{time.strftime('%Y%m%d_%H%M%S')}.zip",
            )
            print(f"Armé el .zip con {len(args.adjuntos)} archivo(s): {zip_ruta}", flush=True)
        r = Respuesta(
            ng=args.ng.strip().upper(),
            factura=args.factura,
            observaciones=texto,
            cuv=cuv,
            zip=zip_ruta or Path(""),
            json=ruta_que_abre(Path(args.json)) if args.json else Path(""),
            valor_aceptado=args.valor_aceptado,
            glosa=args.glosa.strip().upper(),
        )
        malos = validar(r)
        if malos:
            raise DatoMalo("\n  - ".join(["No se radica:"] + malos))
        res = radicar(args.cdp, r, evidencias)
    except DatoMalo as e:
        print(f"\n[!] {e}", file=sys.stderr, flush=True)
        return 2
    except PortalNoAcepto as e:
        print(f"\n[!] {e}", file=sys.stderr, flush=True)
        return 1
    print(f"\n{res.estado}: {res.detalle}", flush=True)
    for m in res.mensajes:
        print(f"   El portal dijo: {m}", flush=True)
    for f in res.fotos:
        print(f"   Foto: {f}", flush=True)
    if res.estado == "RADICADA":
        print(
            "\nEn el motor (Bandeja nueva), «Marcar radicada» de esta glosa: en «Carpeta del "
            "GI», el consecutivo del gestor y la foto «_guardado», el PDF y el .zip (G-58).",
            flush=True,
        )
    return 0 if res.estado == "RADICADA" else 1


if __name__ == "__main__":
    raise SystemExit(main())
