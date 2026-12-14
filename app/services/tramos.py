"""Lo común de las funciones partidas en tramos (Fase 2b de la auditoría del motor).

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función de más de 300 renglones. Una
función grande se parte en tramos con nombre, movidos tal cual, y queda como coordinador: lo que
se va sabiendo vive en un dict (`sabido`), cada tramo toma de ahí lo que pide (`_Entradas` y
`_tomar`) y lo que devuelve se guarda ahí (`_guardar`). Lo que algún camino no crea se pasa como
`_NO_EXISTE`, y el tramo lo borra al empezar, para que leerlo falle igual que antes. Los tramos
de adentro de un `try` corren con `_con_lo_que_alcance`, que guarda lo que alcanzaron a crear
aunque fallen a la mitad.

Nació en `glosa_service.py` (etapa 14 de la Fase 2 y parte 1 de la Fase 2b, del 10 al
11-12-2026) y pasó aquí, tal cual, para que lo usen también los demás archivos sin copiarlo.
`glosa_service.py` lo sigue ofreciendo con los mismos nombres.
"""

import asyncio
from typing import NamedTuple


#: Lo que `analizar` le pasa a una etapa cuando esa variable no existe en ese camino. La
#: etapa la borra antes de empezar, y leerla falla igual que antes (etapa 7).
_NO_EXISTE = object()


class _Entradas(NamedTuple):
    """Lo que una etapa de `GlosaService.analizar` toma de lo sabido (etapa 14 de la Fase 2).

    `nombre`: lo que siempre existe cuando la etapa corre; si faltara, revienta igual que
    antes reventaba leer una variable que no existía. `si_existe`: llega None cuando ese
    camino no lo creó (antes, `locals().get(n)`). `centinela`: llega `_NO_EXISTE` cuando ese
    camino no lo creó, y la etapa lo borra antes de empezar (antes, `locals().get(n,
    _NO_EXISTE)`).
    """

    nombre: tuple = ()
    si_existe: tuple = ()
    centinela: tuple = ()


def _tomar(sabido: dict, entradas: _Entradas) -> dict:
    """Los argumentos de una etapa, sacados de lo sabido según su `_Entradas`."""
    argumentos = {}
    for n in entradas.nombre:
        if n not in sabido:
            # El mismo error que daba `analizar` al leer una variable que ese camino no creó.
            raise UnboundLocalError(
                f"cannot access local variable '{n}' where it is not associated with a value"
            )
        argumentos[n] = sabido[n]
    for n in entradas.si_existe:
        argumentos[n] = sabido.get(n)
    for n in entradas.centinela:
        argumentos[n] = sabido.get(n, _NO_EXISTE)
    return argumentos


def _guardar(sabido: dict, salida: dict) -> None:
    """Deja en lo sabido lo que una etapa devolvió en un dict. Lo que vuelve como
    `_NO_EXISTE` no se guarda: ese camino no lo creó, y lo que ya se sabía queda igual."""
    sabido.update({n: v for n, v in salida.items() if v is not _NO_EXISTE})


def _guardar_campos(sabido: dict, resultado: object, campos: tuple) -> None:
    """Deja en lo sabido los campos de una etapa que devuelve un dataclass (etapas 1, 2, 3,
    4, 6 y 7), con el nombre que cada uno tenía dentro de `analizar`."""
    for campo, nombre in campos:
        sabido[nombre] = getattr(resultado, campo)


async def _con_lo_que_alcance(sabido: dict, tramo, data, entradas: _Entradas) -> None:
    """Corre un tramo de los que viven dentro de un `try` de su etapa (Fase 2b).

    Lo que el tramo alcanzó a crear se guarda en lo sabido aunque el tramo falle a la mitad,
    igual que cuando sus renglones estaban dentro del `try`: el manejador y lo que sigue ven
    lo mismo que antes. Después, el error sigue su camino.
    """
    parcial: dict = {}
    try:
        hecho = tramo(data, parcial, **_tomar(sabido, entradas))
        if asyncio.iscoroutine(hecho):
            await hecho
    finally:
        _guardar(sabido, parcial)
