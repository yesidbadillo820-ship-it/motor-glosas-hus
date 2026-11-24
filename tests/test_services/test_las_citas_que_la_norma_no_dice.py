"""El control de calidad frena las citas que la norma no dice (23-11-2026).

HUS0000574652 (SURA ARL), concepto CL0101, analizado en vivo el 23-11. El escrito
salió «✓ VALIDADO POR EL CONTROL DE CALIDAD», con «33 citas contra corpus · 0
hallazgos», y traía tres citas que la norma no dice. Las tres las tenía el propio
corpus del motor para comprobarlas:

1. «EN VIRTUD DE LA LEY 1751/2015, ARTÍCULO 17, SE REAFIRMA QUE “LA AUTONOMÍA
   PROFESIONAL ES INALIENABLE EN LA TOMA DE DECISIONES MÉDICAS”». No es el texto
   del art. 17, y la cita ni se revisaba: «REAFIRMA» no estaba entre los verbos
   que llevan a revisar una cita.
2. «LA RESOLUCIÓN 2284/2023 … RECUERDA QUE “LA AUDITORÍA ADMINISTRATIVA CARECE DE
   POTESTAD…”». La frase está en el corpus, pero como de la Sentencia T-171 de
   2018. Se buscaba en todo el corpus junto, y pasaba.
3. «EL ARTÍCULO 105 DE LA LEY 1438/2011 PROHÍBE LA INTROMISIÓN EN EL ACTO
   MÉDICO». El 105 define la autonomía profesional; el corpus dice desde el 25-08
   que no se le atribuya eso. Nadie lo comprobaba.

Yesid: «sigue con el arreglo del control de calidad». Las tres quedan como
hallazgo GRAVE (el escrito sale NO LISTO), sin reescribir nada. Y lo bien citado
no se marca. Ninguna frase de estas pruebas es de un paciente.
"""

from __future__ import annotations

import pytest

from app.services import citation_verifier as cv
from app.services.glosa_service import _bloqueos_para_radicar
from app.services.normativa_completa import _TODAS_LAS_NORMAS as NORMAS

ARL = "SEGUROS DE VIDA SURAMERICANA S.A."

COMO_SALIO = (
    "<p>ESE HUS NO ACEPTA LA GLOSA CL0101 POR CONCEPTO DE PERTINENCIA CLÍNICA, INTERPUESTA "
    "POR SEGUROS DE VIDA SURAMERICANA S.A. EN VIRTUD DE LA LEY 1751/2015, ARTÍCULO 17, SE "
    "REAFIRMA QUE “LA AUTONOMÍA PROFESIONAL ES INALIENABLE EN LA TOMA DE DECISIONES "
    "MÉDICAS”. ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD ESTABLECE EL "
    "PROCEDIMIENTO DE GLOSA Y RECUERDA QUE “LA AUDITORÍA ADMINISTRATIVA CARECE DE POTESTAD "
    "PARA NEGAR PROCEDIMIENTOS MÉDICAMENTE INDICADOS CUANDO NO APORTA CONTRADICCIÓN "
    "CIENTÍFICA CON SUSTENTO CLÍNICO”. POR ÚLTIMO, EL ARTÍCULO 105 DE LA LEY 1438/2011 "
    "PROHÍBE LA INTROMISIÓN EN EL ACTO MÉDICO, REFORZANDO LA LEGITIMIDAD DEL TRATAMIENTO "
    "PRESTADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</p>"
)

# Lo que queda con la instrucción de «Refinar» que se le dio a Yesid el 23-11.
CORREGIDO = (
    "<p>ESE HUS NO ACEPTA LA GLOSA CL0101 POR CONCEPTO DE PERTINENCIA CLÍNICA, INTERPUESTA "
    "POR SEGUROS DE VIDA SURAMERICANA S.A. EN VIRTUD DE LA LEY 1751 DE 2015, ARTÍCULO 17, "
    "SE REAFIRMA QUE “SE GARANTIZA LA AUTONOMÍA DE LOS PROFESIONALES DE LA SALUD PARA "
    "ADOPTAR DECISIONES SOBRE EL DIAGNÓSTICO Y TRATAMIENTO DE LOS PACIENTES QUE TIENEN A SU "
    "CARGO”. ADEMÁS, LA RESOLUCIÓN 2284 DE 2023 DEL MINISTERIO DE SALUD REGULA EL "
    "PROCEDIMIENTO DE GLOSAS. POR ÚLTIMO, EL ARTÍCULO 105 DE LA LEY 1438 DE 2011 GARANTIZA "
    "QUE EL PROFESIONAL DE LA SALUD PUEDA EMITIR CON TODA LIBERTAD SU OPINIÓN PROFESIONAL "
    "CON RESPECTO A LA ATENCIÓN Y TRATAMIENTO DE SUS PACIENTES. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA.</p>"
)


def _hallazgos(texto: str) -> list[dict]:
    r = cv.verificar_citas(texto, eps=ARL)
    assert r.get("verificado"), r
    return [i for i in r.get("issues") or [] if str(i.get("severidad")).upper() == "ALTA"]


