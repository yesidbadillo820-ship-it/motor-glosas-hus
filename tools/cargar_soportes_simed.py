"""cargar_soportes_simed.py — Carga masiva de soportes al portal SIMED (auditool25).

Para cada carpeta `<destino>/<GESTOR>/<NOTA>/` con los 3 archivos finales
(NC_<NE>_HUS<n>.pdf, XML_<NE>_HUS<n>.xml, CUV_<NE>_HUS<n>.json):

1. Hace login al portal una vez y mantiene la sesión. Si una factura no
   termina limpia (cualquier estado que no sea OK, YA_PROCESADA o
   FALTAN_ARCHIVOS), cierra esa sesión y vuelve a entrar antes de la
   siguiente: el 23-11-2026 la sesión trabada dio cinco YA_PROCESADA falsas.
2. Por cada factura, en 3 pasadas (el portal exige re-entrar al editor
   para persistir la NC tras subir soportes):
   - PASADA 1: filtra → abre editor (lápiz) → escribe NC → Soportes NC →
     sube los 3 archivos con «Iniciar subida» y espera verlos «Activo» →
     click Confirmar (verde) del modal.
   - PASADA 2: vuelve a la grilla → filtra → abre editor de nuevo → reescribe
     la NC (los soportes ya están subidos, no se vuelven a subir) →
     Confirmar (form principal) para PERSISTIR la NC.
   - PASADA 3: vuelve a la grilla → filtra → click botón verde
     (Enviar/Finalizar, ActionExportFile2.png) de la fila → confirma el
     popup "Registro completado".
3. Genera un reporte CSV con el estado de cada factura. Las YA_PROCESADA que
   salen después de una falla, sin un OK en medio, llevan un aviso en el
   detalle y se listan al final del resumen: se confirman en el SIMED.

DOS PANTALLAS (`--pantalla`):

    conciliadas  (la de siempre) notas de un ACTA de conciliación: «Facturas
                 Conciliadas». Desde el 09-11-2026 la nota va en la TABLA
                 «Nota Credito Conciliación Glosa» (una fila por nota, con su
                 botón de soportes): el robot la escribe en la primera fila
                 libre, nunca encima de otra nota, y si ya estaba guardada no
                 la repite. Si una factura todavía muestra la página de antes,
                 usa el campo único «Nota Credito Conciliacion».
    rta-glosa    notas de ACEPTACIÓN que salen de un trámite de objeción (la
                 médica o el auditor aceptan una glosa). Esas no aparecen en
                 «Facturas Conciliadas» (14-10-2026: «No se encontraron
                 registros»): van en «Respuesta Glosa Rad. WEB» → lápiz →
                 «Glosas Factura», campo «Nota Credito Rta Glosa» y su botón
                 «Soportes NC». Antes de tocar la nota, el robot comprueba que
                 «Valor Aceptado Resp. Glosa» del portal sea el valor de la
                 nota (del XML); si no, para con ACEPTADO_NO_CUADRA. Las
                 objeciones se responden ANTES con responder_glosas_simed.py
                 (el valor aceptado de cada una, exacto).

    py cargar_soportes_simed.py --destino "<carpeta NOTAS>" --solo 336292 ^
        --pantalla rta-glosa --con-cabeza

    Ojo: el modo rta-glosa se armó el 14-10-2026 sin haber visto el código de
    esa pantalla (solo un pantallazo). La primera corrida es un piloto de una
    nota con --con-cabeza; si no halla el campo, deja en debug_screenshots/ el
    pantallazo y la lista de campos visibles para ajustarlo.

CREDENCIALES (en variables de entorno, NO en el código):

    setx SIMED_USER 900006037
    setx SIMED_PASSWORD "<la clave del SIMED>"
    # cerrá y reabrí PowerShell para que tome las variables

DOS PORTALES (`--portal`), del mismo programa de AUDITOOL:

    simed   (el de siempre) el del Dispensario, auditool25.tool.com.co. La
            clave va solo en SIMED_USER y SIMED_PASSWORD (DS-17).
    armada  el de la Armada, armada.tool.com.co (24-11-2026: la nota 277775
            del Hospital Naval de Cartagena, acta 920). El usuario y la clave
            salen de ARMADA_USER y ARMADA_PASSWORD; si no están, el robot los
            pregunta al arrancar, la clave sin que se vea, y no los guarda en
            ningún archivo.

    py cargar_soportes_simed.py --portal armada --destino "<carpeta NOTAS>" ^
        --solo 338135 --con-cabeza --reporte "<carpeta>\\rep_piloto.csv"

    El 24-11-2026 las dos páginas de entrada eran iguales, campo por campo,
    y las dos pantallas del robot existían con el mismo nombre en los dos
    portales. El primer cargue en la Armada es un piloto de una nota con
    --con-cabeza.

USO:

    # Test inicial con UNA factura
    py cargar_soportes_simed.py ^
        --destino "C:\\notas-extraidas-v2\\documentos" ^
        --solo 309246

    # Con browser visible para debug
    py cargar_soportes_simed.py --destino ... --solo 309246 --con-cabeza

    # Cuando funcione la prueba, todas las facturas
    py cargar_soportes_simed.py ^
        --destino "C:\\notas-extraidas-v2\\documentos" ^
        --todas ^
        --reporte "C:\\notas-extraidas-v2\\05_reporte_carga_simed.csv"

INSTALACIÓN (una vez):

    py -m pip install playwright
    py -m playwright install chromium
"""

from __future__ import annotations

import argparse
import csv
import getpass
import html
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

try:
    from playwright.sync_api import (
        Page,
        TimeoutError as PlaywrightTimeout,
        sync_playwright,
    )
except ImportError:
    # Se puede importar sin playwright (pruebas, lectores); main() avisa.
    Page = object  # type: ignore[assignment,misc]
    PlaywrightTimeout = Exception  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]

PORTAL_LOGIN = "https://auditool25.tool.com.co/gamexamplelogin.aspx"
PORTAL_FACTURAS = "https://auditool25.tool.com.co/glosasfacturaconww.aspx"
PORTAL_RTA_GLOSA = "https://auditool25.tool.com.co/glosasfacturaww.aspx"
PORTAL_NOMBRE = "SIMED"

# El mismo programa (SIMED, de AUDITOOL) en dos portales. El 24-11-2026 las dos
# páginas de entrada eran iguales campo por campo (vUSERNAME, vUSERPASSWORD,
# BTNENTER, compiladas el mismo 14-10-2026), y las dos pantallas del robot
# existían con el mismo nombre en los dos: las dos pedían entrar. El portal se
# escoge con --portal (usar_portal).
PORTALES: dict[str, dict[str, str]] = {
    "simed": {
        "nombre": "SIMED",
        "base": "https://auditool25.tool.com.co",
        "usuario": "SIMED_USER",
        "clave": "SIMED_PASSWORD",
    },
    "armada": {
        "nombre": "ARMADA",
        "base": "https://armada.tool.com.co",
        "usuario": "ARMADA_USER",
        "clave": "ARMADA_PASSWORD",
    },
}

# El número de la carpeta puede venir solo (336292) o completo (NCDGH336292):
# el 14-10-2026 hubo que renombrar así los soportes de la 552402.
RE_PDF = re.compile(r"^NC_([A-Z]{0,10}\d{4,})_(HUS\d{6,12})\.pdf$", re.IGNORECASE)


def solo_digitos(nota: str) -> str:
    """«NCDGH336292» y «336292» son la misma nota."""
    return re.sub(r"\D", "", str(nota or ""))


# Reutilizar los lectores de notas (Excel/CSV/TSV) de extraer_notas_credito.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero, a_texto  # noqa: E402  (lector único de pesos)
from extraer_notas_credito import leer_notas_delimitado, leer_notas_excel  # noqa: E402

# Dónde se carga la nota, según de dónde salió.
#   conciliadas: nota de un acta de conciliación → «Facturas Conciliadas»,
#                campo «Nota Credito Conciliacion». Es el camino de siempre.
#   rta-glosa:   nota de aceptación de un trámite de objeción → NO aparece en
#                «Facturas Conciliadas» («No se encontraron registros», 14-10-
#                2026). Va en la misma pantalla de la respuesta («Respuesta
#                Glosa Rad. WEB» → lápiz → «Glosas Factura»), en «Nota Credito
#                Rta Glosa» con su botón «Soportes NC». Lo mostró Yesid ese día:
#                «EN ESA MISMA PARTE ES DONDE SE CARGARIAN ESTAS NOTAS CON LOS
#                SOPORTES». Antes de tocar la nota se comprueba que el valor
#                aceptado del portal sea el valor de la nota.
PANTALLAS: dict[str, dict[str, str]] = {
    "conciliadas": {
        "url": PORTAL_FACTURAS,
        "titulo": "Facturas Conciliadas",
        "grilla": "**/glosasfacturaconww.aspx*",
        "boton_soportes": "ultimo",
    },
    "rta-glosa": {
        "url": PORTAL_RTA_GLOSA,
        "titulo": "Respuesta a Glosas",
        "grilla": "**/glosasfacturaww.aspx*",
        "boton_soportes": "primero",
    },
}


def usar_portal(nombre: str) -> None:
    """Apunta el robot a ese portal (PORTALES): la entrada y las dos pantallas."""
    global PORTAL_LOGIN, PORTAL_FACTURAS, PORTAL_RTA_GLOSA, PORTAL_NOMBRE
    base = PORTALES[nombre]["base"]
    PORTAL_NOMBRE = PORTALES[nombre]["nombre"]
    PORTAL_LOGIN = f"{base}/gamexamplelogin.aspx"
    PORTAL_FACTURAS = f"{base}/glosasfacturaconww.aspx"
    PORTAL_RTA_GLOSA = f"{base}/glosasfacturaww.aspx"
    PANTALLAS["conciliadas"]["url"] = PORTAL_FACTURAS
    PANTALLAS["rta-glosa"]["url"] = PORTAL_RTA_GLOSA


# La etiqueta del campo en «Glosas Factura». El id del campo no se conoce
# todavía (no hay volcado del DOM de esa pantalla): por eso se busca primero
# por la etiqueta que se ve, y después por el patrón de id del de conciliación.
_RE_ETIQUETA_RTA = re.compile(r"^\s*Nota\s*Cr[eé]dito\s*Rta\.?\s*Glosa\s*$", re.IGNORECASE)
_SEL_CAMPO_RTA_POR_ID = "input[type='text'][id*='NOTCRE' i]:not([id*='CONGLO' i]):visible"

# La tabla nueva de «Facturas Conciliadas» (09-11-2026). El SIMED cambió el
# campo único «Nota Credito Conciliacion» (FCTNOTCRECONGLO) por una tabla,
# «Nota Credito Conciliación Glosa», con una fila por nota y un botón de
# soportes en cada fila. El piloto de la nota 337442 (acta 910) se paró por eso
# con TIMEOUT, antes de escribir nada. Los nombres salen del volcado que hizo
# Yesid en el PC, en la HUS404136:
#   input FCTNCNRO_0001 … _0005        la nota de cada fila
#   img   vCSOPORTES_0001 … _0005      el botón de soportes de esa fila
#   span  Gridlevel1Container_NewRow   «[Nueva fila]»
# La ventanita de soportes ahora es la misma de la respuesta de glosa («Cargar
# Soportes Rta IPS»): lo agregado se queda en cola hasta «Iniciar subida».
_SEL_NOTA_TABLA = "input[id^='FCTNCNRO_']"
_SEL_NUEVA_FILA = "#Gridlevel1Container_NewRow, a.gx_newrow"


def _sel_nota_fila(sufijo: str) -> str:
    return f"#FCTNCNRO_{sufijo}"


def _sel_soportes_fila(sufijo: str) -> str:
    return f"#vCSOPORTES_{sufijo}"


