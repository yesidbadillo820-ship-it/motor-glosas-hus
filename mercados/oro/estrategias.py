"""Las estrategias de las guías, medidas contra la historia real del oro.

Las guías del pedido (FBS y LiteFinance, dos brókers) proponen estrategias con
reglas concretas: medias de 20, 50 y 190; rupturas con el RSI entre 50 y 70;
RSI en sobreventa con cruce del MACD; comprar en enero y salir en febrero.
Ninguna publica un solo resultado medido. Este módulo no repite la promesa:
la **mide**, con cuatro cuidados que la hacen creíble:

1. **Sin mirar el futuro.** La señal se calcula con el cierre del día y la
   entrada es la apertura del día siguiente. Una prueba lo comprueba
   cambiando los precios futuros y viendo que las señales pasadas no cambian.
2. **Con costos.** Diferencial de 0,30 USD por onza en cada operación y el
   costo de mantener una compra de un día para otro (swap), con las cifras de
   la guía de FBS (ficha R05). Se pueden cambiar.
3. **Contra la tasa base.** La pregunta no es «¿gana?» sino «¿gana MÁS que
   entrar un día cualquiera con las mismas reglas de salida?». En un mercado
   que sube, cualquier estrategia compradora «gana»; eso no es mérito de la
   señal. Por eso cada estrategia se compara con entrar todos los días con su
   mismo stop y su mismo objetivo.
4. **Con la corrección por probar muchas cosas a la vez** (Bonferroni, la
   misma de la medición de velas): se miden más de 20 preguntas de una
   sentada, y una de cada veinte «sale» por pura suerte.

Lo que depende del máximo y el mínimo del día (stops y objetivos) se mide
desde 2009 cuando el precio viene de Yahoo: antes, el 27 % de las sesiones
traen esos dos datos mal guardados (ver ``fuentes.py``).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date

from ..dominio import Vela
from ..medicion import CASOS_MINIMOS, wilson, z_para
from . import indicadores as ind

#: Los umbrales del RSI que ponen las guías. Viven aquí, en un solo lugar,
#: porque los usan las señales que se miden y las «posibles entradas» del día
#: (planes.py): si estuvieran escritos dos veces, tarde o temprano dirían cosas
#: distintas.
RSI_SOBREVENTA = 30.0
RSI_SOBRECOMPRA = 70.0
RSI_RUPTURA_COMPRA = (50.0, 70.0)
RSI_RUPTURA_VENTA = (30.0, 50.0)

#: Desde cuándo son confiables el máximo y el mínimo del futuro en Yahoo.
RANGO_CONFIABLE_DESDE = date(2009, 1, 1)

#: El récord nominal de 1980, que el oro no volvió a superar hasta 2008
#: (VT Markets, «Guía Completa del Oro 2026», tabla de precios históricos).
MAXIMO_1980 = 850.0

#: Los tramos en que se mira si una estrategia es estable.
TRAMOS = (
    (date(2000, 1, 1), date(2012, 12, 31)),
    (date(2013, 1, 1), date(2021, 12, 31)),
    (date(2022, 1, 1), date(2100, 1, 1)),
)


@dataclass(frozen=True)
class Costos:
    diferencial_usd: float = 0.30
    swap_anual_pct: float = 2.0

    def de(self, lado: int, entrada: float, noches: int) -> float:
        """El costo de una operación, en % del precio de entrada."""
        costo = self.diferencial_usd / entrada * 100.0
        if lado > 0:
            costo += self.swap_anual_pct * noches / 365.0
        return costo


@dataclass(frozen=True)
class Operacion:
    entrada_fecha: date
    salida_fecha: date
    lado: int
    entrada: float
    salida: float
    motivo: str
    sesiones: int
    rendimiento: float  # % neto de costos


@dataclass(frozen=True)
class Plan:
    """Cómo se sale de una operación: stop, objetivo y tope de sesiones."""

    stop: float
    objetivo: float | None
    sesiones: int


# --------------------------------------------------------------- el motor
def salir(velas: Sequence[Vela], i: int, lado: int, plan: Plan) -> tuple[int, float, str]:
    """Recorre las sesiones desde la entrada (apertura de `i`) hasta que algo la cierre.

    Si en la misma sesión se tocan el stop y el objetivo, se cuenta el stop:
    con velas diarias no se sabe qué pasó primero, y suponer lo bueno
    inflaría los resultados.
    """
    fin = min(len(velas), i + plan.sesiones)
    for j in range(i, fin):
        v = velas[j]
        if j > i:
            if (lado > 0 and v.apertura <= plan.stop) or (lado < 0 and v.apertura >= plan.stop):
                return j, v.apertura, "stop (hueco)"
            if plan.objetivo is not None and (
                (lado > 0 and v.apertura >= plan.objetivo)
                or (lado < 0 and v.apertura <= plan.objetivo)
            ):
                return j, v.apertura, "objetivo"
        toca_stop = v.minimo <= plan.stop if lado > 0 else v.maximo >= plan.stop
        toca_obj = plan.objetivo is not None and (
            v.maximo >= plan.objetivo if lado > 0 else v.minimo <= plan.objetivo
        )
        if toca_stop:
            return j, plan.stop, "stop"
        if toca_obj:
            return j, plan.objetivo, "objetivo"  # type: ignore[return-value]
    j = fin - 1
    return j, velas[j].cierre, "tiempo" if fin - i == plan.sesiones else "fin de los datos"


def operar(
    velas: Sequence[Vela], i: int, lado: int, plan: Plan, costos: Costos
) -> Operacion | None:
    """Abre en la apertura de `i`. Si la apertura ya pasó el stop, no hay operación."""
    if i >= len(velas):
        return None
    entrada = velas[i].apertura
    if (lado > 0 and plan.stop >= entrada) or (lado < 0 and plan.stop <= entrada):
        return None
    j, precio, motivo = salir(velas, i, lado, plan)
    noches = (velas[j].fecha - velas[i].fecha).days
    bruto = lado * (precio - entrada) / entrada * 100.0
    return Operacion(
        velas[i].fecha,
        velas[j].fecha,
        lado,
        entrada,
        precio,
        motivo,
        j - i + 1,
        bruto - costos.de(lado, entrada, noches),
    )


def con_objetivo(entrada: float, stop: float, veces: float | None) -> float | None:
    """El objetivo a `veces` el riesgo (la distancia entre la entrada y el stop)."""
    if veces is None:
        return None
    return entrada + veces * (entrada - stop)


# ----------------------------------------------------------- la medición
@dataclass
class Resultado:
    """Las operaciones de una estrategia y su base, separada por lado.

    La base se arma por lado (compras con compras, ventas con ventas) y se
    pondera con la mezcla de la estrategia. Si se mezclaran mitad y mitad, una
    estrategia que compra más de lo que vende «le ganaría» a la base en un
    mercado que sube solo por eso, sin ningún mérito de la señal.
    """

    clave: str
    nombre: str
    fichas: tuple[str, ...]
    regla: str
    operaciones: list[Operacion] = field(default_factory=list)
    base_por_lado: dict[int, list[Operacion]] = field(default_factory=dict)
    pruebas: int = 1
    nota: str = ""

    @property
    def casos(self) -> int:
        return len(self.operaciones)

    def _base(self) -> tuple[float | None, float | None, int]:
        """(media, % de aciertos, casos) de la base, con la mezcla de lados de la estrategia."""
        total = len(self.operaciones)
        casos = sum(len(v) for v in self.base_por_lado.values())
        if not total:
            todos = [o.rendimiento for v in self.base_por_lado.values() for o in v]
            if not todos:
                return None, None, 0
            return (
                statistics.fmean(todos),
                100.0 * sum(1 for x in todos if x > 0) / len(todos),
                casos,
            )
        media = aciertos = 0.0
        for lado in (1, -1):
            peso = sum(1 for o in self.operaciones if o.lado == lado) / total
            if not peso:
                continue
            base = [o.rendimiento for o in self.base_por_lado.get(lado) or []]
            if not base:
                return None, None, casos
            media += peso * statistics.fmean(base)
            aciertos += peso * 100.0 * sum(1 for x in base if x > 0) / len(base)
        return media, aciertos, casos

    def _por_lado(self) -> dict:
        """Compras y ventas por separado, cada una contra su propia base.

        «Tocó primero el objetivo» es la pregunta probabilística de verdad: de
        cada 100 operaciones, en cuántas llegó el precio al objetivo antes que
        al stop. Con una salida 1:2, el azar daría 33.
        """
        salida = {}
        for lado, nombre in ((1, "compra"), (-1, "venta")):
            ops = [o for o in self.operaciones if o.lado == lado]
            base = self.base_por_lado.get(lado) or []
            salida[nombre] = {
                "casos": len(ops),
                "media": _r(statistics.fmean(o.rendimiento for o in ops)) if ops else None,
                "objetivo_primero": _pct(sum(o.motivo == "objetivo" for o in ops), len(ops)),
                "base_casos": len(base),
                "base_media": _r(statistics.fmean(o.rendimiento for o in base)) if base else None,
                "base_objetivo_primero": _pct(sum(o.motivo == "objetivo" for o in base), len(base)),
            }
        return salida

    def resumen(self) -> dict:
        rend = [o.rendimiento for o in self.operaciones]
        aciertos = sum(1 for r in rend if r > 0)
        base_media, base_aciertos, base_casos = self._base()
        salida = {
            "clave": self.clave,
            "nombre": self.nombre,
            "fichas": list(self.fichas),
            "regla": self.regla,
            "casos": self.casos,
            "compras": sum(1 for o in self.operaciones if o.lado > 0),
            "ventas": sum(1 for o in self.operaciones if o.lado < 0),
            "nota": self.nota,
            "base_casos": base_casos,
            "base_media": _r(base_media),
            "base_aciertos": _r(base_aciertos),
            "por_lado": self._por_lado(),
        }
        if not rend:
            salida.update(veredicto="SIN CASOS", media=None, aciertos=None)
            return salida
        media = statistics.fmean(rend)
        desv = statistics.stdev(rend) if len(rend) > 1 else 0.0
        z = z_para(self.pruebas)
        margen = z * desv / math.sqrt(len(rend)) if len(rend) > 1 else math.inf
        bajo, alto = wilson(aciertos, len(rend), self.pruebas)
        salida.update(
            media=_r(media),
            media_bajo=_r(media - margen),
            media_alto=_r(media + margen),
            aciertos=_r(100.0 * aciertos / len(rend)),
            aciertos_bajo=_r(100.0 * bajo),
            aciertos_alto=_r(100.0 * alto),
            sesiones_promedio=_r(statistics.fmean(o.sesiones for o in self.operaciones)),
            suma=_r(sum(rend)),
            por_tramo=_por_tramo(self.operaciones),
            veredicto=_veredicto(len(rend), media - margen, media + margen, base_media),
            desde=self.operaciones[0].entrada_fecha.isoformat(),
            hasta=self.operaciones[-1].salida_fecha.isoformat(),
        )
        return salida


def _r(x: float | None, d: int = 2) -> float | None:
    return None if x is None else round(x, d)


def _pct(parte: int, total: int) -> float | None:
    return round(100.0 * parte / total, 1) if total else None


def _veredicto(casos: int, bajo: float, alto: float, base: float | None) -> str:
    if casos < CASOS_MINIMOS:
        return "MUESTRA INSUFICIENTE"
    if base is None:
        return "SIN BASE"
    if bajo > base:
        return "MEJOR QUE ENTRAR CUALQUIER DÍA"
    if alto < base:
        return "PEOR QUE ENTRAR CUALQUIER DÍA"
    return "NO SE DISTINGUE DEL AZAR"


def _por_tramo(operaciones: Sequence[Operacion]) -> list[dict]:
    salida = []
    for desde, hasta in TRAMOS:
        rend = [o.rendimiento for o in operaciones if desde <= o.entrada_fecha <= hasta]
        if rend:
            salida.append(
                {
                    "desde": desde.year,
                    "hasta": min(hasta.year, operaciones[-1].salida_fecha.year),
                    "casos": len(rend),
                    "media": _r(statistics.fmean(rend)),
                }
            )
    return salida


Senal = Callable[[int], tuple[int, Plan] | None]


def medir_senal(
    velas: Sequence[Vela],
    senal: Senal,
    armar: Callable[[int, int], Plan | None],
    lados: tuple[int, ...],
    costos: Costos,
    desde: date,
) -> tuple[list[Operacion], dict[int, list[Operacion]]]:
    """Las operaciones de una señal (una abierta a la vez) y las de su base, por lado.

    `senal(i)` decide con los datos hasta el día `i` y devuelve (lado, plan).
    `armar(i, lado)` es el mismo plan de salida sin la condición de entrada:
    con él se arma la base, entrando TODOS los días por cada lado.
    """
    operaciones: list[Operacion] = []
    libre_desde = 0
    for i in range(len(velas) - 1):
        if velas[i].fecha < desde or i < libre_desde:
            continue
        decision = senal(i)
        if decision is None:
            continue
        lado, plan = decision
        op = operar(velas, i + 1, lado, plan, costos)
        if op is None:
            continue
        operaciones.append(op)
        # Abrió en i+1 y duró `sesiones`: cerró en i+sesiones. Ese mismo día,
        # al cierre, ya se puede leer una señal nueva para el día siguiente.
        libre_desde = i + op.sesiones

    base: dict[int, list[Operacion]] = {lado: [] for lado in lados}
    for i in range(len(velas) - 1):
        if velas[i].fecha < desde:
            continue
        for lado in lados:
            plan = armar(i, lado)
            if plan is None:
                continue
            op = operar(velas, i + 1, lado, plan, costos)
            if op is not None:
                base[lado].append(op)
    return operaciones, base


# ---------------------------------------------------------- las estrategias
@dataclass
class Indicadores:
    cierres: list[float]
    ema20: list[float | None]
    ema50: list[float | None]
    ema190: list[float | None]
    rsi14: list[float | None]
    atr14: list[float | None]
    macd: list[float | None]
    macd_senal: list[float | None]
    techo20: list[float | None]
    piso20: list[float | None]


def calcular(velas: Sequence[Vela]) -> Indicadores:
    cierres = [v.cierre for v in velas]
    linea, senal, _ = ind.macd(cierres)
    return Indicadores(
        cierres,
        ind.ema(cierres, 20),
        ind.ema(cierres, 50),
        ind.ema(cierres, 190),
        ind.rsi(cierres, 14),
        ind.atr(velas, 14),
        linea,
        senal,
        ind.maximo_previo([v.maximo for v in velas], 20),
        ind.minimo_previo([v.minimo for v in velas], 20),
    )


def _plan_bajo_la_vela(
    velas: Sequence[Vela], x: Indicadores, i: int, lado: int, veces: float
) -> Plan | None:
    """Stop un poco más allá de la vela de la señal; objetivo a `veces` el riesgo."""
    atr = x.atr14[i]
    if atr is None or i + 1 >= len(velas):
        return None
    entrada = velas[i + 1].apertura
    stop = velas[i].minimo - 0.1 * atr if lado > 0 else velas[i].maximo + 0.1 * atr
    return Plan(stop, con_objetivo(entrada, stop, veces), 20)


def _plan_atr(
    velas: Sequence[Vela], x: Indicadores, i: int, lado: int, veces: float
) -> Plan | None:
    atr = x.atr14[i]
    if atr is None or i + 1 >= len(velas):
        return None
    entrada = velas[i + 1].apertura
    stop = entrada - lado * 1.5 * atr
    return Plan(stop, con_objetivo(entrada, stop, veces), 20)


def retroceso(
    velas: Sequence[Vela], x: Indicadores
) -> tuple[Senal, Callable[[int, int], Plan | None]]:
    """LiteFinance: tendencia ordenada (20 > 50 > 190) y retroceso que toca la media."""

    def senal(i: int):
        e20, e50, e190 = x.ema20[i], x.ema50[i], x.ema190[i]
        if None in (e20, e50, e190):
            return None
        v = velas[i]
        if e20 > e50 > e190 and v.cierre > e190 and v.minimo <= e20 and v.cierre > e20:  # type: ignore[operator]
            plan = _plan_bajo_la_vela(velas, x, i, 1, 2.0)
            return (1, plan) if plan else None
        if e20 < e50 < e190 and v.cierre < e190 and v.maximo >= e20 and v.cierre < e20:  # type: ignore[operator]
            plan = _plan_bajo_la_vela(velas, x, i, -1, 2.0)
            return (-1, plan) if plan else None
        return None

    return senal, lambda i, lado: _plan_bajo_la_vela(velas, x, i, lado, 2.0)


def ruptura(
    velas: Sequence[Vela], x: Indicadores, veces: float
) -> tuple[Senal, Callable[[int, int], Plan | None]]:
    """LiteFinance: cierre sobre el techo de 20 sesiones (o bajo el piso), del lado de la EMA 190."""

    def senal(i: int):
        techo, piso, e190, r = x.techo20[i], x.piso20[i], x.ema190[i], x.rsi14[i]
        if None in (techo, piso, e190, r):
            return None
        v = velas[i]
        bajo_c, alto_c = RSI_RUPTURA_COMPRA
        bajo_v, alto_v = RSI_RUPTURA_VENTA
        if v.cierre > techo and v.cierre > e190 and bajo_c < r < alto_c:  # type: ignore[operator]
            plan = _plan_bajo_la_vela(velas, x, i, 1, veces)
            return (1, plan) if plan else None
        if v.cierre < piso and v.cierre < e190 and bajo_v < r < alto_v:  # type: ignore[operator]
            plan = _plan_bajo_la_vela(velas, x, i, -1, veces)
            return (-1, plan) if plan else None
        return None

    return senal, lambda i, lado: _plan_bajo_la_vela(velas, x, i, lado, veces)


def cruce_macd(x: Indicadores, i: int) -> int:
    """+1 si hoy la línea del MACD cruzó hacia arriba su señal, −1 si hacia abajo, 0 si no."""
    if i < 1:
        return 0
    a, b, a0, b0 = x.macd[i], x.macd_senal[i], x.macd[i - 1], x.macd_senal[i - 1]
    if None in (a, b, a0, b0):
        return 0
    if a0 <= b0 and a > b:  # type: ignore[operator]
        return 1
    if a0 >= b0 and a < b:  # type: ignore[operator]
        return -1
    return 0


def rsi_macd(
    velas: Sequence[Vela], x: Indicadores
) -> tuple[Senal, Callable[[int, int], Plan | None]]:
    """FBS: RSI bajo 30 (o sobre 70) en alguna de las 3 últimas sesiones y el MACD cruza a favor."""

    def cruce(i: int) -> int:
        return cruce_macd(x, i)

    def senal(i: int):
        if i < 3:
            return None
        recientes = [x.rsi14[k] for k in range(i - 2, i + 1)]
        if any(r is None for r in recientes):
            return None
        c = cruce(i)
        if c > 0 and min(recientes) < RSI_SOBREVENTA:  # type: ignore[type-var]
            plan = _plan_atr(velas, x, i, 1, 2.0)
            return (1, plan) if plan else None
        if c < 0 and max(recientes) > RSI_SOBRECOMPRA:  # type: ignore[type-var]
            plan = _plan_atr(velas, x, i, -1, 2.0)
            return (-1, plan) if plan else None
        return None

    return senal, lambda i, lado: _plan_atr(velas, x, i, lado, 2.0)


# ------------------------------------------------- las de calendario y régimen
def cruce_medias(velas: Sequence[Vela], x: Indicadores, costos: Costos) -> dict:
    """LiteFinance: comprado mientras la EMA 50 esté sobre la EMA 190; fuera el resto."""
    inicio = next((i for i, v in enumerate(x.ema190) if v is not None), None)
    if inicio is None or len(velas) - inicio < 252:
        return {"clave": "cruce", "veredicto": "SIN CASOS", "casos": 0}
    capital, dentro, operaciones, techo, peor = 1.0, False, 0, 1.0, 0.0
    dias_dentro = 0
    for i in range(inicio, len(velas) - 1):
        quiere = x.ema50[i] > x.ema190[i]  # type: ignore[operator]
        hoy, manana = velas[i].cierre, velas[i + 1].cierre
        if quiere and not dentro:
            capital *= 1 - costos.diferencial_usd / hoy
            operaciones += 1
        dentro = quiere
        if dentro:
            capital *= manana / hoy
            capital *= (
                1
                - costos.swap_anual_pct / 100.0 / 365.0 * (velas[i + 1].fecha - velas[i].fecha).days
            )
            dias_dentro += 1
        techo = max(techo, capital)
        peor = min(peor, capital / techo - 1)
    anios = (velas[-1].fecha - velas[inicio].fecha).days / 365.25
    mantener = velas[-1].cierre / velas[inicio].cierre
    caida_mantener = min(ind.caida_desde_maximo([v.cierre for v in velas[inicio:]]))
    return {
        "clave": "cruce",
        "nombre": "Cruce de medias 50/190 (comprado solo con la de 50 arriba)",
        "fichas": ["E03"],
        "desde": velas[inicio].fecha.isoformat(),
        "hasta": velas[-1].fecha.isoformat(),
        "casos": operaciones,
        "rendimiento_anual": round((capital ** (1 / anios) - 1) * 100, 2),
        "rendimiento_anual_mantener": round((mantener ** (1 / anios) - 1) * 100, 2),
        "peor_caida": round(peor * 100, 1),
        "peor_caida_mantener": round(caida_mantener, 1),
        "tiempo_dentro": round(100.0 * dias_dentro / max(1, len(velas) - 1 - inicio), 1),
        "veredicto": "MUESTRA INSUFICIENTE" if operaciones < CASOS_MINIMOS else "VER CIFRAS",
    }


def _cierres_de_mes(velas: Sequence[Vela]) -> list[tuple[date, float]]:
    por_mes: dict[tuple[int, int], tuple[date, float]] = {}
    for v in velas:
        por_mes[(v.fecha.year, v.fecha.month)] = (v.fecha, v.cierre)
    return [por_mes[k] for k in sorted(por_mes)]


def comparar(nombre: str, muestra: Sequence[float], base: Sequence[float], pruebas: int) -> dict:
    """Media y aciertos de una muestra contra su base, con el margen corregido."""
    if not muestra:
        return {"nombre": nombre, "casos": 0, "veredicto": "SIN CASOS"}
    media = statistics.fmean(muestra)
    desv = statistics.stdev(muestra) if len(muestra) > 1 else 0.0
    margen = z_para(pruebas) * desv / math.sqrt(len(muestra)) if len(muestra) > 1 else math.inf
    base_media = statistics.fmean(base) if base else None
    positivos = sum(1 for m in muestra if m > 0)
    return {
        "nombre": nombre,
        "casos": len(muestra),
        "media": _r(media),
        "media_bajo": _r(media - margen),
        "media_alto": _r(media + margen),
        "positivos": _r(100.0 * positivos / len(muestra)),
        "base_media": _r(base_media),
        "base_positivos": _r(100.0 * sum(1 for b in base if b > 0) / len(base)) if base else None,
        "base_casos": len(base),
        "veredicto": _veredicto(len(muestra), media - margen, media + margen, base_media).replace(
            "ENTRAR CUALQUIER DÍA", "LO NORMAL"
        ),
    }


def meses(velas: Sequence[Vela], pruebas: int) -> list[dict]:
    """El rendimiento de cada mes del año contra el de un mes cualquiera (fichas A08, A09, E05)."""
    cierres = _cierres_de_mes(velas)
    rend = [
        (b[0].month, (b[1] / a[1] - 1) * 100) for a, b in zip(cierres, cierres[1:], strict=False)
    ]
    todos = [r for _, r in rend]
    nombres = [
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ]
    return [
        comparar(nombres[m - 1], [r for mm, r in rend if mm == m], todos, pruebas)
        for m in range(1, 13)
    ]


def enero_febrero(velas: Sequence[Vela], pruebas: int) -> dict:
    """FBS: comprar al empezar enero y vender al terminar febrero, cada año (ficha E05)."""
    cierres = _cierres_de_mes(velas)
    bimestres = [
        (c[0], (c2[1] / c[1] - 1) * 100) for c, c2 in zip(cierres, cierres[2:], strict=False)
    ]
    ene_feb = [r for f, r in bimestres if f.month == 12]
    salida = comparar("enero y febrero", ene_feb, [r for _, r in bimestres], pruebas)
    salida.update(clave="enero_febrero", fichas=["E05"])
    return salida


def tras_maximo(velas: Sequence[Vela], pruebas: int) -> dict:
    """Erb y Harvey: qué pasó después de cada mes con un máximo histórico nuevo (ficha A04)."""
    cierres = _cierres_de_mes(velas)
    indices = {f: i for i, (f, _) in enumerate(cierres)}
    techo = MAXIMO_1980
    meses_record = []
    for v in velas:
        if v.cierre > techo:
            techo = v.cierre
            ultimo_del_mes = next(
                f for f, _ in cierres if (f.year, f.month) == (v.fecha.year, v.fecha.month)
            )
            if not meses_record or meses_record[-1] != ultimo_del_mes:
                meses_record.append(ultimo_del_mes)
    horizontes = {"1 mes": 1, "3 meses": 3, "12 meses": 12}
    episodios = _episodios(meses_record)
    salida = {
        "clave": "tras_maximo",
        "fichas": ["A04"],
        "meses_con_record": len(meses_record),
        "episodios": episodios,
        "horizontes": [],
        "nota": (
            f"Los {len(meses_record)} meses con récord vienen en {episodios} rachas: los meses de "
            "una misma racha no son casos independientes, y las ventanas de 12 meses se "
            "traslapan. Por eso el veredicto se da por rachas, no por meses."
        ),
    }
    for nombre, n in horizontes.items():
        despues = [
            (cierres[indices[f] + n][1] / cierres[indices[f]][1] - 1) * 100
            for f in meses_record
            if indices[f] + n < len(cierres)
        ]
        base = [
            (cierres[i + n][1] / cierres[i][1] - 1) * 100
            for i in range(len(cierres) - n)
            if cierres[i][0].year >= 2008
        ]
        comparacion = comparar(nombre, despues, base, pruebas)
        if episodios < CASOS_MINIMOS and comparacion.get("casos"):
            comparacion["veredicto"] = "MUESTRA INSUFICIENTE"
        salida["horizontes"].append(comparacion)
    return salida


def _episodios(meses_record: Sequence[date]) -> int:
    """Rachas de récords separadas por más de 3 meses: son los casos independientes."""
    episodios, previo = 0, None
    for f in meses_record:
        if previo is None or (f.year - previo.year) * 12 + f.month - previo.month > 3:
            episodios += 1
        previo = f
    return episodios


def refugio(
    velas: Sequence[Vela], sp500: Sequence[tuple[date, float]], pruebas: int, umbral: float = -2.0
) -> dict:
    """Baur y Lucey: qué hizo el oro en los días de caída fuerte de la bolsa (A06, A07, A12)."""
    oro = {v.fecha: v.cierre for v in velas}
    fechas_oro = [v.fecha for v in velas]
    pos = {f: i for i, f in enumerate(fechas_oro)}
    sp = [(f, x) for f, x in sp500 if f in oro]
    dia_panico, quince_panico, dia_todos, quince_todos = [], [], [], []
    for (f0, s0), (f1, s1) in zip(sp, sp[1:], strict=False):
        i0, i1 = pos[f0], pos[f1]
        if i1 != i0 + 1:
            continue
        caida = (s1 / s0 - 1) * 100
        dia = (oro[f1] / oro[f0] - 1) * 100
        quince = (velas[i1 + 15].cierre / oro[f1] - 1) * 100 if i1 + 15 < len(velas) else None
        dia_todos.append(dia)
        if quince is not None:
            quince_todos.append(quince)
        if caida <= umbral:
            dia_panico.append(dia)
            if quince is not None:
                quince_panico.append(quince)
    return {
        "clave": "refugio_panico",
        "fichas": ["A06", "A07", "A12"],
        "umbral": umbral,
        "desde": sp[0][0].isoformat() if sp else None,
        "horizontes": [
            comparar("el mismo día", dia_panico, dia_todos, pruebas),
            comparar("los 15 días siguientes", quince_panico, quince_todos, pruebas),
        ],
    }


# ------------------------------------------------------------- todo junto
#: Cuántas comparaciones hace una medición completa: 4 señales, 12 meses,
#: enero-febrero, 3 horizontes tras el récord y 2 de los días de pánico.
PRUEBAS = 4 + 12 + 1 + 3 + 2


def medir_todo(
    velas: Sequence[Vela],
    sp500: Sequence[tuple[date, float]] | None = None,
    costos: Costos | None = None,
    desde_rango: date | None = RANGO_CONFIABLE_DESDE,
) -> dict:
    costos = costos or Costos()
    x = calcular(velas)
    desde = desde_rango or velas[0].fecha
    senales = []
    definiciones = (
        (
            "retroceso",
            "Retroceso a la media en tendencia (EMA 20/50/190)",
            ("E01",),
            "objetivo 2 veces el riesgo",
            retroceso(velas, x),
        ),
        (
            "ruptura_2r",
            "Ruptura del techo o del piso de 20 sesiones (objetivo 2R)",
            ("E02",),
            "EMA 190 y RSI 50-70 al comprar o 30-50 al vender; objetivo 2 veces el riesgo",
            ruptura(velas, x, 2.0),
        ),
        (
            "ruptura_3r",
            "Ruptura del techo o del piso de 20 sesiones (objetivo 3R)",
            ("E02",),
            "EMA 190 y RSI 50-70 al comprar o 30-50 al vender; objetivo 3 veces el riesgo",
            ruptura(velas, x, 3.0),
        ),
        (
            "rsi_macd",
            "RSI en sobreventa o sobrecompra y cruce del MACD",
            ("E04",),
            "stop 1,5 ATR; objetivo 2 veces el riesgo",
            rsi_macd(velas, x),
        ),
    )
    for clave, nombre, fichas, regla, (senal, armar) in definiciones:
        ops, base = medir_senal(velas, senal, armar, (1, -1), costos, desde)
        senales.append(Resultado(clave, nombre, fichas, regla, ops, base, PRUEBAS).resumen())
    return {
        "costos": {
            "diferencial_usd": costos.diferencial_usd,
            "swap_anual_pct": costos.swap_anual_pct,
        },
        "pruebas": PRUEBAS,
        "desde_senales": desde.isoformat(),
        "senales": senales,
        "cruce": cruce_medias(velas, x, costos),
        "enero_febrero": enero_febrero(velas, PRUEBAS),
        "meses": meses(velas, PRUEBAS),
        "tras_maximo": tras_maximo(velas, PRUEBAS),
        "refugio": refugio(velas, sp500 or [], PRUEBAS) if sp500 else None,
    }
