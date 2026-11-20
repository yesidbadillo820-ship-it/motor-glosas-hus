"""Las posibles entradas del día: las mismas reglas que se miden, con lo que les falta."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import estrategias as e
from mercados.oro import planes

from .conftest import velas_al_azar

REGLAS = {
    "retroceso": lambda v, x: e.retroceso(v, x)[0],
    "ruptura": lambda v, x: e.ruptura(v, x, 2.0)[0],
    "rsi_macd": lambda v, x: e.rsi_macd(v, x)[0],
}


@pytest.mark.parametrize("semilla", [7, 11, 23])
@pytest.mark.parametrize("clave", list(REGLAS))
def test_se_da_hoy_coincide_dia_por_dia_con_la_senal_que_se_mide(clave, semilla):
    """Si aquí la regla fuera otra, la historia que se muestra al lado no sería la de esta regla."""
    velas = velas_al_azar(1400, semilla=semilla)
    x = e.calcular(velas)
    senal = REGLAS[clave](velas, x)
    vistos = {"compra": 0, "venta": 0, "nada": 0}
    for i in range(len(velas) - 1):
        if x.atr14[i] is None:
            continue
        decision = senal(i)
        plan = planes.evaluar(velas, x, i, clave)
        if decision is None:
            assert not plan["se_da_hoy"], (clave, i)
            vistos["nada"] += 1
        else:
            assert plan["se_da_hoy"], (clave, i)
            assert plan["lado"] == planes.LADOS[decision[0]], (clave, i)
            vistos[plan["lado"]] += 1
    # Que la prueba de verdad haya pasado por días con señal y sin señal.
    assert vistos["nada"] > 0
    assert vistos["compra"] + vistos["venta"] > 0, vistos


def _velas_bajistas(n: int = 260) -> list[Vela]:
    """Una caída lenta y pareja: medias ordenadas a la baja y el RSI hundido."""
    velas, precio = [], 2000.0
    for k in range(n):
        apertura = precio
        precio *= 0.997
        velas.append(
            Vela(
                date(2024, 1, 1) + timedelta(days=k),
                apertura,
                apertura * 1.002,
                precio * 0.998,
                precio,
            )
        )
    return velas


def test_lo_que_falta_trae_el_nivel_exacto_y_no_inventa_niveles():
    velas = _velas_bajistas()
    hoy = planes.de_hoy(velas)
    retro = next(p for p in hoy["planes"] if p["clave"] == "retroceso")
    assert retro["lado"] == "venta"
    assert not retro["se_da_hoy"]
    x = e.calcular(velas)
    nivel = planes.numero(x.ema20[-1])
    assert any(nivel in f for f in retro["falta"]), retro["falta"]
    # El stop va bajo la vela del día de la señal: sin señal no hay niveles.
    assert retro["niveles"] is None


def test_la_de_rsi_y_macd_da_su_stop_por_adelantado_y_lo_marca_hipotetico():
    velas = _velas_bajistas()
    x = e.calcular(velas)
    plan = planes.evaluar(velas, x, len(velas) - 1, "rsi_macd")
    assert plan["lado"] == "compra"  # el RSI está en sobreventa
    assert not plan["se_da_hoy"]  # el MACD no cruzó: la caída es pareja
    n = plan["niveles"]
    assert n["hipotetico"] is True
    assert n["riesgo_onza"] == pytest.approx(1.5 * x.atr14[-1], abs=0.01)
    assert n["stop"] == pytest.approx(velas[-1].cierre - 1.5 * x.atr14[-1], abs=0.01)
    assert n["objetivos"][0]["precio"] == pytest.approx(
        velas[-1].cierre + 3 * x.atr14[-1], abs=0.02
    )
    # 0,01 lote = 1 onza; el 1 % de la cuenta es el riesgo por 100.
    assert n["riesgo_lote_minimo"] == n["riesgo_onza"]
    assert n["capital_para_1pct"] == pytest.approx(100 * 1.5 * x.atr14[-1], abs=0.01)


def test_cuando_la_regla_se_da_los_niveles_salen_de_la_vela_del_dia():
    velas = velas_al_azar(1400, semilla=7)
    x = e.calcular(velas)
    senal = e.ruptura(velas, x, 2.0)[0]
    i = next(k for k in range(len(velas) - 1) if x.atr14[k] is not None and senal(k))
    plan = planes.evaluar(velas, x, i, "ruptura")
    n = plan["niveles"]
    lado = 1 if plan["lado"] == "compra" else -1
    esperado = (
        velas[i].minimo - 0.1 * x.atr14[i] if lado > 0 else velas[i].maximo + 0.1 * x.atr14[i]
    )
    assert n["hipotetico"] is False
    assert n["stop"] == pytest.approx(esperado, abs=0.01)
    assert [o["veces"] for o in n["objetivos"]] == [2.0, 3.0]
    assert plan["falta"] == []


def test_sin_indicadores_todavia_no_hay_entradas():
    velas = velas_al_azar(120)
    hoy = planes.de_hoy(velas)
    assert hoy["alguno_se_da"] is False
    assert all(p["lado"] is None and p["niveles"] is None for p in hoy["planes"])
    assert hoy["dias_como_hoy"] is None


def test_la_historia_de_cada_plan_es_la_de_su_lado():
    velas = velas_al_azar(1600)
    medicion = e.medir_todo(velas, None, desde_rango=velas[0].fecha)
    hoy = planes.de_hoy(velas, medicion)
    for p in hoy["planes"]:
        if not p["lado"]:
            continue
        for h in p["historia"]:
            senal = next(s for s in medicion["senales"] if s["nombre"] == h["nombre"])
            assert h["casos"] == senal["por_lado"][p["lado"]]["casos"]
    # La ruptura trae sus dos salidas (2R y 3R).
    ruptura = next(p for p in hoy["planes"] if p["clave"] == "ruptura")
    if ruptura["lado"]:
        assert len(ruptura["historia"]) == 2


def test_el_aviso_dice_que_no_son_recomendaciones():
    hoy = planes.de_hoy(velas_al_azar(400))
    assert "No son recomendaciones" in hoy["aviso"]
    assert "La decisión es suya" in hoy["aviso"]


def test_el_aviso_repite_el_veredicto_que_dio_la_medicion_no_uno_escrito_a_mano():
    def medicion(veredicto_retroceso: str) -> dict:
        return {
            "desde_senales": "2009-01-01",
            "senales": [
                {"clave": "retroceso", "nombre": "Retroceso", "veredicto": veredicto_retroceso},
                {
                    "clave": "rsi_macd",
                    "nombre": "RSI y MACD",
                    "veredicto": "NO SE DISTINGUE DEL AZAR",
                },
            ],
        }

    nadie = planes.aviso(medicion("PEOR QUE ENTRAR CUALQUIER DÍA"))
    assert "ninguna de estas reglas le ganó" in nadie and "01-01-2009" in nadie
    una = planes.aviso(medicion("MEJOR QUE ENTRAR CUALQUIER DÍA"))
    assert "ninguna" not in una and "solo Retroceso" in una
    sin_medir = planes.aviso(None)
    assert "le ganó" not in sin_medir and "La decisión es suya" in sin_medir


# ------------------------------------------------------------ días como hoy
def test_los_episodios_cuentan_rachas_no_dias():
    assert planes._episodios([]) == 0
    assert planes._episodios([10, 11, 12, 13]) == 1
    assert planes._episodios([10, 30]) == 1  # 20 sesiones después: la misma racha
    assert planes._episodios([10, 31]) == 2
    assert planes._episodios([1, 2, 50, 51, 200]) == 3


def test_dias_como_hoy_con_pocos_episodios_dice_muestra_insuficiente():
    velas = velas_al_azar(1600)
    x = e.calcular(velas)
    dias = planes.dias_como_hoy(velas, x)
    assert dias is not None
    assert dias["horizontes"], dias
    for h in dias["horizontes"]:
        assert h["bajo"] <= h["media"] <= h["alto"]
        if h["episodios"] < planes.CASOS_MINIMOS:
            assert h["veredicto"] == "MUESTRA INSUFICIENTE"
        assert h["casos"] >= h["episodios"]


def test_dias_como_hoy_entra_al_dia_siguiente_y_no_cuenta_el_de_hoy():
    """Con una serie armada a mano, la cuenta se puede hacer con lápiz.

    30 días, todos «en sobreventa y bajo la media de 190». Se entra a la
    apertura del día siguiente (como podría hacerlo una persona) y se sale al
    cierre `n` sesiones después. El día de hoy no es un caso: todavía no tiene
    futuro.
    """
    n_dias = 30
    velas = [
        Vela(date(2026, 1, 1) + timedelta(days=k), 100.0 + k, 101.0 + k, 99.0 + k, 100.5 + k)
        for k in range(n_dias)
    ]
    nada = [None] * n_dias
    x = e.Indicadores(
        cierres=[v.cierre for v in velas],
        ema20=nada,
        ema50=nada,
        ema190=[1000.0] * n_dias,
        rsi14=[20.0] * n_dias,
        atr14=nada,
        macd=nada,
        macd_senal=nada,
        techo20=nada,
        piso20=nada,
    )
    dias = planes.dias_como_hoy(velas, x, horizontes=(5,))
    assert dias["dias"] == n_dias - 1  # hoy no cuenta
    assert dias["episodios"] == 1
    h = dias["horizontes"][0]
    hoy = n_dias - 1
    esperados = [
        (velas[k + 5].cierre / velas[k + 1].apertura - 1) * 100 for k in range(hoy) if k + 5 <= hoy
    ]
    assert h["casos"] == len(esperados) == 25
    assert h["media"] == pytest.approx(sum(esperados) / len(esperados), abs=0.005)
    assert h["sube_pct"] == 100.0
    assert h["veredicto"] == "MUESTRA INSUFICIENTE"
