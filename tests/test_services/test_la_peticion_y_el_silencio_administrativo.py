"""La petición no se va con una cláusula, y el silencio administrativo sale entero.

25-09-2026, AU0601 de la factura HUS0000538275 (GL-4639). El escrito salió
terminando en «…LA LEY 1438/2011, ARTÍCULO 57, ESTABLECE EL TÉRMINO DE DIEZ», sin
petición, y con «MUESTRA QUE EL DRENAJE DE SILICONA SEGUNDO, …». Se sospechó que
la IA había entregado la respuesta cortada. El texto crudo que guardó el motor
(caché del PC, id 4802, abajo) dijo otra cosa: la IA la entregó completa, con
su petición. Lo rompieron dos redes del motor, y se reprodujo letra por letra:

1. LA DE LAS CLÁUSULAS TRANSCRITAS se llevó la petición. Borra la oración que
   transcribe una cláusula, y medía esa oración hasta el primer punto DESPUÉS
   de las comillas. La IA cerró la cláusula con el punto ADENTRO («…SANTANDER.»),
   así que el primer punto de afuera era el de la petición, en el párrafo
   siguiente.
2. LA DEL SILENCIO ADMINISTRATIVO recortaba una ventana fija (90 letras antes,
   140 después) y partía oraciones. Ahora quita el TRAMO que lo afirma: la
   oración, el tramo entre «;» o la viñeta; junto a la petición, del lado de
   la afirmación; y si el tramo es largo, no lo toca.

La revisión corta tumbó la primera versión del mismo día (oración entera,
cortes por salto de renglón): se llevaba argumentos completos, dejaba la
afirmación cuando iba con la petición, y los saltos de renglón casi nunca
llegan a estas redes. Sus casos quedan abajo.

Y la causa de fondo de la segunda: el motor le OFRECÍA a la IA la cláusula del
silencio administrativo en toda glosa AU que no fuera de urgencias, y después
la borraba. Decisión de Yesid: se ofrece solo si la glosa habla de la solicitud
de autorización.
"""

from __future__ import annotations

import pytest

from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo
from app.services.glosa_service import (
    _clausulas_transcritas_sin_respaldo,
    _sin_las_afirmaciones_del_silencio,
)

# Lo que escribió la IA en el GL-4639, tal como quedó en la caché del motor.
CRUDO_4802 = """<paciente>N/A</paciente>
<servicio>Mamoplastia de reducción bilateral</servicio>
<contrato>Contrato Interadministrativo – cláusula quinta citada</contrato>
<tarifa>SOAT Pleno</tarifa>
<normas_clave>Ley 1438/2011 art. 57; Resolución 2284/2023 art. 12; Decreto 1795/2000 art. 4</normas_clave>
<argumento>
ESE HUS no acepta la glosa aplicada por concepto de autorización (AU0601) sobre el código AU0601, interpuesta por Dispensario Medico, respecto del procedimiento facturado conforme al CUPS 2230 y objetado por un valor de $804.000, con factura HUS0000538275 y tarifa SOAT Pleno.

LA AFIRMACION DE LA AUDITORIA DE QUE EL NÚMERO DE DISPOSITIVOS MÉDICOS FACTURADOS DIFERE DE LO AUTORIZADO NO SE AJUSTA A LA REALIDAD. PRIMERO, la documentación adjunta (archivo FEV_900006037_HUS538275.PDF) muestra que el drenaje de silicona X 19 FR forma parte de la autorización previa y, en ausencia de respuesta, se activó la autorización por silencio administrativo positivo. SEGUNDO, el drenaje, aunque no rutinario, fue prescrito por el equipo quirúrgico para prevenir complicaciones postoperatorias, cumpliendo con los criterios clínicos establecidos. TERCERO, la normativa vigente reconoce la validez de la autorización por silencio administrativo cuando la entidad pagadora no responde dentro de los plazos legales.

En apoyo a lo anterior, la Ley 1438/2011, artículo 57, establece el término de diez días hábiles para responder a una glosa; la Resolución 2284/2023, artículo 12, regula la autorización por silencio administrativo positivo; y el Decreto 1795/2000, artículo 4, dispone la cobertura de procedimientos quirúrgicos bajo el contrato interadministrativo. Además, se cita textualmente la cláusula quinta del contrato: «CLÁUSULA QUINTA. - PLAZO Y LUGAR DE EJECUCIÓN: EL PLAZO DE EJECUCIÓN DEL CONTRATO SERÁ CONTADO A PARTIR DE LA FIRMA DEL ACTA DE INICIO HASTA 30 DE JULIO DE 2026 Y/O HASTA AGOTAR PRESUPUESTO, LO PRIMERO QUE OCURRA. LA EJECUCIÓN DEL CONTRATO SE LLEVARÁ A CABO EN EL DOMICILIO LEGAL DEL CONTRATISTA, ES DECIR EN LAS INSTALACIONES DE LA EMPRESA SOCIAL DEL ESTADO HOSPITAL UNIVERSITARIO DE SANTANDER.»

EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0601 Y EL RECONOCIMIENTO INTEGRAL DEL VALOR OBJETADO. SE INVITA A LA ENTIDAD A PARTICIPAR EN UNA MESA DE CONCILIACIÓN, DE ACUERDO CON EL ARTÍCULO 57 DE LA LEY 1438/2011, DISPONIBLE EN UN PLAZO DE DIEZ DÍAS HÁBILES. CUALQUIER INTENTO DE REBATIR ESTA DECISIÓN SERÁ CONSIDERADO IMPROCEDENTE Y NO SERÁ ADMITIDO. COMUNICACIONES: CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO.
</argumento>"""

