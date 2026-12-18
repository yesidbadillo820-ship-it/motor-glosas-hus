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
# Y uno por persona. La revisión del 23-10 encontró que un doble clic, o dos
# botones seguidos, ocupaban los cupos de todos y abrían la mesa dos veces.
MAX_POR_USUARIO = 1
# Cuánto se guarda una respuesta después de terminar, por si la pantalla se
# demora en bajarla (una red lenta, un portátil que se suspendió).
SEGUNDOS_GUARDADA = 15 * 60
# Tope de memoria de las respuestas guardadas. La mesa del 22-10 son 41 MB.
MAX_BYTES_GUARDADOS = 400 * 1024 * 1024

EN_CURSO = "en_curso"
LISTO = "listo"

# La clave de idempotencia que se acepta (18-12-2026, Fase 7 del agente; sección 18 del
# prompt maestro): letras, números, guion y guion bajo, de 8 a 100 (un UUID sirve). La
# misma regla la usan la cabecera `Idempotency-Key` de las rutas del agente
# (`app/api/routers/agente_bandeja.py`) y la capa que las corre por detrás.
PATRON_DE_LA_CLAVE = r"^[A-Za-z0-9_-]{8,100}$"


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
    # La clave de idempotencia con que se pidió, si trajo una (Fase 7 del agente).
    clave: Optional[str] = None

    def segundos(self) -> int:
        return int((self.fin or time.monotonic()) - self.inicio)


class Ocupado(Exception):
    """No se puede empezar otro trabajo ahora. `status` es lo que contesta el
    motor: 409 si es la misma persona, 503 si es el motor entero."""

    def __init__(self, status: int, detalle: str) -> None:
        super().__init__(detalle)
        self.status = status


_cerrojo = threading.Lock()
_trabajos: dict[str, Trabajo] = {}


def _revisar_cupo(dueno: str) -> None:
    """Con el cerrojo."""
    corriendo = [t for t in _trabajos.values() if t.estado == EN_CURSO]
    suyos = [t for t in corriendo if t.dueno == dueno]
    if len(suyos) >= MAX_POR_USUARIO:
        raise Ocupado(
            409,
            f"Usted ya tiene un trabajo pesado corriendo (lleva {suyos[0].segundos()} s). "
            "Espere a que termine y vuelva a intentar.",
        )
    if len(corriendo) >= MAX_EN_CURSO:
        raise Ocupado(
            503,
            f"El motor ya está haciendo {MAX_EN_CURSO} trabajos pesados (hojas de trabajo "
            "grandes, actas o cruces de objeciones). Espere a que termine uno y vuelva a "
            "intentar.",
        )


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


def el_mismo_en_curso(dueno: str, metodo: str, ruta: str) -> Optional[Trabajo]:
    """El trabajo de esa persona que ya corre con el mismo método y la misma
    ruta, o None."""
    with _cerrojo:
        return next(
            (
                t
                for t in _trabajos.values()
                if t.estado == EN_CURSO
                and t.dueno == dueno
                and t.metodo == metodo
                and t.ruta == ruta
            ),
            None,
        )


def el_de_la_clave(dueno: str, metodo: str, ruta: str, clave: Optional[str]) -> Optional[Trabajo]:
    """El trabajo que esa persona ya pidió con la misma clave de idempotencia, por el
    mismo método y la misma ruta: el que sigue corriendo o el que ya terminó y todavía
    guarda su respuesta. None si no trae clave o si no hay ninguno (18-12-2026, Fase 7
    del agente: «repetir la misma petición devuelve el mismo trabajo, no crea otro»)."""
    if not clave:
        return None
    with _cerrojo:
        _limpiar(time.monotonic())
        return next(
            (
                t
                for t in _trabajos.values()
                if t.clave == clave and t.dueno == dueno and t.metodo == metodo and t.ruta == ruta
            ),
            None,
        )


def puede_empezar(dueno: str) -> None:
    """Revisa el cupo antes de recibir el archivo; lanza `Ocupado` si no hay."""
    with _cerrojo:
        _limpiar(time.monotonic())
        _revisar_cupo(dueno)


def nuevo(dueno: str, metodo: str, ruta: str, clave: Optional[str] = None) -> Trabajo:
    """Anota un trabajo que empieza; lanza `Ocupado` si no hay cupo. `clave` es la de
    idempotencia del pedido, si trajo una (`el_de_la_clave`)."""
    with _cerrojo:
        _limpiar(time.monotonic())
        _revisar_cupo(dueno)
        # Con guiones: así «Diagnóstico» agrupa /por-detras/{id} en una sola fila.
        trabajo = Trabajo(
            id=str(uuid.uuid4()), dueno=dueno, metodo=metodo, ruta=ruta, clave=clave or None
        )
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
        _limpiar(time.monotonic())
        trabajo = _trabajos.get(trabajo_id)
        return trabajo if trabajo is not None and trabajo.dueno == dueno else None


def en_curso() -> int:
    with _cerrojo:
        _limpiar(time.monotonic())
        return sum(1 for t in _trabajos.values() if t.estado == EN_CURSO)


def reiniciar_para_pruebas() -> None:
    with _cerrojo:
        _trabajos.clear()
