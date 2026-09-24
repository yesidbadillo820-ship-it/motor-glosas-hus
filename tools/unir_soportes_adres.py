"""unir_soportes_adres.py — los dos folios de cada factura del ADRES.

En la carpeta de cada factura los soportes están sueltos y con el nombre con
que salieron del sistema. Este bot los **numera** y los **une en los dos folios**
que pide el ADRES, con el nombre con que hay que subirlos:

    📁 HUS352904
        1 RESPUESTA A GLOSA.pdf   (era RTA_ADRES_HUS352904.pdf)
        2 EPICRISIS.pdf           (era 680010079201_HUS352904_EPICRIS.pdf)
        3 HISTORIA CLINICA.pdf    (era HC.pdf)
        4 AYUDAS DIAGNOSTICAS.pdf (era DX.pdf)
        5 OTROS.pdf
        ────────────────────────► 680010079201_HUS352904_EPICRIS.pdf

        1 FACTURA.pdf             (era 680010079201_HUS352904_FACTURA.pdf)
        2 DETALLADO.pdf           (el detallado en Excel, pasado a PDF)
        3 REPRESENTACION GRAFICA DIAN.pdf
        4 NOTAS CREDITO.pdf       (PENDIENTE: todavía no las han sacado)
        ────────────────────────► 680010079201_HUS352904_FACTURA.pdf

Numerar primero no es adorno: es lo que **deja libre el nombre del folio**,
porque ese nombre es justo el que traían la epicrisis y la factura antes de
renombrarlas.

EL ORDEN DEL FOLIO CLÍNICO es el de la hoja del área:

    1. RESPUESTA A GLOSA          6. NOTAS DE ENFERMERÍA
    2. EPICRISIS                  7. INSUMOS
    3. HISTORIA CLÍNICA           8. OTROS
       (consulta de urgencias,
        terapias, curaciones,
        evoluciones, procedimientos)
    4. AYUDAS DIAGNÓSTICAS
    5. MEDICAMENTOS

LAS NOTAS CRÉDITO quedan pendientes a propósito: son las de los valores
aceptados y todavía no existen. El bot avisa cuántas faltan; cuando lleguen se
vuelve a correr y entran solas de cuartas, sin rehacer nada.

CÓMO SABE DE QUÉ ES CADA PDF. Por el **nombre del archivo**: busca las palabras
con que el equipo los nombra (EPICRISIS, URGENCIAS, TERAPIA, CURACION,
EVOLUCION, MEDICAMENTOS, ENFERMERIA, INSUMOS, FACTURA, DETALLADO…) y las
abreviaturas que usa el auditor (EPI, HC, DX, MED, NTE, INS). Lo que no reconoce
**no se pierde**: va al grupo OTROS y sale listado en el reporte para que el
auditor lo revise. Las palabras se pueden cambiar sin tocar el código, con
`--mapa-nombres`.

SIMULA POR DEFECTO. Armar folios no se deshace de un clic, así que el bot
primero **muestra qué haría** y no escribe nada mientras no se le pase
`--aplicar`. Nunca se toma a sí mismo como entrada, así que se puede correr las
veces que haga falta.

USO (Windows):

    REM 1) PRIMERO en simulación: muestra los dos folios y no toca nada.
    py tools\\unir_soportes_adres.py --folio ^
        --carpeta "Z:\\...\\TECNICOS\\CAROLINA" ^
        --carpeta-facturas "Z:\\...\\4.FACTURAS CON XML\\XML"

    REM 2) Si el listado se ve bien, con --aplicar sí arma los folios.
    py tools\\unir_soportes_adres.py --folio ^
        --carpeta "Z:\\...\\TECNICOS\\CAROLINA" ^
        --carpeta-facturas "Z:\\...\\4.FACTURAS CON XML\\XML" ^
        --convertir-detallado --aplicar --reporte-csv "C:\\temp-rtas\\folios.csv"

    REM Solo numerar los soportes, sin unir nada:
    py tools\\unir_soportes_adres.py --carpeta "Z:\\..." --renombrar --aplicar

    REM El consolidado viejo de un solo PDF (<FACTURA>_SOPORTES.pdf):
    py tools\\unir_soportes_adres.py --carpeta "Z:\\..." --aplicar

INSTALACIÓN (una vez):

    py -m pip install pypdf openpyxl
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import contextlib
import re
import shutil
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# El motor de unión ya existe y está probado: aquí solo se le da el ORDEN.
from organizar_soportes_por_factura import factura_del_nombre  # noqa: E402
from unir_pdfs_carpetas import (  # noqa: E402
    _cargar_lector_escritor,
    clave_natural,
    copiar_como,
    reemplazar_con_reintento,
    unir_pdfs,
)

logger = logging.getLogger("unir_soportes_adres")

SUFIJO_UNIDO = "_SOPORTES"

# Los DOS folios de cada factura, con el nombre que les pone el ADRES:
#   <NIT>_<FACTURA>_EPICRIS.pdf → la respuesta a glosa y la historia clínica
#   <NIT>_<FACTURA>_FACTURA.pdf → la factura y su soporte contable
SUFIJO_EPICRIS = "_EPICRIS"
SUFIJO_FACTURA = "_FACTURA"

FOLIO_EPICRIS = "EPICRIS"
FOLIO_FACTURA = "FACTURA"


# ─── Los grupos del folio clínico, en el orden que pide el área ──────────────


@dataclass(frozen=True)
class Grupo:
    """Un renglón de la lista de soportes."""

    orden: int
    clave: str
    titulo: str
    palabras: tuple[str, ...]
    folio: str = FOLIO_EPICRIS
    # Un grupo «genérico» pierde contra cualquier otro que también aparezca en
    # el nombre, aunque su palabra sea más larga. HISTORIA CLINICA lo es: es el
    # cajón de la historia, y sus subgrupos (terapias, curaciones, evoluciones,
    # procedimientos) son más precisos. Sin esto, «3 HISTORIA CLINICA -
    # TERAPIAS.pdf» —el nombre que escribe el propio bot— se releía como
    # HISTORIA en la corrida siguiente y el soporte cambiaba de sitio.
    generico: bool = False


# El orden de esta tupla ES el orden del PDF. Las palabras se comparan sin
# tildes y en mayúsculas contra el nombre del archivo.
GRUPOS: tuple[Grupo, ...] = (
    Grupo(
        1,
        "RESPUESTA",
        "RESPUESTA A GLOSA",
        (
            "RESPUESTA A GLOSA",
            "RESPUESTA GLOSA",
            "RTA GLOSA",
            # Así se llama el PDF que arma respuestas_adres_por_factura.py:
            # RTA_ADRES_HUS311371.pdf. Es la respuesta a glosa del paquete.
            "RTA ADRES",
            "RESPUESTA",
        ),
    ),
    Grupo(2, "EPICRISIS", "EPICRISIS", ("EPICRISIS", "EPICRIS", "EPI")),
    Grupo(
        3,
        "URGENCIAS",
        "HISTORIA CLINICA - CONSULTA DE URGENCIAS",
        ("CONSULTA DE URGENCIAS", "URGENCIAS", "TRIAGE"),
    ),
    Grupo(
        4,
        "TERAPIAS",
        "HISTORIA CLINICA - TERAPIAS",
        ("TERAPIAS", "TERAPIA", "FISIOTERAPIA", "RESPIRATORIA"),
    ),
    Grupo(5, "CURACIONES", "HISTORIA CLINICA - CURACIONES", ("CURACIONES", "CURACION")),
    Grupo(
        6,
        "EVOLUCIONES",
        "HISTORIA CLINICA - EVOLUCIONES",
        ("EVOLUCIONES", "EVOLUCION", "INTERCONSULTA"),
    ),
    Grupo(
        7,
        "PROCEDIMIENTOS",
        "HISTORIA CLINICA - PROCEDIMIENTOS",
        ("PROCEDIMIENTOS", "PROCEDIMIENTO", "DESCRIPCION QUIRURGICA", "QUIRURGICA"),
    ),
    Grupo(
        8,
        "HISTORIA",
        "HISTORIA CLINICA",
        ("HISTORIA CLINICA", "HISTORIA", "HC"),
        generico=True,
    ),
    Grupo(
        9,
        "AYUDAS",
        "AYUDAS DIAGNOSTICAS",
        (
            "AYUDAS DIAGNOSTICAS",
            "AYUDA DIAGNOSTICA",
            "LABORATORIO",
            "IMAGENOLOGIA",
            "RADIOGRAFIA",
            "TOMOGRAFIA",
            "ANGIOTOMOGRAFIA",
            "ECOGRAFIA",
            "RESONANCIA",
            "ELECTROMIOGRAFIA",
            "NEUROCONDUCCION",
            # Así vienen nombrados los PDF de exámenes: con el nombre con que
            # salen en el detallado (bloques LABORATORIOS e IMAGENOLOGIA).
            "GLUCOMETRIA",
            "GASES ARTERIALES",
            "LACTATO",
            "HEMOGRAMA",
            "CUADRO HEMATICO",
            "PARCIAL DE ORINA",
            "CREATININA",
            "IONOGRAMA",
            "PORTATILES",
            "ECOCARDIOGRAMA",
            "DOPPLER",
            "ENDOSCOPIA",
            "DX",
        ),
    ),
    Grupo(
        10,
        "MEDICAMENTOS",
        "MEDICAMENTOS",
        ("MEDICAMENTOS", "MEDICAMENTO", "INGESTA", "PLAN DE MANEJO", "MED"),
    ),
    Grupo(
        11,
        "ENFERMERIA",
        "NOTAS DE ENFERMERIA",
        ("NOTAS DE ENFERMERIA", "NOTAS ENFERMERIA", "ENFERMERIA", "NTE"),
    ),
    Grupo(
        12,
        "INSUMOS",
        "INSUMOS",
        (
            "INSUMOS",
            "INSUMO",
            "GASTOS QUIROFANO",
            "GASTOS DE QUIROFANO",
            "QUIROFANO",
            "SOLICITUDES DE ENFERMERIA",
            "INS",
        ),
    ),
    # OTROS es a la vez un grupo con nombre propio —el equipo nombra archivos
    # «OTROS.pdf»— y el cajón donde cae lo que no se reconoce. Con sus palabras,
    # un OTROS.pdf sale RECONOCIDO y no como algo que el auditor deba mirar.
    Grupo(13, "OTROS", "OTROS", ("OTROS", "OTRO", "SOAT", "CERTIFICACION", "REPS")),
)
GRUPO_OTROS = next(g for g in GRUPOS if g.clave == "OTROS")


# ─── El folio de la FACTURA, con su propio orden adentro ─────────────────────

# El segundo folio de cada factura. El área lo pidió en este orden:
#   1. la FACTURA (la que viene con el XML: 680010079201_HUS######_FACTURA.pdf)
#   2. el DETALLADO (sale en Excel y se pasa a PDF)
#   3. la REPRESENTACIÓN GRÁFICA que sale de la DIAN
#   4. las NOTAS CRÉDITO de los valores aceptados
# Las notas crédito TODAVÍA NO EXISTEN: el bot deja ese renglón como PENDIENTE
# y lo avisa. Cuando lleguen se vuelve a correr y entran solas, sin rehacer nada.
GRUPOS_FACTURA: tuple[Grupo, ...] = (
    Grupo(1, "FACTURA", "FACTURA", ("FACTURA", "FACTURA DE VENTA"), FOLIO_FACTURA),
    Grupo(
        2,
        "DETALLADO",
        "DETALLADO",
        ("DETALLADO DE FACTURA", "DETALLE DE FACTURA", "DETALLADO", "DETALLE"),
        FOLIO_FACTURA,
    ),
    Grupo(
        3,
        "DIAN",
        "REPRESENTACION GRAFICA DIAN",
        ("REPRESENTACION GRAFICA DIAN", "REPRESENTACION GRAFICA", "DIAN"),
        FOLIO_FACTURA,
    ),
    Grupo(
        4,
        "NOTAS",
        "NOTAS CREDITO",
        (
            "NOTAS CREDITO",
            "NOTA CREDITO",
            "NOTA DE CREDITO",
            "NOTAS DE CREDITO",
            "NOTA ELECTRONICA",
            # Así las nombra el hospital de verdad: NC_263272_HUS352904.pdf.
            # Sin esto se iban a OTROS del folio CLÍNICO y el reporte seguía
            # diciendo que las notas crédito faltaban.
            "NC",
        ),
        FOLIO_FACTURA,
    ),
)
GRUPO_FACTURA = next(g for g in GRUPOS_FACTURA if g.clave == "FACTURA")
GRUPO_DETALLADO = next(g for g in GRUPOS_FACTURA if g.clave == "DETALLADO")
GRUPO_RESPUESTA = next(g for g in GRUPOS if g.clave == "RESPUESTA")
GRUPO_NOTAS = next(g for g in GRUPOS_FACTURA if g.clave == "NOTAS")

# Los renglones del folio de la factura que SÍ tienen que estar hoy. El 4
# (notas crédito) no se cuenta como falta: todavía no las han sacado.
CLAVES_FACTURA_OBLIGATORIAS = ("FACTURA", "DETALLADO", "DIAN")
CLAVE_NOTAS = "NOTAS"

# Todos los grupos, los del folio clínico y los del de la factura.
TODOS_LOS_GRUPOS: tuple[Grupo, ...] = GRUPOS + GRUPOS_FACTURA

# El detallado NO entra al folio clínico: va de segundo en el de la factura.
PALABRAS_DETALLADO = ("DETALLADO", "DETALLE DE FACTURA")

# Lo que Windows y Office dejan tirado en las carpetas y no es un soporte.
_EXTENSIONES_QUE_NO_SON_SOPORTE = frozenset(
    {".xlsx", ".xlsm", ".xls", ".db", ".ini", ".tmp", ".lnk", ".url", ".xml", ".zip"}
)


# `RegistroEnfermeria.pdf` no trae separador entre las dos palabras. Al pasarlo
# a mayúsculas quedaba «REGISTROENFERMERIA», donde ENFERMERIA ya no es una
# palabra suelta y el archivo se iba a OTROS. Se corta donde cambia de minúscula
# a mayúscula, ANTES de subirlo todo a mayúsculas.
_RE_PEGADAS = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _norm(texto: object) -> str:
    """Mayúsculas, sin tildes, sin signos: para comparar nombres de archivo."""
    s = unicodedata.normalize("NFKD", _RE_PEGADAS.sub(" ", str(texto or "")).upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s).split())


def clasificar(nombre: str, mapa: dict[str, str] | None = None) -> Grupo:
    """En qué grupo va un archivo, por su nombre.

    Gana la palabra **más larga** que aparezca, no la primera: así
    «NOTAS DE ENFERMERIA» no se lo lleva «NOTAS», y «CONSULTA DE URGENCIAS» no
    se confunde con «CONSULTA». Lo que no reconoce va a OTROS.
    """
    limpio = _norm(nombre)
    if mapa:
        # Gana la palabra MÁS LARGA del mapa, no la primera que esté escrita en
        # el JSON: con `{"TAC": …, "TAC DE TORAX": …}` el resultado no puede
        # depender del orden en que el auditor escribió las líneas.
        mejor_mapa: tuple[int, Grupo | None] = (0, None)
        for palabra, clave in mapa.items():
            aguja = _norm(palabra)
            if not aguja or aguja not in limpio or len(aguja) <= mejor_mapa[0]:
                continue
            grupo = next((g for g in TODOS_LOS_GRUPOS if g.clave == clave.strip().upper()), None)
            if grupo is not None:
                mejor_mapa = (len(aguja), grupo)
        if mejor_mapa[1] is not None:
            return mejor_mapa[1]
    # Se lleva la cuenta aparte de los grupos genéricos: solo ganan si ningún
    # grupo preciso apareció en el nombre.
    mejor: tuple[int, Grupo] = (0, GRUPO_OTROS)
    mejor_generico: tuple[int, Grupo | None] = (0, None)
    for grupo in TODOS_LOS_GRUPOS:
        for palabra in grupo.palabras:
            clave = _norm(palabra)
            if not clave or not _es_palabra(clave, limpio):
                continue
            if grupo.generico:
                if len(clave) > mejor_generico[0]:
                    mejor_generico = (len(clave), grupo)
            elif len(clave) > mejor[0]:
                mejor = (len(clave), grupo)
    if mejor[1] is GRUPO_OTROS and mejor_generico[1] is not None:
        return mejor_generico[1]
    return mejor[1]


def clasificar_con_marca(nombre: str, mapa: dict[str, str] | None = None) -> tuple[Grupo, bool]:
    """(grupo, ¿lo reconoció de verdad?).

    OTROS es a la vez un grupo con nombre propio y el cajón de lo desconocido:
    un archivo llamado «OTROS.pdf» está bien clasificado y NO debe salir en la
    lista de «revisar»; uno llamado «papel raro.pdf» sí.
    """
    grupo = clasificar(nombre, mapa)
    if grupo is not GRUPO_OTROS:
        return grupo, True
    limpio = _norm(nombre)
    caso = any(_es_palabra(_norm(p), limpio) for p in GRUPO_OTROS.palabras if _norm(p))
    if mapa and not caso:
        caso = any(_norm(p) and _norm(p) in limpio for p in mapa)
    return grupo, caso


def _es_palabra(aguja: str, pajar: str) -> bool:
    """¿Aparece `aguja` como palabra completa dentro de `pajar`?

    Con `in` a secas, «INS» (insumos) casaba dentro de «INSTITUCIONAL» y «DX»
    dentro de cualquier código. Las abreviaturas de la lista son cortas: tienen
    que ir sueltas.
    """
    return re.search(rf"(?<![A-Z0-9]){re.escape(aguja)}(?![A-Z0-9])", pajar) is not None


# `dividir_detallado_por_factura.py` deja cada detallado con el número de la
# factura por todo nombre (`HUS352904.xlsx`). Es el archivo que el auditor pasa
# a PDF para el renglón 2 del folio, así que hay que reconocerlo.
_RE_SOLO_FACTURA = re.compile(r"^HUS\s*0*\d+$")


# Windows nombra los repetidos `HC.pdf`, `HC (2).pdf`, `HC (3).pdf`. Con el
# orden natural a secas el ORIGINAL quedaba de ÚLTIMO —«HC (2)» va antes que
# «HC.» porque el espacio pesa menos que el punto—, así que la historia clínica
# salía al revés dentro del folio.
_RE_COPIA_WINDOWS = re.compile(r"^(.*?)\s*\((\d+)\)$")


def clave_orden(nombre: str) -> list:
    """Orden natural, con las copias de Windows en su sitio.

    `HC.pdf` → `HC (2).pdf` → `HC (3).pdf` → `HC (10).pdf`, que es el orden en
    que las fue guardando el auditor.
    """
    tallo, sufijo = Path(nombre).stem, Path(nombre).suffix
    copia = _RE_COPIA_WINDOWS.match(tallo)
    if copia:
        return clave_natural(f"{copia.group(1)}{sufijo}") + [int(copia.group(2))]
    return clave_natural(nombre) + [0]


def es_detallado(nombre: str) -> bool:
    limpio = _norm(Path(nombre).stem)
    if any(_norm(p) in limpio for p in PALABRAS_DETALLADO):
        return True
    return bool(_RE_SOLO_FACTURA.fullmatch(limpio)) and Path(nombre).suffix.lower() in (
        ".xlsx",
        ".xlsm",
        ".xls",
    )


# ─── Lo que se encontró en cada carpeta ──────────────────────────────────────


@dataclass
class Soporte:
    """Un PDF de la carpeta, ya clasificado."""

    ruta: Path
    grupo: Grupo
    reconocido: bool = True
    paginas: int = 0
    # Con qué nombre llegó, antes de numerarlo. Sin esto, un archivo que no se
    # reconoció salía avisado con su nombre NUEVO («3 OTROS.pdf»), que no le
    # dice nada al auditor — y el de verdad ya no está en el disco.
    nombre_original: str = ""

    def __post_init__(self) -> None:
        self.nombre_original = self.nombre_original or self.ruta.name

    @property
    def como_llego(self) -> str:
        """El nombre original si cambió; si no, el que tiene."""
        return self.nombre_original


@dataclass
class Factura:
    """Una carpeta de factura y sus soportes en orden.

    Los campos `soportes` / `destino` / `estado` / `paginas` son los del folio
    clínico (el `_EPICRIS.pdf`); los que terminan en `_factura` son los del
    folio de la factura (el `_FACTURA.pdf`).
    """

    factura: str
    carpeta: Path
    soportes: list[Soporte] = field(default_factory=list)
    detallados: list[Path] = field(default_factory=list)
    destino: Path | None = None
    paginas: int = 0
    omitidos: list[str] = field(default_factory=list)
    estado: str = ""
    # El folio de la factura.
    soportes_factura: list[Soporte] = field(default_factory=list)
    destino_epicris: Path | None = None
    destino_factura: Path | None = None
    paginas_factura: int = 0
    estado_factura: str = ""
    # El NIT con que el ADRES nombra los archivos (680010079201). Sale de los
    # propios archivos de la carpeta: no se inventa.
    prefijo: str = ""
    # Detallados que todavía están en Excel y hay que pasar a PDF.
    detallados_sin_pdf: list[Path] = field(default_factory=list)
    # Archivos de la carpeta que no son PDF: al folio no pueden entrar, pero
    # tampoco pueden desaparecer sin que el auditor se entere.
    no_son_pdf: list[Path] = field(default_factory=list)
    # Lo que dejó con el nombre a medio cambiar una corrida que se cayó.
    temporales_colgados: list[Path] = field(default_factory=list)
    # Folios firmados por este bot en una corrida anterior: no se vuelven a
    # meter adentro de sí mismos, se rehacen.
    folios_previos: list[Path] = field(default_factory=list)
    # Renglones que la propia factura ya trae pegados adentro (DETALLADO, DIAN,
    # NOTAS): no se le vuelven a agregar encima.
    trae_la_factura: set[str] = field(default_factory=set)

    def faltantes(self) -> list[str]:
        """Los grupos obligatorios que no aparecieron."""
        presentes = {s.grupo.clave for s in self.soportes}
        return [g.titulo for g in (GRUPOS[0], GRUPOS[1]) if g.clave not in presentes]

    def faltantes_factura(self) -> list[str]:
        """Los renglones del folio de la factura que hoy deberían estar y no están.

        Lo que la propia factura ya trae pegado adentro (`trae_la_factura`) NO
        falta: está, solo que dentro del mismo PDF.
        """
        presentes = {s.grupo.clave for s in self.soportes_factura} | self.trae_la_factura
        return [
            g.titulo
            for g in GRUPOS_FACTURA
            if g.clave in CLAVES_FACTURA_OBLIGATORIAS and g.clave not in presentes
        ]

    def notas_pendientes(self) -> bool:
        """¿Falta el renglón 4 (notas crédito)? No es un error: aún no existen."""
        presentes = {s.grupo.clave for s in self.soportes_factura} | self.trae_la_factura
        return CLAVE_NOTAS not in presentes


ESTADO_UNIDO = "UNIDO"
ESTADO_SIMULADO = "SE UNIRIA"
ESTADO_RENOMBRADO = "RENOMBRADO"
ESTADO_SIN_PDF = "SIN PDF QUE UNIR"
ESTADO_NO_PISA = "NO SE ARMO: HABRIA PISADO UN SOPORTE"
ESTADO_ERROR = "ERROR"


# Caracteres que Windows no admite en un nombre de archivo.
_RE_PROHIBIDOS = re.compile(r'[<>:"/\\|?*]')


def nombre_numerado(orden: int, grupo: Grupo, extension: str = ".pdf") -> str:
    """`1 RESPUESTA A GLOSA.pdf`, `2 HISTORIA CLINICA.pdf`…

    Es como el área nombra los soportes dentro del folio de la factura: el
    número dice en qué orden van y el nombre dice de qué es cada uno, sin tener
    que abrirlos.
    """
    limpio = _RE_PROHIBIDOS.sub(" ", grupo.titulo).strip()
    return f"{orden} {limpio}{extension}"


def nombre_folio(prefijo: str, factura: str, sufijo: str) -> str:
    """`680010079201_HUS352904_EPICRIS.pdf`.

    Es el nombre que ya traían la epicrisis y la factura antes de renombrarlas:
    el mismo con que el ADRES espera el folio armado.
    """
    tallo = f"{prefijo}_{factura}" if prefijo else factura
    return f"{tallo}{sufijo}.pdf"


def prefijo_del_nombre(nombre: str, factura: str) -> str:
    """El NIT con que vienen nombrados los archivos, o «» si el nombre no lo trae.

    `680010079201_HUS352904_EPICRIS` → `680010079201`.

    Se exige el nombre COMPLETO del ADRES —`<NIT>_<FACTURA>_<TIPO>`— y nada más.
    Con solo pedir «números al principio y esta factura después», una fecha o un
    número de ingreso pasaban por NIT (`20240913_HUS352904 EVOLUCION.pdf` →
    `20240913`) y el folio salía con el nombre equivocado.
    """
    partes = _norm(Path(nombre).stem).split()
    if len(partes) != 3 or not partes[0].isdigit() or len(partes[0]) < 6:
        return ""
    if factura_del_nombre(partes[1]) != factura:
        return ""
    if partes[2] not in {s.strip("_") for s in (SUFIJO_EPICRIS, SUFIJO_FACTURA)}:
        return ""
    return partes[0]


# El folio se llama IGUAL que el archivo del que sale (`..._EPICRIS.pdf`), así
# que por el nombre no hay forma de distinguirlos. Por eso el bot le deja una
# firma adentro a lo que escribe: en la corrida siguiente sabe cuál es suyo
# —un hecho, no una adivinanza— y jamás pisa un soporte de verdad.
MARCA_FOLIO = "motor-glosas-hus/unir_soportes_adres"
METADATOS_FOLIO = {"/Producer": MARCA_FOLIO}


def es_folio_nuestro(pdf: Path, PdfReader=None) -> bool:
    """¿Este PDF lo escribió este mismo bot en una corrida anterior?

    Se mira la firma que quedó adentro. Un PDF que no se pueda leer se toma como
    **ajeno**: ante la duda no se pisa nada.
    """
    if PdfReader is None:
        PdfReader, _ = _cargar_lector_escritor()
    try:
        datos = PdfReader(str(pdf)).metadata or {}
        return MARCA_FOLIO in str(datos.get("/Producer", ""))
    except Exception as e:  # noqa: BLE001 - un PDF ilegible no afirma nada
        logger.debug("No pude leer la firma de %s: %s", pdf.name, e)
        return False


def tiene_nombre_de_folio(tallo: str, factura: str) -> bool:
    """¿Se llama como se llamaría un folio de esta factura?"""
    limpio = _norm(tallo)
    return any(
        limpio.endswith(f"{factura} {s.strip('_')}") for s in (SUFIJO_EPICRIS, SUFIJO_FACTURA)
    )


def es_folio_previo(ruta: Path, factura: str, PdfReader=None) -> bool:
    """¿Este PDF es un folio que dejó una corrida anterior?

    Se responde con la **firma** que el bot le deja adentro a lo que escribe, no
    con el nombre: el folio se llama igual que el archivo del que salió, así que
    el nombre no distingue nada. Un PDF firmado por el bot es suyo; cualquier
    otro es un soporte de verdad y no se toca.
    """
    return tiene_nombre_de_folio(ruta.stem, factura) and es_folio_nuestro(ruta, PdfReader)


# Nombre de paso del renombrado en dos vueltas. Si la corrida se cae a mitad,
# los archivos quedan con este prefijo: `sanar_temporales()` los devuelve a su
# nombre en la corrida siguiente.
PREFIJO_TEMPORAL = "~renombrando~"


def es_temporal(nombre: str) -> bool:
    return nombre.startswith(PREFIJO_TEMPORAL)


def explicar_error(e: Exception) -> str:
    """El error del sistema, dicho como para el auditor y no como para el técnico.

    Windows contesta «[WinError 5] Acceso denegado» con dos rutas de 200
    caracteres: eso no le dice a nadie qué hacer. Casi siempre es que el PDF
    está abierto en un visor.
    """
    if isinstance(e, PermissionError):
        # En `os.replace` el bloqueado es el DESTINO (`filename2`).
        cual = getattr(e, "filename2", None) or getattr(e, "filename", None) or ""
        nombre = Path(str(cual)).name.removesuffix(".tmp")
        quien = f"«{nombre}»" if nombre else "el archivo"
        return (
            f"acceso denegado a {quien}. Casi siempre es que está ABIERTO en un visor "
            "de PDF: ciérrelo y vuelva a correr el bot. Si no, puede ser el antivirus, "
            "o que no tiene permiso para escribir en esa carpeta."
        )
    return str(e)


def sanar_temporales(carpeta: Path) -> list[tuple[str, Path]]:
    """Devuelve a su nombre los archivos que dejó a medias una corrida caída.

    Un `~renombrando~HC.pdf` colgado no es basura: es la historia clínica del
    paciente con el nombre a medio cambiar. Se le quita el prefijo y se deja
    donde estaba, sin pisar nada.
    """
    sanados: list[tuple[str, Path]] = []
    # Los pedazos y cuerpos que deja el armado si se cae a mitad, y el
    # `..._FACTURA.pdf.tmp` que queda cuando el destino estaba bloqueado. Son
    # basura del bot, con su propia terminación: no se confunden con nada del
    # auditor.
    regados = {p for patron in ("*.tmp.pdf*", "*.pdf.tmp") for p in carpeta.rglob(patron)}
    for basura in sorted(p for p in regados if p.is_file()):
        with contextlib.suppress(OSError):
            basura.unlink()
            logger.info("  Limpiado: %s", basura.name)
    for r in sorted(p for p in carpeta.rglob(f"{PREFIJO_TEMPORAL}*") if p.is_file()):
        limpio = r.name
        while es_temporal(limpio):
            limpio = limpio[len(PREFIJO_TEMPORAL) :]
        if not limpio:
            continue
        try:
            destino, _ = nombre_libre(r.parent, limpio)
            r.rename(destino)
        except OSError as e:
            logger.warning("  No pude devolverle el nombre a %s: %s", r.name, e)
            continue
        sanados.append((r.name, destino))
    return sanados


def numeros_de_renglon(soportes: list[Soporte]) -> list[int]:
    """A cada soporte le toca el número de su RENGLÓN, no el de su posición.

    Si una factura trae dos historias clínicas, las dos son el renglón 2: en la
    carátula del folio hay un solo «2. HISTORIA CLINICA». La segunda queda como
    «2 HISTORIA CLINICA (2).pdf», que es como Windows nombra los repetidos.
    """
    numeros: dict[str, int] = {}
    for s in soportes:
        if s.grupo.clave not in numeros:
            numeros[s.grupo.clave] = len(numeros) + 1
    return [numeros[s.grupo.clave] for s in soportes]


def nombres_en_orden(soportes: list[Soporte]) -> list[str]:
    """El nombre que le va a quedar a cada soporte. Uno por soporte, en orden.

    Cuando dos van en el mismo renglón, el segundo lleva el «(2)» de Windows:
    `2 HISTORIA CLINICA.pdf` y `2 HISTORIA CLINICA (2).pdf`. Se calcula aquí y
    no al renombrar, para que lo que se ve en pantalla y en el reporte sea
    EXACTAMENTE lo que va a quedar en la carpeta. Antes las dos salían listadas
    con el mismo nombre y parecía que una hubiera pisado a la otra.
    """
    usados: dict[str, int] = {}
    nombres: list[str] = []
    for soporte, numero in zip(soportes, numeros_de_renglon(soportes)):
        base = nombre_numerado(numero, soporte.grupo, soporte.ruta.suffix)
        usados[base] = usados.get(base, 0) + 1
        if usados[base] == 1:
            nombres.append(base)
            continue
        tallo, sufijo = Path(base).stem, Path(base).suffix
        nombres.append(f"{tallo} ({usados[base]}){sufijo}")
    return nombres


def renombrar_lista(soportes: list[Soporte], aplicar: bool = False) -> list[tuple[Path, str]]:
    """Renombra una lista de soportes a `<n> <GRUPO>.pdf`, en su orden.

    Devuelve [(ruta actual, nombre nuevo)]. Se hace en dos vueltas —primero a un
    nombre temporal— porque el nombre que le toca a un archivo puede ser el que
    todavía tiene otro: renombrando de una, uno pisaría al otro.

    Si algo falla a mitad, **se deshace**: los que ya iban con nombre de paso
    vuelven al que tenían. Antes quedaban como «~renombrando~…» para siempre.
    """
    plan = list(zip((s.ruta for s in soportes), nombres_en_orden(soportes)))
    if not aplicar:
        return plan
    # (soporte, nombre original, ruta temporal, nombre nuevo)
    temporales: list[tuple[Soporte, str, Path, str]] = []
    try:
        for soporte, (ruta, nuevo) in zip(soportes, plan):
            if ruta.name == nuevo or not ruta.exists():
                # Si el archivo ya no está (se lo llevaron del share a mitad de
                # la corrida), no se cae el lote: se sigue con los demás.
                continue
            # Nombre de paso LIBRE: con `ruta.with_name(...)` a secas, un
            # «~renombrando~HC.pdf» colgado de una corrida caída se pisaba y ese
            # soporte se perdía.
            temporal, _ = nombre_libre(ruta.parent, f"{PREFIJO_TEMPORAL}{ruta.name}")
            ruta.rename(temporal)
            temporales.append((soporte, ruta.name, temporal, nuevo))
        for soporte, _antes, temporal, nuevo in temporales:
            destino, _ = nombre_libre(temporal.parent, nuevo)
            temporal.rename(destino)
            soporte.ruta = destino
    except OSError:
        _deshacer_renombrado(temporales)
        raise
    return plan


def _deshacer_renombrado(temporales: list[tuple[Soporte, str, Path, str]]) -> None:
    """Devuelve a su nombre lo que quedó con nombre de paso."""
    for soporte, antes, temporal, _nuevo in temporales:
        if not temporal.exists():
            continue  # ese ya se renombró bien
        try:
            destino, _ = nombre_libre(temporal.parent, antes)
            temporal.rename(destino)
            soporte.ruta = destino
        except OSError as e:
            logger.warning("  No pude deshacer el renombrado de %s: %s", antes, e)


def renombrar_en_orden(fac: Factura, aplicar: bool = False) -> list[tuple[Path, str]]:
    """Los soportes del folio clínico, numerados en su orden."""
    return renombrar_lista(fac.soportes, aplicar)


def nombre_libre(carpeta: Path, nombre: str) -> tuple[Path, bool]:
    """(ruta libre en la carpeta, ¿hubo que renombrar?). No se pisa nada."""
    destino = carpeta / nombre
    if not destino.exists():
        return destino, False
    tallo, sufijo = Path(nombre).stem, Path(nombre).suffix
    for n in range(2, 1000):
        candidato = carpeta / f"{tallo} ({n}){sufijo}"
        if not candidato.exists():
            return candidato, True
    raise ValueError(f"No hay un nombre libre para {nombre!r} en {carpeta}")


def _factura_de_carpeta(carpeta: Path) -> str:
    """`HUS379477_PEND. CARTA CORONEL` → `HUS379477`; si no hay número, el nombre.

    Usa el mismo lector que el bot que archiva los soportes: la regla de cómo se
    saca el número de factura de un nombre vive en un solo sitio.
    """
    return factura_del_nombre(carpeta.name) or carpeta.name.strip()


def planificar(
    carpeta: Path,
    facturas: set[str] | None = None,
    mapa: dict[str, str] | None = None,
) -> list[Factura]:
    """Qué se uniría en cada carpeta de factura, sin escribir nada."""
    salida: list[Factura] = []
    for sub in sorted(p for p in carpeta.iterdir() if p.is_dir()):
        numero = _factura_de_carpeta(sub)
        if facturas is not None and _norm(numero) not in facturas:
            continue
        salida.append(_planificar_carpeta(sub, numero, mapa))
    return salida


def _planificar_carpeta(sub: Path, numero: str, mapa: dict[str, str] | None) -> Factura:
    """Lo que hay en la carpeta de UNA factura, repartido en sus dos folios."""
    fac = Factura(factura=numero, carpeta=sub)
    archivos = sorted(
        r for r in sub.rglob("*") if r.is_file() and not r.name.startswith(("~$", "."))
    )
    # Lo que dejó a medias una corrida caída: no entra al folio con ese nombre,
    # pero tampoco se ignora. Con --aplicar se le devuelve el suyo antes de
    # empezar (`sanar_temporales`).
    fac.temporales_colgados = [r for r in archivos if es_temporal(r.name)]
    archivos = [r for r in archivos if not es_temporal(r.name)]
    # El NIT sale del nombre de los propios archivos (la epicrisis y la factura
    # vienen como 680010079201_HUS######_...). Si no lo traen, queda vacío.
    for r in archivos:
        if r.suffix.lower() == ".pdf" and (encontrado := prefijo_del_nombre(r.stem, numero)):
            fac.prefijo = encontrado
            break
    PdfReader, _ = _cargar_lector_escritor()

    pdfs: list[Path] = []
    for r in archivos:
        if r.suffix.lower() in (".xlsx", ".xls") and es_detallado(r.name):
            fac.detallados.append(r)
            continue
        if r.suffix.lower() != ".pdf":
            if r.suffix.lower() not in _EXTENSIONES_QUE_NO_SON_SOPORTE:
                fac.no_son_pdf.append(r)
            continue
        if r.stem.upper().endswith(SUFIJO_UNIDO):
            continue  # el consolidado de una corrida anterior
        if es_folio_previo(r, numero, PdfReader):
            # Es un folio que escribió este mismo bot: no se vuelve a meter
            # dentro de sí mismo, se rehace. Un archivo que SOLO se llame así
            # —la epicrisis viene como `..._EPICRIS.pdf`— es un soporte de
            # verdad y sigue de largo, como cualquier otro.
            fac.folios_previos.append(r)
            continue
        if es_detallado(r.name):
            fac.detallados.append(r)
        pdfs.append(r)

    # Dentro de cada grupo, orden natural por el nombre del archivo.
    soportes = [
        Soporte(ruta=p, grupo=g, reconocido=ok)
        for p in pdfs
        for g, ok in [clasificar_con_marca(p.name, mapa)]
    ]
    soportes.sort(key=lambda s: (s.grupo.orden, clave_orden(s.ruta.name)))
    fac.soportes = [s for s in soportes if s.grupo.folio == FOLIO_EPICRIS]
    fac.soportes_factura = [s for s in soportes if s.grupo.folio == FOLIO_FACTURA]
    # El detallado que solo está en Excel: al folio únicamente entran PDF.
    if not any(s.grupo.clave == "DETALLADO" for s in fac.soportes_factura):
        fac.detallados_sin_pdf = [d for d in fac.detallados if d.suffix.lower() != ".pdf"]
    fac.destino = sub / f"{numero}{SUFIJO_UNIDO}.pdf"
    fac.destino_epicris = sub / nombre_folio(fac.prefijo, numero, SUFIJO_EPICRIS)
    fac.destino_factura = sub / nombre_folio(fac.prefijo, numero, SUFIJO_FACTURA)
    fac.estado = ESTADO_SIMULADO if fac.soportes else ESTADO_SIN_PDF
    fac.estado_factura = ESTADO_SIMULADO if fac.soportes_factura else ESTADO_SIN_PDF
    return fac


def unir(
    carpeta: Path,
    facturas: set[str] | None = None,
    mapa: dict[str, str] | None = None,
    aplicar: bool = False,
) -> list[Factura]:
    """Une los soportes de cada factura. Sin `aplicar`, solo dice qué haría."""
    plan = planificar(carpeta, facturas, mapa)
    if not aplicar:
        return plan
    PdfReader, PdfWriter = _cargar_lector_escritor()
    for fac in plan:
        if fac.estado != ESTADO_SIMULADO or fac.destino is None:
            continue
        try:
            paginas, omitidos = unir_pdfs(
                [s.ruta for s in fac.soportes], fac.destino, PdfReader, PdfWriter
            )
            fac.paginas, fac.omitidos = paginas, omitidos
            fac.estado = ESTADO_UNIDO if paginas else ESTADO_ERROR
            if not paginas:
                fac.omitidos.append("ningún PDF tenía páginas legibles")
        except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
            logger.warning("  %s: %s", fac.factura, e)
            fac.estado = ESTADO_ERROR
            fac.omitidos.append(str(e))
    return plan


# ─── Los dos folios de cada factura ──────────────────────────────────────────


def aplicar_folios(
    plan: list[Factura],
    aplicar: bool = False,
    prefijo: str = "",
    caratula: bool = True,
) -> list[Factura]:
    """Deja cada factura con sus DOS folios, como los pide el ADRES.

    En la carpeta de la factura:
      1. numera los soportes clínicos («1 RESPUESTA A GLOSA.pdf»,
         «2 EPICRISIS.pdf», «3 HISTORIA CLINICA.pdf»…) y los une en
         `<NIT>_<FACTURA>_EPICRIS.pdf`;
      2. numera la factura y su soporte contable («1 FACTURA.pdf»,
         «2 DETALLADO.pdf», «3 REPRESENTACION GRAFICA DIAN.pdf»,
         «4 NOTAS CREDITO.pdf») y los une en `<NIT>_<FACTURA>_FACTURA.pdf`.

    Numerar primero no es adorno: es lo que **deja libre el nombre del folio**,
    porque ese nombre es justo el que traían la epicrisis (`..._EPICRIS.pdf`) y
    la factura (`..._FACTURA.pdf`) antes de renombrarlas.
    """
    for fac in plan:
        if prefijo and not fac.prefijo:
            fac.prefijo = prefijo
            fac.destino_epicris = fac.carpeta / nombre_folio(prefijo, fac.factura, SUFIJO_EPICRIS)
            fac.destino_factura = fac.carpeta / nombre_folio(prefijo, fac.factura, SUFIJO_FACTURA)
    if not aplicar:
        return plan
    PdfReader, PdfWriter = _cargar_lector_escritor()
    for n, fac in enumerate(plan, 1):
        # Sin esto el bot se queda callado varios minutos sobre el share y
        # parece colgado.
        logger.info("  [%d/%d] %s", n, len(plan), fac.factura)
        try:
            renombrar_lista(fac.soportes, aplicar=True)
            renombrar_lista(fac.soportes_factura, aplicar=True)
        except OSError as e:
            # Un archivo abierto en Acrobat, sin permisos, o el share que se cae:
            # esa factura se salta y las otras 323 siguen. Queda anotado.
            dicho = explicar_error(e)
            logger.warning("  %s: no pude renombrar (%s)", fac.factura, dicho)
            fac.omitidos.append(f"no pude renombrar: {dicho}")
            fac.estado = fac.estado_factura = ESTADO_ERROR
            continue
        _unir_folio(fac, FOLIO_EPICRIS, PdfReader, PdfWriter, caratula)
        _unir_folio(fac, FOLIO_FACTURA, PdfReader, PdfWriter, caratula)
    return plan


# ─── La carátula: el índice que abre el folio ────────────────────────────────


def entradas_de_caratula(
    soportes: list[Soporte], paginas: dict[Path, int], desde: int = 2
) -> list[tuple[str, int]]:
    """[(«1.RESPUESTA A GLOSA», 2), («2.HISTORIA CLINICA», 70)…]

    Una línea por RENGLÓN, no por archivo: si la factura trae dos historias
    clínicas, en la carátula hay un solo «2.HISTORIA CLINICA» y apunta a donde
    empieza la primera. `desde` es la página en que arranca el contenido — 2,
    porque la 1 es la carátula misma.
    """
    entradas: list[tuple[str, int]] = []
    vistos: set[str] = set()
    pagina = desde
    for numero, soporte in zip(numeros_de_renglon(soportes), soportes):
        cuantas = paginas.get(soporte.ruta, 0)
        if not cuantas:
            continue  # no entró al folio: no puede figurar en el índice
        if soporte.grupo.clave not in vistos:
            vistos.add(soporte.grupo.clave)
            entradas.append((f"{numero}.{soporte.grupo.titulo}", pagina))
        pagina += cuantas
    return entradas


def escribir_caratula(entradas: list[tuple[str, int]], destino: Path) -> bool:
    """La página de índice, como la pide el área: renglón, línea y página.

    Devuelve False si no hay con qué dibujarla (falta reportlab); el folio se
    arma igual, sin carátula, y se avisa.
    """
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError:
        return False

    ancho, alto = letter
    izquierda, derecha = 60, ancho - 60
    c = canvas.Canvas(str(destino), pagesize=letter)
    y = alto - 70
    for texto, pagina in entradas:
        c.setFont("Helvetica", 11)
        c.drawString(izquierda, y, texto)
        numero = str(pagina)
        c.drawRightString(derecha, y, numero)
        # La línea que une el renglón con su página, sin tocar ni uno ni otro.
        inicio = izquierda + c.stringWidth(texto, "Helvetica", 11) + 6
        fin = derecha - c.stringWidth(numero, "Helvetica", 11) - 6
        if fin > inicio:
            c.setLineWidth(0.5)
            c.line(inicio, y - 2, fin, y - 2)
        y -= 25
    c.save()
    return True


def _unir_folio(fac: Factura, cual: str, PdfReader, PdfWriter, caratula: bool = True) -> None:
    """Une uno de los dos folios. Una factura mala no tumba el lote."""
    clinico = cual == FOLIO_EPICRIS
    soportes = fac.soportes if clinico else fac.soportes_factura
    destino = fac.destino_epicris if clinico else fac.destino_factura
    if not soportes or destino is None:
        return

    # EL CANDADO QUE IMPORTA. El folio se llama igual que el archivo del que
    # sale, así que su destino puede ser un soporte de verdad. Si el bot se
    # equivoca al decidir cuál es el folio de la corrida anterior, lo deja fuera
    # del folio Y ADEMÁS lo pisa: la epicrisis se pierde para siempre y el folio
    # sube al ADRES sin ella. No hay respaldo.
    #
    # Por eso, a la hora de escribir, solo se pisa lo que se sabe con certeza
    # que es el folio de una corrida anterior. Cualquier otra cosa que esté en
    # esa ruta detiene el armado de ESA factura y se avisa. Perder un soporte no
    # se deshace; no armar un folio, sí.
    if destino.exists() and not es_folio_nuestro(destino, PdfReader):
        aviso = (
            f"NO se armó el folio: {destino.name} ya existe y no lo escribió este bot. "
            "Puede ser un soporte de verdad. Si es un soporte, renómbrelo con su "
            "número y vuelva a correr; si es un folio viejo, bórrelo."
        )
        logger.warning("  %s: %s", fac.factura, aviso)
        fac.omitidos.append(aviso)
        if clinico:
            fac.estado = ESTADO_NO_PISA
        else:
            fac.estado_factura = ESTADO_NO_PISA
        return

    # El folio de la FACTURA NO lleva índice: lo pidió así el área.
    caratula = caratula and clinico
    pedazos: list[Path] = []
    try:
        detalle: list[tuple[Path, int]] = []
        if clinico:
            entradas = [s.ruta for s in soportes]
        else:
            entradas, pedazos = piezas_del_folio_factura(fac, PdfReader, PdfWriter)
        cuerpo = destino.with_suffix(".cuerpo.tmp.pdf") if caratula else destino
        paginas, omitidos = unir_pdfs(
            entradas, cuerpo, PdfReader, PdfWriter, METADATOS_FOLIO, detalle
        )
        if paginas and caratula:
            paginas, omitidos = _poner_caratula(
                fac, soportes, destino, cuerpo, detalle, omitidos, PdfReader, PdfWriter
            )
        estado = ESTADO_UNIDO if paginas else ESTADO_ERROR
        if not paginas:
            omitidos.append("ningún PDF tenía páginas legibles")
    except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
        dicho = explicar_error(e)
        logger.warning("  %s: %s", fac.factura, dicho)
        paginas, omitidos, estado = 0, [dicho], ESTADO_ERROR
    finally:
        for basura in pedazos:
            with contextlib.suppress(OSError):
                basura.unlink()
    if clinico:
        fac.paginas, fac.estado = paginas, estado
    else:
        fac.paginas_factura, fac.estado_factura = paginas, estado
    fac.omitidos.extend(omitidos)


def _extraer_paginas(
    origen: Path, desde: int, hasta: int, destino: Path, PdfReader, PdfWriter
) -> Path:
    """Saca las páginas [desde, hasta] de `origen` a un PDF aparte."""
    escritor = PdfWriter()
    for pagina in list(PdfReader(str(origen)).pages)[desde - 1 : hasta]:
        escritor.add_page(pagina)
    with open(destino, "wb") as fh:
        escritor.write(fh)
    return destino


def piezas_del_folio_factura(fac: Factura, PdfReader, PdfWriter) -> tuple[list[Path], list[Path]]:
    """Los PDF del folio de la factura, en el orden 1-2-3-4, y qué borrar después.

    El `..._FACTURA.pdf` que viene con el XML trae varios renglones pegados: la
    factura, a veces el detallado, la representación gráfica de la DIAN y a
    veces la nota crédito. Cuando el detallado llega aparte (en Excel), no basta
    con ponerlo detrás: **iría después de la representación gráfica**, y el área
    lo quiere de segundo. Así que se parte el PDF y cada pedazo va a su puesto.
    """
    sueltos = {s.grupo.clave: s.ruta for s in fac.soportes_factura}
    bulto = sueltos.pop("FACTURA", None)
    if bulto is None:
        # Sin la factura no hay nada que partir: lo que haya, en su orden.
        return [sueltos[c] for c in ORDEN_FOLIO_FACTURA if c in sueltos], []

    partes = partes_de_la_factura(bulto, PdfReader)
    if not partes or not sueltos:
        # O no se pudo mirar adentro, o no hay nada que intercalar: va entero.
        return [bulto] + [sueltos[c] for c in ORDEN_FOLIO_FACTURA if c in sueltos], []

    piezas: list[Path] = []
    temporales: list[Path] = []
    for n, clave in enumerate(ORDEN_FOLIO_FACTURA, start=1):
        if clave in sueltos:
            piezas.append(sueltos[clave])  # el archivo aparte manda
            continue
        if clave not in partes:
            continue
        desde, hasta = partes[clave]
        pedazo = bulto.with_suffix(f".{n}{clave}.tmp.pdf")
        try:
            piezas.append(_extraer_paginas(bulto, desde, hasta, pedazo, PdfReader, PdfWriter))
            temporales.append(pedazo)
        except Exception as e:  # noqa: BLE001 - si no se puede partir, va entero
            logger.warning("  %s: no pude partir %s (%s)", fac.factura, bulto.name, e)
            for basura in temporales:
                with contextlib.suppress(OSError):
                    basura.unlink()
            return [bulto] + [sueltos[c] for c in ORDEN_FOLIO_FACTURA if c in sueltos], []
    return piezas, temporales


def _poner_caratula(
    fac: Factura,
    soportes: list[Soporte],
    destino: Path,
    cuerpo: Path,
    detalle: list[tuple[Path, int]],
    omitidos: list[str],
    PdfReader,
    PdfWriter,
) -> tuple[int, list[str]]:
    """Antepone el índice al folio y deja todo en `destino`."""
    caratula = destino.with_suffix(".caratula.tmp.pdf")
    try:
        entradas = entradas_de_caratula(soportes, dict(detalle))
        if not escribir_caratula(entradas, caratula):
            # Sin reportlab no hay carátula, pero el folio no se pierde.
            reemplazar_con_reintento(cuerpo, destino)
            omitidos.append("sin carátula: falta reportlab (py -m pip install reportlab)")
            return len(PdfReader(str(destino)).pages), omitidos
        paginas, mas = unir_pdfs([caratula, cuerpo], destino, PdfReader, PdfWriter, METADATOS_FOLIO)
        return paginas, omitidos + mas
    finally:
        for basura in (caratula, cuerpo):
            with contextlib.suppress(OSError):
                basura.unlink()


def folios_de_facturas(
    carpeta_facturas: Path,
    salida: Path,
    carpeta_detallados: Path | None = None,
    prefijo: str = "",
    facturas: set[str] | None = None,
    aplicar: bool = False,
) -> list[FolioSuelto]:
    """El folio de la factura, suelto en `salida` y sin crear carpetas.

    Toma el `<NIT>_<FACTURA>_FACTURA.pdf` de la carpeta del XML, le intercala el
    detallado que esté en `carpeta_detallados`, y deja el folio armado en el
    orden que pidió el área: 1 FACTURA · 2 DETALLADO · 3 REPRESENTACIÓN GRÁFICA
    DIAN · 4 NOTAS CRÉDITO. Sin índice, como el folio de la factura de siempre.
    """
    PdfReader, PdfWriter = _cargar_lector_escritor()
    indice = indice_facturas(carpeta_facturas)
    detallados = _indice_detallados(carpeta_detallados) if carpeta_detallados else {}
    numeros = sorted(facturas) if facturas is not None else sorted(indice)

    hechos: list[FolioSuelto] = []
    for numero in numeros:
        pdf = indice.get(numero)
        destino = salida / nombre_folio(prefijo, numero, SUFIJO_FACTURA)
        folio = FolioSuelto(numero, pdf or Path(), destino)
        hechos.append(folio)
        if pdf is None:
            folio.aviso = "no está el PDF de la factura en la carpeta del XML"
            logger.warning("  %s: %s", numero, folio.aviso)
            continue
        if not aplicar:
            continue
        if destino.exists() and not es_folio_nuestro(destino, PdfReader):
            folio.aviso = (
                f"NO se armó: {destino.name} ya existe y no lo escribió este bot. "
                "Revíselo; si es un folio viejo, bórrelo y vuelva a correr."
            )
            logger.warning("  %s: %s", numero, folio.aviso)
            continue
        salida.mkdir(parents=True, exist_ok=True)
        try:
            folio.paginas = _armar_folio_factura_suelto(
                numero, pdf, detallados.get(numero), destino, folio, PdfReader, PdfWriter
            )
        except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
            folio.aviso = explicar_error(e)
            logger.warning("  %s: %s", numero, folio.aviso)
    return hechos


def _indice_detallados(carpeta: Path) -> dict[str, Path]:
    """Número de factura → su detallado, prefiriendo el que ya está en PDF."""
    indice: dict[str, Path] = {}
    for r in sorted(carpeta.rglob("*")):
        if not r.is_file() or r.suffix.lower() not in {".pdf", ".xlsx", ".xlsm", ".xls"}:
            continue
        numero = factura_del_nombre(r.name)
        if not numero:
            continue
        previo = indice.get(numero)
        if previo is None or (previo.suffix.lower() != ".pdf" and r.suffix.lower() == ".pdf"):
            indice[numero] = r
    return indice


def _armar_folio_factura_suelto(
    numero: str,
    pdf: Path,
    detallado: Path | None,
    destino: Path,
    folio: FolioSuelto,
    PdfReader,
    PdfWriter,
) -> int:
    """Arma el folio de una factura reusando el mismo motor del folio normal."""
    fac = Factura(factura=numero, carpeta=destino.parent)
    fac.soportes_factura.append(Soporte(ruta=pdf, grupo=GRUPO_FACTURA))
    fac.trae_la_factura = renglones_que_trae(pdf, PdfReader)

    if detallado is not None:
        if "DETALLADO" in fac.trae_la_factura:
            folio.aviso = "la factura ya trae el detallado adentro; no se le agregó el de aparte"
        elif detallado.suffix.lower() == ".pdf":
            fac.soportes_factura.append(Soporte(ruta=detallado, grupo=GRUPO_DETALLADO))
        else:
            fac.detallados_sin_pdf.append(detallado)
            for _, _, estado in convertir_detallados([fac], aplicar=True):
                if estado != "PASADO A PDF":
                    folio.aviso = f"el detallado no se pudo pasar a PDF: {estado}"

    entradas, pedazos = piezas_del_folio_factura(fac, PdfReader, PdfWriter)
    try:
        paginas, omitidos = unir_pdfs(entradas, destino, PdfReader, PdfWriter, METADATOS_FOLIO)
    finally:
        for basura in pedazos:
            with contextlib.suppress(OSError):
                basura.unlink()
    if omitidos:
        folio.aviso = (folio.aviso + " | " if folio.aviso else "") + "; ".join(omitidos)
    return paginas


# ─── Dejar en cada carpeta solo los dos folios ───────────────────────────────

# Los soportes NO se borran: se mueven aquí. Son los documentos clínicos del
# paciente y son la única fuente para rehacer un folio. El auditor los revisa
# y los borra él, cuando esté seguro.
CARPETA_APARTADOS = "_APARTADOS_REVISAR_Y_BORRAR"


@dataclass
class Limpieza:
    """Qué se le hizo a una carpeta de factura."""

    factura: str
    carpeta: Path
    apartados: int = 0
    aviso: str = ""


def es_folio_armado(nombre: str, factura: str) -> tuple[bool, str]:
    """¿Este archivo es uno de los dos folios de esta factura? Y cuál."""
    tallo = Path(nombre).stem
    if Path(nombre).suffix.lower() != ".pdf" or factura_del_nombre(nombre) != factura:
        return False, ""
    for sufijo in (SUFIJO_EPICRIS, SUFIJO_FACTURA):
        if _norm(tallo).endswith(_norm(sufijo.strip("_"))):
            return True, sufijo
    return False, ""


def dejar_solo_los_folios(carpeta: Path, aplicar: bool = False) -> list[Limpieza]:
    """En cada carpeta de factura deja solo «..._EPICRIS.pdf» y «..._FACTURA.pdf».

    Lo demás se APARTA a «_APARTADOS_REVISAR_Y_BORRAR», no se borra: son los
    soportes clínicos y son la única fuente para rehacer un folio. Y si a una
    carpeta le falta alguno de los dos folios, no se le toca nada — apartarle
    los soportes la dejaría sin nada que radicar.
    """
    apartados_raiz = carpeta / CARPETA_APARTADOS
    hechas: list[Limpieza] = []
    for sub in sorted(p for p in carpeta.iterdir() if p.is_dir()):
        if sub.name == CARPETA_APARTADOS:
            continue
        numero = factura_del_nombre(sub.name)
        limpieza = Limpieza(numero, sub)
        hechas.append(limpieza)
        if not numero:
            limpieza.aviso = "el nombre de la carpeta no dice de qué factura es"
            logger.warning("  %s: %s", sub.name, limpieza.aviso)
            continue

        archivos = [p for p in sorted(sub.rglob("*")) if p.is_file()]
        folios = {s for p in archivos for hay, s in [es_folio_armado(p.name, numero)] if hay}
        faltan = [s.strip("_") for s in (SUFIJO_EPICRIS, SUFIJO_FACTURA) if s not in folios]
        if faltan:
            limpieza.aviso = f"NO se tocó: falta el folio de la {' y de la '.join(faltan)}"
            logger.warning("  %s: %s", numero, limpieza.aviso)
            continue

        sobran = [p for p in archivos if not es_folio_armado(p.name, numero)[0]]
        limpieza.apartados = len(sobran)
        if not aplicar or not sobran:
            continue
        destino = apartados_raiz / sub.name
        destino.mkdir(parents=True, exist_ok=True)
        for suelto in sobran:
            try:
                libre, _ = nombre_libre(destino, suelto.name)
                shutil.move(str(suelto), str(libre))
            except OSError as e:
                limpieza.apartados -= 1
                limpieza.aviso = explicar_error(e)
                logger.warning("  %s: %s", numero, limpieza.aviso)
    return hechas


@dataclass
class Salida:
    """Qué folios se sacaron de una carpeta de factura."""

    factura: str
    carpeta: Path
    sacados: int = 0
    aviso: str = ""


def sacar_los_folios(carpeta: Path, aplicar: bool = False) -> list[Salida]:
    """Saca los dos folios de cada subcarpeta y los deja sueltos en `carpeta`.

    Así queda todo igual: los de las facturas que tenían carpeta de soportes
    junto a los que ya estaban sueltos. La carpeta vacía se va; si adentro
    sobró algo, se queda y se avisa — nada desaparece sin que el auditor lo sepa.
    """
    hechas: list[Salida] = []
    for sub in sorted(p for p in carpeta.iterdir() if p.is_dir()):
        if sub.name == CARPETA_APARTADOS:
            continue
        numero = factura_del_nombre(sub.name)
        salida = Salida(numero, sub)
        hechas.append(salida)
        folios = [
            p for p in sorted(sub.iterdir()) if p.is_file() and es_folio_armado(p.name, numero)[0]
        ]
        if not folios:
            salida.aviso = "no tiene ningún folio armado adentro"
            logger.warning("  %s: %s", numero or sub.name, salida.aviso)
            continue
        for folio in folios:
            destino = carpeta / folio.name
            if destino.exists():
                salida.aviso = f"ya hay uno suelto con el nombre «{folio.name}»; no se pisó"
                logger.warning("  %s: %s", numero, salida.aviso)
                continue
            salida.sacados += 1
            if not aplicar:
                continue
            try:
                shutil.move(str(folio), str(destino))
            except OSError as e:
                salida.sacados -= 1
                salida.aviso = explicar_error(e)
                logger.warning("  %s: %s", numero, salida.aviso)
        if not aplicar:
            continue
        quedan = [p for p in sub.rglob("*") if p.is_file()]
        if quedan:
            # Se suma al aviso que ya hubiera: el de la colisión importa más y
            # no puede perderse por este.
            cola = f"la carpeta quedó con {len(quedan)} archivo(s) adentro; no se borró"
            salida.aviso = f"{salida.aviso} | {cola}" if salida.aviso else cola
            continue
        with contextlib.suppress(OSError):
            shutil.rmtree(sub)
    return hechas


@dataclass
class Traido:
    """El XML que se trajo (o no) para una factura."""

    factura: str
    traidos: int = 0
    aviso: str = ""


def facturas_con_folio(carpeta: Path) -> list[str]:
    """Las facturas que ya tienen algún folio suelto en la carpeta de radicación."""
    numeros: set[str] = set()
    for pdf in carpeta.glob("*.pdf"):
        numero = factura_del_nombre(pdf.name)
        if numero and es_folio_armado(pdf.name, numero)[0]:
            numeros.add(numero)
    return sorted(numeros)


def traer_los_xml(
    carpeta: Path,
    carpeta_facturas: Path,
    prefijo: str = "",
    facturas: set[str] | None = None,
    aplicar: bool = False,
) -> list[Traido]:
    """Copia el XML de cada factura junto a sus folios, suelto y sin carpetas.

    Se COPIA, no se mueve: la carpeta del XML es la fuente del paquete y no
    puede quedar vacía. Y no se pisa un XML que ya estuviera en el destino.
    """
    indice: dict[str, Path] = {}
    for x in sorted(carpeta_facturas.rglob("*.xml")):
        numero = factura_del_nombre(x.name)
        if numero:
            indice.setdefault(numero, x)

    numeros = [f for f in facturas_con_folio(carpeta) if facturas is None or f in facturas]
    hechos: list[Traido] = []
    for numero in numeros:
        traido = Traido(numero)
        hechos.append(traido)
        origen = indice.get(numero)
        if origen is None:
            traido.aviso = "no está el XML en la carpeta del paquete"
            logger.warning("  %s: %s", numero, traido.aviso)
            continue
        destino = carpeta / (
            nombre_folio(prefijo, numero, SUFIJO_FACTURA).replace(".pdf", ".xml")
            if prefijo
            else origen.name
        )
        if destino.exists():
            traido.aviso = f"ya estaba «{destino.name}» en la carpeta; no se pisó"
            logger.warning("  %s: %s", numero, traido.aviso)
            continue
        traido.traidos = 1
        if not aplicar:
            continue
        try:
            copiar_como(origen, destino)
        except OSError as e:
            traido.traidos = 0
            traido.aviso = explicar_error(e)
            logger.warning("  %s: %s", numero, traido.aviso)
    return hechos


def leer_lista_facturas(ruta: Path) -> set[str]:
    """Las facturas de un .txt, una por línea, como las pega el área del Excel.

    Aguanta ceros de relleno, espacios y líneas en blanco. Las que empiezan por
    «#» son comentarios.
    """
    facturas: set[str] = set()
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#"):
            continue
        factura = factura_del_nombre(limpia)
        if factura:
            facturas.add(factura)
    return facturas


# ─── El folio de las facturas que solo tienen la respuesta ───────────────────


@dataclass
class FolioSuelto:
    """Una respuesta a glosa convertida en folio clínico, sin carpeta propia."""

    factura: str
    origen: Path
    destino: Path | None = None
    paginas: int = 0
    aviso: str = ""


def folios_de_respuestas(
    carpeta_rta: Path,
    salida: Path,
    prefijo: str = "",
    facturas: set[str] | None = None,
    aplicar: bool = False,
    caratula: bool = True,
) -> list[FolioSuelto]:
    """Un folio clínico por respuesta suelta: el índice y la respuesta, nada más.

    Es para las facturas que no tienen carpeta de soportes. El folio queda
    directo en `salida` como «<NIT>_<FACTURA>_EPICRIS.pdf», SIN crear carpetas.
    Sin `aplicar` solo dice qué haría y no toca el disco.
    """
    PdfReader, PdfWriter = _cargar_lector_escritor()
    hechos: list[FolioSuelto] = []
    for pdf in sorted(carpeta_rta.glob("*.pdf"), key=lambda p: clave_orden(p.name)):
        factura = factura_del_nombre(pdf.name)
        if not factura:
            hechos.append(FolioSuelto("", pdf, aviso="el nombre no dice de qué factura es"))
            continue
        if facturas is not None and factura not in facturas:
            continue
        destino = salida / nombre_folio(prefijo, factura, SUFIJO_EPICRIS)
        folio = FolioSuelto(factura, pdf, destino)
        hechos.append(folio)
        if not aplicar:
            continue
        if destino.exists() and not es_folio_nuestro(destino, PdfReader):
            folio.aviso = (
                f"NO se armó: {destino.name} ya existe y no lo escribió este bot. "
                "Revíselo; si es un folio viejo, bórrelo y vuelva a correr."
            )
            logger.warning("  %s: %s", factura, folio.aviso)
            continue
        salida.mkdir(parents=True, exist_ok=True)
        try:
            folio.paginas = _armar_folio_suelto(pdf, destino, caratula, PdfReader, PdfWriter)
        except Exception as e:  # noqa: BLE001 - una respuesta mala no tumba el lote
            folio.aviso = explicar_error(e)
            logger.warning("  %s: %s", factura, folio.aviso)
    return hechos


def _armar_folio_suelto(rta: Path, destino: Path, caratula: bool, PdfReader, PdfWriter) -> int:
    """Índice + respuesta. Devuelve cuántas páginas quedaron."""
    portada = destino.with_suffix(".caratula.tmp.pdf")
    try:
        entradas = [(f"1.{GRUPOS[0].titulo}", 2)]  # la 1 es la carátula misma
        if caratula and escribir_caratula(entradas, portada):
            paginas, _ = unir_pdfs([portada, rta], destino, PdfReader, PdfWriter, METADATOS_FOLIO)
            return paginas
        paginas, _ = unir_pdfs([rta], destino, PdfReader, PdfWriter, METADATOS_FOLIO)
        return paginas
    finally:
        with contextlib.suppress(OSError):
            portada.unlink()


def armar_folios(
    carpeta: Path,
    facturas: set[str] | None = None,
    mapa: dict[str, str] | None = None,
    aplicar: bool = False,
    prefijo: str = "",
    caratula: bool = True,
) -> list[Factura]:
    """Planifica y arma los dos folios. Sin `aplicar`, solo dice qué haría."""
    if aplicar:
        sanar_temporales(carpeta)
    return aplicar_folios(planificar(carpeta, facturas, mapa), aplicar, prefijo, caratula)


# ─── La factura, que vive en otra carpeta (la del XML) ───────────────────────


def indice_facturas(carpeta: Path) -> dict[str, Path]:
    """Número de factura → su PDF dentro de «4.FACTURAS CON XML\\XML».

    Ahí los archivos vienen como `680010079201_HUS311736_FACTURA.pdf`.
    """
    indice: dict[str, Path] = {}
    for r in sorted(carpeta.rglob("*.pdf")):
        numero = factura_del_nombre(r.name)
        if not numero:
            continue
        # En la carpeta del XML, junto a `..._FACTURA.pdf` vive el
        # `..._INFOPOL.pdf` de la póliza. Hoy gana la factura solo porque la F
        # va antes que la I en el alfabeto; si a una le faltara su
        # `_FACTURA.pdf`, el folio se armaría con la póliza y nadie se
        # enteraría. Manda la palabra, no el orden.
        previo = indice.get(numero)
        if previo is None or (not es_factura(previo.name) and es_factura(r.name)):
            indice[numero] = r
    return indice


def es_factura(nombre: str) -> bool:
    limpio = _norm(Path(nombre).stem)
    return any(_norm(p) in limpio for p in GRUPO_FACTURA.palabras)


# La factura que viene con el XML no siempre es solo la factura. En el paquete
# 31068 el `680010079201_HUS######_FACTURA.pdf` trae los cuatro renglones ya
# pegados: la factura con CUFE, el detallado, la representación gráfica de la
# DIAN y la nota crédito. Si el bot le agregara encima el detallado del Excel,
# el folio subiría al ADRES con el detallado DOS VECES. Por eso se mira qué trae
# adentro antes de tocarlo.
# El orden importa: una página de la representación gráfica también dice
# «FACTURA ELECTRONICA DE VENTA», así que esa marca se mira DESPUÉS.
MARCAS_RENGLON: tuple[tuple[str, str], ...] = (
    ("DETALLADO", "DETALLADO FACTURA"),
    ("NOTAS", "NOTA CREDITO"),
    ("DIAN", "REPRESENTACION GRAFICA"),
    ("FACTURA", "FACTURA ELECTRONICA DE VENTA"),
)

# El orden del folio de la factura, tal como lo pidió el área.
ORDEN_FOLIO_FACTURA: tuple[str, ...] = ("FACTURA", "DETALLADO", "DIAN", "NOTAS")

# Cuántas páginas se leen buscando esas marcas. Las traen al principio; leer el
# PDF entero de 324 facturas sobre el share sería lento sin ganar nada.
PAGINAS_A_MIRAR = 25


def partes_de_la_factura(pdf: Path, PdfReader=None) -> dict[str, tuple[int, int]]:
    """Qué renglones trae pegados el PDF de la factura, y en qué páginas.

    `{"FACTURA": (1, 7), "DETALLADO": (8, 9), "DIAN": (10, 18), "NOTAS": (19, 19)}`
    — páginas contadas desde 1. Una página sin marca propia sigue siendo del
    renglón anterior, que es como vienen: la marca va en la primera y las demás
    son continuación.

    Si el PDF no se puede leer, devuelve vacío: se prefiere no afirmar nada a
    adivinar.
    """
    if PdfReader is None:
        PdfReader, _ = _cargar_lector_escritor()
    marcas = [(clave, _norm(marca)) for clave, marca in MARCAS_RENGLON]
    rangos: dict[str, tuple[int, int]] = {}
    actual: str | None = None
    try:
        for numero, pagina in enumerate(PdfReader(str(pdf)).pages, start=1):
            limpio = _norm(pagina.extract_text() or "")
            for clave, marca in marcas:
                if marca in limpio:
                    actual = clave
                    break
            if actual is None:
                continue  # tapas o páginas sueltas antes del primer renglón
            inicio = rangos.get(actual, (numero, numero))[0]
            rangos[actual] = (inicio, numero)
    except Exception as e:  # noqa: BLE001 - un PDF ilegible no tumba el lote
        logger.debug("No pude mirar dentro de %s: %s", pdf.name, e)
        return {}
    return rangos


def renglones_que_trae(pdf: Path, PdfReader=None) -> set[str]:
    """Qué OTROS renglones vienen pegados dentro del PDF de la factura.

    La factura misma no cuenta: la pregunta es qué trae ADEMÁS, para no
    agregárselo encima.
    """
    return set(partes_de_la_factura(pdf, PdfReader)) - {"FACTURA"}


ESTADO_COPIADA = "COPIADA"
ESTADO_SE_COPIARIA = "SE COPIARIA"
ESTADO_YA_ESTABA = "YA ESTABA"
ESTADO_SIN_FACTURA = "NO ESTA LA FACTURA"
ESTADO_SIN_DETALLADO = "NO ESTA EL DETALLADO"
ESTADO_SIN_RESPUESTA = "NO ESTA LA RESPUESTA"
ESTADO_SIN_NOTA = "NO ESTA LA NOTA CREDITO"
ESTADO_YA_LO_TRAE = "LA FACTURA YA LO TRAE ADENTRO"
ESTADO_ES_FOLIO = "ES UN FOLIO, NO LA FACTURA ORIGINAL"


@dataclass
class Copia:
    """La factura que se trae de la carpeta del XML a la carpeta de la factura."""

    factura: str
    origen: Path | None
    destino: Path | None
    estado: str


def copiar_facturas(
    plan: list[Factura], indice: dict[str, Path], aplicar: bool = False
) -> list[Copia]:
    """Trae a cada carpeta el PDF de su factura. No pisa lo que ya esté.

    Sin `aplicar` no copia nada, pero **sí deja la factura anotada en el plan**:
    así la simulación muestra el folio como va a quedar de verdad, y no uno
    incompleto que asustaría al auditor.
    """
    copias: list[Copia] = []
    for fac in plan:
        if any(s.grupo.clave == "FACTURA" for s in fac.soportes_factura):
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_ESTABA))
            continue
        origen = indice.get(fac.factura)
        if origen is None:
            copias.append(Copia(fac.factura, None, None, ESTADO_SIN_FACTURA))
            continue
        # El folio de la factura se llama IGUAL que la factura del XML
        # (`<NIT>_<FACTURA>_FACTURA.pdf`). Cuando el área deja los folios
        # armados en la misma carpeta del XML —que es como los entrega al
        # ADRES—, el folio pisa a la factura original y el bot, en la corrida
        # siguiente, se llevaría el folio creyendo que es la factura: quedaría
        # un folio DENTRO de otro, con la carátula vieja en la mitad. La firma
        # que el bot le deja adentro a lo suyo es la que lo distingue; el
        # nombre no distingue nada.
        if es_folio_nuestro(origen):
            aviso = (
                f"«{origen.name}» de la carpeta del XML es un folio que armó este bot, "
                "no la factura original. Apunte «--carpeta-facturas» a la carpeta donde "
                "estén las facturas originales."
            )
            logger.warning("  %s: %s", fac.factura, aviso)
            fac.omitidos.append(aviso)
            copias.append(Copia(fac.factura, origen, None, ESTADO_ES_FOLIO))
            continue
        destino = fac.carpeta / origen.name
        if destino.exists():
            # Ahí ya hay algo. No se pisa: puede ser un soporte de verdad.
            copias.append(Copia(fac.factura, origen, destino, ESTADO_NO_PISA))
            continue
        if aplicar:
            try:
                shutil.copy2(origen, destino)
            except OSError as e:
                # Un archivo bloqueado o el share caído: esa factura se salta,
                # las otras 323 siguen.
                logger.warning("  %s: no pude copiar la factura (%s)", fac.factura, e)
                fac.omitidos.append(f"no pude copiar la factura: {e}")
                copias.append(Copia(fac.factura, origen, destino, ESTADO_ERROR))
                continue
        _sumar_al_folio(fac, destino, GRUPO_FACTURA)
        # La factura viene nombrada con el NIT: si la carpeta no lo traía, el
        # folio ya puede llevarlo.
        if not fac.prefijo and (nit := prefijo_del_nombre(origen.stem, fac.factura)):
            fac.prefijo = nit
            fac.destino_epicris = fac.carpeta / nombre_folio(nit, fac.factura, SUFIJO_EPICRIS)
            fac.destino_factura = fac.carpeta / nombre_folio(nit, fac.factura, SUFIJO_FACTURA)
        copias.append(
            Copia(fac.factura, origen, destino, ESTADO_COPIADA if aplicar else ESTADO_SE_COPIARIA)
        )
    return copias


def copiar_detallados(
    plan: list[Factura], indice: dict[str, Path], aplicar: bool = False
) -> list[Copia]:
    """Trae a cada carpeta el detallado de su factura, como con el PDF del XML.

    El detallado es el renglón 2 del folio de la FACTURA, pero no vive en la
    carpeta del gestor: sale aparte, de `descontar_aceptado_detallado.py`, ya
    sin la plata que el hospital aceptó. Antes había que copiarlo a mano a las
    setenta y seis carpetas antes de armar los folios.

    Se llama después de `revisar_facturas()` a propósito: si el PDF de la
    factura ya trae el detallado pegado adentro, no se le agrega otro —el folio
    subiría al ADRES con el detallado dos veces—.

    El PDF se copia **con la palabra DETALLADO en el nombre**. Los detallados
    salen llamándose solo `HUS405985.pdf`, y con ese nombre el bot no sabría
    que son el detallado: se irían a OTROS del folio clínico.

    Las mismas dos reglas de la factura: no se pisa nada de lo que ya esté en la
    carpeta, y un archivo bloqueado o el share caído se salta esa factura sin
    tumbar las demás.
    """
    copias: list[Copia] = []
    for fac in plan:
        if any(s.grupo.clave == "DETALLADO" for s in fac.soportes_factura) or fac.detallados:
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_ESTABA))
            continue
        if "DETALLADO" in fac.trae_la_factura:
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_LO_TRAE))
            continue
        origen = indice.get(fac.factura)
        if origen is None:
            copias.append(Copia(fac.factura, None, None, ESTADO_SIN_DETALLADO))
            continue
        es_pdf = origen.suffix.lower() == ".pdf"
        destino = fac.carpeta / (nombre_detallado_pdf(origen).name if es_pdf else origen.name)
        if destino.exists():
            copias.append(Copia(fac.factura, origen, destino, ESTADO_NO_PISA))
            continue
        if aplicar:
            try:
                shutil.copy2(origen, destino)
            except OSError as e:
                logger.warning("  %s: no pude copiar el detallado (%s)", fac.factura, e)
                fac.omitidos.append(f"no pude copiar el detallado: {e}")
                copias.append(Copia(fac.factura, origen, destino, ESTADO_ERROR))
                continue
        if es_pdf:
            _sumar_al_folio(fac, destino, GRUPO_DETALLADO)
        else:
            # En Excel no entra al folio: queda anotado para --convertir-detallado.
            fac.detallados.append(destino)
            fac.detallados_sin_pdf.append(destino)
        copias.append(
            Copia(fac.factura, origen, destino, ESTADO_COPIADA if aplicar else ESTADO_SE_COPIARIA)
        )
    return copias


def copiar_notas(
    plan: list[Factura], indice: dict[str, Path], aplicar: bool = False
) -> list[Copia]:
    """Trae a cada carpeta su NOTA CRÉDITO, el renglón 4 del folio de la factura.

    Es el último de los cuatro documentos que no viven en la carpeta del gestor.
    Las notas salen de su propia carpeta del paquete, con el número por todo
    nombre, y por eso se copian **con la palabra NOTA CREDITO**: si no, el bot
    no sabría qué son y se irían a OTROS del folio clínico.

    Se llama después de `revisar_facturas()`: si el PDF de la factura ya trae la
    nota pegada adentro —pasó en el 31068—, no se le agrega otra.

    Mismos candados que las otras tres: no se pisa nada de lo que ya esté en la
    carpeta, y un archivo bloqueado o el share caído salta esa factura sin
    tumbar las demás.
    """
    copias: list[Copia] = []
    for fac in plan:
        if any(s.grupo.clave == "NOTAS" for s in fac.soportes_factura):
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_ESTABA))
            continue
        if "NOTAS" in fac.trae_la_factura:
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_LO_TRAE))
            continue
        origen = indice.get(fac.factura)
        if origen is None:
            copias.append(Copia(fac.factura, None, None, ESTADO_SIN_NOTA))
            continue
        destino = fac.carpeta / nombre_nota_pdf(origen).name
        if destino.exists():
            copias.append(Copia(fac.factura, origen, destino, ESTADO_NO_PISA))
            continue
        if aplicar:
            try:
                shutil.copy2(origen, destino)
            except OSError as e:
                logger.warning("  %s: no pude copiar la nota crédito (%s)", fac.factura, e)
                fac.omitidos.append(f"no pude copiar la nota crédito: {e}")
                copias.append(Copia(fac.factura, origen, destino, ESTADO_ERROR))
                continue
        _sumar_al_folio(fac, destino, GRUPO_NOTAS)
        copias.append(
            Copia(fac.factura, origen, destino, ESTADO_COPIADA if aplicar else ESTADO_SE_COPIARIA)
        )
    return copias


def revisar_facturas(plan: list[Factura], indice: dict[str, Path] | None = None) -> None:
    """Mira dentro del PDF de cada factura qué renglones ya trae pegados.

    Hace falta porque en el paquete 31068 el `..._FACTURA.pdf` que viene con el
    XML **ya es el folio completo**: factura + detallado + representación
    gráfica DIAN + nota crédito. Sin esta revisión el bot le pegaría encima el
    detallado del Excel y el folio subiría con el detallado dos veces.
    """
    PdfReader, _ = _cargar_lector_escritor()
    for fac in plan:
        soporte = next((s for s in fac.soportes_factura if s.grupo.clave == "FACTURA"), None)
        origen: Path | None = None
        if soporte is not None and soporte.ruta.exists():
            origen = soporte.ruta
        elif indice is not None:
            origen = indice.get(fac.factura)
        if origen is not None and origen.exists():
            fac.trae_la_factura = renglones_que_trae(origen, PdfReader)


def _sumar_al_folio(fac: Factura, ruta: Path, grupo: Grupo) -> None:
    """Mete un archivo en el folio de la factura, en el renglón que le toca."""
    fac.soportes_factura.append(Soporte(ruta=ruta, grupo=grupo))
    fac.soportes_factura.sort(key=lambda s: (s.grupo.orden, clave_orden(s.ruta.name)))
    fac.estado_factura = ESTADO_SIMULADO


def _sumar_al_clinico(fac: Factura, ruta: Path, grupo: Grupo) -> None:
    """Lo mismo, pero en el folio clínico."""
    fac.soportes.append(Soporte(ruta=ruta, grupo=grupo))
    fac.soportes.sort(key=lambda s: (s.grupo.orden, clave_orden(s.ruta.name)))
    fac.estado = ESTADO_SIMULADO


def copiar_respuestas(
    plan: list[Factura], indice: dict[str, Path], aplicar: bool = False
) -> list[Copia]:
    """Trae a cada carpeta su RESPUESTA A GLOSA, el renglón 1 del folio clínico.

    Es el documento más importante del folio —lo que el hospital le contesta a
    la ADRES— y es el único que había que copiar a mano a las setenta y seis
    carpetas: la factura ya la traía `--carpeta-facturas` y el detallado
    `--detallados`. Sale de `respuestas_adres_por_factura.py` como
    `RTA_ADRES_<FACTURA>.pdf`.

    Lo enseñó el 31078: el auditor corrió el bot antes de copiarlas y las 25
    carpetas de CAROLINA salieron con el aviso «falta RESPUESTA A GLOSA».

    Mismas dos reglas que las otras: no se pisa nada de lo que ya esté en la
    carpeta, y un archivo bloqueado o el share caído se salta esa factura sin
    tumbar las demás.
    """
    copias: list[Copia] = []
    for fac in plan:
        if any(s.grupo.clave == "RESPUESTA" for s in fac.soportes):
            copias.append(Copia(fac.factura, None, None, ESTADO_YA_ESTABA))
            continue
        origen = indice.get(fac.factura)
        if origen is None:
            copias.append(Copia(fac.factura, None, None, ESTADO_SIN_RESPUESTA))
            continue
        destino = fac.carpeta / origen.name
        if destino.exists():
            copias.append(Copia(fac.factura, origen, destino, ESTADO_NO_PISA))
            continue
        if aplicar:
            try:
                shutil.copy2(origen, destino)
            except OSError as e:
                logger.warning("  %s: no pude copiar la respuesta (%s)", fac.factura, e)
                fac.omitidos.append(f"no pude copiar la respuesta a glosa: {e}")
                copias.append(Copia(fac.factura, origen, destino, ESTADO_ERROR))
                continue
        _sumar_al_clinico(fac, destino, GRUPO_RESPUESTA)
        copias.append(
            Copia(fac.factura, origen, destino, ESTADO_COPIADA if aplicar else ESTADO_SE_COPIARIA)
        )
    return copias


# ─── El detallado, que sale en Excel y al folio solo entran PDF ──────────────


ESTADO_SE_PASARIA = "SE PASARIA A PDF"


def nombre_nota_pdf(origen: Path) -> Path:
    """La nota crédito con un nombre que el bot vuelva a reconocer.

    En el servidor vienen con el número por todo nombre (`HUS406456.pdf`), y con
    ese nombre el bot no sabe qué son: se van a OTROS del folio **clínico**, o
    sea pegadas al final de la epicrisis en vez de ser el renglón 4 del folio de
    la factura. Con la palabra puesta se reconocen siempre.
    """
    if es_nota_credito(origen.name):
        return origen
    return origen.with_name(f"{origen.stem} NOTA CREDITO.pdf")


def es_nota_credito(nombre: str) -> bool:
    limpio = _norm(Path(nombre).stem)
    return any(_norm(p) in limpio for p in GRUPO_NOTAS.palabras)


def nombre_detallado_pdf(origen: Path) -> Path:
    """El detallado pasado a PDF, con un nombre que el bot vuelva a reconocer.

    `dividir_detallado_por_factura.py` los deja con el número por todo nombre
    (`HUS352904.xlsx`). Convertido a `HUS352904.pdf` a secas ya no se sabe que
    es el detallado —podría ser cualquier cosa, hasta una nota crédito del
    CRRP— y en la corrida siguiente se iba a OTROS del folio CLÍNICO. Con la
    palabra puesta se reconoce siempre.
    """
    candidato = origen.with_suffix(".pdf")
    if es_detallado(candidato.name):
        return candidato
    return origen.with_name(f"{origen.stem} DETALLADO.pdf")


def convertir_detallados(plan: list[Factura], aplicar: bool = False) -> list[tuple[str, Path, str]]:
    """Pasa a PDF el detallado que todavía está en Excel (renglón 2 del folio).

    Usa el mismo motor del bot de conversión masiva: el Excel del equipo si
    está, y si no LibreOffice. Si no hay ninguno de los dos, no revienta: lo
    deja anotado para que el auditor lo convierta y vuelva a correr.
    """
    # Si la propia factura ya trae el detallado pegado adentro, no se le agrega
    # otro encima: el folio quedaría con el detallado dos veces.
    pendientes = [
        (fac, d)
        for fac in plan
        for d in fac.detallados_sin_pdf
        if "DETALLADO" not in fac.trae_la_factura
    ]
    if not pendientes:
        return []
    if not aplicar:
        # Igual que con la factura: la simulación muestra el folio como va a
        # quedar, con el detallado ya adentro.
        for fac, d in pendientes:
            _sumar_al_folio(fac, d.with_suffix(".pdf"), GRUPO_DETALLADO)
        return [(fac.factura, d, ESTADO_SE_PASARIA) for fac, d in pendientes]

    import excel_a_pdf

    try:
        motor, binario = excel_a_pdf.elegir_motor("auto", None)
    except SystemExit as e:  # sin Excel ni LibreOffice en el equipo
        return [(fac.factura, d, f"{ESTADO_ERROR}: {e}") for fac, d in pendientes]

    convs = [
        excel_a_pdf.Conversion(origen=d, destino=nombre_detallado_pdf(d)) for _, d in pendientes
    ]
    if motor == "excel":
        excel_a_pdf.convertir_con_excel(convs)
    else:
        excel_a_pdf.convertir_con_libreoffice(convs, str(binario))

    hechos: list[tuple[str, Path, str]] = []
    for (fac, origen), conv in zip(pendientes, convs):
        if conv.estado == "OK":
            _sumar_al_folio(fac, conv.destino, GRUPO_DETALLADO)
            fac.detallados.append(conv.destino)
            fac.detallados_sin_pdf = [d for d in fac.detallados_sin_pdf if d != origen]
            hechos.append((fac.factura, origen, "PASADO A PDF"))
        else:
            hechos.append((fac.factura, origen, f"{ESTADO_ERROR}: {conv.detalle}"))
    return hechos


# ─── Reporte ─────────────────────────────────────────────────────────────────

COLUMNAS_REPORTE = (
    "FACTURA",
    "ORDEN",
    "GRUPO",
    "ARCHIVO",
    "RECONOCIDO",
    "CARPETA",
    "ESTADO",
    "OBSERVACION",
    "FOLIO",
    "LLEGO COMO",
)


def escribir_reporte(ruta: Path, plan: list[Factura]) -> None:
    """Un renglón por soporte: en qué folio y en qué orden va."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(COLUMNAS_REPORTE)
        for fac in plan:
            for n, s in zip(numeros_de_renglon(fac.soportes), fac.soportes):
                w.writerow(
                    [
                        fac.factura,
                        n,
                        s.grupo.titulo,
                        s.ruta.name,
                        "SI" if s.reconocido else "NO - revisar",
                        str(s.ruta.parent),
                        fac.estado,
                        "",
                        FOLIO_EPICRIS,
                        s.como_llego,
                    ]
                )
            for n, s in zip(numeros_de_renglon(fac.soportes_factura), fac.soportes_factura):
                w.writerow(
                    [
                        fac.factura,
                        n,
                        s.grupo.titulo,
                        s.ruta.name,
                        "SI" if s.reconocido else "NO - revisar",
                        str(s.ruta.parent),
                        fac.estado_factura,
                        "",
                        FOLIO_FACTURA,
                        s.como_llego,
                    ]
                )
            for colgado in fac.temporales_colgados:
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "",
                        colgado.name,
                        "NO - revisar",
                        str(colgado.parent),
                        "",
                        "quedó a medio renombrar por una corrida caída: con --aplicar "
                        "se le devuelve su nombre",
                        "",
                    ]
                )
            for otro in fac.no_son_pdf:
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "",
                        otro.name,
                        "NO - revisar",
                        str(otro.parent),
                        "",
                        "no es un PDF: no entra al folio. Si es un soporte, pásela a PDF",
                        "",
                    ]
                )
            for det in fac.detallados_sin_pdf:
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "DETALLADO",
                        det.name,
                        "SI",
                        str(det.parent),
                        fac.estado_factura,
                        "está en Excel: hay que pasarlo a PDF para que entre al folio",
                        FOLIO_FACTURA,
                    ]
                )
            if not fac.soportes:
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "",
                        "",
                        "",
                        str(fac.carpeta),
                        fac.estado,
                        "no hay PDF que unir",
                        FOLIO_EPICRIS,
                    ]
                )
            for falta in fac.faltantes():
                w.writerow(
                    [
                        fac.factura,
                        "",
                        falta,
                        "",
                        "NO",
                        str(fac.carpeta),
                        fac.estado,
                        "FALTA este soporte",
                        FOLIO_EPICRIS,
                    ]
                )
            for falta in fac.faltantes_factura():
                w.writerow(
                    [
                        fac.factura,
                        "",
                        falta,
                        "",
                        "NO",
                        str(fac.carpeta),
                        fac.estado_factura,
                        "FALTA este soporte",
                        FOLIO_FACTURA,
                    ]
                )
            if fac.notas_pendientes():
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "NOTAS CREDITO",
                        "",
                        "",
                        str(fac.carpeta),
                        fac.estado_factura,
                        "PENDIENTE: las notas crédito de los valores aceptados aún no existen",
                        FOLIO_FACTURA,
                    ]
                )
            for previo in fac.folios_previos:
                w.writerow(
                    [
                        fac.factura,
                        "",
                        "",
                        previo.name,
                        "SI",
                        str(previo.parent),
                        "",
                        "es el folio de una corrida anterior: se vuelve a armar",
                        "",
                    ]
                )
            for om in fac.omitidos:
                w.writerow([fac.factura, "", "", "", "", str(fac.carpeta), ESTADO_ERROR, om, ""])


