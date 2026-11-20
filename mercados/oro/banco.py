"""Banco de estrategias: más de 1.000 variantes de lo que usan los profesionales, medidas en el oro.

Lo pidió el auditor el 20-11-2026: «busques en internet al menos 1000
estrategias que realicen trader profesionales al día de hoy y de esas 1000
cuáles tienen una rentabilidad superior al 60 % y cómo la podríamos
implementar en pruebas y luego en al menos una cuenta de fondeo». Escogió
medirlas aquí, con la historia real del oro, en vez de copiar lo que cada
página dice que gana: esas cifras las pone quien vende el curso o la cuenta.

Cómo se mide, y por qué así:

1. **Cada familia sale de una fuente con nombre** (el estudio o el autor del
   método) y se prueba con una rejilla de parámetros. De ahí salen las más de
   1.000 variantes. Son familias, no 1.000 ideas distintas: así es como las
   prueban también los estudios (Sullivan, Timmermann y White, 1999).
2. **Se escoge con unos años y se comprueba con otros.** Prueba: 2009 a 2019.
   Comprobación: 2020 en adelante. Lo que solo funciona en los años con que
   se escogió es casualidad. Antes de 2009 Yahoo trae velas defectuosas.
3. **Con costos y sin mirar el futuro**: la señal sale con el cierre y se
   opera en la apertura siguiente (o con una orden stop puesta de antemano).
   Si en una sesión se tocan el stop y el objetivo, cuenta el stop.
4. **Contra la deriva.** El oro subió de unos 880 a más de 3.600 USD entre
   2009 y 2026: cualquier estrategia compradora «gana». La ventaja es lo que
   gana por encima de lo que da estar comprado (o vendido) esos mismos días.
5. **Con la corrección por probar tantas.** Con 1.000 variantes, unas 50
   salen «buenas» al 5 % por pura suerte. Se aplican Bonferroni (estricta) y
   la tasa de falsos descubrimientos de Benjamini y Hochberg (menos estricta).
6. **Contra datos al azar.** El mismo banco se corre sobre series armadas
   barajando las velas del oro: ahí no hay nada que encontrar, y lo que salga
   «bueno» dice cuánto sale bueno por suerte.
"""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date

from ..dominio import Vela
from ..medicion import CASOS_MINIMOS, z_para
from . import indicadores as ind
from .estrategias import Costos, cruce_macd
from .estrategias import calcular as indicadores_guias

#: Los años con que se escoge y los años con que se comprueba.
PRUEBA = (date(2009, 1, 1), date(2019, 12, 31))
COMPROBACION = (date(2020, 1, 1), date(2100, 1, 1))

#: El umbral del pedido: «una rentabilidad superior al 60 %».
UMBRAL = 60.0

#: La tasa de falsos descubrimientos que se acepta (Benjamini-Hochberg).
FDR = 0.10


# ---------------------------------------------------------------- el mercado
class Mercado:
    """Una serie de precios con sus indicadores, calculados una sola vez.

    El banco corre más de mil variantes sobre la misma serie: si cada una
    recalculara su media de 200, tardaría diez veces más.
    """

    def __init__(
        self, velas: Sequence[Vela], macro: dict[str, Sequence[tuple[date, float]]] | None = None
    ):
        self.velas = list(velas)
        self.n = len(self.velas)
        self.fechas = [v.fecha for v in self.velas]
        self.o = [v.apertura for v in self.velas]
        self.h = [v.maximo for v in self.velas]
        self.l = [v.minimo for v in self.velas]  # noqa: E741
        self.c = [v.cierre for v in self.velas]
        self.macro = dict(macro or {})
        self._memo: dict[tuple, object] = {}

    def _de(self, clave: tuple, calculo: Callable[[], object]):
        if clave not in self._memo:
            self._memo[clave] = calculo()
        return self._memo[clave]

    def indice(self, dia: date) -> int:
        """La primera sesión en o después de `dia`."""
        return next((i for i, f in enumerate(self.fechas) if f >= dia), self.n)

    def media(self, n: int, tipo: str = "simple") -> list[float | None]:
        if n == 1:
            return list(self.c)  # type: ignore[arg-type]
        funcion = ind.sma if tipo == "simple" else ind.ema
        return self._de(("media", n, tipo), lambda: funcion(self.c, n))  # type: ignore[return-value]

    def rsi(self, n: int) -> list[float | None]:
        return self._de(("rsi", n), lambda: ind.rsi(self.c, n))  # type: ignore[return-value]

    def atr(self, n: int = 14) -> list[float | None]:
        return self._de(("atr", n), lambda: ind.atr(self.velas, n))  # type: ignore[return-value]

    def macd(self, a: int, b: int, s: int):
        return self._de(("macd", a, b, s), lambda: ind.macd(self.c, a, b, s))

    def bollinger(self, n: int, k: float):
        return self._de(("bollinger", n, k), lambda: ind.bollinger(self.c, n, k))

    def techo(self, n: int) -> list[float | None]:
        return self._de(("techo", n), lambda: ind.maximo_previo(self.h, n))  # type: ignore[return-value]

    def piso(self, n: int) -> list[float | None]:
        return self._de(("piso", n), lambda: ind.minimo_previo(self.l, n))  # type: ignore[return-value]

    def estocastico(self, n: int, d: int):
        return self._de(("estocastico", n, d), lambda: ind.estocastico(self.velas, n, d))

    def dmi(self, n: int):
        return self._de(("dmi", n), lambda: ind.dmi(self.velas, n))

    def sar(self, paso: float, maximo: float):
        return self._de(("sar", paso, maximo), lambda: ind.sar(self.velas, paso, maximo))

    def rango_estrecho(self, n: int) -> list[bool]:
        return self._de(("nr", n), lambda: ind.rango_estrecho(self.velas, n))  # type: ignore[return-value]

    def guias(self):
        return self._de(("guias",), lambda: indicadores_guias(self.velas))

    def macro_alineada(self, clave: str) -> list[float | None]:
        """El último dato de la serie publicado ANTES de cada sesión (un día de rezago).

        FRED publica el dato de hoy mañana: usar el del mismo día sería mirar
        el futuro.
        """

        def calculo():
            puntos = sorted(self.macro.get(clave) or [])
            salida: list[float | None] = []
            k, ultimo = 0, None
            for f in self.fechas:
                while k < len(puntos) and puntos[k][0] < f:
                    ultimo = puntos[k][1]
                    k += 1
                salida.append(ultimo)
            return salida

        return self._de(("macro", clave), calculo)  # type: ignore[return-value]

    def deriva(self, i0: int, i1: int) -> float:
        """El cambio diario promedio del oro entre dos sesiones (% de cierre a cierre)."""
        cambios = [(self.c[j] / self.c[j - 1] - 1) * 100 for j in range(max(1, i0), i1 + 1)]
        return statistics.fmean(cambios) if cambios else 0.0


# ---------------------------------------------------------------- las reglas
@dataclass(frozen=True)
class Reglas:
    """Cómo opera una variante. Todo se decide con datos hasta el cierre del día `i`."""

    quiere: Callable[[int], int]
    sale: Callable[[int, int], bool]
    stop: Callable[[int, int, float], float | None] = lambda i, lado, entrada: None
    objetivo_r: float | None = None
    sesiones: int | None = None
    reversa: bool = False
    #: Órdenes stop para la sesión siguiente: [(lado, nivel), …]. Reemplaza a `quiere`.
    ordenes: Callable[[int], list[tuple[int, float]]] | None = None
    sale_en_apertura: bool = False
    #: Stop que se mueve: (día, lado, stop actual) → stop para ese día.
    stop_movil: Callable[[int, int, float | None], float | None] | None = None


