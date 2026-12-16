"""El registro de actividad (la pantalla «Auditoría»).

12-11-2026 (PN-34): la lista y las dos descargas filtran con la misma regla,
que vive en `app/services/registro_actividad.py`. Aquí solo se recibe, se
valida y se responde. Todas las rutas son de coordinación y administración.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin
from app.database import get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services import registro_actividad
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/audit", tags=["audit"])


class RenglonDelRegistro(BaseModel):
    id: int
    timestamp: Optional[str] = None
    cuando: str
    usuario_email: Optional[str] = None
    usuario_nombre: str = ""
    usuario_rol: Optional[str] = None
    rol: str
    accion: Optional[str] = None
    que_hizo: str
    clase: str
    tabla: Optional[str] = None
    sobre_que: str
    registro_id: Optional[int] = None
    factura: str = ""
    entidad: str = ""
    campo: Optional[str] = None
    valor_anterior: Optional[str] = None
    valor_nuevo: Optional[str] = None
    detalle: Optional[str] = None
    detalle_en_claro: str = ""
    ip: Optional[str] = None


class PaginaDelRegistro(BaseModel):
    items: list[RenglonDelRegistro]
    total: int
    page: int
    per_page: int
    pages: int
    #: Los filtros puestos, en palabras.
    filtros: str
    #: Si no salió nada en la clase escogida: cuántos hay mirando todo.
    total_en_todo: Optional[int] = None


class OpcionDelRegistro(BaseModel):
    valor: str
    nombre: str
    renglones: int
    clase: Optional[str] = None


class LoQueHayEnElRegistro(BaseModel):
    clases: list[OpcionDelRegistro]
    acciones: list[OpcionDelRegistro]
    tablas: list[OpcionDelRegistro]
    total: int
    desde: Optional[str] = None
    hasta: Optional[str] = None
    tope_de_descarga: int


def _filtros(
    clase: Optional[str],
    accion: Optional[str],
    tabla: Optional[str],
    usuario: Optional[str],
    factura: Optional[str],
    desde: Optional[str],
    hasta: Optional[str],
) -> registro_actividad.Filtros:
    try:
        return registro_actividad.leer(
            clase=clase,
            accion=accion,
            tabla=tabla,
            usuario=usuario,
            factura=factura,
            desde=desde,
            hasta=hasta,
        )
    except registro_actividad.FiltroQueNoCuadra as e:
        raise HTTPException(status_code=422, detail=str(e))


def _anotar_la_descarga(db: Session, quien: UsuarioRecord, que: str, detalle: str) -> None:
    """Bajar el registro también es algo que alguien hizo: queda anotado."""
    AuditRepository(db).registrar(
        usuario_email=quien.email,
        usuario_rol=quien.rol,
        accion="DESCARGAR_REGISTRO",
        tabla="audit_log",
        campo=que,
        detalle=detalle,
    )


@router.get("/", response_model=PaginaDelRegistro)
def listar_audit_log(
    page: int = Query(1, ge=1),
    per_page: int = Query(
        registro_actividad.POR_PAGINA, ge=1, le=registro_actividad.POR_PAGINA_MAXIMO
    ),
    clase: Optional[str] = Query(
        None, description="cambios, consultas, constancias, robots o todo"
    ),
    accion: Optional[str] = None,
    tabla: Optional[str] = None,
    usuario: Optional[str] = Query(None, description="Una parte del nombre o del correo"),
    usuario_email: Optional[str] = Query(None, description="Nombre de antes de «usuario»"),
    factura: Optional[str] = None,
    desde: Optional[str] = Query(None, description="AAAA-MM-DD, día de Bogotá"),
    hasta: Optional[str] = Query(None, description="AAAA-MM-DD, día de Bogotá (incluido)"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    f = _filtros(clase, accion, tabla, usuario or usuario_email, factura, desde, hasta)
    return registro_actividad.pagina(db, f, page=page, per_page=per_page)


@router.get("/filtros", response_model=LoQueHayEnElRegistro)
def filtros_del_registro(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Lo que la pantalla ofrece en sus listas: lo que de verdad hay anotado,
    con su nombre en claro y cuántos renglones tiene."""
    return registro_actividad.lo_que_hay(db)


