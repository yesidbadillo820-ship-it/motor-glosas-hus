"""Informe de lo radicado en el servidor de radicación (Y:).

Cuatro rutas del informe: arrancar, preguntar cómo va, las cifras y descargar.
El trabajo vive en `app/services/informe_radicacion_y.py`; aquí solo se recibe
y se responde.

Desde el 17-11-2026 (RF-16), las del asistente de «Radicación y plazos»: lo que
hay que resolver, las facturas de cada cosa y el detalle de una factura,
documento por documento. El trabajo vive en
`app/services/asistente_radicacion.py`. Solo leen: nada se renombra, se mueve
ni se envía.

Y las de «Preparar paquete de radicación» (RF-17): arrancar, preguntar cómo
va, lo que quedó de una factura y las descargas. El trabajo vive en
`app/services/paquete_radicacion.py`. Escriben solo en la carpeta de los
paquetes: los originales de Y: no se tocan, y nada se envía a ninguna entidad.
"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import armar_paquete, radicar_marcas
from app.services import asistente_radicacion as asistente
from app.services import informe_radicacion_y as svc
from app.services import paquete_radicacion as paquetes
from app.core.rate_limit import tope_por_minuto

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
    #: De esas, las que el radicador ya marcó radicadas en el paso 3 de «Radicar
    #: facturas nuevas» y el informe todavía no ve (solo en lo que falta por radicar).
    ya_marcadas: int = 0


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


class MarcaDelRadicadorOut(BaseModel):
    """La marca del paso 3 de «Radicar facturas nuevas»: la palabra del
    radicador, hasta que el informe de Y: vea la factura radicada."""

    fecha_radicacion: Optional[str] = None
    radicado: str = ""
    marcada_por: str = ""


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
    marca: Optional[MarcaDelRadicadorOut] = None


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
    #: ENCONTRADO, DENTRO DEL ZIP, VER LA NOTA, ES DE OTRA FACTURA, FALTA o
    #: NO SE PUDO MIRAR (no se encontró, pero su carpeta no se dejó abrir).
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
    #: Está guardado en la carpeta de esa otra factura («HUS…»), o «».
    en_carpeta_de: str = ""
    #: El nombre trae el número de esa otra factura del informe, o «».
    nombre_de_otra: str = ""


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
    #: COMPLETO, INCOMPLETO, PARA REVISAR, SIN ARCHIVOS EN Y: o NO SE PUDO
    #: REVISAR (el servidor no dejó abrir una carpeta de la factura).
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
    #: «» si se abrieron todas las carpetas de la factura; si no, por qué no.
    sin_mirar: str = ""
    pdf_mirados: bool
    pdf_sin_reconocer: int
    avisos: list[str]
    marca: Optional[MarcaDelRadicadorOut] = None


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
def asistente_hallazgos(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cada cosa que el informe encontró, en una frase, con cuántas facturas
    son, por qué importa, qué se puede hacer y dónde se buscó. Primero lo que
    se puede resolver.

    En lo que falta por radicar dice cuántas marcó ya el radicador (17-11-2026):
    el informe no las ve radicadas hasta que el DGH las reciba."""
    datos = asistente.hallazgos()
    if datos.get("hay"):
        marcadas = asistente.marcadas_por_lista(radicar_marcas.claves_vivas(db))
        for grupo in datos["grupos"] if marcadas else ():
            for h in grupo["hallazgos"]:
                h["ya_marcadas"] = marcadas.get(h["codigo"], 0)
    return datos


def _con_su_marca(db: Session, filas: list[dict]) -> None:
    """A cada factura de la lista, la marca del radicador si la tiene. Una
    consulta por cada 500 facturas, no una por factura."""
    claves = {svc.clave_factura(f.get("factura")): f for f in filas}
    claves.pop("", None)
    for clave, marca in radicar_marcas.marcas_vivas(db, claves).items():
        claves[clave]["marca"] = radicar_marcas.en_claro(marca)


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
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    datos = asistente.facturas(hallazgo, filtros, pagina, tam)
    if hallazgo in asistente.SIN_RADICAR:
        _con_su_marca(db, datos.get("filas") or [])
    return datos


