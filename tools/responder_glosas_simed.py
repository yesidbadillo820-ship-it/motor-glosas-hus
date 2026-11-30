"""responder_glosas_simed.py — Carga masiva de respuestas a glosas en SIMED.

Para cada factura del Excel (generado por `extraer_respuestas_glosa.py` y
revisado por vos), recorre las objeciones una por una en el portal SIMED:

1. Login (una sola vez).
2. Por cada factura:
   - Va a "Respuesta Glosa Rad. WEB" (glosasfacturaww.aspx).
   - Filtra por # Factura.
   - Click en el lápiz → abre "Glosas Factura".
   - PARA CADA OBJECIÓN (1..N) del Excel:
     a) Click en el ícono gris de la fila → abre modal "Respuesta Glosa Ips Web".
     b) Tab "Información Glosa": escribe Aceptado DE UNA VEZ y lee lo que
        quedó (si no es el valor del Excel, no confirma), deja vacío el
        campo NC del modal, escribe el Detalle Respuesta sanitizado (sin
        tildes/ñ).
     c) Tab "Soportes": sube el Trámite + todos los archivos de la carpeta
        de soportes de la factura (las dos fuentes que pasaste).
     d) Click "Confirmar" del modal. Si la objeción acepta valor, comprueba
        en la grilla que quedó guardado ese valor (si no: VALOR_ERRADO y la
        factura no se envía).
   - Click "Confirmar" del form principal (debajo de la grilla).
   - Click botón verde de la grilla (Enviar/Finalizar) y espera el OK.
3. Reporte CSV con el estado de cada factura.

FACTURAS QUE ACEPTAN VALOR (14-10-2026): el portal no las deja enviar sin la
nota crédito, y esa nota NO va en «Facturas Conciliadas»: va en esta misma
pantalla «Glosas Factura», en «Nota Credito Rta Glosa» con «Soportes NC».
Este robot responde las objeciones y el botón verde contesta «El valor
reportado por el CUV … 0.00, no corresponde al valor aceptado …»: el reporte
lo deja como FALTA_NC. Después se carga la nota con

    py tools\\cargar_soportes_simed.py --destino <carpeta NOTAS> --solo <NE> ^
        --pantalla rta-glosa --con-cabeza

CREDENCIALES (en variables de entorno):
    setx SIMED_USER 900006037
    setx SIMED_PASSWORD <tu_password>

USO:
    REM Piloto con una factura, browser visible para verificar
    py responder_glosas_simed.py ^
        --excel          "D:\\GLOSAS_2026\\respuestas_glosa.xlsx" ^
        --soportes-glosa "D:\\USUARIO CARTERA\\Documents\\GLOSAS 2026\\DISPENSARIO MEDICO\\Nueva carpeta\\SOPORTES" ^
        --indice         "D:\\indice_facturas_HUS.txt" ^
        --solo HUS0000452150 ^
        --con-cabeza

    REM Lote completo
    py responder_glosas_simed.py ^
        --excel ... --soportes-glosa ... --indice ... ^
        --todas ^
        --reporte "D:\\GLOSAS_2026\\reporte_glosa.csv"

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
from datetime import date
from pathlib import Path

try:
    from playwright.sync_api import (
        Page,
        TimeoutError as PlaywrightTimeout,
        sync_playwright,
    )
except ImportError:
    # Permitir importar helpers (sanitizar, leer_excel_respuestas, etc.) sin
    # playwright instalado. Las funciones de browser fallarán en runtime con
    # un mensaje claro si se ejecuta sin la dependencia.
    Page = object  # type: ignore[assignment,misc]
    PlaywrightTimeout = Exception  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero, a_texto  # noqa: E402  (lector único de pesos)
from _sin_confirmar import (  # noqa: E402  (lo que el portal no confirmó, A2 27-11-2026)
    NO_CONFIRMADA,
    SIN_INTENTAR,
    aviso_radicacion,
    resumen_sin_confirmar,
)


def _exigir_playwright() -> None:
    if sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta playwright.\n"
            "Instalalo con:\n"
            "    py -m pip install playwright\n"
            "    py -m playwright install chromium\n"
        )
        sys.exit(2)


PORTAL_LOGIN = "https://auditool25.tool.com.co/gamexamplelogin.aspx"
PORTAL_GLOSAS = "https://auditool25.tool.com.co/glosasfacturaww.aspx"

logger = logging.getLogger("responder_glosas")


# ─── Setup ──────────────────────────────────────────────────────────────────


def setup_logging(log_file: Path | None = None) -> None:
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def cargar_credenciales() -> tuple[str, str]:
    user = os.environ.get("SIMED_USER", "").strip()
    password = os.environ.get("SIMED_PASSWORD", "").strip()
    if not user or not password:
        sys.stderr.write(
            "ERROR: faltan credenciales. Setealas con:\n"
            "    setx SIMED_USER 900006037\n"
            "    setx SIMED_PASSWORD <tu_password>\n"
            "Despues cerra y reabri PowerShell.\n"
        )
        sys.exit(2)
    return user, password


# ─── Sanitización de texto (sin tildes/ñ/caracteres especiales) ─────────────


def sanitizar(s: str) -> str:
    """Deja SÓLO letras ASCII, números y espacios.

    El portal SIMED valida 'El texto debe iniciar y contener solo letras y
    numeros. NO debe contener caracteres especiales'. Por eso:
      - las tildes se transliteran (Ú→U, Ñ→N) vía NFKD,
      - y CUALQUIER otro signo ( [ ] , ; . - / ' " ( ) : etc.) se reemplaza
        por un espacio (colapsando espacios múltiples).
    Resultado: sólo [A-Za-z0-9] y espacios simples, empezando por letra/número.

    Antes que nada se quitan los códigos de control que Excel guarda escritos
    («_x000D_» es el retorno de carro, «_x000A_» el salto…): openpyxl los lee
    literales, y sin esto quedaba «x000D» en medio de la respuesta. Así se
    subieron al SIMED 65 de las 68 respuestas del lote del 11-11-2026 («…COMO
    SOPORTE x000D NOTA CONFORME…»), y el SIMED no deja corregir una respuesta
    ya enviada. Es la misma limpieza que ya hacían el robot de SIIFA y el de
    los trámites de DGH.
    """
    if not s:
        return ""
    s = re.sub(r"_x[0-9a-f]{4}_", " ", s, flags=re.IGNORECASE)
    base = unicodedata.normalize("NFKD", s)
    sin_tildes = "".join(c for c in base if not unicodedata.combining(c))
    solo_alfanum = re.sub(r"[^A-Za-z0-9]+", " ", sin_tildes)
    return solo_alfanum.strip()


# ─── Lectura del Excel de respuestas ────────────────────────────────────────


def normalizar_factura(s: str) -> str:
    """HUS0000452150 → 452150 (sin prefijo y sin ceros a la izquierda)."""
    s = (s or "").strip().upper()
    m = re.match(r"HUS0*(\d+)$", s)
    return m.group(1) if m else s.lstrip("0") or s


# Un monto escrito como texto: «822.030», «1.072.489,00», «115365», «$ 822.030».
_RE_MONTO_TEXTO = re.compile(r"^(?:\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,]\d{1,2})?$")


def valor_aceptado_de_celda(crudo: object, factura: str, num: int) -> int:
    """El Valor Aceptado de una celda, en pesos enteros, o ValueError."""
    return _monto_de_celda(crudo, factura, num, "Valor Aceptado")


def _monto_de_celda(crudo: object, factura: str, num: int, campo: str) -> int:
    """Un monto del Excel (Valor Aceptado u Objetado), en pesos enteros, o ValueError.

    Hasta el 14-10-2026 un texto como «1.072.489» se leía 0 en silencio (y
    «822.030» como 822): el robot habría respondido sin aceptar nada. Ahora lo
    que no tiene forma de monto detiene el cargue: un código pegado («RE9702»),
    un porcentaje, un error de Excel («#DIV/0!»), una fecha, un negativo. Y
    como el aceptado tiene que cuadrar al peso con la nota crédito, unos
    centavos también lo detienen (antes se truncaban sin aviso).
    """
    donde = f"Factura {factura}, objeción {num}"
    if crudo is None:
        return 0
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float, str)):
        raise ValueError(
            f"{donde}: el {campo} no es un número ({crudo!r}; ¿celda con "
            "formato de fecha?). Corríjalo en el Excel y vuelva a correr."
        )
    if isinstance(crudo, str):
        texto = re.sub(r"[\s$]", "", crudo)
        if not texto:
            return 0
        if not _RE_MONTO_TEXTO.match(texto):
            raise ValueError(
                f"{donde}: no entiendo el {campo} {crudo!r}. Corríjalo en el "
                "Excel (solo el número) y vuelva a correr."
            )
    pesos = a_numero(crudo)
    if pesos < 0:
        raise ValueError(f"{donde}: el {campo} es negativo ({crudo!r}). Corríjalo.")
    if abs(pesos - round(pesos)) > 0.005:
        raise ValueError(
            f"{donde}: el {campo} tiene centavos ({crudo!r}); la nota crédito "
            "tiene que ser por el mismo valor, al peso. Corríjalo en el Excel."
        )
    return int(round(pesos))


def leer_excel_respuestas(ruta: Path) -> dict[str, list[dict]]:
    """Devuelve {factura_corta: [{factura, factura_corta, num, aceptado, detalle}, ...]},
    agrupado por factura y ordenado por # de objeción (así lo consumen tanto el
    bot de SIMED como el de DGH, que iteran `.items()`).

    Acepta cabeceras con variantes (tolerante mayúsculas/acentos/espacios).
    """
    try:
        from openpyxl import load_workbook
    except ImportError:
        sys.stderr.write("ERROR: falta openpyxl. Instalalo con: py -m pip install openpyxl\n")
        sys.exit(2)

    def norm(h: str) -> str:
        s = unicodedata.normalize("NFKD", (h or "").strip().upper())
        s = "".join(c for c in s if not unicodedata.combining(c))
        return re.sub(r"\s+", " ", s)

    alias = {
        "factura": {"FACTURA", "# FACTURA", "NUM FACTURA", "NUMERO FACTURA"},
        "num": {"# OBJECION", "NUM OBJECION", "OBJECION", "NUMERO OBJECION", "ITEM"},
        "aceptado": {"VALOR ACEPTADO", "ACEPTADO", "VI ACEPTADO"},
        "detalle": {"DETALLE RESPUESTA", "RESPUESTA", "OBSERVACIONES", "DETALLE"},
    }

    # Opcional: si está, el robot compara cada objeción con el «Vl Glosa
    # Inicial» de la grilla antes de contestarla (ver comprobar_objetado).
    alias_opcional = {
        "objetado": {"VALOR OBJETADO", "OBJETADO", "VL GLOSA INICIAL", "VALOR GLOSA INICIAL"},
    }

    wb = load_workbook(filename=str(ruta), data_only=True)
    # Preferir la hoja por nombre: si el auditor revisó el Excel y guardó con
    # otra pestaña activa (p. ej. "Control"), wb.active apuntaría a la equivocada.
    ws = wb["Respuestas Glosa"] if "Respuestas Glosa" in wb.sheetnames else wb.active
    rows = ws.iter_rows(values_only=True)
    headers = ["" if h is None else str(h) for h in next(rows)]
    headers_norm = [norm(h) for h in headers]

    idx: dict[str, int] = {}
    for clave, opciones in alias.items():
        for i, h in enumerate(headers_norm):
            if h in opciones:
                idx[clave] = i
                break
        if clave not in idx:
            raise ValueError(
                f"No encontre la columna '{clave}'. Acepto cualquiera de {sorted(opciones)}. "
                f"Headers detectados: {headers}"
            )
    for clave, opciones in alias_opcional.items():
        for i, h in enumerate(headers_norm):
            if h in opciones:
                idx[clave] = i
                break

    filas: list[dict] = []
    for row in rows:
        if row is None or all(v in (None, "") for v in row):
            continue
        factura = str(row[idx["factura"]] or "").strip()
        if not factura:
            continue
        try:
            num = int(row[idx["num"]] or 0)
        except (TypeError, ValueError):
            # Antes se saltaba callado (A2, 27-11-2026): esa objeción no se contesta.
            logger.warning(
                f"  ⚠ {factura}: el número de objeción {row[idx['num']]!r} no es un número; "
                "ese renglón del Excel no se contesta."
            )
            continue
        if num <= 0:
            continue
        aceptado = valor_aceptado_de_celda(row[idx["aceptado"]], factura, num)
        detalle = sanitizar(str(row[idx["detalle"]] or ""))
        objetado = None
        if "objetado" in idx and str(row[idx["objetado"]] or "").strip(" $") != "":
            objetado = _monto_de_celda(row[idx["objetado"]], factura, num, "Valor Objetado")
        filas.append(
            {
                "factura": factura,
                "factura_corta": normalizar_factura(factura),
                "num": num,
                "aceptado": aceptado,
                "detalle": detalle,
                "objetado": objetado,
            }
        )

    # Agrupar por factura, ordenado por # objeción.
    facturas: dict[str, list[dict]] = {}
    for f in filas:
        facturas.setdefault(f["factura_corta"], []).append(f)
    for fac in facturas.values():
        fac.sort(key=lambda r: r["num"])
    return facturas


# ─── Índice de soportes por factura ─────────────────────────────────────────


def cargar_indice(ruta: Path) -> dict[str, Path]:
    """Lee el TXT indice_facturas_HUS.txt y devuelve {factura_corta: Path}.

    Cada línea es una ruta tipo:
        X:\\SERVIDOR RADICACION\\... \\HUS452150
    El último segmento es HUS<numero>; lo usamos como clave.
    """
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el indice: {ruta}")
    mapa: dict[str, Path] = {}
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = ruta.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue  # adorno: si falla, no pasa nada (prueba la codificación siguiente)
    else:
        raise RuntimeError(f"No pude decodificar el indice: {ruta}")

    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea:
            continue
        m = re.search(r"\\(HUS\d{6,12})\s*$", linea, re.IGNORECASE)
        if not m:
            continue
        factura_corta = normalizar_factura(m.group(1))
        mapa[factura_corta] = Path(linea)
    return mapa


def buscar_soportes(
    factura_corta: str,
    factura_larga: str,
    carpeta_glosa: Path,
    indice: dict[str, Path] | None,
    carpeta_share_override: Path | None = None,
) -> tuple[list[Path], list[str]]:
    """Devuelve (lista_de_archivos_a_subir, advertencias).

    Fuentes (en orden):
      1. PDF de respuesta a la glosa en `carpeta_glosa\\HUS<factura>.pdf`.
      2. Todos los archivos de la carpeta del share — viene de
         `carpeta_share_override` (override directo), o del `indice` si se dio.
         Si no hay ninguna, se omite la fuente 2 (sólo se sube el Trámite).
    """
    archivos: list[Path] = []
    avisos: list[str] = []

    # 1) PDF Trámite/respuesta de la glosa. Buscamos por nombre tolerante.
    candidatos_glosa = [
        carpeta_glosa / f"{factura_larga}.pdf",
        carpeta_glosa / f"HUS{factura_corta}.pdf",
        carpeta_glosa / f"HUS0000{factura_corta}.pdf",
    ]
    encontrado = None
    for c in candidatos_glosa:
        if c.is_file():
            encontrado = c
            break
    if not encontrado and carpeta_glosa.is_dir():
        # Búsqueda relajada: cualquier *.pdf que contenga el número.
        for p in carpeta_glosa.glob("*.pdf"):
            if factura_corta in p.stem:
                encontrado = p
                break
    if encontrado:
        archivos.append(encontrado)
    else:
        avisos.append(f"No hallé el PDF de respuesta para HUS{factura_corta} en {carpeta_glosa}")

    # 2) Carpeta de soportes de la factura (HC, HEV, HAM, etc.).
    carpeta_soportes: Path | None = None
    if carpeta_share_override is not None:
        carpeta_soportes = carpeta_share_override
    elif indice is not None:
        carpeta_soportes = indice.get(factura_corta)
        if carpeta_soportes is None:
            avisos.append(f"No hallé HUS{factura_corta} en el indice (sin soportes del share).")
    else:
        avisos.append(
            "Sin --indice ni --carpeta-share: subo sólo el PDF de Trámite (no los HC/HEV/HAM)."
        )

    if carpeta_soportes is not None:
        if not carpeta_soportes.is_dir():
            avisos.append(f"La carpeta de soportes no es accesible: {carpeta_soportes}")
        else:
            for p in sorted(carpeta_soportes.iterdir()):
                if p.is_file():
                    archivos.append(p)
    return archivos, avisos


# ─── Helpers de browser (reusados/adaptados de cargar_soportes_simed) ───────


def _screenshot_debug(page: Page, etiqueta: str) -> Path:
    out_dir = Path("debug_screenshots")
    out_dir.mkdir(exist_ok=True)
    ts = time.strftime("%H%M%S")
    ruta = out_dir / f"{ts}_{etiqueta}.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  Screenshot de diagnostico: {ruta}")
    except Exception as e:
        logger.warning(f"  No pude tomar screenshot: {e}")
    return ruta


def _screenshot_evidencia(
    page: Page,
    factura_corta: str,
    evidencias_dir: Path | None,
    sufijo: str = "",
) -> Path | None:
    """Captura de evidencia del cargue OK. Se llama con el diálogo del portal
    todavía visible para que quede el mensaje 'Respuesta cargada/Registro
    completado' en la imagen."""
    if evidencias_dir is None:
        return None
    try:
        evidencias_dir.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        logger.warning(f"  No pude crear carpeta de evidencias {evidencias_dir}: {e}")
        return None
    ts = time.strftime("%Y%m%d_%H%M%S")
    nombre = f"HUS{factura_corta}_{ts}"
    if sufijo:
        nombre += f"_{sufijo}"
    ruta = evidencias_dir / f"{nombre}.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  Evidencia guardada: {ruta}")
        return ruta
    except Exception as e:
        logger.warning(f"  No pude tomar screenshot de evidencia: {e}")
        return None


