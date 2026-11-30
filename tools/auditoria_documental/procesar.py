"""Etapa 2 de una auditoría documental: huellas, páginas y texto digital.
SOLO LEE los originales.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS. Las reglas
están en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a GC-08. Yesid
aprobó esta etapa el 19-11-2026: «te autorizo para todo arranca con todo» (GC-08).
Corre sobre la base que dejó el reconocimiento (`reconocimiento.py`), con los mismos
orígenes.

QUÉ HACE, con cada archivo que el reconocimiento dejó en la base:
 1. Saca su huella SHA-256. Es la prueba de que el original no cambia: se puede
    volver a calcular al final y debe dar lo mismo.
 2. Si es un ZIP, lee en memoria cada archivo de adentro, sin descomprimir nada al
    disco. De cada uno saca la huella y el tipo, según el contenido. Los ZIP que
    vienen dentro de otro ZIP también se abren, en memoria.
 3. Cuando la huella de un documento ya apareció, lo anota como copia del
    primero (`igual_a`) y no vuelve a revisar sus páginas. En el reconocimiento
    del 19-11, 198,9 de los 199 GB tenían el mismo nombre y el mismo tamaño que
    otro archivo de otro ZIP. La huella dice cuánto es copia de verdad, y el OCR
    pasará una sola vez por cada documento distinto.
 4. De cada PDF distinto revisa todas las páginas:
    - cuántos caracteres de texto digital trae cada una, si trae imagen, y su texto;
    - el texto va a la base, con su camino al original (origen → archivo → ruta
      dentro del ZIP → página) y el método «TEXTO_DIGITAL»;
    - la página sin texto queda para el OCR.
 5. Guarda la fecha con que se guardó cada archivo dentro del ZIP (la que el ZIP
    trae adentro, no la del disco). Sirve para ver cuándo se armaron los paquetes
    de soportes: por ejemplo, para la acreencia de septiembre de 2021 o después,
    para el recurso (GC-07). Es la fecha del equipo que armó el ZIP: es una pista,
    no una prueba de envío.
 6. Clasifica cada documento por su nombre o su carpeta, con las reglas del motor
    (`app/services/extractor_folios.py`: FEV, HEV, EPI…, EPICRISIS, AUTORIZ…). Si
    no se puede, lo intenta con el comienzo de la primera página. Es una clase
    PRELIMINAR: el contenido no se ha revisado.
 7. Si en un origen está el índice del expediente judicial (`Listado_*.xlsx`, de
    SAMAI), compara la huella de cada documento con la de su columna
    «Certificado». Si coinciden, la copia del PC es la publicada. Si no coinciden,
    no prueba que el archivo esté alterado: puede que ese «Certificado» no sea la
    huella del archivo tal cual. Se dice lo que salió.
 8. Entrega:
    - `01_INVENTARIO_DOCUMENTAL/INVENTARIO_DOCUMENTAL_<fecha>.xlsx`;
    - `12_PENDIENTES_DE_REVISION/DOCUMENTOS_PENDIENTES_DE_REVISION_<fecha>.xlsx`: lo
      dañado, lo protegido con clave y lo que no se pudo abrir;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

PILOTO (G-31). `--piloto 1` procesa un solo ZIP, de tamaño mediano, y calcula cuánto
tardaría el resto. Lo que procesa el piloto queda hecho: no se repite.

SE PUEDE CORTAR (Ctrl+C) Y SEGUIR. Cada archivo se guarda de una sola vez, en una
transacción. Si se corta a la mitad de uno, ese se vuelve a hacer entero; los ya
terminados no se repiten.

LOS ORIGINALES NO SE TOCAN (GC-02). Se abren solo para leer, y nada se descomprime
al disco.

PRIVACIDAD (GC-03). En pantalla y en el resumen para el chat solo salen cifras. Los
nombres y el texto de las páginas se quedan en el PC: en la base y en los Excel.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)

VERSION = "2026-11-19"
MIN_CARACTERES = 30  # una página «trae texto» desde 30 caracteres, como en el reconocimiento
BLOQUE = 1024 * 1024
METODO = "TEXTO_DIGITAL"
LARGO_DEL_TITULO = 120  # lo que se mira del comienzo de la primera página para la clase

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS archivos_procesados (
    archivo_id INTEGER PRIMARY KEY, sha256 TEXT, documentos INTEGER, paginas INTEGER,
    bytes INTEGER, segundos REAL, error TEXT, version TEXT, fin TEXT);
-- Un documento es un archivo suelto que no es ZIP, o un archivo de adentro de un
-- ZIP (nivel 1) o de un ZIP de adentro (nivel 2). igual_a = el primer documento
-- con la misma huella: las páginas solo se guardan para ese.
CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY,
    archivo_id INTEGER NOT NULL,
    ruta_interna TEXT NOT NULL DEFAULT '',
    nivel INTEGER NOT NULL,
    nombre TEXT, extension TEXT, tamano INTEGER, sha256 TEXT, tipo TEXT,
    paginas INTEGER, paginas_con_texto INTEGER, paginas_con_imagen INTEGER,
    protegido INTEGER DEFAULT 0, error TEXT, igual_a INTEGER,
    clase TEXT, clase_por TEXT, fecha_en_zip TEXT, estado TEXT DEFAULT 'PROCESADO',
    UNIQUE(archivo_id, ruta_interna));
CREATE TABLE IF NOT EXISTS paginas (
    documento_id INTEGER NOT NULL, pagina INTEGER NOT NULL, metodo TEXT NOT NULL,
    caracteres INTEGER, con_texto INTEGER, con_imagen INTEGER, calidad REAL,
    texto TEXT, error TEXT, PRIMARY KEY(documento_id, pagina, metodo));
-- Las huellas que publica el índice del expediente judicial (SAMAI), contra las del PC.
CREATE TABLE IF NOT EXISTS huellas_oficiales (
    indice_id INTEGER NOT NULL, origen INTEGER NOT NULL, nombre_en_indice TEXT NOT NULL,
    certificado TEXT, archivo_id INTEGER, sha256 TEXT, coincide INTEGER,
    PRIMARY KEY(indice_id, nombre_en_indice));
CREATE INDEX IF NOT EXISTS ix_documentos_archivo ON documentos(archivo_id);
CREATE INDEX IF NOT EXISTS ix_documentos_sha ON documentos(sha256);
"""
# El buscador de texto. Si este Python no trae FTS5, la búsqueda se hace sobre la
# tabla paginas, más lenta, y el resumen lo dice.
_BUSCADOR = (
    "CREATE VIRTUAL TABLE IF NOT EXISTS paginas_texto USING fts5("
    "texto, documento_id UNINDEXED, pagina UNINDEXED, tokenize = 'unicode61 remove_diacritics 2')"
)


