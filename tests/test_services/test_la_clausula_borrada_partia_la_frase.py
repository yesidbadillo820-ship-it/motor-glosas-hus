"""La red que borra la cláusula inventada dejaba media palabra en el escrito.

17-09-2026, factura HUS0000548808 del DISPENSARIO MÉDICO, concepto 2 (SO4201,
código FMQ5118). El dictamen salió a pantalla con esto:

    «…Y CONSTITUYE EL DOCUMENTO DE COMPRA REQUERIDO.OS MEDICUQUIRÚRGICOS. EN
    TERCER LUGAR, TODOS LOS SOPORTES EXIGIBLES…»

Ese «.OS» pegado al punto es el rabo de una palabra. Y el escrito pasa de «EN
PRIMER LUGAR» a «EN TERCER LUGAR» sin segundo: ahí estaba la oración que el
motor borró, con razón, porque transcribía una cláusula de un contrato que no
llegó entre los soportes. Lo que estuvo mal fue CÓMO la borró.

La causa: el recorte terminaba a los 80 caracteres después de las comillas de
cierre, contados a ciegas, sin llegar al punto. Si a la oración le quedaba más
cola que eso, el corte caía dentro de una palabra y el pedazo sobrante quedaba
soldado al punto de la frase anterior.

No es la primera vez. El 15-09 salió igual en FAMISANAR («…AL PRESENTE
SERVICIO.OS A LA UVB MENOS CINCO POR CIENTO.») y entonces se tapó el síntoma
con una red aparte —`_quitar_frase_mutilada`— que en este camino no corre. La
causa siguió viva doce días y volvió a salir en un escrito que iba a radicarse.

Acá se arregla la causa: el recorte se lleva LA ORACIÓN COMPLETA, hasta su
punto, que es lo que el docstring de la red ya prometía. Y de todos modos queda
la red de respaldo detrás, por si alguna vez vuelve a colarse un pedazo.
"""

from __future__ import annotations

import re

import pytest

from app.services.glosa_service import _clausulas_transcritas_sin_respaldo

SOLO_HISTORIA = "═══ DOCUMENTO: HEV_900006037_HUS548808.pdf ═══\nINGRESO A QUIRÓFANO"
CON_CONTRATO = "═══ DOCUMENTO: contrato_440_dmbug.pdf ═══\nCLAUSULA SEGUNDA…"

# El concepto 2 de la 548808, tal como lo armó el modelo antes del recorte.
DICTAMEN_548808 = (
    "EN PRIMER LUGAR, LA ENTIDAD RECLAMA LA AUSENCIA DE FACTURA DE COMPRA Y "
    "AUTORIZACIÓN; SIN EMBARGO, LA FACTURA ELECTRÓNICA DE VENTA SE ENCUENTRA "
    "ADJUNTADA EN EL EXPEDIENTE Y CONSTITUYE EL DOCUMENTO DE COMPRA REQUERIDO. "
    "EN SEGUNDO LUGAR, LA CLÁUSULA SEXTA DEL CONTRATO 440-DIGSA/DMBUG-2025 "
    "ESTABLECE QUE «EL PRESTADOR PODRÁ FACTURAR LOS INSUMOS EFECTIVAMENTE "
    "UTILIZADOS EN EL ACTO QUIRÚRGICO», DE MODO QUE NO SE REQUIERE AUTORIZACIÓN "
    "PREVIA E INDIVIDUAL PARA CADA UNO DE LOS INSUMOS MEDICOQUIRÚRGICOS. "
    "EN TERCER LUGAR, TODOS LOS SOPORTES EXIGIBLES SE HAN ENTREGADO."
)

# Un punto con dos o tres letras pegadas y espacio detrás: el rabo de palabra.
_RABO_DE_PALABRA = re.compile(r"\.[A-ZÁÉÍÓÚÑ]{1,3}(?=\s)")


