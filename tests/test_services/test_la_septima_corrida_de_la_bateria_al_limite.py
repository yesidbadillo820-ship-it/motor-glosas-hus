"""Lo que mostró la séptima corrida de la batería «al límite» (13-11-2026, 15:03).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1159 (código 4f7fa249,
`BATERIA_IA_limite_b5_4f7fa249.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. Los 15 casos de cobro doble y de cantidades traen la fórmula. «La entidad no
probó» bajó: lo dicen tres (L002, L003 y L005), y el freno vio el del L003.

La falla más grande fue del motor, no de la IA:

1. **La red del art. 177 dañó 5 de los 16 escritos** (L009, L011, L087, L088 y L089),
   todos en la sección de tarifa: «…ESA DIFERENCIA., Y DE ACUERDO CON EL CÓDIGO
   CIVIL…», «EN VIRTUD DE «LAS ENTIDADES PROMOTORAS…», EL RÉGIMEN TARIFARIO…» (la cita
   de la Ley 100 sin su ley), «EN VIRTUD DE LA EL RÉGIMEN…». En los 825 escritos
   guardados hay 23 así. La causa: a la glosa de tarifa el motor le entregaba el
   texto literal del art. 177 (la definición de EPS), la IA lo citaba, y la red, que
   en una glosa de tarifa lo quita, lo cambiaba a medias. Ahora la glosa de tarifa ya
   no lo recibe (como la de facturación desde el 14-10), y la red cambia la referencia
   junto con su cita, con el artículo que pide lo de delante.
2. **Tres frenos que no vieron lo que debían:** «NO HA SIDO DEMOSTRADO COMO DUPLICADO»
   (L002, MG-01), «EL PRESTADOR DISPONE DE LA LECTURA DEL ESTUDIO» (L099) y «EL HOSPITAL
   HA CUMPLIDO CON LA OBLIGACIÓN DE PRESENTAR LOS DOCUMENTOS REQUERIDOS» (L086, sección
   de soportes) (MG-02). Medidos contra los 825 escritos guardados, solo marcan esos
   tres.
3. **El contrato sin la fecha del servicio** (L011): «EL CONTRATO ESTABLECE LA
   APLICACIÓN DE LA TARIFA INSTITUCIONAL PARA EL CUPS 883210» salió LISTO. En los 825
   escritos, el freno ampliado solo cambia en ese.
4. **Una errata**: «GLÓSAS» (L001; antes M142).

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_7.py`).
"""

from __future__ import annotations


import pytest

from app.services import glosa_service as gs
from app.services import palabras_mal_escritas as pm
from app.services.contrato_sin_fecha import afirmaciones_del_contrato
from app.services.few_shot_gold import donde_afirma_soportes
from app.services.glosa_ia_prompts import build_user_prompt
from app.services.normativa_completa import normas_relevantes_para_codigo
from tests.test_services.escritos_de_la_bateria_al_limite_7 import ESCRITOS
from tests.test_services.test_la_quinta_corrida_de_la_bateria_al_limite import (
    _CASOS,
    _LOS_QUINCE,
    _MOTIVO_COBRO_DOBLE,
    _MOTIVO_SIN_LA_FORMULA,
    _MOTIVO_SOPORTES,
    _correr,
    _oracion,
    _sin_el_ofrecimiento,
)
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import _secciones
from tests.el_analisis import fuente_del_analisis

_CITA_177 = "«LAS ENTIDADES PROMOTORAS DE SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN…»"
_REGIMEN = (
    "RÉGIMEN TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — ART. 1602 C.C. Y "
    "ART. 871 C.CO.)"
)


def _seccion(caso: str, codigo: str) -> str:
    return dict(_secciones(ESCRITOS[caso]))[codigo]


def _de_cantidades(caso: str) -> str:
    bloques = _secciones(ESCRITOS[caso])
    if len(bloques) == 1:
        return ESCRITOS[caso]
    return next(t for c, t in bloques if gs.es_causal_de_cantidades(c))


def _red(texto: str, codigo: str = "TA0801", glosa: str = "") -> str:
    return gs._neutralizar_art_177_relleno(texto, glosa or _CASOS["L009"]["glosa"], codigo)


# Glosas donde el art. 177 sí viene al caso para la red: la de cobertura y la de
# soportes, sin palabras de tarifa (la red mira también el texto de la glosa).
_GLOSA_DE_COBERTURA = "GLOSA CO0101 POR SERVICIO NO INCLUIDO EN EL PBS."
_GLOSA_DE_SOPORTES = "SO0101 - FALTA LA EPICRISIS DE LA ATENCIÓN."


