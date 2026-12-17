"""Lo que trae UN origen de la auditoría, mirado aparte de los demás. SOLO LEE.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). Lo pidió Yesid el 16-12-2026, con la carpeta que bajó del
NAS de Comparta (`E:\\NAS_COMPARTA\\ENLACE_01`, 6.515 archivos y 99 GB): «informacion que nos
ayude a verificar lo que sea un docuemnto lo que sea que nos ayude como prueba para lo que
teniamos en la resolucion de la demanda». Esa carpeta entra a la base como un origen más (el
5), y los informes de siempre la mezclan con los otros cuatro. Este dice, de UN origen:

 1. Qué trae: cuántos archivos, de qué tipo y cuánto pesan, y las descargas que Chrome no
    terminó de guardar (`.crdownload`): la que abre completa se lee como cualquier otro
    archivo, y la que no abre quedó a medias y hay que volver a bajarla.
 2. Cuánto es copia de lo que ya estaba: con la huella SHA-256 de la etapa 2, cada documento
    del origen es nuevo o es copia de uno de otro origen (y dice de cuál).
 3. En cuáles facturas reclamadas aparece algo del origen, y sobre todo en las de la glosa
    8.1:
    - por el nombre del archivo, de la carpeta de adentro del ZIP o del ZIP;
    - por el texto de sus páginas (el digital de la etapa 2 y el del OCR de la etapa 5). Un
      documento que nombra 20 o más reclamadas es una lista y se cuenta aparte;
    - dentro de sus hojas de cálculo y textos (Excel, CSV, TXT, JSON, XML, Word y correos):
      cada celda o renglón con el número de una factura reclamada (`leer_hojas.py`). Una
      columna de plata no cuenta, porque un valor de $150.000 se escribe igual que la
      factura 150000.
    De cada glosada da el grupo que tenía SIN contar este origen (A a D, el de
    `glosadas_soportes.py`) y la plata en juego: así se sabe cuánto de lo que hay que buscar
    (B, C y D) tiene algo aquí.
 4. Qué traen los PDF del origen que llevan el número de una glosada, si la etapa 5 ya los
    leyó (`LEER_SOPORTES_AUDITORIA.cmd --demas`).
 5. Cómo son sus hojas de cálculo: las clases de hoja por los títulos de sus columnas, y sus
    correos: asunto, de quién, a quién, la fecha y los adjuntos.

LO QUE NO HACE. No cambia los grupos ni los demás informes. Que algo del origen lleve el
número de una factura no prueba que sea su soporte, ni que se haya enviado con la acreencia
(GC-06, GC-07): se abre y se revisa. Los PDF no se abren: su texto sale de la base. Las hojas
de cálculo y los textos sí se abren, solo para leer; los de adentro de un ZIP, en memoria, o
por partes si pasan de 512 MB.

LAS DESCARGAS SIN CONFIRMAR (16-12-2026). Del NAS llegaron 301 `.crdownload`, 281 con un
nombre de la forma que Chrome le pone a lo que nadie confirmó («Sin confirmar 123456.crdownload»).
El reconocimiento las abrió todas como ZIP, y por dentro traen las partes de un Excel: el final
del archivo está, aunque su nombre real se perdió. La etapa 2 las tomó por ZIP y contó cada
parte como un documento. Aquí cada una vuelve a ser un solo libro, que se lee entero (si le
falta un pedazo, la lectura lo dice); sus partes no se leen sueltas, porque solas no dicen en
qué columna va cada número. El número que Chrome pone en el nombre no es una factura y no se
busca (`buscar_pendientes.por_el_nombre`).

CUÁNTO TARDA. Lo que más pesa son las hojas de cálculo. Se leen varias a la vez
(`--procesos`), y un Excel de 12 MB tarda de 1 a 1,5 segundos (medido el 16-12-2026). Avisa
cada tanto cuánto lleva y cuánto le falta.

SE PUEDE CORTAR (Ctrl+C) Y VOLVER A CORRER: lo ya leído de cada hoja de cálculo queda anotado
en `14_BASE_DE_DATOS` y no se vuelve a leer. Con `--minutos N` lee hojas durante N minutos y
saca el informe con lo que lleve; la próxima vez sigue con las que faltan.

PRIVACIDAD (GC-03). El resumen para el chat trae solo cifras, los títulos de las columnas y
los nombres, con las palabras que no son de títulos enmascaradas (letras = A, números = 9).
Las rutas, lo que dicen las celdas, los correos y el texto de las páginas se quedan en el
Excel, en el PC.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import contextlib
import datetime as dt
import hashlib
import io
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import buscar_pendientes as bp  # noqa: E402
import glosadas_soportes as gs  # noqa: E402
import leer_hojas as lh  # noqa: E402
import leer_soportes as ls  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-16.2"

# Lo que este programa no sabe abrir por dentro: se dice, para abrirlo a mano.
NO_SE_ABREN = frozenset({"xls", "xlsb", "ods", "doc", "mdb", "accdb", "dbf", "rtf", "msg"})
IMAGENES = frozenset({"jpg", "jpeg", "png", "tif", "tiff", "bmp", "gif"})
A_MEDIAS = frozenset({"crdownload", "part", "partial", "download", "tmp"})
# La parte de adentro que dice que un ZIP con otro nombre es un Excel o un Word.
_PARTE_QUE_DICE_EL_TIPO = {"xl/workbook.xml": "xlsx", "word/document.xml": "docx"}
LEIDAS = "QUE_TRAE_EL_ORIGEN_HOJAS_LEIDAS.jsonl"
AVISO_CADA_SEG = 30
# Las hojas que se leen primero: las que por su nombre parecen de facturas o de la Clínica.
_NOMBRE_QUE_IMPORTA = re.compile(
    r"FACT|RADIC|GLOSA|ACREEN|GUANE|804006936|CUENTA|CARTERA|PAGO|AUDIT|RECLAM|SOPORT|CONCIL"
    r"|IPS|PRESTADOR|RIPS|CGU",
    re.IGNORECASE,
)

# Las palabras de los títulos de las columnas que se pueden mostrar en el chat. Cualquier
# otra sale enmascarada, porque el «título» de una hoja sin títulos puede ser un renglón de
# datos, con el nombre de un paciente (GC-03).
_PALABRAS_DE_TITULOS = frozenset(
    """
    FACTURA FACTURAS FACT NUMERO NUMEROS NUM NRO NO N PREFIJO CONSECUTIVO FECHA FECHAS
    VALOR VALORES VLR VR TOTAL TOTALES SALDO SALDOS RADICACION RADICADO RADICADA RADICADAS
    RAD ESTADO ESTADOS NIT IPS EPS PRESTADOR PRESTADORES ENTIDAD CODIGO COD TIPO TIPOS
    GLOSA GLOSAS GLOSADO GLOSADA OBSERVACION OBSERVACIONES OBS CAUSAL CAUSALES MOTIVO
    RESPUESTA RESPUESTAS ACEPTADO ACEPTADA LEVANTADO LEVANTADA RATIFICADO PAGO PAGOS
    PAGADO PAGADA ABONO ABONOS DEUDA CUENTA CUENTAS COBRO CONTRATO CONTRATOS MODALIDAD
    SERVICIO SERVICIOS CUPS CUM DOCUMENTO DOCUMENTOS IDENTIFICACION ID AFILIADO AFILIADOS
    USUARIO USUARIOS PACIENTE PACIENTES NOMBRE NOMBRES APELLIDO APELLIDOS PRIMER SEGUNDO
    REGIMEN MUNICIPIO DEPARTAMENTO DPTO SEDE ANO MES DIA PERIODO ANEXO ANEXOS SOPORTE
    SOPORTES FOLIO FOLIOS CD MEDIO ENVIO ENVIADO RECIBIDO RECIBIDA RECEPCION ENTREGA
    ENTREGADO ACTA ACREENCIA ACREENCIAS RECLAMACION RECLAMADO RECLAMADA CALIFICACION
    AUDITORIA AUDITOR FUNCIONARIO RESPONSABLE ITEM ITEMS DESCRIPCION DETALLE CANTIDAD
    UNITARIO EMISION EXPEDICION VENCIMIENTO INGRESO EGRESO ATENCION AUTORIZACION
    AUTORIZACIONES ORDEN HISTORIA CLINICA EPICRISIS RIPS SUBSIDIADO CONTRIBUTIVO NACIMIENTO
    SEXO GENERO EDAD TELEFONO DIRECCION ZONA NIVEL SISBEN GRUPO POBLACIONAL ETNIA
    DIAGNOSTICO CIE DEL DE LA LAS LOS EL Y A EN POR CON SIN PARA SI HOJA LISTADO RELACION
    LOTE PAQUETE CAJA CARPETA ARCHIVO ARCHIVOS GUIA OFICIO COMPARTA GUANE ESE ESS ACTUAL
    INICIAL FINAL NOVEDAD NOVEDADES TRASLADO RETIRO AFILIACION BDUA MS NS
    """.split()
)


# ═══════════════════════════════════════════════════════════════════════
#  Piezas
# ═══════════════════════════════════════════════════════════════════════


def es_del_nas(ruta: str | Path) -> bool:
    """Si el origen es lo que se bajó del NAS de Comparta (`relacionar.es_del_nas`)."""
    return rl.es_del_nas(ruta)


def titulo_para_el_chat(texto: str) -> str:
    """Un título de columna o de hoja para el chat: las palabras de títulos se ven; las
    demás salen enmascaradas (letras = A, números = 9). Un año (cuatro cifras o menos) se
    ve; un número más largo, no, porque puede ser una cédula."""
    salida = []
    for trozo in re.split(r"([^0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)", str(texto or "")):
        limpio = rl._sin_tildes(trozo).upper()
        if not trozo or not re.search(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", trozo):
            salida.append(trozo)
        elif (trozo.isdigit() and len(trozo) <= 4) or limpio in _PALABRAS_DE_TITULOS:
            salida.append(trozo)
        else:
            salida.append(rc._enmascarar(trozo))
    return re.sub(r"\s+", " ", "".join(salida)).strip()[:60]


def _envolver(prefijo: str, partes: list[str], ancho: int = 98) -> list[str]:
    """Las partes, separadas por « · », en renglones de hasta `ancho` letras."""
    lineas: list[str] = []
    actual = ""
    for parte in partes:
        junto = f"{actual} · {parte}" if actual else parte
        if actual and len(prefijo) + len(junto) > ancho:
            lineas.append(prefijo + actual)
            actual = parte
        else:
            actual = junto
    if actual:
        lineas.append(prefijo + actual)
    return (
        [lineas[0]] + [" " * len(prefijo) + x[len(prefijo) :] for x in lineas[1:]] if lineas else []
    )


def documentos_de_la_etapa2(con: sqlite3.Connection) -> dict[int, dict]:
    """Cada documento de la etapa 2, con su origen y el documento del que es copia. Una
    descarga sin confirmar que por dentro es un Excel o un Word va como un solo documento."""
    salida = {}
    for fila in con.execute(
        "SELECT d.id, d.archivo_id, d.ruta_interna, d.nombre, d.extension, d.tamano, d.sha256,"
        " d.paginas, d.paginas_con_texto, d.igual_a, d.clase, d.fecha_en_zip, d.error,"
        " a.origen, a.ruta_relativa FROM documentos d JOIN archivos a ON a.id = d.archivo_id"
    ):
        i, archivo_id, interno, nombre, ext, tamano, sha, paginas, con_texto, igual = fila[:10]
        clase, fecha, error, origen, archivo = fila[10:]
        salida[i] = {
            "id": i,
            "archivo_id": archivo_id,
            "ruta_interna": interno or "",
            "nombre": rc._base_del_nombre(nombre or interno or archivo or ""),
            "extension": (ext or "").lower(),
            "tamano": tamano or 0,
            "sha256": sha or "",
            "paginas": paginas or 0,
            "paginas_con_texto": con_texto or 0,
            "original": igual or i,
            "clase": clase or "",
            "fecha_en_zip": fecha or "",
            "error": error,
            "origen": origen,
            "archivo": archivo,
        }
    return un_documento_por_libro(con, salida)


def libros_sin_confirmar(con: sqlite3.Connection) -> dict[int, str]:
    """De cada descarga sin confirmar (`.crdownload`…) que por dentro es un Excel o un Word,
    su tipo de verdad: {archivo: «xlsx» o «docx»}. Sale del índice del ZIP que listó el
    reconocimiento: si lo listó, el final del archivo está. Si además le falta un pedazo del
    medio, la lectura lo dice."""
    if "zip_miembros" not in rl._tablas(con):
        return {}
    partes = sorted(_PARTE_QUE_DICE_EL_TIPO)
    terminaciones = sorted(A_MEDIAS)
    salida: dict[int, str] = {}
    for archivo_id, interno in con.execute(
        "SELECT m.archivo_id, lower(m.nombre_interno) FROM zip_miembros m"
        " JOIN archivos a ON a.id = m.archivo_id"
        f" WHERE lower(m.nombre_interno) IN ({','.join('?' * len(partes))})"
        f" AND lower(COALESCE(a.extension, '')) IN ({','.join('?' * len(terminaciones))})",
        (*partes, *terminaciones),
    ):
        salida.setdefault(archivo_id, _PARTE_QUE_DICE_EL_TIPO[interno])
    return salida


def un_documento_por_libro(con: sqlite3.Connection, salida: dict[int, dict]) -> dict[int, dict]:
    """La etapa 2 tomó por ZIP la descarga sin confirmar de un Excel, y contó cada parte de
    adentro (`xl/worksheets/sheet1.xml`…) como un documento. Aquí vuelve a ser uno solo, con
    su tipo de verdad y la huella del archivo entero, para leerlo como un libro."""
    libros = libros_sin_confirmar(con)
    partes: dict[int, list[int]] = defaultdict(list)
    for i, d in salida.items():
        if d["archivo_id"] in libros and d["ruta_interna"]:
            partes[d["archivo_id"]].append(i)
    if not partes:
        return salida
    de_partes: set[int] = set()
    nuevos: set[int] = set()
    for archivo_id, ids in sorted(partes.items()):
        origen, rel, tamano, sha = con.execute(
            "SELECT origen, ruta_relativa, tamano, sha256 FROM archivos WHERE id = ?",
            (archivo_id,),
        ).fetchone()
        de_partes.update(ids)
        for i in ids:
            del salida[i]
        nuevo = min(ids)
        nuevos.add(nuevo)
        salida[nuevo] = {
            "id": nuevo,
            "archivo_id": archivo_id,
            "ruta_interna": "",
            "nombre": rc._base_del_nombre(rel),
            "extension": libros[archivo_id],
            "tamano": tamano or 0,
            "sha256": sha or "",
            "paginas": 0,
            "paginas_con_texto": 0,
            "original": nuevo,
            "clase": "",
            "fecha_en_zip": "",
            "error": None,
            "origen": origen,
            "archivo": rel,
            "sin_confirmar": True,
        }
    # De cuál es copia: del primero con la misma huella. Lo que la etapa 2 daba por copia de
    # una de esas partes ya no tiene de cuál serlo.
    primero: dict[str, int] = {}
    for i in sorted(salida):
        if salida[i]["sha256"]:
            primero.setdefault(salida[i]["sha256"], i)
    huellas = {salida[i]["sha256"] for i in nuevos if salida[i]["sha256"]}
    for i, d in salida.items():
        if i in nuevos or d["original"] in de_partes or d["sha256"] in huellas:
            d["original"] = primero.get(d["sha256"], i) if d["sha256"] else i
    return salida


def descargas_sin_confirmar(con: sqlite3.Connection, origen: int) -> list[dict]:
    """Las descargas que Chrome no terminó de guardar (`.crdownload`…), con lo que son por
    dentro («es»): «xlsx» o «docx» si abren como un Excel o un Word, «zip» si abren como un
    ZIP de otra cosa, y vacío si no abren o no se sabe si están enteras (a medias)."""
    libros = libros_sin_confirmar(con)
    terminaciones = sorted(A_MEDIAS)
    if "zips_listados" in rl._tablas(con):
        sql = (
            "SELECT a.id, a.ruta_relativa, a.tamano, a.tipo, z.archivo_id IS NOT NULL, z.error"
            " FROM archivos a LEFT JOIN zips_listados z ON z.archivo_id = a.id"
        )
    else:
        sql = "SELECT a.id, a.ruta_relativa, a.tamano, a.tipo, 0, NULL FROM archivos a"
    salida = []
    for archivo_id, rel, tamano, tipo, listado, error in con.execute(
        sql + " WHERE a.origen = ? AND lower(COALESCE(a.extension, '')) IN"
        f" ({','.join('?' * len(terminaciones))}) ORDER BY a.ruta_relativa",
        (origen, *terminaciones),
    ):
        if archivo_id in libros:
            es = libros[archivo_id]
        elif tipo == "ZIP" and listado and not error:
            es = "zip"
        else:
            es = ""
        salida.append({"archivo_id": archivo_id, "ruta": rel, "tamano": tamano or 0, "es": es})
    return salida


def estado_de_las_descargas(
    descargas: list[dict], info: dict[int, dict], hojas: dict[int, dict]
) -> dict[int, tuple[str, str, str]]:
    """De cada descarga sin confirmar: (qué es por dentro, qué pasó, qué hacer)."""
    doc_de = {d["archivo_id"]: i for i, d in info.items() if d.get("sin_confirmar")}
    salida = {}
    for x in descargas:
        if x["es"] in ("xlsx", "docx"):
            que = "un Excel completo" if x["es"] == "xlsx" else "un Word completo"
            i = doc_de.get(x["archivo_id"])
            h = hojas.get(i) if i is not None else None
            if i is None:
                estado = (que, "la etapa 2 no ha pasado por ella", "correr PROCESAR_AUDITORIA")
            elif h is None:
                estado = (que, "todavía sin leer", "volver a correr esto: sigue donde iba")
            elif h.get("error"):
                estado = (que, f"no se dejó leer: {h['error']}", "volver a bajarla del NAS")
            else:
                estado = (que, "se leyó entera", "nada: lo que trae va en las demás hojas")
        elif x["es"] == "zip":
            estado = ("un ZIP completo", "sus documentos van con los demás", "nada")
        else:
            estado = ("no abre", "quedó a medias", "volver a bajarla del NAS")
        salida[x["archivo_id"]] = estado
    return salida


def _ruta(d: dict) -> str:
    return d["archivo"] + (f" → {d['ruta_interna']}" if d["ruta_interna"] else "")


def de_donde_es_copia(d: dict, info: dict[int, dict], origen: int) -> str:
    """«nuevo», «copia de otro del mismo origen» o «copia del origen N»."""
    o = info.get(d["original"])
    if d["original"] == d["id"] or o is None:
        return "nuevo"
    if o["origen"] == origen:
        return "copia de otro del mismo origen"
    return f"copia del origen {o['origen']}"


def inventario(con: sqlite3.Connection, origen: int, info: dict[int, dict]) -> dict:
    """Las cifras del origen: archivos, documentos por tipo, copias, PDF nuevos y fechas."""
    # Una descarga a medias de un Excel empieza como un ZIP: no se cuenta como ZIP.
    archivos = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(tamano), 0), SUM(CASE WHEN tipo = 'ZIP' AND"
        " lower(COALESCE(extension, '')) NOT IN ("
        + ",".join("?" * len(A_MEDIAS))
        + ") THEN 1 ELSE 0 END) FROM archivos WHERE origen = ?",
        (*sorted(A_MEDIAS), origen),
    ).fetchone()
    descargas = descargas_sin_confirmar(con, origen)
    procesados = None
    if "archivos_procesados" in rl._tablas(con):
        procesados = con.execute(
            "SELECT COUNT(*) FROM archivos_procesados p JOIN archivos a ON a.id = p.archivo_id"
            " WHERE a.origen = ?",
            (origen,),
        ).fetchone()[0]
    docs = [d for d in info.values() if d["origen"] == origen]
    por_ext: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for d in docs:
        x = por_ext[
            (d["extension"] or "(sin)") + (" sin confirmar" if d.get("sin_confirmar") else "")
        ]
        x[0] += 1
        x[1] += d["tamano"]
    nuevos_pdf = [d for d in docs if d["extension"] == "pdf" and d["original"] == d["id"]]
    leidos = ls.documentos_leidos(con, [d["id"] for d in nuevos_pdf]) if nuevos_pdf else set()
    return {
        "archivos": archivos[0],
        "bytes": archivos[1],
        "zips": archivos[2] or 0,
        "descargas": descargas,
        "procesados": procesados,
        "documentos": len(docs),
        "por_extension": sorted(por_ext.items(), key=lambda kv: (-kv[1][0], kv[0])),
        "copias": Counter(de_donde_es_copia(d, info, origen) for d in docs),
        "pdf_nuevos": len(nuevos_pdf),
        "paginas_nuevas": sum(d["paginas"] for d in nuevos_pdf),
        "paginas_nuevas_con_texto": sum(d["paginas_con_texto"] for d in nuevos_pdf),
        "pdf_nuevos_leidos": len(leidos),
        "meses_en_zip": Counter((d["fecha_en_zip"] or "")[:7] for d in docs if d["fecha_en_zip"]),
    }


# ═══════════════════════════════════════════════════════════════════════
#  Las hojas de cálculo y los textos: varios a la vez, y lo leído queda anotado
# ═══════════════════════════════════════════════════════════════════════

_BUSCADOS: frozenset[str] = frozenset()
_NIT = ""


def _preparar(buscados: frozenset[str], nit: str) -> None:
    """Lo que necesita cada proceso que lee: los números que busca."""
    global _BUSCADOS, _NIT
    _BUSCADOS, _NIT = buscados, nit


def leer_un_archivo(tarea: tuple) -> dict:
    """Lo que trae un archivo (en un proceso aparte). `tarea`: (raíz del origen, archivo,
    ruta de adentro del ZIP, extensión, clave)."""
    raiz, archivo, interno, extension, clave = tarea
    inicio = time.monotonic()
    try:
        if interno:
            r = _leer_de_adentro(Path(raiz), archivo, interno, extension)
        else:
            r = lh.leer(rc.ruta_para_abrir(Path(raiz), archivo), extension, _BUSCADOS, _NIT)
    except Exception as e:  # noqa: BLE001 — dañado, con clave, cortado o en otro formato
        r = {"hojas": [], "hallados": [], "de_mas": 0, "error": f"{type(e).__name__}: {e}"[:200]}
    r["segundos"] = round(time.monotonic() - inicio, 2)
    r["clave"] = clave
    return r


def _leer_de_adentro(raiz: Path, archivo: str, interno: str, extension: str) -> dict:
    """Un archivo de adentro de un ZIP, sin sacarlo al disco: en memoria si cabe
    (`rc.TOPE_EN_MEMORIA`); si no, por partes, para no llenar la memoria del PC."""
    if "!/" in interno:  # de un ZIP de adentro: esos se leen en memoria desde el reconocimiento
        lector = ls.Lector({0: raiz})
        try:
            datos = lector.leer(0, archivo, interno)
        finally:
            lector.cerrar()
        return lh.leer(io.BytesIO(datos), extension, _BUSCADOS, _NIT)
    with zipfile.ZipFile(rc.ruta_para_abrir(raiz, archivo)) as zf:
        miembro = zf.getinfo(interno)
        if miembro.file_size <= rc.TOPE_EN_MEMORIA:
            return lh.leer(io.BytesIO(zf.read(miembro)), extension, _BUSCADOS, _NIT)
        if extension in ("docx", "eml"):
            raise ValueError(f"muy grande para leerlo en memoria ({miembro.file_size} bytes)")
        with zf.open(miembro) as f:
            return lh.leer(f, extension, _BUSCADOS, _NIT)


def _clave(d: dict) -> str:
    return d["sha256"] or f"{d['archivo_id']}:{d['ruta_interna']}"


def _huella_de_la_lista(buscados: frozenset[str], nit: str) -> str:
    return hashlib.sha256((" ".join(sorted(buscados)) + "|" + nit).encode()).hexdigest()[:12]


def leer_las_hojas(
    raices: dict[int, Path],
    docs: list[dict],
    buscados: frozenset[str],
    nit: str,
    guardadas: Path,
    procesos: int,
    minutos: float | None,
    avance: rc.Avance,
) -> tuple[dict[int, dict], int]:
    """(de cada documento, lo que trae; cuántas hojas distintas faltan por leer). Las ya
    leídas se toman de `guardadas`. Primero van las que por su nombre parecen de facturas,
    los correos y los Word; después, de la más liviana a la más pesada."""
    lista = _huella_de_la_lista(buscados, nit)
    previas: dict[str, dict] = {}
    if guardadas.exists():
        for linea in guardadas.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(linea)
            except ValueError:
                continue  # adorno: un renglón cortado por un Ctrl+C se vuelve a leer
            if r.get("lista") == lista and r.get("version") == lh.VERSION:
                previas[r["clave"]] = r
    grupos: dict[str, list[dict]] = defaultdict(list)
    for d in docs:
        if d["extension"] in lh.SE_LEEN and d["tamano"]:
            grupos[_clave(d)].append(d)
    resultados = {clave: previas[clave] for clave in grupos if clave in previas}
    faltan = [clave for clave in grupos if clave not in resultados]
    faltan.sort(
        key=lambda c: (
            not (
                _NOMBRE_QUE_IMPORTA.search(grupos[c][0]["nombre"])
                or grupos[c][0]["extension"] in ("eml", "docx")
            ),
            grupos[c][0]["tamano"],
        )
    )
    total = len(faltan)
    if total:
        avance.decir(
            f"  Hojas de cálculo y textos: {rc._miles(len(grupos))} distintos; ya leídos:"
            f" {rc._miles(len(resultados))}; por leer: {rc._miles(total)}"
            f" ({rc._gb(sum(grupos[c][0]['tamano'] for c in faltan))} GB), con {procesos}"
            " proceso(s)."
        )
    tareas = [
        (
            str(raices[grupos[c][0]["origen"]]),
            grupos[c][0]["archivo"],
            grupos[c][0]["ruta_interna"],
            grupos[c][0]["extension"],
            c,
        )
        for c in faltan
    ]
    inicio = time.monotonic()
    ultimo_aviso = inicio
    hechos, bytes_hechos = 0, 0
    bytes_total = sum(grupos[c][0]["tamano"] for c in faltan) or 1
    guardadas.parent.mkdir(parents=True, exist_ok=True)

    def anotar(r: dict, f) -> None:
        nonlocal hechos, bytes_hechos, ultimo_aviso
        r.update(lista=lista, version=lh.VERSION)
        f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        f.flush()
        resultados[r["clave"]] = r
        hechos += 1
        bytes_hechos += grupos[r["clave"]][0]["tamano"]
        ahora = time.monotonic()
        if ahora - ultimo_aviso >= AVISO_CADA_SEG:
            ultimo_aviso = ahora
            falta = (ahora - inicio) / max(bytes_hechos, 1) * (bytes_total - bytes_hechos)
            avance.decir(
                f"  … {rc._miles(hechos)} de {rc._miles(total)} leídos"
                f" ({rc._duracion(ahora - inicio)}); faltan ≈ {rc._duracion(falta)}"
            )

    def se_acabo_el_tiempo() -> bool:
        return minutos is not None and time.monotonic() - inicio >= minutos * 60

    with open(guardadas, "a", encoding="utf-8") as f:
        if procesos <= 1:
            _preparar(buscados, nit)
            for t in tareas:
                if se_acabo_el_tiempo():
                    break
                anotar(leer_un_archivo(t), f)
        else:
            grupo = cf.ProcessPoolExecutor(
                max_workers=procesos, initializer=_preparar, initargs=(buscados, nit)
            )
            try:
                siguientes = iter(tareas)
                en_curso = set()
                for t in siguientes:
                    en_curso.add(grupo.submit(leer_un_archivo, t))
                    if len(en_curso) >= procesos * 2:
                        break
                while en_curso:
                    hechas, en_curso = cf.wait(en_curso, return_when=cf.FIRST_COMPLETED)
                    for futuro in hechas:
                        anotar(futuro.result(), f)
                        if not se_acabo_el_tiempo():
                            t = next(siguientes, None)
                            if t is not None:
                                en_curso.add(grupo.submit(leer_un_archivo, t))
            finally:
                grupo.shutdown(wait=True, cancel_futures=True)
    salida: dict[int, dict] = {}
    for clave, iguales in grupos.items():
        if clave in resultados:
            for d in iguales:
                salida[d["id"]] = resultados[clave]
    return salida, len([c for c in grupos if c not in resultados])


# ═══════════════════════════════════════════════════════════════════════
#  Cada glosada: su grupo sin el origen, y lo que hay de ella en el origen
# ═══════════════════════════════════════════════════════════════════════


def grupos_sin_el_origen(
    con: sqlite3.Connection,
    facturas: list[dict],
    docs: list[dict],
    con_81: set[str],
    nit: str,
    origen: int,
) -> dict[str, str]:
    """La letra del grupo de cada glosada como la da `glosadas_soportes.py`, pero sin los
    documentos de este origen: el grupo que tenía antes de sumarlo."""
    rel = rl.relacionar(facturas, [d for d in docs if d["origen"] != origen], nit)
    _lista, por_factura, _lugares, vacios = ls.objetivos(con, facturas, rel, con_81, False)
    todos = sorted({d for ds in por_factura.values() for d in ds})
    folios = ls.folios_de(con, todos)
    errores = ls.errores_de(con, todos)
    leidos = ls.documentos_leidos(con, todos)
    resumenes = {n: ls.resumen_de_factura(n, ds, folios) for n, ds in por_factura.items()}
    reclamadas = {f["numero"] for f in facturas}
    return {
        n: gs.grupo_de(n, por_factura, resumenes, errores, leidos, vacios)
        for n in con_81
        if n in reclamadas
    }


# El orden en que se dice lo que hay de cada factura: la primera que cumpla. Así cada
# glosada cae en una sola fila y las cifras suman al total.
LO_QUE_HAY = (
    ("pdf_A", "su PDF, con soportes de la atención (preliminar)"),
    ("pdf_B", "su PDF, solo papeles administrativos"),
    ("pdf_C", "su PDF, solo la factura"),
    ("pdf_E", "su PDF, sin nada que se reconozca"),
    ("pdf_sin_leer", "su PDF, todavía sin leer"),
    ("nombre", "otro archivo con su número en el nombre"),
    ("texto", "la nombra el texto de un documento (no una lista)"),
    ("excel", "en una hoja de cálculo o correo, en columna de facturas"),
    ("excel_otra", "solo en otra columna de una hoja de cálculo (revisar)"),
    ("listas", "solo en listas (resolución, listados)"),
    ("nada", "nada de este origen"),
)


def _vacio() -> dict:
    return {"pdf": [], "nombre": [], "texto": [], "listas": set(), "excel": []}


def lo_que_hay_de_cada_una(
    con: sqlite3.Connection,
    facturas: list[dict],
    info: dict[int, dict],
    docs_del_origen: list[dict],
    zips_del_origen: list[dict],
    hojas: dict[int, dict],
    origen: int,
    nit: str,
) -> dict[str, dict]:
    """De cada factura reclamada, todo lo del origen que lleva su número."""
    reclamadas = {f["numero"] for f in facturas}
    buscados = {n for n in reclamadas if len(n) >= bp.MIN_CIFRAS}
    r: dict[str, dict] = {n: _vacio() for n in reclamadas}
    clave_a_id = {(d["archivo_id"], d["ruta_interna"]): i for i, d in info.items()}
    # Por el nombre.
    for h in bp.por_el_nombre(docs_del_origen, zips_del_origen, buscados, nit):
        d = h["doc"]
        i = clave_a_id.get((d["archivo_id"], d["ruta_interna"]))
        if d["extension"] == "pdf" and d.get("tamano") and i is not None:
            if i not in r[h["numero"]]["pdf"]:
                r[h["numero"]]["pdf"].append(i)
        else:
            r[h["numero"]]["nombre"].append(h)
    # Por el texto de las páginas. El texto se guarda una sola vez por contenido: el de un
    # documento del origen que es copia de otro está en el original.
    originales = {d["original"] for d in info.values() if d["origen"] == origen}
    paginas, cuantas = bp.por_el_texto(con, reclamadas, buscados, bp._clases_de_la_etapa5(con))
    for p in paginas:
        if p["documento"] not in originales:
            continue
        if cuantas.get(p["documento"], 0) >= bp.LISTA_DESDE:
            r[p["numero"]]["listas"].add(p["documento"])
        else:
            r[p["numero"]]["texto"].append(p)
    # En las hojas de cálculo y los textos.
    vistos: set[tuple] = set()
    for i, hoja in hojas.items():
        columnas = {(h["hoja"], int(c)): x for h in hoja["hojas"] for c, x in h["columnas"].items()}
        for numero, nombre_hoja, renglon, col, valor, texto in hoja["hallados"]:
            clave = (info[i]["sha256"] or i, numero, nombre_hoja, renglon, col)
            if clave in vistos or numero not in r:
                continue  # la misma hoja copiada en dos lugares del origen
            vistos.add(clave)
            x = columnas.get((nombre_hoja, col), {})
            clase = x.get("clase", lh.OTRA)
            if info[i]["extension"] in ("eml", "docx", "json", "xml"):
                clase = lh.DE_FACTURAS  # un correo o un escrito que la nombra
            if clase == lh.DE_PLATA:
                continue  # un valor de plata que se escribe igual: va solo en En_las_hojas
            r[numero]["excel"].append(
                {
                    "documento": i,
                    "hoja": nombre_hoja,
                    "renglon": renglon,
                    "columna": x.get("titulo") or x.get("letra") or lh.indice_a_letra(col),
                    "clase": clase,
                    "valor": valor,
                    "texto": texto,
                }
            )
    return r


def que_hay(x: dict, resumen_pdf: dict | None, pdf_leidos: bool) -> str:
    """La clave de `LO_QUE_HAY` de una factura. `pdf_leidos`: si la etapa 5 ya pasó por
    todos sus PDF del origen, aunque no hayan dejado páginas (un PDF vacío o sin páginas)."""
    if x["pdf"]:
        if resumen_pdf and resumen_pdf["leidas"]:
            return {"A": "pdf_A", "B": "pdf_B", "C": "pdf_C"}.get(
                gs.DEL_TIPO.get(resumen_pdf["tipo_de_pdf"], "E"), "pdf_E"
            )
        return "pdf_E" if pdf_leidos else "pdf_sin_leer"
    if x["nombre"]:
        return "nombre"
    if x["texto"]:
        return "texto"
    if any(e["clase"] == lh.DE_FACTURAS for e in x["excel"]):
        return "excel"
    if any(e["clase"] == lh.OTRA for e in x["excel"]):
        return "excel_otra"
    if x["listas"]:
        return "listas"
    return "nada"


def solo_copias(x: dict, info: dict[int, dict], origen: int) -> bool:
    """Si todo lo del origen que nombra a la factura ya estaba en otro origen: sus PDF son
    copias (por la huella) de los de otro origen, y las páginas que la nombran son de
    documentos que estaban antes. Lo de una hoja de cálculo o de otro archivo con su número
    en el nombre no cuenta como copia: ningún informe había leído su contenido."""
    if x["excel"] or x["nombre"]:
        return False
    textos = [p["documento"] for p in x["texto"]]  # el texto vive en el original
    if not x["pdf"] and not textos:
        return False
    nuevos = [i for i in x["pdf"] if info[i]["original"] == i]
    nuevos += [d for d in textos if info[d]["origen"] == origen]
    return not nuevos


# ═══════════════════════════════════════════════════════════════════════
#  El resumen para el chat (solo cifras, GC-03)
# ═══════════════════════════════════════════════════════════════════════


def columnas_con_facturas(
    hojas: dict[int, dict], info: dict[int, dict], glosadas: set[str]
) -> list[tuple]:
    """(con la 8.1, reclamadas, documento, hoja, columna) de cada columna que no es de plata
    y trae números de facturas reclamadas, de cada hoja de cálculo distinta; primero las que
    traen más glosadas."""
    distintas: dict[str, tuple[int, dict]] = {}
    for i, h in hojas.items():
        if info[i]["extension"] in lh.DE_LIBRO | lh.EN_COLUMNAS:  # los correos van aparte
            distintas.setdefault(info[i]["sha256"] or str(i), (i, h))
    salida = []
    for i, h in distintas.values():
        por_columna: dict[tuple, set] = defaultdict(set)
        for numero, nombre_hoja, _renglon, col, _v, _t in h["hallados"]:
            por_columna[(nombre_hoja, col)].add(numero)
        for hoja in h["hojas"]:
            for c, x in hoja["columnas"].items():
                if x["clase"] == lh.DE_PLATA:
                    continue
                en_81 = len(por_columna.get((hoja["hoja"], int(c)), set()) & glosadas)
                salida.append((en_81, x["distintas"], i, hoja, x))
    salida.sort(key=lambda t: (-t[0], -t[1]))
    return salida


def clases_de_hoja(hojas: dict[int, dict], info: dict[int, dict]) -> list[tuple]:
    """Las hojas de cálculo agrupadas por los títulos de sus columnas (enmascarados):
    (títulos, cuántas hojas, cuántos renglones), de la más común a la menos."""
    vistas: set[str] = set()
    clases: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for i, h in hojas.items():
        clave = info[i]["sha256"] or str(i)
        if clave in vistas or info[i]["extension"] not in lh.DE_LIBRO | lh.EN_COLUMNAS:
            continue
        vistas.add(clave)
        for hoja in h["hojas"]:
            titulos = " | ".join(titulo_para_el_chat(t) for t in hoja["titulos"][:6] if t)
            x = clases[titulos or "(sin títulos)"]
            x[0] += 1
            x[1] += hoja["renglones"]
    return sorted(((t, n, r) for t, (n, r) in clases.items()), key=lambda x: (-x[1], x[0]))


def _las_descargas_en_el_resumen(
    descargas: list[dict], info: dict[int, dict], hojas: dict[int, dict]
) -> list[str]:
    """Las descargas sin confirmar, en el resumen: cuántas abren, cuántas se leyeron y cuántas
    hay que volver a bajar."""
    estados = estado_de_las_descargas(descargas, info, hojas)
    libros = [x for x in descargas if x["es"] in ("xlsx", "docx")]
    pasado = Counter(estados[x["archivo_id"]][1].split(":")[0] for x in libros)
    leidas, rotas = pasado["se leyó entera"], pasado["no se dejó leer"]
    zips = sum(1 for x in descargas if x["es"] == "zip")
    no_abren = sum(1 for x in descargas if not x["es"])
    volver = [x for x in descargas if estados[x["archivo_id"]][2] == "volver a bajarla del NAS"]
    de_chrome = sum(
        1 for x in libros if bp._NOMBRE_DE_CHROME.fullmatch(rc._base_del_nombre(x["ruta"]))
    )
    L = [
        f"  DESCARGAS QUE CHROME NO TERMINÓ DE GUARDAR (.crdownload): {rc._miles(len(descargas))}"
        f" ({rc._gb(sum(x['tamano'] for x in descargas))} GB)"
    ]
    partes = []
    if libros:
        partes += [
            f"abren completas como Excel o Word: {rc._miles(len(libros))}",
            f"se leyeron enteras: {rc._miles(leidas)}",
            f"no se dejaron leer: {rc._miles(rotas)}",
            f"sin leer todavía: {rc._miles(len(libros) - leidas - rotas)}",
        ]
    if zips:
        partes.append(f"abren completas como ZIP: {rc._miles(zips)}")
    if no_abren:
        partes.append(f"no abren: {rc._miles(no_abren)}")
    L += _envolver("    ", partes)
    if de_chrome:
        L += [
            f"    {rc._miles(de_chrome)} de las que abren se llaman «Sin confirmar …»: su nombre"
            " real se perdió,",
            "    y lo que son sale de sus hojas (hoja Hojas_de_calculo).",
        ]
    if volver:
        L.append(
            f"    HAY QUE VOLVER A BAJAR DEL NAS: {rc._miles(len(volver))}"
            f" ({rc._gb(sum(x['tamano'] for x in volver))} GB; hoja Descargas_sin_confirmar)."
        )
    return L


def armar_resumen(
    origen: int,
    raiz: Path,
    pista: str,
    inv: dict,
    filas: list[dict],
    sin_la_81: list[dict],
    hojas: dict[int, dict],
    faltan_hojas: int,
    info: dict[int, dict],
    nit: str,
) -> str:
    """El resumen para el chat: solo cifras, títulos de columnas y nombres enmascarados."""
    P = ls._plata
    del_origen = [d for d in info.values() if d["origen"] == origen and d["tamano"]]
    L = [
        f"LO QUE TRAE EL ORIGEN {origen} (versión {VERSION}) — PRELIMINAR",
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}. Solo se leyó: nada se escribió en los"
        " orígenes.",
        f"ORIGEN {origen}: {raiz}",
    ]
    if es_del_nas(raiz):
        L.append("  Es lo que se bajó del NAS de Comparta.")
    if "FUPD" in pista:
        L.append("  Trae el FUPD: los demás informes lo toman como descarga de la acreencia.")
    L += [
        "",
        "1. QUÉ TRAE",
        f"  {rc._miles(inv['archivos'])} archivos, {rc._gb(inv['bytes'])} GB"
        f" ({rc._miles(inv['zips'])} ZIP) · {rc._miles(inv['documentos'])} documentos,"
        " contando los de adentro de los ZIP",
    ]
    if inv["descargas"]:
        L += _las_descargas_en_el_resumen(inv["descargas"], info, hojas)
    if inv["procesados"] is not None and inv["procesados"] < inv["archivos"]:
        L += [
            f"  OJO: la etapa 2 solo ha pasado por {rc._miles(inv['procesados'])} de esos"
            " archivos.",
            "  Corra PROCESAR_AUDITORIA y vuelva a correr esto.",
        ]
    tabla = [(ext, rc._miles(x[0]), rc._gb(x[1])) for ext, x in inv["por_extension"][:12]]
    L += rc._tabla(tabla, ("tipo", "documentos", "GB"))
    if len(inv["por_extension"]) > 12:
        L.append(f"  … y {len(inv['por_extension']) - 12} tipos más (en el Excel)")
    if inv["meses_en_zip"]:
        L += _envolver(
            "  fecha con que se metieron a los ZIP: ",
            [f"{m}: {rc._miles(c)}" for m, c in sorted(inv["meses_en_zip"].items())],
        )
    copias = inv["copias"]
    de_otros = sorted(
        (k.replace("copia del ", ""), v) for k, v in copias.items() if k.startswith("copia del")
    )
    L += ["", "2. CUÁNTO ES COPIA DE LO QUE YA ESTABA (por la huella SHA-256)"]
    L += _envolver(
        "  ",
        [
            f"nuevos: {rc._miles(copias.get('nuevo', 0))}",
            f"copias de otro origen: {rc._miles(sum(v for _k, v in de_otros))}",
            *(f"{k}: {rc._miles(v)}" for k, v in de_otros),
            "repetidos dentro del origen:"
            f" {rc._miles(copias.get('copia de otro del mismo origen', 0))}",
        ],
    )
    L.append(
        f"  PDF nuevos: {rc._miles(inv['pdf_nuevos'])}, con {rc._miles(inv['paginas_nuevas'])}"
        f" páginas ({rc._miles(inv['paginas_nuevas_con_texto'])} con texto digital) · leídos"
        f" por la etapa 5: {rc._miles(inv['pdf_nuevos_leidos'])}"
    )
    if inv["pdf_nuevos_leidos"] < inv["pdf_nuevos"]:
        L.append("  Para leer los que faltan: LEER_SOPORTES_AUDITORIA.cmd con --demas.")
    # 3. Las glosadas.
    L += [
        "",
        "3. LAS GLOSADAS (8.1) CON ALGO DE ESTE ORIGEN",
        "  grupo: el que tenían SIN este origen · en juego: la regla del recurso",
    ]
    if faltan_hojas:
        L.append(
            f"  OJO: faltan {rc._miles(faltan_hojas)} hojas de cálculo por leer: las cifras"
            " pueden subir."
        )
    tabla = []
    for letra in "ABCDEF":
        fs = [f for f in filas if f["letra"] == letra]
        if not fs and letra not in "ABCD":
            continue
        con_algo = [f for f in fs if f["hay"] != "nada"]
        tabla.append(
            (
                gs.NOMBRE[letra][:31],
                rc._miles(len(fs)),
                P(sum(f["en_juego"] for f in fs)),
                rc._miles(len(con_algo)),
                P(sum(f["en_juego"] for f in con_algo)),
            )
        )
    con_algo = [f for f in filas if f["hay"] != "nada"]
    tabla.append(
        (
            "Total",
            rc._miles(len(filas)),
            P(sum(f["en_juego"] for f in filas)),
            rc._miles(len(con_algo)),
            P(sum(f["en_juego"] for f in con_algo)),
        )
    )
    L += rc._tabla(tabla, ("grupo", "glosadas", "en juego", "con algo aquí", "en juego "))
    buscar = [f for f in filas if f["letra"] in gs.POR_BUSCAR]
    L += [
        "",
        f"  LAS POR BUSCAR (B, C y D): {rc._miles(len(buscar))} · en juego"
        f" {P(sum(f['en_juego'] for f in buscar))}. Lo que hay de ellas aquí:",
    ]
    tabla = []
    for clave, nombre in LO_QUE_HAY:
        fs = [f for f in buscar if f["hay"] == clave]
        if fs or clave == "nada":
            tabla.append((nombre[:58], rc._miles(len(fs)), P(sum(f["en_juego"] for f in fs))))
    L += rc._tabla(tabla, ("lo que hay", "facturas", "en juego"))
    copias_81 = [f for f in buscar if f["hay"] != "nada" and f["solo_copias"]]
    if copias_81:
        L.append(
            "  de esas, con todo en documentos que ya estaban en otro origen (copias):"
            f" {rc._miles(len(copias_81))}"
        )
    otras = [f for f in sin_la_81 if f["hay"] not in ("nada", "listas")]
    L.append(
        f"  De las reclamadas sin la 8.1: {rc._miles(len(otras))} con algo aquí"
        " (no cambian nada de la 8.1)."
    )
    # 4. Las hojas de cálculo, los textos y los correos.
    L += ["", "4. SUS HOJAS DE CÁLCULO, TEXTOS Y CORREOS"]
    distintas = {info[i]["sha256"] or str(i): (i, h) for i, h in hojas.items()}
    por_tipo = Counter(info[i]["extension"] for i, _h in distintas.values())
    errores = sum(1 for _i, h in distintas.values() if h.get("error"))
    L += _envolver(
        "  leídos por dentro (distintos por la huella): ",
        [f".{e} {rc._miles(c)}" for e, c in sorted(por_tipo.items())]
        + [f"no se pudieron abrir: {rc._miles(errores)}"]
        + ([f"FALTAN POR LEER: {rc._miles(faltan_hojas)}"] if faltan_hojas else []),
    )
    no_se_abren = Counter(d["extension"] for d in del_origen if d["extension"] in NO_SE_ABREN)
    if no_se_abren:
        L += _envolver(
            "  en formatos que este programa no abre (abrirlos a mano): ",
            [f".{e} {rc._miles(c)}" for e, c in sorted(no_se_abren.items())],
        )
    imagenes = sum(1 for d in del_origen if d["extension"] in IMAGENES)
    if imagenes:
        L.append(f"  imágenes (PNG, JPG…), sin leer: {rc._miles(imagenes)}")
    correos = [h for i, h in distintas.values() if info[i]["extension"] == "eml"]
    if correos:
        con_facturas = sum(1 for h in correos if h["hallados"])
        adjuntos = sum(len((h.get("correo") or {}).get("adjuntos") or []) for h in correos)
        L.append(
            f"  correos: {rc._miles(len(correos))}, con {rc._miles(adjuntos)} adjuntos;"
            f" nombran facturas reclamadas: {rc._miles(con_facturas)} (hoja Correos)"
        )
    clases = clases_de_hoja(hojas, info)
    if clases:
        L.append("  CLASES DE HOJA, POR LOS TÍTULOS DE SUS COLUMNAS (las 8 más comunes):")
        for titulos, n, renglones in clases[:8]:
            L.append(f"  - {rc._miles(n)} hojas, {rc._miles(renglones)} renglones:")
            L.append(f"      {titulos[:90]}")
        if len(clases) > 8:
            L.append(f"  … y {rc._miles(len(clases) - 8)} clases más (en el Excel)")
    con_numeros = columnas_con_facturas(hojas, info, {f["numero"] for f in filas})
    L.append(
        f"  COLUMNAS CON NÚMEROS DE FACTURAS RECLAMADAS (sin las de plata):"
        f" {rc._miles(len(con_numeros))}"
    )
    for en_81, distintas_c, i, hoja, x in con_numeros[:10]:
        nombre = bp.nombre_para_el_chat(info[i]["nombre"], nit)
        donde = (
            "" if hoja["hoja"] == "(texto)" else f" › «{titulo_para_el_chat(hoja['hoja'])[:20]}»"
        )
        L.append(f"  - {nombre[:45]}{donde}: {rc._miles(hoja['renglones'])} renglones")
        L.append(
            f"      columna «{(titulo_para_el_chat(x['titulo']) or x['letra'])[:30]}»"
            f" ({x['clase']}): {rc._miles(distintas_c)} reclamadas,"
            f" {rc._miles(en_81)} con la 8.1"
        )
    if len(con_numeros) > 10:
        L.append(f"  … y {len(con_numeros) - 10} columnas más (en el Excel)")
    L += [
        "",
        "LO QUE ESTO NO DICE",
        "  - Que algo lleve el número de una factura no prueba que sea su soporte, ni que",
        "    se haya enviado con la acreencia (GC-06, GC-07): se abre y se revisa.",
        "  - Los grupos no cambian aquí: son los de GLOSADAS_SOPORTES sin este origen.",
        "  - La clase de cada página sale de palabras clave: se revisa a mano.",
    ]
    return "\n".join(x.rstrip() for x in L) + "\n"


# ═══════════════════════════════════════════════════════════════════════
#  El Excel (en el PC: con rutas y lo que dicen las celdas)
# ═══════════════════════════════════════════════════════════════════════


@contextlib.contextmanager
def temporales_en(destino: Path):
    """Mientras se arma el Excel, sus temporales van al disco del destino. openpyxl escribe
    cada hoja en un temporal antes de guardar, y con lo del NAS pueden ser varios GB: en el PC
    de cartera, C: tenía 5,7 GB libres (reconocimiento del 16-12-2026)."""
    carpeta = destino / "14_BASE_DE_DATOS" / "TEMPORALES_DEL_EXCEL"
    carpeta.mkdir(parents=True, exist_ok=True)
    antes = tempfile.tempdir
    tempfile.tempdir = str(carpeta)
    try:
        yield carpeta
    finally:
        tempfile.tempdir = antes
        shutil.rmtree(carpeta, ignore_errors=True)


TITULOS_GLOSADAS = [
    "grupo (sin este origen)",
    "factura",
    "con la 8.1",
    "en juego",
    "lo que dijo Comparta en el recurso",
    "lo que hay en este origen",
    "¿nuevo o copia?",
    "qué trae su PDF (preliminar)",
    "dónde está su PDF",
    "otros archivos con su número en el nombre",
    "páginas que la nombran (no listas)",
    "qué dice la primera",
    "dónde la nombran",
    "hojas de cálculo, textos o correos que la traen",
    "qué dicen esos renglones (los 3 primeros)",
    "listas que la nombran",
]


def _fila_de_glosada(f: dict, info: dict[int, dict]) -> list:
    x = f["x"]
    texto = x["texto"]
    excel = sorted(x["excel"], key=lambda e: (e["clase"] != lh.DE_FACTURAS, e["documento"]))
    if f["hay"] == "nada":
        nuevo = ""
    else:
        nuevo = "solo copias de otro origen" if f["solo_copias"] else "hay algo nuevo"
    return [
        gs.NOMBRE.get(f["letra"], f["letra"]) if f["letra"] else "",
        f["factura"],
        "sí" if f["letra"] else "no",
        f["en_juego"],
        f["dijo"],
        dict(LO_QUE_HAY)[f["hay"]],
        nuevo,
        (f["resumen_pdf"] or {}).get("tipos", "") if x["pdf"] else "",
        " || ".join(
            f"{_ruta(info[i])} ({de_donde_es_copia(info[i], info, f['origen'])})" for i in x["pdf"]
        ),
        " || ".join(f"{bp._ruta(h['doc'])} ({h['que']})" for h in x["nombre"]),
        len(texto),
        texto[0]["contexto"] if texto else "",
        " || ".join(
            f"{_ruta(info[p['documento']])}, pág. {p['pagina']} ({p['clase']})" for p in texto[:5]
        ),
        " || ".join(
            f"{_ruta(info[e['documento']])} › {e['hoja']} › renglón {e['renglon']} ›"
            f" {e['columna']} ({e['clase']})"
            for e in excel[:5]
        ),
        " || ".join(e["texto"] for e in excel[:3]),
        len(x["listas"]),
    ]


def exportar(
    carpeta: Path,
    marca: str,
    origen: int,
    resumen: str,
    filas: list[dict],
    sin_la_81: list[dict],
    info: dict[int, dict],
    hojas: dict[int, dict],
    hay_de: dict[str, dict],
    con_81: set[str],
    inv: dict,
) -> Path:
    mem = sqlite3.connect(":memory:")
    orden = {clave: n for n, (clave, _x) in enumerate(LO_QUE_HAY)}

    def ordenadas(fs: list[dict]) -> list[list]:
        return [
            _fila_de_glosada(f, info)
            for f in sorted(fs, key=lambda f: (orden[f["hay"]], -f["en_juego"], f["factura"]))
        ]

    consultas = {
        "Glosadas": rl._hoja(mem, "glosadas", TITULOS_GLOSADAS, ordenadas(filas)),
        "Sin_la_81_con_algo": rl._hoja(
            mem,
            "sin_la_81",
            TITULOS_GLOSADAS,
            ordenadas([f for f in sin_la_81 if f["hay"] != "nada"]),
        ),
    }
    documentos = [
        [
            d["archivo"],
            d["ruta_interna"],
            d["extension"],
            d["tamano"],
            d["paginas"],
            d["paginas_con_texto"],
            d["clase"],
            d["fecha_en_zip"],
            de_donde_es_copia(d, info, origen),
            _ruta(info[d["original"]])
            if d["original"] != d["id"] and d["original"] in info
            else "",
            d["sha256"],
        ]
        for d in sorted(
            (d for d in info.values() if d["origen"] == origen),
            key=lambda d: (d["archivo"], d["ruta_interna"]),
        )
    ]
    consultas["Documentos_del_origen"] = rl._hoja(
        mem,
        "documentos",
        [
            "archivo",
            "ruta adentro del ZIP",
            "tipo",
            "bytes",
            "páginas",
            "páginas con texto digital",
            "clase por el nombre (preliminar)",
            "fecha dentro del ZIP",
            "¿nuevo o copia?",
            "copia de",
            "huella SHA-256",
        ],
        documentos,
    )
    estados = estado_de_las_descargas(inv["descargas"], info, hojas)
    consultas["Descargas_sin_confirmar"] = rl._hoja(
        mem,
        "sin_confirmar",
        [
            "archivo",
            "nombre sin la terminación de la descarga",
            "bytes",
            "qué es por dentro",
            "qué pasó",
            "qué hacer",
        ],
        [
            [
                x["ruta"],
                ""
                if bp._NOMBRE_DE_CHROME.fullmatch(rc._base_del_nombre(x["ruta"]))
                else re.sub(
                    r"\.(crdownload|part|partial|download|tmp)$", "", x["ruta"], flags=re.I
                ),
                x["tamano"],
                *estados[x["archivo_id"]],
            ]
            for x in inv["descargas"]
        ],
    )
    vistas: set[str] = set()
    hojas_filas, celdas, correos = [], [], []
    for i, h in sorted(hojas.items(), key=lambda kv: _ruta(info[kv[0]])):
        clave = info[i]["sha256"] or str(i)
        if clave in vistas:
            continue
        vistas.add(clave)
        if h.get("error"):
            hojas_filas.append(
                [_ruta(info[i]), "", None, f"no se pudo abrir: {h['error']}", "", ""]
            )
        if h.get("correo"):
            c = h["correo"]
            numeros = sorted({e[0] for e in h["hallados"]})
            correos.append(
                [
                    _ruta(info[i]),
                    c.get("fecha", ""),
                    c.get("de", ""),
                    c.get("para", ""),
                    c.get("asunto", ""),
                    " || ".join(c.get("adjuntos") or []),
                    len(numeros),
                    len(set(numeros) & con_81),
                    ", ".join(numeros[:30]),
                ]
            )
        for hoja in h["hojas"]:
            columnas = " || ".join(
                f"{x['titulo'] or x['letra']} ({x['clase']}): {x['distintas']} reclamadas"
                f" en {x['con_factura']} de {x['llenas']} renglones"
                for x in hoja["columnas"].values()
            )
            hojas_filas.append(
                [
                    _ruta(info[i]),
                    hoja["hoja"],
                    hoja["renglones"],
                    " | ".join(t for t in hoja["titulos"] if t)[:2000],
                    columnas,
                    f"{h['de_mas']} celdas más con números de facturas, sin guardar"
                    if h.get("de_mas")
                    else "",
                ]
            )
        columnas_de = {
            (hoja["hoja"], int(c)): x for hoja in h["hojas"] for c, x in hoja["columnas"].items()
        }
        for numero, nombre_hoja, renglon, col, valor, texto in h["hallados"]:
            x = columnas_de.get((nombre_hoja, col), {})
            celdas.append(
                [
                    numero,
                    "sí" if numero in con_81 else "no",
                    _ruta(info[i]),
                    nombre_hoja,
                    renglon,
                    x.get("titulo") or lh.indice_a_letra(col),
                    x.get("clase", lh.OTRA),
                    valor,
                    texto,
                ]
            )
    consultas["Hojas_de_calculo"] = rl._hoja(
        mem,
        "hojas",
        [
            "archivo",
            "hoja",
            "renglones",
            "títulos de las columnas",
            "columnas con facturas",
            "nota",
        ],
        hojas_filas,
    )
    consultas["En_las_hojas"] = rl._hoja(
        mem,
        "en_las_hojas",
        [
            "factura",
            "con la 8.1",
            "archivo",
            "hoja",
            "renglón",
            "columna",
            "clase de columna",
            "lo que dice la celda",
            "lo que dice el renglón",
        ],
        celdas,
    )
    consultas["Correos"] = rl._hoja(
        mem,
        "correos",
        [
            "archivo",
            "fecha",
            "de",
            "para",
            "asunto",
            "adjuntos",
            "facturas reclamadas que nombra",
            "de ellas, con la 8.1",
            "cuáles (hasta 30)",
        ],
        sorted(correos, key=lambda c: (-c[7], -c[6], c[0])),
    )
    paginas = []
    for numero, x in sorted(hay_de.items()):
        for p in x["texto"]:
            paginas.append(
                [
                    numero,
                    "sí" if numero in con_81 else "no",
                    _ruta(info[p["documento"]]),
                    p["pagina"],
                    p["metodo"],
                    p["clase"],
                    "sí" if p["factura_cerca"] else "no",
                    p["contexto"],
                ]
            )
    consultas["En_el_texto"] = rl._hoja(
        mem,
        "en_el_texto",
        [
            "factura",
            "con la 8.1",
            "documento",
            "página",
            "cómo se leyó",
            "clase de la página (preliminar)",
            "«factura» al lado",
            "el texto alrededor",
        ],
        paginas,
    )
    salida = rc.escribir_excel(
        mem, carpeta / f"QUE_TRAE_EL_ORIGEN_{origen}_{marca}", resumen, consultas
    )
    mem.close()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Todo junto
# ═══════════════════════════════════════════════════════════════════════


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Auditoría: lo que trae un origen, mirado aparte de los demás (solo lee)."
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--origen", type=int, help="el número del origen (por defecto, el último que se sumó)"
    )
    ap.add_argument("--facturas", help="el CSV de las facturas reclamadas, si hay más de uno")
    ap.add_argument(
        "--sabana", action="append", default=[], help="una sábana de Comparta (se puede repetir)"
    )
    ap.add_argument(
        "--procesos",
        type=int,
        default=ls.procesos_por_defecto(),
        help=f"cuántas hojas de cálculo a la vez (por defecto {ls.procesos_por_defecto()} aquí)",
    )
    ap.add_argument(
        "--minutos",
        type=float,
        help="leer hojas de cálculo durante tantos minutos y sacar el informe con lo que lleve",
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"Lo que trae un origen de la auditoría (versión {VERSION}). Solo lee.")
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        tablas = rl._tablas(con)
        if "documentos" not in tablas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 2 (PROCESAR_AUDITORIA): sin las huellas no"
                " se sabe qué es copia de qué"
            )
            return 2
        if not {"folios", "folios_hechos"} <= tablas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 5 (LEER_SOPORTES_AUDITORIA): sin ella no"
                " se sabe el grupo de cada glosada"
            )
            return 2
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        origen = a.origen or max(raices, default=0)
        if origen not in raices:
            avance.decir(
                f"[NO SE PUEDE SEGUIR] la base no tiene el origen {origen}. Tiene: "
                + ", ".join(f"{n} ({r})" for n, r in raices.items())
            )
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
        if con_81 is None:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana"
            )
            return 2
        avance.decir(f"  Origen {origen}: {raices[origen]}")
        info = documentos_de_la_etapa2(con)
        docs = rl.documentos_de_los_origenes(con)
        del_origen = [d for d in docs if d["origen"] == origen]
        zips = [z for z in bp.zips_de_los_origenes(con) if z["origen"] == origen]
        inv = inventario(con, origen, info)
        pista = rl.pista_del_origen(con, origen)
        avance.decir(
            f"  {rc._miles(inv['archivos'])} archivos y {rc._miles(inv['documentos'])} documentos"
            " en ese origen."
        )
    except BaseException:
        con.close()
        raise
    con.close()  # la lectura de las hojas puede tardar: la base no se deja abierta
    buscados = frozenset(f["numero"] for f in facturas if len(f["numero"]) >= bp.MIN_CIFRAS)
    try:
        hojas, faltan_hojas = leer_las_hojas(
            raices,
            [d for d in info.values() if d["origen"] == origen],
            buscados,
            nit,
            destino / "14_BASE_DE_DATOS" / LEIDAS,
            max(1, a.procesos),
            a.minutos,
            avance,
        )
    except KeyboardInterrupt:
        avance.decir("\nCortado. Lo ya leído quedó anotado: al volver a correrlo sigue donde iba.")
        return 130
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        avance.decir("  Buscando los números de las facturas en los nombres y en el texto…")
        hay_de = lo_que_hay_de_cada_una(con, facturas, info, del_origen, zips, hojas, origen, nit)
        avance.decir("  El grupo de cada glosada sin este origen…")
        grupos = grupos_sin_el_origen(con, facturas, docs, con_81, nit, origen)
        originales_pdf = sorted({info[i]["original"] for x in hay_de.values() for i in x["pdf"]})
        folios = ls.folios_de(con, originales_pdf) if originales_pdf else {}
        leidos_pdf = ls.documentos_leidos(con, originales_pdf) if originales_pdf else set()
    finally:
        con.close()
    filas, sin_la_81 = [], []
    for f in facturas:
        n = f["numero"]
        x = hay_de.get(n) or _vacio()
        originales: list[int] = []
        for i in x["pdf"]:
            if info[i]["original"] not in originales:
                originales.append(info[i]["original"])
        resumen_pdf = ls.resumen_de_factura(n, originales, folios) if originales else None
        fila = {
            "numero": n,
            "factura": ls._factura(f),
            "letra": grupos.get(n, "") if n in con_81 else "",
            "en_juego": rl.en_juego(f, recurso),
            "dijo": ls._dijo(recurso, n),
            "x": x,
            "resumen_pdf": resumen_pdf,
            "hay": que_hay(x, resumen_pdf, bool(originales) and set(originales) <= leidos_pdf),
            "solo_copias": solo_copias(x, info, origen),
            "origen": origen,
        }
        (filas if n in con_81 else sin_la_81).append(fila)
    resumen = armar_resumen(
        origen, raices[origen], pista, inv, filas, sin_la_81, hojas, faltan_hojas, info, nit
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_ORIGEN_{origen}_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel…")
        carpeta = destino / rl.CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        with temporales_en(destino):
            generados.append(
                exportar(
                    carpeta,
                    marca,
                    origen,
                    resumen,
                    filas,
                    sin_la_81,
                    info,
                    hojas,
                    hay_de,
                    con_81,
                    inv,
                )
            )
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(lh.__file__), lh.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(gs.__file__), gs.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(bp.__file__), bp.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ls.__file__), ls.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control, resumen, generados, etapa=f"Lo que trae el origen {origen} (versión {VERSION})"
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        f"Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_ORIGEN_{origen} (solo"
        " cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
