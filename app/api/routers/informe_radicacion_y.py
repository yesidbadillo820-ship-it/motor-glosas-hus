"""Informe de lo radicado en el servidor de radicación (Y:).

Cuatro rutas del informe: arrancar, preguntar cómo va, las cifras y descargar.
El trabajo vive en `app/services/informe_radicacion_y.py`; aquí solo se recibe
y se responde.

Desde el 17-11-2026 (RF-16), las del asistente de «Radicación y plazos»: lo que
hay que resolver, las facturas de cada cosa y el detalle de una factura,
documento por documento. El trabajo vive en
`app/services/asistente_radicacion.py`. Solo leen: nada se renombra, se mueve
ni se envía.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from app.api.deps import get_auditor_o_superior
from app.models.db import UsuarioRecord
from app.services import asistente_radicacion as asistente
from app.services import informe_radicacion_y as svc

router = APIRouter(prefix="/radicacion-y", tags=["radicacion-y"])


@router.post("/generar", summary="Arrancar el informe de lo radicado en Y:")
def generar(
    revisar_carpetas: bool = Query(
        True,
        description="Listar la carpeta de cada factura para revisar el nombre de todos "
        "los soportes (tarda minutos). Con false usa solo el índice.",
    ),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return svc.iniciar(current_user.email or current_user.nombre or "?", revisar_carpetas)


@router.get("/estado", summary="Cómo va el informe de lo radicado en Y:")
def estado(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return svc.estado_actual()


@router.get("/pantalla", summary="Las cifras del último informe, para la pantalla")
def pantalla(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """Radicadas → glosadas → ratificadas → devueltas, por entidad, por quién
    radicó y por mes, y la calidad de los soportes (página nueva, 29-10-2026).
    Sin números de factura ni datos de pacientes."""
    datos = svc.leer_pantalla()
    if datos is None:
        return {"hay": False}
    return {"hay": True, **datos}


@router.get("/descargar", summary="El último informe de lo radicado en Y: (Excel)")
def descargar(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    ruta = svc.ultimo_archivo()
    if ruta is None:
        raise HTTPException(404, "Todavía no se ha generado ningún informe. Use «Generar informe».")
    return FileResponse(
        str(ruta),
        filename=ruta.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ── El asistente de «Radicación y plazos» (17-11-2026, RF-16) ───────────────


class DesgloseOut(BaseModel):
    que: str
    facturas: int


class HallazgoOut(BaseModel):
    codigo: str
    #: La cifra dicha en una frase: «Hay 6.129 facturas que…».
    frase: str
    corto: str
    facturas: int
    valor: float
    que_pasa: str
    que_hacer: str
    donde_se_busco: str
    desglose: list[DesgloseOut]


class GrupoOut(BaseModel):
    grupo: str
    titulo: str
    hallazgos: list[HallazgoOut]


class DelInformeOut(BaseModel):
    """De cuándo es lo que se muestra y qué no se alcanzó a mirar."""

    generado_en: Optional[str] = None
    #: Cuántos días tiene el informe: 0 si es de hoy.
    informe_dias: Optional[int] = None
    #: Cuándo recorrió el motor las carpetas de Y: (lo hace solo cada noche).
    indice_construido: Optional[str] = None
    avisos: list[str] = []


class AsistenteOut(DelInformeOut):
    hay: bool
    facturas_del_informe: int = 0
    grupos: list[GrupoOut]


class FilaOut(BaseModel):
    factura: str
    entidad: str
    mes: str
    mes_texto: str
    quien: str
    envio: str
    valor: Optional[float] = None
    f_factura: Optional[str] = None
    f_radicacion: Optional[str] = None
    estado: str
    estado_texto: str
    dias: Optional[int] = None
    que_tiene: str


class OpcionOut(BaseModel):
    nombre: str
    facturas: int


class OpcionConClaveOut(BaseModel):
    clave: str
    texto: str
    facturas: int


class FacturasOut(DelInformeOut):
    hay: bool
    hallazgo: str
    grupo: str
    frase: str
    que_pasa: str
    que_hacer: str
    donde_se_busco: str
    pagina: int
    tam: int
    #: Cuántas hay con lo escogido, y cuánto valen.
    total: int
    valor: float
    #: Cuántas tiene el hallazgo sin ningún filtro.
    todas: int
    filas: list[FilaOut]
    entidades: list[OpcionOut]
    #: Entidades que no caben en la lista de escoger: se buscan por el nombre.
    mas_entidades: int
    meses: list[OpcionConClaveOut]
    quienes: list[OpcionOut]
    estados: list[OpcionConClaveOut]
    desglose: list[DesgloseOut]


class ObligatorioOut(BaseModel):
    que: str
    #: ENCONTRADO, DENTRO DEL ZIP, VER LA NOTA, ES DE OTRA FACTURA o FALTA.
    estado: str
    archivo: str
    detalle: str


class AdentroOut(BaseModel):
    nombre: str
    tipo: str
    estado: str
    por_que: str
    tamano: int


class DocumentoOut(BaseModel):
    nombre: str
    tipo: str
    que_es: str
    #: VALIDADO, CON OBSERVACIÓN, MAL NOMBRADO, DUPLICADO o REVISIÓN HUMANA.
    estado: str
    por_que: str
    #: Una propuesta: el archivo de Y: no se toca.
    nombre_esperado: str
    como_se_propone: str
    carpeta: str
    ruta: str
    tamano: int
    #: «SÍ», «NO» o «» (no se pudo comprobar): lo que dice el archivo por dentro.
    contenido_de_esta_factura: str
    pista_por_contenido: str
    adentro: list[AdentroOut]


class FaltanteOut(BaseModel):
    que: str
    por_que: str
    detalle: str
    donde_se_busco: str


class CarpetaOut(BaseModel):
    carpeta: str
    ruta: str
    archivos: int


class EnvioOut(BaseModel):
    carpeta: str
    ruta: str
    dice_ok: bool
    estado: str
    archivo: str
    evidencias: list[str]
    errores: list[str]
    dudosos: list[str]
    nota: str


class Net22Out(BaseModel):
    carpeta: str
    mirado_ahora: bool
    falta: list[str]
    nota: str


class HallazgoDeLaFacturaOut(BaseModel):
    codigo: str
    corto: str
    grupo: str


class FacturaDelInformeOut(BaseModel):
    entidad: str
    mes_texto: str
    quien: str
    envio: str
    valor: Optional[float] = None
    f_factura: Optional[str] = None
    f_radicacion: Optional[str] = None
    estado: str
    estado_texto: str
    por_que: str
    veredicto: str
    dias: Optional[int] = None
    evidencia: str
    generado_en: Optional[str] = None
    hallazgos: list[HallazgoDeLaFacturaOut]


class CuentaOut(BaseModel):
    documentos: int
    validados: int
    con_observacion: int
    mal_nombrados: int
    duplicados: int
    revision_humana: int
    faltantes: int


class PaqueteOut(BaseModel):
    #: COMPLETO, INCOMPLETO, PARA REVISAR o SIN ARCHIVOS EN Y:.
    estado: str
    pendiente: list[str]


class DetalleOut(BaseModel):
    factura: str
    leido_en: str
    del_informe: Optional[FacturaDelInformeOut] = None
    carpetas: list[CarpetaOut]
    obligatorios: list[ObligatorioOut]
    documentos: list[DocumentoOut]
    faltantes: list[FaltanteOut]
    notas: list[str]
    envios: list[EnvioOut]
    net22: Optional[Net22Out] = None
    cuenta: CuentaOut
    paquete: PaqueteOut
    pdf_mirados: bool
    pdf_sin_reconocer: int
    avisos: list[str]


_HALLAZGO = "^(" + "|".join(asistente.CATALOGO) + ")$"
_MES = r"^(|\d{4}-\d{2}|sin-mes)$"


def _filtros(
    entidad: str = Query("", max_length=200),
    mes: str = Query("", pattern=_MES),
    quien: str = Query("", max_length=120),
    estado: str = Query("", max_length=80),
    que: str = Query("", max_length=200),
    buscar: str = Query("", max_length=80),
) -> asistente.Filtros:
    return asistente.Filtros(entidad, mes, quien, estado, que, buscar)


@router.get(
    "/asistente",
    response_model=AsistenteOut,
    summary="Lo que hay que resolver, según el último informe",
)
def asistente_hallazgos(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """Cada cosa que el informe encontró, en una frase, con cuántas facturas
    son, por qué importa, qué se puede hacer y dónde se buscó. Primero lo que
    se puede resolver."""
    return asistente.hallazgos()


@router.get(
    "/asistente/facturas",
    response_model=FacturasOut,
    summary="Las facturas de una de esas cosas, con filtros y por páginas",
)
def asistente_facturas(
    hallazgo: str = Query(..., pattern=_HALLAZGO),
    filtros: asistente.Filtros = Depends(_filtros),
    pagina: int = Query(1, ge=1, le=100000),
    tam: int = Query(asistente.TAM_PAGINA, ge=1, le=asistente.TOPE_PAGINA),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return asistente.facturas(hallazgo, filtros, pagina, tam)


@router.get("/asistente/facturas/excel", summary="Ese mismo listado, en Excel")
def asistente_excel(
    hallazgo: str = Query(..., pattern=_HALLAZGO),
    filtros: asistente.Filtros = Depends(_filtros),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    try:
        contenido, nombre = asistente.excel(hallazgo, filtros)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return Response(
        contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get(
    "/asistente/factura/{numero}",
    response_model=DetalleOut,
    summary="Una factura, documento por documento, leída ahora de sus carpetas",
)
def asistente_factura(
    numero: str,
    mirar_pdf: bool = Query(
        False,
        description="Abrir también los PDF que el nombre no deja reconocer, para ver el "
        "título de su primera página. Tarda más: cada PDF viaja por la red.",
    ),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cómo se llama cada archivo, cómo se debería llamar, dónde está y por qué
    quedó marcado; qué falta y dónde se buscó. Solo lee."""
    try:
        return asistente.detalle(numero, mirar_pdf=mirar_pdf)
    except ValueError as e:
        raise HTTPException(422, str(e))
