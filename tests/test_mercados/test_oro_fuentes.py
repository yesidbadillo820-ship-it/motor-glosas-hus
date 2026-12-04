"""Las fuentes: lo dañado se dice, la red caída no tumba el informe y nada se inventa."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from mercados.datos import ArchivoIlegible
from mercados.dominio import Vela
from mercados.oro import fuentes
from mercados.oro.fuentes import FuenteCaida

from .conftest import AHORA, cftc_json, escribir_cache, fred_csv, velas_al_azar, yahoo_json


# ------------------------------------------------------------------ Yahoo
def test_yahoo_descarta_lo_vacio_amplia_lo_inconsistente_y_aparta_la_sesion_en_curso():
    velas = velas_al_azar(30)
    extra = [
        (date(2026, 11, 17), None, None, None, None, 0),  # sin precio
        # El cierre (liquidación) fuera del máximo-mínimo publicado:
        (date(2026, 11, 18), 3855.2, 3859.3, 3721.8, 3870.0, 100),
        # Hoy, a medio armar como lo manda Yahoo con el mercado abierto:
        (date(2026, 11, 19), 3855.2, 3759.5, 3631.6, 3633.8, 100),
    ]
    abierto = datetime(2026, 11, 19, 17, 0, tzinfo=UTC)  # 12 m. en Nueva York
    leidas = fuentes.velas_de_yahoo(yahoo_json(velas, extra), "Oro", abierto)
    assert len(leidas.velas) == 31
    ultima = leidas.velas[-1]
    assert ultima.fecha == date(2026, 11, 18)
    assert ultima.maximo == 3870.0 and ultima.cierre == 3870.0  # rango ampliado, cierre intacto
    assert leidas.en_curso == (date(2026, 11, 19), 3633.8)
    texto = " ".join(leidas.avisos)
    assert "1 sesión vino sin precio" in texto
    assert "se amplió el rango hasta el cierre (por año: 2026: 1)" in texto
    assert "sigue abierta" in texto and "3.633,80" in texto


def test_con_el_mercado_cerrado_la_sesion_de_hoy_si_cuenta():
    velas = velas_al_azar(5)
    hoy = (date(2026, 11, 19), 3800.0, 3810.0, 3700.0, 3750.0, 10)
    leidas = fuentes.velas_de_yahoo(yahoo_json(velas, [hoy]), "Oro", AHORA)  # 6 p. m. NY
    assert leidas.en_curso is None
    assert leidas.velas[-1].fecha == date(2026, 11, 19)


def test_yahoo_ilegible_lo_dice():
    with pytest.raises(FuenteCaida, match="no se entiende"):
        fuentes.velas_de_yahoo(b"Edge: Too Many Requests", "Oro", AHORA)


NUEVA_YORK = ZoneInfo("America/New_York")


def _yahoo_de_verdad(filas: list[tuple], fin: datetime, zona: str | None = "America/New_York"):
    """Como lo manda Yahoo de verdad: cada vela marcada a la medianoche de Nueva York.

    En verano eso es 04:00 UTC y en invierno 05:00 UTC. El «gmtoffset» es el de
    hoy (noviembre, −5 h) para todas las fechas, igual que en la respuesta real
    del 23-11-2026.
    """
    marcas = [
        int(datetime(f.year, f.month, f.day, tzinfo=NUEVA_YORK).timestamp()) for f, *_ in filas
    ]
    meta = {"gmtoffset": -18000, "currentTradingPeriod": {"regular": {"end": int(fin.timestamp())}}}
    if zona:
        meta["exchangeTimezoneName"] = zona
    columnas = list(zip(*[fila[1:] for fila in filas], strict=True))
    precios = dict(zip(("open", "high", "low", "close"), (list(c) for c in columnas), strict=True))
    respuesta = {
        "chart": {
            "result": [{"meta": meta, "timestamp": marcas, "indicators": {"quote": [precios]}}]
        }
    }
    return json.dumps(respuesta).encode()


def test_en_verano_cada_vela_lleva_la_fecha_de_su_sesion():
    """Antes, de marzo a noviembre cada vela salía con la fecha del día anterior (23-11-2026)."""
    filas = [
        (date(2026, 1, 9), 4400.0, 4510.0, 4390.0, 4500.0),  # viernes de invierno
        (date(2026, 7, 9), 3300.0, 3320.0, 3290.0, 3310.0),  # jueves de verano
        (date(2026, 7, 10), 3310.0, 3330.0, 3300.0, 3320.0),  # viernes de verano
        (date(2026, 7, 13), 3320.0, 3340.0, 3310.0, 3330.0),  # lunes de verano
    ]
    leidas = fuentes.velas_de_yahoo(_yahoo_de_verdad(filas, AHORA), "Oro", AHORA)
    assert [v.fecha for v in leidas.velas] == [f for f, *_ in filas]
    assert not any(v.fecha.weekday() >= 5 for v in leidas.velas)  # ninguna en fin de semana
    assert leidas.avisos == []
    # Con el desfase fijo de noviembre (lo de antes), las de verano se corrían un día.
    viejo = fuentes.velas_de_yahoo(_yahoo_de_verdad(filas, AHORA, zona=None), "Oro", AHORA)
    assert [v.fecha for v in viejo.velas][1:] == [
        date(2026, 7, 8),
        date(2026, 7, 9),
        date(2026, 7, 12),
    ]


def test_en_verano_la_sesion_abierta_no_entra_a_las_cuentas():
    """Antes, en verano la sesión a medio armar entraba como cerrada, con la fecha del día anterior."""
    filas = [
        (date(2026, 7, 10), 3310.0, 3330.0, 3300.0, 3320.0),
        # Lunes con el mercado abierto: la apertura del viernes, por encima del máximo de hoy.
        (date(2026, 7, 13), 3355.2, 3349.5, 3311.6, 3333.8),
    ]
    abierto = datetime(2026, 7, 13, 15, 0, tzinfo=UTC)  # 11 a. m. en Nueva York
    cierre_bolsa = datetime(2026, 7, 13, 21, 0, tzinfo=UTC)  # 5 p. m. en Nueva York
    leidas = fuentes.velas_de_yahoo(_yahoo_de_verdad(filas, cierre_bolsa), "Oro", abierto)
    assert [v.fecha for v in leidas.velas] == [date(2026, 7, 10)]
    assert leidas.en_curso == (date(2026, 7, 13), 3333.8)


def test_una_zona_horaria_desconocida_se_avisa():
    filas = [(date(2026, 1, 9), 4400.0, 4510.0, 4390.0, 4500.0)]
    leidas = fuentes.velas_de_yahoo(
        _yahoo_de_verdad(filas, AHORA, zona="Marte/Olympus"), "Oro", AHORA
    )
    assert [v.fecha for v in leidas.velas] == [date(2026, 1, 9)]
    assert "corridas un día" in " ".join(leidas.avisos)


def _accion_de_gracias() -> bytes:
    """La respuesta real de Yahoo del 26-11-2026, a las 10:27 de Nueva York (feriado en EE. UU.).

    La sesión vigente que traía era la del día anterior (de las 00:00 a las 23:59
    del 25), y la vela del 26 venía marcada con la hora de su último precio
    (10:17:06), a medio armar. Los precios son los de esa respuesta.
    """
    filas = [
        (date(2026, 11, 23), 3570.5, 3691.0, 3552.3, 3651.4),
        (date(2026, 11, 24), 3636.4, 3676.7, 3545.4, 3561.9),
        (date(2026, 11, 25), 3559.3, 3588.9, 3425.2, 3535.8),
        (date(2026, 11, 26), 3619.8, 3634.7, 3578.8, 3601.5),
    ]
    fin_viejo = datetime(2026, 11, 26, 4, 59, tzinfo=UTC)  # las 23:59 del 25 en Nueva York
    respuesta = json.loads(_yahoo_de_verdad(filas, fin_viejo))
    hoy = datetime(2026, 11, 26, 10, 17, 6, tzinfo=NUEVA_YORK)
    respuesta["chart"]["result"][0]["timestamp"][-1] = int(hoy.timestamp())
    return json.dumps(respuesta).encode()


def test_en_un_feriado_la_vela_de_hoy_no_cuenta_aunque_yahoo_la_de_por_cerrada():
    """Antes de las 5 p. m. de Nueva York la vela del día va aparte (lo pidió Yesid el 26-11-2026)."""
    ahora = datetime(2026, 11, 26, 15, 27, tzinfo=UTC)  # 10:27 en Nueva York
    leidas = fuentes.velas_de_yahoo(_accion_de_gracias(), "Oro", ahora)
    assert [v.fecha for v in leidas.velas][-1] == date(2026, 11, 25)
    assert leidas.velas[-1].cierre == 3535.8
    assert leidas.en_curso == (date(2026, 11, 26), 3601.5)
    assert "la sesión del 26-11-2026 sigue abierta" in " ".join(leidas.avisos)


def test_despues_de_las_5_de_la_tarde_la_vela_del_dia_ya_cuenta():
    """Pasado el cierre de las 5 p. m., si Yahoo dice que la sesión terminó, la vela entra."""
    ahora = datetime(2026, 11, 26, 22, 30, tzinfo=UTC)  # 5:30 p. m. en Nueva York
    leidas = fuentes.velas_de_yahoo(_accion_de_gracias(), "Oro", ahora)
    assert leidas.velas[-1].fecha == date(2026, 11, 26) and leidas.velas[-1].cierre == 3601.5
    assert leidas.en_curso is None


# ------------------------------------------------------------------ FRED y CFTC
def test_fred_salta_los_dias_sin_dato_y_ordena():
    contenido = (
        b"observation_date,DFII10\n2026-01-05,1.9\n2026-01-02,.\n2026-01-01,\n2026-01-06,2.0\n"
    )
    assert fuentes.puntos_de_fred(contenido, "Tasa") == [
        (date(2026, 1, 5), 1.9),
        (date(2026, 1, 6), 2.0),
    ]
    with pytest.raises(FuenteCaida):
        fuentes.puntos_de_fred(b"", "Tasa")
    with pytest.raises(FuenteCaida):
        fuentes.puntos_de_fred(b"observation_date,X\n2026-01-01,.\n", "Tasa")


def test_cftc_calcula_el_neto_de_los_fondos():
    semanas = fuentes.semanas_de_cftc(cftc_json(20))
    assert len(semanas) == 20
    assert semanas == sorted(semanas, key=lambda s: s.fecha)
    s = semanas[-1]
    assert s.fondos_neto == s.fondos_largos - s.fondos_cortos
    assert s.fondos_neto_pct == pytest.approx(100 * s.fondos_neto / s.interes_abierto)
    with pytest.raises(FuenteCaida):
        fuentes.semanas_de_cftc(b"[]")


# ------------------------------------------------------------------ el CSV del bróker
def test_lee_el_csv_de_metatrader_4_sin_cabecera(tmp_path):
    ruta = tmp_path / "XAUUSD1440.csv"
    ruta.write_text(
        "2026.11.17,00:00,3859.5,3894.0,3839.2,3864.2,1200\n"
        "2026.11.18,00:00,3855.2,3859.3,3721.8,3741.9,1300\n",
        encoding="utf-8",
    )
    leidas = fuentes.velas_de_csv(ruta)
    assert [v.cierre for v in leidas.velas] == [3864.2, 3741.9]
    assert any("MetaTrader 4" in a for a in leidas.avisos)


def test_lee_el_csv_de_metatrader_5_y_junta_las_horas_en_un_dia(tmp_path):
    ruta = tmp_path / "XAUUSD_H1.csv"
    ruta.write_text(
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\n"
        "2026.11.18\t10:00\t3855.0\t3860.0\t3850.0\t3858.0\t10\n"
        "2026.11.18\t11:00\t3858.0\t3870.0\t3840.0\t3845.0\t12\n"
        "2026.11.19\t10:00\t3845.0\t3846.0\t3700.0\t3720.0\t30\n",
        encoding="utf-8",
    )
    leidas = fuentes.velas_de_csv(ruta)
    d18 = leidas.velas[0]
    assert (d18.apertura, d18.maximo, d18.minimo, d18.cierre) == (3855.0, 3870.0, 3840.0, 3845.0)
    assert len(leidas.velas) == 2
    assert any("varias velas por día" in a for a in leidas.avisos)


def test_un_csv_vacio_o_que_no_es_de_precios_dice_por_que(tmp_path):
    vacio = tmp_path / "vacio.csv"
    vacio.write_text("", encoding="utf-8")
    with pytest.raises(ArchivoIlegible):
        fuentes.velas_de_csv(vacio)
    with pytest.raises(ArchivoIlegible):
        fuentes.velas_de_csv(tmp_path / "no_existe.csv")


# ------------------------------------------------------------------ la copia guardada
def _fuente():
    return fuentes.POR_CLAVE["tasa_real"]


def test_la_copia_vigente_se_usa_sin_ir_a_la_red(tmp_path):
    escribir_cache(tmp_path, {"tasa_real": b"copia"})

    def bajador(*_):
        raise AssertionError("no debía ir a la red")

    d = fuentes.obtener(_fuente(), AHORA + timedelta(hours=1), tmp_path, bajador=bajador)
    assert d.contenido == b"copia" and d.origen == "copia guardada" and d.aviso is None


def test_la_copia_vieja_se_renueva(tmp_path):
    escribir_cache(tmp_path, {"tasa_real": b"vieja"}, AHORA - timedelta(days=2))
    d = fuentes.obtener(_fuente(), AHORA, tmp_path, bajador=lambda url, agente: b"nueva")
    assert d.contenido == b"nueva" and d.origen == "red"
    assert (tmp_path / "tasa_real.dat").read_bytes() == b"nueva"


def test_con_la_red_caida_se_usa_la_copia_y_se_dice_de_que_fecha(tmp_path):
    # Al mediodía UTC: en cualquier zona horaria sigue siendo el 17-11.
    escribir_cache(tmp_path, {"tasa_real": b"vieja"}, AHORA - timedelta(days=2, hours=11))

    def caida(*_):
        raise FuenteCaida("no contestó (URLError)")

    d = fuentes.obtener(_fuente(), AHORA, tmp_path, bajador=caida)
    assert d.contenido == b"vieja"
    assert "17-11-2026" in d.aviso and "no contestó" in d.aviso


def test_sin_red_y_sin_copia_falla_diciendo_cual(tmp_path):
    def caida(*_):
        raise FuenteCaida("contestó 503")

    with pytest.raises(FuenteCaida, match="Tasa real a 10 años.*503.*no hay copia"):
        fuentes.obtener(_fuente(), AHORA, tmp_path, bajador=caida)
    with pytest.raises(FuenteCaida, match="sin red"):
        fuentes.obtener(_fuente(), AHORA, tmp_path, sin_red=True)


def test_cada_servidor_recibe_su_identificacion():
    """Comprobado el 19-11-2026: FRED corta la conexión si el programa se presenta
    como navegador, y Yahoo contesta 429 si no lo hace."""
    assert fuentes.POR_CLAVE["oro"].agente == "Mozilla/5.0"
    assert fuentes.POR_CLAVE["tasa_real"].agente is None
    assert fuentes.POR_CLAVE["cftc"].agente is None


def test_la_carpeta_de_las_copias_se_puede_elegir(monkeypatch, tmp_path):
    monkeypatch.setenv("MERCADOS_ORO_CACHE", str(tmp_path / "x"))
    assert fuentes.carpeta_cache() == tmp_path / "x"


def test_las_direcciones_de_cada_fuente():
    assert "GC%3DF" in fuentes.POR_CLAVE["oro"].url(AHORA)
    assert fuentes.POR_CLAVE["ipc"].url(AHORA).endswith("id=CPIAUCSL")
    assert "088691" in fuentes.POR_CLAVE["cftc"].url(AHORA)


# ------------------------------------------------------------------ todo junto
def test_una_fuente_caida_no_tumba_el_informe(oro_cache):
    (oro_cache / "vix.json").unlink()
    datos = fuentes.cargar(AHORA, cache=oro_cache, sin_red=True)
    assert "vix" not in datos.series
    assert any("VIX" in f for f in datos.faltantes)
    assert len(datos.oro) == 1600 and "tasa_real" in datos.series and datos.cot


def test_sin_precio_del_oro_no_hay_informe(oro_cache):
    (oro_cache / "oro.json").unlink()
    with pytest.raises(FuenteCaida):
        fuentes.cargar(AHORA, cache=oro_cache, sin_red=True)


def test_con_menos_de_un_anio_de_datos_no_se_concluye_nada(tmp_path):
    escribir_cache(tmp_path, {"oro": yahoo_json(velas_al_azar(100))})
    with pytest.raises(FuenteCaida, match="hacen falta al menos 260"):
        fuentes.cargar(AHORA, cache=tmp_path, sin_red=True)


def test_con_su_csv_no_se_baja_el_precio_de_yahoo(oro_cache, tmp_path):
    ruta = tmp_path / "xauusd.csv"
    lineas = ["Date,Open,High,Low,Close"] + [
        f"{v.fecha.isoformat()},{v.apertura},{v.maximo},{v.minimo},{v.cierre}"
        for v in velas_al_azar(300)
    ]
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    (oro_cache / "oro.json").unlink()  # sin la copia de Yahoo: si la buscara, fallaría
    datos = fuentes.cargar(AHORA, csv_oro=ruta, cache=oro_cache, sin_red=True)
    assert datos.origen_oro == "su archivo xauusd.csv" and len(datos.oro) == 300


def test_cada_dato_deja_su_traza(oro_cache):
    datos = fuentes.cargar(AHORA, cache=oro_cache, sin_red=True)
    claves = {t["clave"] for t in datos.trazas}
    assert {"oro", "tasa_real", "cftc"} <= claves
    assert all(t["origen"] == "copia guardada" for t in datos.trazas)


def test_vela_con_precio_cero_no_entra(oro_velas):
    cero = [(date(2026, 11, 18), 0.0, 0.0, 0.0, 0.0, 0)]
    leidas = fuentes.velas_de_yahoo(yahoo_json(oro_velas[:10], cero), "Oro", AHORA)
    assert len(leidas.velas) == 10


def test_el_meta_de_la_copia_dice_cuando_y_de_donde(tmp_path):
    fuentes.obtener(_fuente(), AHORA, tmp_path, bajador=lambda url, agente: b"x")
    meta = json.loads((tmp_path / "tasa_real.json").read_text(encoding="utf-8"))
    assert meta["url"].endswith("DFII10") and meta["fecha"].startswith("2026-11-19")


def test_fred_csv_de_prueba_es_el_formato_real():
    # El generador de pruebas debe producir lo mismo que lee el bot.
    assert fuentes.puntos_de_fred(fred_csv("X", [(date(2026, 1, 1), 1.5)]), "X") == [
        (date(2026, 1, 1), 1.5)
    ]


def test_las_velas_del_csv_vienen_en_orden(tmp_path):
    ruta = tmp_path / "al_reves.csv"
    ruta.write_text(
        "Fecha;Apertura;Máximo;Mínimo;Cierre\n19/11/2026;10;11;9;10,5\n18/11/2026;9;10;8;9,5\n",
        encoding="utf-8",
    )
    velas = fuentes.velas_de_csv(ruta).velas
    assert [v.fecha for v in velas] == [date(2026, 11, 18), date(2026, 11, 19)]
    assert isinstance(velas[0], Vela)