# ═══════════════════════════════════════════════════════════════════════
#  La base y el clasificador del motor
# ═══════════════════════════════════════════════════════════════════════


def abrir(destino: Path) -> tuple[sqlite3.Connection, bool] | str:
    """La base del reconocimiento, con las tablas de esta etapa. Devuelve por qué no
    se puede seguir, si no está."""
    ruta = destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE
    if not ruta.exists():
        return (
            f"no está la base del reconocimiento ({ruta}). Primero se corre"
            " RECONOCIMIENTO_AUDITORIA con los mismos orígenes"
        )
    con = rc.abrir_base(ruta)
    con.executescript(_ESQUEMA)
    try:
        con.execute(_BUSCADOR)
        buscador = True
    except sqlite3.OperationalError:
        buscador = False
    con.commit()
    con.isolation_level = None  # las transacciones las abre y cierra este programa
    return con, buscador


def el_clasificador():
    """`_clase_del_soporte` del motor (el mismo repositorio), o None si no está."""
    raiz = str(AQUI.parent.parent)
    if raiz not in sys.path:
        sys.path.append(raiz)
    try:
        from app.services.extractor_folios import _clase_del_soporte
    except Exception:  # noqa: BLE001 — sin el motor, los documentos quedan sin clase
        return None
    return _clase_del_soporte


def clasificar(clasificador, nombre: str, ruta: str, titulo: str) -> tuple[str | None, str | None]:
    """(clase, de dónde salió): del nombre, de la carpeta o del comienzo de la
    primera página. Preliminar."""
    if clasificador is None:
        return None, None
    carpeta = ruta.replace("\\", "/").rsplit("/", 1)[0] if "/" in ruta.replace("\\", "/") else ""
    for por, texto in (
        ("nombre", nombre),
        ("carpeta", carpeta),
        ("comienzo de la primera página", titulo),
    ):
        if texto:
            clase = clasificador(texto)
            if clase:
                return clase, por
    return None, None


# ═══════════════════════════════════════════════════════════════════════
#  Un PDF, página por página
# ═══════════════════════════════════════════════════════════════════════


def leer_pdf(fitz, datos: bytes | None = None, ruta: str | None = None) -> dict:
    """Todas las páginas de un PDF: (página, caracteres, con texto, con imagen,
    texto, error). Un PDF dañado no detiene nada: queda el error."""
    r: dict = {"paginas": 0, "con_texto": 0, "con_imagen": 0, "protegido": 0, "error": None}
    r["filas"] = []
    try:
        doc = fitz.open(stream=datos, filetype="pdf") if datos is not None else fitz.open(ruta)
    except Exception as e:  # noqa: BLE001
        r["error"] = type(e).__name__
        return r
    try:
        if doc.needs_pass:
            r["protegido"] = 1
            return r
        r["paginas"] = doc.page_count
        for i in range(doc.page_count):
            try:
                pagina = doc[i]
                texto = pagina.get_text("text")
                largo = len(texto.strip())
                imagen = 1 if pagina.get_images(full=False) else 0
            except Exception as e:  # noqa: BLE001
                r["filas"].append((i + 1, 0, 0, 0, None, type(e).__name__))
                continue
            con_texto = int(largo >= MIN_CARACTERES)
            r["filas"].append((i + 1, largo, con_texto, imagen, texto if largo else None, None))
            r["con_texto"] += con_texto
            r["con_imagen"] += imagen
    except Exception as e:  # noqa: BLE001
        r["error"] = type(e).__name__
    finally:
        doc.close()
    return r


def _titulo(filas: list[tuple]) -> str:
    """El comienzo de la primera página, si trae texto."""
    if filas and filas[0][4]:
        return " ".join(filas[0][4].split())[:LARGO_DEL_TITULO]
    return ""


# ═══════════════════════════════════════════════════════════════════════
#  Guardar un documento
# ═══════════════════════════════════════════════════════════════════════


