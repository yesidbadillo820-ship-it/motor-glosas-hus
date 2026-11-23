"""Datos armados a propósito para probar el bot del oro sin internet.

Se generan con una semilla fija: las pruebas dan siempre lo mismo. Los
formatos imitan al carácter lo que devuelven Yahoo, FRED y la CFTC (tomados de
las respuestas reales del 19-11-2026), para que el lector se pruebe con lo
que de verdad le va a llegar.
"""

from __future__ import annotations

import json
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from mercados.dominio import Vela

#: El «ahora» de todas las pruebas: un jueves por la noche, mercado cerrado.
AHORA = datetime(2026, 11, 19, 23, 0, tzinfo=UTC)


def dias_habiles(desde: date, cuantos: int) -> list[date]:
    salida, d = [], desde
    while len(salida) < cuantos:
        if d.weekday() < 5:
            salida.append(d)
        d += timedelta(days=1)
    return salida


def velas_al_azar(cuantas: int = 1600, semilla: int = 7, inicio: float = 1300.0) -> list[Vela]:
    """Un paseo al azar con velas coherentes (apertura y cierre dentro del rango)."""
    rnd = random.Random(semilla)
    fechas = dias_habiles(date(2020, 1, 1), cuantas)
    velas, cierre = [], inicio
    for f in fechas:
        apertura = cierre * (1 + rnd.gauss(0, 0.002))
        cierre = apertura * (1 + rnd.gauss(0.0002, 0.009))
        maximo = max(apertura, cierre) * (1 + abs(rnd.gauss(0, 0.003)))
        minimo = min(apertura, cierre) * (1 - abs(rnd.gauss(0, 0.003)))
        velas.append(Vela(f, apertura, maximo, minimo, cierre, 1000.0))
    return velas


def yahoo_json(velas: list[Vela], extra: list[tuple] | None = None) -> bytes:
    """La respuesta de Yahoo (v8/finance/chart) para esas velas."""
    marcas, o, h, lo, c, v = [], [], [], [], [], []
    filas = [(x.fecha, x.apertura, x.maximo, x.minimo, x.cierre, x.volumen) for x in velas]
    filas += extra or []
    for f, a, b, m, cc, vol in filas:
        marcas.append(int(datetime(f.year, f.month, f.day, 5, 0, tzinfo=UTC).timestamp()))
        o.append(a)
        h.append(b)
        lo.append(m)
        c.append(cc)
        v.append(vol)
    fin = int(datetime(2026, 11, 19, 22, 0, tzinfo=UTC).timestamp())
    return json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "gmtoffset": -18000,
                            "currentTradingPeriod": {"regular": {"end": fin}},
                        },
                        "timestamp": marcas,
                        "indicators": {
                            "quote": [{"open": o, "high": h, "low": lo, "close": c, "volume": v}]
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()


def fred_csv(codigo: str, puntos: list[tuple[date, float]]) -> bytes:
    lineas = [f"observation_date,{codigo}"] + [f"{f.isoformat()},{x}" for f, x in puntos]
    return ("\n".join(lineas) + "\n").encode()


def cftc_json(semanas: int = 160, semilla: int = 3) -> bytes:
    rnd = random.Random(semilla)
    filas = []
    inicio = date(2023, 12, 5)
    for k in range(semanas):
        largos = 120000 + rnd.randint(-30000, 30000)
        cortos = 20000 + rnd.randint(-8000, 8000)
        filas.append(
            {
                "report_date_as_yyyy_mm_dd": (inicio + timedelta(weeks=k)).isoformat()
                + "T00:00:00.000",
                "open_interest_all": str(400000 + rnd.randint(-50000, 50000)),
                "m_money_positions_long_all": str(largos),
                "m_money_positions_short_all": str(cortos),
                "prod_merc_positions_long": "19000",
                "prod_merc_positions_short": "60000",
            }
        )
    return json.dumps(list(reversed(filas))).encode()


def escribir_cache(carpeta, contenidos: dict[str, bytes], cuando: datetime = AHORA) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    for clave, contenido in contenidos.items():
        (carpeta / f"{clave}.dat").write_bytes(contenido)
        (carpeta / f"{clave}.json").write_text(
            json.dumps({"fecha": cuando.isoformat(), "url": f"https://prueba/{clave}"}),
            encoding="utf-8",
        )


@pytest.fixture
def oro_velas() -> list[Vela]:
    return velas_al_azar()


@pytest.fixture
def oro_cache(tmp_path, oro_velas):
    """Una copia guardada completa, como si se hubiera bajado hoy."""
    rnd = random.Random(11)
    fechas = [v.fecha for v in oro_velas]

    def paseo(inicio: float, paso: float) -> list[tuple[date, float]]:
        x, salida = inicio, []
        for f in fechas:
            x += rnd.gauss(0, paso)
            salida.append((f, round(x, 4)))
        return salida

    dolar = []
    for i, v in enumerate(oro_velas):
        c = 100.0 + i * 0.001
        dolar.append(Vela(v.fecha, c, c + 0.5, c - 0.5, c))
    ipc = []
    mes = date(2019, 1, 1)
    nivel = 250.0
    while mes <= date(2026, 10, 1):
        ipc.append((mes, round(nivel, 3)))
        nivel *= 1.003
        mes = date(mes.year + (mes.month == 12), mes.month % 12 + 1, 1)
    contenidos = {
        "oro": yahoo_json(oro_velas),
        "dolar": yahoo_json(dolar),
        "tasa_real": fred_csv("DFII10", paseo(1.0, 0.03)),
        "inflacion_esperada": fred_csv("T10YIE", paseo(2.2, 0.02)),
        "tasa_10a": fred_csv("DGS10", paseo(3.0, 0.04)),
        "tasa_fed": fred_csv("DFF", [(f, 3.88) for f in fechas]),
        "vix": fred_csv("VIXCLS", [(f, abs(x) + 12) for f, x in paseo(5.0, 0.8)]),
        "sp500": fred_csv("SP500", [(f, 4000 + x * 50) for f, x in paseo(0.0, 1.0)]),
        "ipc": fred_csv("CPIAUCSL", ipc),
        "cftc": cftc_json(),
    }
    carpeta = tmp_path / "cache"
    escribir_cache(carpeta, contenidos)
    return carpeta
