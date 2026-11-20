"""Los indicadores técnicos que nombran las guías del pedido.

Medias móviles (EMA 20, 50 y 190 de la guía de LiteFinance; la de 200 es la
clásica), RSI de 14, MACD 12-26-9, ATR de 14 (la guía de FBS pone los stops con
él), bandas de Bollinger, canales de máximos y mínimos y la caída desde el
máximo histórico.

Todas las funciones devuelven una lista **del mismo largo** que la entrada, con
``None`` mientras el indicador no tiene datos suficientes. Así el valor del
día *i* siempre está en la posición *i* y nadie mezcla fechas.

Se programan a mano —sin librerías— a propósito: son pocas líneas, y así el
módulo corre en cualquier PC con solo Python, igual que el de velas. Cada una
usa la definición estándar (la del autor del indicador); las pruebas las
comparan contra casos calculados a mano.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from ..dominio import Vela

Valores = list[float | None]


def sma(valores: Sequence[float], n: int) -> Valores:
    """Media simple de las últimas `n` sesiones."""
    if n <= 0:
        raise ValueError("n debe ser positivo")
    salida: Valores = [None] * len(valores)
    suma = 0.0
    for i, v in enumerate(valores):
        suma += v
        if i >= n:
            suma -= valores[i - n]
        if i >= n - 1:
            salida[i] = suma / n
    return salida


def ema(valores: Sequence[float], n: int) -> Valores:
    """Media exponencial. Arranca con la media simple de las primeras `n`.

    Es la forma estándar: sin esa semilla, las primeras sesiones arrastran un
    valor inventado y la media tarda en olvidarlo.
    """
    if n <= 0:
        raise ValueError("n debe ser positivo")
    salida: Valores = [None] * len(valores)
    if len(valores) < n:
        return salida
    alfa = 2.0 / (n + 1)
    actual = sum(valores[:n]) / n
    salida[n - 1] = actual
    for i in range(n, len(valores)):
        actual = alfa * valores[i] + (1 - alfa) * actual
        salida[i] = actual
    return salida


def rsi(cierres: Sequence[float], n: int = 14) -> Valores:
    """Índice de fuerza relativa de Wilder (el RSI de cualquier plataforma).

    Promedio de subidas contra promedio de bajadas, suavizados a la manera de
    Wilder: el primero es la media simple de los primeros `n` cambios y de ahí
    en adelante ``(anterior × (n−1) + actual) / n``.
    """
    salida: Valores = [None] * len(cierres)
    if len(cierres) <= n:
        return salida
    cambios = [cierres[i] - cierres[i - 1] for i in range(1, len(cierres))]
    subida = sum(max(c, 0.0) for c in cambios[:n]) / n
    bajada = sum(max(-c, 0.0) for c in cambios[:n]) / n
    salida[n] = _rsi_de(subida, bajada)
    for i in range(n, len(cambios)):
        c = cambios[i]
        subida = (subida * (n - 1) + max(c, 0.0)) / n
        bajada = (bajada * (n - 1) + max(-c, 0.0)) / n
        salida[i + 1] = _rsi_de(subida, bajada)
    return salida


def _rsi_de(subida: float, bajada: float) -> float:
    if bajada == 0:
        return 100.0 if subida > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + subida / bajada)


def rango_verdadero(velas: Sequence[Vela]) -> list[float]:
    """El rango de la sesión contando el hueco con el cierre anterior."""
    salida = []
    for i, v in enumerate(velas):
        if i == 0:
            salida.append(v.maximo - v.minimo)
            continue
        previo = velas[i - 1].cierre
        salida.append(max(v.maximo - v.minimo, abs(v.maximo - previo), abs(v.minimo - previo)))
    return salida


def atr(velas: Sequence[Vela], n: int = 14) -> Valores:
    """Rango verdadero promedio de Wilder: cuánto se mueve el oro en una sesión.

    La guía de FBS (pág. 19) recomienda poner el stop con él en vez de una
    distancia fija, porque «el rango diario del oro puede ser amplio».
    """
    rangos = rango_verdadero(velas)
    salida: Valores = [None] * len(velas)
    if len(velas) < n:
        return salida
    actual = sum(rangos[:n]) / n
    salida[n - 1] = actual
    for i in range(n, len(velas)):
        actual = (actual * (n - 1) + rangos[i]) / n
        salida[i] = actual
    return salida


def macd(
    cierres: Sequence[float], rapida: int = 12, lenta: int = 26, senal: int = 9
) -> tuple[Valores, Valores, Valores]:
    """MACD: (línea, señal, histograma), con los parámetros estándar 12-26-9."""
    er, el = ema(cierres, rapida), ema(cierres, lenta)
    linea: Valores = [
        (a - b) if a is not None and b is not None else None for a, b in zip(er, el, strict=True)
    ]
    inicio = next((i for i, v in enumerate(linea) if v is not None), None)
    sen: Valores = [None] * len(cierres)
    if inicio is not None:
        tramo = ema([v for v in linea[inicio:] if v is not None], senal)
        for k, v in enumerate(tramo):
            sen[inicio + k] = v
    hist: Valores = [
        (a - b) if a is not None and b is not None else None
        for a, b in zip(linea, sen, strict=True)
    ]
    return linea, sen, hist


def bollinger(
    cierres: Sequence[float], n: int = 20, k: float = 2.0
) -> tuple[Valores, Valores, Valores]:
    """Bandas de Bollinger: (media, banda de arriba, banda de abajo).

    La desviación es la poblacional, la misma que usan TradingView y MetaTrader.
    """
    media = sma(cierres, n)
    arriba: Valores = [None] * len(cierres)
    abajo: Valores = [None] * len(cierres)
    for i in range(n - 1, len(cierres)):
        m = media[i]
        if m is None:
            continue
        desv = statistics.pstdev(cierres[i - n + 1 : i + 1])
        arriba[i], abajo[i] = m + k * desv, m - k * desv
    return media, arriba, abajo


def maximo_previo(maximos: Sequence[float], n: int) -> Valores:
    """El máximo de las `n` sesiones ANTERIORES (sin contar la de hoy).

    Es lo que mira una estrategia de ruptura: si hoy cerró por encima del
    techo de las 20 sesiones anteriores. Incluir el día de hoy en ese techo
    haría imposible romperlo.
    """
    salida: Valores = [None] * len(maximos)
    for i in range(n, len(maximos)):
        salida[i] = max(maximos[i - n : i])
    return salida


def minimo_previo(minimos: Sequence[float], n: int) -> Valores:
    salida: Valores = [None] * len(minimos)
    for i in range(n, len(minimos)):
        salida[i] = min(minimos[i - n : i])
    return salida


def caida_desde_maximo(cierres: Sequence[float]) -> list[float]:
    """Cuánto está cada cierre por debajo del máximo alcanzado hasta ese día (%).

    0 = está en máximos; −35 = vale un 35 % menos que en su mejor momento.
    """
    salida, techo = [], -math.inf
    for c in cierres:
        techo = max(techo, c)
        salida.append((c / techo - 1.0) * 100.0 if techo > 0 else 0.0)
    return salida


def volatilidad_anual(cierres: Sequence[float], n: int) -> float | None:
    """Desviación de los rendimientos diarios de las últimas `n` sesiones, anualizada.

    Se multiplica por la raíz de 252, las sesiones que tiene un año de bolsa.
    Erb y Harvey (pág. 5) ponen la del oro cerca del 15 % al año, contra un 2 %
    de la inflación: por eso el oro es una cobertura poco fiable contra la
    inflación en el corto plazo.
    """
    if len(cierres) <= n:
        return None
    tramo = cierres[-n - 1 :]
    rend = [math.log(b / a) for a, b in zip(tramo, tramo[1:], strict=False) if a > 0 and b > 0]
    if len(rend) < 2:
        return None
    return statistics.stdev(rend) * math.sqrt(252) * 100.0
