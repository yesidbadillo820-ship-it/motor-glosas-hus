"""responder_glosas_mutual_ser.py — Respuesta a glosas en el portal MUTUAL SER (Zona Ser).

Portal: https://portalzonaser.mutualser.com
Módulo: AUDITORIA DE CUENTAS MEDICAS → GESTIÓN DE RESPUESTAS DE GLOSAS →
        CONSULTAR CUENTAS MÉDICAS GLOSADAS

Bot Playwright que carga las respuestas a glosas del HUS (una fila por objeción,
generadas por `extraer_respuestas_glosa_mutualser.py`) sin intervención humana,
siguiendo el mismo patrón que responder_glosas_coosalud.py / _simed.py.

⚠ ESTADO: v1 — IMPLEMENTADO (selectores calibrados con el volcado real), PENDIENTE
    de PILOTO. El portal es React/MUI; los selectores usan texto/rol + posición de
    celda (las clases/ids son inestables). Flujo de SUBSANACIÓN implementado:
    abrir factura → SUBSANAR GLOSA → expandir TODOS los ítems (cada "+" revela 1..N
    sub-filas de glosa; un ítem puede traer varias) → por cada glosa: VALOR RATIFICADO
    ACEPTADO IPS = 0, OBSERVACIÓN (modal ≤1000) y —si se pasa --soportes— subir el PDF
    → elegir CÓDIGO SUBSANACIÓN (RE9901 SUBSANADA TOTAL) → ENVIAR SUBSANACIÓN (arriba a
    la derecha; sólo se pone verde tras completar todo y elegir el código). SEGURIDAD:
    sin --finalizar el bot SOLO llena (no envía); --max-items N limita a N glosas para
    pilotear. Modo --explorar sigue disponible para re-calibrar.

⚠ 05-11-2026 — RESPUESTA INICIAL. Una glosa nueva (Glosa_Inicial) no se subsana: se
    responde en otra pantalla, con RESPONDER GLOSA → ENVIAR RESPUESTA DE GLOSA, el
    CÓDIGO RESPUESTA DE GLOSA GENERAL y las columnas VALOR ACEPTADO IPS, OBSERVACIONES
    DE RESPUESTA y SOPORTE DE RESPUESTA. El robot ve en cuál de las dos está cada
    factura por el botón que el portal le muestra; en la respuesta inicial busca las
    columnas por su encabezado (la subsanación sigue con sus índices calibrados).
    Lee también el MASIVO de DGH (`masivo_tramites_dgh`, una OBSERVACION por concepto):
    si una factura trae un texto por código de glosa (TA2901 y TA0201), a cada glosa
    del portal le pone el de su código, y si falta el de un código, no la llena. Lo
    pidió Yesid el 05-11-2026: «toca responder a la pagina de ellos de forma masiva
    como se a venido haciendo por comando pero hacerlo desde la pagina el motor de
    glosas» (la ficha «Responder glosas MUTUAL SER» de la pantalla de Bots).

CREDENCIALES (variables de entorno, NO en el código):
    setx MUTUALSER_USER  gerencia@hus.gov.co
    setx MUTUALSER_PASSWORD  <contraseña>
    (cerrar y reabrir la terminal para que tomen efecto)

INSTALACIÓN (una vez):
    py -m pip install playwright openpyxl
    py -m playwright install chromium

reCAPTCHA — IMPORTANTE:
    El login tiene reCAPTCHA y NO valida en un navegador automatizado (Playwright).
    Solución recomendada: abrí TU Chrome con puerto de depuración, logueate a mano
    (ahí el captcha sí pasa) y el bot se CONECTA a ese Chrome con --cdp:

    REM Doble clic en tools\\ABRIR_CHROME_ZONASER.cmd (sesión normal): cierra todos
    REM los Chrome y abre UNO solo con el puerto 9222 y un perfil limpio en
    REM D:\\USUARIO CARTERA\\Documents\\ZONASER CHROME. En esa ventana: entrar a Zona
    REM Ser, resolver el captcha y abrir la lista POR EL MENÚ (sin recargarla).

CORTAFUEGOS (06-11-2026):
    La página de error de Zona Ser («Codigo del Evento 20000051») la pone el
    cortafuegos FortiWeb de MUTUAL SER. En la documentación de Fortinet, el
    20000051 es «Known Bots Detection»: marcó esa sesión como robot. Lo disparaba
    cargar directo la dirección de la lista (el robot ya no lo hace) y lo dispara el
    Chromium oculto de Playwright («HeadlessChrome»): por eso, sin --cdp, el robot
    no arranca. Un Chrome ya marcado sigue viendo el error: se abre otro con el
    lanzador.

USO:
    REM 1) Explorar/calibrar conectándose a tu Chrome (recomendado):
    py responder_glosas_mutual_ser.py --explorar --cdp http://localhost:9222

    REM 2) PILOTO SEGURO: llena SOLO 1 ítem y NO envía (para revisar en pantalla):
    py responder_glosas_mutual_ser.py --excel respuestas_mutualser.xlsx ^
        --solo HUS0000510639 --cdp http://127.0.0.1:9222 --max-items 1

    REM 3) Factura completa, llena todo, sube soportes y ENVÍA (ENVIAR SUBSANACIÓN):
    py responder_glosas_mutual_ser.py --excel respuestas_mutualser.xlsx ^
        --solo HUS0000510639 --cdp http://127.0.0.1:9222 ^
        --soportes "D:\\USUARIO CARTERA\\Documents\\MUTUAL SER 06-11-2026\\SOPORTES" --finalizar

    REM 4) Masivo (todas), con soportes, enviando:
    py responder_glosas_mutual_ser.py --excel respuestas_mutualser.xlsx --todas ^
        --cdp http://127.0.0.1:9222 ^
        --soportes "D:\\USUARIO CARTERA\\Documents\\MUTUAL SER 06-11-2026\\SOPORTES" ^
        --finalizar --reporte reporte_mutualser.csv
"""

from __future__ import annotations

import argparse
import contextlib
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import csv
import json
import logging
import os
import re
import sys
import time
import unicodedata
import urllib.request
import uuid
from pathlib import Path

try:
    from playwright.sync_api import (
        Page,
        sync_playwright,
    )
    from playwright.sync_api import (
        TimeoutError as PlaywrightTimeout,
    )
except ImportError:
    Page = object  # type: ignore[assignment,misc]
    PlaywrightTimeout = Exception  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]


def _exigir_playwright() -> None:
    if sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta playwright.\n"
            "    py -m pip install playwright\n"
            "    py -m playwright install chromium\n"
        )
        sys.exit(2)


# ─── Constantes del portal ───────────────────────────────────────────────────

PORTAL_BASE = "https://portalzonaser.mutualser.com"
PORTAL_LOGIN = f"{PORTAL_BASE}/auth/login"
PORTAL_DASHBOARD = f"{PORTAL_BASE}/dashboard"
PORTAL_MODULO = (
    f"{PORTAL_BASE}/dashboard/applications/auditoria-de-cuentas-medicas/GESTION-RESPUESTAS-GLOSAS"
)

# Señal de login exitoso: textos/URL que sólo aparecen ya autenticado.
LOGIN_OK_TEXTOS = ("Inicio", "AUDITORIA DE CUENTAS MEDICAS", "GESTIÓN DE RESPUESTAS")

STORAGE_STATE_DEFAULT = "mutualser_session.json"
MAX_PDF_MB = 10

logger = logging.getLogger("responder_mutualser")


# ─── Setup ───────────────────────────────────────────────────────────────────


def carpeta_de_evidencias(raiz: Path = Path(r"D:\USUARIO CARTERA\Documents")) -> Path:
    """Donde quedan el pantallazo y el PDF de cada envío: en D:, como los demás bots
    (G-46), y no dentro del repositorio. Fuera del PC de cartera, la de siempre."""
    if raiz.is_dir():
        return raiz / f"MUTUAL SER {datetime.now():%d-%m-%Y}" / "EVIDENCIA"
    return Path("EVIDENCIA_MUTUALSER")


def setup_logging(log_file: Path | None = None) -> None:
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def cargar_credenciales() -> tuple[str, str]:
    user = os.environ.get("MUTUALSER_USER", "").strip()
    password = os.environ.get("MUTUALSER_PASSWORD", "").strip()
    if not user or not password:
        sys.stderr.write(
            "ERROR: faltan credenciales. Setealas con:\n"
            "    setx MUTUALSER_USER <correo>\n"
            "    setx MUTUALSER_PASSWORD <contraseña>\n"
            "Despues cerra y reabri la terminal.\n"
        )
        sys.exit(2)
    return user, password


# ─── Lectura del Excel de respuestas (salida del extractor MUTUAL SER) ────────


