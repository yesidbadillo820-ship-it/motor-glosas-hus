"""El banco de estrategias: que el motor no invente ganancias, y que la medición sea honesta."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import banco
from mercados.oro.estrategias import Costos

SIN_COSTOS = Costos(diferencial_usd=0.0, swap_anual_pct=0.0)


def _velas(
    filas: list[tuple[float, float, float, float]], desde: date = date(2024, 1, 1)
) -> list[Vela]:
    return [Vela(desde + timedelta(days=k), a, h, lo, c) for k, (a, h, lo, c) in enumerate(filas)]


def paseo_con_caminos(semilla: int, n: int = 6900, pasos: int = 48) -> list[Vela]:
    """Un paseo al azar con caminos de verdad dentro de cada sesión: ahí no hay nada que ganar."""
    rnd = random.Random(semilla)
    velas, precio, f = [], 1000.0, date(2000, 1, 3)
    for _ in range(n):
        camino = [precio]
        for _ in range(pasos):
            camino.append(camino[-1] * (1 + rnd.gauss(0, 0.01 / pasos**0.5)))
        velas.append(Vela(f, camino[0], max(camino), min(camino), camino[-1]))
        precio = camino[-1] * (1 + rnd.gauss(0, 0.002))
        f += timedelta(days=1 if f.weekday() < 4 else 3)
    return velas


# ------------------------------------------------------------------ el catálogo
def test_hay_mas_de_mil_variantes_sin_repetir_y_cada_familia_con_su_fuente():
    variantes = banco.todas()
    assert len(variantes) >= 1000
    assert len({v.id for v in variantes}) == len(variantes)
    claves = {f.clave for f in banco.FAMILIAS}
    assert {v.familia for v in variantes} == claves
    for f in banco.FAMILIAS:
        assert f.fuente and f.idea and f.nombre


# ------------------------------------------------------------------ el motor
def test_entra_en_la_apertura_siguiente_y_sale_en_la_apertura_siguiente_a_la_senal():
    velas = _velas([(100 + k, 101 + k, 99 + k, 100.5 + k) for k in range(10)])
    m = banco.Mercado(velas)
    reglas = banco.Reglas(quiere=lambda i: 1 if i == 2 else 0, sale=lambda i, lado: i == 5)
    sim = banco.simular(m, reglas, SIN_COSTOS, 1)
    assert len(sim.ops) == 1
    op = sim.ops[0]
    assert (op.i_entrada, op.i_salida, op.entrada, op.salida, op.motivo) == (
        3,
        6,
        103,
        106,
        "señal",
    )
    assert op.rendimiento == pytest.approx((106 / 103 - 1) * 100)
    # La serie diaria suma lo mismo que la operación (a 1:1, sin costos).
    assert sum(sim.diario) == pytest.approx(
        (100.5 + 3) / 103 * 100
        - 100
        + sum((100.5 + k) / (100.5 + k - 1) * 100 - 100 for k in (4, 5))
        + (106 / 105.5 - 1) * 100,
        abs=1e-9,
    )


def test_el_stop_dentro_del_dia_y_el_hueco():
    filas = [(100, 101, 99, 100)] * 3 + [(100, 101, 95, 96), (90, 91, 89, 90)]
    m = banco.Mercado(_velas(filas))
    reglas = banco.Reglas(
        quiere=lambda i: 1 if i == 1 else 0,
        sale=lambda i, lado: False,
        stop=lambda i, lado, e: e - 2,
    )
    op = banco.simular(m, reglas, SIN_COSTOS, 1).ops[0]
    assert (op.i_salida, op.salida, op.motivo) == (3, 98, "stop")
    hueco = [(100, 101, 99, 100)] * 3 + [(90, 91, 89, 90)]
    op = banco.simular(banco.Mercado(_velas(hueco)), reglas, SIN_COSTOS, 1).ops[0]
    assert (op.salida, op.motivo) == (90, "stop (hueco)")


def test_si_se_tocan_stop_y_objetivo_el_mismo_dia_cuenta_el_stop():
    filas = [(100, 101, 99, 100)] * 3 + [(100, 110, 90, 100)]
    reglas = banco.Reglas(
        quiere=lambda i: 1 if i == 1 else 0,
        sale=lambda i, lado: False,
        stop=lambda i, lado, e: e - 5,
        objetivo_r=1.0,
    )
    op = banco.simular(banco.Mercado(_velas(filas)), reglas, SIN_COSTOS, 1).ops[0]
    assert op.motivo == "stop" and op.salida == 95


def test_si_se_tocan_las_dos_ordenes_el_mismo_dia_cuenta_la_que_peor_termina():
    """El defecto del 20-11-2026: escoger cualquiera le daba a Larry Williams 60 % al año en un paseo al azar."""
    filas = [(100, 101, 99, 100)] * 3 + [(100, 106, 94, 105)]  # toca 103 y 97, y cierra arriba
    reglas = banco.Reglas(
        quiere=lambda i: 0,
        sale=lambda i, lado: False,
        sesiones=1,
        ordenes=lambda i: [(1, 103.0), (-1, 97.0)] if i == 2 else [],
    )
    op = banco.simular(banco.Mercado(_velas(filas)), reglas, SIN_COSTOS, 1).ops[0]
    assert op.lado == -1 and op.entrada == 97 and op.salida == 105  # la venta: la que pierde
    abajo = [(100, 101, 99, 100)] * 3 + [(100, 106, 94, 95)]  # y si cierra abajo, pierde la compra
    op = banco.simular(banco.Mercado(_velas(abajo)), reglas, SIN_COSTOS, 1).ops[0]
    assert op.lado == 1 and op.entrada == 103


def test_cambiar_el_futuro_no_cambia_las_operaciones_del_pasado():
    velas = paseo_con_caminos(3, n=900)
    otras = velas[:700] + [
        Vela(v.fecha, v.apertura * 2, v.maximo * 2, v.minimo * 2, v.cierre * 2) for v in velas[700:]
    ]
    for v in [x for x in banco.todas() if x.familia in ("medias", "connors", "canal", "williams")][
        ::9
    ]:
        a = banco.simular(banco.Mercado(velas), v.armar(banco.Mercado(velas)), Costos(), 250)
        m2 = banco.Mercado(otras)
        b = banco.simular(m2, v.armar(m2), Costos(), 250)
        pasado = [o for o in a.ops if o.i_salida < 699]
        assert pasado == [o for o in b.ops if o.i_salida < 699], v.id


# ------------------------------------------------------------- la auditoría
def test_en_un_paseo_al_azar_ninguna_variante_pasa_la_correccion():
    """Mandamiento 12: ahí no hay nada que encontrar. Si algo «gana», el motor miente."""
    m = banco.Mercado(paseo_con_caminos(5))
    variantes = banco.todas()[::6]  # unas 200, de todas las familias
    assert {v.familia for v in variantes} == {f.clave for f in banco.FAMILIAS}
    filas = banco.correr(m, variantes)
    resumen = banco.calificar(filas)
    assert resumen["pasan_bonferroni"] == 0 and resumen["pasan_fdr"] == 0, resumen
    williams = banco.correr(m, [v for v in banco.todas() if v.id == "LW-0,25-cierre-atr-ambos"])[0]
    assert williams["prueba"]["t"] < 2.0 and williams["prueba"]["anual"] < 10


# ------------------------------------------------------------ la calificación
def _fila(t: float, aciertos: float = 50.0, operaciones: int = 100, t_comp: float = 1.0) -> dict:
    periodo = {"operaciones": operaciones, "aciertos": aciertos, "anual": 1.0, "t": t}
    return {"prueba": periodo, "comprobacion": dict(periodo, t=t_comp)}


def test_bonferroni_y_falsos_descubrimientos():
    filas = [_fila(0.0) for _ in range(98)] + [_fila(5.0), _fila(3.2, t_comp=-1.0)]
    r = banco.calificar(filas)
    assert r["pasan_bonferroni"] == 1  # z de 100 pruebas: 3,48
    assert filas[98]["pasa_bonferroni"] and filas[98]["se_sostiene"]
    assert filas[99]["pasa_fdr"] and not filas[99]["se_sostiene"]  # en la comprobación perdió


def test_el_60_por_ciento_de_aciertos_pide_30_operaciones():
    filas = [_fila(0.0, aciertos=80.0, operaciones=12), _fila(0.0, aciertos=61.0, operaciones=40)]
    banco.calificar(filas)
    assert [f["aciertos_60"] for f in filas] == [False, True]


def test_barajar_conserva_las_velas_y_las_fechas():
    velas = paseo_con_caminos(1, n=300)
    otra = banco.barajar(velas, 7)
    assert [v.fecha for v in otra] == [v.fecha for v in velas]
    assert otra == banco.barajar(velas, 7) and otra != banco.barajar(velas, 8)

    def proporciones(vs):
        return sorted(round(b.cierre / a.cierre, 12) for a, b in zip(vs, vs[1:], strict=False))

    assert proporciones(otra) == pytest.approx(proporciones(velas))


def test_un_periodo_sin_sesiones_no_revienta():
    m = banco.Mercado(paseo_con_caminos(2, n=50))
    sim = banco.simular(
        m, banco.Reglas(quiere=lambda i: 0, sale=lambda i, lado: False), Costos(), 1
    )
    r = banco.resumen(m, sim, 10, 5)
    assert r["operaciones"] == 0 and r["t"] == 0.0


def test_el_apalancamiento_para_el_60_por_ciento():
    velas = _velas([(100, 101, 99, 100)] * 400, desde=date(2020, 1, 1))
    m = banco.Mercado(velas)
    sim = banco.Simulacion([], [0.1] * 400, [1] * 400)  # +0,1 % todos los días, sin caídas
    a = banco.apalancamiento_para(m, sim, 0, 399)
    assert a["alcanza"] and 1 < a["veces"] < 10 and a["peor_caida"] == 0
    malo = banco.Simulacion([], [0.05] * 399 + [-30.0], [1] * 400)
    b = banco.apalancamiento_para(m, malo, 0, 399)
    assert not b["alcanza"]
