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
    assert "frenos(ladoPlan, nivelEnt + ladoPlan * syminfo.mintick, corto)" in texto
    antes, mapa = texto.split("7 · EL MAPA", 1)
    assert "frenos(ladoPlan, nivelPlan" not in mapa and "frenos(ladoPlan, ent" not in mapa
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
    # Los niveles del día: la etiqueta también va junto a la última vela, en la misma columna (en velas, no en
    # tiempo: contada en tiempo, en las últimas velas de la sesión caía después del cierre; banco, 04-12).
    renglon = next(r for r in mapa.splitlines() if "enColumna(y, t, n, " in r)
    assert "label.new(bar_index + ETQ_VELAS, y, t, " in renglon
    assert "largoMapa" not in renglon and "xloc.bar_time" not in renglon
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


def _fila_del_tablero(renglones: list[str], nombre: str) -> tuple[int, int]:
    """El renglón de código con la fila del tablero «Ahora» que empieza con ese nombre, y su número de fila.

    El número no se fija en las pruebas: el 09-12 la frase y la noticia corrieron las filas, y lo que importa es
    que la fila exista y que su ayuda vaya en ella."""
    patron = re.compile(r"fila\(ahora, (\d+), " + re.escape(nombre))
    for i, r in enumerate(renglones):
        m = patron.search(r)
        if m:
            return i, int(m.group(1))
    raise AssertionError(f"el tablero «Ahora» no tiene la fila {nombre}")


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
    i, n = _fila_del_tablero(renglones, '"Próxima hora", "±"')
    ayuda = renglones[i + 1]
    assert f"table.cell_set_tooltip(ahora, 1, {n}, " in ayuda  # en la misma fila
    assert "70 %" in ayuda and "93 %" in ayuda and "no hacia dónde" in ayuda
    # El ajuste del tablero lo dice, para que nadie busque las etiquetas en la punta.
    renglon = next(r for r in texto.splitlines() if r.startswith("verAhora = input.bool("))
    assert "Próxima hora" in renglon and "punta del cono" in renglon


def _y_libre(puestas: list[float], y: float, sep: float) -> float | None:
    """La cuenta de yLibre del script (el Pine no se puede correr aquí): la etiqueta se corre de a un
    cuarto de la separación, mirando primero arriba y luego abajo, hasta quedar a esa distancia de todas
    las que ya se pusieron, y a lo sumo un renglón (la separación). None si a un renglón no cabe."""
    for k in range(5):
        arriba, abajo = y + k * sep / 4, y - k * sep / 4
        libre_arriba = all(abs(arriba - y0) >= sep for y0 in puestas)
        libre_abajo = all(abs(abajo - y0) >= sep for y0 in puestas)
        if libre_arriba or libre_abajo:
            r = arriba if libre_arriba else abajo
            puestas.append(r)
            return r
    return None


def _columna(
    etiquetas: list[tuple[str, float]], sep: float
) -> list[tuple[float, str, list[float]]]:
    """La columna como la arma enColumna(): cada etiqueta en su lugar libre o, si no cabe, su texto junto
    al de la más cercana. Devuelve (dónde queda, texto, precios de los textos que lleva)."""
    puestas: list[float] = []
    columna: list[tuple[float, str, list[float]]] = []
    for texto, y in etiquetas:
        r = _y_libre(puestas, y, sep)
        if r is None:
            i = min(range(len(puestas)), key=lambda q: abs(puestas[q] - y))
            donde, t, precios = columna[i]
            columna[i] = (donde, t + " · " + texto, precios + [y])
        else:
            columna.append((r, texto, [y]))
    return columna


