"""Vigía de las conexiones a la base: cuando se están acabando, dice quién las tiene.

26-10-2026, caso real en el PC. A las 9:44 a. m. el motor se puso lento y a
las 9:46 se acabaron las 15 conexiones a la base: `/analytics/` y el número de
notificaciones fallaron con «QueuePool limit of size 5 overflow 10 reached», y
hasta la página principal tardó 10 s. El registro decía qué peticiones
terminaron tarde, pero no QUIÉN tenía tomadas las conexiones mientras tanto, y
el vigía del bucle (`app/services/vigia_del_bucle.py`) solo habla si el motor
se traba 90 s seguidos. Sin ese dato, cualquier arreglo era adivinar.

Ahora, cuando quedan pocas conexiones libres, el registro del servidor dice
cuáles están tomadas, por qué petición y desde hace cuántos segundos, por
ejemplo «GET /inteligencia/diagnostico lleva 120 s». Una vez por minuto como
mucho, para no llenar el registro en pleno atasco.

Cómo sabe de qué petición es cada conexión: el cronómetro de `app/main.py`
anota la ruta en `peticion_actual` al empezar cada petición, y esa marca viaja
con la petición hasta el hilo donde corre la ruta. Lo que no viene de una
petición (las tareas de fondo) se anota con el nombre de su hilo.
"""

from __future__ import annotations

import logging
import threading
import time
from contextvars import ContextVar
from typing import Any

logger = logging.getLogger("motor_glosas")

# «GET /glosas/alertas»: la petición que está corriendo en este contexto.
peticion_actual: ContextVar[str | None] = ContextVar("peticion_actual", default=None)

AVISO_CADA_S = 60.0


class VigiaConexiones:
    """Lleva la cuenta de quién tiene cada conexión del pool."""

    def __init__(self, capacidad: int, umbral: int, aviso_cada_s: float = AVISO_CADA_S):
        self.capacidad = capacidad
        self.umbral = umbral
        self.aviso_cada_s = aviso_cada_s
        self._tomadas: dict[int, tuple[str, float]] = {}
        self._candado = threading.Lock()
        self._ultimo_aviso: float | None = None  # todavía no ha avisado

    def tomada(self, conexion: Any) -> None:
        quien = peticion_actual.get() or f"tarea de fondo ({threading.current_thread().name})"
        ahora = time.monotonic()
        with self._candado:
            self._tomadas[id(conexion)] = (quien, ahora)
            n = len(self._tomadas)
            avisar = n >= self.umbral and (
                self._ultimo_aviso is None or ahora - self._ultimo_aviso >= self.aviso_cada_s
            )
            if avisar:
                self._ultimo_aviso = ahora
                lista = sorted(self._tomadas.values(), key=lambda x: x[1])
        if avisar:
            detalle = "; ".join(f"{q} lleva {ahora - desde:.0f} s" for q, desde in lista[:8])
            logger.warning(
                f"[CONEXIONES] {n} de {self.capacidad} conexiones a la base ocupadas. "
                f"Quién las tiene, de la más vieja a la más nueva: {detalle}"
            )

    def devuelta(self, conexion: Any) -> None:
        with self._candado:
            self._tomadas.pop(id(conexion), None)

    def ocupadas(self) -> list[tuple[str, float]]:
        """(petición, segundos) de cada conexión tomada, para Diagnóstico o pruebas."""
        ahora = time.monotonic()
        with self._candado:
            return [(q, ahora - desde) for q, desde in self._tomadas.values()]


def vigilar(engine: Any, aviso_cada_s: float = AVISO_CADA_S) -> VigiaConexiones | None:
    """Engancha el vigía al pool del motor. Nunca impide que el motor arranque."""
    from sqlalchemy import event

    try:
        pool = engine.pool
        tamano = int(pool.size())
        extra = int(getattr(pool, "_max_overflow", 0) or 0)
    except Exception:  # noqa: BLE001 — un pool sin tamaño fijo no se vigila
        return None
    if tamano <= 0:
        return None
    capacidad = tamano + max(extra, 0)
    vigia = VigiaConexiones(capacidad, umbral=max(1, capacidad - 3), aviso_cada_s=aviso_cada_s)
    try:
        event.listen(engine, "checkout", lambda dbapi, registro, proxy: vigia.tomada(dbapi))
        event.listen(engine, "checkin", lambda dbapi, registro: vigia.devuelta(dbapi))
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[CONEXIONES] No se pudo encender el vigía de conexiones: {e}")
        return None
    return vigia
