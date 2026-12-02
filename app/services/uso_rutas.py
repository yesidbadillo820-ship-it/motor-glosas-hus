"""Cuántas veces se usa cada ruta del motor, por día (F8 del plan único, 02-12-2026).

El plan: «las rutas ordenadas por uso real: cuántas veces se llamó en 30 días y cuáles
nunca. Nada se borra en este frente: se marca «se queda» o «se apaga».»

Hasta hoy nada guardaba ese uso. El cronómetro de las peticiones (`tiempos_peticiones`)
vive en memoria y se borra al reiniciar, y `uso_pantallas` cuenta pantallas, no rutas.

QUÉ GUARDA: el día, el método (GET, POST…), la plantilla de la ruta (`/glosas/{glosa_id}`)
y cuántas veces se llamó. Nunca la dirección con el número, ni datos de la glosa, ni quién
la llamó. Una dirección que no es del API (los archivos de la página, una que no existe)
no se cuenta.

CÓMO: el cronómetro de las peticiones (app/arranque/capas.py) suma cada llamada en memoria,
sin tocar la base. Un hilo aparte escribe la suma cada `VOLCAR_CADA_SEGUNDOS`, y al cerrar
el motor se escribe lo que falte. El hilo lo encienden el arranque y el cierre del motor
(app/arranque/ciclo.py); sin ese arranque (por ejemplo en las pruebas) se cuenta pero no se
escribe nada en la base. Si la base falla, lo contado vuelve a la memoria para la próxima.

Si el motor se cae sin cerrar (se mata el proceso), se pierde a lo sumo lo de los últimos
minutos. Para saber qué rutas se usan en 30 días, eso no cambia nada.

Lo lee `tools/mapa_de_uso.py`. Guía: `docs/MAPA_DE_USO.md`.
"""

from __future__ import annotations

import threading
from collections import Counter
from datetime import date
from typing import Any, Callable, Optional

from fastapi.routing import APIRoute
from sqlalchemy import text

from app.core.logging_utils import logger

VOLCAR_CADA_SEGUNDOS = 300.0

_lock = threading.Lock()
_pendientes: Counter = Counter()  # (día, método, ruta) → veces, sin escribir
_parar = threading.Event()
_hilo: list[Optional[threading.Thread]] = [None]

# Un renglón por día, método y ruta: si ya está, se le suma (SQLite y PostgreSQL).
_SUMAR = text(
    "INSERT INTO uso_rutas (fecha, metodo, ruta, veces) "
    "VALUES (:fecha, :metodo, :ruta, :veces) "
    "ON CONFLICT (fecha, metodo, ruta) DO UPDATE SET veces = uso_rutas.veces + excluded.veces"
)


def _hoy() -> date:
    from app.core.tz import ahora_bogota

    return ahora_bogota().date()


def plantilla_de(request: Any) -> Optional[str]:
    """La plantilla de la ruta que atendió la petición, o None si no fue una ruta del API."""
    ruta = request.scope.get("route")
    return ruta.path if isinstance(ruta, APIRoute) else None


def anotar(metodo: str, ruta: str, dia: Optional[date] = None) -> None:
    """Suma una llamada en memoria. Un HEAD es la misma ruta que su GET."""
    metodo = (metodo or "").upper()
    if metodo == "HEAD":
        metodo = "GET"
    with _lock:
        _pendientes[(dia or _hoy(), metodo, ruta)] += 1


def anotar_peticion(request: Any) -> None:
    """Lo que llama el cronómetro de las peticiones después de contestar."""
    ruta = plantilla_de(request)
    if ruta is not None:
        anotar(request.method, ruta)


def pendiente() -> dict[tuple[date, str, str], int]:
    """Lo contado que todavía no está en la base (para las pruebas y el diagnóstico)."""
    with _lock:
        return dict(_pendientes)


def volcar(fabrica_de_sesiones: Optional[Callable] = None) -> int:
    """Escribe en `uso_rutas` lo contado en memoria. Devuelve cuántas llamadas escribió.

    Si la base falla, lo contado vuelve a la memoria y se dice en el registro: una falla
    de la base no borra cuentas, y nunca le llega a una pantalla."""
    with _lock:
        lote = dict(_pendientes)
        _pendientes.clear()
    if not lote:
        return 0
    try:
        if fabrica_de_sesiones is None:
            from app.database import SessionLocal as fabrica_de_sesiones
        db = fabrica_de_sesiones()
        try:
            db.execute(
                _SUMAR,
                [
                    {"fecha": dia.isoformat(), "metodo": metodo, "ruta": ruta, "veces": veces}
                    for (dia, metodo, ruta), veces in lote.items()
                ],
            )
            db.commit()
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — la cuenta vuelve a la memoria, no se pierde
        with _lock:
            _pendientes.update(lote)
        logger.warning(
            f"[USO-RUTAS] No se pudo guardar el uso de las rutas: {type(e).__name__}: {e}"
        )
        return 0
    return sum(lote.values())


def _cada_tanto(fabrica_de_sesiones: Optional[Callable]) -> None:
    while not _parar.wait(VOLCAR_CADA_SEGUNDOS):
        volcar(fabrica_de_sesiones)


def arrancar(fabrica_de_sesiones: Optional[Callable] = None) -> None:
    """Enciende el hilo que escribe cada tanto. Lo llama el arranque del motor."""
    hilo = _hilo[0]
    if hilo is not None and hilo.is_alive():
        return
    _parar.clear()
    _hilo[0] = threading.Thread(
        target=_cada_tanto, args=(fabrica_de_sesiones,), name="uso-rutas", daemon=True
    )
    _hilo[0].start()


def detener(fabrica_de_sesiones: Optional[Callable] = None) -> int:
    """Apaga el hilo y escribe lo que falte. Lo llama el cierre del motor."""
    _parar.set()
    hilo = _hilo[0]
    if hilo is not None:
        hilo.join(timeout=10)
    _hilo[0] = None
    return volcar(fabrica_de_sesiones)
