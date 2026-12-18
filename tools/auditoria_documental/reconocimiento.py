"""Reconocimiento de una auditoría documental. SOLO LEE los originales.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS. Lo pidió
Yesid el 18-11-2026, y sus reglas están en `docs/DECISIONES_DEL_AUDITOR.md`,
sección 5.12, de GC-01 a GC-08. Esta es la primera etapa: verificar el entorno y
hacer un inventario inicial. La segunda (`procesar.py`: huellas, páginas y texto)
la aprobó Yesid el 19-11-2026 (GC-08).

QUÉ HACE
 1. Comprueba que existen las carpetas de origen y que se pueden leer.
 2. Comprueba el destino: que esté fuera de los orígenes. Lo crea con sus 15
    carpetas y prueba que se puede escribir en él.
 3. Mide el espacio libre del disco del destino y del disco C:, y la memoria.
 4. Identifica Windows, Python, Node y las herramientas de PDF, OCR, compresión
    y Office que ya están en el equipo. No instala nada.
 5. Hace el inventario inicial de cada archivo: ruta, nombre, extensión, tamaño,
    fecha, tipo según su contenido (los primeros bytes, no la extensión) y si se
    pudo leer. Los ZIP se listan por dentro, sin descomprimirlos, y también los
    ZIP que vienen dentro de otro ZIP (esos se leen en memoria).
 6. Si está PyMuPDF, toma una muestra de PDF y cuenta cuántos tienen texto
    digital y cuántos son escaneados, mirando hasta 6 páginas repartidas de cada
    uno. La muestra se toma aparte de los PDF sueltos y de los que están dentro
    de los ZIP, que se leen en memoria, sin sacarlos al disco. (La versión
    2026-11-18 solo miraba los sueltos: en el caso real eran 35 PDF de 0,06 GB,
    y los 26.385 que importaban estaban dentro de los ZIP.) Con la muestra
    estima cuántas páginas hay y cuántas necesitarían OCR. Mide también la
    velocidad de lectura.
 7. Describe cómo se llaman los archivos sin mostrar ningún nombre: la forma
    (letras = A, números = 9) y los códigos de soporte que el motor ya conoce
    (FEV, HEV, EPI…). Cuenta también los XML de factura y los RIPS.
 8. Guarda todo en SQLite (`14_BASE_DE_DATOS`) y en Excel
    (`01_INVENTARIO_DOCUMENTAL`). El informe completo y la bitácora del proyecto
    van en `00_CONTROL_Y_BITACORA`, y una copia de este programa en
    `13_HERRAMIENTAS_Y_SCRIPTS`, para saber con qué versión se hizo.

LO QUE NO HACE (etapas siguientes, cuando Yesid las apruebe): el SHA-256 de todo,
las páginas de todos los PDF, el OCR, la clasificación y las facturas. Un archivo
inventariado NO está auditado.

LOS ORIGINALES NO SE TOCAN (GC-02)
- Si el destino queda dentro de un origen, o un origen dentro del destino, el
  programa se detiene antes de escribir nada.
- Los originales solo se abren para leer: el comienzo de cada archivo, el índice
  de cada ZIP, los PDF de la muestra y los archivos de la prueba de velocidad.
  Ninguno se abre para escribir, ni se mueve, ni se renombra. Lo que está dentro
  de un ZIP (los PDF de la muestra y los ZIP de adentro) se lee en memoria: no se
  escribe ninguna copia al disco.
- Lo único que Windows puede cambiar al leer es la «fecha de último acceso», si
  el equipo la lleva. El contenido y la fecha de modificación no cambian. El
  hash de la etapa 2 queda como prueba: se puede volver a calcular al final.

PRIVACIDAD (GC-03)
Lo que sale en pantalla y en `RESUMEN_PARA_EL_CHAT.txt` son solo cifras: ni
nombres de archivo ni rutas internas, que pueden traer el nombre de un paciente.
Lo detallado se queda en el PC (SQLite, Excel e informe completo). La excepción
es `--buscar`: lista los nombres que coinciden con el patrón que se le dé.

SE PUEDE CORTAR (Ctrl+C) Y VOLVER A CORRER: sigue donde quedó, sin repetir lo
que ya está en la base.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import fnmatch
import glob
import hashlib
import importlib.metadata
import importlib.util
import io
import itertools
import json
import math
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
import zlib
from pathlib import Path

VERSION = "2026-11-19"

CARPETAS_DESTINO = (
    "00_CONTROL_Y_BITACORA",
    "01_INVENTARIO_DOCUMENTAL",
    "02_DOCUMENTOS_CLASIFICADOS",
    "03_OCR_Y_TEXTO_EXTRAIDO",
    "04_BASE_MAESTRA_FACTURAS",
    "05_AUDITORIA_CLINICA",
    "06_AUDITORIA_ECONOMICA",
    "07_AUDITORIA_JURIDICA",
    "08_CRUCE_DEMANDA_FACTURAS_SOPORTES",
    "09_HALLAZGOS_E_INCONSISTENCIAS",
    "10_INFORMES_POR_FACTURA",
    "11_INFORMES_CONSOLIDADOS",
    "12_PENDIENTES_DE_REVISION",
    "13_HERRAMIENTAS_Y_SCRIPTS",
    "14_BASE_DE_DATOS",
)
NOMBRE_BASE = "auditoria.db"
LOTE = 1000  # filas por cada escritura en la base
AVISO_CADA_SEG = 20  # «sigue vivo» al menos cada tanto
MAX_RUTA_WINDOWS = 260
FILAS_POR_HOJA = 1_000_000  # Excel admite 1.048.576 por hoja
PAGINAS_POR_PDF = 6  # las que se miran de cada PDF de la muestra, repartidas
TOPE_EN_MEMORIA = 512 * 1024**2  # lo más grande que se lee en memoria desde un ZIP

# Los códigos de soporte que el motor ya reconoce al comienzo del nombre de un
# soporte del HUS: los mismos de `_CLASE_POR_PREFIJO` en
# `app/services/extractor_folios.py` (una prueba los compara). Esta herramienta
# no importa el motor porque se copia sola a `13_HERRAMIENTAS_Y_SCRIPTS`. Solo
# estos se dejan a la vista al describir los nombres: cualquier otra palabra
# podría ser el nombre de un paciente.
_CODIGOS_DE_SOPORTE = frozenset(
    {
        "AUT",
        "CRC",
        "CUV",
        "DQX",
        "EPI",
        "FEV",
        "FVS",
        "HAM",
        "HAU",
        "HC",
        "HEV",
        "OPF",
        "PDE",
        "PDX",
        "RAN",
        "RIPS",
    }
)
# Lo que puede pasar al leer algo que está dentro de un ZIP dañado o raro.
_ERRORES_DE_ZIP = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    OSError,
    RuntimeError,  # cifrado: pide clave
    ValueError,
    KeyError,
    EOFError,
    NotImplementedError,  # una compresión que Python no lee
    zlib.error,
)

# ═══════════════════════════════════════════════════════════════════════
#  Tipo de archivo por su contenido
# ═══════════════════════════════════════════════════════════════════════

_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_OOXML = {
    "docx": "WORD",
    "docm": "WORD",
    "xlsx": "EXCEL",
    "xlsm": "EXCEL",
    "pptx": "POWERPOINT",
    "odt": "WORD",
    "ods": "EXCEL",
}
_OLE_POR_EXT = {"doc": "WORD", "xls": "EXCEL", "ppt": "POWERPOINT", "msg": "CORREO"}
_EXT_DE_TEXTO = {"txt", "csv", "log", "eml", "html", "htm", "rips", "ini"}
# Qué extensión le corresponde a cada tipo. Si no coincide, se marca: puede ser un
# archivo dañado o con la extensión cambiada.
_EXTENSIONES_DEL_TIPO = {
    "PDF": {"pdf"},
    "IMAGEN": {"jpg", "jpeg", "png", "tif", "tiff", "gif", "bmp", "jfif"},
    "WORD": {"doc", "docx", "docm", "rtf", "odt"},
    "EXCEL": {"xls", "xlsx", "xlsm", "ods"},
    "POWERPOINT": {"ppt", "pptx"},
    "ZIP": {"zip"},
    "RAR": {"rar"},
    "7Z": {"7z"},
    "GZIP": {"gz", "tgz"},
    "CORREO": {"msg", "eml"},
}


def tipo_por_contenido(cabeza: bytes, ext: str) -> str:
    """El tipo del archivo según sus primeros bytes (no según la extensión)."""
    ext = (ext or "").lower()
    if not cabeza:
        return "VACIO"
    if cabeza.startswith(b"%PDF"):
        return "PDF"
    if cabeza.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        return _OOXML.get(ext, "ZIP")
    if cabeza.startswith(_OLE):
        return _OLE_POR_EXT.get(ext, "OFFICE_ANTIGUO")
    if cabeza.startswith(b"\xff\xd8\xff") or cabeza.startswith(b"\x89PNG"):
        return "IMAGEN"
    if cabeza[:4] in (b"II*\x00", b"MM\x00*") or cabeza.startswith(b"GIF8"):
        return "IMAGEN"
    if cabeza.startswith(b"BM") and ext == "bmp":
        return "IMAGEN"
    if cabeza.startswith(b"Rar!"):
        return "RAR"
    if cabeza.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "7Z"
    if cabeza.startswith(b"\x1f\x8b"):
        return "GZIP"
    if cabeza.startswith(b"{\\rtf"):
        return "WORD"
    texto = cabeza.lstrip(b"\xef\xbb\xbf").lstrip()
    if texto.startswith(b"<"):
        if b"AttachedDocument" in cabeza or b"<Invoice" in cabeza:
            return "XML_FACTURA_ELECTRONICA"
        if b"ApplicationResponse" in cabeza:
            return "XML_RESPUESTA_DIAN"
        if texto[:200].lower().startswith((b"<!doctype html", b"<html")):
            return "HTML"
        return "XML"
    if texto.startswith((b"{", b"[")):
        if b'"numFactura"' in cabeza or b'"numDocumentoIdObligado"' in cabeza:
            return "JSON_RIPS"
        return "JSON"
    if ext == "eml":
        return "CORREO"
    if ext in _EXT_DE_TEXTO:
        return "TEXTO"
    return "DESCONOCIDO"


_TIPO_DE_LA_EXTENSION = {e: t for t, exts in _EXTENSIONES_DEL_TIPO.items() for e in exts}


def extension_no_coincide(tipo: str, ext: str) -> bool:
    """¿El contenido no es lo que dice la extensión? Un «.pdf» que no empieza como
    PDF, un «.xls» que es una página web… Puede ser un archivo dañado o con la
    extensión cambiada. Los vacíos se cuentan aparte."""
    if not tipo or tipo == "VACIO":
        return False
    ext = (ext or "").lower()
    esperado = _TIPO_DE_LA_EXTENSION.get(ext)
    if esperado is not None:
        return tipo != esperado
    esperadas = _EXTENSIONES_DEL_TIPO.get(tipo)
    return bool(esperadas) and ext not in esperadas


def _bytes_a_leer(ext: str) -> int:
    """Lo que se lee del comienzo. Para XML y JSON hace falta más, para saber si
    es una factura electrónica o un RIPS."""
    return 4096 if (ext or "").lower() in {"xml", "json", "txt", "", "eml"} else 64


# ═══════════════════════════════════════════════════════════════════════
#  Rutas
# ═══════════════════════════════════════════════════════════════════════


def ruta_para_abrir(raiz: Path, rel: str) -> str:
    """La ruta normal si cabe en el límite de Windows; si no, la larga. Algunas
    librerías (PyMuPDF) se llevan mejor con la normal."""
    normal = os.path.join(os.path.abspath(str(raiz)), rel)
    return normal if len(normal) < MAX_RUTA_WINDOWS - 10 else ruta_larga(normal)


def ruta_larga(p: str | Path) -> str:
    """En Windows, la ruta con el prefijo que permite pasar de 260 caracteres."""
    p = os.path.abspath(str(p))
    if os.name != "nt" or p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + p


def _normal(p: str | Path) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def esta_dentro(hijo: str | Path, padre: str | Path) -> bool:
    """¿`hijo` es `padre` o queda dentro de él?"""
    h, p = _normal(hijo), _normal(padre)
    try:
        return os.path.commonpath([h, p]) == p
    except ValueError:  # discos distintos en Windows
        return False


# ═══════════════════════════════════════════════════════════════════════
#  La base
# ═══════════════════════════════════════════════════════════════════════

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS ejecuciones (
    id INTEGER PRIMARY KEY, etapa TEXT, version TEXT, inicio TEXT, fin TEXT,
    parametros TEXT, resultado TEXT);
CREATE TABLE IF NOT EXISTS origenes (
    numero INTEGER PRIMARY KEY, ruta TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS archivos (
    id INTEGER PRIMARY KEY,
    origen INTEGER NOT NULL,
    ruta_relativa TEXT NOT NULL,
    nombre TEXT NOT NULL,
    extension TEXT,
    tamano INTEGER,
    modificado TEXT,
    tipo TEXT,
    extension_no_coincide INTEGER DEFAULT 0,
    legible INTEGER,
    error TEXT,
    largo_ruta INTEGER,
    sha256 TEXT,
    paginas INTEGER,
    estado TEXT DEFAULT 'INVENTARIADO',
    UNIQUE(origen, ruta_relativa));
CREATE TABLE IF NOT EXISTS carpetas_listas (
    origen INTEGER, ruta_relativa TEXT, PRIMARY KEY(origen, ruta_relativa));
CREATE TABLE IF NOT EXISTS carpetas_con_error (
    origen INTEGER, ruta_relativa TEXT, error TEXT, PRIMARY KEY(origen, ruta_relativa));
CREATE TABLE IF NOT EXISTS enlaces_no_seguidos (
    origen INTEGER, ruta_relativa TEXT, PRIMARY KEY(origen, ruta_relativa));
CREATE TABLE IF NOT EXISTS zips_listados (
    archivo_id INTEGER PRIMARY KEY, miembros INTEGER, error TEXT);
CREATE TABLE IF NOT EXISTS zip_miembros (
    archivo_id INTEGER NOT NULL, nombre_interno TEXT NOT NULL, extension TEXT,
    tamano INTEGER, tamano_comprimido INTEGER, cifrado INTEGER,
    UNIQUE(archivo_id, nombre_interno));
CREATE TABLE IF NOT EXISTS zips_en_zip_listados (
    archivo_id INTEGER NOT NULL, zip_interno TEXT NOT NULL, miembros INTEGER, error TEXT,
    PRIMARY KEY(archivo_id, zip_interno));
CREATE TABLE IF NOT EXISTS zip_en_zip_miembros (
    archivo_id INTEGER NOT NULL, zip_interno TEXT NOT NULL, nombre_interno TEXT NOT NULL,
    extension TEXT, tamano INTEGER, cifrado INTEGER,
    UNIQUE(archivo_id, zip_interno, nombre_interno));
-- La muestra de PDF. nombre_interno = '' es un PDF suelto; si no, es el PDF de
-- adentro del ZIP archivo_id. (La tabla muestra_pdf de la versión 2026-11-18
-- solo tenía los sueltos y las 3 primeras páginas: queda en las bases viejas y
-- ya no se usa.)
CREATE TABLE IF NOT EXISTS muestra_pdf_paginas (
    archivo_id INTEGER NOT NULL, nombre_interno TEXT NOT NULL DEFAULT '',
    tamano INTEGER, paginas INTEGER, paginas_revisadas INTEGER,
    paginas_con_texto INTEGER, protegido INTEGER, error TEXT,
    PRIMARY KEY(archivo_id, nombre_interno));
CREATE INDEX IF NOT EXISTS ix_archivos_tipo ON archivos(tipo);
"""


