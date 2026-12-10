"""La red del art. 168 después de las revisiones en contra (R4 y R3) de la batería 9c39ebc3.

13-10-2026. La revisión R4 corrió el motor completo, con la IA simulada, contra
lo que dejó la batería 9c39ebc3 y encontró cinco defectos (R4-01 a R4-05) en la
red que quita el art. 168 de la Ley 100 (atención inicial de urgencias) cuando
la glosa no es de urgencias (`_neutralizar_art_168_fuera_de_contexto`) y en la
regla que decide si viene al caso; la revisión R3 encontró uno más de la misma
familia (R3-02):

- R4-01 (ALTA). Desde el arreglo de N19-1, si la cita es el sujeto de su oración
  y la oración termina en el texto de urgencias, la red borra la oración entera.
  Pero con la cita detrás de la oración principal —«ESE HUS NO ACEPTA LA GLOSA
  FA0101 POR LO SIGUIENTE: EL ARTÍCULO 168…», «…TA0801 PORQUE EL ARTÍCULO
  168…»— se iba también la apertura del escrito, con el «NO ACEPTA» y el código,
  y así salía LISTO hacia DGH. Ahora la oración solo se va entera si delante de
  la cita no hay nada o un introductor que termina en coma («ADEMÁS, », «EN
  APLICACIÓN DEL PRINCIPIO…, »). Si no, queda la frase general, como antes.
- R4-02 y R4-03. El punto dentro de la comilla («…CAPACIDAD DE PAGO.»») se
  tomaba siempre como fin de la oración: con «…», POR LO QUE SE SOLICITA…»
  quedaba «…VALOR. , POR LO QUE SE SOLICITA…», y con «…» Y LA HISTORIA
  CLÍNICA…» una oración que empezaba con «Y». Ahora, si la oración sigue
  (coma, «Y», «POR LO QUE»…), queda la frase general con lo demás.
- R4-05. El nombre de la causal copiado del Manual no se reconocía sin « - »
  después del código: con un tabulador (la fila pegada del Excel), un salto de
  renglón o un espacio, su «URGENCIAS» contaba como si lo hubiera escrito la
  entidad, y el art. 168 se dejaba entero en una glosa de cantidades. Tampoco
  se reconocía el nombre corto del concepto («FA0101 - ESTANCIA U OBSERVACION
  DE URGENCIAS - …»). Es un dato del catálogo (`catalogo_glosas`).
- R3-02 (de la revisión R3, la misma familia). La definición se medía por
  cuánto del resumen traía el tramo, no por dónde terminaba: «FA0101 -
  definición…, PACIENTE INGRESA POR URGENCIAS EN TRIAGE II» se restaba entero,
  con la urgencia de la entidad, y con «CO0601 - definición…, Y EL VALOR
  UNITARIO SUPERA LA TARIFA PACTADA» se perdía la objeción de tarifa del aviso
  multi-concepto. Ahora la definición termina con sus palabras.
- R4-04 no se cambió. «AU3803 - TRASLADO ASISTENCIAL DE URGENCIA SIN
  AUTORIZACION»: si esa urgencia la escribió la entidad o es la del nombre
  oficial de la causal depende del texto del Manual, y el repositorio solo tiene
  un resumen. Quedó la pregunta para Yesid en el informe del grupo.
  → 09-12-2026 (P-55, G-73): el Anexo Técnico 3 de la Res. 2284 de 2023 no trae
  la urgencia en el nombre del AU3803: esa urgencia es de la entidad
  (`test_el_nombre_de_la_causal_en_el_manual.py`).

La regla de fondo es la de Yesid del 13-10-2026: «Una sola regla — Cuenta lo
que escribe la entidad, en singular o plural, y no el nombre de la causal
copiado del Manual. El prompt y la red deciden igual.» Lo que cuidan los
controles: N19-1 y N19-3 de la b941 siguen saliendo sin la oración rota, la
cita que es complemento («DE ACUERDO CON EL ARTÍCULO 168…, QUE ESTABLECE…»)
sigue con la frase general, y la petición nunca se va.

Los textos son de la revisión y de la batería: casos armados, sin pacientes.
"""

from __future__ import annotations

import asyncio
import re

import pytest

from app.services.catalogo_glosas import (
    CATALOGO_COMPLETO,
    nombre_del_concepto,
    tramos_que_repiten_la_definicion,
)
from app.services.glosa_ia_prompts import el_art_168_viene_al_caso
from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto

FRASE_GENERAL = "LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"
# N19 de la batería: una glosa de cantidades, no de urgencias.
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes presenta "
    "diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA EPICRISIS "
    "REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 572.000"
)
GLOSA_TARIFA = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA MAGNETICA "
    "DE CEREBRO - Valor objetado: $1,234,500.00"
)
# El texto de urgencias, como lo cita la IA (con y sin el punto final adentro).
URGENCIAS = (
    "LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS "
    "ENTIDADES PÚBLICAS Y PRIVADAS QUE PRESTEN SERVICIOS DE SALUD"
)
URGENCIAS_CON_PUNTO = (
    f"{URGENCIAS}, A TODAS LAS PERSONAS, INDEPENDIENTEMENTE DE LA CAPACIDAD DE PAGO."
)
VERIFICARA = (
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA DÍA DE ESTANCIA Y, SI SE CONFIRMA LA "
    "DIFERENCIA, RECONOCE ESE VALOR."
)
PETICION = "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
# Para ver si la red deja la cita o la quita.
CITA = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."


def _red(texto: str, glosa: str = GLOSA_N19) -> str:
    return _neutralizar_art_168_fuera_de_contexto(texto, texto_glosa=glosa)


def _sin_el_168(salida: str) -> None:
    assert "168" not in salida and "ATENCIÓN INICIAL" not in salida, salida


# ── 1. R4-01: la oración principal no se va con la cita ─────────────────────
class TestLaAperturaNoSeVaConLaCita:
    def test_por_lo_siguiente_dos_puntos(self):
        """A1 de la revisión. Quedaba solo «EL HOSPITAL VERIFICARÁ…»."""
        salida = _red(
            "ESE HUS NO ACEPTA LA GLOSA FA0101 POR LO SIGUIENTE: EL ARTÍCULO 168 DE LA LEY 100 DE "
            f"1993 ESTABLECE QUE «{URGENCIAS}…». {VERIFICARA} {PETICION}"
        )
        assert salida == (
            f"ESE HUS NO ACEPTA LA GLOSA FA0101 POR LO SIGUIENTE: {FRASE_GENERAL}. {VERIFICARA} "
            f"{PETICION}"
        )

    def test_porque(self):
        """A2. Quedaba solo «EL VALOR FACTURADO…» y la petición."""
        salida = _red(
            "ESE HUS NO ACEPTA LA GLOSA TA0801 POR VALOR DE $ 1.234.500 PORQUE EL ARTÍCULO 168 DE "
            f"LA LEY 100 DE 1993 ESTABLECE QUE «{URGENCIAS}…». EL VALOR FACTURADO CORRESPONDE A LA "
            f"TARIFA PACTADA EN EL CONTRATO. {PETICION}",
            GLOSA_TARIFA,
        )
        assert salida.startswith(
            f"ESE HUS NO ACEPTA LA GLOSA TA0801 POR VALOR DE $ 1.234.500 PORQUE {FRASE_GENERAL}. "
            "EL VALOR FACTURADO"
        ), salida
        _sin_el_168(salida)

    def test_toda_vez_que(self):
        """A3, con «DISPONE» y sin «QUE» detrás del verbo."""
        salida = _red(
            "ESE HUS NO ACEPTA LA GLOSA FA0101 RESPECTO DE LA ESTANCIA FACTURADA, TODA VEZ QUE EL "
            f"ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE «{URGENCIAS}…». {VERIFICARA} {PETICION}"
        )
        assert salida.startswith(
            "ESE HUS NO ACEPTA LA GLOSA FA0101 RESPECTO DE LA ESTANCIA FACTURADA, TODA VEZ QUE "
            f"{FRASE_GENERAL}. EL HOSPITAL VERIFICARÁ"
        ), salida
        _sin_el_168(salida)

    @pytest.mark.parametrize(
        "delante",
        [
            "ESE HUS NO ACEPTA LA GLOSA FA0101, PUES ",
            "ESE HUS NO ACEPTA LA GLOSA FA0101, YA QUE ",
            "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CUANTO ",
            "ESE HUS NO ACEPTA LA GLOSA FA0101; ",
            # Una coma sola no basta si delante va la oración principal.
            "ESE HUS NO ACEPTA LA GLOSA FA0101, ",
            "LA ENTIDAD NO DEMUESTRA LA DIFERENCIA, ",
        ],
        ids=["pues", "ya_que", "por_cuanto", "punto_y_coma", "coma_no_acepta", "coma_principal"],
    )
    def test_la_oracion_principal_se_queda(self, delante):
        salida = _red(
            f"{delante}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «{URGENCIAS}…». "
            f"{VERIFICARA} {PETICION}"
        )
        assert salida.startswith(delante + FRASE_GENERAL + "."), salida
        _sin_el_168(salida)


