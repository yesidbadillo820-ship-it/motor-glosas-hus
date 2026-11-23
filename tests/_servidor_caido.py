"""El servidor del hospital sin contestar, como el 18-11-2026 en el PC del motor.

Ese día el PC perdió la entrada a `\\\\Prime` y Windows le contestaba «El nombre
de la cuenta destino es incorrecto» (error 1396) a todo lo que el motor pedía de
allá. Aquí está ese error, tal como lo arma Python en Windows, y la forma de
ponerlo en una carpeta de mentira. Lo usan las pruebas que cuidan que cada
pantalla lo diga en claro (no es un archivo de pruebas: no empieza por `test_`).
"""

from __future__ import annotations

import builtins
import io
import os

MENSAJE = "El nombre de la cuenta destino es incorrecto"
SERVIDOR = "\\\\Prime\\radicacion_2026\\"


def error_de_windows(
    ruta, codigo: int = 1396, mensaje: str = MENSAJE, clase=OSError, errno: int = 22
) -> OSError:
    """El error como llega en Windows: un `winerror` que no es de «no existe»
    sale como OSError con errno 22, y su texto trae el código y la ruta."""
    e = clase(errno, mensaje, str(ruta))
    e.winerror = codigo
    return e


def tumbar_el_servidor(monkeypatch, raiz, **como) -> None:
    """Desde aquí, todo lo que se pregunte de `raiz` contesta el error de Windows.
    Lo demás del disco sigue igual."""
    real_stat, real_scandir, real_listdir, real_open = os.stat, os.scandir, os.listdir, io.open
    prefijo = str(raiz)

    def es_de_alla(ruta) -> bool:
        try:
            return os.fspath(ruta).startswith(prefijo)
        except TypeError:  # un descriptor de archivo, o una ruta en bytes
            return False

    def stat(ruta, *a, **k):
        if es_de_alla(ruta):
            raise error_de_windows(ruta, **como)
        return real_stat(ruta, *a, **k)

    def scandir(ruta=".", *a, **k):
        if es_de_alla(ruta):
            raise error_de_windows(ruta, **como)
        return real_scandir(ruta, *a, **k)

    def listdir(ruta=".", *a, **k):
        if es_de_alla(ruta):
            raise error_de_windows(ruta, **como)
        return real_listdir(ruta, *a, **k)

    def abrir(ruta, *a, **k):
        if es_de_alla(ruta):
            raise error_de_windows(ruta, **como)
        return real_open(ruta, *a, **k)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(os, "scandir", scandir)
    monkeypatch.setattr(os, "listdir", listdir)
    # Abrir un archivo de allá tampoco se puede (`open`, `Path.read_bytes`, un ZIP).
    monkeypatch.setattr(io, "open", abrir)
    monkeypatch.setattr(builtins, "open", abrir)
