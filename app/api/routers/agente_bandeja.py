"""Rutas del agente piloto de bandeja.

El piloto toma una glosa abierta, revisa sus soportes y deja el escrito listo
para revisión humana en la bandeja de aprobación. No envía ni radica nada.

Las dos rutas corren siempre por detrás (`RUTAS_SIEMPRE_POR_DETRAS` en
`app/core/por_detras.py`) y gastan un cupo de IA al recibir la petición, como
las demás rutas que llaman a la IA (`consumir_cupo_ia`): el cupo se cuenta aunque
el trabajo termine sin llamarla (la glosa ya estaba preparada, el índice de
soportes no está listo). Es lo de siempre en el motor; la auditoría del piloto lo
anotó como observación (A11, 17-12-2026) y no se cambió.

La ruta mira que la glosa exista y sea de quien la pide para contestar 404 o 403
de una vez; el servicio lo vuelve a mirar por su cuenta (A6).

Fase 7 (18-12-2026, sección 18 del prompt maestro):
- Las rutas que crean un trabajo reciben la cabecera `Idempotency-Key`: el mismo pedido,
  repetido con la misma clave, devuelve el mismo trabajo y no crea otro. Lo usa la pantalla
  cuando no alcanzó a recibir la respuesta y vuelve a pedir.
- `POST /agente/glosas/{glosa_id}/analizar`, el nombre que pide el prompt maestro (sección
  17): hace lo mismo que `POST /agente/bandeja/preparar/{glosa_id}`, por detrás, con los
  mismos permisos. Las dos rutas de siempre siguen igual.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.database import get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import agente_bandeja as svc
from app.services import bandeja_glosas
from app.services.por_detras import PATRON_DE_LA_CLAVE
from app.services.rate_limit_ia import consumir_cupo_ia

router = APIRouter(prefix="/agente/bandeja", tags=["agente-bandeja"])
#: Fase 7: la ruta con el nombre del prompt maestro. Se incluye junto con `router`.
router_glosas = APIRouter(prefix="/agente/glosas", tags=["agente-bandeja"])

#: La clave de idempotencia de la pantalla: letras, números, guiones, de 8 a 100 (un UUID
#: sirve). La misma regla la usa la capa que corre estas rutas por detrás.
_CLAVE = Header(default=None, alias="Idempotency-Key", pattern=PATRON_DE_LA_CLAVE)


@router.post("/siguiente", summary="Preparar la siguiente glosa de la bandeja")
async def preparar_siguiente(
    alcance: str = Query("mias", pattern="^(mias|todas)$"),
    clave: Optional[str] = _CLAVE,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    return await svc.preparar_siguiente(db, current_user, alcance=alcance, clave=clave)


@router.post("/preparar/{glosa_id:int}", summary="Preparar una glosa para revisión humana")
@router_glosas.post("/{glosa_id:int}/analizar", summary="Analizar una glosa con el agente")
async def preparar_glosa(
    glosa_id: int,
    clave: Optional[str] = _CLAVE,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    _cupo_ia: None = Depends(consumir_cupo_ia),
):
    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if glosa is None or (glosa.estado or "") == "DUPLICADA_OCULTA":
        raise HTTPException(404, "Esa glosa no existe.")
    if not bandeja_glosas.es_de_quien(db, current_user, glosa_id):
        raise HTTPException(
            403, "Esa glosa es de otra persona: la prepara su gestor o coordinación."
        )
    return await svc.preparar_glosa(db, glosa_id, current_user, clave=clave)
