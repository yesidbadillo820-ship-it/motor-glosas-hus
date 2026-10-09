"""filtrar_base_dgh.py — Recorta la base DGH a las facturas de un lote.

La base "SERVICIOS FACTURADOS COOSALUD DGH.xlsx" pesa 70 MB y no se puede
mover fácilmente (correo, chat, etc.). Este script deja solo las filas de las
facturas que se están trabajando, y el archivo resultante pesa unos pocos KB.

LO NORMAL (desde el 09-10-2026): que el script busque solo las bases en el PC.

    py tools\\filtrar_base_dgh.py --buscar --lista "D:\\...\\FACTURAS DEL LOTE.txt"

Con --buscar no hay que decirle cuál base usar ni dónde está. Recorre
Descargas, Escritorio y Documentos (con sus subcarpetas) buscando los exports
de DGH ("DGReport*.xlsx", "*SERVICIOS*FACTURADOS*.xlsx"), y de cada factura
toma las filas de la base MÁS NUEVA que la trae completa. Así nunca se
mezclan dos exports de fechas distintas de la misma factura.

El PC guarda la memoria de qué facturas trae cada base en un archivo propio
(%LOCALAPPDATA%\\MotorGlosas\\catalogo_bases_dgh.json). La primera vez lee
cada base entera, y eso tarda unos minutos por base. Después solo vuelve a
leer las bases nuevas o las que cambiaron. La memoria vive en el PC y no en el
chat, porque los archivos que se suben a un chat no quedan para el siguiente.
Ver solo qué bases conoce el PC y qué rango trae cada una:

    py tools\\filtrar_base_dgh.py --ver-catalogo

También se le pueden dar las bases a mano (VARIAS si se bajaron por tandas).
Un Excel no puede tener más de 1.048.576 filas, así que cuando la base
completa no cabe hay que bajarla de DGH por partes (por rango de fechas) y
pasarlas todas aquí: el script las lee en orden y junta lo que encuentra en
cada una.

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
--lista, el archivo sale junto a la lista con el nombre BASE_DGH_<lista>.xlsx,
y trae una segunda hoja, ORIGEN, que dice de qué base salió cada factura.

Al final avisa si una base viene recortada (llegó al tope de filas de Excel) y
en qué rango de facturas va cada base, que es la causa típica de que "no
aparezcan" facturas nuevas: la base es vieja y no las trae todavía.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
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
VERSION_CATALOGO = 1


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
                "librería para leerlo. Corre:  py -m pip install pyxlsb\n"
                "  (o guárdala como .xlsx desde Excel: Archivo > Guardar como)"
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


def leer_base(base: Path, objetivo: set[str]) -> dict:
    """Lee una base DGH y devuelve las filas de las facturas buscadas.

    Además informa cuántas filas trae, entre qué facturas va, TODAS las
    facturas que trae (para la memoria del PC) y cuál quedó en la última fila
    (si la base salió recortada, esa factura puede venir partida).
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
                headers, idx = fila, pos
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

        faltan_cols = [c for c in COLS_SERVICIOS_MINIMAS if c not in {norm(h) for h in headers}]
        if faltan_cols:
            print(
                "  *** OJO: a este archivo le faltan columnas del detalle de "
                f"servicios ({', '.join(faltan_cols)}). Parece otro reporte, no la "
                "base SERVICIOS FACTURADOS: sirve para consultar, pero el "
                "consolidador no puede armar el OBJECIONES con él."
            )

        filas: list[list] = []
        encontradas: set[str] = set()
        todas: set[str] = set()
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
            todas.add(f)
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
            "todas": todas,
            "ultima": ultima,
            "faltan_cols": faltan_cols,
            "idx_factura": idx,
            "total": total,
            "menor": menor,
            "mayor": mayor,
        }


