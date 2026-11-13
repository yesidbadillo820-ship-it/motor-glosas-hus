"""API de la PRE-AUDITORÍA CONCURRENTE (V3, Pilar 2).

Una sola ruta que importa:

    POST /pre-auditoria/evaluar

El HIS del hospital manda la factura que está a punto de timbrar y recibe el
dictamen. Sincrónica, con techo de 10 segundos.

Dos puertas, como en el resto del sistema:

  · **EL HIS** (una máquina) entra con el token de agente por el header
    `X-Agente-Token`. No tiene sesión, no tiene rol y no puede hacer nada
    más que pedir evaluaciones.
  · **EL AUDITOR** (una persona) entra con su sesión normal, para probar una
    factura a mano o revisar el histórico.

Acá no hay lógica de negocio: se recibe, se valida y se responde. El motor
vive en `app/services/preauditoria_concurrente.py`.
"""

from __future__ import annotations

import json
import secrets
from typing import Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session, load_only

from app.api.deps import get_usuario_actual as sesion_que_lee
from app.api.deps import oauth2_scheme
from app.core.config import get_settings
from app.core.tz import a_utc
from app.database import get_db
from app.models.db import ROL_SUPER_ADMIN, PreAuditoriaEventoRecord, UsuarioRecord
from app.services import preauditoria_concurrente as motor
from app.services.preauditoria_contrato import PayloadFactura, RespuestaPreAuditoria
from app.services.preauditoria_rips import RipsFactura, es_rips, traducir

router = APIRouter(prefix="/pre-auditoria", tags=["pre-auditoria-concurrente"])


