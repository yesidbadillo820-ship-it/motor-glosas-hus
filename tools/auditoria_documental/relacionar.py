"""Etapa 4, primera parte, de una auditoría documental: qué PDF hay de cada factura.
SOLO LEE los originales y la base.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS. Las reglas
están en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a GC-08. Responde
la primera parte de la pregunta central (GC-07): de cada factura reclamada, ¿hay un
PDF con su número, y en cuál origen? Corre sobre la base del reconocimiento
(`reconocimiento.py`). Si ya corrió la etapa 2 (`procesar.py`), suma de cada PDF
sus páginas, su huella y la fecha que trae dentro del ZIP.

QUÉ HACE:
 1. Toma las facturas reclamadas del CSV de la acreencia: el de los orígenes que
    trae las columnas NumeroFactura y ValorReclamado. Si hay varias copias iguales,
    usa una. Si hay listas distintas, se detiene y pide `--facturas`.
 2. Si en los orígenes están las sábanas de calificación de Comparta (las de la
    acreencia, D07, y del recurso, R07), toma de cada factura los pagos, las
    glosas, lo aceptado, los códigos de glosa y lo que Comparta dijo en el recurso.
 3. Busca en los orígenes, dentro de los ZIP y de los ZIP de adentro, los PDF que
    se llaman como pidió la liquidación: D07_<NIT>_[<prefijo>_]<número>[_<parte>].pdf,
    también con «.pdf.pdf». Solo cuentan los que llevan el NIT de la lista de
    facturas.
 4. Cuando un ZIP trae una sola factura, los demás archivos de ese ZIP se le anotan
    a ella como «acompañantes»: por ejemplo, los listados de radicación del recurso.
    El archivo de facturación de la Clínica (versión 2026-12-10) trae otra forma de
    nombre, «139632.pdf» o «CGU183478.pdf». Esos PDF no se cuentan aquí como el PDF de
    la factura. Los usan, aparte, la lectura (`leer_soportes.py --demas`) y el informe de
    las glosadas (`glosadas_soportes.py`), con `pdfs_con_solo_el_numero`.
 5. Entrega:
    - `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/RELACION_FACTURA_SOPORTE_<fecha>.xlsx`;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

LO QUE NO HACE. No abre los PDF ni dice qué traen. Que una factura tenga un PDF con
su número no prueba que estén los soportes del Anexo Técnico 5, ni que se hayan
enviado con la acreencia. Eso lo dicen el origen (la descarga de la acreencia, la del
recurso o el expediente), la fecha de adentro del ZIP y el contenido. Y que no
aparezca no prueba que no se envió: puede estar con otro nombre (GC-06).

LOS ORIGINALES NO SE TOCAN (GC-02). Se abren solo para leer. La base se abre en modo
de solo consulta, así que esto puede correr mientras la etapa 2 sigue trabajando.

PRIVACIDAD (GC-03). En pantalla y en el resumen para el chat solo salen cifras y
meses. Los nombres y las rutas se quedan en el Excel, en el PC.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import io
import re
import sqlite3
import sys
import unicodedata
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)

# El lector de pesos compartido (ver `tools/_dinero.py`).
if str(AQUI.parent) not in sys.path:
    sys.path.insert(0, str(AQUI.parent))
from _dinero import a_entero  # noqa: E402

VERSION = "2026-12-10"
CARPETA_SALIDA = "08_CRUCE_DEMANDA_FACTURAS_SOPORTES"

# D07_804006936_139632.pdf · D07_804006936_CGU_183132_1.pdf · D07_804006936_166136.pdf.pdf
_NOMBRE_DE_FACTURA = re.compile(
    r"^(?P<deuda>[A-Za-z]\d{2})_(?P<nit>\d{6,12})_(?:(?P<prefijo>[A-Za-z]{1,6})_)?"
    r"(?P<numero>\d{3,12})(?:_(?P<parte>\d{1,3}))?(?P<extension>(?:\.pdf)+)$",
    re.IGNORECASE,
)

# Lo que Comparta escribió en la sábana del recurso, factura por factura. Se busca
# sin tildes y en mayúsculas.
_LO_QUE_DIJO_EN_EL_RECURSO = (
    ("SI BIEN EL ACREEDOR PRESENTO RECURSO", "no se aportó nada para esta factura"),
    ("LISTADOS DE RADICACION", "listados de radicación, no los soportes del Anexo 5"),
    ("NO SE EMITE NINGUN PRONUNCIAMIENTO", "sin glosa técnica"),
)


# ═══════════════════════════════════════════════════════════════════════
#  Nombres, números y plata
# ═══════════════════════════════════════════════════════════════════════


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def _clave(texto) -> str:
    """«Valor Título» → «valortitulo»: para reconocer columnas y rótulos."""
    return re.sub(r"[^a-z0-9]", "", _sin_tildes(str(texto or "")).lower())


def _numero(texto) -> str | None:
    """El número de una factura, sin ceros a la izquierda: «CGU-183132» → «183132»."""
    trozos = re.findall(r"\d+", str(texto or ""))
    return str(int(trozos[-1])) if trozos else None


def _plata(valor) -> int | None:
    """Pesos enteros, con el lector de pesos de todo `tools/` (`_dinero.py`): aquí no
    se escribe otro. Lo único propio es que una celda vacía queda vacía (None) y no
    en cero."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    return a_entero(valor)


def factura_del_nombre(nombre: str) -> dict | None:
    """Lo que dice el nombre de un PDF de factura, o None si no tiene esa forma."""
    m = _NOMBRE_DE_FACTURA.match(rc._base_del_nombre(nombre).strip())
    if not m:
        return None
    return {
        "deuda": m["deuda"].upper(),
        "nit": m["nit"],
        "prefijo": (m["prefijo"] or "").upper(),
        "numero": str(int(m["numero"])),
        "parte": int(m["parte"]) if m["parte"] else None,
        "doble_extension": m["extension"].lower().count(".pdf") > 1,
    }


# El archivo de facturación de la Clínica (el ZIP «CONSOLIDADO FACTURACION», que Yesid sumó
# el 09-12-2026 como origen 4): un PDF por factura, con solo su número por nombre,
# «139632.pdf» o, las de 2021, «CGU183478.pdf». No tiene la forma de la acreencia
# (D07_<NIT>_número.pdf), y no es el PDF de la factura para los grupos: estar en el archivo
# de la Clínica no prueba que se haya enviado con la acreencia (GC-07).
_NOMBRE_CON_SOLO_EL_NUMERO = re.compile(
    r"^(?:(?P<prefijo>[A-Za-z]{1,4})[-_ ]?)?(?P<numero>\d{6})(?:[_-](?P<parte>\d{1,3}))?"
    r"(?:\.pdf)+$",
    re.IGNORECASE,
)


def factura_con_solo_el_numero(nombre: str) -> str | None:
    """El número de la factura de un PDF que solo lleva ese número por nombre («139632.pdf»,
    «CGU183478.pdf», «CGU-183478_2.pdf»), sin ceros a la izquierda. None si el nombre tiene
    la forma de la acreencia (D07_<NIT>_número.pdf, la de `factura_del_nombre`) o cualquier
    otra: la forma de la acreencia no cabe en la expresión, que solo deja letras delante."""
    m = _NOMBRE_CON_SOLO_EL_NUMERO.match(rc._base_del_nombre(nombre).strip())
    return str(int(m["numero"])) if m else None


