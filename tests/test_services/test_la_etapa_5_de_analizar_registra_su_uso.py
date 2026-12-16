"""El registro de uso que deja `analizar` al final (Fase 2 de la auditoría, 10-12-2026).

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3k. La etapa 5
(`GlosaService._armar_el_resultado`) arma el resultado que devuelve `analizar`, libera la
memoria y deja un registro de uso en PostHog (`glosa_analizada`). Antes de mudarla se buscó
qué prueba cuidaba ese registro: ninguna. Si `analizar` mandaba mal si la glosa era
extemporánea, si era una ratificación, si traía soportes o el modo de la respuesta, nadie
lo notaba.

Y ese registro tiene una regla que no se negocia (`posthog_service.capture`): **solo
métricas, nunca texto del paciente ni del escrito**. Aquí se cuidan las dos cosas, a
través de `analizar` y sin llamar a la IA.
"""

from __future__ import annotations

from datetime import date

import pytest

#: Un nombre inventado: si apareciera en el registro, el registro llevaría texto del paciente.
PACIENTE = "PACIENTE FICTICIO DE PRUEBA"
RESPUESTA_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE PRESTÓ Y ESTÁ SOPORTADO EN LA HISTORIA "
    "CLÍNICA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA = (
    "TA0201 GLOSA A LA FACTURA HUS0000541440 POR DIFERENCIA EN LA TARIFA DEL SERVICIO. "
    "VALOR OBJETADO $250.000"
)
#: Lo único que puede llevar el registro. Un campo nuevo se mira antes de agregarlo aquí.
CAMPOS = {
    "eps",
    "codigo_glosa",
    "codigo_respuesta",
    "tipo_glosa",
    "modelo_ia",
    "score",
    "es_extemporanea",
    "es_ratificacion",
    "tiene_pdf",
    "valor_objetado_bucket",
    "primary_ai_config",
    "modo_resp",
}


async def _analizar(monkeypatch, glosa: str = GLOSA, *, contexto_pdf="", hint_gestor="", **extra):
    """`analizar` con la IA de mentiras, sin soportes reales ni RIPS, y PostHog espiado."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.posthog_service as ph
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _Indice

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    eventos: list[tuple[str, str, dict]] = []
    monkeypatch.setattr(
        ph,
        "capture",
        lambda event, distinct_id, properties=None: eventos.append(
            (event, distinct_id, dict(properties or {}))
        ),
    )

    async def ia_de_mentiras(self, system, user, eps="", codigo="", **k):
        return f"<paciente>{PACIENTE}</paciente><argumento>{RESPUESTA_DE_LA_IA}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", ia_de_mentiras)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa=extra.pop("etapa", "RESPUESTA A GLOSA"),
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000541440",
        **extra,
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(
        data, contexto_pdf=contexto_pdf, contratos_db={}, hint_gestor=hint_gestor
    )
    usos = [e for e in eventos if e[0] == "glosa_analizada"]
    assert len(usos) == 1, eventos
    return resultado, usos[0][1], usos[0][2]


@pytest.mark.asyncio
async def test_el_registro_lleva_lo_que_decidio_el_analisis(monkeypatch):
    resultado, quien, uso = await _analizar(
        monkeypatch,
        contexto_pdf="EVOLUCIÓN DEL 10/07/2026: SE ATIENDE AL USUARIO EN URGENCIAS.",
        hint_gestor="gestora-7",
    )
    assert quien == "gestora-7"
    assert set(uso) == CAMPOS
    assert uso["eps"] == "DISPENSARIO MEDICO"
    assert uso["codigo_glosa"] == "TA0201" == resultado.codigo_glosa
    assert resultado.tipo == f"RESPUESTA {uso['codigo_respuesta']}"
    assert uso["modelo_ia"] == resultado.modelo_ia
    assert uso["score"] == resultado.score
    # El tipo que `_determinar_tipo_glosa` le da al prefijo TA.
    assert uso["tipo_glosa"] == "TA_TARIFA"
    assert uso["tiene_pdf"] is True
    assert uso["es_extemporanea"] is False
    assert uso["es_ratificacion"] is False
    assert uso["valor_objetado_bucket"] == "<1M"
    assert uso["modo_resp"] == "defender"


@pytest.mark.asyncio
async def test_sin_gestor_ni_soportes_el_registro_lo_dice(monkeypatch):
    _, quien, uso = await _analizar(monkeypatch)
    assert quien == "anonimo"
    assert uso["tiene_pdf"] is False


@pytest.mark.asyncio
async def test_el_registro_no_lleva_texto_del_paciente_ni_del_escrito(monkeypatch):
    resultado, quien, uso = await _analizar(monkeypatch, hint_gestor="gestora-7")
    assert resultado.paciente == PACIENTE  # el nombre sí llegó al resultado
    textos = [quien, *(str(v) for v in uso.values())]
    for prohibido in (PACIENTE, "HISTORIA CLÍNICA", "LEVANTAMIENTO", "HUS0000541440"):
        assert not any(prohibido in t for t in textos), prohibido


@pytest.mark.asyncio
async def test_la_glosa_extemporanea_queda_registrada_como_tal(monkeypatch):
    """Factura radicada el 01-07-2026 y glosa recibida el 20-08-2026: más de 20 días hábiles."""
    resultado, _, uso = await _analizar(
        monkeypatch,
        fecha_radicacion=date(2026, 7, 1),
        fecha_recepcion=date(2026, 8, 20),
    )
    assert uso["es_extemporanea"] is True


@pytest.mark.asyncio
async def test_la_ratificacion_queda_registrada_como_tal(monkeypatch):
    _, _, uso = await _analizar(
        monkeypatch,
        "TA0201 LA ENTIDAD MANTIENE LA GLOSA: SE RATIFICA LA DIFERENCIA EN LA TARIFA DEL "
        "SERVICIO. VALOR OBJETADO $250.000",
        etapa="RATIFICACION",
    )
    assert uso["es_ratificacion"] is True


@pytest.mark.asyncio
async def test_el_porcentaje_que_ve_el_auditor_es_el_que_calculo_el_analisis(monkeypatch):
    """El porcentaje que devuelve `analizar` es el último que calculó el análisis: el que sale
    del ajuste por la evidencia (`_ajustar_score_por_evidencia`).

    Se vio el 10-12-2026, al dañar a propósito la llamada a la etapa 5: si el porcentaje se
    perdía en el camino y llegaba en 0, ninguna de las 12.645 pruebas de la red lo notaba.
    El registro de uso tampoco, porque lleva el mismo número que el resultado.
    """
    import app.services.glosa_service as gs

    ajustados: list[float] = []
    original = gs._ajustar_score_por_evidencia

    def _espia(*args, **kwargs):
        ajustado = original(*args, **kwargs)
        ajustados.append(ajustado)
        return ajustado

    monkeypatch.setattr(gs, "_ajustar_score_por_evidencia", _espia)
    resultado, _, uso = await _analizar(
        monkeypatch,
        contexto_pdf="EVOLUCIÓN DEL 10/07/2026: SE ATIENDE AL USUARIO EN URGENCIAS.",
        hint_gestor="gestora-7",
    )
    assert ajustados, "el análisis no ajustó el porcentaje por la evidencia"
    assert resultado.score == ajustados[-1]
    assert resultado.score > 0
    assert uso["score"] == resultado.score
