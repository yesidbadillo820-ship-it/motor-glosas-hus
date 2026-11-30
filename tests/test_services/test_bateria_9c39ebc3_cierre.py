"""Batería 9c39ebc3: lo que quedó al juntar las ramas (13-10-2026).

Cada grupo de la batería arregló lo suyo en su rama. Al juntarlas quedaron seis
cabos sueltos que salieron de sus propios informes:

1. **La SO61 nunca le pasaba el RIPS a la IA.** Es la causal «campo(s) de RIPS
   con inconsistencias», pero caía en la regla de la familia SO (historia y
   epicrisis), y el RIPS solo se le lee a la IA si la causal lo pide. Desde la
   decisión de Yesid del 13-10 (afirmar lo que dice un RIPS no leído deja el
   escrito NO LISTO), toda defensa SO61 habría quedado NO LISTO con el RIPS en
   el servidor.
2. **El freno de la diferencia de cantidades no veía «LA CARGA DE LA PRUEBA…
   RECAE EN LA EPS»**, que el del cobro doble sí ve desde ese mismo día. La
   regla del 09-10 ya prohíbe decir que la entidad debe probarla.
3. **El chequeo de la batería tenía su propio patrón del cobro doble** y dio
   «ok» en los tres N18 que el motor ahora frena.
4. **El módulo de soportes (SYSTEM_SO) seguía pidiendo a la entidad «que
   precise cuál echa de menos»** cuando ya lo había precisado: la primera tanda
   lo arregló en la 2.ter, la 8.septdecies, el aviso y el respaldo, no aquí.
5. **El chat del gestor le decía al auditor** que el silencio de la EPS levanta
   la glosa y que es «una herramienta fuerte para cobrar», contra lo que fijó
   Yesid el 05-10 y el 09-10.
6. **El banco de respuestas** le servía a toda glosa de tarifa el ejemplo «LA
   TARIFA ACORDADA EN EL CONTRATO VIGENTE», también donde el BLOQUE 1 dice que
   no regía ningún contrato (N16, N17 y N25, este contra DS-09). Y a las de
   autorización, la de la «autorización tácita» por silencio administrativo,
   que es una pregunta jurídica abierta y solo se permite con los datos de la
   solicitud.
"""

from __future__ import annotations

import re

import pytest

# ── 1. SO61: el RIPS va primero ─────────────────────────────────────────


def test_la_so61_pide_el_rips_y_la_historia():
    from app.services.catalogo_glosas import soportes_que_pide

    assert soportes_que_pide("SO6101") == ("rips", "historia_clinica")
    assert soportes_que_pide("SO6102") == ("rips", "historia_clinica")


def test_las_demas_so_siguen_como_antes():
    from app.services.catalogo_glosas import soportes_que_pide

    assert soportes_que_pide("SO0101") == ("epicrisis", "hoja_atencion_urgencias")
    assert soportes_que_pide("SO3401") == ("historia_clinica", "epicrisis")


def test_a_la_so61_se_le_lee_el_rips_del_servidor():
    from app.services.auditor_forense import escoger_soportes_para_el_dictamen

    soportes = [
        {"tipo": "factura_electronica", "nombre_archivo": "FEV_1_HUS1.pdf", "ruta": "/s/FEV"},
        {"tipo": "historia_clinica", "nombre_archivo": "HEV_1_HUS1.pdf", "ruta": "/s/HEV"},
        {"tipo": "rips", "nombre_archivo": "RIPS_1_HUS1.json", "ruta": "/s/RIPS"},
    ]
    elegidos = [s["tipo_para_la_ia"] for s in escoger_soportes_para_el_dictamen(soportes, "SO6101")]
    assert elegidos[:2] == ["rips", "historia_clinica"]
    # En otra SO el RIPS sigue sin entrar (lo decidió Yesid el 28-09).
    otros = [s["tipo_para_la_ia"] for s in escoger_soportes_para_el_dictamen(soportes, "SO0101")]
    assert "rips" not in otros


# ── 2. Cantidades: «la carga de la prueba recae en la EPS» ──────────────


@pytest.mark.parametrize(
    "frase",
    [
        "LA CARGA DE LA PRUEBA DE LA DISCREPANCIA RECAE EN LA EPS.",
        "EL DEBER PROBATORIO CORRESPONDE ÍNTEGRAMENTE A LA ENTIDAD PAGADORA.",
    ],
)
def test_cantidades_ve_la_carga_que_recae_en_la_eps(frase):
    from app.services.glosa_service import _niega_la_diferencia

    assert _niega_la_diferencia(f"<p>ESE HUS NO ACEPTA LA GLOSA FA0101. {frase}</p>")


def test_cantidades_no_marca_la_formula_aprobada():
    from app.services.glosa_service import _niega_la_diferencia

    assert not _niega_la_diferencia(
        "<p>EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA DÍA DE ESTANCIA Y, SI SE CONFIRMA "
        "LA DIFERENCIA, RECONOCE ESE VALOR.</p>"
    )


# ── 3. La batería cuenta lo mismo que el freno del motor ────────────────

