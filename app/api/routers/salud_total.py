"""Pantalla «Salud Total»: notificación de glosas → archivo de respuesta.

OT-033 · 13-08-2026. La pantalla existe en el menú del portal y su
JavaScript llama a `/api/salud-total/preview` y `/api/salud-total/procesar`,
pero el router se había borrado en la limpieza de mayo de 2026 (commit
«cleanup: salud_total»). Solo se borró el router: el servicio
`salud_total_service` siguió en su sitio, completo y con sus pruebas. Por
eso la pantalla respondía «Not Found» — no le faltaba el motor, le faltaba
la puerta.

Se repone la puerta tal como estaba, con dos cambios mínimos:

  · pide rol AUDITOR o superior en vez de cualquier sesión, porque por acá
    salen documentos que se radican ante la entidad;
  · avisa cuando la respuesta se calcula sin fecha de recepción de la
    factura (ver `sin_fecha_recepcion` en el servicio).
"""

import hashlib
import io
import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.models.schemas import SaludTotalPreviewOut
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.salud_total_service import (
    a_bytes_portal,
    generar_nombre_archivo,
    generar_txt_respuesta,
    procesar_glosas_salud_total,
)
from app.core.rate_limit import tope_por_minuto

logger = logging.getLogger("motor_glosas")

router = APIRouter(prefix="/api/salud-total", tags=["Salud Total"])

# Cuántas filas se devuelven a la pantalla de vista previa. El archivo se
# genera completo; esto solo evita mandarle 3.000 filas al navegador.
MAX_FILAS_PREVIEW = 50

# ── El análisis con IA no se paga dos veces (13-11-2026, PN-37) ────────────
# «Vista previa» con «Analizar con IA» pasaba cada glosa por la IA, y
# «Descargar respuesta» las volvía a pasar TODAS: el doble de tiempo y de cupo,
# y lo descargado podía no ser lo que se había visto (la IA no escribe dos veces
# igual). Lo que se analizó se guarda un rato, por persona, archivo y fecha: si
# se descarga eso mismo, sale lo que ya se vio.
MINUTOS_QUE_SE_GUARDA_EL_ANALISIS = 30
ANALISIS_QUE_SE_GUARDAN = 6
_analisis_ia: dict[str, tuple[float, list[dict], dict]] = {}


def _llave_del_analisis(quien: str, contenido: bytes, fecha: datetime | None) -> str:
    sello = hashlib.sha256()
    sello.update((quien or "").lower().encode("utf-8"))
    sello.update(b"\0")
    sello.update(fecha.strftime("%Y-%m-%d").encode() if fecha else b"sin-fecha")
    sello.update(b"\0")
    sello.update(contenido)
    return sello.hexdigest()


def _guardar_analisis(llave: str, respuestas: list[dict], resumen: dict) -> None:
    ahora = time.monotonic()
    _analisis_ia[llave] = (ahora, respuestas, resumen)
    # Solo los más nuevos: una notificación trae decenas de filas, no miles,
    # pero no se deja crecer.
    for vieja in sorted(_analisis_ia, key=lambda k: _analisis_ia[k][0])[:-ANALISIS_QUE_SE_GUARDAN]:
        _analisis_ia.pop(vieja, None)


def _analisis_guardado(llave: str) -> tuple[list[dict], dict] | None:
    guardado = _analisis_ia.get(llave)
    if not guardado:
        return None
    cuando, respuestas, resumen = guardado
    if time.monotonic() - cuando > MINUTOS_QUE_SE_GUARDA_EL_ANALISIS * 60:
        _analisis_ia.pop(llave, None)
        return None
    return respuestas, resumen


