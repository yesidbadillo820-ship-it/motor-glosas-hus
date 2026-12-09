"""renombrar_y_organizar_notas.py — Renombra PDFs de notas crédito y los mete en su carpeta.

Lee todos los PDFs de una carpeta de origen, extrae de cada uno:
  - Nota Electrónica del PDF (ej. 309352)  ← coincide con NOTA CREDITO del Excel
  - NOTA Credito N° del PDF (ej. 251233)   ← ID interno del CRRP, solo informativo
  - Factura HUS (ej. HUS0000466879)

Renombra cada PDF como:  NC_<NotaElectronica>_<Factura>.pdf
Y lo copia (o mueve) a:  <destino>\\<NotaElectronica>\\

IMPORTANTE: por defecto NO crea carpetas nuevas. Si la carpeta destino no
existe, el PDF se salta y se reporta como CARPETA_INEXISTENTE. Esto evita
generar carpetas paralelas cuando hay un mismatch entre el PDF y el Excel
original. Si querés crearlas igual, pasá --crear-carpetas.

USO RÁPIDO
----------

    py renombrar_y_organizar_notas.py ^
        --origen "D:\\USUARIO CARTERA\\Desktop\\Nueva carpeta (2)" ^
        --destino "C:\\notas-extraidas\\documentos" ^
        --reporte "C:\\notas-extraidas\\reporte_renombrado.csv"

    # Mover en lugar de copiar (los PDFs originales se eliminan)
    py renombrar_y_organizar_notas.py --origen ... --destino ... --mover

    # Crear carpetas nuevas cuando no existan (NO recomendado salvo casos puntuales)
    py renombrar_y_organizar_notas.py --origen ... --destino ... --crear-carpetas

    # Dry-run: solo reporta qué haría, sin tocar archivos
    py renombrar_y_organizar_notas.py --origen ... --destino ... --dry-run

DEPENDENCIAS
------------

- Python 3.9+
- pdfplumber (recomendado) o pypdf como fallback:
    py -m pip install pdfplumber
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import shutil
import sys
from pathlib import Path

logger = logging.getLogger("renombrar_notas")


# ─── Backend PDF ───────────────────────────────────────────────────────────

_BACKEND = None


def _cargar_backend() -> str:
    global _BACKEND
    if _BACKEND is not None:
        return _BACKEND
    try:
        import pdfplumber  # noqa: F401

        _BACKEND = "pdfplumber"
        return _BACKEND
    except ImportError:
        pass  # adorno: se prueba el lector siguiente; si no hay ninguno, abajo se dice cuál instalar
    try:
        from pypdf import PdfReader  # noqa: F401

        _BACKEND = "pypdf"
        return _BACKEND
    except ImportError:
        pass  # adorno: se prueba el lector siguiente; si no hay ninguno, abajo se dice cuál instalar
    try:
        from PyPDF2 import PdfReader  # noqa: F401

        _BACKEND = "pypdf2"
        return _BACKEND
    except ImportError:
        pass  # adorno: no hay ningún lector de PDF: abajo se dice cuál instalar
    sys.stderr.write(
        "ERROR: necesitás pdfplumber, pypdf o PyPDF2.\nInstalá con: py -m pip install pdfplumber\n"
    )
    sys.exit(2)


def extraer_textos_por_hoja(ruta: Path) -> list[str]:
    """El texto de cada hoja del PDF, en orden."""
    backend = _cargar_backend()
    if backend == "pdfplumber":
        import pdfplumber

        with pdfplumber.open(str(ruta)) as pdf:
            return [p.extract_text() or "" for p in pdf.pages]
    if backend == "pypdf":
        from pypdf import PdfReader

        return [(p.extract_text() or "") for p in PdfReader(str(ruta)).pages]
    if backend == "pypdf2":
        from PyPDF2 import PdfReader

        return [(p.extract_text() or "") for p in PdfReader(str(ruta)).pages]
    return []


def extraer_texto_pdf(ruta: Path) -> str:
    return "\n".join(extraer_textos_por_hoja(ruta))


# ─── Extracción de campos ──────────────────────────────────────────────────

RE_NOTA_ELECTRONICA = re.compile(r"Nota\s+Electr[oó]nica\s*[:.]?\s*(\d{4,})", re.IGNORECASE)
RE_NOTA_CREDITO = re.compile(r"NOTA\s+Cr[eé]dito\s+N[^\d\n]{0,5}(\d{4,})", re.IGNORECASE)
RE_FACTURA = re.compile(r"\b(HUS\d{6,12})\b")
# Sanitizador para nombres de archivo en Windows
RE_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def extraer_datos(texto: str) -> dict:
    datos = {"nota_electronica": "", "nota_credito": "", "factura": "", "facturas_todas": []}

    m = RE_NOTA_ELECTRONICA.search(texto)
    if m:
        datos["nota_electronica"] = m.group(1).strip()

    m = RE_NOTA_CREDITO.search(texto)
    if m:
        datos["nota_credito"] = m.group(1).strip()

    facturas = list(dict.fromkeys(RE_FACTURA.findall(texto)))
    if facturas:
        datos["factura"] = facturas[0]
        datos["facturas_todas"] = facturas

    return datos


def sanitizar(nombre: str) -> str:
    return RE_INVALIDOS.sub("_", nombre).strip()


RE_HUS_CORTO = re.compile(r"^(HUS)0*(\d+)$", re.IGNORECASE)


def hus_corto(fac: str) -> str:
    """HUS0000409621 → HUS409621. Saca los ceros del medio. Si no matchea
    el patrón, devuelve la factura tal cual."""
    m = RE_HUS_CORTO.match((fac or "").strip())
    if not m:
        return fac
    return m.group(1).upper() + m.group(2)


def nombre_destino(datos: dict, formato_corto: bool = False) -> str | None:
    ne = datos["nota_electronica"]
    fac = datos["factura"]
    if not ne or not fac:
        return None
    if formato_corto:
        fac = hus_corto(fac)
    return sanitizar(f"NC_{ne}_{fac}.pdf")


# ─── Procesamiento ─────────────────────────────────────────────────────────


def procesar_pdf(
    pdf: Path,
    destino_base: Path,
    mover: bool,
    crear_carpetas: bool,
    dry_run: bool,
    formato_corto: bool = False,
) -> dict:
    resultado = {
        "archivo_origen": str(pdf),
        "nota_electronica": "",
        "nota_credito": "",
        "factura": "",
        "facturas_todas": "",
        "nuevo_nombre": "",
        "destino_final": "",
        "estado": "",
        "detalle": "",
    }

    try:
        texto = extraer_texto_pdf(pdf)
    except Exception as e:
        resultado["estado"] = "ERROR_LECTURA"
        resultado["detalle"] = f"{type(e).__name__}: {e}"
        logger.error(f"{pdf.name}: ERROR_LECTURA — {e}")
        return resultado

    if not texto.strip():
        resultado["estado"] = "PDF_VACIO_O_ESCANEADO"
        resultado["detalle"] = "El PDF no devolvió texto extraíble"
        logger.warning(f"{pdf.name}: PDF_VACIO_O_ESCANEADO")
        return resultado

    datos = extraer_datos(texto)
    resultado["nota_electronica"] = datos["nota_electronica"]
    resultado["nota_credito"] = datos["nota_credito"]
    resultado["factura"] = datos["factura"]
    resultado["facturas_todas"] = ";".join(datos["facturas_todas"])

    faltantes = []
    if not datos["nota_electronica"]:
        faltantes.append("Nota Electrónica")
    if not datos["factura"]:
        faltantes.append("Factura HUS")
    if faltantes:
        resultado["estado"] = "DATOS_INCOMPLETOS"
        resultado["detalle"] = "Faltan: " + ", ".join(faltantes)
        logger.warning(f"{pdf.name}: DATOS_INCOMPLETOS — faltan {faltantes}")
        return resultado

    nuevo = nombre_destino(datos, formato_corto=formato_corto)
    resultado["nuevo_nombre"] = nuevo

    # La "Nota Electrónica" del PDF es el número que coincide con la columna
    # NOTA CREDITO del Excel original — por eso es el nombre de la carpeta destino.
    # El "NOTA Credito N°" del PDF es un ID interno del sistema CRRP, no se usa.
    carpeta_destino = destino_base / sanitizar(datos["nota_electronica"])
    destino_final = carpeta_destino / nuevo
    resultado["destino_final"] = str(destino_final)

    if not carpeta_destino.exists():
        if not crear_carpetas:
            resultado["estado"] = "CARPETA_INEXISTENTE"
            resultado["detalle"] = (
                f"No existe {carpeta_destino} (pasá --crear-carpetas si querés crearla)"
            )
            logger.warning(f"{pdf.name}: CARPETA_INEXISTENTE — {carpeta_destino.name}")
            return resultado
        if not dry_run:
            carpeta_destino.mkdir(parents=True, exist_ok=True)
        logger.info(f"  + carpeta creada: {carpeta_destino}")

    if destino_final.exists():
        try:
            if destino_final.stat().st_size == pdf.stat().st_size:
                resultado["estado"] = "YA_EXISTE"
                resultado["detalle"] = "Destino ya tiene un PDF idéntico"
                logger.info(f"{pdf.name}: YA_EXISTE — omitido")
                return resultado
            motivo = "Destino existe con tamaño distinto; no se reemplazó"
        except OSError as e:
            motivo = (
                f"No se pudo comparar con el PDF que ya está en el destino ({e}); no se reemplazó"
            )
        # 09-12-2026 (P-268, G-73: «B: confirmo todas»). Antes se reemplazaba, el PDF de
        # antes se perdía y el reporte decía «OK». Ahora hace como su hermano
        # (`reorganizar_pdfs_renombrados.py`): «CONFLICTO» y no toca ninguno de los dos,
        # para que el auditor mire cuál es el bueno.
        resultado["estado"] = "CONFLICTO"
        resultado["detalle"] = motivo
        logger.warning(f"{pdf.name}: CONFLICTO en {carpeta_destino.name}/ — {motivo}")
        return resultado

    if dry_run:
        resultado["estado"] = "DRY_RUN"
        resultado["detalle"] = f"{'mover' if mover else 'copiar'} → {destino_final}"
        logger.info(f"{pdf.name}: DRY_RUN → {destino_final.relative_to(destino_base.parent)}")
        return resultado

    try:
        if mover:
            shutil.move(str(pdf), str(destino_final))
        else:
            shutil.copy2(str(pdf), str(destino_final))
        resultado["estado"] = "OK"
        resultado["detalle"] = f"{'movido' if mover else 'copiado'}"
        logger.info(f"{pdf.name}: OK → {destino_final.relative_to(destino_base.parent)}")
    except OSError as e:
        resultado["estado"] = "ERROR_COPIA"
        resultado["detalle"] = f"{type(e).__name__}: {e}"
        logger.error(f"{pdf.name}: ERROR_COPIA — {e}")

    return resultado


def setup_logging(log_file: Path | None = None) -> None:
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


RE_PDF_YA_RENOMBRADO = re.compile(r"^NC_\d{4,}_HUS\d{6,12}\.pdf$", re.IGNORECASE)


def cargar_mapa(ruta: Path) -> dict[str, str]:
    """Lee un CSV con columnas NOTA CREDITO y FACTURA HUS (el mismo
    notas_correo.csv del extractor) y devuelve {NE: factura}."""
    alias_nota = {"NOTA CREDITO", "NOTAS CREDITO", "NOTA ELECTRONICA", "NC", "NE"}
    alias_fact = {"FACTURA HUS", "FACTURA", "NUMERO FACTURA", "FACTURA COMPLETA"}
    mapa: dict[str, str] = {}
    with ruta.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        headers = next(reader, None)
        if not headers:
            return mapa
        norm = [" ".join((h or "").strip().upper().split()) for h in headers]
        i_nota = next((i for i, h in enumerate(norm) if h in alias_nota), None)
        i_fact = next((i for i, h in enumerate(norm) if h in alias_fact), None)
        if i_nota is None or i_fact is None:
            raise ValueError(
                f"--mapa: no encontré columnas de nota y factura en {ruta} (headers: {headers})"
            )
        for fila in reader:
            if len(fila) <= max(i_nota, i_fact):
                continue
            ne = (fila[i_nota] or "").strip()
            fac = (fila[i_fact] or "").strip().upper()
            if ne and fac:
                mapa[ne] = fac
    return mapa


def procesar_carpeta_en_sitio(
    carpeta: Path, dry_run: bool, mapa: dict[str, str] | None = None, formato_corto: bool = False
) -> list[dict]:
    """Modo --en-sitio: el PDF de la nota ya está DENTRO de la carpeta
    <NE>/ (vino así del share, ej. nc0900...302478.pdf). Lo renombra en el
    lugar a NC_<NE>_<HUS>.pdf leyendo NE + factura del CONTENIDO del PDF y
    verificando que la NE extraída coincida con el nombre de la carpeta.

    Si el PDF no trae los campos legibles (las notas DIAN del share no usan
    el layout del CRRP), cae al --mapa (CSV NE→factura): la NE es el nombre
    de la carpeta (avalado por el extractor, que la buscó así en el share) y
    la factura sale del mapa. Cualquier contradicción PDF↔mapa = MISMATCH."""
    resultados: list[dict] = []
    pdfs = sorted(p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    if any(RE_PDF_YA_RENOMBRADO.match(p.name) for p in pdfs):
        resultados.append(
            {
                "archivo_origen": str(carpeta),
                "estado": "YA_RENOMBRADO",
                "detalle": "La carpeta ya tiene un NC_<NE>_<HUS>.pdf",
            }
        )
        logger.info(f"{carpeta.name}: YA_RENOMBRADO — omitida")
        return resultados
    if not pdfs:
        resultados.append(
            {
                "archivo_origen": str(carpeta),
                "estado": "SIN_PDF",
                "detalle": "La carpeta no tiene ningún PDF",
            }
        )
        logger.warning(f"{carpeta.name}: SIN_PDF")
        return resultados

    for pdf in pdfs:
        resultado = {
            "archivo_origen": str(pdf),
            "nota_electronica": "",
            "nota_credito": "",
            "factura": "",
            "facturas_todas": "",
            "nuevo_nombre": "",
            "destino_final": "",
            "estado": "",
            "detalle": "",
        }
        resultados.append(resultado)
        try:
            texto = extraer_texto_pdf(pdf)
        except Exception as e:
            resultado["estado"] = "ERROR_LECTURA"
            resultado["detalle"] = f"{type(e).__name__}: {e}"
            logger.error(f"{carpeta.name}/{pdf.name}: ERROR_LECTURA — {e}")
            continue
        datos = extraer_datos(texto)
        resultado["nota_electronica"] = datos["nota_electronica"]
        resultado["nota_credito"] = datos["nota_credito"]
        resultado["factura"] = datos["factura"]
        resultado["facturas_todas"] = ";".join(datos["facturas_todas"])

        ne = datos["nota_electronica"]
        fac = datos["factura"]
        via_mapa = ""
        fac_mapa = (mapa or {}).get(carpeta.name, "")
        if fac_mapa:
            if fac and fac != fac_mapa:
                resultado["estado"] = "MISMATCH_MAPA"
                resultado["detalle"] = (
                    f"El PDF dice factura {fac} pero el --mapa dice {fac_mapa} "
                    f"para la NE {carpeta.name} — no lo toco; revisalo a mano"
                )
                logger.warning(f"{carpeta.name}/{pdf.name}: MISMATCH_MAPA ({fac} ≠ {fac_mapa})")
                continue
            if not fac:
                fac = fac_mapa
                via_mapa = " (factura desde --mapa)"
            if not ne:
                ne = carpeta.name
        if not ne or not fac:
            resultado["estado"] = "DATOS_INCOMPLETOS"
            resultado["detalle"] = (
                "El PDF no trae Nota Electrónica y/o Factura HUS legibles "
                "(pasá --mapa notas_correo.csv para completar con el listado)"
            )
            logger.warning(f"{carpeta.name}/{pdf.name}: DATOS_INCOMPLETOS")
            continue
        if ne != carpeta.name:
            resultado["estado"] = "MISMATCH_CARPETA"
            resultado["detalle"] = (
                f"El PDF dice NE {ne} pero la carpeta es "
                f"{carpeta.name} — no lo toco; revisalo a mano"
            )
            logger.warning(f"{carpeta.name}/{pdf.name}: MISMATCH_CARPETA ({ne})")
            continue
        resultado["nota_electronica"] = ne
        resultado["factura"] = fac
        nuevo = nombre_destino(
            {"nota_electronica": ne, "factura": fac}, formato_corto=formato_corto
        )
        destino_final = carpeta / nuevo
        resultado["nuevo_nombre"] = nuevo
        resultado["destino_final"] = str(destino_final)
        if dry_run:
            resultado["estado"] = "DRY_RUN"
            resultado["detalle"] = f"renombraría {pdf.name} → {nuevo}"
            logger.info(f"{carpeta.name}: DRY_RUN — {pdf.name} → {nuevo}")
            continue
        try:
            pdf.rename(destino_final)
            resultado["estado"] = "OK"
            resultado["detalle"] = f"renombrado desde {pdf.name}{via_mapa}"
            logger.info(f"{carpeta.name}: OK — {pdf.name} → {nuevo}{via_mapa}")
        except OSError as e:
            resultado["estado"] = "ERROR_RENOMBRE"
            resultado["detalle"] = f"{type(e).__name__}: {e}"
            logger.error(f"{carpeta.name}/{pdf.name}: ERROR_RENOMBRE — {e}")
    return resultados


def escribir_reporte(resultados: list[dict], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    campos = [
        "archivo_origen",
        "nota_electronica",
        "nota_credito",
        "factura",
        "facturas_todas",
        "nuevo_nombre",
        "destino_final",
        "estado",
        "detalle",
    ]
    with ruta.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=campos)
        writer.writeheader()
        for r in resultados:
            writer.writerow({k: r.get(k, "") for k in campos})
    logger.info(f"Reporte guardado en: {ruta}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--origen",
        type=Path,
        default=None,
        help="Carpeta con los PDFs a renombrar (no aplica con --en-sitio)",
    )
    parser.add_argument(
        "--destino",
        type=Path,
        required=True,
        help="Carpeta base donde están las subcarpetas por nota crédito",
    )
    parser.add_argument(
        "--en-sitio",
        action="store_true",
        help=(
            "El PDF de la nota ya está DENTRO de cada subcarpeta <NE>/ (vino así "
            "del share, ej. nc0900...pdf): renombrarlo ahí mismo a NC_<NE>_<HUS>.pdf "
            "leyendo el contenido. No necesita --origen."
        ),
    )
    parser.add_argument(
        "--mapa",
        type=Path,
        default=None,
        help=(
            "CSV NE→factura (columnas NOTA CREDITO y FACTURA HUS, el mismo "
            "notas_correo.csv del extractor). Completa la factura cuando el PDF "
            "no la trae legible (notas DIAN). Solo con --en-sitio."
        ),
    )
    parser.add_argument(
        "--reporte",
        type=Path,
        default=Path("reporte_renombrado.csv"),
        help="CSV con el resultado de cada PDF",
    )
    parser.add_argument(
        "--mover",
        action="store_true",
        help="Mover los PDFs (los elimina del origen). Por defecto copia.",
    )
    parser.add_argument(
        "--crear-carpetas",
        action="store_true",
        help=(
            "Crear la carpeta destino si no existe. Por defecto se salta el PDF y "
            "se reporta CARPETA_INEXISTENTE."
        ),
    )
    parser.add_argument(
        "--hus-corto",
        action="store_true",
        help=(
            "Renombra los PDFs sin los ceros de relleno del HUS: "
            "HUS0000409621 → HUS409621. Algunas plataformas (SIDME del "
            "Dispensario, p.ej.) no aceptan el formato largo."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="No toca archivos; solo reporta qué haría.",
    )
    parser.add_argument("--log", type=Path, default=None, help="Archivo de log opcional")
    args = parser.parse_args()

    setup_logging(args.log)
    _cargar_backend()
    logger.info(f"Backend PDF: {_BACKEND}")

    if not args.destino.exists():
        logger.error(f"--destino no existe: {args.destino}")
        return 1

    # ── Modo EN SITIO: renombrar el nc*.pdf dentro de cada subcarpeta <NE>/ ──
    if args.en_sitio:
        mapa: dict[str, str] = {}
        if args.mapa is not None:
            if not args.mapa.is_file():
                logger.error(f"--mapa no existe: {args.mapa}")
                return 1
            mapa = cargar_mapa(args.mapa)
            logger.info(f"Mapa NE→factura cargado: {len(mapa)} notas desde {args.mapa.name}")
        carpetas = sorted(
            c for c in args.destino.iterdir() if c.is_dir() and not c.name.startswith("_")
        )
        if not carpetas:
            logger.error(f"--destino no tiene subcarpetas de notas: {args.destino}")
            return 1
        logger.info(
            f"Modo EN SITIO: {len(carpetas)} carpetas en {args.destino}"
            + (" (DRY-RUN)" if args.dry_run else "")
        )
        resultados = []
        for i, carpeta in enumerate(carpetas, start=1):
            logger.info(f"[{i}/{len(carpetas)}] {carpeta.name}")
            resultados.extend(
                procesar_carpeta_en_sitio(
                    carpeta,
                    dry_run=args.dry_run,
                    mapa=mapa,
                    formato_corto=args.hus_corto,
                )
            )
        escribir_reporte(resultados, args.reporte)
        resumen: dict[str, int] = {}
        for r in resultados:
            resumen[r["estado"]] = resumen.get(r["estado"], 0) + 1
        logger.info("=" * 60)
        logger.info("RESUMEN (en sitio)")
        for estado, n in sorted(resumen.items(), key=lambda kv: -kv[1]):
            logger.info(f"    {estado}: {n}")
        logger.info(f"  Reporte: {args.reporte}")
        problemas = sum(
            n for k, n in resumen.items() if k not in ("OK", "YA_RENOMBRADO", "DRY_RUN")
        )
        return 0 if problemas == 0 else 1

    if args.origen is None:
        logger.error("Falta --origen (o usá --en-sitio si los PDFs ya están en las subcarpetas).")
        return 1
    if not args.origen.is_dir():
        logger.error(f"--origen no existe o no es carpeta: {args.origen}")
        return 1

    pdfs = sorted(p for p in args.origen.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    if not pdfs:
        logger.error(f"No hay PDFs en {args.origen}")
        return 1
    logger.info(f"Encontrados {len(pdfs)} PDFs en {args.origen}")
    logger.info(f"Destino base: {args.destino}")
    logger.info(
        f"Modo: {'MOVER' if args.mover else 'COPIAR'}"
        f"{' (DRY-RUN, sin tocar archivos)' if args.dry_run else ''}"
    )

    resultados = []
    for i, pdf in enumerate(pdfs, start=1):
        logger.info(f"[{i}/{len(pdfs)}] {pdf.name}")
        resultados.append(
            procesar_pdf(
                pdf,
                args.destino,
                mover=args.mover,
                crear_carpetas=args.crear_carpetas,
                dry_run=args.dry_run,
                formato_corto=args.hus_corto,
            )
        )

    escribir_reporte(resultados, args.reporte)

    resumen: dict[str, int] = {}
    for r in resultados:
        resumen[r["estado"]] = resumen.get(r["estado"], 0) + 1

    logger.info("=" * 60)
    logger.info("RESUMEN")
    logger.info(f"  Total PDFs: {len(resultados)}")
    for estado, n in sorted(resumen.items(), key=lambda kv: -kv[1]):
        logger.info(f"    {estado}: {n}")
    logger.info(f"  Reporte: {args.reporte}")

    problemas = sum(n for k, n in resumen.items() if k not in ("OK", "YA_EXISTE", "DRY_RUN"))
    return 0 if problemas == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
