"""Las cuentas de quienes usan el motor: sus reglas, en un solo sitio (12-11-2026).

Prueba y error de «Configuración», puntos 1, 3, 9 y 10
(`bitacora/2026-11-11_1708_prueba-y-error-de-configuracion.md`). Lo que se vio:

- **Una cuenta del equipo que se borraba volvía sola**, activa y con una clave
  que se deducía del correo: el arranque creaba las que no encontrara.
- **Borrar una cuenta, o cambiarle el correo, dejaba sus glosas sin dueño.** Con
  949 glosas (486 sin contestar), la pantalla solo preguntaba «¿Eliminar
  usuario…?».
- **Dos reglas de clave:** 6 letras si la ponía administración, 8 con letra y
  número si la cambiaba la persona. «a@b» pasaba por correo.
- **Las vacaciones** se podían delegar en el usuario de solo consulta, y
  aceptaban un rango que ya había pasado.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».

Los routers reciben, validan y responden; lo que se decide está aquí.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    AuditLogRecord,
    GlosaRecord,
    UsuarioRecord,
)

LARGO_MAXIMO_DEL_NOMBRE = 120
LARGO_MAXIMO_DEL_CORREO = 200
LARGO_MINIMO_DE_LA_CLAVE = 8
#: Hasta cuántos días adelante se pueden anotar unas vacaciones.
DIAS_MAXIMOS_DE_VACACIONES = 90

ROLES = (ROL_SUPER_ADMIN, ROL_COORDINADOR, ROL_AUDITOR, ROL_VIEWER)
#: Como los llama el menú. La pantalla escoge de esta lista; nadie los escribe.
NOMBRE_DEL_ROL = {
    ROL_AUDITOR: "Gestor",
    ROL_COORDINADOR: "Coordinación",
    ROL_SUPER_ADMIN: "Administración",
    ROL_VIEWER: "Consulta",
}

# Claves que cualquiera probaría primero.
CLAVES_QUE_NO = frozenset(
    {
        "admin",
        "admin123",
        "password",
        "123456",
        "hus2026",
        "12345678",
        "qwerty",
        "abc123",
        "contraseña",
    }
)

_CORREO = re.compile(r"^[a-z0-9][a-z0-9._%+\-]*@[a-z0-9][a-z0-9\-]*(\.[a-z0-9\-]+)+$")


class NoSePuede(ValueError):
    """Lo que se pidió no se puede; el mensaje va tal cual a la pantalla."""


# ── Las reglas de los datos ─────────────────────────────────────────────────


def lo_que_le_falta_a_la_clave(clave: Optional[str]) -> Optional[str]:
    """Por qué no sirve esa clave, o None si sirve. Una sola regla: la misma
    para la que pone administración y para la que escoge la persona."""
    clave = clave or ""
    if len(clave) < LARGO_MINIMO_DE_LA_CLAVE:
        return f"La clave debe tener al menos {LARGO_MINIMO_DE_LA_CLAVE} letras o números."
    if clave.lower() in CLAVES_QUE_NO:
        return "Esa clave es de las primeras que cualquiera probaría. Escoja otra."
    if not (any(c.isalpha() for c in clave) and any(c.isdigit() for c in clave)):
        return "La clave debe llevar al menos una letra y un número."
    return None


def correo_en_regla(correo: Optional[str]) -> str:
    """El correo en minúsculas y sin espacios a los lados, o `NoSePuede`."""
    limpio = (correo or "").strip().lower()
    if not limpio:
        raise NoSePuede("Falta el correo.")
    if len(limpio) > LARGO_MAXIMO_DEL_CORREO or not _CORREO.match(limpio):
        raise NoSePuede(
            "Ese correo no tiene forma de correo. Revíselo: va sin espacios, con una "
            "arroba y con el dominio completo (por ejemplo, nombre@hus.gov.co)."
        )
    return limpio


def nombre_en_regla(nombre: Optional[str]) -> str:
    limpio = re.sub(r"\s+", " ", nombre or "").strip()
    if not limpio:
        raise NoSePuede("Falta el nombre.")
    if len(limpio) > LARGO_MAXIMO_DEL_NOMBRE:
        raise NoSePuede(
            f"El nombre es muy largo: tiene {len(limpio)} letras y caben {LARGO_MAXIMO_DEL_NOMBRE}."
        )
    return limpio


def rol_en_regla(rol: Optional[str]) -> str:
    limpio = (rol or "").strip().upper()
    if limpio not in ROLES:
        raise NoSePuede(
            "Ese rol no existe. Los roles son: " + ", ".join(NOMBRE_DEL_ROL.values()) + "."
        )
    return limpio


def clave_al_azar() -> str:
    """Una clave que nadie conoce ni puede deducir. Sirve para que la cuenta
    exista sin que nadie pueda entrar: administración le pone una desde la
    pantalla y la persona la cambia al entrar."""
    return secrets.token_urlsafe(24)


# ── La siembra de las cuentas del equipo al arrancar ────────────────────────


def se_siembra(*, la_base_es_nueva: bool, forzado: bool) -> bool:
    """¿El arranque crea una cuenta del equipo que no está en la base?

    Solo cuando la base se acaba de crear, o con `FORCE_RESEED_USERS=1`. Antes
    las creaba siempre que faltaran: una cuenta que alguien borraba, o a la que
    le cambiaban el correo, reaparecía en el siguiente reinicio (en el PC, con
    cada actualización). Pasó con una cuenta real el 26-08-2026.
    """
    return bool(la_base_es_nueva or forzado)


# ── Las glosas de una cuenta ────────────────────────────────────────────────


def _de_la_cuenta(db: Session, usuario: UsuarioRecord):
    """Las glosas de esa persona, con la regla de «Por gestor» de Informes."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import informe_gestion as gestion

    clave = (usuario.email or "").strip().lower()
    return db.query(GlosaRecord).filter(
        _NO_OCULTA_POR_DUPLICADA, gestion._Personas(db).condicion(clave)
    )