def login(page: Page, user: str, password: str) -> None:
    logger.info("Login al portal...")
    page.goto(PORTAL_LOGIN, wait_until="networkidle")
    u = page.locator(
        "input[type='text']:visible, input[name*='USR']:visible, input[id*='vUSR']:visible"
    ).first
    p = page.locator("input[type='password']:visible").first
    # fill() atómico: el portal acepta fill en usuario/password (sólo el campo
    # Fecha del modal exige tipeo). Ahorra ~2s vs type(delay=30) char a char.
    u.click()
    u.fill(user)
    u.press("Tab")
    p.click()
    p.fill(password)
    p.press("Enter")
    try:
        page.wait_for_url(lambda url: "gamexamplelogin" not in url, timeout=3000)
    except PlaywrightTimeout:
        boton = page.locator(
            "button:has-text('Iniciar'):not([disabled]), "
            "button:has-text('Ingresar'):not([disabled]), "
            "button:has-text('Aceptar'):not([disabled]), "
            "input[type='submit']:not([disabled])"
        ).first
        try:
            boton.wait_for(state="visible", timeout=5000)
            boton.click(timeout=10000)
        except PlaywrightTimeout:
            page.evaluate("document.forms[0] && document.forms[0].submit()")
    try:
        page.wait_for_url("**/index.aspx", timeout=15000)
    except PlaywrightTimeout:
        page.wait_for_selector("text=Procesos", timeout=10000)
    logger.info("Login OK")


def ir_a_respuesta_glosa_web(page: Page) -> None:
    """Va a la grilla 'Respuesta Glosa Rad. WEB' (glosasfacturaww.aspx)."""
    page.goto(PORTAL_GLOSAS, wait_until="networkidle")
    page.wait_for_selector("text=Respuesta a Glosas", timeout=15000)


# Memo de los selectores que funcionaron la última vez en el filtro DDO.
# El portal es estable dentro de una sesión: una vez que un selector ganó,
# va a seguir ganando — probarlo primero evita timeouts de 2s por intento.
_memo_filtro: dict[str, str] = {}


def filtrar_por_factura(page: Page, factura_corta: str) -> None:
    """Aplica el filtro de columna '# Factura' (DropDownOptions de GeneXus).

    Idéntica lógica a cargar_soportes_simed.py — el portal es el mismo.
    Los selectores que SIEMPRE ganan en producción van primero (trigger
    `img[src*='DDO']`, input `.dropdown-menu input`), y se memorizan.
    """
    header = page.locator("th:has-text('# Factura')").first
    if header.count() == 0:
        header = page.locator("th:has-text('Factura')").first

    triggers = [
        "img[src*='DDO']",  # ← el que gana siempre en producción
        "[data-toggle='dropdown']",
        "a.dropdown-toggle",
        "a[onclick*='DropDownOptions']",
        "a",
    ]
    if _memo_filtro.get("trigger") in triggers:
        triggers.remove(_memo_filtro["trigger"])
        triggers.insert(0, _memo_filtro["trigger"])
    for sel in triggers:
        try:
            header.locator(sel).first.click(timeout=2000)
            _memo_filtro["trigger"] = sel
            break
        except PlaywrightTimeout:
            continue  # adorno: si falla, no pasa nada (prueba el selector siguiente; si ninguno, se avisa abajo)
    else:
        header.click()

    # Sin sleep fijo: el wait_for(visible) del input ya espera a que el
    # dropdown termine de abrir (incluye el XHR que carga las opciones).
    input_buscar = None
    selectores_input = [
        ".dropdown-menu input[type='text']:visible",  # ← gana siempre
        ".dropdown-menu.show input[type='text']:visible",
        ".DDOOptionFilteringDataContainer input:visible",
        ".DDOOptionFilter input:visible",
        "div[class*='DDO'] input[type='text']:visible",
        "div[class*='dropdown'] input[type='text']:visible",
        "input[type='text']:visible:not([readonly]):not([disabled])",
    ]
    if _memo_filtro.get("input") in selectores_input:
        selectores_input.remove(_memo_filtro["input"])
        selectores_input.insert(0, _memo_filtro["input"])
    for sel in selectores_input:
        try:
            elem = page.locator(sel).first
            elem.wait_for(state="visible", timeout=2500)
            input_buscar = elem
            _memo_filtro["input"] = sel
            break
        except PlaywrightTimeout:
            continue  # adorno: si falla, no pasa nada (prueba el selector siguiente; si ninguno, se avisa abajo)
    if input_buscar is None:
        _screenshot_debug(page, f"filtro_no_encontrado_{factura_corta}")
        raise PlaywrightTimeout("No encontre el input del filtro # Factura.")

    input_buscar.fill(factura_corta)
    page.wait_for_timeout(500)  # debounce del DDO (200ms era demasiado agresivo
    # — causaba falsos negativos por race con el AJAX
    # que repinta la grilla tras aplicar el filtro)
    try:
        page.locator(
            "img[src*='ApplyFilter']:visible, img[title*='Apply' i]:visible, "
            "img[title*='Aplicar' i]:visible, img[src*='Search']:visible"
        ).first.click(timeout=2000)
    except PlaywrightTimeout:
        input_buscar.press("Enter")
    page.wait_for_load_state("networkidle")
    # Settle adicional para que la grilla termine de repintar: 'networkidle'
    # vuelve apenas se completa el request, pero el DOM tarda un poco más en
    # actualizar las filas. Sin esto, abrir_factura puede leer un estado viejo
    # ('No se encontraron registros' que aún no se quitó) y dar falso negativo.
    page.wait_for_timeout(600)


class FacturaNoPendiente(Exception):
    """La factura no está en la grilla de pendientes (ya finalizada / nada que hacer)."""


