"""corregir_clic_auto_balancear.py — Arregla lo que dejó el botón «Auto-balancear».

11-11-2026 (P-193). El 28-09-2026 alguien pulsó «Auto-balancear» en el PC y el
botón repartió 100 glosas. Quedaron dos cosas mal:

  1. En las 100, donde va el NOMBRE del gestor quedó escrito un CORREO.
  2. 12 no quedaron en gestores: 8 en dos cuentas de administración y 4 en un
     correo que hoy no tiene cuenta.

El botón ya está apagado. Esto corrige lo que dejó, y nada más: no cambia el
escrito, el estado ni la plata de ninguna glosa, y no toca las que alguien haya
movido después del clic. Cada cambio queda anotado en el registro de actividad
(CORREGIR_AUTO_ASIGNAR), con lo que había antes.

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto o --arreglar.
Muestra solo cuentas: ni nombres ni correos.

USO  (desde C:\\motor-glosas\\repo, con la sesión normal del auditor)

    :: 1) Ver qué hay (no cambia nada)
    venv\\Scripts\\python.exe tools\\corregir_clic_auto_balancear.py

    :: 2) El nombre del gestor: primero UNA glosa, mirarla, y después las demás
    venv\\Scripts\\python.exe tools\\corregir_clic_auto_balancear.py --nombres --piloto
    venv\\Scripts\\python.exe tools\\corregir_clic_auto_balancear.py --nombres --arreglar

    :: 3) Las que no quedaron en gestores: a qué gestor van lo dice usted
    venv\\Scripts\\python.exe tools\\corregir_clic_auto_balancear.py --pasar-a correo@del.gestor --piloto
    venv\\Scripts\\python.exe tools\\corregir_clic_auto_balancear.py --pasar-a correo@del.gestor --arreglar

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:corregir_clic_auto_balancear"
ANCHO = 74


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    print("=" * ANCHO)
    print("  Lo que dejó el botón «Auto-balancear»")
    print("=" * ANCHO)
    print(f"  Glosas que movió el botón ................ {d['movidas_por_el_boton']}")
    print(f"    siguen como las dejó ................... {d['siguen_como_las_dejo']}")
    print(f"    las movió alguien después (no se tocan)  {d['las_movio_alguien_despues']}")
    print(f"    ya no están en el motor ................ {d['ya_no_estan']}")
    print()
    print("  En manos de quién están hoy (por rol):")
    for rol, n in d["por_rol"].items():
        print(f"    {rol:<28} {n}")
    print(f"  No están en gestores ..................... {d['no_estan_en_gestores']}")
    print()
    print(f"  Con un correo donde va el nombre ......... {d['nombre_es_un_correo']}")
    print(f"    se puede poner el nombre de la cuenta .. {d['nombre_se_puede_corregir']}")
    print(f"    sin cuenta de dónde sacar el nombre .... {d['nombre_sin_cuenta_de_donde_sacarlo']}")
    print("=" * ANCHO)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Corrige lo que dejó el botón «Auto-balancear». Sin opciones, solo lee."
    )
    p.add_argument(
        "--nombres",
        action="store_true",
        help="poner el nombre de la cuenta donde quedó el correo",
    )
    p.add_argument(
        "--pasar-a",
        metavar="CORREO",
        default="",
        help="pasar a ese gestor las glosas que no quedaron en gestores",
    )
    p.add_argument("--piloto", action="store_true", help="cambiar UNA sola glosa, para mirarla")
    p.add_argument("--arreglar", action="store_true", help="cambiar todas las que falten")
    args = p.parse_args(argv)

    # Que una tilde no tumbe el comando si la salida se manda a un archivo.
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    from app.database import SessionLocal
    from app.services import correccion_auto_asignar as correccion

    cambia = args.nombres or bool(args.pasar_a)
    if args.piloto and args.arreglar:
        print("Escoja una: --piloto (una glosa) o --arreglar (todas). No se cambió nada.")
        return 2
    if (args.piloto or args.arreglar) and not cambia:
        print("Falta decir qué corregir: --nombres o --pasar-a CORREO. No se cambió nada.")
        return 2
    if args.nombres and args.pasar_a:
        print("Una cosa a la vez: --nombres o --pasar-a CORREO. No se cambió nada.")
        return 2

    db = SessionLocal()
    try:
        _mostrar(correccion.diagnostico(db))
        if not cambia:
            print("Solo se leyó. Para corregir, mire las opciones al comienzo de este archivo.")
            return 0
        if not (args.piloto or args.arreglar):
            print("Solo se leyó. Agregue --piloto (una glosa) o --arreglar (todas).")
            return 0

        if args.nombres:
            r = correccion.corregir_nombres(db, quien=QUIEN, solo_una=args.piloto)
            print(f"Nombres corregidos: {r['corregidas']}")
            if args.piloto and r["glosas"]:
                print(f"  Glosa del piloto: GL-{r['glosas'][0]}. Ábrala y mire el gestor.")
                print(f"  Faltan por corregir: {r['quedan_por_corregir']} (con --arreglar).")
            if r["sin_cuenta_de_donde_sacar_el_nombre"]:
                print(
                    "  Sin tocar, porque su correo no tiene cuenta con nombre: "
                    f"{r['sin_cuenta_de_donde_sacar_el_nombre']}"
                )
        else:
            try:
                r = correccion.pasar_a_un_gestor(
                    db, args.pasar_a, quien=QUIEN, solo_una=args.piloto
                )
            except correccion.NoSePuedeCorregir as e:
                print(str(e))
                return 1
            print(f"Glosas pasadas a ese gestor: {r['pasadas']} ({_plata(r['valor_objetado'])})")
            if args.piloto and r["glosas"]:
                print(f"  Glosa del piloto: GL-{r['glosas'][0]}. Ábrala y mire el gestor.")
                print(f"  Faltan por pasar: {r['quedan_por_pasar']} (con --arreglar).")
        print()
        print("Así quedó:")
        _mostrar(correccion.diagnostico(db))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
