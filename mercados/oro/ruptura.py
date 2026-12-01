"""La regla «Ruptura» del oro, en Python: la referencia de OroBot.mq5 y de oro_ruptura_estrategia.pine.

Sale del video 1 que Yesid pasó el 01-12-2026. Al autor se la encontró un buscador automático de estrategias
(StrategyQuant), con el oro de 2018 a 2024. Va en velas de 1 hora y solo compra:

1. La VWAP de 11 velas. De fábrica va sin pesos: el promedio del precio típico, (máximo + mínimo + cierre) / 3. Es la
   versión que se midió en 17 años, porque HistData no trae volumen. Con ``vwap_con_volumen`` se pesa por el volumen.
2. Cuando la VWAP lleva 2 velas cayendo (vwap[k] < vwap[k-1] < vwap[k-2]), al cierre de la vela k queda una orden de
   compra en el máximo de las últimas 30 velas (de k-29 a k). Mientras siga cayendo, la orden se renueva. Si en 8 velas
   el precio no la toca, se borra.
3. Compra cuando el precio de COMPRA (ask) llega al nivel. Si el minuto abre por encima, compra en esa apertura.
4. Stop: 1,1 ATR de 200 velas debajo de la entrada, con el ATR de la vela de la señal.
5. En la apertura de cada vela nueva, si va ganando, sube el stop a esa apertura menos 0,8. Sale de tres maneras:
   - cuando el precio de VENTA (bid) toca el stop;
   - en la apertura de la 5.ª vela después de la de la entrada;
   - en la apertura de la última vela del viernes (16:00 de Nueva York), para no pasar el fin de semana. Esa vela
     tampoco compra.

Las velas de 1 hora se arman con las de 1 minuto. Así se resuelve la vela de la entrada: el stop solo cuenta en los
minutos DESPUÉS del de la compra. Con velas de 1 hora no se sabe si el precio bajó antes o después de entrar. Contando
siempre lo peor, la regla pierde: de +0,17 R se pasa a −0,49 R por operación (guía del bot, sección 17).

Lo que dio está en la guía del bot, sección 17. No predice el precio: es una regla que en la historia ganó un poco más
de lo que perdió.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from mercados.oro.tradingview.replica import atr


@dataclass(frozen=True)
class Parametros:
    """Los mismos valores de fábrica de OroBot.mq5 (grupo «Ruptura») y de oro_ruptura_estrategia.pine."""

    vwap_velas: int = 11
    vwap_con_volumen: bool = False
    velas_cayendo: int = 2
    maximo_velas: int = 30
    validez_velas: int = 8
    atr_largo: int = 200
    atr_mult: float = 1.1
    trailing_usd: float = 0.8
    velas_maximas: int = 5
    cerrar_viernes: bool = True
    # Hora de Nueva York de la última vela del viernes (el oro cierra a las 17:00).
    hora_viernes: int = 16
    deslizamiento: float = 0.0  # USD por onza, en contra, en la entrada y en cada salida


@dataclass(frozen=True)
class Operacion:
    t_entrada: int  # segundos de la hora de Nueva York (contada como si fuera UTC)
    t_salida: int
    entrada: float  # precio de compra (ask)
    stop_inicial: float
    salida: float  # precio de venta (bid)
    riesgo: float  # USD por onza entre la entrada y el stop inicial
    neto_r: float
    motivo: str  # "stop", "stop en la hora de la entrada", "tiempo" o "viernes"


@dataclass(frozen=True)
class Horas:
    """Velas de 1 hora armadas con las de 1 minuto, con el rango de minutos de cada una."""

    t: list[int]
    o: list[float]
    h: list[float]
    lo: list[float]
    c: list[float]
    v: list[float]
    desde: list[int]  # índice del primer minuto de la hora
    hasta: list[int]  # índice siguiente al último minuto


def velas_de_una_hora(
    t_ny: Sequence[int],
    o: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    volumen: Sequence[float] | None = None,
) -> Horas:
    """Junta los minutos por hora (los minutos van en orden de tiempo)."""
    hs = Horas([], [], [], [], [], [], [], [])
    for i, t in enumerate(t_ny):
        inicio = int(t) // 3600 * 3600
        if not hs.t or hs.t[-1] != inicio:
            if hs.t:
                hs.hasta.append(i)
            hs.t.append(inicio)
            hs.o.append(o[i])
            hs.h.append(h[i])
            hs.lo.append(lo[i])
            hs.c.append(c[i])
            hs.v.append(volumen[i] if volumen is not None else 0.0)
            hs.desde.append(i)
        else:
            hs.h[-1] = max(hs.h[-1], h[i])
            hs.lo[-1] = min(hs.lo[-1], lo[i])
            hs.c[-1] = c[i]
            if volumen is not None:
                hs.v[-1] += volumen[i]
    if hs.t:
        hs.hasta.append(len(t_ny))
    return hs


def vwap(hs: Horas, n: int, con_volumen: bool) -> list[float]:
    """La VWAP de n velas. Sin volumen (o con volumen en cero), el promedio simple del precio típico."""
    tipico = [(a + b + c) / 3 for a, b, c in zip(hs.h, hs.lo, hs.c)]
    out = [math.nan] * len(tipico)
    for k in range(n - 1, len(tipico)):
        tramo = tipico[k - n + 1 : k + 1]
        if con_volumen:
            pesos = hs.v[k - n + 1 : k + 1]
            total = sum(pesos)
            if total > 0:
                out[k] = sum(p * w for p, w in zip(tramo, pesos)) / total
                continue
        out[k] = sum(tramo) / n
    return out


def vwap_cayendo(vw: Sequence[float], k: int, velas: int) -> bool:
    """¿La VWAP lleva ``velas`` velas seguidas cayendo al cierre de la vela k?"""
    if k < velas:
        return False
    for i in range(velas):
        ahora, antes = vw[k - i], vw[k - i - 1]
        if math.isnan(ahora) or math.isnan(antes) or not ahora < antes:
            return False
    return True


def _viernes_tarde(t_ny: int, hora: int) -> bool:
    # La hora de Nueva York, contada como si fuera UTC.
    d = datetime.fromtimestamp(t_ny, timezone.utc)
    return d.weekday() == 4 and d.hour >= hora


def simular(
    t_ny: Sequence[int],
    bid_o: Sequence[float],
    bid_h: Sequence[float],
    bid_l: Sequence[float],
    bid_c: Sequence[float],
    ask_o: Sequence[float] | None = None,
    ask_h: Sequence[float] | None = None,
    volumen: Sequence[float] | None = None,
    p: Parametros = Parametros(),
    spread: float = 0.0,
) -> list[Operacion]:
    """La regla sobre velas de 1 minuto. Sin precios de compra (ask), usa el de venta más ``spread``.

    Una sola operación a la vez. Después de una salida, la señal se vuelve a mirar al cierre de la vela de la salida
    (lo mismo que hace el robot en la apertura de la vela siguiente).
    """
    if ask_o is None:
        ask_o = [x + spread for x in bid_o]
    if ask_h is None:
        ask_h = [x + spread for x in bid_h]
    hs = velas_de_una_hora(t_ny, bid_o, bid_h, bid_l, bid_c, volumen)
    n = len(hs.c)
    if n <= max(p.maximo_velas, p.vwap_velas + p.velas_cayendo):
        return []  # sin datos, o muy pocas velas para la señal
    a = atr(hs.h, hs.lo, hs.c, p.atr_largo)
    vw = vwap(hs, p.vwap_velas, p.vwap_con_volumen)
    desl = p.deslizamiento
    ops: list[Operacion] = []
    orden, vence, atr_orden = math.nan, -1, math.nan
    k = max(p.maximo_velas, p.vwap_velas + p.velas_cayendo) - 1
    while k < n - 1:
        # Sin ATR (el precio quieto) no hay stop: no pone orden.
        if vwap_cayendo(vw, k, p.velas_cayendo) and a[k] > 0:
            orden, vence, atr_orden = (
                max(hs.h[k - p.maximo_velas + 1 : k + 1]),
                k + p.validez_velas,
                a[k],
            )
        j = k + 1
        bloqueada = p.cerrar_viernes and _viernes_tarde(hs.t[j], p.hora_viernes)
        if not math.isnan(orden) and j <= vence and not bloqueada:
            mm = next((i for i in range(hs.desde[j], hs.hasta[j]) if ask_h[i] >= orden), None)
            if mm is not None:
                entrada = max(orden, ask_o[mm]) + desl
                riesgo = p.atr_mult * atr_orden
                stop = entrada - riesgo
                salida, motivo, t_salida, siguiente = math.nan, "", 0, j
                # La vela de la entrada, minuto a minuto: el stop solo cuenta después del minuto de la compra.
                for i in range(mm + 1, hs.hasta[j]):
                    if bid_l[i] <= stop:
                        salida, motivo, t_salida = (
                            stop - desl,
                            "stop en la hora de la entrada",
                            int(t_ny[i]),
                        )
                        break
                m = j + 1
                while math.isnan(salida) and m < n:
                    if p.cerrar_viernes and _viernes_tarde(hs.t[m], p.hora_viernes):
                        salida, motivo, t_salida, siguiente = hs.o[m] - desl, "viernes", hs.t[m], m
                        break
                    if m - j >= p.velas_maximas:
                        salida, motivo, t_salida, siguiente = hs.o[m] - desl, "tiempo", hs.t[m], m
                        break
                    if hs.o[m] > entrada and hs.o[m] - p.trailing_usd > stop:
                        stop = hs.o[m] - p.trailing_usd
                    if hs.o[m] <= stop:
                        salida, motivo, t_salida, siguiente = hs.o[m] - desl, "stop", hs.t[m], m
                    elif hs.lo[m] <= stop:
                        salida, motivo, t_salida, siguiente = stop - desl, "stop", hs.t[m], m
                    m += 1
                if math.isnan(salida):
                    break  # quedó abierta al final de los datos
                ops.append(
                    Operacion(
                        int(t_ny[mm]),
                        t_salida,
                        round(entrada, 5),
                        round(entrada - riesgo, 5),
                        round(salida, 5),
                        riesgo,
                        (salida - entrada) / riesgo,
                        motivo,
                    )
                )
                orden = math.nan
                k = siguiente
                continue
        if not math.isnan(orden) and j > vence:
            orden = math.nan
        k += 1
    return ops


def resumen(ops: Sequence[Operacion]) -> dict[str, float | int | None]:
    """Promedio por operación en R (riesgos), su margen al 95 %, ganadoras y factor de ganancia."""
    r = [o.neto_r for o in ops]
    if len(r) < 3:
        return {"n": len(r)}
    sd = statistics.stdev(r)
    ganado = sum(x for x in r if x > 0)
    perdido = -sum(x for x in r if x < 0)
    media = statistics.fmean(r)
    return {
        "n": len(r),
        "promedio_r": round(media, 3),
        "margen_r": round(1.96 * sd / math.sqrt(len(r)), 3),
        "t": round(media / (sd / math.sqrt(len(r))), 2) if sd > 0 else None,
        "ganadoras_pct": round(100 * sum(1 for x in r if x > 0) / len(r), 1),
        "factor": round(ganado / perdido, 2) if perdido > 0 else None,
        "total_r": round(sum(r), 1),
    }