def _norm_header(h: str) -> str:
    s = unicodedata.normalize("NFKD", (h or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


# Alias tolerantes por columna (acepta la salida del extractor y variantes manuales).
COLUMNAS = {
    "factura": {"FACTURA", "# FACTURA", "NUMERO FACTURA", "NUMERO_FACTURA"},
    "num": {"# OBJECION", "NUM OBJECION", "OBJECION", "ITEM", "# OBJECIÓN"},
    "cod_glosa": {"CODIGO GLOSA", "COD GLOSA", "CODIGO_GLOSA", "COD."},
    "cod_rta": {"CODIGO RESPUESTA", "COD RESPUESTA", "COD RESPUESTA GLOSA"},
    "servicio": {"SERVICIO"},
    "aceptado": {"VALOR ACEPTADO", "ACEPTADO"},
    "objetado": {"VALOR OBJETADO", "OBJETADO"},
    "detalle": {"DETALLE RESPUESTA", "OBSERVACION RTA GLOSA", "OBSERVACIONES", "DETALLE"},
}


# El MASIVO de DGH (`tools/masivo_tramites_dgh.py`): las 34 columnas del export de
# SEGUIMIENTO y las cuatro del cargue. Va con mapeo explícito porque trae una columna
# «Observaciones» (la de la objeción, vacía) ANTES de «OBSERVACION» (la respuesta):
# con los alias de arriba se tomaba la vacía y todas las filas se saltaban en silencio.
COLUMNAS_MASIVO = {
    "factura": "FACTURACARTERA.FACTURA",
    "num": "LISTADOCONCEPTOS.OID",
    "cod_glosa": "LISTADOCONCEPTOS.CONCEPTOOBJECION.CODIGO",
    "cod_rta": "CODIGO RESPUESTA",
    "servicio": "LISTADOCONCEPTOS.SERVICIOPRODUCTOFACTURA.CODIGO",
    "aceptado": "VALOR ACEPTADO",
    "objetado": "LISTADOCONCEPTOS.VALOROBJECION",
    "detalle": "OBSERVACION",
}


def _indices_del_excel(encabezados: list[str]) -> dict[str, int]:
    """Qué columna es cada dato: el MASIVO de DGH por su nombre exacto; el Excel del
    extractor (o uno armado a mano), por los alias de `COLUMNAS`."""
    if COLUMNAS_MASIVO["factura"] in encabezados and (
        COLUMNAS_MASIVO["detalle"] in encabezados or COLUMNAS_MASIVO["cod_glosa"] in encabezados
    ):
        # Sin «OBSERVACION» es el export de DGH tal cual (la hoja I del libro de
        # Cartera): sirve para la revisión previa, que no escribe nada (06-11-2026).
        return {k: encabezados.index(v) for k, v in COLUMNAS_MASIVO.items() if v in encabezados}
    idx: dict[str, int] = {}
    for clave, alias in COLUMNAS.items():
        for i, h in enumerate(encabezados):
            if h in alias:
                idx[clave] = i
                break
    return idx


def normalizar_factura(f: str) -> str:
    """'HUS0000492542' -> '492542' (sin prefijo HUS ni ceros a la izquierda)."""
    s = re.sub(r"(?i)^hus", "", (f or "").strip())
    s = s.lstrip("0")
    return s or "0"


def _to_int(s) -> int:
    if s is None:
        return 0
    if isinstance(s, (int, float)):
        return int(s)
    txt = str(s).split(",")[0]
    return int(re.sub(r"[^\d]", "", txt) or "0")


def leer_excel_respuestas(ruta: Path, para_revisar: bool = False) -> dict[str, dict]:
    """Devuelve {factura: {"items": [...], "grupos": [...]}} donde cada item es
    {num, cod_glosa, cod_rta, servicio, aceptado, detalle} y cada grupo agrupa los
    items por (cod_rta, detalle) idénticos (respuesta masiva).

    06-11-2026, la entrada única: con `para_revisar`, también lee el libro de Cartera
    (GLOSAS_Y_DEVOLUCIONES) que baja del motor. Busca las hojas con el export de DGH
    (la I y la R; la D es de devoluciones) y toma los renglones aunque no traigan el
    texto de la respuesta: la revisión previa no escribe nada."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        sys.stderr.write("ERROR: falta openpyxl. Instalalo con: py -m pip install openpyxl\n")
        sys.exit(2)

    ruta = Path(ruta)
    if ruta.is_dir():
        sys.stderr.write(
            f"ERROR: «{ruta}» es una CARPETA. En «Excel de respuestas» va el ARCHIVO .xlsx "
            "(el MASIVO de DGH), por ejemplo «MASIVO MUTUAL SER 05112026.xlsx».\n"
        )
        sys.exit(2)
    if not ruta.is_file():
        sys.stderr.write(
            f"ERROR: no existe el archivo «{ruta}». Búsquelo en el Explorador, clic derecho "
            "→ «Copiar como ruta», y péguelo tal cual.\n"
        )
        sys.exit(2)
    wb = load_workbook(ruta, data_only=True, read_only=True)
    hojas = [wb.active] + [h for h in wb.worksheets if h is not wb.active]
    elegidas: list[tuple[object, dict, list]] = []
    for ws in hojas:
        filas_hoja = list(ws.iter_rows(values_only=True))
        if not filas_hoja:
            continue
        encabezados = [_norm_header(str(c)) for c in filas_hoja[0]]
        idx = _indices_del_excel(encabezados)
        if "factura" not in idx:
            continue
        if "detalle" in idx or (para_revisar and "cod_glosa" in idx):
            codigos = [
                str(f[idx["cod_glosa"]] or "").strip().upper()
                for f in filas_hoja[1:]
                if f and "cod_glosa" in idx and f[idx["cod_glosa"]]
            ]
            if codigos and sum(c.startswith("DE") for c in codigos) > len(codigos) / 2:
                continue  # conceptos de devolución (DE1601…): no son glosas
            elegidas.append((ws, idx, filas_hoja[1:]))
            if not para_revisar:
                break  # para responder, una sola hoja: la del MASIVO
    if elegidas:
        idx = elegidas[0][1]
    else:
        primera = list(wb.active.iter_rows(values_only=True, max_row=1))
        encabezados = [_norm_header(str(c)) for c in (primera[0] if primera else [])]
        idx = _indices_del_excel(encabezados)

    faltan = [k for k in ("factura",) if k not in idx] + (
        [] if para_revisar or "detalle" in idx else ["detalle"]
    )
    if faltan:
        sys.stderr.write(
            f"ERROR: el Excel no tiene columnas {faltan}. Encabezados: {encabezados}. "
            "Para el robot va el MASIVO de DGH (una fila por concepto, con OBSERVACION) o "
            "el Excel del extractor; el libro «PORTAL Y TEXTOS» es para leer.\n"
        )
        sys.exit(2)

    por_factura: dict[str, dict] = {}
    renglones = [(i, f) for _, i, filas_hoja in elegidas for f in filas_hoja]
    for idx, fila in renglones:
        if not fila:
            continue
        fac_raw = fila[idx["factura"]] if idx.get("factura") is not None else None
        detalle = fila[idx["detalle"]] if idx.get("detalle") is not None else None
        if not fac_raw or (not detalle and not para_revisar):
            continue
        detalle = detalle or ""
        fac = str(fac_raw).strip().upper()
        item = {
            "num": _to_int(fila[idx["num"]]) if "num" in idx else 0,
            "cod_glosa": str(fila[idx["cod_glosa"]]).strip()
            if "cod_glosa" in idx and fila[idx["cod_glosa"]]
            else "",
            "cod_rta": str(fila[idx["cod_rta"]]).strip()
            if "cod_rta" in idx and fila[idx["cod_rta"]]
            else "",
            "servicio": str(fila[idx["servicio"]]).strip()
            if "servicio" in idx and fila[idx["servicio"]]
            else "",
            "aceptado": _to_int(fila[idx["aceptado"]]) if "aceptado" in idx else 0,
            "objetado": _to_int(fila[idx["objetado"]]) if "objetado" in idx else 0,
            "detalle": str(detalle).strip(),
        }
        por_factura.setdefault(fac, {"items": []})["items"].append(item)

    # Agrupar por (cod_rta, detalle) idénticos — en glosa ratificada es un solo grupo.
    for datos in por_factura.values():
        grupos: dict[tuple, dict] = {}
        for it in datos["items"]:
            clave = (it["cod_rta"], it["detalle"])
            g = grupos.setdefault(
                clave, {"cod_rta": it["cod_rta"], "detalle": it["detalle"], "items": []}
            )
            g["items"].append(it)
        datos["grupos"] = list(grupos.values())
        # 05-11-2026: el texto de cada código de glosa, para la respuesta por código.
        # Un código con dos textos distintos queda en `conflictos`: no se adivina.
        por_codigo: dict[str, set[str]] = {}
        for it in datos["items"]:
            if it["cod_glosa"] and it["detalle"]:
                por_codigo.setdefault(it["cod_glosa"].upper(), set()).add(it["detalle"])
        datos["textos_por_codigo"] = {
            c: next(iter(t)) for c, t in por_codigo.items() if len(t) == 1
        }
        datos["conflictos"] = sorted(c for c, t in por_codigo.items() if len(t) > 1)
    wb.close()  # read_only=True mantiene abierto el handle del zip hasta cerrarlo.
    return por_factura


def sanitizar(texto: str) -> str:
    """Deja SOLO [A-Za-z0-9] y espacios, translitera tildes/ñ. Se usa SOLO si el
    portal de MUTUAL SER rechaza caracteres especiales (a confirmar en --explorar;
    por defecto el bot manda el texto tal cual)."""
    s = unicodedata.normalize("NFKD", texto or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ─── Login con reCAPTCHA (sesión persistida) ─────────────────────────────────


def _login_ok(page: Page) -> bool:
    try:
        if "/auth/login" in page.url:
            return False
        for t in LOGIN_OK_TEXTOS:
            if page.get_by_text(t, exact=False).count() > 0:
                return True
        return "/dashboard" in page.url
    except Exception:
        return False


def login_interactivo(page: Page, user: str, password: str, timeout_captcha_s: int = 240) -> None:
    """Login que rellena usuario/clave y ESPERA a que un humano resuelva el
    reCAPTCHA y entre. Al detectar la sesión activa, el llamador guarda el
    storage_state para reusarlo sin captcha en corridas posteriores."""
    logger.info("Abriendo login de MUTUAL SER…")
    page.goto(PORTAL_LOGIN, wait_until="domcontentloaded")
    if _login_ok(page):
        logger.info("Sesión ya activa.")
        return

    # Rellenar credenciales (selectores tolerantes).
    try:
        page.locator(
            "input[type=email], input[name*=correo i], input[name*=email i], input[type=text]"
        ).first.fill(user)
        page.locator("input[type=password]").first.fill(password)
        logger.info("Usuario y contraseña rellenados.")
    except Exception as e:
        logger.warning(f"No pude rellenar credenciales automáticamente: {e}")

    logger.warning(
        "⏳ RESOLVÉ EL reCAPTCHA y hacé clic en INGRESAR en la ventana del browser. "
        f"Espero hasta {timeout_captcha_s}s a que entres…"
    )
    t0 = time.time()
    while time.time() - t0 < timeout_captcha_s:
        if _login_ok(page):
            logger.info("✅ Login exitoso (sesión activa).")
            return
        time.sleep(2)
    raise RuntimeError("No se detectó login tras esperar el captcha (timeout).")


def abrir_sesion(p, args, user: str, password: str):
    """Abre/conecta el browser. Devuelve (browser, ctx, page, es_cdp).

    MODO --cdp URL (recomendado por el reCAPTCHA): se CONECTA a un Chrome real que
    el usuario abrió con --remote-debugging-port y donde YA inició sesión a mano. El
    captcha lo resuelve el usuario en su Chrome normal, así reCAPTCHA nunca ve un
    navegador automatizado (que es lo que lo hace fallar). El bot sólo maneja la
    pestaña ya autenticada. NO cierra ese Chrome al terminar.

    MODO default: lanza Chromium/Chrome controlado por Playwright y reutiliza
    --storage-state si existe; si no, login interactivo. OJO: en este modo el
    reCAPTCHA suele NEGARSE a validar (navegador detectado como automatizado) — usá
    --cdp si el captcha no pasa.
    """
    if args.cdp:
        logger.info(f"Conectando a tu Chrome vía CDP: {args.cdp}")
        # En Windows 'localhost' suele resolver a IPv6 (::1) y Chrome escucha en IPv4
        # (127.0.0.1) -> ECONNREFUSED. Probar variantes IPv4 automáticamente.
        candidatos = [args.cdp]
        for alias in ("localhost", "::1", "0.0.0.0"):
            if alias in args.cdp:
                candidatos.append(args.cdp.replace(alias, "127.0.0.1"))
        browser = None
        ultimo_error: Exception | None = None
        for url in dict.fromkeys(candidatos):  # dedup preservando orden
            try:
                browser = p.chromium.connect_over_cdp(url)
                if url != args.cdp:
                    logger.info(f"Conectado usando {url} (fallback IPv4).")
                break
            except Exception as e:  # noqa: BLE001
                ultimo_error = e
        if browser is None:
            raise RuntimeError(
                f"No pude conectarme a Chrome en {args.cdp} (ni por 127.0.0.1). Abra "
                "Chrome con tools\\ABRIR_CHROME_ZONASER.cmd (doble clic, sesión normal), "
                "entre a Zona Ser en esa ventana y vuelva a correr el robot. "
                f"Detalle: {ultimo_error}"
            ) from ultimo_error
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        # La pestaña del portal que muestra una factura o la lista; la página de error,
        # de última (05-11-2026, corridas #31 a #34).
        page, vistas = elegir_pestana(ctx.pages)
        if page is None:
            page = ctx.new_page()
        logger.info(f"Pestañas del portal en ese Chrome: {vistas}.")
        with contextlib.suppress(Exception):
            page.bring_to_front()  # que el auditor vea en cuál trabaja el robot
        page.set_default_navigation_timeout(120000)
        page.set_default_timeout(30000)
        page.on("dialog", lambda d: d.accept())
        if not _login_ok(page):
            logger.warning(
                "No detecto sesión activa en ese Chrome. En esa ventana: iniciá "
                "sesión en el portal (resolvé el captcha) y abrí el módulo / la "
                "factura ANTES de seguir. Igual continúo con la pestaña actual."
            )
        return browser, ctx, page, True

    storage = Path(args.storage_state)
    launch_kwargs = {
        "headless": not args.con_cabeza,
        "slow_mo": 300 if args.lento else 0,
        # Reduce la huella de automatización (ayuda algo, pero el reCAPTCHA igual
        # puede fallar — para eso está --cdp).
        "args": ["--disable-blink-features=AutomationControlled"],
    }
    if args.canal:
        launch_kwargs["channel"] = args.canal
    browser = p.chromium.launch(**launch_kwargs)
    ctx_kwargs = {"accept_downloads": True}
    if storage.is_file():
        logger.info(f"Reutilizando sesión guardada: {storage}")
        ctx_kwargs["storage_state"] = str(storage)
    ctx = browser.new_context(**ctx_kwargs)
    page = ctx.new_page()
    page.set_default_navigation_timeout(120000)
    page.set_default_timeout(30000)
    page.on("dialog", lambda d: d.accept())

    # Validar la sesión reutilizada; si no sirve, re-login interactivo.
    page.goto(PORTAL_MODULO, wait_until="domcontentloaded")
    if not _login_ok(page):
        if not args.con_cabeza:
            raise RuntimeError(
                "Sesión inválida/expirada y estás headless. Corré una vez con "
                "--con-cabeza (o mejor --cdp) para autenticarte y regenerar la sesión."
            )
        login_interactivo(page, user, password)
        ctx.storage_state(path=str(storage))
        logger.info(f"Sesión guardada en {storage} (reutilizable sin captcha).")
        page.goto(PORTAL_MODULO, wait_until="domcontentloaded")
    return browser, ctx, page, False


# ─── Exploración/calibración del DOM (equivalente web de dump_dg.py) ──────────


def explorar(page: Page, salida_dir: Path) -> None:
    """Vuelca la estructura del módulo para calibrar los  # TODO(portal):
    screenshot + inventario de inputs, botones, selects, links y cabeceras de tabla."""
    salida_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    page.wait_for_timeout(3000)
    shot = salida_dir / f"explorar_{ts}.png"
    try:
        page.screenshot(path=str(shot), full_page=True)
        logger.info(f"Screenshot: {shot}")
    except Exception as e:
        logger.warning(f"No pude sacar screenshot: {e}")

    dump = page.evaluate(
        """() => {
        const txt = el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().slice(0,80);
        // data-testid o class del/los SVG interno(s) (MUI: AddIcon, CloudUploadIcon...).
        const svgInfo = el => Array.from(el.querySelectorAll('svg'))
            .map(s => s.getAttribute('data-testid') || (s.getAttribute('class')||'').slice(0,45))
            .filter(Boolean).join(' , ');
        const desc = el => {
            const a = [];
            for (const at of ['id','name','type','placeholder','role','aria-label','data-testid','title','class']) {
                const v = el.getAttribute(at); if (v) a.push(at+'='+v.slice(0,55));
            }
            const svg = svgInfo(el);
            return el.tagName.toLowerCase()+' {'+a.join(' ')+'}'+(svg?' [svg: '+svg+']':'')+' '+txt(el);
        };
        const pick = (sel,n=100) => Array.from(document.querySelectorAll(sel)).slice(0,n).map(desc);
        const clean = h => (h||'').replace(/\\s+/g,' ');
        // HTML crudo de la 1ª tabla y de cualquier modal/dialog abierto — la fuente de
        // verdad para ver cómo se anidan input de valor y botón de observación.
        const tabla = document.querySelector('table');
        const dialog = document.querySelector('[role=dialog], .MuiDialog-root, .MuiModal-root');
        return {
            url: location.href,
            botones: pick('button, [role=button], input[type=button], input[type=submit], a[href]', 160),
            inputs: pick('input, textarea'),
            selects: pick('select, [role=combobox], mat-select'),
            iconos: Array.from(document.querySelectorAll('svg[data-testid]'))
                .slice(0,200).map(s => s.getAttribute('data-testid')),
            th: Array.from(document.querySelectorAll('th, [role=columnheader]')).slice(0,60).map(e=>txt(e)),
            links: Array.from(document.querySelectorAll('a')).slice(0,80).map(a=>({t:txt(a), href:a.getAttribute('href')})),
            tabla_html: clean(tabla ? tabla.outerHTML : '').slice(0, 40000),
            dialog_html: clean(dialog ? dialog.outerHTML : '').slice(0, 8000),
        };
    }"""
    )
    out = salida_dir / f"explorar_{ts}.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write(f"URL: {dump.get('url')}\n\n")
        for seccion in ("th", "botones", "iconos", "selects", "inputs", "links"):
            f.write(f"===== {seccion.upper()} =====\n")
            for row in dump.get(seccion, []):
                f.write(f"  {row}\n")
            f.write("\n")
        for seccion in ("dialog_html", "tabla_html"):
            html = dump.get(seccion) or ""
            f.write(f"===== {seccion.upper()} ({len(html)} chars) =====\n")
            f.write(html + "\n\n")
    logger.info(f"Volcado del DOM: {out}")
    logger.info(
        "Usá este volcado para completar los  # TODO(portal)  de este script "
        "(grilla, apertura de factura, formulario de respuesta, finalizar)."
    )


# ─── Procesamiento por factura (TODO: calibrar contra el portal) ─────────────


# Índices de columna (0-based) de la tabla "Detalle de respuesta de glosa"
# (24 columnas, confirmados con el volcado --explorar 2026-07-01):
@dataclass(frozen=True)
class Etapa:
    """Una de las dos pantallas en que se contesta una glosa en Zona Ser.

    `columnas`: el encabezado de cada dato (sin tildes, en mayúscula). `indices`: los
    calibrados con el volcado real; si los hay, mandan sobre el encabezado (la
    subsanación ya se probó así y no se toca)."""

    nombre: str
    activar: str
    enviar: re.Pattern
    codigo: re.Pattern
    columnas: tuple[tuple[str, tuple[str, ...]], ...]
    indices: tuple[tuple[str, int], ...] = ()


ETAPA_SUBSANACION = Etapa(
    nombre="subsanación",
    activar="SUBSANAR GLOSA",
    enviar=re.compile(r"enviar\s+subsanaci", re.I),
    codigo=re.compile(r"c[oó]digo\s+subsanaci", re.I),
    columnas=(("codigo_glosa", ("CODIGO DE GLOSA", "CODIGO GLOSA")),),
    indices=(("valor", 19), ("observacion", 21), ("soporte", 22)),
)
ETAPA_RESPUESTA = Etapa(
    nombre="respuesta inicial",
    activar="RESPONDER GLOSA",
    enviar=re.compile(r"enviar\s+respuesta", re.I),
    codigo=re.compile(r"c[oó]digo\s+respuesta", re.I),
    columnas=(
        ("codigo_glosa", ("CODIGO DE GLOSA", "CODIGO GLOSA")),
        ("valor", ("VALOR ACEPTADO IPS",)),
        ("observacion", ("OBSERVACIONES DE RESPUESTA", "OBSERVACION DE RESPUESTA")),
        ("soporte", ("SOPORTE DE RESPUESTA",)),
    ),
)
_RE_CODIGO_GLOSA = re.compile(r"^[A-Z]{2}\d{4}$")


def mapa_columnas(encabezados: list[str], etapa: Etapa) -> dict[str, int]:
    """El índice de cada dato en la tabla de `etapa`, leído de sus encabezados.

    Los índices calibrados de la etapa mandan. Lo que no está calibrado se busca por
    el encabezado; si no aparece, ValueError: no se adivina una columna."""
    norm = [_norm_header(h) for h in encabezados]
    mapa = dict(etapa.indices)
    for clave, nombres in etapa.columnas:
        if clave in mapa:
            continue
        objetivo = {_norm_header(n) for n in nombres}
        for i, h in enumerate(norm):
            if h in objetivo:
                mapa[clave] = i
                break
    faltan = [c for c in ("valor", "observacion", "soporte") if c not in mapa]
    if faltan:
        raise ValueError(
            f"En la tabla de {etapa.nombre} no encontré las columnas {faltan}. "
            f"Encabezados leídos: {encabezados}"
        )
    return mapa


def desfase_de_la_fila(celdas: list[str], idx_codigo: int | None) -> int:
    """Cuántas celdas está corrida una sub-fila respecto al encabezado.

    La sub-fila de una glosa puede no traer la celda del ÍTEM. La del código de glosa
    (TA2901) se reconoce por su forma; si no está donde dice el encabezado pero sí una
    sola celda más allá o más acá, ese es el corrimiento. Sin código, 0."""
    if idx_codigo is None:
        return 0
    textos = [str(c or "").strip() for c in celdas]
    if idx_codigo < len(textos) and _RE_CODIGO_GLOSA.match(textos[idx_codigo]):
        return 0
    donde = [j for j, t in enumerate(textos) if _RE_CODIGO_GLOSA.match(t)]
    return donde[0] - idx_codigo if len(donde) == 1 else 0


def _celda(celdas: list[str], idx: int | None, desfase: int) -> str:
    """El texto de la celda `idx` de una sub-fila, con su corrimiento ('' si no está)."""
    if idx is None:
        return ""
    j = idx + desfase
    return " ".join(str(celdas[j] if 0 <= j < len(celdas) else "").split())


def codigo_de_la_glosa(celdas: list[str], idx_codigo: int | None, desfase: int) -> str:
    """El código de glosa de una sub-fila ('' si no se puede leer)."""
    if idx_codigo is None:
        return ""
    j = idx_codigo + desfase
    texto = str(celdas[j] if 0 <= j < len(celdas) else "").strip().upper()
    return texto if _RE_CODIGO_GLOSA.match(texto) else ""


def etapa_de_la_pantalla(page: Page, timeout: int = 60000, espera_habilitado: int = 20000) -> Etapa:
    """En cuál pantalla quedó la factura abierta: la del botón habilitado,
    SUBSANAR GLOSA o RESPONDER GLOSA. Sin ninguno habilitado, la factura ya se
    contestó (o todavía no se puede): RuntimeError, para no tocarla.

    05-11-2026 (primer piloto, HUS554729): el portal pinta el botón apagado
    mientras termina de cargar la factura, y revisarlo apenas aparecía daba la
    factura por contestada. Ahora espera hasta `espera_habilitado` ms a que uno de
    los dos se habilite, y si no, dice cómo estaba cada uno."""
    patron = re.compile(r"^\s*(SUBSANAR|RESPONDER)\s+GLOSA\s*$", re.I)
    page.get_by_role("button", name=patron).first.wait_for(timeout=timeout)
    estados: dict[str, str] = {}
    t0 = time.time()
    while True:
        for etapa in (ETAPA_SUBSANACION, ETAPA_RESPUESTA):
            boton = page.get_by_role("button", name=etapa.activar, exact=True)
            visible = habilitado = False
            with contextlib.suppress(Exception):
                if boton.count():
                    visible = boton.first.is_visible()
                    habilitado = visible and boton.first.is_enabled()
            if habilitado:
                return etapa
            estados[etapa.activar] = "apagado" if visible else "no está"
        if (time.time() - t0) * 1000 >= espera_habilitado:
            break
        page.wait_for_timeout(500)
    como = ", ".join(f"{b}: {e}" for b, e in estados.items())
    raise RuntimeError(
        f"ni SUBSANAR GLOSA ni RESPONDER GLOSA se habilitaron en "
        f"{espera_habilitado // 1000} s ({como}): la factura ya se contestó o todavía "
        "no se puede contestar. No se toca."
    )


COL_TECNOLOGIA = 2  # celda con el botón "+" que expande/activa la fila
COL_VALOR_ACEPTADO = 19  # VALOR RATIFICADO ACEPTADO IPS (input al activar la fila)
COL_OBSERVACION = 21  # OBSERVACIONES DE SUBSANACIÓN (input + botón libro -> modal)
COL_SOPORTE = 22  # SOPORTE DE SUBSANACIÓN (íconos: ver / subir / cancelar)


def _visible(loc):
    """El primer elemento VISIBLE de `loc`, o None. `.first` puede ser una copia
    escondida: el 05-11-2026 la HUS554729 se veía en la lista y el robot esperó 30 s
    por un elemento que no se veía (corrida #21)."""
    with contextlib.suppress(Exception):
        for i in range(min(loc.count(), 20)):
            el = loc.nth(i)
            if el.is_visible():
                return el
    return None


def _esperar_visible(page: Page, loc, segundos: float):
    t0 = time.time()
    while time.time() - t0 < segundos:
        el = _visible(loc)
        if el is not None:
            return el
        page.wait_for_timeout(250)
    return None


# La página de error de Mutual Ser (05-11-2026, corridas #22 a #26): sale al recargar
# a la fuerza la dirección de la lista; entrando por el menú, la lista carga bien. La
# frase «Se ha presentado un problema» va DENTRO de la imagen de fondo: como texto solo
# trae «Si el problema persiste, comuniquese con el area de soporte…», «Codigo de
# error» y «Codigo del Evento: 20000051» (HUS0000554729_error.html).
_PAGINA_DE_ERROR = re.compile(
    r"Se ha presentado un problema|C[oó]digo del Evento|comun[ií]quese con el [aá]rea de soporte",
    re.I,
)


def _texto_de_la_pantalla(page: Page) -> str:
    """Lo que se ve en la pantalla (innerText: solo el texto visible)."""
    with contextlib.suppress(Exception):
        return page.evaluate("() => document.body ? document.body.innerText : ''") or ""
    return ""


def _pantalla_de(texto: str) -> str:
    if _PAGINA_DE_ERROR.search(texto):
        return "error"
    if re.search(r"Detalle de respuesta de glosa", texto, re.I):
        return "detalle"
    if re.search(r"cuentas m[eé]dicas glosadas", texto, re.I):
        return "lista"
    return "otra"


def que_pantalla_es(page: Page, espera_s: float = 0.0) -> str:
    """'detalle', 'lista', 'error' u 'otra': para el registro y para saber cómo
    llegar a la factura sin recargar la página. Con `espera_s`, si la pantalla todavía
    no se reconoce (está cargando), espera hasta ese tiempo."""
    t0 = time.time()
    while True:
        pantalla = _pantalla_de(_texto_de_la_pantalla(page))
        if pantalla != "otra" or time.time() - t0 >= espera_s:
            return pantalla
        page.wait_for_timeout(500)


def elegir_pestana(paginas: list) -> tuple:
    """La pestaña del portal con que trabajar, y qué se vio en cada una.

    El 05-11-2026 (corridas #31 a #34) el robot tomaba la PRIMERA pestaña del portal, y
    esa estaba en la página de error de Mutual Ser, mientras Yesid tenía la factura
    abierta en otra. Ahora se prefiere la que muestra el detalle de una factura, luego
    la lista; la página de error, de última."""
    del_portal = [p for p in paginas if PORTAL_BASE in (p.url or "")]
    if not del_portal:
        return (paginas[0] if paginas else None), "ninguna"
    vistas = [(p, _pantalla_de(_texto_de_la_pantalla(p))) for p in del_portal]
    resumen = f"{len(vistas)} ({', '.join(v for _, v in vistas)})"
    for preferida in ("detalle", "lista", "otra", "error"):
        for p, v in vistas:
            if v == preferida:
                return p, resumen
    return del_portal[0], resumen


def ya_esta_abierta(page: Page, corto: str) -> bool:
    """¿La pestaña ya muestra el detalle de esta factura? El portal pone «Factura
    HUS554729» en un <p> debajo de «Detalle de respuesta de glosa» (volcado del
    05-11-2026). Se mira el elemento visible y, por si acaso, el texto de la pantalla."""
    rx = re.compile(rf"Factura\s+{re.escape(corto)}\b")
    if _visible(page.get_by_text(rx)) is not None:
        return True
    return bool(rx.search(_texto_de_la_pantalla(page)))


# Cuánto se espera la factura en la primera página de la lista y en las demás. La
# primera, 90 s como antes del #1085: el portal a veces tarda en traer la lista.
ESPERA_GRILLA_PRIMERA_S = 90.0
ESPERA_GRILLA_OTRAS_S = 10.0
# Cuánto se mira la lista antes de consultar la factura con el filtro «Factura».
ESPERA_ANTES_DEL_FILTRO_S = 5.0
_ES_CONSULTAR = re.compile(r"^\s*consultar\s*$", re.I)
_ES_EL_CAMPO_FACTURA = re.compile(r"^\s*factura\s*\*?\s*$", re.I)


def _campo_factura(page: Page):
    """El campo «Factura» del filtro de la lista, si se ve; None si no."""
    return _visible(page.get_by_label(_ES_EL_CAMPO_FACTURA)) or _visible(
        page.get_by_role("textbox", name=_ES_EL_CAMPO_FACTURA)
    )


def _consultar_por_factura(page: Page, corto: str) -> bool:
    """Escribe la factura en el filtro «Factura» de la lista y pulsa CONSULTAR, como
    lo hizo Yesid el 06-11-2026 después de la corrida #37: al volver de una factura
    con VOLVER, Zona Ser deja la lista vacía («0–0 de 0») hasta que se consulta.
    Si el panel del filtro está cerrado, lo abre con su título. False si la pantalla
    no tiene ese filtro."""
    campo = _campo_factura(page)
    if campo is None:
        titulo = _visible(page.get_by_text("Cuentas médicas glosadas", exact=True))
        if titulo is not None:
            with contextlib.suppress(Exception):
                titulo.click()
            t0 = time.time()
            while campo is None and time.time() - t0 < 3:
                page.wait_for_timeout(250)
                campo = _campo_factura(page)
    consultar = _visible(page.get_by_role("button", name=_ES_CONSULTAR))
    if campo is None or consultar is None:
        return False
    try:
        campo.fill(corto)
        consultar.click()
    except Exception:  # noqa: BLE001
        return False
    logger.info(f"  No se veía en la lista: la consulto con el filtro «Factura» ({corto}).")
    return True


def buscar_en_la_grilla(page: Page, corto: str, paginas: int = 30) -> bool:
    """Busca la factura en la lista del portal y la abre.
    - Si se ve en la lista (la que se abre por el menú trae las facturas), la abre.
    - Si no, la consulta con el filtro «Factura» y CONSULTAR. Corrida #37
      (06-11-2026): después de VOLVER la lista quedó vacía y el robot esperó 90 s.
    - Si no está en la primera página, pasa a la siguiente con el botón del
      paginador. El 05-11-2026 la HUS555612 no estaba en la primera página y el
      robot esperó 90 s ahí y se cayó."""
    objetivo = page.get_by_text(corto, exact=True)
    siguiente = page.get_by_role("button", name="Ir a la página siguiente")
    el = _esperar_visible(page, objetivo, min(ESPERA_ANTES_DEL_FILTRO_S, ESPERA_GRILLA_PRIMERA_S))
    if el is not None:
        el.click()
        return True
    _consultar_por_factura(page, corto)
    espera = ESPERA_GRILLA_PRIMERA_S
    for _ in range(paginas):
        el = _esperar_visible(page, objetivo, espera)
        if el is not None:
            el.click()
            return True
        boton = _visible(siguiente)
        try:
            if boton is None or not boton.is_enabled():
                return False
            boton.click()
        except Exception:  # noqa: BLE001
            return False
        espera = ESPERA_GRILLA_OTRAS_S
    return False


_MENSAJE_PAGINA_DE_ERROR = (
    "el portal de Mutual Ser muestra su página de error («Codigo del Evento 20000051»). "
    "Es su cortafuegos, que marcó este Chrome como robot, y recargar no sirve. Cierre "
    "todos los Chrome y ábralo con tools\\ABRIR_CHROME_ZONASER.cmd (perfil limpio). Entre "
    "por el menú a «Consultar cuentas médicas glosadas», abra la factura y vuelva a correr "
    "el robot: si la encuentra abierta, sigue desde ahí."
)

# 06-11-2026: sin --cdp el robot abría un Chromium oculto («HeadlessChrome»), y el
# cortafuegos FortiWeb de Zona Ser bloquea esa huella como robot conocido (la página
# de error del «Codigo del Evento 20000051»; en la documentación de Fortinet, el
# 20000051 es «Known Bots Detection»). Con el Chrome del auditor (--cdp) no pasa.
_MENSAJE_SIN_CDP = (
    "Sin «Chrome del auditor ya abierto» el robot abriría un navegador automático oculto, "
    "y el cortafuegos de Zona Ser lo bloquea como robot («Codigo del Evento 20000051»). "
    "Abra Chrome con tools\\ABRIR_CHROME_ZONASER.cmd (doble clic, sesión normal), entre a "
    "Zona Ser en esa ventana y corra el robot con --cdp http://127.0.0.1:9222."
)


_MENSAJE_SIN_LISTA = (
    "la pestaña no está en la lista de facturas ni en una factura. Entre por el menú a "
    "«Consultar cuentas médicas glosadas» (o abra la factura) y vuelva a correr el robot."
)
# Cuánto se espera a que la pantalla se reconozca al empezar (por si está cargando).
ESPERA_PANTALLA_S = 10.0


def _abrir_factura(page: Page, factura: str) -> Etapa:
    """Abre la factura por su número corto (ej. 'HUS510639') y dice en cuál etapa
    está. Si la pestaña ya la tiene abierta, sigue desde ahí; si no, la busca en la
    lista del portal, página por página."""
    corto = "HUS" + normalizar_factura(factura)  # 'HUS0000510639' -> 'HUS510639'
    pantalla = que_pantalla_es(page, espera_s=ESPERA_PANTALLA_S)
    logger.info(f"  Pantalla al empezar: {pantalla}.")
    if pantalla in ("otra", "error"):
        # Para saber qué veía el robot sin pedir fotos (corridas #26 y #27: «otra»).
        visto = " ".join(_texto_de_la_pantalla(page).split())[:160]
        logger.info(f"    dirección: {page.url[:120]} · se ve: «{visto or '(nada)'}»")
    if ya_esta_abierta(page, corto):
        logger.info(f"  {corto} ya está abierta en el Chrome: sigo desde ahí.")
    else:
        if pantalla == "error":
            raise RuntimeError(_MENSAJE_PAGINA_DE_ERROR)
        if pantalla == "detalle":
            # Otra factura abierta: a la lista con VOLVER, sin recargar la página.
            volver = _visible(page.get_by_role("button", name=re.compile(r"^\s*volver\s*$", re.I)))
            if volver is not None:
                volver.click()
                pantalla = "lista"
        if pantalla != "lista":
            # No se carga la dirección de la lista: eso es lo que hace salir la página de
            # error de Mutual Ser (05-11-2026). Se pide entrar por el menú.
            raise RuntimeError(_MENSAJE_SIN_LISTA)
        logger.info(f"  Buscando {corto} en la lista…")
        if not buscar_en_la_grilla(page, corto):
            if que_pantalla_es(page) == "error":
                raise RuntimeError(_MENSAJE_PAGINA_DE_ERROR)
            raise RuntimeError(
                f"no encontré {corto} en la lista de facturas del portal, ni consultándola "
                "con el filtro «Factura». Revise que siga pendiente de respuesta. Ábrala a "
                "mano en Zona Ser y vuelva a correr el robot: si la encuentra abierta, sigue "
                "desde ahí."
            )
    # Señal de que abrió el detalle: SUBSANAR GLOSA o, en una glosa nueva, RESPONDER
    # GLOSA (05-11-2026).
    etapa = etapa_de_la_pantalla(page)
    logger.info(f"  Detalle de {corto} abierto ({etapa.nombre}).")
    return etapa


def _dump_tabla(page: Page, evidencias: Path, nombre: str) -> None:
    """Diagnóstico: vuelca el outerHTML de la 1ª tabla a un archivo para inspeccionar
    la estructura real (clases MUI estables) cuando un selector falla."""
    try:
        evidencias.mkdir(parents=True, exist_ok=True)
        html = page.locator("table").first.evaluate("e => e.outerHTML")
        (evidencias / nombre).write_text(html, encoding="utf-8")
        logger.info(f"    [diag] tabla volcada: {evidencias / nombre}")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"    [diag] no pude volcar la tabla: {e}")


def _dump_modal(page: Page, evidencias: Path, nombre: str = "dbg_modal.html") -> None:
    """Diagnóstico: vuelca el HTML del overlay/modal MUI visible, si hay alguno."""
    try:
        loc = page.locator(".MuiModal-root, .MuiDialog-root, [role=presentation]")
        if loc.count() == 0:
            return
        evidencias.mkdir(parents=True, exist_ok=True)
        html = loc.last.evaluate("e => e.outerHTML")
        (evidencias / nombre).write_text(html, encoding="utf-8")
        logger.info(f"    [diag] modal volcado: {evidencias / nombre}")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"    [diag] no pude volcar el modal: {e}")


def _item_rows(page: Page):
    """Filas de ÍTEM padre: las que tienen el botón "+" en la celda TECNOLOGÍA (3ª).
    Al expandir un ítem se insertan 1..N sub-filas de glosa (que NO tienen ese botón),
    así que esto devuelve exactamente los ítems padre, en orden y estable aunque haya
    varias expandidas (el portal NO es acordeón: permite varias abiertas a la vez)."""
    return page.locator("table tbody tr:has(td:nth-child(3) button)")


# 06-11-2026 (HUS572027, 572544 y 572525, volcado de Yesid): en Zona Ser las glosas de
# autorización traen la casilla del valor apagada (disabled) y el aviso «Glosa por
# subsanar por nota de ajuste». No se contestan con texto. El robot se quedaba 30 s
# esperando a que se encendiera la primera y la factura salía en ERROR.
_NOTA_DE_AJUSTE = re.compile(r"nota de ajuste", re.IGNORECASE)


def glosa_bloqueada(detail) -> str:
    """'' si la glosa se puede llenar; si no, el aviso del portal (o por qué no)."""
    try:
        casilla = detail.locator("input.MuiInputBase-inputAdornedEnd").first
        if not casilla.count() or casilla.is_enabled():
            return ""
    except Exception:  # noqa: BLE001
        return ""
    with contextlib.suppress(Exception):
        for el in detail.locator("[aria-label]").all():
            etiqueta = (el.get_attribute("aria-label") or "").strip()
            if _NOTA_DE_AJUSTE.search(etiqueta):
                return etiqueta
    return "la casilla del valor está apagada"


def _detail_rows(page: Page):
    """Sub-filas de DETALLE (una por glosa): las únicas con el input editable de
    VALOR RATIFICADO ACEPTADO IPS. OJO: un ítem puede tener VARIAS glosas (p. ej. las
    tecnologías 799/dispositivos traen TA0201 + TA0601), y cada una es una sub-fila
    propia que hay que responder. Los ítems padre no tienen ese input."""
    return page.locator("table tbody tr:has(input.MuiInputBase-inputAdornedEnd)")


def _set_valor(detail, valor: int, timeout: int = 12000) -> None:
    # Input de VALOR RATIFICADO ACEPTADO IPS dentro de la sub-fila de detalle del ítem
    # (clase MUI estable). Se resuelve DENTRO de `detail` para no pisar otra fila.
    inp = detail.locator("input.MuiInputBase-inputAdornedEnd").first
    inp.wait_for(state="visible", timeout=timeout)
    inp.click()
    inp.fill(str(valor))
    inp.press("Tab")  # dispara la validación (check verde)


def _set_observacion(page: Page, detail, texto: str, columna: int = COL_OBSERVACION) -> None:
    # Botón de OBSERVACIONES (col 21 en la subsanación) de ESTA sub-fila -> modal.
    detail.locator("td").nth(columna).locator("button").first.click()
    # El modal NO expone role=dialog fiable y hay decenas de textareas OCULTAS (una por
    # fila) -> tomar la ÚNICA textarea VISIBLE (la del modal) + el botón ACEPTAR.
    ta = page.locator("textarea:visible").last
    ta.wait_for(state="visible", timeout=15000)
    ta.fill(texto)
    page.get_by_role("button", name="ACEPTAR", exact=True).click()
    ta.wait_for(state="hidden", timeout=15000)


# Pausa entre elegir el PDF y GUARDAR. El 05-11-2026 (HUS554729, corrida #15) el robot
# hacía clic en GUARDAR apenas aparecía: puso ✓ en las 49 glosas y el portal no guardó
# ningún PDF, mientras que a mano (con un segundo de por medio) sí quedaban. Las glosas
# salían cada 14,5 s parejos: clic en GUARDAR + 12 s esperando un «exitosa» que no
# llegó. Es una deducción por los tiempos; por eso, además, ahora se comprueba.
PAUSA_ANTES_DE_GUARDAR_MS = 1500
# Cuánto se espera a que la glosa muestre su PDF después de GUARDAR.
ESPERA_DEL_SOPORTE_S = 20.0
# Los avisos del portal (MUI Snackbar/Alert) y otros comunes.
_AVISOS = "[role=alert], .MuiAlert-message, .MuiSnackbarContent-message, .Toastify__toast"


def soporte_cargado(cell) -> bool | None:
    """¿La glosa ya tiene su PDF? En la respuesta inicial (volcados del portal,
    05-11-2026, HUS554729): sin PDF, «ver» (1.º de 3) y «limpiar» (3.º) están
    apagados y la nube va en rojo; con PDF, los tres se encienden en azul.

    None si la celda no tiene esos 3 botones: entonces no se sabe."""
    botones = cell.get_by_role("button")
    if botones.count() < 3:
        return None
    return botones.nth(0).is_enabled()


def _aviso_del_portal(page: Page, segundos: float = 12.0) -> str:
    """El aviso que muestra el portal después de GUARDAR («Carga de archivo
    exitosa», o el error), para que quede en el registro. "" si no sale ninguno."""
    t0 = time.time()
    while time.time() - t0 < segundos:
        with contextlib.suppress(Exception):
            for el in page.locator(_AVISOS).all():
                if el.is_visible():
                    texto = " ".join((el.inner_text() or "").split())
                    if texto:
                        return texto[:200]
        with contextlib.suppress(Exception):
            ok = page.get_by_text(re.compile(r"exitos", re.I)).first
            if ok.count() and ok.is_visible():
                return " ".join((ok.inner_text() or "").split())[:200]
        page.wait_for_timeout(250)
    return ""


def _volcar_paso(page: Page, evidencias: Path, nombre: str) -> None:
    """Foto y HTML de la pantalla en un paso de la subida del PDF (solo la primera
    subida de cada corrida): con eso se calibra sin pedirle volcados al auditor."""
    with contextlib.suppress(Exception):
        evidencias.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(evidencias / f"{nombre}.png"))
        (evidencias / f"{nombre}.html").write_text(page.content()[:400000], encoding="utf-8")
        logger.info(f"    [diag] {nombre}: {evidencias / nombre}.png y .html")