class NotaConOtroNumero(Exception):
    """Una fila ya tiene esta nota, pero escrita distinto («337442» donde va
    «NCDGH337442»). No se reusa (el CUV no le cuadra) ni se borra sola: borrar
    una fila guardada lo decide quien está en el portal."""

    def __init__(self, sufijo: str, valor: str, nota: str):
        self.sufijo, self.valor, self.nota = sufijo, valor, nota
        if nota.isdigit():
            # La fila tiene el número completo y el robot no lo encontró.
            que_hacer = (
                f"El robot no halló el número completo en el XML de la carpeta: revise "
                f"que el XML diga «{valor}» y vuelva a correr el robot."
            )
        else:
            que_hacer = (
                f"El portal la necesita como «{nota}». Bórrela a mano con la X de esa "
                f"fila, confirme, y vuelva a correr el robot."
            )
        super().__init__(f"La fila {sufijo} ya tiene la nota escrita como «{valor}». {que_hacer}")


@dataclass(frozen=True)
class FilaNota:
    """Una fila de la tabla de notas: su número (0001…) y lo que tiene escrito."""

    sufijo: str
    valor: str
    editable: bool


def escoger_fila(filas: list[FilaNota], nota: str) -> tuple[str, bool] | None:
    """En qué fila va la nota: (sufijo, ya_estaba).

    - Si alguna fila ya tiene ESTA nota, escrita igual (una corrida anterior
      la guardó), esa: no se escribe otra vez, para no duplicarla.
    - Si una fila tiene la misma nota escrita DISTINTO («337442» donde va
      «NCDGH337442»), se para con `NotaConOtroNumero`: el CUV no le cuadra a
      esa fila, y borrarla lo decide una persona.
    - Si no, la primera fila vacía que se deje escribir.
    - Si no hay ninguna, None: hay que pedir «[Nueva fila]».

    Nunca se escribe encima de una fila que tiene OTRA nota.
    """
    objetivo = nota.strip().upper()
    digitos = solo_digitos(nota)
    for f in filas:
        valor = f.valor.strip().upper()
        if not valor:
            continue
        if valor == objetivo:
            return f.sufijo, True
        if digitos and solo_digitos(valor) == digitos:
            raise NotaConOtroNumero(f.sufijo, f.valor.strip(), objetivo)
    for f in filas:
        if not f.valor.strip() and f.editable:
            return f.sufijo, False
    return None


logger = logging.getLogger("cargar_simed")


# ─── Setup ──────────────────────────────────────────────────────────────────


def setup_logging(log_file: Path | None = None) -> None:
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def _lo_que_falta_guardado(user: str, password: str, nombre: str) -> str:
    """El aviso antes de preguntar: dice cuál de los dos falta.

    26-11-2026, Armada: la clave estaba guardada y faltaba el usuario, y el
    aviso decía «No encontré guardados el usuario y la clave». Parecía que la
    clave guardada no se iba a usar, y sí se usó.
    """
    if not user and not password:
        return (
            f"No encontré guardados el usuario y la clave del portal {nombre}.\n"
            "Escríbalos ahora. La clave no se ve al escribirla y no se guarda en ningún archivo."
        )
    if not user:
        return (
            f"No encontré guardado el usuario del portal {nombre}. La clave sí está "
            "guardada, y se usa esa.\nEscriba el usuario. No se guarda en ningún archivo."
        )
    return (
        f"No encontré guardada la clave del portal {nombre}. El usuario sí está "
        "guardado, y se usa ese.\nEscriba la clave. No se ve al escribirla y no se guarda "
        "en ningún archivo."
    )


def cargar_credenciales(portal: str = "simed", preguntar: bool | None = None) -> tuple[str, str]:
    """El usuario y la clave del portal, de sus variables de entorno.

    En el SIMED van solo en las variables (DS-17). En el de la Armada, si
    faltan y hay una ventana, se preguntan al arrancar: la clave sin que se
    vea, y ninguno de los dos se guarda en ningún archivo.
    """
    conf = PORTALES[portal]
    user = os.environ.get(conf["usuario"], "").strip()
    password = os.environ.get(conf["clave"], "").strip()
    if user and password:
        return user, password
    if preguntar is None:
        preguntar = portal != "simed" and bool(sys.stdin and sys.stdin.isatty())
    if preguntar:
        print(f"\n{_lo_que_falta_guardado(user, password, conf['nombre'])}")
        try:
            if not user:
                user = input("  Usuario: ").strip()
            if not password:
                password = getpass.getpass("  Clave: ").strip()
        except (EOFError, KeyboardInterrupt):
            password = ""
        if user and password:
            return user, password
    # El SIMED, con el mensaje de siempre; el usuario de otro portal no se escribe aquí.
    usuario = "900006037" if portal == "simed" else "<usuario>"
    sys.stderr.write(
        "ERROR: faltan credenciales. Setealas con:\n"
        f"    setx {conf['usuario']} {usuario}\n"
        f"    setx {conf['clave']} <tu_password>\n"
        "Después cerrá y reabrí PowerShell.\n"
    )
    sys.exit(2)


# ─── Búsqueda de carpetas ───────────────────────────────────────────────────


def cargar_lista_notas(ruta: Path) -> set[str]:
    """Lee un Excel/CSV/TSV con la columna NOTA CREDITO y devuelve el set de notas.

    Sirve para procesar SÓLO las notas de un lote nuevo, sin re-escanear las
    que ya están en la carpeta destino de corridas anteriores.
    """
    suf = ruta.suffix.lower()
    if suf in (".xlsx", ".xlsm"):
        filas = leer_notas_excel(ruta)
    elif suf == ".csv":
        filas = leer_notas_delimitado(ruta, sep=",")
    else:
        filas = leer_notas_delimitado(ruta, sep="\t")
    return {f["nota"].strip() for f in filas if f.get("nota") and f["nota"].strip()}


def buscar_carpetas(
    base: Path, solo: str | None = None, solo_set: set[str] | None = None
) -> list[dict]:
    """Devuelve [{'nota','factura','factura_corta','gestor','pdf','xml','json','carpeta'}].

    Si `solo` se pasa, filtra a esa única nota. Si `solo_set` se pasa, filtra a
    las notas presentes en ese set (lote nuevo).
    """
    carpetas = []
    vistas: set[tuple[str, str]] = set()
    solo_set_num = {solo_digitos(n) for n in solo_set} if solo_set is not None else None
    # Recorre <base>/<GESTOR>/<NOTA>/  y <base>/<NOTA>/ por si no se organizó por gestor
    for sub in sorted(base.rglob("NC_*_HUS*.pdf")):
        if not sub.is_file():
            continue
        m = RE_PDF.match(sub.name)
        if not m:
            continue
        nota = m.group(1).upper()
        factura = m.group(2).upper()  # HUS0000466879
        factura_corta = factura.replace("HUS", "").lstrip("0") or "0"
        if solo and solo_digitos(nota) != solo_digitos(solo):
            continue
        if solo_set_num is not None and solo_digitos(nota) not in solo_set_num:
            continue
        # Una misma nota con los soportes en dos nombres (336292 y NCDGH336292)
        # se carga una sola vez.
        if (solo_digitos(nota), factura) in vistas:
            continue
        vistas.add((solo_digitos(nota), factura))
        carpeta = sub.parent
        xml = carpeta / f"XML_{nota}_{factura}.xml"
        cuv = carpeta / f"CUV_{nota}_{factura}.json"
        gestor = carpeta.parent.name if carpeta.parent != base else ""  # ej. CAMILO o vacío
        carpetas.append(
            {
                "nota": nota,
                "factura": factura,
                "factura_corta": factura_corta,
                "gestor": gestor,
                "carpeta": carpeta,
                "pdf": sub,
                "xml": xml if xml.is_file() else None,
                "json": cuv if cuv.is_file() else None,
            }
        )
    carpetas.sort(key=lambda c: (c["gestor"], c["nota"]))
    return carpetas


# ─── Playwright: login y navegación ─────────────────────────────────────────


class LoginFallido(Exception):
    """No se pudo entrar al portal: el aviso dice qué mostró y dónde quedó el pantallazo."""


# Cuánto se espera a que el portal entre, después del Enter y después de
# «Ingresar». El 24-11-2026 el portal de la Armada no había entrado a los 3
# segundos del Enter, y el robot se rindió (nota 277775). Lo que hacía
# después tampoco podía entrar:
# - buscaba un <button> «Ingresar», y en los dos portales es un
#   <input type="button" id="BTNENTER">;
# - el envío del formulario por JS no dispara el evento de GeneXus.
# Yesid entró a mano con la misma clave, y salió el menú con «Procesos».
ESPERA_ENTRADA_MS = 20000
SEL_INGRESAR = "#BTNENTER"
_SEL_MENSAJES_GX = "#gxErrorViewer, .gx-warning-message, .gx-error-message, .ErrorViewer"


def _salio_de_la_entrada(page: Page, timeout_ms: int) -> bool:
    """True si el portal dejó la página de entrada antes de `timeout_ms`."""
    try:
        page.wait_for_url(lambda url: "gamexamplelogin" not in url.lower(), timeout=timeout_ms)
        return True
    except PlaywrightTimeout:
        return False


def _por_que_no_entro(page: Page, que_paso: str) -> str:
    """El aviso de LoginFallido: qué pasó, qué dijo el portal y el pantallazo."""
    try:
        textos = page.locator(_SEL_MENSAJES_GX).all_inner_texts()
    except Exception:
        textos = []
    dijo = " ".join(" ".join(t.split()) for t in textos if t and t.strip())[:300]
    ruta = _screenshot_debug(page, "no_entro")
    aviso = f"No pude entrar al portal {PORTAL_NOMBRE}: {que_paso}."
    if dijo:
        aviso += f" El portal dijo: «{dijo}»."
    return aviso + f" Pantallazo: {ruta.resolve()}"


def login(page: Page, user: str, password: str) -> None:
    logger.info("Login al portal...")
    page.goto(PORTAL_LOGIN, wait_until="networkidle")

    # Los inputs de GeneXus suelen tener IDs como vUSRCOD/vPSW, pero usamos
    # selectores tolerantes por type/placeholder.
    user_input = page.locator(
        "input[type='text']:visible, input[name*='USR']:visible, input[id*='vUSR']:visible"
    ).first
    pwd_input = page.locator("input[type='password']:visible").first

    # click + type para que GeneXus dispare los eventos blur/change que
    # habilitan el botón submit (con .fill() solos a veces no alcanza).
    user_input.click()
    user_input.fill("")
    user_input.type(user, delay=30)
    user_input.press("Tab")  # dispara blur del usuario

    pwd_input.click()
    pwd_input.fill("")
    pwd_input.type(password, delay=30)

    # Enter en la clave: la forma de entrar en GeneXus. Si no entra, el
    # botón «Ingresar» (ver ESPERA_ENTRADA_MS).
    pwd_input.press("Enter")
    if not _salio_de_la_entrada(page, ESPERA_ENTRADA_MS):
        logger.info("  (Enter no entró; oprimo «Ingresar»)")
        try:
            page.locator(SEL_INGRESAR).first.click(timeout=10000)
        except PlaywrightTimeout:
            pass  # adorno: si «Ingresar» no se deja oprimir, abajo se mira si entró; si no, LoginFallido lo dice
        if not _salio_de_la_entrada(page, ESPERA_ENTRADA_MS):
            raise LoginFallido(_por_que_no_entro(page, "seguía en la página de entrada"))

    # Adentro: index.aspx o el menú lateral con «Procesos».
    try:
        page.wait_for_url("**/index.aspx", timeout=ESPERA_ENTRADA_MS)
    except PlaywrightTimeout:
        try:
            page.wait_for_selector("text=Procesos", timeout=ESPERA_ENTRADA_MS)
        except PlaywrightTimeout:
            raise LoginFallido(
                _por_que_no_entro(page, "salió de la entrada, pero no apareció el menú «Procesos»")
            ) from None

    logger.info("Login OK")


def ir_a_facturas_conciliadas(page: Page) -> None:
    ir_a_pantalla(page, "conciliadas")


def ir_a_pantalla(page: Page, pantalla: str) -> None:
    """Va a la grilla donde se carga la nota (ver PANTALLAS)."""
    conf = PANTALLAS[pantalla]
    page.goto(conf["url"], wait_until="networkidle")
    # Esperar la tabla
    page.wait_for_selector(f"text={conf['titulo']}", timeout=15000)


