"""POST /consultas/soportes — preguntarle a los PDF desde «Analizar glosa».

P-80 (MP-09), 19-10-2026. El gestor escribe una pregunta en la misma caja de
la glosa («¿en dónde dice que se le hizo el procedimiento, en qué fecha y qué
médico?») y el motor contesta con el archivo, la página, la fecha, el médico
y una cita copiada del soporte.

La ruta solo recibe, valida y responde. Lo demás vive en
`app/services/consulta_soportes.py`:
  - Lo subido va PRIMERO y además se suman los soportes de esa factura en el
    servidor de radicación (MP-04), sin repetir un archivo que ya vino subido.
  - Los mismos topes que /analizar: 10 PDF, 15 MB cada uno, firma `%PDF`.
  - Cada consulta queda en el registro de acceso a datos del paciente
    (CONSULTA_SOPORTES), sin la pregunta: puede traer el nombre del paciente.
  - Toda la consulta termina antes del corte del túnel (`espera_maxima`).
  - El modelo de IA solo se le muestra al administrador (decisión del 06-10).
  - No se guarda nada: ni en Mis glosas, ni en caché.

Sin `from __future__ import annotations`, a propósito: con el decorador del
límite de llamadas (slowapi), FastAPI no alcanza a resolver las anotaciones
escritas como texto y la ruta revienta con cualquier archivo (lo mismo que en
analizar.py).
"""

import time
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.api.routers.analizar import MAX_ARCHIVOS, MAX_BYTES_PDF
from app.core.config import espera_maxima
from app.core.logging_utils import logger
from app.core.rate_limit import limiter
from app.database import get_db
from app.models.db import ROL_SUPER_ADMIN, UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services import consulta_soportes as cs
from app.services.rate_limit_ia import consumir_cupo_ia as _consumir_cupo_ia

router = APIRouter(prefix="/consultas", tags=["consultas"])

MIN_PREGUNTA = 5
MAX_PREGUNTA = 1000
# Lo que puede durar la consulta entera, debajo del corte del túnel (~100 s).
# Se deja aire también para lo que tardó en subir el multipart.
TOPE_CONSULTA_S = 75.0


class HallazgoComprobado(BaseModel):
    archivo: str
    pagina: int
    folio: Optional[int] = None
    ubicacion: str
    fecha: str = ""
    medico: str = ""
    cita: str
    origen: str


class PaginasSinTexto(BaseModel):
    archivo: str
    paginas: list[int] = Field(default_factory=list)


class DocumentoLeido(BaseModel):
    archivo: str
    paginas: int
    origen: str


class SoporteOmitido(BaseModel):
    nombre_archivo: str = ""
    motivo: str = ""


class RespuestaConsultaSoportes(BaseModel):
    encontrado: bool
    # «encontrado», «no_aparece» o «sin_respuesta» (la IA no contestó o no
    # hubo nada legible: no es lo mismo que «no aparece»).
    estado: str = cs.ESTADO_SIN_RESPUESTA
    respuesta: str
    hallazgos: list[HallazgoComprobado] = Field(default_factory=list)
    no_comprobados: int = 0
    paginas_sin_texto: list[PaginasSinTexto] = Field(default_factory=list)
    documentos: list[DocumentoLeido] = Field(default_factory=list)
    soportes_usados: list[str] = Field(default_factory=list)
    soportes_omitidos: list[SoporteOmitido] = Field(default_factory=list)
    soportes_indexados: int = 0
    paginas_enviadas: int = 0
    aviso: str = ""
    factura: str = ""
    # Solo para el administrador: a los demás roles no les llega.
    modelo: Optional[str] = None