def _intentar_subida(
    page: Page, cell, pdf: Path, evidencias: Path, pausa_ms: int, volcar: bool = False
) -> str:
    """Un intento: abre la ventana del soporte, elige el PDF, espera `pausa_ms` y
    hace clic en GUARDAR. Devuelve el aviso que mostró el portal ("" si ninguno)."""
    botones = cell.get_by_role("button")
    botones.first.wait_for(state="visible", timeout=8000)
    # El de subir es el del medio (2º de 3); si hubiera menos, tomo el primero.
    idx = 1 if botones.count() >= 3 else 0
    botones.nth(idx).click()
    # Esperar el título del modal ("SOPORTE - Cargar archivos") en vez de 800ms fijos;
    # si el título no matchea, el cap de 2s deja el comportamiento como antes.
    with contextlib.suppress(Exception):
        page.get_by_text(re.compile(r"cargar archivos", re.I)).last.wait_for(timeout=2000)
    if volcar:
        _volcar_paso(page, evidencias, "dbg_soporte_1_abierta")
    try:
        finp = page.locator('input[type="file"]').last
        finp.wait_for(state="attached", timeout=8000)
        finp.set_input_files(str(pdf))
    except Exception as e:  # noqa: BLE001
        _dump_modal(page, evidencias, "dbg_modal_soporte.html")
        raise RuntimeError(
            f"no encontré el input de archivo del soporte ({str(e)[:100]}). Volqué el "
            f"modal en {evidencias / 'dbg_modal_soporte.html'} para calibrar."
        ) from e
    # Confirmar/guardar dentro del modal (si el modal tiene su propio GUARDAR).
    guardar = page.get_by_role("button", name=re.compile(r"^guardar$", re.I))
    with contextlib.suppress(Exception):
        guardar.last.wait_for(state="visible", timeout=5000)
    page.wait_for_timeout(pausa_ms)
    if volcar:
        _volcar_paso(page, evidencias, "dbg_soporte_2_elegido")
    with contextlib.suppress(Exception):
        guardar.last.click()
    aviso = _aviso_del_portal(page, 12.0)
    # Esperar a que el modal se cierre (GUARDAR desaparece) en vez de 400ms fijos.
    with contextlib.suppress(Exception):
        guardar.last.wait_for(state="hidden", timeout=8000)
    if volcar:
        _volcar_paso(page, evidencias, "dbg_soporte_3_guardado")
    return aviso


