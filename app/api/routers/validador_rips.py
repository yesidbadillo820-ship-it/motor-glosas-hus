"""La pestaña «RIPS» de Validadores: revisar el RIPS de una factura.

  POST /validador-rips/revisar     el JSON del RIPS → lo que se revisó y lo que no

11-11-2026. Antes la pantalla leía el archivo en el navegador y lo mandaba a
`/pre-auditoria/evaluar`, la puerta del sistema de facturación: sus avisos
de error estaban escritos para quien integra ese sistema, no para el auditor
que escogió el archivo equivocado. Aquí llega el archivo tal cual, y lo que
no sirve se dice en claro.

Acá no hay lógica: se recibe, se valida el tamaño y se responde. La revisión
vive en `app/services/validador_rips.py`.

Roles: auditor o superior. La revisión queda anotada en el libro de la
pre-auditoría con el correo de quien la hizo, y un usuario de solo consulta
no anota.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import validador_rips as svc

router = APIRouter(prefix="/validador-rips", tags=["Validador RIPS"])


async def _leer_con_tope(archivo: UploadFile) -> bytes:
    """Lee la subida sin pasar del tope: un archivo de cientos de megas no
    tiene por qué entrar entero a la memoria del motor."""
    limite = svc.MAX_MB * 1024 * 1024
    trozos: list[bytes] = []
    leido = 0
    while trozo := await archivo.read(1024 * 1024):
        leido += len(trozo)
        if leido > limite:
            raise HTTPException(
                413,
                f"El archivo pasa de {svc.MAX_MB} MB: no parece el RIPS de una factura.",
            )
        trozos.append(trozo)
    return b"".join(trozos)


@router.post("/revisar", response_model=svc.RevisionRips)
async def revisar_rips(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
) -> svc.RevisionRips:
    """Revisa el RIPS de una factura: estructura, lo que no puede ser y la cuenta.

    Lo que no es un RIPS (el CUV, otro JSON, un archivo dañado) se rechaza con
    422 y un mensaje que dice qué es y qué hacer.
    """
    # Solo el nombre, venga con la barra que venga: el motor corre en Windows
    # y en Linux, y un navegador viejo manda la ruta completa del equipo.
    nombre = (archivo.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    crudo = await _leer_con_tope(archivo)
    try:
        datos = svc.leer(crudo, nombre)
        return await svc.revisar(db, datos, actor=current_user.email or "", archivo=nombre)
    except svc.ArchivoNoSirve as e:
        raise HTTPException(422, str(e)) from e
