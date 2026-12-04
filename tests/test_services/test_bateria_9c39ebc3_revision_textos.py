"""Batería 9c39ebc3: lo que encontró la revisión en contra en los textos del motor
(13-10-2026).

Después de juntar las 15 ramas, cinco revisores trataron de romper el cambio.
Estos son los hallazgos de texto que no necesitaban una decisión de Yesid:

1. **El segundo intento se contradecía** (N08-1): pedía «que la entidad precise
   qué soporte echa de menos» y, en el punto siguiente, «la entidad ya lo
   precisó, no le pidas precisarlo».
2. **Se le había quitado a la IA el argumento de la carga** en las glosas de
   soportes que ya nombran el documento. Dejar de pedir que precise es aplicar
   la salida del 30-09; quitar la carga es otra cosa, y no se ha decidido
   (P-53). Se deja como estaba.
3. **El analizador del motivo** pedía precisar un documento que la EPS ya
   había nombrado.
4. **El bloque del excedente** llamaba «Pactado» a la tarifa de referencia, al
   lado del BLOQUE 1 que dice «no pactada» (decisión del 09-10).
5. **La tarifa supletoria**: el BLOQUE 1 decía «no escribas SOAT PLENO a
   secas» al lado de «Tarifa supletoria: SOAT PLENO». Ya estaba decidido: el
   07-10, «SOAT: dejar los dos»; el 09-10, la institucional como referencia.
6. **DS-09 solo cubre desde el 31-07-2026**: se aplicaba también a servicios
   del Dispensario de antes de que empezara el contrato. Y el párrafo de tarifa
   que pega el motor seguía nombrando el 440 y su vencimiento.
7. **Salud Total**: el texto de ratificación decía «OPERA EL LEVANTAMIENTO
   TÁCITO» (la nota del silencio positivo se borra, 09-10).
8. **DGH**: el rótulo «═══ RESPUESTA AL CÓDIGO … ═══» llegaba a la observación.
"""

from __future__ import annotations

import inspect
from datetime import date
from types import SimpleNamespace

import pytest

# ── 1. El segundo intento dice lo mismo que el prompt ──────────────────


def test_como_ofrecer_el_soporte_segun_lo_que_ya_preciso():
    from app.services.glosa_ia_prompts import como_ofrecer_el_soporte

    assert (
        "y lo pondrá a disposición de la entidad en la mesa de conciliación"
        in como_ofrecer_el_soporte(regla_del_caso=True)
    )
    con = como_ofrecer_el_soporte(documento_que_precisa="EPICRISIS")
    # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrece «EPICRISIS» por su
    # nombre», que la IA copiaba en el escrito; ahora la oración que lo ofrece.
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in con
    assert "por su nombre" not in con
    assert "precise qué soporte" not in con
    assert "precise qué soporte y qué folio" in como_ofrecer_el_soporte()


def test_el_segundo_intento_usa_lo_que_ya_preciso():
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc

    for modulo in (gs, mc):
        fuente = inspect.getsource(modulo)
        assert "pide a la entidad que precise qué soporte y qué folio" not in fuente
        assert "como_ofrecer_el_soporte(" in fuente


# ── 2. La carga se queda mientras Yesid decide (P-53) ──────────────────


def test_el_respaldo_sin_soportes_conserva_la_carga():
    from app.services.glosa_ia_prompts import fallback_sin_soportes

    texto = fallback_sin_soportes(documento_que_precisa="EPICRISIS")
    # 28-10-2026 (MG-16, P-132): con el documento ya precisado no queda carga.
    assert "carga de la EPS" not in texto and "probar su objeción" not in texto
    assert "pases la carga" not in texto
    assert "no le pidas precisarlo" in texto


def test_la_regla_del_caso_si_quita_la_carga():
    """El cobro doble y las cantidades sí: lo decidió Yesid (MG-01)."""
    from app.services.glosa_ia_prompts import fallback_sin_soportes

    texto = fallback_sin_soportes(regla_del_caso=True)
    assert "carga de la EPS" not in texto


