"""Las normas del HUS que cita el escrito de quemados, en la biblioteca del motor
(24-11-2026).

La HUS0000574344 (PROTEGER) salió con 57 % de confianza y «piloto automático:
intervenir antes de enviar», porque el control de citas marcaba «sin verificar» el
Acuerdo 03 de 2018, la Resolución 283 de 2026 y el Decreto 887 de 2001, y decía que
de la Resolución 054 de 2026 no tenía ningún artículo. Se leyeron completas ese día,
de los escaneos firmados que subió Yesid, y se cargaron con su texto.
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import verificar_citas
from app.services.normativa_completa import _TODAS_LAS_NORMAS
from app.services.soat_pleno_reconocido import escrito_de_quemados

GLOSA = (
    "TA0101 - El cargo por estancias u observación de urgencias - LA MISMA GLOSA EN 3 "
    "RENGLONES DE LA FACTURA: CUPS 106M02 INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO "
    "PEDIÁTRICO PACIENTE QUEMADO ($ 1.012.500) - Valor objetado: $ 1.012.500 - TA0101= SE "
    "OBJTETA MAYOR VALOR COBRADO ESTANCIA INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO "
    "PEDIATRICO ; IPS FACTURA 3 DIAS $ 4.661.400 , ( IPS NO RED SIN LEGALIZACION DE SERVICIOS "
    "CONTRADOS) EL VALOR SE RECONOCERA DE ACUERDO AL MANUAL TARIFARIO UVB PLENO POR VALOR DE $ "
    "1.216.300 SE GLOSA LA DIFERENCIA $ 1.012.500"
)

DEL_HUS = ("ACUERDO", "RESOLUCION 054", "RESOLUCION 283", "DECRETO 887")


def _problemas(texto: str) -> list[dict]:
    return verificar_citas(texto).get("issues") or []


def test_el_escrito_de_quemados_sale_con_todas_sus_citas_verificadas():
    r = escrito_de_quemados(
        GLOSA,
        codigo="TA0101",
        entidad="PROTEGER EPS S.A.S.",
        valor_objetado="$ 1.012.500",
        anio=2026,
    )
    assert r, "el escrito de quemados no se armó"
    resultado = verificar_citas(r["argumento"])
    assert resultado.get("issues") in (None, []), resultado.get("issues")
    assert resultado["ok"] == resultado["total_citas"] > 0


@pytest.mark.parametrize("cita", ["Acuerdo 03 de 2018", "Acuerdo 003 de 2018"])
def test_el_acuerdo_se_reconoce_con_03_y_con_003(cita):
    tipos = {
        i["tipo"] for i in _problemas(f"Según el artículo 4 del {cita}, las tarifas se ajustan.")
    }
    assert not tipos & {"NORMA_SIN_VERIFICAR", "NORMA_INEXISTENTE", "ARTICULO_NO_VERIFICABLE"}


def test_un_articulo_que_no_tiene_el_acuerdo_se_dice():
    tipos = {i["tipo"] for i in _problemas("El artículo 12 del Acuerdo 03 de 2018 lo dispone.")}
    assert tipos & {
        "ARTICULO_FUERA_DE_NORMA",
        "ARTICULO_INEXISTENTE",
        "ARTICULO_INEXISTENTE_COMO_SUSTENTO",
    }


def test_la_054_termina_en_el_41():
    tipos = {i["tipo"] for i in _problemas("El artículo 45 de la Resolución 054 de 2026 lo dice.")}
    assert tipos & {"ARTICULO_INEXISTENTE", "ARTICULO_INEXISTENTE_COMO_SUSTENTO"}


def test_los_textos_son_los_del_acto():
    acuerdo = _TODAS_LAS_NORMAS["ACUERDO 003 DE 2018"]["articulos"]
    assert "vigente, más el 15%" in acuerdo["1"]["texto"]
    assert "a excepción de las tarifas de medicamentos, dispositivos" in acuerdo["4"]["texto"]
    assert len(acuerdo) == 8 and _TODAS_LAS_NORMAS["ACUERDO 003 DE 2018"]["ultimo_articulo"] == 8
    for clave, art in (("RESOLUCION 054 DE 2026", "38"), ("RESOLUCION 283 DE 2026", "37")):
        assert (
            "Acuerdo de Junta Directiva No. 003 de 2018"
            in _TODAS_LAS_NORMAS[clave]["articulos"][art]["texto"]
        )
    # 01-12-2026 (Fase 0, MG-36): el art. 1 del Decreto 887 es ahora el del decreto,
    # cotejado letra por letra; como lo transcribe el Acuerdo 003 de 2018 del HUS
    # («sólo se utilizarán como tarifas de referencia») queda en las notas.
    d887 = _TODAS_LAS_NORMAS["DECRETO 887 DE 2001"]
    assert (
        "se tendrán como referencia las establecidas en el Decreto 2423 de 1996"
        in d887["articulos"]["1"]["texto"]
    )
    assert "sólo se utilizarán como tarifas de referencia" in d887["notas"]


def test_cada_una_dice_de_donde_salio():
    for clave in (
        "ACUERDO 003 DE 2018",
        "RESOLUCION 054 DE 2026",
        "RESOLUCION 283 DE 2026",
        "DECRETO 887 DE 2001",
    ):
        assert "24-11-2026" in _TODAS_LAS_NORMAS[clave]["verificada"], clave
