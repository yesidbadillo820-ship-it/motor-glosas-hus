"""El mapa de la estrategia «Oro PRO» (02-12-2026): el cono de la próxima hora y las líneas de lo que viene.

El cono se prueba con un camino al azar armado a propósito, cuya volatilidad sigue el perfil de las medias horas:
si las cuentas están bien, el precio termina dentro del cono de 68 % y de 95 % más o menos esas veces. El script
de TradingView no se puede correr aquí: se comprueba que use el mismo perfil, las mismas cuentas de la estrategia
y de la regla Ruptura, y que el mapa no ponga ni quite operaciones.
"""

from __future__ import annotations

import json
import math
import random
import re
from pathlib import Path

import pytest

from mercados.oro import ruptura as RUP
from mercados.oro.tradingview import cono as C

CARPETA = Path(__file__).resolve().parents[2] / "mercados" / "oro" / "tradingview"
ESTRATEGIA = CARPETA / "oro_pro_estrategia.pine"


def _camino(
    dias: int, semilla: int, base: float = 2e-4, empieza: int = 0
) -> tuple[list[int], list[float]]:
    """Minutos seguidos (hora de Nueva York contada como UTC) con un movimiento normal que sigue el perfil."""
    azar = random.Random(semilla)
    ny, c = [], []
    precio = 2000.0
    for i in range(dias * 1440):
        t = empieza + i * 60
        minuto = (t % 86400) // 60
        sigma = base * C.factor(minuto) * C.RAIZ_PI_MEDIOS
        precio *= math.exp(azar.gauss(0.0, sigma))
        ny.append(t)
        c.append(precio)
    return ny, c


def test_el_perfil_tiene_48_medias_horas_su_fuente_y_promedia_uno():
    datos = json.loads((CARPETA / "perfil_volatilidad.json").read_text(encoding="utf-8"))
    assert len(C.PERFIL) == 48 and len(datos["medias_horas"]) == 48
    assert "HistData" in datos["fuente"] and datos["parecido_entre_mitades"] > 0.9
    assert sum(C.PERFIL) / 48 == pytest.approx(1.0, abs=0.01)
    # Lo más movido es la mañana de Nueva York (8:30 a 10:30) y lo más quieto, la tarde.
    assert C.factor(9 * 60 + 30) == max(C.PERFIL)
    assert C.factor(9 * 60 + 30) > 1.5 > C.factor(16 * 60 + 30)


def test_el_factor_de_un_minuto_es_el_de_su_media_hora_y_da_la_vuelta_al_dia():
    assert (
        C.factor(0) == C.PERFIL[0] and C.factor(29) == C.PERFIL[0] and C.factor(30) == C.PERFIL[1]
    )
    assert C.factor(1439) == C.PERFIL[47]
    assert C.factor(1440 + 31) == C.PERFIL[1]  # el minuto 31 del día siguiente


def test_la_base_quita_el_efecto_de_la_hora():
    # El mismo movimiento cuenta menos en la hora más movida que en la más quieta.
    m_movido, m_quieto = 9 * 60 + 30, 17 * 60 + 30
    assert C.base([2.0], [m_movido]) == pytest.approx(2.0 / C.factor(m_movido))
    assert C.base([2.0], [m_movido]) < C.base([2.0], [m_quieto])
    assert C.base([], []) == 0.0


def test_las_desviaciones_suman_varianzas_y_el_cono_de_95_es_el_doble():
    d = C.desviaciones(1e-4, 9 * 60, 60)
    assert d[0] == pytest.approx(1e-4 * C.factor(9 * 60 + 1) * C.RAIZ_PI_MEDIOS)
    assert all(b > a for a, b in zip(d, d[1:]))
    con = C.cono(2000.0, 1e-4, 9 * 60)
    assert sorted(con) == [15, 30, 45, 60]
    assert con[60][1] == pytest.approx(2 * con[60][0])
    assert con[60][0] == pytest.approx(2000.0 * d[59])
    # Sin movimiento, no hay cono.
    assert C.cono(2000.0, 0.0, 600)[60] == (0.0, 0.0)


