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
