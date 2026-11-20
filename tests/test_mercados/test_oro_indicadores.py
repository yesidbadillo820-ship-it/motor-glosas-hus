"""Los indicadores del bot del oro, contra casos calculados a mano y publicados."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import indicadores as ind

#: El ejemplo de cálculo del RSI que publica StockCharts (ChartSchool), con
#: los 19 valores que da. Si el RSI del bot no los reproduce, no es el RSI de
#: Wilder que usan las plataformas.
CIERRES_STOCKCHARTS = [
    44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433,
    46.0826, 45.8931, 46.0328, 45.6140, 46.2820, 46.2820, 46.0028, 46.0328, 46.4116,
    46.2222, 45.6439, 46.2122, 46.2521, 45.7137, 46.4515, 45.7835, 45.3548, 44.0288,
    44.1783, 44.2181, 44.5672, 43.4205, 42.6628, 43.1314,
]  # fmt: skip
RSI_STOCKCHARTS = [
    70.53, 66.32, 66.55, 69.41, 66.36, 57.97, 62.93, 63.26, 56.06, 62.38,
    54.71, 50.42, 39.99, 41.46, 41.87, 45.46, 37.30, 33.08, 37.77,
]  # fmt: skip


def test_el_rsi_reproduce_el_ejemplo_publicado():
    valores = ind.rsi(CIERRES_STOCKCHARTS, 14)
    assert valores[:14] == [None] * 14
    assert valores[14:] == pytest.approx(RSI_STOCKCHARTS, abs=0.01)


def test_rsi_sin_bajadas_es_100_y_plano_es_50():
    assert ind.rsi(list(range(1, 20)), 14)[-1] == 100.0
    assert ind.rsi([5.0] * 20, 14)[-1] == 50.0


def test_media_simple_y_exponencial_a_mano():
    assert ind.sma([1, 2, 3, 4, 5], 3) == [None, None, 2.0, 3.0, 4.0]
    # EMA de 3: semilla = media de las 3 primeras (2); alfa = 0,5.
    assert ind.ema([1, 2, 3, 4, 5, 6], 3) == [None, None, 2.0, 3.0, 4.0, 5.0]
    assert ind.ema([1, 2], 3) == [None, None]
    with pytest.raises(ValueError):
        ind.sma([1, 2, 3], 0)


def _vela(i: int, a: float, h: float, lo: float, c: float) -> Vela:
    return Vela(date(2026, 1, 1) + timedelta(days=i), a, h, lo, c)


def test_rango_verdadero_cuenta_el_hueco_con_el_cierre_anterior():
    velas = [_vela(0, 10, 11, 9, 10), _vela(1, 13, 14, 12.5, 13.5), _vela(2, 13, 13.2, 11, 12)]
    # Día 2: el máximo (14) quedó 4 por encima del cierre anterior (10).
    # Día 3: el mínimo (11) quedó 2,5 por debajo del cierre anterior (13,5).
    assert ind.rango_verdadero(velas) == pytest.approx([2.0, 4.0, 2.5])


def test_atr_de_wilder_a_mano():
    velas = [_vela(i, 10, 11, 9, 10) for i in range(5)]  # rango 2 todos los días
    assert ind.atr(velas, 3) == pytest.approx([None, None, 2.0, 2.0, 2.0])
    velas.append(_vela(5, 10, 15, 9, 10))  # rango 6
    # (2 × 2 + 6) / 3 = 3,333…
    assert ind.atr(velas, 3)[-1] == pytest.approx(10 / 3)


def test_macd_histograma_es_linea_menos_senal():
    cierres = [100 + (i % 7) * 1.5 + i * 0.1 for i in range(80)]
    linea, senal, hist = ind.macd(cierres)
    assert linea[24] is None and linea[25] is not None
    primera_senal = next(i for i, v in enumerate(senal) if v is not None)
    assert primera_senal == 25 + 9 - 1
    for a, b, h in zip(linea, senal, hist, strict=True):
        if h is not None:
            assert h == pytest.approx(a - b)


def test_bollinger_de_una_serie_plana_cierra_las_bandas():
    media, arriba, abajo = ind.bollinger([50.0] * 25)
    assert media[-1] == arriba[-1] == abajo[-1] == 50.0


def test_el_techo_previo_no_incluye_el_dia_de_hoy():
    maximos = [1, 5, 3, 9, 2]
    assert ind.maximo_previo(maximos, 2) == [None, None, 5, 5, 9]
    assert ind.minimo_previo([4, 2, 6, 1, 7], 2) == [None, None, 2, 2, 1]


def test_caida_desde_el_maximo():
    assert ind.caida_desde_maximo([100, 110, 99, 121]) == pytest.approx([0, 0, -10, 0])


def test_volatilidad_anual():
    assert ind.volatilidad_anual([100.0], 21) is None
    crecimiento_parejo = [100 * 1.001**i for i in range(40)]
    assert ind.volatilidad_anual(crecimiento_parejo, 21) == pytest.approx(0.0, abs=1e-9)


# ------------------------------------------------- los del banco de estrategias
def _subida(n: int = 40) -> list[Vela]:
    """Sube un dólar por sesión; cada vela va de x−1 a x+1 y cierra en x+0,5."""
    return [
        Vela(date(2026, 1, 1) + timedelta(days=k), 10.0 + k, 11.0 + k, 9.0 + k, 10.5 + k)
        for k in range(n)
    ]


def test_estocastico_a_mano_y_rango_cero():
    k, d = ind.estocastico(_subida(), 14, 3)
    assert k[:13] == [None] * 13
    # Máximo de las 14: 24; mínimo: 9; cierre 23,5 → 14,5 / 15.
    assert k[13] == pytest.approx(100 * 14.5 / 15)
    assert d[15] == pytest.approx(100 * 14.5 / 15) and d[14] is None
    plana = [Vela(date(2026, 1, 1) + timedelta(days=k), 5, 5, 5, 5) for k in range(10)]
    assert ind.estocastico(plana, 5, 3)[0][4] == 50.0


def test_dmi_en_una_subida_pareja():
    adx, mas, menos = ind.dmi(_subida(), 14)
    # Cada sesión sube un dólar de máximo (+DM = 1) con un rango verdadero de 2.
    assert mas[39] == pytest.approx(50.0) and menos[39] == pytest.approx(0.0)
    assert adx[26] is None and adx[27] == pytest.approx(100.0)
    bajada = [
        Vela(v.fecha, -v.apertura + 100, -v.minimo + 100, -v.maximo + 100, -v.cierre + 100)
        for v in _subida()
    ]
    _, mas_b, menos_b = ind.dmi(bajada, 14)
    assert mas_b[39] == pytest.approx(0.0) and menos_b[39] == pytest.approx(50.0)


def test_sar_a_mano_y_se_voltea_al_tocarlo():
    valor, lado = ind.sar(_subida(), 0.02, 0.2)
    # Arranca en el mínimo de las dos primeras (9) y no puede entrar en el rango de las dos anteriores.
    assert valor[2] == pytest.approx(9.0)
    assert valor[3] == pytest.approx(9.0 + 0.04 * (13 - 9))
    assert lado[39] == 1
    velas = _subida(20) + [Vela(date(2026, 3, 1), 20.0, 20.0, 5.0, 6.0)]
    valor, lado = ind.sar(velas, 0.02, 0.2)
    assert lado[19] == 1 and lado[20] == -1
    assert valor[20] is not None and velas[20].minimo <= valor[20]


def test_rango_estrecho_es_mas_angosto_que_las_anteriores():
    velas = _subida(10) + [Vela(date(2026, 2, 1), 20.0, 20.5, 19.8, 20.2)]
    nr = ind.rango_estrecho(velas, 7)
    assert nr[-1] is True
    assert not any(nr[:-1])  # rangos iguales: ninguna es más angosta
