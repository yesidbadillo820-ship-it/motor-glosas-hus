"""El texto oficial de las causales de devolución de la Res. 2284 de 2023 (RF-05).

Yesid, 04-11-2026: «para que el motor extraiga el texto exacto de las 4
causales de devolución y no haya suposiciones en el filtro. (Asegúrate de
adjuntarle el PDF)». El texto se copió de la imagen de las hojas 19 y 20 del
Anexo Técnico No. 3: la capa de texto del PDF escaneado decía «aqgada»,
«pertenecla», «0E50» y «5048».
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import causales_devolucion as cd

RAIZ = Path(__file__).resolve().parents[2]


def test_son_las_cuatro_causales_del_anexo_3():
    assert cd.codigos() == ("DE16", "DE44", "DE50", "DE56")


def test_y_sus_codigos_de_aplicacion():
    assert cd.codigos_de_aplicacion() == (
        "DE1601",
        "DE4401",
        "DE4402",
        "DE5001",
        "DE5002",
        "DE5601",
    )


@pytest.mark.parametrize(
    "codigo,texto",
    [
        ("DE16", "Persona corresponde a otro responsable de pago"),
        ("DE50", "Factura ya pagada o en trámite"),
        ("DE5001", "La totalidad de la factura fue pagada por la entidad responsable de pago"),
        (
            "DE1601",
            "La factura corresponde a una persona que pertenecía a otro responsable de pago en "
            "el momento de la atención",
        ),
        (
            "DE5002",
            "La factura ya fue radicada a la entidad responsable de pago y se encuentra en trámite",
        ),
    ],
)
def test_el_texto_es_el_de_la_hoja_y_no_el_del_escaneo(codigo, texto):
    assert cd.causal(codigo)["texto"] == texto


def test_la_nota_de_de16_nombra_la_glosa_so48():
    assert "causal de Glosa SO48." in cd.causal("DE16")["nota"][-1]


def test_de56_son_22_dias_habiles_de_la_res_510():
    texto = cd.causal("DE56")["texto"]
    assert "veintidós (22) días hábiles" in texto
    assert "artículo 5 de la Resolución 510 de 2022" in texto


def test_el_codigo_de_aplicacion_trae_su_general():
    assert cd.causal("DE4402")["general"] == {
        "codigo": "DE44",
        "texto": "El prestador de servicios de salud que factura no hace parte de la red "
        "integral e integrada de la entidad responsable de pago",
    }


def test_son_taxativas():
    assert "Las causas de devolución son taxativas" in cd.definicion()
    assert cd.es_causal_de_devolucion("de 50 01")
    assert not cd.es_causal_de_devolucion("SO0201")
    assert not cd.es_causal_de_devolucion("DE99")
    assert not cd.es_causal_de_devolucion("")


def test_el_pdf_de_la_resolucion_esta_en_el_repositorio():
    fuente = cd.fuente()
    pdf = RAIZ / fuente["pdf"]
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"
    assert fuente["hojas"] == "19 y 20"


def test_el_informe_de_y_usa_las_mismas():
    """El informe de lo radicado en Y: ya tenía los cuatro códigos escritos a mano."""
    from app.services.informe_radicacion_y import _CAUSALES_DEVOLUCION

    assert tuple(_CAUSALES_DEVOLUCION) == cd.codigos()