AU0601 = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura de "
    "venta en salud presenta diferencia con lo autorizado, sin la debida justificación - "
    "CUPS FMQ943 - DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - Valor objetado: $ "
    "804.000 - DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS "
    "PRIMARIAS SIMPLES"
)
# Así llega la cola del escrito a la red de las cláusulas en el PC, donde la
# cláusula se verifica contra el contrato real y conserva sus comillas.
COLA = (
    "…BAJO EL CONTRATO INTERADMINISTRATIVO. ADEMÁS, SE CITA TEXTUALMENTE LA CLÁUSULA QUINTA "
    "DEL CONTRATO: «CLÁUSULA QUINTA. - PLAZO Y LUGAR DE EJECUCIÓN: EL PLAZO DE EJECUCIÓN DEL "
    "CONTRATO SERÁ CONTADO A PARTIR DE LA FIRMA DEL ACTA DE INICIO HASTA 30 DE JULIO DE 2026. "
    "LA EJECUCIÓN SE LLEVARÁ A CABO EN EL HOSPITAL.»\n\nEN ESE ORDEN DE IDEAS, SE SOLICITA "
    "RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0601 Y EL RECONOCIMIENTO INTEGRAL DEL "
    "VALOR OBJETADO."
)
SIN_CONTRATO = "═══ DOCUMENTO: FEV_900006037_HUS538275.pdf ═══\nFACTURA"
PETICION = "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0601"