# ─── Lista de facturas a trabajar ────────────────────────────────────────────


def leer_facturas(ruta: Path) -> set[str]:
    """Los números de factura de un Excel de una sola columna (o la que los traiga)."""
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        numeros: set[str] = set()
        for hoja in wb.worksheets:
            for fila in hoja.iter_rows(values_only=True):
                for celda in fila or ():
                    texto = str(celda or "").strip()
                    if re.fullmatch(r"HUS\s*0*\d+", texto, re.IGNORECASE):
                        numeros.add(_norm(f"HUS{re.sub(r'[^0-9]', '', texto).lstrip('0')}"))
        return numeros
    finally:
        wb.close()


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _cargar_mapa(ruta: Path | None) -> dict[str, str]:
    if ruta is None:
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.error("No pude leer el mapa de nombres %s: %s", ruta, e)
        raise SystemExit(2) from None
    if not isinstance(datos, dict):
        logger.error('El mapa debe ser un objeto JSON {"ANGIOTAC": "AYUDAS", ...}')
        raise SystemExit(2)
    return {str(k): str(v) for k, v in datos.items()}


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Une los soportes de cada factura en un solo PDF, en el orden del ADRES.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--carpeta",
        type=Path,
        help="Carpeta del gestor (CAROLINA, CLAUDIA, OSCAR…). No hace falta con "
        "--solo-facturas, que trabaja con --carpeta-facturas.",
    )
    p.add_argument(
        "--facturas",
        type=Path,
        help="Excel con las facturas a trabajar. Sin esto, todas las carpetas.",
    )
    p.add_argument(
        "--mapa-nombres", type=Path, help='JSON para agregar palabras: {"ANGIOTAC": "AYUDAS"}.'
    )
    p.add_argument(
        "--renombrar",
        action="store_true",
        help="Solo dejar cada soporte con su nombre numerado dentro del folio: "
        "«1 RESPUESTA A GLOSA.pdf», «2 HISTORIA CLINICA.pdf»…",
    )
    p.add_argument(
        "--folio",
        action="store_true",
        help="El trabajo completo: numera los soportes y arma los DOS folios de cada "
        "factura, «<NIT>_<FACTURA>_EPICRIS.pdf» y «<NIT>_<FACTURA>_FACTURA.pdf».",
    )
    p.add_argument(
        "--carpeta-facturas",
        type=Path,
        help="Carpeta «4.FACTURAS CON XML\\XML», de donde se trae el PDF de cada factura.",
    )
    p.add_argument(
        "--prefijo",
        default="",
        help="NIT con que se nombran los folios (680010079201), por si los archivos "
        "de una carpeta no lo traen. Sin esto se usa el que traigan los archivos.",
    )
    p.add_argument(
        "--solo-respuestas",
        action="store_true",
        help="Para las facturas SIN carpeta de soportes: toma cada respuesta de "
        "«--carpeta», le pone el índice y la deja en «--salida» como "
        "«<NIT>_<FACTURA>_EPICRIS.pdf», suelta, sin crear carpetas.",
    )
    p.add_argument(
        "--traer-xml",
        action="store_true",
        help="Copia a «--carpeta» el XML de cada factura que ya tiene folio ahí. "
        "El XML se toma de «--carpeta-facturas» y se COPIA, no se mueve.",
    )
    p.add_argument(
        "--sacar-folios",
        action="store_true",
        help="Saca los dos folios de cada subcarpeta de «--carpeta» y los deja "
        "SUELTOS ahí mismo. La carpeta que queda vacía se borra; si adentro "
        "sobró algo, se conserva y se avisa.",
    )
    p.add_argument(
        "--dejar-solo-folios",
        action="store_true",
        help="En cada carpeta de «--carpeta» deja solo «..._EPICRIS.pdf» y "
        "«..._FACTURA.pdf». Lo demás NO se borra: se aparta a una carpeta "
        "«_APARTADOS_REVISAR_Y_BORRAR» para que usted la revise.",
    )
    p.add_argument(
        "--solo-facturas",
        action="store_true",
        help="Como --solo-respuestas pero para el folio de la FACTURA: toma el PDF "
        "de «--carpeta-facturas», le intercala el detallado de «--detallados» y deja "
        "«<NIT>_<FACTURA>_FACTURA.pdf» suelto en «--salida».",
    )
    p.add_argument(
        "--notas",
        type=Path,
        help="Carpeta con las notas crédito (HUS######.pdf). El bot las trae a cada carpeta.",
    )
    p.add_argument(
        "--respuestas",
        type=Path,
        help="Carpeta con los RTA_ADRES_<FACTURA>.pdf. El bot los trae a cada carpeta.",
    )
    p.add_argument(
        "--detallados",
        type=Path,
        help="Carpeta con los detallados por factura (HUS403233.xlsx o su PDF).",
    )
    p.add_argument("--salida", type=Path, help="Carpeta donde dejar los folios sueltos.")
    p.add_argument(
        "--lista",
        type=Path,
        help="Archivo .txt con las facturas a trabajar, una por línea.",
    )
    p.add_argument(
        "--sin-caratula",
        action="store_true",
        help="No poner la página de índice al principio de cada folio.",
    )
    p.add_argument(
        "--convertir-detallado",
        action="store_true",
        help="Pasar a PDF el detallado que esté en Excel, para que entre al folio de la factura.",
    )
    p.add_argument(
        "--aplicar", action="store_true", help="Hacerlo de verdad. Sin esto solo muestra qué haría."
    )
    p.add_argument("--reporte-csv", type=Path, help="Listado de qué archivo quedó en qué grupo.")
    p.add_argument("--log", type=Path, help="Guarda además el log en un archivo.")
    return p


