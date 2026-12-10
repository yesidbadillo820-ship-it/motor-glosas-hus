"""Lo que el propio motor le decía mal a la IA sobre las normas (batería 9c39ebc3, 13-10-2026).

La batería de la IA del 13-10 (`BATERIA_IA_20261013_b2.xlsx`, 78 escritos) mostró
que varios textos fijos del motor le describían a la IA normas que chocan con el
resto del prompt o que no son ciertas, y la IA los copiaba en el escrito:

  BA-01 / BB-10 (N08, N09, N12, N13, N14, N17…): el agente jurídico ponía en TODA
      glosa «Ley 1438/2011 Art. 56 y 57 (plazos EPS/IPS para glosas y
      conciliación)». N09-2: «LEY 1438 DE 2011 EN SUS ARTÍCULOS 56 Y 57, QUE
      ESTABLECEN LOS PLAZOS Y PROCEDIMIENTOS PARA LA RESPUESTA A GLOSAS». El art.
      56 es de PAGOS; el del trámite de glosas es el 57, y solo se cita si el
      plazo es el argumento (regla 8.quaterdecies del system prompt).
  BA-12 / BB-10 (N08-1, N08-3, N13-1, N23-3, N24…): «Resolución 1995 de 1999 Art.
      3 (historia clínica como documento de plena prueba médico-legal)». N08-3:
      «DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL». Ni el art. 1 ni el 3 dicen eso, y
      la regla 8.quaterdecies dice «La historia clínica NO se califica de prueba
      plena». El SYSTEM_BASE decía lo mismo: «único instrumento de plena prueba».
  BA-12 / CIT-10 (todos los prompts): «Cerrar con el párrafo estándar de plazo
      Art. 57 Ley 1438 + silencio favorable», con los correos de Cartera, en
      toda glosa. Va contra las decisiones de Yesid (05-10: la frase del silencio
      es «se acudirá a la conciliación y, de ser necesario, a la
      Superintendencia»; 09-10: el silencio positivo se borra) y contra el P4 del
      encabezado de Groq: sin plazos ni correos, salvo glosa ratificada o
      extemporánea.
  BA-17 (N10, Policía): «OBLIGACIÓN: Citar Decreto 1795/2000 + Acuerdo 002/2001
      CSSFFMM», normas de las que el motor no tiene el texto. N10-1: «EL ACUERDO
      002/2001 DEL CONSEJO SUPERIOR DE SALUD CONFIRMA LA INCLUSIÓN DE RESONANCIAS
      MAGNÉTICAS». El FOMAG y el PPL tenían la misma obligación.
  BB-9 (N15, N18, N19, N23, N24…): el único artículo literal de la Res. 2284 de
      2023 es el 5 (auditoría previa para radicar), y se le ofrecía a toda glosa
      SO/FA. N24-1: «ART. 5 DE LA RESOLUCIÓN 2284 DE 2023, QUE DISPONE QUE LOS
      SOPORTES EXIGIBLES SON LOS SEÑALADOS EN EL MANUAL ÚNICO».

Lo que se espera: esos textos ya no salen, y lo que sí venía al caso (el plazo en
una ratificada o una extemporánea, el art. 5 cuando la glosa habla de radicación,
las normas del régimen como marco) sigue llegando. Las glosas son las de la
batería (`tools/bateria_ia_casos_2.json`), sin pacientes.
"""

from __future__ import annotations

import re

import pytest

from app.services.glosa_ia_prompts import (
    REGIMEN_ESPECIAL,
    SYSTEM_BASE,
    _articulos_fuera_de_tema,
    build_user_prompt,
    get_system_prompt,
)
from app.services.multi_agente import agente_conciliador, agente_juridico, orquestar_dictamen
from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

# ── Las glosas de la batería ─────────────────────────────────────────────
GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
GLOSA_N10 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO "
    "EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.000"
)
GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 286.000"
)
GLOSA_N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $1,234,500.00"
)
GLOSA_N18 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
GLOSA_N23 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
)
# Controles: glosas que SÍ hablan de lo que dice el art. 5 de la Res. 2284.
GLOSA_RADICACION = (
    "SO0201 - SE DEVUELVE LA CUENTA: PARA RADICAR LA FACTURA DEBE SURTIR ANTES LA AUDITORIA "
    "PREVIA DE LA ENTIDAD - CUPS 890202 - Valor objetado: $ 66.000"
)
GLOSA_MALLA = (
    "FA0301 - LA FACTURA NO SUPERO LA MALLA VALIDADORA DE LA ENTIDAD - CUPS 890202 - "
    "Valor objetado: $ 66.000"
)

