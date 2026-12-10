"""El mapa del script «Oro PRO», copiado en Python: el banco de pruebas del script (04-12-2026).

Yesid, 04-12-2026: «si le subo mil fotos me va a abrir mil PR con mil SCRITP […] la idea es hacer algo que pase
pruebas que con un solo scritp ya estemos seguros de que va a funcionar». Hasta ese día, cada captura de
TradingView traía un arreglo, y cada arreglo, un script nuevo. Con esta copia, el mapa se revisa en todos los
minutos de semanas de velas reales antes de entregar un script: lo que una foto mostraría, el banco lo ve antes.

Copia renglón por renglón la sección 7 de ``oro_pro_estrategia.pine`` (el mapa y el tablero «Ahora»), con los
ajustes de fábrica. Las operaciones de la estrategia salen de ``replica.py`` y la regla Ruptura de ``ruptura.py``.
Usa las horas de TradingView en Tickmill:

- la sesión va de las 18:02 a las 16:57 de Nueva York, de domingo a viernes (la última vela es la de las 16:56);
- las velas de 15 minutos y de 1 hora empiezan con la sesión: las de 1 hora van del minuto 2 al minuto 2
  (captura de las 16:21 del 04-12; guía del bot, sección 19);
- la vela del día es la sesión entera.

Lo que no copia:

- el saldo de la estrategia, que sale de toda la historia que tenga cargada el gráfico: se le da (``saldo``) y
  solo cambia el lote;
- los píxeles: TradingView no dice cuánto mide una etiqueta. El largo que cabe entre la última vela y el tablero
  «Ahora» se midió en la captura de las 16:21 del 04-12 (``LARGO_ETIQUETA``);
- las ayudas largas que salen al pasar el mouse. Sí copia lo que se le suma a una etiqueta cuando se le junta otra
  («Aquí también: …»), porque ahí va lo que no cupo.

Los tiempos van en segundos de la hora de Nueva York contados como si fueran UTC, como en ``ruptura.py``. No
predice el precio ni da órdenes: dice qué dibujaría el script. No es una recomendación (G-47).

Desde el 09-12-2026 copia también las noticias (sección 7.8 del script): las fechas oficiales de la Fed y del BLS,
el renglón de la próxima noticia del tablero «Ahora» y la frase «Ahora: …» de arriba del tablero. Yesid, 09-12:
«si agregue el renglon de noticias y la frase».
"""

from __future__ import annotations

import gzip
import math
from bisect import bisect_left
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from mercados.oro import ruptura as RUP
from mercados.oro.tradingview import cono as C
from mercados.oro.tradingview import replica as R

NY = ZoneInfo("America/New_York")
NAN = math.nan

# ───────────────────────────── La sesión de Tickmill en TradingView ─────────────────────────────
ABRE = 18 * 3600 + 2 * 60  # 18:02 de Nueva York
CIERRA = 16 * 3600 + 57 * 60  # 16:57: la última vela es la de las 16:56
LARGO_SESION = 24 * 3600 - (ABRE - CIERRA)  # de las 18:02 a las 16:57 del otro día
DESFASE = 120  # las velas de 15 minutos y de 1 hora empiezan en el minuto 2

# ───────────────────────────── Lo que el script fija ─────────────────────────────
VELAS_VISTA = 120
VELAS_CONO = 120
MINTICK = 0.01  # XAUUSD en Tickmill: dos decimales
TICKER = "XAUUSD"

#: Los caracteres de una etiqueta de la columna que caben entre la última vela y el tablero «Ahora» (captura de las
#: 16:21 del 04-12: de «Compra posible > 3.786,85 · 0,35 lote · frenada ahora», de 53, se leían 46). El script
#: tiene la misma constante: con el tablero a la vista, una etiqueta no se alarga más que esto al juntarle otra.
LARGO_ETIQUETA = 46
#: El valor más largo del tablero «Ahora» en esa misma captura («Compra si cierra arriba de 3.786,85 (a 1,81 USD)»).
#: Ningún renglón del tablero pasa de aquí: si se ensanchara, le quitaría a las etiquetas lo mismo que crece.
ANCHO_TABLERO = 48

#: Los niveles del día: su nombre completo y el corto, que va con el tablero «Ahora» a la vista (banco de pruebas,
#: 04-12: con los completos, dos niveles juntos ya pasaban de los 46 caracteres).
NIVELES_DEL_DIA = {
    "Máx. de ayer": "Máx. ayer",
    "Mín. de ayer": "Mín. ayer",
    "Cierre de ayer": "Cierre ayer",
    "Apertura de hoy": "Apertura hoy",
    "Máx. de la noche": "Máx. noche",
    "Mín. de la noche": "Mín. noche",
}


@dataclass(frozen=True)
class Ajustes:
    """Los ajustes del script que usa el mapa, con sus valores de fábrica (los mismos del .pine)."""

    ver_plan_pro: bool = True
    ver_plan_rup: bool = True
    ver_noche: bool = True
    ver_dia: bool = True
    ver_cono: bool = True
    ver_noticias: bool = True
    ver_ahora: bool = True
    riesgo_pct: float = 1.0
    onzas_por_lote: float = 100.0
    lote_minimo: float = 0.01
    #: El saldo de la estrategia (``strategy.equity``). En el Probador de Yesid el capital es 7.000 USD (G-65).
    saldo: float = 7000.0
    estrategia: R.Parametros = R.Parametros()


# ───────────────────────────── Ayudas: horas y números como los escribe el script ─────────────────────────────


def _fecha(t: int) -> datetime:
    return datetime.fromtimestamp(t, UTC)


def dia_pine(t: int) -> int:
    """``dayofweek`` de Pine: 1 domingo, 2 lunes … 6 viernes, 7 sábado."""
    return (_fecha(t).weekday() + 1) % 7 + 1


def en_sesion(t: int) -> bool:
    """¿TradingView muestra la vela de 1 minuto que abre en t? De domingo 18:02 a viernes 16:56."""
    d = _fecha(t)
    m = d.hour * 3600 + d.minute * 60
    if d.weekday() == 5:
        return False
    if d.weekday() == 6:
        return m >= ABRE
    if d.weekday() == 4:
        return m < CIERRA
    return m < CIERRA or m >= ABRE


def inicio_sesion(t: int) -> int:
    """Las 18:02 en que empezó la sesión de la vela t (la vela del día de TradingView)."""
    return t - (t - ABRE) % 86400


def hora_tradingview(t: int) -> int:
    """``time("60")``: la apertura de la vela de 1 hora de t, del minuto 2 al minuto 2."""
    return (t - DESFASE) // 3600 * 3600 + DESFASE


def hhmm(t: int) -> str:
    """``str.format_time(t, "HH:mm", NY)``."""
    return _fecha(t).strftime("%H:%M")


def dd_mm(t: int) -> str:
    """``str.format_time(t, "dd-MM", NY)``."""
    return _fecha(t).strftime("%d-%m")


def dd_mm_aaaa(t: int) -> str:
    """``str.format_time(t, "dd-MM-yyyy", NY)``."""
    return _fecha(t).strftime("%d-%m-%Y")


def _redondear(x: float, decimales: int) -> float:
    """``math.round`` de Pine: la mitad sube."""
    base = 10**decimales
    return math.floor(x * base + 0.5) / base


def numero(x: float, decimales: int) -> str:
    """La función ``numero()`` del script: 3.786,85 (punto de miles, coma decimal, «—» si no hay)."""
    if x is None or math.isnan(x):
        return "—"
    v = _redondear(abs(x), decimales)
    entero = math.floor(v)
    s_entero = str(entero)
    largo = len(s_entero)
    con_puntos = ""
    for i in range(largo):
        con_puntos += s_entero[i]
        faltan = largo - 1 - i
        if faltan > 0 and faltan % 3 == 0:
            con_puntos += "."
    s_decimales = ""
    if decimales > 0:
        base = 10**decimales
        fraccion = int(math.floor((v - entero) * base + 0.5))
        s_decimales = "," + str(fraccion + base)[1:]
    return ("−" if x < 0 else "") + con_puntos + s_decimales


def horas_y_minutos(minutos: int) -> str:
    """``horasYMinutos()`` del script: «2 h 39 min» o «39 min»."""
    h = minutos // 60
    m = minutos - h * 60
    return (f"{h} h " if h > 0 else "") + f"{m} min"


def _nan(x: float | None) -> bool:
    return x is None or math.isnan(x)


def _maximo_movil(x: Sequence[float], n: int) -> list[float]:
    """``ta.highest(x, n)`` sin contar los NaN (NaN si la ventana no tiene ninguno)."""
    out, cola = [NAN] * len(x), deque()
    for k, v in enumerate(x):
        if not math.isnan(v):
            while cola and x[cola[-1]] <= v:
                cola.pop()
            cola.append(k)
        while cola and cola[0] <= k - n:
            cola.popleft()
        if cola:
            out[k] = x[cola[0]]
    return out