def _subir_soporte(
    page: Page, detail, pdf: Path, evidencias: Path, columna: int = COL_SOPORTE
) -> None:
    """Sube `pdf` como SOPORTE DE SUBSANACIÓN de ESTA sub-fila de detalle.

    La celda SOPORTE (col 22) tiene 3 botones en <span aria-label=…>: "Ver
    documentos", el de subir (nube; su aria-label cambia según el estado) y "Limpiar
    soporte". Clic en el de subir -> modal "SOPORTE - Cargar archivos" -> input file
    + GUARDAR -> toast "Carga de archivo exitosa"."""
    cell = detail.locator("td").nth(columna)
    _intentar_subida(page, cell, pdf, evidencias, PAUSA_ANTES_DE_GUARDAR_MS)


def subir_y_comprobar(
    page: Page, detail, pdf: Path, evidencias: Path, columna: int, volcar: bool = False
) -> str:
    """La subida del PDF en la respuesta inicial, comprobada en el portal.

    - Si la glosa ya tiene su PDF, no lo vuelve a subir: "ya tenía".
    - Si no, lo sube y espera a que la glosa lo muestre: "subido".
    - Si no queda, lo intenta otra vez con más pausa. Si tampoco, se detiene y dice
      qué mostró el portal, en vez de dar la glosa por buena (05-11-2026)."""
    cell = detail.locator("td").nth(columna)
    cell.get_by_role("button").first.wait_for(state="visible", timeout=8000)
    if soporte_cargado(cell):
        return "ya tenía"
    aviso = ""
    for intento in (1, 2):
        aviso = _intentar_subida(
            page, cell, pdf, evidencias, PAUSA_ANTES_DE_GUARDAR_MS * intento, volcar
        )
        volcar = False
        # Si el portal ya dijo otra cosa que «exitosa», no se espera de más.
        espera = ESPERA_DEL_SOPORTE_S if (not aviso or re.search(r"exitos", aviso, re.I)) else 2
        t0 = time.time()
        while time.time() - t0 < espera:
            if soporte_cargado(cell):
                return "subido"
            page.wait_for_timeout(250)
        logger.warning(
            f"      el PDF no quedó en el intento {intento}; el portal dijo: «{aviso or 'nada'}»"
        )
    raise RuntimeError(
        f"el PDF no quedó cargado después de 2 intentos (el portal dijo: «{aviso or 'nada'}»). "
        "No se sigue con las demás glosas para no dejarlas a medias."
    )


def responder_items(
    page: Page,
    etapa: Etapa,
    valor: int,
    texto_unico: str,
    textos_por_codigo: dict[str, str],
    evidencias: Path,
    max_items: int = 0,
    lento: bool = False,
    soporte: Path | None = None,
    revision: list[dict] | None = None,
) -> tuple[int, dict[str, int]]:
    """Pone la tabla en edición (SUBSANAR GLOSA o RESPONDER GLOSA), EXPANDE todos los
    ítems y llena CADA sub-fila de glosa con el valor, la observación y —si se pasó
    `soporte`— el PDF. Un ítem puede tener varias glosas (cada una es su propia
    sub-fila) y hay que responderlas TODAS, o el botón de enviar no se habilita.

    La observación es `texto_unico` si lo hay; si no, la del código de glosa de ESA
    sub-fila (05-11-2026: la respuesta inicial de MUTUAL trae TA2901 y TA0201 en la
    misma factura, cada uno con su texto). Si falta el texto de un código, no se llena
    nada más y se avisa: no se pone el texto de otro código.

    Devuelve (glosas llenadas, {código: cuántas}). NOTA: procesa la página actual
    (>1 página aún es un TODO)."""
    page.get_by_role("button", name=etapa.activar, exact=True).click()
    # Esperar a que la tabla en edición termine de renderizar: el conteo de ítems
    # padre debe ser >0 y estable en dos lecturas seguidas (antes: 1500ms fijos).
    prev = -1
    t0 = time.time()
    while time.time() - t0 < 10:
        cur = _item_rows(page).count()
        if cur and cur == prev:
            break
        prev = cur
        page.wait_for_timeout(300)
    _dump_tabla(page, evidencias, "dbg_edicion_inicial.html")

    # 1) Expandir los ítems padre: cada "+" revela 1..N sub-filas de glosa. En el
    #    piloto (max_items) solo los necesarios: el 05-11 abría los 49 de la HUS554729
    #    (3½ minutos callado) para llenar una sola glosa.
    n_items = _item_rows(page).count()
    logger.info(
        f"  Modo {etapa.nombre} activo. Ítems padre: {n_items}. "
        + (
            f"Abriendo los necesarios para {max_items} glosa(s)…"
            if max_items
            else "Abriendo todos…"
        )
    )
    abiertos = 0
    for i in range(n_items):
        if max_items and _detail_rows(page).count() >= max_items:
            break
        parent = _item_rows(page).nth(i)
        antes = _detail_rows(page).count()
        with contextlib.suppress(Exception):
            parent.locator("td:nth-child(3) button").first.scroll_into_view_if_needed()
            parent.locator("td:nth-child(3) button").first.click()
        # Esperar a que aparezcan las sub-filas de ESTE ítem (antes: 250ms fijos). El
        # cap de 2s sólo se agota si el click no expandió nada (antes pasaba en
        # silencio y la glosa quedaba sin llenar).
        t1 = time.time()
        while _detail_rows(page).count() <= antes and time.time() - t1 < 2:
            page.wait_for_timeout(50)
        abiertos += 1
        if abiertos % 10 == 0:  # mandamiento 6: que la tarjeta muestre que sigue vivo
            logger.info(f"    abiertos {abiertos} de {n_items} ítems…")
    page.wait_for_timeout(300)
    logger.info(f"  Ítems abiertos: {abiertos} de {n_items}.")
    _dump_tabla(page, evidencias, "dbg_expandido.html")

    # 2) Las columnas: las calibradas de la etapa o, si no, por su encabezado.
    try:
        mapa = mapa_columnas(page.locator("table thead th").all_inner_texts(), etapa)
    except ValueError as e:
        raise RuntimeError(
            f"{e}. Se volcó la tabla en {evidencias} (dbg_expandido.html) para calibrar."
        ) from e
    idx_codigo = mapa.get("codigo_glosa")
    # Para la revisión previa (06-11-2026): el valor glosado y la tecnología de cada glosa.
    encabezados = [_norm_header(h) for h in page.locator("table thead th").all_inner_texts()]
    idx_glosado = encabezados.index("VALOR GLOSADO") if "VALOR GLOSADO" in encabezados else None
    idx_tecno = encabezados.index("TECNOLOGIA") if "TECNOLOGIA" in encabezados else None
    if not texto_unico and idx_codigo is None and revision is None:
        raise RuntimeError(
            "la factura trae un texto por código de glosa y en la tabla no encontré la "
            "columna CÓDIGO DE GLOSA: no se llena nada para no poner un texto equivocado."
        )

    # 3) Llenar TODAS las sub-filas de detalle (una por glosa). Los ítems 799 traen 2.
    total = _detail_rows(page).count()
    n = min(total, max_items) if max_items else total
    logger.info(
        f"  Glosas a responder: {total} — a llenar: {n}"
        + ("  (con soporte PDF)" if soporte else "")
    )
    if total < abiertos:
        logger.warning(
            f"  ⚠ Se detectaron {total} glosas pero {abiertos} ítems abiertos: puede que "
            "algún ítem no se expandiera. Revise dbg_expandido.html."
        )
    hechos = 0
    codigos: dict[str, int] = {}
    pdfs: dict[str, int] = {}
    # En la respuesta inicial la subida se comprueba en el portal (05-11-2026).
    comprobar = etapa is ETAPA_RESPUESTA
    volcar_subida = True
    saltadas: dict[str, int] = {}
    avisos_saltadas: set[str] = set()
    for i in range(n):
        detail = _detail_rows(page).nth(i)  # re-query por el re-render de cada llenado
        with contextlib.suppress(Exception):
            detail.scroll_into_view_if_needed()
        celdas = detail.locator("td").all_inner_texts()
        desfase = desfase_de_la_fila(celdas, idx_codigo)
        codigo = codigo_de_la_glosa(celdas, idx_codigo, desfase)
        bloqueo = glosa_bloqueada(detail)
        if revision is not None:  # solo leer: no se llena nada
            revision.append(
                {
                    "glosa": i + 1,
                    "codigo": codigo,
                    "tecnologia": _celda(celdas, idx_tecno, desfase),
                    "valor_glosado": _to_int(_celda(celdas, idx_glosado, desfase))
                    if idx_glosado is not None
                    else None,
                    "estado": "bloqueada" if bloqueo else "se puede llenar",
                    "aviso": bloqueo,
                    "texto_en_excel": "sí"
                    if (texto_unico or codigo in textos_por_codigo)
                    else "no",
                }
            )
            continue
        if bloqueo:
            saltadas[codigo or "?"] = saltadas.get(codigo or "?", 0) + 1
            avisos_saltadas.add(bloqueo)
            logger.info(f"    glosa {i + 1}/{n} {codigo}: el portal no la deja llenar ({bloqueo}).")
            continue
        if texto_unico:
            texto = texto_unico
        elif codigo in textos_por_codigo:
            texto = textos_por_codigo[codigo]
        else:
            _dump_tabla(page, evidencias, f"dbg_sin_texto_glosa{i + 1}.html")
            raise RuntimeError(
                f"la glosa {i + 1} es «{codigo or 'sin código legible'}» y el Excel no trae "
                f"texto para ese código en esta factura (trae {sorted(textos_por_codigo)}). "
                "No se llena con el texto de otro código."
            )
        estado_pdf = ""
        try:
            _set_valor(detail, valor)
            _set_observacion(page, detail, texto, mapa["observacion"] + desfase)
            if soporte is not None and comprobar:
                estado_pdf = subir_y_comprobar(
                    page, detail, soporte, evidencias, mapa["soporte"] + desfase, volcar_subida
                )
                volcar_subida = volcar_subida and estado_pdf == "ya tenía"
                pdfs[estado_pdf] = pdfs.get(estado_pdf, 0) + 1
            elif soporte is not None:
                _subir_soporte(page, detail, soporte, evidencias, mapa["soporte"] + desfase)
        except Exception as e:  # noqa: BLE001
            _dump_tabla(page, evidencias, f"dbg_error_glosa{i + 1}.html")
            _dump_modal(page, evidencias, f"dbg_modal_glosa{i + 1}.html")
            raise RuntimeError(
                f"Falló el llenado de la glosa {i + 1}: {str(e)[:150]}. Se volcó el HTML "
                f"de la tabla en {evidencias} (dbg_*.html) para calibrar el selector."
            ) from e
        hechos += 1
        if codigo:
            codigos[codigo] = codigos.get(codigo, 0) + 1
        logger.info(
            f"    glosa {i + 1}/{n} {codigo} ✓" + (f" (PDF {estado_pdf})" if estado_pdf else "")
        )
        if lento:
            page.wait_for_timeout(300)
    if pdfs:
        partes = []
        if pdfs.get("subido"):
            partes.append(f"{pdfs['subido']} subidos y comprobados en el portal")
        if pdfs.get("ya tenía"):
            partes.append(f"{pdfs['ya tenía']} ya lo tenían")
        logger.info("  PDF de soporte: " + "; ".join(partes) + ".")
    _ULTIMO_LLENADO.clear()
    _ULTIMO_LLENADO.update(
        {
            "saltadas": sum(saltadas.values()),
            "por_codigo": dict(saltadas),
            "avisos": sorted(avisos_saltadas),
        }
    )
    if saltadas:
        cuantas = ", ".join(f"{c}: {k}" for c, k in sorted(saltadas.items()))
        logger.info(
            f"  El portal no deja llenar {sum(saltadas.values())} glosa(s) ({cuantas}): "
            f"{'; '.join(sorted(avisos_saltadas))}. No se contestan con texto; se dejan quietas."
        )
        if not hechos and revision is None:
            raise RuntimeError(
                f"el portal no deja llenar ninguna glosa de esta factura ({cuantas}: "
                f"{'; '.join(sorted(avisos_saltadas))}). No hay nada que responder aquí."
            )
    return hechos, codigos


