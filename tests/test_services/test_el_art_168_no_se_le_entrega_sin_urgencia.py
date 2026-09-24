"""El art. 168 no se le entrega a la IA cuando la glosa no es de urgencias.

24-09-2026, AU0602 de la factura HUS0000538275 (Dispensario, cirugía
programada). En el GL-4637 y otra vez en el GL-4640 el escrito salió con el
texto del art. 168 de la Ley 100 —el de la atención inicial de URGENCIAS—
atribuido a «las reglas generales del sistema». El GL-4640 se reprodujo letra
por letra: la IA escribió «DE CONFORMIDAD CON EL ARTÍCULO 168 DE LA LEY 100 DE
1993, QUE DISPONE QUE LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA… SU
PRESTACIÓN NO REQUIERE CONTRATO NI ORDEN PREVIA», y la red del art. 168 cambió
la cita pero dejó el texto, porque venía sin comillas.

De dónde lo sacaba la IA: se lo daba el propio motor, por tres lados.
  - el agente jurídico lo ponía como norma PRIMARIA («citar explícitamente») de
    toda glosa AU;
  - el bloque de normas con texto literal le pegaba el artículo entero;
  - el aviso de glosa multi-concepto decía «AUTORIZACION=Art. 168 Ley 100».

La red que lo borra decide con el texto de la glosa si es de urgencias. Ahora
esa misma regla decide si se entrega: lo que la red quitaría del escrito, el
prompt no lo pone. No se pierde nada que hoy llegue al papel.
"""

from __future__ import annotations

import pytest

from app.services.glosa_ia_prompts import build_user_prompt
from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto
from app.services.multi_agente import agente_juridico, orquestar_dictamen
from app.utils.parsers_glosa import es_glosa_de_urgencias

AU0602 = (
    "AU0602 - LOS DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES "
    "DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS, SIN LA DEBIDA "
    "JUSTIFICACIÓN - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - VALOR OBJETADO: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
AU0601 = (
    "AU0601 - EL NÚMERO DE DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS EN LA FACTURA DE VENTA "
    "EN SALUD PRESENTA DIFERENCIA CON LO AUTORIZADO, SIN LA DEBIDA JUSTIFICACIÓN - CUPS FMQ943 "
    "- DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - VALOR OBJETADO: $ 804.000 - "
    "DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
CL0101 = (
    "CL0101 - EL CARGO POR ESTANCIA SEA EN OBSERVACIÓN DE URGENCIAS O HABITACIÓN, QUE VIENE "
    "RELACIONADO EN LOS SOPORTES DE LA FACTURA DE VENTA EN SALUD NO ES PERTINENTE - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - VALOR OBJETADO: $ "
    "438.400 - INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE NO PERTIENENTE LA "
    "INTERNACION PROCEDIMIENTO AMBULATORIO"
)
# Una glosa que sí es de urgencias: ahí el artículo es el anclaje correcto.
URGENCIA = (
    "AU0301 - ATENCIÓN DE URGENCIA SIN AUTORIZACIÓN PREVIA, PACIENTE CLASIFICADO TRIAGE II - "
    "VALOR OBJETADO: $ 120.000"
)
URGENCIA_Y_SOPORTES = URGENCIA + " - ADEMÁS NO SE ANEXA LA HISTORIA CLÍNICA COMO SOPORTE"
TEXTO_DEL_168 = "La atención inicial de urgencias debe ser prestada"


def _prompt(texto: str, codigo: str, eps: str = "DISPENSARIO MEDICO") -> str:
    return build_user_prompt(texto_glosa=texto, contexto_pdf="", codigo=codigo, eps=eps)


class TestLaRegla:
    @pytest.mark.parametrize("fila", [AU0601, AU0602, CL0101])
    def test_los_tres_conceptos_de_la_538275_no_son_de_urgencias(self, fila):
        assert not es_glosa_de_urgencias(fila)

    def test_una_glosa_de_urgencias_si_lo_es(self):
        assert es_glosa_de_urgencias(URGENCIA)

    def test_la_urgencia_programada_no_cuenta(self):
        assert not es_glosa_de_urgencias("URGENCIA POR CIRUGÍA PROGRAMADA DE CADERA")

    def test_sin_texto_no_hay_urgencia(self):
        assert not es_glosa_de_urgencias(None)
        assert not es_glosa_de_urgencias("")

    @pytest.mark.parametrize("fila", [AU0601, AU0602, CL0101, URGENCIA])
    def test_la_red_decide_con_la_misma_regla(self, fila):
        cita = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."
        la_red_la_deja = _neutralizar_art_168_fuera_de_contexto(cita, fila) == cita
        assert la_red_la_deja == es_glosa_de_urgencias(fila)


class TestElAgenteJuridico:
    def test_sin_urgencia_no_es_norma_primaria(self):
        r = agente_juridico("AU0602", "DISPENSARIO MEDICO", "Inicial", AU0602)
        assert not any("168" in n for n in r["normas_primarias"] + r["jurisprudencia"])
        assert any("168" in e for e in r["evitar"])

    def test_con_urgencia_sigue_siendo_el_anclaje(self):
        r = agente_juridico("AU0301", "COMPENSAR", "Inicial", URGENCIA)
        assert any("168" in n for n in r["normas_primarias"])
        assert any("168" in j for j in r["jurisprudencia"])
        assert not any("168" in e for e in r["evitar"])

    def test_sin_el_texto_de_la_glosa_queda_como_antes(self):
        r = agente_juridico("AU0301", "COMPENSAR", "Inicial")
        assert any("168" in n for n in r["normas_primarias"])

    def test_el_bloque_lo_pone_en_no_cites(self):
        bloque = orquestar_dictamen("AU0602", "COMPENSAR", texto_glosa=AU0602)
        assert "• Art. 168" not in bloque
        assert "✗ Art. 168" in bloque

    def test_el_dispensario_conserva_su_regimen(self):
        bloque = orquestar_dictamen("AU0602", "DISPENSARIO MEDICO", texto_glosa=AU0602)
        assert "Decreto 1795 de 2000" in bloque
        assert "• Art. 168" not in bloque


class TestElPrompt:
    @pytest.mark.parametrize("fila,codigo", [(AU0601, "AU0601"), (AU0602, "AU0602")])
    def test_sin_urgencia_no_va_el_texto_del_articulo(self, fila, codigo):
        assert TEXTO_DEL_168 not in _prompt(fila, codigo)

    def test_con_urgencia_si_va(self):
        assert TEXTO_DEL_168 in _prompt(URGENCIA, "AU0301", "COMPENSAR")

    def test_no_se_pone_otro_articulo_en_su_lugar(self):
        """Quitar el 168 no trae al prompt el 178, que antes no iba."""
        assert "Art. 178" not in _prompt(AU0602, "AU0602")

    def test_el_aviso_multiconcepto_no_lo_ofrece_sin_urgencia(self):
        prompt = _prompt(AU0602, "AU0602")
        assert "GLOSA MULTI-CONCEPTO" in prompt  # autorizados + soportes
        assert "AUTORIZACION=Art. 168" not in prompt

    def test_el_aviso_multiconcepto_lo_ofrece_con_urgencia(self):
        prompt = _prompt(URGENCIA_Y_SOPORTES, "AU0301", "COMPENSAR")
        assert "GLOSA MULTI-CONCEPTO" in prompt
        assert "AUTORIZACION=Art. 168" in prompt
