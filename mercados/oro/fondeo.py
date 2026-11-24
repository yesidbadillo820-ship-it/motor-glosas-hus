"""Simulador de cuenta de fondeo: ¿con qué probabilidad una estrategia pasa el reto?

Lo pidió el auditor el 20-11-2026: implementar las estrategias «en pruebas y
luego en al menos una cuenta de fondeo». Una firma de fondeo vende un reto: si
la cuenta (simulada) llega a una meta sin pasar los topes de pérdida, la firma
la «fondea» y reparte las ganancias.

Aquí se corre el reto con las operaciones reales de una variante del banco,
arrancando en cada fecha posible de la historia, y se cuenta en cuántos
arranques se pasa. Las reglas por defecto son las del reto de dos fases más
conocido (FTMO, consultado el 20-11-2026): meta de 10 % y luego de 5 %,
pérdida máxima de 5 % en un día y de 10 % en total. Cada firma tiene las
suyas: todo se puede cambiar.

Lo que el simulador NO decide: si comprar un reto. Eso es plata, y es del
auditor (G-47). Según estimaciones del sector (no cifras oficiales), entre el
5 % y el 15 % de quienes compran un reto lo pasan, y alrededor del 7 % llega a
cobrar.
"""

from __future__ import annotations

import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from .banco import Mercado, Op, Simulacion


@dataclass(frozen=True)
class ReglasFondeo:
    meta_fase1: float = 10.0  # % del saldo inicial
    meta_fase2: float = 5.0  # % del saldo inicial; 0 = reto de una fase
    perdida_diaria: float = 5.0  # % del saldo inicial, contando lo flotante
    perdida_total: float = 10.0  # % del saldo inicial, contando lo flotante
    dias_minimos: int = 4  # sesiones en que se abrió alguna operación
    sesiones_fase1: int | None = None  # tope de sesiones de la fase 1; None = sin límite
    sesiones_fase2: int | None = None
    riesgo: float = 1.0  # % del saldo que se pierde si salta el stop
    riesgo_sin_stop_atr: float = 2.0  # para medir el tamaño de las variantes sin stop


def _distancia(m: Mercado, op: Op, reglas: ReglasFondeo) -> float:
    """La distancia hasta el stop, en dólares por onza (con ella se calcula el tamaño)."""
    if op.stop is not None and op.stop != op.entrada:
        return abs(op.entrada - op.stop)
    atr = m.atr(14)[max(0, op.i_entrada - 1)]
    return reglas.riesgo_sin_stop_atr * (atr or op.entrada * 0.01)


