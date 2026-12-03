"""filtrar_base_dgh.py — Recorta la base DGH a las facturas de un lote.

La base "SERVICIOS FACTURADOS COOSALUD DGH.xlsx" pesa 70 MB y no se puede
mover fácilmente (correo, chat, etc.). Este script deja solo las filas de las
facturas que se están trabajando, y el archivo resultante pesa unos pocos KB.

LO NORMAL (desde el 09-10-2026): que el script busque solo las bases en el PC.

    py tools\\filtrar_base_dgh.py --buscar --lista "D:\\...\\FACTURAS DEL LOTE.txt"

DESDE EL MOTOR (03-12-2026, CO-32): el paquete de COOSALUD de «Subir Excel» lo pide
con «Buscar la base en el PC», y el agente del PC lo corre así:

    py tools\\filtrar_base_dgh.py --buscar --proceso 123

Con --proceso, el robot baja del motor la lista de facturas del paquete, busca la
base como siempre y le sube al motor la que armó (queda también en el PC, en
%LOCALAPPDATA%\\MotorGlosas\\paquetes\\proceso 123). Con esa base el motor arma los
OBJECIONES. La dirección y la llave del motor se las da el agente (MOTOR_URL y
AGENTE_LOTES_TOKEN): desde la consola, sin ellas, no sirve.

Con --buscar no hay que decirle cuál base usar ni dónde está. Recorre
Descargas, Escritorio y Documentos (con sus subcarpetas, también los del
OneDrive) buscando los exports de DGH ("DGReport*.xlsx",
"*SERVICIOS*FACTURADOS*.xlsx").

Cada factura sale de UNA sola base: la del archivo con fecha más nueva que la
trae completa. Juntar dos exports de fechas distintas de la misma factura
duplica servicios. Así pasó el 09-10-2026: 54 servicios quedaron dos veces,
uno con el código de insumo del 15-09 (FMQ0463) y otro con el del 22-09
(FMQ3370). Si una factura viene DISTINTA en dos bases (otros códigos u otros
valores), el script lo avisa y lo anota en la hoja ORIGEN. La fecha del
archivo no siempre es la del export: una copia vieja guardada hoy queda como
nueva. La decisión es del auditor.

El PC guarda la memoria de qué facturas trae cada base en un archivo propio
(%LOCALAPPDATA%\\MotorGlosas\\catalogo_bases_dgh.json). La primera vez lee
cada base entera, y eso tarda unos minutos por base. Después la memoria evita
abrir las bases que no traen facturas del lote: solo se releen las bases
nuevas o cambiadas, y las que aportan filas. La memoria vive en el PC y no en
el chat, porque los archivos que se suben a un chat no quedan para el
siguiente. Ver solo qué bases conoce el PC y qué rango trae cada una:

    py tools\\filtrar_base_dgh.py --ver-catalogo

También se le pueden dar las bases a mano (VARIAS si se bajaron por tandas).
Un Excel no puede tener más de 1.048.576 filas, así que cuando la base
completa no cabe hay que bajarla de DGH por partes (por rango de fechas) y
pasarlas todas aquí. Rige la misma regla: cada factura, de una sola tanda.

Las facturas se pueden indicar de tres formas (elige una):
  --carpeta   la carpeta "CARGUE MASIVO COOSALUD" del lote (lee las cabeceras
              HUS*.xlsx de la subcarpeta FACTURAS). Es lo más cómodo.
  --lista     un TXT con una factura por línea (HUS522791 / 522791 / HUS0000522791).
  --facturas  la lista separada por comas.

USO CON LAS BASES A MANO:
    py filtrar_base_dgh.py "D:\\...\\SERVICIOS FACTURADOS COOSALUD DGH.xlsx" ^
        --carpeta "D:\\USUARIO CARTERA\\Desktop\\CARGUE MASIVO COOSALUD"

    py filtrar_base_dgh.py "D:\\...\\BASE ENERO-JUNIO.xlsx" "D:\\...\\BASE JULIO-AGOSTO.xlsx" ^
        --lista "D:\\...\\FACTURAS LOTE.txt"

Genera "BASE_DGH_FILTRADA.xlsx" (o lo que diga --salida). Con --buscar y
--lista, el archivo sale junto a la lista con el nombre BASE_DGH_<lista>.xlsx.
Trae una segunda hoja, ORIGEN, que dice de qué base salió cada factura y qué
otras bases la traen.

Al final avisa si una base viene recortada (llegó al tope de filas de Excel) y
en qué rango de facturas va cada base, que es la causa típica de que "no
aparezcan" facturas nuevas: la base es vieja y no las trae todavía.

No se usan como fuente: las copias que arman los bots (carpetas CONSOLIDADOS,
nombres con "LOTE n") y los .csv.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.request
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.stderr.write("Falta openpyxl. Corre: py -m pip install openpyxl\n")
    sys.exit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import con_codigo_slnserpro  # noqa: E402

# DGH exporta la base en .xlsb (Excel binario), que openpyxl no sabe leer.
# pyxlsb es opcional: solo hace falta si la base viene en ese formato.
try:
    from pyxlsb import open_workbook as _abrir_xlsb
except ImportError:
    _abrir_xlsb = None

COLS_FACTURA = ("FACTURA", "NUMERO_FACTURA", "NUMERO FACTURA", "CUENTA")
# Cuántas filas mirar buscando el encabezado (algunos exports traen título).
FILAS_BUSCA_CABECERA = 10
# Columnas del detalle de servicios sin las cuales el consolidador NO puede
# armar el OBJECIONES: sirven para avisar si nos pasaron otro reporte.
COLS_SERVICIOS_MINIMAS = ("SLNSERPRO_SERVICIO", "VR_SERVICIO", "SALDO_FACT")
# Lo que el OBJECIONES toma de la base: si dos exports traen la misma factura
# con algo distinto en estas columnas, no da igual cuál se use. El saldo no
# entra: cambia entre exports sin que cambien los servicios.
COLS_FIRMA = (
    "CONS_ORDER",
    "SLNSERPRO_SERVICIO",
    "SLNSERPRO_CUPS",
    "CUPS",
    "CODIGO_MEDICAMENTO",
    "COD_MED_FACTURA",
    "CANTIDAD",
    "VR_SERVICIO",
)
# Tope duro de filas de una hoja de Excel. Si una base se le acerca, es que
# el export de DGH salió recortado y faltan facturas.
TOPE_EXCEL = 1_048_575
CERCA_DEL_TOPE = 1_000_000
# Cada cuántas filas avisar que la lectura sigue viva: una base de un millón
# de filas tarda minutos y una pantalla quieta parece colgada.
AVISO_CADA = 250_000

# --- Búsqueda automática (--buscar) -----------------------------------------
# Nombres con que DGH baja el export: "DGReport.xlsx", "DGReport (1).xlsx",
# "SERVICIOS FACTURADOS DGH (9).xlsx", "SERVICIOS FACTURADOS COOSALUD DGH.xlsx".
PATRONES_BASE = ("dgreport*", "*servicios*facturados*")
EXTENSIONES_BASE = (".xlsx", ".xlsb")
# Copias que arman los propios bots: traen las filas de un lote, de una base
# de otra fecha. No son un export de DGH y no se usan como fuente.
CARPETAS_DERIVADAS = ("consolidados",)
RE_COPIA_DE_LOTE = re.compile(r"\blote\s*\d+", re.IGNORECASE)
CARPETAS_SALTAR = ("appdata", "node_modules", "__pycache__", "$recycle.bin")
VERSION_CATALOGO = 2
# Un número de factura cae en un «hueco» de una base cuando la distancia entre
# sus vecinas en esa base es mucho mayor que la habitual: ahí la base no trae
# ese tramo de fechas, no es que la factura esté anulada.
HUECO_VECES_MEDIANA = 20
HUECO_MINIMO = 200


@contextmanager
def filas_de(base: Path) -> Iterator[Iterator[list]]:
    """Filas de la primera hoja, venga el archivo en .xlsx o en .xlsb.

    DGH exporta la base de servicios facturados en .xlsb (Excel binario) y
    openpyxl no lo lee; para ese formato se usa pyxlsb, que solo hace falta
    instalar si de verdad llega un .xlsb.
    """
    if base.suffix.lower() == ".xlsb":
        if _abrir_xlsb is None:
            raise RuntimeError(
                "Esta base viene en formato .xlsb (Excel binario) y falta la "
                "librería para leerlo. Corre:  py -m pip install pyxlsb"
            )
        with _abrir_xlsb(str(base)) as wb:
            with wb.get_sheet(wb.sheets[0]) as sh:
                yield ([c.v for c in fila] for fila in sh.rows())
        return
    wb = openpyxl.load_workbook(base, read_only=True, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        yield (list(fila) for fila in ws.iter_rows(values_only=True))
    finally:
        wb.close()


def nfact(v: object) -> str | None:
    """HUS0000522511 / 0000522511 / 522511 / 522511-1 -> 522511."""
    d = re.sub(r"\D", "", str(v or "")).lstrip("0")
    return d or None


def norm(h: object) -> str:
    return re.sub(r"\s+", " ", str(h or "")).strip().upper()


def facturas_de_carpeta(carpeta: Path) -> set[str]:
    """Facturas del lote: nombres HUS######.xlsx de la subcarpeta FACTURAS."""
    facturas: set[str] = set()
    raiz = carpeta / "FACTURAS" if (carpeta / "FACTURAS").is_dir() else carpeta
    for arch in raiz.rglob("*.xlsx"):
        nombre = arch.name.upper()
        if nombre.startswith("~$") or nombre.startswith(("DETALLE", "GLOSAS", "CONSOLIDADO")):
            continue
        f = nfact(arch.stem)
        if f:
            facturas.add(f)
    return facturas