def test_las_etiquetas_cercanas_no_se_montan():
    """10:58 del 04-12: «SL Ruptura 3.756,24» tapaba «Máx. de la noche 3.754,24», a 2 USD.

    Las etiquetas de la columna junto a la última vela quedan al menos a sepEtq una de otra. Las de las
    entradas se ponen primero y quedan en su precio; los niveles del día van al final y se corren lo justo.
    La línea sigue en el precio y el número de la etiqueta no cambia.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = [r.strip() for r in mapa.splitlines()]
    # Las dos funciones que ponen etiquetas en esa columna pasan por enColumna (yLibre o se junta); la
    # etiqueta se crea en el precio real y su texto lleva ese precio.
    i = renglones.index("nuevaEtiqueta(int x, float y, string t, color fondo, string tip) =>")
    assert renglones[i + 1 : i + 2] == ["if not na(y)"]
    assert renglones[i + 2].startswith(
        'enColumna(y, t, "", tip, label.new(x, y, t, style = label.style_label_left,'
    )
    renglon = next(r for r in renglones if "label.new(bar_index + ETQ_VELAS, " in r)
    assert renglon.startswith('enColumna(y, t, n, "", label.new(bar_index + ETQ_VELAS, y, t, ')
    assert 'string t = n + " " + numero(y, 2)' in renglones
    assert "line.new(x1, y, time_close" in mapa  # la línea del nivel sigue en su precio
    # En cada vela se empieza de cero, y los niveles del día van después de la Ruptura.
    assert "array.clear(yEtiquetas)" in mapa and "array.clear(etiquetasColumna)" in mapa
    assert "array.clear(tipsColumna)" in mapa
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


def test_la_etiqueta_que_no_cabe_a_un_renglon_se_junta_con_la_mas_cercana():
    """14:30 del 04-12: «SL Ruptura 3.756,24» quedó en 3.748, debajo de TP3, a 8 USD de su línea, y «Máx. de
    la noche 3.754,24» en 3.746.

    «Venta posible», su SL y sus objetivos iban a 3,27 uno de otro, y la separación era de 1,76 (Dukascopy,
    14:29): entre dos de ellas no cabía otra, y yLibre la corría hasta salir del grupo. En 5 semanas de
    Dukascopy (del 25-10 al 04-12, copiando lo que dibuja el script), 7.147 de 40.769 minutos tenían alguna
    etiqueta a más de un renglón de su línea; la peor, «Apertura de hoy», a 20 USD (04-12, 9:24). Ahora se
    corre a lo sumo un renglón y, si no cabe, su texto va en la etiqueta más cercana: así pasaría en esos
    mismos minutos, casi siempre con un solo texto de más (6.798), a veces con dos (332) o tres (17).
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = [r.strip() for r in mapa.splitlines()]
    assert "for k = 0 to 4" in renglones and "for k = 0 to 60" not in renglones
    assert "float r = sepEtq > 0 ? na : y" in renglones  # sin separación, en su precio
    i = renglones.index("enColumna(float y, string t, string nombre, string tip, label nueva) =>")
    funcion = renglones[i : i + 45]
    # Si no cabe, se borra la nueva y su texto va al final del de la más cercana (en precio) donde quepa; con el
    # tablero a la vista, ninguna pasa de LARGO_ETIQUETA (16:21 del 04-12; la prueba de mapa.py lo revisa en
    # todos los minutos del banco).
    assert funcion[1:4] == ["float r = yLibre(y)", "if na(r)", "label.delete(nueva)"]
    assert "if na(dMin) or d < dMin" in funcion
    assert "int largo = verAhora ? LARGO_ETIQUETA : 100000" in funcion
    assert 'label.set_text(vecina, texto + " · " + t)' in funcion
    # Si cabe, se mueve a su lugar y queda anotada para las siguientes.
    assert "label.set_y(nueva, r)" in funcion and "array.push(etiquetasColumna, nueva)" in funcion

    # La columna de la captura, en el orden del script.
    sep = 1.76
    etiquetas = [
        ("Venta posible < 3.759,82", 3759.82),
        ("SL 3.763,09", 3763.09),
        ("TP1 3.756,55", 3756.55),
        ("TP2 3.753,28", 3753.28),
        ("TP3 3.750,01", 3750.01),
        ("Ruptura: comprada desde 3.777,98", 3777.98),
        ("SL Ruptura 3.756,24", 3756.24),
        ("Máx. de ayer 3.777,98", 3777.98),
        ("Mín. de ayer 3.637,81", 3637.81),
        ("Cierre de ayer 3.733,75", 3733.75),
        ("Apertura de hoy 3.730,13", 3730.13),
        ("Máx. de la noche 3.754,24", 3754.24),
        ("Mín. de la noche 3.630,92", 3630.92),
    ]
    columna = _columna(etiquetas, sep)
    textos = {t: donde for donde, t, _ in columna}
    assert textos["TP1 3.756,55 · SL Ruptura 3.756,24"] == 3756.55
    assert textos["TP2 3.753,28 · Máx. de la noche 3.754,24"] == 3753.28
    assert textos["Máx. de ayer 3.777,98"] == pytest.approx(3777.98 + sep)  # un renglón arriba
    assert len(columna) == len(etiquetas) - 2
    # Ningún texto queda a más de un renglón de su línea, y ninguna etiqueta se monta en otra.
    for donde, t, precios in columna:
        assert all(abs(donde - p) <= sep + 1e-9 for p in precios), t
    ys = sorted(donde for donde, _, _ in columna)
    assert all(b - a >= sep - 1e-9 for a, b in zip(ys, ys[1:]))


def _viernes_tarde(t: int) -> bool:
    """La última vela del viernes (16:00 de Nueva York, contada como UTC): ahí no compra y la compra sale."""
    return RUP._viernes_tarde(t, RUP.Parametros().hora_viernes)