class ValorNoCuadra(Exception):
    """El valor aceptado del portal no es el valor de la nota: no se carga."""


class SoporteRechazado(Exception):
    """El portal rechazó un soporte de la nota (abrió su «RESULTADO DE ERRORES»)."""


def valor_nota_xml(ruta: Path | None) -> float | None:
    """Valor de la nota según su XML (LegalMonetaryTotal / PayableAmount).

    El XML de la DIAN es un AttachedDocument que trae la nota adentro, a veces
    escapada (&lt;cbc:…): por eso se desescapa antes de buscar.
    """
    if ruta is None:
        return None
    try:
        texto = html.unescape(Path(ruta).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    m = re.search(
        r"LegalMonetaryTotal.*?<(?:\w+:)?PayableAmount[^>]*>\s*([^<]+?)\s*<",
        texto,
        re.DOTALL | re.IGNORECASE,
    )
    if not m:
        return None
    # En el XML de la DIAN el punto SIEMPRE es decimal («115365.000»): no se lee
    # con la regla de los pesos, que tomaría tres cifras detrás como miles.
    try:
        return float(m.group(1))
    except ValueError:
        return None


def numero_nota_xml(ruta: Path | None, nota: str) -> str | None:
    """El número completo de la nota en su XML (cbc:ID), p. ej. «NCDGH336292».

    Solo se acepta un ID que sea letras + el mismo número de la carpeta, para
    no tomar otro ID del documento (el del emisor, el de la factura…).
    """
    if ruta is None:
        return None
    try:
        texto = html.unescape(Path(ruta).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    patron = re.compile(rf"^[A-Z]{{1,10}}0*{re.escape(str(nota))}$")
    for crudo in re.findall(r"<(?:\w+:)?ID[^>]*>\s*([^<]+?)\s*<", texto):
        if patron.match(crudo.strip().upper()):
            return crudo.strip().upper()
    return None


def numero_para_el_portal(info: dict, pantalla: str) -> str:
    """Lo que se escribe en el campo de la nota: el número completo del XML
    («NCDGH336292»), en todas las páginas.

    El portal lo compara con el que tiene el Ministerio al subir el CUV, y con el
    número solo contesta «El Numero de la NC no corresponde con el reportado ante
    el Ministerio»:
    - en «Nota Credito Rta Glosa», el 14-10-2026 («3690 – … – HUS552402»);
    - en la tabla de «Facturas Conciliadas», el 09-11-2026 (HUS523897);
    - en la página de un solo campo de «Facturas Conciliadas», la que sigue
      teniendo el portal de la Armada, el 26-11-2026 a las 11:40 («… - HUS551353»,
      la nota 338135; pantallazo `114053_soporte_rechazado_al_confirmar_338135.png`).
    Las actas 858 y 869 se cargaron con el número solo, antes de que el portal lo
    comparara. `pantalla` queda para que se vea a qué página va.
    """
    return numero_completo(info)


def numero_completo(info: dict) -> str:
    """El número de la nota como lo tiene el Ministerio, sacado del XML
    («NCDGH337442»). Si la carpeta ya lo trae completo, ese.

    Lo piden la respuesta de glosa (14-10-2026) y, desde el 09-11-2026, la
    tabla nueva de «Facturas Conciliadas»: con «337442» el portal aceptó el PDF
    y el XML, pero al Confirmar rechazó el CUV con su «RESULTADO DE ERRORES»:
    «El Numero de la NC no corresponde con el reportado ante el Ministerio -
    HUS523897» (acta 910, la HUS523897).
    """
    nota = str(info["nota"])
    if not nota.isdigit():
        return nota.upper()  # la carpeta ya trae el número completo
    completo = numero_nota_xml(info.get("xml"), nota)
    if completo:
        return completo
    logger.warning(f"  No hallé en el XML el número completo de la nota {nota}; escribo {nota}.")
    return nota


# «Valor Aceptado Resp. Glosa  83,00» en «Información General». El valor tiene
# que venir pegado a su etiqueta (solo espacios en medio): si la celda está
# vacía no se toma el número del renglón siguiente.
_RE_ACEPTADO_PANTALLA = re.compile(
    r"Valor\s+Aceptado\s+Resp\.?\s*Glosa[\s:$]*(\d[\d.,]*)", re.IGNORECASE
)


def valor_aceptado_en_pantalla(texto: str) -> float | None:
    m = _RE_ACEPTADO_PANTALLA.search(texto or "")
    return a_numero(m.group(1).strip(".,")) if m else None


def comprobar_valor_aceptado(page: Page, info: dict) -> None:
    """Antes de tocar la nota: el aceptado del portal tiene que ser su valor.

    Si no cuadra, el botón verde la rechazaría igual («El valor reportado por el
    CUV … no corresponde al valor aceptado …»); parar antes ahorra subir los
    soportes a una factura cuyas respuestas hay que corregir primero.
    """
    valor_nc = valor_nota_xml(info.get("xml"))
    try:
        texto = page.locator("body").inner_text(timeout=3000)
    except Exception:
        texto = ""
    aceptado = valor_aceptado_en_pantalla(texto)
    if valor_nc is None or aceptado is None:
        logger.warning(
            "  No pude comparar el aceptado del portal con el valor de la nota "
            f"(portal: {aceptado}, nota: {valor_nc}); el portal lo valida al final."
        )
        return
    if abs(valor_nc - aceptado) >= 0.005:
        _screenshot_debug(page, f"aceptado_no_cuadra_{info['nota']}")
        raise ValorNoCuadra(
            f"En el portal la factura {info['factura']} tiene aceptado {a_texto(aceptado)} "
            f"y la nota {info['nota']} es por {a_texto(valor_nc)}. Corrija primero el "
            "valor aceptado de las objeciones y vuelva a correr."
        )
    logger.info(f"  ✓ Aceptado en el portal {a_texto(aceptado)} = valor de la nota")


def _dump_inputs(page: Page, etiqueta: str) -> None:
    """Lista los campos visibles (id, name, valor) para ubicar el de la nota."""
    out_dir = Path("debug_screenshots")
    out_dir.mkdir(exist_ok=True)
    ruta = out_dir / f"{time.strftime('%H%M%S')}_campos_{etiqueta}.txt"
    lineas: list[str] = []
    try:
        els = page.locator("input:visible")
        for i in range(min(els.count(), 80)):
            e = els.nth(i)
            try:
                lineas.append(
                    f"id={e.get_attribute('id') or ''} name={e.get_attribute('name') or ''} "
                    f"type={e.get_attribute('type') or ''} valor={e.input_value(timeout=400)!r}"
                )
            except Exception:
                continue  # adorno: el volcado es para diagnóstico: un campo que no se deja leer se salta
        ruta.write_text("\n".join(lineas), encoding="utf-8")
        logger.info(f"  Campos visibles → {ruta}")
    except Exception:
        pass  # adorno: el volcado es para diagnóstico; si no sale, no cambia nada del cargue


def _es_campo_de_fecha(campo) -> bool:
    """La fecha del recuadro («/ / 00:00»): ahí no va la nota."""
    ident = (campo.get_attribute("id") or "").upper()
    try:
        valor = campo.input_value(timeout=800) or ""
    except Exception:
        valor = ""
    return "FEC" in ident or "/" in valor or ":" in valor


# 23-11-2026 (acta 918, HUS456714): una nota ya GUARDADA no queda en una
# casilla. El SIMED la pinta como texto en su renglón («x NCDGH338198», la x es
# para borrarla), y su casilla queda escondida. Las demás filas siguen siendo
# casillas vacías. Mirando solo las casillas visibles, el robot no la veía: el
# 23-11 paró a tiempo, pero pudo haberla escrito otra vez en la fila 2.
_SEL_SOPORTES_TABLA = "[id^='vCSOPORTES_']"
_RE_NOTA_EN_TEXTO = re.compile(r"\b[A-Z]{0,10}\d{5,}\b")


def _texto_del_renglon(page: Page, sufijo: str) -> str:
    """Lo que se lee en el renglón de esa fila (la nota guardada, si la hay)."""
    for sel in (f"#Gridlevel1ContainerRow_{sufijo}", f"#span_FCTNCNRO_{sufijo}"):
        try:
            renglon = page.locator(sel)
            if renglon.count():
                return renglon.first.inner_text(timeout=800) or ""
        except Exception:
            continue  # adorno: se prueba el selector siguiente; si ninguno sirve, devuelve el texto vacío
    try:
        return (
            page.locator(_sel_soportes_fila(sufijo))
            .locator("xpath=ancestor::tr[1]")
            .inner_text(timeout=800)
            or ""
        )
    except Exception:
        return ""


def _filas_de_la_tabla(page: Page) -> list[FilaNota]:
    filas: dict[str, FilaNota] = {}
    campos = page.locator(_SEL_NOTA_TABLA)
    for i in range(campos.count()):
        campo = campos.nth(i)
        try:
            sufijo = (campo.get_attribute("id") or "").rsplit("_", 1)[-1]
            visible = campo.is_visible()
            valor = campo.input_value(timeout=800) or ""
            editable = visible and campo.is_editable()
        except Exception:
            continue  # adorno: un campo que cambia mientras se lee se salta; si no queda ninguna, abajo se dice «no tiene una fila libre»
        if not visible and not valor.strip():
            continue  # escondida y vacía: no dice nada
        filas[sufijo] = FilaNota(sufijo, valor, editable)
    # La nota guardada como texto: se lee del renglón de cada botón de soportes.
    botones = page.locator(_SEL_SOPORTES_TABLA)
    for i in range(botones.count()):
        try:
            sufijo = (botones.nth(i).get_attribute("id") or "").rsplit("_", 1)[-1]
        except Exception:
            continue  # adorno: un botón que cambia mientras se lee se salta; la fila sigue con el valor de su campo
        if sufijo in filas and filas[sufijo].valor.strip():
            continue
        hallada = _RE_NOTA_EN_TEXTO.search(_texto_del_renglon(page, sufijo).upper())
        if hallada:
            filas[sufijo] = FilaNota(sufijo, hallada.group(0), False)
    return [filas[s] for s in sorted(filas)]


def fila_de_la_nota(page: Page, nota: str) -> tuple[str, bool] | None:
    """La fila de la tabla nueva donde va la nota: (sufijo, ya_estaba).

    None si la página no tiene la tabla (la de antes, con un solo campo).
    Si todas las filas tienen otra nota, pide «[Nueva fila]».
    """
    # «attached» y no «visible»: con una nota guardada, la casilla de la fila 1
    # queda escondida, y esperar a verla dejaba al robot sin tabla (23-11-2026).
    try:
        page.locator(_SEL_NOTA_TABLA).first.wait_for(state="attached", timeout=10000)
    except PlaywrightTimeout:
        return None
    elegida = escoger_fila(_filas_de_la_tabla(page), nota)
    if elegida is None:
        logger.info("  Las filas de la tabla tienen otras notas: pido «[Nueva fila]»")
        page.locator(_SEL_NUEVA_FILA).first.click(timeout=5000)
        page.wait_for_timeout(800)
        elegida = escoger_fila(_filas_de_la_tabla(page), nota)
        if elegida is None:
            _screenshot_debug(page, f"sin_fila_libre_{solo_digitos(nota)}")
            raise PlaywrightTimeout(
                "La tabla de notas no tiene una fila libre, ni después de «[Nueva fila]»."
            )
    return elegida


def _escribir_en(page: Page, campo, nota: str, contexto: str) -> None:
    """Escribe la nota tecla por tecla, sale con Tab y lee el aviso del portal.

    Es lo mismo que se hace en el campo de antes: GeneXus valida la nota con
    eventos de teclado reales (con fill() la validación corre con el valor
    viejo), y tras el Tab puede salir el mensaje de que no corresponde al CUV.
    """
    for intento in range(1, 4):
        campo.click()
        page.wait_for_timeout(150)
        campo.press("Control+a")
        campo.press("Delete")
        page.wait_for_timeout(100)
        page.keyboard.type(nota, delay=60)
        page.wait_for_timeout(300)
        if campo.input_value() == nota:
            break
        logger.warning(f"  {contexto} intento {intento}: quedó '{campo.input_value()}' ≠ '{nota}'")
        if intento == 3:
            campo.evaluate(
                "(el, v) => { el.value = v; "
                "el.dispatchEvent(new Event('input', {bubbles:true})); "
                "el.dispatchEvent(new Event('change', {bubbles:true})); }",
                nota,
            )
    if campo.input_value() != nota:
        _screenshot_debug(page, f"nota_mal_escrita_{solo_digitos(nota)}")
        raise PlaywrightTimeout(
            f"{contexto}: no pude escribir '{nota}' en la tabla; quedó '{campo.input_value()}'"
        )
    campo.press("Tab")
    page.wait_for_timeout(1500)
    txt = _cerrar_modal_mensajes(page, contexto=f"{contexto}-tras-NC")
    if "no corresponde" in txt.lower() or "ministerio de salud" in txt.lower():
        _screenshot_debug(page, f"nc_no_corresponde_{solo_digitos(nota)}")
        raise PlaywrightTimeout(
            f"{contexto}: la NC {nota} no corresponde con el CUV. Mensaje del portal: {txt[:200]}"
        )
    logger.info(f"  {contexto}: nota escrita en la tabla: {campo.input_value()}")


def _nota_en_la_tabla(page: Page, nota: str, contexto: str) -> str | None:
    """Si la página tiene la tabla nueva, deja la nota en su fila y devuelve el
    sufijo de la fila. Si no tiene la tabla, None (se usa el campo de antes)."""
    fila = fila_de_la_nota(page, nota)
    if fila is None:
        return None
    sufijo, ya = fila
    if ya:
        logger.info(
            f"  {contexto}: la nota {nota} ya está en la fila {sufijo}; no se escribe otra vez"
        )
    else:
        _escribir_en(page, page.locator(_sel_nota_fila(sufijo)), nota, contexto)
    return sufijo


def campo_nota_de(page: Page, pantalla: str):
    """El campo donde se escribe la nota en «Glosas Factura»."""
    if pantalla == "conciliadas":
        # Campo "Nota Credito Conciliación" — el del bloque "Conciliación Glosa".
        # En este portal hay UN solo campo visible para esta nota (el de
        # respuesta IPS no es editable; sólo Cartera tiene el de Conciliación).
        campo = page.locator(
            "input[name*='FCTNOTCRECONGLO']:visible, input[id*='FCTNOTCRECONGLO']:visible"
        ).first
        if campo.count() == 0:
            # Fallback: buscar por label asociado
            campo = page.locator("label:has-text('Nota Credito Conciliacion'):visible").locator(
                "xpath=following::input[1]"
            )
        return campo

    # rta-glosa: por la etiqueta que se ve en pantalla; si no, por el id.
    # La ÚLTIMA que diga «Nota Credito Rta Glosa»: el título del recuadro dice
    # lo mismo y va antes. Y de los campos que la siguen se salta la fecha
    # («/ / 00:00»), que en el recuadro va primero.
    etiqueta = (
        page.locator("label:visible, span:visible, td:visible, div:visible")
        .filter(has_text=_RE_ETIQUETA_RTA)
        .last
    )
    grupos = [
        etiqueta.locator("xpath=following::input[not(@type) or @type='text'][position()<=3]"),
        page.locator(_SEL_CAMPO_RTA_POR_ID),
    ]
    for grupo in grupos:
        try:
            n = min(grupo.count(), 5)
        except Exception:
            continue  # adorno: un grupo que no se deja contar se salta; si no hay campo, abajo se dice «No encontré un campo editable…»
        for i in range(n):
            campo = grupo.nth(i)
            try:
                if (
                    campo.is_visible()
                    and campo.is_editable()
                    and not _es_campo_de_fecha(campo)
                    and "CONGLO" not in (campo.get_attribute("id") or "").upper()
                ):
                    return campo
            except Exception:
                continue  # adorno: un campo que cambia mientras se mira se salta; si no hay campo, abajo se dice «No encontré un campo editable…»
    _dump_inputs(page, "nota_rta_glosa")
    _screenshot_debug(page, "sin_campo_nota_rta_glosa")
    raise PlaywrightTimeout(
        "No encontré un campo editable «Nota Credito Rta Glosa» en «Glosas Factura». "
        "Mirá debug_screenshots/ (pantallazo y lista de campos)."
    )


def _screenshot_debug(page: Page, etiqueta: str) -> Path:
    """Toma un screenshot full-page para diagnóstico, devuelve la ruta."""
    out_dir = Path("debug_screenshots")
    out_dir.mkdir(exist_ok=True)
    ts = time.strftime("%H%M%S")
    ruta = out_dir / f"{ts}_{etiqueta}.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  Screenshot de diagnóstico: {ruta}")
    except Exception as e:
        logger.warning(f"  No pude tomar screenshot: {e}")
    return ruta


def _cerrar_modal_mensajes(page: Page, contexto: str = "") -> str:
    """Si hay un iframe `mensajes` visible (popup del portal), lo cierra
    con Confirmar y devuelve su texto. Si no había modal, devuelve "".

    Sirve para tres escenarios:
      - Error "no corresponde con el digitado" (NC vs CUV) → el caller
        debe ver el texto y abortar si contiene "no corresponde".
      - Info "pendiente por cargar soportes obligatorios..." → sólo hay
        que cerrarlo y continuar.
      - Cualquier otro mensaje inesperado → se loguea y se cierra para
        no contaminar la siguiente acción.
    """
    if page.locator("iframe[src*='mensajes']").count() == 0:
        return ""
    msg_iframe = page.frame_locator("iframe[src*='mensajes']")
    try:
        txt = msg_iframe.locator("body").inner_text(timeout=2000)
    except PlaywrightTimeout:
        txt = ""
    txt_clean = txt.strip()
    if txt_clean:
        etiqueta = f" ({contexto})" if contexto else ""
        logger.info(f"  Modal Mensajes{etiqueta}: {txt_clean[:200]}")
    try:
        msg_iframe.locator("button:has-text('Confirmar'), input[value='Confirmar']").first.click(
            timeout=3000
        )
        page.wait_for_timeout(800)
    except PlaywrightTimeout:
        pass  # adorno: cerrar el aviso del portal; su texto ya se leyó y se devuelve
    return txt


def filtrar_por_factura(page: Page, factura_corta: str) -> None:
    """Aplica el filtro de columna # Factura usando el DropDownOptions de GeneXus."""
    # 1. Click en el chevron DDO del header "# Factura".
    # En GeneXus el trigger es un img con src DDODefault.png o DDOFiltered.png,
    # o un link con clase dropdown-toggle.
    header = page.locator("th").filter(has_text="# Factura").first
    if header.count() == 0:
        # Fallback: cualquier th que contenga "Factura"
        header = page.locator("th").filter(has_text="Factura").first

    triggers = [
        "img[src*='DDO']",
        "[data-toggle='dropdown']",
        "a.dropdown-toggle",
        "a[onclick*='DropDownOptions']",
        "a",
    ]
    abierto = False
    for sel in triggers:
        try:
            header.locator(sel).first.click(timeout=2000)
            abierto = True
            break
        except PlaywrightTimeout:
            continue  # adorno: se prueba el disparador siguiente; si ninguno abre, se oprime la cabecera
    if not abierto:
        header.click()

    # 2. Esperar a que el dropdown se abra
    page.wait_for_timeout(1200)

    # 3. Buscar el input de búsqueda con selectores amplios
    input_selectores = [
        ".dropdown-menu.show input[type='text']:visible",
        ".dropdown-menu input[type='text']:visible",
        ".gx-dropdown-options input[type='text']:visible",
        ".DDOOptionFilteringDataContainer input:visible",
        ".DDOOptionFilter input:visible",
        "div[class*='DDO'] input[type='text']:visible",
        "div[class*='dropdown'] input[type='text']:visible",
        "input[type='text']:visible:not([readonly]):not([disabled])",
    ]
    input_buscar = None
    for sel in input_selectores:
        try:
            elem = page.locator(sel).first
            elem.wait_for(state="visible", timeout=2000)
            input_buscar = elem
            logger.info(f"  Input filtro encontrado con selector: {sel}")
            break
        except PlaywrightTimeout:
            continue  # adorno: se prueba el selector siguiente; si ninguno sirve, abajo se dice «No encontré el input de búsqueda…»

    if input_buscar is None:
        _screenshot_debug(page, f"filtro_no_encontrado_{factura_corta}")
        raise PlaywrightTimeout(
            "No encontré el input de búsqueda del filtro de # Factura. "
            "Mirá debug_screenshots/ para ver qué aparece en pantalla."
        )

    input_buscar.fill(factura_corta)
    page.wait_for_timeout(800)  # debounce

    # 4. Aplicar filtro: lupa o Enter
    try:
        page.locator(
            "img[src*='ApplyFilter']:visible, "
            "img[title*='Apply' i]:visible, "
            "img[title*='Aplicar' i]:visible, "
            "img[src*='Search']:visible"
        ).first.click(timeout=2000)
    except PlaywrightTimeout:
        # 23-11-2026 (acta 918): el portal aplicó el filtro solo y cerró el
        # buscador. El Enter sobre la casilla ya cerrada esperaba 20 s y paraba
        # todo con TIMEOUT, con la grilla filtrada en pantalla.
        if input_buscar.is_visible():
            input_buscar.press("Enter")
        else:
            logger.info("  El filtro se aplicó solo (el buscador ya se cerró)")

    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1000)


