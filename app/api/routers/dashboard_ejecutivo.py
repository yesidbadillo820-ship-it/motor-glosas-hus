"""El Mando ejecutivo y la plata recuperada, para coordinación y administración.

  GET /dashboard-ejecutivo/vivo             la foto de hoy del Mando
  GET /dashboard-ejecutivo/plata-recuperada glosado y en qué terminó, por mes

11-11-2026 (prueba en vivo de «7 · Informes»). `/vivo` trae ahora todo lo que
muestra el Mando, contado en `app/services/mando_ejecutivo.py` con las reglas
de Gestión, Inicio y Vencimientos. Antes el Mando pedía tres rutas, cada una
con su cuenta: `/vivo`, `/operacion` y `/detector-actividad`. Las dos últimas
se quitaron: lo que mostraban va en `/vivo`. La del detector, además, se caía
en el PC (comparaba una fecha con zona con otra sin zona).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import mando_ejecutivo

router = APIRouter(prefix="/dashboard-ejecutivo", tags=["dashboard-ejecutivo"])


class MesOut(BaseModel):
    """El mes, con la cuenta de la pantalla Gestión."""

    desde: Optional[str] = None
    hasta: Optional[str] = None
    glosas: int = 0
    glosado: float = 0
    recuperado: float = 0
    aceptado: float = 0
    # Sin nada decidido no hay porcentaje: va vacío, no 0 ni 100.
    efectividad_pct: Optional[float] = None
    anuladas: int = 0


class PlazosOut(BaseModel):
    """Lo abierto, lo crítico y lo vencido: la cuenta de Inicio."""

    abiertas: int = 0
    valor_abiertas: float = 0
    por_vencer: int = 0
    valor_por_vencer: float = 0
    vencidas: int = 0
    valor_vencidas: float = 0
    sin_plazo: int = 0
    umbral_dias: int = 3


class SinContestarOut(BaseModel):
    glosas: int = 0
    valor: float = 0


class AvisoOut(BaseModel):
    nivel: str
    titulo: str
    texto: str


class EstadoOut(BaseModel):
    estado: str
    nombre: str
    glosas: int = 0
    valor: float = 0
    mas_vieja_dias: Optional[int] = None


class CargaOut(BaseModel):
    clave: str
    gestor: str
    correo: Optional[str] = None
    abiertas: int = 0
    valor: float = 0
    sin_contestar: int = 0
    criticas: int = 0
    vencidas: int = 0


class SinGestorOut(BaseModel):
    abiertas: int = 0
    valor: float = 0
    sin_contestar: int = 0


class SinEntrarOut(BaseModel):
    clave: str
    gestor: str
    sin_contestar: int = 0
    # Vacío: no hay ninguna anotación suya en el registro de actividad.
    dias_sin_entrar: Optional[int] = None
    ultima_vez: Optional[str] = None


class GlosaDelMandoOut(BaseModel):
    id: int
    entidad: str
    factura: str = ""
    codigo: str = ""
    valor: float = 0
    gestor: Optional[str] = None
    hace_dias: Optional[int] = None
    dias_habiles: Optional[int] = None


class RecuperoOut(BaseModel):
    gestor: str
    decisiones: int = 0
    levantadas: int = 0
    recuperado: float = 0


class RatificaOut(BaseModel):
    entidad: str
    decisiones: int = 0
    ratificadas: int = 0
    ratificadas_pct: float = 0


class DecisionesOut(BaseModel):
    decisiones: int = 0
    recuperaron: list[RecuperoOut] = []
    ratifican: list[RatificaOut] = []
    minimo_de_decisiones: int = mando_ejecutivo.MINIMO_DE_DECISIONES


class MandoOut(BaseModel):
    cuando: str
    mes: MesOut
    cargadas_hoy: int = 0
    plazos: PlazosOut
    sin_contestar: SinContestarOut
    avisos: list[AvisoOut] = []
    por_estado: list[EstadoOut] = []
    por_gestor: list[CargaOut] = []
    total_gestores: int = 0
    sin_gestor: SinGestorOut
    sin_entrar: list[SinEntrarOut] = []
    total_sin_entrar: int = 0
    dias_sin_entrar: int = mando_ejecutivo.DIAS_SIN_ENTRAR
    viejas: list[GlosaDelMandoOut] = []
    total_viejas: int = 0
    dias_de_vieja: int = mando_ejecutivo.DIAS_DE_VIEJA
    alto_valor: list[GlosaDelMandoOut] = []
    total_alto_valor: int = 0
    valor_alto: float = mando_ejecutivo.VALOR_ALTO
    decisiones_del_mes: DecisionesOut


@router.get("/vivo", response_model=MandoOut)
def mando_vivo(
    dias_sin_entrar: int = Query(mando_ejecutivo.DIAS_SIN_ENTRAR, ge=1, le=365),
    dias_de_vieja: int = Query(mando_ejecutivo.DIAS_DE_VIEJA, ge=1, le=365),
    valor_alto: float = Query(mando_ejecutivo.VALOR_ALTO, ge=0),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """La foto de hoy del Mando ejecutivo, en una sola llamada.

    La pantalla la pide al entrar y cada 30 segundos mientras está a la vista.
    Las cuentas están en `mando_ejecutivo.foto`: aquí solo se recibe y se
    contesta."""
    return mando_ejecutivo.foto(
        db,
        current_user,
        dias_sin_entrar=dias_sin_entrar,
        dias_de_vieja=dias_de_vieja,
        valor_alto=valor_alto,
    )


class SinDatoOut(BaseModel):
    """Lo que el tablero NO puede afirmar, contado aparte."""

    levantadas_sin_valor: int = 0
    sin_fecha_vencimiento: int = 0
    sin_fecha_radicacion: int = 0


class CasillaPlataOut(BaseModel):
    """Una fila del tablero — sirve igual para un mes que para una EPS."""

    glosas: int = 0
    glosado: float = 0
    levantado: float = 0
    ratificado: float = 0
    aceptado: float = 0
    sin_decision: float = 0
    respondido_a_tiempo: float = 0
    respondido_tarde: float = 0
    perdido_por_vencimiento: float = 0
    tasa_levantado_pct: float = 0
    sin_dato: SinDatoOut = SinDatoOut()
    mes: str = ""
    etiqueta: str = ""
    eps: str = ""


class PlataRecuperadaOut(BaseModel):
    desde: str
    hasta: str
    meses_pedidos: int
    eps_filtrada: str = ""
    meses: list[CasillaPlataOut] = []
    eps: list[CasillaPlataOut] = []
    total: CasillaPlataOut
    nota: str = ""


@router.get("/plata-recuperada", response_model=PlataRecuperadaOut)
def plata_recuperada(
    meses: int = 6,
    eps: str | None = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Cuánta plata se glosó y en qué terminó — mes a mes y EPS por EPS.

    El número que pide la gerencia, en una sola pantalla: glosado,
    respondido a tiempo, levantado, ratificado y perdido por vencimiento.

    Todo sale de columnas de la base. Lo que no tiene dato se cuenta aparte
    en `sin_dato` y no se rellena con supuestos.
    """
    from app.services.plata_recuperada import resumen_plata_recuperada

    return resumen_plata_recuperada(db, meses=meses, eps=eps)