def abrir_base(ruta: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(ruta))
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(_ESQUEMA)
    return con


# ═══════════════════════════════════════════════════════════════════════
#  Avance
# ═══════════════════════════════════════════════════════════════════════


class Avance:
    """Dice en pantalla que sigue vivo, sin escribir nombres de archivo."""

    def __init__(self, salida=None):
        self.salida = salida or sys.stdout
        self.inicio = time.monotonic()
        self.ultimo = 0.0

    def decir(self, texto: str) -> None:
        print(texto, file=self.salida, flush=True)

    def cada_tanto(self, texto: str) -> None:
        ahora = time.monotonic()
        if ahora - self.ultimo >= AVISO_CADA_SEG:
            self.ultimo = ahora
            self.decir(f"  … {texto} ({_duracion(ahora - self.inicio)})")


def _duracion(seg: float) -> str:
    seg = int(seg)
    return f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}"


def _gb(n: int | float | None) -> str:
    return f"{(n or 0) / 1024**3:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _miles(n: int | float | None) -> str:
    return f"{round(n or 0):,}".replace(",", ".")


def _decimal(x: float, cifras: int = 1) -> str:
    """Con coma decimal, como se escribe aquí: 0,6 y no 0.6."""
    return f"{x:,.{cifras}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# ═══════════════════════════════════════════════════════════════════════
#  1 · El inventario de un origen
# ═══════════════════════════════════════════════════════════════════════


def _fila_de_archivo(raiz_larga: str, rel: str, entrada: os.DirEntry, numero: int) -> tuple:
    nombre = entrada.name
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    tamano, modificado, tipo, legible, error = None, None, None, 1, None
    try:
        st = entrada.stat(follow_symlinks=False)
        tamano = st.st_size
        modificado = dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
    except OSError as e:
        legible, error = 0, f"stat: {type(e).__name__}"
    if legible:
        try:
            with open(os.path.join(raiz_larga, rel), "rb") as f:  # solo lectura
                cabeza = f.read(_bytes_a_leer(ext))
            tipo = tipo_por_contenido(cabeza, ext)
        except OSError as e:
            legible, error = 0, f"lectura: {type(e).__name__}"
    no_coincide = int(bool(tipo) and extension_no_coincide(tipo, ext))
    # El largo que tendría la ruta normal en Windows (sin el prefijo largo).
    largo = len(raiz_larga.removeprefix("\\\\?\\")) + 1 + len(rel)
    return (
        numero,
        rel,
        nombre,
        ext,
        tamano,
        modificado,
        tipo,
        no_coincide,
        legible,
        error,
        largo,
    )


_PUNTO_DE_REPARACION = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT


def _es_enlace(entrada: os.DirEntry) -> bool:
    """Un acceso directo de carpeta (symlink o «junction» de Windows): no se sigue,
    para no recorrer dos veces lo mismo ni salirse del origen. Los archivos con
    punto de reparación (los de OneDrive, por ejemplo) sí se inventarían."""
    try:
        if entrada.is_symlink():
            return True
        if os.name == "nt" and entrada.is_dir(follow_symlinks=False):
            atributos = getattr(entrada.stat(follow_symlinks=False), "st_file_attributes", 0)
            return bool(atributos & _PUNTO_DE_REPARACION)
    except OSError:
        return False
    return False


