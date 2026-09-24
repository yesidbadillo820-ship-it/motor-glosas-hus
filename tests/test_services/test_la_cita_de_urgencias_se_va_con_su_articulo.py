"""La cita de urgencias se va con su artículo, y la frase general no es una norma.

24-09-2026, factura HUS0000538275, concepto AU0602 (GL-4637, $85.000). Una
cirugía programada, un glosa de dispositivos médicos, y el escrito salió con:

    «LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD
     «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA
     OBLIGATORIA…», Y LA RESOLUCIÓN 2284/2023…»

y en el FUNDAMENTO NORMATIVO, bajo «3 normas más relevantes», el renglón «LAS
REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD».

Esa frase la escribe el motor, no la IA. La IA citó el art. 168 de la Ley 100
(urgencias) con su texto. Como la glosa no es de urgencias, la red de agosto
cambió la cita por la frase general —eso está bien— pero el texto citado solo
lo quitaba si encontraba el punto dentro de 200 letras, y la oración era más
larga. Así, el escrito le atribuía a «las reglas generales» un texto de
urgencias. Y en el FUNDAMENTO la frase entró como norma porque el filtro de
normas corre cuando se arma el escrito, antes de esta red.

Con el texto crudo reconstruido, la red de antes producía lo de la pantalla
letra por letra (se comprobó el 24-09).
"""

from __future__ import annotations

import re

from app.services.glosa_service import GlosaService, _neutralizar_art_168_fuera_de_contexto

GLOSA_AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
ORACION_GL4637 = (
    "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA "
    "EN FORMA OBLIGATORIA…», Y LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE "
    "QUE LAS CAUSALES DE GLOSA SON TAXATIVAS Y NO PUEDEN SER APLICADAS SIN PRUEBA DE "
    "INADECUACIÓN, ASÍ COMO EL DECRETO 1795 DE 2000, QUE REGULA EL SUBSISTEMA DE SALUD DE LAS "
    "FUERZAS MILITARES Y RECONOCE LA COBERTURA DE LOS SERVICIOS PRESTADOS POR EL HUS."
)
ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO AUTORIZADOS. "
    f"{ORACION_GL4637} EN VIRTUD DE LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
FRASE_GENERAL = "LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"


def _dictamen(normas: str, argumento: str = ARGUMENTO) -> str:
    """La plantilla REAL: así le llega el escrito a esta red en producción."""
    servicio = GlosaService.__new__(GlosaService)
    return servicio._generar_dictamen_html(
        codigo="AU0602",
        valor="$85.000",
        cod_res="RE9901",
        desc_res="GLOSA NO ACEPTADA",
        argumento=argumento,
        eps="DISPENSARIO MEDICO",
        tipo="AUTORIZACION",
        normas_clave=normas,
    )


def _argumento(html: str) -> str:
    i = html.index("ESE HUS NO ACEPTA")
    return html[i : html.index("</div>", i)]


def _fundamento(html: str) -> str:
    i = html.index("FUNDAMENTO NORMATIVO")
    j = html.index("</div>", html.index("</div>", i) + 6)
    return re.sub(r"\s+", " ", html[i:j])


NORMAS_GL4637 = "ARTÍCULO 168 DE LA LEY 100 DE 1993|RESOLUCIÓN 2284/2023|DECRETO 1795/2000"


class TestElGL4637:
    def _salida(self) -> str:
        return _neutralizar_art_168_fuera_de_contexto(
            _dictamen(NORMAS_GL4637), texto_glosa=GLOSA_AU0602
        )

    def test_el_texto_de_urgencias_se_va_con_la_cita(self):
        salida = self._salida()
        assert "ATENCIÓN INICIAL DE URGENCIAS" not in salida
        assert "ARTÍCULO 168" not in salida

    def test_lo_demas_de_la_oracion_se_queda(self):
        arg = _argumento(self._salida())
        assert f"{FRASE_GENERAL}, Y LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD" in arg, arg
        assert "ASÍ COMO EL DECRETO 1795 DE 2000" in arg
        assert arg.rstrip().endswith("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")

    def test_la_frase_general_no_entra_como_norma(self):
        fundamento = _fundamento(self._salida())
        assert FRASE_GENERAL not in fundamento, fundamento
        assert "2 normas más relevantes para este caso" in fundamento, fundamento
        assert "RESOLUCIÓN 2284/2023" in fundamento and "DECRETO 1795/2000" in fundamento


