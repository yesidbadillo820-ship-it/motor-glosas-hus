"""Pruebas del punto único por donde el motor habla con Claude.

20-10-2026. Comprueban que:
- la ruta por defecto es "directo" y que por ahí sale el mismo POST de
  siempre a api.anthropic.com, con las cabeceras estándar (y el beta de
  caché cuando se pide);
- la ruta "vertex" no toca api.anthropic.com: usa el cliente de Vertex,
  traduce el nombre del modelo y devuelve la respuesta como si fuera httpx;
- un error de estado de Vertex (sin saldo / 401 / 429) se devuelve con su
  mismo código y cuerpo, para que la detección de cada sitio siga igual.

El SDK de Anthropic no está instalado en el contenedor (la ruta Vertex solo
corre en el PC), así que la rama Vertex se prueba con un cliente falso y un
módulo `anthropic` de mentira inyectado en sys.modules.
"""

import sys
import types

import httpx
import pytest

from app.core.config import get_settings
from app.services import anthropic_endpoint as ep


@pytest.fixture
def ruta_directa(monkeypatch):
    monkeypatch.setattr(get_settings(), "ia_ruta_claude", "directo", raising=False)


@pytest.fixture
def ruta_vertex(monkeypatch):
    monkeypatch.setattr(get_settings(), "ia_ruta_claude", "vertex", raising=False)
    monkeypatch.setattr(get_settings(), "vertex_project_id", "proyecto-x", raising=False)
    monkeypatch.setattr(get_settings(), "vertex_region", "us-east5", raising=False)


# ─── Piezas puras ────────────────────────────────────────────────────────


def test_ruta_por_defecto_es_directo(monkeypatch):
    monkeypatch.setattr(get_settings(), "ia_ruta_claude", "", raising=False)
    assert ep.ruta_de_claude() == "directo"


def test_ruta_vertex_se_reconoce(ruta_vertex):
    assert ep.ruta_de_claude() == "vertex"


def test_ruta_desconocida_cae_en_directo(monkeypatch):
    monkeypatch.setattr(get_settings(), "ia_ruta_claude", "lo-que-sea", raising=False)
    assert ep.ruta_de_claude() == "directo"


def test_modelo_con_fecha_usa_arroba_en_vertex():
    assert ep.modelo_para_vertex("claude-haiku-4-5-20251001") == "claude-haiku-4-5@20251001"


def test_modelo_sin_fecha_pasa_igual():
    assert ep.modelo_para_vertex("claude-sonnet-5") == "claude-sonnet-5"
    assert ep.modelo_para_vertex("claude-opus-4-7") == "claude-opus-4-7"


def test_modelo_de_dictamen_usa_el_fijado_en_env(monkeypatch):
    monkeypatch.setattr(get_settings(), "anthropic_model", "claude-sonnet-5", raising=False)
    monkeypatch.setattr(
        get_settings(), "vertex_anthropic_model", "claude-sonnet-5@20260101", raising=False
    )
    # El modelo de dictamen de siempre se mapea al id exacto del Model Garden…
    assert ep.modelo_para_vertex("claude-sonnet-5") == "claude-sonnet-5@20260101"
    # …pero un modelo distinto (un override) no se toca (solo la fecha).
    assert ep.modelo_para_vertex("claude-opus-4-7") == "claude-opus-4-7"


def test_respuesta_vertex_imita_a_httpx():
    r = ep._RespuestaVertex(200, {"content": [{"type": "text", "text": "hola"}]})
    assert r.status_code == 200
    assert r.json()["content"][0]["text"] == "hola"
    assert "hola" in r.text
    assert r.raise_for_status() is r  # 200 no levanta

    err = ep._RespuestaVertex(400, {"error": {"message": "credit balance is too low"}})
    assert err.status_code == 400
    assert "credit" in err.json()["error"]["message"]
    with pytest.raises(httpx.HTTPStatusError):
        err.raise_for_status()


def test_error_de_estado_de_vertex_conserva_codigo_y_cuerpo():
    class _ErrFalso(Exception):
        status_code = 429
        body = {"error": {"type": "rate_limit", "message": "slow down"}}

    r = ep._respuesta_de_error_vertex(_ErrFalso())
    assert r.status_code == 429
    assert r.json()["error"]["message"] == "slow down"


# ─── Ruta directa: sigue siendo el mismo POST a api.anthropic.com ─────────


