"""expedientes_adres.py — el expediente de cada factura del ADRES, sin tocar los originales.

`unir_soportes_adres.py` arma los dos folios DENTRO de la carpeta del gestor: le
cambia el nombre a cada soporte y deja el folio al lado. Sirve cuando la carpeta
está recién bajada. En el paquete 31112 (17-11-2026) ya no era así: los gestores
habían unido parte de los folios a mano, con PDFsam, y Yesid pidió revisar todo
el paquete «sin modificar las carpetas originales» y dejar el resultado «en una
carpeta de resultados separada». Con el bot de siempre, el folio que ya había
unido el gestor se tomaba por una epicrisis suelta y quedaba un folio dentro de
otro.

Este bot SOLO LEE las carpetas del paquete:

    4. SOPORTES\\<RESPONSABLE>\\<HUS######…>\\   lo que juntó cada gestor
    2.FACTURA-XML\\                              la factura y su XML
    DETALLADOS\\                                 el detallado sin lo aceptado
    RTA_ADRES_EVIDENCIAS\\                       la respuesta a glosa de cada factura

y escribe en `--salida`, que tiene que quedar FUERA de ellas:

    <salida>\\<RESPONSABLE>\\<HUS######>\\
        680010079201_HUS######_EPICRIS.pdf   portada + soportes, en el orden del área
        680010079201_HUS######_FACTURA.pdf   factura + detallado + DIAN + nota crédito
        680010079201_HUS######_FACTURA.xml   el XML, copiado tal cual
    <salida>\\CONTROL_EXPEDIENTES.xlsx       una fila por factura, y el resumen
    <salida>\\INVENTARIO_EXPEDIENTES.json    lo que se vio en cada archivo
    <salida>\\LEEME - EXPEDIENTES ADRES.txt  qué es la carpeta, las cuentas y lo pendiente

Son los mismos tres archivos de una carpeta «…-OK» del paquete (AD-18).

CÓMO DECIDE. No por el nombre solamente: mira cada PDF por dentro.

- **La portada** es la hoja de índice: «1.RESPUESTA A GLOSA ____ 2», «2.HISTORIA
  CLINICA ____ 3». La respuesta a glosa va de primera. Al folio que el gestor
  ya había unido se le quita la portada que traía (la de PDFsam, sin la
  respuesta) y se le pone la nueva; lo pidió Yesid el 17-11-2026.
- **Lo repetido** se reconoce por las páginas (lo que dicen y cómo se ven), no
  por el nombre: un soporte cuyas páginas ya están todas dentro de otro PDF de
  la carpeta no se vuelve a meter.
- **La factura** se parte por lo que dice cada página y el detallado vigente va
  de segundo. Si la factura trae pegado el detallado de antes de quitarle lo
  aceptado, en el folio va el vigente.
- **Que sea de esa factura** se comprueba con lo que hay adentro: el número en
  la factura y en el detallado, el del XML, y el documento del paciente (sale
  del XML) en cada página de los soportes.

Lo que no se puede asegurar no se arma: la factura queda PENDIENTE, con el
motivo, y en la carpeta de resultados no se le deja nada.

CÓMO ARMA. Cada archivo se escribe primero con otro nombre, se abre, se compara
página por página con los originales, y solo si pasa recibe su nombre final. Un
archivo con el nombre final es un archivo comprobado.

SIMULA POR DEFECTO. Sin `--aplicar` solo escribe el CONTROL y el INVENTARIO.

USO (Windows, sesión normal, con el Python del motor):

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\expedientes_adres.py ^
        --paquete "\\\\Prime\\…\\2026\\7.PAQUETE 31112*" ^
        --salida "D:\\USUARIO CARTERA\\Documents\\ADRES 17-11-2026\\EXPEDIENTES_31112"

    REM Una prueba con pocas facturas, y después todas:
    … --piloto 3 --aplicar
    … --aplicar
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import glob
import hashlib
import html
import io
import json
import logging
import os
import re
import shutil
import sys
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero  # noqa: E402
from organizar_soportes_por_factura import factura_del_nombre  # noqa: E402
from unir_pdfs_carpetas import ESPERAS_REEMPLAZO, reemplazar_con_reintento  # noqa: E402
from unir_soportes_adres import (  # noqa: E402
    FOLIO_FACTURA,
    GRUPO_OTROS,
    GRUPO_RESPUESTA,
    MARCA_FOLIO,
    Grupo,
    _norm,
    clasificar_con_marca,
    clave_orden,
    explicar_error,
    prefijo_del_nombre,
)

logger = logging.getLogger("expedientes_adres")

# Para saber, en la pantalla, que el PC ya tiene esta versión (G-09).
VERSION = "20-11-2026-H"

# Las carpetas del paquete, con el nombre que dio Yesid el 17-11-2026. Si en
# otro paquete cambia el número de adelante («3. SOPORTES»), igual se hallan.
CARPETA_SOPORTES = "4. SOPORTES"
CARPETA_FACTURAS = "2.FACTURA-XML"
CARPETA_DETALLADOS = "DETALLADOS"
# «aca en esta ruta esta la repsuesta de la glosa …\RTA_ADRES_EVIDENCIAS» (Yesid, 17-11-2026).
CARPETA_RESPUESTAS = "RTA_ADRES_EVIDENCIAS"
# La que deja el bot al lado de la de soportes al publicar (`carpeta_de_lo_anterior`):
# «4.SOPORTES RADICA INICIAL - ANTERIOR 20-11-2026». No es otra carpeta del paquete.
MARCA_ANTERIOR = " - ANTERIOR "
_RE_DE_LO_ANTERIOR = re.compile(re.escape(MARCA_ANTERIOR) + r"\d{2}-\d{2}-\d{4}$", re.I)

NOMBRE_CONTROL = "CONTROL_EXPEDIENTES.xlsx"
NOMBRE_INVENTARIO = "INVENTARIO_EXPEDIENTES.json"
NOMBRE_LEEME = "LEEME - EXPEDIENTES ADRES.txt"
NOMBRE_MANIFIESTO = ".expedientes_escritos.json"
NOMBRE_CACHE = ".expedientes_vistos.json"
VERSION_CACHE = 2

SUFIJO_EPICRIS = "_EPICRIS"
SUFIJO_FACTURA = "_FACTURA"
# Lo que se está armando y todavía no se ha comprobado lleva este final.
SUFIJO_TEMPORAL = ".armando"

# Los cinco estados que pidió Yesid (17-11-2026).
ESTADO_COMPLETO = "1 COMPLETO"
ESTADO_SIN_PORTADA = "2 UNIFICADO SIN PORTADA (O CON LA VIEJA)"
ESTADO_SEPARADOS = "3 SOPORTES SEPARADOS"
ESTADO_FALTA_FACTURA = "4 FALTA FACTURA O DETALLADO"
ESTADO_INCOMPLETO = "5 INCOMPLETO O CON INCONSISTENCIAS"

# Cada factura lleva dos folios, y cada uno va por su lado: lo que frena el de
# la factura no tiene por qué dejar sin armar el de los soportes, ni al revés.
LADO_SOPORTES = "soportes"
LADO_FACTURA = "factura"
LADO_TODO = "todo"

FINAL_COMPLETO = "COMPLETO"
FINAL_PENDIENTE = "PENDIENTE"
FINAL_LISTA = "LISTA PARA ARMAR"

# Qué es cada archivo de la carpeta del gestor.
CLASE_CLINICO = "SOPORTE CLINICO"
CLASE_FACTURA = "FACTURA"
CLASE_DETALLADO = "DETALLADO"
CLASE_NOTA = "NOTA CREDITO"
CLASE_DIAN = "REPRESENTACION GRAFICA"
CLASE_XML = "XML"
CLASE_NO_PDF = "NO ES PDF"
CLASE_DANADO = "NO ABRE"
CLASE_OTRA_FACTURA = "DE OTRA FACTURA"
CLASE_OTRO = "OTRO ARCHIVO"
# La factura del proveedor del material de osteosíntesis: `…_FACOSTE.pdf` y su
# `.xml`. Es un archivo propio del expediente: no entra a ningún folio.
CLASE_PROVEEDOR = "FACTURA DEL PROVEEDOR"
MARCA_PROVEEDOR = "FACOSTE"

# De dónde salió un archivo.
ORIGEN_GESTOR = "carpeta del gestor"
ORIGEN_FACTURAS = "carpeta de facturas"
ORIGEN_DETALLADOS = "carpeta de detallados"
ORIGEN_RESPUESTAS = "carpeta de respuestas"
ORIGEN_NOTAS = "carpeta de notas"

# Lo que dice una página del PDF de la factura. El orden importa: la
# representación gráfica también dice «FACTURA ELECTRONICA DE VENTA». Son las
# mismas marcas de `unir_soportes_adres.py`, ya probadas con paquetes de verdad.
MARCAS_DE_PAGINA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("DETALLADO", ("DETALLADO DE FACTURA", "DETALLADO FACTURA")),
    ("NOTAS", ("NOTA CREDITO",)),
    ("DIAN", ("REPRESENTACION GRAFICA",)),
    ("FACTURA", ("FACTURA ELECTRONICA DE VENTA",)),
)
_CLASE_POR_CLAVE = {
    "FACTURA": CLASE_FACTURA,
    "DETALLADO": CLASE_DETALLADO,
    "DIAN": CLASE_DIAN,
    "NOTAS": CLASE_NOTA,
}

# Una página con menos letras que esto no se da por «la misma» solo por su texto.
TEXTO_MINIMO = 60
# Los renglones que caben en una hoja de portada al escribirla, y los que se
# aceptan al leer la de otro programa.
RENGLONES_POR_PORTADA = 28
RENGLONES_AL_LEER = 45
# El lado largo, en puntos de pantalla, del dibujo con que se compara una página.
LADO_DIBUJO = 320
HUELLA_BLANCA = "blanca"
# Hasta dónde se baja por las carpetas. Es para no quedar dando vueltas si una
# carpeta lleva, por un acceso directo, a una de más arriba.
HONDURA_MAXIMA = 25

# Lo que hay en una carpeta de gestor y no es un soporte.
_NO_SON_SOPORTE = frozenset(
    {".xlsx", ".xlsm", ".xls", ".db", ".ini", ".tmp", ".lnk", ".url", ".txt", ".csv", ".json"}
)
_IMAGENES = frozenset(
    {".jpg", ".jpeg", ".jfif", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".heic"}
)
_EXCEL = (".xlsx", ".xlsm", ".xls")

_RE_HUS = re.compile(r"HUS\s*-?\s*0*(\d{5,7})(?!\d)")
_RE_NUMERO = re.compile(r"(?<!\d)\d{6,11}(?!\d)")
_RE_SUELTO = re.compile(r"(?<!\d)\d{5,7}(?!\d)")
_RE_PUNTO_ENTRE_CIFRAS = re.compile(r"(?<=\d)[.,](?=\d)")
_RE_TITULO_DGH = re.compile(r"P[aá]gina\s+\d+\s*/\s*\d+\s+([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ]{3,60})")
_RE_TOTAL_ORDEN = re.compile(r"VALOR TOTAL ORDEN DE SERVICIO\s*\$?\s*([\d.,]+)")
# «2 HISTORIA CLINICA», «6-OTROS», «3.DX»: el gestor ya los numeró. Con uno o
# dos dígitos: el código del prestador o una fecha no son un número de renglón.
_RE_NUMERADO = re.compile(r"^\d{1,2}\s*[.\-_ ]\s*\S")
_RE_COPIA = re.compile(r"\s*\(\d+\)$")
_GRISES = bytes(i & 0xF0 for i in range(256))


class FueraDeLaSalida(RuntimeError):
    """Se intentó escribir fuera de la carpeta de resultados."""


class Zona:
    """La carpeta de resultados: el ÚNICO sitio donde este bot escribe.

    Todo lo que se escribe —folios, XML copiados, control, inventario y los
    archivos de apoyo— pide aquí su ruta. Si la ruta queda fuera, no se escribe
    y el bot se detiene. El 17-11-2026, en las pruebas, una variable repetida
    hizo que el Excel de control se guardara encima de un archivo de la carpeta
    de soportes: con este candado eso no vuelve a pasar aunque el error vuelva.
    """

    def __init__(self, salida: Path):
        self.salida = Path(salida)

    def dentro(self, destino: Path) -> Path:
        raiz = self.salida.resolve()
        real = Path(destino).resolve()
        if real != raiz and raiz not in real.parents:
            raise FueraDeLaSalida(f"No se escribe fuera de la carpeta de resultados: {destino}")
        return Path(destino)

    def crear(self, carpeta: Path) -> None:
        self.dentro(carpeta).mkdir(parents=True, exist_ok=True)

    def texto(self, destino: Path, contenido: str) -> None:
        """Escribe el archivo entero o no lo toca: nunca lo deja a medias."""
        self.crear(Path(destino).parent)
        temporal = self.dentro(Path(destino).with_name(Path(destino).name + ".tmp"))
        temporal.write_text(contenido, encoding="utf-8")
        reemplazar_con_reintento(temporal, self.dentro(destino))

    def copiar(self, origen: Path, destino: Path) -> None:
        """Copia `origen`, que solo se lee, a `destino`."""
        self.crear(Path(destino).parent)
        shutil.copyfile(ruta_larga(origen), self.dentro(destino))

    def guardar_pdf(self, doc, destino: Path) -> None:
        self.crear(Path(destino).parent)
        doc.save(str(self.dentro(destino)), garbage=3, deflate=True)

    def guardar_excel(self, libro, destino: Path) -> None:
        self.crear(Path(destino).parent)
        libro.save(self.dentro(destino))

    def publicar(self, temporal: Path, destino: Path) -> None:
        """Le da su nombre final a lo que ya se comprobó.

        En el PC de cartera el antivirus abre cada archivo recién escrito para
        mirarlo y, por un instante, Windows contesta «Acceso denegado». En el
        paquete 31068 eso tumbaba una factura distinta en cada corrida. Se
        espera un momento y se vuelve a intentar.
        """
        reemplazar_con_reintento(self.dentro(temporal), self.dentro(destino))

    def quitar_temporal(self, temporal: Path) -> None:
        """Quita un archivo a medio armar. Solo los de este bot, y solo aquí adentro."""
        if not Path(temporal).name.endswith(SUFIJO_TEMPORAL):
            raise FueraDeLaSalida(f"No es un archivo a medio armar de este bot: {temporal}")
        with contextlib.suppress(OSError):
            self.dentro(temporal).unlink()


def _fitz():
    """PyMuPDF, con el nombre que tenga instalado, y sin llenar la pantalla de avisos."""
    try:
        import pymupdf as modulo
    except ImportError:  # PyMuPDF viejo
        import fitz as modulo
    with contextlib.suppress(Exception):
        modulo.TOOLS.mupdf_display_errors(False)
    return modulo


def ruta_larga(ruta: Path | str) -> str:
    """La ruta, con el prefijo que deja pasar de 260 letras en Windows.

    Las carpetas del ADRES en el servidor ya van por las 220 letras con el
    nombre del archivo. Sin el prefijo, un soporte con el nombre largo «no
    abre» y parece dañado.
    """
    texto = str(ruta)
    if os.name != "nt" or len(texto) < 240 or texto.startswith("\\\\?\\"):
        return texto
    if texto.startswith("\\\\"):
        return "\\\\?\\UNC\\" + texto[2:]
    return "\\\\?\\" + texto


def leer(ruta: Path) -> bytes:
    """El archivo completo, leído una sola vez y solo para leer."""
    with open(ruta_larga(ruta), "rb") as fh:
        return fh.read()


def _sha1(ruta: Path) -> str:
    h = hashlib.sha1()  # noqa: S324 - huella de contenido, no seguridad
    with open(ruta_larga(ruta), "rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def con_paciencia(accion):
    """Repite una lectura que el antivirus tumbó de paso («Acceso denegado»)."""
    for espera in ESPERAS_REEMPLAZO[:5]:
        try:
            return accion()
        except PermissionError:
            time.sleep(espera)
    return accion()


def abrir_pdf(ruta: Path):
    """Abre el PDF desde la memoria: al original no se le deja ni un candado."""
    return _fitz().open(stream=leer(ruta), filetype="pdf")


def _md5(datos: bytes) -> str:
    return hashlib.md5(datos).hexdigest()  # noqa: S324 - huella de contenido


def rangos(numeros: list[int]) -> str:
    """[1, 2, 3, 7] → «1-3, 7»."""
    seguidos: list[list[int]] = []
    for n in sorted(set(numeros)):
        if seguidos and n == seguidos[-1][1] + 1:
            seguidos[-1][1] = n
        else:
            seguidos.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in seguidos)


@dataclass
class Arbol:
    """Todo lo que cuelga de una carpeta, recorrido una sola vez."""

    carpetas: list[Path] = field(default_factory=list)
    archivos: list[Path] = field(default_factory=list)
    errores: list[tuple[Path, str]] = field(default_factory=list)


def _es_basura(nombre: str) -> bool:
    return nombre.startswith(("~$", ".")) or nombre.lower() in ("thumbs.db", "desktop.ini")


def recorrer(carpeta: Path) -> Arbol:
    """Las carpetas y los archivos que hay debajo de `carpeta`, en orden.

    Se pregunta por el listado de cada carpeta y no por cada archivo: en el
    servidor, un archivo con la ruta de más de 260 letras «no existe» cuando se
    le pregunta a él, y así un soporte se habría quedado por fuera sin aviso.
    Lo que no se pueda abrir queda anotado; no se calla.
    """
    arbol = Arbol()
    raiz = Path(carpeta)
    por_ver = [raiz]
    while por_ver:
        actual = por_ver.pop()
        if len(actual.parts) - len(raiz.parts) > HONDURA_MAXIMA:
            arbol.errores.append(
                (actual, "hay demasiadas carpetas una dentro de otra: no se siguió")
            )
            continue
        try:
            with os.scandir(ruta_larga(actual)) as listado:
                entradas = sorted(listado, key=lambda e: e.name)
        except OSError as e:
            arbol.errores.append((actual, explicar_error(e)))
            continue
        for entrada in entradas:
            hijo = actual / entrada.name
            try:
                es_carpeta = entrada.is_dir()
            except OSError:
                es_carpeta = False
            if es_carpeta:
                arbol.carpetas.append(hijo)
                por_ver.append(hijo)
            elif not _es_basura(entrada.name):
                arbol.archivos.append(hijo)
    arbol.carpetas.sort()
    arbol.archivos.sort()
    return arbol


def _duena(ruta: Path, tabla: dict) -> Path | None:
    """La carpeta de `tabla` más cercana que contiene a `ruta`."""
    for madre in ruta.parents:
        if madre in tabla:
            return madre
    return None


# ─── Lo que se ve dentro de un PDF ───────────────────────────────────────────


@dataclass
class DatosPdf:
    """Lo que el bot vio en un PDF. Nada de esto sale del nombre del archivo."""

    ruta: str
    tamano: int = 0
    modificado: float = 0.0
    sha1: str = ""
    abre: bool = False
    error: str = ""
    paginas: int = 0
    productor: str = ""
    creador: str = ""
    creado: str = ""
    firmado: bool = False  # lo escribió este bot o unir_soportes_adres
    huellas: list[str] = field(default_factory=list)  # una por página: lo que dice y cómo se ve
    textos: list[str] = field(default_factory=list)  # la huella de solo el texto, o «»
    marcas: list[str] = field(default_factory=list)  # FACTURA / DETALLADO / DIAN / NOTAS / ""
    titulos: list[str] = field(default_factory=list)  # el título del sistema, si lo trae
    facturas: list[list[str]] = field(default_factory=list)  # los «HUS…» que nombra cada página
    sueltas: list[list[str]] = field(default_factory=list)  # facturas del paquete, sin el «HUS»
    documentos: list[list[str]] = field(default_factory=list)  # pacientes del paquete, por página
    totales: list[float | None] = field(default_factory=list)  # el total de la orden, por página
    portada: list[list] = field(default_factory=list)  # [[«2 HISTORIA CLINICA», 2], …]
    paginas_portada: int = 0
    cufes: list[str] = field(default_factory=list)

    @property
    def nombre(self) -> str:
        return Path(self.ruta).name

    @property
    def con_texto(self) -> list[bool]:
        return [bool(t) for t in self.textos]

    @property
    def total_orden(self) -> float | None:
        """El primer «VALOR TOTAL ORDEN DE SERVICIO» que trae."""
        return next((t for t in self.totales if t is not None), None)

    def tiene_portada(self) -> bool:
        return bool(self.portada)

    def cuerpo(self) -> list[str]:
        """Las huellas de las páginas, sin la portada."""
        return self.huellas[self.paginas_portada :]

    def nombradas(self) -> set[str]:
        """Las facturas que nombra con todas sus letras: «HUS461890»."""
        return {f for pagina in self.facturas for f in pagina}

    def nombra(self, factura: str) -> bool:
        """¿Trae el número de esta factura, con el «HUS» o sin él?"""
        return factura in self.nombradas() or any(factura in pagina for pagina in self.sueltas)

    def es_de_otra(self, factura: str) -> set[str]:
        """Las otras facturas que nombra, si a esta no la nombra. Vacío si no hay duda."""
        otras = self.nombradas() - {factura}
        return otras if otras and not self.nombra(factura) else set()

    def partes(self) -> dict[str, tuple[int, int]]:
        """`{"FACTURA": (1, 4), "DETALLADO": (5, 6), "DIAN": (7, 12)}`, desde 1."""
        rangos_: dict[str, tuple[int, int]] = {}
        for clave, desde, hasta in tramos(self):
            rangos_[clave] = (rangos_.get(clave, (desde, hasta))[0], hasta)
        return rangos_

    def mapa_de_titulos(self) -> str:
        """«2-37 EVOLUCION TERAPIA FISICA | 38-44 (sin título)», para el inventario."""
        seguidos: list[list] = []
        for numero, titulo in enumerate(self.titulos, start=1):
            if numero <= self.paginas_portada:
                continue
            nombre = titulo or "(sin título)"
            if seguidos and seguidos[-1][0] == nombre:
                seguidos[-1][2] = numero
            else:
                seguidos.append([nombre, numero, numero])
        return " | ".join(f"{a}-{b} {t}" if a != b else f"{a} {t}" for t, a, b in seguidos)


def leer_portada(pagina, total_paginas: int) -> list[list]:
    """Los renglones del índice, si la página ES un índice; si no, vacío.

    El índice de PDFsam —y el de `unir_soportes_adres`— es una hoja sin imágenes
    donde cada renglón arranca a la izquierda con el nombre del soporte y
    termina, a la derecha, en el número de la página en que empieza: «2
    HISTORIA CLINICA ______ 2». Se exige que TODOS los renglones sean así, que
    las páginas vayan en orden y que quepan en el PDF: una hoja de laboratorio
    con números al final, o una hoja que solo dice «Página 1 de 2», no pasan
    por portada.
    """
    if pagina.get_images():
        return []
    ancho = pagina.rect.width or 612
    # Las palabras de un renglón son las que quedan a la misma altura, aunque
    # el nombre vaya en letra más pequeña que el número de la página.
    renglones: list[list] = []  # [[arriba, abajo, [(x, palabra), …]], …]
    for x0, y0, _x1, y1, palabra, *_ in sorted(
        pagina.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0])
    ):
        if renglones and renglones[-1][0] <= (y0 + y1) / 2 <= renglones[-1][1]:
            renglones[-1][2].append((x0, palabra))
        else:
            renglones.append([y0, y1, [(x0, palabra)]])
    if not renglones or len(renglones) > RENGLONES_AL_LEER:
        return []
    entradas: list[list] = []
    for _arriba, _abajo, palabras in renglones:
        palabras.sort()
        x_numero, numero = palabras[-1]
        if len(palabras) < 2 or not numero.isdigit():
            return []
        if palabras[0][0] > ancho * 0.4 or x_numero < ancho * 0.6:
            return []
        titulo = " ".join(p for _x, p in palabras[:-1]).strip(" ._-")
        if not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]", titulo):
            return []
        entradas.append([titulo, int(numero)])
    numeros = [n for _t, n in entradas]
    if numeros != sorted(numeros) or numeros[0] < 2 or numeros[-1] > total_paginas:
        return []
    return entradas


def _huella(pagina, texto: str) -> tuple[str, str]:
    """(la huella de la página, la huella de solo su texto).

    La de la página junta lo que DICE y cómo SE VE. Con el texto solo, dos
    formatos iguales llenados a mano —o dos hojas escaneadas donde el lector de
    letras sacó lo mismo— pasaban por la misma hoja, y un soporte se habría
    quedado por fuera por «repetido». El dibujo es pequeño y en grises: lo
    mismo da la misma huella antes y después de copiar la página a otro PDF.
    """
    letras = texto.encode("utf-8", "replace")
    de_texto = "t" + _md5(letras) if len(texto) >= TEXTO_MINIMO else ""
    fitz = _fitz()
    try:
        rect = pagina.rect
        escala = LADO_DIBUJO / max(rect.width, rect.height, 1.0)
        dibujo = pagina.get_pixmap(
            matrix=fitz.Matrix(escala, escala), colorspace=fitz.csGRAY, alpha=False
        )
        grises = dibujo.samples.translate(_GRISES)
    except Exception as e:  # noqa: BLE001 - una página rara no tumba el archivo
        logger.debug("No pude dibujar una página: %s", e)
        return "x" + _md5(letras), de_texto
    if not texto and len(set(grises)) <= 1:
        return HUELLA_BLANCA, de_texto
    return "p" + _md5(letras + b"\x00" + hashlib.md5(grises).digest()), de_texto  # noqa: S324


def mirar_pdf(
    ruta: Path,
    pacientes: frozenset[str] = frozenset(),
    conocidas: frozenset[str] = frozenset(),
) -> DatosPdf:
    """Abre el PDF y anota lo que trae. Un PDF malo no tumba el lote.

    `pacientes` son los documentos de los pacientes del paquete y `conocidas`
    los números de sus facturas («461890»): solo se anota en qué páginas sale
    cada uno, no se guarda ningún otro número.
    """
    datos = DatosPdf(ruta=str(ruta))
    try:
        estado = os.stat(ruta_larga(ruta))
        datos.tamano, datos.modificado = estado.st_size, estado.st_mtime
        crudo = leer(ruta)
        datos.sha1 = hashlib.sha1(crudo).hexdigest()  # noqa: S324 - huella de contenido
    except OSError as e:
        datos.error = f"no se pudo leer: {explicar_error(e)}"
        return datos
    if datos.tamano == 0:
        datos.error = "está vacío (0 bytes)"
        return datos
    try:
        doc = _fitz().open(stream=crudo, filetype="pdf")
    except Exception as e:  # noqa: BLE001 - dañado, o no es un PDF
        datos.error = f"no abre: {e}"
        return datos
    try:
        if doc.needs_pass and not doc.authenticate(""):
            datos.error = "está protegido con contraseña"
            return datos
        meta = doc.metadata or {}
        datos.productor = str(meta.get("producer") or "")
        datos.creador = str(meta.get("creator") or "")
        datos.creado = str(meta.get("creationDate") or "")
        datos.firmado = "motor-glosas-hus" in datos.productor
        datos.paginas = doc.page_count
        if not datos.paginas:
            datos.error = "no tiene páginas"
            return datos
        for pagina in doc:
            texto = " ".join(pagina.get_text().split())
            huella, de_texto = _huella(pagina, texto)
            datos.huellas.append(huella)
            datos.textos.append(de_texto)
            limpio = _norm(texto)
            datos.marcas.append(
                next(
                    (
                        clave
                        for clave, frases in MARCAS_DE_PAGINA
                        if any(f in limpio for f in frases)
                    ),
                    "",
                )
            )
            titulo = _RE_TITULO_DGH.search(texto)
            datos.titulos.append(" ".join(titulo.group(1).split()) if titulo else "")
            datos.facturas.append(sorted({f"HUS{n}" for n in _RE_HUS.findall(texto.upper())}))
            datos.sueltas.append(
                sorted(f"HUS{n}" for n in set(_RE_SUELTO.findall(texto)) & conocidas)
            )
            sin_puntos = _RE_PUNTO_ENTRE_CIFRAS.sub("", texto)
            datos.documentos.append(sorted(set(_RE_NUMERO.findall(sin_puntos)) & pacientes))
            total = _RE_TOTAL_ORDEN.search(limpio_con_signos(texto))
            # La plata la lee el único lector de pesos del repositorio (`_dinero.py`).
            datos.totales.append((a_numero(total.group(1).rstrip(".,")) or None) if total else None)
            pegado = re.sub(r"\s+", "", texto).lower()
            for cufe in re.findall(r"(?<![0-9a-f])[0-9a-f]{96}(?![0-9a-f])", pegado):
                if cufe not in datos.cufes:
                    datos.cufes.append(cufe)
        # El índice puede ocupar más de una hoja si la factura trae muchos soportes.
        for pagina in doc:
            renglones = leer_portada(pagina, datos.paginas)
            if not renglones or (datos.portada and renglones[0][1] < datos.portada[-1][1]):
                break
            datos.portada.extend(renglones)
            datos.paginas_portada += 1
            if len(renglones) < RENGLONES_POR_PORTADA:
                break
        # El primer soporte empieza en la hoja que sigue al índice (o una
        # después, si el programa dejó una hoja en blanco). Si no, no es índice.
        if datos.portada and not (
            datos.paginas_portada + 1 <= datos.portada[0][1] <= datos.paginas_portada + 2
        ):
            datos.portada, datos.paginas_portada = [], 0
        datos.abre = True
    except Exception as e:  # noqa: BLE001 - se anota y se sigue
        datos.error = f"no se pudo leer por dentro: {e}"
    finally:
        doc.close()
    return datos


def limpiar_tildes(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.upper())
    return "".join(c for c in s if not unicodedata.combining(c))


def limpio_con_signos(texto: str) -> str:
    """Mayúsculas y sin tildes, pero con sus puntos y comas: para leer la plata."""
    return " ".join(limpiar_tildes(texto).split())


def tramos(datos: DatosPdf) -> list[tuple[str, int, int]]:
    """[(«FACTURA», 1, 4), («DETALLADO», 5, 6), («DIAN», 7, 12)]: sin perder páginas.

    Una página sin marca propia sigue siendo del renglón anterior, y lo que
    venga antes de la primera marca es de la factura. Dos cuidados, para que
    nunca se mueva ni se quite una hoja que no es:

    - La factura solo puede ser el PRIMER tramo. Una hoja de más adelante que
      repita «factura electrónica de venta» (pasa en la representación gráfica)
      queda como RESTO: se deja donde está.
    - El detallado termina en la hoja que trae su «VALOR TOTAL ORDEN DE
      SERVICIO». Lo que siga sin marca ya no es detallado: también es RESTO.
    """
    salida: list[list] = []
    actual = "FACTURA"
    cerrado = False  # el detallado ya mostró su total
    for numero, marca in enumerate(datos.marcas, start=1):
        if marca == "FACTURA" and actual != "FACTURA":
            marca = "RESTO"
        if marca:
            actual, cerrado = marca, False
        elif actual == "DETALLADO" and cerrado:
            actual = "RESTO"
        if actual == "DETALLADO" and datos.totales[numero - 1] is not None:
            cerrado = True
        if salida and salida[-1][0] == actual:
            salida[-1][2] = numero
        else:
            salida.append([actual, numero, numero])
    return [(c, a, b) for c, a, b in salida]


# ─── El XML de la factura ────────────────────────────────────────────────────

# Qué documento lleva el XML por dentro. El sobre de la DIAN (`AttachedDocument`)
# es igual para una factura y para una nota crédito: lo que cambia es el
# documento que trae embebido. Las notas se miran primero.
XML_FACTURA = "FACTURA"
XML_NOTA_CREDITO = "NOTA CRÉDITO"
XML_NOTA_DEBITO = "NOTA DÉBITO"
# La respuesta sola (`ApplicationResponse`): la validación de la DIAN, o un
# evento sobre la factura (acuse de recibo, recibo del servicio, aceptación).
XML_RESPUESTA = "RESPUESTA"
XML_NOTAS = (XML_NOTA_CREDITO, XML_NOTA_DEBITO)
# Los que son SOBRE una factura, y dicen sobre cuál.
XML_SOBRE_OTRO = (*XML_NOTAS, XML_RESPUESTA)
_XML_DICHO = {
    XML_FACTURA: "la factura",
    XML_NOTA_CREDITO: "la nota crédito",
    XML_NOTA_DEBITO: "la nota débito",
    XML_RESPUESTA: "el documento de respuesta",
}
# El prefijo del espacio de nombres, si lo trae: cac:, cbc:, ns2: o ninguno.
_P = r"(?:\w+:)?"
_RE_XML_TIPO = (
    (XML_NOTA_CREDITO, re.compile(rf"<{_P}CreditNote[\s>]")),
    (XML_NOTA_DEBITO, re.compile(rf"<{_P}DebitNote[\s>]")),
    (XML_FACTURA, re.compile(rf"<{_P}Invoice[\s>]")),
    # De última: el sobre de una factura también trae la respuesta de la DIAN.
    (XML_RESPUESTA, re.compile(rf"<{_P}ApplicationResponse[\s>]")),
)
_RE_XML_EXTENSIONES = re.compile(rf"<{_P}UBLExtensions\b.*?</{_P}UBLExtensions>", re.S)
_RE_XML_ID_DEL_DOCUMENTO = re.compile(
    rf"<{_P}(?:Invoice|CreditNote|DebitNote|ApplicationResponse)[\s>]"
    rf".*?<{_P}ID\b[^>]*>\s*([^<]*?)\s*</{_P}ID>",
    re.S,
)


@dataclass
class DatosXml:
    ruta: str
    sha1: str = ""
    factura: str = ""  # el número del documento: HUS461890, NC332660…
    cufe: str = ""
    total: float | None = None
    paciente: str = ""
    error: str = ""
    tipo: str = ""  # FACTURA / NOTA CRÉDITO / NOTA DÉBITO / RESPUESTA, o «» si no se reconoció
    referida: str = ""  # la factura sobre la que es la nota o la respuesta
    dice: str = ""  # lo que dice la respuesta: «Documento validado por la DIAN»
    emisor: str = ""  # quién lo expidió
    nit_emisor: str = ""
    uso: str = ""  # lo que se decidió sobre él


def _dato_xml(texto: str, etiqueta: str) -> str:
    """Lo que trae la primera etiqueta con ese nombre, o cadena vacía."""
    m = re.search(rf"<{_P}{etiqueta}\b[^>]*>\s*([^<]*?)\s*</{_P}{etiqueta}>", texto)
    return " ".join(html.unescape(m.group(1)).split()) if m else ""


def _bloque_xml(texto: str, etiquetas: tuple[str, ...]) -> str:
    """Lo que hay dentro del primer bloque que se llame de alguna de esas maneras."""
    for etiqueta in etiquetas:
        m = re.search(rf"<{_P}{etiqueta}\b[^>]*>(.*?)</{_P}{etiqueta}>", texto, re.S)
        if m:
            return m.group(1)
    return ""


def mirar_xml(ruta: Path) -> DatosXml:
    """Qué documento es, su número, quién lo expidió, el CUFE, el total y el paciente.

    No lo modifica. Sirve para el sobre de la DIAN (`AttachedDocument`, con el
    documento embebido o escapado) y para el documento solo.
    """
    datos = DatosXml(ruta=str(ruta))
    try:
        crudo = leer(ruta)
    except OSError as e:
        datos.error = f"no se pudo leer: {explicar_error(e)}"
        return datos
    datos.sha1 = hashlib.sha1(crudo).hexdigest()  # noqa: S324 - huella de contenido
    texto = crudo.decode("utf-8", "replace").replace("<![CDATA[", "").replace("]]>", "")
    if "&lt;" in texto and not any(patron.search(texto) for _tipo, patron in _RE_XML_TIPO):
        # El documento va escapado dentro del sobre: se des-escapa una vez.
        texto = html.unescape(texto)
    datos.tipo = next((tipo for tipo, patron in _RE_XML_TIPO if patron.search(texto)), "")
    numero = _dato_xml(texto, "ParentDocumentID")
    if not numero:
        # El documento solo, sin el sobre: su número es su primer `ID`, después
        # de las extensiones de la DIAN (la firma y el programa), que van antes.
        # Así una respuesta que nombra la factura no pasa por la factura.
        sin_extensiones = _RE_XML_EXTENSIONES.sub("", texto)
        if m := _RE_XML_ID_DEL_DOCUMENTO.search(sin_extensiones):
            numero = m.group(1)
        elif m := re.search(rf"<{_P}ID\b[^>]*>\s*(HUS\s*\d+)\s*<", sin_extensiones):
            numero = m.group(1)
    datos.factura = factura_del_nombre(numero) or " ".join(html.unescape(numero).split())
    if m := re.search(rf"<{_P}UUID\b[^>]*>\s*([0-9a-fA-F]{{96}})\s*<", texto):
        datos.cufe = m.group(1).lower()
    if m := re.search(rf"<{_P}PayableAmount\b[^>]*>\s*([\d.]+)\s*<", texto):
        with contextlib.suppress(ValueError):
            datos.total = float(m.group(1))
    if m := re.search(rf"<{_P}Person>\s*<{_P}ID\b[^>]*>\s*(\d{{5,12}})\s*<", texto):
        datos.paciente = m.group(1)
    emisor = _bloque_xml(texto, ("SenderParty", "AccountingSupplierParty"))
    datos.emisor = _dato_xml(emisor, "RegistrationName")
    datos.nit_emisor = re.sub(r"\D", "", _dato_xml(emisor, "CompanyID"))
    if datos.tipo in XML_NOTAS:
        referida = _dato_xml(_bloque_xml(texto, ("InvoiceDocumentReference",)), "ID")
        datos.referida = factura_del_nombre(referida) or referida
    elif datos.tipo == XML_RESPUESTA:
        respuesta = _bloque_xml(texto, ("DocumentResponse",))
        referida = _dato_xml(_bloque_xml(respuesta, ("DocumentReference",)), "ID")
        datos.referida = factura_del_nombre(referida) or referida
        datos.dice = _dato_xml(respuesta, "Description")[:80]
    if not datos.factura:
        datos.error = "no dice de qué factura es"
    return datos


def describir_xml(datos: DatosXml) -> str:
    """«la nota crédito NC332660, de HOSPITAL… (NIT 900…)»: para decir qué es ese XML."""
    que = _XML_DICHO.get(datos.tipo, "el documento")
    dicho = f"{que} {datos.factura}" if datos.factura else "un documento que no dice su número"
    if datos.tipo in XML_SOBRE_OTRO and (datos.referida or datos.dice):
        sobre = f"sobre la factura {datos.referida}" if datos.referida else ""
        dice = f"«{datos.dice}»" if datos.dice else ""
        dicho += f" ({', '.join(x for x in (dice, sobre) if x)})"
    if datos.emisor:
        dicho += f", de {datos.emisor}"
        if datos.nit_emisor:
            dicho += f" (NIT {datos.nit_emisor})"
    return dicho


def _mismo_nit(a: str, b: str) -> bool:
    """¿Es el mismo NIT? Uno de los dos puede traer pegado el dígito de verificación."""
    if not a or not b:
        return False
    corto, largo = sorted((a, b), key=len)
    return corto == largo or (len(largo) == len(corto) + 1 and largo.startswith(corto))


# ─── Lo que hay en el paquete ────────────────────────────────────────────────


@dataclass
class Fuente:
    """Un archivo de la factura, ya mirado y clasificado."""

    ruta: Path
    clase: str
    datos: DatosPdf | None = None
    grupo: Grupo | None = None
    reconocido: bool = True
    uso: str = ""
    origen: str = ORIGEN_GESTOR

    @property
    def nombre(self) -> str:
        return self.ruta.name


@dataclass
class Pieza:
    """Un tramo de páginas que entra a un folio."""

    ruta: Path
    desde: int  # desde 1
    hasta: int
    etiqueta: str

    @property
    def paginas(self) -> int:
        return self.hasta - self.desde + 1


@dataclass
class Parte:
    """Un soporte que entra al folio: un PDF entero, o un tramo del folio que unió el gestor."""

    fuente: Fuente
    desde: int  # desde 1
    hasta: int
    grupo: Grupo
    reconocido: bool = True
    renglon: str = ""  # cómo se llamaba en la portada que traía, si viene de un folio unido


@dataclass
class Plan:
    """Cómo queda un folio: copiado tal cual, o armado con estas piezas."""

    modo: str = ""  # COPIAR | ARMAR | "" (no se puede)
    origen: Path | None = None
    piezas: list[Pieza] = field(default_factory=list)
    portada: list[list] = field(default_factory=list)
    explicacion: str = ""

    def hojas_de_portada(self) -> int:
        return -(-len(self.portada) // RENGLONES_POR_PORTADA) if self.portada else 0

    def paginas(self) -> int:
        """Las páginas que debe tener el folio armado."""
        return self.hojas_de_portada() + sum(p.paginas for p in self.piezas)


@dataclass
class Expediente:
    """Todo lo de una factura: lo que se encontró, lo que se decidió y lo que quedó."""

    factura: str
    responsable: str = ""
    carpetas: list[Path] = field(default_factory=list)
    archivos: list[Path] = field(default_factory=list)  # lo que hay en la carpeta del gestor
    sueltos: list[Path] = field(default_factory=list)  # los que estaban fuera de su carpeta
    fuentes: list[Fuente] = field(default_factory=list)  # eso mismo, ya clasificado
    externas: list[Fuente] = field(default_factory=list)  # lo de las otras carpetas
    prefijo: str = ""
    factura_xml: Path | None = None  # el PDF de la carpeta de facturas
    xml: Path | None = None
    datos_xml: DatosXml | None = None
    xml_vistos: dict[str, DatosXml] = field(default_factory=dict)  # cada XML que se abrió
    notas_en_xml: list[str] = field(default_factory=list)  # las notas de la factura, por su XML
    del_proveedor: list[Path] = field(default_factory=list)  # los FACOSTE: se copian tal cual
    finales_proveedor: list[Path] = field(default_factory=list)
    publicado: str = ""  # la carpeta del gestor donde quedaron sus finales
    del_paquete: frozenset[str] = frozenset()  # las otras facturas de este paquete
    lado: str = LADO_TODO  # el folio que se está revisando: de ese es lo que quede pendiente
    lados: dict[str, str] = field(default_factory=dict)  # motivo → folio al que frena
    armado_soportes: bool = False
    armado_factura: bool = False
    sacados: list[tuple[Path, Path]] = field(default_factory=list)  # (estaba, quedó guardado)
    limpia: bool = False  # en su carpeta quedaron solo los finales
    anulada: str = ""  # la factura que esta reemplaza, según la hoja de anuladas
    sin_nota: bool = False  # su folio de factura va sin la nota crédito de la anulada
    detallado: Path | None = None  # el PDF aparte que entra al folio de la factura
    detallado_visto: Path | None = None  # el PDF aparte que se reconoció como vigente
    detallado_pegado: bool = False  # el vigente es el que la factura ya trae adentro
    detallado_con_marca: bool = False
    candidatos_detallado: list[Path] = field(default_factory=list)
    detallado_en_excel: bool = False
    respuesta: Path | None = None
    esperado: float | None = None  # lo que debe sumar el detallado, según el CUADRE
    estado_inicial: str = ""
    estado_final: str = ""
    observaciones: list[str] = field(default_factory=list)
    pendientes: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    plan_clinico: Plan = field(default_factory=Plan)
    plan_factura: Plan = field(default_factory=Plan)
    final_clinico: Path | None = None
    final_factura: Path | None = None
    final_xml: Path | None = None
    paginas_clinico: int = 0
    paginas_factura: int = 0
    armado: bool = False  # sus tres archivos están en resultados y pasaron la comprobación
    fallo: bool = False  # se intentó armar y no pasó
    cuando: str = ""
    tenia_portada: bool = False
    tenia_factura_completa: bool = False
    unido_sin_portada: bool = False
    inconsistencias: list[str] = field(default_factory=list)

    def clinicos(self) -> list[Fuente]:
        return [f for f in self.fuentes if f.clase == CLASE_CLINICO]

    def de_clase(self, clase: str) -> list[Fuente]:
        return [f for f in self.fuentes if f.clase == clase]

    def de_origen(self, origen: str, extensiones: tuple[str, ...] = ()) -> list[Fuente]:
        return [
            f
            for f in self.externas
            if f.origen == origen and (not extensiones or f.ruta.suffix.lower() in extensiones)
        ]

    def pendiente(self, motivo: str, inconsistencia: bool = False) -> None:
        if motivo not in self.pendientes:
            self.pendientes.append(motivo)
            self.lados[motivo] = self.lado
        if inconsistencia and motivo not in self.inconsistencias:
            self.inconsistencias.append(motivo)

    def aviso(self, texto: str) -> None:
        if texto not in self.avisos:
            self.avisos.append(texto)

    def nota_(self, texto: str) -> None:
        if texto not in self.observaciones:
            self.observaciones.append(texto)

    def pendientes_de(self, lado: str) -> list[str]:
        """Lo pendiente que frena ese folio: lo suyo, y lo que es de toda la factura."""
        return [m for m in self.pendientes if self.lados.get(m, LADO_TODO) in (lado, LADO_TODO)]

    def lista_de(self, lado: str) -> bool:
        """¿Ese folio se puede armar, aunque el otro tenga algo pendiente?"""
        if self.pendientes_de(lado):
            return False
        if lado == LADO_SOPORTES:
            return bool(self.plan_clinico.modo)
        return bool(self.plan_factura.modo and self.xml is not None)

    def lista(self) -> bool:
        """¿Se puede armar? Los dos folios decididos, el XML, y nada pendiente."""
        return bool(
            not self.pendientes
            and self.plan_clinico.modo
            and self.plan_factura.modo
            and self.xml is not None
        )


@contextlib.contextmanager
def del_lado(exp: Expediente, lado: str):
    """Mientras dure, lo que quede pendiente es de ese folio."""
    antes, exp.lado = exp.lado, lado
    try:
        yield
    finally:
        exp.lado = antes


@dataclass
class Trabajo:
    """Un archivo que hay que dejar en los resultados."""

    campo: str  # clinico | factura | xml | proveedor
    nombre: str  # cómo se dice: «el folio de la factura»
    plan: Plan | None  # None: se copia tal cual
    destino: Path
    firma: str
    lado: str
    origen: Path | None = None  # de dónde se copia, si es tal cual


@dataclass
class Paquete:
    """Las tres carpetas, ya recorridas."""

    soportes: Path
    facturas_xml: Path | None
    detallados: Path | None
    cuadre: Path | None = None
    anuladas: Path | None = None  # el Excel con la factura anulada de cada factura nueva
    respuestas: Path | None = None  # si hay carpeta de respuestas, cada folio lleva la suya
    expedientes: dict[str, Expediente] = field(default_factory=dict)
    sin_asociar: list[tuple[Path, str]] = field(default_factory=list)
    solo_en_facturas: list[str] = field(default_factory=list)
    pacientes: dict[str, set[str]] = field(default_factory=dict)  # documento → facturas
    conocidas: set[str] = field(default_factory=set)  # todas las facturas que se vieron


class Mirador:
    """Mira cada PDF una sola vez, y recuerda lo visto entre una corrida y otra."""

    def __init__(
        self,
        zona: Zona | None = None,
        pacientes: frozenset[str] = frozenset(),
        conocidas: frozenset[str] = frozenset(),
    ):
        self.pacientes = pacientes
        self.conocidas = conocidas
        self.zona = zona
        self.cache = zona.salida / NOMBRE_CACHE if zona else None
        self.vistos: dict[str, DatosPdf] = {}
        self._guardados: dict[str, dict] = {}
        if self.cache and self.cache.exists():
            with contextlib.suppress(Exception):
                crudo = json.loads(self.cache.read_text(encoding="utf-8"))
                if crudo.get("llave") == self._llave():
                    self._guardados = crudo.get("archivos", {})

    def _llave(self) -> list:
        """Con qué se miró: si cambia, lo guardado ya no sirve y se mira de nuevo."""
        programa = str(getattr(_fitz(), "VersionBind", ""))
        return [VERSION_CACHE, programa, sorted(self.pacientes), sorted(self.conocidas)]

    def ver(self, ruta: Path) -> DatosPdf:
        clave = str(ruta)
        if clave in self.vistos:
            return self.vistos[clave]
        previo = self._guardados.get(clave)
        try:
            estado = os.stat(ruta_larga(ruta))
        except OSError:
            estado = None
        datos = None
        if (
            previo
            and estado
            and previo.get("tamano") == estado.st_size
            and abs(previo.get("modificado", 0) - estado.st_mtime) < 1
        ):
            with contextlib.suppress(TypeError):
                datos = DatosPdf(**previo)
        if datos is None:
            datos = mirar_pdf(ruta, self.pacientes, self.conocidas)
        self.vistos[clave] = datos
        return datos

    def guardar(self) -> None:
        if not self.zona:
            return
        with contextlib.suppress(OSError):
            self.zona.texto(
                self.cache,
                json.dumps(
                    {
                        "llave": self._llave(),
                        "archivos": {k: asdict(v) for k, v in self.vistos.items()},
                    },
                    ensure_ascii=False,
                ),
            )


def _sin_numero(nombre: str) -> str:
    """«4. SOPORTES» → «SOPORTES»: el nombre sin el número de adelante."""
    return re.sub(r"^\d+\s*", "", _norm(nombre)).strip()


def _es_la_carpeta(nombre: str, buscada: str) -> bool:
    palabras = _sin_numero(nombre).split()
    if buscada == CARPETA_SOPORTES:
        return "SOPORTES" in palabras
    if buscada == CARPETA_FACTURAS:
        return "XML" in palabras and any(p.startswith("FACTURA") for p in palabras)
    if buscada == CARPETA_RESPUESTAS:
        return "RTA" in palabras or any(p.startswith("RESPUESTA") for p in palabras)
    return any(p.startswith("DETALLADO") for p in palabras)


def buscar_carpeta(paquete: Path, nombre: str) -> Path | None:
    """La carpeta del paquete que se llama así.

    Primero la que se llama EXACTAMENTE como la nombró Yesid («4. SOPORTES»):
    en el 31112 había además una «SOPORTES» vieja. Si no está, la que se llame
    parecido («3. SOPORTES», «4.FACTURAS CON XML»). Si hay dos parecidas y
    ninguna exacta, no se adivina: se pide que la digan.

    La de «… - ANTERIOR <fecha>» que deja el mismo bot no cuenta. En el 31126
    la de soportes se llama «4.SOPORTES RADICA INICIAL», y después del piloto
    la corrida de las demás se frenaba: veía dos parecidas (20-11-2026).
    """
    carpetas = [
        p
        for p in sorted(paquete.iterdir())
        if p.is_dir() and not _RE_DE_LO_ANTERIOR.search(p.name.strip())
    ]
    exactas = [p for p in carpetas if p.name.strip().upper() == nombre.upper()]
    if exactas:
        return exactas[0]
    parecidas = [p for p in carpetas if _es_la_carpeta(p.name, nombre)]
    if len(parecidas) > 1:
        nombres = ", ".join(f"«{p.name}»" for p in parecidas)
        raise ValueError(
            f"En el paquete hay {len(parecidas)} carpetas que pueden ser «{nombre}» ({nombres}). "
            "Diga cuál es con --soportes, --facturas-xml, --detallados o --respuestas."
        )
    return parecidas[0] if parecidas else None


def resolver_paquete(patron: str) -> Path:
    """Acepta la ruta o un patrón con `*`: «…\\2026\\7.PAQUETE 31112*».

    El nombre de la carpeta del 31112 lleva dos espacios seguidos, que al copiar
    y pegar se pierden. Con el asterisco no hay que escribirlos.
    """
    if any(c in patron for c in "*?["):
        hallados = [Path(p) for p in glob.glob(patron) if Path(p).is_dir()]
        if len(hallados) != 1:
            raise ValueError(
                f"El patrón {patron!r} dio {len(hallados)} carpetas; tiene que dar una sola."
            )
        return hallados[0]
    ruta = Path(patron)
    if not ruta.is_dir():
        raise ValueError(f"No existe la carpeta del paquete: {patron}")
    return ruta


def recorrer_soportes(raiz: Path, arbol: Arbol, paquete: Paquete) -> None:
    """Las carpetas de factura que hay debajo de cada responsable, y lo que traen."""
    de_factura: dict[Path, str] = {}
    metidas: dict[Path, tuple[str, str]] = {}  # carpeta de una factura DENTRO de la de otra
    for carpeta in arbol.carpetas:
        numero = factura_del_nombre(carpeta.name)
        if not numero or _duena(carpeta, metidas) is not None:
            continue
        madre = _duena(carpeta, de_factura)
        if madre is not None:
            # Una subcarpeta dentro de una carpeta de factura es parte de ella,
            # salvo que su nombre diga OTRA factura: esa no se mezcla.
            if de_factura[madre] != numero:
                metidas[carpeta] = (numero, de_factura[madre])
                paquete.expedientes[de_factura[madre]].pendiente(
                    f"dentro de su carpeta hay una carpeta de otra factura ({carpeta.name}): "
                    "no se usó nada de ahí",
                    inconsistencia=True,
                )
            continue
        de_factura[carpeta] = numero
        relativo = carpeta.relative_to(raiz).parts
        exp = paquete.expedientes.setdefault(numero, Expediente(factura=numero))
        responsable = relativo[0] if len(relativo) > 1 else ""
        if exp.carpetas and responsable != exp.responsable:
            exp.pendiente(
                f"tiene carpeta con dos responsables: {exp.responsable or '(raíz)'} y "
                f"{responsable or '(raíz)'}",
                inconsistencia=True,
            )
        elif exp.carpetas:
            exp.aviso(f"tiene {len(exp.carpetas) + 1} carpetas con el mismo responsable")
        exp.responsable = exp.responsable or responsable
        exp.carpetas.append(carpeta)
    for archivo in arbol.archivos:
        metida = _duena(archivo, metidas)
        if metida is not None:
            suya, ajena = metidas[metida]
            paquete.sin_asociar.append(
                (archivo, f"está en una carpeta de la {suya} metida en la de la {ajena}: no se usó")
            )
            continue
        carpeta = _duena(archivo, de_factura)
        if carpeta is not None:
            paquete.expedientes[de_factura[carpeta]].archivos.append(archivo)
            continue
        # Suelto, fuera de toda carpeta de factura. En la carpeta del gestor los
        # soportes se van acumulando así («HUS392861-MEDICAMENTOS.pdf»): si el
        # nombre dice la factura, es de ella, igual que lo entiende
        # `organizar_soportes_por_factura.py`. Aquí no se mueve: solo se lee.
        numero = factura_del_nombre(archivo.name)
        exp = paquete.expedientes.get(numero) if numero else None
        relativo = archivo.relative_to(raiz).parts
        responsable = relativo[0] if len(relativo) > 1 else ""
        if exp is None and numero and archivo.suffix.lower() == ".pdf":
            exp = paquete.expedientes[numero] = Expediente(numero, responsable)
        if exp is None:
            paquete.sin_asociar.append((archivo, "no está en la carpeta de ninguna factura"))
        elif exp.responsable != responsable:
            paquete.sin_asociar.append(
                (archivo, f"nombra la {numero}, pero está con otro responsable: no se usó")
            )
            exp.pendiente(
                f"hay un archivo suyo con otro responsable ({responsable or 'la raíz'}: "
                f"{archivo.name}): no se usó",
                inconsistencia=True,
            )
        else:
            exp.archivos.append(archivo)
            exp.sueltos.append(archivo)
    for exp in paquete.expedientes.values():
        if exp.sueltos:
            nombres = ", ".join(a.name for a in exp.sueltos)
            exp.nota_(
                f"{len(exp.sueltos)} archivo(s) estaban sueltos, fuera de la carpeta de la "
                f"factura, y se tomaron como suyos por el nombre: {nombres}"
            )
    for carpeta, error in arbol.errores:
        duena = _duena(carpeta, de_factura) or (carpeta if carpeta in de_factura else None)
        if duena is not None:
            paquete.expedientes[de_factura[duena]].pendiente(
                f"no se pudo abrir la carpeta {carpeta.name}: {error}", inconsistencia=True
            )
        else:
            paquete.sin_asociar.append((carpeta, f"no se pudo abrir la carpeta: {error}"))


def indice_por_factura(arbol: Arbol, paquete: Paquete, donde: str = "") -> dict[str, list[Path]]:
    """Factura → los archivos de esa carpeta que la nombran. Lo demás queda anotado."""
    indice: dict[str, list[Path]] = {}
    for archivo in arbol.archivos:
        numero = factura_del_nombre(archivo.name)
        if numero:
            indice.setdefault(numero, []).append(archivo)
        elif donde and not archivo.name.upper().startswith("CUADRE_SIN_ACEPTADO"):
            paquete.sin_asociar.append(
                (archivo, f"está en {donde} y su nombre no dice de qué factura es")
            )
    if donde:
        for mala, error in arbol.errores:
            paquete.sin_asociar.append((mala, f"no se pudo abrir la carpeta: {error}"))
    return indice


def leer_cuadre(ruta: Path) -> dict[str, float]:
    """Factura → lo que debe sumar su detallado sin lo aceptado (hoja CUADRE)."""
    import openpyxl

    libro = openpyxl.load_workbook(io.BytesIO(leer(ruta)), read_only=True, data_only=True)
    try:
        hoja = libro["CUADRE"] if "CUADRE" in libro.sheetnames else libro.worksheets[0]
        filas = hoja.iter_rows(values_only=True)
        encabezado = [_norm(c) for c in next(filas, ())]
        try:
            col_factura = next(i for i, c in enumerate(encabezado) if c == "FACTURA")
            col_valor = next(
                i for i, c in enumerate(encabezado) if c.startswith("DETALLADO QUE QUEDA")
            )
        except StopIteration:
            return {}
        esperado: dict[str, float] = {}
        for fila in filas:
            if len(fila) <= max(col_factura, col_valor):
                continue
            numero = factura_del_nombre(str(fila[col_factura] or ""))
            if numero and isinstance(fila[col_valor], (int, float)):
                esperado[numero] = float(fila[col_valor])
        return esperado
    finally:
        libro.close()


# Dónde deja el área el reporte con la hoja de anuladas, dentro del paquete.
CARPETA_DE_ANULADAS = "SOPORTES"
PATRON_DE_ANULADAS = "ReporteGlosasReclamPJ*.xlsx"


def leer_anuladas(ruta: Path) -> dict[str, str]:
    """Factura nueva → la factura anulada que reemplaza.

    Es la hoja «NUEVA - ANTIU» que el área deja en el `ReporteGlosasReclamPJ…`
    de la carpeta `SOPORTES` del paquete: «Número Factura nueva» contra
    «ANTIGUA FACTURA ANULADA». Con ella se sabe de cuál factura tiene que ser la
    nota crédito de cada folio. Se busca en todas las hojas la que traiga esas
    dos columnas; los números vienen con ceros («HUS0000464163»). Si el libro no
    la trae, devuelve un diccionario vacío.
    """
    import openpyxl

    libro = openpyxl.load_workbook(io.BytesIO(leer(ruta)), read_only=True, data_only=True)
    try:
        for hoja in libro.worksheets:
            filas = hoja.iter_rows(values_only=True)
            columnas: tuple[int, int] | None = None
            for _ in range(15):  # el encabezado está en los primeros renglones
                fila = next(filas, None)
                if fila is None:
                    break
                titulos = [_norm(c) for c in fila]
                # «FACT. ANTERIOR» es la anulada en la RELACION FACT. ANTERIOR del
                # 31126 (20-11-2026); en el 31112 la hoja decía «ANTIGUA FACTURA ANULADA».
                de_factura = [
                    (i, c)
                    for i, c in enumerate(titulos)
                    if ("FACTURA" in c or "FACT" in c.split()) and "DIFERENCIA" not in c
                ]
                nuevas = [i for i, c in de_factura if "NUEVA" in c]
                anuladas = [
                    i
                    for i, c in de_factura
                    if "ANULADA" in c or "ANTIGUA" in c or "ANTERIOR" in c.split()
                ]
                if nuevas and anuladas:
                    columnas = (nuevas[0], anuladas[0])
                    break
            if columnas is None:
                continue
            mapa: dict[str, str] = {}
            for fila in filas:
                if len(fila) <= max(columnas):
                    continue
                nueva = _RE_HUS.search(str(fila[columnas[0]] or "").upper())
                anulada = _RE_HUS.search(str(fila[columnas[1]] or "").upper())
                if nueva and anulada:
                    mapa[f"HUS{nueva.group(1)}"] = f"HUS{anulada.group(1)}"
            if mapa:
                return mapa
        return {}
    finally:
        libro.close()


def hallar_anuladas(soportes: Path, dada: Path | None) -> tuple[Path | None, dict[str, str]]:
    """El Excel de las anuladas y lo que dice. Si no lo dieron, el de `SOPORTES` del paquete."""
    candidatos = [dada] if dada is not None else []
    vieja = soportes.parent / CARPETA_DE_ANULADAS
    if dada is None and vieja.is_dir() and vieja != soportes:
        candidatos = sorted(p for p in vieja.glob(PATRON_DE_ANULADAS) if not p.name.startswith("~"))
    for candidato in candidatos:
        try:
            mapa = leer_anuladas(candidato)
        except Exception as e:  # noqa: BLE001 - sin la hoja se sigue, y se avisa
            logger.warning("OJO: no se pudo leer %s (%s); se sigue sin él.", candidato, e)
            continue
        if mapa:
            return candidato, mapa
        if dada is not None:
            logger.warning(
                "OJO: %s no trae la hoja de la factura nueva contra la anulada; se sigue sin ella.",
                candidato.name,
            )
    return None, {}


# ─── Qué es cada archivo de la carpeta del gestor ────────────────────────────

# Los programas con que se unen PDF. Un `…_EPICRIS.pdf` sin portada que salió
# de uno de estos es un folio unido a mano, no la epicrisis del sistema.
PROGRAMAS_QUE_UNEN = ("PDFSAM", "SAMBOX", "ILOVEPDF", "PDF24", "SEJDA", "SMALLPDF", "PDFTK")


def clasificar_fuente(ruta: Path, mirador: Mirador) -> Fuente:
    """De qué es este archivo de la carpeta del gestor.

    Un PDF que abre con el índice es un folio clínico ya unido, se llame como
    se llame. Lo demás va por el nombre que le puso el gestor. Lo que hay
    adentro solo decide cuando el nombre no dice nada (`HUS461890.pdf`): así un
    «6 OTROS.pdf» que trae una copia de la factura sigue siendo un soporte y no
    se sale del folio.
    """
    extension = ruta.suffix.lower()
    if extension == ".xml":
        return Fuente(ruta, CLASE_XML)
    if extension != ".pdf":
        return Fuente(ruta, CLASE_NO_PDF)
    datos = mirador.ver(ruta)
    if not datos.abre:
        return Fuente(ruta, CLASE_DANADO, datos)
    if datos.tiene_portada():
        grupo, _ = clasificar_con_marca("EPICRISIS.pdf")
        return Fuente(ruta, CLASE_CLINICO, datos, grupo, True)
    grupo, reconocido = clasificar_con_marca(ruta.name)
    if grupo.folio == FOLIO_FACTURA:
        return Fuente(ruta, _CLASE_POR_CLAVE[grupo.clave], datos)
    primera = datos.marcas[0] if datos.marcas else ""
    if not reconocido and primera:
        return Fuente(ruta, _CLASE_POR_CLAVE[primera], datos)
    return Fuente(ruta, CLASE_CLINICO, datos, grupo, reconocido)


def parece_union(datos: DatosPdf) -> bool:
    """¿Lo armó un programa de unir PDF (o uno de los bots del motor)?"""
    firma = f"{datos.productor} {datos.creador}".upper()
    return datos.firmado or any(p in firma for p in PROGRAMAS_QUE_UNEN)


def es_folio_sin_portada(fuente: Fuente, adentro: int = 0) -> bool:
    """¿Es un folio que alguien unió y dejó sin índice?

    Tiene que llamarse como el folio (`…_EPICRIS`, `…_SOPORTES`) o no llamarse
    como ningún soporte, y además mostrar que es una unión: o salió de un
    programa de unir PDF, o trae adentro, enteros, dos o más soportes de los
    que están sueltos en la carpeta (`adentro`). Un `…_EPICRIS.pdf` que salió
    del sistema es la epicrisis: así viene nombrada desde la radicación. Y un
    «2 HISTORIA CLINICA.pdf», aunque lo hayan unido, es el soporte que dice su
    nombre.
    """
    if fuente.datos is None or fuente.datos.tiene_portada():
        return False
    se_llama_como_el_folio = (
        fuente.grupo.clave == "EPICRISIS"
        or not fuente.reconocido
        or "SOPORTES" in _norm(fuente.ruta.stem).split()
    )
    return se_llama_como_el_folio and (parece_union(fuente.datos) or adentro >= 2)


def _dentro_de(chico: DatosPdf, grande: DatosPdf) -> bool:
    """¿Todas las páginas de `chico` están en `grande` (sin contar su portada)?

    Una página que no se pudo dibujar no se puede comparar: con una sola, el
    archivo no se da por repetido.
    """
    suyas = set(chico.cuerpo())
    if not chico.huellas or any(h.startswith("x") for h in suyas):
        return False
    faltan = suyas - set(grande.cuerpo())
    return not faltan or _estan_pieza_por_pieza(chico, grande, faltan)


def _estan_pieza_por_pieza(chico: DatosPdf, grande: DatosPdf, faltan: set[str]) -> bool:
    """Las páginas de `chico` que no aparecieron en `grande` por su dibujo, ¿están por lo que SON?

    Solo se mira dentro de un folio que armó este bot. Ahí puede haber páginas
    que se dieron por buenas pieza por pieza, porque su dibujo de control no
    salía idéntico al del original (paquete 31112, 17-11-2026). Sin esto, a la
    corrida siguiente el soporte suelto parecía no estar en el folio y volvía a
    entrar: la historia clínica quedaba dos veces. Una página solo se da por
    encontrada si en el folio hay otra que dice lo mismo y que es igual pieza
    por pieza; si algo no se puede comparar, no está.
    """
    if not grande.firmado:
        return False
    donde: dict[str, list[int]] = {}
    for lugar in range(grande.paginas_portada, min(grande.paginas, len(grande.textos))):
        donde.setdefault(grande.textos[lugar], []).append(lugar)
    buscadas: list[tuple[int, list[int]]] = []
    for lugar in range(chico.paginas_portada, min(chico.paginas, len(chico.huellas))):
        if chico.huellas[lugar] in faltan:
            candidatas = donde.get(chico.textos[lugar])
            if not candidatas:
                return False  # en el folio no hay ninguna página que diga lo mismo
            buscadas.append((lugar, candidatas))
    abiertos: list = []
    try:
        suelto = abrir_pdf(Path(chico.ruta))
        abiertos.append(suelto)
        folio = abrir_pdf(Path(grande.ruta))
        abiertos.append(folio)
        if suelto.needs_pass:
            suelto.authenticate("")
        if suelto.get_ocgs():
            return (
                False  # con capas, la página copiada no es la misma (ver las_mismas_por_contenido)
            )
        memo_suelto: dict[int, str] = {}
        memo_folio: dict[int, str] = {}
        del_folio: dict[int, dict[str, str]] = {}
        for lugar, candidatas in buscadas:
            suya = partes_de_la_pagina(suelto, lugar, memo_suelto)
            for otra in candidatas:
                if otra not in del_folio:
                    del_folio[otra] = partes_de_la_pagina(folio, otra, memo_folio)
                if del_folio[otra] == suya:
                    break
            else:
                return False
        return True
    except Exception as e:  # noqa: BLE001 - si no se puede comparar, no se da por repetido
        logger.debug("no se pudo comparar por dentro %s con %s: %s", chico.ruta, grande.ruta, e)
        return False
    finally:
        for doc in abiertos:
            doc.close()


def _va_antes(a: Fuente, b: Fuente) -> bool:
    """El orden entre dos archivos: por el nombre y, si se llaman igual, por la carpeta."""
    return (clave_orden(a.nombre), str(a.ruta)) < (clave_orden(b.nombre), str(b.ruta))


# ─── Cómo queda el folio de los soportes ─────────────────────────────────────


def _titulo(numero: int, grupo: Grupo) -> str:
    """«1.RESPUESTA A GLOSA»: el renglón de la portada, como lo escribe el área."""
    return f"{numero}.{grupo.titulo}"


def piezas_y_portada(partes: list[Parte]) -> tuple[list[Pieza], list[list]]:
    """Las piezas del folio en su orden, y los renglones de su portada.

    El orden es el de la hoja del área: respuesta a glosa, epicrisis, historia
    clínica, ayudas diagnósticas, medicamentos, notas de enfermería, insumos y
    otros. Cada grupo es UN renglón, numerado de seguido: «1.RESPUESTA A
    GLOSA», «2.HISTORIA CLINICA», «3.AYUDAS DIAGNOSTICAS». Es la portada que
    mostró Yesid el 17-11-2026, la misma de `unir_soportes_adres.py`. Los
    números que el gestor le haya puesto a sus archivos («6 OTROS») no se
    conservan: esa era la portada vieja.
    """

    def orden(parte: Parte) -> tuple:
        del_folio = parte.fuente.datos is not None and parte.fuente.datos.tiene_portada()
        return (
            parte.grupo.orden,
            0 if del_folio else 1,
            parte.desde if del_folio else 0,
            clave_orden(parte.fuente.nombre),
            str(parte.fuente.ruta),
        )

    numeros: dict[str, int] = {}
    piezas: list[Pieza] = []
    for parte in sorted(partes, key=orden):
        numero = numeros.setdefault(parte.grupo.clave, len(numeros) + 1)
        titulo = _titulo(numero, parte.grupo)
        piezas.append(Pieza(parte.fuente.ruta, parte.desde, parte.hasta, titulo))
    return piezas, entradas_de_portada(piezas)


def entradas_de_portada(piezas: list[Pieza]) -> list[list]:
    """[[«1.RESPUESTA A GLOSA», 2], [«2.HISTORIA CLINICA», 3]]: un renglón por título."""
    portadas = -(-len({p.etiqueta for p in piezas}) // RENGLONES_POR_PORTADA) or 1
    pagina = portadas + 1
    entradas: list[list] = []
    vistos: set[str] = set()
    for pieza in piezas:
        if pieza.etiqueta not in vistos:
            vistos.add(pieza.etiqueta)
            entradas.append([pieza.etiqueta, pagina])
        pagina += pieza.paginas
    return entradas


# Cómo escribieron los gestores algunos renglones de la portada vieja del
# 31112 (inventario del 17-11-2026), y a cuál renglón de la hoja del área van.
# «ORDEN MEDICA» lo numeraron con el 2, que en sus portadas es la historia clínica.
_RENGLONES_DEL_GESTOR = {
    "AYUDA DIAGNOSTICO": "AYUDAS DIAGNOSTICAS",
    "AYUDAS DIAGNOSTICO": "AYUDAS DIAGNOSTICAS",
    "AYUDA DIAGNOSTICOS": "AYUDAS DIAGNOSTICAS",
    "AYUDAS DIAGNOSTICOS": "AYUDAS DIAGNOSTICAS",
    "INTERCONSULTAS": "INTERCONSULTA",
    "ORDEN MEDICA": "HISTORIA CLINICA",
    "ORDENES MEDICAS": "HISTORIA CLINICA",
}


def partes_del_folio(exp: Expediente, folio: Fuente) -> list[Parte]:
    """Los soportes de un folio que ya unió el gestor, sacados de su índice.

    El índice dice en qué página empieza cada soporte: «2 HISTORIA CLINICA … 2»,
    «6 OTROS … 41». Con eso se sabe qué páginas son de cada uno y a qué renglón
    de la hoja del área pertenecen, y se puede armar el folio nuevo —con la
    respuesta a glosa y la portada nueva— sin la portada vieja.
    """
    datos = folio.datos
    partes: list[Parte] = []
    for i, (renglon, pagina) in enumerate(datos.portada):
        desde = datos.paginas_portada + 1 if i == 0 else pagina
        hasta = datos.portada[i + 1][1] - 1 if i + 1 < len(datos.portada) else datos.paginas
        if hasta < desde:
            continue  # dos renglones que apuntan a la misma página
        sin_numero = re.sub(r"^\d+\s*[.\-_ ]*\s*", "", renglon)
        sin_numero = _RENGLONES_DEL_GESTOR.get(_norm(sin_numero), sin_numero)
        grupo, reconocido = clasificar_con_marca(f"{sin_numero}.pdf")
        if grupo.folio == FOLIO_FACTURA:
            grupo, reconocido = GRUPO_OTROS, False
        if not reconocido:
            exp.aviso(
                f"el renglón «{renglon}» de la portada que traía {folio.nombre} no se reconoció "
                "y quedó en OTROS"
            )
        partes.append(Parte(folio, desde, hasta, grupo, reconocido, renglon))
    return partes


def _revisar_dueno(exp: Expediente, fuente: Fuente, paquete: Paquete) -> bool:
    """¿El soporte es de esta factura? False si adentro dice que es de otra.

    Se mira página por página. El documento del paciente sale del XML: una
    página que trae el de OTRO paciente del paquete y no el de esta factura es
    una hoja ajena, aunque el resto del archivo esté bien. Y un soporte que
    nombra otra factura del paquete y no esta, tampoco entra. Se prefiere
    dejar la factura pendiente a mezclar historias clínicas.
    """
    datos = fuente.datos
    if datos is None:
        return True
    de_otra = datos.es_de_otra(exp.factura)
    if de_otra & paquete.conocidas:
        fuente.uso = "no entra: nombra otra factura del paquete"
        exp.pendiente(
            f"{fuente.nombre} nombra la factura {', '.join(sorted(de_otra & paquete.conocidas))} "
            "y no esta: no se unió nada hasta que se revise",
            inconsistencia=True,
        )
        return False
    if de_otra:
        exp.aviso(f"{fuente.nombre} nombra otra factura ({', '.join(sorted(de_otra))}) y no esta")
    paciente = exp.datos_xml.paciente if exp.datos_xml else ""
    if not paciente:
        return True
    propias = 0
    ajenas: dict[str, list[int]] = {}  # documento de otro paciente → páginas
    for numero, docs in enumerate(datos.documentos, start=1):
        if paciente in docs:
            propias += 1
            continue
        for doc in docs:
            if exp.factura not in paquete.pacientes.get(doc, set()):
                ajenas.setdefault(doc, []).append(numero)
    if ajenas:
        otras = sorted({f for d in ajenas for f in paquete.pacientes.get(d, set())})
        paginas = rangos([p for ps in ajenas.values() for p in ps])
        donde = f"en la(s) página(s) {paginas} " if propias else ""
        fuente.uso = "no entra: trae hojas de otro paciente"
        exp.pendiente(
            f"{fuente.nombre} {donde}nombra al paciente de {', '.join(otras)} y no al de esta "
            "factura: no se unió nada hasta que se revise",
            inconsistencia=True,
        )
        return False
    if not propias and any(datos.con_texto) and not datos.nombra(exp.factura):
        # Si adentro dice el número de esta factura (la respuesta a glosa lo
        # dice), con eso basta para saber que es suyo.
        exp.aviso(
            f"{fuente.nombre}: no se encontró el documento del paciente ni el número de la "
            "factura en su texto (no se pudo comprobar por dentro)"
        )
    return True


def planear_clinico(exp: Expediente, paquete: Paquete, mirador: Mirador) -> None:
    """Decide cómo queda el `…_EPICRIS.pdf` de la factura.

    Siempre con la portada nueva y, si el paquete tiene carpeta de respuestas,
    con la respuesta a glosa de primera («esa va en la portada debe ir», Yesid,
    17-11-2026). Al folio que el gestor ya había unido se le quita la portada
    que traía y se le pone la nueva, con su respuesta.
    """
    clinicos = exp.clinicos()
    traida: Fuente | None = None
    if exp.respuesta is not None:
        traida = next(f for f in exp.externas if f.ruta == exp.respuesta)
        traida.datos = mirador.ver(exp.respuesta)
        if not traida.datos.abre:
            traida.uso = f"no entra: {traida.datos.error}"
            exp.pendiente(
                f"la respuesta a glosa {traida.nombre} {traida.datos.error}", inconsistencia=True
            )
            traida = None
        else:
            traida.grupo, traida.clase = GRUPO_RESPUESTA, CLASE_CLINICO
    elif paquete.respuestas is not None:
        exp.pendiente(f"no está su respuesta a glosa en la carpeta {paquete.respuestas.name}")
    todos = [*clinicos, *([traida] if traida is not None else [])]
    if not todos:
        exp.pendiente("no tiene soportes clínicos en su carpeta")
        return
    if not clinicos:
        exp.aviso(
            "en su carpeta no hay soportes clínicos: el folio lleva solo la respuesta a glosa"
        )
    if not (exp.datos_xml and exp.datos_xml.paciente):
        exp.nota_(
            "no se pudo comprobar el paciente en los soportes: no hay XML, o no trae su documento"
        )
    for fuente in todos:
        if not _revisar_dueno(exp, fuente, paquete):
            return

    folios = [f for f in clinicos if f.datos.tiene_portada()]
    for otro in folios[1:]:
        if otro.datos.cuerpo() != folios[0].datos.cuerpo():
            exp.pendiente(
                f"hay dos folios con portada distintos: {folios[0].nombre} y {otro.nombre}",
                inconsistencia=True,
            )
            return
        otro.uso = f"es igual a {folios[0].nombre}: no se repite"
    folio = folios[0] if folios else None
    exp.tenia_portada = folio is not None
    sueltos = [f for f in todos if not f.datos.tiene_portada()]
    partes: list[Parte] = []
    if folio is not None:
        adentro = {id(f) for f in sueltos if _dentro_de(f.datos, folio.datos)}
        for fuente in sueltos:
            if id(fuente) in adentro:
                fuente.uso = f"sus páginas ya están en {folio.nombre}: no se repite"
        sueltos = [f for f in sueltos if id(f) not in adentro]
        partes += partes_del_folio(exp, folio)
    vivos = _soportes_vivos(exp, sueltos)
    if vivos is None:
        return
    partes += [Parte(f, 1, f.datos.paginas, f.grupo, f.reconocido) for f in vivos]

    # Una sola respuesta a glosa, y en su renglón.
    con_respuesta = {id(p.fuente): p.fuente for p in partes if p.grupo is GRUPO_RESPUESTA}
    if len(con_respuesta) > 1:
        nombres = ", ".join(f.nombre for f in con_respuesta.values())
        exp.pendiente(
            f"hay más de una respuesta a glosa distinta ({nombres}): deje solo la que va",
            inconsistencia=True,
        )
        return
    if exp.respuesta is not None and traida is not None and not con_respuesta:
        exp.pendiente(
            f"la respuesta a glosa ya está dentro de {folio.nombre if folio else 'los soportes'}, "
            "pero no en su propio renglón: no se puede poner de primera en la portada"
        )
        return

    piezas, portada = piezas_y_portada(partes)
    titulos = {(p.ruta, p.desde): p.etiqueta for p in piezas}
    for fuente in vivos:
        fuente.uso = f"entra al folio como «{titulos[(fuente.ruta, 1)]}»"
        if not fuente.reconocido:
            exp.aviso(f"{fuente.nombre}: no se reconoció por el nombre y quedó en OTROS")
    de_mas = [f.nombre for f in vivos if f.grupo is not GRUPO_RESPUESTA]
    if folio is not None and de_mas:
        exp.aviso(
            f"además de lo que traía el folio {folio.nombre}, entraron estos soportes que "
            f"estaban sueltos y no venían en él: {', '.join(de_mas)}"
        )
    if folio is not None:
        cuerpo = [h for p in piezas for h in mirador.ver(p.ruta).huellas[p.desde - 1 : p.hasta]]
        suya = [[_norm(t), n] for t, n in folio.datos.portada]
        if suya == [[_norm(t), n] for t, n in portada] and folio.datos.cuerpo() == cuerpo:
            folio.uso = "folio ya unido, con la portada nueva y todo en su sitio: se copia igual"
            exp.plan_clinico = Plan("COPIAR", folio.ruta, portada=portada, explicacion=folio.uso)
            return
        folio.uso = (
            "folio que unió el gestor: sus soportes pasan al folio nuevo, sin la portada que traía"
        )
    exp.plan_clinico = Plan(
        "ARMAR",
        piezas=piezas,
        portada=portada,
        explicacion=f"se arma con {len(piezas)} soporte(s) y la portada nueva",
    )


def _repetidos(fuentes: list[Fuente]) -> dict[int, Fuente]:
    """De cada soporte que sobra, en cuál otro están ya todas sus páginas.

    Sobra el que cabe entero en otro más grande. Entre dos iguales sobra la
    copia: el que va después por el nombre («HC (2).pdf»).
    """
    sobran: dict[int, Fuente] = {}
    for chico in fuentes:
        for grande in fuentes:
            if grande is chico or id(grande) in sobran:
                continue
            if not _dentro_de(chico.datos, grande.datos):
                continue
            iguales = set(chico.datos.cuerpo()) == set(grande.datos.cuerpo())
            if not iguales or _va_antes(grande, chico):
                sobran[id(chico)] = grande
                break
    # Si A está en B y B está en C, lo de A está en C.
    for clave in list(sobran):
        while id(sobran[clave]) in sobran:
            sobran[clave] = sobran[id(sobran[clave])]
    return sobran


def _soportes_vivos(exp: Expediente, sueltos: list[Fuente]) -> list[Fuente] | None:
    """Los soportes sueltos que entran al folio, sin repetir ninguno.

    Devuelve None (con el motivo anotado) cuando hay un PDF unido sin índice
    que no se puede desarmar.
    """
    sobran = _repetidos(sueltos)
    vivos = [f for f in sueltos if id(f) not in sobran]

    # Un folio que alguien unió y dejó sin índice. Si los soportes sueltos lo
    # explican entero, se arma desde ellos, que es de donde sale el índice. Si
    # no, no se sabe dónde empieza cada grupo: no se le inventa la portada.
    for unido in vivos:
        adentro = [f for f in sueltos if sobran.get(id(f)) is unido]
        if not es_folio_sin_portada(unido, len(adentro)):
            continue
        exp.unido_sin_portada = True
        cubierto = set().union(*(set(f.datos.cuerpo()) for f in adentro)) if adentro else set()
        if adentro and set(unido.datos.cuerpo()) <= cubierto:
            unido.uso = "es la unión de los soportes sueltos: el folio se arma desde ellos"
            return _soportes_vivos(exp, [f for f in sueltos if f is not unido])
        if adentro:
            sobra = len(set(unido.datos.cuerpo()) - cubierto)
            motivo = (
                f"{unido.nombre} está unido sin portada y trae {sobra} página(s) que no están "
                "en los soportes sueltos"
            )
        else:
            motivo = (
                f"{unido.nombre} está unido sin portada y en la carpeta no están los soportes "
                "sueltos de los que salió"
            )
        exp.pendiente(
            f"{motivo}: no se sabe dónde empieza cada grupo. Únalo de nuevo con el índice, o "
            "deje los soportes sueltos en la carpeta"
        )
        return None
    for fuente in sueltos:
        if id(fuente) in sobran:
            fuente.uso = f"sus páginas ya están en {sobran[id(fuente)].nombre}: no se repite"
    return vivos


# ─── Cómo queda el folio de la factura ───────────────────────────────────────


def _huellas_de(datos: DatosPdf, clave: str) -> list[str]:
    return [h for c, a, b in tramos(datos) if c == clave for h in datos.huellas[a - 1 : b]]


def _total_de(datos: DatosPdf, clave: str) -> float | None:
    """El total de la orden que traen las páginas de ese renglón."""
    for c, a, b in tramos(datos):
        if c == clave:
            for total in datos.totales[a - 1 : b]:
                if total is not None:
                    return total
    return None


def _cerca(a: float | None, b: float | None) -> bool:
    """¿Los dos totales son el mismo, peso más o peso menos?"""
    return a is not None and b is not None and abs(a - b) <= 1


def _factura_base(exp: Expediente, mirador: Mirador) -> tuple[Path, DatosPdf] | None:
    """El PDF de la factura: el de la carpeta de facturas, o el de la del gestor."""
    locales = exp.de_clase(CLASE_FACTURA)
    if exp.factura_xml is not None:
        ruta, datos = exp.factura_xml, mirador.ver(exp.factura_xml)
        if not datos.abre:
            exp.pendiente(
                f"la factura {ruta.name} de la carpeta de facturas no abre: {datos.error}"
            )
            return None
    elif len({f.datos.sha1 for f in locales}) == 1:
        ruta, datos = locales[0].ruta, locales[0].datos
        exp.nota_("la factura salió de la carpeta del gestor: no está en la carpeta de facturas")
    elif locales:
        exp.pendiente(
            "no está en la carpeta de facturas y en la del gestor hay varias: no se escogió"
        )
        return None
    else:
        exp.pendiente("no está el PDF de la factura")
        return None
    de_otra = datos.es_de_otra(exp.factura)
    if de_otra:
        exp.pendiente(
            f"el PDF de la factura ({ruta.name}) nombra otra: {', '.join(sorted(de_otra))}",
            inconsistencia=True,
        )
        return None
    # Hoja por hoja: una que nombra otra factura de este paquete y no esta es de
    # la otra. En el 31112 la HUS461890 traía la representación gráfica de la
    # HUS461980 (los números se cruzan con solo cambiar dos cifras de sitio).
    ajenas = {
        numero: set(nombradas) & exp.del_paquete
        for numero, nombradas in enumerate(datos.facturas, start=1)
        if exp.factura not in nombradas and set(nombradas) & exp.del_paquete
    }
    if ajenas:
        de_cuales = ", ".join(sorted({f for otras in ajenas.values() for f in otras}))
        exp.pendiente(
            f"el PDF de la factura ({ruta.name}) trae en la(s) página(s) {rangos(sorted(ajenas))} "
            f"hojas de otra factura de este paquete ({de_cuales}): no se usó",
            inconsistencia=True,
        )
        return None
    if not any(datos.con_texto):
        exp.aviso(
            f"{ruta.name} es una imagen (no trae texto): no se pudo comprobar por dentro ni "
            "separar la representación gráfica, y el detallado quedó al final"
        )
    elif not datos.nombra(exp.factura):
        exp.aviso(f"no se pudo leer el número de factura dentro de {ruta.name}")
    cufe = exp.datos_xml.cufe if exp.datos_xml else ""
    if cufe and datos.cufes and cufe not in datos.cufes:
        exp.aviso(f"el CUFE del XML no es el que trae {ruta.name}")
    return ruta, datos


def _detallado_vigente(
    exp: Expediente, mirador: Mirador, base: DatosPdf | None
) -> tuple[Path | None, DatosPdf | None] | None:
    """El detallado que va en el folio, o None (con el motivo anotado).

    Devuelve (ruta, datos) si es un PDF aparte, o (None, None) si el vigente es
    el que la factura ya trae pegado. Se mira entre los de la carpeta de
    DETALLADOS y los que el gestor haya dejado en la suya. Si hay CUADRE, vale
    el que suma lo que dice el CUADRE: así no entra el detallado de antes de
    quitarle lo aceptado.
    """
    sueltos: list[tuple[Path, DatosPdf]] = []
    locales = [f.ruta for f in exp.de_clase(CLASE_DETALLADO)]
    for ruta in [*exp.candidatos_detallado, *locales]:
        datos = mirador.ver(ruta)
        de_otra = datos.es_de_otra(exp.factura) if datos.abre else set()
        if not datos.abre:
            exp.aviso(f"el detallado {ruta.name} no abre: {datos.error}")
        elif de_otra:
            exp.aviso(f"el detallado {ruta.name} es de otra factura: {', '.join(sorted(de_otra))}")
        elif not any(datos.huellas == d.huellas for _r, d in sueltos):
            sueltos.append((ruta, datos))
    pegado = _total_de(base, "DETALLADO") if base is not None else None
    trae_pegado = base is not None and any(c == "DETALLADO" for c, _a, _b in tramos(base))

    if exp.esperado is not None:
        cuadran = [(r, d) for r, d in sueltos if _cerca(d.total_orden, exp.esperado)]
        if len(cuadran) > 1:
            exp.aviso(
                f"hay {len(cuadran)} detallados distintos que suman lo del CUADRE: se usó "
                f"{cuadran[0][0].name}"
            )
        if cuadran:
            return cuadran[0]
        if trae_pegado and _cerca(pegado, exp.esperado):
            return None, None
        if len(sueltos) == 1 and sueltos[0][1].total_orden is None:
            exp.aviso("no se pudo leer el total del detallado para compararlo con el CUADRE")
            return sueltos[0]
        if sueltos or trae_pegado:
            sumas = [d.total_orden for _r, d in sueltos if d.total_orden is not None]
            if pegado is not None:
                sumas.append(pegado)
            dichas = ", ".join(f"${s:,.0f}" for s in sumas) or "un valor que no se pudo leer"
            en_excel = (
                ". El de sin lo aceptado está en Excel: páselo a PDF"
                if exp.detallado_en_excel
                else ""
            )
            exp.pendiente(
                f"ningún detallado en PDF suma lo del CUADRE (${exp.esperado:,.0f}); los que hay "
                f"suman {dichas}: no es el detallado sin lo aceptado{en_excel}"
            )
            return None
    elif len(sueltos) == 1:
        # Sin el CUADRE no hay con qué comprobar que sea el de sin lo aceptado.
        exp.aviso(
            "el CUADRE no trae esta factura (o no hay CUADRE): no se comprobó que el detallado "
            "sea el de sin lo aceptado"
        )
        return sueltos[0]
    elif len(sueltos) > 1:
        exp.pendiente(
            f"hay {len(sueltos)} detallados distintos y no hay CUADRE para saber cuál es el vigente"
        )
        return None
    if exp.detallado_en_excel:
        exp.pendiente("su detallado está en Excel: hay que pasarlo a PDF")
    elif trae_pegado:
        exp.pendiente(
            "no está su detallado en la carpeta de DETALLADOS: la factura trae uno pegado, pero "
            "sin el CUADRE no se puede saber si es el vigente"
        )
    else:
        exp.pendiente("no está su detallado en la carpeta de DETALLADOS")
    return None


def _notas_del_gestor(exp: Expediente, base: Path) -> tuple[Fuente, int, set[str]] | None:
    """La nota crédito que el gestor dejó al final de su folio de la factura.

    En el 31112 cada gestor armó su `…_FACTURA.pdf` así: la factura, el
    detallado, la representación gráfica y, de última, la nota crédito de la
    factura anterior (la que se anuló para volver a facturar). Esa nota nombra
    la factura vieja y no esta, y solo está ahí: por eso se toma de su folio.
    Devuelve (el folio, la página donde empieza la nota, las facturas que
    nombra), o None si no hay folio del gestor con nota.
    """
    for folio in exp.de_clase(CLASE_FACTURA):
        datos = folio.datos
        if folio.ruta == base or datos is None or not datos.abre or not datos.nombra(exp.factura):
            continue
        desde = next((a for c, a, _b in tramos(datos) if c == "NOTAS"), 0)
        if desde:
            nombradas = {f for pagina in datos.facturas[desde - 1 :] for f in pagina}
            return folio, desde, nombradas - {exp.factura}
    return None


def _extras_de_la_factura(
    exp: Expediente, mirador: Mirador, del_gestor: tuple[Fuente, int, set[str]] | None = None
) -> list[tuple[str, Fuente, DatosPdf]]:
    """La representación gráfica y las notas crédito que vienen en PDF aparte.

    Una que nombra OTRA factura no entra sin más. La nota crédito suelta es la
    excepción cuando es la misma que el gestor ya dejó en su folio: nombra la
    misma factura vieja, y entonces no se repite.
    """
    extras: list[tuple[str, Fuente, DatosPdf]] = []
    for clase, clave in ((CLASE_DIAN, "DIAN"), (CLASE_NOTA, "NOTAS")):
        for fuente in [*exp.de_clase(clase), *(f for f in exp.externas if f.clase == clase)]:
            fuente.datos = fuente.datos or mirador.ver(fuente.ruta)
            de_otra = fuente.datos.es_de_otra(exp.factura) if fuente.datos.abre else set()
            if not fuente.datos.abre:
                fuente.uso = f"no entra: {fuente.datos.error}"
                exp.aviso(f"{fuente.nombre} no abre: {fuente.datos.error}")
            elif not de_otra:
                extras.append((clave, fuente, fuente.datos))
            elif clase == CLASE_NOTA and del_gestor is not None and de_otra <= del_gestor[2]:
                fuente.uso = f"es la nota que ya trae {del_gestor[0].nombre}: no se repite"
            elif clase == CLASE_NOTA and exp.anulada and de_otra == {exp.anulada}:
                # La hoja de anuladas dice que sí es la de esta factura (HUS464163, 17-11-2026).
                extras.append((clave, fuente, fuente.datos))
                exp.nota_(
                    f"{fuente.nombre} es la nota crédito de su factura anulada ({exp.anulada}): "
                    "va al final del folio de la factura"
                )
            elif clase == CLASE_NOTA and del_gestor is not None:
                otras, suyas = ", ".join(sorted(de_otra)), ", ".join(sorted(del_gestor[2]))
                fuente.uso = f"no entra: es de la {otras} y el folio del gestor trae la de {suyas}"
                exp.aviso(
                    f"{fuente.nombre} es una nota crédito de la {otras}, y el folio que armó el "
                    f"gestor trae la de la {suyas or 'esta factura'}: no entró"
                )
            elif clase == CLASE_NOTA and exp.anulada:
                otras = ", ".join(sorted(de_otra))
                fuente.uso = f"no entra: es de la {otras} y la anulada de esta es la {exp.anulada}"
                exp.aviso(
                    f"{fuente.nombre} es una nota crédito de la {otras}, y la factura anulada de "
                    f"esta es la {exp.anulada}: no entró"
                )
            else:
                otras = ", ".join(sorted(de_otra))
                fuente.uso = f"no entra: nombra otra factura ({otras})"
                exp.pendiente(
                    f"{fuente.nombre} nombra otra factura ({otras}) y no esta: no se usó",
                    inconsistencia=True,
                )
    return extras


def planear_factura(exp: Expediente, mirador: Mirador) -> None:
    """Decide cómo queda el `…_FACTURA.pdf`.

    El orden es el del área: la factura, el detallado, la representación
    gráfica de la DIAN y las notas crédito. Las páginas del PDF de la factura
    quedan en el orden en que vienen; lo único que cambia de sitio es el
    detallado, que va de segundo. Si la factura trae pegado un detallado que
    no es el vigente, en su lugar va el vigente (así lo hace desde siempre
    `unir_soportes_adres.py`: «el archivo aparte manda»).
    """
    base = _factura_base(exp, mirador)
    vigente = _detallado_vigente(exp, mirador, base[1] if base else None)
    if base is None or vigente is None:
        return
    ruta, datos = base
    det_ruta, det_datos = vigente

    partes = tramos(datos)
    pegado = _huellas_de(datos, "DETALLADO")
    if det_datos is None:
        pegado_vigente = True
    else:
        pegado_vigente = bool(pegado) and (
            pegado == det_datos.huellas
            or _cerca(_total_de(datos, "DETALLADO"), det_datos.total_orden)
        )
    en_folio = datos if pegado_vigente else det_datos
    exp.detallado_visto = det_ruta
    exp.detallado, exp.detallado_pegado = (None if pegado_vigente else det_ruta), pegado_vigente
    exp.detallado_con_marca = "DETALLADO" in en_folio.marcas
    if det_datos is not None and not exp.detallado_con_marca and any(det_datos.con_texto):
        exp.aviso(f"{det_ruta.name} no dice «DETALLADO DE FACTURA»: revise que sí sea el detallado")
    if det_datos is not None and not det_datos.nombra(exp.factura):
        exp.aviso(f"no se pudo leer el número de factura dentro de {det_ruta.name}")

    # Las piezas, en su orden: la factura, el detallado y lo demás como viene.
    piezas = [Pieza(ruta, a, b, c) for c, a, b in partes if c == "FACTURA"]
    if pegado_vigente:
        piezas += [Pieza(ruta, a, b, c) for c, a, b in partes if c == "DETALLADO"]
    else:
        piezas.append(Pieza(det_ruta, 1, det_datos.paginas, "DETALLADO"))
    piezas += [Pieza(ruta, a, b, c) for c, a, b in partes if c not in ("FACTURA", "DETALLADO")]
    if pegado and not pegado_vigente:
        exp.nota_(
            f"{ruta.name} traía pegado un detallado que no es el vigente: en el folio va el "
            f"vigente ({det_ruta.name})"
        )
    elif pegado_vigente and det_ruta is not None:
        exp.nota_("la factura ya trae adentro el detallado vigente: no se le agregó otro")
    elif pegado_vigente:
        exp.nota_("el detallado vigente es el que la factura ya trae adentro")

    ya = set(datos.huellas) | (set(det_datos.huellas) if det_datos else set())
    del_gestor = _notas_del_gestor(exp, ruta)
    ajena: tuple[Fuente, int, set[str]] | None = None
    if (
        del_gestor is not None
        and exp.anulada
        and del_gestor[2]
        and exp.anulada not in del_gestor[2]
    ):
        # La nota que trae el folio es de OTRA factura anulada: no es la de esta. Pasó de
        # verdad: la HUS462372 traía la nota de la anulada de la HUS461861 (17-11-2026).
        ajena, del_gestor = del_gestor, None
    if del_gestor is not None:
        folio, desde, nombradas = del_gestor
        # Hoja por hoja (17-11-2026). La que nombra otra factura del paquete y no esta
        # es de esa otra factura, y frena: así venía la hoja 18 de la HUS462678, de la
        # HUS465872. La que nombra esta y además otra es un documento de esta que
        # menciona la otra, y entra: la nota de lo aceptado de la HUS462496 copia la
        # respuesta a una glosa que habla de la HUS464255.
        ajenas: list[tuple[int, set[str]]] = []
        mencionadas: set[str] = set()
        for numero in range(desde, folio.datos.paginas + 1):
            suyas = (
                set(folio.datos.facturas[numero - 1])
                if numero <= len(folio.datos.facturas)
                else set()
            )
            otras = suyas & exp.del_paquete
            if otras and exp.factura in suyas:
                mencionadas |= otras
            elif otras:
                ajenas.append((numero, otras))
        if ajenas:
            todas = ", ".join(sorted({f for _n, o in ajenas for f in o}))
            hojas = ", ".join(str(n) for n, _o in ajenas)
            donde = f"en la hoja {hojas}" if len(ajenas) == 1 else f"en las hojas {hojas}"
            exp.pendiente(
                f"la nota crédito que trae {folio.nombre} nombra otra factura de este paquete "
                f"({todas}) y no esta, {donde}: no se usó",
                inconsistencia=True,
            )
            return
        if mencionadas:
            exp.aviso(
                f"la nota crédito que trae {folio.nombre} nombra también la "
                f"{', '.join(sorted(mencionadas))}, en una hoja que nombra esta factura: es de "
                "esta y la menciona, así que entró"
            )
        piezas.append(Pieza(folio.ruta, desde, folio.datos.paginas, "NOTAS"))
        ya |= set(folio.datos.huellas[desde - 1 :])
        de_cual = f", que nombra la {', '.join(sorted(nombradas))}" if nombradas else ""
        if exp.anulada and exp.anulada in nombradas:
            de_cual += " (es su factura anulada, según la hoja de anuladas)"
        exp.nota_(
            f"la nota crédito sale del folio que armó el gestor ({folio.nombre}, páginas "
            f"{rangos(list(range(desde, folio.datos.paginas + 1)))}){de_cual}"
        )
    for clave, fuente, sus_datos in _extras_de_la_factura(exp, mirador, del_gestor):
        if set(sus_datos.huellas) <= ya:
            fuente.uso = fuente.uso or "sus páginas ya están en la factura: no se repite"
            continue
        ya |= set(sus_datos.huellas)
        piezas.append(Pieza(fuente.ruta, 1, sus_datos.paginas, clave))
        fuente.uso = "entra al folio de la factura"
    # Con la hoja de anuladas se sabe de cuál factura tiene que ser la nota crédito.
    trae_nota = any(p.etiqueta == "NOTAS" for p in piezas)
    if ajena is not None:
        # Una nota de otra factura no entra («No incorporar soportes de una factura a otra»):
        # el folio va con la suya si está suelta en la carpeta, y si no, sin nota.
        dicho = (
            f"la nota crédito que traía {ajena[0].nombre} es de la "
            f"{', '.join(sorted(ajena[2]))}, y la factura anulada de esta es la {exp.anulada}"
        )
        if trae_nota:
            exp.aviso(f"{dicho}: en el folio va la suya")
        else:
            exp.sin_nota = True
            exp.aviso(
                f"{dicho}: no entró, y el folio de la factura va sin nota crédito. Si aparece la "
                "suya, déjela en la carpeta de la factura y corra otra vez"
            )
    elif exp.anulada and not trae_nota:
        exp.sin_nota = True
        exp.aviso(
            f"no trae la nota crédito de su factura anulada ({exp.anulada}): el folio de la "
            "factura va sin ella"
        )
    explicacion = " + ".join(dict.fromkeys(p.etiqueta for p in piezas))

    # ¿Ya hay un PDF que trae exactamente eso? Entonces se copia igual, sin rearmar.
    sin_detallado = [
        h
        for p in piezas
        if p.etiqueta != "DETALLADO"
        for h in mirador.ver(p.ruta).huellas[p.desde - 1 : p.hasta]
    ]
    antes = sum(p.paginas for p in piezas[: _posicion_del_detallado(piezas)])
    vale = det_datos.total_orden if det_datos else _total_de(datos, "DETALLADO")
    locales = exp.de_clase(CLASE_FACTURA)
    # Lo que se armaría, hoja por hoja. Un PDF que ya es exactamente eso es el
    # folio, y no hay más que mirar. Hace falta decirlo así porque el detallado
    # entra ENTERO, también su última hoja cuando ya no trae la marca (el total
    # lo cerró en la anterior): al releer el folio, esa hoja no cuenta como
    # detallado, y el folio que el mismo bot había armado no se reconocía
    # (HUS468465, paquete 31112, 17-11-2026).
    planeado = [h for p in piezas for h in mirador.ver(p.ruta).huellas[p.desde - 1 : p.hasta]]
    armado = next(
        (
            f
            for f in locales
            if (f.datos.abre and f.datos.huellas == planeado)
            or _es_el_folio(f.datos, sin_detallado, antes, en_folio, vale, exp.esperado)
            or _es_el_que_armo_el_bot(f, piezas, mirador)
        ),
        None,
    )
    for local in locales:
        if local is armado:
            local.uso = "folio de la factura ya armado, con el detallado vigente: se copia igual"
        elif armado is not None:
            local.uso = f"no hizo falta: el folio ya armado es {armado.nombre}"
        elif local.ruta == ruta:
            local.uso = "es la factura: de aquí se arma el folio"
        elif del_gestor is not None and local is del_gestor[0]:
            local.uso = (
                "folio que armó el gestor: de aquí sale la nota crédito; lo demás se arma de "
                "nuevo, con el detallado vigente"
            )
        elif ajena is not None and local is ajena[0]:
            local.uso = (
                f"trae la nota crédito de la {', '.join(sorted(ajena[2]))}, que no es la de su "
                f"factura anulada ({exp.anulada}): se arma de nuevo, sin ella"
            )
        elif local.datos.huellas == datos.huellas:
            local.uso = "es la misma factura de la carpeta de facturas"
        elif set(_huellas_de(datos, "FACTURA")) <= set(local.datos.huellas):
            local.uso = (
                "trae la factura, pero no el detallado vigente en su sitio: se arma de nuevo"
            )
            exp.nota_(f"{local.nombre} no traía el detallado vigente en su sitio: se armó de nuevo")
        else:
            local.uso = (
                "no es igual a la de la carpeta de facturas: se usó la de la carpeta de facturas"
            )
            # Lo normal es que sea el folio que armó el gestor, con otro detallado.
            if local.datos.nombra(exp.factura):
                exp.nota_(f"{local.nombre} se armó de nuevo desde la carpeta de facturas")
            else:
                exp.aviso(f"{local.nombre} no es igual a la factura de la carpeta de facturas")
    if armado is not None:
        exp.tenia_factura_completa = True
        exp.detallado, exp.detallado_pegado = None, True
        exp.plan_factura = Plan("COPIAR", armado.ruta, explicacion=armado.uso)
        return
    entera = [n for p in piezas if p.ruta == ruta for n in range(p.desde, p.hasta + 1)]
    if all(p.ruta == ruta for p in piezas) and entera == list(range(1, datos.paginas + 1)):
        exp.plan_factura = Plan(
            "COPIAR", ruta, explicacion="la factura ya trae todo en su orden: se copia igual"
        )
        return
    exp.plan_factura = Plan("ARMAR", piezas=piezas, explicacion=explicacion)


def _posicion_del_detallado(piezas: list[Pieza]) -> int:
    return next((i for i, p in enumerate(piezas) if p.etiqueta == "DETALLADO"), len(piezas))


def _es_el_que_armo_el_bot(fuente: Fuente, piezas: list[Pieza], mirador: Mirador) -> bool:
    """¿Es el folio que este bot armó con estas mismas piezas, aunque alguna hoja no
    salga igual en el dibujo de control?

    Al armar, una hoja cuyo dibujo no sale idéntico al del original se da por
    buena si es la misma pieza por pieza. En la corrida siguiente ese folio, ya
    publicado, no era «igual» al plan por el dibujo, y se armaba y se publicaba
    otra vez, cada vez (paquete 31112, 17-11-2026). Aquí se hace la misma
    comprobación del armado: las mismas hojas, en su orden, con el mismo texto, y
    las que no salen iguales en el dibujo, iguales pieza por pieza.
    """
    datos = fuente.datos
    if datos is None or not datos.abre or not datos.firmado:
        return False
    lugares = [(p.ruta, n) for p in piezas for n in range(p.desde, p.hasta + 1)]
    if datos.paginas != len(lugares) or len(datos.textos) != len(lugares):
        return False
    malas: list[tuple[int, Path, int, bool]] = []
    for lugar, (ruta, numero) in enumerate(lugares):
        suyo = mirador.ver(ruta)
        if numero > len(suyo.textos) or datos.textos[lugar] != suyo.textos[numero - 1]:
            return False
        if datos.huellas[lugar] != suyo.huellas[numero - 1]:
            malas.append((lugar, ruta, numero, True))
    if not malas:
        return True
    mismas, _cambia = las_mismas_por_contenido(fuente.ruta, malas)
    return len(mismas) == len(malas)


def _es_el_folio(
    candidato: DatosPdf,
    sin_detallado: list[str],
    antes: int,
    vigente: DatosPdf,
    vale: float | None,
    esperado: float | None,
) -> bool:
    """¿Este PDF ya es el folio de la factura, con el detallado vigente de segundo?

    Tiene que traer las mismas páginas que se iban a armar, en el mismo orden,
    y su detallado en el mismo sitio. El detallado puede ser el mismo PDF de la
    carpeta de DETALLADOS, o uno que sume lo mismo (lo que dice el CUADRE).
    """
    if not candidato.abre:
        return False
    cortes = [(a, b) for c, a, b in tramos(candidato) if c == "DETALLADO"]
    if not cortes or cortes[0][0] - 1 != antes:
        return False
    desde, hasta = cortes[0][0], cortes[-1][1]
    if any(c != "DETALLADO" for c, a, b in tramos(candidato) if desde <= a and b <= hasta):
        return False
    resto = candidato.huellas[: desde - 1] + candidato.huellas[hasta:]
    if resto != sin_detallado:
        return False
    suyo = candidato.huellas[desde - 1 : hasta]
    total = next((t for t in candidato.totales[desde - 1 : hasta] if t is not None), None)
    return (
        suyo == _huellas_de(vigente, "DETALLADO")
        or suyo == vigente.huellas
        or _cerca(total, esperado)
        or (esperado is None and _cerca(total, vale))
    )


# ─── Recorrer el paquete ─────────────────────────────────────────────────────


def _escoger_xml(exp: Expediente) -> None:
    """El XML de la factura: el de la carpeta de facturas, o el del gestor.

    Al lado puede haber otros XML que no son el de la factura. Ninguno se copia
    al expediente, y de cada uno se dice qué es, porque no todos son un error:

    - la nota crédito (o débito) de ESTA factura, o una respuesta sobre ella (la
      validación de la DIAN, un acuse de recibo): se anota y se sigue;
    - una nota o una respuesta sobre OTRA factura del hospital: queda pendiente;
    - el documento de otra empresa (la factura del proveedor que el gestor dejó
      de soporte): se avisa y se sigue;
    - otra factura del mismo hospital, o algo que no se pudo reconocer: la
      factura queda pendiente, porque eso sí es una carpeta revuelta.
    """
    de_facturas = exp.de_origen(ORIGEN_FACTURAS, (".xml",))
    del_gestor = [
        Fuente(a, CLASE_XML)
        for a in exp.archivos
        if a.suffix.lower() == ".xml" and factura_del_nombre(a.name) in ("", exp.factura)
    ]
    buenos: dict[str, list[tuple[Fuente, DatosXml]]] = {"facturas": [], "gestor": []}
    otros: list[tuple[Fuente, DatosXml]] = []
    for donde, fuentes in (("facturas", de_facturas), ("gestor", del_gestor)):
        for fuente in fuentes:
            datos = exp.xml_vistos[str(fuente.ruta)] = mirar_xml(fuente.ruta)
            if datos.error.startswith("no se pudo leer"):
                fuente.uso = datos.uso = f"no se usó: {datos.error}"
                exp.pendiente(f"el XML {fuente.nombre} {datos.error}", inconsistencia=True)
            elif datos.factura == exp.factura and datos.tipo not in XML_SOBRE_OTRO:
                buenos[donde].append((fuente, datos))
            else:
                otros.append((fuente, datos))
    _el_xml_de_la_factura(exp, buenos)
    for fuente, datos in otros:
        que = describir_xml(datos)
        sobre = datos.referida if datos.tipo in XML_SOBRE_OTRO else ""
        if sobre == exp.factura:
            fuente.uso = datos.uso = f"es {que}: no es el XML de la factura, no se copia"
            if datos.tipo in XML_NOTAS and datos.factura not in exp.notas_en_xml:
                exp.notas_en_xml.append(datos.factura)
            exp.nota_(f"en su carpeta está el XML de {que}")
        elif factura_del_nombre(sobre):
            # Es sobre OTRA factura del hospital: la carpeta está revuelta.
            fuente.uso = datos.uso = f"no es de esta factura (es {que}): no se usó"
            exp.pendiente(
                f"el XML {fuente.nombre} no es de esta factura: es {que}", inconsistencia=True
            )
        elif exp.datos_xml is not None and _de_otro_emisor(datos, exp.datos_xml):
            if es_del_proveedor(fuente.ruta):
                fuente.uso = datos.uso = f"es {que}: la factura del proveedor, se copia tal cual"
                exp.nota_(f"{fuente.nombre} es {que}")
                continue
            fuente.uso = datos.uso = f"es {que}: no es el XML de la factura, no se copia"
            exp.aviso(
                f"el XML {fuente.nombre} no es el de la factura: es {que}. No se copió al "
                "expediente"
            )
        else:
            fuente.uso = datos.uso = f"no es el XML de esta factura (es {que}): no se usó"
            exp.pendiente(
                f"el XML {fuente.nombre} no es el de esta factura: es {que}", inconsistencia=True
            )


def _de_otro_emisor(datos: DatosXml, propio: DatosXml) -> bool:
    """¿Lo expidió otra empresa? Solo si los dos XML dicen su NIT y no es el mismo."""
    return bool(
        datos.nit_emisor
        and propio.nit_emisor
        and not _mismo_nit(datos.nit_emisor, propio.nit_emisor)
    )


def _el_xml_de_la_factura(
    exp: Expediente, buenos: dict[str, list[tuple[Fuente, DatosXml]]]
) -> None:
    """Entre los XML que sí son de la factura, el que se copia."""
    for donde in ("facturas", "gestor"):
        distintos = {d.sha1 for _f, d in buenos[donde]}
        if len(distintos) > 1:
            exp.pendiente(
                f"hay {len(distintos)} XML distintos de esta factura: no se escogió ninguno",
                inconsistencia=True,
            )
            return
    if buenos["facturas"]:
        fuente, exp.datos_xml = buenos["facturas"][0]
        exp.xml = fuente.ruta
        fuente.uso = "es el XML de la factura: se copia tal cual"
        if buenos["gestor"] and buenos["gestor"][0][1].sha1 != exp.datos_xml.sha1:
            exp.aviso("el XML de la carpeta del gestor no es igual al de la carpeta de facturas")
    elif buenos["gestor"]:
        fuente, exp.datos_xml = buenos["gestor"][0]
        exp.xml = fuente.ruta
        exp.nota_("el XML salió de la carpeta del gestor: no está en la carpeta de facturas")
    else:
        exp.pendiente("no está el XML de la factura")


def _escoger_factura(exp: Expediente, mirador: Mirador) -> None:
    """Qué es cada PDF de la carpeta de facturas que nombra esta factura.

    Manda la palabra FACTURA del nombre (`680010079201_HUS461890_FACTURA.pdf`):
    al lado vive el `…_INFOPOL.pdf` de la póliza, que no es la factura. Si
    ninguno trae la palabra, se mira adentro. La representación gráfica, la
    nota crédito o el detallado que estén ahí también se aprovechan.
    """
    candidatos = [
        f for f in exp.de_origen(ORIGEN_FACTURAS, (".pdf",)) if f.clase != CLASE_PROVEEDOR
    ]
    por_clave: dict[str, list[Fuente]] = {}
    sin_nombre: list[Fuente] = []
    for fuente in candidatos:
        grupo, _reconocido = clasificar_con_marca(fuente.nombre)
        if grupo.folio == FOLIO_FACTURA:
            por_clave.setdefault(grupo.clave, []).append(fuente)
        else:
            sin_nombre.append(fuente)
    if "FACTURA" not in por_clave:
        for fuente in sin_nombre:
            fuente.datos = mirador.ver(fuente.ruta)
            primera = fuente.datos.marcas[0] if fuente.datos.abre and fuente.datos.marcas else ""
            if primera:
                por_clave.setdefault(primera, []).append(fuente)
    for clave, fuentes in por_clave.items():
        for fuente in fuentes:
            fuente.clase = _CLASE_POR_CLAVE[clave]
    for fuente in candidatos:
        if fuente.clase not in _CLASE_POR_CLAVE.values():
            fuente.clase = CLASE_OTRO
            fuente.uso = "no es la factura: no entra a ningún folio"
            if "INFOPOL" in _norm(fuente.nombre):
                fuente.uso = "es la póliza, no es la factura: no entra a ningún folio"
                continue
            # Lo que no se usa no se calla: puede ser un documento con otro nombre.
            fuente.datos = fuente.datos or mirador.ver(fuente.ruta)
            exp.aviso(
                f"{fuente.nombre} está en la carpeta de facturas y no entró a ningún folio: "
                f"{_lo_que_parece(fuente.datos)}"
            )
    facturas = por_clave.get("FACTURA", [])
    for fuente in facturas:
        fuente.datos = mirador.ver(fuente.ruta)
    if len({f.datos.sha1 for f in facturas}) > 1:
        exp.pendiente(
            f"hay {len(facturas)} PDF distintos de la factura en la carpeta de facturas",
            inconsistencia=True,
        )
    elif facturas:
        exp.factura_xml = facturas[0].ruta
        facturas[0].uso = "es la factura: de aquí se arma el folio"
        for copia in facturas[1:]:
            copia.uso = f"es una copia de {facturas[0].nombre}: no hace falta"
    exp.candidatos_detallado.extend(f.ruta for f in por_clave.get("DETALLADO", []))


def _lo_que_parece(datos: DatosPdf) -> str:
    """Lo que se alcanza a ver de un PDF que no se usó, para que el auditor decida."""
    if not datos.abre:
        return f"no abre ({datos.error})"
    paginas = f"{datos.paginas} página(s)"
    if not any(datos.con_texto):
        return f"{paginas}, sin texto (es una imagen): mírelo"
    dice = {
        "FACTURA": "dice «factura electrónica de venta»",
        "DETALLADO": "dice «detallado de factura»",
        "DIAN": "dice «representación gráfica»",
        "NOTAS": "dice «nota crédito»",
    }.get(datos.marcas[0] if datos.marcas else "", "no se reconoce qué es")
    return f"{paginas}, {dice}: mírelo"


def _escoger_respuesta(exp: Expediente, mirador: Mirador) -> None:
    """La respuesta a glosa de la factura, entre los PDF de la carpeta de respuestas.

    Es el `RTA_ADRES_HUS######.pdf` que arma el motor. Manda el nombre; si
    ninguno se llama así, vale el PDF que nombre la factura. Si hay dos
    distintos no se adivina cuál va.
    """
    todos = exp.de_origen(ORIGEN_RESPUESTAS, (".pdf",))
    con_nombre = [f for f in todos if clasificar_con_marca(f.nombre)[0] is GRUPO_RESPUESTA]
    candidatas = con_nombre or todos
    for fuente in candidatas:
        fuente.datos = mirador.ver(fuente.ruta)
    distintas = {f.datos.sha1 for f in candidatas}
    if len(distintas) > 1:
        nombres = ", ".join(f.nombre for f in candidatas)
        exp.pendiente(
            f"en la carpeta de respuestas hay {len(distintas)} respuestas a glosa distintas de "
            f"esta factura ({nombres}): no se escogió ninguna",
            inconsistencia=True,
        )
        return
    if candidatas:
        exp.respuesta = candidatas[0].ruta
        for copia in candidatas[1:]:
            copia.uso = f"es una copia de {candidatas[0].nombre}: no hace falta"


def es_del_proveedor(ruta: Path) -> bool:
    """¿Es la factura del proveedor del material? `680010079201_HUS462319_FACOSTE.pdf` o `.xml`."""
    return ruta.suffix.lower() in (".pdf", ".xml") and MARCA_PROVEEDOR in _norm(ruta.stem).split()


def _apartar_lo_del_proveedor(exp: Expediente) -> None:
    """Los `…_FACOSTE` de la carpeta de facturas: se copian tal cual, no entran a ningún folio."""
    for fuente in exp.de_origen(ORIGEN_FACTURAS):
        if es_del_proveedor(fuente.ruta):
            fuente.clase = CLASE_PROVEEDOR
            fuente.uso = "es la factura del proveedor (FACOSTE): se copia tal cual"
            _sumar_del_proveedor(exp, fuente.ruta)


def _sumar_del_proveedor(exp: Expediente, ruta: Path) -> None:
    if any(r.name.lower() == ruta.name.lower() for r in exp.del_proveedor):
        exp.aviso(f"hay dos {ruta.name}: se copió el de la carpeta de facturas")
        return
    exp.del_proveedor.append(ruta)


def _clasificar_lo_del_gestor(exp: Expediente, mirador: Mirador) -> None:
    """Mira cada archivo de la carpeta del gestor y anota lo que no puede entrar."""
    imagenes: list[str] = []
    for archivo in exp.archivos:
        otra = factura_del_nombre(archivo.name)
        if otra in ("", exp.factura) and es_del_proveedor(archivo):
            uso = "es la factura del proveedor (FACOSTE): se copia tal cual"
            exp.fuentes.append(Fuente(archivo, CLASE_PROVEEDOR, uso=uso))
            _sumar_del_proveedor(exp, archivo)
            continue
        if otra and otra != exp.factura:
            exp.fuentes.append(
                Fuente(archivo, CLASE_OTRA_FACTURA, uso=f"su nombre dice {otra}: no entra")
            )
            exp.pendiente(
                f"{archivo.name} está en la carpeta de esta factura, pero su nombre dice "
                f"{otra}: no se usó",
                inconsistencia=True,
            )
            continue
        fuente = clasificar_fuente(archivo, mirador)
        exp.fuentes.append(fuente)
        extension = archivo.suffix.lower()
        if fuente.clase == CLASE_DANADO:
            fuente.uso = f"no entra: {fuente.datos.error}"
            exp.pendiente(f"{archivo.name} {fuente.datos.error}", inconsistencia=True)
        elif fuente.clase == CLASE_NO_PDF and extension in _IMAGENES:
            fuente.uso = "es una imagen: no entra al folio mientras no se pase a PDF"
            imagenes.append(archivo.name)
        elif fuente.clase == CLASE_NO_PDF:
            fuente.uso = "no es un PDF: no entra al folio"
            if extension not in _NO_SON_SOPORTE:
                exp.aviso(f"{archivo.name} no es un PDF: no entró a ningún folio")
    if imagenes:
        with del_lado(exp, LADO_SOPORTES):
            exp.pendiente(
                f"{len(imagenes)} soporte(s) en imagen no entraron al folio "
                f"({', '.join(imagenes)}): páselos a PDF"
            )


def inventariar(
    soportes: Path,
    facturas_xml: Path | None,
    detallados: Path | None,
    zona: Zona | None = None,
    respuestas: Path | None = None,
    notas: Path | None = None,
    cuadre: Path | None = None,
    anuladas: Path | None = None,
) -> tuple[Paquete, Mirador]:
    """Recorre las carpetas, mira cada archivo y decide el plan de cada factura."""
    paquete = Paquete(soportes, facturas_xml, detallados, respuestas=respuestas)
    recorrer_soportes(soportes, recorrer(soportes), paquete)

    def arbol_de(carpeta: Path | None) -> Arbol:
        return recorrer(carpeta) if carpeta is not None else Arbol()

    arbol_detallados = arbol_de(detallados)
    de_facturas = indice_por_factura(arbol_de(facturas_xml), paquete, "la carpeta de facturas")
    de_detallados = indice_por_factura(arbol_detallados, paquete, "la carpeta de detallados")
    de_respuestas = indice_por_factura(arbol_de(respuestas), paquete)
    de_notas = indice_por_factura(arbol_de(notas), paquete)

    if cuadre is None:
        hallados = [
            a
            for a in arbol_detallados.archivos
            if a.name.upper().startswith("CUADRE_SIN_ACEPTADO") and a.suffix.lower() == ".xlsx"
        ]
        cuadre = hallados[-1] if hallados else None
        if len(hallados) > 1:
            logger.warning(
                "OJO: hay %d CUADRE_SIN_ACEPTADO en la carpeta de detallados; se usó %s. Si no "
                "es ese, diga cuál con --cuadre.",
                len(hallados),
                cuadre.name,
            )
    esperado: dict[str, float] = {}
    if cuadre is not None:
        try:
            esperado = leer_cuadre(cuadre)
            paquete.cuadre = cuadre
            logger.info("CUADRE     : %s (%d facturas)", cuadre, len(esperado))
        except Exception as e:  # noqa: BLE001 - sin CUADRE se sigue, y se avisa
            logger.warning("OJO: no se pudo leer el CUADRE %s (%s); se sigue sin él.", cuadre, e)
    else:
        logger.info("CUADRE     : (no hay) — sin él no se sabe cuál detallado es el vigente")
    paquete.anuladas, de_anuladas = hallar_anuladas(soportes, anuladas)
    if paquete.anuladas is not None:
        logger.info("Anuladas   : %s (%d facturas)", paquete.anuladas, len(de_anuladas))
    else:
        logger.info("Anuladas   : (no hay) — no se comprueba de cuál factura es cada nota crédito")

    for numero, archivos in de_detallados.items():
        if any(a.suffix.lower() in (".pdf", *_EXCEL) for a in archivos):
            paquete.expedientes.setdefault(numero, Expediente(factura=numero))
    paquete.solo_en_facturas = sorted(set(de_facturas) - set(paquete.expedientes))
    paquete.conocidas = {*paquete.expedientes, *de_facturas, *de_detallados}

    # Lo de las otras carpetas, y los XML: de ahí sale el documento de cada paciente.
    for numero, exp in sorted(paquete.expedientes.items()):
        for origen, indice in (
            (ORIGEN_FACTURAS, de_facturas),
            (ORIGEN_DETALLADOS, de_detallados),
            (ORIGEN_RESPUESTAS, de_respuestas),
            (ORIGEN_NOTAS, de_notas),
        ):
            for ruta in indice.get(numero, []):
                extension = ruta.suffix.lower()
                clase = CLASE_XML if extension == ".xml" else CLASE_OTRO
                if origen == ORIGEN_NOTAS and extension == ".pdf":
                    clase = CLASE_NOTA
                exp.externas.append(Fuente(ruta, clase, origen=origen, uso="no se usó"))
        with del_lado(exp, LADO_FACTURA):
            _escoger_xml(exp)
        if exp.datos_xml and exp.datos_xml.paciente:
            paquete.pacientes.setdefault(exp.datos_xml.paciente, set()).add(numero)
    for suyas in paquete.pacientes.values():
        for numero in suyas if len(suyas) > 1 else ():
            otras = ", ".join(sorted(suyas - {numero}))
            paquete.expedientes[numero].nota_(
                f"el mismo paciente tiene otra factura en el paquete ({otras}): el documento "
                "no distingue los soportes de una y otra"
            )

    mirador = Mirador(
        zona,
        frozenset(paquete.pacientes),
        frozenset(n.removeprefix("HUS") for n in paquete.conocidas),
    )
    total = len(paquete.expedientes)
    for n, (numero, exp) in enumerate(sorted(paquete.expedientes.items()), start=1):
        logger.info("  [%d/%d] %s %s", n, total, numero, exp.responsable)
        exp.del_paquete = frozenset(paquete.conocidas - {numero})
        exp.anulada = de_anuladas.get(numero, "")
        try:
            _planear(exp, paquete, mirador, esperado.get(numero))
        except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
            logger.warning("  %s: no se pudo revisar (%s)", numero, e)
            exp.pendiente(f"no se pudo revisar: {explicar_error(e)}", inconsistencia=True)
        exp.estado_inicial = estado_inicial(exp)
        if n % 10 == 0:
            mirador.guardar()  # si la corrida se corta, lo ya mirado no se pierde
    mirador.guardar()
    return paquete, mirador


def _planear(exp: Expediente, paquete: Paquete, mirador: Mirador, esperado: float | None) -> None:
    """Todo lo de UNA factura: qué hay, qué es cada cosa y cómo quedan sus folios."""
    numero = exp.factura
    if not exp.carpetas and not exp.archivos:
        exp.pendiente("no tiene carpeta de soportes", inconsistencia=True)
    _apartar_lo_del_proveedor(exp)
    _clasificar_lo_del_gestor(exp, mirador)
    if exp.del_proveedor:
        nombres = ", ".join(r.name for r in exp.del_proveedor)
        exp.nota_(f"lleva la factura del proveedor, copiada tal cual: {nombres}")
    for ruta in [*exp.archivos, *(f.ruta for f in exp.de_origen(ORIGEN_FACTURAS))]:
        exp.prefijo = exp.prefijo or prefijo_del_nombre(ruta.name, numero)
    with del_lado(exp, LADO_FACTURA):
        _escoger_factura(exp, mirador)
    for fuente in exp.de_origen(ORIGEN_DETALLADOS):
        extension = fuente.ruta.suffix.lower()
        if extension == ".pdf":
            fuente.clase = CLASE_DETALLADO
            exp.candidatos_detallado.append(fuente.ruta)
        elif extension in _EXCEL:
            fuente.clase, fuente.uso = "DETALLADO EN EXCEL", "en el folio va su PDF, no el Excel"
    exp.detallado_en_excel = not exp.candidatos_detallado and any(
        f.ruta.suffix.lower() in _EXCEL for f in exp.de_origen(ORIGEN_DETALLADOS)
    )
    exp.esperado = esperado
    with del_lado(exp, LADO_SOPORTES):
        _escoger_respuesta(exp, mirador)
        if exp.carpetas or exp.archivos:
            planear_clinico(exp, paquete, mirador)
    with del_lado(exp, LADO_FACTURA):
        planear_factura(exp, mirador)
    detallados = [f for f in exp.externas if f.clase == CLASE_DETALLADO]
    for fuente in [*detallados, *exp.de_clase(CLASE_DETALLADO)]:
        if exp.detallado is not None and fuente.ruta == exp.detallado:
            fuente.uso = "es el detallado vigente: entra al folio de la factura"
        elif exp.detallado_pegado and fuente.ruta == exp.detallado_visto:
            fuente.uso = (
                "es el detallado vigente, pero la factura ya lo trae adentro: no hizo falta"
            )
        elif exp.detallado is not None or exp.detallado_pegado:
            fuente.uso = "no es el detallado vigente: no se usó"
        else:
            fuente.uso = fuente.uso or "no se usó"
    for fuente in exp.de_clase(CLASE_PROVEEDOR):
        visto = exp.xml_vistos.get(str(fuente.ruta))
        if visto is not None and visto.uso:
            fuente.uso = visto.uso
    for fuente in exp.de_clase(CLASE_XML):
        visto = exp.xml_vistos.get(str(fuente.ruta))
        if fuente.ruta == exp.xml:
            fuente.uso = "es el XML de la factura: se copia tal cual"
        elif visto is not None and visto.uso:
            fuente.uso = visto.uso
        elif visto is None or visto.factura != exp.factura:
            fuente.uso = "no es el XML de esta factura: no se usó"
        elif exp.datos_xml is not None and visto.sha1 == exp.datos_xml.sha1:
            fuente.uso = "es una copia del XML: no hace falta"
        else:
            fuente.uso = "no es igual al XML de la carpeta de facturas: no se usó"
    if exp.notas_en_xml and exp.plan_factura.modo and not _trae_la_nota(exp.plan_factura, mirador):
        exp.aviso(
            f"está el XML de la nota ({', '.join(exp.notas_en_xml)}) pero no su PDF: el folio de "
            "la factura va sin la nota crédito"
        )
    for fuente in [*exp.fuentes, *exp.externas]:
        # Lo que ya se miró de cada archivo, sin volver a abrir ninguno.
        fuente.datos = fuente.datos or mirador.vistos.get(str(fuente.ruta))
        fuente.uso = fuente.uso or "no se usó: la factura quedó pendiente"


def _trae_la_nota(plan: Plan, mirador: Mirador) -> bool:
    """¿El folio de la factura lleva alguna página de nota crédito?"""
    if plan.modo == "COPIAR":
        return "NOTAS" in mirador.ver(plan.origen).marcas
    return any(
        pieza.etiqueta == "NOTAS"
        or "NOTAS" in mirador.ver(pieza.ruta).marcas[pieza.desde - 1 : pieza.hasta]
        for pieza in plan.piezas
    )


def estado_inicial(exp: Expediente) -> str:
    """En cuál de los cinco estados llegó la factura."""
    if not (exp.carpetas or exp.archivos) or exp.inconsistencias or not exp.clinicos():
        return ESTADO_INCOMPLETO
    if exp.tenia_portada and exp.plan_clinico.modo == "COPIAR":
        # El folio ya venía con la portada nueva y todo en su sitio.
        completa = exp.tenia_factura_completa and bool(exp.de_clase(CLASE_XML))
        return ESTADO_COMPLETO if completa else ESTADO_FALTA_FACTURA
    if exp.tenia_portada or exp.unido_sin_portada:
        return ESTADO_SIN_PORTADA  # unido, sin portada o con la vieja (sin la respuesta)
    return ESTADO_SEPARADOS


# ─── Armar y comprobar ───────────────────────────────────────────────────────


class Manifiesto:
    """Lo que este bot dejó en la carpeta de resultados, con su huella.

    En esa carpeta solo se vuelve a escribir encima de lo que el bot dejó y
    nadie cambió. Cualquier otro archivo que esté en el sitio no se pisa. De
    cada archivo se guarda además de qué plan salió: si en la corrida siguiente
    el plan es el mismo, no se arma otra vez.
    """

    def __init__(self, zona: Zona):
        self.zona = zona
        self.ruta = zona.salida / NOMBRE_MANIFIESTO
        self.datos: dict[str, dict] = {}
        if self.ruta.exists():
            with contextlib.suppress(Exception):
                crudo = json.loads(self.ruta.read_text(encoding="utf-8"))
                self.datos = {k: v for k, v in crudo.items() if isinstance(v, dict)}

    def _de(self, destino: Path) -> dict:
        return self.datos.get(destino.relative_to(self.zona.salida).as_posix(), {})

    def es_nuestro(self, destino: Path) -> bool:
        """¿Está, lo dejó este bot y nadie lo cambió?"""
        return destino.exists() and self._de(destino).get("sha1") == _sha1(destino)

    def puede_escribir(self, destino: Path) -> bool:
        return not destino.exists() or self.es_nuestro(destino)

    def al_dia(self, destino: Path, firma: str) -> bool:
        """¿Lo que hay es lo que se armaría hoy?"""
        return self.es_nuestro(destino) and self._de(destino).get("plan") == firma

    def cuando(self, destino: Path) -> str:
        return str(self._de(destino).get("cuando", ""))

    def anotar(self, destino: Path, firma: str, huella: str) -> None:
        """Anota lo publicado. `huella` es la del archivo que se comprobó: no se
        vuelve a leer después de publicarlo, que es cuando el antivirus lo tiene."""
        clave = destino.relative_to(self.zona.salida).as_posix()
        ahora = datetime.datetime.now().strftime("%d-%m-%Y %H:%M")
        self.datos[clave] = {"sha1": huella, "plan": firma, "cuando": ahora}
        with contextlib.suppress(OSError):
            self.zona.texto(self.ruta, json.dumps(self.datos, ensure_ascii=False, indent=0))


# Las medidas de la portada que mostró Yesid el 17-11-2026, que es la carátula de
# `unir_soportes_adres.py`: hoja carta, Helvetica de 11 puntos, el renglón desde
# 60, el número de la página pegado a la derecha en 552, el primer renglón a 70
# del borde de arriba, 25 entre renglones, y la línea 2 puntos por debajo.
_PORTADA_LETRA = 11.0
_PORTADA_IZQUIERDA = 60.0
_PORTADA_DERECHA = 552.0
_PORTADA_PRIMERA = 70.0
_PORTADA_SALTO = 25.0


def hoja_de_portada(entradas: list[list]):
    """La portada: «1.RESPUESTA A GLOSA ______ 2», un renglón por soporte."""
    fitz = _fitz()
    doc = fitz.open()
    for inicio in range(0, len(entradas), RENGLONES_POR_PORTADA):
        pagina = doc.new_page(width=612, height=792)
        y = _PORTADA_PRIMERA
        for titulo, numero in entradas[inicio : inicio + RENGLONES_POR_PORTADA]:
            cifra = str(numero)
            de_la_cifra = fitz.get_text_length(cifra, fontname="helv", fontsize=_PORTADA_LETRA)
            # Un nombre muy largo se escribe más pequeño, para que no tape la página.
            letra = _PORTADA_LETRA
            cabe = _PORTADA_DERECHA - _PORTADA_IZQUIERDA - de_la_cifra - 24
            ancho = fitz.get_text_length(titulo, fontname="helv", fontsize=letra)
            if ancho > cabe:
                letra = max(5.0, letra * cabe / ancho)
                ancho = fitz.get_text_length(titulo, fontname="helv", fontsize=letra)
            pagina.insert_text((_PORTADA_IZQUIERDA, y), titulo, fontname="helv", fontsize=letra)
            pagina.insert_text(
                (_PORTADA_DERECHA - de_la_cifra, y), cifra, fontname="helv", fontsize=_PORTADA_LETRA
            )
            desde = _PORTADA_IZQUIERDA + ancho + 6
            hasta = _PORTADA_DERECHA - de_la_cifra - 6
            if hasta > desde:
                pagina.draw_line((desde, y + 2), (hasta, y + 2), width=0.5)
            y += _PORTADA_SALTO
    return doc


# Una referencia a otro objeto del PDF: «12 0 R».
_RE_REFERENCIA = re.compile(r"(?<![\w.])(\d+)\s+\d+\s+R\b")


def _injertar(
    origen, destino, texto: str, mapa: dict[int, int], hondura: int = 0, cuenta: list | None = None
) -> str:
    """El objeto `texto` de `origen`, con lo que referencia ya copiado a `destino`.

    `mapa` dice qué objeto de `origen` es cuál en `destino`, para no copiar dos
    veces el mismo (el perfil de color lo comparten todas las páginas). El tope
    es de lo que cuelga de UN grupo: el 17-11-2026 era de todo el archivo, y en
    una historia clínica de 550 páginas se acababa a la mitad.
    """
    cuenta = [0] if cuenta is None else cuenta
    if hondura > 8 or cuenta[0] > 40:
        raise ValueError("el grupo de transparencia es demasiado enredado")

    def cambiar(m: re.Match) -> str:
        xref = int(m.group(1))
        if xref not in mapa:
            cuenta[0] += 1
            nuevo = destino.get_new_xref()
            mapa[xref] = nuevo
            destino.update_object(nuevo, "<<>>")
            cuerpo = origen.xref_object(xref, compressed=True)
            destino.update_object(
                nuevo, _injertar(origen, destino, cuerpo, mapa, hondura + 1, cuenta)
            )
            if origen.xref_is_stream(xref):
                # El contenido se pasa ya descomprimido: los filtros del original no van.
                for clave in ("Filter", "DecodeParms"):
                    destino.xref_set_key(nuevo, clave, "null")
                destino.update_stream(nuevo, origen.xref_stream(xref) or b"")
        return f"{mapa[xref]} 0 R"

    return _RE_REFERENCIA.sub(cambiar, texto)


def copiar_grupos(origen, destino, desde: int, hasta: int, primera: int, mapa: dict) -> None:
    """A cada página recién copiada le pone el grupo de transparencia de la original.

    `insert_pdf` copia el contenido de la página, pero no su `/Group`: el dato
    que dice en qué colores se dibuja y se mezcla. Lo traen todas las páginas
    de los PDF que salen de Word, de Excel o de un navegador, y sin él hasta el
    texto negro queda dibujado apenas distinto: la página ya no es la del
    original. El piloto del 17-11-2026 frenó tres facturas en la comprobación,
    y esta es la causa que se reprodujo en laboratorio.
    `desde` y `hasta` son páginas de `origen` y `primera` la de `destino` donde
    quedó la primera, todas contando desde 0.
    """
    for i, numero in enumerate(range(desde, hasta + 1)):
        try:
            tipo, valor = origen.xref_get_key(origen.page_xref(numero), "Group")
            if tipo in ("dict", "xref"):
                injertado = _injertar(origen, destino, valor, mapa)
                destino.xref_set_key(destino.page_xref(primera + i), "Group", injertado)
        except Exception as e:  # noqa: BLE001 - si no se pudo, la comprobación lo dirá
            logger.debug("No pude copiar el grupo de la página %d: %s", numero + 1, e)


def armar_pdf(
    plan: Plan,
    destino: Path,
    titulo: str,
    zona: Zona,
    fijas: frozenset[tuple[Path, int]] = frozenset(),
) -> None:
    """Escribe el folio en `destino`. Los originales solo se abren para leer.

    `fijas` son las páginas (archivo, número desde 1) que no quedaron iguales al
    copiarlas la primera vez. La librería no copia las notas que van agrupadas
    con otra, y esa página quedaba sin ellas. Esas se copian de una versión del
    archivo, hecha en la memoria, donde las notas y los campos ya son parte fija
    de la página. Si así tampoco queda igual, la comprobación lo dice.
    """
    fitz = _fitz()
    salida = fitz.open()
    abiertos: dict[tuple[Path, bool], object] = {}
    mapas: dict[tuple[Path, bool], dict[int, int]] = {}

    def abierto(ruta: Path, fija: bool):
        if (ruta, fija) not in abiertos:
            doc = abrir_pdf(ruta)
            if doc.needs_pass:
                doc.authenticate("")
            if fija:
                doc.bake()  # en la memoria: el archivo no se toca
            abiertos[(ruta, fija)] = doc
        return abiertos[(ruta, fija)]

    try:
        if plan.portada:
            portada = hoja_de_portada(plan.portada)
            salida.insert_pdf(portada)
            portada.close()
        for pieza in plan.piezas:
            numero = pieza.desde
            while numero <= pieza.hasta:
                # Un tramo de páginas seguidas que se copian de la misma manera.
                fija = (pieza.ruta, numero) in fijas
                ultima = numero
                while ultima < pieza.hasta and ((pieza.ruta, ultima + 1) in fijas) == fija:
                    ultima += 1
                origen, primera = abierto(pieza.ruta, fija), salida.page_count
                salida.insert_pdf(origen, from_page=numero - 1, to_page=ultima - 1)
                copiar_grupos(
                    origen,
                    salida,
                    numero - 1,
                    ultima - 1,
                    primera,
                    mapas.setdefault((pieza.ruta, fija), {}),
                )
                numero = ultima + 1
        salida.set_metadata(
            {
                "producer": MARCA_FOLIO,
                "creator": "motor-glosas-hus/expedientes_adres",
                "title": titulo,
            }
        )
        zona.guardar_pdf(salida, destino)
    finally:
        salida.close()
        for doc in abiertos.values():
            doc.close()


def _huellas_del_plan(plan: Plan, mirador: Mirador) -> list[str]:
    huellas: list[str] = []
    for pieza in plan.piezas:
        huellas.extend(mirador.ver(pieza.ruta).huellas[pieza.desde - 1 : pieza.hasta])
    return huellas


def _las_que_no_coinciden(
    datos: DatosPdf, hojas: int, plan: Plan, mirador: Mirador
) -> list[tuple[int, Path, int, bool]]:
    """Las páginas del folio cuya huella no es la del original.

    De cada una: su lugar en el folio (desde 0), el archivo y la página del
    original (desde 1), y si al menos dicen lo mismo.
    """
    malas: list[tuple[int, Path, int, bool]] = []
    lugar = hojas
    for pieza in plan.piezas:
        suyo = mirador.ver(pieza.ruta)
        for numero in range(pieza.desde, pieza.hasta + 1):
            falta = lugar >= len(datos.huellas)
            if falta or datos.huellas[lugar] != suyo.huellas[numero - 1]:
                mismo = not falta and datos.textos[lugar] == suyo.textos[numero - 1]
                malas.append((lugar, pieza.ruta, numero, mismo))
            lugar += 1
    return malas


def _dichas(malas: list[tuple[int, Path, int, bool]]) -> str:
    """«(páginas 2-3, de FACTURA.pdf: dicen lo mismo, pero no se ven igual)»."""
    archivos = ", ".join(dict.fromkeys(ruta.name for _l, ruta, _n, _m in malas))
    mismo = all(m for _l, _r, _n, m in malas)
    como = "dicen lo mismo, pero no se ven igual" if mismo else "no dicen lo mismo"
    return f" (páginas {rangos([lugar + 1 for lugar, _r, _n, _m in malas])}, de {archivos}: {como})"


# Lo que cambia al copiar un objeto sin que cambie lo que es.
_CLAVES_SIN_PESO = frozenset({"Length", "Parent", "P", "Popup", "StructParent", "StructParents"})
# Las partes de una página, con el nombre que se le da al auditor.
PARTE_DIBUJO = "lo que dibuja"
PARTE_RECURSOS = "sus imágenes y letras"
PARTE_CAJAS = "su tamaño y giro"
PARTE_GRUPO = "su grupo de transparencia"
PARTE_NOTAS = "sus notas y resaltados"


def _huella_de_objeto(doc, xref: int, memo: dict[int, str], pila: tuple = ()) -> str:
    """La huella de un objeto del PDF por lo que contiene, no por su número.

    Dos objetos iguales dan la misma huella aunque estén en archivos distintos
    y con otra numeración: lo que referencian entra por su propia huella. De un
    contenido comprimido se toma lo descomprimido, que es lo que no cambia al
    guardar.
    """
    if xref in memo:
        return memo[xref]
    if xref in pila or len(pila) > 40:
        return "vuelta"
    pila = (*pila, xref)
    partes: list[str] = []
    claves = doc.xref_get_keys(xref)
    es_flujo = doc.xref_is_stream(xref)
    filtro = doc.xref_get_key(xref, "Filter")[1] if claves else "null"
    solo_comprimido = filtro in ("null", "/FlateDecode")
    if claves:
        for clave in sorted(claves):
            if clave in _CLAVES_SIN_PESO:
                continue
            if es_flujo and solo_comprimido and clave in ("Filter", "DecodeParms"):
                continue
            valor = doc.xref_get_key(xref, clave)[1]
            partes.append(f"{clave}={_con_huellas(doc, valor, memo, pila)}")
    else:
        partes.append(_con_huellas(doc, doc.xref_object(xref, compressed=True), memo, pila))
    if es_flujo:
        datos = doc.xref_stream(xref) if solo_comprimido else doc.xref_stream_raw(xref)
        partes.append(_md5(datos or b""))
    memo[xref] = _md5("|".join(partes).encode("utf-8", "replace"))
    return memo[xref]


def _con_huellas(doc, texto: str, memo: dict[int, str], pila: tuple) -> str:
    """El texto de un objeto, con cada referencia cambiada por la huella de lo que referencia."""
    return _RE_REFERENCIA.sub(
        lambda m: f"<{_huella_de_objeto(doc, int(m.group(1)), memo, pila)}>", texto
    )


def partes_de_la_pagina(doc, numero: int, memo: dict[int, str]) -> dict[str, str]:
    """La página por lo que ES: la huella de cada una de sus partes (`numero` desde 0).

    Sirve para comprobar que una página copiada es la del original pieza por
    pieza —lo que dibuja, sus imágenes y letras, su tamaño, su grupo y sus
    notas—, sin depender de cómo quede dibujada. Los enlaces y las ventanitas
    de las notas no cuentan: no se ven en la hoja.
    """
    xref = doc.page_xref(numero)

    def heredado(clave: str) -> str:
        suyo = xref
        for _ in range(50):
            tipo, valor = doc.xref_get_key(suyo, clave)
            if tipo != "null":
                return _con_huellas(doc, valor, memo, ())
            tipo, padre = doc.xref_get_key(suyo, "Parent")
            if tipo != "xref":
                break
            suyo = int(padre.split()[0])
        return ""

    tipo, grupo = doc.xref_get_key(xref, "Group")
    tipo_notas, notas = doc.xref_get_key(xref, "Annots")
    if tipo_notas == "xref":
        notas = doc.xref_object(int(notas.split()[0]), compressed=True)
    de_notas: list[str] = []
    if tipo_notas != "null" and "<<" in notas:
        de_notas.append(_con_huellas(doc, notas, memo, ()))  # notas escritas dentro de la lista
    elif tipo_notas != "null":
        for m in _RE_REFERENCIA.finditer(notas):
            suya = int(m.group(1))
            if doc.xref_get_key(suya, "Subtype")[1] not in ("/Link", "/Popup"):
                de_notas.append(_huella_de_objeto(doc, suya, memo))
    cajas = ("MediaBox", "CropBox", "BleedBox", "TrimBox", "ArtBox", "Rotate", "UserUnit")
    return {
        PARTE_DIBUJO: _md5(doc[numero].read_contents() or b""),
        PARTE_RECURSOS: heredado("Resources"),
        PARTE_CAJAS: "|".join(heredado(c) for c in cajas),
        PARTE_GRUPO: "" if tipo == "null" else _con_huellas(doc, grupo, memo, ()),
        PARTE_NOTAS: "|".join(de_notas),
    }


def las_mismas_por_contenido(
    archivo: Path, malas: list[tuple[int, Path, int, bool]]
) -> tuple[set[int], str]:
    """De las páginas que no se ven iguales, las que SON la del original, pieza por pieza.

    El dibujo con que se compara una página puede salir apenas distinto sin que
    la página haya cambiado (lo vio el paquete 31112 en páginas con firmas y en
    una con un resaltado). Aquí se compara lo que la página ES. Devuelve los
    lugares del folio que sí son la misma página y, de la primera que no, qué
    partes le cambian. Un archivo con capas no se da por bueno así: al copiar
    una página, una capa apagada queda a la vista.
    """
    mismas: set[int] = set()
    cambia = ""
    folio = abrir_pdf(archivo)
    abiertos: dict[Path, object] = {}
    memos: dict[Path, dict[int, str]] = {}
    del_folio: dict[int, str] = {}
    try:
        for lugar, ruta, numero, _mismo in malas:
            try:
                if ruta not in abiertos:
                    abiertos[ruta] = abrir_pdf(ruta)
                    if abiertos[ruta].needs_pass:
                        abiertos[ruta].authenticate("")
                origen = abiertos[ruta]
                if origen.get_ocgs():
                    cambia = cambia or "el archivo tiene capas"
                    continue
                suyas = partes_de_la_pagina(origen, numero - 1, memos.setdefault(ruta, {}))
                copiadas = partes_de_la_pagina(folio, lugar, del_folio)
            except Exception as e:  # noqa: BLE001 - si no se puede comparar, no se da por buena
                cambia = cambia or f"no se pudo comparar por dentro ({e})"
                continue
            distintas = [parte for parte, huella in suyas.items() if copiadas[parte] != huella]
            if not distintas:
                mismas.add(lugar)
            else:
                cambia = cambia or f"cambia {', '.join(distintas)}"
    finally:
        folio.close()
        for doc in abiertos.values():
            doc.close()
    return mismas, cambia


def firma_del_plan(plan: Plan, mirador: Mirador) -> str:
    """Una huella de lo que se va a armar: si no cambia, no se arma otra vez."""
    if plan.modo == "COPIAR":
        base: list = ["COPIAR", mirador.ver(plan.origen).sha1]
    else:
        base = [
            "ARMAR",
            VERSION_CACHE,
            plan.portada,
            [[mirador.ver(p.ruta).sha1, p.desde, p.hasta] for p in plan.piezas],
        ]
    crudo = json.dumps(base, ensure_ascii=False).encode("utf-8")
    return hashlib.sha1(crudo).hexdigest()  # noqa: S324 - huella de contenido


def comprobar_folio(
    nombre: str, plan: Plan, archivo: Path, exp: Expediente, mirador: Mirador, clinico: bool
) -> tuple[list[str], int, str, list[tuple[Path, int]]]:
    """Abre el folio y lo compara con lo planeado, página por página.

    Devuelve (lo que no pasó, cuántas páginas tiene, la huella del archivo, las
    páginas de los originales que no quedaron iguales). Una lista vacía quiere
    decir que el PDF abre, tiene las páginas que debía, la portada dice lo que
    debía decir, y cada página es la del original, en su orden.
    """
    distintas: list[tuple[Path, int]] = []
    datos = mirar_pdf(archivo, mirador.pacientes, mirador.conocidas)
    for espera in ESPERAS_REEMPLAZO[:5]:
        if not datos.error.startswith("no se pudo leer"):
            break
        time.sleep(espera)  # el antivirus lo tenía ocupado: se vuelve a mirar
        datos = mirar_pdf(archivo, mirador.pacientes, mirador.conocidas)
    if not datos.abre:
        return [f"{nombre} no abre: {datos.error}"], 0, "", []
    fallas: list[str] = []
    if plan.modo == "COPIAR":
        if datos.sha1 != mirador.ver(plan.origen).sha1:
            fallas.append(f"{nombre} no quedó igual al original")
    else:
        hojas = plan.hojas_de_portada()
        dicho = [[_norm(t), n] for t, n in datos.portada]
        if datos.paginas != plan.paginas():
            fallas.append(
                f"{nombre} quedó con {datos.paginas} páginas y debía tener {plan.paginas()}"
            )
        elif clinico and not datos.tiene_portada():
            fallas.append(f"{nombre} quedó sin portada")
        elif clinico and dicho != [[_norm(t), n] for t, n in plan.portada]:
            fallas.append(f"la portada de {nombre} no dice lo que debía decir")
        elif datos.huellas[hojas:] != _huellas_del_plan(plan, mirador):
            malas = _las_que_no_coinciden(datos, hojas, plan, mirador)
            # El dibujo no salió idéntico: se mira si la página ES la del original.
            mismas, cambia = las_mismas_por_contenido(archivo, malas)
            if mismas:
                de_cuales = ", ".join(
                    dict.fromkeys(r.name for lugar, r, _n, _m in malas if lugar in mismas)
                )
                exp.nota_(
                    f"{len(mismas)} página(s) de {de_cuales} se comprobaron pieza por pieza "
                    "(son las del original): el dibujo de control no salió idéntico"
                )
            malas = [m for m in malas if m[0] not in mismas]
            if malas:
                detalle = f" [{cambia}]" if cambia else ""
                fallas.append(
                    f"las páginas de {nombre} no son las de los originales, en su orden"
                    f"{_dichas(malas)}{detalle}"
                )
                distintas = [(ruta, numero) for _l, ruta, numero, _m in malas]
    if clinico and not datos.tiene_portada() and not fallas:
        fallas.append(f"{nombre} no tiene portada")
    if not clinico:
        de_otra = datos.es_de_otra(exp.factura)
        if de_otra:
            fallas.append(f"{nombre} nombra otra factura: {', '.join(sorted(de_otra))}")
        if exp.detallado_con_marca and "DETALLADO" not in datos.partes():
            fallas.append(f"{nombre} quedó sin el detallado")
    return fallas, datos.paginas, datos.sha1, distintas


def lo_que_trae_la_pagina(ruta: Path, numero: int) -> str:
    """Lo que tiene de particular una página que no se dejó copiar igual."""
    try:
        doc = abrir_pdf(ruta)
        try:
            pagina = doc[numero - 1]
            notas = sorted({a.type[1] for a in pagina.annots() or []})
            grupo = doc.xref_get_key(pagina.xref, "Group")[0] in ("dict", "xref")
            return (
                f"anotaciones: {', '.join(notas) or 'ninguna'}; "
                f"campos de formulario: {len(list(pagina.widgets() or []))}; "
                f"enlaces: {len(pagina.get_links())}; imágenes: {len(pagina.get_images())}; "
                f"capas: {'sí' if doc.get_ocgs() else 'no'}; grupo: {'sí' if grupo else 'no'}; "
                f"giro: {pagina.rotation}"
            )
        finally:
            doc.close()
    except Exception as e:  # noqa: BLE001 - es solo para el motivo
        return f"algo que no se pudo mirar ({e})"


# ─── Dejar los finales en la carpeta de los gestores ─────────────────────────

SUFIJO_PUBLICANDO = ".pasando"


def carpeta_de_lo_anterior(soportes: Path) -> Path:
    """Dónde se guarda lo que los finales reemplazan: al lado de `4. SOPORTES`, no adentro."""
    hoy = datetime.date.today().strftime("%d-%m-%Y")
    return soportes.parent / f"{soportes.name}{MARCA_ANTERIOR}{hoy}"


def _sin_pisar(ruta: Path) -> Path:
    """La misma ruta, o con «(2)», «(3)»… si ya hay un archivo ahí: nunca se pisa lo guardado."""
    candidata, n = ruta, 1
    while os.path.exists(ruta_larga(candidata)):
        n += 1
        candidata = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
    return candidata


def publicar(exp: Expediente, soportes: Path, anterior: Path) -> str:
    """Deja en la carpeta del gestor los finales de UNA factura completa y comprobada.

    «necesito que los cambios queden aca» (Yesid, 17-11-2026, con la ruta de
    `4. SOPORTES`). Es el único paso que escribe en el servidor, y solo con
    `--publicar`. Cada archivo se copia con otro nombre, se compara con el de
    la carpeta de resultados y solo entonces toma su nombre. El que había con
    ese nombre NO se borra: pasa a `anterior`, con la misma carpeta y el mismo
    nombre. Los demás archivos de la carpeta no se tocan. Devuelve lo que pasó,
    para la pantalla.
    """
    finales = [
        f
        for f in (exp.final_clinico, exp.final_factura, exp.final_xml, *exp.finales_proveedor)
        if f is not None
    ]
    if not finales:
        return ""
    if not exp.carpetas:
        exp.aviso(
            "no tiene carpeta propia en los soportes: sus finales quedaron solo en la carpeta "
            "de resultados"
        )
        return "no tiene carpeta propia en los soportes: no se pasó"
    carpeta = exp.carpetas[0]
    relativa = carpeta.resolve().relative_to(soportes.resolve())  # ValueError si no está adentro
    nuevos = guardados = 0
    try:
        for final in finales:
            destino = carpeta / final.name
            huella = con_paciencia(lambda f=final: _sha1(f))
            existe = os.path.exists(ruta_larga(destino))
            if existe and con_paciencia(lambda d=destino: _sha1(d)) == huella:
                continue  # ya es el mismo archivo
            temporal = destino.with_name(destino.name + SUFIJO_PUBLICANDO)
            shutil.copyfile(ruta_larga(final), ruta_larga(temporal))
            if con_paciencia(lambda x=temporal: _sha1(x)) != huella:
                os.remove(ruta_larga(temporal))  # la copia a medias, que es de este bot
                raise OSError(f"{final.name} no quedó igual al copiarlo")
            if existe:
                guardado = _sin_pisar(anterior / relativa / destino.name)
                os.makedirs(ruta_larga(guardado.parent), exist_ok=True)
                try:
                    con_paciencia(
                        lambda d=destino, g=guardado: os.rename(ruta_larga(d), ruta_larga(g))
                    )
                except OSError:
                    os.remove(ruta_larga(temporal))
                    raise
                guardados += 1
            con_paciencia(lambda x=temporal, d=destino: os.rename(ruta_larga(x), ruta_larga(d)))
            nuevos += 1
    except OSError as e:
        exp.aviso(
            f"no se pudieron dejar sus finales en {carpeta.name}: {explicar_error(e)}. Lo que "
            f"alcanzó a reemplazarse está guardado en {anterior.name}"
        )
        return f"NO SE PUDO PASAR a {carpeta.name} ({explicar_error(e)})"
    exp.publicado = str(carpeta)
    if not nuevos:
        return f"ya estaba en {carpeta.name}"
    dicho = f"quedó en {carpeta.name}: {nuevos} archivo(s)"
    if guardados:
        dicho += f"; los {guardados} que había con ese nombre se guardaron en {anterior.name}"
        exp.nota_(
            f"sus finales quedaron en la carpeta del gestor; los {guardados} archivo(s) que "
            f"reemplazaron están en {anterior.name}"
        )
    return dicho


def limpiar(exp: Expediente, soportes: Path, anterior: Path) -> str:
    """Deja en la carpeta de la factura SOLO sus finales. Lo demás pasa a `anterior`.

    «cuando ya quede todo okay dejar todo limpio y solo dejar los archivos que
    pedi y eliminar el resto» (Yesid, 17-11-2026). Solo con `--limpiar`, y solo
    para la factura COMPLETA cuyos finales ya están en su carpeta y son los
    comprobados. Lo que sale —los soportes sueltos, las notas sueltas— ya quedó
    dentro de los folios o no entró a ninguno; no se borra: se guarda en
    `anterior` con su misma carpeta y su mismo nombre, para poder devolverlo.
    Cuando el auditor dé todo por bueno, borra esa única carpeta.
    """
    if not (exp.armado and exp.publicado and not exp.pendientes and exp.carpetas):
        return ""
    carpeta = exp.carpetas[0]
    finales = [exp.final_clinico, exp.final_factura, exp.final_xml, *exp.finales_proveedor]
    try:
        for final in finales:
            suyo = carpeta / final.name
            if con_paciencia(lambda s=suyo: _sha1(s)) != con_paciencia(lambda f=final: _sha1(f)):
                raise OSError(f"{final.name} de la carpeta no es el comprobado")
        quedan = {(carpeta / f.name).resolve() for f in finales}
        raiz, suyas = soportes.resolve(), [c.resolve() for c in exp.carpetas]
        # Primero se decide qué sale, y solo después se mueve: nada queda a medias
        # por un archivo que no se pueda ubicar. Solo sale lo que está en la
        # carpeta de ESTA factura.
        salen: list[tuple[Path, Path]] = []
        for archivo in dict.fromkeys([*exp.archivos, *exp.sueltos]):
            real = archivo.resolve()
            if real in quedan or not os.path.exists(ruta_larga(archivo)):
                continue
            if not any(real.is_relative_to(c) for c in suyas):
                continue
            salen.append((archivo, real.relative_to(raiz)))
        tocadas: set[Path] = set()
        for archivo, relativa in salen:
            guardado = _sin_pisar(anterior / relativa)
            os.makedirs(ruta_larga(guardado.parent), exist_ok=True)
            con_paciencia(lambda a=archivo, g=guardado: os.rename(ruta_larga(a), ruta_larga(g)))
            exp.sacados.append((archivo, guardado))
            tocadas.add(archivo.parent)
        # Las subcarpetas que quedaron vacías (nunca la de la factura).
        for sub in sorted(tocadas, key=lambda c: len(c.parts), reverse=True):
            if sub != carpeta and carpeta in sub.parents:
                with contextlib.suppress(OSError):
                    os.rmdir(ruta_larga(sub))
    except (OSError, ValueError) as e:
        exp.aviso(f"no se terminó de limpiar {carpeta.name}: {explicar_error(e)}")
        return f"NO SE TERMINÓ DE LIMPIAR {carpeta.name} ({explicar_error(e)})"
    exp.limpia = True
    if not exp.sacados:
        return f"{carpeta.name} ya estaba limpia"
    exp.nota_(
        f"en su carpeta quedaron solo los finales: {len(exp.sacados)} archivo(s) pasaron a "
        f"{anterior.name}"
    )
    return f"{carpeta.name} quedó limpia: {len(exp.sacados)} archivo(s) pasaron a {anterior.name}"


def _al_dia(manifiesto: Manifiesto, t: Trabajo) -> bool:
    """¿Lo que hay en resultados es lo que se dejaría hoy?

    Por el plan, como siempre. Y además: si hoy el plan es copiar tal cual un
    archivo y en resultados ya está ese mismo archivo, está al día aunque la vez
    anterior el plan se haya escrito distinto. Pasa con el folio que el bot ya
    publicó: la corrida siguiente lo toma como el folio de la factura y lo copia,
    y antes salía «lista para armar» aunque en el servidor ya estuviera bien
    (paquete 31112, 17-11-2026).
    """
    if manifiesto.al_dia(t.destino, t.firma):
        return True
    origen = t.origen if t.plan is None else (t.plan.origen if t.plan.modo == "COPIAR" else None)
    if origen is None or not manifiesto.es_nuestro(t.destino):
        return False
    with contextlib.suppress(OSError):
        return _sha1(t.destino) == _sha1(origen)
    return False


def asentar(
    exp: Expediente,
    manifiesto: Manifiesto,
    mirador: Mirador,
    prefijo: str = "",
    construir: bool = False,
) -> str:
    """Deja en resultados el expediente de UNA factura, ya comprobado.

    Devuelve, para la pantalla, lo que pasó: «se armó y pasó la comprobación»,
    «ya estaba armada», «NO PASÓ»… o nada, si no había nada que hacer.

    Cada archivo se arma con otro nombre (`….armando`), se abre y se compara
    con los originales, y solo si pasa recibe su nombre final. Lo que ya estaba
    armado de una corrida anterior, y sigue siendo lo que se armaría hoy, no se
    arma otra vez: se vuelve a comprobar y se da por bueno.

    Cada folio va por su lado (17-11-2026): si el de la factura tiene algo
    pendiente, el de los soportes se arma igual, y al revés. La factura sigue
    PENDIENTE mientras le falte uno; el control dice cuál quedó armado.
    """
    zona, salida = manifiesto.zona, manifiesto.zona.salida
    carpeta = salida / exp.responsable / exp.factura if exp.responsable else salida / exp.factura
    codigo = exp.prefijo or prefijo
    tallo = f"{codigo}_{exp.factura}" if codigo else exp.factura
    todos: list[Trabajo] = []
    if exp.plan_clinico.modo:
        todos.append(
            Trabajo(
                "clinico",
                "el folio de los soportes",
                exp.plan_clinico,
                carpeta / f"{tallo}{SUFIJO_EPICRIS}.pdf",
                firma_del_plan(exp.plan_clinico, mirador),
                LADO_SOPORTES,
            )
        )
    if exp.plan_factura.modo:
        todos.append(
            Trabajo(
                "factura",
                "el folio de la factura",
                exp.plan_factura,
                carpeta / f"{tallo}{SUFIJO_FACTURA}.pdf",
                firma_del_plan(exp.plan_factura, mirador),
                LADO_FACTURA,
            )
        )
    if exp.xml is not None and exp.datos_xml is not None:
        # El XML se copia tal cual. Lo único que se le pone es el nombre del folio.
        del_xml = carpeta / f"{tallo}{SUFIJO_FACTURA}.xml"
        if exp.xml.name.lower() != del_xml.name.lower():
            exp.nota_(f"el XML se llamaba {exp.xml.name}: se copió igual, con el nombre del folio")
        todos.append(
            Trabajo("xml", "el XML", None, del_xml, exp.datos_xml.sha1, LADO_FACTURA, exp.xml)
        )
    for original in exp.del_proveedor:
        # La factura del proveedor (FACOSTE) va con su mismo nombre, tal cual.
        huella = con_paciencia(lambda o=original: _sha1(o))
        todos.append(
            Trabajo(
                "proveedor",
                "la factura del proveedor",
                None,
                carpeta / original.name,
                huella,
                LADO_FACTURA,
                original,
            )
        )

    listos = {lado for lado in (LADO_SOPORTES, LADO_FACTURA) if exp.lista_de(lado)}
    if any(t.lado not in listos and manifiesto.es_nuestro(t.destino) for t in todos):
        exp.aviso(
            "OJO: en la carpeta de resultados quedó de una corrida anterior un archivo de esta "
            "factura que ya no corresponde a lo que hay en el servidor: no lo use"
        )
    trabajos = [t for t in todos if t.lado in listos]
    if not trabajos:
        return ""
    al_dia = all(_al_dia(manifiesto, t) for t in trabajos)
    if not al_dia and not construir:
        if any(manifiesto.es_nuestro(t.destino) for t in trabajos):
            exp.aviso(
                "en la carpeta de resultados hay un expediente de una corrida anterior, y lo "
                "que hay en el servidor cambió: con --aplicar se arma de nuevo"
            )
        return ""
    if not codigo:
        exp.aviso("los archivos no traen el código del prestador: el nombre quedó sin él")

    malos: dict[str, str] = {}  # el folio que no pasó → por qué

    # 1) No pisar nada que no sea de este bot.
    for t in trabajos:
        if manifiesto.puede_escribir(t.destino):
            continue
        origen = t.origen if t.plan is None else None
        if t.plan is not None and t.plan.modo == "COPIAR":
            origen = t.plan.origen
        if origen is not None and _sha1(t.destino) == _sha1(origen):
            continue  # ya está ahí, idéntico al original
        motivo = (
            f"{t.destino.name} ya está en la carpeta de resultados y no lo dejó este bot (o lo "
            "cambiaron después): no se pisó"
        )
        with del_lado(exp, t.lado):
            exp.pendiente(motivo)
        malos.setdefault(t.lado, motivo)

    # 2) Armar con otro nombre lo que haga falta, y comprobar cada uno.
    temporales: dict[Path, Path] = {}
    paginas: dict[str, int] = {}
    huellas: dict[Path, str] = {}  # la de cada archivo, tal como se comprobó
    for t in trabajos:
        if t.lado in malos:
            continue
        fallas: list[str] = []
        try:
            hecho = _al_dia(manifiesto, t) or (
                not manifiesto.puede_escribir(t.destino)  # idéntico al original, de antes
            )
            if hecho and construir and manifiesto.es_nuestro(t.destino):
                # Se anota con el plan de hoy: la próxima vez está al día de una.
                if not manifiesto.al_dia(t.destino, t.firma):
                    manifiesto.anotar(t.destino, t.firma, _sha1(t.destino))
            archivo = t.destino
            titulo = f"{exp.factura} {t.campo.upper()}"
            if not hecho:
                archivo = t.destino.with_name(t.destino.name + SUFIJO_TEMPORAL)
                temporales[t.destino] = archivo
                if t.plan is None:
                    zona.copiar(t.origen, archivo)
                elif t.plan.modo == "COPIAR":
                    zona.copiar(t.plan.origen, archivo)
                else:
                    armar_pdf(t.plan, archivo, titulo, zona)
            if t.plan is None:
                huellas[t.destino] = con_paciencia(lambda a=archivo: _sha1(a))
                if huellas[t.destino] != t.firma:
                    fallas.append(f"{t.destino.name} copiado no quedó igual al original")
            else:
                clinico = t.campo == "clinico"
                fallas, paginas[t.campo], huellas[t.destino], distintas = comprobar_folio(
                    t.nombre, t.plan, archivo, exp, mirador, clinico
                )
                if distintas and not hecho and t.plan.modo == "ARMAR":
                    # Segundo intento: esas páginas, con sus notas y campos ya fijos.
                    armar_pdf(t.plan, archivo, titulo, zona, frozenset(distintas))
                    de_nuevo = comprobar_folio(t.nombre, t.plan, archivo, exp, mirador, clinico)
                    if not de_nuevo[0]:
                        fallas, paginas[t.campo], huellas[t.destino], _d = de_nuevo
                        de_cuales = ", ".join(dict.fromkeys(r.name for r, _n in distintas))
                        exp.nota_(
                            f"{len(distintas)} página(s) de {de_cuales} traían notas o campos "
                            "que no se copiaban igual: quedaron fijos en la página, que se ve "
                            "idéntica"
                        )
                    else:
                        # Para saber por qué sin volver a preguntar: qué trae esa página.
                        suya, numero = (de_nuevo[3] or distintas)[0]
                        fallas = [
                            f"{fallas[0]} [la página {numero} de {suya.name} trae "
                            f"{lo_que_trae_la_pagina(suya, numero)}]",
                            *fallas[1:],
                        ]
        except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
            logger.warning("  %s: no se pudo armar (%s)", exp.factura, e)
            fallas.append(f"no se pudo armar: {explicar_error(e).replace(SUFIJO_TEMPORAL, '')}")
        with del_lado(exp, t.lado):
            for falla in fallas:
                exp.pendiente(falla)
        if fallas:
            malos.setdefault(t.lado, fallas[0])
    # Lo que no pasó no recibe su nombre final.
    for t in trabajos:
        if t.lado in malos and t.destino in temporales:
            zona.quitar_temporal(temporales.pop(t.destino))
    if malos:
        exp.fallo = True

    # 3) Lo que pasó: ahora sí, su nombre final.
    buenos = [t for t in trabajos if t.lado not in malos]
    nuevos = [t for t in buenos if t.destino in temporales]
    try:
        for t in nuevos:
            zona.publicar(temporales[t.destino], t.destino)
            manifiesto.anotar(t.destino, t.firma, huellas[t.destino])
    except OSError as e:
        exp.pendiente(
            f"no se pudo dejar el expediente: {explicar_error(e).replace(SUFIJO_TEMPORAL, '')}"
        )
        exp.fallo = True
        return f"NO SE PUDO DEJAR ({exp.pendientes[-1]})"
    hechos = {t.campo: t.destino for t in buenos}
    if "clinico" in hechos:
        exp.final_clinico, exp.paginas_clinico = hechos["clinico"], paginas["clinico"]
        exp.armado_soportes = True
    if "factura" in hechos and "xml" in hechos:
        exp.final_factura, exp.final_xml = hechos["factura"], hechos["xml"]
        exp.finales_proveedor = [t.destino for t in buenos if t.campo == "proveedor"]
        exp.paginas_factura = paginas["factura"]
        exp.armado_factura = True
    exp.armado = exp.armado_soportes and exp.armado_factura
    primero = exp.final_clinico or exp.final_factura
    if primero is not None:
        exp.cuando = manifiesto.cuando(primero)

    if exp.armado:
        if nuevos:
            return (
                f"se armó y pasó la comprobación ({exp.paginas_clinico} + "
                f"{exp.paginas_factura} págs.)"
            )
        return "ya estaba armada: se comprobó de nuevo"
    if exp.armado_soportes:
        solo = f"solo el folio de los soportes ({exp.paginas_clinico} págs.)"
        falta = "el de la factura"
    elif exp.armado_factura:
        solo = f"solo el folio de la factura ({exp.paginas_factura} págs.)"
        falta = "el de los soportes"
    else:
        solo = falta = ""
    if malos:
        dicho = f"NO PASÓ la comprobación ({next(iter(malos.values()))})"
        return f"{dicho}; quedó armado {solo}" if solo else dicho
    verbo = "se armó" if nuevos else "ya estaba armado"
    return f"{verbo} {solo}: {falta} quedó pendiente"


def paginas_repetidas(exp: Expediente, mirador: Mirador) -> None:
    """Avisa las páginas que quedarían dos veces en el folio de soportes.

    Dos archivos que comparten solo algunas páginas entran los dos enteros: el
    bot no le quita hojas a un soporte. Lo que hace es decirlo.
    """
    donde: dict[str, set[str]] = {}
    vistas: dict[str, set[str]] = {}  # huella del texto → huellas de página distintas
    for pieza in exp.plan_clinico.piezas:
        datos = mirador.ver(pieza.ruta)
        for i in range(pieza.desde - 1, pieza.hasta):
            if datos.huellas[i] == HUELLA_BLANCA:
                continue
            donde.setdefault(datos.huellas[i], set()).add(pieza.ruta.name)
            if datos.textos[i]:
                vistas.setdefault(datos.textos[i], set()).add(datos.huellas[i])
    repetidas = [archivos for archivos in donde.values() if len(archivos) > 1]
    if repetidas:
        nombres = sorted({n for archivos in repetidas for n in archivos})
        exp.aviso(
            f"{len(repetidas)} página(s) están repetidas entre {', '.join(nombres)}: se dejaron "
            "como vienen"
        )
    parecidas = sum(1 for huellas in vistas.values() if len(huellas) > 1)
    if parecidas:
        exp.aviso(
            f"{parecidas} página(s) dicen lo mismo que otra pero no se ven iguales: se dejaron "
            "todas"
        )


def cerrar(exp: Expediente) -> None:
    """El estado final de la factura."""
    if exp.pendientes:
        exp.estado_final = FINAL_PENDIENTE
    elif exp.armado:
        exp.estado_final = FINAL_COMPLETO
    else:
        exp.estado_final = FINAL_LISTA if exp.lista() else FINAL_PENDIENTE


# ─── El informe de control ───────────────────────────────────────────────────

COLUMNAS_CONTROL = (
    "Responsable",
    "Número de factura",
    "Identificador HUS",
    "PDF final de los soportes",
    "PDF final de la factura",
    "¿Está la factura?",
    "¿Está el XML?",
    "¿Está el detallado?",
    "Soportes encontrados",
    "¿Tiene portada?",
    "¿Trae la respuesta a glosa?",
    "Estado inicial",
    "Estado final",
    "Páginas del PDF de soportes",
    "Páginas del PDF de la factura",
    "Resultado de la validación",
    "Observaciones",
    "Motivo por el que quedó pendiente",
    "Carpeta de origen",
    "Carpeta final",
    "Armado el",
    "¿Quedó en la carpeta del gestor?",
    "Archivos sacados de su carpeta",
)


def _portada_dicha(exp: Expediente) -> str:
    plan = exp.plan_clinico
    if exp.tenia_portada and plan.modo == "COPIAR":
        return "SÍ, ya traía la nueva"
    if exp.tenia_portada and plan.modo:
        return "Traía la vieja: se le puso la nueva" if exp.armado else "Trae la vieja"
    if exp.tenia_portada:
        return "Trae la vieja"
    if plan.portada:
        return "SÍ, se le puso" if exp.armado else "Se le pone al armar"
    return "NO"


def _un_solo_folio(exp: Expediente) -> str:
    """«SOLO LOS SOPORTES», «SOLO LA FACTURA» o nada, si quedaron los dos o ninguno."""
    if exp.armado_soportes and not exp.armado_factura:
        return "SOLO LOS SOPORTES"
    if exp.armado_factura and not exp.armado_soportes:
        return "SOLO LA FACTURA"
    return ""


def _validacion(exp: Expediente) -> str:
    if exp.armado and not exp.pendientes:
        return "OK, CON AVISOS" if exp.avisos else "OK"
    solo = _un_solo_folio(exp)
    if exp.fallo:
        return f"NO PASÓ; QUEDÓ {solo}" if solo else "NO PASÓ"
    if solo:
        return f"ARMADO {solo}"
    return "NO SE ARMÓ" if exp.pendientes else "SIN ARMAR"


def _trae_respuesta(exp: Expediente) -> bool:
    usadas = {p.ruta for p in exp.plan_clinico.piezas}
    en_piezas = any(
        f.grupo is GRUPO_RESPUESTA and f.ruta in usadas for f in [*exp.fuentes, *exp.externas]
    )
    return en_piezas or any("RESPUESTA" in _norm(t) for t, _n in exp.plan_clinico.portada)


def _soportes_encontrados(exp: Expediente) -> int:
    """Los soportes sueltos de la carpeta; si solo está el folio, los de su índice."""
    plan = exp.plan_clinico
    en_el_indice = max((len(f.datos.portada) for f in exp.clinicos()), default=0)
    if plan.modo == "COPIAR":
        return en_el_indice
    if plan.modo == "ARMAR":
        return len(plan.piezas)  # cada soporte suelto, y cada tramo del folio que unió el gestor
    return len([f for f in exp.clinicos() if not f.datos.tiene_portada()]) or en_el_indice


def _detallado_dicho(exp: Expediente) -> str:
    if exp.detallado is not None:
        return "SÍ"
    return "SÍ, pegado en la factura" if exp.detallado_pegado else "NO"


def _carpetas_de_origen(exp: Expediente) -> list[Path]:
    """Sus carpetas, y las carpetas donde estaban sus archivos sueltos."""
    return [*exp.carpetas, *sorted({a.parent for a in exp.sueltos} - set(exp.carpetas))]


def fila_de_control(exp: Expediente) -> list:
    """La fila de una factura en la hoja CONTROL."""
    return [
        exp.responsable or "(sin responsable)",
        exp.factura.removeprefix("HUS"),
        exp.factura,
        exp.final_clinico.name if exp.final_clinico else "",
        exp.final_factura.name if exp.final_factura else "",
        "SÍ" if (exp.factura_xml or exp.de_clase(CLASE_FACTURA)) else "NO",
        "SÍ" if exp.xml else "NO",
        _detallado_dicho(exp),
        _soportes_encontrados(exp),
        _portada_dicha(exp),
        "SÍ" if _trae_respuesta(exp) else "NO",
        exp.estado_inicial,
        exp.estado_final,
        exp.paginas_clinico or "",
        exp.paginas_factura or "",
        _validacion(exp),
        " | ".join([*exp.observaciones, *exp.avisos]),
        " | ".join(exp.pendientes),
        " ; ".join(str(c) for c in _carpetas_de_origen(exp)),
        str(exp.final_clinico.parent) if exp.final_clinico else "",
        exp.cuando,
        (_un_solo_folio(exp) or "SÍ") if exp.publicado else "NO",
        len(exp.sacados) or "",
    ]


def resumen(paquete: Paquete) -> list[tuple[str, object]]:
    """Las cuentas que pidió Yesid, en el orden en que las pidió."""
    exps = list(paquete.expedientes.values())
    pendientes = [e for e in exps if e.estado_final == FINAL_PENDIENTE]
    motivos: dict[str, int] = {}
    for e in pendientes:
        for motivo in e.pendientes or ["(sin motivo anotado)"]:
            clave = _sin_lo_propio(motivo)
            motivos[clave] = motivos.get(clave, 0) + 1

    def cuantas(condicion) -> int:
        return sum(1 for e in exps if condicion(e))

    filas: list[tuple[str, object]] = [
        ("Facturas encontradas", len(exps)),
        ("Ya estaban completas (estado 1)", cuantas(lambda e: e.estado_inicial == ESTADO_COMPLETO)),
        (
            "Estaban unidas y sin portada (estado 2)",
            cuantas(lambda e: e.estado_inicial == ESTADO_SIN_PORTADA),
        ),
        (
            "Tenían los soportes separados (estado 3)",
            cuantas(lambda e: e.estado_inicial == ESTADO_SEPARADOS),
        ),
        (
            "Les faltaba la factura o el detallado (estado 4)",
            cuantas(lambda e: e.estado_inicial == ESTADO_FALTA_FACTURA),
        ),
        (
            "Incompletas o con inconsistencias (estado 5)",
            cuantas(lambda e: e.estado_inicial == ESTADO_INCOMPLETO),
        ),
        (
            "Necesitan la portada nueva en el folio de soportes",
            cuantas(lambda e: e.plan_clinico.modo == "ARMAR"),
        ),
        (
            "    de esas, traían la portada vieja (se les cambia por la nueva)",
            cuantas(lambda e: e.plan_clinico.modo == "ARMAR" and e.tenia_portada),
        ),
        (
            "Necesitan unir sus soportes",
            cuantas(
                lambda e: (
                    e.plan_clinico.modo == "ARMAR"
                    and not e.tenia_portada
                    and not e.unido_sin_portada
                )
            ),
        ),
        (
            "Necesitan el folio de la factura con su detallado",
            cuantas(lambda e: bool(e.plan_factura.modo) and not e.tenia_factura_completa),
        ),
        (
            "Completas: armadas y comprobadas",
            cuantas(lambda e: e.estado_final == FINAL_COMPLETO),
        ),
        (
            "    de esas, con sus finales en la carpeta del gestor",
            cuantas(lambda e: e.estado_final == FINAL_COMPLETO and bool(e.publicado)),
        ),
        (
            "    de esas, con la carpeta limpia (solo los finales)",
            cuantas(lambda e: e.limpia),
        ),
        (
            "Listas para armar (todavía sin armar)",
            cuantas(lambda e: e.estado_final == FINAL_LISTA),
        ),
        ("Pendientes de revisión", len(pendientes)),
        (
            "    de esas, con un folio ya armado (el otro es el pendiente)",
            cuantas(lambda e: bool(_un_solo_folio(e))),
        ),
        ("Sin la respuesta a glosa adentro", cuantas(lambda e: not _trae_respuesta(e))),
        (
            "Sin la nota crédito de su factura anulada (folio de la factura)",
            cuantas(lambda e: e.sin_nota),
        ),
        ("Archivos que no son de ninguna factura (hoja SIN ASOCIAR)", len(paquete.sin_asociar)),
        (
            "Facturas que solo están en la carpeta de facturas (no se trabajaron)",
            len(paquete.solo_en_facturas),
        ),
    ]
    filas.extend(
        (f"Pendiente por: {m}", n) for m, n in sorted(motivos.items(), key=lambda x: -x[1])
    )
    return filas


def _celda(valor):
    """Lo que Excel no deja escribir en una celda (letras de control) se quita."""
    if not isinstance(valor, str):
        return valor
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    return ILLEGAL_CHARACTERS_RE.sub("", valor)[:32000]


def escribir_control(zona: Zona, paquete: Paquete, aplicado: bool) -> Path | None:
    """El Excel de control. Devuelve dónde quedó, o None si no se pudo escribir."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = openpyxl.Workbook()
    gris = PatternFill("solid", fgColor="D9D9D9")
    en_orden = sorted(paquete.expedientes.items(), key=lambda x: (x[1].responsable, x[0]))

    def agregar(hoja, fila) -> None:
        hoja.append([_celda(v) for v in fila])

    hoja = libro.active
    hoja.title = "RESUMEN"
    ahora = datetime.datetime.now().strftime("%d-%m-%Y %H:%M")
    agregar(hoja, ["EXPEDIENTES DEL PAQUETE ADRES", f"corrida del {ahora}"])
    agregar(
        hoja,
        [
            "Se armaron y comprobaron los folios"
            if aplicado
            else "SIMULACIÓN: en esta corrida no se armó ningún folio",
            "",
        ],
    )
    agregar(hoja, ["Soportes", str(paquete.soportes)])
    agregar(hoja, ["Facturas y XML", str(paquete.facturas_xml or "(no se encontró)")])
    agregar(hoja, ["Detallados", str(paquete.detallados or "(no se encontró)")])
    agregar(hoja, ["CUADRE de los detallados", str(paquete.cuadre or "(no hay)")])
    agregar(hoja, ["Hoja de facturas anuladas", str(paquete.anuladas or "(no hay)")])
    agregar(hoja, ["", ""])
    for texto, valor in resumen(paquete):
        agregar(hoja, [texto, valor])
    hoja["A1"].font = Font(bold=True, size=13)
    hoja.column_dimensions["A"].width = 95
    hoja.column_dimensions["B"].width = 60

    control = libro.create_sheet("CONTROL")
    agregar(control, COLUMNAS_CONTROL)
    for _numero, exp in en_orden:
        agregar(control, fila_de_control(exp))
    anchos = (16, 11, 12, 34, 34, 9, 8, 12, 10, 18, 12, 34, 20, 10, 10, 18, 70, 70, 50, 50, 16, 14)
    for letra, ancho in zip("ABCDEFGHIJKLMNOPQRSTUVW", (*anchos, 12), strict=True):
        control.column_dimensions[letra].width = ancho
    control.freeze_panes = "D2"

    archivos = libro.create_sheet("ARCHIVOS")
    agregar(
        archivos,
        [
            "Responsable",
            "Factura",
            "Archivo",
            "De dónde",
            "Qué es",
            "Páginas",
            "Hecho con",
            "¿Portada?",
            "Qué trae adentro",
            "Qué se hizo con él",
            "Carpeta",
        ],
    )
    for _numero, exp in en_orden:
        for f in [*exp.fuentes, *exp.externas]:
            d = f.datos
            que_es = f"{f.clase}: {f.grupo.titulo}" if f.clase == CLASE_CLINICO else f.clase
            indice = "índice: " + "; ".join(f"{t} → {n}" for t, n in d.portada) + " · " if d else ""
            agregar(
                archivos,
                [
                    exp.responsable,
                    exp.factura,
                    f.nombre,
                    f.origen,
                    que_es,
                    d.paginas if d else "",
                    (d.productor or d.creador)[:40] if d else "",
                    "SÍ" if d and d.tiene_portada() else "",
                    (indice if d and d.portada else "") + (d.mapa_de_titulos()[:300] if d else ""),
                    f.uso,
                    str(f.ruta.parent),
                ],
            )
    for letra, ancho in zip("ABCDEFGHIJK", (16, 12, 44, 22, 30, 8, 26, 9, 70, 60, 60), strict=True):
        archivos.column_dimensions[letra].width = ancho

    sueltos = libro.create_sheet("SIN ASOCIAR")
    agregar(sueltos, ["Archivo", "Por qué no se usó", "Carpeta"])
    for suelto, motivo in paquete.sin_asociar:
        agregar(sueltos, [suelto.name, motivo, str(suelto.parent)])
    for numero in paquete.solo_en_facturas:
        agregar(
            sueltos,
            [numero, "solo está en la carpeta de facturas: no tiene soportes ni detallado", ""],
        )
    for letra, ancho in zip("ABC", (50, 70, 70), strict=True):
        sueltos.column_dimensions[letra].width = ancho

    limpieza = libro.create_sheet("LIMPIEZA")
    agregar(limpieza, ["Responsable", "Factura", "Archivo", "Estaba en", "Quedó guardado en"])
    for _numero, exp in en_orden:
        for estaba, guardado in exp.sacados:
            agregar(
                limpieza,
                [
                    exp.responsable,
                    exp.factura,
                    estaba.name,
                    str(estaba.parent),
                    str(guardado.parent),
                ],
            )
    for letra, ancho in zip("ABCDE", (16, 12, 44, 70, 70), strict=True):
        limpieza.column_dimensions[letra].width = ancho

    for h in (control, archivos, sueltos, limpieza):
        for celda in h[1]:
            celda.font = Font(bold=True)
            celda.fill = gris
            celda.alignment = Alignment(wrap_text=True, vertical="center")
    destino = zona.salida / NOMBRE_CONTROL
    try:
        zona.guardar_excel(libro, destino)
        return destino
    except OSError as e:
        # Casi siempre es que el control está abierto en Excel. Lo de esta
        # corrida no se pierde: queda al lado, con la hora en el nombre.
        hora = datetime.datetime.now().strftime("%H%M%S")
        otro = destino.with_name(f"{destino.stem}_{hora}{destino.suffix}")
        logger.warning("No se pudo escribir %s (¿está abierto en Excel?): %s", NOMBRE_CONTROL, e)
        try:
            zona.guardar_excel(libro, otro)
            return otro
        except OSError as e2:
            logger.warning("Tampoco se pudo escribir %s: %s", otro.name, e2)
            return None


