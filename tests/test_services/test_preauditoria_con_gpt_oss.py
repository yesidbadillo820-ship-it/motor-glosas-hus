"""El cruce clínico de la pre-auditoría con el modelo vigente de Groq.

19-10-2026. La pre-auditoría usaba llama-3.3-70b-versatile, que Groq retiró el
16-08-2026: desde entonces cada factura salía con el cruce clínico en ERROR. El
modelo vigente más rápido es openai/gpt-oss-20b, que es razonador: piensa antes
de contestar, y ese razonamiento sale del mismo `max_tokens` y del mismo reloj.
Por eso se le pide razonar poco y no devolver el razonamiento
(console.groq.com/docs/reasoning: `reasoning_effort` low/medium/high e
`include_reasoning`; `reasoning_format` no se acepta en gpt-oss).

Cliente falso: nada sale a internet.
"""

from __future__ import annotations

import asyncio
import json

import pytest

import app.services.preauditoria_cruce_clinico as cruce
from app.core.config import get_settings
from app.services import modelos_groq
from app.services.preauditoria_contrato import PayloadFactura

FACTURA = {
    "factura": "HUS500123",
    "eps": "COOSALUD",
    "atencion": {"tipo": "HOSPITALIZACION"},
    "items": [
        {
            "cups": "890201",
            "descripcion": "CONSULTA DE PRIMERA VEZ",
            "cantidad": 1,
            "valor_unitario": 60000,
            "valor_total": 60000,
        }
    ],
    "valor_total": 60000,
    "epicrisis": "Paciente valorada, egresa estable.",
}


@pytest.fixture(autouse=True)
def _memoria_limpia():
    modelos_groq._reiniciar_para_pruebas()
    yield
    modelos_groq._reiniciar_para_pruebas()


class _RespuestaFalsa:
    def __init__(self, cuerpo: dict, status_code: int = 200):
        self._cuerpo = cuerpo
        self.status_code = status_code
        self.text = json.dumps(cuerpo)

    def json(self):
        return self._cuerpo


def _cliente_falso(enviado: list, respuesta: dict):
    class _Cliente:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            enviado.append({"url": url, "json": json})
            return _RespuestaFalsa(respuesta)

    return _Cliente


def test_le_manda_a_groq_lo_que_pide_un_razonador(monkeypatch):
    import httpx

    enviado: list = []
    respuesta = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": '{"hallazgos":[{"item":"890201","motivo":"sin respaldo"}]}',
                }
            }
        ]
    }
    monkeypatch.setattr(httpx, "AsyncClient", _cliente_falso(enviado, respuesta))

    contenido = asyncio.run(
        cruce._llamar_groq(PayloadFactura(**FACTURA), 6.0, "openai/gpt-oss-20b")
    )

    (pedido,) = enviado
    cuerpo = pedido["json"]
    assert pedido["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert cuerpo["model"] == "openai/gpt-oss-20b"
    assert cuerpo["reasoning_effort"] == "low"
    assert cuerpo["include_reasoning"] is False
    assert "reasoning_format" not in cuerpo
    # El razonamiento sale del mismo cupo: el de antes (900) no alcanzaba.
    assert cuerpo["max_tokens"] >= 2000
    assert cuerpo["response_format"] == {"type": "json_object"}
    # Y el contenido se lee bien.
    assert json.loads(contenido)["hallazgos"][0]["item"] == "890201"


def test_un_modelo_que_no_razona_no_recibe_parametros_de_razonador():
    cuerpo = cruce._cuerpo_de_la_pregunta(PayloadFactura(**FACTURA), "modelo-de-una-pasada")
    assert "reasoning_effort" not in cuerpo
    assert "include_reasoning" not in cuerpo
    assert cuerpo["max_tokens"] == cruce.MAX_TOKENS_RESPUESTA


def test_si_el_env_dice_un_retirado_usa_el_rapido_vigente(monkeypatch):
    """El .env del PC puede traer PREAUDITORIA_MODELO=llama-3.3-70b-versatile."""
    monkeypatch.setenv("GROQ_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(get_settings(), "preauditoria_modelo", "llama-3.3-70b-versatile")
    usados: list[str] = []

    async def responde(payload, presupuesto, modelo):
        usados.append(modelo)
        return '{"hallazgos":[]}'

    monkeypatch.setattr(cruce, "_llamar_groq", responde)

    _alertas, parte = asyncio.run(
        cruce.cruzar_cups_contra_epicrisis(PayloadFactura(**FACTURA), 6.0)
    )

    assert usados == ["openai/gpt-oss-20b"]
    assert parte.estado == "OK"
    assert parte.modelo_utilizado == "openai/gpt-oss-20b"


def test_por_defecto_usa_el_modelo_de_la_configuracion(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "clave-de-prueba")
    usados: list[str] = []

    async def responde(payload, presupuesto, modelo):
        usados.append(modelo)
        return '{"hallazgos":[]}'

    monkeypatch.setattr(cruce, "_llamar_groq", responde)
    asyncio.run(cruce.cruzar_cups_contra_epicrisis(PayloadFactura(**FACTURA), 6.0))
    assert usados == [get_settings().preauditoria_modelo]
    assert usados[0] not in modelos_groq.RETIRADOS
