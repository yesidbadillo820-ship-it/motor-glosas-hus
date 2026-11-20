"""Factores y riesgo: la regla se compara con los datos, y las cuentas de las guías cuadran."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import factores, riesgo
from mercados.oro.fuentes import SemanaCOT
from mercados.oro.series import Serie

from .conftest import velas_al_azar


def _serie(clave: str, unidad: str, puntos) -> Serie:
    return Serie(clave, clave, unidad, "prueba", tuple(puntos))


# ------------------------------------------------------------------ factores
def test_si_el_dolar_va_al_reves_del_oro_la_regla_se_cumple():
    velas = velas_al_azar(1300)
    dolar = [(v.fecha, 10000.0 / v.cierre) for v in velas]  # exactamente al revés
    lectura = factores.leer_factores(velas, {"dolar": _serie("dolar", "puntos", dolar)})[0]
    tres = lectura["correlaciones"]["ultimos_3_anios"]
    assert tres["r"] < -0.95 and tres["distinta_de_cero"]
    assert "sí se cumplió" in lectura["lectura"]


def test_si_no_hay_relacion_lo_dice_y_no_inventa_una():
    velas = velas_al_azar(1300)
    rnd = random.Random(2)
    tasa, x = [], 2.0
    for v in velas:
        x += rnd.gauss(0, 0.03)
        tasa.append((v.fecha, x))
    lectura = factores.leer_factores(velas, {"tasa_real": _serie("tasa_real", "%", tasa)})[0]
    assert "no se distingue de cero" in lectura["lectura"]
    assert lectura["unidad_cambio"] == "pb"


def test_factor_sin_datos_no_sale():
    velas = velas_al_azar(300)
    assert factores.leer_factores(velas, {"vix": _serie("vix", "puntos", [])}) == []


def test_la_tasa_de_la_fed_no_se_correlaciona_porque_casi_nunca_cambia():
    velas = velas_al_azar(300)
    fed = _serie("tasa_fed", "%", [(v.fecha, 3.88) for v in velas])
    lectura = factores.leer_factores(velas, {"tasa_fed": fed})[0]
    assert lectura["correlaciones"] == {}
    assert "casi no se movió" in lectura["lectura"]


def test_el_balance_cuenta_empujes_segun_la_regla():
    lecturas = [
        {"nombre": "A", "empuje_mes": 1},
        {"nombre": "B", "empuje_mes": -1},
        {"nombre": "C", "empuje_mes": -1},
        {"nombre": "D", "empuje_mes": 0},
    ]
    assert factores.balance(lecturas) == {"a_favor": ["A"], "en_contra": ["B", "C"]}


def test_el_precio_real_usa_el_ultimo_ipc_publicado():
    def mes(i: int, dia: int) -> date:
        return date(2024 + i // 12, i % 12 + 1, dia)

    velas = [Vela(mes(i, 15), 100, 100, 100, 100) for i in range(30)]  # ene-2024 a jun-2026
    ipc = _serie("ipc", "índice", [(mes(i, 1), 100.0 + i) for i in range(25)])  # hasta ene-2026
    real = factores.precio_real(velas, ipc)
    # Con el precio quieto y la inflación subiendo, el precio real de hoy queda
    # entre los más bajos, y el más alto es el del primer mes (100 × 124 / 100).
    assert real["precio_real_hoy"] == pytest.approx(100.0)
    assert real["percentil_desde_2000"] < 20
    assert real["maximo_real"] == pytest.approx(124.0)
    assert real["mes_maximo_real"] == "2024-01"
    assert factores.precio_real(velas, None) is None


def test_el_posicionamiento_de_los_fondos():
    semanas = [
        SemanaCOT(date(2026, 1, 6) + timedelta(weeks=k), 400000, 100000 + 1000 * k, 20000, 0, 0)
        for k in range(20)
    ]
    pos = factores.posicionamiento(semanas)
    assert pos["fondos_neto"] == 119000 - 20000
    assert pos["cambio_neto_4_semanas"] == 4000
    assert pos["percentil_3_anios"] > 95  # la última es la más alta
    assert factores.posicionamiento(semanas[:5]) is None


def test_cambios_del_oro_en_cada_ventana():
    velas = [
        Vela(date(2025, 1, 1) + timedelta(days=i), 100 + i, 100 + i, 100 + i, 100 + i)
        for i in range(300)
    ]
    c = factores.cambio_del_oro(velas)
    assert c["dia"] == pytest.approx(100 * (399 / 398 - 1), abs=0.01)
    assert c["anio"] is not None and c["en_el_anio"] is not None


# ------------------------------------------------------------------ riesgo (FBS y UIDE)
def test_el_ejemplo_de_fbs_da_0_2_lotes():
    """FBS, pág. 20: 10.000 USD, 1 % de riesgo, stop de 5 USD → 0,2 lotes."""
    p = riesgo.tamano_posicion(10000, 1, 5, 4000, 20)
    assert p.lotes == 0.2
    assert p.perdida_si_toca_el_stop == pytest.approx(100.0)
    assert p.margen == pytest.approx(4000.0)


def test_el_margen_de_fbs_da_20000():
    """FBS, pág. 22: un lote a 4.000 USD con 1:20 pide unos 20.000 USD."""
    assert riesgo.margen(1, 4000, 20) == pytest.approx(20000.0)


def test_el_resultado_de_fbs_con_costos():
    """FBS, pág. 23: 0,10 lotes de 4.000 a 4.005 → 50 brutos, 2 de diferencial, 45-47 netos."""
    r = riesgo.resultado(0.10, 4000, 4005, diferencial_usd=0.20, swap_por_dia=2.0, dias=1)
    assert r == {"bruto": 50.0, "diferencial": 2.0, "swap": 2.0, "neto": 46.0}


def test_el_tamano_se_redondea_hacia_abajo():
    # 1.000 × 1 % = 10 USD; con stop de 7 USD caben 0,0142… lotes → 0,01, nunca 0,02.
    p = riesgo.tamano_posicion(1000, 1, 7, 4000, 100)
    assert p.lotes == 0.01
    assert p.perdida_si_toca_el_stop <= 10.0


def test_datos_invalidos_se_rechazan():
    for malos in ((0, 1, 5, 4000, 20), (1000, -1, 5, 4000, 20), (1000, 1, 0, 4000, 20)):
        with pytest.raises(ValueError):
            riesgo.tamano_posicion(*malos)


def test_el_plan_de_la_tesis_de_la_uide():
    """4 % diario con tope de pérdida del 10 %: hay que acertar el 72,9 % solo para no perder."""
    e = riesgo.evaluar_plan(4, 10, 60, 200)
    assert e["aciertos_para_quedar_igual_pct"] == 72.9
    assert e["aciertos_sin_compuesto_pct"] == 71.4
    assert e["capital_si_acierta_todos"] == pytest.approx(2103.93, abs=0.01)  # la tabla dice 2.104
    assert e["veces_en_un_anio"] > 19000
    assert e["dias_seguidos_perdiendo_que_borran_la_mitad"] == 7
    with pytest.raises(ValueError):
        riesgo.evaluar_plan(4, 100, 60)


def test_la_tabla_de_la_uide_no_cuadra():
    """50 pips con 0,02 lotes son 1 USD (pip 0,01) o 10 USD (pip 0,10): nunca 8."""
    assert riesgo.resultado_en_pips(50, 0.02, 0.01) == pytest.approx(1.0)
    assert riesgo.resultado_en_pips(50, 0.02, 0.10) == pytest.approx(10.0)


def test_el_ejemplo_de_oro_docx_un_1_por_ciento_borra_la_cuenta():
    assert riesgo.apalancamiento_que_borra(100) == pytest.approx(1.0)
    assert riesgo.apalancamiento_que_borra(20) == pytest.approx(5.0)


def test_frecuencia_y_tabla_de_apalancamiento_con_datos_armados():
    velas, precio = [], 100.0
    cambios = [0.0, 0.012, -0.012, 0.003, -0.025, 0.06]
    for i, c in enumerate(cambios):
        precio *= 1 + c
        velas.append(Vela(date(2026, 1, 1) + timedelta(days=i), precio, precio, precio, precio))
    f = riesgo.frecuencia_de_movimientos(velas)
    uno = next(u for u in f["umbrales"] if u["pct"] == 1.0)
    assert uno["dias_cierre"] == 4  # 1,2 %, 1,2 %, 2,5 % y 6 %
    assert f["peor_dia"]["pct"] == pytest.approx(-2.5)
    tabla = {t["apalancamiento"]: t for t in riesgo.tabla_apalancamiento(velas)}
    assert tabla[100]["dias_que_lo_borraron_al_cierre"] == 2  # las dos caídas de 1 % o más
    assert tabla[20]["dias_que_lo_borraron_al_cierre"] == 0


def test_stop_por_atr():
    velas = [Vela(date(2026, 1, 1) + timedelta(days=i), 100, 101, 99, 100) for i in range(20)]
    s = riesgo.stop_por_atr(velas, 1.5)
    assert s["atr"] == pytest.approx(2.0) and s["stop_usd"] == pytest.approx(3.0)
    assert riesgo.stop_por_atr(velas[:5]) is None
