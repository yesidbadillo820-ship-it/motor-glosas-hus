"""Las rutas de la bandeja de glosas de la página nueva (29-10-2026).

Plan: `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, etapa 3. La lógica vive en
`app/services/bandeja_glosas.py`.

OJO CON LA RUTA: `/bandeja` ya es el lector de correos de la bandeja
institucional (`bandeja.py`). Esta cuelga de `/bandeja-glosas`.

El PDF de los soportes de Y: no tiene ruta aquí: la pantalla usa
`/soportes-auto/archivo`, que desde el 03-09-2026 solo entrega un archivo que
el índice conoce para esa factura y deja la auditoría.

Datos del paciente (Ley 1581/2012): la lista y la ficha aplican la regla de
`_paciente_visible`; el documento solo se lee para quien puede ver el paciente
de esa glosa, y queda en la auditoría, igual que listar sus soportes. Desde el
30-10-2026 el documento sale tapado, con los últimos 4 dígitos
(`svc.ocultar_documento`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior, get_usuario_actual
from app.database import get_db
from app.models.db import UsuarioRecord
from app.models.schemas import CanalDeLaVentanaOut
from app.repositories.audit_repository import AuditRepository
from app.services import bandeja_glosas as svc

router = APIRouter(prefix="/bandeja-glosas", tags=["bandeja-glosas"])


class GlosaDeLaBandejaOut(BaseModel):
    id: int
    factura: Optional[str] = None
    radicado: Optional[str] = None
    consecutivo_dgh: Optional[str] = None
    entidad: str = ""
    entidad_corta: str = ""
    nit: Optional[str] = None
    paciente: Optional[str] = None
    paciente_completo: bool = False
    codigo: Optional[str] = None
    nombre_codigo: Optional[str] = None
    conceptos: int = 0
    cups: Optional[str] = None
    servicio: Optional[str] = None
    valor_objetado: float = 0
    valor_aceptado: float = 0
    estado: Optional[str] = None
    etapa: Optional[str] = None
    dias: Optional[int] = None
    fecha_vencimiento: Optional[str] = None
    responsable: Optional[str] = None
    veredicto: str
    veredicto_motivo: Optional[str] = None
    confianza: Optional[float] = None


#: Lo más largo que puede llegar la lista pegada: 300 facturas de «HUS0000585496,».
_LARGO_DE_LA_LISTA = 300 * 15


class ListaPegadaOut(BaseModel):
    """Qué pasó con cada factura de una lista pegada (E1 del lote, 16-12-2026)."""

    pedidas: int
    en_esta_vista: int
    en_otra_vista: int
    no_estan: list[str]
    tope: int
    # E2 del lote: las glosas de esta pestaña, en el orden de la bandeja (hasta 300).
    glosas: list[int] = []


class BandejaOut(BaseModel):
    items: list[GlosaDeLaBandejaOut]
    total: int
    valor_total: float = 0
    pagina: int
    por_pagina: int
    alcance: str
    vista: str
    puede_ver_todas: bool
    lista_pegada: Optional[ListaPegadaOut] = None


class EntidadGlosadaOut(BaseModel):
    entidad: str
    glosas: int
    abiertas: int
    glosado: float
    recuperado: float
    aceptado: float
    en_disputa: float
    sin_anotar: float


class CifraOut(BaseModel):
    glosas: int
    valor: float


class PorVencerOut(CifraOut):
    vencidas: int
    valor_vencidas: float = 0
    umbral_dias: int


class SinCalificarOut(CifraOut):
    con_escrito: int = 0


class ResumenOut(BaseModel):
    alcance: str
    abiertas: CifraOut
    por_vencer: PorVencerOut
    listas: CifraOut
    no_listas: CifraOut
    sin_calificar: SinCalificarOut
    ratificadas: CifraOut
    # PN-80: los borradores del piloto automático, para aprobar.
    para_aprobar: CifraOut = CifraOut(glosas=0, valor=0)
    entidades_con_abiertas: int
    por_entidad: list[EntidadGlosadaOut]
    total_entidades: int


class CasoOut(BaseModel):
    factura: Optional[str] = None
    radicado: Optional[str] = None
    consecutivo_dgh: Optional[str] = None
    entidad: str = ""
    entidad_corta: str = ""
    entidad_completa: Optional[str] = None
    nit: Optional[str] = None
    paciente: Optional[str] = None
    paciente_completo: bool = False
    etapa: Optional[str] = None
    estado: Optional[str] = None
    codigo_respuesta: Optional[str] = None
    codigo_respuesta_significado: Optional[str] = None
    codigo_respuesta_fuente: Optional[str] = None
    fecha_glosa: Optional[str] = None
    fuente_fecha_glosa: Optional[str] = None
    fecha_recepcion: Optional[str] = None
    fecha_radicacion_factura: Optional[str] = None
    fecha_vencimiento: Optional[str] = None
    dias: Optional[int] = None
    responsable: Optional[str] = None
    workflow_state: Optional[str] = None
    # PN-69: sin respuesta en el motor, «Marcar radicada» pide el motivo.
    con_respuesta: bool = False
    auditor_email: Optional[str] = None
    numero_nota_credito: Optional[str] = None


class ValoresOut(BaseModel):
    facturado: Optional[float] = None
    fuente_facturado: Optional[str] = None
    objetado: float = 0
    aceptado: float = 0
    en_disputa: float = 0
    recuperado: float = 0


class SoporteDelSelloOut(BaseModel):
    """Un soporte que el sello halló: el documento, el archivo y la página."""

    documento: str = ""
    archivo: str = ""
    pagina: Optional[int] = None


class SelloOut(BaseModel):
    """El sello de la evidencia del escrito de un ítem (F2, PU-32): VERIFICADO,
    NO_VERIFICADO, REFUTADO, ESCRITO_CAMBIO o SIN_SELLO, con su motivo."""

    estado: str
    motivo: str = ""
    soportes: list[SoporteDelSelloOut] = Field(default_factory=list)
    sellado_en: Optional[str] = None
    sello_anterior: Optional[str] = None


class ConceptoOut(BaseModel):
    codigo: Optional[str] = None
    nombre: Optional[str] = None
    cups: Optional[str] = None
    servicio: Optional[str] = None
    valor_objetado: float = 0
    motivo_entidad: Optional[str] = None
    # F2 (02-12-2026): solo en los ítems de verdad (los de `conceptos_glosa`). La
    # glosa sin ítems no lleva sello: no entra en el indicador 3.
    sello: Optional[SelloOut] = None


class PruebaOut(BaseModel):
    aplica: bool = False
    cita: Optional[bool] = None


class EscritoOut(BaseModel):
    html: str = ""
    texto: str = ""
    parrafos: list[str] = []
    fuente: Optional[str] = None
    generado_en: Optional[str] = None
    normas: list[str] = []
    prueba: PruebaOut = PruebaOut()
    # 03-11-2026: lo guardado es el letrero «GLOSA REQUIERE SOPORTES», no un escrito.
    pendiente: Optional[str] = None


class VeredictoOut(BaseModel):
    estado: str
    motivos: list = []
    faltan: list = []
    soportes_citados: Optional[dict] = None
    calificado_en: Optional[str] = None
    veredicto_anterior: Optional[str] = None
    origen: Optional[str] = None
    confianza: Optional[float] = None
    confianza_nivel: Optional[str] = None


class PilotoOut(BaseModel):
    """Lo que decidió el piloto automático de un borrador (PN-80)."""

    confianza: Optional[float] = None
    riesgo: str = ""
    regla: str = ""
    modelo: str = ""
    cuando: Optional[str] = None
    nota: Optional[str] = None
    detenida_por_ocr: bool = False
    se_puede_liberar: bool = False


class EnvioDelMotorOut(BaseModel):
    """Si el motor puede enviar el correo él mismo desde el buzón del hospital
    (P-258): `modo` «prueba» (solo al mismo buzón) o «real». Nunca la clave."""

    configurado: bool = False
    desde: Optional[str] = None
    modo: str = "prueba"


class ValoresDelCorreoOut(BaseModel):
    """Lo glosado y lo aceptado que dice la carátula del PDF que se manda (26-11-2026)."""

    glosado: float = 0
    aceptado: float = 0


class CorreoDeRespuestaOut(BaseModel):
    """Cómo se manda por correo la respuesta a esta entidad (P-160, 26-11-2026)."""

    entidad: str
    etapa: Optional[str] = None
    desde: Optional[str] = None
    para: list[str] = []
    asunto: str
    texto: str
    adjuntos: Optional[str] = None
    fuente: Optional[str] = None
    motor: Optional[EnvioDelMotorOut] = None
    valores: Optional[ValoresDelCorreoOut] = None
    #: 27-11-2026: «PLANTILLA» (app/data/correo_de_respuesta_de_glosas.json, confirmado
    #: con un correo enviado) o «FICHA» (las direcciones de la ficha de Cartera, que la
    #: ventana pide revisar antes de enviar).
    origen: str = "PLANTILLA"
    por_confirmar: bool = False
    tambien_en_fisico: bool = False
    #: PN-92 (30-11-2026): el nombre del PDF si la entidad lo recibe con otro que el de
    #: la factura (SANITAS: «{gi}.pdf») y el Excel que va pegado al correo, si lo pide
    #: («900006037.xlsx»).
    nombre_del_pdf: Optional[str] = None
    excel: Optional[str] = None
    #: 30-11-2026 (SALUD MIA): la entidad se contesta en su plataforma y este correo es
    #: para cuando la plataforma no deja responder. La ventana de «Marcar radicada» lo
    #: ofrece con un botón, en vez de pedirlo siempre.
    opcional: bool = False
    plataforma: Optional[str] = None


class FichaOut(BaseModel):
    id: int
    caso: CasoOut
    valores: ValoresOut
    conceptos: list[ConceptoOut]
    escrito: EscritoOut
    veredicto: VeredictoOut
    piloto: Optional[PilotoOut] = None
    correo_de_respuesta: Optional[CorreoDeRespuestaOut] = None
    #: 27-11-2026: por dónde se contesta la entidad, y el robot del portal si la radica
    #: desde la ventana de «Marcar radicada».
    canal: Optional[CanalDeLaVentanaOut] = None


class SoporteOut(BaseModel):
    nombre: Optional[str] = None
    tipo: Optional[str] = None
    tipo_codigo: Optional[str] = None
    kb: Optional[int] = None
    mes: Optional[str] = None
    anio: Optional[int] = None
    citado: bool = False
    exigido: bool = False
    pagina: Optional[int] = None
    por_que: Optional[str] = None


class NormaArchivoOut(BaseModel):
    cual: str
    etiqueta: str
    nombre: str
    esta: bool = False


class NormaOut(BaseModel):
    """Una resolución del hospital que va con la respuesta (Fase 4, 03-11-2026)."""

    clave: str
    numero: str
    fecha: Optional[str] = None
    tema: Optional[str] = None
    vigencia: Optional[str] = None
    archivos: list[NormaArchivoOut] = []


class SoportesOut(BaseModel):
    soportes: list[SoporteOut]
    construyendo: bool = False
    motivo: Optional[str] = None
    exige: list[str] = []
    repetidos: int = 0
    normas_del_hospital: list[NormaOut] = []
    # 18-11-2026: el motor no alcanza el servidor de soportes; lo dice y por qué.
    sin_servidor: Optional[str] = None


class DocumentoOut(BaseModel):
    documento: Optional[str] = None
    problema: Optional[str] = None
    fuente: Optional[str] = None


# 08-12-2026 (Fase 5 de la auditoría, «response_model en las rutas de glosas más usadas»):
# la última respuesta de datos de la Bandeja que no tenía contrato. `extra="allow"`: si el
# servicio agrega una llave, la pantalla la sigue recibiendo; lo declarado se valida.
class ArchivoEnviadoOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    nombre: str
    kb: Union[int, float] = 0
    mes: Union[int, str] = ""
    anio: Union[int, str] = ""
    entidad: str = ""
    consecutivo: Optional[str] = ""
    por: str = Field(
        ...,
        description="«factura»: trae el número en el nombre; «consecutivo»: es de todo el envío",
    )


class RespuestasEnviadasOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    estado: str
    cuantos: int = 0
    propios: Optional[int] = None
    archivos: list[ArchivoEnviadoOut] = []
    consecutivos: list[str] = []
    indice_de: Optional[Union[int, float]] = None
    detalle: str = ""


def _auditar(
    db: Session, usuario: UsuarioRecord, accion: str, tabla: str, detalle: str, request: Request
) -> None:
    try:
        AuditRepository(db).registrar(
            usuario_email=usuario.email,
            usuario_rol=getattr(usuario, "rol", "") or "",
            accion=accion,
            tabla=tabla,
            detalle=detalle[:500],
            ip=request.client.host if request.client else None,
        )
    except Exception:  # noqa: BLE001 — la auditoría nunca tumba la respuesta
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])


def _glosa(db: Session, glosa_id: int):
    try:
        return svc.glosa_o_error(db, glosa_id)
    except svc.GlosaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("", response_model=BandejaOut)
def lista(
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    vista: str = Query("abiertas", pattern="^(abiertas|cerradas|todas)$"),
    entidad: str = "",
    estado: str = "",
    veredicto: str = Query("", pattern="^(|LISTO|NO_LISTO|SIN)$"),
    q: str = Query("", max_length=80),
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(30, ge=5, le=svc.POR_PAGINA_MAX),
    causal: str = Query("", pattern="^([A-Za-z]{2})?$"),
    vence: bool = False,
    vencidas: bool = False,
    para_aprobar: bool = False,
    facturas: str = Query("", max_length=_LARGO_DE_LA_LISTA),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """`facturas`: una lista pegada (E1 del lote, 16-12-2026), separadas por coma,
    espacio o renglón; la respuesta dice en `lista_pegada` qué pasó con cada una."""
    return svc.lista(
        db,
        current_user,
        alcance=alcance,
        vista=vista,
        entidad=entidad,
        estado=estado,
        veredicto=veredicto,
        q=q,
        pagina=pagina,
        por_pagina=por_pagina,
        causal=causal,
        vence=vence,
        vencidas=vencidas,
        para_aprobar=para_aprobar,
        facturas=facturas,
    )


class UbicacionOut(BaseModel):
    """En qué página de la lista cae una glosa (T2.3). `pagina` es 0 si no está."""

    pagina: int
    total: int
    por_pagina: int


@router.get("/ubicacion", response_model=UbicacionOut)
def ubicacion(
    glosa: int = Query(..., ge=1),
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    vista: str = Query("abiertas", pattern="^(abiertas|cerradas|todas)$"),
    entidad: str = "",
    estado: str = "",
    veredicto: str = Query("", pattern="^(|LISTO|NO_LISTO|SIN)$"),
    q: str = Query("", max_length=80),
    por_pagina: int = Query(30, ge=5, le=svc.POR_PAGINA_MAX),
    causal: str = Query("", pattern="^([A-Za-z]{2})?$"),
    vence: bool = False,
    vencidas: bool = False,
    para_aprobar: bool = False,
    facturas: str = Query("", max_length=_LARGO_DE_LA_LISTA),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """T2.3 del encargo del 23-11-2026: con los mismos filtros de la lista, en qué
    página cae la glosa, para que un enlace a una glosa de otra página la muestre."""
    return svc.ubicacion(
        db,
        current_user,
        glosa,
        por_pagina=por_pagina,
        alcance=alcance,
        vista=vista,
        entidad=entidad,
        estado=estado,
        veredicto=veredicto,
        q=q,
        causal=causal,
        vence=vence,
        vencidas=vencidas,
        para_aprobar=para_aprobar,
        facturas=facturas,
    )


@router.get("/resumen", response_model=ResumenOut)
def resumen(
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    entidad: str = Query("", max_length=80),
    facturas: str = Query("", max_length=_LARGO_DE_LA_LISTA),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Las cifras de Inicio con la regla de la bandeja: abiertas, por vencer,
    listas y no listas, y lo glosado por entidad (objetado, recuperado,
    aceptado, en disputa y sin anotar). Sin datos de pacientes. Con `facturas`, las
    de esa lista pegada (sin guardarlas)."""
    return svc.resumen(db, current_user, alcance=alcance, entidad=entidad, facturas=facturas)