class ObjecionNoEnGrilla(Exception):
    """La objeción del Excel no existe en la grilla del portal (no reintentar)."""


class ObjecionNoCuadra(Exception):
    """La objeción N del portal tiene otro valor objetado que la N del Excel:
    no se contesta (no reintentar)."""


def abrir_factura(page: Page, factura_corta: str) -> None:
    """Click en el lápiz de la fila filtrada → abre glosasfactura.aspx.

    Espera DIRIGIDA con anti-race: durante los primeros ~1.5s damos prioridad a
    encontrar la fila (no confiamos en 'No se encontraron registros' temprano,
    porque es el estado previo al AJAX que puede aparecer transitoriamente). A
    partir de ahí sí; el deadline total son 8s.
    """
    no_resultados = page.locator("text=No se encontraron registros").first
    fila = page.locator(f"tr:has-text('{factura_corta}')").first
    inicio = time.time()
    deadline = inicio + 8
    while True:
        try:
            if fila.is_visible():
                break
            # Sólo confiamos en 'no resultados' tras un grace period: si
            # aparece muy rápido suele ser el estado viejo, no la respuesta
            # real al filtro nuevo.
            if time.time() - inicio > 1.5 and no_resultados.is_visible():
                raise FacturaNoPendiente(
                    f"Factura {factura_corta} no está en pendientes (¿ya finalizada?)."
                )
        except FacturaNoPendiente:
            raise
        except Exception:
            pass  # adorno: si falla, no pasa nada (el DOM se está redibujando: reintenta en el ciclo siguiente)
        if time.time() >= deadline:
            raise FacturaNoPendiente(
                f"Factura {factura_corta} no aparece en la grilla (¿ya finalizada?)."
            )
        page.wait_for_timeout(200)
    boton_editar = fila.locator(
        "a[title*='Actualizar' i], a[title*='Editar' i], a[title*='Edit' i], "
        "a:has(img[src*='ActionUpdate']), a:has(img[title*='Actualizar' i]), "
        "img[title*='Actualizar' i], img[title*='Editar' i], "
        "a[href*='glosasfactura.aspx']"
    ).first
    try:
        boton_editar.wait_for(state="visible", timeout=5000)
        boton_editar.click()
    except PlaywrightTimeout:
        _screenshot_debug(page, f"editar_no_encontrado_{factura_corta}")
        raise
    page.wait_for_url("**/glosasfactura.aspx*", timeout=15000)
    page.wait_for_selector("text=Información General", timeout=10000)


# ─── Lógica nueva: iterar objeciones y rellenar el modal ────────────────────


def _localizar_fila_objecion(page: Page, num_objecion: int):
    """Devuelve la fila <tr> de la objeción N en la grilla visible, o None.

    En la grilla 'Respuesta Glosa Ips' el '# Objeción' es un span con id que
    contiene 'FCTOBJSEC' (verificado en el DOM real). Matcheamos por su texto
    exacto para no confundir con el radicado u otros números.
    """
    target = str(num_objecion)
    # CSS :has() directo: el engine poda filas sin materializarlas todas,
    # mucho más barato que locator("tr").filter(has=...).
    selectores = (
        f"tr:has(span[id*='FCTOBJSEC']:text-is('{target}'))",
        f"tr:has(td:text-is('{target}'))",  # fallback: celda con sólo el número
    )
    for sel in selectores:
        fila = page.locator(sel).first
        try:
            if fila.count() == 0:
                continue
            fila.wait_for(state="visible", timeout=1500)
            return fila
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba la fila siguiente)
    return None


def _fila_contestada(fila) -> bool:
    """True si la objeción de esa fila YA está contestada (no hay que rehacerla).

    Señales en el DOM real: span FCTOBJEST == 'Contestado' y/o badge verde con
    title 'Contestada/Contentada'.
    """
    try:
        est = fila.locator("span[id*='FCTOBJEST']").first
        if est.count() > 0:
            txt = (est.text_content() or "").strip().lower()
            if "contestad" in txt:
                return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (si no se puede leer, la contesta otra vez con el mismo texto)
    try:
        badge = fila.locator("span[id*='vGRIDBADGE']").first
        if badge.count() > 0:
            title = (
                badge.get_attribute("data-original-title") or badge.get_attribute("title") or ""
            ).lower()
            if "contest" in title or "content" in title:
                return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (si no se puede leer, la contesta otra vez con el mismo texto)
    return False


_RE_PAGINA = re.compile(r"P[áa]gina:?\s*(\d+)\s+de\s+(\d+)", re.IGNORECASE)


def _pagina_actual_grilla(page: Page) -> tuple[int, int] | None:
    """(página_actual, total) si la pantalla muestra UN único 'Página X de Y'.

    Lectura instantánea que evita el ciclo de clicks 'Ant' cuando la grilla ya
    está en página 1. Si el label no existe o es ambiguo (más de un match,
    p.ej. dos grillas paginadas), devuelve None y se usa el camino clásico.
    """
    try:
        loc = page.locator(r"text=/P[áa]gina:?\s*\d+\s+de\s+\d+/i")
        if loc.count() != 1:
            return None
        m = _RE_PAGINA.search(loc.first.text_content(timeout=600) or "")
        if m:
            return int(m.group(1)), int(m.group(2))
    except Exception:
        pass  # adorno: si falla, no pasa nada (devuelve None y quien llama lo maneja)
    return None


def _link_paginacion_deshabilitado(link) -> bool:
    """True si el link 'Ant'/'Sig' está deshabilitado (class/aria/li padre).

    Detectarlo ANTES de clickear ahorra el ciclo click+espera completo cuando
    la grilla ya está en el borde (página 1 para 'Ant', última para 'Sig').
    """
    try:
        return bool(
            link.evaluate(
                """el => {
                const cls = (el.className || '') + ' ' +
                            (el.closest('li') ? el.closest('li').className : '');
                return /disabled|inactive/i.test(cls)
                    || el.getAttribute('aria-disabled') === 'true'
                    || el.hasAttribute('disabled');
            }""",
                timeout=1000,
            )
        )
    except Exception:
        return False


def _primera_objecion_visible(page: Page) -> str | None:
    """Texto del primer '# Objeción' visible en la grilla (para detectar página 1)."""
    try:
        loc = page.locator("span[id*='FCTOBJSEC']").first
        if loc.count() > 0:
            return (loc.text_content(timeout=600) or "").strip()
    except Exception:
        pass  # adorno: si falla, no pasa nada (devuelve None y quien llama lo maneja)
    return None


def _esperar_cambio_primera_fila(page: Page, antes: str | None, timeout_ms: int = 4000) -> bool:
    """Espera a que cambie el primer '# Objeción' visible (señal de que la
    paginación AJAX re-renderizó la grilla). True si cambió.

    OJO: acá networkidle NO sirve — el estado de carga es sticky por navegación
    y la paginación de GeneXus es un XHR, así que wait_for_load_state devuelve
    al instante. La señal confiable es el cambio del contenido de la grilla.
    """
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        ahora = _primera_objecion_visible(page)
        if ahora is not None and ahora != antes:
            return True
        page.wait_for_timeout(120)
    return False


def _siguiente_pagina_grilla(page: Page) -> bool:
    """Click en 'Sig' de la paginación. Devuelve True si avanzó, False si no hay más."""
    # Salida temprana sin click si el label dice que ya estamos en la última.
    pag = _pagina_actual_grilla(page)
    if pag is not None and pag[0] >= pag[1]:
        return False
    # En GeneXus la paginación suele ser "Ant | 1 2 3 ... | Sig" con links.
    boton_sig = page.locator(
        "a:has-text('Sig'):not(.disabled), a:has-text('Siguiente'):not(.disabled), "
        "img[title*='Sig' i]:visible, img[title*='Siguiente' i]:visible"
    ).first
    try:
        if boton_sig.count() == 0 or not boton_sig.is_visible():
            return False
        if _link_paginacion_deshabilitado(boton_sig):
            return False
        antes = _primera_objecion_visible(page)
        boton_sig.click(timeout=3000)
        return _esperar_cambio_primera_fila(page, antes)
    except PlaywrightTimeout:
        return False


def _ir_primera_pagina_grilla(page: Page) -> None:
    """Lleva la grilla de objeciones a la primera página.

    La grilla puede estar ordenada por otra columna (ej. 'VI Aceptado'), así que
    las objeciones NO siguen el orden 1,2,3 por página; para encontrar una hay
    que arrancar en la página 1 y escanear hacia adelante.

    Fast-paths (sin ningún click):
      1. El label 'Página X de Y' dice X == 1.
      2. El link 'Ant' no existe, no es visible o está deshabilitado.
    """
    try:
        page.wait_for_selector("text=Respuesta Glosa Ips", timeout=8000)
    except Exception:
        return
    pag = _pagina_actual_grilla(page)
    if pag is not None and pag[0] <= 1:
        return
    for _ in range(12):
        ant = page.locator("a:has-text('Ant'), a:has-text('Anterior')").first
        try:
            if ant.count() == 0 or not ant.is_visible():
                return
            if _link_paginacion_deshabilitado(ant):
                return
            antes = _primera_objecion_visible(page)
            ant.click(timeout=2000)
            cambio = _esperar_cambio_primera_fila(page, antes)
        except Exception:
            return
        # Si el primer renglón no cambió, el clic 'Ant' no movió nada → página 1.
        if not cambio:
            return
        pag = _pagina_actual_grilla(page)
        if pag is not None and pag[0] <= 1:
            return


_MODAL_URL_FRAGMENT = "respuestaglosaipsweb"  # respuestaglosaipsweb.aspx


def _ctx_modal_por_texto(page: Page):
    """Fallback legado: UN pase buscando marcadores de texto en todos los frames."""
    marcadores = ["Detalle Respuesta", "Glosa Estado", "Detalle Glosa"]
    for ctx in page.frames:
        for marc in marcadores:
            try:
                loc = ctx.locator(f"text={marc}")
                if loc.count() > 0 and loc.first.is_visible():
                    return ctx
            except Exception:
                continue  # adorno: si falla, no pasa nada (prueba el marcador siguiente)
    return None


def _ctx_modal(page: Page, timeout_ms: int = 7000):
    """Devuelve el contexto (Page/Frame) donde vive el modal de respuesta, o None.

    El modal SIEMPRE carga en un iframe con URL respuestaglosaipsweb.aspx, así
    que el camino rápido es matchear el frame por URL: `page.frames` es local
    (sin roundtrip al browser), o sea que el chequeo es instantáneo. Sólo si la
    URL nunca aparece se cae al scan de marcadores de texto (costoso) que
    barría todos los frames en versiones anteriores.
    """
    deadline = time.time() + timeout_ms / 1000
    proximo_scan_texto = time.time() + 1.5  # darle ventaja al fast-path por URL
    while True:
        fr = next(
            (f for f in page.frames if _MODAL_URL_FRAGMENT in (f.url or "").lower()),
            None,
        )
        if fr is not None:
            # Frame correcto: esperar (dirigido) a que el form esté renderizado.
            restante = max(800, int((deadline - time.time()) * 1000))
            try:
                fr.locator("text=Detalle Respuesta").first.wait_for(
                    state="visible", timeout=restante
                )
            except Exception:
                logger.warning(
                    "  (frame del modal hallado por URL pero el marcador tardó; sigo igual)"
                )
            return fr
        if time.time() >= proximo_scan_texto:
            ctx = _ctx_modal_por_texto(page)
            if ctx is not None:
                return ctx
            proximo_scan_texto = time.time() + 0.6
        if time.time() >= deadline:
            return None
        page.wait_for_timeout(100)


def _primer_visible(scope, selector: str):
    """Primer elemento VISIBLE que matchea `selector` dentro de `scope`, o None."""
    loc = scope.locator(selector)
    try:
        n = loc.count()
    except Exception:
        return None
    for i in range(n):
        cand = loc.nth(i)
        try:
            if cand.is_visible():
                return cand
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba el siguiente; si ninguno se ve, quien llama lo dice)
    return None