@pytest.mark.asyncio
async def test_directo_async_postea_a_anthropic_con_cabeceras(ruta_directa, monkeypatch):
    capturado = {}

    async def _post(self, url, **k):
        capturado["url"] = url
        capturado["headers"] = k.get("headers")
        capturado["json"] = k.get("json")
        return httpx.Response(200, json={"content": [{"type": "text", "text": "ok"}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)

    payload = {"model": "claude-sonnet-5", "max_tokens": 10, "messages": []}
    r = await ep.postear_async(
        payload,
        api_key="sk-prueba",
        timeout=httpx.Timeout(5.0),
        extra_headers={"anthropic-beta": "extended-cache-ttl-2025-04-11"},
    )
    assert r.status_code == 200
    assert capturado["url"] == ep.ANTHROPIC_URL
    assert capturado["headers"]["x-api-key"] == "sk-prueba"
    assert capturado["headers"]["anthropic-version"] == ep.ANTHROPIC_VERSION
    assert capturado["headers"]["anthropic-beta"] == "extended-cache-ttl-2025-04-11"
    assert capturado["json"] is payload


def test_directo_sync_postea_a_anthropic(ruta_directa, monkeypatch):
    capturado = {}

    def _post(self, url, **k):
        capturado["url"] = url
        capturado["headers"] = k.get("headers")
        return httpx.Response(200, json={"content": []})

    monkeypatch.setattr(httpx.Client, "post", _post)

    r = ep.postear_sync(
        {"model": "claude-haiku-4-5-20251001", "max_tokens": 4, "messages": []},
        api_key="sk-prueba",
        timeout=httpx.Timeout(3.0),
    )
    assert r.status_code == 200
    assert capturado["url"] == ep.ANTHROPIC_URL
    assert capturado["headers"]["x-api-key"] == "sk-prueba"


# ─── Ruta Vertex: NO toca api.anthropic.com ───────────────────────────────


@pytest.fixture
def anthropic_falso(monkeypatch):
    """Inyecta un módulo `anthropic` de mentira (el real no está en el
    contenedor) con la clase de error que la rama Vertex atrapa."""
    mod = types.ModuleType("anthropic")

    class APIStatusError(Exception):
        def __init__(self, status_code=502, body=None, message=""):
            super().__init__(message)
            self.status_code = status_code
            self.body = body
            self.message = message

    mod.APIStatusError = APIStatusError
    monkeypatch.setitem(sys.modules, "anthropic", mod)
    return mod


@pytest.mark.asyncio
async def test_vertex_no_toca_anthropic_y_traduce_el_modelo(
    ruta_vertex, anthropic_falso, monkeypatch
):
    llamada = {}

    class _MsgFalso:
        def model_dump(self, mode="json"):
            return {
                "content": [{"type": "text", "text": "desde vertex"}],
                "stop_reason": "end_turn",
            }

    class _MessagesFalso:
        async def create(self, **kw):
            llamada.update(kw)
            return _MsgFalso()

    class _ClienteFalso:
        messages = _MessagesFalso()

    monkeypatch.setattr(ep, "_cliente_vertex", lambda asincrono: _ClienteFalso())
    # Si algo intentara salir por httpx a Anthropic, que reviente la prueba.
    monkeypatch.setattr(
        httpx.AsyncClient,
        "post",
        lambda *a, **k: pytest.fail("la ruta Vertex no debe tocar api.anthropic.com"),
    )

    r = await ep.postear_async(
        {"model": "claude-haiku-4-5-20251001", "max_tokens": 4, "messages": []},
        api_key="no-importa",
        timeout=httpx.Timeout(5.0),
    )
    assert r.status_code == 200
    assert r.json()["content"][0]["text"] == "desde vertex"
    # El modelo con fecha se tradujo a la forma de Vertex.
    assert llamada["model"] == "claude-haiku-4-5@20251001"


@pytest.mark.asyncio
async def test_vertex_error_de_saldo_se_mapea(ruta_vertex, anthropic_falso, monkeypatch):
    class _MessagesFalso:
        async def create(self, **kw):
            raise anthropic_falso.APIStatusError(
                status_code=400,
                body={"error": {"message": "credit balance is too low"}},
            )

    class _ClienteFalso:
        messages = _MessagesFalso()

    monkeypatch.setattr(ep, "_cliente_vertex", lambda asincrono: _ClienteFalso())

    r = await ep.postear_async(
        {"model": "claude-sonnet-5", "max_tokens": 4, "messages": []},
        api_key="no-importa",
        timeout=httpx.Timeout(5.0),
    )
    assert r.status_code == 400
    assert "credit" in r.json()["error"]["message"]


# ─── El modelo del ping de diagnóstico ────────────────────────────────────


def test_diagnostico_directo_usa_el_modelo_que_se_le_pasa(ruta_directa):
    assert ep.modelo_de_diagnostico("claude-haiku-4-5") == "claude-haiku-4-5"


def test_diagnostico_vertex_usa_el_modelo_fijado(ruta_vertex, monkeypatch):
    monkeypatch.setattr(
        get_settings(), "vertex_anthropic_model", "claude-sonnet-5-5", raising=False
    )
    # En Vertex el ping prueba el modelo que de verdad se usa, no el Haiku.
    assert ep.modelo_de_diagnostico("claude-haiku-4-5") == "claude-sonnet-5-5"


def test_diagnostico_vertex_sin_modelo_fijado_cae_al_default(ruta_vertex, monkeypatch):
    monkeypatch.setattr(get_settings(), "vertex_anthropic_model", "", raising=False)
    assert ep.modelo_de_diagnostico("claude-haiku-4-5") == "claude-haiku-4-5"
