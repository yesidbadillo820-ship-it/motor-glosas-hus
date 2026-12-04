"""El régimen del oro: expansión, normalización o transición.

Lo pidió Yesid el 23-11-2026 («sí, ponga el régimen del oro en el informe del
día»), después del análisis del curso «Manual del trader uniactivo XAUUSD»
(Enigmatic Trading). El curso enseña que, antes de buscar una entrada, hay que
preguntarse si el oro «tiene razones para desarrollar recorrido o no», y para
eso lo lee en tres regímenes (ficha M05; minutos 19:24 a 22:07):

- **expansión**: «cuando se mueve, el desplazamiento se mantiene»; «la clave no
  es la dirección, sino la continuidad del movimiento»;
- **normalización**: el oro «puede seguir moviéndose bastante», pero «esos
  movimientos se neutralizan entre sí»: «consume tiempo, pero no precio»;
- **transición**: el oro «deja de comportarse como en expansión, pero aún no ha
  entrado en una normalización clara».

El autor los lee a ojo, y lo advierte: su gráfico «no es 100 % objetivo».

**Cómo los mide el bot.** Con la proporción del recorrido del último mes que
fue avance neto (la eficiencia de Kaufman, «Trading Systems and Methods»):

    eficiencia = |cierre de hoy − cierre de hace 21 sesiones|
                 ÷ suma de |cierre − cierre anterior| en esas 21 sesiones

Si el oro sube 21 días seguidos, la eficiencia es 100 %. Si va y viene y
termina donde empezó, es 0 %. Los cortes no se inventan: son los tercios de la
propia historia. El tercio más eficiente es expansión, el menos eficiente es
normalización y el del medio, transición. Se usa el cierre y no el máximo y el
mínimo, porque Yahoo publica mal el rango del día antes de 2009 (ver
``estrategias.RANGO_CONFIABLE_DESDE``).

**Lo que no hace.** El régimen describe el último mes. Si dice algo del mes que
viene se mide aparte (``despues``), igual que «días como hoy»:

- contra un día cualquiera;
- contando episodios, no días;
- con la corrección por mirar dos cosas a la vez.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from ..dominio import Vela
from ..medicion import CASOS_MINIMOS, z_para
from .factores import VENTANAS
from .planes import _episodios

#: El último mes: las mismas 21 sesiones del «cambio en el mes» del informe.
VENTANA = VENTANAS["mes"]

#: Días con eficiencia que hacen falta para repartir la historia en tercios
#: (unos dos años). Con menos, los cortes cambiarían con cada día nuevo.
HISTORIA_MINIMA = 500

NORMALIZACION, TRANSICION, EXPANSION = "normalización", "transición", "expansión"

#: Lo que dice el curso de cada régimen, con sus palabras (transcripción del video).
DEL_CURSO = {
    EXPANSION: (
        "«Cuando se mueve, el desplazamiento se mantiene»: «las correcciones no anulan el "
        "avance». «La clave no es la dirección, sino la continuidad del movimiento»."
    ),
    NORMALIZACION: (
        "El oro «puede seguir moviéndose bastante», pero «esos movimientos se neutralizan "
        "entre sí»: «el mercado consume tiempo, pero no precio»."
    ),
    TRANSICION: (
        "El oro «deja de comportarse como en expansión, pero aún no ha entrado en una "
        "normalización clara»: «el precio sigue moviéndose, pero ya no con la misma "
        "eficiencia que durante la expansión»."
    ),
}

#: Lo que se mide del mes siguiente: dos cosas, y por eso la corrección es por 2.
PRUEBAS = 2


def _r(x: float | None, d: int = 2) -> float | None:
    return None if x is None else round(x, d)


def _acumulado(cierres: Sequence[float]) -> list[float]:
    """La suma de |cierre − cierre anterior| desde el comienzo, para sacar el recorrido de cualquier tramo."""
    acumulado = [0.0]
    for k in range(1, len(cierres)):
        acumulado.append(acumulado[-1] + abs(cierres[k] - cierres[k - 1]))
    return acumulado


def eficiencias(cierres: Sequence[float], n: int = VENTANA) -> list[float | None]:
    """La proporción del recorrido de las últimas `n` sesiones que fue avance neto, día por día.

    Va de 0 a 1. Es None en las primeras `n` sesiones y cuando el precio no se
    movió en todo el tramo (cero dividido por cero).
    """
    acumulado = _acumulado(cierres)
    salida: list[float | None] = [None] * len(cierres)
    for i in range(n, len(cierres)):
        recorrido = acumulado[i] - acumulado[i - n]
        if recorrido > 0:
            salida[i] = min(1.0, abs(cierres[i] - cierres[i - n]) / recorrido)
    return salida


def clasificar(eficiencia: float, bajo: float, alto: float) -> str:
    """El régimen según los tercios de la historia: debajo de `bajo` y desde `alto`."""
    if eficiencia < bajo:
        return NORMALIZACION
    if eficiencia >= alto:
        return EXPANSION
    return TRANSICION


def _percentil(historia: Sequence[float], valor: float) -> float:
    """Qué porcentaje de la historia quedó por debajo de `valor`."""
    return 100.0 * sum(x < valor for x in historia) / len(historia)


def _veredicto(media: float, margen: float, base: float, episodios: int) -> str:
    if episodios < CASOS_MINIMOS:
        return "MUESTRA INSUFICIENTE"
    if media - margen > base:
        return "MAYOR QUE LO NORMAL"
    if media + margen < base:
        return "MENOR QUE LO NORMAL"
    return "NO SE DISTINGUE DE LO NORMAL"


def despues(
    velas: Sequence[Vela], efs: Sequence[float | None], regimenes: Sequence[str | None]
) -> dict:
    """Qué pasó en el mes siguiente a los días que estaban en el mismo régimen que hoy.

    Dos preguntas, las dos de lo que promete el curso:

    1. **¿Siguió en la misma dirección?** Lo que se movió el oro en las 21
       sesiones siguientes, a favor de la dirección del último mes. Se entra a
       la apertura del día siguiente, como en «días como hoy».
    2. **¿Siguió igual de eficiente?** La eficiencia de las 21 sesiones
       siguientes, y cuántas veces el mes siguiente cayó en el mismo régimen.

    Cada pregunta se compara con un día cualquiera. Cuentan los episodios
    (rachas separadas por más de un mes), no los días. El día de hoy no tiene
    mes siguiente todavía, y por eso no entra.

    Los días viejos se clasifican con los cortes de toda la historia. Eso no
    tuerce la medición: con el oro de Yahoo, los tercios de 2000-2008, de
    2009-2019 y de 2020 en adelante salen casi iguales (el corte de abajo entre
    12,7 y 14,7 %, y el de arriba entre 28,3 y 28,7 %; medido el 23-11-2026).
    """
    i = len(velas) - 1
    hoy = regimenes[i]
    cierres = [v.cierre for v in velas]

    def a_favor(k: int) -> float | None:
        direccion = cierres[k] - cierres[k - VENTANA]
        if direccion == 0 or k + VENTANA > i or velas[k + 1].apertura <= 0:
            return None
        signo = 1.0 if direccion > 0 else -1.0
        return signo * (cierres[k + VENTANA] / velas[k + 1].apertura - 1) * 100

    def eficiencia_siguiente(k: int) -> float | None:
        if k + VENTANA > i or efs[k + VENTANA] is None:
            return None
        return 100.0 * efs[k + VENTANA]  # type: ignore[operator]

    z = z_para(PRUEBAS)
    validos = [k for k in range(VENTANA, i) if regimenes[k] is not None]
    salida: dict = {}

    for clave, medida in (("sigue", a_favor), ("eficiencia", eficiencia_siguiente)):
        con_dato = [k for k in validos if medida(k) is not None]
        dias = [k for k in con_dato if regimenes[k] == hoy]
        muestra = [medida(k) for k in dias]
        base = [medida(k) for k in con_dato]
        if len(muestra) < 2 or not base:
            salida[clave] = None
            continue
        episodios = _episodios(dias, VENTANA)
        media = statistics.fmean(muestra)  # type: ignore[arg-type]
        base_media = statistics.fmean(base)  # type: ignore[arg-type]
        margen = z * statistics.stdev(muestra) / math.sqrt(max(1, episodios))  # type: ignore[arg-type]
        fila = {
            "casos": len(muestra),
            "episodios": episodios,
            "media": _r(media),
            "bajo": _r(media - margen),
            "alto": _r(media + margen),
            "base_media": _r(base_media),
            "veredicto": _veredicto(media, margen, base_media, episodios),
        }
        if clave == "sigue":
            fila["sigue_pct"] = _r(100.0 * sum(m > 0 for m in muestra) / len(muestra), 1)  # type: ignore[operator]
            fila["base_sigue_pct"] = _r(100.0 * sum(m > 0 for m in base) / len(base), 1)  # type: ignore[operator]
        else:
            fila["mismo_pct"] = _r(
                100.0 * sum(regimenes[k + VENTANA] == hoy for k in dias) / len(dias), 1
            )
            fila["base_mismo_pct"] = _r(
                100.0 * sum(regimenes[k + VENTANA] == hoy for k in con_dato) / len(con_dato), 1
            )
        salida[clave] = fila
    return salida


def conclusion(regimen: str, d: dict) -> str:
    """Lo que dijo la historia de ese régimen, en una frase armada con los veredictos (no a mano)."""
    sigue, ef = d.get("sigue"), d.get("eficiencia")
    if not sigue or not ef:
        return "No hay historia suficiente para saber qué pasó después de este régimen."
    veredictos = {sigue["veredicto"], ef["veredicto"]}
    if "MUESTRA INSUFICIENTE" in veredictos:
        return (
            f"Hay muy pocos episodios de {regimen} para concluir qué pasó después: hacen falta "
            f"{CASOS_MINIMOS}."
        )
    if veredictos == {"NO SE DISTINGUE DE LO NORMAL"}:
        return (
            f"En la historia, la {regimen} no anticipó ni la dirección ni la eficiencia del mes "
            "siguiente: describe el último mes, no el que viene."
        )
    partes = []
    if sigue["veredicto"] != "NO SE DISTINGUE DE LO NORMAL":
        mas = sigue["veredicto"].startswith("MAYOR")
        partes.append(
            f"el oro siguió en la misma dirección {'más' if mas else 'menos'} que un día cualquiera"
        )
    if ef["veredicto"] != "NO SE DISTINGUE DE LO NORMAL":
        mas = ef["veredicto"].startswith("MAYOR")
        partes.append(
            f"el mes siguiente fue {'más' if mas else 'menos'} eficiente que uno cualquiera"
        )
    return f"En la historia, después de la {regimen}, " + " y ".join(partes) + "."


def sin_regimen(motivo: str) -> dict:
    """Lo que va en la foto cuando no se puede medir: el porqué, para decirlo en vez de callar."""
    return {"regimen": None, "motivo": motivo, "fichas": ["M05"]}


def de_hoy(velas: Sequence[Vela]) -> dict:
    """El régimen del último día con datos completos, y lo que pasó después de ese régimen.

    Sin historia para repartir en tercios (HISTORIA_MINIMA días con eficiencia,
    sin contar el de hoy), devuelve el régimen vacío con su motivo.
    """
    cierres = [v.cierre for v in velas]
    efs = eficiencias(cierres)
    i = len(velas) - 1
    historia = [x for x in efs[: max(0, i)] if x is not None]
    if len(historia) < HISTORIA_MINIMA:
        hacen_falta = HISTORIA_MINIMA + VENTANA + 1
        return sin_regimen(
            f"No hay historia suficiente para medir el régimen: hacen falta {hacen_falta} "
            f"sesiones y hay {len(velas)}."
        )
    if efs[i] is None:
        return sin_regimen("El precio no se movió en el último mes: no hay régimen que medir.")
    bajo, alto = statistics.quantiles(historia, n=3)
    regimenes = [None if x is None else clasificar(x, bajo, alto) for x in efs]
    hoy = regimenes[i]
    assert hoy is not None and efs[i] is not None

    # La racha de hoy: cuántas sesiones seguidas lleva en este régimen.
    k = i
    while k > 0 and regimenes[k - 1] == hoy:
        k -= 1
    antes = regimenes[k - 1] if k > 0 else None

    acumulado = _acumulado(cierres)
    recorrido = acumulado[i] - acumulado[i - VENTANA]
    recorridos = [
        100.0 * (acumulado[j] - acumulado[j - VENTANA]) / cierres[j] for j in range(VENTANA, i)
    ]
    avance = cierres[i] - cierres[i - VENTANA]
    primero = next(j for j, x in enumerate(efs) if x is not None)
    d = despues(velas, efs, regimenes)
    return {
        "fecha": velas[i].fecha.isoformat(),
        "sesiones": VENTANA,
        "regimen": hoy,
        "eficiencia": _r(100.0 * efs[i], 1),
        "percentil": _r(_percentil(historia, efs[i]), 1),
        "corte_bajo": _r(100.0 * bajo, 1),
        "corte_alto": _r(100.0 * alto, 1),
        "recorrido_usd": _r(recorrido),
        "recorrido_pct": _r(100.0 * recorrido / cierres[i]),
        "recorrido_percentil": _r(_percentil(recorridos, 100.0 * recorrido / cierres[i]), 1),
        "avance_usd": _r(avance),
        "avance_pct": _r(100.0 * avance / cierres[i - VENTANA]),
        "desde": velas[primero].fecha.isoformat(),
        "dias_historia": len(historia),
        "lleva": i - k + 1,
        "desde_fecha": velas[k].fecha.isoformat(),
        "antes": antes,
        "del_curso": DEL_CURSO[hoy],
        "despues": d,
        "conclusion": conclusion(hoy, d),
        "fichas": ["M05"],
    }