def inventariar_origen(con: sqlite3.Connection, numero: int, raiz: Path, avance: Avance) -> None:
    """Recorre el origen sin cargarlo en memoria. Si se cortó antes, las carpetas
    ya listas no se vuelven a leer archivo por archivo."""
    raiz_larga = ruta_larga(raiz)
    listas = {
        r
        for (r,) in con.execute(
            "SELECT ruta_relativa FROM carpetas_listas WHERE origen=?", (numero,)
        )
    }
    pila = [""]
    filas: list[tuple] = []
    vistos = 0

    def guardar():
        nonlocal filas
        if filas:
            con.executemany(
                "INSERT OR IGNORE INTO archivos (origen, ruta_relativa, nombre, extension, "
                "tamano, modificado, tipo, extension_no_coincide, legible, error, largo_ruta) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                filas,
            )
            con.commit()
            filas = []

    while pila:
        rel_carpeta = pila.pop()
        ruta_carpeta = os.path.join(raiz_larga, rel_carpeta) if rel_carpeta else raiz_larga
        ya_lista = rel_carpeta in listas
        try:
            with os.scandir(ruta_carpeta) as it:
                # 18-12-2026: en orden de nombre, sin distinguir mayúsculas, como los entrega
                # NTFS en el PC. Otros discos los entregan en otro orden (el ext4 del CI de
                # GitHub, en uno que cambia de máquina en máquina), y de ese orden dependían
                # cuál de dos copias idénticas se lee y qué «3 primeros» renglones salen en el
                # informe. El mismo origen tiene que dar el mismo informe en cualquier equipo.
                entradas = sorted(it, key=lambda e: (e.name.upper(), e.name))
        except OSError as e:
            con.execute(
                "INSERT OR REPLACE INTO carpetas_con_error VALUES (?,?,?)",
                (numero, rel_carpeta, type(e).__name__),
            )
            con.commit()
            continue
        for entrada in entradas:
            rel = os.path.join(rel_carpeta, entrada.name) if rel_carpeta else entrada.name
            if _es_enlace(entrada):
                con.execute("INSERT OR IGNORE INTO enlaces_no_seguidos VALUES (?,?)", (numero, rel))
                continue
            try:
                es_carpeta = entrada.is_dir(follow_symlinks=False)
            except OSError:
                es_carpeta = False
            if es_carpeta:
                pila.append(rel)
                continue
            if ya_lista:
                continue
            filas.append(_fila_de_archivo(raiz_larga, rel, entrada, numero))
            vistos += 1
            if len(filas) >= LOTE:
                guardar()
            avance.cada_tanto(f"origen {numero}: {_miles(vistos)} archivos leídos")
        guardar()
        con.execute("INSERT OR IGNORE INTO carpetas_listas VALUES (?,?)", (numero, rel_carpeta))
        con.commit()
    guardar()


# ═══════════════════════════════════════════════════════════════════════
#  2 · Los ZIP por dentro, sin descomprimir
# ═══════════════════════════════════════════════════════════════════════


def listar_zips(con: sqlite3.Connection, raices: dict[int, Path], avance: Avance) -> None:
    pendientes = con.execute(
        "SELECT a.id, a.origen, a.ruta_relativa FROM archivos a "
        "LEFT JOIN zips_listados z ON z.archivo_id = a.id "
        "WHERE a.tipo = 'ZIP' AND z.archivo_id IS NULL ORDER BY a.id"
    ).fetchall()
    for n, (archivo_id, origen, rel) in enumerate(pendientes, 1):
        ruta = os.path.join(ruta_larga(raices[origen]), rel)
        miembros, error = 0, None
        try:
            with zipfile.ZipFile(ruta, "r") as zf:  # solo lee el índice del ZIP
                filas = []
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    interno = info.filename
                    ext = _extension_interna(interno)
                    filas.append(
                        (
                            archivo_id,
                            interno,
                            ext,
                            info.file_size,
                            info.compress_size,
                            int(bool(info.flag_bits & 0x1)),
                        )
                    )
                    if len(filas) >= LOTE:
                        con.executemany(
                            "INSERT OR IGNORE INTO zip_miembros VALUES (?,?,?,?,?,?)", filas
                        )
                        miembros += len(filas)
                        filas = []
                con.executemany("INSERT OR IGNORE INTO zip_miembros VALUES (?,?,?,?,?,?)", filas)
                miembros += len(filas)
        except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, RuntimeError, ValueError) as e:
            error = type(e).__name__
        con.execute(
            "INSERT OR REPLACE INTO zips_listados VALUES (?,?,?)", (archivo_id, miembros, error)
        )
        con.commit()
        avance.cada_tanto(f"ZIP {n} de {len(pendientes)} listados por dentro")


def _extension_interna(interno: str) -> str:
    """La extensión de un nombre de adentro de un ZIP («CARPETA/ARCHIVO.PDF» → «pdf»)."""
    base = interno.replace("\\", "/").rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[-1].lower() if "." in base else ""


def listar_zips_de_adentro(
    con: sqlite3.Connection, raices: dict[int, Path], avance: Avance
) -> None:
    """Los ZIP que vienen dentro de otro ZIP: se leen en memoria, sin sacarlos al
    disco, y se lista lo que traen. No se baja a un tercer nivel: un ZIP que venga
    ahí adentro queda contado como ZIP, nada más."""
    pendientes = con.execute(
        "SELECT m.archivo_id, a.origen, a.ruta_relativa, m.nombre_interno, m.tamano, m.cifrado "
        "FROM zip_miembros m JOIN archivos a ON a.id = m.archivo_id "
        "LEFT JOIN zips_en_zip_listados l "
        "ON l.archivo_id = m.archivo_id AND l.zip_interno = m.nombre_interno "
        "WHERE m.extension = 'zip' AND l.archivo_id IS NULL "
        "ORDER BY m.archivo_id, m.nombre_interno"
    ).fetchall()
    for n, (archivo_id, origen, rel, interno, tamano, cifrado) in enumerate(pendientes, 1):
        filas: list[tuple] = []
        error = None
        if cifrado:
            error = "cifrado"
        elif (tamano or 0) > TOPE_EN_MEMORIA:
            error = "muy grande para leerlo en memoria"
        else:
            try:
                with zipfile.ZipFile(os.path.join(ruta_larga(raices[origen]), rel)) as zf:
                    datos = zf.read(interno)  # en memoria; también revisa el CRC
                with zipfile.ZipFile(io.BytesIO(datos)) as adentro:
                    for info in adentro.infolist():
                        if info.is_dir():
                            continue
                        filas.append(
                            (
                                archivo_id,
                                interno,
                                info.filename,
                                _extension_interna(info.filename),
                                info.file_size,
                                int(bool(info.flag_bits & 0x1)),
                            )
                        )
            except _ERRORES_DE_ZIP as e:
                filas, error = [], type(e).__name__
            datos = b""
        con.executemany("INSERT OR IGNORE INTO zip_en_zip_miembros VALUES (?,?,?,?,?,?)", filas)
        con.execute(
            "INSERT OR REPLACE INTO zips_en_zip_listados VALUES (?,?,?,?)",
            (archivo_id, interno, len(filas), error),
        )
        con.commit()
        avance.cada_tanto(f"ZIP de adentro {n} de {len(pendientes)}")


# ═══════════════════════════════════════════════════════════════════════
#  3 · Muestra de PDF y velocidad de lectura
# ═══════════════════════════════════════════════════════════════════════


def _muestra(con: sqlite3.Connection, condicion: str, cuantos: int) -> list[tuple]:
    """Una muestra repetible (no depende del orden del disco ni del azar)."""
    return con.execute(
        f"SELECT id, origen, ruta_relativa, tamano FROM archivos WHERE {condicion} "
        "ORDER BY (id * 2654435761) % 4294967296 LIMIT ?",
        (cuantos,),
    ).fetchall()


def _pymupdf():
    """PyMuPDF si está instalado (con su nombre nuevo o el viejo), o None."""
    if importlib.util.find_spec("pymupdf") is not None:
        import pymupdf as fitz  # type: ignore[import-not-found]
    elif importlib.util.find_spec("fitz") is not None:
        import fitz  # type: ignore[import-not-found,no-redef]
    else:
        return None
    try:
        fitz.TOOLS.mupdf_display_errors(False)
    except Exception:  # noqa: BLE001 — versiones viejas
        pass  # adorno: en las versiones viejas de PyMuPDF no existe: se lee igual
    return fitz


def paginas_a_mirar(total: int) -> list[int]:
    """Hasta PAGINAS_POR_PDF páginas repartidas: la primera, la última y las de en
    medio. Un PDF de 90 páginas puede traer la factura digital adelante y la
    historia escaneada atrás: mirar solo las primeras lo confundiría."""
    k = min(PAGINAS_POR_PDF, total)
    if k <= 0:
        return []
    if k == 1:
        return [0]
    return sorted({round(i * (total - 1) / (k - 1)) for i in range(k)})


def _revisar_pdf(abrir) -> tuple[int, int, int, int, str | None]:
    """(páginas, páginas revisadas, de esas cuántas con texto, protegido, error).
    `abrir` devuelve el documento de PyMuPDF."""
    paginas = revisadas = con_texto = protegido = 0
    error = None
    try:
        doc = abrir()
        try:
            if doc.needs_pass:
                protegido = 1
            else:
                paginas = doc.page_count
                for i in paginas_a_mirar(paginas):
                    revisadas += 1
                    if len(doc[i].get_text("text").strip()) >= 30:
                        con_texto += 1
        finally:
            doc.close()
    except Exception as e:  # noqa: BLE001 — un PDF dañado no detiene la muestra
        error = type(e).__name__
    return paginas, revisadas, con_texto, protegido, error


