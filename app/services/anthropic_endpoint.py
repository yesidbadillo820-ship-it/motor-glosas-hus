"""Punto único por donde el motor habla con Claude.

20-10-2026. La red del HUS corta la conexión segura con `api.anthropic.com`
(y con `bedrock-runtime` de Amazon), pero SÍ alcanza
`us-east5-…googleapis.com`. Google aloja los mismos modelos Claude en Vertex
AI. Este módulo deja mandar las MISMAS llamadas a Claude por Vertex
(`IA_RUTA_CLAUDE="vertex"`) sin cambiar lo que cada sitio arma como pedido ni
cómo lee la respuesta: devuelve algo que se comporta como la respuesta de
`httpx` (tiene `.status_code`, `.json()`, `.text` y `.raise_for_status()`).

En `"directo"` —el valor por defecto, y lo que corre en el contenedor de
GitHub y en las pruebas— hace exactamente el `httpx.post` de siempre a
`api.anthropic.com`, byte por byte, así que no cambia nada.

El día que se vuelva a abrir Anthropic directo, se devuelve con un solo dato
del `.env` (`IA_RUTA_CLAUDE=directo`), sin tocar código.

09-12-2026 (P-295, G-73). Por ser el punto único, aquí también se cuida la plata
(`gasto_de_claude`): antes de cada llamada se mira el tope del mes (US$ 50, lo que dijo
Yesid) y, si ya se llegó, la llamada no sale; y cada llamada que contesta queda anotada
con lo que costó, para que la suma del mes sea la de verdad.
"""

from __future__ import annotations

import json
import re
import threading
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.services import gasto_de_claude

# La dirección de siempre (ruta "directo"). Antes estaba repetida como cadena
# en los doce sitios que llaman a Claude; ahora vive acá, en un solo lugar.
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"

# Un id de modelo con fecha al final (claude-haiku-4-5-20251001) se escribe en
# Vertex con @ en vez del último guion (claude-haiku-4-5@20251001). Los demás
# van igual (sin prefijo, a diferencia de Amazon Bedrock).
_RE_MODELO_CON_FECHA = re.compile(r"^(.*)-(\d{8})$")

# Clientes de Vertex, creados una sola vez por (proyecto, región). El cliente
# síncrono y el asíncrono son objetos distintos del SDK.
_clientes_vertex: dict[tuple[str, str, bool], Any] = {}
_candado_clientes = threading.Lock()


def ruta_de_claude() -> str:
    """'vertex' o 'directo' (lo segundo si el valor no se reconoce)."""
    valor = (get_settings().ia_ruta_claude or "").strip().lower()
    return "vertex" if valor == "vertex" else "directo"


def modelo_para_vertex(modelo: str) -> str:
    """Traduce el nombre del modelo Claude al que entiende Vertex.

    - Si en el `.env` se fijó `VERTEX_ANTHROPIC_MODEL` y el pedido usa el
      modelo de dictamen de siempre (`anthropic_model`), manda el del `.env`
      (así el auditor fija el id EXACTO que su Model Garden le muestre, sin
      que tengamos que adivinarlo).
    - Un id con fecha (…-20251001) pasa a la forma de Vertex (…@20251001).
    - Cualquier otro va tal cual.
    """
    s = get_settings()
    pedido = (modelo or "").strip()
    if s.vertex_anthropic_model and pedido == (s.anthropic_model or "").strip():
        return s.vertex_anthropic_model.strip()
    m = _RE_MODELO_CON_FECHA.match(pedido)
    if m:
        return f"{m.group(1)}@{m.group(2)}"
    return pedido


def modelo_de_diagnostico(modelo_directo: str) -> str:
    """El modelo con el que el Diagnóstico hace el ping.

    En la ruta directa es el que se le pasa (un Haiku barato). En Vertex, el
    modelo que DE VERDAD usa el motor (`VERTEX_ANTHROPIC_MODEL`) si está
    fijado: así el ping prueba lo que se va a usar y no un modelo que podría
    no estar habilitado en el Model Garden del proyecto.
    """
    if ruta_de_claude() == "vertex":
        vertex_modelo = (get_settings().vertex_anthropic_model or "").strip()
        if vertex_modelo:
            return vertex_modelo
    return modelo_directo


class _RespuestaVertex:
    """Imita lo justo de una respuesta de `httpx` para que los sitios que
    llaman a Claude no noten la diferencia: leen `.status_code`, `.json()`,
    `.text` y, algunos, `.raise_for_status()`."""

    def __init__(self, status_code: int, data: dict, text: str | None = None):
        self.status_code = status_code
        self._data = data
        self.text = text if text is not None else json.dumps(data, ensure_ascii=False)

    def json(self) -> dict:
        return self._data

    def raise_for_status(self) -> "_RespuestaVertex":
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code} desde Vertex",
                request=httpx.Request("POST", ANTHROPIC_URL),
                response=httpx.Response(self.status_code, text=self.text),
            )
        return self