def glosas_de(db: Session, usuario: UsuarioRecord) -> dict:
    """Cuántas glosas tiene a su nombre y cuántas le faltan por contestar."""
    from app.services import informe_gestion as gestion

    todas = _de_la_cuenta(db, usuario)
    total = todas.count()
    sin, valor = (
        todas.filter(gestion.sin_contestar())
        .with_entities(
            func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0)
        )
        .order_by(None)
        .one()
    )
    return {
        "total": int(total or 0),
        "sin_contestar": int(sin or 0),
        "valor_sin_contestar": float(valor or 0),
    }


def mover_el_correo(db: Session, viejo: str, nuevo: str) -> dict:
    """Al cambiarle el correo a una cuenta, lo que estaba a nombre del correo
    viejo pasa al nuevo: sus glosas y las vacaciones que otros le delegaron.

    No confirma: lo guarda quien llama, junto con el cambio de la cuenta.
    """
    viejo, nuevo = (viejo or "").strip().lower(), (nuevo or "").strip().lower()
    if not viejo or not nuevo or viejo == nuevo:
        return {"glosas": 0, "delegaciones": 0}
    por_correo = (
        db.query(GlosaRecord)
        .filter(func.lower(func.trim(GlosaRecord.auditor_email)) == viejo)
        .update({GlosaRecord.auditor_email: nuevo}, synchronize_session=False)
    )
    # Las asignaciones del motor dejan el correo también en `gestor_nombre`.
    db.query(GlosaRecord).filter(func.lower(func.trim(GlosaRecord.gestor_nombre)) == viejo).update(
        {GlosaRecord.gestor_nombre: nuevo}, synchronize_session=False
    )
    delegaciones = (
        db.query(UsuarioRecord)
        .filter(func.lower(func.trim(UsuarioRecord.delega_a_email)) == viejo)
        .update({UsuarioRecord.delega_a_email: nuevo}, synchronize_session=False)
    )
    return {"glosas": int(por_correo or 0), "delegaciones": int(delegaciones or 0)}


# ── Desactivar y activar ────────────────────────────────────────────────────


def _queda_otro_administrador(db: Session, sin_contar: int) -> bool:
    return (
        db.query(UsuarioRecord)
        .filter(
            UsuarioRecord.rol == ROL_SUPER_ADMIN,
            UsuarioRecord.activo == 1,
            UsuarioRecord.id != sin_contar,
        )
        .count()
        > 0
    )


def desactivar(
    db: Session, quien: UsuarioRecord, usuario: UsuarioRecord, *, pasar_a: Optional[str] = None
) -> dict:
    """Deja la cuenta inactiva: no puede entrar, y no se borra.

    Es lo que hace la «X» de la pantalla desde el 12-11-2026. No se borra
    porque la cuenta es el dueño de sus glosas y de lo que quedó a su nombre en
    el registro de actividad. `pasar_a`: el correo de la cuenta activa que
    recibe las glosas que le faltan por contestar; sin él, se quedan a su nombre
    y la respuesta dice cuántas son.
    """
    from app.services import mando_ejecutivo

    if usuario.id == quien.id:
        raise NoSePuede("No puede desactivar su propia cuenta: quedaría por fuera del motor.")
    es_administracion = (usuario.rol or "").upper() == ROL_SUPER_ADMIN
    if es_administracion and (quien.rol or "").upper() != ROL_SUPER_ADMIN:
        raise NoSePuede("Una cuenta de administración solo la desactiva administración.")
    if es_administracion and not _queda_otro_administrador(db, usuario.id):
        raise NoSePuede(
            "Es la única cuenta de administración activa. Déle ese rol a otra cuenta antes "
            "de desactivarla."
        )

    pasadas = 0
    destino = (pasar_a or "").strip().lower()
    if destino:
        if destino == (usuario.email or "").strip().lower():
            raise NoSePuede("Las glosas no se le pueden pasar a la misma cuenta que se desactiva.")
        # De a tandas (el tope de «Pasar a otro»), hasta que no quede ninguna.
        for _ in range(200):
            try:
                tanda = mando_ejecutivo.pasar_de_gestor(
                    db,
                    quien,
                    origen=usuario.email,
                    destino=destino,
                    solo_sin_contestar=True,
                    limite=mando_ejecutivo.TOPE_POR_VEZ,
                )
            except mando_ejecutivo.SinCuentaParaRecibir:
                raise NoSePuede(
                    "No hay una cuenta activa con ese correo para recibir las glosas. "
                    "No se cambió nada."
                ) from None
            except mando_ejecutivo.NoSePuedePasar as e:
                raise NoSePuede(str(e)) from None
            pasadas += int(tanda["actualizadas"])
            if not tanda["quedan"] or not tanda["actualizadas"]:
                break

    estaba = usuario.activo
    usuario.activo = 0
    db.add(
        AuditLogRecord(
            usuario_email=quien.email,
            usuario_rol=quien.rol,
            accion="ACTUALIZAR",
            tabla="usuarios",
            registro_id=usuario.id,
            campo="activo",
            valor_anterior=str(estaba),
            valor_nuevo="0",
            detalle=(
                f"Usuario desactivado: {usuario.email}"
                + (f" · {pasadas} glosa(s) sin contestar pasaron a {destino}" if destino else "")
            )[:500],
        )
    )
    db.commit()
    quedan = glosas_de(db, usuario)
    return {
        "activo": 0,
        "pasadas": pasadas,
        "pasadas_a": destino or None,
        "le_quedan": quedan["total"],
        "le_quedan_sin_contestar": quedan["sin_contestar"],
    }