def _minimo_movil(x: Sequence[float], n: int) -> list[float]:
    return [-v for v in _maximo_movil([-v for v in x], n)]


# ───────────────────────────── Las noticias (sección 7.8 del script, 09-12-2026) ─────────────────────────────

FED, IPC, EMPLEO = 1, 2, 3
#: Los minutos que el tablero sigue hablando de una noticia que ya salió («Fed salió hace 7 min»).
VENTANA_NOTICIA = 60
#: Los caracteres de cada renglón de la frase «Ahora: …», que va arriba del tablero en una celda del ancho de las dos
#: columnas. Es lo angosto que el tablero ya tiene seguro en cualquier minuto: «Esta media hora» (15 caracteres) en la
#: columna de los nombres y, en la de los valores, el de ese renglón, que siempre mide 39 («se mueve 0,59 veces el
#: promedio del día»). Así la frase no ensancha el tablero ni le quita espacio a las etiquetas (``LARGO_ETIQUETA``).
#: Lo que no cabe en un renglón va en otro, debajo.
ANCHO_FRASE = 54
#: ``dayofweek`` de Pine menos 1: «dom» es el 1.
DIAS_CORTOS = ("dom", "lun", "mar", "mié", "jue", "vie", "sáb")
#: Las fechas oficiales, en hora de Nueva York: (cuál, año, mes, día, hora, minuto). Bajadas el 09-12-2026 de las
#: páginas oficiales:
#:
#: - la Reserva Federal (federalreserve.gov/monetarypolicy/fomccalendars.htm): la decisión sobre las tasas sale a
#:   las 14:00 del segundo día de cada reunión. Las de 2027 son tentativas hasta la reunión anterior, y a la de
#:   octubre de 2027 la Fed la llama «reunión de estrategia de política monetaria»;
#: - la Oficina de Estadísticas Laborales (bls.gov/schedule/news_release/cpi.htm y empsit.htm): el IPC y el informe
#:   de empleo salen a las 8:30.
#:
#: Empiezan con la Fed del 28-10-2026. Antes de esa fecha el tablero dice que no hay fechas cargadas, porque no se
#: sabe si antes hubo otra. El script tiene la misma lista, en los ``noticia(…)`` de su sección 7.8.
NOTICIAS: tuple[tuple[int, int, int, int, int, int], ...] = (
    (FED, 2026, 10, 28, 14, 0),
    (EMPLEO, 2026, 11, 6, 8, 30),
    (IPC, 2026, 11, 10, 8, 30),
    (EMPLEO, 2026, 12, 4, 8, 30),
    (FED, 2026, 12, 9, 14, 0),
    (IPC, 2026, 12, 10, 8, 30),
    (EMPLEO, 2027, 1, 8, 8, 30),
    (IPC, 2027, 1, 13, 8, 30),
    (FED, 2027, 1, 27, 14, 0),
    (EMPLEO, 2027, 2, 5, 8, 30),
    (IPC, 2027, 2, 11, 8, 30),
    (EMPLEO, 2027, 3, 5, 8, 30),
    (IPC, 2027, 3, 10, 8, 30),
    (FED, 2027, 3, 17, 14, 0),
    (EMPLEO, 2027, 4, 2, 8, 30),
    (IPC, 2027, 4, 13, 8, 30),
    (FED, 2027, 4, 28, 14, 0),
    (EMPLEO, 2027, 5, 7, 8, 30),
    (IPC, 2027, 5, 12, 8, 30),
    (EMPLEO, 2027, 6, 4, 8, 30),
    (FED, 2027, 6, 9, 14, 0),
    (IPC, 2027, 6, 10, 8, 30),
    (EMPLEO, 2027, 7, 2, 8, 30),
    (IPC, 2027, 7, 14, 8, 30),
    (FED, 2027, 7, 28, 14, 0),
    (EMPLEO, 2027, 8, 6, 8, 30),
    (IPC, 2027, 8, 11, 8, 30),
    (EMPLEO, 2027, 9, 3, 8, 30),
    (IPC, 2027, 9, 14, 8, 30),
    (FED, 2027, 9, 15, 14, 0),
    (EMPLEO, 2027, 10, 8, 8, 30),
    (IPC, 2027, 10, 14, 8, 30),
    (FED, 2027, 10, 27, 14, 0),
    (EMPLEO, 2027, 11, 5, 8, 30),
    (IPC, 2027, 11, 10, 8, 30),
    (FED, 2027, 11, 17, 14, 0),
    (EMPLEO, 2027, 12, 3, 8, 30),
    (IPC, 2027, 12, 10, 8, 30),
)
#: Las mismas, en orden, con su hora en segundos (la de Nueva York contada como UTC, como las velas): (hora, cuál).
_NOTICIAS_T: list[tuple[int, int]] = sorted(
    (int(datetime(a, me, d, h, mi, tzinfo=UTC).timestamp()), q) for q, a, me, d, h, mi in NOTICIAS
)
_TIEMPOS = [tn for tn, _ in _NOTICIAS_T]


def _nombre_noticia(q: int) -> str:
    """``nombreNoticia()`` del script: el nombre del renglón del tablero y de la línea del mapa."""
    return "Fed (tasas)" if q == FED else "IPC (inflación)" if q == IPC else "Empleo de EE. UU."


def _corto_noticia(q: int) -> str:
    """``cortoNoticia()``: el nombre corto, el de la frase «Ahora: …»."""
    return "Fed" if q == FED else "IPC" if q == IPC else "Empleo"


def noticia_del_tablero(t: int) -> int:
    """``noticiaAhora()``: de qué noticia habla el tablero con la vela t como la última (su lugar en ``_NOTICIAS_T``).

    La que salió hace menos de ``VENTANA_NOTICIA`` minutos, contados desde el cierre de la vela (el «ahora» del título
    del tablero), o si no, la próxima. -1 si no se sabe: antes de la primera fecha cargada (no se sabe si antes hubo
    otra) o después de la última.
    """
    ahora = t + 60
    if ahora <= _TIEMPOS[0]:
        return -1
    k = bisect_left(_TIEMPOS, ahora - VENTANA_NOTICIA * 60)
    return k if k < len(_TIEMPOS) else -1


def _minutos_a(t: int, k: int) -> int:
    """``minutosA()``: los minutos del cierre de la vela t a la noticia k (negativos si ya salió)."""
    return (_TIEMPOS[k] - (t + 60)) // 60


def _dias_hasta(t: int, tn: int) -> int:
    """``diasHasta()``: los días de calendario de Nueva York del cierre de la vela t a tn (0 hoy, 1 mañana)."""
    return tn // 86400 - (t + 60) // 86400


def noticias_de_hoy(t: int) -> list[tuple[int, int]]:
    """Las noticias del día del cierre de la vela t, las que el mapa marca con una línea en su hora: (hora, cuál)."""
    return [(tn, q) for tn, q in _NOTICIAS_T if _dias_hasta(t, tn) == 0]


def _fila_noticia(t: int) -> tuple[str, str]:
    """``filaNoticia()``: el renglón de la noticia del tablero «Ahora», con la vela t como la última.

    «Próxima noticia · IPC (inflación) mañana 08:30 · en 17 h 29 min»; a más de un día, «… vie 04-12 08:30 · en 4
    días». Durante la hora siguiente a la noticia: «Última noticia · Fed (tasas) salió 14:00 · hace 7 min».
    """
    k = noticia_del_tablero(t)
    if k < 0:
        if t + 60 <= _TIEMPOS[0]:
            return "Próxima noticia", "no hay fechas cargadas " + "antes del " + dd_mm_aaaa(
                _TIEMPOS[0]
            )
        return "Próxima noticia", "no hay fechas cargadas " + "después del " + dd_mm_aaaa(
            _TIEMPOS[-1]
        )
    tn, q = _NOTICIAS_T[k]
    mins = _minutos_a(t, k)
    if mins < 0:
        return (
            "Última noticia",
            _nombre_noticia(q) + " salió " + hhmm(tn) + " · hace " + horas_y_minutos(-mins),
        )
    dias = _dias_hasta(t, tn)
    if dias == 0:
        cuando = "hoy"
    elif dias == 1:
        cuando = "mañana"
    else:
        cuando = DIAS_CORTOS[dia_pine(tn) - 1] + " " + dd_mm(tn)
    falta = horas_y_minutos(mins) if dias <= 1 else str(dias) + " días"
    return "Próxima noticia", _nombre_noticia(q) + " " + cuando + " " + hhmm(tn) + " · en " + falta