def subsanar_items(
    page: Page,
    valor: int,
    texto: str,
    evidencias: Path,
    max_items: int = 0,
    lento: bool = False,
    soporte: Path | None = None,
) -> int:
    """La subsanación de siempre: el mismo (valor, texto) en todas las glosas."""
    hechos, _ = responder_items(
        page,
        ETAPA_SUBSANACION,
        valor,
        texto,
        {},
        evidencias,
        max_items=max_items,
        lento=lento,
        soporte=soporte,
    )
    return hechos


# La lista en que se vuelve el botón del código en el portal real (06-11-2026).
_LISTA_DEL_CODIGO = "[role=combobox], [aria-haspopup=listbox], .MuiSelect-select"


def _opcion_del_codigo(page: Page, rx: re.Pattern):
    """La opción del código que se ve en la lista abierta, o None."""
    for cand in (
        page.get_by_role("option", name=rx),
        page.get_by_role("menuitem", name=rx),
        page.get_by_role("radio", name=rx),
        page.locator("li", has_text=rx),
        page.locator("label", has_text=rx),
    ):
        el = _visible(cand)
        if el is not None:
            return el
    return None


def _la_lista_del_codigo(page: Page):
    """La lista del código que se ve; si hay varias, la última (va al pie, junto a
    ACEPTAR GLOSA TOTAL). None si no se ve ninguna."""
    loc = page.locator(_LISTA_DEL_CODIGO)
    with contextlib.suppress(Exception):
        for i in reversed(range(min(loc.count(), 20))):
            if loc.nth(i).is_visible():
                return loc.nth(i)
    return None


def _comprobar_el_codigo_elegido(page: Page, rx: re.Pattern, codigo: str) -> None:
    """Si la lista muestra OTRO código (RE9602 en vez de RE9901), se detiene antes de
    enviar. Espera hasta 3 s a que la lista muestre el elegido."""
    mostrado = ""
    t0 = time.time()
    while time.time() - t0 < 3:
        lista = _la_lista_del_codigo(page)
        with contextlib.suppress(Exception):
            mostrado = " ".join((lista.inner_text() or "").split()) if lista else ""
        if not mostrado or rx.search(mostrado):
            return
        page.wait_for_timeout(150)
    if re.search(r"RE\d{3,4}", mostrado):
        raise RuntimeError(
            f"¡La lista del código quedó en '{mostrado}', NO en '{codigo}'! Me detengo "
            "ANTES de enviar para no mandar un código equivocado."
        )


def _elegir_por_boton(page: Page, etapa: Etapa, rx: re.Pattern, codigo: str = "") -> bool:
    """En la respuesta inicial el código es un BOTÓN («CÓDIGO RESPUESTA DE GLOSA
    GENERAL»). Hace lo mismo que hizo Yesid el 06-11-2026 al cerrar la HUS554729:
    - clic en el botón; en el portal real se vuelve una lista cerrada, con el aviso
      «Sr. Prestador por favor seleccione una opción»;
    - clic en esa lista, que muestra RE9602 INJUSTIFICADA y RE9901 SUBSANADA TOTAL;
    - clic en la opción del código, y ACEPTAR o GUARDAR si los pide.
    Antes esperaba la opción justo después del botón y, si no salía, pulsaba Escape,
    y la lista podía volver a ser botón. Si la lista queda en otro código, se detiene.
    Espera 6 s y por lo menos 20 miradas: un rato en que el PC se queda quieto no le
    gasta el plazo sin mirar (14-12-2026).
    False si no hay ese botón o no aparece la opción."""
    boton = page.get_by_role("button", name=etapa.codigo)
    try:
        if not boton.count() or not boton.first.is_visible():
            return False
        boton.first.scroll_into_view_if_needed()
        boton.first.click()
    except Exception:  # noqa: BLE001
        return False
    t0 = time.time()
    abri_la_lista = False
    # Se rinde a los 6 s Y después de mirar 20 veces (20 x 250 ms). Contaba solo los
    # segundos: si el PC se quedaba quieto en ese rato, el plazo se iba sin mirar, abría
    # la lista ya tarde y pulsaba Escape con la opción a la vista. Pasó en la
    # verificación del 14-12-2026, con 4 tandas de pruebas a la vez.
    miradas = 0
    while miradas < 20 or time.time() - t0 < 6:
        miradas += 1
        el = _opcion_del_codigo(page, rx)
        if el is not None:
            el.click()
            page.wait_for_timeout(300)
            _comprobar_el_codigo_elegido(page, rx, codigo or rx.pattern)
            confirmar = page.get_by_role(
                "button", name=re.compile(r"^(aceptar|guardar|confirmar)$", re.I)
            )
            with contextlib.suppress(Exception):
                if confirmar.count() and confirmar.last.is_visible():
                    confirmar.last.click()
            return True
        if not abri_la_lista and time.time() - t0 >= 1.0:
            lista = _la_lista_del_codigo(page)
            if lista is not None:
                with contextlib.suppress(Exception):
                    lista.scroll_into_view_if_needed()
                    lista.click()
                abri_la_lista = True
        page.wait_for_timeout(250)
    with contextlib.suppress(Exception):
        page.keyboard.press("Escape")
    return False


def _seleccionar_codigo(
    page: Page, codigo: str, evidencias: Path, etapa: Etapa = ETAPA_SUBSANACION
) -> None:
    """Selecciona el CÓDIGO SUBSANACIÓN (dropdown abajo, junto a ACEPTAR TOTAL
    RATIFICADO) que HABILITA (pone verde) el botón ENVIAR SUBSANACIÓN. En glosa
    ratificada total el código es `RE9901` (la opción real dice 'RE9901 SUBSANADA
    TOTAL'). Puede haber otros combobox en la pantalla (p. ej. el paginador), así que
    probamos cada uno y elegimos el que ofrezca ese código."""
    rx = re.compile(re.escape(codigo), re.I)
    page.wait_for_timeout(900)  # dejar asentar el selector tras el llenado
    if etapa is ETAPA_RESPUESTA and _elegir_por_boton(page, etapa, rx, codigo):
        logger.info(f"  Código de respuesta elegido con el botón: {codigo}")
        return

    def _buscar_opcion():
        """La opción del menú puede ser role=option, role=menuitem o un <li> con el
        texto. Devuelve el primer locator VISIBLE que matchee el código, o None."""
        for cand in (
            page.get_by_role("option", name=rx),
            page.get_by_role("menuitem", name=rx),
            page.locator("li", has_text=rx),
        ):
            with contextlib.suppress(Exception):
                el = cand.first
                if el.count() and el.is_visible():
                    return el
        return None

    def _elegir(combo) -> bool:
        """Abre `combo`, espera hasta ~4s a que aparezca la opción del código, la
        clickea y verifica el valor mostrado. Devuelve True si quedó seleccionado."""
        try:
            combo.scroll_into_view_if_needed()
            combo.click()
        except Exception:  # noqa: BLE001
            return False
        el = None
        t0 = time.time()
        while time.time() - t0 < 4:  # el menú puede tardar en renderizar (página grande)
            el = _buscar_opcion()
            if el is not None:
                break
            # Si el menú YA desplegó opciones visibles y ninguna matchea, es el combo
            # equivocado (p. ej. el paginador): salir ya en vez de agotar los 4s.
            if time.time() - t0 > 0.8:
                with contextlib.suppress(Exception):
                    if page.locator("[role=option]:visible").count() > 0:
                        break
            page.wait_for_timeout(250)
        if el is None:
            with contextlib.suppress(Exception):  # menú equivocado/vacío: cerrar
                page.keyboard.press("Escape")
            return False
        etiqueta = ""
        with contextlib.suppress(Exception):
            etiqueta = (el.inner_text() or "").strip()
        el.click()
        # VERIFICACIÓN: esperar (hasta 3s) a que el selector muestre el código elegido.
        # Si muestra OTRO código RE#### distinto, abortar ANTES de enviar (no mandar el
        # equivocado). Antes: 700ms fijos + una sola lectura.
        mostrado = ""
        t1 = time.time()
        while time.time() - t1 < 3:
            with contextlib.suppress(Exception):
                mostrado = (combo.inner_text() or "").strip()
            if mostrado and rx.search(mostrado):
                break
            page.wait_for_timeout(150)
        if mostrado and re.search(r"RE\d{3,4}", mostrado) and not rx.search(mostrado):
            _dump_modal(page, evidencias, "dbg_codigo.html")
            raise RuntimeError(
                f"¡El selector quedó en '{mostrado}', NO en '{codigo}'! Aborto ANTES de "
                "enviar para no mandar un código equivocado."
            )
        logger.info(
            f"  Código de subsanación seleccionado: {codigo} "
            f"(opción='{etiqueta or '?'}' · selector muestra='{mostrado or '?'}')"
        )
        return True

    # 1) Combobox por rol (puede haber varios: paginador, filtros de columna…).
    combos = page.get_by_role("combobox")
    try:
        n = combos.count()
    except Exception:  # noqa: BLE001
        n = 0
    for j in range(n):
        if _elegir(combos.nth(j)):
            return
        page.wait_for_timeout(150)

    # 2) Fallback: abrir el selector por su placeholder ("…seleccione una opción").
    with contextlib.suppress(Exception):
        ph = page.get_by_text(re.compile(r"seleccione una opci", re.I)).last
        if ph.count() and _elegir(ph):
            return

    # 3) Fallback: cualquier div[role=combobox] o .MuiSelect-select del pie.
    for sel in ("div[role=combobox]", ".MuiSelect-select", "[aria-haspopup=listbox]"):
        loc = page.locator(sel)
        with contextlib.suppress(Exception):
            for j in range(loc.count()):
                if _elegir(loc.nth(j)):
                    return

    _dump_modal(page, evidencias, "dbg_codigo.html")
    with contextlib.suppress(Exception):
        (evidencias / "dbg_codigo_page.html").write_text(page.content()[:250000], encoding="utf-8")
    raise RuntimeError(
        f"no pude seleccionar el código '{codigo}' de la {etapa.nombre} (no apareció la "
        "opción). "
        f"Volqué {evidencias / 'dbg_codigo.html'} y dbg_codigo_page.html para calibrar."
    )


def finalizar_factura(
    page: Page,
    factura: str,
    evidencias: Path,
    codigo: str = "RE9901",
    etapa: Etapa = ETAPA_SUBSANACION,
    sin_nota_de_ajuste: bool = False,
) -> str:
    """Cierra la subsanación: (1) elige el CÓDIGO SUBSANACIÓN (habilita el envío) y
    (2) hace clic en ENVIAR SUBSANACIÓN (arriba a la derecha); captura evidencia. El
    botón sólo se habilita cuando TODOS los ítems tienen valor + observación + soporte
    y se seleccionó el código; por eso lo elegimos primero y esperamos el enable."""
    _seleccionar_codigo(page, codigo, evidencias, etapa)
    btn = page.get_by_role("button", name=etapa.enviar)
    btn.first.wait_for(timeout=20000)
    # Esperar hasta ~40s a que se habilite (se activa al completar todos los campos).
    t0 = time.time()
    while time.time() - t0 < 40:
        with contextlib.suppress(Exception):
            if btn.first.is_enabled():
                break
        page.wait_for_timeout(1000)
    else:
        with contextlib.suppress(Exception):
            page.screenshot(path=str(evidencias / f"{factura}_no_habilita.png"), full_page=True)
        raise RuntimeError(
            f"El botón de enviar la {etapa.nombre} siguió DESHABILITADO tras elegir el código. "
            "Revisá que TODAS las glosas tengan valor + observación + soporte PDF "
            f"(re-corré con --soportes <carpeta con {factura}.pdf>) y que el código "
            "haya quedado seleccionado."
        )
    # Evidencia ANTES de enviar: muestra el CÓDIGO elegido + el botón verde. Es la
    # prueba real de qué se envió, porque AL ENVIAR el dropdown se resetea a su 1er
    # valor por defecto (RE9602) y una foto post-envío puede confundir.
    evidencias.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(Exception):
        page.screenshot(path=str(evidencias / f"{factura}_pre_envio.png"), full_page=True)
    btn.first.click()
    _confirmar_el_envio(page, factura, evidencias, sin_nota_de_ajuste)
    return _evidencia_del_envio(page, factura, evidencias, codigo)


# La ventana de confirmación del portal (06-11-2026): «¿Está seguro que desea enviar la
# respuesta de glosa?», con Sí y No.
_SI_CONFIRMAR = re.compile(r"^\s*(aceptar|confirmar|s[ií]|enviar)\s*$", re.IGNORECASE)
# Cuánto se espera esa ventana. Corrida en consola del 06-11 (HUS572027, 58 glosas): el
# robot la buscaba una sola vez, a los 1,5 s, y el aviso verde nunca salió; las dos
# facturas siguientes ya no encontraron VOLVER, que es lo que pasa con una ventana encima.
ESPERA_CONFIRMACION_S = 15.0


# 06-11-2026, HUS572027 (foto de Yesid, 14:48): con glosas AU «por subsanar por nota de
# ajuste», al pulsar ENVIAR el portal no pregunta «¿Está seguro…?»: muestra «Recuerde
# cargar la nota de ajuste para completar el envío de respuesta a la EPS», con «Cargar
# Nota de Ajuste», «Enviar sin Nota de Ajuste» y «Cancelar». Escoger es de Yesid: el
# robot solo envía sin la nota si se corre con --sin-nota-de-ajuste. Si no, cancela la
# ventana (para que la factura siguiente encuentre VOLVER) y la deja sin enviar.
_ENVIAR_SIN_NOTA = re.compile(r"enviar\s+sin\s+nota\s+de\s+ajuste", re.IGNORECASE)
_CANCELAR = re.compile(r"^\s*cancelar\s*$", re.IGNORECASE)


_MENSAJE_SIN_NOTA_POR_FACTURA = (
    "«Enviar sin Nota de Ajuste» se autoriza factura por factura (Yesid, 06-11-2026: «No "
    "debe heredarse automáticamente a otras facturas»). Corra una sola factura: en la "
    "consola, --solo HUS0000…; en la tarjeta, «Una sola factura (piloto)»."
)