def fase(
    m: Mercado,
    ops: Sequence[Op],
    inicio: int,
    meta: float,
    reglas: ReglasFondeo,
    tope: int | None = None,
) -> dict:
    """Una fase del reto que arranca en la sesión `inicio` con 100 de saldo.

    Devuelve cómo terminó: «pasa», «pérdida diaria», «pérdida total», «tiempo»
    o «sin terminar» (se acabaron los datos), y en qué sesión.
    """
    saldo = 100.0
    piso_total = 100.0 - reglas.perdida_total
    pendientes = [op for op in ops if op.i_entrada >= inicio]
    k = 0
    dias_operados: set[int] = set()
    abierta: Op | None = None
    onzas = 0.0

    def fallo(j: int, saldo_dia: float, equidad: float) -> str | None:
        # Lo flotante cuenta: contra el saldo del inicio del día y contra el piso total.
        if saldo_dia - equidad >= reglas.perdida_diaria:
            return "pérdida diaria"
        if equidad <= piso_total:
            return "pérdida total"
        return None

    for j in range(inicio, m.n):
        if tope is not None and j - inicio + 1 > tope:
            return {"resultado": "tiempo", "sesion": j, "sesiones": j - inicio}
        saldo_dia = saldo
        # 1) La que sale en la apertura (por señal o por un hueco) cierra antes de abrir otra.
        if abierta is not None and abierta.i_salida == j and abierta.salida == m.o[j]:
            saldo += onzas * abierta.entrada * abierta.rendimiento / 100
            abierta = None
            motivo = fallo(j, saldo_dia, saldo)
            if motivo:
                return {"resultado": motivo, "sesion": j, "sesiones": j - inicio + 1}
        # 2) La que entra hoy.
        while k < len(pendientes) and pendientes[k].i_entrada < j:
            k += 1  # no debería pasar: el banco opera una posición a la vez
        if abierta is None and k < len(pendientes) and pendientes[k].i_entrada == j:
            abierta = pendientes[k]
            k += 1
            onzas = reglas.riesgo / 100 * saldo / _distancia(m, abierta, reglas)
            dias_operados.add(j)
        # 3) Lo peor del día con la posición abierta, y su salida si sale hoy.
        if abierta is not None:
            lado = abierta.lado
            if abierta.i_salida == j and abierta.motivo.startswith("stop"):
                peor = abierta.salida
            else:
                peor = m.l[j] if lado > 0 else m.h[j]
            motivo = fallo(j, saldo_dia, saldo + onzas * lado * (peor - abierta.entrada))
            if motivo:
                return {"resultado": motivo, "sesion": j, "sesiones": j - inicio + 1}
            if abierta.i_salida == j:
                saldo += onzas * abierta.entrada * abierta.rendimiento / 100
                abierta = None
                motivo = fallo(j, saldo_dia, saldo)
                if motivo:
                    return {"resultado": motivo, "sesion": j, "sesiones": j - inicio + 1}
        if saldo >= 100.0 + meta and len(dias_operados) >= reglas.dias_minimos and abierta is None:
            return {"resultado": "pasa", "sesion": j, "sesiones": j - inicio + 1}
        if abierta is None and k >= len(pendientes):
            break
    # Ya no hay más operaciones: con plazo, el intento se cae por tiempo si los datos llegan hasta él.
    if tope is not None and inicio + tope <= m.n - 1:
        return {"resultado": "tiempo", "sesion": inicio + tope, "sesiones": tope}
    return {"resultado": "sin terminar", "sesion": m.n - 1, "sesiones": m.n - inicio}


def reto(
    m: Mercado,
    sim: Simulacion,
    desde: int,
    hasta: int,
    reglas: ReglasFondeo | None = None,
    cada: int = 5,
) -> dict:
    """El reto completo (fase 1 y fase 2), arrancando cada `cada` sesiones entre `desde` y `hasta`.

    Los que se quedaron sin datos antes de pasar o de caer se informan aparte
    («sin terminar»).
    """
    reglas = reglas or ReglasFondeo()
    arranques = list(range(desde, max(desde, hasta) + 1, cada))
    motivos: Counter[str] = Counter()
    sesiones: list[int] = []
    pasa1 = pasan = resueltos = sin_terminar = 0
    for s in arranques:
        f1 = fase(m, sim.ops, s, reglas.meta_fase1, reglas, reglas.sesiones_fase1)
        if f1["resultado"] == "sin terminar":
            sin_terminar += 1
            continue
        if f1["resultado"] != "pasa":
            resueltos += 1
            motivos[f"fase 1: {f1['resultado']}"] += 1
            continue
        pasa1 += 1
        if reglas.meta_fase2 <= 0:
            resueltos += 1
            pasan += 1
            sesiones.append(f1["sesiones"])
            continue
        f2 = fase(m, sim.ops, f1["sesion"] + 1, reglas.meta_fase2, reglas, reglas.sesiones_fase2)
        if f2["resultado"] == "sin terminar":
            sin_terminar += 1
            continue
        resueltos += 1
        if f2["resultado"] == "pasa":
            pasan += 1
            sesiones.append(f1["sesiones"] + f2["sesiones"])
        else:
            motivos[f"fase 2: {f2['resultado']}"] += 1
    total = len(arranques)

    def pct(x: int) -> float | None:
        return round(100.0 * x / total, 1) if total else None

    # Todo sobre el total de arranques: contar solo los que terminaron engaña,
    # porque los que terminan primero no son una muestra pareja de los demás.
    return {
        "arranques": total,
        "pasa_fase1_pct": pct(pasa1),
        "pasa_todo_pct": pct(pasan),
        "cae_pct": pct(resueltos - pasan),
        "sin_terminar_pct": pct(sin_terminar),
        "sesiones_mediana": round(statistics.median(sesiones)) if sesiones else None,
        "motivos": dict(motivos.most_common()),
        "reglas": dict(reglas.__dict__),
    }
