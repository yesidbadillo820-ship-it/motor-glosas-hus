"""Lo que encontró la revisión en contra de los arreglos de la batería 71cab92a (09-10-2026).

Cada arreglo lo hizo un agente y otro lo revisó tratando de tumbarlo. Estos son
los defectos que encontró la revisión y que se corrigieron:

- El freno de tarifa ampliado tomaba «…TARIFA PACTADA TAMPOCO SE AJUSTA A LA
  REALIDAD» (frase del propio dictamen directo) como una afirmación, y cruzaba
  la coma: «…DIFERENCIA EN TARIFA, DADO QUE EL ÍTEM FACTURADO CORRESPONDE A…».
- El mismo freno caía sobre el texto fijo del match perfecto cuando lo objetado
  es igual a lo facturado: las tres cifras son una sola y se leía «sin cifra».
- La autocrítica calificaba con el CUPS verificado aunque el escrito no lo
  trajera, y entonces corría sobre escritos que antes no tocaba.
- La marca «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)» podía llegar al papel sin
  que nada lo frenara, y dos perfiles de estilo seguían pidiendo un contrato.

Las glosas son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services.glosa_ia_prompts import NO_AFIRMAR_SIN_FECHA
from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra, anotaciones_del_prompt


class TestElFrenoDeTarifaNoSePasa:
    @pytest.mark.parametrize(
        "frase",
        [
            # dictamen_directo, hallazgo afirmacion_sin_tarifa_falsa
            "LA AFIRMACIÓN DE QUE NO EXISTE TARIFA PACTADA TAMPOCO SE AJUSTA A LA REALIDAD.",
            "LA TARIFA PACTADA NI SE AJUSTA A LA NORMATIVA NI AL CONTRATO.",
            "ESE HUS NO ACEPTA GLOSA TA0801 POR CONCEPTO DE DIFERENCIA EN TARIFA, DADO QUE EL "
            "ÍTEM FACTURADO CORRESPONDE A LA RADIOGRAFÍA DE TÓRAX (CUPS 871121) EFECTIVAMENTE "
            "PRESTADA.",
            "POR COBRO DE TARIFA SUPERIOR, YA QUE EL SERVICIO FACTURADO CORRESPONDE AL CUPS 871121.",
        ],
    )
    def test_negar_o_cambiar_de_frase_no_es_afirmar(self, frase):
        assert _glosa_de_tarifa_sin_una_cifra(frase, "TA0801") == ""

    @pytest.mark.parametrize(
        "frase",
        [
            "LA TARIFA APLICADA AL ÍTEM FACTURADO CORRESPONDE EXACTAMENTE A LA VIGENTE.",
            "EL VALOR CORRESPONDE AL MANUAL TARIFARIO.",
            "EL VALOR FACTURADO SE AJUSTA PLENAMENTE A LA TARIFA PACTADA.",
        ],
    )
    def test_lo_que_si_afirma_sin_cifra_se_sigue_frenando(self, frase):
        assert _glosa_de_tarifa_sin_una_cifra(frase, "TA0801")


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def test_el_texto_fijo_del_match_perfecto_no_se_frena(monkeypatch):
    """Facturado = pactado y el valor objetado no se pudo leer: el texto fijo
    trae una sola cifra repetida («$ 50.000») y el freno ampliado lo leía «sin
    una sola cifra». El motor escribe esa comparación con cifras comprobadas a
    un peso: no se frena."""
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
        return ("<argumento>LA IA NO DEBÍA ESCRIBIR</argumento>", "stub")

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "tarifa": {
            "contrato_numero": "S-13-1-03-1-04958",
            "eps": "FAMISANAR EPS",
            "codigo_cups": "890202",
            "descripcion": "CONSULTA DE PRIMERA VEZ",
            "modalidad": "VALOR FIJO",
            "tipo_tarifa": "VALOR_FIJO",
            "valor_pactado": 50000.0,
            "fuente_archivo": "ANEXO 3.0 FAMISANAR",
            "vigencia_desde": "2026-04-15",
            "vigencia_hasta": "2027-04-14",
        },
        "valor_facturado": 50000.0,
        "facturado_asumido": False,
        "valor_objetado": 50000.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": 50000.0,
        "recomendacion": {"accion": "DEFENDER_TOTAL", "titulo": "Coincide", "razon": ""},
    }
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel="TA0201 - DIFERENCIA EN TARIFA - CUPS 890202 - CONSULTA DE PRIMERA VEZ",
        valor_aceptado="0",
        numero_factura="HUS0000999914",
        fecha_radicacion="2026-09-15",
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, info_tarifa=info)
    )
    assert r.modelo_ia == "texto_fijo"
    assert "COINCIDE EXACTAMENTE CON LA TARIFA PACTADA" in r.dictamen
    assert not r.bloqueado_para_radicar


@pytest.mark.asyncio
async def test_la_autocritica_califica_con_el_cups_solo_si_el_escrito_lo_trae(monkeypatch):
    """Sin el CUPS en el escrito, «No se encontró el CUPS» le restaba puntos y la
    autocrítica corría sobre escritos que antes no tocaba."""
    import app.services.validador_dictamen as vd
    from tests.test_services.test_n10_el_regimen_en_la_autocritica import PRIMERA, _motor

    vistos: list = []
    original = vd.evaluar_dictamen

    def espia(*a, **k):
        vistos.append(k.get("cups_esperado"))
        return original(*a, **k)

    monkeypatch.setattr(vd, "evaluar_dictamen", espia)
    await _motor(monkeypatch, respuestas=[PRIMERA], refinada=PRIMERA)
    assert "883101" in vistos  # PRIMERA nombra el CUPS 883101
    vistos.clear()
    sin_cups = PRIMERA.replace("883101", "DEL SERVICIO")
    await _motor(monkeypatch, respuestas=[sin_cups], refinada=sin_cups)
    assert vistos and all(c is None for c in vistos)


def test_la_marca_sin_fecha_en_el_escrito_es_una_anotacion_del_prompt():
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA CL0101 CONFORME A LA TARIFA PACTADA DE "
        f"{NO_AFIRMAR_SIN_FECHA} EN EL CONTRATO {NO_AFIRMAR_SIN_FECHA}."
    )
    assert NO_AFIRMAR_SIN_FECHA in anotaciones_del_prompt(escrito)
    assert anotaciones_del_prompt("ESE HUS NO ACEPTA LA GLOSA CL0101.") == []


def test_los_perfiles_ya_no_piden_un_contrato_sin_fecha():
    from app.services import perfil_eps

    texto = repr(perfil_eps.__dict__)
    # 19-11-2026: los perfiles ya no nombran la marca, que la IA copiaba.
    assert "si no trae número de contrato o dice SIN CONTRATO, no nombres contrato" in texto
    assert "NO AFIRMAR" not in texto
