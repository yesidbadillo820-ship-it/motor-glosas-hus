"""La aseguradora que quedó guardada como «SURA EPS» (23-11-2026).

POR QUÉ EXISTE. Desde el 17-11-2026 la importación del libro deja con su nombre
a la ARL y al SOAT del grupo SURA: «U220371 - SEGUROS DE VIDA SURAMERICANA S.A.
ARL» ya no se guarda como «SURA EPS», porque «SURA» está dentro de
«SURAMERICANA» y no es la EPS (`recepcion_service._normalizar_eps_canonica`).
Las glosas que entraron antes de ese arreglo siguen guardadas como «SURA EPS».

La ficha de la bandeja muestra bien el nombre, porque lo toma del tercero. Pero
«Analizar» usa la entidad guardada: la HUS0000574652 (glosa #9444, de la ARL,
NIT 890903790) salió escrita a nombre de «SURA EPS» el 23-11-2026. Yesid lo
consultó en el PC esa tarde: entidad «SURA EPS», tercero «SEGUROS DE VIDA
SURAMERICANA S.A.».

QUÉ CAMBIA. La glosa guardada como «SURA EPS» cuyo tercero es una aseguradora
(su nombre dice SEGUROS, ARL, SOAT o RIESGOS: la misma regla de la importación)
queda con el nombre de su tercero, tal como lo trae el libro. No cambia nada
más: ni la plata, ni el estado, ni el escrito. Cada cambio queda en «Auditoría»,
y `deshacer()` lo devuelve.

Lo corre `tools/aseguradora_guardada_como_eps.py` en el PC: sin opciones, solo
lee.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import func

from app.models.db import AuditLogRecord, GlosaRecord

ACCION = "ASEGURADORA_GUARDADA_COMO_EPS"
ACCION_DESHECHA = "ASEGURADORA_GUARDADA_COMO_EPS_DESHECHO"
#: El nombre que les ponía la importación de antes del 17-11-2026.
ENTIDAD_VIEJA = "SURA EPS"


def _limpio(texto: Any) -> str:
    return re.sub(r"\s+", " ", str(texto or "")).strip().upper()


def es_aseguradora(tercero: Any) -> bool:
    """La regla de la importación desde el 17-11: SEGUROS, ARL, SOAT o RIESGOS."""
    from app.services.recepcion_service import _ASEGURADORA_Y_NO_LA_EPS

    return bool(_ASEGURADORA_Y_NO_LA_EPS.search(_limpio(tercero)))


def candidatas(db: Any) -> list[GlosaRecord]:
    """Las glosas guardadas como «SURA EPS» cuyo tercero es una aseguradora."""
    filas = (
        db.query(GlosaRecord)
        .filter(func.upper(func.trim(GlosaRecord.eps)) == ENTIDAD_VIEJA)
        .filter(GlosaRecord.tercero_nombre.isnot(None))
        .order_by(GlosaRecord.id)
        .all()
    )
    return [g for g in filas if es_aseguradora(g.tercero_nombre)]


def _fila(g: GlosaRecord) -> dict:
    return {
        "glosa_id": g.id,
        "factura": g.factura or "",
        "entidad_guardada": g.eps or "",
        "queda": _limpio(g.tercero_nombre),
        "nit": g.tercero_nit or "",
        "codigo_plan": g.eps_codigo or "",
        "estado": g.estado or "",
        "valor_objetado": float(g.valor_objetado or 0),
    }


def diagnostico(db: Any) -> dict:
    """Cuántas son y con qué nombre quedan. Solo lee."""
    filas = [_fila(g) for g in candidatas(db)]
    por_nombre: dict[str, int] = {}
    for f in filas:
        por_nombre[f["queda"]] = por_nombre.get(f["queda"], 0) + 1
    return {
        "total": len(filas),
        "valor": round(sum(f["valor_objetado"] for f in filas), 2),
        "por_nombre": dict(sorted(por_nombre.items(), key=lambda kv: -kv[1])),
        "filas": filas,
    }


def _nota(*, accion: str, glosa_id: int, antes: str, ahora: str, detalle: str, quien: str):
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=accion,
        tabla="glosas",
        registro_id=glosa_id,
        campo="eps",
        valor_anterior=antes,
        valor_nuevo=ahora,
        detalle=detalle,
    )


def arreglar(db: Any, *, quien: str, solo_una: bool = False) -> dict:
    """A cada una le pone el nombre de su tercero. Con `solo_una`, a la primera.
    Anota cada cambio. Hace commit."""
    pendientes = candidatas(db)
    if solo_una:
        pendientes = pendientes[:1]
    cambiadas: list[int] = []
    for g in pendientes:
        antes, ahora = g.eps or "", _limpio(g.tercero_nombre)
        if not ahora or ahora == _limpio(antes):
            continue
        g.eps = ahora
        db.add(
            _nota(
                accion=ACCION,
                glosa_id=g.id,
                antes=antes,
                ahora=ahora,
                detalle=(
                    f"Quedó guardada como «{antes}» con la importación de antes del 17-11-2026. "
                    f"Su tercero es una aseguradora (NIT {g.tercero_nit or 'sin dato'}): queda con "
                    "su nombre, como la importa el motor desde ese día."
                ),
                quien=quien,
            )
        )
        cambiadas.append(g.id)
    db.commit()
    return {
        "cambiadas": len(cambiadas),
        "glosas": cambiadas,
        "quedan": len(candidatas(db)),
    }


def deshacer(db: Any, *, quien: str) -> dict:
    """Devuelve el nombre de antes, salvo que alguien lo haya cambiado después."""
    A = AuditLogRecord
    ultimas: dict[int, Any] = {}
    for n in db.query(A).filter(A.accion == ACCION, A.campo == "eps").order_by(A.id.asc()):
        if n.registro_id is not None:
            ultimas[n.registro_id] = n
    devueltas = 0
    for glosa_id, nota in ultimas.items():
        g = db.get(GlosaRecord, glosa_id)
        if g is None or (g.eps or "") != (nota.valor_nuevo or ""):
            continue
        g.eps = nota.valor_anterior or None
        db.add(
            _nota(
                accion=ACCION_DESHECHA,
                glosa_id=g.id,
                antes=nota.valor_nuevo or "",
                ahora=nota.valor_anterior or "",
                detalle="Vuelve el nombre de antes: se deshizo el arreglo de la aseguradora.",
                quien=quien,
            )
        )
        devueltas += 1
    db.commit()
    return {"devueltas": devueltas}
