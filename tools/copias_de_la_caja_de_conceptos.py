"""copias_de_la_caja_de_conceptos.py — Cuántas copias viejas de la caja de conceptos siguen aparte.

28-11-2026. Pendiente de la bitácora del 23-11 (16:30), PN-82: «Contar, solo leyendo,
cuántas glosas creadas desde la caja de conceptos siguen aparte (sin el número del
concepto en el texto)». Antes del 23-11, cada «Analizar» con un concepto escogido en la
caja «Conceptos vinculados a esta factura» creaba una glosa nueva, que se contaba aparte
de la glosa del libro. Desde ese día se ocultan cuando se vuelve a analizar su concepto,
pero las que nadie vuelve a analizar siguen contando doble en la plata en juego y en
«Vencimientos». La herramienta de PN-62 no las ve, porque no traen el número del concepto.

SOLO LEE. No tiene opciones para cambiar nada: ocultarlas sin volver a analizar es una
decisión de Yesid (P-267). Las reglas están en app/services/copias_de_la_caja_de_conceptos.py.
Deja la lista en Excel en Documentos (fuera del repositorio), con la hora en el nombre.
En la pantalla solo muestra cuentas.

USO  (PowerShell, sesión normal, sin administrador)

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\copias_de_la_caja_de_conceptos.py

    :: La lista va a Documentos; para otra carpeta:  --lista "D:\\...\\lista.xlsx"

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANCHO = 78


def _plata(valor: float) -> str:
    return "$ " + f"{round(valor):,}".replace(",", ".")


def _mostrar(d: dict) -> None:
    from app.services.copias_de_la_caja_de_conceptos import QUE_PASA

    print("=" * ANCHO)
    print("  Copias viejas de la caja de conceptos que siguen contándose aparte (solo lee)")
    print("=" * ANCHO)
    print(
        f"  Copias a la vista ..................... {d['copias']}  ({_plata(d['valor'])})"
        f"  en {d['facturas']} facturas"
    )
    for clase, que in QUE_PASA.items():
        fila = d["por_clase"][clase]
        if fila["copias"]:
            print(f"    {fila['copias']:>6}  ({_plata(fila['valor'])})  {que}")
    print(
        f"  No se cuentan aquí: {d['con_numero_de_pn62']} con el número del concepto en el "
        "texto (son de la herramienta de PN-62)."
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
            "Solo lee."
        )
    )
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    args = p.parse_args(argv)

    # Que una tilde no tumbe el comando si la salida se manda a un archivo.
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    from app.database import SessionLocal
    from app.services import copias_de_la_caja_de_conceptos as copias

    print("Leyendo la base del motor (no se cambia nada)…", flush=True)
    db = SessionLocal()
    try:
        d = copias.diagnostico(db)
    finally:
        db.rollback()  # solo leyó: no queda nada abierto
        db.close()
    _mostrar(d)
    ruta = guardar_lista(d["lista"], args.lista or ruta_de_la_lista(datetime.now()))
    print(f"Lista en Excel: {ruta}")
    ejemplo = copias.ejemplo(d, copias.SE_OCULTA)
    if ejemplo:
        print(
            f"Para mirar una en la pantalla: GL-{ejemplo['glosa_id']}, factura "
            f"{ejemplo['factura']} (su glosa del libro: GL-{ejemplo['libros'][0]})."
        )
    print("Solo se leyó. Ocultarlas sin volver a analizar lo decide Yesid (P-267).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
