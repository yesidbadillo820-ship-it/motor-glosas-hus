"""La tarifa institucional del HUS va como referencia, no como «pactada».

09-10-2026, batería 71cab92a (N16, N17 y N25). Decisión de Yesid ese día:
«Institucional, como referencia».

Cuando el anexo del contrato no tiene el CUPS, o el contrato no regía, el motor
toma la tarifa de su catálogo oficial: la institucional del HUS o la SOAT. Se
la entregaba a la IA como «Tarifa pactada», con «Contrato: Resolución 054 de
2026 + Resolución 124 de 2026 ESE HUS». N17-3 escribió en el mismo papel «LA
TARIFA PACTADA SEGÚN RESOLUCIÓN 054 DE 2026… ES $662.400» y «NO EXISTE TARIFA
PACTADA APLICABLE AL PERÍODO».

Además, en N17 la entidad objetó $ 1.234.500 de una resonancia cuya tarifa
institucional es $ 662.400, y el escrito pidió «EL PAGO ÍNTEGRO DE LO
FACTURADO». La cifra propia del hospital le da la razón a la entidad en parte:
eso lo decide el auditor, y el motor ahora se lo muestra.

Las glosas son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

GLOSA_N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - "
    "RESONANCIA MAGNETICA DE CEREBRO - Valor objetado: $1,234,500.00"
)
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS. EL SERVICIO SE FACTURÓ "
    "CONFORME A LA TARIFA INSTITUCIONAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _respaldo_del_catalogo(cups: str) -> dict:
    """Lo que entrega `tarifa_lookup_service.pre_lookup_tarifa` cuando el anexo
    del contrato no tiene el CUPS: el catálogo oficial, con lo objetado en 0."""
    from app.services.tarifas_oficiales import tarifa_a_banner_dict

    ofic = tarifa_a_banner_dict(cups)
    return {
        "encontrada": True,
        "tarifa": ofic,
        "valor_facturado": 0.0,
        "valor_objetado": 0.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": ofic["valor_pactado"],
        "recomendacion": {"accion": "REVISAR", "titulo": "Valor oficial conocido", "razon": ""},
    }


def _motor(monkeypatch, glosa: str, eps: str = "FAMISANAR EPS"):
    """El motor completo; la IA, falsa (recomienda DEFENDER_TOTAL). FAMISANAR
    tiene contrato vigente en la malla y su anexo (en la base de prueba, vacía)
    no trae el CUPS: el motor cae al catálogo oficial, como N17 en el PC."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    prompts: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(user)
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{ESCRITO}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999917",
        fecha_radicacion="2026-09-15",
    )
    resultado = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(
            data, contratos_db={}, info_tarifa=_respaldo_del_catalogo("883101")
        )
    )
    return resultado, prompts


def test_la_ia_la_recibe_como_referencia_y_sin_contrato(monkeypatch):
    _, prompts = _motor(monkeypatch, GLOSA_N17)
    prompt = next(p for p in prompts if "883101" in p)
    assert "TARIFA DE REFERENCIA DEL CUPS" in prompt
    assert "NO la llames «tarifa pactada»" in prompt
    assert "Tarifa pactada   :" not in prompt
    assert "Contrato         : Resolución 054" not in prompt


def test_lo_objetado_sobre_la_referencia_lo_decide_el_auditor(monkeypatch):
    resultado, _ = _motor(monkeypatch, GLOSA_N17)
    assert resultado.accion_ia == "REVISAR"
    assert "LO OBJETADO SUPERA LA TARIFA DE REFERENCIA" in resultado.dictamen
    assert "$ 1.234.500" in resultado.dictamen and "$ 662.400" in resultado.dictamen


def test_lo_objetado_por_debajo_de_la_referencia_no_avisa(monkeypatch):
    glosa = GLOSA_N17.replace("$1,234,500.00", "$ 100.000")
    resultado, _ = _motor(monkeypatch, glosa)
    assert "LO OBJETADO SUPERA LA TARIFA DE REFERENCIA" not in resultado.dictamen


def test_el_texto_de_la_tarifa_oficial_no_dice_defender_ni_pactada():
    from app.services.tarifas_oficiales import contexto_tarifa_oficial

    ctx = contexto_tarifa_oficial("883101")
    assert "No está pactado con la entidad" in ctx
    assert "defender la tarifa oficial" not in ctx
