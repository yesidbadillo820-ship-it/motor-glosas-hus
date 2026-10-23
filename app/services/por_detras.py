"""Trabajos pesados que corren por detrás, sin una conexión abierta esperando.

POR QUÉ EXISTE (23-10-2026). El motor se ve desde afuera por un túnel de
Cloudflare, y el túnel corta a los 100 segundos cualquier petición que no haya
contestado («error 524»). Con la hoja de trabajo del 22-10 (11.239 renglones),
«Abrir mesa en pantalla» tarda 19,5 s en el contenedor de pruebas, pero en el
PC de cartera pasó de los 100 s y Yesid recibió el 524. El motor seguía
trabajando, pero la pantalla ya había perdido la respuesta.

Hacerlo más rápido no basta: un PC más lento o una hoja más grande lo vuelven a
pasar. Lo que se cambió es la forma de esperar. La pantalla manda el archivo y
el motor contesta al instante «empecé, este es el número del trabajo». El
trabajo corre aparte. La pantalla pregunta cada 2 segundos cómo va y, cuando
termina, baja la respuesta tal cual la habría recibido: la mesa, el Excel o el
mensaje de error. Ninguna conexión espera más de unos segundos.

Lo que se guarda vive en la memoria del motor: si el motor se reinicia, el
trabajo se pierde y la pantalla lo dice. Por eso `/sistema/ocupacion` cuenta los
trabajos en curso, y el autodespliegue no reinicia el motor mientras corre uno.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

# Cuántos trabajos pesados a la vez. Leer una hoja de 11.239 renglones ocupa
# un núcleo entero, y en Python los hilos no se reparten los núcleos: con más
# trabajos a la vez, todos tardan más.
MAX_EN_CURSO = 3
# Cuánto se guarda una respuesta después de terminar, por si la pantalla se
# demora en bajarla (una red lenta, un portátil que se suspendió).
SEGUNDOS_GUARDADA = 15 * 60
# Tope de memoria de las respuestas guardadas. La mesa del 22-10 son 41 MB.
MAX_BYTES_GUARDADOS = 400 * 1024 * 1024

EN_CURSO = "en_curso"
LISTO = "listo"


@dataclass
class Trabajo:
    id: str
    dueno: str
    metodo: str
    ruta: str
    inicio: float = field(default_factory=time.monotonic)
    fin: Optional[float] = None
    estado: str = EN_CURSO
    status: int = 0
    cabeceras: list[tuple[bytes, bytes]] = field(default_factory=list)
    cuerpo: bytes = b""

    def segundos(self) -> int:
        return int((self.fin or time.monotonic()) - self.inicio)


_cerrojo = threading.Lock()
_trabajos: dict[str, Trabajo] = {}


def _limpiar(ahora: float) -> None:
    """Olvida lo viejo y, si las respuestas guardadas pasan del tope, las más
    viejas primero. Lo que sigue corriendo nunca se toca. Con el cerrojo."""
    for tid in [t.id for t in _trabajos.values() if t.fin and ahora - t.fin > SEGUNDOS_GUARDADA]:
        del _trabajos[tid]
    terminados = sorted((t for t in _trabajos.values() if t.fin), key=lambda t: t.fin or 0)
    total = sum(len(t.cuerpo) for t in terminados)
    for t in terminados:
        if total <= MAX_BYTES_GUARDADOS:
            break
        total -= len(t.cuerpo)
        del _trabajos[t.id]


def nuevo(dueno: str, metodo: str, ruta: str) -> Optional[Trabajo]:
    """Anota un trabajo que empieza, o None si ya hay demasiados corriendo."""
    with _cerrojo:
        _limpiar(time.monotonic())
        if sum(1 for t in _trabajos.values() if t.estado == EN_CURSO) >= MAX_EN_CURSO:
            return None
        trabajo = Trabajo(id=uuid.uuid4().hex, dueno=dueno, metodo=metodo, ruta=ruta)
        _trabajos[trabajo.id] = trabajo
        return trabajo


def terminar(
    trabajo_id: str, status: int, cabeceras: list[tuple[bytes, bytes]], cuerpo: bytes
) -> None:
    """Guarda la respuesta del trabajo, tal cual la dio el motor."""
    with _cerrojo:
        trabajo = _trabajos.get(trabajo_id)
        if trabajo is None:
            return
        trabajo.status, trabajo.cabeceras, trabajo.cuerpo = status, cabeceras, cuerpo
        trabajo.fin = time.monotonic()
        trabajo.estado = LISTO
        _limpiar(trabajo.fin)


def consultar(trabajo_id: str, dueno: str) -> Optional[Trabajo]:
    """El trabajo, solo para quien lo pidió. Para cualquier otro, no existe."""
    with _cerrojo:
        trabajo = _trabajos.get(trabajo_id)
        return trabajo if trabajo is not None and trabajo.dueno == dueno else None


def en_curso() -> int:
    with _cerrojo:
        return sum(1 for t in _trabajos.values() if t.estado == EN_CURSO)


def reiniciar_para_pruebas() -> None:
    with _cerrojo:
        _trabajos.clear()
