"""El script «Oro PRO» de TradingView y su réplica: que las cuentas sean las prometidas y que no repinte."""

from __future__ import annotations

import math
import random
import re
from pathlib import Path

import pytest

from mercados.oro.tradingview import replica as R

PINE = Path(__file__).resolve().parents[2] / "mercados" / "oro" / "tradingview" / "oro_pro.pine"
SIN_SPREAD = R.Parametros(spread=0.0, cerrar_fin_horario=False, usar_horario=False)


def _simular(barras, compra, venta, p=SIN_SPREAD, atr=1.0, horario=None):
    o, h, lo, c = (list(x) for x in zip(*barras))
    n = len(c)
    return R.simular(o, h, lo, c, compra, venta, [atr] * n, horario or [True] * n, p)


def _senal(n, en, valor=True):
    s = [False] * n
    s[en] = valor
    return s


def test_los_tres_objetivos_en_orden_dan_la_suma_ponderada():
    # Entra a 100 con stop de 1,5 (ATR 1 × 1,5): TP1 101,5 · TP2 103 · TP3 104,5.
    barras = [
        (100, 100, 100, 100),
        (100, 101.6, 99.9, 101.5),
        (101.5, 103.1, 101.4, 103),
        (103, 104.6, 102.9, 104.5),
    ]
    ops = _simular(barras, _senal(4, 0), [False] * 4)
    assert len(ops) == 1
    op = ops[0]
    assert op.motivo == "TP3" and op.tp1 and op.tp2
    assert op.neto_r == pytest.approx(0.33 * 1 + 0.33 * 2 + 0.34 * 3)


def test_si_una_vela_toca_el_stop_y_un_objetivo_cuenta_el_stop():
    barras = [(100, 100, 100, 100), (100, 101.6, 98.4, 100)]
    ops = _simular(barras, _senal(2, 0), [False] * 2)
    assert ops[0].motivo == "SL" and not ops[0].tp1
    assert ops[0].neto_r == pytest.approx(-1.0)


def test_despues_del_tp1_el_stop_queda_en_la_entrada_desde_la_vela_siguiente():
    barras = [(100, 100, 100, 100), (100, 101.6, 99.9, 101.5), (101.5, 101.6, 99.9, 100)]
    ops = _simular(barras, _senal(3, 0), [False] * 3)
    assert ops[0].motivo == "Stop en la entrada"
    assert ops[0].neto_r == pytest.approx(0.33 * 1)  # el resto sale en 0R


def test_el_stop_movido_no_cuenta_en_la_misma_vela_del_tp1():
    # La vela 1 toca el TP1 y también baja a la entrada: el stop movido todavía no vale.
    barras = [(100, 100, 100, 100), (100, 101.6, 99.95, 100.5), (100.5, 100.6, 100.4, 100.5)]
    ops = _simular(barras, _senal(3, 0), [False] * 3)
    assert ops == []  # sigue abierta: ni stop ni TP3


def test_el_spread_se_paga_una_vez_en_unidades_de_riesgo():
    barras = [(100, 100, 100, 100), (100, 100.1, 98.4, 99)]
    p = R.Parametros(spread=0.3, cerrar_fin_horario=False, usar_horario=False)
    ops = _simular(barras, _senal(2, 0), [False] * 2, p=p)
    assert ops[0].neto_r == pytest.approx(-1.0 - 0.3 / 1.5)


def test_el_fin_del_horario_cierra_a_la_apertura_de_la_primera_vela_fuera():
    barras = [(100, 100, 100, 100), (100, 100.5, 99.8, 100.2), (100.4, 100.6, 100.3, 100.5)]
    p = R.Parametros(spread=0.0)
    ops = _simular(barras, _senal(3, 0), [False] * 3, p=p, horario=[True, True, False])
    assert ops[0].motivo == "Fin del horario"
    assert ops[0].salida == 100.4
    assert ops[0].neto_r == pytest.approx(0.4 / 1.5)


def test_la_senal_contraria_cierra_al_cierre_y_da_la_vuelta():
    barras = [(100, 100, 100, 100), (100, 100.5, 99.5, 99.7), (99.7, 99.8, 99.6, 99.7)]
    ops = _simular(barras, _senal(3, 0), _senal(3, 1))
    assert ops[0].motivo == "Señal contraria" and ops[0].salida == 99.7
    assert ops[0].neto_r == pytest.approx(-0.3 / 1.5)
    # Quedó vendida desde 99,7: la vela 2 no toca nada, así que sigue abierta.
    assert len(ops) == 1


