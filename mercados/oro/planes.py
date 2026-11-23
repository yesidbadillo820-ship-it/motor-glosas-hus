"""Las posibles entradas del día: lo que dirían las reglas de las guías, y cuánto han funcionado.

Lo pidió el auditor al ver su segundo informe (20-11-2026): «sin informes de
posibles entradas ni nada». Aquí se aplican al día de hoy las mismas reglas que
el bot mide en la historia (``estrategias.py``), y al lado de cada una va cuánto
ha funcionado esa regla, comprando o vendiendo.

Tres cuidados, cada uno con su porqué:

1. **Las condiciones son exactamente las de la medición**: los mismos
   indicadores y los mismos umbrales. Una prueba recorre la historia y
   comprueba que, día por día, «se da hoy» coincide con la señal medida. Si
   aquí la regla fuera otra, el resultado histórico que se muestra al lado no
   sería el de esta regla.
2. **Si la regla no se da, se dice qué le falta, con el nivel exacto**, en vez
   de inventar una entrada.
3. **Nada de esto es una orden.** Los niveles son los que pone la regla de la
   guía, no una recomendación del bot. Medidas con costos, ninguna de estas
   reglas le ganó a entrar un día cualquiera (ficha A13). La decisión es de
   una persona (G-47).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from ..dominio import Vela
from ..medicion import CASOS_MINIMOS, z_para
from . import estrategias as e
from .informe import fecha, numero

LADOS = {1: "compra", -1: "venta"}

#: Las reglas de las guías que se aplican al día, con la clave de su medición.
REGLAS = (
    (
        "retroceso",
        "Retroceso a la media en tendencia",
        "LiteFinance (ES.docx)",
        ("E01",),
        ("retroceso",),
    ),
    (
        "ruptura",
        "Ruptura del techo o del piso de 20 sesiones",
        "LiteFinance (ES.docx)",
        ("E02",),
        ("ruptura_2r", "ruptura_3r"),
    ),
    (
        "rsi_macd",
        "Sobreventa o sobrecompra con cruce del MACD",
        "FBS, pág. 4",
        ("E04",),
        ("rsi_macd",),
    ),
)

#: Lo que se dice siempre, arriba de las posibles entradas.
AVISO = (
    "Lo que dirían las reglas de las guías con los precios de hoy, y cuánto han funcionado "
    "en la historia del oro. No son recomendaciones"
)


def veredicto(medicion: dict | None) -> str | None:
    """Lo que dio la medición de estas reglas en la historia, en una frase (no una escrita a mano)."""
    if not medicion:
        return None
    claves = {m for regla in REGLAS for m in regla[4]}
    medidas = [s for s in medicion.get("senales", []) if s.get("clave") in claves]
    mejores = [s["nombre"] for s in medidas if str(s.get("veredicto", "")).startswith("MEJOR")]
    desde = fecha(medicion.get("desde_senales"))
    if mejores:
        return (
            f"Medidas con costos desde el {desde}, le ganó a entrar un día cualquiera solo "
            f"{'; '.join(mejores)}."
        )
    return (
        f"Medidas con costos desde el {desde}, ninguna de estas reglas le ganó a entrar un día "
        "cualquiera."
    )


def aviso(medicion: dict | None) -> str:
    """El aviso de arriba de las posibles entradas."""
    v = veredicto(medicion)
    return f"{AVISO}." + (f" {v}" if v else "") + " La decisión es suya."


def _c(texto: str, cumple: bool, valor: str, falta: str) -> dict:
    return {"texto": texto, "cumple": bool(cumple), "valor": valor, "falta": falta}


def condiciones(
    velas: Sequence[Vela], x: e.Indicadores, i: int, clave: str, lado: int
) -> list[dict]:
    """La lista de chequeo de una regla en el día `i`, con los mismos umbrales que la medición.

    Vacía si en ese día todavía no hay indicadores (las primeras 190 sesiones).
    """
    v = velas[i]
    e20, e50, e190, r = x.ema20[i], x.ema50[i], x.ema190[i], x.rsi14[i]
    if clave == "retroceso":
        if None in (e20, e50, e190):
            return []
        medias = f"20: {numero(e20)} · 50: {numero(e50)} · 190: {numero(e190)}"
        if lado > 0:
            return [
                _c(
                    "Medias ordenadas al alza (20 > 50 > 190)",
                    e20 > e50 > e190,
                    medias,
                    "que las medias se ordenen al alza",
                ),  # type: ignore[operator]
                _c(
                    "Cierre por encima de la media de 190",
                    v.cierre > e190,
                    f"cierre {numero(v.cierre)}",
                    f"que el precio cierre por encima de {numero(e190)}",
                ),  # type: ignore[operator]
                _c(
                    "El mínimo del día toca la media de 20",
                    v.minimo <= e20,
                    f"mínimo {numero(v.minimo)}",
                    f"que el precio baje a tocar la media de 20 ({numero(e20)})",
                ),  # type: ignore[operator]
                _c(
                    "Cierra por encima de la media de 20",
                    v.cierre > e20,
                    f"cierre {numero(v.cierre)}",
                    f"que cierre por encima de {numero(e20)}",
                ),  # type: ignore[operator]
            ]
        return [
            _c(
                "Medias ordenadas a la baja (20 < 50 < 190)",
                e20 < e50 < e190,
                medias,
                "que las medias se ordenen a la baja",
            ),  # type: ignore[operator]
            _c(
                "Cierre por debajo de la media de 190",
                v.cierre < e190,
                f"cierre {numero(v.cierre)}",
                f"que el precio cierre por debajo de {numero(e190)}",
            ),  # type: ignore[operator]
            _c(
                "El máximo del día toca la media de 20",
                v.maximo >= e20,
                f"máximo {numero(v.maximo)}",
                f"que el precio suba a tocar la media de 20 ({numero(e20)})",
            ),  # type: ignore[operator]
            _c(
                "Cierra por debajo de la media de 20",
                v.cierre < e20,
                f"cierre {numero(v.cierre)}",
                f"que cierre por debajo de {numero(e20)}",
            ),  # type: ignore[operator]
        ]
    if clave == "ruptura":
        techo, piso = x.techo20[i], x.piso20[i]
        if None in (techo, piso, e190, r):
            return []
        if lado > 0:
            bajo, alto = e.RSI_RUPTURA_COMPRA
            return [
                _c(
                    "Cierre por encima del techo de las 20 sesiones anteriores",
                    v.cierre > techo,
                    f"cierre {numero(v.cierre)}; techo {numero(techo)}",
                    f"que cierre por encima de {numero(techo)}",
                ),  # type: ignore[operator]
                _c(
                    "Cierre por encima de la media de 190",
                    v.cierre > e190,
                    f"media 190: {numero(e190)}",
                    f"que el precio cierre por encima de {numero(e190)}",
                ),  # type: ignore[operator]
                _c(
                    f"RSI entre {bajo:.0f} y {alto:.0f}",
                    bajo < r < alto,
                    f"RSI {numero(r, 1)}",
                    f"que el RSI esté entre {bajo:.0f} y {alto:.0f}",
                ),  # type: ignore[operator]
            ]
        bajo, alto = e.RSI_RUPTURA_VENTA
        return [
            _c(
                "Cierre por debajo del piso de las 20 sesiones anteriores",
                v.cierre < piso,
                f"cierre {numero(v.cierre)}; piso {numero(piso)}",
                f"que cierre por debajo de {numero(piso)}",
            ),  # type: ignore[operator]
            _c(
                "Cierre por debajo de la media de 190",
                v.cierre < e190,
                f"media 190: {numero(e190)}",
                f"que el precio cierre por debajo de {numero(e190)}",
            ),  # type: ignore[operator]
            _c(
                f"RSI entre {bajo:.0f} y {alto:.0f} (la guía no vende en sobreventa)",
                bajo < r < alto,
                f"RSI {numero(r, 1)}",
                f"que el RSI esté entre {bajo:.0f} y {alto:.0f}",
            ),  # type: ignore[operator]
        ]
    if clave == "rsi_macd":
        if i < 3:
            return []
        recientes = [x.rsi14[k] for k in range(i - 2, i + 1)]
        linea, senal = x.macd[i], x.macd_senal[i]
        if any(k is None for k in recientes) or None in (linea, senal):
            return []
        cruce = e.cruce_macd(x, i)
        macd = f"MACD {numero(linea)}; señal {numero(senal)}"
        if lado > 0:
            minimo = min(recientes)  # type: ignore[type-var]
            return [
                _c(
                    f"RSI bajo {e.RSI_SOBREVENTA:.0f} en alguna de las 3 últimas sesiones",
                    minimo < e.RSI_SOBREVENTA,
                    f"el más bajo: {numero(minimo, 1)}",
                    f"que el RSI baje de {e.RSI_SOBREVENTA:.0f}",
                ),
                _c(
                    "El MACD cruzó hoy hacia arriba su señal",
                    cruce > 0,
                    macd,
                    f"que el MACD ({numero(linea)}) cruce por encima de su señal ({numero(senal)})",
                ),
            ]
        maximo = max(recientes)  # type: ignore[type-var]
        return [
            _c(
                f"RSI sobre {e.RSI_SOBRECOMPRA:.0f} en alguna de las 3 últimas sesiones",
                maximo > e.RSI_SOBRECOMPRA,
                f"el más alto: {numero(maximo, 1)}",
                f"que el RSI suba de {e.RSI_SOBRECOMPRA:.0f}",
            ),
            _c(
                "El MACD cruzó hoy hacia abajo su señal",
                cruce < 0,
                macd,
                f"que el MACD ({numero(linea)}) cruce por debajo de su señal ({numero(senal)})",
            ),
        ]
    raise ValueError(f"regla desconocida: {clave}")


def _lado(velas: Sequence[Vela], x: e.Indicadores, i: int, clave: str) -> tuple[int | None, str]:
    """El lado que se muestra: el que se da hoy o, si ninguno, al que apunta el mercado."""
    for lado in (1, -1):  # compra primero, igual que la medición
        lista = condiciones(velas, x, i, clave, lado)
        if lista and all(c["cumple"] for c in lista):
            return lado, "la regla se cumple hoy"
    e20, e50, e190 = x.ema20[i], x.ema50[i], x.ema190[i]
    if clave == "retroceso":
        if None in (e20, e50, e190):
            return None, "todavía no hay datos para las medias"
        if e20 > e50 > e190:  # type: ignore[operator]
            return 1, "la tendencia es alcista: la regla solo busca compras"
        if e20 < e50 < e190:  # type: ignore[operator]
            return -1, "la tendencia es bajista: la regla solo busca ventas"
        return None, "las medias no están ordenadas: la regla no busca entradas"
    if clave == "ruptura":
        if e190 is None:
            return None, "todavía no hay datos para la media de 190"
        if velas[i].cierre > e190:
            return 1, "el precio está sobre la media de 190: la regla busca compras"
        return -1, "el precio está bajo la media de 190: la regla busca ventas"
    recientes = [x.rsi14[k] for k in range(max(0, i - 2), i + 1)]
    if any(k is None for k in recientes):
        return None, "todavía no hay datos para el RSI"
    if min(recientes) < e.RSI_SOBREVENTA:  # type: ignore[type-var]
        return 1, "el RSI está en sobreventa: la regla busca compras"
    if max(recientes) > e.RSI_SOBRECOMPRA:  # type: ignore[type-var]
        return -1, "el RSI está en sobrecompra: la regla busca ventas"
    return None, "el RSI no está ni en sobreventa ni en sobrecompra: la regla no busca entradas"


def _niveles(
    velas: Sequence[Vela], x: e.Indicadores, i: int, clave: str, lado: int, se_da: bool
) -> dict | None:
    """Entrada, stop y objetivos con las reglas de la guía. Referencia: el cierre de hoy.

    En el retroceso y la ruptura el stop va bajo (o sobre) la vela del día de la
    señal: si la regla no se da hoy, esa vela todavía no existe y no hay niveles
    que dar. En la de RSI y MACD el stop va a 1,5 ATR, así que la distancia sí se
    puede dar por adelantado.
    """
    atr = x.atr14[i]
    if atr is None:
        return None
    v = velas[i]
    entrada = v.cierre
    if clave in ("retroceso", "ruptura"):
        if not se_da:
            return None
        stop = v.minimo - 0.1 * atr if lado > 0 else v.maximo + 0.1 * atr
    else:
        stop = entrada - lado * 1.5 * atr
    riesgo = abs(entrada - stop)
    veces = (2.0, 3.0) if clave == "ruptura" else (2.0,)
    return {
        "entrada": round(entrada, 2),
        "stop": round(stop, 2),
        "objetivos": [{"veces": k, "precio": round(entrada + lado * k * riesgo, 2)} for k in veces],
        "riesgo_onza": round(riesgo, 2),
        "riesgo_lote_minimo": round(riesgo, 2),  # 0,01 lote = 1 onza
        "capital_para_1pct": round(riesgo * 100, 2),
        "hipotetico": not se_da,
    }


def _historia(medicion: dict | None, clave_medida: str, lado: int) -> dict | None:
    if not medicion:
        return None
    senal = next((s for s in medicion.get("senales", []) if s.get("clave") == clave_medida), None)
    if not senal or "por_lado" not in senal:
        return None
    datos = dict(senal["por_lado"][LADOS[lado]])
    datos.update(
        nombre=senal["nombre"],
        desde=medicion.get("desde_senales"),
        veces=3.0 if clave_medida.endswith("3r") else 2.0,
        pocos=datos["casos"] < CASOS_MINIMOS,
    )
    return datos


def evaluar(
    velas: Sequence[Vela], x: e.Indicadores, i: int, clave: str, medicion: dict | None = None
) -> dict:
    """Una regla aplicada al día `i`: el lado, la lista de chequeo, lo que falta y la historia."""
    regla = next(r for r in REGLAS if r[0] == clave)
    _, nombre, guia, fichas, medidas = regla
    lado, por_que = _lado(velas, x, i, clave)
    plan = {
        "clave": clave,
        "nombre": nombre,
        "guia": guia,
        "fichas": list(fichas),
        "lado": LADOS.get(lado) if lado else None,
        "por_que": por_que,
        "condiciones": [],
        "se_da_hoy": False,
        "falta": [],
        "niveles": None,
        "historia": [],
    }
    if lado is None:
        return plan
    lista = condiciones(velas, x, i, clave, lado)
    se_da = bool(lista) and all(c["cumple"] for c in lista)
    plan.update(
        condiciones=lista,
        se_da_hoy=se_da,
        falta=[c["falta"] for c in lista if not c["cumple"]],
        niveles=_niveles(velas, x, i, clave, lado, se_da),
        historia=[h for h in (_historia(medicion, m, lado) for m in medidas) if h],
    )
    return plan


# ----------------------------------------------------- días como hoy
ZONAS = {
    "sobreventa": "en sobreventa",
    "sobrecompra": "en sobrecompra",
    "neutra": "en zona neutra (entre 30 y 70)",
}


def _zona(rsi: float) -> str:
    if rsi < e.RSI_SOBREVENTA:
        return "sobreventa"
    if rsi > e.RSI_SOBRECOMPRA:
        return "sobrecompra"
    return "neutra"


def _episodios(dias: Sequence[int], separacion: int = 20) -> int:
    """Cuántas rachas independientes hay: días a más de `separacion` sesiones del anterior."""
    episodios, previo = 0, None
    for k in dias:
        if previo is None or k - previo > separacion:
            episodios += 1
        previo = k
    return episodios


def dias_como_hoy(
    velas: Sequence[Vela], x: e.Indicadores, horizontes: Sequence[int] = (5, 10, 20)
) -> dict | None:
    """Qué pasó después de los días parecidos a hoy: la misma zona del RSI y el mismo lado de la media de 190.

    Se cuentan **episodios** (rachas separadas por más de 20 sesiones), no días:
    diez días seguidos en sobreventa son un solo caso, no diez. El margen se
    calcula con los episodios y lleva la corrección por mirar varios plazos.
    """
    i = len(velas) - 1
    r, e190 = x.rsi14[i], x.ema190[i]
    if r is None or e190 is None:
        return None
    zona_hoy, bajo_hoy = _zona(r), velas[i].cierre < e190

    def parecido(k: int) -> bool:
        rk, ek = x.rsi14[k], x.ema190[k]
        return (
            rk is not None
            and ek is not None
            and _zona(rk) == zona_hoy
            and (velas[k].cierre < ek) == bajo_hoy
        )

    validos = [k for k in range(i) if x.rsi14[k] is not None and x.ema190[k] is not None]
    dias = [k for k in validos if parecido(k)]
    z = z_para(len(horizontes))
    salida = {
        "descripcion": (
            f"RSI de {numero(r, 1)}, {ZONAS[zona_hoy]}, y precio "
            f"{'por debajo' if bajo_hoy else 'por encima'} de la media de 190"
        ),
        "dias": len(dias),
        "episodios": _episodios(dias),
        "desde": velas[validos[0]].fecha.isoformat() if validos else None,
        "horizontes": [],
    }

    def adelante(k: int, n: int) -> float | None:
        if k + n > i or velas[k + 1].apertura <= 0:
            return None
        return (velas[k + n].cierre / velas[k + 1].apertura - 1) * 100

    for n in horizontes:
        con_dato = [k for k in dias if adelante(k, n) is not None]
        muestra = [adelante(k, n) for k in con_dato]
        base = [m for m in (adelante(k, n) for k in validos) if m is not None]
        if len(muestra) < 2 or not base:
            continue
        # El episodio de ahora todavía no tiene futuro: no cuenta para el margen.
        episodios = _episodios(con_dato)
        media, base_media = statistics.fmean(muestra), statistics.fmean(base)  # type: ignore[arg-type]
        margen = z * statistics.stdev(muestra) / math.sqrt(max(1, episodios))  # type: ignore[arg-type]
        if episodios < CASOS_MINIMOS:
            veredicto = "MUESTRA INSUFICIENTE"
        elif media - margen > base_media:
            veredicto = "MEJOR QUE LO NORMAL"
        elif media + margen < base_media:
            veredicto = "PEOR QUE LO NORMAL"
        else:
            veredicto = "NO SE DISTINGUE DE LO NORMAL"
        salida["horizontes"].append(
            {
                "sesiones": n,
                "casos": len(muestra),
                "episodios": episodios,
                "media": round(media, 2),
                "bajo": round(media - margen, 2),
                "alto": round(media + margen, 2),
                "sube_pct": round(100.0 * sum(m > 0 for m in muestra) / len(muestra), 1),
                "base_media": round(base_media, 2),
                "base_sube_pct": round(100.0 * sum(m > 0 for m in base) / len(base), 1),
                "veredicto": veredicto,
            }
        )
    return salida


def de_hoy(velas: Sequence[Vela], medicion: dict | None = None) -> dict:
    """Las posibles entradas del último día con datos completos."""
    x = e.calcular(velas)
    i = len(velas) - 1
    planes = [evaluar(velas, x, i, regla[0], medicion) for regla in REGLAS]
    return {
        "fecha": velas[i].fecha.isoformat(),
        "aviso": aviso(medicion),
        "veredicto": veredicto(medicion),
        "planes": planes,
        "alguno_se_da": any(p["se_da_hoy"] for p in planes),
        "dias_como_hoy": dias_como_hoy(velas, x),
        "fichas": ["E01", "E02", "E04", "A13"],
    }
