"""«LA PRESENTE RESPUESTA ES DEFINITIVA»: una frase que sólo delata el escrito.

17-09-2026. Yesid reanalizó la factura **HUS0000555368** y el concepto 1 salió
con esto, y además marcado ✓ VALIDADO POR QUALITY GATE:

    «ADEMÁS, EL CONTRATO ESTABLECE QUE LA PRESENTE RESPUESTA ES DEFINITIVA Y
     NO ADMITE NUEVA OBJECIÓN.»

Dos cosas mal en una frase. **Ninguna respuesta de glosa es definitiva**: la
entidad siempre puede ratificar, y el artículo 57 de la Ley 1438 le da el
trámite para hacerlo. Y encima se lo atribuye a **un contrato que nadie
aportó**. En la 548636 salió la misma frase, entrecomillada.

Por qué se coló: la red de frases sin valor legal conocía «ESTA RESPUESTA ES
DEFINITIVA», pero no el sujeto «LA PRESENTE RESPUESTA», ni la forma «ES DE
CARÁCTER DEFINITIVO», ni «NO ADMITE NUEVA OBJECIÓN» —justo la palabra del
trámite de glosas—.

**Y no se arregla ensanchando los patrones viejos.** Se intentó: son patrones
de FRAGMENTO y, al ampliarlos, cortaban a mitad de palabra —«EL CONTRATO
ESTABLECE QU ESTAS DISPOSICIONES»—. Un escrito mutilado es peor que la frase,
porque la frase se ve al leer y el recorte no. Esta red borra la **frase
entera**, y sólo si es corta.
"""

from app.services.glosa_service import (
    _LARGO_MAXIMO_FRASE_ABSURDA,
    _neutralizar_frases_absurdas,
    _quitar_la_frase_de_la_respuesta_definitiva,
)

# Los dos renglones tal como salieron en pantalla.
F_555368 = (
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE SOPORTES. ADEMÁS, EL CONTRATO "
    "ESTABLECE QUE LA PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN. "
    "ESTAS DISPOSICIONES RESPALDAN LA VALIDEZ DE LOS DOCUMENTOS PRESENTADOS."
)
F_548636 = (
    "ESE HUS NO ACEPTA LA GLOSA. ADEMÁS, “EL CONTRATO CONTRATO, LA PRESENTE RESPUESTA ES "
    "DE CARÁCTER DEFINITIVO Y NO ADMITE NUEVA OBJECIÓN”. SE SOLICITA EL LEVANTAMIENTO."
)


# ── Se va, y se va entera ────────────────────────────────────────────


def test_la_frase_de_la_555368_no_llega_al_escrito():
    salida = _neutralizar_frases_absurdas(F_555368)
    assert "DEFINITIVA" not in salida
    assert "NO ADMITE NUEVA OBJECIÓN" not in salida
    assert "EL CONTRATO ESTABLECE" not in salida


def test_la_frase_de_la_548636_tampoco():
    salida = _neutralizar_frases_absurdas(F_548636)
    assert "DE CARÁCTER DEFINITIVO" not in salida
    assert "NO ADMITE NUEVA OBJECIÓN" not in salida


def test_no_queda_una_palabra_cortada_por_la_mitad():
    """El defecto del primer intento: «...ESTABLECE QU ESTAS DISPOSICIONES»."""
    for texto in (F_555368, F_548636):
        salida = _neutralizar_frases_absurdas(texto)
        for palabra in salida.replace("“", " ").replace("”", " ").split():
            limpia = palabra.strip(".,;:()«»\"'")
            assert limpia not in ("QU", "PRESENT", "DEFINITIV", "ADMIT"), (
                f"quedó una palabra cortada: {palabra!r} en {salida!r}"
            )


def test_lo_que_estaba_alrededor_se_conserva_intacto():
    salida = _neutralizar_frases_absurdas(F_555368)
    assert "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE SOPORTES." in salida
    assert "ESTAS DISPOSICIONES RESPALDAN LA VALIDEZ DE LOS DOCUMENTOS PRESENTADOS." in salida
    assert "  " not in salida  # sin dobles espacios del recorte


