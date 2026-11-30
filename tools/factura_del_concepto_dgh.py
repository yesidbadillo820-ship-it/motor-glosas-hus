"""factura_del_concepto_dgh.py — La factura de las glosas que no la tienen, del concepto del DGH.

19-11-2026 (PN-61). 2.896 glosas sin fecha de recepción tampoco tenían número de
factura. El texto pegado de 2.206 trae, en su segunda columna, el número interno
de un concepto del DGH que el motor ya tiene guardado (de una sola factura y con
el mismo código de glosa). Yesid escogió «Sí, con ensayo y piloto».

La glosa recibe la factura de ese concepto y, si no tiene fecha de recepción, la
de la glosa del libro del concepto (las reglas están en
app/services/factura_del_concepto_dgh.py). No se toca el escrito, el estado ni la
plata. Cada cambio queda en «Auditoría».

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto o --arreglar.
Siempre deja la lista en Excel (fuera del repositorio): las que reciben factura y
las que no, con el porqué. En la pantalla solo muestra cuentas.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántas se encuentran (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\factura_del_concepto_dgh.py

    :: 2) Poner la factura a UNA glosa, abrirla y mirarla
    venv\\Scripts\\python.exe tools\\factura_del_concepto_dgh.py --piloto

    :: 3) Ponerla a todas las que se encontraron
    venv\\Scripts\\python.exe tools\\factura_del_concepto_dgh.py --arreglar

    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:factura_del_concepto_dgh"
ANCHO = 74


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  Glosas sin factura, y la factura del concepto del DGH que nombra su texto")
    print("=" * ANCHO)
    print(
        f"  Sin factura (y sin fecha) ............... {d['sin_factura']}  ({_plata(d['valor_sin_factura'])})"
    )
    print(
        f"  Con la factura del concepto del DGH ..... {d['con_factura']}  ({_plata(d['valor_con_factura'])})"
    )
    print(f"    y con la fecha de su libro ............ {d['con_fecha']}")
    print(f"    la factura sí, la fecha no ............ {d['sin_fecha_aunque_factura']}")
    print(f"    su glosa del libro sigue en juego ..... {d['libro_en_juego']}")
    print(f"  Sin factura segura (van a la lista) ..... {d['no_encontradas']}")
    for motivo, n in d["por_motivo"].items():
        print(f"    {motivo:<40} {n}")
    print("=" * ANCHO)


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre: el autodespliegue limpia el repositorio.
    Con la hora en el nombre: el 19-11-2026, un ensayo corrido después de
    --arreglar pisó la lista de lo que se había cambiado (PN-62)."""
    return Path.home() / "Documents" / f"FACTURA_DEL_CONCEPTO_DGH_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(hallazgos: list[dict], ruta: Path) -> Path:
    """Dos hojas: las que reciben la factura del concepto y las que no, con el porqué."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    con = wb.active
    con.title = "CON FACTURA DEL DGH"
    con.append(
        [
            "GLOSA",
            "ENTIDAD",
            "CODIGO GLOSA",
            "VALOR OBJETADO",
            "ESCRITO DEL",
            "CONCEPTO DGH",
            "FACTURA",
            "GLOSA DEL LIBRO",
            "FECHA DE RECEPCION",
            "SIN FECHA PORQUE",
        ]
    )
    sin = wb.create_sheet("SIN FACTURA SEGURA")
    sin.append(["GLOSA", "ENTIDAD", "CODIGO GLOSA", "VALOR OBJETADO", "ESCRITO DEL", "POR QUE NO"])
    for h in hallazgos:
        base = [f"GL-{h['glosa_id']}", h["eps"], h["codigo"], h["valor_objetado"], h["escrito"]]
        if h["factura"]:
            con.append(
                base
                + [
                    h["numero"],
                    h["factura"],
                    f"GL-{h['de_la_glosa']}",
                    h["fecha"] or ("ya tenía" if h["ya_tenia_fecha"] else ""),
                    h["sin_fecha_porque"],
                ]
            )
        else:
            sin.append(base + [h["motivo"]])
    for hoja in (con, sin):
        for celda in hoja[1]:
            celda.font = Font(bold=True)
        hoja.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Pone a las glosas sin factura la del concepto del DGH. Sin opciones, solo lee."
    )
    p.add_argument("--piloto", action="store_true", help="poner la factura a UNA sola glosa")
    p.add_argument("--arreglar", action="store_true", help="ponerla a todas las encontradas")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)

    # Que una tilde no tumbe el comando si la salida se manda a un archivo.
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue como está: solo cambia cómo se ven las tildes

    if args.piloto and args.arreglar:
        print("Escoja una: --piloto (una glosa) o --arreglar (todas). No se cambió nada.")
        return 2

    from app.database import SessionLocal
    from app.services import factura_del_concepto_dgh as facturas

    hoy = date.today()
    db = SessionLocal()
    try:
        d = facturas.diagnostico(db, hoy=hoy)
        _mostrar(d)
        ruta = guardar_lista(d["hallazgos"], args.lista or ruta_de_la_lista(datetime.now()))
        print(f"Lista en Excel: {ruta}")
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Para ponerlas: --piloto (una glosa) o --arreglar (todas).")
            return 0

        r = facturas.poner_facturas(db, quien=QUIEN, solo_una=args.piloto, hoy=hoy)
        print(f"Facturas puestas: {r['puestas']}  (y fechas de recepción: {r['fechas']})")
        if args.piloto and r["glosas"]:
            print(f"  Glosa del piloto: GL-{r['glosas'][0]}. Ábrala y mire su factura y su fecha.")
            print(f"  Faltan por poner: {r['quedan_por_poner']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(facturas.diagnostico(db, hoy=hoy))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
