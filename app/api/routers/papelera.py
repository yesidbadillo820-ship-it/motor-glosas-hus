"""Papelera con soft-delete y restauración dentro de 30 días.

Quién puede qué (31-08-2026, directiva de Yesid: «que los gestores tengan
permisos para mirar»):

  · MIRAR la papelera (listar, buscar, estadísticas) — AUDITOR o superior.
    El gestor necesita saber si una glosa que no encuentra fue eliminada,
    cuándo y por quién, sin tener que llamar a coordinación.
  · RESTAURAR y ELIMINAR DEFINITIVAMENTE — solo COORDINADOR o SUPER_ADMIN.
    Eso ya no es mirar: revive o destruye registros, y se queda donde estaba.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.db import GlosaEliminadaRecord, GlosaRecord, UsuarioRecord
from app.api.deps import get_admin, get_auditor_o_superior, get_coordinador_o_admin
from app.services import papelera as servicio

router = APIRouter(prefix="/papelera", tags=["papelera"])

# 12-11-2026: lo que la papelera guarda, devuelve y anota vive en
# `app/services/papelera.py`. Estos nombres se dejan aquí porque ya se usaban.
MENSAJE_NO_SE_PUDO_RESTAURAR = servicio.MENSAJE_NO_SE_PUDO_RESTAURAR


class RenglonDeLaPapelera(BaseModel):
    """Un renglón de la lista. No lleva el nombre del paciente (12-11-2026)."""

    id: int
    glosa_id_original: Optional[int] = None
    eliminado_por: Optional[str] = None
    eliminado_por_nombre: str = ""
    eliminado_en: Optional[str] = None
    cuando: str = ""
    motivo: Optional[str] = None
    dias_restantes_restaurar: int = 0
    eps: Optional[str] = None
    factura: Optional[str] = None
    codigo_glosa: Optional[str] = None
    valor_objetado: Optional[float] = None
    estado: Optional[str] = None
    ya_hay_otra: int = 0


def _glosa_a_dict(g: GlosaRecord) -> dict:
    """Dump de todos los campos del GlosaRecord a dict (para JSON)."""
    return servicio.glosa_a_dict(g)


def _campos_de_fecha() -> tuple[str, ...]:
    """Los campos de la glosa que son fecha, leídos del modelo (12-11-2026)."""
    return servicio.campos_de_fecha_de_la_glosa()


def _ahora_utc() -> datetime:
    """Devuelve ahora() TZ-aware en UTC.

    Postgres almacena `eliminado_en` como TIMESTAMPTZ (tz-aware), por lo
    que cualquier resta debe ser entre dos datetimes TZ-aware. Antes
    usábamos `datetime.utcnow()` (naive) y eso disparaba TypeError en
    producción ('can't subtract offset-naive and offset-aware datetimes').
    En SQLite no se notaba porque el motor no impone TZ awareness.
    """
    return datetime.now(timezone.utc)


def _normalizar_tz(dt: datetime | None) -> datetime | None:
    """Convierte un datetime naive a TZ-aware UTC; deja TZ-aware igual.

    Defensa adicional: si por alguna razón histórica un registro quedó
    con `eliminado_en` naive (ej. data migrada desde SQLite), no rompe la
    comparación con datetimes TZ-aware.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.get("/buscar")
def buscar_papelera(
    glosa_id_original: int = None,
    eliminado_por: str = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """R171 P1: búsqueda en papelera por glosa_id_original o usuario.

    Útil para investigar:
      "¿Existe en papelera una versión previa de la glosa #123?"
      "¿Qué glosas eliminó alice@x este mes?"

    Devuelve lista de coincidencias con metadata.

    12-11-2026: `eliminado_por` busca por una parte del correo, sin importar
    mayúsculas. Antes exigía el correo completo y escrito igual.
    """
    q = db.query(GlosaEliminadaRecord)
    if glosa_id_original is not None:
        q = q.filter(GlosaEliminadaRecord.glosa_id_original == int(glosa_id_original))
    if eliminado_por and eliminado_por.strip():
        q = q.filter(
            GlosaEliminadaRecord.eliminado_por.icontains(eliminado_por.strip(), autoescape=True)
        )

    items = q.order_by(GlosaEliminadaRecord.eliminado_en.desc()).limit(100).all()

    return {
        "filtro_glosa_id_original": glosa_id_original,
        "filtro_eliminado_por": eliminado_por,
        "total": len(items),
        "items": [
            {
                "id": g.id,
                "glosa_id_original": g.glosa_id_original,
                "eliminado_por": g.eliminado_por,
                "eliminado_en": (g.eliminado_en.isoformat() if g.eliminado_en else None),
                "motivo": g.motivo,
            }
            for g in items
        ],
    }


@router.get("/stats")
def stats_papelera(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """R128 P2: métricas agregadas de la papelera (soft-delete).

    Útil para auditoría:
      - ¿Cuántas glosas se eliminaron en último mes?
      - ¿Quién las eliminó?
      - ¿Cuántas próximas a expirar (cerca de 30d)?

    Devuelve:
      - total_papelera
      - eliminadas_ultimas_24h / 7d / 30d
      - top_5_eliminadores: usuarios que más eliminan
      - proximas_a_expirar: count con eliminado_en próximo a corte 30d
        (le quedan ≤7d para purga permanente)
    """
    from datetime import timedelta, timezone

    ahora = _ahora_utc()
    todas = db.query(GlosaEliminadaRecord).all()

    h24 = ahora - timedelta(hours=24)
    d7 = ahora - timedelta(days=7)
    d30 = ahora - timedelta(days=30)
    d23 = ahora - timedelta(days=23)  # eliminadas hace ≥23d → ≤7d para expirar

    cnt_24h = 0
    cnt_7d = 0
    cnt_30d = 0
    proximas = 0
    por_usuario: dict[str, int] = {}

    for g in todas:
        elim = g.eliminado_en
        if elim and elim.tzinfo is None:
            elim = elim.replace(tzinfo=timezone.utc)
        if not elim:
            continue
        if elim >= h24:
            cnt_24h += 1
        if elim >= d7:
            cnt_7d += 1
        if elim >= d30:
            cnt_30d += 1
        # Próximas a expirar: eliminadas hace 23-30 días
        if d30 <= elim <= d23:
            proximas += 1

        if g.eliminado_por:
            por_usuario[g.eliminado_por] = por_usuario.get(g.eliminado_por, 0) + 1

    top_5 = sorted(
        por_usuario.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:5]

    return {
        "total_papelera": len(todas),
        "eliminadas_ultimas_24h": cnt_24h,
        "eliminadas_ultimos_7d": cnt_7d,
        "eliminadas_ultimos_30d": cnt_30d,
        "proximas_a_expirar": proximas,
        "top_5_eliminadores": [{"usuario": u, "eliminadas": n} for u, n in top_5],
    }


@router.get("/", response_model=list[RenglonDeLaPapelera])
def listar(
    buscar: str = "",
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    # Va al final y con valor por defecto: esta función también se llama
    # directo, sin pasar por la ruta (`listar(db=…, current_user=…)`).
    response: Response = None,  # type: ignore[assignment]
):
    """Las glosas eliminadas que todavía se pueden restaurar (30 días), lo más
    nuevo primero.

    12-11-2026 (prueba y error de «Papelera»): trae la razón, la hora de
    Bogotá, el nombre de quien la borró, el estado que tenía y si la factura
    ya tiene otra glosa en la bandeja; con `buscar` filtra por factura,
    entidad, código, razón o quien la borró; y ya no manda el paciente.

    La respuesta sigue siendo la lista. Cuántas hay en total va en la cabecera
    `X-Total`, y hasta cuántas manda de una vez, en `X-Tope`.
    """
    d = servicio.listar(db, buscar)
    if response is not None:
        response.headers["X-Total"] = str(d["total"])
        response.headers["X-Tope"] = str(d["tope"])
    return d["items"]


@router.post("/{papelera_id}/restaurar")
def restaurar(
    papelera_id: int,
    aun_asi: bool = False,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Devuelve la glosa con lo que colgaba de ella (conceptos, versiones del
    escrito, comentarios y conciliación), con su mismo número si está libre.

    Si en la bandeja ya hay una glosa de esa factura, con el mismo código y de
    la misma entidad, contesta 409 con el aviso y no restaura. Con
    `aun_asi=true` restaura de todos modos, y queda anotado.
    """
    try:
        return servicio.restaurar(db, papelera_id, current_user, aun_asi=aun_asi)
    except servicio.NoEsta:
        raise HTTPException(404, "Registro de papelera no encontrado")
    except servicio.YaHayOtra as e:
        raise HTTPException(409, str(e))
    except servicio.NoSePudo as e:
        raise HTTPException(500, str(e))


@router.delete("/{papelera_id}")
def purgar(
    papelera_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_admin),
):
    """Elimina DEFINITIVAMENTE el registro de la papelera. Queda anotado con
    la factura y con quién había borrado la glosa.

    Solo administración (P-201, Yesid el 09-12-2026, G-73: «Borrar para siempre» solo
    de administración). Restaurar sigue siendo de coordinación y de administración, y
    lo que pasa de 30 días lo saca el motor cada noche."""
    try:
        servicio.purgar(db, papelera_id, current_user)
    except servicio.NoEsta:
        raise HTTPException(404, "No encontrado")
    return {"message": "Purgado definitivamente"}


def mover_a_papelera(db: Session, glosa: GlosaRecord, eliminado_por: str, motivo: str = "") -> int:
    """Deja en la papelera la copia de la glosa y de lo que cuelga de ella.

    No borra la glosa ni anota nada: para borrar de verdad está
    `app.services.papelera.borrar_glosa`, que hace las tres cosas juntas.
    """
    return servicio.guardar_copia(db, glosa, eliminado_por=eliminado_por, motivo=motivo).id
