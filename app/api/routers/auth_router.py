from fastapi import APIRouter, Depends, Form, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import Optional
from app.core.rate_limit import get_client_ip

from app.core.logging_utils import logger
from app.database import get_db
from app.models.db import UsuarioRecord
from app.models.schemas import (
    CambiarPasswordRequest,
    PedidoDeClaveNueva,
    RespuestaPedidoDeClave,
    TokenResponse,
)
from app.services import clave_olvidada
from app.services.registro_actividad import ACCION_ENTRADA_FALLIDA, ACCION_ENTRO
from app.auth import (
    TIPO_INTEGRACION,
    _usuario_por_correo,
    authenticate_user,
    cerrar_las_sesiones,
    create_access_token,
    datos_del_token_de_sesion,
    get_password_hash,
    verify_password,
)
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.api.deps import get_usuario_actual, get_admin
from datetime import datetime as _dt

router = APIRouter(tags=["auth"])


def _anotar_la_entrada(
    db: Session, accion: str, cuenta: Optional[UsuarioRecord], detalle: str, ip: Optional[str]
) -> None:
    """P-198 (Yesid, 09-12-2026, G-73): «se anotan las entradas».

    Cada entrada al motor y cada intento que falla queda en el registro de actividad.
    Del intento con un correo que no es de ninguna cuenta no se guarda lo escrito:
    puede ser una clave puesta en la casilla del correo. Anotar nunca tumba la
    entrada: si no se pudo, se dice en el registro del motor y se sigue."""
    try:
        from app.repositories.audit_repository import AuditRepository

        AuditRepository(db).registrar(
            usuario_email=cuenta.email if cuenta else "(correo que no es de ninguna cuenta)",
            usuario_rol=(cuenta.rol or "") if cuenta else "",
            accion=accion,
            tabla="usuarios",
            registro_id=cuenta.id if cuenta else None,
            detalle=detalle or ("Intento fallido" if accion == ACCION_ENTRADA_FALLIDA else ""),
            ip=ip,
        )
    except Exception as e:  # noqa: BLE001 — entrar al motor no depende de anotarlo
        logger.warning(f"[AUTH] no se pudo anotar {accion} en el registro de actividad: {e}")