def test_la_venta_es_el_espejo_de_la_compra():
    barras = [
        (100, 100, 100, 100),
        (100, 100.1, 98.4, 98.5),
        (98.5, 98.6, 96.9, 97),
        (97, 97.1, 95.4, 95.5),
    ]
    ops = _simular(barras, [False] * 4, _senal(4, 0))
    assert ops[0].lado == -1 and ops[0].motivo == "TP3"
    assert ops[0].neto_r == pytest.approx(0.33 * 1 + 0.33 * 2 + 0.34 * 3)


def test_supertrend_sube_con_el_precio_y_da_la_vuelta_en_la_caida():
    c = [100 + 0.5 * k for k in range(60)] + [130 - 2.0 * k for k in range(30)]
    h = [x + 0.3 for x in c]
    lo = [x - 0.3 for x in c]
    _, d = R.supertrend(h, lo, c, 3.0, 10)
    assert d[55] == -1  # sube
    assert d[-1] == 1  # baja
    giros = [k for k in range(1, len(d)) if d[k] != d[k - 1]]
    assert len(giros) >= 1 and giros[-1] > 60


def test_temporalidad_mayor_usa_la_ultima_vela_cerrada():
    tiempos = [k * 60 for k in range(45)]  # tres velas de 15 minutos
    c = [float(k) for k in range(45)]
    cierre, _ = R.temporalidad_mayor(tiempos, c, 15, 2)
    assert math.isnan(cierre[0]) and math.isnan(cierre[14])
    assert cierre[15] == 14.0 and cierre[29] == 14.0 and cierre[30] == 29.0


def test_en_un_paseo_al_azar_la_regla_no_gana_despues_del_spread():
    rnd = random.Random(7)
    precio, tiempos, minutos, o, h, lo, c = 2000.0, [], [], [], [], [], []
    for k in range(40000):
        camino = [precio] + [precio := precio + rnd.gauss(0, 0.35) for _ in range(6)]
        tiempos.append(k * 60)
        minutos.append(8 * 60 + k % 240)  # siempre en horario
        o.append(camino[0])
        h.append(max(camino))
        lo.append(min(camino))
        c.append(camino[-1])
    p = R.Parametros(cerrar_fin_horario=False)
    compra, venta, a, en_horario = R.senales(tiempos, minutos, o, h, lo, c, p)
    ops = R.simular(o, h, lo, c, compra, venta, a, en_horario, p)
    res = R.resumen(ops)
    assert res["operaciones"] > 50
    assert res["promedio_r"] < res["margen_r"]  # sin ventaja: el promedio no supera su margen


def test_el_script_de_pine_no_repinta_y_avisa_que_no_es_una_orden():
    texto = PINE.read_text(encoding="utf-8")
    assert texto.startswith("//@version=6")
    for linea in texto.splitlines():
        if "request.security(" in linea:
            assert "lookahead_on" in linea and re.search(r"\[1\]\s*,\s*lookahead", linea), linea
    assert "barstate.isconfirmed" in texto
    assert texto.count("señal de una regla, no una orden") >= 3
    assert "no es una orden" in texto


def test_los_valores_de_fabrica_del_script_y_de_la_replica_son_los_mismos():
    texto = PINE.read_text(encoding="utf-8")
    p = R.Parametros()

    def valor(nombre: str) -> str:
        m = re.search(rf"^{nombre} = input\.\w+\(([^,]+),", texto, re.M)
        assert m, nombre
        return m.group(1).strip().strip('"')

    assert valor("disparador") == p.disparador
    assert float(valor("stFactor")) == p.st_factor and int(valor("stAtr")) == p.st_atr
    assert (
        int(valor("emaTendenciaLargo")) == p.ema_tendencia
        and int(valor("htfEmaLargo")) == p.htf_ema
    )
    assert valor("htf") == str(p.htf_minutos) and float(valor("adxMinimo")) == p.adx_minimo
    assert valor("horario") == "0800-1200" and p.horario == (480, 720)
    # El ADX viene apagado desde el 01-12-2026: «quítele el ADX para que entre más».
    assert valor("usarAdx") == "false" and p.usar_adx is False
    assert int(valor("atrLargo")) == p.atr_largo and float(valor("atrMult")) == p.atr_mult
    assert float(valor("stopMinAtr")) == p.stop_min_atr
    assert (float(valor("r1")), float(valor("r2")), float(valor("r3"))) == p.r
    assert (float(valor("parte1Pct")), float(valor("parte2Pct"))) == p.partes_pct
    assert float(valor("spreadPrecio")) == p.spread