def _dump_diagnostico(page: Page, fila, num_objecion: int) -> None:
    """Guarda los frames y el HTML de la fila para diagnosticar selectores."""
    out_dir = Path("debug_screenshots")
    out_dir.mkdir(exist_ok=True)
    ruta = out_dir / f"{time.strftime('%H%M%S')}_dom_objecion_{num_objecion}.txt"
    try:
        partes = ["=== FRAMES (url) ==="]
        for fr in page.frames:
            partes.append(f"  {fr.url}")
        partes.append("\n=== outerHTML de la fila de la objeción ===")
        try:
            partes.append(fila.evaluate("el => el.outerHTML"))
        except Exception as e:
            partes.append(f"(no pude obtener outerHTML: {e})")
        ruta.write_text("\n".join(partes), encoding="utf-8")
        logger.info(f"  Volcado DOM para diagnóstico: {ruta}")
    except Exception as e:
        logger.warning(f"  No pude volcar el DOM: {e}")


def abrir_modal_objecion(
    page: Page, num_objecion: int, rehacer: bool = False, objetado: int | None = None
):
    """Abre el modal 'Respuesta Glosa Ips Web' de la objeción N y devuelve el
    contexto (Page o Frame) donde está el formulario.

    Si la objeción ya está contestada y `rehacer` es False, devuelve el
    sentinel 'YA_CONTESTADA' sin abrir nada (para no re-subir soportes ni
    pisar respuestas existentes).

    Con `objetado` (el Valor Objetado del Excel), antes de abrir compara con el
    «Vl Glosa Inicial» de esa fila y, si no es el mismo, lanza ObjecionNoCuadra.
    """
    page.wait_for_selector("text=Respuesta Glosa Ips", timeout=10000)

    # Guarda: si quedó abierto el popup de una objeción anterior, intercepta el
    # click de la fila siguiente. Esperá a que cierre; si no, ciérralo a la fuerza.
    try:
        popup = page.locator("iframe#gxp0_ifrm").first
        if popup.count() > 0 and popup.is_visible():
            try:
                popup.wait_for(state="hidden", timeout=4000)
            except Exception:
                logger.warning("  (popup anterior seguía abierto; lo cierro a la fuerza)")
                _cerrar_popup_forzado(page)
                page.wait_for_timeout(500)
    except Exception:
        pass  # adorno: si falla, no pasa nada (cierra la ventanita anterior si quedó abierta)

    # La grilla puede estar ordenada por otra columna (VI Aceptado), así que la
    # objeción puede estar en cualquier página. Arrancamos en la página 1 y
    # escaneamos hacia adelante TODAS las páginas.
    _ir_primera_pagina_grilla(page)
    fila = None
    for _ in range(12):  # hasta 12 páginas
        fila = _localizar_fila_objecion(page, num_objecion)
        if fila is not None:
            break
        if not _siguiente_pagina_grilla(page):
            break
    if fila is None:
        _screenshot_debug(page, f"objecion_no_hallada_{num_objecion}")
        raise ObjecionNoEnGrilla(
            f"Objeción #{num_objecion} no está en la grilla del portal "
            "(el Excel tiene más objeciones que el portal para esta factura)."
        )

    # Si ya está contestada y no pedimos rehacer, omitir (no re-subir soportes).
    if not rehacer and _fila_contestada(fila):
        return "YA_CONTESTADA"

    if objetado is not None:
        comprobar_objetado(page, fila, num_objecion, objetado)

    # Estrategias de click, en orden — la PRIMERA que haga aparecer el modal gana.
    # El botón real es img[id*='vBTNRESPUESTA'][title='Dar Respuesta']: matchear
    # por id es lo que SIEMPRE gana en producción (la vieja estrategia por
    # title='Dar Respuesta' era el mismo elemento con otro selector — eliminada
    # para no pagar latencia extra por intento fallido).
    estrategias = [
        # 1) Botón exacto del DOM: img id W0104vBTNRESPUESTA_NNNN ("Dar Respuesta").
        ("btn_respuesta_id", "img[id*='vBTNRESPUESTA'], a:has(img[id*='vBTNRESPUESTA'])"),
        # 2) Último recurso: cualquier <img> clickable en las primeras 2 celdas.
        ("img_inicio", "xpath=.//td[position()<=2]//img"),
    ]

    ultimo_error = None
    frames_logueados = False
    for nombre, sel in estrategias:
        candidato = _primer_visible(fila, sel)
        if candidato is None:
            continue
        try:
            candidato.scroll_into_view_if_needed(timeout=2000)
        except Exception:
            pass  # adorno: si falla, no pasa nada (el clic lo intenta igual)
        try:
            candidato.click(timeout=4000)
        except PlaywrightTimeout as e:
            ultimo_error = e
            continue

        if not frames_logueados:
            urls = [(fr.url or "")[-70:] for fr in page.frames]
            logger.info(f"  click '{nombre}' OK. frames: {urls}")
            frames_logueados = True

        ctx = _ctx_modal(page, timeout_ms=6000)
        if ctx is not None:
            tipo = "página" if ctx == page.main_frame else "iframe"
            logger.info(f"  ✓ modal abierto (estrategia '{nombre}', en {tipo})")
            return ctx

        ultimo_error = "modal no detectado tras el click"
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass  # adorno: si falla, no pasa nada (cierra lo que quedó abierto antes de reintentar)
        page.wait_for_timeout(400)

    _dump_diagnostico(page, fila, num_objecion)
    _screenshot_debug(page, f"modal_no_abrio_{num_objecion}")
    raise RuntimeError(
        f"No pude abrir el modal de la objecion #{num_objecion} "
        f"(último: {ultimo_error}). Mirá el volcado DOM en debug_screenshots/."
    )


def _clic_tab(ctx, page: Page, nombre_tab: str, marcador: str | None = None) -> None:
    """Click en un tab del modal por su texto, tolerante.

    Si se pasa `marcador` (selector de un elemento propio de ese tab), se
    espera de forma DIRIGIDA a que sea visible — si el tab ya estaba activo
    (caso típico: 'Información Glosa' es el tab inicial del modal) la espera
    es instantánea. Sin marcador, settle corto como antes.
    """
    try:
        tab = ctx.locator(
            f"a:has-text('{nombre_tab}'), li:has-text('{nombre_tab}') a, "
            f"span:has-text('{nombre_tab}')"
        ).first
        if tab.count() > 0:
            tab.click(timeout=2500)
            if marcador:
                try:
                    ctx.locator(marcador).first.wait_for(state="visible", timeout=2500)
                    return
                except Exception:
                    pass  # adorno: si falla, no pasa nada (el marcador no apareció: cae a la espera corta)
            page.wait_for_timeout(350)
    except PlaywrightTimeout:
        pass  # adorno: si falla, no pasa nada (el paso siguiente no encuentra su campo y lo dice)


def _setear_fecha_respuesta(ctx, page: Page) -> None:
    """Setea 'Fecha Respuesta IPS' (obligatoria) con la fecha de hoy si está
    vacía. Atómico (fill); si el campo está enmascarado y fill no prende,
    reintenta tipeando sólo dígitos."""
    hoy = date.today().strftime("%d/%m/%Y")
    fecha_input = _primer_visible(ctx, "input[id*='FECRTA' i], input[id*='FECRES' i]")
    if fecha_input is None:
        fecha_input = _primer_visible(
            ctx, "xpath=//*[contains(text(),'Fecha Respuesta')]/following::input[1]"
        )
    if fecha_input is None:
        return
    try:
        val = fecha_input.input_value(timeout=800) or ""
        if any(c.isdigit() for c in val):
            return  # ya trae fecha
        fecha_input.fill(hoy)
        fecha_input.press("Tab")
        page.wait_for_timeout(200)
        nv = fecha_input.input_value(timeout=800) or ""
        if not any(c.isdigit() for c in nv):
            fecha_input.click()
            fecha_input.fill("")
            fecha_input.type(hoy.replace("/", ""), delay=80)  # campo enmascarado
            fecha_input.press("Tab")
        logger.info(f"  Fecha Respuesta seteada: {hoy}")
    except Exception as e:
        logger.warning(f"  No pude setear 'Fecha Respuesta' ({e}); sigo.")


class ValorAceptadoMalEscrito(RuntimeError):
    """El campo 'Aceptado' del modal no quedó con el valor del Excel: no se confirma."""


class ValorGuardadoErrado(RuntimeError):
    """La objeción se guardó y la grilla muestra otro valor aceptado: no se envía."""


class TextoCortado(RuntimeError):
    """El campo de la respuesta no quedó con el texto completo: no se confirma."""


# Lo más largo que el robot escribe en 'Detalle Respuesta'.
MAX_DETALLE = 4000


def comprobar_texto_escrito(campo, escrito: str) -> None:
    """Lee el campo de la respuesta y, si no quedó el texto completo, lanza
    TextoCortado.

    Hasta el 14-10-2026 el texto más largo subido fue de 1.481 caracteres. El
    lote del 16-10 trae cuatro de 2.359 a 2.609. Si el portal tiene un tope,
    el navegador corta el texto sin avisar, y la objeción quedaría contestada
    a medias.
    """
    try:
        leido = campo.input_value(timeout=2000) or ""
    except Exception as e:
        logger.warning(f"  No pude leer el texto escrito ({e}); sigo.")
        return
    if " ".join(leido.split()) == " ".join(escrito.split()):
        return
    try:
        tope = campo.get_attribute("maxlength")
    except Exception:
        tope = None
    raise TextoCortado(
        f"El campo de la respuesta quedó con {len(leido)} de {len(escrito)} caracteres"
        + (f" (el portal admite {tope})" if tope else "")
        + ": no confirmo esta objeción. Hay que acortar el texto en el Excel."
    )


# El 14-10-2026 el robot tecleaba el valor dígito por dígito y el campo del
# portal, que le pone los decimales apenas entra el primero, se tragaba el
# resto: 822.030 quedó en 82, y 1.072.489 y 115.365 quedaron en 1. Con 0 —un
# solo dígito, lo único que se había subido hasta entonces— nunca se notó.
# Ahora se escribe de una vez y SIEMPRE se lee lo que quedó.
_JS_PONER_VALOR = (
    "(el, v) => { el.value = v; "
    "el.dispatchEvent(new Event('input', {bubbles: true})); "
    "el.dispatchEvent(new Event('change', {bubbles: true})); }"
)


def _leer_campo(campo) -> str:
    try:
        return campo.input_value(timeout=1500) or ""
    except Exception:
        return ""


def valor_del_campo_coincide(leido: str, esperado: int) -> bool:
    """¿Lo que muestra el campo ('822.030,00', '82,00', '0', '') es `esperado`?

    Un campo vacío solo vale como 0. Lo lee el lector único de pesos.
    """
    texto = (leido or "").strip().strip(".,")
    if not any(c.isdigit() for c in texto):
        return esperado == 0
    return abs(a_numero(texto) - esperado) < 0.005


