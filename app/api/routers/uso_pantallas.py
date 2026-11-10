"""Qué pantalla abre cada rol (09-11-2026, PN-26).

- POST /uso/pantalla: la página avisa que se abrió una pantalla. Cualquier
  sesión puede avisar; se guarda el rol, no la persona.
- GET /uso/pantallas?dias=14: el resumen, para coordinación y administración
  (lo muestra Diagnóstico).

La lógica vive en app/services/uso_pantallas.py.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin, get_usuario_actual
from app.database import SessionLocal, get_db
from app.models.db import UsuarioRecord
from app.services import uso_pantallas

router = APIRouter(prefix="/uso", tags=["uso"])


class PantallaAbierta(BaseModel):
    pantalla: str = Field(..., min_length=1, max_length=60)


class UsoDeUnaPantalla(BaseModel):
    pantalla: str
    total: int
    por_rol: Dict[str, int]


class UsoDePantallas(BaseModel):
    desde: str
    hasta: str
    dias: int
    midiendo_desde: Optional[str] = None
    total: int
    por_pantalla: List[UsoDeUnaPantalla]


def _volcar_aparte() -> None:
    """La tanda se escribe después de contestar, con su propia sesión."""
    db = SessionLocal()
    try:
        uso_pantallas.volcar(db)
    finally:
        db.close()


@router.post("/pantalla", status_code=204)
def contar_pantalla(
    datos: PantallaAbierta,
    tareas: BackgroundTasks,
    usuario: UsuarioRecord = Depends(get_usuario_actual),
) -> Response:
    """Suma una apertura de la pantalla, con el rol de la sesión. Un nombre que
    no es de pantalla no se guarda, y tampoco da error: la página no se entera.

    Se suma en memoria y se contesta ya; la base se escribe por tandas, después
    de contestar (10-11-2026: en el PC esta escritura tardaba hasta 2,8 s)."""
    uso_pantallas.anotar(datos.pantalla, usuario.rol)
    if uso_pantallas.toca_volcar():
        tareas.add_task(_volcar_aparte)
    return Response(status_code=204)


@router.get("/pantallas", response_model=UsoDePantallas)
def uso_de_las_pantallas(
    dias: int = Query(uso_pantallas.DIAS_POR_DEFECTO, ge=1, le=365),
    db: Session = Depends(get_db),
    _: UsuarioRecord = Depends(get_coordinador_o_admin),
) -> dict:
    # Lo anotado en memoria entra antes de contar: Diagnóstico ve lo de ahora.
    uso_pantallas.volcar(db)
    return uso_pantallas.resumen(db, dias)
