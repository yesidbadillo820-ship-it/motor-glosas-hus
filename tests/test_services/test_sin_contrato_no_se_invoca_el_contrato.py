"""Sin contrato, el escrito no invoca los principios del contrato.

27-10-2026. El párrafo fijo de una EPS sin ningún contrato decía «NO EXISTE
ACUERDO DE VOLUNTADES SUSCRITO CON LA ENTIDAD» y, en el mismo párrafo, que la
tarifa de la glosa «VULNERA EL PRINCIPIO PACTA SUNT SERVANDA (ART. 1602 DEL
CÓDIGO CIVIL) Y LA BUENA FE CONTRACTUAL (ART. 871…), Y REQUIERE ACUERDO
MODIFICATORIO». Los dos artículos parten de un contrato («Todo contrato
legalmente celebrado…», «Los contratos deberán celebrarse…»): el escrito se
contradecía. Yesid: «ayudame a corregir y dejar listo todos estos errores».

El texto nuevo no cita ninguna norma nueva (lo propuso Claude). Con contrato
vencido o vigente el párrafo sigue igual (P-59). MG-06 no cambia: la frase de
«tarifas propias» y la del SOAT supletorio se quedan.
"""

from __future__ import annotations

from datetime import date

PROHIBIDO_SIN_CONTRATO = (
    "PACTA SUNT SERVANDA",
    "1602",
    "871",
    "ACUERDO MODIFICATORIO",
    "EN EL ACUERDO",
    "CLÁUSULA",
)


def _parrafo(ficha, valor="$ 30.000", eps="SANITAS"):
    from app.services.glosa_service import _parrafo_tarifario_determinista

    return _parrafo_tarifario_determinista(
        "TA0801 EL VALOR UNITARIO SUPERA EL TOPE CONTRACTUAL",
        ficha,
        valor,
        eps=eps,
        fecha_hecho=date(2026, 9, 15),
        codigo="TA0801",
    )


def test_sin_contrato_el_parrafo_no_invoca_el_contrato():
    p = _parrafo({"numero": "SIN CONTRATO PACTADO", "tarifa": "SOAT PLENO"})
    assert "NO EXISTE ACUERDO DE VOLUNTADES" in p and "SIN DESCUENTO ALGUNO" in p
    for prohibido in PROHIBIDO_SIN_CONTRATO:
        assert prohibido not in p, prohibido
    assert "TOPE QUE ALEGA" in p and "NO ES OPONIBLE AL PRESTADOR" in p
    assert "DESGLOSE ARITMÉTICO DE LOS $ 30.000 OBJETADOS" in p
    assert p.endswith("TOPE QUE SE APLICA Y NORMA QUE LO SUSTENTA.")


def test_con_contrato_vencido_el_parrafo_sigue_igual():
    from app.services.glosa_service import _parrafo_tarifario_determinista

    ficha = {
        "numero": "CONTRATO CON VIGENCIA TERMINADA: 02-01-06-00077-2017",
        "_vigencia_vencida": True,
    }
    p = _parrafo_tarifario_determinista("TA0801 SUPERA EL TOPE CONTRACTUAL", ficha, "")
    assert "PACTA SUNT SERVANDA" in p and "ACUERDO MODIFICATORIO" in p


def test_con_contrato_vigente_el_parrafo_sigue_igual():
    from app.services.glosa_service import _parrafo_tarifario_determinista

    ficha = {"numero": "S-13-1-03-1-04958", "tarifa": "SOAT UVB -5%"}
    p = _parrafo_tarifario_determinista("TA0801 SUPERA EL TOPE CONTRACTUAL", ficha, "$ 10.000")
    assert "PACTA SUNT SERVANDA" in p
    assert "NORMA O CLÁUSULA QUE LO SUSTENTA" in p


def test_el_texto_fijo_de_tarifa_sin_contrato_no_invoca_el_contrato():
    from app.services.glosa_service import generar_texto_injustificada

    t = generar_texto_injustificada(
        "SANITAS", "TA0201", "$ 30.000", "TA0201 MAYOR VALOR COBRADO", fecha_hecho=date(2026, 9, 15)
    )
    assert "NO EXISTE CONTRATO PACTADO" in t
    for prohibido in ("PACTA SUNT SERVANDA", "1602", "871"):
        assert prohibido not in t, prohibido
    # MG-06: el SOAT supletorio se queda.
    assert "RIGE SUPLETORIAMENTE A FALTA DE CONTRATO. EN ESE ORDEN DE IDEAS" in t


def test_sin_cifra_no_dice_de_el_valor():
    from app.services.glosa_service import generar_texto_injustificada

    t = generar_texto_injustificada(
        "SANITAS", "TA0201", "", "TA0201", fecha_hecho=date(2026, 9, 15)
    )
    assert "DE EL VALOR" not in t
    assert "POR EL VALOR OBJETADO QUE CONSTA EN EL EXPEDIENTE" in t
