"""Dónde se guarda el resultado de un análisis que corre en el fondo.

02-09-2026 — PRUEBA 2 (CL4506). El túnel corta toda respuesta a los 100 s y
el análisis de una glosa pesada tarda más. El motor terminaba el dictamen y lo
guardaba en el historial, pero la respuesta nunca llegaba al navegador: el
auditor veía «Error de conexión» y daba la prueba por caída. Para él, eso ES
una caída — con razón.

La solución no es acortar el trabajo ni mandarlo al Historial: es que ninguna
petición dure más que el túnel. El POST devuelve el trace_id de inmediato, el
análisis corre aparte, y la pantalla pregunta por el resultado con peticiones
cortas. Este módulo es la memoria entre las dos puntas.

Vive en memoria del proceso, como la cola de progreso: sobrevive lo que dura
el análisis, que es lo que hace falta. Si el motor se reinicia a mitad, el
resultado se pierde de aquí pero NO del historial, que sigue siendo la fuente.

05-10-2026 (factura HUS0000549506) — LO QUE TERMINÓ NO SE PIERDE CON UN
REINICIO. El autodespliegue reinició el servidor en pleno «Analizar todos» y
la pantalla no tenía cómo saber si el concepto que iba corriendo alcanzó a
terminar. Ahora el resultado terminado se guarda también en disco (en la
carpeta de datos del PC, como el historial; se borra a los 30 minutos), y la
pantalla repite solo lo que de verdad quedó a medias. Sin esto, repetirlo
podía dejar dos dictámenes del mismo concepto.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Optional

# 30 minutos alcanzan para que la pantalla lo recoja; un análisis nunca vive
# tanto. Y un tope de entradas para que un bot con miles de trace_id no coma
# memoria.
_TTL_SEGUNDOS = 30 * 60
_MAX_ENTRADAS = 500

_RESULTADOS: dict[str, dict[str, Any]] = {}
_CANDADO = threading.Lock()

# El número de análisis lo inventa la pantalla: solo letras, números, guiones.
_NOMBRE_SEGURO = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def _carpeta() -> Optional[Path]:
    """Dónde se guardan en disco los resultados terminados, o None (apagado).

    En las pruebas va apagado (tests/conftest.py): miles de análisis simulados
    no pueden ir a parar a la carpeta del PC.
    """
    if os.environ.get("RESULTADOS_ANALISIS_EN_DISCO", "1") == "0":
        return None
    propia = os.environ.get("RESULTADOS_ANALISIS_DIR")
    return (
        Path(propia)
        if propia
        else Path(__file__).resolve().parents[2] / "data" / "resultados_analisis"
    )


def _archivo(trace_id: str) -> Optional[Path]:
    carpeta = _carpeta()
    if carpeta is None or not _NOMBRE_SEGURO.match(trace_id or ""):
        return None
    return carpeta / f"{trace_id}.json"


def _guardar_en_disco(trace_id: str, entrada: dict[str, Any]) -> None:
    archivo = _archivo(trace_id)
    if archivo is None:
        return
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        temporal = archivo.with_suffix(".tmp")
        temporal.write_text(json.dumps(entrada, ensure_ascii=False, default=str), encoding="utf-8")
        temporal.replace(archivo)
    except Exception:  # noqa: BLE001 — sin disco, queda en memoria como antes
        pass
    _purgar_disco()


def _purgar_disco() -> None:
    """Borra lo vencido del disco, también los .tmp de una escritura fallida.

    Se llama al guardar, al consultar y cuando el autodespliegue pregunta si
    hay análisis corriendo (cada 5 minutos): así lo de más de 30 minutos se va
    aunque el motor esté quieto. Ahí hay dictámenes con datos del paciente.
    """
    carpeta = _carpeta()
    if carpeta is None or not carpeta.is_dir():
        return
    ahora = time.time()
    for viejo in list(carpeta.glob("*.json")) + list(carpeta.glob("*.tmp")):
        try:
            if ahora - viejo.stat().st_mtime > _TTL_SEGUNDOS:
                viejo.unlink()
        except OSError:
            pass


def _leer_de_disco(trace_id: str) -> Optional[dict[str, Any]]:
    _purgar_disco()
    archivo = _archivo(trace_id)
    if archivo is None or not archivo.exists():
        return None
    try:
        if time.time() - archivo.stat().st_mtime > _TTL_SEGUNDOS:
            return None
        return json.loads(archivo.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — un archivo dañado es un resultado que no está
        return None


def _purgar() -> None:
    """Saca lo vencido. Se llama con el candado tomado."""
    ahora = time.time()
    vencidos = [t for t, e in _RESULTADOS.items() if ahora - e["creado"] > _TTL_SEGUNDOS]
    for t in vencidos:
        _RESULTADOS.pop(t, None)
    if len(_RESULTADOS) > _MAX_ENTRADAS:
        # Los más viejos primero.
        for t, _ in sorted(_RESULTADOS.items(), key=lambda kv: kv[1]["creado"])[
            : len(_RESULTADOS) - _MAX_ENTRADAS
        ]:
            _RESULTADOS.pop(t, None)


def abrir(trace_id: str) -> None:
    """Registra que un análisis arrancó. Desde aquí «en_curso»."""
    with _CANDADO:
        _purgar()
        _RESULTADOS[trace_id] = {
            "estado": "en_curso",
            "creado": time.time(),
            "resultado": None,
            "glosa_id": None,
            "detail": None,
            "status": None,
        }


def cerrar_ok(trace_id: str, resultado: Any, glosa_id: Optional[int] = None) -> None:
    with _CANDADO:
        e = _RESULTADOS.get(trace_id)
        if e is None:
            e = {"creado": time.time()}
            _RESULTADOS[trace_id] = e
        e.update({"estado": "listo", "resultado": resultado, "glosa_id": glosa_id, "detail": None})
        copia = dict(e)
    _guardar_en_disco(trace_id, copia)


def cerrar_error(trace_id: str, detail: str, status: int = 500) -> None:
    with _CANDADO:
        e = _RESULTADOS.get(trace_id)
        if e is None:
            e = {"creado": time.time()}
            _RESULTADOS[trace_id] = e
        e.update({"estado": "error", "detail": (detail or "")[:500], "status": int(status)})


def consultar(trace_id: str) -> Optional[dict[str, Any]]:
    """Copia del estado, o None si nunca existió (o ya venció).

    Si no está en memoria —el motor se reinició— se busca el resultado
    terminado en disco.
    """
    with _CANDADO:
        _purgar()
        e = _RESULTADOS.get(trace_id)
        if e is not None:
            return dict(e)
    return _leer_de_disco(trace_id)


def en_curso() -> int:
    """Cuántos análisis están corriendo ahora mismo.

    Lo pregunta el autodespliegue antes de reiniciar el motor (05-10-2026): un
    análisis a medias se pierde con el reinicio, y con él lo que ya se gastó
    en la IA.
    """
    _purgar_disco()
    with _CANDADO:
        _purgar()
        return sum(1 for e in _RESULTADOS.values() if e.get("estado") == "en_curso")


def abrir_si_no_existe(trace_id: str) -> bool:
    """Registra el análisis si nadie lo registró antes; False si ya existía.

    Bajo el candado, de una vez: dos envíos con el mismo número no pueden
    arrancar dos análisis (ni en memoria, ni uno que ya terminó y está en
    disco tras un reinicio).
    """
    with _CANDADO:
        _purgar()
        if trace_id in _RESULTADOS:
            return False
    if _leer_de_disco(trace_id) is not None:
        return False
    with _CANDADO:
        if trace_id in _RESULTADOS:
            return False
        _RESULTADOS[trace_id] = {
            "estado": "en_curso",
            "creado": time.time(),
            "resultado": None,
            "glosa_id": None,
            "detail": None,
            "status": None,
        }
        return True


def _vaciar_para_pruebas() -> None:
    with _CANDADO:
        _RESULTADOS.clear()
