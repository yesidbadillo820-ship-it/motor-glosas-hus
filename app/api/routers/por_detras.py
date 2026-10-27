"""Cómo va un trabajo que corre por detrás, y su respuesta cuando termina.

Ver `app/core/por_detras.py` y `app/services/por_detras.py` (23-10-2026).
"""

from __future__ import annotations

import gzip

from fastapi import APIRouter, Depends, HTTPException, Request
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
    "si la mesa alcanzó a quedar. Si la abrió con las mallas de la entidad, puede "
    "haber quedado llena a medias: retómela y pase otra vez «Completar con las "
    "mallas» con los mismos archivos (lo que ya quedó no se repite)."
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
def respuesta(
    trabajo_id: str,
    request: Request,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """La respuesta del trabajo, tal cual la habría recibido la pantalla: el
    mismo estado (201, 422…), las mismas cabeceras (el nombre del archivo, el
    parte del acta) y el mismo contenido.

    Viene ya comprimida del hilo del trabajo (ver `comprimir_si_conviene`): la
    compresión de siempre la deja pasar sin volver a comprimirla."""
    t = _trabajo(trabajo_id, current_user)
    if t.estado != registro.LISTO:
        raise HTTPException(409, f"El trabajo todavía no termina (lleva {t.segundos()} s).")
    # El largo lo vuelve a calcular la respuesta; lo demás va tal cual.
    cabeceras = {
        k.decode("latin-1").lower(): v.decode("latin-1")
        for k, v in t.cabeceras
        if k.lower() not in (b"content-length", b"transfer-encoding")
    }
    cuerpo = t.cuerpo
    acepta_gzip = "gzip" in (request.headers.get("accept-encoding") or "").lower()
    if cabeceras.get("content-encoding") == "gzip" and not acepta_gzip:
        # Quien la baja no entiende gzip (no es el navegador que la pidió).
        cuerpo = gzip.decompress(cuerpo)
        cabeceras.pop("content-encoding")
    # La marca de que esto lo contestó el motor, aunque sea un 503 de la ruta
    # («falta el modelo del acta»): la pantalla no lo confunde con una caída
    # del túnel, que no la trae (revisión del 23-10).
    cabeceras["x-por-detras-respuesta"] = "1"
    return Response(content=cuerpo, status_code=t.status, headers=cabeceras)
