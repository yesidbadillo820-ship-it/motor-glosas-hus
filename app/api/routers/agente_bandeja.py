"""Rutas del agente piloto de bandeja.

El piloto toma una glosa abierta, revisa sus soportes y deja el escrito listo
para revisión humana en la bandeja de aprobación. No envía ni radica nada.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import agente_bandeja as svc
from app.services import bandeja_glosas
from app.services.rate_limit_ia import consumir_cupo_ia

router = APIRouter(prefix="/agente/bandeja", tags=["agente-bandeja"])


@router.post("/siguiente", summary="Preparar la siguiente glosa de la bandeja")
async def preparar_siguiente(
    request: Request,
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    return await svc.preparar_siguiente(db, current_user, alcance=alcance)


@router.post("/preparar/{glosa_id:int}", summary="Preparar una glosa para revisión humana")
async def preparar_glosa(
    request: Request,
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if glosa is None or (glosa.estado or "") == "DUPLICADA_OCULTA":
        raise HTTPException(404, "Esa glosa no existe.")
    if not bandeja_glosas.es_de_quien(db, current_user, glosa_id):
        raise HTTPException(
            403, "Esa glosa es de otra persona: la prepara su gestor o coordinación."
        )
    return await svc.preparar_glosa(db, glosa, current_user)