def _ventana_de_la_nota_de_ajuste(page: Page, factura: str, evidencias: Path, autorizado: bool):
    """Si el portal pide la nota de ajuste, hace lo que autorizó Yesid. False si la
    ventana no está; True si se escogió «Enviar sin Nota de Ajuste». Sin autorización,
    cancela la ventana y lanza RuntimeError: la factura no se envía."""
    boton = _visible(page.get_by_role("button", name=_ENVIAR_SIN_NOTA))
    if boton is None:
        return False
    foto = evidencias / f"{factura}_pide_nota_de_ajuste.png"
    with contextlib.suppress(Exception):
        evidencias.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(foto))
    if not autorizado:
        cancelar = _visible(page.get_by_role("button", name=_CANCELAR))
        if cancelar is not None:
            with contextlib.suppress(Exception):
                cancelar.click()
        raise RuntimeError(
            "el portal pide la nota de ajuste para completar el envío («Recuerde cargar la "
            "nota de ajuste…»): se canceló esa ventana y la factura NO se envió (queda llena). "
            f"Foto: {foto}. Enviar las de tarifa sin la nota lo decide Yesid: en la consola, "
            "--sin-nota-de-ajuste; en la tarjeta, «Si el portal pide la nota de ajuste: "
            "enviar sin ella»."
        )
    boton.click()
    # Quién y cuándo, en el registro de la corrida (el trabajo de la página guarda
    # además quién lo pidió desde el motor).
    quien = os.environ.get("USERNAME") or os.environ.get("USER") or "?"
    _dato(factura)["sin_nota_de_ajuste"] = {
        "usuario": quien,
        "hora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }
    logger.info(
        f"  {factura}: el portal pidió la nota de ajuste y se escogió «Enviar sin Nota de "
        f"Ajuste», autorizado con --sin-nota-de-ajuste para esta sola factura (usuario de "
        f"Windows {quien}, {datetime.now():%d/%m/%Y %H:%M:%S}; foto: {foto.name})."
    )
    return True


def _confirmar_el_envio(
    page: Page, factura: str = "", evidencias: Path = Path("."), sin_nota_de_ajuste: bool = False
) -> bool:
    """Espera la ventana de confirmación y le da Sí. True si la encontró; si no sale
    en ESPERA_CONFIRMACION_S, sigue (hay portales que envían sin preguntar) y el aviso
    verde dice si se envió. Si el portal pide la nota de ajuste, ver
    `_ventana_de_la_nota_de_ajuste`."""
    boton = page.get_by_role("button", name=_SI_CONFIRMAR)
    t0 = time.time()
    nota_resuelta = False
    while time.time() - t0 < ESPERA_CONFIRMACION_S:
        if not nota_resuelta and _ventana_de_la_nota_de_ajuste(
            page, factura, evidencias, sin_nota_de_ajuste
        ):
            nota_resuelta = True  # un solo clic, aunque la ventana tarde en cerrarse
            page.wait_for_timeout(500)
            t0 = time.time()  # puede venir después el «¿Está seguro…?»
            continue
        el = _visible(boton)
        if el is not None:
            with contextlib.suppress(Exception):
                el.click()
                logger.info("  Confirmación del portal: Sí.")
                return True
        with contextlib.suppress(Exception):
            if page.get_by_text(_AVISO_ENVIADA).first.is_visible():
                return False  # ya salió el aviso: no había ventana
        page.wait_for_timeout(250)
    logger.info(f"  No salió ventana de confirmación en {ESPERA_CONFIRMACION_S:.0f} s.")
    return False


# El aviso verde con el que el portal confirma el envío. El 06-11-2026, con la
# HUS554729: «Respuesta de glosa enviada a mutualser».
_AVISO_ENVIADA = re.compile(
    r"respuesta de glosa enviada|subsanaci[oó]n enviada|enviada a mutual", re.I
)
ESPERA_AVISO_S = 30.0


def _evidencia_del_envio(page: Page, factura: str, evidencias: Path, codigo: str) -> str:
    """Espera el aviso verde del portal y, con el aviso a la vista, guarda el
    pantallazo (PNG) y el mismo pantallazo en PDF: es la evidencia del envío (G-30).
    Si el aviso no sale, la factura no se da por enviada."""
    aviso = page.get_by_text(_AVISO_ENVIADA)
    t0 = time.time()
    visto = False
    while time.time() - t0 < ESPERA_AVISO_S:
        with contextlib.suppress(Exception):
            if aviso.count() and aviso.first.is_visible():
                visto = True
                break
        page.wait_for_timeout(250)
    evidencias.mkdir(parents=True, exist_ok=True)
    if not visto:
        foto = evidencias / f"{factura}_sin_confirmacion.png"
        with contextlib.suppress(Exception):
            page.screenshot(path=str(foto))
        raise RuntimeError(
            "el portal no mostró «Respuesta de glosa enviada»: no se da por enviada. "
            f"Mírela en el portal. La foto de cómo quedó la pantalla está en {foto}."
        )
    png = evidencias / f"{factura}_cierre.png"
    pdf = evidencias / f"{factura}_cierre.pdf"
    page.screenshot(path=str(png))
    jpg = page.screenshot(type="jpeg", quality=90)
    momento = datetime.now().strftime("%d-%m-%Y %H:%M")
    jpg_a_pdf(
        jpg,
        pdf,
        pie=f"{factura} - respuesta de glosa enviada a MUTUAL SER - código {codigo} - {momento}",
    )
    logger.info(f"  Evidencia del envío: {pdf} (y {png.name})")
    _dato(factura)["evidencia"] = [str(pdf), str(png)]
    return f"enviada; código {codigo}; evidencia {pdf.name} (y {png.name}, {factura}_pre_envio.png)"


def _medidas_jpg(datos: bytes) -> tuple[int, int, int]:
    """Ancho, alto y número de colores de un JPEG (del marcador SOF)."""
    i = 2
    while i + 9 < len(datos):
        if datos[i] != 0xFF:
            i += 1
            continue
        marca = datos[i + 1]
        largo = int.from_bytes(datos[i + 2 : i + 4], "big")
        if 0xC0 <= marca <= 0xCF and marca not in (0xC4, 0xC8, 0xCC):
            alto = int.from_bytes(datos[i + 5 : i + 7], "big")
            ancho = int.from_bytes(datos[i + 7 : i + 9], "big")
            return ancho, alto, datos[i + 9]
        i += 2 + largo
    raise ValueError("no es un JPEG que se pueda leer")


def jpg_a_pdf(jpg: bytes, salida: Path, pie: str = "") -> Path:
    """Escribe un PDF de una hoja carta horizontal con el pantallazo y un pie de
    texto. No necesita programas aparte: el JPEG va dentro del PDF tal cual."""
    ancho, alto, colores = _medidas_jpg(jpg)
    hoja_a, hoja_h, margen, pie_h = 792.0, 612.0, 24.0, 18.0
    escala = min((hoja_a - 2 * margen) / ancho, (hoja_h - 2 * margen - pie_h) / alto)
    w, h = ancho * escala, alto * escala
    x, y = (hoja_a - w) / 2, margen + pie_h + (hoja_h - 2 * margen - pie_h - h) / 2
    texto = pie.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    contenido = (
        (
            f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {y:.2f} cm /Im0 Do Q\n"
            f"BT /F1 8 Tf {margen:.2f} {margen:.2f} Td ("
        ).encode("ascii")
        + texto.encode("cp1252", "replace")
        + b") Tj ET\n"
    )
    espacio = "/DeviceGray" if colores == 1 else "/DeviceRGB"
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {hoja_a:.0f} {hoja_h:.0f}] "
            "/Resources << /XObject << /Im0 4 0 R >> /Font << /F1 6 0 R >> >> "
            "/Contents 5 0 R >>"
        ).encode("ascii"),
        (
            f"<< /Type /XObject /Subtype /Image /Width {ancho} /Height {alto} "
            f"/ColorSpace {espacio} /BitsPerComponent 8 /Filter /DCTDecode "
            f"/Length {len(jpg)} >>\nstream\n"
        ).encode("ascii")
        + jpg
        + b"\nendstream",
        f"<< /Length {len(contenido)} >>\nstream\n".encode("ascii") + contenido + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    salida.parent.mkdir(parents=True, exist_ok=True)
    cuerpo = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posiciones = []
    for n, obj in enumerate(objetos, 1):
        posiciones.append(len(cuerpo))
        cuerpo += f"{n} 0 obj\n".encode("ascii") + obj + b"\nendobj\n"
    xref = len(cuerpo)
    cuerpo += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode("ascii")
    for pos in posiciones:
        cuerpo += f"{pos:010d} 00000 n \n".encode("ascii")
    cuerpo += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    ).encode("ascii")
    salida.write_bytes(bytes(cuerpo))
    return salida


def _resolver_soporte(soportes_dir: Path | None, factura: str) -> Path | None:
    """Ubica el PDF de soporte de la factura dentro de `soportes_dir`. Acepta
    '<factura>.pdf' (ej. HUS0000510639.pdf) o 'HUS<numero>.pdf'."""
    if soportes_dir is None:
        return None
    candidatos = [
        soportes_dir / f"{factura}.pdf",
        soportes_dir / f"{factura.upper()}.pdf",
        soportes_dir / f"HUS{normalizar_factura(factura)}.pdf",
    ]
    for c in candidatos:
        if c.is_file():
            return c
    logger.warning(
        f"  No hallé el PDF de soporte de {factura} en {soportes_dir} "
        f"(busqué {', '.join(c.name for c in candidatos)}). Sigo SIN soporte."
    )
    return None


def plan_de_respuesta(datos: dict) -> tuple[int, str, dict[str, str], str]:
    """(valor, texto único, textos por código, motivo para no tocarla).

    - Un solo texto para toda la factura (la subsanación de siempre): texto único.
    - Un texto por código de glosa (05-11-2026, la respuesta inicial con TA2901 y
      TA0201): cada glosa del portal lleva el de su código. Solo con valor aceptado 0,
      porque el portal junta los conceptos de DGH por tecnología y no hay forma segura
      de repartir un valor aceptado entre sus glosas.
    - Cualquier otra cosa: motivo, y la factura no se toca."""
    grupos = datos["grupos"]
    items = [it for g in grupos for it in g["items"]]
    valor = items[0]["aceptado"] if items else 0
    if any(it["aceptado"] != valor for it in items):
        return (
            valor,
            "",
            {},
            (
                "valores aceptados distintos entre conceptos: no hay forma segura de "
                "repartirlos entre las glosas del portal; se omite para no enviar datos "
                "equivocados."
            ),
        )
    if len(grupos) == 1:
        return valor, grupos[0]["detalle"], {}, ""
    textos = datos.get("textos_por_codigo") or {}
    conflictos = datos.get("conflictos") or []
    if conflictos:
        return (
            valor,
            "",
            {},
            (
                f"el código {', '.join(conflictos)} trae más de un texto en el Excel: no se "
                "sabe cuál va; se omite."
            ),
        )
    if not textos or any(not it["cod_glosa"] for it in items):
        return (
            valor,
            "",
            {},
            (
                f"{len(grupos)} textos distintos y no todos los conceptos traen su código de "
                "glosa: no hay cómo saber qué texto va en cada glosa; se omite."
            ),
        )
    if valor != 0:
        return (
            valor,
            "",
            {},
            (
                "un texto por código de glosa solo se carga con valor aceptado 0; esta "
                f"factura acepta {valor} por concepto. Se omite."
            ),
        )
    return valor, "", textos, ""


def _recortar(texto: str, factura: str) -> str:
    if len(texto) > 1000:
        logger.warning(
            f"  ⚠ Observación de {factura}: {len(texto)} caracteres (>1000, el máximo "
            "del modal). Se trunca a 1000."
        )
        return texto[:1000]
    return texto


def revisar_factura(page: Page, factura: str, datos: dict, evidencias: Path) -> dict:
    """La revisión previa (06-11-2026): abre la factura, la pone en edición y lee cada
    glosa SIN llenar ni enviar nada. Dice cuáles se pueden llenar, cuáles bloquea el
    portal (y su aviso, p. ej. «Glosa por subsanar por nota de ajuste»), qué códigos no
    tienen texto en el Excel y, si el Excel es el MASIVO de DGH, cuántas glosas y qué
    valor hay por código en DGH y en el portal. Lo hizo falta por la HUS572027: la
    primera corrida perdió 6 minutos para enterarse de las glosas bloqueadas."""
    _, texto_unico, textos, _ = plan_de_respuesta(datos)
    reg = {
        "factura": factura,
        "grupos": len(datos["grupos"]),
        "items": 0,
        "estado": "",
        "detalle": "",
    }
    filas: list[dict] = []
    try:
        etapa = _abrir_factura(page, factura)
        responder_items(page, etapa, 0, texto_unico, textos, evidencias, revision=filas)
    except Exception as e:  # noqa: BLE001
        reg["estado"], reg["detalle"] = "ERROR", str(e)[:300]
        return {**reg, "filas": filas}
    reg["items"] = len(filas)
    abiertas = [f for f in filas if f["estado"] == "se puede llenar"]
    bloqueadas = [f for f in filas if f["estado"] == "bloqueada"]
    sin_texto = sorted({f["codigo"] for f in abiertas if f["texto_en_excel"] == "no"})

    def por_codigo(lista: list[dict]) -> str:
        cuenta = Counter(f["codigo"] or "?" for f in lista)
        return ", ".join(f"{c} {n}" for c, n in sorted(cuenta.items())) or "—"

    partes = [
        f"{len(filas)} glosas en el portal",
        f"se pueden llenar {len(abiertas)} ({por_codigo(abiertas)})",
        f"bloqueadas {len(bloqueadas)} ({por_codigo(bloqueadas)})",
    ]
    avisos = sorted({f["aviso"] for f in bloqueadas if f["aviso"]})
    if avisos:
        partes.append("aviso del portal: " + "; ".join(avisos))
    partes.append("códigos sin texto en el Excel: " + (", ".join(sin_texto) or "ninguno"))
    # DGH contra el portal: solo si el Excel trae el valor objetado (el MASIVO de DGH,
    # o la hoja I del libro de Cartera: «ListadoConceptos.ValorObjecion»).
    dif: list[str] = []
    con_dgh = any(it.get("objetado") for it in datos["items"])
    if con_dgh:
        dgh: dict[str, list[int]] = {}
        for it in datos["items"]:
            cuenta = dgh.setdefault(it["cod_glosa"] or "?", [0, 0])
            cuenta[0] += 1
            cuenta[1] += it.get("objetado") or 0
        portal: dict[str, list[int]] = {}
        for f in filas:
            cuenta = portal.setdefault(f["codigo"] or "?", [0, 0])
            cuenta[0] += 1
            cuenta[1] += f["valor_glosado"] or 0
        # Lo que cuenta es el valor de cada código. El 06-11, con la HUS554729, el
        # portal traía 49 glosas y DGH 67 renglones por el mismo $7.883.928: DGH parte
        # en más renglones algunos conceptos. Eso se dice, pero no es una diferencia.
        dif = [
            f"{c}: DGH {dgh.get(c, [0, 0])[0]} (${dgh.get(c, [0, 0])[1]:,}) · portal "
            f"{portal.get(c, [0, 0])[0]} (${portal.get(c, [0, 0])[1]:,})".replace(",", ".")
            for c in sorted(set(dgh) | set(portal))
            if dgh.get(c, [0, 0])[1] != portal.get(c, [0, 0])[1]
        ]
        partidos = [
            f"{c} DGH {dgh[c][0]} · portal {portal[c][0]}"
            for c in sorted(set(dgh) & set(portal))
            if dgh[c][1] == portal[c][1] and dgh[c][0] != portal[c][0]
        ]
        partes.append("DGH contra el portal: " + ("; ".join(dif) if dif else "cuadran en valor"))
        if partidos:
            partes.append(
                "mismo valor en distinto número de renglones (DGH parte conceptos): "
                + "; ".join(partidos)
            )
    reg["estado"] = "REVISADA"
    reg["detalle"] = " · ".join(partes)
    valor_portal = sum(f["valor_glosado"] or 0 for f in filas)
    _dato(factura).update(
        {
            "glosas": len(filas),
            "llenables": len(abiertas),
            "bloqueadas": len(bloqueadas),
            "sin_texto": sin_texto,
            "avisos": avisos,
            "dgh_vs_portal": dif,
            "con_dgh": con_dgh,
            "hay_textos": bool(texto_unico or textos),
            "valor": valor_portal or sum(it.get("objetado") or 0 for it in datos["items"]),
            "valor_bloqueado": sum(f["valor_glosado"] or 0 for f in bloqueadas),
        }
    )
    return {**reg, "filas": filas}


def procesar_factura(
    page: Page,
    factura: str,
    datos: dict,
    evidencias: Path,
    max_items: int = 0,
    finalizar: bool = False,
    lento: bool = False,
    soportes_dir: Path | None = None,
    codigo: str = "RE9901",
    solo_finalizar: bool = False,
    sin_nota_de_ajuste: bool = False,
) -> dict:
    grupos = datos["grupos"]
    items = [it for g in grupos for it in g["items"]]
    reg = {
        "factura": factura,
        "grupos": len(grupos),
        "items": len(items),
        "estado": "",
        "detalle": "",
    }
    valor, texto_unico, textos, motivo = plan_de_respuesta(datos)
    # GUARDA: sin un plan seguro (un texto, o uno por código con valor 0) la factura no
    # se toca: no enviar datos equivocados, y seguir con la siguiente.
    if motivo and not solo_finalizar:
        reg["estado"] = "ERROR"
        reg["detalle"] = motivo
        return reg
    texto_unico = _recortar(texto_unico, factura) if texto_unico else ""
    textos = {c: _recortar(t, factura) for c, t in textos.items()}
    _dato(factura)["valor"] = sum(it.get("objetado") or 0 for it in items)
    soporte = _resolver_soporte(soportes_dir, factura)
    if soportes_dir is not None and soporte is None and not solo_finalizar:
        # Se pidió subir los PDF y el de esta factura no está: no se toca, para no
        # dejarla con el texto puesto y sin soporte, que el portal no deja enviar.
        reg["estado"] = "ERROR"
        reg["detalle"] = (
            f"no está el PDF de soporte en {soportes_dir} (debe llamarse {factura}.pdf); "
            "no se tocó la factura"
        )
        return reg
    try:
        etapa = _abrir_factura(page, factura)
        if solo_finalizar:
            # La factura YA fue llenada en una corrida previa (el draft persiste). Sólo
            # se pone en edición (para que aparezca el selector de código) y se cierra:
            # elegir CÓDIGO + ENVIAR. Evita re-llenar y re-subir soportes.
            page.get_by_role("button", name=etapa.activar, exact=True).click()
            page.wait_for_timeout(2500)
            det = finalizar_factura(
                page,
                factura,
                evidencias,
                codigo=codigo,
                etapa=etapa,
                sin_nota_de_ajuste=sin_nota_de_ajuste,
            )
            reg["estado"] = "OK"
            reg["detalle"] = f"{etapa.nombre}; solo-finalizar; {det}"
            _evidencia_al_motor(factura)
            return reg
        _ULTIMO_LLENADO.clear()
        hechos, por_codigo = responder_items(
            page,
            etapa,
            valor,
            texto_unico,
            textos,
            evidencias,
            max_items=max_items,
            lento=lento,
            soporte=soporte,
        )
        _guardar_llenado(factura, hechos)
        resumen = ", ".join(f"{c}: {n}" for c, n in sorted(por_codigo.items()))
        llenado = f"{etapa.nombre}; {hechos} glosas" + (f" ({resumen})" if resumen else "")
        if finalizar:
            det = finalizar_factura(
                page,
                factura,
                evidencias,
                codigo=codigo,
                etapa=etapa,
                sin_nota_de_ajuste=sin_nota_de_ajuste,
            )
            reg["estado"] = "OK"
            reg["detalle"] = f"{llenado}; {det}"
            _evidencia_al_motor(factura)
        else:
            reg["estado"] = "LLENADO_SIN_ENVIAR"
            reg["detalle"] = (
                f"{llenado} llenadas"
                + ("" if soporte is not None else ", SIN los PDF de soporte")
                + "; revise en el portal y ciérrela (en la tarjeta: «ENVIAR al terminar»)"
            )
    except Exception as e:
        reg["estado"] = "ERROR"
        reg["detalle"] = str(e)[:300]
        if _ULTIMO_LLENADO:
            _guardar_llenado(factura, _dato(factura).get("llenadas", 0))
        # Evidencia del estado en que quedó la pantalla (clave en corridas masivas).
        with contextlib.suppress(Exception):
            evidencias.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(evidencias / f"{factura}_error.png"), full_page=True)
        with contextlib.suppress(Exception):
            (evidencias / f"{factura}_error.html").write_text(
                page.content()[:400000], encoding="utf-8"
            )
    return reg


