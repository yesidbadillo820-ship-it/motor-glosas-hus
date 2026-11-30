"""responder_glosas_fomag.py — Respuesta de glosas RATIFICADAS en FOMAG (Horus Health).

Portal: https://horus2.horus-health.com  (administrado por Fiduprevisora).

FLUJO EN LA WEB (verificado con pantallazos):

  1. Login: email + contraseña + reCAPTCHA "No soy un robot" + botón INGRESAR.
     OJO: el reCAPTCHA NO se puede resolver de forma desatendida. Por eso el bot
     usa un PERFIL DE NAVEGADOR PERSISTENTE: la primera vez corrés con
     --con-cabeza, resolvés el captcha vos a mano, y la sesión queda guardada en
     disco. Las siguientes corridas reusan esa sesión (mientras no expire) y ya
     no piden captcha.

  2. Menú: Cuentas médicas → Auditoría  (URL /cuentasMedicas/auditoria).

  3. Cuadro naranja "Facturas prestador": se clickea para desplegar las
     pestañas con contadores:
       RADICADAS · PENDIENTES · RATIFICADAS · CONCILIACIÓN · CONSOLIDADO ·
       HISTÓRICO CONCILIACIÓN

  4. Pestaña RATIFICADAS (default). Por cada factura:
       a) Escribir la factura en "Número factura" → botón FILTRAR.
       b) Click en el botón verde "RESPUESTA" de la fila.
       c) Se abre el formulario "Respuesta" (1 fila por servicio glosado). Por
          cada fila, EN ESTE ORDEN:
            - "Cod Rta2 RAT" (dropdown): elegir RE9901.
            - "Detalle Rta 2 prestador" (lápiz ✏️): cargar el texto de respuesta.
            - "Archivo": subir el PDF <factura>.pdf  (ANTES del ✓: una vez
              guardada la fila queda bloqueada y el botón de Archivo se apaga).
            - Guardar la fila con el ✓ ("chulito") → cartel "Respuesta guardada
              con exito!".
       d) Pantallazo de evidencia ANTES de que cierre la página.
       e) "GUARDAR RESPUESTA" (botón verde, arriba a la derecha) → vuelve a la
          grilla.

RESPUESTA ESTÁNDAR (igual para todas las ratificadas, salvo --cod/--texto-archivo):
  Código  : RE9901  ("la glosa siendo justificada ha podido ser subsanada
            totalmente" → el HUS no acepta la glosa ratificada y mantiene la
            objeción / pide conciliación).
  Detalle : el texto fijo TEXTO_RATIFICADA_DEFAULT (ver abajo).

CREDENCIALES (variables de entorno, NUNCA en el código ni en el comando):
    setx FOMAG_USER 1098612385@fomag.com
    setx FOMAG_PASSWORD <contraseña>
    (cerrar y reabrir la terminal para que las tome)

USO:
    REM 1) Primera corrida del día: iniciar sesión a mano (resolvés el captcha)
    py responder_glosas_fomag.py --listar --con-cabeza

    REM 2) PILOTO seguro: carga código + detalle + PDF pero NO guarda nada
    py responder_glosas_fomag.py --responder --solo HUS511575 ^
        --pdf-dir "D:\\...\\FOMAG\\GLOSAS\\2026\\5-JUNIO\\PDF" ^
        --con-cabeza --sin-guardar

    REM 3) Responder UNA factura de verdad (con browser visible para mirar)
    py responder_glosas_fomag.py --responder --solo HUS511575 ^
        --pdf-dir "D:\\...\\FOMAG\\GLOSAS\\2026\\5-JUNIO\\PDF" --con-cabeza

    REM 4) Lote: varias facturas
    py responder_glosas_fomag.py --responder ^
        --lista "D:\\FOMAG\\ratificadas.txt" ^
        --pdf-dir "D:\\...\\FOMAG\\GLOSAS\\2026\\5-JUNIO\\PDF" ^
        --reporte "D:\\FOMAG\\reporte_ratificadas.csv"

    REM Inventario de la pestaña a CSV (read-only)
    py responder_glosas_fomag.py --listar --reporte "D:\\FOMAG\\ratificadas.csv"

INSTALACIÓN (una vez):
    py -m pip install playwright openpyxl
    py -m playwright install chromium
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

try:
    from playwright.sync_api import (
        Page,
        TimeoutError as PlaywrightTimeout,
        sync_playwright,
    )
except ImportError:
    Page = object  # type: ignore[assignment,misc]
    PlaywrightTimeout = Exception  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]

_AQUI = str(Path(__file__).resolve().parent)
if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)
from _sin_confirmar import (  # noqa: E402  (lo que el portal no confirmó, A2 27-11-2026)
    NO_CONFIRMADA,
    aviso_radicacion,
    resumen_sin_confirmar,
)


def _exigir_playwright() -> None:
    if sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta playwright.\n"
            "    py -m pip install playwright\n"
            "    py -m playwright install chromium\n"
        )
        sys.exit(2)


PORTAL_BASE = "https://horus2.horus-health.com"
PORTAL_LOGIN = f"{PORTAL_BASE}/"
PORTAL_AUDITORIA = f"{PORTAL_BASE}/cuentasMedicas/auditoria"

# Pestañas de "Facturas prestador" (texto normalizado → texto del match laxo).
TABS = {
    "RADICADAS": "RADICADAS",
    "PENDIENTES": "PENDIENTES",
    "RATIFICADAS": "RATIFICADAS",
    "CONCILIACION": "CONCILIACION",
    "CONSOLIDADO": "CONSOLIDADO",
    "HISTORICO": "HISTORICO",
}

# Código de respuesta por default para ratificadas: el HUS no acepta la glosa
# ratificada (la glosa, siendo justificada, pudo ser subsanada totalmente).
COD_RTA2_DEFAULT = "RE9901"

# Texto fijo de respuesta a la ratificada (transcrito del portal HUS). El portal
# acepta tildes/ñ, así que va tal cual.
TEXTO_RATIFICADA_DEFAULT = (
    "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA DADA EN "
    "TRÁMITE DE LA GLOSA INICIAL Y SE DA CONTINUACIÓN AL PROCESO DE CONFORMIDAD "
    "CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 Y EL ARTÍCULO 20 DEL DECRETO "
    "4747 DE 2007. SE SOLICITA LA PROGRAMACIÓN DE LA FECHA DE CONCILIACIÓN DE "
    "AUDITORÍA MÉDICA Y/O TÉCNICA ENTRE LAS PARTES. DE NO LLEGARSE A ACUERDO, "
    "SE ELEVARÁ EL CONFLICTO ANTE LA SUPERINTENDENCIA NACIONAL DE SALUD SEGÚN "
    "LO DISPUESTO EN EL ART. 126 DE LA LEY 1438/2011. CUALQUIER INFORMACIÓN AL "
    "CORREO ELECTRÓNICO INSTITUCIONAL: CARTERA@HUS.GOV.CO, "
    "GLOSASYDEVOLUCIONES@HUS.GOV.CO, VENTANILLA ÚNICA DE LA ESE HUS CARRERA 33 "
    "NO. 28-126. NOTA: DE ACUERDO CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, DE "
    "NO OBTENERSE RESPUESTA A LA GLOSA RATIFICADA EN LOS TÉRMINOS ESTABLECIDOS, "
    "SE DARÁ POR LEVANTADA LA RESPECTIVA OBJECIÓN."
)

# Perfil de navegador persistente por default: guarda cookies/sesión para no
# tener que resolver el reCAPTCHA en cada corrida.
PERFIL_DEFAULT = Path.home() / ".fomag_horus_profile"

logger = logging.getLogger("responder_fomag")


# ─── Setup ──────────────────────────────────────────────────────────────────


def setup_logging(log_file: Path | None = None) -> None:
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def cargar_credenciales() -> tuple[str, str]:
    user = os.environ.get("FOMAG_USER", "").strip()
    password = os.environ.get("FOMAG_PASSWORD", "").strip()
    if not user or not password:
        sys.stderr.write(
            "ERROR: faltan credenciales. Setealas con:\n"
            "    setx FOMAG_USER 1098612385@fomag.com\n"
            "    setx FOMAG_PASSWORD <contraseña>\n"
            "Despues cerra y reabri la terminal.\n"
        )
        sys.exit(2)
    return user, password


# ─── Helpers de texto / DOM ─────────────────────────────────────────────────


def _norm(s: str) -> str:
    """Mayúsculas, sin tildes ni combinantes, espacios colapsados."""
    s = unicodedata.normalize("NFKD", (s or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def _norm_col(s: str) -> str:
    """Como _norm pero sin puntuación ni espacios — para matchear encabezados:
    'Cod Rta2 RAT' → 'CODRTA2RAT', 'Detalle Rta 2 prestador' → 'DETALLERTA2PRESTADOR'."""
    base = _norm(s)
    return "".join(c for c in base if c.isalnum())


def _primer_visible(loc):
    """Primer elemento VISIBLE de un locator, o None (los .first a secas pueden
    agarrar plantillas ocultas del DOM)."""
    try:
        n = loc.count()
    except Exception:
        return None
    for i in range(n):
        e = loc.nth(i)
        try:
            if e.is_visible():
                return e
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba el siguiente; si ninguno se ve, quien llama lo dice)
    return None


def _dir_debug() -> Path:
    """Carpeta para volcados de diagnóstico (screenshots / HTML)."""
    out = Path("debug_screenshots")
    out.mkdir(exist_ok=True)
    return out


def _screenshot_debug(page: Page, etiqueta: str) -> Path | None:
    ruta = _dir_debug() / f"{time.strftime('%H%M%S')}_{etiqueta}.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  📸 Screenshot de diagnóstico: {ruta}")
        return ruta
    except Exception as e:
        logger.warning(f"  No pude tomar screenshot: {e}")
        return None


def _disparar_eventos(campo, *eventos: str) -> None:
    """Dispara eventos DOM (input/change/blur) sobre el campo para que el form
    de Angular registre el valor cargado por script."""
    campo.evaluate(
        "(el, evs) => { for (const t of evs) el.dispatchEvent(new Event(t, {bubbles:true})); }",
        list(eventos),
    )


def _goto_tolerante(page: Page, url: str) -> None:
    """goto esperando domcontentloaded; si el portal (lento) no lo emite a
    tiempo, alcanza con el commit de la navegación."""
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
    except PlaywrightTimeout:
        page.goto(url, wait_until="commit", timeout=90000)


# ─── Login (perfil persistente + reCAPTCHA manual) ──────────────────────────


def _en_login(page: Page) -> bool:
    """True si estamos en la pantalla de LOGIN. Se detecta por el campo de
    contraseña + botón INGRESAR / 'RECUPERAR CONTRASEÑA' (solo existen acá).
    OJO: la pantalla de login dice 'Bienvenido' igual que el header de adentro,
    así que ese texto NO sirve para detectar sesión."""
    try:
        if page.locator("text=/RECUPERAR CONTRASE/i").count() > 0:
            return True
        pwd = _primer_visible(page.locator("input[type='password']"))
        ingresar = _primer_visible(
            page.locator(
                "button:has-text('INGRESAR'), button:has-text('Ingresar'), input[type='submit']"
            )
        )
        if pwd is not None and ingresar is not None:
            return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo mira si está en el login; si no puede, dice que no)
    return False


def _logueado(page: Page) -> bool:
    """True si estamos DENTRO del portal (no en la pantalla de login)."""
    if _en_login(page):
        return False
    try:
        url = page.url or ""
        if any(
            s in url
            for s in (
                "/inicio",
                "/cuentasMedicas",
                "/aseguramiento",
                "/historicos",
                "/rips",
                "/solicitudes",
            )
        ):
            return True
        # Ítems del menú lateral que sólo existen ya adentro.
        for t in ("Cuentas medicas", "Aseguramiento", "Informe prestador"):
            if page.get_by_text(t, exact=False).count() > 0:
                return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo mira si ya entró; si no puede, el login lo intenta)
    return False


def login(page: Page, user: str, password: str, timeout_login_s: int = 240) -> None:
    """Inicia sesión en Horus. Si el perfil persistente ya tiene sesión válida,
    no hace nada. Si no, completa email + contraseña y ESPERA a que el humano
    resuelva el reCAPTCHA y la página entre (el captcha no se automatiza)."""
    logger.info("Abriendo el portal FOMAG (Horus)…")
    _goto_tolerante(page, PORTAL_LOGIN)
    page.wait_for_timeout(2500)

    if _logueado(page):
        logger.info("Sesión ya activa (perfil persistente). No hace falta login.")
        return

    email = _primer_visible(
        page.locator(
            "input[type='email'], input[type='text'], "
            "input[name*='user' i], input[name*='mail' i], input[formcontrolname*='user' i]"
        )
    )
    pwd = _primer_visible(page.locator("input[type='password']"))
    if email is not None and pwd is not None:
        try:
            email.click()
            email.fill(user)
            pwd.click()
            pwd.fill(password)
            # Disparar input/change/blur para que el form de Angular registre
            # los valores y habilite INGRESAR.
            for campo in (email, pwd):
                try:
                    _disparar_eventos(campo, "input", "change", "blur")
                except Exception:
                    pass  # adorno: si falla, no pasa nada (si Angular no toma el valor, INGRESAR no se habilita y el login avisa)
            logger.info("  Email y contraseña cargados.")
        except Exception as e:
            logger.warning(f"  No pude autollenar el formulario ({e}); completalo a mano.")
    else:
        logger.warning("  No encontré los campos de login; completá email y contraseña a mano.")

    logger.info(
        "\n  👉 RESOLVÉ el reCAPTCHA ('No soy un robot') y hacé clic en INGRESAR "
        "en la ventana del browser.\n"
        f"     (El captcha no se automatiza; te espero hasta {timeout_login_s}s.)\n"
    )

    deadline = time.time() + timeout_login_s
    while time.time() < deadline:
        if _logueado(page):
            logger.info("Login OK — sesión iniciada.")
            page.wait_for_timeout(1500)
            return
        page.wait_for_timeout(1000)
    _screenshot_debug(page, "login_no_completado")
    raise RuntimeError(
        f"No se completó el login en {timeout_login_s}s. Corré con --con-cabeza, "
        "resolvé el captcha y dale INGRESAR."
    )


# ─── Navegación a la grilla (Auditoría → cuadro naranja → pestaña) ──────────


def _pestanas_visibles(page: Page) -> bool:
    """True si hay una pestaña RATIFICADAS/RADICADAS VISIBLE (no oculta en el DOM)."""
    return (
        _primer_visible(page.get_by_text("RATIFICADAS", exact=False)) is not None
        or _primer_visible(page.get_by_text("RADICADAS", exact=False)) is not None
    )


def _abrir_facturas_prestador(page: Page) -> None:
    """Clickea el cuadro naranja 'Facturas prestador' para desplegar las
    pestañas. Idempotente: si ya hay una pestaña VISIBLE, no hace nada.

    El handler de click suele estar en el contenedor del card, no en el <span>
    del texto, así que probamos el texto y sus ancestros hasta que aparezcan
    las pestañas."""
    if _pestanas_visibles(page):
        return
    # Esperar a que el cuadro naranja aparezca (el SPA puede tardar).
    caja = None
    deadline = time.time() + 20
    while time.time() < deadline:
        caja = _primer_visible(
            page.get_by_text("Facturas prestador", exact=False)
        ) or _primer_visible(page.get_by_text("Factures prestador", exact=False))
        if caja is not None:
            break
        page.wait_for_timeout(700)
    if caja is None:
        _screenshot_debug(page, "sin_cuadro_naranja")
        raise RuntimeError("No encontré el cuadro 'Facturas prestador'.")

    # Preferir el card clickeable (ancestro), no el <span> del texto: el handler
    # suele estar en el contenedor.
    objetivo = caja
    for xp in (
        "xpath=ancestor-or-self::a[1]",
        "xpath=ancestor-or-self::button[1]",
        "xpath=ancestor-or-self::*[@role='button'][1]",
        "xpath=ancestor::div[1]",
    ):
        try:
            c = _primer_visible(caja.locator(xp))
            if c is not None:
                objetivo = c
                break
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba la ruta siguiente del menú)

    # Click ÚNICO por intento + espera LARGA (el SPA es lento). Se chequea la
    # visibilidad ANTES de cada click para no togglear y cerrar las pestañas.
    for intento in range(4):
        if _pestanas_visibles(page):
            page.wait_for_timeout(400)
            return
        try:
            objetivo.click(timeout=4000)
        except Exception:
            try:
                caja.click(timeout=4000)
            except Exception:
                pass  # adorno: si falla, no pasa nada (abajo se espera que salgan las pestañas, y si no, se avisa)
        fin = time.time() + 18
        while time.time() < fin:
            if _pestanas_visibles(page):
                page.wait_for_timeout(600)
                return
            page.wait_for_timeout(500)
        logger.info(f"  las pestañas no aparecieron tras el click ({intento + 1}/4); reintento…")
    _screenshot_debug(page, "tabs_no_aparecen")
    raise RuntimeError("Clickeé 'Facturas prestador' pero no aparecieron las pestañas.")


def _click_tab(page: Page, tab_label: str) -> None:
    """Clickea la pestaña pedida (RADICADAS / RATIFICADAS / …)."""
    objetivo = _norm(tab_label)
    candidatos = page.locator("a, li, span, button, div")
    n = min(candidatos.count(), 500)
    for i in range(n):
        el = candidatos.nth(i)
        try:
            if not el.is_visible():
                continue
            t = _norm(el.inner_text())
            # Match por prefijo (el texto puede traer el contador pegado:
            # "RATIFICADAS42") evitando el ítem de menú lateral.
            if t.startswith(objetivo) and len(t) <= len(objetivo) + 8:
                el.click()
                page.wait_for_timeout(1500)
                return
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba el siguiente; si ninguno es la pestaña, se avisa con pantallazo)
    _screenshot_debug(page, f"sin_pestana_{objetivo}")
    raise RuntimeError(f"No encontré la pestaña '{tab_label}'.")


def _senal_auditoria(page: Page) -> bool:
    """True si hay alguna señal de la vista de Auditoría de facturas (cuadro
    naranja, pestañas, o el título — tolerante a tildes)."""
    for txt in ("Facturas prestador", "Factures prestador", "RATIFICADAS", "RADICADAS"):
        try:
            if page.get_by_text(txt, exact=False).count() > 0:
                return True
        except Exception:
            pass  # adorno: si falla, no pasa nada (solo mira si está en Auditoría)
    try:
        if page.locator("text=/AUDITOR[IÍ]A DE FACTURAS/i").count() > 0:
            return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo mira si está en Auditoría)
    return False


def _esperar_auditoria(page: Page, timeout_s: int = 30) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if _senal_auditoria(page):
            return True
        page.wait_for_timeout(800)
    return False


def _navegar_por_menu(page: Page) -> None:
    """Fallback: Cuentas médicas → Auditoría por el menú lateral (cuando el
    goto directo a la URL no rinde la vista)."""
    try:
        cm = _primer_visible(page.locator("text=/Cuentas m[eé]dicas/i")) or _primer_visible(
            page.get_by_text("Cuentas medicas", exact=False)
        )
        if cm is not None:
            cm.click()
            page.wait_for_timeout(800)
        aud = _primer_visible(page.locator("text=/Auditor[ií]a/i")) or _primer_visible(
            page.get_by_text("Auditoria", exact=False)
        )
        if aud is not None:
            aud.click()
            page.wait_for_timeout(1800)
    except Exception as e:
        logger.info(f"  no pude navegar por el menú lateral: {e}")


def _ir_a_auditoria(page: Page) -> None:
    """Carga la vista de Auditoría de facturas: prueba el goto directo y, si la
    vista no aparece, navega por el menú lateral. Lanza si ninguna funciona."""
    _goto_tolerante(page, PORTAL_AUDITORIA)
    if _esperar_auditoria(page, timeout_s=25):
        return
    logger.info("  la vista de Auditoría no apareció con la URL directa; pruebo el menú lateral…")
    _navegar_por_menu(page)
    if _esperar_auditoria(page, timeout_s=25):
        return
    _screenshot_debug(page, "sin_auditoria")
    cuerpo = ""
    try:
        cuerpo = " ".join((page.inner_text("body") or "").split())[:400]
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo copia la pantalla al error de abajo)
    raise RuntimeError(
        f"No cargó la vista de Auditoría de facturas (URL {page.url}). Texto visible: {cuerpo!r}"
    )


def ir_a_pestana(page: Page, tab_label: str) -> None:
    """Navega Auditoría → cuadro naranja → pestaña pedida y espera la grilla."""
    logger.info(f"Navegando a Auditoría → Facturas prestador → {tab_label}…")
    _ir_a_auditoria(page)
    page.wait_for_timeout(500)
    _abrir_facturas_prestador(page)
    _click_tab(page, tab_label)
    # No bloqueamos en la grilla sin filtrar (puede venir vacía hasta filtrar);
    # el filtro por factura ya espera la fila con su propio poll.
    try:
        page.wait_for_selector("table tbody tr, button:has-text('RESPUESTA'), input", timeout=15000)
    except PlaywrightTimeout:
        logger.info("  (la grilla tardó; sigo con lo visible)")
    page.wait_for_timeout(600)


# ─── Lectura de la grilla de facturas ───────────────────────────────────────


def _dump_inputs(page: Page) -> None:
    """Vuelca los inputs visibles (tag/type/name/placeholder/label/valor) para
    diagnosticar cuál es la caja 'Número factura'."""
    try:
        data = page.evaluate(
            r"""() => {
                const vis = el => { const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width>0 && r.height>0 && s.visibility!=='hidden' && s.display!=='none'; };
                const out = [];
                for (const el of document.querySelectorAll('input, textarea')) {
                    if (!vis(el)) continue;
                    const ff = el.closest('mat-form-field, .mat-form-field, .form-field, .field');
                    out.push({tag: el.tagName.toLowerCase(), type: el.type||'',
                              name: el.getAttribute('name')||el.getAttribute('formcontrolname')||'',
                              ph: el.getAttribute('placeholder')||'',
                              label: ff ? (ff.innerText||'').trim().slice(0,50) : '',
                              val: el.value||''});
                }
                return out;
            }"""
        )
        logger.info(f"  [diag] inputs visibles ({len(data)}):")
        for d in data:
            logger.info(
                f"    <{d['tag']}> type={d['type']!r} name={d['name']!r} "
                f"ph={d['ph']!r} label={d['label']!r} val={d['val']!r}"
            )
    except Exception as e:
        logger.info(f"  [diag] no pude volcar inputs: {e}")


def _caja_numero_factura(page: Page):
    """Localiza el input 'Número factura'. Es un campo de Angular Material SIN
    placeholder (la etiqueta flota aparte), así que probamos por label."""
    # 1) get_by_label: maneja <label for>, aria-label y mat-label de Material.
    for etiqueta in ("Número factura", "Numero factura"):
        try:
            c = _primer_visible(page.get_by_label(etiqueta, exact=False))
            if c is not None:
                return c
        except Exception:
            pass  # adorno: si falla, no pasa nada (prueba la forma siguiente de hallar la caja)
    # 2) input dentro del mat-form-field cuyo texto dice '...mero factura', o el
    #    input que sigue a ese texto (tolerante a tilde con 'mero factura').
    for sel in (
        "xpath=//mat-form-field[.//*[contains(normalize-space(.),'mero factura')]]//input",
        "xpath=//*[contains(normalize-space(.),'mero factura')]/following::input[1]",
    ):
        c = _primer_visible(page.locator(sel))
        if c is not None:
            return c
    # 3) placeholder / name / formcontrol.
    c = _primer_visible(
        page.locator(
            "input[placeholder*='actura' i], input[name*='factura' i], "
            "input[formcontrolname*='factura' i]"
        )
    )
    if c is not None:
        return c
    # 4) primer input de texto visible.
    return _primer_visible(page.locator("input[type='text'], input:not([type])"))


def _set_page_size_max(page: Page) -> str:
    """Pone el selector de tamaño de página en su valor más grande.

    Devuelve "" si quedó (o si no hay selector) y, si no, el error. Antes lo
    callaba, y con el tamaño de siempre el robot de ratificadas solo veía los
    renglones de la primera hoja y daba OK (A2, 27-11-2026).
    """
    sel = _primer_visible(page.locator("select"))
    if sel is None:
        return ""
    try:
        opciones = sel.locator("option").all_inner_texts()
        numericas = [o for o in opciones if o.strip().isdigit()]
        if numericas:
            mayor = max(numericas, key=lambda o: int(o.strip()))
            sel.select_option(label=mayor)
            page.wait_for_timeout(1200)
            logger.info(f"  Tamaño de página = {mayor.strip()}")
    except Exception as e:
        error = f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"
        logger.warning(f"  ⚠ no pude poner «Rows per page» en el máximo ({error}).")
        return error
    return ""


def _leer_pagina(page: Page) -> list[dict]:
    """Lee las filas visibles de la grilla de facturas mapeando por encabezado."""
    datos = page.evaluate(
        r"""() => {
            const tabla = document.querySelector('table');
            if (!tabla) return {headers: [], rows: []};
            const ths = Array.from(tabla.querySelectorAll('thead th, thead td'))
                .map(th => (th.innerText || '').trim());
            const rows = [];
            for (const tr of tabla.querySelectorAll('tbody tr')) {
                const tds = Array.from(tr.querySelectorAll('td'));
                if (!tds.length) continue;
                const cells = tds.map(td => (td.innerText || '').trim());
                const txt = cells.join(' ').trim();
                if (txt === '') continue;
                // Fila placeholder de grilla vacía ("Sin datos para mostrar").
                if (/sin datos|no hay datos|sin registros|no data|no records/i.test(txt)) continue;
                rows.push(cells);
            }
            return {headers: ths, rows};
        }"""
    )
    headers = [_norm(h) for h in datos.get("headers", [])]

    def _col(*claves: str) -> int:
        for clave in claves:
            for i, h in enumerate(headers):
                if clave in h:
                    return i
        return -1

    idx = {
        "nit": _col("NIT"),
        "fecha_radicacion": _col("FECHA RADICACION", "RADICACION FACTURA"),
        "radicado": _col("RADICADO"),
        "quien_radica": _col("QUIEN RADICA"),
        "factura": _col("FACTURA"),
        "valor": _col("VALOR"),
        "estado": _col("ESTADO"),
        "fecha_ratificacion": _col("FECHA RATIFICACION", "RATIFICACION"),
        "semaforo": _col("SEMAFORO"),
    }
    out: list[dict] = []
    for cells in datos.get("rows", []):

        def g(k: str) -> str:
            i = idx[k]
            return cells[i].strip() if 0 <= i < len(cells) else ""

        reg = {k: g(k) for k in idx}
        if any(reg.values()):
            out.append(reg)
    return out


def leer_grilla_completa(page: Page, max_paginas: int = 200) -> list[dict]:
    """Recorre todas las páginas de la grilla y devuelve la lista de filas."""
    _set_page_size_max(page)
    todas: list[dict] = []
    vistos: set[tuple] = set()
    huella_anterior = None
    for _ in range(max_paginas):
        filas = _leer_pagina(page)
        for f in filas:
            clave = (f.get("radicado", ""), f.get("factura", ""))
            if clave in vistos and clave != ("", ""):
                continue
            vistos.add(clave)
            todas.append(f)
        huella = tuple((f.get("radicado"), f.get("factura")) for f in filas)
        if huella == huella_anterior:
            break
        huella_anterior = huella
        nxt = _primer_visible(
            page.locator(
                "button[aria-label*='next' i], li[aria-label*='next' i] button, "
                "button:has-text('›'), a[aria-label*='Next' i]"
            )
        )
        if nxt is None:
            break
        try:
            disabled = nxt.evaluate(
                "el => !!el.disabled || el.getAttribute('disabled')!==null || "
                "(el.closest('li')&&el.closest('li').classList.contains('disabled'))"
            )
        except Exception:
            disabled = False
        if disabled:
            break
        try:
            nxt.click(timeout=4000)
        except Exception:
            break
        page.wait_for_timeout(1200)
    logger.info(f"  Grilla leída: {len(todas)} filas.")
    return todas


# Botón verde "RESPUESTA" de la grilla (a veces renderiza como <a>).
_SEL_BOTON_RESPUESTA = "button:has-text('RESPUESTA'), a:has-text('RESPUESTA')"


def _fila_cargo(page: Page, factura: str) -> bool:
    """True si la grilla cargó la fila de la factura. Estructura-agnóstico: NO
    depende de que la grilla sea un <table> (la de Horus no siempre lo es).
    Señal: hay un botón RESPUESTA visible Y la factura está en pantalla."""
    if _primer_visible(page.locator(_SEL_BOTON_RESPUESTA)) is None:
        return False
    try:
        return _primer_visible(page.get_by_text(factura, exact=False)) is not None
    except Exception:
        return True


def _boton_respuesta_de_fila(page: Page, factura: str):
    """Botón RESPUESTA de la fila que contiene la factura (o el primero visible
    si la fila no se puede acotar)."""
    for sel in (
        f"tr:has-text('{factura}')",
        f"[role=row]:has-text('{factura}')",
        f"li:has-text('{factura}')",
    ):
        fila = _primer_visible(page.locator(sel))
        if fila is not None:
            b = _primer_visible(fila.locator(_SEL_BOTON_RESPUESTA))
            if b is not None:
                return b
    return _primer_visible(page.locator(_SEL_BOTON_RESPUESTA))


def filtrar_por_factura(page: Page, factura: str, timeout_s: int = 45) -> bool:
    """Escribe la factura en 'Número factura', dispara FILTRAR y ESPERA a que la
    grilla (que es LENTA) traiga la fila. True si aparece al menos una fila;
    False si la grilla queda estable en 'Sin datos' o vence el plazo."""
    caja = _caja_numero_factura(page)
    if caja is None:
        logger.warning("  No encontré la caja 'Número factura'; sigo sin filtrar.")
        return True
    try:
        caja.click()
        caja.fill("")
        caja.type(factura, delay=30)
        # Eventos para que el form de Angular registre el valor antes de FILTRAR.
        _disparar_eventos(caja, "input", "change")
    except Exception:
        pass  # adorno: si falla, no pasa nada (la lectura de la caja, abajo, avisa si no tomó la factura)
    # Log del valor que quedó en la caja (diagnóstico siempre).
    try:
        val_leido = caja.input_value()
    except Exception:
        val_leido = "?"
    logger.info(f"  caja 'Número factura' = {val_leido!r}")
    if factura.upper() not in (val_leido or "").upper():
        logger.warning("  ⚠ la caja de filtro no tomó la factura; vuelco inputs visibles:")
        _dump_inputs(page)
    # Disparar el filtro: botón FILTRAR (forzado) + Enter de respaldo.
    btn = _primer_visible(
        page.locator(
            "button:has-text('FILTRAR'), button:has-text('Filtrar'), "
            "a:has-text('FILTRAR'), [class*=btn]:has-text('FILTRAR'), "
            "[role=button]:has-text('FILTRAR')"
        )
    )
    if btn is not None:
        try:
            btn.click(force=True)
            logger.info("  click en FILTRAR.")
        except Exception as e:
            logger.info(f"  no pude clickear FILTRAR: {e}")
    else:
        logger.warning("  ⚠ no encontré el botón FILTRAR.")
    try:
        caja.press("Enter")
    except Exception:
        pass  # adorno: si falla, no pasa nada (el Enter es de respaldo; abajo se espera la fila)

    # La grilla es MUY lenta: poll largo, SIN bailar por 'Sin datos' (es también
    # el cartel mientras carga). Si vence el plazo, dejamos screenshot.
    inicio = time.time()
    aviso = False
    while time.time() - inicio < timeout_s:
        if _fila_cargo(page, factura):
            return True
        if not aviso and time.time() - inicio > 6:
            logger.info("  esperando que la grilla traiga la factura (es lenta)…")
            aviso = True
        page.wait_for_timeout(1000)
    _screenshot_debug(page, f"grilla_sin_fila_{factura}")
    return _fila_cargo(page, factura)


# ─── Formulario de RESPUESTA (RTA2) ─────────────────────────────────────────


def _nucleo_factura(s: str) -> str:
    """Parte numérica sin ceros a la izquierda: 'HUS0000505761' → '505761',
    'HUS512134' → '512134'. Sirve para matchear formas con distinto padding."""
    m = re.search(r"(\d+)\s*$", (s or "").strip())
    if not m:
        return (s or "").strip().upper()
    return m.group(1).lstrip("0") or "0"


def _formas_factura(factura: str) -> list[str]:
    """Formas a probar en la grilla, de más probable a menos: HUS+núcleo (como
    aparece en Horus: 'HUS512134'), la forma dada ('HUS0000512134'), y el núcleo
    suelto ('512134')."""
    f = (factura or "").strip().upper()
    formas: list[str] = []
    m = re.match(r"^([A-Z]+)0*(\d+)$", f)
    if m:
        formas.append(f"{m.group(1)}{m.group(2)}")  # HUS505761
    if f not in formas:
        formas.append(f)  # HUS0000505761 (o lo dado)
    core = _nucleo_factura(f)
    if core and core not in formas:
        formas.append(core)  # 505761
    return formas


def abrir_respuesta(page: Page, factura: str) -> bool:
    """Filtra la factura (probando formas con/sin ceros) y clickea 'RESPUESTA'.
    True si abrió el formulario."""
    forma_ok = None
    for forma in _formas_factura(factura):
        if filtrar_por_factura(page, forma):
            forma_ok = forma
            break
    if forma_ok is None:
        logger.warning(f"  {factura}: no aparece en la grilla tras filtrar.")
        return False
    if forma_ok != factura.strip().upper():
        logger.info(f"  {factura}: en la grilla figura como '{forma_ok}'.")
    btn = _boton_respuesta_de_fila(page, forma_ok)
    if btn is None:
        _screenshot_debug(page, f"sin_boton_respuesta_{factura}")
        logger.warning(f"  {factura}: no encontré el botón RESPUESTA.")
        return False
    btn.click()
    # El form abre como página completa: título 'Respuesta' + 'Factura # ...'.
    try:
        page.wait_for_selector("text=GUARDAR RESPUESTA", timeout=30000)
    except PlaywrightTimeout:
        page.wait_for_timeout(2500)
    page.wait_for_timeout(800)
    return True


_CLAVES_TABLA_FORM = (
    "afiliado",
    "cod rta2",
    "detalle rta 2",
    "detalle rta2",
    "concepto aud",
    "rta1 prestador",
    "ratificado",
)


def _tabla_formulario(page: Page):
    """Locator de la tabla del formulario de Respuesta (columnas Afiliado /
    Cod Rta2 / Detalle Rta 2 / Concepto Aud), distinguiéndola de las otras
    tablas ocultas del DOM. Prueba <table> y, si no, <mat-table>."""
    for sel in ("table", "mat-table"):
        loc = page.locator(sel)
        try:
            n = loc.count()
        except Exception:
            n = 0
        mejor, mejor_hits = -1, 1
        for i in range(n):
            try:
                txt = (loc.nth(i).inner_text() or "").lower()
            except Exception:
                continue  # adorno: si falla, no pasa nada (salta esa tabla y mira la siguiente)
            hits = sum(1 for k in _CLAVES_TABLA_FORM if k in txt)
            if hits > mejor_hits:
                mejor, mejor_hits = i, hits
        if mejor >= 0:
            return loc.nth(mejor)
    return None


def _headers_formulario(tabla) -> list[str]:
    """Encabezados de la tabla del formulario (locator de _tabla_formulario)."""
    if tabla is None:
        return []
    try:
        return tabla.evaluate(
            r"""(t) => {
                let cells = t.querySelectorAll('thead th, thead td, mat-header-cell, [role=columnheader]');
                if (!cells.length) {
                    const fr = t.querySelector('tr');
                    cells = fr ? fr.querySelectorAll('th, td') : [];
                }
                return Array.from(cells).map(c => (c.innerText || '').trim());
            }"""
        )
    except Exception:
        return []


def _idx_columna(headers: list[str], *needles_nospace: str) -> int:
    """Índice de la 1ra columna cuyo encabezado (sin puntuación/espacios)
    contiene alguno de los needles. Evita falsos positivos por prefijos
    pidiendo el match más específico primero."""
    norm = [_norm_col(h) for h in headers]
    for needle in needles_nospace:
        for i, h in enumerate(norm):
            if needle in h:
                return i
    return -1


def _filas_formulario(tabla, ilegibles: list[int] | None = None):
    """Filas de servicio del formulario (locator de _tabla_formulario).

    Un renglón que no se deja leer (la tabla se estaba redibujando) se salta,
    pero ya no callado: se dice, y su número va a `ilegibles` si se pasa. Antes
    el robot de ratificadas podía dar OK con ese renglón sin contestar (A2,
    27-11-2026). El robot de PENDIENTES ya lo frena: compara con los del motor.
    """
    if tabla is None:
        return []
    filas = tabla.locator("tbody tr, mat-row")
    visibles = []
    try:
        n = filas.count()
    except Exception:
        n = 0
    for i in range(n):
        f = filas.nth(i)
        try:
            if not f.is_visible():
                continue
            # Saltar filas vacías / de "no data".
            if (f.inner_text() or "").strip() == "":
                continue
            visibles.append(f)
        except Exception as e:
            logger.warning(f"    no pude leer el renglón {i + 1} de la tabla del formulario: {e}")
            if ilegibles is not None:
                ilegibles.append(i + 1)
    return visibles


def _celda(fila, idx: int):
    """Celda (td/mat-cell) en la posición idx de la fila."""
    if idx < 0:
        return None
    celdas = fila.locator(":scope > td, :scope > mat-cell, :scope > [role=cell]")
    try:
        if idx < celdas.count():
            return celdas.nth(idx)
    except Exception:
        pass  # adorno: si falla, no pasa nada (devuelve None y el paso que la usa lo dice)
    return None


def _elegir_codigo_en_celda(page: Page, celda, codigo: str) -> bool:
    """Selecciona `codigo` en el dropdown de `celda` y VERIFICA que quede pegado.
    Maneja <select> nativo y dropdowns custom (mat-select/overlay). Prueba varios
    métodos de click y reintenta. Si falla, vuelca el HTML de la celda."""
    if celda is None:
        return False

    def _ya_esta() -> bool:
        try:
            return bool(
                celda.evaluate(
                    """(c, cod) => {
                    cod = (cod || '').toUpperCase();
                    if (((c.innerText)||'').toUpperCase().includes(cod)) return true;
                    for (const el of c.querySelectorAll('input,select,textarea')) {
                        if (((el.value)||'').toUpperCase().includes(cod)) return true;
                        if (el.selectedOptions) for (const o of el.selectedOptions)
                            if (((o.text)||'').toUpperCase().includes(cod)) return true;
                    }
                    for (const el of c.querySelectorAll('.mat-select-value,.mat-mdc-select-value,[class*=value],[class*=Value]'))
                        if (((el.innerText)||'').toUpperCase().includes(cod)) return true;
                    return false;
                }""",
                    codigo,
                )
            )
        except Exception:
            return False

    def _click_opcion(opcion) -> bool:
        try:
            opcion.scroll_into_view_if_needed(timeout=1500)
        except Exception:
            pass  # adorno: si falla, no pasa nada (el clic lo intenta igual)
        for metodo in ("normal", "force", "js"):
            try:
                if metodo == "normal":
                    opcion.click(timeout=2500)
                elif metodo == "force":
                    opcion.click(force=True, timeout=2500)
                else:
                    opcion.evaluate("el => el.click()")
            except Exception:
                continue  # adorno: si falla, no pasa nada (prueba la forma siguiente de oprimir la opción)
            page.wait_for_timeout(700)
            if _ya_esta():
                return True
        return False

    for intento in range(3):
        if _ya_esta():
            return True
        # 1) <select> nativo dentro de la celda.
        sel = _primer_visible(celda.locator("select"))
        if sel is not None:
            try:
                opciones = sel.locator("option").all_inner_texts()
                match = next((o for o in opciones if codigo in o), None)
                if match:
                    sel.select_option(label=match)
                    page.wait_for_timeout(500)
                    if _ya_esta():
                        return True
            except Exception:
                pass  # adorno: si falla, no pasa nada (si el select no sirve, prueba el desplegable)
        # 2) Dropdown custom: abrir el trigger de la celda.
        trigger = (
            _primer_visible(
                celda.locator(
                    "mat-select, [role=combobox], [aria-haspopup], .mat-select-trigger, "
                    ".mat-mdc-select-trigger, .mat-select, .select"
                )
            )
            or _primer_visible(celda.locator("button, div, span"))
            or celda
        )
        try:
            trigger.click()
        except Exception:
            try:
                celda.click()
            except Exception:
                pass  # adorno: si falla, no pasa nada (abajo se mira si salió la opción, y si no, se avisa)
        # Esperar la opción del código en un overlay.
        opcion = None
        fin = time.time() + 8
        while time.time() < fin:
            opcion = _primer_visible(
                page.locator(
                    f"mat-option:has-text('{codigo}'), [role=option]:has-text('{codigo}'), "
                    f".cdk-overlay-pane li:has-text('{codigo}'), "
                    f".cdk-overlay-container li:has-text('{codigo}'), "
                    f"li:has-text('{codigo}')"
                )
            )
            if opcion is not None:
                break
            page.wait_for_timeout(300)
        if opcion is None:
            logger.info(
                f"    dropdown Cod Rta2 RAT: no apareció la opción {codigo} "
                f"(intento {intento + 1}/3)"
            )
            _screenshot_debug(page, f"dropdown_sin_{codigo}_{intento}")
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass  # adorno: si falla, no pasa nada (cierra el desplegable antes de reintentar)
            page.wait_for_timeout(400)
            continue
        if _click_opcion(opcion):
            return True
        logger.info(
            f"    dropdown Cod Rta2 RAT: clickié {codigo} pero la celda sigue "
            f"vacía (intento {intento + 1}/3)"
        )
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass  # adorno: si falla, no pasa nada (cierra el desplegable antes de reintentar)
        page.wait_for_timeout(300)

    # Falló: volcar el HTML de la celda para ver el control real del dropdown.
    try:
        html = celda.evaluate("el => el.outerHTML")
        (_dir_debug() / "celda_cod_rta2.html").write_text(html, encoding="utf-8")
        logger.info("    [diag] celda Cod Rta2 RAT → debug_screenshots/celda_cod_rta2.html")
        logger.info(f"    [diag] HTML (recorte): {' '.join(html.split())[:400]}")
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo es el volcado de diagnóstico)
    return _ya_esta()


def _cargar_detalle_en_celda(page: Page, celda, texto: str) -> bool:
    """Click en el lápiz de 'Detalle Rta 2 prestador' y carga el texto. El
    editor puede abrir como modal o como campo inline."""
    if celda is None:
        return False
    lapiz = (
        _primer_visible(
            celda.locator("button, [class*=edit i], [class*=pencil i], mat-icon, i, svg, a")
        )
        or celda
    )
    try:
        lapiz.click()
    except Exception:
        try:
            celda.click()
        except Exception:
            return False
    # Esperar (poll) a que aparezca el campo del editor — el portal es lento y
    # en lotes largos tarda más de 700ms en renderizar.
    campo = None
    fin = time.time() + 12
    while time.time() < fin:
        campo = (
            _primer_visible(
                page.locator(
                    ".cdk-overlay-pane textarea, .modal textarea, [role=dialog] textarea, textarea"
                )
            )
            or _primer_visible(
                page.locator(
                    ".cdk-overlay-pane [contenteditable=true], [role=dialog] [contenteditable=true], "
                    "[contenteditable=true]"
                )
            )
            or _primer_visible(celda.locator("input, textarea"))
        )
        if campo is not None:
            break
        page.wait_for_timeout(400)
    if campo is None:
        _screenshot_debug(page, "detalle_sin_editor")
        return False
    try:
        try:
            campo.fill(texto)
        except Exception:
            # contenteditable no soporta fill(): tipear.
            campo.click()
            campo.type(texto, delay=2)
        _disparar_eventos(campo, "input", "change", "blur")
    except Exception as e:
        logger.warning(f"  No pude escribir el detalle: {e}")
        return False
    page.wait_for_timeout(300)
    # Confirmar el editor con su botón GUARDAR/Aceptar — NUNCA 'GUARDAR RESPUESTA'
    # (ese cerraría y enviaría toda la auditoría).
    conf = None
    cands = page.locator(
        "button:has-text('Guardar'), button:has-text('Aceptar'), "
        "button:has-text('OK'), button:has-text('Aplicar'), button:has-text('Listo')"
    )
    try:
        for i in range(cands.count()):
            c = cands.nth(i)
            if not c.is_visible():
                continue
            if "RESPUESTA" in _norm(c.inner_text()):
                continue
            conf = c
            break
    except Exception:
        pass  # adorno: si falla, no pasa nada (abajo dice que no vio el botón del editor)
    if conf is not None:
        try:
            conf.click()
            page.wait_for_timeout(600)
            logger.info("    detalle: editor confirmado (Guardar).")
        except Exception as e:
            # Antes se callaba y el renglón seguía: el ✓ guardaba sin el escrito, o
            # Horus decía «Debe diligenciar los datos obligatorios!» (A2, 27-11-2026).
            logger.warning(f"    no pude oprimir el Guardar del cuadro del detalle: {e}")
            return False
    else:
        logger.info("    detalle: no vi botón Guardar del editor (¿commit por blur?).")
    return True


#: Lo que devuelve `_guardar_fila`: el ✓ guardó, se oprimió sin el cartel, o no se pudo.
FILA_GUARDADA, FILA_SIN_AVISO = "guardada", "sin aviso"


def _guardar_fila(page: Page, fila, idx_guardar: int) -> str:
    """Click en el ✓ ('chulito') de Guardar de la fila y espera el cartel verde
    'Respuesta guardada con exito!'.

    Devuelve FILA_GUARDADA si salió el cartel, FILA_SIN_AVISO si se oprimió y no
    salió, o "" si no se pudo oprimir. Antes devolvía True también sin el cartel,
    y el registro decía «fila guardada» (A2, 27-11-2026)."""
    celda = _celda(fila, idx_guardar)
    btn = None
    if celda is not None:
        btn = _primer_visible(celda.locator("button, [class*=check i], mat-icon, i, svg, a"))
    if btn is None:
        return ""
    try:
        btn.click()
    except Exception as e:
        logger.warning(f"    no pude oprimir el ✓ de la fila: {e}")
        return ""
    como = FILA_GUARDADA
    try:
        page.wait_for_selector("text=/guardada con exito/i", timeout=8000)
        logger.info("    ✓ fila guardada ('guardada con exito').")
    except PlaywrightTimeout:
        logger.warning("    ✓ oprimido, pero no vi el cartel «guardada con éxito».")
        como = FILA_SIN_AVISO
    page.wait_for_timeout(600)
    return como


def _buscar_pdf_factura(pdf_dir: Path | None, factura: str) -> Path | None:
    """Busca el PDF de la factura en pdf_dir. Matchea por nombre exacto y, si no,
    por el núcleo numérico (así 'HUS512134' encuentra 'HUS0000512134.pdf' y
    viceversa — los soportes vienen con ceros a la izquierda)."""
    if pdf_dir is None or not pdf_dir.is_dir():
        return None
    dado = factura.strip().upper()
    core = _nucleo_factura(factura)
    por_core = None
    try:
        for p in pdf_dir.iterdir():
            if not (p.is_file() and p.suffix.lower() == ".pdf"):
                continue
            stem = p.stem.strip().upper()
            if stem == dado:
                return p
            if por_core is None and _nucleo_factura(stem) == core:
                por_core = p
    except OSError:
        return None
    return por_core


def _esperar_adjunto(page: Page, timeout_s: int = 25) -> bool:
    """Espera la confirmación 'Adjunto cargado con exito' (la subida puede ser
    lenta, sobre todo desde un recurso de red Z:)."""
    try:
        page.wait_for_selector(
            "text=/adjunto cargado con exito|cargado con exito|adjunto cargado/i",
            timeout=timeout_s * 1000,
        )
        return True
    except PlaywrightTimeout:
        # Mejor esfuerzo: el set_input_files ya corrió. Igual que el robot de
        # PENDIENTES, sigue, pero ya no lo calla (A2, 27-11-2026).
        logger.warning(f"    no vi el aviso «Adjunto cargado» en {timeout_s} s; sigo.")
        return True


def _subir_pdf_en_celda(page: Page, celda, pdf_path: Path) -> bool:
    """Sube el PDF a la columna 'Archivo' SIN abrir el diálogo del SO: setea el
    archivo directo sobre un <input type=file>. Espera la confirmación de carga.
    Todos los pasos con timeout para no colgar."""
    if celda is None:
        return False
    # 1) input[type=file] dentro de la celda (no abre diálogo del SO).
    try:
        inp = celda.locator("input[type=file]")
        if inp.count() > 0:
            inp.first.set_input_files(str(pdf_path), timeout=20000)
            return _esperar_adjunto(page)
    except Exception as e:
        logger.info(f"    upload directo (celda) no anduvo: {e}")
    # 2) input[type=file] a nivel de página (a veces es uno compartido oculto).
    try:
        inpg = page.locator("input[type=file]")
        if inpg.count() > 0:
            inpg.last.set_input_files(str(pdf_path), timeout=20000)
            return _esperar_adjunto(page)
    except Exception as e:
        logger.info(f"    upload directo (página) no anduvo: {e}")
    # 3) Interceptar el file chooser (Playwright evita el diálogo del SO).
    #    Timeout corto para no colgar.
    icono = _primer_visible(celda.locator("button, a, i, mat-icon, svg, img")) or celda
    try:
        with page.expect_file_chooser(timeout=9000) as fc_info:
            icono.click()
        fc_info.value.set_files(str(pdf_path), timeout=20000)
        return _esperar_adjunto(page)
    except PlaywrightTimeout:
        logger.warning("    no se abrió el selector de archivo del portal (sigo sin PDF).")
        return False
    except Exception as e:
        logger.warning(f"    no pude subir el PDF: {e}")
        return False


#: Lo que se espera a que Horus vuelva a la lista después de GUARDAR RESPUESTA.
#: Las pruebas la bajan a 0 para no esperar.
ESPERA_DEL_GUARDADO_S = 20
_SEL_GUARDAR_RESPUESTA = (
    "button:has-text('GUARDAR RESPUESTA'), button:has-text('Guardar Respuesta')"
)


def _horus_volvio_a_la_lista(page: Page, timeout_s: float) -> bool:
    """True si el formulario se cerró después de GUARDAR RESPUESTA.

    Así confirma Horus: «Respuesta guardada con éxito.» y vuelve a la lista (lo
    vio Yesid con la grabadora el 27-11-2026). El aviso no sirve de prueba aquí:
    en ratificadas, el ✓ de cada renglón muestra el mismo «guardada con éxito»."""
    fin = time.time() + timeout_s
    while _primer_visible(page.locator(_SEL_GUARDAR_RESPUESTA)) is not None:
        if time.time() >= fin:
            return False
        page.wait_for_timeout(500)
    return True


def responder_glosa(
    page: Page,
    factura: str,
    codigo: str,
    texto: str,
    evidencias: Path,
    max_filas: int = 0,
    guardar: bool = True,
    pdf_dir: Path | None = None,
) -> dict:
    """Abre el formulario de la factura y, por cada fila de servicio, elige el
    código RTA2 y carga el detalle de respuesta; luego GUARDA. Devuelve un dict
    de reporte."""
    reg = {"factura": factura, "filas": 0, "ok": 0, "estado": "", "detalle": ""}
    if not abrir_respuesta(page, factura):
        reg["estado"] = "NO_EN_PESTANA"
        reg["detalle"] = (
            "no aparece en la pestaña tras filtrar (¿ya respondida, o no es de esta pestaña?)"
        )
        return reg

    # Lo que se hizo sin que Horus lo confirmara. Con algo aquí, la factura no sale
    # OK: sale NO_CONFIRMADA, para mirarla en Horus (A2, 27-11-2026).
    sin_confirmar: list[str] = []

    # En el form, subir 'Rows per page' a su máximo para ver todas las filas.
    error_tamano = _set_page_size_max(page)
    if error_tamano:
        aviso_radicacion(logger, factura, "poner «Rows per page» en el máximo", error_tamano)
        sin_confirmar.append(
            "no se pudo poner «Rows per page» en el máximo: puede tener renglones sin ver"
        )
    tabla = _tabla_formulario(page)
    if tabla is None:
        _screenshot_debug(page, f"form_sin_tabla_{factura}")
        reg["estado"] = "ERROR"
        reg["detalle"] = "no encontré la tabla del formulario de Respuesta"
        return reg
    headers = _headers_formulario(tabla)
    if not headers:
        _screenshot_debug(page, f"form_sin_headers_{factura}")
        reg["estado"] = "ERROR"
        reg["detalle"] = "no leí los encabezados del formulario"
        return reg

    i_cod = _idx_columna(headers, "CODRTA2RAT", "CODRTA2RA", "RTA2RAT")
    i_det = _idx_columna(headers, "DETALLERTA2PRESTADOR", "DETALLERTA2")
    i_arch = _idx_columna(headers, "ARCHIVO")
    i_guardar = _idx_columna(headers, "GUARDAR")
    if i_cod < 0 or i_det < 0:
        _screenshot_debug(page, f"form_columnas_{factura}")
        reg["estado"] = "ERROR"
        reg["detalle"] = (
            f"no ubiqué las columnas RTA2 (cod={i_cod}, detalle={i_det}); headers={headers}"
        )
        logger.error(f"  {reg['detalle']}")
        return reg

    ilegibles: list[int] = []
    filas = _filas_formulario(tabla, ilegibles)
    if ilegibles:
        aviso_radicacion(
            logger, factura, f"leer los renglones {ilegibles} del formulario", "no se dejaron leer"
        )
        sin_confirmar.append(
            f"renglones {ilegibles} de la tabla sin leer (pueden quedar sin contestar)"
        )
    if max_filas > 0:
        filas = filas[:max_filas]
    reg["filas"] = len(filas)
    if not filas:
        reg["estado"] = "SIN_FILAS"
        reg["detalle"] = "el formulario no mostró filas de servicio"
        return reg

    pdf = _buscar_pdf_factura(pdf_dir, factura)
    if pdf_dir is not None and pdf is None:
        logger.warning(
            f"  ⚠ no encontré {factura}.pdf en {pdf_dir} — la fila se guardará sin archivo."
        )

    logger.info(
        f"  {factura}: {len(filas)} fila(s) de servicio; cod={codigo}"
        + (f"; pdf={pdf.name}" if pdf else "")
    )
    for n, fila in enumerate(filas, start=1):
        celda_cod = _celda(fila, i_cod)
        ok_cod = _elegir_codigo_en_celda(page, celda_cod, codigo)
        try:
            cel = celda_cod.evaluate(
                """el => {
                    let t = (el.innerText||'').trim();
                    for (const i of el.querySelectorAll('input,select')) {
                        if (i.value) t += ' [' + i.value + ']';
                        if (i.selectedOptions) for (const o of i.selectedOptions) t += ' {' + (o.text||'') + '}';
                    }
                    return t.trim();
                }"""
            )
            logger.info(f"    Cod Rta2 RAT = {(cel or '')[:60]!r}  ({'OK' if ok_cod else 'FALLO'})")
        except Exception:
            pass  # adorno: si falla, no pasa nada (solo copia la celda al registro)
        if not ok_cod:
            logger.warning(f"    fila {n}: no pude elegir {codigo} en 'Cod Rta2 RAT'.")
            continue
        ok_det = _cargar_detalle_en_celda(page, _celda(fila, i_det), texto)
        if not ok_det:
            logger.warning(f"    fila {n}: no pude cargar 'Detalle Rta 2 prestador'.")
            continue
        # El PDF se sube ANTES del ✓: tras guardar, la fila queda bloqueada y el
        # botón de Archivo se apaga.
        if pdf is not None and i_arch >= 0:
            if _subir_pdf_en_celda(page, _celda(fila, i_arch), pdf):
                logger.info(f"    📎 PDF adjunto: {pdf.name}")
            else:
                aviso_radicacion(
                    logger, factura, f"subir el PDF del renglón {n}", "Horus no lo recibió"
                )
                sin_confirmar.append(f"renglón {n} sin el PDF")
        if guardar and i_guardar >= 0:
            como = _guardar_fila(page, fila, i_guardar)
            if not como:
                # Antes el renglón contaba como hecho igual (A2, 27-11-2026).
                aviso_radicacion(logger, factura, f"dar el ✓ del renglón {n}", "no se dejó oprimir")
                continue
            if como == FILA_SIN_AVISO:
                aviso_radicacion(
                    logger,
                    factura,
                    f"confirmar el ✓ del renglón {n}",
                    "Horus no mostró «guardada con éxito»",
                )
                sin_confirmar.append(f"renglón {n}: el ✓ no mostró «guardada con éxito»")
        reg["ok"] += 1
        logger.info(f"    fila {n}/{len(filas)} ✔")

    # Evidencia ANTES de 'GUARDAR RESPUESTA' (ese botón cierra el formulario).
    evidencias.mkdir(parents=True, exist_ok=True)
    ruta = evidencias / f"{factura}_ratificada.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  📸 Evidencia: {ruta}")
    except Exception as e:
        logger.warning(f"  no pude tomar el pantallazo de evidencia: {e}")

    if not guardar:
        reg["estado"] = "PILOTO_SIN_GUARDAR"
        reg["detalle"] = f"{reg['ok']}/{reg['filas']} filas cargadas (sin ✓ ni GUARDAR RESPUESTA)"
        return reg

    # Seguridad: si NINGUNA fila se cargó completa, NO dar GUARDAR RESPUESTA
    # (no comprometer una respuesta a medias).
    if reg["ok"] == 0:
        reg["estado"] = "PARCIAL"
        reg["detalle"] = "ninguna fila se cargó completa; NO se dio GUARDAR RESPUESTA"
        return reg

    # GUARDAR RESPUESTA (botón verde, arriba a la derecha) → vuelve a la grilla.
    btn_guardar = _primer_visible(page.locator(_SEL_GUARDAR_RESPUESTA))
    if btn_guardar is None:
        _screenshot_debug(page, f"sin_guardar_respuesta_{factura}")
        reg["estado"] = "SIN_BOTON_GUARDAR"
        reg["detalle"] = f"{reg['ok']}/{reg['filas']} filas cargadas pero no vi 'GUARDAR RESPUESTA'"
        return reg
    btn_guardar.click()
    page.wait_for_timeout(2500)

    # Antes daba OK sin mirar si Horus guardó (A2, 27-11-2026).
    if not _horus_volvio_a_la_lista(page, ESPERA_DEL_GUARDADO_S):
        _screenshot_debug(page, f"sin_confirmar_guardar_respuesta_{factura}")
        aviso_radicacion(
            logger,
            factura,
            "confirmar GUARDAR RESPUESTA",
            f"Horus no volvió a la lista en {ESPERA_DEL_GUARDADO_S} s",
        )
        sin_confirmar.insert(0, "se oprimió GUARDAR RESPUESTA y Horus no volvió a la lista")
    if sin_confirmar:
        reg["estado"] = NO_CONFIRMADA
        reg["detalle"] = (
            f"{reg['ok']}/{reg['filas']} filas; " + "; ".join(sin_confirmar) + ". Mírela en Horus."
        )
        return reg

    if reg["ok"] == reg["filas"]:
        reg["estado"] = "OK"
        reg["detalle"] = f"{reg['ok']} fila(s) respondidas y guardadas"
    else:
        reg["estado"] = "PARCIAL"
        reg["detalle"] = f"{reg['ok']}/{reg['filas']} filas cargadas; revisar evidencia"
    return reg


def diagnosticar_respuesta(page: Page, factura: str) -> None:
    """Abre 'RESPUESTA' y vuelca la estructura del formulario (headers + campos
    + HTML + screenshot) sin escribir nada. Para depurar selectores."""
    logger.info(f"[DIAGNÓSTICO] {factura}: abriendo el formulario de RESPUESTA…")
    if not abrir_respuesta(page, factura):
        logger.error(f"  No pude abrir RESPUESTA para {factura}.")
        return
    _screenshot_debug(page, f"respuesta_form_{factura}")
    tabla = _tabla_formulario(page)
    headers = _headers_formulario(tabla)
    logger.info(f"  Encabezados del formulario ({len(headers)}): {headers}")
    logger.info(f"    idx Cod Rta2 RAT      = {_idx_columna(headers, 'CODRTA2RAT', 'RTA2RAT')}")
    logger.info(
        f"    idx Detalle Rta 2     = {_idx_columna(headers, 'DETALLERTA2PRESTADOR', 'DETALLERTA2')}"
    )
    logger.info(f"    idx Guardar           = {_idx_columna(headers, 'GUARDAR')}")
    try:
        dump = _dir_debug() / f"respuesta_form_{factura}.html"
        dump.write_text(page.content(), encoding="utf-8")
        logger.info(f"  HTML del formulario: {dump}")
    except Exception as e:
        logger.warning(f"  No pude volcar el HTML: {e}")


# ─── Driver ─────────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Respuesta de glosas RATIFICADAS en FOMAG / Horus (horus2.horus-health.com).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--tab",
        default="RATIFICADAS",
        help="Pestaña: RADICADAS / PENDIENTES / RATIFICADAS (default) / "
        "CONCILIACION / CONSOLIDADO / HISTORICO.",
    )
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument(
        "--listar",
        action="store_true",
        help="Sólo listar la grilla de la pestaña a un CSV (read-only).",
    )
    modo.add_argument(
        "--diagnostico",
        action="store_true",
        help="Abrir el formulario de RESPUESTA de una factura y volcar su estructura.",
    )
    modo.add_argument(
        "--responder",
        action="store_true",
        help="Responder las glosas ratificadas (cod RE9901 + texto fijo).",
    )
    sel = parser.add_mutually_exclusive_group()
    sel.add_argument("--solo", type=str, help="Una sola factura (ej. HUS511575).")
    sel.add_argument("--facturas", type=str, help="Lista de facturas separadas por coma.")
    sel.add_argument("--lista", type=Path, help="TXT con una factura por línea.")
    parser.add_argument(
        "--cod",
        default=COD_RTA2_DEFAULT,
        help=f"Código RTA2 a seleccionar (default {COD_RTA2_DEFAULT}).",
    )
    parser.add_argument(
        "--texto-archivo",
        type=Path,
        default=None,
        help="TXT con el texto de respuesta (default: texto fijo de ratificada).",
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=None,
        help="Carpeta con los PDF de respuesta nombrados <factura>.pdf "
        "(ej. HUS511575.pdf) para la columna 'Archivo'.",
    )
    parser.add_argument(
        "--max-filas",
        type=int,
        default=0,
        help="Piloto: responder como mucho N filas de servicio por factura.",
    )
    parser.add_argument(
        "--sin-guardar",
        action="store_true",
        help="Carga código + detalle pero NO da 'GUARDAR RESPUESTA' (piloto seguro).",
    )
    parser.add_argument(
        "--perfil",
        type=Path,
        default=PERFIL_DEFAULT,
        help=f"Carpeta del perfil de navegador persistente (default {PERFIL_DEFAULT}).",
    )
    parser.add_argument(
        "--con-cabeza",
        action="store_true",
        help="Mostrar el browser. OBLIGATORIO la primera vez (resolver el captcha).",
    )
    parser.add_argument("--lento", action="store_true", help="Slow-motion 300ms (debug).")
    parser.add_argument(
        "--evidencias",
        type=Path,
        default=Path("EVIDENCIA_FOMAG"),
        help="Carpeta para los pantallazos de cierre.",
    )
    parser.add_argument(
        "--reporte",
        type=Path,
        default=Path("reporte_fomag.csv"),
        help="CSV de salida (--listar) o de seguimiento (--responder).",
    )
    parser.add_argument("--log", type=Path, default=None)
    args = parser.parse_args()
    setup_logging(args.log)

    _exigir_playwright()
    user, password = cargar_credenciales()
    logger.info(f"Usuario FOMAG: {user}")

    tab_label = TABS.get(_norm_col(args.tab), args.tab.strip().upper())

    texto = TEXTO_RATIFICADA_DEFAULT
    if args.texto_archivo is not None:
        if not args.texto_archivo.is_file():
            logger.error(f"No existe --texto-archivo: {args.texto_archivo}")
            return 1
        texto = args.texto_archivo.read_text(encoding="utf-8-sig", errors="replace").strip()

    objetivos: list[str] = []
    if args.solo:
        objetivos = [args.solo.strip().upper()]
    elif args.facturas:
        objetivos = [f.strip().upper() for f in args.facturas.split(",") if f.strip()]
    elif args.lista:
        if not args.lista.is_file():
            logger.error(f"No existe el archivo de lista: {args.lista}")
            return 1
        contenido = args.lista.read_text(encoding="utf-8-sig", errors="replace")
        objetivos = [
            x.strip().upper() for x in contenido.replace(",", "\n").splitlines() if x.strip()
        ]

    if (args.diagnostico or args.responder) and not objetivos:
        logger.error("Para --diagnostico/--responder pasá --solo / --facturas / --lista.")
        return 1

    args.perfil.mkdir(parents=True, exist_ok=True)
    resultados: list[dict] = []

    t0 = time.time()
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(args.perfil),
            headless=not args.con_cabeza,
            slow_mo=300 if args.lento else 0,
            accept_downloads=True,
            viewport={"width": 1600, "height": 900},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_navigation_timeout(120000)
        page.set_default_timeout(30000)
        page.on("dialog", lambda d: d.accept())
        try:
            login(page, user, password)
            ir_a_pestana(page, tab_label)

            if args.listar:
                filas = leer_grilla_completa(page)
                args.reporte.parent.mkdir(parents=True, exist_ok=True)
                campos = [
                    "nit",
                    "fecha_radicacion",
                    "radicado",
                    "quien_radica",
                    "factura",
                    "valor",
                    "estado",
                    "fecha_ratificacion",
                    "semaforo",
                ]
                with args.reporte.open("w", newline="", encoding="utf-8-sig") as fh:
                    w = csv.DictWriter(fh, fieldnames=campos)
                    w.writeheader()
                    for f in filas:
                        w.writerow({k: f.get(k, "") for k in campos})
                logger.info(
                    f"\n✅ Inventario de {tab_label}: {len(filas)} facturas → {args.reporte}"
                )

            elif args.diagnostico:
                for i, fac in enumerate(objetivos, start=1):
                    diagnosticar_respuesta(page, fac)
                    # Volver a la grilla para la siguiente (no en la última).
                    if i < len(objetivos):
                        ir_a_pestana(page, tab_label)

            elif args.responder:
                logger.info(
                    f"Respondiendo {len(objetivos)} factura(s) de {tab_label} "
                    f"con código {args.cod}" + (" [SIN GUARDAR]" if args.sin_guardar else "") + "."
                )
                args.reporte.parent.mkdir(parents=True, exist_ok=True)
                with args.reporte.open("w", newline="", encoding="utf-8-sig") as f_rep:
                    w_rep = csv.DictWriter(
                        f_rep, fieldnames=["factura", "filas", "ok", "estado", "detalle"]
                    )
                    w_rep.writeheader()
                    for i, fac in enumerate(objetivos, start=1):
                        logger.info(f"[{i}/{len(objetivos)}] {fac}")
                        try:
                            reg = responder_glosa(
                                page,
                                fac,
                                args.cod,
                                texto,
                                args.evidencias,
                                max_filas=args.max_filas,
                                guardar=not args.sin_guardar,
                                pdf_dir=args.pdf_dir,
                            )
                        except Exception as e:
                            _screenshot_debug(page, f"error_{fac}")
                            reg = {
                                "factura": fac,
                                "filas": 0,
                                "ok": 0,
                                "estado": "ERROR",
                                "detalle": str(e)[:300],
                            }
                            logger.error(f"  ERROR en {fac}: {e}")
                        resultados.append(reg)
                        w_rep.writerow(reg)
                        f_rep.flush()
                        # Volver a la grilla para la siguiente (no en la última).
                        if i < len(objetivos):
                            try:
                                ir_a_pestana(page, tab_label)
                            except Exception as e:
                                # Si no vuelve, la siguiente puede salir NO_EN_PESTANA
                                # sin serlo: por eso se dice (A2, 27-11-2026).
                                logger.warning(f"  no pude volver a la pestaña {tab_label}: {e}")
                # Piloto visible: pausar para inspeccionar el formulario lleno
                # antes de cerrar (no se guardó nada).
                if args.sin_guardar and args.con_cabeza:
                    try:
                        input(
                            "\n  ⏸  Revisá en el browser que la fila tenga RE9901 + texto + PDF. "
                            "Enter para cerrar…\n"
                        )
                    except Exception:
                        pass  # adorno: si falla, no pasa nada (la pausa del piloto visible)
                from collections import Counter

                logger.info(f"\n✅ Reporte: {args.reporte}")
                for estado, n in Counter(r["estado"] for r in resultados).items():
                    logger.info(f"  {estado}: {n}")
                resumen_sin_confirmar(resultados, logger)
        finally:
            try:
                ctx.close()
            except Exception:
                pass  # adorno: si falla, no pasa nada (cerrar el navegador al final)

    logger.info(f"Listo en {(time.time() - t0) / 60:.1f} min.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
