"""La fecha no es un folio, y el folio de la historia se reconoce como venga
escrito — 18-12-2026 (primer lote real del agente, Dispensario).

Dos trabajos del lote salieron NO LISTO por un «FOLIO INVENTADO» que no lo era:

- HUS0000571992. El escrito citaba la descripción quirúrgica como lo pide el
  prompt (documento, página y fecha): «(DQX_900006037_HUS571992.PDF, PÁG. 1,
  9/09/2026)». La revisión seguía la lista de folios después de la coma y tomaba
  el 9 del día como el folio 9. Era lo único que frenaba el escrito, y el sello
  decía REFUTADO.
- HUS0000568235. «EPICRISIS (FOLIO 126232)» salía como «folio 1262»: el número
  se cortaba en cuatro cifras.

Y uno más, sin comprobar contra el PDF real: HUS0000568218 citaba «HISTORIA
CLÍNICA, PÁG. 3, FOLIO 369». En lo leído solo se reconocían «FOLIO 369» y «FOLIO
NO. 369», mientras que el escrito se revisaba también con «N°». Si la historia lo
imprime «Folio: 369» o «FOLIO N° 369», el folio salía como inventado.

Lo que no cambia: un folio que no está en lo leído se sigue marcando, aunque
venga al lado de una fecha.
"""

from __future__ import annotations

import pytest

from app.services import veredicto_guardado
from app.services.citation_verifier import verificar_citas
from app.services.extractor_folios import (
    extraer_referencias_documentales,
    folios_citados,
    folios_en_evidencia,
    folios_inventados,
)
from app.services.validador_dictamen import detectar_defectos_criticos

