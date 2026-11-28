from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.db import AuditLogRecord


def ip_de_quien_pide() -> Optional[str]:
    """La IP de la petición en curso, o nada si no hay petición (un robot, el
    mantenimiento de la noche). E00: «quién hizo qué» incluye «desde dónde»."""
    try:
        from app.core.logging_utils import client_ip_var

        return client_ip_var.get() or None
    except Exception:
        return None


class AuditRepository:
    def __init__(self, db: Session):
        self.db = db

    def registrar(
        self,
        usuario_email: str,
        usuario_rol: str,
        accion: str,
        tabla: str,
        registro_id: Optional[int] = None,
        campo: Optional[str] = None,
        valor_anterior: Optional[str] = None,
        valor_nuevo: Optional[str] = None,
        detalle: Optional[str] = None,
        ip: Optional[str] = None,
    ) -> AuditLogRecord:
        # E00: si quien llama no informa la IP (ninguno de los 68 sitios lo
        # hacía), se toma la del request en curso. Así "quién hizo qué"
        # incluye "desde dónde" sin tocar cada llamada.
        if not ip:
            ip = ip_de_quien_pide()
        try:
            log = AuditLogRecord(
                usuario_email=usuario_email,
                usuario_rol=usuario_rol,
                accion=accion,
                tabla=tabla,
                registro_id=registro_id,
                campo=campo,
                valor_anterior=str(valor_anterior)[:500] if valor_anterior else None,
                valor_nuevo=str(valor_nuevo)[:500] if valor_nuevo else None,
                detalle=str(detalle)[:1000] if detalle else None,
                ip=ip,
            )
            self.db.add(log)
            self.db.commit()
            return log
        except Exception as e:
            self.db.rollback()
            # 12-11-2026: si anotar fallaba, nadie se enteraba. No se detiene
            # lo que la persona estaba haciendo, pero queda dicho en el
            # registro del motor qué fue lo que no se pudo anotar.
            try:
                from app.core.logging_utils import logger

                logger.warning(
                    f"[REGISTRO] no se pudo anotar {accion} sobre {tabla} "
                    f"(registro {registro_id}) de {usuario_email}: {type(e).__name__}: {e}"
                )
            except Exception:
                pass  # adorno: si ni el registro de la consola funciona, no hay a quién decirle
            return None

    def listar(self, page=1, per_page=50, usuario_email=None, accion=None, tabla=None) -> dict:
        q = self.db.query(AuditLogRecord).order_by(desc(AuditLogRecord.timestamp))
        if usuario_email:
            q = q.filter(AuditLogRecord.usuario_email == usuario_email)
        if accion:
            q = q.filter(AuditLogRecord.accion == accion.upper())
        if tabla:
            q = q.filter(AuditLogRecord.tabla == tabla.lower())
        total = q.count()
        items = q.offset((page - 1) * per_page).limit(per_page).all()
        return {
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        }

    def por_registro(self, tabla: str, registro_id: int) -> list:
        return (
            self.db.query(AuditLogRecord)
            .filter(AuditLogRecord.tabla == tabla, AuditLogRecord.registro_id == registro_id)
            .order_by(desc(AuditLogRecord.timestamp))
            .all()
        )
