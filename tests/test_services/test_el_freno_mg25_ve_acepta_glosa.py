"""El freno de MG-25 ve «ACEPTA GLOSA», sin el artículo (30-11-2026).

MG-25 (Yesid, 24 y 26-11-2026): desde el motor no se acepta nada. Lo que acepta la médica
en una glosa de pertinencia (CL) va tal cual, pero con «Valor aceptado» puesto en el
motor. Si un escrito acepta plata y nadie escribió el valor aceptado, el freno lo deja
NO LISTO (`glosa_service.escrito_que_acepta`), en el análisis y en «Corregir a mano».

El caso: HUS0000577180 (SALUD MIA), concepto CL0701. La respuesta de la médica en el
trámite de DGH N.º 197736 dice «ESE HUS ACEPTA GLOSA $ 12.940 HEPARINA…». El freno
pedía «ACEPTA LA GLOSA», con el artículo, y no la veía. Pegada en el motor sin hacer
antes «Aceptar parcial», quedaba LISTO, y el PDF salía con RE9901 y $ 0 aceptado debajo
de un texto que acepta $ 12.940.

El freno solo corre en esos dos lugares (el análisis en defensa y «Corregir a mano» sin
valor aceptado). Las actas de conciliación, que escriben igual («ESE HUS ACEPTA GLOSA
PARCIAL POR EL VALOR DE…»), no pasan por él.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import cambiar_el_escrito

LA_DE_LA_MEDICA = (
    "ESE HUS ACEPTA GLOSA $ 12.940 HEPARINA DE BAJO PESO 40MG, SOBREFACTURACION DE "
    "MEDICAMENTO. ORDEN MEDICA DEL DIA 10 DE OCTUBRE INDICA: 1 AMPOLLA CADA DIA, SE "
    "ADMINISTRA DIA 10 Y 11 TOTAL 2 AMPOLLAS."
)


class TestLoQueVe:
    @pytest.mark.parametrize(
        "texto",
        [
            LA_DE_LA_MEDICA,
            "ESE HUS ACEPTA GLOSA TOTAL POR VALOR DE $ 10.000 POR EL MEDICAMENTO.",
            "ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO DE TARIFA.",
            "EL HOSPITAL ACEPTA GLOSA POR LA DIFERENCIA DE TARIFA.",
            "SE ACEPTA GLOSA POR $ 5.000 DE LA CONSULTA.",
            # La de siempre, con el artículo, sigue contando.
            "ESE HUS ACEPTA LA GLOSA POR $ 5.000.",
        ],
    )
    def test_el_escrito_que_acepta(self, texto):
        assert gs.escrito_que_acepta(texto)

    @pytest.mark.parametrize(
        "texto",
        [
            # Lo que contestó el hospital en DGH para la estancia de esa misma factura.
            "ESE HUS NO ACEPTA GLOSA POR ESTANCIA, DESDE QUE LA PACIENTE INGRESA A LA INSTITUCION "
            "SE REALIZA LA VALORACION Y SE INDICA HOSPITALIZACION.",
            "ESE HUS NO ACEPTA LA GLOSA FA0101 Y SOLICITA SU LEVANTAMIENTO.",
            "NO SE ACEPTA GLOSA ALGUNA SOBRE EL SERVICIO.",
            "LA ENTIDAD ACEPTA GLOSA SOBRE OTRO SERVICIO, PERO NO SOBRE ESTE.",
            "ESE HUS ACEPTA GLOSAS ÚNICAMENTE CUANDO LA ENTIDAD LAS SUSTENTA.",
        ],
    )
    def test_lo_que_no_acepta_nada(self, texto):
        assert gs.escrito_que_acepta(texto) is None


def _glosa(aceptado: float) -> SimpleNamespace:
    return SimpleNamespace(
        texto_glosa_original=(
            "CL0701 LOS CARGOS POR MEDICAMENTOS O APME QUE VIENEN RELACIONADOS EN LOS SOPORTES "
            "DE COBRO, NO SON PERTINENTES $ 25.880 19950452-109 HEPARINA DE BAJO PESO MOLECULAR "
            "ENOXAPARINA AMP X 40MG/0.4ML"
        ),
        codigo_glosa="CL0701",
        eps="FUNDACION SALUD MIA EPS CONTRIBUTIVO",
        cups_servicio="19950452-109",
        servicio_descripcion="HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA AMP X 40MG/0.4ML",
        concepto_glosa="",
        valor_aceptado=aceptado,
        estado="RESPONDIDA",
        veredicto_soportes='{"pdf_leidos": 11}',
    )


def _corregir_a_mano(aceptado: float):
    antes = (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        "ESE HUS NO ACEPTA LA GLOSA CL0701. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div></div>"
    )
    nuevo, ok = cambiar_el_escrito(antes, LA_DE_LA_MEDICA, escapar=True)
    assert ok
    return ec.revisar(_glosa(aceptado), nuevo, dictamen_anterior=antes)


class TestCorregirAMano:
    def test_sin_el_valor_aceptado_queda_no_listo(self):
        r = _corregir_a_mano(0)
        assert r.bloqueado
        assert gs.TITULO_ESCRITO_QUE_ACEPTA in r.dictamen

    def test_con_la_aceptacion_parcial_hecha_queda_listo(self):
        r = _corregir_a_mano(12940)
        assert gs.TITULO_ESCRITO_QUE_ACEPTA not in r.dictamen
        assert not r.bloqueado, r.motivos
