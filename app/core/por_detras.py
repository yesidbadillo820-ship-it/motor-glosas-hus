"""El trabajo pesado corre por detrás y la pantalla pregunta cómo va.

Ver `app/services/por_detras.py` para el porqué: el túnel de Cloudflare corta
a los 100 segundos, y en el PC de cartera «Abrir mesa en pantalla» con la hoja
del 22-10 pasó de ese tiempo (23-10-2026).

Cómo funciona. La pantalla manda la petición de siempre, con la cabecera
`X-Por-Detras: 1`. Si la ruta es de las pesadas, esta capa:
1. recibe el archivo completo;
2. contesta enseguida 202 con el número del trabajo;
3. corre la misma petición en un hilo aparte, por las mismas rutas de siempre
   (los mismos permisos, las mismas validaciones, los mismos mensajes de
   error), y guarda la respuesta;
4. la pantalla la baja con `GET /por-detras/{id}/respuesta` cuando termina.

Una petición sin la cabecera, o de otra ruta, pasa derecho como siempre: las
pruebas, los bots y cualquier pantalla vieja siguen funcionando igual.

Esta capa va de ÚLTIMA en la cadena (la más cercana a las rutas). Así la
petición original pasa por las de siempre —cronómetro, compresión, cabeceras
de seguridad— y el trabajo de atrás va directo a la ruta, sin comprimir: la
respuesta guardada se comprime cuando la pantalla la baja.
"""

from __future__ import annotations

import asyncio
import contextvars
import gzip
import json
import logging
import re
import threading
import time
from typing import Any, Optional

from app.services import por_detras as registro

logger = logging.getLogger("motor_glosas")

# Las rutas que reciben la hoja de trabajo entera. Con la del 22-10 son las que
# tardan: leer 11.239 renglones, armar el acta o abrir la mesa con todos ellos.
RUTAS_PESADAS = re.compile(
    r"^/conciliaciones/(?:acta-excel/armar|mesa/abrir|mesa/\d+/completar-con-(?:hoja|mallas))$"
)
# Más que esto no se guarda en memoria: pasa derecho como antes.
MAX_CUERPO = 250 * 1024 * 1024
# Lo que se guarda se comprime aquí, en el hilo del trabajo, y no al bajarlo:
# la compresión de siempre (GZipMiddleware, nivel 9) corre en el hilo que
# atiende a todos, y con la mesa del 22-10 (41 MB) lo frenaba 2 a 4 s en el
# contenedor (revisión del 23-10). Nivel 6: casi lo mismo de pequeño, varias
# veces más rápido.
NIVEL_GZIP = 6


def _cabecera(scope: dict, nombre: bytes) -> Optional[bytes]:
    for clave, valor in scope.get("headers") or []:
        if clave.lower() == nombre:
            return valor
    return None


def dueno_del_token(scope: dict) -> Optional[str]:
    """El correo del usuario que manda la petición, o None si no trae un token
    válido. La ruta lo vuelve a revisar todo (usuario activo, rol): esto solo
    sirve para que cada trabajo lo vea únicamente quien lo pidió."""
    from jose import JWTError, jwt

    from app.core.config import get_settings

    valor = (_cabecera(scope, b"authorization") or b"").decode("latin-1")
    if not valor.lower().startswith("bearer "):
        return None
    cfg = get_settings()
    try:
        datos = jwt.decode(valor[7:].strip(), cfg.secret_key, algorithms=[cfg.algorithm])
    except JWTError:
        return None
    sub = datos.get("sub")
    return str(sub) if sub else None


def comprimir_si_conviene(
    scope: dict, cabeceras: list[tuple[bytes, bytes]], cuerpo: bytes
) -> tuple[list[tuple[bytes, bytes]], bytes]:
    """La respuesta comprimida con gzip, si el navegador lo acepta y vale la
    pena. Así la mesa de 41 MB queda guardada en menos de 1 MB."""
    acepta = (_cabecera(scope, b"accept-encoding") or b"").lower()
    ya_viene = any(k.lower() == b"content-encoding" for k, _ in cabeceras)
    if len(cuerpo) < 1024 or b"gzip" not in acepta or ya_viene:
        return cabeceras, cuerpo
    otras = [(k, v) for k, v in cabeceras if k.lower() not in (b"content-length", b"vary")]
    return otras + [(b"content-encoding", b"gzip"), (b"vary", b"Accept-Encoding")], gzip.compress(
        cuerpo, compresslevel=NIVEL_GZIP
    )


def _json(status: int, datos: dict, extra: Optional[list] = None) -> tuple[dict, dict]:
    cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    cabeceras = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(cuerpo)).encode()),
    ] + (extra or [])
    return (
        {"type": "http.response.start", "status": status, "headers": cabeceras},
        {"type": "http.response.body", "body": cuerpo},
    )


