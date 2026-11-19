"""Etapa 5 de una auditoría documental: qué trae cada página del PDF de cada factura.
SOLO LEE los originales. Escribe en la base de la auditoría y en la carpeta de
resultados.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS. Las reglas
están en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a GC-08. Yesid
aprobó el OCR local el 19-11-2026 (GC-08) y ese día pidió el resultado así: «si de
las facturas glosadas que son tantas si trae el soporte en el pdf tal con folio tal».

QUÉ HACE, sobre la base de las etapas 1 y 2 y con el cruce por nombre de
`relacionar.py`:
 1. Toma las facturas con la glosa 8.1 (la de los soportes), o todas con
    `--todas`, y el PDF que lleva el número de cada una.
 2. De cada PDF distinto (por la huella), lee cada página:
    - la que trae texto digital, con ese texto (lo sacó la etapa 2);
    - la escaneada, con OCR en el PC: PyMuPDF y el idioma español de Tesseract
      (`spa.traineddata`), sin internet y sin IA. El texto queda en la base, con el
      método «OCR» y una medida de su calidad.
 3. Dice qué es cada página (factura, historia clínica, epicrisis, autorización,
    orden, resultados, recibido del usuario…) por las palabras que trae, y guarda la
    frase que lo muestra. Es una clase PRELIMINAR: se revisa a mano.
 4. Entrega:
    - `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/FOLIOS_POR_FACTURA_<fecha>.xlsx`: por
      factura, qué trae su PDF y en qué página; y por página, la clase y la frase;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

EL IDIOMA DEL OCR. Va en `13_HERRAMIENTAS_Y_SCRIPTS\\tessdata\\spa.traineddata`.
`--bajar-idioma` lo baja una sola vez del registro público de npm (el paquete
@tesseract.js-data/spa 1.0.0, el mismo que se probó el 19-11) y comprueba su huella
antes de guardarlo. Esa descarga es lo único que sale a internet, y no lleva nada
del caso: es pedir un archivo público.

LO QUE NO HACE. No compara con el Anexo Técnico 5 de la Resolución 3047 de 2008:
su texto oficial no está cargado. No es una auditoría médica: no dice si el
servicio se prestó (GC-06). «Página» es la del PDF: el folio que trae sellado el
papel puede ser otro.

PILOTO (G-31). `--piloto N` lee N PDF repartidos en toda la lista y calcula cuánto
tardaría el resto.
LAS CLASES SE PUEDEN AFINAR SIN REPETIR EL OCR (versión 2, 19-11): el texto de cada
página queda en la base. Si cambian las reglas de las clases o de la calidad, al
volver a correrlo se recalculan con ese texto, en segundos.
LOS PDF VACÍOS (0 bytes) no se leen: se anotan aparte, con dónde están.
SE PUEDE CORTAR (Ctrl+C) Y SEGUIR: cada PDF se guarda de una sola vez.
VARIOS A LA VEZ: el OCR corre en varios procesos (`--procesos`; por defecto, los
núcleos del PC menos uno, hasta 4).
LOS ORIGINALES NO SE TOCAN (GC-02): se abren para leer y nada se descomprime al disco.
PRIVACIDAD (GC-03): en pantalla y en el resumen para el chat solo salen cifras. El
texto de las páginas y las frases se quedan en el PC.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import contextlib
import datetime as dt
import gzip
import hashlib
import io
import multiprocessing
import os
import re
import sqlite3
import sys
import tarfile
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-11-19.2"
METODO_OCR = "OCR"
METODO_DIGITAL = "TEXTO_DIGITAL"  # el de la etapa 2
SIN_LEER = "SIN_LEER"
MIN_CARACTERES = 30  # menos letras que esto: página ilegible o en blanco
DPI = 300
SEGUNDOS_POR_PAGINA = 0.7  # lo que tardó el OCR en la prueba del 19-11; el piloto lo mide
MAX_PROCESOS = 4
ERRORES_PARA_PARAR = 5  # si las primeras páginas fallan todas, el OCR está mal armado

# El idioma español del OCR: el paquete público de npm que se probó el 19-11-2026.
URL_DEL_IDIOMA = "https://registry.npmjs.org/@tesseract.js-data/spa/-/spa-1.0.0.tgz"
MIEMBRO_DEL_IDIOMA = "package/4.0.0/spa.traineddata.gz"
HUELLA_DEL_IDIOMA = "0b0fcbb4665189e01ab8019e591f014dd7260460de072543edd4b2cb4ede7c96"

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS folios (
    documento_id INTEGER NOT NULL, pagina INTEGER NOT NULL,
    metodo TEXT, caracteres INTEGER, calidad REAL,
    clase TEXT, evidencia TEXT, version TEXT,
    PRIMARY KEY(documento_id, pagina));
CREATE TABLE IF NOT EXISTS folios_hechos (
    documento_id INTEGER PRIMARY KEY, paginas INTEGER, con_ocr INTEGER,
    segundos REAL, error TEXT, version TEXT, fin TEXT);
"""

# ═══════════════════════════════════════════════════════════════════════
#  Qué es cada página, por sus palabras
# ═══════════════════════════════════════════════════════════════════════