class TestElEscritoNoSalePartido:
    def test_no_queda_el_rabo_de_la_palabra(self):
        """Lo que vio el auditor en pantalla: «REQUERIDO.OS MEDICU…»."""
        limpio, borrados = _clausulas_transcritas_sin_respaldo(DICTAMEN_548808, SOLO_HISTORIA)
        assert borrados, "La cláusula inventada tiene que salir del escrito."
        rabo = _RABO_DE_PALABRA.search(limpio)
        if rabo:
            pytest.fail(
                "Quedó media palabra pegada al punto: "
                f"«{limpio[max(0, rabo.start() - 40) : rabo.start() + 40]}»"
            )

    def test_la_oracion_inventada_se_va_entera(self):
        limpio, _ = _clausulas_transcritas_sin_respaldo(DICTAMEN_548808, SOLO_HISTORIA)
        assert "CLÁUSULA SEXTA" not in limpio
        assert "EL PRESTADOR PODRÁ FACTURAR" not in limpio
        assert "MEDICOQUIRÚRGICOS" not in limpio, (
            "El final de la oración inventada se quedó suelto en el escrito."
        )

    def test_lo_que_estaba_bien_escrito_no_se_toca(self):
        limpio, _ = _clausulas_transcritas_sin_respaldo(DICTAMEN_548808, SOLO_HISTORIA)
        assert "EN PRIMER LUGAR, LA ENTIDAD RECLAMA" in limpio
        assert "CONSTITUYE EL DOCUMENTO DE COMPRA REQUERIDO." in limpio
        assert "EN TERCER LUGAR, TODOS LOS SOPORTES EXIGIBLES SE HAN ENTREGADO." in limpio

    def test_las_dos_frases_buenas_quedan_pegadas_por_el_punto(self):
        """Sin dos espacios ni un punto huérfano en medio."""
        limpio, _ = _clausulas_transcritas_sin_respaldo(DICTAMEN_548808, SOLO_HISTORIA)
        assert "REQUERIDO. EN TERCER LUGAR" in limpio
        assert "  " not in limpio
        assert " ." not in limpio


class TestLaColaLargaYaNoSeCortaALos80:
    """El defecto era el número 80. Estas fijan que ya no manda el conteo."""

    def _con_cola(self, cola: str) -> str:
        return (
            "PRIMERO. LA CLÁUSULA QUINTA DISPONE QUE «EL PAGO SE HARÁ DENTRO DE "
            "LOS CINCO DÍAS» " + cola + " ÚLTIMO RENGLÓN."
        )

    @pytest.mark.parametrize(
        "cola",
        [
            "Y ESO CIERRA.",
            "Y ESO APLICA A TODOS Y CADA UNO DE LOS SERVICIOS PRESTADOS POR EL "
            "HOSPITAL DURANTE LA VIGENCIA DEL ACUERDO SUSCRITO ENTRE LAS PARTES.",
            "CONFORME AL ART. 87 DEL DECRETO 2423 DE 1996 Y A LO PACTADO POR LAS "
            "PARTES EN EL ANEXO NO. 1 DEL MISMO CONTRATO INTERADMINISTRATIVO.",
            "POR UN VALOR DE $1.980.000 QUE LA ENTIDAD RECONOCIÓ EN SU MOMENTO SIN "
            "OBSERVACIÓN ALGUNA DENTRO DEL TÉRMINO LEGAL.",
        ],
        ids=["cola-corta", "cola-larga", "con-abreviaturas", "con-miles"],
    )
    def test_se_borra_hasta_el_punto_y_no_a_mitad_de_palabra(self, cola):
        d = self._con_cola(cola)
        limpio, borrados = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert borrados, "La cláusula inventada tiene que salir."
        assert "CLÁUSULA QUINTA" not in limpio
        assert _RABO_DE_PALABRA.search(limpio) is None, f"Corte a mitad de palabra: {limpio}"
        assert "PRIMERO." in limpio
        assert "ÚLTIMO RENGLÓN." in limpio

    def test_el_numero_de_miles_no_se_parte(self):
        """«$1.980.000» tiene puntos adentro: no son el final de la oración."""
        d = self._con_cola("POR UN VALOR DE $1.980.000 RECONOCIDO EN SU MOMENTO.")
        limpio, _ = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert "980.000" not in limpio, "Cortó dentro del número y dejó el resto suelto."
        assert "1.980" not in limpio