def test_el_system_prompt_no_dice_que_no_le_pase_la_carga():
    from app.services.glosa_ia_prompts import get_system_prompt

    prompt = get_system_prompt("SO", "FAMISANAR", documento_que_precisa="EPICRISIS")
    assert "pases la carga" not in prompt
    assert "no le pidas precisarlo" in prompt


def test_el_anexo_conserva_quien_prueba_la_ausencia():
    import app.services.anexos_soportes as an

    glosa = "SO0101 - NO SE ADJUNTA EPICRISIS DE LA ESTANCIA"
    con = an.contexto_para_la_ia(glosa, documento_que_precisa="EPICRISIS")
    assert "probar la ausencia le toca a ella" in con
    assert "pases la carga" not in con


# ── 3. El analizador del motivo ─────────────────────────────────────────


@pytest.mark.parametrize(
    "glosa, nombrado",
    [
        ("SO3401 FALTA HISTORIA CLINICA DE LA ATENCION", True),
        ("SO0101 - SIN SOPORTES DE LA ATENCION", False),
    ],
)
def test_el_analizador_ofrece_por_su_nombre_lo_que_la_eps_nombro(glosa, nombrado):
    from app.services.analizador_motivo_eps import bloque_puntos_a_refutar, extraer_puntos_eps

    bloque = bloque_puntos_a_refutar(extraer_puntos_eps(glosa))
    # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrécelo por su nombre», que
    # la IA copiaba en el escrito; ahora la oración que lo ofrece.
    assert ("EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD" in bloque) is nombrado
    assert "por su nombre" not in bloque
    assert ("exige a la entidad que precise cuál echa de menos" in bloque) is not nombrado


# ── 4 y 5. El excedente y la tarifa supletoria ──────────────────────────


def _prompt(**kw):
    from app.services.glosa_ia_prompts import build_user_prompt

    base = dict(
        texto_glosa=(
            "TA0201 - TARIFA SUPERIOR A LA PACTADA - CUPS 890202 - CONSULTA DE PRIMERA VEZ "
            "POR ESPECIALISTA - SE FACTURAN $ 80.000, SE RECONOCEN $ 62.200"
        ),
        contexto_pdf="",
        codigo="TA0201",
        eps="NUEVA EPS",
        valor_objetado="17800",
    )
    base.update(kw)
    return build_user_prompt(**base)


def test_el_excedente_llama_referencia_a_la_tarifa_del_catalogo():
    prompt = _prompt(
        valor_facturado="80000",
        valor_pactado="62200",
        referencia_no_pactada="Catálogo oficial HUS",
        fecha_hecho=date(2026, 6, 15),
    )
    assert "EXCEDENTE FACTURADO DETECTADO" in prompt
    assert "Referencia : $" in prompt
    assert "Pactado    : $" not in prompt


def test_el_excedente_con_contrato_sigue_diciendo_pactado():
    prompt = _prompt(valor_facturado="80000", valor_pactado="62200")
    assert "Pactado    : $" in prompt


def test_la_supletoria_dice_las_dos_decisiones():
    # 30-11-2026: con SUMIMEDICAL (terminó el 31-07-2026). NUEVA EPS, el ejemplo
    # de antes, ya no tiene el contrato vencido: la malla del 18-11-2026 lo lleva
    # hasta el 31-03-2027.
    prompt = _prompt(eps="SUMIMEDICAL", fecha_hecho=date(2026, 9, 15))
    assert "el Manual SOAT rige supletoriamente" in prompt
    assert "como referencia" in prompt
    assert "no escribas «SOAT PLENO» a secas" not in prompt


# ── 6. DS-09, solo desde el 31-07-2026 ──────────────────────────────────


def _prompt_dispensario(fecha):
    return _prompt(
        eps="DISPENSARIO MEDICO",
        fecha_hecho=fecha,
        texto_glosa="TA0201 - TARIFA SUPERIOR A LA PACTADA - CUPS 890202 - CONSULTA",
    )


def test_ds09_rige_despues_del_plazo():
    assert "NO NOMBRES EL CONTRATO" in _prompt_dispensario(date(2026, 8, 15))


