"""Informe de lo radicado en el servidor de radicación (Y:).

Tres rutas: arrancar, preguntar cómo va y descargar. El trabajo vive en
`app/services/informe_radicacion_y.py`; aquí solo se recibe y se responde.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from app.api.deps import get_auditor_o_superior
from app.models.db import UsuarioRecord
from app.services import informe_radicacion_y as svc

router = APIRouter(prefix="/radicacion-y", tags=["radicacion-y"])


@router.post("/generar", summary="Arrancar el informe de lo radicado en Y:")
def generar(
    revisar_carpetas: bool = Query(
        True,
        description="Listar la carpeta de cada factura para revisar el nombre de todos "
        "los soportes (tarda minutos). Con false usa solo el índice.",
    ),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return svc.iniciar(current_user.email or current_user.nombre or "?", revisar_carpetas)


@router.get("/estado", summary="Cómo va el informe de lo radicado en Y:")
def estado(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return svc.estado_actual()


@router.get("/pantalla", summary="Las cifras del último informe, para la pantalla")
def pantalla(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """Radicadas → glosadas → ratificadas → devueltas, por entidad, por quién
    radicó y por mes, y la calidad de los soportes (página nueva, 29-10-2026).
    Sin números de factura ni datos de pacientes."""
    datos = svc.leer_pantalla()
    if datos is None:
        return {"hay": False}
    return {"hay": True, **datos}


@router.get("/descargar", summary="El último informe de lo radicado en Y: (Excel)")
def descargar(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    ruta = svc.ultimo_archivo()
    if ruta is None:
        raise HTTPException(404, "Todavía no se ha generado ningún informe. Use «Generar informe».")
    return FileResponse(
        str(ruta),
        filename=ruta.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
