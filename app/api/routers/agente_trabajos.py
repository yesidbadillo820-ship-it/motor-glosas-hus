"""Rutas para ver un trabajo del agente de IA después de que corrió (17-12-2026, Fase 1
del agente; sección 16 del prompt maestro).

- `GET /agente/trabajos/{trabajo_id}`: estado, resultado resumido, pasos y faltantes.
- `GET /agente/trabajos/{trabajo_id}/evidencias`: la evidencia, sin datos de pacientes.
- `POST /agente/trabajos/{trabajo_id}/responder-faltantes` (Fase 3): el auditor contesta
  el cuestionario de un trabajo que espera datos, y la glosa se vuelve a preparar. Corre
  siempre por detrás (`RUTAS_SIEMPRE_POR_DETRAS`) y gasta un cupo de IA, como «preparar».

La aprobación humana y la radicación (Fase 4, `app/services/agente/aprobacion.py` y
`app/services/agente/radicacion.py`):

- `GET …/{trabajo_id}/aprobacion`: el borrador completo, su huella, el verificador de ahora,
  lo que falta y qué se puede hacer.
- `POST …/{trabajo_id}/aprobar`: aprueba lo que se vio (su huella) y entrega el token de un
  solo uso, que vence en pocos minutos.
- `POST …/{trabajo_id}/liberar`: con ese token, el clic de siempre de la bandeja de
  borradores: la glosa queda RESPONDIDA a nombre de quien aprobó.
- `POST …/{trabajo_id}/rechazar`: con el motivo; la glosa vuelve a revisión manual.
- `POST …/{trabajo_id}/preparar-radicacion`: la lista de chequeo y el PDF radicable. No radica.
- `POST …/{trabajo_id}/radicar`: con el token y el GI, solo en modo completo y donde hay robot
  que escribe la respuesta; si no, `no_disponible` con el paso a mano.
- `POST …/{trabajo_id}/seguimiento`: cómo va la radicación; cuando la entidad la tiene, el
  trabajo queda RADICADO.

La pantalla del agente (Fase 5, `static/v2/v2-agente.js`):

- `GET /agente/trabajos`: los trabajos más nuevos primero, de un grupo (por aprobar,
  esperando datos, aprobados, corriendo, cerrados), sin el paciente.
- `GET …/{trabajo_id}/diferencias`: lo que cambió entre el borrador del agente y el escrito
  de ahora.
- `GET /agente/trabajos/metricas`: las métricas sin datos de pacientes (coordinación).

Ninguna llama a la IA ni corre por detrás. Todas las ve quien puede ver la glosa (su gestor y
coordinación); la regla está en los servicios, la ruta solo recibe, valida y responde.
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior, get_coordinador_o_admin
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.agente import aprobacion, consulta, faltantes, metricas, radicacion
from app.services.rate_limit_ia import consumir_cupo_ia

router = APIRouter(prefix="/agente/trabajos", tags=["agente-trabajos"])


def _o_error(funcion, *args, **kwargs):
    try:
        return funcion(*args, **kwargs)
    except consulta.TrabajoNoEncontrado:
        raise HTTPException(404, "Ese trabajo del agente no existe.") from None
    except consulta.SinPermiso:
        raise HTTPException(
            403, "Ese trabajo es de una glosa de otra persona: lo ve su gestor o coordinación."
        ) from None
    except aprobacion.TokenInvalido as exc:
        raise HTTPException(403, exc.mensaje) from None
    except aprobacion.NoSePuede as exc:
        detalle = {"mensaje": exc.mensaje, "codigo": exc.codigo}
        if exc.detalle:
            detalle["detalle"] = exc.detalle
        raise HTTPException(409, detalle) from None


@router.get("", summary="Los trabajos del agente, los más nuevos primero")
def listar(
    grupo: Optional[str] = Query(
        None, description="por_aprobar, esperando_datos, aprobados, corriendo o cerrados"
    ),
    limite: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    if grupo and grupo not in consulta.GRUPOS:
        raise HTTPException(422, "Ese grupo de trabajos no existe.")
    return consulta.listar(db, current_user, grupo=grupo, limite=limite)


@router.get("/metricas", summary="Las métricas del agente, sin datos de pacientes")
def ver_metricas(
    dias: int = Query(30, ge=1, le=366),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    return metricas.resumen(db, dias=dias)


@router.get("/{trabajo_id:int}", summary="Ver un trabajo del agente")
def ver_trabajo(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(consulta.ver_trabajo, db, current_user, trabajo_id)


@router.get("/{trabajo_id:int}/evidencias", summary="La evidencia de un trabajo del agente")
def evidencias(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(consulta.evidencias_del_trabajo, db, current_user, trabajo_id)


@router.get(
    "/{trabajo_id:int}/diferencias",
    summary="Lo que cambió entre el borrador del agente y el escrito de ahora",
)
def diferencias(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(consulta.diferencias, db, current_user, trabajo_id)


class Respuesta(BaseModel):
    n: int = Field(..., ge=1, le=200, description="El número de la pregunta del cuestionario")
    conseguido: bool = False
    respuesta: str = Field("", max_length=500)


class RespuestasFaltantes(BaseModel):
    respuestas: list[Respuesta] = Field(default_factory=list, max_length=50)
    volver_a_preparar: bool = True


@router.post(
    "/{trabajo_id:int}/responder-faltantes",
    summary="Contestar lo que le faltaba a un trabajo del agente y seguir",
)
async def responder_faltantes(
    trabajo_id: int,
    datos: RespuestasFaltantes,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    try:
        return await faltantes.responder(
            db,
            current_user,
            trabajo_id,
            [r.model_dump() for r in datos.respuestas],
            volver_a_preparar=datos.volver_a_preparar,
        )
    except consulta.TrabajoNoEncontrado:
        raise HTTPException(404, "Ese trabajo del agente no existe.") from None
    except consulta.SinPermiso:
        raise HTTPException(
            403, "Ese trabajo es de una glosa de otra persona: lo ve su gestor o coordinación."
        ) from None
    except faltantes.NoEsperaDatos:
        raise HTTPException(409, "Ese trabajo no está esperando datos.") from None


# ─── Fase 4: la aprobación humana y la radicación ────────────────────────────────


class Aprobar(BaseModel):
    accion: Literal["liberar_borrador", "radicar"]
    huella: str = Field(..., min_length=64, max_length=64, description="La del escrito que vio")
    igual: bool = Field(False, description="«Aprobar igual» (G-79), con bloqueos a la vista")


class ConToken(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)


class Rechazar(BaseModel):
    motivo: str = Field(..., min_length=3, max_length=400)


class Radicar(ConToken):
    gi: str = Field(..., min_length=5, max_length=40, description="El GI del día")


@router.get("/{trabajo_id:int}/aprobacion", summary="Lo que se aprueba de un trabajo del agente")
def para_aprobar(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(aprobacion.para_aprobar, db, current_user, trabajo_id)


@router.post("/{trabajo_id:int}/aprobar", summary="Aprobar un trabajo del agente (token de un uso)")
def aprobar(
    trabajo_id: int,
    datos: Aprobar,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(
        aprobacion.aprobar,
        db,
        current_user,
        trabajo_id,
        accion=datos.accion,
        huella_vista=datos.huella,
        igual=datos.igual,
    )


@router.post("/{trabajo_id:int}/liberar", summary="Liberar el borrador aprobado")
def liberar(
    trabajo_id: int,
    datos: ConToken,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(aprobacion.liberar, db, current_user, trabajo_id, datos.token)


@router.post("/{trabajo_id:int}/rechazar", summary="Rechazar el borrador del agente")
def rechazar(
    trabajo_id: int,
    datos: Rechazar,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(aprobacion.rechazar, db, current_user, trabajo_id, datos.motivo)


@router.post(
    "/{trabajo_id:int}/preparar-radicacion",
    summary="Lista de chequeo y PDF radicable, sin radicar",
)
def preparar_radicacion(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(radicacion.preparar, db, current_user, trabajo_id)


@router.post("/{trabajo_id:int}/radicar", summary="Radicar con una aprobación (modo completo)")
def radicar(
    trabajo_id: int,
    datos: Radicar,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(radicacion.radicar, db, current_user, trabajo_id, datos.token, datos.gi)


@router.post("/{trabajo_id:int}/seguimiento", summary="Cómo va la radicación del trabajo")
def seguimiento(
    trabajo_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    return _o_error(radicacion.seguimiento, db, current_user, trabajo_id)