class TestComoSalio:
    @pytest.fixture(scope="class")
    def hallazgos(self):
        return _hallazgos(COMO_SALIO)

    def test_son_tres_y_las_tres_graves(self, hallazgos):
        assert len(hallazgos) == 3, hallazgos

    def test_la_cita_de_la_ley_1751_que_no_es_su_texto(self, hallazgos):
        (h,) = [h for h in hallazgos if "INALIENABLE" in h["cita"]]
        assert h["tipo"] == "CITA_LITERAL_FALSA"

    def test_la_frase_de_la_t171_atribuida_a_la_2284(self, hallazgos):
        (h,) = [h for h in hallazgos if "CARECE DE POTESTAD" in h["cita"]]
        assert (h["tipo"], h["forma"]) == ("CITA_LITERAL_FALSA", "de_otra_norma")
        assert "la Resolución 2284 de 2023" in h["detalle"]
        assert "la Sentencia T-171 de 2018" in h["detalle"]

    def test_el_105_no_prohibe_la_intromision(self, hallazgos):
        (h,) = [h for h in hallazgos if h["tipo"] == "ATRIBUCION_FALSA"]
        assert h["cita"] == "Art. 105 Ley 1438/2011"
        assert "intromisión" in h["detalle"]

    def test_el_escrito_queda_no_listo(self):
        revision = cv.verificar_citas(COMO_SALIO, eps=ARL)
        motivos = _bloqueos_para_radicar(COMO_SALIO, revision)
        assert any("GRAVE" in m for m in motivos), motivos


def test_lo_bien_citado_no_se_marca():
    """El mismo escrito con las tres citas como las dice la norma."""
    assert _hallazgos(CORREGIDO) == []


def test_la_frase_de_la_t171_citada_de_la_t171_no_se_marca():
    texto = (
        "LA CORTE CONSTITUCIONAL, EN LA SENTENCIA T-171 DE 2018, RECUERDA QUE “LA AUDITORÍA "
        "ADMINISTRATIVA CARECE DE POTESTAD PARA NEGAR PROCEDIMIENTOS MÉDICAMENTE INDICADOS "
        "CUANDO NO APORTA CONTRADICCIÓN CIENTÍFICA CON SUSTENTO CLÍNICO”."
    )
    assert not [h for h in _hallazgos(texto) if h.get("forma") == "de_otra_norma"]


def _comienzo(texto: str, letras: int = 110) -> str:
    """El comienzo del texto real, cortado en palabra entera."""
    return texto[:letras].rsplit(" ", 1)[0].upper()


def test_el_art_168_de_la_ley_100_atribuido_a_la_ley_1438_si_se_marca():
    real = NORMAS["LEY 100 DE 1993"]["articulos"]["168"]["texto"]
    texto = f"LA LEY 1438 DE 2011 ESTABLECE QUE “{_comienzo(real)}”."
    (h,) = [h for h in _hallazgos(texto) if h.get("forma") == "de_otra_norma"]
    assert "la Ley 1438 de 2011" in h["detalle"] and "la Ley 100 de 1993" in h["detalle"]


def test_el_art_17_de_la_ley_1751_si_habla_de_presion_sobre_el_profesional():
    """«Prohíbe la interferencia» es paráfrasis del art. 17 («se prohíbe todo
    constreñimiento, presión o restricción»): no se acusa."""
    texto = (
        "LA LEY 1751 DE 2015, ARTÍCULO 17, PROHÍBE TODA INTERFERENCIA EN LA AUTONOMÍA DEL "
        "MÉDICO TRATANTE."
    )
    assert not [h for h in _hallazgos(texto) if h["tipo"] == "ATRIBUCION_FALSA"]


class TestCuandoNoSeSabeDeCualNorma:
    """La regla de la otra norma no acusa si la oración no dice de cuál es la cita."""

    def test_con_la_referencia_detras(self):
        texto = "SE CITA: “LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA” (ART. 168 LEY 100)."
        ini = texto.index("LA ATENCIÓN")
        fin = texto.index("” (ART")
        assert cv._norma_que_nombra_antes(texto, ini, fin, NORMAS) is None

    def test_con_dos_normas_en_la_oracion(self):
        texto = (
            "LA LEY 1438 DE 2011 Y LA LEY 100 DE 1993 ESTABLECEN QUE “LA ATENCIÓN INICIAL DE "
            "URGENCIAS DEBE SER PRESTADA”."
        )
        ini = texto.index("LA ATENCIÓN")
        assert cv._norma_que_nombra_antes(texto, ini, ini + 30, NORMAS) is None

    def test_con_una_norma_que_el_corpus_no_tiene(self):
        texto = "LA LEY 9999 DE 2099 ESTABLECE QUE “LA ATENCIÓN INICIAL DE URGENCIAS”."
        ini = texto.index("LA ATENCIÓN")
        assert cv._norma_que_nombra_antes(texto, ini, ini + 30, NORMAS) is None

    def test_despues_de_otra_cita_cuenta_lo_que_sigue(self):
        texto = (
            "“UNA FRASE CUALQUIERA DE LA LEY 1438 DE 2011” Y LA LEY 100 DE 1993 ESTABLECE QUE "
            "“LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA”."
        )
        ini = texto.index("LA ATENCIÓN")
        assert cv._norma_que_nombra_antes(texto, ini, ini + 30, NORMAS) == "LEY 100 DE 1993"
