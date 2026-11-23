"""Las series y las correlaciones: cambios, nunca niveles; siempre con su margen."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from mercados.oro.series import (
    Serie,
    cambio,
    cambio_en,
    correlacion,
    pares_semanales,
    percentil,
    ultimo_de_cada_semana,
)


def test_una_tasa_cambia_en_puntos_basicos_y_un_precio_en_porcentaje():
    assert cambio(2.50, 2.75, "%") == pytest.approx(25.0)
    assert cambio(100.0, 110.0, "USD/onza") == pytest.approx(10.0)
    assert cambio(0.0, 5.0, "puntos") is None  # precio en cero: no se divide


def test_cambio_en_n_datos_atras():
    puntos = [
        (date(2026, 1, d), float(v)) for d, v in zip(range(1, 6), (10, 11, 12, 13, 15), strict=True)
    ]
    assert cambio_en(puntos, 1, "x") == pytest.approx(100 * (15 / 13 - 1))
    assert cambio_en(puntos, 10, "x") is None


def test_la_serie_no_acepta_fechas_desordenadas_ni_repetidas():
    with pytest.raises(ValueError):
        Serie("a", "A", "%", "prueba", ((date(2026, 1, 2), 1.0), (date(2026, 1, 1), 2.0)))
    with pytest.raises(ValueError):
        Serie("a", "A", "%", "prueba", ((date(2026, 1, 1), 1.0), (date(2026, 1, 1), 2.0)))


def test_el_ultimo_dato_de_cada_semana():
    puntos = [
        (date(2026, 11, 16) + timedelta(days=i), float(i)) for i in range(10)
    ]  # lun 16 a mié 25
    semanas = ultimo_de_cada_semana(puntos)
    assert semanas == [(date(2026, 11, 22), 6.0), (date(2026, 11, 25), 9.0)]


def test_los_pares_semanales_saltan_las_semanas_que_faltan():
    lunes = date(2026, 1, 5)
    a = [(lunes + timedelta(weeks=k), 100.0 + k) for k in range(6)]
    b = [(lunes + timedelta(weeks=k), 1.0 + k * 0.1) for k in range(6) if k != 3]
    pares = pares_semanales(a, "USD", b, "%")
    # Faltó la semana 3 en B: no se arma el par 2→3 ni el 3→4.
    assert [p[0] for p in pares] == [lunes + timedelta(weeks=k) for k in (1, 2, 5)]


def test_correlacion_perfecta_y_ausente():
    xs = [float(i % 7) for i in range(60)]
    r = correlacion(xs, [-x for x in xs])
    assert r.r == pytest.approx(-1.0)
    assert r.distinta_de_cero
    rnd = random.Random(5)
    azar = correlacion([rnd.gauss(0, 1) for _ in range(200)], [rnd.gauss(0, 1) for _ in range(200)])
    assert not azar.distinta_de_cero  # dos series al azar no tienen relación


def test_sin_datos_suficientes_no_hay_correlacion():
    assert correlacion([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]) is None
    assert correlacion([1.0] * 30, [float(i) for i in range(30)]) is None  # sin variación


def test_probar_muchas_correlaciones_a_la_vez_ensancha_el_margen():
    rnd = random.Random(1)
    xs = [rnd.gauss(0, 1) for _ in range(100)]
    ys = [x * 0.3 + rnd.gauss(0, 1) for x in xs]
    una, veinte = correlacion(xs, ys, pruebas=1), correlacion(xs, ys, pruebas=20)
    assert veinte.alto - veinte.bajo > una.alto - una.bajo
    assert una.r == veinte.r


def test_percentil():
    assert percentil([1, 2, 3, 4], 4) == pytest.approx(87.5)
    assert percentil([], 1) is None
