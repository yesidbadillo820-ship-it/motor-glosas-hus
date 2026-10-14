"""La revisión en contra del arreglo de soportes de la batería b5dd0fd1 (14-10-2026).

El arreglo del grupo «soportes» (`test_bateria_b5dd_soportes.py`) pasó por un
revisor en contra, que corrió el motor completo con la IA simulada y encontró
diez cosas. Estas pruebas fijan lo que se corrigió (escritos armados con las
frases que encontró el revisor y con las de las baterías; casos inventados, sin
pacientes reales):

- R-01. La oración que ofrece el documento se le dicta a la IA para que la copie,
  y se armaba con lo que precisó la entidad tal cual venía: en la glosa de Mutual
  Ser del juego dorado salía «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD
  EPICRISIS, NO SE APORTA HOJA…, LA ORDEN MEDICA NO TIENE FIRMA LEGIBLE Y EL…»,
  y en B03 «…OSTEOSINTESIS - CAUSAL 4405 - PLACA BLOQUEADA 3». Ahora solo con un
  nombre limpio, con tildes y con el artículo de cada documento; si no, una
  orden que no se copia.
- R-02. El aviso de la orden «por su nombre» copiada marcaba escritos correctos
  («…EXIGE A LA ENTIDAD QUE PRECISE, POR SU NOMBRE Y FOLIO…»), y dejaba NO LISTO
  sin que Yesid hubiera contestado la pregunta de H11. Ahora solo la forma
  copiada, y como aviso.
- R-03. El freno de hechos clínicos sin soportes tomaba por del hospital lo que
  dice la entidad con «OBJETA… PORQUE» y lo que dice la norma («…ANEXO 1…, QUE
  INDICA»).
- R-04. Los nombres genéricos en el freno con soportes, sin esas exclusiones
  (b938 N24-2: el verbo es de la Ley 1438).
- R-05. «No es motivo suficiente», «no es causal de devolución, sino de glosa»:
  no dicen que el documento no sea exigible.
- R-06. «LA ENTIDAD OBJETA PORQUE EL RIPS PRESENTA…» es la entidad.
- R-07. «…SOLO SE RECONOCE CUANDO ESTÁ RESPALDADA…» es la condición de la entidad.
- R-08. La sugerencia que lee el auditor iba recortada y con una orden para la IA.
- R-09. La batería marcaba lo que el motor deja libre.
- R-10. El segundo intento del freno clínico cita la frase que marcó.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.test_services.test_bateria_b5dd_soportes import (
    AFIRMA_DOCUMENTO,
    ANOTACIONES,
    DOC_N08,
    DOC_N13,
    GLOSA_N08,
    GLOSA_N11,
    GLOSA_N13,
    GLOSA_N14,
    GLOSA_N15,
    MARCA_REINTENTO,
    N11_2,
    N15_2,
    NO_EXIGIBLE,
    _motor,
)

RAIZ = Path(__file__).resolve().parents[2]

# ── Las glosas (juego dorado y baterías) ─────────────────────────────────
GLOSA_MUTUAL = (
    "SO0201 - Se glosa porque no se evidencia epicrisis, no se aporta hoja de administracion de "
    "medicamentos, la orden medica no tiene firma legible y el consentimiento informado esta "
    "incompleto. Valor objetado $3.150.000."
)
GLOSA_B01 = (
    "SO0101 - Ausencia, enmendaduras o soportes incompletos - NO SE EVIDENCIA EPICRISIS NI HOJA "
    "DE ADMINISTRACION DE MEDICAMENTOS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 420.000"
)
GLOSA_B02 = (
    "SO0801 - NO SE ADJUNTA LECTURA DE LA TOMOGRAFIA DE CRANEO SIMPLE FIRMADA POR EL RADIOLOGO "
    "- CUPS 879111 - TOMOGRAFIA COMPUTADA DE CRANEO SIMPLE - Valor objetado: $ 310.500"
)
GLOSA_B03 = (
    "SO0601 - NO SE ADJUNTA FACTURA DE COMPRA DEL MATERIAL DE OSTEOSINTESIS - CAUSAL 4405 - "
    "PLACA BLOQUEADA 3.5 MM X 6 ORIFICIOS - Valor objetado: $ 1.250.000"
)
# La SO0801 sin documento nombrado con que el revisor corrió E6.
GLOSA_N08_GENERICA = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - FALTAN SOPORTES DEL SERVICIO - CUPS 902210 - HEMOGRAMA IV - Valor objetado: "
    "$ 23.800"
)
GLOSA_N18 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes presenta "
    "diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA "
    "EPICRISIS REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 572.000"
)
GLOSA_N23 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
)

# ── Los escritos del revisor en contra (rev_sop_h/esc) ───────────────────
_ENCABEZADO_N08 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES QUE "
    "EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, INTERPUESTA POR NUEVA EPS, RESPECTO DEL "
    "HEMOGRAMA IV (CUPS 902210) POR VALOR OBJETADO DE $ 23.800. "
)
_ENCABEZADO_N23 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA EPICRISIS "
    "QUE SOPORTA LA ESTANCIA, INTERPUESTA POR NUEVA EPS, POR VALOR OBJETADO DE $ 90.000 SOBRE LA "
    "INTERNACIÓN GENERAL (CUPS 129A02). "
)
_CIERRE = " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
E1_N14 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE CAMPO(S) DE RIPS CON INCONSISTENCIAS "
    "RESPECTO A LA ATENCIÓN PRESTADA, INTERPUESTA POR FAMISANAR EPS, POR VALOR OBJETADO DE "
    "$ 52.000 SOBRE LA CONSULTA DE CONTROL POR ESPECIALISTA (CUPS 890302). LA ENTIDAD OBJETA "
    "PORQUE EL RIPS PRESENTA UNA FINALIDAD QUE A SU JUICIO NO CORRESPONDE, SIN SEÑALAR CUÁL "
    "DEBIÓ REPORTARSE. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL RIPS DE LA FACTURA PARA "
    "QUE LO VERIFIQUE." + _CIERRE
)
E2_N19 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE DIFERENCIA ENTRE LAS CANTIDADES "
    "FACTURADAS Y LOS SOPORTES DE LA ESTANCIA, INTERPUESTA POR NUEVA EPS, POR VALOR OBJETADO DE "
    "$ 572.000 SOBRE LA INTERNACIÓN GENERAL (CUPS 129A02). LA AUDITORÍA OBJETA DOS DÍAS "
    "PORQUE, SEGÚN LA EPICRISIS, EL EGRESO FUE AL TERCER DÍA. EL HOSPITAL VERIFICARÁ EL "
    "REGISTRO DE CADA DÍA DE ESTANCIA Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO SE CONFIRME."
)
E3_N23 = (
    _ENCABEZADO_N23 + "LA EPS ALEGA QUE LA ESTANCIA SOLO SE RECONOCE CUANDO ESTÁ RESPALDADA POR "
    "LA EPICRISIS. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS DE LA ESTANCIA."
    + _CIERRE
)
E4_N08 = (
    _ENCABEZADO_N08 + "LA DOCUMENTACIÓN DE SOPORTE EXIGIBLE SE RELACIONA EN EL ANEXO 1 DE LA "
    "RESOLUCIÓN 1885 DE 2024, QUE INDICA LOS DOCUMENTOS DE CADA SERVICIO. EL HOSPITAL PONE A "
    "DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y EL RESULTADO DEL HEMOGRAMA." + _CIERRE
)
E5_N23 = (
    _ENCABEZADO_N23 + "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS DE LA ESTANCIA, "
    "DOCUMENTO QUE LA ENTIDAD SEÑALÓ POR SU NOMBRE EN LA GLOSA." + _CIERRE
)
E6_N08 = (
    _ENCABEZADO_N08 + "EL HOSPITAL OFRECE LOS SOPORTES DE LA ATENCIÓN Y EXIGE A LA ENTIDAD QUE "
    "PRECISE, POR SU NOMBRE Y FOLIO, CUÁL DOCUMENTO ECHA DE MENOS." + _CIERRE
)
E7_N08 = (
    _ENCABEZADO_N08 + "LA FALTA DEL RESULTADO DEL HEMOGRAMA NO ES CAUSAL DE DEVOLUCIÓN DE LA "
    "FACTURA, SINO A LO SUMO DE GLOSA, Y EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN "
    "MÉDICA Y EL RESULTADO DEL HEMOGRAMA." + _CIERRE
)
E8_N08 = (
    _ENCABEZADO_N08 + "LA AUSENCIA DE LA ORDEN MÉDICA NO ES MOTIVO SUFICIENTE PARA DESCONOCER UN "
    "SERVICIO QUE SÍ SE PRESTÓ, Y EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y "
    "EL RESULTADO DEL HEMOGRAMA." + _CIERRE
)
# b938 N24-2, la frase del freno con soportes (R-04).
N24_2_B938 = (
    "EN VIRTUD DE LA RESOLUCIÓN 1995 DE 1999, ARTÍCULO 1, SE REAFIRMA QUE LA HISTORIA CLÍNICA ES "
    "DOCUMENTO DE PLENA PRUEBA Y REÚNE TODOS LOS REGISTROS DE LA ATENCIÓN, Y LA LEY 1438 DE "
    "2011, ARTÍCULO 57, ESTABLECE QUE LA CARGA DE PRUEBA DE LA ENTIDAD RECAE EN EL REQUERIMIENTO "
    "DE SOPORTES ESPECÍFICOS, NO EN SUPOSICIONES."
)
# Lo que el motor leyó en el caso del revisor: solo la factura (h_fac.py, SOLO_FACTURA=1).
SOLO_LA_FACTURA = (
    "FACTURA ELECTRONICA DE VENTA No. HUS0000999931 E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER "
    "Detalle: 129A02 INTERNACION GENERAL valor 200.000. Total factura: 250.000."
)


# ═══════════════════════════════════════════════════════════════════════
#  R-01 · La oración solo con un nombre limpio, con tildes y artículos
# ═══════════════════════════════════════════════════════════════════════


class TestLaOracionConUnNombreLimpio:
    @pytest.mark.parametrize(
        "glosa, oracion",
        [
            (
                GLOSA_N13,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE URGENCIAS",
            ),
            (
                GLOSA_N08,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y EL RESULTADO DEL "
                "HEMOGRAMA",
            ),
            (
                GLOSA_B01,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS Y LA HOJA DE "
                "ADMINISTRACIÓN DE MEDICAMENTOS DE LA ESTANCIA",
            ),
            (
                GLOSA_B02,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DE LA TOMOGRAFÍA DE "
                "CRÁNEO SIMPLE FIRMADA POR EL RADIÓLOGO",
            ),
            # Lo de después del « - » es otra columna de la glosa (la causal, el ítem).
            (
                GLOSA_B03,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA FACTURA DE COMPRA DEL MATERIAL "
                "DE OSTEOSÍNTESIS",
            ),
        ],
        ids=["N13", "N08", "B01", "B02", "B03"],
    )
    def test_con_lo_que_precisa_cada_glosa(self, glosa, oracion):
        from app.services.glosa_ia_prompts import oracion_que_lo_ofrece
        from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

        assert oracion_que_lo_ofrece(documento_que_ya_preciso(glosa)) == oracion

    def test_mutual_ser_no_se_dicta(self):
        """La glosa del juego dorado (mutual_ser_so0201_cuatro_objeciones): lo que
        precisó la entidad trae su objeción y termina en «…». No hay oración que
        copiar: la IA recibe la orden que no se copia."""
        from app.services.glosa_ia_prompts import (
            _OFRECELO_SIN_LA_ORACION,
            ofrecelo_con_la_oracion,
            oracion_que_lo_ofrece,
        )
        from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

        doc = documento_que_ya_preciso(GLOSA_MUTUAL)
        assert "NO SE APORTA" in doc.upper()  # el dato de entrada es el del revisor
        assert oracion_que_lo_ofrece(doc) == ""
        orden = ofrecelo_con_la_oracion(doc)
        assert orden == _OFRECELO_SIN_LA_ORACION
        assert "con esta oración" not in orden and "NO SE APORTA" not in orden.upper()

    @pytest.mark.parametrize(
        "documento",
        [
            "EPICRISIS, NO SE APORTA HOJA DE ADMINISTRACION",
            "LA ORDEN MEDICA NO TIENE FIRMA LEGIBLE",
            "CONSENTIMIENTO INFORMADO ESTA INCOMPLETO",
            "EPICRISIS Y EL…",
            "HOJA DE GASTOS: TODA LA ESTANCIA",
            "X" * 95,
        ],
    )
    def test_lo_que_no_es_un_nombre_limpio(self, documento):
        from app.services.glosa_ia_prompts import oracion_que_lo_ofrece

        assert oracion_que_lo_ofrece(documento) == ""

    def test_mutual_ser_de_punta_a_punta(self, monkeypatch):
        """El system y el user de la llamada: ni la oración rota ni «con esta
        oración» con el texto de la objeción; sí la orden que no se copia."""
        from app.services.glosa_ia_prompts import _OFRECELO_SIN_LA_ORACION

        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0201. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA "
            "EPICRISIS Y LA HOJA DE ADMINISTRACIÓN DE MEDICAMENTOS." + _CIERRE
        )
        _r, recibido = _motor(monkeypatch, GLOSA_MUTUAL, [escrito], eps="MUTUAL SER")
        system, user = recibido[0]
        for texto in (system, user):
            assert "DE LA ENTIDAD EPICRISIS, NO SE APORTA" not in texto
            assert "FIRMA LEGIBLE Y EL…" not in texto.replace("…»", "")
        assert _OFRECELO_SIN_LA_ORACION in system

    def test_el_respaldo_y_el_aviso_sin_nombre_limpio(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services import anexos_soportes as an
        from app.services.glosa_ia_prompts import (
            _OFRECELO_SIN_LA_ORACION,
            fallback_sin_soportes,
            get_system_prompt,
        )
        from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso
        from tests.test_services.test_bateria_b5dd_soportes import _SinExpediente

        monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
        doc = documento_que_ya_preciso(GLOSA_MUTUAL)
        for texto in (
            get_system_prompt("SO", "MUTUAL SER", documento_que_precisa=doc),
            fallback_sin_soportes(documento_que_precisa=doc),
            an.aviso_de_expediente_vacio(
                "HUS0000999931", hay_documentos=False, documento_que_precisa=doc
            ),
        ):
            assert "PONE A DISPOSICIÓN DE LA ENTIDAD EPICRISIS, NO SE" not in texto
            assert _OFRECELO_SIN_LA_ORACION in texto or (
                "lo ofrece con una oración que empieza con" in texto
            )


# ═══════════════════════════════════════════════════════════════════════
#  R-02 · La orden «por su nombre»: solo la forma copiada, y como aviso
# ═══════════════════════════════════════════════════════════════════════


class TestLaOrdenCopiadaSoloAvisa:
    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL OFRECE LOS SOPORTES DE LA ATENCIÓN Y EXIGE A LA ENTIDAD QUE PRECISE, POR "
            "SU NOMBRE Y FOLIO, CUÁL DOCUMENTO ECHA DE MENOS.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS DE LA ESTANCIA, DOCUMENTO "
            "QUE LA ENTIDAD SEÑALÓ POR SU NOMBRE EN LA GLOSA.",
            "LOS SOPORTES APORTADOS…, QUE LA ENTIDAD NO IDENTIFICA POR SU NOMBRE NI POR SU FOLIO.",
            "EL MEDICAMENTO SUMINISTRADO, FACTURADO POR SU NOMBRE Y CÓDIGO CUM, CORRESPONDE.",
            "EL HOSPITAL OFRECE A LA ENTIDAD LA EPICRISIS POR SU NOMBRE Y FOLIO.",
        ],
    )
    def test_lo_que_no_es_la_orden_copiada(self, frase):
        from app.services.glosa_service import orden_de_ofrecerlo_por_nombre

        assert orden_de_ofrecerlo_por_nombre(frase) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "OFRECEMOS LA HOJA DE ATENCIÓN DE URGENCIAS POR SU NOMBRE EN CASO DE SER REQUERIDA.",
            "LA HOJA DE ATENCIÓN DE URGENCIAS PUEDE SER OFRECIDA POR NOMBRE.",
            "LOS DOCUMENTOS SOLICITADOS PUEDEN SER PROPORCIONADOS DE INMEDIATO POR NOMBRE.",
            "EL HUS PUEDE OFRECER DICHOS DOCUMENTOS POR SU NOMBRE.",
            "EL HOSPITAL OFRECE LA ORDEN MÉDICA Y EL RESULTADO DEL HEMOGRAMA POR SU NOMBRE.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS POR SU NOMBRE.",
        ],
    )
    def test_la_forma_copiada_si(self, frase):
        from app.services.glosa_service import orden_de_ofrecerlo_por_nombre

        assert orden_de_ofrecerlo_por_nombre(frase)

    def test_ya_no_es_una_anotacion_del_prompt(self):
        from app.services.glosa_service import anotaciones_del_prompt

        assert anotaciones_del_prompt("EL HUS PUEDE OFRECER DICHOS DOCUMENTOS POR SU NOMBRE.") == []
        # Control: las anotaciones de siempre siguen.
        assert anotaciones_del_prompt("ESE HUS (≈55 PALABRAS) NO ACEPTA.")

    @pytest.mark.parametrize(
        "glosa, escrito",
        [(GLOSA_N08_GENERICA, E6_N08), (GLOSA_N23, E5_N23)],
        ids=["E6-N08-generica", "E5-N23"],
    )
    def test_los_escritos_correctos_salen_listos(self, monkeypatch, glosa, escrito):
        r, recibido = _motor(monkeypatch, glosa, [escrito])
        assert ANOTACIONES not in (r.motivos_bloqueo or [])
        assert "EL ESCRITO REPITE UNA ORDEN DEL MOTOR" not in r.dictamen
        assert len(recibido) == 1

    def test_el_aviso_no_llega_al_papel_de_la_entidad(self):
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo

        dictamen = (
            '<div style="white-space:pre-wrap">ESE HUS NO ACEPTA LA GLOSA.</div>'
            '<div style="background:#fef3c7;border-left:4px solid #d97706;"><h4>⚠ EL ESCRITO '
            "REPITE UNA ORDEN DEL MOTOR («POR SU NOMBRE»)</h4><p>Dentro…</p></div>"
        )
        papel = quitar_cuadros_de_trabajo(dictamen)
        assert "ESE HUS NO ACEPTA LA GLOSA" in papel and "ORDEN DEL MOTOR" not in papel


# ═══════════════════════════════════════════════════════════════════════
#  R-03 · Lo que dice la entidad con «porque» y lo que dice la norma
# ═══════════════════════════════════════════════════════════════════════


class TestElFrenoClinicoSinSoportes:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA AUDITORÍA OBJETA DOS DÍAS PORQUE, SEGÚN LA EPICRISIS, EL EGRESO FUE AL TERCER DÍA.",
            "LA EPS GLOSA LA ESTANCIA PORQUE, SEGÚN LA EPICRISIS, EL EGRESO FUE ANTES.",
            "LA DOCUMENTACIÓN DE SOPORTE EXIGIBLE SE RELACIONA EN EL ANEXO 1 DE LA RESOLUCIÓN "
            "1885 DE 2024, QUE INDICA LOS DOCUMENTOS DE CADA SERVICIO.",
            "LOS SOPORTES CLÍNICOS EXIGIBLES SON LOS QUE LA RESOLUCIÓN 1885 DE 2024 INDICA PARA "
            "CADA SERVICIO.",
            "EL REGISTRO CLÍNICO, SEGÚN LA RESOLUCIÓN 1995 DE 1999, Y LA NORMA INDICA QUE DEBE "
            "DILIGENCIARSE EN FORMA CLARA.",
            "LA DOCUMENTACIÓN DE SOPORTE EXIGIBLE ES LA QUE INDICA EL ANEXO TÉCNICO.",
        ],
    )
    def test_no_lo_afirma_el_hospital(self, frase):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert not _afirma_hechos_clinicos_sin_soporte(frase, False)

    @pytest.mark.parametrize(
        "frase",
        [
            # La norma con preposición: el verbo sigue siendo de la historia.
            "LA HISTORIA CLÍNICA, CONFORME A LA RESOLUCIÓN 1995 DE 1999, REGISTRA QUE EL PACIENTE "
            "INGRESÓ POR URGENCIAS.",
            # Exigibles, pero el verbo es del hospital (MG-02).
            "LOS SOPORTES CLÍNICOS REQUERIDOS RESPALDAN LA PRESTACIÓN DEL SERVICIO.",
            # La entidad objeta, y después vuelve a hablar el hospital.
            "LA EPS OBJETA LA ESTANCIA PORQUE FALTA LA EPICRISIS, PERO LA HISTORIA CLÍNICA "
            "REGISTRA EL EGRESO AL TERCER DÍA.",
            # «QUE» suelto después de lo objetado no es la entidad hablando.
            "LA EPS OBJETA EL SERVICIO QUE LA HISTORIA CLÍNICA REGISTRA COMO PRESTADO.",
            "EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE RECIBIÓ UNA CONSULTA DE SEGUIMIENTO.",
        ],
    )
    def test_lo_que_sigue_frenado(self, frase):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert _afirma_hechos_clinicos_sin_soporte(frase, False)

    @pytest.mark.parametrize(
        "glosa, escrito",
        [(GLOSA_N19, E2_N19), (GLOSA_N08, E4_N08)],
        ids=["E2-N19-formula-MG01", "E4-N08-anexo"],
    )
    def test_los_escritos_del_revisor(self, monkeypatch, glosa, escrito):
        r, _ = _motor(monkeypatch, glosa, [escrito])
        assert AFIRMA_DOCUMENTO not in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-04 · Los nombres genéricos con soportes leídos, con las exclusiones
# ═══════════════════════════════════════════════════════════════════════


class TestElFrenoConSoportes:
    def test_b938_n24_2_con_la_factura_sola(self):
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        assert _familias_afirmadas_sin_respaldo(N24_2_B938, SOLO_LA_FACTURA) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD NO PRECISA QUÉ DOCUMENTACIÓN DE SOPORTE ECHA DE MENOS NI EN QUÉ FOLIO SE "
            "REGISTRA LA FALTA.",
            "LA DOCUMENTACIÓN DE SOPORTE EXIGIBLE SE RELACIONA EN EL ANEXO 1 DE LA RESOLUCIÓN "
            "1885 DE 2024, QUE INDICA LOS DOCUMENTOS DE CADA SERVICIO.",
        ],
    )
    def test_lo_generico_que_no_afirma(self, frase):
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        assert _familias_afirmadas_sin_respaldo(frase, SOLO_LA_FACTURA) == []

    def test_lo_que_sigue_frenado_con_soportes(self):
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        assert _familias_afirmadas_sin_respaldo(
            "EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE RECIBIÓ LA CONSULTA.", SOLO_LA_FACTURA
        ) == ["historia clínica"]
        assert _familias_afirmadas_sin_respaldo(N11_2, SOLO_LA_FACTURA) == ["documentación clínica"]
        # Los nombres de antes, como estaban: aunque lo diga la entidad.
        assert _familias_afirmadas_sin_respaldo(
            "LA EPS SOSTIENE QUE LA EPICRISIS REGISTRA EL EGRESO.", SOLO_LA_FACTURA
        ) == ["epicrisis"]


# ═══════════════════════════════════════════════════════════════════════
#  R-05 · «No es causal válida de glosa», y no más ancho
# ═══════════════════════════════════════════════════════════════════════


GLOSA_SO0101_EPICRISIS = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
)


class TestNoEsCausalDeGlosa:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA FALTA DEL RESULTADO DEL HEMOGRAMA NO ES CAUSAL DE DEVOLUCIÓN DE LA FACTURA, SINO "
            "A LO SUMO DE GLOSA.",
            "LA AUSENCIA DE LA ORDEN MÉDICA NO ES MOTIVO SUFICIENTE PARA DESCONOCER UN SERVICIO "
            "QUE SÍ SE PRESTÓ.",
            "LA AUSENCIA DE LA ORDEN MÉDICA NO ES CAUSAL DE GLOSA JUSTIFICADA PARA NEGAR EL PAGO.",
            "LA AUSENCIA DE LA ORDEN MÉDICA NO ES CAUSAL VÁLIDA DE GLOSA SINO DE DEVOLUCIÓN.",
        ],
    )
    def test_lo_que_no_se_frena(self, frase):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        assert frase_que_lo_llama_no_exigible(frase, GLOSA_N08, DOC_N08) == {}

    def test_so0101_no_es_motivo(self):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        frase = "LA FALTA DE LA EPICRISIS NO ES MOTIVO PARA DESCONOCER LOS DÍAS DE ESTANCIA."
        assert frase_que_lo_llama_no_exigible(frase, GLOSA_SO0101_EPICRISIS, "EPICRISIS") == {}

    @pytest.mark.parametrize(
        "frase",
        [
            "LA AUSENCIA DE LA ORDEN MÉDICA Y DEL RESULTADO DEL HEMOGRAMA NO CONFIGURA UNA CAUSA "
            "DE GLOSA VÁLIDA.",
            "LA FALTA DEL RESULTADO DEL HEMOGRAMA NO CONSTITUYE CAUSAL LEGÍTIMA DE GLOSA.",
            "LA AUSENCIA DE LA ORDEN MÉDICA NO ES UNA CAUSAL DE GLOSA PROCEDENTE.",
            "LA AUSENCIA DE LA ORDEN MÉDICA NO CONSTITUYE CAUSAL VÁLIDA DE OBJECIÓN.",
        ],
    )
    def test_lo_que_sigue_frenado(self, frase):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        assert frase_que_lo_llama_no_exigible(frase, GLOSA_N08, DOC_N08)

    @pytest.mark.parametrize("escrito", [E7_N08, E8_N08], ids=["E7", "E8"])
    def test_los_escritos_del_revisor(self, monkeypatch, escrito):
        r, recibido = _motor(monkeypatch, GLOSA_N08, [escrito])
        assert NO_EXIGIBLE not in (r.motivos_bloqueo or [])
        assert len(recibido) == 1


# ═══════════════════════════════════════════════════════════════════════
#  R-06 · «PRESENTA» en boca de la entidad
# ═══════════════════════════════════════════════════════════════════════


class TestElRipsQuePresenta:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD OBJETA PORQUE EL RIPS PRESENTA UNA FINALIDAD QUE A SU JUICIO NO "
            "CORRESPONDE.",
            "LA GLOSA SE FUNDA EN QUE EL RIPS PRESENTA UN ERROR EN EL CAMPO DE FINALIDAD.",
            "EL RIPS PRESENTA INCONSISTENCIAS EN LA FINALIDAD, SEGÚN LA EPS.",
        ],
    )
    def test_no_es_el_hospital(self, frase):
        from app.services.extractor_folios import afirmaciones_del_rips

        assert afirmaciones_del_rips(frase) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "EL RIPS PRESENTA LA ESTRUCTURA ESTABLECIDA EN LA RESOLUCIÓN 948/2026.",
            "LA EPS OBJETA LA CONSULTA, PERO EL RIPS CUMPLE CON LA ESTRUCTURA.",
        ],
    )
    def test_lo_que_sigue_frenado(self, frase):
        from app.services.extractor_folios import afirmaciones_del_rips

        assert afirmaciones_del_rips(frase)

    def test_e1_n14_sale_como_antes(self, monkeypatch):
        import datetime

        r, recibido = _motor(
            monkeypatch, GLOSA_N14, [E1_N14], eps="FAMISANAR EPS", fecha=datetime.date(2026, 9, 15)
        )
        assert len(recibido) == 1
        assert "Un hallazgo GRAVE en la revisión de citas" not in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-07 · «CUANDO» sin coma es la condición de la entidad
# ═══════════════════════════════════════════════════════════════════════


class TestCuando:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPS ALEGA QUE LA ESTANCIA SOLO SE RECONOCE CUANDO ESTÁ RESPALDADA POR LA EPICRISIS.",
            "LA ENTIDAD SOSTIENE QUE EL SERVICIO SOLO SE PAGA CUANDO ESTÁ SOPORTADO EN LA HISTORIA "
            "CLÍNICA.",
            "SEGÚN LA EPS, EL COBRO PROCEDE CUANDO ESTÁ RESPALDADO POR LA ORDEN MÉDICA.",
        ],
    )
    def test_la_condicion_de_la_entidad(self, frase):
        from app.services.few_shot_gold import afirma_soportes

        assert not afirma_soportes(frase)

    def test_con_coma_vuelve_el_hospital(self):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(
            "LA EPS SEÑALA QUE FALTA LA EPICRISIS, CUANDO EL SERVICIO ESTÁ RESPALDADO POR LA "
            "HISTORIA CLÍNICA."
        )

    def test_e3_n23(self, monkeypatch):
        r, _ = _motor(monkeypatch, GLOSA_N23, [E3_N23])
        assert "Dice que aportó soportes pero no señala ninguno" not in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-08 · La sugerencia que lee el auditor
# ═══════════════════════════════════════════════════════════════════════


def test_la_sugerencia_de_la_afirmacion_sin_soporte():
    from app.services.citation_verifier import verificar_citas

    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101. LA HISTORIA CLÍNICA REGISTRA QUE EL PACIENTE INGRESÓ "
        "POR URGENCIAS." + _CIERRE
    )
    r = verificar_citas(escrito, eps="NUEVA EPS", evidencia=GLOSA_N13)
    (sugerencia,) = [
        i["sugerencia"] for i in r.get("issues") or [] if i.get("tipo") == "AFIRMACION_SIN_SOPORTE"
    ]
    assert sugerencia.endswith(
        "ofrezca el documento que la entidad echa de menos, sin decir qué dice (ella ya lo "
        "precisó); por ejemplo: EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN "
        "DE URGENCIAS."
    )
    # Ni la orden para la IA ni el pedazo recortado de la otra sugerencia.
    assert "sin comillas" not in sugerencia and "con esta oración" not in sugerencia
    assert "Ella ya lo precisó, sin decir" not in sugerencia


# ═══════════════════════════════════════════════════════════════════════
#  R-09 · La batería mide lo mismo que el motor
# ═══════════════════════════════════════════════════════════════════════


class TestLaBateriaYElMotor:
    @pytest.fixture(scope="class")
    def pia(self):
        sys.path.insert(0, str(RAIZ / "tools"))
        import probar_ia

        return probar_ia

    def test_n18_2_lo_que_el_motor_deja_libre(self, pia):
        """b938 N18-2: lo que alega la entidad (el motor no lo cuenta)."""
        frase = (
            "ANTICIPAMOS QUE LA EPS PODRÁ SOSTENER QUE LA ÚNICA NOTA DE EVOLUCIÓN INDICA "
            "DUPLICIDAD, PERO LA NORMATIVA PERMITE REGISTROS ÚNICOS."
        )
        assert pia._soportes_afirmados(frase, GLOSA_N18) is None

    def test_n18_3_la_bateria_marca_lo_mismo_que_el_motor(self, pia):
        """b1009 N18-3: la forma propia de la batería («SE ADJUNTA») ya no lo
        cuenta, porque lo dice la entidad. Lo que queda es lo mismo que marca el
        freno del motor (`few_shot_gold.donde_afirma_soportes`, que ese escrito ya
        tenía como «Dice que aportó soportes» desde 13d9d10b): batería y motor
        miden lo mismo."""
        from app.services.few_shot_gold import donde_afirma_soportes

        frase = (
            "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN DE CONSULTAS DE CONTROL "
            "POR ESPECIALISTA, RESPECTO DEL CUAL LA ENTIDAD PAGADORA OBJETA $ 52.000, DADO QUE SE "
            "FACTURARON DOS CONSULTAS EL MISMO DÍA CON EL MISMO PROFESIONAL Y SOLO SE ADJUNTA UNA "
            "NOTA DE EVOLUCIÓN, LO QUE NO CONSTITUYE UNA CAUSA LEGÍTIMA DE DESCUENTO."
        )
        de_la_bateria = [m.span() for m in pia._candidatos_de_soportes(frase)]
        del_motor = donde_afirma_soportes(frase)
        assert del_motor and de_la_bateria == [del_motor.span()]

    def test_control_lo_que_si_afirma(self, pia):
        assert pia._soportes_afirmados(
            "LA NOTA DE EVOLUCIÓN INDICA DOS ATENCIONES DISTINTAS.", GLOSA_N18
        )
        assert pia._soportes_afirmados("LOS SOPORTES SE ADJUNTAN. SE ANEXA LA EPICRISIS.", "")


# ═══════════════════════════════════════════════════════════════════════
#  R-10 · El segundo intento cita la frase que marcó el freno clínico
# ═══════════════════════════════════════════════════════════════════════


class TestElPedidoDelFrenoClinico:
    def test_n15_2(self, monkeypatch):
        _r, recibido = _motor(monkeypatch, GLOSA_N15, [N15_2], eps="COMPENSAR")
        assert len(recibido) >= 2 and MARCA_REINTENTO in recibido[1][1]
        pedido = recibido[1][1]
        assert "EL REGISTRO DE ATENCIÓN INDICA" in pedido
        assert "el registro de atención, las notas de evolución" in pedido

    def test_n11_2(self, monkeypatch):
        _r, recibido = _motor(monkeypatch, GLOSA_N11, [N11_2], eps="POSITIVA")
        assert len(recibido) >= 2
        pedido = recibido[1][1]
        assert "SEGÚN LA NORMATIVA VIGENTE Y LA DOCUMENTACIÓN CLÍNICA" in pedido
        assert "«según» o «de acuerdo con»" in pedido

    def test_el_pedazo(self):
        from app.services.glosa_service import (
            donde_afirma_hechos_clinicos,
            pedazo_de_la_afirmacion_clinica,
        )

        m = donde_afirma_hechos_clinicos(N15_2, GLOSA_N15)
        pedazo = pedazo_de_la_afirmacion_clinica(m)
        assert "EL REGISTRO DE ATENCIÓN INDICA" in pedazo and len(pedazo) <= 205


def test_la_oracion_del_n13_sigue(monkeypatch):
    """Control: con un nombre limpio, todo sigue como en el arreglo de la mañana."""
    from app.services.glosa_ia_prompts import como_ofrecer_el_soporte

    pedido = como_ofrecer_el_soporte(documento_que_precisa=DOC_N13)
    assert (
        "ofrécelo con esta oración, sin comillas: EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD "
        "LA HOJA DE ATENCIÓN DE URGENCIAS" in pedido
    )
    from tests.test_services.test_bateria_b5dd_soportes import N13_3

    _r, recibido = _motor(monkeypatch, GLOSA_N13, [N13_3])
    assert "LA HOJA DE ATENCIÓN DE URGENCIAS" in recibido[0][0]
