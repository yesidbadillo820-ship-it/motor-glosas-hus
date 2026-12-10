"""Batería b5dd0fd1 (14-10-2026), grupo «contrato»: el freno del contrato, el
analizador del motivo de la entidad y el párrafo de tarifa del motor.

Las glosas y los escritos son los de la batería (casos inventados, sin pacientes
reales). Lo que se arregló, en palabras del área de Cartera:

1. CON-01, CON-02 y H06 — el freno «el escrito dice que no hay contrato» se
   disparaba con frases que no niegan el contrato: el art. 168 de la Ley 100
   («SE PRESTA SIN CONTRATO NI ORDEN PREVIA», N12-3 de FOMAG) y «UN DESCUENTO
   SIN ACUERDO MUTUO» (N06-1 de FAMISANAR, que nombra el contrato dos veces).
   Las negaciones de verdad siguen frenando.
2. CON-03 y N06-A — el prompt le mandaba a la IA refutar como «descuento
   unilateral» el −5 % que pacta el propio contrato de FAMISANAR, y el cálculo
   de ejemplo le daba la frase «DESCUENTO UNILATERAL NO PACTADO». Ya no. Y el
   freno de la ficha marca el escrito que llama unilateral ese mismo −5 %.
3. CON-04 y N06-B — «SE RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE $ 660300»
   se leía como «la EPS reconoce solo $660300»: era lo objetado.
4. N06-C — lo facturado y lo reconocido de la incubadora son de UN día, y lo
   objetado de tres: la cuenta y el prompt lo dicen ahora.
5. N06-E — la limpieza del art. 177 se comía los puntos suspensivos de una cita
   aunque no hubiera ningún art. 177 que quitar.
6. N06-F — NO se toca: quitar del párrafo del motor «NO IDENTIFICA LA CLÁUSULA
   NI EL ANEXO» y el desglose es decisión de Yesid (revisión en contra del
   14-10, R-01). El párrafo sigue como en 13d9d10b mientras él decide.
7. H16 — a POSITIVA el aviso de aseguradora le ordenaba «NO HAY CONTRATO PACTADO,
   rige SOAT PLENO», teniendo el motor el contrato 525.
8. H17 (a) — sin fecha y en una causal que no toca el contrato, el recuadro del
   papel salía con la ficha del contrato vencido; con fecha sale vacío.
9. N10-C — a la Policía le llegaba el «régimen militar» por cuatro lados, y la
   cita pegada a la norma sin verbo («Y EL ARTÍCULO 2 DE LA LEY 1751 DE 2015,
   «…»,») no la marcaba nadie.
10. H06 (la cifra) — si el segundo intento le pidió a la IA el valor objetado y
    la respuesta final sigue sin él, el escrito sale con un aviso (desde la
    revisión en contra del 14-10, R-02, solo en ese caso: nunca en un texto fijo
    ni en una plantilla del banco).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.services.analizador_motivo_eps import (
    construir_bloque_motivo_eps,
    es_el_descuento_del_contrato,
    extraer_puntos_eps,
)
from app.services.glosa_ia_prompts import (
    NO_AFIRMAR_SIN_FECHA,
    build_user_prompt,
    get_contrato,
)
from app.services.glosa_service import (
    _con_las_unidades,
    _contradice_la_ficha_contractual,
    _neutralizar_art_177_relleno,
    _parrafo_tarifario_determinista,
)

RAIZ = Path(__file__).resolve().parents[2]
_CASOS = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
N05, N06, N07 = _CASOS["N05"]["glosa"], _CASOS["N06"]["glosa"], _CASOS["N07"]["glosa"]
N10, N11, N12 = _CASOS["N10"]["glosa"], _CASOS["N11"]["glosa"], _CASOS["N12"]["glosa"]
N15, N16 = _CASOS["N15"]["glosa"], _CASOS["N16"]["glosa"]
SERVICIO = date(2026, 9, 15)


def _famisanar():
    return get_contrato("FAMISANAR EPS", SERVICIO)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El freno del contrato ya no lee como negación lo que no lo es
# ═══════════════════════════════════════════════════════════════════════

# Frases reales de la batería (N12-3, N06-1) y el cierre que el propio prompt
# manda en una ratificación (glosa_ia_prompts, tono firme).
NO_NIEGAN = [
    "DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE 1993, QUE DISPONE QUE LA ATENCIÓN "
    "INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO NI ORDEN PREVIA.",
    "PRIMERO, LA EPS IMPONE UN DESCUENTO SIN ACUERDO MUTUO, CONFIGURANDO UN VICIO DE "
    "MODIFICACION UNILATERAL DEL CONTRATO.",
    "DE PERSISTIR LA RATIFICACIÓN SIN ACUERDO EN MESA DE CONCILIACIÓN, SE ACUDIRÁ A LA "
    "SUPERINTENDENCIA NACIONAL DE SALUD.",
    "LA TARIFA PACTADA NO PUEDE MODIFICARSE SIN ACUERDO MUTUO ENTRE LAS PARTES.",
    "NO EXISTE ACUERDO MODIFICATORIO QUE AUTORICE ESE VALOR.",
    "LA ATENCIÓN SE PRESTÓ SIN CONTRATO PREVIO NI AUTORIZACIÓN, COMO LO PERMITE LA NORMA.",
]
SI_NIEGAN = [
    "NO EXISTE CONTRATO PACTADO CON LA ENTIDAD.",
    "SIN CONTRATO PACTADO RIGE EL MANUAL.",
    "NO MEDIA ACUERDO SUSCRITO ENTRE LAS PARTES.",
    "SE PRESTÓ SIN CONTRATO NI ACUERDO DE TARIFAS, POR LO QUE RIGE EL SOAT.",
    "SIN CONTRATO NI TARIFA PACTADA, APLICA EL MANUAL SOAT.",
    "SE PRESTÓ SIN CONTRATO PREVIO CON LA ENTIDAD.",
    "NO EXISTE CONTRATO ENTRE LAS PARTES.",
    "NO EXISTE NINGÚN CONTRATO CON FOMAG.",
    "SE ATENDIÓ SIN ACUERDO DE VOLUNTADES.",
    "NO EXISTE ACUERDO ENTRE LAS PARTES SOBRE LA TARIFA.",
    "SE FACTURÓ SIN ACUERDO TARIFARIO.",
]


class TestElFrenoDelContrato:
    @pytest.mark.parametrize("frase", NO_NIEGAN)
    def test_no_marca_lo_que_no_niega_el_contrato(self, frase):
        for ficha in (_famisanar(), get_contrato("FOMAG", SERVICIO)):
            assert _contradice_la_ficha_contractual(frase, ficha) == []

    @pytest.mark.parametrize("frase", SI_NIEGAN)
    def test_sigue_marcando_la_negacion_de_verdad(self, frase):
        hallazgos = _contradice_la_ficha_contractual(frase, _famisanar())
        assert any("no hay contrato pactado" in h for h in hallazgos), frase

    def test_la_frase_real_de_n12_3_ya_no_frena(self):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN PREVIA REQUERIDA, "
            "DADO QUE EL PACIENTE INGRESÓ POR URGENCIAS CON TRIAGE II. DE ACUERDO CON EL "
            "ARTÍCULO 168 DE LA LEY 100 DE 1993, QUE DISPONE QUE LA ATENCIÓN INICIAL DE "
            "URGENCIAS SE PRESTA SIN CONTRATO NI ORDEN PREVIA; SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA."
        )
        assert _contradice_la_ficha_contractual(escrito, get_contrato("FOMAG", SERVICIO)) == []


# ═══════════════════════════════════════════════════════════════════════
#  2 · El −5 % del contrato no es un descuento unilateral
# ═══════════════════════════════════════════════════════════════════════


class TestElDescuentoDelContrato:
    def test_el_menos_5_de_famisanar_es_el_del_contrato(self):
        fam = _famisanar()
        assert es_el_descuento_del_contrato("-5%", fam)
        assert es_el_descuento_del_contrato("FACTOR 0.95", fam)
        assert es_el_descuento_del_contrato("TARIFA UVB", fam)
        assert not es_el_descuento_del_contrato("-20%", fam)
        assert not es_el_descuento_del_contrato("-5%", None)

    def test_el_bloque_de_n06_no_manda_refutarlo_como_unilateral(self):
        bloque = construir_bloque_motivo_eps(N06, contrato_que_rige=_famisanar())
        assert "descuento unilateral (" not in bloque
        assert "La EPS aplica un descuento unilateral" not in bloque
        assert "es lo que pacta el contrato del BLOQUE 1" in bloque
        assert "no lo llames descuento unilateral ni no pactado" in bloque

    def test_sin_contrato_que_rija_el_punto_sigue_como_antes(self):
        """Sin la ficha (contrato que no rige o causal que no lo toca), como hoy."""
        assert "La EPS aplica un descuento unilateral" in construir_bloque_motivo_eps(N06)

    def test_otro_porcentaje_sigue_siendo_un_punto_a_refutar(self):
        glosa = N06.replace("+ -5%", "+ -20%")
        bloque = construir_bloque_motivo_eps(glosa, contrato_que_rige=_famisanar())
        assert 'La EPS aplica un descuento unilateral ("-20%")' in bloque

    def _calculo(self, glosa: str) -> str:
        prompt = build_user_prompt(
            glosa, "", "TA5801", "FAMISANAR EPS", valor_objetado="$ 660.300", fecha_hecho=SERVICIO
        )
        i = prompt.index("[CÁLCULO TARIFARIO OPCIONAL")
        return prompt[i : i + 800]

    def test_el_calculo_de_ejemplo_no_lo_llama_unilateral(self):
        calculo = self._calculo(N06)
        assert "DESCUENTO UNILATERAL NO PACTADO" not in calculo
        assert "no lo llames descuento unilateral" in calculo

    def test_el_calculo_de_ejemplo_no_propone_soat_pleno(self):
        """El freno de la ficha deja NO LISTO todo «SOAT PLENO» con pacto vigente:
        el ejemplo no puede proponer esa frase."""
        assert "SOAT PLENO" not in self._calculo(N06)

    def test_con_otro_porcentaje_el_calculo_sigue_igual(self):
        assert "DESCUENTO UNILATERAL NO PACTADO" in self._calculo(N06.replace("+ -5%", "+ -20%"))


class TestElFrenoDelDescuentoPactado:
    def test_marca_el_menos_5_llamado_unilateral(self):
        """N06-2 y N06-3 salieron LISTO con esta frase."""
        escrito = (
            "SEGUNDO, LA EPS APLICA UN DESCUENTO UNILATERAL DEL -5% SIN FUNDAMENTO "
            "CONTRACTUAL, CONFIGURANDO UN VICIO DE MODIFICACION UNILATERAL DEL CONTRATO."
        )
        hallazgos = _contradice_la_ficha_contractual(escrito, _famisanar())
        assert any("llama unilateral o no pactado el descuento del 5 %" in h for h in hallazgos)

    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 5% ADICIONAL AL PACTADO.",
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 20% SOBRE LA TARIFA.",
            "EL DESCUENTO DEL 5% PACTADO EN EL CONTRATO SE RESPETÓ.",
            "CUALQUIER DESCUENTO ADICIONAL RESULTA IMPROCEDENTE.",
        ],
    )
    def test_no_marca_cuando_el_escrito_puede_tener_razon(self, frase):
        assert _contradice_la_ficha_contractual(frase, _famisanar()) == []

    def test_los_papeles_reales_de_la_549506_lo_tenian(self):
        """Caso real: dos conceptos de FAMISANAR del juego dorado (c17 y c22) lo dicen."""
        papeles = {
            p["id"]: p["texto"]
            for p in json.loads(
                (RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8")
            )["papeles_reales"]
        }
        for clave in ("real_549506_c17_TA0201_890602", "real_549506_c22_TA5801_120B01"):
            hallazgos = _contradice_la_ficha_contractual(papeles[clave], _famisanar())
            assert any("llama unilateral" in h for h in hallazgos), clave


# ═══════════════════════════════════════════════════════════════════════
#  3 · «SE RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE $…» no es lo reconocido
# ═══════════════════════════════════════════════════════════════════════


class TestLoReconocido:
    @pytest.mark.parametrize("glosa", [N05, N06, N07])
    def test_lo_objetado_no_se_lee_como_reconocido(self, glosa):
        assert extraer_puntos_eps(glosa)["valor_reconocido"] is None
        assert "reconoce solo" not in construir_bloque_motivo_eps(glosa)

    def test_el_texto_del_excel_de_famisanar_tampoco(self):
        from app.services.reglas_casos_fno import limpiar_ruido_glosa

        obs = (
            "SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO A TARIFA CONTRATADA CON "
            "EPS FAMISANAR PARA EL SERVICIO TRANSAMINASA   CÓDIGO   903867 SE RECONOCE LO "
            "AUTORIZADO; SE OBJETA DIFERENCIA DE    $ 207100   DE   1   UNIDAD(ES)"
        )
        assert extraer_puntos_eps(limpiar_ruido_glosa(obs))["valor_reconocido"] is None

    @pytest.mark.parametrize(
        "texto,esperado",
        [
            (N16, "$45.000"),
            ("SE RECONOCE LA TARIFA POR VALOR DE $45.411.", "$45.411"),
            ("SE RECONOCE $50.000 POR EL SERVICIO FACTURADO", "$50.000"),
        ],
    )
    def test_lo_que_si_reconoce_sigue_saliendo(self, texto, esperado):
        assert extraer_puntos_eps(texto)["valor_reconocido"] == esperado


# ═══════════════════════════════════════════════════════════════════════
#  4 · El valor de un día no es el total de tres
# ═══════════════════════════════════════════════════════════════════════


def _info_incubadora(**cambios) -> dict:
    """La fila del anexo de FAMISANAR para el 120B01, como la tiene el PC."""
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 500000.0,
        "valor_reconocido": 279900.0,
        "valor_pactado_calc": 534000.0,
        "tarifa": {
            "codigo_cups": "120B01",
            "descripcion": "INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL",
            "contrato_numero": "S-13-1-03-1-04958",
            "valor_pactado": 534000.0,
            "tipo_tarifa": "VALOR_FIJO",
            "fuente_archivo": "anexo_famisanar.xlsx",
            "vigencia_desde": "2026-01-01",
            "vigencia_hasta": "2026-12-31",
            "modalidad": "SERVICIOS",
        },
        "recomendacion": {"titulo": "Defender"},
    }
    info.update(cambios)
    return info


class TestLasUnidades:
    def test_n06_es_por_unidad_y_son_tres(self):
        info = _con_las_unidades(_info_incubadora(), N06.upper(), "$ 660.300")
        assert info["facturado_es_unitario"] is True
        assert info["reconocido_es_unitario"] is True
        assert info["unidades"] == 3

    def test_si_la_cuenta_no_cierra_no_se_escriben_las_unidades(self):
        info = _con_las_unidades(_info_incubadora(), N06.upper(), "$ 600.000")
        assert info["facturado_es_unitario"] is True
        assert info["unidades"] == 0

    def test_un_total_no_se_llama_unitario(self):
        glosa = "TA0201 - VALOR TOTAL FACTURADO $ 1.500.000 - DE 3 UNIDAD(ES) - VALOR OBJETADO: $ 660.300"
        info = _con_las_unidades(_info_incubadora(), glosa, "$ 660.300")
        assert info["facturado_es_unitario"] is False
        assert info["unidades"] == 0

    def _cuenta(self, info):
        from app.services.generador.tarifas import cuenta_de_tarifa

        return cuenta_de_tarifa(
            info,
            "TA5801",
            eps="FAMISANAR EPS",
            fecha_servicio=SERVICIO,
            valor_objetado="$ 660.300",
        )

    def test_la_cuenta_dice_unitario_y_las_tres_unidades(self):
        info = _con_las_unidades(_info_incubadora(), N06.upper(), "$ 660.300")
        texto = self._cuenta(info).texto()
        assert "EL VALOR UNITARIO FACTURADO, $ 500.000, ES INFERIOR AL PACTADO." in texto
        assert "LA ENTIDAD RECONOCIÓ UN VALOR UNITARIO DE $ 279.900, $ 254.100 POR DEBAJO" in texto
        assert "LO OBJETADO CORRESPONDE A 3 UNIDADES." in texto
        assert "1.500.000" not in texto, "los totales no se escriben"

    def test_sin_el_dato_la_cuenta_sigue_igual(self):
        texto = self._cuenta(_info_incubadora()).texto()
        assert "EL VALOR FACTURADO, $ 500.000, ES INFERIOR AL PACTADO." in texto
        assert "LA ENTIDAD RECONOCIÓ $ 279.900," in texto
        assert "UNIDADES" not in texto

    def test_el_bloque_1_lo_dice(self):
        prompt = build_user_prompt(
            N06,
            "",
            "TA5801",
            "FAMISANAR EPS",
            valor_objetado="$ 660.300",
            valor_facturado="$500.000",
            fecha_hecho=SERVICIO,
            facturado_es_unitario=True,
            unidades=3,
        )
        assert (
            "• Valor facturado   : $500.000 (valor de UNA unidad; lo objetado es por 3 unidades"
            in prompt
        )

    def test_sin_el_dato_el_bloque_1_sigue_igual(self):
        prompt = build_user_prompt(
            N06,
            "",
            "TA5801",
            "FAMISANAR EPS",
            valor_objetado="$ 660.300",
            valor_facturado="$500.000",
            fecha_hecho=SERVICIO,
        )
        assert "• Valor facturado   : $500.000\n" in prompt


# ═══════════════════════════════════════════════════════════════════════
#  5 · Los puntos suspensivos de una cita no se tocan
# ═══════════════════════════════════════════════════════════════════════


class TestLosPuntosSuspensivos:
    CITA = (
        "LA CLÁUSULA DICE: «LOS SERVICIOS SE LIQUIDAN ...» (CLÁUSULA ANEXO TARIFARIO 2026). "
        "ASIMISMO, EL ARTÍCULO 871 DEL CÓDIGO DE COMERCIO OBLIGA A LA BUENA FE."
    )

    def test_sin_art_177_el_texto_no_cambia(self):
        assert _neutralizar_art_177_relleno(self.CITA, N06, "TA5801") == self.CITA

    def test_pasarlo_dos_veces_da_lo_mismo(self):
        una = _neutralizar_art_177_relleno(self.CITA, N06, "TA5801")
        assert _neutralizar_art_177_relleno(una, N06, "TA5801") == una

    def test_el_art_177_de_relleno_se_sigue_quitando(self):
        texto = (
            "EL VALOR SE AJUSTA AL CONTRATO. CONFORME AL ARTÍCULO 177 DE LA LEY 100 DE 1993, "
            "LAS EPS DEBEN MOVILIZAR RECURSOS DEL POS. SE SOLICITA EL LEVANTAMIENTO."
        )
        nuevo = _neutralizar_art_177_relleno(texto, N06, "TA5801")
        assert "177" not in nuevo
        assert "SE SOLICITA EL LEVANTAMIENTO" in nuevo


# ═══════════════════════════════════════════════════════════════════════
#  6 · No pedirle a la entidad lo que la glosa ya dice
# ═══════════════════════════════════════════════════════════════════════


def _parrafo(glosa, codigo="TA5801", valor="$ 660.300"):
    return _parrafo_tarifario_determinista(
        glosa,
        _famisanar(),
        valor,
        eps="FAMISANAR EPS",
        fecha_hecho=SERVICIO,
        codigo=codigo,
    )


class TestElParrafoDelMotor:
    # 14-10-2026 (revisión en contra, R-01): aquí se fijaba que, con la glosa de
    # FAMISANAR, el párrafo ya no decía «NO IDENTIFICA LA CLÁUSULA» ni pedía el
    # desglose. Eso quita argumentos jurídicos de un texto fijo que va al papel, y
    # es decisión de Yesid (N06-F, dec=True; precedente P-53). Ahora se fija lo
    # contrario: el párrafo sigue como en 13d9d10b mientras él decide.
    # 09-12-2026 (P-59, G-73): Yesid decidió «Quitar esas dos frases cuando la glosa
    # trae su liquidación: dicen algo que no es cierto. La de pacta sunt servanda se
    # queda». N05, N06 y N07 la traen.
    @pytest.mark.parametrize("glosa", [N05, N06, N07])
    def test_con_la_liquidacion_de_la_glosa_no_se_le_pide(self, glosa):
        p = _parrafo(glosa)
        assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" not in p
        assert "DESGLOSE ARITMÉTICO" not in p
        assert "PACTA SUNT SERVANDA" in p
        assert "ACUERDO MODIFICATORIO" in p

    def test_sin_esos_datos_se_sigue_pidiendo(self):
        glosa = "TA0801 - MAYOR VALOR COBRADO FRENTE A LA TARIFA PACTADA - VALOR OBJETADO: $ 45.600"
        p = _parrafo(glosa, codigo="TA0801", valor="$ 45.600")
        assert "NO IDENTIFICA LA CLÁUSULA" in p
        assert "DESGLOSE ARITMÉTICO" in p


# ═══════════════════════════════════════════════════════════════════════
#  7 · La Policía no es el régimen militar, y la cita sin verbo se marca
# ═══════════════════════════════════════════════════════════════════════


class TestLaPolicia:
    def test_el_agente_juridico_nombra_el_sistema_de_las_dos_fuerzas(self):
        from app.services.multi_agente import orquestar_dictamen

        bloque = orquestar_dictamen("CO0801", "POLICIA NACIONAL", texto_glosa=N10)
        assert "Subsistema de Salud de las Fuerzas Militares)" not in bloque
        assert "Policía Nacional, SSMP" in bloque
        assert "(CSSMP)" in bloque

    def test_el_perfil_no_es_militar(self):
        from app.services.perfil_eps import bloque_perfil_para_prompt

        assert "militar" not in bloque_perfil_para_prompt("POLICIA NACIONAL").lower()

    def test_el_bloque_del_regimen_no_dice_ffmm(self):
        from app.services.glosa_ia_prompts import REGIMEN_ESPECIAL

        texto = REGIMEN_ESPECIAL["POLICIA NACIONAL"]
        assert "CSSFFMM" not in texto
        assert "Consejo Superior de Salud FF.MM." not in texto

    def test_la_linea_del_dispensario_solo_va_al_dispensario(self):
        from app.services.contexto_contractual_enriquecido import _regimen_especial_texto

        assert "Subsistema de Salud Militar" not in _regimen_especial_texto("POLICIA NACIONAL", {})
        assert "Subsistema de Salud Militar" in _regimen_especial_texto("DISPENSARIO MEDICO", {})


class TestLaCitaSinVerbo:
    def test_n10_3_se_marca(self):
        from app.services.quality_gate.post_validator import check_cita_sin_verbo

        texto = (
            "LA RESOLUCIÓN 2284/2023 EXIGE PRUEBA DE EXCLUSIÓN DE COBERTURA, Y EL ARTÍCULO 2 DE "
            "LA LEY 1751 DE 2015, «EL DERECHO FUNDAMENTAL A LA SALUD ES AUTÓNOMO E "
            "IRRENUNCIABLE», LA NEGATIVA ES IMPROCEDENTE."
        )
        r = check_cita_sin_verbo(texto)
        assert not r.ok and r.severidad == "WARN"

    @pytest.mark.parametrize(
        "texto",
        [
            "SEGÚN EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, «EL DERECHO ES AUTÓNOMO», SE PIDE.",
            "EN VIRTUD DE LO ESTABLECIDO POR EL ARTÍCULO 5 DE LA RESOLUCIÓN 2284 DE 2023, "
            "“LAS GLOSAS SON TAXATIVAS”, SE PIDE.",
            "Y EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, «EL DERECHO ES AUTÓNOMO», ESTABLECE ESO.",
        ],
    )
    def test_con_verbo_no_se_marca(self, texto):
        from app.services.quality_gate.post_validator import check_cita_sin_verbo

        assert check_cita_sin_verbo(texto).ok

    def test_va_en_el_post_validador_y_no_bloquea(self):
        from app.services.quality_gate.post_validator import post_validar_dictamen

        r = post_validar_dictamen(
            "Y EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, «EL DERECHO ES AUTÓNOMO», LA NEGATIVA "
            "ES IMPROCEDENTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            texto_glosa_input=N10,
        )
        assert "cita_sin_verbo" in r.checks
        assert r.checks["cita_sin_verbo"].severidad == "WARN"


# ═══════════════════════════════════════════════════════════════════════
#  8 · De punta a punta, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, eps, glosa, escrito, fecha=None, info_tarifa=None, contrato=""):
    """El motor completo con la IA simulada: devuelve (resultado, [(system, user)])."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    # 11-11-2026: `fecha` es la del servicio, y esa sale del RIPS del expediente
    # (P-45, Yesid, 28-10-2026: la de radicación no vale como fecha del servicio).
    from tests.test_services.rips_de_prueba import rips_de

    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips_de(fecha))
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return (f"<paciente>N/A</paciente>{contrato}<argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        fecha_radicacion=fecha,
    )
    res = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, info_tarifa=info_tarifa
    )
    return res, llamadas


