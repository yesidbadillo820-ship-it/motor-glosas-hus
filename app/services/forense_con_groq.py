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
import re

import httpx

from app.core.config import espera_maxima
from app.services import auditor_forense as af

logger = logging.getLogger("motor_glosas")


# Revisión del 28-09: con el prompt del auditor forense (informe HTML de
# cuatro secciones) Groq podía contestar en otro formato, y entonces entraba
# el informe entero, con normas y conclusiones. Aquí se le pide solo la
# evidencia, en viñetas; lo que no sea viñeta se descarta.
SYSTEM_MAPA_CON_TEXTO = """Eres un auditor médico forense de un hospital colombiano. Recibes el TEXTO extraído de los soportes de una factura, no los PDF. Tu única tarea es listar la evidencia que sirve para responder la objeción de la entidad.

REGLAS:
1. Solo lo que aparezca literalmente en el texto. Si algo no está, no lo digas.
2. Las marcas «--- PÁG n ---» las puso el sistema al extraer el texto: son la página del PDF, no un folio impreso. Escribe «PÁG n», nunca «FOLIO n».
3. Nada de normas, artículos, conclusiones ni recomendaciones.
4. Responde SOLO con viñetas, una por hallazgo, así:
• NOMBRE DEL SOPORTE — PÁG n — FECHA (si aparece): lo que acredita, en una línea.
5. Si el texto no trae nada útil para la objeción, responde exactamente: SIN HALLAZGOS."""

# Lo que se le manda: el tope por minuto de Groq también lo gasta el dictamen,
# que va justo después.
_TOPE_TEXTO = 24000
_TOPE_RESPUESTA = 3000
_VINETA = re.compile(r"^\s*(?:[•*·]|-(?=\s))\s*")


def _solo_vinetas(respuesta: str) -> str:
    renglones = []
    # Una lista en HTML también son viñetas.
    texto = re.sub(r"<li[^>]*>", "\n• ", respuesta or "", flags=re.IGNORECASE)
    for linea in re.sub(r"<[^>]+>", "\n", texto).splitlines():
        if _VINETA.match(linea) and linea.strip(" •*·-"):
            renglones.append("• " + _VINETA.sub("", linea).strip())
    return "\n".join(renglones)


async def mapa_con_groq(factura: str, pregunta: str, texto: str) -> dict:
    """El mapa de folios armado por Groq con el texto extraído de los PDF.

    Devuelve {"texto": viñetas, "modelo", "cache_hit"} o {"error"}. Tiene su
    propia llave en la caché: cuando Anthropic o Gemini vuelvan, su mapa (que
    sí lee los PDF enteros y los escaneados) no queda tapado por este.
    """
    if not (texto or "").strip():
        return {"error": "sin texto extraído de los soportes"}
    from app.core.config import get_settings

    ajustes = get_settings()
    clave = os.getenv("GROQ_API_KEY", "") or (ajustes.groq_api_key or "")
    if not clave:
        return {"error": "sin clave de Groq"}
    # 19-10-2026: el mismo modelo que la cadena del dictamen (sin retirados ni
    # los que Groq ya no tenga activos), no GROQ_MODEL tal cual.
    from app.services import modelos_groq

    modelo = modelos_groq.cadena(
        (
            ajustes.groq_model,
            ajustes.groq_model_fallback_1,
            ajustes.groq_model_fallback_2,
            ajustes.groq_model_fallback_3,
        )
    )[0]
    cache_key = af._clave_cache_forense(factura, pregunta, None, texto, f"groq/{modelo}/texto")
    cached = af._buscar_cache_forense(cache_key)
    if cached:
        return {"texto": cached["html"], "modelo": cached["modelo"], "cache_hit": True}
    user = (
        f"TEXTO DE LOS SOPORTES DE LA FACTURA {factura} (no incluye los escaneados):\n\n"
        f"{texto[:_TOPE_TEXTO]}\n\n---\n\nOBJECIÓN DE LA ENTIDAD Y LO QUE SE PIDE:\n"
        f"{pregunta.strip()}"
    )
    cuerpo = {
        "model": modelo,
        "temperature": 0.0,
        "max_tokens": _TOPE_RESPUESTA,
        "messages": [
            {"role": "system", "content": SYSTEM_MAPA_CON_TEXTO},
            {"role": "user", "content": user},
        ],
    }
    if "gpt-oss" in modelo:
        # Razonador: con el esfuerzo por defecto se puede gastar la respuesta
        # pensando y devolver el contenido vacío.
        cuerpo["reasoning_effort"] = "low"
    try:
        timeout = httpx.Timeout(connect=10.0, read=espera_maxima(120.0), write=30.0, pool=10.0)
        async with httpx.AsyncClient(timeout=timeout) as cliente:
            resp = await cliente.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"},
                json=cuerpo,
            )
        if resp.status_code != 200:
            error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            logger.warning(f"[AUDITOR-FORENSE] Groq-texto fallo: {error}")
            return {"error": error}
        opcion = resp.json()["choices"][0]
        respuesta = opcion["message"].get("content") or ""
    except Exception as e:
        logger.warning(f"[AUDITOR-FORENSE] Groq-texto fallo: {type(e).__name__}: {e}")
        return {"error": f"{type(e).__name__}: {e}"[:200]}
    vinetas = _solo_vinetas(respuesta)
    if not vinetas:
        motivo = (
            "sin hallazgos"
            if "SIN HALLAZGOS" in respuesta.upper()
            else f"respuesta sin viñetas (fin: {opcion.get('finish_reason')})"
        )
        logger.warning(f"[AUDITOR-FORENSE] Groq-texto sin mapa: {motivo}")
        return {"error": f"Groq {motivo}"}
    modelo_usado = f"groq/{modelo}/forense-texto"
    logger.info(f"[AUDITOR-FORENSE] OK Groq-texto factura={factura}")
    af._guardar_cache_forense(cache_key, vinetas, modelo_usado)
    return {"texto": vinetas, "modelo": modelo_usado, "cache_hit": False}