def _ruptura_al_cierre(hs: RUP.Horas) -> list[tuple]:
    """El estado de la Ruptura al cierre de cada vela de 1 hora, como rupturaH1() del script: la orden
    pendiente (None si no hay), las velas que lleva la compra (-1 si no hay), la entrada, el stop, el ATR de
    la orden y la salida de esa hora ((precio, motivo), o None)."""
    p = RUP.Parametros()
    vw = RUP.vwap(hs, p.vwap_velas, False)
    a200 = RUP.atr(hs.h, hs.lo, hs.c, p.atr_largo)
    a50 = RUP.atr(hs.h, hs.lo, hs.c, 50)
    nivel = atr_o = entrada = stop = None
    edad, en_curso, al_cierre = 0, -1, []
    for k in range(len(hs.t)):
        viernes = _viernes_tarde(hs.t[k])
        salida = None
        if en_curso >= 0:
            en_curso += 1
            if viernes:
                salida = (hs.o[k], "el viernes")
            elif en_curso >= p.velas_maximas:
                salida = (hs.o[k], "a las 5 velas")
            else:
                if hs.o[k] > entrada and hs.o[k] - p.trailing_usd > stop:
                    stop = hs.o[k] - p.trailing_usd
                if hs.o[k] <= stop:
                    salida = (hs.o[k], "en el stop")
                elif hs.lo[k] <= stop:
                    salida = (stop, "en el stop")
        elif nivel is not None:
            edad += 1
            if hs.h[k] >= nivel and not viernes:
                en_curso, entrada, nivel = 0, max(nivel, hs.o[k]), None
                stop = entrada - p.atr_mult * atr_o
                if hs.c[k] <= stop:
                    salida = (stop, "en el stop")
            elif edad >= p.validez_velas:
                nivel = None
        if salida is not None:
            en_curso = -1
        con_200, con_50 = a200[k] > 0, a50[k] > 0  # sin ATR (los primeros) no hay orden
        if en_curso < 0 and RUP.vwap_cayendo(vw, k, p.velas_cayendo) and (con_200 or con_50):
            nivel, edad = max(hs.h[max(0, k - p.maximo_velas + 1) : k + 1]), 0
            atr_o = a200[k] if con_200 else a50[k]
        al_cierre.append((nivel, en_curso, entrada, stop, atr_o, salida))
    return al_cierre


def _orden_que_ve_el_mapa(
    t: list[int], o: list[float], h: list[float], lo: list[float], c: list[float]
):
    """La orden pendiente de la Ruptura que el mapa ve en cada minuto (None si no hay): la de la última hora
    cerrada, si en la hora que corre ninguna vela la ha tocado (la que la toca ya marca la compra). El
    viernes desde las 16:00 no compra: ahí la orden sigue aunque una vela la toque."""
    hs = RUP.velas_de_una_hora(t, o, h, lo, c)
    al_cierre = _ruptura_al_cierre(hs)
    ve: list[float | None] = []
    for k in range(len(hs.t)):
        nivel = al_cierre[k - 1][0] if k else None
        viernes = _viernes_tarde(hs.t[k])
        alto_hora = -math.inf
        for i in range(hs.desde[k], hs.hasta[k]):
            alto_hora = max(alto_hora, h[i])
            ve.append(nivel if nivel is not None and (alto_hora < nivel or viernes) else None)
    return ve


def _compra_en_la_hora(
    hs: RUP.Horas, al_cierre: list[tuple], k: int, lo: list[float]
) -> tuple[float, tuple[int, float, str] | None] | None:
    """Lo que el mapa dice, minuto a minuto, de la compra que venía en la hora k (copia de la hora que corre
    del script): el stop de la hora y, si sale, el minuto, el precio y el motivo. None si no hay compra."""
    _, en_curso, entrada, stop, _, _ = al_cierre[k - 1]
    if en_curso < 0:
        return None
    p = RUP.Parametros()
    abre = hs.o[k]
    sube = abre - p.trailing_usd if abre > entrada and abre - p.trailing_usd > stop else stop
    viernes = _viernes_tarde(hs.t[k])
    if viernes or en_curso + 1 >= p.velas_maximas or abre <= sube:
        motivo = (
            "el viernes"
            if viernes
            else "a las 5 velas"
            if en_curso + 1 >= p.velas_maximas
            else "en el stop"
        )
        return sube, (hs.desde[k], abre, motivo)
    toque = next((i for i in range(hs.desde[k], hs.hasta[k]) if lo[i] <= sube), None)
    return sube, None if toque is None else (toque, sube, "en el stop")


