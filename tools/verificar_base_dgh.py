"""verificar_base_dgh.py — ¿Cuál base DGH sirve para este cargue de COOSALUD?

El consolidado necesita la base DGH de SERVICIOS FACTURADOS para cruzar el
código del servicio (SLNSERPRO). Si se le pasa una base de OTRO lote, el bot
avisa "0 de las N facturas trabajadas" y genera el OBJECIONES sin cruce — que
NO se puede subir a DGH (la regla del área prohíbe inventar códigos).

Probar base por base corriendo el consolidado es lento. Este bot lee cada
candidata UNA vez y dice, en segundos, cuántas facturas del cargue cubre:

    py tools\\verificar_base_dgh.py --carpeta "D:\\...\\CARGUE MASIVO COOSALUD 15SEP"

Sin --bases mira la carpeta de Descargas del usuario. También acepta archivos
o carpetas explícitas (repetible):

    py tools\\verificar_base_dgh.py ^
        --carpeta "D:\\...\\CARGUE MASIVO COOSALUD 15SEP" ^
        --bases   "D:\\USUARIO CARTERA\\Downloads" ^
        --bases   "D:\\USUARIO CARTERA\\Desktop\\BASE DGH.xlsx"

Salida: una línea por base, ordenadas de mayor a menor cobertura, con las
facturas que cubre y el rango que trae. Si ninguna cubre, lo dice claro: hay
que descargar del DGH la base de estas facturas.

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

logger = logging.getLogger("verificar_base_dgh")

try:
    from consolidar_coosalud import (
        CARPETA_FACTURAS,
        COLS_SERVICIOS,
        _iterar_base,
        buscar_archivos,
        norm_factura,
        norm_header,
        norm_texto,
    )
except ImportError:
    sys.stderr.write("ERROR: falta consolidar_coosalud.py en la misma carpeta que este script.\n")
    sys.exit(1)

# Nombres que suele tener el export de DGH ("SERVICIOS FACTURADOS DGH (9).xlsx",
# "SERVICIOS FACTURADOS COOSALUD DGH.csv"...). Se busca en las carpetas dadas.
PATRONES_BASE: tuple[str, ...] = (
    "*SERVICIOS*FACTURADOS*.xlsx",
    "*SERVICIOS*FACTURADOS*.csv",
    "*SERVICIOS*FACTURADOS*.txt",
    # El export crudo de Dinamica Gerencial se baja con este nombre: DGReport.xlsx,
    # DGReport (1).xlsx... Si el auditor no lo renombra, tambien hay que hallarlo.
    "DGReport*.xlsx",
    "DGReport*.csv",
    "DGReport*.txt",
)


def facturas_del_cargue(carpeta: Path) -> set[str]:
    """Facturas del cargue, leídas de los nombres de la subcarpeta FACTURAS."""
    archivos = buscar_archivos(carpeta, CARPETA_FACTURAS, "*.xlsx")
    if not archivos:
        raise ValueError(
            f"No encontré cabeceras en {carpeta / CARPETA_FACTURAS}. "
            'Debe ser la carpeta "CARGUE MASIVO COOSALUD" que arma el organizador.'
        )
    return {norm_factura(p.stem) for p in archivos if norm_factura(p.stem)}


def cobertura(path: Path, objetivo: set[str]) -> dict:
    """Lee una base candidata y mide cuántas facturas del cargue trae."""
    info: dict = {"archivo": path, "filas": 0, "facturas": 0, "cubre": 0, "error": ""}
    try:
        it = _iterar_base(path)
        headers = [norm_texto(h) for h in next(it, [])]
        mapa = {norm_header(h): i for i, h in enumerate(headers)}
        idx = mapa.get(norm_header("FACTURA"))
        if idx is None:
            info["error"] = "no tiene columna FACTURA (no es la base de servicios facturados)"
            return info
        # Mismo filtro que usa el consolidado: si le faltan casi todas las
        # columnas del export, no es la base DGH aunque tenga FACTURA.
        faltan = [c for c in COLS_SERVICIOS if norm_header(c) not in mapa]
        if len(faltan) >= 5:
            info["error"] = (
                f"no es la base DGH de SERVICIOS FACTURADOS "
                f"(le faltan {len(faltan)} columnas, ej: {', '.join(faltan[:4])}...)"
            )
            return info
        info["faltan_cols"] = faltan
        vistas: set[str] = set()
        for fila in it:
            info["filas"] += 1
            if idx < len(fila):
                f = norm_factura(fila[idx])
                if f:
                    vistas.add(f)
        info["facturas"] = len(vistas)
        info["cubre"] = len(vistas & objetivo)
        if vistas:
            ordenadas = sorted(vistas)
            info["rango"] = f"{ordenadas[0]} … {ordenadas[-1]}"
    except Exception as exc:  # archivo corrupto, formato viejo, en uso...
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


def _candidatas(rutas: list[str]) -> list[Path]:
    """Archivos a probar: los .xlsx dados y los que matcheen el patrón en cada carpeta."""
    out: list[Path] = []
    for r in rutas:
        p = Path(r)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            # fnmatch y no glob: en Windows da igual, pero asi "DGREPORT.XLSX"
            # tambien se halla si el archivo llego con otras mayusculas.
            halladas = sorted(
                (
                    q
                    for q in p.iterdir()
                    if q.is_file()
                    and any(fnmatch(q.name.lower(), patron.lower()) for patron in PATRONES_BASE)
                ),
                key=lambda q: q.name.upper(),
            )
            halladas = [q for q in halladas if not q.name.startswith(("~$", "."))]
            if not halladas:
                logger.warning(f"  sin bases DGH en: {p}")
            out.extend(halladas)
        else:
            logger.warning(f"  no existe (se omite): {p}")
    # Sin duplicados, conservando el orden.
    vistos: set[str] = set()
    unicas: list[Path] = []
    for p in out:
        clave = str(p).casefold()
        if clave not in vistos:
            vistos.add(clave)
            unicas.append(p)
    return unicas


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--carpeta",
        type=Path,
        required=True,
        help='Carpeta "CARGUE MASIVO COOSALUD ..." que armó el organizador.',
    )
    parser.add_argument(
        "--bases",
        action="append",
        default=None,
        metavar="RUTA",
        help="Archivo o carpeta con bases DGH candidatas (repetible). "
        "Default: la carpeta Descargas del usuario.",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    try:
        objetivo = facturas_del_cargue(args.carpeta)
    except ValueError as exc:
        logger.error(str(exc))
        return 1
    logger.info(f"Cargue: {len(objetivo)} facturas en {args.carpeta}")

    rutas = args.bases or [str(Path.home() / "Downloads"), r"D:\USUARIO CARTERA\Downloads"]
    candidatas = _candidatas(rutas)
    if not candidatas:
        logger.error(f"No encontré bases candidatas ({PATRONES_BASE[0]}) en: {', '.join(rutas)}")
        return 1
    logger.info(f"Bases a revisar: {len(candidatas)}\n")

    resultados = []
    for p in candidatas:
        logger.info(f"  leyendo {p.name} ...")
        resultados.append(cobertura(p, objetivo))
    resultados.sort(key=lambda r: (-r["cubre"], r["archivo"].name))

    logger.info("")
    logger.info("========== COBERTURA ==========")
    for r in resultados:
        if r["error"]:
            logger.warning(f"  {r['archivo'].name}: NO se pudo usar — {r['error']}")
            continue
        pct = 100 * r["cubre"] / len(objetivo) if objetivo else 0
        marca = "OK  " if r["cubre"] == len(objetivo) else ("   " if r["cubre"] else "NO ")
        logger.info(
            f"  {marca} {r['archivo'].name}: cubre {r['cubre']} de {len(objetivo)} "
            f"({pct:.0f}%) · {r['filas']} filas · {r['facturas']} facturas · {r.get('rango', '')}"
        )

    mejor = next((r for r in resultados if not r["error"]), None)
    logger.info("")
    if mejor and mejor["cubre"] == len(objetivo):
        logger.info("Usa esta en --servicios:")
        logger.info(f"  {mejor['archivo']}")
        if mejor.get("faltan_cols"):
            logger.warning(
                f"  (ojo: le faltan columnas — {', '.join(mejor['faltan_cols'])} — "
                "saldrán vacías en SERVICIOS FACTURADOS)"
            )
    elif mejor and mejor["cubre"]:
        faltan = len(objetivo) - mejor["cubre"]
        logger.warning(
            f"NINGUNA cubre el cargue completo. La mejor deja {faltan} facturas sin cruce: "
            "esas filas saldrán con SLNSERPRO vacío para completar a mano."
        )
        logger.warning(f"  mejor: {mejor['archivo']}")
        logger.warning("Lo correcto es descargar del DGH la base de ESTAS facturas.")
    else:
        logger.warning(
            "NINGUNA base sirve: hay que descargar del DGH la base de SERVICIOS "
            "FACTURADOS de estas facturas (las que se descargaron son de otros lotes)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