class Trabajo:
    """Lo que comparten los pasos de una corrida."""

    def __init__(self, con, buscador, fitz, clasificador, avance):
        self.con = con
        self.buscador = buscador
        self.fitz = fitz
        self.clasificador = clasificador
        self.avance = avance
        self.cuentas = {"archivos": 0, "bytes": 0, "documentos": 0, "copias": 0, "paginas": 0}

    def ya_visto(self, sha: str | None) -> tuple | None:
        """El primer documento con esa huella, si ya está en la base."""
        if not sha:
            return None
        return self.con.execute(
            "SELECT id, paginas, paginas_con_texto, paginas_con_imagen, protegido, error, "
            "clase, clase_por FROM documentos WHERE sha256=? AND igual_a IS NULL LIMIT 1",
            (sha,),
        ).fetchone()

    def guardar(self, d: dict, filas: list[tuple]) -> int:
        cur = self.con.execute(
            "INSERT INTO documentos (archivo_id, ruta_interna, nivel, nombre, extension, tamano, "
            "sha256, tipo, paginas, paginas_con_texto, paginas_con_imagen, protegido, error, "
            "igual_a, clase, clase_por, fecha_en_zip) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                d["archivo_id"],
                d["ruta_interna"],
                d["nivel"],
                d["nombre"],
                d["extension"],
                d["tamano"],
                d.get("sha256"),
                d.get("tipo"),
                d.get("paginas"),
                d.get("con_texto"),
                d.get("con_imagen"),
                d.get("protegido", 0),
                d.get("error"),
                d.get("igual_a"),
                d.get("clase"),
                d.get("clase_por"),
                d.get("fecha_en_zip"),
            ),
        )
        doc_id = cur.lastrowid
        if filas:
            self.con.executemany(
                "INSERT INTO paginas VALUES (?,?,?,?,?,?,?,?,?)",
                [(doc_id, p, METODO, c, t, im, None, tx, err) for p, c, t, im, tx, err in filas],
            )
            if self.buscador:
                self.con.executemany(
                    "INSERT INTO paginas_texto (texto, documento_id, pagina) VALUES (?,?,?)",
                    [(tx, doc_id, p) for p, _c, t, _im, tx, _err in filas if t],
                )
        self.cuentas["documentos"] += 1
        self.cuentas["copias"] += d.get("igual_a") is not None
        self.cuentas["paginas"] += len(filas)
        return doc_id

    def documento(self, d: dict, datos: bytes | None, ruta_pdf: str | None = None) -> int:
        """Revisa (si es un PDF distinto) y guarda un documento ya leído."""
        filas: list[tuple] = []
        previo = self.ya_visto(d.get("sha256"))
        if previo:
            d.update(
                igual_a=previo[0],
                paginas=previo[1],
                con_texto=previo[2],
                con_imagen=previo[3],
                protegido=previo[4],
                error=d.get("error") or previo[5],
            )
        elif d.get("tipo") == "PDF" and (datos is not None or ruta_pdf):
            r = leer_pdf(self.fitz, datos, ruta_pdf)
            d.update(
                paginas=r["paginas"],
                con_texto=r["con_texto"],
                con_imagen=r["con_imagen"],
                protegido=r["protegido"],
                error=d.get("error") or r["error"],
            )
            filas = r["filas"]
        d["clase"], d["clase_por"] = clasificar(
            self.clasificador, d["nombre"], d["ruta_interna"] or d.get("ruta", ""), _titulo(filas)
        )
        if previo and not d["clase"] and previo[6]:
            d["clase"], d["clase_por"] = previo[6], previo[7]
        return self.guardar(d, filas)


# ═══════════════════════════════════════════════════════════════════════
#  Los archivos de adentro de un ZIP
# ═══════════════════════════════════════════════════════════════════════


def procesar_miembros(t: Trabajo, zf: zipfile.ZipFile, archivo_id: int, nivel: int, prefijo: str):
    for info in zf.infolist():
        if info.is_dir():
            continue
        interno = prefijo + info.filename
        d = {
            "archivo_id": archivo_id,
            "ruta_interna": interno,
            "nivel": nivel,
            "nombre": rc._base_del_nombre(info.filename),
            "extension": rc._extension_interna(info.filename),
            "tamano": info.file_size,
            "fecha_en_zip": _fecha_en_zip(info),
        }
        datos = None
        if info.flag_bits & 0x1:
            d.update(protegido=1, error="cifrado")
        elif info.file_size > rc.TOPE_EN_MEMORIA:
            d["error"] = "muy grande para leerlo en memoria"
        else:
            try:
                datos = zf.read(info)  # en memoria; también revisa el CRC
            except rc._ERRORES_DE_ZIP as e:
                d["error"] = type(e).__name__
        if datos is not None:
            d["sha256"] = hashlib.sha256(datos).hexdigest()
            d["tipo"] = rc.tipo_por_contenido(datos[:4096], d["extension"])
        t.documento(d, datos)
        if datos is not None and d.get("tipo") == "ZIP" and nivel == 1 and "igual_a" not in d:
            try:
                with zipfile.ZipFile(io.BytesIO(datos)) as adentro:
                    procesar_miembros(t, adentro, archivo_id, 2, interno + "!/")
            except rc._ERRORES_DE_ZIP as e:
                t.con.execute(
                    "UPDATE documentos SET error=? WHERE archivo_id=? AND ruta_interna=?",
                    (f"ZIP: {type(e).__name__}", archivo_id, interno),
                )
        datos = None
        t.avance.cada_tanto(
            f"{_miles(t.cuentas['archivos'])} archivos · {_miles(t.cuentas['documentos'])} documentos"
            f" ({_miles(t.cuentas['copias'])} copias) · {_miles(t.cuentas['paginas'])} páginas revisadas"
        )


def _miles(n) -> str:
    return rc._miles(n)


def _fecha_en_zip(info: zipfile.ZipInfo) -> str | None:
    """La fecha que el ZIP guarda de ese archivo, como AAAA-MM-DD HH:MM:SS. El ZIP no
    guarda zona horaria: es la hora del equipo que lo armó."""
    try:
        return dt.datetime(*info.date_time).isoformat(sep=" ")
    except (TypeError, ValueError):
        return None


# ═══════════════════════════════════════════════════════════════════════
#  Un archivo de los orígenes, de una sola vez
# ═══════════════════════════════════════════════════════════════════════


