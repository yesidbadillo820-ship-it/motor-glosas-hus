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

    def test_el_concepto_2_no_se_lleva_la_peticion(self):
        """24-09-2026: esta prueba decía «ya no pega la causal a media oración»,
        y lo lograba borrando la oración entera… que era la de la petición. El
        escrito se quedaba sin «SE SOLICITA EL LEVANTAMIENTO» y la prueba no lo
        miraba. Ahora esa oración se queda —el pedazo, visible, se revisa a
        mano— y el borrado sigue para las oraciones que no piden nada (ver
        TestLaOracionDeLaPeticionNoSeBorra)."""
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
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in r, r
        assert "EL SERVICIO ESTÁ DOCUMENTADO EN LOS SOPORTES." in r
        assert "«" not in r and "»" not in r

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


# ── El caso real, tal como salió en el lote del 24-09 (GL-4634) ────────────
#
# El texto que devolvió la IA (el mismo del GL-4632: la respuesta guardada) y la
# glosa tal como la carga la pantalla del lote. Con esto, la red produce el
# GL-4634 LETRA POR LETRA —se comprobó el 24-09—:
#
#   «…EN VIRTUD DE LA DEFINICIÓN TAXATIVA, EN LOS TÉRMINOS DE DISPOSITIVOS
#    MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS, Y DE ACUERDO CON…»
#
# El crudo es una reconstrucción (el original vive en la memoria de la IA del
# PC); que la red lo convierta exactamente en lo que salió en pantalla es lo que
# lo respalda.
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
    comilla, pero con «EN VIRTUD DE LA DEFINICIÓN TAXATIVA, EN LOS TÉRMINOS DE
    DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS». Así escrito,
    parece que el hospital dice lo mismo que alega la entidad.

    LO QUE SE COMPROBÓ: esa «cita» es, letra por letra, la «definición
    taxativa» que el propio motor le entrega a la IA en el prompt. El catálogo
    (`catalogo_glosas`) guarda un RESUMEN de cada causal, no el texto oficial
    del Manual, y el prompt se lo da entre comillas como si fuera literal. El
    verificador, con razón, no lo reconoce como texto literal, y esta red le
    quita las comillas y le antepone «EN LOS TÉRMINOS DE».

    LO QUE SE INTENTÓ Y SE DESCARTÓ el mismo día: reconocerla como «pedazo
    resumido de la causal» y borrarla. La revisión adversarial mostró que así
    también se borran refutaciones legítimas que citan la misma definición o la
    misma norma que la glosa (TestNoSeBorranLasRefutaciones). Por la forma no se
    distingue una de otra. El arreglo va en el dato —qué se le entrega a la IA
    como definición—, no en esta red: ver la bitácora.

    Lo que esta red sí garantiza con este texto: la petición y su fundamento
    llegan enteros y no queda ninguna comilla suelta.
    """

    def _salida(self) -> str:
        return _descomillar_citas_falsas(
            _CRUDO_GL4634, _issue(_CITA_GL4634), texto_glosa=_GLOSA_DEL_LOTE
        )

    def test_la_cita_es_la_definicion_que_el_motor_le_da_a_la_ia(self):
        """Si alguien corrige el catálogo con el texto oficial, esta prueba cae:
        es la señal para volver a mirar el GL-4634."""
        from app.services.catalogo_glosas import obtener_concepto

        assert obtener_concepto("AU0602").upper().rstrip(".") == _CITA_GL4634

    def test_la_peticion_y_su_fundamento_se_quedan(self):
        r = self._salida()
        assert r.endswith(
            "EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA Y DE LA RESOLUCIÓN 2284/2023, "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        ), r[-300:]
        assert "«" not in r and "»" not in r

    def test_lo_de_antes_no_se_toca(self):
        r = self._salida()
        assert r.startswith(
            "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO "
            "AUTORIZADOS, APLICADA POR DISPENSARIO MEDICO A LA FACTURA HUS0000538275"
        )
        assert "Y ESTÁN DOCUMENTADOS EN LOS SOPORTES ADJUNTOS." in r


class TestLaIANoRecibeElResumenComoCita:
    """24-09-2026, la causa del GL-4634 (Yesid escogió «avisarle a la IA»). El
    prompt le daba a la IA el resumen del catálogo ENTRE COMILLAS, como
    «DEFINICIÓN TAXATIVA DEL CÓDIGO … (Manual Único Res. 2284/2023)». La IA lo
    citaba y la red lo convertía en una afirmación del hospital. Ahora va sin
    comillas, dicho como lo que es, con la orden de no citarlo."""

    @staticmethod
    def _prompt() -> str:
        from app.services.glosa_ia_prompts import build_user_prompt

        return build_user_prompt(
            _GLOSA_DEL_LOTE, "", "AU0602", "DISPENSARIO MEDICO", valor_objetado="$85.000"
        )

    def test_el_resumen_no_va_entre_comillas(self):
        from app.services.catalogo_glosas import obtener_concepto

        resumen = obtener_concepto("AU0602")
        prompt = self._prompt()
        assert resumen in prompt, "la IA sigue necesitando saber de qué trata la causal"
        assert f"«{resumen}»" not in prompt

    def test_dice_que_es_un_resumen_y_que_no_se_cita(self):
        prompt = self._prompt()
        assert "DEFINICIÓN TAXATIVA DEL CÓDIGO" not in prompt
        assert "CONCEPTO OFICIAL DEL CÓDIGO" not in prompt
        assert "NO es el texto literal del Manual" in prompt
        assert "NO cites este resumen entre comillas" in prompt


class TestNoSeBorranLasRefutaciones:
    """La lección de la revisión adversarial del 24-09 (tarde): la entidad y el
    hospital citan las mismas fuentes —la definición de la causal, el art. 57—.
    Que la cita del hospital aparezca, resumida, dentro de la glosa NO la vuelve
    un pedazo de la glosa. Estas refutaciones tienen que llegar enteras."""

    def test_la_que_cita_la_definicion_de_la_causal(self):
        glosa = (
            "SO0601 - Existe ausencia total, parcial o inconsistencia en los soportes de "
            "cobro que evidencian los dispositivos médicos empleados en procedimientos "
            "quirúrgicos ó intervencionistas que sean motivo de cobro adicional - FMO01718 - "
            "PUNTA DE RADIOFRECUENCIA - Valor objetado: $ 333.700 - SE GLOSA EL 25 PORCIENTO "
            "DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA"
        )
        cita = (
            "AUSENCIA/INCONSISTENCIA EN SOPORTES DE DISPOSITIVOS MÉDICOS EN PROCEDIMIENTOS "
            "QUIRÚRGICOS/INTERVENCIONISTAS"
        )
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA SO0601. EL MANUAL ÚNICO DE LA RESOLUCIÓN 2284 DE 2023 "
            f"DEFINE LA CAUSAL SO0601 COMO «{cita}», SUPUESTO QUE NO CONCURRE: LA PUNTA DE "
            "RADIOFRECUENCIA ESTÁ SOPORTADA CON LA FACTURA DE COMPRA FE-88213 DEL PROVEEDOR. "
            "POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita), texto_glosa=glosa)
        assert "FACTURA DE COMPRA FE-88213" in r, r

    def test_la_que_cita_el_articulo_57(self):
        glosa = (
            "RATIFICACIÓN GLOSA FA0201. SE RATIFICA LA GLOSA POR CUANTO LA IPS DIO RESPUESTA "
            "DE FORMA EXTEMPORÁNEA. DE ACUERDO CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EL "
            "PRESTADOR DE SERVICIOS DE SALUD DEBERÁ DAR RESPUESTA A LAS GLOSAS PRESENTADAS POR "
            "LAS ENTIDADES RESPONSABLES DEL PAGO DE SERVICIOS DE SALUD, DENTRO DE LOS QUINCE "
            "(15) DÍAS HÁBILES SIGUIENTES A SU RECEPCIÓN."
        )
        cita = (
            "EL PRESTADOR DEBERÁ DAR RESPUESTA A LAS GLOSAS DENTRO DE LOS QUINCE (15) DÍAS "
            "HÁBILES SIGUIENTES A SU RECEPCIÓN"
        )
        texto = (
            f"EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 ESTABLECE QUE «{cita}», Y LA GLOSA FUE "
            "RECIBIDA POR EL HOSPITAL EL 11/08/2026 SEGÚN EL SELLO DE RADICACIÓN, DE MODO QUE "
            "LA RESPUESTA DEL 28/08/2026 SE PRESENTÓ DENTRO DEL TÉRMINO LEGAL."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita), texto_glosa=glosa)
        assert "DENTRO DEL TÉRMINO LEGAL" in r, r
        assert "SELLO DE RADICACIÓN" in r


_CAUSAL_SEGUIDA = (
    "dispositivos médicos que vienen relacionados o justificados en los soportes de la "
    "factura no corresponden a los autorizados"
)
_GLOSA_CONCEPTO_2 = (
    "AU0602 Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura no corresponden a los autorizados, sin la debida justificación"
)


class TestLaOracionDeLaPeticionNoSeBorra:
    """24-09-2026. La oración con un relleno o un pedazo de la causal se borra
    entera… salvo que sea la de la petición: un escrito sin «SE SOLICITA EL
    LEVANTAMIENTO» no le pide nada a la entidad. Esa oración se queda —la cita
    como paráfrasis— y se anota para revisarla a mano.

    Las formas de petición salen de los papeles reales del juego dorado y de la
    revisión adversarial: con la primera salida que se probó —quitar solo la
    cláusula del pedazo— varias salían cortadas («SE SOLICITA RESPETUOSAMENTE EL
    LEVANTAMIENTO.», «SOLICITAMOS.»)."""

    @pytest.mark.parametrize(
        "peticion",
        [
            "EN CONSECUENCIA, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO INMEDIATO DE LA "
            "GLOSA Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO PUES NO ES CIERTO QUE",
            "SOLICITAMOS QUE SE LEVANTE LA GLOSA EN SU TOTALIDAD PORQUE NO ES CIERTO QUE",
            "ESTE HOSPITAL SOLICITA EL LEVANTAMIENTO DE LA GLOSA, TODA VEZ QUE NO ES CIERTO QUE",
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602 Y EL PAGO ÍNTEGRO, CONFORME A",
        ],
        ids=["respetuosamente-inmediato", "solicitamos", "este-hospital", "con-el-pago"],
    )
    def test_la_peticion_sale_completa(self, peticion):
        texto = f"EL SERVICIO ESTÁ DOCUMENTADO. {peticion} «{_CAUSAL_SEGUIDA}»."
        r = _descomillar_citas_falsas(texto, _issue(_CAUSAL_SEGUIDA), texto_glosa=_GLOSA_CONCEPTO_2)
        assert peticion in r, r
        assert "EL SERVICIO ESTÁ DOCUMENTADO." in r

    def test_tambien_con_un_relleno(self):
        cita = "CLÁUSULA X DEL CONTRATO SUSCRITO ENTRE LAS PARTES"
        texto = f"PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA CONFORME A LA «{cita}»."
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA CONFORME A LA" in r, r

    def test_se_anota_para_revisarla_a_mano(self, caplog):
        texto = f"PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA POR «{_CAUSAL_SEGUIDA}»."
        with caplog.at_level("WARNING"):
            _descomillar_citas_falsas(texto, _issue(_CAUSAL_SEGUIDA), texto_glosa=_GLOSA_CONCEPTO_2)
        assert "Revísela a mano" in caplog.text

    def test_sin_peticion_la_oracion_se_sigue_borrando(self):
        """Lo que la red del 22-09 quería, donde no cuesta la petición."""
        texto = (
            "EL SERVICIO ESTÁ DOCUMENTADO EN LOS SOPORTES. EN VIRTUD DE LA DEFINICIÓN "
            f"TAXATIVA, «{_CAUSAL_SEGUIDA}», NADA MÁS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(_CAUSAL_SEGUIDA), texto_glosa=_GLOSA_CONCEPTO_2)
        assert "DEFINICIÓN TAXATIVA" not in r
        assert r == (
            "EL SERVICIO ESTÁ DOCUMENTADO EN LOS SOPORTES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )


class TestLaPeticionYaEstaASalvo:
    """Revisión adversarial corta del 24-09 (tarde): el primer freno salvaba la
    oración por la sola palabra LEVANTAMIENTO, aunque la petición ya estuviera
    entera en otra oración, y volvía a meter el relleno del concepto 1 de la
    538275. La regla ahora es la de la frase «definitiva»: la oración con relleno
    solo se queda si es la única que trae la petición en su bloque."""

    CITA = "CLÁUSULA X. LA ENTIDAD NO PODRÁ REABRIR LA PRESENTE GLOSA UNA VEZ EMITIDA LA RESPUESTA"

    def test_el_relleno_se_va_si_la_peticion_va_en_otra_oracion(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA AU0601.\n\nEL SERVICIO ESTÁ DOCUMENTADO EN LOS "
            f"SOPORTES ADJUNTOS. SE AÑADE LA CLÁUSULA PREVENTIVA: «{self.CITA}», LO QUE HACE "
            "PROCEDENTE EL LEVANTAMIENTO.\n\nEN ESE ORDEN DE IDEAS, SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA AU0601."
        )
        r = _descomillar_citas_falsas(texto, _issue(self.CITA))
        assert "CLÁUSULA X" not in r and "CLÁUSULA PREVENTIVA" not in r, r
        assert r.endswith("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0601.")

    def test_tampoco_sirve_un_se_solicita_que_no_pide_el_levantamiento(self):
        cita = "CLÁUSULA X DEL CONTRATO SUSCRITO ENTRE LAS PARTES"
        texto = (
            f"LA IPS PRESTÓ EL SERVICIO. SE SOLICITA A LA ENTIDAD TENER EN CUENTA «{cita}».\n\n"
            "POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert "CLÁUSULA X" not in r, r
        assert "POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in r

    def test_dos_oraciones_con_su_peticion_no_se_borran_una_a_la_otra(self):
        """La trampa de la versión ingenua: cada una «ve» la petición de la otra
        y se borran las dos."""
        texto = (
            f"PRIMERO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0601 POR «{_CAUSAL_SEGUIDA}». "
            f"SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602 POR «{_CAUSAL_SEGUIDA}»."
        )
        r = _descomillar_citas_falsas(texto, _issue(_CAUSAL_SEGUIDA), texto_glosa=_GLOSA_CONCEPTO_2)
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0601" in r, r
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602" in r, r

    def test_el_punto_de_otra_cita_no_parte_la_oracion(self):
        """Dos rellenos en la oración de la petición, uno con un punto adentro:
        la oración se decide entera y la petición no se corta."""
        otra = "CLÁUSULA N DEL CONTRATO SUSCRITO ENTRE LAS PARTES"
        texto = (
            f"PRIMERO. CONFORME A «{otra}» Y A «{self.CITA}», SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(otra) + _issue(self.CITA))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in r, r
        assert r.startswith("PRIMERO. CONFORME A"), r


def _dictamen_real(argumento: str) -> str:
    """La plantilla REAL del dictamen: así llega el argumento a esta red."""
    from app.services.glosa_service import GlosaService

    servicio = GlosaService.__new__(GlosaService)
    return servicio._generar_dictamen_html(
        codigo="AU0601",
        valor="$804.000",
        cod_res="RE9901",
        desc_res="GLOSA NO ACEPTADA",
        argumento=argumento,
        eps="DISPENSARIO MEDICO",
        tipo="AUTORIZACION",
    )


class TestElBordeDelRecuadro:
    """El recuadro del argumento se imprime con pre-wrap: un salto de más al
    principio o al final se ve como renglones en blanco (revisión corta del
    24-09). Se prueba sobre la plantilla real, no sobre texto suelto."""

    CITA = "CLÁUSULA X DEL CONTRATO SUSCRITO ENTRE LAS PARTES"

    def _argumento(self, argumento: str) -> str:
        html = _dictamen_real(argumento)
        r = _descomillar_citas_falsas(html, _issue(self.CITA))
        i = r.index("white-space:pre-wrap;")
        return r[r.index(">", i) + 1 : r.index("</div>", i)]

    def test_si_se_va_el_primer_parrafo(self):
        arg = self._argumento(
            f"EN VIRTUD DE «{self.CITA}» LA IPS FACTURÓ.\n\nEL SERVICIO ESTÁ DOCUMENTADO.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert (
            arg == "EL SERVICIO ESTÁ DOCUMENTADO.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        ), repr(arg)

    def test_si_se_va_el_ultimo_parrafo(self):
        arg = self._argumento(
            "ESE HUS NO ACEPTA LA GLOSA.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.\n\n"
            f"NOTA: CONFORME A «{self.CITA}» EL PAGO ES PROCEDENTE."
        )
        assert arg == "ESE HUS NO ACEPTA LA GLOSA.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.", (
            repr(arg)
        )


class TestLaComillaSueltaNoSeLlevaLasDemas:
    """Cuando quedaba una « suelta, esta red quitaba TODAS las comillas del
    escrito y juntaba los párrafos (venía del 22-09). Ahora empareja bloque por
    bloque, como la red del final."""

    def test_la_cita_buena_de_otro_parrafo_conserva_sus_comillas(self):
        falsa = "CLÁUSULA N DEL CONTRATO QUE REGULA LA MATERIA ENTRE LAS PARTES"
        texto = (
            "<p>EL CÓDIGO CIVIL DISPONE: «LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE».</p>"
            f"<p>LA NORMA DICE «{falsa}» Y ADEMÁS « SE SOLICITA EL LEVANTAMIENTO.</p>"
        )
        r = _descomillar_citas_falsas(texto, _issue(falsa))
        assert "«LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE»" in r, r
        assert r.count("«") == r.count("»")

    def test_no_junta_los_parrafos(self):
        falsa = "LAS PARTES ACUERDAN QUE EL PAGO SE HARÁ EN TREINTA DÍAS HÁBILES"
        texto = (
            f"PRIMER PÁRRAFO.\n\nLA NORMA DICE «{falsa}» Y ADEMÁS « OTRA COSA.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(falsa))
        assert r.count("\n\n") == 2, repr(r)


def _borrar(oracion: str) -> str:
    return _borrar_las_oraciones_marcadas(oracion.replace("@", _MARCA_DE_ORACION_MUERTA))


class TestLosParrafosSeQuedan:
    """El argumento se imprime con sus saltos de párrafo (white-space: pre-wrap).
    Cuando esta red borraba una oración, juntaba TODO el escrito en un solo
    párrafo."""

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

    def test_de_punta_a_punta_con_un_relleno(self):
        cita = "CLÁUSULA X. LA ENTIDAD NO PODRÁ REABRIR LA PRESENTE GLOSA"
        texto = (
            "PRIMER PÁRRAFO DEL ARGUMENTO.\n\nSE AÑADE LA CLÁUSULA PREVENTIVA: "
            f"«{cita}». SEGUNDO PÁRRAFO.\n\nSE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _descomillar_citas_falsas(texto, _issue(cita))
        assert r == (
            "PRIMER PÁRRAFO DEL ARGUMENTO.\n\nSEGUNDO PÁRRAFO.\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        ), repr(r)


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
        # 10-12-2026 (Fase 2 de la auditoría): `analizar` ya no es una sola función, y el
        # resultado se arma en otra etapa. Se lee el análisis completo, con cada etapa en el
        # sitio donde se la llama (`tests/el_analisis.py`). No cuenta pasar el escrito de una
        # etapa a otra: ni `dictamen=dictamen` al llamarla ni `dictamen = _etapa6.dictamen` al
        # recibirlo. Eso no lo modifica. Tampoco de un tramo a su etapa (Fase 2b, 10-12-2026):
        # `dictamen = _las_redes_7["dictamen"]`.
        from tests.el_analisis import fuente_del_analisis

        analisis = fuente_del_analisis()
        ini = analisis.index("_quitar_comillas_sin_cerrar(dictamen)")
        fin = analisis.index("resultado = GlosaResult(", ini)
        despues = [
            linea.strip()
            for linea in analisis[ini:fin].splitlines()
            if re.match(r"\s*dictamen\s+(\+?=)\s", linea)
            and not re.match(r"\s*dictamen = _[a-z_]+?\d+(\.dictamen|\[\"dictamen\"\])$", linea)
        ]
        assert despues == ["dictamen = _dictamen_comillas_ok"], (
            f"algo modifica el dictamen después de la red de comillas: {despues}"
        )