def alinear(headers_origen: list, headers_destino: list) -> list[int | None]:
    """Para cada columna del destino, en qué posición viene en el origen.

    Dos exports de DGH no traen siempre las columnas en el mismo orden. Pegar
    las filas de la segunda base debajo del encabezado de la primera, tal como
    vienen, corre los datos de columna sin que nadie lo note. Por eso se
    acomodan por el NOMBRE de la columna.
    """
    # Si un nombre se repite, la segunda vez que aparece en el destino toma la
    # segunda vez que aparece en el origen: así la base de la que sale el
    # encabezado queda idéntica, aunque traiga columnas con el mismo nombre.
    pos: dict[str, list[int]] = {}
    for i, h in enumerate(headers_origen):
        pos.setdefault(norm(h), []).append(i)
    usadas: Counter[str] = Counter()
    mapa: list[int | None] = []
    for h in headers_destino:
        clave = norm(h)
        lugares = pos.get(clave, [])
        mapa.append(lugares[usadas[clave]] if usadas[clave] < len(lugares) else None)
        usadas[clave] += 1
    return mapa


def acomodar(fila: list, mapa: list[int | None]) -> list:
    return [fila[i] if i is not None and i < len(fila) else None for i in mapa]


def escribir_salida(
    headers: list, filas: list[list], salida: Path, origen: list[list] | None = None
) -> Path:
    """Guarda la base filtrada. La hoja BASE va primero: es la que leen los bots."""
    out = openpyxl.Workbook()
    wo = out.active
    wo.title = "BASE"
    wo.append(list(headers))
    for fila in filas:
        wo.append(fila)
    if origen:
        wh = out.create_sheet("ORIGEN")
        wh.append(["FACTURA", "BASE DE DONDE SALIÓ", "CARPETA", "FECHA DEL ARCHIVO", "FILAS"])
        for fila in origen:
            wh.append(fila)
    try:
        out.save(salida)
    except Exception:
        salida = Path.cwd() / salida.name
        out.save(salida)
    return salida


# --- Memoria del PC: qué facturas trae cada base ------------------------------


def ruta_catalogo_defecto() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    raiz = Path(base) / "MotorGlosas" if base else Path.home() / ".motor_glosas"
    return raiz / "catalogo_bases_dgh.json"


def raices_defecto() -> list[Path]:
    """Dónde se guardan las bases en el PC de cartera (las que existan)."""
    casa = Path.home()
    nombres = ("Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos")
    candidatas = [casa / n for n in nombres]
    candidatas += [casa / "OneDrive" / n for n in nombres]
    candidatas += [Path(r"D:\USUARIO CARTERA") / n for n in ("Downloads", "Desktop", "Documents")]
    unicas: dict[str, Path] = {}
    for c in candidatas:
        if c.is_dir():
            unicas.setdefault(_clave(c), c)
    return list(unicas.values())


def _clave(p: Path) -> str:
    return os.path.normcase(os.path.realpath(p))


def es_base_dgh(p: Path) -> bool:
    nombre = p.name.lower()
    if nombre.startswith(("~$", ".")) or p.suffix.lower() not in EXTENSIONES_BASE:
        return False
    if not any(
        fnmatch(nombre, patron + ext) for patron in PATRONES_BASE for ext in EXTENSIONES_BASE
    ):
        return False
    if RE_COPIA_DE_LOTE.search(p.stem):
        return False
    return not any(parte.lower() in CARPETAS_DERIVADAS for parte in p.parent.parts)


def buscar_bases(raices: list[Path]) -> list[Path]:
    """Exports de DGH en las carpetas dadas y en todas sus subcarpetas."""
    halladas: dict[str, Path] = {}
    for raiz in raices:
        if raiz.is_file():
            if es_base_dgh(raiz):
                halladas.setdefault(_clave(raiz), raiz)
            continue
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
    return sorted(halladas.values(), key=lambda p: str(p).lower())