def _mostrar_folio(titulo: str, destino: Path | None, soportes: list[Soporte]) -> None:
    """Un folio en pantalla: el nombre que queda y qué entra adentro, en orden."""
    if not soportes:
        logger.info("     %s: no hay nada todavía", titulo)
        return
    logger.info("     %s → %s", titulo, (destino or Path()).name)
    for nombre, s in zip(nombres_en_orden(soportes), soportes):
        marca = "" if s.reconocido else "   <-- no reconocido, va en OTROS"
        logger.info("        %-34s (era %s)%s", nombre, s.ruta.name, marca)


def _resumen_folios(
    plan: list[Factura],
    copias: list[Copia],
    conversiones: list[tuple[str, Path, str]],
    aplicar: bool,
    copias_detallado: list[Copia] | None = None,
    copias_respuesta: list[Copia] | None = None,
    copias_nota: list[Copia] | None = None,
) -> None:
    """Lo que quedó (o quedaría) en cada carpeta: los dos folios de la factura."""
    verbo = "Se armaron" if aplicar else "Se armarían"
    con_algo = [f for f in plan if f.soportes or f.soportes_factura]
    logger.info("\n%s los folios de %d factura(s).", verbo, len(con_algo))
    if aplicar:
        logger.info(
            "Páginas escritas: %d en los EPICRIS y %d en las FACTURAS.",
            sum(f.paginas for f in plan),
            sum(f.paginas_factura for f in plan),
        )

    for fac in con_algo[:3]:
        logger.info("\n  %s\\", fac.carpeta.name)
        _mostrar_folio("FOLIO CLINICO", fac.destino_epicris, fac.soportes)
        _mostrar_folio("FOLIO FACTURA", fac.destino_factura, fac.soportes_factura)
    if len(con_algo) > 3:
        logger.info(
            "\n  … y %d factura(s) más (el detalle completo va en el reporte CSV).",
            len(con_algo) - 3,
        )

    if copias:
        cuenta: dict[str, int] = {}
        for c in copias:
            cuenta[c.estado] = cuenta.get(c.estado, 0) + 1
        logger.info(
            "\nFactura traída de la carpeta del XML: %s",
            ", ".join(f"{n} {estado}" for estado, n in sorted(cuenta.items())),
        )
        sin_factura = [c.factura for c in copias if c.estado == ESTADO_SIN_FACTURA]
        if sin_factura:
            logger.info(
                "   Sin PDF de factura (%d): %s", len(sin_factura), ", ".join(sin_factura[:12])
            )
        son_folio = [c.factura for c in copias if c.estado == ESTADO_ES_FOLIO]
        if son_folio:
            logger.warning(
                "   OJO (%d): en la carpeta del XML hay un FOLIO armado, no la factura "
                "original: %s",
                len(son_folio),
                ", ".join(son_folio[:12]),
            )
            logger.warning(
                "   No se armó el folio de esas facturas: habría quedado un folio dentro "
                "de otro. Apunte «--carpeta-facturas» a las facturas originales."
            )

    if copias_respuesta:
        cuenta = {}
        for c in copias_respuesta:
            cuenta[c.estado] = cuenta.get(c.estado, 0) + 1
        logger.info(
            "\nRespuesta a glosa traída de su carpeta: %s",
            ", ".join(f"{n} {estado}" for estado, n in sorted(cuenta.items())),
        )
        sin_rta = [c.factura for c in copias_respuesta if c.estado == ESTADO_SIN_RESPUESTA]
        if sin_rta:
            logger.info("   Sin respuesta a glosa (%d): %s", len(sin_rta), ", ".join(sin_rta[:12]))

    if copias_detallado:
        cuenta = {}
        for c in copias_detallado:
            cuenta[c.estado] = cuenta.get(c.estado, 0) + 1
        logger.info(
            "\nDetallado traído de su carpeta: %s",
            ", ".join(f"{n} {estado}" for estado, n in sorted(cuenta.items())),
        )
        sin_det = [c.factura for c in copias_detallado if c.estado == ESTADO_SIN_DETALLADO]
        if sin_det:
            logger.info("   Sin detallado (%d): %s", len(sin_det), ", ".join(sin_det[:12]))

    if copias_nota:
        cuenta = {}
        for c in copias_nota:
            cuenta[c.estado] = cuenta.get(c.estado, 0) + 1
        logger.info(
            "\nNota crédito traída de su carpeta: %s",
            ", ".join(f"{n} {estado}" for estado, n in sorted(cuenta.items())),
        )
        sin_nc = [c.factura for c in copias_nota if c.estado == ESTADO_SIN_NOTA]
        if sin_nc:
            logger.info("   Sin nota crédito (%d): %s", len(sin_nc), ", ".join(sin_nc[:12]))

    if conversiones:
        logger.info("\nDetallados que estaban en Excel (%d):", len(conversiones))
        for factura, origen, estado in conversiones[:10]:
            logger.info("   %s: %s — %s", factura, origen.name, estado)
        if len(conversiones) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(conversiones) - 10)

    faltan_factura = [(f, f.faltantes_factura()) for f in plan if f.faltantes_factura()]
    if faltan_factura:
        logger.info(
            "\nAl folio de la FACTURA le falta un renglón en %d factura(s):", len(faltan_factura)
        )
        for fac, cuales in faltan_factura[:10]:
            logger.info("   %s: falta %s", fac.factura, ", ".join(cuales))
        if len(faltan_factura) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(faltan_factura) - 10)

    pendientes = [f for f in plan if f.notas_pendientes()]
    if pendientes:
        logger.info(
            "\nNOTAS CRÉDITO: pendientes en %d factura(s). No es un error — todavía no las "
            "han sacado. Cuando lleguen, se vuelve a correr el bot y entran solas de cuartas.",
            len(pendientes),
        )

    completas = [f for f in plan if f.trae_la_factura]
    if completas:
        cuenta: dict[str, int] = {}
        for f in completas:
            for clave in f.trae_la_factura:
                cuenta[clave] = cuenta.get(clave, 0) + 1
        logger.info(
            "\nLa factura ya trae renglones pegados adentro en %d factura(s): %s.",
            len(completas),
            ", ".join(f"{n} con {clave}" for clave, n in sorted(cuenta.items())),
        )
        logger.info("   No se les agrega otro encima: el folio quedaría con el renglón dos veces.")

    no_pdf = [(f, p) for f in plan for p in f.no_son_pdf]
    if no_pdf:
        logger.info(
            "\nArchivos que NO son PDF (%d) y por eso no entran al folio. Si alguno es un "
            "soporte, páselo a PDF y vuelva a correr:",
            len(no_pdf),
        )
        for fac, p in no_pdf[:10]:
            logger.info("   %s: %s", fac.factura, p.name)
        if len(no_pdf) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(no_pdf) - 10)

    # Un soporte que no se pudo leer se omite y el folio SÍ se arma. Eso no
    # puede pasar en silencio: al ADRES subiría un folio al que le falta una
    # hoja y en pantalla decía «armado» sin más.
    caidos = [(f, om) for f in plan for om in f.omitidos]
    if caidos:
        logger.info(
            "\nOJO, %d soporte(s) NO entraron al folio de su factura. El folio se armó "
            "SIN ellos: revíselos antes de subir nada.",
            len(caidos),
        )
        for fac, om in caidos[:10]:
            logger.info("   %s: %s", fac.factura, om)
        if len(caidos) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(caidos) - 10)

    no_pisados = [f for f in plan if ESTADO_NO_PISA in (f.estado, f.estado_factura)]
    if no_pisados:
        logger.info(
            "\nOJO, en %d factura(s) NO se armó el folio: en esa ruta ya hay un archivo que "
            "no escribió este bot y podría ser un soporte de verdad. No se pisó nada. Si es "
            "un soporte, renómbrelo con su número; si es un folio viejo, bórrelo:",
            len(no_pisados),
        )
        for fac in no_pisados[:10]:
            logger.info("   %s", fac.factura)
        if len(no_pisados) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(no_pisados) - 10)

    sin_nit = [f.factura for f in plan if not f.prefijo and (f.soportes or f.soportes_factura)]
    if sin_nit:
        logger.info(
            "\nSin el NIT en el nombre (%d): el folio queda como «HUS######_EPICRIS.pdf». "
            "Si hace falta el NIT, agregue --prefijo 680010079201. Facturas: %s",
            len(sin_nit),
            ", ".join(sin_nit[:12]),
        )


