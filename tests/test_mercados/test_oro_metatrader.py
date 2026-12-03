"""El robot del oro para MetaTrader 5 (OroBot.mq5): va en demo, usa la misma regla que TradingView y la hora de Nueva York.

Aquí no hay MetaTrader para compilarlo: se comprueban sus salvaguardas, sus valores de fábrica frente a la réplica y
el cálculo del horario de verano de Estados Unidos (el mismo algoritmo, escrito en Python, contra zoneinfo).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from mercados.oro.tradingview import replica as R

EA = Path(__file__).resolve().parents[2] / "mercados" / "oro" / "metatrader" / "OroBot.mq5"


def _texto() -> str:
    return EA.read_text(encoding="utf-8-sig")


def _entradas(texto: str) -> dict[str, str]:
    return {
        m.group(2): m.group(3).strip()
        for m in re.finditer(r"^input\s+(\w+)\s+(\w+)\s*=\s*([^;]+);", texto, re.M)
    }


def test_va_en_demo_y_en_una_cuenta_real_no_abre_nada_sin_permiso():
    texto = _texto()
    e = _entradas(texto)
    assert e["PermitirCuentaReal"] == "false"
    assert "ACCOUNT_TRADE_MODE_DEMO" in texto
    # Sin demo ni permiso, no opera: PuedeAbrir() exige g_puedeOperar.
    assert re.search(r"if\(!demo && !PermitirCuentaReal\)\s*\{\s*g_puedeOperar = false;", texto)
    assert "if(!Activo || !g_puedeOperar)" in texto


def test_tiene_perdida_maxima_del_dia_spread_maximo_e_interruptor():
    e = _entradas(_texto())
    assert float(e["PerdidaMaximaDiaUSD"]) > 0
    assert (
        0 < float(e["SpreadMaximoUSD"]) <= 0.30
    )  # con 0,50 la noche ya no gana (guía, sección 15)
    assert e["Activo"] == "true"


def test_la_noche_es_de_19_a_3_de_lunes_a_jueves_y_nunca_pasa_el_fin_de_semana():
    texto = _texto()
    e = _entradas(texto)
    assert (e["NocheHoraEntrada"], e["NocheHoraSalida"]) == ("19", "3")
    assert [e[f"Noche{d}"] for d in ("Lunes", "Martes", "Miercoles", "Jueves")] == ["true"] * 4
    assert e["NocheDomingo"] == "false"
    assert "NocheViernes" not in e
    assert "viernes y sábado: nunca" in texto


def test_oro_pro_trae_los_mismos_valores_de_fabrica_que_la_replica():
    e = _entradas(_texto())
    p = R.Parametros()
    assert float(e["ProStFactor"]) == p.st_factor and int(e["ProStAtr"]) == p.st_atr
    assert int(e["ProEmaLargo"]) == p.ema_tendencia and int(e["ProHtfEma"]) == p.htf_ema
    assert e["ProHtf"] == f"PERIOD_M{p.htf_minutos}"
    assert (e["ProUsarAdx"] == "true") == p.usar_adx and float(e["ProAdxMinimo"]) == p.adx_minimo
    assert (e["ProUsarRsi"] == "true") == p.usar_rsi
    assert (int(e["ProHoraDesde"]) * 60, int(e["ProHoraHasta"]) * 60) == p.horario
    assert int(e["ProAtrLargo"]) == p.atr_largo and float(e["ProAtrMult"]) == p.atr_mult
    assert float(e["ProStopMinAtr"]) == p.stop_min_atr
    assert (float(e["ProR1"]), float(e["ProR2"]), float(e["ProR3"])) == p.r
    assert (float(e["ProParte1Pct"]), float(e["ProParte2Pct"])) == p.partes_pct


def test_las_magias_de_cada_regla_son_distintas_y_no_predice():
    texto = _texto()
    magias = dict(re.findall(r"#define (MAGIA_\w+)\s+(\d+)", texto))
    assert len(magias) == 6 and len(set(magias.values())) == 6  # Noche, Oro PRO (4) y Ruptura
    assert "No predice el precio" in texto


def _domingo_numero(anio: int, mes: int, n: int, hora_utc: int) -> datetime:
    """El mismo algoritmo de DomingoNumero() del robot."""
    primero = datetime(anio, mes, 1, tzinfo=timezone.utc)
    dia_semana = (primero.weekday() + 1) % 7  # 0 = domingo, como MqlDateTime.day_of_week
    hasta_domingo = (7 - dia_semana) % 7
    return primero + timedelta(days=hasta_domingo + 7 * (n - 1), hours=hora_utc)


def _verano_eeuu(gmt: datetime) -> bool:
    return _domingo_numero(gmt.year, 3, 2, 7) <= gmt < _domingo_numero(gmt.year, 11, 1, 6)


def test_el_horario_de_verano_de_estados_unidos_coincide_con_zoneinfo():
    texto = _texto()
    assert "DomingoNumero(t.year, 3, 2, 7)" in texto and "DomingoNumero(t.year, 11, 1, 6)" in texto
    ny = ZoneInfo("America/New_York")
    for anio in range(2009, 2031):
        for mes, dia in ((3, 1), (11, 1)):
            t = datetime(anio, mes, dia, tzinfo=timezone.utc)
            for _ in range(24 * 15):  # cada hora de las dos primeras semanas del mes del cambio
                esperado = t.astimezone(ny).utcoffset() == timedelta(hours=-4)
                assert _verano_eeuu(t) == esperado, t
                t += timedelta(hours=1)


def test_avisa_al_celular_por_la_app_de_metatrader_que_es_gratis():
    # En TradingView, el plan Basic no deja ninguna alerta técnica («límite de 0», 01-12-2026).
    texto = _texto()
    assert _entradas(texto)["AvisarAlCelular"] == "true"
    assert "SendNotification(t)" in texto and "StringSubstr(t, 0, 255)" in texto
    assert "TERMINAL_NOTIFICATIONS_ENABLED" in texto and "MQL_TESTER" in texto
    for aviso in (
        "Noche: compra de",
        "Oro PRO: %s de",
        "Ruptura: compra de",
        "salió %.2f lote en %s",
        "listo en la cuenta",
        "no abre nada más",
    ):
        assert aviso in texto, aviso