def _guardar_en_la_muestra(con, archivo_id: int, interno: str, tamano, revision: tuple) -> None:
    con.execute(
        "INSERT OR REPLACE INTO muestra_pdf_paginas VALUES (?,?,?,?,?,?,?,?)",
        (archivo_id, interno, tamano, *revision),
    )
    con.commit()


def muestra_de_pdf(
    con: sqlite3.Connection, raices: dict[int, Path], cuantos: int, avance: Avance
) -> str:
    """Abre (solo para leer) hasta `cuantos` PDF sueltos y hasta `cuantos` de los
    que están dentro de los ZIP, y mira si sus páginas traen texto digital. Los de
    adentro de un ZIP se leen en memoria: no se escribe ninguna copia al disco.
    Devuelve «» si se hizo, o por qué no."""
    if cuantos <= 0:
        return "no se pidió"
    fitz = _pymupdf()
    if fitz is None:
        return "falta PyMuPDF"
    hechos = set(con.execute("SELECT archivo_id, nombre_interno FROM muestra_pdf_paginas"))

    # 1 · Los PDF sueltos.
    for archivo_id, origen, rel, tamano in _muestra(con, "tipo='PDF' AND legible=1", cuantos):
        if (archivo_id, "") in hechos:
            continue
        ruta = ruta_para_abrir(raices[origen], rel)
        _guardar_en_la_muestra(con, archivo_id, "", tamano, _revisar_pdf(lambda: fitz.open(ruta)))
        avance.cada_tanto("muestra de los PDF sueltos")

    # 2 · Los PDF de adentro de los ZIP. Se escogen con la misma regla repetible y
    # se ordenan por ZIP, para abrir cada ZIP una sola vez.
    elegidos = con.execute(
        "SELECT m.archivo_id, a.origen, a.ruta_relativa, m.nombre_interno, m.tamano "
        "FROM zip_miembros m JOIN archivos a ON a.id = m.archivo_id "
        "JOIN zips_listados z ON z.archivo_id = m.archivo_id "
        "WHERE m.extension = 'pdf' AND m.cifrado = 0 AND z.error IS NULL "
        "ORDER BY (m.rowid * 2654435761) % 4294967296 LIMIT ?",
        (cuantos,),
    ).fetchall()
    pendientes = sorted(e for e in elegidos if (e[0], e[3]) not in hechos)
    hechos_aqui = 0
    for archivo_id, grupo in itertools.groupby(pendientes, key=lambda e: e[0]):
        grupo = list(grupo)
        _, origen, rel, _, _ = grupo[0]
        try:
            zf = zipfile.ZipFile(os.path.join(ruta_larga(raices[origen]), rel))
        except _ERRORES_DE_ZIP as e:
            for *_, interno, tamano in grupo:
                _guardar_en_la_muestra(
                    con, archivo_id, interno, tamano, (0, 0, 0, 0, type(e).__name__)
                )
            continue
        with zf:
            for *_, interno, tamano in grupo:
                if (tamano or 0) > TOPE_EN_MEMORIA:
                    revision = (0, 0, 0, 0, "muy grande para leerlo en memoria")
                else:
                    try:
                        datos = zf.read(interno)  # en memoria; también revisa el CRC
                    except _ERRORES_DE_ZIP as e:
                        revision = (0, 0, 0, 0, type(e).__name__)
                    else:
                        if b"%PDF" not in datos[:1024]:
                            revision = (0, 0, 0, 0, "no es PDF")
                        else:
                            revision = _revisar_pdf(
                                lambda d=datos: fitz.open(stream=d, filetype="pdf")
                            )
                    datos = b""
                _guardar_en_la_muestra(con, archivo_id, interno, tamano, revision)
                hechos_aqui += 1
                avance.cada_tanto(
                    f"muestra de los PDF de adentro de los ZIP: {_miles(hechos_aqui)}"
                    f" de {_miles(len(pendientes))}"
                )
    return ""


def velocidad_de_lectura(
    con: sqlite3.Connection, raices: dict[int, Path], mb: int, avance: Avance
) -> float | None:
    """Lee (y hashea) una muestra de hasta `mb` MB para medir los MB por segundo."""
    if mb <= 0:
        return None
    tope = mb * 1024 * 1024
    leidos = 0
    inicio = time.monotonic()
    for _id, origen, rel, tamano in _muestra(con, "legible=1 AND tamano > 0", 5000):
        if leidos >= tope:
            break
        h = hashlib.sha256()
        try:
            with open(os.path.join(ruta_larga(raices[origen]), rel), "rb") as f:
                while leidos < tope:
                    bloque = f.read(1024 * 1024)
                    if not bloque:
                        break
                    h.update(bloque)
                    leidos += len(bloque)
        except OSError:
            continue  # adorno: un archivo que no se deja leer no cuenta para medir la velocidad
        avance.cada_tanto("midiendo la velocidad de lectura")
    segundos = time.monotonic() - inicio
    if leidos < 1024 * 1024 or segundos <= 0:
        return None
    return leidos / 1024 / 1024 / segundos


# ═══════════════════════════════════════════════════════════════════════
#  4 · Las herramientas del equipo
# ═══════════════════════════════════════════════════════════════════════

_MODULOS = (
    ("pymupdf", "PyMuPDF", "PyMuPDF"),
    ("pdfplumber", "pdfplumber", "pdfplumber"),
    ("pypdf", "pypdf", "pypdf"),
    ("PyPDF2", "PyPDF2", "PyPDF2"),
    ("openpyxl", "openpyxl", "openpyxl"),
    ("docx", "python-docx", "python-docx"),
    ("pandas", "pandas", "pandas"),
    ("cv2", "OpenCV", "opencv-python"),
    ("PIL", "Pillow", "Pillow"),
    ("pytesseract", "pytesseract", "pytesseract"),
    ("ocrmypdf", "OCRmyPDF (librería)", "ocrmypdf"),
    ("camelot", "camelot (tablas)", "camelot-py"),
    ("extract_msg", "extract-msg (correos .msg)", "extract-msg"),
    ("py7zr", "py7zr (7z)", "py7zr"),
    ("rarfile", "rarfile", "rarfile"),
    ("lxml", "lxml", "lxml"),
)


def _correr(cmd: list[str]) -> str | None:
    """La primera línea que contesta el programa, o None si no está."""
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    salida = (r.stdout or "") + (r.stderr or "")
    linea = next((x.strip() for x in salida.splitlines() if x.strip()), "")
    return linea[:120] or ("respondió" if r.returncode == 0 else None)


def _ejecutable(nombre: str, conocidas: tuple[str, ...] = ()) -> str | None:
    hallado = shutil.which(nombre)
    if hallado:
        return hallado
    for patron in conocidas:
        for p in sorted(glob.glob(patron), reverse=True):  # la versión más nueva primero
            if os.path.isfile(p):
                return p
    return None


def herramientas() -> dict:
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    externos = {
        "Tesseract (OCR)": (
            "tesseract",
            (rf"{pf}\Tesseract-OCR\tesseract.exe", rf"{pf86}\Tesseract-OCR\tesseract.exe"),
            ["--version"],
        ),
        "OCRmyPDF": ("ocrmypdf", (), ["--version"]),
        "Ghostscript": ("gswin64c", (rf"{pf}\gs\*\bin\gswin64c.exe",), ["--version"]),
        "Poppler (pdftotext)": ("pdftotext", (), ["-v"]),
        "qpdf": ("qpdf", (rf"{pf}\qpdf*\bin\qpdf.exe",), ["--version"]),
        "7-Zip": ("7z", (rf"{pf}\7-Zip\7z.exe",), []),
        "WinRAR / UnRAR": ("unrar", (rf"{pf}\WinRAR\UnRAR.exe",), []),
        "LibreOffice": ("soffice", (rf"{pf}\LibreOffice\program\soffice.exe",), ["--version"]),
        "Node.js": ("node", (), ["--version"]),
    }
    salida: dict = {
        "windows": platform.platform(),
        "python": f"{platform.python_version()} ({sys.executable})",
        "procesadores": os.cpu_count(),
        "memoria_gb": _memoria_gb(),
        "rutas_largas_habilitadas": _rutas_largas_habilitadas(),
        "externos": {},
        "modulos": {},
        "office": _office(),
    }
    for nombre, (exe, conocidas, args) in externos.items():
        ruta = _ejecutable(exe, conocidas)
        version = _correr([ruta, *args]) if ruta and args else ("está" if ruta else None)
        salida["externos"][nombre] = version
    tess = _ejecutable("tesseract", externos["Tesseract (OCR)"][1])
    if tess:
        idiomas = _correr_todo([tess, "--list-langs"])
        salida["tesseract_espanol"] = "spa" in (idiomas or "").split()
    for modulo, nombre, distribucion in _MODULOS:
        if importlib.util.find_spec(modulo) is None:
            salida["modulos"][nombre] = None
            continue
        try:
            salida["modulos"][nombre] = importlib.metadata.version(distribucion)
        except importlib.metadata.PackageNotFoundError:
            salida["modulos"][nombre] = "está"
    return salida


def _correr_todo(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return None


def _memoria_gb() -> float | None:
    if os.name != "nt":
        try:
            return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3, 1)
        except (ValueError, OSError, AttributeError):
            return None
    import ctypes

    class _Estado(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    estado = _Estado()
    estado.dwLength = ctypes.sizeof(_Estado)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):  # type: ignore[attr-defined]
        return round(estado.ullTotalPhys / 1024**3, 1)
    return None


