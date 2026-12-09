import bcrypt as _bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import UsuarioRecord
from app.core.config import get_settings


def get_password_hash(password: str) -> str:
    return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def _usuario_por_correo(db: Session, email: str) -> Optional[UsuarioRecord]:
    """Busca la cuenta por correo, sin que las mayúsculas decidan.

    17-09-2026. Yesid intentó entrar y el motor contestó «Email o contraseña
    incorrectos». La contraseña no tenía nada malo: la comparación del correo
    era **letra por letra**, y un correo guardado como «GlosasHUS09@…» no
    entraba escribiéndolo en minúsculas. El mensaje mandaba a buscar el
    problema donde no estaba.

    Un correo no distingue mayúsculas —ni el servidor de correo ni nadie— así
    que el motor tampoco debe hacerlo. Pero la columna es UNIQUE en SQLite, que
    sí distingue: pueden convivir «A@x.com» y «a@x.com». Por eso primero se
    intenta la coincidencia exacta, que es la de siempre, y sólo si no hay se
    busca sin mayúsculas — **y únicamente si el resultado es uno solo**. Con
    dos candidatas no se elige: eso sería dejar entrar a una cuenta por el
    correo de otra.
    """
    limpio = (email or "").strip()
    if not limpio:
        return None
    exacto = db.query(UsuarioRecord).filter(UsuarioRecord.email == limpio).first()
    if exacto:
        return exacto
    candidatos = (
        db.query(UsuarioRecord)
        .filter(func.lower(UsuarioRecord.email) == limpio.lower())
        .limit(2)
        .all()
    )
    return candidatos[0] if len(candidatos) == 1 else None


def authenticate_user(db: Session, email: str, password: str) -> Optional[UsuarioRecord]:
    user = _usuario_por_correo(db, email)
    if not user or not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    cfg = get_settings()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=cfg.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, cfg.secret_key, algorithm=cfg.algorithm)


# ── Cerrar sesión de verdad (07-12-2026, Fase 3.3 de la auditoría de Yesid) ────
#
# La auditoría: «no hay logout del lado del servidor: el token sigue sirviendo hasta que
# vence», y al cambiar la clave «nada lo mira al validar el token». El token de entrada
# lleva la vuelta de sesiones de la cuenta (`ses`); cerrar sesión o cambiar la clave la
# sube, y desde ese momento los tokens anteriores ya no sirven, en ningún equipo.
#
# Lo que NO toca, a propósito:
# - la duración de la sesión (480 minutos): la decide Yesid (P-311, punto 3);
# - las llaves de integración de los programas: desde el 09-12-2026 (P-199) ya no se
#   emiten ni sirven (`token_sigue_vigente`);
# - los tokens de antes de este cambio, que tampoco llevan `ses`: siguen sirviendo hasta
#   que venzan (8 horas como mucho), para que nadie quede por fuera el día que se
#   despliega.

#: La llave del token con la vuelta de sesiones de la cuenta.
LLAVE_DE_LA_SESION = "ses"
#: La que marca una llave de integración (un programa, no una persona).
TIPO_INTEGRACION = "integracion"


def vuelta_de_sesion(usuario) -> int:
    """La vuelta de sesiones de la cuenta (0 si nunca ha cerrado sesión)."""
    try:
        return int(getattr(usuario, "version_de_sesion", 0) or 0)
    except (TypeError, ValueError):
        return 0


def datos_del_token_de_sesion(usuario) -> dict:
    """Lo que lleva el token de una persona que entra: su correo y la vuelta de sus
    sesiones."""
    return {"sub": usuario.email, LLAVE_DE_LA_SESION: vuelta_de_sesion(usuario)}


def token_sigue_vigente(datos: dict, usuario) -> bool:
    """Si el token no se anuló al cerrar sesión o cambiar la clave.

    Un token sin `ses` (uno de antes del 07-12-2026) no se mira aquí: lo cuidan su
    vencimiento y que la cuenta siga activa.

    09-12-2026 (P-199, punto 4; G-73): una llave de integración (`tipo` «integracion», de
    hasta 730 días y sin clave) ya no entra. Yesid: «quite el escritorio remoto y la llave
    de larga duración». Ya no se emiten, y las que se hayan dado dejan de servir."""
    if (datos or {}).get("tipo") == TIPO_INTEGRACION:
        return False
    ses = (datos or {}).get(LLAVE_DE_LA_SESION)
    if ses is None:
        return True
    try:
        return int(ses) == vuelta_de_sesion(usuario)
    except (TypeError, ValueError):
        return False


def cerrar_las_sesiones(usuario) -> None:
    """Anula todos los tokens de entrada de la cuenta: sube la vuelta. Quien llama
    guarda el cambio en la base."""
    usuario.version_de_sesion = vuelta_de_sesion(usuario) + 1