class FacturaYaProcesada(Exception):
    """La factura no aparece en la grilla (probablemente ya tiene NC asignada)."""


def abrir_factura(page: Page, factura_corta: str) -> None:
    """Click en el ícono de editar (lápiz) de la fila filtrada.

    Si la grilla está vacía después del filtro (la factura ya fue procesada
    o no corresponde a este NIT), lanza FacturaYaProcesada.
    """
    # Esperar un poco a que la grilla termine de refrescar
    page.wait_for_timeout(1500)

    # Detectar si la grilla muestra "No se encontraron registros"
    no_resultados = page.locator("text=No se encontraron registros").first
    try:
        if no_resultados.is_visible(timeout=2000):
            raise FacturaYaProcesada(
                f"Factura {factura_corta} no aparece en la grilla "
                "(probablemente ya tiene NC asignada o ya se envió, o no corresponde al NIT)"
            )
    except PlaywrightTimeout:
        pass  # adorno: sin el cartel de «no hay resultados» la factura sí está en la grilla: se sigue

    # La fila debe contener el número de factura. Buscamos primero un selector
    # estricto (la columna de # Factura con ese valor exacto) y caemos a
    # uno más amplio si no encontramos.
    fila_estricta = page.locator("tr").filter(has_text=factura_corta).first
    try:
        fila_estricta.wait_for(state="visible", timeout=5000)
        fila = fila_estricta
    except PlaywrightTimeout:
        _screenshot_debug(page, f"fila_no_encontrada_{factura_corta}")
        raise

    # Botón editar: ícono <a> al inicio de la fila. Suele ser una imagen
    # con title="Actualizar" o un link a glosasfactura.aspx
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
    # Esperar a que cargue el editor. "Información General" siempre aparece.
    page.wait_for_selector("text=Información General", timeout=10000)


def abrir_factura_confirmando(page: Page, factura_corta: str, pantalla: str) -> None:
    """Abre la factura. Si la grilla dice «No se encontraron registros», lo
    confirma una vez con la grilla recargada antes de darla por procesada.

    23-11-2026 (acta 918): después de un SIN_CONFIRMACION y un TIMEOUT, la
    grilla dijo «No se encontraron registros» de cinco facturas que SÍ estaban
    (338299 a 338303). Salieron YA_PROCESADA, que el reporte cuenta como bien,
    y una segunda corrida las encontró y las envió.
    """
    try:
        abrir_factura(page, factura_corta)
        return
    except FacturaYaProcesada:
        logger.info("  No aparece en la grilla: la recargo y filtro otra vez para confirmarlo")
    ir_a_pantalla(page, pantalla)
    filtrar_por_factura(page, factura_corta)
    abrir_factura(page, factura_corta)  # si sigue sin aparecer, ahora sí YA_PROCESADA


