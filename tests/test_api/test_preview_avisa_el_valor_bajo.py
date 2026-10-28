"""«Lo que el motor leyó en la glosa» avisa del valor objetado que parece bajo.

Prueba a mano de Yesid del 28-10-2026, caso 2 (POLICÍA NACIONAL, CO0801): escribió
«$ 640.00» para una resonancia magnética de cerebro (CUPS 883101) y el motor leyó
$ 640. La lectura es defendible y no se cambia sola; pero un valor así de bajo
para ese servicio se avisa en la pantalla, comparándolo con la tarifa SOAT del
CUPS o con lo facturado si la glosa lo trae. El aviso no va en el papel.
"""

from __future__ import annotations

import pytest

from app.api import deps
from app.models.db import UsuarioRecord

GLOSA_2 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO EN "
    "EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.00"
)
# Las otras glosas de la misma prueba: ninguna tiene por qué avisar.
OTRAS = [
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800",
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000",
    "TA0201 - SE RATIFICA LA GLOSA: LA TARIFA APLICADA CORRESPONDE AL CONTRATO VIGENTE Y SE "
    "CITA A CONCILIACION - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor "
    "objetado: $ 9.800",
    "TA0201 - DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA "
    "PACTADA EN EL CONTRATO - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA "
    "- Valor objetado: $ 85.000",
    GLOSA_2.replace("$ 640.00", "$ 640.000"),
]


@pytest.fixture
def pedir(client):
    from app.main import app

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=993, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        yield lambda texto, eps="": client.post(
            "/analizar/preview", json={"texto": texto, "eps": eps}
        ).json()
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)


def test_caso_2_avisa_y_no_cambia_el_valor(pedir):
    d = pedir(GLOSA_2, "POLICIA NACIONAL")
    assert d["valor_objetado"] == 640, "el motor no cambia solo lo que se escribió"
    aviso = d["aviso_valor_objetado"]
    assert aviso.startswith("Revise el valor objetado: $ 640 parece bajo para ")
    assert "¿Quiso decir $ 640.000?" in aviso


@pytest.mark.parametrize("glosa", OTRAS)
def test_las_otras_glosas_no_avisan(pedir, glosa):
    assert pedir(glosa)["aviso_valor_objetado"] == ""


def test_con_lo_facturado_en_la_glosa_compara_contra_eso(pedir):
    d = pedir(
        "SO0801 - NO SE ANEXA EL RESULTADO - Valor facturado: $ 1.250.000 - Valor objetado: $ 1.250"
    )
    assert d["valor_facturado"] == 1_250_000
    assert "lo facturado" in d["aviso_valor_objetado"]
    assert "¿Quiso decir $ 1.250.000?" in d["aviso_valor_objetado"]


def test_en_una_glosa_de_tarifa_no_avisa(pedir):
    """P-133 (MG-16, 28-10-2026): en una TA lo objetado suele ser la diferencia de
    tarifa; un valor bajo no es señal de que falten los miles."""
    d = pedir(
        "TA0201 - DIFERENCIA DE TARIFA - Valor facturado: $ 1.250.000 - Valor objetado: $ 1.250"
    )
    assert not d["aviso_valor_objetado"]
