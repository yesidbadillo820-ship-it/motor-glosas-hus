"""Cómo va un trabajo que corre por detrás, y su respuesta cuando termina.

Ver `app/core/por_detras.py` y `app/services/por_detras.py` (23-10-2026).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord
from app.services import por_detras as registro

router = APIRouter(prefix="/por-detras", tags=["Trabajos por detrás"])

_NO_ESTA = (
    "Ese trabajo ya no está en el motor. Lo más probable es que el motor se haya "
    "reiniciado mientras trabajaba (por ejemplo, para una actualización). Vuelva a "
    "intentarlo; si era «Abrir mesa en pantalla», mire antes en «Retomar una mesa…» "
    "si la mesa alcanzó a quedar."
)


class EstadoTrabajo(BaseModel):
    trabajo_id: str
    estado: str
    segundos: int


def _trabajo(trabajo_id: str, usuario: UsuarioRecord) -> registro.Trabajo:
    trabajo = registro.consultar(trabajo_id, str(getattr(usuario, "email", "") or ""))
    if trabajo is None:
        raise HTTPException(404, _NO_ESTA)
    return trabajo


@router.get("/{trabajo_id}", response_model=EstadoTrabajo)
def estado(trabajo_id: str, current_user: UsuarioRecord = Depends(get_usuario_actual)):
    """En curso o listo, y cuántos segundos lleva."""
    t = _trabajo(trabajo_id, current_user)
    return EstadoTrabajo(trabajo_id=t.id, estado=t.estado, segundos=t.segundos())


@router.get("/{trabajo_id}/respuesta")
def respuesta(trabajo_id: str, current_user: UsuarioRecord = Depends(get_usuario_actual)):
    """La respuesta del trabajo, tal cual la habría recibido la pantalla: el
    mismo estado (201, 422…), las mismas cabeceras (el nombre del archivo, el
    parte del acta) y el mismo contenido."""
    t = _trabajo(trabajo_id, current_user)
    if t.estado != registro.LISTO:
        raise HTTPException(409, f"El trabajo todavía no termina (lleva {t.segundos()} s).")
    # El largo lo vuelve a calcular la respuesta; lo demás va tal cual.
    cabeceras = {
        k.decode("latin-1"): v.decode("latin-1")
        for k, v in t.cabeceras
        if k.lower() not in (b"content-length", b"content-encoding", b"transfer-encoding")
    }
    return Response(content=t.cuerpo, status_code=t.status, headers=cabeceras)