# Lo que deja el navegador como estaba: después de cualquier otro estado, la
# página puede haber quedado trabada (un modal abierto, el buscador del filtro
# perdido) y la factura siguiente sale mal aunque esté bien (23-11-2026).
_ESTADOS_LIMPIOS = frozenset({"OK", "YA_PROCESADA", "FALTAN_ARCHIVOS"})
AVISO_TRAS_FALLA = (
    "Salió después de una falla, sin ninguna factura OK en medio: "
    "confírmela en el SIMED antes de darla por enviada."
)
SIN_INTENTAR = "SIN_INTENTAR"


def sesion_nueva(browser, page: Page, user: str, password: str) -> Page:
    """Cierra la sesión que quedó trabada y vuelve a entrar al portal, en limpio.

    Es lo que arregló el lote del 23-11-2026: la segunda corrida, con un
    navegador nuevo, encontró y envió las cinco facturas que la primera había
    dado por procesadas. Una página nueva en la misma sesión no está probada,
    y si el portal guarda en la sesión el estado de la grilla (lo normal en
    GeneXus, sin comprobar en el SIMED) seguiría trabada.
    """
    logger.info("  Vuelvo a entrar al portal antes de la factura siguiente (la anterior falló)")
    try:
        page.context.close()
    except Exception:
        pass  # adorno: cerrar la sesión vieja es limpieza; enseguida se abre una nueva
    context = browser.new_context(accept_downloads=False)
    nueva = context.new_page()
    nueva.set_default_timeout(20000)
    login(nueva, user, password)
    return nueva


def procesar_lote(
    page: Page,
    carpetas: list[dict],
    pantalla: str,
    evidencias_dir: Path | None,
    resultados: list[dict],
    limpiar,
) -> Page:
    """Procesa las facturas una por una y deja cada resultado en `resultados`.

    `limpiar(page) -> page` se llama después de cada factura que no terminó
    limpia (ver `_ESTADOS_LIMPIOS`). Las YA_PROCESADA que llegan después de
    una falla salen con `AVISO_TRAS_FALLA` en el detalle, todas, hasta que una
    factura salga OK: el 23-11 fueron cinco seguidas, y solo un OK demuestra
    que la sesión volvió a funcionar.

    Si no logra volver a entrar al portal, para ahí: las que faltan quedan en
    el reporte como SIN_INTENTAR, para correrlas otra vez con --lista.
    """
    tras_falla = False
    for i, info in enumerate(carpetas, 1):
        logger.info(
            f"[{i}/{len(carpetas)}] nota {info['nota']} ({info['factura']}) — gestor: {info['gestor']}"
        )
        r = procesar_una(page, info, pantalla, evidencias_dir)
        if r["estado"] == "YA_PROCESADA" and tras_falla:
            r["detalle"] = " ".join(x for x in (r["detalle"], AVISO_TRAS_FALLA) if x)
        logger.info(f"  → {r['estado']} {('— ' + r['detalle']) if r['detalle'] else ''}")
        resultados.append(r)
        if r["estado"] not in _ESTADOS_LIMPIOS:
            tras_falla = True
            try:
                page = limpiar(page)
            except Exception as e:
                motivo = f"{type(e).__name__}: {str(e)[:150]}"
                logger.error(f"  No pude volver a entrar al portal ({motivo}). Paro aquí.")
                for resto in carpetas[i:]:
                    resultados.append(
                        {
                            "nota": resto["nota"],
                            "factura": resto["factura"],
                            "gestor": resto["gestor"],
                            "carpeta": str(resto["carpeta"]),
                            "estado": SIN_INTENTAR,
                            "detalle": "El robot paró: no pudo volver a entrar al portal "
                            f"después de una falla ({motivo}). Córrala otra vez con --lista.",
                        }
                    )
                return page
        elif r["estado"] == "OK":
            tras_falla = False
        # Pequeña pausa entre facturas para no saturar
        page.wait_for_timeout(1500)
    return page


def dudosas_tras_falla(resultados: list[dict]) -> list[str]:
    """Las facturas que salieron YA_PROCESADA después de una falla."""
    return [r["factura"] for r in resultados if AVISO_TRAS_FALLA in (r.get("detalle") or "")]


def ingresar_nota_y_subir(page: Page, info: dict, pantalla: str = "conciliadas") -> str:
    """Llena el campo de la nota, sube los 3 archivos en el iframe."""
    nota = numero_para_el_portal(info, pantalla)

    if pantalla == "rta-glosa":
        comprobar_valor_aceptado(page, info)
    if pantalla == "conciliadas":
        completo = numero_completo(info)
        sufijo = _nota_en_la_tabla(page, completo, "pasada 1")
        if sufijo is not None:
            return _soportes_de_la_fila(page, info, completo, sufijo)
    campo_nota = campo_nota_de(page, pantalla)

    # Estrategia robusta para llenar el campo:
    # GeneXus valida la NC contra el CUV en el server-side cuando el campo
    # pierde foco (blur). Esa validación lee el valor del DOM Y necesita
    # que los eventos input/change hayan sido disparados antes del blur.
    # Si usamos sólo fill(), el value queda seteado pero los eventos no
    # se disparan y la validación corre con un valor stale (el del CUV
    # esperado). Por eso usamos page.keyboard.type() que dispara eventos
    # OS-level reales, igual que un usuario tipeando manualmente.
    for intento in range(1, 4):
        campo_nota.click()
        page.wait_for_timeout(150)
        campo_nota.press("Control+a")
        campo_nota.press("Delete")
        page.wait_for_timeout(100)
        page.keyboard.type(nota, delay=60)
        page.wait_for_timeout(300)
        valor = campo_nota.input_value()
        if valor == nota:
            break
        logger.warning(f"  intento {intento}: valor escrito '{valor}' ≠ '{nota}', reintentando")
        if intento == 3:
            # Último recurso: setear el value con JS Y disparar eventos
            campo_nota.evaluate(
                "(el, v) => { el.value = v; "
                "el.dispatchEvent(new Event('input', {bubbles:true})); "
                "el.dispatchEvent(new Event('change', {bubbles:true})); }",
                nota,
            )
            valor = campo_nota.input_value()
            logger.warning(f"  forcé el valor por JS, ahora dice: '{valor}'")

    if campo_nota.input_value() != nota:
        _screenshot_debug(page, f"nota_mal_escrita_{nota}")
        raise PlaywrightTimeout(
            f"No pude escribir '{nota}' en el campo Nota Crédito Conciliación; "
            f"quedó '{campo_nota.input_value()}'"
        )

    # Tab para disparar blur → GeneXus valida contra el CUV
    campo_nota.press("Tab")
    page.wait_for_timeout(1500)  # dale tiempo a que termine la validación

    # Verificar que el valor no cambió tras el Tab (si GeneXus rechazó la NC,
    # podría haber limpiado el campo o ese cambio de valor sería una señal)
    valor_post_tab = campo_nota.input_value()
    if valor_post_tab != nota:
        logger.warning(f"  ⚠ Tab cambió el valor: ahora '{valor_post_tab}' (esperaba '{nota}')")
        _screenshot_debug(page, f"nota_cambiada_tras_tab_{nota}")
    logger.info(f"  Nota Crédito ingresada: {valor_post_tab}")

    # Tras el blur de la NC el portal puede mostrar un iframe `mensajes`:
    #   - Error: "El numero de la NC por el CUV ante el Ministerio de Salud
    #     ... no corresponde con el digitado" → abortamos.
    #   - Info: "pendiente por cargar soportes obligatorios correspondientes
    #     a la NC. CUV, NC, XML," → sólo se cierra y se continúa.
    txt_modal = _cerrar_modal_mensajes(page, contexto="tras-NC")
    if "no corresponde" in txt_modal.lower() or "ministerio de salud" in txt_modal.lower():
        _screenshot_debug(page, f"nc_no_corresponde_{nota}")
        raise PlaywrightTimeout(
            f"NC {nota} no corresponde con el CUV — revisar el dato en la carpeta. "
            f"Mensaje del portal: {txt_modal[:200]}"
        )

    # Click "Soportes NC" del bloque de Conciliación. Esperar a que se habilite.
    botones = page.locator(
        "button:has-text('Soportes NC'):not([disabled]), "
        "input[value='Soportes NC']:not([disabled]), "
        "a:has-text('Soportes NC'):not([disabled])"
    )
    # En conciliadas el de Conciliación es el último; en «Glosas Factura» de la
    # respuesta solo está el del bloque «Nota Credito Rta Glosa».
    soportes_btn = (
        botones.last if PANTALLAS[pantalla]["boton_soportes"] == "ultimo" else botones.first
    )
    try:
        soportes_btn.wait_for(state="visible", timeout=8000)
        soportes_btn.click(timeout=8000)
    except PlaywrightTimeout:
        _screenshot_debug(page, f"soportes_btn_disabled_{nota}")
        raise

    # Después del click en "Soportes NC" puede aparecer otro modal
    # informativo del portal antes de mostrar el iframe de carga. Lo
    # cerramos para que el iframe wcargarsoportesrtaips quede visible.
    _cerrar_modal_mensajes(page, contexto="tras-SoportesNC")

    iframe = _esperar_iframe_soportes(page)

    # La página de un solo campo sube igual que las otras dos: lo agregado se
    # queda en cola hasta «Iniciar subida», y solo cuenta lo que sale «Activo».
    # 26-11-2026, portal de la Armada, nota 338135: esta página confirmaba sin
    # pulsar «Iniciar subida», después de esperar 25 s un nombre («NC_338135_»)
    # que las carpetas con el NCDGH no traen. Los tres se quedaron en cola, y el
    # botón verde dijo «pendiente por cargar soportes obligatorios … CUV, NC, XML».
    file_input = iframe.locator("input[type='file']").first
    subir_y_esperar_los_tres(page, iframe, file_input, soportes_con_numero(info, nota))
    _confirmar_modal_soportes(page, iframe, nota)
    _revisar_errores_al_confirmar(page, nota)
    return "soportes_subidos"


def _esperar_iframe_soportes(page: Page):
    """Espera la ventanita de soportes (iframe wcargarsoportesrtaips)."""
    try:
        page.wait_for_selector(
            "iframe[src*='wcargarsoportesrtaips'], iframe[src*='soportes']", timeout=10000
        )
    except PlaywrightTimeout:
        # Quizá un modal apareció justo después: intentar cerrarlo y reintentar.
        _cerrar_modal_mensajes(page, contexto="iframe-no-visible")
        page.wait_for_selector(
            "iframe[src*='wcargarsoportesrtaips'], iframe[src*='soportes']", timeout=8000
        )
    return page.frame_locator("iframe[src*='wcargarsoportesrtaips'], iframe[src*='soportes']")


def _soportes_de_la_fila(page: Page, info: dict, nota: str, sufijo: str) -> str:
    """Abre los soportes de ESA fila, sube los tres y espera verlos «Activo».

    La ventanita es la misma de la respuesta de glosa: lo agregado se queda en
    cola hasta «Iniciar subida», y solo cuenta lo que sale «Activo»
    (`subir_y_esperar_los_tres`). Lo que ya estaba subido no se duplica.
    """
    page.locator(_sel_soportes_fila(sufijo)).click(timeout=8000)
    logger.info(f"  Click soportes de la fila {sufijo}")
    _cerrar_modal_mensajes(page, contexto="tras-soportes-fila")
    iframe = _esperar_iframe_soportes(page)
    file_input = iframe.locator("input[type='file']").first
    subir_y_esperar_los_tres(page, iframe, file_input, soportes_con_numero(info, nota))
    _confirmar_modal_soportes(page, iframe, nota)
    _revisar_errores_al_confirmar(page, nota)
    return "soportes_subidos"


