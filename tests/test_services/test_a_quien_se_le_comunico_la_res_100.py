"""A quién le llegó el correo de la Resolución 100 de 2026 (03-11-2026).

Yesid subió el CORREO.pdf de la carpeta de la Res. 100. El correo de
contratacionsalud@hus.gov.co del 10-03-2026 (9:19 a. m.) va a una lista de
entidades: entre otras Nueva EPS, Compensar, la Policía, Positiva, el Ejército y
DMBUG, FOMAG/Fiduprevisora, Sanitas, Sumimedical, Comfaoriente, UISALUD, Salud
Total, Seguros Bolívar, la ADRES y Famisanar. No están COOSALUD ni Mutual Ser.

Desde el 03-11 el texto de la factura de compra vale para todas las entidades,
y decía a todas «LE FUE COMUNICADO A SU ENTIDAD POR CORREO ELECTRÓNICO EL 10 DE
MARZO DE 2026». A la que no lo recibió, eso es falso. El correo además es de la
Res. 100: no prueba nada de la 194.
"""

from __future__ import annotations

import pytest

from app.services import factura_de_compra as fc
from app.services import maos
from tests.test_services.test_la_factura_de_compra_en_el_lote import INSERTO, SERVICIO, _lote

LA_FRASE = "LE FUE COMUNICADO A SU ENTIDAD POR CORREO ELECTRÓNICO"


@pytest.mark.parametrize(
    "eps",
    [
        "NUEVA EPS",
        "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION",
        "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA",
        "POSITIVA COMPAÑIA DE SEGUROS",
        "SALUD TOTAL EPS",
    ],
)
def test_las_que_lo_recibieron(eps):
    assert maos.se_le_comunico(eps, maos.RES_100_2026)


@pytest.mark.parametrize("eps", ["COOSALUD EPS", "ASOCIACION MUTUAL SER", "EPS SURA"])
def test_las_que_no(eps):
    assert not maos.se_le_comunico(eps, maos.RES_100_2026)


def test_el_correo_no_prueba_nada_de_la_194():
    assert not maos.se_le_comunico("NUEVA EPS", maos.RES_194_2025)


def test_el_texto_de_factura_de_compra_solo_lo_dice_a_quien_lo_recibio():
    con = fc.respuesta_para_el_motor(_lote(INSERTO), fecha=SERVICIO, eps="NUEVA EPS")
    sin = fc.respuesta_para_el_motor(_lote(INSERTO), fecha=SERVICIO, eps="COOSALUD EPS")
    assert LA_FRASE in con["argumento"]
    assert LA_FRASE not in sin["argumento"]
    assert "ANEXO No. 9 DE LA RESOLUCIÓN NO. 100" in sin["argumento"]


def test_el_parrafo_del_anexo_9_tambien():
    assert "FUERON COMUNICADOS A SU ENTIDAD" in maos.defensa_para(
        "FMO01645", "2026-09-20", eps="NUEVA EPS"
    )
    assert "FUERON COMUNICADOS" not in maos.defensa_para(
        "FMO01645", "2026-09-20", eps="COOSALUD EPS"
    )
