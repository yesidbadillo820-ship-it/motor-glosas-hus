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