_ART_5_2284 = "Art. 5 Resolución 2284 de 2023"


def _bloque_literal(prompt: str) -> str:
    """El bloque «[NORMATIVA CON TEXTO LITERAL…]» del prompt, hasta la línea en blanco."""
    i = prompt.find("[NORMATIVA CON TEXTO LITERAL")
    if i < 0:
        return ""
    fin = prompt.find("\n\n", i)
    return prompt[i : fin if fin > 0 else len(prompt)]


def _bloque_multiagente(prompt: str) -> str:
    """El bloque del orquestador multi-agente que el motor pega al user prompt."""
    i = prompt.find("═══ BLOQUE MULTI-AGENTE")
    assert i >= 0, "el prompt no trae el bloque multi-agente"
    fin = prompt.find("═══════════════════════════════════════════", i + 10)
    return prompt[i : fin if fin > 0 else len(prompt)]


# ── BA-01 / CIT-10 / BB-10: la Ley 1438 ya no va en toda glosa ───────────
_LEY_1438_PARA_GLOSAS = re.compile(
    r"ART\.?\s*56\s*Y\s*57|PLAZOS\s+EPS/IPS\s+PARA\s+GLOSAS", re.IGNORECASE
)


class TestLaLey1438YaNoVaEnTodaGlosa:
    @pytest.mark.parametrize(
        "codigo, eps, glosa",
        [
            ("SO0801", "NUEVA EPS", GLOSA_N08),
            ("TA0801", "COMPENSAR", GLOSA_N17),
            ("CO0801", "POLICIA NACIONAL", GLOSA_N10),
            ("FA0201", "FAMISANAR EPS", GLOSA_N18),
        ],
    )
    def test_el_agente_juridico_no_la_pone(self, codigo, eps, glosa):
        jur = agente_juridico(codigo, eps, "INICIAL", glosa)
        todo = " | ".join(jur["normas_primarias"] + jur["normas_secundarias"])
        assert not _LEY_1438_PARA_GLOSAS.search(todo), todo
        assert "Art. 56" not in todo, todo

    def test_el_bloque_ya_no_la_trae(self):
        bloque = orquestar_dictamen(
            codigo_glosa="SO0801", eps="NUEVA EPS", etapa="INICIAL", texto_glosa=GLOSA_N08
        )
        assert not _LEY_1438_PARA_GLOSAS.search(bloque), bloque

    def test_el_manual_unico_sigue_en_la_base_comun(self):
        """Control: lo otro de la base común se queda.

        14-10-2026 (batería b5dd0fd1, H03): sigue en toda causal, pero ya no
        entre las PRIMARIAS («citar explícitamente») sino en el marco, que se
        nombra sin atribuirle contenido. Esta prueba exigía la orden de citarla,
        y esa orden era la que hacía que la IA le inventara el contenido.
        """
        for codigo in ("SO0801", "TA0801", "CO0801"):
            jur = agente_juridico(codigo, "NUEVA EPS", "INICIAL")
            assert any("2284" in n for n in jur["marco"]), codigo
            assert not any("2284" in n for n in jur["normas_primarias"]), codigo


# ── BA-12 / BB-10: la historia clínica no es «plena prueba» ──────────────
class TestLaHistoriaClinicaNoEsPlenaPrueba:
    def test_el_agente_juridico_de_soportes(self):
        # 09-12-2026 (P-61, G-73): la N08 pide la orden médica y el resultado, y ya no
        # recibe ninguna norma (decisión de Yesid; la cubre
        # test_la_glosa_que_pide_la_orden_y_el_resultado.py). El control va con una
        # glosa de soportes que pide la historia clínica, donde la Res. 1995 sí aplica.
        glosa_con_historia = (
            "SO0801 - NO SE ANEXA LA HISTORIA CLINICA QUE SOPORTE EL HEMOGRAMA - CUPS 902210"
        )
        jur = agente_juridico("SO0801", "NUEVA EPS", "INICIAL", glosa_con_historia)
        todo = " | ".join(jur["normas_primarias"])
        assert "plena prueba" not in todo.lower(), todo
        # Control: la Res. 1995 sigue, con lo que de verdad dice su art. 1.
        assert "1995" in todo
        assert "privado, obligatorio y sometido a reserva" in todo

    def test_el_system_base_ya_no_lo_dice(self):
        assert "PLENA PRUEBA" not in SYSTEM_BASE.upper()
        # Control: la regla que lo prohíbe sigue ahí.
        assert 'La historia clínica NO se califica de "prueba plena"' in SYSTEM_BASE
        assert "Resolución 1995/1999" in SYSTEM_BASE

    def test_el_system_prompt_de_tarifas_tampoco(self):
        """Tarifas no tiene módulo propio que lo diga: todo venía de la base."""
        assert "PLENA PRUEBA" not in get_system_prompt("TA", "COMPENSAR").upper()


