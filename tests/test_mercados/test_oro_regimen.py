"""El régimen del oro (expansión, normalización o transición): la cuenta, los cortes y lo que vino después."""

from __future__ import annotations

import random
import statistics
from datetime import date, timedelta

import pytest

from mercados.dominio import Vela
from mercados.oro import analisis, factores, ia, informe, regimen
from mercados.oro.fuentes import cargar

from .conftest import AHORA, velas_al_azar

N = regimen.VENTANA


def _con_cierres(cierres: list[float], desde: date = date(2010, 1, 4)) -> list[Vela]:
    """Velas con esos cierres; la apertura es el cierre anterior (sin huecos)."""
    velas, previo = [], cierres[0]
    for k, c in enumerate(cierres):
        apertura = previo
        velas.append(
            Vela(desde + timedelta(days=k), apertura, max(apertura, c) + 1, min(apertura, c) - 1, c)
        )
        previo = c
    return velas


def _seguir(velas: list[Vela], pasos: list[float]) -> list[Vela]:
    """Agrega sesiones que se mueven esos dólares, una por paso."""
    cierres = [v.cierre for v in velas]
    for p in pasos:
        cierres.append(cierres[-1] + p)
    return _con_cierres(cierres, velas[0].fecha)


# ------------------------------------------------------------- la cuenta
def test_la_eficiencia_se_saca_con_lapiz():
    # Neto |104 − 100| = 4; recorrido 2 + 1 + 3 = 6.
    efs = regimen.eficiencias([100.0, 102.0, 101.0, 104.0], n=3)
    assert efs[:3] == [None, None, None]
    assert efs[3] == pytest.approx(4 / 6)


def test_subir_todos_los_dias_es_100_y_volver_al_mismo_precio_es_0():
    sube = regimen.eficiencias([100.0 + k for k in range(N + 1)])
    assert sube[-1] == 1.0
    va_y_viene = regimen.eficiencias([100.0 + (k % 2) * 5 for k in range(N + 2)])
    assert va_y_viene[-1] == pytest.approx(5 / (5 * N))  # 21 pasos de 5, solo uno de avance
    vuelve = regimen.eficiencias([100.0, 103.0, 101.0, 100.0], n=3)
    assert vuelve[-1] == 0.0


def test_si_el_precio_no_se_movio_no_hay_eficiencia():
    assert regimen.eficiencias([100.0] * (N + 5))[-1] is None


def test_los_cortes_son_los_tercios_y_el_borde_va_al_regimen_de_arriba():
    assert regimen.clasificar(0.10, 0.13, 0.29) == "normalización"
    assert regimen.clasificar(0.13, 0.13, 0.29) == "transición"
    assert regimen.clasificar(0.20, 0.13, 0.29) == "transición"
    assert regimen.clasificar(0.29, 0.13, 0.29) == "expansión"


# ------------------------------------------------------- el régimen de hoy
def test_sin_historia_suficiente_dice_cuanta_falta():
    r = regimen.de_hoy(velas_al_azar(300))
    assert r["regimen"] is None
    falta = regimen.HISTORIA_MINIMA + N + 1
    assert f"hacen falta {falta} sesiones y hay 300" in r["motivo"]
    assert regimen.de_hoy([])["regimen"] is None  # vacío: tampoco revienta


def test_un_mes_sin_moverse_no_tiene_regimen():
    velas = _seguir(velas_al_azar(900), [0.0] * N)
    r = regimen.de_hoy(velas)
    assert r["regimen"] is None and "no se movió" in r["motivo"]


def test_un_mes_que_sube_todos_los_dias_es_expansion_y_las_cifras_cuadran():
    base = velas_al_azar(1200)
    velas = _seguir(base, [5.0] * N)
    r = regimen.de_hoy(velas)
    assert r["regimen"] == "expansión"
    assert r["eficiencia"] == 100.0 and r["percentil"] == 100.0
    assert r["recorrido_usd"] == pytest.approx(5.0 * N)
    assert r["avance_usd"] == pytest.approx(5.0 * N)
    # El avance es el mismo «cambio en el mes» que muestra el informe.
    assert r["avance_pct"] == factores.cambio_del_oro(velas)["mes"]
    assert r["lleva"] >= 1 and r["desde"] == velas[N].fecha.isoformat()
    assert "desplazamiento se mantiene" in r["del_curso"]
    assert r["fichas"] == ["M05"]


