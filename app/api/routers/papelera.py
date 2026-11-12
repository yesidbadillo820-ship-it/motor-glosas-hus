"""Papelera con soft-delete y restauración dentro de 30 días.

Quién puede qué (31-08-2026, directiva de Yesid: «que los gestores tengan
permisos para mirar»):

  · MIRAR la papelera (listar, buscar, estadísticas) — AUDITOR o superior.
    El gestor necesita saber si una glosa que no encuentra fue eliminada,
    cuándo y por quién, sin tener que llamar a coordinación.
  · RESTAURAR y ELIMINAR DEFINITIVAMENTE — solo COORDINADOR o SUPER_ADMIN.
    Eso ya no es mirar: revive o destruye registros, y se queda donde estaba.
"""

import json
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import Date, DateTime, inspect

from app.core.logging_utils import logger
from app.database import get_db
from app.models.db import GlosaEliminadaRecord, GlosaRecord, UsuarioRecord
from app.api.deps import get_auditor_o_superior, get_coordinador_o_admin
from app.repositories.audit_repository import AuditRepository

router = APIRouter(prefix="/papelera", tags=["papelera"])


def _glosa_a_dict(g: GlosaRecord) -> dict:
    """Dump de todos los campos del GlosaRecord a dict (para JSON)."""
    out = {}
    for col in inspect(g).mapper.column_attrs:
        val = getattr(g, col.key)
        if isinstance(val, datetime):
            val = val.isoformat()
        out[col.key] = val
    return out


# 12-11-2026. Lo que ve quien restaura cuando el motor no puede. Antes salía el
# error crudo de la base, con la orden SQL y todos los datos de la glosa
# (paciente incluido) dentro de un aviso de la pantalla.
MENSAJE_NO_SE_PUDO_RESTAURAR = (
    "No se pudo restaurar la glosa. Sigue guardada en la papelera: no se perdió. "
    "Avise a quien administra el motor; el motivo quedó en su registro."
)


def _campos_de_fecha() -> tuple[str, ...]:
    """Los campos de la glosa que son fecha, leídos del modelo.

    12-11-2026 (prueba y error de «Auditoría»). La lista estaba escrita a mano
    con siete campos, y la glosa ya tiene doce: quedaron por fuera la fecha del
    escrito, la de radicado, la del veredicto, la de la nota crédito y la de la
    objeción. La papelera guarda las fechas como texto, y una fecha que volvía
    como texto tumbaba «Restaurar» con un error de la base. En la copia de
    prueba pasaba con 3.496 de 7.912 glosas: todas las que ya tenían escrito o
    estaban marcadas como radicadas, que son las que más duele perder.

    Leída del modelo, la lista no vuelve a quedarse atrás cuando la glosa gane
    otra fecha.
    """
    return tuple(
        atributo.key
        for atributo in inspect(GlosaRecord).column_attrs
        if isinstance(atributo.columns[0].type, (Date, DateTime))
    )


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

    Solo COORDINADOR/ADMIN.
    """
    q = db.query(GlosaEliminadaRecord)
    if glosa_id_original is not None:
        q = q.filter(GlosaEliminadaRecord.glosa_id_original == int(glosa_id_original))
    if eliminado_por:
        q = q.filter(GlosaEliminadaRecord.eliminado_por == eliminado_por)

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


@router.get("/")
def listar(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Lista glosas eliminadas que aún pueden restaurarse (< 30 días)."""
    ahora = _ahora_utc()
    corte = ahora - timedelta(days=30)
    q = (
        db.query(GlosaEliminadaRecord)
        .filter(GlosaEliminadaRecord.eliminado_en >= corte)
        .order_by(GlosaEliminadaRecord.eliminado_en.desc())
    )
    items = []
    for r in q.limit(500).all():
        try:
            snap = json.loads(r.snapshot_json)
        except Exception:
            snap = {}
        eliminado_en = _normalizar_tz(r.eliminado_en)
        if eliminado_en is not None:
            dias_restantes = 30 - (ahora - eliminado_en).days
        else:
            dias_restantes = 30
        items.append(
            {
                "id": r.id,
                "glosa_id_original": r.glosa_id_original,
                "eliminado_por": r.eliminado_por,
                "eliminado_en": eliminado_en.isoformat() if eliminado_en else None,
                "motivo": r.motivo,
                "dias_restantes_restaurar": max(0, dias_restantes),
                "eps": snap.get("eps"),
                "factura": snap.get("factura"),
                "codigo_glosa": snap.get("codigo_glosa"),
                "valor_objetado": snap.get("valor_objetado"),
                "paciente": snap.get("paciente"),
            }
        )
    return items


@router.post("/{papelera_id}/restaurar")
def restaurar(
    papelera_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    r = db.query(GlosaEliminadaRecord).filter(GlosaEliminadaRecord.id == papelera_id).first()
    if not r:
        raise HTTPException(404, "Registro de papelera no encontrado")
    try:
        snap = json.loads(r.snapshot_json)
    except Exception:
        raise HTTPException(500, "Snapshot corrupto")

    # Convertir ISO strings de vuelta a datetime — TZ-aware UTC para que
    # SQLAlchemy las acepte en columnas DateTime(timezone=True) sin lanzar
    # 'TypeError: can't subtract offset-naive and offset-aware'.
    for campo in _campos_de_fecha():
        if isinstance(snap.get(campo), str):
            try:
                snap[campo] = _normalizar_tz(datetime.fromisoformat(snap[campo]))
            except Exception:
                snap[campo] = None

    snap.pop("id", None)  # dejar que el autoincrement asigne uno nuevo
    try:
        nueva = GlosaRecord(**{k: v for k, v in snap.items() if hasattr(GlosaRecord, k)})
        db.add(nueva)
        db.delete(r)
        db.commit()
        db.refresh(nueva)
    except Exception as e:
        db.rollback()
        # El detalle técnico va al registro del motor, sin los datos de la
        # glosa: `e.orig` es el error de la base, sin la orden ni sus valores.
        logger.error(
            f"[PAPELERA] No se pudo restaurar el renglón #{papelera_id}: "
            f"{type(e).__name__}: {str(getattr(e, 'orig', None) or e)[:300]}"
        )
        raise HTTPException(500, MENSAJE_NO_SE_PUDO_RESTAURAR)

    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="RESTAURAR_GLOSA",
        tabla="historial",
        registro_id=nueva.id,
        detalle=f"Restaurada desde papelera #{papelera_id}",
    )
    return {"message": "Glosa restaurada", "nuevo_id": nueva.id}


@router.delete("/{papelera_id}")
def purgar(
    papelera_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Elimina DEFINITIVAMENTE el registro de la papelera."""
    r = db.query(GlosaEliminadaRecord).filter(GlosaEliminadaRecord.id == papelera_id).first()
    if not r:
        raise HTTPException(404, "No encontrado")
    db.delete(r)
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="PURGAR_PAPELERA",
        tabla="glosas_eliminadas",
        registro_id=papelera_id,
    )
    return {"message": "Purgado definitivamente"}


def mover_a_papelera(db: Session, glosa: GlosaRecord, eliminado_por: str, motivo: str = "") -> int:
    """Helper: mueve una glosa a la papelera antes de eliminarla del histórico."""
    snap = json.dumps(_glosa_a_dict(glosa), ensure_ascii=False, default=str)
    reg = GlosaEliminadaRecord(
        glosa_id_original=glosa.id,
        snapshot_json=snap,
        eliminado_por=eliminado_por,
        motivo=motivo[:300] if motivo else None,
    )
    db.add(reg)
    db.flush()
    return reg.id