def test_en_un_camino_al_azar_que_sigue_el_perfil_el_cono_acierta_lo_que_promete():
    ny, c = _camino(dias=40, semilla=7)
    r = C.calibrar(ny, c)
    assert r["n"] > 3000
    assert r["dentro_68"] == pytest.approx(68.3, abs=4)
    assert r["dentro_95"] == pytest.approx(95.4, abs=3)


def test_sin_el_perfil_el_cono_se_queda_corto_en_la_manana():
    ny, c = _camino(dias=40, semilla=11)
    manana = (8 * 60, 10 * 60)
    con = C.calibrar(ny, c, franja=manana)
    plano = C.calibrar(ny, c, franja=manana, con_perfil=False)
    assert con["dentro_68"] > plano["dentro_68"] + 5
    assert con["dentro_68"] == pytest.approx(68.3, abs=6)


def test_sin_datos_o_con_huecos_no_mide_ni_se_cae():
    assert C.calibrar([], []) == {"n": 0}
    ny, c = _camino(dias=1, semilla=3)
    # Un hueco de una hora cada 90 minutos: nunca hay 120 minutos seguidos.
    ny_huecos = [t + (i // 90) * 3600 for i, t in enumerate(ny)]
    assert C.calibrar(ny_huecos, c) == {"n": 0}


# ───────────── El script de TradingView ─────────────


def _pine() -> str:
    return ESTRATEGIA.read_text(encoding="utf-8")


def test_el_script_usa_el_mismo_perfil_que_el_json():
    m = re.search(r"var array<float> PERFIL = array\.from\(([^)]*)\)", _pine())
    assert m, "no está el perfil en el script"
    numeros = [float(x) for x in m.group(1).split(",")]
    assert numeros == pytest.approx(list(C.PERFIL), abs=1e-9)


def test_el_mapa_no_pone_ni_quita_operaciones():
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    for orden in (
        "strategy.entry(",
        "strategy.exit(",
        "strategy.close(",
        "strategy.close_all(",
        "strategy.cancel(",
    ):
        assert orden not in mapa, orden
    # Las órdenes de la estrategia siguen siendo las mismas: una entrada, tres salidas y el cierre del horario.
    assert antes.count("strategy.entry(") == 1 and antes.count("strategy.exit(") == 3
    assert antes.count("strategy.close_all(") == 1


def test_el_mapa_usa_el_mismo_stop_de_la_estrategia_y_la_misma_regla_ruptura():
    texto = _pine()
    assert "distancia := math.max(distancia, stopMinAtr * atr)" in texto  # el de la estrategia
    assert "distPlan = math.max(distPlanBase, stopMinAtr * atr)" in texto  # el del mapa
    assert 'tipoStop == "ATR" ? atrMult * atr' in texto
    p = RUP.Parametros()
    assert f"ta.sma(hlc3, {p.vwap_velas})" in texto
    assert f"ta.highest(high, {p.maximo_velas})" in texto
    assert f"ta.atr({p.atr_largo})" in texto
    assert f"edad >= {p.validez_velas}" in texto and f"{p.atr_mult} * rupAtr" in texto
    assert "vw < vw[1] and vw[1] < vw[2]" in texto and p.velas_cayendo == 2
    # Lleva la compra como la referencia: el stop sube con la apertura y sale a las 5 velas.
    assert f"open - {p.trailing_usd}" in texto and f"enCurso >= {p.velas_maximas}" in texto
    assert f"{p.atr_mult} * atrO" in texto
    # La Ruptura se lee de la última vela de 1 hora cerrada (no repinta).
    assert (
        'request.security(syminfo.tickerid, "60", rupturaH1(), lookahead = barmerge.lookahead_on)'
        in texto
    )
    assert (
        "[nivel[1], atrO[1], edad[1], enCurso[1], precioEnt[1], atrCorto[1], stopR[1], salida[1], motivo[1], haceSalida[1], resultadoR[1]]"
        in texto
    )


def test_el_mapa_trae_sus_capas_encendidas_y_dice_que_no_son_ordenes():
    texto = _pine()
    capas = dict(re.findall(r"^(ver\w+) = input\.bool\((true|false),", texto, re.M))
    for capa in (
        "verPlanPro",
        "verPlanRup",
        "verNoche",
        "verDia",
        "verCono",
        "verFrenadas",
        "verAhora",
    ):
        assert capas.get(capa) == "true", capa
    assert "no son órdenes" in texto.lower() or "no órdenes" in texto.lower()
    assert "no es una recomendación" in texto.lower()
    assert "max_polylines_count" in texto and "max_labels_count = 500" in texto
    assert 'str.tostring(x, "#' not in texto
    # El cono dice lo que acertó en 17 años.
    assert "70 %" in texto and "93 %" in texto


def test_lo_que_mostraron_las_capturas_del_02_12_no_vuelve():
    texto = _pine()
    # 11:01: la cuenta regresiva de la Noche contaba desde la apertura de la vela (un minuto de más).
    assert "horasYMinutos(math.max(0, 19 * 60 - nyMinCierre))" in texto
    # 11:01: la etiqueta del cono de 95 % se metía debajo del tablero «Ahora»; van a la izquierda del punto.
    for rotulo in ('"En 1 h, 95 %: ±"', '"68 %: ±"'):
        renglon = next(r for r in texto.splitlines() if rotulo in r)
        assert "style = label.style_label_right" in renglon, rotulo
    # 11:20: «frenada hoy» hacía creer que la señal quedaba frenada todo el día. Los filtros (EMA,
    # temporalidad mayor, RSI, ADX, horario) cambian en el día: el mapa dice «ahora».
    assert (
        "frenada hoy" not in texto and "Filtros hoy" not in texto and "Hoy la frenar" not in texto
    )
    assert "frenada ahora" in texto and "Filtros ahora" in texto
    # 11:33: «Ruptura: salió en el stop…» (algo que ya pasó) se dibujaba a la derecha, encima del TP2 de
    # la próxima entrada, a 0,63 USD. Va solo en el tablero «Ahora».
    assert not any("nuevaEtiqueta(" in r and "rupSalida" in r for r in texto.splitlines())
    assert '"salió " + rupMotivo' in texto


def test_la_ema_sube_la_entrada_posible_en_vez_de_frenarla():
    """11:42 del 02-12: decía «Compra posible > 3.645,58 · frenada ahora (precio bajo la EMA)».

    La estrategia entra en la vela que hace dar la vuelta al Supertrend solo si esa misma vela cierra
    también del otro lado de la EMA. Una vela que cerrara arriba de la EMA (3.646,8) sí compraba: la
    EMA no frena, sube el nivel. Si la estrategia cambia esa regla, esta prueba avisa que el mapa
    también tiene que cambiar.
    """
    texto = _pine()
    # La regla de la estrategia: el filtro de la EMA mira el cierre de la vela de la vuelta.
    assert "okCompra = (not usarTendencia or close > emaTendencia)" in texto
    assert "okVenta = (not usarTendencia or close < emaTendencia)" in texto
    assert '"Supertrend" => stGiroArriba' in texto and '"Supertrend" => stGiroAbajo' in texto
    # El mapa: si la EMA queda más allá de la línea del Supertrend, la entrada posible pasa a la EMA.
    assert (
        "emaPide = usarTendencia and not na(emaTendencia) and (ladoPlan == 1 ? emaTendencia > nivelPlan : emaTendencia < nivelPlan)"
        in texto
    )
    assert "nivelEnt = emaPide ? emaTendencia : nivelPlan" in texto
    # Los demás filtros se miran con un cierre un centavo más allá de esa entrada: la EMA ya no frena.
    assert "frenos(ladoPlan, nivelEnt + ladoPlan * syminfo.mintick)" in texto
    antes, mapa = texto.split("7 · EL MAPA", 1)
    assert "frenos(ladoPlan, nivelPlan)" not in mapa and "frenos(ladoPlan, ent)" not in mapa
    # La entrada posible, la contraria y el tablero usan ese nivel, y dicen cuándo es la EMA.
    assert "float ent = nivelEnt" in mapa and "nuevaEtiqueta(xEtq, nivelEnt" in mapa
    assert "numero(nivelEnt, 2) + (emaPide ? " in mapa
    assert (
        "nivelPlan - (minimoReciente" not in mapa
    )  # el stop de swing se mide desde la entrada posible


def test_las_etiquetas_del_mapa_no_quedan_debajo_de_los_tableros():
    """12:00 del 02-12: el tablero de resultados (abajo a la derecha) tapaba los números de TP1, TP2 y
    TP3 de la venta posible, y el tablero «Ahora» (arriba a la derecha) tapaba «Máx. de ayer 3.677,41».

    Las etiquetas iban al final de las líneas, 40 velas a la derecha, donde están los tableros. Ahora
    van junto a la última vela, y las líneas siguen yendo hacia la derecha.
    """
    texto = _pine()
    assert re.search(r"^ETQ_VELAS = [1-5]$", texto, re.M)
    antes, mapa = texto.split("7 · EL MAPA", 1)
    assert "int xEtq = bar_index + ETQ_VELAS" in mapa and "xFin" not in mapa
    llamadas = [
        r
        for r in mapa.splitlines()
        if ("nuevaEtiqueta(" in r or "etiquetaRuptura(" in r) and "=>" not in r and "//" not in r
    ]
    assert len(llamadas) >= 10
    assert all("nuevaEtiqueta(xEtq, " in r or "etiquetaRuptura(xEtq, " in r for r in llamadas)
    # Los niveles del día: la etiqueta también va junto a la última vela.
    renglon = next(r for r in mapa.splitlines() if 'nombre + " " + numero(y, 2)' in r)
    assert "label.new(time + ETQ_VELAS * timeframe.in_seconds() * 1000, " in renglon
    assert "largoMapa" not in renglon
    # Las líneas siguen yendo hasta largoMapa velas a la derecha.
    assert "line.new(bar_index, y, bar_index + largoMapa, y" in mapa


def _bloque_que_la_contiene(renglones: list[str], i: int) -> str:
    """El primer renglón de código, hacia arriba, con menos sangría que el renglón i."""
    sangria = len(renglones[i]) - len(renglones[i].lstrip())
    for r in reversed(renglones[:i]):
        codigo = r.strip()
        if codigo and not codigo.startswith("//") and len(r) - len(r.lstrip()) < sangria:
            return codigo
    return ""


def test_los_numeros_del_cono_no_quedan_debajo_del_tablero_ahora():
    """14:19 del 02-12: «68 %: ±5,74» se veía borrosa detrás del tablero «Ahora», encima de «Filtros ahora».

    La punta del cono queda una hora a la derecha de la última vela y arriba, que es donde va el tablero.
    Pasar el texto a la izquierda de la punta (11:01) no alcanzó. Con el tablero a la vista, los números del
    cono van en su renglón «Próxima hora», y al pasar el mouse dice lo que acertó el cono en 17 años. En la
    punta solo salen si el tablero está apagado.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = mapa.splitlines()
    for rotulo in ('"En 1 h, 95 %: ±"', '"68 %: ±"'):
        i = next(n for n, r in enumerate(renglones) if rotulo in r)
        assert _bloque_que_la_contiene(renglones, i) == "if not verAhora", rotulo
    i = next(n for n, r in enumerate(renglones) if 'fila(ahora, 9, "Próxima hora", "±"' in r)
    ayuda = renglones[i + 1]
    assert "table.cell_set_tooltip(ahora, 1, 9, " in ayuda
    assert "70 %" in ayuda and "93 %" in ayuda and "no hacia dónde" in ayuda
    # El ajuste del tablero lo dice, para que nadie busque las etiquetas en la punta.
    renglon = next(r for r in texto.splitlines() if r.startswith("verAhora = input.bool("))
    assert "Próxima hora" in renglon and "punta del cono" in renglon


def _y_libre(puestas: list[float], y: float, sep: float) -> float:
    """La cuenta de yLibre del script (el Pine no se puede correr aquí): la etiqueta se corre de a un
    cuarto de la separación, mirando primero arriba y luego abajo, hasta quedar a esa distancia de todas
    las que ya se pusieron."""
    r = y
    for k in range(61):
        arriba, abajo = y + k * sep / 4, y - k * sep / 4
        libre_arriba = all(abs(arriba - y0) >= sep for y0 in puestas)
        libre_abajo = all(abs(abajo - y0) >= sep for y0 in puestas)
        if libre_arriba or libre_abajo:
            r = arriba if libre_arriba else abajo
            break
    puestas.append(r)
    return r


def test_las_etiquetas_cercanas_no_se_montan():
    """10:58 del 04-12: «SL Ruptura 3.756,24» tapaba «Máx. de la noche 3.754,24», a 2 USD.

    Las etiquetas de la columna junto a la última vela quedan al menos a sepEtq una de otra. Las de las
    entradas se ponen primero y quedan en su precio; los niveles del día van al final y se corren lo justo.
    La línea sigue en el precio y el número de la etiqueta no cambia.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    # Las dos funciones que ponen etiquetas en esa columna pasan por yLibre; el texto lleva el precio real.
    nueva = next(r for r in mapa.splitlines() if "array.push(etiquetasMapa, label.new(x, " in r)
    assert "label.new(x, yLibre(y), t," in nueva
    renglon = next(r for r in mapa.splitlines() if 'nombre + " " + numero(y, 2)' in r)
    assert "* 1000, yLibre(y), nombre" in renglon
    assert "line.new(x1, y, time_close" in mapa  # la línea del nivel sigue en su precio
    # En cada vela se empieza de cero, y los niveles del día van después de la Ruptura.
    assert "array.clear(yEtiquetas)" in mapa
    assert mapa.index("// Ruptura: la orden pendiente") < mapa.index(
        'nivelDelDia(hoyInicio, ayerMax, "Máx. de ayer"'
    )
    # La separación: el 3,5 % de lo que recorren las velas, la EMA y el Supertrend en 120 velas.
    assert re.search(r"^VELAS_VISTA = 120$", mapa, re.M)
    assert "sepEtq = 0.035 * (altoVista - bajoVista)" in mapa
    assert "k * sepEtq / 4" in mapa

    # Los precios de la captura, en el orden nuevo, con la separación que dio Dukascopy a las 10:57. La
    # orden de la Ruptura (3.777,98) ya no va en esta columna: va encima de su línea, a la izquierda de la
    # última vela, porque ninguna vela llegó ahí (la prueba siguiente).
    sep = 2.82
    puestas: list[float] = []
    for nombre, y in {"Contraria": 3705.93, "SL Ruptura": 3756.24}.items():
        assert _y_libre(puestas, y, sep) == y, nombre  # las de las entradas, en su precio exacto
    dia = {
        "Máx. de ayer": 3777.98,
        "Mín. de ayer": 3637.81,
        "Cierre de ayer": 3733.75,
        "Apertura de hoy": 3730.13,
        "Máx. de la noche": 3754.24,
        "Mín. de la noche": 3630.92,
    }
    corrida = {nombre: _y_libre(puestas, y, sep) - y for nombre, y in dia.items()}
    for i, a in enumerate(puestas):
        assert all(abs(a - b) >= sep - 1e-9 for b in puestas[i + 1 :])
    assert corrida["Máx. de la noche"] == pytest.approx(-1.41)  # baja lo justo
    assert corrida["Máx. de ayer"] == 0  # el precio de la orden, pero ella ya no está en la columna
    assert corrida["Cierre de ayer"] == corrida["Apertura de hoy"] == 0  # a 3,62 una de otra


def _orden_que_ve_el_mapa(
    t: list[int], o: list[float], h: list[float], lo: list[float], c: list[float]
):
    """La orden pendiente de la Ruptura que el mapa ve en cada minuto (None si no hay), como rupturaH1() del
    script: el estado se arma al cierre de cada hora y el mapa lee el de la última hora cerrada. Sin los
    stops de la compra: cambian cuándo sale, no dónde va la orden."""
    hs = RUP.velas_de_una_hora(t, o, h, lo, c)
    vw = RUP.vwap(hs, 11, False)
    nivel, edad, en_curso, al_cierre = None, 0, -1, []
    for k in range(len(hs.t)):
        if en_curso >= 0:
            en_curso = -1 if en_curso + 1 >= 5 else en_curso + 1
        elif nivel is not None:
            edad += 1
            if hs.h[k] >= nivel:
                en_curso, nivel = 0, None
            elif edad >= 8:
                nivel = None
        if en_curso < 0 and RUP.vwap_cayendo(vw, k, 2):
            nivel, edad = max(hs.h[max(0, k - 29) : k + 1]), 0
        al_cierre.append(nivel)
    hora = {th: k for k, th in enumerate(hs.t)}
    return [al_cierre[hora[ti // 3600 * 3600] - 1] if hora[ti // 3600 * 3600] else None for ti in t]


def test_la_etiqueta_de_la_ruptura_no_queda_debajo_del_tablero_ahora():
    """13:50 del 04-12: de «Ruptura: compra si toca 3.777,98 · vale 4 velas de 1 h» solo se leía
    «Ruptura: compra si»; lo demás quedaba detrás del tablero «Ahora».

    La orden va en el máximo de las últimas 30 velas de 1 hora, arriba, que es donde está el tablero. Junto
    a la última vela quedaban unos 84 píxeles antes del tablero, y la etiqueta medía unos 225. Mientras la
    orden espera, ninguna vela pasó de ese precio (a las 13:49, la más alta de las últimas 120 fue 3.773,18,
    a las 12:24), así que la etiqueta va encima de la línea y a la izquierda de la última vela. Si alguna
    vela ya pasó, va en la columna, para no taparla. En 5 semanas de Dukascopy (26.779 minutos con la orden
    en el mapa) eso solo pasó cuando la orden se tocó en la hora que corre: 8 horas, 228 minutos.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = mapa.splitlines()
    assert "altoVelas = ta.highest(high, VELAS_VISTA)" in mapa
    assert "altoVista = math.max(altoVelas, " in mapa  # la misma cuenta, una sola vez
    i = next(n for n, r in enumerate(renglones) if r.startswith("etiquetaRuptura("))
    funcion = [r.strip() for r in renglones[i : i + 5]]
    assert funcion[0] == "etiquetaRuptura(int xEtq, float y, string t, color fondo, string tip) =>"
    # Si alguna vela pasó del precio, en la columna; si no, encima de la línea.
    assert funcion[1:4] == ["if altoVelas > y", "nuevaEtiqueta(xEtq, y, t, fondo, tip)", "else"]
    encima = funcion[4]
    assert "label.new(bar_index, y, t, style = label.style_label_lower_right," in encima
    assert "yLibre" not in encima  # no va en la columna: no corre a las demás
    # Las dos etiquetas de la Ruptura que van arriba (la orden y la compra) pasan por ahí; los stops, no.
    for rotulo, y in (
        ('"Ruptura: compra si toca "', "rupNivel"),
        ('"Ruptura: comprada desde "', "rupEntrada"),
    ):
        renglon = next(r for r in renglones if rotulo in r)
        assert renglon.strip().startswith(f"etiquetaRuptura(xEtq, {y}, "), rotulo
    for y in ("slR", "rupStop"):
        assert any(
            r.strip().startswith(f'nuevaEtiqueta(xEtq, {y}, "SL Ruptura "') for r in renglones
        ), y

    # La regla que lo permite, en un camino al azar de 20 días: mientras la orden espera, ninguna de las
    # últimas 120 velas pasa de ella, salvo si la tocó en la hora que corre.
    t, c = _camino(20, semilla=7)
    o = [c[0]] + c[:-1]
    h = [max(a, b) + 0.25 * abs(b - a) for a, b in zip(o, c)]
    lo = [min(a, b) - 0.25 * abs(b - a) for a, b in zip(o, c)]
    ordenes = _orden_que_ve_el_mapa(t, o, h, lo, c)
    espera = encima_de_la_orden = 0
    for i, nivel in enumerate(ordenes):
        if nivel is None:
            continue
        espera += 1
        if max(h[max(0, i - 119) : i + 1]) > nivel:
            encima_de_la_orden += 1
            inicio_hora = i - (t[i] % 3600) // 60
            assert max(h[inicio_hora : i + 1]) >= nivel, i  # la tocó en esta hora
    # Hubo órdenes (14.280 minutos), y alguna se tocó a mitad de hora (250 minutos).
    assert espera > 5000 and encima_de_la_orden > 0


def test_tres_etiquetas_en_el_mismo_precio_quedan_separadas_y_las_lejanas_no_se_mueven():
    puestas: list[float] = []
    ys = [_y_libre(puestas, 100.0, 2.0) for _ in range(3)]
    assert ys[0] == 100.0
    assert sorted(ys) == pytest.approx([98.0, 100.0, 102.0], abs=0.51)
    assert min(abs(a - b) for i, a in enumerate(ys) for b in ys[i + 1 :]) >= 2.0 - 1e-9
    assert _y_libre(puestas, 150.0, 2.0) == 150.0  # lejos de todas: en su precio
