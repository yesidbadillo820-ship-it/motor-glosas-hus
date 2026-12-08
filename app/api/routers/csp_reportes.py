"""El buzón de la CSP en modo «solo avisar» (07-12-2026, Fase 3.2 de la auditoría).

La lógica está en `app/services/csp_reportes.py`; aquí solo se recibe y se responde.

- `POST /csp-reporte`: lo llama el navegador, sin sesión (así funciona la CSP). Tiene
  tope por minuto y por equipo, y un tamaño máximo. Solo cuenta mientras la CSP está
  encendida (`CSP_SOLO_AVISAR=1`): apagada, que es lo normal, contesta y no anota nada,
  así una puerta sin sesión no sirve para llenar nada.
- `GET /sistema/csp-reportes`: lo que se ha contado. Solo administración.
"""

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_admin
from app.core.cabeceras_seguridad import csp_solo_avisar_encendida
from app.core.rate_limit import limiter
from app.models.db import UsuarioRecord
from app.services import csp_reportes

router = APIRouter(tags=["seguridad"])


@router.post("/csp-reporte", status_code=204)
@limiter.limit("60/minute")
async def recibir_aviso_de_la_csp(request: Request) -> Response:
    """Un aviso del navegador: qué habría bloqueado la CSP. Se cuenta y ya."""
    if not csp_solo_avisar_encendida():
        return Response(status_code=204)
    cuerpo = await request.body()
    if len(cuerpo) > csp_reportes.TAMANO_MAXIMO:
        return Response(status_code=413)
    csp_reportes.anotar(cuerpo)
    return Response(status_code=204)


@router.get("/sistema/csp-reportes")
def ver_avisos_de_la_csp(
    current_user: UsuarioRecord = Depends(get_admin),
) -> dict:
    """Lo que se ha contado desde que arrancó el motor, del aviso que más sale al que
    menos."""
    return csp_reportes.resumen()
