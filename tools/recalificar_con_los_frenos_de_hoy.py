"""recalificar_con_los_frenos_de_hoy.py — Que «Listo para radicar» signifique lo mismo hoy.

27-11-2026. El escrito de la FOMAG HUS0000580849 se calificó «LISTO» el 17-11 con los
frenos de ese día. Con los de hoy sale NO LISTO, pero la Bandeja seguía diciendo
«Listo para radicar». Yesid: «los gestores que van a trabajar como van a saber que
efectivamente el escrito esta mal ellos como yo confiamos en la IA en el motor».

Desde ese día, el motor vuelve a pasar el escrito por los frenos de hoy antes de que
salga a la entidad (`app/services/frenos_de_hoy.py`). Esta herramienta hace lo mismo,
de una vez, con todo lo que la Bandeja tiene LISTO y todavía no salió. Lo que hoy no
pasa queda NO LISTO con su motivo, y la Bandeja lo dice desde ya.

- Sin IA y sin costo. El escrito no se toca: se arregla con «✍ Corregir a mano» o
  volviendo a analizar.
- Cada cambio queda en «Auditoría» (RECALIFICAR_FRENOS_DE_HOY).

Corre en el PC del motor. SOLO LEE, salvo que se le pase --piloto o --aplicar. Siempre
deja la lista en Excel (fuera del repositorio), con la hora en el nombre.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuántas son (no cambia nada) y sacar la lista
    venv\\Scripts\\python.exe tools\\recalificar_con_los_frenos_de_hoy.py

    :: 2) Hacerlo con UNA glosa y mirarla en la Bandeja
    venv\\Scripts\\python.exe tools\\recalificar_con_los_frenos_de_hoy.py --piloto

    :: 3) Hacerlo con todas
    venv\\Scripts\\python.exe tools\\recalificar_con_los_frenos_de_hoy.py --aplicar

    :: Solo una entidad:  --entidad FOMAG
    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Revisar miles de escritos tarda unos minutos: el programa avisa cada 100.

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANCHO = 74


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre (el autodespliegue limpia el repositorio), con la
    hora en el nombre para que otra corrida no la pise."""
    return Path.home() / "Documents" / f"RECALIFICAR_FRENOS_DE_HOY_{momento:%d%m%Y_%H%M}.xlsx"


def guardar_lista(filas: list[dict], ruta: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hoja = wb.active
    hoja.title = "NO PASAN LOS FRENOS DE HOY"
    hoja.append(
        [
            "GLOSA",
            "FACTURA",
            "ENTIDAD",
            "CODIGO",
            "VALOR OBJETADO",
            "LISTO DESDE",
            "POR QUE NO PASA HOY",
        ]
    )
    for f in filas:
        hoja.append(
            [
                f"GL-{f['glosa_id']}",
                f["factura"],
                f["eps"],
                f["codigo"],
                f["valor_objetado"],
                f["listo_desde"],
                f["motivo"],
            ]
        )
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    hoja.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def _fila(glosa, encontrado) -> dict:
    cuando = getattr(glosa, "veredicto_en", None)
    return {
        "glosa_id": glosa.id,
        "factura": glosa.factura or "",
        "eps": glosa.eps or "",
        "codigo": glosa.codigo_glosa or "",
        "valor_objetado": float(glosa.valor_objetado or 0),
        "listo_desde": cuando.strftime("%d-%m-%Y") if cuando else "",
        "motivo": encontrado.motivo,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Vuelve a pasar por los frenos de hoy los escritos que la Bandeja tiene LISTO y "
            "no han salido. Sin opciones, solo lee."
        )
    )
    p.add_argument("--piloto", action="store_true", help="hacerlo con UNA sola glosa")
    p.add_argument("--aplicar", action="store_true", help="hacerlo con todas")
    p.add_argument("--entidad", default="", help="solo las de esta entidad (parte del nombre)")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    if args.piloto and args.aplicar:
        print("Escoja una: --piloto (una glosa) o --aplicar (todas). No se cambió nada.")
        return 2

    from app.database import SessionLocal
    from app.services import frenos_de_hoy as fdh

    db = SessionLocal()
    try:
        print("=" * ANCHO)
        print("  Los escritos LISTO que hoy no pasan los frenos (sin IA, sin costo)")
        print("=" * ANCHO, flush=True)
        frenadas = fdh.las_listo_que_no_pasan(
            db,
            entidad=args.entidad,
            al_avanzar=lambda n: print(f"  … van {n} revisadas", flush=True),
        )
        filas = [_fila(g, e) for g, e in frenadas]
        print(f"  No pasan hoy: {len(filas)}")
        for f in filas[:15]:
            print(f"    {f['factura']:<16} {f['codigo']:<8} {f['motivo'][:44]}")
        if len(filas) > 15:
            print(f"    … y {len(filas) - 15} más (están en la lista)")
        ruta = guardar_lista(filas, args.lista or ruta_de_la_lista(datetime.now()))
        print(f"  Lista en Excel: {ruta}")
        if not (args.piloto or args.aplicar):
            print("  Solo se leyó. Para hacerlo: --piloto (una glosa) o --aplicar (todas).")
            return 0
        a_cambiar = frenadas[:1] if args.piloto else frenadas
        cambiadas = fdh.recalificar(db, a_cambiar)
        print(f"  Quedaron NO LISTO: {cambiadas}")
        if args.piloto and a_cambiar:
            g, e = a_cambiar[0]
            print(f"  Mírela en la Bandeja: {g.factura} (GL-{g.id}). Dice: {e.motivo}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
