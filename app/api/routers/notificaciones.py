"""Router de notificaciones personales (Ronda 25).

GET /notificaciones/mias
  Consolida todo lo que le importa al usuario logueado:
  - glosas críticas / vencidas
  - glosas listas para enviar (texto fijo)
  - menciones sin resolver
  - plantillas Gold nuevas de sus EPS

GET /notificaciones/badge
  Solo el número total. Cuenta lo mismo que /mias, así que no es liviana: desde el
  18-12-2026 el número de cada persona se guarda un minuto (`_CAMPANITA`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual
from app.core.memoria_corta import Guardado, llave_de_la_base
from app.database import get_db
from app.models.db import UsuarioRecord
from app.services.notificaciones_usuario import notificaciones_de

router = APIRouter(prefix="/notificaciones", tags=["notificaciones"])


@router.get("/mias")
def mis_notificaciones(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    return notificaciones_de(db, current_user)


@router.get("/contadores")
def contadores_notificaciones(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """R158 P1: contadores granulares de notificaciones del usuario.

    Diferente a /badge (solo total): aquí desglose por tipo, útil
    para mostrar pestañas con badges en la UI:
      "Críticas (3) | Vencidas (12) | Plantillas (1)"
    """
    r = notificaciones_de(db, current_user)
    grupos = r.get("grupos", []) if isinstance(r, dict) else []
    desglose = {}
    for g in grupos:
        if isinstance(g, dict):
            tipo = g.get("tipo") or g.get("nombre") or "(sin_tipo)"
            count = g.get("count") or g.get("total") or len(g.get("items", []))
            desglose[tipo] = count
    return {
        "total": r.get("total", 0) if isinstance(r, dict) else 0,
        "por_tipo": desglose,
        "generado_en": (r.get("generado_en") if isinstance(r, dict) else None),
    }


#: 18-12-2026: el número de la campanita de cada persona, guardado un minuto. Aunque
#: solo muestra un número, `notificaciones_de` cuenta todo (vencidas, por vencer, listas,
#: menciones, plantillas), y cada pantalla abierta lo pide cada 60 s, haya contestado la
#: anterior o no. El 18-12-2026, a las 9:21 y a las 10:38, cinco o seis de estas tenían
#: tomadas las conexiones a la base, de 67 a 162 s cada una (registro del PC). Ahora se
#: cuenta como mucho una vez por minuto por persona, y si otra pantalla de la misma
#: persona pregunta mientras se cuenta, se lleva el número anterior sin esperar.
CAMPANITA_SEGUNDOS = 60.0
_CAMPANITA = Guardado("la campanita", CAMPANITA_SEGUNDOS)


@router.get("/badge")
def badge(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    llave = (
        llave_de_la_base(db),
        current_user.id,
        (current_user.email or "").strip().lower(),
        (current_user.rol or "").strip().upper(),
    )

    def contar() -> dict:
        r = notificaciones_de(db, current_user)
        return {"total": r.get("total", 0), "generado_en": r.get("generado_en")}

    return _CAMPANITA.obtener(llave, contar, servir_viejo=True, soltar=db.rollback)