# ── BA-12 / CIT-10: el cierre con plazo y correos, solo si toca ──────────
class TestElCierreConPlazoSoloSiToca:
    @pytest.mark.parametrize("etapa", ["INICIAL", "RATIFICADA"])
    def test_ya_no_pide_el_silencio_favorable(self, etapa):
        conc = agente_conciliador("conciliador", etapa)
        todo = " | ".join(conc["lineamientos"]) + conc["cierre_sugerido"]
        assert "silencio" not in todo.lower(), todo

    def test_en_una_glosa_normal_el_plazo_y_los_correos_van_con_condicion(self):
        """El P4 del encabezado de Groq: sin plazos ni correos, salvo glosa
        ratificada o extemporánea. Cada renglón que nombre el art. 57 o los
        correos tiene que decir esa condición."""
        bloque = _bloque_multiagente(
            orquestar_dictamen(
                codigo_glosa="SO0801", eps="NUEVA EPS", etapa="INICIAL", texto_glosa=GLOSA_N08
            )
        )
        renglones = [r for r in bloque.split("\n") if "57" in r or "@" in r]
        assert renglones, "el bloque debe seguir diciendo qué hacer si la glosa es extemporánea"
        for r in renglones:
            assert "EXTEMPOR" in r.upper(), r
        assert "Sin plazos, sin correos" in bloque

    def test_control_la_ratificada_sigue_recibiendo_el_plazo_y_los_correos(self):
        bloque = orquestar_dictamen(
            codigo_glosa="TA0201", eps="COOSALUD", etapa="RATIFICACION", texto_glosa="SE RATIFICA"
        )
        assert "Art. 57" in bloque
        assert "cartera@hus.gov.co" in bloque.lower()
        assert "Art. 23 Decreto 4747" in bloque
        assert "silencio" not in bloque.lower()

    def test_control_la_extemporanea_sigue_recibiendo_el_plazo(self):
        """El bloque no sabe si la glosa llegó tarde; el caso sí lo dice
        («EXTEMPORÁNEA» en DATOS DEL CASO), y el bloque le dice qué hacer."""
        bloque = orquestar_dictamen(
            codigo_glosa="SO0201", eps="SANITAS", etapa="INICIAL", texto_glosa="NO SE ADJUNTA"
        )
        renglon = next(r for r in bloque.split("\n") if "EXTEMPOR" in r.upper() and "57" in r)
        assert "Ley 1438" in renglon
        user = build_user_prompt(
            texto_glosa="SO0201 - NO SE ADJUNTA REGISTRO DE LA CONSULTA",
            contexto_pdf="",
            codigo="SO0201",
            eps="SANITAS",
            dias_habiles=60,
            es_extemporanea=True,
        )
        assert "EXTEMPORÁNEA" in user


# ── BA-17: el régimen de la Policía, sin obligación de citar lo que no se tiene
class TestLaPoliciaSinLaObligacionDeCitar:
    def test_el_bloque_de_la_policia(self):
        b = REGIMEN_ESPECIAL["POLICIA NACIONAL"]
        assert "OBLIGACIÓN" not in b
        assert "sin atribuirles un contenido" in b
        # Control: las normas del régimen siguen nombradas.
        assert "Decreto 1795/2000" in b and "Acuerdo 002/2001" in b

    def test_el_system_y_el_user_prompt_de_n10(self):
        sistema = get_system_prompt("CO", "POLICIA NACIONAL")
        user = build_user_prompt(
            texto_glosa=GLOSA_N10, contexto_pdf="", codigo="CO0801", eps="POLICIA NACIONAL"
        )
        for p in (sistema, user):
            assert "OBLIGACIÓN: Citar Decreto 1795/2000" not in p
            assert "sin atribuirles un contenido" in p

    @pytest.mark.parametrize("clave", ["FOMAG", "PPL"])
    def test_fomag_y_ppl_igual(self, clave):
        """Mismo defecto: el FOMAG obligaba a citar el Decreto 3752/2003 y la Ley
        91/1989, de los que el motor no tiene ningún artículo (el 3752 ni
        siquiera está contrastado); el PPL, la resolución de su modelo de
        atención, de la que tampoco tiene artículos."""
        b = REGIMEN_ESPECIAL[clave]
        assert "OBLIGACIÓN" not in b
        assert "sin atribuirles un contenido" in b

    def test_control_el_ppl_conserva_la_regla_de_la_fecha(self):
        b = REGIMEN_ESPECIAL["PPL"]
        assert "Ley 1709/2014" in b
        assert "Res. 1099/2026 desde junio de 2026, Res. 5159/2015 antes" in b

    def test_control_el_fomag_conserva_sus_normas(self):
        b = REGIMEN_ESPECIAL["FOMAG"]
        assert "Decreto 3752/2003" in b and "Ley 91/1989" in b


