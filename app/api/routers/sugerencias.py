"""R369: feedback in-app — gestores reportan bugs, ideas, mejoras.

POST /sugerencias                — crear (cualquier usuario autenticado)
GET  /sugerencias/yo             — listar las propias
GET  /admin/sugerencias          — listar todas (admin) con filtros
PUT  /admin/sugerencias/{id}     — triagear (cambiar estado, nota)
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_admin, get_usuario_actual
from app.database import get_db
from app.models.db import SugerenciaRecord, UsuarioRecord
from app.services import buzon

router = APIRouter(tags=["sugerencias"])

TIPOS_VALIDOS = {"BUG", "IDEA", "MEJORA", "OTRO"}
# 06-11-2026: el buzón también guarda lo que reportan los bots (tipo INCIDENCIA,
# app/services/buzon.py) y su verificación. Una persona no crea INCIDENCIA por
# aquí; solo se filtra y se triagea.
TIPOS_FILTRABLES = TIPOS_VALIDOS | {"INCIDENCIA"}
ESTADOS_VALIDOS = {"ABIERTA", "EN_REVISION", "RESUELTA", "DESCARTADA", "VERIFICADA"}


#: Lo más largo que puede ser la descripción de un reporte. Hasta el 13-11-2026
#: no tenía tope: pasó una de 300.000 letras y la pantalla la pintaba entera.
LARGO_DE_LA_DESCRIPCION = 5000


class SugerenciaIn(BaseModel):
    tipo: str = Field(..., description="BUG | IDEA | MEJORA | OTRO")
    titulo: str = Field(..., min_length=4, max_length=200)
    descripcion: str = Field(..., min_length=10, max_length=LARGO_DE_LA_DESCRIPCION)
    pagina: Optional[str] = Field(default=None, max_length=120)
    glosa_id: Optional[int] = None

    @field_validator("titulo", "descripcion", mode="before")
    @classmethod
    def _sin_espacios_de_los_bordes(cls, v):
        """El largo se mide sin los espacios: un título de solo espacios
        pasaba, y el reporte quedaba sin título (13-11-2026, PN-37)."""
        return v.strip() if isinstance(v, str) else v


class SugerenciaTriajeIn(BaseModel):
    estado: str = Field(..., description="ABIERTA|EN_REVISION|RESUELTA|DESCARTADA")
    nota_admin: Optional[str] = None


def _to_dict(s: SugerenciaRecord) -> dict:
    # 13-11-2026 (PN-37): las fechas van con su zona. Sin ella el navegador las
    # tomaba por hora local: un reporte de las 5:41 p. m. salía «10:41 p. m.».
    return {
        "id": s.id,
        "creado_en": buzon.para_la_pantalla(s.creado_en),
        "autor_email": s.autor_email,
        "autor_nombre": s.autor_nombre,
        "autor_rol": s.autor_rol,
        "tipo": s.tipo,
        "titulo": s.titulo,
        "descripcion": s.descripcion,
        "pagina": s.pagina,
        "glosa_id": s.glosa_id,
        "estado": s.estado,
        "resuelto_en": buzon.para_la_pantalla(s.resuelto_en),
        "resuelto_por": s.resuelto_por,
        "nota_admin": s.nota_admin,
        # 06-11-2026: lo que traen las incidencias de los bots (app/services/buzon.py).
        "origen": s.origen or "HUMANO",
        "categoria": s.categoria,
        "gravedad": s.gravedad,
        "ocurrencias": s.ocurrencias or 1,
    }


@router.post("/sugerencias", status_code=201)
def crear_sugerencia(
    body: SugerenciaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Cualquier usuario autenticado puede reportar."""
    tipo = body.tipo.upper()
    if tipo not in TIPOS_VALIDOS:
        raise HTTPException(400, f"tipo debe ser uno de {sorted(TIPOS_VALIDOS)}")

    s = SugerenciaRecord(
        autor_email=current_user.email,
        autor_nombre=current_user.nombre,
        autor_rol=current_user.rol,
        tipo=tipo,
        titulo=body.titulo.strip(),
        descripcion=body.descripcion.strip(),
        pagina=(body.pagina or None),
        glosa_id=body.glosa_id,
        estado="ABIERTA",
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return _to_dict(s)


class PasoDelSeguimiento(BaseModel):
    cuando: str
    que_paso: str
    quien: str
    nota: str


class MiReporte(BaseModel):
    """Un reporte, como lo ve quien lo hizo."""

    id: int
    creado_en: Optional[str] = None
    tipo: str
    titulo: str
    descripcion: str
    estado: str
    estado_en_claro: str
    #: Lo que le han contestado, renglón por renglón. Sin correos (RF-02).
    seguimiento: list[PasoDelSeguimiento]


class MisReportes(BaseModel):
    total: int
    items: list[MiReporte]


@router.get("/sugerencias/yo", response_model=MisReportes)
def listar_mis_sugerencias(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Los reportes de quien pregunta, con lo que les han contestado.

    13-11-2026 (PN-37): quien reportaba no volvía a saber nada. Esta ruta ya
    existía y ninguna pantalla la usaba; ahora la usa «Mis reportes», en la
    ventana del bombillo. El seguimiento va en claro y sin correos."""
    # Solo lo que reportó con el bombillo: los avisos de un bot quedan a nombre de
    # quien corrió el proceso, y esos no son «sus reportes».
    mios = (SugerenciaRecord.autor_email == current_user.email, buzon.DE_PERSONAS)
    total = db.query(func.count(SugerenciaRecord.id)).filter(*mios).scalar() or 0
    rows = (
        db.query(SugerenciaRecord)
        .filter(*mios)
        .order_by(SugerenciaRecord.creado_en.desc(), SugerenciaRecord.id.desc())
        .limit(max(1, min(int(limit), 200)))
        .all()
    )
    correos: set[str] = set()
    for s in rows:
        correos |= buzon.correos_del_seguimiento(s.nota_admin)
    nombres = (
        {
            str(correo).lower(): (nombre or "").strip()
            for correo, nombre in db.query(UsuarioRecord.email, UsuarioRecord.nombre).filter(
                func.lower(UsuarioRecord.email).in_(correos)
            )
        }
        if correos
        else {}
    )
    return {
        "total": int(total),
        "items": [
            {
                "id": s.id,
                "creado_en": buzon.para_la_pantalla(s.creado_en),
                "tipo": s.tipo,
                "titulo": s.titulo,
                "descripcion": s.descripcion,
                "estado": s.estado,
                "estado_en_claro": buzon.ESTADO_EN_CLARO.get(s.estado, s.estado),
                "seguimiento": buzon.seguimiento(s.nota_admin, nombres),
            }
            for s in rows
        ],
    }


@router.get("/admin/sugerencias")
def admin_listar_sugerencias(
    estado: Optional[str] = None,
    tipo: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_admin),
):
    """Lista global con filtros opcionales por estado/tipo. Solo SUPER_ADMIN."""
    q = db.query(SugerenciaRecord)
    if estado:
        e = estado.upper()
        if e in ESTADOS_VALIDOS:
            q = q.filter(SugerenciaRecord.estado == e)
    if tipo:
        t = tipo.upper()
        if t in TIPOS_FILTRABLES:
            q = q.filter(SugerenciaRecord.tipo == t)
    rows = q.order_by(SugerenciaRecord.creado_en.desc()).limit(int(limit)).all()

    # Resumen agregado para badges del UI
    total_abiertas = db.query(SugerenciaRecord).filter(SugerenciaRecord.estado == "ABIERTA").count()
    total_bugs = (
        db.query(SugerenciaRecord)
        .filter(SugerenciaRecord.tipo == "BUG")
        .filter(SugerenciaRecord.estado.in_(["ABIERTA", "EN_REVISION"]))
        .count()
    )

    return {
        "total": len(rows),
        "abiertas_global": total_abiertas,
        "bugs_pendientes": total_bugs,
        "items": [_to_dict(s) for s in rows],
    }


@router.get("/admin/sugerencias-resumen")
def admin_sugerencias_resumen(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_admin),
):
    """R376 P1: snapshot rápido del feedback del equipo.

    Single-call para landing del admin:
      - totales por estado
      - totales por tipo
      - top 5 reportadores recientes
      - 5 más recientes (top of feed)

    Solo SUPER_ADMIN.
    """
    rows = db.query(SugerenciaRecord).all()

    por_estado: dict[str, int] = {}
    por_tipo: dict[str, int] = {}
    por_autor: dict[str, int] = {}
    for s in rows:
        e = (s.estado or "ABIERTA").upper()
        t = (s.tipo or "OTRO").upper()
        por_estado[e] = por_estado.get(e, 0) + 1
        por_tipo[t] = por_tipo.get(t, 0) + 1
        a = s.autor_email or "anónimo"
        por_autor[a] = por_autor.get(a, 0) + 1

    top_autores = sorted(
        por_autor.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:5]

    recientes = (
        db.query(SugerenciaRecord).order_by(SugerenciaRecord.creado_en.desc()).limit(5).all()
    )

    return {
        "total": len(rows),
        "por_estado": por_estado,
        "por_tipo": por_tipo,
        "abiertas": por_estado.get("ABIERTA", 0),
        "bugs_pendientes": sum(
            1
            for s in rows
            if (s.tipo or "").upper() == "BUG"
            and (s.estado or "").upper() in ("ABIERTA", "EN_REVISION")
        ),
        "top_autores": [{"email": e, "count": n} for e, n in top_autores],
        "recientes": [_to_dict(s) for s in recientes],
    }


@router.put("/admin/sugerencias/{sugerencia_id}")
def admin_triagear_sugerencia(
    sugerencia_id: int,
    body: SugerenciaTriajeIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_admin),
):
    """Cambia el estado de un reporte. Solo administración.

    13-11-2026 (PN-37): pasa por la MISMA regla del Buzón
    (`buzon.cambiar_estado`): para resolver, descartar o verificar hay que
    escribir la nota. Antes esta ruta dejaba cerrar sin nota lo que el Buzón no
    deja, también los avisos de los bots, que son las mismas filas."""
    s = db.query(SugerenciaRecord).filter(SugerenciaRecord.id == sugerencia_id).first()
    if not s:
        raise HTTPException(404, "Ese reporte no existe.")

    estado_nuevo = (body.estado or "").upper()
    try:
        # La nota se SUMA al seguimiento, con quién y cuándo (10-11-2026).
        buzon.cambiar_estado(db, s, estado_nuevo, body.nota_admin, current_user.email)
    except buzon.CambioInvalido as e:
        raise HTTPException(400, str(e)) from e

    db.commit()
    db.refresh(s)
    return _to_dict(s)
