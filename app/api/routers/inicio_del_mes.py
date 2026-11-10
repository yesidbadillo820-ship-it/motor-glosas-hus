"""Las cifras del mes para el Inicio de la página nueva (10-11-2026).

Una sola ruta: el embudo del dinero, las normas que más se citan y el caso del
mes. El trabajo vive en `app/services/inicio_del_mes.py`; aquí solo se recibe
y se responde. No trae nombres de pacientes.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import inicio_del_mes as svc

router = APIRouter(prefix="/inicio", tags=["inicio"])


@router.get(
    "/cifras-del-mes",
    summary="El embudo del dinero, las normas que más se citan y el caso del mes",
)
def cifras_del_mes(
    entidad: str = Query("", max_length=200, description="La entidad de la barra de arriba"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    return svc.cifras_del_mes(db, entidad=entidad)