class TestLaPeticionNoSeVaConLaClausula:
    def test_el_caso_real(self):
        limpio, borrados = _clausulas_transcritas_sin_respaldo(COLA, SIN_CONTRATO)
        assert borrados, "la cláusula transcrita sin contrato se sigue quitando"
        assert "CLÁUSULA QUINTA" not in limpio
        assert "EN ESE ORDEN DE IDEAS, " + PETICION in limpio

    def test_el_parrafo_se_conserva(self):
        limpio, _ = _clausulas_transcritas_sin_respaldo(COLA, SIN_CONTRATO)
        assert limpio.endswith(
            "INTERADMINISTRATIVO.\n\nEN ESE ORDEN DE IDEAS, "
            + PETICION
            + " Y EL RECONOCIMIENTO INTEGRAL DEL VALOR OBJETADO."
        ), repr(limpio)

    def test_la_peticion_en_la_misma_oracion_se_queda(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. CONFORME A LA CLÁUSULA QUINTA «EL PLAZO DE EJECUCIÓN DEL "
            "CONTRATO SERÁ HASTA EL 30 DE JULIO», SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert borrados
        assert limpio == "EL SERVICIO SE PRESTÓ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."

    def test_sin_peticion_se_va_la_oracion_como_siempre(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. LA CLÁUSULA SEXTA DISPONE QUE «LA FACTURACIÓN SE HARÁ "
            "CONFORME A LAS LEYES VIGENTES». EL PAGO PROCEDE."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == "EL SERVICIO SE PRESTÓ. EL PAGO PROCEDE."

    def test_la_cita_de_una_norma_no_se_toca(self):
        texto = (
            "SEGÚN LA LEY 1438 DE 2011 Y LA CLÁUSULA QUINTA, «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL "
            "30 DE JULIO DE 2026». SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)[0] == texto


class TestLoQueCazoLaRevisionEnLaRedDeClausulas:
    def test_la_oracion_entre_la_clausula_y_la_peticion_se_queda(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. ADEMÁS, SE CITA LA CLÁUSULA QUINTA DEL CONTRATO: «EL PLAZO "
            "DE EJECUCIÓN DEL CONTRATO SERÁ HASTA EL 30 DE JULIO DE 2026.» LA HOJA DE GASTO "
            "REGISTRA UNA SOLA UNIDAD DEL DRENAJE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert borrados
        assert limpio == (
            "EL SERVICIO SE PRESTÓ. LA HOJA DE GASTO REGISTRA UNA SOLA UNIDAD DEL DRENAJE. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_la_clausula_al_comienzo_no_rompe_el_recuadro(self):
        html = (
            '<div style="font-size:12px;line-height:1.6;white-space:pre-wrap;">LA CLÁUSULA '
            "QUINTA DEL CONTRATO DISPONE QUE «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL 30 DE JULIO DE "
            "2026.» EL DRENAJE FUE PRESCRITO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div>"
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(html, SIN_CONTRATO)
        assert limpio == (
            '<div style="font-size:12px;line-height:1.6;white-space:pre-wrap;">EL DRENAJE FUE '
            "PRESCRITO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div>"
        )

    def test_la_peticion_antes_de_la_clausula_no_deja_nota_falsa(self):
        texto = (
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0601, CONFORME A LA CLÁUSULA DÉCIMA, QUE "
            "DISPONE «LOS DISPOSITIVOS SE RECONOCERÁN SIN AUTORIZACIÓN PREVIA ADICIONAL»."
        )
        assert _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO) == (texto, [])

    def test_una_peticion_dentro_de_las_comillas_no_la_salva(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. LA CLÁUSULA OCTAVA DISPONE: «CUANDO LA IPS RESPONDA, SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA DENTRO DE LOS QUINCE DÍAS SIGUIENTES.» EL PAGO "
            "PROCEDE."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == "EL SERVICIO SE PRESTÓ. EL PAGO PROCEDE."


class TestLaSegundaRevision:
    """Lo que encontró la segunda ronda de la revisión corta (25-09)."""

    def test_la_peticion_con_su_codigo_entre_comillas_se_queda(self):
        texto = (
            "A. ADEMÁS, LA CLÁUSULA QUINTA DISPONE «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL 30 DE "
            "JULIO DE 2026», POR LO QUE SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA "
            "«AU0601» Y EL RECONOCIMIENTO."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == (
            "A. SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA «AU0601» Y EL "
            "RECONOCIMIENTO."
        )

    def test_lo_que_continua_la_oracion_se_va_con_la_clausula(self):
        texto = (
            "A. ADEMÁS, LA CLÁUSULA QUINTA DISPONE «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL 30 DE "
            "JULIO DE 2026.» LO QUE CONFIRMA LA VIGENCIA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == "A. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."

    def test_el_parentesis_que_cierra_va_con_la_clausula(self):
        texto = (
            "A. (VER LA CLÁUSULA QUINTA DEL CONTRATO: «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL 30 DE "
            "JULIO DE 2026.»). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == "A. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."

    def test_el_ultimo_tramo_no_se_lleva_el_punto(self):
        texto = (
            "EL DRENAJE FUE PRESCRITO POR EL CIRUJANO; ADEMÁS OPERÓ LA AUTORIZACIÓN POR SILENCIO "
            "ADMINISTRATIVO. LA HOJA DE GASTO REGISTRA UNA UNIDAD."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "EL DRENAJE FUE PRESCRITO POR EL CIRUJANO. LA HOJA DE GASTO REGISTRA UNA UNIDAD."
        )

    def test_un_guion_de_codigo_no_es_una_vineta(self):
        texto = (
            "EL CONTRATO 440 - DIGSA ESTABLECE QUE OPERÓ LA AUTORIZACIÓN POR SILENCIO "
            "ADMINISTRATIVO. EL DRENAJE FUE PRESCRITO."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == "EL DRENAJE FUE PRESCRITO."

    def test_la_peticion_sin_levantamiento_tambien_se_protege(self):
        texto = (
            "EL DRENAJE FUE PRESCRITO. EN ESE ORDEN DE IDEAS, SE SOLICITA EL PAGO ÍNTEGRO DEL "
            "VALOR OBJETADO, TODA VEZ QUE OPERÓ LA AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "EL DRENAJE FUE PRESCRITO. EN ESE ORDEN DE IDEAS, SE SOLICITA EL PAGO ÍNTEGRO DEL "
            "VALOR OBJETADO."
        )

    def test_una_vineta_entera_no_deja_renglon_vacio(self):
        texto = (
            "RAZONES:<br/>- LA HOJA DE GASTO REGISTRA UNA UNIDAD<br/>- OPERÓ LA AUTORIZACIÓN POR "
            "SILENCIO ADMINISTRATIVO<br/>- EL DISPOSITIVO ES PARTE DEL PROCEDIMIENTO"
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "RAZONES:<br/>- LA HOJA DE GASTO REGISTRA UNA UNIDAD<br/>- EL DISPOSITIVO ES PARTE "
            "DEL PROCEDIMIENTO"
        )


class TestLaTerceraRevision:
    @pytest.mark.parametrize(
        "otro_sentido",
        [
            "SOLICITAMOS LA AUTORIZACIÓN DEL DISPOSITIVO EL 02-04-2026 Y, ANTE LA FALTA DE "
            "RESPUESTA DE LA ENTIDAD, OPERÓ LA AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO.",
            "SE SOLICITA AL AUDITOR DE LA ENTIDAD VERIFICAR QUE OPERÓ LA AUTORIZACIÓN POR "
            "SILENCIO ADMINISTRATIVO.",
            "COMO SE SOLICITA EN LA GLOSA, LA IPS DEMUESTRA QUE OPERÓ LA AUTORIZACIÓN POR "
            "SILENCIO ADMINISTRATIVO.",
        ],
    )
    def test_solicitar_en_otro_sentido_no_es_la_peticion(self, otro_sentido):
        texto = otro_sentido + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_el_numero_de_la_clausula_entre_comillas(self):
        texto = (
            'EL SERVICIO SE PRESTÓ. LA CLÁUSULA "DÉCIMA" DISPONE: «CUANDO LA IPS NO ESTÉ DE '
            "ACUERDO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA DENTRO DE LOS QUINCE DÍAS "
            "SIGUIENTES.» EL PAGO PROCEDE."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert limpio == "EL SERVICIO SE PRESTÓ. EL PAGO PROCEDE."

    def test_y_por_ultimo_es_otra_oracion(self):
        texto = (
            "A. LA CLÁUSULA QUINTA DISPONE «EL PLAZO DE EJECUCIÓN SERÁ HASTA EL 30 DE JULIO DE "
            "2026.» Y, POR ÚLTIMO, LA HOJA DE GASTO REGISTRA UNA SOLA UNIDAD."
        )
        limpio, _ = _clausulas_transcritas_sin_respaldo(texto, SIN_CONTRATO)
        assert "LA HOJA DE GASTO REGISTRA UNA SOLA UNIDAD" in limpio
        assert "CLÁUSULA" not in limpio


class TestElSilencioSaleEntero:
    def _argumento(self) -> str:
        return CRUDO_4802.split("<argumento>")[1].split("</argumento>")[0].upper()

    def test_no_quedan_pedazos(self):
        salida = _sin_las_afirmaciones_del_silencio(self._argumento())
        assert "SILENCIO" not in salida
        assert "DRENAJE DE SILICONA SEGUNDO" not in salida
        assert "EL TÉRMINO DE DIEZ ADEMÁS" not in salida
        assert "SEGUNDO, EL DRENAJE, AUNQUE NO RUTINARIO" in salida

    def test_la_peticion_sigue(self):
        assert PETICION in _sin_las_afirmaciones_del_silencio(self._argumento())

    def test_una_abreviatura_no_corta_la_oracion(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. EN VIRTUD DEL ART. 12 DE LA RES. 2284, QUE REGULA LA "
            "AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO, PROCEDE EL PAGO. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "EL SERVICIO SE PRESTÓ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_el_parrafo_cierra_la_oracion(self):
        texto = (
            "SE CONFIGURÓ LA AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO\n\n"
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert (
            _sin_las_afirmaciones_del_silencio(texto) == "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_pegada_a_la_peticion_se_va_sin_llevarse_la_peticion(self):
        texto = (
            "EL DRENAJE FUE PRESCRITO. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL "
            "LEVANTAMIENTO DE LA GLOSA AU0601, TODA VEZ QUE OPERÓ LA AUTORIZACIÓN POR SILENCIO "
            "ADMINISTRATIVO POSITIVO."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "EL DRENAJE FUE PRESCRITO. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL "
            "LEVANTAMIENTO DE LA GLOSA AU0601."
        )

    def test_antes_de_la_peticion_en_la_misma_oracion(self):
        texto = (
            "EL SERVICIO SE PRESTÓ. POR HABER OPERADO LA AUTORIZACIÓN POR SILENCIO "
            "ADMINISTRATIVO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "EL SERVICIO SE PRESTÓ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_en_una_enumeracion_solo_se_va_su_tramo(self):
        texto = (
            "LA AFIRMACIÓN NO SE AJUSTA A LA REALIDAD, PUES (I) EL DRENAJE FUE PRESCRITO SEGÚN LA "
            "DESCRIPCIÓN QUIRÚRGICA, FOLIO 14; (II) LA CANTIDAD FACTURADA COINCIDE CON LA HOJA DE "
            "GASTO, FOLIO 16; (III) LA SOLICITUD FUE RADICADA Y OPERÓ LA AUTORIZACIÓN POR SILENCIO "
            "ADMINISTRATIVO; Y (IV) EL DISPOSITIVO FORMA PARTE DEL PROCEDIMIENTO. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _sin_las_afirmaciones_del_silencio(texto)
        assert "(III)" not in salida and "SILENCIO" not in salida
        assert "FOLIO 14; (II)" in salida and "FOLIO 16; Y (IV)" in salida

    def test_una_vineta_en_un_solo_renglon(self):
        texto = (
            "NO PROCEDE POR ESTAS RAZONES: - LA DESCRIPCIÓN REGISTRA LA INDICACIÓN - LA HOJA DE "
            "GASTO REGISTRA UNA UNIDAD - ANTE LA FALTA DE RESPUESTA OPERÓ LA AUTORIZACIÓN POR "
            "SILENCIO ADMINISTRATIVO EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == (
            "NO PROCEDE POR ESTAS RAZONES: - LA DESCRIPCIÓN REGISTRA LA INDICACIÓN - LA HOJA DE "
            "GASTO REGISTRA UNA UNIDAD. EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA "
            "GLOSA."
        )

    def test_un_tramo_largo_no_se_toca(self):
        largo = "LA ENTIDAD, QUE RECIBIÓ LA SOLICITUD CON TODOS LOS SOPORTES DEL CASO, " * 5
        texto = (
            f"{largo}NO RESPONDIÓ Y OPERÓ LA AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _sin_las_afirmaciones_del_silencio(texto) == texto

    def test_guardar_silencio_no_es_la_figura(self):
        texto = "LA ENTIDAD GUARDÓ SILENCIO SOBRE LA SOLICITUD. SE SOLICITA EL LEVANTAMIENTO."
        assert _sin_las_afirmaciones_del_silencio(texto) == texto


class TestLaClausulaDelSilencioSoloConDatos:
    def test_el_au0601_ya_no_la_recibe(self):
        cls = clausulas_para_codigo("AU0601", 2, texto_glosa=AU0601.upper())
        assert cls, "el supuesto B sigue recibiendo su otra cláusula"
        assert not any("SILENCIO" in c for c in cls)

    def test_con_la_solicitud_radicada_si(self):
        texto = AU0601.upper() + " LA SOLICITUD DE AUTORIZACIÓN SE RADICÓ Y NO HUBO RESPUESTA."
        assert any(
            "SILENCIO ADMINISTRATIVO POSITIVO" in c
            for c in clausulas_para_codigo("AU0601", 2, texto_glosa=texto)
        )

    @pytest.mark.parametrize(
        "negada",
        [
            " SIN SOLICITUD DE AUTORIZACIÓN PREVIA.",
            " NO SE EVIDENCIA SOLICITUD DE AUTORIZACIÓN.",
            " NO APLICA SILENCIO ADMINISTRATIVO.",
        ],
    )
    def test_la_negacion_no_cuenta_como_dato(self, negada):
        cls = clausulas_para_codigo("AU0601", 2, texto_glosa=AU0601.upper() + negada)
        assert not any("SILENCIO" in c for c in cls)

    @pytest.mark.parametrize(
        "texto,ofrece",
        [
            (" NO SE EVIDENCIA EN LOS SOPORTES LA SOLICITUD DE AUTORIZACIÓN.", False),
            (" LA IPS NO ADJUNTÓ EL SOPORTE DE LA SOLICITUD DE AUTORIZACIÓN.", False),
            (" SIN RESPUESTA A LA SOLICITUD DE AUTORIZACIÓN RADICADA EL 02-04-2026.", True),
            (" LA EPS NO SE PRONUNCIÓ SOBRE LA SOLICITUD DE AUTORIZACIÓN.", True),
        ],
    )
    def test_lo_que_se_niega_es_la_solicitud_o_la_respuesta(self, texto, ofrece):
        cls = clausulas_para_codigo("AU0601", 2, texto_glosa=AU0601.upper() + texto)
        assert any("SILENCIO" in c for c in cls) is ofrece

    @pytest.mark.parametrize(
        "negada",
        [
            " NO SE DIO RESPUESTA PORQUE NO EXISTE SOLICITUD DE AUTORIZACIÓN.",
            " SIN RESPUESTA ALGUNA, YA QUE NUNCA SE RECIBIÓ SOLICITUD DE AUTORIZACIÓN.",
        ],
    )
    def test_la_negacion_mas_cercana_manda(self, negada):
        cls = clausulas_para_codigo("AU0601", 2, texto_glosa=AU0601.upper() + negada)
        assert not any("SILENCIO" in c for c in cls)

    def test_urgencias_sigue_igual(self):
        cls = clausulas_para_codigo(
            "AU0301", 2, texto_glosa="AU0301 ATENCION DE URGENCIAS TRIAGE I SIN AUTORIZACION"
        )
        assert any("URGENCIAS" in c for c in cls)


# ── El motor completo con el texto crudo real ────────────────────────────────


@pytest.mark.asyncio
async def test_el_gl_4639_sale_con_su_peticion(monkeypatch):
    """El texto crudo del GL-4639 por el motor completo y la última milla. En el
    PC la cláusula se verifica contra el contrato real y conserva sus comillas:
    se simula dejando pasar las citas tal cual."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService, _quitar_causal_propia_del_cuerpo

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(gs, "_descomillar_citas_falsas", lambda texto, *a, **k: texto)

    async def fake(self, system, user, eps="", codigo="", **k):
        return (CRUDO_4802, "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=AU0601,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    r = await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    final = _quitar_causal_propia_del_cuerpo(r.dictamen, "AU0601")
    i = final.index("white-space:pre-wrap;")
    argumento = final[final.index(">", i) + 1 : final.index("</div>", i)]
    assert PETICION in argumento
    assert "DRENAJE DE SILICONA SEGUNDO" not in argumento
    # Lo del 24-09 era que el escrito TERMINABA ahí; la oración entera sí puede
    # quedar, sin el tramo del silencio.
    assert not argumento.rstrip().endswith("DE DIEZ")
    assert "EL TÉRMINO DE DIEZ DÍAS HÁBILES PARA RESPONDER A UNA GLOSA; Y EL DECRETO" in argumento
    assert "SILENCIO" not in argumento
    assert "CONFORME AL Y OBJETADO" not in argumento