def _sobre_el_plazo(respuestas: list[dict], fecha: datetime | None) -> dict:
    """Lo que la pantalla necesita para explicar el plazo.

    `sin_fecha_recepcion` es verdad cuando no hay con qué contarlo. Eso pasa sin
    fecha, pero también cuando la fecha que se puso es POSTERIOR a la de la
    glosa: ahí la pantalla decía «ingrese la fecha», y la persona ya la había
    puesto. Se dicen las dos cosas por separado, con la fecha de la glosa.
    """
    sin_fecha = any(r.get("SinFechaRecepcion") for r in respuestas)
    fechas = sorted(
        {r.get("FechaGlosa") for r in respuestas if r.get("FechaGlosa")},
        key=lambda f: datetime.strptime(f, "%d/%m/%Y"),
    )
    return {
        "sin_fecha_recepcion": sin_fecha,
        "fecha_recepcion_posterior": bool(fecha) and sin_fecha,
        "fecha_de_la_glosa": fechas[0] if fechas else None,
        # A cuántas respuestas se les recortó el final para caber en lo que
        # admite la entidad (500 letras): la pantalla lo avisa.
        "observaciones_recortadas": sum(1 for r in respuestas if r.get("ObservacionRecortada")),
    }


def _decodificar_contenido(contenido: bytes) -> str:
    """Decodifica UTF-8 y cae a Latin-1, que es como llegan los archivos.

    Las notificaciones de Salud Total vienen en latin-1: leerlas como UTF-8
    parte las tildes de los nombres de los pacientes y de los motivos.
    """
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return contenido.decode(enc)
        except UnicodeDecodeError:
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo se lee sin lo que no se entiende
    return contenido.decode("utf-8", errors="ignore")


def _fecha_recepcion(valor: str | None) -> datetime | None:
    """Lee la fecha que digitó el auditor. None si no la puso o es inválida.

    None NO significa cero días: significa que no hay con qué contar el
    plazo, y el servicio se encarga de no afirmar un número inventado.
    """
    if not valor:
        return None
    try:
        return datetime.strptime(valor.strip(), "%Y-%m-%d")
    except ValueError:
        return None


def _respuestas(contenido: bytes, tipo: str, fecha: datetime | None) -> list[dict]:
    texto = _decodificar_contenido(contenido)
    try:
        respuestas = procesar_glosas_salud_total(texto, tipo, fecha)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not respuestas:
        raise HTTPException(
            status_code=400,
            detail=(
                "No se encontraron glosas en el archivo. Verifique que sea la "
                "notificación de Salud Total y que traiga filas bajo el encabezado."
            ),
        )
    return respuestas


@router.post("/preview", response_model=SaludTotalPreviewOut)
async def preview_glosas(
    file: UploadFile = File(...),
    tipo_respuesta: str = Form("extemporanea"),
    fecha_recepcion: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Muestra en pantalla lo que va a salir, antes de descargarlo.

    Recibe la misma fecha de recepción que `procesar`: si la vista previa
    calculara sin ella, mostraría un código de respuesta y el archivo
    descargado traería otro.
    """
    if not (file.filename or "").lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="El archivo debe ser .txt")

    respuestas = _respuestas(await file.read(), tipo_respuesta, _fecha_recepcion(fecha_recepcion))

    total_glosado = sum(r.get("ValorGlosaTotalxServ", 0) for r in respuestas)
    total_aceptado = sum(r.get("ValorAceptadoIPS", 0) for r in respuestas)

    return {
        "total_registros": len(respuestas),
        "total_glosado": total_glosado,
        "total_aceptado": total_aceptado,
        "total_rechazado": total_glosado - total_aceptado,
        # Si alguna respuesta se armó sin fecha de recepción, la pantalla lo
        # tiene que decir: el plazo no se puede contar de memoria.
        **_sobre_el_plazo(respuestas, _fecha_recepcion(fecha_recepcion)),
        "glosas": respuestas[:MAX_FILAS_PREVIEW],
    }


@router.post("/analizar-ia")
async def analizar_con_ia(
    file: UploadFile = File(...),
    fecha_recepcion: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Analiza la notificación con el motor de IA y devuelve el dictamen.

    OT-045. El botón «Analizar con IA» de la pantalla prometía esto y no lo
    hacía: caía en las mismas plantillas que las otras dos opciones.

    Cada glosa pasa por `GlosaService.analizar`, el MISMO camino que usa el
    portal, así que hereda las cláusulas del contrato, las tarifas pactadas,
    la homologación CUPS → SOAT y las redes que revisan lo que el dictamen
    afirma. Las que la IA no logre responder caen a la plantilla: el archivo
    sale completo siempre, porque una glosa sin responder se da por aceptada.
    """
    if not (file.filename or "").lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="El archivo debe ser .txt")

    from app.services.salud_total_ia import analizar_notificacion
    from app.services.salud_total_service import leer_notificacion_dict

    contenido = await file.read()
    glosas, avisos = leer_notificacion_dict(contenido)
    if not glosas:
        raise HTTPException(
            status_code=400,
            detail=(avisos or ["No se encontraron glosas en el archivo."])[0],
        )

    fecha = _fecha_recepcion(fecha_recepcion)
    respuestas, resumen = await analizar_notificacion(glosas, fecha_recepcion=fecha)
    # Se guarda para «Descargar respuesta»: lo que baje es lo que se vio aquí.
    _guardar_analisis(
        _llave_del_analisis(current_user.email, contenido, fecha), respuestas, resumen
    )

    logger.info(
        f"[SALUD-TOTAL-IA] {current_user.email} analizó {resumen['total']} glosas: "
        f"{resumen['analizadas_con_ia']} con IA, {resumen['por_plantilla']} por plantilla"
    )
    return {
        **resumen,
        "avisos": avisos,
        "total_glosado": sum(r.get("ValorGlosaTotalxServ", 0) or 0 for r in respuestas),
        "total_aceptado": sum(r.get("ValorAceptadoIPS", 0) or 0 for r in respuestas),
        "se_guarda_minutos": MINUTOS_QUE_SE_GUARDA_EL_ANALISIS,
        "glosas": respuestas[:MAX_FILAS_PREVIEW],
    }