@router.post("/token", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    totp: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    cfg = get_settings()
    # IP del cliente para auditoría de seguridad. Se loguea en TODOS los
    # outcomes (éxito, password incorrecto, 2FA fallido) para detectar
    # patrones de brute-force en logs centralizados / Sentry.
    ip_cliente = get_client_ip(request)
    email_intento = (form_data.username or "").strip().lower()

    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        logger.warning(
            f"[AUTH-FAIL] Intento de login con credenciales inválidas | "
            f"email={email_intento!r} | ip={ip_cliente}"
        )
        cuenta = _usuario_por_correo(db, form_data.username) if email_intento else None
        _anotar_la_entrada(
            db,
            ACCION_ENTRADA_FALLIDA,
            cuenta,
            "La clave no es la de la cuenta" if cuenta else "El correo no es de ninguna cuenta",
            ip_cliente,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 2FA TOTP: si el usuario tiene activo el 2FA, exigir código válido
    if user.totp_activo and user.totp_secret:
        if not totp:
            logger.info(
                f"[AUTH-2FA] Solicitud 2FA pendiente | email={user.email} | ip={ip_cliente}"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="2FA requerido: envía el campo 'totp' con el código de 6 dígitos",
                headers={"X-2FA-Required": "true"},
            )
        import pyotp

        if not pyotp.TOTP(user.totp_secret).verify(totp.strip(), valid_window=1):
            logger.warning(
                f"[AUTH-2FA-FAIL] Código 2FA inválido | email={user.email} | ip={ip_cliente}"
            )
            _anotar_la_entrada(
                db,
                ACCION_ENTRADA_FALLIDA,
                user,
                "El código de la doble clave no sirvió",
                ip_cliente,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Código 2FA inválido. Verifica la hora de tu dispositivo.",
            )

    access_token_expires = timedelta(minutes=cfg.access_token_expire_minutes)
    access_token = create_access_token(
        data=datos_del_token_de_sesion(user), expires_delta=access_token_expires
    )
    logger.info(f"[AUTH-OK] Login exitoso | email={user.email} | rol={user.rol} | ip={ip_cliente}")
    _anotar_la_entrada(db, ACCION_ENTRO, user, "", ip_cliente)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "nombre": user.nombre,
        "rol": user.rol,
        "must_change_password": bool(getattr(user, "must_change_password", 0)),
    }


def _validar_password_fuerte(password: str) -> Optional[str]:
    """Por qué no sirve esa clave, o None si sirve.

    12-11-2026: la regla es una sola y está en `cuentas.lo_que_le_falta_a_la_clave`.
    Antes eran dos: esta (8, con letra y número) y la de la clave que ponía
    administración (6 letras cualesquiera).
    """
    from app.services import cuentas

    return cuentas.lo_que_le_falta_a_la_clave(password)


@router.post("/auth/cambiar-password")
@limiter.limit("10/minute")
async def cambiar_password(
    request: Request,
    payload: CambiarPasswordRequest,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Cambia la contraseña del usuario autenticado.

    Requiere:
      - password_actual: la contraseña vigente (para verificación)
      - password_nueva: la nueva (mínimo 8 chars, con letra + número)
      - password_nueva_confirmacion: debe coincidir con password_nueva

    Tras el cambio limpia el flag must_change_password y registra la fecha.
    """
    # Validación: confirmación coincide
    if payload.password_nueva != payload.password_nueva_confirmacion:
        raise HTTPException(
            status_code=400,
            detail="La nueva contraseña y su confirmación no coinciden",
        )
    # Validación: no reutilizar el mismo password
    if payload.password_actual == payload.password_nueva:
        raise HTTPException(
            status_code=400,
            detail="La nueva contraseña debe ser diferente a la actual",
        )
    # Validación: password actual correcto
    if not verify_password(payload.password_actual, current_user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="La contraseña actual es incorrecta",
        )
    # Validación: fortaleza
    error = _validar_password_fuerte(payload.password_nueva)
    if error:
        raise HTTPException(status_code=400, detail=error)

    # Aplicar cambio
    current_user.password_hash = get_password_hash(payload.password_nueva)
    current_user.must_change_password = 0
    current_user.password_changed_at = _dt.utcnow()
    # Si había pedido una clave nueva desde la entrada (PN-96), ya no hace falta.
    clave_olvidada.atendido(current_user)
    # 07-12-2026 (Fase 3.3 de la auditoría): la clave nueva bota las sesiones
    # abiertas con la vieja, en cualquier equipo. Esta pantalla sigue con el token
    # nuevo que va en la respuesta.
    cerrar_las_sesiones(current_user)
    db.commit()
    cfg = get_settings()
    nuevo = create_access_token(
        data=datos_del_token_de_sesion(current_user),
        expires_delta=timedelta(minutes=cfg.access_token_expire_minutes),
    )
    return {
        "ok": True,
        "mensaje": "Contraseña actualizada correctamente",
        "access_token": nuevo,
        "token_type": "bearer",
    }


@router.post("/auth/olvide-mi-clave", response_model=RespuestaPedidoDeClave)
@limiter.limit("5/minute")
async def olvide_mi_clave(
    request: Request,
    payload: PedidoDeClaveNueva,
    db: Session = Depends(get_db),
):
    """«¿Olvidó su clave?» de la entrada (01-12-2026, PN-96).

    No pide sesión: es para quien no puede entrar. Solo anota el pedido de una
    cuenta activa para que administración le ponga una clave con «Clave»;
    contesta lo mismo exista o no el correo, y tiene límite de intentos. La
    lógica está en app/services/clave_olvidada.py.
    """
    anotado = clave_olvidada.pedir_clave_nueva(db, payload.correo, get_client_ip(request))
    logger.info(
        f"[CLAVE-OLVIDADA] pedido desde la entrada | anotado={anotado} | ip={get_client_ip(request)}"
    )
    return {"mensaje": clave_olvidada.RESPUESTA}


@router.post("/auth/logout")
def logout(
    request: Request,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Cierra la sesión de verdad y lo anota en el registro.

    R82 P2: el cierre queda en el registro, para saber quién cerró sesión y a qué
    hora (Ley 1581 de 2012). Hasta el 07-12-2026 solo eso: el token seguía
    sirviendo hasta vencer, y la pantalla apenas lo borraba del navegador. Desde
    ese día (Fase 3.3 de la auditoría de Yesid) sube la vuelta de sesiones de la
    cuenta: este token y los demás que la cuenta tenga abiertos dejan de servir, en
    cualquier equipo. Las llaves de integración de los programas no se tocan
    (`app/auth.py`).
    """
    ip = get_client_ip(request)
    cerrar_las_sesiones(current_user)
    db.commit()
    logger.info(f"[AUTH-LOGOUT] Cierre de sesión | email={current_user.email} | ip={ip}")
    return {
        "ok": True,
        "mensaje": (
            "Sesión cerrada. Las demás sesiones abiertas con esta cuenta también se cerraron."
        ),
    }


#: Hasta cuántos días vale una llave de integración.
DIAS_MAXIMOS_DE_LA_LLAVE = 730


@router.post("/auth/token-integracion")
def emitir_token_integracion(
    request: Request,
    email: str = Form(...),
    dias: int = Form(365),
    admin: UsuarioRecord = Depends(get_admin),
    db: Session = Depends(get_db),
):
    """Emite un token JWT de LARGA DURACIÓN para una cuenta de servicio
    (jump-box de soportes, integraciones externas).

    Por qué existe: el token normal expira en 8h (access_token_expire_minutes
    = 480), lo cual rompe un agente 24/7 como tools/jumpbox_sync.py — moriría
    con 401 cada 8h y dejaría de sincronizar soportes. Este endpoint genera
    un token de hasta 730 días (2 años) que se pega en la variable
    MOTOR_TOKEN del jump-box.

    Seguridad:
      • Solo SUPER_ADMIN puede emitirlo.
      • La cuenta destino debe existir, estar ACTIVA y ser de gestor o de
        coordinación (el endpoint /soportes-auto/upload-bulk exige auditor+).
        Desde el 12-11-2026 no se emite para una cuenta de administración.
      • Queda en el registro de actividad (LLAVE_DE_INTEGRACION): quién la
        generó, para qué cuenta y por cuántos días.
      • Para revocar: desactivar la cuenta de servicio en el panel Usuarios
        (get_usuario_actual valida `activo` en cada request).
    """
    ip = get_client_ip(request)
    email_norm = (email or "").strip().lower()

    destino = db.query(UsuarioRecord).filter(UsuarioRecord.email == email_norm).first()
    if not destino:
        raise HTTPException(404, f"No hay ninguna cuenta con el correo {email_norm}.")
    if not destino.activo:
        raise HTTPException(400, "Esa cuenta está inactiva: no se le genera una llave.")
    # 12-11-2026 (prueba y error de «Configuración», punto 6). La llave entra al
    # motor como esa cuenta, sin clave y hasta por dos años: no se genera para
    # una cuenta de administración. En la prueba se generó una para otro
    # administrador, y en el registro de actividad no quedó nada.
    if destino.rol == "SUPER_ADMIN":
        raise HTTPException(
            400,
            "No se genera una llave para una cuenta de administración: entraría al motor "
            "sin clave. Use una cuenta de gestor creada solo para ese programa.",
        )
    if destino.rol not in ("COORDINADOR", "AUDITOR"):
        raise HTTPException(
            400,
            "La cuenta debe ser de gestor o de coordinación (rol AUDITOR o COORDINADOR) "
            f"para poder subir soportes. Hoy es {destino.rol}.",
        )

    try:
        pedidos = int(dias)
    except (TypeError, ValueError):
        pedidos = 0
    if pedidos < 1:
        raise HTTPException(400, f"Los días de validez van de 1 a {DIAS_MAXIMOS_DE_LA_LLAVE}.")
    # Límite duro de 2 años para no emitir tokens eternos; si se pidió más, se dice.
    dias = min(pedidos, DIAS_MAXIMOS_DE_LA_LLAVE)
    # Sin la vuelta de sesiones (`ses`): cerrar sesión con esa cuenta no la anula.
    # Se anula desactivando la cuenta (07-12-2026, `app/auth.py`).
    token = create_access_token(
        data={"sub": destino.email, "tipo": TIPO_INTEGRACION},
        expires_delta=timedelta(days=dias),
    )
    logger.warning(
        f"[AUTH-TOKEN-INTEGRACION] Token de {dias}d emitido por {admin.email} "
        f"para cuenta de servicio {destino.email} (rol={destino.rol}) | ip={ip}"
    )
    # Queda en el registro de actividad: quién la generó, para qué cuenta y por
    # cuánto. La llave misma no se guarda en ninguna parte.
    from app.repositories.audit_repository import AuditRepository

    AuditRepository(db).registrar(
        usuario_email=admin.email,
        usuario_rol=admin.rol,
        accion="LLAVE_DE_INTEGRACION",
        tabla="usuarios",
        registro_id=destino.id,
        detalle=f"Llave de {dias} días para {destino.email} (rol {destino.rol})",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "email": destino.email,
        "rol": destino.rol,
        "expira_en_dias": dias,
        "dias_pedidos": pedidos,
        "aviso": (
            f"Pidió {pedidos} días y el tope es {DIAS_MAXIMOS_DE_LA_LLAVE}: la llave quedó "
            f"de {dias} días."
            if pedidos > dias
            else ""
        ),
        "uso": (
            "Pegue esta llave en el programa que sincroniza los soportes (la variable "
            "MOTOR_TOKEN de tools/jumpbox_sync.py). Para anularla, desactive esa cuenta en "
            "Configuración → Usuarios."
        ),
    }


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh_token(
    request: Request,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """R82 P1: emite un nuevo token a un usuario ya autenticado.

    Extiende la sesión sin requerir credenciales (la UI lo llama
    automáticamente cuando detecta que el token expira pronto).

    Auditado en log para detectar refresh sospechosos (ej. el mismo
    usuario refrescando 100x en 1 min sería raro).

    Solo válido para usuarios ACTIVOS (si el admin desactivó la
    cuenta, no debe poder refrescar).
    """
    if not current_user.activo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario desactivado",
        )
    cfg = get_settings()
    ip = get_client_ip(request)
    expires = timedelta(minutes=cfg.access_token_expire_minutes)
    new_token = create_access_token(
        data=datos_del_token_de_sesion(current_user),
        expires_delta=expires,
    )
    logger.info(f"[AUTH-REFRESH] Token renovado | email={current_user.email} | ip={ip}")
    return {
        "access_token": new_token,
        "token_type": "bearer",
        "nombre": current_user.nombre,
        "rol": current_user.rol,
        "must_change_password": bool(getattr(current_user, "must_change_password", 0)),
    }