def _informe_sueltos(
    hechos: list[FolioSuelto], aplicar: bool, pedidas: set[str] | None, que: str = "de respuesta"
) -> int:
    """Lo que el auditor lee en pantalla al terminar."""
    armados = [f for f in hechos if f.paginas]
    con_aviso = [f for f in hechos if f.aviso]
    verbo = "Se armaron" if aplicar else "Se armarían"
    logger.info("\n%s %d folio(s) %s.", verbo, len(armados) if aplicar else len(hechos), que)
    if armados:
        logger.info("Páginas escritas: %d", sum(f.paginas for f in armados))
    for f in hechos[:3]:
        logger.info("   %s → %s", f.factura or "(sin factura)", (f.destino or Path()).name)
    if len(hechos) > 3:
        logger.info("   … y %d más.", len(hechos) - 3)

    if pedidas:
        faltan = sorted(pedidas - {f.factura for f in hechos})
        if faltan:
            logger.info(
                "\nOJO, %d factura(s) de la lista NO tienen respuesta en la carpeta:", len(faltan)
            )
            for factura in faltan[:10]:
                logger.info("   %s", factura)
            if len(faltan) > 10:
                logger.info("   … y %d más.", len(faltan) - 10)

    if con_aviso:
        logger.info("\nCon novedad (%d):", len(con_aviso))
        for f in con_aviso[:10]:
            logger.info("   %s: %s", f.factura or f.origen.name, f.aviso)
        if len(con_aviso) > 10:
            logger.info("   … y %d más.", len(con_aviso) - 10)
    if not aplicar:
        logger.info("\nEsto fue una simulación. Agregue --aplicar para hacerlo de verdad.")
    return 0


