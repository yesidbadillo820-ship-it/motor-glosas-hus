"""La regla «Ruptura» (video 1 del 01-12-2026): la referencia en Python y sus copias en MetaTrader 5 y TradingView.

Con casos armados a propósito se prueban la señal (la VWAP cayendo), la orden en el máximo, el stop por ATR, el
stop que sube con la apertura, el stop dentro de la hora de la entrada (solo después de comprar), el vencimiento de
la orden, la salida a las N velas y el viernes. Los casos usan valores chicos (2 y 3 velas) para que las cuentas se
puedan seguir a mano; los de fábrica se comparan aparte contra el robot y el script.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from mercados.oro import ruptura as R
from mercados.oro.tradingview.replica import atr

RAIZ = Path(__file__).resolve().parents[2]
EA = RAIZ / "mercados" / "oro" / "metatrader" / "OroBot.mq5"
PINE = RAIZ / "mercados" / "oro" / "tradingview" / "oro_ruptura_estrategia.pine"

LUNES = 4 * 86400  # 1970-01-05 00:00, lunes (la hora de Nueva York contada como si fuera UTC)
VIERNES = 8 * 86400  # 1970-01-09 00:00, viernes

# Valores chicos para seguir las cuentas a mano: VWAP de 2, 2 velas cayendo, máximo de 3, orden válida 2 velas,
# ATR de 2 velas por 1,0, stop que sigue a 0,8 y salida a las 3 velas.
CHICOS = R.Parametros(
    vwap_velas=2,
    velas_cayendo=2,
    maximo_velas=3,
    validez_velas=2,
    atr_largo=2,
    atr_mult=1.0,
    trailing_usd=0.8,
    velas_maximas=3,
)

# Cuatro horas que dejan la VWAP cayendo al cierre de la cuarta (precio típico 100 → 100,67 → 99,33 → 98):
# el máximo de las 3 últimas es 102 y el ATR de 2 velas da 2,375 (rangos verdaderos 2, 3, 3 y 2).
PREVIAS = [[100, 101, 99, 100], [100, 102, 99, 101], [101, 100, 98, 99], [99, 98.5, 97, 98]]
NIVEL, RIESGO = 102.0, 2.375


def _minutos(caminos: list[list[float]], inicio: int = LUNES):
    """Cada hora es un camino de cierres por minuto. Un minuto abre en el cierre del anterior."""
    t, o, h, lo, c = [], [], [], [], []
    previo = caminos[0][0]
    for k, camino in enumerate(caminos):
        for i, p in enumerate(camino):
            t.append(inicio + 3600 * k + 60 * i)
            o.append(previo)
            c.append(p)
            h.append(max(previo, p))
            lo.append(min(previo, p))
            previo = p
    return t, o, h, lo, c


def _simular(caminos, inicio=LUNES, p=CHICOS, spread=0.0):
    return R.simular(*_minutos(caminos, inicio), p=p, spread=spread)


def test_las_cuentas_del_caso_armado_dan_lo_que_dice_el_comentario():
    hs = R.velas_de_una_hora(*_minutos(PREVIAS))
    assert [round(x, 3) for x in R.vwap(hs, 2, False)[1:]] == [100.333, 100.0, 98.667]
    assert R.vwap_cayendo(R.vwap(hs, 2, False), 3, 2)
    assert max(hs.h[1:4]) == NIVEL
    assert atr(hs.h, hs.lo, hs.c, 2)[3] == pytest.approx(RIESGO)


def test_compra_en_el_maximo_y_sale_con_el_stop_que_sube_con_la_apertura():
    # Hora 5: rompe 102 en el tercer minuto. Hora 6: abre en 103 (el stop sube a 102,2) y baja a 102.
    ops = _simular(PREVIAS + [[98.5, 99, 102.5, 103], [103.2, 103.5, 102.0, 102.1]])
    assert len(ops) == 1
    o = ops[0]
    assert o.entrada == NIVEL
    assert o.stop_inicial == pytest.approx(NIVEL - RIESGO)
    assert (o.salida, o.motivo) == (pytest.approx(102.2), "stop")
    assert o.neto_r == pytest.approx(0.2 / RIESGO)
    assert o.t_entrada == LUNES + 4 * 3600 + 2 * 60


def test_con_spread_compra_cuando_el_precio_de_compra_toca_el_nivel():
    # Con 0,6 de spread, el precio de compra llega a 102 un minuto antes que el de venta... y aquí no cambia el
    # minuto, pero la salida (al precio de venta) es la misma: el spread sale de la ganancia.
    ops = _simular(PREVIAS + [[98.5, 101.5, 102.5, 103], [103.2, 103.5, 102.0, 102.1]], spread=0.6)
    assert len(ops) == 1
    # El ask (101,5 + 0,6) pasó 102 en el segundo minuto.
    assert ops[0].t_entrada == LUNES + 4 * 3600 + 60
    assert ops[0].entrada == NIVEL and ops[0].salida == pytest.approx(102.2)


def test_en_la_hora_de_la_entrada_el_stop_solo_cuenta_despues_de_comprar():
    stop = NIVEL - RIESGO  # 99,625
    # Antes de comprar baja a 97 (debajo del stop), después ya no: no cuenta.
    antes = _simular(PREVIAS + [[97.0, 99, 102.5, 103], [103.2, 103.5, 102.0, 102.1]])
    assert [o.motivo for o in antes] == ["stop"] and antes[0].salida == pytest.approx(102.2)
    # Después de comprar baja a 99: sale en el stop, en la misma hora.
    despues = _simular(PREVIAS + [[98.5, 99, 102.5, 99.0], [99.0, 99.2, 99.1, 99.0]])
    assert despues[0].motivo == "stop en la hora de la entrada"
    assert despues[0].salida == pytest.approx(stop) and despues[0].neto_r == pytest.approx(-1.0)


def test_la_orden_vale_las_velas_de_validez_y_despues_se_borra():
    # La VWAP deja de caer en las horas 5 y 6 (sin tocar 102): la orden vale hasta la hora 6 (2 velas).
    quietas = [[99, 100, 100.5, 100], [100.5, 101, 101.5, 101]]
    rompe_tarde = _simular(PREVIAS + quietas + [[101.5, 103, 104, 104], [104, 104, 104, 104]])
    assert rompe_tarde == []
    rompe_a_tiempo = _simular(
        PREVIAS
        + [quietas[0], [100.5, 101, 102.5, 102.6], [102.6, 102.7, 102.8, 102.9], [101.0] * 4]
    )
    assert len(rompe_a_tiempo) == 1 and rompe_a_tiempo[0].t_entrada == LUNES + 5 * 3600 + 2 * 60
    # El stop subió con la apertura de 102,9.
    assert rompe_a_tiempo[0].salida == pytest.approx(102.9 - 0.8)


def test_sale_en_la_apertura_de_la_vela_maxima_si_el_stop_no_la_saca():
    subiendo = [[103.2, 103.4, 103.6, 103.8], [104.0, 104.2, 104.4, 104.6], [104.8, 105, 105, 105]]
    ops = _simular(PREVIAS + [[98.5, 99, 102.5, 103]] + subiendo)
    assert len(ops) == 1
    assert ops[0].motivo == "tiempo"
    assert ops[0].salida == 104.6  # la apertura de la 3.ª vela después de la de la entrada
    assert ops[0].t_salida == LUNES + 7 * 3600


def test_el_viernes_sale_a_las_16_y_esa_vela_no_compra():
    entrada = PREVIAS + [[98.5, 99, 102.5, 103], [103.2, 103.4, 103.6, 103.8]]
    # Empieza el viernes a las 11:00: compra a las 15:00 y sale en la apertura de las 16:00.
    ops = _simular(entrada, inicio=VIERNES + 11 * 3600)
    assert [(o.motivo, o.salida) for o in ops] == [("viernes", 103)]
    # Empieza a las 12:00: la ruptura cae a las 16:00 y no compra.
    assert _simular(entrada, inicio=VIERNES + 12 * 3600) == []
    # Sin la protección del viernes, la misma ruptura sí compra.
    sin = R.Parametros(**{**CHICOS.__dict__, "cerrar_viernes": False})
    # Queda abierta al final de los datos: no se cuenta.
    assert len(_simular(entrada, inicio=VIERNES + 12 * 3600, p=sin)) == 0
    assert len(_simular(entrada + [[104] * 4] * 3, inicio=VIERNES + 12 * 3600, p=sin)) == 1


def test_sin_datos_o_con_el_precio_quieto_no_opera_ni_se_cae():
    assert R.simular([], [], [], [], []) == []
    assert R.resumen([]) == {"n": 0}
    quieto = [[100.0] * 4 for _ in range(12)]
    assert _simular(quieto) == []  # sin ATR no hay stop: no pone orden


def test_la_vwap_con_volumen_pesa_cada_vela_y_sin_volumen_es_el_promedio():
    t, o, h, lo, c = _minutos([[10, 10, 10, 10], [20, 20, 20, 20]])
    hs = R.velas_de_una_hora(t, o, h, lo, c, [1, 1, 1, 1, 3, 3, 3, 3])
    assert hs.v == [4, 12]
    assert R.vwap(hs, 2, False)[1] == pytest.approx((10 + (20 + 10 + 20) / 3) / 2)
    tip = [10, (20 + 10 + 20) / 3]
    assert R.vwap(hs, 2, True)[1] == pytest.approx((tip[0] * 4 + tip[1] * 12) / 16)
    sin_volumen = R.velas_de_una_hora(t, o, h, lo, c, [0] * 8)
    assert R.vwap(sin_volumen, 2, True)[1] == pytest.approx(R.vwap(sin_volumen, 2, False)[1])
    assert not R.vwap_cayendo([math.nan, 2.0, 1.0], 2, 2)


def test_el_resumen_cuenta_en_r():
    ops = _simular(PREVIAS + [[98.5, 99, 102.5, 103], [103.2, 103.5, 102.0, 102.1]])
    r = R.resumen(ops * 3)
    assert r["n"] == 3 and r["ganadoras_pct"] == 100.0 and r["factor"] is None
    assert r["promedio_r"] == pytest.approx(round(0.2 / RIESGO, 3))


# ───────────── Las copias: robot de MetaTrader 5 y estrategia de TradingView ─────────────


def _entradas_mq5() -> dict[str, str]:
    texto = EA.read_text(encoding="utf-8-sig")
    return {
        m.group(2): m.group(3).strip()
        for m in re.finditer(r"^input\s+(\w+)\s+(\w+)\s*=\s*([^;]+);", texto, re.M)
    }


def _entradas_pine() -> dict[str, str]:
    texto = PINE.read_text(encoding="utf-8")
    return {
        m.group(1): m.group(2).strip()
        for m in re.finditer(r"^(\w+)\s*=\s*input\.\w+\(([^,]+),", texto, re.M)
    }


def test_el_robot_y_el_script_traen_los_valores_de_fabrica_de_la_referencia():
    p = R.Parametros()
    e = _entradas_mq5()
    s = _entradas_pine()
    pares = {
        "vwap_velas": ("RupVwapVelas", "vwapVelas"),
        "velas_cayendo": ("RupVelasCayendo", "velasCayendo"),
        "maximo_velas": ("RupMaximoVelas", "maximoVelas"),
        "validez_velas": ("RupValidezVelas", "validezVelas"),
        "atr_largo": ("RupAtrLargo", "atrLargo"),
        "atr_mult": ("RupAtrMult", "atrMult"),
        "trailing_usd": ("RupTrailingUSD", "trailingUsd"),
        "velas_maximas": ("RupVelasMaximas", "velasMaximas"),
        "cerrar_viernes": ("RupCerrarViernes", "cerrarViernes"),
        "vwap_con_volumen": ("RupVwapConVolumen", "vwapConVolumen"),
    }
    for campo, (mq5, pine) in pares.items():
        valor = getattr(p, campo)
        for texto in (e[mq5], s[pine]):
            if isinstance(valor, bool):
                assert texto == ("true" if valor else "false"), (campo, texto)
            else:
                assert float(texto) == valor, (campo, texto)


def test_el_robot_compra_con_el_ask_sale_con_el_bid_y_no_mezcla_reglas():
    texto = EA.read_text(encoding="utf-8-sig")
    e = _entradas_mq5()
    assert (e["UsarNoche"], e["UsarRuptura"], e["UsarOroPro"]) == ("true", "true", "false")
    assert "#define MAGIA_RUPTURA" in texto
    assert "PERIOD_H1" in texto
    # La orden se dispara con el precio de compra (ask).
    assert "ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK)" in texto and "ask >= nivel" in texto
    assert "NeteoOcupado(" in texto  # en una cuenta de neteo, una regla no entra encima de otra
    assert "Ruptura: compra de" in texto and "ruptura.csv" in texto
    assert "RupCerrarViernes" in texto and "hora >= 16" in texto
    # Su propio tope de spread, ancho: con el de 0,30 de la noche, la Ruptura perdía (−0,01 R con Dukascopy, 01-12).
    assert float(e["RupSpreadMaximoUSD"]) >= 1.0 and "spread > RupSpreadMaximoUSD" in texto
    # Las salidas por tiempo y viernes y el stop que sube cierran SOLO lo de la Ruptura.
    assert texto.count("Cerrar(false, false, true,") == 2 and "Cerrar(true, true, true," in texto


def test_la_estrategia_de_tradingview_avisa_que_no_ve_dentro_de_la_vela():
    texto = PINE.read_text(encoding="utf-8")
    assert texto.startswith("//@version=6")
    assert "strategy(" in texto and "initial_capital = 7000" in texto
    # El Probador no sabe el orden de los precios dentro de la hora.
    assert "dentro de la vela" in texto
    assert "no una orden" in texto
    assert 'timeframe.period != "60"' in texto  # avisa si el gráfico no es de 1 hora
    # Números a la colombiana (numero()), no el formato de Pine.
    assert 'str.tostring(x, "#' not in texto