# ── 2. R4-02 y R4-03: el punto dentro de la comilla no corta si la oración sigue ──
class TestLaOracionQueSigueDespuesDeLaComilla:
    ANTES = f"ESE HUS NO ACEPTA LA GLOSA FA0101 RESPECTO DE LA ESTANCIA FACTURADA. {VERIFICARA} "

    def _cita(self, despues: str) -> str:
        return (
            f"{self.ANTES}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            f"«{URGENCIAS_CON_PUNTO}»{despues}"
        )

    def test_la_peticion_despues_de_la_coma(self):
        """A4 (R4-02). Quedaba «…RECONOCE ESE VALOR. , POR LO QUE SE SOLICITA…»."""
        salida = _red(self._cita(", POR LO QUE SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."))
        assert salida == (
            f"{self.ANTES}{FRASE_GENERAL}, POR LO QUE SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_y_la_historia_clinica(self):
        """A5 (R4-03). Quedaba «…RECONOCE ESE VALOR. Y LA HISTORIA CLÍNICA…»."""
        salida = _red(self._cita(f" Y LA HISTORIA CLÍNICA REGISTRA EL INGRESO. {PETICION}"))
        assert salida == (
            f"{self.ANTES}{FRASE_GENERAL} Y LA HISTORIA CLÍNICA REGISTRA EL INGRESO. {PETICION}"
        )

    def test_y_se_solicita(self):
        """Quedaba «Y SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.» como oración."""
        salida = _red(self._cita(" Y SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."))
        assert salida.endswith(f"{FRASE_GENERAL} Y SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")

    @pytest.mark.parametrize(
        "despues",
        [
            ", POR LO QUE SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            " Y LA HISTORIA CLÍNICA REGISTRA EL INGRESO.",
            " E IGUALMENTE LO REGISTRA LA EPICRISIS.",
            "; POR ELLO SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ", LO CUAL LA HISTORIA CLÍNICA CONFIRMA.",
        ],
        ids=["por_lo_que", "y", "e", "punto_y_coma", "lo_cual"],
    )
    def test_ninguna_oracion_empieza_con_coma_ni_con_y(self, despues):
        salida = _red(self._cita(despues))
        assert not re.search(r"[.!?]\s+(?:[,;]|(?:Y|E|LO\s+CUAL)\b)", salida), salida
        _sin_el_168(salida)


# ── 3. Controles: lo que la red ya hacía bien y no debe cambiar ─────────────
ANTES_N19_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA U OBSERVACIÓN DE URGENCIAS. EL "
    "HUS NO DISPONE DEL DOCUMENTO REQUERIDO PARA CONFIRMAR DICHA DIFERENCIA. "
)
DESPUES_N19_1 = (
    "ADEMÁS, LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, INDICA QUE LAS ENTIDADES RESPONSABLES DE "
    "PAGO NO PUEDEN EXIGIR AUDITORÍA PREVIA. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)


class TestControles:
    def test_n19_1_la_oracion_que_abre_la_cita_se_va_entera(self):
        salida = _red(
            f"<p>{ANTES_N19_1}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            f"«{URGENCIAS}». {DESPUES_N19_1}</p>"
        )
        assert FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_n19_1_con_el_punto_dentro_de_la_comilla_y_otra_oracion_despues(self):
        salida = _red(
            f"<p>{ANTES_N19_1}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            f"«{URGENCIAS_CON_PUNTO}» {DESPUES_N19_1}</p>"
        )
        assert FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_n19_3_de_la_b941_el_introductor_se_va_con_la_cita(self):
        salida = _red(
            "<p>(III) SE CONFIGURA UN VICIO DE INMOTIVACIÓN. EN APLICACIÓN DEL PRINCIPIO PACTA "
            "SUNT SERVANDA, LA LEY 100/1993, ARTÍCULO 168, DISPONE: «LA ATENCIÓN INICIAL DE "
            "URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS ENTIDADES PÚBLICAS Y "
            "PRIVADAS». ADEMÁS, LA RESOLUCIÓN 2284/2023 EXIGE MOTIVAR LA GLOSA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.</p>"
        )
        assert "VICIO DE INMOTIVACIÓN. ADEMÁS, LA RESOLUCIÓN 2284/2023" in salida, salida
        assert "DISPONE" not in salida and FRASE_GENERAL not in salida, salida

    @pytest.mark.parametrize(
        "introductor",
        [
            "ADEMÁS, ",
            "NO OBSTANTE, ",
            "IGUALMENTE, ",
            "SEGÚN LA RES. 2284 Y EL ART. 5, ",
            "EN APLICACIÓN DEL PRINCIPIO DE BUENA FE, ",
        ],
    )
    def test_el_introductor_con_coma_se_va_con_la_oracion(self, introductor):
        """A6 de la revisión y sus variantes: no queda «ADEMÁS, LAS REGLAS GENERALES…»."""
        salida = _red(
            f"{VERIFICARA} {introductor}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            f"«{URGENCIAS}…». {PETICION}"
        )
        assert salida == f"{VERIFICARA} {PETICION}"

    def test_la_cita_como_complemento_queda_con_la_frase_general(self):
        salida = _red(
            "<p>LA EPS DEBE PAGAR EL SERVICIO, DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE "
            f"1993, QUE ESTABLECE QUE «{URGENCIAS}». {DESPUES_N19_1}</p>"
        )
        assert f"LA EPS DEBE PAGAR EL SERVICIO, DE ACUERDO CON {FRASE_GENERAL}." in salida, salida
        assert "ATENCIÓN INICIAL" not in salida

    def test_la_peticion_antes_de_la_cita_nunca_se_va(self):
        salida = _red(
            "<p>ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA, PUES EL "
            f"ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE «{URGENCIAS}».</p>"
        )
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in salida, salida
        assert "ATENCIÓN INICIAL" not in salida

    def test_en_una_glosa_de_urgencias_no_se_toca_nada(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA CL0101 POR LO SIGUIENTE: EL ARTÍCULO 168 DE LA LEY 100 DE "
            f"1993 ESTABLECE QUE «{URGENCIAS}…». {PETICION}"
        )
        glosa = "CL0101 - ESTANCIA NO PERTINENTE. PACIENTE INGRESA POR URGENCIA, TRIAGE II."
        assert _red(texto, glosa) == texto


# ── 4. R4-05: el nombre de la causal sin « - » después del código ───────────
DEF_FA0101 = (
    "Estancia u observación de urgencias: el cargo relacionado en los soportes presenta "
    "diferencia con las cantidades facturadas"
)
DEF_SO0101 = (
    "Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación de urgencias"
)
SOLO_EL_NOMBRE = {
    "tabulador": f"FA0101\t{DEF_FA0101}\tSE FACTURAN 5 DIAS DE INTERNACION Y SON 4\t572000",
    "salto": f"FA0101\n{DEF_FA0101}\nSE FACTURAN 5 DIAS DE INTERNACION Y SON 4",
    "fila_del_excel": (
        f"1\tHUS0000999999\t15/09/2026\tFA0101\t{DEF_FA0101}\t129A02\tINTERNACION GENERAL\t"
        "$ 572.000\tSE FACTURAN 5 DIAS DE INTERNACION Y LA EPICRISIS REGISTRA EGRESO AL TERCER DIA"
    ),
    "espacio_SO0101": f"SO0101 {DEF_SO0101}. NO SE EVIDENCIA EPICRISIS - Valor objetado: $ 1",
    "espacio_FA0101": f"FA0101 {DEF_FA0101.upper()}. SE FACTURAN 5 DIAS Y SON 4",
    "nombre_corto_FA0101": "FA0101 - ESTANCIA U OBSERVACION DE URGENCIAS - SE FACTURAN 5 DIAS Y SON 4",
    "nombre_corto_TA0101": "TA0101 - ESTANCIA U OBSERVACIÓN DE URGENCIAS - LA TARIFA NO ES LA PACTADA",
}
# Lo que la entidad escribe de urgencias fuera del nombre de la causal: cuenta.
LA_ENTIDAD_ESCRIBE_LA_URGENCIA = {
    "control_del_grupo_citas": (
        "CL0101 - ESTANCIA NO PERTINENTE. PACIENTE INGRESA POR URGENCIA, TRIAGE II."
    ),
    "tabulador": f"FA0101\t{DEF_FA0101}\tPACIENTE INGRESA POR URGENCIAS CON TRIAGE II",
    "espacio_SO0101": f"SO0101 {DEF_SO0101}. PACIENTE INGRESA POR URGENCIAS",
    "nombre_corto": "FA0101 - ESTANCIA U OBSERVACION DE URGENCIAS - PACIENTE EN SHOCK SEPTICO",
    "espacio_sin_el_nombre": "AU0101 PACIENTE ATENDIDO POR URGENCIAS SIN AUTORIZACION",
    "espacio_frase_propia": "FA0101 LA ESTANCIA EN URGENCIAS NO SE JUSTIFICA, PACIENTE ESTABLE",
}
# Las causales cuyo resumen nombra urgencias o el servicio ambulatorio.
CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE = sorted(
    c
    for c, d in CATALOGO_COMPLETO.items()
    if len(c) == 6 and re.search(r"URGENCI|AMBULATORI", d.upper())
)


def _red_deja(glosa: str) -> bool:
    return _red(CITA, glosa) == CITA


class TestElNombreDeLaCausalSinGuion:
    @pytest.mark.parametrize("glosa", SOLO_EL_NOMBRE.values(), ids=SOLO_EL_NOMBRE.keys())
    def test_el_nombre_no_trae_el_168(self, glosa):
        assert not el_art_168_viene_al_caso(glosa)
        assert not _red_deja(glosa)

    @pytest.mark.parametrize(
        "glosa",
        LA_ENTIDAD_ESCRIBE_LA_URGENCIA.values(),
        ids=LA_ENTIDAD_ESCRIBE_LA_URGENCIA.keys(),
    )
    def test_lo_que_escribe_la_entidad_si_cuenta(self, glosa):
        assert el_art_168_viene_al_caso(glosa)
        assert _red_deja(glosa)

    @pytest.mark.parametrize("separador", ["\t", "\n", " "], ids=["tab", "salto", "espacio"])
    @pytest.mark.parametrize("codigo", CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE)
    def test_cualquier_separador_con_cualquier_causal(self, codigo, separador):
        nombre = CATALOGO_COMPLETO[codigo].rstrip(".")
        solo = f"{codigo}{separador}{nombre}. SE FACTURAN 5 DIAS"
        con_urgencia = f"{codigo}{separador}{nombre}. PACIENTE INGRESA POR URGENCIAS"
        assert not el_art_168_viene_al_caso(solo), solo
        assert el_art_168_viene_al_caso(con_urgencia), con_urgencia

    def test_la_celda_del_excel_no_se_lleva_las_demas(self):
        """El nombre termina en el tabulador: lo que va en las otras celdas lo
        escribió la entidad, y las otras redes que restan el nombre (el aviso de
        varias objeciones, los sub-conceptos) no deben perderlo."""
        assert tramos_que_repiten_la_definicion(SOLO_EL_NOMBRE["fila_del_excel"]) == [DEF_FA0101]

    def test_despues_de_un_espacio_el_nombre_llega_al_primer_punto(self):
        assert tramos_que_repiten_la_definicion(SOLO_EL_NOMBRE["espacio_SO0101"]) == [DEF_SO0101]

    def test_el_nombre_corto_sale_del_catalogo(self):
        assert nombre_del_concepto("FA0101") == "Estancia u observación de urgencias"
        assert nombre_del_concepto("TA0101") == "Estancia u observación de urgencias"
        # Si el resumen no empieza con el nombre, no se inventa uno.
        assert nombre_del_concepto("SO0101") == ""
        assert nombre_del_concepto("FA0703") == ""
        assert nombre_del_concepto("XX9999") == ""

    def test_el_nombre_corto_con_algo_mas_no_es_el_nombre(self):
        """Solo el nombre: si la entidad agrega su propia frase, ya no es copia."""
        assert (
            tramos_que_repiten_la_definicion(
                "FA0101 - ESTANCIA U OBSERVACION DE URGENCIAS NO JUSTIFICADA - CUPS 129A02"
            )
            == []
        )


# ── 5. R3-02: lo que la entidad escribe después de la definición, en el mismo tramo ──
GLOSA_R3_URGENCIAS = (
    f"FA0101 - {DEF_FA0101}, PACIENTE INGRESA POR URGENCIAS EN TRIAGE II CON DOLOR TORACICO - "
    "CUPS 5DSB01 - Valor objetado: $ 90.000"
)
DEF_CO0601 = (
    "Los dispositivos médicos que vienen relacionados o justificados en los soportes de cobro no "
    "están incluidos en la respectiva cobertura"
)
GLOSA_R3_TARIFA = (
    f"CO0601 - {DEF_CO0601}, Y EL VALOR UNITARIO SUPERA LA TARIFA PACTADA EN EL CONTRATO - "
    "CUPS 123456 - Valor objetado: $ 50.000"
)


class TestLoQueSigueALaDefinicion:
    def test_la_definicion_termina_donde_terminan_sus_palabras(self):
        assert tramos_que_repiten_la_definicion(GLOSA_R3_URGENCIAS) == [DEF_FA0101]
        assert tramos_que_repiten_la_definicion(GLOSA_R3_TARIFA) == [DEF_CO0601]

    def test_la_urgencia_que_escribe_la_entidad_despues_de_la_coma_cuenta(self):
        """Con ff4a82c4 la red dejaba «CONFORME A LAS REGLAS GENERALES…» en una
        glosa donde la entidad dice que el paciente entró por urgencias."""
        assert el_art_168_viene_al_caso(GLOSA_R3_URGENCIAS)
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA FA0101. EL PACIENTE INGRESÓ EN TRIAGE II. CONFORME AL "
            "ARTÍCULO 168 DE LA LEY 100 DE 1993, LA ATENCIÓN INICIAL DE URGENCIAS ES OBLIGATORIA. "
            f"{PETICION}"
        )
        assert _red(escrito, GLOSA_R3_URGENCIAS) == escrito

    def test_la_tarifa_despues_de_la_coma_sigue_siendo_otra_objecion(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        u = build_user_prompt(
            texto_glosa=GLOSA_R3_TARIFA, contexto_pdf="", codigo="CO0601", eps="NUEVA EPS"
        )
        assert "GLOSA MULTI-CONCEPTO DETECTADA — CO0601 (COBERTURA), TA (TARIFAS)" in u

    def test_el_fragmento_con_la_tarifa_no_es_solo_la_definicion(self):
        from app.services.subconceptos_glosa import _solo_repite_la_definicion

        assert not _solo_repite_la_definicion(
            f"CO0601 - {DEF_CO0601}, Y EL VALOR UNITARIO SUPERA LA TARIFA PACTADA -"
        )
        assert _solo_repite_la_definicion(f"CO0601 - {DEF_CO0601} -")

    def test_sin_nada_despues_sigue_siendo_solo_la_definicion(self):
        """Control (N01 de la batería): la definición sola se sigue restando."""
        glosa = f"CO0601 - {DEF_CO0601} - CUPS 123456 - Valor objetado: $ 50.000"
        assert tramos_que_repiten_la_definicion(glosa) == [DEF_CO0601]
        assert not el_art_168_viene_al_caso(GLOSA_N19)


# ── 6. El motor completo, con la IA falsa (R4-01 tal como lo vio la revisión) ──
class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _escrito_final(monkeypatch, glosa: str, escrito: str) -> str:
    import sys
    from pathlib import Path

    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>N/A</paciente><accion>REVISAR</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9951902000",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    from probar_ia import argumento_de

    return argumento_de(r.dictamen or "")[0]


def test_el_motor_completo_conserva_el_no_acepta_y_el_codigo(monkeypatch):
    escrito = _escrito_final(
        monkeypatch,
        GLOSA_N19,
        "ESE HUS NO ACEPTA LA GLOSA FA0101 POR LO SIGUIENTE: EL ARTÍCULO 168 DE LA LEY 100 DE 1993 "
        f"ESTABLECE QUE «{URGENCIAS}…». {VERIFICARA} {PETICION}",
    )
    assert "NO ACEPTA LA GLOSA FA0101" in escrito.upper(), escrito
    assert "ATENCIÓN INICIAL" not in escrito.upper() and "168" not in escrito, escrito


def test_el_motor_completo_quita_el_168_con_la_glosa_pegada_del_excel(monkeypatch):
    escrito = _escrito_final(
        monkeypatch,
        SOLO_EL_NOMBRE["tabulador"],
        f"ESE HUS NO ACEPTA LA GLOSA FA0101 RESPECTO DE LA ESTANCIA FACTURADA. {VERIFICARA} "
        f"ADEMÁS, EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «{URGENCIAS}…». {PETICION}",
    )
    assert "168" not in escrito and "ATENCIÓN INICIAL" not in escrito.upper(), escrito
    assert "NO ACEPTA LA GLOSA FA0101" in escrito.upper(), escrito