@router.get(
    "/asistente/facturas/excel",
    summary="Ese mismo listado, en Excel",
    dependencies=[Depends(tope_por_minuto("10/minute"))],
)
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
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cómo se llama cada archivo, cómo se debería llamar, dónde está y por qué
    quedó marcado; qué falta y dónde se buscó. Solo lee."""
    try:
        datos = asistente.detalle(numero, mirar_pdf=mirar_pdf)
    except ValueError as e:
        raise HTTPException(422, str(e))
    clave = svc.clave_factura(numero)
    marca = radicar_marcas.marcas_vivas(db, [clave]).get(clave) if clave else None
    if marca is not None:
        datos["marca"] = radicar_marcas.en_claro(marca)
    return datos


# ── «Preparar paquete de radicación» (17-11-2026, RF-17) ────────────────────

_EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
Factura = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class PaqueteIn(BaseModel):
    facturas: list[Factura] = Field(..., min_length=1, max_length=paquetes.TOPE_FACTURAS)
    #: Armar otra vez desde Y:, aunque el paquete tenga cambios hechos a mano.
    de_nuevo: bool = False


class CambioOut(BaseModel):
    antes: str
    despues: str
    por_que: str


class NoCopiadoOut(BaseModel):
    nombre: str
    #: Dónde está el original.
    origen: str
    motivo: str


class InstructivoOut(BaseModel):
    """Lo que pide la entidad, con el renglón de su instructivo."""

    entidad: str
    instructivo: str
    dice: list[str]
    a_mano: list[str]
    por_confirmar: list[str]


class ComprimidoOut(BaseModel):
    nombre: str
    archivos: list[str]
    #: False: la entidad no pide un comprimido por factura; es para bajarlo.
    como_lo_pide_la_entidad: bool
    nota: str


class DocumentoDelPaqueteOut(BaseModel):
    """Un renglón del índice: cómo quedó el archivo y de dónde salió."""

    nombre: str
    tipo: str
    que_es: str
    estado: str
    por_que: str
    nombre_esperado: str
    como_se_propone: str
    original: str
    origen: str
    ruta_original: str
    en_el_zip: bool
    tamano: int


class PaqueteDeUnaOut(BaseModel):
    factura: str
    entidad: str
    #: COMPLETO, PARA REVISAR, INCOMPLETO, SIN ARCHIVOS EN Y: o NO SE PREPARÓ.
    estado: str
    pendiente: list[str]
    avisos: list[str]
    #: «ARMADO DE Y:» o «REVISADO COMO ESTABA» (tenía cambios hechos a mano).
    como: str
    como_texto: str
    carpeta: str
    dia: str
    #: None si no se armó: `sin_zip` dice por qué.
    zip: Optional[ComprimidoOut] = None
    sin_zip: str
    validacion: str
    instructivo: Optional[InstructivoOut] = None
    cambios: list[CambioOut]
    documentos: list[DocumentoDelPaqueteOut]
    no_copiados: list[NoCopiadoOut]
    obligatorios: list[ObligatorioOut]
    preparado_en: str
    pedido_por: str


class ResultadoPaquetesOut(BaseModel):
    pedidas: int
    completos: int
    para_revisar: int
    incompletos: int
    sin_archivos: int
    no_preparadas: int
    con_zip: int
    #: La carpeta de los paquetes: dentro, `<ENTIDAD>\<fecha>\HUS…`.
    carpeta: str
    fecha: str
    facturas: list[PaqueteDeUnaOut]


class EstadoPaquetesOut(BaseModel):
    estado: str
    avance: str = ""
    error: Optional[str] = None
    #: Cuándo arrancó: con eso se piden las descargas de ESTE pedido.
    inicio: Optional[str] = None
    fin: Optional[str] = None
    quien: Optional[str] = None
    facturas: int = 0
    resultado: Optional[ResultadoPaquetesOut] = None


class PaqueteGuardadoOut(BaseModel):
    """El paquete que ya tiene una factura, leído de su carpeta."""

    hay: bool
    factura: str = ""
    entidad: str = ""
    dia: str = ""
    carpeta: str = ""
    #: False: lo armó el paso 2 de «Radicar facturas nuevas» y no se ha validado.
    validado: bool = False
    estado: str = ""
    pendiente: list[str] = []
    avisos: list[str] = []
    preparado_en: Optional[str] = None
    pedido_por: str = ""
    zip: str = ""
    validacion: str = ""


@router.post(
    "/asistente/paquete",
    response_model=EstadoPaquetesOut,
    summary="Preparar el paquete de radicación de una factura o de varias",
)
def preparar_paquete(
    datos: PaqueteIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Una carpeta organizada por factura, con su validación, su índice y su
    comprimido, en la carpeta de los paquetes. Solo lee Y: y net22, y no envía
    nada. Corre en segundo plano: la pantalla pregunta cómo va con
    /asistente/paquete/estado.

    La factura que el radicador ya marcó radicada no se toca. Si ya corre otro
    pedido, o el «Armar paquete» del paso 2, contesta 409 y dice de quién es."""
    claves = [c for c in (svc.clave_factura(f) for f in datos.facturas) if c]
    try:
        return paquetes.iniciar(
            datos.facturas,
            current_user.nombre or current_user.email or "?",
            set(radicar_marcas.marcas_vivas(db, claves)),
            datos.de_nuevo,
        )
    except armar_paquete.Ocupado as e:
        raise HTTPException(409, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.get(
    "/asistente/paquete/estado",
    response_model=EstadoPaquetesOut,
    summary="Cómo va la preparación de los paquetes",
)
def paquete_estado(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    return paquetes.estado_actual()


@router.get(
    "/asistente/paquete/de/{numero}",
    response_model=PaqueteGuardadoOut,
    summary="El paquete que ya tiene una factura",
)
def paquete_de_la_factura(
    numero: str, current_user: UsuarioRecord = Depends(get_auditor_o_superior)
):
    try:
        return paquetes.resumen_de(numero)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


def _del_paquete(factura: str, cual: str):
    try:
        ubicado = paquetes.ubicar(factura)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    ruta = ubicado[cual] if ubicado else None
    if ruta is None:
        que = "comprimido" if cual == "zip" else "validación"
        raise HTTPException(
            404,
            f"La factura {factura} no tiene {que} en la carpeta de los paquetes. Prepare su "
            "paquete y, si le falta algo obligatorio, complételo primero.",
        )
    return ruta


@router.get("/asistente/paquete/zip", summary="El comprimido del paquete de una factura")
def paquete_zip(
    factura: Factura = Query(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    ruta = _del_paquete(factura, "zip")
    return FileResponse(str(ruta), filename=ruta.name, media_type="application/zip")


@router.get(
    "/asistente/paquete/validacion",
    summary="La validación del paquete de una factura, con su índice (Excel)",
)
def paquete_validacion(
    factura: Factura = Query(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    ruta = _del_paquete(factura, "validacion")
    return FileResponse(str(ruta), filename=ruta.name, media_type=_EXCEL)


def _el_pedido(pedido: str) -> dict:
    """El resultado del pedido que arrancó a esa hora. Si después se preparó
    otro, ya no es el que la pantalla tiene a la vista: se dice, y no se
    entrega el de otra persona."""
    estado = paquetes.estado_actual()
    if estado.get("inicio") != pedido or not estado.get("resultado"):
        raise HTTPException(
            409,
            "Ese pedido ya no está en la memoria del motor: después se preparó otro, o el "
            "motor se reinició. Los paquetes siguen en su carpeta: bájelos factura por factura.",
        )
    return estado["resultado"]


@router.get(
    "/asistente/paquete/informe",
    summary="El informe de validación de un pedido de varias facturas (Excel)",
    dependencies=[Depends(tope_por_minuto("30/minute"))],
)
def paquete_informe(
    pedido: str = Query(..., max_length=40),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    resultado = _el_pedido(pedido)
    nombre = f"VALIDACION_DE_PAQUETES_{resultado['fecha']}.xlsx"
    return Response(
        paquetes.informe_del_lote(resultado),
        media_type=_EXCEL,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get(
    "/asistente/paquete/todo",
    summary="Los comprimidos y las validaciones de un pedido, en un solo ZIP",
    dependencies=[Depends(tope_por_minuto("30/minute"))],
)
def paquete_todo(
    pedido: str = Query(..., max_length=40),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    resultado = _el_pedido(pedido)
    try:
        ruta = paquetes.todo_del_lote(resultado)
    except ValueError as e:
        raise HTTPException(413, str(e)) from e
    return FileResponse(
        str(ruta),
        filename=f"PAQUETES_DE_RADICACION_{resultado['fecha']}.zip",
        media_type="application/zip",
        background=BackgroundTask(ruta.unlink, missing_ok=True),
    )