@router.get("/glosa/{glosa_id}")
def historial_cambios_glosa(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    # 12-11-2026: lo de las glosas se anota como «glosas» o como «historial»;
    # mirando solo el primero se perdía la mayor parte.
    logs = (
        db.query(AuditLogRecord)
        .filter(
            AuditLogRecord.tabla.in_(registro_actividad.TABLAS_DE_GLOSAS),
            AuditLogRecord.registro_id == glosa_id,
        )
        .order_by(AuditLogRecord.timestamp.desc(), AuditLogRecord.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "usuario_email": r.usuario_email,
            "accion": r.accion,
            "campo": r.campo,
            "valor_anterior": r.valor_anterior,
            "valor_nuevo": r.valor_nuevo,
            "detalle": r.detalle,
        }
        for r in logs
    ]


@router.get("/facetas")
def facetas_audit_log(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R87 P2: facetas únicas del audit log para construir filtros UI.

    Devuelve los valores DISTINCT no-nulos de accion, tabla y
    usuario_email. Útil para que el frontend renderice <select>
    poblados con valores reales en lugar de inputs libres.

    No filtra por fecha — refleja el universo histórico para evitar
    que el dropdown se "encoja" si no hay eventos recientes con cierto
    valor.
    """
    from app.models.db import AuditLogRecord

    def _distinct(col):
        rows = db.query(col).filter(col.isnot(None)).distinct().order_by(col.asc()).all()
        return [r[0] for r in rows if r[0]]

    return {
        "acciones": _distinct(AuditLogRecord.accion),
        "tablas": _distinct(AuditLogRecord.tabla),
        "usuarios": _distinct(AuditLogRecord.usuario_email),
        "roles": _distinct(AuditLogRecord.usuario_rol),
    }


@router.get("/heatmap-actividad")
def audit_heatmap_actividad(
    dias: int = 30,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R159 P1: heatmap día×hora del audit log.

    Diferente a /glosas/stats/heatmap-actividad (creación de
    glosas): aquí TODA la actividad del audit log para detectar
    patrones de uso del sistema:
      - "Pico los lunes 9-11am"
      - "Actividad fuera de horario sospechosa"

    Devuelve matriz 7×24 (día×hora):
      - dia (0=Lunes ... 6=Domingo)
      - hora (0-23)
      - count

    Solo filas con count>0 (evita inflar payload).

    Solo COORDINADOR/ADMIN.
    """
    from datetime import timedelta, timezone

    from app.core.tz import ahora_utc
    from app.models.db import AuditLogRecord

    desde = ahora_utc() - timedelta(days=int(dias))
    eventos = db.query(AuditLogRecord).filter(AuditLogRecord.timestamp >= desde).all()

    matriz: dict[tuple[int, int], int] = {}
    for e in eventos:
        ts = e.timestamp
        if ts and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if not ts:
            continue
        key = (ts.weekday(), ts.hour)
        matriz[key] = matriz.get(key, 0) + 1

    DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    items = []
    for (dia_idx, hora), count in matriz.items():
        items.append(
            {
                "dia_semana": dia_idx,
                "dia_nombre": DIAS[dia_idx],
                "hora": hora,
                "count": count,
            }
        )
    items.sort(key=lambda x: (x["dia_semana"], x["hora"]))

    return {
        "ventana_dias": int(dias),
        "total_eventos": len(eventos),
        "items": items,
    }


@router.get("/distribucion-tablas")
def audit_distribucion_tablas(
    dias: int = 30,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R155 P1: distribución de tablas afectadas en audit log.

    Complementa /distribucion-acciones (qué se hace) con
    /distribucion-tablas (a qué se le hace):
      "70% glosas, 20% usuarios, 10% contratos"

    Útil para identificar dónde se concentra la actividad
    operacional y planear índices/particiones.

    Solo COORDINADOR/ADMIN.
    """
    from datetime import timedelta

    from app.core.tz import ahora_utc
    from app.models.db import AuditLogRecord

    desde = ahora_utc() - timedelta(days=int(dias))
    eventos = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.timestamp >= desde)
        .filter(AuditLogRecord.tabla.isnot(None))
        .all()
    )

    por_tabla: dict[str, int] = {}
    for e in eventos:
        por_tabla[e.tabla] = por_tabla.get(e.tabla, 0) + 1

    total = len(eventos)
    items = []
    for tabla, count in por_tabla.items():
        pct = round(100 * count / total, 2) if total else 0.0
        items.append(
            {
                "tabla": tabla,
                "count": count,
                "pct": pct,
            }
        )
    items.sort(key=lambda x: x["count"], reverse=True)

    return {
        "ventana_dias": int(dias),
        "total_eventos": total,
        "total_tablas_afectadas": len(items),
        "items": items,
    }


@router.get("/distribucion-acciones")
def audit_distribucion_acciones(
    dias: int = 30,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R154 P1: distribución de tipos de acción en el audit log.

    Diferente a /audit/stats (top usuarios/acciones/tablas):
    aquí solo la distribución porcentual de las acciones para
    un análisis rápido del tipo de actividad:

      "60% UPDATE, 20% LOGIN, 10% CREATE, ..."

    Útil para:
      - Detectar patrones (¿demasiados DELETE?)
      - Reportes de actividad

    Solo COORDINADOR/ADMIN.
    """
    from datetime import timedelta

    from app.core.tz import ahora_utc
    from app.models.db import AuditLogRecord

    desde = ahora_utc() - timedelta(days=int(dias))
    eventos = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.timestamp >= desde)
        .filter(AuditLogRecord.accion.isnot(None))
        .all()
    )

    por_accion: dict[str, int] = {}
    for e in eventos:
        por_accion[e.accion] = por_accion.get(e.accion, 0) + 1

    total = len(eventos)
    items = []
    for accion, count in por_accion.items():
        pct = round(100 * count / total, 2) if total else 0.0
        items.append(
            {
                "accion": accion,
                "count": count,
                "pct": pct,
            }
        )
    items.sort(key=lambda x: x["count"], reverse=True)

    return {
        "ventana_dias": int(dias),
        "total_eventos": total,
        "total_acciones_unicas": len(items),
        "items": items,
    }


@router.get("/stats")
def stats_audit_log(
    dias: int = Query(30, ge=1, le=365, description="Ventana en días"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R87 P1: resumen agregado del audit log para dashboards.

    Devuelve:
      - total_eventos en la ventana
      - top_10_usuarios por cantidad de eventos
      - top_10_acciones más comunes
      - top_10_tablas más afectadas
      - eventos_por_dia (últimos N días)

    Útil para que el coordinador identifique de un vistazo qué
    está pasando en el sistema sin tener que paginar audit log.
    """
    from datetime import timedelta

    from sqlalchemy import func as sa_func

    from app.core.tz import ahora_utc
    from app.models.db import AuditLogRecord

    corte = ahora_utc() - timedelta(days=int(dias))
    base = db.query(AuditLogRecord).filter(AuditLogRecord.timestamp >= corte)

    total = base.count()

    top_usuarios = (
        db.query(
            AuditLogRecord.usuario_email,
            sa_func.count(AuditLogRecord.id).label("n"),
        )
        .filter(AuditLogRecord.timestamp >= corte)
        .filter(AuditLogRecord.usuario_email.isnot(None))
        .group_by(AuditLogRecord.usuario_email)
        .order_by(sa_func.count(AuditLogRecord.id).desc())
        .limit(10)
        .all()
    )

    top_acciones = (
        db.query(
            AuditLogRecord.accion,
            sa_func.count(AuditLogRecord.id).label("n"),
        )
        .filter(AuditLogRecord.timestamp >= corte)
        .filter(AuditLogRecord.accion.isnot(None))
        .group_by(AuditLogRecord.accion)
        .order_by(sa_func.count(AuditLogRecord.id).desc())
        .limit(10)
        .all()
    )

    top_tablas = (
        db.query(
            AuditLogRecord.tabla,
            sa_func.count(AuditLogRecord.id).label("n"),
        )
        .filter(AuditLogRecord.timestamp >= corte)
        .filter(AuditLogRecord.tabla.isnot(None))
        .group_by(AuditLogRecord.tabla)
        .order_by(sa_func.count(AuditLogRecord.id).desc())
        .limit(10)
        .all()
    )

    # Distribución por día — agrupando en Python para portabilidad
    # SQLite/PostgreSQL (date() funciona distinto en cada motor).
    eventos_por_dia: dict[str, int] = {}
    for r in base.all():
        if r.timestamp:
            k = r.timestamp.date().isoformat()
            eventos_por_dia[k] = eventos_por_dia.get(k, 0) + 1

    return {
        "ventana_dias": int(dias),
        "total_eventos": total,
        "top_10_usuarios": [{"usuario": u, "eventos": n} for u, n in top_usuarios],
        "top_10_acciones": [{"accion": a, "eventos": n} for a, n in top_acciones],
        "top_10_tablas": [{"tabla": t, "eventos": n} for t, n in top_tablas],
        "eventos_por_dia": [{"fecha": k, "eventos": v} for k, v in sorted(eventos_por_dia.items())],
    }


@router.get("/export.xlsx", dependencies=[Depends(tope_por_minuto("10/minute"))])
def exportar_audit_excel(
    clase: Optional[str] = None,
    accion: Optional[str] = None,
    tabla: Optional[str] = None,
    usuario: Optional[str] = None,
    factura: Optional[str] = None,
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Lo que está en pantalla, en Excel (12-11-2026).

    Mismos filtros de la lista. Si hay más renglones que el tope, el archivo
    lleva los más nuevos y lo dice arriba; los encabezados `X-Renglones` y
    `X-Total` le dejan a la pantalla avisarlo también.
    """
    from fastapi.responses import Response

    f = _filtros(clase, accion, tabla, usuario, factura, desde, hasta)
    contenido, van, total = registro_actividad.a_excel(db, f, quien=current_user.email)
    _anotar_la_descarga(
        db, current_user, "Excel", f"{van} de {total} renglones. Filtros: {f.en_palabras()}"
    )
    nombre = registro_actividad.nombre_del_archivo("xlsx")
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "X-Renglones": str(van),
            "X-Total": str(total),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Renglones, X-Total",
        },
    )


@router.get("/export.csv", dependencies=[Depends(tope_por_minuto("10/minute"))])
def exportar_audit_csv(
    desde: Optional[str] = Query(None, description="ISO date YYYY-MM-DD"),
    hasta: Optional[str] = Query(None, description="ISO date YYYY-MM-DD"),
    accion: Optional[str] = None,
    tabla: Optional[str] = None,
    usuario: Optional[str] = None,
    clase: Optional[str] = None,
    factura: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """R62 P1: descarga el audit log como CSV con filtros opcionales.

    12-11-2026: filtra con la misma regla de la lista. Antes buscaba la acción
    y el usuario «que contengan», y la pantalla, «que sean iguales»: con el
    mismo filtro la pantalla decía «Sin registros» y el archivo traía 20
    renglones. La pantalla ya no usa esta ruta (descarga en Excel); se deja
    para quien la llame directo, con las mismas columnas de siempre.
    """
    import csv
    import io

    from fastapi.responses import StreamingResponse

    f = _filtros(clase, accion, tabla, usuario, factura, desde, hasta)
    q = registro_actividad.consulta(db, f)
    total = q.count()
    # Hard-cap: más que eso debería ir por extracción directa de BD.
    filas = (
        q.order_by(AuditLogRecord.timestamp.desc(), AuditLogRecord.id.desc())
        .limit(registro_actividad.TOPE_DE_DESCARGA)
        .all()
    )
    _anotar_la_descarga(
        db, current_user, "CSV", f"{len(filas)} de {total} renglones. Filtros: {f.en_palabras()}"
    )

    def _generar_csv():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "id",
                "timestamp",
                "usuario_email",
                "usuario_rol",
                "accion",
                "tabla",
                "registro_id",
                "campo",
                "valor_anterior",
                "valor_nuevo",
                "detalle",
                "ip",
            ]
        )
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        for r in filas:
            writer.writerow(
                [
                    r.id,
                    r.timestamp.isoformat() if r.timestamp else "",
                    r.usuario_email or "",
                    r.usuario_rol or "",
                    r.accion or "",
                    r.tabla or "",
                    r.registro_id if r.registro_id is not None else "",
                    r.campo or "",
                    (r.valor_anterior or "")[:1000],
                    (r.valor_nuevo or "")[:1000],
                    (r.detalle or "")[:1000],
                    r.ip or "",
                ]
            )
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return StreamingResponse(
        _generar_csv(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{registro_actividad.nombre_del_archivo("csv")}"',
            "X-Renglones": str(len(filas)),
            "X-Total": str(total),
        },
    )