def _confirmar_modal_soportes(page: Page, iframe, nota: str) -> None:
    """Click "Confirmar" (botón verde) DENTRO del modal de soportes.

    Esto sube los archivos al servidor (pero NO persiste la NC del form).
    """
    try:
        iframe.locator("button:has-text('Confirmar'), input[value='Confirmar']").first.click(
            timeout=5000
        )
        logger.info("  Click Confirmar (verde) del modal de soportes")
    except PlaywrightTimeout:
        _screenshot_debug(page, f"sin_confirmar_modal_{nota}")
        raise


def _texto_iframe(iframe) -> str:
    try:
        return iframe.locator("body").inner_text(timeout=2000) or ""
    except Exception:
        return ""


_RE_NOMBRE_ARCHIVO = re.compile(r"[\w.-]+\.(?:pdf|xml|json|zip|txt)\b", re.IGNORECASE)


def _tramos_por_archivo(texto: str) -> list[tuple[str, str]]:
    """[(nombre, lo que sigue hasta el próximo nombre)], con espacios normalizados."""
    t = " ".join((texto or "").split())
    nombres = list(_RE_NOMBRE_ARCHIVO.finditer(t))
    tramos = []
    for i, m in enumerate(nombres):
        fin = nombres[i + 1].start() if i + 1 < len(nombres) else len(t)
        tramos.append((m.group(0).upper(), t[m.end() : fin].upper()))
    return tramos


def _seccion_subidos(texto: str) -> str:
    """Lo ya subido: la tabla de arriba, antes de «Agregar archivos… / Iniciar
    subida». Lo de después de esos botones es la cola (nombre y tamaño)."""
    m = re.search(r"agregar archivos", texto or "", re.IGNORECASE)
    return (texto or "")[: m.start()] if m else (texto or "")


def soportes_que_faltan(texto_lista: str, archivos: list[Path]) -> list[Path]:
    """Los soportes que el portal todavía no tiene: los que no salen «Activo»
    en la tabla de lo subido.

    Lo que mostró el modal «Cargar Soportes Rta IPS» de la HUS552402
    (14-10-2026, 15:19): «Nombre original Tipo de Documento Fecha Estado
    XML_… Radicación de Factura 14/10/26 14:48 Activo NC_… … Activo Agregar
    archivos... Iniciar subida Cancelar subida NC_… 80.74 KB XML_… 41.36 KB
    CUV_… 1.42 KB». Arriba lo subido; después de los botones, la cola. Un
    nombre en la cola no está subido.
    """
    tramos = _tramos_por_archivo(_seccion_subidos(texto_lista))

    def subido(a: Path) -> bool:
        return any(n.startswith(a.stem.upper()) and "ACTIVO" in resto for n, resto in tramos)

    return [a for a in archivos if not subido(a)]


_ERROR_EN_FILA = ("ERROR", "NO PERMITID", "NO SE PERMITE", "INVALID", "INVÁLID", "DENEGAD")


def errores_de_subida(texto_lista: str, archivos: list[Path]) -> dict[str, str]:
    """Lo que la lista dice junto a un archivo que no subió (tipo no permitido…)."""
    errores: dict[str, str] = {}
    for nombre, resto in _tramos_por_archivo(texto_lista):
        for a in archivos:
            if nombre.startswith(a.stem.upper()) and any(e in resto for e in _ERROR_EN_FILA):
                errores[a.name] = resto.strip()[:200]
    return errores


def _iniciar_subida(iframe) -> bool:
    """Pulsa «Iniciar subida»: en esta ventana lo agregado se queda en cola
    hasta que se pulsa (15:19 del 14-10: los tres seguían en cola al minuto)."""
    # 09-11-2026: el botón quedó sin letrero (un cuadrito azul de 26x14), con
    # title «Iniciar subida» y la clase «btn btn-primary start».
    for sel in (
        "button.start:not([disabled])",
        "button:has-text('Iniciar subida')",
        "text=Iniciar subida",
        ".fileupload-buttonbar .start",
    ):
        try:
            boton = iframe.locator(sel).first
            if not boton.count():
                continue
            boton.click(timeout=3000)
            logger.info(f"  Click «Iniciar subida» ({sel})")
            return True
        except Exception as e:
            logger.info(f"  «Iniciar subida» ({sel}) no se dejó pulsar: {type(e).__name__}")
    logger.warning("  No encontré un «Iniciar subida» que se dejara pulsar en el modal")
    return False


def soportes_con_numero(info: dict, numero: str) -> dict:
    """Los tres soportes nombrados con el número que va en el campo.

    El 14-10-2026 la 552402 solo pasó cuando el campo decía «NCDGH336292» Y los
    soportes se llamaban «CUV_NCDGH336292_HUS552402.json» (y NC_/XML_ igual):
    se cambiaron las dos cosas a la vez, así que se repiten las dos. Se suben
    copias con ese nombre, hechas en una carpeta temporal: los archivos de la
    carpeta de la nota no se tocan.
    """
    factura = str(info.get("factura") or "")
    nuevos = {
        "pdf": f"NC_{numero}_{factura}.pdf",
        "xml": f"XML_{numero}_{factura}.xml",
        "json": f"CUV_{numero}_{factura}.json",
    }
    if all(Path(info[k]).name == v for k, v in nuevos.items()):
        return info
    destino = Path(tempfile.mkdtemp(prefix=f"nota_{solo_digitos(numero)}_"))
    copia = dict(info)
    for clave, nombre in nuevos.items():
        copia[clave] = destino / nombre
        shutil.copyfile(info[clave], copia[clave])
    logger.info(f"  Soportes con el número {numero}: {', '.join(nuevos.values())}")
    return copia


def _pdf_de_errores(page) -> str:
    """URL del «RESULTADO DE ERRORES» que el portal abre cuando rechaza un soporte
    (14-10-2026: «Errores_Ar…», «3690 – El Numero de la NC no corresponde con el
    reportado ante el Ministerio»). Cadena vacía si no hay."""
    for fr in getattr(page, "frames", None) or []:
        url = getattr(fr, "url", "") or ""
        if "errores" in url.lower():
            return url
    return ""


def estado_de_la_cola(filas: list[tuple[str, str]], archivos: list[Path]) -> tuple[list, list]:
    """(en_cola, subidos) de la parte de abajo de la ventanita de soportes.

    09-11-2026, HUS523897: la ventanita es el cargador de jQuery (blueimp). Lo
    agregado queda en una fila «template-upload» hasta que sube; ya subido, la
    fila pasa a «template-download». Pero NO sale «Activo» todavía: «Activo»
    aparece arriba solo cuando se le da Confirmar, y ahí mismo el portal revisa
    el CUV. Antes el robot esperaba un minuto entero a un «Activo» que no iba a
    llegar. `filas` son (clase, texto) de cada renglón.
    """
    renglones = [(c or "", " ".join((t or "").split()).upper()) for c, t in filas]
    en_cola, subidos = [], []
    for a in archivos:
        nombre = a.name.upper()
        mios = [(c, t) for c, t in renglones if nombre in t]
        # Una fila «template-download» con error (el cargador pone «Error» ahí
        # mismo) no está subida: de esa se encarga `errores_de_subida`.
        if any(
            "template-download" in c and not any(e in t for e in _ERROR_EN_FILA) for c, t in mios
        ):
            subidos.append(a)
        elif any("template-upload" in c for c, _ in mios):
            en_cola.append(a)
    return en_cola, subidos


def _filas_de_la_cola(iframe) -> list[tuple[str, str]]:
    filas: list[tuple[str, str]] = []
    try:
        renglones = iframe.locator("tr.template-upload, tr.template-download")
        for i in range(renglones.count()):
            r = renglones.nth(i)
            filas.append((r.get_attribute("class") or "", r.inner_text(timeout=800) or ""))
    except Exception:
        pass  # adorno: si la cola no se deja leer, se sigue esperando; al final se dice «No quedaron «Activo»»
    return filas


def _revisar_errores_al_confirmar(page: Page, nota: str, segundos: float = 8) -> None:
    """Después del Confirmar de la ventanita: si el portal abrió su «RESULTADO
    DE ERRORES», para con SoporteRechazado.

    09-11-2026: el rechazo del CUV no sale mientras sube; sale al Confirmar
    («El Numero de la NC no corresponde con el reportado ante el Ministerio»).
    El robot seguía a la pasada 2, guardaba la nota sin CUV, y el botón verde
    decía «Pendiente soportes obligatorios». Si la ventanita se cierra sin
    error, se sigue.
    """
    for _ in range(int(segundos * 2)):
        page.wait_for_timeout(500)
        url = _pdf_de_errores(page)
        if url:
            _screenshot_debug(page, f"soporte_rechazado_al_confirmar_{solo_digitos(nota)}")
            raise SoporteRechazado(
                "Al confirmar los soportes, el portal abrió su «RESULTADO DE ERRORES» "
                f"(míralo en pantalla; {url[-80:]}). Lo más común: el número de la nota "
                f"no es el que tiene el Ministerio. Nota escrita: {nota}."
            )
        try:
            if not page.locator("iframe[src*='wcargarsoportesrtaips']").count():
                return
        except Exception:
            return


def subir_y_esperar_los_tres(
    page: Page, iframe, file_input, info: dict, segundos: int = 60
) -> None:
    """Sube lo que falte de NC, XML y CUV y espera a verlos «Activo» los tres.

    14-10-2026, nota 336292: el robot confirmaba apenas veía los nombres en la
    lista, pero un nombre en la lista puede ser un archivo todavía en cola. El
    CUV nunca quedó subido y el portal, al botón verde, dijo «pendiente por
    cargar soportes obligatorios correspondientes a la NC. CUV de nota 336292».
    Ahora solo cuenta lo que sale «Activo»; si al volver a correr ya hay alguno,
    solo se sube el que falta (sin duplicar). Si la lista muestra un error junto
    a un archivo, se dice cuál y qué dice.
    """
    archivos = [Path(info["pdf"]), Path(info["xml"]), Path(info["json"])]
    faltan = soportes_que_faltan(_texto_iframe(iframe), archivos)
    ya = [a.name for a in archivos if a not in faltan]
    if ya:
        logger.info(f"  Ya estaban subidos (Activo): {', '.join(ya)}")
    if not faltan:
        return
    file_input.set_input_files([str(a) for a in faltan])
    logger.info(f"  Subiendo: {', '.join(a.name for a in faltan)}")
    _iniciar_subida(iframe)
    for espera in range(1, segundos + 1):
        page.wait_for_timeout(1000)
        texto = _texto_iframe(iframe)
        faltan = soportes_que_faltan(texto, archivos)
        if not faltan:
            logger.info(f"  Subida lista: los 3 «Activo» (después de {espera}s)")
            return
        filas = _filas_de_la_cola(iframe)
        en_cola, subidos = estado_de_la_cola(filas, faltan)
        if subidos and len(subidos) == len(faltan):
            logger.info(
                f"  Subidos ({espera}s): {', '.join(a.name for a in subidos)}. Quedan «Activo» "
                "al Confirmar, y ahí el portal revisa el CUV."
            )
            return
        url_errores = _pdf_de_errores(page)
        if url_errores:
            _screenshot_debug(page, f"soporte_rechazado_{info.get('nota', '')}")
            raise SoporteRechazado(
                "El portal rechazó un soporte y abrió su «RESULTADO DE ERRORES» "
                f"(míralo en pantalla; {url_errores[-80:]}). Sin subir: "
                f"{', '.join(a.name for a in faltan)}"
            )
        errores = errores_de_subida(texto, faltan)
        if errores:
            for nombre, que in errores.items():
                logger.warning(f"  El portal no aceptó {nombre}: {que!r}")
            break
        if espera == 10 and (en_cola or not filas):
            # Por si el primer clic no tomó. Si la cola no se pudo leer, como antes.
            _iniciar_subida(iframe)
    texto = " ".join(_texto_iframe(iframe).split())
    logger.warning(
        f"  No quedaron «Activo»: {', '.join(a.name for a in faltan)}. Sigo; el portal "
        f"lo dirá al botón verde. Lista del modal: {texto[:400]!r}"
    )