def test_las_formas_que_ya_se_cazaban_siguen_cayendo():
    for frase in (
        "ESTA RESPUESTA ES DEFINITIVA Y NO ADMITE RECURSO.",
        "EL PRESENTE DICTAMEN ES INAPELABLE.",
        "LA PRESENTE COMUNICACIÓN ES FINAL.",
        "EL PRESENTE ESCRITO SERÁ DEFINITIVO.",
    ):
        texto = "ESE HUS NO ACEPTA. " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        salida = _neutralizar_frases_absurdas(texto)
        assert "SE SOLICITA EL LEVANTAMIENTO." in salida
        assert "DEFINITIV" not in salida.upper()
        assert "INAPELABLE" not in salida.upper()


# ── Dónde NO toca ────────────────────────────────────────────────────


def test_un_escrito_normal_no_se_toca():
    normal = (
        "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE TARIFAS. LA HISTORIA CLÍNICA "
        "OBRA EN EL EXPEDIENTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO."
    )
    assert _quitar_la_frase_de_la_respuesta_definitiva(normal) == normal
    assert _neutralizar_frases_absurdas(normal) == normal


def test_no_se_lleva_una_frase_larga_con_argumento_adentro():
    """El freno: una frase larga lleva argumento, y mutilarla es peor."""
    larga = (
        "LA ENTIDAD SOSTIENE QUE SU DECISIÓN NO ADMITE NUEVA OBJECIÓN, AFIRMACIÓN QUE "
        "DESCONOCE EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EL CUAL REGULA EXPRESAMENTE EL "
        "TRÁMITE DE RESPUESTA A GLOSAS Y LA POSIBILIDAD DE CONCILIACIÓN ENTRE LAS PARTES, "
        "DE MANERA QUE LA VÍA CONTINÚA ABIERTA Y ASÍ SE LE HACE SABER A LA PAGADORA EN "
        "ESTE ESCRITO PARA TODOS LOS EFECTOS LEGALES A QUE HAYA LUGAR EN EL PROCESO."
    )
    assert len(larga) > _LARGO_MAXIMO_FRASE_ABSURDA
    assert _quitar_la_frase_de_la_respuesta_definitiva(larga) == larga


class TestNoSeLlevaLoQueVienePegado:
    """24-09-2026. La red cortaba frases sólo en «punto y espacio». Lo que venía
    pegado a un punto —una comilla de cierre, una etiqueta del documento— quedaba
    en la misma «frase» que la declaración definitiva, y se iba con ella."""

    def test_no_se_lleva_la_peticion_que_termina_en_comilla(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. «SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA "
            "AU0602.» NO ADMITE REBATIMIENTO ALGUNO."
        )
        for funcion in (_quitar_la_frase_de_la_respuesta_definitiva, _neutralizar_frases_absurdas):
            salida = funcion(texto)
            assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602." in salida, (
                f"{funcion.__name__} se llevó la petición: {salida!r}"
            )
            assert "REBATIMIENTO" not in salida

    def test_no_se_lleva_la_peticion_del_parrafo_anterior(self):
        texto = (
            "<p>ESE HUS NO ACEPTA LA GLOSA AU0602 POR VALOR DE $85.000. LOS DISPOSITIVOS "
            "ESTÁN DOCUMENTADOS EN LA HISTORIA CLÍNICA.</p>"
            "<p>EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602.</p>"
            "<p>LA PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN.</p>"
        )
        salida = _quitar_la_frase_de_la_respuesta_definitiva(texto)
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602." in salida
        assert "LOS DISPOSITIVOS ESTÁN DOCUMENTADOS EN LA HISTORIA CLÍNICA." in salida
        assert "DEFINITIVA" not in salida

    def test_no_deja_un_parrafo_abierto(self):
        for texto in (
            "<p>ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA "
            "AU0602. ESTA RESPUESTA ES DEFINITIVA.</p>",
            "<p>SE SOLICITA EL LEVANTAMIENTO.</p><p>LA PRESENTE RESPUESTA ES DEFINITIVA.</p>",
        ):
            salida = _quitar_la_frase_de_la_respuesta_definitiva(texto)
            assert "DEFINITIVA" not in salida
            assert salida.count("<p>") == salida.count("</p>"), f"HTML roto: {salida!r}"


def test_sin_la_frase_no_hace_nada():
    assert _quitar_la_frase_de_la_respuesta_definitiva("") == ""
    assert _quitar_la_frase_de_la_respuesta_definitiva("SE SOLICITA EL PAGO.") == (
        "SE SOLICITA EL PAGO."
    )


