"""Rutas para responder una entidad completa: el lote por entidad del agente (18-12-2026,
Fase 6 del agente, G-81). La lógica vive en `app/services/agente/lote_por_entidad.py`;
aquí solo se recibe, se valida y se responde.

- `POST /agente/lotes-por-entidad`: arma el lote con la entidad y, si la entidad contesta con
  su Excel (SANITAS), con ese Excel. No gasta IA ni cambia ninguna glosa.
- `GET /agente/lotes-por-entidad`: los últimos lotes (coordinación: los de todos).
- `GET …/entidades`: las que se pueden escoger (las de «Radicar respuestas» y SANITAS).
- `GET …/{lote_id}`: el tablero: cada glosa con su estado, lo que cuesta la IA, a quién va.
- `POST …/{lote_id}/preparar`: el agente prepara las glosas sin escrito, una detrás de otra,
  y sigue donde iba si se cortó. Corre siempre por detrás (`RUTAS_SIEMPRE_POR_DETRAS`) y
  gasta un cupo de IA, como «preparar» del agente.
- `POST …/{lote_id}/detener` y `…/cancelar`.
- `POST …/{lote_id}/enviar`: UN clic del gestor con el GI. Libera los borradores que vio,
  envía el correo de la entidad con su Excel lleno y un PDF por factura, deja radicado y
  baja el ZIP del GI. La prueba al buzón baja la constancia y no libera ni radica nada.

La no ve consulta (VIEWER): es trabajo del gestor y de coordinación.
"""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.agente import lote_por_entidad as svc
from app.services.rate_limit_ia import consumir_cupo_ia

router = APIRouter(prefix="/agente/lotes-por-entidad", tags=["agente-lotes-por-entidad"])

#: Lo más que puede pesar el Excel que mandó la entidad.
MAX_EXCEL = 15 * 1024 * 1024


def _error(exc: svc.NoSePuede) -> HTTPException:
    if exc.codigo == "NO_EXISTE":
        return HTTPException(404, exc.mensaje)
    detalle: dict = {"mensaje": exc.mensaje, "codigo": exc.codigo}
    if exc.detalle:
        detalle["detalle"] = exc.detalle
    if exc.codigo in ("AJENO", "NO_ES_SUYA"):
        return HTTPException(403, detalle)
    return HTTPException(409, detalle)


@router.post("", summary="Armar el lote de una entidad (sin IA)")
async def armar(
    entidad: str = Form(..., min_length=2, max_length=200),
    excel: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    contenido: Optional[bytes] = None
    nombre = ""
    if excel is not None and (excel.filename or "").strip():
        contenido = await excel.read(MAX_EXCEL + 1)
        if len(contenido) > MAX_EXCEL:
            raise HTTPException(413, "El Excel pesa más de 15 MB: no es el de la entidad.")
        nombre = excel.filename or ""
        contenido = contenido or None
    try:
        return svc.armar(db, current_user, entidad, excel=contenido, nombre_excel=nombre)
    except svc.NoSePuede as exc:
        raise _error(exc) from None


@router.get("", summary="Los últimos lotes por entidad")
def mis_lotes(
    limite: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return {"lotes": svc.mis_lotes(db, current_user, limite)}


@router.get("/entidades", summary="Las entidades que se pueden responder completas")
def entidades(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Va antes de `/{lote_id}`: si no, «entidades» se leería como un número de lote."""
    return {"entidades": svc.entidades(db, current_user)}


@router.get("/{lote_id}", summary="El tablero del lote")
def tablero(
    lote_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        return svc.tablero(db, current_user, lote_id)
    except svc.NoSePuede as exc:
        raise _error(exc) from None


@router.post("/{lote_id}/preparar", summary="El agente prepara las glosas del lote")
async def preparar(
    lote_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    try:
        return await svc.preparar(db, current_user, lote_id)
    except svc.NoSePuede as exc:
        raise _error(exc) from None


@router.post("/{lote_id}/detener", summary="Parar la preparación entre una glosa y otra")
def detener(
    lote_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        return svc.detener(db, current_user, lote_id)
    except svc.NoSePuede as exc:
        raise _error(exc) from None


@router.post("/{lote_id}/cancelar", summary="Dejar el lote sin efecto")
def cancelar(
    lote_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        return svc.cancelar(db, current_user, lote_id)
    except svc.NoSePuede as exc:
        raise _error(exc) from None


class EnviarLoteIn(BaseModel):
    """El clic del gestor: el GI, la huella de cada escrito que vio en el tablero y si
    incluye las NO LISTO («Enviar igual», G-79)."""

    gi: str = Field(..., min_length=1, max_length=40)
    vistas: dict[str, str] = Field(default_factory=dict)
    incluir_no_listo: bool = False
    prueba: bool = False


@router.post("/{lote_id}/enviar", summary="Enviar el lote a la entidad con un GI (un clic)")
def enviar(
    lote_id: int,
    body: EnviarLoteIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    from app.services import carpeta_del_gi as cg
    from app.services import envio_de_la_respuesta as er

    if len(body.vistas) > 2 * svc.TOPE_DEL_LOTE:
        raise HTTPException(422, "Demasiadas glosas en «vistas».")
    try:
        r = svc.enviar(
            db,
            current_user,
            lote_id,
            gi=body.gi,
            vistas=body.vistas,
            incluir_no_listo=body.incluir_no_listo,
            prueba=body.prueba,
        )
    except svc.NoSePuede as exc:
        raise _error(exc) from None
    except cg.DatoMalo as e:
        raise HTTPException(400, str(e)) from None
    except er.NoSeEnvia as e:
        raise HTTPException(e.codigo_http, {"mensaje": e.mensaje, "motivo": e.motivo}) from None
    contenido, _, tipo, cabeceras = er.lo_que_baja(r)
    return Response(content=contenido, media_type=tipo, headers=cabeceras)