def _leer_lista(args) -> set[str] | None | bool:
    """Las facturas de --lista, o None si no se pidió. False si el archivo no está."""
    if args.lista is None:
        return None
    if not args.lista.is_file():
        logger.error("No existe la lista: %s", args.lista)
        return False
    lista = leer_lista_facturas(args.lista)
    logger.info("Lista de trabajo: %d facturas", len(lista))
    return lista


def _informe_limpieza(hechas: list[Limpieza], aplicar: bool) -> int:
    """Lo que el auditor lee al terminar la limpieza."""
    tocadas = [h for h in hechas if h.apartados]
    con_aviso = [h for h in hechas if h.aviso]
    verbo = "Se apartaron" if aplicar else "Se apartarían"
    logger.info(
        "\n%s %d archivo(s) de %d carpeta(s), de %d revisadas.",
        verbo,
        sum(h.apartados for h in hechas),
        len(tocadas),
        len(hechas),
    )
    for h in tocadas[:5]:
        logger.info("   %s: %d archivo(s)", h.factura or h.carpeta.name, h.apartados)
    if len(tocadas) > 5:
        logger.info("   … y %d carpeta(s) más.", len(tocadas) - 5)
    if con_aviso:
        logger.info("\nSin tocar (%d):", len(con_aviso))
        for h in con_aviso[:10]:
            logger.info("   %s: %s", h.factura or h.carpeta.name, h.aviso)
        if len(con_aviso) > 10:
            logger.info("   … y %d más.", len(con_aviso) - 10)
    if aplicar:
        logger.info(
            "\nNada se borró: lo apartado quedó en «%s». Revíselo y bórrelo usted.",
            CARPETA_APARTADOS,
        )
    else:
        logger.info("\nEsto fue una simulación. Agregue --aplicar para hacerlo de verdad.")
    return 0