class TestLaPeticionNuncaSeVa:
    """24-09-2026, lo cazó la revisión adversarial: con el corte antes de
    etiqueta, la ÚLTIMA oración del argumento quedó sola (antes iba pegada al
    resto del documento y el tope de 300 la protegía por accidente). Si esa
    oración trae la petición Y la frase definitiva, se borraba la petición.

    Se prueba con la plantilla REAL del dictamen, no con HTML armado a mano:
    así es como el argumento llega a esta red en producción."""

    BASE = (
        "ESE HUS NO ACEPTA LA GLOSA AU0602 POR VALOR DE $85.000. LOS DISPOSITIVOS MÉDICOS "
        "FACTURADOS ESTÁN DOCUMENTADOS EN LA HISTORIA CLÍNICA Y EN LA ORDEN MÉDICA, CONFORME "
        "AL ARTÍCULO 57 DE LA LEY 1438 DE 2011 Y A LA RESOLUCIÓN 2284 DE 2023, QUE EXIGEN A "
        "LA ENTIDAD MOTIVAR LA GLOSA CON SOPORTE.\n\n"
    )

    @staticmethod
    def _dictamen(argumento: str) -> str:
        from app.services.glosa_service import GlosaService

        servicio = GlosaService.__new__(GlosaService)
        return servicio._generar_dictamen_html(
            codigo="AU0602",
            valor="$85.000",
            cod_res="RE9602",
            desc_res="GLOSA NO ACEPTADA",
            argumento=argumento,
            eps="COOSALUD",
            tipo="AUTORIZACION",
        )

    def test_en_la_misma_oracion_se_queda_la_peticion(self):
        cola = (
            "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602, "
            "PRECISANDO QUE LA PRESENTE RESPUESTA NO ADMITE NUEVA OBJECIÓN."
        )
        salida = _neutralizar_frases_absurdas(self._dictamen(self.BASE + cola))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602" in salida

    def test_la_del_caso_real_tambien(self):
        """La redacción de la 555368, pegada al final de la petición."""
        cola = (
            "POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA AU0602, TODA "
            "VEZ QUE LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        salida = _neutralizar_frases_absurdas(self._dictamen(self.BASE + cola))
        assert "SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA AU0602" in salida

    def test_sin_espacio_despues_del_punto(self):
        cola = (
            "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602."
            "LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        salida = _neutralizar_frases_absurdas(self._dictamen(self.BASE + cola))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602" in salida

    def test_con_salto_de_renglon_y_sin_punto(self):
        cola = (
            "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602\n"
            "LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        salida = _neutralizar_frases_absurdas(self._dictamen(self.BASE + cola))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602" in salida

    def test_si_van_en_oraciones_separadas_la_frase_si_se_va(self):
        """El control: la red sigue haciendo su trabajo cuando se puede."""
        cola = (
            "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602. "
            "LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        salida = _neutralizar_frases_absurdas(self._dictamen(self.BASE + cola))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602." in salida
        assert "ES DEFINITIVA" not in salida


def _argumento(dictamen: str) -> str:
    """El texto del argumento, tal como queda dentro de la plantilla."""
    i = dictamen.index("ESE HUS NO ACEPTA")
    return dictamen[i : dictamen.index("</div>", i)]


def _palabras_cortadas(texto: str) -> list[str]:
    cortadas = ("QU", "SOLICIT", "LEVAN", "AU060", "PRESENT", "DEFINITIV", "ADMIT", "OR")
    palabras = (p.strip(".,;:()«»\"'") for p in texto.split())
    return [p for p in palabras if p in cortadas]


class TestLasAbreviaturasNoPartenLaOracion:
    """Segunda revisión adversarial, 24-09. El punto de «ART. 168», «NO. 555368»
    y «E.S.E. HOSPITAL» parecía fin de frase: la cola quedaba sola con la frase
    definitiva, la red la borraba y la petición terminaba en «…CONFORME AL ART.».
    Las tres trampas son las que ya documenta `_RE_FIN_ORACION` del postprocesador.
    """

    def _salida(self, cola: str) -> str:
        dictamen = TestLaPeticionNuncaSeVa._dictamen(TestLaPeticionNuncaSeVa.BASE + cola)
        return _argumento(_neutralizar_frases_absurdas(dictamen))

    def test_el_articulo_no_se_separa_de_su_numero(self):
        salida = self._salida(
            "EN CONSECUENCIA, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602, POR TRATARSE "
            "DE UNA URGENCIA VITAL CONFORME AL ART. 168 DE LA LEY 100 DE 1993, TODA VEZ QUE "
            "LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        assert "CONFORME AL ART. 168 DE LA LEY 100 DE 1993" in salida

    def test_la_factura_no_pierde_su_numero(self):
        salida = self._salida(
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA SOBRE LA FACTURA NO. 555368, TODA VEZ "
            "QUE LA PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN."
        )
        assert "SOBRE LA FACTURA NO. 555368" in salida

    def test_la_sigla_del_hospital_no_es_fin_de_frase(self):
        salida = self._salida(
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO A LA E.S.E. HOSPITAL "
            "UNIVERSITARIO DE SANTANDER, TODA VEZ QUE LA PRESENTE RESPUESTA ES DEFINITIVA."
        )
        assert "A LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER" in salida

    def test_un_fin_de_frase_de_verdad_sigue_cortando(self):
        """El control: la frase definitiva que va sola, después de una sigla o
        un número bien cerrados, se sigue yendo."""
        texto = (
            "LA GLOSA LA RECIBIÓ LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER. LA PRESENTE "
            "RESPUESTA ES DEFINITIVA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA DE $85.000."
        )
        salida = _neutralizar_frases_absurdas(texto)
        assert "ES DEFINITIVA" not in salida
        assert "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER." in salida
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA DE $85.000." in salida


class TestElFrenoSoloSiHaceFalta:
    """Segunda revisión, 24-09. El freno se ponía con la sola palabra
    LEVANTAMIENTO o SE SOLICITA, aunque la petición fuera a salvo en otra
    oración. Y se colaba casi al pie de la letra la frase de la 555368."""

    PETICION = (
        "\n\nEN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA "
        "GLOSA AU0602 Y EL RECONOCIMIENTO INTEGRAL DEL VALOR FACTURADO."
    )

    def _salida(self, argumento: str) -> str:
        dictamen = TestLaPeticionNuncaSeVa._dictamen(TestLaPeticionNuncaSeVa.BASE + argumento)
        return _argumento(_neutralizar_frases_absurdas(dictamen))

    def test_la_555368_con_levantamiento_se_va_si_la_peticion_va_aparte(self):
        salida = self._salida(
            "ADEMÁS, EL CONTRATO ESTABLECE QUE LA PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE "
            "NUEVA OBJECIÓN, LO QUE HACE PROCEDENTE EL LEVANTAMIENTO DE LA GLOSA. ESTAS "
            "DISPOSICIONES RESPALDAN LA VALIDEZ DE LOS DOCUMENTOS." + self.PETICION
        )
        assert "ES DEFINITIVA" not in salida
        assert "EL CONTRATO ESTABLECE" not in salida
        assert "ESTAS DISPOSICIONES RESPALDAN LA VALIDEZ DE LOS DOCUMENTOS." in salida
        assert self.PETICION.strip() in salida

    def test_se_solicita_sin_levantamiento_no_es_la_peticion(self):
        salida = self._salida(
            "ADEMÁS, SE SOLICITA A LA ENTIDAD TENER EN CUENTA QUE LA PRESENTE RESPUESTA ES "
            "DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN." + self.PETICION
        )
        assert "ES DEFINITIVA" not in salida
        assert self.PETICION.strip() in salida

    def test_una_mencion_del_levantamiento_no_cuenta_como_peticion(self):
        """Al revés: la petición real trae la frase definitiva y OTRA oración
        nombra el levantamiento sin pedirlo. La petición no se puede ir."""
        salida = self._salida(
            "EL LEVANTAMIENTO DE LA GLOSA ES PROCEDENTE POR LO EXPUESTO.\n\nPOR LO ANTERIOR, "
            "SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA AU0602, TODA VEZ QUE LA PRESENTE "
            "RESPUESTA ES DEFINITIVA."
        )
        assert "SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA AU0602" in salida


class TestLaPeticionNoLaRecortaNingunaRed:
    """Segunda revisión, 24-09 (el defecto venía de junio). El freno dejaba la
    oración, pero los patrones de fragmento, que se comen «hasta 40 letras antes
    de NO ADMITE REBATIMIENTO», la cortaban enseguida: «…SE SOLICIT»,
    «…DE LA GLOSA AU060», «…AU0602 YA QU». La petición no la toca ninguna red."""

    COLAS = (
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA, LA CUAL NO ADMITE REBATIMIENTO.",
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO; NO SE ADMITE NINGUNA "
        "CONTROVERSIA.",
        "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602, PRECISANDO "
        "QUE LA PRESENTE RESPUESTA NO ADMITE REBATIMIENTO.",
        "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602 Y EL PAGO "
        "ÍNTEGRO DE LO FACTURADO, TODA VEZ QUE ESTA RESPUESTA ES DEFINITIVA Y NO ADMITE "
        "REBATIMIENTO ALGUNO.",
        "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602 YA QUE LA "
        "PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE REBATIMIENTO ALGUNO.",
    )

    def test_la_peticion_llega_entera_y_cerrada(self):
        for cola in self.COLAS:
            dictamen = TestLaPeticionNuncaSeVa._dictamen(TestLaPeticionNuncaSeVa.BASE + cola)
            salida = _argumento(_neutralizar_frases_absurdas(dictamen))
            peticion = "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" + (
                " AU0602" if "AU0602" in cola else ""
            )
            assert peticion in salida, f"se perdió la petición: {salida[-160:]!r}"
            assert not _palabras_cortadas(salida), f"palabra cortada: {salida[-160:]!r}"
            assert "REBATIMIENTO" not in salida and "CONTROVERSIA" not in salida
            assert salida.rstrip().endswith("."), f"la oración quedó abierta: {salida[-80:]!r}"


class TestNingunaRedParteUnaPalabra:
    def test_la_ventana_del_patron_no_corta_a_mitad_de_palabra(self):
        """Una frase larga (el freno de 300 no la deja borrar entera) donde la
        ventana de «hasta 40 letras antes» caía a mitad de «2023» y de «POR»:
        antes salía «…DE LA RESOLUCIÓN 2284 DE 2 OR LA ENTIDAD…»."""
        larga = (
            "LA ENTIDAD RECIBIÓ OPORTUNAMENTE LA HISTORIA CLÍNICA, LA ORDEN MÉDICA, EL "
            "REGISTRO DE ADMINISTRACIÓN DE MEDICAMENTOS Y LA NOTA DE ENFERMERÍA, DOCUMENTOS "
            "QUE ACREDITAN LA PRESTACIÓN EFECTIVA DEL SERVICIO CONFORME AL ARTÍCULO 57 DE LA "
            "LEY 1438 DE 2011 Y A LA RESOLUCIÓN 2284 DE 2023, Y POR ESO LA POSICIÓN DEL "
            "HOSPITAL NO ADMITE REBATIMIENTO ALGUNO FRENTE A LA OBJECIÓN FORMULADA POR LA "
            "ENTIDAD RESPONSABLE DEL PAGO."
        )
        assert len(larga) > _LARGO_MAXIMO_FRASE_ABSURDA
        salida = _neutralizar_frases_absurdas(larga)
        assert "REBATIMIENTO" not in salida
        assert "RESOLUCIÓN 2284 DE 2023" in salida
        assert not _palabras_cortadas(salida), salida


class TestLosParrafosSeQuedan:
    """El argumento se imprime con sus saltos de párrafo (white-space: pre-wrap).
    Cuando una de estas redes actuaba, juntaba TODO el argumento en un solo
    párrafo (estaba en «Señalado de paso» de la bitácora del 24-09)."""

    def test_la_frase_definitiva_se_va_y_los_parrafos_quedan(self):
        dictamen = TestLaPeticionNuncaSeVa._dictamen(
            TestLaPeticionNuncaSeVa.BASE + "ARGUMENTO DOS. LA PRESENTE RESPUESTA ES DEFINITIVA."
            "\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602."
        )
        salida = _argumento(_neutralizar_frases_absurdas(dictamen))
        assert "ES DEFINITIVA" not in salida
        assert "CON SOPORTE.\n\nARGUMENTO DOS.\n\nSE SOLICITA EL LEVANTAMIENTO" in salida

    def test_quitar_la_primera_oracion_de_un_parrafo_no_se_lleva_el_salto(self):
        texto = (
            "PRIMER PÁRRAFO.\n\nLA PRESENTE RESPUESTA ES DEFINITIVA. SEGUNDO PÁRRAFO.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _neutralizar_frases_absurdas(texto) == (
            "PRIMER PÁRRAFO.\n\nSEGUNDO PÁRRAFO.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_una_amenaza_quitada_no_junta_los_parrafos(self):
        texto = (
            "PRIMER PÁRRAFO. SE TOMARÁN LAS ACCIONES LEGALES CORRESPONDIENTES.\n\n"
            "SEGUNDO PÁRRAFO.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _neutralizar_frases_absurdas(texto)
        assert "ACCIONES LEGALES" not in salida
        assert salida.count("\n\n") == 2, repr(salida)
