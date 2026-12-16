"""Export al formato DGH (Excel de 26 columnas canónicas).

Ronda 29 (jul-2026): el botón "📥 Formato DGH" del Historial llamaba a
GET /exportar/dgh pero el router se perdió en una limpieza anterior — el
servicio completo (app/services/exportar_dgh.py) quedó huérfano y el botón
devolvía 404. Este router lo reconecta reutilizando los filtros de la
vista Historial (eps, estado, desde, hasta, solo_respondidas).
"""

import json
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual
from app.core.tz import ahora_utc
from app.database import get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services.exportar_dgh import (
    ENCABEZADO_ACEPTADO_SIN_REPARTIR,
    ENCABEZADO_CON_INSTRUCCIONES,
    ENCABEZADO_FACTURAS_ACEPTADO_SIN_REPARTIR,
    ENCABEZADO_FACTURAS_CON_INSTRUCCIONES,
    MOTIVO_ACEPTADO_SIN_REPARTIR,
    generar_excel_dgh,
    respondidas_entre,
)
from app.core.rate_limit import tope_por_minuto

#: Cuántas glosas van en el archivo (01-12-2026): la pantalla lo dice al bajarlo.
ENCABEZADO_GLOSAS_EN_EL_ARCHIVO = "X-Glosas-En-El-Archivo"
#: Las que van con un renglón sin el Oid de DGH, que DGH no puede cargar (CO-26), y sus
#: facturas (01-12-2026, el Excel del 01-12: cuatro renglones así).
ENCABEZADO_SIN_OID = "X-Glosas-Sin-Oid"
ENCABEZADO_FACTURAS_SIN_OID = "X-Facturas-Sin-Oid"

router = APIRouter(prefix="/exportar", tags=["exportar"])

# Estados que cuentan como "respondidas" para el cargue al DGH.
_ESTADOS_RESPONDIDAS = ("RESPONDIDA", "LEVANTADA")

# P-83 (Yesid, 09-12-2026, G-73: «E: de acuerdo con la propuesta de cada una»; lo
# propuesto: «Que salgan, con su código y su valor. En una hoja aparte «ACEPTADAS»,
# para que no se pierdan y no se mezclen con lo defendido»). Hasta ese día las
# aceptadas no salían en ninguna parte del Excel.
_ESTADOS_ACEPTADAS = ("ACEPTADA", "PARCIALMENTE_ACEPTADA")


def _aceptadas_con_los_mismos_filtros(
    db: Session,
    *,
    eps: Optional[str],
    desde: Optional[datetime],
    hasta: Optional[datetime],
    respondidas: Optional[tuple],
) -> list[GlosaRecord]:
    """Las ACEPTADAS y PARCIALMENTE_ACEPTADAS con los mismos filtros de la hoja
    principal (entidad, fechas de entrada y fechas de respuesta), para su hoja."""
    q = db.query(GlosaRecord).filter(GlosaRecord.estado.in_(_ESTADOS_ACEPTADAS))
    if respondidas:
        q = q.filter(respondidas_entre(*respondidas))
    if eps:
        q = q.filter(GlosaRecord.eps.ilike(f"%{eps}%"))
    if desde:
        q = q.filter(GlosaRecord.creado_en >= desde)
    if hasta:
        q = q.filter(GlosaRecord.creado_en < hasta.replace(hour=23, minute=59, second=59))
    return q.order_by(GlosaRecord.creado_en.asc()).all()


