"""POST /consultas/soportes — preguntarle a los PDF desde «Analizar glosa».

P-80 (MP-09), 19-10-2026. El gestor escribe una pregunta en la misma caja de
la glosa («¿en dónde dice que se le hizo el procedimiento, en qué fecha y qué
médico?») y el motor contesta con el archivo, la página, la fecha, el médico
y una cita copiada del soporte.

La ruta solo recibe, valida y responde. Lo demás vive en
`app/services/consulta_soportes.py`:
  - Lo subido va PRIMERO y además se suman los soportes de esa factura en el
    servidor de radicación (MP-04). Los repetidos se quitan por CONTENIDO, no
    por nombre: dos archivos distintos que se llaman igual (radicado y vuelto
    a radicar) se leen los dos, con rótulos distintos, y el repetido de
    verdad se dice en `soportes_omitidos`.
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
    # El rótulo del archivo, único en la consulta («HC.pdf (2)» si otro
    # archivo distinto también se llama «HC.pdf»).
    archivo: str
    # Cómo se llama el archivo de verdad.
    nombre_archivo: str = ""
    # Para los subidos: en qué puesto llegó (0 = el primero), para abrir el
    # archivo correcto aunque dos se llamen igual.
    posicion_subido: Optional[int] = None
    pagina: int
    folio: Optional[int] = None
    ubicacion: str
    fecha: str = ""
    medico: str = ""
    # La IA dio una fecha (o un médico) y no está escrita así en esa página.
    # Vacío y sin esto: la IA no lo dio. La pantalla nunca dice «no aparece
    # en esa página»: eso el motor no lo sabe (revisión del 19-10).
    fecha_sin_comprobar: bool = False
    medico_sin_comprobar: bool = False
    # Copiada de la página (no de lo que escribió la IA), con lo que va justo
    # antes y justo después.
    cita: str
    contexto_antes: str = ""
    contexto_despues: str = ""
    origen: str
    # Solo en `para_revisar`: por qué no se da por comprobado.
    motivo: str = ""


class HallazgoSinComprobar(BaseModel):
    """Lo que dijo la IA y Python no encontró escrito en la página que nombró.
    NO está comprobado: la pantalla lo muestra marcado así."""

    archivo: str = ""
    pagina: int = 0
    cita: str = ""
    motivo: str = ""


class PaginasSinTexto(BaseModel):
    archivo: str
    paginas: list[int] = Field(default_factory=list)


class PaginasSinLeer(BaseModel):
    archivo: str
    desde: int
    hasta: int
    # «tope» (más páginas de las que se leen por pregunta) o «tiempo».
    motivo: str = ""


class DocumentoLeido(BaseModel):
    archivo: str
    nombre_archivo: str = ""
    posicion_subido: Optional[int] = None
    # Las páginas del PDF y cuántas se leyeron (menos, si se pasó del tope).
    paginas: int
    paginas_leidas: int = 0
    origen: str


class SoporteOmitido(BaseModel):
    nombre_archivo: str = ""
    motivo: str = ""
    # Si podía traer lo preguntado (no lo traen el RIPS, el XML de la factura,
    # el CUV ni un repetido). Si podía, la respuesta no es «no aparece».
    podia_tenerlo: bool = True
    # La frase de arriba (o el aviso) ya lo nombra: la tarjeta no lo repite.
    # La frase nombra los primeros 6; los demás los lista la tarjeta.
    en_la_frase: bool = False


class RespuestaConsultaSoportes(BaseModel):
    encontrado: bool
    # «encontrado»: comprobado en el texto de la página.
    # «para_revisar»: la IA dijo dónde, pero no se pudo dar por comprobado
    #   (justo antes dice «no»/«se solicita»…, o la cita no está escrita así).
    # «incompleto»: no apareció en lo leído, pero quedó sin leer algo que
    #   podía tenerlo (ver paginas_por_fuera / _sin_ver_otras_palabras /
    #   _recortadas / _sin_texto / _sin_leer, los soportes_omitidos con
    #   podia_tenerlo y servidor_sin_leer).
    # «no_aparece»: se leyó todo lo que podía tenerlo y no está.
    # «sin_respuesta»: la IA no contestó o no hubo nada legible.
    estado: str = cs.ESTADO_SIN_RESPUESTA
    respuesta: str
    hallazgos: list[HallazgoComprobado] = Field(default_factory=list)
    para_revisar: list[HallazgoComprobado] = Field(default_factory=list)
    sin_comprobar: list[HallazgoSinComprobar] = Field(default_factory=list)
    no_comprobados: int = 0
    paginas_sin_texto: list[PaginasSinTexto] = Field(default_factory=list)
    # Páginas que nombran lo preguntado (o, si ninguna lo nombra, las que no
    # alcanzaron a entrar) y que la IA no vio.
    paginas_por_fuera: list[PaginasSinTexto] = Field(default_factory=list)
    # Páginas con texto que NO nombran lo preguntado y que la IA no vio: lo
    # pueden decir con otras palabras que la lista de sinónimos médicos no tiene
    # («Td adulto» por «vacuna antitetánica»; el «toxoide» ya se busca, P-86).
    paginas_sin_ver_otras_palabras: list[PaginasSinTexto] = Field(default_factory=list)
    # Páginas muy largas de las que la IA vio solo un pedazo.
    paginas_recortadas: list[PaginasSinTexto] = Field(default_factory=list)
    # Páginas que ni se leyeron (tope de páginas por pregunta, o tiempo).
    paginas_sin_leer: list[PaginasSinLeer] = Field(default_factory=list)
    documentos: list[DocumentoLeido] = Field(default_factory=list)
    soportes_usados: list[str] = Field(default_factory=list)
    soportes_omitidos: list[SoporteOmitido] = Field(default_factory=list)
    # Cuando los soportes del servidor no se buscaron o no se pudieron leer
    # (el índice abriéndose, demorado o caído): la frase, o «».
    servidor_sin_leer: str = ""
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

    subidos: list[tuple[str, bytes, str, int]] = []
    omitidos: list[dict] = []
    # El puesto en que llegó cada archivo va con él: si dos se llaman igual,
    # la pantalla abre el correcto. Los repetidos se quitan en el servicio,
    # por contenido (antes se botaba en silencio el segundo con el mismo
    # nombre, aunque fuera otro archivo).
    for posicion, a in enumerate(archivos):
        nombre = a.filename or "soporte.pdf"
        datos = await a.read(MAX_BYTES_PDF + 1)
        # Lo subido que no se lee podía traer lo preguntado (un escaneado
        # guardado como imagen, un PDF muy pesado): la respuesta no puede ser
        # «no aparece» (revisión del 19-10, hallazgo 19).
        if len(datos) > MAX_BYTES_PDF:
            omitidos.append(
                {"nombre_archivo": nombre, "motivo": "pesa más de 15 MB", "podia_tenerlo": True}
            )
        elif not datos.startswith(b"%PDF"):
            omitidos.append(
                {"nombre_archivo": nombre, "motivo": "no es un PDF", "podia_tenerlo": True}
            )
        else:
            subidos.append((nombre, datos, cs.ORIGEN_SUBIDO, posicion))
    if not subidos and not factura:
        motivos = "; ".join(f"{o['nombre_archivo']}: {o['motivo']}" for o in omitidos)
        raise HTTPException(422, f"Ninguno de los archivos se pudo usar ({motivos}).")

    servidor: dict = {"documentos": [], "omitidos": [], "indexados": 0, "aviso": "", "sin_leer": ""}
    if factura:
        restante = tope - (time.monotonic() - inicio)
        servidor = await cs.soportes_del_servidor(
            factura,
            cupo=MAX_ARCHIVOS - len(subidos),
            max_bytes=MAX_BYTES_PDF,
            espera_s=min(30.0, restante / 2),
        )
    documentos: list[cs.ArchivoDeEntrada] = [*subidos]
    documentos += [(n, d, cs.ORIGEN_SERVIDOR) for n, d in servidor["documentos"]]

    resultado = await cs.preguntar_a_los_soportes(
        pregunta,
        documentos,
        omitidos=omitidos + servidor["omitidos"],
        aviso_previo=servidor["aviso"],
        presupuesto_s=tope - (time.monotonic() - inicio),
        servidor_sin_leer=servidor.get("sin_leer", ""),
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
