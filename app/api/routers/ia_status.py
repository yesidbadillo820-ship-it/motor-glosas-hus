"""Status y roles de los proveedores IA del motor.

Jun-2026 (decisión Yesid): los DICTÁMENES salen SOLO de Groq (primario)
+ Anthropic (calidad / casos complejos). Gemini quedó exclusivamente
como OCR/lector de PDFs escaneados; OpenRouter salió del proyecto.

GET /ia-status/proveedores
    Devuelve estado, modelo configurado, rol, y disponibilidad de cada
    proveedor (Anthropic, Gemini-OCR, Groq).

GET /ia-status/health-check
    Ping ligero a cada proveedor (1 token c/u) para verificar que
    realmente responden, no solo que la key existe.

Las dos son solo del SUPER_ADMIN desde el 19-10-2026: el proveedor y el
modelo de IA solo los ve el administrador (regla del 06-10).
"""

# NOTA (07-12-2026, Fase 3.4 de la auditoría): este módulo ya NO usa
# `from __future__ import annotations`. Con las anotaciones como texto, FastAPI 0.115
# no las resuelve a través del tope por minuto (@limiter.limit) y el motor no
# arranca («ForwardRef('UploadFile')»). Es lo mismo que ya dice credenciales.py.
import asyncio

import httpx
from fastapi import APIRouter, Depends, Request
from app.core.rate_limit import limiter

from app.api.deps import get_admin
from app.core.logging_utils import clave_para_log
from app.core.config import get_settings
from app.services.anthropic_endpoint import (
    postear_async,
    modelo_de_diagnostico,
    ruta_de_claude,
)
from app.models.db import UsuarioRecord


router = APIRouter(prefix="/ia-status", tags=["ia-status"])


def _cadena_groq() -> list[str]:
    """La cadena de modelos Groq que de verdad se va a intentar.

    Única fuente de verdad: `app/core/config.py`, pasada por el catálogo
    `app/services/modelos_groq.py` (el mismo filtro que usa GlosaService: sin
    repetidos, sin retirados, sin los que Groq ya no tiene activos). Nunca
    escribir acá el nombre de un modelo — ese fue el error que dejó a
    `llama-4-scout` figurando como primario durante dos semanas después de que
    Groq lo retiró.
    """
    from app.services import modelos_groq

    c = get_settings()
    return modelos_groq.cadena(
        (
            c.groq_model,
            c.groq_model_fallback_1,
            c.groq_model_fallback_2,
            c.groq_model_fallback_3,
        )
    )


PROVEEDORES_INFO = {
    "anthropic": {
        "nombre": "Anthropic Claude",
        "tipo": "premium",
        "rol": "Lee los PDF, redacta los casos difíciles y responde cuando Groq falla",
        "fortaleza": "Razonamiento jurídico fino, citas precisas y buena redacción legal",
        "tier": "De pago (créditos en dólares)",
        "modelos_disponibles": [
            "claude-sonnet-5",
            "claude-haiku-4-5",
            "claude-opus-4-7",
        ],
        "rate_limit": "Depende del plan de la cuenta (el básico: 50.000 tokens de entrada por minuto)",
        "console_url": "https://console.anthropic.com/settings/billing",
    },
    "gemini": {
        "nombre": "Google Gemini",
        "tipo": "free-tier",
        "rol": "Solo lee los PDF escaneados, cuando Claude no puede. No redacta escritos desde junio de 2026.",
        "fortaleza": "Lee PDF e imágenes gratis: evita gastar créditos de Claude en eso",
        "tier": "Plan gratis",
        # Igual que con Groq: el modelo se lee de la configuración, no se
        # escribe acá. `gemini-2.0-flash` y `gemini-1.5-*` ya fueron
        # retirados por Google y este panel los seguía ofreciendo.
        "modelos_disponibles": [get_settings().gemini_model],
        "rate_limit": "Flash: 15 por minuto y 1.500 por día · Pro: 2 por minuto y 50 por día",
        "console_url": "https://aistudio.google.com/apikey",
    },
    "groq": {
        "nombre": "Groq",
        "tipo": "free-fast",
        "rol": "Redacta los escritos (gratis y rápido). Claude entra en los casos difíciles o cuando Groq falla.",
        "fortaleza": "Muy rápido: de 200 a 400 tokens por segundo",
        "tier": "Gratis, con límite de uso",
        # La cadena NO se escribe acá: se lee de la configuración. Esta lista
        # estuvo dos semanas mostrando `llama-4-scout` como primario después
        # de que Groq lo retiró, porque el arreglo del 05-08 tocó config.py y
        # no este archivo. Un panel de diagnóstico que miente sobre la
        # configuración es peor que no tener panel. 19-08-2026.
        "modelos_disponibles": _cadena_groq(),
        "rate_limit": "30 por minuto en el plan gratis (cada modelo lleva su cuenta)",
        "console_url": "https://console.groq.com/keys",
    },
}