def _informe_salida(hechas: list[Salida], aplicar: bool) -> int:
    """Lo que el auditor lee al terminar de sacar los folios."""
    con_aviso = [h for h in hechas if h.aviso]
    verbo = "Se sacaron" if aplicar else "Se sacarían"
    logger.info(
        "\n%s %d folio(s) de %d carpeta(s).", verbo, sum(h.sacados for h in hechas), len(hechas)
    )
    if aplicar:
        vacias = sum(1 for h in hechas if not h.carpeta.exists())
        logger.info("Carpetas que quedaron vacías y se borraron: %d", vacias)
    if con_aviso:
        logger.info("\nCon novedad (%d):", len(con_aviso))
        for h in con_aviso[:10]:
            logger.info("   %s: %s", h.factura or h.carpeta.name, h.aviso)
        if len(con_aviso) > 10:
            logger.info("   … y %d más.", len(con_aviso) - 10)
    if not aplicar:
        logger.info("\nEsto fue una simulación. Agregue --aplicar para hacerlo de verdad.")
    return 0


def _informe_xml(hechos: list[Traido], aplicar: bool) -> int:
    """Lo que el auditor lee al terminar de traer los XML."""
    con_aviso = [h for h in hechos if h.aviso]
    verbo = "Se trajeron" if aplicar else "Se traerían"
    logger.info(
        "\n%s %d XML, de %d factura(s) con folio en la carpeta.",
        verbo,
        sum(h.traidos for h in hechos),
        len(hechos),
    )
    if con_aviso:
        logger.info("\nCon novedad (%d):", len(con_aviso))
        for h in con_aviso[:10]:
            logger.info("   %s: %s", h.factura, h.aviso)
        if len(con_aviso) > 10:
            logger.info("   … y %d más.", len(con_aviso) - 10)
    if not aplicar:
        logger.info("\nEsto fue una simulación. Agregue --aplicar para hacerlo de verdad.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=handlers)

    # --solo-facturas trabaja con --carpeta-facturas; las demás corridas sí
    # necesitan la carpeta del gestor.
    if not args.solo_facturas:
        if args.carpeta is None:
            logger.error("Falta --carpeta (la del gestor: CAROLINA, CLAUDIA, OSCAR…).")
            return 1
        if not args.carpeta.is_dir():
            logger.error("No existe la carpeta: %s", args.carpeta)
            return 1

    if args.traer_xml:
        if args.carpeta_facturas is None:
            logger.error("Con --traer-xml hay que decir --carpeta-facturas (la del XML).")
            return 1
        if not args.carpeta_facturas.is_dir():
            logger.error("No existe la carpeta del XML: %s", args.carpeta_facturas)
            return 1
        lista = _leer_lista(args)
        if lista is False:
            return 1
        return _informe_xml(
            traer_los_xml(args.carpeta, args.carpeta_facturas, args.prefijo, lista, args.aplicar),
            args.aplicar,
        )

    if args.sacar_folios:
        return _informe_salida(sacar_los_folios(args.carpeta, args.aplicar), args.aplicar)

    if args.dejar_solo_folios:
        return _informe_limpieza(dejar_solo_los_folios(args.carpeta, args.aplicar), args.aplicar)

    if args.solo_facturas:
        if args.salida is None or args.carpeta_facturas is None:
            logger.error("Con --solo-facturas hay que decir --carpeta-facturas y --salida.")
            return 1
        if not args.carpeta_facturas.is_dir():
            logger.error("No existe la carpeta del XML: %s", args.carpeta_facturas)
            return 1
        lista = _leer_lista(args)
        if lista is False:
            return 1
        return _informe_sueltos(
            folios_de_facturas(
                args.carpeta_facturas,
                args.salida,
                args.detallados,
                prefijo=args.prefijo,
                facturas=lista,
                aplicar=args.aplicar,
            ),
            args.aplicar,
            lista,
            que="de la factura",
        )

    if args.solo_respuestas:
        if args.salida is None:
            logger.error("Con --solo-respuestas hay que decir --salida.")
            return 1
        lista = _leer_lista(args)
        if lista is False:
            return 1
        return _informe_sueltos(
            folios_de_respuestas(
                args.carpeta,
                args.salida,
                prefijo=args.prefijo,
                facturas=lista,
                aplicar=args.aplicar,
                caratula=not args.sin_caratula,
            ),
            args.aplicar,
            lista,
        )

    facturas: set[str] | None = None
    if args.facturas:
        if not args.facturas.is_file():
            logger.error("No existe el Excel de facturas: %s", args.facturas)
            return 1
        facturas = leer_facturas(args.facturas)
        logger.info("Lista de trabajo: %d facturas", len(facturas))

    mapa = _cargar_mapa(args.mapa_nombres)
    if not args.folio:
        # Sin --folio estas opciones no hacen nada. Callarlo es peor: el auditor
        # cree que trajo las facturas y que convirtió el detallado.
        sueltas = [
            nombre
            for nombre, puesta in (
                ("--carpeta-facturas", bool(args.carpeta_facturas)),
                ("--prefijo", bool(args.prefijo)),
                ("--convertir-detallado", args.convertir_detallado),
            )
            if puesta
        ]
        if sueltas:
            logger.warning(
                "AVISO: %s solo funciona(n) con --folio. Esta corrida las ignora.",
                ", ".join(sueltas),
            )
    copias: list[Copia] = []
    copias_detallado: list[Copia] = []
    copias_respuesta: list[Copia] = []
    copias_nota: list[Copia] = []
    conversiones: list[tuple[str, Path, str]] = []
    nits: set[str] = set()
    if args.folio:
        # El trabajo completo: los dos folios de cada factura.
        if args.aplicar:
            for antes, ahora in sanar_temporales(args.carpeta):
                logger.info("Recuperado de una corrida caída: %s → %s", antes, ahora.name)
        plan = planificar(args.carpeta, facturas, mapa)
        indice: dict[str, Path] | None = None
        if args.carpeta_facturas:
            if not args.carpeta_facturas.is_dir():
                logger.error("No existe la carpeta de facturas: %s", args.carpeta_facturas)
                return 1
            indice = indice_facturas(args.carpeta_facturas)
            copias = copiar_facturas(plan, indice, args.aplicar)
        if args.respuestas:
            if not args.respuestas.is_dir():
                logger.error("No existe la carpeta de respuestas: %s", args.respuestas)
                return 1
            copias_respuesta = copiar_respuestas(
                plan, _indice_detallados(args.respuestas), args.aplicar
            )
        # Antes de agregarle nada, mirar qué trae la factura pegado adentro.
        revisar_facturas(plan, indice)
        if args.detallados:
            if not args.detallados.is_dir():
                logger.error("No existe la carpeta de detallados: %s", args.detallados)
                return 1
            copias_detallado = copiar_detallados(
                plan, _indice_detallados(args.detallados), args.aplicar
            )
        if args.notas:
            if not args.notas.is_dir():
                logger.error("No existe la carpeta de notas crédito: %s", args.notas)
                return 1
            copias_nota = copiar_notas(plan, _indice_detallados(args.notas), args.aplicar)
        if args.convertir_detallado:
            conversiones = convertir_detallados(plan, args.aplicar)
        aplicar_folios(plan, args.aplicar, args.prefijo, not args.sin_caratula)
    elif args.renombrar:
        # Solo numerar: cada soporte queda como «1 RESPUESTA A GLOSA.pdf», sin
        # pegar nada en un solo PDF.
        if args.aplicar:
            for antes, ahora in sanar_temporales(args.carpeta):
                logger.info("Recuperado de una corrida caída: %s → %s", antes, ahora.name)
        plan = planificar(args.carpeta, facturas, mapa)
        for fac in plan:
            if not fac.soportes:
                continue
            if fac.prefijo:
                nits.add(fac.prefijo)
            try:
                renombrar_en_orden(fac, args.aplicar)
                # También el folio de la factura: si no, la carpeta queda a
                # medio numerar y el CSV promete renglones que nadie armó.
                renombrar_lista(fac.soportes_factura, args.aplicar)
            except OSError as e:
                logger.warning("  %s: no pude renombrar (%s)", fac.factura, e)
                fac.omitidos.append(f"no pude renombrar: {e}")
                fac.estado = ESTADO_ERROR
                continue
            if args.aplicar:
                fac.estado = ESTADO_RENOMBRADO
    else:
        plan = unir(args.carpeta, facturas, mapa, args.aplicar)
    if args.reporte_csv:
        try:
            escribir_reporte(args.reporte_csv, plan)
        except OSError as e:
            # En Windows, un CSV abierto en Excel no se deja escribir. El
            # trabajo ya está hecho: no se pierde por no poder dejar el listado.
            logger.warning(
                "\nNo pude escribir el reporte %s (%s). "
                "¿Lo tiene abierto en Excel? Ciérrelo y vuelva a correr.",
                args.reporte_csv,
                e,
            )

    if not plan:
        logger.info("\nNo encontré carpetas de factura en %s", args.carpeta)
        return 0

    con_pdf = [f for f in plan if f.soportes]
    sin_pdf = [f for f in plan if not f.soportes]
    errores = [f for f in plan if ESTADO_ERROR in (f.estado, f.estado_factura)]
    sin_reconocer = [(f, s) for f in plan for s in f.soportes if not s.reconocido]

    if args.renombrar and nits:
        # Al numerar, el nombre que traía el NIT
        # (680010079201_HUS######_EPICRIS.pdf) se pierde: después ya no hay de
        # dónde sacarlo para nombrar los folios.
        logger.warning(
            "\nOJO: al numerar se pierde el NIT que traían los nombres. Para armar los "
            "folios después, agregue --prefijo %s",
            sorted(nits)[0],
        )

    if args.folio:
        _resumen_folios(
            plan,
            copias,
            conversiones,
            args.aplicar,
            copias_detallado,
            copias_respuesta,
            copias_nota,
        )
    else:
        if args.renombrar:
            verbo = "Se renombraron" if args.aplicar else "Se renombrarían"
        else:
            verbo = "Se unieron" if args.aplicar else "Se unirían"
        logger.info(
            "\n%s los soportes de %d factura(s): %d archivo(s).",
            verbo,
            len(con_pdf),
            sum(len(f.soportes) for f in con_pdf),
        )
        if args.aplicar and not args.renombrar:
            logger.info("Páginas escritas: %d", sum(f.paginas for f in plan))

        for fac in con_pdf[:3]:
            if args.renombrar:
                logger.info("\n  %s\\", fac.carpeta.name)
            else:
                logger.info("\n  %s → %s", fac.factura, (fac.destino or Path()).name)
            nombres = nombres_en_orden(fac.soportes)
            numeros = numeros_de_renglon(fac.soportes)
            for nombre, n, s in zip(nombres, numeros, fac.soportes):
                marca = "" if s.reconocido else "   <-- no reconocido, va en OTROS"
                if args.renombrar:
                    logger.info("     %-36s (era %s)%s", nombre, s.ruta.name, marca)
                else:
                    logger.info("     %2d. [%s] %s%s", n, s.grupo.titulo, s.ruta.name, marca)
        if len(con_pdf) > 3:
            logger.info(
                "\n  … y %d factura(s) más (el detalle completo va en el reporte CSV).",
                len(con_pdf) - 3,
            )

    if sin_reconocer:
        logger.info(
            "\nArchivos que NO se reconocieron (%d) — quedaron en OTROS:", len(sin_reconocer)
        )
        for fac, s in sin_reconocer[:10]:
            if s.como_llego != s.ruta.name:
                logger.info("   %s: %s (llegó como «%s»)", fac.factura, s.ruta.name, s.como_llego)
            else:
                logger.info("   %s: %s", fac.factura, s.ruta.name)
        if len(sin_reconocer) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(sin_reconocer) - 10)

    faltan = [(f, f.faltantes()) for f in plan if f.faltantes()]
    if faltan:
        logger.info("\nFacturas a las que les falta un soporte obligatorio (%d):", len(faltan))
        for fac, cuales in faltan[:10]:
            logger.info("   %s: falta %s", fac.factura, ", ".join(cuales))
        if len(faltan) > 10:
            logger.info("   … y %d más, en el reporte CSV.", len(faltan) - 10)

    if sin_pdf:
        logger.info(
            "\nCarpetas sin PDF que unir (%d): %s",
            len(sin_pdf),
            ", ".join(f.factura for f in sin_pdf[:12]),
        )
    if errores:
        logger.info("\nCon error (%d):", len(errores))
        for fac in errores:
            logger.info("   %s: %s", fac.factura, "; ".join(fac.omitidos))

    if not args.aplicar:
        logger.info(
            "\n*** SIMULACIÓN: no se escribió ningún PDF. Agregue --aplicar para hacerlo. ***"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
