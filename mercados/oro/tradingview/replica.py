"""Réplica en Python del script «Oro PRO» de TradingView (oro_pro.pine), para medirlo en la historia.

Hace las mismas cuentas que el script, vela por vela y con los mismos supuestos:

- Los indicadores, como los de TradingView: ATR, Supertrend, EMA, MACD, RSI y ADX, con el
  promedio de Wilder donde TradingView lo usa. La semilla de cada promedio es el promedio
  simple de sus primeras velas; después de unos cientos de velas ya no pesa.
- La temporalidad mayor, con su última vela CERRADA (lo mismo que `close[1]` con
  `lookahead_on` en el script: no repinta).
- Entra al cierre de la vela de la señal. Desde la vela siguiente revisa, en este orden: fin
  del horario (cierra a la apertura de la primera vela fuera de él), stop, TP1, TP2 y TP3.
- Si una vela toca el stop y un objetivo, cuenta el stop. Un stop movido vale desde la vela
  siguiente. Una señal contraria cierra al cierre y da la vuelta. El spread se paga una vez.

Solo usa Python, como el resto del bot. Las listas de entrada van alineadas: una posición
por vela, en orden de tiempo.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

DISPARADORES = ("Supertrend", "Cruce de EMA", "MACD", "Ruptura de rango")


@dataclass(frozen=True)
class Parametros:
    """Los mismos valores por defecto del script."""

    disparador: str = "Supertrend"
    st_factor: float = 3.0
    st_atr: int = 10
    ema_rapida: int = 9
    ema_lenta: int = 21
    macd: tuple[int, int, int] = (12, 26, 9)
    ruptura_velas: int = 20
    usar_tendencia: bool = True
    ema_tendencia: int = 200
    usar_htf: bool = True
    htf_minutos: int = 15
    htf_ema: int = 50
    usar_adx: bool = False  # apagado de fábrica desde el 01-12-2026, para que entre más
    adx_minimo: float = 20.0
    usar_rsi: bool = True
    usar_horario: bool = True
    horario: tuple[int, int] = (8 * 60, 12 * 60)  # minutos del día en Nueva York: [desde, hasta)
    cerrar_fin_horario: bool = True
    atr_largo: int = 14
    atr_mult: float = 1.5
    stop_min_atr: float = 0.5
    r: tuple[float, float, float] = (1.0, 2.0, 3.0)
    partes_pct: tuple[float, float] = (33.0, 33.0)
    mover_a_entrada: bool = True
    mover_a_tp1: bool = True
    senal_contraria: bool = True
    spread: float = 0.08


@dataclass(frozen=True)
class Operacion:
    lado: int  # 1 compra, -1 venta
    i_entrada: int
    i_salida: int
    entrada: float
    salida: float
    riesgo: float
    neto_r: float
    motivo: str
    tp1: bool
    tp2: bool


# ───────────────────────────── Indicadores ─────────────────────────────


def _nan_lista(n: int) -> list[float]:
    return [math.nan] * n


def sma_semilla(x: Sequence[float], n: int, alfa: float) -> list[float]:
    """Promedio exponencial con semilla = promedio simple de las n primeras velas válidas."""
    out = _nan_lista(len(x))
    suma, cuenta, previo = 0.0, 0, math.nan
    for k, v in enumerate(x):
        if math.isnan(v):
            continue
        if math.isnan(previo):
            suma += v
            cuenta += 1
            if cuenta == n:
                previo = suma / n
                out[k] = previo
        else:
            previo = alfa * v + (1 - alfa) * previo
            out[k] = previo
    return out


def ema(x: Sequence[float], n: int) -> list[float]:
    return sma_semilla(x, n, 2 / (n + 1))


def rma(x: Sequence[float], n: int) -> list[float]:
    """El promedio de Wilder (ta.rma)."""
    return sma_semilla(x, n, 1 / n)


def rango_verdadero(h: Sequence[float], lo: Sequence[float], c: Sequence[float]) -> list[float]:
    tr = [h[0] - lo[0]]
    for k in range(1, len(c)):
        tr.append(max(h[k] - lo[k], abs(h[k] - c[k - 1]), abs(lo[k] - c[k - 1])))
    return tr


def atr(h: Sequence[float], lo: Sequence[float], c: Sequence[float], n: int) -> list[float]:
    return rma(rango_verdadero(h, lo, c), n)


def supertrend(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], factor: float, n_atr: int
) -> tuple[list[float], list[int]]:
    """ta.supertrend: devuelve la línea y la dirección (-1 sube, 1 baja), igual que TradingView."""
    a = atr(h, lo, c, n_atr)
    linea, direccion = _nan_lista(len(c)), [1] * len(c)
    abajo_prev = arriba_prev = 0.0
    linea_prev = math.nan
    for k in range(len(c)):
        medio = (h[k] + lo[k]) / 2
        arriba, abajo = medio + factor * a[k], medio - factor * a[k]
        if k > 0 and not math.isnan(a[k]):
            if not (abajo > abajo_prev or c[k - 1] < abajo_prev):
                abajo = abajo_prev
            if not (arriba < arriba_prev or c[k - 1] > arriba_prev):
                arriba = arriba_prev
        if k == 0 or math.isnan(a[k - 1]):
            d = 1
        elif linea_prev == arriba_prev:
            d = -1 if c[k] > arriba else 1
        else:
            d = 1 if c[k] < abajo else -1
        direccion[k] = d
        linea[k] = abajo if d == -1 else arriba
        linea_prev = linea[k]
        abajo_prev = 0.0 if math.isnan(abajo) else abajo
        arriba_prev = 0.0 if math.isnan(arriba) else arriba
    return linea, direccion


def rsi(c: Sequence[float], n: int = 14) -> list[float]:
    sube = [math.nan] + [max(c[k] - c[k - 1], 0.0) for k in range(1, len(c))]
    baja = [math.nan] + [max(c[k - 1] - c[k], 0.0) for k in range(1, len(c))]
    ms, mb = rma(sube, n), rma(baja, n)
    out = _nan_lista(len(c))
    for k in range(len(c)):
        if not (math.isnan(ms[k]) or math.isnan(mb[k])):
            out[k] = (
                100.0 if mb[k] == 0 else (0.0 if ms[k] == 0 else 100 - 100 / (1 + ms[k] / mb[k]))
            )
    return out


def adx(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], n: int = 14, suavizado: int = 14
) -> list[float]:
    """ta.dmi(n, suavizado)[2]."""
    mas, menos = [math.nan], [math.nan]
    for k in range(1, len(c)):
        up, down = h[k] - h[k - 1], lo[k - 1] - lo[k]
        mas.append(up if up > down and up > 0 else 0.0)
        menos.append(down if down > up and down > 0 else 0.0)
    tr = rma(rango_verdadero(h, lo, c), n)
    rm, rn = rma(mas, n), rma(menos, n)
    dx = _nan_lista(len(c))
    for k in range(len(c)):
        if not (math.isnan(tr[k]) or math.isnan(rm[k]) or math.isnan(rn[k])) and tr[k] > 0:
            p, m = 100 * rm[k] / tr[k], 100 * rn[k] / tr[k]
            dx[k] = abs(p - m) / (p + m if p + m != 0 else 1)
    return [100 * v for v in rma(dx, suavizado)]


def temporalidad_mayor(
    tiempos: Sequence[int], c: Sequence[float], minutos: int, n_ema: int
) -> tuple[list[float], list[float]]:
    """Cierre y EMA de la última vela CERRADA de la temporalidad mayor, para cada vela."""
    grupos: list[int] = []
    cierres: list[float] = []
    de_cada: list[int] = []
    for t, v in zip(tiempos, c):
        g = t // (minutos * 60)
        if not grupos or grupos[-1] != g:
            grupos.append(g)
            cierres.append(v)
        else:
            cierres[-1] = v
        de_cada.append(len(grupos) - 1)
    media = ema(cierres, n_ema)
    cierre_prev = [cierres[k - 1] if k > 0 else math.nan for k in de_cada]
    media_prev = [media[k - 1] if k > 0 else math.nan for k in de_cada]
    return cierre_prev, media_prev


# ───────────────────────────── Señales ─────────────────────────────


def _cruza_arriba(a: Sequence[float], b: Sequence[float], k: int) -> bool:
    return k > 0 and a[k] > b[k] and a[k - 1] <= b[k - 1]


def senales(
    tiempos: Sequence[int],
    minuto_dia: Sequence[int],
    o: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    p: Parametros = Parametros(),
) -> tuple[list[bool], list[bool], list[float], list[bool]]:
    """Las señales de compra y venta del script, el ATR del stop y si cada vela está en el horario."""
    n = len(c)
    _, dir_st = supertrend(h, lo, c, p.st_factor, p.st_atr)
    e_t = ema(c, p.ema_tendencia)
    a = atr(h, lo, c, p.atr_largo)
    r_ = rsi(c, 14)
    x = adx(h, lo, c, 14, 14)
    if p.usar_htf:
        htf_c, htf_m = temporalidad_mayor(tiempos, c, p.htf_minutos, p.htf_ema)
    else:
        htf_c = htf_m = _nan_lista(n)
    desde, hasta = p.horario
    en_horario = [desde <= m < hasta for m in minuto_dia]
    if p.disparador == "Cruce de EMA":
        er, el = ema(c, p.ema_rapida), ema(c, p.ema_lenta)
        disp_c = [_cruza_arriba(er, el, k) for k in range(n)]
        disp_v = [_cruza_arriba(el, er, k) for k in range(n)]
    elif p.disparador == "MACD":
        rap, len_, sen = p.macd
        er, el = ema(c, rap), ema(c, len_)
        linea = [u - v for u, v in zip(er, el)]
        validos = [k for k, v in enumerate(linea) if not math.isnan(v)]
        senal = _nan_lista(n)
        for k, v in zip(validos, ema([linea[k] for k in validos], sen)):
            senal[k] = v
        disp_c = [_cruza_arriba(linea, senal, k) for k in range(n)]
        disp_v = [_cruza_arriba(senal, linea, k) for k in range(n)]
    elif p.disparador == "Ruptura de rango":
        m = p.ruptura_velas
        techo, piso = _nan_lista(n), _nan_lista(n)
        for k in range(m, n):
            techo[k] = max(h[k - m : k])
            piso[k] = min(lo[k - m : k])
        disp_c = [_cruza_arriba(c, techo, k) for k in range(n)]
        disp_v = [_cruza_arriba(piso, c, k) for k in range(n)]
    else:
        disp_c = [k > 0 and dir_st[k] < 0 and dir_st[k - 1] > 0 for k in range(n)]
        disp_v = [k > 0 and dir_st[k] > 0 and dir_st[k - 1] < 0 for k in range(n)]
    compra, venta = [False] * n, [False] * n
    for k in range(n):
        if not (disp_c[k] or disp_v[k]):
            continue
        comunes = (not p.usar_adx or x[k] >= p.adx_minimo) and (not p.usar_horario or en_horario[k])
        if not comunes:
            continue
        if disp_c[k]:
            compra[k] = (
                (not p.usar_tendencia or c[k] > e_t[k])
                and (not p.usar_htf or htf_c[k] > htf_m[k])
                and (not p.usar_rsi or r_[k] < 70)
            )
        if disp_v[k]:
            venta[k] = (
                (not p.usar_tendencia or c[k] < e_t[k])
                and (not p.usar_htf or htf_c[k] < htf_m[k])
                and (not p.usar_rsi or r_[k] > 30)
            )
    return compra, venta, a, en_horario


# ───────────────────────────── La contabilidad del script ─────────────────────────────


def simular(
    o: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    compra: Sequence[bool],
    venta: Sequence[bool],
    atr_stop: Sequence[float],
    en_horario: Sequence[bool],
    p: Parametros = Parametros(),
    estado: list[tuple[int, float]] | None = None,
) -> list[Operacion]:
    """Las operaciones que marcaría el script, con el mismo orden de revisión y los mismos supuestos.

    Con ``estado`` (una lista vacía), deja también lo que tiene abierto al cierre de cada vela: (lado,
    entrada), con lado 0 y entrada NaN si está por fuera. Es lo que ve el mapa del script en esa vela
    (``mapa.py``), incluida la operación que sigue abierta en la última."""
    parte1 = min(p.partes_pct[0], 100.0) / 100
    parte2 = min(p.partes_pct[1], 100.0 - min(p.partes_pct[0], 100.0)) / 100
    r1, r2, r3 = p.r
    ops: list[Operacion] = []
    lado, i_ent = 0, 0
    entrada = stop = tp1 = tp2 = tp3 = riesgo = math.nan
    tp1_ok = tp2_ok = False
    abierto = resultado = 0.0
    for k in range(len(c)):
        salida, motivo = math.nan, ""
        fin_horario = k > 0 and en_horario[k - 1] and not en_horario[k]
        if lado != 0 and k > i_ent:
            if p.cerrar_fin_horario and p.usar_horario and fin_horario:
                salida, motivo = o[k], "Fin del horario"
            elif (lado == 1 and lo[k] <= stop) or (lado == -1 and h[k] >= stop):
                salida = stop
                if tp2_ok and p.mover_a_tp1:
                    motivo = "Stop en TP1"
                elif tp1_ok and p.mover_a_entrada:
                    motivo = "Stop en la entrada"
                else:
                    motivo = "SL"
            else:
                if not tp1_ok and ((lado == 1 and h[k] >= tp1) or (lado == -1 and lo[k] <= tp1)):
                    tp1_ok = True
                    resultado += parte1 * r1
                    abierto -= parte1
                    if p.mover_a_entrada:
                        stop = entrada
                if (
                    tp1_ok
                    and not tp2_ok
                    and ((lado == 1 and h[k] >= tp2) or (lado == -1 and lo[k] <= tp2))
                ):
                    tp2_ok = True
                    resultado += parte2 * r2
                    abierto -= parte2
                    if p.mover_a_tp1:
                        stop = tp1
                if tp2_ok and ((lado == 1 and h[k] >= tp3) or (lado == -1 and lo[k] <= tp3)):
                    salida, motivo = tp3, "TP3"
        if (
            lado != 0
            and math.isnan(salida)
            and p.senal_contraria
            and k > i_ent
            and ((lado == 1 and venta[k]) or (lado == -1 and compra[k]))
        ):
            salida, motivo = c[k], "Señal contraria"
        if lado != 0 and not math.isnan(salida):
            resultado += abierto * lado * (salida - entrada) / riesgo
            ops.append(
                Operacion(
                    lado,
                    i_ent,
                    k,
                    entrada,
                    salida,
                    riesgo,
                    resultado - p.spread / riesgo,
                    motivo,
                    tp1_ok,
                    tp2_ok,
                )
            )
            lado = 0
            tp1_ok = tp2_ok = False
            abierto = resultado = 0.0
        if lado == 0 and (compra[k] or venta[k]):
            nuevo = 1 if compra[k] else -1
            distancia = p.atr_mult * atr_stop[k]
            distancia = max(distancia, p.stop_min_atr * atr_stop[k])
            if not math.isnan(distancia) and distancia > 0:
                lado, i_ent = nuevo, k
                entrada, riesgo = c[k], distancia
                stop = c[k] - lado * distancia
                tp1, tp2, tp3 = (c[k] + lado * rr * distancia for rr in (r1, r2, r3))
                tp1_ok = tp2_ok = False
                abierto, resultado = 1.0, 0.0
        if estado is not None:
            estado.append((lado, entrada if lado != 0 else math.nan))
    return ops


def resumen(ops: Sequence[Operacion]) -> dict[str, float | int | None]:
    """Lo mismo que la tabla del script: cuántas, ganadoras, factor, promedio y peor racha."""
    netos = [op.neto_r for op in ops]
    gana = sum(v for v in netos if v > 0)
    pierde = -sum(v for v in netos if v <= 0)
    racha = peor = 0
    for v in netos:
        racha = 0 if v > 0 else racha + 1
        peor = max(peor, racha)
    n = len(netos)
    return {
        "operaciones": n,
        "ganadoras_pct": round(100 * sum(v > 0 for v in netos) / n, 1) if n else None,
        "factor_ganancia": round(gana / pierde, 3) if pierde > 0 else None,
        "promedio_r": round(statistics.fmean(netos), 4) if n else None,
        "margen_r": round(1.96 * statistics.stdev(netos) / math.sqrt(n), 4) if n > 1 else None,
        "total_r": round(sum(netos), 2),
        "peor_racha": peor,
        "tp1": sum(op.tp1 for op in ops),
        "tp2": sum(op.tp2 for op in ops),
        "tp3": sum(op.motivo == "TP3" for op in ops),
        "stop": sum(op.motivo in ("SL", "Stop en la entrada", "Stop en TP1") for op in ops),
        "otras": sum(op.motivo in ("Fin del horario", "Señal contraria") for op in ops),
    }
