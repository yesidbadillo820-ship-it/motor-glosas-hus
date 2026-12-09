"""Batería 9c39ebc3, revisión en contra (13-10-2026): lo que el prompt se contradecía.

La revisión R1 armó el prompt completo de los 26 casos de la batería, con la IA
simulada, y encontró instrucciones que chocaban entre sí dentro del mismo prompt.
Se arreglan con DATOS (el texto que recibe la IA) o con un DETECTOR, sin redes
nuevas que reescriban el escrito:

1. **El RIPS (R1-01).** El ANCLAJE PROBATORIO de los 23 system prompts ofrecía
   «LOS RIPS RADICADOS CONFORME A LA NORMA VIGENTE… (RES. 948/2026…) CON CUV
   EXPEDIDO POR ADRES CONSIGNAN…», sin condición, y el freno del RIPS (decisión de
   Yesid del 13-10: afirmar lo que dice un RIPS no leído deja el escrito NO LISTO)
   no la veía: en N14, con la historia y la epicrisis leídas y el RIPS no, el
   escrito que la copiaba salía LISTO. Ahora la viñeta dice que va solo con el
   RIPS a la vista (si no, se ofrece), y el freno la reconoce.
2. **El art. 57 (R1-02).** El aviso de expediente, el respaldo sin soportes y la
   regla 8.septdecies le atribuían la carga de la prueba al art. 57 de la Ley
   1438, que es el trámite de las glosas (lo dice el propio system prompt, punto
   G). Se quita el artículo; la carga se queda (pregunta P-53, sin decidir).
3. **La alerta de vigencia (R1-03)** dictaba «el servicio se prestó fuera de la
   vigencia del contrato citado» donde el BLOQUE 1 dice que no se nombre (N25,
   Dispensario, DS-09), y en voseo. Ahora solo va cuando el BLOQUE 1 da el
   contrato, nunca para el Dispensario después de su contrato, y de tú.
4. **Las cláusulas (R1-13).** Con «NO APLICA A ESTA CAUSAL» llegaban con «CITA
   UNA O DOS» y «USO OBLIGATORIO» (N11: «El objeto del contrato 0525 de 2017…»).
   Siguen yendo, sin la obligación.
5. **El banco de respuestas (R1-07)** seguía hablando del contrato («EL CONTRATO
   ES CLARO», «ACUERDOS CONTRACTUALES VIGENTES») y pedía el «valor facturado»
   donde el BLOQUE 1 dice que no hay.
6. **«Plena prueba» (R1-15)** en los argumentos que anticipan la réplica, contra
   la regla 8.quaterdecies (d): «prueba documental idónea».
7. **«Exige que precise» (R1-05)** en el aviso de expediente cuando la entidad ya
   precisó, y en N14 el campo del RIPS que la entidad nombró no se reconocía.
8. **N08 y N18 (R1-17).** El «NI» de la glosa en el nombre del documento («ORDEN
   MEDICA NI RESULTADO…»), y el módulo FA pedía «el registro de cada estudio»
   donde la regla del caso dice «de cada consulta».

Las glosas son las de la batería, inventadas, sin pacientes reales.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from app.services import glosa_ia_prompts as gp
from app.services.extractor_folios import (
    afirmaciones_del_rips,
    afirmaciones_documentales_sin_respaldo,
)
from app.services.glosa_ia_prompts import build_user_prompt, get_system_prompt
from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

DIA_DE_LA_BATERIA = dt.date(2026, 9, 15)

GLOSA_N04 = (
    "CL0701 - Medicamentos o APME no son pertinentes - SE OBJETA LA ADMINISTRACION DE "
    "OMEPRAZOL 40 MG AMPOLLA POR NO TENER INDICACION EN LA HISTORIA CLINICA - CUPS "
    "20009834-1 - OMEPRAZOL 40 MG POLVO PARA SOLUCION INYECTABLE - Valor objetado: $ 48.600"
)
GLOSA_N01 = (
    "CO0601 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de cobro no están incluidos en la respectiva cobertura - CUPS FMQ0899-1 - CANULA NASAL "
    "PARA OXIGENO NEONATAL - Valor objetado: $ 5.900"
)
GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
GLOSA_N12 = (
    "AU2302 - Procedimiento no quirúrgico no corresponde al autorizado - PACIENTE INGRESA POR "
    "URGENCIAS CON TRIAGE II, SE REALIZA ELECTROCARDIOGRAMA SIN AUTORIZACION - CUPS 895100 - "
    "ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE - Valor objetado: $ 38.200"
)
GLOSA_N14 = (
    "SO6101 - Campo(s) de RIPS con inconsistencias respecto a la atención prestada - EL RIPS "
    "NO CUMPLE LA ESTRUCTURA DE LA RESOLUCION 2275 DE 2023, EL CAMPO DE FINALIDAD NO "
    "CORRESPONDE - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 52.000"
)
GLOSA_N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - "
    "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)
GLOSA_N25 = (
    "TA0801 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO, SE FACTURA A OTRA TARIFA - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 7.200"
)

# La frase del ANCLAJE PROBATORIO, llenada como la llenaría la IA.
FRASE_DEL_ANCLAJE = (
    "LOS RIPS RADICADOS CONFORME A LA NORMA VIGENTE AL MOMENTO DE LA PRESTACIÓN (RES. "
    "948/2026, O RES. 2275/2023 SI EL SERVICIO ES ANTERIOR AL 14-05-2026) CON CUV EXPEDIDO "
    "POR ADRES CONSIGNAN LA FINALIDAD DE LA CONSULTA DE CONTROL."
)
# El escrito de R1 (esc/n14_anclaje.txt): la historia, que sí se leyó, y el RIPS, que no.
ESCRITO_N14_ANCLAJE = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN CAMPOS DEL RIPS, "
    "INTERPUESTA POR FAMISANAR EPS, POR VALOR OBJETADO DE $ 52.000. LA AFIRMACIÓN DE LA "
    "AUDITORÍA DE QUE EL RIPS NO CUMPLE LA ESTRUCTURA Y QUE EL CAMPO DE FINALIDAD NO "
    "CORRESPONDE NO SE AJUSTA AL CASO: LA HISTORIA CLÍNICA DOCUMENTA LA CONSULTA DE CONTROL "
    "POR ESPECIALISTA Y " + FRASE_DEL_ANCLAJE + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _sistemas() -> dict[str, str]:
    return dict(gp.SYSTEM_MAP)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El RIPS del ANCLAJE PROBATORIO (R1-01)
# ═══════════════════════════════════════════════════════════════════════


class TestElRipsDelAnclaje:
    def test_el_freno_ve_la_frase_del_anclaje(self):
        assert afirmaciones_del_rips(FRASE_DEL_ANCLAJE, GLOSA_N14)

    @pytest.mark.parametrize(
        "frase",
        [
            "LOS RIPS RADICADOS CON CUV EXPEDIDO POR ADRES CONSIGNAN LA FINALIDAD DE CONTROL.",
            "LOS RIPS RADICADOS CONFORME A LA RESOLUCIÓN 948 DE 2026 REGISTRAN LA FINALIDAD.",
            "EL RIPS RADICADO (RES. 948/2026) CONSIGNA LA FINALIDAD DE LA CONSULTA DE CONTROL.",
            "LOS RIPS CON EL CÓDIGO ÚNICO DE VALIDACIÓN (CUV) REPORTAN LA FINALIDAD DE CONTROL.",
        ],
    )
    def test_las_formas_con_el_complemento(self, frase):
        assert afirmaciones_del_rips(frase, GLOSA_N14)

    def test_sin_soportes_tambien(self):
        assert afirmaciones_documentales_sin_respaldo(FRASE_DEL_ANCLAJE, "\n" + GLOSA_N14.upper())

    @pytest.mark.parametrize(
        "frase",
        [
            # El ofrecimiento que ahora propone el propio system prompt.
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LOS RIPS RADICADOS CON CUV EXPEDIDO "
            "POR ADRES.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LOS RIPS RADICADOS CONFORME A LA "
            "NORMA VIGENTE AL MOMENTO DE LA PRESTACIÓN (RES. 948/2026) CON CUV EXPEDIDO POR "
            "ADRES, PARA SU VERIFICACIÓN.",
            # Lo que la norma pide (infinitivo) y lo que no es el RIPS afirmando.
            "LOS RIPS RADICADOS CONFORME A LA RESOLUCIÓN 2275 DE 2023 DEBEN CUMPLIR LA ESTRUCTURA.",
            "LOS RIPS RADICADOS CON CUV SON SOPORTE DE LA FACTURA.",
            "LOS RIPS RADICADOS SON ADMISIBLES COMO SOPORTE LEGÍTIMO.",
            "LA RESOLUCIÓN 948 DE 2026 ESTABLECE QUE LOS RIPS RADICADOS CON CUV CONTIENEN LOS "
            "DATOS DE CADA ATENCIÓN.",
        ],
    )
    def test_lo_que_no_se_marca(self, frase):
        assert afirmaciones_del_rips(frase, GLOSA_N14) == []

    def test_el_ofrecimiento_del_system_prompt_no_se_marca(self):
        """Lo que el prompt propone no puede ser lo que el freno marca."""
        i = gp.SYSTEM_BASE.index('ofrécelos ("EL HOSPITAL PONE')
        propuesta = gp.SYSTEM_BASE[i:].split('("', 1)[1].split('")', 1)[0]
        assert afirmaciones_del_rips(" ".join(propuesta.split()) + ".", GLOSA_N14) == []

    def test_el_punto_y_coma_del_parentesis_sigue_partiendo(self):
        """Control (N14-1 de la batería): el aviso sigue mostrando las dos frases."""
        n14_1 = (
            "DADO QUE EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA ESTABLECIDA EN LA RESOLUCIÓN "
            "2275 DE 2023 (VIGENTE PARA SERVICIOS ANTERIORES AL 14 DE MAYO DE 2026; DESDE ESA "
            "FECHA RIGE LA RESOLUCIÓN 948 DE 2026) Y EL CAMPO DE FINALIDAD CORRESPONDE AL "
            "SERVICIO DE CONSULTA DE CONTROL."
        )
        assert len(afirmaciones_del_rips(n14_1, GLOSA_N14)) == 2

    def test_con_la_historia_leida_y_sin_el_rips(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos
        from tests.test_services.test_bateria_9c39ebc3_rips import HC_LEIDA, RIPS_LEIDO

        _cero, faltan = _avisos_de_soportes_no_leidos(
            ESCRITO_N14_ANCLAJE, True, HC_LEIDA, GLOSA_N14.upper()
        )
        assert faltan == ["RIPS"]
        # Control: con el RIPS leído no se marca.
        _cero, faltan = _avisos_de_soportes_no_leidos(
            ESCRITO_N14_ANCLAJE, True, HC_LEIDA + RIPS_LEIDO, GLOSA_N14.upper()
        )
        assert faltan == []

    def test_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        """N14 de R1 con la historia leída y el RIPS no: antes salía LISTO."""
        from tests.test_services.test_bateria_9c39ebc3_rips import HC_LEIDA, _motor

        r, _ = _motor(monkeypatch, [ESCRITO_N14_ANCLAJE], contexto_pdf=HC_LEIDA)
        assert "DICE QUÉ CONTIENE UN DOCUMENTO QUE NO SE APORTÓ: RIPS" in r.dictamen
        assert r.bloqueado_para_radicar is True

    def test_la_vineta_del_system_dice_cuando_va(self):
        for clave, system in _sistemas().items():
            i = system.index("CON CUV EXPEDIDO POR ADRES CONSIGNAN")
            vineta = system[i : i + 600]
            assert "SOLO si el RIPS de la factura está entre los soportes" in vineta, clave
            assert "no digas qué consignan: ofrécelos" in vineta, clave


# ═══════════════════════════════════════════════════════════════════════
#  2 · La carga de la prueba sin el art. 57 (R1-02)
# ═══════════════════════════════════════════════════════════════════════


class TestLaCargaSinElArticulo57:
    def test_ningun_system_le_atribuye_la_especificidad_al_57(self):
        for clave, system in _sistemas().items():
            assert "(Res. 2284/2023; Art. 57 Ley 1438/2011)" not in system, clave
            assert "porque la causal debe ser específica (Res. 2284/2023)." in system, clave

    def test_el_ancla_de_la_8_septdecies_sigue_casando(self):
        assert gp._8SEPTDECIES_PIDE_QUE_PRECISE in gp.SYSTEM_BASE
        cambiado = gp._ya_lo_preciso_la_entidad(gp.SYSTEM_BASE, False)
        assert gp._8SEPTDECIES_YA_PRECISO in cambiado
        assert gp._8SEPTDECIES_PIDE_QUE_PRECISE not in cambiado

    def test_el_respaldo_sin_soportes(self):
        for texto in (
            gp.FALLBACK_SIN_SOPORTES,
            gp.fallback_sin_soportes(False, "EPICRISIS DE LA ESTANCIA"),
        ):
            assert "art. 57" not in texto.lower()
        # MG-16 (28-10-2026, P-132 y P-53): la 2284 no dice que la entidad deba
        # probar, y el Anexo Técnico 1 es la lista de soportes. Queda especificar.
        assert "el deber de la EPS de especificar su objeción" in gp.FALLBACK_SIN_SOPORTES
        assert "probar su objeción" not in gp.FALLBACK_SIN_SOPORTES
        assert "Anexo Técnico 1" not in gp.FALLBACK_SIN_SOPORTES
        # Con el documento ya precisado, no queda carga: solo se ofrece (P-53).
        precisado = gp.fallback_sin_soportes(False, "EPICRISIS DE LA ESTANCIA")
        assert "probar su objeción" not in precisado
        assert "especificar su objeción" not in precisado

    def test_el_aviso_de_expediente(self):
        sin_doc = build_user_prompt(
            "SO0101 - NO SE ENCUENTRAN LOS SOPORTES - CUPS 129A02 - INTERNACION GENERAL",
            "",
            "SO0101",
            "NUEVA EPS",
            valor_objetado="90000",
        )
        con_doc = build_user_prompt(
            GLOSA_N08,
            "",
            "SO0801",
            "NUEVA EPS",
            valor_objetado="23800",
            documento_que_precisa=documento_que_ya_preciso(GLOSA_N08),
        )
        for prompt in (sin_doc, con_doc):
            assert "AVISO DE EXPEDIENTE" in prompt
            assert "Ley 1438 art. 57" not in prompt
            assert "Ley 1438/2011 art. 57" not in prompt
        # MG-16 (28-10-2026, P-132 y P-53): sin atribuirle a la 2284 una carga de
        # probar; con el documento ya precisado, solo la normativa.
        assert "el deber de la EPS de especificar su" in sin_doc
        assert "probar su" not in sin_doc and "probar su" not in con_doc
        assert "Anexo Técnico 1)" not in sin_doc and "Anexo Técnico 1)" not in con_doc

    def test_control_el_57_de_los_plazos_sigue(self):
        assert "NO el Art. 57 de la Ley 1438, que es el trámite de glosas" in gp.SYSTEM_BASE
        assert "son del Art. 57 de la Ley 1438/2011" in gp.SYSTEM_BASE


# ═══════════════════════════════════════════════════════════════════════
#  3 · La alerta de vigencia sigue al BLOQUE 1 (R1-03)
# ═══════════════════════════════════════════════════════════════════════


class TestLaAlertaDeVigencia:
    SOPORTE_15_09 = "HISTORIA CLINICA. Fecha de ingreso: 15/09/2026. Fecha de egreso: 16/09/2026."
    SOPORTE_29_07 = "Fecha de atención: 29/07/2026 en urgencias"

    def test_n25_el_dispensario_con_soportes(self):
        p = build_user_prompt(
            GLOSA_N25,
            self.SOPORTE_15_09,
            "TA0801",
            "DISPENSARIO MEDICO",
            valor_objetado="7200",
            fecha_hecho=DIA_DE_LA_BATERIA,
        )
        assert "NO NOMBRES EL CONTRATO" in p
        assert "ALERTA DE VIGENCIA" not in p
        assert "FUERA DE LA VIGENCIA DEL CONTRATO" not in p.upper()

    def test_el_dispensario_con_el_440_en_la_ficha_y_el_soporte_despues(self):
        """DS-09: con un día del soporte posterior al 30-07-2026, el escrito no
        dice que el contrato del Dispensario no cubría el servicio."""
        p = build_user_prompt(
            GLOSA_N25,
            self.SOPORTE_15_09,
            "TA0801",
            "DISPENSARIO MEDICO",
            valor_objetado="7200",
            fecha_hecho=dt.date(2026, 4, 2),
        )
        assert "440-DIGSA/DMBUG-2025" in p  # el BLOQUE 1 da el contrato…
        assert "ALERTA DE VIGENCIA" not in p  # …y la alerta no va

    def test_en_una_causal_que_no_es_de_contrato(self):
        p = build_user_prompt(
            "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION",
            self.SOPORTE_29_07,
            "SO0101",
            "COMPENSAR",
            numero_factura="HUS0000443697",
            fecha_hecho=dt.date(2025, 9, 15),
        )
        assert "NO APLICA A ESTA CAUSAL" in p
        assert "ALERTA DE VIGENCIA" not in p

    # 30-11-2026: estas dos usaban a COMPENSAR, cuyo contrato terminaba el
    # 03-04-2026. La malla del 18-11-2026 lo prorrogó hasta el 03-04-2027; van con
    # SUMIMEDICAL (FPS23-050, del 27-07-2023 al 31-07-2026) y un soporte posterior.
    def test_sin_contrato_ese_dia_lo_dice_el_bloque_1(self):
        p = build_user_prompt(
            "Se glosa por tarifas la factura",
            self.SOPORTE_29_07,
            "TA0201",
            "SUMIMEDICAL",
            numero_factura="HUS0000443697",
            fecha_hecho=dt.date(2026, 8, 5),
        )
        assert "NO NIEGUES EL CONTRATO" in p
        assert "ALERTA DE VIGENCIA" not in p

    def test_control_con_el_contrato_en_la_ficha_va_y_de_tu(self):
        p = build_user_prompt(
            "Se glosa por tarifas la factura",
            self.SOPORTE_15_09,
            "TA0201",
            "SUMIMEDICAL",
            numero_factura="HUS0000443697",
            fecha_hecho=dt.date(2025, 9, 15),
        )
        assert "FPS23-050" in p
        assert "ALERTA DE VIGENCIA" in p
        assert "Redacta:" in p
        assert "Redactá" not in p


# ═══════════════════════════════════════════════════════════════════════
#  4 · Las cláusulas con «NO APLICA A ESTA CAUSAL» (R1-13)
# ═══════════════════════════════════════════════════════════════════════

CLAUSULA = {
    "numero_clausula": "Segunda",
    "titulo": "Soportes de la cuenta",
    "texto_literal": "La factura se presentará con los soportes del Anexo Técnico vigente.",
    "pagina": 2,
}


class TestLasClausulasSinObligacion:
    def test_n12_no_aplica_sin_cita_una_o_dos(self):
        p = build_user_prompt(
            GLOSA_N12,
            "",
            "AU2302",
            "FOMAG",
            valor_objetado="38200",
            clausulas_contrato=[dict(CLAUSULA)],
        )
        assert "NO APLICA A ESTA CAUSAL" in p
        assert "CITA UNA O DOS" not in p
        assert "SOLO DE CONSULTA" in p
        assert CLAUSULA["texto_literal"] in p  # la cláusula sigue

    def test_control_n22_en_una_tarifa_sigue_igual(self):
        p = build_user_prompt(
            GLOSA_N22,
            "",
            "TA0801",
            "FAMISANAR EPS",
            valor_objetado="5500",
            fecha_hecho=DIA_DE_LA_BATERIA,
            clausulas_contrato=[dict(CLAUSULA)],
        )
        assert "CITA UNA O DOS" in p
        assert "SOLO DE CONSULTA" not in p

    def _ctx(self):
        from app.services.contexto_contractual_enriquecido import ContextoContractual

        return ContextoContractual(clausulas=[dict(CLAUSULA, tema="SO")])

    def test_el_bloque_enriquecido_sin_el_uso_obligatorio(self):
        b = self._ctx().a_bloque_prompt(sin_el_contrato=True)
        assert CLAUSULA["texto_literal"] in b
        assert "USO OBLIGATORIO" not in b
        assert "SOLO DE CONSULTA" in b

    def test_control_el_bloque_enriquecido_con_el_contrato(self):
        b = self._ctx().a_bloque_prompt()
        assert "[CLÁUSULAS DEL CONTRATO PARA CITAR LITERALMENTE]" in b
        assert "USO OBLIGATORIO: cita LITERALMENTE" in b


# ═══════════════════════════════════════════════════════════════════════
#  5 · El banco de respuestas sigue al BLOQUE 1 (R1-07)
# ═══════════════════════════════════════════════════════════════════════


# Un soporte a la vista, para las pruebas del banco que no son de soportes.
_UN_SOPORTE_A_LA_VISTA = (
    "═══ SOPORTE AUTO (HEV): HEV_PRUEBA.pdf ═══\nHISTORIA CLINICA - EVOLUCION. Paciente "
    "con control por especialista; plan: seguimiento.\n"
)


class TestElBancoSigueAlBloque1:
    def test_cobertura_sin_el_contrato(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        b = bloque_banco_respuestas("CO0601", sin_el_contrato=True)
        assert "CONTRATO" not in b.upper()
        assert "TARIFAS ESTIPULADAS" not in b
        # 09-12-2026 (P-56, G-73): la de la BDUA, con «OBLIGACIÓN CONTRACTUAL Y LEGAL DE
        # PAGAR», también se aparta, y no se pone otra: «Apartarlo en ese caso, sin poner
        # otro». Antes se quedaba (era la pregunta abierta).
        assert "CONTRACTUAL" not in b.upper()
        assert b == ""

    def test_pertinencia_sin_el_contrato(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        b = bloque_banco_respuestas("CL0701", sin_el_contrato=True)
        assert "ACUERDOS CONTRACTUALES VIGENTES" not in b
        assert "— EJEMPLO 1 —" in b

    def test_el_encabezado_y_el_cierre(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        b = bloque_banco_respuestas("SO0101", sin_el_contrato=True, sin_valor_facturado=True)
        assert "(EPS, contrato," not in b
        assert "(EPS, valor, fechas" in b
        assert "valor facturado" not in b
        assert "(EPS específica, datos clínicos, código SO0101)" in b

    def test_control_con_el_contrato_y_el_valor(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        b = bloque_banco_respuestas("CO0601")
        assert "EL CONTRATO ES CLARO" in b
        assert "(EPS, contrato, valor" in b
        assert "contrato vigente, valor facturado" in b

    def test_control_la_buena_fe_contractual_se_queda(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        b = bloque_banco_respuestas("AU0101", sin_el_contrato=True)
        assert "BUENA FE CONTRACTUAL" in b

    # 14-10-2026 (batería b5dd0fd1, SM-03): estas dos pruebas armaban N04 sin
    # soportes, y desde ese día, sin soportes, el banco CL no lleva el ejemplo de
    # estancia («LAS NOTAS DE EVOLUCIÓN DIARIA DEMUESTRAN…», lo que dice un
    # documento que la IA no tiene) y el otro habla del contrato: no queda ningún
    # ejemplo. Lo que cuidan (el cierre del banco sigue al BLOQUE 1) se mira con
    # un soporte a la vista, donde el ejemplo de estancia sí va.
    def test_n04_de_punta_a_punta(self):
        p = build_user_prompt(
            GLOSA_N04,
            _UN_SOPORTE_A_LA_VISTA,
            "CL0701",
            "NUEVA EPS",
            valor_objetado="48600",
            fecha_hecho=DIA_DE_LA_BATERIA,
        )
        assert "BANCO DE RESPUESTAS DEL HUS" in p
        assert "ACUERDOS CONTRACTUALES VIGENTES" not in p
        assert "valor facturado, datos clínicos" not in p

    def test_n01_de_punta_a_punta(self):
        p = build_user_prompt(
            GLOSA_N01,
            "",
            "CO0601",
            "FAMISANAR EPS",
            valor_objetado="5900",
            fecha_hecho=DIA_DE_LA_BATERIA,
        )
        assert "NO APLICA A ESTA CAUSAL" in p
        assert "EL CONTRATO ES CLARO" not in p
        assert "EQUILIBRIO ECONÓMICO DEL CONTRATO" not in p

    def test_control_con_valor_facturado_lo_pide(self):
        p = build_user_prompt(
            GLOSA_N04,
            _UN_SOPORTE_A_LA_VISTA,
            "CL0701",
            "NUEVA EPS",
            valor_objetado="48600",
            valor_facturado="48600",
            fecha_hecho=DIA_DE_LA_BATERIA,
        )
        assert "valor facturado, datos clínicos" in p


# ═══════════════════════════════════════════════════════════════════════
#  6 · «Plena prueba» (R1-15)
# ═══════════════════════════════════════════════════════════════════════


class TestSinPlenaPrueba:
    def test_ninguna_preanulacion_dice_plena_prueba(self):
        from app.services.clausulas_anti_rebatimiento import CLAUSULAS_POR_TIPO

        for tipo, lista in CLAUSULAS_POR_TIPO.items():
            for c in lista:
                assert "PLENA PRUEBA" not in c["preanulacion"], tipo

    @pytest.mark.parametrize("codigo", ["SO0101", "CL0701"])
    def test_la_que_llega_al_prompt_con_soportes(self, codigo):
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        texto = " ".join(clausulas_para_codigo(codigo))
        assert "PRUEBA DOCUMENTAL IDÓNEA" in texto
        assert "PLENA PRUEBA" not in texto

    def test_control_el_resto_de_la_clausula_no_cambia(self):
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        texto = " ".join(clausulas_para_codigo("SO0101"))
        # 28-10-2026: la cláusula terminaba «…, Y LOS ERRORES FORMALES SON
        # SUBSANABLES (CIRCULAR 030/2013).». Esa circular no dice eso
        # (test_prueba_a_mano_2810_citas): el resto sigue igual.
        assert "QUE LA RESOLUCIÓN 1995 DE 1999 DEFINE COMO DOCUMENTO PRIVADO" in texto
        assert "ES PRUEBA DOCUMENTAL IDÓNEA." in texto
        assert "030" not in texto


# ═══════════════════════════════════════════════════════════════════════
#  7 · Lo que la entidad ya precisó (R1-05)
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueYaPreciso:
    def test_el_motivo_del_aviso_con_el_documento(self):
        from app.services.detector_requiere_soportes import evaluar

        r = evaluar(
            codigo_glosa="SO0801",
            texto_glosa=GLOSA_N08,
            contexto_pdf="",
            documento_que_precisa="ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA",
        )
        assert "se le exige precisar" not in r["motivo"]
        # 14-10-2026 (batería b5dd0fd1, SM-05): esta prueba fijaba «ofrece … por su
        # nombre», y la IA copiaba esas palabras en el escrito. Ahora va la oración
        # que lo ofrece (con tildes y el artículo de cada documento desde la
        # revisión en contra, R-01).
        assert (
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y EL RESULTADO DEL "
            "HEMOGRAMA" in r["motivo"]
        )
        assert "por su nombre" not in r["motivo"]

    def test_el_motivo_del_aviso_con_la_regla_del_caso(self):
        from app.services.detector_requiere_soportes import evaluar

        r = evaluar(
            codigo_glosa="SO0801", texto_glosa=GLOSA_N08, contexto_pdf="", regla_del_caso=True
        )
        assert "se le exige precisar" not in r["motivo"]
        assert "escribe que el hospital verificará el registro" in r["motivo"]

    def test_control_el_motivo_de_siempre(self):
        from app.services.detector_requiere_soportes import evaluar

        r = evaluar(codigo_glosa="SO0801", texto_glosa=GLOSA_N08, contexto_pdf="")
        assert r["motivo"].endswith(
            "Un documento que no se ve no se da por aportado: se ofrece a la entidad y se le "
            "exige precisar cuál echa de menos."
        )

    def test_n08_el_prompt_ya_no_lo_pide(self):
        p = build_user_prompt(
            GLOSA_N08,
            "",
            "SO0801",
            "NUEVA EPS",
            valor_objetado="23800",
            documento_que_precisa=documento_que_ya_preciso(GLOSA_N08),
        )
        assert "AVISO DE EXPEDIENTE" in p
        assert "se le exige precisar" not in p
        assert "exige a la entidad que precise" not in p

    def test_n14_reconoce_el_campo_del_rips(self):
        assert documento_que_ya_preciso(GLOSA_N14) == "EL RIPS (CAMPO DE FINALIDAD)"

    def test_n14_el_system_ya_no_pide_que_precise(self):
        doc = documento_que_ya_preciso(GLOSA_N14)
        sin = get_system_prompt("SO", "FAMISANAR EPS", DIA_DE_LA_BATERIA)
        con = get_system_prompt("SO", "FAMISANAR EPS", DIA_DE_LA_BATERIA, documento_que_precisa=doc)
        assert "exige a la entidad que precise" in sin  # control
        assert "exige a la entidad que precise" not in con

    def test_en_la_bateria_solo_cambian_n08_y_n14(self):
        raiz = Path(__file__).resolve().parents[2]
        casos = json.loads((raiz / "tools/bateria_ia_casos_2.json").read_text(encoding="utf-8"))
        esperado = {
            "N08": "ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA",
            "N13": "HOJA DE ATENCION DE URGENCIAS",
            "N14": "EL RIPS (CAMPO DE FINALIDAD)",
            "N21": "REGISTRO DE LA CONSULTA",
            "N23": "EPICRISIS DE LA ESTANCIA",
            "N24": "EPICRISIS DE LA ESTANCIA",
        }
        for c in casos["casos"]:
            assert documento_que_ya_preciso(c["glosa"]) == esperado.get(c["id"], ""), c["id"]

    @pytest.mark.parametrize(
        "glosa",
        [
            # El campo, sin negarlo, o sin el RIPS en la glosa: no es lo que objeta.
            "SO6101 - CAMPO(S) DE RIPS CON INCONSISTENCIAS - EL CAMPO DE FINALIDAD ES 10",
            "FA0101 - EL CAMPO DE CANTIDAD NO CORRESPONDE A LO FACTURADO",
        ],
    )
    def test_el_campo_solo_cuando_lo_objeta_en_el_rips(self, glosa):
        assert documento_que_ya_preciso(glosa) == ""


# ═══════════════════════════════════════════════════════════════════════
#  8 · El «NI» de N08 y el registro de N18 (R1-17)
# ═══════════════════════════════════════════════════════════════════════


class TestElNiYElRegistro:
    def test_n08_sin_el_ni(self):
        assert documento_que_ya_preciso(GLOSA_N08) == "ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA"

    @pytest.mark.parametrize(
        "objeto, esperado",
        [
            ("ORDEN MEDICA NI RESULTADO", "ORDEN MEDICA Y RESULTADO"),
            ("NI LA ORDEN NI EL INFORME", "LA ORDEN Y EL INFORME"),
            ("ORDEN NI INFORME DE LECTURA", "ORDEN E INFORME DE LECTURA"),
            ("ORDEN NI HISTORIA CLINICA", "ORDEN E HISTORIA CLINICA"),
            ("orden ni resultado", "orden y resultado"),
            ("EPICRISIS DE LA ESTANCIA", "EPICRISIS DE LA ESTANCIA"),
        ],
    )
    def test_la_conjuncion(self, objeto, esperado):
        from app.services.lo_que_pide_la_entidad import _sin_la_negacion

        assert _sin_la_negacion(objeto) == esperado

    def test_el_modulo_fa_no_dice_cada_estudio(self):
        assert "registro de cada estudio" not in gp.SYSTEM_FA
        assert "verificará el registro de cada uno" in gp.SYSTEM_FA
        con_regla = get_system_prompt("FA", "FAMISANAR EPS", regla_del_caso=True)
        assert "registro de cada estudio" not in con_regla
