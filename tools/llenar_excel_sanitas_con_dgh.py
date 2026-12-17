"""llenar_excel_sanitas_con_dgh.py — Llena el Excel de SANITAS con la respuesta que ya está en DGH.

17-12-2026 (HUS0000585496). El 900006037.xlsx que mandó SANITAS trae los renglones de
dos facturas: la HUS585496, contestada en el motor, y la HUS581265, contestada en
Dinámica Gerencial (trámite 198582, confirmado el 04-12-2026). Yesid mandó el reporte
de ese trámite (CRRPTRAMITEOBJECION): «esta es la respuesta que debe llevar esa factura».

Qué hace:
1. Lee el reporte del trámite de objeción de DGH de cada factura (uno o varios).
2. Busca cada renglón del Excel de esas facturas entre los conceptos del trámite, por el
   servicio y, si no alcanza, por el código y el valor
   (`app/services/sanitas_con_la_respuesta_de_dgh.py`).
3. Llena ACEPTA (lo aceptado en DGH), NO_ACEPTA (lo glosado menos lo aceptado) y
   OBSERVACIONES_RESPUESTA_GLOSA (el texto de DGH). No toca lo que ya traía respuesta, ni
   las demás facturas, ni ningún valor.
4. Guarda el Excel lleno aparte: el que mandó SANITAS queda como estaba. Si un renglón no
   tiene una respuesta segura, no guarda nada y dice cuál.

Ese Excel se sube en «El Excel para SANITAS», en «Marcar radicada» de la otra factura
(la que sí está en la Bandeja), y el motor lo envía: llena lo que falta con la Bandeja
y deja como vino lo que trae la respuesta de DGH.

No llama a la IA, no entra a ningún portal y no escribe en la base. No muestra datos
del paciente: solo el número de renglón, el ID GLOSA, el código, el servicio y la plata.

En el PC de cartera, en PowerShell con la sesión normal (sin administrador):

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\llenar_excel_sanitas_con_dgh.py --excel "D:\\...\\900006037.xlsx" --dgh "D:\\...\\HUS0000581265.xlsx"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _plata(valor: float) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


def salida_por_defecto(excel: Path) -> Path:
    """Al lado del Excel de SANITAS, en «LLENO_CON_DGH», con el mismo nombre: así no se
    pisa el que mandó SANITAS."""
    return excel.parent / "LLENO_CON_DGH" / excel.name


def informe(resultado: dict) -> list[str]:
    """Lo que la herramienta dice, renglón por renglón, sin datos del paciente."""
    lineas = []
    for f in resultado["facturas"]:
        lineas.append(
            f"{f['factura']} · trámite DGH {f['tramite'] or '(sin número)'} "
            f"({f['estado'] or 'sin estado'}): {f['renglones']} renglones en el Excel, "
            f"{f['ya_traian_respuesta']} ya traían respuesta; glosado {_plata(f['glosado'])}, "
            f"en DGH {_plata(f['valor_en_dgh'])}."
        )
    for r in resultado["renglones"]:
        if r["problema"]:
            estado = f"SIN LLENAR: {r['problema']}"
        else:
            estado = (
                f"{r['codigo_dgh']} {r['respuesta']} · acepta {_plata(r['aceptado'])} · "
                f"no acepta {_plata(r['valor'] - r['aceptado'])}"
            )
        lineas.append(
            f"  fila {r['fila']:>4} · ID {r['id_glosa'] or '-'} · {r['codigo'] or '-'} · "
            f"{r['servicio'][:60]} · {_plata(r['valor'])} → {estado}"
        )
        if r["nota"]:
            lineas.append(f"         ojo: {r['nota']}")
    for aviso in resultado["avisos"]:
        lineas.append(f"AVISO: {aviso}")
    return lineas


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description="Llena el Excel de SANITAS con la respuesta que ya está en DGH."
    )
    p.add_argument("--excel", required=True, help="El 900006037.xlsx que mandó SANITAS.")
    p.add_argument(
        "--dgh",
        required=True,
        action="append",
        help="El reporte del trámite de objeción de DGH (CRRPTRAMITEOBJECION). Va uno por "
        "factura: repita --dgh para varias.",
    )
    p.add_argument("--salida", help="Dónde guardar el Excel lleno (por defecto, LLENO_CON_DGH).")
    args = p.parse_args(argv)

    from app.services import sanitas_con_la_respuesta_de_dgh as dgh
    from app.services import sanitas_desde_la_bandeja as sn

    excel = Path(args.excel)
    try:
        resultado = dgh.llenar(excel.read_bytes(), [Path(ruta).read_bytes() for ruta in args.dgh])
    except (OSError, sn.ExcelMalo, dgh.TramiteMalo) as e:
        print(f"No se pudo: {e}")
        return 2
    for linea in informe(resultado):
        print(linea)
    if not resultado["facturas"]:
        print("Ninguna factura de los reportes de DGH está en ese Excel: no se guardó nada.")
        return 1
    if resultado["excel"] is None:
        if resultado["problemas"]:
            print(
                f"No se guardó nada: {len(resultado['problemas'])} renglón(es) sin una "
                "respuesta segura (arriba dice cuáles)."
            )
        else:
            print("No hay nada que llenar: esos renglones ya traían respuesta.")
        return 1
    destino = Path(args.salida) if args.salida else salida_por_defecto(excel)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resultado["excel"])
    aceptado = sum(f["aceptado"] for f in resultado["facturas"])
    no_aceptado = sum(f["no_aceptado"] for f in resultado["facturas"])
    print(
        f"Listo: {resultado['llenados']} renglones llenos (acepta {_plata(aceptado)}, no "
        f"acepta {_plata(no_aceptado)}). Guardado en {destino}"
    )
    print(
        "Súbalo en «El Excel para SANITAS», en «Marcar radicada» de la factura que está en "
        "la Bandeja, y envíe desde el motor."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
