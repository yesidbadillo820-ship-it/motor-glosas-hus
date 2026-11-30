"""Herramientas PDF del motor (tipo iLovePDF), 07-10-2026.

El auditor sube uno o varios archivos, elige la herramienta y descarga el
resultado. El archivo no sale del motor del hospital: se procesa en una
carpeta temporal que se borra al terminar y no se guarda en ninguna parte.
La lógica vive en `app/services/herramientas_pdf.py`; aquí solo se recibe,
se valida y se responde.

Acceso: AUDITOR o superior, igual que los conversores del Centro de
Automatización.
"""

from __future__ import annotations

import io
import json
import zipfile
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.api.routers.automatizaciones import _nombre_para_header
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import herramientas_pdf as svc

router = APIRouter(prefix="/herramientas-pdf", tags=["herramientas-pdf"])

_TIPOS = {".pdf": "application/pdf", ".png": "image/png", ".zip": "application/zip"}


def _opciones(crudo: str) -> dict[str, str]:
    try:
        datos = json.loads(crudo or "{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "Las opciones deben ser un objeto JSON")
    if not isinstance(datos, dict):
        raise HTTPException(400, "Las opciones deben ser un objeto JSON")
    return {str(k): str(v) for k, v in datos.items()}


def _descarga(nombre: str, datos: bytes, extra: dict[str, str]) -> StreamingResponse:
    ext = ("." + nombre.rsplit(".", 1)[-1].lower()) if "." in nombre else ""
    cabeceras = {
        # filename= para los navegadores viejos; filename*= lleva las tildes.
        "Content-Disposition": (
            f'attachment; filename="{_nombre_para_header(nombre)}"; '
            f"filename*=UTF-8''{quote(nombre)}"
        ),
        **extra,
    }
    return StreamingResponse(
        io.BytesIO(datos),
        media_type=_TIPOS.get(ext, "application/octet-stream"),
        headers=cabeceras,
    )


@router.get("")
def listar_herramientas(current_user: UsuarioRecord = Depends(get_auditor_o_superior)):
    """El catálogo, para que la pantalla pinte cada herramienta sola."""
    return {
        "herramientas": svc.catalogo(),
        "limite_mb": svc.MAX_BYTES // 1048576,
        "max_archivos": svc.MAX_ARCHIVOS,
    }


@router.post("/info")
async def info_pdf(
    archivo: UploadFile = File(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cuántas páginas tiene, si tiene clave y si trae texto (o es escaneo)."""
    contenido = await archivo.read()
    if len(contenido) > svc.MAX_BYTES:
        raise HTTPException(400, f"El archivo pasa de {svc.MAX_BYTES // 1048576} MB")
    try:
        return svc.info(contenido)
    except svc.ErrorHerramienta as e:
        raise HTTPException(400, str(e))


@router.post("/{herramienta_id}")
async def procesar(
    herramienta_id: str,
    archivos: list[UploadFile] = File(...),
    opciones: str = Form("{}"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Corre la herramienta y devuelve el archivo (o un ZIP si salen varios).

    Queda en la auditoría quién usó qué herramienta y sobre qué archivos —el
    nombre y el peso, nunca el contenido, la clave ni lo que se mandó tachar—.
    """
    h = svc.obtener(herramienta_id)
    if h is None:
        raise HTTPException(404, f"No existe la herramienta '{herramienta_id}'")
    opts = _opciones(opciones)
    leidos: list[tuple[str, bytes]] = []
    total = 0
    for a in archivos:
        datos = await a.read()
        total += len(datos)
        if total > svc.MAX_BYTES:
            raise HTTPException(
                400, f"Entre todos pasan de {svc.MAX_BYTES // 1048576} MB, el máximo por vez."
            )
        leidos.append((a.filename or "archivo", datos))
    try:
        res = svc.ejecutar(herramienta_id, leidos, opts)
    except svc.ErrorHerramienta as e:
        raise HTTPException(400, str(e))

    try:
        from app.repositories.audit_repository import AuditRepository

        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=current_user.rol,
            accion="HERRAMIENTA_PDF",
            tabla="herramientas_pdf",
            campo=herramienta_id,
            detalle=json.dumps(
                {
                    "herramienta": herramienta_id,
                    "archivos": [n for n, _ in leidos][:20],
                    "bytes_entrada": total,
                    "paginas_entrada": res.paginas_entrada,
                    "generados": [n for n, _ in res.archivos][:20],
                    "segundos": round(res.segundos, 2),
                },
                ensure_ascii=False,
            )[:1900],
        )
        db.commit()
    except Exception:  # la auditoría no puede tumbar un resultado ya hecho
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])

    extra = {
        "X-Archivos-Generados": str(len(res.archivos)),
        "X-Segundos": f"{res.segundos:.2f}",
        # El mensaje lleva tildes: viaja codificado y la pantalla lo decodifica.
        "X-Mensaje": quote(res.mensaje),
    }
    if len(res.archivos) == 1:
        nombre, datos = res.archivos[0]
        return _descarga(nombre, datos, extra)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in res.archivos:
            z.writestr(nombre, datos)
    base = leidos[0][0].rsplit(".", 1)[0] if leidos else herramienta_id
    return _descarga(f"{base}_{herramienta_id}.zip", buffer.getvalue(), extra)
