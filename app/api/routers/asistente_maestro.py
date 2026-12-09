"""Chat del Asistente Maestro (multi-turn con tool calling).

El frontend hace POST /asistente/chat con {mensajes: [{role, content}]}
y espera {respuesta, tools_llamadas}. Delega en el servicio
chat_con_asistente que corre el loop de tools contra Anthropic.
"""

# NOTA (07-12-2026, Fase 3.4 de la auditoría): este módulo ya NO usa
# `from __future__ import annotations`. Con las anotaciones como texto, FastAPI 0.115
# no las resuelve a través del tope por minuto (@limiter.limit) y el motor no
# arranca («ForwardRef('UploadFile')»). Es lo mismo que ya dice credenciales.py.

from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.rate_limit import limiter
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.core.config import get_settings
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.asistente_maestro import chat_con_asistente
from app.services.rate_limit_ia import consumir_cupo_ia as _consumir_cupo_ia

router = APIRouter(prefix="/asistente", tags=["asistente"])


class AsistenteChatIn(BaseModel):
    mensajes: list[dict] = Field(..., min_length=1, max_length=40)


@router.post("/chat")
# 07-12-2026 (Fase 3.4 de la auditoría de Yesid): tope por minuto, por persona. Esta ruta llama
# a la IA, y una pestaña en bucle gastaba la cuota hasta agotar el cupo del día.
@limiter.limit("30/minute")
async def asistente_chat(
    request: Request,
    data: AsistenteChatIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(_consumir_cupo_ia),
):
    mensajes = [
        m for m in data.mensajes if isinstance(m, dict) and m.get("role") in ("user", "assistant")
    ]
    if not mensajes:
        raise HTTPException(400, "Sin mensajes válidos")

    cfg = get_settings()
    resultado = await chat_con_asistente(
        mensajes=mensajes,
        db=db,
        current_user=current_user,
        api_key=cfg.anthropic_api_key or None,
        modelo=cfg.anthropic_model or None,
    )

    if resultado.get("error"):
        raise HTTPException(502, resultado["error"])

    return {
        "respuesta": resultado.get("respuesta", ""),
        "tools_llamadas": resultado.get("tools_llamadas", []),
        "modelo": resultado.get("modelo"),
        "tokens": resultado.get("tokens"),
    }