def quien_pregunta(
    x_agente_token: str = Header(default=""),
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> str:
    """Devuelve el actor: «his» para la máquina, el correo para la persona.

    El token de agente se compara con `compare_digest` —comparar cadenas con
    `==` deja medir el tiempo y adivinar el token carácter por carácter—. Si
    no está configurado, la puerta de la máquina simplemente no existe: un
    despliegue sin configurar no expone la pre-auditoría a internet.
    """
    esperado = get_settings().agente_lotes_token
    if x_agente_token:
        if not esperado:
            raise HTTPException(503, "Puerta del HIS deshabilitada (falta AGENTE_LOTES_TOKEN).")
        if not secrets.compare_digest(x_agente_token, esperado):
            raise HTTPException(401, "Token de agente inválido.")
        return "his"

    # Se buscan al llamar, no al cargar el módulo (así estaba, y así lo usan las
    # pruebas que cambian la sesión).
    from app.api.deps import get_auditor_o_superior, get_usuario_actual

    # Una evaluación queda escrita en el libro: quien solo consulta no anota
    # (11-11-2026; antes cualquier sesión podía, también la de solo consulta).
    usuario: UsuarioRecord = get_auditor_o_superior(get_usuario_actual(token=token, db=db))
    return usuario.email


def _errores_sin_volcado(e: ValidationError) -> list[dict]:
    """Los tres primeros errores, SIN lo que se mandó.

    Pydantic mete en cada error el valor que falló (`input`). Con un RIPS que
    pasa del tope ese valor es la lista completa de servicios: la respuesta de
    error pesaba 13 MB (medido el 11-11-2026 con un RIPS de 15 MB).
    """
    return e.errors(include_input=False, include_url=False)[:3]


def _leer_cuerpo(cuerpo: dict) -> tuple[PayloadFactura, list[str]]:
    """Entiende las dos formas que puede llegar, y dice cuál es cuál.

    · **RIPS** (Res. 2275/2023) — lo que manda el HIS del hospital. Se
      reconoce por el arreglo `usuarios` y se traduce.
    · **Forma interna** — la que usan las pruebas y cualquier otro llamador.

    Un cuerpo que no es ninguna de las dos se rechaza con 422 diciendo qué
    faltó: un 500 acá dejaría al facturador sin saber si timbrar o no.
    """
    if es_rips(cuerpo):
        try:
            rips = RipsFactura.model_validate(cuerpo)
        except ValidationError as e:
            raise HTTPException(422, f"El RIPS no se pudo leer: {_errores_sin_volcado(e)}") from e
        try:
            return traducir(rips)
        except ValidationError as e:
            # `traducir` arma un PayloadFactura, que tiene su propio tope de
            # ítems. Sin este atajo el ValidationError salía crudo como HTTP
            # 500 —justo lo que el docstring de abajo promete que no pasa— y
            # el facturador quedaba sin dictamen y sin saber si timbrar.
            raise HTTPException(
                422,
                "El RIPS es demasiado grande para pre-auditar en una sola llamada "
                f"({len(e.errors())} problema(s) de tamaño). Divídalo por usuario, o "
                "suba el tope de `items` en preauditoria_contrato.py si esta factura "
                "es legítima.",
            ) from e

    try:
        payload = PayloadFactura.model_validate(cuerpo)
    except ValidationError as e:
        raise HTTPException(422, f"La factura no se pudo leer: {_errores_sin_volcado(e)}") from e
    if not payload.items and not payload.factura:
        raise HTTPException(
            422,
            "No hay nada que evaluar: el cuerpo no trae `usuarios` (RIPS) ni "
            "`items`/`factura`. Revise que el HIS esté enviando el RIPS completo.",
        )
    return payload, []


@router.post("/evaluar", response_model=RespuestaPreAuditoria)
async def evaluar_factura(
    cuerpo: dict = Body(...),
    db: Session = Depends(get_db),
    actor: str = Depends(quien_pregunta),
) -> RespuestaPreAuditoria:
    """Dictamina una factura ANTES de que el HIS la timbre.

    Recibe el **RIPS** de la Resolución 2275/2023 tal como lo produce el HIS
    (ver `app/services/preauditoria_rips.py`), o la forma interna del motor.

    Responde siempre: aunque la IA esté caída, aunque el RIPS no traiga EPS ni
    notas clínicas, aunque la base tenga un mal momento, el facturador recibe
    el dictamen de las reglas duras. Lo único que devuelve error es un cuerpo
    que no se puede leer (422).
    """
    payload, omisiones = _leer_cuerpo(cuerpo)
    return await motor.evaluar(db, payload, actor=actor, omisiones=omisiones)


# ── Consulta del libro (solo personas) ──────────────────────────────────
class EventoDTO(BaseModel):
    id: int
    creado_en: Optional[str] = None
    factura: str = ""
    eps: str = ""
    estado: str = ""
    recomendacion_accion: str = ""
    valor_en_riesgo: float = 0.0
    valor_factura: float = 0.0
    total_alertas: int = 0
    cruce_clinico_estado: str = ""
    #: El modelo de IA, solo para administración (regla del 06-10). A los demás
    #: les llega vacío, y `con_ia` les dice si hubo cruce con IA.
    modelo_utilizado: str = ""
    con_ia: bool = False
    duracion_ms: int = 0
    #: «his» (el sistema del hospital) o «persona». El correo de quien revisó a
    #: mano no viaja a la pantalla.
    actor: str = ""
    #: La revisó una persona en Validadores: no cuenta en las cifras de arriba.
    a_mano: bool = False


class DetalleEventoDTO(EventoDTO):
    alertas: list[dict] = []


def _dto(e: PreAuditoriaEventoRecord, ve_el_modelo: bool = False) -> EventoDTO:
    a_mano = motor.es_a_mano(e.actor)
    return EventoDTO(
        id=e.id,
        # 13-11-2026 (PN-37): con su zona. Sin ella la pantalla la corría 5 horas:
        # una evaluación de las 10:26 a. m. salía «03:26 p. m.».
        creado_en=a_utc(e.creado_en).isoformat() if e.creado_en else None,
        factura=e.factura or "",
        eps=e.eps or "",
        estado=e.estado or "",
        recomendacion_accion=e.recomendacion_accion or "",
        valor_en_riesgo=float(e.valor_en_riesgo or 0.0),
        valor_factura=float(e.valor_factura or 0.0),
        total_alertas=int(e.total_alertas or 0),
        cruce_clinico_estado=e.cruce_clinico_estado or "",
        modelo_utilizado=(e.modelo_utilizado or "") if ve_el_modelo else "",
        con_ia=bool(e.modelo_utilizado),
        duracion_ms=int(e.duracion_ms or 0),
        actor="persona" if a_mano else (e.actor or ""),
        a_mano=a_mano,
    )


# 13-11-2026 (PN-37). Las tres rutas de abajo SOLO LEEN, y las puede leer
# cualquier sesión. Pedían gestor o más, pero el menú le muestra la pantalla a
# «consulta» (y no al gestor): a consulta le salía «el servidor respondió con
# error 403 sin explicación», dos veces. Anotar una evaluación sigue pidiendo
# gestor o más (`quien_pregunta`).
@router.get("/resumen", summary="Cifras del tablero de pre-auditoría")
def resumen(
    db: Session = Depends(get_db),
    _: UsuarioRecord = Depends(sesion_que_lee),
) -> dict:
    """Cuánto se evaluó, cómo salió y cuánta plata se salvó de verdad.

    «Dinero salvado» son las facturas que fueron BLOQUEADAS y después
    volvieron a pasar: se corrigieron antes de timbrar. Una bloqueada que
    nunca volvió NO se cuenta — no sabemos qué hicieron con ella, y va aparte
    en `riesgo_sin_resolver`.
    """
    return motor.resumen(db)


@router.get("/eventos", response_model=list[EventoDTO])
def listar_eventos(
    factura: str = Query(default="", max_length=50),
    estado: str = Query(default="", max_length=20),
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    quien: UsuarioRecord = Depends(sesion_que_lee),
) -> list[EventoDTO]:
    """Lo que se ha pre-auditado, de lo más nuevo a lo más viejo."""
    # Solo las columnas que la tabla pinta. Sin esto, SQLAlchemy trae la
    # entidad entera —incluido `payload_base`, que guarda el RIPS tal como
    # llegó: 531 KB en la factura HUS559077— y con `limite=500` son ~265 MB
    # en memoria para dibujar una tabla que no muestra ni un byte de ese
    # campo. Dos auditores refrescando a la vez y se muere el proceso, y con
    # él todo el motor. El payload completo se sigue leyendo en
    # /eventos/{id}, que es donde hace falta y es UNA fila.
    consulta = db.query(PreAuditoriaEventoRecord).options(
        load_only(
            PreAuditoriaEventoRecord.id,
            PreAuditoriaEventoRecord.creado_en,
            PreAuditoriaEventoRecord.factura,
            PreAuditoriaEventoRecord.eps,
            PreAuditoriaEventoRecord.estado,
            PreAuditoriaEventoRecord.recomendacion_accion,
            PreAuditoriaEventoRecord.valor_en_riesgo,
            PreAuditoriaEventoRecord.valor_factura,
            PreAuditoriaEventoRecord.total_alertas,
            PreAuditoriaEventoRecord.cruce_clinico_estado,
            PreAuditoriaEventoRecord.modelo_utilizado,
            PreAuditoriaEventoRecord.duracion_ms,
            PreAuditoriaEventoRecord.actor,
        )
    )
    if factura.strip():
        # Por un pedazo del número y sin importar mayúsculas: con «559077» o con
        # «hus559077» no encontraba la HUS559077 (había que escribirla exacta).
        # El «%» y el «_» que escriba la persona se buscan como letras.
        busca = factura.strip().upper()
        for especial in ("\\", "%", "_"):
            busca = busca.replace(especial, "\\" + especial)
        consulta = consulta.filter(
            func.upper(PreAuditoriaEventoRecord.factura).like(f"%{busca}%", escape="\\")
        )
    if estado:
        consulta = consulta.filter(PreAuditoriaEventoRecord.estado == estado.strip().upper())
    filas = consulta.order_by(PreAuditoriaEventoRecord.id.desc()).limit(limite).all()
    ve_el_modelo = getattr(quien, "rol", None) == ROL_SUPER_ADMIN
    return [_dto(f, ve_el_modelo) for f in filas]


@router.get("/eventos/{evento_id}", response_model=DetalleEventoDTO)
def ver_evento(
    evento_id: int,
    db: Session = Depends(get_db),
    quien: UsuarioRecord = Depends(sesion_que_lee),
) -> DetalleEventoDTO:
    """Un evento con sus alertas, tal como se respondieron ese día."""
    fila = db.get(PreAuditoriaEventoRecord, evento_id)
    if fila is None:
        raise HTTPException(404, "Ese evento de pre-auditoría no existe.")
    try:
        alertas = json.loads(fila.alertas or "[]")
    except Exception:
        alertas = []
    ve_el_modelo = getattr(quien, "rol", None) == ROL_SUPER_ADMIN
    return DetalleEventoDTO(**_dto(fila, ve_el_modelo).model_dump(), alertas=alertas)
