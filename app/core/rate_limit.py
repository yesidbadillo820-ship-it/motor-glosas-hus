"""Rate limiter compartido (R53 P1).

Vive en su propio módulo para que tanto app/main.py como los routers que
necesitan @limiter.limit(...) lo puedan importar sin disparar imports
circulares (main importa los routers, los routers importan el limiter).
"""

from __future__ import annotations

import itertools
from typing import Callable

from fastapi import HTTPException, Request
from limits import parse as _leer_tope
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


_numeros_de_tope = itertools.count(1)


def tope_por_minuto(tope: str) -> Callable[[Request], None]:
    """Tope por minuto, por persona, para una ruta que arma un archivo para bajar.

    11-12-2026 (Fase 3.4 de la auditoría de Yesid, lo que faltó). El plan pedía «límites
    por costo en rutas de IA y exportación», y la señal de la sección 7, «todas las de IA y
    exportación». El 07-12 se pusieron las 13 de IA; las que arman un Excel, un PDF, un
    ZIP o un CSV seguían sin tope, y una pestaña en bucle podía tener el motor, que corre
    en un solo proceso, armando archivos sin parar.

    Se pone en la ruta como dependencia:
    ``@router.get(..., dependencies=[Depends(tope_por_minuto("10/minute"))])``. No va como
    ``@limiter.limit(...)``, porque ese decorador envuelve la función, y con las
    anotaciones diferidas (``from __future__ import annotations``, que usan 12 de los 21
    archivos con exportaciones) FastAPI ya no las resuelve y el motor no arranca (así le
    pasó a cinco archivos el 08-12). Cuenta en el mismo almacén que ``limiter``, con la
    misma llave (la persona con sesión, o la dirección sin ella), y ``limiter.reset()`` lo
    borra igual. Cada ruta lleva su propia cuenta.
    """
    limite = _leer_tope(tope)
    numero = next(_numeros_de_tope)

    def _tope(request: Request) -> None:
        if not limiter.enabled:
            return
        ruta = getattr(request.scope.get("route"), "path", "") or f"tope-{numero}"
        llave = _limit_key_user_or_ip(request)
        if not limiter.limiter.hit(limite, "descarga", request.method, ruta, llave):
            raise HTTPException(
                status_code=429,
                detail=(
                    "Se pidió este archivo muchas veces seguidas. Espere un minuto y vuelva a "
                    "intentar."
                ),
                headers={"Retry-After": "60"},
            )

    _tope.tope = tope  # type: ignore[attr-defined]  # lo lee la prueba de las exportaciones
    return _tope