def escribir_inventario(zona: Zona, paquete: Paquete, aplicado: bool) -> None:
    """Lo que se vio y se decidió, para revisarlo sin abrir los PDF. Sin datos del paciente."""

    def de_fuente(f: Fuente) -> dict:
        d = f.datos
        return {
            "archivo": f.nombre,
            "carpeta": str(f.ruta.parent),
            "de_donde": f.origen,
            "clase": f.clase,
            "grupo": f.grupo.titulo if f.grupo else "",
            "reconocido": f.reconocido,
            "uso": f.uso,
            "paginas": d.paginas if d else 0,
            "hecho_con": f"{d.productor} / {d.creador}" if d else "",
            "creado": d.creado if d else "",
            "portada": d.portada if d else [],
            "titulos": d.mapa_de_titulos() if d else "",
            "partes": {k: list(v) for k, v in d.partes().items()} if d else {},
            "paginas_con_texto": sum(d.con_texto) if d else 0,
            "paginas_con_el_paciente": sum(bool(x) for x in d.documentos) if d else 0,
            "facturas_que_nombra": sorted(d.nombradas()) if d else [],
            "total_de_la_orden": d.total_orden if d else None,
            "error": d.error if d else "",
        }

    def de_plan(plan: Plan) -> dict:
        return {
            "modo": plan.modo,
            "origen": str(plan.origen) if plan.origen else "",
            "portada": plan.portada,
            "piezas": [[p.ruta.name, p.desde, p.hasta, p.etiqueta] for p in plan.piezas],
            "explicacion": plan.explicacion,
        }

    datos = {
        "version": VERSION,
        "aplicado": aplicado,
        "soportes": str(paquete.soportes),
        "facturas_xml": str(paquete.facturas_xml or ""),
        "detallados": str(paquete.detallados or ""),
        "cuadre": str(paquete.cuadre or ""),
        "anuladas": str(paquete.anuladas or ""),
        "resumen": [[t, v] for t, v in resumen(paquete)],
        "expedientes": [
            {
                "factura": e.factura,
                "responsable": e.responsable,
                "carpetas": [str(c) for c in _carpetas_de_origen(e)],
                "estado_inicial": e.estado_inicial,
                "estado_final": e.estado_final,
                "validacion": _validacion(e),
                "pendientes": e.pendientes,
                "avisos": e.avisos,
                "observaciones": e.observaciones,
                "factura_de_la_carpeta_de_facturas": str(e.factura_xml or ""),
                "xml": str(e.xml or ""),
                "detallado": str(e.detallado or ""),
                "detallado_pegado_en_la_factura": e.detallado_pegado,
                "total_esperado": e.esperado,
                "factura_anulada": e.anulada,
                "fuentes": [de_fuente(f) for f in e.fuentes],
                "de_otras_carpetas": [de_fuente(f) for f in e.externas],
                "plan_soportes": de_plan(e.plan_clinico),
                "plan_factura": de_plan(e.plan_factura),
            }
            for _n, e in sorted(paquete.expedientes.items())
        ],
        "sin_asociar": [[str(r), m] for r, m in paquete.sin_asociar],
        "solo_en_la_carpeta_de_facturas": paquete.solo_en_facturas,
    }
    with contextlib.suppress(OSError):
        zona.texto(zona.salida / NOMBRE_INVENTARIO, json.dumps(datos, ensure_ascii=False, indent=1))


