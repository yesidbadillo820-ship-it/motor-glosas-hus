"""fecha_de_recepcion_del_libro.py — La fecha de recepción de verdad, a las glosas sin ella.

19-11-2026 (PN-53). El 13-11 el PC mostró 3.082 glosas contestadas con «Analizar
glosa» sin fecha de recepción ($ 890.241.866): sin ella no se les cuenta el
plazo. Yesid escogió «Buscarles la fecha real»: «El motor busca la fecha en los
libros de recepción que ya se cargaron y la pone solo donde la encuentre. A las
demás no se les inventa ninguna: quedan en una lista».

La fecha sale de las glosas que entraron por el libro de recepción con la misma
factura y la misma etapa, y solo cuando dan UNA fecha segura (las reglas están
en app/services/fecha_de_recepcion_del_libro.py). No se toca el escrito, el
estado, la plata ni la fecha de radicación. Cada fecha puesta queda en el
registro de la glosa (FECHA_RECEPCION_DEL_LIBRO), con la glosa de donde salió.

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto o --arreglar.
Siempre deja la lista en Excel (fuera del repositorio): las que se encontraron y
las que no, con el porqué. En la pantalla solo muestra cuentas.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántas se encuentran (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\fecha_de_recepcion_del_libro.py

    :: 2) Poner la fecha a UNA glosa, abrirla y mirarla
    venv\\Scripts\\python.exe tools\\fecha_de_recepcion_del_libro.py --piloto

    :: 3) Poner la fecha a todas las que se encontraron
    venv\\Scripts\\python.exe tools\\fecha_de_recepcion_del_libro.py --arreglar

    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:fecha_de_recepcion_del_libro"
ANCHO = 74


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  Glosas en juego sin fecha de recepción, y su fecha en el libro")
    print("=" * ANCHO)
    print(
        f"  Sin fecha de recepción .................. {d['sin_fecha']}  ({_plata(d['valor_sin_fecha'])})"
    )
    print(
        f"  Con fecha en el libro ................... {d['encontradas']}  ({_plata(d['valor_encontradas'])})"
    )
    for como, n in d["por_como"].items():
        if n:
            print(f"    {como:<40} {n}")
    print(f"    con esa fecha quedarían vencidas ...... {d['quedarian_vencidas']}")
    print(f"  Sin fecha segura (van a la lista) ....... {d['no_encontradas']}")
    for motivo, n in d["por_motivo"].items():
        print(f"    {motivo:<40} {n}")
    print("=" * ANCHO)


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre: el autodespliegue limpia el repositorio.
    Con la hora en el nombre: el 19-11-2026, un ensayo corrido después de
    --arreglar pisó la lista de lo que se había cambiado (PN-62)."""
    return Path.home() / "Documents" / f"FECHAS_RECEPCION_DEL_LIBRO_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(hallazgos: list[dict], ruta: Path) -> Path:
    """Dos hojas: las que tienen fecha en el libro y las que no, con el porqué."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    con = wb.active
    con.title = "CON FECHA EN EL LIBRO"
    con.append(
        [
            "GLOSA",
            "FACTURA",
            "CODIGO GLOSA",
            "ENTIDAD",
            "VALOR OBJETADO",
            "ESCRITO DEL",
            "FECHA DEL LIBRO",
            "COMO SE ENCONTRO",
            "GLOSA DEL LIBRO",
        ]
    )
    sin = wb.create_sheet("SIN FECHA SEGURA")
    sin.append(
        [
            "GLOSA",
            "FACTURA",
            "CODIGO GLOSA",
            "ENTIDAD",
            "VALOR OBJETADO",
            "ESCRITO DEL",
            "POR QUE NO",
            "GLOSAS DEL LIBRO DE ESA FACTURA",
        ]
    )
    for h in hallazgos:
        base = [
            f"GL-{h['glosa_id']}",
            h["factura"],
            h["codigo_glosa"],
            h["eps"],
            h["valor_objetado"],
            h["escrito"],
        ]
        if h["fecha"]:
            con.append(base + [h["fecha"], h["como"], f"GL-{h['de_la_glosa']}"])
        else:
            sin.append(base + [h["motivo"], ", ".join(f"GL-{i}" for i in h["gemelas"])])
    for hoja in (con, sin):
        for celda in hoja[1]:
            celda.font = Font(bold=True)
        hoja.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Pone a las glosas sin fecha de recepción la de su libro. Sin opciones, solo lee."
    )
    p.add_argument("--piloto", action="store_true", help="poner la fecha a UNA sola glosa")
    p.add_argument("--arreglar", action="store_true", help="ponerla a todas las encontradas")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)

    # Que una tilde no tumbe el comando si la salida se manda a un archivo.
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    if args.piloto and args.arreglar:
        print("Escoja una: --piloto (una glosa) o --arreglar (todas). No se cambió nada.")
        return 2

    from app.database import SessionLocal
    from app.services import fecha_de_recepcion_del_libro as fechas

    hoy = date.today()
    db = SessionLocal()
    try:
        d = fechas.diagnostico(db, hoy=hoy)
        _mostrar(d)
        ruta = guardar_lista(d["hallazgos"], args.lista or ruta_de_la_lista(datetime.now()))
        print(f"Lista en Excel: {ruta}")
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Para poner las fechas: --piloto (una glosa) o --arreglar (todas).")
            return 0

        r = fechas.poner_fechas(db, quien=QUIEN, solo_una=args.piloto, hoy=hoy)
        print(f"Fechas puestas: {r['puestas']}")
        if args.piloto and r["glosas"]:
            print(f"  Glosa del piloto: GL-{r['glosas'][0]}. Ábrala y mire su fecha de recepción.")
            print(f"  Faltan por poner: {r['quedan_por_poner']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(fechas.diagnostico(db, hoy=hoy))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
