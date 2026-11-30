"""Rate limiter compartido (R53 P1).

Vive en su propio módulo para que tanto app/main.py como los routers que
necesitan @limiter.limit(...) lo puedan importar sin disparar imports
circulares (main importa los routers, los routers importan el limiter).
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings


def get_client_ip(request) -> str:
    """IP real del cliente detrás del Cloudflare Tunnel.

    Ronda 30: el motor solo es alcanzable vía cloudflared (red interna
    motor-net, sin `ports:`), así que request.client.host es SIEMPRE la IP
    del túnel — el rate-limit por IP era un bucket global y la auditoría de
    login registraba una IP inútil. `cf-connecting-ip` lo sobreescribe el
    edge de Cloudflare y NO es spoofeable en esta topología (a diferencia
    del leftmost de X-Forwarded-For, al que Cloudflare solo appendea). El
    fallback a get_remote_address cubre el healthcheck local y los tests.
    """
    try:
        cf = (request.headers.get("cf-connecting-ip") or "").strip()
        if cf:
            return cf
    except Exception:
        pass  # adorno: sin esa cabecera, cuenta la dirección de la conexión
    return get_remote_address(request)


def _limit_key_user_or_ip(request) -> str:
    """Key-func del rate limiter: prioriza el email del usuario autenticado
    (JWT) sobre la IP. Evita que un usuario abra varias pestañas/VPN y se
    escape del límite; y evita que una oficina compartiendo NAT tumbe a
    todos sus usuarios por un solo spammer.
    """
    cfg = get_settings()
    try:
        auth = (request.headers.get("authorization") or "").strip()
        if auth.lower().startswith("bearer ") and len(auth) > 16:
            from jose import jwt as _jwt

            payload = _jwt.decode(
                auth.split(" ", 1)[1].strip(),
                cfg.secret_key,
                algorithms=[cfg.algorithm],
            )
            email = (payload or {}).get("sub") or (payload or {}).get("email")
            if email:
                return f"user:{email}"
    except Exception:
        pass  # adorno: un token que no se deja leer cuenta por la dirección, como sin token
    return get_client_ip(request)


# Instancia única — la importan main.py (para registrar handler y middleware)
# y los routers que decoran endpoints con @limiter.limit("X/minute").
limiter = Limiter(key_func=_limit_key_user_or_ip)
