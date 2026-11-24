"""Objeciones para DGH — armar el archivo de cargue desde la pantalla.

El auditor sube las glosas que mandó la entidad y el export de servicios
facturados del DGH, y recibe los dos archivos de siempre: el que se sube al
DGH y el respaldo con la hoja REVISAR. Antes de descargar nada ve el resumen
del cruce, para decidir con datos y no a ciegas.

Casi todas las entidades mandan un Excel; EMSSANAR manda PDF, uno por
factura, y por eso el archivo de la entidad admite varios.

Si DGH devolvió el cargue con errores de valor, se puede subir también su
archivo de errores (FAMISANAR, desde el 23-11-2026): el motor pone el tope del
copago y completa lo que no cabe en otros suministros de la factura.

El trabajo lo hacen los bots de `tools/` a través de
`app/services/objeciones_dgh_service.py`: acá no hay reglas de negocio, solo
recibir, validar y responder.

Rutas:
    GET  /objeciones-dgh/entidades          las entidades que sabe leer
    POST /objeciones-dgh/procesar           sube los archivos y devuelve el resumen
    GET  /objeciones-dgh/{id}/objeciones.xlsx   el archivo que se sube al DGH
    GET  /objeciones-dgh/{id}/cruce.xlsx        el respaldo con la hoja REVISAR
    GET  /objeciones-dgh/{id}/paquete.zip       los dos, juntos

Acceso: AUDITOR o superior. Armar el cargue es trabajo de gestión.
"""

from __future__ import annotations

import io
import uuid
import zipfile

from cachetools import TTLCache
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.deps import get_auditor_o_superior
from app.core.logging_utils import logger
from app.database import get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.services import objeciones_dgh_service as svc