def escribir_valor_aceptado(campo, page: Page, aceptado: int) -> str:
    """Escribe el Valor Aceptado y comprueba lo que quedó en el campo.

    Prueba cuatro maneras, en orden, y se queda con la primera cuyo resultado
    se lee igual al valor del Excel. Si ninguna, lanza ValorAceptadoMalEscrito
    y la objeción NO se confirma: nunca se guarda un valor distinto del Excel.
    Devuelve lo que quedó escrito.
    """
    texto = str(int(aceptado))
    try:
        editable = campo.is_editable()
    except Exception:
        editable = True
    if not editable:
        # Un campo bloqueado no se deja escribir (y esperar a que se deje
        # costaría 30 s por manera): vale solo si ya tiene el valor.
        leido = _leer_campo(campo)
        if valor_del_campo_coincide(leido, aceptado):
            return leido
        _screenshot_debug(page, f"aceptado_bloqueado_{texto}")
        raise ValorAceptadoMalEscrito(
            f"El campo 'Aceptado' está bloqueado y dice {leido!r}, no {texto}. "
            "No confirmo esta objeción."
        )

    def _de_una_vez() -> None:
        campo.fill(texto)

    def _pegado() -> None:
        campo.press("Control+a")
        page.keyboard.insert_text(texto)

    def _tecleado_lento() -> None:
        campo.press("Control+a")
        campo.press("Delete")
        campo.type(texto, delay=150)

    def _por_js() -> None:
        # Por JS se puede escribir hasta en un campo bloqueado, y eso no se
        # guarda: solo se usa si el campo se deja editar.
        if not campo.is_editable():
            raise RuntimeError("campo bloqueado")
        campo.evaluate(_JS_PONER_VALOR, texto)

    maneras = (
        ("de una vez", _de_una_vez),
        ("pegado", _pegado),
        ("tecleado lento", _tecleado_lento),
        ("por JS", _por_js),
    )
    intentos: list[str] = []
    for nombre, escribir in maneras:
        try:
            campo.click()
            escribir()
            campo.press("Tab")
        except Exception as e:
            intentos.append(f"{nombre}: no se pudo ({type(e).__name__})")
            continue
        leido = ""
        for espera in (250, 700):  # el portal puede tardar en darle formato
            page.wait_for_timeout(espera)
            leido = _leer_campo(campo)
            if valor_del_campo_coincide(leido, aceptado):
                if nombre != "de una vez":
                    logger.info(f"  Aceptado escrito {nombre}: {leido!r}")
                return leido
        intentos.append(f"{nombre}: quedó {leido!r}")
    leido = _leer_campo(campo)
    if valor_del_campo_coincide(leido, aceptado):
        return leido  # el campo no se dejó tocar, pero ya tenía el valor
    _screenshot_debug(page, f"aceptado_mal_escrito_{texto}")
    raise ValorAceptadoMalEscrito(
        f"El campo 'Aceptado' no quedó en {texto} ({'; '.join(intentos)}). "
        "No confirmo esta objeción."
    )


def _sin_tildes_mayus(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


def _monto_en_columna(fila, es_la_columna) -> float | None:
    """El monto de la celda de `fila` cuya columna cumple `es_la_columna(título)`.

    None si no se puede leer con certeza: títulos y celdas que no cuadran en
    cantidad, o ninguna/más de una columna que cumpla. Con None no se acusa
    nada: solo se compara lo que se leyó de verdad.
    """
    try:
        titulos = fila.locator("xpath=ancestor::table[1]//th")
        celdas = fila.locator("xpath=./td")
        n = titulos.count()
        if n == 0 or n != celdas.count():
            return None
        cols = [
            i
            for i in range(n)
            if es_la_columna(_sin_tildes_mayus(titulos.nth(i).text_content() or ""))
        ]
        if len(cols) != 1:
            return None
        texto = (celdas.nth(cols[0]).text_content() or "").strip().strip(".,")
    except Exception:
        return None
    if not any(c.isdigit() for c in texto):
        return None
    return a_numero(texto)


def aceptado_en_grilla(page: Page, num_objecion: int) -> float | None:
    """Lo que la grilla muestra en 'Vl Aceptado' para la objeción N (o None)."""
    fila = _localizar_fila_objecion(page, num_objecion)
    if fila is None:
        return None
    return _monto_en_columna(fila, lambda t: "ACEPTADO" in t)


def objetado_de_fila(fila) -> float | None:
    """Lo que la fila muestra en 'Vl Glosa Inicial' (no 'Fecha Glosa Inicial')."""
    return _monto_en_columna(fila, lambda t: "GLOSA INICIAL" in t and "FECHA" not in t)


def comprobar_objetado(page: Page, fila, num_objecion: int, objetado: int) -> None:
    """Antes de contestar la objeción N, su valor objetado en el portal tiene que
    ser el del Excel.

    El «# Objeción» del Excel sale del orden del detalle en el DGH. Que ese
    orden sea el del SIMED se comprobó una sola vez (HUS557907, 14-10-2026). Si
    no lo fuera, el texto y el aceptado de una objeción quedarían en otra, y el
    portal no se daría cuenta: el total aceptado de la factura seguiría
    cuadrando con la nota crédito. Si no se puede leer, se dice y se sigue.
    """
    visto = objetado_de_fila(fila)
    if visto is None:
        logger.warning(
            f"  No pude leer 'Vl Glosa Inicial' de la objecion #{num_objecion}; sigo sin comparar."
        )
        return
    if abs(visto - objetado) < 0.005:
        logger.info(f"  ✓ objecion #{num_objecion}: objetado {a_texto(objetado)} = Excel")
        return
    _screenshot_debug(page, f"objetado_no_cuadra_{num_objecion}")
    raise ObjecionNoCuadra(
        f"La objeción #{num_objecion} en el SIMED es de {a_texto(visto)} y en el Excel "
        f"de {a_texto(objetado)}: no la contesto. ¿El orden de las objeciones no es el "
        "mismo del DGH?"
    )


def verificar_aceptado_guardado(
    page: Page, num_objecion: int, esperado: int, segundos: float = 6
) -> None:
    """Tras confirmar, compara el 'Vl Aceptado' de la grilla con el Excel.

    Espera a que la grilla se refresque (puede mostrar un rato el valor
    anterior). Si al final se lee un valor distinto, lanza ValorGuardadoErrado.
    Si no se puede leer, lo dice y sigue: no inventa un error.
    """
    deadline = time.time() + segundos
    visto: float | None = None
    recargada = False
    while True:
        visto = aceptado_en_grilla(page, num_objecion)
        if visto is not None and abs(visto - esperado) < 0.005:
            logger.info(f"  ✓ grilla: objecion #{num_objecion} quedó con aceptado {esperado}")
            return
        if time.time() >= deadline:
            if recargada or visto is None:
                break
            # 14-10-2026, HUS552402 con --rehacer: el valor SÍ quedó en
            # 115.365, pero al editar una objeción ya contestada el portal no
            # refresca la grilla y seguía mostrando el 1 de antes. Antes de
            # acusar, se recarga la pantalla y se mira otra vez.
            recargada = True
            try:
                page.reload(wait_until="networkidle")
                page.wait_for_selector("text=Respuesta Glosa Ips", timeout=10000)
            except Exception as e:
                logger.warning(f"  No pude recargar la pantalla para comprobar ({e}).")
                break
            deadline = time.time() + 3
            continue
        page.wait_for_timeout(500)
    if visto is None:
        logger.warning(
            f"  No pude leer en la grilla el aceptado de la objecion #{num_objecion}; "
            "revíselo en el portal antes del botón verde."
        )
        return
    _screenshot_debug(page, f"aceptado_guardado_errado_{num_objecion}")
    raise ValorGuardadoErrado(
        f"La objeción #{num_objecion} quedó guardada con aceptado {a_texto(visto)} y el Excel "
        f"dice {a_texto(esperado)}. No envío la factura: corríjala (a mano o con --rehacer)."
    )


def llenar_informacion_glosa(ctx, page: Page, aceptado: int, detalle: str) -> None:
    """Tab 'Información Glosa' del modal: Aceptado, NC (vacío), Detalle Respuesta.

    `ctx` es el contexto del modal (Page o Frame) devuelto por abrir_modal_objecion.
    """
    # El textarea de Detalle es el marcador del tab: como 'Información Glosa'
    # es el tab inicial del modal, la espera resuelve al instante.
    _clic_tab(ctx, page, "Información Glosa", marcador="textarea")

    # Campo Aceptado: se escribe de una vez y se comprueba lo que quedó.
    aceptado_input = _primer_visible(ctx, "input[name*='ACEPTADO' i], input[id*='ACEPTADO' i]")
    if aceptado_input is None:
        aceptado_input = ctx.locator(
            "xpath=//label[contains(., 'Aceptado')]/following::input[1]"
        ).first
    try:
        hay_campo = aceptado_input.count() > 0
    except Exception:
        hay_campo = False
    if hay_campo:
        escribir_valor_aceptado(aceptado_input, page, aceptado)
    elif aceptado:
        _screenshot_debug(page, "sin_campo_aceptado")
        raise ValorAceptadoMalEscrito(
            f"No encontré el campo 'Aceptado' y esta objeción acepta {aceptado}: no la confirmo."
        )
    else:
        logger.warning("  No encontré el campo 'Aceptado' (la objeción va en 0); sigo.")

    # Campo Nota Credito: dejar vacío (ya no van NCs).
    nc_input = ctx.locator("xpath=//label[contains(., 'Nota Credito')]/following::input[1]").first
    try:
        if nc_input.count() > 0:
            nc_input.fill("")
    except Exception:
        pass  # adorno: si falla, no pasa nada (ya no van notas crédito: solo deja el campo vacío)

    # Campo Detalle Respuesta (textarea). fill() ATÓMICO, no type char-a-char:
    # el tipeo lento se mezclaba con el campo de fecha y partía el texto.
    detalle_input = _primer_visible(
        ctx, "textarea[name*='DETALLE' i], textarea[id*='DETALLE' i], textarea"
    )
    if detalle_input is None:
        _screenshot_debug(page, "sin_textarea_detalle")
        raise RuntimeError("No encontré el textarea de 'Detalle Respuesta' en el modal.")
    if len(detalle) > MAX_DETALLE:
        raise TextoCortado(
            f"El texto tiene {len(detalle)} caracteres y el robot no escribe más de "
            f"{MAX_DETALLE}: no confirmo esta objeción. Hay que acortarlo en el Excel."
        )
    detalle_input.fill(detalle)
    comprobar_texto_escrito(detalle_input, detalle)

    # Fecha Respuesta IPS (OBLIGATORIO — rojo si queda vacío). Se setea AL FINAL
    # y de forma atómica, sólo si está vacío.
    _setear_fecha_respuesta(ctx, page)


def _buscar_en_frames(page: Page, ctx, selector: str):
    """Primer locator VISIBLE que matchea `selector`, probando primero `ctx`
    y luego todos los frames (por si hay un iframe anidado)."""
    contextos = [ctx] + [f for f in page.frames if f is not ctx]
    for c in contextos:
        cand = _primer_visible(c, selector)
        if cand is not None:
            return cand
    return None


def _ya_tiene_soportes(ctx) -> bool:
    """True si la grilla 'Soportes' del modal ya tiene archivos cargados.

    Los soportes existentes aparecen con estado 'Activo' en la tabla; en una
    objeción pendiente esa tabla está vacía.
    """
    try:
        if ctx.locator("text=Activo").count() > 0:
            return True
    except Exception:
        pass  # adorno: si falla, no pasa nada (si no se puede mirar, sube los soportes como en una nueva)
    return False


def _cerrar_popup_forzado(page: Page) -> None:
    """Cierra a la fuerza el popup de respuesta si quedó colgado abierto
    (con la X del popup o Escape), para no bloquear la objeción siguiente."""
    for sel in (
        "#gxp0_b .close",
        "#gxp0_b .gx-popup-close",
        "div.gx-popup .close",
        "div.gx-popup img[onclick*='close' i]",
        "[id^='gxp'] .close",
    ):
        try:
            b = page.locator(sel).first
            if b.count() > 0 and b.is_visible():
                b.click(timeout=1500)
                page.wait_for_timeout(500)
                break
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba la X siguiente)
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    except Exception:
        pass  # adorno: si falla, no pasa nada (cerrar la ventanita a la fuerza)