@dataclass
class Op:
    i_entrada: int
    i_salida: int
    lado: int
    entrada: float
    salida: float
    stop: float | None
    motivo: str
    rendimiento: float  # % neto de costos


@dataclass
class Simulacion:
    ops: list[Op]
    diario: list[float]  # % del capital por sesión, a 1:1
    posicion: list[int]  # el lado vigente en cada sesión


def simular(m: Mercado, r: Reglas, costos: Costos, inicio: int) -> Simulacion:
    """Recorre las sesiones desde `inicio` con una posición a la vez."""
    n = m.n
    o, h, lo, c, f = m.o, m.h, m.l, m.c, m.fechas
    diario = [0.0] * n
    posicion = [0] * n
    ops: list[Op] = []
    lado = 0
    entrada = 0.0
    stop: float | None = None
    objetivo: float | None = None
    i_ent = -1
    pendientes: list[tuple[int, float | None]] = []
    i_senal = -1
    sale_manana = False
    spread = costos.diferencial_usd
    swap_dia = costos.swap_anual_pct / 365.0

    for j in range(max(1, inicio), n):
        hoy = 0.0
        vigente = lado

        def cerrar(precio: float, motivo: str) -> float:
            nonlocal lado, stop, objetivo
            base = entrada if i_ent == j else c[j - 1]
            aporte = lado * (precio / base - 1) * 100
            noches = (f[j] - f[i_ent]).days
            ops.append(
                Op(
                    i_ent,
                    j,
                    lado,
                    entrada,
                    precio,
                    stop,
                    motivo,
                    lado * (precio - entrada) / entrada * 100 - costos.de(lado, entrada, noches),
                )
            )
            lado, stop, objetivo = 0, None, None
            return aporte

        # El swap de las compras que pasaron la noche.
        if lado > 0 and i_ent < j:
            hoy -= swap_dia * (f[j] - f[j - 1]).days

        # 1) La salida que quedó pedida para la apertura.
        if lado and sale_manana:
            hoy += cerrar(o[j], "señal")
            sale_manana = False

        # 2) La entrada pedida: a la apertura o con una orden stop.
        if not lado and pendientes:
            elegida = None
            for lado_p, nivel in pendientes:
                if nivel is None:
                    elegida = (lado_p, o[j])
                    break
            if elegida is None:
                tocadas = []
                for lado_p, nivel in pendientes:
                    if lado_p > 0 and h[j] >= nivel:  # type: ignore[operator]
                        tocadas.append((abs(max(o[j], nivel) - o[j]), lado_p, max(o[j], nivel)))  # type: ignore[type-var]
                    elif lado_p < 0 and lo[j] <= nivel:  # type: ignore[operator]
                        tocadas.append((abs(o[j] - min(o[j], nivel)), lado_p, min(o[j], nivel)))  # type: ignore[type-var]
                if tocadas:
                    # Si se tocaron las dos órdenes el mismo día, con velas diarias no se
                    # sabe cuál fue primero. Se toma la que peor termina el día, igual que
                    # cuando se tocan el stop y el objetivo: en la realidad, esos días uno
                    # entra por un lado y el precio se devuelve hasta el otro. Escoger
                    # cualquiera de las dos le daba a una ruptura de Larry Williams 60 % al
                    # año en un paseo al azar (20-11-2026): una ganancia que no existe.
                    _, lado_p, precio = min(tocadas, key=lambda t: t[1] * (c[j] - t[2]))
                    elegida = (lado_p, precio)
            pendientes = []
            if elegida is not None:
                lado_p, precio = elegida
                s = r.stop(i_senal, lado_p, precio)
                if s is None or (lado_p > 0 and s < precio) or (lado_p < 0 and s > precio):
                    lado, entrada, stop, i_ent = lado_p, precio, s, j
                    objetivo = (
                        entrada + lado * r.objetivo_r * abs(entrada - s)
                        if (r.objetivo_r is not None and s is not None)
                        else None
                    )
                    hoy -= spread / entrada * 100

        # 3) Lo que pasa dentro de la sesión.
        if lado:
            if i_ent < j:
                if r.stop_movil is not None:
                    stop = r.stop_movil(j, lado, stop)
                if stop is not None and (
                    (lado > 0 and o[j] <= stop) or (lado < 0 and o[j] >= stop)
                ):
                    hoy += cerrar(o[j], "stop (hueco)")
                elif objetivo is not None and (
                    (lado > 0 and o[j] >= objetivo) or (lado < 0 and o[j] <= objetivo)
                ):
                    hoy += cerrar(o[j], "objetivo")
            if lado:
                toca_stop = stop is not None and (lo[j] <= stop if lado > 0 else h[j] >= stop)
                toca_obj = objetivo is not None and (
                    h[j] >= objetivo if lado > 0 else lo[j] <= objetivo
                )
                if toca_stop:
                    hoy += cerrar(stop, "stop")  # type: ignore[arg-type]
                elif toca_obj:
                    hoy += cerrar(objetivo, "objetivo")  # type: ignore[arg-type]
            if lado and r.sesiones is not None and j - i_ent + 1 >= r.sesiones:
                hoy += cerrar(c[j], "tiempo")
            if lado:
                base = entrada if i_ent == j else c[j - 1]
                hoy += lado * (c[j] / base - 1) * 100
        posicion[j] = (
            lado
            if (i_ent == j and lado)
            else (vigente or (ops[-1].lado if ops and ops[-1].i_entrada == j else 0))
        )

        # 4) Las señales al cierre, para la sesión siguiente.
        if j < n - 1:
            if lado:
                if r.sale_en_apertura or r.sale(j, lado):
                    sale_manana = True
                    if r.reversa and not r.sale_en_apertura:
                        s = r.quiere(j)
                        if s == -lado:
                            pendientes, i_senal = [(s, None)], j
            elif r.ordenes is not None:
                pendientes, i_senal = r.ordenes(j), j
            else:
                s = r.quiere(j)
                if s:
                    pendientes, i_senal = [(s, None)], j
        diario[j] = hoy
    return Simulacion(ops, diario, posicion)


# -------------------------------------------------------------- las métricas
def resumen(m: Mercado, sim: Simulacion, i0: int, i1: int) -> dict:
    """Las cifras de una variante entre dos sesiones (las operaciones cuentan por su entrada)."""
    if i1 < i0:
        # Sin sesiones en el periodo (por ejemplo, un CSV que empieza en 2020).
        return dict.fromkeys(("aciertos", "media", "factor"), None) | {
            "operaciones": 0,
            "anual": 0.0,
            "peor_caida": 0.0,
            "dentro": 0.0,
            "exceso_anual": 0.0,
            "t": 0.0,
        }
    ops = [x for x in sim.ops if i0 <= x.i_entrada <= i1]
    rend = [x.rendimiento for x in ops]
    serie = sim.diario[i0 : i1 + 1]
    pos = sim.posicion[i0 : i1 + 1]
    dias = len(serie)
    capital = pico = 1.0
    peor = 0.0
    for x in serie:
        capital *= 1 + x / 100
        if capital > pico:
            pico = capital
        elif pico > 0:
            peor = min(peor, capital / pico - 1)
    anios = max((m.fechas[i1] - m.fechas[i0]).days / 365.25, 1 / 365.25)
    anual = ((capital ** (1 / anios)) - 1) * 100 if capital > 0 else -100.0
    mu = m.deriva(i0, i1)
    exceso = [x - p * mu for x, p in zip(serie, pos, strict=True)]
    media_e = statistics.fmean(exceso) if exceso else 0.0
    desv = statistics.stdev(exceso) if dias > 1 else 0.0
    t = media_e / (desv / math.sqrt(dias)) if desv > 0 else 0.0
    ganadas = sum(1 for x in rend if x > 0)
    pierde = -sum(x for x in rend if x < 0)
    gana = sum(x for x in rend if x > 0)
    return {
        "operaciones": len(ops),
        "aciertos": round(100.0 * ganadas / len(ops), 1) if ops else None,
        "media": round(statistics.fmean(rend), 3) if rend else None,
        "factor": round(gana / pierde, 2) if pierde > 0 else None,
        "anual": round(anual, 2),
        "peor_caida": round(peor * 100, 1),
        "dentro": round(100.0 * sum(1 for p in pos if p) / dias, 1) if dias else 0.0,
        "exceso_anual": round(media_e * 252, 2),
        "t": round(t, 2),
    }