def _rutas_largas_habilitadas() -> bool | None:
    if os.name != "nt":
        return None
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem"
        ) as k:
            return bool(winreg.QueryValueEx(k, "LongPathsEnabled")[0])
    except OSError:
        return False


def _office() -> dict:
    if os.name != "nt":
        return {}
    import winreg

    salida = {}
    for nombre, clave in (("Excel", "Excel.Application"), ("Word", "Word.Application")):
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, clave):
                salida[nombre] = True
        except OSError:
            salida[nombre] = False
    return salida


def espacio(ruta: Path) -> dict:
    """Libre y total del disco de `ruta`, y del C: en Windows."""
    salida = {}
    discos = {Path(ruta).anchor or str(ruta)}
    if os.name == "nt":
        discos.add("C:\\")
    for d in sorted(discos):
        try:
            u = shutil.disk_usage(d)
            salida[d] = {"libre": u.free, "total": u.total}
        except OSError:
            salida[d] = None
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  5 · El resumen (solo cifras) y el informe completo (se queda en el PC)
# ═══════════════════════════════════════════════════════════════════════


def cifras(con: sqlite3.Connection, origenes: dict[int, Path]) -> dict:
    c = {}
    for n in origenes:
        fila = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(tamano),0), "
            "SUM(CASE WHEN legible=0 THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN tamano=0 THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN largo_ruta > ? THEN 1 ELSE 0 END), "
            "MAX(largo_ruta) FROM archivos WHERE origen=?",
            (MAX_RUTA_WINDOWS, n),
        ).fetchone()
        carpetas = con.execute(
            "SELECT COUNT(*) FROM carpetas_listas WHERE origen=?", (n,)
        ).fetchone()[0]
        errores = con.execute(
            "SELECT COUNT(*) FROM carpetas_con_error WHERE origen=?", (n,)
        ).fetchone()[0]
        enlaces = con.execute(
            "SELECT COUNT(*) FROM enlaces_no_seguidos WHERE origen=?", (n,)
        ).fetchone()[0]
        c[n] = {
            "archivos": fila[0],
            "bytes": fila[1],
            "no_legibles": fila[2] or 0,
            "vacios": fila[3] or 0,
            "rutas_largas": fila[4] or 0,
            "ruta_mas_larga": fila[5] or 0,
            "carpetas": carpetas,
            "carpetas_sin_permiso": errores,
            "enlaces": enlaces,
        }
    return c


def _tabla(filas: list[tuple], titulos: tuple[str, ...]) -> list[str]:
    anchos = [
        max(len(str(t)), *(len(str(f[i])) for f in filas)) if filas else len(t)
        for i, t in enumerate(titulos)
    ]
    lineas = ["  " + "  ".join(str(t).ljust(a) for t, a in zip(titulos, anchos))]
    for f in filas:
        lineas.append(
            "  "
            + "  ".join(
                str(v).rjust(a) if i else str(v).ljust(a) for i, (v, a) in enumerate(zip(f, anchos))
            )
        )
    return lineas


_SEPARADOR = re.compile(r"[_\s.\-]+")


def _base_del_nombre(nombre: str) -> str:
    return nombre.replace("\\", "/").rsplit("/", 1)[-1]


def _enmascarar(trozo: str) -> str:
    if trozo.isalpha() and trozo.upper() in _CODIGOS_DE_SOPORTE:
        return trozo.upper()
    return "".join("9" if c.isdigit() else "A" if c.isalpha() else c for c in trozo)


def forma_del_nombre(nombre: str) -> str:
    """Cómo es un nombre, sin decir cuál es: las letras pasan a «A» y los números a
    «9». Solo quedan a la vista los separadores, la extensión y los códigos de
    soporte que el motor ya conoce (FEV, HEV, EPI…): cualquier otra palabra puede
    ser el nombre de un paciente (GC-03). «D07_804006936_SOPORTES.1.zip» queda
    «A99_999999999_AAAAAAAA.9.zip»."""
    base = _base_del_nombre(nombre)
    ext = ""
    if "." in base:
        base, ext = base.rsplit(".", 1)
    partes, pos = [], 0
    for m in _SEPARADOR.finditer(base):
        partes.append(_enmascarar(base[pos : m.start()]))
        partes.append(m.group())
        pos = m.end()
    partes.append(_enmascarar(base[pos:]))
    forma = "".join(partes)
    if len(forma) > 70:
        forma = forma[:69] + "…"
    return f"{forma}.{ext.lower()}" if ext else forma


def codigo_del_comienzo(nombre: str) -> str | None:
    """El código de soporte con que empieza el nombre (FEV, HEV, EPI…), si es uno
    de los que el motor conoce."""
    primero = _SEPARADOR.split(_base_del_nombre(nombre), maxsplit=1)[0].upper()
    return primero if primero in _CODIGOS_DE_SOPORTE else None


def total_estimado(
    valores: list[float], poblacion: int
) -> tuple[float, float | None, float | None] | None:
    """El total de la población que sale de una muestra al azar (promedio × N) y su
    rango probable (95 %), con la corrección por población finita. Si la muestra es
    toda la población, el total es exacto y el rango se cierra. Con un solo dato no
    hay rango."""
    n = len(valores)
    if n == 0 or poblacion <= 0:
        return None
    media = sum(valores) / n
    total = media * poblacion
    if n >= poblacion:
        return total, total, total
    if n < 2:
        return total, None, None
    varianza = sum((v - media) ** 2 for v in valores) / (n - 1)
    margen = (
        1.96 * poblacion * math.sqrt(varianza / n) * math.sqrt((poblacion - n) / (poblacion - 1))
    )
    return total, max(0.0, total - margen), total + margen


_FUERA_DE_LA_MUESTRA = {
    "no es PDF": "dicen .pdf y no son PDF",
    "muy grande para leerlo en memoria": "muy grandes para la muestra",
}


def _cuentas_de_la_muestra(filas: list[tuple]) -> dict:
    c = collections.Counter()
    paginas, para_ocr = [], []
    for pags, revisadas, con_texto, protegido, error in filas:
        if error in _FUERA_DE_LA_MUESTRA:
            c[_FUERA_DE_LA_MUESTRA[error]] += 1
            continue
        if error:
            c["dañados o que no abren"] += 1
            continue
        if protegido:
            c["protegidos con clave"] += 1
            continue
        if not revisadas:
            c["sin páginas"] += 1
        elif con_texto == revisadas:
            c["con texto digital"] += 1
        elif con_texto == 0:
            c["escaneados"] += 1
        else:
            c["mixtos"] += 1
        paginas.append(pags or 0)
        para_ocr.append((pags or 0) * (1 - con_texto / revisadas) if revisadas else 0)
    c["revisados"] = len(filas)
    return {"cuentas": c, "paginas": paginas, "para_ocr": para_ocr}


def _seccion_de_la_muestra(con: sqlite3.Connection) -> list[str]:
    grupos = {
        "sueltos": (
            con.execute("SELECT COUNT(*) FROM archivos WHERE tipo='PDF'").fetchone()[0],
            "nombre_interno = ''",
        ),
        "dentro de los ZIP": (
            con.execute("SELECT COUNT(*) FROM zip_miembros WHERE extension='pdf'").fetchone()[0],
            "nombre_interno <> ''",
        ),
    }
    datos = {}
    for titulo, (poblacion, condicion) in grupos.items():
        filas = con.execute(
            "SELECT paginas, paginas_revisadas, paginas_con_texto, protegido, error "
            f"FROM muestra_pdf_paginas WHERE {condicion}"
        ).fetchall()
        datos[titulo] = (poblacion, _cuentas_de_la_muestra(filas))

    def celda(titulo: str, que: str) -> str:
        poblacion, d = datos[titulo]
        c, n = d["cuentas"], d["cuentas"]["revisados"]
        if que == "revisados":
            return f"{_miles(n)} de {_miles(poblacion)}"
        if que == "promedio":
            return _decimal(sum(d["paginas"]) / len(d["paginas"])) if d["paginas"] else "—"
        if que in ("total", "ocr"):
            valores = d["paginas" if que == "total" else "para_ocr"]
            est = total_estimado(valores, poblacion)
            if est is None:
                return "—"
            total, bajo, alto = est
            todos = len(valores) >= poblacion  # se miró cada PDF: no hay rango
            if que == "total" and todos:
                return f"{_miles(total)} (contadas)"
            rango = (
                f" (entre {_miles(bajo)} y {_miles(alto)})"
                if bajo is not None and not todos
                else ""
            )
            return f"≈ {_miles(total)}{rango}"
        valor = c.get(que, 0)
        return f"{_miles(valor)} ({100 * valor / n:.0f} %)" if n else "0"

    filas = [("revisados", "revisados")]
    for que in (
        "con texto digital",
        "escaneados",
        "mixtos",
        "sin páginas",
        "protegidos con clave",
        "dañados o que no abren",
        *_FUERA_DE_LA_MUESTRA.values(),
    ):
        if que in _FUERA_DE_LA_MUESTRA.values() and not any(
            d["cuentas"].get(que) for _, d in datos.values()
        ):
            continue
        etiqueta = {
            "con texto digital": "con texto digital (en todas las páginas miradas)",
            "escaneados": "escaneados (ninguna página con texto)",
            "mixtos": "mixtos (unas páginas con texto y otras no)",
        }.get(que, que)
        filas.append((etiqueta, que))
    filas += [
        ("páginas por PDF, en promedio", "promedio"),
        ("páginas en total", "total"),
        ("páginas sin texto, que necesitarían OCR", "ocr"),
    ]
    L = [
        f"MUESTRA DE PDF (escogidos con una regla fija, repetible; de cada uno se miran hasta"
        f" {PAGINAS_POR_PDF} páginas repartidas)",
        "  Los de adentro de los ZIP se leen en memoria: no se saca ninguna copia al disco.",
    ]
    L += _tabla(
        [(etiqueta, *(celda(t, que) for t in datos)) for etiqueta, que in filas],
        ("", *datos),
    )
    L.append(
        "  ≈ es un estimado de la muestra, con su rango probable (95 %); no está contado."
        " Las páginas para OCR salen de las páginas miradas de cada PDF."
    )
    L.append("")
    return L