ESTRATEGIA = PINE.with_name("oro_pro_estrategia.pine")


def _valores_de_fabrica(texto: str) -> dict[str, str]:
    return {
        m.group(1): m.group(2).strip().strip('"')
        for m in re.finditer(r"^(\w+) = input\.\w+\(([^,]+),", texto, re.M)
    }


def test_la_estrategia_usa_la_misma_regla_que_el_indicador():
    indicador = _valores_de_fabrica(PINE.read_text(encoding="utf-8"))
    estrategia = _valores_de_fabrica(ESTRATEGIA.read_text(encoding="utf-8"))
    comunes = set(indicador) & set(estrategia)
    assert len(comunes) >= 30  # señal, filtros, stop y objetivos
    assert {k: estrategia[k] for k in comunes} == {k: indicador[k] for k in comunes}


def test_la_estrategia_cobra_el_spread_entra_al_cierre_y_no_repinta():
    texto = ESTRATEGIA.read_text(encoding="utf-8")
    assert texto.startswith("//@version=6")
    cabecera = next(linea for linea in texto.splitlines() if linea.startswith("strategy("))
    assert "process_orders_on_close = true" in cabecera  # entra al cierre de la vela de la señal
    assert "commission_type = strategy.commission.cash_per_contract" in cabecera
    assert "commission_value = 0.04" in cabecera  # 0,04 por onza por orden = 0,08 de spread
    assert "initial_capital = 100" in cabecera
    for linea in texto.splitlines():
        if "request.security(" in linea:
            if "rupturaH1()" in linea:
                continue  # el mapa de la Ruptura: la función ya devuelve lo de la vela anterior (abajo)
            assert re.search(r"\[1\]\s*,\s*lookahead = barmerge\.lookahead_on", linea), linea
    # La Ruptura del mapa (02-12-2026) devuelve solo valores de la última vela de 1 hora cerrada.
    cuerpo = texto.split("rupturaH1() =>", 1)[1].split("\n\n", 1)[0]
    retorno = cuerpo.strip().splitlines()[-1].strip()
    assert retorno.startswith("[") and all(
        v.strip().endswith("[1]") for v in retorno[1:-1].split(", ")
    )
    assert "barstate.isconfirmed" in texto
    assert "no lo que va a pasar" in texto and "ni da órdenes" in texto


def test_la_estrategia_avisa_cada_entrada_y_salida_en_una_alerta_por_vela():
    # «sí, arme las alertas en TradingView» (Yesid, 01-12-2026).
    texto = ESTRATEGIA.read_text(encoding="utf-8")
    llamadas = re.findall(r"^\s*alert\((.+)\)\s*$", texto, re.M)
    assert len(llamadas) == 1  # una sola alerta por vela, con todo lo que pasó en ella
    assert "alert.freq_once_per_bar_close" in llamadas[0]  # al cierre: no repinta
    assert "no una orden" in llamadas[0]
    for dato in ("· SL ", "· TP1 ", "· TP2 ", "· TP3 ", " lote, arriesga ", "· resultado "):
        assert dato in texto, dato
    assert "strategy.closedtrades.exit_comment(i)" in texto


def test_los_numeros_salen_a_la_colombiana_y_el_cero_no_sale_como_punto_cero_cero():
    # Con el formato "#.00" de Pine, el cero sale «.00», el saldo «7000.00» y el lote «.01»
    # (captura de Yesid del 30-11 a las 4:43 p. m.). Los dos scripts usan numero(): 0,00 · 7.000,00.
    for archivo in (PINE, ESTRATEGIA):
        texto = archivo.read_text(encoding="utf-8")
        assert not re.search(r'str\.tostring\([^)]*"#', texto), archivo.name
        assert "numero(float x, int decimales) =>" in texto, archivo.name
