"""Lo que mostró la batería 9c39ebc3 sobre los SOPORTES (13-10-2026).

La batería de la IA del 13-10 (código del #945) dejó a la vista seis cosas del
motor alrededor de los soportes, en casos SIN ningún soporte a la vista:

1. N08-1 salió con la frase rota «LOS SOPORTES REQUERIDOS SON LA FACTURA
   ELECTRÓNICA, EL RIPS Y LOS CUALES SE ENCUENTRAN EN EL EXPEDIENTE». La dejó la
   red que borra de una enumeración los documentos que nadie aportó: tomaba
   cualquier «EL/LA/LOS/LAS» después de la coma como otro documento («LOS
   CUALES»), actuaba aunque no se hubiera leído nada y no veía los soportes que
   el motor lee solo del servidor («═══ SOPORTE AUTO (EPI): … ═══»). Con eso
   también dañaba frases correctas: «SEGÚN LA HISTORIA CLÍNICA, LA PACIENTE…»
   quedaba «SEGÚN LA PACIENTE…», y al ofrecimiento aprobado («EL HOSPITAL
   OFRECE LA HISTORIA CLÍNICA, LA ORDEN MÉDICA…») le quitaba la historia.
2. El prompt de N08 traía piezas que empujan a decir que los soportes están:
   «Soportes esperados en el expediente» del agente clínico, el motivo del
   detector («los soportes que ya están en el expediente»), el punto «La EPS
   dice que faltan: … refuta con… historia clínica como plena prueba» (también
   para una AUTORIZACIÓN) y el esqueleto SO «P2 refuta enumerando 2-3
   documentos REALES del expediente».
3. El aviso «AFIRMA SIN PROBAR» citaba los primeros 220 caracteres de la frase,
   y la parte que afirma («SE ENCUENTRAN EN EL EXPEDIENTE») iba después.
4. Al apartar el ejemplo SO del banco que afirma soportes, su hueco lo llenaba
   un ejemplo de otro tema (el del PAGARÉ, con «EL REGISTRO DE TRIAGE Y LAS
   NOTAS DE ENFERMERÍA CERTIFICAN…»).
5. N13-1 dijo «EL SERVICIO… SE ENCUENTRA RESPALDADO POR LOS DOCUMENTOS
   REQUERIDOS EN EL ANEXO TÉCNICO 5» sin ningún soporte, y ni el freno del motor
   ni el chequeo de la batería lo vieron (antes, igual N13-3 y N23-3).
6. El chequeo de la batería contaba como afirmación las palabras de la glosa
   que el escrito repite («LA AFIRMACIÓN DE LA AUDITORÍA DE QUE… LA EPICRISIS
   REGISTRA EGRESO AL TERCER DÍA NO SE AJUSTA»), y un freno del motor dejó NO
   LISTO por eso al N19-2 de la batería anterior.

Decisión vigente de Yesid (09-10): soportes afirmados sin soportes = NO LISTO, y
la salida aprobada el 30-09 es ofrecer el documento y exigir a la entidad que
precise cuál echa de menos. Las glosas son las de la batería, inventadas, sin
pacientes reales.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.services.glosa_service import _borrar_documentos_no_aportados

RAIZ = Path(__file__).resolve().parents[2]

GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes "
    "presenta diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA "
    "EPICRISIS REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 572.000"
)
# N08-1, la frase como la escribió la IA antes de pasar por la red (deducida por
# la forma del hueco: el motor completo con esta respuesta entrega, letra por
# letra, el escrito de la batería).
N08_1_CRUDA = (
    "LA AFIRMACION DE LA AUDITORIA DE QUE NO SE ANEXA ORDEN MÉDICA NI RESULTADO DEL HEMOGRAMA "
    "NO SE AJUSTA A LA NORMATIVA VIGENTE, YA QUE LA RESOLUCIÓN 2284/2023 ESTABLECE QUE LOS "
    "SOPORTES REQUERIDOS SON LA FACTURA ELECTRÓNICA, EL RIPS Y LA HISTORIA CLÍNICA, LOS CUALES "
    "SE ENCUENTRAN EN EL EXPEDIENTE."
)
# N13-1 de la batería nueva y N13-3 / N23-3 de la anterior (1775d4c6).
N13_1 = (
    "DADO QUE EL SERVICIO FACTURADO CON CUPS 129A02, VALOR OBJETADO $ 286.000, SE ENCUENTRA "
    "RESPALDADO POR LOS DOCUMENTOS REQUERIDOS EN EL ANEXO TÉCNICO 5 DE LA RESOLUCIÓN 3047/2008."
)
N13_3_ANTERIOR = (
    "EL SERVICIO SE ENCUENTRA RESPALDADO POR LA HISTORIA CLÍNICA INSTITUCIONAL, EL REGISTRO DE "
    "RIPS Y LA FACTURA ELECTRÓNICA."
)
N23_3_ANTERIOR = "LA EPICRISIS SE ENCUENTRA INTEGRADA EN LA HISTORIA CLÍNICA INSTITUCIONAL."
# N19-2 de la batería anterior: el molde de Groq con las palabras de la glosa.
N19_2_ANTERIOR = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE DIFERENCIA EN CANTIDADES SOBRE EL CARGO "
    "DE ESTANCIA U OBSERVACIÓN DE URGENCIAS. LA AFIRMACION DE LA AUDITORIA DE QUE SE FACTURARON "
    "CINCO DÍAS DE INTERNACIÓN Y QUE LA EPICRISIS REGISTRA EGRESO AL TERCER DÍA NO SE AJUSTA A "
    "LOS REQUISITOS DE LA NORMATIVA, PORQUE LA EPS NO HA PRESENTADO NINGÚN SOPORTE QUE "
    "COMPRUEBE LA DISCREPANCIA RECLAMADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que el motor ve cuando sí leyó algo: el kardex y la factura (prueba 4, 01-09).
CTX_PARCIAL = "═══ DOCUMENTO: kardex_enfermeria.pdf ═══\nx\n═══ DOCUMENTO: factura.pdf ═══\ny"
# Soportes que el motor leyó del servidor, con su otro encabezado.
CTX_SERVIDOR = (
    "═══ SOPORTE AUTO (EPI): EPI_HUS0000999908.pdf ═══\nEGRESO EL 12-09-2026.\n"
    "═══ SOPORTE AUTO (HEV): HEV_HUS0000999908.pdf ═══\nEVOLUCIÓN DEL DÍA 1."
)


# ── 1. La red que borra los documentos que nadie aportó (SOP-1, BA-04) ────


class TestLaRedDeDocumentosNoAportados:
    def test_sin_ningun_soporte_no_toca_la_frase_de_n08(self):
        """Sin nada leído la red no sabe qué falta: de eso se ocupan el freno
        «AFIRMA SIN PROBAR» y el segundo intento. Antes dejaba «EL RIPS Y LOS
        CUALES SE ENCUENTRAN…»."""
        limpio, fuera = _borrar_documentos_no_aportados(N08_1_CRUDA, "")
        assert fuera == []
        assert limpio == N08_1_CRUDA

    @pytest.mark.parametrize("ctx", ["", CTX_PARCIAL], ids=["sin_soportes", "kardex_y_factura"])
    def test_los_cuales_no_es_otro_documento(self, ctx):
        for relativo in ("LOS CUALES", "LAS CUALES"):
            frase = N08_1_CRUDA.replace("LOS CUALES", relativo)
            limpio, _ = _borrar_documentos_no_aportados(frase, ctx)
            assert f"EL RIPS Y {relativo}" not in limpio
            assert "LA HISTORIA CLÍNICA" in limpio

    @pytest.mark.parametrize(
        "frase",
        [
            "SEGÚN LA HISTORIA CLÍNICA, LA PACIENTE INGRESÓ POR URGENCIAS.",
            "LA EPICRISIS, LA CUAL NO FUE APORTADA, ES EXIGIBLE.",
            "LA ENTIDAD EXIGE LA FACTURA DE VENTA, LA ORDEN MÉDICA, LOS RESULTADOS Y EL RIPS.",
            "LA ENTIDAD ECHA DE MENOS LA ORDEN MÉDICA, EL RESULTADO DEL HEMOGRAMA.",
            "EL HOSPITAL OFRECE LA HISTORIA CLÍNICA, LA ORDEN MÉDICA Y EL RESULTADO DEL EXAMEN.",
            "LA AFIRMACIÓN DE QUE NO SE ANEXA LA HISTORIA CLÍNICA, LA ORDEN MÉDICA NI EL "
            "RESULTADO NO SE AJUSTA A LA NORMA.",
        ],
    )
    def test_las_frases_correctas_quedan_enteras(self, frase):
        """Con parte del expediente leído, la red solo toca la relación de lo
        que el escrito dice haber enviado («INCLUYE/ANEXA/APORTA/SE REMITE…»),
        no la lista de la norma, el reclamo de la entidad ni el ofrecimiento."""
        assert _borrar_documentos_no_aportados(frase, CTX_PARCIAL) == (frase, [])

    def test_lo_que_llego_del_servidor_si_cuenta_como_aportado(self):
        frase = "EL EXPEDIENTE INCLUYE LA EPICRISIS, LA HISTORIA CLÍNICA, EL RIPS Y LA FACTURA."
        assert _borrar_documentos_no_aportados(frase, CTX_SERVIDOR) == (frase, [])

    def test_con_soportes_leidos_sigue_quitando_lo_que_no_llego(self):
        """El caso para el que se hizo (prueba 4, 01-09), también con soportes
        leídos del servidor."""
        frase = "EL EXPEDIENTE INCLUYE LA HISTORIA CLÍNICA INTEGRAL, EL KARDEX Y LA FACTURA."
        factura = "═══ SOPORTE AUTO (FEV): FEV_HUS0000999908.pdf ═══\nFACTURA ELECTRÓNICA."
        for ctx in (CTX_PARCIAL, factura):
            limpio, fuera = _borrar_documentos_no_aportados(frase, ctx)
            assert fuera == ["historia clínica"]
            assert limpio == "EL EXPEDIENTE INCLUYE EL KARDEX Y LA FACTURA."
        limpio, fuera = _borrar_documentos_no_aportados(
            "SE ANEXAN LA ORDEN MÉDICA, EL KARDEX Y LA FACTURA.", CTX_PARCIAL
        )
        assert fuera == ["orden médica"]
        assert limpio == "SE ANEXAN EL KARDEX Y LA FACTURA."


# ── 2. El prompt sin soportes no empuja a afirmarlos (SOP-2, BA-12) ───────


class TestElPromptSinSoportes:
    def test_el_agente_clinico_no_dice_esperados_en_el_expediente(self):
        from app.services.multi_agente import orquestar_dictamen

        sin = orquestar_dictamen("SO0801", "NUEVA EPS", cups="902210", sin_soportes=True)
        assert "Soportes esperados en el expediente" not in sin
        assert "ninguno a la vista: ofrécelos, no digas que están" in sin
        con = orquestar_dictamen("SO0801", "NUEVA EPS", cups="902210")
        assert "Soportes esperados en el expediente" in con

    def test_el_motor_le_pasa_la_bandera_al_agente(self, monkeypatch):
        from tests.test_services.test_lo_que_mostro_la_bateria_1775d4c6 import GLOSA_N13, _motor

        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD NO PRECISA QUÉ DOCUMENTO ECHA DE "
            "MENOS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        _r, recibido = _motor(monkeypatch, GLOSA_N13, [escrito])
        user = recibido[0][1]
        assert "[AGENTE CLÍNICO]" in user
        assert "Soportes esperados en el expediente" not in user
        assert "ninguno a la vista" in user

    def test_el_motivo_del_detector_no_dice_que_ya_estan(self):
        from app.services.detector_requiere_soportes import evaluar

        r = evaluar(codigo_glosa="SO0801", texto_glosa=GLOSA_N08, contexto_pdf="")
        assert r["requiere"] is True
        assert "ya están en el expediente" not in r["motivo"]
        assert "precisar cuál echa de menos" in r["motivo"]

    def test_los_soportes_faltantes_se_ofrecen(self):
        from app.services.analizador_motivo_eps import construir_bloque_motivo_eps

        b = construir_bloque_motivo_eps(GLOSA_N08.upper())
        assert "La EPS dice que faltan" in b
        # La EPS nombró la orden médica: se ofrece nombrándola, como dice el
        # system prompt del caso (revisión en contra del 13-10).
        # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrécelo por su nombre»,
        # que la IA copiaba en el escrito; ahora la oración que lo ofrece.
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD" in b
        assert "por su nombre" not in b and "precise cuál echa de menos" not in b
        assert "plena prueba" not in b.lower()
        assert "prueba documental idónea" in b
        assert "EN PRIMER LUGAR" not in b

    def test_la_autorizacion_no_es_un_soporte_faltante(self):
        """N12 (AU2302): «La EPS dice que faltan: AUTORIZACION — refuta con… la
        historia clínica». Una autorización no se refuta con la historia."""
        from app.services.analizador_motivo_eps import extraer_puntos_eps

        d = extraer_puntos_eps("FALTA HISTORIA CLINICA Y NO SE ANEXÓ AUTORIZACION")
        assert any("HISTORIA" in s for s in d["soportes_faltantes"])
        assert not any("AUTORIZ" in s for s in d["soportes_faltantes"])
        assert extraer_puntos_eps("SIN AUTORIZACION DEL SERVICIO")["soportes_faltantes"] == []

    def test_el_esqueleto_so_no_manda_enumerar_lo_que_no_hay(self):
        from app.services.glosa_ia_prompts import SYSTEM_SO

        modulo = SYSTEM_SO.split("MÓDULO: SOPORTES (SO)", 1)[1]
        p2 = modulo.split("P2 ", 1)[1].split("P3 ", 1)[0]
        assert "ESTA FACTURA NO TIENE SOPORTES A LA VISTA" in p2
        assert "precise cuál echa de menos" in p2
        # Regla 8.quaterdecies (d): la historia clínica no se califica de prueba plena.
        assert "plena prueba" not in modulo.lower()
        assert "prueba documental idónea" in modulo


# ── 3. El aviso cita lo que afirma (SOP-8) ────────────────────────────────


class TestElAvisoCitaLaParteQueAfirma:
    ESCRITO = (
        "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES QUE "
        "EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, INTERPUESTA POR NUEVA EPS. "
        + N08_1_CRUDA
        + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    def test_la_posicion_de_lo_que_afirma(self):
        from app.services.few_shot_gold import afirma_soportes, donde_afirma_soportes

        m = donde_afirma_soportes(N08_1_CRUDA)
        assert m is not None
        assert N08_1_CRUDA[m.start() : m.end()].startswith("SE ENCUENTRAN EN EL EXPEDIENTE")
        assert donde_afirma_soportes("LA ENTIDAD NO PRECISA QUÉ DOCUMENTO ECHA DE MENOS.") is None
        assert afirma_soportes(N08_1_CRUDA) is True

    def test_el_aviso_trae_las_palabras_que_afirman(self):
        from app.services.glosa_service import _avisar_si_afirma_soportes_sin_probarlos

        salida = _avisar_si_afirma_soportes_sin_probarlos(
            self.ESCRITO, "SO0801", GLOSA_N08, "", sin_soportes=True
        )
        aviso = salida.split("⚠ AFIRMA SIN PROBAR", 1)[1]
        assert "SE ENCUENTRAN EN EL EXPEDIENTE" in aviso.split("y el motor no vio", 1)[0]

    def test_una_frase_corta_va_entera(self):
        from app.services.glosa_service import _el_escrito_afirma_soportes

        frase = "LA EPICRISIS OBRA EN EL EXPEDIENTE DE LA FACTURA."
        assert _el_escrito_afirma_soportes(f"ESE HUS NO ACEPTA. {frase}") == frase


# ── 4. El banco sin soportes no rellena con otro tema (EF-8) ──────────────


class TestElBancoSinSoportes:
    def test_so_sin_soportes_no_trae_el_pagare_ni_el_triage(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        sin = bloque_banco_respuestas("SO0101", sin_soportes=True)
        assert "PAGARÉ" not in sin
        assert "TRIAGE" not in sin
        assert "SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO" not in sin
        assert "AUSENCIA DE COPIAS DE DOCUMENTOS DE IDENTIDAD" in sin
        assert "encontrarás 1 respuestas" in sin

    @pytest.mark.parametrize("codigo", ["TA0201", "CL0101", "AU0101", "FA0101", "CO0101"])
    def test_las_demas_familias_no_cambian(self, codigo):
        """TA [no, sí, sí] y CL [no, no, sí] (afirma_soportes en sus tres
        ejemplos): elegir dos y después filtrar da lo mismo que antes."""
        from app.services.banco_respuestas_hus import BANCO_HUS, bloque_banco_respuestas
        from app.services.few_shot_gold import afirma_lo_que_dice_un_documento, afirma_soportes

        familia = codigo[:2]
        # 14-10-2026 (batería b5dd0fd1, SM-03): sin soportes también se aparta el
        # ejemplo que dice qué contiene un documento (el de estancia de CL: «LAS
        # NOTAS DE EVOLUCIÓN DIARIA DEMUESTRAN…»). La cuenta sigue igual: elegir
        # dos y después filtrar da lo mismo.
        antes = tuple(
            e
            for e in BANCO_HUS[familia]
            if not afirma_soportes(e) and not afirma_lo_que_dice_un_documento(e)
        )[:2]
        sin = bloque_banco_respuestas(codigo, sin_soportes=True)
        for ejemplo in antes:
            assert ejemplo in sin


# ── 5. El detector ve «RESPALDADO POR LOS DOCUMENTOS» (BA-09, DER-5, EF-9) ─


class TestElDetectorDeSoportesAfirmados:
    @pytest.mark.parametrize(
        "frase",
        [
            N13_1,
            N13_3_ANTERIOR,
            N23_3_ANTERIOR,
            "EL PROCEDIMIENTO ESTÁ SOPORTADO POR LOS DOCUMENTOS REQUERIDOS.",
            "LOS SERVICIOS SE ENCUENTRAN RESPALDADOS POR LAS NOTAS DE ENFERMERÍA.",
            "LAS ATENCIONES ESTÁN RESPALDADAS EN LA EPICRISIS DEL EGRESO.",
            "LA ESTANCIA ESTÁ RESPALDADA CON LOS REGISTROS CLÍNICOS DEL SERVICIO.",
        ],
    )
    def test_afirma_el_documento(self, frase):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(frase) is True

    @pytest.mark.parametrize(
        "frase",
        [
            "LAS TARIFAS APLICADAS SE ENCUENTRAN RESPALDADAS POR LA NORMATIVA VIGENTE.",  # N04-2
            "LA OBJECIÓN NO SE ENCUENTRA RESPALDADA POR LOS DOCUMENTOS DEL CASO.",
            "EL SERVICIO NO ESTÁ RESPALDADO POR LA HISTORIA CLÍNICA QUE RECIBIÓ LA ENTIDAD.",
            "LA ENTIDAD NO PRECISA QUÉ DOCUMENTO ECHA DE MENOS.",
            "EL VALOR ESTÁ RESPALDADO EN EL ORDENAMIENTO JURÍDICO Y EN EL CONTRATO.",
            "EL MEDICAMENTO ESTÁ RESPALDADO POR EL REGISTRO SANITARIO INVIMA.",
            "LA TARIFA COBRADA ESTÁ RESPALDADA POR LOS DOCUMENTOS CONTRACTUALES SUSCRITOS.",
            "EL SISTEMA DE INFORMACIÓN INTEGRADO AL SERVICIO DE URGENCIAS.",
        ],
    )
    def test_no_marca_de_mas(self, frase):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(frase) is False

    def test_el_freno_del_motor_ve_n13_1(self):
        from app.services.glosa_service import _el_escrito_afirma_soportes

        escrito = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {N13_1} SE SOLICITA EL LEVANTAMIENTO."
        assert "RESPALDADO POR LOS DOCUMENTOS REQUERIDOS" in _el_escrito_afirma_soportes(escrito)


# ── 6. El chequeo de la batería (DER-5, SOP-5) ───────────────────────────


def _probar_ia():
    sys.path.insert(0, str(RAIZ / "tools"))
    import probar_ia

    return probar_ia


def _corrida(argumento: str) -> dict:
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"valor_objetado": "$ 286.000", "dictamen": argumento},
    }


class TestElChequeoDeLaBateria:
    CASO = {
        "id": "X13",
        "titulo": "prueba",
        "eps": "NUEVA EPS",
        "glosa": "SO0101 - NO SE APORTA HOJA DE ATENCION DE URGENCIAS - Valor objetado: $ 286.000",
        "codigos": ["SO0101"],
        "chequeos": ["no_afirma_soportes"],
    }

    @pytest.mark.parametrize("frase", [N13_1, N13_3_ANTERIOR, N23_3_ANTERIOR])
    def test_ve_las_mismas_formas_que_el_freno(self, frase):
        pia = _probar_ia()
        arg = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {frase} SE SOLICITA EL LEVANTAMIENTO."
        assert pia.revisar(self.CASO, _corrida(arg))["no_afirma_soportes"]

    def test_las_palabras_de_la_glosa_no_son_del_hospital(self):
        """N19-2 de la batería anterior salió FALLA por «EPICRISIS REGISTRA»,
        que es la glosa repetida en el molde «LA AFIRMACIÓN DE LA AUDITORÍA DE
        QUE… NO SE AJUSTA»."""
        pia = _probar_ia()
        caso = dict(self.CASO, glosa=GLOSA_N19, codigos=["FA0101"])
        assert pia.revisar(caso, _corrida(N19_2_ANTERIOR))["no_afirma_soportes"] is None

    def test_repetir_la_glosa_sin_tildes_tampoco(self):
        """N19-3: «…Y LA EPICRISIS REGISTRA EGRESO AL TERCER DÍA», copiado de
        la glosa, que lo trae sin tilde."""
        pia = _probar_ia()
        caso = dict(self.CASO, glosa=GLOSA_N19, codigos=["FA0101"])
        arg = (
            "ESE HUS NO ACEPTA LA GLOSA FA0101, DADO QUE EL CARGO SE REFIERE A CINCO DÍAS DE "
            "INTERNACIÓN Y LA EPICRISIS REGISTRA EGRESO AL TERCER DÍA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        assert pia.revisar(caso, _corrida(arg))["no_afirma_soportes"] is None

    def test_quitarle_el_no_a_la_glosa_si_es_afirmar(self):
        pia = _probar_ia()
        caso = dict(self.CASO, glosa="SO0101 - NO SE ANEXAN LOS SOPORTES DE LA ESTANCIA")
        arg = "ESE HUS NO ACEPTA. SE ANEXAN LOS SOPORTES DE LA ESTANCIA. SE SOLICITA EL LEVANTAMIENTO."
        assert pia.revisar(caso, _corrida(arg))["no_afirma_soportes"]

    def test_lo_del_hospital_despues_del_molde_si_cuenta(self):
        pia = _probar_ia()
        caso = dict(self.CASO, glosa=GLOSA_N19, codigos=["FA0101"])
        arg = N19_2_ANTERIOR.replace(
            "SE SOLICITA EL LEVANTAMIENTO",
            "LA EPICRISIS OBRA EN EL EXPEDIENTE INSTITUCIONAL. SE SOLICITA EL LEVANTAMIENTO",
        )
        assert pia.revisar(caso, _corrida(arg))["no_afirma_soportes"]


# ── 7. El freno de hechos clínicos y las palabras de la glosa (SOP-5) ─────


class TestElFrenoDeHechosClinicosYLaGlosa:
    def test_n19_2_no_afirma_lo_que_dice_la_epicrisis(self):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert not _afirma_hechos_clinicos_sin_soporte(N19_2_ANTERIOR, False, GLOSA_N19)

    def test_si_le_cambia_el_dato_si_afirma(self):
        """«…REGISTRA EGRESO AL QUINTO DÍA» no es la glosa: el dato es del
        escrito (revisión del 08-10)."""
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        escrito = N19_2_ANTERIOR + " LA EPICRISIS REGISTRA EGRESO AL QUINTO DÍA."
        assert _afirma_hechos_clinicos_sin_soporte(escrito, False, GLOSA_N19)
