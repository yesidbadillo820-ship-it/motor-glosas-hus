"""La «foto» del día: todo lo que el bot sabe del oro, ya calculado.

Se arma una sola vez y de ella salen las tres salidas —la consola, la página
y el texto que se le pasa a la IA—. Así las tres dicen exactamente lo mismo:
si la página calculara sus propias cifras y la consola otras, tarde o
temprano no cuadrarían y nadie sabría cuál creer (la misma lección del módulo
de velas).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..dominio import Vela
from ..patrones import buscar
from . import ADVERTENCIA, conocimiento, factores, planes, regimen, riesgo
from . import indicadores as ind
from .fuentes import DatosOro


def _ultimo(valores: Sequence[float | None]) -> float | None:
    return valores[-1] if valores else None


def _r(x: float | None, d: int = 2) -> float | None:
    return None if x is None else round(x, d)


def tecnico(velas: Sequence[Vela]) -> dict:
    """La parte técnica: medias, RSI, ATR, MACD, Bollinger, techos y pisos."""
    cierres = [v.cierre for v in velas]
    precio = cierres[-1]
    medias = {n: _ultimo(ind.ema(cierres, n)) for n in (20, 50, 190, 200)}
    linea, senal, hist = ind.macd(cierres)
    media_b, arriba_b, abajo_b = ind.bollinger(cierres)
    atr = _ultimo(ind.atr(velas, 14))
    maximos, minimos = [v.maximo for v in velas], [v.minimo for v in velas]
    e20, e50, e190 = medias[20], medias[50], medias[190]
    if None in (e20, e50, e190):
        tendencia, texto = "sin datos", "No hay sesiones suficientes para las medias."
    elif precio > e190 and e50 > e190:  # type: ignore[operator]
        tendencia = "alcista" if precio > e50 else "alcista con retroceso"  # type: ignore[operator]
        texto = (
            "El precio está por encima de la media de 190 días y la de 50 está arriba de la de "
            "190: la tendencia de largo plazo es alcista"
            + (
                "."
                if precio > e50
                else ", pero el precio cayó por debajo de la media de 50: es un retroceso dentro de esa tendencia."
            )  # type: ignore[operator]
        )
    elif precio < e190 and e50 < e190:  # type: ignore[operator]
        tendencia = "bajista"
        texto = (
            "El precio está por debajo de la media de 190 días y la de 50 está debajo de la de "
            "190: la tendencia de largo plazo es bajista."
        )
    else:
        tendencia = "mixta"
        texto = (
            "Las medias no están ordenadas: el precio y las medias de 50 y 190 días se están "
            "cruzando, señal de que la tendencia anterior perdió fuerza."
        )
    centena = int(precio // 100) * 100
    return {
        "precio": _r(precio),
        "ema": {str(n): _r(v) for n, v in medias.items()},
        "por_encima_de": [str(n) for n, v in medias.items() if v is not None and precio > v],
        "rsi14": _r(_ultimo(ind.rsi(cierres, 14)), 1),
        "atr14": _r(atr),
        "atr14_pct": _r(100.0 * atr / precio) if atr else None,
        "macd": _r(_ultimo(linea)),
        "macd_senal": _r(_ultimo(senal)),
        "macd_hist": _r(_ultimo(hist)),
        "bollinger": {
            "media": _r(_ultimo(media_b)),
            "arriba": _r(_ultimo(arriba_b)),
            "abajo": _r(_ultimo(abajo_b)),
        },
        "techo20": _r(max(maximos[-20:])),
        "piso20": _r(min(minimos[-20:])),
        "techo55": _r(max(maximos[-55:])),
        "piso55": _r(min(minimos[-55:])),
        "numeros_redondos": [centena, centena + 100],
        "tendencia": tendencia,
        "tendencia_texto": texto,
        "fichas": ["E01", "E03"],
    }


def velas_recientes(velas: Sequence[Vela], sesiones: int = 5) -> list[dict]:
    """Los patrones de velas de las últimas sesiones (detector del módulo de velas)."""
    tramo = list(velas[-80:])
    desde = len(tramo) - sesiones
    salida = []
    for a in buscar(tramo):
        if a.indice >= desde:
            salida.append(
                {
                    "fecha": a.fecha.isoformat(),
                    "patron": a.patron.nombre,
                    "sentido": a.patron.sentimiento.etiqueta,
                    "fiabilidad_del_libro": a.patron.fiabilidad_declarada.etiqueta,
                }
            )
    return salida


def maximo_historico(velas: Sequence[Vela]) -> dict:
    tope = max(velas, key=lambda v: v.maximo)
    tope_cierre = max(velas, key=lambda v: v.cierre)
    precio = velas[-1].cierre
    return {
        "maximo": _r(tope.maximo),
        "fecha_maximo": tope.fecha.isoformat(),
        "cierre_maximo": _r(tope_cierre.cierre),
        "fecha_cierre_maximo": tope_cierre.fecha.isoformat(),
        "caida_desde_cierre_maximo_pct": _r((precio / tope_cierre.cierre - 1) * 100),
        "fichas": ["M01", "A04", "A05"],
    }


#: Sesiones del gráfico de precio (unos dos años). Más no cabe en un celular.
SESIONES_GRAFICO = 520


def grafico(velas: Sequence[Vela]) -> dict:
    """El precio y sus medias de 50 y 190 días, en las últimas sesiones."""
    cierres = [v.cierre for v in velas]
    e50, e190 = ind.ema(cierres, 50), ind.ema(cierres, 190)
    corte = max(0, len(cierres) - SESIONES_GRAFICO)

    def recortar(lista: Sequence[float | None]) -> list[float | None]:
        return [_r(v) for v in lista[corte:]]

    return {
        "f": [v.fecha.isoformat() for v in velas[corte:]],
        "c": recortar(cierres),
        "e50": recortar(e50),
        "e190": recortar(e190),
    }


def caida_semanal(velas: Sequence[Vela]) -> dict:
    """La caída desde el máximo en toda la historia, un dato por semana."""
    caidas = ind.caida_desde_maximo([v.cierre for v in velas])
    indices = list(range(0, len(velas), 5))
    if indices and indices[-1] != len(velas) - 1:
        indices.append(len(velas) - 1)
    return {
        "f": [velas[i].fecha.isoformat() for i in indices],
        "v": [_r(caidas[i], 1) for i in indices],
    }


def fondo() -> dict:
    """El soporte de fondo: lo que hacen los bancos centrales (dato trimestral, con fecha)."""
    fichas = [conocimiento.por_id(i) for i in ("F07", "F08", "F06")]
    return {
        "texto": [f.afirmacion for f in fichas if f],
        "fuentes": [f.cita for f in fichas if f],
        "fichas": ["F06", "F07", "F08", "F09"],
    }


def foto(datos: DatosOro, ahora: datetime, medicion: dict | None = None) -> dict:
    """Todo junto. `ahora` se recibe de afuera para que las pruebas sean repetibles.

    Con `medicion` (la de ``estrategias.medir_todo``), cada posible entrada del
    día lleva al lado cuánto ha funcionado su regla en la historia.
    """
    velas = datos.oro
    precio = velas[-1]
    lecturas = factores.leer_factores(velas, datos.series)
    return {
        "generado": ahora.isoformat(timespec="minutes"),
        "origen_oro": datos.origen_oro,
        "precio": {
            "fecha": precio.fecha.isoformat(),
            "cierre": _r(precio.cierre),
            "en_curso": (
                {"fecha": datos.oro_en_curso[0].isoformat(), "precio": _r(datos.oro_en_curso[1])}
                if datos.oro_en_curso
                else None
            ),
            "cambios": factores.cambio_del_oro(velas),
            "volatilidad_anual_21": _r(ind.volatilidad_anual([v.cierre for v in velas], 21), 1),
            "volatilidad_anual_252": _r(ind.volatilidad_anual([v.cierre for v in velas], 252), 1),
            "sesiones": len(velas),
            "desde": velas[0].fecha.isoformat(),
        },
        "maximo": maximo_historico(velas),
        "tecnico": tecnico(velas),
        "regimen": regimen.de_hoy(velas),
        "entradas": planes.de_hoy(velas, medicion),
        "velas": velas_recientes(velas),
        "factores": lecturas,
        "balance": factores.balance(lecturas),
        "precio_real": factores.precio_real(velas, datos.series.get("ipc")),
        "posicionamiento": factores.posicionamiento(datos.cot),
        "riesgo": {
            "movimientos": riesgo.frecuencia_de_movimientos(velas),
            "apalancamiento": riesgo.tabla_apalancamiento(velas),
            "stop_atr": riesgo.stop_por_atr(velas),
            "fichas": ["R01", "R02", "R06"],
        },
        "fondo": fondo(),
        "grafico": grafico(velas),
        "caida": caida_semanal(velas),
        "calidad": {"avisos": list(datos.avisos), "faltantes": list(datos.faltantes)},
        "fuentes": list(datos.trazas),
        "advertencia": ADVERTENCIA,
    }