def test_la_etiqueta_de_la_ruptura_no_queda_debajo_del_tablero_ahora():
    """13:50 del 04-12: de «Ruptura: compra si toca 3.777,98 · vale 4 velas de 1 h» solo se leía
    «Ruptura: compra si»; lo demás quedaba detrás del tablero «Ahora».

    La orden va en el máximo de las últimas 30 velas de 1 hora, arriba, que es donde está el tablero. Junto
    a la última vela quedaban unos 84 píxeles antes del tablero, y la etiqueta medía unos 225. Mientras la
    orden espera, ninguna vela pasó de ese precio (a las 13:49, la más alta de las últimas 120 fue 3.773,18,
    a las 12:24), así que la etiqueta va encima de la línea y a la izquierda de la última vela. Si alguna
    vela ya pasó, va en la columna, para no taparla. En 5 semanas de Dukascopy (26.779 minutos con la orden
    en el mapa) eso solo pasó cuando la orden se tocó en la hora que corre (8 horas, 228 minutos); desde la
    captura de las 14:30, la vela que la toca ya marca la compra (la prueba siguiente). Desde la de las
    15:22, el viernes desde las 16:00 no compra: ahí una vela puede pasar de la orden, y la etiqueta va en
    la columna.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = mapa.splitlines()
    assert "altoVelas = ta.highest(high, VELAS_VISTA)" in mapa
    assert "altoVista = math.max(altoVelas, " in mapa  # la misma cuenta, una sola vez
    i = next(n for n, r in enumerate(renglones) if r.startswith("etiquetaRuptura("))
    funcion = [r.strip() for r in renglones[i : i + 5]]
    assert (
        funcion[0]
        == "etiquetaRuptura(int xEtq, float y, string t, string corto, color fondo, string tip) =>"
    )
    # Si alguna vela pasó del precio, en la columna (con el tablero a la vista, el texto corto, si lo hay:
    # captura de las 16:21); si no, encima de la línea, con el texto completo.
    assert funcion[1:4] == [
        "if altoVelas > y",
        'nuevaEtiqueta(xEtq, y, verAhora and corto != "" ? corto : t, fondo, tip)',
        "else",
    ]
    encima = funcion[4]
    assert "label.new(bar_index, y, t, style = label.style_label_lower_right," in encima
    assert "yLibre" not in encima  # no va en la columna: no corre a las demás
    # Las etiquetas de la Ruptura que van arriba (la orden y la compra) pasan por ahí; los stops, no.
    for rotulo, ys in (
        ('"Ruptura: compra si toca "', ("rupNivel",)),
        ('"Ruptura: comprada desde "', ("rupEntHora", "rupEntrada")),
    ):
        llevan = [r.strip() for r in renglones if rotulo in r]
        assert len(llevan) == len(ys), rotulo
        for renglon, y in zip(llevan, ys):
            assert renglon.startswith(f"etiquetaRuptura(xEtq, {y}, "), rotulo
    for y in ("slR", "rupStopHora", "rupStopSube"):
        assert any(
            r.strip().startswith(f'nuevaEtiqueta(xEtq, {y}, "SL Ruptura "') for r in renglones
        ), y

    # La regla que lo permite, en un camino al azar de 20 días: mientras el mapa muestra la orden, ninguna
    # de las últimas 120 velas pasa de ella (la que la toca ya marca la compra), salvo las del viernes desde
    # las 16:00, que no compran.
    t, c = _camino(20, semilla=7)
    o = [c[0]] + c[:-1]
    h = [max(a, b) + 0.25 * abs(b - a) for a, b in zip(o, c)]
    lo = [min(a, b) - 0.25 * abs(b - a) for a, b in zip(o, c)]
    ordenes = _orden_que_ve_el_mapa(t, o, h, lo, c)
    assert len(ordenes) == len(t)
    espera = 0
    for i, nivel in enumerate(ordenes):
        if nivel is not None:
            espera += 1
            pasaron = [j for j in range(max(0, i - 119), i + 1) if h[j] > nivel]
            assert all(_viernes_tarde(t[j]) for j in pasaron), i
    assert espera > 5000  # hubo órdenes


def test_la_ruptura_tocada_en_la_hora_que_corre_se_marca_al_momento():
    """14:30 del 04-12: el mapa decía «Ruptura: compra si toca 3.777,98 · vale 3 velas de 1 h», y el tablero
    «orden en 3.777,98 · vale 3 h», con el precio en 3.783,88. La orden se había tocado a las 14:09 (una
    vela de 3.773,72 a 3.783,40, en Dukascopy), y el robot de MetaTrader compra en ese momento
    (VigilarOrdenRuptura, con el precio de compra); el script lo sabía al cierre de la hora. En 5 semanas de
    Dukascopy pasó en 8 horas, y el mapa lo dijo entre 2 y 55 minutos tarde; en ninguna se tocó el stop en
    la misma hora.

    Ahora, con el máximo de la hora que corre, la compra se marca desde la vela del toque, con la misma
    entrada y el mismo stop que la regla le da al cierre de la hora.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    p = RUP.Parametros()
    # El máximo y la apertura de la hora que corre, en las velas del gráfico.
    for r in (
        'horaRup = time("60")',
        "nuevaHoraRup = horaRup != horaRup[1]",
        "altoHoraRup := math.max(altoHoraRup, high)",
        "rupTocada = not na(rupNivel) and rupAtr > 0 and altoHoraRup >= rupNivel",
        "rupEntHora = rupTocada ? math.max(rupNivel, abreHoraRup) : na",
        f"rupStopHora = rupTocada ? rupEntHora - {p.atr_mult} * rupAtr : na",
        # El stop cuenta desde la vela siguiente al toque, o en la del toque si cerró debajo.
        "rupFueraHora := close <= rupStopHora",
        "rupFueraHora := low <= rupStopHora",
    ):
        assert r in mapa, r
    # La misma entrada que la regla le da al cierre de la hora.
    assert "precioEnt := math.max(nivel, open)" in mapa
    # El mapa: la compra va antes que la orden; si salió en el stop, va solo en el tablero.
    renglones = [r.strip() for r in mapa.splitlines()]
    i = renglones.index("if rupTocada")
    assert renglones[i + 2] == "if not rupFueraHora"
    assert renglones.index("else if not na(rupNivel) and rupAtr > 0") > i
    assert '" (tocó a las " + str.format_time(rupToque, "HH:mm", NY) + ")"' in mapa
    # El tablero dice lo mismo, y ya no en el azul de la orden pendiente.
    fila_rup = next(r for r in renglones if r.startswith("string rupTexto = "))
    assert fila_rup.startswith(
        'string rupTexto = rupTocada ? "compró " + numero(rupEntHora, 2) + " a las " + rupHoraToque + '
        '(rupFueraHora ? " y salió en el stop" : " · stop " + numero(rupStopHora, 2))'
    )
    i, _ = _fila_del_tablero(renglones, '"Ruptura (1 h)", ')
    assert renglones[i].endswith(
        '"Ruptura (1 h)", rupTexto, not na(rupNivel) and not rupTocada ? #38bdf8 : C_GRIS)'
    )

    # En un camino al azar de 20 días: si la orden de la hora anterior se toca en esta hora, al cierre la
    # regla la da por comprada, con la entrada que el mapa marcó desde el toque; si no, no hay compra nueva.
    t, c = _camino(20, semilla=7)
    o = [c[0]] + c[:-1]
    h = [max(a, b) + 0.25 * abs(b - a) for a, b in zip(o, c)]
    lo = [min(a, b) - 0.25 * abs(b - a) for a, b in zip(o, c)]
    hs = RUP.velas_de_una_hora(t, o, h, lo, c)
    al_cierre = _ruptura_al_cierre(hs)
    toques = a_mitad = 0
    for k in range(1, len(hs.t)):
        nivel = al_cierre[k - 1][0]
        if nivel is None:
            continue
        toque = next((i for i in range(hs.desde[k], hs.hasta[k]) if h[i] >= nivel), None)
        if toque is None or _viernes_tarde(hs.t[k]):
            assert al_cierre[k][1] != 0, k  # sin toque, o el viernes desde las 16:00: no compra
            continue
        toques += 1
        a_mitad += toque > hs.desde[k]
        # Comprada (o fuera en el stop en esa misma hora, si cerró debajo), con la entrada que marcó el mapa.
        assert al_cierre[k][1] == 0 or al_cierre[k][5][1] == "en el stop", k
        assert al_cierre[k][2] == max(nivel, o[hs.desde[k]]), k
    assert toques > 5 and a_mitad > 0