ESCRITO_N12_3 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN PREVIA REQUERIDA, DADO QUE "
    "EL PACIENTE INGRESÓ POR URGENCIAS CON TRIAGE II Y SE REALIZÓ UN ELECTROCARDIOGRAMA DE "
    "RITMO O DE SUPERFICIE CUPS 895100. DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE 1993, "
    "QUE DISPONE QUE LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO NI ORDEN PREVIA, "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


@pytest.mark.asyncio
async def test_n12_3_sale_listo_y_con_el_aviso_de_la_cifra(monkeypatch):
    res, _ = await _analizar(monkeypatch, "FOMAG", N12, ESCRITO_N12_3, fecha=SERVICIO)
    assert "El escrito contradice el contrato que el motor tiene cargado" not in (
        res.motivos_bloqueo or []
    )
    # H06: el escrito no trae los $ 38.200; es un aviso, no un NO LISTO.
    assert any("no dice el valor objetado" in c for c in res.correcciones or [])


@pytest.mark.asyncio
async def test_con_la_cifra_no_hay_aviso(monkeypatch):
    escrito = ESCRITO_N12_3.replace("CUPS 895100.", "CUPS 895100, POR VALOR OBJETADO DE $ 38.200.")
    res, _ = await _analizar(monkeypatch, "FOMAG", N12, escrito, fecha=SERVICIO)
    assert not any("no dice el valor objetado" in c for c in res.correcciones or [])