def _retipear_campo_viejo(page: Page, pantalla: str, nota: str) -> None:
    """Pasada 2 en la página de antes (un solo campo), sin cambios."""
    # Localizar el campo NC (mismo selector que pasada 1)
    campo_nota = campo_nota_de(page, pantalla)

    # Tipear con eventos OS reales (igual que pasada 1)
    for intento in range(1, 4):
        campo_nota.click()
        page.wait_for_timeout(150)
        campo_nota.press("Control+a")
        campo_nota.press("Delete")
        page.wait_for_timeout(100)
        page.keyboard.type(nota, delay=60)
        page.wait_for_timeout(300)
        valor = campo_nota.input_value()
        if valor == nota:
            break
        logger.warning(f"  pasada 2 intento {intento}: '{valor}' ≠ '{nota}', reintentando")
        if intento == 3:
            campo_nota.evaluate(
                "(el, v) => { el.value = v; "
                "el.dispatchEvent(new Event('input', {bubbles:true})); "
                "el.dispatchEvent(new Event('change', {bubbles:true})); }",
                nota,
            )

    if campo_nota.input_value() != nota:
        _screenshot_debug(page, f"pasada2_nc_mal_{nota}")
        raise PlaywrightTimeout(
            f"Pasada 2: no pude escribir NC '{nota}'; quedó '{campo_nota.input_value()}'"
        )

    campo_nota.press("Tab")
    page.wait_for_timeout(1500)
    logger.info(f"  Pasada 2: NC retipeada: {campo_nota.input_value()}")

    # Mismo modal "Mensajes" puede aparecer también en pasada 2 tras el
    # blur de la NC ("pendiente por cargar soportes obligatorios..."). Lo
    # cerramos antes de buscar el botón Confirmar del form principal.
    txt_modal2 = _cerrar_modal_mensajes(page, contexto="pasada2-tras-NC")
    if "no corresponde" in txt_modal2.lower() or "ministerio de salud" in txt_modal2.lower():
        _screenshot_debug(page, f"pasada2_nc_no_corresponde_{nota}")
        raise PlaywrightTimeout(
            f"Pasada 2: NC {nota} no corresponde con el CUV. Mensaje del portal: {txt_modal2[:200]}"
        )


def guardar_nc_segunda_pasada(page: Page, info: dict, pantalla: str = "conciliadas") -> None:
    """Pasada 2: re-entra al editor tras subir soportes, retipea la NC y
    clickea Confirmar (form principal) para PERSISTIR la NC en la BD.

    Workaround empírico descubierto por el usuario: en la pasada 1 (subir
    soportes), GeneXus sube los archivos pero NO guarda el campo NC del
    form principal cuando salimos a la grilla. En la pasada 2 (sin subir
    soportes, sólo NC + Confirmar) el form sí persiste el valor. La pasada
    3 (botón verde) ya valida contra la NC guardada y dispara el popup
    'Registro completado'.
    """
    nota = numero_para_el_portal(info, pantalla)

    # Esperar a que cargue el edit page
    page.wait_for_selector("text=Información General", timeout=10000)

    # La tabla nueva (09-11-2026): si la nota ya quedó guardada en una fila no
    # se escribe otra vez; si no, va en la primera libre. Sin tabla, el campo de
    # antes, igual que siempre.
    en_tabla = (
        pantalla == "conciliadas"
        and _nota_en_la_tabla(page, numero_completo(info), "pasada 2") is not None
    )
    if not en_tabla:
        _retipear_campo_viejo(page, pantalla, nota)

    # NO clickear Soportes NC — los archivos ya están subidos de la pasada 1.

    # Click Confirmar (form principal) para guardar y volver a la grilla
    boton_confirmar = (
        page.locator("button:visible, input[type='submit']:visible, input[type='button']:visible")
        .filter(has_text=re.compile(r"^\s*Confirmar\s*$"))
        .first
    )
    try:
        boton_confirmar.click(timeout=10000)
        logger.info("  Pasada 2: Click Confirmar (form principal) — guarda NC")
    except PlaywrightTimeout:
        page.locator(
            "input[value='Confirmar']:visible, button:has-text('Confirmar'):visible"
        ).last.click(timeout=10000)
        logger.info("  Pasada 2: Click Confirmar (fallback)")

    # Esperar a que vuelva a la grilla
    try:
        page.wait_for_url(PANTALLAS[pantalla]["grilla"], timeout=15000)
    except PlaywrightTimeout:
        if pantalla == "conciliadas":
            raise
        # En «Glosas Factura» de la respuesta no se sabe todavía si el
        # Confirmar devuelve a la grilla. Si el portal dejó un mensaje, se lee:
        # un rechazo para aquí; si no, la pasada 3 navega a la grilla igual.
        txt = _cerrar_modal_mensajes(page, contexto="pasada2-sin-volver")
        if mensaje_de_rechazo(txt):
            _screenshot_debug(page, f"pasada2_rechazada_{nota}")
            raise PlaywrightTimeout(f"Pasada 2: el portal no guardó la NC {nota}: {txt[:200]}")
        logger.warning("  Pasada 2: el Confirmar no volvió a la grilla; sigo a la pasada 3")
        page.wait_for_load_state("networkidle")
        logger.info("  Pasada 2: Confirmar pulsado (sin volver a la grilla)")
        return
    page.wait_for_load_state("networkidle")
    logger.info("  ✓ Pasada 2: NC guardada")


def ventanita_llego_tarde(page: Page, espera_ms: int = 15000) -> bool:
    """La ventanita de mensajes del botón verde llegó después de los primeros 15 s.

    23-11-2026, HUS452537 (nota 338297 del acta 918): el portal se demoró en
    contestar el botón verde. El robot dejó de esperar a los 15 s, y el
    pantallazo que tomó en ese momento ya mostraba «Registro completado». Salió
    SIN_CONFIRMACION sin pulsar Confirmar: la nota quedó enviada, pero sin
    pantallazo de cierre.
    """
    try:
        page.wait_for_selector("iframe[src*='mensajes']", timeout=espera_ms)
    except PlaywrightTimeout:
        return False
    page.wait_for_timeout(1500)
    return True


def enviar_y_confirmar(
    page: Page,
    factura_corta: str,
    pantalla: str = "conciliadas",
    evidencias_dir: Path | None = None,
) -> str:
    """Vuelve a la grilla, clickea el botón verde (Enviar/Finalizar) de la fila
    y confirma el popup 'Registro completado'.

    Este es el paso final tras la subida: el botón verde dispara la
    finalización de la conciliación y abre el popup de confirmación.
    """
    # 1. Volver a la grilla y re-filtrar (el modal pudo dejarnos en otra página)
    page.wait_for_timeout(1500)
    ir_a_pantalla(page, pantalla)
    filtrar_por_factura(page, factura_corta)
    page.wait_for_timeout(1500)

    # 2. Buscar la fila de la factura
    fila = page.locator("tr").filter(has_text=factura_corta).first
    try:
        fila.wait_for(state="visible", timeout=8000)
    except PlaywrightTimeout:
        if page.locator("text=No se encontraron registros").count() > 0:
            logger.info("  La factura ya no está en la grilla — finalizada antes de tiempo")
            return "OK_NO_EN_GRID"
        _screenshot_debug(page, f"fila_post_subida_{factura_corta}")
        return "SIN_FILA"

    # 3. Click en el botón verde (ActionExportFile2.png u otros íconos verdes
    # de envío/finalización en GeneXus). Es el segundo ícono al lado del lápiz.
    boton_verde = fila.locator(
        "a:has(img[src*='ActionExportFile']), "
        "a:has(img[src*='Export']), "
        "a[title*='Enviar' i], a[title*='Confirmar' i], a[title*='Finalizar' i], "
        "img[src*='ActionExportFile']:visible, "
        "img[title*='Enviar' i]:visible, img[title*='Confirmar' i]:visible"
    ).first
    try:
        boton_verde.wait_for(state="visible", timeout=5000)
        boton_verde.click()
        logger.info("  Click botón verde (Enviar/Finalizar)")
    except PlaywrightTimeout:
        _screenshot_debug(page, f"sin_boton_verde_{factura_corta}")
        return "SIN_BOTON_VERDE"

    # 4. Esperar el popup 'Mensajes' (puede ser éxito 'Registro completado' o
    # error 'NC no corresponde con el CUV')
    try:
        page.wait_for_selector("iframe[src*='mensajes']", timeout=15000)
        logger.info("  iframe mensajes.aspx apareció")
        page.wait_for_timeout(1500)
    except PlaywrightTimeout:
        logger.warning("  No apareció iframe de mensajes tras el botón verde")
        _screenshot_debug(page, "sin_iframe_mensajes_post_verde")
        if ventanita_llego_tarde(page):
            logger.info("  La ventanita de mensajes llegó tarde: sigo con ella")
        else:
            # Plan B: buscar un Confirmar visible en la página (popup no en iframe)
            try:
                page.locator(
                    "button:has-text('Confirmar'):visible, input[value='Confirmar']:visible"
                ).last.click(timeout=3000)
                logger.info("  Click Confirmar (sin iframe)")
                page.wait_for_timeout(2000)
                return "OK_SIN_IFRAME"
            except PlaywrightTimeout:
                return "SIN_CONFIRMACION"

    # 5. Leer el contenido del popup para distinguir éxito vs error. El portal
    # pinta primero el título («Información») y después el mensaje: se espera
    # a que haya algo más que el título y deje de cambiar.
    iframe_msj = page.frame_locator("iframe[src*='mensajes']")
    msg_txt = leer_mensaje_completo(page, iframe_msj)
    logger.info(f"  Mensaje del portal: {' '.join(msg_txt.split())[:200] or '(vacío)'}")
    if mensaje_de_rechazo(msg_txt):
        logger.error(f"  ✗ El portal rechazó: {msg_txt[:200]}")
        _screenshot_debug(page, f"validacion_rechazada_{factura_corta}")
        # Cerrar el popup para no contaminar la próxima factura
        try:
            iframe_msj.locator(
                "button:has-text('Confirmar'), input[value='Confirmar']"
            ).first.click(timeout=3000)
        except PlaywrightTimeout:
            pass  # adorno: cerrar el aviso; el resultado RECHAZADA ya se devuelve
        return f"RECHAZADA: {msg_txt[:120]}"

    # En «Glosas Factura» de la respuesta (pantalla nueva) solo es éxito lo que
    # el portal dice que lo es; cualquier otro mensaje se reporta tal cual.
    if pantalla == "rta-glosa" and not mensaje_de_exito(msg_txt):
        _screenshot_debug(page, f"mensaje_sin_confirmar_{factura_corta}")
        try:
            iframe_msj.locator(
                "button:has-text('Confirmar'), input[value='Confirmar']"
            ).first.click(timeout=3000)
        except PlaywrightTimeout:
            pass  # adorno: cerrar el aviso; el resultado SIN_CONFIRMAR ya se devuelve
        return f"SIN_CONFIRMAR: {' '.join(msg_txt.split())[:120]}"

    # Pantallazo para el GI con el «Registro completado» todavía a la vista,
    # con el mismo nombre que deja el robot de respuestas (HUS<n>_<fecha>_<hora>).
    _evidencia_registro(page, factura_corta, evidencias_dir)

    # 6. Es el popup de éxito — click en Confirmar (con retries)
    cerrado = False
    for intento in range(1, 4):
        try:
            iframe_msj.locator(
                "button:has-text('Confirmar'), input[value='Confirmar']"
            ).first.click(timeout=4000)
            logger.info(f"  Click Confirmar del popup (intento {intento})")
            cerrado = True
            break
        except PlaywrightTimeout:
            page.wait_for_timeout(1500)

    if not cerrado:
        try:
            iframe_msj.locator("body").press("Enter")
            logger.info("  Press Enter en el popup (forzar cierre)")
            cerrado = True
        except Exception:
            pass  # adorno: el éxito ya se confirmó arriba; si el aviso no cierra, abajo se dice «Popup quedó abierto»

    # 6. Verificar que el popup cerró
    page.wait_for_timeout(2000)
    iframe_sigue = page.locator("iframe[src*='mensajes']").count()
    if iframe_sigue == 0 or not page.locator("iframe[src*='mensajes']").first.is_visible():
        logger.info("  ✓ Popup cerrado, factura finalizada")
        return "OK"

    logger.warning("  Popup quedó abierto")
    _screenshot_debug(page, "popup_no_cerrado")
    return "OK_POPUP_ABIERTO"


