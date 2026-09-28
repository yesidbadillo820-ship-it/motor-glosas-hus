"""El mapa de folios armado por Groq con el texto extraído de los PDF.

28-09-2026 — decisión de Yesid, sexta corrida de la HUS0000538275. Si
Anthropic (la red del hospital le corta la conexión) y Gemini (sin saldo) no
responden, el mapa de folios del auditor forense lo arma Groq con el texto ya
extraído de los PDF, el mismo que Groq recibe para escribir el dictamen. No
lee escaneados, y la pantalla lo dice.

Vive aparte del auditor forense a propósito: allá se llama a Anthropic, y una
prueba vigila que ninguna llamada de ese archivo le mande `temperature` (la
generación actual de Anthropic contesta 400). A Groq sí se le manda, en 0.
"""

from __future__ import annotations

import logging
import os

import httpx

from app.core.config import espera_maxima
from app.services import auditor_forense as af

logger = logging.getLogger("motor_glosas")


async def mapa_con_groq(factura: str, pregunta: str, texto: str) -> dict:
    """El mapa de folios armado por Groq con el texto extraído de los PDF.

    Tiene su propia llave en la caché: cuando Anthropic o Gemini vuelvan, su
    mapa (que sí lee los PDF enteros y los escaneados) no queda tapado por
    este.
    """
    if not (texto or "").strip():
        return {"html": "", "error": "sin texto extraído de los soportes"}
    from app.core.config import get_settings

    ajustes = get_settings()
    clave = os.getenv("GROQ_API_KEY", "") or (ajustes.groq_api_key or "")
    if not clave:
        return {"html": "", "error": "sin clave de Groq"}
    modelo = ajustes.groq_model
    cache_key = af._clave_cache_forense(factura, pregunta, None, texto, f"groq/{modelo}/texto")
    cached = af._buscar_cache_forense(cache_key)
    if cached:
        return {"html": cached["html"], "modelo": cached["modelo"], "cache_hit": True}
    user = (
        "SOPORTES DOCUMENTALES (TEXTO EXTRAÍDO DE LOS PDF; no incluye los escaneados). "
        "Las marcas «--- PÁG n ---» las puso el motor al extraer el texto: son la página "
        "del PDF, no un folio impreso.\n\n"
        f"{texto[:60000]}\n\n---\n\nFACTURA: {factura}\n\nCONSULTA DEL GESTOR:\n"
        f"{pregunta.strip()}\n\nResponde según el formato HTML del system prompt."
    )
    try:
        timeout = httpx.Timeout(connect=10.0, read=espera_maxima(120.0), write=30.0, pool=10.0)
        async with httpx.AsyncClient(timeout=timeout) as cliente:
            resp = await cliente.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"},
                json={
                    "model": modelo,
                    "temperature": 0.0,
                    "max_tokens": 8000,
                    "messages": [
                        {"role": "system", "content": af.SYSTEM_AUDITOR_FORENSE},
                        {"role": "user", "content": user},
                    ],
                },
            )
        if resp.status_code != 200:
            return {"html": "", "error": f"HTTP {resp.status_code}: {resp.text[:200]}"}
        html = resp.json()["choices"][0]["message"].get("content") or ""
    except Exception as e:
        logger.warning(f"[AUDITOR-FORENSE] Groq-texto fallo: {type(e).__name__}: {e}")
        return {"html": "", "error": f"{type(e).__name__}: {e}"[:200]}
    if not html.strip():
        return {"html": "", "error": "Groq devolvió respuesta vacía"}
    modelo_usado = f"groq/{modelo}/forense-texto"
    logger.info(f"[AUDITOR-FORENSE] OK Groq-texto factura={factura}")
    af._guardar_cache_forense(cache_key, html, modelo_usado)
    return {"html": html, "modelo": modelo_usado, "cache_hit": False}