@router.post("/procesar", dependencies=[Depends(tope_por_minuto("30/minute"))])
async def procesar_glosas(
    file: UploadFile = File(None),
    tipo_respuesta: str = Form("extemporanea"),
    fecha_recepcion: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Genera el archivo de respuesta que se carga en el portal de la entidad."""
    if not file or not (file.filename or "").lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="Debe subir el archivo TXT de la notificación")

    contenido = await file.read()
    fecha = _fecha_recepcion(fecha_recepcion)
    de_la_vista_previa = False

    if tipo_respuesta == "ia":
        llave = _llave_del_analisis(current_user.email, contenido, fecha)
        guardado = _analisis_guardado(llave)
        if guardado:
            # Lo mismo que se vio en «Vista previa»: no se le vuelve a pagar a la IA.
            respuestas, resumen = guardado
            de_la_vista_previa = True
        else:
            # El archivo lo arma la IA glosa por glosa. Lo que no logre responder
            # cae a la plantilla dentro de `analizar_notificacion`.
            from app.services.salud_total_ia import analizar_notificacion
            from app.services.salud_total_service import leer_notificacion_dict

            glosas, _avisos = leer_notificacion_dict(contenido)
            if not glosas:
                raise HTTPException(
                    status_code=400, detail="No se encontraron glosas en el archivo."
                )
            respuestas, resumen = await analizar_notificacion(glosas, fecha_recepcion=fecha)
            _guardar_analisis(llave, respuestas, resumen)
        logger.info(
            f"[SALUD-TOTAL-IA] archivo generado por {current_user.email}: "
            f"{resumen['analizadas_con_ia']} de {resumen['total']} con IA"
            + (" (el análisis de la vista previa)" if de_la_vista_previa else "")
        )
    else:
        respuestas = _respuestas(contenido, tipo_respuesta, fecha)

    txt = generar_txt_respuesta(respuestas)
    nombre = generar_nombre_archivo(tipo_respuesta)

    return StreamingResponse(
        # ANSI (Windows-1252), como lo espera el portal de Salud Total. Con
        # UTF-8 los acentos salían rotos («clínica» → «clÃ­nica») en el portal.
        io.BytesIO(a_bytes_portal(txt)),
        media_type="text/plain; charset=windows-1252",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            # Para que la pantalla diga cuántas filas lleva y si reusó el análisis.
            "X-Filas": str(len(respuestas)),
            "X-Analisis-De-La-Vista-Previa": "si" if de_la_vista_previa else "no",
            "Access-Control-Expose-Headers": "X-Filas, X-Analisis-De-La-Vista-Previa",
        },
    )
