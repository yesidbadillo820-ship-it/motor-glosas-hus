"""P-141 (G-73, 09-12-2026): el art. 168 de la Ley 100 en una urgencia de una ARL.

MG-09 dejaba por fuera a las ARL, MG-05 deja citar el 168 cuando la entidad nombra la
urgencia, y el motor le decía a la ARL «VIENE AL CASO… puedes citarlo». Pero su propio
bloque de régimen se lo prohíbe, y el caso B06 de la primera batería (una urgencia de
POSITIVA) cuenta como falla que lo cite. Yesid, 09-12-2026: «R: de acuerdo con las 54».
Quedó: «No se cita en ARL: manda MG-09, que es la regla de esas entidades».

Con MG-09, a la ARL: el prompt no le ofrece el art. 168; en una urgencia le da el art. 14
de la Ley 1751 (sin comillas: el motor no tiene su texto); la red no reescribe el escrito;
y si la IA lo cita, segundo intento y, si insiste, NO LISTO con su propio letrero.
"""

from __future__ import annotations

import pytest

import app.services.glosa_service as gs
from app.services.glosa_ia_prompts import build_user_prompt, dato_del_art_168
from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO
from app.services.multi_agente import agente_juridico

ARL = "POSITIVA COMPAÑIA DE SEGUROS S.A."
EPS = "NUEVA EPS"
URGENCIA = (
    "AU0101 - PACIENTE ATENDIDO POR EL SERVICIO DE URGENCIAS SIN AUTORIZACION - "
    "ACCIDENTE DE TRABAJO - CUPS 890701 - Valor objetado: $ 120.000"
)
# Para los controles con una EPS, sin «ACCIDENTE DE TRABAJO»: con esas palabras el motor
# ya trata la glosa con el régimen de riesgos laborales aunque el pagador sea una EPS
# (`regimen_es_arl`: el texto decide cuando el pagador no tiene régimen propio).
URGENCIA_DE_EPS = (
    "AU0101 - PACIENTE ATENDIDO POR EL SERVICIO DE URGENCIAS SIN AUTORIZACION - "
    "CUPS 890701 - Valor objetado: $ 120.000"
)
PROGRAMADA = "AU0601 - CIRUGIA PROGRAMADA SIN AUTORIZACION PREVIA - Valor objetado: $ 900.000"
ESCRITO_CON_EL_168 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0101. LA ATENCIÓN INICIAL DE URGENCIAS NO REQUIERE "
    "AUTORIZACIÓN PREVIA, SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993."
)


class TestElRenglonDelCaso:
    def test_a_la_arl_con_urgencia_no_se_le_ofrece(self):
        d = dato_del_art_168("AU0101", URGENCIA, "", es_arl=True)
        assert "[URGENCIA DE UNA ARL — EL ART. 168 NO SE CITA]" in d
        assert "puedes citarlo" not in d
        assert "art. 14 de la Ley Estatutaria 1751 de 2015" in d
        assert "sin comillas" in d

    def test_a_la_arl_sin_urgencia_tampoco_y_sin_el_art_14(self):
        d = dato_del_art_168("AU0601", PROGRAMADA, "", es_arl=True)
        assert "NO VIENE AL CASO" in d and "ARL" in d
        assert "1751" not in d

    def test_control_a_una_eps_con_urgencia_sigue_igual(self):
        d = dato_del_art_168("AU0101", URGENCIA_DE_EPS, "")
        assert "VIENE AL CASO EN ESTA GLOSA" in d and "puedes citarlo" in d

    def test_el_prompt_de_la_arl(self):
        p = build_user_prompt(texto_glosa=URGENCIA, contexto_pdf="", codigo="AU0101", eps=ARL)
        assert "[URGENCIA DE UNA ARL — EL ART. 168 NO SE CITA]" in p
        assert "puedes citarlo" not in p

    def test_control_el_prompt_de_una_eps(self):
        p = build_user_prompt(
            texto_glosa=URGENCIA_DE_EPS, contexto_pdf="", codigo="AU0101", eps=EPS
        )
        assert "puedes citarlo" in p
        assert "URGENCIA DE UNA ARL" not in p


class TestElAgenteJuridico:
    def test_a_la_arl_en_urgencia_el_art_14(self):
        jur = agente_juridico("AU0101", ARL, "INICIAL", URGENCIA)
        todo = " | ".join(jur["normas_primarias"] + jur["jurisprudencia"])
        assert "Art. 14 Ley 1751" in todo
        assert "168" not in todo

    def test_control_a_una_eps_en_urgencia_el_168(self):
        jur = agente_juridico("AU0101", EPS, "INICIAL", URGENCIA_DE_EPS)
        assert any("168" in n for n in jur["normas_primarias"])


class TestElFreno:
    def test_la_arl_entra_en_la_regla(self):
        assert gs._regimen_sin_el_168(ARL, URGENCIA) == gs.REGIMEN_ARL_SIN_EL_168
        regimen, frase = gs._el_168_a_un_regimen_del_279(ARL, URGENCIA, ESCRITO_CON_EL_168)
        assert regimen == gs.REGIMEN_ARL_SIN_EL_168
        assert "ARTÍCULO 168" in frase

    def test_control_una_eps_no(self):
        assert gs._regimen_sin_el_168(EPS, URGENCIA_DE_EPS) == ""
        assert gs._el_168_a_un_regimen_del_279(EPS, URGENCIA_DE_EPS, ESCRITO_CON_EL_168) == (
            "",
            "",
        )

    def test_control_el_fomag_sigue_con_su_regimen(self):
        regimen = gs._regimen_sin_el_168("FOMAG", URGENCIA)
        assert regimen and regimen != gs.REGIMEN_ARL_SIN_EL_168

    @pytest.mark.parametrize("texto", ["", None])
    def test_sin_escrito_no_hay_nada_que_marcar(self, texto):
        assert gs._el_168_a_un_regimen_del_279(ARL, URGENCIA, texto) == ("", "")

    def test_la_razon_de_cada_uno(self):
        assert "ARL" in gs._por_que_no_se_cita_el_168(gs.REGIMEN_ARL_SIN_EL_168)
        assert "art. 279" in gs._por_que_no_se_cita_el_168("MAGISTERIO (DOCENTES OFICIALES)")

    def test_la_red_no_reescribe_el_escrito_de_la_arl(self):
        # Como en los regímenes del art. 279: el escrito lo revisa el freno.
        nuevo = gs._neutralizar_art_168_fuera_de_contexto(ESCRITO_CON_EL_168, URGENCIA, eps=ARL)
        assert "ARTÍCULO 168 DE LA LEY 100" in nuevo
        assert "REGLAS GENERALES DEL SISTEMA" not in nuevo

    def test_el_letrero_de_la_arl_esta_en_la_lista_del_freno(self):
        pares = dict(MARCAS_DE_BLOQUEO)
        assert pares["CITA EL ART. 168 DE LA LEY 100 A UNA ARL"] == (
            "Cita el art. 168 de la Ley 100 a una ARL, donde no se cita"
        )
        # Control: el de los regímenes del art. 279 sigue igual.
        assert "CITA EL ART. 168 DE LA LEY 100 A UN RÉGIMEN DEL ART. 279" in pares
