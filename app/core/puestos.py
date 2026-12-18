"""Cuántas peticiones atiende el motor a la vez (18-12-2026).

El motor corre en un solo proceso (`tools/servidor_motor_local.cmd`). Lo que no es de
la IA (las consultas a la base, los archivos de la página) lo atiende en hilos aparte,
y anyio trae 40 de esos hilos —40 «puestos»—. El 18-12-2026, a las 9:22 y a las 10:38,
los 40 se quedaron esperando conexiones a la base (eran 15, ver `app/database.py`) y
detrás de ellos hicieron fila hasta la página misma («GET /» tardó 63 s) y la pregunta
de la versión (70 s), que no tocan la base.

Ahora son 100 puestos y 40 conexiones: aunque las 40 conexiones estén ocupadas, quedan
60 puestos para la página, sus archivos y lo que no necesita la base. Se puede cambiar
con MOTOR_PUESTOS, sin tocar el código.
"""

from __future__ import annotations

import os

#: Los puestos por defecto. Cada uno es un hilo que solo existe mientras se usa.
PUESTOS = 100
#: Menos que esto no se acepta en MOTOR_PUESTOS: sería volver al atasco.
MINIMO = 40


def cuantos_puestos() -> int:
    pedido = (os.getenv("MOTOR_PUESTOS") or "").strip()
    if pedido.isdigit() and int(pedido) >= MINIMO:
        return int(pedido)
    return PUESTOS


def abrir_puestos() -> int:
    """Pone los puestos en el limitador de hilos de anyio (el que usan las rutas que no
    son `async` y los archivos de /static/). Tiene que correr dentro del bucle del motor:
    se llama al arrancar (`app/arranque/ciclo.py`). Nunca baja lo que ya había."""
    import anyio.to_thread

    limitador = anyio.to_thread.current_default_thread_limiter()
    queridos = cuantos_puestos()
    if limitador.total_tokens < queridos:
        limitador.total_tokens = queridos
    return int(limitador.total_tokens)