def procesar_archivo(t: Trabajo, raices: dict[int, Path], fila: tuple) -> None:
    archivo_id, origen, rel, nombre, ext, tamano, tipo = fila
    ruta = os.path.join(rc.ruta_larga(raices[origen]), rel)
    inicio = time.monotonic()
    antes = dict(t.cuentas)
    t.con.execute("BEGIN")
    try:
        # Restos de una corrida que no terminó (no debería haber: todo va en una
        # transacción). Se borran para no duplicar.
        if t.con.execute(
            "SELECT 1 FROM documentos WHERE archivo_id=? LIMIT 1", (archivo_id,)
        ).fetchone():
            _borrar_documentos(t, archivo_id)
        error = sha = None
        datos = None
        try:
            h = hashlib.sha256()
            if (tamano or 0) <= rc.TOPE_EN_MEMORIA:
                with open(ruta, "rb") as f:  # solo lectura
                    datos = f.read()
                h.update(datos)
            else:
                with open(ruta, "rb") as f:
                    for bloque in iter(lambda: f.read(BLOQUE), b""):
                        h.update(bloque)
            sha = h.hexdigest()
        except OSError as e:
            error = f"lectura: {type(e).__name__}"
        if sha:
            if not tipo and datos is not None:
                tipo = rc.tipo_por_contenido(datos[:4096], ext or "")
            if tipo == "ZIP":
                try:
                    with zipfile.ZipFile(io.BytesIO(datos) if datos is not None else ruta) as zf:
                        procesar_miembros(t, zf, archivo_id, 1, "")
                except rc._ERRORES_DE_ZIP as e:
                    error = f"ZIP: {type(e).__name__}"
            else:
                d = {
                    "archivo_id": archivo_id,
                    "ruta_interna": "",
                    "ruta": rel,
                    "nivel": 0,
                    "nombre": nombre,
                    "extension": ext,
                    "tamano": tamano,
                    "sha256": sha,
                    "tipo": tipo,
                }
                ruta_pdf = None if datos is not None else rc.ruta_para_abrir(raices[origen], rel)
                t.documento(d, datos, ruta_pdf)
        datos = None
        documentos = t.cuentas["documentos"] - antes["documentos"]
        paginas = t.cuentas["paginas"] - antes["paginas"]
        t.con.execute(
            "UPDATE archivos SET sha256=?, estado=? WHERE id=?",
            (sha, "PENDIENTE" if error else "PROCESADO", archivo_id),
        )
        if tipo == "PDF":
            t.con.execute(
                "UPDATE archivos SET paginas=(SELECT paginas FROM documentos WHERE archivo_id=? "
                "AND ruta_interna='') WHERE id=?",
                (archivo_id, archivo_id),
            )
        t.con.execute(
            "INSERT OR REPLACE INTO archivos_procesados VALUES (?,?,?,?,?,?,?,?,?)",
            (
                archivo_id,
                sha,
                documentos,
                paginas,
                tamano,
                round(time.monotonic() - inicio, 3),
                error,
                VERSION,
                dt.datetime.now().isoformat(timespec="seconds"),
            ),
        )
        t.con.execute("COMMIT")
    except BaseException:
        t.con.execute("ROLLBACK")
        t.cuentas.update(antes)
        raise
    t.cuentas["archivos"] += 1
    t.cuentas["bytes"] += tamano or 0


def _borrar_documentos(t: Trabajo, archivo_id: int) -> None:
    ids = [
        i for (i,) in t.con.execute("SELECT id FROM documentos WHERE archivo_id=?", (archivo_id,))
    ]
    for i in ids:
        t.con.execute("DELETE FROM paginas WHERE documento_id=?", (i,))
        if t.buscador:
            t.con.execute("DELETE FROM paginas_texto WHERE documento_id=?", (i,))
    t.con.execute("DELETE FROM documentos WHERE archivo_id=?", (archivo_id,))


def pendientes(con: sqlite3.Connection) -> list[tuple]:
    return con.execute(
        "SELECT a.id, a.origen, a.ruta_relativa, a.nombre, a.extension, a.tamano, a.tipo "
        "FROM archivos a LEFT JOIN archivos_procesados p ON p.archivo_id = a.id "
        "WHERE p.archivo_id IS NULL ORDER BY a.origen, a.id"
    ).fetchall()


