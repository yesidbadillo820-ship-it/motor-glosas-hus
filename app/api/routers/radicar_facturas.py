"""Radicar facturas: el flujo de cuatro pasos (04-11-2026, RF-10).

Paso 1, Revisar: escoger entidad y mes, y ver cada factura LISTA o NO LISTA con
el porqué. Las facturas salen del último «Informe de lo radicado en Y:». El
trabajo vive en `app/services/radicar_facturas.py`; aquí solo se recibe y se
responde. Sin rutas del disco de las fuentes ni datos de pacientes.

Paso 2, Armar paquete: `app/services/armar_paquete.py`.
Paso 3, Radicar: el radicador radica a mano y marca aquí lo que ya subió
(`app/services/radicar_marcas.py`). Nada se envía.

11-11-2026 (Yesid: «Sigue con todos los arreglos», los ocho de la prueba y
error del 10-11): el paso 1 sabe lo que ya se armó o se marcó y cuenta los días
hábiles a hoy; se puede buscar una factura y bajar la tabla a Excel; el armado
dice de quién es y la lista se baja por entidad.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import armar_paquete, radicar_marcas
from app.services import radicar_facturas as svc
from app.core.rate_limit import tope_por_minuto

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
    #: Cuántos días tiene el informe: 0 si es de hoy.
    informe_dias: Optional[int] = None
    #: La carpeta donde se arman los paquetes en este equipo.
    carpeta_paquetes: str = ""
    #: La carpeta de los soportes radicados (Y:), con su nombre de red, de donde
    #: salen el ZIP y los soportes de cada factura. Vacía si el equipo no la tiene.
    carpeta_soportes: str = ""
    #: Cuántas entidades tiene la ficha: una factura falsa de piloto por cada una.
    entidades_ficha: int = 0
    #: Lo escogido, con el nombre de hoy de la entidad.
    entidad: str = ""
    mes: str = ""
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
    #: «lista» (falta armarla), «armada», «marcada» (radicada según el radicador) o «no_lista».
    grupo: str = "no_lista"
    #: La fecha de su paquete armado, si lo tiene.
    armado: Optional[str] = None
    marca_fecha: Optional[str] = None
    marca_radicado: str = ""


class TotalesOut(BaseModel):
    facturas: int
    #: Completas, a tiempo y sin paquete: las que faltan por armar.
    listas: int
    armadas: int = 0
    marcadas: int = 0
    no_listas: int
    valor: float
    valor_listas: float


class RevisarOut(BaseModel):
    hay_informe: bool
    generado_en: Optional[str] = None
    informe_dias: Optional[int] = None
    entidad: str
    mes: str
    totales: TotalesOut
    filas: list[FacturaOut]
    #: Cuántas hay con lo que se pidió ver y buscar (salen `filas`, hasta el tope).
    encontradas: int = 0
    recortadas: int


_MES = r"^(|\d{4}-\d{2}|sin-mes)$"
_VER = r"^(|LISTA|ARMADA|NO LISTA)$"


@router.get(
    "/opciones",
    response_model=OpcionesOut,
    summary="Las entidades y los meses con facturas por radicar",
)
def opciones(
    entidad: str = Query("", max_length=200),
    mes: str = Query("", pattern=_MES),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Las cuentas son las de lo escogido: con una entidad, cada mes dice las
    facturas de esa entidad; con un mes, cada entidad dice las de ese mes."""
    contenido = svc.leer()
    return svc.opciones(contenido, entidad, mes, trabajo=radicar_marcas.trabajo(db, contenido)) | {
        "carpeta_paquetes": str(armar_paquete.carpeta_paquetes()),
        "carpeta_soportes": armar_paquete.carpeta_de_soportes(),
        "entidades_ficha": len(armar_paquete.entidades_de_la_ficha()),
    }


def _revisado(db: Session, entidad: str, mes: str, ver: str, buscar: str, tope: Optional[int]):
    contenido = svc.leer()
    return svc.revisar(
        contenido,
        entidad,
        mes,
        tope,
        ver,
        buscar,
        trabajo=radicar_marcas.trabajo(db, contenido, entidad),
    )


