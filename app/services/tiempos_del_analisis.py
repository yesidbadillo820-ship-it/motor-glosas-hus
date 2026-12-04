"""Cuánto tardó cada parte de un análisis (03-12-2026).

El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la factura de
POSITIVA y no alcanzó a terminar antes de las 5. Nadie podía decir en qué se iba ese
tiempo: el motor no lo anotaba. Las llamadas a la IA dejan su duración en el registro
solo cuando contesta Anthropic (`ai_calls`), y el PC trabaja con Groq.

Desde hoy cada análisis deja UN renglón en el registro del motor
(`data\\servidor.log`) con lo que tardó cada parte:

    [TIEMPOS] total=96.2s revisar=0.1s indice=0.0s soportes=41.3s folios=20.1s ia=33.9s guardar=0.8s

Cada parte es lo que pasó desde la marca anterior:
- `revisar`: las comprobaciones de antes de leer nada;
- `subidos`: leer los PDF que subió el gestor;
- `indice`: esperar el índice de los soportes del servidor;
- `soportes`: leer los soportes de la factura en el servidor;
- `folios`: el mapa de folios (el «auditor forense», que es otra llamada a la IA);
- `tarifa`: el contrato, los ejemplos y la tarifa;
- `ia`: escribir el escrito (las llamadas a la IA y los frenos del motor);
- `guardar`: guardar la glosa y armar la respuesta.

`tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` lee esos renglones y dice en qué se va el tiempo.
No guarda nada de la glosa: solo segundos.
"""

from __future__ import annotations

import re
import time
from contextvars import ContextVar
from typing import Callable, Optional

MARCA = "[TIEMPOS]"
# El orden en que salen en el renglón, y lo que significa cada una para quien lo lee.
TRAMOS: dict[str, str] = {
    "revisar": "revisar la glosa antes de leer nada",
    "subidos": "leer los PDF que subió el gestor",
    "indice": "esperar el índice de los soportes",
    "soportes": "leer los soportes de la factura en el servidor",
    "folios": "el mapa de folios (otra llamada a la IA)",
    "tarifa": "buscar el contrato, los ejemplos y la tarifa",
    "ia": "escribir el escrito (la IA y los frenos del motor)",
    "guardar": "guardar la glosa y armar la respuesta",
}
_PAR = re.compile(r"\b([a-zñ_]+)=(\d+(?:\.\d+)?)s\b")


class Cronometro:
    """Lo que tardó cada parte de UN análisis."""

    def __init__(self, reloj: Callable[[], float] = time.perf_counter):
        self._reloj = reloj
        self._inicio = self._ultima = reloj()
        self.tramos: dict[str, float] = {}

    def tramo(self, nombre: str) -> None:
        """Lo que pasó desde la marca anterior se le anota a `nombre`."""
        ahora = self._reloj()
        self.tramos[nombre] = self.tramos.get(nombre, 0.0) + (ahora - self._ultima)
        self._ultima = ahora

    def total(self) -> float:
        return self._reloj() - self._inicio

    def renglon(self) -> str:
        partes = [f"total={self.total():.1f}s"]
        otros = sorted(set(self.tramos) - set(TRAMOS))
        for nombre in (*TRAMOS, *otros):
            if nombre in self.tramos:
                partes.append(f"{nombre}={self.tramos[nombre]:.1f}s")
        return f"{MARCA} " + " ".join(partes)


_ACTUAL: ContextVar[Optional[Cronometro]] = ContextVar("cronometro_del_analisis", default=None)


def empezar() -> Cronometro:
    """Arranca el cronómetro del análisis que corre en esta tarea."""
    cronometro = Cronometro()
    _ACTUAL.set(cronometro)
    return cronometro


def tramo(nombre: str) -> None:
    """Marca el final de una parte. Sin cronómetro andando no hace nada: así lo pueden
    llamar las funciones que también usa «Re-analizar»."""
    cronometro = _ACTUAL.get()
    if cronometro is not None:
        cronometro.tramo(nombre)


def terminar() -> None:
    _ACTUAL.set(None)


def leer_renglon(mensaje: str) -> Optional[dict[str, float]]:
    """Los segundos de un renglón `[TIEMPOS] …`, o None si el mensaje no lo es."""
    if MARCA not in (mensaje or ""):
        return None
    pares = {nombre: float(valor) for nombre, valor in _PAR.findall(mensaje.split(MARCA, 1)[1])}
    return pares if "total" in pares else None