def test_la_compra_de_la_ruptura_sube_el_stop_y_sale_en_la_hora_que_corre():
    """15:22 del 04-12: el mapa decía «Ruptura: comprada desde 3.777,98» con «SL Ruptura 3.756,24», y el
    tablero «comprada desde 3.777,98 · stop 3.756,24». En la apertura de las 15:00 (3.784,55) el stop había
    subido a 3.783,74, como lo sube el robot (OroBot.mq5, VelaNuevaRuptura), y en ese mismo minuto el
    precio bajó a 3.783,56 (Dukascopy): la compra salió con +0,26 R. (Eso es con horas en punto, como las del
    robot. En TradingView las horas de Tickmill empiezan en el minuto 2: allí el stop subió a 3.784,96 y salió a
    las 15:03, con +0,32 R; captura de las 16:21.) El script lo sabía al cierre de la hora.
    En 5 semanas de Dukascopy las 8 compras salieron en la hora siguiente a la de la entrada, y el mapa lo
    dijo entre 55 y 60 minutos tarde (59 en promedio); en 6, el stop había subido unos 29 USD.

    Además, el rupturaH1() del mapa no tenía la regla del viernes de ruptura.py y del robot: la última vela
    del viernes (16:00 de Nueva York) no compra, y la compra que venía sale en su apertura.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    p = RUP.Parametros()
    assert p.cerrar_viernes and p.hora_viernes == 16 and p.velas_maximas == 5
    # rupturaH1(): la regla del viernes, antes que las 5 velas y el stop, como ruptura.py.
    renglones = [r.strip() for r in mapa.splitlines()]
    assert (
        f"bool viernes = dayofweek(time, NY) == dayofweek.friday and hour(time, NY) >= {p.hora_viernes}"
        in renglones
    )
    i = renglones.index("if viernes")
    assert renglones[i - 2 : i] == ["if enCurso >= 0", "enCurso += 1"]
    assert renglones[i + 1 : i + 5] == [
        "sale := true",
        "precioSal := open",
        'porQue := "el viernes"',
        f"else if enCurso >= {p.velas_maximas}",
    ]
    assert "if high >= nivel and not viernes" in renglones
    # La hora que corre: el mismo stop que sube y las mismas salidas que la regla le da al cierre de la hora.
    for r in (
        # El viernes se mira en la vela de 1 hora, como en rupturaH1(), y no en el minuto (banco, 04-12).
        f"rupViernes = dayofweek(horaRup, NY) == dayofweek.friday and hour(horaRup, NY) >= {p.hora_viernes}",
        "rupTocada = not na(rupNivel) and rupAtr > 0 and altoHoraRup >= rupNivel and not rupViernes",
        "rupSigueRegla = rupEnCurso >= 0 and not na(rupEntrada)",
        "rupSigue = rupSigueRegla and not rupYaSalio",
        f"rupStopSube = not rupSigue ? na : abreHoraRup > rupEntrada and abreHoraRup - {p.trailing_usd} > rupStop ? abreHoraRup - {p.trailing_usd} : rupStop",
        f"if rupViernes or rupEnCurso + 1 >= {p.velas_maximas} or abreHoraRup <= rupStopSube",
        "else if low <= rupStopSube",
        f"rupRHora = rupSalioHora and rupAtr > 0 ? (rupSalHora - rupEntrada) / ({p.atr_mult} * rupAtr) : na",
    ):
        assert r in renglones, r
    assert f"if open > precioEnt and open - {p.trailing_usd} > stopR" in renglones
    # El mapa dibuja el stop de la hora, no el de la hora anterior; si ya salió, no la dibuja.
    assert "else if rupSigue and not rupSalioHora" in renglones
    assert not any("numero(rupStop, 2)" in r or "nuevaLinea(rupStop," in r for r in renglones)
    # El tablero dice cómo salió y a qué hora, desde ese minuto; el viernes desde las 16:00, que no compra.
    fila_rup = next(r for r in renglones if r.startswith("string rupTexto = "))
    assert (
        ': rupSalioHora ? rupSalioTexto : rupSigue ? "comprada desde " + numero(rupEntrada, 2) + " · stop " + numero(rupStopSube, 2)'
        in fila_rup
    )
    assert (
        '"orden en " + numero(rupNivel, 2) + (rupViernes ? " · el viernes ya no compra" : " · vale "'
        in fila_rup
    )
    salio = next(r for r in renglones if r.startswith("string rupSalioTexto = "))
    assert (
        '(rupSalPor == "en el stop" ? "salió en el stop " + numero(rupSalHora, 2) + " a las " + '
        'str.format_time(rupSalT, "HH:mm", NY) : "salió " + rupSalPor + " a " + numero(rupSalHora, 2)) + '
        "enR(rupRHora)" in salio
    )

    # En un camino al azar de 60 días: lo que el mapa dice en la hora que corre es lo que la regla da al
    # cierre de esa hora. Si no sale, sigue comprada con ese stop; si sale, con ese precio y ese motivo.
    t, c = _camino(60, semilla=7)
    o = [c[0]] + c[:-1]
    h = [max(a, b) + 0.25 * abs(b - a) for a, b in zip(o, c)]
    lo = [min(a, b) - 0.25 * abs(b - a) for a, b in zip(o, c)]
    hs = RUP.velas_de_una_hora(t, o, h, lo, c)
    al_cierre = _ruptura_al_cierre(hs)
    horas = subio = a_mitad = 0
    motivos: dict[str, int] = {}
    for k in range(1, len(hs.t)):
        en_la_hora = _compra_en_la_hora(hs, al_cierre, k, lo)
        if en_la_hora is None:
            continue
        horas += 1
        sube, salida = en_la_hora
        subio += sube > al_cierre[k - 1][3]
        if salida is None:
            assert al_cierre[k][1] == al_cierre[k - 1][1] + 1 and al_cierre[k][3] == sube, k
            continue
        minuto, precio, motivo = salida
        assert al_cierre[k][1] == -1 and al_cierre[k][5] == (precio, motivo), k
        a_mitad += minuto > hs.desde[k]
        motivos[motivo] = motivos.get(motivo, 0) + 1
    assert (
        horas > 10 and subio > 5 and a_mitad > 5
    )  # 24 horas: el stop subió en 15, y 14 salieron a mitad
    assert motivos.get("en el stop", 0) > 5

    # La regla del viernes, en caminos que empiezan a las 84 y a las 87 horas: el viernes a las 16:00 hay
    # una compra abierta en el primero, y en el segundo una orden que el precio toca y no compra.
    viernes = {"sale": 0, "no compra": 0}
    for empieza in (84 * 3600, 87 * 3600):
        t, c = _camino(15, semilla=3, empieza=empieza)
        o = [c[0]] + c[:-1]
        h = [max(a, b) + 0.25 * abs(b - a) for a, b in zip(o, c)]
        lo = [min(a, b) - 0.25 * abs(b - a) for a, b in zip(o, c)]
        hs = RUP.velas_de_una_hora(t, o, h, lo, c)
        al_cierre = _ruptura_al_cierre(hs)
        for k in range(1, len(hs.t)):
            if not _viernes_tarde(hs.t[k]):
                continue
            en_la_hora = _compra_en_la_hora(hs, al_cierre, k, lo)
            if en_la_hora is not None:
                assert en_la_hora[1] == (hs.desde[k], hs.o[k], "el viernes"), k
                assert al_cierre[k][5] == (hs.o[k], "el viernes"), k
                viernes["sale"] += 1
            nivel = al_cierre[k - 1][0]
            if nivel is not None and hs.h[k] >= nivel:
                assert al_cierre[k][1] != 0, k
                viernes["no compra"] += 1
    assert viernes["sale"] > 0 and viernes["no compra"] > 0, viernes


def test_tres_etiquetas_en_el_mismo_precio_quedan_separadas_y_las_lejanas_no_se_mueven():
    puestas: list[float] = []
    ys = [_y_libre(puestas, 100.0, 2.0) for _ in range(3)]
    assert ys[0] == 100.0
    assert sorted(ys) == pytest.approx([98.0, 100.0, 102.0], abs=0.51)
    assert min(abs(a - b) for i, a in enumerate(ys) for b in ys[i + 1 :]) >= 2.0 - 1e-9
    assert _y_libre(puestas, 100.0, 2.0) is None  # la cuarta ya no cabe a un renglón
    assert _y_libre(puestas, 150.0, 2.0) == 150.0  # lejos de todas: en su precio
    # En la columna, la cuarta va con la de su mismo precio, y ninguna se corre más de un renglón.
    columna = _columna([(f"E{n}", 100.0) for n in range(4)], 2.0)
    assert [(donde, t) for donde, t, _ in columna] == [
        (100.0, "E0 · E3"),
        (102.0, "E1"),
        (98.0, "E2"),
    ]


def _numero(x: float) -> str:
    """El número como lo escribe el script: 3786.85 → «3.786,85»."""
    return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def test_con_el_tablero_a_la_vista_las_etiquetas_de_la_columna_van_cortas():
    """16:21 del 04-12: de «Compra posible > 3.786,85 · 0,35 lote · frenada ahora» (53 caracteres) se leía
    hasta «frenad», y el resto quedaba detrás del tablero «Ahora». Entre la etiqueta y el tablero cabían unos 46
    caracteres.

    Con el tablero a la vista, las etiquetas de la columna dicen qué son, su precio y si la señal está frenada.
    El lote, la EMA, las velas que le quedan a la orden de la Ruptura y la hora del toque van en sus renglones
    del tablero, y el lote, también al pasar el mouse por la etiqueta. Con el tablero apagado van completas, y la
    de la Ruptura encima de su línea (a la izquierda de la última vela, donde no hay tablero) también.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = [r.strip() for r in mapa.splitlines()]
    # La entrada posible: corta con el tablero, completa sin él.
    assert (
        'string titulo = (ladoPlan == 1 ? "Compra posible > " : "Venta posible < ") + numero(ent, 2)'
        in renglones
    )
    assert (
        'string textoPlan = verAhora ? titulo + (fr == "" ? "" : " · frenada") : titulo + (emaPide ? " (EMA)" : "") + " · " + numero(onzas / onzasPorLote, 2) + " lote" + (fr == "" ? "" : " · frenada ahora")'
        in renglones
    )
    assert "nuevaEtiqueta(xEtq, ent, textoPlan, cPlan, tip)" in renglones
    assert '" ATR): " + numero(onzas / onzasPorLote, 2) + " lote, arriesga "' in mapa
    _fila_del_tablero(renglones, '"Lote al "')  # el lote, en el tablero
    # La contraria, sin «(EMA)» con el tablero: el renglón «Próxima señal» dice «(la EMA; a …)».
    assert '(emaPide and not verAhora ? " (EMA)" : "")' in mapa
    assert '(emaPide ? " (la EMA; a " : " (a ")' in mapa
    # La Ruptura en la columna lleva su texto corto; encima de la línea, el completo.
    cortos = {
        '"Ruptura: comprada desde " + numero(rupEntHora, 2), color.new(': "Ruptura: comprada desde 3.777,98",
        '"Ruptura: orden en " + numero(rupNivel, 2) + " · hoy no compra" : "Ruptura: compra si toca " + numero(rupNivel, 2), color.new(': "Ruptura: orden en 3.777,98 · hoy no compra",
        'etiquetaRuptura(xEtq, rupEntrada, "Ruptura: comprada desde " + numero(rupEntrada, 2), "", ': "Ruptura: comprada desde 3.777,98",
    }
    for pedazo in cortos:
        assert pedazo in mapa, pedazo
    renglon = next(r for r in renglones if r.startswith("etiquetaRuptura(xEtq, rupNivel, "))
    assert '"Ruptura: compra si toca " + numero(rupNivel, 2) + " · vale "' in renglon  # el completo

    # Con los precios de la captura, la más larga de las cortas cabe en esos 46 caracteres; la que se cortó no.
    ejemplos = [
        f"Compra posible > {_numero(3786.85)} · frenada",
        f"Venta posible < {_numero(3786.85)} · frenada",
        f"Contraria: compra > {_numero(3786.85)} · frenada",
        f"Ruptura: compra si toca {_numero(3777.98)}",
        f"SL Ruptura {_numero(3756.24)}",
        f"TP1 {_numero(3756.55)} · SL Ruptura {_numero(3756.24)}",  # dos juntas (captura de las 14:30)
        *cortos.values(),
    ]
    assert max(len(t) for t in ejemplos) <= 46, ejemplos
    assert len(f"Compra posible > {_numero(3786.85)} · 0,35 lote · frenada ahora") == 53