class CalificarOut(BaseModel):
    revisadas: int
    listas: int
    no_listas: int
    sin_calificar: int
    ultimo_id: int
    quedan: int
    alcance: str


@router.post("/calificar-sin-ia", response_model=CalificarOut)
def calificar_sin_ia(
    request: Request,
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    entidad: str = Query("", max_length=80),
    despues_de: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Califica, sin IA, las abiertas «sin calificar» que ya tienen escrito
    (30-10-2026). Va de a 100: la pantalla vuelve a pedir con `despues_de`
    hasta que `quedan` sea 0. El gestor, lo suyo; coordinación, lo que vea.
    No cambia ningún escrito; queda en la auditoría."""
    salida = svc.calificar_sin_ia(
        db, current_user, alcance=alcance, entidad=entidad, despues_de=despues_de
    )
    if salida["revisadas"]:
        _auditar(
            db,
            current_user,
            "CALIFICAR_SIN_IA",
            "historial",
            f"revisadas={salida['revisadas']} listas={salida['listas']} "
            f"no_listas={salida['no_listas']} sin_calificar={salida['sin_calificar']} "
            f"alcance={salida['alcance']} entidad={entidad[:40]} hasta_id={salida['ultimo_id']}",
            request,
        )
    return salida


@router.get("/{glosa_id:int}", response_model=FichaOut)
def ficha(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    try:
        return svc.ficha(db, current_user, glosa_id)
    except svc.GlosaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc


class HitoOut(BaseModel):
    """Uno de los cinco hitos del reloj de la factura (F1, PU-30)."""

    numero: int
    clave: str
    nombre: str
    de_quien: str
    dias_habiles: int
    desde: str
    hasta: str
    fuente: str
    estado: str
    inicio: Optional[str] = None
    limite: Optional[str] = None
    cumplido_en: Optional[str] = None
    dias_restantes: Optional[int] = None
    dias_usados: Optional[int] = None
    urgencia: str
    texto: str
    cuantas: dict[str, int] = Field(default_factory=dict)


class RelojOut(BaseModel):
    """El reloj de los cinco hitos de la factura de la glosa. Con la bandera
    RELOJ_CINCO_HITOS apagada (PU-30.5) solo dice `encendido: false`."""

    encendido: bool
    factura: Optional[str] = None
    glosas: int = 0
    urgencia: Optional[str] = None
    texto: Optional[str] = None
    manda: Optional[str] = None
    hitos: list[HitoOut] = Field(default_factory=list)


@router.get("/{glosa_id:int}/reloj", response_model=RelojOut)
def reloj(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Los cinco plazos de la factura y su estado único (F1 del plan único)."""
    try:
        return svc.reloj_de_la_factura(db, glosa_id)
    except svc.GlosaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc


class RenglonDeLaFichaOut(BaseModel):
    """Un dato de la ficha del pagador, con el archivo de donde salió."""

    texto: str
    archivo: str
    detalle: str = ""


class CampoDeLaFichaOut(BaseModel):
    """Uno de los cinco campos: formato, soportes, canal, plazo o cláusula.
    Sin renglones, `sin_dato` dice por qué."""

    clave: str
    titulo: str
    renglones: list[RenglonDeLaFichaOut] = Field(default_factory=list)
    sin_dato: Optional[str] = None


class FichaDelPagadorOut(BaseModel):
    """Lo que exige la entidad de la glosa (F3 del plan único). Si ningún
    registro la conoce, `con_ficha` es False y `sin_ficha` lo dice."""

    entidad: str
    nit: Optional[str] = None
    con_ficha: bool
    sin_ficha: Optional[str] = None
    campos: list[CampoDeLaFichaOut] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)
    revisados: list[str] = Field(default_factory=list)


