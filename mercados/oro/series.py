"""Series de tiempo y las cuentas que se hacen con ellas.

Una lección de las tesis que vinieron con el pedido manda en este archivo. La
de la Universidad Pompeu Fabra (2012) explicó el precio del oro con una
regresión de R² = 0,94... con un Durbin-Watson de 0,058 (pág. 68 del PDF). Ese
R² no significa nada: dos series que suben con el tiempo siempre «se parecen».
Es la regresión espuria de manual, y los propios autores lo reconocen.

Por eso aquí **nunca se correlacionan niveles**, solo **cambios**: lo que se
movió el oro en la semana contra lo que se movió la tasa en esa misma semana.
Y cada correlación sale con su intervalo de confianza, para que un -0,15 sobre
pocos datos no pase por una relación.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from ..medicion import z_para

Punto = tuple[date, float]

#: Por debajo de esta cantidad de pares no se da una correlación: con menos,
#: el intervalo es tan ancho que cabe cualquier respuesta.
PARES_MINIMOS = 20


@dataclass(frozen=True)
class Serie:
    """Una variable en el tiempo, con de dónde salió para poder rastrearla."""

    clave: str
    nombre: str
    unidad: str
    fuente: str
    puntos: tuple[Punto, ...]

    def __post_init__(self) -> None:
        fechas = [f for f, _ in self.puntos]
        if fechas != sorted(fechas) or len(set(fechas)) != len(fechas):
            raise ValueError(f"{self.clave}: las fechas deben ir en orden y sin repetirse")

    @property
    def vacia(self) -> bool:
        return not self.puntos

    def ultimo(self) -> Punto | None:
        return self.puntos[-1] if self.puntos else None

    def hasta(self, fecha: date) -> Serie:
        """La misma serie, cortada en `fecha` (inclusive)."""
        return Serie(
            self.clave,
            self.nombre,
            self.unidad,
            self.fuente,
            tuple(p for p in self.puntos if p[0] <= fecha),
        )


def ordenar(puntos: Sequence[Punto]) -> tuple[Punto, ...]:
    """Ordena por fecha y, si una fecha viene dos veces, se queda con la última."""
    por_fecha: dict[date, float] = {}
    for fecha, valor in puntos:
        por_fecha[fecha] = valor
    return tuple(sorted(por_fecha.items()))


# ---------------------------------------------------------------- cambios
def es_tasa(unidad: str) -> bool:
    """Las tasas (en %) se comparan restando; los precios, en porcentaje."""
    return unidad.strip() == "%"


def cambio(anterior: float, actual: float, unidad: str) -> float | None:
    """Cuánto se movió: en puntos básicos si es una tasa, en % si es un precio.

    Una tasa que pasa de 2,50 % a 2,75 % subió 25 puntos básicos, no un 10 %:
    hablar de «la tasa subió un 10 %» confunde a cualquiera.
    """
    if es_tasa(unidad):
        return (actual - anterior) * 100.0
    if anterior <= 0 or actual <= 0:
        return None
    return (actual / anterior - 1.0) * 100.0


def cambio_en(puntos: Sequence[Punto], observaciones: int, unidad: str) -> float | None:
    """El cambio entre el último dato y el de `observaciones` datos atrás."""
    if observaciones <= 0 or len(puntos) <= observaciones:
        return None
    return cambio(puntos[-1 - observaciones][1], puntos[-1][1], unidad)


def rendimiento_log(anterior: float, actual: float) -> float | None:
    if anterior <= 0 or actual <= 0:
        return None
    return math.log(actual / anterior)


# ---------------------------------------------------------------- semanas
def _lunes(fecha: date) -> date:
    return fecha - timedelta(days=fecha.weekday())


def ultimo_de_cada_semana(puntos: Sequence[Punto]) -> list[Punto]:
    """El último dato de cada semana (de lunes a domingo).

    Se trabaja por semanas y no por días porque cada fuente cierra a otra hora:
    el futuro del oro liquida a la 1:30 p. m. de Nueva York, el dólar a las 5
    p. m. y las tasas de la Reserva Federal tienen su propia hora. Comparar día
    contra día mezcla horas distintas; semana contra semana, casi no.
    """
    por_semana: dict[date, Punto] = {}
    for fecha, valor in puntos:
        por_semana[_lunes(fecha)] = (fecha, valor)
    return [por_semana[k] for k in sorted(por_semana)]


def pares_semanales(
    a: Sequence[Punto], unidad_a: str, b: Sequence[Punto], unidad_b: str
) -> list[tuple[date, float, float]]:
    """(fecha, cambio de A, cambio de B) en las semanas que traen las dos.

    Solo semanas seguidas: si a una de las dos le falta una semana, ese par
    no se arma, en vez de comparar un cambio de una semana con uno de dos.
    """
    sa = {_lunes(f): v for f, v in ultimo_de_cada_semana(a)}
    sb = {_lunes(f): v for f, v in ultimo_de_cada_semana(b)}
    comunes = sorted(set(sa) & set(sb))
    pares = []
    for previa, actual in zip(comunes, comunes[1:], strict=False):
        if actual - previa != timedelta(days=7):
            continue
        ca = cambio(sa[previa], sa[actual], unidad_a)
        cb = cambio(sb[previa], sb[actual], unidad_b)
        if ca is None or cb is None:
            continue
        pares.append((actual, ca, cb))
    return pares


# ---------------------------------------------------------------- correlación
@dataclass(frozen=True)
class Correlacion:
    """Una correlación con su margen. `distinta_de_cero` es lo que importa."""

    r: float
    bajo: float
    alto: float
    pares: int

    @property
    def distinta_de_cero(self) -> bool:
        return self.bajo > 0 or self.alto < 0

    def como_dict(self) -> dict:
        return {
            "r": round(self.r, 3),
            "bajo": round(self.bajo, 3),
            "alto": round(self.alto, 3),
            "pares": self.pares,
            "distinta_de_cero": self.distinta_de_cero,
        }


def correlacion(xs: Sequence[float], ys: Sequence[float], pruebas: int = 1) -> Correlacion | None:
    """Correlación de Pearson con su intervalo (transformación de Fisher).

    `pruebas` es cuántas correlaciones se están mirando a la vez: el margen se
    corrige por Bonferroni, igual que en la medición de las velas. Mirar 20
    correlaciones y quedarse con la que «salió» es la forma más rápida de
    creer en una relación que no existe.
    """
    n = len(xs)
    if n != len(ys):
        raise ValueError("las dos listas deben tener el mismo largo")
    if n < PARES_MINIMOS:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    r = max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))
    z = math.atanh(max(-0.999999, min(0.999999, r)))
    margen = z_para(pruebas) / math.sqrt(n - 3)
    return Correlacion(r=r, bajo=math.tanh(z - margen), alto=math.tanh(z + margen), pares=n)


def correlacion_entre(
    pares: Sequence[tuple[date, float, float]],
    desde: date | None = None,
    hasta: date | None = None,
    pruebas: int = 1,
) -> Correlacion | None:
    elegidos = [
        (x, y)
        for f, x, y in pares
        if (desde is None or f >= desde) and (hasta is None or f <= hasta)
    ]
    if not elegidos:
        return None
    xs, ys = zip(*elegidos, strict=True)
    return correlacion(xs, ys, pruebas=pruebas)


def percentil(valores: Sequence[float], x: float) -> float | None:
    """En qué percentil cae `x` dentro de `valores` (0 = el menor, 100 = el mayor)."""
    if not valores:
        return None
    menores = sum(1 for v in valores if v < x)
    iguales = sum(1 for v in valores if v == x)
    return 100.0 * (menores + 0.5 * iguales) / len(valores)