def elegir_piloto(lista: list[tuple], cuantos: int) -> list[tuple]:
    """Los `cuantos` ZIP del medio, por tamaño: lo más parecido a un ZIP típico. Si
    no quedan ZIP, los del medio de lo que quede."""
    zips = sorted((f for f in lista if f[6] == "ZIP"), key=lambda f: (f[5] or 0, f[0]))
    base = zips or sorted(lista, key=lambda f: (f[5] or 0, f[0]))
    if not base or cuantos <= 0:
        return []
    inicio = max(0, len(base) // 2 - cuantos // 2)
    return base[inicio : inicio + cuantos]


# ═══════════════════════════════════════════════════════════════════════
#  Las huellas oficiales del índice del expediente (SAMAI)
# ═══════════════════════════════════════════════════════════════════════


def _clave_de_ruta(ruta: str) -> str:
    return "/".join(p for p in ruta.replace("\\", "/").split("/") if p).casefold()


def comparar_huellas_oficiales(con: sqlite3.Connection, raices: dict[int, Path]) -> int:
    """Lee cada `Listado_*.xlsx` que esté suelto en un origen y compara su columna
    «Certificado» con el SHA-256 que sacó el PC, documento por documento. Devuelve
    cuántos renglones comparó. Sin openpyxl, o sin índice, no hace nada."""
    if importlib.util.find_spec("openpyxl") is None:
        return 0
    import openpyxl

    indices = con.execute(
        "SELECT id, origen, ruta_relativa FROM archivos WHERE lower(nombre) LIKE 'listado%.xlsx' "
        "AND tipo = 'EXCEL'"
    ).fetchall()
    comparados = 0
    for indice_id, origen, rel in indices:
        try:
            libro = openpyxl.load_workbook(
                os.path.join(rc.ruta_larga(raices[origen]), rel), read_only=True, data_only=True
            )
        except Exception:  # noqa: BLE001 — un índice que no abre no detiene nada
            continue  # adorno: un índice que no abre no detiene nada: ese no se compara
        try:
            hoja = libro.worksheets[0]
            filas = hoja.iter_rows(values_only=True)
            titulos = [str(v or "").strip().casefold() for v in next(filas, ())]
            if "nombre archivo" not in titulos or "certificado" not in titulos:
                continue
            i_nombre, i_cert = titulos.index("nombre archivo"), titulos.index("certificado")
            carpeta = _clave_de_ruta(os.path.dirname(rel))
            del_origen = {
                _clave_de_ruta(r): (a, sha)
                for a, r, sha in con.execute(
                    "SELECT id, ruta_relativa, sha256 FROM archivos WHERE origen=?", (origen,)
                )
            }
            con.execute("BEGIN")
            for fila in filas:
                nombre = str(fila[i_nombre] or "").strip() if len(fila) > i_nombre else ""
                if not nombre:
                    continue
                cert = str(fila[i_cert] or "").strip().lower() if len(fila) > i_cert else ""
                clave = _clave_de_ruta(f"{carpeta}/{nombre}" if carpeta else nombre)
                archivo_id, sha = del_origen.get(clave, (None, None))
                coincide = None if not (cert and sha) else int(cert == sha.lower())
                con.execute(
                    "INSERT OR REPLACE INTO huellas_oficiales VALUES (?,?,?,?,?,?,?)",
                    (indice_id, origen, nombre, cert or None, archivo_id, sha, coincide),
                )
                comparados += 1
            con.execute("COMMIT")
        finally:
            libro.close()
    return comparados


# ═══════════════════════════════════════════════════════════════════════
#  El resumen (solo cifras) y los entregables
# ═══════════════════════════════════════════════════════════════════════


def armar_resumen(con, buscador: bool, clasificador, corrida: dict) -> str:
    gb, miles, tabla = rc._gb, rc._miles, rc._tabla
    L = [
        f"ETAPA 2 DE LA AUDITORÍA: HUELLAS, PÁGINAS Y TEXTO DIGITAL — "
        f"{dt.datetime.now():%d-%m-%Y %H:%M} — versión {VERSION}",
        "Solo se leyó. Nada se escribió, movió ni renombró en los orígenes; nada se descomprimió al disco.",
        "",
    ]
    if corrida["piloto"]:
        L.append(
            f"PILOTO: {miles(corrida['archivos'])} archivo(s), {gb(corrida['bytes'])} GB, en"
            f" {rc._duracion(corrida['segundos'])}."
        )
    total = con.execute("SELECT COUNT(*), COALESCE(SUM(tamano),0) FROM archivos").fetchone()
    hechos = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(bytes),0), SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) "
        "FROM archivos_procesados"
    ).fetchone()
    pct = 100 * hechos[0] / total[0] if total[0] else 0
    L.append(
        f"ARCHIVOS: {miles(hechos[0])} de {miles(total[0])} procesados ({pct:.0f} %),"
        f" {gb(hechos[1])} de {gb(total[1])} GB · con error: {miles(hechos[2])}"
    )
    falta = total[1] - hechos[1]
    if corrida["segundos"] > 0 and corrida["bytes"] > 0 and falta > 0:
        horas = falta / (corrida["bytes"] / corrida["segundos"]) / 3600
        L.append(
            f"  lo que falta ({gb(falta)} GB), al ritmo de esta corrida: unas {rc._decimal(horas)} horas"
        )
    L.append("")

    docs = con.execute(
        "SELECT COUNT(*), SUM(CASE WHEN igual_a IS NULL THEN 1 ELSE 0 END), COALESCE(SUM(tamano),0), "
        "COALESCE(SUM(CASE WHEN igual_a IS NULL THEN tamano END),0) FROM documentos"
    ).fetchone()
    L.append(
        f"DOCUMENTOS (los sueltos que no son ZIP y los de adentro de los ZIP): {miles(docs[0])},"
        f" {gb(docs[2])} GB"
    )
    L.append(
        f"  distintos por la huella: {miles(docs[1])} ({gb(docs[3])} GB) · copias de otro:"
        f" {miles(docs[0] - (docs[1] or 0))} ({gb(docs[2] - docs[3])} GB)"
    )
    filas = con.execute(
        "SELECT COALESCE(tipo,'(no se pudo leer)'), COUNT(*), SUM(CASE WHEN igual_a IS NULL THEN 1 ELSE 0 END), "
        "COALESCE(SUM(tamano),0) FROM documentos GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    L += tabla(
        [(tp, miles(n), miles(u), gb(b)) for tp, n, u, b in filas],
        ("tipo", "documentos", "distintos", "GB"),
    )
    L.append("")

    p = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(paginas),0), COALESCE(SUM(paginas_con_texto),0), "
        "SUM(CASE WHEN paginas > 0 AND paginas_con_texto = paginas THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN paginas > 0 AND paginas_con_texto = 0 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN paginas_con_texto > 0 AND paginas_con_texto < paginas THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN COALESCE(paginas,0) = 0 AND protegido = 0 AND error IS NULL THEN 1 ELSE 0 END), "
        "SUM(protegido), SUM(CASE WHEN error IS NOT NULL AND protegido = 0 THEN 1 ELSE 0 END) "
        "FROM documentos WHERE tipo='PDF' AND igual_a IS NULL"
    ).fetchone()
    sin_texto = p[1] - p[2]
    L.append("PDF DISTINTOS (las copias no se cuentan dos veces)")
    L.append(
        f"  {miles(p[0])} PDF · {miles(p[1])} páginas, contadas · con texto digital: {miles(p[2])}"
        f" · sin texto, para OCR: {miles(sin_texto)}"
    )
    L.append(
        f"  con texto en todas las páginas: {miles(p[3])} · escaneados: {miles(p[4])}"
        f" · mixtos: {miles(p[5])} · sin páginas: {miles(p[6])} · protegidos con clave: {miles(p[7])}"
        f" · dañados o que no abren: {miles(p[8])}"
    )
    todas = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(paginas),0) FROM documentos WHERE tipo='PDF'"
    ).fetchone()
    L.append(
        f"  contando las copias serían {miles(todas[0])} PDF y {miles(todas[1])} páginas: el OCR"
        " pasa solo por los distintos"
    )
    L.append("")

    if clasificador is None:
        L.append("CLASE SEGÚN EL NOMBRE: no se hizo (no se encontró el motor en este equipo)")
    else:
        L.append(
            "CLASE SEGÚN EL NOMBRE, LA CARPETA O EL COMIENZO DE LA PRIMERA PÁGINA (preliminar: el"
            " contenido no se ha revisado)"
        )
        filas = con.execute(
            "SELECT COALESCE(clase,'(sin clase)'), COUNT(*), "
            "SUM(CASE WHEN igual_a IS NULL THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN clase_por='nombre' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN clase_por='carpeta' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN clase_por LIKE 'comienzo%' THEN 1 ELSE 0 END) "
            "FROM documentos GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        L += tabla(
            [(c, miles(n), miles(u), miles(a), miles(b), miles(x)) for c, n, u, a, b, x in filas],
            ("clase", "documentos", "distintos", "por el nombre", "por la carpeta", "por el texto"),
        )
    L.append("")

    dup = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(n-1),0) FROM (SELECT sha256, COUNT(*) n FROM documentos "
        "WHERE sha256 IS NOT NULL GROUP BY sha256 HAVING n > 1)"
    ).fetchone()
    sueltos = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(n-1),0), COALESCE(SUM((n-1)*t),0) FROM (SELECT sha256, COUNT(*) n, "
        "MAX(tamano) t FROM archivos WHERE sha256 IS NOT NULL GROUP BY sha256 HAVING n > 1)"
    ).fetchone()
    L.append("DUPLICADOS CONFIRMADOS POR LA HUELLA (SHA-256)")
    L.append(
        f"  documentos: {miles(dup[0])} grupos con el mismo contenido, {miles(dup[1])} copias de más"
    )
    L.append(
        f"  archivos de los orígenes (los ZIP enteros y los sueltos): {miles(sueltos[0])} grupos,"
        f" {miles(sueltos[1])} copias de más, {gb(sueltos[2])} GB"
    )
    L.append("")

    meses = con.execute(
        "SELECT substr(fecha_en_zip,1,7), COUNT(*), SUM(CASE WHEN igual_a IS NULL THEN 1 ELSE 0 END) "
        "FROM documentos WHERE fecha_en_zip IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    if meses:
        L.append(
            "FECHA QUE TRAE CADA ARCHIVO DENTRO DEL ZIP (la del equipo que armó el ZIP: es una"
            " pista, no prueba de envío)"
        )
        L += tabla(
            [(m, miles(n), miles(u)) for m, n, u in meses[:24]],
            ("mes", "documentos", "distintos"),
        )
        if len(meses) > 24:
            L.append(f"  … y {miles(len(meses) - 24)} meses más (en el Excel)")
        L.append("")

    errores = con.execute(
        "SELECT error, COUNT(*) FROM documentos WHERE error IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 8"
    ).fetchall()
    de_archivos = con.execute(
        "SELECT error, COUNT(*) FROM archivos_procesados WHERE error IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    if errores or de_archivos:
        L.append("LO QUE NO SE PUDO LEER (va en DOCUMENTOS_PENDIENTES_DE_REVISION)")
        L += [f"  archivo de los orígenes, {e}: {miles(n)}" for e, n in de_archivos]
        L += [f"  documento, {e}: {miles(n)}" for e, n in errores]
        L.append("")

    h = con.execute(
        "SELECT COUNT(*), SUM(CASE WHEN coincide=1 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN coincide=0 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN archivo_id IS NULL THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN archivo_id IS NOT NULL AND sha256 IS NULL THEN 1 ELSE 0 END) "
        "FROM huellas_oficiales"
    ).fetchone()
    if h[0]:
        L.append("HUELLAS OFICIALES DEL ÍNDICE DEL EXPEDIENTE (SAMAI), CONTRA LAS DEL PC")
        L.append(
            f"  {miles(h[0])} documentos en el índice · coinciden: {miles(h[1])} · no coinciden:"
            f" {miles(h[2])} · no están en la carpeta: {miles(h[3])} · todavía sin huella en el PC:"
            f" {miles(h[4])}"
        )
        if h[2]:
            L.append(
                "  Que no coincida no prueba que el archivo esté alterado: puede que el «Certificado»"
                " no sea la huella del archivo tal cual. Están en la hoja Huellas_SAMAI."
            )
        L.append("")

    L.append(
        "BUSCADOR DE TEXTO: "
        + (
            "listo (FTS5), sobre las páginas con texto digital"
            if buscador
            else "este Python no trae FTS5; se busca más lento sobre la tabla paginas"
        )
    )
    L.append(
        f"ESTA CORRIDA: {miles(corrida['archivos'])} archivos, {gb(corrida['bytes'])} GB, en"
        f" {rc._duracion(corrida['segundos'])}"
        + (
            f" ({corrida['bytes'] / 1024 / 1024 / corrida['segundos']:,.0f} MB/s)".replace(",", ".")
            if corrida["segundos"] > 0
            else ""
        )
    )
    L.append("")
    estados = dict(con.execute("SELECT estado, COUNT(*) FROM archivos GROUP BY 1"))
    L.append(
        "ESTADO: "
        + " · ".join(f"{e}: {miles(n)} archivos" for e, n in sorted(estados.items(), key=str))
        + f" · documentos PROCESADO: {miles(docs[0])}."
    )
    L.append(
        "Nada tiene OCR todavía, ni está relacionado, auditado ni verificado. La clase es"
        " preliminar."
    )
    return "\n".join(L) + "\n"


def exportar(con, destino: Path, marca: str, resumen: str) -> list[Path]:
    inventario = {
        "Archivos": (
            "SELECT a.id, a.origen, a.ruta_relativa, a.nombre, a.extension, a.tamano, a.modificado, "
            "a.tipo, a.sha256, a.paginas, a.estado, p.error FROM archivos a "
            "LEFT JOIN archivos_procesados p ON p.archivo_id = a.id ORDER BY a.origen, a.ruta_relativa",
            (
                "id",
                "origen",
                "ruta dentro del origen",
                "nombre",
                "extensión",
                "bytes",
                "modificado",
                "tipo",
                "SHA-256",
                "páginas",
                "estado",
                "error",
            ),
        ),
        "Documentos": (
            "SELECT d.id, a.origen, a.ruta_relativa, d.ruta_interna, d.nivel, d.nombre, d.extension, "
            "d.tamano, d.sha256, d.tipo, d.paginas, d.paginas_con_texto, "
            "COALESCE(d.paginas,0) - COALESCE(d.paginas_con_texto,0), d.paginas_con_imagen, d.protegido, "
            "d.error, d.igual_a, d.clase, d.clase_por, d.fecha_en_zip, d.estado FROM documentos d "
            "JOIN archivos a ON a.id = d.archivo_id ORDER BY a.origen, a.ruta_relativa, d.ruta_interna",
            (
                "id",
                "origen",
                "archivo",
                "ruta dentro del ZIP",
                "nivel",
                "nombre",
                "extensión",
                "bytes",
                "SHA-256",
                "tipo",
                "páginas",
                "páginas con texto",
                "páginas sin texto (OCR)",
                "páginas con imagen",
                "protegido",
                "error",
                "copia del documento",
                "clase (preliminar)",
                "clase según",
                "fecha dentro del ZIP",
                "estado",
            ),
        ),
        "Huellas_SAMAI": (
            "SELECT h.origen, h.nombre_en_indice, h.certificado, h.sha256, "
            "CASE h.coincide WHEN 1 THEN 'sí' WHEN 0 THEN 'NO' ELSE '' END, "
            "CASE WHEN h.archivo_id IS NULL THEN 'no está en la carpeta' ELSE '' END "
            "FROM huellas_oficiales h ORDER BY h.origen, h.nombre_en_indice",
            (
                "origen",
                "documento en el índice",
                "certificado (SAMAI)",
                "SHA-256 del PC",
                "coincide",
                "nota",
            ),
        ),
        "Duplicados": (
            "SELECT d.sha256, d.id, d.igual_a, a.origen, a.ruta_relativa, d.ruta_interna, d.tamano "
            "FROM documentos d JOIN archivos a ON a.id = d.archivo_id WHERE d.sha256 IN "
            "(SELECT sha256 FROM documentos WHERE sha256 IS NOT NULL GROUP BY sha256 HAVING COUNT(*) > 1) "
            "ORDER BY d.sha256, d.id",
            (
                "SHA-256",
                "documento",
                "copia de",
                "origen",
                "archivo",
                "ruta dentro del ZIP",
                "bytes",
            ),
        ),
    }
    generados = [
        rc.escribir_excel(
            con,
            destino / "01_INVENTARIO_DOCUMENTAL" / f"INVENTARIO_DOCUMENTAL_{marca}",
            resumen,
            inventario,
        )
    ]
    revisar = {
        "Pendientes": (
            "SELECT 'el archivo no se pudo leer o el ZIP no abre', 'abrirlo a mano; si no abre, pedir otra copia', "
            "a.origen, a.ruta_relativa, '', a.nombre, p.error FROM archivos_procesados p "
            "JOIN archivos a ON a.id = p.archivo_id WHERE p.error IS NOT NULL "
            "UNION ALL SELECT 'protegido con clave', 'pedir la clave o una copia sin clave', a.origen, "
            "a.ruta_relativa, d.ruta_interna, d.nombre, d.error FROM documentos d "
            "JOIN archivos a ON a.id = d.archivo_id WHERE d.protegido = 1 AND d.igual_a IS NULL "
            "UNION ALL SELECT 'dañado o no abre', 'abrirlo a mano; si no abre, pedir otra copia', a.origen, "
            "a.ruta_relativa, d.ruta_interna, d.nombre, d.error FROM documentos d "
            "JOIN archivos a ON a.id = d.archivo_id WHERE d.error IS NOT NULL AND d.protegido = 0 "
            "AND d.igual_a IS NULL "
            "UNION ALL SELECT 'PDF sin páginas', 'abrirlo a mano', a.origen, a.ruta_relativa, "
            "d.ruta_interna, d.nombre, '' FROM documentos d JOIN archivos a ON a.id = d.archivo_id "
            "WHERE d.tipo = 'PDF' AND COALESCE(d.paginas,0) = 0 AND d.protegido = 0 AND d.error IS NULL "
            "AND d.igual_a IS NULL "
            "UNION ALL SELECT 'tipo no reconocido o vacío', 'revisar qué es', a.origen, a.ruta_relativa, "
            "d.ruta_interna, d.nombre, d.tipo FROM documentos d JOIN archivos a ON a.id = d.archivo_id "
            "WHERE d.tipo IN ('DESCONOCIDO','VACIO') AND d.igual_a IS NULL "
            "UNION ALL SELECT 'la extensión no corresponde al contenido', 'revisar qué es', a.origen, "
            "a.ruta_relativa, '', a.nombre, a.tipo FROM archivos a WHERE a.extension_no_coincide = 1",
            (
                "qué pasa",
                "qué hacer",
                "origen",
                "archivo",
                "ruta dentro del ZIP",
                "nombre",
                "detalle",
            ),
        ),
    }
    generados.append(
        rc.escribir_excel(
            con,
            destino / "12_PENDIENTES_DE_REVISION" / f"DOCUMENTOS_PENDIENTES_DE_REVISION_{marca}",
            resumen,
            revisar,
        )
    )
    return generados


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Etapa 2 de la auditoría: huellas, páginas y texto digital (solo lee los originales)."
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados del reconocimiento")
    ap.add_argument(
        "--piloto",
        type=int,
        default=0,
        help="procesar solo N archivos de tamaño mediano y estimar el resto (0: todo)",
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar los Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"Etapa 2 de la auditoría (versión {VERSION}): huellas, páginas y texto digital.")
    avance.decir("Solo lee los originales y no descomprime nada al disco.")

    abierta = abrir(destino)
    if isinstance(abierta, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {abierta}")
        return 2
    con, buscador = abierta
    raices = {
        n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
    }
    if not raices:
        avance.decir("[NO SE PUEDE SEGUIR] la base no tiene orígenes: falta el reconocimiento")
        return 2
    for n, r in raices.items():
        if not r.is_dir():
            avance.decir(f"[NO SE PUEDE SEGUIR] no se encuentra el origen {n}: {r}")
            return 2
        if rc.esta_dentro(destino, r):
            avance.decir(f"[NO SE PUEDE SEGUIR] el destino queda dentro del origen {n}: {r}")
            return 2
    fitz = rc._pymupdf()
    if fitz is None:
        avance.decir("[NO SE PUEDE SEGUIR] falta PyMuPDF, que lee los PDF")
        return 2
    clasificador = el_clasificador()
    if clasificador is None:
        avance.decir("  (No se encontró el motor: los documentos quedan sin clase.)")

    lista = pendientes(con)
    if a.piloto:
        lista = elegir_piloto(lista, a.piloto)
    total_bytes = sum(f[5] or 0 for f in lista)
    avance.decir(
        f"  {'Piloto: ' if a.piloto else ''}{rc._miles(len(lista))} archivos por procesar,"
        f" {rc._gb(total_bytes)} GB."
    )
    ejecucion = con.execute(
        "INSERT INTO ejecuciones (etapa, version, inicio, parametros) VALUES (?,?,?,?)",
        (
            "procesamiento",
            VERSION,
            dt.datetime.now().isoformat(timespec="seconds"),
            json.dumps(vars(a), ensure_ascii=False),
        ),
    ).lastrowid
    t = Trabajo(con, buscador, fitz, clasificador, avance)
    inicio = time.monotonic()
    try:
        for n, fila in enumerate(lista, 1):
            procesar_archivo(t, raices, fila)
            hecho = t.cuentas["bytes"]
            seg = time.monotonic() - inicio
            resto = ""
            if hecho and seg > 0:
                resto = f" · falta ≈ {rc._duracion((total_bytes - hecho) / (hecho / seg))}"
            avance.cada_tanto(
                f"archivo {rc._miles(n)} de {rc._miles(len(lista))} · {rc._gb(hecho)} de"
                f" {rc._gb(total_bytes)} GB · {rc._miles(t.cuentas['paginas'])} páginas revisadas{resto}"
            )
    except KeyboardInterrupt:
        con.execute(
            "UPDATE ejecuciones SET fin=?, resultado=? WHERE id=?",
            (
                dt.datetime.now().isoformat(timespec="seconds"),
                "cortado: se sigue al volver a correrlo",
                ejecucion,
            ),
        )
        con.close()
        avance.decir(
            "\nCortado. Al volver a correrlo, sigue donde quedó: lo terminado no se repite."
        )
        return 130
    corrida = {
        "piloto": bool(a.piloto),
        "archivos": t.cuentas["archivos"],
        "bytes": t.cuentas["bytes"],
        "segundos": time.monotonic() - inicio,
    }
    comparar_huellas_oficiales(con, raices)
    resumen = armar_resumen(con, buscador, clasificador, corrida)
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_ETAPA2_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el inventario documental y los pendientes de revisión en Excel…")
        generados += exportar(con, destino, marca, resumen)
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    generados.append(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"Etapa 2: huellas, páginas y texto digital (versión {VERSION})"
        + (" — piloto" if a.piloto else ""),
    )
    con.execute(
        "UPDATE ejecuciones SET fin=?, resultado=? WHERE id=?",
        (dt.datetime.now().isoformat(timespec="seconds"), "terminado", ejecucion),
    )
    con.close()
    avance.decir("")
    avance.decir(resumen)
    avance.decir(f"Este resumen quedó en {r}")
    avance.decir("Es lo único que hace falta pegar en el chat: trae cifras, no nombres de archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