class TestElFundamento:
    def test_si_el_168_era_la_unica_norma_se_va_el_recuadro(self):
        html = _dictamen("ARTÍCULO 168 DE LA LEY 100 DE 1993")
        salida = _neutralizar_art_168_fuera_de_contexto(html, texto_glosa=GLOSA_AU0602)
        assert "FUNDAMENTO NORMATIVO" not in salida
        assert salida.count("<div") == salida.count("</div>"), "el HTML quedó desbalanceado"

    def test_con_una_sola_norma_el_rotulo_va_en_singular(self):
        html = _dictamen("ARTÍCULO 168 DE LA LEY 100 DE 1993|RESOLUCIÓN 2284/2023")
        salida = _neutralizar_art_168_fuera_de_contexto(html, texto_glosa=GLOSA_AU0602)
        assert "1 norma relevante para este caso" in _fundamento(salida)

    def test_sin_el_168_el_fundamento_no_se_toca(self):
        html = _dictamen("RESOLUCIÓN 2284/2023|DECRETO 1795/2000")
        salida = _neutralizar_art_168_fuera_de_contexto(html, texto_glosa=GLOSA_AU0602)
        assert _fundamento(salida) == _fundamento(html)


class TestLaCitaDeUrgencias:
    def test_con_verbo_de_atribucion_tambien_se_va(self):
        arg = (
            "ESE HUS NO ACEPTA LA GLOSA. EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            "«LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA», Y LA "
            "HISTORIA CLÍNICA LO SOPORTA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _neutralizar_art_168_fuera_de_contexto(arg, texto_glosa=GLOSA_AU0602)
        assert "ATENCIÓN INICIAL DE URGENCIAS" not in salida
        assert f"{FRASE_GENERAL}, Y LA HISTORIA CLÍNICA LO SOPORTA." in salida, salida

    def test_la_cita_suelta_se_va_sola_sin_llevarse_lo_que_sigue(self):
        """La red de antes cortaba desde la cita hasta el punto, y se llevaba lo
        que viniera detrás en la misma oración."""
        arg = (
            "ESE HUS NO ACEPTA LA GLOSA CONFORME A «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER "
            "PRESTADA EN FORMA OBLIGATORIA», Y A LA RESOLUCIÓN 2284/2023, QUE EXIGE MOTIVAR LA "
            "GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _neutralizar_art_168_fuera_de_contexto(arg, texto_glosa=GLOSA_AU0602)
        assert "ATENCIÓN INICIAL DE URGENCIAS" not in salida
        assert "Y A LA RESOLUCIÓN 2284/2023, QUE EXIGE MOTIVAR LA GLOSA." in salida, salida

    def test_otra_cita_entre_comillas_no_se_toca(self):
        arg = (
            "EL CÓDIGO CIVIL DISPONE: «LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE». EL ARTÍCULO "
            "168 DE LA LEY 100 DE 1993 NO APLICA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _neutralizar_art_168_fuera_de_contexto(arg, texto_glosa=GLOSA_AU0602)
        assert "«LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE»" in salida

    def test_en_una_glosa_de_urgencias_no_se_toca_nada(self):
        """El control: cuando la glosa sí es de urgencias, el art. 168 aplica."""
        glosa = "CL0101 - ESTANCIA NO PERTINENTE. PACIENTE INGRESA POR URGENCIAS, TRIAGE II."
        html = _dictamen(NORMAS_GL4637)
        assert _neutralizar_art_168_fuera_de_contexto(html, texto_glosa=glosa) == html


class TestLoQueCazoLaRevision:
    """Revisión adversarial corta del 24-09 (noche) sobre el primer arreglo. El
    texto citado podía cruzar etiquetas: con una comilla sin cerrar tomaba como
    cierre la comilla de un atributo `style="…"` y se llevaba la petición y dos
    `</div>`. Estas pruebas miran el HTML entero, no solo el texto."""

    NORMAS = "RESOLUCIÓN 2284/2023|DECRETO 1795/2000"

    def _salida(self, argumento: str, normas: str = NORMAS) -> str:
        return _neutralizar_art_168_fuera_de_contexto(
            _dictamen(normas, argumento), texto_glosa=GLOSA_AU0602
        )

    def _sano(self, salida: str) -> None:
        assert salida.count("<div") == salida.count("</div>"), "el HTML quedó desbalanceado"
        assert "SE SOLICITA EL LEVANTAMIENTO" in salida, "se perdió la petición"
        assert "background:" not in _argumento(salida), "el CSS quedó dentro del escrito"

    def test_la_comilla_sin_cerrar_no_rompe_el_documento(self):
        self._sano(
            self._salida(
                "ESE HUS NO ACEPTA LA GLOSA AU0602. EL ARTÍCULO 168 DE LA LEY 100 DE 1993 "
                "ESTABLECE QUE «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA "
                "OBLIGATORIA. POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
            )
        )

    def test_la_respuesta_cortada_tampoco(self):
        self._sano(
            self._salida(
                "ESE HUS NO ACEPTA LA GLOSA AU0602. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA. "
                "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 SEÑALA QUE «LA ATENCIÓN INICIAL DE "
                "URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS ENTIDADES"
            )
        )

    def test_comillas_mezcladas(self):
        self._sano(
            self._salida(
                'ESE HUS NO ACEPTA LA GLOSA AU0602. EL ARTÍCULO 168 DE LA LEY 100 DE 1993 "LA '
                "ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA”, Y LA "
                "RESOLUCIÓN 2284/2023 EXIGE MOTIVAR LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA "
                "GLOSA."
            )
        )

    def test_la_cita_entre_comillas_rectas(self):
        """La comilla que CIERRA la cita no es la que abre un texto citado."""
        salida = self._salida(
            'ESE HUS NO ACEPTA LA GLOSA AU0602. LA EPS SUSTENTA LA GLOSA EN "EL ARTÍCULO 168 DE '
            'LA LEY 100 DE 1993" Y EN LA RESOLUCIÓN 3047 DE 2008, QUE NO APLICAN A UNA CIRUGÍA '
            "PROGRAMADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        self._sano(salida)
        assert '" Y EN LA RESOLUCIÓN 3047 DE 2008' in salida

    def test_dos_citas_entre_comillas_rectas_no_se_pegan(self):
        salida = self._salida(
            'ESE HUS NO ACEPTA LA GLOSA AU0602. LA EPS INVOCA "EL ARTÍCULO 168 DE LA LEY 100 DE '
            '1993" Y "LA RESOLUCIÓN 3047 DE 2008" SIN MOTIVAR. SE SOLICITA EL LEVANTAMIENTO DE LA '
            "GLOSA."
        )
        assert f'{FRASE_GENERAL}" Y "LA RESOLUCIÓN 3047 DE 2008" SIN MOTIVAR' in salida

    def test_la_otra_norma_del_renglon_se_queda_en_el_fundamento(self):
        salida = self._salida(
            "ESE HUS NO ACEPTA LA GLOSA AU0602. EL DECRETO 780 DE 2016 REGULA LA AUTORIZACIÓN. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            "ARTÍCULO 168 DE LA LEY 100 DE 1993 Y DECRETO 780 DE 2016|RESOLUCIÓN 2284/2023",
        )
        fundamento = _fundamento(salida)
        assert "DECRETO 780 DE 2016" in fundamento, fundamento
        assert "168" not in fundamento and FRASE_GENERAL not in fundamento
        assert "2 normas más relevantes para este caso" in fundamento

    def test_en_virtud_del_articulo_no_se_come_la_palabra(self):
        """Venía de antes: «EN VIRTUD DEL ARTÍCULO 168…» salía «EN VIRTUD DLAS…»."""
        salida = _neutralizar_art_168_fuera_de_contexto(
            "EN VIRTUD DEL ARTÍCULO 168 DE LA LEY 100 DE 1993, SE SOLICITA EL LEVANTAMIENTO.",
            texto_glosa=GLOSA_AU0602,
        )
        assert salida.startswith(f"EN VIRTUD DE {FRASE_GENERAL}, SE SOLICITA"), salida


class TestLaPeticionNoSeVaConLaFraseDeUrgencias:
    """La frase suelta de urgencias se corta hasta el punto. Si quedó sin
    punto y siguió derecho hasta la petición, se llevaba la petición: en 600
    argumentos armados al azar, 109 veces con la versión de antes. Ahora lo de
    urgencias se va y la petición se queda."""

    def test_la_peticion_pegada_a_la_frase_de_urgencias_se_queda(self):
        salida = _neutralizar_art_168_fuera_de_contexto(
            "ESE HUS NO ACEPTA LA GLOSA. EL ARTÍCULO 168 DE LA LEY 100 DE 1993 «LA ATENCIÓN "
            "INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA A TODOS SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.",
            texto_glosa=GLOSA_AU0602,
        )
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in salida, salida
        assert "ATENCIÓN INICIAL DE URGENCIAS" not in salida
