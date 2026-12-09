"""Notificaciones consolidadas del usuario logueado (Ronda 25).

Un endpoint único que el frontend puede pollear cada 30-60s para pintar
el badge rojo del header. Devuelve el número total de notificaciones
accionables + lista top 10.

Categorías:
  - glosas_criticas_mias    Mis glosas a 3 días hábiles o menos de vencer
                              (el umbral del área, PN-24), sin las vencidas
  - glosas_vencidas_mias    Mis glosas con el plazo ya cumplido (PN-23)
  - listas_para_enviar_mias Mis glosas LISTA_ENVIAR (texto fijo o autopilot
                              con confianza ≥ 0.85)
  - menciones_pendientes    Comentarios donde me mencionaron y no resolví
  - gold_nuevas             Plantillas Gold activas creadas en últimos 7d
                              de MIS EPS habituales (top 5)

Diseñada para ser barata: cada sub-query está indexada.

03-12-2026. Las críticas y las vencidas se cuentan con los días de HOY, con la regla
única de la Bandeja y de Vencimientos (PN-22 a PN-24). Antes miraban la columna
guardada, que se escribe al analizar o al importar y no se vuelve a contar: la campana
decía «Vencidas 0» con glosas vencidas hace semanas, y una glosa en su último día (0)
no salía ni en críticas ni en vencidas.

09-12-2026 (P-305, Yesid en G-73: «Así, y la campana con "Las mías"»). «Mías» era el
correo del gestor y el estado PENDIENTE, que casi ninguna glosa tiene ya: nacen
RADICADA. Ahora son «Las mías» de la Bandeja (P-237): las del gestor y las de su
equipo, mientras sigan en juego (`bandeja_glosas._filtro_de_quien` y `en_juego`). Así
la campana dice lo mismo que la Bandeja en «Vencidas» y «Vencen pronto».
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models.db import (
    ComentarioGlosaRecord,
    GlosaRecord,
    PlantillaGoldRecord,
    UsuarioRecord,
)


def _de_quien(db: Session, usuario: UsuarioRecord):
    """«Las mías» de la Bandeja (P-237, con el equipo), sin las copias ocultas."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas

    return and_(bandeja_glosas._filtro_de_quien(db, usuario), _NO_OCULTA_POR_DUPLICADA)


def _glosas_criticas(db: Session, quien) -> int:
    """Mis glosas a las que hoy les quedan de 0 (vence hoy) al umbral del área en días
    hábiles (`vencimiento_dinamico.umbral_critico`, 3 por PN-24). Las ya vencidas van
    aparte. Es la misma condición de «por vencer» de la Bandeja."""
    from app.services import bandeja_glosas

    return (
        db.query(func.count(GlosaRecord.id))
        .filter(quien)
        .filter(bandeja_glosas._por_vencer())
        .scalar()
        or 0
    )


def _glosas_vencidas(db: Session, quien) -> int:
    """Mis glosas con el plazo ya cumplido: por debajo de 0 días hábiles, hoy (PN-23).
    Es la misma condición de «Vencidas» de la Bandeja."""
    from app.services import bandeja_glosas

    return (
        db.query(func.count(GlosaRecord.id))
        .filter(quien)
        .filter(bandeja_glosas._vencidas())
        .scalar()
        or 0
    )


def _glosas_texto_fijo_listas(db: Session, quien) -> list[GlosaRecord]:
    """Mis glosas con dictamen texto fijo ya aplicado pero aún sin enviar."""
    q = (
        db.query(GlosaRecord)
        .filter(quien)
        .filter(GlosaRecord.estado.in_(["PENDIENTE", "RATIFICADA", "EXTEMPORANEA"]))
        .filter(GlosaRecord.modelo_ia.ilike("%texto_fijo%"))
        .order_by(GlosaRecord.dias_restantes.asc())
        .limit(50)
    )
    return q.all()