def _seccion_de_los_nombres(con: sqlite3.Connection) -> list[str]:
    sueltos = [n for (n,) in con.execute("SELECT nombre FROM archivos")]
    adentro = [n for (n,) in con.execute("SELECT nombre_interno FROM zip_miembros")]
    adentro += [n for (n,) in con.execute("SELECT nombre_interno FROM zip_en_zip_miembros")]
    L = [
        "LOS NOMBRES, SIN DECIR NINGUNO (letras = A, números = 9; solo quedan a la vista"
        " los códigos de soporte que el motor conoce)"
    ]
    for titulo, nombres in (("sueltos", sueltos), ("dentro de los ZIP", adentro)):
        if not nombres:
            continue
        formas = collections.Counter(forma_del_nombre(n) for n in nombres)
        L.append(
            f"  {titulo}: {_miles(len(nombres))} archivos, con {_miles(len(formas))} formas"
            " de nombre. Las más comunes:"
        )
        L += [
            "  " + linea
            for linea in _tabla(
                [(f, _miles(c)) for f, c in formas.most_common(10)], ("forma", "archivos")
            )
        ]
    if adentro:
        codigos = collections.Counter(codigo_del_comienzo(n) for n in adentro)
        conocidos = sorted(((c, k) for k, c in codigos.items() if k), key=lambda x: (-x[0], x[1]))
        partes = [f"{k} {_miles(c)}" for c, k in conocidos] or ["ninguno"]
        L.append(
            "  código de soporte al comienzo del nombre, dentro de los ZIP: "
            + " · ".join(partes)
            + f" · sin código conocido: {_miles(codigos.get(None, 0))}"
        )
    L.append("")
    return L


def armar_resumen(
    con: sqlite3.Connection,
    origenes: dict[int, Path],
    destino: Path,
    ambiente: dict,
    lugar: dict,
    muestra_estado: str,
    mb_s: float | None,
    buscar: list[str],
    duracion: float,
) -> str:
    """Solo cifras: ni nombres de archivo ni rutas internas (GC-03)."""
    L: list[str] = []
    L.append(
        f"RECONOCIMIENTO DE LA AUDITORÍA — {dt.datetime.now():%d-%m-%Y %H:%M} — versión {VERSION}"
    )
    L.append("Solo se leyó. Nada se escribió, movió ni renombró en los orígenes.")
    L.append("")
    c = cifras(con, origenes)
    total_arch = sum(v["archivos"] for v in c.values())
    total_bytes = sum(v["bytes"] for v in c.values())
    for n, raiz in origenes.items():
        v = c[n]
        L.append(f"ORIGEN {n}: {raiz}")
        L.append(
            f"  {_miles(v['archivos'])} archivos en {_miles(v['carpetas'])} carpetas, {_gb(v['bytes'])} GB"
        )
        L.append(
            f"  no se pudieron leer: {_miles(v['no_legibles'])} · vacíos (0 bytes): {_miles(v['vacios'])}"
            f" · carpetas sin permiso: {_miles(v['carpetas_sin_permiso'])}"
            f" · accesos directos o enlaces no seguidos: {_miles(v['enlaces'])}"
        )
        L.append(
            f"  rutas de más de {MAX_RUTA_WINDOWS} caracteres: {_miles(v['rutas_largas'])}"
            f" (la más larga: {v['ruta_mas_larga']})"
        )
    L.append(f"TOTAL: {_miles(total_arch)} archivos, {_gb(total_bytes)} GB")
    L.append("")
    L.append(f"DESTINO: {destino} — fuera de los orígenes, con sus 15 carpetas, se puede escribir")
    for disco, u in lugar.items():
        if u:
            aviso = (
                "  ← POCO: los temporales del proceso deben ir a D:"
                if disco.upper().startswith("C") and u["libre"] < 10 * 1024**3
                else ""
            )
            L.append(f"ESPACIO {disco} {_gb(u['libre'])} GB libres de {_gb(u['total'])} GB{aviso}")
    L.append("")
    L.append("TIPOS DE ARCHIVO, POR SU CONTENIDO")
    filas = con.execute(
        "SELECT COALESCE(tipo,'(sin leer)'), COUNT(*), COALESCE(SUM(tamano),0) FROM archivos "
        "GROUP BY 1 ORDER BY 3 DESC"
    ).fetchall()
    L += _tabla([(t, _miles(n), _gb(b)) for t, n, b in filas], ("tipo", "archivos", "GB"))
    mal = con.execute("SELECT COUNT(*) FROM archivos WHERE extension_no_coincide=1").fetchone()[0]
    L.append(f"  con la extensión que no corresponde a su contenido: {_miles(mal)}")
    L.append("")
    L.append("EXTENSIONES MÁS FRECUENTES")
    filas = con.execute(
        "SELECT COALESCE(NULLIF(extension,''),'(sin)'), COUNT(*), COALESCE(SUM(tamano),0) FROM archivos "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 15"
    ).fetchall()
    L += _tabla([(e, _miles(n), _gb(b)) for e, n, b in filas], ("extensión", "archivos", "GB"))
    L.append("")
    z = con.execute(
        "SELECT COUNT(*), SUM(miembros), SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) FROM zips_listados"
    ).fetchone()
    if z[0]:
        dentro = con.execute(
            "SELECT COALESCE(SUM(tamano),0), SUM(cifrado), "
            "SUM(CASE WHEN extension='zip' THEN 1 ELSE 0 END) FROM zip_miembros"
        ).fetchone()
        L.append("ZIP (listados por dentro, sin descomprimir)")
        L.append(
            f"  {_miles(z[0])} ZIP · {_miles(z[1])} archivos adentro · {_gb(dentro[0])} GB al descomprimir"
            f" · cifrados: {_miles(dentro[1])} · ZIP dentro de ZIP: {_miles(dentro[2])}"
            f" · no se pudieron abrir: {_miles(z[2])}"
        )
        filas = con.execute(
            "SELECT COALESCE(NULLIF(extension,''),'(sin)'), COUNT(*), COALESCE(SUM(tamano),0) "
            "FROM zip_miembros GROUP BY 1 ORDER BY 2 DESC LIMIT 10"
        ).fetchall()
        L += _tabla([(e, _miles(n), _gb(b)) for e, n, b in filas], ("adentro", "archivos", "GB"))
        zz = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(miembros),0), "
            "SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) FROM zips_en_zip_listados"
        ).fetchone()
        if zz[0]:
            adentro = con.execute(
                "SELECT COALESCE(NULLIF(extension,''),'(sin)'), COUNT(*), COALESCE(SUM(tamano),0) "
                "FROM zip_en_zip_miembros GROUP BY 1 ORDER BY 2 DESC LIMIT 5"
            ).fetchall()
            detalle = ", ".join(f"{e} {_miles(n)} ({_gb(b)} GB)" for e, n, b in adentro)
            L.append(
                f"  ZIP de adentro, leídos en memoria: {_miles(zz[0])} · traen {_miles(zz[1])} archivos"
                + (f": {detalle}" if detalle else "")
                + f" · no se pudieron abrir: {_miles(zz[2])}"
            )
        L.append("")
    sueltos_xml = con.execute(
        "SELECT COUNT(*) FROM archivos WHERE tipo IN "
        "('XML_FACTURA_ELECTRONICA','XML_RESPUESTA_DIAN','JSON_RIPS')"
    ).fetchone()[0]
    adentro_xml = con.execute(
        "SELECT (SELECT COUNT(*) FROM zip_miembros WHERE extension IN ('xml','json')) + "
        "(SELECT COUNT(*) FROM zip_en_zip_miembros WHERE extension IN ('xml','json'))"
    ).fetchone()[0]
    L.append(
        f"FACTURAS ELECTRÓNICAS EN XML Y RIPS EN JSON: {_miles(sueltos_xml)} sueltos (por su contenido)"
        f" · {_miles(adentro_xml)} XML o JSON dentro de los ZIP (por la extensión)"
    )
    L.append("")
    dup = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(sobra),0), COALESCE(SUM(CASE WHEN origenes > 1 THEN 1 ELSE 0 END),0) "
        "FROM (SELECT (COUNT(*)-1)*tamano AS sobra, COUNT(DISTINCT origen) AS origenes FROM archivos "
        "WHERE tamano > 0 GROUP BY lower(nombre), tamano HAVING COUNT(*) > 1)"
    ).fetchone()
    L.append("POSIBLES DUPLICADOS (mismo nombre y tamaño; se confirman con el hash)")
    L.append(
        f"  sueltos: {_miles(dup[0])} grupos, {_gb(dup[1])} GB repetidos"
        f" ({_miles(dup[2])} de esos grupos tienen copia en los dos orígenes)"
    )
    grupos: dict[tuple[str, int], set[int]] = {}
    for archivo_id, interno, tamano in con.execute(
        "SELECT archivo_id, nombre_interno, tamano FROM zip_miembros WHERE tamano > 0"
    ):
        base = interno.replace("\\", "/").rsplit("/", 1)[-1].lower()
        grupos.setdefault((base, tamano), set()).add(archivo_id)
    repetidos = [(clave, ids) for clave, ids in grupos.items() if len(ids) > 1]
    L.append(
        f"  dentro de los ZIP: {_miles(len(repetidos))} grupos con el mismo nombre y tamaño en ZIP"
        f" distintos, {_gb(sum((len(ids) - 1) * clave[1] for clave, ids in repetidos))} GB repetidos"
    )
    L.append("")
    if muestra_estado:
        L.append(f"MUESTRA DE PDF: no se hizo ({muestra_estado})")
        L.append("")
    else:
        L += _seccion_de_la_muestra(con)
    L += _seccion_de_los_nombres(con)
    if mb_s:
        L.append(
            f"VELOCIDAD DE LECTURA: {mb_s:,.0f} MB/s → leer todo una vez (para el SHA-256) tomaría"
            f" unas {_decimal(total_bytes / 1024 / 1024 / mb_s / 3600)} horas (estimado; cambia con el disco)"
        )
        L.append("")
    L.append("HERRAMIENTAS DEL EQUIPO (no se instaló nada)")
    L.append(f"  Windows: {ambiente['windows']}")
    L.append(f"  Python: {ambiente['python']}")
    L.append(
        f"  procesadores: {ambiente['procesadores']} · memoria: {ambiente['memoria_gb']} GB"
        f" · rutas largas habilitadas en Windows: {_si_no(ambiente['rutas_largas_habilitadas'])}"
    )
    for nombre, version in ambiente["externos"].items():
        L.append(f"  {nombre}: {version or 'NO'}")
    if "tesseract_espanol" in ambiente:
        L.append(f"  Tesseract con español (spa): {_si_no(ambiente['tesseract_espanol'])}")
    for nombre, version in ambiente["modulos"].items():
        L.append(f"  librería {nombre}: {version or 'NO'}")
    for nombre, hay in ambiente.get("office", {}).items():
        L.append(f"  Microsoft {nombre}: {_si_no(hay)}")
    L.append("")
    for patron in buscar:
        p = patron.lower()
        sueltos = sorted(
            {
                n
                for (n,) in con.execute("SELECT nombre FROM archivos")
                if fnmatch.fnmatch(n.lower(), p)
            }
        )
        en_zip = sorted(
            {
                n.rsplit("/", 1)[-1]
                for (n,) in con.execute("SELECT nombre_interno FROM zip_miembros")
                if fnmatch.fnmatch(n.rsplit("/", 1)[-1].lower(), p)
            }
        )
        L.append(
            f"BÚSQUEDA «{patron}»: {_miles(len(sueltos))} archivo(s) sueltos y "
            f"{_miles(len(en_zip))} dentro de ZIP con ese nombre"
        )
        L += [f"  {n}" for n in sueltos[:50]]
        L += [f"  (dentro de un ZIP) {n}" for n in en_zip[:50]]
        if len(sueltos) > 50 or len(en_zip) > 50:
            L.append("  … y más (en la base)")
        L.append("")
    L.append(f"El reconocimiento tardó {_duracion(duracion)}.")
    L.append(
        "Estado: todo queda INVENTARIADO. Nada está procesado, con OCR, clasificado, relacionado,"
        " auditado ni verificado."
    )
    return "\n".join(L) + "\n"