# «Iniciar subida», de la forma de antes a la de ahora. El 09-11-2026 el
# cargador de soportes del SIMED mostró ese botón sin letrero: un cuadrito azul
# con title «Iniciar subida» y la clase «btn btn-primary start» (volcado de
# Yesid, HUS523897). Con el letrero solamente, este robot ya había avisado el
# 19-10 «Sin botón 'Iniciar subida' visible» en las 4 objeciones de la
# HUS564583, y no se supo si los PDF subieron. El robot de las notas lo pulsa
# con `.fileupload-buttonbar .start` desde ese día (5 notas del acta 910).
SELECTORES_INICIAR_SUBIDA = (
    "button:has-text('Iniciar subida'), a:has-text('Iniciar subida')",
    "button[title='Iniciar subida']:not([disabled])",
    "button.start:not([disabled])",
    ".fileupload-buttonbar .start",
)


def boton_iniciar_subida(page: Page, ctx):
    """El primer «Iniciar subida» visible, con o sin letrero; None si no hay."""
    for selector in SELECTORES_INICIAR_SUBIDA:
        boton = _buscar_en_frames(page, ctx, selector)
        if boton is not None:
            logger.info(f"  «Iniciar subida»: {selector}")
            return boton
    return None


def subir_soportes_modal(ctx, page: Page, archivos: list[Path]) -> str:
    """Tab 'Soportes' del modal: sube los archivos SÓLO si la objeción aún no
    tiene soportes (no re-sube ni duplica los ya cargados).

    Devuelve "" si subieron (o ya estaban, o no había qué subir) y, si no, el
    motivo. Antes no devolvía nada: con «Iniciar subida» sin responder, la
    objeción se guardaba sin soportes y la factura salía OK (A2, 27-11-2026;
    el 19-10 le pasó a la HUS564583 y no se supo si los PDF subieron).
    """
    if not archivos:
        return ""
    _clic_tab(ctx, page, "Soportes")
    page.wait_for_timeout(600)

    if _ya_tiene_soportes(ctx):
        logger.info("  esta objeción ya tiene soportes cargados → no re-subo")
        return ""

    # El <input type=file> puede estar en ctx o en un iframe anidado.
    file_input = None
    for c in [ctx] + [f for f in page.frames if f is not ctx]:
        loc = c.locator("input[type='file']")
        try:
            if loc.count() > 0:
                file_input = loc.first
                break
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba el marco siguiente; si en ninguno está, se dice abajo)
    if file_input is None:
        _screenshot_debug(page, "sin_input_file_soportes")
        logger.warning("  No encontré el input de archivos en el tab Soportes; sigo sin soportes.")
        return "no encontré el campo de archivos en «Soportes»"
    file_input.set_input_files([str(p) for p in archivos])
    page.wait_for_timeout(1000)

    motivo = ""
    btn_iniciar = boton_iniciar_subida(page, ctx)
    if btn_iniciar is not None:
        try:
            btn_iniciar.click(timeout=5000)
        except PlaywrightTimeout as e:
            motivo = f"«Iniciar subida» no se dejó oprimir: {str(e).splitlines()[0]}"
            logger.warning(f"  {motivo}. Los soportes pueden no haber subido.")
    else:
        logger.warning("  Sin botón 'Iniciar subida' visible; intento seguir.")
        motivo = "no vi el botón «Iniciar subida»"

    # Esperar a que terminen las barras de progreso.
    deadline = time.time() + (5 + 4 * len(archivos))
    while time.time() < deadline:
        en_progreso = 0
        for c in [ctx] + [f for f in page.frames if f is not ctx]:
            try:
                en_progreso += c.locator(".progress-bar:not([aria-valuenow='100'])").count()
            except Exception:
                pass  # adorno: si falla, no pasa nada (si no se puede contar en un marco, cuenta en los otros)
        if en_progreso == 0:
            break
        page.wait_for_timeout(500)

    # 'Agregar' (rojo) — texto EXACTO para no agarrar 'Agregar archivos...'.
    btn_agregar = _buscar_en_frames(page, ctx, "button:text-is('Agregar'), input[value='Agregar']")
    if btn_agregar is not None:
        try:
            btn_agregar.click(timeout=5000)
            page.wait_for_timeout(500)
        except PlaywrightTimeout:
            logger.warning("  No pude clickear 'Agregar' del modal de soportes.")
            motivo = motivo or "«Agregar» no se dejó oprimir"
    return motivo


def _hay_caracteres_especiales(page: Page, ctx) -> bool:
    for c in [ctx] + [f for f in page.frames if f is not ctx]:
        try:
            err = c.locator("text=caracteres especiales").first
            if err.count() > 0 and err.is_visible():
                return True
        except Exception:
            continue  # adorno: si falla, no pasa nada (prueba el marco siguiente)
    return False


def _settle_post_confirmacion(page: Page) -> None:
    """Settle corto tras el cierre del popup: GeneXus dispara un XHR que
    refresca la grilla (badge 'Contestado'). 400ms cubren ese repaint —
    antes había 400ms acá + 800ms más en el loop de procesar_factura.
    (networkidle no sirve de señal: es sticky por navegación y la grilla se
    refresca por XHR, devolvería al instante sin esperar nada.)"""
    page.wait_for_timeout(400)


def _dump_botones(page: Page, etiqueta: str) -> None:
    """Lista los botones visibles de todos los frames (para descubrir un 2do
    confirm u otros diálogos) en un .txt de diagnóstico."""
    out_dir = Path("debug_screenshots")
    out_dir.mkdir(exist_ok=True)
    ruta = out_dir / f"{time.strftime('%H%M%S')}_botones_{etiqueta}.txt"
    lineas: list[str] = []
    for fr in page.frames:
        try:
            els = fr.locator("button, input[type='button'], input[type='submit'], a.btn")
            for i in range(min(els.count(), 50)):
                e = els.nth(i)
                try:
                    if not e.is_visible():
                        continue
                    txt = (e.inner_text(timeout=400) or "").strip() or (
                        e.get_attribute("value") or ""
                    )
                    eid = e.get_attribute("id") or ""
                    lineas.append(f"[{(fr.url or '')[-45:]}] '{txt[:40]}' id={eid}")
                except Exception:
                    continue  # adorno: si falla, no pasa nada (solo es el volcado de diagnóstico)
        except Exception:
            continue  # adorno: si falla, no pasa nada (solo es el volcado de diagnóstico)
    try:
        ruta.write_text("\n".join(lineas), encoding="utf-8")
        logger.info(f"  Botones visibles → {ruta}")
    except Exception:
        pass  # adorno: si falla, no pasa nada (solo es el volcado de diagnóstico)


def confirmar_modal(ctx, page: Page) -> None:
    """Click 'Confirmar' del modal y ESPERA a que el portal guarde y cierre.

    Clave: NO cerramos el popup a la fuerza apenas vence un timeout corto —
    eso abortaba el guardado y dejaba la glosa pendiente. Esperamos con
    wait_for(state='hidden') sobre el iframe, que despierta en el MISMO
    instante en que el portal lo cierra (el polling anterior de 400ms perdía
    hasta 400ms por redondeo, más 1200ms de sleep fijo antes de empezar).

    Presupuesto total: 25s como siempre, en dos fases (5s + 20s) con un
    chequeo de la validación de 'caracteres especiales' entre medio para
    fallar rápido si el portal rechazó el texto.
    """
    # Volver a 'Información Glosa' para asegurar que el Confirmar guarda el form.
    # (Si ya estamos en ese tab — siempre en --sin-soportes — es instantáneo.)
    _clic_tab(ctx, page, "Información Glosa", marcador="textarea")
    btn = _buscar_en_frames(
        page,
        ctx,
        "input#BTNTRN_ENTER, input[type='button'][value='Confirmar'], button:text-is('Confirmar')",
    )
    if btn is None:
        _screenshot_debug(page, "modal_sin_confirmar")
        raise RuntimeError("No encontré el botón 'Confirmar' del modal.")
    btn.click(timeout=6000)

    popup = page.locator("iframe#gxp0_ifrm").first
    # Fase 1: caso feliz — el portal cierra en 200-500ms.
    try:
        popup.wait_for(state="hidden", timeout=5000)
        _settle_post_confirmacion(page)
        return
    except PlaywrightTimeout:
        pass  # adorno: no es un fallo (si no cerró en 5 s, se mira la validación y se espera más)

    # Sigue abierto a los 5s: ¿la validación del portal rechazó el texto?
    if _hay_caracteres_especiales(page, ctx):
        _screenshot_debug(page, "validacion_texto_rechazada")
        raise RuntimeError(
            "El portal rechazó el texto por 'caracteres especiales' (revisar sanitización)."
        )

    # Fase 2: resto del presupuesto para guardados lentos del portal.
    try:
        popup.wait_for(state="hidden", timeout=20000)
        _settle_post_confirmacion(page)
        return
    except PlaywrightTimeout:
        pass  # adorno: no es un fallo (si no cerró en 25 s, abajo se dice que NO se guardó)

    # No cerró en 25s → diagnóstico + cierre forzado; la objeción NO se guardó.
    _dump_botones(page, "modal_no_cierra")
    _screenshot_debug(page, "modal_no_cierra")
    _cerrar_popup_forzado(page)
    raise RuntimeError(
        "El modal no cerró tras Confirmar en 25s — la objeción NO se guardó "
        "(ver el dump de botones por si hay un 2do confirm)."
    )


def confirmar_form_principal(page: Page) -> None:
    """Click 'Confirmar' de la pantalla 'Glosas Factura' (debajo de la grilla)."""
    page.locator(
        "button:has-text('Confirmar'):visible, input[type='button'][value='Confirmar']:visible"
    ).first.click(timeout=8000)
    page.wait_for_load_state("networkidle")


# Lo que el diálogo de mensajes muestra ANTES de pintar el mensaje: solo el
# título de la ventana. Leerlo y cortar ahí dejó el piloto del 14-10-2026
# reportado como «MENSAJE: Información», sin saber si el portal había dicho
# «Registro completado» o «glosas pendientes».
_SOLO_TITULO = {"INFORMACION", "MENSAJE", "MENSAJES", "ADVERTENCIA", "AVISO"}


def _es_solo_titulo(texto: str) -> bool:
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.upper().replace(":", " ").split()) in _SOLO_TITULO


def leer_mensaje_portal(page: Page, segundos: float = 14) -> str:
    """Texto del diálogo de mensajes del portal tras el botón verde.

    Espera a que el texto tenga algo más que el título de la ventana y deje de
    cambiar (dos lecturas iguales seguidas), porque el portal pinta primero el
    título y después el mensaje. Si al vencer el plazo solo se vio el título,
    devuelve ese título (así el estado sigue siendo MENSAJE y no un falso OK).
    El chequeo de URL sobre page.frames es local (sin roundtrip): el poll es
    barato y arranca de inmediato.
    """
    deadline = time.time() + segundos
    anterior = ""
    while time.time() < deadline:
        fr = next((f for f in page.frames if "mensaje" in (f.url or "")), None)
        if fr is not None:
            try:
                texto = (fr.locator("body").inner_text(timeout=1500) or "").strip()
            except Exception:
                texto = ""
            if texto and texto == anterior and not _es_solo_titulo(texto):
                return texto
            if texto:
                anterior = texto
        page.wait_for_timeout(250)
    return anterior