def pdfs_con_solo_el_numero(
    docs: list[dict], numeros: set[str], fuera_de: set[int] | frozenset[int] = frozenset()
) -> dict[str, list[dict]]:
    """De cada factura de `numeros`, los PDF con contenido que solo llevan su número por
    nombre, en los orígenes que no están en `fuera_de` (la descarga de la acreencia)."""
    salida: dict[str, list[dict]] = defaultdict(list)
    for d in docs:
        if d["extension"] != "pdf" or not d.get("tamano") or d["origen"] in fuera_de:
            continue
        numero = factura_con_solo_el_numero(d["nombre"])
        if numero and numero in numeros:
            salida[numero].append(d)
    return dict(salida)


def _fecha_iso(texto: str) -> str | None:
    """«1/01/2019» → «2019-01-01». Si no se entiende, None."""
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(texto or ""))
    if not m:
        return None
    try:
        return dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
    except ValueError:
        return None


# ═══════════════════════════════════════════════════════════════════════
#  La lista de facturas reclamadas
# ═══════════════════════════════════════════════════════════════════════


def leer_facturas_reclamadas(datos: bytes) -> tuple[list[dict], list[str]]:
    """Las facturas del CSV de la acreencia y lo que no cuadra en él. Si no es esa
    lista (le faltan NumeroFactura o ValorReclamado), devuelve una lista vacía."""
    texto = None
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            texto = datos.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, no se toma como la lista de facturas
    if not texto:
        return [], []
    primera = texto.splitlines()[0] if texto.splitlines() else ""
    separador = ";" if primera.count(";") >= primera.count(",") else ","
    lector = csv.DictReader(io.StringIO(texto), delimiter=separador)
    columnas = {_clave(c): c for c in (lector.fieldnames or [])}
    if "numerofactura" not in columnas or "valorreclamado" not in columnas:
        return [], []

    def dato(fila, clave):
        c = columnas.get(clave)
        return (fila.get(c) or "").strip() if c else ""

    facturas, alertas, vistas = [], [], Counter()
    for n, fila in enumerate(lector, 2):
        numero = _numero(dato(fila, "numerofactura"))
        if not numero:
            alertas.append(f"renglón {n}: sin número de factura")
            continue
        vistas[numero] += 1
        fecha = dato(fila, "fechafactura")
        facturas.append(
            {
                "renglon": n,
                "numero": numero,
                "prefijo": dato(fila, "prefijonumerofactura").upper(),
                "tal_cual": dato(fila, "numerofactura"),
                "fecha": fecha,
                "fecha_iso": _fecha_iso(fecha),
                "valor": _plata(dato(fila, "valorfactura")),
                "reclamado": _plata(dato(fila, "valorreclamado")),
                "nit": re.sub(r"\D", "", dato(fila, "numeroidentificacion")),
                "deuda": dato(fila, "tiporeclamacion").upper(),
            }
        )
    repetidas = [k for k, v in vistas.items() if v > 1]
    if repetidas:
        alertas.append(f"{len(repetidas)} números de factura aparecen más de una vez")
    return facturas, alertas


# ═══════════════════════════════════════════════════════════════════════
#  Las sábanas de calificación de Comparta
# ═══════════════════════════════════════════════════════════════════════


def lo_que_dijo_en_el_recurso(observacion: str) -> str:
    texto = _sin_tildes(observacion or "").upper()
    if not texto.strip():
        return ""
    for frase, etiqueta in _LO_QUE_DIJO_EN_EL_RECURSO:
        if frase in texto:
            return etiqueta
    return "otro (leer la observación de la sábana)"


def leer_sabana(fuente: str | bytes) -> dict | None:
    """Una sábana de calificación: {acreencia, facturas: {número: …}, pie, alertas}.
    `fuente` es la ruta del Excel o su contenido, si viene de adentro de un ZIP. Las
    columnas se reconocen por su título, no por su posición. None si el archivo no es
    una sábana."""
    from openpyxl import load_workbook

    with warnings.catch_warnings():
        # Las sábanas de Comparta no traen estilo por defecto, y openpyxl lo avisa en
        # pantalla. No cambia nada de lo que se lee.
        warnings.simplefilter("ignore", UserWarning)
        wb = load_workbook(
            io.BytesIO(fuente) if isinstance(fuente, bytes) else fuente,
            read_only=True,
            data_only=True,
        )
    try:
        filas = [tuple(f) for f in wb.worksheets[0].iter_rows(values_only=True)]
    finally:
        wb.close()
    acreencia, titulos_en = None, None
    for i, fila in enumerate(filas[:60]):
        celdas = [c for c in fila if c not in (None, "")]
        claves = [_clave(c) for c in celdas]
        if "acreencia" in claves and acreencia is None:
            j = claves.index("acreencia")
            if j + 1 < len(celdas):
                acreencia = str(celdas[j + 1]).strip()
        if "item" in claves and "concepto" in claves:
            titulos_en = i
            break
    if titulos_en is None:
        return None
    columnas = {_clave(c): j for j, c in enumerate(filas[titulos_en]) if c not in (None, "")}
    debajo = (
        {_clave(c): j for j, c in enumerate(filas[titulos_en + 1]) if c not in (None, "")}
        if titulos_en + 1 < len(filas)
        else {}
    )

    def celda(fila, clave, de=columnas):
        j = de.get(clave)
        return fila[j] if j is not None and j < len(fila) else None

    facturas: dict[str, dict] = {}
    pie: dict[str, int | str] = {}
    alertas: list[str] = []
    actual = None
    for fila in filas[titulos_en + 2 :]:
        primera = fila[0] if fila else None
        if isinstance(primera, str) and primera.strip().endswith(":"):
            valor = next((c for c in fila[1:] if c not in (None, "")), None)
            plata = _plata(valor)
            pie[primera.strip(" :")] = plata if plata is not None else str(valor or "")
            actual = None
            continue
        item = celda(fila, "item")
        concepto = celda(fila, "concepto")
        if isinstance(item, (int, float)) and concepto not in (None, ""):
            numero = _numero(concepto)
            actual = {
                "item": int(item),
                "concepto": str(concepto).strip(),
                "titulo": _plata(celda(fila, "valortitulo")),
                "reclamado": _plata(celda(fila, "valorreclamado")),
                "pagos": _plata(celda(fila, "valorpagos")),
                "glosas": _plata(celda(fila, "valorglosas")),
                "aceptado": _plata(celda(fila, "valoraceptado")),
                "codigos": str(celda(fila, "codigoglosas") or "").strip(),
                "observacion": str(celda(fila, "observacion") or ""),
                "descuentos": 0,
            }
            if numero in facturas:
                alertas.append(f"la factura {numero} sale dos veces")
            facturas[numero] = actual
        if actual is not None and celda(fila, "tipo", debajo) not in (None, ""):
            actual["descuentos"] += 1
    return {"acreencia": acreencia, "facturas": facturas, "pie": pie, "alertas": alertas}


# ═══════════════════════════════════════════════════════════════════════
#  La base y lo que hay en los orígenes
# ═══════════════════════════════════════════════════════════════════════


def abrir_para_consultar(destino: Path) -> sqlite3.Connection | str:
    """La base del reconocimiento, en modo de solo consulta: no escribe nada."""
    ruta = destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE
    if not ruta.exists():
        return (
            f"no está la base del reconocimiento ({ruta}). Primero se corre"
            " RECONOCIMIENTO_AUDITORIA con los orígenes"
        )
    con = sqlite3.connect(str(ruta), timeout=60)
    con.execute("PRAGMA query_only = ON")
    tablas = {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"origenes", "archivos", "zip_miembros"} <= tablas:
        con.close()
        return "la base no tiene las tablas del reconocimiento"
    return con


