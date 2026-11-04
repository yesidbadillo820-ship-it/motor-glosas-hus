"""Radicar facturas: el flujo de cuatro pasos (04-11-2026, RF-10).

Paso 1, Revisar: escoger entidad y mes, y ver cada factura LISTA o NO LISTA con
el porqué. Las facturas salen del último «Informe de lo radicado en Y:». El
trabajo vive en `app/services/radicar_facturas.py`; aquí solo se recibe y se
responde. Sin rutas del disco ni datos de pacientes.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.deps import get_auditor_o_superior
from app.models.db import UsuarioRecord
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