# ── BB-9: el art. 5 de la Res. 2284, solo si la glosa habla de eso ───────
class TestElArt5DeLa2284SoloSiVieneAlCaso:
    @pytest.mark.parametrize(
        "codigo, eps, glosa",
        [
            ("SO0801", "NUEVA EPS", GLOSA_N08),
            ("SO0101", "NUEVA EPS", GLOSA_N13),
            ("SO0101", "NUEVA EPS", GLOSA_N23),
            ("FA0201", "FAMISANAR EPS", GLOSA_N18),
        ],
    )
    def test_no_sale_en_una_glosa_de_soportes_o_facturacion(self, codigo, eps, glosa):
        p = build_user_prompt(texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps=eps)
        bloque = _bloque_literal(p)
        assert _ART_5_2284 not in bloque, bloque
        assert "mallas validadoras" not in bloque, bloque

    def test_control_la_res_1995_sigue_en_el_bloque(self):
        # 09-12-2026 (P-61, G-73): con la N08, que pide la orden médica y el resultado,
        # ya no hay bloque de normas (decisión de Yesid). El control va con la N13, otra
        # glosa de soportes, que sí lo conserva.
        p = build_user_prompt(
            texto_glosa=GLOSA_N13, contexto_pdf="", codigo="SO0101", eps="NUEVA EPS"
        )
        assert "Art. 1 Resolución 1995 de 1999" in _bloque_literal(p)

    @pytest.mark.parametrize(
        "codigo, glosa",
        [
            ("SO0201", GLOSA_RADICACION),
            ("FA0301", GLOSA_MALLA),
            ("FA0301", "FA0301 - NO SE ACEPTA LA RADICACIÓN DE LA FACTURA - CUPS 890202"),
        ],
    )
    def test_control_si_sale_cuando_la_glosa_habla_de_radicacion(self, codigo, glosa):
        p = build_user_prompt(texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps="NUEVA EPS")
        assert _ART_5_2284 in _bloque_literal(p)

    def test_control_una_devolucion_lo_conserva(self):
        """Las causales DE son devoluciones: ahí el art. 5 sí viene al caso."""
        p = build_user_prompt(
            texto_glosa="DE1601 - FACTURA SIN SOPORTES",
            contexto_pdf="",
            codigo="DE1601",
            eps="NUEVA EPS",
        )
        assert _ART_5_2284 in _bloque_literal(p)

    def test_el_filtro_es_por_norma_y_articulo(self):
        """El filtro viejo devuelve solo números y vale para TODAS las normas
        del ciclo: con «5» a secas se iría el art. 5 de cualquier otra. Ese
        filtro no cambia; el nuevo va por el par (norma, artículo)."""
        from app.services.glosa_ia_prompts import _articulos_de_norma_fuera_de_tema

        assert _articulos_fuera_de_tema("SO0801", GLOSA_N08) == set()
        assert _articulos_de_norma_fuera_de_tema("SO0801", GLOSA_N08) == {
            ("RESOLUCION 2284 DE 2023", "5")
        }
        assert _articulos_de_norma_fuera_de_tema("SO0201", GLOSA_RADICACION) == set()
        assert _articulos_de_norma_fuera_de_tema("DE1601", "FACTURA SIN SOPORTES") == set()


# ── De punta a punta: el prompt que recibe la IA en el motor ─────────────
# (La glosa de tarifas N17 no llega a la IA con este arnés, que no siembra
# contratos; la cubren arriba el agente jurídico y el system prompt de TA.)
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "eps, glosa",
    [
        ("NUEVA EPS", GLOSA_N08),
        ("NUEVA EPS", GLOSA_N13),
        ("POLICIA NACIONAL", GLOSA_N10),
    ],
)
async def test_el_prompt_del_motor(monkeypatch, banco_hus, eps, glosa):
    sistema, user = await _prompts_del_motor(monkeypatch, banco_hus, eps, glosa)
    bloque = _bloque_multiagente(user)
    assert not _LEY_1438_PARA_GLOSAS.search(bloque), bloque
    assert "silencio favorable" not in user.lower()
    assert "plena prueba" not in bloque.lower(), bloque
    assert "OBLIGACIÓN: Citar Decreto 1795/2000" not in sistema + user
    assert _ART_5_2284 not in _bloque_literal(user)