@router.get(
    "/revisar",
    response_model=RevisarOut,
    summary="Paso 1: las facturas de una entidad y un mes, LISTA o NO LISTA y por qué",
)
def revisar(
    entidad: str = Query("", max_length=200),
    mes: str = Query("", pattern=_MES),
    ver: str = Query("", pattern=_VER),
    buscar: str = Query("", max_length=40),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Como están HOY: los días hábiles contados a hoy, y sabiendo cuáles ya
    tienen paquete armado o marca de radicada. `ver` y `buscar` se aplican antes
    de cortar en 3.000."""
    return _revisado(db, entidad, mes, ver, buscar, svc.TOPE_FILAS)


@router.get(
    "/revisar/excel",
    summary="Paso 1: lo que está a la vista, en Excel y sin tope",
    dependencies=[Depends(tope_por_minuto("10/minute"))],
)
def revisar_excel(
    entidad: str = Query("", max_length=200),
    mes: str = Query("", pattern=_MES),
    ver: str = Query("", pattern=_VER),
    buscar: str = Query("", max_length=40),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    revisado = _revisado(db, entidad, mes, ver, buscar, None)
    if not revisado["hay_informe"]:
        raise HTTPException(404, "Todavía no hay un informe de Y:: no hay nada que bajar.")
    nombre = svc.nombre_del_excel(revisado["entidad"], revisado["mes"])
    return Response(
        svc.excel(revisado, ver, buscar),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


# ── Paso 2: armar el paquete (04-11-2026, RF-10 y RF-09) ───────────────────


class ArmarIn(BaseModel):
    entidad: str = Field(..., min_length=1, max_length=200)
    mes: str = Field(..., pattern=r"^(\d{4}-\d{2}|sin-mes)$")
    #: Volver a armar también las que ya tienen paquete (Facturación corrigió algo).
    de_nuevo: bool = False


class ResultadoArmadoOut(BaseModel):
    entidad: str
    mes: str
    facturas: int
    armadas: int
    #: Ya tenían paquete, de hoy o de otro día: no se repiten.
    ya_estaban: int
    #: Ya marcadas radicadas por el radicador: no se arman.
    marcadas: int = 0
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
    #: Quién lo pidió (para que el que llega después sepa de quién es).
    quien: Optional[str] = None
    resultado: Optional[ResultadoArmadoOut] = None


class PilotoDeUnaEntidadOut(BaseModel):
    entidad: str
    factura: str
    estado: str
    archivos: list[str]
    carpeta: str


class PilotoFallidoOut(BaseModel):
    entidad: str
    motivo: str


class PilotosOut(BaseModel):
    #: Cuántos pilotos quedaron armados y de cuántas entidades se pidieron.
    pilotos: int
    entidades: int
    #: La carpeta de los paquetes: dentro, `<ENTIDAD>\<fecha>`.
    carpeta: str
    fecha: str
    para_revisar: int = 0
    #: Uno de muestra: qué trae la carpeta de cada factura falsa.
    ejemplo: Optional[PilotoDeUnaEntidadOut] = None
    fallidas: list[PilotoFallidoOut] = []


@router.post(
    "/armar",
    response_model=EstadoArmadoOut,
    summary="Paso 2: armar el paquete de las LISTAS de una entidad y un mes",
)
def armar(
    datos: ArmarIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Una carpeta por factura en la carpeta de los paquetes (RF-10). Solo lee
    Y: y net22; no envía nada. Corre en segundo plano: la pantalla pregunta
    cómo va con /armar/estado.

    No arma la que ya tiene paquete ni la que el radicador ya marcó radicada.
    Si ya corre el armado de otra entidad, contesta 409 y dice de quién es."""
    try:
        return armar_paquete.iniciar(
            datos.entidad,
            datos.mes,
            current_user.nombre or current_user.email or "?",
            radicar_marcas.marcadas(db, svc.leer(), datos.entidad, datos.mes),
            datos.de_nuevo,
        )
    except armar_paquete.Ocupado as e:
        raise HTTPException(409, str(e)) from e


@router.get("/armar/estado", response_model=EstadoArmadoOut, summary="Cómo va el armado")
def armar_estado(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return armar_paquete.estado_actual()


@router.get("/armar/lista", summary="La lista para el radicador más nueva de una entidad (Excel)")
def armar_lista(
    entidad: str = Query(..., min_length=1, max_length=200),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Se lee de la carpeta de la entidad, no de «el último armado» del motor:
    así no baja la de otra entidad ni se pierde cuando el motor se reinicia."""
    contenido = svc.leer()
    ruta = armar_paquete.lista_de(
        svc.nombre_unico(entidad, contenido), alias=(contenido or {}).get("alias")
    )
    if ruta is None:
        raise HTTPException(
            404, f"Todavía no hay una lista de {entidad}: arme su paquete en el paso 2."
        )
    return FileResponse(
        str(ruta),
        filename=ruta.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post(
    "/piloto",
    response_model=PilotosOut,
    summary="Los pilotos: una factura falsa por cada entidad de la ficha (RF-04)",
)
def piloto(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """17-11-2026, Yesid: «Primero, los pilotos con la facturas falsas de todas
    las entidades». Hasta ese día era una sola, la de COOSALUD. Cada una queda
    en la carpeta de su entidad y sale marcada PILOTO en el paso 3. Ninguna se
    envía."""
    try:
        return armar_paquete.armar_pilotos()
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
    #: La factura falsa de un piloto: no se sube a ninguna entidad (RF-04).
    piloto: bool = False
    situacion: str
    marca: Optional[MarcaOut] = None
    informe: InformeFacturaOut


class ListaOut(BaseModel):
    nombre: str
    fecha: str


class TotalesRadicarOut(BaseModel):
    paquetes: int
    #: De esos paquetes, cuántos son facturas falsas de piloto.
    pilotos: int = 0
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
    informe_dias: Optional[int] = None
    #: La lista para el radicador más nueva de la entidad, si ya se armó algo.
    lista: Optional[ListaOut] = None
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
