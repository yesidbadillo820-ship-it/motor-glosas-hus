"""Capa de Vida — endpoints que le dan calidez y proactividad al motor.

Todo es ADITIVO y de solo-lectura: agrega personalidad (saludo, ánimo,
celebración de logros) sobre los datos que ya existen (GlosaRecord), sin
tocar la generación de dictámenes ni ningún endpoint previo.

  GET /vida/saludo        → saludo por hora + resumen del día + frase cálida
  GET /vida/celebraciones → victorias recientes del gestor para festejar
"""

# NOTA (07-12-2026, Fase 3.4 de la auditoría): este módulo ya NO usa
# `from __future__ import annotations`. Con las anotaciones como texto, FastAPI 0.115
# no las resuelve a través del tope por minuto (@limiter.limit) y el motor no
# arranca («ForwardRef('UploadFile')»). Es lo mismo que ya dice credenciales.py.

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Request
from app.core.rate_limit import limiter
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual, get_auditor_o_superior
from app.api.routers.mi_desempeno import _calcular_racha, _glosas_del_gestor
from app.core.tz import ahora_bogota, ahora_utc
from app.database import get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import confianza_dictamen, copy_calido

router = APIRouter(prefix="/vida", tags=["vida"])

_ESTADOS_GANADA = {"LEVANTADA", "ACEPTADA"}


def _aware(dt):
    """Normaliza a UTC-aware — SQLite devuelve datetimes naive y compararlos
    con un aware revienta (mismo cuidado que en el resto del motor)."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _nombre_corto(usuario: UsuarioRecord) -> str:
    """Primer nombre para el saludo (o el prefijo del email)."""
    if usuario.nombre and usuario.nombre.strip():
        return usuario.nombre.strip().split()[0].title()
    return (usuario.email or "").split("@")[0].title() or "auditor"


@router.get("/saludo")
def saludo(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Saludo personalizado + resumen humano del día del gestor."""
    ahora_b = ahora_bogota()
    inicio_hoy = ahora_utc().replace(hour=0, minute=0, second=0, microsecond=0)

    # Glosas del gestor (últimos 30 días para racha; hoy para el conteo).
    glosas_30 = _glosas_del_gestor(db, current_user, ahora_utc() - timedelta(days=30)).all()
    nuevas_hoy = sum(
        1 for g in glosas_30 if _aware(g.creado_en) and _aware(g.creado_en) >= inicio_hoy
    )

    # Próximas a vencer — Y LAS YA VENCIDAS. El filtro de antes era
    # `0 <= dias <= 3`: una glosa con el plazo cumplido quedaba fuera y el
    # saludo anunciaba "sin pendientes" con plata sangrando (el semáforo NEGRO
    # que no disparaba nada).
    # 30-10-2026: la regla de la bandeja, de Inicio y de Vencimientos, una sola
    # (Yesid: «deben salir de una sola regla»). El saludo decía «13 por vencer»
    # con la bandeja en 8: contaba con el plazo guardado (congelado), a 3 días
    # y solo lo creado en los últimos 30 días.
    # 04-11-2026: el plazo vivo ya baja de 0 y la bandeja cuenta aparte las
    # vencidas (PN-23). El saludo dice las dos cosas, y «sin pendientes» solo
    # cuando no hay ni vencidas ni por vencer: lo vencido no se esconde.
    from app.services.bandeja_glosas import resumen as resumen_de_la_bandeja

    plazos = resumen_de_la_bandeja(db, current_user, alcance="mias")["por_vencer"]
    por_vencer, vencidas = plazos["glosas"], plazos["vencidas"]
    sin_pendientes = por_vencer == 0 and vencidas == 0

    # Recuperado en los últimos 7 días (glosas ganadas).
    hace_7 = ahora_utc() - timedelta(days=7)
    recuperado_semana = sum(
        float(g.valor_recuperado or 0)
        for g in glosas_30
        if _aware(g.fecha_decision_eps)
        and _aware(g.fecha_decision_eps) >= hace_7
        and (g.estado or "").upper() in _ESTADOS_GANADA
    )

    racha = _calcular_racha(glosas_30)

    return {
        "saludo": copy_calido.saludo_por_hora(ahora_b.hour),
        "nombre": _nombre_corto(current_user),
        "frase": copy_calido.frase_animo(ahora_b.timetuple().tm_yday),
        "nuevas_hoy": nuevas_hoy,
        "por_vencer": por_vencer,
        "vencidas": vencidas,
        "recuperado_semana": round(recuperado_semana),
        "racha_dias": racha,
        "sin_pendientes": sin_pendientes,
        "mensaje_pendientes": (copy_calido.mensaje_sin_pendientes() if sin_pendientes else None),
    }