def _firma_fila(valores: tuple) -> int:
    return int.from_bytes(hashlib.blake2b(repr(valores).encode(), digest_size=8).digest(), "big")


def leer_base(base: Path, objetivo: set[str]) -> dict:
    """Lee una base DGH y devuelve las filas de las facturas buscadas.

    Además informa cuántas filas trae, entre qué facturas va, TODAS las
    facturas que trae con una firma de sus servicios (para la memoria del PC y
    para saber si dos bases traen la misma factura igual), los NIT de la
    entidad y cuál factura quedó en la última fila (si la base salió
    recortada, esa factura puede venir partida).
    """
    print(f"\nLeyendo base: {base.name} (pesa bastante, tarda un poco) ...", flush=True)
    with filas_de(base) as it:
        # El encabezado no siempre está en la primera fila: hay exports que
        # arrancan con el título del reporte y un par de filas en blanco. Se
        # busca la primera fila que traiga la columna de factura.
        headers: list = []
        idx = None
        primeras: list[list] = []
        for _ in range(FILAS_BUSCA_CABECERA):
            fila = list(next(it, []) or [])
            if not fila:
                continue
            primeras.append(fila)
            pos = next((i for i, h in enumerate(fila) if norm(h) in COLS_FACTURA), None)
            if pos is not None:
                # «SERVICIOS DGH» y los demás nombres del código de DGH valen
                # como SLNSERPRO_SERVICIO: el 09-11-2026 un export así quedó
                # como «no es la base de servicios».
                headers, idx = con_codigo_slnserpro(fila), pos
                break
        if idx is None:
            vistas = " | ".join(str([str(c)[:20] for c in f[:8]]) for f in primeras[:4])
            return {
                "error": (
                    f"no hallé la columna FACTURA en las primeras "
                    f"{FILAS_BUSCA_CABECERA} filas. Lo que se leyó: {vistas}"
                )
            }
        if len(primeras) > 1:
            print(f"  (el encabezado estaba en la fila {len(primeras)}, no en la primera)")
        print(f"  Columna de factura: '{headers[idx]}' (posición {idx + 1})")

        nombres = [norm(h) for h in headers]
        faltan_cols = [c for c in COLS_SERVICIOS_MINIMAS if c not in set(nombres)]
        if faltan_cols:
            print(
                "  *** OJO: a este archivo le faltan columnas del detalle de "
                f"servicios ({', '.join(faltan_cols)}). Parece otro reporte, no la "
                "base SERVICIOS FACTURADOS: sirve para consultar, pero el "
                "consolidador no puede armar el OBJECIONES con él."
            )
        pos_firma = [nombres.index(c) for c in COLS_FIRMA if c in nombres]
        pos_nit = nombres.index("NIT") if "NIT" in nombres else None

        filas: list[list] = []
        encontradas: set[str] = set()
        firmas: dict[str, int] = {}
        nits: set[str] = set()
        ultima: str | None = None
        total = 0
        menor = mayor = None
        for row in it:
            total += 1
            if total % AVISO_CADA == 0:
                print(f"    ... {total:,} filas leídas", flush=True)
            f = nfact(row[idx]) if idx < len(row) else None
            if not f:
                continue
            # La firma de la factura es la suma de las firmas de sus filas: no
            # depende del orden en que vengan y aguanta filas repetidas.
            valores = tuple(row[i] if i < len(row) else None for i in pos_firma)
            firmas[f] = (firmas.get(f, 0) + _firma_fila(valores)) % (1 << 64)
            if pos_nit is not None and pos_nit < len(row) and row[pos_nit] not in (None, ""):
                nits.add(str(row[pos_nit]).strip())
            ultima = f
            n = int(f)
            if menor is None or n < menor:
                menor = n
            if mayor is None or n > mayor:
                mayor = n
            if f in objetivo:
                filas.append(list(row))
                encontradas.add(f)
        return {
            "headers": headers,
            "filas": filas,
            "encontradas": encontradas,
            "todas": set(firmas),
            "firmas": firmas,
            "nits": nits,
            "ultima": ultima,
            "faltan_cols": faltan_cols,
            "idx_factura": idx,
            "total": total,
            "menor": menor,
            "mayor": mayor,
        }


