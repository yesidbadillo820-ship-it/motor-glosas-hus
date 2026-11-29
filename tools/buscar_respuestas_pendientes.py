"""buscar_respuestas_pendientes.py — arma el Excel de las glosas que faltan.

El verificador de COOSALUD deja una lista de facturas que siguen esperando
respuesta en el portal. Para contestarlas, el bot necesita el Excel con la
respuesta de CADA glosa — y esas respuestas ya existen: están en los
consolidados de los lotes viejos, repartidos en decenas de carpetas.

Este bot recorre esas carpetas, lee cada consolidado y arma UN solo Excel con
las glosas de las facturas pendientes, listo para pasárselo al robot:

    py tools\\buscar_respuestas_pendientes.py ^
        --pendientes "D:\\...\\PENDIENTES_OTROS_LOTES.txt" ^
        --buscar     "D:\\USUARIO CARTERA\\Desktop" ^
        --buscar     "D:\\USUARIO CARTERA\\Documents" ^
        --salida     "D:\\...\\RESPUESTAS PENDIENTES.xlsx"

    py tools\\responder_glosas_coosalud.py --excel "...\\RESPUESTAS PENDIENTES.xlsx" ^
        --hoja BASE --todas

Dice, archivo por archivo, cuántas facturas pendientes cubre, y al final
**nombra las que no encontró en ninguno**: de esas hay que bajar el export del
portal, porque su respuesta no está escrita en ninguna parte.

Si una glosa aparece en dos consolidados manda la del archivo más nuevo.

DEPENDENCIAS: py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import logging
import sys
from fnmatch import fnmatch
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

logger = logging.getLogger("buscar_respuestas_pendientes")

try:
    import openpyxl
except ImportError:
    sys.stderr.write("ERROR: falta openpyxl. py -m pip install openpyxl\n")
    sys.exit(2)

try:
    from responder_glosas_coosalud import COLUMNAS, _norm_header
except ImportError:
    sys.stderr.write(
        "ERROR: falta responder_glosas_coosalud.py en la misma carpeta que este script.\n"
    )
    sys.exit(1)

PATRONES_DEFECTO: tuple[str, ...] = ("*RESPUESTAS*GLOSAS*.xlsx",)

# Columnas que el bot NO necesita pero al auditor le sirven para revisar.
# Se copian si el consolidado las trae; si no, salen vacías.
OPCIONALES: tuple[tuple[str, set[str]], ...] = (
    ("codigo_glosa", {"CODIGO_GLOSA", "CODIGO GLOSA"}),
    ("valor_total_glosa", {"VALOR_TOTAL_GLOSA", "VALOR TOTAL GLOSA"}),
    ("fecha_glosa", {"FECHA_GLOSA", "FECHA GLOSA"}),
    ("EXTEMPORANEA", {"EXTEMPORANEA"}),
)
# Orden de la hoja BASE que sale. Los nombres son los que acepta el bot.
COLS_SALIDA: tuple[str, ...] = (
    "id_glosa",
    "numero_factura",
    "tipo_glosa",
    "codigo_glosa",
    "valor_total_glosa",
    "fecha_glosa",
    "EXTEMPORANEA",
    "COD RESPUESTA GLOSA",
    "OBSERVACION RTA GLOSA",
    "ORIGEN",
)
# De la clave interna de COLUMNAS al nombre que sale en la hoja.
_SALIDA_DE_CLAVE = {
    "id_glosa": "id_glosa",
    "factura": "numero_factura",
    "tipo": "tipo_glosa",
    "cod_rta": "COD RESPUESTA GLOSA",
    "obs_rta": "OBSERVACION RTA GLOSA",
}


def norm_factura(s: object) -> str:
    """HUS0000546717 / HUS546717 / 546717 -> HUS546717."""
    txt = str(s or "").strip().upper()
    digitos = "".join(c for c in txt if c.isdigit())
    return f"HUS{int(digitos)}" if digitos else txt


def leer_pendientes(ruta: Path) -> list[str]:
    """Facturas pendientes, una por línea (se ignoran vacías y repetidas)."""
    vistas: list[str] = []
    for linea in ruta.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        f = norm_factura(linea)
        if f and f not in vistas:
            vistas.append(f)
    if not vistas:
        raise ValueError(f"{ruta} no tiene ninguna factura.")
    return vistas


def candidatos(carpetas: list[Path], patrones: tuple[str, ...]) -> tuple[list[Path], int]:
    """Consolidados a revisar, del más nuevo al más viejo (gana el más nuevo).

    El mismo consolidado suele estar copiado en Desktop, en Downloads y en
    ORGANIZADO. Leerlo tres veces es tiempo regalado —y estos archivos llegan a
    30.000 filas—, así que las copias idénticas (mismo nombre y mismo tamaño)
    se cuentan una sola vez. Devuelve (archivos, copias omitidas).
    """
    hallados: dict[str, Path] = {}
    for carpeta in carpetas:
        if not carpeta.is_dir():
            logger.warning(f"  no existe (se omite): {carpeta}")
            continue
        for p in carpeta.rglob("*.xlsx"):
            if p.name.startswith(("~$", ".")):
                continue
            if any(fnmatch(p.name.lower(), pat.lower()) for pat in patrones):
                hallados.setdefault(str(p).casefold(), p)
    unicos: dict[tuple[str, int], Path] = {}
    copias = 0
    for p in sorted(hallados.values(), key=lambda q: q.stat().st_mtime, reverse=True):
        try:
            clave = (p.name.casefold(), p.stat().st_size)
        except OSError:
            continue  # adorno: un archivo que se borró mientras se miraba se salta
        if clave in unicos:
            copias += 1
            continue
        unicos[clave] = p
    return list(unicos.values()), copias


def _hoja(wb, nombre: str):
    """La hoja pedida, tolerante a mayúsculas y espacios ('BASE ' vale)."""
    if nombre in wb.sheetnames:
        return wb[nombre]
    objetivo = nombre.strip().casefold()
    real = next((s for s in wb.sheetnames if s.strip().casefold() == objetivo), None)
    return wb[real] if real else None


def cosechar(path: Path, objetivo: set[str], hoja: str) -> tuple[list[dict], str]:
    """Filas de las facturas pendientes que trae este consolidado.

    Devuelve (filas, error). Si el archivo no es un consolidado de respuestas
    —le falta alguna columna, no tiene la hoja, está dañado— vuelve con el
    motivo y sin filas: un archivo malo no puede tumbar la corrida.
    """
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:
        return [], f"{type(exc).__name__}: {exc}"
    try:
        ws = _hoja(wb, hoja)
        if ws is None:
            return [], f"no tiene la hoja '{hoja}' (hojas: {', '.join(wb.sheetnames)})"
        ws.reset_dimensions()
        it = ws.iter_rows(values_only=True)
        cabeceras = [_norm_header(str(h or "")) for h in next(it, [])]
        idx: dict[str, int] = {}
        for clave, opciones in COLUMNAS.items():
            pos = next((i for i, h in enumerate(cabeceras) if h in opciones), None)
            if pos is None:
                return [], f"le falta la columna '{clave}' (no es un consolidado de respuestas)"
            idx[clave] = pos
        opc: dict[str, int | None] = {
            nombre: next((i for i, h in enumerate(cabeceras) if h in alias), None)
            for nombre, alias in OPCIONALES
        }

        def celda(fila, pos):
            return fila[pos] if pos is not None and pos < len(fila) else None

        filas: list[dict] = []
        for fila in it:
            if fila is None:
                continue
            factura = norm_factura(celda(fila, idx["factura"]))
            if factura not in objetivo:
                continue
            id_glosa = str(celda(fila, idx["id_glosa"]) or "").strip()
            if not id_glosa:
                continue
            reg = {salida: celda(fila, idx[clave]) for clave, salida in _SALIDA_DE_CLAVE.items()}
            reg["numero_factura"] = factura
            reg["id_glosa"] = id_glosa
            for nombre, pos in opc.items():
                reg[nombre] = celda(fila, pos)
            reg["ORIGEN"] = path.name
            filas.append(reg)
        return filas, ""
    except Exception as exc:
        return [], f"{type(exc).__name__}: {exc}"
    finally:
        wb.close()


def escribir(salida: Path, filas: list[dict]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BASE"
    ws.append(list(COLS_SALIDA))
    for reg in filas:
        ws.append([reg.get(c) for c in COLS_SALIDA])
    ws.freeze_panes = "A2"
    anchos = {
        "A": 13,
        "B": 15,
        "C": 15,
        "D": 13,
        "E": 15,
        "F": 20,
        "G": 14,
        "H": 46,
        "I": 60,
        "J": 40,
    }
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w
    salida.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(salida)
    except PermissionError:
        from datetime import datetime

        alterna = salida.with_name(f"{salida.stem}_{datetime.now():%H%M%S}{salida.suffix}")
        logger.warning(f"'{salida.name}' está abierto en Excel: guardo en '{alterna.name}'.")
        wb.save(alterna)
        salida = alterna
    finally:
        wb.close()
    return salida


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--pendientes", type=Path, required=True, help="TXT con una factura por línea."
    )
    parser.add_argument(
        "--buscar",
        action="append",
        required=True,
        metavar="CARPETA",
        help="Carpeta donde buscar los consolidados (repetible, busca recursivo).",
    )
    parser.add_argument(
        "--patron",
        action="append",
        default=None,
        metavar="PATRON",
        help=f"Nombre de archivo a buscar (repetible). Default: {PATRONES_DEFECTO[0]}",
    )
    parser.add_argument("--hoja", default="BASE", help="Hoja del consolidado (default BASE).")
    parser.add_argument(
        "--salida", type=Path, default=Path("RESPUESTAS PENDIENTES.xlsx"), help="Excel que se arma."
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    try:
        pendientes = leer_pendientes(args.pendientes)
    except (OSError, ValueError) as exc:
        logger.error(str(exc))
        return 1
    objetivo = set(pendientes)
    logger.info(f"Facturas pendientes: {len(objetivo)}")

    patrones = tuple(args.patron) if args.patron else PATRONES_DEFECTO
    archivos, copias = candidatos([Path(c) for c in args.buscar], patrones)
    if not archivos:
        logger.error(
            f"No encontré consolidados ({', '.join(patrones)}) en: {', '.join(args.buscar)}"
        )
        return 1
    total_mb = sum(p.stat().st_size for p in archivos) / 1024 / 1024
    logger.info(
        f"Consolidados a revisar: {len(archivos)} ({total_mb:.0f} MB en total, "
        "del más nuevo al más viejo)"
    )
    if copias:
        logger.info(f"  ({copias} copia(s) del mismo archivo en otra carpeta: se leen una vez)")
    logger.info("Los consolidados grandes tardan: la ventana NO está colgada.\n")

    elegidas: dict[str, dict] = {}  # id_glosa -> fila (gana el archivo más nuevo)
    cubiertas: set[str] = set()
    for n, p in enumerate(archivos, 1):
        mb = p.stat().st_size / 1024 / 1024
        # Se avisa ANTES de leer: un consolidado de 30.000 filas tarda minutos
        # y sin esta línea la ventana se queda muda y parece trabada.
        logger.info(f"  [{n}/{len(archivos)}] leyendo {p.name} ({mb:.1f} MB)...")
        filas, error = cosechar(p, objetivo, args.hoja)
        if error:
            logger.warning(f"      ✗ {error}")
            continue
        if not filas:
            continue
        nuevas = [f for f in filas if f["id_glosa"] not in elegidas]
        for f in nuevas:
            elegidas[f["id_glosa"]] = f
        facturas = {f["numero_factura"] for f in filas}
        cubiertas |= facturas
        logger.info(
            f"      ✓ {len(facturas)} factura(s) pendientes · "
            f"{len(filas)} glosas ({len(nuevas)} nuevas) · "
            f"van {len(cubiertas)} de {len(objetivo)} facturas"
        )

    if not elegidas:
        logger.warning("\nNinguno de los consolidados trae glosas de las facturas pendientes.")
        logger.warning("Hay que bajar el export del portal para todas.")
        return 0

    # Mismo orden que la lista pendiente, y dentro de cada factura por id_glosa.
    orden = {f: i for i, f in enumerate(pendientes)}
    filas = sorted(
        elegidas.values(), key=lambda r: (orden[r["numero_factura"]], str(r["id_glosa"]))
    )
    salida = escribir(args.salida, filas)

    faltan = [f for f in pendientes if f not in cubiertas]
    logger.info("")
    logger.info("========== RESUMEN ==========")
    logger.info(f"  Con respuesta ya escrita : {len(cubiertas)} facturas · {len(filas)} glosas")
    logger.info(f"  SIN respuesta en ninguna : {len(faltan)} facturas")
    logger.info(f"  Archivo: {salida}")
    if faltan:
        logger.info("")
        logger.warning(
            "De estas hay que bajar el export del portal (su respuesta no está en ningún lado):"
        )
        for i in range(0, len(faltan), 10):
            logger.warning("  " + " ".join(faltan[i : i + 10]))
        sin_resp = salida.with_name(f"{salida.stem} - SIN RESPUESTA.txt")
        sin_resp.write_text("\n".join(faltan) + "\n", encoding="utf-8")
        logger.warning(f"  (quedaron listadas en {sin_resp.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