def escribir_leeme(zona: Zona, paquete: Paquete, aplicado: bool, orden: list[str]) -> None:
    """El papel que explica la carpeta de resultados a quien la abra sin este chat (G-32)."""
    ahora = datetime.datetime.now().strftime("%d-%m-%Y %H:%M")
    exps = sorted(paquete.expedientes.items(), key=lambda x: (x[1].responsable, x[0]))
    renglones = [
        "EXPEDIENTES DEL PAQUETE ADRES",
        f"Corrida del {ahora} · tools/expedientes_adres.py, versión {VERSION}",
        "",
        "QUÉ ES ESTA CARPETA",
        "  El expediente final de cada factura, armado y comprobado por el bot.",
        *_lo_hecho_en_el_servidor(paquete),
        "",
        "  <RESPONSABLE>\\<HUS######>\\",
        "      …_EPICRIS.pdf   la portada, la respuesta a glosa y los soportes, en su orden",
        "      …_FACTURA.pdf   la factura, el detallado sin lo aceptado, la DIAN y la nota crédito",
        "      …_FACTURA.xml   el XML de la factura, copiado tal cual",
        f"  {NOMBRE_CONTROL}   una fila por factura, y el resumen",
        f"  {NOMBRE_INVENTARIO}   lo que se vio dentro de cada archivo",
        "",
        "  Un archivo con su nombre final es un archivo que el bot abrió y comparó, página por",
        "  página, con los originales. Una factura PENDIENTE puede tener armado uno solo de sus",
        "  dos folios: el control dice cuál.",
        "",
        "DE DÓNDE SALIÓ",
        f"  Soportes   : {paquete.soportes}",
        f"  Facturas   : {paquete.facturas_xml or '(no se encontró)'}",
        f"  Detallados : {paquete.detallados or '(no se encontró)'}",
        f"  CUADRE     : {paquete.cuadre or '(no hay)'}",
        f"  Anuladas   : {paquete.anuladas or '(no hay hoja de facturas anuladas)'}",
        f"  Respuestas : {paquete.respuestas or '(no hay carpeta de respuestas a glosa)'}",
        "",
        "LAS CUENTAS" + ("" if aplicado else "  (SIMULACIÓN: en esta corrida no se armó nada)"),
    ]
    renglones += [f"  {valor:>4}  {texto}" for texto, valor in resumen(paquete)]
    renglones += [
        "",
        "QUÉ QUIERE DECIR EL «ESTADO FINAL»",
        f"  {FINAL_COMPLETO}: sus tres archivos están aquí y pasaron la comprobación.",
        f"  {FINAL_LISTA}: no tiene nada pendiente; se arma al correr con --aplicar.",
        f"  {FINAL_PENDIENTE}: algo no se pudo asegurar. No se armó, para no dejar un PDF dudoso.",
        "",
        "LO QUE QUEDÓ PENDIENTE, CON SU MOTIVO",
    ]
    pendientes = [(n, e) for n, e in exps if e.estado_final == FINAL_PENDIENTE]
    for numero, exp in pendientes:
        renglones.append(f"  {numero} ({exp.responsable or 'sin responsable'})")
        renglones += [f"      - {motivo}" for motivo in exp.pendientes]
    if not pendientes:
        renglones.append("  (ninguna)")
    renglones += [
        "",
        "CÓMO SE VUELVE A CORRER",
        "  En el PC de cartera, con la sesión normal (sin administrador). Lo que ya está armado",
        "  y no cambió no se arma otra vez. Sin --publicar, en el servidor solo lee y escribe",
        "  únicamente en esta carpeta. Con --publicar deja además los finales en la carpeta de",
        "  cada factura, y con --limpiar saca de ahí lo demás (lo guarda; no lo borra).",
        "",
        "      cd C:\\motor-glosas\\repo",
        "      venv\\Scripts\\python.exe tools\\expedientes_adres.py " + " ".join(orden),
        "",
        "  Sin --aplicar solo simula: deja el control y no arma ningún folio.",
        "  La guía completa está en tools\\README_expedientes_adres.md.",
        "",
    ]
    with contextlib.suppress(OSError):
        zona.texto(zona.salida / NOMBRE_LEEME, "\n".join(renglones))


