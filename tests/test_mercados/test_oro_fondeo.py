"""El simulador del reto de fondeo, con operaciones armadas a mano."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import banco, fondeo

REGLAS = fondeo.ReglasFondeo(dias_minimos=1)


def _mercado(n: int = 30, bajo: dict[int, float] | None = None) -> banco.Mercado:
    """Velas planas en 100 (rango 99-101); `bajo` cambia el mínimo de algunas sesiones."""
    bajo = bajo or {}
    return banco.Mercado(
        [
            Vela(date(2024, 1, 1) + timedelta(days=k), 100, 101, bajo.get(k, 99), 100)
            for k in range(n)
        ]
    )


def _op(
    entra: int, sale: int, salida: float, stop: float = 98.0, motivo: str = "tiempo"
) -> banco.Op:
    return banco.Op(entra, sale, 1, 100.0, salida, stop, motivo, (salida / 100.0 - 1) * 100)


def test_pasa_cuando_el_saldo_cerrado_llega_a_la_meta():
    # Arriesga 1 % con el stop a 2 USD: 0,5 onzas por cada 100 de saldo. Ganar 24 USD = +12 %.
    r = fondeo.fase(_mercado(), [_op(2, 4, 124.0)], 0, 10.0, REGLAS)
    assert r["resultado"] == "pasa" and r["sesion"] == 4


def test_lo_flotante_cuenta_para_la_perdida_diaria():
    # Sin stop, el tamaño sale de 2 ATR (aquí todavía no hay ATR: 1 % del precio, 2 USD → 0,5 onzas).
    # El mínimo de la sesión 3 baja a 89: flotante de 0,5 × −11 = −5,5 % → cae aunque cierre bien.
    sin_stop = banco.Op(2, 5, 1, 100.0, 110.0, None, "tiempo", 10.0)
    r = fondeo.fase(_mercado(bajo={3: 89.0}), [sin_stop], 0, 10.0, REGLAS)
    assert r["resultado"] == "pérdida diaria" and r["sesion"] == 3


def test_varias_perdidas_llevan_a_la_perdida_total():
    ops = [_op(2 * k + 1, 2 * k + 2, 98.0, motivo="stop") for k in range(12)]  # −1 % cada una
    r = fondeo.fase(_mercado(40), ops, 0, 10.0, REGLAS)
    assert r["resultado"] == "pérdida total"


def test_el_plazo_y_los_datos_que_se_acaban():
    ops = [_op(2, 3, 101.0)]  # +0,5 %: nunca llega al 10 %
    assert fondeo.fase(_mercado(), ops, 0, 10.0, REGLAS, tope=10)["resultado"] == "tiempo"
    assert fondeo.fase(_mercado(), ops, 0, 10.0, REGLAS)["resultado"] == "sin terminar"


def test_hacen_falta_los_dias_minimos():
    exigente = fondeo.ReglasFondeo(dias_minimos=2)
    r = fondeo.fase(_mercado(), [_op(2, 4, 124.0), _op(6, 7, 100.5)], 0, 10.0, exigente)
    assert r["resultado"] == "pasa" and r["sesion"] == 7  # pasa con la segunda operación


def test_la_que_sale_en_la_apertura_cierra_antes_de_que_entre_la_siguiente():
    # Una reversión: sale a la apertura de la sesión 4 y la siguiente entra en esa misma apertura.
    ops = [_op(2, 4, 100.0, motivo="señal"), _op(4, 6, 124.0)]
    r = fondeo.fase(_mercado(), ops, 0, 10.0, REGLAS)
    assert r["resultado"] == "pasa" and r["sesion"] == 6


def test_el_reto_cuenta_sobre_todos_los_arranques():
    m = _mercado(60)
    ops = [_op(k, k + 1, 106.0) for k in range(5, 55, 5)]  # +3 % cada una
    sim = banco.Simulacion(ops, [0.0] * 60, [0] * 60)
    r = fondeo.reto(m, sim, 0, 50, REGLAS, cada=5)
    assert r["pasa_todo_pct"] + r["cae_pct"] + r["sin_terminar_pct"] == pytest.approx(100.0)
    assert r["pasa_fase1_pct"] >= r["pasa_todo_pct"] > 0
    assert r["reglas"]["meta_fase1"] == 10.0
