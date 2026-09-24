"""Lo entrecomillado no siempre es una cita: a veces es relleno.

22-09-2026, factura HUS0000538275 del Dispensario. Dos de los tres escritos
salieron con esto, y los dos iban a radicarse:

    concepto 1 ($804.000)
        «SE AÑADE LA CLÁUSULA PREVENTIVA: EN LOS TÉRMINOS DE CLÁUSULA X.»

    concepto 2 ($85.000)
        «EN VIRTUD DE LA DEFINICIÓN TAXATIVA, EN LOS TÉRMINOS DE DISPOSITIVOS
         MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS»

«CLÁUSULA X» es un espacio sin llenar. Lo segundo es un pedazo de la causal que
la propia entidad escribió, pegado a media oración. Son $889.000 de los
$1.327.400 de esa factura.

LOS DOS SALEN DE LA MISMA RED, y su idea era buena: una cita que no se puede
verificar pierde las comillas y queda como paráfrasis, así no se radica una cita
textual inventada pero no se pierde el contenido del argumento. Eso se conserva.

Lo que faltaba es que nunca miraba QUÉ estaba conservando. Cuando lo
entrecomillado era un relleno o un jirón, el resultado no era una paráfrasis
neutra: era basura visible en un documento legal.

Ahora se juzga el contenido. Si es una proposición, se conserva como siempre. Si
no lo es, se borra la oración entera — con el cuidado del 17-09: hasta el punto,
sin cortar palabras y sin cruzar etiquetas.

NO ES UNA RED NUEVA. Es ésta, mirando lo que antes no miraba. La regla de la
casa desde el 21-09: «no se agrega una red nueva sin retirar otra». Arreglar
esto con un regex más habría sido la red 208, y mañana aparece la forma 209.
"""

from __future__ import annotations

import pytest

from app.services.glosa_service import (
    _MARCA_DE_ORACION_MUERTA,
    _borrar_las_oraciones_marcadas,
    _descomillar_citas_falsas,
    _es_una_proposicion_citable,
    _quitar_comillas_sin_cerrar,
)


def _issue(cita: str) -> list[dict]:
    return [{"tipo": "CITA_LITERAL_FALSA", "cita": "«" + cita + "»"}]