def test_ds09_no_rige_antes_de_que_empezara_el_contrato():
    prompt = _prompt_dispensario(date(2025, 10, 15))
    assert "NO NOMBRES EL CONTRATO" not in prompt
    assert "NO NIEGUES EL CONTRATO" in prompt


def test_la_premisa_del_motor_no_nombra_el_440_despues_del_plazo():
    from app.services.malla_contractual import premisa_contractual

    premisa = premisa_contractual("DISPENSARIO MEDICO", date(2026, 8, 15))
    assert "440" not in premisa
    assert "CORRIÓ HASTA" not in premisa and "VENC" not in premisa
    assert "NO SE NIEGA EL VÍNCULO CONTRACTUAL" in premisa
    # Con el contrato vigente, y para otro pagador vencido, como antes.
    assert "440-DIGSA" in premisa_contractual("DISPENSARIO MEDICO", date(2026, 3, 15))
    assert "CORRIÓ HASTA" in premisa_contractual("SUMIMEDICAL", date(2026, 9, 15))


# ── 7. Salud Total ──────────────────────────────────────────────────────


def test_la_ratificada_de_salud_total_no_promete_el_levantamiento_tacito():
    from app.services.salud_total_service import OBS_MAX_CARACTERES, OBS_RATIFICADA

    assert "TÁCITO" not in OBS_RATIFICADA.upper()
    assert "CONCILIACIÓN" in OBS_RATIFICADA
    assert len(OBS_RATIFICADA) <= OBS_MAX_CARACTERES


# ── 8. DGH ──────────────────────────────────────────────────────────────


def test_dgh_no_lleva_el_rotulo_de_la_pantalla():
    from app.services.exportar_dgh import limpiar_dictamen_para_dgh

    dictamen = (
        "<p>ARGUMENTACIÓN JURÍDICA</p><p>ESE HUS NO ACEPTA LA GLOSA SO0101. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA.</p>"
        "<div>═══ RESPUESTA AL CÓDIGO SO0801 — SOPORTES ═══</div>"
        "<p>ARGUMENTACIÓN JURÍDICA — CÓDIGO SO0801</p>"
        "<p>ESE HUS NO ACEPTA LA GLOSA SO0801. SE SOLICITA EL LEVANTAMIENTO.</p>"
    )
    texto = limpiar_dictamen_para_dgh(dictamen, SimpleNamespace(modelo_ia="x"))
    assert "═" not in texto
    assert "CÓDIGO SO0801: ESE HUS NO ACEPTA LA GLOSA SO0801" in texto
    assert texto.startswith("ESE HUS NO ACEPTA LA GLOSA SO0101")


# ── R3: lo que se repetía sin necesidad ─────────────────────────────────


def test_un_cambio_de_puros_espacios_no_es_otro_texto():
    """R3-03: la 3.ª revisión de citas corría en 83 de 83 escritos por eso."""
    from app.services.glosa_service import _cambio_el_texto

    assert not _cambio_el_texto("<p>EL  ARTÍCULO\n 168</p>", "<p>EL ARTÍCULO 168</p>")
    assert _cambio_el_texto("ARTÍCULO 168DE", "ARTÍCULO 168 DE")
    assert _cambio_el_texto("CONFORME AL ARTÍCULO 168", "CONFORME A LAS REGLAS GENERALES")


def test_lo_que_no_se_leyo_se_busca_una_sola_vez():
    """R3-04: el aviso del RIPS repetía la búsqueda más cara del revisor."""
    from app.services import extractor_folios as ef

    texto = "LA EPICRISIS REGISTRA QUE EL PACIENTE PERMANECIÓ CINCO DÍAS EN SALA."
    ef._frases_sin_respaldo.cache_clear()
    ef.afirmaciones_documentales_sin_respaldo(texto, "")
    ef.solo_afirma_lo_que_dice_el_rips(texto, "")
    info = ef._frases_sin_respaldo.cache_info()
    assert info.misses == 1 and info.hits == 1
