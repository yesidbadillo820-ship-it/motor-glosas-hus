"""Los factores que mueven el oro: qué hicieron y si la regla se está cumpliendo.

Cada factor se ordena en los grupos del Consejo Mundial del Oro (ficha F10):
costo de oportunidad (tasas y dólar), inflación esperada y riesgo e
incertidumbre. El impulso (la tendencia del propio oro) va en el análisis
técnico, y los fondos especulativos en el posicionamiento.

Para cada factor se dicen tres cosas, separadas a propósito:

1. **Qué hizo** —cuánto se movió en la semana, el mes y el trimestre—.
2. **Qué dice la regla de las guías** —«si la tasa real sube, el oro baja»—,
   con la ficha de donde sale.
3. **Si esa regla se está cumpliendo**, medido con los datos: la correlación
   de los cambios semanales, con su margen, en el último año, en los últimos
   tres, entre 2006 y 2021 y desde 2022. Esa partición no es caprichosa: RBC
   documenta que la relación con la tasa real se rompió en 2022 (ficha F05),
   y aquí se ve con los datos de usted, no con la palabra de nadie.

Nada de esto es un pronóstico. Una regla que se cumplió en los últimos tres
años puede dejar de cumplirse mañana, como le pasó a la de las tasas reales.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from ..dominio import Vela
from .fuentes import SemanaCOT
from .series import (
    Correlacion,
    Serie,
    cambio,
    cambio_en,
    correlacion_entre,
    es_tasa,
    pares_semanales,
    percentil,
)

#: Cuántos datos atrás es «una semana», «un mes» y «un trimestre» en una
#: serie diaria de días hábiles.
VENTANAS = {"semana": 5, "mes": 21, "trimestre": 63}

#: Los tramos en que se mide la relación con el oro.
INICIO_2006 = date(2006, 1, 1)
FIN_2021 = date(2021, 12, 31)
INICIO_2022 = date(2022, 1, 1)


@dataclass(frozen=True)
class DefFactor:
    clave: str
    grupo: str
    signo_clasico: int  # −1: van al revés; +1: van juntos; 0: sin regla de promedio
    regla: str
    fichas: tuple[str, ...]
    correlacionar: bool = True


FACTORES: tuple[DefFactor, ...] = (
    DefFactor(
        "tasa_real",
        "Costo de oportunidad: tasas",
        -1,
        "si la tasa real sube, el oro suele bajar (el oro no paga intereses)",
        ("F04", "F05"),
    ),
    DefFactor(
        "tasa_10a",
        "Costo de oportunidad: tasas",
        -1,
        "tasas de interés más altas pesan sobre el oro",
        ("F12",),
    ),
    DefFactor(
        "tasa_fed",
        "Costo de oportunidad: tasas",
        -1,
        "las subidas de tasas de la Reserva Federal presionan al oro",
        ("F12", "M02"),
        correlacionar=False,
    ),
    DefFactor(
        "dolar",
        "Costo de oportunidad: dólar",
        -1,
        "si el dólar sube, el oro suele bajar (se cotiza en dólares)",
        ("F01", "F02", "F03"),
    ),
    DefFactor(
        "inflacion_esperada",
        "Inflación esperada",
        1,
        "más inflación esperada favorece al oro como cobertura",
        ("F12", "A01"),
    ),
    DefFactor(
        "vix",
        "Riesgo e incertidumbre",
        1,
        "con miedo en la bolsa, el oro sube como refugio",
        ("F11",),
    ),
    DefFactor(
        "sp500",
        "Riesgo e incertidumbre",
        0,
        "en promedio no van juntos; el oro protege en las caídas fuertes",
        ("A06", "A07"),
    ),
)


def _umbral(unidad: str) -> float:
    """Por debajo de esto, «casi no se movió»: 5 puntos básicos o medio por ciento."""
    return 5.0 if es_tasa(unidad) else 0.5


def _unidad_cambio(unidad: str) -> str:
    return "pb" if es_tasa(unidad) else "%"


def _signo(x: float | None, umbral: float) -> int:
    if x is None or abs(x) < umbral:
        return 0
    return 1 if x > 0 else -1


def leer_factores(oro: Sequence[Vela], series: dict[str, Serie]) -> list[dict]:
    """La lectura de cada factor que tenga datos. Los que falten no salen."""
    puntos_oro = [(v.fecha, v.cierre) for v in oro]
    disponibles = [d for d in FACTORES if d.clave in series and not series[d.clave].vacia]
    pruebas = max(1, 4 * sum(1 for d in disponibles if d.correlacionar))
    fin = puntos_oro[-1][0] if puntos_oro else date.today()
    cambio_oro_mes = cambio_en(puntos_oro, VENTANAS["mes"], "USD/onza")

    lecturas = []
    for d in disponibles:
        serie = series[d.clave].hasta(fin)
        if serie.vacia:
            continue
        cambios = {k: cambio_en(serie.puntos, n, serie.unidad) for k, n in VENTANAS.items()}
        correlaciones: dict[str, Correlacion | None] = {}
        if d.correlacionar:
            pares = pares_semanales(puntos_oro, "USD/onza", serie.puntos, serie.unidad)
            correlaciones = {
                "ultimo_anio": correlacion_entre(
                    pares, desde=fin - timedelta(weeks=52), pruebas=pruebas
                ),
                "ultimos_3_anios": correlacion_entre(
                    pares, desde=fin - timedelta(weeks=156), pruebas=pruebas
                ),
                "2006_2021": correlacion_entre(pares, INICIO_2006, FIN_2021, pruebas=pruebas),
                "desde_2022": correlacion_entre(pares, desde=INICIO_2022, pruebas=pruebas),
            }
        empuje = d.signo_clasico * _signo(cambios["mes"], _umbral(serie.unidad))
        fecha, valor = serie.ultimo()  # type: ignore[misc]
        lecturas.append(
            {
                "clave": d.clave,
                "nombre": serie.nombre,
                "grupo": d.grupo,
                "unidad": serie.unidad,
                "unidad_cambio": _unidad_cambio(serie.unidad),
                "fuente": serie.fuente,
                "fecha": fecha.isoformat(),
                "valor": round(valor, 4),
                "cambios": {
                    k: (round(v, 2) if v is not None else None) for k, v in cambios.items()
                },
                "regla": d.regla,
                "signo_clasico": d.signo_clasico,
                "fichas": list(d.fichas),
                "correlaciones": {
                    k: (c.como_dict() if c else None) for k, c in correlaciones.items()
                },
                "empuje_mes": empuje,
                "lectura": _lectura(d, serie, cambios, correlaciones, cambio_oro_mes),
            }
        )
    return lecturas


def _numero(x: float, decimales: int = 2) -> str:
    texto = f"{x:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def _texto_correlacion(c: Correlacion) -> str:
    return f"r = {_numero(c.r)} (margen {_numero(c.bajo)} a {_numero(c.alto)}, {c.pares} semanas)"


def _lectura(
    d: DefFactor,
    serie: Serie,
    cambios: dict[str, float | None],
    correlaciones: dict[str, Correlacion | None],
    cambio_oro_mes: float | None,
) -> str:
    partes = []
    _, valor = serie.ultimo()  # type: ignore[misc]
    unidad = serie.unidad
    valor_txt = f"{_numero(valor)} %" if es_tasa(unidad) else f"{_numero(valor)}"
    mes = cambios.get("mes")
    if mes is None:
        partes.append(f"{serie.nombre}: {valor_txt}.")
    elif abs(mes) < _umbral(unidad):
        partes.append(f"{serie.nombre}: {valor_txt}; casi no se movió en el último mes.")
    else:
        verbo = "subió" if mes > 0 else "bajó"
        partes.append(
            f"{serie.nombre}: {valor_txt}; {verbo} {_numero(abs(mes), 1)} "
            f"{_unidad_cambio(unidad)} en el último mes."
        )
    partes.append(f"La regla de las guías: {d.regla}.")

    tres = correlaciones.get("ultimos_3_anios")
    if d.correlacionar:
        if tres is None:
            partes.append("No hay datos suficientes para medir si la regla se cumple.")
        elif not tres.distinta_de_cero:
            partes.append(
                "En los últimos 3 años, semana a semana, la relación no se distingue de cero: "
                f"{_texto_correlacion(tres)}."
            )
        elif d.signo_clasico == 0:
            partes.append(
                f"En los últimos 3 años la relación medida fue {_texto_correlacion(tres)}."
            )
        elif (tres.r > 0) == (d.signo_clasico > 0):
            partes.append(f"En los últimos 3 años sí se cumplió: {_texto_correlacion(tres)}.")
        else:
            partes.append(
                f"En los últimos 3 años fue al revés de la regla: {_texto_correlacion(tres)}."
            )
        antes, despues = correlaciones.get("2006_2021"), correlaciones.get("desde_2022")
        if antes and despues and antes.distinta_de_cero and abs(despues.r) < abs(antes.r) / 2:
            partes.append(
                f"Entre 2006 y 2021 era r = {_numero(antes.r)}; desde 2022 es "
                f"r = {_numero(despues.r)}: la relación se debilitó."
            )

    if d.signo_clasico != 0 and mes is not None and cambio_oro_mes is not None:
        f = _signo(mes, _umbral(unidad))
        o = _signo(cambio_oro_mes, 0.5)
        if f and o:
            esperado = d.signo_clasico * f
            como = "como dice la regla" if esperado == o else "al revés de la regla"
            partes.append(
                f"Este mes el oro {'subió' if o > 0 else 'bajó'}: fue {como} "
                "(un solo mes no prueba nada)."
            )
    return " ".join(partes)


def balance(lecturas: Sequence[dict]) -> dict:
    """Cuántos factores empujaron a favor o en contra este mes, según la regla de las guías.

    Es un conteo, no un modelo: no se les pone peso a los factores porque los
    pesos serían inventados. El informe lo muestra junto con si cada regla se
    está cumpliendo.
    """
    a_favor = [x["nombre"] for x in lecturas if x["empuje_mes"] > 0]
    en_contra = [x["nombre"] for x in lecturas if x["empuje_mes"] < 0]
    return {"a_favor": a_favor, "en_contra": en_contra}


# --------------------------------------------------------- el precio real
def precio_real(oro: Sequence[Vela], ipc: Serie | None) -> dict | None:
    """El precio del oro en dólares de hoy y en qué percentil está desde 2000.

    Erb y Harvey (ficha A03) muestran que un precio real alto se asoció con
    rendimientos reales bajos en los diez años siguientes, con la salvedad de
    que la demanda pudo haber cambiado para siempre. Aquí solo se dice dónde
    está; la lectura de la ficha va al lado.
    """
    if not oro or ipc is None or ipc.vacia:
        return None
    cierres_mes: dict[tuple[int, int], float] = {}
    for v in oro:
        cierres_mes[(v.fecha.year, v.fecha.month)] = v.cierre
    ipc_mes = {(f.year, f.month): x for f, x in ipc.puntos}
    ultimo_ipc_fecha, ultimo_ipc = ipc.puntos[-1]
    reales = []
    for (anio, mes), precio in sorted(cierres_mes.items()):
        indice = ipc_mes.get((anio, mes))
        if indice is None:
            # El IPC del mes en curso todavía no sale: se usa el último publicado.
            if (anio, mes) > (ultimo_ipc_fecha.year, ultimo_ipc_fecha.month):
                indice = ultimo_ipc
            else:
                continue
        reales.append(((anio, mes), precio * ultimo_ipc / indice))
    if len(reales) < 24:
        return None
    hoy = reales[-1][1]
    tope_mes, tope = max(reales, key=lambda x: x[1])
    return {
        "precio_real_hoy": round(hoy, 2),
        "percentil_desde_2000": round(percentil([x for _, x in reales], hoy) or 0.0, 1),
        "maximo_real": round(tope, 2),
        "mes_maximo_real": f"{tope_mes[0]}-{tope_mes[1]:02d}",
        "ipc_usado": ultimo_ipc_fecha.isoformat(),
        "meses": len(reales),
        "fichas": ["A03"],
    }


# --------------------------------------------------- los fondos (CFTC)
def posicionamiento(cot: Sequence[SemanaCOT]) -> dict | None:
    """Qué tienen los fondos especulativos en el oro, según la CFTC."""
    if len(cot) < 14:
        return None
    ultima = cot[-1]
    tres_anios = [s for s in cot if s.fecha >= ultima.fecha - timedelta(weeks=156)]
    netos_pct = [s.fondos_neto_pct for s in tres_anios]

    def hace(semanas: int) -> SemanaCOT | None:
        return cot[-1 - semanas] if len(cot) > semanas else None

    hace4, hace13 = hace(4), hace(13)
    return {
        "fecha": ultima.fecha.isoformat(),
        "fondos_largos": ultima.fondos_largos,
        "fondos_cortos": ultima.fondos_cortos,
        "fondos_neto": ultima.fondos_neto,
        "fondos_neto_pct_interes": round(ultima.fondos_neto_pct, 1),
        "interes_abierto": ultima.interes_abierto,
        "cambio_neto_4_semanas": (ultima.fondos_neto - hace4.fondos_neto) if hace4 else None,
        "cambio_largos_4_semanas": (ultima.fondos_largos - hace4.fondos_largos) if hace4 else None,
        "cambio_neto_13_semanas": (ultima.fondos_neto - hace13.fondos_neto) if hace13 else None,
        "percentil_3_anios": round(percentil(netos_pct, ultima.fondos_neto_pct) or 0.0, 1),
        "neto_pct_max_3_anios": round(max(netos_pct), 1),
        "neto_pct_min_3_anios": round(min(netos_pct), 1),
        "semanas": len(cot),
        "fichas": ["F15"],
    }


def cambio_del_oro(oro: Sequence[Vela]) -> dict:
    """Cuánto se movió el oro en cada ventana, en %."""
    puntos = [(v.fecha, v.cierre) for v in oro]
    ventanas = {"dia": 1, "semana": 5, "mes": 21, "trimestre": 63, "anio": 252}
    salida = {k: cambio_en(puntos, n, "USD/onza") for k, n in ventanas.items()}
    inicio_anio = next((v for v in oro if v.fecha.year == oro[-1].fecha.year), None)
    previo = [v for v in oro if v.fecha.year < oro[-1].fecha.year]
    base = previo[-1].cierre if previo else (inicio_anio.apertura if inicio_anio else None)
    salida["en_el_anio"] = cambio(base, oro[-1].cierre, "USD/onza") if base else None
    return {k: (round(v, 2) if v is not None else None) for k, v in salida.items()}
