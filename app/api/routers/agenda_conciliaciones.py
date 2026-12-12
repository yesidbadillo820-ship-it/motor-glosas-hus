"""Las rutas del calendario de conciliaciones (29-10-2026).

Plan: `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, etapa 2. La lógica vive en
`app/services/agenda_conciliaciones.py`; aquí solo se recibe, se valida el
permiso y se responde.

Permisos (P-145, lo propuso Claude): anotar, cambiar, quitar y cargar el Excel
es de AUDITOR o más, como la mesa de conciliación de hoy; el VIEWER solo mira.
Quitar no borra: la mesa se recupera (como MC-09). Cada cambio queda en la
auditoría.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior, get_usuario_actual
from app.core.tz import ahora_utc
from app.database import get_db
from app.models.db import UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services import agenda_conciliaciones as svc
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/agenda-conciliaciones", tags=["agenda-conciliaciones"])


class MesaAgendaOut(BaseModel):
    id: int
    fecha: str
    hora_inicio: Optional[str] = None
    hora_fin: Optional[str] = None
    entidad: str
    nit: Optional[str] = None
    tipo: Optional[str] = None
    tipo_nombre: str = "Sin tipo"
    responsable: Optional[str] = None
    modalidad: Optional[str] = None
    enlace: Optional[str] = None
    lugar: Optional[str] = None
    valor: Optional[float] = None
    estado: str = "PROGRAMADA"
    estado_nombre: str = "Programada"
    notas: Optional[str] = None
    mesa_id: Optional[int] = None
    acta_numero: Optional[str] = None
    acta_estado: Optional[str] = None
    origen: str = "MANUAL"
    origen_detalle: Optional[str] = None
    texto_original: Optional[str] = None
    revisar: bool = False
    revisar_motivo: Optional[str] = None
    creado_por: Optional[str] = None
    creado_en: Optional[str] = None
    actualizado_por: Optional[str] = None
    actualizado_en: Optional[str] = None
    quitada: bool = False
    eliminada_por: Optional[str] = None


class AgendaListaOut(BaseModel):
    desde: str
    hasta: str
    total: int
    mesas: list[MesaAgendaOut]
    festivos: dict[str, str] = {}


class MesaAgendaIn(BaseModel):
    """Lo que manda la pantalla al anotar o cambiar una mesa. Al cambiar,
    solo cuentan los campos que vengan."""

    fecha: Optional[str] = None
    hora_inicio: Optional[str] = None
    hora_fin: Optional[str] = None
    entidad: Optional[str] = None
    nit: Optional[str] = None
    tipo: Optional[str] = None
    responsable: Optional[str] = None
    modalidad: Optional[str] = None
    enlace: Optional[str] = None
    lugar: Optional[str] = None
    valor: Optional[Any] = None
    estado: Optional[str] = None
    notas: Optional[str] = None
    mesa_id: Optional[int] = None
    revisada: Optional[bool] = None


class NotaMesIn(BaseModel):
    texto: str = ""


class NotaMesOut(BaseModel):
    anio: int
    mes: int
    texto: str = ""
    actualizado_por: Optional[str] = None
    actualizado_en: Optional[str] = None


class EntidadOut(BaseModel):
    nombre: str
    nit: Optional[str] = None


class MesaLeidaOut(BaseModel):
    fecha: str
    entidad: str
    tipo: Optional[str] = None
    tipo_nombre: str
    responsable: Optional[str] = None
    hora_inicio: Optional[str] = None
    texto_original: str
    origen_detalle: str
    revisar: bool
    revisar_motivo: Optional[str] = None
    ya_en_calendario: bool = False


class VistaPreviaOut(BaseModel):
    total: int
    nuevas: int
    ya_en_calendario: int
    para_revisar: int
    por_tipo: dict[str, int]
    por_mes: dict[str, int]
    hojas: list[str]
    notas: list[dict]
    avisos: list[str]
    mesas: list[MesaLeidaOut]


class ImportacionOut(BaseModel):
    cargadas: int
    ya_estaban: int
    para_revisar: int
    notas_cargadas: int
    avisos: list[str]


def _auditar(
    db: Session, usuario: UsuarioRecord, accion: str, registro_id: Optional[int], detalle: str
) -> None:
    try:
        AuditRepository(db).registrar(
            usuario_email=usuario.email,
            usuario_rol=getattr(usuario, "rol", "") or "",
            accion=accion,
            tabla="agenda_conciliaciones",
            registro_id=registro_id,
            detalle=detalle[:500],
        )
    except Exception:  # noqa: BLE001 — la auditoría nunca tumba la respuesta
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])


def _quien(usuario: UsuarioRecord) -> str:
    return (getattr(usuario, "nombre", None) or usuario.email or "").strip()


async def _leer_excel(archivo: UploadFile) -> bytes:
    nombre = (archivo.filename or "").lower()
    if not nombre.endswith((".xlsx", ".xlsm")):
        raise HTTPException(400, "Suba el cronograma en Excel (.xlsx).")
    contenido = await archivo.read(svc.MAX_BYTES_EXCEL + 1)
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío.")
    if len(contenido) > svc.MAX_BYTES_EXCEL:
        raise HTTPException(400, "El archivo pasa de 15 MB: no parece el cronograma.")
    return contenido


@router.get("", response_model=AgendaListaOut)
def listar(
    desde: Optional[str] = Query(
        None, description="AAAA-MM-DD; por defecto, el primer día del mes"
    ),
    hasta: Optional[str] = Query(
        None, description="AAAA-MM-DD; por defecto, el último día del mes"
    ),
    entidad: Optional[str] = None,
    tipo: Optional[str] = Query(
        None, description="GLOSAS, SOAT…, o SIN para las que no tienen tipo"
    ),
    responsable: Optional[str] = None,
    incluir_quitadas: bool = False,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    hoy = ahora_utc().date()
    if not desde:
        desde = hoy.replace(day=1).isoformat()
    if not hasta:
        siguiente = (hoy.replace(day=28) + timedelta(days=4)).replace(day=1)
        hasta = (siguiente - timedelta(days=1)).isoformat()
    try:
        mesas = svc.listar(db, desde, hasta, entidad, tipo, responsable, incluir_quitadas)
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    return {
        "desde": desde,
        "hasta": hasta,
        "total": len(mesas),
        "mesas": mesas,
        "festivos": svc.festivos_entre(desde, hasta),
    }


@router.get("/entidades", response_model=list[EntidadOut])
def entidades(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Las entidades que el motor ya conoce, con su NIT si lo sabe (para
    sugerirlas en el formulario)."""
    return svc.entidades_conocidas(db)