# El párrafo del escrito de la HUS0000571992, tal como salió en el lote.
_ESCRITO_571992 = (
    "FRENTE A LA GLOSA CL0301 POR $2.784.640, SE SUSTENTA LA PERTINENCIA CLÍNICA EN LA "
    "DESCRIPCIÓN QUIRÚRGICA (DQX_900006037_HUS571992.PDF, PÁG. 1, 9/09/2026) QUE REGISTRA LA "
    "PARTICIPACIÓN DEL ESPECIALISTA EN ANESTESIOLOGÍA, ASÍ COMO EN LA EPICRISIS "
    "(EPI_900006037_HUS571992.PDF, PÁG. 1, 01/10/2026) QUE CONFIRMA LA INTERCONSULTA POR "
    "ESPECIALISTA EN ANESTESIOLOGÍA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que el motor leyó de los PDF: cada hoja con su marca, como la pone `pdf_service`.
_LEIDO = (
    "\n--- PÁG 1 ---\nDESCRIPCIÓN QUIRÚRGICA. ANESTESIÓLOGO: PARTICIPA EN EL PROCEDIMIENTO."
    "\n--- PÁG 2 ---\nNOTA DE ENFERMERÍA."
)


def _xml(arg: str) -> str:
    return (
        "<paciente>X</paciente><servicio>S</servicio>"
        "<contrato>C</contrato><tarifa>T</tarifa>"
        "<normas_clave>N1|N2</normas_clave>"
        f"<argumento>{arg}</argumento>"
    )


class TestLaFechaNoEsUnFolio:
    def test_el_caso_del_lote_cita_solo_la_pagina(self):
        assert folios_citados(_ESCRITO_571992) == [1]

    def test_el_caso_del_lote_ya_no_sale_inventado(self):
        assert folios_inventados(_ESCRITO_571992, _LEIDO) == []

    @pytest.mark.parametrize(
        "texto, pagina",
        [
            ("(EPI.PDF, PÁG. 3, 12/06/2026)", 3),
            ("(HC.PDF, PÁG. 4, 01/10/26)", 4),
            ("(HC.PDF, PÁG. 2, 12-06-2026)", 2),
            ("(HC.PDF, PÁG. 2, 12.06.2026)", 2),
            ("(HC.PDF, PÁG. 2, 2026-06-12)", 2),
            ("(HC.PDF, PÁG. 5, 10:30)", 5),
            ("(HC.PDF, PÁG. 1, 9 DE SEPTIEMBRE DE 2026)", 1),
            ("PÁG. 1 - 26/11/2026", 1),
        ],
    )
    def test_ninguna_forma_de_fecha_u_hora_cuenta(self, texto, pagina):
        assert folios_citados(texto) == [pagina]

    def test_las_listas_y_los_rangos_siguen_igual(self):
        assert folios_citados("FOLIOS 3, 5 Y 7") == [3, 5, 7]
        assert folios_citados("FOLIOS 12-15") == [12, 15]
        assert folios_citados("FOLIOS 1 A 40") == [1, 40]
        assert folios_citados("OBRA A FOLIOS 12 AL 15 Y FL. 3") == [12, 15, 3]

    def test_la_pagina_que_no_se_leyo_se_sigue_marcando_aunque_lleve_fecha(self):
        assert folios_inventados("(HC.PDF, PÁG. 7, 9/09/2026)", _LEIDO) == [7]


class TestElNumeroVaEntero:
    def test_un_folio_de_seis_cifras_no_se_corta(self):
        """HUS0000568235: «EPICRISIS (FOLIO 126232)» salía como «folio 1262»."""
        assert folios_citados("EN LA EPICRISIS (FOLIO 126232)") == [126232]

    def test_y_se_marca_con_su_numero(self):
        assert folios_inventados("EN LA EPICRISIS (FOLIO 126232)", _LEIDO) == [126232]

    def test_la_lista_del_prompt_no_toma_un_pedazo_de_un_numero_largo(self):
        refs = extraer_referencias_documentales("FOLIO 126232 ... FOLIO 25")
        assert refs["folios_citables"] == [25]


class TestElFolioDeLaHistoriaComoVengaEscrito:
    @pytest.mark.parametrize(
        "leido",
        [
            "Folio: 369",
            "FOLIO:369",
            "FOLIO N° 369",
            "FOLIO N°: 369",
            "Folio Nº 369",
            "Nro. Folio: 369",
            "FOLIO #369",
            "Fol. 369",
            "Folio No. 369",
            "FOLIO 369",
        ],
    )
    def test_se_reconoce_en_lo_leido(self, leido):
        assert 369 in folios_en_evidencia(f"HISTORIA CLÍNICA {leido} EVOLUCIÓN")

    def test_el_escrito_que_lo_cita_no_sale_inventado(self):
        escrito = (
            "EN LA HISTORIA CLÍNICA, PÁG. 3, FOLIO 369, DEL ARCHIVO HEV_900006037_HUS568218.PDF"
        )
        leido = "\n--- PÁG 3 ---\nEVOLUCIÓN MÉDICA  Folio: 369  Fecha: 17/09/2026"
        assert folios_inventados(escrito, leido) == []

    def test_lo_que_no_es_folio_no_se_vuelve_folio(self):
        assert folios_en_evidencia("HOJA NEONATAL 5") == set()
        assert folios_en_evidencia("PÁGINA 1 DE 5") == {1}
        assert folios_en_evidencia("folio n. 5") == {5}


class TestLaRevisionDelEscrito:
    def test_la_revision_de_citas_no_lo_marca(self):
        revision = verificar_citas(_ESCRITO_571992, eps="DISPENSARIO MEDICO", evidencia=_LEIDO)
        assert not [i for i in revision["issues"] if i.get("tipo") == "FOLIO_INVENTADO"]

    def test_el_sello_no_dice_refutado_por_la_fecha(self):
        revision = verificar_citas(_ESCRITO_571992, eps="DISPENSARIO MEDICO", evidencia=_LEIDO)
        sello = veredicto_guardado.sello_de_la_evidencia(
            _ESCRITO_571992, ["CL0301"], revision, None
        )
        assert sello["estado"] != veredicto_guardado.REFUTADO
        assert "Folio 9" not in sello["motivo"]

    def test_el_quality_gate_no_lo_manda_a_reescribir(self):
        """El mismo error hacía que el quality gate pidiera otra versión una y otra vez:
        cada una traía la fecha, como pide el prompt, y ninguna pasaba."""
        defectos = detectar_defectos_criticos(
            _xml(_ESCRITO_571992), codigo_glosa="CL0301", evidencia=_LEIDO
        )
        assert "folio_inventado" not in {d["regla"] for d in defectos}

    def test_un_folio_inventado_de_verdad_sigue_frenando(self):
        revision = verificar_citas(
            "SEGÚN CONSTA EN EL FOLIO 25 DE LA HISTORIA CLÍNICA.",
            eps="DISPENSARIO MEDICO",
            evidencia=_LEIDO,
        )
        assert [i for i in revision["issues"] if i.get("tipo") == "FOLIO_INVENTADO"]
