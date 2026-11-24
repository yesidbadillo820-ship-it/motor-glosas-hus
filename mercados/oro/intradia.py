"""Las estrategias de minutos del oro: el histórico, la hora de Nueva York y la medición.

Nació el 23-11-2026, cuando Yesid pidió analizar tres videos de YouTube sobre
operar el oro «para aplicarlos en nuestro agente de análisis de mercado». Dos
traen reglas de 1 y de 15 minutos, que no se pueden medir con las velas
diarias del resto del bot:

- «La mejor estrategia de trading con ICT en el oro»: la franja de 20:00 a
  22:00 de Nueva York, el barrido del último máximo o mínimo de 15 minutos y
  el cambio de estructura en 1 minuto (`ict_franja`);
- «Cómo hacer scalping para ganar en el oro»: el retroceso al 61,8 % de
  Fibonacci con una vela de confirmación (`fibo_618`).

Aquí se escriben como reglas exactas, con lo que el video deja abierto
resuelto a la vista (`ReglasICT`, `ReglasFibo`), y se miden con la vara del
banco (`banco.calificar`): con costos, escogiendo con 2009-2019 y comprobando
desde 2020, con la corrección por probar varias lecturas a la vez y contra
las mismas velas barajadas, donde no hay nada que encontrar (`barajar`).

El histórico de minutos no puede venir de Yahoo, que solo da 30 días: se le
pasa una exportación de MetaTrader o los archivos gratuitos de HistData
(`leer`). Ninguno dice en qué hora está, así que la hora se saca del propio
archivo (`anclar`): el oro para todos los días de 17:00 a 18:00 de Nueva
York, y ese hueco se ve en cualquier exportación.

Lo que una vela de minutos no dice es qué pasó primero dentro de ella. Cuando
una misma vela toca el stop y el objetivo, cuenta el stop; y una orden que se
llena en una vela no puede ganar en esa misma vela. Se pierde algo de lo que
pudo ganarse, nunca se inventa una ganancia.
"""

from __future__ import annotations

import bisect
import math
import random
import statistics
from array import array
from collections import Counter, deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ..datos import ArchivoIlegible
from . import banco

NUEVA_YORK = ZoneInfo("America/New_York")
DIA = 86_400
HORA = 3_600
_EPOCA = date(1970, 1, 1).toordinal()

#: El oro para todos los días de 17:00 a 18:00 de Nueva York: así lo hace la
#: bolsa (CME) y así lo copian los brókers. A las 17:00 se cierra lo abierto:
#: antes del corte y antes de que se cobre el swap de la noche.
CIERRE = 17

#: Un hueco así de largo entre dos velas (además de la vela misma) se toma como
#: posible cierre diario.
HUECO_MINIMO = 40 * 60

#: El diferencial de siempre del bot: USD por onza, ida y vuelta.
COSTO = 0.30


def dia_de(fecha: date) -> int:
    """Los días desde el 01-01-1970 (los segundos del reloj de Nueva York se cuentan desde ahí)."""
    return fecha.toordinal() - _EPOCA


def fecha_de(segundos_ny: int) -> date:
    return date.fromordinal(_EPOCA + segundos_ny // DIA)


def hora_de(segundos_ny: int) -> str:
    s = segundos_ny % DIA
    return f"{s // HORA:02d}:{s % HORA // 60:02d}"


def fin_de_sesion(segundos_ny: int) -> int:
    """Las 17:00 de Nueva York que cierran la sesión de ese momento."""
    dia, s = divmod(segundos_ny, DIA)
    return (dia if s < CIERRE * HORA else dia + 1) * DIA + CIERRE * HORA


# ------------------------------------------------------------------ las velas
@dataclass
class Minutos:
    """Velas de minutos con la hora de Nueva York ya puesta.

    `ny` son los segundos del reloj de Nueva York contados como si fueran UTC
    (`ny // DIA` es el día y `ny % DIA` la hora del día allá) y `t` los segundos
    UTC de verdad. Los dos marcan el inicio de cada vela. Se guardan en arreglos
    compactos: 17 años de velas de 1 minuto son casi seis millones.
    """

    ny: array
    t: array
    apertura: array
    maximo: array
    minimo: array
    cierre: array
    paso: int = 60
    origen: str = ""
    avisos: list[str] = field(default_factory=list)
    #: Horas de diferencia entre el archivo y Nueva York → sesiones con esa diferencia.
    desfases: dict[int, int] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.cierre)

    def fecha(self, k: int) -> date:
        return fecha_de(self.ny[k])

    @property
    def desde(self) -> date:
        return self.fecha(0)

    @property
    def hasta(self) -> date:
        return self.fecha(len(self) - 1)


def leer(ruta: str | Path) -> Minutos:
    """Lee el histórico de minutos del XAUUSD: un archivo o una carpeta con varios.

    Entiende la exportación de MetaTrader 4 («2026.11.19,18:00,o,h,l,c,v», sin
    cabecera), la de MetaTrader 5 (con «<DATE> <TIME>…» y separada por
    tabuladores) y los dos formatos gratuitos de HistData («DAT_MT_…» y
    «DAT_ASCII_…», «20240101 180000;…»). De una carpeta toma todos los .csv,
    en orden; los informes de huecos de HistData (.txt) no se tocan.
    """
    ruta = Path(ruta)
    if ruta.is_dir():
        archivos = sorted(p for p in ruta.iterdir() if p.is_file() and p.suffix.lower() == ".csv")
        if not archivos:
            raise ArchivoIlegible(f"En {ruta} no hay archivos .csv con velas.")
    elif ruta.is_file():
        archivos = [ruta]
    else:
        raise ArchivoIlegible(f"No existe {ruta}.")
    local, ap, mx, mn, ci = array("q"), array("d"), array("d"), array("d"), array("d")
    descartadas = 0
    for archivo in archivos:
        descartadas += _leer_archivo(archivo, local, ap, mx, mn, ci)
    if len(local) < 2:
        raise ArchivoIlegible(
            f"{ruta.name}: no se encontraron velas (fecha, hora, apertura, máximo, mínimo, cierre)."
        )
    local, ap, mx, mn, ci, repetidas = _ordenar(local, ap, mx, mn, ci)
    paso = _paso(local)
    ny, t, desfases, avisos = anclar(local, paso)
    nombre = ruta.name if ruta.is_file() else f"{ruta.name} ({len(archivos)} archivos)"
    if descartadas:
        avisos.append(
            f"{descartadas} renglones no eran velas válidas (precio en cero, máximo por debajo "
            "del cierre…) y se descartaron."
        )
    if repetidas:
        avisos.append(f"{repetidas} velas venían repetidas; quedó la última de cada minuto.")
    return Minutos(
        ny, t, ap, mx, mn, ci, paso=paso, origen=nombre, avisos=avisos, desfases=desfases
    )