def test_un_mes_que_va_y_viene_es_normalizacion_y_se_cuenta_la_racha():
    base = _seguir(velas_al_azar(1200), [5.0] * N)  # termina en expansión
    velas = _seguir(base, [6.0, -6.0] * N)  # 42 sesiones que van y vienen
    r = regimen.de_hoy(velas)
    # 21 pasos de 6 USD que se anulan de a dos: queda uno solo de avance, 6 de 126.
    assert r["regimen"] == "normalización" and r["eficiencia"] == round(100 * 6 / 126, 1)
    assert r["lleva"] >= N and r["antes"] in ("transición", "expansión")
    assert r["desde_fecha"] == velas[len(velas) - r["lleva"]].fecha.isoformat()


def test_la_racha_y_la_transicion_se_explican_con_palabras():
    r = {"regimen": "transición", "lleva": 1, "desde_fecha": "2026-11-20", "antes": "expansión"}
    assert informe.frase_racha(r) == (
        "Lleva 1 sesión en transición (desde el 20-11-2026); antes estaba en expansión: "
        "se sigue moviendo, pero con menos avance neto."
    )
    r["antes"] = "normalización"
    assert informe.frase_racha(r).endswith("el avance neto está creciendo.")


# ----------------------------------------------------- lo que vino después
def _a_mano(velas: list[Vela]) -> tuple[list[float], list[float], list[float], list[float]]:
    """La misma pregunta de `despues`, con lápiz y sin el código del bot."""
    c = [v.cierre for v in velas]
    i = len(c) - 1

    def ef(t: int) -> float:
        camino = sum(abs(c[k] - c[k - 1]) for k in range(t - N + 1, t + 1))
        return abs(c[t] - c[t - N]) / camino

    historia = [ef(t) for t in range(N, i)]
    bajo, alto = statistics.quantiles(historia, n=3)

    def reg(t: int) -> str:
        return regimen.clasificar(ef(t), bajo, alto)

    hoy = reg(i)
    sigue_hoy, sigue_todos, ef_hoy, ef_todos = [], [], [], []
    for k in range(N, i - N + 1):
        signo = 1 if c[k] > c[k - N] else -1
        a_favor = signo * (c[k + N] / velas[k + 1].apertura - 1) * 100
        siguiente = 100 * ef(k + N)
        sigue_todos.append(a_favor)
        ef_todos.append(siguiente)
        if reg(k) == hoy:
            sigue_hoy.append(a_favor)
            ef_hoy.append(siguiente)
    return sigue_hoy, sigue_todos, ef_hoy, ef_todos


def test_lo_que_vino_despues_coincide_con_la_cuenta_a_mano():
    velas = velas_al_azar(800, semilla=5)
    r = regimen.de_hoy(velas)
    sigue_hoy, sigue_todos, ef_hoy, ef_todos = _a_mano(velas)
    s, e = r["despues"]["sigue"], r["despues"]["eficiencia"]
    assert s["casos"] == len(sigue_hoy) and e["casos"] == len(ef_hoy)
    assert s["media"] == round(statistics.fmean(sigue_hoy), 2)
    assert s["base_media"] == round(statistics.fmean(sigue_todos), 2)
    assert s["sigue_pct"] == round(100 * sum(x > 0 for x in sigue_hoy) / len(sigue_hoy), 1)
    assert e["media"] == round(statistics.fmean(ef_hoy), 2)
    assert e["base_media"] == round(statistics.fmean(ef_todos), 2)
    # El día de hoy no entra: su mes siguiente todavía no existe.
    assert s["casos"] <= len(velas) - 2 * N


@pytest.mark.parametrize("semilla", [1, 2, 3, 4])
def test_en_un_paseo_al_azar_no_se_inventa_que_el_regimen_anticipe_algo(semilla):
    """La auditoría: si los precios son puro azar, el régimen no puede anticipar nada."""
    velas = velas_al_azar(6000, semilla=semilla)
    r = regimen.de_hoy(velas)
    for medida in ("sigue", "eficiencia"):
        assert r["despues"][medida]["veredicto"] in (
            "NO SE DISTINGUE DE LO NORMAL",
            "MUESTRA INSUFICIENTE",
        ), (semilla, medida, r["despues"][medida])


def _tramos(tramos: int, largo: int = 120, semilla: int = 9) -> list[Vela]:
    """Meses de tendencia limpia que duran, alternados con meses de ida y vuelta."""
    rnd = random.Random(semilla)
    cierres = [1000.0]
    for t in range(tramos):
        tendencia = t % 2 == 0
        sentido = rnd.choice((1, -1))
        for _ in range(largo):
            # Con ruido del mismo tamaño que la tendencia, hay días en contra: la
            # eficiencia de un mes de tendencia queda cerca de 0,85 y no en 1.
            paso = sentido * 0.004 + rnd.gauss(0, 0.004) if tendencia else rnd.gauss(0, 0.008)
            cierres.append(cierres[-1] * (1 + paso))
    # Termina en medio de una tendencia: hoy es expansión.
    for _ in range(40):
        cierres.append(cierres[-1] * (1.004 + rnd.gauss(0, 0.004)))
    return _con_cierres(cierres)