# ------------------------------------------------------------ las familias
@dataclass(frozen=True)
class Variante:
    id: str
    familia: str
    descripcion: str
    armar: Callable[[Mercado], Reglas]


@dataclass(frozen=True)
class Familia:
    clave: str
    nombre: str
    fuente: str
    idea: str
    fichas: tuple[str, ...] = ()
    variantes: Callable[[], list[Variante]] = field(default=lambda: [], compare=False)


LADOS = {"compras": "solo compra", "ambos": "compra y vende"}


def _lado(s: int, lados: str) -> int:
    return s if lados == "ambos" else max(s, 0)


def _stop_atr(
    m: Mercado, veces: float | None, n: int = 14
) -> Callable[[int, int, float], float | None]:
    if not veces:
        return lambda i, lado, entrada: None
    atr = m.atr(n)

    def stop(i: int, lado: int, entrada: float) -> float | None:
        a = atr[i] if 0 <= i < len(atr) else None
        return None if a is None else entrada - lado * veces * a

    return stop


def _texto_stop(veces: float | None, n: int = 14) -> str:
    return f"stop a {_n(veces)} ATR" + ("" if n == 14 else f" de {n}") if veces else "sin stop"


def _n(x: float | None) -> str:
    if x is None:
        return "—"
    return (f"{x:g}").replace(".", ",")


def _filtro_200(m: Mercado, activo: bool) -> Callable[[int, int], bool]:
    """¿Deja la media de 200 operar hacia ese lado? (compras sobre ella, ventas bajo ella)."""
    if not activo:
        return lambda i, lado: True
    media = m.media(200)

    def deja(i: int, lado: int) -> bool:
        x = media[i]
        return x is not None and ((lado > 0 and m.c[i] > x) or (lado < 0 and m.c[i] < x))

    return deja


