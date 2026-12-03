"""El cono del mapa de «Oro PRO»: hasta dónde suele llegar el oro en la próxima hora.

No dice hacia dónde, sino cuánto. Sale de lo único que se repite casi igual en 17 años: cuánto
se mueve el oro en cada media hora del día (guía del bot, sección 18). Las dos mitades de los
17 años se parecen en 0,97. El perfil está en ``perfil_volatilidad.json``, con su fuente.

Las cuentas son las mismas del script de TradingView (``oro_pro_estrategia.pine``, capa «cono»):

1. El movimiento de cada minuto es |ln(cierre / cierre anterior)|.
2. Se divide por el factor de su media hora. Así queda «en minutos promedio del día»: un
   minuto de las 9:30 (factor 1,97) que se movió 2 pb cuenta como 1 pb.
3. La base es el promedio de esos valores en los últimos 120 minutos.
4. En cada minuto de la próxima hora se espera ``base × factor`` de movimiento absoluto. Si el
   movimiento es normal, la desviación es raíz(π/2) veces eso, y en un camino al azar las
   varianzas se suman: a h minutos, desviación = raíz(Σ (base × factor × raíz(π/2))²).
5. El cono de 68 % es ±1 desviación y el de 95 %, ±2.

Los supuestos (movimiento normal y al azar) no son ciertos del todo: el oro tiene colas gordas.
Por eso el cono se midió en 17 años antes de dibujarlo (``calibrar``), y la guía dice cuántas
veces acertó.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

RAIZ_PI_MEDIOS = math.sqrt(math.pi / 2)
_DATOS = json.loads(
    (Path(__file__).with_name("perfil_volatilidad.json")).read_text(encoding="utf-8")
)

#: Factor de cada media hora de Nueva York (0 = 0:00-0:29 … 47 = 23:30-23:59). 1 = el promedio.
PERFIL: tuple[float, ...] = tuple(float(x) for x in _DATOS["factor"])


def factor(minuto_del_dia: int) -> float:
    """El factor de la media hora a la que pertenece un minuto del día (0 a 1439, hora de Nueva York)."""
    return PERFIL[(int(minuto_del_dia) % 1440) // 30]


def base(absolutos: Sequence[float], minutos: Sequence[int]) -> float:
    """Promedio de los movimientos absolutos de 1 minuto, cada uno dividido por el factor de su media hora."""
    if not absolutos:
        return 0.0
    return sum(a / factor(m) for a, m in zip(absolutos, minutos)) / len(absolutos)


def desviaciones(b: float, minuto_actual: int, horizonte: int = 60) -> list[float]:
    """La desviación acumulada (en rendimiento logarítmico) a 1, 2, … ``horizonte`` minutos."""
    salida, suma = [], 0.0
    for h in range(1, horizonte + 1):
        sigma_minuto = b * factor(minuto_actual + h) * RAIZ_PI_MEDIOS
        suma += sigma_minuto**2
        salida.append(math.sqrt(suma))
    return salida


def cono(
    precio: float, b: float, minuto_actual: int, horizonte: int = 60
) -> dict[int, tuple[float, float]]:
    """Cada 15 minutos: (amplitud del 68 %, amplitud del 95 %) en USD, hacia arriba y hacia abajo."""
    d = desviaciones(b, minuto_actual, horizonte)
    return {h: (precio * d[h - 1], precio * 2 * d[h - 1]) for h in range(15, horizonte + 1, 15)}


def calibrar(
    ny: Sequence[int],
    cierres: Sequence[float],
    cada: int = 15,
    ventana: int = 120,
    horizonte: int = 60,
    con_perfil: bool = True,
    franja: tuple[int, int] | None = None,
) -> dict[str, float | int]:
    """En los datos dados (minutos de Nueva York, en orden), ¿cuántas veces terminó el precio dentro del cono?

    Mira un punto de partida cada ``cada`` minutos, siempre que haya ``ventana`` minutos seguidos antes y
    ``horizonte`` minutos seguidos después. Con ``con_perfil=False`` todos los factores valen 1 (el cono
    «plano», para comparar). Con ``franja=(desde, hasta)`` solo cuenta las partidas en esos minutos del día.
    """
    n = len(cierres)
    absolutos = [0.0] * n
    seguidos = [0] * n  # cuántos minutos seguidos (sin hueco) terminan en este
    for i in range(1, n):
        if ny[i] - ny[i - 1] == 60 and cierres[i] > 0 and cierres[i - 1] > 0:
            absolutos[i] = abs(math.log(cierres[i] / cierres[i - 1]))
            seguidos[i] = seguidos[i - 1] + 1
    minuto = [(t % 86400) // 60 for t in ny]
    f = [factor(m) if con_perfil else 1.0 for m in minuto]
    normal = [a / x for a, x in zip(absolutos, f)]
    acumulado = [0.0]
    for x in normal:
        acumulado.append(acumulado[-1] + x)
    dentro1 = dentro2 = total = 0
    for i in range(ventana, n - horizonte):
        if (
            minuto[i] % cada
            or seguidos[i] < ventana
            or seguidos[i + horizonte] < seguidos[i] + horizonte
        ):
            continue
        if franja and not (franja[0] <= minuto[i] < franja[1]):
            continue
        b = (acumulado[i + 1] - acumulado[i + 1 - ventana]) / ventana
        if b <= 0:
            continue
        varianza = sum(
            (b * (factor(minuto[i] + h) if con_perfil else 1.0) * RAIZ_PI_MEDIOS) ** 2
            for h in range(1, horizonte + 1)
        )
        sigma = math.sqrt(varianza)
        mov = abs(math.log(cierres[i + horizonte] / cierres[i]))
        total += 1
        dentro1 += mov <= sigma
        dentro2 += mov <= 2 * sigma
    if total == 0:
        return {"n": 0}
    return {
        "n": total,
        "dentro_68": round(100 * dentro1 / total, 1),
        "dentro_95": round(100 * dentro2 / total, 1),
    }