@router.get("/proveedores")
def listar_proveedores(
    # El proveedor y el modelo de IA solo los ve el administrador (regla del
    # 06-10); el gestor llegaba aquí con Ctrl+K → «Estado de IAs» (19-10).
    current_user: UsuarioRecord = Depends(get_admin),
):
    """Lista los 3 proveedores con su configuracion y disponibilidad
    actual (solo basado en env vars, no hace ping)."""
    cfg = get_settings()
    primary = (cfg.primary_ai or "groq").lower()
    # Espejo de la normalizacion de GlosaService: los proveedores
    # retirados del dictamen no pueden ser primary.
    if primary not in ("groq", "anthropic"):
        primary = "groq"

    estado: list[dict] = []
    for clave in ["anthropic", "gemini", "groq"]:
        info = dict(PROVEEDORES_INFO[clave])
        if clave == "anthropic":
            info["api_key_configurada"] = bool(cfg.anthropic_api_key)
            info["modelo_actual"] = cfg.anthropic_model
            info["clave"] = clave_para_log(cfg.anthropic_api_key)
        elif clave == "gemini":
            info["api_key_configurada"] = bool(cfg.gemini_api_key)
            info["modelo_actual"] = cfg.gemini_model
            info["clave"] = clave_para_log(cfg.gemini_api_key)
        else:  # groq
            info["api_key_configurada"] = bool(cfg.groq_api_key)
            info["modelo_actual"] = cfg.groq_model
            # Cadena interna de modelos Groq que se agota ANTES de saltar a
            # Anthropic. 19-10-2026: completa (antes cortaba en 3) y pasada por
            # el mismo catálogo que usa GlosaService._modelos_groq.
            info["modelos_cadena"] = _cadena_groq()
            info["modelos_disponibles"] = info["modelos_cadena"]
            info["clave"] = clave_para_log(cfg.groq_api_key)
        info["es_primary"] = clave == primary
        info["clave"] = clave
        estado.append(info)

    return {
        "primary_ai": primary,
        "proveedores": estado,
        "fallback_chain": _calcular_fallback_chain(cfg, primary),
    }


def _explicar_ping(e: Exception, proveedor: str) -> str:
    """Traduce el fallo del ping a algo accionable para el auditor.

    20-08-2026. Decía «The read operation timed out» y «[WinError 10054] Se ha
    forzado la interrupción de una conexión existente por el host remoto». El
    auditor no sabe qué es un WinError ni qué hacer con eso.
    """
    texto = str(e)
    if any(m in texto for m in ("10054", "10060", "ConnectError", "getaddrinfo")):
        return (
            f"La red del hospital no deja salir hacia {proveedor}. No es un "
            "problema del motor ni de la clave."
        )
    if "timed out" in texto.lower() or "Timeout" in texto:
        return (
            f"{proveedor} no contestó en 15 segundos. Puede ser lentitud "
            "momentánea: vuelva a tocar «Probar las tres ahora»."
        )
    if "401" in texto or "403" in texto or "API key" in texto:
        return f"{proveedor} rechazó la clave. Revise la línea correspondiente del .env."
    return texto[:150]


def _calcular_fallback_chain(cfg, primary: str) -> list[str]:
    """Construye la cadena real de fallback de DICTAMENES que usa
    GlosaService (espejo de la logica en glosa_service.py `_llamar_ia`).

    Jun-2026: solo Groq + Anthropic generan dictamenes. Gemini NO aparece
    aqui — quedo exclusivamente como OCR de PDFs escaneados.
    """
    chain = []
    disponibles = []
    if cfg.groq_api_key:
        disponibles.append("groq")
    if cfg.anthropic_api_key:
        disponibles.append("anthropic")

    # primary_ai legacy ("gemini"/"openrouter") se normaliza a groq en
    # GlosaService — reflejarlo aqui tambien.
    if primary not in ("groq", "anthropic"):
        primary = "groq"

    if primary in disponibles:
        chain.append(primary)
    # Orden de preferencia para fallbacks: Groq > Anthropic
    for prov in ("groq", "anthropic"):
        if prov in disponibles and prov not in chain:
            chain.append(prov)
    return chain