def _noticia_en_frase(t: int) -> str:
    """``noticiaEnFrase()``: la noticia en la frase «Ahora: …» si sale en la próxima hora, hoy o mañana, o si salió hace
    menos de una hora («Fed salió hace 7 min», «IPC en 25 min», «Empleo mañana 08:30»). Si no, nada."""
    k = noticia_del_tablero(t)
    if k < 0:
        return ""
    tn, q = _NOTICIAS_T[k]
    mins = _minutos_a(t, k)
    dias = _dias_hasta(t, tn)
    if mins < 0:
        return _corto_noticia(q) + " salió hace " + horas_y_minutos(-mins)
    if mins <= VENTANA_NOTICIA:
        return _corto_noticia(q) + " en " + horas_y_minutos(mins)
    if dias == 0:
        return _corto_noticia(q) + " hoy " + hhmm(tn)
    if dias == 1:
        return _corto_noticia(q) + " mañana " + hhmm(tn)
    return ""


def _en_noche_regla(dia: int, minuto: int) -> bool:
    """``enNocheRegla``: la regla Noche compra a las 19:00 de lunes a jueves y vende a las 3:00."""
    return (minuto >= 19 * 60 and 2 <= dia <= 5) or (minuto < 3 * 60 and 3 <= dia <= 6)


def _proxima_noche(dia: int, minuto: int) -> str:
    """``proximaNoche()``: lo que la frase dice de la Noche que viene (de lunes a jueves, de las 3:00 a las 19:00)."""
    return "Noche a las 19:00" if 2 <= dia <= 5 and 3 * 60 <= minuto < 19 * 60 else ""


# ───────────────────────────── La regla Ruptura en las velas de 1 hora ─────────────────────────────


@dataclass(frozen=True)
class EstadoRuptura:
    """Lo que ``rupturaH1()`` del script sabe al cierre de una vela de 1 hora."""

    nivel: float = NAN  # la orden pendiente
    atr_o: float = NAN  # el ATR de la orden
    edad: int = 0
    en_curso: int = -1  # velas que lleva la compra (-1: no hay)
    precio_ent: float = NAN
    atr_corto: bool = False
    stop_r: float = NAN
    salida: float = NAN
    motivo: str = ""
    hace_salida: int = -1
    resultado_r: float = NAN


SIN_RUPTURA = EstadoRuptura()


def ruptura_h1(hs: RUP.Horas) -> list[EstadoRuptura]:
    """``rupturaH1()`` del script, vela por vela: el estado al cierre de cada vela de 1 hora."""
    p = RUP.Parametros()
    vw = RUP.vwap(hs, p.vwap_velas, False)
    a200 = R.atr(hs.h, hs.lo, hs.c, p.atr_largo)
    a50 = R.atr(hs.h, hs.lo, hs.c, 50)
    nivel = atr_o = precio_ent = stop_ini = stop_r = salida = resultado_r = NAN
    atr_corto, edad, en_curso, motivo, hace = False, 0, -1, "", -1
    estados: list[EstadoRuptura] = []
    for k in range(len(hs.t)):
        cae = k >= 2 and vw[k] < vw[k - 1] and vw[k - 1] < vw[k - 2]
        maxi = max(hs.h[k - p.maximo_velas + 1 : k + 1]) if k >= p.maximo_velas - 1 else NAN
        viernes = RUP._viernes_tarde(hs.t[k], p.hora_viernes)
        if hace >= 0:
            hace += 1
        sale, precio_sal, por_que = False, NAN, ""
        if en_curso >= 0:
            en_curso += 1
            if viernes:
                sale, precio_sal, por_que = True, hs.o[k], "el viernes"
            elif en_curso >= p.velas_maximas:
                sale, precio_sal, por_que = True, hs.o[k], "a las 5 velas"
            else:
                if hs.o[k] > precio_ent and hs.o[k] - p.trailing_usd > stop_r:
                    stop_r = hs.o[k] - p.trailing_usd
                if hs.o[k] <= stop_r:
                    sale, precio_sal, por_que = True, hs.o[k], "en el stop"
                elif hs.lo[k] <= stop_r:
                    sale, precio_sal, por_que = True, stop_r, "en el stop"
        elif not math.isnan(nivel):
            edad += 1
            if hs.h[k] >= nivel and not viernes:
                en_curso = 0
                precio_ent = max(nivel, hs.o[k])
                stop_ini = precio_ent - p.atr_mult * atr_o
                stop_r = stop_ini
                nivel = NAN
                if hs.c[k] <= stop_r:
                    sale, precio_sal, por_que = True, stop_r, "en el stop"
            elif edad >= p.validez_velas:
                nivel = NAN
        if sale:
            en_curso = -1
            salida, motivo, hace = precio_sal, por_que, 0
            resultado_r = (precio_sal - precio_ent) / (precio_ent - stop_ini)
        if en_curso < 0 and cae and (a200[k] > 0 or a50[k] > 0):
            nivel = maxi
            atr_o = a200[k] if a200[k] > 0 else a50[k]
            atr_corto = not a200[k] > 0
            edad = 0
        estados.append(
            EstadoRuptura(
                nivel,
                atr_o,
                edad,
                en_curso,
                precio_ent,
                atr_corto,
                stop_r,
                salida,
                motivo,
                hace,
                resultado_r,
            )
        )
    return estados


# ───────────────────────────── El gráfico: lo que el script calcula en cada vela ─────────────────────────────


@dataclass
class Grafico:
    """Las velas de 1 minuto de TradingView (en orden) y lo que el script calcula en cada una."""

    t: list[int]
    o: list[float]
    h: list[float]
    lo: list[float]
    c: list[float]
    aj: Ajustes
    dia: list[int] = field(default_factory=list)  # dayofweek de Pine
    minuto: list[int] = field(default_factory=list)  # minuto del día en Nueva York
    sesion: list[int] = field(default_factory=list)  # las 18:02 en que empezó su sesión
    atr: list[float] = field(default_factory=list)
    st_linea: list[float] = field(default_factory=list)
    st_dir: list[int] = field(default_factory=list)
    ema_t: list[float] = field(default_factory=list)
    rsi: list[float] = field(default_factory=list)
    adx: list[float] = field(default_factory=list)
    htf_c: list[float] = field(default_factory=list)
    htf_m: list[float] = field(default_factory=list)
    en_horario: list[bool] = field(default_factory=list)
    lado: list[int] = field(default_factory=list)
    entrada: list[float] = field(default_factory=list)
    alto_velas: list[float] = field(default_factory=list)
    sep: list[float] = field(default_factory=list)
    base_cono: list[float] = field(default_factory=list)
    ayer: list[tuple[float, float, float]] = field(default_factory=list)  # máximo, mínimo y cierre
    hoy: list[tuple[float, int | None]] = field(default_factory=list)  # apertura de hoy y su vela
    noche: list[tuple[float, float, int | None]] = field(
        default_factory=list
    )  # máx, mín y desde cuándo
    rup: list[dict] = field(default_factory=list)  # la Ruptura en la hora que corre (sección 7.3)
    horas: RUP.Horas | None = None
    estados_h1: list[EstadoRuptura] = field(default_factory=list)
    hora_de: list[int] = field(default_factory=list)  # a qué vela de 1 hora pertenece cada minuto


def velas_tradingview(
    filas: Sequence[Sequence[float]], ajuste: float = 0.03
) -> tuple[list[int], list[float], list[float], list[float], list[float]]:
    """De velas de 1 minuto de Dukascopy ([ms UTC, apertura, máximo, mínimo, cierre, …]) a las de TradingView.

    Pasa la hora a la de Nueva York (en segundos, contada como UTC), deja solo las velas de la sesión de Tickmill
    y le suma al precio la diferencia con el bid de Dukascopy (en las capturas del 02-12 al 04-12, de 0,03 a 0,20).
    """
    t, o, h, lo, c = [], [], [], [], []
    for fila in filas:
        utc = datetime.fromtimestamp(fila[0] / 1000, UTC)
        local = utc.astimezone(NY)
        t_ny = int(local.replace(tzinfo=UTC).timestamp())
        if not en_sesion(t_ny):
            continue
        t.append(t_ny)
        o.append(fila[1] + ajuste)
        h.append(fila[2] + ajuste)
        lo.append(fila[3] + ajuste)
        c.append(fila[4] + ajuste)
    return t, o, h, lo, c