def _tablas(con: sqlite3.Connection) -> set[str]:
    return {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def documentos_de_los_origenes(con: sqlite3.Connection) -> list[dict]:
    """Cada archivo suelto y cada archivo de adentro de un ZIP (y de un ZIP de
    adentro), con lo que sepa la etapa 2 si ya pasó."""
    tablas = _tablas(con)
    filas = con.execute(
        "SELECT a.id, a.origen, a.ruta_relativa, '', a.nombre, a.extension, a.tamano, 0 "
        "FROM archivos a WHERE COALESCE(a.tipo, '') <> 'ZIP' "
        "UNION ALL SELECT m.archivo_id, a.origen, a.ruta_relativa, m.nombre_interno, "
        "m.nombre_interno, m.extension, m.tamano, 1 FROM zip_miembros m "
        "JOIN archivos a ON a.id = m.archivo_id"
    ).fetchall()
    if "zip_en_zip_miembros" in tablas:
        filas += con.execute(
            "SELECT e.archivo_id, a.origen, a.ruta_relativa, e.zip_interno || '!/' || e.nombre_interno, "
            "e.nombre_interno, e.extension, e.tamano, 2 FROM zip_en_zip_miembros e "
            "JOIN archivos a ON a.id = e.archivo_id"
        ).fetchall()
    etapa2 = {}
    if "documentos" in tablas:
        for fila in con.execute(
            "SELECT archivo_id, ruta_interna, sha256, paginas, paginas_con_texto, igual_a, "
            "fecha_en_zip, error, protegido FROM documentos"
        ):
            etapa2[(fila[0], fila[1])] = fila[2:]
    docs = []
    for archivo_id, origen, zip_rel, interno, nombre, ext, tamano, nivel in filas:
        d = {
            "archivo_id": archivo_id,
            "origen": origen,
            "archivo": zip_rel,
            "ruta_interna": interno,
            "nombre": rc._base_del_nombre(nombre or ""),
            "extension": (ext or "").lower(),
            "tamano": tamano or 0,
            "nivel": nivel,
            "contenedor": None,
        }
        if nivel == 1:
            d["contenedor"] = (archivo_id, "")
        elif nivel == 2:
            d["contenedor"] = (archivo_id, interno.split("!/", 1)[0])
        e2 = etapa2.get((archivo_id, interno))
        if e2:
            d.update(
                sha256=e2[0],
                paginas=e2[1],
                paginas_con_texto=e2[2],
                igual_a=e2[3],
                fecha_en_zip=e2[4],
                error=e2[5],
                protegido=e2[6],
            )
        docs.append(d)
    return docs


def cobertura_de_la_etapa2(con: sqlite3.Connection) -> tuple[int, int] | None:
    """(archivos procesados por la etapa 2, archivos en total), o None si no corrió."""
    if "archivos_procesados" not in _tablas(con):
        return None
    hechos = con.execute("SELECT COUNT(*) FROM archivos_procesados").fetchone()[0]
    total = con.execute("SELECT COUNT(*) FROM archivos").fetchone()[0]
    return hechos, total


def pista_del_origen(con: sqlite3.Connection, origen: int) -> str:
    """Qué parece ser un origen, por los formularios de Comparta que trae."""
    nombres = [
        n.upper()
        for (n,) in con.execute("SELECT nombre FROM archivos WHERE origen=?", (origen,))
        if n
    ]
    pistas = []
    if any(n.startswith("FUPD") for n in nombres):
        pistas.append("trae el FUPD: la acreencia")
    if any(n.startswith("FUPRR") for n in nombres):
        pistas.append("trae el FUPRR: el recurso")
    if any(n.startswith("LISTADO_") and n.endswith(".XLSX") for n in nombres):
        pistas.append("trae el índice de SAMAI: el expediente judicial")
    return "; ".join(pistas) or "sin pista"


def _leer(raices: dict[int, Path], origen: int, rel: str) -> bytes:
    with open(rc.ruta_para_abrir(raices[origen], rel), "rb") as f:  # solo lectura
        return f.read()


def buscar_lista_de_facturas(
    con: sqlite3.Connection, raices: dict[int, Path], explicita: Path | None
) -> tuple[list[dict], list[str], str] | str:
    """(facturas, alertas, de dónde salió) o por qué no se puede seguir."""
    if explicita is not None:
        if not explicita.is_file():
            return f"no se encuentra la lista de facturas {explicita}"
        facturas, alertas = leer_facturas_reclamadas(explicita.read_bytes())
        if not facturas:
            return f"{explicita} no trae las columnas NumeroFactura y ValorReclamado"
        return facturas, alertas, str(explicita)
    grupos: dict[str, list[str]] = defaultdict(list)
    leidas: dict[str, tuple[list[dict], list[str]]] = {}
    # Un CSV que no se deja leer se dice (28-11-2026): antes se saltaba callado, y
    # si era la lista, la respuesta era «no se encontró» con la lista ahí.
    no_leidos: list[str] = []
    for origen, rel in con.execute(
        "SELECT origen, ruta_relativa FROM archivos WHERE lower(extension) = 'csv' "
        "ORDER BY origen, ruta_relativa"
    ):
        try:
            datos = _leer(raices, origen, rel)
        except OSError as e:
            no_leidos.append(f"origen {origen}: {rel} ({type(e).__name__})")
            continue
        facturas, alertas = leer_facturas_reclamadas(datos)
        if not facturas:
            continue
        huella = hashlib.sha256(datos).hexdigest()
        grupos[huella].append(f"origen {origen}: {rel}")
        leidas[huella] = (facturas, alertas)
    ojo = (
        f". Ojo: {len(no_leidos)} CSV no se dejaron leer ({'; '.join(no_leidos[:3])})"
        if no_leidos
        else ""
    )
    if not grupos:
        return (
            "no se encontró en los orígenes un CSV con las columnas NumeroFactura y"
            " ValorReclamado. Se le puede dar con --facturas" + ojo
        )
    if len(grupos) > 1:
        lista = "; ".join(" = ".join(v) for v in grupos.values())
        return (
            f"hay {len(grupos)} listas de facturas distintas ({lista}). Diga cuál usar"
            " con --facturas" + ojo
        )
    ((huella, donde),) = grupos.items()
    facturas, alertas = leidas[huella]
    alertas = alertas + [
        f"no se dejó leer el CSV {x}: si era otra lista de facturas, no se tuvo en cuenta"
        for x in no_leidos
    ]
    copias = f" (y {len(donde) - 1} copia(s) idéntica(s))" if len(donde) > 1 else ""
    return facturas, alertas, donde[0] + copias


def buscar_sabanas(
    con: sqlite3.Connection, raices: dict[int, Path], explicitas: list[Path]
) -> tuple[dict | None, dict | None, list[str]]:
    """(sábana de la acreencia, sábana del recurso, alertas). La del recurso es la de
    una acreencia que empieza con R (R07-…)."""
    if importlib.util.find_spec("openpyxl") is None:
        return None, None, ["falta openpyxl: no se leyeron las sábanas"]
    # (cómo leerla, de dónde es). Las sueltas se leen por su ruta; las de adentro de
    # un ZIP, en memoria, sin sacarlas al disco.
    candidatas: list[tuple] = [(("ruta", str(p)), str(p)) for p in explicitas]
    if not explicitas:
        for origen, rel, nombre in con.execute(
            "SELECT origen, ruta_relativa, nombre FROM archivos "
            "WHERE lower(extension) IN ('xlsx', 'xlsm') ORDER BY origen, ruta_relativa"
        ):
            if "sabana" in _clave(nombre):
                candidatas.append(
                    (("ruta", rc.ruta_para_abrir(raices[origen], rel)), f"origen {origen}: {rel}")
                )
        # La del recurso llega dentro de un ZIP, con la notificación. Si el mismo ZIP
        # está repetido, se lee una sola vez (mismo nombre y mismo tamaño).
        vistas: set = set()
        for origen, rel, interno, tamano in con.execute(
            "SELECT a.origen, a.ruta_relativa, m.nombre_interno, m.tamano FROM zip_miembros m "
            "JOIN archivos a ON a.id = m.archivo_id WHERE lower(m.extension) IN ('xlsx', 'xlsm') "
            "ORDER BY a.origen, a.ruta_relativa, m.nombre_interno"
        ):
            base = rc._base_del_nombre(interno)
            if "sabana" not in _clave(base) or (base.lower(), tamano) in vistas:
                continue
            if (tamano or 0) > rc.TOPE_EN_MEMORIA:
                continue
            vistas.add((base.lower(), tamano))
            candidatas.append(
                (
                    ("zip", rc.ruta_para_abrir(raices[origen], rel), interno),
                    f"origen {origen}: {rel} → {interno}",
                )
            )
    inicial = recurso = None
    alertas = []
    for como, donde in candidatas:
        try:
            if como[0] == "zip":
                with zipfile.ZipFile(como[1]) as zf:  # solo lectura, en memoria
                    s = leer_sabana(zf.read(como[2]))
            else:
                s = leer_sabana(como[1])
        except Exception as e:  # noqa: BLE001 — un Excel dañado no detiene el cruce
            alertas.append(f"no se pudo leer la sábana de {donde}: {type(e).__name__}")
            continue
        if not s:
            continue
        s["donde"] = donde
        es_recurso = (s["acreencia"] or "").upper().startswith("R")
        previa = recurso if es_recurso else inicial
        if previa is not None:
            if previa["facturas"] != s["facturas"]:
                alertas.append(
                    f"hay dos sábanas distintas {'del recurso' if es_recurso else 'de la acreencia'};"
                    f" se usó la de {previa['donde']}"
                )
            continue
        if es_recurso:
            recurso = s
        else:
            inicial = s
    return inicial, recurso, alertas


# ═══════════════════════════════════════════════════════════════════════
#  El cruce
# ═══════════════════════════════════════════════════════════════════════


def relacionar(facturas: list[dict], docs: list[dict], nit: str) -> dict:
    """Por cada factura, los PDF con su número en cada origen y sus acompañantes."""
    reclamadas = {f["numero"]: f for f in facturas}
    pdf_de: dict[str, list[dict]] = defaultdict(list)
    sin_reclamar, con_el_nit_sin_forma = [], []
    otro_nit = Counter()
    numeros_en: dict[tuple, set] = defaultdict(set)
    for d in docs:
        if d["extension"] != "pdf":
            continue
        dato = factura_del_nombre(d["nombre"])
        if dato is None:
            if nit and nit in d["nombre"]:
                con_el_nit_sin_forma.append(d)
            continue
        if nit and dato["nit"] != nit:
            otro_nit[d["origen"]] += 1
            continue
        d["factura"] = dato
        if dato["numero"] in reclamadas:
            pdf_de[dato["numero"]].append(d)
        else:
            sin_reclamar.append(d)
        if d["contenedor"] is not None:
            numeros_en[d["contenedor"]].add(dato["numero"])
    acompanantes: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for d in docs:
        c = d["contenedor"]
        if c is None or "factura" in d or len(numeros_en.get(c, ())) != 1:
            continue
        (numero,) = numeros_en[c]
        if numero in reclamadas:
            acompanantes[(numero, d["origen"])].append(d)
    # Cada ZIP (o ZIP de adentro), según cuántas facturas trae por el nombre.
    origen_de: dict[tuple, int] = {}
    archivos_en: Counter = Counter()
    for d in docs:
        if d["contenedor"] is not None:
            origen_de[d["contenedor"]] = d["origen"]
            archivos_en[d["contenedor"]] += 1
    contenedores: dict[int, Counter] = defaultdict(Counter)
    for c, o in origen_de.items():
        n = len(numeros_en.get(c, ()))
        clave = "sin factura" if n == 0 else "con una factura" if n == 1 else "con varias facturas"
        contenedores[o][clave] += 1
        if n == 0:
            contenedores[o]["archivos de los ZIP sin factura"] += archivos_en[c]
    # Los PDF de factura vacíos (0 bytes): tienen el nombre, pero nada adentro.
    vacios: dict[int, list[dict]] = defaultdict(list)
    for v in pdf_de.values():
        for d in v:
            if not d["tamano"]:
                vacios[d["origen"]].append(d)
    # El mismo contenido (la misma huella) bajo números de factura distintos. Solo
    # se puede saber con la etapa 2, que saca las huellas. Los vacíos no cuentan:
    # todos tienen la misma huella sin ser el mismo PDF.
    numeros_por_huella: dict[str, set] = defaultdict(set)
    docs_por_huella: dict[str, list[dict]] = defaultdict(list)
    for d in [x for v in pdf_de.values() for x in v] + sin_reclamar:
        if d.get("sha256") and d["tamano"]:
            numeros_por_huella[d["sha256"]].add(d["factura"]["numero"])
            docs_por_huella[d["sha256"]].append(d)
    compartido: dict[str, set] = {}
    for numero, v in pdf_de.items():
        otros: set = set()
        for d in v:
            otros |= numeros_por_huella.get(d.get("sha256") or "", set())
        otros.discard(numero)
        if otros:
            compartido[numero] = otros
    detalle_compartido = sorted(
        (
            {
                "numeros": len(numeros),
                "reclamadas": len(numeros & reclamadas.keys()),
                "tamano": docs_por_huella[h][0]["tamano"],
                "paginas": docs_por_huella[h][0].get("paginas"),
                "origenes": sorted({d["origen"] for d in docs_por_huella[h]}),
            }
            for h, numeros in numeros_por_huella.items()
            if len(numeros) > 1
        ),
        key=lambda x: -x["numeros"],
    )
    # Los PDF de factura, según la carpeta de adentro del ZIP donde vienen.
    carpetas: dict[int, dict[str, dict]] = defaultdict(dict)
    for d in [x for v in pdf_de.values() for x in v] + sin_reclamar:
        c = carpetas[d["origen"]].setdefault(
            carpeta_de_adentro(d), {"pdf": 0, "facturas": set(), "huellas": set()}
        )
        c["pdf"] += 1
        if d["factura"]["numero"] in reclamadas:
            c["facturas"].add(d["factura"]["numero"])
        if d.get("sha256"):
            c["huellas"].add(d["sha256"])
    return {
        "pdf_de": pdf_de,
        "acompanantes": acompanantes,
        "sin_reclamar": sin_reclamar,
        "con_el_nit_sin_forma": con_el_nit_sin_forma,
        "otro_nit": otro_nit,
        "contenedores": contenedores,
        "compartido": compartido,
        "huellas_compartidas": sum(1 for v in numeros_por_huella.values() if len(v) > 1),
        "detalle_compartido": detalle_compartido,
        "carpetas": carpetas,
        "vacios": vacios,
        "nit": nit,
    }


def tabla_de_cifras(
    primera: str, titulos: list[str], filas: list[tuple[str, list[int]]]
) -> list[str]:
    """Una tabla de cifras con cada columna del ancho justo: el título o la cifra más
    larga, y dos espacios de separación. Con anchos fijos, la tabla por año (siete
    columnas) no cabía en la pantalla del PC, de unas 100 columnas, y se partía (19-11)."""
    textos = [(nombre, [rc._miles(n) for n in cifras]) for nombre, cifras in filas]
    ancho = max([len(primera)] + [len(nombre) for nombre, _c in textos]) + 2
    anchos = [
        max([len(t)] + [len(cifras[i]) for _n, cifras in textos]) + 2 for i, t in enumerate(titulos)
    ]
    L = ["  " + f"{primera:<{ancho}}" + "".join(f"{t:>{a}}" for t, a in zip(titulos, anchos))]
    for nombre, cifras in textos:
        L.append("  " + f"{nombre:<{ancho}}" + "".join(f"{c:>{a}}" for c, a in zip(cifras, anchos)))
    return L


def con_contenido(docs: list[dict]) -> list[dict]:
    """Los PDF que traen algo adentro: un PDF vacío (0 bytes) no cuenta como PDF de la
    factura."""
    return [d for d in docs if d["tamano"]]


def carpeta_de_adentro(d: dict) -> str | None:
    """La carpeta de adentro del ZIP donde viene un documento («» si va en la raíz del
    ZIP). None si el documento va suelto, fuera de los ZIP."""
    if d["contenedor"] is None:
        return None
    ruta = d["ruta_interna"].split("!/", 1)[-1].replace("\\", "/")
    return ruta.rsplit("/", 1)[0] if "/" in ruta else ""


# Las palabras de una carpeta que se pueden mostrar en el chat. Cualquier otra puede
# ser el nombre de un paciente y sale enmascarada (GC-03).
_PALABRAS_SEGURAS = frozenset(
    "DOCUMENTOS DOCUMENTO SOPORTE SOPORTES DE DEL LA LAS LOS EL Y ACREENCIA ACREENCIAS "
    "FACTURAS FACTURA CON SIN ANEXOS ANEXO LEGALES LEGAL RADICACION CUENTAS CUENTA "
    "RECURSO REPOSICION CARPETA D07 CGU".split()
)


def carpeta_para_el_chat(carpeta: str | None, nit: str = "") -> str:
    """La carpeta, con las palabras seguras a la vista y las demás enmascaradas: un año
    (cuatro cifras o menos) y el NIT se ven; un número más largo, no, porque puede ser
    una cédula. «FACTURAS 2021 SIN ANEXOS» queda igual; «JUAN PEREZ» queda «AAAA AAAAA»."""
    if carpeta is None:
        return "(sueltos, fuera de los ZIP)"
    if carpeta == "":
        return "(en la raíz del ZIP)"
    salida = []
    for trozo in re.split(r"([/\\\s_.\-]+)", carpeta):
        limpio = _sin_tildes(trozo).upper()
        if (
            not trozo
            or re.fullmatch(r"[/\\\s_.\-]+", trozo)
            or (trozo.isdigit() and (len(trozo) <= 4 or trozo == nit))
            or limpio in _PALABRAS_SEGURAS
        ):
            salida.append(trozo)
        else:
            salida.append(rc._enmascarar(trozo))
    return "".join(salida)


def _distintos(docs: list[dict]) -> int | None:
    """Cuántos contenidos distintos hay entre esos documentos, por la huella. None si
    ninguno tiene huella todavía (la etapa 2 no pasó por ellos)."""
    huellas = {d["sha256"] for d in docs if d.get("sha256")}
    return len(huellas) if huellas else None


def _paginas(docs: list[dict]) -> int | None:
    """Las páginas de esos documentos, contando una vez cada documento distinto. None
    si la etapa 2 no pasó por ninguno."""
    vistos, total, alguno = set(), 0, False
    for d in docs:
        if d.get("paginas") is None:
            continue
        alguno = True
        llave = d.get("sha256") or (d["archivo_id"], d["ruta_interna"])
        if llave in vistos:
            continue
        vistos.add(llave)
        total += d["paginas"] or 0
    return total if alguno else None


def fila_de_factura(
    f: dict, rel: dict, origenes: list[int], inicial: dict | None, recurso: dict | None
) -> tuple[list, list[str]]:
    """Una fila de la hoja Facturas y sus títulos."""
    titulos = [
        "renglón del CSV",
        "factura",
        "fecha de la factura",
        "valor de la factura",
        "valor reclamado",
    ]
    fila = [
        f["renglon"],
        f"{f['prefijo']}-{f['tal_cual']}" if f["prefijo"] else f["tal_cual"],
        f["fecha"],
        f["valor"],
        f["reclamado"],
    ]
    if inicial is not None:
        s = inicial["facturas"].get(f["numero"]) or {}
        saldo = (
            (s["titulo"] - s["pagos"])
            if s.get("titulo") is not None and s.get("pagos") is not None
            else None
        )
        titulos += ["acreencia: pagos y retenciones", "acreencia: saldo (título − pagos)"]
        fila += [s.get("pagos"), saldo]
    if recurso is not None:
        s = recurso["facturas"].get(f["numero"]) or {}
        titulos += [
            "recurso: pagos y retenciones",
            "recurso: glosas",
            "recurso: aceptado",
            "recurso: códigos de glosa",
            "recurso: lo que dijo Comparta",
        ]
        fila += [
            s.get("pagos"),
            s.get("glosas"),
            s.get("aceptado"),
            s.get("codigos", ""),
            lo_que_dijo_en_el_recurso(s.get("observacion", "")),
        ]
    alguno = False
    for o in origenes:
        pdfs = [d for d in rel["pdf_de"].get(f["numero"], []) if d["origen"] == o]
        alguno = alguno or bool(con_contenido(pdfs))
        acomp = rel["acompanantes"].get((f["numero"], o), [])
        fechas = sorted(d["fecha_en_zip"] for d in pdfs if d.get("fecha_en_zip"))
        primero = pdfs[0] if pdfs else None
        titulos += [
            f"origen {o}: PDF con su número",
            f"origen {o}: distintos por la huella",
            f"origen {o}: bytes",
            f"origen {o}: páginas",
            f"origen {o}: fecha en el ZIP (primera)",
            f"origen {o}: fecha en el ZIP (última)",
            f"origen {o}: acompañantes en el mismo ZIP",
            f"origen {o}: páginas de los acompañantes",
            f"origen {o}: prefijo distinto al del CSV",
            f"origen {o}: dónde está (el primero)",
        ]
        fila += [
            len(pdfs),
            _distintos(pdfs),
            sum(d["tamano"] for d in pdfs),
            _paginas(pdfs),
            fechas[0] if fechas else "",
            fechas[-1] if fechas else "",
            len(acomp),
            _paginas(acomp),
            "sí" if any(d["factura"]["prefijo"] != f["prefijo"] for d in pdfs) else "",
            (
                f"{primero['archivo']} → {primero['ruta_interna']}"
                if primero and primero["ruta_interna"]
                else (primero["archivo"] if primero else "")
            ),
        ]
    otros = sorted(rel["compartido"].get(f["numero"], ()), key=int)
    titulos.append("PDF idéntico al de otra factura")
    fila.append(
        ""
        if not otros
        else "sí: " + ", ".join(otros[:5]) + (f" y {len(otros) - 5} más" if len(otros) > 5 else "")
    )
    vacios = sum(1 for d in rel["pdf_de"].get(f["numero"], []) if not d["tamano"])
    titulos.append("PDF vacíos (0 bytes)")
    fila.append(vacios or None)
    titulos.append("estado")
    if alguno:
        estado = "RELACIONADO por el nombre: falta revisar qué trae el PDF"
    elif vacios:
        estado = "PENDIENTE: el PDF con su número está vacío (0 bytes)"
    else:
        estado = "PENDIENTE: no hay PDF con su número en ningún origen (puede tener otro nombre)"
    fila.append(estado)
    return fila, titulos


# ═══════════════════════════════════════════════════════════════════════
#  El resumen para el chat (solo cifras)
# ═══════════════════════════════════════════════════════════════════════


def sabana_con_codigos(recurso: dict | None, inicial: dict | None) -> dict | None:
    """La sábana que trae los códigos de glosa: la del recurso, si los trae."""
    for s in (recurso, inicial):
        if s and any(x.get("codigos") for x in s["facturas"].values()):
            return s
    return None


def con_la_81(facturas: list[dict], recurso: dict | None, inicial: dict | None) -> set[str] | None:
    """Los números de las facturas con la glosa 8.1, o None si ninguna sábana trae
    códigos de glosa."""
    s = sabana_con_codigos(recurso, inicial)
    if s is None:
        return None
    return {
        f["numero"]
        for f in facturas
        if "8.1" in ((s["facturas"].get(f["numero"]) or {}).get("codigos") or "")
    }


def armar_resumen(
    destino: Path,
    facturas: list[dict],
    fuente: str,
    alertas: list[str],
    inicial: dict | None,
    recurso: dict | None,
    rel: dict,
    origenes: dict[int, tuple[Path, str]],
    etapa2: tuple[int, int] | None,
    zips: dict[int, tuple[int, int]] | None = None,
) -> str:
    L: list[str] = []
    L.append(f"CRUCE FACTURA ↔ PDF POR EL NOMBRE (versión {VERSION}) — PRELIMINAR")
    L.append(f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}")
    L.append(f"Base: {destino / '14_BASE_DE_DATOS' / rc.NOMBRE_BASE}")
    if etapa2 is None:
        L.append("Etapa 2: no ha corrido. Sin páginas, huellas ni fechas de adentro de los ZIP.")
    else:
        L.append(
            f"Etapa 2: {rc._miles(etapa2[0])} de {rc._miles(etapa2[1])} archivos procesados."
            " Las páginas y las fechas son solo de esos."
        )
    L.append("")
    L.append(f"FACTURAS RECLAMADAS: {rc._miles(len(facturas))}")
    L.append(f"  lista: {fuente}")
    L.append(f"  valor de las facturas: ${rc._miles(sum(f['valor'] or 0 for f in facturas))}")
    L.append(f"  valor reclamado: ${rc._miles(sum(f['reclamado'] or 0 for f in facturas))}")
    for s, que in ((inicial, "de la acreencia"), (recurso, "del recurso")):
        if s is None:
            L.append(f"  sábana {que}: no se encontró")
        else:
            cruzan = sum(1 for f in facturas if f["numero"] in s["facturas"])
            L.append(
                f"  sábana {que} ({s['acreencia']}): {rc._miles(len(s['facturas']))} facturas,"
                f" {rc._miles(cruzan)} cruzan con la lista"
            )
    con_81 = con_la_81(facturas, recurso, inicial)
    hay_codigos = con_81 is not None
    con_81 = con_81 or set()
    if hay_codigos:
        L.append(f"  con la glosa 8.1 (soportes): {rc._miles(len(con_81))}")
    for a in alertas:
        L.append(f"  [ojo] {a}")
    L.append("")
    L.append("PDF CON EL NÚMERO DE UNA FACTURA (D07_<NIT>_[prefijo_]número[_parte].pdf)")
    for o, (raiz, pista) in origenes.items():
        pdfs = [d for v in rel["pdf_de"].values() for d in v if d["origen"] == o]
        distintas = len({d["factura"]["numero"] for d in pdfs})
        dobles = sum(1 for d in pdfs if d["factura"]["doble_extension"])
        huellas = _distintos(pdfs)
        L.append(f"  origen {o} ({raiz}) — {pista}")
        L.append(
            f"    {rc._miles(len(pdfs))} PDF de {rc._miles(distintas)} facturas reclamadas"
            + (f"; distintos por la huella: {rc._miles(huellas)}" if huellas is not None else "")
            + (f"; {rc._miles(dobles)} con «.pdf.pdf»" if dobles else "")
        )
        vacios = rel.get("vacios", {}).get(o, [])
        if vacios:
            numeros = {d["factura"]["numero"] for d in vacios}
            con_otro = sum(
                1
                for n in numeros
                if any(d["origen"] == o for d in con_contenido(rel["pdf_de"].get(n, [])))
            )
            meses = Counter((d.get("fecha_en_zip") or "")[:7] or "sin fecha" for d in vacios)
            L.append(
                f"    vacíos (0 bytes): {rc._miles(len(vacios))} PDF de"
                f" {rc._miles(len(numeros))} facturas reclamadas; fecha en el ZIP: "
                + " · ".join(f"{m}: {rc._miles(n)}" for m, n in sorted(meses.items()))
            )
            L.append(
                f"      de esas facturas, con otro PDF con contenido en este origen:"
                f" {rc._miles(con_otro)} (en las tablas de abajo, un PDF vacío no cuenta)"
            )
    sin_rec = Counter(d["origen"] for d in rel["sin_reclamar"])
    L.append(
        "  con el número de una factura que no está en la lista: "
        + (
            ", ".join(f"origen {o}: {rc._miles(n)}" for o, n in sorted(sin_rec.items()))
            or "ninguno"
        )
    )
    if rel["otro_nit"]:
        L.append(
            "  con otro NIT: "
            + ", ".join(f"origen {o}: {rc._miles(n)}" for o, n in sorted(rel["otro_nit"].items()))
        )
    formas = Counter(rc.forma_del_nombre(d["nombre"]) for d in rel["con_el_nit_sin_forma"])
    L.append(
        f"  PDF con el NIT pero sin la forma de factura: {rc._miles(len(rel['con_el_nit_sin_forma']))}"
    )
    for forma, n in formas.most_common(8):
        L.append(f"    {forma}  {rc._miles(n)}")
    if etapa2 is not None:
        L.append(
            "  PDF idénticos bajo números de factura distintos: "
            + (
                f"{rc._miles(rel['huellas_compartidas'])} contenidos, que tocan"
                f" {rc._miles(len(rel['compartido']))} facturas reclamadas"
                if rel["huellas_compartidas"]
                else "ninguno"
            )
        )
        for x in rel["detalle_compartido"][:5]:
            paginas = "" if x["paginas"] is None else f", {rc._miles(x['paginas'])} páginas"
            L.append(
                f"    un mismo PDF con {rc._miles(x['numeros'])} números de factura"
                f" ({rc._miles(x['reclamadas'])} reclamadas): {rc._miles(x['tamano'])} bytes{paginas},"
                f" en el origen {', '.join(str(o) for o in x['origenes'])}"
            )
    L.append("")
    L.append("LOS PDF DE FACTURA, SEGÚN LA CARPETA DE ADENTRO DEL ZIP")
    L.append(
        "  (las palabras que pueden ser un nombre salen enmascaradas: letras = A, números = 9)"
    )
    for o in origenes:
        carpetas = rel["carpetas"].get(o) or {}
        if not carpetas:
            L.append(f"  origen {o}: ninguno")
            continue
        L.append(f"  origen {o}:")
        orden = sorted(carpetas.items(), key=lambda kv: (-kv[1]["pdf"], str(kv[0])))
        for carpeta, c in orden[:12]:
            distintos = f" ({rc._miles(len(c['huellas']))} distintos)" if c["huellas"] else ""
            L.append(
                f"    {carpeta_para_el_chat(carpeta, rel['nit'])}: {rc._miles(c['pdf'])} PDF"
                f" de {rc._miles(len(c['facturas']))} facturas reclamadas{distintos}"
            )
        if len(orden) > 12:
            L.append(f"    … y {rc._miles(len(orden) - 12)} carpetas más (en el Excel)")
    L.append("")
    L.append("FACTURAS SEGÚN EN QUÉ ORÍGENES HAY UN PDF CON SU NÚMERO")
    combinaciones = Counter()
    combinaciones_81 = Counter()
    for f in facturas:
        donde = sorted({d["origen"] for d in con_contenido(rel["pdf_de"].get(f["numero"], []))})
        clave = " y ".join(f"origen {o}" for o in donde) if donde else "en ninguno"
        combinaciones[clave] += 1
        if f["numero"] in con_81:
            combinaciones_81[clave] += 1
    ancho = max(len(k) for k in combinaciones) + 2
    L.append(
        f"  {'':{ancho}}{'facturas':>10}"
        + (f"{'con 8.1':>10}{'sin 8.1':>10}" if hay_codigos else "")
    )
    for clave, n in sorted(
        combinaciones.items(), key=lambda t: (t[0] == "en ninguno", -t[1], t[0])
    ):
        extra = ""
        if hay_codigos:
            extra = f"{rc._miles(combinaciones_81[clave]):>10}{rc._miles(n - combinaciones_81[clave]):>10}"
        L.append(f"  {clave:{ancho}}{rc._miles(n):>10}{extra}")
    L.append("")
    L.append("FACTURAS SEGÚN EL AÑO DE LA FACTURA (fecha del CSV de la acreencia)")
    titulos = ["reclamadas"] + [f"origen {o}" for o in origenes] + ["sin PDF"]
    if hay_codigos:
        titulos += ["con 8.1", "8.1 sin PDF"]
    por_anio: dict[str, Counter] = defaultdict(Counter)
    for f in facturas:
        a = (f["fecha_iso"] or "")[:4] or "sin fecha"
        donde = {d["origen"] for d in con_contenido(rel["pdf_de"].get(f["numero"], []))}
        c = por_anio[a]
        c["reclamadas"] += 1
        for o in origenes:
            c[f"origen {o}"] += o in donde
        c["sin PDF"] += not donde
        if hay_codigos and f["numero"] in con_81:
            c["con 8.1"] += 1
            c["8.1 sin PDF"] += not donde
    L += tabla_de_cifras(
        "año", titulos, [(a, [por_anio[a][x] for x in titulos]) for a in sorted(por_anio)]
    )
    if recurso is not None:
        L.append("")
        L.append("LO QUE DIJO COMPARTA EN EL RECURSO, SEGÚN SI HAY PDF CON EL NÚMERO")
        cruce = Counter()
        for f in facturas:
            dijo = (
                lo_que_dijo_en_el_recurso(
                    (recurso["facturas"].get(f["numero"]) or {}).get("observacion", "")
                )
                or "sin observación"
            )
            cruce[(dijo, bool(con_contenido(rel["pdf_de"].get(f["numero"], []))))] += 1
        for dijo in sorted({k[0] for k in cruce}):
            L.append(
                f"  {dijo}: {rc._miles(cruce[(dijo, True)] + cruce[(dijo, False)])}"
                f" (con PDF en algún origen: {rc._miles(cruce[(dijo, True)])})"
            )
    if hay_codigos:
        L += tabla_de_la_81(facturas, rel, origenes, recurso, con_81)
    L.append("")
    L.append("FECHA DENTRO DEL ZIP DE LOS PDF DE FACTURA, POR MES (solo lo que pasó la etapa 2)")
    for o in origenes:
        meses: dict[str, list[dict]] = defaultdict(list)
        for v in rel["pdf_de"].values():
            for d in v:
                if d["origen"] == o and d.get("fecha_en_zip"):
                    meses[d["fecha_en_zip"][:7]].append(d)
        if meses:
            L.append(
                f"  origen {o}: "
                + " · ".join(
                    f"{m}: {rc._miles(len(v))} ({rc._miles(_distintos(v) or 0)} distintos)"
                    for m, v in sorted(meses.items())
                )
            )
        else:
            L.append(f"  origen {o}: sin fechas")
    L.append("")
    L.append("LOS ZIP, SEGÚN CUÁNTAS FACTURAS TRAEN POR EL NOMBRE, Y LOS ACOMPAÑANTES")
    L.append("  (acompañantes: los otros archivos de un ZIP que trae una sola factura)")
    for o in origenes:
        z = rel["contenedores"].get(o, Counter())
        grupos = [v for (_num, oo), v in rel["acompanantes"].items() if oo == o]
        L.append(
            f"  origen {o}: {rc._miles(z['con una factura'])} ZIP con una factura,"
            f" {rc._miles(z['con varias facturas'])} con varias,"
            f" {rc._miles(z['sin factura'])} sin ningún PDF de factura"
            f" ({rc._miles(z['archivos de los ZIP sin factura'])} archivos adentro)"
        )
        L.append(
            f"    {rc._miles(len(grupos))} facturas con acompañantes,"
            f" {rc._miles(sum(len(v) for v in grupos))} archivos"
        )
        n_zip, n_distintos = (zips or {}).get(o, (0, 0))
        if n_zip and n_distintos:
            L.append(
                f"    los ZIP del origen: {rc._miles(n_zip)}, distintos por la huella:"
                f" {rc._miles(n_distintos)}"
            )
    L.append("")
    L.append("LO QUE ESTO NO DICE")
    L.append("  - No abre los PDF: no dice si traen los soportes del Anexo Técnico 5.")
    L.append("  - Un PDF en la descarga del recurso no prueba que estuviera en la acreencia.")
    L.append(
        "  - Que no haya un PDF con el número no prueba que no se envió: puede tener otro nombre (GC-06)."
    )
    return "\n".join(L) + "\n"


def origenes_de_la_acreencia(origenes: dict[int, tuple[Path, str]]) -> list[int]:
    """Los orígenes que traen el FUPD: la descarga de la acreencia."""
    return [o for o, (_raiz, pista) in origenes.items() if "FUPD" in pista]


# El NAS de Comparta (16-12-2026): lo que Yesid bajó del enlace compartido del NAS de
# Comparta entra a la base como un origen más. Es de Comparta, no de la Clínica: sus PDF con
# solo el número de la factura no son del archivo de facturación de la Clínica (GC-07).
_DEL_NAS = re.compile(r"(?:^|[_ .-])NAS(?:[_ .-]|$)", re.IGNORECASE)


def es_del_nas(ruta) -> bool:
    """Si la ruta de un origen es lo que se bajó del NAS de Comparta: el nombre de su carpeta
    lleva «NAS» como palabra («D:\\download_2026-12-16_NAS_COMPARTA_ENLACE_01»), o lo lleva la
    de arriba si la carpeta es la de un enlace («E:\\NAS_COMPARTA\\ENLACE_01»). No cuenta dentro
    de otra palabra («CANASTA»), ni más arriba en la ruta."""
    partes = [p for p in re.split(r"[\\/]+", str(ruta).rstrip("\\/")) if p]
    mirar = partes[-1:]
    if mirar and re.fullmatch(r"ENLACE[_ -]?\d+", mirar[0], re.IGNORECASE):
        mirar = partes[-2:]
    return any(_DEL_NAS.search(p) for p in mirar)


def origenes_del_nas(origenes: dict[int, tuple[Path, str]]) -> list[int]:
    """Los orígenes que son lo que se bajó del NAS de Comparta."""
    return [o for o, (raiz, _pista) in origenes.items() if es_del_nas(raiz)]


def en_juego(f: dict, recurso: dict | None) -> int:
    """Lo que está en juego de una factura: el menor entre lo reclamado y el saldo que
    registra Comparta en la sábana del recurso (título − pagos), que es la regla con que
    Comparta aceptó en el recurso. Sin la sábana, lo reclamado."""
    s = (recurso or {}).get("facturas", {}).get(f["numero"]) or {}
    reclamado = f["reclamado"] or 0
    saldo = (s["titulo"] - (s.get("pagos") or 0)) if s.get("titulo") is not None else reclamado
    return min(reclamado, max(saldo, 0))


def tabla_de_la_81(
    facturas: list[dict],
    rel: dict,
    origenes: dict[int, tuple[Path, str]],
    recurso: dict | None,
    con_81: set[str],
) -> list[str]:
    """Las facturas con la glosa 8.1, según si hay PDF con su número en la descarga de
    la acreencia (el origen que trae el FUPD) y según lo que dijo Comparta en el
    recurso, con lo reclamado y lo que alcanza el saldo de Comparta."""
    de_la_acreencia = origenes_de_la_acreencia(origenes)
    donde = (
        "en la descarga de la acreencia"
        if de_la_acreencia
        else "en algún origen (no se identificó la descarga de la acreencia)"
    )
    mirar = set(de_la_acreencia or origenes)
    grupos: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    for f in facturas:
        if f["numero"] not in con_81:
            continue
        hay = any(d["origen"] in mirar for d in con_contenido(rel["pdf_de"].get(f["numero"], [])))
        s = (recurso or {}).get("facturas", {}).get(f["numero"]) or {}
        dijo = lo_que_dijo_en_el_recurso(s.get("observacion", "")) or "sin observación"
        g = grupos[("con PDF" if hay else "sin PDF", dijo)]
        g[0] += 1
        g[1] += f["reclamado"] or 0
        g[2] += en_juego(f, recurso)
    L = ["", f"LA GLOSA 8.1, SEGÚN SI HAY PDF CON SU NÚMERO {donde.upper()}"]
    L.append("  Y SEGÚN LO QUE DIJO COMPARTA EN EL RECURSO")
    L.append(
        "  (en juego: el menor entre lo reclamado y el saldo que registra Comparta, título − pagos)"
    )
    total = [0, 0, 0]
    for (pdf, dijo), g in sorted(grupos.items(), key=lambda kv: (kv[0][0], -kv[1][0])):
        L.append(f"  {pdf} · {dijo}")
        L.append(
            f"      {rc._miles(g[0])} facturas · reclamado ${rc._miles(g[1])}"
            f" · en juego ${rc._miles(g[2])}"
        )
        total = [a + b for a, b in zip(total, g)]
    L.append(
        f"  total: {rc._miles(total[0])} facturas · reclamado ${rc._miles(total[1])}"
        f" · en juego ${rc._miles(total[2])}"
    )
    return L


# ═══════════════════════════════════════════════════════════════════════
#  El Excel
# ═══════════════════════════════════════════════════════════════════════


def _hoja(mem: sqlite3.Connection, nombre: str, titulos: list[str], filas: list[list]) -> tuple:
    columnas = ", ".join(f"c{i}" for i in range(len(titulos)))
    mem.execute(f"CREATE TABLE {nombre} ({columnas})")
    if filas:
        marcas = ",".join("?" * len(titulos))
        mem.executemany(f"INSERT INTO {nombre} VALUES ({marcas})", filas)
    return (f"SELECT * FROM {nombre} ORDER BY rowid", tuple(titulos))


def _fila_de_pdf(d: dict) -> list:
    return [
        d["origen"],
        d["archivo"],
        d["ruta_interna"],
        d["nombre"],
        d["tamano"],
        d.get("paginas"),
        d.get("paginas_con_texto"),
        d.get("fecha_en_zip") or "",
        d.get("sha256") or "",
        "sí" if d.get("igual_a") else "",
    ]


_TITULOS_DE_PDF = [
    "origen",
    "archivo (o ZIP)",
    "ruta dentro del ZIP",
    "nombre",
    "bytes",
    "páginas",
    "páginas con texto",
    "fecha en el ZIP",
    "SHA-256",
    "es copia de otro",
]


def exportar(
    carpeta: Path,
    marca: str,
    resumen: str,
    facturas: list[dict],
    rel: dict,
    origenes: list[int],
    inicial: dict | None,
    recurso: dict | None,
) -> Path:
    mem = sqlite3.connect(":memory:")
    consultas = {}
    filas, titulos = [], []
    for f in facturas:
        fila, titulos = fila_de_factura(f, rel, origenes, inicial, recurso)
        filas.append(fila)
    consultas["Facturas"] = _hoja(mem, "facturas", titulos, filas)
    por_factura = []
    for f in facturas:
        for d in rel["pdf_de"].get(f["numero"], []):
            por_factura.append([f["tal_cual"], d["factura"]["parte"] or "", *_fila_de_pdf(d)])
    consultas["PDF_de_facturas"] = _hoja(
        mem, "pdf_de_facturas", ["factura", "parte", *_TITULOS_DE_PDF], por_factura
    )
    consultas["Acompanantes"] = _hoja(
        mem,
        "acompanantes",
        ["factura", *_TITULOS_DE_PDF],
        [[num, *_fila_de_pdf(d)] for (num, _o), v in rel["acompanantes"].items() for d in v],
    )
    consultas["PDF_sin_reclamar"] = _hoja(
        mem,
        "sin_reclamar",
        ["número en el nombre", *_TITULOS_DE_PDF],
        [[d["factura"]["numero"], *_fila_de_pdf(d)] for d in rel["sin_reclamar"]],
    )
    consultas["Con_el_NIT_sin_forma"] = _hoja(
        mem, "con_el_nit", _TITULOS_DE_PDF, [_fila_de_pdf(d) for d in rel["con_el_nit_sin_forma"]]
    )
    salida = rc.escribir_excel(
        mem, carpeta / f"RELACION_FACTURA_SOPORTE_{marca}", resumen, consultas
    )
    mem.close()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Etapa 4 de la auditoría: qué PDF hay de cada factura reclamada (solo lee)."
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados del reconocimiento")
    ap.add_argument(
        "--facturas", help="el CSV de las facturas reclamadas, si hay más de uno en los orígenes"
    )
    ap.add_argument(
        "--sabana",
        action="append",
        default=[],
        help="una sábana de calificación (se puede repetir), si no se encuentran solas",
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"Cruce de facturas y PDF (versión {VERSION}). Solo lee.")
    con = abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        if not raices:
            avance.decir("[NO SE PUEDE SEGUIR] la base no tiene orígenes")
            return 2
        for n, r in raices.items():
            if rc.esta_dentro(destino, r):
                avance.decir(f"[NO SE PUEDE SEGUIR] el destino queda dentro del origen {n}")
                return 2
        lista = buscar_lista_de_facturas(con, raices, Path(a.facturas) if a.facturas else None)
        if isinstance(lista, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {lista}")
            return 2
        facturas, alertas, fuente = lista
        nits = Counter(f["nit"] for f in facturas if f["nit"])
        nit = nits.most_common(1)[0][0] if nits else ""
        if len(nits) > 1:
            alertas.append(f"la lista trae {len(nits)} NIT distintos; se usó el más común")
        avance.decir(f"  {rc._miles(len(facturas))} facturas reclamadas.")
        inicial, recurso, alertas_sabana = buscar_sabanas(con, raices, [Path(s) for s in a.sabana])
        alertas += alertas_sabana
        for s in (inicial, recurso):
            if s:
                alertas += [f"sábana {s['acreencia']}: {x}" for x in s["alertas"]]
        avance.decir("  Buscando los PDF con el número de cada factura…")
        docs = documentos_de_los_origenes(con)
        rel = relacionar(facturas, docs, nit)
        etapa2 = cobertura_de_la_etapa2(con)
        origenes = {n: (r, pista_del_origen(con, n)) for n, r in raices.items()}
        zips = {
            o: (n, d)
            for o, n, d in con.execute(
                "SELECT origen, COUNT(*), COUNT(DISTINCT sha256) FROM archivos "
                "WHERE tipo = 'ZIP' GROUP BY origen"
            )
        }
    finally:
        con.close()
    resumen = armar_resumen(
        destino, facturas, fuente, alertas, inicial, recurso, rel, origenes, etapa2, zips
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_CRUCE_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel del cruce…")
        carpeta = destino / CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        generados.append(
            exportar(carpeta, marca, resumen, facturas, rel, list(raices), inicial, recurso)
        )
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"Etapa 4, primera parte: qué PDF hay de cada factura (versión {VERSION})",
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir("Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_CRUCE (solo cifras):")
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
