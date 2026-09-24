"""El motor tenía la epicrisis con nombre y contestó con nueve normas.

16-09-2026, señalado por el auditor sobre el lote de la factura HUS0000549506:

    «sigue saliendo lo mismo: pura normatividad y no una respuesta dirigida a
     contestar la glosa como es. La normatividad es importante, pero no que sea
     el único recurso para responder la glosa sin citar ni mirar los soportes.»

El caso, que es el concepto de más plata del lote — $4.638.000:

    La entidad objetó : «AUSENCIA DE EPICRISIS QUE SOPORTE LA ESTANCIA
                         HOSPITALARIA DE 12 DIAS»
    En el expediente  : EPI_900006037_HUS549506.pdf  ← la epicrisis
    El escrito dijo   : «LA FACTURA FUE RADICADA ACOMPAÑADA DE LA TOTALIDAD DE
                         LOS SOPORTES MÍNIMOS EXIGIDOS POR EL ANEXO TÉCNICO
                         No. 5…» y enumeró nueve documentos genéricos.

El motor SABÍA cuál soporte exige la causal y TENÍA el archivo: lo pinta en el
panel de la pantalla, y hasta le dice al auditor «nómbrelo en el escrito con su
folio y su fecha». Le pedía a la persona que hiciera a mano lo que él ya podía
hacer, porque ese cruce se calculaba DESPUÉS de que la IA escribiera.

Que esto decide la glosa no es opinión. En el acta de conciliación del 2 y 3 de
septiembre el auditor de la EPS ratificó 31 renglones con esta frase:

    «NO SE ANEXA SOPORTE DE PATOLOGIA PARA VERIFICAR Y SUBSANAR OBJECION —
     ANEXAN OTROS DOCUMENTOS QUE NO SE ESTAN SOLICITANDO EN LA GLOSA INICIAL»

Pide un documento y le mandan nueve que no pidió.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import app.services.soportes_autodiscovery_service as autodiscovery
from app.services.anexos_soportes import el_soporte_que_piden_y_donde_esta

FACTURA = "HUS0000549506"
EXPEDIENTE = [
    {"tipo": "epicrisis", "nombre_archivo": "EPI_900006037_HUS549506.pdf"},
    {"tipo": "historia_clinica", "nombre_archivo": "HEV_900006037_HUS549506.pdf"},
    {"tipo": "rips", "nombre_archivo": "RIPS_HUS549506.json"},
]


class _Indice:
    def __init__(self, soportes):
        self._s = soportes

    def lookup(self, _factura):
        return self._s


def _con(soportes, codigo=".", factura=FACTURA):
    with patch.object(autodiscovery, "get_indexer", lambda: _Indice(soportes)):
        return el_soporte_que_piden_y_donde_esta(codigo, factura)


class TestElArchivoVaEnElPrompt:
    def test_nombra_el_archivo_de_la_epicrisis(self):
        t = _con(EXPEDIENTE, "SO0101")
        assert "EPI_900006037_HUS549506.pdf" in t

    def test_lo_llama_por_su_nombre_en_castellano(self):
        assert "la epicrisis" in _con(EXPEDIENTE, "SO0101")

    def test_dice_con_que_factura_esta_radicado(self):
        assert FACTURA in _con(EXPEDIENTE, "SO0101")

    def test_le_prohibe_enumerar_los_demas(self):
        """La razón que la propia EPS escribió 31 veces para ratificar."""
        t = _con(EXPEDIENTE, "SO0101")
        assert "NO enumeres los demás soportes" in t
        assert "no se están solicitando en la glosa inicial" in t

    def test_pone_el_documento_antes_que_las_normas(self):
        t = _con(EXPEDIENTE, "SO0101")
        assert "VA ANTES QUE CUALQUIER NORMA" in t
        assert t.index("EPI_900006037") < t.index("Las normas van DESPUÉS")

    def test_con_una_causal_de_pertinencia_nombra_la_historia(self):
        t = _con(EXPEDIENTE, "CL0801")
        assert "HEV_900006037_HUS549506.pdf" in t
        assert "la historia clínica" in t

    def test_con_varios_documentos_concuerda_en_plural(self):
        t = _con(EXPEDIENTE, "CL0801")
        assert "los documentos que siguen, y están radicados" in t

    def test_con_uno_solo_concuerda_en_singular(self):
        t = _con(EXPEDIENTE, "SO0101")
        assert "el documento que sigue, y está radicado" in t


class TestNoAfirmaLoQueNoPuedeProbar:
    """Si el documento no está, el escrito no dice que sí."""

    def test_si_el_soporte_exigido_no_esta_no_dice_nada(self):
        sin_epicrisis = [s for s in EXPEDIENTE if s["tipo"] != "epicrisis"]
        # SO0101 exige epicrisis u hoja de urgencias: ninguna de las dos está.
        assert _con(sin_epicrisis, "SO0101") == ""

    def test_con_el_expediente_vacio_no_dice_nada(self):
        assert _con([], "SO0101") == ""

    def test_sin_numero_de_factura_no_consulta_nada(self):
        assert _con(EXPEDIENTE, "SO0101", factura="") == ""

    def test_sin_codigo_de_glosa_tampoco(self):
        assert _con(EXPEDIENTE, "") == ""

    def test_una_causal_que_no_pide_soporte_concreto_no_inventa(self):
        assert _con(EXPEDIENTE, "XX9999") == ""

    def test_si_el_indice_revienta_no_tumba_el_dictamen(self):
        class Roto:
            def lookup(self, _f):
                raise RuntimeError("el share no responde")

        with patch.object(autodiscovery, "get_indexer", lambda: Roto()):
            assert el_soporte_que_piden_y_donde_esta("SO0101", FACTURA) == ""


class TestVaConectadoAlPrompt:
    FUENTE = Path("app/services/glosa_service.py").read_text(encoding="utf-8")

    def test_se_inyecta_al_system_prompt(self):
        assert "el_soporte_que_piden_y_donde_esta(" in self.FUENTE

    def test_usa_el_codigo_de_la_glosa_y_la_factura(self):
        i = self.FUENTE.index("el_soporte_que_piden_y_donde_esta(\n")
        bloque = self.FUENTE[i : i + 260]
        assert "codigo_det" in bloque
        assert "numero_factura" in bloque

    def test_va_antes_de_armar_el_prompt_del_usuario(self):
        i_sop = self.FUENTE.index("_donde = el_soporte_que_piden_y_donde_esta(")
        i_user = self.FUENTE.index("user_prompt = build_user_prompt(")
        assert i_sop < i_user
