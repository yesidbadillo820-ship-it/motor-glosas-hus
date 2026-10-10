"""Con el expediente vacío, el escrito no puede decir que un soporte está.

09-10-2026, batería 71cab92a. Catorce escritos salieron LISTO diciendo que los
soportes «reposan», «han sido integrados» o «se encuentran disponibles» en el
expediente institucional, cuando el motor no vio ningún soporte de la factura y
él mismo anotaba «falta el soporte de la causal en el expediente». El freno
«AFIRMA SIN PROBAR» existía, pero solo para glosas de soportes (SO) y solo con
cuatro fórmulas («RADICADA ACOMPAÑADA DE LA TOTALIDAD…»).

Decisión de Yesid el mismo día: «NO LISTO». Sin soportes a la vista, en
cualquier causal, el escrito que afirma un soporte queda NO LISTO, y el segundo
intento se lo pide a la IA antes. Con soportes leídos, nada cambia.

Las glosas son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services.few_shot_gold import afirma_soportes
from app.services.glosa_service import _avisar_si_afirma_soportes_sin_probarlos

# Frases de la batería 71cab92a que salieron LISTO.
AFIRMAN = [
    "LOS SOPORTES REQUERIDOS POR LA RESOLUCIÓN 2284/2023 HAN SIDO INTEGRADOS EN EL "
    "EXPEDIENTE INSTITUCIONAL.",  # N08-1
    "LOS DOCUMENTOS DE APOYO DISPONIBLES EN EL EXPEDIENTE INSTITUCIONAL.",  # N09-1
    "LOS SOPORTES REQUERIDOS REPOSAN EN EL EXPEDIENTE INSTITUCIONAL.",  # N14-3
    "LOS SOPORTES REQUERIDOS ESTÁN INTEGRADOS EN EL EXPEDIENTE INSTITUCIONAL.",  # N23-3
    "EN EL EXPEDIENTE INSTITUCIONAL SE ENCUENTRAN LA EPICRISIS DE LA ESTANCIA.",  # N24-1
    "EL PROCEDIMIENTO CUENTA CON LOS SOPORTES REQUERIDOS EN EL EXPEDIENTE.",  # N24-3
    "LOS SOPORTES CLÍNICOS RELEVANTES SE ENCUENTRAN DISPONIBLES EN EL EXPEDIENTE.",  # N04-2
    "Y SE ADJUNTARON LOS DOCUMENTOS REQUERIDOS.",  # N19-1 de la batería anterior
]
NO_AFIRMAN = [
    "LOS SOPORTES NO SE ENCUENTRAN EN EL EXPEDIENTE QUE RECIBIÓ LA ENTIDAD.",
    "LA ENTIDAD AFIRMA QUE FALTAN DOCUMENTOS EN EL EXPEDIENTE, SIN PRECISAR CUÁLES.",
    "EL SERVICIO SE ENCUENTRA REGISTRADO EN LA FACTURA HUS9952201000.",  # N22-1
    "POR EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE.",
]


@pytest.mark.parametrize("frase", AFIRMAN)
def test_las_formas_de_la_bateria_afirman_un_soporte(frase):
    assert afirma_soportes(frase)


@pytest.mark.parametrize("frase", NO_AFIRMAN)
def test_negarlo_o_nombrar_la_factura_no_es_afirmar(frase):
    assert not afirma_soportes(frase)


def _escrito(frase: str) -> str:
    return (
        "<p><b>ARGUMENTACIÓN JURÍDICA</b></p><p>ESE HUS NO ACEPTA LA GLOSA AU0101 POR CONCEPTO "
        f"DE AUTORIZACIÓN. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</p>"
    )


GLOSA_AU = "AU0101 - FALTA AUTORIZACION - CUPS 890202 - CONSULTA - Valor objetado: $ 50.000"


def test_sin_soportes_y_en_cualquier_causal_queda_afirma_sin_probar():
    salida = _avisar_si_afirma_soportes_sin_probarlos(
        _escrito(AFIRMAN[2]), "AU0101", GLOSA_AU, "", sin_soportes=True
    )
    assert "AFIRMA SIN PROBAR" in salida
    assert "REPOSAN EN EL EXPEDIENTE" in salida


def test_con_soportes_leidos_no_se_marca():
    salida = _avisar_si_afirma_soportes_sin_probarlos(
        _escrito(AFIRMAN[2]), "AU0101", GLOSA_AU, "", sin_soportes=False
    )
    assert "AFIRMA SIN PROBAR" not in salida


def test_si_niega_el_soporte_no_se_marca():
    salida = _avisar_si_afirma_soportes_sin_probarlos(
        _escrito(NO_AFIRMAN[0]), "AU0101", GLOSA_AU, "", sin_soportes=True
    )
    assert "AFIRMA SIN PROBAR" not in salida


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, escrito: str):
    """El motor completo; la IA, falsa (devuelve siempre `escrito`)."""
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
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999916",
    )
    resultado = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return resultado, prompts


def test_el_motor_lo_deja_no_listo_y_se_lo_pide_a_la_ia(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA AU0101 POR CONCEPTO DE AUTORIZACIÓN. LA CONSULTA NO "
        "REQUIERE AUTORIZACIÓN PREVIA SEGÚN EL CONTRATO. LOS SOPORTES REQUERIDOS REPOSAN EN EL "
        "EXPEDIENTE INSTITUCIONAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    resultado, prompts = _motor(monkeypatch, GLOSA_AU, escrito)
    assert resultado.bloqueado_para_radicar
    assert "Dice que aportó soportes pero no señala ninguno" in (resultado.motivos_bloqueo or [])
    assert any("está en el expediente o que se adjuntó" in p for p in prompts[1:])
