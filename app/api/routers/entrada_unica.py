"""La entrada única (06-11-2026): subir el libro de Cartera y ver qué encontró el motor.

POST /entrada-unica/procesos                 — subir el libro (contesta enseguida, 202)
GET  /entrada-unica/procesos                 — los procesos (los propios; coordinación, todos)
GET  /entrada-unica/procesos/{id}            — cómo va, el resultado y el historial
POST /entrada-unica/procesos/{id}/decisiones — anotar una autorización (quién y cuándo)
GET  /entrada-unica/procesos/{id}/reporte    — el reporte en Excel

La lógica está en `app/services/entrada_unica.py` (la revisión) y
`app/services/procesos_entrada.py` (el proceso y su historial). La pantalla es
`static/v2/v2-entrada.js`.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import ProcesoEntradaRecord, UsuarioRecord
from app.services import procesos_entrada

router = APIRouter(prefix="/entrada-unica", tags=["entrada-unica"])

# El libro real del 20-10 pesa unos 2 MB; el tope deja margen sin dejar pasar
# cualquier cosa.
MAX_BYTES = 40 * 1024 * 1024


class DecisionIn(BaseModel):
    accion: str = Field(..., description="IMPORTAR_BANDEJA")
    nota: Optional[str] = Field(None, max_length=500)
    datos: Optional[dict[str, Any]] = None


def _proceso(db: Session, proceso_id: int, usuario: UsuarioRecord) -> ProcesoEntradaRecord:
    p = db.get(ProcesoEntradaRecord, proceso_id)
    if p is None:
        raise HTTPException(404, "Ese proceso no existe.")
    # Lo actualiza el hilo que lo revisa, con su propia sesión: se lee lo de
    # ahora, no la copia que esta sesión pudiera tener en memoria.
    db.refresh(p)
    if not procesos_entrada.puede_ver(usuario, p):
        raise HTTPException(403, "Ese proceso es de otra persona.")
    return p


@router.post("/procesos", status_code=202)
async def subir_libro(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    nombre = archivo.filename or "archivo.xlsx"
    if not nombre.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            400,
            "Suba el libro en Excel (.xlsx), como lo manda Cartera (GLOSAS_Y_DEVOLUCIONES).",
        )
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío. Vuelva a escogerlo.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo pasa de 40 MB: revise que sea el libro de Cartera.")
    proceso = procesos_entrada.crear(
        db, usuario=usuario, archivo_nombre=nombre, contenido=contenido
    )
    procesos_entrada.lanzar(proceso.id, contenido)
    return procesos_entrada.detalle(db, proceso)


@router.get("/procesos")
def listar_procesos(
    limite: int = 20,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return {"procesos": procesos_entrada.listar(db, usuario, limite)}


@router.get("/procesos/{proceso_id}")
def ver_proceso(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return procesos_entrada.detalle(db, _proceso(db, proceso_id, usuario))


@router.post("/procesos/{proceso_id}/decisiones")
def anotar_decision(
    proceso_id: int,
    body: DecisionIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    p = _proceso(db, proceso_id, usuario)
    try:
        procesos_entrada.registrar_decision(
            db, p, usuario, body.accion.upper(), body.nota or "", body.datos
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return procesos_entrada.detalle(db, p)


@router.get("/procesos/{proceso_id}/reporte")
def bajar_reporte(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    p = _proceso(db, proceso_id, usuario)
    if p.estado != procesos_entrada.TERMINADO:
        raise HTTPException(409, "El reporte sale cuando el proceso termina.")
    return Response(
        content=procesos_entrada.reporte_xlsx(p),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="REPORTE {p.codigo}.xlsx"'},
    )
