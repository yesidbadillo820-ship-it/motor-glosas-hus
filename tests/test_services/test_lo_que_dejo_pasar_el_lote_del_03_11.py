"""Fase 2 del plan del 03-11-2026: lo que el revisor dejó pasar en el lote del 03-11.

Yesid mostró dos escritos de la IA que no dicen dónde está la prueba:

* SO0601 (dispositivos de un procedimiento quirúrgico): cerraba con tres citas
  entre comillas. Dos (Decreto 4747 art. 21 y Res. 2284 art. 5) ya las frenaba
  la revisión final. La tercera, «ARTÍCULO 1603 DEL CÓDIGO CIVIL: ‘LOS
  CONTRATOS DEBEN CUMPLIRSE DE BUENA FE’», no: el patrón de la cita con la
  referencia delante solo conocía normas con número y año, y el artículo
  dice «deben EJECUTARSE de buena fe».
* SO0701 (IOBITRIDOL, la entidad dice que la nota de radiología registra 60 cc
  y se facturaron 200 ml): el escrito afirmó que «LA HOJA DE ADMINISTRACIÓN DE
  MEDICAMENTOS… SE ENCUENTRA DILIGENCIADA… Y CONTIENE LA TRAZABILIDAD
  COMPLETA» y que «LOS MEDICAMENTOS FACTURADOS COINCIDEN EXACTAMENTE CON LOS
  REGISTRADOS COMO ADMINISTRADOS», sin haber leído la hoja. Yesid: «ni
  identifico nada de donde se habia realizado como se hizo si se suministro
  ese medicamente que dia fue y quien lo hizo».

Los textos son los de la pantalla (sin datos del paciente).
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import verificar_citas

EPS = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"


def _graves(texto: str) -> list[dict]:
    # La revisión final pasa siempre la evidencia leída (puede ser vacía).
    r = verificar_citas(texto, EPS, evidencia="")
    return [i for i in r["issues"] if i.get("severidad") == "ALTA"]


class TestLaCitaDeUnCodigoConLaReferenciaDelante:
    def test_el_1603_mal_citado_se_frena(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. “ARTÍCULO 1603 DEL CÓDIGO CIVIL: ‘LOS CONTRATOS DEBEN "
            "CUMPLIRSE DE BUENA FE’”. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert any(i["tipo"] == "CITA_LITERAL_FALSA" for i in _graves(texto))

    def test_el_1603_bien_citado_pasa(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. “ARTÍCULO 1603 DEL CÓDIGO CIVIL: ‘LOS CONTRATOS DEBEN "
            "EJECUTARSE DE BUENA FE, Y POR CONSIGUIENTE OBLIGAN NO SOLO A LO QUE EN ELLOS SE "
            "EXPRESA’”. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert not _graves(texto)

    def test_en_el_otro_orden_tambien(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. CÓDIGO CIVIL, ARTÍCULO 1603: “LOS CONTRATOS DEBEN "
            "CUMPLIRSE DE BUENA FE”. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert any(i["tipo"] == "CITA_LITERAL_FALSA" for i in _graves(texto))

    def test_el_nombre_del_codigo_sin_comillas_no_es_una_cita(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA, CONFORME AL ARTÍCULO 1603 DEL CÓDIGO CIVIL (BUENA FE). "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert not _graves(texto)

    def test_las_otras_dos_de_la_so0601_siguen_frenadas(self):
        texto = (
            "“DECRETO 4747 DE 2007, ARTÍCULO 21: ‘LAS ENTIDADES PAGADORAS SOLO PUEDEN EXIGIR LOS "
            "SOPORTES TAXATIVOS ESTABLECIDOS’”. “RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5: ‘LOS "
            "SOPORTES EXIGIDOS SON EL RIPS, LA FACTURA ELECTRÓNICA Y LA EPICRISIS’”."
        )
        assert len([i for i in _graves(texto) if i["tipo"] == "CITA_LITERAL_FALSA"]) == 2


# ── SO0701: lo que dice la hoja de administración sin haberla leído ───────
SO0701 = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE HOJA DE ADMINISTRACIÓN DE "
    "MEDICAMENTOS O INCONSISTENCIA ENTRE MEDICAMENTOS FACTURADOS Y ADMINISTRADOS, DADO QUE LA "
    "HOJA DE ADMINISTRACIÓN DE MEDICAMENTOS HACE PARTE INTEGRAL DE LA HISTORIA CLÍNICA "
    "APORTADA, SE ENCUENTRA DILIGENCIADA POR EL PERSONAL DE ENFERMERÍA AUTORIZADO Y CONTIENE "
    "LA TRAZABILIDAD COMPLETA DE PRESCRIPCIÓN, DISPENSACIÓN Y ADMINISTRACIÓN DE CADA "
    "MEDICAMENTO FACTURADO, CON FECHA, HORA, DOSIS, VÍA, FIRMA Y REGISTRO PROFESIONAL DE QUIEN "
    "ADMINISTRA, CONFORME AL ARTÍCULO 11 DE LA RESOLUCIÓN 1995 DE 1999. LOS MEDICAMENTOS "
    "FACTURADOS COINCIDEN EXACTAMENTE CON LOS REGISTRADOS COMO ADMINISTRADOS. EL HOSPITAL "
    "PONE A DISPOSICIÓN DE LA ENTIDAD EL REGISTRO DE ADMINISTRACIÓN. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
GLOSA_SO0701 = (
    "SO0701 SE OBJETA PARCIALMENTE EL MEDICAMENTO IOBITRIDOL 300 MG 50 ML POR VALOR DE 206000 "
    "PESOS CORRESPONDIENTE A DOS FRASCOS FACTURADOS EN EXCESO DEBIDO A QUE LA NOTA DE "
    "RADIOLOGIA INTERVENCIONISTA REGISTRA UN CONSUMO TOTAL DE 60 CC DE CONTRASTE"
)
HOJA = "_HOJA_"


class TestLaHojaDeAdministracion:
    def _familias(self, dictamen, soportes=""):
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        return _familias_afirmadas_sin_respaldo(dictamen, soportes, GLOSA_SO0701)

    def test_afirmar_lo_que_dice_sin_leerla_se_frena(self):
        assert "hoja de administración de medicamentos" in self._familias(SO0701)

    @pytest.mark.parametrize(
        "frase",
        [
            "LA HOJA DE ADMINISTRACIÓN DE MEDICAMENTOS CONTIENE LA DOSIS Y LA HORA.",
            "LOS MEDICAMENTOS FACTURADOS COINCIDEN EXACTAMENTE CON LOS REGISTRADOS COMO "
            "ADMINISTRADOS.",
            "EL REGISTRO DE ADMINISTRACIÓN DE MEDICAMENTOS SE ENCUENTRA DILIGENCIADO POR "
            "ENFERMERÍA.",
        ],
    )
    def test_cada_forma_sola(self, frase):
        assert "hoja de administración de medicamentos" in self._familias(
            "ESE HUS NO ACEPTA LA GLOSA. " + frase + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_con_la_hoja_leida_no_se_frena(self):
        leida = "HOJA DE ADMINISTRACION DE MEDICAMENTOS  FECHA 12/09/2026 IOBITRIDOL 50 ML"
        assert "hoja de administración de medicamentos" not in self._familias(SO0701, leida)

    def test_lo_que_dice_la_entidad_no_cuenta(self):
        """Repetir que la nota de radiología registra 60 cc no es afirmar nada."""
        assert (
            self._familias(
                "LA ENTIDAD SEÑALA QUE LA NOTA DE RADIOLOGIA INTERVENCIONISTA REGISTRA UN CONSUMO "
                "TOTAL DE 60 CC DE CONTRASTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
            )
            == []
        )
