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

ESTADO: v0 — SOLO RECONOCIMIENTO (--explorar). Todavía no radica nada.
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
"""

from __future__ import annotations

import argparse
import contextlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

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


def explorar(cdp: str, salida: Path, preguntar=input) -> Path:  # noqa: ANN001
    """El reconocimiento guiado. Devuelve el ZIP que hay que subir al chat."""
    from playwright.sync_api import sync_playwright

    from radicador_comun import conectar_cdp

    sello = time.strftime("%Y%m%d_%H%M%S")
    carpeta = salida / sello
    with sync_playwright() as pw:
        browser = conectar_cdp(pw, cdp)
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
    args = p.parse_args(argv)
    if not args.explorar:
        p.error(
            "Por ahora el robot de GENESIS solo hace el reconocimiento: use --explorar. "
            "Radicar viene después, con el piloto de 1 glosa (G-59)."
        )
    salida = Path(args.salida).resolve()
    if salida == _RAIZ_DEL_REPO or _RAIZ_DEL_REPO in salida.parents:
        p.error("La salida no puede quedar dentro del repositorio del motor.")
    zip_hecho = explorar(args.cdp, salida)
    print(f"\nListo. Suba este archivo al chat:\n   {zip_hecho}", flush=True)
    print(
        "El bloqueo de GUARDAR ya se quitó. Si va a seguir a mano en GENESIS, recargue "
        "la página (F5) por si acaso.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
