"""El mapa de uso de las rutas del motor: cuáles se usan y cuáles nunca (F8 del plan único).

El plan único (F8 · mapa de uso): «las rutas ordenadas por uso real: cuántas veces se llamó
en 30 días y cuáles nunca. Nada se borra en este frente: se marca «se queda» o «se apaga».»

DE DÓNDE SALE.
- Las rutas que tiene el motor hoy: todas las del API, leídas del propio motor
  (`app.main`), con el archivo que atiende cada una.
- El uso: la tabla `uso_rutas`, que el motor llena solo desde el 02-12-2026
  (app/services/uso_rutas.py): por día, método y plantilla de la ruta, cuántas veces se
  llamó. No guarda la dirección con el número, ni datos de la glosa, ni quién la llamó.

QUÉ DICE.
- Cada ruta con las veces que se llamó en la ventana (los últimos 30 días, o `--dias`) y
  el último día en que se usó. El estado es uno de tres:
    · «se usa»;
    · «nunca en la ventana»: el motor la tiene y nadie la llamó en esos días;
    · «ya no está en el motor»: tiene uso guardado, pero el motor ya no la tiene.
- Si una ruta está registrada dos veces, lo dice: solo atiende la primera.
- Si el motor lleva menos días contando que la ventana, lo avisa: «nunca» quiere decir
  «no en los días que lleva contando».
- El CSV trae la columna «decision» vacía, para marcar «se queda» o «se apaga». Este
  programa no apaga ni borra nada.

Solo lee: la base se abre en modo de solo lectura.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\MAPA_DE_USO.cmd
    .\\tools\\MAPA_DE_USO.cmd --guardar --salida "D:\\...\\MAPA_DE_USO"
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base del motor, en solo lectura

CARPETA_POR_DEFECTO = RAIZ / "data" / "mapa_de_uso"
DIAS_POR_DEFECTO = 30
CUANTAS_EN_PANTALLA = 20
ARCHIVOS_EN_PANTALLA = 15

SE_USA = "se usa"
NUNCA = "nunca en la ventana"
YA_NO_ESTA = "ya no está en el motor"

#: Sale así cuando el motor todavía no tiene la tabla del uso (no ha arrancado con F8).
SALE_SIN_MEDICION = lb.SALE_SIN_GLOSAS


class SinMedicion(Exception):
    """La base no tiene todavía la tabla `uso_rutas`."""


class Ruta(NamedTuple):
    metodo: str
    ruta: str
    archivo: str  # el módulo que la atiende, p. ej. app.api.routers.uso_pantallas


class Uso(NamedTuple):
    veces: int
    ultimo_dia: date


@dataclass
class Medicion:
    desde: date
    hasta: date
    midiendo_desde: Optional[date]  # el primer día con datos en toda la tabla
    dias_con_datos: int  # los días de la ventana que tienen algo contado
    uso: dict[tuple[str, str], Uso]


class Renglon(NamedTuple):
    metodo: str
    ruta: str
    archivo: str
    veces: int
    ultimo_dia: Optional[date]
    estado: str
    nota: str


def rutas_del_motor() -> list[Ruta]:
    """Las rutas del API que tiene el motor, una por método (sin HEAD ni OPTIONS)."""
    from fastapi.routing import APIRoute

    from app.main import app

    rutas = []
    for r in app.routes:
        if not isinstance(r, APIRoute):
            continue
        archivo = getattr(r.endpoint, "__module__", "") or ""
        for metodo in sorted(set(r.methods or ()) - {"HEAD", "OPTIONS"}):
            rutas.append(Ruta(metodo, r.path, archivo))
    return rutas


def _dia(valor) -> date:
    """El día que devuelve la base: un `date` (PostgreSQL) o un texto (SQLite)."""
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def leer(db, desde: date, hasta: date) -> Medicion:
    """Lo contado entre `desde` y `hasta` (los dos incluidos), por método y ruta."""
    from sqlalchemy import inspect, text

    if not inspect(db.get_bind()).has_table("uso_rutas"):
        raise SinMedicion(
            "La base todavía no tiene la tabla del uso de las rutas (uso_rutas). El motor la "
            "crea y empieza a contar cuando arranca con el cambio de F8 (02-12-2026). Vuelva a "
            "correr este programa en unos días."
        )
    rango = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    filas = db.execute(
        text(
            "SELECT metodo, ruta, SUM(veces), MAX(fecha) FROM uso_rutas "
            "WHERE fecha >= :desde AND fecha <= :hasta GROUP BY metodo, ruta"
        ),
        rango,
    ).all()
    primero = db.execute(text("SELECT MIN(fecha) FROM uso_rutas")).scalar()
    dias = db.execute(
        text(
            "SELECT COUNT(DISTINCT fecha) FROM uso_rutas WHERE fecha >= :desde AND fecha <= :hasta"
        ),
        rango,
    ).scalar()
    return Medicion(
        desde=desde,
        hasta=hasta,
        midiendo_desde=_dia(primero) if primero is not None else None,
        dias_con_datos=int(dias or 0),
        uso={(m, r): Uso(int(v or 0), _dia(u)) for m, r, v, u in filas},
    )


def mapa(rutas: list[Ruta], medicion: Medicion) -> list[Renglon]:
    """Cada ruta del motor con su uso, y al final las que tienen uso y ya no están.

    Ordenado de la más usada a la menos; las que no se usaron, por ruta."""
    veces_registrada: Counter = Counter()
    primera: dict[tuple[str, str], Ruta] = {}
    for r in rutas:
        clave = (r.metodo, r.ruta)
        veces_registrada[clave] += 1
        primera.setdefault(clave, r)
    renglones = []
    for clave, r in primera.items():
        uso = medicion.uso.get(clave)
        n = veces_registrada[clave]
        nota = f"registrada {n} veces: atiende la de {r.archivo}" if n > 1 else ""
        renglones.append(
            Renglon(
                r.metodo,
                r.ruta,
                r.archivo,
                uso.veces if uso else 0,
                uso.ultimo_dia if uso else None,
                SE_USA if uso and uso.veces > 0 else NUNCA,
                nota,
            )
        )
    for (metodo, ruta), uso in medicion.uso.items():
        if (metodo, ruta) not in primera:
            renglones.append(Renglon(metodo, ruta, "", uso.veces, uso.ultimo_dia, YA_NO_ESTA, ""))
    renglones.sort(key=lambda x: (-x.veces, x.ruta, x.metodo))
    return renglones


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def aviso_de_dias(medicion: Medicion) -> str:
    """Vacío si el motor ya contó toda la ventana; si no, lo que quiere decir «nunca»."""
    ventana = (medicion.hasta - medicion.desde).days + 1
    empezo = medicion.midiendo_desde
    if empezo is None:
        return (
            "El motor todavía no ha guardado ningún conteo: todas las rutas salen «nunca». "
            "Vuelva a correrlo en unos días."
        )
    if empezo <= medicion.desde:
        return ""
    if empezo > medicion.hasta:
        return (
            f"El motor empezó a contar el {empezo.isoformat()}, después del último día de la "
            "ventana: en ella no hay nada contado, y todas las rutas salen «nunca»."
        )
    contados = (medicion.hasta - empezo).days + 1
    return (
        f"El motor empezó a contar el {empezo.isoformat()}: lleva {contados} de los {ventana} "
        f"días de la ventana. «Nunca» quiere decir «no en {contados} días», todavía no "
        f"«en {ventana}»."
    )


def en_pantalla(renglones: list[Renglon], medicion: Medicion) -> str:
    ventana = (medicion.hasta - medicion.desde).days + 1
    cuantos = Counter(x.estado for x in renglones)
    del_motor = cuantos[SE_USA] + cuantos[NUNCA]
    lineas = [
        f"\nEl mapa de uso de las rutas del motor (F8) · ventana del "
        f"{medicion.desde.isoformat()} al {medicion.hasta.isoformat()} ({ventana} días)",
        f"Días con algo contado en la ventana: {medicion.dias_con_datos}",
        f"Rutas del motor: {_miles(del_motor)} · se usan: {_miles(cuantos[SE_USA])} · "
        f"nunca en la ventana: {_miles(cuantos[NUNCA])} · ya no están en el motor: "
        f"{_miles(cuantos[YA_NO_ESTA])}",
        f"Llamadas en la ventana: {_miles(sum(x.veces for x in renglones))}",
    ]
    usadas = [x for x in renglones if x.estado == SE_USA][:CUANTAS_EN_PANTALLA]
    if usadas:
        lineas += [f"\nLas {len(usadas)} más usadas:", f"{'veces':>10}  {'método':<7} ruta"]
        lineas += [f"{_miles(x.veces):>10}  {x.metodo:<7} {x.ruta}" for x in usadas]
    sin_uso = Counter(x.archivo for x in renglones if x.estado == NUNCA)
    if sin_uso:
        lineas += [
            f"\nLos archivos con más rutas sin uso en la ventana (hasta {ARCHIVOS_EN_PANTALLA}):",
            f"{'rutas':>6}  archivo",
        ]
        lineas += [f"{n:>6}  {a}" for a, n in sin_uso.most_common(ARCHIVOS_EN_PANTALLA)]
    ya_no = [x for x in renglones if x.estado == YA_NO_ESTA]
    if ya_no:
        lineas.append("\nTienen uso guardado y el motor ya no las tiene:")
        lineas += [f"  {x.metodo:<7} {x.ruta} ({_miles(x.veces)} veces)" for x in ya_no]
    repetidas = [x for x in renglones if x.nota]
    if repetidas:
        lineas.append("\nRegistradas más de una vez (solo atiende la primera):")
        lineas += [f"  {x.metodo:<7} {x.ruta}: {x.nota}" for x in repetidas]
    aviso = aviso_de_dias(medicion)
    if aviso:
        lineas += ["", f"OJO: {aviso}"]
    return "\n".join(lineas)


def a_csv(renglones: list[Renglon]) -> bytes:
    """Separado por «;» y con BOM, para abrirlo con doble clic en Excel. La columna
    «decision» va vacía: ahí se marca «se queda» o «se apaga»."""
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    w.writerow(["metodo", "ruta", "archivo", "veces", "ultimo_dia", "estado", "nota", "decision"])
    for x in renglones:
        w.writerow(
            [
                x.metodo,
                x.ruta,
                x.archivo,
                x.veces,
                x.ultimo_dia.isoformat() if x.ultimo_dia else "",
                x.estado,
                x.nota,
                "",
            ]
        )
    w.writerow(["TOTAL", "", "", sum(x.veces for x in renglones), "", "", "", ""])
    return ("\ufeff" + salida.getvalue()).encode("utf-8")


def main(
    argv: Optional[list[str]] = None,
    *,
    url: Optional[str] = None,
    rutas: Optional[list[Ruta]] = None,
) -> int:
    from app.core.tz import ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dias", type=int, default=DIAS_POR_DEFECTO, help="la ventana (30)")
    parser.add_argument("--corte", type=lb._fecha, help="el último día, AAAA-MM-DD (hoy)")
    parser.add_argument("--guardar", action="store_true", help="deja el CSV")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    args = parser.parse_args(argv)
    if args.dias < 1:
        print(f"--dias tiene que ser 1 o más (llegó {args.dias}).")
        return lb.SALE_SIN_BASE

    hasta = args.corte or ahora_bogota().date()
    desde = hasta - timedelta(days=args.dias - 1)
    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                medicion = leer(db, desde, hasta)
        finally:
            motor.dispose()
    except SinMedicion as e:
        print(f"\n{e}")
        return SALE_SIN_MEDICION
    except lb.SinBase as e:
        print(f"\n{e}")
        return lb.SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return lb.SALE_SIN_BASE

    if rutas is None:
        print("Leyendo las rutas del motor…", flush=True)
        rutas = rutas_del_motor()
    renglones = mapa(rutas, medicion)
    print(en_pantalla(renglones, medicion))
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = f"mapa_de_uso_{desde.isoformat()}_a_{hasta.isoformat()}.csv"
    (args.salida / nombre).write_bytes(a_csv(renglones))
    print(f"\nGuardado en {args.salida}:\n  {nombre}")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
