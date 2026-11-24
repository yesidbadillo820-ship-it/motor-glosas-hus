"""Las estrategias de los videos, en minutos: la hora de Nueva York y que no se inventen ganancias."""

from __future__ import annotations

import random
from array import array
from datetime import UTC, date, datetime, timedelta

import pytest

from mercados.datos import ArchivoIlegible
from mercados.oro import intradia as it

DIA, HORA = it.DIA, it.HORA


def _ny(fecha: date, hora: int, minuto: int = 0) -> int:
    return it.dia_de(fecha) * DIA + hora * HORA + minuto * 60


def minutos(filas) -> it.Minutos:
    """Velas armadas a mano: (segundos del reloj de Nueva York, apertura, máximo, mínimo, cierre)."""
    ny = array("q", (f[0] for f in filas))
    t = array("q", (v - it._utc_de_ny(v // DIA) for v in ny))
    return it.Minutos(ny, t, *(array("d", (f[i] for f in filas)) for i in range(1, 5)))


def paseo(desde: date, hasta: date, semilla: int = 1, paso: float = 0.3, precio: float = 2000.0):
    """Un paseo al azar en velas de 1 minuto con el horario del oro (18:00 a 16:59 de Nueva York)."""
    rnd = random.Random(semilla)
    filas, d = [], desde
    while d <= hasta:
        if d.weekday() < 5:  # la sesión que cierra el día d abre el día anterior a las 18:00
            inicio = _ny(d, 0) - 6 * HORA
            for minuto in range(23 * 60):
                a = precio
                c = a + rnd.gauss(0, paso)
                filas.append(
                    (
                        inicio + minuto * 60,
                        a,
                        max(a, c) + abs(rnd.gauss(0, paso / 2)),
                        min(a, c) - abs(rnd.gauss(0, paso / 2)),
                        c,
                    )
                )
                precio = c
        d += timedelta(days=1)
    return filas


def _local(v: int) -> datetime:
    return datetime(1970, 1, 1) + timedelta(seconds=v)


def escribir_mt4(ruta, filas, desfase=lambda _v: 0):
    """Como lo exporta MetaTrader 4 (y HistData): sin cabecera, en la hora del archivo."""
    lineas = [
        f"{_local(v + desfase(v) * HORA):%Y.%m.%d,%H:%M},{a:.3f},{h:.3f},{lo:.3f},{c:.3f},0"
        for v, a, h, lo, c in filas
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


# ------------------------------------------------------------------ la lectura
def test_lee_metatrader_4_metatrader_5_y_histdata_y_dan_las_mismas_velas(tmp_path):
    filas = paseo(date(2024, 1, 8), date(2024, 1, 12))
    mt4 = escribir_mt4(tmp_path / "mt4.csv", filas)
    mt5 = tmp_path / "mt5.csv"
    mt5.write_text(
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
        + "\n".join(
            f"{_local(v):%Y.%m.%d\t%H:%M:%S}\t{a:.3f}\t{h:.3f}\t{lo:.3f}\t{c:.3f}\t10\t0\t20"
            for v, a, h, lo, c in filas
        ),
        encoding="utf-8",
    )
    ascii_ = tmp_path / "DAT_ASCII_XAUUSD_M1_2024.csv"
    ascii_.write_text(
        "\n".join(
            f"{_local(v):%Y%m%d %H%M%S};{a:.3f};{h:.3f};{lo:.3f};{c:.3f};0"
            for v, a, h, lo, c in filas
        ),
        encoding="utf-8",
    )
    leidas = [it.leer(r) for r in (mt4, mt5, ascii_)]
    for m in leidas:
        assert len(m) == len(filas)
        assert list(m.ny) == [f[0] for f in filas]
        assert m.paso == 60 and m.desfases == {0: 5}
        assert list(m.cierre) == list(leidas[0].cierre)


def test_la_hora_de_un_broker_se_saca_del_cierre_diario(tmp_path):
    """Un bróker con el servidor en Nueva York + 7 (cierra a las 00:00): el bot lo descubre solo."""
    filas = paseo(date(2024, 1, 8), date(2024, 1, 19))
    m = it.leer(escribir_mt4(tmp_path / "broker.csv", filas, desfase=lambda _v: 7))
    assert list(m.ny) == [f[0] for f in filas]
    assert m.desfases == {7: 10}
    assert "7 horas más que Nueva York" in m.avisos[0]
    # La vela de las 20:00 de Nueva York del 10-01 es la 01:00 UTC del 11-01 (invierno: UTC-5).
    k = list(m.ny).index(_ny(date(2024, 1, 10), 20))
    assert datetime.fromtimestamp(m.t[k], UTC) == datetime(2024, 1, 11, 1, 0, tzinfo=UTC)


def test_en_verano_nueva_york_esta_a_cuatro_horas_de_utc():
    m = minutos([(_ny(date(2024, 7, 10), 20), 1, 1, 1, 1)])
    assert datetime.fromtimestamp(m.t[0], UTC) == datetime(2024, 7, 11, 0, 0, tzinfo=UTC)


def test_las_semanas_desfasadas_y_las_caidas_de_datos_no_corren_la_hora(tmp_path):
    """Lo que se vio en HistData: semanas con una hora menos y datos que vuelven tarde."""
    filas = paseo(date(2024, 3, 4), date(2024, 3, 29))

    def sesion(v):
        return it.fecha_de(v + 6 * HORA)

    # 1) Del 11 al 15 de marzo el archivo va una hora atrás (EE. UU. ya cambió de hora, Europa no).
    def desfase(v):
        return -1 if date(2024, 3, 11) <= sesion(v) <= date(2024, 3, 15) else 0

    # 2) La sesión del 20 reabre a las 19:00 (faltan las velas de 18:00 a 18:59).
    # 3) La del 26 tiene la vela de las 18:00 y luego un hueco hasta las 19:00.
    def falta(v):
        hora, minuto = (v % DIA) // HORA, (v % HORA) // 60
        if sesion(v) == date(2024, 3, 20) and hora == 18:
            return True
        return sesion(v) == date(2024, 3, 26) and hora == 18 and minuto > 0

    quedan = [f for f in filas if not falta(f[0])]
    m = it.leer(escribir_mt4(tmp_path / "histdata.csv", quedan, desfase))
    assert list(m.ny) == [f[0] for f in quedan]
    assert m.desfases.get(-1) == 5 and 1 not in m.desfases
    assert any("tomaron la de ellos" in a for a in m.avisos)


def test_un_archivo_sin_velas_o_de_menos_de_un_dia_avisa(tmp_path):
    basura = tmp_path / "basura.csv"
    basura.write_text("hola\nesto no es un histórico\n", encoding="utf-8")
    with pytest.raises(ArchivoIlegible, match="no se encontraron velas"):
        it.leer(basura)
    corto = escribir_mt4(tmp_path / "corto.csv", paseo(date(2024, 1, 8), date(2024, 1, 8))[:300])
    with pytest.raises(ArchivoIlegible, match="cierre diario"):
        it.leer(corto)


def test_juntar_en_velas_de_15_minutos():
    d = date(2024, 1, 10)
    m = minutos([(_ny(d, 10, k), 100 + k, 101 + k, 99 + k, 100.5 + k) for k in range(30)])
    m15 = it.juntar(m, 15)
    assert len(m15) == 2 and m15.paso == 900
    assert (m15.apertura[0], m15.maximo[0], m15.minimo[0], m15.cierre[0]) == (100, 115, 99, 114.5)
    assert m15.ny[1] == _ny(d, 10, 15) and m15.t[1] - m15.t[0] == 900


def test_barajar_conserva_el_precio_de_cada_hora_y_el_tamano_de_las_velas():
    m = minutos(paseo(date(2024, 1, 8), date(2024, 1, 9)))
    b = it.barajar(m, 1)
    assert list(b.ny) == list(m.ny) and list(b.cierre) != list(m.cierre)
    for k in range(len(m) - 1):
        if m.ny[k] // HORA != m.ny[k + 1] // HORA:  # la última vela de cada hora
            assert b.cierre[k] == pytest.approx(m.cierre[k], rel=1e-9)

    def tamanos(x):  # las velas de 19:00 a 19:59, en proporción al cierre anterior
        return sorted((x.maximo[k] - x.minimo[k]) / x.cierre[k - 1] for k in range(60, 120))

    assert tamanos(b) == pytest.approx(tamanos(m), rel=1e-9)


# ------------------------------------------------------------ las operaciones
D = date(2024, 1, 10)  # un miércoles


def _op(filas, **kw):
    m = minutos([(_ny(D, 10, k), *f) for k, f in enumerate(filas)])
    datos = dict(lado=1, entrada=100.0, stop=99.0, objetivo=102.0, costo=0.0, regla="x")
    datos.update(kw)
    op, _ = it._operar(m, 0, entrada_ny=m.ny[0], **datos)
    return op


def test_si_una_vela_toca_el_stop_y_el_objetivo_cuenta_el_stop():
    op = _op([(100, 103, 98.5, 101)], costo=0.3)
    assert op.motivo == "stop" and op.r_bruto == -1 and op.r == pytest.approx(-1.3)


def test_el_stop_pasa_a_la_entrada_cuando_va_una_vez_el_riesgo_a_favor():
    op = _op([(100, 101.2, 99.8, 101), (101, 101.1, 99.9, 100)], cero_en_r=1.0, costo=0.3)
    assert op.motivo == "en cero" and op.salida == 100 and op.r == pytest.approx(-0.3)
    assert op.stop == 99.0  # se guarda el stop con que se entró


def test_si_el_precio_abre_mas_alla_del_stop_se_sale_a_la_apertura():
    op = _op([(100, 100.5, 99.5, 100.2), (98, 98.5, 97.5, 98)])
    assert op.motivo == "stop" and op.salida == 98 and op.r == -2


def test_la_orden_que_se_llena_en_una_vela_no_gana_en_esa_vela():
    op = _op([(101, 103, 99.5, 102.5), (102.5, 102.6, 102, 102.2)], llenada_en_k0=True)
    assert op.motivo == "objetivo" and op.salida_ny == _ny(D, 10, 2)


def test_a_las_17_de_nueva_york_se_cierra_lo_abierto():
    m = minutos([(_ny(D, 16, k), 100, 100.5, 99.5, 100 + k / 100) for k in range(60)])
    op, _ = it._operar(m, 0, 1, 100.0, 99.0, 102.0, 0.0, "x", m.ny[0])
    assert op.motivo == "tiempo" and op.salida == pytest.approx(100.59)
    assert it.hora_de(op.salida_ny) == "17:00"


def test_el_plazo_en_horas_cuenta_horas_de_mercado_y_el_swap_cobra_el_miercoles_triple():
    viernes = date(2024, 1, 12)
    filas = [(_ny(viernes, 16, k), 100, 100.2, 99.8, 100) for k in range(60)]
    filas += [(_ny(date(2024, 1, 14), 18, k), 100, 100.2, 99.8, 100) for k in range(60)]
    m = minutos(filas)
    op, _ = it._operar(m, 0, 1, 100.0, 99.0, 102.0, 0.0, "x", m.ny[0], horas_max=2)
    assert op.motivo == "tiempo" and it.fecha_de(op.salida_ny) == date(2024, 1, 14)
    lunes = _ny(date(2024, 1, 8), 10)
    assert it._noches(lunes, lunes + 7 * DIA) == 7  # el fin de semana se cobra el miércoles
    assert it._noches(_ny(viernes, 10), _ny(date(2024, 1, 15), 10)) == 1
    assert it._noches(lunes, _ny(date(2024, 1, 8), 17)) == 0  # cerró con la vela de las 16:59


# ------------------------------------------------------------ las tres reglas
def _plana(desde: int, hasta: int, precio: float = 2000.0):
    return [(v, precio, precio + 0.2, precio - 0.2, precio) for v in range(desde, hasta, 60)]


def test_ict_vende_el_barrido_del_maximo_cuando_cambia_la_estructura():
    """El caso del video, vela por vela: barre el máximo de 15 minutos y rompe el mínimo anterior."""
    filas = _plana(_ny(D, 8), _ny(D, 20))
    for k, f in enumerate(filas):
        if f[0] == _ny(D, 12, 5):
            filas[k] = (f[0], 2000, 2000.2, 1990, 2000)  # el mínimo de 15 minutos
        if f[0] == _ny(D, 15, 5):
            filas[k] = (f[0], 2000, 2010, 1999.8, 2000)  # el máximo de 15 minutos
    velas = [
        (2004, 2006, 2004, 2006),
        (2006, 2007, 2005, 2006.5),
        (2006.5, 2006.8, 2003, 2004),  # el «mínimo anterior» (2003)
        (2004, 2008, 2003.5, 2008),
        (2008, 2009, 2007, 2009),
        (2009, 2011, 2008.5, 2010.5),  # barre el máximo (2010)
        (2010.5, 2012, 2009, 2009.5),  # el extremo del barrido: el stop
        (2009.5, 2010, 2006, 2006.5),
        (2006.5, 2007, 2002.5, 2002.8),  # cierra debajo de 2003: cambio de estructura, se vende
        (2002.8, 2003, 1995, 1996),
        (1996, 1997, 1984, 1985),  # llega a 2 veces el riesgo
    ]
    filas += [(_ny(D, 20, k), *v) for k, v in enumerate(velas)]
    m1 = minutos(filas)
    m15 = it.juntar(m1, 15)
    (op,) = it.ict_franja(m1, m15, it.ReglasICT(forma=1, n15=2, m1=2), costo=0.30)
    assert (op.lado, op.entrada, op.stop, op.motivo) == (-1, 2002.8, 2012, "objetivo")
    assert op.objetivo == pytest.approx(1984.4) and it.hora_de(op.entrada_ny) == "20:09"
    assert op.r == pytest.approx(2 - 0.30 / 9.2)
    # Con la forma 2 se espera el order block (2009), pero el precio llega antes al objetivo.
    assert it.ict_franja(m1, m15, it.ReglasICT(forma=2, n15=2, m1=2), costo=0.30) == []


def test_fibonacci_vende_el_retroceso_al_618_con_vela_de_confirmacion():
    velas = [
        (105, 106, 104, 105.5),
        (105.5, 110, 105, 109),  # máximo (110)
        (109, 109.5, 103, 103.5),
        (103.5, 104, 100, 101),  # mínimo (100)
        (101, 106, 101.5, 105.5),
        (105.5, 108, 105, 107),  # máximo más bajo (108)
        (107, 107.5, 101, 101.5),
        (101.5, 102, 98, 98.5),  # mínimo más bajo (98): el impulso va de 108 a 98
        (98.5, 101, 98.6, 100.8),
        (100.8, 104.5, 100.5, 104.2),  # toca el 61,8 % (104,18)
        (104.2, 104.4, 103, 103.2),  # la vela de confirmación: se vende a 103,2
        (103.2, 103.5, 99, 99.5),
        (99.5, 100, 97.9, 98.2),  # llega al final del impulso
    ]
    m = minutos([(_ny(D, 10, k), *v) for k, v in enumerate(velas)])
    (op,) = it.fibo_618(m, it.ReglasFibo(n=1), costo=0.30)
    assert (op.lado, op.entrada, op.objetivo, op.motivo) == (-1, 103.2, 98, "objetivo")
    assert op.stop == pytest.approx(105.0)  # la mecha (104,5) más el 5 % del impulso
    assert op.r == pytest.approx((103.2 - 98 - 0.30) / 1.8)
    (op2,) = it.fibo_618(m, it.ReglasFibo(n=1, stop="impulso"), costo=0.30)
    assert op2.stop == pytest.approx(108.5)


def _caida():
    """16 sesiones con un rango de 10 USD y luego una caída de 35 en 10 horas."""
    filas, d, hechas = [], date(2024, 1, 2), 0
    while hechas < 17:
        if d.weekday() < 5:
            inicio = _ny(d, 0) - 6 * HORA
            precio = 2005.0
            for k in range(23 * 60):
                v = inicio + k * 60
                if hechas < 16 or k < 300:
                    a = c = precio
                    h = a + (5 if k == 100 else 0.1)
                    lo = a - (5 if k == 200 else 0.1)
                elif k < 900:  # de 23:00 a 08:59: baja de 2.005 a 1.970
                    a = 2005 - 35 * (k - 300) / 600
                    c = 2005 - 35 * (k - 299) / 600
                    h, lo = a + 0.01, c - 0.01
                elif k < 960:  # de 09:00 a 09:59: cierra al alza (1.970 → 1.972)
                    a, c = 1970 + 2 * (k - 900) / 60, 1970 + 2 * (k - 899) / 60
                    h, lo = c + 0.01, a - 0.01
                else:  # luego sube hasta 1.985 y se queda ahí
                    a = min(1985, 1972 + 13 * (k - 960) / 120)
                    c = min(1985, 1972 + 13 * (k - 959) / 120)
                    h, lo = c + 0.01, a - 0.01
                filas.append((v, a, h, lo, c))
            hechas += 1
        d += timedelta(days=1)
    return minutos(filas)


def test_la_caida_rapida_compra_cuando_pierde_fuerza_con_stop_por_el_rango():
    m1 = _caida()
    m60, atr = it.juntar(m1, 60), it.atr_por_sesion(m1)
    r = it.ReglasCaida(horas=24, caida_atr=3.0)
    (op,) = it.caida_rapida(m1, m60, atr, r, costo=0.30)
    assert (op.lado, op.motivo) == (1, "objetivo")
    assert op.entrada == pytest.approx(1972) and it.hora_de(op.entrada_ny) == "10:00"
    assert op.stop == pytest.approx(1972 - 8.5) and op.objetivo == pytest.approx(1972 + 8.5)
    al_azar = it.comprar_a_cualquier_hora(m1, m60, atr, r)
    assert al_azar and all(o.lado == 1 and o.regla == "a cualquier hora" for o in al_azar)


# ------------------------------------------------------------ la medición
def test_en_un_paseo_al_azar_y_sin_costos_ninguna_lectura_pasa_la_correccion():
    """La misma auditoría del banco: donde no hay nada que ganar, el bot no puede encontrar nada."""
    m = minutos(paseo(date(2019, 10, 1), date(2020, 3, 31), semilla=7))
    resultado = it.medir(m, costo=0.0, series_al_azar=0, swap_anual_pct=0.0)
    assert len(resultado["filas"]) == len(it.variantes()) == 24
    assert resultado["resumen"]["pasan_bonferroni"] == 0
    assert resultado["resumen"]["se_sostienen"] == 0
    # Que la auditoría no quede vacía: las reglas de minutos operan en los dos periodos y las de
    # la caída (que en seis meses de paseo al azar se activan pocas veces) operan en total.
    for f in resultado["filas"]:
        if f["familia"] != "caida":
            assert f["prueba"]["operaciones"] and f["comprobacion"]["operaciones"], f["id"]
    caidas = [f for f in resultado["filas"] if f["familia"] == "caida"]
    assert sum(f["prueba"]["operaciones"] + f["comprobacion"]["operaciones"] for f in caidas) > 10


def test_cada_video_tiene_sus_lecturas():
    assert {it.familia_de(r) for r in it.variantes()} == set(it.FAMILIAS)
    assert [len(it.variantes(c)) for c in ("ict", "fibo", "caida")] == [12, 6, 6]
    assert len({r.id for r in it.variantes()}) == 24