@router.post(
    "/soportes",
    summary="Preguntarle a los PDF de los soportes",
    description=(
        "Contesta una pregunta con lo que dicen los PDF subidos y los del servidor de "
        "radicación de la factura: archivo, página, fecha, médico y una cita comprobada "
        "en la página. Lo que no aparece no se inventa."
    ),
)
@limiter.limit("20/minute")
async def preguntar_a_los_soportes(
    request: Request,
    pregunta: str = Form(""),
    factura: Optional[str] = Form(None),
    archivos: Optional[list[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(_consumir_cupo_ia),
) -> dict:
    inicio = time.monotonic()
    tope = espera_maxima(TOPE_CONSULTA_S)

    pregunta = (pregunta or "").strip()
    if not MIN_PREGUNTA <= len(pregunta) <= MAX_PREGUNTA:
        raise HTTPException(
            422,
            f"Escriba la pregunta con al menos {MIN_PREGUNTA} letras y no más de 1.000 caracteres.",
        )
    factura = (factura or "").strip().upper()[:50]
    archivos = [a for a in (archivos or []) if a is not None and a.filename]
    if len(archivos) > MAX_ARCHIVOS:
        raise HTTPException(
            422,
            f"Se pueden mandar hasta {MAX_ARCHIVOS} PDF por pregunta y llegaron "
            f"{len(archivos)}. Quite los que no necesite.",
        )
    if not archivos and not factura:
        raise HTTPException(
            422,
            "Para preguntar hace falta un PDF o el número de la factura: con la factura, "
            "el motor busca sus soportes en el servidor de radicación.",
        )

    subidos: list[tuple[str, bytes, str]] = []
    omitidos: list[dict] = []
    for a in archivos:
        nombre = a.filename or "soporte.pdf"
        datos = await a.read(MAX_BYTES_PDF + 1)
        if len(datos) > MAX_BYTES_PDF:
            omitidos.append({"nombre_archivo": nombre, "motivo": "pesa más de 15 MB"})
        elif not datos.startswith(b"%PDF"):
            omitidos.append({"nombre_archivo": nombre, "motivo": "no es un PDF"})
        elif any(n == nombre for n, _, _ in subidos):
            continue  # el mismo archivo dos veces
        else:
            subidos.append((nombre, datos, cs.ORIGEN_SUBIDO))
    if not subidos and not factura:
        motivos = "; ".join(f"{o['nombre_archivo']}: {o['motivo']}" for o in omitidos)
        raise HTTPException(422, f"Ninguno de los archivos se pudo usar ({motivos}).")

    servidor: dict = {"documentos": [], "omitidos": [], "indexados": 0, "aviso": ""}
    if factura:
        restante = tope - (time.monotonic() - inicio)
        servidor = await cs.soportes_del_servidor(
            factura,
            {n for n, _, _ in subidos},
            cupo=MAX_ARCHIVOS - len(subidos),
            max_bytes=MAX_BYTES_PDF,
            espera_s=min(30.0, restante / 2),
        )
    documentos = subidos + [(n, d, cs.ORIGEN_SERVIDOR) for n, d in servidor["documentos"]]

    resultado = await cs.preguntar_a_los_soportes(
        pregunta,
        documentos,
        omitidos=omitidos + servidor["omitidos"],
        aviso_previo=servidor["aviso"],
        presupuesto_s=tope - (time.monotonic() - inicio),
    )
    resultado["soportes_indexados"] = servidor["indexados"]
    resultado["factura"] = factura

    # Registro de acceso a datos del paciente. Sin la pregunta: puede traer
    # el nombre del paciente.
    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="CONSULTA_SOPORTES",
            tabla="soportes_share",
            detalle=(
                f"factura={factura or '-'} pdfs_subidos={len(subidos)} "
                f"del_servidor={len(servidor['documentos'])} "
                f"paginas={sum(d['paginas'] for d in resultado.get('documentos', []))}"
            ),
            ip=request.client.host if request.client else None,
        )
    except Exception as e:  # noqa: BLE001 — el registro nunca tumba la respuesta
        logger.warning(f"[CONSULTA-SOPORTES] No se pudo dejar el registro: {type(e).__name__}")

    respuesta = RespuestaConsultaSoportes.model_validate(resultado)
    es_admin = getattr(current_user, "rol", "") == ROL_SUPER_ADMIN
    return respuesta.model_dump(exclude=None if es_admin else {"modelo"})
