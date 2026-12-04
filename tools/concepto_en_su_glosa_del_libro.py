"""concepto_en_su_glosa_del_libro.py — La glosa del libro cuenta una sola vez (PN-62).

20-11-2026. 2.214 glosas contestadas concepto por concepto en «Analizar glosa»
seguían en juego encima de sus 413 glosas del libro: la misma glosa de la entidad
contada dos veces en la plata en juego y en «Vencimientos». Yesid escogió «La del
libro (Recomendado)».

A cada glosa del concepto: su respuesta pasa a su concepto, dentro de la glosa del
libro (si el concepto no tenía una; si el mismo concepto se contestó varias veces,
la más reciente), y la glosa del concepto deja de contarse aparte. No se borra:
queda como «duplicada oculta» y se puede deshacer. Las reglas están en
app/services/concepto_en_su_glosa_del_libro.py. Cada cambio queda en «Auditoría».

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto, --arreglar o
--deshacer. Siempre deja la lista en Excel (fuera del repositorio), con la hora en
el nombre para que otra corrida no la pise. En la pantalla solo muestra cuentas.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántas son (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\concepto_en_su_glosa_del_libro.py

    :: 2) Hacerlo con UNA glosa y mirarla
    venv\\Scripts\\python.exe tools\\concepto_en_su_glosa_del_libro.py --piloto

    :: 3) Hacerlo con todas
    venv\\Scripts\\python.exe tools\\concepto_en_su_glosa_del_libro.py --arreglar

    :: Para devolverlo todo como estaba
    venv\\Scripts\\python.exe tools\\concepto_en_su_glosa_del_libro.py --deshacer

    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:concepto_en_su_glosa_del_libro"
ANCHO = 74


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  La glosa del libro cuenta una sola vez (las glosas del concepto)")
    print("=" * ANCHO)
    print(
        f"  Glosas del concepto, contadas aparte ...... {d['del_concepto']}"
        f"  ({_plata(d['valor_del_concepto'])})"
    )
    print(f"    su respuesta pasa a su concepto ......... {d['pasa_al_concepto']}")
    print(f"    el concepto ya tiene su respuesta ....... {d['ya_tiene']}")
    print(f"    el mismo concepto, contestado otra vez .. {d['repetidas']}")
    print(f"    sin escrito que pasar ................... {d['sin_escrito']}")
    print(f"    su glosa del libro ya está cerrada ...... {d['libro_cerrado']}")
    print(
        f"  Sus glosas del libro (las que cuentan) .... {d['libros']}"
        f"  ({_plata(d['valor_libros'])})"
    )
    print(f"  No se tocan (van a la lista) .............. {d['no_se_unen']}")
    for motivo, n in d["por_motivo"].items():
        print(f"    {motivo:<42} {n}")
    print("=" * ANCHO)


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre: el autodespliegue limpia el repositorio.
    Con la hora en el nombre: una corrida después de --arreglar no pisa la lista
    de lo que se cambió (pasó con la de PN-61 el 19-11-2026)."""
    return Path.home() / "Documents" / f"CONCEPTO_EN_SU_GLOSA_DEL_LIBRO_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(uniones: list[dict], ruta: Path) -> Path:
    """Dos hojas: las que se unen a su glosa del libro, y las que no se tocan."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    se_unen = wb.active
    se_unen.title = "SE UNEN A SU LIBRO"
    se_unen.append(
        [
            "GLOSA",
            "ENTIDAD",
            "CODIGO GLOSA",
            "VALOR OBJETADO",
            "ESCRITO DEL",
            "CONCEPTO DGH",
            "FACTURA DEL CONCEPTO",
            "GLOSA DEL LIBRO",
            "ESTADO DEL LIBRO",
            "VALOR DEL LIBRO",
            "SU RESPUESTA",
        ]
    )
    no = wb.create_sheet("NO SE TOCAN")
    no.append(
        [
            "GLOSA",
            "ENTIDAD",
            "CODIGO GLOSA",
            "VALOR OBJETADO",
            "CONCEPTO DGH",
            "FACTURA DE LA GLOSA",
            "POR QUE NO",
        ]
    )
    for u in uniones:
        base = [f"GL-{u['glosa_id']}", u["eps"], u["codigo"], u["valor_objetado"]]
        if u["motivo"]:
            no.append(base + [u["numero"], u["factura_de_la_glosa"], u["motivo"]])
        else:
            se_unen.append(
                base
                + [
                    u["escrito_del"],
                    u["numero"],
                    u["factura"],
                    f"GL-{u['de_la_glosa']}",
                    u["estado_del_libro"],
                    u["valor_del_libro"],
                    u["respuesta"],
                ]
            )
    for hoja in (se_unen, no):
        for celda in hoja[1]:
            celda.font = Font(bold=True)
        hoja.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Deja de contar aparte las glosas del concepto: cuenta su glosa del libro. "
            "Sin opciones, solo lee."
        )
    )
    p.add_argument("--piloto", action="store_true", help="hacerlo con UNA sola glosa")
    p.add_argument("--arreglar", action="store_true", help="hacerlo con todas")
    p.add_argument("--deshacer", action="store_true", help="devolver todo como estaba")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)

    # Que una tilde no tumbe el comando si la salida se manda a un archivo.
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
    from app.services import concepto_en_su_glosa_del_libro as union

    db = SessionLocal()
    try:
        if args.deshacer:
            r = union.deshacer(db, quien=QUIEN)
            print(
                f"Glosas que vuelven a contarse aparte: {r['devueltas']}  "
                f"(y conceptos que sueltan la respuesta: {r['respuestas_soltadas']})"
            )
            print()
            print("Así quedó:")
            _mostrar(union.diagnostico(db))
            return 0

        d = union.diagnostico(db)
        _mostrar(d)
        ruta = guardar_lista(d["uniones"], args.lista or ruta_de_la_lista(datetime.now()))
        print(f"Lista en Excel: {ruta}")
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Para hacerlo: --piloto (una glosa) o --arreglar (todas).")
            return 0

        r = union.unir(db, quien=QUIEN, solo_una=args.piloto)
        print(
            f"Glosas que dejan de contarse aparte: {r['unidas']}  "
            f"(y respuestas que pasaron a su concepto: {r['respuestas']})"
        )
        if args.piloto and r["glosas"]:
            u = next(x for x in d["uniones"] if x["glosa_id"] == r["glosas"][0])
            print(
                f"  Glosa del piloto: GL-{u['glosa_id']}, el concepto {u['numero']} de la "
                f"glosa GL-{u['de_la_glosa']} del libro (factura {u['factura']})."
            )
            print(
                "  En «Analizar glosa», escriba esa factura: el concepto debe salir con su "
                "respuesta (✓)."
            )
            print(f"  Faltan por hacer: {r['quedan_por_unir']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(union.diagnostico(db))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