def _nombre_columna(h: object) -> str:
    """Las columnas de factura se llaman distinto según el export: son la misma."""
    n = norm(h)
    return "FACTURA" if n in COLS_FACTURA else n


def alinear(headers_origen: list, headers_destino: list) -> list[int | None] | None:
    """Para cada columna del destino, en qué posición viene en el origen.

    Dos exports de DGH no traen siempre las columnas en el mismo orden. Pegar
    las filas de la segunda base debajo del encabezado de la primera, tal como
    vienen, corre los datos de columna sin que nadie lo note. Por eso se
    acomodan por el NOMBRE de la columna. Devuelve None si los dos
    encabezados son iguales: la fila se copia entera, tal cual.
    """
    if list(headers_origen) == list(headers_destino):
        return None
    # Si un nombre se repite, la segunda vez que aparece en el destino toma la
    # segunda vez que aparece en el origen.
    pos: dict[str, list[int]] = {}
    for i, h in enumerate(headers_origen):
        pos.setdefault(_nombre_columna(h), []).append(i)
    usadas: dict[str, int] = {}
    mapa: list[int | None] = []
    for h in headers_destino:
        clave = _nombre_columna(h)
        k = usadas.get(clave, 0)
        lugares = pos.get(clave, [])
        mapa.append(lugares[k] if k < len(lugares) else None)
        usadas[clave] = k + 1
    return mapa


def acomodar(fila: list, mapa: list[int | None] | None) -> list:
    if mapa is None:
        return list(fila)
    return [fila[i] if i is not None and i < len(fila) else None for i in mapa]


def escribir_salida(
    headers: list, filas: list[list], salida: Path, origen: list[list] | None = None
) -> Path | None:
    """Guarda la base filtrada. La hoja BASE va primero: es la que leen los bots.

    Si no se puede guardar, lo dice y devuelve None. Nunca se guarda en otra
    carpeta sin avisar: el auditor subiría el archivo viejo que ve en la suya.
    """
    out = openpyxl.Workbook()
    wo = out.active
    wo.title = "BASE"
    wo.append(list(headers))
    for fila in filas:
        wo.append(fila)
    if origen:
        wh = out.create_sheet("ORIGEN")
        wh.append(
            [
                "FACTURA",
                "BASE DE DONDE SALIÓ",
                "CARPETA",
                "FECHA DEL ARCHIVO",
                "FILAS",
                "TAMBIÉN LA TRAEN",
                "¿VIENE IGUAL EN LAS OTRAS?",
            ]
        )
        for fila in origen:
            wh.append(fila)
    try:
        out.save(salida)
    except PermissionError:
        sys.stderr.write(
            f"\nNo se pudo guardar {salida}: el archivo está abierto (seguramente en "
            "Excel). Ciérrelo y vuelva a correr el mismo comando.\n"
        )
        return None
    except OSError as exc:
        sys.stderr.write(f"\nNo se pudo guardar {salida}: {exc}\n")
        return None
    return salida


# --- Memoria del PC: qué facturas trae cada base ------------------------------


def ruta_catalogo_defecto() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    raiz = Path(base) / "MotorGlosas" if base else Path.home() / ".motor_glosas"
    return raiz / "catalogo_bases_dgh.json"


def _clave(p: Path) -> str:
    return os.path.normcase(os.path.realpath(p))


def raices_defecto() -> list[Path]:
    """Dónde se guardan las bases en el PC de cartera (las que existan)."""
    casa = Path.home()
    nombres = ("Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos")
    candidatas = [casa / n for n in nombres]
    # OneDrive personal ("OneDrive") y el de empresa ("OneDrive - <entidad>").
    try:
        nubes = sorted(p for p in casa.glob("OneDrive*") if p.is_dir())
    except OSError:
        nubes = []
    candidatas += [nube / n for nube in nubes for n in nombres]
    candidatas += [Path(r"D:\USUARIO CARTERA") / n for n in ("Downloads", "Desktop", "Documents")]
    unicas: dict[str, Path] = {}
    for c in candidatas:
        if c.is_dir():
            unicas.setdefault(_clave(c), c)
    return list(unicas.values())


def _nombre_de_base(nombre: str) -> bool:
    return any(fnmatch(nombre.lower(), patron + ".*") for patron in PATRONES_BASE)


def es_base_dgh(p: Path) -> bool:
    nombre = p.name.lower()
    if nombre.startswith(("~$", ".")) or p.suffix.lower() not in EXTENSIONES_BASE:
        return False
    if not _nombre_de_base(nombre):
        return False
    if RE_COPIA_DE_LOTE.search(p.stem):
        return False
    return not any(parte.lower() in CARPETAS_DERIVADAS for parte in p.parent.parts)