def _evidencia_registro(page: Page, factura_corta: str, evidencias_dir: Path | None) -> None:
    if evidencias_dir is None:
        return
    try:
        from responder_glosas_simed import _screenshot_evidencia
    except Exception as e:  # pragma: no cover - el módulo vive al lado
        logger.warning(f"  No pude cargar el pantallazo de evidencia ({e})")
        return
    _screenshot_evidencia(page, factura_corta, evidencias_dir)


_TITULOS = {"INFORMACION", "MENSAJE", "MENSAJES", "ADVERTENCIA", "AVISO"}


def _solo_titulo(texto: str) -> bool:
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.upper().replace(":", " ").split()) in _TITULOS


def leer_mensaje_completo(page: Page, iframe_msj, segundos: float = 12) -> str:
    """Texto del diálogo de mensajes cuando ya trae más que el título y no cambia."""
    deadline = time.time() + segundos
    anterior = ""
    while time.time() < deadline:
        try:
            texto = (iframe_msj.locator("body").inner_text(timeout=1500) or "").strip()
        except Exception:
            texto = ""
        if texto and texto == anterior and not _solo_titulo(texto):
            return texto
        if texto:
            anterior = texto
        page.wait_for_timeout(300)
    return anterior


def mensaje_de_rechazo(texto: str) -> bool:
    """El portal no dejó enviar la factura.

    «pendiente» también es rechazo: «glosas pendientes por contestar» o
    «pendiente por cargar soportes obligatorios» quieren decir que la factura
    NO quedó enviada (hasta el 14-10-2026 eso se contaba como OK).
    """
    t = (texto or "").lower()
    return any(k in t for k in ("no corresponde", "ministerio de salud", "error", "pendiente"))


def mensaje_de_exito(texto: str) -> bool:
    """«Registro completado» y sus variantes; «incompleto» no cuenta."""
    up = unicodedata.normalize("NFKD", texto or "").upper()
    return "INCOMPLET" not in up and any(
        k in up for k in ("COMPLET", "EXITOS", "CARGAD", "GUARDAD")
    )


# ─── Orquestación ───────────────────────────────────────────────────────────


def procesar_una(
    page: Page,
    info: dict,
    pantalla: str = "conciliadas",
    evidencias_dir: Path | None = None,
) -> dict:
    nota = info["nota"]
    factura = info["factura"]
    factura_corta = info["factura_corta"]
    registro = {
        "nota": nota,
        "factura": factura,
        "gestor": info["gestor"],
        "carpeta": str(info["carpeta"]),
        "estado": "",
        "detalle": "",
    }

    # Validar que los 3 archivos existen
    if info["xml"] is None or info["json"] is None:
        registro["estado"] = "FALTAN_ARCHIVOS"
        faltan = []
        if info["xml"] is None:
            faltan.append("XML")
        if info["json"] is None:
            faltan.append("CUV/JSON")
        registro["detalle"] = "Faltan: " + ", ".join(faltan)
        return registro

    try:
        # PASADA 1: subir los soportes
        ir_a_pantalla(page, pantalla)
        filtrar_por_factura(page, factura_corta)
        abrir_factura_confirmando(page, factura_corta, pantalla)
        ingresar_nota_y_subir(page, info, pantalla)

        # PASADA 2: re-entrar, retipear NC y guardar con Confirmar form principal.
        # GeneXus no persiste la NC en la pasada 1 — necesitamos este segundo paso.
        ir_a_pantalla(page, pantalla)
        filtrar_por_factura(page, factura_corta)
        abrir_factura(page, factura_corta)
        guardar_nc_segunda_pasada(page, info, pantalla)

        # PASADA 3: click botón verde + confirmar popup 'Registro completado'
        estado = enviar_y_confirmar(page, factura_corta, pantalla, evidencias_dir)
        registro["estado"] = estado
    except ValorNoCuadra as e:
        registro["estado"] = "ACEPTADO_NO_CUADRA"
        registro["detalle"] = str(e)[:300]
    except NotaConOtroNumero as e:
        registro["estado"] = "NOTA_CON_OTRO_NUMERO"
        registro["detalle"] = str(e)[:300]
        _screenshot_debug(page, f"nota_con_otro_numero_{solo_digitos(str(nota))}")
    except SoporteRechazado as e:
        registro["estado"] = "SOPORTE_RECHAZADO"
        registro["detalle"] = str(e)[:300]
    except FacturaYaProcesada as e:
        registro["estado"] = "YA_PROCESADA"
        registro["detalle"] = str(e)[:200]
    except PlaywrightTimeout as e:
        registro["estado"] = "TIMEOUT"
        registro["detalle"] = str(e)[:200]
        _screenshot_debug(page, f"timeout_{nota}")
    except Exception as e:
        registro["estado"] = "ERROR"
        registro["detalle"] = f"{type(e).__name__}: {str(e)[:200]}"
        _screenshot_debug(page, f"error_{nota}")

    return registro


def escribir_reporte(resultados: list[dict], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    campos = ["nota", "factura", "gestor", "carpeta", "estado", "detalle"]
    with ruta.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=campos)
        writer.writeheader()
        for r in resultados:
            writer.writerow({k: r.get(k, "") for k in campos})
    logger.info(f"Reporte: {ruta}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--destino", type=Path, required=True, help="Base con subcarpetas <GESTOR>/<NOTA>/"
    )
    parser.add_argument(
        "--solo", type=str, help="Procesar solo esta NOTA (recomendado para test inicial)"
    )
    parser.add_argument(
        "--lista",
        type=Path,
        help="Excel/CSV/TSV con NOTA CREDITO: procesa SOLO esas notas "
        "(útil al reusar la carpeta destino con notas de lotes anteriores)",
    )
    parser.add_argument(
        "--todas", action="store_true", help="Procesar todas las facturas encontradas"
    )
    parser.add_argument(
        "--con-cabeza", action="store_true", help="Mostrar el browser (no headless)"
    )
    parser.add_argument(
        "--pantalla",
        choices=sorted(PANTALLAS),
        default="conciliadas",
        help="Dónde va la nota: 'conciliadas' (nota de un acta, la de siempre) o "
        "'rta-glosa' (nota de aceptación de un trámite de objeción: va en "
        "«Glosas Factura», campo «Nota Credito Rta Glosa»).",
    )
    parser.add_argument(
        "--portal",
        choices=sorted(PORTALES),
        default="simed",
        help="A qué portal se sube: 'simed' (el del Dispensario, el de siempre) o "
        "'armada' (armada.tool.com.co, el mismo programa).",
    )
    parser.add_argument("--lento", action="store_true", help="Frenar 500ms entre acciones (debug)")
    parser.add_argument("--reporte", type=Path, default=Path("reporte_carga_simed.csv"))
    parser.add_argument(
        "--evidencias-dir",
        type=Path,
        default=None,
        help="Carpeta para el pantallazo de «Registro completado» de cada factura "
        "(HUS<n>_<fecha>_<hora>.png, el mismo nombre del robot de respuestas). "
        "Por defecto no se toma.",
    )
    parser.add_argument("--log", type=Path, default=None)
    args = parser.parse_args()

    setup_logging(args.log)
    if sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta playwright.\n"
            "Instalalo con:\n"
            "    py -m pip install playwright\n"
            "    py -m playwright install chromium\n"
        )
        return 2

    if not args.solo and not args.todas and not args.lista:
        logger.error("Pasá --solo <NOTA> para test, --lista <archivo> para un lote, o --todas.")
        return 1
    if not args.destino.is_dir():
        logger.error(f"--destino no existe: {args.destino}")
        return 1

    solo_set = None
    if args.lista:
        if not args.lista.is_file():
            logger.error(f"--lista no existe: {args.lista}")
            return 1
        solo_set = cargar_lista_notas(args.lista)
        if not solo_set:
            logger.error(f"--lista no devolvió ninguna nota válida: {args.lista}")
            return 1
        logger.info(f"Lista del lote: {len(solo_set)} notas a procesar")

    usar_portal(args.portal)
    conf_portal = PORTALES[args.portal]
    user, password = cargar_credenciales(args.portal)
    logger.info(f"Portal {conf_portal['nombre']} ({conf_portal['base']}), usuario {user}")

    carpetas = buscar_carpetas(args.destino, solo=args.solo, solo_set=solo_set)
    if not carpetas:
        logger.error(f"No encontré carpetas con PDF NC_*_HUS*.pdf bajo {args.destino}")
        return 1
    logger.info(f"Facturas a procesar: {len(carpetas)} (pantalla: {args.pantalla})")

    # Si vino una lista, avisar (y registrar) las notas que NO tienen carpeta con
    # PDF — antes se omitían en silencio y podían quedar facturas sin cargar.
    faltan_carpeta: list[dict] = []
    if solo_set is not None:
        notas_con_carpeta = {solo_digitos(c["nota"]) for c in carpetas}
        sin_carpeta = sorted(n for n in solo_set if solo_digitos(n) not in notas_con_carpeta)
        if sin_carpeta:
            logger.warning(
                f"{len(sin_carpeta)} notas de la lista NO tienen carpeta con PDF "
                f"NC_*.pdf (no se cargarán): {', '.join(sin_carpeta[:30])}"
                f"{'...' if len(sin_carpeta) > 30 else ''}"
            )
            for nota in sin_carpeta:
                faltan_carpeta.append(
                    {
                        "nota": nota,
                        "factura": "",
                        "gestor": "",
                        "carpeta": "",
                        "estado": "SIN_CARPETA",
                        "detalle": "La nota está en la lista pero no hay carpeta con NC_*.pdf",
                    }
                )

    resultados: list[dict] = list(faltan_carpeta)
    no_entro = ""
    inicio = time.time()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=not args.con_cabeza,
                slow_mo=500 if args.lento else 0,
            )
            context = browser.new_context(accept_downloads=False)
            page = context.new_page()
            page.set_default_timeout(20000)

            try:
                login(page, user, password)
            except LoginFallido as e:
                no_entro = str(e)
                for c in carpetas:
                    resultados.append(
                        {
                            "nota": c["nota"],
                            "factura": c["factura"],
                            "gestor": c["gestor"],
                            "carpeta": str(c["carpeta"]),
                            "estado": SIN_INTENTAR,
                            "detalle": no_entro,
                        }
                    )
            else:
                procesar_lote(
                    page,
                    carpetas,
                    args.pantalla,
                    args.evidencias_dir,
                    resultados,
                    lambda vieja: sesion_nueva(browser, vieja, user, password),
                )

            # Cierra también la sesión nueva, si hubo que volver a entrar.
            browser.close()
    finally:
        escribir_reporte(resultados, args.reporte)
        dur = time.time() - inicio
        resumen: dict[str, int] = {}
        for r in resultados:
            resumen[r["estado"]] = resumen.get(r["estado"], 0) + 1
        logger.info("=" * 60)
        logger.info("RESUMEN FINAL")
        logger.info(f"  Facturas procesadas: {len(resultados)} en {dur / 60:.1f} min")
        for k, n in sorted(resumen.items(), key=lambda kv: -kv[1]):
            logger.info(f"    {k}: {n}")
        dudosas = dudosas_tras_falla(resultados)
        if dudosas:
            logger.warning(
                f"  OJO: {len(dudosas)} YA_PROCESADA llegaron después de una falla. "
                f"Confírmelas en el SIMED antes de darlas por enviadas: {', '.join(dudosas)}"
            )

    if no_entro:
        logger.error(no_entro)
        logger.error("No se subió ninguna nota. Cuando entre, se corre el mismo comando.")
        return 2
    problemas = sum(n for k, n in resumen.items() if k != "OK")
    return 0 if problemas == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
