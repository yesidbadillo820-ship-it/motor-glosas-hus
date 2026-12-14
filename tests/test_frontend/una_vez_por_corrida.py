"""Que el navegador de una prueba corra UNA vez por corrida, aunque la batería
vaya repartida entre varios trabajadores.

Por qué existe (14-12-2026)
---------------------------
El verificador corre pytest con `-n auto`: varios trabajadores a la vez, y cada
uno recibe un pedazo de la batería. Las pruebas del navegador hacen el trabajo
pesado en una fixture de módulo: arrancan un motor de verdad y corren un guion
de Playwright en Chromium, y después varias pruebas leen lo que salió. Pero con
xdist una fixture de módulo se arma una vez **por trabajador**: si las pruebas
de un módulo caen en cuatro trabajadores, el motor y el Chromium arrancan cuatro
veces, al mismo tiempo, para sacar el mismo resultado.

El 10-12-2026, al correr solo el módulo de «la página se recarga sola» con
`-n 4`, quedaron cuatro `trabajo.js` y dos `recarga.js`, escritos con menos de
un minuto de diferencia. Ese mismo día el verificador dio ROJO dos veces por ese
módulo: una por «Target crashed» (Chromium sin memoria) y otra por una carrera
de tiempos con la máquina cargada.

Cómo se usa
-----------
Se le pone `@una_vez_por_corrida` a la fixture de módulo, debajo de
`@pytest.fixture`, sin cambiarle nada más::

    @pytest.fixture(scope="module")
    @una_vez_por_corrida
    def salida(motor_de_la_bandeja):
        return _guion_en_el_navegador(motor_de_la_bandeja, _GUION, "x.js")

Las fixtures que pide (aquí, el motor) no se piden de entrada: se piden en el
momento de correr. Así, solo arranca el motor el trabajador que de verdad corre
el navegador.

Cómo funciona
-------------
El primer trabajador que pide el resultado toma un candado de archivo en la
carpeta temporal de la corrida, que comparten todos los trabajadores. Corre el
navegador y guarda lo que salió en un JSON. Los demás esperan el candado y leen
ese JSON, sin arrancar motor ni navegador.

- Si el que corrió se saltó la prueba (no hay node, no hay Chromium), los demás
  se la saltan con el mismo motivo.
- Si falló, los demás fallan diciendo en qué trabajador falló y por qué. Es lo
  mismo que pasaría si todos hubieran corrido en un solo trabajador.
- Si el trabajador se muere a la mitad (por ejemplo, sin memoria), el sistema
  suelta el candado solo, y el siguiente corre el navegador.

Todos reciben lo mismo, también el que corrió: lo que sale del JSON. Por eso lo
que devuelve la fixture tiene que caber en un JSON (diccionarios, listas, texto,
números); una tupla llega como lista. Sin xdist (`-n 0`, `-p no:xdist`) no hay
candado, pero el resultado pasa igual por el JSON, para que la prueba vea lo
mismo en las dos formas de correr.

Cuándo NO se usa
----------------
Cuando las pruebas revisan lo que el navegador dejó en el motor o en otra
fixture de ese trabajador: un correo que llegó al buzón de mentiras o un archivo
en la carpeta del motor. Con el decorador, el trabajador que solo leyó el JSON
tendría su motor y su buzón vacíos. Esas fixtures se quedan como estaban; la
lista, con el porqué, está en `test_una_vez_por_corrida.py`.
"""

from __future__ import annotations

import contextlib
import hashlib
import inspect
import json
import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest


@contextlib.contextmanager
def _candado(ruta: Path) -> Iterator[None]:
    """Un solo dueño a la vez. Si el dueño se muere, el sistema suelta el candado."""
    fd = os.open(ruta, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if os.name == "nt":  # pragma: no cover - el PC de cartera (tools\VERIFICAR.cmd)
            import msvcrt

            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    # LK_LOCK reintenta 10 veces, una por segundo, y luego avisa
                    # con OSError: se sigue esperando.
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    continue
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _guardar(ruta: Path, datos: dict) -> None:
    """Escribe el JSON entero o nada: quien lo lea nunca ve un archivo a medias."""
    texto = json.dumps(datos, ensure_ascii=False)
    provisional = ruta.with_name(f"{ruta.name}.{os.getpid()}.tmp")
    provisional.write_text(texto, encoding="utf-8")
    os.replace(provisional, ruta)


def compartido(carpeta: Path, clave: str, quien: str, hacer: Callable[[], object]) -> object:
    """Corre `hacer` una sola vez por `carpeta` y `clave`, y reparte lo que dio.

    `carpeta` es la que comparten los trabajadores; `clave` dice qué resultado es
    (el módulo y la fixture); `quien` es el trabajador, para decirlo si falla.
    """
    nombre = hashlib.sha1(clave.encode("utf-8")).hexdigest()[:16]
    resultado = carpeta / f"una_vez_{nombre}.json"
    with _candado(carpeta / f"una_vez_{nombre}.lock"):
        if not resultado.is_file():
            try:
                _guardar(resultado, {"datos": hacer(), "clave": clave, "quien": quien})
            except pytest.skip.Exception as e:
                _guardar(resultado, {"salto": e.msg, "clave": clave, "quien": quien})
            except KeyboardInterrupt:
                raise
            except BaseException as e:
                falla = {"fallo": f"{type(e).__name__}: {e}", "clave": clave, "quien": quien}
                _guardar(resultado, falla)
                raise
        guardado = json.loads(resultado.read_text(encoding="utf-8"))
    if "salto" in guardado:
        pytest.skip(guardado["salto"])
    if "fallo" in guardado:
        pytest.fail(
            f"El navegador de {clave} corrió en el trabajador {guardado['quien']}, "
            f"para todos, y falló: {guardado['fallo']}",
            pytrace=False,
        )
    return guardado["datos"]


def una_vez_por_corrida(funcion: Callable[..., object]) -> Callable[..., object]:
    """Decorador para una fixture de módulo: corre una vez por corrida y se reparte.

    La fixture que queda solo pide `request`. Las que pedía la función original
    se piden por su nombre en el momento de correrla, y solo en el trabajador que
    la corre. La clave es el módulo y el nombre de la fixture.
    """
    if inspect.isgeneratorfunction(funcion):
        raise TypeError(
            f"{funcion.__name__}: una fixture con yield deja algo vivo en su trabajador "
            "(un motor, una carpeta) y eso no se puede repartir entre trabajadores"
        )
    nombres = list(inspect.signature(funcion).parameters)

    def fixture(request: pytest.FixtureRequest) -> object:
        def hacer() -> object:
            pedidas = {
                n: request if n == "request" else request.getfixturevalue(n) for n in nombres
            }
            return funcion(**pedidas)

        quien = os.environ.get("PYTEST_XDIST_WORKER")
        if not quien:
            return json.loads(json.dumps(hacer(), ensure_ascii=False))
        carpeta = request.getfixturevalue("tmp_path_factory").getbasetemp().parent
        return compartido(carpeta, f"{request.node.nodeid}::{request.fixturename}", quien, hacer)

    # Sin functools.wraps a propósito: pytest seguiría `__wrapped__` hasta la
    # función original y pediría el motor de entrada, en cada trabajador.
    fixture.__name__ = funcion.__name__
    fixture.__qualname__ = funcion.__qualname__
    fixture.__doc__ = funcion.__doc__
    fixture.__module__ = funcion.__module__
    return fixture
