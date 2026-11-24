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


# ------------------------------------------------- los del banco de estrategias
def estocastico(velas: Sequence[Vela], n: int = 14, d: int = 3) -> tuple[Valores, Valores]:
    """Estocástico rápido de George Lane: (%K, %D).

    %K dice dónde cerró el día dentro del rango de las últimas `n` sesiones
    (0 = en el mínimo, 100 = en el máximo); %D es su media simple de `d`.
    Si el rango es cero, %K vale 50.
    """
    k: Valores = [None] * len(velas)
    for i in range(n - 1, len(velas)):
        tramo = velas[i - n + 1 : i + 1]
        alto, bajo = max(v.maximo for v in tramo), min(v.minimo for v in tramo)
        k[i] = 50.0 if alto == bajo else 100.0 * (velas[i].cierre - bajo) / (alto - bajo)
    inicio = n - 1
    media: Valores = [None] * len(velas)
    if len(velas) > inicio:
        tramo_d = sma([x for x in k[inicio:] if x is not None], d)
        for j, x in enumerate(tramo_d):
            media[inicio + j] = x
    return k, media


def dmi(velas: Sequence[Vela], n: int = 14) -> tuple[Valores, Valores, Valores]:
    """El ADX y los DI de Wilder: (ADX, +DI, −DI).

    +DI y −DI dicen cuánto del movimiento fue hacia arriba o hacia abajo; el
    ADX, cuánta tendencia hay (sin decir hacia dónde). Suavizado de Wilder,
    como el ATR.
    """
    largo = len(velas)
    adx: Valores = [None] * largo
    mas: Valores = [None] * largo
    menos: Valores = [None] * largo
    if largo <= 2 * n:
        return adx, mas, menos
    rangos = rango_verdadero(velas)
    dm_mas, dm_menos = [0.0], [0.0]
    for i in range(1, largo):
        sube = velas[i].maximo - velas[i - 1].maximo
        baja = velas[i - 1].minimo - velas[i].minimo
        dm_mas.append(sube if sube > baja and sube > 0 else 0.0)
        dm_menos.append(baja if baja > sube and baja > 0 else 0.0)
    s_tr = sum(rangos[1 : n + 1])
    s_mas = sum(dm_mas[1 : n + 1])
    s_menos = sum(dm_menos[1 : n + 1])
    dxs: list[float] = []
    for i in range(n, largo):
        if i > n:
            s_tr += rangos[i] - s_tr / n
            s_mas += dm_mas[i] - s_mas / n
            s_menos += dm_menos[i] - s_menos / n
        p = 100.0 * s_mas / s_tr if s_tr else 0.0
        q = 100.0 * s_menos / s_tr if s_tr else 0.0
        mas[i], menos[i] = p, q
        dxs.append(100.0 * abs(p - q) / (p + q) if (p + q) else 0.0)
        if len(dxs) == n:
            adx[i] = sum(dxs) / n
        elif len(dxs) > n:
            adx[i] = (adx[i - 1] * (n - 1) + dxs[-1]) / n  # type: ignore[operator]
    return adx, mas, menos


def sar(
    velas: Sequence[Vela], paso: float = 0.02, maximo: float = 0.2
) -> tuple[Valores, list[int]]:
    """El parabólico SAR de Wilder: (el stop que rige cada sesión, el lado después del cierre).

    `valor[i]` sale con los datos hasta la sesión anterior: es el stop puesto
    antes de que abra la sesión `i`. `lado[i]` es +1 o −1 después de ver si la
    sesión `i` lo tocó. Cada vez que el precio marca un extremo nuevo, el stop
    acelera `paso`, hasta `maximo`; nunca se pone dentro del rango de las dos
    sesiones anteriores.
    """
    largo = len(velas)
    valor: Valores = [None] * largo
    lado = [0] * largo
    if largo < 3:
        return valor, lado
    compra = velas[1].cierre >= velas[0].cierre
    actual = (
        min(velas[0].minimo, velas[1].minimo) if compra else max(velas[0].maximo, velas[1].maximo)
    )
    extremo = velas[1].maximo if compra else velas[1].minimo
    acelera = paso
    lado[1] = 1 if compra else -1
    for i in range(2, largo):
        v = velas[i]
        siguiente = actual + acelera * (extremo - actual)
        if compra:
            siguiente = min(siguiente, velas[i - 1].minimo, velas[i - 2].minimo)
        else:
            siguiente = max(siguiente, velas[i - 1].maximo, velas[i - 2].maximo)
        valor[i] = siguiente
        if compra and v.minimo <= siguiente:
            compra, actual, extremo, acelera = False, extremo, v.minimo, paso
        elif not compra and v.maximo >= siguiente:
            compra, actual, extremo, acelera = True, extremo, v.maximo, paso
        else:
            actual = siguiente
            if compra and v.maximo > extremo:
                extremo, acelera = v.maximo, min(acelera + paso, maximo)
            elif not compra and v.minimo < extremo:
                extremo, acelera = v.minimo, min(acelera + paso, maximo)
        lado[i] = 1 if compra else -1
    return valor, lado


def rango_estrecho(velas: Sequence[Vela], n: int = 7) -> list[bool]:
    """NR4 / NR7 de Toby Crabel: la sesión es más angosta que cada una de las `n − 1` anteriores."""
    rangos = [v.maximo - v.minimo for v in velas]
    return [
        i >= n - 1 and all(rangos[i] < rangos[k] for k in range(i - n + 1, i))
        for i in range(len(velas))
    ]
