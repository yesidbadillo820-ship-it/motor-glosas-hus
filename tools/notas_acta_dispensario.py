"""notas_acta_dispensario.py — Prepara las notas crédito de un ACTA de conciliación
del Dispensario para subirlas al SIMED («Facturas Conciliadas»).

Junta en un solo paso lo que DS-23 pide para cada nota, y no deja pasar
ninguna que no cuadre con el acta:

  1. Lee el acta (la hoja ACTA del formato de conciliación): el valor que
     acepta la IPS por factura y, si el área lo anotó en una columna al final
     del renglón, el número de la nota.
  2. Lee cada PDF de nota que pasó el auditor (NC277060.pdf…) y saca de su
     CONTENIDO la Nota Electrónica, el número interno («NOTA Crédito N°») y la
     factura (DS-25: el número del nombre del archivo no es el de la nota).
  3. Busca la carpeta de esa Nota Electrónica en el share de facturación
     electrónica y comprueba:
       - que su RIPS sea de la misma factura,
       - que el Ministerio le haya dado CUV (DS-23, paso 4; DS-24),
       - que el valor de la nota (XML) sea lo que el acta dice que acepta la
         IPS en esa factura.
  4. Solo con todo eso en regla, arma <destino>/<NE>/ con NC_<NE>_HUS<n>.pdf,
     XML_<NE>_HUS<n>.xml y CUV_<NE>_HUS<n>.json (HUS corto, DS-23 paso 1) y
     la agrega a la lista que lee cargar_soportes_simed.py.

USO (PowerShell, sesión normal, sin administrador):

    cd C:\\motor-glosas\\repo
    py tools\\notas_acta_dispensario.py ^
        --acta  "D:\\...\\ACTA N° 910 ESE HUS-DISPENSARIO BGA.xlsx" ^
        --pdfs  "D:\\...\\ACTA_910\\PDF_NC" ^
        --destino "D:\\...\\ACTA_910\\NOTAS"

    # y después, el robot con la lista que deja (piloto primero):
    py tools\\cargar_soportes_simed.py --destino "D:\\...\\ACTA_910\\NOTAS" ^
        --solo <NE> --con-cabeza --reporte "D:\\...\\ACTA_910\\rep_piloto.csv"
    py tools\\cargar_soportes_simed.py --destino "D:\\...\\ACTA_910\\NOTAS" ^
        --lista "D:\\...\\ACTA_910\\NOTAS\\lista_notas_acta_910.csv" ^
        --reporte "D:\\...\\ACTA_910\\rep_notas.csv"

Estados del reporte: LISTA, SIN_PDF, VARIOS_PDF, NOTA_DISTINTA_AL_ACTA,
SIN_NOTA_EN_SHARE, FACTURA_NO_CUADRA, CUV_RECHAZADO, SIN_CUV, SIN_XML,
VALOR_NO_CUADRA, SIN_ACEPTADO (la factura no acepta nada: no lleva nota) y
PDF_SIN_FACTURA_EN_EL_ACTA (sobra un PDF).

No sube nada al portal y no toca los archivos de origen: solo copia.
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))

from renombrar_y_organizar_notas import extraer_datos, extraer_texto_pdf, hus_corto  # noqa: E402
from verificar_cuv_notas import _resultados_json, _rips_match, normalizar_factura  # noqa: E402

logger = logging.getLogger("notas_acta")

SHARE = Path(r"\\172.16.32.83\factura_electronica_net22")
SUBCARPETA = "FACTURAS_NOTA"
# Un peso de diferencia por redondeo del XML («227055.00» frente a 227.055).
TOLERANCIA = 1.0


@dataclass
class FacturaActa:
    factura: str  # HUS0000523846, como viene en el acta
    aceptado: float = 0.0
    renglones: int = 0
    nota_acta: str = ""  # el número que el área anotó al final del renglón, si lo hay


@dataclass
class NotaPdf:
    archivo: Path
    ne: str = ""
    nota_credito: str = ""
    factura: str = ""


@dataclass
class Resultado:
    factura: str
    aceptado: float
    estado: str = ""
    detalle: str = ""
    ne: str = ""
    nota_credito: str = ""
    nota_acta: str = ""
    valor_nota: float | None = None
    cuv: str = ""
    carpeta_share: str = ""
    pdf: str = ""
    archivos: list[str] = field(default_factory=list)


# ─── El acta ───────────────────────────────────────────────────────────────

_RE_NUMERO_NOTA = re.compile(r"^\D{0,6}(\d{5,8})(?:\.0+)?$")


def leer_acta_y_notas(ruta: Path) -> tuple[str, list[FacturaActa]]:
    """(número del acta, facturas con lo que acepta la IPS en cada una).

    El acta se lee con el mismo lector del motor (`leer_acta`). El número de la
    nota no tiene columna en el formato: el área lo anota a la derecha de la
    tabla, en el primer renglón de cada factura (acta 910, 29-10-2026).
    """
    import openpyxl

    from app.services.acta_conciliacion_excel import leer_acta

    acta = leer_acta(ruta.read_bytes())
    ultima = max(acta.columnas.values())
    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb[acta.hoja]
    facturas: dict[str, FacturaActa] = {}
    for linea in acta.lineas:
        f = facturas.setdefault(linea.factura, FacturaActa(factura=linea.factura))
        f.aceptado += float(linea.acepta_ips or 0)
        f.renglones += 1
        if f.nota_acta:
            continue
        for c in range(ultima + 1, ws.max_column + 1):
            v = ws.cell(row=linea.fila_excel, column=c).value
            m = _RE_NUMERO_NOTA.match(str(v).strip()) if v is not None else None
            if m:
                f.nota_acta = m.group(1)
                break
    wb.close()
    return str(acta.numero_acta or ""), list(facturas.values())


# ─── Los PDF de las notas ─────────────────────────────────────────────────


def leer_pdf(ruta: Path) -> NotaPdf:
    datos = extraer_datos(extraer_texto_pdf(ruta))
    return NotaPdf(
        archivo=ruta,
        ne=datos["nota_electronica"],
        nota_credito=datos["nota_credito"],
        factura=datos["factura"],
    )


def misma_factura(a: str, b: str) -> bool:
    na, nb = normalizar_factura(a), normalizar_factura(b)
    return bool(na) and na == nb


# ─── El share ──────────────────────────────────────────────────────────────


def solo_digitos(s: str) -> str:
    return re.sub(r"\D", "", str(s or ""))


def periodos_del_share(base: Path) -> list[str]:
    try:
        nombres = [p.name for p in base.iterdir() if p.is_dir()]
    except OSError as e:
        logger.error(f"No puedo listar el share {base}: {e}")
        return []
    return sorted((n for n in nombres if re.fullmatch(r"\d{6}", n)), reverse=True)


def buscar_carpeta_nota(base: Path, ne: str, periodos: list[str]) -> Path | None:
    """La carpeta <periodo>/FACTURAS_NOTA/<NE> de la nota. Primero por el
    nombre exacto, que es barato; si en ningún periodo está así, por las
    carpetas cuyo nombre lleve el mismo número («NC336292», «NCDGH336292»)."""
    for p in periodos:
        c = base / p / SUBCARPETA / ne
        if c.is_dir():
            return c
    logger.info(f"  La nota {ne} no está con ese nombre: la busco carpeta por carpeta…")
    for p in periodos:
        raiz = base / p / SUBCARPETA
        logger.info(f"    {p}…")
        try:
            for c in raiz.iterdir():
                if c.is_dir() and solo_digitos(c.name) == ne:
                    return c
        except OSError:
            continue
    return None


def xml_de_la_nota(carpeta: Path) -> Path | None:
    """El AttachedDocument (ad*.xml), que es el que se sube; si no está, el nc*.xml."""
    for patron in ("ad*.xml", "nc*.xml"):
        hallados = sorted(carpeta.glob(patron))
        if hallados:
            return hallados[0]
    return None


def cuv_de_la_nota(carpeta: Path) -> Path | None:
    hallados = sorted(carpeta.glob("ResultadosDoker_*.json")) or sorted(
        carpeta.glob("RIPS/ResultadosDoker_*.json")
    )
    return hallados[-1] if hallados else None


def valor_nota_xml(ruta: Path | None) -> float | None:
    # El mismo lector del robot del SIMED (`cargar_soportes_simed.valor_nota_xml`).
    from cargar_soportes_simed import valor_nota_xml as _valor

    return _valor(ruta)


# ─── El cruce ──────────────────────────────────────────────────────────────


def revisar(
    facturas: list[FacturaActa],
    pdfs: list[NotaPdf],
    base: Path,
    periodos: list[str],
    destino: Path,
) -> tuple[list[Resultado], list[NotaPdf]]:
    """Un resultado por factura del acta, y los PDF que no son de ninguna."""
    resultados: list[Resultado] = []
    usados: set[Path] = set()
    for fa in facturas:
        r = Resultado(factura=fa.factura, aceptado=fa.aceptado, nota_acta=fa.nota_acta)
        resultados.append(r)
        suyos = [p for p in pdfs if misma_factura(p.factura, fa.factura)]
        usados.update(p.archivo for p in suyos)
        if fa.aceptado <= 0:
            r.estado = "SIN_ACEPTADO"
            r.detalle = "La IPS no acepta nada en esta factura: no lleva nota."
            continue
        if not suyos:
            r.estado = "SIN_PDF"
            r.detalle = "Ningún PDF de nota es de esta factura."
            continue
        if len(suyos) > 1:
            r.estado = "VARIOS_PDF"
            r.detalle = "Hay más de un PDF de nota para esta factura: " + ", ".join(
                p.archivo.name for p in suyos
            )
            continue
        pdf = suyos[0]
        r.pdf, r.ne, r.nota_credito = str(pdf.archivo), pdf.ne, pdf.nota_credito
        if not pdf.ne:
            r.estado = "SIN_PDF"
            r.detalle = f"{pdf.archivo.name}: no le pude leer la Nota Electrónica."
            continue
        if fa.nota_acta and fa.nota_acta not in {
            solo_digitos(pdf.nota_credito),
            solo_digitos(pdf.ne),
            solo_digitos(pdf.archivo.stem),
        }:
            r.estado = "NOTA_DISTINTA_AL_ACTA"
            r.detalle = (
                f"El acta dice nota {fa.nota_acta} y el PDF {pdf.archivo.name} es la "
                f"{pdf.nota_credito or pdf.ne}."
            )
            continue
        carpeta = buscar_carpeta_nota(base, pdf.ne, periodos)
        if carpeta is None:
            r.estado = "SIN_NOTA_EN_SHARE"
            r.detalle = f"No hallé la carpeta de la nota {pdf.ne} en el share."
            continue
        r.carpeta_share = str(carpeta)
        de_rips = _rips_match(carpeta)
        if de_rips is not None and de_rips != normalizar_factura(fa.factura):
            r.estado = "FACTURA_NO_CUADRA"
            r.detalle = f"El RIPS de la nota {pdf.ne} es de la factura HUS{de_rips}."
            continue
        cuv = cuv_de_la_nota(carpeta)
        res = _resultados_json(carpeta)
        if cuv is None or res is None:
            r.estado = "SIN_CUV"
            r.detalle = "La nota no tiene ResultadosDoker en el share (sin validar)."
            continue
        if not res.get("ResultState"):
            rechazos = [
                v
                for v in (res.get("ResultadosValidacion") or [])
                if (v.get("Clase") or "").upper() == "RECHAZADO"
            ]
            r.estado = "CUV_RECHAZADO"
            r.detalle = (
                f"{rechazos[0].get('Codigo', '')}: {(rechazos[0].get('Observaciones') or '')[:150]}"
                if rechazos
                else "El Ministerio no le dio CUV."
            )
            continue
        r.cuv = str(res.get("CodigoUnicoValidacion") or "").strip()
        xml = xml_de_la_nota(carpeta)
        if xml is None:
            r.estado = "SIN_XML"
            r.detalle = "La carpeta de la nota no tiene ad*.xml ni nc*.xml."
            continue
        r.valor_nota = valor_nota_xml(xml)
        if r.valor_nota is None or abs(r.valor_nota - fa.aceptado) > TOLERANCIA:
            r.estado = "VALOR_NO_CUADRA"
            r.detalle = (
                f"La nota vale {r.valor_nota} y el acta acepta {fa.aceptado:.0f} en esta factura."
            )
            continue
        corta = hus_corto(fa.factura)
        dest = destino / pdf.ne
        dest.mkdir(parents=True, exist_ok=True)
        for origen, nombre in (
            (pdf.archivo, f"NC_{pdf.ne}_{corta}.pdf"),
            (xml, f"XML_{pdf.ne}_{corta}.xml"),
            (cuv, f"CUV_{pdf.ne}_{corta}.json"),
        ):
            shutil.copyfile(origen, dest / nombre)
            r.archivos.append(str(dest / nombre))
        r.estado = "LISTA"
        r.detalle = "Con CUV, de la misma factura y por el valor que acepta el acta."
    sobran = [p for p in pdfs if p.archivo not in usados]
    return resultados, sobran


def escribir_salidas(
    resultados: list[Resultado], sobran: list[NotaPdf], destino: Path, numero_acta: str
) -> tuple[Path, Path]:
    sufijo = numero_acta or "acta"
    lista = destino / f"lista_notas_acta_{sufijo}.csv"
    reporte = destino / f"reporte_notas_acta_{sufijo}.csv"
    destino.mkdir(parents=True, exist_ok=True)
    with lista.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["NOTA CREDITO", "FACTURA HUS"])
        for r in resultados:
            if r.estado == "LISTA":
                w.writerow([r.ne, hus_corto(r.factura)])
    with reporte.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "factura",
                "aceptado_acta",
                "nota_en_el_acta",
                "nota_electronica",
                "nota_credito_crrp",
                "valor_nota",
                "estado",
                "detalle",
                "cuv",
                "carpeta_share",
                "pdf",
            ]
        )
        for r in resultados:
            w.writerow(
                [
                    r.factura,
                    f"{r.aceptado:.0f}",
                    r.nota_acta,
                    r.ne,
                    r.nota_credito,
                    "" if r.valor_nota is None else f"{r.valor_nota:.0f}",
                    r.estado,
                    r.detalle,
                    r.cuv,
                    r.carpeta_share,
                    r.pdf,
                ]
            )
        for p in sobran:
            w.writerow(
                [
                    p.factura,
                    "",
                    "",
                    p.ne,
                    p.nota_credito,
                    "",
                    "PDF_SIN_FACTURA_EN_EL_ACTA",
                    f"{p.archivo.name} no es de ninguna factura del acta.",
                    "",
                    "",
                    str(p.archivo),
                ]
            )
    return lista, reporte


def pesos(v: float) -> str:
    return "$" + f"{v:,.0f}".replace(",", ".")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--acta", type=Path, required=True, help="Excel del acta (hoja ACTA)")
    ap.add_argument("--pdfs", type=Path, required=True, help="Carpeta con los PDF de las notas")
    ap.add_argument("--destino", type=Path, required=True, help="Carpeta NOTAS que se arma")
    ap.add_argument(
        "--share", type=Path, default=SHARE, help=f"Base del share (por defecto {SHARE})"
    )
    ap.add_argument(
        "--periodos",
        default=None,
        help="AAAAMM separados por coma (por defecto, todos los del share, del más nuevo al más viejo)",
    )
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    numero_acta, facturas = leer_acta_y_notas(args.acta)
    total = sum(f.aceptado for f in facturas)
    print(
        f"Acta {numero_acta}: {len(facturas)} facturas; la IPS acepta {pesos(total)} en "
        f"{sum(1 for f in facturas if f.aceptado > 0)} de ellas."
    )
    # Una sola pasada por la carpeta: en Windows «*.pdf» y «*.PDF» son los
    # mismos archivos, y con dos glob cada nota salía dos veces (VARIOS_PDF).
    pdfs = [
        leer_pdf(p)
        for p in sorted(args.pdfs.iterdir())
        if p.is_file() and p.suffix.lower() == ".pdf"
    ]
    print(f"PDF de notas leídos: {len(pdfs)}")
    for p in pdfs:
        print(
            f"  {p.archivo.name}: Nota Electrónica {p.ne or '¿?'} · NOTA Crédito N° "
            f"{p.nota_credito or '¿?'} · factura {p.factura or '¿?'}"
        )
    if args.periodos:
        periodos = [x.strip() for x in args.periodos.split(",") if x.strip()]
    else:
        periodos = periodos_del_share(args.share)
    if not periodos:
        print(f"No hay periodos para buscar en {args.share}: ¿está conectado el share?")
        return 2

    resultados, sobran = revisar(facturas, pdfs, args.share, periodos, args.destino)
    lista, reporte = escribir_salidas(resultados, sobran, args.destino, numero_acta)

    print("")
    for r in resultados:
        print(
            f"{r.factura}  acepta {pesos(r.aceptado):>12}  nota {r.ne or '-':>8}  "
            f"{r.estado}  {r.detalle}"
        )
    for p in sobran:
        print(f"{p.archivo.name}: PDF_SIN_FACTURA_EN_EL_ACTA (factura {p.factura or '¿?'})")
    listas = [r for r in resultados if r.estado == "LISTA"]
    print("")
    print(
        f"LISTAS PARA SUBIR: {len(listas)} de {sum(1 for r in resultados if r.aceptado > 0)} "
        f"notas, por {pesos(sum(r.aceptado for r in listas))}."
    )
    print(f"Lista para el robot: {lista}")
    print(f"Reporte: {reporte}")
    if listas:
        piloto = min(listas, key=lambda r: r.aceptado)
        print(f"Piloto sugerido (la de menor valor): nota {piloto.ne}, {piloto.factura}.")
    return 0 if len(listas) == sum(1 for r in resultados if r.aceptado > 0) and not sobran else 1


if __name__ == "__main__":
    sys.exit(main())