def activar(db: Session, quien: UsuarioRecord, usuario: UsuarioRecord) -> dict:
    """Vuelve a dejar entrar a la cuenta."""
    es_administracion = (usuario.rol or "").upper() == ROL_SUPER_ADMIN
    if es_administracion and (quien.rol or "").upper() != ROL_SUPER_ADMIN:
        raise NoSePuede("Una cuenta de administración solo la activa administración.")
    estaba = usuario.activo
    usuario.activo = 1
    db.add(
        AuditLogRecord(
            usuario_email=quien.email,
            usuario_rol=quien.rol,
            accion="ACTUALIZAR",
            tabla="usuarios",
            registro_id=usuario.id,
            campo="activo",
            valor_anterior=str(estaba),
            valor_nuevo="1",
            detalle=f"Usuario activado: {usuario.email}",
        )
    )
    db.commit()
    return {"activo": 1}


# ── Las vacaciones ──────────────────────────────────────────────────────────


def _a_momento(texto: Optional[str], cual: str) -> datetime:
    limpio = (texto or "").strip()
    if not limpio:
        raise NoSePuede("Faltan las dos fechas: desde cuándo y hasta cuándo.")
    if "T" not in limpio and len(limpio) == 10:
        limpio += "T00:00:00"
    try:
        momento = datetime.fromisoformat(limpio.replace("Z", "+00:00"))
    except ValueError:
        raise NoSePuede(f"La fecha de «{cual}» no se entiende. Escójala del calendario.") from None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def vacaciones_en_regla(
    db: Session,
    usuario: UsuarioRecord,
    *,
    desde: Optional[str],
    hasta: Optional[str],
    delega_a: Optional[str],
    ahora: Optional[datetime] = None,
) -> tuple[datetime, datetime, Optional[str]]:
    """(desde, hasta, correo de quien recibe) ya revisados, o `NoSePuede`.

    Quien recibe tiene que ser un gestor activo: es a quien el motor le
    asignará las glosas mientras dure la ausencia. Antes se aceptaba cualquier
    cuenta activa, también la de solo consulta, que no puede contestar ninguna.
    """
    ahora = ahora or datetime.now(timezone.utc)
    inicio, fin = _a_momento(desde, "Desde"), _a_momento(hasta, "Hasta")
    if inicio >= fin:
        raise NoSePuede("La fecha «Desde» tiene que ser anterior a la fecha «Hasta».")
    if fin.date() < ahora.date():
        raise NoSePuede("Ese periodo ya pasó. Las vacaciones se anotan desde hoy en adelante.")
    if fin > ahora + timedelta(days=DIAS_MAXIMOS_DE_VACACIONES):
        raise NoSePuede(
            f"La fecha «Hasta» no puede pasar de {DIAS_MAXIMOS_DE_VACACIONES} días desde hoy."
        )
    recibe = (delega_a or "").strip().lower()
    if not recibe:
        return inicio, fin, None
    if recibe == (usuario.email or "").strip().lower():
        raise NoSePuede("No puede delegar sus glosas en usted mismo.")
    cuenta = (
        db.query(UsuarioRecord).filter(func.lower(func.trim(UsuarioRecord.email)) == recibe).first()
    )
    if cuenta is None or not (cuenta.activo or 0):
        raise NoSePuede(f"No hay una cuenta activa con el correo {recibe}.")
    if (cuenta.rol or "").upper() != ROL_AUDITOR:
        raise NoSePuede(
            f"{recibe} no es una cuenta de gestor: no puede contestar glosas. Delegue en "
            "un gestor activo."
        )
    return inicio, fin, recibe