def _menciones_pendientes(db: Session, email: str, dias: int = 14) -> list[ComentarioGlosaRecord]:
    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    q = (
        db.query(ComentarioGlosaRecord)
        .filter(ComentarioGlosaRecord.mencion == email)
        .filter(ComentarioGlosaRecord.resuelto == 0)
        .filter(ComentarioGlosaRecord.creado_en >= desde)
        .order_by(ComentarioGlosaRecord.creado_en.desc())
        .limit(20)
    )
    return q.all()


def _gold_nuevas_de_mis_eps(db: Session, email: str, dias: int = 7) -> list[PlantillaGoldRecord]:
    """Plantillas Gold creadas en los últimos `dias` cuyo EPS coincide con
    las EPS en las que el usuario ha trabajado (últimos 90 días)."""
    desde_nuevas = datetime.now(timezone.utc) - timedelta(days=dias)
    desde_trabajo = datetime.now(timezone.utc) - timedelta(days=90)

    # EPS en las que trabajé
    mis_eps_rows = (
        db.query(GlosaRecord.eps)
        .filter(GlosaRecord.auditor_email == email)
        .filter(GlosaRecord.creado_en >= desde_trabajo)
        .distinct()
        .limit(30)
        .all()
    )
    mis_eps = [r[0] for r in mis_eps_rows if r[0]]
    if not mis_eps:
        return []

    q = (
        db.query(PlantillaGoldRecord)
        .filter(PlantillaGoldRecord.eps.in_(mis_eps))
        .filter(PlantillaGoldRecord.activa == 1)
        .filter(PlantillaGoldRecord.creado_en >= desde_nuevas)
        .order_by(PlantillaGoldRecord.creado_en.desc())
        .limit(10)
    )
    return q.all()


def notificaciones_de(db: Session, usuario: UsuarioRecord) -> dict:
    """Arma el dict completo de notificaciones para el usuario dado."""
    email = (usuario.email or "").lower().strip()
    if not email:
        return {"total": 0, "items": {}}

    from app.services.vencimiento_dinamico import dias_para_mostrar, umbral_critico

    quien = _de_quien(db, usuario)
    criticas = _glosas_criticas(db, quien)
    vencidas = _glosas_vencidas(db, quien)
    listas = _glosas_texto_fijo_listas(db, quien)
    menciones = _menciones_pendientes(db, email)
    gold = _gold_nuevas_de_mis_eps(db, email)

    total = criticas + vencidas + len(listas) + len(menciones) + len(gold)

    return {
        "total": total,
        "generado_en": datetime.now(timezone.utc).isoformat(),
        "items": {
            # La clave conserva su nombre de siempre; el umbral ya no son 48 horas sino
            # el del área, y la página lo lee de aquí para decirlo.
            "criticas_48h": {
                "conteo": criticas,
                "nivel": "alta" if criticas >= 3 else ("media" if criticas else "ok"),
                "umbral_dias": umbral_critico(),
            },
            "vencidas": {
                "conteo": vencidas,
                "nivel": "critica" if vencidas else "ok",
            },
            "listas_para_enviar": {
                "conteo": len(listas),
                "nivel": "info",
                "top": [
                    {
                        "glosa_id": g.id,
                        "codigo": g.codigo_glosa,
                        "eps": g.eps,
                        "valor": float(g.valor_objetado or 0),
                        "dias_restantes": dias_para_mostrar(g),
                    }
                    for g in listas[:10]
                ],
            },
            "menciones": {
                "conteo": len(menciones),
                "nivel": "alta" if len(menciones) >= 3 else "info",
                "top": [
                    {
                        "glosa_id": c.glosa_id,
                        "autor": c.autor_nombre or c.autor_email,
                        "texto": (c.texto or "")[:160],
                        "fecha": c.creado_en.isoformat() if c.creado_en else None,
                    }
                    for c in menciones[:10]
                ],
            },
            "gold_nuevas": {
                "conteo": len(gold),
                "nivel": "info",
                "top": [
                    {
                        "id": p.id,
                        "eps": p.eps,
                        "codigo": p.codigo_glosa,
                        "titulo": p.titulo,
                    }
                    for p in gold[:5]
                ],
            },
        },
    }
