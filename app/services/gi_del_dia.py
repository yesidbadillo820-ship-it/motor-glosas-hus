"""El GI que ya usó hoy el gestor con esa entidad (PN-87, 26-11-2026).

Yesid, 26-11-2026: «cuando son de la misma entidad y las respondo el mismo dia les coloco
el mismo GI para no tener que estar sacando GI a lo loco». Y luego: «haga las dos
mejoras». La primera es esta: la ventana de «Marcar radicada» y el paquete de «Radicar
respuestas por entidad» proponen el GI con que el mismo gestor ya radicó hoy, hora de
Colombia, otra glosa de la misma entidad.

- **El mismo gestor** (lo propuso Claude): cada gestor saca su GI. Si dos gestores
  contestan FAMISANAR el mismo día, a cada uno se le propone el suyo y nunca el del otro.
- **La misma entidad:** el mismo NIT (los 9 dígitos), o el mismo nombre en la Bandeja.
  Así, la contributiva y la subsidiada de FAMISANAR cuentan como una sola.
- **Una ratificada:** se busca un GR, y no un GI.

El motor solo lo propone y no lo inventa: el gestor lo puede cambiar.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import GlosaRecord

_CONSECUTIVO = re.compile(r"^(GI|GR)-\d{1,3}-\d{3,6}-20\d{2}$")
#: Cuántas radicaciones de hoy se miran como mucho: un día de cartera no pasa de ahí.
TOPE = 500


def _nit9(nit: Any) -> str:
    return re.sub(r"\D", "", str(nit or ""))[:9]


def es_ratificada(glosa: Any) -> bool:
    """Una ratificada se radica con un GR."""
    return (
        "RATIF"
        in f"{getattr(glosa, 'etapa', '') or ''} {getattr(glosa, 'estado', '') or ''}".upper()
    )


def _inicio_de_hoy(ahora: Optional[datetime] = None) -> datetime:
    """La medianoche de hoy en Colombia, en UTC (como se guarda `radicado_en`)."""
    from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc

    hoy = a_utc(ahora or ahora_utc()).astimezone(TZ_BOGOTA)
    return hoy.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def gi_del_dia(
    db: Session,
    *,
    entidad: str,
    usuario: Any,
    nits: Iterable[Any] = (),
    ratificada: bool = False,
    sin_ids: Iterable[int] = (),
    ahora: Optional[datetime] = None,
) -> Optional[dict]:
    """El último GI (o GR) con que este usuario radicó hoy una glosa de esta entidad,
    o None.

    Devuelve {"consecutivo", "factura", "entidad"}. `sin_ids`: glosas que no cuentan
    (la que se está radicando, por ejemplo)."""
    from app.services.bandeja_glosas import _entidad

    correo = (getattr(usuario, "email", "") or "").strip().lower()
    if not correo:
        return None
    prefijo = "GR-" if ratificada else "GI-"
    mis_nits = {n for n in (_nit9(x) for x in nits) if n}
    fuera = set(sin_ids)
    filas = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.radicado_en.isnot(None))
        .filter(GlosaRecord.radicado_en >= _inicio_de_hoy(ahora))
        .filter(GlosaRecord.numero_radicado.like(prefijo + "%"))
        .filter(func.lower(GlosaRecord.radicado_por) == correo)
        .order_by(GlosaRecord.radicado_en.desc(), GlosaRecord.id.desc())
        .limit(TOPE)
        .all()
    )
    for g in filas:
        if g.id in fuera or not _CONSECUTIVO.match((g.numero_radicado or "").strip().upper()):
            continue
        nit = _nit9(g.tercero_nit)
        if (nit and nit in mis_nits) or (entidad and _entidad(g) == entidad):
            return {
                "consecutivo": g.numero_radicado.strip().upper(),
                "factura": g.factura,
                "entidad": _entidad(g),
            }
    return None


def gi_del_dia_de_la_glosa(
    db: Session, glosa: Any, usuario: Any, ahora: Optional[datetime] = None
) -> Optional[dict]:
    """El GI de hoy de este usuario para la entidad de esta glosa (sin contarla a ella)."""
    from app.services.bandeja_glosas import _entidad

    return gi_del_dia(
        db,
        entidad=_entidad(glosa),
        usuario=usuario,
        nits=[glosa.tercero_nit],
        ratificada=es_ratificada(glosa),
        sin_ids=[glosa.id],
        ahora=ahora,
    )