def guardar_velas(filas: Sequence[Sequence[float]], ruta: str | Path, nota: str) -> None:
    """Guarda velas de 1 minuto ([ms UTC, apertura, máximo, mínimo, cierre, …]) en un .txt.gz chico, para el banco.

    Precios con 3 decimales, como los de Dukascopy, en milésimas y como diferencias: el primer renglón de datos es el
    milisegundo y la apertura de la primera vela; cada renglón siguiente, los minutos desde la vela anterior, la
    apertura menos el cierre anterior, el máximo menos la apertura, la apertura menos el mínimo y el cierre menos la
    apertura. 5 semanas caben en unos 280 KB. ``leer_velas`` las devuelve iguales.
    """
    renglones = [f"# {linea}" for linea in nota.splitlines()]
    t0, o0 = int(filas[0][0]), round(filas[0][1] * 1000)
    renglones.append(f"{t0},{o0}")
    t_previo, c_previo = t0, o0
    for fila in filas:
        o, h, lo, c = (round(x * 1000) for x in fila[1:5])
        renglones.append(
            f"{(int(fila[0]) - t_previo) // 60000},{o - c_previo},{h - o},{o - lo},{c - o}"
        )
        t_previo, c_previo = int(fila[0]), c
    with gzip.open(ruta, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write("\n".join(renglones) + "\n")


def leer_velas(ruta: str | Path) -> list[list[float]]:
    """Las velas que guardó ``guardar_velas``: [ms UTC, apertura, máximo, mínimo, cierre]."""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        datos = [r for r in f.read().splitlines() if r and not r.startswith("#")]
    t, c = (int(x) for x in datos[0].split(","))
    filas: list[list[float]] = []
    for renglon in datos[1:]:
        minutos, d_o, d_h, d_lo, d_c = (int(x) for x in renglon.split(","))
        t += minutos * 60000
        o = c + d_o
        c = o + d_c
        filas.append([t, o / 1000, (o + d_h) / 1000, (o - d_lo) / 1000, c / 1000])
    return filas


def preparar(
    t: Sequence[int],
    o: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    aj: Ajustes = Ajustes(),
) -> Grafico:
    """Calcula, vela por vela, todo lo que el script usa para el mapa (en el mismo orden del script)."""
    g = Grafico(list(t), list(o), list(h), list(lo), list(c), aj)
    n = len(g.c)
    p = aj.estrategia
    g.dia = [dia_pine(x) for x in g.t]
    g.minuto = [(x % 86400) // 60 for x in g.t]
    g.sesion = [inicio_sesion(x) for x in g.t]
    t_desf = [x - DESFASE for x in g.t]

    # Indicadores y operaciones de la estrategia (secciones 1 a 4 del script).
    g.atr = R.atr(g.h, g.lo, g.c, p.atr_largo)
    g.st_linea, g.st_dir = R.supertrend(g.h, g.lo, g.c, p.st_factor, p.st_atr)
    g.ema_t = R.ema(g.c, p.ema_tendencia)
    g.rsi = R.rsi(g.c, 14)
    g.adx = R.adx(g.h, g.lo, g.c, 14, 14)
    g.htf_c, g.htf_m = R.temporalidad_mayor(t_desf, g.c, p.htf_minutos, p.htf_ema)
    compra, venta, atr_stop, g.en_horario = R.senales(t_desf, g.minuto, g.o, g.h, g.lo, g.c, p)
    estado: list[tuple[int, float]] = []
    R.simular(g.o, g.h, g.lo, g.c, compra, venta, atr_stop, g.en_horario, p, estado=estado)
    g.lado = [e[0] for e in estado]
    g.entrada = [e[1] for e in estado]

    # 7.6: el alto de la vista y la separación de las etiquetas.
    g.alto_velas = _maximo_movil(g.h, VELAS_VISTA)
    alto_ema, alto_st = _maximo_movil(g.ema_t, VELAS_VISTA), _maximo_movil(g.st_linea, VELAS_VISTA)
    bajo_velas = _minimo_movil(g.lo, VELAS_VISTA)
    bajo_ema, bajo_st = _minimo_movil(g.ema_t, VELAS_VISTA), _minimo_movil(g.st_linea, VELAS_VISTA)
    for i in range(n):
        alto = max(g.alto_velas[i], _o(alto_ema[i], g.h[i]), _o(alto_st[i], g.h[i]))
        bajo = min(bajo_velas[i], _o(bajo_ema[i], g.lo[i]), _o(bajo_st[i], g.lo[i]))
        g.sep.append(0.035 * (alto - bajo))

    # 7.5: la base del cono (el movimiento de cada minuto sin el efecto de la hora, en 120 velas).
    mov: list[float] = []
    previo = NAN
    for i in range(n):
        crudo = (
            abs(math.log(g.c[i] / g.c[i - 1])) / C.factor(g.minuto[i])
            if i > 0 and g.c[i - 1] > 0
            else NAN
        )
        seguido = i > 0 and g.t[i] - g.t[i - 1] == 60
        previo = crudo if seguido and not math.isnan(crudo) else previo
        mov.append(previo)
    suma, nan_en_ventana = 0.0, 0
    for i in range(n):
        if math.isnan(mov[i]):
            nan_en_ventana += 1
        else:
            suma += mov[i]
        if i >= VELAS_CONO:
            viejo = mov[i - VELAS_CONO]
            if math.isnan(viejo):
                nan_en_ventana -= 1
            else:
                suma -= viejo
        lleno = i >= VELAS_CONO - 1
        g.base_cono.append(suma / VELAS_CONO if lleno and nan_en_ventana == 0 else NAN)

    # 7.4: ayer, la apertura de hoy y la noche.
    sesiones: dict[int, list[float]] = {}
    for i in range(n):
        s = sesiones.setdefault(g.sesion[i], [g.h[i], g.lo[i], g.c[i]])
        s[0], s[1], s[2] = max(s[0], g.h[i]), min(s[1], g.lo[i]), g.c[i]
    orden = sorted(sesiones)
    anterior = {s: sesiones[orden[k - 1]] if k else None for k, s in enumerate(orden)}
    hoy_apertura, hoy_inicio = NAN, None
    noche_max = noche_min = NAN
    noche_inicio: int | None = None
    franja_previa = False
    for i in range(n):
        a = anterior[g.sesion[i]]
        g.ayer.append((a[0], a[1], a[2]) if a else (NAN, NAN, NAN))
        if i == 0 or g.sesion[i] != g.sesion[i - 1]:
            hoy_apertura, hoy_inicio = g.o[i], g.t[i]
        g.hoy.append((hoy_apertura, hoy_inicio))
        franja = g.minuto[i] >= 19 * 60 or g.minuto[i] < 3 * 60
        if franja and not franja_previa:
            noche_max, noche_min, noche_inicio = g.h[i], g.lo[i], g.t[i]
        elif franja:
            noche_max, noche_min = max(noche_max, g.h[i]), min(noche_min, g.lo[i])
        franja_previa = franja
        g.noche.append((noche_max, noche_min, noche_inicio))

    # 7.3: la Ruptura al cierre de cada vela de 1 hora y en la hora que corre.
    g.horas = RUP.velas_de_una_hora(t_desf, g.o, g.h, g.lo, g.c)
    g.estados_h1 = ruptura_h1(g.horas)
    for k in range(len(g.horas.t)):
        g.hora_de.extend([k] * (g.horas.hasta[k] - g.horas.desde[k]))
    _hora_que_corre(g)
    return g


def _o(x: float, si_no: float) -> float:
    """``nz(x, si_no)``."""
    return si_no if math.isnan(x) else x


def _es_viernes_tarde(hora: int) -> bool:
    """``rupViernes``: la vela de 1 hora es la última del viernes (la de las 16:02 en Tickmill)."""
    return dia_pine(hora) == 6 and (hora % 86400) // 3600 >= 16


def _hora_que_corre(g: Grafico) -> None:
    """La Ruptura en la hora que corre (sección 7.3, desde «La hora que corre»), minuto a minuto."""
    alto_hora = abre_hora = NAN
    toque: int | None = None
    fuera, fuera_t = False, None
    vista_ent = vista_stop = vista_r = NAN
    vista_t: int | None = None
    sal_hora, sal_t, sal_por = NAN, None, ""
    for i in range(len(g.c)):
        k = g.hora_de[i]
        r = g.estados_h1[k - 1] if k > 0 else SIN_RUPTURA
        hora = hora_tradingview(g.t[i])
        nueva = i == 0 or hora != hora_tradingview(g.t[i - 1])
        viernes = _es_viernes_tarde(hora)
        if nueva or math.isnan(alto_hora):
            alto_hora, abre_hora = g.h[i], g.o[i]
        else:
            alto_hora = max(alto_hora, g.h[i])
        tocada = not math.isnan(r.nivel) and r.atr_o > 0 and alto_hora >= r.nivel and not viernes
        ent_hora = max(r.nivel, abre_hora) if tocada else NAN
        stop_hora = ent_hora - 1.1 * r.atr_o if tocada else NAN
        if not tocada:
            toque, fuera, fuera_t = None, False, None
        elif toque is None or nueva:
            toque, fuera = g.t[i], g.c[i] <= stop_hora
            fuera_t = g.t[i] if fuera else None
            vista_ent = NAN  # una compra nueva: la salida que se vio antes ya no cuenta
        elif not fuera:
            fuera = g.lo[i] <= stop_hora
            fuera_t = g.t[i] if fuera else None
        if fuera:
            vista_ent, vista_stop, vista_t = ent_hora, stop_hora, fuera_t
            vista_r = (stop_hora - ent_hora) / (1.1 * r.atr_o)
        # La compra que se vio salir en el stop en la hora del toque, y que la regla de 1 hora sigue dando por
        # comprada (o da por salida después, a otro precio) porque esa hora cerró arriba del stop.
        reciente = 0 <= r.hace_salida <= 3 and not math.isnan(r.salida)
        sigue_regla = r.en_curso >= 0 and not math.isnan(r.precio_ent)
        ya_salio = not tocada and not math.isnan(vista_ent) and (sigue_regla or reciente)
        sigue = sigue_regla and not ya_salio
        if not sigue:
            stop_sube = NAN
        elif abre_hora > r.precio_ent and abre_hora - 0.8 > r.stop_r:
            stop_sube = abre_hora - 0.8
        else:
            stop_sube = r.stop_r
        if nueva or not sigue:
            sal_hora, sal_t, sal_por = NAN, None, ""
        if sigue and math.isnan(sal_hora):
            if viernes or r.en_curso + 1 >= 5 or abre_hora <= stop_sube:
                sal_hora, sal_t = abre_hora, hora
                sal_por = (
                    "el viernes"
                    if viernes
                    else "a las 5 velas"
                    if r.en_curso + 1 >= 5
                    else "en el stop"
                )
            elif g.lo[i] <= stop_sube:
                sal_hora, sal_t, sal_por = stop_sube, g.t[i], "en el stop"
        salio = sigue and not math.isnan(sal_hora)
        r_hora = (sal_hora - r.precio_ent) / (1.1 * r.atr_o) if salio and r.atr_o > 0 else NAN
        g.rup.append(
            {
                "estado": r,
                "hora": hora,
                "viernes": viernes,
                "tocada": tocada,
                "ent_hora": ent_hora,
                "stop_hora": stop_hora,
                "toque": toque,
                "fuera": fuera,
                "fuera_t": fuera_t,
                "sigue": sigue,
                "stop_sube": stop_sube,
                "salio": salio,
                "sal_hora": sal_hora,
                "sal_t": sal_t,
                "sal_por": sal_por,
                "r_hora": r_hora,
                "ya_salio": ya_salio,
                "vista_ent": vista_ent,
                "vista_stop": vista_stop,
                "vista_t": vista_t,
                "vista_r": vista_r,
            }
        )


# ───────────────────────────── Lo que se dibuja en la última vela ─────────────────────────────


@dataclass
class Etiqueta:
    """Una etiqueta del mapa. En la columna junto a la última vela, ``y`` es donde quedó y ``precios`` los de los
    textos que se leen en ella (más de uno si se le juntó otra). ``ocultos``: los textos que se le juntaron y no se
    leen completos (no cabían): están en ``ayuda``, lo que sale al pasar el mouse."""

    texto: str
    y: float
    donde: str  # "columna", "encima" (la Ruptura, encima de su línea) o "hora" (Noche, noticias y punta del cono)
    precios: list[float] = field(default_factory=list)
    ayuda: str = ""
    ocultos: list[str] = field(default_factory=list)


@dataclass
class Mapa:
    """Lo que dibuja el script con la vela i como última."""

    i: int
    sep: float
    etiquetas: list[Etiqueta] = field(default_factory=list)
    lineas: list[float] = field(default_factory=list)
    cono: list[tuple[int, float]] = field(default_factory=list)  # la línea de arriba del 68 %
    ultima_vela: int | None = None
    tablero: list[tuple[str, str]] = field(
        default_factory=list
    )  # (nombre, valor) de los renglones 2 a 13
    #: La frase «Ahora: …» del renglón 1 del tablero (con «\n» si va en dos renglones). Vacía sin el tablero.
    frase: str = ""

    @property
    def columna(self) -> list[Etiqueta]:
        return [e for e in self.etiquetas if e.donde == "columna"]


def _frenos(g: Grafico, i: int, d: int, precio: float, corto: bool = False) -> str:
    """``frenos(d, p, corto)`` del script: qué filtros frenarían ahora una entrada hacia d que cierre en precio.

    Completo: «temporalidad mayor a la baja; fuera del horario». Corto, para el tablero: «temporalidad mayor y
    horario» (con dos filtros, el completo pasaba de los 48 caracteres del tablero).
    """
    p = g.aj.estrategia
    f: list[str] = []
    if p.usar_tendencia and not (precio > g.ema_t[i] if d == 1 else precio < g.ema_t[i]):
        f.append("la EMA" if corto else "precio bajo la EMA" if d == 1 else "precio sobre la EMA")
    if p.usar_htf and not (g.htf_c[i] > g.htf_m[i] if d == 1 else g.htf_c[i] < g.htf_m[i]):
        f.append(
            "temporalidad mayor"
            if corto
            else "temporalidad mayor a la baja"
            if d == 1
            else "temporalidad mayor al alza"
        )
    if p.usar_rsi and not (g.rsi[i] < 70 if d == 1 else g.rsi[i] > 30):
        f.append("RSI" if corto else "RSI 70 o más" if d == 1 else "RSI 30 o menos")
    if p.usar_adx and not g.adx[i] >= p.adx_minimo:
        f.append("ADX" if corto else "ADX bajo el mínimo")
    if p.usar_horario and not g.en_horario[i]:
        f.append("horario" if corto else "fuera del horario")
    s = ""
    for k, x in enumerate(f):
        s += ("" if k == 0 else " y " if corto and k == len(f) - 1 else ", " if corto else "; ") + x
    return s


def _y_libre(puestas: list[float], y: float, sep: float) -> float:
    """``yLibre()``: el precio libre más cercano a y, a lo sumo a un renglón; NaN si no hay."""
    if not sep > 0:
        return y
    for k in range(5):
        arriba, abajo = y + k * sep / 4, y - k * sep / 4
        libre_arriba = all(not abs(arriba - y0) < sep for y0 in puestas)
        libre_abajo = all(not abs(abajo - y0) < sep for y0 in puestas)
        if libre_arriba or libre_abajo:
            return arriba if libre_arriba else abajo
    return NAN


class _Columna:
    """``enColumna()``: cada etiqueta en su lugar libre o, si a un renglón no cabe, su texto junto al de otra.

    Con el tablero «Ahora» a la vista, ninguna etiqueta pasa de ``LARGO_ETIQUETA`` caracteres: el texto va en la más
    cercana (a menos de un renglón de su precio) donde quepa completo; si en ninguna cabe, en la más cercana va solo
    su nombre, si cabe, y si no, nada. Lo que no se lee va en su ayuda (al pasar el mouse)."""

    def __init__(self, m: Mapa, ver_ahora: bool) -> None:
        self.m = m
        self.largo = LARGO_ETIQUETA if ver_ahora else 100_000  # sin límite, como el script
        self.puestas: list[float] = []
        self.etiquetas: list[Etiqueta] = []

    def poner(self, y: float, texto: str, nombre: str = "", ayuda: str = "") -> None:
        if _nan(y):
            return
        sep = self.m.sep
        r = _y_libre(self.puestas, y, sep)
        if not math.isnan(r):
            e = Etiqueta(texto, r, "columna", [y], ayuda)
            self.puestas.append(r)
            self.etiquetas.append(e)
            self.m.etiquetas.append(e)
            return
        i_min = i_cabe = -1
        d_min = d_cabe = NAN
        for k, y0 in enumerate(self.puestas):
            d = abs(y0 - y)
            if math.isnan(d_min) or d < d_min:
                d_min, i_min = d, k
            cabe = len(self.etiquetas[k].texto) + 3 + len(texto) <= self.largo
            if d <= sep and cabe and (math.isnan(d_cabe) or d < d_cabe):
                d_cabe, i_cabe = d, k
        i_vecina = i_cabe if i_cabe >= 0 else i_min
        if i_vecina < 0:
            return
        vecina = self.etiquetas[i_vecina]
        if i_cabe >= 0:
            vecina.texto += " · " + texto
            vecina.precios.append(y)
        else:
            if nombre != "" and len(vecina.texto) + 3 + len(nombre) <= self.largo:
                vecina.texto += " · " + nombre
                vecina.precios.append(y)
            vecina.ocultos.append(texto)
        antes = vecina.ayuda
        vecina.ayuda = (
            ("" if antes == "" else antes + "\n\n")
            + "Aquí también: "
            + texto
            + ("" if ayuda == "" else " (" + ayuda + ")")
        )


def dibujar(g: Grafico, i: int) -> Mapa:
    """El mapa y el tablero «Ahora» con la vela i como la última del gráfico (sección 7.6 y 7.7 del script)."""
    aj, p = g.aj, g.aj.estrategia
    m = Mapa(i, g.sep[i])
    col = _Columna(m, aj.ver_ahora)
    paso_onzas = aj.onzas_por_lote * aj.lote_minimo
    st_sube = g.st_dir[i] < 0
    lado_plan = -1 if st_sube else 1
    nivel_plan = g.st_linea[i]
    atr = g.atr[i]
    ema_pide = (
        p.usar_tendencia
        and not math.isnan(g.ema_t[i])
        and (g.ema_t[i] > nivel_plan if lado_plan == 1 else g.ema_t[i] < nivel_plan)
    )
    nivel_ent = g.ema_t[i] if ema_pide else nivel_plan
    dist_plan = max(p.atr_mult * atr, p.stop_min_atr * atr)
    # ``frenosPlan``: la vela que cierra un centavo más allá de la entrada. Si la EMA pide más que el Supertrend, la
    # entrada ya es la EMA; si no, la EMA queda detrás. Por eso, cuando hay EMA, la EMA nunca frena la entrada posible.
    fr_plan = _frenos(g, i, lado_plan, nivel_ent + lado_plan * MINTICK)
    lado = g.lado[i]

    def etiqueta_ruptura(y: float, texto: str, corto: str) -> None:
        if g.alto_velas[i] > y:
            col.poner(y, corto if aj.ver_ahora and corto != "" else texto)
        else:
            m.etiquetas.append(Etiqueta(texto, y, "encima", [y]))

    # Oro PRO: la próxima vuelta.
    plan_ok = aj.ver_plan_pro and not math.isnan(nivel_plan) and dist_plan > 0
    if plan_ok and lado == -lado_plan and p.senal_contraria:
        m.lineas.append(nivel_ent)
        col.poner(
            nivel_ent,
            ("Contraria: compra > " if lado_plan == 1 else "Contraria: vende < ")
            + numero(nivel_ent, 2)
            + (" (EMA)" if ema_pide and not aj.ver_ahora else "")
            + ("" if fr_plan == "" else " · frenada"),
        )
    if plan_ok and lado == 0:
        ent = nivel_ent
        sl = ent - lado_plan * dist_plan
        t1, t2, t3 = (ent + lado_plan * rr * dist_plan for rr in p.r)
        onzas = max(
            paso_onzas,
            math.floor(aj.saldo * aj.riesgo_pct / 100 / dist_plan / paso_onzas) * paso_onzas,
        )
        titulo = ("Compra posible > " if lado_plan == 1 else "Venta posible < ") + numero(ent, 2)
        if aj.ver_ahora:
            texto = titulo + ("" if fr_plan == "" else " · frenada")
        else:
            texto = (
                titulo
                + (" (EMA)" if ema_pide else "")
                + " · "
                + numero(onzas / aj.onzas_por_lote, 2)
                + " lote"
                + ("" if fr_plan == "" else " · frenada ahora")
            )
        m.lineas += [ent, sl, t1, t2, t3]
        col.poner(ent, texto)
        col.poner(sl, "SL " + numero(sl, 2))
        col.poner(t1, "TP1 " + numero(t1, 2))
        col.poner(t2, "TP2 " + numero(t2, 2))
        col.poner(t3, "TP3 " + numero(t3, 2))

    # Ruptura.
    ru = g.rup[i]
    r: EstadoRuptura = ru["estado"]
    if aj.ver_plan_rup:
        if ru["tocada"]:
            if not ru["fuera"]:
                ent_h, stop_h = ru["ent_hora"], ru["stop_hora"]
                m.lineas += [ent_h, stop_h]
                corto = "Ruptura: comprada desde " + numero(ent_h, 2)
                etiqueta_ruptura(ent_h, corto + " (tocó a las " + hhmm(ru["toque"]) + ")", corto)
                col.poner(stop_h, "SL Ruptura " + numero(stop_h, 2))
        elif not math.isnan(r.nivel) and r.atr_o > 0:
            sl_r = r.nivel - 1.1 * r.atr_o
            quedan = 8 - r.edad
            m.lineas += [r.nivel, sl_r]
            if ru["viernes"]:
                largo = (
                    "Ruptura: orden en "
                    + numero(r.nivel, 2)
                    + " · el viernes desde las 16:00 no compra"
                )
                corto = "Ruptura: orden en " + numero(r.nivel, 2) + " · hoy no compra"
            else:
                corto = "Ruptura: compra si toca " + numero(r.nivel, 2)
                largo = (
                    corto
                    + " · vale "
                    + str(quedan)
                    + (" vela" if quedan == 1 else " velas")
                    + " de 1 h"
                )
            etiqueta_ruptura(r.nivel, largo, corto)
            col.poner(sl_r, "SL Ruptura " + numero(sl_r, 2))
        elif ru["sigue"] and not ru["salio"]:
            m.lineas += [r.precio_ent, ru["stop_sube"]]
            etiqueta_ruptura(r.precio_ent, "Ruptura: comprada desde " + numero(r.precio_ent, 2), "")
            col.poner(ru["stop_sube"], "SL Ruptura " + numero(ru["stop_sube"], 2))

    # Niveles del día (después de las entradas: si chocan, se corren estos). Con el tablero a la vista, con su
    # nombre corto.
    ayer_max, ayer_min, ayer_cierre = g.ayer[i]
    hoy_apertura, hoy_inicio = g.hoy[i]
    noche_max, noche_min, noche_inicio = g.noche[i]

    def nivel_del_dia(y: float, nombre: str) -> None:
        m.lineas.append(y)
        if not math.isnan(y):
            n = NIVELES_DEL_DIA[nombre] if aj.ver_ahora else nombre
            col.poner(y, n + " " + numero(y, 2), n)

    if aj.ver_dia and hoy_inicio is not None:
        if not math.isnan(ayer_max):
            nivel_del_dia(ayer_max, "Máx. de ayer")
            nivel_del_dia(ayer_min, "Mín. de ayer")
            nivel_del_dia(ayer_cierre, "Cierre de ayer")
        if not math.isnan(hoy_apertura):
            nivel_del_dia(hoy_apertura, "Apertura de hoy")
        if not math.isnan(noche_max) and noche_inicio is not None:
            nivel_del_dia(noche_max, "Máx. de la noche")
            nivel_del_dia(noche_min, "Mín. de la noche")

    # Noche: la próxima compra de las 19:00. Las noticias de hoy (7.8): una línea en su hora, con su nombre.
    dia, minuto = g.dia[i], g.minuto[i]
    if aj.ver_noche and 2 <= dia <= 5 and 3 * 60 <= minuto < 19 * 60:
        m.etiquetas.append(Etiqueta("Noche: compra 19:00 · vende 3:00", g.c[i], "hora"))
    if aj.ver_noticias:
        for tn, q in noticias_de_hoy(g.t[i]):
            m.etiquetas.append(Etiqueta(hhmm(tn) + " · " + _nombre_noticia(q), g.c[i], "hora"))

    # El cono, hasta la última vela de la sesión.
    t0 = g.t[i] + 60
    ultima = g.sesion[i] + LARGO_SESION - 60
    m.ultima_vela = ultima
    base = g.base_cono[i]
    if aj.ver_cono and not math.isnan(base) and base > 0 and t0 + 60 <= ultima:
        suma, d_fin, h_fin = 0.0, 0.0, 0
        m.cono.append((t0, g.c[i]))
        for h in range(1, 61):
            t = t0 + h * 60
            if t > ultima:
                break
            s = base * C.factor(minuto + h) * C.RAIZ_PI_MEDIOS
            suma += s * s
            if h % 5 == 0 or t + 60 > ultima:
                d = math.sqrt(suma)
                m.cono.append((t, g.c[i] * math.exp(d)))
                d_fin, h_fin = d, h
        if not aj.ver_ahora:
            ini = "En 1 h, 95 %: ±" if h_fin >= 60 else "Al cierre, 95 %: ±"
            m.etiquetas.append(
                Etiqueta(ini + numero(g.c[i] * 2 * d_fin, 2), g.c[i] * math.exp(2 * d_fin), "hora")
            )
            m.etiquetas.append(
                Etiqueta("68 %: ±" + numero(g.c[i] * d_fin, 2), g.c[i] * math.exp(d_fin), "hora")
            )

    if aj.ver_ahora:
        fr_corto = _frenos(g, i, lado_plan, nivel_ent + lado_plan * MINTICK, corto=True)
        m.tablero = _tablero(g, i, lado_plan, nivel_plan, nivel_ent, ema_pide, dist_plan, fr_corto)
        m.frase = _frase(g, i)
    return m


def _frase(g: Grafico, i: int) -> str:
    """``fraseAhora()``: la frase de arriba del tablero «Ahora» (sección 7.8 del script).

    Primero lo que está abierto: Oro PRO, la Ruptura (comprada o con la orden puesta) y la Noche, o «nada». Después la
    noticia de la próxima hora, de hoy o de mañana (o la que salió hace menos de una hora) y, de lunes a jueves antes
    de las 19:00, la Noche que viene. «Ahora: nada · IPC mañana 08:30 · Noche a las 19:00». Lo que no cabe en los
    ``ANCHO_FRASE`` caracteres de un renglón va en otro, debajo: nada se queda por fuera.
    """
    ru = g.rup[i]
    r: EstadoRuptura = ru["estado"]
    partes: list[str] = []
    if g.lado[i] == 1:
        partes.append("Oro PRO comprado")
    elif g.lado[i] == -1:
        partes.append("Oro PRO vendido")
    if (ru["tocada"] and not ru["fuera"]) or (ru["sigue"] and not ru["salio"]):
        partes.append("Ruptura comprada")
    elif not ru["tocada"] and not math.isnan(r.nivel) and r.atr_o > 0 and not ru["viernes"]:
        partes.append("orden de la Ruptura")
    if _en_noche_regla(g.dia[i], g.minuto[i]):
        partes.append("Noche comprada")
    estado = ""
    for k, x in enumerate(partes):
        estado += ("" if k == 0 else " y " if k == len(partes) - 1 else ", ") + x
    # Las tres a la vez solo pasa si se cambia el horario de Oro PRO (de fábrica, de 8:00 a 12:00, no llega a la
    # noche): «Ahora: Oro PRO comprado, orden de la Ruptura y Noche comprada» no cabe, y la Noche va sin «comprada».
    if len("Ahora: " + estado) > ANCHO_FRASE:
        estado = estado.replace("Noche comprada", "Noche", 1)
    f = "Ahora: " + ("nada" if estado == "" else estado)
    largo = len(f)
    for p in (_noticia_en_frase(g.t[i]), _proxima_noche(g.dia[i], g.minuto[i])):
        if p != "":
            if largo + 3 + len(p) <= ANCHO_FRASE:
                f += " · " + p
                largo += 3 + len(p)
            else:
                f += "\n" + p
                largo = len(p)
    return f


def _tablero(
    g: Grafico,
    i: int,
    lado_plan: int,
    nivel_plan: float,
    nivel_ent: float,
    ema_pide: bool,
    dist_plan: float,
    fr_corto: str,
) -> list[tuple[str, str]]:
    """Los renglones 2 a 13 del tablero «Ahora» (el 0 es el título; el 1, la frase «Ahora: …», y el 14, la nota del
    pie)."""
    aj = g.aj
    filas: list[tuple[str, str]] = []
    st_sube = g.st_dir[i] < 0
    filas.append(
        ("Oro PRO", "Supertrend al alza (verde)" if st_sube else "Supertrend a la baja (rojo)")
    )
    if not math.isnan(nivel_plan):
        filas.append(
            (
                "Próxima señal",
                ("Compra si cierra > " if lado_plan == 1 else "Venta si cierra < ")
                + numero(nivel_ent, 2)
                + (" (la EMA; a " if ema_pide else " (a ")
                + numero(abs(g.c[i] - nivel_ent), 2)
                + ")",
            )
        )
        # Con los cuatro filtros que pueden frenarla (la EMA no: ver ``fr_plan`` en ``dibujar``), llega justo a 48.
        filas.append(("Filtros ahora", "pasan" if fr_corto == "" else "no pasan: " + fr_corto))
        paso = aj.onzas_por_lote * aj.lote_minimo
        onzas = (
            max(paso, math.floor(aj.saldo * aj.riesgo_pct / 100 / dist_plan / paso) * paso)
            if dist_plan > 0
            else NAN
        )
        filas.append(
            (
                "Lote al " + numero(aj.riesgo_pct, 1) + " %",
                numero(onzas / aj.onzas_por_lote, 2)
                + " lote · stop a "
                + numero(dist_plan, 2)
                + " USD",
            )
        )
    else:
        filas.append(("Próxima señal", "el mapa se dibuja con el disparador Supertrend"))
        filas.append(("Filtros ahora", "—"))
        filas.append(("Lote", "—"))
    lado = g.lado[i]
    filas.append(
        (
            "Operación",
            "Comprado desde " + numero(g.entrada[i], 2)
            if lado == 1
            else "Vendido desde " + numero(g.entrada[i], 2)
            if lado == -1
            else "Por fuera",
        )
    )
    filas.append(("Ruptura (1 h)", _texto_ruptura(g.rup[i])))
    dia, minuto = g.dia[i], g.minuto[i]
    min_cierre = ((g.t[i] + 60) % 86400) // 60
    if _en_noche_regla(dia, minuto):
        noche = "comprada hasta las 3:00"
    elif 2 <= dia <= 5 and minuto < 19 * 60:
        noche = "compra a las 19:00 (en " + horas_y_minutos(max(0, 19 * 60 - min_cierre)) + ")"
    else:
        noche = "hoy no: solo de lunes a jueves"
    filas.append(("Noche", noche))
    filas.append(_fila_noticia(g.t[i]))
    filas.append(
        (
            "Esta media hora",
            "se mueve " + numero(C.factor(minuto), 2) + " veces el promedio del día",
        )
    )
    base = g.base_cono[i]
    if not math.isnan(base):
        d = C.desviaciones(base, minuto, 60)[-1]
        filas.append(
            (
                "Próxima hora",
                "±"
                + numero(g.c[i] * d, 2)
                + " USD (68 %) · ±"
                + numero(g.c[i] * 2 * d, 2)
                + " (95 %)",
            )
        )
    else:
        filas.append(("Próxima hora", "el cono va en gráficos de 1 a 5 minutos"))
    ayer_max, ayer_min, _ = g.ayer[i]
    filas.append(
        (
            "Ayer",
            "—"
            if math.isnan(ayer_max)
            else "máx " + numero(ayer_max, 2) + " · mín " + numero(ayer_min, 2),
        )
    )
    noche_max, noche_min, _ = g.noche[i]
    filas.append(
        (
            "La noche",
            "—" if math.isnan(noche_max) else numero(noche_min, 2) + " a " + numero(noche_max, 2),
        )
    )
    return filas


def _en_r(rr: float) -> str:
    """El resultado en R como lo escribe el tablero: «(+0,32 R)»."""
    return " (" + ("+" if rr >= 0 else "−") + numero(abs(rr), 2) + " R)"


def _texto_ruptura(ru: dict) -> str:
    """El renglón «Ruptura (1 h)» del tablero (ninguno pasa de los 48 caracteres de ``ANCHO_TABLERO``)."""
    r: EstadoRuptura = ru["estado"]
    if ru["tocada"]:
        compro = "compró " + numero(ru["ent_hora"], 2) + " a las " + hhmm(ru["toque"])
        return compro + (
            " y salió en el stop" if ru["fuera"] else " · stop " + numero(ru["stop_hora"], 2)
        )
    if not math.isnan(r.nivel):
        if ru["viernes"]:
            return "orden en " + numero(r.nivel, 2) + " · el viernes ya no compra"
        return "orden en " + numero(r.nivel, 2) + " · vale " + str(8 - r.edad) + " h"
    if ru["ya_salio"]:
        return (
            "salió en el stop "
            + numero(ru["vista_stop"], 2)
            + " a las "
            + hhmm(ru["vista_t"])
            + _en_r(ru["vista_r"])
        )
    if ru["salio"]:
        if ru["sal_por"] == "en el stop":
            salio = "salió en el stop " + numero(ru["sal_hora"], 2) + " a las " + hhmm(ru["sal_t"])
        else:
            salio = "salió " + ru["sal_por"] + " a " + numero(ru["sal_hora"], 2)
        return salio + _en_r(ru["r_hora"])
    if ru["sigue"]:
        return "comprada desde " + numero(r.precio_ent, 2) + " · stop " + numero(ru["stop_sube"], 2)
    if 0 <= r.hace_salida <= 3 and not math.isnan(r.salida):
        return "salió " + r.motivo + " a " + numero(r.salida, 2) + _en_r(r.resultado_r)
    return "espera que la VWAP caiga 2 velas"


# ───────────────────────────── Lo que el banco revisa en cada minuto ─────────────────────────────


def revisar(g: Grafico, m: Mapa) -> list[str]:
    """Lo que estaría mal en el mapa de la vela m.i. Una lista vacía: nada que se vea mal."""
    problemas: list[str] = []
    columna = m.columna
    # Ningún renglón del tablero «Ahora» pasa de ANCHO_TABLERO caracteres, y las etiquetas de la columna caben
    # entre la última vela y el tablero (si el tablero se ensanchara, cada carácter de más le quitaría uno).
    if g.aj.ver_ahora:
        ancho = max(len(v) for _, v in m.tablero)
        for nombre, v in m.tablero:
            if len(v) > ANCHO_TABLERO:
                problemas.append(
                    f"tablero: «{nombre}» de {len(v)} caracteres (caben {ANCHO_TABLERO}): «{v}»"
                )
        cabe = LARGO_ETIQUETA - max(0, ancho - ANCHO_TABLERO)
        for e in columna:
            if len(e.texto) > cabe:
                problemas.append(
                    f"etiqueta de {len(e.texto)} caracteres (caben {cabe}): «{e.texto}»"
                )
        # La frase «Ahora: …» va en una celda del ancho de las dos columnas: más larga, ensancharía el tablero.
        for linea in m.frase.split("\n"):
            if len(linea) > ANCHO_FRASE:
                problemas.append(
                    f"tablero: la frase de {len(linea)} caracteres (caben {ANCHO_FRASE}): «{linea}»"
                )
    # Ninguna etiqueta se monta en otra, y cada texto que se lee queda a menos de un renglón de su línea.
    ys = sorted(e.y for e in columna)
    for a, b in zip(ys, ys[1:]):
        if b - a < m.sep - 1e-9:
            problemas.append(f"dos etiquetas a {b - a:.2f} (la separación es {m.sep:.2f})")
    for e in columna:
        for precio in e.precios:
            if abs(e.y - precio) > m.sep + 1e-9:
                problemas.append(f"«{e.texto}» queda a {abs(e.y - precio):.2f} de su línea")
    # El cono no pasa del cierre de la sesión y, si se dibuja, tiene al menos dos puntos.
    if m.cono:
        if len(m.cono) < 2:
            problemas.append("cono de un solo punto")
        if m.ultima_vela is not None and max(t for t, _ in m.cono) > m.ultima_vela:
            problemas.append("el cono pasa del cierre de la sesión")
    # Ningún texto sale con «NaN» ni con un número vacío.
    textos = (
        [e.texto for e in m.etiquetas]
        + [v for _, v in m.tablero]
        + [e.ayuda for e in m.etiquetas]
        + [m.frase]
    )
    for texto in textos:
        if "NaN" in texto or "nan" in texto.split():
            problemas.append(f"«NaN» en «{texto}»")
        if "—" in texto and texto != "—":
            problemas.append(f"número vacío en «{texto}»")
    return problemas


def estado_ruptura(ru: dict) -> tuple[str, float]:
    """Qué dice el mapa de la Ruptura en un minuto: «espera», «orden», «comprada» o «salió», y la entrada de la
    compra de la que habla (NaN si no hay)."""
    r: EstadoRuptura = ru["estado"]
    if ru["tocada"]:
        return ("salió" if ru["fuera"] else "comprada"), ru["ent_hora"]
    if not math.isnan(r.nivel) and r.atr_o > 0:
        return "orden", NAN
    if ru["ya_salio"]:
        return "salió", ru["vista_ent"]
    if ru["sigue"]:
        return ("salió" if ru["salio"] else "comprada"), r.precio_ent
    return "espera", NAN


_PASO = {"orden": 0, "comprada": 1, "salió": 2}


def revisar_ruptura(g: Grafico, desde: int = 0) -> list[tuple[int, str]]:
    """Lo que el mapa dice de la Ruptura minuto a minuto, contra lo que la regla da al cierre de cada hora.

    El mapa lee la regla de la última vela de 1 hora cerrada y, encima, mira la hora que corre (el toque de la
    orden, el stop que sube, la salida). Revisa que:

    - si el mapa marca la compra, la regla compre en esa hora y en ese precio; y si la regla compró, que el mapa
      lo diga desde el minuto del toque;
    - si el mapa dice que salió, la regla salga en esa hora, en ese precio y por lo mismo; y si la regla salió, que
      al cierre de la hora el mapa ya lo diga;
    - el mapa no se devuelva: en la misma hora no pasa de «comprada» a «orden» ni de «salió» a «comprada», y una
      compra que dio por salida no vuelve a salir como «comprada» en las horas siguientes.

    Devuelve (vela, problema).
    """
    problemas: list[tuple[int, str]] = []
    hs = g.horas
    salidas: set[float] = set()  # las entradas de las compras que el mapa ya dio por salidas
    paso_previo, hora_previa = -1, -1
    for i in range(desde, len(g.c)):
        k = g.hora_de[i]
        antes = g.estados_h1[k - 1] if k > 0 else SIN_RUPTURA
        despues = g.estados_h1[k]
        ru = g.rup[i]
        cuando = hhmm(g.t[i]) + " del " + _fecha(g.t[i]).strftime("%d-%m")
        compro = (
            antes.en_curso < 0
            and not math.isnan(antes.nivel)
            and antes.atr_o > 0
            and (despues.en_curso == 0 or despues.hace_salida == 0)
        )
        if ru["tocada"] and not (compro and despues.precio_ent == ru["ent_hora"]):
            problemas.append(
                (
                    i,
                    f"{cuando}: el mapa marca la compra en {ru['ent_hora']:.2f} y la regla no compra ahí",
                )
            )
        if compro and not ru["tocada"]:
            toque = next(
                (j for j in range(hs.desde[k], hs.hasta[k]) if g.h[j] >= antes.nivel), hs.hasta[k]
            )
            if i >= toque:
                problemas.append(
                    (i, f"{cuando}: la regla compró a las {hhmm(g.t[toque])} y el mapa no lo dice")
                )
        if ru["salio"] and not (
            despues.hace_salida == 0
            and despues.salida == ru["sal_hora"]
            and despues.motivo == ru["sal_por"]
        ):
            problemas.append(
                (
                    i,
                    f"{cuando}: el mapa dice que salió {ru['sal_por']} a {ru['sal_hora']:.2f} y la regla no",
                )
            )
        ultimo = i == hs.hasta[k] - 1
        if (
            ultimo
            and ru["sigue"]
            and not ru["salio"]
            and despues.en_curso < 0
            and despues.hace_salida == 0
        ):
            problemas.append(
                (i, f"{cuando}: la regla salió {despues.motivo} en esta hora y el mapa no lo dice")
            )
        # Que no se devuelva.
        estado, entrada = estado_ruptura(ru)
        if ru["tocada"] and ru["toque"] == g.t[i]:
            salidas.clear()  # una compra nueva
        if estado == "comprada" and entrada in salidas:
            problemas.append(
                (
                    i,
                    f"{cuando}: la compra de {entrada:.2f} ya había salido y el mapa la da por comprada",
                )
            )
        if estado == "salió":
            salidas.add(entrada)
        paso = _PASO.get(estado, -1)
        if k == hora_previa and 0 <= paso < paso_previo:
            problemas.append((i, f"{cuando}: el mapa se devolvió a «{estado}» en la misma hora"))
        if paso >= 0:
            paso_previo, hora_previa = paso, k
        elif k != hora_previa:
            paso_previo, hora_previa = -1, k
    return problemas


@dataclass
class Resultado:
    """Lo que encontró el banco en todos los minutos revisados."""

    minutos: int = 0
    problemas: dict[str, list[tuple[int, str]]] = field(default_factory=dict)
    largo_maximo: int = 0  # la etiqueta de la columna más larga
    ancho_maximo: int = 0  # el valor más largo del tablero
    juntadas: int = 0  # minutos con alguna etiqueta que lleva el texto de otra
    #: minutos con algún texto que no cupo en su etiqueta y solo sale al pasar el mouse (con el tablero a la vista)
    con_ocultos: int = 0

    def anotar(self, clase: str, i: int, texto: str) -> None:
        self.problemas.setdefault(clase, []).append((i, texto))

    @property
    def en_verde(self) -> bool:
        return not self.problemas


def _clase(problema: str) -> str:
    for clave in (
        "tablero:",
        "etiqueta de",
        "dos etiquetas",
        "queda a",
        "cono",
        "NaN",
        "número vacío",
    ):
        if clave in problema:
            return clave
    return problema


def correr(g: Grafico, desde: int = 0) -> Resultado:
    """Revisa el mapa con cada vela como la última, desde la vela ``desde`` (para dejar calentar los promedios)."""
    res = Resultado()
    for i in range(desde, len(g.c)):
        m = dibujar(g, i)
        res.minutos += 1
        if m.columna:
            res.largo_maximo = max(res.largo_maximo, max(len(e.texto) for e in m.columna))
        if m.tablero:
            res.ancho_maximo = max(res.ancho_maximo, max(len(v) for _, v in m.tablero))
        if any(len(e.precios) > 1 or e.ocultos for e in m.columna):
            res.juntadas += 1
        if any(e.ocultos for e in m.columna):
            res.con_ocultos += 1
        for problema in revisar(g, m):
            res.anotar(_clase(problema), i, problema)
    for i, problema in revisar_ruptura(g, desde):
        res.anotar("ruptura", i, problema)
    return res
