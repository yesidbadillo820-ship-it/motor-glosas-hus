"""La medición de las estrategias: sin mirar el futuro, con costos y contra la tasa base."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import estrategias as e

from .conftest import velas_al_azar


def _v(i: int, a: float, h: float, lo: float, c: float) -> Vela:
    return Vela(date(2026, 1, 5) + timedelta(days=i), a, h, lo, c)


# ------------------------------------------------------------------ la salida
def test_si_toca_stop_y_objetivo_el_mismo_dia_cuenta_el_stop():
    velas = [_v(0, 100, 106, 94, 100)]
    j, precio, motivo = e.salir(velas, 0, 1, e.Plan(stop=95, objetivo=105, sesiones=5))
    assert (j, precio, motivo) == (0, 95, "stop")


def test_un_hueco_que_salta_el_stop_sale_a_la_apertura():
    velas = [_v(0, 100, 101, 99, 100), _v(1, 90, 91, 89, 90)]
    j, precio, motivo = e.salir(velas, 0, 1, e.Plan(stop=95, objetivo=110, sesiones=5))
    assert (j, precio, motivo) == (1, 90, "stop (hueco)")


def test_venta_que_llega_al_objetivo():
    velas = [_v(0, 100, 101, 99, 100), _v(1, 99, 99.5, 93, 94)]
    j, precio, motivo = e.salir(velas, 0, -1, e.Plan(stop=103, objetivo=94, sesiones=5))
    assert (j, precio, motivo) == (1, 94, "objetivo")


def test_sale_por_tiempo_al_cierre():
    velas = [_v(i, 100, 101, 99, 100 + i * 0.1) for i in range(10)]
    j, precio, motivo = e.salir(velas, 0, 1, e.Plan(stop=90, objetivo=None, sesiones=3))
    assert (j, motivo) == (2, "tiempo") and precio == pytest.approx(100.2)


def test_no_hay_operacion_si_la_apertura_ya_paso_el_stop():
    velas = [_v(0, 94, 95, 93, 94)]
    assert e.operar(velas, 0, 1, e.Plan(stop=95, objetivo=None, sesiones=5), e.Costos()) is None


def test_los_costos_se_restan_y_el_swap_solo_en_las_compras():
    velas = [_v(0, 100, 106, 99, 105), _v(1, 105, 111, 104, 110)]
    plan = e.Plan(stop=90, objetivo=110, sesiones=5)
    costos = e.Costos(diferencial_usd=0.5, swap_anual_pct=36.5)  # 0,1 % por noche
    compra = e.operar(velas, 0, 1, plan, costos)
    # +10 % bruto, −0,5 % de diferencial (0,5 sobre 100), −0,1 % de una noche.
    assert compra.rendimiento == pytest.approx(10 - 0.5 - 0.1)
    venta = e.operar(velas, 0, -1, e.Plan(stop=120, objetivo=80, sesiones=2), costos)
    assert venta.rendimiento == pytest.approx(-10 - 0.5)  # la venta no paga swap


# ------------------------------------------------------------------ sin mirar el futuro
@pytest.mark.parametrize("estrategia", ["retroceso", "ruptura", "rsi_macd"])
def test_las_senales_no_miran_el_futuro(estrategia):
    velas = velas_al_azar(900, semilla=4)
    corte = 700
    alteradas = velas[:corte] + [
        replace(
            v,
            apertura=v.apertura * 1.3,
            maximo=v.maximo * 1.3,
            minimo=v.minimo * 1.3,
            cierre=v.cierre * 1.3,
        )
        for v in velas[corte:]
    ]

    def decisiones(serie):
        x = e.calcular(serie)
        if estrategia == "retroceso":
            senal, _ = e.retroceso(serie, x)
        elif estrategia == "ruptura":
            senal, _ = e.ruptura(serie, x, 2.0)
        else:
            senal, _ = e.rsi_macd(serie, x)
        salida = []
        for i in range(corte - 1):
            d = senal(i)
            salida.append(None if d is None else d[0])
        return salida

    assert decisiones(velas) == decisiones(alteradas)


# ------------------------------------------------------------------ contra la tasa base
def test_con_datos_al_azar_ninguna_estrategia_le_gana_a_entrar_cualquier_dia():
    """En un paseo al azar no puede haber señal. Si alguna «ganara», la medición
    estaría mal hecha (la misma prueba que se le hizo a las velas el 31-08)."""
    for semilla in (1, 2, 3):
        m = e.medir_todo(velas_al_azar(3000, semilla=semilla), desde_rango=None)
        for s in m["senales"]:
            assert s["veredicto"] != "MEJOR QUE ENTRAR CUALQUIER DÍA", (semilla, s["nombre"])


def test_la_medicion_completa_trae_todo_y_corrige_por_22_preguntas(oro_velas):
    sp = [(v.fecha, 4000 + i) for i, v in enumerate(oro_velas)]
    m = e.medir_todo(oro_velas, sp, desde_rango=None)
    assert m["pruebas"] == e.PRUEBAS == 22
    assert {s["clave"] for s in m["senales"]} == {
        "retroceso",
        "ruptura_2r",
        "ruptura_3r",
        "rsi_macd",
    }
    assert len(m["meses"]) == 12
    assert m["cruce"]["clave"] == "cruce" and m["refugio"]["clave"] == "refugio_panico"
    for s in m["senales"]:
        if s["casos"]:
            assert s["base_casos"] > s["casos"]  # la base entra todos los días


def test_desde_2009_si_el_precio_es_de_yahoo():
    velas = velas_al_azar(400)
    velas = [replace(v, fecha=date(2008, 6, 2) + timedelta(days=i)) for i, v in enumerate(velas)]
    m = e.medir_todo(velas, desde_rango=e.RANGO_CONFIABLE_DESDE)
    assert m["desde_senales"] == "2009-01-01"
    for s in m["senales"]:
        if s.get("desde"):
            assert s["desde"] >= "2009-01-01"


def test_menos_de_30_casos_es_muestra_insuficiente():
    assert e._veredicto(29, 5.0, 9.0, 1.0) == "MUESTRA INSUFICIENTE"
    assert e._veredicto(30, 1.5, 9.0, 1.0) == "MEJOR QUE ENTRAR CUALQUIER DÍA"
    assert e._veredicto(30, -3.0, 0.5, 1.0) == "PEOR QUE ENTRAR CUALQUIER DÍA"
    assert e._veredicto(30, 0.5, 3.0, 1.0) == "NO SE DISTINGUE DEL AZAR"


def test_tras_maximo_el_veredicto_es_por_rachas_no_por_meses():
    """Muchos meses con récord seguidos son UNA racha: no son casos independientes."""
    velas, precio = [], 900.0
    d = date(2008, 1, 2)
    for _ in range(1500):
        precio *= 1.0015  # sube siempre: récord casi todos los meses, una sola racha
        velas.append(Vela(d, precio, precio, precio, precio))
        d += timedelta(days=1)
    tm = e.tras_maximo(velas, e.PRUEBAS)
    assert tm["episodios"] == 1
    assert tm["meses_con_record"] > 30
    assert all(h["veredicto"] == "MUESTRA INSUFICIENTE" for h in tm["horizontes"] if h["casos"])


def test_los_meses_se_comparan_con_un_mes_cualquiera():
    velas, precio = [], 100.0
    d = date(2000, 1, 1)
    while d < date(2010, 1, 1):
        precio *= 1.004 if d.month == 1 else 0.9999
        velas.append(Vela(d, precio, precio, precio, precio))
        d += timedelta(days=1)
    meses = {m["nombre"]: m for m in e.meses(velas, e.PRUEBAS)}
    assert meses["enero"]["media"] > meses["junio"]["media"]
    assert meses["enero"]["veredicto"] == "MUESTRA INSUFICIENTE"  # 10 años no alcanzan


def test_refugio_compara_el_oro_en_los_dias_de_panico():
    velas = []
    for i in range(60):
        c = 100.0 + (i % 2)
        velas.append(Vela(date(2024, 1, 1) + timedelta(days=i), c, c, c, c))
    sp = [(v.fecha, 5000.0 * (0.97 if i % 10 == 9 else 1.0)) for i, v in enumerate(velas)]
    r = e.refugio(velas, sp, e.PRUEBAS)
    assert r["horizontes"][0]["casos"] > 0
    assert r["horizontes"][0]["base_casos"] > r["horizontes"][0]["casos"]


def test_el_cruce_de_medias_se_compara_con_comprar_y_mantener(oro_velas):
    c = e.cruce_medias(oro_velas, e.calcular(oro_velas), e.Costos())
    for clave in ("rendimiento_anual", "rendimiento_anual_mantener", "peor_caida", "tiempo_dentro"):
        assert c[clave] is not None
    assert c["veredicto"] in ("MUESTRA INSUFICIENTE", "VER CIFRAS")