def _si_no(v) -> str:
    return "sí" if v else ("no se sabe" if v is None else "no")


# ═══════════════════════════════════════════════════════════════════════
#  6 · Excel o CSV, bitácora y copia del programa
# ═══════════════════════════════════════════════════════════════════════


_NO_VALE_EN_EXCEL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _para_excel(fila) -> list:
    return [_NO_VALE_EN_EXCEL.sub("?", v) if isinstance(v, str) else v for v in fila]


def exportar_inventario(con: sqlite3.Connection, carpeta: Path, marca: str, resumen: str) -> Path:
    """El inventario en Excel (si está openpyxl) o en CSV. Nunca sobrescribe."""
    consultas = {
        "Archivos": (
            "SELECT a.id, a.origen, a.ruta_relativa, a.nombre, a.extension, a.tamano, a.modificado, "
            "a.tipo, a.extension_no_coincide, a.legible, a.error, a.largo_ruta, a.estado "
            "FROM archivos a ORDER BY a.origen, a.ruta_relativa",
            (
                "id",
                "origen",
                "ruta dentro del origen",
                "nombre",
                "extensión",
                "bytes",
                "modificado",
                "tipo por contenido",
                "extensión no coincide",
                "se pudo leer",
                "error",
                "largo de ruta",
                "estado",
            ),
        ),
        "Dentro_de_ZIP": (
            "SELECT m.archivo_id, a.ruta_relativa, m.nombre_interno, m.extension, m.tamano, m.cifrado "
            "FROM zip_miembros m JOIN archivos a ON a.id = m.archivo_id ORDER BY m.archivo_id, m.nombre_interno",
            ("id del ZIP", "ZIP", "archivo adentro", "extensión", "bytes", "cifrado"),
        ),
        "ZIP_de_adentro": (
            "SELECT e.archivo_id, a.ruta_relativa, e.zip_interno, e.nombre_interno, e.extension, "
            "e.tamano, e.cifrado FROM zip_en_zip_miembros e JOIN archivos a ON a.id = e.archivo_id "
            "ORDER BY e.archivo_id, e.zip_interno, e.nombre_interno",
            (
                "id del ZIP",
                "ZIP",
                "ZIP de adentro",
                "archivo adentro",
                "extensión",
                "bytes",
                "cifrado",
            ),
        ),
        "Muestra_PDF": (
            "SELECT m.archivo_id, a.origen, a.ruta_relativa, m.nombre_interno, m.tamano, m.paginas, "
            "m.paginas_revisadas, m.paginas_con_texto, m.protegido, m.error "
            "FROM muestra_pdf_paginas m JOIN archivos a ON a.id = m.archivo_id "
            "ORDER BY m.archivo_id, m.nombre_interno",
            (
                "id",
                "origen",
                "archivo (o ZIP)",
                "PDF de adentro del ZIP",
                "bytes",
                "páginas",
                "páginas miradas",
                "de esas, con texto",
                "protegido",
                "error",
            ),
        ),
        "Errores": (
            "SELECT 'carpeta sin permiso', origen, ruta_relativa, error FROM carpetas_con_error "
            "UNION ALL SELECT 'archivo no legible', origen, ruta_relativa, error FROM archivos WHERE legible=0 "
            "UNION ALL SELECT 'ZIP que no abre', a.origen, a.ruta_relativa, z.error FROM zips_listados z "
            "JOIN archivos a ON a.id = z.archivo_id WHERE z.error IS NOT NULL "
            "UNION ALL SELECT 'ZIP de adentro que no abre', a.origen, a.ruta_relativa || ' → ' || l.zip_interno, "
            "l.error FROM zips_en_zip_listados l JOIN archivos a ON a.id = l.archivo_id "
            "WHERE l.error IS NOT NULL",
            ("qué", "origen", "ruta dentro del origen", "error"),
        ),
    }
    return escribir_excel(con, carpeta / f"INVENTARIO_INICIAL_{marca}", resumen, consultas)