# ─── El resultado para el motor (06-11-2026) ────────────────────────────────
# Yesid, 06-11-2026: el sistema debe distinguir «Preparado, En revisión, Pendiente
# de autorización, En ejecución, Enviado, Enviado parcialmente, Bloqueado por el
# portal, Error, Pendiente de comprobación», y «No declares enviada una factura sin
# evidencia verificable». Al final de cada corrida el robot le dice al motor el
# estado de cada factura y lo que encontró, en la estructura común del buzón
# (`informar_al_motor`). El motor lo guarda en `app/services/envios_factura.py`.
# Nada de esto envía ni decide nada: solo cuenta lo que pasó.

ENTIDAD = "MUTUAL SER EPS"
MARCA_RESULTADO = "RESULTADO_BOT "
ESTADOS_ENVIO = (
    "PREPARADA",
    "EN_REVISION",
    "PENDIENTE_DE_AUTORIZACION",
    "EN_EJECUCION",
    "ENVIADA",
    "ENVIADA_PARCIALMENTE",
    "BLOQUEADA_POR_EL_PORTAL",
    "ERROR",
    "PENDIENTE_DE_COMPROBACION",
)
# Lo que pasó en cada factura de la corrida (lo llenan las funciones de arriba).
_DATOS: dict[str, dict] = {}
# Lo que dejó el último llenado (responder_items no sabe de qué factura es).
_ULTIMO_LLENADO: dict = {}


def _dato(factura: str) -> dict:
    return _DATOS.setdefault(factura, {})


def _guardar_llenado(factura: str, llenadas: int) -> None:
    """Lo que dejó `responder_items` (las glosas que el portal no dejó llenar),
    en el dato de la factura."""
    saltadas = int(_ULTIMO_LLENADO.get("saltadas") or 0)
    _dato(factura).update(
        {
            "llenadas": llenadas,
            "saltadas": saltadas,
            "bloqueadas": saltadas,
            "glosas": llenadas + saltadas,
            "avisos": list(_ULTIMO_LLENADO.get("avisos") or []),
        }
    )


def _evidencia_al_motor(factura: str) -> None:
    """Sube al motor el PDF del aviso, si se guardó y si el robot corre desde la
    página. La del PC queda siempre."""
    evidencia = _dato(factura).get("evidencia") or []
    if evidencia:
        _dato(factura)["evidencia_en_el_motor"] = subir_evidencia(factura, Path(evidencia[0]))


# Las reglas del robot para el buzón: (título, tipo, quién la arregla, gravedad, qué hacer).
REGLAS_ROBOT = {
    "GLOSAS_BLOQUEADAS": (
        "Glosas que el portal no deja contestar",
        "PORTAL",
        "HUMANA",
        "MEDIA",
        "Son de autorización (AU) y el portal las deja «por subsanar por nota de ajuste»: la "
        "nota la hace facturación, o se autoriza enviar sin ella, factura por factura.",
    ),
    "CODIGOS_SIN_TEXTO": (
        "Códigos de glosa sin texto de respuesta",
        "DOCUMENTAL",
        "HUMANA",
        "ALTA",
        "Prepare el texto de esos códigos en el Excel de las respuestas: el robot no "
        "contesta una glosa sin su texto ni le pone el de otro código.",
    ),
    "DGH_DISTINTO_DEL_PORTAL": (
        "DGH y el portal no tienen las mismas glosas",
        "ARITMETICA",
        "ARCHIVO",
        "ALTA",
        "Cartera registra en DGH las glosas que faltan, o se decide dejarlo así. El motor no "
        "cambia ninguna cifra.",
    ),
    "PIDE_NOTA_DE_AJUSTE": (
        "El portal pide la nota de ajuste para enviar",
        "PORTAL",
        "HUMANA",
        "ALTA",
        "Decida, factura por factura, si se envía sin la nota o se espera la de facturación.",
    ),
    "SIN_CONFIRMACION_DEL_PORTAL": (
        "Envíos sin el aviso del portal",
        "PORTAL",
        "HUMANA",
        "ALTA",
        "Mire la factura en Zona Ser: si quedó enviada, guarde la foto del aviso. No se da por "
        "enviada sin evidencia.",
    ),
    "FACTURA_NO_ENCONTRADA": (
        "Facturas que no están en la lista de pendientes del portal",
        "PORTAL",
        "HUMANA",
        "MEDIA",
        "Puede que ya se haya enviado o que no esté pendiente: compruébelo en Zona Ser.",
    ),
    "PORTAL_BLOQUEA_AL_ROBOT": (
        "El cortafuegos de MUTUAL bloqueó al robot",
        "PORTAL",
        "HUMANA",
        "ALTA",
        "Abra un Chrome limpio con tools\\ABRIR_CHROME_ZONASER.cmd, entre por el menú y vuelva a "
        "correr la factura.",
    ),
    "CHROME_FUERA_DE_LA_LISTA": (
        "El Chrome del robot no estaba en la lista de facturas",
        "PORTAL",
        "HUMANA",
        "MEDIA",
        "Entre por el menú a «Consultar cuentas médicas glosadas» en el Chrome del robot y "
        "vuelva a correr la factura. No se recarga la página: el cortafuegos lo bloquea.",
    ),
    "SIN_PDF_DE_SOPORTE": (
        "Falta el PDF de soporte de la factura",
        "DOCUMENTAL",
        "HUMANA",
        "ALTA",
        "Deje en la carpeta de soportes el PDF con el número de la factura "
        "(HUS0000…pdf) y vuelva a correrla.",
    ),
    "ENVIO_NO_SE_HABILITA": (
        "El portal no habilitó el botón de enviar",
        "PORTAL",
        "HUMANA",
        "ALTA",
        "Al portal le falta algo de alguna glosa (casi siempre el PDF de soporte) o el "
        "código: mírela en Zona Ser y vuelva a correrla con la carpeta de soportes.",
    ),
    "EXCEL_NO_SIRVE_PARA_LA_FACTURA": (
        "El Excel de los textos no sirve para contestar la factura con seguridad",
        "DOCUMENTAL",
        "ARCHIVO",
        "ALTA",
        "Corrija el Excel de las respuestas (un texto por código, valor aceptado 0 o un solo "
        "texto para toda la factura) y vuelva a correrla. El robot no adivina.",
    ),
    "ERROR_DEL_ROBOT": (
        "El robot de MUTUAL falló en una factura",
        "MOTOR",
        "CODIGO",
        "ALTA",
        "Hay que revisar el robot con el registro de la corrida y la foto del error.",
    ),
}

# Lo que dice el robot cuando una factura no termina, y lo que eso quiere decir:
# (lo que se busca en lo que dijo, el estado, la regla del buzón, la explicación).
_DESENLACES = (
    (
        "pide la nota de ajuste",
        "PENDIENTE_DE_AUTORIZACION",
        "PIDE_NOTA_DE_AJUSTE",
        "El portal pide la nota de ajuste: falta decidir si se envía sin ella (esa "
        "autorización es por factura).",
    ),
    (
        "no se da por enviada",
        "PENDIENTE_DE_COMPROBACION",
        "SIN_CONFIRMACION_DEL_PORTAL",
        "Se pulsó ENVIAR y el portal no mostró el aviso: hay que mirarla en Zona Ser.",
    ),
    (
        "no deja llenar ninguna glosa",
        "BLOQUEADA_POR_EL_PORTAL",
        "GLOSAS_BLOQUEADAS",
        "El portal no deja llenar ninguna de sus glosas.",
    ),
    (
        "20000051",
        "BLOQUEADA_POR_EL_PORTAL",
        "PORTAL_BLOQUEA_AL_ROBOT",
        "El cortafuegos de MUTUAL bloqueó al robot (su página de error).",
    ),
    (
        "en la lista de facturas del portal",
        "PENDIENTE_DE_COMPROBACION",
        "FACTURA_NO_ENCONTRADA",
        "No está en la lista de pendientes del portal: puede que ya se haya enviado.",
    ),
    (
        "no está en la lista de facturas ni en una factura",
        "ERROR",
        "CHROME_FUERA_DE_LA_LISTA",
        "El Chrome no estaba en la lista de facturas: entre por el menú y vuelva a correrla.",
    ),
    (
        "no trae texto para ese código",
        "EN_REVISION",
        "CODIGOS_SIN_TEXTO",
        "Al Excel le falta el texto de un código de glosa de esta factura: no se envió.",
    ),
    (
        "no está el pdf de soporte",
        "ERROR",
        "SIN_PDF_DE_SOPORTE",
        "Falta el PDF de soporte de la factura: no se tocó.",
    ),
    (
        "siguió deshabilitado",
        "ERROR",
        "ENVIO_NO_SE_HABILITA",
        "El portal no habilitó el botón de enviar: falta algo de alguna glosa.",
    ),
    (
        "se omite",
        "ERROR",
        "EXCEL_NO_SIRVE_PARA_LA_FACTURA",
        "El Excel de los textos no sirve para contestarla con seguridad: no se tocó.",
    ),
)
# Las reglas de cada momento de la corrida: solo se dan por revisadas en una factura
# si la corrida de esa factura llegó a ese momento (así el buzón no da por verificado
# lo que no se volvió a mirar).
_AL_ABRIR = (
    "FACTURA_NO_ENCONTRADA",
    "PORTAL_BLOQUEA_AL_ROBOT",
    "CHROME_FUERA_DE_LA_LISTA",
    "ERROR_DEL_ROBOT",
)
_ANTES_DE_LLENAR = ("SIN_PDF_DE_SOPORTE", "EXCEL_NO_SIRVE_PARA_LA_FACTURA")
_AL_ENVIAR = ("PIDE_NOTA_DE_AJUSTE", "SIN_CONFIRMACION_DEL_PORTAL", "ENVIO_NO_SE_HABILITA")


def estado_envio(estado_robot: str, detalle: str, dato: dict) -> tuple[str, str, str | None]:
    """De lo que pasó a uno de los 9 estados: (estado, explicación corta, la regla del
    buzón que lo explica, si la hay)."""
    if estado_robot == "OK":
        if dato.get("saltadas"):
            return (
                "ENVIADA_PARCIALMENTE",
                f"Enviada con el aviso del portal; {dato['saltadas']} glosa(s) quedaron sin "
                "contestar porque el portal no las deja llenar.",
                None,
            )
        return "ENVIADA", "Enviada con el aviso del portal y su evidencia.", None
    if estado_robot == "LLENADO_SIN_ENVIAR":
        return (
            "PREPARADA",
            "Llena en el portal, sin enviar: falta la autorización para enviarla.",
            None,
        )
    if estado_robot == "REVISADA":
        if dato.get("glosas") and dato.get("bloqueadas") == dato.get("glosas"):
            return (
                "BLOQUEADA_POR_EL_PORTAL",
                "El portal no deja llenar ninguna de sus glosas.",
                None,
            )
        if not dato.get("hay_textos"):
            return (
                "EN_REVISION",
                f"Revisada: {dato.get('llenables', 0)} glosa(s) se pueden contestar y "
                f"{dato.get('bloqueadas', 0)} están bloqueadas. Faltan los textos para enviar.",
                None,
            )
        if dato.get("sin_texto"):
            return (
                "EN_REVISION",
                "Faltan los textos de: " + ", ".join(dato["sin_texto"]) + ".",
                None,
            )
        return (
            "PENDIENTE_DE_AUTORIZACION",
            "Revisada y lista: falta su autorización para enviarla.",
            None,
        )
    d = (detalle or "").lower()
    for clave, estado, regla, explicacion in _DESENLACES:
        if clave in d:
            return estado, explicacion, regla
    return "ERROR", (detalle or "")[:300] or "El robot no terminó esta factura.", "ERROR_DEL_ROBOT"


def _reglas_revisadas(modo: str, estado_robot: str, regla: str | None, dato: dict) -> list[str]:
    """Las reglas que de verdad se miraron en esta factura, según hasta dónde llegó."""
    reglas = list(_AL_ABRIR)
    leyo_glosas = estado_robot in ("REVISADA", "OK", "LLENADO_SIN_ENVIAR") or "llenadas" in dato
    if leyo_glosas and modo != "cerrar":
        reglas.append("GLOSAS_BLOQUEADAS")
    if modo == "revisar":
        if estado_robot == "REVISADA" and dato.get("hay_textos"):
            reglas.append("CODIGOS_SIN_TEXTO")
        if estado_robot == "REVISADA" and dato.get("con_dgh"):
            reglas.append("DGH_DISTINTO_DEL_PORTAL")
    elif modo in ("llenar", "enviar"):
        reglas += list(_ANTES_DE_LLENAR)
        if "llenadas" in dato:
            reglas.append("CODIGOS_SIN_TEXTO")
    if modo in ("enviar", "cerrar") and (estado_robot == "OK" or regla in _AL_ENVIAR):
        reglas += list(_AL_ENVIAR)
    if regla and regla not in reglas:
        reglas.append(regla)
    return reglas


def resultado_para_el_motor(resultados: list[dict], modo: str) -> dict:
    """Lo que lee el motor: el estado de cada factura, las reglas que se miraron en
    ella y los hallazgos, en la estructura común del buzón (regla, título, quién la
    arregla, gravedad, qué hacer y cada caso con su factura y su evidencia).

    `modo`: revisar, llenar, enviar o cerrar (--solo-finalizar)."""
    facturas = []
    casos: dict[str, list[dict]] = {}

    def caso(regla: str, fac: str, detalle: str, evidencia: str, valor: float = 0) -> None:
        casos.setdefault(regla, []).append(
            {"factura": fac, "detalle": detalle[:300], "evidencia": evidencia, "valor": valor}
        )

    for r in resultados:
        fac = r["factura"]
        dato = _DATOS.get(fac, {})
        estado, explicacion, regla = estado_envio(r.get("estado", ""), r.get("detalle", ""), dato)
        evidencia = dato.get("evidencia") or []
        bloqueadas = dato.get("bloqueadas", dato.get("saltadas", 0))
        facturas.append(
            {
                "factura": fac,
                "estado": estado,
                "estado_robot": r.get("estado", ""),
                "explicacion": explicacion,
                "detalle": (r.get("detalle") or "")[:600],
                "glosas": dato.get("glosas") or r.get("items") or 0,
                "llenadas": dato.get("llenadas", 0),
                "bloqueadas": bloqueadas,
                "valor": dato.get("valor", 0),
                "evidencia": evidencia,
                "evidencia_en_el_motor": bool(dato.get("evidencia_en_el_motor")),
                "sin_nota_de_ajuste": dato.get("sin_nota_de_ajuste"),
                "regla": regla,
                "reglas": _reglas_revisadas(modo, r.get("estado", ""), regla, dato),
            }
        )
        prueba = Path(evidencia[0]).name if evidencia else f"Zona Ser, factura {fac}"
        if bloqueadas and regla != "GLOSAS_BLOQUEADAS":
            avisos = "; ".join(dato.get("avisos") or [])
            caso(
                "GLOSAS_BLOQUEADAS",
                fac,
                f"{bloqueadas} glosa(s) bloqueada(s)" + (f": {avisos}" if avisos else "."),
                prueba,
                dato.get("valor_bloqueado", 0),
            )
        if dato.get("hay_textos") and dato.get("sin_texto"):
            caso("CODIGOS_SIN_TEXTO", fac, "Sin texto: " + ", ".join(dato["sin_texto"]), prueba)
        if dato.get("dgh_vs_portal"):
            caso("DGH_DISTINTO_DEL_PORTAL", fac, "; ".join(dato["dgh_vs_portal"]), prueba)
        if regla:
            caso(regla, fac, r.get("detalle") or explicacion, prueba, dato.get("valor", 0))
    incidencias = []
    for regla, ocurrencias in casos.items():
        titulo, tipo, categoria, gravedad, recomendacion = REGLAS_ROBOT[regla]
        incidencias.append(
            {
                "regla": regla,
                "titulo": titulo,
                "tipo": tipo,
                "categoria": categoria,
                "gravedad": gravedad,
                "recomendacion": recomendacion,
                "ocurrencias": [{"entidad": ENTIDAD, "consecutivo": "", **o} for o in ocurrencias],
            }
        )
    return {
        "bot": "mutual-responder",
        "version": 1,
        "entidad": ENTIDAD,
        "modo": modo,
        "facturas": facturas,
        "incidencias": incidencias,
    }


