"""El PDF radicable lleva el nombre entero de la entidad, y dentro de su cuadro (26-11-2026).

El PDF de la HUS0000577566 que se le mandó a FAMISANAR traía:
- en cada hoja, «ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION BAJO LA
  MEDIDA DE TOMA DE POSESIO»: el nombre se cortaba a 90 caracteres;
- en la carátula, el mismo nombre en un solo renglón que se salía del cuadro.

Y la tabla de soportes llamaba «Soporte de procedimientos» al OPF y «Soporte de
diagnóstico» al PDX. En la pantalla, el mismo motor los llama «la orden o
prescripción facultativa» y «el resultado de los procedimientos de apoyo
diagnóstico».

La factura y el nombre de la entidad son los de ese lote; no hay pacientes.
"""

from __future__ import annotations

import pymupdf

from app.services.dictamen_pdf import generar_pdf_consolidado, generar_pdf_dictamen
from app.services.glosa_service import GlosaService
from tests.test_services.test_el_papel_sale_limpio_como_el_del_dgh import _glosa, _texto

FAMISANAR = (
    "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION BAJO LA MEDIDA DE TOMA DE POSESION"
)


def _de_famisanar():
    return _glosa(eps="FAMISANAR EPS", tercero_nombre=FAMISANAR, factura="HUS0000577566")


def test_cada_hoja_lleva_el_nombre_entero():
    texto = _texto(generar_pdf_dictamen(_de_famisanar()))
    assert "TOMA DE POSESION" in texto, "el nombre salía cortado en «POSESIO»"


def test_en_la_caratula_el_nombre_queda_dentro_del_cuadro():
    pdf = generar_pdf_consolidado([_de_famisanar()], [], "YESID PEREZ")
    assert "TOMA DE POSESION" in _texto(pdf)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        portada = doc[0]
        ancho = portada.rect.width
        # El cuadro de la carátula va de margen a margen (2,2 cm a cada lado).
        borde_derecho = ancho - 2.2 / 2.54 * 72
        palabras = [p for p in portada.get_text("words") if p[4] in ("POSESION", "INTERVENCION")]
    assert palabras, "el nombre de la entidad no está en la carátula"
    for x0, _y0, x1, _y1, palabra, *_ in palabras:
        assert x1 <= borde_derecho + 1, (
            f"«{palabra}» se sale del cuadro ({x1:.0f} > {borde_derecho:.0f})"
        )


def test_el_opf_y_el_pdx_con_su_nombre():
    """Los mismos de la pantalla (`anexos_soportes._COMO_SE_LLAMA`)."""
    from app.services.anexos_soportes import _COMO_SE_LLAMA

    tabla = GlosaService._MARCO_LEGAL_SOPORTE
    for tipo in ("otros_procedimientos", "pdx"):
        en_el_papel = tabla[tipo][0]
        en_la_pantalla = _COMO_SE_LLAMA[tipo]
        assert en_la_pantalla.split(" ", 1)[1].lower() == en_el_papel.lower(), tipo
    assert tabla["otros_procedimientos"][0] == "Orden o prescripción facultativa"
