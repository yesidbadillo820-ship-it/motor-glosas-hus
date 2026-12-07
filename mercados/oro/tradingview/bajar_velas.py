"""Baja velas de 1 minuto del oro de Dukascopy y las agrega al archivo del banco de pruebas (04-12-2026).

El banco del script «Oro PRO» (``tests/test_mercados/test_oro_banco_script.py``) corre el mapa en las velas de
``tests/golden/oro_m1_dukascopy_bid.txt.gz``. Una foto de TradingView solo se vuelve caso si ese archivo tiene el día
de la foto. Este programa baja las velas que faltan, desde la última del archivo, del servicio de gráficos de
Dukascopy (el mismo que usa su página), y las agrega::

    python -m mercados.oro.tradingview.bajar_velas
    python -m mercados.oro.tradingview.bajar_velas 2026-12-11

Sin fecha, baja hasta este momento; con fecha (en UTC), hasta el final de ese día. Una foto de la noche de Nueva York
(desde las 19:00) ya es del día siguiente en UTC. Solo pide el instrumento (XAU/USD), el lado (bid) y la hora: no
manda datos de nadie. Corre en el contenedor o en un PC con internet, en sesión normal, sin permisos de
administrador. Tarda un segundo por cada tanda de 5.000 velas (unos 3 días y medio de mercado).

Termina en 0 si agregó velas, en 1 si no había nuevas y en 2 si no pudo llegar a Dukascopy.
No es una recomendación (G-47).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mercados.oro.tradingview import mapa as M

ARCHIVO = Path(__file__).resolve().parents[3] / "tests" / "golden" / "oro_m1_dukascopy_bid.txt.gz"
URL = (
    "https://freeserv.dukascopy.com/2.0/?path=chart/json3&instrument=XAU/USD&offer_side=B&interval=1MIN"
    "&splits=true&stocks=true&limit=5000&time_direction=N&timestamp={desde}&jsonp=_callbacks____1"
)
CABECERAS = {"User-Agent": "Mozilla/5.0", "Referer": "https://freeserv.dukascopy.com/2.0/"}
MINUTO = 60_000
#: Tope de tandas por corrida (500 × 5.000 velas: casi 5 años), para que nunca se quede pidiendo sin fin.
TANDAS = 500


def fecha(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%d-%m-%Y %H:%M")


def leer_jsonp(texto: str) -> list[list[float]]:
    """Las velas de una respuesta del servicio: ``_callbacks____1([[ms, apertura, máximo, mínimo, cierre, volumen]]);``."""
    m = re.search(r"\((\[.*\])\)", texto, re.S)
    if not m:
        raise ValueError("Dukascopy no devolvió velas: " + texto[:120])
    return json.loads(m.group(1))


def bajar(
    desde: int, hasta: int, abrir: Callable = urllib.request.urlopen, pausa: float = 1.0
) -> list[list[float]]:
    """Las velas de 1 minuto de ``desde`` a ``hasta`` (milisegundos UTC, los dos incluidos), en tandas de 5.000."""
    velas: dict[int, list[float]] = {}
    ts = desde
    for _ in range(TANDAS):
        if ts > hasta:
            break
        with abrir(
            urllib.request.Request(URL.format(desde=ts), headers=CABECERAS), timeout=60
        ) as r:
            tanda = leer_jsonp(r.read().decode("utf-8"))
        for v in tanda:
            if desde <= v[0] <= hasta:
                velas[int(v[0])] = v
        if not tanda or tanda[-1][0] + MINUTO <= ts:
            break  # ya no hay más, o el servicio no avanza
        ts = int(tanda[-1][0]) + MINUTO
        if pausa and ts <= hasta:
            time.sleep(pausa)
    return [velas[k] for k in sorted(velas)]


def nota(filas: list[list[float]]) -> str:
    """El encabezado del archivo: de dónde salen las velas y qué fechas tiene."""
    return (
        "XAUUSD, velas de 1 minuto del bid de Dukascopy (freeserv.dukascopy.com, el servicio de sus gráficos),\n"
        f"de {fecha(filas[0][0])} a {fecha(filas[-1][0])} UTC: {len(filas)} velas. Se agregan con bajar_velas.py.\n"
        "El banco de pruebas del script «Oro PRO» (mercados/oro/tradingview/mapa.py) les suma 0,03 para llevarlas al\n"
        "precio de Tickmill en TradingView. Se leen con mapa.leer_velas(). Solo precios del mercado: ningún dato personal."
    )


def agregar(nuevas: list[list[float]], ruta: Path = ARCHIVO) -> list[list[float]]:
    """Junta las velas nuevas con las del archivo (si una ya estaba, queda la nueva), lo guarda y devuelve todas."""
    todas = {int(v[0]): list(v[:5]) for v in (M.leer_velas(ruta) if ruta.exists() else [])}
    for v in nuevas:
        todas[int(v[0])] = list(v[:5])
    filas = [todas[k] for k in sorted(todas)]
    M.guardar_velas(filas, ruta, nota(filas))
    return filas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Agrega velas de 1 minuto del oro (Dukascopy) al banco de pruebas."
    )
    parser.add_argument(
        "hasta",
        nargs="?",
        help="último día que se baja, AAAA-MM-DD en UTC (sin fecha: hasta ahora)",
    )
    parser.add_argument("--archivo", type=Path, default=ARCHIVO)
    args = parser.parse_args(argv)
    if not args.archivo.exists():
        print(f"No está el archivo de velas: {args.archivo}")
        return 2
    antes = M.leer_velas(args.archivo)
    desde = int(antes[-1][0]) + MINUTO
    if args.hasta:
        fin = datetime.fromisoformat(args.hasta).replace(tzinfo=UTC) + timedelta(days=1)
        hasta = int(fin.timestamp() * 1000) - MINUTO
    else:
        hasta = int(datetime.now(UTC).timestamp() * 1000)
    if hasta < desde:
        print(f"El archivo ya llega hasta el {fecha(antes[-1][0])} UTC: no hay nada que bajar.")
        return 1
    try:
        nuevas = bajar(desde, hasta)
    except (OSError, ValueError) as e:
        print(f"No se pudo bajar de Dukascopy: {e}")
        return 2
    if not nuevas:
        print(
            "Dukascopy no tiene velas nuevas en esas fechas (fin de semana, o un día que no ha pasado)."
        )
        return 1
    filas = agregar(nuevas, args.archivo)
    print(f"{len(nuevas)} velas nuevas, del {fecha(nuevas[0][0])} al {fecha(nuevas[-1][0])} UTC.")
    print(
        f"El archivo va del {fecha(filas[0][0])} al {fecha(filas[-1][0])} UTC: {len(filas)} velas."
    )
    print("No es una recomendación (G-47).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