class TestLoQueNoCambia:
    """El arreglo es del corte, no del criterio: lo que antes se respetaba,
    se sigue respetando."""

    def test_la_cita_de_una_norma_no_se_toca(self):
        d = (
            "PRIMERO. LA CLÁUSULA DE LA LEY 1751 DE 2015 ESTABLECE QUE «LA SALUD ES "
            "UN DERECHO FUNDAMENTAL AUTÓNOMO E IRRENUNCIABLE». SEGUNDO."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert borrados == []
        assert limpio == d

    def test_si_el_contrato_esta_entre_los_soportes_no_se_borra(self):
        limpio, borrados = _clausulas_transcritas_sin_respaldo(DICTAMEN_548808, CON_CONTRATO)
        assert borrados == []
        assert limpio == DICTAMEN_548808

    def test_dictamen_vacio(self):
        assert _clausulas_transcritas_sin_respaldo("", SOLO_HISTORIA) == ("", [])

    def test_sin_clausula_no_hay_nada_que_borrar(self):
        d = "EL SERVICIO SE PRESTÓ CONFORME A LA LEX ARTIS. SE SOLICITA EL LEVANTAMIENTO."
        assert _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA) == (d, [])


class TestLaNormaNOMBRADAENLACOLANoSalvaLaClausula:
    """La excepción de las normas mira a quién se le atribuye el texto citado,
    y eso va ANTES de las comillas.

    Al alargar el recorte hasta el punto, la oración entera entró a la
    comparación y con ella su cola. Bastaba que la frase terminara nombrando un
    decreto para que una cláusula inventada quedara a salvo: la red se apagaba
    justo en los escritos más trabajados, que son los que citan normas.
    """

    def test_la_clausula_se_borra_aunque_la_cola_nombre_un_decreto(self):
        d = (
            "PRIMERO. LA CLÁUSULA QUINTA DISPONE QUE «EL PAGO SE HARÁ DENTRO DE "
            "LOS CINCO DÍAS», CONFORME AL ART. 87 DEL DECRETO 2423 DE 1996. ÚLTIMO."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert borrados, "La cola nombra un decreto, pero lo citado es una cláusula."
        assert "CLÁUSULA QUINTA" not in limpio
        assert "ÚLTIMO." in limpio

    def test_si_la_norma_esta_en_la_atribucion_si_se_respeta(self):
        d = (
            "PRIMERO. LA CLÁUSULA DE LA RESOLUCIÓN 2284 DE 2023 ESTABLECE QUE «LAS "
            "ENTIDADES RESPONSABLES DE PAGO NO PODRÁN EXIGIR AUDITORÍA PREVIA». ÚLTIMO."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert borrados == []
        assert limpio == d


class TestLaEtiquetaHtmlSobrevive:
    """Un reemplazo que cruza una etiqueta termina imprimiendo código en el
    papel que lee la entidad. Ya pasó una vez y no se repite."""

    def test_no_se_rompe_el_html_del_dictamen(self):
        d = (
            "<p>PRIMERO.</p><p>LA CLÁUSULA QUINTA DISPONE QUE «EL PAGO SE HARÁ "
            "DENTRO DE LOS CINCO DÍAS HÁBILES SIGUIENTES».</p><p>ÚLTIMO.</p>"
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert limpio.count("<p>") == limpio.count("</p>"), f"HTML roto: {limpio}"
        assert "style=" not in limpio
        assert "ÚLTIMO." in limpio


class TestLaRedDeRespaldo:
    """Aunque el recorte ya termina en punto, detrás sigue la red que se lleva
    la oración mutilada. Es la del 15-09 y no se desmonta."""

    def test_el_pedazo_que_ya_venia_pegado_se_va(self):
        d = (
            "PRIMERO. LA CLÁUSULA QUINTA DISPONE QUE «EL PAGO SE HARÁ DENTRO DE "
            "LOS CINCO DÍAS».OS A LA UVB MENOS CINCO POR CIENTO. ÚLTIMO."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(d, SOLO_HISTORIA)
        assert borrados
        assert "UVB MENOS CINCO" not in limpio
        assert _RABO_DE_PALABRA.search(limpio) is None
        assert "ÚLTIMO." in limpio