def _lo_hecho_en_el_servidor(paquete: Paquete) -> list[str]:
    """Para el léame: qué se tocó en el paquete en esta corrida, y dónde quedó lo que salió."""
    exps = list(paquete.expedientes.values())
    publicadas = [e for e in exps if e.publicado]
    if not publicadas:
        return [
            "  Los originales del servidor solo se leyeron: no se movió, renombró ni cambió",
            "  ninguno.",
        ]
    anterior = carpeta_de_lo_anterior(paquete.soportes)
    renglones = [
        "",
        "LO QUE SE HIZO EN EL SERVIDOR (la corrida llevó --publicar)",
        f"  Los finales de {len(publicadas)} factura(s) quedaron también en su carpeta, dentro de",
        f"  {paquete.soportes}",
        "  El archivo que había con el mismo nombre NO se borró. Está, con su misma carpeta y su",
        "  mismo nombre, en:",
        f"  {anterior}",
    ]
    limpias = [e for e in exps if e.limpia]
    if limpias:
        sacados = sum(len(e.sacados) for e in exps)
        renglones += [
            f"  Con --limpiar, en la carpeta de {len(limpias)} factura(s) COMPLETA(S) quedaron solo sus",
            f"  finales. En esta corrida salieron {sacados} archivo(s): los soportes sueltos, que ya",
            "  están dentro de los folios. Tampoco se borraron: pasaron a esa misma carpeta de lo",
            "  anterior, y la hoja LIMPIEZA del control dice dónde quedó cada uno.",
            "  Una factura PENDIENTE no se limpia: su carpeta sigue como estaba.",
        ]
    renglones += [
        "  Para devolver un archivo, se pasa a mano de esa carpeta a la suya. Cuando todo esté",
        "  revisado y dado por bueno, esa carpeta de lo anterior se puede borrar.",
    ]
    return renglones