@router.get("/{glosa_id:int}/ficha-del-pagador", response_model=FichaDelPagadorOut)
def ficha_del_pagador(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Lo que exige la entidad de la glosa: formato, soportes, canal, plazo y
    cláusula, cada dato con el archivo de donde salió (F3 del plan único). Solo
    lee; nunca muestra usuarios ni claves."""
    try:
        return svc.ficha_del_pagador(db, glosa_id)
    except svc.GlosaNoEncontrada as exc:
        raise HTTPException(404, str(exc)) from exc


class GiDelDiaOut(BaseModel):
    """El GI con que el mismo usuario ya radicó hoy otra glosa de la misma entidad
    (PN-87). Vacío si no hay."""

    consecutivo: Optional[str] = None
    factura: Optional[str] = None
    entidad: Optional[str] = None


@router.get("/{glosa_id:int}/gi-del-dia", response_model=GiDelDiaOut)
def gi_del_dia(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """PN-87 (Yesid, 26-11-2026): «cuando son de la misma entidad y las respondo el
    mismo dia les coloco el mismo GI». La ventana de «Marcar radicada» lo propone. Solo
    mira lo que radicó quien pregunta: cada gestor saca su GI. La lógica vive en
    `app/services/gi_del_dia.py`."""
    from app.services.gi_del_dia import gi_del_dia_de_la_glosa

    return gi_del_dia_de_la_glosa(db, _glosa(db, glosa_id), current_user) or GiDelDiaOut()


@router.get("/{glosa_id:int}/soportes", response_model=SoportesOut)
def soportes(
    glosa_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Los PDF de la factura en Y:, sin la ruta del disco, con lo que la glosa
    necesita primero (lo que cita el escrito y lo que pide la causal, PN-05).
    Saber qué historias clínicas hay ya es dato del paciente: queda en la
    auditoría, como en /soportes-auto/factura."""
    g = _glosa(db, glosa_id)
    salida = svc.soportes_de_la_glosa(db, g)
    _auditar(
        db,
        current_user,
        "LISTAR_SOPORTES_FACTURA",
        "soportes_share",
        f"factura={(g.factura or '')[:50]} encontrados={len(salida['soportes'])} desde=bandeja",
        request,
    )
    return salida


@router.get("/{glosa_id:int}/documento", response_model=DocumentoOut)
def documento(
    glosa_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El documento del paciente, leído del RIPS de la factura (no se guarda).
    Solo para quien ve el paciente de esta glosa (la regla de las listas)."""
    g = _glosa(db, glosa_id)
    if not svc.puede_ver_paciente(current_user, g):
        raise HTTPException(
            403, "Los datos del paciente de esta glosa solo los ve su gestor y coordinación."
        )
    salida = svc.documento_del_paciente(g.factura, svc.periodos_de_la_glosa(g))
    if salida.get("documento"):
        _auditar(
            db,
            current_user,
            "VER_DOCUMENTO_PACIENTE",
            "historial",
            f"glosa={g.id} factura={(g.factura or '')[:50]} fuente=RIPS",
            request,
        )
    return salida


class PacienteOut(BaseModel):
    nombre: Optional[str] = None
    documentos: list[str] = []
    fuente: Optional[str] = None
    problema: Optional[str] = None
    guardado: bool = False


@router.get("/{glosa_id:int}/paciente", response_model=PacienteOut)
def paciente(
    glosa_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El nombre del paciente de una glosa que llegó sin él (la hoja de
    recepción no lo trae), leído de la factura (FEV) del servidor de
    facturación electrónica o, si ahí no está, de la radicada. Se guarda en la
    glosa, que es el campo de siempre del nombre, para que la lista y la
    búsqueda lo tengan. Solo para quien ve el paciente de esta glosa."""
    g = _glosa(db, glosa_id)
    if not svc.puede_ver_paciente(current_user, g):
        raise HTTPException(
            403, "Los datos del paciente de esta glosa solo los ve su gestor y coordinación."
        )
    salida = svc.completar_el_paciente(db, g)
    if salida.get("guardado"):
        _auditar(
            db,
            current_user,
            "VER_PACIENTE_FEV",
            "historial",
            f"glosa={g.id} factura={(g.factura or '')[:50]} fuente={salida.get('fuente') or ''}",
            request,
        )
    return salida


@router.get(
    "/{glosa_id:int}/respuestas-enviadas",
    response_model=RespuestasEnviadasOut,
    response_model_exclude_unset=True,
)
def respuestas_enviadas(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Lo que ya se le envió a la entidad por esta factura (MC-16): los
    archivos de RESPUESTA GLOSAS (GI-GR-DEV) en Z:, con su número estable."""
    from app.services import respuestas_glosa_enviadas as enviadas

    g = _glosa(db, glosa_id)
    if not g.factura:
        return {"estado": "SIN_RESPUESTA", "archivos": [], "detalle": "La glosa no tiene factura."}
    return enviadas.de_la_factura(g.factura)


@router.get("/{glosa_id:int}/norma")
def archivo_de_la_norma(
    glosa_id: int,
    request: Request,
    clave: str = Query(..., pattern="^[a-z0-9-]{3,40}$"),
    cual: str = Query(..., pattern="^(resolucion|anexo|correo)$"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Abre una resolución del hospital de las que van con esta glosa (Fase 4,
    03-11-2026). Los candados de la respuesta enviada: la ruta no viene de la
    pantalla, solo se abre lo del catálogo (`resoluciones_hus`) y solo si es
    de las que le tocan a esta glosa."""
    from app.services import resoluciones_hus

    g = _glosa(db, glosa_id)
    de_la_glosa = {n["clave"] for n in svc.normas_del_hospital(g, _filas_de_conceptos(db, g))}
    ruta = resoluciones_hus.ruta_del_archivo(clave, cual) if clave in de_la_glosa else None
    if ruta is None:
        raise HTTPException(
            404, "Esa resolución no es de esta glosa, o no está en la carpeta del servidor."
        )
    _auditar(
        db,
        current_user,
        "VER_RESOLUCION_HUS",
        "resoluciones_hus_share",
        f"glosa={g.id} clave={clave} cual={cual}",
        request,
    )
    return FileResponse(
        str(ruta),
        media_type="application/pdf" if str(ruta).lower().endswith(".pdf") else None,
        filename=Path(str(ruta)).name,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store"},
    )


def _filas_de_conceptos(db: Session, g) -> list:
    from app.models.db import ConceptoGlosaRecord

    return (
        db.query(
            ConceptoGlosaRecord.codigo_glosa,
            ConceptoGlosaRecord.cups_codigo,
            ConceptoGlosaRecord.observacion_eps,
        )
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .all()
    )


@router.get("/{glosa_id:int}/respuesta-enviada")
def archivo_de_la_respuesta(
    glosa_id: int,
    request: Request,
    archivo: str = Query(..., pattern="^[0-9a-f]{16}$"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Abre un archivo de la respuesta ya enviada de esta glosa, con los mismos
    candados de la mesa de conciliación: la ruta nunca viene de la pantalla, el
    archivo tiene que ser de esa factura y estar dentro de las carpetas de las
    respuestas (`respuestas_glosa_enviadas.ruta_del_archivo`)."""
    from app.services import respuestas_glosa_enviadas as enviadas

    g = _glosa(db, glosa_id)
    ruta = enviadas.ruta_del_archivo(g.factura or "", archivo) if g.factura else None
    if ruta is None:
        raise HTTPException(
            404, "Ese archivo no está entre lo enviado de esa factura, o ya no está en la carpeta."
        )
    _auditar(
        db,
        current_user,
        "VER_RESPUESTA_GLOSA_ENVIADA",
        "respuestas_glosa_share",
        f"glosa={g.id} factura={(g.factura or '')[:50]} archivo={Path(ruta).name[:120]}",
        request,
    )
    media = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".xml": "application/xml",
        ".json": "application/json",
        ".txt": "text/plain; charset=utf-8",
    }.get(Path(ruta).suffix.lower(), "application/octet-stream")
    return FileResponse(
        ruta,
        media_type=media,
        filename=Path(ruta).name,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store"},
    )
