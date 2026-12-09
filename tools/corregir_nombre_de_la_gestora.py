"""corregir_nombre_de_la_gestora.py — VANESSA OSPINA → VANESA OSPINA en la pre-auditoría.

PA-03 (27-11-2026): son la misma gestora, y en el consolidado salían como dos. Los
registros de julio y agosto guardan «VANESSA OSPINA»; los de después, «VANESA OSPINA»,
el nombre de su usuario en el motor. Yesid, 09-12-2026 (P-271, G-73): «Corregir con una
herramienta con piloto».

Cambia solo el nombre de quien auditó (columna `auditor`) en las facturas y en los
eventos de la pre-auditoría. No toca la plata, ni el estado, ni nada más. Las reglas
están en app/services/nombre_de_la_gestora.py, y cada cambio queda en «Registro de actividad».

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto, --arreglar o
--deshacer.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántos son (no cambia nada)
    venv\\Scripts\\python.exe tools\\corregir_nombre_de_la_gestora.py

    :: 2) Hacerlo con UN registro y mirarlo
    venv\\Scripts\\python.exe tools\\corregir_nombre_de_la_gestora.py --piloto

    :: 3) Hacerlo con todos
    venv\\Scripts\\python.exe tools\\corregir_nombre_de_la_gestora.py --arreglar

    :: Para devolverlo todo como estaba
    venv\\Scripts\\python.exe tools\\corregir_nombre_de_la_gestora.py --deshacer

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:corregir_nombre_de_la_gestora"
ANCHO = 74


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  El nombre de la gestora en la pre-auditoría (PA-03)")
    print("=" * ANCHO)
    for tabla, cuenta in d["por_tabla"].items():
        print(f"  {tabla}")
        for nombre, n in cuenta.items():
            print(f"    {nombre:<40} {n}")
    print(f"  Registros por corregir ................... {d['por_corregir']}")
    print("=" * ANCHO)


def main(argv: list[str] | None = None, *, sesion=None) -> int:
    p = argparse.ArgumentParser(
        description="VANESSA OSPINA → VANESA OSPINA en la pre-auditoría. Sin opciones, solo lee."
    )
    p.add_argument("--piloto", action="store_true", help="hacerlo con UN solo registro")
    p.add_argument("--arreglar", action="store_true", help="hacerlo con todos")
    p.add_argument("--deshacer", action="store_true", help="devolver todo como estaba")
    args = p.parse_args(argv)

    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    if sum((args.piloto, args.arreglar, args.deshacer)) > 1:
        print(
            "Escoja una: --piloto (un registro), --arreglar (todos) o --deshacer. No se cambió nada."
        )
        return 2

    from app.services import nombre_de_la_gestora as ng

    if sesion is None:
        from app.database import SessionLocal

        sesion = SessionLocal
    db = sesion()
    try:
        if args.deshacer:
            r = ng.deshacer(db, quien=QUIEN)
            print(f"Registros que vuelven al nombre de antes: {r['devueltos']}")
            print()
            print("Así quedó:")
            _mostrar(ng.diagnostico(db))
            return 0

        _mostrar(ng.diagnostico(db))
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Para hacerlo: --piloto (un registro) o --arreglar (todos).")
            return 0

        r = ng.corregir(db, quien=QUIEN, solo_uno=args.piloto)
        print(f"Registros corregidos: {r['corregidos']}")
        if args.piloto and r["registros"]:
            tabla, registro_id = r["registros"][0]
            print(f"  Registro del piloto: {tabla} n.º {registro_id}.")
            print(
                "  En la pre-auditoría, abra el consolidado: ese registro debe salir con "
                "«VANESA OSPINA»."
            )
            print(f"  Faltan por hacer: {r['quedan']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(ng.diagnostico(db))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