def _sin_lo_propio(motivo: str) -> str:
    """El motivo sin el nombre del archivo ni los números, para contarlos juntos."""
    clave = re.sub(r"\S+\.(pdf|xml|jpg|jpeg|png)\b", "<archivo>", motivo, flags=re.I)
    clave = re.sub(r"HUS\d+", "<factura>", clave)
    return re.sub(r"\$?\d[\d.,]*", "#", clave)[:150]


def renglones_de_pantalla(paquete: Paquete) -> list[str]:
    """Lo que se muestra al terminar: las cuentas, lo pendiente y los avisos.

    El número va primero para que no se parta el renglón en una pantalla
    angosta. Lo pendiente sale factura por factura, con su motivo completo, y
    los avisos agrupados: así basta pegar la pantalla para saber qué pasó.
    """
    renglones = [f"  {valor:>4}  {texto}" for texto, valor in resumen(paquete)]
    exps = sorted(paquete.expedientes.items(), key=lambda x: (x[1].responsable, x[0]))
    pendientes = [(n, e) for n, e in exps if e.estado_final == FINAL_PENDIENTE]
    if pendientes:
        renglones += ["", "  PENDIENTES, CON SU MOTIVO"]
        for numero, exp in pendientes:
            renglones.append(f"    {numero} ({exp.responsable or 'sin responsable'})")
            renglones += [f"        - {motivo}" for motivo in exp.pendientes]
    avisos: dict[str, list[str]] = {}
    ejemplo: dict[str, str] = {}
    for numero, exp in exps:
        for aviso in exp.avisos:
            clave = _sin_lo_propio(aviso)
            avisos.setdefault(clave, []).append(numero)
            ejemplo.setdefault(clave, aviso)
    if avisos:
        renglones += ["", "  AVISOS (no frenan la factura; mírelos en el control)"]
        for clave, facturas in sorted(avisos.items(), key=lambda x: -len(x[1])):
            cuales = ", ".join(facturas[:6]) + (" …" if len(facturas) > 6 else "")
            renglones.append(f"    {len(facturas):>3}  {ejemplo[clave]}")
            renglones.append(f"         en: {cuales}")
    if paquete.solo_en_facturas:
        renglones += [
            "",
            "  Solo están en la carpeta de facturas (sin soportes ni detallado): "
            + ", ".join(paquete.solo_en_facturas),
        ]
    return renglones


