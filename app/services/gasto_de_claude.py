"""Lo que se gasta en Claude, la IA de pago, y el tope del mes (P-295, 09-12-2026).

Yesid, 09-12-2026, al contestar el informe de decisiones pendientes (G-73): «P-295: c).
El gate sigue revisando y solo el caso de verdad difícil va a Claude (PN-44). Mientras se
construye, la bandera se queda encendida, con tope de gasto de Anthropic en US$ 50 al
mes.»

Aquí viven dos cosas, porque las dos salen de la misma cuenta:

1. **Cada llamada a Claude queda anotada con lo que costó** (tabla `ai_calls`). Hasta
   hoy solo la anotaba la llamada principal del análisis
   (`glosa_service._log_metricas_anthropic`). No quedaban la respuesta cortada que se
   vuelve a pedir, la lectura de los PDF, las herramientas, el asistente, el auditor
   forense, los extractores de contratos ni las pruebas de Diagnóstico. Ahora las anota
   el punto único por donde el motor habla con Claude (`anthropic_endpoint`), así que la
   suma del mes es lo que de verdad se gastó, con las tarifas de
   `glosa_service._TARIFAS_ANTHROPIC_USD_POR_MTOK`.

2. **El tope del mes.** Antes de cada llamada se suma lo gastado desde el primer día del
   mes, en hora de Bogotá. Si ya llegó al tope, la llamada no sale. Se devuelve una
   respuesta como la de Anthropic cuando no hay saldo (código 402), con el motivo en
   claro. Quien llama la trata como cualquier falla de Claude: el análisis sigue con la
   IA gratis (Groq), y lo que solo hace Claude dice por qué no se hizo.

El tope sale de `TOPE_CLAUDE_USD_MES` en el `.env`. Sin ese dato, es de US$ 50, lo que
dijo Yesid. Con 0 no sale ninguna llamada (G-24: «no le mete un peso más … a
Anthropic»). Si la base no contesta al sumar, la llamada sale igual (no se frena un
análisis por eso) y queda escrito en el registro del motor.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

logger = logging.getLogger("motor_glosas.gasto_de_claude")

#: Lo que dijo Yesid el 09-12-2026 (P-295, G-73).
TOPE_USD_POR_DEFECTO = 50.0
VARIABLE_DEL_TOPE = "TOPE_CLAUDE_USD_MES"
#: Lo que devuelve Anthropic cuando la cuenta no tiene saldo. Quien llama ya sabe qué
#: hacer con él: seguir con la IA gratis o decir que Claude no contestó.
CODIGO_DEL_TOPE = 402


def tope_usd() -> float:
    """El tope de este mes, en dólares. Un valor que no se entiende vale lo de Yesid."""
    crudo = (os.getenv(VARIABLE_DEL_TOPE) or "").strip().replace(",", ".")
    if not crudo:
        return TOPE_USD_POR_DEFECTO
    try:
        valor = float(crudo)
    except ValueError:
        logger.warning(f"[CLAUDE-TOPE] {VARIABLE_DEL_TOPE}={crudo!r} no es un número: vale 50")
        return TOPE_USD_POR_DEFECTO
    return valor if valor >= 0 else TOPE_USD_POR_DEFECTO


def inicio_del_mes(ahora: Optional[datetime] = None) -> datetime:
    """El primer instante del mes en Bogotá, en UTC y sin zona: así guarda la base la
    hora de cada llamada (`func.now()`)."""
    from app.core.tz import TZ_BOGOTA

    ahora = ahora or datetime.now(timezone.utc)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=timezone.utc)
    local = ahora.astimezone(TZ_BOGOTA)
    primero = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return primero.astimezone(timezone.utc).replace(tzinfo=None)


def gastado_este_mes(db=None, *, ahora: Optional[datetime] = None) -> float:
    """Los dólares de Claude desde el primer día del mes (hora de Bogotá)."""
    from sqlalchemy import func

    from app.models.db import AICallRecord

    propia = db is None
    if propia:
        from app.database import SessionLocal

        db = SessionLocal()
    try:
        total = (
            db.query(func.coalesce(func.sum(AICallRecord.cost_usd), 0.0))
            .filter(
                AICallRecord.proveedor == "anthropic",
                AICallRecord.creado_en >= inicio_del_mes(ahora),
            )
            .scalar()
        )
        return float(total or 0.0)
    finally:
        if propia:
            db.close()


def estado_del_mes(db=None, *, ahora: Optional[datetime] = None) -> dict:
    """Lo gastado, el tope y si ya se llegó. Para Diagnóstico y para los frenos."""
    gastado = gastado_este_mes(db, ahora=ahora)
    tope = tope_usd()
    from app.core.tz import TZ_BOGOTA

    desde = inicio_del_mes(ahora).replace(tzinfo=timezone.utc).astimezone(TZ_BOGOTA)
    return {
        "gastado_usd": round(gastado, 4),
        "tope_usd": tope,
        "alcanzado": gastado >= tope,
        "desde": desde.date().isoformat(),
    }


def _usd(valor: float) -> str:
    return f"US$ {valor:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")


def mensaje_del_tope(estado: dict) -> str:
    return (
        f"Se llegó al tope de gasto de Claude, la IA de pago, de este mes: van "
        f"{_usd(estado['gastado_usd'])} y el tope es {_usd(estado['tope_usd'])} (P-295). "
        "Claude no se usa hasta el primer día del mes que viene."
    )


def tope_alcanzado() -> Optional[dict]:
    """El estado del mes si ya se llegó al tope; si no, nada.

    Si la base no contesta, la llamada sale: no se frena un análisis porque no se pudo
    sumar. Queda escrito en el registro.
    """
    try:
        estado = estado_del_mes()
    except Exception as e:  # noqa: BLE001 — sin la suma, la llamada sale y se avisa
        logger.warning(f"[CLAUDE-TOPE] no se pudo sumar lo gastado: {type(e).__name__}: {e}")
        return None
    return estado if estado["alcanzado"] else None


def respuesta_de_tope(estado: dict, url: str) -> httpx.Response:
    """La respuesta que reemplaza a la llamada que no salió: como la de Anthropic sin
    saldo, con el motivo en claro. No sale nada a internet."""
    logger.warning(f"[CLAUDE-TOPE] llamada frenada: {mensaje_del_tope(estado)}")
    return httpx.Response(
        CODIGO_DEL_TOPE,
        json={
            "type": "error",
            "error": {"type": "tope_del_mes", "message": mensaje_del_tope(estado)},
        },
        request=httpx.Request("POST", url),
    )


def anotar(payload: dict, respuesta: Any, latencia_ms: int) -> None:
    """Anota en `ai_calls` una llamada a Claude que contestó, con lo que costó.

    Solo las que traen el uso (`usage`): sin él no hay qué cobrar. Un fallo al anotar no
    tumba la respuesta: queda escrito en el registro.
    """
    try:
        if getattr(respuesta, "status_code", 0) != 200:
            return
        datos = respuesta.json()
        uso = datos.get("usage") if isinstance(datos, dict) else None
        if not isinstance(uso, dict):
            return
        modelo = str(payload.get("model") or datos.get("model") or "")
        # 18-12-2026 (Fase 7 del agente): la cuenta del trabajo que la pidió, si hay una
        # abierta. Antes de escribir la fila: si la base falla, la cuenta queda.
        from app.core.cuenta_de_tokens import sumar

        sumar(
            int(uso.get("input_tokens") or 0)
            + int(uso.get("cache_creation_input_tokens") or 0)
            + int(uso.get("cache_read_input_tokens") or 0),
            int(uso.get("output_tokens") or 0),
        )
        from app.core.logging_utils import glosa_id_var, user_email_var
        from app.database import SessionLocal
        from app.models.db import AICallRecord
        from app.services.glosa_service import _calcular_costo_anthropic_usd

        db = SessionLocal()
        try:
            db.add(
                AICallRecord(
                    proveedor="anthropic",
                    modelo=modelo[:80],
                    latency_ms=int(latencia_ms or 0),
                    input_tokens=int(uso.get("input_tokens") or 0),
                    cache_creation_input_tokens=int(uso.get("cache_creation_input_tokens") or 0),
                    cache_read_input_tokens=int(uso.get("cache_read_input_tokens") or 0),
                    output_tokens=int(uso.get("output_tokens") or 0),
                    cost_usd=_calcular_costo_anthropic_usd(uso, modelo),
                    user_email=(user_email_var.get() or None),
                    glosa_id=glosa_id_var.get(),
                )
            )
            db.commit()
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — la cuenta es secundaria a la respuesta
        logger.warning(f"[CLAUDE-GASTO] no se pudo anotar la llamada: {type(e).__name__}: {e}")