@router.get("/celebraciones")
def celebraciones(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Lista de logros recientes del gestor listos para festejar en la UI."""
    glosas = _glosas_del_gestor(db, current_user, ahora_utc() - timedelta(days=30)).all()
    eventos: list[dict] = []

    # Victorias de las últimas 48h (glosas ganadas con decisión reciente).
    hace_48 = ahora_utc() - timedelta(hours=48)
    ganadas = [
        g
        for g in glosas
        if _aware(g.fecha_decision_eps)
        and _aware(g.fecha_decision_eps) >= hace_48
        and (g.estado or "").upper() in _ESTADOS_GANADA
    ]
    ganadas.sort(key=lambda g: float(g.valor_recuperado or 0), reverse=True)
    for g in ganadas[:5]:
        eventos.append(
            {
                "tipo": "levantada",
                "mensaje": copy_calido.celebrar_levantada(g.eps, float(g.valor_recuperado or 0)),
                "valor": round(float(g.valor_recuperado or 0)),
                "factura": g.factura,
            }
        )

    # Racha destacable.
    racha = _calcular_racha(glosas)
    msg_racha = copy_calido.celebrar_racha(racha)
    if msg_racha:
        eventos.append({"tipo": "racha", "mensaje": msg_racha, "dias": racha})

    # Hito de monto recuperado acumulado (ventana 30 días).
    total_rec = sum(
        float(g.valor_recuperado or 0)
        for g in glosas
        if (g.estado or "").upper() in _ESTADOS_GANADA
    )
    msg_hito = copy_calido.celebrar_hito_recuperado(total_rec)
    if msg_hito:
        eventos.append({"tipo": "hito", "mensaje": msg_hito, "total": round(total_rec)})

    return {"eventos": eventos, "total": len(eventos)}


@router.get("/confianza/{glosa_id}")
def confianza(
    glosa_id: int,
    bloqueado: bool = False,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Confianza visible de un dictamen ya generado: en qué se apoyó.

    Solo-lectura: no cambia el dictamen. Explica por qué confiar (contrato
    real, soportes, norma) para que el gestor no vea una caja negra.

    `bloqueado` lo manda la pantalla cuando el análisis marcó el dictamen «NO
    LISTO PARA RADICAR» (28-09-2026): lo que bloquea por las citas no queda
    escrito en el dictamen guardado.
    """
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        raise HTTPException(404, "Glosa no encontrada")
    if not (g.dictamen or "").strip():
        return {
            "nivel": "baja",
            "resumen": "Sin dictamen generado aún.",
            "fuentes": [],
            "senales": {},
        }

    # Número de contrato real de la EPS (para verificar si el dictamen lo cita).
    numero_contrato = ""
    try:
        from app.services.glosa_ia_prompts import get_contrato

        numero_contrato = str((get_contrato(g.eps or "") or {}).get("numero") or "")
    except Exception:
        numero_contrato = ""

    return confianza_dictamen.analizar_confianza(
        g.dictamen, numero_contrato=numero_contrato, score=g.score, bloqueado=bloqueado
    )


_TIPOS_IMG_OK = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/heic", "image/heif"}
_MAX_IMG_BYTES = 7 * 1024 * 1024  # límite de Gemini por imagen

_PROMPT_OCR = (
    "Sos un asistente de auditoría de glosas de un hospital. La imagen es una "
    "GLOSA (objeción de una EPS a una factura). Transcribí TEXTUALMENTE su "
    "contenido: código de glosa, descripción/servicio, valores y justificación. "
    "Devolvé SOLO el texto transcrito, sin comentarios ni interpretaciones. Si "
    "algo es ilegible, escribí [ilegible]."
)


@router.post("/ocr-imagen")
# 07-12-2026 (Fase 3.4 de la auditoría de Yesid): tope por minuto, por persona. Esta ruta llama
# a la IA, y una pestaña en bucle gastaba la cuota hasta agotar el cupo del día.
@limiter.limit("20/minute")
async def ocr_imagen(
    request: Request,
    archivo: UploadFile = File(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Foto → texto: transcribe la glosa de una imagen (Gemini visión).

    Aditivo: alimenta el textarea de la glosa; no genera dictamen ni toca
    nada del pipeline. Requiere GEMINI_API_KEY (si no, 503 claro).
    """
    mime = (archivo.content_type or "").lower()
    if mime not in _TIPOS_IMG_OK:
        raise HTTPException(
            400,
            f"Ese archivo no es una foto que el motor pueda leer ({mime or 'tipo desconocido'}). "
            "Suba la imagen en PNG, JPG, WEBP o HEIC.",
        )
    if archivo.size is not None and archivo.size > _MAX_IMG_BYTES:
        raise HTTPException(
            400, "La imagen pesa más de 7 MB. Tómela con menos resolución o recórtela."
        )
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "La imagen está vacía.")
    if len(contenido) > _MAX_IMG_BYTES:
        raise HTTPException(
            400, "La imagen pesa más de 7 MB. Tómela con menos resolución o recórtela."
        )

    from app.core.config import get_settings

    cfg = get_settings()
    if not (cfg.gemini_api_key or "").strip():
        raise HTTPException(
            503,
            "El motor no puede leer fotos: le falta la clave de la IA que las transcribe "
            "(GEMINI_API_KEY). Avise a administración o pegue el texto de la glosa.",
        )

    from app.services.gemini_service import GeminiService

    gem = GeminiService(api_key=cfg.gemini_api_key, default_model=cfg.gemini_model, timeout=120.0)
    try:
        texto, _modelo = await gem.completar(
            system=_PROMPT_OCR,
            user="Transcribí el texto de la glosa de la imagen adjunta.",
            imagenes_raw=[(archivo.filename or "glosa.png", contenido)],
            max_tokens=2000,
        )
    except Exception as e:
        raise HTTPException(502, f"No se pudo leer la imagen: {str(e)[:200]}")

    return {"texto": (texto or "").strip()}