def _headers_directo(api_key: str, extra_headers: dict | None) -> dict:
    headers = {
        "x-api-key": api_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def _cliente_vertex(asincrono: bool):
    s = get_settings()
    clave = (s.vertex_project_id or "", s.vertex_region or "us-east5", asincrono)
    cliente = _clientes_vertex.get(clave)
    if cliente is not None:
        return cliente
    with _candado_clientes:
        cliente = _clientes_vertex.get(clave)
        if cliente is not None:
            return cliente
        # Import perezoso: el SDK de Anthropic con el extra [vertex] solo hace
        # falta en el PC con la ruta "vertex". El contenedor de GitHub corre
        # en "directo" y no lo tiene instalado; por eso no se importa arriba.
        if asincrono:
            from anthropic import AsyncAnthropicVertex

            cliente = AsyncAnthropicVertex(project_id=clave[0], region=clave[1])
        else:
            from anthropic import AnthropicVertex

            cliente = AnthropicVertex(project_id=clave[0], region=clave[1])
        _clientes_vertex[clave] = cliente
        return cliente


def _kwargs_para_vertex(payload: dict) -> dict:
    """El cuerpo que arma cada sitio (con `model` adentro) al formato del
    SDK de Vertex (el `model` traducido va como argumento; el SDK lo mete en
    la URL y añade el `anthropic_version` de Vertex por su cuenta)."""
    kwargs = dict(payload)
    kwargs["model"] = modelo_para_vertex(str(payload.get("model", "")))
    return kwargs


def _respuesta_de_error_vertex(exc) -> _RespuestaVertex:
    """Un error de estado del SDK (400 sin saldo, 401, 429…) se devuelve como
    una respuesta con ese mismo `status_code` y `body`, para que la detección
    de saldo / 429 / 400 de cada sitio siga funcionando igual."""
    status = getattr(exc, "status_code", 502) or 502
    cuerpo = getattr(exc, "body", None)
    if not isinstance(cuerpo, dict):
        cuerpo = {"error": {"message": str(getattr(exc, "message", exc))}}
    return _RespuestaVertex(status, cuerpo)


def postear_sync(
    payload: dict,
    *,
    api_key: str,
    timeout: Any,
    extra_headers: dict | None = None,
):
    """POST síncrono a Claude por la ruta configurada. Devuelve la respuesta
    de `httpx` (ruta directa) o un adaptador equivalente (ruta Vertex).

    Con el tope del mes alcanzado no sale nada: devuelve la respuesta del tope (402).
    """
    tope = gasto_de_claude.tope_alcanzado()
    if tope:
        return gasto_de_claude.respuesta_de_tope(tope, ANTHROPIC_URL)
    inicio = time.monotonic()
    respuesta = _postear_sync(
        payload, api_key=api_key, timeout=timeout, extra_headers=extra_headers
    )
    gasto_de_claude.anotar(payload, respuesta, int((time.monotonic() - inicio) * 1000))
    return respuesta


def _postear_sync(
    payload: dict,
    *,
    api_key: str,
    timeout: Any,
    extra_headers: dict | None = None,
):
    if ruta_de_claude() == "vertex":
        import anthropic

        cliente = _cliente_vertex(asincrono=False)
        try:
            msg = cliente.messages.create(
                **_kwargs_para_vertex(payload),
                extra_headers=extra_headers or None,
            )
        except anthropic.APIStatusError as exc:
            return _respuesta_de_error_vertex(exc)
        return _RespuestaVertex(200, msg.model_dump(mode="json"))

    with httpx.Client(timeout=timeout) as client:
        return client.post(
            ANTHROPIC_URL,
            headers=_headers_directo(api_key, extra_headers),
            json=payload,
        )


async def postear_async(
    payload: dict,
    *,
    api_key: str,
    timeout: Any,
    extra_headers: dict | None = None,
    cliente: httpx.AsyncClient | None = None,
):
    """POST asíncrono a Claude por la ruta configurada.

    `cliente` permite reusar un `httpx.AsyncClient` ya abierto (lo hace el
    asistente maestro, que llama en bucle de turnos). En la ruta Vertex ese
    cliente se ignora: el SDK usa el suyo.

    Con el tope del mes alcanzado no sale nada: devuelve la respuesta del tope (402).
    """
    tope = gasto_de_claude.tope_alcanzado()
    if tope:
        return gasto_de_claude.respuesta_de_tope(tope, ANTHROPIC_URL)
    inicio = time.monotonic()
    respuesta = await _postear_async(
        payload, api_key=api_key, timeout=timeout, extra_headers=extra_headers, cliente=cliente
    )
    gasto_de_claude.anotar(payload, respuesta, int((time.monotonic() - inicio) * 1000))
    return respuesta


async def _postear_async(
    payload: dict,
    *,
    api_key: str,
    timeout: Any,
    extra_headers: dict | None = None,
    cliente: httpx.AsyncClient | None = None,
):
    if ruta_de_claude() == "vertex":
        import anthropic

        cliente_vertex = _cliente_vertex(asincrono=True)
        try:
            msg = await cliente_vertex.messages.create(
                **_kwargs_para_vertex(payload),
                extra_headers=extra_headers or None,
            )
        except anthropic.APIStatusError as exc:
            return _respuesta_de_error_vertex(exc)
        return _RespuestaVertex(200, msg.model_dump(mode="json"))

    if cliente is not None:
        return await cliente.post(
            ANTHROPIC_URL,
            headers=_headers_directo(api_key, extra_headers),
            json=payload,
        )
    async with httpx.AsyncClient(timeout=timeout) as client:
        return await client.post(
            ANTHROPIC_URL,
            headers=_headers_directo(api_key, extra_headers),
            json=payload,
        )