@router.get("/notas/{anio}/{mes}", response_model=NotaMesOut)
def leer_nota(
    anio: int,
    mes: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    try:
        return svc.nota_del_mes(db, anio, mes)
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc


@router.put("/notas/{anio}/{mes}", response_model=NotaMesOut)
def guardar_nota(
    anio: int,
    mes: int,
    datos: NotaMesIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        nota = svc.guardar_nota(db, anio, mes, datos.texto, _quien(current_user))
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    _auditar(db, current_user, "AGENDA_NOTA_MES", None, f"{anio}-{mes:02d}")
    return nota


@router.post("/importar/vista-previa", response_model=VistaPreviaOut)
async def importar_vista_previa(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Lo que se cargaría del cronograma de Excel, sin cargar nada."""
    contenido = await _leer_excel(archivo)
    try:
        return svc.vista_previa(db, contenido)
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/importar/confirmar", response_model=ImportacionOut)
async def importar_confirmar(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Carga las mesas nuevas del cronograma. Las que ya están no se repiten."""
    contenido = await _leer_excel(archivo)
    try:
        resultado = svc.confirmar_importacion(db, contenido, _quien(current_user))
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    _auditar(
        db,
        current_user,
        "AGENDA_IMPORTAR_EXCEL",
        None,
        f"archivo={archivo.filename} cargadas={resultado['cargadas']} ya_estaban={resultado['ya_estaban']}",
    )
    return resultado


@router.get("/exportar.xlsx", dependencies=[Depends(tope_por_minuto("10/minute"))])
def exportar(
    anio: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    anio = anio or ahora_utc().year
    try:
        contenido = svc.exportar_excel(db, anio)
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="CALENDARIO_CONCILIACIONES_{anio}.xlsx"'
        },
    )


@router.post("", response_model=MesaAgendaOut)
def anotar(
    datos: MesaAgendaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        mesa = svc.crear(db, datos.model_dump(exclude_unset=True), _quien(current_user))
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    _auditar(db, current_user, "AGENDA_ANOTAR", mesa["id"], f"{mesa['fecha']} {mesa['entidad']}")
    return mesa


@router.get("/{agenda_id:int}", response_model=MesaAgendaOut)
def ver(
    agenda_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    try:
        return svc.obtener(db, agenda_id)
    except svc.MesaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc


@router.patch("/{agenda_id:int}", response_model=MesaAgendaOut)
def cambiar(
    agenda_id: int,
    datos: MesaAgendaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    cambios = datos.model_dump(exclude_unset=True)
    try:
        mesa = svc.actualizar(db, agenda_id, cambios, _quien(current_user))
    except svc.MesaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc
    except svc.AgendaInvalida as exc:
        raise HTTPException(422, str(exc)) from exc
    _auditar(db, current_user, "AGENDA_CAMBIAR", agenda_id, "campos=" + ",".join(sorted(cambios)))
    return mesa


@router.delete("/{agenda_id:int}", response_model=MesaAgendaOut)
def quitar(
    agenda_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        mesa = svc.quitar(db, agenda_id, _quien(current_user))
    except svc.MesaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc
    _auditar(db, current_user, "AGENDA_QUITAR", agenda_id, f"{mesa['fecha']} {mesa['entidad']}")
    return mesa


@router.post("/{agenda_id:int}/recuperar", response_model=MesaAgendaOut)
def recuperar(
    agenda_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        mesa = svc.recuperar(db, agenda_id, _quien(current_user))
    except svc.MesaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc
    _auditar(db, current_user, "AGENDA_RECUPERAR", agenda_id, f"{mesa['fecha']} {mesa['entidad']}")
    return mesa
