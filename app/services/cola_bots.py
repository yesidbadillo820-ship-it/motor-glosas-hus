"""Encolar un bot del PC (06-11-2026).

Lo mismo para la tarjeta de la pantalla de Bots (`POST /bots/{bot_id}/ejecutar`) y
para «Subir Excel», que lanza el robot de MUTUAL desde un proceso: se validan los
datos con el catálogo (`bots_hus.armar_argumentos`), se guarda el trabajo con
quién lo pidió y queda en el registro de auditoría. Antes vivía en la ruta; se
sacó aquí para no tenerlo dos veces.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.db import TrabajoBotRecord
from app.repositories.audit_repository import AuditRepository
from app.services import bots_hus

MAX_PARAMETROS = 4000


def auditar(
    db: Session, usuario: str, rol: str, accion: str, trabajo: TrabajoBotRecord, detalle: str = ""
) -> None:
    try:
        AuditRepository(db).registrar(
            usuario_email=usuario,
            usuario_rol=rol,
            accion=accion,
            tabla="trabajos_bot",
            registro_id=trabajo.id,
            campo=trabajo.bot_id,
            detalle=detalle[:1900],
        )
        db.commit()
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])


def encolar(
    db: Session,
    bot: bots_hus.BotHUS,
    parametros: dict[str, Any],
    usuario: Any,
    progreso: str = "En cola",
) -> TrabajoBotRecord:
    """Deja el trabajo en la cola. Si los datos no sirven, `ParametrosInvalidos`
    con todo lo que falta, dicho de una vez."""
    bots_hus.armar_argumentos(bot, parametros)
    parametros_json = json.dumps(parametros, ensure_ascii=False)
    if len(parametros_json) > MAX_PARAMETROS:
        raise bots_hus.ParametrosInvalidos("Los datos del formulario son demasiado largos.")
    trabajo = TrabajoBotRecord(
        bot_id=bot.id,
        parametros=parametros_json,
        pedido_por=usuario.email,
        progreso=progreso,
    )
    db.add(trabajo)
    db.commit()
    db.refresh(trabajo)
    auditar(
        db,
        usuario.email,
        usuario.rol,
        "BOT_ENCOLADO",
        trabajo,
        json.dumps({"bot": bot.nombre, "parametros": parametros}, ensure_ascii=False),
    )
    return trabajo
