"""El buzón como centro de control (06-11-2026). Lo trabaja la coordinación.

GET  /buzon              — las incidencias (y lo que reportó el equipo), con los indicadores
GET  /buzon/{id}         — una incidencia con todos sus casos
PUT  /buzon/{id}         — cambiar el estado, con su nota (quién y cuándo quedan anotados)
POST /buzon/{id}/tarea   — volverla tarea técnica de mejora

La lógica está en `app/services/buzon.py`; la pantalla, en `static/v2/v2-entrada.js`.
Las rutas de siempre (`/admin/sugerencias`) siguen igual.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin
from app.database import get_db
from app.models.db import SugerenciaRecord, UsuarioRecord
from app.services import buzon

router = APIRouter(prefix="/buzon", tags=["buzon"])


class CambioIn(BaseModel):
    estado: str = Field(..., description="ABIERTA|EN_REVISION|RESUELTA|DESCARTADA|VERIFICADA")
    nota: Optional[str] = Field(None, max_length=1000)


class TareaIn(BaseModel):
    nota: Optional[str] = Field(None, max_length=1000)


def _fila(db: Session, incidencia_id: int) -> SugerenciaRecord:
    s = db.get(SugerenciaRecord, incidencia_id)
    if s is None:
        raise HTTPException(404, "Esa incidencia no existe.")
    return s


@router.get("")
def ver_buzon(
    estado: Optional[str] = "ABIERTOS",
    categoria: Optional[str] = None,
    gravedad: Optional[str] = None,
    origen: Optional[str] = None,
    solo_tareas: bool = False,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    filtros = {
        "estado": (estado or "").upper() or None,
        "categoria": (categoria or "").upper() or None,
        "gravedad": (gravedad or "").upper() or None,
        "origen": (origen or "").upper() or None,
        "solo_tareas": solo_tareas,
    }
    return {
        "resumen": buzon.resumen(db),
        "items": buzon.listar(db, **filtros),
        # 13-11-2026 (PN-37): cuántas hay con esos filtros, aunque la lista
        # traiga las primeras `tope`. Antes traía 200 sin decir si había más.
        "total": buzon.cuantas(db, **filtros),
        "tope": buzon.TOPE_DE_LA_LISTA,
    }


@router.get("/resumen")
def ver_resumen(
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Solo los indicadores: para el contador del menú, sin bajar las incidencias."""
    return buzon.resumen(db)


@router.get("/{incidencia_id}")
def ver_incidencia(
    incidencia_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    return buzon.como_dict(_fila(db, incidencia_id), con_detalle=True)


@router.put("/{incidencia_id}")
def cambiar_incidencia(
    incidencia_id: int,
    body: CambioIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    s = _fila(db, incidencia_id)
    try:
        buzon.cambiar_estado(db, s, body.estado, body.nota, usuario.email)
    except buzon.CambioInvalido as e:
        raise HTTPException(400, str(e))
    db.commit()
    db.refresh(s)
    return buzon.como_dict(s)


@router.post("/{incidencia_id}/tarea")
def volver_tarea(
    incidencia_id: int,
    body: TareaIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    s = _fila(db, incidencia_id)
    try:
        buzon.convertir_en_tarea(db, s, body.nota, usuario.email)
    except buzon.CambioInvalido as e:
        raise HTTPException(400, str(e))
    db.commit()
    db.refresh(s)
    return buzon.como_dict(s)
