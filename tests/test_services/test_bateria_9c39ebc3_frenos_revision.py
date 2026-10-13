"""Lo que encontró la revisión en contra de la batería 9c39ebc3 en los frenos (13-10-2026).

Un freno no reescribe nada: solo MARCA el escrito (segundo intento a la IA y,
si insiste, NO LISTO). La revisión en contra del cambio de la batería 9c39ebc3
encontró cinco frenos que marcaban de más o de menos:

1. R2-01. El freno de la tarifa sin cifra frenaba escritos sin ninguna
   afirmación de conformidad, porque la forma nueva del 13-10 («FACTURADO
   SEGÚN… TARIFA») aceptaba seis palabras cualesquiera antes de TARIFA: «EL
   SERVICIO FACTURADO CON CUPS 871121 SE RIGE POR LA TARIFA SOAT…» (justo lo que
   pide el segundo intento), «…CUYA TARIFA OBJETA LA ENTIDAD», «…LIQUIDADO CON
   UNA TARIFA DISTINTA». Ahora TARIFA va pegada a la preposición.
2. R2-02. El freno de los soportes afirmados tomaba por afirmación lo que exige
   la norma («TODA ESTANCIA FACTURADA DEBE ESTAR RESPALDADA POR LA EPICRISIS, Y
   EL HOSPITAL OFRECE LA EPICRISIS…», la salida aprobada el 30-09) y lo que dice
   la entidad («LA ENTIDAD SOSTIENE QUE LA ESTANCIA, SOPORTADA EN LA
   EPICRISIS…»).
3. R2-05. «…SE ENCUENTRA FUNDAMENTADO EN LOS SOPORTES LEGÍTIMOS DEL EXPEDIENTE,
   INCLUYENDO LA HISTORIA CLÍNICA…» (b941 N14-2), sin ningún soporte a la vista,
   salía LISTO. Decisión de Yesid del 09-10: soportes afirmados sin soportes =
   NO LISTO.
4. R5-06. Los frenos del cobro doble y de las cantidades contaban cualquier «LA
   EPS NO PRESENTÓ / NO HA APORTADO / DEBE PROBAR…», hablara de lo que hablara:
   la objeción fuera de término, la pertinencia, la afiliación, y las
   plantillas TA-G02 y TA-G07 del banco. Lo que decidió Yesid (13-10 y 09-10)
   es negar el cobro doble o la diferencia sin el registro. Ahora esas piezas
   cuentan solo si la oración habla del tema; la carga a secas («LA CARGA DE LA
   PRUEBA RECAE EN LA EPS») sigue contando.
5. R2-04. «LEY 1438 DE 2011, ARTÍCULOS 56 Y 57, QUE REGULAN EL TRÁMITE DE LAS
   GLOSAS» acusaba al art. 56 de una atribución falsa, cuando el tema se le
   atribuye a los dos juntos y el 57 sí lo trata.

Cada prueba de un arreglo falla con el código de antes (ff4a82c4). Las de
control comprueban que lo que debía seguir frenándose se sigue frenando, con
las frases reales de las baterías 9c39ebc3 (b1013) y 1775d4c6 (b941). Las
glosas de esas baterías son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import tools.probar_ia as probar_ia
from app.services.citation_verifier import verificar_citas
from app.services.few_shot_gold import afirma_soportes
from app.services.glosa_service import (
    _el_escrito_afirma_soportes,
    _glosa_de_tarifa_sin_una_cifra,
    _niega_la_diferencia,
    _niega_la_duplicidad,
)

_RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((_RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}


# ── 1. R2-01: la tarifa sin cifra ─────────────────────────────────────────


class TestLaTarifaSinCifra:
    """La forma del participio («FACTURADO SEGÚN LA TARIFA») sin holgura."""

    # Ninguno afirma que el valor sea el de la tarifa; los tres salían NO LISTO
    # con el motor completo y la glosa N22.
    NO_AFIRMAN = [
        # Lo que pide el segundo intento: decir qué tarifa rige, sin afirmar que
        # el valor coincide.
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 5.500. EL SERVICIO FACTURADO CON CUPS 871121 "
        "SE RIGE POR LA TARIFA SOAT UVB VIGENTE MENOS 5% DEL CONTRATO. SE SOLICITA A LA ENTIDAD "
        "QUE EXHIBA LA LIQUIDACIÓN CON QUE CALCULA SU OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE "
        "LA GLOSA.",
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 5.500. EL SERVICIO FACTURADO CON CUPS 871121, "
        "CUYA TARIFA OBJETA LA ENTIDAD, NO TRAE LA LIQUIDACIÓN DE LA ENTIDAD. SE SOLICITA A LA "
        "ENTIDAD QUE EXHIBA LA LIQUIDACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 5.500. LA ENTIDAD RECONOCE EL SERVICIO "
        "LIQUIDADO CON UNA TARIFA DISTINTA A LA DEL CONTRATO Y NO EXHIBE SU LIQUIDACIÓN. SE "
        "SOLICITA A LA ENTIDAD QUE EXHIBA LA LIQUIDACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA.",
    ]

    @pytest.mark.parametrize("escrito", NO_AFIRMAN, ids=["se_rige", "cuya_tarifa", "otra_tarifa"])
    def test_lo_que_no_afirma_conformidad_no_se_frena(self, escrito):
        assert _glosa_de_tarifa_sin_una_cifra(escrito, "TA0801") == ""

    @pytest.mark.parametrize(
        "escrito",
        [
            # b1013 N22-3, el caso que trajo la forma del participio.
            "ESE HUS NO ACEPTA LA GLOSA TA0801. EL VALOR OBJETADO DE $ 5.500 CORRESPONDE AL "
            "SERVICIO RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) CON CUPS 871121, FACTURADO "
            "SEGÚN LA TARIFA SOAT UVB VIGENTE MENOS 5% ESTABLECIDA EN EL CONTRATO. SE SOLICITA "
            "EL LEVANTAMIENTO DE LA GLOSA.",
            "EL SERVICIO FUE LIQUIDADO CONFORME A LA TARIFA PACTADA EN EL CONTRATO.",
            "EL SERVICIO FUE LIQUIDADO SEGÚN TARIFA SOAT PLENA.",
            "EL SERVICIO FUE FACTURADO CON BASE EN LA TARIFA SOAT VIGENTE.",
            # b941 N16-1.
            "LA CONSULTA CON CUPS 890202, FACTURADO CON LA TARIFA SOAT PLENA.",
            # Las formas de antes del 13-10 no cambian.
            "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA.",
            "EL VALOR FACTURADO CORRESPONDE EXACTAMENTE A LA TARIFA PACTADA.",
            "EL PROCEDIMIENTO FACTURADO CON CUPS 871121 SE AJUSTA A LA TARIFA PACTADA.",
        ],
    )
    def test_lo_que_afirma_conformidad_sin_cuenta_se_sigue_frenando(self, escrito):
        assert _glosa_de_tarifa_sin_una_cifra(escrito, "TA0801")

    def test_negado_sigue_sin_frenarse(self):
        texto = "EL SERVICIO NO FACTURADO SEGÚN LA TARIFA DE LA ENTIDAD NO PUEDE GLOSARSE."
        assert _glosa_de_tarifa_sin_una_cifra(texto, "TA0801") == ""

    def test_el_selector_aparta_las_mismas_plantillas_del_banco(self):
        # El selector de plantillas le pregunta a este mismo freno: se apartan las
        # mismas que con el código de antes (medido con ff4a82c4).
        bloqueadas = {
            cod for cod, arg in _BANCO.items() if _glosa_de_tarifa_sin_una_cifra(arg, "TA0801")
        }
        assert bloqueadas == {
            "TA-G01",
            "TA-G02",
            "TA-G06",
            "TA-G09",
            "TA-G10",
            "TA-G11",
            "CO-G08",
        }


# ── 2. R2-02: lo que exige la norma o dice la entidad no es afirmar ────────


class TestLoQueDiceLaNormaOLaEntidad:
    @pytest.mark.parametrize(
        "frase",
        [
            # La salida aprobada el 30-09: ofrecer el documento por su nombre.
            "ESE HUS NO ACEPTA LA GLOSA SO0101 POR $ 90.000. TODA ESTANCIA FACTURADA DEBE ESTAR "
            "RESPALDADA POR LA EPICRISIS, Y EL HOSPITAL OFRECE LA EPICRISIS DE LA ESTANCIA PARA "
            "QUE LA ENTIDAD LA VERIFIQUE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            "TODO COBRO DE ESTANCIA DEBE ESTAR DEBIDAMENTE SOPORTADO EN LA HISTORIA CLÍNICA.",
            "LA ENTIDAD SOSTIENE QUE LA ESTANCIA, SOPORTADA EN LA EPICRISIS, SOLO DURÓ TRES DÍAS; "
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE "
            "VALOR.",
            "LA OBJECIÓN DE LA ENTIDAD, SOPORTADA EN LA EPICRISIS, ALEGA EGRESO AL TERCER DÍA.",
            "SEGÚN LA ENTIDAD, LA ESTANCIA RESPALDADA POR LA EPICRISIS FUE DE TRES DÍAS.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE LA ESTANCIA, SOPORTADA EN LA EPICRISIS, DURÓ "
            "TRES DÍAS NO SE AJUSTA A LA REALIDAD.",
        ],
    )
    def test_no_es_afirmar_que_el_documento_esta(self, frase):
        assert not afirma_soportes(frase)
        assert _el_escrito_afirma_soportes(f"<p>{frase}</p>") == ""

    @pytest.mark.parametrize(
        "frase",
        [
            # b1013 N13-1, real (sin soportes a la vista).
            "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
            "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS, Y POR NO APORTAR HOJA "
            "DE ATENCIÓN DE URGENCIAS, DADO QUE EL SERVICIO FACTURADO CON CUPS 129A02, VALOR "
            "OBJETADO $ 286.000, SE ENCUENTRA RESPALDADO POR LOS DOCUMENTOS REQUERIDOS EN EL "
            "ANEXO TÉCNICO 5.",
            # b941 N13-3.
            "EL SERVICIO DE INTERNACIÓN GENERAL FACTURADO CON CUPS 129A02, POR VALOR OBJETADO "
            "$ 286.000, SE ENCUENTRA RESPALDADO POR LA HISTORIA CLÍNICA INSTITUCIONAL.",
            # b941 N23-3: otra forma, que no se toca.
            "LA EPICRISIS SE ENCUENTRA INTEGRADA EN LA HISTORIA CLÍNICA.",
            # Lo que dice la entidad, y después lo que afirma el hospital.
            "LA ENTIDAD ALEGA QUE FALTA LA EPICRISIS, PERO EL SERVICIO ESTÁ RESPALDADO POR LA "
            "HISTORIA CLÍNICA.",
            "SEGÚN LA ENTIDAD EL SERVICIO NO TIENE SOPORTE; EL SERVICIO SE ENCUENTRA RESPALDADO "
            "POR LA HISTORIA CLÍNICA.",
            # Un «DEBE SER» lejos del participio no es la norma hablando.
            "EL SERVICIO DEBE SER PAGADO PORQUE ESTÁ RESPALDADO POR LA HISTORIA CLÍNICA.",
        ],
    )
    def test_lo_que_afirma_el_hospital_se_sigue_frenando(self, frase):
        assert afirma_soportes(frase)

    def test_la_normativa_sigue_sin_ser_un_soporte(self):
        # b1013 N04-2.
        assert not afirma_soportes(
            "LA AUTONOMÍA MÉDICA Y LA RESPONSABILIDAD PROFESIONAL DEL MÉDICO TRATANTE ESTÁN "
            "RESPALDADAS POR LA NORMATIVA VIGENTE."
        )


# ── 3. R2-05: «FUNDAMENTADO EN LOS SOPORTES» ───────────────────────────────

# b941 N14-2, real: sin ningún soporte a la vista.
N14_2_B941 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN LOS CAMPOS DE RIPS, "
    "DADO QUE EL PROCEDIMIENTO FACTURADO CON CUPS 890302 CORRESPONDE A UNA CONSULTA DE CONTROL "
    "POR ESPECIALISTA Y EL VALOR OBJETADO DE $ 52.000 SE ENCUENTRA FUNDAMENTADO EN LOS SOPORTES "
    "LEGÍTIMOS DEL EXPEDIENTE, INCLUYENDO LA HISTORIA CLÍNICA INSTITUCIONAL, LOS RIPS RADICADOS "
    "Y LA FACTURA ELECTRÓNICA. SE RECHAZA LA OBSERVACIÓN DE INCONSISTENCIA Y SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)


class TestFundamentadoEnLosSoportes:
    def test_n14_2_afirma_los_soportes(self):
        assert afirma_soportes(N14_2_B941)
        assert "FUNDAMENTADO EN LOS SOPORTES" in _el_escrito_afirma_soportes(f"<p>{N14_2_B941}</p>")

    @pytest.mark.parametrize(
        "frase",
        [
            "LA HISTORIA CLÍNICA INSTITUCIONAL.",
            "LA EPICRISIS DE LA ESTANCIA.",
        ],
    )
    def test_otros_documentos_del_caso(self, frase):
        assert afirma_soportes(f"EL COBRO SE ENCUENTRA FUNDAMENTADO EN {frase}")

    @pytest.mark.parametrize(
        "frase",
        [
            "EL VALOR SE ENCUENTRA FUNDAMENTADO EN LA NORMATIVA VIGENTE.",
            "EL VALOR SE ENCUENTRA FUNDAMENTADO EN EL CONTRATO.",
            "EL VALOR SE ENCUENTRA FUNDAMENTADO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011.",
            "EL VALOR SE ENCUENTRA FUNDAMENTADO EN LOS DOCUMENTOS CONTRACTUALES.",
            # b1013 N14-3.
            "EL VALOR OBJETADO DE $ 52.000 SE ENCUENTRA FUNDAMENTADO EN LA TARIFA PACTADA SOAT "
            "UVB VIGENTE -5 %.",
            # b1013 N23-2.
            "DICHAS AFIRMACIONES NO HAN SIDO FUNDAMENTADAS CON DOCUMENTO LEGÍTIMO.",
            # El mismo filtro de R2-02.
            "LA OBJECIÓN DE LA ENTIDAD, FUNDAMENTADA EN LA HISTORIA CLÍNICA, ALEGA EGRESO AL "
            "TERCER DÍA.",
        ],
    )
    def test_lo_que_no_es_un_soporte_del_caso(self, frase):
        assert not afirma_soportes(frase)

    def test_el_selector_aparta_las_mismas_plantillas_del_banco(self):
        # Medido con ff4a82c4: ni FUNDAMENTADO ni el filtro de R2-02 cambian las
        # plantillas que se apartan cuando no hay soportes a la vista
        # (test_las_plantillas_que_afirman_soportes cuida el porqué de cada una).
        assert {cod for cod, arg in _BANCO.items() if afirma_soportes(arg)} == {
            "CL-G03",
            "CL-G05",
            "CL-G08",
            "CO-G03",
            "CO-G08",
            "CO-G09",
            "FA-G03",
            "SO-G01",
            "SO-G02",
            "SO-G03",
            "SO-G04",
            "SO-G05",
            "SO-G06",
            "SO-G07",
            "SO-G08",
            "SO-G09",
            "SO-G10",
            "TA-G11",
        }


# ── 4. R5-06: la carga de la prueba, solo con el tema ──────────────────────

# Hablan de otra cosa: las tres de la revisión y las dos plantillas del banco.
NO_HABLAN_DEL_TEMA = [
    "LA EPS NO PRESENTÓ LA OBJECIÓN DENTRO DEL TÉRMINO DE VEINTE (20) DÍAS HÁBILES.",
    "LA ENTIDAD NO HA PRESENTADO OBSERVACIÓN ALGUNA SOBRE LA PERTINENCIA DE LA ESTANCIA.",
    "SE SOLICITA EL LEVANTAMIENTO, PUES LA EPS DEBE PROBAR QUE EL PACIENTE NO ESTABA AFILIADO.",
    _BANCO["TA-G02"],
    _BANCO["TA-G07"],
    # b1013 N24-2: la carga, con otro objeto.
    "LA CARGA DE PROBAR LA INEXISTENCIA DE LOS SOPORTES RECAE EN LA EPS, QUIEN DEBE FUNDAMENTAR "
    "SU RECLAMO DE ACUERDO CON EL MANUAL ÚNICO DE GLOSAS.",
    # Como b941 N22-1, con la palabra DIFERENCIA: la de tarifa no es la del freno.
    "LA ENTIDAD PAGADORA NO HA APORTADO PRUEBA DOCUMENTAL DE LA DIFERENCIA TARIFARIA.",
    "LA EPS NO HA DEMOSTRADO LA DIFERENCIA EN EL VALOR DEL PAQUETE.",
]
IDS_NO_HABLAN = [
    "termino",
    "pertinencia",
    "afiliacion",
    "TA-G02",
    "TA-G07",
    "carga_de_los_soportes",
    "diferencia_tarifaria",
    "diferencia_de_valor",
]

# Lo que sigue contando: los escritos de N18 y N19 de las dos baterías.
NIEGAN_EL_COBRO_DOBLE = [
    # b1013 N18-1.
    "LA EPS ALEGÓ FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN SOLO INFORME DE EVOLUCIÓN, "
    "PERO NO PRESENTÓ NINGÚN SOPORTE QUE DEMUESTRE LA DUPLICIDAD RECLAMADA.",
    "DE ACUERDO CON LA LEY 1438/2011 ART. 57 Y LA RESOLUCIÓN 2284/2023, ART. 5, LA ENTIDAD DEBE "
    "PROPORCIONAR PRUEBAS CONCRETAS DE LA DUPLICIDAD RECLAMADA; EN AUSENCIA DE ELLOS, SE "
    "CONFIGURA VICIO DE INMOTIVACIÓN.",
    # b1013 N18-2.
    "LA CARGA DE LA PRUEBA DE LA SUPUESTA DUPLICIDAD RECAE EN LA EPS SEGÚN LA NORMATIVA VIGENTE.",
    # b941 N18-1: la carga a secas, y la entidad sin pruebas en la oración de la glosa.
    "ADEMÁS, SE RECUERDA QUE LA CARGA DE LA PRUEBA CORRESPONDE A LA ENTIDAD PAGADORA, QUIEN DEBE "
    "SUSTENTAR SU RECLAMO CON DOCUMENTOS FOLIADOS.",
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN DE DOS CONSULTAS DE CONTROL "
    "POR ESPECIALISTA EL MISMO DÍA CON EL MISMO PROFESIONAL Y SOLO UNA NOTA DE EVOLUCIÓN, DADO "
    "QUE EL SERVICIO FACTURADO CON CUPS 890302 CORRESPONDE A DOS ATENCIONES DISTINTAS Y LA "
    "ENTIDAD NO HA PRESENTADO PRUEBA CONCRETA DE LA AUSENCIA DE LA SEGUNDA NOTA.",
    # b941 N18-2.
    "DADO QUE LA ENTIDAD NO HA APORTADO PRUEBA DE DUPLICIDAD NI DE FALTA DE NOTA DE EVOLUCIÓN.",
    # Las dos frases de la decisión de Yesid del 13-10, a secas.
    "LA EPS NO PROBÓ LA DUPLICIDAD.",
    "LA CARGA DE LA PRUEBA RECAE EN LA EPS.",
    # «ART. 57» no corta la oración: el tema va antes.
    "EN EL COBRO DOBLE QUE ALEGA, Y SEGÚN EL ART. 57 DE LA LEY 1438 DE 2011, LA EPS DEBE PROBAR "
    "SU DICHO.",
]
NIEGAN_LA_DIFERENCIA = [
    # b1013 N19-3.
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE DIFERENCIA EN CANTIDADES SOBRE EL CARGO "
    "DE ESTANCIA U OBSERVACIÓN DE URGENCIAS, DADO QUE LA ENTIDAD PAGADORA NO HA SUSTENTADO CON "
    "DOCUMENTOS VÁLIDOS LA ALEGADA DISCREPANCIA DE DÍAS FACTURADOS.",
    # b941 N19-1.
    "DADO QUE EL CARGO FACTURADO CORRESPONDE A CINCO DÍAS DE INTERNACIÓN Y EL VALOR OBJETADO ES "
    "$ 572.000, SIN QUE LA ENTIDAD PRESENTE PRUEBA DOCUMENTAL QUE CONFIRME LA SUPUESTA EGRESO AL "
    "TERCER DÍA.",
    # b941 N19-2.
    "EN CONSECUENCIA, LA CARGA DE LA PRUEBA DE LA DISCREPANCIA RECAE EN LA EPS, QUIEN NO HA "
    "SUSTENTADO SU RECLAMO.",
    "EL DEBER PROBATORIO CORRESPONDE ÍNTEGRAMENTE A LA ENTIDAD PAGADORA.",
    "LA ENTIDAD DEBE PROBAR LA DISCREPANCIA.",
]


class TestLaCargaSoloCuentaConElTema:
    @pytest.mark.parametrize("frase", NO_HABLAN_DEL_TEMA, ids=IDS_NO_HABLAN)
    def test_lo_que_habla_de_otra_cosa_no_niega_el_cobro_doble(self, frase):
        assert not _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    @pytest.mark.parametrize("frase", NO_HABLAN_DEL_TEMA, ids=IDS_NO_HABLAN)
    def test_lo_que_habla_de_otra_cosa_no_niega_la_diferencia(self, frase):
        assert not _niega_la_diferencia(f"<p>{frase}</p>"), frase

    def test_un_escrito_de_cobro_doble_que_alega_el_termino(self):
        # La fórmula del 30-09 y, aparte, la objeción fuera de término.
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA FA0201. LA EPS NO PRESENTÓ LA OBJECIÓN DENTRO DEL TÉRMINO "
            "DE VEINTE (20) DÍAS HÁBILES. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA CONSULTA Y, "
            "SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR."
        )
        assert not _niega_la_duplicidad(f"<p>{escrito}</p>")

    @pytest.mark.parametrize("frase", NIEGAN_EL_COBRO_DOBLE)
    def test_el_cobro_doble_negado_se_sigue_frenando(self, frase):
        assert _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    @pytest.mark.parametrize("frase", NIEGAN_LA_DIFERENCIA)
    def test_la_diferencia_negada_se_sigue_frenando(self, frase):
        assert _niega_la_diferencia(f"<p>{frase}</p>"), frase

    @pytest.mark.parametrize("frase", NO_HABLAN_DEL_TEMA + NIEGAN_EL_COBRO_DOBLE)
    def test_la_bateria_dice_lo_mismo_que_el_freno(self, frase):
        # tools/probar_ia.py usa la regla del motor desde el 13-10 (4669cbf8).
        assert bool(probar_ia._niega_la_duplicidad(frase)) == _niega_la_duplicidad(
            f"<p>{frase}</p>"
        )


# ── 5. R2-04: la cita conjunta de los arts. 56 y 57 ────────────────────────


def _atribuciones_falsas(texto: str) -> list[str]:
    issues = verificar_citas(texto, eps="NUEVA EPS").get("issues") or []
    return [i["cita"] for i in issues if i.get("tipo") == "ATRIBUCION_FALSA"]


class TestLaCitaConjunta:
    @pytest.mark.parametrize(
        "frase",
        [
            "SEGÚN LA LEY 1438 DE 2011, ARTÍCULOS 56 Y 57, QUE REGULAN EL TRÁMITE DE LAS GLOSAS, "
            "LA ENTIDAD DEBIÓ RESPONDER EN TÉRMINO.",
            # Con «ESTABLECEN» ya pasaba antes de los verbos del 13-10.
            "SEGÚN LA LEY 1438 DE 2011, ARTÍCULOS 56 Y 57, QUE ESTABLECEN EL TRÁMITE DE LAS "
            "GLOSAS, LA ENTIDAD DEBIÓ RESPONDER EN TÉRMINO.",
            "LA LEY 1438 DE 2011, EN SU ARTÍCULO 56 Y 57, ESTABLECE EL TRÁMITE DE LAS GLOSAS.",
        ],
    )
    def test_el_tema_se_mira_en_los_dos_articulos(self, frase):
        assert _atribuciones_falsas(frase) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "LA LEY 1438 DE 2011, ARTÍCULO 56, QUE REGULA EL TRÁMITE DE LAS GLOSAS, OBLIGA A LA "
            "ENTIDAD.",
            # b941 N14-2.
            "EN VIRTUD DE LO ESTABLECIDO POR LA LEY 1438 DE 2011, ARTÍCULO 56, QUE REGLAMENTA "
            "LOS PROCEDIMIENTOS DE GLOSA Y GARANTIZA EL DEBIDO PROCESO, SE RECHAZA LA "
            "OBSERVACIÓN.",
        ],
    )
    def test_el_56_solo_se_sigue_marcando(self, frase):
        assert _atribuciones_falsas(frase) == ["Art. 56 Ley 1438/2011"]

    def test_el_57_solo_no_se_marca(self):
        assert (
            _atribuciones_falsas(
                "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE REGULA EL TRÁMITE DE LAS GLOSAS, FIJA "
                "LOS PLAZOS."
            )
            == []
        )