@pytest.mark.asyncio
async def test_en_otra_causal_el_recuadro_no_habla_de_la_glosa_de_tarifa(monkeypatch):
    """Un AU que sí niega el contrato sigue NO LISTO, sin «En una glosa de tarifa…»."""
    escrito = ESCRITO_N12_3.replace(
        "SE SOLICITA EL LEVANTAMIENTO",
        "NO EXISTE CONTRATO ENTRE FOMAG Y LA ESE HUS. SE SOLICITA EL LEVANTAMIENTO",
    )
    res, _ = await _analizar(monkeypatch, "FOMAG", N12, escrito, fecha=SERVICIO)
    assert "El escrito contradice el contrato que el motor tiene cargado" in (
        res.motivos_bloqueo or []
    )
    assert "En una glosa de tarifa, eso es concederle" not in (res.dictamen or "")


@pytest.mark.asyncio
async def test_n06_el_prompt_y_el_papel(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR FAMISANAR "
        "EPS, POR VALOR OBJETADO DE $ 660.300. EL VALOR UNITARIO FACTURADO ES INFERIOR AL "
        "PACTADO EN EL CONTRATO S-13-1-03-1-04958. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    res, llamadas = await _analizar(
        monkeypatch,
        "FAMISANAR EPS",
        N06,
        escrito,
        fecha=SERVICIO,
        info_tarifa=_info_incubadora(),
    )
    user = llamadas[0][1]
    # CON-03 / N06-A
    assert "La EPS aplica un descuento unilateral" not in user
    assert "es lo que pacta el contrato del BLOQUE 1" in user
    assert "DESCUENTO UNILATERAL NO PACTADO" not in user
    # CON-04 / N06-B
    assert "reconoce solo" not in user
    # N06-C
    assert "(valor de UNA unidad; lo objetado es por 3 unidades" in user
    assert "Valor facturado HUS: $500,000 (valor UNITARIO)" in user
    assert "Unidades objetadas: 3" in user
    papel = res.dictamen or ""
    assert "EL VALOR UNITARIO FACTURADO, $ 500.000" in papel
    assert "LO OBJETADO CORRESPONDE A 3 UNIDADES." in papel
    # N06-F (R-01, 14-10-2026): sin decisión de Yesid el párrafo no cambia.
    # P-59 (09-12-2026): la N06 trae su liquidación; esas dos frases ya no salen.
    assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" not in papel
    assert "DESGLOSE ARITMÉTICO" not in papel


