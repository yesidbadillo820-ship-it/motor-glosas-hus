"""Radicar facturas: el flujo de cuatro pasos (04-11-2026, RF-10).

Paso 1, Revisar: escoger entidad y mes, y ver cada factura LISTA o NO LISTA con
el porqué. Las facturas salen del último «Informe de lo radicado en Y:». El
trabajo vive en `app/services/radicar_facturas.py`; aquí solo se recibe y se
responde. Sin rutas del disco de las fuentes ni datos de pacientes.

Paso 2, Armar paquete: `app/services/armar_paquete.py`.
Paso 3, Radicar: el radicador radica a mano y marca aquí lo que ya subió
(`app/services/radicar_marcas.py`). Nada se envía.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import armar_paquete, radicar_marcas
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


# ── Paso 3: radicar (04-11-2026, RF-10; lo propuso Claude, RF-12) ───────────


class CanalRadicacionOut(BaseModel):
    ficha: Optional[str] = None
    link: str = ""
    correo: str = ""
    telefono: str = ""
    contacto: str = ""
    estado: str = ""


class MarcaOut(BaseModel):
    id: int
    fecha_radicacion: Optional[str] = None
    radicado: str = ""
    observacion: str = ""
    marcada_por: str = ""
    marcada_en: Optional[str] = None


class InformeFacturaOut(BaseModel):
    estado: str
    por_que: str = ""
    f_radicacion: Optional[str] = None


class PaqueteOut(BaseModel):
    factura: str
    valor: Optional[float] = None
    f_factura: Optional[str] = None
    armado: str
    paquete: str
    estado_paquete: str
    n_archivos: int
    revisar: list[str]
    situacion: str
    marca: Optional[MarcaOut] = None
    informe: InformeFacturaOut


class TotalesRadicarOut(BaseModel):
    paquetes: int
    por_radicar: int
    marcadas: int
    confirmadas: int
    solo_informe: int
    valor_por_radicar: float


class RadicarOut(BaseModel):
    entidad: str
    carpeta: str
    canal: CanalRadicacionOut
    hay_informe: bool
    informe_generado_en: Optional[str] = None
    informe_confirma: bool
    totales: TotalesRadicarOut
    filas: list[PaqueteOut]
    recortadas: int


class MarcarIn(BaseModel):
    entidad: str = Field(..., min_length=1, max_length=200)
    facturas: list[Annotated[str, StringConstraints(min_length=1, max_length=30)]] = Field(
        ..., min_length=1, max_length=radicar_marcas.TOPE_POR_MARCA
    )
    fecha_radicacion: date
    radicado: str = Field("", max_length=120)
    observacion: str = Field("", max_length=500)


class FacturaMotivoOut(BaseModel):
    factura: str
    motivo: str


class MarcarOut(BaseModel):
    marcadas: list[str]
    ya_estaban: list[FacturaMotivoOut]
    rechazadas: list[FacturaMotivoOut]


class QuitarIn(BaseModel):
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class QuitarOut(BaseModel):
    id: int
    factura: str
    quitada: bool


def _quien(u: UsuarioRecord) -> str:
    return u.email or u.nombre or "?"


@router.get(
    "/radicar",
    response_model=RadicarOut,
    summary="Paso 3: los paquetes armados de una entidad, por dónde se radica y lo ya radicado",
)
def radicar(
    entidad: str = Query(..., min_length=1, max_length=200),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return radicar_marcas.vista(db, entidad)


@router.post(
    "/radicadas",
    response_model=MarcarOut,
    summary="Paso 3: el radicador marca las facturas que ya subió a la entidad",
)
def marcar_radicadas(
    datos: MarcarIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Solo queda en el motor: no envía nada. La marca no reemplaza al DGH ni a
    la carpeta de la entidad en Y: (RF-07)."""
    try:
        return radicar_marcas.marcar(
            db,
            datos.entidad,
            datos.facturas,
            datos.fecha_radicacion,
            datos.radicado,
            datos.observacion,
            _quien(current_user),
        )
    except radicar_marcas.MarcaInvalida as e:
        raise HTTPException(422, str(e)) from e


@router.post(
    "/radicadas/{marca_id}/quitar",
    response_model=QuitarOut,
    summary="Paso 3: quitar una marca de radicada (queda quién, cuándo y por qué)",
)
def quitar_radicada(
    marca_id: int,
    datos: QuitarIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        return radicar_marcas.quitar_marca(db, marca_id, _quien(current_user), datos.motivo)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except radicar_marcas.MarcaInvalida as e:
        raise HTTPException(409, str(e)) from e