# ═══════════════════════════════════════════════════════════════════════
#  1 · La red del art. 177 ya no deja el papel dañado
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejabaLaRedDel177:
    """Así salieron del PC: los rastros de la red, tal cual."""

    @pytest.mark.parametrize(
        ("caso", "codigo", "rastro"),
        [
            ("L009", "", "RECONOCE EL VALOR QUE CORRESPONDA A ESA DIFERENCIA., Y DE ACUERDO CON"),
            ("L089", "TA2301", "PERMITA A LA EPS MODIFICAR LA TARIFA., ASÍ COMO AL PRINCIPIO"),
            ("L087", "TA2301", "EN VIRTUD DE LA EL RÉGIMEN TARIFARIO"),
            ("L011", "", "EN VIRTUD DE «LAS ENTIDADES PROMOTORAS DE SALUD SON LAS ENTIDADES"),
            (
                "L088",
                "TA5701",
                "ART. 871 C.CO.), QUE RECONOCE LA OBLIGACIÓN DE LAS ENTIDADES PROMOTORAS",
            ),
        ],
    )
    def test_salieron_asi(self, caso, codigo, rastro):
        texto = _seccion(caso, codigo) if codigo else ESCRITOS[caso]
        assert rastro in texto, caso


class TestLaRedDel177CambiaLaReferenciaConSuCita:
    """Las mismas formas, como las escribió la IA antes de la red: ahora quedan limpias."""

    def test_l009_la_oracion_sigue(self):
        entrada = (
            "…ESA DIFERENCIA. EN VIRTUD DEL ARTÍCULO 177 DE LA LEY 100 DE 1993, "
            f"{_CITA_177}, Y DE ACUERDO CON EL CÓDIGO CIVIL ARTÍCULO 1602, «TODO CONTRATO "
            "LEGALMENTE CELEBRADO ES UNA LEY PARA LOS CONTRATANTES…». SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _red(entrada)
        assert f"ESA DIFERENCIA. EN VIRTUD DEL {_REGIMEN}, Y DE ACUERDO CON EL CÓDIGO" in salida
        assert "., Y" not in salida and "ENTIDADES PROMOTORAS" not in salida
        assert "«TODO CONTRATO LEGALMENTE CELEBRADO" in salida

    def test_l089_con_asi_como(self):
        entrada = (
            "…MODIFICAR LA TARIFA. CONFORME AL ARTÍCULO 177 DE LA LEY 100 DE 1993 "
            f"{_CITA_177}, ASÍ COMO AL PRINCIPIO DE BUENA FE CONTRACTUAL. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _red(entrada)
        assert f"LA TARIFA. CONFORME AL {_REGIMEN}, ASÍ COMO AL PRINCIPIO DE BUENA FE" in salida
        assert "., ASÍ" not in salida

    @pytest.mark.parametrize(
        ("delante", "queda"),
        [
            ("EN VIRTUD DE LA ART. 177", "EN VIRTUD DEL RÉGIMEN"),
            ("EN VIRTUD DEL ARTÍCULO 177", "EN VIRTUD DEL RÉGIMEN"),
            ("EN VIRTUD DE ART. 177", "EN VIRTUD DEL RÉGIMEN"),
            ("CONFORME AL ART. 177", "CONFORME AL RÉGIMEN"),
            ("CONFORME A LA ART. 177", "CONFORME AL RÉGIMEN"),
            ("SEGÚN EL ARTÍCULO 177", "SEGÚN EL RÉGIMEN"),
            ("Y ART. 177", "Y EL RÉGIMEN"),
        ],
    )
    def test_l087_el_articulo_que_pide_lo_de_delante(self, delante, queda):
        entrada = f"…LA REDUCCIÓN. {delante} DE LA LEY 100 DE 1993, LA TARIFA ES LA SOAT."
        salida = _red(entrada)
        assert queda in salida, salida
        assert "DE LA EL" not in salida and "DE EL" not in salida

    def test_l011_la_cita_antes_de_la_referencia(self):
        entrada = (
            f"…LO SUSTENTA. EN VIRTUD DE {_CITA_177}, ARTÍCULO 177 DE LA LEY 100 DE 1993, Y "
            "«TODO CONTRATO LEGALMENTE CELEBRADO ES UNA LEY PARA LOS CONTRATANTES…», CÓDIGO "
            "CIVIL ART. 1602, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _red(entrada)
        assert f"EN VIRTUD DEL {_REGIMEN}, Y «TODO CONTRATO" in salida
        assert "ENTIDADES PROMOTORAS" not in salida
        # La petición no se borra con la oración.
        assert salida.endswith("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")

    def test_m231_la_referencia_entre_parentesis(self):
        entrada = (
            f"EN VIRTUD DE {_CITA_177} (ARTÍCULO 177 DE LA LEY 100 DE 1993) Y «TODO "
            "CONTRATO…» (CÓDIGO CIVIL ART. 1602), SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        salida = _red(entrada)
        assert salida.startswith(f"EN VIRTUD DEL {_REGIMEN} Y «TODO CONTRATO…»")
        assert "ENTIDADES PROMOTORAS" not in salida

    def test_l088_lo_que_dice_el_177_sin_comillas(self):
        entrada = (
            "…LA TARIFA. EN VIRTUD DEL ARTÍCULO 177 DE LA LEY 100 DE 1993, QUE RECONOCE LA "
            "OBLIGACIÓN DE LAS ENTIDADES PROMOTORAS DE SALUD DE GARANTIZAR LA PRESTACIÓN DEL "
            "PLAN DE BENEFICIOS, Y DEL ARTÍCULO 1602 DEL CÓDIGO CIVIL, SE RECHAZA LA "
            "REINTERPRETACIÓN."
        )
        salida = _red(entrada)
        assert f"EN VIRTUD DEL {_REGIMEN}, Y DEL ARTÍCULO 1602 DEL CÓDIGO CIVIL" in salida
        assert "ENTIDADES PROMOTORAS" not in salida

    def test_la_oracion_con_verbo_se_sigue_quitando_entera(self):
        """GL-4958 (06-10-2026): «EL ARTÍCULO 177… DISPONE QUE «…».»"""
        entrada = (
            "…MANERA TAXATIVA. POR ÚLTIMO, EL ARTÍCULO 177 DE LA LEY 100 DE 1993 DISPONE QUE "
            f"{_CITA_177}. EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO."
        )
        assert (
            _red(entrada)
            == "…MANERA TAXATIVA. EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO."
        )

    def test_la_cita_de_otra_norma_no_se_quita_con_la_referencia(self):
        """Solo se quita la cita que es del art. 177: la del Código Civil, al lado, se queda."""
        entrada = (
            "SEGÚN EL ARTÍCULO 177 DE LA LEY 100 DE 1993 Y EL CÓDIGO CIVIL, «TODO CONTRATO "
            "LEGALMENTE CELEBRADO ES UNA LEY PARA LOS CONTRATANTES…», SE SOLICITA EL "
            "LEVANTAMIENTO."
        )
        salida = _red(entrada)
        assert "«TODO CONTRATO LEGALMENTE CELEBRADO" in salida
        assert f"SEGÚN EL {_REGIMEN} Y EL CÓDIGO CIVIL" in salida

    def test_donde_el_177_viene_al_caso_no_se_toca(self):
        entrada = f"CONFORME AL ARTÍCULO 177 DE LA LEY 100 DE 1993, {_CITA_177}, LA EPS DEBE PAGAR."
        assert _red(entrada, "CO0101", _GLOSA_DE_COBERTURA) == entrada
        assert _red(entrada, "SO0101", _GLOSA_DE_SOPORTES) == entrada


# ═══════════════════════════════════════════════════════════════════════
#  2 · A la glosa de tarifa ya no se le entrega el art. 177
# ═══════════════════════════════════════════════════════════════════════


class TestLaGlosaDeTarifaYaNoRecibeEl177:
    def test_la_lista_de_tarifa_ya_no_trae_la_ley_100(self):
        assert "LEY 100 DE 1993" not in normas_relevantes_para_codigo("TA0801")
        assert "CODIGO CIVIL - ARTICULO 1602" in normas_relevantes_para_codigo("TA0801")
        # La de autorizaciones la sigue trayendo (P-68 sigue abierta).
        assert "LEY 100 DE 1993" in normas_relevantes_para_codigo("AU0101")

    def test_el_material_de_la_glosa_de_tarifa_ya_no_la_trae(self):
        c = _CASOS["L011"]
        p = build_user_prompt(
            texto_glosa=c["glosa"], contexto_pdf="", codigo="TA0801", eps=c["eps"]
        )
        assert "Art. 177" not in p
        assert "ENTIDADES PROMOTORAS" not in p.upper()

    def test_la_red_lo_quita_en_la_glosa_de_tarifa(self):
        """Por eso no se entrega: en una glosa de tarifa el motor lo quita (R-08)."""
        sonda = "CONFORME AL ARTÍCULO 177 DE LA LEY 100 DE 1993."
        assert _red(sonda, "TA0801") != sonda
        assert _red(sonda, "SO0101", _GLOSA_DE_SOPORTES) == sonda

    def test_el_aviso_sin_contrato_solo_lo_ordena_si_la_red_no_lo_quita(self):
        """El aviso de aseguradora sin contrato se lo ordenaba siempre (M071 de la tanda 1
        de la masiva: «…AL CATÁLOGO INSTITUCIONAL., Y DE CONFORMIDAD CON EL CÓDIGO
        CIVIL…»). Ahora va con la misma condición que el aviso con contrato."""
        src = fuente_del_analisis()
        i = src.index("ALERTA CRÍTICA: ASEGURADORA SOAT")
        delante = src[max(0, i - 3000) : i]
        assert "_puntos_sin = [" in delante
        assert "if (_es_arl_caso or _el_177_se_queda)" in delante
        assert "if _sin_contrato_de_verdad:" in delante
        assert delante.index("_el_177_se_queda = (") < delante.index("if _sin_contrato_de_verdad:")


# ═══════════════════════════════════════════════════════════════════════
#  3 · Tres frenos que no vieron lo que debían
# ═══════════════════════════════════════════════════════════════════════


class TestTresFrenos:
    def test_l002_no_ha_sido_demostrado_como_duplicado(self):
        escrito = ESCRITOS["L002"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m and m.group(0) == "NO HA SIDO DEMOSTRADO COMO DUPLICADO"

    @pytest.mark.parametrize(
        "frase",
        [
            "EL SERVICIO NO HA SIDO DEMOSTRADO COMO DUPLICADO.",
            "EL ESTUDIO NO FUE PROBADO COMO REPETIDO EN LA CUENTA.",
            "LA ATENCIÓN NO ESTÁ ACREDITADA COMO DOBLE COBRO.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SI NO HA SIDO DEMOSTRADO COMO DUPLICADO, EL HOSPITAL APORTARÁ EL REGISTRO.",
            "EL INGRESO NO HA SIDO DEMOSTRADO COMO URGENCIA.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    def test_l099_dispone_de_la_lectura(self):
        m = donde_afirma_soportes(ESCRITOS["L099"])
        assert m and m.group(0) == "DISPONE DE LA LECTURA"

    def test_l086_cumplio_con_la_obligacion_de_presentar_los_documentos(self):
        m = donde_afirma_soportes(_seccion("L086", "SO0803"))
        assert m and m.group(0).startswith("CUMPLIDO CON LA OBLIGACIÓN DE PRESENTAR LOS DOCUM")

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL DISPONE DE LA LECTURA DEL ESTUDIO FIRMADA POR EL RADIÓLOGO.",
            "EL PRESTADOR DISPONE DE LA INTERPRETACIÓN DEL ESTUDIO.",
            "LA IPS CUMPLIÓ CON EL DEBER DE ALLEGAR LOS SOPORTES.",
        ],
    )
    def test_afirma_un_soporte(self, frase):
        assert donde_afirma_soportes(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA POR EL "
            "RADIOLOGO.",
            "LA NORMA DISPONE QUE LA LECTURA DEBE IR FIRMADA.",
            "SI EL HOSPITAL DISPONE DE LA LECTURA, LA REMITIRÁ.",
            "LA ENTIDAD NO HA CUMPLIDO CON LA OBLIGACIÓN DE PRESENTAR LOS SOPORTES DE LA GLOSA.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None, frase

    def test_l002_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"]])
        assert len(recibido) >= 2
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])

    def test_l099_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, _recibido = _correr(monkeypatch, "L099", [ESCRITOS["L099"]])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])

    def test_l086_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        partes = _secciones(ESCRITOS["L086"])
        secciones = {codigo: [texto] for codigo, texto in partes[1:]}
        r, _recibido = _correr(monkeypatch, "L086", [partes[0][1]], secciones=secciones)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  4 · El contrato sin la fecha del servicio (L011)
# ═══════════════════════════════════════════════════════════════════════


class TestElContratoSinLaFecha:
    def test_l011_ya_se_ve(self):
        frases = afirmaciones_del_contrato(ESCRITOS["L011"], eps=_CASOS["L011"]["eps"])
        assert any(
            "EL CONTRATO ESTABLECE LA APLICACIÓN DE LA TARIFA INSTITUCIONAL" in f for f in frases
        ), frases

    def test_la_aplicacion_de_otra_cosa_no(self):
        assert (
            afirmaciones_del_contrato(
                "EL CONTRATO ESTABLECE LA APLICACIÓN DE LAS NORMAS DE AUDITORÍA.", eps="COOSALUD"
            )
            == []
        )


# ═══════════════════════════════════════════════════════════════════════
#  5 · Una errata
# ═══════════════════════════════════════════════════════════════════════


class TestLaErrata:
    def test_glosas_con_tilde(self):
        assert "GLÓSAS" in ESCRITOS["L001"]
        texto, cambios = pm.corregir_palabras_mal_escritas(ESCRITOS["L001"])
        assert "MANUAL ÚNICO DE DEVOLUCIONES, GLOSAS Y RESPUESTAS" in texto
        assert cambios == [("GLÓSAS", "GLOSAS")]

    def test_entre_comillas_no_se_toca(self):
        texto = "LA NORMA DICE «GLÓSAS Y RESPUESTAS»."
        assert pm.corregir_palabras_mal_escritas(texto)[0] == texto


# ═══════════════════════════════════════════════════════════════════════
#  6 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaSeptimaCorrida:
    def test_los_quince_traen_la_formula(self):
        """La de antes del 26-11-2026, que ofrece reconocer el valor (P-251, MG-25): la
        nueva no la trae ninguno."""
        assert not any(gs.trae_la_formula_del_auditor(_de_cantidades(c)) for c in _LOS_QUINCE)
        assert [c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_de_cantidades(c))] == []

    # El L007 ya no: le atribuye a la Resolución 2284 «…Y RECHAZA LA MODIFICACIÓN
    # UNILATERAL DE VALORES SIN FUNDAMENTO», que su texto no dice, y desde la décima
    # corrida (17-11-2026) queda NO LISTO por la cita
    # (test_la_decima_corrida_de_la_bateria_al_limite.py).
    @pytest.mark.parametrize("caso", ["L004", "L006", "L008"])
    def test_los_que_salieron_bien_ahora_quedan_no_listo_por_el_ofrecimiento(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes; desde el 26-11-2026 la frena MG-25."""
        r, _recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["L004", "L006", "L008"])
    def test_con_la_oracion_nueva_siguen_sin_freno(self, monkeypatch, caso):
        escrito = _sin_el_ofrecimiento(ESCRITOS[caso], _oracion(caso))
        r, _recibido = _correr(monkeypatch, caso, [escrito])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert r.accion_ia == "REVISAR"

    def test_l005_la_carga_en_boca_del_57_ya_se_frena(self):
        """«…EL ARTÍCULO 57 DE LA LEY 1438/2011 REGULA EL TRÁMITE DE GLOSAS, REAFIRMANDO QUE
        LA ENTIDAD DEBE FUNDAR SU RECLAMO EN PRUEBAS CONCRETAS». La oración no nombra la
        diferencia, y el freno de la carga pedía que la nombrara (13-10-2026). Desde el
        17-11-2026 (novena corrida, L001, con las mismas palabras) cuenta igual: el
        reclamo de la entidad es la diferencia (`_LO_OBJETADO_NO_VALE`)."""
        frase = "REAFIRMANDO QUE LA ENTIDAD DEBE FUNDAR SU RECLAMO EN PRUEBAS CONCRETAS"
        assert frase in ESCRITOS["L005"]
        m = gs.donde_niega_la_diferencia(ESCRITOS["L005"])
        assert m and m.group(0) == "ENTIDAD DEBE FUNDAR SU RECLAMO EN PRUEBAS"

    def test_lo_que_sigue_sin_freno_l087_la_lectura_que_excede_los_requisitos(self):
        """En la sección de soportes del L087: «EL ESTUDIO RADIOLÓGICO FACTURADO INCLUYE SU
        INFORME DE INTERPRETACIÓN, POR LO QUE LA EXIGENCIA DE UNA “LECTURA DEL ESTUDIO
        FIRMADA POR EL RADIOLOGO” EXCEDE LOS REQUISITOS LEGALMENTE ESTABLECIDOS». El freno
        del soporte exigible solo mira la causal principal, y aquí la de soportes es la
        tercera."""
        so = _seccion("L087", "SO0803")
        assert "EXCEDE LOS REQUISITOS LEGALMENTE ESTABLECIDOS" in so
        assert donde_afirma_soportes(so) is None