class TestLosDosEscritosDeLa538275:
    """Los casos exactos que salieron, con su plata."""

    def test_el_concepto_1_ya_no_dice_clausula_x(self):
        cita = (
            "CLÁUSULA X. LA ENTIDAD NO PODRÁ REABRIR LA PRESENTE GLOSA UNA VEZ EMITIDA LA RESPUESTA"
        )
        texto = (
            "EN VIRTUD DE LA LEY 100 DE 1993. SE AÑADE LA CLÁUSULA PREVENTIVA: "
            f"«{cita}». EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA "
            "GLOSA AU0601."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert "CLÁUSULA X" not in r
        assert "SE AÑADE LA CLÁUSULA PREVENTIVA" not in r, (
            "quedó la instrucción de máquina en el escrito"
        )
        assert "EN VIRTUD DE LA LEY 100 DE 1993." in r, "se llevó prosa buena"
        assert "SE SOLICITA EL LEVANTAMIENTO" in r, "se perdió la petición"

    def test_el_concepto_2_ya_no_pega_la_causal_a_media_oracion(self):
        glosa = (
            "AU0602 Los dispositivos médicos que vienen relacionados o justificados "
            "en los soportes de la factura no corresponden a los autorizados, sin la "
            "debida justificación"
        )
        cita = (
            "dispositivos médicos que vienen relacionados o justificados en los "
            "soportes de la factura no corresponden a los autorizados"
        )
        texto = (
            "EL SERVICIO ESTÁ DOCUMENTADO EN LOS SOPORTES. EN VIRTUD DE LA DEFINICIÓN "
            f"TAXATIVA, «{cita}», SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita), texto_glosa=glosa)
        assert "DEFINICIÓN TAXATIVA" not in r
        assert "EL SERVICIO ESTÁ DOCUMENTADO EN LOS SOPORTES." in r

    def test_no_queda_una_comilla_abierta_sin_cerrar(self):
        """El concepto 2 salió con un « que se abría y nunca se cerraba."""
        cita = "DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS AQUÍ"
        texto = f"PRIMERO. «{cita}». Y ADEMÁS « SE SOLICITA EL LEVANTAMIENTO."
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert r.count("«") == r.count("»"), f"quedó una comilla sin pareja: {r}"


class TestQueEsUnaCitaYQueEsRelleno:
    @pytest.mark.parametrize(
        "relleno",
        [
            "CLÁUSULA X. LA ENTIDAD NO PODRÁ REABRIR LA GLOSA",
            "CLAUSULA N DEL CONTRATO SUSCRITO ENTRE LAS PARTES",
            "ARTÍCULO N DEL CONTRATO QUE REGULA LA MATERIA AQUÍ",
            "ART. X SOBRE EL RECONOCIMIENTO DEL VALOR FACTURADO",
            "[ENTIDAD] RECONOCERÁ EL VALOR FACTURADO EN LOS TÉRMINOS PACTADOS",
            "XXXX RECONOCERÁ EL VALOR FACTURADO SEGÚN LO PACTADO",
            "de la factura",
            "",
        ],
        ids=[
            "clausula-X",
            "clausula-N",
            "articulo-N",
            "art-X",
            "placeholder-en-corchetes",
            "equis-de-relleno",
            "muy-corta",
            "vacia",
        ],
    )
    def test_esto_no_es_una_cita(self, relleno):
        assert not _es_una_proposicion_citable(relleno)

    @pytest.mark.parametrize(
        "cita",
        [
            "el pagador reconocerá la factura dentro de los veintidós días hábiles",
            "LA SALUD ES UN DERECHO FUNDAMENTAL AUTÓNOMO E IRRENUNCIABLE",
            "TODO CONTRATO LEGALMENTE CELEBRADO ES UNA LEY PARA LOS CONTRATANTES",
            "LOS CONTRATOS DEBERÁN CELEBRARSE Y EJECUTARSE DE BUENA FE SIEMPRE",
        ],
    )
    def test_esto_si_es_una_cita(self, cita):
        assert _es_una_proposicion_citable(cita)

    def test_un_pedazo_de_la_glosa_no_es_una_cita_nuestra(self):
        glosa = (
            "SE OBJETA PROCEDIMIENTO QUIRURGICO NO FACTURABLE POR TIPO DE CIRUGIA "
            "DESMONTE DE COLOSTOMIA SEGUN LO PACTADO"
        )
        pedazo = "PROCEDIMIENTO QUIRURGICO NO FACTURABLE POR TIPO DE CIRUGIA"
        assert _es_una_proposicion_citable(pedazo), "sin la glosa, parece una frase"
        assert not _es_una_proposicion_citable(pedazo, texto_glosa=glosa), (
            "con la glosa a la vista, se ve que es la causal copiada"
        )


class TestLoQueLaRedSEGUIAHACIENDOBIEN:
    """La idea original se conserva: una cita que SÍ es una frase no se pierde,
    sólo deja de atribuirse como copia literal."""

    def test_una_cita_de_verdad_se_conserva_como_parafrasis(self):
        cita = (
            "el pagador reconocerá la factura dentro de los veintidós días hábiles "
            "siguientes a su radicación"
        )
        texto = f"EL CONTRATO ESTABLECE: «{cita}». SE SOLICITA EL LEVANTAMIENTO."
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert "veintidós días hábiles" in r, "se perdió el contenido del argumento"
        assert "«" not in r, "quedó atribuida como copia literal"
        assert "SE SOLICITA EL LEVANTAMIENTO." in r

    def test_sin_hallazgos_el_texto_no_se_toca(self):
        texto = "ESE HUS NO ACEPTA LA GLOSA. «UNA CITA CUALQUIERA DE LA NORMA AQUÍ»."
        assert _descomillar_citas_falsas(texto, []) == texto

    def test_una_cita_verificada_no_se_toca(self):
        """Sólo se tocan las que el verificador marcó como falsas."""
        texto = "EL ART. 1 DISPONE: «LA SALUD ES UN DERECHO FUNDAMENTAL AUTÓNOMO»."
        otra = _issue("una cita completamente distinta que no aparece en el texto")
        assert _descomillar_citas_falsas(texto, otra) == texto


class TestElRecorteNoParteElEscrito:
    """La lección del 17-09: un corte a ciegas dejó «REQUERIDO.OS MEDICU…»."""

    def test_no_queda_media_palabra_pegada_a_un_punto(self):
        import re

        cita = "CLÁUSULA X. EL PAGADOR RECONOCERÁ LO FACTURADO SEGÚN LO PACTADO"
        texto = (
            "EL VALOR FACTURADO CORRESPONDE A LO PACTADO EN EL ANEXO No. 1 DEL "
            f"CONTRATO POR $1.980.000. SE AÑADE: «{cita}». EN ESE ORDEN DE IDEAS, "
            "SE SOLICITA EL LEVANTAMIENTO."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita))
        rabo = re.search(r"\.[A-ZÁÉÍÓÚÑ]{1,3}(?=\s)", r)
        if rabo:
            pytest.fail(f"frase partida: «{r[max(0, rabo.start() - 40) : rabo.start() + 40]}»")
        assert "1.980.000" in r, "cortó dentro del número de miles"
        assert "SE SOLICITA EL LEVANTAMIENTO." in r

    def test_no_se_rompe_el_html(self):
        cita = "CLÁUSULA X. EL PAGADOR RECONOCERÁ LO FACTURADO SEGÚN LO PACTADO"
        texto = f"<p>PRIMERO.</p><p>SE AÑADE: «{cita}».</p><p>ÚLTIMO.</p>"
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert r.count("<p>") == r.count("</p>"), f"HTML roto: {r}"
        assert "ÚLTIMO." in r


_CRUDO_AU0602 = (
    "EN VIRTUD DE LA DEFINICIÓN TAXATIVA, «DISPOSITIVOS MÉDICOS NO CORRESPONDEN A "
    "LOS AUTORIZADOS», Y DE ACUERDO CON LAS REGLAS GENERALES DEL SISTEMA GENERAL DE "
    "SEGURIDAD SOCIAL EN SALUD, « EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA Y "
    "DE LA RESOLUCIÓN 2284/2023, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_GLOSA_AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de la factura de venta en salud no corresponden a los autorizados, sin "
    "la debida justificación"
)


class TestLaComillaDelAU0602:
    """24-09-2026, concepto AU0602 de la 538275, otra vuelta — y lo que de verdad pasó.

    El escrito salió con «SALUD, « EN APLICACIÓN DEL PRINCIPIO PACTA SUNT
    SERVANDA…»: una comilla que abre y nunca cierra. La primera explicación
    (PR #809) fue que la red de citas del 22-09 no la había visto. Era falsa:
    esa red SÍ la quita —la prueba de abajo lo demuestra con el texto crudo
    reconstruido—. El motor del PC de cartera seguía corriendo código de antes
    del 22-09 porque nadie lo había reiniciado después de bajarlo.
    """

    def test_la_red_del_22_09_ya_la_quitaba(self):
        issues = [
            {
                "tipo": "CITA_LITERAL_FALSA",
                "cita": "«DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS»",
            }
        ]
        r = _descomillar_citas_falsas(_CRUDO_AU0602, issues, texto_glosa=_GLOSA_AU0602)
        assert "«" not in r and "»" not in r, r
        assert "PACTA SUNT SERVANDA" in r
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in r
        # 24-09-2026 (tarde): esta prueba solo miraba la comilla, y pasaba con
        # el pedazo de la causal todavía pegado. Ver TestElGL4634.
        assert "DEFINICIÓN TAXATIVA" not in r, r


# ── El caso real, tal como salió en el lote del 24-09 (GL-4634) ────────────
#
# El texto que devolvió la IA (el mismo del GL-4632: la respuesta guardada) y la
# glosa tal como la carga la pantalla del lote. Con esto, la red de antes
# producía el GL-4634 LETRA POR LETRA —se comprobó el 24-09—:
#
#   «…EN VIRTUD DE LA DEFINICIÓN TAXATIVA, EN LOS TÉRMINOS DE DISPOSITIVOS
#    MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS, Y DE ACUERDO CON…»
#
# El crudo es una reconstrucción (el original vive en la memoria de la IA del
# PC); que la red de antes lo convierta exactamente en lo que salió en pantalla
# es lo que lo respalda.
_CRUDO_GL4634 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO AUTORIZADOS, "
    "APLICADA POR DISPENSARIO MEDICO A LA FACTURA HUS0000538275, POR VALOR OBJETADO DE "
    "$85.000. EL SERVICIO PRESTADO ES UN PROCEDIMIENTO QUIRÚRGICO, código FMQ0429, FACTURADO "
    "CONFORME A LA TARIFA SOAT PLENO EN EL CONTRATO 440-DIGSA/DMBUG-2025 VIGENTE HASTA 30 DE "
    "JULIO DE 2026. LA ENTIDAD RECLAMA QUE LOS DISPOSITIVOS INCLUIDOS NO CORRESPONDEN A LOS "
    "AUTORIZADOS, SIN EMBARGO DICHOS ELEMENTOS FORMAN PARTE INTEGRAL DE LOS MATERIALES DEL "
    "PROCEDIMIENTO Y ESTÁN DOCUMENTADOS EN LOS SOPORTES ADJUNTOS. EN VIRTUD DE LA DEFINICIÓN "
    "TAXATIVA, «DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS», Y DE ACUERDO CON LAS "
    "REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD, « EN APLICACIÓN DEL "
    "PRINCIPIO PACTA SUNT SERVANDA Y DE LA RESOLUCIÓN 2284/2023, SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)
_GLOSA_DEL_LOTE = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
_CITA_GL4634 = "DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS"


class TestElGL4634:
    """24-09-2026, tarde. El lote de la 538275 volvió a sacar el AU0602 sin la
    comilla, pero con el pedazo de la causal pegado a media oración. Así
    escrito, el hospital decía que los dispositivos no correspondían a lo
    autorizado: justo lo que alega la entidad.

    Dos huecos, y había que tapar los dos juntos:

    1. La red reconocía un pedazo de la causal solo si iba SEGUIDO, palabra por
       palabra. La IA lo resumió (se saltó «que vienen relacionados o
       justificados en los soportes…») y la red lo tomó por una cita buena.
    2. Si lo hubiera reconocido, habría borrado la oración entera, que era la
       misma que terminaba en «SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA». Arreglar
       solo el punto 1 dejaba el escrito sin petición.
    """

    def _salida(self) -> str:
        return _descomillar_citas_falsas(
            _CRUDO_GL4634, _issue(_CITA_GL4634), texto_glosa=_GLOSA_DEL_LOTE
        )

    def test_el_resumen_de_la_causal_no_es_una_cita(self):
        assert not _es_una_proposicion_citable(_CITA_GL4634, _GLOSA_DEL_LOTE)

    def test_el_pedazo_y_su_presentacion_se_van(self):
        r = self._salida()
        assert "DEFINICIÓN TAXATIVA" not in r
        assert "EN LOS TÉRMINOS DE DISPOSITIVOS" not in r
        assert "«" not in r and "»" not in r

    def test_la_peticion_y_su_fundamento_se_quedan(self):
        r = self._salida()
        assert r.endswith(
            "SOPORTES ADJUNTOS. DE ACUERDO CON LAS REGLAS GENERALES DEL SISTEMA GENERAL DE "
            "SEGURIDAD SOCIAL EN SALUD, EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA Y DE "
            "LA RESOLUCIÓN 2284/2023, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        ), r[-400:]

    def test_lo_de_antes_no_se_toca(self):
        r = self._salida()
        assert r.startswith(
            "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO "
            "AUTORIZADOS, APLICADA POR DISPENSARIO MEDICO A LA FACTURA HUS0000538275"
        )
        assert "Y ESTÁN DOCUMENTADOS EN LOS SOPORTES ADJUNTOS." in r


class TestElResumenDeLaCausal:
    """Cuándo unas palabras «son la causal resumida» y cuándo no."""

    def test_sin_tildes_tambien(self):
        assert not _es_una_proposicion_citable(
            "DISPOSITIVOS MEDICOS NO CORRESPONDEN A LOS AUTORIZADOS", _GLOSA_DEL_LOTE
        )

    def test_una_frase_con_palabras_que_la_causal_no_trae_sigue_siendo_cita(self):
        assert _es_una_proposicion_citable(
            "LOS DISPOSITIVOS MÉDICOS DEBEN CORRESPONDER A LO PRESCRITO", _GLOSA_DEL_LOTE
        )

    def test_palabras_regadas_por_toda_la_glosa_no_son_un_resumen(self):
        """Las mismas palabras, en orden, pero a cien palabras de distancia: eso
        es casualidad, no la causal resumida."""
        relleno = " ".join(["relleno"] * 40)
        glosa = (
            f"los dispositivos {relleno} médicos {relleno} no {relleno} corresponden "
            f"{relleno} a los {relleno} autorizados"
        )
        assert _es_una_proposicion_citable(_CITA_GL4634, glosa)

    def test_sin_texto_de_glosa_no_se_juzga(self):
        assert _es_una_proposicion_citable(_CITA_GL4634, "")


def _borrar(oracion: str) -> str:
    return _borrar_las_oraciones_marcadas(oracion.replace("@", _MARCA_DE_ORACION_MUERTA))


class TestLaPeticionNoSeVaConElPedazo:
    """La oración con el pedazo se va entera, salvo que traiga la petición:
    entonces se va solo la cláusula del pedazo (y la que lo presentaba)."""

    @pytest.mark.parametrize(
        ("entra", "sale"),
        [
            (
                "PRIMERO. CONFORME AL ARTÍCULO 57 DE LA LEY 1438, EN VIRTUD DE LA DEFINICIÓN "
                "TAXATIVA, @, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602.",
                "PRIMERO. CONFORME AL ARTÍCULO 57 DE LA LEY 1438, SE SOLICITA EL LEVANTAMIENTO "
                "DE LA GLOSA AU0602.",
            ),
            (
                "PRIMERO. EN LOS TÉRMINOS DE @ SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA, EN LOS TÉRMINOS DE @.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA, CONFORME A LA DEFINICIÓN, @.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA POR @.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "PRIMERO. SE SOLICITA, @, EL LEVANTAMIENTO DE LA GLOSA.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "PRIMERO. @, Y @, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
                "PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "Primero. Conforme a la norma, @, se solicita el levantamiento de la glosa.",
                "Primero. Se solicita el levantamiento de la glosa.",
            ),
        ],
        ids=[
            "antes-con-otra-clausula",
            "antes-misma-clausula",
            "despues-con-palabras",
            "despues-desnudo",
            "despues-misma-clausula",
            "dentro-de-la-peticion",
            "dos-pedazos",
            "minusculas",
        ],
    )
    def test_la_peticion_se_queda(self, entra, sale):
        assert _borrar(entra) == sale

    def test_sin_peticion_se_va_la_oracion_entera(self):
        assert _borrar("PRIMERO. EN VIRTUD DE ALGO, @, Y ALGO MÁS. ÚLTIMO.") == "PRIMERO. ÚLTIMO."

    def test_no_rompe_el_html(self):
        r = _borrar("<p>PRIMERO.</p><p>EN VIRTUD DE ALGO, @, SE SOLICITA EL LEVANTAMIENTO.</p>")
        assert r == "<p>PRIMERO.</p><p>SE SOLICITA EL LEVANTAMIENTO.</p>"


class TestLosParrafosSeQuedan:
    """El argumento se imprime con sus saltos de párrafo (white-space: pre-wrap).
    Cuando esta red borraba una oración, juntaba TODO el escrito en un solo
    párrafo; con el pedazo bien detectado, eso habría pasado mucho más seguido."""

    def test_borrar_una_oracion_no_junta_los_parrafos(self):
        r = _borrar(
            "PÁRRAFO UNO.\n\nEN VIRTUD DE ALGO, @, SIN MÁS. PÁRRAFO DOS.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert r == ("PÁRRAFO UNO.\n\nPÁRRAFO DOS.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")

    def test_borrar_un_parrafo_entero_no_deja_un_hueco_doble(self):
        r = _borrar(
            "PÁRRAFO UNO.\n\nEN VIRTUD DE ALGO, @, SIN MÁS.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert r == "PÁRRAFO UNO.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."


class TestLaComillaSinPareja:
    """La red de seguridad del final: empareja signos, como paréntesis.

    La primera versión (24-09) contaba « y » en todo el documento y quitaba
    todas si no cuadraban. Dos huecos, probados ese mismo día: una » suelta en
    otro bloque cuadraba la cuenta, y corría antes de redes que todavía borran
    texto. Ahora empareja dentro de cada bloque y corre al final de todo.
    """

    ORACION = (
        "SALUD, « EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA Y DE LA "
        "RESOLUCIÓN 2284/2023, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    def test_la_comilla_que_abre_y_no_cierra_se_quita(self):
        r = _quitar_comillas_sin_cerrar(self.ORACION)
        assert "«" not in r
        assert "SALUD, EN APLICACIÓN" in r, f"quedó el hueco del signo: {r!r}"
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in r

    def test_una_raya_suelta_en_otro_bloque_no_la_salva(self):
        """Con el conteo global esto daba 1 y 1, y no se tocaba nada."""
        texto = f"<p>{self.ORACION}</p><p>NOTA DEL PIE» FIN.</p>"
        r = _quitar_comillas_sin_cerrar(texto)
        assert "«" not in r and "»" not in r, r
        assert r.count("<p>") == r.count("</p>") == 2

    def test_la_cita_bien_cerrada_de_otro_bloque_se_conserva(self):
        buena = "<p>EL ART. 1 DISPONE: «LA SALUD ES UN DERECHO FUNDAMENTAL».</p>"
        r = _quitar_comillas_sin_cerrar(buena + f"<p>{self.ORACION}</p>")
        assert r.startswith(buena), r
        assert r.count("«") == r.count("»") == 1

    def test_la_raya_de_cierre_sin_apertura_se_quita(self):
        r = _quitar_comillas_sin_cerrar("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.» FIN.")
        assert r == "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA. FIN."

    def test_las_citas_anidadas_se_conservan(self):
        texto = "EL CONTRATO DICE: «EL PAGADOR RECONOCERÁ «LO FACTURADO» EN 30 DÍAS»."
        assert _quitar_comillas_sin_cerrar(texto) == texto

    def test_no_empareja_de_un_bloque_a_otro(self):
        r = _quitar_comillas_sin_cerrar("<p>«ABRE AQUÍ</p><p>Y CIERRA ALLÁ»</p>")
        assert r == "<p>ABRE AQUÍ</p><p>Y CIERRA ALLÁ</p>"

    def test_una_cita_balanceada_no_se_toca(self):
        texto = "EL CONTRATO ESTABLECE: «LO PACTADO ES LEY PARA LAS PARTES». FIN."
        assert _quitar_comillas_sin_cerrar(texto) == texto

    def test_texto_sin_comillas_no_se_toca(self):
        texto = "ESE HUS NO ACEPTA LA GLOSA POR LO EXPUESTO."
        assert _quitar_comillas_sin_cerrar(texto) == texto


class TestCorreAlFinalDeTodo:
    """Si corre antes que otra red que borra texto, esa red puede dejarle una
    comilla huérfana cuando ya nadie revisa. Se comprueba en el código: después
    de esta llamada, nada vuelve a modificar el dictamen antes de entregarlo."""

    def test_nada_toca_el_dictamen_despues(self):
        import re
        from pathlib import Path

        fuente = (
            Path(__file__).resolve().parents[2] / "app" / "services" / "glosa_service.py"
        ).read_text(encoding="utf-8")
        assert fuente.count("_quitar_comillas_sin_cerrar(dictamen)") == 1, (
            "la red se llama en un solo lugar: al final"
        )
        ini = fuente.index("_quitar_comillas_sin_cerrar(dictamen)")
        fin = fuente.index("resultado = GlosaResult(", ini)
        despues = [
            linea.strip()
            for linea in fuente[ini:fin].splitlines()
            if re.match(r"\s*dictamen\s*(\+?=)", linea)
        ]
        assert despues == ["dictamen = _dictamen_comillas_ok"], (
            f"algo modifica el dictamen después de la red de comillas: {despues}"
        )