async def _correr(app: Any, scope: dict, cuerpo: bytes, trabajo: registro.Trabajo) -> None:
    """La petición de siempre, contra las rutas de siempre, con su respuesta
    guardada en vez de mandada."""
    entregado = False

    async def receive() -> dict:
        nonlocal entregado
        if not entregado:
            entregado = True
            return {"type": "http.request", "body": cuerpo, "more_body": False}
        # Nadie se desconecta: el trabajo sigue aunque la pantalla se cierre.
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}  # pragma: no cover

    inicio: dict = {}
    partes: list[bytes] = []

    async def send(mensaje: dict) -> None:
        if mensaje["type"] == "http.response.start":
            inicio["status"] = mensaje["status"]
            inicio["cabeceras"] = list(mensaje.get("headers") or [])
        elif mensaje["type"] == "http.response.body":
            partes.append(mensaje.get("body", b""))

    try:
        await app(scope, receive, send)
        status, cabeceras = inicio.get("status", 500), inicio.get("cabeceras", [])
        cuerpo_respuesta = b"".join(partes)
    except Exception as e:  # noqa: BLE001 - lo que se caiga se le dice a la pantalla
        logger.error(f"[POR DETRÁS {trabajo.id}] {trabajo.ruta} se cayó: {e}", exc_info=True)
        status = 500
        cuerpo_respuesta = json.dumps(
            {"detail": f"El motor tuvo un error al hacer el trabajo: {e}"}, ensure_ascii=False
        ).encode("utf-8")
        cabeceras = [(b"content-type", b"application/json")]
    largo = len(cuerpo_respuesta)
    cabeceras, cuerpo_respuesta = comprimir_si_conviene(scope, cabeceras, cuerpo_respuesta)
    registro.terminar(trabajo.id, status, cabeceras, cuerpo_respuesta)
    segundos = time.monotonic() - trabajo.inicio
    logger.info(
        f"[POR DETRÁS {trabajo.id}] {trabajo.metodo} {trabajo.ruta} terminó en "
        f"{segundos:.1f}s (estado {status}, {largo / 1e6:.1f} MB, "
        f"guardados {len(cuerpo_respuesta) / 1e6:.1f} MB)"
    )
    try:
        from app.services import tiempos_peticiones

        # Que «Diagnóstico del sistema» vea lo que de verdad tardó, no los
        # milisegundos del «empecé».
        tiempos_peticiones.anotar(trabajo.metodo, trabajo.ruta, status, segundos)
    except Exception:  # noqa: BLE001 - el cronómetro nunca tumba el trabajo
        pass


class PorDetras:
    """Capa ASGI: ver el comentario del módulo."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") != "POST"
            or (_cabecera(scope, b"x-por-detras") or b"") != b"1"
            or not RUTAS_PESADAS.match(scope.get("path") or "")
        ):
            await self.app(scope, receive, send)
            return
        dueno = dueno_del_token(scope)
        largo = (_cabecera(scope, b"content-length") or b"").decode("latin-1").strip()
        if dueno is None or not largo.isdigit() or int(largo) > MAX_CUERPO:
            # Sin sesión, o un envío que no conviene guardar en memoria: pasa
            # derecho y la ruta contesta lo de siempre (401, 413…).
            await self.app(scope, receive, send)
            return

        cuerpo = bytearray()
        while True:
            mensaje = await receive()
            if mensaje["type"] == "http.disconnect":
                return  # la pantalla se fue antes de terminar de mandar
            cuerpo += mensaje.get("body", b"")
            if not mensaje.get("more_body", False):
                break

        trabajo = registro.nuevo(dueno, "POST", scope["path"])
        if trabajo is None:
            for m in _json(
                503,
                {
                    "detail": (
                        f"El motor ya está haciendo {registro.MAX_EN_CURSO} trabajos pesados "
                        "(hojas de trabajo grandes). Espere a que termine uno y vuelva a intentar."
                    )
                },
            ):
                await send(m)
            return

        copia = dict(scope)
        copia["headers"] = [
            (k, v) for k, v in scope.get("headers") or [] if k.lower() != b"x-por-detras"
        ]
        contexto = contextvars.copy_context()
        threading.Thread(
            target=contexto.run,
            args=(asyncio.run, _correr(self.app, copia, bytes(cuerpo), trabajo)),
            name=f"por-detras-{trabajo.id[:8]}",
            daemon=True,
        ).start()
        logger.info(
            f"[POR DETRÁS {trabajo.id}] empezó {scope['path']} ({len(cuerpo) / 1e6:.1f} MB)"
        )
        for m in _json(
            202,
            {"trabajo_id": trabajo.id, "estado": registro.EN_CURSO},
            [(b"x-trabajo-id", trabajo.id.encode())],
        ):
            await send(m)