def test_si_el_regimen_dura_la_medicion_lo_encuentra():
    """El control del otro lado: cuando la expansión sí continúa, el bot tiene que verlo."""
    r = regimen.de_hoy(_tramos(80))
    assert r["regimen"] == "expansión"
    s, e = r["despues"]["sigue"], r["despues"]["eficiencia"]
    assert s["episodios"] >= regimen.CASOS_MINIMOS
    assert s["veredicto"] == "MAYOR QUE LO NORMAL", s
    assert e["veredicto"] == "MAYOR QUE LO NORMAL", e
    assert e["mismo_pct"] > e["base_mismo_pct"]
    assert "siguió en la misma dirección más" in r["conclusion"]


def test_con_pocos_episodios_no_concluye():
    r = regimen.de_hoy(velas_al_azar(700))
    assert r["despues"]["sigue"]["episodios"] < regimen.CASOS_MINIMOS
    assert r["despues"]["sigue"]["veredicto"] == "MUESTRA INSUFICIENTE"
    assert r["conclusion"].startswith("Hay muy pocos episodios")


def test_la_conclusion_sale_de_los_veredictos_no_de_una_frase_fija():
    nada = {"veredicto": "NO SE DISTINGUE DE LO NORMAL"}
    assert "no anticipó ni la dirección ni la eficiencia" in regimen.conclusion(
        "expansión", {"sigue": nada, "eficiencia": nada}
    )
    menos = {"veredicto": "MENOR QUE LO NORMAL"}
    texto = regimen.conclusion("normalización", {"sigue": menos, "eficiencia": nada})
    assert texto == (
        "En la historia, después de la normalización, el oro siguió en la misma dirección menos "
        "que un día cualquiera."
    )
    assert "No hay historia" in regimen.conclusion("expansión", {"sigue": None})


# ----------------------------------------------- en el informe y para la IA
def test_el_regimen_llega_a_la_consola_a_la_ia_y_a_la_lectura_por_reglas(oro_cache):
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    r = foto["regimen"]
    assert r["regimen"] in ("expansión", "normalización", "transición")
    consola = informe.texto(foto)
    assert "RÉGIMEN DEL ORO" in consola and r["regimen"].upper() in consola
    para_ia = informe.datos_para_ia(foto)
    assert "Régimen del oro según la regla del curso" in para_ia and "(ficha M05)" in para_ia
    assert informe.numero(r["eficiencia"], 1) in para_ia and r["conclusion"] in para_ia
    assert "Régimen. Con la regla del curso" in informe.lectura_por_reglas(foto)
    # La ficha completa no va con la lectura: no cabe en el cupo gratis de Groq.
    assert "M05" not in informe.fichas_de_la_foto(foto)


def test_lo_del_regimen_para_la_ia_cabe_en_el_cupo_de_groq(oro_cache):
    """El 23-11-2026 la lectura ya usaba 6.210 de los 8.000 tokens por minuto (más 1.400
    reservados para la respuesta). Con el régimen completo se pasaba: va en una línea corta."""
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    lineas = informe.lineas_de_regimen(foto["regimen"])
    assert len(lineas) == 1 and len(lineas[0]) < 520, len(lineas[0])
    sin_regimen = informe.datos_para_ia(dict(foto, regimen=None))
    assert len(informe.datos_para_ia(foto)) - len(sin_regimen) < 560


def test_la_guardia_deja_pasar_las_cifras_del_regimen(oro_cache):
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    r = foto["regimen"]
    frase = (
        f"El último mes fue de {r['regimen']}: el {informe.numero(r['eficiencia'], 1)} % de lo que "
        f"recorrió fue avance neto, con cortes de {informe.numero(r['corte_bajo'], 1)} % y "
        f"{informe.numero(r['corte_alto'], 1)} %."
    )
    guardia = ia.vigilar(frase, informe.datos_para_ia(foto))
    assert guardia.quitadas == [] and guardia.texto.strip() == frase


def test_sin_regimen_la_consola_dice_por_que():
    s = informe.texto_regimen(regimen.sin_regimen("No hay historia suficiente para medirlo."))
    assert "RÉGIMEN DEL ORO" in s[1] and "No hay historia suficiente" in "\n".join(s)
    assert informe.lineas_de_regimen(None) == []
