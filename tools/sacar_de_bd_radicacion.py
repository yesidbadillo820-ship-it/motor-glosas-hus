"""Saca de la BD de glosas y radicación de Cartera los renglones de una lista de facturas.

Para qué: la extemporaneidad de COOSALUD se cuenta con la radicación del
HOSPITAL (CO-04). Cuando las facturas no vienen en la hoja de Cartera
GLOSAS_Y_DEVOLUCIONES, Yesid manda buscarlas en la BD de Cartera, por ejemplo
«DB GLOSAS Y RADICACION OCT 2026.xlsx» del servidor de glosas (19-10 y
09-11-2026).

Qué hace: lee TODAS las hojas del Excel, sin cambiarlo, y copia a un CSV
(separado por «;») cada renglón donde aparece una de las facturas de la lista,
con su hoja y su número de renglón. La factura se reconoce:
  - escrita como «HUS…» en cualquier celda, o
  - como número solo, en una columna cuyo encabezado diga FACTURA.
«EHUS…» y «HUSE…» no cuentan: son series viejas con el mismo número. Tampoco
cuentan
    «Valor Factura», «Fecha Factura» ni «Total Factura»: con ellas salían
    renglones de otras facturas que valían, por ejemplo, $520.200 (19-10-2026).
El encabezado puede estar en cualquiera de las primeras 10 filas de la hoja.
Cada renglón dice si la columna FACTURA es la misma factura (FACTURA_EN_SU_COLUMNA).
Es el renglón que sirve, junto con el NIT de la entidad (P-172).

Uso (PowerShell, sesión normal, sin administrador):
  cd C:\\motor-glosas\\repo
  py tools\\sacar_de_bd_radicacion.py --excel "<la BD>" --lista "<TXT de facturas>" --salida "<archivo .csv>"

Una BD de un millón de renglones tarda varios minutos: el bot avisa cada
50.000 renglones. Guarda cada hallazgo apenas lo encuentra.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

# «HUS» sola: «EHUS…» y «HUSE…» son series viejas (2011-2018, otras entidades)
# con el mismo número. El 09-11-2026 salieron 674 renglones así en la BD de octubre.
RE_HUS = re.compile(r"(?<![A-Z])HUS0*(\d{5,})(?!\d)", re.I)
RE_FACTURA_SOLA = re.compile(r"\s*(?:HUS)?0*(\d+)\s*", re.I)
NO_ES_EL_NUMERO = ("VALOR", "FECHA", "TOTAL")


def texto(v: object) -> str:
    if v is None:
        return ""
    if hasattr(v, "strftime"):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def numero(factura: str) -> str:
    """HUS0000522791 / HUS522791 / 522791 -> 522791. EHUS… o HUSE… -> «» (otra serie)."""
    m = RE_FACTURA_SOLA.fullmatch(factura)
    return m.group(1).lstrip("0") if m else ""


def leer_lista(ruta: Path) -> set[str]:
    with ruta.open(encoding="utf-8-sig", errors="replace") as fh:
        return {numero(lin) for lin in fh if numero(lin.strip())}


def columnas_factura(celdas: list[str]) -> set[int]:
    """Las columnas cuyo encabezado dice FACTURA y no es un valor ni una fecha."""
    return {
        j
        for j, c in enumerate(celdas)
        if "FACTURA" in c.upper()
        and len(c) <= 30
        and not any(w in c.upper() for w in NO_ES_EL_NUMERO)
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--excel", required=True, help="La BD de Cartera (.xlsx).")
    ap.add_argument("--lista", required=True, help="TXT con una factura por línea.")
    ap.add_argument("--salida", required=True, help="El CSV que se va a escribir.")
    a = ap.parse_args(argv)
    try:
        import openpyxl
    except ImportError:
        print("Falta openpyxl: py -m pip install openpyxl")
        return 1
    excel, lista, salida = Path(a.excel), Path(a.lista), Path(a.salida)
    for p in (excel, lista):
        if not p.is_file():
            print(f"No existe o no se ve: {p}")
            return 1
    buscadas = leer_lista(lista)
    if not buscadas:
        print(f"La lista no trae facturas: {lista}")
        return 1
    print(f"Facturas de la lista: {len(buscadas)}")
    t0 = time.time()
    print(f"Abriendo {excel.name} (si pesa mucho, tarda)...")
    wb = openpyxl.load_workbook(excel, read_only=True, data_only=True)
    halladas: dict[str, int] = {}
    n_filas = 0
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        for ws in wb.worksheets:
            print(f"  Hoja «{ws.title}»...")
            encabezado: list[str] = []
            col_fact: set[int] = set()
            escrito_enc = False
            for i, fila in enumerate(ws.iter_rows(values_only=True), start=1):
                n_filas += 1
                if n_filas % 50000 == 0:
                    print(
                        f"    ... {n_filas:,} renglones leídos en "
                        f"{(time.time() - t0) / 60:.0f} min · {len(halladas)} facturas halladas"
                    )
                celdas = [texto(c) for c in fila]
                if i <= 10 and not col_fact:
                    # El encabezado: 3 o más celdas llenas y una corta que diga
                    # FACTURA (un título largo no cuenta).
                    cols = columnas_factura(celdas)
                    if cols and sum(1 for c in celdas if c) >= 3:
                        encabezado, col_fact = celdas, cols
                        continue
                propias = {
                    numero(celdas[j]) for j in col_fact if j < len(celdas) and celdas[j].strip()
                }
                nums = {m.group(1).lstrip("0") for c in celdas for m in RE_HUS.finditer(c)}
                nums |= propias
                for num in sorted(nums & buscadas):
                    if not escrito_enc:
                        w.writerow(
                            ["HOJA", "RENGLON", "FACTURA", "FACTURA_EN_SU_COLUMNA"] + encabezado
                        )
                        escrito_enc = True
                    halladas[num] = halladas.get(num, 0) + 1
                    w.writerow(
                        [ws.title, i, f"HUS{num.zfill(10)}", "SÍ" if num in propias else "NO"]
                        + celdas
                    )
                    fh.flush()
    wb.close()
    faltan = sorted(buscadas - set(halladas), key=int)
    print()
    print(f"LISTO en {(time.time() - t0) / 60:.0f} min: {n_filas:,} renglones leídos.")
    print(f"  Aparecen {len(halladas)} de {len(buscadas)} facturas.")
    if faltan:
        muestra = ", ".join(f"HUS{n}" for n in faltan[:20])
        print(f"  No aparecen {len(faltan)}: {muestra}{' …' if len(faltan) > 20 else ''}")
    print(f"Suba al chat: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