N18_1 = (
    "LA ENTIDAD AFIRMA QUE SE FACTURARON DOS CONSULTAS EL MISMO DÍA, PERO NO PRESENTÓ "
    "NINGÚN SOPORTE QUE DEMUESTRE LA DUPLICIDAD RECLAMADA."
)


def test_la_bateria_ve_la_carga_del_cobro_doble():
    import tools.probar_ia as p

    assert p._niega_la_duplicidad(N18_1)
    # El patrón viejo del chequeo no lo veía.
    assert not p._NIEGA_DUPLICIDAD.search(N18_1)


def test_la_bateria_no_marca_lo_condicional():
    import tools.probar_ia as p

    assert not p._niega_la_duplicidad(
        "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA CONSULTA; SI NO HAY DUPLICIDAD, ANEXARÁ "
        "EL REGISTRO."
    )


# ── 4. SYSTEM_SO sin «que precise» cuando ya lo precisó ─────────────────


def test_el_modulo_so_no_pide_precisar_lo_ya_precisado():
    from app.services.glosa_ia_prompts import get_system_prompt

    con = get_system_prompt("SO", "FAMISANAR", documento_que_precisa="EPICRISIS")
    assert "que precise cuál echa de menos" not in con
    # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrécelos por su nombre», que
    # la IA copiaba en el escrito; ahora la oración que lo ofrece.
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in con
    # («Por su nombre» sigue para citar normas: lo que ya no está es la orden de
    # ofrecer el documento así.)
    assert "ofrécelos por su nombre" not in con and "los ofrece por su nombre" not in con
    # Sin el documento precisado, la salida aprobada el 30-09 sigue igual.
    sin = get_system_prompt("SO", "FAMISANAR")
    assert "ofrécelos y exige a la entidad que precise cuál echa de menos" in sin


def test_con_la_regla_del_caso_el_modulo_so_usa_la_formula():
    from app.services.glosa_ia_prompts import get_system_prompt

    con = get_system_prompt("SO", "FAMISANAR", regla_del_caso=True)
    assert "que precise cuál echa de menos" not in con
    # 26-11-2026 (P-251, MG-25): la fórmula ya no ofrece reconocer el valor.
    assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in con


# ── 5. El chat no promete el silencio positivo ──────────────────────────


@pytest.mark.parametrize("pregunta", ["qué es el silencio favorable", "¿Cuál es el plazo?"])
def test_el_chat_no_dice_que_el_silencio_levanta_la_glosa(pregunta):
    from types import SimpleNamespace

    from app.api.routers.chat_glosa import _respuesta_rapida

    glosa = SimpleNamespace(
        codigo_glosa="TA0201", eps="FAMISANAR", valor_objetado=100000, dictamen="", id=1
    )
    r = _respuesta_rapida(pregunta, glosa)
    assert r
    assert not re.search(r"LEVANTAMIENTO\s+T[ÁA]CITO|HERRAMIENTA\s+FUERTE", r, re.IGNORECASE)
    assert "Superintendencia" in r


# ── 6. El banco de respuestas sigue al BLOQUE 1 ─────────────────────────


def test_sin_contrato_el_banco_no_habla_del_contrato_vigente():
    from app.services.banco_respuestas_hus import bloque_banco_respuestas

    bloque = bloque_banco_respuestas("TA0201", sin_el_contrato=True)
    assert "CONTRATO VIGENTE" not in bloque.upper()
    assert "PACTAD" not in bloque.upper()


def test_con_contrato_el_banco_sigue_igual():
    from app.services.banco_respuestas_hus import bloque_banco_respuestas

    bloque = bloque_banco_respuestas("TA0201")
    assert "CONTRATO VIGENTE" in bloque
    assert "contrato vigente, valor" in bloque


def test_la_autorizacion_tacita_no_va_como_ejemplo():
    from app.services.banco_respuestas_hus import BANCO_HUS, bloque_banco_respuestas

    # La respuesta existe en el banco…
    assert any("TÁCITAMENTE" in e for e in BANCO_HUS["AU"])
    # …y no se sirve, ni pidiendo los tres ejemplos.
    assert "TÁCITAMENTE" not in bloque_banco_respuestas("AU0101", max_ejemplos=3)


def test_el_prompt_de_n16_no_trae_el_ejemplo_del_contrato_vigente():
    """N16 (FAMISANAR, servicio antes de que empezara su contrato): el BLOQUE 1
    dice que no regía; el banco no puede decir lo contrario."""
    from datetime import date

    from app.services.glosa_ia_prompts import build_user_prompt

    prompt = build_user_prompt(
        "TA0201 - TARIFA SUPERIOR A LA PACTADA - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR "
        "ESPECIALISTA - SE FACTURAN $ 57.300, SE RECONOCEN $ 45.000",
        "",
        "TA0201",
        "FAMISANAR",
        valor_objetado="12300",
        fecha_hecho=date(2026, 3, 1),
    )
    assert "SIN CONTRATO PACTADO" in prompt
    assert "TARIFA ACORDADA EN EL CONTRATO VIGENTE" not in prompt
