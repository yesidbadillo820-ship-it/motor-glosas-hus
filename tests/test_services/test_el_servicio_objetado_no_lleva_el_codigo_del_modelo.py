"""«Servicio objetado» no lleva el código que le cuelga la IA (03-12-2026).

LO QUE PASÓ (HUS0000566818 de SALUD TOTAL, concepto 189; visto el 30-11-2026). El
recuadro decía «Servicio objetado: QUIRÚRGICA (DQX) – código 1065», y 1065 no es un
servicio: es la cantidad de renglones del grupo. «Analizar todos» le manda a la IA el
grupo como «LA MISMA GLOSA EN 1065 RENGLONES DE LA FACTURA: …», la IA tomó ese número
por un código y lo escribió en el nombre del servicio.

LA REGLA YA ESTABA ESCRITA en `_linea_servicio_determinista` (01-09-2026): el renglón lo
arma el motor, y la descripción de la IA, que es el último recurso, «nunca aporta el
código, porque el código no se lo pedimos a él». Faltaba cumplirla: el código que el
motor no comprobó contra el catálogo no se muestra.
"""

from __future__ import annotations

import pytest

from app.services.glosa_service import _linea_servicio_determinista

GRUPO = (
    "SO3401 - DESCRIPCION QUIRURGICA (DQX) - LA MISMA GLOSA EN 1065 RENGLONES DE LA FACTURA: "
    "CUPS FMQ943 DRENAJE ($ 45.000); y 1005 servicios más - Valor objetado: $ 160.869.440 - "
    "NO SE EVIDENCIA DESCRIPCION QUIRURGICA"
)


@pytest.mark.parametrize(
    "lo_que_escribio_la_ia, queda",
    [
        ("DESCRIPCIÓN QUIRÚRGICA (DQX) – código 1065", "DESCRIPCIÓN QUIRÚRGICA (DQX)"),
        ("QUIRÚRGICA (DQX) – código 1065", "QUIRÚRGICA (DQX)"),
        ("DESCRIPCIÓN QUIRÚRGICA (DQX) - CÓDIGO: 1065", "DESCRIPCIÓN QUIRÚRGICA (DQX)"),
        ("DESCRIPCIÓN QUIRÚRGICA (código 1065)", "DESCRIPCIÓN QUIRÚRGICA"),
        ("DESCRIPCIÓN QUIRÚRGICA, CÓD. 1065", "DESCRIPCIÓN QUIRÚRGICA"),
        ("CONSULTA DE URGENCIAS (CUPS 999999)", "CONSULTA DE URGENCIAS"),
        ("DRENAJE TUBULAR REF. 2230", "DRENAJE TUBULAR"),
    ],
)
@pytest.mark.parametrize("cups", ["", "1065"])
def test_el_codigo_que_puso_la_ia_no_sale(lo_que_escribio_la_ia, queda, cups):
    """Con CUPS vacío, o con uno que no está en el catálogo: en los dos casos el nombre lo
    da la IA, y el código no."""
    assert _linea_servicio_determinista(cups, lo_que_escribio_la_ia, GRUPO, "SO3401") == queda


@pytest.mark.parametrize(
    "nombre",
    [
        "DESCRIPCIÓN QUIRÚRGICA (DQX)",
        "ESTANCIA EN UNIDAD DE CUIDADO INTENSIVO",
        "MATERIAL DE OSTEOSÍNTESIS CON CÓDIGO PROPIO DEL HOSPITAL",
        "TOMOGRAFÍA DE ABDOMEN CON CONTRASTE",
    ],
)
def test_el_nombre_sin_codigo_queda_como_estaba(nombre):
    assert _linea_servicio_determinista("", nombre, GRUPO, "SO3401") == nombre


def test_el_codigo_que_el_motor_si_comprobo_sigue_saliendo():
    """El CUPS que está en el catálogo lo pone el motor, con su nombre oficial."""
    linea = _linea_servicio_determinista("890701", "CONSULTA – código 1065", GRUPO, "SO3401")
    assert linea.endswith("(CUPS 890701)")
    assert "1065" not in linea
