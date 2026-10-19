"""Con la red del HUS cortando a Anthropic, cada glosa grande perdía un minuto.

19-10-2026. Yesid: «mas de 2 minutos para procesar una glosa». Era una CL0101
de COOSALUD por $10.586.060, y el resultado salió «groq/openai/gpt-oss-120b
[degradado]». Las glosas de $10 millones o más se mandan a Claude
(R-CEREBRO #5), y la red del hospital corta Anthropic desde el 28-09. Cada
llamada hacía tres intentos (conexión de hasta 15 s y esperas de 2, 4 y 6 s)
antes de pasar a Groq. Eso se repetía en el dictamen, en el segundo intento, en
la autocrítica y en la glosa siguiente.

El auditor forense ya recordaba 10 minutos que un proveedor estaba caído; el
dictamen no. Estas pruebas corren la llamada de verdad con una red de mentira.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.services import glosa_service as gs


class _RedCortada:
    """Un httpx.AsyncClient cuya conexión siempre la corta el otro lado."""

    llamadas = 0

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, *a, **k):
        type(self).llamadas += 1
        raise httpx.ConnectError("")


class _Contesta(_RedCortada):
    async def post(self, *a, **k):
        type(self).llamadas += 1
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "Respuesta completa."}],
                "stop_reason": "end_turn",
                "usage": {},
            },
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
        )


@pytest.fixture
def servicio(monkeypatch):
    gs._olvidar_anthropic_sin_red()
    _RedCortada.llamadas = 0

    async def _sin_espera(*a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", _sin_espera)
    s = gs.GlosaService.__new__(gs.GlosaService)
    s.anthropic_key = "sk-prueba"
    s.anthropic_model = "modelo-de-prueba"
    yield s
    gs._olvidar_anthropic_sin_red()


async def test_la_primera_vez_se_intenta_tres_veces(servicio, monkeypatch):
    """Un corte suelto se reintenta (lo que se arregló el 10-09 sigue igual)."""
    monkeypatch.setattr(gs.httpx, "AsyncClient", _RedCortada)
    with pytest.raises(RuntimeError, match="3 intentos"):
        await servicio._llamar_anthropic("sistema", "usuario")
    assert _RedCortada.llamadas == 3


async def test_despues_no_se_insiste_durante_diez_minutos(servicio, monkeypatch):
    monkeypatch.setattr(gs.httpx, "AsyncClient", _RedCortada)
    with pytest.raises(RuntimeError):
        await servicio._llamar_anthropic("sistema", "usuario")
    antes = _RedCortada.llamadas
    for _ in range(3):  # el segundo intento, la autocrítica, la glosa siguiente
        with pytest.raises(RuntimeError, match="sin conexión"):
            await servicio._llamar_anthropic("sistema", "usuario")
    assert _RedCortada.llamadas == antes, "volvió a salir a la red con Anthropic caído"


async def test_pasados_los_diez_minutos_se_vuelve_a_probar(servicio, monkeypatch):
    monkeypatch.setattr(gs.httpx, "AsyncClient", _RedCortada)
    with pytest.raises(RuntimeError):
        await servicio._llamar_anthropic("sistema", "usuario")
    gs._anthropic_sin_red["hasta"] = 0.0  # pasaron los 10 minutos
    _RedCortada.llamadas = 0
    with pytest.raises(RuntimeError, match="3 intentos"):
        await servicio._llamar_anthropic("sistema", "usuario")
    assert _RedCortada.llamadas == 3


async def test_cuando_contesta_se_olvida_que_estuvo_caido(servicio, monkeypatch):
    gs._anotar_anthropic_sin_red("ConnectError")
    gs._anthropic_sin_red["hasta"] = 0.0
    monkeypatch.setattr(gs.httpx, "AsyncClient", _Contesta)
    texto, modelo = await servicio._llamar_anthropic("sistema", "usuario")
    assert texto == "Respuesta completa." and modelo.startswith("anthropic/")
    assert gs._anthropic_sigue_sin_red() == ""


async def test_un_error_que_no_es_de_la_red_no_lo_marca(servicio, monkeypatch):
    """Una clave mala o un 529 no se arreglan esperando 10 minutos sin probar."""

    class _Rechaza(_RedCortada):
        async def post(self, *a, **k):
            return httpx.Response(
                401,
                json={"error": {"message": "invalid x-api-key"}},
                request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
            )

    monkeypatch.setattr(gs.httpx, "AsyncClient", _Rechaza)
    with pytest.raises(RuntimeError):
        await servicio._llamar_anthropic("sistema", "usuario")
    assert gs._anthropic_sigue_sin_red() == ""
