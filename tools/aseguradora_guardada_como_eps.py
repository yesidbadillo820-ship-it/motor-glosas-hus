"""aseguradora_guardada_como_eps.py — La ARL o el SOAT de SURA guardados como «SURA EPS».

23-11-2026. La HUS0000574652 (glosa #9444, de SEGUROS DE VIDA SURAMERICANA S.A.,
la ARL, NIT 890903790) salió escrita a nombre de «SURA EPS». Entró antes del
17-11-2026, cuando la importación del libro todavía cambiaba a «SURA EPS» todo
nombre que tuviera «SURA», también «SURAMERICANA». Ese día se arregló la
importación; las glosas que ya estaban siguieron con el nombre malo, y «Analizar»
lo usa.

A cada glosa guardada como «SURA EPS» cuyo tercero es una aseguradora (su nombre
dice SEGUROS, ARL, SOAT o RIESGOS) le pone el nombre de su tercero, tal como lo
trae el libro. No toca la plata, ni el estado, ni el escrito. Las reglas están en
app/services/aseguradora_guardada_como_eps.py. Cada cambio queda en «Auditoría».

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto, --arreglar o
--deshacer. Siempre deja la lista en Excel (fuera del repositorio), con la hora en
el nombre. En la pantalla solo muestra cuentas y nombres de entidades.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántas son (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\aseguradora_guardada_como_eps.py

    :: 2) Hacerlo con UNA glosa y mirarla
    venv\\Scripts\\python.exe tools\\aseguradora_guardada_como_eps.py --piloto

    :: 3) Hacerlo con todas
    venv\\Scripts\\python.exe tools\\aseguradora_guardada_como_eps.py --arreglar

    :: Para devolverlo todo como estaba
    venv\\Scripts\\python.exe tools\\aseguradora_guardada_como_eps.py --deshacer

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:aseguradora_guardada_como_eps"
ANCHO = 74


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  Aseguradoras guardadas como «SURA EPS»")
    print("=" * ANCHO)
    print(f"  Glosas con el nombre malo ................ {d['total']}  ({_plata(d['valor'])})")
    for nombre, n in d["por_nombre"].items():
        print(f"    quedan como {nombre[:44]:<44} {n}")
    print("=" * ANCHO)


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre: el autodespliegue limpia el repositorio."""
    return Path.home() / "Documents" / f"ASEGURADORA_GUARDADA_COMO_EPS_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(filas: list[dict], ruta: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hoja = wb.active
    hoja.title = "CAMBIAN DE NOMBRE"
    hoja.append(
        [
            "GLOSA",
            "FACTURA",
            "ENTIDAD GUARDADA",
            "QUEDA COMO",
            "NIT",
            "PLAN",
            "ESTADO",
            "VALOR OBJETADO",
        ]
    )
    for f in filas:
        hoja.append(
            [
                f"GL-{f['glosa_id']}",
                f["factura"],
                f["entidad_guardada"],
                f["queda"],
                f["nit"],
                f["codigo_plan"],
                f["estado"],
                f["valor_objetado"],
            ]
        )
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    hoja.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Les pone su nombre a las aseguradoras guardadas como «SURA EPS». Sin opciones, "
            "solo lee."
        )
    )
    p.add_argument("--piloto", action="store_true", help="hacerlo con UNA sola glosa")
    p.add_argument("--arreglar", action="store_true", help="hacerlo con todas")
    p.add_argument("--deshacer", action="store_true", help="devolver todo como estaba")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)

    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    if sum((args.piloto, args.arreglar, args.deshacer)) > 1:
        print(
            "Escoja una: --piloto (una glosa), --arreglar (todas) o --deshacer. No se cambió nada."
        )
        return 2

    from app.database import SessionLocal
    from app.services import aseguradora_guardada_como_eps as aseg

    db = SessionLocal()
    try:
        if args.deshacer:
            r = aseg.deshacer(db, quien=QUIEN)
            print(f"Glosas que vuelven a su nombre de antes: {r['devueltas']}")
            print()
            print("Así quedó:")
            _mostrar(aseg.diagnostico(db))
            return 0

        d = aseg.diagnostico(db)
        _mostrar(d)
        ruta = guardar_lista(d["filas"], args.lista or ruta_de_la_lista(datetime.now()))
        print(f"Lista en Excel: {ruta}")
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Para hacerlo: --piloto (una glosa) o --arreglar (todas).")
            return 0

        r = aseg.arreglar(db, quien=QUIEN, solo_una=args.piloto)
        print(f"Glosas que quedan con su nombre: {r['cambiadas']}")
        if args.piloto and r["glosas"]:
            f = next(x for x in d["filas"] if x["glosa_id"] == r["glosas"][0])
            print(
                f"  Glosa del piloto: GL-{f['glosa_id']} (factura {f['factura']}), "
                f"ahora «{f['queda']}»."
            )
            print(
                "  En la Bandeja, ábrala y dele «Abrir en Analizar»: la entidad debe salir "
                "con ese nombre."
            )
            print(f"  Faltan por hacer: {r['quedan']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(aseg.diagnostico(db))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