def enviar_finalizar(
    page: Page,
    factura_corta: str,
    evidencias_dir: Path | None = None,
) -> str:
    """Click botón verde de la grilla (igual que las NCs) y valida el OK del portal."""
    ir_a_respuesta_glosa_web(page)
    filtrar_por_factura(page, factura_corta)
    fila = page.locator(f"tr:has-text('{factura_corta}')").first
    fila.wait_for(state="visible", timeout=8000)
    boton_verde = fila.locator(
        "a:has(img[src*='ActionExportFile2']), img[src*='ActionExportFile2'], "
        "a:has(img[title*='Enviar' i]), img[title*='Enviar' i], "
        "a:has(img[title*='Finalizar' i]), img[title*='Finalizar' i]"
    ).first
    boton_verde.wait_for(state="visible", timeout=5000)
    boton_verde.click()

    texto_msg = leer_mensaje_portal(page)
    logger.info(f"  Mensaje del portal: {' '.join(texto_msg.split())[:200] or '(ninguno)'}")

    if not texto_msg:
        _screenshot_debug(page, f"sin_dialogo_final_{factura_corta}")
        # Sin diálogo no tenemos confirmación textual; igual dejamos evidencia
        # del estado de la grilla para que el usuario pueda revisar.
        _screenshot_evidencia(page, factura_corta, evidencias_dir, sufijo="sin_dialogo")
        # Antes era OK_SIN_DIALOGO, y el radicador la daba por RADICADA porque
        # llevaba «OK» (A2, 27-11-2026).
        aviso_radicacion(
            logger,
            factura_corta,
            "leer lo que contestó el portal al botón verde",
            "no mostró ningún mensaje",
        )
        return NO_CONFIRMADA

    estado = clasificar_mensaje_final(texto_msg)

    # Pantallazo de evidencia ANTES de cerrar el diálogo: así el mensaje del
    # portal ("Registro completado") queda capturado dentro de la imagen.
    if estado == "OK":
        _screenshot_evidencia(page, factura_corta, evidencias_dir)
    elif estado.startswith(("FALTA_NC", "NC_NO_CUADRA")):
        logger.warning(
            "  Esta factura acepta valor: la nota crédito va en la misma pantalla, en "
            "«Nota Credito Rta Glosa» con «Soportes NC». Cárguela con "
            "cargar_soportes_simed.py --pantalla rta-glosa."
        )

    # Confirmar/cerrar el diálogo de mensaje.
    for fr in page.frames:
        try:
            b = fr.locator(
                "button:has-text('Confirmar'), button:has-text('Aceptar'), "
                "button:has-text('OK'), input[value='Confirmar']"
            ).first
            if b.count() > 0 and b.is_visible():
                b.click(timeout=2000)
                page.wait_for_timeout(500)
                break
        except Exception:
            continue  # adorno: si falla, no pasa nada (el estado ya se leyó: solo cierra el mensaje)

    return estado


# «El valor reportado por el CUV ante el Ministerio de Salud 0.00, no
# corresponde al valor aceptado 1.00»: lo dijo el portal el 14-10-2026 a las
# dos facturas que aceptaban valor y no tenían la nota crédito cargada.
_RE_CUV_VS_ACEPTADO = re.compile(
    r"VALOR REPORTADO POR EL CUV\D*?(\d[\d.,]*).*?VALOR ACEPTADO\D*?(\d[\d.,]*)", re.S
)


def clasificar_mensaje_final(texto_msg: str) -> str:
    """El estado del reporte según lo que contestó el portal al botón verde."""
    up = (texto_msg or "").upper()
    # Éxito = "Registro completado/completo", "respuesta cargada", "exitoso",
    # "guardado". Aceptamos la raíz COMPLET* (cubre completo/completado/
    # completada) pero excluimos INCOMPLET* para no clasificar un error de
    # "datos incompletos" como OK. Así la evidencia se dispara con cualquier
    # variante de la redacción de éxito del portal.
    es_ok = "INCOMPLET" not in up and any(
        k in up for k in ("CARGAD", "COMPLET", "EXITOS", "GUARDAD", "REGISTRO COMPLET")
    )
    if es_ok:
        return "OK"
    resumen = " ".join((texto_msg or "").split())
    m = _RE_CUV_VS_ACEPTADO.search(up)
    if m:
        cuv = a_numero(m.group(1).strip(".,"))
        aceptado = a_numero(m.group(2).strip(".,"))
        if cuv == 0:
            return f"FALTA_NC: el portal no ve la nota crédito (aceptado {a_texto(aceptado)}). {resumen[:140]}"
        return (
            f"NC_NO_CUADRA: nota por {a_texto(cuv)} y aceptado {a_texto(aceptado)}. {resumen[:140]}"
        )
    if "PENDIENTE" in up:
        return f"PENDIENTES: {texto_msg[:140]}"
    return f"MENSAJE: {texto_msg[:160]}"


# ─── Driver principal ───────────────────────────────────────────────────────


