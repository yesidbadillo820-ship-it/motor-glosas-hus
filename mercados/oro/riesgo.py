"""La calculadora de riesgo: cuánto se arriesga de verdad con el oro apalancado.

Existe por dos pasajes del material del pedido:

- El de ORO.docx (ficha R06): «con 100.000 dólares y el multiplicador de 100
  veces, es como si participaran en movimientos por 10 millones». La cuenta
  está bien, y por eso mismo es peligrosa: con 10 millones expuestos, un 1 %
  en contra son los 100.000. Aquí se muestra cuántos días el oro se ha
  movido 1 % o más, con su propio histórico.
- El plan de la tesis de la UIDE (ficha R07): ganar 4 % diario con un tope de
  pérdida del 10 %. Aquí se calcula qué porcentaje de días hay que acertar
  solo para quedar igual.

Las fórmulas son las de la guía de FBS (fichas R03 y R04) y las pruebas
reproducen sus ejemplos al centavo: 10.000 USD, 1 % de riesgo y stop de 5 USD
dan 0,2 lotes; un lote a 4.000 USD con 1:20 pide 20.000 USD de margen.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from ..dominio import Vela
from . import indicadores as ind

#: Onzas en un lote estándar de XAUUSD (FBS, pág. 21). Hay brókers que usan
#: otro tamaño: se puede cambiar.
ONZAS_POR_LOTE = 100.0

#: El paso mínimo de lote en casi todas las plataformas (un micro lote).
PASO_LOTE = 0.01

#: Los apalancamientos que se comparan: el tope europeo para el oro (1:20,
#: ficha R01), el del ejemplo de ORO.docx (1:100) y el de las cuentas
#: «offshore» que menciona FBS (1:500).
APALANCAMIENTOS = (20, 100, 500)


@dataclass(frozen=True)
class Posicion:
    lotes: float
    onzas: float
    valor_controlado: float
    margen: float
    perdida_si_toca_el_stop: float
    pct_del_capital_en_riesgo: float
    usd_por_cada_dolar_del_oro: float
    movimiento_que_borra_la_cuenta_usd: float
    movimiento_que_borra_la_cuenta_pct: float
    apalancamiento_real: float
    alcanza_el_margen: bool

    def como_dict(self) -> dict:
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def tamano_posicion(
    capital: float,
    riesgo_pct: float,
    stop_usd: float,
    precio: float,
    apalancamiento: float,
    onzas_por_lote: float = ONZAS_POR_LOTE,
    paso: float = PASO_LOTE,
) -> Posicion:
    """Cuántos lotes operar para no perder más del `riesgo_pct` si toca el stop.

    El tamaño se redondea HACIA ABAJO al paso del lote: redondear hacia arriba
    haría que la pérdida en el stop pasara del límite que usted fijó.
    """
    for nombre, valor in (
        ("capital", capital),
        ("riesgo", riesgo_pct),
        ("stop", stop_usd),
        ("precio", precio),
        ("apalancamiento", apalancamiento),
        ("onzas por lote", onzas_por_lote),
    ):
        if not valor or valor <= 0:
            raise ValueError(f"El {nombre} debe ser mayor que cero.")
    arriesgado = capital * riesgo_pct / 100.0
    lotes_exactos = arriesgado / (stop_usd * onzas_por_lote)
    lotes = math.floor(lotes_exactos / paso + 1e-9) * paso
    onzas = lotes * onzas_por_lote
    valor = onzas * precio
    margen = valor / apalancamiento
    perdida = onzas * stop_usd
    borra_usd = capital / onzas if onzas else math.inf
    return Posicion(
        lotes=round(lotes, 2),
        onzas=onzas,
        valor_controlado=valor,
        margen=margen,
        perdida_si_toca_el_stop=perdida,
        pct_del_capital_en_riesgo=100.0 * perdida / capital,
        usd_por_cada_dolar_del_oro=onzas,
        movimiento_que_borra_la_cuenta_usd=borra_usd,
        movimiento_que_borra_la_cuenta_pct=100.0 * borra_usd / precio if onzas else math.inf,
        apalancamiento_real=valor / capital,
        alcanza_el_margen=margen <= capital,
    )


def margen(
    lotes: float, precio: float, apalancamiento: float, onzas_por_lote: float = ONZAS_POR_LOTE
) -> float:
    """El margen que pide el bróker: valor controlado / apalancamiento."""
    return lotes * onzas_por_lote * precio / apalancamiento


def resultado(
    lotes: float,
    entrada: float,
    salida: float,
    diferencial_usd: float = 0.0,
    swap_por_dia: float = 0.0,
    dias: int = 0,
    onzas_por_lote: float = ONZAS_POR_LOTE,
) -> dict:
    """Lo que deja una compra de punta a punta, con costos (el ejemplo de FBS, pág. 23)."""
    onzas = lotes * onzas_por_lote
    bruto = onzas * (salida - entrada)
    costo_diferencial = onzas * diferencial_usd
    costo_swap = swap_por_dia * dias
    return {
        "bruto": round(bruto, 2),
        "diferencial": round(costo_diferencial, 2),
        "swap": round(costo_swap, 2),
        "neto": round(bruto - costo_diferencial - costo_swap, 2),
    }


def apalancamiento_que_borra(apalancamiento: float) -> float:
    """Con todo el capital como margen, el % en contra que lo borra: 100 / apalancamiento."""
    return 100.0 / apalancamiento


def frecuencia_de_movimientos(
    velas: Sequence[Vela], umbrales: Sequence[float] = (0.5, 1.0, 2.0, 3.0, 5.0)
) -> dict:
    """Cuántos días el oro se movió al menos X % (de cierre a cierre y dentro del día)."""
    if len(velas) < 2:
        return {"sesiones": 0, "umbrales": []}
    cambios = [abs(b.cierre / a.cierre - 1) * 100 for a, b in zip(velas, velas[1:], strict=False)]
    rangos = [
        (b.maximo - b.minimo) / a.cierre * 100 for a, b in zip(velas, velas[1:], strict=False)
    ]
    peor_i = min(range(len(cambios)), key=lambda i: velas[i + 1].cierre / velas[i].cierre)
    mejor_i = max(range(len(cambios)), key=lambda i: velas[i + 1].cierre / velas[i].cierre)
    return {
        "sesiones": len(cambios),
        "desde": velas[0].fecha.isoformat(),
        "hasta": velas[-1].fecha.isoformat(),
        "umbrales": [
            {
                "pct": u,
                "dias_cierre": sum(1 for c in cambios if c >= u),
                "pct_dias_cierre": round(
                    100.0 * sum(1 for c in cambios if c >= u) / len(cambios), 1
                ),
                "dias_rango": sum(1 for r in rangos if r >= u),
                "pct_dias_rango": round(100.0 * sum(1 for r in rangos if r >= u) / len(rangos), 1),
            }
            for u in umbrales
        ],
        "peor_dia": {
            "fecha": velas[peor_i + 1].fecha.isoformat(),
            "pct": round((velas[peor_i + 1].cierre / velas[peor_i].cierre - 1) * 100, 2),
        },
        "mejor_dia": {
            "fecha": velas[mejor_i + 1].fecha.isoformat(),
            "pct": round((velas[mejor_i + 1].cierre / velas[mejor_i].cierre - 1) * 100, 2),
        },
    }


def tabla_apalancamiento(
    velas: Sequence[Vela], apalancamientos: Sequence[int] = APALANCAMIENTOS
) -> list[dict]:
    """Para cada apalancamiento: el movimiento que borra la cuenta y cuántas veces pasó.

    Supone que todo el capital se usa como margen, que es lo que hace el que
    opera «al máximo». Con menos tamaño, el margen sobra y el golpe es menor.
    """
    cambios = [b.cierre / a.cierre - 1 for a, b in zip(velas, velas[1:], strict=False)]
    caidas_dentro = [(b.minimo / a.cierre - 1) for a, b in zip(velas, velas[1:], strict=False)]
    salida = []
    for a in apalancamientos:
        borra = apalancamiento_que_borra(a) / 100.0
        salida.append(
            {
                "apalancamiento": a,
                "movimiento_que_borra_pct": round(borra * 100, 2),
                "dias_que_lo_borraron_al_cierre": sum(1 for c in cambios if c <= -borra),
                "dias_que_lo_borraron_dentro_del_dia": sum(1 for c in caidas_dentro if c <= -borra),
                "sesiones": len(cambios),
            }
        )
    return salida


def stop_por_atr(velas: Sequence[Vela], multiplo: float = 1.5, n: int = 14) -> dict | None:
    """El stop que sugiere la volatilidad reciente: `multiplo` veces el ATR (FBS, pág. 19)."""
    valores = ind.atr(velas, n)
    actual = valores[-1] if valores else None
    if actual is None:
        return None
    precio = velas[-1].cierre
    return {
        "atr": round(actual, 2),
        "atr_pct": round(100.0 * actual / precio, 2),
        "multiplo": multiplo,
        "stop_usd": round(multiplo * actual, 2),
        "stop_pct": round(100.0 * multiplo * actual / precio, 2),
    }


# ------------------------------------------------------------------ planes
def evaluar_plan(meta_pct: float, perdida_pct: float, dias: int, capital: float = 200.0) -> dict:
    """Evalúa un plan de «ganar X % diario con tope de pérdida Y %».

    El dato que decide: qué porcentaje de días hay que acertar solo para no
    perder. Con interés compuesto, ganar 4 % y perder 10 % no se compensan
    4 a 10: se compensan ln(1,04) contra ln(0,90).
    """
    if meta_pct <= 0 or not 0 < perdida_pct < 100 or dias <= 0:
        raise ValueError("La meta y la pérdida deben ser positivas (la pérdida, menor que 100 %).")
    gana, pierde = math.log1p(meta_pct / 100), -math.log1p(-perdida_pct / 100)
    equilibrio = pierde / (gana + pierde)
    final = capital * (1 + meta_pct / 100) ** dias
    anio = (1 + meta_pct / 100) ** 252
    return {
        "meta_pct": meta_pct,
        "perdida_pct": perdida_pct,
        "dias": dias,
        "capital": capital,
        "aciertos_para_quedar_igual_pct": round(100 * equilibrio, 1),
        "aciertos_sin_compuesto_pct": round(100 * perdida_pct / (meta_pct + perdida_pct), 1),
        "capital_si_acierta_todos": round(final, 2),
        "veces_en_un_anio": round(anio, 0),
        "dias_seguidos_perdiendo_que_borran_la_mitad": math.ceil(
            math.log(0.5) / math.log1p(-perdida_pct / 100)
        ),
    }


def resultado_en_pips(
    pips: float, lotes: float, valor_pip_usd: float, onzas_por_lote: float = ONZAS_POR_LOTE
) -> float:
    """Cuánto dejan `pips` con `lotes`, si un pip vale `valor_pip_usd` por onza.

    Sirve para comprobar tablas como la de la tesis de la UIDE: 50 pips con
    0,02 lotes son 1 USD si el pip es de 0,01, o 10 USD si es de 0,10.
    """
    return pips * valor_pip_usd * lotes * onzas_por_lote
