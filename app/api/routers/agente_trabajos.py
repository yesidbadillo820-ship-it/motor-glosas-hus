"""Rutas para ver un trabajo del agente de IA después de que corrió (17-12-2026, Fase 1
del agente; sección 16 del prompt maestro).

- `GET /agente/trabajos/{trabajo_id}`: estado, resultado resumido, pasos y faltantes.
- `GET /agente/trabajos/{trabajo_id}/evidencias`: la evidencia, sin datos de pacientes.
- `POST /agente/trabajos/{trabajo_id}/responder-faltantes` (Fase 3): el auditor contesta
  el cuestionario de un trabajo que espera datos, y la glosa se vuelve a preparar. Corre
  siempre por detrás (`RUTAS_SIEMPRE_POR_DETRAS`) y gasta un cupo de IA, como «preparar».

Las dos primeras son lecturas cortas: no corren por detrás. Las ve quien puede ver la glosa (su gestor y
coordinación); la regla está en el servicio (`app/services/agente/consulta.py`), la ruta
solo responde.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.agente import consulta, faltantes
from app.services.rate_limit_ia import consumir_cupo_ia

router = APIRouter(prefix="/agente/trabajos", tags=["agente-trabajos"])


def _o_error(funcion, *args):
    try:
        return funcion(*args)
    except consulta.TrabajoNoEncontrado:
        raise HTTPException(404, "Ese trabajo del agente no existe.") from None
    except consulta.SinPermiso:
        raise HTTPException(
            403, "Ese trabajo es de una glosa de otra persona: lo ve su gestor o coordinación."
        ) from None


@router.get("/{trabajo_id:int}", summary="Ver un trabajo del agente")
def ver_trabajo(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(consulta.ver_trabajo, db, current_user, trabajo_id)


@router.get("/{trabajo_id:int}/evidencias", summary="La evidencia de un trabajo del agente")
def evidencias(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(consulta.evidencias_del_trabajo, db, current_user, trabajo_id)


class Respuesta(BaseModel):
    n: int = Field(..., ge=1, le=200, description="El número de la pregunta del cuestionario")
    conseguido: bool = False
    respuesta: str = Field("", max_length=500)


class RespuestasFaltantes(BaseModel):
    respuestas: list[Respuesta] = Field(default_factory=list, max_length=50)
    volver_a_preparar: bool = True


@router.post(
    "/{trabajo_id:int}/responder-faltantes",
    summary="Contestar lo que le faltaba a un trabajo del agente y seguir",
)
async def responder_faltantes(
    trabajo_id: int,
    datos: RespuestasFaltantes,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    try:
        return await faltantes.responder(
            db,
            current_user,
            trabajo_id,
            [r.model_dump() for r in datos.respuestas],
            volver_a_preparar=datos.volver_a_preparar,
        )
    except consulta.TrabajoNoEncontrado:
        raise HTTPException(404, "Ese trabajo del agente no existe.") from None
    except consulta.SinPermiso:
        raise HTTPException(
            403, "Ese trabajo es de una glosa de otra persona: lo ve su gestor o coordinación."
        ) from None
    except faltantes.NoEsperaDatos:
        raise HTTPException(409, "Ese trabajo no está esperando datos.") from None
