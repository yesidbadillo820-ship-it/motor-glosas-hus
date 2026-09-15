"""cargar_anexo_soportes.py — Carga al motor el anexo técnico de soportes.

PARA QUÉ. Contra una glosa de soportes solo gana el soporte, y el documento que
dice **cuáles son exigibles** es un anexo técnico. Hoy el motor no tiene
ninguno cargado, y por eso tiene PROHIBIDO afirmar que los cumple: en la primera
tanda de la mesa de pruebas (14-09-2026) tres dictámenes juraron cumplir el
Anexo Técnico 1 de la Resolución 2284 de 2023, y la entidad solo tenía que
abrirlo para tumbarlos.

Este bot carga el anexo desde un Excel o un CSV que arme el área a partir del
PDF oficial. El día que se cargue, el motor deja de estar a ciegas: puede decir
qué soporte exige el anexo para ese servicio, y la prohibición se levanta sola.

EL ARCHIVO QUE HAY QUE ARMAR — dos columnas, una fila por soporte exigible:

    SERVICIO                | SOPORTE
    ------------------------|------------------------------------------
    internación             | Epicrisis
    internación             | Factura electrónica de venta
    urgencias               | Hoja de atención de urgencias
    ...

El nombre del servicio se escribe como lo diga el anexo. No se inventa nada:
lo que no esté en el PDF no entra.

CORRE EN EL PC DEL MOTOR, con la sesión normal del auditor:

    venv\\Scripts\\python.exe tools\\cargar_anexo_soportes.py --entrada "ANEXO1.xlsx"
    venv\\Scripts\\python.exe tools\\cargar_anexo_soportes.py --entrada "ANEXO1.xlsx" --aplicar

Sin --aplicar solo muestra lo que cargaría.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANEXOS_VALIDOS = ("1885-2024-A1", "2284-2023-A1", "3047-2008-A5")


def _filas(ruta: Path) -> list[tuple[str, str]]:
    """(servicio, soporte) del Excel o del CSV. La primera fila es el encabezado."""
    if ruta.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
        try:
            filas = list(wb.active.iter_rows(values_only=True))
        finally:
            wb.close()
    else:
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            filas = [tuple(r) for r in csv.reader(f, delimiter=";" if ";" in f.readline() else ",")]
            f.seek(0)
            filas = [tuple(r) for r in csv.reader(f)]
    salida = []
    for fila in filas[1:]:
        if not fila or len(fila) < 2:
            continue
        servicio = str(fila[0] or "").strip()
        soporte = str(fila[1] or "").strip()
        if servicio and soporte:
            salida.append((servicio, soporte))
    return salida


def armar(filas: list[tuple[str, str]], anexo: str, fuente: str, quien: str, fecha: str) -> dict:
    servicios: dict[str, list[str]] = defaultdict(list)
    for servicio, soporte in filas:
        if soporte not in servicios[servicio]:
            servicios[servicio].append(soporte)
    return {
        "_meta": {"fuente": fuente, "transcrito_por": quien, "fecha": fecha},
        "anexos": {anexo: {"servicios": dict(servicios)}},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Carga el anexo técnico de soportes al motor.")
    ap.add_argument("--entrada", required=True, help="Excel o CSV con SERVICIO | SOPORTE")
    ap.add_argument("--anexo", default="1885-2024-A1", choices=ANEXOS_VALIDOS)
    ap.add_argument("--fuente", default="", help="de qué PDF oficial se transcribió")
    ap.add_argument("--quien", default="", help="quién lo transcribió")
    ap.add_argument("--fecha", default="", help="AAAA-MM-DD")
    ap.add_argument("--aplicar", action="store_true", help="guardar de verdad")
    args = ap.parse_args(argv)

    ruta = Path(args.entrada)
    if not ruta.is_file():
        print(f"No encuentro el archivo: {ruta}")
        return 2

    filas = _filas(ruta)
    if not filas:
        print("El archivo no trae ninguna fila con SERVICIO y SOPORTE. No se carga nada.")
        return 2

    datos = armar(filas, args.anexo, args.fuente, args.quien, args.fecha)
    servicios = datos["anexos"][args.anexo]["servicios"]

    print("=" * 78)
    print(f" ANEXO DE SOPORTES — {args.anexo}")
    print("=" * 78)
    for servicio, soportes in servicios.items():
        print(f"  {servicio}  ({len(soportes)} soporte(s))")
        for s in soportes:
            print(f"      · {s}")
    print()
    print(
        f"Servicios: {len(servicios)}   ·   Soportes en total: {sum(map(len, servicios.values()))}"
    )

    faltan = [
        c
        for c, v in (("--fuente", args.fuente), ("--quien", args.quien), ("--fecha", args.fecha))
        if not v
    ]
    if faltan:
        print(f"\nOJO: falta {', '.join(faltan)}. Sin eso nadie sabrá de dónde salió este anexo.")

    from app.services.anexos_soportes import _RUTA

    if not args.aplicar:
        print("\nNada se guardó. Para cargarlo de verdad, vuelva a correr con --aplicar")
        print(f"Se guardaría en: {_RUTA}")
        return 0

    destino = Path(_RUTA)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nCargado en {destino}")
    print("El motor ya puede decir qué soportes exige el anexo, y se le levanta la")
    print("prohibición de afirmar que los cumple.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
