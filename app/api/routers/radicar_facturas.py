"""Radicar facturas: el flujo de cuatro pasos (04-11-2026, RF-10).

Paso 1, Revisar: escoger entidad y mes, y ver cada factura LISTA o NO LISTA con
el porqué. Las facturas salen del último «Informe de lo radicado en Y:». El
trabajo vive en `app/services/radicar_facturas.py`; aquí solo se recibe y se
responde. Sin rutas del disco ni datos de pacientes.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import get_auditor_o_superior
from app.models.db import UsuarioRecord
from app.services import armar_paquete
from app.services import radicar_facturas as svc

router = APIRouter(prefix="/radicar-facturas", tags=["radicar-facturas"])


class EntidadOut(BaseModel):
    nombre: str
    facturas: int
    listas: int


class MesOut(BaseModel):
    clave: str
    texto: str
    facturas: int
    listas: int


class OpcionesOut(BaseModel):
    hay_informe: bool
    generado_en: Optional[str] = None
    entidades: list[EntidadOut]
    meses: list[MesOut]


class FacturaOut(BaseModel):
    factura: str
    entidad: str
    mes: str
    estado: str
    motivos: list[str]
    situacion: str
    donde: str
    valor: Optional[float] = None
    f_factura: Optional[str] = None
    dias_desde_factura: Optional[int] = None
    codigos: str = ""
    falta_en_net22: str = ""


class TotalesOut(BaseModel):
    facturas: int
    listas: int
    no_listas: int
    valor: float
    valor_listas: float


class RevisarOut(BaseModel):
    hay_informe: bool
    generado_en: Optional[str] = None
    entidad: str
    mes: str
    totales: TotalesOut
    filas: list[FacturaOut]
    recortadas: int


@router.get(
    "/opciones",
    response_model=OpcionesOut,
    summary="Las entidades y los meses con facturas por radicar",
)
def opciones(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return svc.opciones(svc.leer())


@router.get(
    "/revisar",
    response_model=RevisarOut,
    summary="Paso 1: las facturas de una entidad y un mes, LISTA o NO LISTA y por qué",
)
def revisar(
    entidad: str = Query("", max_length=200),
    mes: str = Query("", pattern=r"^(|\d{4}-\d{2}|sin-mes)$"),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return svc.revisar(svc.leer(), entidad, mes)


# ── Paso 2: armar el paquete (04-11-2026, RF-10 y RF-09) ───────────────────


class ArmarIn(BaseModel):
    entidad: str = Field(..., min_length=1, max_length=200)
    mes: str = Field(..., pattern=r"^(\d{4}-\d{2}|sin-mes)$")


class ResultadoArmadoOut(BaseModel):
    entidad: str
    mes: str
    facturas: int
    armadas: int
    ya_estaban: int
    revisar: int = 0
    sin_zip: int = 0
    carpeta: str
    lista: Optional[str] = None
    mensaje: str = ""


class EstadoArmadoOut(BaseModel):
    estado: str
    avance: str = ""
    error: Optional[str] = None
    inicio: Optional[str] = None
    fin: Optional[str] = None
    entidad: Optional[str] = None
    mes: Optional[str] = None
    resultado: Optional[ResultadoArmadoOut] = None


class PilotoOut(BaseModel):
    factura: str
    entidad: str
    estado: str
    archivos: list[str]
    carpeta: str
    lista: str


@router.post(
    "/armar",
    response_model=EstadoArmadoOut,
    summary="Paso 2: armar el paquete de las LISTAS de una entidad y un mes",
)
def armar(datos: ArmarIn, current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """Una carpeta por factura en la carpeta de los paquetes (RF-10). Solo lee
    Y: y net22; no envía nada. Corre en segundo plano: la pantalla pregunta
    cómo va con /armar/estado."""
    return armar_paquete.iniciar(
        datos.entidad, datos.mes, current_user.email or current_user.nombre or "?"
    )


@router.get("/armar/estado", response_model=EstadoArmadoOut, summary="Cómo va el armado")
def armar_estado(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return armar_paquete.estado_actual()


@router.get("/armar/lista", summary="La lista para el radicador del último armado (Excel)")
def armar_lista(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    ruta = armar_paquete.ultima_lista()
    if ruta is None:
        raise HTTPException(404, "Todavía no se ha armado ningún paquete en esta sesión del motor.")
    return FileResponse(
        str(ruta),
        filename=ruta.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post(
    "/piloto",
    response_model=PilotoOut,
    summary="El piloto: una factura falsa de COOSALUD, armada con el mismo código (RF-04)",
)
def piloto(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    try:
        return armar_paquete.armar_piloto()
    except (OSError, ValueError) as e:
        raise HTTPException(409, str(e)) from e
