"""P-54 (G-73, 09-12-2026): el argumento de «no es exigible» cuando el motor no sabe.

Por MG-04 la IA recibe el argumento del soporte adicional solo si el documento que pide la
entidad no está en el Anexo 1 de la Res. 1885 de 2024 para ese servicio. Cuando el motor no
sabe de qué servicio se trata (N21), o no reconoce el documento, lo seguía recibiendo. Yesid,
09-12-2026: «R: de acuerdo con las 54». Quedó: «Darlo solo cuando el motor sabe que el
documento no está: es la opción que no inventa».

El recuadro del anexo, que le pone la lista delante a la IA, no cambia.
Las glosas son las de la batería 9c39ebc3 (inventadas, sin pacientes).
"""

from __future__ import annotations

import pytest

from app.services.anexos_soportes import se_sabe_que_no_esta_en_la_lista
from tests.test_services.test_bateria_9c39ebc3_exigible import (
    CLAUSULA_DEL_EMPUJE,
    DOC_N08,
    DOC_N13,
    DOC_N23,
    GLOSA_MICROGUIA,
    GLOSA_N08,
    GLOSA_N13,
    GLOSA_N21,
    GLOSA_N23,
)

EPICRISIS_DEL_HEMOGRAMA = "SO0801 - NO SE ANEXA EPICRISIS - CUPS 902210 - HEMOGRAMA IV"
EPICRISIS_SIN_SERVICIO = "SO0101 - NO SE ANEXA LA EPICRISIS DEL SERVICIO"


@pytest.mark.parametrize(
    "glosa, documento",
    [
        pytest.param(GLOSA_N13, DOC_N13, id="n13-hoja-de-urgencias-en-internacion"),
        pytest.param(EPICRISIS_DEL_HEMOGRAMA, "EPICRISIS", id="epicrisis-de-un-hemograma"),
    ],
)
def test_lo_sabe_cuando_conoce_el_servicio_y_el_documento_no_esta(glosa, documento):
    assert se_sabe_que_no_esta_en_la_lista(glosa, documento)


@pytest.mark.parametrize(
    "glosa, documento",
    [
        pytest.param(GLOSA_N08, DOC_N08, id="n08-esta-en-la-lista"),
        pytest.param(GLOSA_N23, DOC_N23, id="n23-esta-en-la-lista"),
        pytest.param(GLOSA_N21, "REGISTRO DE LA CONSULTA", id="n21-no-reconoce-el-documento"),
        pytest.param(EPICRISIS_SIN_SERVICIO, "EPICRISIS", id="sin-servicio-y-esta-en-alguna-lista"),
        pytest.param(
            GLOSA_MICROGUIA,
            "FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR",
            id="microguia-documento-que-no-empareja",
        ),
        pytest.param(GLOSA_N08, "", id="sin-documento"),
    ],
)
def test_no_lo_sabe(glosa, documento):
    assert not se_sabe_que_no_esta_en_la_lista(glosa, documento)


def _user(glosa: str, documento: str) -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=glosa.upper(),
        contexto_pdf="",
        codigo=glosa.split(" ", 1)[0],
        eps="NUEVA EPS",
        documento_que_precisa=documento,
    )


def test_el_prompt_lo_da_cuando_el_motor_lo_sabe():
    assert CLAUSULA_DEL_EMPUJE in _user(EPICRISIS_DEL_HEMOGRAMA, "EPICRISIS")


@pytest.mark.parametrize(
    "glosa, documento",
    [
        (GLOSA_N21, "REGISTRO DE LA CONSULTA"),
        (EPICRISIS_SIN_SERVICIO, "EPICRISIS"),
        (GLOSA_N08, ""),
    ],
)
def test_el_prompt_no_lo_da_cuando_no_lo_sabe(glosa, documento):
    assert CLAUSULA_DEL_EMPUJE not in _user(glosa, documento)


def test_el_recuadro_del_anexo_no_cambia():
    """La lista que ve la IA, con su regla 1 («si no figura arriba, es un soporte
    adicional»), sigue: con ella la IA defiende la microguía (glosa #2694)."""
    from app.services.anexos_soportes import contexto_para_la_ia

    ctx = contexto_para_la_ia(GLOSA_MICROGUIA, documento_que_precisa="")
    assert "SOPORTE ADICIONAL" in ctx