def escribir_excel(
    con: sqlite3.Connection, base: Path, resumen: str, consultas: dict[str, tuple[str, tuple]]
) -> Path:
    """`base`.xlsx con una hoja Resumen y una por consulta (si está openpyxl), o una
    carpeta `base` con CSV. Nunca sobrescribe. Una hoja que pase del tope de
    Excel sigue en otra («Archivos_2»)."""
    if importlib.util.find_spec("openpyxl") is not None:
        from openpyxl import Workbook

        destino = _sin_pisar(base.with_name(base.name + ".xlsx"))
        wb = Workbook(write_only=True)
        hoja = wb.create_sheet("Resumen")
        for linea in resumen.splitlines():
            hoja.append(_para_excel([linea]))
        for nombre, (sql, titulos) in consultas.items():
            parte, n = 1, 0
            hoja = wb.create_sheet(nombre)
            hoja.append(list(titulos))
            for fila in con.execute(sql):
                if n >= FILAS_POR_HOJA:
                    parte += 1
                    n = 0
                    hoja = wb.create_sheet(f"{nombre}_{parte}")
                    hoja.append(list(titulos))
                hoja.append(_para_excel(fila))
                n += 1
        wb.save(destino)
        return destino
    destino = _sin_pisar(base)
    destino.mkdir(parents=True, exist_ok=False)
    (destino / "Resumen.txt").write_text(resumen, encoding="utf-8")
    for nombre, (sql, titulos) in consultas.items():
        with open(destino / f"{nombre}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(titulos)
            w.writerows(con.execute(sql))
    return destino


def _sin_pisar(ruta: Path) -> Path:
    """La misma ruta, o con un número al final si ya existe (no sobrescribe)."""
    if not ruta.exists():
        return ruta
    for i in range(2, 1000):
        otra = ruta.with_name(f"{ruta.stem}_{i}{ruta.suffix}")
        if not otra.exists():
            return otra
    raise FileExistsError(ruta)


# La copia del programa que se guarda con cada corrida tiene que ser la que corrió.
# El 19-11 el autodespliegue cambió el archivo mientras la lectura por página
# trabajaba, y la copia que se tomó al final era la versión nueva. Por eso cada
# programa se guarda en memoria al arrancar, y la copia sale de ahí.
_CODIGO_AL_ARRANCAR: dict[str, bytes] = {}


def recordar_este_programa(ruta: str | Path) -> None:
    """Guarda en memoria el código de un programa tal como está al arrancar."""
    ruta = Path(ruta).resolve()
    _CODIGO_AL_ARRANCAR.setdefault(str(ruta), ruta.read_bytes())


recordar_este_programa(__file__)


def copiar_este_programa(carpeta: Path, fuente: Path | None = None, version: str = VERSION) -> Path:
    """Una copia del programa con su huella en el nombre, para saber con qué versión
    se hizo cada cosa: la del código que arrancó, aunque el archivo haya cambiado
    después. No pisa una copia igual que ya esté."""
    fuente = (fuente or Path(__file__)).resolve()
    contenido = _CODIGO_AL_ARRANCAR.get(str(fuente))
    if contenido is None:
        contenido = fuente.read_bytes()
    huella = hashlib.sha256(contenido).hexdigest()[:12]
    destino = carpeta / f"{fuente.stem}_{version}_{huella}.py"
    if not destino.exists():
        destino.write_bytes(contenido)
    return destino


def anotar_en_la_bitacora(
    carpeta: Path, resumen: str, archivos_generados: list[Path], etapa: str | None = None
) -> Path:
    etapa = etapa or f"Etapa 1: reconocimiento (versión {VERSION})"
    ruta = carpeta / "BITACORA_PROCESAMIENTO.md"
    nuevo = not ruta.exists()
    with open(ruta, "a", encoding="utf-8") as f:
        if nuevo:
            f.write(
                "# Bitácora del procesamiento — Auditoría Guane / Comparta\n\n"
                "Cada etapa se anota aquí al terminar. Estados: INVENTARIADO, PROCESADO, OCR "
                "REALIZADO, CLASIFICADO, RELACIONADO, AUDITADO, VERIFICADO, PENDIENTE.\n\n"
            )
        f.write(f"## {dt.datetime.now():%d-%m-%Y %H:%M} · {etapa}\n\n")
        f.write("```\n" + resumen + "```\n\n")
        f.write("Archivos generados:\n")
        for a in archivos_generados:
            f.write(f"- `{a}`\n")
        f.write("\n")
    return ruta


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def preparar_destino(destino: Path, origenes: list[Path]) -> str | None:
    """Crea el destino y sus 15 carpetas, y prueba que se puede escribir.
    Devuelve por qué no se puede seguir, o None. No escribe nada si hay un problema."""
    for o in origenes:
        if esta_dentro(destino, o):
            return f"el destino {destino} queda dentro del origen {o}: no se escribe nada ahí"
        if esta_dentro(o, destino):
            return f"el origen {o} queda dentro del destino {destino}: el destino debe ser aparte"
    try:
        destino.mkdir(parents=True, exist_ok=True)
        for c in CARPETAS_DESTINO:
            (destino / c).mkdir(exist_ok=True)
        prueba = destino / CARPETAS_DESTINO[0] / f".prueba_escritura_{os.getpid()}"
        prueba.write_text("prueba", encoding="utf-8")
        prueba.unlink()
    except OSError as e:
        return f"no se puede escribir en {destino}: {type(e).__name__}: {e}"
    return None


def revisar_origenes(origenes: list[Path]) -> str | None:
    for o in origenes:
        if not o.is_dir():
            return f"no existe la carpeta de origen {o}"
        try:
            with os.scandir(ruta_larga(o)) as it:
                next(it, None)
        except OSError as e:
            return f"no se puede leer la carpeta de origen {o}: {type(e).__name__}"
    if len({_normal(o) for o in origenes}) != len(origenes):
        return "el mismo origen está dos veces"
    for i, a in enumerate(origenes):
        for b in origenes[i + 1 :]:
            if esta_dentro(a, b) or esta_dentro(b, a):
                return f"un origen está dentro del otro ({a} y {b}): se contaría dos veces"
    return None


def _hacer_el_reconocimiento(con, raices, destino, a, avance, inicio) -> tuple[str, Path]:
    for n, o in raices.items():
        avance.decir(f"  Inventario del origen {n}…")
        inventariar_origen(con, n, o, avance)
    avance.decir("  Listando los ZIP por dentro (sin descomprimir)…")
    listar_zips(con, raices, avance)
    avance.decir("  Listando los ZIP que vienen dentro de otro ZIP (en memoria)…")
    listar_zips_de_adentro(con, raices, avance)
    avance.decir("  Muestra de PDF, sueltos y de adentro de los ZIP (en memoria)…")
    estado_muestra = muestra_de_pdf(con, raices, a.muestra_pdf, avance)
    avance.decir("  Midiendo la velocidad de lectura…")
    mb_s = velocidad_de_lectura(con, raices, a.muestra_lectura_mb, avance)
    avance.decir("  Revisando las herramientas del equipo…")
    ambiente = herramientas()
    lugar = espacio(destino)
    resumen = armar_resumen(
        con,
        raices,
        destino,
        ambiente,
        lugar,
        estado_muestra,
        mb_s,
        a.buscar,
        time.monotonic() - inicio,
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    generados = []
    r = _sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados.append(r)
    # El informe completo (con rutas) se queda en el PC.
    completo = _sin_pisar(control / f"RECONOCIMIENTO_COMPLETO_{marca}.json")
    completo.write_text(
        json.dumps(
            {
                "version": VERSION,
                "origenes": {n: str(o) for n, o in raices.items()},
                "destino": str(destino),
                "ambiente": ambiente,
                "espacio": lugar,
                "cifras": cifras(con, raices),
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    generados.append(completo)
    if not a.sin_excel:
        avance.decir("  Armando el inventario en Excel…")
        generados.append(
            exportar_inventario(con, destino / "01_INVENTARIO_DOCUMENTAL", marca, resumen)
        )
    generados.append(copiar_este_programa(destino / "13_HERRAMIENTAS_Y_SCRIPTS"))
    generados.append(destino / "14_BASE_DE_DATOS" / NOMBRE_BASE)
    anotar_en_la_bitacora(control, resumen, generados)
    return resumen, r


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Reconocimiento de una auditoría documental (solo lee los originales)."
    )
    ap.add_argument(
        "--origen", action="append", required=True, help="carpeta de origen (se puede repetir)"
    )
    ap.add_argument("--destino", required=True, help="carpeta de resultados, fuera de los orígenes")
    ap.add_argument("--muestra-pdf", type=int, default=300, help="cuántos PDF revisar (0: ninguno)")
    ap.add_argument(
        "--muestra-lectura-mb",
        type=int,
        default=512,
        help="MB para medir la velocidad (0: no medir)",
    )
    ap.add_argument(
        "--buscar", action="append", default=[], help="patrón de nombre que se lista en el resumen"
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel del inventario")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = Avance()
    inicio = time.monotonic()
    origenes = [Path(o).expanduser() for o in a.origen]
    destino = Path(a.destino).expanduser()
    avance.decir(f"Reconocimiento de la auditoría (versión {VERSION}). Solo lee los originales.")

    problema = revisar_origenes(origenes) or preparar_destino(destino, origenes)
    if problema:
        avance.decir(f"[NO SE PUEDE SEGUIR] {problema}")
        return 2
    avance.decir(f"  Destino listo, con sus {len(CARPETAS_DESTINO)} carpetas: {destino}")

    con = abrir_base(destino / "14_BASE_DE_DATOS" / NOMBRE_BASE)
    raices = {}
    for n, o in enumerate(origenes, 1):
        previo = con.execute("SELECT ruta FROM origenes WHERE numero=?", (n,)).fetchone()
        if previo and _normal(previo[0]) != _normal(o):
            avance.decir(
                f"[NO SE PUEDE SEGUIR] la base ya tiene como origen {n} a {previo[0]}, no a {o}. "
                "Use el mismo orden de --origen que la primera vez."
            )
            return 2
        con.execute("INSERT OR IGNORE INTO origenes VALUES (?,?)", (n, str(o)))
        raices[n] = o
    con.commit()
    ejecucion = con.execute(
        "INSERT INTO ejecuciones (etapa, version, inicio, parametros) VALUES (?,?,?,?)",
        (
            "reconocimiento",
            VERSION,
            dt.datetime.now().isoformat(timespec="seconds"),
            json.dumps(vars(a), ensure_ascii=False),
        ),
    ).lastrowid
    con.commit()

    try:
        resumen, r = _hacer_el_reconocimiento(con, raices, destino, a, avance, inicio)
    except KeyboardInterrupt:
        con.execute(
            "UPDATE ejecuciones SET fin=?, resultado=? WHERE id=?",
            (
                dt.datetime.now().isoformat(timespec="seconds"),
                "cortado: se sigue al volver a correrlo",
                ejecucion,
            ),
        )
        con.commit()
        con.close()
        avance.decir("\nCortado. Al volver a correrlo con los mismos datos, sigue donde quedó.")
        return 130
    con.execute(
        "UPDATE ejecuciones SET fin=?, resultado=? WHERE id=?",
        (dt.datetime.now().isoformat(timespec="seconds"), "terminado", ejecucion),
    )
    con.commit()
    con.close()
    avance.decir("")
    avance.decir(resumen)
    avance.decir(f"Este resumen quedó en {r}")
    avance.decir("Es lo único que hace falta pegar en el chat: trae cifras, no nombres de archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
