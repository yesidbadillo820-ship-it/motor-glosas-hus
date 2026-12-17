"""Rutas para ver un trabajo del agente de IA después de que corrió (17-12-2026, Fase 1
del agente; sección 16 del prompt maestro).

- `GET /agente/trabajos/{trabajo_id}`: estado, resultado resumido, pasos y faltantes.
- `GET /agente/trabajos/{trabajo_id}/evidencias`: la evidencia, sin datos de pacientes.

Son lecturas cortas: no corren por detrás. Las ve quien puede ver la glosa (su gestor y
coordinación); la regla está en el servicio (`app/services/agente/consulta.py`), la ruta
solo responde.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.agente import consulta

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