def cargar_catalogo(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": VERSION_CATALOGO, "bases": {}}
    if not isinstance(datos, dict) or datos.get("version") != VERSION_CATALOGO:
        return {"version": VERSION_CATALOGO, "bases": {}}
    datos.setdefault("bases", {})
    return datos


def guardar_catalogo(ruta: Path, catalogo: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(catalogo, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, ruta)


def _huella(p: Path) -> tuple[int, float]:
    st = p.stat()
    return st.st_size, round(st.st_mtime, 3)


def actualizar_catalogo(
    catalogo: dict, archivos: list[Path], objetivo: set[str], ruta_catalogo: Path
) -> dict[str, dict]:
    """Lee las bases nuevas o cambiadas y las anota en la memoria.

    Devuelve lo leído en esta pasada (clave -> info de leer_base), para no
    volver a abrir una base de un millón de filas solo para sacar las del lote.
    La memoria se guarda después de CADA base: si la corrida se corta, lo ya
    leído no se pierde.
    """
    vistas = {_clave(p): p for p in archivos}
    bases = catalogo["bases"]
    idas = [c for c in bases if c not in vistas]
    for clave in idas:
        del bases[clave]  # el archivo ya no está en el PC
    if idas:
        guardar_catalogo(ruta_catalogo, catalogo)

    pendientes = [
        (clave, p)
        for clave, p in vistas.items()
        if bases.get(clave, {}).get("huella") != list(_huella(p))
    ]
    if pendientes:
        mb = sum(p.stat().st_size for _, p in pendientes) / (1024 * 1024)
        print(
            f"\nHay {len(pendientes)} base(s) DGH nuevas o cambiadas por leer "
            f"({mb:,.0f} MB). Cada una tarda unos minutos; después quedan en la "
            "memoria del PC y no se vuelven a leer."
        )
    leidas: dict[str, dict] = {}
    for clave, p in pendientes:
        try:
            info = leer_base(p, objetivo)
        except Exception as exc:  # archivo abierto en Excel, dañado, formato raro
            info = {"error": f"{type(exc).__name__}: {exc}"}
        entrada: dict = {"ruta": str(p), "huella": list(_huella(p))}
        if info.get("error"):
            print(f"  *** No se pudo leer {p.name}: {info['error']}")
            entrada["error"] = info["error"]
        else:
            recortada = info["total"] >= CERCA_DEL_TOPE
            entrada.update(
                {
                    "filas": info["total"],
                    "menor": info["menor"],
                    "mayor": info["mayor"],
                    "recortada": recortada,
                    "cortada": info["ultima"] if recortada else None,
                    "faltan_cols": info["faltan_cols"],
                    "facturas": sorted(int(f) for f in info["todas"]),
                }
            )
            leidas[clave] = info
        bases[clave] = entrada
        guardar_catalogo(ruta_catalogo, catalogo)
    return leidas


def elegir_bases(catalogo: dict, objetivo: set[str]) -> tuple[dict[str, str], list[str]]:
    """De qué base sale cada factura: la MÁS NUEVA que la trae completa.

    Una factura se toma de UNA sola base. Si dos exports de fechas distintas
    traen la misma factura, sus filas no son idénticas (el saldo cambia) y
    juntarlas duplicaría los servicios. La factura de la última fila de una
    base recortada puede venir partida: solo se toma de ahí si ninguna otra
    base la trae, y se avisa.
    """
    usables = [
        (clave, e)
        for clave, e in catalogo["bases"].items()
        if not e.get("error") and not e.get("faltan_cols")
    ]
    usables.sort(key=lambda ce: ce[1]["huella"][1], reverse=True)
    conjuntos = {clave: set(e["facturas"]) for clave, e in usables}
    asignacion: dict[str, str] = {}
    partidas: list[str] = []
    for f in sorted(objetivo, key=int):
        n = int(f)
        completas = [c for c, e in usables if n in conjuntos[c] and e.get("cortada") != f]
        if completas:
            asignacion[f] = completas[0]
            continue
        cortadas = [c for c, e in usables if n in conjuntos[c]]
        if cortadas:
            asignacion[f] = cortadas[0]
            partidas.append(f)
    return asignacion, partidas


def _fecha(e: dict) -> str:
    return datetime.fromtimestamp(e["huella"][1]).strftime("%d-%m-%Y")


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
            print(f"     NO se pudo leer: {e['error']}")
            continue
        rango = f"HUS{e['menor']} a HUS{e['mayor']}" if e.get("menor") else "sin facturas"
        print(
            f"     archivo del {_fecha(e)} · {e['filas']:,} filas · "
            f"{len(e['facturas']):,} facturas · va de {rango}"
        )
        if e.get("faltan_cols"):
            print(f"     no es la base de servicios (le faltan {', '.join(e['faltan_cols'])})")
        if e.get("recortada"):
            print("     *** RECORTADA: llegó al tope de filas de Excel, le faltan facturas.")


def diagnosticar_faltantes(catalogo: dict, faltan: set[str]) -> None:
    """Por qué no aparece cada factura, para saber qué hacer con ella."""
    entradas = [
        e
        for e in catalogo["bases"].values()
        if not e.get("error") and not e.get("faltan_cols") and e.get("menor")
    ]
    dentro: dict[str, list[str]] = {}
    fuera: list[int] = []
    for f in sorted(faltan, key=int):
        n = int(f)
        cubren = [e for e in entradas if e["menor"] <= n <= e["mayor"]]
        if cubren:
            nombres = [Path(e["ruta"]).name for e in cubren]
            if any(e.get("recortada") for e in cubren):
                nombres.append("(alguna está recortada)")
            dentro[f] = nombres
        else:
            fuera.append(n)
    if dentro:
        print(
            "\n  Caen dentro del rango de alguna base pero NO vienen en ella. En DGH "
            "pueden estar a nombre de otra entidad, anuladas o refacturadas: hay que "
            "buscarlas en DGH por el número."
        )
        for f, nombres in dentro.items():
            print(f"    HUS{f}: dentro de {', '.join(nombres)}")
    if fuera:
        print(
            f"\n  Ninguna base del PC llega a estas {len(fuera)} facturas: hay que bajar "
            f"de DGH el reporte SERVICIOS FACTURADOS que cubra de HUS{fuera[0]} a HUS{fuera[-1]}."
        )
        print("    " + ", ".join(f"HUS{n}" for n in fuera[:40]))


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

    asignacion, partidas = elegir_bases(catalogo, objetivo)
    if not asignacion:
        print(f"\n  NINGUNA de las {len(objetivo)} facturas está en las bases del PC.")
        diagnosticar_faltantes(catalogo, objetivo)
        print("\nNo se generó archivo: no hay nada que subir todavía.")
        return 1
    por_base: dict[str, set[str]] = {}
    for f, clave in asignacion.items():
        por_base.setdefault(clave, set()).add(f)
    # La base que aporta más facturas pone el encabezado; las demás se acomodan.
    orden = sorted(por_base, key=lambda c: -len(por_base[c]))

    headers: list = []
    filas: list[list] = []
    origen: list[list] = []
    for clave in orden:
        e = catalogo["bases"][clave]
        suyas = por_base[clave]
        info = leidas.get(clave)
        if info is None:
            try:
                info = leer_base(Path(e["ruta"]), suyas)
            except Exception as exc:  # abierta en Excel, dañada, formato raro
                info = {"error": f"{type(exc).__name__}: {exc}"}
            if info.get("error"):
                sys.stderr.write(f"{Path(e['ruta']).name}: {info['error']}\n")
                return 2
        if not headers:
            headers = list(info["headers"])
        mapa = alinear(info["headers"], headers)
        idx = info["idx_factura"]
        cuenta: Counter[str] = Counter()
        for fila in info["filas"]:
            f = nfact(fila[idx]) if idx < len(fila) else None
            if f in suyas:
                filas.append(acomodar(fila, mapa))
                cuenta[f] += 1
        p = Path(e["ruta"])
        for f in sorted(suyas, key=int):
            origen.append([f"HUS{f}", p.name, str(p.parent), _fecha(e), cuenta[f]])

    salida = escribir_salida(headers, filas, salida_buscar(args), origen)

    print("\n===== RESULTADO =====")
    for clave in orden:
        print(
            f"  {len(por_base[clave]):>5} facturas de {Path(catalogo['bases'][clave]['ruta']).name}"
        )
    print(f"\n  Filas guardadas:      {len(filas):,}")
    print(f"  Facturas encontradas: {len(asignacion)} de {len(objetivo)}")
    if partidas:
        print(
            "\n  *** OJO: estas facturas solo están al final de una base RECORTADA y "
            "pueden venir incompletas. Bájelas de DGH para confirmarlas: "
            + ", ".join(f"HUS{f}" for f in partidas)
        )
    faltan = objetivo - set(asignacion)
    if faltan:
        print(f"\n  NO están en ninguna base del PC ({len(faltan)}):")
        diagnosticar_faltantes(catalogo, faltan)
    print(f"\nListo. Sube este archivo: {salida.resolve()}")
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
    args = p.parse_args(argv)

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

    headers: list = []
    # Cuántas copias de cada fila llevamos guardadas. OJO: una base DGH SÍ trae
    # filas idénticas de verdad (el mismo medicamento dispensado varias veces en
    # la misma factura), y cada una es un servicio distinto que se puede objetar.
    # Por eso NO se quitan las repetidas dentro de un mismo archivo: solo se
    # descarta lo que ya venía en una tanda anterior, comparando cuántas veces
    # aparece en cada una. (Quitarlas todas dejó 249 servicios sin cruzar en el
    # lote de 1.573, contra 8 conservándolas.)
    llevadas: Counter[tuple] = Counter()
    todas_filas: list[list] = []
    encontradas: set[str] = set()
    resumen: list[tuple[str, int, int | None, int | None, int]] = []

    for ruta in rutas:
        info = leer_base(ruta, objetivo)
        if info.get("error"):
            sys.stderr.write(f"{ruta.name}: {info['error']}\n")
            return 2
        if not headers:
            headers = info["headers"]
        mapa = alinear(info["headers"], headers)
        nuevas = 0
        filas_tanda = [acomodar(f, mapa) for f in info["filas"]]
        de_esta = Counter(tuple(f) for f in filas_tanda)
        for fila in filas_tanda:
            clave = tuple(fila)
            if llevadas[clave] >= de_esta[clave]:
                continue  # esta tanda no aporta más copias que las que ya hay
            llevadas[clave] += 1
            todas_filas.append(fila)
            nuevas += 1
        encontradas |= info["encontradas"]
        resumen.append((ruta.name, info["total"], info["menor"], info["mayor"], nuevas))
        print(
            f"  Filas leídas: {info['total']:,} | facturas del lote halladas: "
            f"{len(info['encontradas'])} | filas nuevas guardadas: {nuevas:,}"
        )

    salida = escribir_salida(
        headers,
        todas_filas,
        Path(args.salida.strip().strip('"'))
        if args.salida
        else rutas[0].parent / "BASE_DGH_FILTRADA.xlsx",
    )

    print("\n===== RESUMEN =====")
    for nombre, total, menor, mayor, nuevas in resumen:
        rango = f"HUS{menor} a HUS{mayor}" if menor and mayor else "sin facturas legibles"
        print(f"  {nombre}")
        print(f"     filas: {total:,} | va de {rango} | aportó {nuevas:,} filas")
        if total >= CERCA_DEL_TOPE:
            print(
                f"     *** OJO: esta base trae {total:,} filas y el tope de Excel es "
                f"{TOPE_EXCEL:,}. Es casi seguro que el export salió RECORTADO y le "
                "faltan facturas. Bájala de DGH por partes (por rango de fechas)."
            )
    print(f"\n  Filas guardadas:      {len(todas_filas):,}")
    print(f"  Facturas encontradas: {len(encontradas)} de {len(objetivo)}")

    faltan = objetivo - encontradas
    if faltan:
        print(f"\n  NO están en la(s) base(s) ({len(faltan)}):")
        ordenadas = sorted(faltan, key=int)
        print("  " + ", ".join("HUS" + f for f in ordenadas[:40]))
        if len(ordenadas) > 40:
            print(f"  ... y {len(ordenadas) - 40} más.")
        mayor_base = max((m for _, _, _, m, _ in resumen if m), default=None)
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


if __name__ == "__main__":
    sys.exit(main())