# ─── La orden ────────────────────────────────────────────────────────────────


def escoger_piloto(paquete: Paquete, cuantas: int, entre: set[str] | None = None) -> set[str]:
    """Unas pocas facturas para probar: una de cada estado, mientras alcance."""
    por_estado: dict[str, list[str]] = {}
    for numero, exp in sorted(paquete.expedientes.items()):
        if exp.lista() and (entre is None or numero in entre):
            por_estado.setdefault(exp.estado_inicial, []).append(numero)
    escogidas: list[str] = []
    while len(escogidas) < cuantas and any(por_estado.values()):
        for estado in sorted(por_estado):
            if por_estado[estado] and len(escogidas) < cuantas:
                escogidas.append(por_estado[estado].pop(0))
    return set(escogidas)


def _esta_dentro(hija: Path, madre: Path) -> bool:
    with contextlib.suppress(OSError, ValueError):
        hija.resolve().relative_to(madre.resolve())
        return True
    return False


def _carpeta_dada(valor: Path | None, paquete: Path | None) -> Path | None:
    """`--soportes "4. SOPORTES"` vale igual que la ruta completa."""
    if valor is None or valor.is_dir() or paquete is None:
        return valor
    return paquete / valor if (paquete / valor).is_dir() else valor


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=(
            "Arma y comprueba el expediente de cada factura del ADRES, sin tocar los originales."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--paquete", help="Carpeta del paquete. Acepta un patrón: «…\\7.PAQUETE 31112*»."
    )
    p.add_argument("--soportes", type=Path, help="Carpeta de los soportes, si no es «4. SOPORTES».")
    p.add_argument("--facturas-xml", type=Path, help="Carpeta de las facturas y los XML.")
    p.add_argument("--detallados", type=Path, help="Carpeta de los detallados.")
    p.add_argument(
        "--respuestas",
        type=Path,
        help="Carpeta con las respuestas a glosa en PDF, si no es «RTA_ADRES_EVIDENCIAS».",
    )
    p.add_argument("--notas", type=Path, help="Carpeta con las notas crédito en PDF.")
    p.add_argument("--cuadre", type=Path, help="El CUADRE_SIN_ACEPTADO, si no está en DETALLADOS.")
    p.add_argument(
        "--anuladas",
        type=Path,
        help=(
            "El Excel con la factura anulada de cada factura nueva (hoja «NUEVA - ANTIU»), si no "
            "es el ReporteGlosasReclamPJ de la carpeta SOPORTES del paquete."
        ),
    )
    p.add_argument(
        "--salida", type=Path, required=True, help="Carpeta de resultados, fuera del paquete."
    )
    p.add_argument(
        "--solo", help="Armar solo estas facturas, separadas por coma: HUS461890,HUS462319."
    )
    p.add_argument(
        "--piloto", type=int, default=0, help="Armar solo N facturas, una de cada estado."
    )
    p.add_argument(
        "--prefijo", default="", help="Código del prestador, si los archivos no lo traen."
    )
    p.add_argument("--aplicar", action="store_true", help="Armar de verdad. Sin esto solo simula.")
    p.add_argument(
        "--publicar",
        action="store_true",
        help=(
            "Además, dejar los finales de cada factura COMPLETA en su carpeta de los soportes. "
            "Lo que reemplacen se guarda al lado, en «… - ANTERIOR <fecha>». Pide --aplicar."
        ),
    )
    p.add_argument(
        "--limpiar",
        action="store_true",
        help=(
            "Además, dejar en la carpeta de cada factura COMPLETA solo sus finales: lo demás "
            "pasa a «… - ANTERIOR <fecha>» (no se borra). Pide --aplicar y --publicar."
        ),
    )
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Una consola de Windows sin UTF-8 no puede tumbar la corrida por una tilde.
    for flujo in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            flujo.reconfigure(errors="replace")
    args = construir_parser().parse_args(argv)
    logger.info("Expedientes del ADRES · versión %s", VERSION)
    try:
        paquete_dir = resolver_paquete(args.paquete) if args.paquete else None
        soportes = _carpeta_dada(args.soportes, paquete_dir) or (
            paquete_dir and buscar_carpeta(paquete_dir, CARPETA_SOPORTES)
        )
        facturas = _carpeta_dada(args.facturas_xml, paquete_dir) or (
            paquete_dir and buscar_carpeta(paquete_dir, CARPETA_FACTURAS)
        )
        detallados = _carpeta_dada(args.detallados, paquete_dir) or (
            paquete_dir and buscar_carpeta(paquete_dir, CARPETA_DETALLADOS)
        )
        respuestas = _carpeta_dada(args.respuestas, paquete_dir) or (
            paquete_dir and buscar_carpeta(paquete_dir, CARPETA_RESPUESTAS)
        )
        if not soportes or not Path(soportes).is_dir():
            raise ValueError("No encontré la carpeta de los soportes. Désela con --soportes.")
        for nombre, carpeta in (("facturas", facturas), ("detallados", detallados)):
            if not carpeta or not Path(carpeta).is_dir():
                logger.warning("OJO: no encontré la carpeta de %s; se sigue sin ella.", nombre)
        for nombre, carpeta in (("--respuestas", respuestas), ("--notas", args.notas)):
            if carpeta and not Path(carpeta).is_dir():
                raise ValueError(f"No existe la carpeta de {nombre}: {carpeta}")
        if args.cuadre is not None and not args.cuadre.is_file():
            raise ValueError(f"No existe el archivo de --cuadre: {args.cuadre}")
        if args.anuladas is not None and not args.anuladas.is_file():
            raise ValueError(f"No existe el archivo de --anuladas: {args.anuladas}")
        if args.publicar and not args.aplicar:
            raise ValueError("--publicar va con --aplicar: solo se pasa lo armado y comprobado.")
        if args.limpiar and not args.publicar:
            raise ValueError("--limpiar va con --aplicar y --publicar: primero quedan los finales.")
        fuentes = [paquete_dir, soportes, facturas, detallados, respuestas, args.notas]
        if (args.cuadre is not None and _esta_dentro(args.cuadre, args.salida)) or any(
            _esta_dentro(args.salida, Path(c)) or _esta_dentro(Path(c), args.salida)
            for c in fuentes
            if c
        ):
            raise ValueError(
                "La carpeta de resultados no puede quedar dentro del paquete (ni de las carpetas "
                "de donde se lee): los originales no se tocan."
            )
    except ValueError as e:
        logger.error("%s", e)
        return 2

    facturas = Path(facturas) if facturas and Path(facturas).is_dir() else None
    detallados = Path(detallados) if detallados and Path(detallados).is_dir() else None
    logger.info("Soportes   : %s", soportes)
    logger.info("Facturas   : %s", facturas or "(no hay)")
    respuestas = Path(respuestas) if respuestas else None
    logger.info("Detallados : %s", detallados or "(no hay)")
    logger.info(
        "Respuestas : %s", respuestas or "(no hay) — los folios se arman sin la respuesta a glosa"
    )
    logger.info("Resultados : %s", args.salida)
    zona = Zona(args.salida)
    logger.info("Mirando cada archivo, solo para leer. En el servidor puede tardar varios minutos.")
    paquete, mirador = inventariar(
        Path(soportes),
        facturas,
        detallados,
        zona,
        respuestas,
        args.notas,
        args.cuadre,
        args.anuladas,
    )

    a_armar: set[str] | None = None
    if args.solo:
        a_armar = {
            factura_del_nombre(x) or x.strip().upper() for x in args.solo.split(",") if x.strip()
        }
        for falta in sorted(a_armar - set(paquete.expedientes)):
            logger.warning("OJO: --solo pide la %s y no está en el paquete.", falta)
    if args.piloto:
        a_armar = escoger_piloto(paquete, args.piloto, a_armar)
        logger.info("Piloto: %s", ", ".join(sorted(a_armar)) or "(ninguna lista para armar)")
    manifiesto = Manifiesto(zona)
    total = len(paquete.expedientes)
    anterior = carpeta_de_lo_anterior(Path(soportes))
    if args.publicar:
        logger.info("Los finales también quedan en: %s", soportes)
        logger.info("Lo que reemplacen se guarda en: %s", anterior)
    try:
        for n, (numero, exp) in enumerate(sorted(paquete.expedientes.items()), start=1):
            construir = bool(args.aplicar) and (a_armar is None or numero in a_armar)
            try:
                paginas_repetidas(exp, mirador)
                hecho = asentar(exp, manifiesto, mirador, args.prefijo, construir)
                if hecho:
                    logger.info("  [%d/%d] %s: %s", n, total, numero, hecho)
                if args.publicar and construir and (exp.armado_soportes or exp.armado_factura):
                    pasado = publicar(exp, Path(soportes), anterior)
                    if pasado:
                        logger.info("  [%d/%d] %s: %s", n, total, numero, pasado)
                    limpia = limpiar(exp, Path(soportes), anterior) if args.limpiar else ""
                    if limpia:
                        logger.info("  [%d/%d] %s: %s", n, total, numero, limpia)
            except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
                logger.warning("  %s: error al armar (%s)", numero, e)
                exp.pendiente(f"error al armar: {explicar_error(e)}")
                exp.fallo = True
            cerrar(exp)
    finally:
        # Pase lo que pase, lo que se alcanzó a hacer queda escrito.
        for exp in paquete.expedientes.values():
            if not exp.estado_final:
                cerrar(exp)
        control = escribir_control(zona, paquete, bool(args.aplicar))
        escribir_inventario(zona, paquete, bool(args.aplicar))
        dicho = sys.argv[1:] if argv is None else list(argv)
        orden = [f'"{x}"' if (" " in x or "*" in x) else x for x in dicho]
        escribir_leeme(zona, paquete, bool(args.aplicar), orden)

    print()
    for renglon in renglones_de_pantalla(paquete):
        print(renglon)
    print()
    print(f"  Control    : {control or 'NO SE PUDO ESCRIBIR'}")
    print(f"  Inventario : {args.salida / NOMBRE_INVENTARIO}")
    print(f"  Léame      : {args.salida / NOMBRE_LEEME}")
    if not args.aplicar:
        print("\n  SIMULACIÓN: no se armó ningún folio. Con --aplicar se arman.")
    return 0 if control else 1


if __name__ == "__main__":
    raise SystemExit(main())
