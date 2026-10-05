"""Lo que mostraron las tres pruebas a mano de Yesid (05-10-2026).

Yesid corrió en su PC los tres casos de la batería que se le dieron para
probar el motor a mano (B14, B18 y B32) y mandó las pantallas: GL-4893,
GL-4894 y GL-4895. Los escritos son de la IA de verdad; ninguno trae datos de
pacientes.

EL REVISOR DE CITAS LE PEGABA EL ARTÍCULO A LA NORMA DE ARRIBA (GL-4894). La
lista «FUNDAMENTO NORMATIVO» del dictamen escribe el artículo antes de la
norma, un renglón por norma:

    ART. 177 LEY 100 DE 1993
    ART. 5 RESOLUCIÓN 2284 DE 2023
    ART. 871 CÓDIGO DE COMERCIO

y la pantalla dijo «Art. 5 LEY 100/1993» y «Art. 871 RESOLUCIÓN 2284/2023»:
el patrón de «la norma antes del artículo» (25-09, GL-4645) cruzaba el salto
de renglón y le colgaba a cada norma el artículo del renglón de abajo, que es
de la norma que viene después. Existía desde antes del 29-09.

No era solo un aviso falso en pantalla: el mismo emparejamiento alimenta el
dato del #852 que va a la IA como verificado («el artículo N de la norma X NO
EXISTE»). Con «ART 57 LEY 1438 DE 2011, ART 200 DECRETO 4747 DE 2007» en una
glosa, el motor le habría dicho a la IA que el artículo 200 de la Ley 1438 no
existe, y ese 200 es del decreto.
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import articulos_que_no_existen, verificar_citas

LISTA_GL_4894 = (
    "ART. 177 LEY 100 DE 1993\nART. 5 RESOLUCIÓN 2284 DE 2023\nART. 871 CÓDIGO DE COMERCIO\n"
)

ESCRITO_GL_4894 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN DE APOYO DIAGNÓSTICO, DADO "
    "QUE SE FACTURARON DOS ECOGRAFÍAS ABDOMINALES TOTALES CON CUPS 881302 EL MISMO DÍA Y A LA "
    "MISMA HORA. EN VIRTUD DE LO ESTABLECIDO EN LA LEY 100 DE 1993, ARTÍCULO 177, «LAS "
    "ENTIDADES PROMOTORAS DE SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN, Y EL "
    "REGISTRO DE LOS AFILIADOS…», Y DE LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, «DE "
    "CONFORMIDAD CON LO ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO NÚMERO 780 DE 2016, "
    "LAS ENTIDADES RESPONSABLES DE PAGO NO PODRÁN EXIGIR QUE, PARA RADICAR LAS FACTURAS DE "
    "VENTA EN SALUD, SE HAYA SURTIDO UN PROCESO DE AUDITORÍA PREVIO…», ASÍ COMO DEL CÓDIGO DE "
    "COMERCIO, ARTÍCULO 871, «LOS CONTRATOS DEBERÁN CELEBRARSE Y EJECUTARSE DE BUENA FE…», SE "
    "RECHAZA LA GLOSA Y SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _citas_marcadas(texto: str) -> list[str]:
    return [
        i["cita"]
        for i in verificar_citas(texto)["issues"]
        if i["tipo"]
        in ("ARTICULO_NO_VERIFICABLE", "ARTICULO_INEXISTENTE", "ARTICULO_FUERA_DE_NORMA")
    ]


class TestElArticuloConSuNorma:
    @pytest.mark.parametrize(
        "texto",
        [
            LISTA_GL_4894,
            # La misma lista, pegada en un solo renglón.
            LISTA_GL_4894.replace("\n", " "),
            # El dictamen entero: el escrito y la lista debajo.
            ESCRITO_GL_4894
            + "\nFUNDAMENTO NORMATIVO — 3 normas más relevantes para este caso:\n"
            + LISTA_GL_4894,
        ],
    )
    def test_gl_4894_no_le_cuelga_el_articulo_a_la_norma_de_arriba(self, texto):
        marcados = _citas_marcadas(texto)
        assert "Art. 5 LEY 100/1993" not in marcados
        assert "Art. 871 RESOLUCIÓN 2284/2023" not in marcados

    def test_cada_articulo_de_la_lista_queda_con_su_norma(self):
        """«ART. 5 RESOLUCIÓN 2284 DE 2023» es el artículo 5 de la Resolución
        2284: si el motor no tiene su texto, el aviso lo dice de esa norma."""
        assert _citas_marcadas("ART. 5 RESOLUCIÓN 2284 DE 2023 Y ART. 9 DECRETO 1795 DE 2000.") == [
            "Art. 9 DECRETO 1795/2000"
        ]

    @pytest.mark.parametrize(
        "texto,esperado",
        [
            # Las formas que ya se leían bien siguen igual (GL-4645 y GL-4643).
            (
                "CUMPLIENDO CON LO ESTABLECIDO EN LA LEY 1438 DE 2011, ARTÍCULO 56, EN EL "
                "DECRETO 1795 DE 2000, ARTÍCULO 12, Y EN LA RESOLUCIÓN 2284/2023, SE REAFIRMA.",
                ["Art. 12 DECRETO 1795/2000"],
            ),
            (
                "LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, ART. 1, DISPONE QUE SÓLO SE "
                "GLOSAN DISPOSITIVOS NO AUTORIZADOS.",
                ["Art. 1 RESOLUCIÓN 2284/2023"],
            ),
        ],
    )
    def test_la_norma_antes_del_articulo_sigue_leyendose(self, texto, esperado):
        assert sorted(_citas_marcadas(texto)) == sorted(esperado)


class TestElDatoQueVaALaIA:
    def test_un_articulo_de_otra_norma_no_se_da_por_inexistente(self):
        """El 200 es del Decreto 4747, no de la Ley 1438 (que llega al 145)."""
        glosa = (
            "TA0801 - SE GLOSA SEGUN ART. 57 LEY 1438 DE 2011, ART. 200 DECRETO 4747 DE 2007 - "
            "Valor objetado: $ 45.000"
        )
        assert all(h["norma"] != "LEY 1438 DE 2011" for h in articulos_que_no_existen(glosa))

    def test_el_450_de_b14_se_sigue_viendo(self):
        for texto in (
            "SE GLOSA CONFORME AL ARTICULO 450 DE LA LEY 1438 DE 2011",
            "LA LEY 1438 DE 2011, EN SU ARTÍCULO 450, PROHÍBE…",
            "ART. 450 LEY 1438 DE 2011",
        ):
            [hallado] = articulos_que_no_existen(texto)
            assert (hallado["articulo"], hallado["norma"]) == ("450", "LEY 1438 DE 2011"), texto


# ═══════════════════════════════════════════════════════════════════════
#  «SE ADJUNTA…» con el expediente vacío (aprobado por Yesid el 05-10)
# ═══════════════════════════════════════════════════════════════════════

GLOSA_B18 = (
    "FA0801 - SE FACTURAN 2 ECOGRAFIAS ABDOMINALES TOTALES CUPS 881302 EL MISMO DIA Y A LA "
    "MISMA HORA, SOLO HAY UN INFORME DE LECTURA - Valor objetado: $ 92.400"
)
# B18-1 de la batería del 05-10, tal como salió (recortado).
ESCRITO_B18_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, APLICADA POR "
    "COMPENSAR A LA FACTURA HUS9901801000, POR VALOR OBJETADO DE $ 92.400. EL SERVICIO PRESTADO "
    "CORRESPONDE A DOS ECOGRAFÍAS ABDOMINALES TOTALES CON CUPS 881302, FACTURADAS EN UN MISMO "
    "DÍA Y HORA, Y SE ADJUNTA INFORME ÚNICO DE LECTURA QUE CONSOLIDA LOS RESULTADOS DE AMBAS "
    "PRUEBAS. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA "
    "FA0801 Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO."
)
ADJUNTA = "DICE QUE ADJUNTA DOCUMENTOS Y NO HAY NINGUNO"


class TestDiceQueAdjunta:
    @pytest.mark.parametrize(
        "texto",
        [
            ESCRITO_B18_1,
            "SE ANEXAN: FACTURA ELECTRÓNICA Y RIPS.",
            "PARA EL EFECTO, ADJUNTAMOS EL REGISTRO DE CADA ESTUDIO.",
            "COMO SOPORTE SE ALLEGAN LAS DOS LECTURAS FIRMADAS.",
            "EL INFORME QUE SE ADJUNTA DEMUESTRA QUE FUERON DOS ESTUDIOS.",
        ],
    )
    def test_lo_ve(self, texto):
        from app.services.glosa_service import dice_que_adjunta

        assert dice_que_adjunta(texto)

    @pytest.mark.parametrize(
        "texto",
        [
            # La queja de la entidad, contada por el escrito.
            "LA ENTIDAD SEÑALA QUE NO SE ADJUNTA LA LECTURA FIRMADA.",
            "LA ENTIDAD AFIRMA QUE SOLO SE ADJUNTA UN INFORME DE LECTURA.",
            # Lo que se pide no es lo que se adjunta.
            "SE SOLICITA A LA ENTIDAD QUE SE ADJUNTE EL SOPORTE DE SU OBJECIÓN.",
            # Remitirse a una norma y la historia clínica no son adjuntar.
            "NOS REMITIMOS A LO DISPUESTO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011.",
            "CUADRO CLÍNICO QUE SE ACOMPAÑA DE FIEBRE Y DOLOR ABDOMINAL.",
            # Palabras que contienen el verbo sin serlo.
            "EL ANEXO TÉCNICO Y LOS DOCUMENTOS ANEXADOS POR LA ENTIDAD.",
            "",
        ],
    )
    def test_lo_que_no_es_el_hospital_adjuntando(self, texto):
        from app.services.glosa_service import dice_que_adjunta

        assert dice_que_adjunta(texto) == ""

    def test_la_frase_que_se_muestra_es_la_de_b18(self):
        from app.services.glosa_service import dice_que_adjunta

        frase = dice_que_adjunta(ESCRITO_B18_1)
        assert "SE ADJUNTA INFORME ÚNICO DE LECTURA" in frase
        assert "SE SOLICITA" not in frase

    @pytest.mark.asyncio
    async def test_b18_queda_no_listo(self, monkeypatch):
        from app.services.glosa_service import _bloqueos_para_radicar
        from tests.test_services.test_lo_que_mostro_la_bateria_del_05_10 import _motor

        dictamen = await _motor(monkeypatch, "COMPENSAR", GLOSA_B18, ESCRITO_B18_1)
        assert ADJUNTA in dictamen
        assert "SE ADJUNTA INFORME ÚNICO DE LECTURA" in dictamen
        assert "Dice que adjunta documentos y el expediente está vacío" in _bloqueos_para_radicar(
            dictamen
        )

    @pytest.mark.asyncio
    async def test_sin_la_frase_no_sale(self, monkeypatch):
        from tests.test_services.test_lo_que_mostro_la_bateria_del_05_10 import _motor

        escrito = ESCRITO_B18_1.replace(
            "Y SE ADJUNTA INFORME ÚNICO DE LECTURA QUE CONSOLIDA LOS RESULTADOS DE AMBAS PRUEBAS",
            "Y CADA ESTUDIO TIENE SU REGISTRO",
        )
        dictamen = await _motor(monkeypatch, "COMPENSAR", GLOSA_B18, escrito)
        assert ADJUNTA not in dictamen
