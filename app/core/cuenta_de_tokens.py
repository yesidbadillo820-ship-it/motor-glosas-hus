"""Cuántos tokens de Claude gastó un trabajo mientras corría (18-12-2026, Fase 7 del agente).

El prompt maestro pide que cada paso del agente guarde sus tokens (sección 3.13: «Cada
paso guarda herramienta, argumentos resumidos, resultado resumido, duración, tokens…»).
El paso que escribe el borrador llama al análisis completo del motor, que puede hablar
con Claude varias veces (el escrito, el reintento del quality gate, la revisión del
riesgo). Cada llamada que contesta ya se anota en `ai_calls` por un solo punto
(`gasto_de_claude.anotar`); ese mismo punto suma aquí sus tokens.

Cómo se usa:

    with contar_tokens() as cuenta:
        ...  # lo que llame a Claude
    cuenta["entrada"], cuenta["salida"], cuenta["llamadas"]

La cuenta viaja con el contexto de la tarea (`ContextVar`): una tarea o un hilo que nace
adentro la lleva consigo, y la de otro trabajo que corre a la vez no se mezcla. Fuera de
un `contar_tokens`, sumar no hace nada.

Lo que no cuenta: Groq todavía no deja su gasto en `ai_calls`. Un paso que solo usó Groq
queda sin tokens (None), no en cero: cero diría que no gastó nada.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

_CUENTA: ContextVar[Optional[dict]] = ContextVar("cuenta_de_tokens", default=None)


@contextmanager
def contar_tokens() -> Iterator[dict]:
    """Abre una cuenta para lo que corra adentro y la devuelve."""
    cuenta = {"entrada": 0, "salida": 0, "llamadas": 0}
    marca = _CUENTA.set(cuenta)
    try:
        yield cuenta
    finally:
        _CUENTA.reset(marca)


def sumar(entrada: int, salida: int) -> None:
    """Suma una llamada a la cuenta abierta, si hay una."""
    cuenta = _CUENTA.get()
    if cuenta is None:
        return
    cuenta["entrada"] += max(0, int(entrada or 0))
    cuenta["salida"] += max(0, int(salida or 0))
    cuenta["llamadas"] += 1


def de_la_cuenta(cuenta: dict) -> tuple[Optional[int], Optional[int]]:
    """(entrada, salida) para guardar en el paso: None si no hubo ninguna llamada."""
    if not cuenta or not cuenta.get("llamadas"):
        return None, None
    return int(cuenta["entrada"]), int(cuenta["salida"])