def procesar_factura(
    page: Page,
    factura_corta: str,
    factura_larga: str,
    objeciones: list[dict],
    archivos_soportes: list[Path],
    rehacer: bool = False,
    max_obj: int = 0,
    subir_soportes: bool = True,
    evidencias_dir: Path | None = None,
) -> dict:
    """Procesa UNA factura: filtra, abre, loop objeciones, confirma, envia."""
    a_procesar = objeciones[:max_obj] if max_obj and max_obj > 0 else objeciones
    reg = {"factura": factura_larga, "objeciones": len(a_procesar), "estado": "", "detalle": ""}
    respondidas = 0
    omitidas = 0
    fallidas: list[int] = []
    valor_errado: list[int] = []
    no_cuadra: list[int] = []
    texto_cortado: list[int] = []
    # Las objeciones que se guardaron sin poder confirmar sus soportes (A2, 27-11-2026).
    sin_soportes: list[int] = []
    try:
        ir_a_respuesta_glosa_web(page)
        filtrar_por_factura(page, factura_corta)
        abrir_factura(page, factura_corta)

        for idx, ob in enumerate(a_procesar):
            # Hasta 2 intentos por objeción: el portal a veces tarda/cuelga de
            # forma intermitente (no abre el modal o no cierra en 25s). Un
            # reintento recupera la mayoría sin dejar cleanup manual.
            ok = False
            no_en_portal = False
            for intento in range(2):
                try:
                    res = abrir_modal_objecion(
                        page, ob["num"], rehacer, objetado=ob.get("objetado")
                    )
                    if res == "YA_CONTESTADA":
                        omitidas += 1
                        logger.info(
                            f"  objecion #{ob['num']}: ya contestada → omito (usá --rehacer para pisarla)"
                        )
                        ok = True
                        break
                    sufijo = "" if intento == 0 else f" (reintento {intento})"
                    logger.info(
                        f"  → objecion #{ob['num']}{sufijo} (aceptado={ob['aceptado']}, detalle {len(ob['detalle'])} chars)"
                    )
                    ctx = res
                    llenar_informacion_glosa(ctx, page, ob["aceptado"], ob["detalle"])
                    motivo_soportes = ""
                    if subir_soportes:
                        motivo_soportes = subir_soportes_modal(ctx, page, archivos_soportes)
                    confirmar_modal(ctx, page)
                    if ob["aceptado"]:
                        verificar_aceptado_guardado(page, ob["num"], ob["aceptado"])
                    respondidas += 1
                    ok = True
                    if motivo_soportes:
                        sin_soportes.append(ob["num"])
                        aviso_radicacion(
                            logger,
                            factura_larga,
                            f"subir los soportes de la objeción #{ob['num']}",
                            motivo_soportes,
                        )
                    # Sin sleep extra: confirmar_modal ya hace el settle del
                    # refresh de la grilla (_settle_post_confirmacion).
                    break
                except ValorGuardadoErrado as e:
                    # Ya quedó guardada: un reintento la vería «ya contestada»
                    # y la daría por buena. Se marca y la factura no se envía.
                    logger.error(f"  ✗ {e}")
                    valor_errado.append(ob["num"])
                    ok = True  # no reintentar; se cuenta abajo como errada
                    break
                except ObjecionNoCuadra as e:
                    # Otro valor objetado: contestarla dejaría la respuesta en la
                    # objeción equivocada. Ni se abre ni se reintenta.
                    logger.error(f"  ✗ {e}")
                    no_cuadra.append(ob["num"])
                    ok = True
                    break
                except TextoCortado as e:
                    # El modal quedó abierto sin confirmar: se cierra sin
                    # guardar. Reintentar daría lo mismo.
                    logger.error(f"  ✗ objecion #{ob['num']}: {e}")
                    texto_cortado.append(ob["num"])
                    _cerrar_popup_forzado(page)
                    page.wait_for_timeout(600)
                    ok = True
                    break
                except ObjecionNoEnGrilla as e:
                    # No existe en el portal: no tiene sentido reintentar.
                    logger.info(f"  objecion #{ob['num']}: {e}")
                    no_en_portal = True
                    break
                except Exception as e:
                    logger.warning(
                        f"  intento {intento + 1} de objecion #{ob['num']} falló: {type(e).__name__}: {e}"
                    )
                    _cerrar_popup_forzado(page)
                    page.wait_for_timeout(800)
            if not ok and not no_en_portal:
                fallidas.append(ob["num"])
                logger.error(f"  ✗ objecion #{ob['num']} falló tras 2 intentos.")
                _screenshot_debug(page, f"error_obj_{ob['num']}")
                _cerrar_popup_forzado(page)
                page.wait_for_timeout(600)
            if no_en_portal:
                # La numeración del portal es continua (1..N): si la #k no está
                # en la grilla, las siguientes tampoco van a estar. Cortar aquí
                # evita escanear la grilla completa por cada fila sobrante de un
                # Excel sobre-aprovisionado.
                sobrantes = len(a_procesar) - idx - 1
                if sobrantes:
                    logger.info(
                        f"  descarto las {sobrantes} filas restantes del Excel "
                        f"(la grilla no llega a la objecion #{ob['num']})."
                    )
                break

        if valor_errado or no_cuadra or texto_cortado:
            # La factura queda sin enviar, y el reporte dice TODO lo que la
            # frenó. VALOR_ERRADO manda: esa objeción ya quedó guardada mal y
            # en la corrida siguiente saldría «ya contestada» si no se usa
            # --rehacer (revisión del 19-10-2026).
            if valor_errado:
                reg["estado"] = "VALOR_ERRADO"
            elif no_cuadra:
                reg["estado"] = "OBJECION_NO_CUADRA"
            else:
                reg["estado"] = "TEXTO_CORTADO"
            partes = []
            if valor_errado:
                partes.append(
                    f"objeciones {valor_errado} quedaron con otro valor aceptado en el portal "
                    "(corregirlas a mano o con --rehacer)"
                )
            if no_cuadra:
                partes.append(f"objeciones {no_cuadra} con otro valor objetado en el SIMED")
            if texto_cortado:
                partes.append(f"objeciones {texto_cortado} con el texto cortado por el portal")
            if fallidas:
                partes.append(f"objeciones {fallidas[:10]} fallaron")
            reg["detalle"] = "no se envió: " + "; ".join(partes) + f"; {respondidas} respondidas"
            return reg

        if respondidas == 0:
            reg["estado"] = "SIN_PENDIENTES" if not fallidas else "ERROR"
            reg["detalle"] = f"{omitidas} ya contestadas" + (
                f", {len(fallidas)} fallaron: {fallidas[:10]}" if fallidas else ""
            )
            logger.info(
                f"  {factura_larga}: respondidas=0, omitidas={omitidas}, fallidas={len(fallidas)}."
            )
            return reg

        if rehacer and fallidas:
            # Con --rehacer, una objeción que no se pudo reescribir conserva su
            # respuesta vieja, y el botón verde la mandaría así.
            reg["estado"] = "ERROR"
            reg["detalle"] = (
                f"no se envió: con --rehacer no se pudieron reescribir {fallidas[:10]}; "
                f"{respondidas} respondidas"
            )
            return reg

        # En piloto parcial (--max-obj) no finalizamos: faltarían objeciones y
        # el botón verde sólo avisaría 'glosas pendientes'.
        if max_obj and max_obj > 0:
            reg["estado"] = "PILOTO_PARCIAL"
            reg["detalle"] = f"{respondidas} respondidas de {max_obj} (sin finalizar)" + (
                f", {len(fallidas)} fallaron: {fallidas}" if fallidas else ""
            )
            logger.info(f"  ✓ piloto parcial: {respondidas} respondidas, {len(fallidas)} fallaron.")
            return reg

        # Finalizar SÓLO si respondimos algo nuevo.
        try:
            confirmar_form_principal(page)
        except Exception as e:
            logger.warning(f"  (Confirmar del form principal no aplicó: {e})")
        estado = enviar_finalizar(page, factura_corta, evidencias_dir=evidencias_dir)
        detalle = f"{respondidas} respondidas, {omitidas} omitidas" + (
            f", {len(fallidas)} fallaron: {fallidas[:10]}" if fallidas else ""
        )
        if estado == NO_CONFIRMADA:
            detalle = (
                "se oprimió el botón verde y el portal no dijo nada: mírela en el SIMED "
                f"antes de volver a correrla; {detalle}"
            )
        if sin_soportes:
            # El portal pudo decir «Registro completado»; sin confirmar que subieran
            # los soportes de esas objeciones, no se da por enviada (A2, 27-11-2026).
            cuales = ", ".join(f"#{n}" for n in sin_soportes[:10])
            detalle += f"; objeciones {cuales} sin confirmar que subieran sus soportes: mírelas en el SIMED"
            if estado == "OK":
                estado = NO_CONFIRMADA
        reg["estado"] = estado
        reg["detalle"] = detalle
    except FacturaNoPendiente as e:
        reg["estado"] = "NO_PENDIENTE"
        reg["detalle"] = str(e)
        logger.info(f"  ⏭ {factura_larga}: {e}")
    except Exception as e:
        reg["estado"] = "ERROR"
        reg["detalle"] = f"{type(e).__name__}: {e} (respondidas={respondidas}, omitidas={omitidas})"
        logger.error(f"  ✗ {factura_larga}: {reg['detalle']}")
        _screenshot_debug(page, f"error_{factura_corta}")
    return reg


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Carga masiva de respuestas a glosas en SIMED (item por item).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--excel",
        type=Path,
        required=True,
        help="Excel con respuestas (de extraer_respuestas_glosa.py).",
    )
    parser.add_argument(
        "--soportes-glosa",
        type=Path,
        default=None,
        help="Carpeta con HUS<factura>.pdf (Trámite/Respuesta). No requerida con --sin-soportes.",
    )
    parser.add_argument(
        "--indice",
        type=Path,
        default=None,
        help="TXT con rutas <ruta_share>\\HUS<factura>. Si se omite, se usa --carpeta-share o se sube sólo el Trámite.",
    )
    parser.add_argument(
        "--carpeta-share",
        type=Path,
        default=None,
        help="Carpeta del share con los soportes de la factura (HC/HEV/HAM). "
        "Útil para piloto sin tener el indice TXT armado.",
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument(
        "--solo", type=str, help="Procesar solo esta factura (HUS... o número corto)."
    )
    grupo.add_argument(
        "--todas", action="store_true", help="Procesar todas las facturas del Excel."
    )
    parser.add_argument(
        "--con-cabeza", action="store_true", help="Mostrar el browser (no headless)."
    )
    parser.add_argument(
        "--rehacer",
        action="store_true",
        help="Rehacer objeciones YA contestadas (por defecto se omiten para no re-subir soportes).",
    )
    parser.add_argument(
        "--max-obj",
        type=int,
        default=0,
        help="Procesar como mucho N objeciones por factura (0 = todas). Útil para pilotos rápidos.",
    )
    parser.add_argument(
        "--sin-soportes",
        action="store_true",
        help="NO subir soportes: sólo carga la respuesta (texto + fecha) y confirma. "
        "Mucho más rápido y evita que la subida trabe el cierre del modal.",
    )
    parser.add_argument("--lento", action="store_true", help="Slow-motion 300ms (debug).")
    parser.add_argument("--reporte", type=Path, default=Path("reporte_glosa.csv"))
    parser.add_argument("--log", type=Path, default=None)
    parser.add_argument(
        "--evidencias-dir",
        type=Path,
        default=Path("evidencias_glosa"),
        help="Carpeta donde se guardan pantallazos de evidencia por factura "
        "(capturados con el dialogo 'Respuesta cargada' del portal visible). "
        "Default: evidencias_glosa/.",
    )
    parser.add_argument(
        "--sin-evidencias",
        action="store_true",
        help="Desactiva la captura de pantallazos de evidencia por factura.",
    )
    args = parser.parse_args()
    setup_logging(args.log)

    if not args.sin_soportes and args.soportes_glosa is None:
        parser.error(
            "--soportes-glosa es obligatorio (o usá --sin-soportes para no subir soportes)."
        )

    _exigir_playwright()
    user, password = cargar_credenciales()
    logger.info(f"Usuario SIMED: {user}")

    facturas = leer_excel_respuestas(args.excel)
    if args.solo:
        objetivo = normalizar_factura(args.solo)
        facturas = {k: v for k, v in facturas.items() if k == objetivo}
        if not facturas:
            logger.error(f"No hallé la factura {args.solo} en el Excel.")
            return 1

    indice: dict[str, Path] | None = None
    if args.indice is not None:
        indice = cargar_indice(args.indice)
        logger.info(f"Indice cargado: {len(indice):,} facturas mapeadas a soportes del share.")
    elif args.carpeta_share is not None:
        if not args.carpeta_share.is_dir():
            logger.error(f"--carpeta-share no es una carpeta accesible: {args.carpeta_share}")
            return 1
        logger.info(f"Carpeta share fija: {args.carpeta_share}")
    else:
        logger.warning(
            "Sin --indice ni --carpeta-share: subiré sólo el PDF de Trámite por objeción."
        )
    if args.carpeta_share is not None and args.todas:
        logger.error(
            "--carpeta-share sólo tiene sentido con --solo (1 factura). Para masivo usá --indice."
        )
        return 1
    logger.info(f"Facturas a procesar: {len(facturas)}")

    resultados: list[dict] = []

    # Reporte CSV append-as-you-go: cada factura se escribe apenas termina y
    # se flushea a disco cada 5, así un corte a mitad del masivo (Ctrl+C,
    # caída de red, kill) no pierde el progreso del registro. Antes el CSV
    # se escribía ENTERO recién al final.
    args.reporte.parent.mkdir(parents=True, exist_ok=True)
    f_rep = args.reporte.open("w", newline="", encoding="utf-8-sig")
    w_rep = csv.DictWriter(f_rep, fieldnames=["factura", "objeciones", "estado", "detalle"])
    w_rep.writeheader()
    f_rep.flush()

    def registrar(reg: dict) -> None:
        resultados.append(reg)
        w_rep.writerow(reg)
        if len(resultados) % 5 == 0:
            f_rep.flush()

    t0 = time.time()

    def _sesion_muerta(exc: Exception) -> bool:
        """True si el error indica que el browser/page/context ya no es usable."""
        msg = str(exc).lower()
        return (
            "target page, context or browser has been closed" in msg
            or "browser has been closed" in msg
            or "target closed" in msg
            or "connection closed" in msg
            or exc.__class__.__name__ == "TargetClosedError"
        )

    def _abrir_sesion(p):
        """Crea browser + context + page + login. Devuelve (browser, ctx, page)."""
        b = p.chromium.launch(headless=not args.con_cabeza, slow_mo=300 if args.lento else 0)
        c = b.new_context(accept_downloads=True)
        pg = c.new_page()
        pg.on("dialog", lambda d: d.accept())
        login(pg, user, password)
        return b, c, pg

    with sync_playwright() as p:
        browser, ctx, page = _abrir_sesion(p)
        relogins = 0
        MAX_RELOGINS = 5
        try:
            for i, (factura_corta, objeciones) in enumerate(facturas.items(), start=1):
                factura_larga = objeciones[0]["factura"]
                if args.sin_soportes:
                    archivos, avisos = [], []
                else:
                    archivos, avisos = buscar_soportes(
                        factura_corta,
                        factura_larga,
                        args.soportes_glosa,
                        indice,
                        carpeta_share_override=args.carpeta_share,
                    )
                    for a in avisos:
                        logger.warning(f"  ⚠ {a}")
                extra = (
                    " (sin soportes)"
                    if args.sin_soportes
                    else f", {len(archivos)} archivos soporte"
                )
                logger.info(
                    f"[{i}/{len(facturas)}] {factura_larga} — {len(objeciones)} objeciones{extra}"
                )
                if not args.sin_soportes and not archivos:
                    registrar(
                        {
                            "factura": factura_larga,
                            "objeciones": len(objeciones),
                            "estado": "SIN_SOPORTES",
                            "detalle": "; ".join(avisos),
                        }
                    )
                    continue

                # Hasta 2 intentos por factura: si la sesión muere a mitad de
                # camino, reabrimos browser + re-logueamos y reintentamos la
                # MISMA factura una vez antes de pasar a la siguiente.
                for sesion_intento in range(2):
                    reg = procesar_factura(
                        page,
                        factura_corta,
                        factura_larga,
                        objeciones,
                        archivos,
                        rehacer=args.rehacer,
                        max_obj=args.max_obj,
                        subir_soportes=not args.sin_soportes,
                        evidencias_dir=None if args.sin_evidencias else args.evidencias_dir,
                    )
                    if reg["estado"] == "ERROR" and _sesion_muerta(Exception(reg["detalle"])):
                        if relogins >= MAX_RELOGINS:
                            logger.error(
                                f"  ✗ Sesión perdida y ya hice {MAX_RELOGINS} re-logins; "
                                "aborto el masivo. Re-corré el comando para continuar."
                            )
                            registrar(reg)
                            raise RuntimeError("Sesión irrecuperable")
                        relogins += 1
                        logger.warning(
                            f"  ⚠ Sesión cerrada por el portal. Re-login {relogins}/{MAX_RELOGINS} "
                            f"y reintento {factura_larga}…"
                        )
                        try:
                            browser.close()
                        except Exception:
                            pass  # adorno: si falla, no pasa nada (el navegador ya estaba muerto)
                        try:
                            browser, ctx, page = _abrir_sesion(p)
                        except Exception as e:
                            # Antes la factura no se anotaba y el lote se cortaba
                            # callado (A2, 27-11-2026).
                            registrar(reg)
                            raise RuntimeError(f"no se pudo volver a entrar al SIMED: {e}") from e
                        if sesion_intento == 0:
                            continue  # reintenta la misma factura
                        # Segunda vez que muere con esta factura: se anota y se
                        # sigue con la otra, ya con la sesión nueva. Antes se
                        # quedaba fuera del reporte.
                    registrar(reg)
                    break  # éxito o fallo no-sesión: a la siguiente factura
        except RuntimeError as e:
            # El lote se cortó: lo que faltaba queda SIN_INTENTAR en el reporte, para
            # correrlo otra vez. Antes aquí había un `pass` y esas facturas, con la que
            # iba, desaparecían del reporte (A2, 27-11-2026).
            hechas = {r["factura"] for r in resultados}
            faltan = [o for o in facturas.values() if o[0]["factura"] not in hechas]
            logger.error(
                f"[RADICACION] el lote se cortó: {e}. {len(faltan)} factura(s) quedan "
                f"{SIN_INTENTAR} en el reporte: no se envió nada de ellas."
            )
            for o in faltan:
                registrar(
                    {
                        "factura": o[0]["factura"],
                        "objeciones": len(o),
                        "estado": SIN_INTENTAR,
                        "detalle": f"El robot paró ({e}) antes de llegar a esta factura. "
                        "Córrala otra vez.",
                    }
                )
        finally:
            try:
                browser.close()
            except Exception:
                pass  # adorno: si falla, no pasa nada (cerrar el navegador al final)
            f_rep.close()  # flush final: lo ya procesado queda en disco

    dur = (time.time() - t0) / 60
    logger.info(f"\nReporte: {args.reporte}")
    logger.info(f"Facturas procesadas: {len(resultados)} en {dur:.1f} min")
    from collections import Counter

    c = Counter(r["estado"] for r in resultados)
    for estado, n in c.items():
        logger.info(f"  {estado}: {n}")
    resumen_sin_confirmar(resultados, logger)
    return 0


if __name__ == "__main__":
    sys.exit(main())