# 1. Medias móviles ----------------------------------------------------------
def _medias(corta: int, larga: int, banda: float, tipo: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        rapida, lenta = m.media(corta, tipo), m.media(larga, tipo)

        def senal(i: int) -> int:
            a, b = rapida[i], lenta[i]
            if a is None or b is None:
                return 0
            if a > b * (1 + banda):
                return 1
            if a < b * (1 - banda):
                return -1
            return 0

        return Reglas(
            quiere=lambda i: _lado(senal(i), lados),
            sale=lambda i, lado: senal(i) == -lado,
            stop=_stop_atr(m, stop),
            reversa=lados == "ambos",
        )

    return armar


def variantes_medias() -> list[Variante]:
    salida = []
    for tipo in ("simple", "exponencial"):
        for corta in (1, 5, 10, 20, 50):
            for larga in (50, 100, 150, 200, 250):
                if corta >= larga:
                    continue
                for banda in (0.0, 0.01):
                    for lados in ("compras", "ambos"):
                        for stop in (None, 3.0):
                            nombre_corta = (
                                "el precio" if corta == 1 else f"la media {tipo} de {corta}"
                            )
                            salida.append(
                                Variante(
                                    f"MA-{tipo[0].upper()}-{corta}-{larga}-b{int(banda * 100)}-{lados}-s{_n(stop)}",
                                    "medias",
                                    f"{nombre_corta} contra la media {tipo} de {larga}, banda {int(banda * 100)} %, "
                                    f"{LADOS[lados]}, {_texto_stop(stop)}",
                                    _medias(corta, larga, banda, tipo, lados, stop),
                                )
                            )
    return salida


# 2. Momentum de serie de tiempo ----------------------------------------------
def _momentum(dias: int, cada: int, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        c = m.c

        def senal(i: int) -> int:
            if i < dias:
                return 0
            cambio = c[i] / c[i - dias] - 1
            return 1 if cambio > 0 else -1 if cambio < 0 else 0

        return Reglas(
            quiere=lambda i: _lado(senal(i), lados) if i % cada == 0 else 0,
            sale=lambda i, lado: i % cada == 0 and senal(i) != lado,
            stop=_stop_atr(m, stop),
            reversa=lados == "ambos",
        )

    return armar


def variantes_momentum() -> list[Variante]:
    salida = []
    for dias in (21, 63, 126, 189, 252):
        for cada in (1, 5, 21):
            for lados in ("compras", "ambos"):
                for stop in (None, 3.0):
                    salida.append(
                        Variante(
                            f"TSM-{dias}-c{cada}-{lados}-s{_n(stop)}",
                            "momentum",
                            f"rendimiento de las últimas {dias} sesiones, revisado cada {cada} sesión(es), "
                            f"{LADOS[lados]}, {_texto_stop(stop)}",
                            _momentum(dias, cada, lados, stop),
                        )
                    )
    return salida


# 3. Ruptura de canal (Donchian, las Tortugas) --------------------------------
def _canal(entrada_n: int, salida_n: int, tipo: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        techo, piso = m.techo(entrada_n), m.piso(entrada_n)
        techo_s, piso_s = m.techo(salida_n), m.piso(salida_n)
        h, lo, c = m.h, m.l, m.c

        def senal(i: int) -> int:
            if techo[i] is None or piso[i] is None:
                return 0
            if c[i] > techo[i]:  # type: ignore[operator]
                return 1
            if c[i] < piso[i]:  # type: ignore[operator]
                return -1
            return 0

        def sale(i: int, lado: int) -> bool:
            if lado > 0:
                return piso_s[i] is not None and c[i] < piso_s[i]  # type: ignore[operator]
            return techo_s[i] is not None and c[i] > techo_s[i]  # type: ignore[operator]

        def ordenes(i: int) -> list[tuple[int, float]]:
            if i + 1 < entrada_n:
                return []
            arriba = max(h[i - entrada_n + 1 : i + 1])
            abajo = min(lo[i - entrada_n + 1 : i + 1])
            salida: list[tuple[int, float]] = [(1, arriba)]
            if lados == "ambos":
                salida.append((-1, abajo))
            return salida

        return Reglas(
            quiere=lambda i: _lado(senal(i), lados),
            sale=sale,
            stop=_stop_atr(m, stop, 20),
            ordenes=ordenes if tipo == "intradia" else None,
        )

    return armar


def variantes_canal() -> list[Variante]:
    salida = []
    pares = (
        (10, 5),
        (20, 5),
        (20, 10),
        (55, 10),
        (55, 20),
        (100, 20),
        (100, 50),
        (150, 50),
        (200, 50),
    )
    for entrada_n, salida_n in pares:
        for tipo in ("cierre", "intradia"):
            for lados in ("compras", "ambos"):
                for stop in (None, 2.0):
                    como = (
                        "al cerrar fuera del canal"
                        if tipo == "cierre"
                        else "con orden stop en el borde"
                    )
                    salida.append(
                        Variante(
                            f"DON-{entrada_n}-{salida_n}-{tipo}-{lados}-s{_n(stop)}",
                            "canal",
                            f"entra al romper el canal de {entrada_n} sesiones ({como}), sale al romper el de "
                            f"{salida_n}, {LADOS[lados]}, {_texto_stop(stop, 20)}",
                            _canal(entrada_n, salida_n, tipo, lados, stop),
                        )
                    )
    return salida


# 4. RSI de 2 días (Connors) ---------------------------------------------------
def _connors(umbral: float, filtro: bool, salida: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        r2, m5, c = m.rsi(2), m.media(5), m.c
        deja = _filtro_200(m, filtro)

        def quiere(i: int) -> int:
            x = r2[i]
            if x is None:
                return 0
            if x < umbral and deja(i, 1):
                return 1
            if lados == "ambos" and x > 100 - umbral and deja(i, -1):
                return -1
            return 0

        def sale(i: int, lado: int) -> bool:
            x = r2[i]
            if salida == "media5":
                return m5[i] is not None and (c[i] > m5[i] if lado > 0 else c[i] < m5[i])  # type: ignore[operator]
            limite = 50.0 if salida == "rsi50" else 70.0
            return x is not None and (x > limite if lado > 0 else x < 100 - limite)

        return Reglas(quiere=quiere, sale=sale, stop=_stop_atr(m, stop))

    return armar


def variantes_connors() -> list[Variante]:
    textos = {
        "media5": "cierre del otro lado de la media de 5",
        "rsi50": "RSI(2) cruza 50",
        "rsi70": "RSI(2) llega a 70 (o 30)",
    }
    salida = []
    for umbral in (2.0, 5.0, 10.0, 15.0, 20.0):
        for filtro in (True, False):
            for como in ("media5", "rsi50", "rsi70"):
                for stop in (None, 2.0, 3.0):
                    for lados in ("compras", "ambos"):
                        salida.append(
                            Variante(
                                f"RSI2-{_n(umbral)}-{'f200' if filtro else 'sinf'}-{como}-{lados}-s{_n(stop)}",
                                "connors",
                                f"RSI de 2 bajo {_n(umbral)} (o sobre {_n(100 - umbral)}), "
                                f"{'a favor de la media de 200' if filtro else 'sin filtro'}, sale con {textos[como]}, "
                                f"{LADOS[lados]}, {_texto_stop(stop)}",
                                _connors(umbral, filtro, como, lados, stop),
                            )
                        )
    return salida


# 5. Bandas de Bollinger -------------------------------------------------------
def _bollinger(n: int, k: float, modo: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        media, arriba, abajo = m.bollinger(n, k)
        c = m.c

        def senal(i: int) -> int:
            if arriba[i] is None:
                return 0
            fuera = 1 if c[i] > arriba[i] else -1 if c[i] < abajo[i] else 0
            return fuera if modo == "ruptura" else -fuera

        def sale(i: int, lado: int) -> bool:
            if media[i] is None:
                return False
            if modo == "ruptura":
                return c[i] < media[i] if lado > 0 else c[i] > media[i]
            return c[i] >= media[i] if lado > 0 else c[i] <= media[i]

        return Reglas(quiere=lambda i: _lado(senal(i), lados), sale=sale, stop=_stop_atr(m, stop))

    return armar


def variantes_bollinger() -> list[Variante]:
    salida = []
    for n in (10, 20, 50):
        for k in (1.5, 2.0, 2.5):
            for modo in ("reversion", "ruptura"):
                for lados in ("compras", "ambos"):
                    for stop in (None, 2.0):
                        idea = (
                            "entra al cerrar fuera de la banda, a favor (ruptura)"
                            if modo == "ruptura"
                            else "entra al cerrar fuera de la banda, en contra (vuelta a la media)"
                        )
                        salida.append(
                            Variante(
                                f"BB-{n}-{_n(k)}-{modo}-{lados}-s{_n(stop)}",
                                "bollinger",
                                f"bandas de {n} sesiones y {_n(k)} desviaciones: {idea}, sale en la media, "
                                f"{LADOS[lados]}, {_texto_stop(stop)}",
                                _bollinger(n, k, modo, lados, stop),
                            )
                        )
    return salida


# 6. RSI de 14 (Wilder) --------------------------------------------------------
def _rsi14(bajo: float, alto: float, salida: str, filtro: bool, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        r = m.rsi(14)
        deja = _filtro_200(m, filtro)

        def quiere(i: int) -> int:
            if i < 1 or r[i] is None or r[i - 1] is None:
                return 0
            if r[i - 1] < bajo <= r[i] and deja(i, 1):  # type: ignore[operator]
                return 1
            if lados == "ambos" and r[i - 1] > alto >= r[i] and deja(i, -1):  # type: ignore[operator]
                return -1
            return 0

        def sale(i: int, lado: int) -> bool:
            x = r[i]
            if x is None:
                return False
            limite = (50.0, 50.0) if salida == "50" else (alto, bajo)
            return x >= limite[0] if lado > 0 else x <= limite[1]

        return Reglas(quiere=quiere, sale=sale, stop=_stop_atr(m, stop))

    return armar


def variantes_rsi14() -> list[Variante]:
    salida = []
    for bajo, alto in ((20.0, 80.0), (25.0, 75.0), (30.0, 70.0)):
        for como in ("50", "opuesto"):
            for filtro in (False, True):
                for lados in ("compras", "ambos"):
                    for stop in (None, 2.0):
                        salida.append(
                            Variante(
                                f"RSI14-{_n(bajo)}-{_n(alto)}-{como}-{'f200' if filtro else 'sinf'}-{lados}-s{_n(stop)}",
                                "rsi14",
                                f"RSI de 14 vuelve a subir de {_n(bajo)} (o a bajar de {_n(alto)}), sale en "
                                f"{'50' if como == '50' else 'el nivel contrario'}, "
                                f"{'a favor de la media de 200' if filtro else 'sin filtro'}, {LADOS[lados]}, "
                                f"{_texto_stop(stop)}",
                                _rsi14(bajo, alto, como, filtro, lados, stop),
                            )
                        )
    return salida


# 7. MACD (Appel) --------------------------------------------------------------
def _macd(a: int, b: int, s: int, modo: str, filtro: bool, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        linea, senal_m, _ = m.macd(a, b, s)
        deja = _filtro_200(m, filtro)

        def cruce(i: int) -> int:
            if i < 1:
                return 0
            x, y = linea[i], linea[i - 1]
            ref, ref0 = (senal_m[i], senal_m[i - 1]) if modo == "senal" else (0.0, 0.0)
            if None in (x, y, ref, ref0):
                return 0
            if y <= ref0 and x > ref:  # type: ignore[operator]
                return 1
            if y >= ref0 and x < ref:  # type: ignore[operator]
                return -1
            return 0

        def quiere(i: int) -> int:
            k = _lado(cruce(i), lados)
            return k if k and deja(i, k) else 0

        return Reglas(
            quiere=quiere,
            sale=lambda i, lado: cruce(i) == -lado,
            stop=_stop_atr(m, stop),
            reversa=lados == "ambos",
        )

    return armar


def variantes_macd() -> list[Variante]:
    salida = []
    for a, b, s in ((12, 26, 9), (8, 17, 9), (5, 35, 5), (19, 39, 9)):
        for modo in ("senal", "cero"):
            for filtro in (False, True):
                for lados in ("compras", "ambos"):
                    for stop in (None, 3.0):
                        salida.append(
                            Variante(
                                f"MACD-{a}-{b}-{s}-{modo}-{'f200' if filtro else 'sinf'}-{lados}-s{_n(stop)}",
                                "macd",
                                f"MACD {a}-{b}-{s}: cruce {'de su señal' if modo == 'senal' else 'del cero'}, "
                                f"{'a favor de la media de 200' if filtro else 'sin filtro'}, {LADOS[lados]}, "
                                f"{_texto_stop(stop)}",
                                _macd(a, b, s, modo, filtro, lados, stop),
                            )
                        )
    return salida


# 8. Estocástico (Lane) --------------------------------------------------------
def _estocastico(
    n: int, d: int, bajo: float, alto: float, filtro: bool, lados: str, stop: float | None
):
    def armar(m: Mercado) -> Reglas:
        k, dd = m.estocastico(n, d)
        deja = _filtro_200(m, filtro)

        def quiere(i: int) -> int:
            if i < 1 or None in (k[i], dd[i], k[i - 1], dd[i - 1]):
                return 0
            sube = k[i - 1] <= dd[i - 1] and k[i] > dd[i]
            baja = k[i - 1] >= dd[i - 1] and k[i] < dd[i]
            if sube and k[i] < bajo and deja(i, 1):
                return 1
            if lados == "ambos" and baja and k[i] > alto and deja(i, -1):
                return -1
            return 0

        def sale(i: int, lado: int) -> bool:
            x = k[i]
            return x is not None and (x > alto if lado > 0 else x < bajo)

        return Reglas(quiere=quiere, sale=sale, stop=_stop_atr(m, stop))

    return armar


def variantes_estocastico() -> list[Variante]:
    salida = []
    for n, d in ((14, 3), (5, 3), (21, 5)):
        for bajo, alto in ((20.0, 80.0), (30.0, 70.0)):
            for filtro in (False, True):
                for lados in ("compras", "ambos"):
                    for stop in (None, 2.0):
                        salida.append(
                            Variante(
                                f"STO-{n}-{d}-{_n(bajo)}-{_n(alto)}-{'f200' if filtro else 'sinf'}-{lados}-s{_n(stop)}",
                                "estocastico",
                                f"estocástico {n}-{d}: %K cruza su media bajo {_n(bajo)} (o sobre {_n(alto)}), "
                                f"sale en el nivel contrario, {'a favor de la media de 200' if filtro else 'sin filtro'}, "
                                f"{LADOS[lados]}, {_texto_stop(stop)}",
                                _estocastico(n, d, bajo, alto, filtro, lados, stop),
                            )
                        )
    return salida


# 9. Canal de Keltner ----------------------------------------------------------
def _keltner(n: int, k: float, modo: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        media, atr, c = m.media(n, "exponencial"), m.atr(10), m.c

        def bandas(i: int) -> tuple[float, float] | None:
            if media[i] is None or atr[i] is None:
                return None
            return media[i] + k * atr[i], media[i] - k * atr[i]  # type: ignore[operator]

        def senal(i: int) -> int:
            b = bandas(i)
            if b is None:
                return 0
            fuera = 1 if c[i] > b[0] else -1 if c[i] < b[1] else 0
            return fuera if modo == "ruptura" else -fuera

        def sale(i: int, lado: int) -> bool:
            if media[i] is None:
                return False
            if modo == "ruptura":
                return c[i] < media[i] if lado > 0 else c[i] > media[i]  # type: ignore[operator]
            return c[i] >= media[i] if lado > 0 else c[i] <= media[i]  # type: ignore[operator]

        return Reglas(quiere=lambda i: _lado(senal(i), lados), sale=sale, stop=_stop_atr(m, stop))

    return armar


def variantes_keltner() -> list[Variante]:
    salida = []
    for n in (20, 50):
        for k in (1.5, 2.0, 2.5):
            for modo in ("ruptura", "reversion"):
                for lados in ("compras", "ambos"):
                    for stop in (None, 2.0):
                        salida.append(
                            Variante(
                                f"KC-{n}-{_n(k)}-{modo}-{lados}-s{_n(stop)}",
                                "keltner",
                                f"canal de Keltner (media de {n} ± {_n(k)} ATR de 10): "
                                f"{'ruptura a favor' if modo == 'ruptura' else 'vuelta a la media'}, sale en la media, "
                                f"{LADOS[lados]}, {_texto_stop(stop)}",
                                _keltner(n, k, modo, lados, stop),
                            )
                        )
    return salida


# 10. Parabólico SAR (Wilder) --------------------------------------------------
def _sar(paso: float, maximo: float, filtro: bool, lados: str):
    def armar(m: Mercado) -> Reglas:
        valor, regimen = m.sar(paso, maximo)
        deja = _filtro_200(m, filtro)

        def quiere(i: int) -> int:
            g = regimen[i]
            if not g:
                return 0
            k = _lado(g, lados)
            return k if k and deja(i, k) else 0

        def movil(j: int, lado: int, actual: float | None) -> float | None:
            # El SAR que rige hoy salió del cierre de ayer: se usa si va a favor de la posición.
            v, g = valor[j], regimen[j - 1] if j >= 1 else 0
            if v is None or g != lado:
                return actual
            if actual is None:
                return v
            return max(actual, v) if lado > 0 else min(actual, v)

        return Reglas(
            quiere=quiere,
            sale=lambda i, lado: regimen[i] == -lado,
            stop=lambda i, lado, entrada: (
                valor[i + 1] if i + 1 < len(valor) and regimen[i] == lado else None
            ),
            stop_movil=movil,
            reversa=lados == "ambos",
        )

    return armar


def variantes_sar() -> list[Variante]:
    salida = []
    for paso, maximo in ((0.01, 0.1), (0.02, 0.2), (0.03, 0.3), (0.02, 0.1)):
        for filtro in (False, True):
            for lados in ("compras", "ambos"):
                salida.append(
                    Variante(
                        f"SAR-{_n(paso)}-{_n(maximo)}-{'f200' if filtro else 'sinf'}-{lados}",
                        "sar",
                        f"parabólico SAR (paso {_n(paso)}, máximo {_n(maximo)}) como stop que se mueve, "
                        f"{'a favor de la media de 200' if filtro else 'sin filtro'}, {LADOS[lados]}",
                        _sar(paso, maximo, filtro, lados),
                    )
                )
    return salida


# 11. ADX y DMI (Wilder) -------------------------------------------------------
def _adx(n: int, umbral: float, salida: str, lados: str, stop: float | None):
    def armar(m: Mercado) -> Reglas:
        adx, mas, menos = m.dmi(n)

        def quiere(i: int) -> int:
            if None in (adx[i], mas[i], menos[i]) or adx[i] <= umbral:  # type: ignore[operator]
                return 0
            return _lado(1 if mas[i] > menos[i] else -1, lados)  # type: ignore[operator]

        def sale(i: int, lado: int) -> bool:
            if None in (adx[i], mas[i], menos[i]):
                return False
            cruzo = mas[i] < menos[i] if lado > 0 else mas[i] > menos[i]  # type: ignore[operator]
            return cruzo or (salida == "adx" and adx[i] < umbral)  # type: ignore[operator]

        return Reglas(quiere=quiere, sale=sale, stop=_stop_atr(m, stop), reversa=lados == "ambos")

    return armar


def variantes_adx() -> list[Variante]:
    salida = []
    for n in (14, 20):
        for umbral in (15.0, 20.0, 25.0, 30.0):
            for como in ("cruce", "adx"):
                for lados in ("compras", "ambos"):
                    for stop in (None, 3.0):
                        salida.append(
                            Variante(
                                f"ADX-{n}-{_n(umbral)}-{como}-{lados}-s{_n(stop)}",
                                "adx",
                                f"ADX de {n} sobre {_n(umbral)} y a favor del DI más fuerte, sale al cruzarse los DI"
                                f"{' o al caer el ADX' if como == 'adx' else ''}, {LADOS[lados]}, {_texto_stop(stop)}",
                                _adx(n, umbral, como, lados, stop),
                            )
                        )
    return salida


# 12. Rango estrecho (Crabel) --------------------------------------------------
def _rango_estrecho(n: int, salida: str, lados: str):
    def armar(m: Mercado) -> Reglas:
        nr = m.rango_estrecho(n)
        deja = _filtro_200(m, lados == "tendencia")

        def ordenes(i: int) -> list[tuple[int, float]]:
            if not nr[i]:
                return []
            return [(lado, m.h[i] if lado > 0 else m.l[i]) for lado in (1, -1) if deja(i, lado)]

        return Reglas(
            quiere=lambda i: 0,
            sale=lambda i, lado: False,
            stop=lambda i, lado, entrada: m.l[i] if lado > 0 else m.h[i],
            objetivo_r=2.0 if salida == "objetivo" else None,
            sesiones={"dia": 1, "3": 3, "5": 5, "objetivo": 10}[salida],
            ordenes=ordenes,
        )

    return armar


def variantes_rango_estrecho() -> list[Variante]:
    textos = {
        "dia": "sale al cierre del mismo día",
        "3": "sale a las 3 sesiones",
        "5": "sale a las 5 sesiones",
        "objetivo": "objetivo a 2 veces el riesgo (tope 10 sesiones)",
    }
    salida = []
    for n in (4, 7):
        for como in ("dia", "3", "5", "objetivo"):
            for lados in ("ambos", "tendencia"):
                salida.append(
                    Variante(
                        f"NR{n}-{como}-{lados}",
                        "rango_estrecho",
                        f"tras la sesión más angosta de {n}, orden stop en su máximo y su mínimo; stop al otro lado; "
                        f"{textos[como]}; {'los dos lados' if lados == 'ambos' else 'solo a favor de la media de 200'}",
                        _rango_estrecho(n, como, lados),
                    )
                )
    return salida


# 13. Ruptura de volatilidad (Larry Williams) ---------------------------------
def _williams(k: float, salida: str, stop: str, lados: str):
    def armar(m: Mercado) -> Reglas:
        o, h, lo, atr = m.o, m.h, m.l, m.atr(14)

        def ordenes(i: int) -> list[tuple[int, float]]:
            if i + 1 >= m.n:
                return []
            # La orden se pone con la apertura de mañana ya conocida, antes del disparo.
            rango = h[i] - lo[i]
            salida_: list[tuple[int, float]] = [(1, o[i + 1] + k * rango)]
            if lados == "ambos":
                salida_.append((-1, o[i + 1] - k * rango))
            return salida_

        def stop_de(i: int, lado: int, entrada: float) -> float | None:
            if stop == "apertura":
                return o[i + 1] if i + 1 < m.n else None
            a = atr[i]
            return None if a is None else entrada - lado * a

        return Reglas(
            quiere=lambda i: 0,
            sale=lambda i, lado: False,
            stop=stop_de,
            sesiones={"cierre": 1, "apertura": None, "3": 3}[salida],
            ordenes=ordenes,
            sale_en_apertura=salida == "apertura",
        )

    return armar


def variantes_williams() -> list[Variante]:
    textos = {
        "cierre": "sale al cierre del mismo día",
        "apertura": "sale en la apertura siguiente",
        "3": "sale a las 3 sesiones",
    }
    salida = []
    for k in (0.25, 0.5, 0.75, 1.0):
        for como in ("cierre", "apertura", "3"):
            for stop in ("apertura", "atr"):
                for lados in ("ambos", "compras"):
                    salida.append(
                        Variante(
                            f"LW-{_n(k)}-{como}-{stop}-{lados}",
                            "williams",
                            f"orden stop a la apertura ± {_n(k)} veces el rango de ayer, {textos[como]}, stop "
                            f"{'en la apertura' if stop == 'apertura' else 'a 1 ATR'}, {LADOS[lados]}",
                            _williams(k, como, stop, lados),
                        )
                    )
    return salida


# 14. Estacionalidad -----------------------------------------------------------
def _estacional(meses: frozenset[int]):
    def armar(m: Mercado) -> Reglas:
        f = m.fechas

        def dentro(i: int) -> bool:
            return i < m.n and f[i].month in meses

        return Reglas(
            # El calendario de mañana se conoce hoy: no es mirar el futuro.
            quiere=lambda i: 1 if dentro(i + 1) else 0,
            sale=lambda i, lado: not dentro(i + 1),
        )

    return armar


MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")  # fmt: skip


def variantes_estacional() -> list[Variante]:
    salida = [
        Variante(
            f"MES-{k:02d}",
            "estacional",
            f"comprado solo en {MESES[k - 1]}",
            _estacional(frozenset({k})),
        )
        for k in range(1, 13)
    ]
    for clave, meses, texto in (
        ("NOV-FEB", {11, 12, 1, 2}, "de noviembre a febrero («efecto invierno»)"),
        ("ENE-FEB", {1, 2}, "en enero y febrero (guía de FBS)"),
        ("SEP-NOV", {9, 10, 11}, "de septiembre a noviembre («efecto otoño»)"),
    ):
        salida.append(
            Variante(
                f"MES-{clave}", "estacional", f"comprado {texto}", _estacional(frozenset(meses))
            )
        )
    return salida


# 15. Tasas reales y dólar ------------------------------------------------------
def _macro(clave: str, semanas: int, lados: str):
    def armar(m: Mercado) -> Reglas:
        series = {"tasa_real": m.macro_alineada("tasa_real"), "dolar": m.macro_alineada("dolar")}
        paso = 5 * semanas

        def direccion(nombre: str, i: int) -> int:
            s = series[nombre]
            if i < paso or s[i] is None or s[i - paso] is None:
                return 0
            cambio = s[i] - s[i - paso]  # type: ignore[operator]
            return 1 if cambio < 0 else -1 if cambio > 0 else 0  # bajan: a favor del oro

        def senal(i: int) -> int:
            if clave == "ambas":
                a, b = direccion("tasa_real", i), direccion("dolar", i)
                return a if a == b else 0
            return direccion(clave, i)

        return Reglas(
            quiere=lambda i: _lado(senal(i), lados) if i % 5 == 0 else 0,
            sale=lambda i, lado: i % 5 == 0 and senal(i) != lado,
            reversa=lados == "ambos",
        )

    return armar


def variantes_macro() -> list[Variante]:
    textos = {
        "tasa_real": "la tasa real a 10 años",
        "dolar": "el índice dólar",
        "ambas": "la tasa real y el dólar a la vez",
    }
    salida = []
    for clave in ("tasa_real", "dolar", "ambas"):
        for semanas in (4, 8, 13, 26):
            for lados in ("compras", "ambos"):
                salida.append(
                    Variante(
                        f"MAC-{clave}-{semanas}-{lados}",
                        "macro",
                        f"comprado si {textos[clave]} bajó en las últimas {semanas} semanas"
                        f"{' y vendido si subió' if lados == 'ambos' else ''} (revisado cada semana)",
                        _macro(clave, semanas, lados),
                    )
                )
    return salida


# 16. Las reglas de las guías del pedido ---------------------------------------
def _guia(regla: str, ventana: int, objetivo: float, sesiones: int, stop_atr: float):
    def armar(m: Mercado) -> Reglas:
        x = m.guias()
        techo, piso, c, lo, h = m.techo(ventana), m.piso(ventana), m.c, m.l, m.h

        def quiere(i: int) -> int:
            e20, e50, e190, r = x.ema20[i], x.ema50[i], x.ema190[i], x.rsi14[i]
            if regla == "retroceso":
                if None in (e20, e50, e190):
                    return 0
                if e20 > e50 > e190 and c[i] > e190 and lo[i] <= e20 and c[i] > e20:  # type: ignore[operator]
                    return 1
                if e20 < e50 < e190 and c[i] < e190 and h[i] >= e20 and c[i] < e20:  # type: ignore[operator]
                    return -1
                return 0
            if regla == "ruptura":
                if None in (techo[i], piso[i], e190, r):
                    return 0
                if c[i] > techo[i] and c[i] > e190 and 50 < r < 70:  # type: ignore[operator]
                    return 1
                if c[i] < piso[i] and c[i] < e190 and 30 < r < 50:  # type: ignore[operator]
                    return -1
                return 0
            if i < 3:
                return 0
            recientes = [x.rsi14[k] for k in range(i - 2, i + 1)]
            if any(k is None for k in recientes):
                return 0
            cruce = cruce_macd(x, i)
            if cruce > 0 and min(recientes) < 30:  # type: ignore[type-var]
                return 1
            if cruce < 0 and max(recientes) > 70:  # type: ignore[type-var]
                return -1
            return 0

        def stop(i: int, lado: int, entrada: float) -> float | None:
            a = x.atr14[i]
            if a is None:
                return None
            if regla == "rsi_macd":
                return entrada - lado * stop_atr * a
            return lo[i] - 0.1 * a if lado > 0 else h[i] + 0.1 * a

        return Reglas(
            quiere=quiere,
            sale=lambda i, lado: False,
            stop=stop,
            objetivo_r=objetivo,
            sesiones=sesiones,
        )

    return armar


def variantes_guias() -> list[Variante]:
    salida = []
    for objetivo in (1.0, 2.0, 3.0):
        for sesiones in (10, 20):
            salida.append(
                Variante(
                    f"GUIA-retroceso-{_n(objetivo)}R-{sesiones}",
                    "guias",
                    f"retroceso a la media de 20 en tendencia (LiteFinance), objetivo a {_n(objetivo)} veces el "
                    f"riesgo, tope de {sesiones} sesiones",
                    _guia("retroceso", 20, objetivo, sesiones, 1.5),
                )
            )
    for ventana in (20, 55):
        for objetivo in (2.0, 3.0):
            salida.append(
                Variante(
                    f"GUIA-ruptura-{ventana}-{_n(objetivo)}R",
                    "guias",
                    f"ruptura del techo o del piso de {ventana} sesiones con RSI (LiteFinance), objetivo a "
                    f"{_n(objetivo)} veces el riesgo, tope de 20 sesiones",
                    _guia("ruptura", ventana, objetivo, 20, 1.5),
                )
            )
    for stop_atr in (1.0, 1.5, 2.0):
        salida.append(
            Variante(
                f"GUIA-rsi_macd-s{_n(stop_atr)}",
                "guias",
                f"RSI en sobreventa o sobrecompra y cruce del MACD (FBS), stop a {_n(stop_atr)} ATR, objetivo a 2 "
                "veces el riesgo, tope de 20 sesiones",
                _guia("rsi_macd", 20, 2.0, 20, stop_atr),
            )
        )
    return salida


FAMILIAS: tuple[Familia, ...] = (
    Familia(
        "medias",
        "Cruce de medias móviles",
        "Brock, Lakonishok y LeBaron (1992), Journal of Finance 47(5); Faber (2007), media de 10 meses",
        "Estar comprado mientras la media corta (o el precio) va por encima de la larga.",
        ("E03",),
        variantes_medias,
    ),
    Familia(
        "momentum",
        "Momentum de serie de tiempo",
        "Moskowitz, Ooi y Pedersen (2012), Journal of Financial Economics 104(2); Hurst, Ooi y Pedersen (2017)",
        "Ir del lado hacia el que se movió el precio en los últimos meses.",
        (),
        variantes_momentum,
    ),
    Familia(
        "canal",
        "Ruptura de canal (Donchian y las Tortugas)",
        "Reglas de las Tortugas de Richard Dennis (1983); ruptura de rango de Brock, Lakonishok y LeBaron (1992)",
        "Entrar cuando el precio rompe el máximo (o el mínimo) de las últimas N sesiones.",
        ("E02",),
        variantes_canal,
    ),
    Familia(
        "connors",
        "RSI de 2 días (Connors)",
        "Connors y Alvarez (2008), Short Term Trading Strategies That Work; StockCharts ChartSchool",
        "Comprar las caídas cortas dentro de la tendencia y salir en cuanto rebotan.",
        (),
        variantes_connors,
    ),
    Familia(
        "bollinger",
        "Bandas de Bollinger",
        "John Bollinger (2001), Bollinger on Bollinger Bands",
        "Operar cuando el precio cierra fuera de la banda: a favor (ruptura) o en contra (vuelta a la media).",
        (),
        variantes_bollinger,
    ),
    Familia(
        "rsi14",
        "RSI de 14 días (Wilder)",
        "J. Welles Wilder (1978), New Concepts in Technical Trading Systems",
        "Comprar cuando el RSI sale de la sobreventa y vender cuando sale de la sobrecompra.",
        (),
        variantes_rsi14,
    ),
    Familia(
        "macd",
        "MACD",
        "Gerald Appel (finales de los años 70)",
        "Seguir los cruces del MACD con su señal o con el cero.",
        ("E04",),
        variantes_macd,
    ),
    Familia(
        "estocastico",
        "Estocástico (Lane)",
        "George Lane (años 50)",
        "Entrar cuando el %K cruza su media en la zona extrema.",
        (),
        variantes_estocastico,
    ),
    Familia(
        "keltner",
        "Canal de Keltner",
        "Chester Keltner (1960); versión con ATR de Linda Raschke",
        "Bandas a una distancia de ATR de una media: ruptura o vuelta a la media.",
        (),
        variantes_keltner,
    ),
    Familia(
        "sar",
        "Parabólico SAR (Wilder)",
        "J. Welles Wilder (1978), New Concepts in Technical Trading Systems",
        "Un stop que se acerca al precio cada día; cuando lo tocan, se voltea la posición.",
        (),
        variantes_sar,
    ),
    Familia(
        "adx",
        "ADX y DMI (Wilder)",
        "J. Welles Wilder (1978), New Concepts in Technical Trading Systems",
        "Operar solo cuando hay tendencia (ADX alto) y del lado del DI más fuerte.",
        (),
        variantes_adx,
    ),
    Familia(
        "rango_estrecho",
        "Rango estrecho NR4 y NR7 (Crabel)",
        "Toby Crabel (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout",
        "Tras la sesión más angosta de varias, entrar en la ruptura de su máximo o su mínimo.",
        (),
        variantes_rango_estrecho,
    ),
    Familia(
        "williams",
        "Ruptura de volatilidad (Larry Williams)",
        "Larry Williams (desde 1982)",
        "Entrar si el precio se aleja de la apertura una fracción del rango de ayer.",
        (),
        variantes_williams,
    ),
    Familia(
        "estacional",
        "Estacionalidad del oro",
        "Baur (2013); el «efecto invierno»; guía de FBS",
        "Estar comprado solo en ciertos meses del año.",
        ("A08", "A09", "E05"),
        variantes_estacional,
    ),
    Familia(
        "macro",
        "Tasas reales y dólar",
        "Consejo Mundial del Oro; guías del pedido",
        "Estar comprado cuando bajan la tasa real o el dólar, que es lo que dicen las guías que sube al oro.",
        ("F01", "F04", "F05"),
        variantes_macro,
    ),
    Familia(
        "guias",
        "Reglas de las guías del pedido",
        "LiteFinance (ES.docx) y FBS (pág. 4)",
        "Las mismas tres reglas de la pestaña «Entradas», con varias salidas.",
        ("E01", "E02", "E04"),
        variantes_guias,
    ),
)


def todas() -> list[Variante]:
    """Todas las variantes del banco, familia por familia."""
    salida = [v for fam in FAMILIAS for v in fam.variantes()]
    vistos = set()
    for v in salida:
        if v.id in vistos:
            raise ValueError(f"variante repetida: {v.id}")
        vistos.add(v.id)
    return salida


def familia(clave: str) -> Familia:
    return next(f for f in FAMILIAS if f.clave == clave)


# ---------------------------------------------------- la medición del banco
def _indices(m: Mercado, periodo: tuple[date, date]) -> tuple[int, int]:
    i0 = m.indice(periodo[0])
    i1 = max((i for i, f in enumerate(m.fechas) if f <= periodo[1]), default=-1)
    return i0, i1


def correr(
    m: Mercado,
    variantes: Sequence[Variante],
    costos: Costos | None = None,
    avisar: Callable[[str], None] = lambda _texto: None,
) -> list[dict]:
    """Cada variante sobre la serie: sus cifras en la prueba y en la comprobación."""
    costos = costos or Costos()
    p0, p1 = _indices(m, PRUEBA)
    c0, c1 = _indices(m, COMPROBACION)
    salida = []
    familia_actual = None
    for k, v in enumerate(variantes, 1):
        if v.familia != familia_actual:
            familia_actual = v.familia
            avisar(f"  {familia(v.familia).nombre}… ({k} de {len(variantes)})")
        sim = simular(m, v.armar(m), costos, p0)
        salida.append(
            {
                "id": v.id,
                "familia": v.familia,
                "descripcion": v.descripcion,
                "prueba": resumen(m, sim, p0, p1),
                "comprobacion": resumen(m, sim, c0, c1),
            }
        )
    return salida


def _p_una_cola(t: float) -> float:
    return 1.0 - statistics.NormalDist().cdf(t)


def calificar(filas: list[dict]) -> dict:
    """Las correcciones por probar tantas, y lo que se sostiene en la comprobación."""
    n = len(filas)
    z_bonf = z_para(n)
    ordenadas = sorted(range(n), key=lambda k: _p_una_cola(filas[k]["prueba"]["t"]))
    corte = 0
    for rango, k in enumerate(ordenadas, 1):
        if _p_una_cola(filas[k]["prueba"]["t"]) <= FDR * rango / n:
            corte = rango
    descubiertas = set(ordenadas[:corte])
    for k, f in enumerate(filas):
        p, c = f["prueba"], f["comprobacion"]
        f["pasa_bonferroni"] = p["t"] >= z_bonf
        f["pasa_fdr"] = k in descubiertas
        f["se_sostiene"] = (
            (f["pasa_bonferroni"] or f["pasa_fdr"]) and c["t"] > 0 and c["operaciones"] > 0
        )
        f["aciertos_60"] = (p.get("aciertos") or 0) >= UMBRAL and p["operaciones"] >= CASOS_MINIMOS
        f["anual_60"] = p["anual"] >= UMBRAL
    return {
        "variantes": n,
        "z_bonferroni": round(z_bonf, 2),
        "fdr": FDR,
        "pasan_bonferroni": sum(f["pasa_bonferroni"] for f in filas),
        "pasan_fdr": sum(f["pasa_fdr"] for f in filas),
        "se_sostienen": sum(f["se_sostiene"] for f in filas),
        "aciertos_60": sum(f["aciertos_60"] for f in filas),
        "aciertos_60_y_comprobacion": sum(
            1
            for f in filas
            if f["aciertos_60"] and (f["comprobacion"].get("aciertos") or 0) >= UMBRAL
        ),
        "anual_60": sum(f["anual_60"] for f in filas),
        "anual_60_y_comprobacion": sum(
            1 for f in filas if f["anual_60"] and f["comprobacion"]["anual"] >= UMBRAL
        ),
        "mejor_t": max((f["prueba"]["t"] for f in filas), default=0.0),
    }


def barajar(velas: Sequence[Vela], semilla: int) -> list[Vela]:
    """Una serie armada barajando las velas del oro: misma volatilidad, cero memoria.

    Cada vela se toma como proporciones del cierre anterior (apertura, máximo,
    mínimo y cierre) y se cambian de orden al azar. Se conservan las fechas,
    el tamaño de las velas y la subida promedio; se pierde cualquier
    tendencia o patrón que una regla pudiera aprovechar.
    """
    rnd = random.Random(semilla)
    rel = [
        (v.apertura / p.cierre, v.maximo / p.cierre, v.minimo / p.cierre, v.cierre / p.cierre)
        for p, v in zip(velas, velas[1:], strict=False)
    ]
    rnd.shuffle(rel)
    salida = [velas[0]]
    previo = velas[0].cierre
    for v, (a, b, lo, c) in zip(velas[1:], rel, strict=True):
        nueva = Vela(v.fecha, previo * a, previo * b, previo * lo, previo * c, v.volumen)
        salida.append(nueva)
        previo = nueva.cierre
    return salida


def al_azar(
    velas: Sequence[Vela],
    macro: dict | None,
    variantes: Sequence[Variante],
    series: int = 3,
    costos: Costos | None = None,
    avisar: Callable[[str], None] = lambda _texto: None,
) -> list[dict]:
    """El mismo banco sobre series barajadas: cuánto sale «bueno» por pura suerte."""
    salida = []
    for semilla in range(1, series + 1):
        avisar(f"Serie al azar {semilla} de {series}…")
        m = Mercado(barajar(velas, semilla), macro)
        filas = correr(m, variantes, costos)
        resumen_azar = calificar(filas)
        resumen_azar["semilla"] = semilla
        salida.append(resumen_azar)
    return salida


def apalancamiento_para(
    m: Mercado, sim: Simulacion, i0: int, i1: int, meta: float = UMBRAL
) -> dict:
    """Con cuánto apalancamiento habría dado `meta` % al año, y cuánto habría caído la cuenta.

    Con apalancamiento cualquier rendimiento positivo «llega» al 60 % al año;
    lo que cambia es la caída. Si la caída pasa del 100 %, la cuenta se borra.
    """
    serie = sim.diario[i0 : i1 + 1]
    anios = max((m.fechas[i1] - m.fechas[i0]).days / 365.25, 1 / 365.25)

    def con(veces: float) -> tuple[float, float]:
        capital = pico = 1.0
        peor = 0.0
        for x in serie:
            capital *= max(0.0, 1 + veces * x / 100)
            if capital <= 0:
                return -100.0, -100.0
            pico = max(pico, capital)
            peor = min(peor, capital / pico - 1)
        return ((capital ** (1 / anios)) - 1) * 100, peor * 100

    mejor_veces, mejor_anual = 1.0, con(1.0)[0]
    for veces in (2, 3, 5, 8, 12, 20, 30, 50):
        anual = con(veces)[0]
        if anual > mejor_anual:
            mejor_veces, mejor_anual = float(veces), anual
    if mejor_anual < meta:
        return {
            "alcanza": False,
            "mejor_anual": round(mejor_anual, 1),
            "con_veces": mejor_veces,
            "peor_caida": round(con(mejor_veces)[1], 1),
        }
    bajo, alto = 0.0, mejor_veces
    for _ in range(40):
        medio = (bajo + alto) / 2
        if con(medio)[0] >= meta:
            alto = medio
        else:
            bajo = medio
    anual, caida = con(alto)
    return {
        "alcanza": True,
        "veces": round(alto, 1),
        "anual": round(anual, 1),
        "peor_caida": round(caida, 1),
    }


def iterar_familias() -> Iterator[tuple[Familia, int]]:
    for f in FAMILIAS:
        yield f, len(f.variantes())
