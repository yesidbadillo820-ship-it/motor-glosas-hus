"""«¿Olvidó su clave?» en la entrada (01-12-2026, PN-96).

Yesid, 01-12-2026, sobre la lista de lo que se le podría copiar a Medifolios,
cuyo punto 2 era «"¿Olvidó su clave?" en la entrada: hoy no está»: «sigue con
el 2».

En el motor las claves las pone administración con «Clave», en Usuarios
(PN-33), y el buzón del hospital es, por ahora, solo para la respuesta de la
glosa (PN-85: «por ahora solo nos vamos a enfocar en que envie la respuesta de
la glosa»). Por eso aquí no se manda un enlace por correo, como en Medifolios:

1. la persona escribe su correo en la entrada;
2. el motor anota el pedido en la cuenta (`clave_pedida_en`) y en «Auditoría»;
3. administración lo ve con una cifra roja en «Configuración» del menú y con
   «Pidió clave nueva» en la lista de Usuarios;
4. al ponerle la clave con «Clave», la página le pide cambiarla al entrar
   (`must_change_password`), y el pedido deja de estar pendiente. También si la
   persona se acuerda y la cambia ella misma.

Lo que se cuida:

- la respuesta es la misma exista o no el correo: por aquí nadie averigua qué
  correos tienen cuenta;
- solo cuentan las cuentas activas: una desactivada no se reactiva por aquí;
- el mismo pedido no se vuelve a anotar antes de 30 minutos (la cifra del menú
  no crece con cada clic), y la ruta tiene límite de intentos por IP;
- cada pedido queda en «Auditoría», con la IP desde donde se hizo.

La ruta es `POST /auth/olvide-mi-clave` (app/api/routers/auth_router.py). Lo
comprueba tests/test_api/test_olvide_mi_clave.py.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import UsuarioRecord
from app.repositories.audit_repository import AuditRepository

#: Lo que contesta la entrada, siempre igual.
RESPUESTA = (
    "Listo. Si el correo tiene una cuenta activa en el motor, administración ya tiene el aviso. "
    "Cuando le den la clave nueva, entre con ella: la página le pedirá cambiarla por una suya."
)
#: Lo que tiene que pasar para volver a anotar el pedido de la misma cuenta.
MINUTOS_ENTRE_PEDIDOS = 30


def _con_zona(fecha: datetime) -> datetime:
    """SQLite devuelve la fecha sin zona: se guardó en UTC."""
    return fecha if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)


def pedir_clave_nueva(
    db: Session, correo: str, ip: str = "", ahora: datetime | None = None
) -> bool:
    """Anota el pedido de una cuenta activa.

    Devuelve si quedó anotado; la ruta contesta lo mismo en los dos casos.
    """
    correo = (correo or "").strip().lower()
    if not correo or "@" not in correo or len(correo) > 200:
        return False
    usuario = db.query(UsuarioRecord).filter(func.lower(UsuarioRecord.email) == correo).first()
    if usuario is None or int(usuario.activo or 0) != 1:
        return False
    ahora = ahora or datetime.now(timezone.utc)
    antes = usuario.clave_pedida_en
    if antes is not None and ahora - _con_zona(antes) < timedelta(minutes=MINUTOS_ENTRE_PEDIDOS):
        return False
    usuario.clave_pedida_en = ahora
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion="PEDIR_CLAVE",
        tabla="usuarios",
        registro_id=usuario.id,
        campo="password",
        detalle="Pidió una clave nueva desde la entrada («¿Olvidó su clave?»)",
        ip=ip or None,
    )
    return True


def atendido(usuario: UsuarioRecord) -> None:
    """La clave ya se puso o se cambió: el pedido deja de estar pendiente.

    No guarda: lo hace la ruta que cambia la clave, en el mismo commit.
    """
    usuario.clave_pedida_en = None


def pendientes(db: Session) -> list[dict]:
    """Los pedidos sin atender de cuentas activas, del más viejo al más nuevo."""
    filas = (
        db.query(UsuarioRecord)
        .filter(UsuarioRecord.clave_pedida_en.isnot(None), UsuarioRecord.activo == 1)
        .order_by(UsuarioRecord.clave_pedida_en)
        .all()
    )
    return [
        {
            "id": u.id,
            "nombre": u.nombre or "",
            "email": u.email,
            "pedida_en": _con_zona(u.clave_pedida_en).isoformat(),
        }
        for u in filas
    ]


def fecha_del_pedido(usuario: UsuarioRecord) -> str | None:
    """La fecha del pedido pendiente, para la lista de Usuarios (o None)."""
    fecha = getattr(usuario, "clave_pedida_en", None)
    return _con_zona(fecha).isoformat() if fecha is not None else None