def _parse_date(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


@router.get("/dgh", dependencies=[Depends(tope_por_minuto("10/minute"))])
def exportar_formato_dgh(
    eps: Optional[str] = Query(None, description="Filtra por EPS (subcadena)"),
    estado: Optional[str] = Query(None, description="Filtra por estado exacto"),
    desde: Optional[str] = Query(None, description="YYYY-MM-DD"),
    hasta: Optional[str] = Query(None, description="YYYY-MM-DD"),
    solo_respondidas: bool = Query(True, description="Solo RESPONDIDA/LEVANTADA"),
    respondidas_desde: Optional[str] = Query(
        None, description="YYYY-MM-DD: respondidas desde ese día de Bogotá (01-12-2026)"
    ),
    respondidas_hasta: Optional[str] = Query(
        None, description="YYYY-MM-DD: respondidas hasta ese día de Bogotá, incluido"
    ),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Descarga el Excel con la estructura EXACTA que exige el DGH.

    26 columnas canónicas + dictamen limpio en OBSERVACION (una fila por
    concepto de glosa). Reutiliza los filtros de la vista Historial.

    `desde` y `hasta` son el día en que la glosa entró al motor; `respondidas_desde`
    y `respondidas_hasta`, el día en que se respondió (`exportar_dgh.respondidas_entre`).
    La pantalla manda las segundas, con el día de hoy, cuando no se pusieron fechas.
    """
    q = db.query(GlosaRecord)
    r_desde = _parse_date(respondidas_desde)
    r_hasta = _parse_date(respondidas_hasta)
    if (respondidas_desde and r_desde is None) or (respondidas_hasta and r_hasta is None):
        raise HTTPException(
            status_code=400,
            detail="La fecha de respuesta va como AAAA-MM-DD (por ejemplo 2026-12-01).",
        )
    if r_desde or r_hasta:
        q = q.filter(respondidas_entre((r_desde or r_hasta).date(), (r_hasta or r_desde).date()))
    if eps:
        q = q.filter(GlosaRecord.eps.ilike(f"%{eps}%"))
    if estado:
        q = q.filter(GlosaRecord.estado == estado)
    elif solo_respondidas:
        q = q.filter(GlosaRecord.estado.in_(_ESTADOS_RESPONDIDAS))
    f_desde = _parse_date(desde)
    f_hasta = _parse_date(hasta)
    if f_desde:
        q = q.filter(GlosaRecord.creado_en >= f_desde)
    if f_hasta:
        # `hasta` es inclusivo (día completo): se compara contra el día
        # siguiente a las 00:00.
        q = q.filter(GlosaRecord.creado_en < f_hasta.replace(hour=23, minute=59, second=59))
    glosas = q.order_by(GlosaRecord.creado_en.asc()).all()

    # 19-11-2026: las glosas cuyo escrito trae instrucciones del motor no van, y
    # desde el 09-12-2026 (P-98) tampoco las que el motor dejó NO LISTO por otro
    # motivo; la pantalla dice cuántas y de qué facturas (ver `exportar_dgh`).
    fuera: list[dict] = []
    sin_oid: list[dict] = []
    try:
        buf = generar_excel_dgh(
            db,
            glosas,
            fuera=fuera,
            sin_oid=sin_oid,
            # P-83: con el filtro de siempre (sin un estado escogido), las
            # aceptadas van en su hoja aparte.
            aceptadas=(
                _aceptadas_con_los_mismos_filtros(
                    db,
                    eps=eps,
                    desde=f_desde,
                    hasta=f_hasta,
                    respondidas=(
                        ((r_desde or r_hasta).date(), (r_hasta or r_desde).date())
                        if (r_desde or r_hasta)
                        else None
                    ),
                )
                if solo_respondidas and not estado
                else None
            ),
        )
    except ImportError:
        raise HTTPException(status_code=503, detail="openpyxl no instalado en el servidor")

    # P-50 (09-12-2026): las que aceptaron una parte de la glosa entera, sin respuesta
    # por concepto, también quedan por fuera, pero con su propio aviso.
    sin_repartir = [f for f in fuera if f.get("motivo") == MOTIVO_ACEPTADO_SIN_REPARTIR]
    con_instrucciones = [f for f in fuera if f.get("motivo") != MOTIVO_ACEPTADO_SIN_REPARTIR]
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="EXPORT_DGH",
        tabla="historial",
        detalle=(
            f"eps={eps or 'todas'} estado={estado or 'auto'} · {len(glosas)} glosas"
            + (
                f" · respondidas {respondidas_desde or respondidas_hasta} a "
                f"{respondidas_hasta or respondidas_desde}"
                if (r_desde or r_hasta)
                else ""
            )
            + (f" · {len(fuera)} por fuera: NO LISTO en el motor" if fuera else "")
            + (f" · {len(sin_oid)} con renglones sin el Oid de DGH" if sin_oid else "")
            # P-50: de las que quedaron por fuera, cuántas son por lo aceptado sin repartir.
            + (
                f" · de las que no van, {len(sin_repartir)} por lo aceptado sin repartir (P-50)"
                if sin_repartir
                else ""
            )
        ),
    )

    filename = f"glosas_dgh_{ahora_utc().strftime('%Y%m%d')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            # Las de la hoja ACEPTADAS que quedaron por fuera no se restan de la
            # hoja principal (P-83).
            ENCABEZADO_GLOSAS_EN_EL_ARCHIVO: str(
                len(glosas) - len([f for f in fuera if f.get("hoja") != "ACEPTADAS"])
            ),
            ENCABEZADO_SIN_OID: str(len(sin_oid)),
            # Sin factura, el motor la guarda como «N/A»: el aviso dice «sin factura».
            ENCABEZADO_FACTURAS_SIN_OID: quote(
                json.dumps(
                    sorted(
                        {
                            f["factura"]
                            if (f["factura"] or "").strip().upper() not in ("", "N/A")
                            else "sin factura"
                            for f in sin_oid
                        }
                    )
                ),
                safe="",
            ),
            ENCABEZADO_CON_INSTRUCCIONES: str(len(con_instrucciones)),
            # Codificado (JSON y luego %XX): un encabezado HTTP no admite
            # cualquier carácter. La pantalla lo lee con
            # JSON.parse(decodeURIComponent(valor)).
            ENCABEZADO_FACTURAS_CON_INSTRUCCIONES: quote(
                json.dumps(sorted({f["factura"] or str(f["glosa_id"]) for f in con_instrucciones})),
                safe="",
            ),
            ENCABEZADO_ACEPTADO_SIN_REPARTIR: str(len(sin_repartir)),
            ENCABEZADO_FACTURAS_ACEPTADO_SIN_REPARTIR: quote(
                json.dumps(sorted({f["factura"] or str(f["glosa_id"]) for f in sin_repartir})),
                safe="",
            ),
        },
    )
