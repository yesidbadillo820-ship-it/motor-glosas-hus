"""Los informes: el de gestión de la página nueva y el ejecutivo del mes.

La cuenta vive en `app/services/informe_gestion.py` y la página para imprimir,
en `app/services/informe_ejecutivo.py`. Aquí solo se recibe, se valida y se
responde."""

from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.tz import ahora_bogota
from app.database import get_db
from app.models.db import UsuarioRecord
from app.api.deps import get_no_gestor
from app.repositories.audit_repository import AuditRepository
from app.services import informe_ejecutivo
from app.services import informe_gestion as gestion
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/informes", tags=["informes"])


@router.get("/ejecutivo-mensual")
def ejecutivo_mensual(
    year: Optional[int] = Query(None, ge=2020, le=2100),
    month: Optional[int] = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_no_gestor),
):
    """El informe ejecutivo del mes, para imprimir o guardar en PDF. Sin año
    ni mes, el mes en curso (con la fecha de Colombia).

    Las cifras son las de la pantalla Gestión para ese mes, con lo que ese
    usuario puede ver (`app/services/informe_ejecutivo.py`)."""
    ahora = ahora_bogota()
    anio = year or ahora.year
    mes = month or ahora.month
    datos = informe_ejecutivo.datos(db, current_user, anio, mes, hoy=ahora.date())
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="INFORME_EJECUTIVO",
        tabla="historial",
        detalle=f"Informe {datos['titulo']}",
    )
    quien = (current_user.nombre or "").strip() or "un usuario del motor"
    return HTMLResponse(content=informe_ejecutivo.a_html(datos, quien, ahora))


# ════════ El informe de gestión de la página nueva (29-10-2026) ════════════
# La lógica vive en app/services/informe_gestion.py. Solo cifras: ningún
# paciente ni número de factura. La tabla por gestor la ve coordinación.


class TotalesGestionOut(BaseModel):
    glosas: int
    facturas: int
    glosado: float
    contestadas: int
    valor_contestado: float
    contestadas_con_fecha: int
    a_tiempo: int
    dias_habiles_promedio: Optional[float] = None
    aceptado: float
    glosas_con_aceptado: int
    recuperado: float
    glosas_con_recuperado: int
    ratificadas: int
    valor_ratificado: float
    efectividad_pct: Optional[float] = None


class PeriodoAnteriorOut(BaseModel):
    desde: str
    hasta: str
    glosas: int
    glosado: float
    valor_contestado: float
    aceptado: float
    recuperado: float


class EntidadGestionOut(BaseModel):
    entidad: str
    glosas: int
    glosado: float
    recuperado: float
    aceptado: float


class CausalGestionOut(BaseModel):
    familia: str
    nombre: str
    glosas: int
    glosado: float
    pct: float


class PuntoEnElTiempoOut(BaseModel):
    desde: str
    etiqueta: str
    recibidas: int
    contestadas: int


class EnElTiempoOut(BaseModel):
    paso: str
    puntos: list[PuntoEnElTiempoOut]


class AnuladasOut(BaseModel):
    """Las anuladas del período: van aparte y no entran en ninguna otra cifra."""

    glosas: int = 0
    valor: float = 0.0


class GestorGestionOut(BaseModel):
    gestor: str
    correo: Optional[str] = None
    # Con qué se filtra a esta persona: su correo o, si no tiene, su nombre.
    clave: str = ""
    glosas: int
    facturas: int
    glosado: float
    recuperado: float
    aceptado: float
    contestadas: int
    contestadas_con_fecha: int
    a_tiempo: int
    dias_habiles_promedio: Optional[float] = None
    listos: int
    no_listos: int
    efectividad_pct: Optional[float] = None


class InformeGestionOut(BaseModel):
    desde: Optional[str] = None
    hasta: Optional[str] = None
    fechas_volteadas: bool = False
    alcance: str
    puede_ver_gestores: bool
    totales: TotalesGestionOut
    anuladas: AnuladasOut = AnuladasOut()
    anterior: Optional[PeriodoAnteriorOut] = None
    por_entidad: list[EntidadGestionOut]
    total_entidades: int
    por_causal: list[CausalGestionOut]
    en_el_tiempo: EnElTiempoOut
    por_gestor: Optional[list[GestorGestionOut]] = None


def _filtros_de_gestion(
    desde: Optional[date] = Query(None, description="Desde (fecha de llegada de la glosa)"),
    hasta: Optional[date] = Query(None, description="Hasta, incluido"),
    entidad: str = Query("", max_length=120),
    gestor: str = Query("", max_length=200, description="Correo o nombre; solo coordinación"),
    familia: str = Query("", max_length=2, description="TA, SO, AU, FA, CO, CL, SA…"),
    estado: str = Query("", max_length=20, description="sin_contestar, contestadas o ratificadas"),
) -> dict:
    estado = estado.strip().lower()
    if estado and estado not in gestion.ESTADOS_DEL_FILTRO:
        raise HTTPException(
            422, "El estado se escoge entre: sin_contestar, contestadas o ratificadas."
        )
    return {
        "desde": desde,
        "hasta": hasta,
        "entidad": entidad,
        "gestor": gestor,
        "familia": familia,
        "estado": estado,
    }


@router.get("/gestion", response_model=InformeGestionOut)
def informe_de_gestion(
    filtros: dict = Depends(_filtros_de_gestion),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_no_gestor),
):
    """Las cifras de la pantalla Informes de la página nueva."""
    return gestion.informe(db, current_user, **filtros)


@router.get("/gestion.xlsx", dependencies=[Depends(tope_por_minuto("10/minute"))])
def informe_de_gestion_excel(
    filtros: dict = Depends(_filtros_de_gestion),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_no_gestor),
):
    """El mismo informe en Excel, con todas las entidades (la pantalla muestra
    las ocho de más glosado). La descarga queda en la auditoría."""
    datos = gestion.informe(db, current_user, todas_las_entidades=True, **filtros)
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="INFORME_GESTION_EXCEL",
        tabla="historial",
        detalle=f"Informe de gestión {datos['desde'] or ''} a {datos['hasta'] or ''}",
    )
    return Response(
        content=gestion.a_excel(datos, filtros),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="INFORME_DE_GESTION.xlsx"'},
    )
