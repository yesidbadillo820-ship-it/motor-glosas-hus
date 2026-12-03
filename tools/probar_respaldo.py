"""Probar un respaldo de la base del motor: que abre sano y tiene lo mismo (F7 del plan).

El plan único (F7 · datos cifrados): «Un campo a la vez, con respaldo probado antes de
empezar […]. Si no hay respaldo probado, no empiezas.» El motor ya saca una copia cada
madrugada (app/services/backup_sqlite.py) y otra tarea la pasa a otra carpeta
(tools/copiar_backup_motor_glosas.cmd). Lo que no hacía nadie era probar que una copia
sirve. Este programa lo hace, sin escribir nada:

1. Abre la copia en modo de solo lectura y le pide a SQLite su revisión completa
   (`PRAGMA integrity_check`). Si la copia está dañada, lo dice y sale con 3.
2. Cuenta los renglones de cada tabla de la copia y los de la base del motor (también en
   solo lectura), y los compara tabla por tabla.
   - Iguales en todas: el respaldo está PROBADO (sale con 0).
   - Si la base tiene renglones de más, la base cambió después de la copia: con el motor
     trabajando es lo normal. Para el día de F7 se detiene el motor, se saca la copia y
     se prueba: ahí tienen que dar iguales (sale con 1 mientras no lo sean).
   - Si a la copia le falta una tabla o tiene más renglones que la base, algo no cuadra
     (sale con 3).

Solo muestra nombres de tablas y conteos: ningún dato de pacientes. Guía:
`docs/DATOS_CIFRADOS_F7.md`.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\PROBAR_RESPALDO.cmd --copia "D:\\...\\motorglosas-20261202-030000.db"
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — dónde está la base del motor

SALE_PROBADO = 0
SALE_LA_BASE_CAMBIO = 1
SALE_SIN_ARCHIVO = 2
SALE_NO_SIRVE = 3


@dataclass
class Prueba:
    sana: bool
    problemas_de_sqlite: list[str]
    copia: dict[str, int]
    base: dict[str, int]

    @property
    def faltan_en_la_copia(self) -> list[str]:
        return sorted(set(self.base) - set(self.copia))

    @property
    def de_mas_en_la_copia(self) -> list[str]:
        """Tablas de la copia con más renglones que la base: eso no cuadra."""
        return sorted(t for t, n in self.copia.items() if t in self.base and n > self.base[t])

    @property
    def cambiaron_en_la_base(self) -> list[str]:
        return sorted(t for t, n in self.copia.items() if t in self.base and n < self.base[t])

    def veredicto(self) -> int:
        if not self.sana or self.faltan_en_la_copia or self.de_mas_en_la_copia:
            return SALE_NO_SIRVE
        if self.cambiaron_en_la_base:
            return SALE_LA_BASE_CAMBIO
        return SALE_PROBADO


def abrir_en_lectura(ruta: Path) -> sqlite3.Connection:
    """La base o la copia, en modo de solo lectura: este programa no escribe nada."""
    return sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)


def revisar(con: sqlite3.Connection) -> list[str]:
    """Lo que SQLite encuentra mal en el archivo. Vacío si está sano."""
    filas = [str(f[0]) for f in con.execute("PRAGMA integrity_check")]
    return [] if filas == ["ok"] else filas


def contar(con: sqlite3.Connection) -> dict[str, int]:
    """Los renglones de cada tabla (sin las internas de SQLite)."""
    tablas = [
        f[0]
        for f in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        )
    ]
    return {t: int(con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in tablas}


def probar(copia: Path, base: Path) -> Prueba:
    with closing(abrir_en_lectura(copia)) as con:
        try:
            problemas = revisar(con)
            conteo_copia = contar(con) if not problemas else {}
        except sqlite3.DatabaseError as e:
            problemas, conteo_copia = [f"{type(e).__name__}: {e}"], {}
    with closing(abrir_en_lectura(base)) as con:
        conteo_base = contar(con)
    return Prueba(not problemas, problemas, conteo_copia, conteo_base)


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def en_pantalla(p: Prueba, copia: Path) -> str:
    lineas = [f"\nLa copia: {copia}"]
    if not p.sana:
        lineas.append("La revisión de SQLite encontró daños. Esta copia NO sirve:")
        lineas += [f"  {x}" for x in p.problemas_de_sqlite[:20]]
        return "\n".join(lineas)
    lineas.append("La revisión de SQLite: sana.")
    lineas.append(
        f"Tablas: {len(p.copia)} en la copia y {len(p.base)} en la base · renglones: "
        f"{_miles(sum(p.copia.values()))} en la copia y {_miles(sum(p.base.values()))} en la base"
    )
    for titulo, tablas in (
        ("Tablas que la copia no tiene", p.faltan_en_la_copia),
        ("Tablas con MÁS renglones en la copia que en la base (no cuadra)", p.de_mas_en_la_copia),
        ("Tablas que crecieron en la base después de la copia", p.cambiaron_en_la_base),
    ):
        if tablas:
            lineas.append(f"\n{titulo}:")
            lineas += [
                f"  {t}: copia {_miles(p.copia.get(t, 0))} · base {_miles(p.base.get(t, 0))}"
                for t in tablas
            ]
    veredicto = p.veredicto()
    if veredicto == SALE_PROBADO:
        lineas.append(
            "\nPROBADO: la copia abre sana y tiene lo mismo que la base, tabla por tabla."
        )
    elif veredicto == SALE_LA_BASE_CAMBIO:
        lineas.append(
            "\nLa copia abre sana, pero la base cambió después de sacarla (con el motor "
            "trabajando es lo normal). Para F7: detener el motor, sacar la copia y probarla "
            "otra vez; ahí tienen que dar iguales."
        )
    else:
        lineas.append("\nNO SIRVE como respaldo probado: revise lo de arriba.")
    return "\n".join(lineas)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--copia", type=Path, required=True, help="el archivo .db de la copia")
    args = parser.parse_args(argv)

    if not args.copia.is_file() or args.copia.stat().st_size == 0:
        print(f"No está la copia en {args.copia}, o está vacía.")
        return SALE_SIN_ARCHIVO
    try:
        url = url or lb.url_de_la_base()
        base = lb.ruta_sqlite(url)
        if not base.is_file():
            raise lb.SinBase(f"No está la base del motor en {base}.")
        if base.resolve() == args.copia.resolve():
            print("La copia y la base son el mismo archivo: así no se prueba nada.")
            return SALE_NO_SIRVE
        print(f"Base del motor (solo lectura): {lb.describir_base(url)}")
        print("Revisando la copia completa con SQLite: con una base grande tarda unos minutos…")
        prueba = probar(args.copia, base)
    except lb.SinBase as e:
        print(f"\n{e}")
        return SALE_SIN_ARCHIVO
    except Exception as e:  # noqa: BLE001 — la base o la copia ilegibles se dicen en claro
        print(f"\nNo se pudo leer: {type(e).__name__}: {e}")
        return SALE_NO_SIRVE
    print(en_pantalla(prueba, args.copia))
    return prueba.veredicto()


if __name__ == "__main__":
    raise SystemExit(main())