def buscar_bases(raices: list[Path]) -> list[Path]:
    """Exports de DGH en las carpetas dadas y en todas sus subcarpetas."""
    halladas: dict[str, Path] = {}
    csv: list[Path] = []
    for raiz in raices:
        if raiz.is_file():
            if es_base_dgh(raiz):
                halladas.setdefault(_clave(raiz), raiz)
            continue
        # os.walk se salta solo las carpetas sin permiso.
        for dirpath, dirnames, filenames in os.walk(raiz):
            dirnames[:] = [
                d
                for d in dirnames
                if not d.startswith((".", "$", "~")) and d.lower() not in CARPETAS_SALTAR
            ]
            for nombre in filenames:
                p = Path(dirpath) / nombre
                if es_base_dgh(p):
                    halladas.setdefault(_clave(p), p)
                elif nombre.lower().endswith(".csv") and _nombre_de_base(nombre):
                    csv.append(p)
    if csv:
        print(
            f"  (hay {len(csv)} export(s) de DGH en .csv que este script no lee; si "
            "hace falta alguno, ábralo en Excel y guárdelo como .xlsx: "
            + ", ".join(p.name for p in csv[:5])
            + ")"
        )
    return sorted(halladas.values(), key=lambda p: str(p).lower())


def cargar_catalogo(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": VERSION_CATALOGO, "bases": {}}
    if not isinstance(datos, dict) or datos.get("version") != VERSION_CATALOGO:
        return {"version": VERSION_CATALOGO, "bases": {}}
    if not isinstance(datos.get("bases"), dict):
        datos["bases"] = {}
    return datos


def guardar_catalogo(ruta: Path, catalogo: dict) -> None:
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(catalogo, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, ruta)
    except OSError as exc:  # sin la memoria igual se puede trabajar
        print(f"  (no se pudo guardar la memoria en {ruta}: {exc})")


def _huella(p: Path) -> list | None:
    try:
        st = p.stat()
    except OSError:
        return None
    return [st.st_size, round(st.st_mtime, 3)]


def entrada_de(p: Path, huella: list, info: dict) -> dict:
    """Lo que se recuerda de una base: qué facturas trae y con qué firma."""
    entrada: dict = {"ruta": str(p), "huella": huella}
    if info.get("error"):
        entrada["error"] = info["error"]
        return entrada
    recortada = info["total"] >= CERCA_DEL_TOPE
    facturas = sorted(info["todas"], key=int)
    entrada.update(
        {
            "filas": info["total"],
            "menor": info["menor"],
            "mayor": info["mayor"],
            "recortada": recortada,
            "cortada": info["ultima"] if recortada else None,
            "faltan_cols": info["faltan_cols"],
            "nits": sorted(info["nits"])[:20],
            "facturas": [int(f) for f in facturas],
            "firmas": [format(info["firmas"][f], "x") for f in facturas],
        }
    )
    return entrada


def actualizar_catalogo(
    catalogo: dict, archivos: list[Path], objetivo: set[str], ruta_catalogo: Path
) -> dict[str, dict]:
    """Lee las bases nuevas, cambiadas o que la vez pasada no se pudieron leer.

    Devuelve lo leído en esta pasada (clave -> info de leer_base), para no
    volver a abrir una base de un millón de filas solo para sacar las del lote.
    La memoria se guarda después de CADA base: si la corrida se corta, lo ya
    leído no se pierde.
    """
    vistas = {_clave(p): p for p in archivos}
    bases = catalogo["bases"]
    # Se olvida solo lo que ya no existe. Una base que esta vez no se vio
    # (otra --raiz, el disco D: o el OneDrive sin conectar) se conserva.
    idas = [c for c, e in bases.items() if c not in vistas and not Path(e["ruta"]).is_file()]
    for clave in idas:
        del bases[clave]
    if idas:
        guardar_catalogo(ruta_catalogo, catalogo)

    pendientes = []
    for clave, p in vistas.items():
        huella = _huella(p)
        if huella is None:
            continue  # se borró mientras se buscaba
        previa = bases.get(clave, {})
        # Un error pasado (abierta en Excel, sin pyxlsb, OneDrive sin conexión)
        # no se da por definitivo: se vuelve a intentar.
        if previa.get("huella") != huella or previa.get("error"):
            pendientes.append((clave, p, huella))
    if pendientes:
        mb = sum(h[0] for _, _, h in pendientes) / (1024 * 1024)
        print(
            f"\nHay {len(pendientes)} base(s) DGH nuevas o cambiadas por leer "
            f"({mb:,.0f} MB). Cada una tarda unos minutos; después quedan en la "
            "memoria del PC."
        )
    leidas: dict[str, dict] = {}
    for clave, p, huella in pendientes:
        # La huella se toma ANTES de leer: si el archivo cambia mientras se lee,
        # la próxima corrida ve otra huella y lo vuelve a leer.
        try:
            info = leer_base(p, objetivo)
        except Exception as exc:  # archivo abierto, dañado, formato raro
            info = {"error": f"{type(exc).__name__}: {exc}"}
        if info.get("error"):
            print(f"  *** No se pudo leer {p.name}: {info['error']}")
        else:
            leidas[clave] = info
        bases[clave] = entrada_de(p, huella, info)
        guardar_catalogo(ruta_catalogo, catalogo)
    return leidas


def _fecha(e: dict) -> str:
    return datetime.fromtimestamp(e["huella"][1]).strftime("%d-%m-%Y")


def elegir_bases(
    catalogo: dict, objetivo: set[str], vigentes: set[str] | None = None
) -> tuple[dict[str, str], list[str], dict[str, list[tuple[str, bool]]]]:
    """De qué base sale cada factura: la del archivo más nuevo que la trae completa.

    Una factura se toma de UNA sola base. Si dos exports de fechas distintas
    traen la misma factura, juntarlos duplica los servicios que DGH recodificó
    entre un export y otro (09-10-2026: FMQ0463 y FMQ3370 del mismo insumo).
    La factura de la última fila de una base recortada puede venir partida:
    solo se toma de ahí si ninguna otra base la trae, y se avisa.

    Devuelve (factura -> base, facturas que vienen partidas, factura -> otras
    bases que también la traen y si la traen igual).
    """
    usables = [
        (clave, e)
        for clave, e in catalogo["bases"].items()
        if not e.get("error")
        and not e.get("faltan_cols")
        and (vigentes is None or clave in vigentes)
    ]
    usables.sort(key=lambda ce: ce[1]["huella"][1], reverse=True)
    firmas = {clave: dict(zip(e["facturas"], e["firmas"])) for clave, e in usables}
    asignacion: dict[str, str] = {}
    partidas: list[str] = []
    otras: dict[str, list[tuple[str, bool]]] = {}
    for f in sorted(objetivo, key=int):
        n = int(f)
        con = [c for c, _e in usables if n in firmas[c]]
        if not con:
            continue
        completas = [c for c in con if catalogo["bases"][c].get("cortada") != f]
        elegida = completas[0] if completas else con[0]
        if not completas:
            partidas.append(f)
        asignacion[f] = elegida
        resto = [c for c in con if c != elegida]
        if resto:
            otras[f] = [(c, firmas[c][n] == firmas[elegida][n]) for c in resto]
    return asignacion, partidas, otras


def mostrar_catalogo(catalogo: dict, ruta: Path) -> None:
    print(f"\n===== BASES DGH QUE HAY EN ESTE PC (memoria: {ruta}) =====")
    if not catalogo["bases"]:
        print("  (ninguna: no hallé exports de DGH en las carpetas revisadas)")
        return
    entradas = sorted(catalogo["bases"].values(), key=lambda e: e.get("menor") or 0)
    for e in entradas:
        p = Path(e["ruta"])
        print(f"  {p.name}   ({p.parent})")
        if e.get("error"):
            print(f"     NO se pudo leer (se reintenta en la próxima corrida): {e['error']}")
            continue
        rango = f"HUS{e['menor']} a HUS{e['mayor']}" if e.get("menor") else "sin facturas"
        nit = f" · NIT {', '.join(e['nits'])}" if e.get("nits") else ""
        print(
            f"     archivo del {_fecha(e)} · {e['filas']:,} filas · "
            f"{len(e['facturas']):,} facturas · va de {rango}{nit}"
        )
        if e.get("faltan_cols"):
            print(f"     no es la base de servicios (le faltan {', '.join(e['faltan_cols'])})")
        if e.get("recortada"):
            print("     *** RECORTADA: llegó al tope de filas de Excel, le faltan facturas.")


def _hueco(e: dict, n: int) -> tuple[int, int] | None:
    """Si n cae en un salto grande de la base, (factura antes, factura después)."""
    nums = e["facturas"]
    i = bisect.bisect_left(nums, n)
    if i == 0 or i >= len(nums):
        return None
    antes, despues = nums[i - 1], nums[i]
    saltos = [b - a for a, b in zip(nums, nums[1:])]
    mediana = statistics.median(saltos) if saltos else 0
    if despues - antes > max(HUECO_VECES_MEDIANA * mediana, HUECO_MINIMO):
        return antes, despues
    return None


def diagnosticar_faltantes(catalogo: dict, faltan: set[str], nits_lote: set[str]) -> None:
    """Por qué no aparece cada factura, para saber qué hacer con ella.

    Solo se miran las bases de la misma entidad (por el NIT) que las facturas
    halladas: la numeración HUS es una sola para todas las EPS, y que una
    factura caiga entre los números de la base de otra entidad no dice nada.
    """
    entradas = [
        e
        for e in catalogo["bases"].values()
        if not e.get("error")
        and not e.get("faltan_cols")
        and e.get("menor")
        and (not nits_lote or not e.get("nits") or nits_lote & set(e["nits"]))
    ]
    dentro: dict[str, list[str]] = {}
    huecos: dict[tuple[str, int, int], list[int]] = {}
    fuera: list[int] = []
    for f in sorted(faltan, key=int):
        n = int(f)
        cubren = [e for e in entradas if e["menor"] <= n <= e["mayor"]]
        de_verdad = [e for e in cubren if _hueco(e, n) is None]
        if de_verdad:
            nombres = [Path(e["ruta"]).name for e in de_verdad]
            if any(e.get("recortada") for e in de_verdad):
                nombres.append("(alguna está recortada)")
            dentro[f] = nombres
        elif cubren:
            e = cubren[0]
            antes, despues = _hueco(e, n) or (e["menor"], e["mayor"])
            huecos.setdefault((Path(e["ruta"]).name, antes, despues), []).append(n)
        else:
            fuera.append(n)
    if dentro:
        print(
            "\n  Caen donde la base SÍ trae facturas, pero estas no vienen. En DGH "
            "pueden estar a nombre de otra entidad, anuladas o refacturadas: hay "
            "que buscarlas en DGH por el número."
        )
        for f, nombres in dentro.items():
            print(f"    HUS{f}: debería estar en {', '.join(nombres)}")
    for (nombre, antes, despues), nums in huecos.items():
        print(
            f"\n  {nombre} salta de HUS{antes} a HUS{despues}: no trae ese tramo. Hay "
            f"que bajar de DGH ese rango. Facturas del lote en el hueco ({len(nums)}): "
            + ", ".join(f"HUS{n}" for n in nums[:40])
        )
    if fuera:
        # Se parten en tramos: antes de la base más vieja, entre bases y
        # después de la más nueva. Un solo rango de punta a punta no cabría en
        # un export de Excel.
        limites = sorted({x for e in entradas for x in (e["menor"], e["mayor"])})
        tramos: dict[int, list[int]] = {}
        for n in fuera:
            tramos.setdefault(bisect.bisect_left(limites, n), []).append(n)
        for nums in tramos.values():
            print(
                f"\n  Ninguna base del PC llega a estas {len(nums)} facturas: hay que "
                f"bajar de DGH el reporte SERVICIOS FACTURADOS que cubra de "
                f"HUS{nums[0]} a HUS{nums[-1]}."
            )
            print("    " + ", ".join(f"HUS{n}" for n in nums[:40]))


def leer_objetivo(args: argparse.Namespace) -> set[str] | None:
    if args.carpeta:
        carpeta = Path(args.carpeta.strip().strip('"'))
        if not carpeta.is_dir():
            sys.stderr.write(f"No existe la carpeta: {carpeta}\n")
            return None
        objetivo = facturas_de_carpeta(carpeta)
        print(f"Facturas leídas de la carpeta: {len(objetivo)}")
    elif args.lista:
        lista = Path(args.lista.strip().strip('"'))
        if not lista.is_file():
            sys.stderr.write(f"No existe la lista: {lista}\n")
            return None
        objetivo = {f for f in (nfact(x) for x in lista.read_text(errors="replace").split()) if f}
        print(f"Facturas leídas del TXT: {len(objetivo)}")
    elif args.facturas:
        objetivo = {f for f in (nfact(x) for x in args.facturas.split(",")) if f}
        print(f"Facturas indicadas: {len(objetivo)}")
    else:
        sys.stderr.write("Indica --carpeta, --lista o --facturas.\n")
        return None
    if not objetivo:
        sys.stderr.write("No encontré ninguna factura que buscar.\n")
        return None
    return objetivo


def salida_buscar(args: argparse.Namespace) -> Path:
    if args.salida:
        return Path(args.salida.strip().strip('"'))
    if args.lista:
        lista = Path(args.lista.strip().strip('"'))
        return lista.parent / f"BASE_DGH_{lista.stem}.xlsx"
    if args.carpeta:
        return Path(args.carpeta.strip().strip('"')) / "BASE_DGH_FILTRADA.xlsx"
    return Path.cwd() / "BASE_DGH_FILTRADA.xlsx"


def armar_salida(
    catalogo: dict,
    objetivo: set[str],
    leidas: dict[str, dict],
    orden_bases: list[str] | None = None,
    vigentes: set[str] | None = None,
) -> dict:
    """Junta las filas del lote, cada factura de su base, y la hoja ORIGEN."""
    asignacion, partidas, otras = elegir_bases(catalogo, objetivo, vigentes)
    por_base: dict[str, set[str]] = {}
    for f, clave in asignacion.items():
        por_base.setdefault(clave, set()).add(f)
    # A mano: en el orden en que se dieron las tandas. Con --buscar: primero
    # la base que aporta más facturas, que pone el encabezado.
    if orden_bases is not None:
        orden = [c for c in orden_bases if c in por_base]
    else:
        orden = sorted(por_base, key=lambda c: -len(por_base[c]))

    headers: list = []
    filas: list[list] = []
    origen: list[list] = []
    sin_leer: dict[str, str] = {}
    fallidas: set[str] = set()
    for clave in orden:
        e = catalogo["bases"][clave]
        suyas = por_base[clave]
        info = leidas.get(clave)
        if info is None:
            try:
                info = leer_base(Path(e["ruta"]), suyas)
            except Exception as exc:  # abierta en Excel, dañada, borrada
                info = {"error": f"{type(exc).__name__}: {exc}"}
        if info.get("error"):
            # No se cae la corrida: esas facturas se informan aparte.
            print(f"  *** No se pudo releer {Path(e['ruta']).name}: {info['error']}")
            fallidas.add(clave)
            for f in suyas:
                sin_leer[f] = Path(e["ruta"]).name
            continue
        if not headers:
            headers = list(info["headers"])
        mapa = alinear(info["headers"], headers)
        idx = info["idx_factura"]
        cuenta: dict[str, int] = {}
        for fila in info["filas"]:
            f = nfact(fila[idx]) if idx < len(fila) else None
            if f in suyas:
                filas.append(acomodar(fila, mapa))
                cuenta[f] = cuenta.get(f, 0) + 1
        p = Path(e["ruta"])
        for f in sorted(suyas, key=int):
            tambien = otras.get(f, [])
            origen.append(
                [
                    f"HUS{f}",
                    p.name,
                    str(p.parent),
                    _fecha(e),
                    cuenta.get(f, 0),
                    "; ".join(
                        f"{Path(catalogo['bases'][c]['ruta']).name} del "
                        f"{_fecha(catalogo['bases'][c])}"
                        for c, _igual in tambien
                    ),
                    ""
                    if not tambien
                    else ("SÍ" if all(igual for _c, igual in tambien) else "NO: REVISAR"),
                ]
            )
    distintas = sorted(
        (f for f, ts in otras.items() if f not in sin_leer and not all(i for _c, i in ts)),
        key=int,
    )
    return {
        "headers": headers,
        "filas": filas,
        "origen": origen,
        "asignacion": {f: c for f, c in asignacion.items() if f not in sin_leer},
        "por_base": por_base,
        "orden": orden,
        "partidas": partidas,
        "distintas": distintas,
        "sin_leer": sin_leer,
        "fallidas": fallidas,
    }


def informar(catalogo: dict, objetivo: set[str], res: dict) -> None:
    print("\n===== RESULTADO =====")
    for clave in res["orden"]:
        if clave in res["fallidas"]:
            continue
        nombre = Path(catalogo["bases"][clave]["ruta"]).name
        print(f"  {len(res['por_base'][clave]):>5} facturas de {nombre}")
    print(f"\n  Filas guardadas:      {len(res['filas']):,}")
    print(f"  Facturas encontradas: {len(res['asignacion'])} de {len(objetivo)}")
    if res["distintas"]:
        print(
            f"\n  *** OJO: {len(res['distintas'])} factura(s) vienen DISTINTAS (otros "
            "códigos u otros valores) en dos o más bases. Se tomó la del archivo con "
            "fecha más nueva, pero la fecha del archivo no siempre es la del export: "
            "una copia vieja guardada hace poco queda como nueva. Revise la hoja "
            "ORIGEN (columna «¿VIENE IGUAL EN LAS OTRAS?» = NO) antes de usar el "
            "archivo: " + ", ".join(f"HUS{f}" for f in res["distintas"][:30])
        )
    if res["partidas"]:
        print(
            "\n  *** OJO: estas facturas solo están al final de una base RECORTADA y "
            "pueden venir incompletas. Bájelas de DGH para confirmarlas: "
            + ", ".join(f"HUS{f}" for f in res["partidas"])
        )
    if res["sin_leer"]:
        print(
            f"\n  *** {len(res['sin_leer'])} factura(s) no salieron porque su base no se "
            "pudo abrir esta vez (¿abierta en Excel?). Ciérrela y vuelva a correr: "
            + ", ".join(f"HUS{f}" for f in sorted(res["sin_leer"], key=int)[:30])
        )


def _nits_del_lote(catalogo: dict, asignacion: dict[str, str]) -> set[str]:
    nits: set[str] = set()
    for clave in set(asignacion.values()):
        nits |= set(catalogo["bases"][clave].get("nits") or [])
    return nits


def main_buscar(args: argparse.Namespace) -> int:
    ruta_cat = Path(args.catalogo) if args.catalogo else ruta_catalogo_defecto()
    raices = [Path(r.strip().strip('"')) for r in (args.raiz or [])] or raices_defecto()
    if not raices:
        sys.stderr.write("No encontré Descargas, Escritorio ni Documentos. Usa --raiz.\n")
        return 2
    objetivo: set[str] = set()
    if not args.ver_catalogo:
        objetivo = leer_objetivo(args) or set()
        if not objetivo:
            return 2

    print("Buscando exports de DGH en:")
    for r in raices:
        print(f"  {r}")
    archivos = buscar_bases(raices)
    print(f"Bases DGH halladas: {len(archivos)}")
    catalogo = cargar_catalogo(ruta_cat)
    leidas = actualizar_catalogo(catalogo, archivos, objetivo, ruta_cat)
    mostrar_catalogo(catalogo, ruta_cat)
    if args.ver_catalogo:
        return 0

    # Solo las bases que están en las carpetas revisadas en esta corrida.
    vigentes = {_clave(p) for p in archivos}
    res = armar_salida(catalogo, objetivo, leidas, vigentes=vigentes)
    faltan = objetivo - set(res["asignacion"]) - set(res["sin_leer"])
    if not res["asignacion"]:
        print(f"\n  NINGUNA de las {len(objetivo)} facturas salió de las bases del PC.")
        if faltan:
            diagnosticar_faltantes(catalogo, faltan, set())
        print("\nNo se generó archivo: no hay nada que subir todavía.")
        return 1
    salida = escribir_salida(res["headers"], res["filas"], salida_buscar(args), res["origen"])
    if salida is None:
        return 2
    informar(catalogo, objetivo, res)
    if faltan:
        print(f"\n  NO están en ninguna base del PC ({len(faltan)}):")
        diagnosticar_faltantes(catalogo, faltan, _nits_del_lote(catalogo, res["asignacion"]))
    print(f"\nListo. Sube este archivo: {salida.resolve()}")
    return 0


def main_a_mano(args: argparse.Namespace) -> int:
    rutas = [Path(b.strip().strip('"')) for b in args.bases]
    faltantes = [r for r in rutas if not r.is_file()]
    if faltantes:
        for r in faltantes:
            sys.stderr.write(f"No existe la base: {r}\n")
        # Casi siempre es que el archivo todavía no se ha bajado de DGH, o que
        # el nombre no es el que se escribió. Mostramos qué Excel SÍ hay en esa
        # carpeta para no tener que ir a mirar.
        for carpeta in dict.fromkeys(r.parent for r in faltantes):
            sys.stderr.write(f"\nExcel que SÍ hay en {carpeta}:\n")
            if not carpeta.is_dir():
                sys.stderr.write("  (esa carpeta tampoco existe)\n")
                continue
            hallados = sorted(
                (x for x in carpeta.glob("*.xls*") if not x.name.startswith("~$")),
                key=lambda x: x.stat().st_mtime,
                reverse=True,
            )[:15]
            if not hallados:
                sys.stderr.write("  (ningún Excel en esa carpeta)\n")
            for x in hallados:
                mb = x.stat().st_size / (1024 * 1024)
                sys.stderr.write(f"  {x.name}   ({mb:,.1f} MB)\n")
        sys.stderr.write(
            "\nCopia el nombre EXACTO de la base que vas a usar. Si la base nueva no "
            "aparece en la lista, todavía no se ha bajado de DGH.\n"
            "O mejor: usa --buscar y el script la halla solo.\n"
        )
        return 2

    objetivo = leer_objetivo(args)
    if not objetivo:
        return 2

    # Cada tanda se lee una vez. Las filas repetidas DENTRO de una misma base
    # se conservan todas: el mismo medicamento dispensado varias veces en la
    # misma factura son servicios distintos que se pueden objetar. (Quitarlas
    # dejó 249 servicios sin cruzar en el lote de 1.573, contra 8
    # conservándolas.) Lo que no se hace es juntar la misma factura de dos
    # tandas: sale de una sola, igual que con --buscar.
    catalogo: dict = {"version": VERSION_CATALOGO, "bases": {}}
    leidas: dict[str, dict] = {}
    claves: list[str] = []
    resumen: list[tuple[str, int, int | None, int | None]] = []
    for ruta in rutas:
        clave = _clave(ruta)
        if clave in leidas:
            continue  # la misma base escrita dos veces
        huella = _huella(ruta) or [0, 0.0]
        info = leer_base(ruta, objetivo)
        if info.get("error"):
            sys.stderr.write(f"{ruta.name}: {info['error']}\n")
            return 2
        entrada = entrada_de(ruta, huella, info)
        entrada["faltan_cols"] = []  # a mano se usa igual: el aviso ya salió
        catalogo["bases"][clave] = entrada
        leidas[clave] = info
        claves.append(clave)
        resumen.append((ruta.name, info["total"], info["menor"], info["mayor"]))
        print(
            f"  Filas leídas: {info['total']:,} | facturas del lote halladas: "
            f"{len(info['encontradas'])}"
        )

    res = armar_salida(catalogo, objetivo, leidas, orden_bases=claves)
    salida = escribir_salida(
        res["headers"],
        res["filas"],
        Path(args.salida.strip().strip('"'))
        if args.salida
        else rutas[0].parent / "BASE_DGH_FILTRADA.xlsx",
        res["origen"],
    )
    if salida is None:
        return 2

    print("\n===== RESUMEN =====")
    for (nombre, total, menor, mayor), clave in zip(resumen, claves):
        rango = f"HUS{menor} a HUS{mayor}" if menor and mayor else "sin facturas legibles"
        aporta = len(res["por_base"].get(clave, ()))
        print(f"  {nombre}")
        print(f"     filas: {total:,} | va de {rango} | aportó {aporta:,} facturas")
        if total >= CERCA_DEL_TOPE:
            print(
                f"     *** OJO: esta base trae {total:,} filas y el tope de Excel es "
                f"{TOPE_EXCEL:,}. Es casi seguro que el export salió RECORTADO y le "
                "faltan facturas. Bájala de DGH por partes (por rango de fechas)."
            )
    informar(catalogo, objetivo, res)
    dobles = len([f for f in res["origen"] if f[5]])
    if dobles:
        print(
            f"\n  {dobles} factura(s) venían en más de una tanda: se tomó cada una de "
            "una sola (la del archivo más nuevo), para no duplicar servicios."
        )

    faltan = objetivo - set(res["asignacion"])
    if faltan:
        print(f"\n  NO están en la(s) base(s) ({len(faltan)}):")
        ordenadas = sorted(faltan, key=int)
        print("  " + ", ".join("HUS" + f for f in ordenadas[:40]))
        if len(ordenadas) > 40:
            print(f"  ... y {len(ordenadas) - 40} más.")
        mayor_base = max((m for _, _, _, m in resumen if m), default=None)
        menor_falta = int(ordenadas[0])
        if mayor_base and menor_falta > mayor_base:
            print(
                f"\n  *** La base más nueva llega hasta HUS{mayor_base} y la factura que "
                f"falta más antigua es HUS{menor_falta}: la base está DESACTUALIZADA. "
                "Baja de DGH un export nuevo que cubra esas fechas."
            )
        print(
            "  (Con --buscar el script revisa TODAS las bases del PC y dice por qué falta cada una.)"
        )
    print(f"\nListo. Sube este archivo: {salida.resolve()}")
    return 0


# El robot se presenta como navegador: Cloudflare corta con 403 a «Python-urllib»
# (lo mismo que el agente del PC, tools/agente_bots_hus.py).
UA_ROBOT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FiltrarBaseDGH/1"


def _motor_y_llave() -> tuple[str, str]:
    """La dirección del motor y la llave del agente: se las da el agente del PC."""
    url = (os.environ.get("MOTOR_URL") or os.environ.get("MOTOR_GLOSAS_URL") or "").rstrip("/")
    return url, (os.environ.get("AGENTE_LOTES_TOKEN") or "").strip()


def _al_motor(ruta: str, datos: bytes | None = None, tipo: str = "") -> bytes:
    url, llave = _motor_y_llave()
    if not url or not llave:
        raise RuntimeError(
            "con --proceso el robot corre desde la página del motor (el agente del PC le da "
            "la dirección y la llave). Desde la consola, use --lista."
        )
    cabeceras = {"X-Agente-Token": llave, "User-Agent": UA_ROBOT}
    if tipo:
        cabeceras["Content-Type"] = tipo
    peticion = urllib.request.Request(
        url + ruta, data=datos, method="POST" if datos is not None else "GET", headers=cabeceras
    )
    with urllib.request.urlopen(peticion, timeout=300) as r:
        return r.read()


def carpeta_del_paquete(proceso: int) -> Path:
    """Dónde deja el robot, en el PC, la lista y la base de un paquete."""
    return ruta_catalogo_defecto().parent / "paquetes" / f"proceso {int(proceso)}"


def subir_base_al_motor(proceso: int, base: Path) -> None:
    frontera = uuid.uuid4().hex
    cuerpo = (
        (
            f'--{frontera}\r\nContent-Disposition: form-data; name="archivo"; '
            f'filename="{base.name}"\r\n'
            "Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            "\r\n\r\n"
        ).encode("utf-8")
        + base.read_bytes()
        + f"\r\n--{frontera}--\r\n".encode("utf-8")
    )
    _al_motor(
        f"/entrada-unica/agente/procesos/{int(proceso)}/base-dgh",
        cuerpo,
        f"multipart/form-data; boundary={frontera}",
    )


def main_proceso(args: argparse.Namespace) -> int:
    """--buscar --proceso N: la lista sale del motor y la base vuelve al motor."""
    try:
        texto = _al_motor(f"/entrada-unica/agente/procesos/{int(args.proceso)}/facturas")
    except (RuntimeError, urllib.error.URLError, OSError) as e:
        sys.stderr.write(
            f"No pude bajar del motor la lista de facturas del proceso {args.proceso}: {e}\n"
        )
        return 2
    carpeta = carpeta_del_paquete(args.proceso)
    carpeta.mkdir(parents=True, exist_ok=True)
    lista = carpeta / "FACTURAS DEL PAQUETE.txt"
    lista.write_bytes(texto)
    args.lista = str(lista)
    args.salida = args.salida or str(carpeta / f"BASE DGH DEL PROCESO {int(args.proceso)}.xlsx")
    salida = Path(args.salida)
    if salida.exists():
        salida.unlink()  # que no se suba la de una corrida anterior
    codigo = main_buscar(args)
    if codigo != 0:
        return codigo
    try:
        subir_base_al_motor(args.proceso, salida)
    except (RuntimeError, urllib.error.URLError, OSError) as e:
        sys.stderr.write(
            f"La base quedó en {salida}, pero no pude subirla al motor ({e}). Súbala en la "
            "página del paquete.\n"
        )
        return 3
    print("\nLa base ya está en el motor: el paquete arma los OBJECIONES para DGH.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Recorta la base DGH a las facturas de un lote.")
    p.add_argument(
        "bases",
        nargs="*",
        help="Ruta(s) de SERVICIOS FACTURADOS COOSALUD DGH.xlsx (varias si bajaste por tandas). "
        "No hace falta con --buscar.",
    )
    p.add_argument("--carpeta", default=None, help='Carpeta "CARGUE MASIVO COOSALUD" del lote.')
    p.add_argument("--lista", default=None, help="TXT con una factura por línea.")
    p.add_argument("--facturas", default=None, help="Facturas separadas por coma.")
    p.add_argument("--salida", default=None, help="Xlsx de salida. Def: BASE_DGH_FILTRADA.xlsx")
    p.add_argument(
        "--buscar",
        action="store_true",
        help="Buscar solo las bases DGH en el PC (Descargas, Escritorio, Documentos).",
    )
    p.add_argument(
        "--ver-catalogo",
        action="store_true",
        help="Solo mostrar qué bases DGH conoce el PC y qué rango trae cada una.",
    )
    p.add_argument(
        "--raiz",
        action="append",
        default=None,
        metavar="CARPETA",
        help="Con --buscar: carpeta donde buscar en vez de las de siempre (repetible).",
    )
    p.add_argument(
        "--catalogo",
        default=None,
        help="Con --buscar: archivo de la memoria. Def: %%LOCALAPPDATA%%\\MotorGlosas\\catalogo_bases_dgh.json",
    )
    p.add_argument(
        "--proceso",
        type=int,
        default=None,
        help="Con --buscar: el número del paquete de COOSALUD en «Subir Excel». La lista de "
        "facturas sale del motor y la base que se arme se le sube al motor. Lo pone la "
        "página del paquete; el agente del PC le da la dirección y la llave del motor.",
    )
    args = p.parse_args(argv)

    if args.proceso is not None:
        if not args.buscar or args.carpeta or args.lista or args.facturas or args.bases:
            sys.stderr.write(
                "--proceso va solo con --buscar: la lista de facturas sale del motor.\n"
            )
            return 2
        return main_proceso(args)
    if args.buscar or args.ver_catalogo:
        if args.bases:
            sys.stderr.write("Con --buscar no se escriben las bases: el script las halla solo.\n")
            return 2
        return main_buscar(args)
    if not args.bases:
        sys.stderr.write(
            "Indica la(s) base(s) DGH, o usa --buscar para que el script las halle en el PC.\n"
        )
        return 2
    return main_a_mano(args)


if __name__ == "__main__":
    sys.exit(main())
