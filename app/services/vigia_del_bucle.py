"""Vigía del bucle del motor: si se traba, deja dicho dónde y se reinicia.

14-10-2026. Yesid: «ES LO QUE DIGO QUE LA PAGINA SE ME ESTA CAYENDO A CADA
RATO». Ese día, a las 4:57 p. m., Cloudflare contestaba 502: el motor tenía
el puerto 8080 abierto pero no aceptaba ni una conexión (ni /health), con 3 MB
de memoria. El bucle que atiende TODAS las peticiones estaba parado. La página
quedó caída hasta que se cerró el motor a mano, y nada decía qué lo había
parado: ni el registro ni el vigilante, que solo revive al motor cuando el
proceso termina, no cuando se traba.

El vigía hace dos cosas:

- Cada 5 s el bucle se reporta. Si pasan 90 s sin reporte, Python mismo
  (`faulthandler`, que trabaja aunque el código esté atascado dentro de una
  expresión regular o de una lectura de red) escribe en
  `data/bucle_trabado.log` el renglón donde estaba parado cada hilo, y cierra
  el motor. El vigilante (`tools/servidor_motor_local.cmd`) lo vuelve a
  levantar en 5 s.
- Al arrancar, si quedó el registro de una trabada, lo guarda con la hora en
  el nombre (`bucle_trabado_AAAAMMDD_HHMMSS.log`) y lo anuncia en el registro
  del servidor. Así la próxima caída dice su causa en vez de adivinarla.

Por qué 90 s: Cloudflare corta a los 100 s cualquier petición que espera; a
los 90 s la página lleva minuto y medio sin atender a nadie, y lo que estuviera
en curso ya se perdió. Ninguna petición puede ocupar el bucle tanto tiempo:
lo largo (Excel, PDF, el índice de soportes) va en hilos aparte.

Solo corre en el servidor de verdad: no con DISABLE_SCHEDULERS (pruebas,
arneses, batería) ni con VIGIA_DEL_BUCLE=0.
"""

from __future__ import annotations

import asyncio
import faulthandler
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("motor_glosas")

LATIDO_S = 5.0
TRABADO_S = 90.0
ARCHIVO = Path(__file__).resolve().parents[2] / "data" / "bucle_trabado.log"

_estado: dict = {"archivo": None, "tarea": None}


def activo() -> bool:
    """El vigía solo cuida al servidor de verdad."""
    if os.getenv("VIGIA_DEL_BUCLE", "1").strip().lower() in ("0", "false", "no"):
        return False
    if os.getenv("DISABLE_SCHEDULERS", "").strip().lower() in ("1", "true", "yes"):
        return False
    return "pytest" not in sys.modules


def guardar_la_trabada_anterior(archivo: Path = ARCHIVO) -> Path | None:
    """Si el motor anterior se cerró trabado, aparta su registro con la hora."""
    try:
        if not archivo.exists() or archivo.stat().st_size == 0:
            return None
        hora = datetime.fromtimestamp(archivo.stat().st_mtime)
        destino = archivo.with_name(f"{archivo.stem}_{hora:%Y%m%d_%H%M%S}{archivo.suffix}")
        archivo.replace(destino)
    except OSError as e:
        logger.warning("[VIGIA] No se pudo apartar el registro de la trabada anterior: %s", e)
        return None
    logger.warning(
        "[VIGIA] El motor anterior se cerró porque estuvo trabado más de %d s (%s). "
        "El renglón donde estaba parado quedó en %s",
        int(TRABADO_S),
        f"{hora:%d-%m-%Y %H:%M:%S}",
        destino,
    )
    return destino


async def _latir(archivo, trabado_s: float, latido_s: float) -> None:
    # Cada latido vuelve a poner el plazo: si el bucle deja de latir, el
    # plazo se cumple y faulthandler escribe las pilas y cierra el proceso.
    while True:
        faulthandler.dump_traceback_later(trabado_s, repeat=False, file=archivo, exit=True)
        await asyncio.sleep(latido_s)


def arrancar(
    archivo: Path = ARCHIVO,
    trabado_s: float = TRABADO_S,
    latido_s: float = LATIDO_S,
    forzar: bool = False,
) -> bool:
    """Se llama desde el arranque del motor, con el bucle ya corriendo."""
    if not (forzar or activo()):
        return False
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        guardar_la_trabada_anterior(archivo)
        f = open(archivo, "a", encoding="utf-8")
        _estado["archivo"] = f
        _estado["tarea"] = asyncio.get_running_loop().create_task(
            _latir(f, trabado_s, latido_s), name="vigia_del_bucle"
        )
    except Exception as e:  # el vigía nunca impide que el motor arranque
        logger.warning("[VIGIA] No se pudo encender el vigía del bucle: %s", e)
        return False
    logger.info(
        "[VIGIA] Encendido: si el motor se traba %d s, deja dicho dónde en %s y se reinicia",
        int(trabado_s),
        archivo,
    )
    return True


def detener() -> None:
    """Al cerrar el motor: un cierre ordenado no es una trabada."""
    try:
        faulthandler.cancel_dump_traceback_later()
    except Exception:
        pass
    tarea = _estado.get("tarea")
    if tarea is not None:
        tarea.cancel()
    f = _estado.get("archivo")
    if f is not None:
        try:
            f.close()
        except Exception:
            pass
    _estado["tarea"] = None
    _estado["archivo"] = None
