"""Los estados del trabajo del agente y las transiciones válidas (sección 5.2 del prompt
maestro, 17-12-2026).

Es el estado del TRABAJO, en la tabla `agente_trabajos`. El de la glosa sigue en
`historial` y el agente nunca lo deja RESPONDIDA ni ENVIADA.

Una transición que no está en `TRANSICIONES` lanza `TransicionInvalida`. Las que solo
puede hacer una persona (aprobar, rechazar, radicar con aprobación) piden
`por_humano=True`: el agente solo no las alcanza nunca.

Lo propuso Claude: desde ESPERANDO_DATOS el trabajo puede volver a PLANIFICANDO cuando
el auditor aporta lo que faltaba (la ruta `responder-faltantes` de la Fase 3), o
terminar en OMITIDO; el prompt no decía cómo salía de ese estado.

Lo propuso Claude (Fase 4): entre ESPERANDO_APROBACION y LISTO_PARA_RADICAR el trabajo va
y viene según lo que encuentre «preparar radicación» (`app/services/agente/radicacion.py`):
LISTO cuando la lista de chequeo pasa entera, de vuelta a ESPERANDO si un cambio posterior
del escrito la rompe. El prompt solo dejaba llegar a LISTO desde VERIFICANDO, y el paquete
se prepara después, cuando la persona lo pide. Ninguno de los dos estados radica nada.
"""

from __future__ import annotations

from enum import Enum


class EstadoTrabajo(str, Enum):
    RECIBIDO = "RECIBIDO"
    VALIDANDO = "VALIDANDO"
    PLANIFICANDO = "PLANIFICANDO"
    RECOPILANDO = "RECOPILANDO"
    ANALIZANDO = "ANALIZANDO"
    REDACTANDO = "REDACTANDO"
    VERIFICANDO = "VERIFICANDO"
    ESPERANDO_DATOS = "ESPERANDO_DATOS"
    ESPERANDO_APROBACION = "ESPERANDO_APROBACION"
    LISTO_PARA_RADICAR = "LISTO_PARA_RADICAR"
    APROBADO_PARA_RADICAR = "APROBADO_PARA_RADICAR"
    RADICADO = "RADICADO"
    OMITIDO = "OMITIDO"
    BLOQUEADO = "BLOQUEADO"
    ERROR = "ERROR"


E = EstadoTrabajo

#: Mientras el trabajo está en uno de estos, corre: tiene reclamada la glosa.
ACTIVOS = frozenset(
    {
        E.RECIBIDO,
        E.VALIDANDO,
        E.PLANIFICANDO,
        E.RECOPILANDO,
        E.ANALIZANDO,
        E.REDACTANDO,
        E.VERIFICANDO,
    }
)
#: De estos ya no sale.
FINALES = frozenset({E.RADICADO, E.OMITIDO, E.BLOQUEADO, E.ERROR})

TRANSICIONES: dict[EstadoTrabajo, frozenset[EstadoTrabajo]] = {
    E.RECIBIDO: frozenset({E.VALIDANDO}),
    E.VALIDANDO: frozenset({E.PLANIFICANDO, E.OMITIDO, E.BLOQUEADO}),
    E.PLANIFICANDO: frozenset({E.RECOPILANDO, E.ESPERANDO_DATOS}),
    E.RECOPILANDO: frozenset({E.ANALIZANDO, E.ESPERANDO_DATOS, E.BLOQUEADO}),
    E.ANALIZANDO: frozenset({E.REDACTANDO, E.ESPERANDO_DATOS, E.BLOQUEADO}),
    E.REDACTANDO: frozenset({E.VERIFICANDO, E.ESPERANDO_DATOS}),
    E.VERIFICANDO: frozenset(
        {E.ESPERANDO_APROBACION, E.ESPERANDO_DATOS, E.LISTO_PARA_RADICAR, E.BLOQUEADO}
    ),
    E.ESPERANDO_DATOS: frozenset({E.PLANIFICANDO, E.OMITIDO}),
    E.ESPERANDO_APROBACION: frozenset(
        {E.APROBADO_PARA_RADICAR, E.BLOQUEADO, E.OMITIDO, E.LISTO_PARA_RADICAR}
    ),
    E.LISTO_PARA_RADICAR: frozenset({E.APROBADO_PARA_RADICAR, E.BLOQUEADO, E.ESPERANDO_APROBACION}),
    E.APROBADO_PARA_RADICAR: frozenset({E.RADICADO, E.ERROR}),
}

#: Las que solo hace una persona (sección 5.2: «solo por acción humana»).
SOLO_POR_HUMANO = frozenset(
    {
        (E.ESPERANDO_APROBACION, E.APROBADO_PARA_RADICAR),
        (E.ESPERANDO_APROBACION, E.BLOQUEADO),
        (E.ESPERANDO_APROBACION, E.OMITIDO),
        (E.LISTO_PARA_RADICAR, E.APROBADO_PARA_RADICAR),
        (E.LISTO_PARA_RADICAR, E.BLOQUEADO),
        (E.APROBADO_PARA_RADICAR, E.RADICADO),
        (E.APROBADO_PARA_RADICAR, E.ERROR),
    }
)


class TransicionInvalida(ValueError):
    """Un cambio de estado que el trabajo no puede hacer."""


def permitidas(actual: EstadoTrabajo) -> frozenset[EstadoTrabajo]:
    """A dónde puede pasar un trabajo desde `actual`. Cualquier estado que no es final
    puede pasar además a ERROR o a BLOQUEADO (sección 5.2)."""
    actual = EstadoTrabajo(actual)
    if actual in FINALES:
        return frozenset()
    return TRANSICIONES.get(actual, frozenset()) | {E.ERROR, E.BLOQUEADO}


def transicion(actual, nuevo, *, por_humano: bool = False) -> EstadoTrabajo:
    """Valida el paso de `actual` a `nuevo` y devuelve `nuevo`, o lanza
    `TransicionInvalida` con el motivo en palabras."""
    actual = EstadoTrabajo(actual)
    nuevo = EstadoTrabajo(nuevo)
    if nuevo not in permitidas(actual):
        raise TransicionInvalida(f"Un trabajo en {actual.value} no puede pasar a {nuevo.value}.")
    if (actual, nuevo) in SOLO_POR_HUMANO and not por_humano:
        raise TransicionInvalida(
            f"De {actual.value} a {nuevo.value} solo pasa una persona, no el agente."
        )
    return nuevo
