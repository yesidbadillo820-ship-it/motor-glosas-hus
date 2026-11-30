"""copias_de_la_caja_de_conceptos.py — Cuántas copias viejas de la caja de conceptos siguen aparte.

28-11-2026. Pendiente de la bitácora del 23-11 (16:30), PN-82: «Contar, solo leyendo,
cuántas glosas creadas desde la caja de conceptos siguen aparte (sin el número del
concepto en el texto)». Antes del 23-11, cada «Analizar» con un concepto escogido en la
caja «Conceptos vinculados a esta factura» creaba una glosa nueva, que se contaba aparte
de la glosa del libro. Desde ese día se ocultan cuando se vuelve a analizar su concepto,
pero las que nadie vuelve a analizar siguen contando doble en la plata en juego y en
«Vencimientos». La herramienta de PN-62 no las ve, porque no traen el número del concepto.

30-11-2026, P-267. Yesid escogió «Ocultar las 168 (Recomendado)»: las que esta
herramienta marca «Se oculta» se ocultan sin volver a analizar su concepto, con su nota
en «Auditoría» y con --deshacer, como la herramienta de PN-62. Solo las de un concepto
que es el único de su factura con su código, su vuelta y su valor: si hay dos, no se
adivina. Las reglas están en app/services/copias_de_la_caja_de_conceptos.py (cuáles) y en
app/services/ocultar_copias_de_la_caja.py (cómo se ocultan y cómo se deshace).

SOLO LEE, salvo que se le pase --piloto, --arreglar o --deshacer. Siempre deja la lista en
Excel en Documentos (fuera del repositorio), con la hora en el nombre. En la pantalla solo
muestra cuentas.

USO  (PowerShell, sesión normal, sin administrador)

    cd C:\\motor-glosas\\repo

    :: 1) Contar (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\copias_de_la_caja_de_conceptos.py

    :: 2) Ocultar las copias de UN concepto y mirarlo en la pantalla
    venv\\Scripts\\python.exe tools\\copias_de_la_caja_de_conceptos.py --piloto

    :: 3) Ocultar todas las «Se oculta»
    venv\\Scripts\\python.exe tools\\copias_de_la_caja_de_conceptos.py --arreglar

    :: Para devolverlo todo como estaba
    venv\\Scripts\\python.exe tools\\copias_de_la_caja_de_conceptos.py --deshacer

    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:copias_de_la_caja_de_conceptos"
ANCHO = 78


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _cuantos(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _mostrar(d: dict) -> None:
    from app.services.copias_de_la_caja_de_conceptos import QUE_PASA
    from app.services.ocultar_copias_de_la_caja import cuentas

    print("=" * ANCHO)
    print("  Copias viejas de la caja de conceptos que siguen contándose aparte")
    print("=" * ANCHO)
    print(
        f"  Copias a la vista ..................... {d['copias']}  ({_plata(d['valor'])})"
        f"  en {_cuantos(d['facturas'], 'factura', 'facturas')}"
    )
    for clase, que in QUE_PASA.items():
        fila = d["por_clase"][clase]
        if fila["copias"]:
            print(f"    {fila['copias']:>6}  ({_plata(fila['valor'])})  {que}")
    print(
        f"  No se cuentan aquí: {d['con_numero_de_pn62']} con el número del concepto en el "
        "texto (son de la herramienta de PN-62)."
    )
    c = cuentas(d)
    print(
        f"  Se pueden ocultar sin volver a analizar (P-267): {c['se_ocultan']}  "
        f"({_plata(c['valor'])})  de {_cuantos(c['conceptos'], 'concepto', 'conceptos')}"
    )
    if c["sin_concepto"]:
        print(
            f"    No se tocan {c['sin_concepto']} «Se oculta» ({_plata(c['valor_sin_concepto'])}): "
            "su factura tiene dos conceptos así y no se sabe de cuál es cada una."
        )
    print("=" * ANCHO)


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre: el autodespliegue limpia el repositorio. Con la
    hora en el nombre, para que otra corrida no la pise."""
    return Path.home() / "Documents" / f"COPIAS_DE_LA_CAJA_DE_CONCEPTOS_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(lista: list[dict], ruta: Path) -> Path:
    """Una hoja: cada copia, con su glosa del libro, sus conceptos y qué le pasaría."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hoja = wb.active
    hoja.title = "COPIAS APARTE"
    hoja.append(
        [
            "GLOSA",
            "ENTIDAD",
            "FACTURA",
            "CODIGO GLOSA",
            "VALOR OBJETADO",
            "ETAPA",
            "ESTADO",
            "CREADA",
            "GLOSA DEL LIBRO",
            "CONCEPTOS",
            "QUE LE PASA",
            "GEMELAS SIN RESPUESTA",
            "CONCEPTO QUE CONTESTA",
        ]
    )
    for c in lista:
        hoja.append(
            [
                f"GL-{c['glosa_id']}",
                c["eps"],
                c["factura"],
                c["codigo"],
                c["valor_objetado"],
                c["etapa"],
                c["estado"],
                c["creada"],
                ", ".join(f"GL-{i}" for i in c["libros"]),
                ", ".join(str(i) for i in c["conceptos"]),
                c["que_pasa"],
                c["faltan"] or "",
                c["concepto"] or "",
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
            "Cuenta las copias viejas de la caja de conceptos que siguen contándose aparte. "
            "Sin opciones, solo lee. Con --piloto o --arreglar, oculta las «Se oculta» (P-267)."
        )
    )
    p.add_argument("--piloto", action="store_true", help="ocultar las copias de UN concepto")
    p.add_argument("--arreglar", action="store_true", help="ocultar todas las «Se oculta»")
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
            "Escoja una: --piloto (un concepto), --arreglar (todas) o --deshacer. "
            "No se cambió nada."
        )
        return 2

    from app.database import SessionLocal
    from app.services import copias_de_la_caja_de_conceptos as copias
    from app.services import ocultar_copias_de_la_caja as ocultar

    escribe = args.piloto or args.arreglar or args.deshacer
    print(
        "Leyendo la base del motor…"
        if escribe
        else "Leyendo la base del motor (no se cambia nada)…",
        flush=True,
    )
    db = SessionLocal()
    try:
        if args.deshacer:
            r = ocultar.deshacer(db, quien=QUIEN)
            print(
                f"Copias que vuelven a contarse aparte: {r['devueltas']}  "
                f"(y conceptos que sueltan la respuesta: {r['respuestas_soltadas']})"
            )
            if r["no_se_tocan"]:
                print(
                    f"  No se devolvieron {r['no_se_tocan']}: alguien las trabajó después "
                    "(por ejemplo, se volvió a analizar su concepto)."
                )
            print()
            print("Así quedó:")
            _mostrar(copias.diagnostico(db))
            return 0

        d = copias.diagnostico(db)
        _mostrar(d)
        ruta = guardar_lista(d["lista"], args.lista or ruta_de_la_lista(datetime.now()))
        print(f"Lista en Excel: {ruta}")
        if not escribe:
            ejemplo = copias.ejemplo(d, copias.SE_OCULTA)
            if ejemplo:
                print(
                    f"Para mirar una en la pantalla: GL-{ejemplo['glosa_id']}, factura "
                    f"{ejemplo['factura']} (su glosa del libro: GL-{ejemplo['libros'][0]})."
                )
            print(
                "Solo se leyó. Para ocultar las «Se oculta» sin volver a analizar (P-267): "
                "--piloto (las de un concepto) y después --arreglar (todas)."
            )
            return 0

        r = ocultar.ocultar(db, quien=QUIEN, solo_uno=args.piloto)
        print(
            f"Copias que dejan de contarse aparte: {r['ocultas']}  (de "
            f"{_cuantos(r['conceptos'], 'concepto', 'conceptos')}; respuestas que pasaron a "
            f"su concepto: {r['respuestas']})"
        )
        if args.piloto and r["hechos"]:
            h = r["hechos"][0]
            print(
                f"  Piloto: {', '.join(f'GL-{i}' for i in h['copias'])}, del concepto "
                f"{h['concepto_id']} ({h['codigo']}) de la glosa GL-{h['libro_id']} del libro, "
                f"factura {h['factura']}."
            )
            if h["con_respuesta"]:
                print(
                    "  En «Analizar glosa», escriba esa factura: el concepto debe salir con su "
                    "respuesta (✓), y la copia ya no sale en la Bandeja."
                )
            else:
                print(
                    "  La copia ya no sale en la Bandeja. El concepto sigue sin respuesta: "
                    "ninguna copia tenía escrito."
                )
            if r["quedan"]:
                print(f"  Faltan por ocultar: {r['quedan']} (con --arreglar).")
            else:
                print("  No falta ninguna: --arreglar no tiene nada más que hacer.")
        print()
        print("Así quedó:")
        _mostrar(copias.diagnostico(db))
        return 0
    finally:
        db.rollback()  # lo que se cambió ya quedó guardado; lo demás no queda abierto
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
