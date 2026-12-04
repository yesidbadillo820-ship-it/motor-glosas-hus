"""«EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» se vuelve a mirar cuando cambia el
escrito (01-12-2026).

Caso real: HUS0000577048 (PPL), CL0101 de $ 2.027.620. La IA contestó otra cosa y el
análisis puso el recuadro «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» (nombraba 1 de
14 palabras de la objeción). Después se puso la respuesta de la médica con «📋 Respuesta de
DGH»: esa sí contesta lo que objeta la entidad, y con la regla del análisis pasa. El
escrito siguió NO LISTO, porque la revisión del escrito cambiado
(`escrito_cambiado.revisar`) no volvía a mirar ese recuadro: se quedaba el de antes.

Con el arreglo, el recuadro sale si el escrito nuevo contesta, y vuelve, con lo que falta
ahora, si no. El aviso del texto de factura de compra, que tiene el mismo título y es otro
freno, no se toca. Los textos de aquí son inventados, con la forma del caso real.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import cambiar_el_escrito
from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos, por_que_no_contesta

OBSERVACION = (
    "estancia en uci no justificada el 26 de septiembre, la evolución médica consignó "
    "expresamente que no tenía indicación de soporte en uci y podía continuar en "
    "hospitalización general, se reconoce el código 129A02H y se glosa la diferencia"
)
TEXTO_GLOSA = (
    "CL0101 - El cargo por estancia en observación de urgencias o habitación no es pertinente "
    "- Valor objetado: $ 2.027.620 - " + OBSERVACION
)
# Lo que escribió la IA: habla del tipo de glosa, no de esta.
ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA POR PERTINENCIA. LOS SERVICIOS PRESTADOS SE AJUSTAN A LAS GUÍAS "
    "DE PRÁCTICA CLÍNICA Y A LA AUTONOMÍA MÉDICA DEL ARTÍCULO 17 DE LA LEY 1751 DE 2015. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que contestó la médica: el día, la evolución y por qué no pasó a hospitalización.
RESPUESTA_DE_LA_MEDICA = (
    "ESE HUS NO ACEPTA GLOSA DE ESTANCIA EN UCI EL 26 DE SEPTIEMBRE, PERTINENTE Y JUSTIFICADA "
    "DE ACUERDO CON LA HISTORIA CLÍNICA: PACIENTE CON CHOQUE QUE REQUIRIÓ SOPORTE VASOPRESOR. "
    "EL DÍA 26 TUVO ADECUADA EVOLUCIÓN, CON ORDEN DE TRASLADO A HOSPITALIZACIÓN; SE FACTURA "
    "EL DÍA DE MAYOR VALOR PORQUE CONTINUÓ EL MANEJO EN LA INSTITUCIÓN."
)
AVISO_FACTURA_DE_COMPRA = (
    '<div class="aviso">⛔ EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ: la entidad objeta '
    "además «el anexo de la factura de compra», y el texto del 17-09 no lo contesta.</div>"
)


def _dictamen(escrito: str, *cola: str) -> str:
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>" + "".join(cola)
    )


def _glosa(texto_glosa: str = TEXTO_GLOSA):
    return SimpleNamespace(
        texto_glosa_original=texto_glosa,
        codigo_glosa="CL0101",
        eps="ENTIDAD DE PRUEBA",
        valor_aceptado=0,
        estado="RADICADA",
        veredicto_soportes=None,
        cups_servicio="110A01",
        servicio_descripcion="INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS",
        concepto_glosa="Pertinencia",
    )


def _el_de_la_ia() -> str:
    """El dictamen del análisis, con su recuadro (la misma regla del análisis)."""
    reclamo = lo_que_echa_de_menos(TEXTO_GLOSA)
    assert reclamo, "la observación de prueba tiene que dar un reclamo"
    return _dictamen(
        ESCRITO_DE_LA_IA, gs.recuadro_no_contesta(por_que_no_contesta(ESCRITO_DE_LA_IA, reclamo))
    )


def _revisar(nuevo_escrito: str, anterior: str, glosa=None):
    nuevo, puso = cambiar_el_escrito(anterior, nuevo_escrito, escapar=True)
    assert puso
    return ec.revisar(glosa or _glosa(), nuevo, dictamen_anterior=anterior)


MOTIVO = "Responde a otra cosa: no contesta lo que la entidad objeta"


class TestElRecuadroSeVuelveAMirar:
    def test_con_la_respuesta_de_la_medica_sale_el_recuadro(self):
        r = _revisar(RESPUESTA_DE_LA_MEDICA, _el_de_la_ia())
        assert MOTIVO not in r.motivos
        assert "NO HABLA DE LO QUE LA ENTIDAD PIDI" not in r.dictamen
        assert MOTIVO not in r.sin_revisar

    def test_si_el_escrito_nuevo_tampoco_contesta_vuelve_con_lo_de_ahora(self):
        otro = "ESE HUS NO ACEPTA LA GLOSA. SE APLICARON LOS PROTOCOLOS INSTITUCIONALES."
        r = _revisar(otro, _el_de_la_ia())
        assert MOTIVO in r.motivos
        assert r.dictamen.count("NO HABLA DE LO QUE LA ENTIDAD PIDI") == 1
        # Se volvió a mirar: no queda como aviso «sin revisar» del escrito de antes.
        assert MOTIVO not in r.sin_revisar
        assert "Corregir a mano" in r.dictamen and "Refinar con IA" not in r.dictamen

    def test_sin_el_texto_de_la_glosa_el_de_antes_se_queda(self):
        r = _revisar(RESPUESTA_DE_LA_MEDICA, _el_de_la_ia(), glosa=_glosa(texto_glosa=""))
        assert MOTIVO in r.motivos

    def test_el_aviso_de_factura_de_compra_no_se_toca(self):
        anterior = _el_de_la_ia() + AVISO_FACTURA_DE_COMPRA
        r = _revisar(RESPUESTA_DE_LA_MEDICA, anterior)
        assert "la entidad objeta además" in r.dictamen
        assert MOTIVO in r.motivos  # ese freno sigue ahí


class TestElRecuadroDelAnalisis:
    def test_lleva_la_marca_con_que_se_encuentra(self):
        html = gs.recuadro_no_contesta("La entidad objeta «X».")
        assert gs.MARCA_NO_CONTESTA in html
        assert "EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ" in html
        # Refinar salió de la pantalla el 01-12-2026: el consejo es otro.
        assert "Refinar" not in html and "Corregir a mano" in html