@pytest.mark.asyncio
async def test_h16_a_positiva_no_se_le_ordena_negar_su_contrato(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, POR VALOR OBJETADO DE "
        "$ 36.400. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    _, llamadas = await _analizar(monkeypatch, "POSITIVA", N11, escrito)
    system = llamadas[0][0]
    assert "ASEGURADORA SOAT / ARL / PÓLIZA" in system
    assert "NO HAY CONTRATO PACTADO, por lo que rige" not in system
    # El marco de riesgos laborales no se pierde.
    assert "Decreto-Ley 1295/1994" in system


@pytest.mark.asyncio
async def test_h16_sin_ningun_contrato_el_aviso_sigue(monkeypatch):
    # 14-10-2026 (revisión en contra, R-08): esta prueba usaba a COMPAÑÍA MUNDIAL
    # DE SEGUROS como aseguradora sin contrato, y la malla le tiene SOAT UVB −3 %:
    # dejaba como correcto ordenar «NO HAY CONTRATO PACTADO» a una entidad con
    # contrato. Ahora es SEGUROS DEL ESTADO, que de verdad no tiene uno en la malla.
    glosa = (
        "U220154 - SEGUROS DEL ESTADO S.A. SOAT UVB. Diferencia tarifaria en "
        "atención inicial de urgencias por accidente de tránsito. Valor objetado: $ 120.000"
    )
    assert get_contrato("SEGUROS DEL ESTADO", SERVICIO)["numero"] == "SIN CONTRATO PACTADO"
    escrito = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    _, llamadas = await _analizar(monkeypatch, "SEGUROS DEL ESTADO", glosa, escrito)
    assert "NO HAY CONTRATO PACTADO, por lo que rige" in llamadas[0][0]


@pytest.mark.asyncio
async def test_h17_sin_fecha_y_fuera_del_contrato_el_recuadro_queda_vacio(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, POR VALOR OBJETADO DE "
        "$ 52.000. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    # La IA devuelve la marca que le daba el prompt viejo: no puede llegar al papel.
    marca = f"<contrato>{NO_AFIRMAR_SIN_FECHA}</contrato><tarifa>{NO_AFIRMAR_SIN_FECHA}</tarifa>"
    res, llamadas = await _analizar(monkeypatch, "COMPENSAR", N15, escrito, contrato=marca)
    assert "NO APLICA A ESTA CAUSAL" in llamadas[0][1]
    # El papel que se radica: sin los recuadros de trabajo (el aviso «FALTA LA FECHA
    # DEL SERVICIO» sí nombra la ficha, y se queda en la pantalla del auditor).
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    papel = quitar_cuadros_de_trabajo(res.dictamen or "")
    assert "VIGENCIA TERMINADA" not in papel
    assert "SOAT PLENO" not in papel
    assert NO_AFIRMAR_SIN_FECHA not in papel