def _puntos_del_cono(t0: int, ultima: int | None) -> list[int]:
    """Los minutos que dibuja el cono del script: uno cada 5 minutos y uno en la última vela de la sesión,
    sin pasar de ella (en segundos; el script cuenta en milisegundos)."""
    puntos = []
    for h in range(1, 61):
        t = t0 + h * 60
        if ultima is not None and t > ultima:
            break
        if h % 5 == 0 or (ultima is not None and t + 60 > ultima):
            puntos.append(t)
    return puntos


def test_el_cono_no_pasa_del_cierre_de_la_sesion():
    """16:21 del 04-12: a la derecha, el cono bajaba en rayas verticales. La sesión de Tickmill cierra a las
    16:57 de Nueva York (su última vela es la de las 16:56) y abre a las 18:02. Un punto que cae en ese hueco,
    TradingView lo pone en la primera vela de la sesión siguiente: los 6 puntos de las 16:57 a las 17:22
    quedaron en la vela de las 18:02 del domingo, uno encima del otro. Pasa todos los días en la última hora,
    con el cierre de las 16:57.

    Ahora el cono llega hasta la última vela de la sesión, y su punta dice «Al cierre».
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    renglones = [r.strip() for r in mapa.splitlines()]
    for r in (
        'finSesion = time_close("D")',
        "int ultimaVela = na(finSesion) ? na : finSesion - timeframe.in_seconds() * 1000",
        "if not na(ultimaVela) and t > ultimaVela",
        "if h % 5 == 0 or (not na(ultimaVela) and t + 60000 > ultimaVela)",
    ):
        assert r in renglones, r
    # En la última vela de la sesión (y con el mercado cerrado) no hay cono: no queda ningún minuto.
    assert "(na(ultimaVela) or t0 + 60000 <= ultimaVela)" in mapa
    # La punta va en el último punto dibujado, no una hora a la derecha a ciegas.
    assert '(hFin >= 60 ? "En 1 h, 95 %: ±" : "Al cierre, 95 %: ±")' in mapa
    assert "t60" not in mapa and "label.new(tFin, " in mapa

    minuto = 60
    ultima = (16 * 60 + 56) * minuto  # la vela de las 16:56
    # La captura: la vela de las 16:21 cierra a las 16:22, y el cono llega a la de las 16:56.
    puntos = _puntos_del_cono((16 * 60 + 22) * minuto, ultima)
    assert [p // minuto - 16 * 60 for p in puntos] == [27, 32, 37, 42, 47, 52, 56]
    # Lejos del cierre, o sin dato de la sesión, los 12 puntos de siempre: cada 5 minutos, hasta la hora.
    t0 = 10 * 60 * minuto
    cada_5 = [t0 + h * minuto for h in range(5, 61, 5)]
    assert _puntos_del_cono(t0, ultima) == cada_5 and _puntos_del_cono(t0, None) == cada_5


def test_el_tablero_dice_que_las_horas_de_tradingview_no_son_las_del_robot():
    """16:21 del 04-12: el tablero decía «salió en el stop a 3.784,96 (+0,32 R)», y a las 15:22 se había dicho
    que diría 3.783,74 (+0,26 R). En Tickmill la sesión de TradingView abre a las 18:02 de Nueva York, y sus
    velas de 1 hora van del minuto 2 al minuto 2: la hora de las 15:02 abrió en 3.785,60 (Dukascopy), el stop
    subió a 3.784,80 (3.784,96 en TradingView) y se tocó a las 15:03. El robot de MetaTrader usa horas en
    punto: la de las 15:00 abrió en 3.784,51, y el stop de 3.783,71 se tocó en ese mismo minuto.

    En 5 semanas de Dukascopy (del 25-10 al 04-12), con las horas de TradingView la Ruptura tuvo 10 compras y
    con horas en punto, 8. Las 8 están en las dos, con la misma entrada, y todas salieron a otro precio (el ATR,
    y con él el stop, también cambia un poco); 6, con otro resultado en R. Con las velas de 1 hora de
    TradingView el script no puede usar horas en punto: lo dice al pasar el mouse por el renglón «Ruptura
    (1 h)», y vale lo que haga el robot.
    """
    texto = _pine()
    antes, mapa = texto.split("7 · EL MAPA", 1)
    # Las dos partes de la regla usan las mismas horas de TradingView.
    assert 'request.security(syminfo.tickerid, "60", rupturaH1()' in mapa
    assert 'horaRup = time("60")' in mapa
    renglones = mapa.splitlines()
    i, n = _fila_del_tablero(renglones, '"Ruptura (1 h)", ')
    ayuda = next(r for r in renglones[i:] if f"table.cell_set_tooltip(ahora, 1, {n}, " in r)
    for pedazo in ("minuto 2", "18:02", "en punto", "Lo que vale es lo que haga el robot"):
        assert pedazo in ayuda, pedazo
