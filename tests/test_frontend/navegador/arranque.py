"""Cómo abren su puerto los motores de prueba de `navegador/` (04-12-2026).

El puerto 0 quiere decir «escoge tú uno libre». El sistema lo escoge en el mismo
instante en que el motor lo abre, y aquí se escribe el que fue en `puerto.txt`,
junto a la base, para que la prueba sepa a dónde pedirle la pantalla.

Antes la prueba apartaba un puerto y lo soltaba antes de arrancar el motor:
entre soltarlo y que el motor lo tomara, otro programa podía quedarse con él y
la prueba caía sin tener nada roto.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import uvicorn


def servir(app, carpeta: Path, puerto: int) -> None:
    """Levanta el motor y deja el puerto que quedó en `carpeta/puerto.txt`."""
    servidor = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="warning")
    )

    def _escribir_el_puerto() -> None:
        while not servidor.started:
            time.sleep(0.05)
        (carpeta / "puerto.txt").write_text(
            str(servidor.servers[0].sockets[0].getsockname()[1]), encoding="utf-8"
        )

    threading.Thread(target=_escribir_el_puerto, name="puerto-del-motor", daemon=True).start()
    servidor.run()
