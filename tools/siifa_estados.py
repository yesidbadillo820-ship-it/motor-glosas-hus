#!/usr/bin/env python3
"""siifa_estados.py — Qué quiere decir cada estado del reporte del cargue de SIIFA.

POR QUÉ EXISTE (07-12-2026). El reporte que deja el bot de cargue
(`responder_glosas_siifa.py`) lo leen cuatro herramientas: el propio bot, para
no mandar dos veces; el verificador; el corrector de rechazadas y el informe
del cargue. Cada una tenía escrito por su lado qué estados cuentan como
«cargada», y no decían lo mismo: con el reporte real del ISABU de ese día, dos
contaban 1.532 cargadas y dos 1.531. Aquí queda en un solo sitio, y las cuatro
lo leen de aquí.

LOS ESTADOS

  OK                  La respuesta entró a SIIFA en esa corrida.
  YA_OK_PREVIO        No se mandó: el bot ya la había cargado en una corrida
                      anterior.
  YA_TENIA_RESPUESTA  SIIFA la rechazó porque ese seguimiento ya tiene una
                      respuesta, y no deja cambiarla. No se mandó nada nuevo.
  ERROR               No entró. Se puede reintentar.

LO QUE NO SE SABE DE «YA_TENIA_RESPUESTA». SIIFA contesta «ya tiene un registro
previo de respuesta y no se puede modificar». Eso dice que hay UNA respuesta,
no que sea la del archivo que se estaba cargando. En el cargue del ISABU del
07-12-2026 pasó cuatro veces en 54.000 respuestas, en los mismos minutos en que
SIIFA se quedó sin conexiones a su base de datos: lo más probable es que la
respuesta haya entrado sin que SIIFA alcanzara a confirmarlo, que el bot la haya
mandado de nuevo y que ahí SIIFA contestara que ya la tenía. Así pasó en Socorro
el 18 y 19-08-2026 con 756, y al verificar SIIFA las tenía todas. Pero también
puede ser que alguien la haya respondido a mano con otro texto. Por eso no se
anota como OK, y es justo la que hay que verificar
(`siifa_verificar_cargue.py --solo-ya-tenian`).

Hasta ese día el bot la anotaba como ERROR. Como reintentar no sirve, salía
como error en cada reintento, aunque no hubiera nada que hacer. Esos renglones
viejos se reconocen por el mensaje de SIIFA.

Este archivo no importa nada de fuera: lo usan también herramientas que solo
leen archivos y no necesitan conectarse a SIIFA.
"""

from __future__ import annotations

OK = "OK"
YA_OK_PREVIO = "YA_OK_PREVIO"
YA_TENIA_RESPUESTA = "YA_TENIA_RESPUESTA"
ERROR = "ERROR"

# Lo que el bot cargó: se sabe que la respuesta que está en SIIFA es la suya.
# YA_OK_PREVIO es lo que una corrida saltó porque venía cargado de otra
# anterior: sigue cargado. Cuando solo contaba el OK, relanzar con el reporte de
# la corrida que lo había saltado lo mandaba de nuevo. Comprobado con el reporte
# real del ISABU del 07-12-2026 (1.532 renglones): el bot habría saltado 1.531 y
# mandado otra vez la del piloto.
CARGADAS = frozenset({OK, YA_OK_PREVIO})

# Con estas palabras lo dice SIIFA, en una glosa y en una devolución.
_YA_TIENE = "ya tiene un registro previo"


def _limpio(valor: object) -> str:
    return str(valor or "").strip()


def dice_que_ya_tenia_respuesta(mensaje: object) -> bool:
    """Si ese mensaje de SIIFA es el rechazo por tener ya una respuesta."""
    return _YA_TIENE in _limpio(mensaje).lower()


def cargada(estado: object) -> bool:
    """Si ese renglón del reporte dice que el bot cargó la respuesta."""
    return _limpio(estado).upper() in CARGADAS


def ya_tenia_respuesta(estado: object, detalle: object) -> bool:
    """Si ese renglón dice que SIIFA ya tenía una respuesta para el seguimiento.

    Vale el estado nuevo y el renglón viejo: ERROR con el mensaje de SIIFA.
    """
    estado = _limpio(estado).upper()
    return estado == YA_TENIA_RESPUESTA or (
        estado == ERROR and dice_que_ya_tenia_respuesta(detalle)
    )


def tiene_respuesta_en_siifa(estado: object, detalle: object) -> bool:
    """Si ese seguimiento ya tiene respuesta en SIIFA, sea la del bot o no.

    Es lo que no se manda otra vez ni se arma para corregir, y lo que se
    verifica.
    """
    return cargada(estado) or ya_tenia_respuesta(estado, detalle)