# (clase, frases fuertes, frases débiles). Se buscan en el texto sin tildes y en
# mayúsculas. Manda el título: si una frase fuerte sale en las primeras letras de
# la página, gana la clase de la que salga primero. Si no, gana la que sume más
# puntos (fuerte 3, débil 1).
_CLASES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "factura",
        (
            r"FACTURA\s+(ELECTRONICA\s+)?DE\s+VENTA",
            r"\bCUFE\b",
            r"RESOLUCION\s+(DE\s+)?(FACTURACION|DIAN)",
            r"TOTAL\s+A\s+PAGAR",
        ),
        (r"\bFACTURA\b", r"VALOR\s+TOTAL", r"\bSUBTOTAL\b", r"\bNIT\b"),
    ),
    (
        "detalle de cargos",
        (
            r"DETALLE\s+DE\s+(LOS\s+)?CARGOS",
            r"RELACION\s+DE\s+CARGOS",
            r"DETALLE\s+DE\s+LA\s+CUENTA",
            r"HOJA\s+DE\s+GASTOS",
        ),
        (r"VALOR\s+UNITARIO", r"\bCANTIDAD\b"),
    ),
    (
        "epicrisis",
        (r"\bEPICRISIS\b", r"RESUMEN\s+DE\s+EGRESO"),
        (r"FECHA\s+DE\s+EGRESO", r"CONDICION(ES)?\s+DE\s+(EGRESO|SALIDA)"),
    ),
    (
        "historia clínica",
        (
            r"HISTORIA\s+CLINICA",
            r"MOTIVO\s+DE\s+(LA\s+)?CONSULTA",
            r"ENFERMEDAD\s+ACTUAL",
            r"EXAMEN\s+FISICO",
            r"\bANAMNESIS\b",
            r"NOTAS?\s+DE\s+(EVOLUCION|ENFERMERIA)",
            r"EVOLUCION\s+MEDICA",
            r"NOTAS?\s+MEDICAS?",
            r"HOJA\s+DE\s+SIGNOS\s+VITALES",
            r"CONTROL\s+DE\s+LIQUIDOS",
            r"\bINTERCONSULTA\b",
            r"VALORACION\s+(INICIAL|MEDICA|POR\s+ESPECIALISTA)",
        ),
        (
            r"\bEVOLUCION\b",
            r"\bANTECEDENTES\b",
            r"IMPRESION\s+DIAGNOSTICA",
            r"\bDIAGNOSTICO\b",
            r"SIGNOS\s+VITALES",
            r"PLAN\s+DE\s+MANEJO",
        ),
    ),
    (
        "atención de urgencias",
        (
            r"\bTRIAGE\b",
            r"HOJA\s+DE\s+(ATENCION\s+DE\s+)?URGENCIAS",
            r"ATENCION\s+INICIAL\s+DE\s+URGENCIAS",
        ),
        (r"\bURGENCIAS\b",),
    ),
    (
        "referencia o traslado",
        (
            r"REFERENCIA\s+Y\s+CONTRARREFERENCIA",
            r"HOJA\s+DE\s+(REFERENCIA|TRASLADO|REMISION)",
            r"TRASLADO\s+ASISTENCIAL",
        ),
        (r"\bREMISION\b", r"\bAMBULANCIA\b"),
    ),
    (
        "consentimiento informado",
        (r"CONSENTIMIENTO\s+INFORMADO",),
        (r"\bCONSENTIMIENTO\b",),
    ),
    (
        # Va antes que la autorización: «SOLICITUD DE AUTORIZACIÓN DE SERVICIOS» es
        # la solicitud, no la autorización.
        "solicitud de autorización",
        (r"SOLICITUD\s+DE\s+AUTORIZACION",),
        (),
    ),
    (
        "autorización",
        (
            r"AUTORIZACION\s+DE\s+SERVICIOS",
            r"(NUMERO|NO|N)\.?\s+DE\s+AUTORIZACION",
            r"CODIGO\s+DE\s+AUTORIZACION",
        ),
        (r"\bAUTORIZACION\b", r"\bAUTORIZADO\b"),
    ),
    (
        "orden o fórmula médica",
        (
            r"ORDEN(ES)?\s+MEDICAS?",
            r"FORMULA\s+MEDICA",
            r"\bPRESCRIPCION\b",
            r"SOLICITUD\s+DE\s+(SERVICIOS|EXAMENES|PROCEDIMIENTOS)",
            r"\bMIPRES\b",
        ),
        (r"\bORDEN\b", r"\bFORMULA\b"),
    ),
    (
        "resultado de apoyo diagnóstico",
        (
            r"LABORATORIO\s+CLINICO",
            r"\bHEMOGRAMA\b",
            r"\bUROANALISIS\b",
            r"INFORME\s+RADIOLOGICO",
            r"\bECOGRAFIA\b",
            r"\bRADIOGRAFIA\b",
            r"VALORES\s+DE\s+REFERENCIA",
            r"\bTOMOGRAFIA\b",
            r"RESONANCIA\s+MAGNETICA",
            r"\bELECTROCARDIOGRAMA\b",
            r"INFORME\s+DE\s+PATOLOGIA",
            r"QUIMICA\s+SANGUINEA",
        ),
        (r"\bRESULTADOS?\b", r"\bLABORATORIO\b"),
    ),
    (
        "administración de medicamentos",
        (r"ADMINISTRACION\s+DE\s+MEDICAMENTOS", r"\bKARDEX\b", r"HOJA\s+DE\s+MEDICAMENTOS"),
        (r"\bMEDICAMENTOS?\b", r"\bDOSIS\b"),
    ),
    (
        "descripción quirúrgica",
        (r"DESCRIPCION\s+QUIRURGICA", r"NOTA\s+OPERATORIA", r"PROCEDIMIENTO\s+QUIRURGICO"),
        (r"\bCIRUJANO\b",),
    ),
    (
        "registro de anestesia",
        (r"REGISTRO\s+DE\s+ANESTESIA", r"RECORD\s+ANESTESICO"),
        (r"\bANESTESIA\b",),
    ),
    (
        "recibido del usuario",
        (
            r"FIRMA\s+DEL\s+(USUARIO|PACIENTE|ACOMPANANTE|RESPONSABLE)",
            r"RECIBI\s+A\s+SATISFACCION",
            r"COMPROBANTE\s+DE\s+(RECIBIDO|ATENCION)",
            r"CONSTANCIA\s+DE\s+ATENCION",
        ),
        (r"\bHUELLA\b",),
    ),
    (
        "RIPS",
        (r"\bRIPS\b", r"REGISTRO\s+INDIVIDUAL\s+DE\s+PRESTACION"),
        (),
    ),
    (
        "listado de radicación",
        (
            r"RELACION\s+DE\s+(CUENTAS|FACTURAS)",
            r"OFICIO\s+REMISORIO",
            r"RADICACION\s+DE\s+(CUENTAS|FACTURAS)",
        ),
        (r"\bRADICAD[OA]\b", r"\bRADICACION\b"),
    ),
    (
        "documento de identidad",
        (r"CEDULA\s+DE\s+CIUDADANIA", r"\bREGISTRADURIA\b", r"TARJETA\s+DE\s+IDENTIDAD"),
        (),
    ),
    (
        "afiliación",
        (
            r"CERTIFICADO\s+DE\s+AFILIACION",
            r"\bBDUA\b",
            r"BASE\s+DE\s+DATOS\s+UNICA",
            r"COMPROBADOR\s+DE\s+DERECHOS",
        ),
        (r"\bAFILIAD[OA]\b",),
    ),
    (
        "contrato",
        (r"CONTRATO\s+(DE\s+PRESTACION|NO\b|N\.)", r"\bOTROSI\b"),
        (r"\bCLAUSULA\b", r"\bCONTRATANTE\b"),
    ),
)
_COMPILADAS = tuple(
    (clase, tuple(re.compile(p) for p in fuertes), tuple(re.compile(p) for p in debiles))
    for clase, fuertes, debiles in _CLASES
)
ILEGIBLE = "ilegible o en blanco"
SIN_CLASE = "sin clase"
NO_SE_LEYO = "no se pudo leer"
_NO_SON_SOPORTE = frozenset({ILEGIBLE, SIN_CLASE, NO_SE_LEYO})
_LARGO_DEL_TITULO = 300  # las primeras letras de la página, donde suele ir el título
_MAX_POR_FRASE = 3  # una frase repetida no gana sola la página
_MIN_PUNTOS = 2

# Lo que se le pregunta al PDF de cada factura, con las clases que lo contestan.
CLINICAS = frozenset(
    {
        "historia clínica",
        "epicrisis",
        "atención de urgencias",
        "referencia o traslado",
        "consentimiento informado",
        "administración de medicamentos",
        "descripción quirúrgica",
        "registro de anestesia",
    }
)
COBRO = frozenset({"factura", "detalle de cargos"})
PREGUNTAS: tuple[tuple[str, frozenset[str]], ...] = (
    ("trae factura", frozenset({"factura"})),
    ("trae detalle de cargos", frozenset({"detalle de cargos"})),
    ("trae registros clínicos", CLINICAS),
    ("trae autorización", frozenset({"autorización"})),
    ("trae orden o fórmula", frozenset({"orden o fórmula médica"})),
    ("trae resultados de apoyo diagnóstico", frozenset({"resultado de apoyo diagnóstico"})),
    ("trae recibido del usuario", frozenset({"recibido del usuario"})),
)


def normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes y con un solo espacio: así se buscan las frases."""
    return re.sub(r"\s+", " ", rl._sin_tildes(texto or "").upper()).strip()


def _frase(t: str, m: re.Match) -> str:
    return t[max(0, m.start() - 30) : m.end() + 50].strip()


def clasificar_pagina(texto: str) -> tuple[str, str]:
    """(clase, frase que la muestra) de una página, por sus palabras. La frase sale
    del mismo texto, con un poco de contexto."""
    t = normalizar(texto)
    if len(t) < MIN_CARACTERES:
        return ILEGIBLE, ""
    titulo: tuple[int, str, str] | None = None  # (posición, clase, frase)
    mejor: tuple[int, int, str, str] = (0, 0, SIN_CLASE, "")  # (puntos, -posición, clase, frase)
    for clase, fuertes, debiles in _COMPILADAS:
        puntos, pos, frase = 0, len(t), ""
        for peso, patrones in ((3, fuertes), (1, debiles)):
            for patron in patrones:
                for n, m in enumerate(patron.finditer(t)):
                    if n >= _MAX_POR_FRASE:
                        break
                    puntos += peso
                    if m.start() < pos:
                        pos, frase = m.start(), _frase(t, m)
                    if peso == 3 and m.start() < _LARGO_DEL_TITULO:
                        if titulo is None or m.start() < titulo[0]:
                            titulo = (m.start(), clase, _frase(t, m))
        if (puntos, -pos) > mejor[:2]:
            mejor = (puntos, -pos, clase, frase)
    if titulo is not None:
        return titulo[1], titulo[2]
    if mejor[0] < _MIN_PUNTOS:
        return SIN_CLASE, ""
    return mejor[2], mejor[3]


# La calidad del OCR. Un pedazo de texto (lo que va entre espacios) está «limpio» si
# es una palabra, un número (valores, fechas, horas) o un código (FE139632, 500MG).
# La palabra va toda en mayúsculas, toda en minúsculas o con mayúscula inicial. El
# ruido del OCR mezcla letras, números y signos sin orden.
# La primera versión (19-11) solo contaba las palabras de puras letras, y castigaba a
# las facturas por sus números: una factura inventada, leída sin un error, daba 0,54
# («regular»). Con esta medida da 0,92; una página de puro ruido da 0,23.
_PEDAZO_LIMPIO = re.compile(
    r"^(?:[^\W\d_]+|[$]?\d+(?:[.,:/-]\d+)*%?|[^\W\d_]{1,5}-?\d+[^\W\d_]?|\d+[^\W\d_]{1,3})$"
)
_BORDES = ".,;:()[]{}\"'¡!¿?«»*"
_REGLAS_DE_CALIDAD = 2  # súbalo si cambia _pedazo_limpio: las páginas se recalculan solas


def _pedazo_limpio(p: str) -> bool:
    if not _PEDAZO_LIMPIO.match(p):
        return False
    if p.isalpha():
        return p.isupper() or p.islower() or p.istitle()
    return True


def calidad_del_texto(texto: str) -> float:
    """Qué tan bien salió el OCR, de 0 a 1: la parte de los pedazos de tres o más
    caracteres que están limpios. 1 es texto limpio; cerca de 0, ruido."""
    pedazos = [p.strip(_BORDES) for p in (texto or "").split()]
    pedazos = [p for p in pedazos if len(p) >= 3]
    if not pedazos:
        return 0.0
    return round(sum(1 for p in pedazos if _pedazo_limpio(p)) / len(pedazos), 2)


def _huella_de_las_reglas() -> str:
    """Cambia sola cuando cambian las clases o la medida de calidad. Entonces las
    páginas ya leídas se vuelven a clasificar con el texto guardado, sin repetir el OCR."""
    reglas = (
        _CLASES,
        _LARGO_DEL_TITULO,
        _MAX_POR_FRASE,
        _MIN_PUNTOS,
        MIN_CARACTERES,
        _PEDAZO_LIMPIO.pattern,
        _BORDES,
        _REGLAS_DE_CALIDAD,
    )
    return "reglas-" + hashlib.sha256(repr(reglas).encode("utf-8")).hexdigest()[:10]


VERSION_DE_LAS_REGLAS = _huella_de_las_reglas()


def rangos(numeros: list[int]) -> str:
    """[1, 2, 3, 5] → «1-3, 5»."""
    tramos: list[list[int]] = []
    for n in sorted(set(numeros)):
        if tramos and tramos[-1][1] == n - 1:
            tramos[-1][1] = n
        else:
            tramos.append([n, n])
    return ", ".join(f"{a}-{b}" if b != a else str(a) for a, b in tramos)


def paginas_texto(numeros: list[int]) -> str:
    """«pág. 3» o «págs. 2-4, 7»."""
    return ("pág. " if len(set(numeros)) == 1 else "págs. ") + rangos(numeros)


def numero_en_el_texto(numero: str, texto: str) -> bool:
    """¿El número de la factura aparece en la página, como número suelto?"""
    return re.search(rf"(?<!\d)0*{re.escape(numero)}(?!\d)", texto or "") is not None


# ═══════════════════════════════════════════════════════════════════════
#  Leer los documentos y el OCR, en el PC
# ═══════════════════════════════════════════════════════════════════════


def ocr_de_la_pagina(pagina, tessdata: str, dpi: int = DPI) -> str:
    """El texto de una página escaneada, con el OCR que trae PyMuPDF y el idioma
    español. No usa internet."""
    tp = pagina.get_textpage_ocr(language="spa", dpi=dpi, full=True, tessdata=tessdata)
    return pagina.get_text(textpage=tp)


VACIO = "vacío (0 bytes)"


@contextlib.contextmanager
def _sin_avisos_del_ocr():
    """El OCR (Tesseract) escribe en la pantalla avisos como «Image too small to
    scale!!» cuando encuentra rayas de 1 o 2 puntos. No son errores, y en la primera
    corrida del 19-11 llenaron la pantalla. Mientras corre el OCR, lo que escribe por
    ese lado va a ninguna parte; los errores de verdad siguen llegando, en el resultado."""
    try:
        sys.stderr.flush()
        guardado = os.dup(2)
    except (OSError, ValueError):  # sin una salida de errores de verdad: no hay que tapar
        yield
        return
    nulo = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(nulo, 2)
        yield
    finally:
        os.dup2(guardado, 2)
        os.close(guardado)
        os.close(nulo)


def ocr_del_documento(datos: bytes, paginas: list[int] | None, tessdata: str, dpi: int) -> dict:
    """El OCR de las páginas pedidas de un PDF (todas, si `paginas` es None). Puede
    correr en otro proceso: recibe los bytes y devuelve los textos, sin tocar la base."""
    r: dict = {"total": 0, "textos": {}, "error": None}
    if not datos:
        r["error"] = VACIO
        return r
    fitz = rc._pymupdf()
    try:
        doc = fitz.open(stream=datos, filetype="pdf")
    except Exception as e:  # noqa: BLE001 — un PDF dañado no detiene la lectura
        r["error"] = f"no abre: {type(e).__name__}"
        return r
    try:
        if doc.needs_pass:
            r["error"] = "protegido con clave"
            return r
        r["total"] = doc.page_count
        with _sin_avisos_del_ocr():
            for n in paginas if paginas is not None else range(1, doc.page_count + 1):
                if not 1 <= n <= doc.page_count:
                    continue
                try:
                    r["textos"][n] = (ocr_de_la_pagina(doc[n - 1], tessdata, dpi), None)
                except Exception as e:  # noqa: BLE001 — una página mala no tumba el PDF
                    r["textos"][n] = ("", f"{type(e).__name__}: {e}"[:200])
    finally:
        doc.close()
    return r


class Lector:
    """Lee documentos en memoria: sueltos, dentro de un ZIP o de un ZIP de adentro.
    Nada se escribe al disco. Deja abierto el último ZIP (y el último ZIP de adentro),
    porque los PDF de un mismo ZIP se leen seguidos."""

    def __init__(self, raices: dict[int, Path]):
        self.raices = raices
        self._zip: tuple[str | None, zipfile.ZipFile | None] = (None, None)
        self._adentro: tuple[tuple | None, zipfile.ZipFile | None] = (None, None)

    def leer(self, origen: int, rel: str, ruta_interna: str) -> bytes:
        ruta = rc.ruta_para_abrir(self.raices[origen], rel)
        if not ruta_interna:
            with open(ruta, "rb") as f:  # solo lectura
                return f.read()
        if self._zip[0] != ruta:
            self.cerrar()
            self._zip = (ruta, zipfile.ZipFile(ruta))
        zf = self._zip[1]
        if "!/" not in ruta_interna:
            return zf.read(ruta_interna)
        interno, miembro = ruta_interna.split("!/", 1)
        if self._adentro[0] != (ruta, interno):
            if self._adentro[1] is not None:
                self._adentro[1].close()
            if zf.getinfo(interno).file_size <= rc.TOPE_EN_MEMORIA:
                fuente = io.BytesIO(zf.read(interno))
            else:
                fuente = zf.open(interno)  # muy grande para la memoria: se lee por partes
            self._adentro = ((ruta, interno), zipfile.ZipFile(fuente))
        return self._adentro[1].read(miembro)

    def cerrar(self) -> None:
        for _clave, z in (self._adentro, self._zip):
            if z is not None:
                z.close()
        self._zip = (None, None)
        self._adentro = (None, None)


class _EnEsteProceso:
    """Hace lo mismo que un grupo de procesos, pero aquí mismo (con --procesos 1)."""

    def submit(self, funcion, *args) -> cf.Future:
        futuro: cf.Future = cf.Future()
        try:
            futuro.set_result(funcion(*args))
        except BaseException as e:  # noqa: BLE001 — se entrega como en un proceso aparte
            futuro.set_exception(e)
        return futuro

    def shutdown(self, wait: bool = True, cancel_futures: bool = False) -> None:
        pass


def procesos_por_defecto() -> int:
    return max(1, min(MAX_PROCESOS, (os.cpu_count() or 2) - 1))


def bajar_idioma(carpeta: Path, url: str = URL_DEL_IDIOMA) -> str | None:
    """Baja `spa.traineddata` del registro público de npm y lo guarda solo si su
    huella es la del archivo probado. Devuelve por qué no se pudo, o None."""
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=120) as r:  # noqa: S310 — dirección fija
            paquete = r.read()
        with tarfile.open(fileobj=io.BytesIO(paquete), mode="r:gz") as tar:
            miembro = tar.extractfile(MIEMBRO_DEL_IDIOMA)
            if miembro is None:
                return "el paquete no trae el idioma español"
            datos = gzip.decompress(miembro.read())
    except Exception as e:  # noqa: BLE001 — sin internet o paquete cambiado
        return f"no se pudo bajar ({type(e).__name__}: {e})"
    huella = hashlib.sha256(datos).hexdigest()
    if huella != HUELLA_DEL_IDIOMA:
        return f"lo que se bajó no es el archivo probado (huella {huella[:12]}…): no se guardó"
    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = carpeta / "spa.traineddata.bajando"
    temporal.write_bytes(datos)
    temporal.replace(carpeta / "spa.traineddata")
    return None


# ═══════════════════════════════════════════════════════════════════════
#  La base
# ═══════════════════════════════════════════════════════════════════════


def abrir(destino: Path) -> sqlite3.Connection | str:
    ruta = destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE
    if not ruta.exists():
        return f"no está la base de la auditoría ({ruta}). Primero el reconocimiento y la etapa 2"
    con = sqlite3.connect(str(ruta), timeout=60)
    if not {"origenes", "archivos", "documentos", "paginas"} <= rl._tablas(con):
        con.close()
        return "falta la etapa 2 (PROCESAR_AUDITORIA): sin ella no se sabe qué páginas traen texto"
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(_ESQUEMA)
    con.commit()
    con.isolation_level = None  # las transacciones las abre y cierra este programa
    return con


def _lugar(d: dict) -> str:
    lugar = f"origen {d['origen']}: {d['archivo']}"
    return lugar + (f" → {d['ruta_interna']}" if d["ruta_interna"] else "")


def objetivos(
    con: sqlite3.Connection, facturas: list[dict], rel: dict, primero: set[str], todas: bool
) -> tuple[list[int], dict[str, list[int]], dict[tuple[str, int], list[str]], dict[str, list[str]]]:
    """(los PDF distintos por leer, en orden; de cada factura, sus PDF distintos; de
    cada factura y PDF distinto, dónde están las copias de esa factura; y de cada
    factura, dónde están sus PDF vacíos). Los de las facturas de `primero` (la 8.1) van
    antes, y dentro de cada grupo, por ZIP. Una copia se cambia por el primer documento
    con su misma huella: sus páginas se leen una sola vez. Un PDF vacío (0 bytes) no se
    lee: se anota aparte."""
    ids, donde = {}, {}
    for i, a, r, igual in con.execute(
        "SELECT id, archivo_id, ruta_interna, igual_a FROM documentos"
    ):
        ids[(a, r)] = igual or i
        donde[i] = (a, r)
    orden = [f for f in facturas if f["numero"] in primero]
    if todas:
        orden += [f for f in facturas if f["numero"] not in primero]
    por_factura: dict[str, list[int]] = {}
    lugares: dict[tuple[str, int], list[str]] = defaultdict(list)
    vacios: dict[str, list[str]] = defaultdict(list)
    grupos: tuple[list[int], list[int]] = ([], [])
    vistos: set[int] = set()
    for f in orden:
        docs: list[int] = []
        for d in rel["pdf_de"].get(f["numero"], []):
            if not d.get("tamano"):
                vacios[f["numero"]].append(_lugar(d))
                continue
            original = ids.get((d["archivo_id"], d["ruta_interna"]))
            if original is None:
                continue
            if original not in docs:
                docs.append(original)
            lugares[(f["numero"], original)].append(_lugar(d))
            if original not in vistos:
                vistos.add(original)
                grupos[0 if f["numero"] in primero else 1].append(original)
        por_factura[f["numero"]] = docs
    lista = sorted(grupos[0], key=donde.get) + sorted(grupos[1], key=donde.get)
    return lista, por_factura, lugares, vacios


def _en_lotes(con: sqlite3.Connection, sql: str, ids: list[int]):
    """Corre `sql` (con «{marcas}» donde van los ids) en lotes de 500."""
    for i in range(0, len(ids), 500):
        lote = ids[i : i + 500]
        yield from con.execute(sql.format(marcas=",".join("?" * len(lote))), lote)


def paginas_sin_texto(con: sqlite3.Connection, documentos: list[int]) -> int:
    """Cuántas páginas de esos documentos no traen texto digital: las del OCR. Un
    documento que la etapa 2 no pudo leer cuenta con las páginas que diga la base."""
    total = 0
    con_filas: set[int] = set()
    for d, n in _en_lotes(
        con,
        "SELECT documento_id, SUM(con_texto = 0) FROM paginas WHERE metodo = 'TEXTO_DIGITAL' "
        "AND documento_id IN ({marcas}) GROUP BY documento_id",
        documentos,
    ):
        con_filas.add(d)
        total += n or 0
    for d, n in _en_lotes(
        con, "SELECT id, COALESCE(paginas, 0) FROM documentos WHERE id IN ({marcas})", documentos
    ):
        if d not in con_filas:
            total += n
    return total


def lo_que_hay_que_leer(con: sqlite3.Connection, documento_id: int) -> dict:
    """De un documento: dónde está, el texto digital de cada página y cuáles van al
    OCR (None: todas, porque la etapa 2 no lo pudo leer)."""
    archivo_id, ruta_interna = con.execute(
        "SELECT archivo_id, ruta_interna FROM documentos WHERE id=?", (documento_id,)
    ).fetchone()
    origen, rel = con.execute(
        "SELECT origen, ruta_relativa FROM archivos WHERE id=?", (archivo_id,)
    ).fetchone()
    digitales = {
        p: (con_texto, texto or "")
        for p, con_texto, texto in con.execute(
            "SELECT pagina, con_texto, texto FROM paginas WHERE documento_id=? AND metodo=?",
            (documento_id, METODO_DIGITAL),
        )
    }
    ocr = sorted(p for p, (ct, _t) in digitales.items() if not ct) if digitales else None
    return {
        "id": documento_id,
        "origen": origen,
        "rel": rel,
        "ruta_interna": ruta_interna,
        "digitales": digitales,
        "ocr": ocr,
    }


def guardar_documento(
    con: sqlite3.Connection, info: dict, resultado: dict, segundos: float, buscador: bool
) -> tuple[int, int, int]:
    """Guarda de una sola vez lo de un documento: el texto del OCR de sus páginas y la
    clase de cada una. Devuelve (páginas, páginas con OCR, páginas con error de OCR)."""
    d = info["id"]
    textos: dict[int, tuple[str, str]] = {
        p: (METODO_DIGITAL, t) for p, (ct, t) in info["digitales"].items() if ct
    }
    total = max(resultado.get("total") or 0, max(info["digitales"], default=0))
    con_ocr = errores = 0
    con.execute("BEGIN")
    try:
        if con.execute("SELECT 1 FROM folios_hechos WHERE documento_id=?", (d,)).fetchone():
            # Una corrida anterior lo dejó con un error: se rehace limpio.
            if buscador:
                con.execute(
                    "DELETE FROM paginas_texto WHERE documento_id=? AND pagina IN "
                    "(SELECT pagina FROM paginas WHERE documento_id=? AND metodo=?)",
                    (d, d, METODO_OCR),
                )
            con.execute("DELETE FROM paginas WHERE documento_id=? AND metodo=?", (d, METODO_OCR))
        con.execute("DELETE FROM folios WHERE documento_id=?", (d,))
        for p, (texto, error) in sorted(resultado.get("textos", {}).items()):
            largo = len(texto.strip())
            con.execute(
                "INSERT OR REPLACE INTO paginas VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    d,
                    p,
                    METODO_OCR,
                    largo,
                    int(largo >= MIN_CARACTERES),
                    1,
                    calidad_del_texto(texto),
                    texto if largo else None,
                    error,
                ),
            )
            if error is not None:
                errores += 1
                continue
            con_ocr += 1
            textos[p] = (METODO_OCR, texto)
            if buscador and largo:
                con.execute(
                    "INSERT INTO paginas_texto (texto, documento_id, pagina) VALUES (?,?,?)",
                    (texto, d, p),
                )
        for p in range(1, total + 1):
            metodo, texto = textos.get(p, (SIN_LEER, ""))
            if metodo == SIN_LEER:
                clase, frase, calidad = NO_SE_LEYO, "", None
            else:
                clase, frase = clasificar_pagina(texto)
                calidad = calidad_del_texto(texto) if metodo == METODO_OCR else None
            con.execute(
                "INSERT INTO folios VALUES (?,?,?,?,?,?,?,?)",
                (d, p, metodo, len(texto.strip()), calidad, clase, frase, VERSION_DE_LAS_REGLAS),
            )
        error = resultado.get("error") or (f"{errores} página(s) sin OCR" if errores else None)
        con.execute(
            "INSERT OR REPLACE INTO folios_hechos VALUES (?,?,?,?,?,?,?)",
            (
                d,
                total,
                con_ocr,
                round(segundos, 3),
                error,
                VERSION,
                dt.datetime.now().isoformat(timespec="seconds"),
            ),
        )
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return total, con_ocr, errores


def reclasificar(con: sqlite3.Connection, documentos: list[int]) -> int:
    """Vuelve a clasificar, con el texto que ya está en la base, las páginas que se
    clasificaron con otras reglas (las de una versión anterior). No repite el OCR.
    Devuelve cuántas páginas pasaron por las reglas nuevas."""
    pendientes = [
        (d, p, metodo, texto or "")
        for d, p, metodo, version, texto in _en_lotes(
            con,
            "SELECT f.documento_id, f.pagina, f.metodo, f.version, p.texto FROM folios f "
            "LEFT JOIN paginas p ON p.documento_id = f.documento_id AND p.pagina = f.pagina "
            "AND p.metodo = f.metodo WHERE f.documento_id IN ({marcas})",
            documentos,
        )
        if version != VERSION_DE_LAS_REGLAS
    ]
    if not pendientes:
        return 0
    con.execute("BEGIN")
    try:
        for d, p, metodo, texto in pendientes:
            if metodo == SIN_LEER:
                clase, frase, calidad = NO_SE_LEYO, "", None
            else:
                clase, frase = clasificar_pagina(texto)
                calidad = calidad_del_texto(texto) if metodo == METODO_OCR else None
            con.execute(
                "UPDATE folios SET clase=?, evidencia=?, calidad=?, version=? "
                "WHERE documento_id=? AND pagina=?",
                (clase, frase, calidad, VERSION_DE_LAS_REGLAS, d, p),
            )
            if metodo == METODO_OCR:
                con.execute(
                    "UPDATE paginas SET calidad=? WHERE documento_id=? AND pagina=? AND metodo=?",
                    (calidad, d, p, METODO_OCR),
                )
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return len(pendientes)


def leer_todo(
    con: sqlite3.Connection,
    raices: dict[int, Path],
    pendientes: list[int],
    tessdata: str,
    dpi: int,
    procesos: int,
    avance: rc.Avance,
    por_ocr: int,
) -> dict:
    """Lee los documentos pendientes: el OCR en `procesos` procesos, y la base aquí,
    un documento por vez. Para si las primeras páginas del OCR fallan todas."""
    buscador = "paginas_texto" in rl._tablas(con)
    corrida = {"documentos": 0, "paginas": 0, "con_ocr": 0, "errores": 0, "procesos": procesos}
    inicio = time.monotonic()
    if procesos > 1:
        grupo = cf.ProcessPoolExecutor(
            max_workers=procesos, mp_context=multiprocessing.get_context("spawn")
        )
    else:
        grupo = _EnEsteProceso()
    lector = Lector(raices)
    en_vuelo: dict[cf.Future, tuple[dict, float]] = {}
    cola = list(pendientes)
    primer_error: list[str] = []

    def anotar(info: dict, resultado: dict, desde: float) -> None:
        total, con_ocr, errores = guardar_documento(
            con, info, resultado, time.monotonic() - desde, buscador
        )
        corrida["documentos"] += 1
        corrida["paginas"] += total
        corrida["con_ocr"] += con_ocr
        corrida["errores"] += errores
        if errores and not primer_error:
            primer_error.append(next(e for _t, e in resultado["textos"].values() if e))
        if corrida["errores"] >= ERRORES_PARA_PARAR and corrida["con_ocr"] == 0:
            raise RuntimeError(f"el OCR falla en todas las páginas: {primer_error[0]}")
        seg = time.monotonic() - inicio
        resto = ""
        if corrida["con_ocr"] and por_ocr > corrida["con_ocr"]:
            falta = (por_ocr - corrida["con_ocr"]) * seg / corrida["con_ocr"]
            resto = f" · faltan ≈ {rc._duracion(falta)}"
        avance.cada_tanto(
            f"PDF {rc._miles(corrida['documentos'])} de {rc._miles(len(pendientes))} ·"
            f" {rc._miles(corrida['con_ocr'])} de ≈ {rc._miles(por_ocr)} páginas con OCR{resto}"
        )

    # Con varios procesos, cada uno tiene uno en la mano y otro esperando.
    limite = 1 if procesos == 1 else procesos * 2
    try:
        while cola or en_vuelo:
            while cola and len(en_vuelo) < limite:
                info = lo_que_hay_que_leer(con, cola.pop(0))
                desde = time.monotonic()
                if info["ocr"] == []:  # todas sus páginas traen texto digital
                    anotar(info, {"total": 0, "textos": {}, "error": None}, desde)
                    continue
                try:
                    datos = lector.leer(info["origen"], info["rel"], info["ruta_interna"])
                except Exception as e:  # noqa: BLE001 — ZIP dañado o cifrado, o archivo que ya no está
                    falla = {"total": 0, "textos": {}, "error": f"no abre: {type(e).__name__}"}
                    anotar(info, falla, desde)
                    continue
                if not datos:
                    anotar(info, {"total": 0, "textos": {}, "error": VACIO}, desde)
                    continue
                futuro = grupo.submit(ocr_del_documento, datos, info["ocr"], tessdata, dpi)
                en_vuelo[futuro] = (info, desde)
            if en_vuelo:
                listos, _ = cf.wait(list(en_vuelo), return_when=cf.FIRST_COMPLETED)
                # En el orden en que se pidieron; lo que salió bien se guarda antes
                # de parar por lo que salió mal (un Ctrl+C, por ejemplo).
                problema: BaseException | None = None
                for futuro in [f for f in list(en_vuelo) if f in listos]:
                    info, desde = en_vuelo.pop(futuro)
                    try:
                        resultado = futuro.result()
                    except BaseException as e:  # noqa: BLE001 — se levanta después
                        problema = problema or e
                        continue
                    anotar(info, resultado, desde)
                if problema is not None:
                    raise problema
    finally:
        lector.cerrar()
        grupo.shutdown(wait=True, cancel_futures=True)
    corrida["segundos"] = time.monotonic() - inicio
    return corrida


# ═══════════════════════════════════════════════════════════════════════
#  Lo que trae cada factura
# ═══════════════════════════════════════════════════════════════════════


def folios_de(con: sqlite3.Connection, documentos: list[int]) -> dict[int, list[tuple]]:
    """De cada documento, sus páginas: (página, clase, frase, método, calidad, texto)."""
    salida: dict[int, list[tuple]] = defaultdict(list)
    for fila in _en_lotes(
        con,
        "SELECT f.documento_id, f.pagina, f.clase, f.evidencia, f.metodo, f.calidad, p.texto "
        "FROM folios f LEFT JOIN paginas p ON p.documento_id = f.documento_id "
        "AND p.pagina = f.pagina AND p.metodo = f.metodo "
        "WHERE f.documento_id IN ({marcas}) ORDER BY f.documento_id, f.pagina",
        documentos,
    ):
        salida[fila[0]].append((fila[1], fila[2], fila[3] or "", fila[4], fila[5], fila[6] or ""))
    return salida


def errores_de(con: sqlite3.Connection, documentos: list[int]) -> dict[int, str]:
    return dict(
        _en_lotes(
            con,
            "SELECT documento_id, error FROM folios_hechos WHERE error IS NOT NULL "
            "AND documento_id IN ({marcas})",
            documentos,
        )
    )


def resumen_de_factura(numero: str, documentos: list[int], folios: dict[int, list[tuple]]) -> dict:
    """Lo que trae el PDF de una factura: cada clase con sus páginas, y las respuestas."""
    por_clase: dict[str, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    cuentas: Counter = Counter()
    numero_visto = False
    for i, d in enumerate(documentos, 1):
        for p, clase, _frase, _metodo, _calidad, texto in folios.get(d, []):
            cuentas["paginas"] += 1
            numero_visto = numero_visto or numero_en_el_texto(numero, texto)
            if clase in _NO_SON_SOPORTE:
                cuentas[clase] += 1
            else:
                por_clase[clase][i].append(p)
    leidas = cuentas["paginas"] > cuentas[NO_SE_LEYO]
    varios = len(documentos) > 1

    def donde(lugares: dict[int, list[int]]) -> str:
        if not varios:
            return paginas_texto(lugares[1])
        return "; ".join(f"PDF {i}, {paginas_texto(ps)}" for i, ps in sorted(lugares.items()))

    def primera(item) -> tuple[int, int]:
        i, ps = min(item[1].items())
        return i, min(ps)

    tipos = " · ".join(
        f"{clase}: {donde(lugares)}" for clase, lugares in sorted(por_clase.items(), key=primera)
    )
    respuestas = {
        pregunta: ("sí" if clases & por_clase.keys() else "no") if leidas else ""
        for pregunta, clases in PREGUNTAS
    }
    return {
        "leidas": leidas,
        "paginas": cuentas["paginas"],
        "tipos": tipos,
        "sin_clase": cuentas[SIN_CLASE],
        "ilegibles": cuentas[ILEGIBLE],
        "sin_leer": cuentas[NO_SE_LEYO],
        "numero_visto": numero_visto,
        "clases": set(por_clase),
        "respuestas": respuestas,
    }


def palabras_sin_clase(folios: dict[int, list[tuple]], cuantas: int = 200) -> list[tuple]:
    """Las palabras que más se repiten en las páginas sin clase, contadas por PDF:
    sirven para ver qué traen y afinar las clases. Solo letras, de 4 o más."""
    por_pdf: Counter = Counter()
    paginas: Counter = Counter()
    for filas in folios.values():
        vistas: set[str] = set()
        for _p, clase, _f, _m, _c, texto in filas:
            if clase != SIN_CLASE:
                continue
            palabras = set(re.findall(r"[A-ZÑ]{4,}", normalizar(texto)))
            paginas.update(palabras)
            vistas |= palabras
        por_pdf.update(vistas)
    return [(p, n, paginas[p]) for p, n in por_pdf.most_common(cuantas)]


LARGO_DEL_COMIENZO = 150  # lo que se muestra del comienzo de cada página, en el Excel


def comienzo(texto: str, largo: int = LARGO_DEL_COMIENZO) -> str:
    """Las primeras letras de la página, en una sola línea: casi siempre traen el
    título. Solo van al Excel, que se queda en el PC."""
    return normalizar(texto)[:largo]


def comienzos_sin_clase(folios: dict[int, list[tuple]], cuantos: int = 300) -> list[tuple]:
    """Cómo empiezan las páginas sin clase, con los números cambiados por 9 para que
    se junten las del mismo formulario. Las que más se repiten son formatos que las
    reglas todavía no reconocen."""
    paginas: Counter = Counter()
    pdfs: dict[str, set[int]] = defaultdict(set)
    for d, filas in folios.items():
        for _p, clase, _f, _m, _c, texto in filas:
            if clase != SIN_CLASE:
                continue
            clave = re.sub(r"\d", "9", comienzo(texto, 60))
            paginas[clave] += 1
            pdfs[clave].add(d)
    orden = sorted(paginas, key=lambda k: (-len(pdfs[k]), -paginas[k], k))
    return [(k, len(pdfs[k]), paginas[k]) for k in orden[:cuantos]]


# ═══════════════════════════════════════════════════════════════════════
#  El resumen y el Excel
# ═══════════════════════════════════════════════════════════════════════


def _plata(n: int) -> str:
    return "$" + rc._miles(n)


def _factura(f: dict) -> str:
    return f"{f['prefijo']}-{f['tal_cual']}" if f["prefijo"] else f["tal_cual"]


def _dijo(recurso: dict | None, numero: str) -> str:
    s = ((recurso or {}).get("facturas") or {}).get(numero) or {}
    return rl.lo_que_dijo_en_el_recurso(s.get("observacion", ""))


def _problema(error: str) -> str:
    if error.startswith(VACIO):
        return "vacíos (0 bytes)"
    if "protegido" in error:
        return "protegidos con clave"
    if error.startswith("no abre"):
        return "no abren"
    return "con páginas sin OCR"


def armar_resumen(
    facturas: list[dict],
    primero: set[str],
    recurso: dict | None,
    por_factura: dict[str, list[int]],
    resumenes: dict[str, dict],
    folios: dict[int, list[tuple]],
    errores: dict[int, str],
    corrida: dict,
    vacios: dict[str, list[str]] | None = None,
) -> str:
    vacios = vacios or {}
    L: list[str] = []
    L.append(f"LO QUE TRAE CADA PÁGINA DEL PDF DE CADA FACTURA (versión {VERSION}) — PRELIMINAR")
    L.append(f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}")
    if corrida.get("piloto"):
        L.append(f"PILOTO: en esta corrida se leyeron {rc._miles(corrida['documentos'])} PDF.")
    glosadas = [f for f in facturas if f["numero"] in primero]
    con_pdf = [f for f in glosadas if por_factura.get(f["numero"])]
    solo_vacio = [
        f for f in glosadas if not por_factura.get(f["numero"]) and vacios.get(f["numero"])
    ]
    leidas = [f for f in con_pdf if resumenes[f["numero"]]["leidas"]]
    L.append("")
    L.append(f"FACTURAS CON LA GLOSA 8.1: {rc._miles(len(glosadas))}")
    L.append(f"  con PDF con su número: {rc._miles(len(con_pdf))}")
    if solo_vacio:
        L.append(
            f"  con PDF con su número, pero vacío (0 bytes), y ninguno con contenido:"
            f" {rc._miles(len(solo_vacio))}"
        )
    L.append(
        f"  sin PDF con su número: {rc._miles(len(glosadas) - len(con_pdf) - len(solo_vacio))}"
    )
    L.append(f"  con su PDF ya leído: {rc._miles(len(leidas))}")
    docs = sorted({d for f in con_pdf for d in por_factura[f["numero"]]})
    hechos = [d for d in docs if d in folios or d in errores]
    L.append("")
    L.append(f"PDF DISTINTOS DE ESAS FACTURAS: {rc._miles(len(docs))}")
    L.append(f"  leídos: {rc._miles(len(hechos))} · faltan: {rc._miles(len(docs) - len(hechos))}")
    n_vacios = sum(len(vacios.get(f["numero"], [])) for f in glosadas)
    if n_vacios:
        L.append(
            f"  además, PDF vacíos (0 bytes), que no se leen: {rc._miles(n_vacios)}, de"
            f" {rc._miles(sum(1 for f in glosadas if vacios.get(f['numero'])))} facturas"
        )
    en_docs = set(docs)
    problemas = Counter(_problema(e) for d, e in errores.items() if d in en_docs)
    if problemas:
        L.append(
            "  con algún problema: "
            + ", ".join(f"{k}: {rc._miles(v)}" for k, v in sorted(problemas.items()))
        )
    paginas = [h for d in hechos for h in folios.get(d, [])]
    metodos = Counter(h[3] for h in paginas)
    L.append("")
    L.append(
        f"PÁGINAS: {rc._miles(len(paginas))} · con texto digital: {rc._miles(metodos[METODO_DIGITAL])}"
        f" · con OCR: {rc._miles(metodos[METODO_OCR])} · sin leer: {rc._miles(metodos[SIN_LEER])}"
    )
    if corrida.get("reclasificadas"):
        L.append(
            f"  clases y calidad recalculadas con el texto guardado, sin repetir el OCR:"
            f" {rc._miles(corrida['reclasificadas'])} páginas"
        )
    calidades = [h[4] for h in paginas if h[3] == METODO_OCR and h[4] is not None]
    if calidades:
        buena = sum(1 for c in calidades if c >= 0.8)
        mala = sum(1 for c in calidades if c < 0.5)
        L.append(
            f"  calidad del OCR: buena {rc._miles(buena)} · regular"
            f" {rc._miles(len(calidades) - buena - mala)} · mala {rc._miles(mala)}"
            " (la mala se revisa a mano)"
        )
    if corrida.get("con_ocr"):
        L.append(
            f"  en esta corrida: {rc._miles(corrida['con_ocr'])} páginas con OCR en"
            f" {rc._duracion(corrida['segundos'])}, con {corrida['procesos']} proceso(s):"
            f" {rc._decimal(corrida['segundos'] / corrida['con_ocr'], 2)} segundos por página"
        )
    if corrida.get("faltan_ocr"):
        ritmo = (
            corrida["segundos"] / corrida["con_ocr"]
            if corrida.get("con_ocr")
            else SEGUNDOS_POR_PAGINA / max(1, corrida.get("procesos", 1))
        )
        L.append(
            f"  faltan ≈ {rc._miles(corrida['faltan_ocr'])} páginas para OCR:"
            f" ≈ {rc._duracion(corrida['faltan_ocr'] * ritmo)} a este ritmo"
        )
    L.append("")
    L.append("QUÉ SON LAS PÁGINAS (por sus palabras; es preliminar y se revisa a mano)")
    por_clase = Counter(h[1] for h in paginas)
    facturas_por_clase: Counter = Counter()
    for f in leidas:
        facturas_por_clase.update(resumenes[f["numero"]]["clases"])
    L.append(f"  {'clase':<34}{'páginas':>9}{'facturas':>10}")
    for clase, n in por_clase.most_common():
        cuantas = "" if clase in _NO_SON_SOPORTE else rc._miles(facturas_por_clase[clase])
        L.append(f"  {clase:<34}{rc._miles(n):>9}{cuantas:>10}")
    L.append("")
    L.append("LAS FACTURAS CON LA 8.1 Y SU PDF YA LEÍDO, SEGÚN LO QUE TRAE")
    for pregunta, _clases in PREGUNTAS:
        n = sum(1 for f in leidas if resumenes[f["numero"]]["respuestas"][pregunta] == "sí")
        L.append(f"  {pregunta}: {rc._miles(n)}")
    solo_cobro = [f for f in leidas if resumenes[f["numero"]]["clases"] <= COBRO]
    L.append(
        f"  solo cobro (factura o detalle de cargos), o nada que se reconozca:"
        f" {rc._miles(len(solo_cobro))}"
    )
    n = sum(
        1
        for f in solo_cobro
        if resumenes[f["numero"]]["sin_clase"] or resumenes[f["numero"]]["ilegibles"]
    )
    L.append(f"    de esas, con páginas sin clase o ilegibles, que hay que mirar: {rc._miles(n)}")
    n = sum(1 for f in leidas if resumenes[f["numero"]]["numero_visto"])
    L.append(f"  el número de la factura aparece en alguna página: {rc._miles(n)}")
    L.append("")
    L.append("LAS MISMAS, SEGÚN LO QUE DIJO COMPARTA EN EL RECURSO")
    grupos: dict[str, list[dict]] = defaultdict(list)
    for f in leidas:
        grupos[_dijo(recurso, f["numero"]) or "sin observación"].append(f)
    for dijo, fs in sorted(grupos.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        r = [resumenes[f["numero"]] for f in fs]
        clinicos = [f for f, x in zip(fs, r) if x["respuestas"]["trae registros clínicos"] == "sí"]
        autorizacion = sum(1 for x in r if x["respuestas"]["trae autorización"] == "sí")
        cobro = sum(1 for x in r if x["clases"] <= COBRO)
        L.append(f"  {dijo}")
        L.append(
            f"      {rc._miles(len(fs))} leídas · con registros clínicos: {rc._miles(len(clinicos))}"
            f" (reclamado {_plata(sum(f['reclamado'] or 0 for f in clinicos))})"
            f" · con autorización: {rc._miles(autorizacion)} · solo cobro o nada: {rc._miles(cobro)}"
        )
    L.append("")
    L.append("LO QUE ESTO NO DICE")
    L.append("  - La clase sale de palabras clave: se revisa a mano antes de usarla.")
    L.append("  - No compara con el Anexo Técnico 5: su texto oficial no está cargado.")
    L.append("  - No es una auditoría médica: no dice si el servicio se prestó (GC-06).")
    L.append(
        "  - Que el PDF traiga un soporte no prueba que Comparta lo recibiera con la acreencia."
    )
    L.append("  - «Página» es la del PDF; el folio sellado en el papel puede ser otro.")
    return "\n".join(x.rstrip() for x in L) + "\n"


def exportar(
    carpeta: Path,
    marca: str,
    resumen: str,
    facturas: list[dict],
    primero: set[str],
    recurso: dict | None,
    por_factura: dict[str, list[int]],
    lugares: dict[tuple[str, int], list[str]],
    resumenes: dict[str, dict],
    folios: dict[int, list[tuple]],
    errores: dict[int, str],
    vacios: dict[str, list[str]] | None = None,
) -> Path:
    vacios = vacios or {}
    mem = sqlite3.connect(":memory:")
    titulos = [
        "factura",
        "fecha de la factura",
        "valor reclamado",
        "glosa 8.1",
        "lo que dijo Comparta en el recurso",
        "PDF distintos",
        "páginas",
        "qué trae y en qué página del PDF (preliminar)",
        "páginas sin clase",
        "páginas ilegibles o en blanco",
        *[p for p, _c in PREGUNTAS],
        "el número de la factura aparece en alguna página",
        "dónde está el PDF",
        "PDF vacíos (0 bytes)",
        "estado",
    ]
    filas = []
    for f in facturas:
        if f["numero"] not in por_factura:
            continue
        r = resumenes[f["numero"]]
        docs = por_factura[f["numero"]]
        problemas = [errores[d] for d in docs if d in errores]
        if not docs and vacios.get(f["numero"]):
            estado = f"NO SE PUEDE LEER: el PDF con su número está {VACIO}"
        elif not docs:
            estado = "PENDIENTE: no hay PDF con su número en ningún origen"
        elif r["leidas"]:
            estado = "LEÍDO: clase preliminar por palabras, falta la revisión humana"
        elif problemas:
            estado = f"NO SE PUDO LEER: {problemas[0]}"
        else:
            estado = "PENDIENTE: su PDF todavía no se ha leído"
        donde = []
        for i, d in enumerate(docs, 1):
            texto = " | ".join(lugares.get((f["numero"], d), []))
            donde.append(f"PDF {i}: {texto}" if len(docs) > 1 else texto)
        filas.append(
            [
                _factura(f),
                f["fecha"],
                f["reclamado"],
                "sí" if f["numero"] in primero else "no",
                _dijo(recurso, f["numero"]),
                len(docs),
                r["paginas"] if r["leidas"] else None,
                r["tipos"],
                r["sin_clase"] if r["leidas"] else None,
                r["ilegibles"] if r["leidas"] else None,
                *[r["respuestas"][p] for p, _c in PREGUNTAS],
                ("sí" if r["numero_visto"] else "no") if r["leidas"] else "",
                " || ".join(donde),
                " | ".join(vacios.get(f["numero"], [])),
                estado,
            ]
        )
    consultas = {"Por_factura": rl._hoja(mem, "por_factura", titulos, filas)}
    paginas = []
    for f in facturas:
        docs = por_factura.get(f["numero"], [])
        for i, d in enumerate(docs, 1):
            lugar = " | ".join(lugares.get((f["numero"], d), []))
            for p, clase, frase, metodo, calidad, texto in folios.get(d, []):
                paginas.append(
                    [
                        _factura(f),
                        i,
                        lugar,
                        p,
                        clase,
                        frase,
                        comienzo(texto),
                        metodo,
                        calidad,
                        "sí" if numero_en_el_texto(f["numero"], texto) else "no",
                    ]
                )
    consultas["Paginas"] = rl._hoja(
        mem,
        "paginas",
        [
            "factura",
            "PDF",
            "dónde está el PDF",
            "página del PDF",
            "qué es (preliminar)",
            "la frase que lo muestra",
            "cómo empieza la página",
            "cómo se leyó",
            "calidad del OCR (0 a 1)",
            "el número de la factura está en la página",
        ],
        paginas,
    )
    consultas["Comienzos_sin_clase"] = rl._hoja(
        mem,
        "comienzos",
        ["cómo empieza la página (los números van como 9)", "PDF en que sale", "páginas"],
        comienzos_sin_clase(folios),
    )
    consultas["Palabras_sin_clase"] = rl._hoja(
        mem,
        "palabras",
        ["palabra", "PDF en que sale (en páginas sin clase)", "páginas sin clase en que sale"],
        palabras_sin_clase(folios),
    )
    salida = rc.escribir_excel(mem, carpeta / f"FOLIOS_POR_FACTURA_{marca}", resumen, consultas)
    mem.close()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def repartidos(lista: list[int], cuantos: int) -> list[int]:
    """`cuantos` elementos repartidos a lo largo de la lista (para el piloto: que no
    salgan todos del mismo ZIP)."""
    if cuantos <= 0 or cuantos >= len(lista):
        return list(lista)
    paso = len(lista) / cuantos
    return [lista[int(i * paso)] for i in range(cuantos)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Etapa 5 de la auditoría: qué trae cada página del PDF de cada factura (OCR local)."
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--todas", action="store_true", help="leer también las facturas sin la glosa 8.1"
    )
    ap.add_argument("--piloto", type=int, default=0, help="leer solo N PDF y estimar el resto")
    ap.add_argument(
        "--procesos",
        type=int,
        default=procesos_por_defecto(),
        help=f"cuántos OCR a la vez (por defecto {procesos_por_defecto()} en este PC)",
    )
    ap.add_argument(
        "--tessdata",
        help="la carpeta con spa.traineddata (por defecto, la de 13_HERRAMIENTAS_Y_SCRIPTS)",
    )
    ap.add_argument(
        "--bajar-idioma",
        action="store_true",
        help="bajar spa.traineddata del registro público de npm, si falta (no envía nada del caso)",
    )
    ap.add_argument("--dpi", type=int, default=DPI, help="resolución del OCR (300 por defecto)")
    ap.add_argument("--facturas", help="el CSV de las facturas reclamadas, si hay más de uno")
    ap.add_argument(
        "--sabana", action="append", default=[], help="una sábana de Comparta (se puede repetir)"
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    procesos = max(1, a.procesos)
    avance.decir(
        f"Lectura de las páginas del PDF de cada factura (versión {VERSION}). Solo lee los originales."
    )
    tessdata = (
        Path(a.tessdata) if a.tessdata else destino / "13_HERRAMIENTAS_Y_SCRIPTS" / "tessdata"
    )
    con = abrir(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        if a.bajar_idioma and not (tessdata / "spa.traineddata").is_file():
            avance.decir(
                "  Bajando el idioma español del OCR (unos 10 MB, del registro público de npm)…"
            )
            problema = bajar_idioma(tessdata)
            if problema:
                avance.decir(f"[NO SE PUEDE SEGUIR] el idioma del OCR: {problema}")
                return 2
            avance.decir(f"  Listo, con la huella comprobada: {tessdata / 'spa.traineddata'}")
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        for n, r in raices.items():
            if not r.is_dir():
                avance.decir(f"[NO SE PUEDE SEGUIR] no se encuentra el origen {n}: {r}")
                return 2
            if rc.esta_dentro(destino, r):
                avance.decir(f"[NO SE PUEDE SEGUIR] el destino queda dentro del origen {n}")
                return 2
        lista = rl.buscar_lista_de_facturas(con, raices, Path(a.facturas) if a.facturas else None)
        if isinstance(lista, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {lista}")
            return 2
        facturas, _alertas, _fuente = lista
        nits = Counter(f["nit"] for f in facturas if f["nit"])
        nit = nits.most_common(1)[0][0] if nits else ""
        inicial, recurso, _ = rl.buscar_sabanas(con, raices, [Path(s) for s in a.sabana])
        con_81 = rl.con_la_81(facturas, recurso, inicial)
        if con_81 is None and not a.todas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana, o lea todas las facturas con --todas"
            )
            return 2
        primero = con_81 or set()
        avance.decir(
            f"  {rc._miles(len(facturas))} facturas reclamadas; con la glosa 8.1: {rc._miles(len(primero))}."
        )
        rel = rl.relacionar(facturas, rl.documentos_de_los_origenes(con), nit)
        lista_docs, por_factura, lugares, vacios = objetivos(con, facturas, rel, primero, a.todas)
        # Lo terminado no se repite. Solo se reintenta un PDF al que le falló el OCR de
        # alguna página; uno vacío, dañado o con clave no cambia por volverlo a leer.
        bien = {
            d
            for (d,) in con.execute(
                "SELECT documento_id FROM folios_hechos WHERE error IS NULL "
                "OR error NOT LIKE '%sin OCR'"
            )
        }
        pendientes = [d for d in lista_docs if d not in bien]
        faltan_todos = paginas_sin_texto(con, pendientes)
        if a.piloto:
            pendientes = repartidos(pendientes, a.piloto)
        por_ocr = paginas_sin_texto(con, pendientes)
        avance.decir(
            f"  {rc._miles(len(lista_docs))} PDF distintos de esas facturas; ya leídos:"
            f" {rc._miles(len(lista_docs) - len([d for d in lista_docs if d not in bien]))}."
        )
        avance.decir(
            f"  En esta corrida: {rc._miles(len(pendientes))} PDF, con ≈ {rc._miles(por_ocr)} páginas"
            f" para OCR (≈ {rc._duracion(por_ocr * SEGUNDOS_POR_PAGINA / procesos)} al ritmo de la"
            f" prueba, con {procesos} proceso(s); el piloto lo mide en este PC)."
        )
        if por_ocr and not (tessdata / "spa.traineddata").is_file():
            avance.decir(
                f"[NO SE PUEDE SEGUIR] falta el idioma español del OCR: {tessdata / 'spa.traineddata'}\n"
                "  Para bajarlo una sola vez (unos 10 MB, del registro público de npm; no se envía"
                " nada del caso), vuelva a correr lo mismo con --bajar-idioma"
            )
            return 2
        if rc._pymupdf() is None:
            avance.decir("[NO SE PUEDE SEGUIR] falta PyMuPDF, que lee los PDF")
            return 2
        try:
            corrida = leer_todo(
                con, raices, pendientes, str(tessdata), a.dpi, procesos, avance, por_ocr
            )
        except KeyboardInterrupt:
            avance.decir(
                "\nCortado. Al volver a correrlo sigue donde quedó: lo terminado no se repite."
            )
            return 130
        except cf.BrokenExecutor:
            avance.decir(
                "[NO SE PUEDE SEGUIR] uno de los procesos del OCR se cayó (puede ser falta de"
                " memoria). Lo terminado quedó guardado: vuelva a correrlo con --procesos 1"
            )
            return 2
        except RuntimeError as e:
            avance.decir(f"[NO SE PUEDE SEGUIR] {e}")
            return 2
        corrida["piloto"] = bool(a.piloto)
        corrida["faltan_ocr"] = max(0, faltan_todos - por_ocr) if a.piloto else 0
        todos = sorted({d for docs in por_factura.values() for d in docs})
        corrida["reclasificadas"] = reclasificar(con, todos)
        if corrida["reclasificadas"]:
            avance.decir(
                f"  Clases recalculadas con el texto guardado, sin repetir el OCR:"
                f" {rc._miles(corrida['reclasificadas'])} páginas."
            )
        folios = folios_de(con, todos)
        errores = errores_de(con, todos)
    finally:
        con.close()
    resumenes = {n: resumen_de_factura(n, docs, folios) for n, docs in por_factura.items()}
    resumen = armar_resumen(
        facturas, primero, recurso, por_factura, resumenes, folios, errores, corrida, vacios
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_FOLIOS_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel de las páginas por factura…")
        carpeta = destino / rl.CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        generados.append(
            exportar(
                carpeta,
                marca,
                resumen,
                facturas,
                primero,
                recurso,
                por_factura,
                lugares,
                resumenes,
                folios,
                errores,
                vacios,
            )
        )
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"Etapa 5: qué trae cada página del PDF de cada factura (versión {VERSION})"
        + (" — piloto" if a.piloto else ""),
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_FOLIOS (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
