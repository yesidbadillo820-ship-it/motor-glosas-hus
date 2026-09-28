"""Monkey patch: cadena de fallback de PDFs para GlosaService.

Problema:
    El archivo glosa_service.py es demasiado grande (>100KB) para
    editarse via tooling MCP. Para corregir el bug critico "la IA
    deja de leer PDFs cuando Anthropic falla", aplicamos un parche
    en runtime que envuelve `_llamar_anthropic_multimodal` con una
    cadena de 3 niveles que PRESERVA los PDFs en cada nivel:

        Nivel A: Anthropic Claude (PDF nativo)
              -> si falla:
        Nivel B: Gemini Flash (PDF nativo, gratis)
              -> si falla:
        Nivel C: Gemini Vision (PDFs convertidos a PNGs)

    Solo si los 3 niveles fallan se levanta excepcion para que el
    caller decida (ej. cae a modo solo-texto).

Aplicacion:
    Llamar `apply()` una sola vez al iniciar la app (idempotente).
    Lo hace `app/api/routers/__init__.py` cuando los routers se
    cargan por primera vez.
"""

from __future__ import annotations
import logging
from typing import Any

logger = logging.getLogger("motor_glosas")

_FLAG = "_pdf_fallback_patch_applied"


def apply() -> bool:
    """Aplica el monkey patch. Retorna True si se aplico, False si ya estaba."""
    try:
        from app.services.glosa_service import GlosaService
    except Exception as e:
        logger.warning(f"[pdf_fallback_patch] no se pudo importar GlosaService: {e}")
        return False

    if getattr(GlosaService, _FLAG, False):
        return False

    original = GlosaService._llamar_anthropic_multimodal

    async def _llamar_anthropic_multimodal_con_fallback(
        self: Any,
        system: str,
        user: str,
        pdfs_raw: list[tuple[str, bytes]],
        modelo_override: str | None = None,
    ) -> tuple[str, str]:
        # ---- Nivel A: Anthropic Claude (PDF nativo) ----
        try:
            return await original(self, system, user, pdfs_raw, modelo_override)
        except Exception as e_a:
            logger.warning(f"[FALLBACK-A] Anthropic multimodal fallo: {e_a}")

        # Fase 2 fix (jul-2026): para casos CRÍTICOS (Opus) no dejamos que
        # Gemini Flash sea el AUTOR del dictamen — mejor re-lanzar y que el
        # caller caiga a la ruta de texto, que conserva la escalación a Opus.
        if (modelo_override or "").startswith("claude-opus"):
            logger.warning(
                "[FALLBACK] Caso crítico (Opus): NO se degrada a Gemini como autor; "
                "se re-lanza para caer a la ruta de texto con el modelo escalado."
            )
            raise RuntimeError(
                "Multimodal Anthropic falló en caso crítico (Opus); "
                "cae a texto sin degradar a Gemini"
            )

        # ---- Nivel B: Gemini Flash con PDFs nativos ----
        gemini = getattr(self, "gemini", None)
        from app.core.config import modelo_gemini_vigente

        gemini_model = modelo_gemini_vigente(getattr(self, "gemini_model", None))
        if gemini is not None:
            try:
                texto, modelo = await gemini.completar_con_retry(
                    system=system,
                    user=user,
                    modelo=gemini_model,
                    temperature=0.2,
                    max_tokens=3000,
                    pdfs_raw=pdfs_raw,
                )
                logger.info(f"[FALLBACK-B] Gemini PDF nativo OK ({modelo})")
                return texto, modelo
            except Exception as e_b:
                logger.warning(f"[FALLBACK-B] Gemini PDF nativo fallo: {e_b}")
        else:
            logger.warning("[FALLBACK-B] Gemini no disponible (sin api key)")

        # ---- Nivel C: Gemini Vision con PDFs -> imagenes PNG ----
        if gemini is not None:
            try:
                from app.services.pdf_to_images import pdfs_a_imagenes_combinadas

                imagenes = pdfs_a_imagenes_combinadas(
                    pdfs_raw,
                    max_imagenes_total=20,
                    dpi=130,
                )
                if not imagenes:
                    raise RuntimeError("conversion PDF->PNG vacia")
                texto, modelo = await gemini.completar_con_retry(
                    system=system,
                    user=user,
                    modelo=gemini_model,
                    temperature=0.2,
                    max_tokens=3000,
                    imagenes_raw=imagenes,
                )
                logger.info(
                    f"[FALLBACK-C] Gemini Vision OK con {len(imagenes)} imgs "
                    f"de {len(pdfs_raw)} PDFs ({modelo})"
                )
                return texto, modelo
            except Exception as e_c:
                logger.warning(f"[FALLBACK-C] Gemini Vision fallo: {e_c}")

        raise RuntimeError(
            "Cadena multimodal agotada: Anthropic + Gemini PDF + Gemini Vision fallaron"
        )

    # 28-09-2026 — la grabadora de glosas tiene que ver la cadena ENTERA como
    # una sola llamada. Sin esto, la glosa grabada guardaba solo el fallo de
    # Anthropic y no lo que escribió Gemini; y al repetirla, el fallo grabado
    # volvía a caer aquí y se llamaba a Gemini DE VERDAD, con los PDF del
    # paciente (revisión del 28-09). Envuelta, la repetición devuelve lo que
    # contestó el nivel que haya respondido, y la llamada de adentro
    # (`original`, también envuelta) pasa derecho.
    from app.services import grabadora_glosas as _grab

    GlosaService._llamar_anthropic_multimodal = _grab.llamada_grabable("pdf")(
        _llamar_anthropic_multimodal_con_fallback
    )
    setattr(GlosaService, _FLAG, True)
    logger.info("[pdf_fallback_patch] aplicado: A=Anthropic B=Gemini-PDF C=Gemini-Vision")
    return True
