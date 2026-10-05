"""El revisor de documentos: «DOCUMENTO» y «REGISTRO» no son verbos (01-10-2026).

Aprobado por Yesid después de la repetición sin IA de la batería del 30-09. El
revisor que avisa «el escrito afirma lo que dice un documento que nadie leyó»
(`extractor_folios.afirmaciones_documentales_sin_respaldo`, que alimenta el
revisor de citas y el validador) contaba las palabras sin tilde como el verbo:

- «LA HISTORIA CLÍNICA ES DOCUMENTO DE PLENA PRUEBA» salía como si la historia
  «documentó» algo, y frenó tres escritos de la batería sin razón (B01, B03,
  B11);
- «(VII) DESCRIPCIÓN QUIRÚRGICA Y REGISTRO ANESTÉSICO» salía como si la
  descripción «registró» algo. Esa lista de documentos (la plantilla SO-G02)
  sí es un defecto sin soportes, pero el revisor la frenaba por la palabra
  equivocada.

Ahora el sustantivo no cuenta, el verbo se sigue viendo (con tilde siempre;
sin tilde, con su complemento detrás) y la lista de documentos tiene su propio
hallazgo, con un mensaje que dice lo que de verdad pasa.

Las frases son de la batería: casos inventados, sin pacientes.
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import verificar_citas
from app.services.extractor_folios import (
    afirmaciones_documentales_sin_respaldo,
    listas_de_soportes_sin_respaldo,
)
from app.services.validador_dictamen import detectar_defectos_criticos

SIN_SOPORTES = ""
CON_SOPORTES = "═══ SOPORTE AUTO (EPI): EPI_HUS9900101000.pdf ═══\nEPICRISIS …"

# Las tres que el revisor frenó sin razón en la batería.
FALSOS = {
    "B01": (
        "ADEMÁS, LA RESOLUCIÓN 1995 DE 1999 REAFIRMA QUE LA HISTORIA CLÍNICA ES DOCUMENTO DE "
        "PLENA PRUEBA, POR LO QUE LA EPS DEBE ESPECIFICAR EL SOPORTE QUE RECLAMA."
    ),
    "B03": (
        "EN VIRTUD DE LO ESTABLECIDO EN LA RESOLUCIÓN 2284 DE 2023, ANEXO TÉCNICO 1, QUE "
        "DETALLA LAS CAUSALES DE GLOSA Y LOS SOPORTES EXIGIBLES, Y DE CONFORMIDAD CON EL "
        "DECRETO 4747 DE 2007, ARTÍCULO 21, QUE PROHÍBE EXIGIR DOCUMENTOS NO PREVISTOS EN EL "
        "MANUAL ÚNICO, ASÍ COMO LO REAFIRMA LA RESOLUCIÓN 1995 DE 1999 SOBRE LA HISTORIA "
        "CLÍNICA COMO DOCUMENTO DE PLENA PRUEBA, RESULTA IMPROCEDENTE LA EXIGENCIA DE LA "
        "FACTURA DE COMPRA."
    ),
    "B11": (
        "DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, LAS ENTIDADES DE PAGO SOLO "
        "PUEDEN RECLAMAR LOS SOPORTES ESTABLECIDOS EN EL ANEXO TÉCNICO 1, Y CON LA RESOLUCIÓN "
        "1995 DE 1999, ARTÍCULO 1, LA HISTORIA CLÍNICA ES DOCUMENTO DE PLENA PRUEBA."
    ),
    # En aposición, con «QUE» detrás: sigue siendo el sustantivo.
    "aposición": "LA EPICRISIS, DOCUMENTO QUE RESUME LA ATENCIÓN, ES EXIGIBLE SOLO AL EGRESO.",
}

# Las que el revisor frenó con razón: afirman lo que dice la historia de este
# paciente, y no había ningún soporte.
VERDADEROS = {
    "B06": (
        "LA AFIRMACION DE LA AUDITORIA DE QUE NO EXISTE AUTORIZACIÓN NO SE AJUSTA A LA REALIDAD "
        "TÉCNICA, PUES LA HISTORIA CLÍNICA DE LA PACIENTE CONTIENE EL REGISTRO DE SOLICITUD Y "
        "APROBACIÓN PREVIA."
    ),
    "B07": (
        "(II) EL PROCEDIMIENTO FUE SOLICITADO POR EL MÉDICO TRATANTE Y REGISTRADO EN LA "
        "HISTORIA CLÍNICA;"
    ),
    "B13": (
        "LA AFIRMACION DE LA AUDITORIA DE QUE NO EXISTE ORDEN MÉDICA NO SE AJUSTA A LA REALIDAD "
        "CLÍNICA, YA QUE LA ORDEN SE ENCUENTRA REGISTRADA EN LA HISTORIA CLÍNICA DEL PACIENTE."
    ),
    "B30": (
        "FRENTE A LA GLOSA CL0201 POR $ 185.000, EL PROCEDIMIENTO FACTURADO CON CUPS 882306, "
        "ECOGRAFÍA DOPPLER DE VASOS VENOSOS DE MIEMBRO INFERIOR, RESULTA PERTINENTE AL "
        "DIAGNÓSTICO R10.4 DOLOR ABDOMINAL REGISTRADO EN LA HISTORIA CLÍNICA."
    ),
    # El verbo, con tilde y sin ella (muchos escritos salen sin tildes).
    "documentó": "EL MÉDICO TRATANTE DOCUMENTÓ LA INDICACIÓN EN LA HISTORIA CLÍNICA.",
    "documento sin tilde": "EL MÉDICO TRATANTE DOCUMENTO LA INDICACIÓN EN LA HISTORIA CLÍNICA.",
    "registró": "LA ENFERMERA REGISTRÓ LA DOSIS EN LA HOJA DE ADMINISTRACIÓN DE MEDICAMENTOS.",
    "registro sin tilde": (
        "LA ENFERMERA REGISTRO LA DOSIS EN LA HOJA DE ADMINISTRACIÓN DE MEDICAMENTOS."
    ),
}

# La plantilla SO-G02, tal como la copió la IA en B02, B03 y B13.
LISTA = (
    "LA FACTURACIÓN INCORPORA: (I) FACTURA ELECTRÓNICA DE VENTA; (II) AUTORIZACIÓN PREVIA; "
    "(III) DOCUMENTO DE IDENTIDAD; (IV) EPICRISIS U HOJA DE URGENCIAS; (V) HOJA DE "
    "ADMINISTRACIÓN DE MEDICAMENTOS; (VI) APOYO DIAGNÓSTICO; (VII) DESCRIPCIÓN QUIRÚRGICA Y "
    "REGISTRO ANESTÉSICO; (VIII) RIPS."
)
TOTALIDAD = (
    "LA FACTURA FUE RADICADA ACOMPAÑADA DE LA TOTALIDAD DE LOS SOPORTES MÍNIMOS EXIGIDOS POR "
    "EL ANEXO TÉCNICO No. 1 DE LA RESOLUCIÓN 2284 DE 2023."
)


def _tipos(texto: str, evidencia: str = SIN_SOPORTES) -> list[str]:
    return [i["tipo"] for i in verificar_citas(texto, evidencia=evidencia)["issues"]]


class TestElSustantivoNoEsUnaAfirmacion:
    @pytest.mark.parametrize("caso", sorted(FALSOS))
    def test_los_de_la_bateria_ya_no_se_frenan(self, caso):
        assert afirmaciones_documentales_sin_respaldo(FALSOS[caso], SIN_SOPORTES) == []
        assert "AFIRMACION_SIN_SOPORTE" not in _tipos(FALSOS[caso])

    @pytest.mark.parametrize("caso", sorted(VERDADEROS))
    def test_lo_que_si_afirma_se_sigue_frenando(self, caso):
        assert afirmaciones_documentales_sin_respaldo(VERDADEROS[caso], SIN_SOPORTES)
        assert "AFIRMACION_SIN_SOPORTE" in _tipos(VERDADEROS[caso])


class TestLaListaDeDocumentos:
    @pytest.mark.parametrize("texto", [LISTA, TOTALIDAD], ids=["lista", "totalidad"])
    def test_sin_soportes_tiene_su_propio_hallazgo(self, texto):
        assert listas_de_soportes_sin_respaldo(texto, SIN_SOPORTES)
        issue = next(
            i
            for i in verificar_citas(texto, evidencia=SIN_SOPORTES)["issues"]
            if i["tipo"] == "LISTA_DE_SOPORTES_SIN_RESPALDO"
        )
        assert issue["severidad"] == "ALTA"
        # Dice lo que pasa: una lista de documentos que nadie vio, no «lo que
        # dice un documento clínico».
        assert "lista de documentos" in issue["detalle"]

    def test_la_lista_ya_no_se_frena_por_la_palabra_registro(self):
        assert afirmaciones_documentales_sin_respaldo(LISTA, SIN_SOPORTES) == []

    @pytest.mark.parametrize("texto", [LISTA, TOTALIDAD], ids=["lista", "totalidad"])
    def test_con_soportes_a_la_vista_no_se_marca(self, texto):
        assert listas_de_soportes_sin_respaldo(texto, CON_SOPORTES) == []
        assert "LISTA_DE_SOPORTES_SIN_RESPALDO" not in _tipos(texto, CON_SOPORTES)

    def test_el_validador_tambien_la_ve(self):
        """El que pide el reintento a la IA: antes la veía de casualidad."""
        xml = f"<paciente>N/A</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA. {LISTA}</argumento>"
        reglas = [
            d["regla"] for d in detectar_defectos_criticos(xml, codigo_glosa="SO0101", evidencia="")
        ]
        assert "lista_de_soportes_sin_respaldo" in reglas
        assert "afirmacion_sin_soporte" not in reglas

    @pytest.mark.parametrize(
        "texto",
        [
            # Una lista de lo que exige la norma no dice que la factura lo trae.
            "LA RESOLUCIÓN 2284 DE 2023 EXIGE: (I) FACTURA; (II) RIPS; (III) EPICRISIS.",
            # Sin enumeración, no es la lista.
            "LA FACTURACIÓN INCORPORA LOS SERVICIOS PRESTADOS AL PACIENTE.",
            # Lo que una norma «incluye» describe la norma, no la factura.
            "LA RESOLUCIÓN 2284 DE 2023 INCLUYE: (I) FACTURA; (II) RIPS; (III) EPICRISIS.",
            # Un número no es el «1.» de una lista.
            "LA FACTURA INCLUYE: 1.500 UNIDADES DE INSUMOS.",
        ],
        ids=["lo_que_exige_la_norma", "sin_lista", "lo_que_incluye_la_norma", "un_numero"],
    )
    def test_lo_que_no_es_la_lista(self, texto):
        assert listas_de_soportes_sin_respaldo(texto, SIN_SOPORTES) == []