@router.get("/health-check")
# 07-12-2026 (Fase 3.4 de la auditoría de Yesid): tope por minuto. Esta revisión le pregunta a
# cada proveedor de IA; repetida en bucle, gasta cuota.
@limiter.limit("6/minute")
async def health_check(
    request: Request,
    current_user: UsuarioRecord = Depends(get_admin),
):
    """Ping ligero a cada proveedor (~1 token c/u) para verificar
    conectividad real. Mide latencia. Usa asyncio.gather para hacerlos
    en paralelo."""
    cfg = get_settings()
    resultados = {}

    async def _ping_anthropic():
        # En Vertex no hace falta la clave de Anthropic (se usa la de Google).
        if not cfg.anthropic_api_key and ruta_de_claude() != "vertex":
            return {"ok": False, "error": "no tiene clave configurada"}
        import time

        modelo_ping = modelo_de_diagnostico("claude-haiku-4-5")
        t0 = time.time()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                r = await postear_async(
                    {
                        "model": modelo_ping,
                        "max_tokens": 3,
                        "messages": [{"role": "user", "content": "ping"}],
                    },
                    api_key=cfg.anthropic_api_key,
                    timeout=httpx.Timeout(10.0),
                    cliente=client,
                )
            ms = int((time.time() - t0) * 1000)
            if r.status_code == 200:
                return {"ok": True, "latency_ms": ms, "modelo": modelo_ping}
            return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:150]}", "latency_ms": ms}
        except Exception as e:
            return {"ok": False, "error": str(e)[:150]}

    async def _ping_gemini():
        if not cfg.gemini_api_key:
            return {"ok": False, "error": "no tiene clave configurada"}
        from app.services.gemini_service import GeminiService

        # 20-08-2026. El ping usaba los 90 segundos por defecto del servicio.
        # Un «ping» que tarda minuto y medio no sirve de diagnóstico: el panel
        # se queda colgado y termina diciendo «The read operation timed out»,
        # que no le dice nada al auditor. Para esta pantalla, un proveedor que
        # no contesta cuatro palabras en 15 segundos está caído a efectos
        # prácticos, y eso es lo que hay que reportar.
        gs = GeminiService(api_key=cfg.gemini_api_key, default_model=cfg.gemini_model, timeout=15.0)
        import time

        t0 = time.time()
        try:
            res = await gs.health_check()
            ms = int((time.time() - t0) * 1000)
            res["latency_ms"] = ms
            return res
        except Exception as e:
            return {"ok": False, "error": _explicar_ping(e, "Gemini")}

    async def _ping_groq():
        if not cfg.groq_api_key:
            return {"ok": False, "error": "no tiene clave configurada"}
        import time

        t0 = time.time()
        # 19-10-2026: el ping va al modelo que de verdad escribe (el primero de
        # la cadena del catálogo), no a GROQ_MODEL tal cual.
        modelo_ping = _cadena_groq()[0]
        try:
            from groq import AsyncGroq

            g = AsyncGroq(api_key=cfg.groq_api_key, timeout=10.0)
            r = await g.chat.completions.create(
                model=modelo_ping,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=3,
                temperature=0,
            )
            ms = int((time.time() - t0) * 1000)
            return {
                "ok": True,
                "latency_ms": ms,
                "modelo": modelo_ping,
                "respuesta": (r.choices[0].message.content or "")[:50],
            }
        except Exception as e:
            return {"ok": False, "error": _explicar_ping(e, "Groq")}

    pings = await asyncio.gather(
        _ping_anthropic(),
        _ping_gemini(),
        _ping_groq(),
        return_exceptions=True,
    )
    resultados["anthropic"] = (
        pings[0] if not isinstance(pings[0], Exception) else {"ok": False, "error": str(pings[0])}
    )
    resultados["gemini"] = (
        pings[1] if not isinstance(pings[1], Exception) else {"ok": False, "error": str(pings[1])}
    )
    resultados["groq"] = (
        pings[2] if not isinstance(pings[2], Exception) else {"ok": False, "error": str(pings[2])}
    )

    todos_ok = all(r.get("ok") for r in resultados.values())
    alguno_ok = any(r.get("ok") for r in resultados.values())

    return {
        "todos_ok": todos_ok,
        "alguno_ok": alguno_ok,
        "primary_ai": cfg.primary_ai,
        "proveedores": resultados,
    }
