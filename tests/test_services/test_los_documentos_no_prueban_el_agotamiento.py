"""«Los documentos adjuntos confirman el agotamiento de cobertura»: sin certificado, no (30-11-2026).

HUS0000570465 (SANITAS, SO3601, tope del SOAT, sin certificado de agotamiento entre los 14
soportes). Ese día el motor escribía con Groq, y el escrito traía:

    «LA HISTORIA CLÍNICA, LA FACTURA ELECTRÓNICA, LOS RIPS Y LOS DEMÁS DOCUMENTOS ADJUNTOS
    CONFIRMAN LA TOTALIDAD DE LA FACTURACIÓN Y EL AGOTAMIENTO DE COBERTURA SEGÚN LO
    REQUERIDO.»

Ninguno de esos documentos prueba el agotamiento: solo el certificado de la aseguradora, que
no estaba. Y unos renglones más abajo, el párrafo del motor decía lo contrario: «ESTA
INSTITUCIÓN NO AFIRMA EN ESTE ESCRITO QUE EL TOPE SE ENCUENTRE AGOTADO». La red que borra lo
que no se puede decir sin el certificado (`_afirmaciones_soat_sin_respaldo`) solo conocía
«AGOTÓ» y «AGOTADO», y el freno del documento que no se aportó solo miraba el documento
DELANTE del verbo. Las dos lo dejaban pasar.

Ahora `dice_que_se_probo_el_agotamiento` lo reconoce: al analizar, la red borra esa oración
(y lo dice en «Revisado»); en lo corregido a mano o refinado, el freno lo deja NO LISTO.
No toca lo que dice CÓMO se prueba («SE ACREDITA ÚNICAMENTE CON EL CERTIFICADO»), lo que lo
niega («NO SE EVIDENCIA EL AGOTAMIENTO», como lo escribe la entidad) ni el texto que ya se le
mandó a SANITAS en la HUS557819 («texto B»).
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import NOTA_CORREGIDO_A_MANO, cambiar_el_escrito
from tests.test_services.test_el_soat_sin_certificado_no_queda_no_listo import (
    SOPORTES,
    TEXTO_B,
)

CERTIFICADO = gs.FAMILIA_DEL_CERTIFICADO_DE_AGOTAMIENTO
MOTIVO = "Afirma lo que dice un documento que no se aportó"

#: La oración que escribió Groq en la HUS0000570465, tal cual.
LA_DE_GROQ = (
    "LA HISTORIA CLÍNICA, LA FACTURA ELECTRÓNICA, LOS RIPS Y LOS DEMÁS DOCUMENTOS ADJUNTOS "
    "CONFIRMAN LA TOTALIDAD DE LA FACTURACIÓN Y EL AGOTAMIENTO DE COBERTURA SEGÚN LO REQUERIDO."
)
#: Las que la rodeaban en ese escrito, que se quedan.
ANTES = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601. LOS SOPORTES FUERON REMITIDOS CON LA CUENTA DE COBRO, "
    "EN CUMPLIMIENTO DEL ANEXO TÉCNICO NO. 1 DE LA RESOLUCIÓN 2284 DE 2023."
)
DESPUES = (
    "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL CERTIFICADO DE AGOTAMIENTO DEL SOAT. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
ESCRITO_DE_GROQ = f"{ANTES} {LA_DE_GROQ} {DESPUES}"


def _parrafo_del_motor() -> str:
    return gs._parrafo_cobertura_soat("ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S", False)


# ═══════════════════════════════════════════════════════════════════════
#  1 · Qué oración da por probado el agotamiento
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "oracion",
    [
        LA_DE_GROQ,
        "LOS SOPORTES APORTADOS ACREDITAN EL AGOTAMIENTO DE LA COBERTURA DEL SOAT.",
        "LA EPICRISIS DEMUESTRA EL AGOTAMIENTO DEL TOPE DE LA PÓLIZA.",
        "CON LO ANTERIOR QUEDA DEBIDAMENTE ACREDITADO EL AGOTAMIENTO DE LOS TOPES.",
        "EL AGOTAMIENTO DE LA PÓLIZA ESTÁ DEMOSTRADO CON LA FACTURA ELECTRÓNICA.",
    ],
)
def test_lo_da_por_probado(oracion):
    assert gs.dice_que_se_probo_el_agotamiento(oracion)


@pytest.mark.parametrize(
    "oracion",
    [
        # Cómo se prueba (el párrafo del motor y la frase de la ley).
        gs.FRASE_DEL_CERTIFICADO_POR_APORTAR,
        "EL AGOTAMIENTO DE LA COBERTURA DEL SOAT SE ACREDITA CON EL CERTIFICADO DE LA ASEGURADORA.",
        # Lo niega o lo cuenta la entidad.
        "LA ENTIDAD OBJETA PORQUE NO SE EVIDENCIAN LOS SOPORTES DONDE CONSTA EL AGOTAMIENTO DE LA "
        "COBERTURA.",
        "LA ENTIDAD AFIRMA QUE LOS SOPORTES NO DEMUESTRAN EL AGOTAMIENTO DE LA COBERTURA.",
        "ESTA INSTITUCIÓN NO AFIRMA QUE SE HAYA ACREDITADO EL AGOTAMIENTO DE LA COBERTURA.",
        # Lo anuncia.
        "EL HOSPITAL APORTARÁ LA CERTIFICACIÓN DE AGOTAMIENTO DE LA COBERTURA.",
        "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL CERTIFICADO DE AGOTAMIENTO DEL SOAT.",
        # Confirma otra cosa.
        "LA HISTORIA CLÍNICA CONFIRMA LA ATENCIÓN DEL PACIENTE POR ACCIDENTE DE TRÁNSITO.",
    ],
)
def test_no_lo_da_por_probado(oracion):
    assert not gs.dice_que_se_probo_el_agotamiento(oracion)


# ═══════════════════════════════════════════════════════════════════════
#  2 · Al analizar: la red borra esa oración, y solo esa
# ═══════════════════════════════════════════════════════════════════════


def test_la_red_borra_la_oracion_de_groq_y_deja_las_demas():
    limpio, borradas = gs._afirmaciones_soat_sin_respaldo(ESCRITO_DE_GROQ, False)
    assert borradas == [LA_DE_GROQ[:160]]
    assert "AGOTAMIENTO DE COBERTURA SEGÚN" not in limpio
    assert ANTES in limpio and DESPUES in limpio
    # Con el certificado entre los soportes no se toca nada.
    assert gs._afirmaciones_soat_sin_respaldo(ESCRITO_DE_GROQ, True) == (ESCRITO_DE_GROQ, [])


def test_lo_nuevo_no_marca_ninguna_oracion_del_texto_b_ni_del_parrafo_del_motor():
    """(La red ya borraba de antes, en un escrito de la IA, la oración del orden legal
    «… HASTA SU TOPE, AGOTADO ESTE RESPONDE EL ADRES…»; el motor la repone con su
    párrafo. Eso no cambia aquí: lo que se prueba es que lo nuevo no agrega nada.)"""
    for texto in (TEXTO_B, _parrafo_del_motor()):
        for o in re.split(r"(?<=[.;])\s+", texto):
            assert not gs.dice_que_se_probo_el_agotamiento(o), o


# ═══════════════════════════════════════════════════════════════════════
#  3 · Corregido a mano o refinado: el freno lo deja NO LISTO
# ═══════════════════════════════════════════════════════════════════════


def test_el_freno_marca_el_certificado_que_no_se_aporto():
    assert gs._familias_afirmadas_sin_respaldo(ESCRITO_DE_GROQ, SOPORTES, "SO3601") == [CERTIFICADO]
    # En el HTML del dictamen, igual.
    html = f'<div style="text-align:justify;">{ESCRITO_DE_GROQ}</div>'
    assert gs._familias_afirmadas_sin_respaldo(html, SOPORTES, "SO3601") == [CERTIFICADO]
    # Con el certificado entre los soportes, no.
    con = SOPORTES + " CERTIFICADO DE AGOTAMIENTO"
    assert gs._familias_afirmadas_sin_respaldo(ESCRITO_DE_GROQ, con, "SO3601") == []


def test_el_freno_no_marca_el_texto_b_ni_el_parrafo_del_motor():
    assert gs._familias_afirmadas_sin_respaldo(TEXTO_B, SOPORTES, "SO3601") == []
    con_el_parrafo = f"{ANTES} {_parrafo_del_motor()} {DESPUES}"
    assert gs._familias_afirmadas_sin_respaldo(con_el_parrafo, SOPORTES, "SO3601") == []


def _glosa():
    return SimpleNamespace(
        texto_glosa_original="SO3601 SE OBJETA LA TOTALIDAD DE LA FACTURA",
        codigo_glosa="SO3601",
        eps="ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S",
        veredicto_soportes='{"pdf_leidos": 10}',
        valor_aceptado=0,
        estado="RESPONDIDA",
        cups_servicio="",
        servicio_descripcion="",
        concepto_glosa="",
    )


def _corregir(nuevo: str):
    antes = (
        '<div><h4>ARGUMENTACIÓN JURÍDICA</h4><div style="font-size:12px;line-height:1.9;'
        f'text-align:justify;">{TEXTO_B}</div></div>'
    )
    html, ok = cambiar_el_escrito(antes, nuevo, nota=NOTA_CORREGIDO_A_MANO, escapar=True)
    assert ok
    return ec.revisar(_glosa(), html, dictamen_anterior=antes)


def test_corregido_a_mano_con_la_oracion_de_groq_queda_no_listo():
    """La revisión de «Corregir a mano» no sabe qué soportes hay: con la marca de que el
    escrito afirma el certificado, vuelve a poner el recuadro solo si lo sigue afirmando.
    Aquí se prueba que la oración de Groq cuenta como afirmarlo."""
    antes_con_recuadro = (
        '<div><h4>ARGUMENTACIÓN JURÍDICA</h4><div style="font-size:12px;line-height:1.9;'
        f'text-align:justify;">{ESCRITO_DE_GROQ}</div></div>'
        + gs.recuadro_documento_no_aportado([CERTIFICADO])
    )
    html, ok = cambiar_el_escrito(
        antes_con_recuadro,
        f"{ANTES} {LA_DE_GROQ} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        nota=NOTA_CORREGIDO_A_MANO,
        escapar=True,
    )
    assert ok
    r = ec.revisar(_glosa(), html, dictamen_anterior=antes_con_recuadro)
    assert MOTIVO in r.motivos
    # Y con el texto B, el recuadro sale.
    html_b, _ = cambiar_el_escrito(
        antes_con_recuadro, TEXTO_B, nota=NOTA_CORREGIDO_A_MANO, escapar=True
    )
    r_b = ec.revisar(_glosa(), html_b, dictamen_anterior=antes_con_recuadro)
    assert MOTIVO not in r_b.motivos
