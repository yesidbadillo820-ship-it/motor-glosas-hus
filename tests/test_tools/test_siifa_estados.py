"""Los estados del reporte del cargue de SIIFA, y quién cuenta qué.

El reporte lo leen cuatro herramientas: el bot (para no mandar dos veces), el
verificador, el corrector y el informe. El 07-12-2026 se vio que no contaban
lo mismo: con el reporte real del ISABU, dos contaban 1.532 cargadas y dos
1.531. Aquí queda escrito, en un solo sitio, qué quiere decir cada estado.

El estado de este archivo es el de lo que SIIFA rechaza con «ya tiene un
registro previo de respuesta y no se puede modificar». Ese día pasó cuatro
veces en el cargue del ISABU (una glosa y tres devoluciones). El bot lo
anotaba como ERROR, y en cada reintento volvía a salir como error, aunque no
había nada que hacer.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import siifa_estados as est  # noqa: E402

# Los dos mensajes, tal como los escribió el bot el 07-12-2026 (ISABU): el de
# la glosa 26718769 y el de las devoluciones 16093708, 17769641 y 14028195.
RECHAZO_GLOSA = (
    "HTTP 400: Errores de validación — [{'field': 'IdSeguimientoFacturaGlosa', 'error': "
    "'El seguimiento de factura con glosa especificado ya tiene un registro previo de "
    "respuesta y no se puede modificar.'}]"
)
RECHAZO_DEVOLUCION = (
    "HTTP 400: Se produjeron uno o más errores de validación. — "
    "{'IdSeguimientoFacturaDevolucion': ['El seguimiento de factura con devolución "
    "especificado ya tiene un registro previo de respuesta y no se puede modificar.']}"
)
# El otro error de ese día: este sí no había entrado, y al reintentar entró.
SIN_CONEXIONES = (
    "HTTP 500: Timeout expired.  The timeout period elapsed prior to obtaining a connection "
    "from the pool.  This may have occurred because all pooled connections were in use and "
    "max pool size was reached."
)


@pytest.mark.parametrize("mensaje", [RECHAZO_GLOSA, RECHAZO_DEVOLUCION])
def test_el_rechazo_por_registro_previo_se_reconoce_en_los_dos_mensajes(mensaje):
    assert est.dice_que_ya_tenia_respuesta(mensaje)
    assert est.dice_que_ya_tenia_respuesta(mensaje.upper())


@pytest.mark.parametrize(
    "mensaje",
    [
        SIN_CONEXIONES,
        "HTTP 0: No hubo respuesta de SIIFA tras 3 intentos.",
        "HTTP 400: el código no existe, no está activo o no pertenece al grupo RESPUESTA",
        "HTTP 400: La fecha de respuesta no puede ser superior a la fecha actual",
        "",
        None,
    ],
)
def test_ningun_otro_error_se_confunde_con_ese(mensaje):
    assert not est.dice_que_ya_tenia_respuesta(mensaje)


def test_un_renglon_con_el_estado_nuevo_ya_tenia_respuesta():
    assert est.ya_tenia_respuesta("YA_TENIA_RESPUESTA", "")
    assert est.ya_tenia_respuesta(" ya_tenia_respuesta ", None)


def test_un_renglon_viejo_con_error_y_ese_mensaje_tambien():
    """Así lo anotaba el bot hasta el 07-12-2026. Lo que dijo SIIFA ese día
    sigue siendo cierto: una respuesta registrada no se borra."""
    assert est.ya_tenia_respuesta("ERROR", RECHAZO_DEVOLUCION)
    assert est.ya_tenia_respuesta("ERROR", RECHAZO_GLOSA)


def test_un_error_de_verdad_no_cuenta_como_respondido():
    assert not est.ya_tenia_respuesta("ERROR", SIN_CONEXIONES)
    assert not est.ya_tenia_respuesta("ERROR", "")
    assert not est.ya_tenia_respuesta(None, None)


def test_lo_cargado_por_el_bot_no_es_lo_que_siifa_ya_tenia():
    """Son dos cosas distintas: de la primera se sabe que es la respuesta de
    este archivo; de la segunda, solo que SIIFA tiene alguna."""
    assert est.cargada("OK") and est.cargada("YA_OK_PREVIO") and est.cargada(" ok ")
    assert not est.cargada("YA_TENIA_RESPUESTA")
    assert not est.cargada("ERROR") and not est.cargada(None)
    assert not est.ya_tenia_respuesta("OK", RECHAZO_GLOSA)


def test_las_dos_tienen_respuesta_en_siifa_y_ninguna_se_manda_otra_vez():
    assert est.tiene_respuesta_en_siifa("OK", "")
    assert est.tiene_respuesta_en_siifa("YA_OK_PREVIO", "")
    assert est.tiene_respuesta_en_siifa("YA_TENIA_RESPUESTA", "")
    assert est.tiene_respuesta_en_siifa("ERROR", RECHAZO_DEVOLUCION)
    assert not est.tiene_respuesta_en_siifa("ERROR", SIN_CONEXIONES)