router = APIRouter(prefix="/objeciones-dgh", tags=["Objeciones DGH"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# Los archivos armados esperan acá a que el auditor los descargue. Media hora
# alcanza de sobra para mirar el resumen y bajarlos; después se sueltan solos
# para no dejar datos de pacientes en memoria más de lo necesario.
_RESULTADOS: TTLCache = TTLCache(maxsize=32, ttl=30 * 60)

# EMSSANAR manda un PDF por factura. 300 es el tope de facturas que recibe el
# DGH en un archivo, así que más que eso tampoco serviría.
MAX_ARCHIVOS_ENTIDAD = 300

# Los archivos de errores de DGH de un mismo lote: uno por cada cargue fallido.
MAX_ARCHIVOS_ERRORES = 10


class EntidadFicha(BaseModel):
    """Una entidad del catálogo, para el selector de la pantalla."""

    id: str
    nombre: str
    corto: str
    columnas: int
    ayuda: str
    # "xlsx" (un Excel) o "pdf" (uno o varios PDF, como EMSSANAR).
    formato: str = "xlsx"


class RespuestaProceso(BaseModel):
    """El resumen del cruce y las llaves para descargar los archivos."""

    id: str = Field(..., description="Con esto se descargan los archivos")
    entidad: str
    entidad_id: str
    fecha: str
    facturas: int
    objeciones: int
    valor_total: int
    confianza: dict[str, int]
    ubicadas: int
    pendientes: int
    revisar: list[dict]
    por_factura: list[dict]
    reglas_ok: bool
    fallas_reglas: list[str]
    avisos: list[str]
    # PN-59: los renglones negativos o en cero, para aclararlos con la entidad.
    por_aclarar: list[dict] = []
    nombre_objeciones: str
    nombre_cruce: str


@router.get("/entidades", response_model=list[EntidadFicha])
def listar_entidades(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """Las entidades cuyo formato de glosas sabe leer el motor."""
    return svc.catalogo_entidades()


async def _leer(archivo: UploadFile | None, cual: str, *, admite_pdf: bool = False) -> bytes:
    if archivo is None:
        raise HTTPException(400, f"Falta el archivo {cual}.")
    nombre = (archivo.filename or "").lower()
    permitidas = (".xlsx", ".xlsm", ".pdf") if admite_pdf else (".xlsx", ".xlsm")
    if not nombre.endswith(permitidas):
        que = "un Excel (.xlsx) o un PDF" if admite_pdf else "un Excel (.xlsx)"
        raise HTTPException(400, f"El archivo {cual} debe ser {que}.")
    datos = await archivo.read()
    if not datos:
        raise HTTPException(400, f"El archivo {cual} llegó vacío.")
    if len(datos) > svc.MAX_BYTES:
        raise HTTPException(
            413, f"El archivo {cual} pesa más de {svc.MAX_BYTES // (1024 * 1024)} MB."
        )
    return datos


@router.post("/procesar", response_model=RespuestaProceso)
async def procesar(
    archivo_entidad: list[UploadFile] = File(
        ...,
        description="Glosas de la entidad: un Excel, o los PDF de EMSSANAR (uno por factura)",
    ),
    archivo_dgh: UploadFile = File(..., description="Export de servicios facturados del DGH"),
    archivo_errores: list[UploadFile] | None = File(
        None,
        description=(
            "Opcional: el archivo de errores que devolvió DGH al grabar el cargue de este "
            "mismo lote (hoja VALIDACIONIMPORTACION). Por ahora, FAMISANAR."
        ),
    ),
    entidad: str = Form("", description="id de la entidad; vacío = detectarla sola"),
    fecha: str = Form("", description="Fecha de la objeción (AAAA-MM-DD); vacío = hoy"),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cruza los archivos y deja listos los dos Excel para descargar."""
    if not archivo_entidad:
        raise HTTPException(400, "Falta el archivo de glosas de la entidad.")
    if len(archivo_entidad) > MAX_ARCHIVOS_ENTIDAD:
        raise HTTPException(
            400,
            f"Son demasiados archivos ({len(archivo_entidad)}). El tope es "
            f"{MAX_ARCHIVOS_ENTIDAD} por lote.",
        )
    datos_entidad = [await _leer(a, "de la entidad", admite_pdf=True) for a in archivo_entidad]
    datos_dgh = await _leer(archivo_dgh, "del DGH")
    errores = [a for a in (archivo_errores or []) if a is not None and (a.filename or "")]
    if len(errores) > MAX_ARCHIVOS_ERRORES:
        raise HTTPException(
            400,
            f"Son demasiados archivos de errores ({len(errores)}). El tope es "
            f"{MAX_ARCHIVOS_ERRORES}: suba solo los del cargue de este lote.",
        )
    datos_errores = [await _leer(a, "de errores de DGH") for a in errores]

    try:
        resultado = svc.procesar(
            datos_entidad,
            datos_dgh,
            entidad_id=entidad.strip() or None,
            fecha=fecha.strip() or None,
            errores=datos_errores,
        )
    except svc.ErrorObjeciones as e:
        raise HTTPException(400, str(e)) from e
    except Exception:
        # 24-10-2026: decía «Revisá el log del servidor», que el auditor no
        # tiene cómo ver. El error con su traza queda en el registro; el aviso
        # dice que no hay nada para subir y qué mandar para revisarlo.
        logger.exception("Objeciones DGH: falló el armado del cargue")
        raise HTTPException(
            500,
            "No se armó el archivo de OBJECIONES: el motor tuvo un error inesperado con "
            "estos archivos. No quedó nada para subir a DGH. Mande al chat un pantallazo "
            "de este aviso y los archivos que subió.",
        )

    identificador = uuid.uuid4().hex
    _RESULTADOS[identificador] = (current_user.id, resultado)
    logger.info(
        "Objeciones DGH: %s armó %s objeciones de %s (%s), %s por revisar",
        current_user.email,
        resultado.objeciones,
        resultado.entidad,
        resultado.fecha,
        resultado.pendientes,
    )
    return {"id": identificador, **resultado.resumen()}


def _recuperar(identificador: str, usuario: UsuarioRecord) -> svc.Resultado:
    guardado = _RESULTADOS.get(identificador)
    if not guardado:
        raise HTTPException(404, "El resultado ya no está disponible: vuelva a subir los archivos.")
    dueno, resultado = guardado
    if dueno != usuario.id:
        raise HTTPException(403, "Ese resultado es de otro usuario.")
    return resultado


def _descarga(contenido: bytes, nombre: str, tipo: str) -> StreamingResponse:
    return StreamingResponse(
        io.BytesIO(contenido),
        media_type=tipo,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


#: Lo que queda en «Auditoría» cuando se baja el archivo con renglones aclarados.
ACCION_ACLARADAS = "OBJECIONES_ACLARADAS"


def _solo_si_esta_aclarado(r, aclarado: bool, usuario: UsuarioRecord, db) -> None:
    """19-11-2026 (PN-59). Yesid, sobre P-111: «El archivo no se sube hasta
    aclararlos con la entidad; la pantalla los lista para eso». Con renglones
    negativos o en cero, el archivo para DGH solo sale con «Ya los aclaré con
    la entidad», y queda anotado quién lo dijo. El archivo no se cambia."""
    if not r.por_aclarar:
        return
    if not aclarado:
        raise HTTPException(409, svc.sin_aclarar(r.por_aclarar))
    facturas = sorted({x["factura"] for x in r.por_aclarar if x["factura"]})
    try:
        db.add(
            AuditLogRecord(
                usuario_email=(usuario.email or "")[:200] or None,
                accion=ACCION_ACLARADAS,
                tabla="objeciones_dgh",
                campo="renglones_por_aclarar",
                valor_nuevo=str(len(r.por_aclarar)),
                detalle=(
                    f"Bajó {r.nombre_objeciones} con {len(r.por_aclarar)} renglón(es) con valor "
                    "negativo o en cero, que dijo haber aclarado con la entidad. Facturas: "
                    + (", ".join(facturas[:20]) or "sin número")
                    + (f" y {len(facturas) - 20} más" if len(facturas) > 20 else "")
                    + " (PN-59)."
                )[:2000],
            )
        )
        db.commit()
    except Exception:  # noqa: BLE001 — la nota no frena la descarga ya confirmada
        db.rollback()
        logger.exception("Objeciones DGH: no se anotó la descarga con renglones aclarados")
    logger.info(
        "Objeciones DGH: %s bajó %s con %s renglones aclarados",
        usuario.email,
        r.nombre_objeciones,
        len(r.por_aclarar),
    )


@router.get("/{identificador}/objeciones.xlsx")
def descargar_objeciones(
    identificador: str,
    aclarado: bool = Query(False, description="«Ya los aclaré con la entidad» (PN-59)"),
    db=Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El archivo que se sube al DGH."""
    r = _recuperar(identificador, current_user)
    _solo_si_esta_aclarado(r, aclarado, current_user, db)
    return _descarga(r.objeciones_xlsx, r.nombre_objeciones, XLSX)


@router.get("/{identificador}/cruce.xlsx")
def descargar_cruce(
    identificador: str, current_user: UsuarioRecord = Depends(get_auditor_o_superior)
):
    """El respaldo del auditor, con las hojas CRUCE, REVISAR y RESUMEN."""
    r = _recuperar(identificador, current_user)
    return _descarga(r.cruce_xlsx, r.nombre_cruce, XLSX)


@router.get("/{identificador}/paquete.zip")
def descargar_paquete(
    identificador: str,
    aclarado: bool = Query(False, description="«Ya los aclaré con la entidad» (PN-59)"),
    db=Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Los dos archivos juntos, para guardarlos de una."""
    r = _recuperar(identificador, current_user)
    _solo_si_esta_aclarado(r, aclarado, current_user, db)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(r.nombre_objeciones, r.objeciones_xlsx)
        z.writestr(r.nombre_cruce, r.cruce_xlsx)
    buffer.seek(0)
    nombre = r.nombre_objeciones.replace("OBJECIONES_", "OBJECIONES_DGH_").replace(".xlsx", ".zip")
    return _descarga(buffer.getvalue(), nombre, "application/zip")