def _num(v: str) -> float:
    try:
        return float(v)
    except ValueError:
        return float(v.strip().replace(",", "."))


def _leer_archivo(archivo: Path, local, ap, mx, mn, ci) -> int:
    """Agrega las velas del archivo a los arreglos; devuelve cuántos renglones descartó."""
    descartadas = 0
    sep = None
    dias: dict[str, int] = {}
    try:
        f = archivo.open(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        raise ArchivoIlegible(f"No se pudo abrir {archivo}: {error}") from error
    with f:
        for linea in f:
            # Cabeceras («<DATE>…», «Date,Time…»), el informe de huecos de HistData, vacías.
            if not linea or not linea[0].isdigit():
                continue
            if sep is None:
                sep = "\t" if "\t" in linea else (";" if ";" in linea else ",")
            p = linea.rstrip("\r\n").split(sep)
            try:
                d = p[0]
                if len(d) >= 15 and d[8] == " ":  # HistData ASCII: «20240101 180000»
                    clave, hora, minuto, precios = d[:8], d[9:11], d[11:13], p[1:5]
                    anio, mes, dia_mes = d[:4], d[4:6], d[6:8]
                elif len(d) >= 16 and d[10] in " T":  # «2024-01-01 18:00» en una sola columna
                    clave, hora, minuto, precios = d[:10], d[11:13], d[14:16], p[1:5]
                    anio, mes, dia_mes = d[:4], d[5:7], d[8:10]
                else:  # MetaTrader: «2024.01.01,18:00» (el 5 trae «18:00:00»)
                    clave, hora, minuto, precios = d[:10], p[1][:2], p[1][3:5], p[2:6]
                    anio, mes, dia_mes = d[:4], d[5:7], d[8:10]
                dia = dias.get(clave)
                if dia is None:
                    dia = dias[clave] = dia_de(date(int(anio), int(mes), int(dia_mes)))
                segundos = dia * DIA + int(hora) * HORA + int(minuto) * 60
                a, x, b, c = (_num(v) for v in precios)
            except (ValueError, IndexError):
                descartadas += 1
                continue
            if not (0 < b <= min(a, c) and max(a, c) <= x):
                descartadas += 1
                continue
            local.append(segundos)
            ap.append(a)
            mx.append(x)
            mn.append(b)
            ci.append(c)
    return descartadas


def _ordenar(local, ap, mx, mn, ci):
    """En orden de tiempo y sin minutos repetidos (queda la última vela de cada minuto)."""
    n = len(local)
    if all(local[k] > local[k - 1] for k in range(1, n)):
        return local, ap, mx, mn, ci, 0
    ultima: dict[int, int] = {}
    for k in range(n):
        ultima[local[k]] = k
    orden = sorted(ultima.values(), key=local.__getitem__)
    return (
        array("q", (local[k] for k in orden)),
        array("d", (ap[k] for k in orden)),
        array("d", (mx[k] for k in orden)),
        array("d", (mn[k] for k in orden)),
        array("d", (ci[k] for k in orden)),
        n - len(orden),
    )


def _paso(local) -> int:
    """Los segundos de cada vela: la distancia más común entre dos seguidas."""
    cuenta = Counter(
        local[k] - local[k - 1]
        for k in range(1, min(len(local), 20_000))
        if local[k] > local[k - 1]
    )
    return cuenta.most_common(1)[0][0]


def _texto_desfase(d: int) -> str:
    if d == 0:
        return "la hora de Nueva York"
    return f"{abs(d)} hora{'s' if abs(d) != 1 else ''} {'más' if d > 0 else 'menos'} que Nueva York"


def _utc_de_ny(dia: int) -> int:
    """La diferencia de Nueva York con UTC ese día, en segundos (−18.000 en invierno).

    Se mira al mediodía: el cambio de hora es el domingo a las 2:00, con el
    mercado cerrado, y el domingo se abre a las 18:00, con la hora nueva.
    """
    mediodia = datetime.fromordinal(_EPOCA + dia).replace(hour=12, tzinfo=NUEVA_YORK)
    return int(mediodia.utcoffset().total_seconds())


def anclar(local: Sequence[int], paso: int = 60) -> tuple[array, array, dict[int, int], list[str]]:
    """De la hora del archivo a la de Nueva York, con el cierre diario de las 17:00.

    El oro cierra todos los días a las 17:00 de Nueva York y reabre a las 18:00.
    Cada hueco de 40 minutos o más que empieza cerca de una hora en punto (a 20
    minutos o menos: hasta 2012 la pausa iba de 17:15 a 18:00) se toma como un
    cierre: la diferencia entre esa hora y las 17:00 es la del archivo. Se mira
    el cierre y no la reapertura porque los datos a veces vuelven tarde (en
    HistData, 56 sesiones reabrieron a las 19:00).

    Cada sesión toma la hora de su propio cierre: el cambio de hora cae en fin
    de semana, entre una sesión y otra. Un cierre que no coincide con los cuatro
    que lo rodean (dos antes y dos después) es una caída de los datos y toma la
    de ellos. Los cambios de hora de Europa y de Estados Unidos no caen el mismo
    día, y algunos archivos se corren una hora unas semanas al año: eso sí se
    respeta, porque dura una semana o más.
    """
    n = len(local)
    cortes: list[tuple[int, int]] = []
    otros = 0
    for k in range(1, n):
        if local[k] - local[k - 1] - paso >= HUECO_MINIMO:
            s = (local[k - 1] + paso) % DIA  # cuando terminó la última vela antes del hueco
            resto = s % HORA
            if resto <= 20 * 60 or resto >= 40 * 60:
                hora = (s + 20 * 60) // HORA % 24
                cortes.append((k, (hora - CIERRE + 12) % 24 - 12))
            else:
                otros += 1
    if not cortes:
        raise ArchivoIlegible(
            "No se ve el cierre diario del oro (a las 17:00 de Nueva York): con menos de dos días de "
            "velas no se puede saber en qué hora está el archivo."
        )
    base = statistics.median_low([d for _, d in cortes])
    validos = [(k, d) for k, d in cortes if abs(d - base) <= 1]
    otros += len(cortes) - len(validos)
    crudos = [d for _, d in validos]
    desf = [statistics.median_low(crudos[max(0, i - 2) : i + 3]) for i in range(len(crudos))]
    corregidos = sum(a != b for a, b in zip(crudos, desf, strict=True))
    limites = [0] + [k for k, _ in validos] + [n]
    por_sesion = desf + [desf[-1]]  # la última sesión no alcanza a cerrar: la de la anterior
    ny, t = array("q", bytes(8 * n)), array("q", bytes(8 * n))
    utc_de: dict[int, int] = {}
    for a, b, d in zip(limites[:-1], limites[1:], por_sesion, strict=True):
        corrimiento = d * HORA
        for k in range(a, b):
            v = local[k] - corrimiento
            ny[k] = v
            dia = v // DIA
            u = utc_de.get(dia)
            if u is None:
                u = utc_de[dia] = _utc_de_ny(dia)
            t[k] = v - u
    desfases = dict(Counter(por_sesion))
    avisos = [
        "Hora del archivo (sacada del cierre diario de las 17:00 de Nueva York): "
        + "; ".join(
            f"{_texto_desfase(d)} en {veces} sesiones"
            for d, veces in sorted(desfases.items(), key=lambda x: -x[1])
        )
        + "."
    ]
    if len(desfases) > 1:
        avisos.append(
            "La diferencia no es la misma todo el año (los cambios de hora de Europa y de Estados "
            "Unidos no caen el mismo día): se corrigió sesión por sesión."
        )
    if corregidos:
        avisos.append(
            f"{corregidos} cierres con una hora distinta a la de los cierres vecinos (caídas de los "
            "datos) tomaron la de ellos."
        )
    if otros:
        avisos.append(
            f"{otros} huecos de más de 40 minutos a otras horas (festivos o caídas de los datos) "
            "se dejaron como están."
        )
    return ny, t, desfases, avisos


def juntar(m: Minutos, minutos: int) -> Minutos:
    """Las mismas velas en velas de `minutos` (15 para los niveles del video de ICT)."""
    paso = minutos * 60
    ny, t = array("q"), array("q")
    ap, mx, mn, ci = array("d"), array("d"), array("d"), array("d")
    grupo = None
    NY, T, A, H, L, C = m.ny, m.t, m.apertura, m.maximo, m.minimo, m.cierre
    for k in range(len(m)):
        g = NY[k] // paso
        if g != grupo:
            grupo = g
            inicio = g * paso
            ny.append(inicio)
            t.append(T[k] - (NY[k] - inicio))
            ap.append(A[k])
            mx.append(H[k])
            mn.append(L[k])
            ci.append(C[k])
        else:
            if H[k] > mx[-1]:
                mx[-1] = H[k]
            if L[k] < mn[-1]:
                mn[-1] = L[k]
            ci[-1] = C[k]
    return Minutos(ny, t, ap, mx, mn, ci, paso=paso, origen=m.origen)


def barajar(m: Minutos, semilla: int) -> Minutos:
    """Las mismas velas, cambiadas de orden al azar dentro de cada hora de cada día.

    Cada vela se toma como proporciones del cierre anterior y se cambian de
    lugar solo dentro de su hora: se conservan el tamaño de las velas, lo que se
    mueve el oro a cada hora del día y hasta el precio al terminar cada hora
    (el producto de las proporciones no cambia). Se pierde justo lo que las
    reglas de los videos dicen aprovechar: el orden de las velas de 1 y de
    15 minutos. Lo que una regla gane aquí, lo gana por suerte.
    """
    rnd = random.Random(semilla)
    n = len(m)
    NY, A, H, L, C = m.ny, m.apertura, m.maximo, m.minimo, m.cierre
    a2, h2, l2, c2 = (array("d", bytes(8 * n)) for _ in range(4))
    ref = A[0]
    k = 0
    while k < n:
        bloque = NY[k] // HORA
        j = k
        rel = []
        while j < n and NY[j] // HORA == bloque:
            p = C[j - 1] if j else A[0]
            rel.append((A[j] / p, H[j] / p, L[j] / p, C[j] / p))
            j += 1
        rnd.shuffle(rel)
        for x, (ra, rh, rl, rc) in zip(range(k, j), rel, strict=True):
            a2[x], h2[x], l2[x], c2[x] = ref * ra, ref * rh, ref * rl, ref * rc
            ref = c2[x]
        k = j
    return Minutos(
        array("q", NY),
        array("q", m.t),
        a2,
        h2,
        l2,
        c2,
        paso=m.paso,
        origen=f"{m.origen} (barajada {semilla})",
    )


# ------------------------------------------------------------ las operaciones
@dataclass(frozen=True)
class OpMin:
    """Una operación de minutos. `r`: el resultado en veces el riesgo, neto de costos."""

    regla: str
    entrada_ny: int
    salida_ny: int
    lado: int
    entrada: float
    stop: float
    objetivo: float
    salida: float
    motivo: str  # «objetivo», «stop», «en cero» (el stop ya en la entrada) o «tiempo» (17:00)
    riesgo: float  # USD por onza entre la entrada y el stop inicial
    r: float
    r_bruto: float

    @property
    def fecha(self) -> date:
        return fecha_de(self.entrada_ny)


def _operar(
    m: Minutos,
    k0: int,
    lado: int,
    entrada: float,
    stop: float,
    objetivo: float,
    costo: float,
    regla: str,
    entrada_ny: int,
    cero_en_r: float | None = None,
    llenada_en_k0: bool = False,
    horas_max: int | None = None,
    swap_anual_pct: float = 0.0,
) -> tuple[OpMin, int]:
    """Sigue la operación vela a vela desde `k0` hasta el stop, el objetivo o el plazo.

    El plazo es las 17:00 de Nueva York (el cierre de la sesión) o, con
    `horas_max`, esas horas de mercado desde la entrada (las del fin de semana
    no cuentan: el viernes a las 17:00 la operación sigue abierta). Dentro de una vela cuenta primero
    lo peor: el stop antes que el objetivo. Una orden que se llenó en la vela
    `k0` no gana en ella. Si el precio abre más allá del stop, se sale a la
    apertura (peor que el stop). Las compras que pasan la noche pagan el swap
    (`swap_anual_pct`), triple el miércoles, como cobran los brókers.
    """
    H, L, A, C, NY = m.maximo, m.minimo, m.apertura, m.cierre, m.ny
    riesgo = abs(entrada - stop)
    stop_inicial = stop
    fin = fin_de_sesion(entrada_ny) if not horas_max else NY[-1] + 1
    tope = k0 + horas_max * HORA // m.paso if horas_max else len(C)
    en_cero = False
    n = len(C)
    k = k0
    salida, motivo, k_salida = None, "tiempo", None
    while k < n and k < tope and NY[k] < fin:
        recien = llenada_en_k0 and k == k0
        if lado > 0:
            if L[k] <= stop:
                salida = stop if recien else min(stop, A[k])
                motivo, k_salida = ("en cero" if en_cero else "stop"), k
                break
            if H[k] >= objetivo and not recien:
                salida, motivo, k_salida = objetivo, "objetivo", k
                break
            if cero_en_r and not en_cero and H[k] >= entrada + cero_en_r * riesgo:
                en_cero, stop = True, entrada
        else:
            if H[k] >= stop:
                salida = stop if recien else max(stop, A[k])
                motivo, k_salida = ("en cero" if en_cero else "stop"), k
                break
            if L[k] <= objetivo and not recien:
                salida, motivo, k_salida = objetivo, "objetivo", k
                break
            if cero_en_r and not en_cero and L[k] <= entrada - cero_en_r * riesgo:
                en_cero, stop = True, entrada
        k += 1
    if salida is None:
        # Las 17:00 de Nueva York: se cierra al cierre de la última vela antes del corte.
        k_salida = max(k0, k - 1)
        salida = C[k_salida] if k > k0 else entrada
    bruto = lado * (salida - entrada) / riesgo
    salida_ny = NY[k_salida] + m.paso if k_salida < n else entrada_ny
    if swap_anual_pct and lado > 0:
        costo += entrada * swap_anual_pct / 100.0 * _noches(entrada_ny, salida_ny) / 365.0
    op = OpMin(
        regla=regla,
        entrada_ny=entrada_ny,
        salida_ny=salida_ny,
        lado=lado,
        entrada=entrada,
        stop=stop_inicial,
        objetivo=objetivo,
        salida=salida,
        motivo=motivo,
        riesgo=riesgo,
        r=bruto - costo / riesgo,
        r_bruto=bruto,
    )
    return op, k_salida


def _noches(entrada_ny: int, salida_ny: int) -> int:
    """Las noches que cobra el bróker entre la entrada y la salida (a las 17:00 de Nueva York).

    De lunes a viernes, y el miércoles cuenta tres: así se cobra el fin de semana.
    Lo que se cierra con la vela de las 16:59 no paga esa noche.
    """
    noches = 0
    for dia in range(entrada_ny // DIA, salida_ny // DIA + 1):
        corte = dia * DIA + CIERRE * HORA
        if entrada_ny < corte < salida_ny:
            semana = date.fromordinal(_EPOCA + dia).weekday()
            noches += 3 if semana == 2 else (1 if semana < 5 else 0)
    return noches


def _pivote(x, i: int, n: int, alto: bool) -> bool:
    """¿La vela `i` es un máximo (o mínimo) con `n` velas a cada lado?

    Mayor o igual que las de la izquierda y estrictamente mayor que las de la
    derecha (lo mismo al revés para los mínimos): de dos máximos iguales,
    cuenta el último.
    """
    v = x[i]
    if alto:
        return all(x[j] <= v for j in range(i - n, i)) and all(
            x[j] < v for j in range(i + 1, i + n + 1)
        )
    return all(x[j] >= v for j in range(i - n, i)) and all(
        x[j] > v for j in range(i + 1, i + n + 1)
    )


# ---------------------------------------------------------------- el video ICT
@dataclass(frozen=True)
class ReglasICT:
    """La estrategia del video de ICT, con lo que el video deja abierto escrito a la vista.

    Del video (transcripción, minutos 3:22 a 13:45): solo el oro, una operación
    al día, solo de 20:00 a 22:00 de Nueva York; antes de las 20:00 se marcan el
    último máximo y el último mínimo en 15 minutos; si en la franja el precio
    rompe uno, se baja a 1 minuto y se espera el cambio de estructura (que rompa
    el mínimo anterior si barrió el máximo, o al revés) con su order block;
    forma 1, a mercado al cerrar la vela que rompe; forma 2, en el order block;
    el stop más allá del extremo del barrido, el objetivo a 2 veces el riesgo y
    el stop a la entrada cuando va 1 vez el riesgo a favor.

    Lo que el video no dice, y cómo se resolvió:

    - «el último máximo»: el último máximo de 15 minutos (con `n15` velas a cada
      lado) que sigue por encima del precio de las 20:00, en las 96 velas
      anteriores (24 horas de mercado); igual con el mínimo;
    - «el mínimo anterior»: el último mínimo de 1 minuto (con `m1` velas a cada
      lado) antes del extremo del barrido, ya confirmado;
    - el order block: la última vela contraria hasta el extremo (para vender, la
      última que cerró al alza); se entra en su apertura, como en el video;
    - la operación que no ha terminado a las 17:00 del día siguiente se cierra
      ahí (antes del corte y del swap);
    - solo cuenta el primer barrido de la franja.
    """

    forma: int = 1
    n15: int = 2
    m1: int = 2
    desde: int = 20
    hasta: int = 22
    objetivo_r: float = 2.0
    cero_en_r: float | None = 1.0
    velas_atras: int = 96

    @property
    def id(self) -> str:
        return f"ICT-forma{self.forma}-n15:{self.n15}-n1:{self.m1}"

    @property
    def descripcion(self) -> str:
        entrada = "a mercado al romper" if self.forma == 1 else "en el order block"
        return (
            f"Franja {self.desde}-{self.hasta} h de Nueva York; barrido del máximo/mínimo de 15 min "
            f"({_velas(self.n15)} a cada lado); cambio de estructura en 1 min ({_velas(self.m1)}); "
            f"entrada {entrada}; objetivo {self.objetivo_r:g} R"
            + (f", stop a la entrada en {self.cero_en_r:g} R" if self.cero_en_r else "")
        )


def _velas(n: int) -> str:
    return f"{n} vela" if n == 1 else f"{n} velas"


def _nivel(x, pri: int, ult: int, n: int, precio: float, alto: bool) -> float | None:
    """El último máximo (o mínimo) de 15 minutos que sigue más allá del precio."""
    for i in range(ult - n, pri + n - 1, -1):
        if _pivote(x, i, n, alto) and (x[i] > precio if alto else x[i] < precio):
            return x[i]
    return None


def ict_franja(m1: Minutos, m15: Minutos, r: ReglasICT, costo: float = COSTO) -> list[OpMin]:
    """Las operaciones de la estrategia del video de ICT, día por día."""
    NY, H, L, C = m1.ny, m1.maximo, m1.minimo, m1.cierre
    NY15, H15, L15 = m15.ny, m15.maximo, m15.minimo
    ops: list[OpMin] = []
    dias = range(NY[0] // DIA, NY[-1] // DIA + 1)
    for dia in dias:
        w0, w1 = dia * DIA + r.desde * HORA, dia * DIA + r.hasta * HORA
        a = bisect.bisect_left(NY, w0)
        b = bisect.bisect_left(NY, w1)
        if a >= b or a == 0:
            continue
        precio = C[a - 1]
        ult = bisect.bisect_right(NY15, w0 - m15.paso) - 1
        pri = max(0, ult - r.velas_atras + 1)
        if ult - pri < 2 * r.n15:
            continue
        alto = _nivel(H15, pri, ult, r.n15, precio, True)
        bajo = _nivel(L15, pri, ult, r.n15, precio, False)
        if alto is None or bajo is None:
            continue
        lado, ks = 0, a
        for k in range(a, b):
            arriba, abajo = H[k] > alto, L[k] < bajo
            if arriba and abajo:
                break  # barre los dos en la misma vela: no se sabe cuál fue primero
            if arriba or abajo:
                lado, ks = (-1 if arriba else 1), k
                break
        if lado:
            op = _ict_entrada(m1, r, lado, ks, a, b, costo)
            if op is not None:
                ops.append(op)
    return ops


def _ict_entrada(
    m: Minutos, r: ReglasICT, lado: int, ks: int, a: int, b: int, costo: float
) -> OpMin | None:
    """Después del barrido: el cambio de estructura, la entrada y la operación."""
    H, L, A, C, NY = m.maximo, m.minimo, m.apertura, m.cierre, m.ny
    desde = max(0, a - 240)  # el «mínimo anterior» se busca hasta 4 horas antes de la franja
    extremo = ks
    for k in range(ks, b):
        if (H[k] > H[extremo]) if lado < 0 else (L[k] < L[extremo]):
            extremo = k
        # El último mínimo (o máximo) de 1 minuto antes del extremo, ya confirmado en la vela k.
        ref = None
        for j in range(min(extremo - 1, k - r.m1), desde + r.m1 - 1, -1):
            if _pivote(L if lado < 0 else H, j, r.m1, alto=lado > 0):
                ref = j
                break
        if ref is None:
            continue
        nivel = L[ref] if lado < 0 else H[ref]
        if not ((C[k] < nivel) if lado < 0 else (C[k] > nivel)):
            continue
        stop = H[extremo] if lado < 0 else L[extremo]
        entrada, k0, entrada_ny, llenada = C[k], k + 1, NY[k] + m.paso, False
        if r.forma == 2:
            ob = next(
                (
                    j
                    for j in range(extremo, max(desde, extremo - 30) - 1, -1)
                    if ((C[j] > A[j]) if lado < 0 else (C[j] < A[j]))
                ),
                None,
            )
            if ob is None:
                return None
            nivel_ob = A[ob]
            # Si la apertura del order block ya quedó del lado equivocado, la orden se llena a mercado.
            if (nivel_ob > C[k]) if lado < 0 else (nivel_ob < C[k]):
                riesgo_ob = abs(stop - nivel_ob)
                objetivo_ob = nivel_ob + lado * r.objetivo_r * riesgo_ob
                llena = None
                for j in range(k + 1, b):
                    if (H[j] >= nivel_ob) if lado < 0 else (L[j] <= nivel_ob):
                        llena = j
                        break
                    if (L[j] <= objetivo_ob) if lado < 0 else (H[j] >= objetivo_ob):
                        return None  # llegó al objetivo sin volver al order block: se cancela
                if llena is None:
                    return None
                entrada, k0, entrada_ny, llenada = nivel_ob, llena, NY[llena], True
        riesgo = abs(stop - entrada)
        if riesgo <= 0 or ((stop <= entrada) if lado < 0 else (stop >= entrada)):
            return None
        objetivo = entrada + lado * r.objetivo_r * riesgo
        op, _ = _operar(
            m, k0, lado, entrada, stop, objetivo, costo, r.id, entrada_ny, r.cero_en_r, llenada
        )
        return op
    return None


# ------------------------------------------------------- el video de scalping
@dataclass(frozen=True)
class ReglasFibo:
    """La estrategia del video de scalping con Fibonacci, escrita como reglas.

    Del video (transcripción completa, 8 minutos): esperar un cambio de
    movimiento (máximos cada vez más bajos, o al revés), marcar el Fibonacci del
    impulso, esperar que el precio llegue al 61,8 % y al menos una vela de
    confirmación; el stop «un poquito más arriba» de la manipulación y el
    objetivo a la altura del impulso anterior; repetir en cada impulso mientras
    siga la tendencia. En 1 minuto.

    Lo que el video no dice, y cómo se resolvió:

    - los máximos y mínimos: los de `n` velas a cada lado, en zigzag;
    - «cambio de movimiento»: un máximo más bajo seguido de un mínimo más bajo
      (para vender), o un mínimo más alto y un máximo más alto (para comprar);
    - la vela de confirmación: una vela posterior al toque, del color de la
      operación, que cierra del lado bueno del 61,8 %; se entra a su cierre;
    - el «poquito más arriba»: un colchón del 5 % del impulso, sobre el extremo
      de la manipulación (`stop="mecha"`) o sobre el inicio del impulso
      (`stop="impulso"`);
    - el impulso deja de valer si el precio pasa su inicio, si llega a su
      extremo antes de tocar el 61,8 % o si se forma otro mínimo (máximo) sin
      hacer uno nuevo; una operación a la vez; a las 17:00 se cierra.
    """

    n: int = 5
    nivel: float = 0.618
    stop: str = "mecha"
    colchon: float = 0.05

    @property
    def id(self) -> str:
        return f"FIBO-61,8-n{self.n}-stop-{self.stop}"

    @property
    def descripcion(self) -> str:
        donde = "la manipulación" if self.stop == "mecha" else "el inicio del impulso"
        return (
            f"Retroceso al {100 * self.nivel:.1f} % del impulso (zigzag de {_velas(self.n)} de 1 min), vela de "
            f"confirmación, stop {100 * self.colchon:g} % del impulso más allá de {donde}, objetivo en el "
            "extremo del impulso"
        ).replace(".", ",")


def _empujar(zz: list[list], i: int, precio: float, tipo: int) -> bool:
    """Agrega un máximo (+1) o mínimo (−1) al zigzag. ¿Cambió el último tramo?"""
    if zz:
        ultimo = zz[-1]
        if ultimo[2] == tipo:
            if (precio > ultimo[1]) if tipo > 0 else (precio < ultimo[1]):
                ultimo[0], ultimo[1] = i, precio
                return True
            return False
        if (precio <= ultimo[1]) if tipo > 0 else (precio >= ultimo[1]):
            return False
    zz.append([i, precio, tipo])
    if len(zz) > 6:
        del zz[0]
    return True


def fibo_618(m: Minutos, r: ReglasFibo, costo: float = COSTO) -> list[OpMin]:
    """Las operaciones de la estrategia del video de scalping, vela por vela."""
    H, L, A, C, NY = m.maximo, m.minimo, m.apertura, m.cierre, m.ny
    n = r.n
    altos: deque[int] = deque()
    bajos: deque[int] = deque()
    zz: list[list] = []
    plan: dict | None = None
    ops: list[OpMin] = []
    ocupado = -1
    for k in range(len(C)):
        hk, lk = H[k], L[k]
        while altos and H[altos[-1]] <= hk:
            altos.pop()
        altos.append(k)
        while bajos and L[bajos[-1]] >= lk:
            bajos.pop()
        bajos.append(k)
        izquierda = k - 2 * n
        while altos[0] < izquierda:
            altos.popleft()
        while bajos[0] < izquierda:
            bajos.popleft()
        i = k - n
        if izquierda >= 0:
            # Si lo más alto de la ventana es la vela del medio (la última de las iguales), es
            # un máximo; igual con los mínimos.
            if altos[0] == i and _empujar(zz, i, H[i], 1):
                plan = _replanear(zz, r, plan, 1)
            if bajos[0] == i and _empujar(zz, i, L[i], -1):
                plan = _replanear(zz, r, plan, -1)
        if plan is None or k <= ocupado:
            continue
        lado = plan["lado"]
        if (hk > plan["inicio"]) if lado < 0 else (lk < plan["inicio"]):
            plan = None  # pasó el inicio del impulso: ya no es un retroceso
            continue
        if plan["toque"] is None:
            if (lk <= plan["fin"]) if lado < 0 else (hk >= plan["fin"]):
                plan = None  # el impulso siguió sin retroceder: el zigzag dirá el nuevo
            elif (hk >= plan["nivel"]) if lado < 0 else (lk <= plan["nivel"]):
                plan["toque"], plan["extremo"] = k, (hk if lado < 0 else lk)
            continue
        plan["extremo"] = max(plan["extremo"], hk) if lado < 0 else min(plan["extremo"], lk)
        if (lk <= plan["fin"]) if lado < 0 else (hk >= plan["fin"]):
            plan = None  # llegó al objetivo sin la vela de confirmación
            continue
        confirma = (
            (C[k] < A[k] and C[k] < plan["nivel"])
            if lado < 0
            else (C[k] > A[k] and C[k] > plan["nivel"])
        )
        if k > plan["toque"] and confirma:
            base = plan["extremo"] if r.stop == "mecha" else plan["inicio"]
            stop = base - lado * r.colchon * plan["tramo"]
            entrada, objetivo = C[k], plan["fin"]
            if (objetivo < entrada < stop) if lado < 0 else (stop < entrada < objetivo):
                op, k_salida = _operar(
                    m, k + 1, lado, entrada, stop, objetivo, costo, r.id, NY[k] + m.paso
                )
                ops.append(op)
                ocupado = k_salida
            plan = None
    return ops


def _replanear(zz: list[list], r: ReglasFibo, plan: dict | None, tipo: int) -> dict | None:
    """El plan después de un cambio en el zigzag.

    Un impulso nuevo a favor del cambio de movimiento trae su plan. Un mínimo
    nuevo que no es más bajo (para vender; al revés para comprar) anula el que
    había. El máximo del retroceso, en cambio, no lo toca: es lo que se espera.
    """
    nuevo = _plan_fibo(zz, r)
    if nuevo is not None:
        return nuevo
    if plan is not None and tipo == plan["lado"]:
        return None
    return plan


def _plan_fibo(zz: list[list], r: ReglasFibo) -> dict | None:
    """Si el zigzag acaba de cerrar un impulso a favor de un cambio de movimiento, el plan."""
    if len(zz) < 4:
        return None
    p4, p3, p2, p1 = zz[-4], zz[-3], zz[-2], zz[-1]
    if p1[2] < 0 and p2[1] < p4[1] and p1[1] < p3[1]:  # máximo más bajo y mínimo más bajo
        tramo = p2[1] - p1[1]
        lado = -1
    elif p1[2] > 0 and p2[1] > p4[1] and p1[1] > p3[1]:  # mínimo más alto y máximo más alto
        tramo = p1[1] - p2[1]
        lado = 1
    else:
        return None
    if tramo <= 0:
        return None
    return {
        "lado": lado,
        "inicio": p2[1],
        "fin": p1[1],
        "tramo": tramo,
        "nivel": p1[1] - lado * r.nivel * tramo,
        "toque": None,
        "extremo": None,
    }


# ------------------------------------------------------- el video largo
@dataclass(frozen=True)
class ReglasCaida:
    """La base que cuenta el curso largo («Manual del trader uniactivo XAUUSD»).

    Del video (minutos 52:00 a 67:00): el oro tiene sesgo de largo plazo al
    alza, así que se priorizan las compras; las caídas son más rápidas que las
    subidas, así que se compra cuando el oro «ha caído demasiado rápido para lo
    normal», sin perseguir el pánico, cuando la caída pierde fuerza; stop
    proporcional al rango (40 puntos con un rango diario de 47), objetivo
    cercano al 1 a 1, operaciones de 12 a 40 horas.

    Lo que el video no dice, y cómo se resolvió:

    - «demasiado rápido»: `caida_atr` veces el rango diario medio (ATR de 14
      sesiones), desde el máximo de las últimas `horas` velas de 1 hora (24: un
      día; 120: una semana);
    - «pierde fuerza»: la primera vela de 1 hora que cierra al alza; se entra a
      su cierre;
    - el stop: 0,85 veces el rango diario medio (40 de 47); objetivo 1 a 1; a
      las 40 horas se cierra; las noches pagan swap;
    - después de una operación no se vuelve a entrar en la misma caída: hacen
      falta otras `horas` velas.

    El video pide además que el contexto macro no haya cambiado. Eso no se puede
    poner en una regla sin inventar: se mide sin ese filtro.
    """

    horas: int = 24
    caida_atr: float = 2.0
    stop_atr: float = 0.85
    objetivo_r: float = 1.0
    horas_max: int = 40

    @property
    def id(self) -> str:
        return f"CAIDA-{self.horas}h-{self.caida_atr:g}rangos".replace(".", ",")

    @property
    def descripcion(self) -> str:
        cuando = "un día" if self.horas <= 24 else "una semana"
        return (
            f"Compra cuando el oro cae {self.caida_atr:g} veces su rango diario medio en {cuando} y "
            f"una vela de 1 hora cierra al alza; stop a {self.stop_atr:g} rangos, objetivo "
            f"{self.objetivo_r:g} a 1, máximo {self.horas_max} horas"
        ).replace(".", ",")


def atr_por_sesion(m: Minutos, n: int = 14) -> dict[int, float]:
    """El rango diario medio (ATR de `n` sesiones) que se conocía al abrir cada sesión.

    La sesión del oro va de las 18:00 a las 17:00 de Nueva York y se cuenta por
    el día en que cierra (`(ny + 6 horas) // DIA`).
    """
    H, L, C, NY = m.maximo, m.minimo, m.cierre, m.ny
    claves: list[int] = []
    altos: list[float] = []
    bajos: list[float] = []
    cierres: list[float] = []
    for k in range(len(C)):
        s = (NY[k] + 6 * HORA) // DIA
        if not claves or claves[-1] != s:
            claves.append(s)
            altos.append(H[k])
            bajos.append(L[k])
            cierres.append(C[k])
        else:
            if H[k] > altos[-1]:
                altos[-1] = H[k]
            if L[k] < bajos[-1]:
                bajos[-1] = L[k]
            cierres[-1] = C[k]
    rangos = [altos[0] - bajos[0]] + [
        max(altos[i], cierres[i - 1]) - min(bajos[i], cierres[i - 1]) for i in range(1, len(claves))
    ]
    return {claves[i]: sum(rangos[i - n : i]) / n for i in range(n, len(claves))}


def _sesion(segundos_ny: int) -> int:
    return (segundos_ny + 6 * HORA) // DIA


def caida_rapida(
    m1: Minutos,
    m60: Minutos,
    atr: dict[int, float],
    r: ReglasCaida,
    costo: float = COSTO,
    swap_anual_pct: float = 2.0,
) -> list[OpMin]:
    """Las operaciones de la base del video largo: la señal en 1 hora, la operación en 1 minuto."""
    H, A, C, NY = m60.maximo, m60.apertura, m60.cierre, m60.ny
    techo: deque[int] = deque()
    ops: list[OpMin] = []
    armada = False
    libre = 0
    for k in range(len(C)):
        while techo and H[techo[-1]] <= H[k]:
            techo.pop()
        techo.append(k)
        while techo[0] <= k - r.horas:
            techo.popleft()
        if k < libre:
            continue
        rango = atr.get(_sesion(NY[k]))
        if not rango:
            continue
        if not armada:
            armada = H[techo[0]] - C[k] >= r.caida_atr * rango
            continue
        if C[k] > A[k]:  # la primera vela de 1 hora que cierra al alza: la caída pierde fuerza
            op = _compra(m1, m60, k, rango, r, costo, swap_anual_pct, r.id)
            if op is None:
                break
            ops.append(op)
            armada = False
            libre = bisect.bisect_left(NY, op.salida_ny) + r.horas
    return ops


def _compra(m1, m60, k, rango, r: ReglasCaida, costo, swap_anual_pct, regla) -> OpMin | None:
    entrada = m60.cierre[k]
    stop = entrada - r.stop_atr * rango
    objetivo = entrada + r.objetivo_r * (entrada - stop)
    entrada_ny = m60.ny[k] + m60.paso
    k1 = bisect.bisect_left(m1.ny, entrada_ny)
    if k1 >= len(m1):
        return None
    op, _ = _operar(
        m1, k1, 1, entrada, stop, objetivo, costo, regla, entrada_ny,
        horas_max=r.horas_max, swap_anual_pct=swap_anual_pct,
    )  # fmt: skip
    return op


def comprar_a_cualquier_hora(
    m1: Minutos,
    m60: Minutos,
    atr: dict[int, float],
    r: ReglasCaida,
    veces: int = 3000,
    semilla: int = 1,
    costo: float = COSTO,
    swap_anual_pct: float = 2.0,
) -> list[OpMin]:
    """Comprar a horas sorteadas con la misma salida: lo que la regla tiene que superar.

    El oro subió de 900 a más de 4.000 dólares en estos años: casi cualquier
    compra ganó algo. La regla del video solo tiene ventaja si le gana a esto.
    Las velas barajadas no sirven aquí: conservan el precio al cierre de cada
    hora, que es justo lo que mira esta regla.
    """
    rnd = random.Random(semilla)
    candidatas = [k for k in range(len(m60)) if atr.get(_sesion(m60.ny[k]))]
    veces = min(veces, max(100, len(candidatas) // 10), len(candidatas))  # una de cada diez horas
    ops = []
    for k in sorted(rnd.sample(candidatas, veces)):
        op = _compra(
            m1, m60, k, atr[_sesion(m60.ny[k])], r, costo, swap_anual_pct, "a cualquier hora"
        )
        if op is not None:
            ops.append(op)
    return ops


# ------------------------------------------------------------------ la medición
def _parte(
    ops: Sequence[OpMin], desde: date, hasta: date, referencia: Sequence[OpMin] | None = None
) -> dict:
    """Lo que dio un periodo, con los nombres que espera `banco.calificar`.

    `anual`: la suma de los R por año, que es el % al año arriesgando el 1 % de
    la cuenta en cada operación (sin componer). Con `referencia` (las compras a
    cualquier hora), la `t` es la de la diferencia con ella, como la ventaja
    sobre la deriva del banco.
    """
    anios = max((hasta - desde).days / 365.25, 1 / 365.25)
    n = len(ops)
    if not n:
        return {"operaciones": 0, "aciertos": None, "media_r": 0.0, "media_r_bruta": 0.0, "t": 0.0,
                "anual": 0.0, "suma_r": 0.0, "ic": (0.0, 0.0), "riesgo_usd": None, "motivos": {},
                "por_anio": 0.0}  # fmt: skip
    rs = [o.r for o in ops]
    media = statistics.fmean(rs)
    de = statistics.stdev(rs) if n > 1 else 0.0
    error = de / math.sqrt(n) if n > 1 else 0.0
    t = media / error if error > 0 else 0.0
    extra = {}
    if referencia:
        ref = [o.r for o in referencia]
        media_ref = statistics.fmean(ref)
        error_ref = statistics.stdev(ref) / math.sqrt(len(ref)) if len(ref) > 1 else 0.0
        junto = math.hypot(error, error_ref)
        t = (media - media_ref) / junto if junto > 0 else 0.0
        extra = {"media_r_referencia": media_ref, "operaciones_referencia": len(ref)}
    return {
        **extra,
        "operaciones": n,
        "aciertos": 100.0 * sum(x > 0 for x in rs) / n,
        "media_r": media,
        "media_r_bruta": statistics.fmean(o.r_bruto for o in ops),
        "t": t,
        "anual": sum(rs) / anios,
        "suma_r": sum(rs),
        "ic": (media - 1.96 * error, media + 1.96 * error),
        "riesgo_usd": statistics.median(o.riesgo for o in ops),
        "motivos": dict(Counter(o.motivo for o in ops)),
        "por_anio": n / anios,
    }


def fila(
    id_: str,
    familia: str,
    descripcion: str,
    ops: Sequence[OpMin],
    m: Minutos,
    referencia: Sequence[OpMin] | None = None,
) -> dict:
    """Una variante con su prueba (hasta 2019) y su comprobación (desde 2020)."""
    p0, p1 = banco.PRUEBA
    c0 = banco.COMPROBACION[0]

    def antes(lista):
        return [o for o in lista if o.fecha <= p1]

    def despues(lista):
        return [o for o in lista if o.fecha >= c0]

    ref = referencia or []
    return {
        "id": id_,
        "familia": familia,
        "descripcion": descripcion,
        "prueba": _parte(antes(ops), max(m.desde, p0), min(m.hasta, p1), antes(ref) or None),
        "comprobacion": _parte(despues(ops), max(m.desde, c0), m.hasta, despues(ref) or None),
        "operaciones": list(ops),
    }


Regla = ReglasICT | ReglasFibo | ReglasCaida

#: Los tres videos, con el nombre corto que usa `--solo`.
FAMILIAS = {
    "ict": "La mejor estrategia de trading con ICT en el oro (franja de 20 a 22 h)",
    "fibo": "Cómo hacer scalping para ganar en el oro (Fibonacci 61,8 %)",
    "caida": "Manual del trader uniactivo XAUUSD (compra tras una caída rápida)",
}


def variantes(solo: str | None = None) -> list[Regla]:
    """Las lecturas que se prueban: 12 del video de ICT, 6 del de scalping y 6 del curso largo.

    Son varias porque los videos no dicen cuántas velas hacen un «máximo», cuál
    de las entradas usar ni cuánto es «caer demasiado rápido». Todas cuentan
    para la corrección.
    """
    grupos: dict[str, list[Regla]] = {
        "ict": [ReglasICT(forma=f, n15=a, m1=b) for f in (1, 2) for a in (1, 2, 3) for b in (2, 3)],
        "fibo": [ReglasFibo(n=n, stop=s) for n in (3, 5, 10) for s in ("mecha", "impulso")],
        "caida": [ReglasCaida(horas=h, caida_atr=x) for h in (24, 120) for x in (1.5, 2.0, 3.0)],
    }
    if solo:
        return list(grupos[solo])
    return [r for lista in grupos.values() for r in lista]


def familia_de(r: Regla) -> str:
    if isinstance(r, ReglasICT):
        return "ict"
    return "fibo" if isinstance(r, ReglasFibo) else "caida"


def correr(
    m1: Minutos,
    reglas: Sequence[Regla],
    costo: float = COSTO,
    avisar: Callable[[str], None] = lambda _texto: None,
    swap_anual_pct: float = 2.0,
) -> list[dict]:
    """Todas las variantes sobre una serie de minutos."""
    m15 = juntar(m1, 15) if any(isinstance(r, ReglasICT) for r in reglas) else None
    m60 = atr = None
    referencias: dict[tuple, list[OpMin]] = {}
    if any(isinstance(r, ReglasCaida) for r in reglas):
        m60, atr = juntar(m1, 60), atr_por_sesion(m1)
    filas = []
    for k, r in enumerate(reglas, 1):
        avisar(f"  {k} de {len(reglas)}: {r.id}…")
        referencia = None
        if isinstance(r, ReglasICT):
            ops = ict_franja(m1, m15, r, costo)
        elif isinstance(r, ReglasFibo):
            ops = fibo_618(m1, r, costo)
        else:
            ops = caida_rapida(m1, m60, atr, r, costo, swap_anual_pct)
            forma = (r.stop_atr, r.objetivo_r, r.horas_max)
            if forma not in referencias:
                referencias[forma] = comprar_a_cualquier_hora(
                    m1, m60, atr, r, costo=costo, swap_anual_pct=swap_anual_pct
                )
            referencia = referencias[forma]
        filas.append(fila(r.id, familia_de(r), r.descripcion, ops, m1, referencia))
    return filas


def medir(
    m1: Minutos,
    costo: float = COSTO,
    series_al_azar: int = 3,
    solo: str | None = None,
    avisar: Callable[[str], None] = lambda _texto: None,
    swap_anual_pct: float = 2.0,
) -> dict:
    """Las variantes con los datos reales, la calificación del banco y lo mismo al azar."""
    reglas = variantes(solo)
    avisar(f"Midiendo {len(reglas)} lecturas de los videos con los datos reales…")
    filas = correr(m1, reglas, costo, avisar, swap_anual_pct)
    resumen = banco.calificar(filas)
    # Las barajadas son para las reglas de 1 y 15 minutos; la de la caída se compara
    # con las compras a cualquier hora (ver `comprar_a_cualquier_hora`).
    barajables = [r for r in reglas if not isinstance(r, ReglasCaida)]
    azar = []
    for semilla in range(1, series_al_azar + 1 if barajables else 1):
        avisar(f"Serie barajada {semilla} de {series_al_azar} (lo que da la suerte)…")
        filas_azar = correr(barajar(m1, semilla), barajables, costo, avisar, swap_anual_pct)
        cal = banco.calificar(filas_azar)
        azar.append({**cal, "semilla": semilla, "filas": filas_azar})
    return {
        "filas": filas,
        "resumen": resumen,
        "azar": azar,
        "costo": costo,
        "swap": swap_anual_pct,
        "velas": len(m1),
        "paso": m1.paso,
        "desde": m1.desde,
        "hasta": m1.hasta,
        "origen": m1.origen,
        "avisos": list(m1.avisos),
    }