def _motor_y_llave() -> tuple[str, str]:
    """La dirección del motor y la llave del agente: el agente se las pasa al robot
    (`agente_bots_hus._entorno`). Desde la consola no las hay."""
    url = (os.environ.get("MOTOR_URL") or os.environ.get("MOTOR_GLOSAS_URL") or "").rstrip("/")
    return url, os.environ.get("AGENTE_LOTES_TOKEN") or ""


def libro_del_motor(proceso: int, destino: Path) -> Path:
    """Baja del motor el libro de Cartera que se subió en «Subir Excel» (proceso N)."""
    url, llave = _motor_y_llave()
    if not url or not llave:
        raise RuntimeError(
            "para usar --proceso el robot tiene que correr desde la página del motor (el "
            "agente le da la dirección y la llave). Desde la consola, use --excel."
        )
    peticion = urllib.request.Request(
        f"{url}/entrada-unica/agente/procesos/{int(proceso)}/libro",
        headers={"X-Agente-Token": llave},
    )
    with urllib.request.urlopen(peticion, timeout=120) as r:
        datos = r.read()
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"libro_del_proceso_{int(proceso)}.xlsx"
    ruta.write_bytes(datos)
    logger.info(f"Libro del proceso {proceso} bajado del motor: {ruta} ({len(datos):,} bytes)")
    return ruta


def informar_al_motor(resultado: dict) -> bool:
    """Le dice al motor cómo quedó cada factura (la estructura de
    `resultado_para_el_motor`). Va directo al motor, porque el registro que el
    agente devuelve es solo la cola de lo que dijo el robot (18.000 caracteres) y
    con muchas facturas no cabe. Además deja la línea `RESULTADO_BOT …` en el
    registro, por si la llamada no llegó. Desde la consola no hace nada."""
    url, llave = _motor_y_llave()
    if not url or not llave:
        return False
    cuerpo = json.dumps(resultado, ensure_ascii=False)
    peticion = urllib.request.Request(
        f"{url}/entrada-unica/agente/resultados",
        data=cuerpo.encode("utf-8"),
        method="POST",
        headers={"X-Agente-Token": llave, "Content-Type": "application/json"},
    )
    ok = False
    try:
        with urllib.request.urlopen(peticion, timeout=60) as r:
            ok = 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001 — queda la línea del registro
        logger.warning(f"No pude avisarle al motor cómo quedó cada factura ({type(e).__name__}).")
    if ok:
        logger.info(f"El motor ya sabe cómo quedó cada factura ({len(resultado['facturas'])}).")
    print(MARCA_RESULTADO + cuerpo, flush=True)
    return ok


def subir_evidencia(factura: str, pdf: Path) -> bool:
    """Sube al motor el PDF del aviso del portal, para que la evidencia quede también
    allá (no solo en el PC). Si no se puede, queda la del PC y se dice."""
    url, llave = _motor_y_llave()
    if not url or not llave or not pdf.is_file():
        return False
    frontera = uuid.uuid4().hex
    cuerpo = (
        (
            f'--{frontera}\r\nContent-Disposition: form-data; name="factura"\r\n\r\n{factura}\r\n'
            f'--{frontera}\r\nContent-Disposition: form-data; name="archivo"; filename="{pdf.name}"\r\n'
            "Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8")
        + pdf.read_bytes()
        + f"\r\n--{frontera}--\r\n".encode("utf-8")
    )
    peticion = urllib.request.Request(
        f"{url}/entrada-unica/agente/evidencias",
        data=cuerpo,
        method="POST",
        headers={
            "X-Agente-Token": llave,
            "Content-Type": f"multipart/form-data; boundary={frontera}",
        },
    )
    try:
        with urllib.request.urlopen(peticion, timeout=60) as r:
            ok = 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001 — la del PC queda; se dice y se sigue
        logger.warning(
            f"  No se pudo subir la evidencia al motor ({type(e).__name__}): queda en {pdf}."
        )
        return False
    if ok:
        logger.info(f"  Evidencia subida al motor: {pdf.name}")
    return ok


# ─── CLI / main ──────────────────────────────────────────────────────────────


def ruta_del_reporte(ruta: Path) -> Path:
    """Si en «Dónde guardar el reporte» ponen una carpeta, el CSV va adentro."""
    ruta = Path(ruta)
    return ruta / "reporte_mutualser.csv" if ruta.is_dir() else ruta


def lineas_finales_de_error(resultados: list[dict]) -> list[str]:
    """El motivo de cada factura en ERROR, para el final del registro: la tarjeta
    de la pantalla de Bots muestra solo la última línea, y «ERROR: 1» no dice
    nada (05-11-2026, primer piloto)."""
    return [f"{r['factura']}: {r['detalle']}" for r in resultados if r["estado"] == "ERROR"]


def _seleccionar_facturas(por_factura: dict, args) -> dict:
    """Las facturas pedidas, escritas con o sin los ceros: el Excel trae
    HUS0000555612 y el portal muestra HUS555612 (05-11-2026, corrida #17)."""
    if args.solo:
        pedidas = [args.solo]
    elif args.facturas:
        pedidas = args.facturas.split(",")
    elif args.lista:
        pedidas = Path(args.lista).read_text(encoding="utf-8").splitlines()
    else:  # --todas
        return por_factura
    objetivo = {normalizar_factura(f) for f in pedidas if f.strip()}
    return {f: d for f, d in por_factura.items() if normalizar_factura(f) in objetivo}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Respuesta a glosas en el portal MUTUAL SER (Zona Ser).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--excel",
        type=Path,
        help=(
            "Excel de respuestas: el MASIVO de DGH (masivo_tramites_dgh.py) o el de "
            "extraer_respuestas_glosa_mutualser.py."
        ),
    )
    parser.add_argument(
        "--proceso",
        type=int,
        default=None,
        help=(
            "En vez de --excel, el libro de Cartera que se subió en «Subir Excel» (el número "
            "del proceso): el robot lo baja del motor. Solo con --revisar: ese libro no trae "
            "los textos de las respuestas. Lo llena la página; desde la consola, use --excel."
        ),
    )
    grupo = parser.add_mutually_exclusive_group(required=False)
    grupo.add_argument("--solo", type=str, help="Procesar SOLO esta factura (piloto).")
    grupo.add_argument("--facturas", type=str, help="Lista separada por coma.")
    grupo.add_argument("--lista", type=Path, help="TXT con una factura por línea.")
    grupo.add_argument("--todas", action="store_true", help="Todas las facturas del Excel.")
    parser.add_argument(
        "--explorar",
        action="store_true",
        help="Volcar el DOM del módulo para calibrar (no responde).",
    )
    parser.add_argument(
        "--storage-state",
        type=str,
        default=STORAGE_STATE_DEFAULT,
        help="JSON de sesión (evita el captcha).",
    )
    parser.add_argument(
        "--evidencias",
        type=Path,
        default=carpeta_de_evidencias(),
        help="Carpeta del pantallazo y el PDF de cada envío (y de los volcados). Por "
        "defecto, D:\\USUARIO CARTERA\\Documents\\MUTUAL SER <dd-mm-aaaa>\\EVIDENCIA.",
    )
    parser.add_argument(
        "--con-cabeza",
        action="store_true",
        help="Browser visible (necesario para resolver el captcha).",
    )
    parser.add_argument(
        "--cdp",
        type=str,
        default=None,
        help=(
            "Conectar a un Chrome REAL ya abierto (ej. http://localhost:9222) donde "
            "vos iniciaste sesión a mano. Evita que el reCAPTCHA detecte automatización."
        ),
    )
    parser.add_argument(
        "--canal",
        type=str,
        default=None,
        help="Canal del browser en modo lanzado (ej. 'chrome' o 'msedge').",
    )
    parser.add_argument("--lento", action="store_true", help="slow_mo 300ms (debug visual).")
    parser.add_argument(
        "--max-items",
        type=int,
        default=0,
        help="Llenar como mucho N ítems por factura (piloto). 0 = todos.",
    )
    parser.add_argument(
        "--soportes",
        type=Path,
        default=None,
        help=(
            "Carpeta con los PDF de soporte por factura (ej. HUS0000510639.pdf). Si se "
            "pasa, el bot sube ese PDF en el SOPORTE de cada ítem (suele ser obligatorio "
            "para que se habilite el botón de enviar)."
        ),
    )
    parser.add_argument(
        "--codigo",
        type=str,
        default="RE9901",
        help=(
            "Código a elegir antes de enviar: el CÓDIGO RESPUESTA DE GLOSA GENERAL en la "
            "respuesta inicial o el CÓDIGO SUBSANACIÓN en la subsanación (habilita el "
            "botón de enviar). Por defecto 'RE9901'. Se busca por el texto de la opción."
        ),
    )
    parser.add_argument(
        "--finalizar",
        action="store_true",
        help=(
            "Elegir el código y hacer click en ENVIAR RESPUESTA DE GLOSA (o ENVIAR "
            "SUBSANACIÓN) al terminar. SIN este flag el bot SOLO llena y NO envía."
        ),
    )
    parser.add_argument(
        "--revisar",
        action="store_true",
        help=(
            "Solo revisar: abre cada factura y lee sus glosas SIN llenar ni enviar nada. "
            "Dice cuáles se pueden llenar, cuáles bloquea el portal (p. ej. «por subsanar "
            "por nota de ajuste»), qué códigos no tienen texto en el Excel y, con el MASIVO "
            "de DGH, si DGH y el portal cuadran. Deja el detalle en revision_mutualser.csv."
        ),
    )
    parser.add_argument(
        "--sin-nota-de-ajuste",
        action="store_true",
        help=(
            "Si al ENVIAR el portal pide la nota de ajuste (glosas AU «por subsanar por nota "
            "de ajuste»), escoger «Enviar sin Nota de Ajuste». Lo decide Yesid (06-11-2026), "
            "factura por factura: va solo con --solo. Sin esto, el robot cancela esa ventana "
            "y la factura queda sin enviar."
        ),
    )
    parser.add_argument(
        "--solo-finalizar",
        action="store_true",
        help=(
            "NO llena nada: asume que la factura YA está llena (draft) y sólo elige el "
            "código y ENVÍA. Útil si un intento anterior llenó todo pero "
            "falló en el paso del código (evita re-llenar y re-subir soportes)."
        ),
    )
    parser.add_argument(
        "--reporte", type=Path, default=Path("reporte_mutualser.csv"), help="CSV de salida."
    )
    parser.add_argument("--log", type=Path, default=None, help="Archivo de log adicional.")
    args = parser.parse_args()

    setup_logging(args.log)
    if not args.cdp and not args.con_cabeza:
        logger.error(_MENSAJE_SIN_CDP)
        return 2
    if args.sin_nota_de_ajuste and not args.solo:
        # Yesid, 06-11-2026: «No debe heredarse automáticamente a otras facturas».
        logger.error(_MENSAJE_SIN_NOTA_POR_FACTURA)
        return 2
    _exigir_playwright()
    # En modo --cdp el login lo hace el usuario en su Chrome: no hacen falta credenciales.
    user, password = ("", "") if args.cdp else cargar_credenciales()

    if not args.explorar and not (args.excel or args.proceso):
        parser.error("indicá --excel (o usá --explorar para calibrar el portal).")
    if args.proceso and not args.revisar:
        parser.error(
            "--proceso es solo para la revisión previa (--revisar): el libro de Cartera no "
            "trae los textos. Para llenar o enviar, use --excel con el Excel de los textos."
        )
    if not args.explorar and not (args.solo or args.facturas or args.lista or args.todas):
        parser.error("elegí qué facturas procesar: --solo / --facturas / --lista / --todas.")
    if args.finalizar and args.max_items:
        logger.warning(
            "--finalizar con --max-items: si quedan glosas sin llenar, el botón de "
            "enviar no se habilita y la factura terminará en ERROR (tras ~40s)."
        )

    with sync_playwright() as p:
        browser, ctx, page, es_cdp = abrir_sesion(p, args, user, password)
        try:
            if args.explorar:
                if es_cdp:
                    logger.info(
                        "Modo CDP: vuelco la pestaña ACTUAL de tu Chrome "
                        "(abrí la factura en modo subsanación para capturar esos botones)."
                    )
                explorar(page, args.evidencias)
                return 0

            _DATOS.clear()
            if args.proceso:
                try:
                    args.excel = libro_del_motor(args.proceso, args.evidencias)
                except Exception as e:  # noqa: BLE001 — se dice por qué y se para
                    logger.error(
                        f"No pude bajar del motor el libro del proceso {args.proceso}: {e}"
                    )
                    return 2
            por_factura = leer_excel_respuestas(args.excel, para_revisar=args.revisar)
            seleccion = _seleccionar_facturas(por_factura, args)
            if not seleccion:
                logger.warning(
                    "No hay facturas que coincidan con la selección. El Excel trae: "
                    + ", ".join(sorted(por_factura)[:30])
                )
                return 0
            logger.info(f"Facturas a procesar: {len(seleccion)}")
            if args.soportes is None and not args.solo_finalizar:
                logger.warning(
                    "Sin «Carpeta con los PDF de soporte»: el robot pone el valor y el "
                    "texto, pero NO sube los PDF, y el portal no deja enviar sin ellos."
                )

            args.reporte = ruta_del_reporte(args.reporte)
            args.reporte.parent.mkdir(parents=True, exist_ok=True)
            f_rep = args.reporte.open("w", newline="", encoding="utf-8-sig")
            w_rep = csv.DictWriter(
                f_rep, fieldnames=["factura", "grupos", "items", "estado", "detalle"]
            )
            w_rep.writeheader()
            f_rev = w_rev = None
            if args.revisar:
                if args.finalizar:
                    logger.warning("--revisar no llena ni envía: se ignora --finalizar.")
                ruta_rev = args.reporte.with_name("revision_mutualser.csv")
                f_rev = ruta_rev.open("w", newline="", encoding="utf-8-sig")
                w_rev = csv.DictWriter(
                    f_rev,
                    fieldnames=[
                        "factura",
                        "glosa",
                        "codigo",
                        "tecnologia",
                        "valor_glosado",
                        "estado",
                        "aviso",
                        "texto_en_excel",
                    ],
                )
                w_rev.writeheader()
                logger.info(f"Revisión previa: no se llena ni se envía nada. Detalle en {ruta_rev}")
            resultados: list[dict] = []
            t0 = time.time()
            try:
                for i, (factura, datos) in enumerate(seleccion.items(), start=1):
                    n_items = sum(len(g["items"]) for g in datos["grupos"])
                    logger.info(
                        f"[{i}/{len(seleccion)}] {factura} — {len(datos['grupos'])} grupo(s), {n_items} ítems"
                    )
                    if args.revisar:
                        revisada = revisar_factura(page, factura, datos, args.evidencias)
                        for fila in revisada.pop("filas"):
                            w_rev.writerow({"factura": factura, **fila})
                        f_rev.flush()
                        resultados.append(revisada)
                        w_rep.writerow(revisada)
                        f_rep.flush()
                        logger.info(f"    → {revisada['estado']}: {revisada['detalle']}")
                        continue
                    reg = procesar_factura(
                        page,
                        factura,
                        datos,
                        args.evidencias,
                        max_items=args.max_items,
                        finalizar=args.finalizar,
                        lento=args.lento,
                        soportes_dir=args.soportes,
                        codigo=args.codigo,
                        solo_finalizar=args.solo_finalizar,
                        sin_nota_de_ajuste=args.sin_nota_de_ajuste,
                    )
                    resultados.append(reg)
                    w_rep.writerow(reg)
                    f_rep.flush()  # filas chicas: no perder la auditoría si algo corta
                    logger.info(f"    → {reg['estado']}: {reg['detalle']}")
                    if page.is_closed():
                        logger.error(
                            "La pestaña/Chrome se cerró: corto el lote acá (lo hecho "
                            "hasta ahora quedó en el reporte)."
                        )
                        break
            finally:
                f_rep.close()
                if f_rev is not None:
                    f_rev.close()

            dur = (time.time() - t0) / 60
            logger.info(f"\nReporte: {args.reporte} | {len(resultados)} facturas en {dur:.1f} min")
            for estado, n in Counter(r["estado"] for r in resultados).items():
                logger.info(f"  {estado}: {n}")
            if any(r["estado"] == "LLENADO_SIN_ENVIAR" for r in resultados):
                logger.warning(
                    "Se LLENARON los campos pero NO se envió. Revise en el portal y, si "
                    "está bien, ciérrela: en la tarjeta, «ENVIAR al terminar» "
                    "(en la consola, --finalizar)."
                )
            if args.revisar:
                modo = "revisar"
            elif args.solo_finalizar:
                modo = "cerrar"
            else:
                modo = "enviar" if args.finalizar else "llenar"
            informar_al_motor(resultado_para_el_motor(resultados, modo))
            # Al final, para que la tarjeta de la pantalla de Bots muestre el porqué.
            for linea in lineas_finales_de_error(resultados):
                logger.error(linea)
        finally:
            # browser.close() sobre una conexión CDP sólo DESCONECTA (no mata el
            # Chrome del usuario); sobre un browser lanzado, lo cierra.
            with contextlib.suppress(Exception):
                browser.close()
    # Código de salida ≠0 si alguna factura terminó en ERROR (para scripts/wrappers).
    return 1 if any(r["estado"] == "ERROR" for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
