"""El trabajo pesado corre por detrás y la pantalla pregunta cómo va.

Ver `app/services/por_detras.py` para el porqué: el túnel de Cloudflare corta
a los 100 segundos, y en el PC de cartera «Abrir mesa en pantalla» con la hoja
del 22-10 pasó de ese tiempo (23-10-2026).

Cómo funciona. La pantalla manda la petición de siempre, con la cabecera
`X-Por-Detras: 1`. Si la ruta es de las pesadas y el usuario puede usarla,
esta capa:
1. recibe el archivo completo (o nada, si es una descarga);
2. contesta enseguida 202 con el número del trabajo;
3. corre la misma petición en un hilo aparte, por las mismas rutas de siempre
   (los mismos permisos, las mismas validaciones, los mismos mensajes de
   error), y guarda la respuesta;
4. la pantalla la baja con `GET /por-detras/{id}/respuesta` cuando termina.

Una petición sin la cabecera, o de otra ruta, pasa derecho como siempre: las
pruebas, los bots y cualquier pantalla vieja siguen funcionando igual. La
excepción son las rutas de `RUTAS_SIEMPRE_POR_DETRAS` (el agente de bandeja),
que corren por detrás aunque la pantalla no mande la cabecera.

En esas rutas, un pedido que trae la cabecera `Idempotency-Key` con la misma clave
de uno que esa persona ya hizo se engancha a ese trabajo, siga corriendo o ya haya
terminado: la pantalla recibe su respuesta y no «ya tiene un trabajo corriendo»
(18-12-2026, Fase 7 del agente).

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

# Las rutas que reciben la hoja de trabajo o el acta enteras, y las descargas
# de la mesa. Con la hoja del 22-10 (11.239 renglones) son las que tardan. La
# revisión del 23-10 midió en el contenedor el acta de la mesa en 14-16 s y la
# optimizada en 29-36 s: en un PC cinco veces más lento, también pasan de 100.
#
# 30-11-2026: también el cruce de Objeciones DGH, que recibe el export de
# servicios del DGH entero (varios MB). Con el lote del Dispensario del 26-11
# la pantalla dijo «Unexpected token '<', "<!DOCTYPE "… is not valid JSON»: le
# llegó la página de error del túnel, no la respuesta del motor.
RUTAS_PESADAS = {
    "POST": re.compile(
        r"^/conciliaciones/(?:acta-excel/(?:armar|aprender|revisar|optimizar|pdf)"
        r"|mesa/abrir|mesa/\d+/completar-con-(?:hoja|mallas))$"
        r"|^/objeciones-dgh/procesar$"
    ),
    "GET": re.compile(r"^/conciliaciones/mesa/\d+/acta(?:-optimizada)?\.(?:xlsx|xlsm|pdf)$"),
}

# Rutas que SIEMPRE corren por detrás, aunque la pantalla no mande la cabecera
# `X-Por-Detras: 1`. Son las del agente de bandeja: el análisis con IA real
# puede pasar de los 100 s del túnel de Cloudflare y la respuesta no puede
# depender de que la conexión aguante. La pantalla consulta `/por-detras/{id}`
# y baja el resultado por `/por-detras/{id}/respuesta`.
# 17-12-2026 (Fase 3 del agente): también contestar los faltantes de un trabajo, que
# vuelve a preparar la glosa con la IA.
# 18-12-2026 (Fase 6, G-81): y preparar el lote de una entidad, que pasa sus glosas por el
# agente una detrás de otra (puede tardar mucho más).
RUTAS_SIEMPRE_POR_DETRAS = {
    "POST": re.compile(
        r"^/agente/(?:bandeja/(?:siguiente|preparar/\d+)|glosas/\d+/analizar"
        r"|trabajos/\d+/responder-faltantes"
        r"|lotes-por-entidad/\d+/preparar)$"
    ),
}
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


_CLAVE_VALIDA = re.compile(registro.PATRON_DE_LA_CLAVE)


def _clave_de_idempotencia(scope: dict) -> Optional[str]:
    """La clave de la cabecera `Idempotency-Key`, si es válida; si no, None (y la ruta
    contesta su 422 a la que no sirve)."""
    crudo = (_cabecera(scope, b"idempotency-key") or b"").decode("latin-1").strip()
    return crudo if _CLAVE_VALIDA.match(crudo) else None


def _datos_del_token(scope: dict) -> Optional[dict]:
    """Lo que dice el token de la petición, o None si no trae uno con firma
    válida."""
    from jose import JWTError, jwt

    from app.core.config import get_settings

    valor = (_cabecera(scope, b"authorization") or b"").decode("latin-1")
    if not valor.lower().startswith("bearer "):
        return None
    cfg = get_settings()
    try:
        return jwt.decode(valor[7:].strip(), cfg.secret_key, algorithms=[cfg.algorithm])
    except JWTError:
        return None


def dueno_del_token(scope: dict) -> Optional[str]:
    """El correo que dice el token de la petición, o None si no trae uno
    válido. Solo la firma: el usuario lo revisa `usuario_que_puede`."""
    datos = _datos_del_token(scope)
    sub = (datos or {}).get("sub")
    return str(sub) if sub else None


def usuario_que_puede(scope: dict) -> Optional[str]:
    """El correo del usuario, si puede usar estas rutas; si no, None.

    Lo mismo que pide la ruta (`get_auditor_o_superior`): que exista, esté
    activo, ya haya cambiado la clave inicial y sea auditor o superior. La
    revisión del 23-10 encontró que con solo la firma del token, una cuenta
    desactivada o sin el rol alcanzaba a guardar su envío en memoria y a
    ocupar un cupo antes de que la ruta la rechazara. Ahora esa petición pasa
    derecho y la ruta contesta lo de siempre (401, 403, 428).

    Consulta la base: se llama desde otro hilo.
    """
    import inspect

    from app.database import get_db
    from app.models.db import ROL_AUDITOR, ROL_COORDINADOR, ROL_SUPER_ADMIN, UsuarioRecord

    from app.auth import token_sigue_vigente

    datos = _datos_del_token(scope)
    correo = str(datos.get("sub") or "") if datos else ""
    if not correo:
        return None
    app = scope.get("app")
    fabrica = (getattr(app, "dependency_overrides", None) or {}).get(get_db, get_db)
    hecho = fabrica()
    db = next(hecho) if inspect.isgenerator(hecho) else hecho
    try:
        usuario = (
            db.query(UsuarioRecord)
            .filter(UsuarioRecord.email == correo, UsuarioRecord.activo == 1)
            .first()
        )
        # 07-12-2026 (Fase 3.3): y que el token no se haya anulado al cerrar sesión o
        # al cambiar la clave, igual que en la ruta (`get_usuario_actual`).
        puede = (
            usuario is not None
            and not getattr(usuario, "must_change_password", 0)
            and usuario.rol in (ROL_SUPER_ADMIN, ROL_COORDINADOR, ROL_AUDITOR)
            and token_sigue_vigente(datos, usuario)
        )
    finally:
        if inspect.isgenerator(hecho):
            hecho.close()
    return correo if puede else None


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
        from app.core.errores_para_el_auditor import respuesta_de_error_no_previsto

        # El mismo texto que cualquier error no previsto del motor; el detalle
        # técnico ya quedó en el registro (24-10-2026). Si lo que falló es una
        # carpeta del servidor del hospital, lo dice (18-11-2026).
        status, texto = respuesta_de_error_no_previsto(trabajo.metodo, trabajo.ruta, e)
        cuerpo_respuesta = json.dumps({"detail": texto}, ensure_ascii=False).encode("utf-8")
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
        pass  # adorno: el cronómetro nunca tumba el trabajo


class PorDetras:
    """Capa ASGI: ver el comentario del módulo."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        metodo = scope.get("method") or ""
        rutas = RUTAS_PESADAS.get(metodo)
        siempre = RUTAS_SIEMPRE_POR_DETRAS.get(metodo)
        if scope.get("type") != "http" or (rutas is None and siempre is None):
            await self.app(scope, receive, send)
            return
        ruta = scope.get("path") or ""
        es_pesada = bool(rutas and rutas.match(ruta))
        es_siempre = bool(siempre and siempre.match(ruta))
        if not es_siempre and ((_cabecera(scope, b"x-por-detras") or b"") != b"1" or not es_pesada):
            await self.app(scope, receive, send)
            return
        largo = (_cabecera(scope, b"content-length") or b"").decode("latin-1").strip()
        if (metodo == "GET" or es_siempre) and not largo:
            largo = "0"  # una descarga o una ruta sin cuerpo no trae archivo
        if not largo.isdigit() or int(largo) > MAX_CUERPO:
            # Un envío que no conviene guardar en memoria: pasa derecho.
            await self.app(scope, receive, send)
            return
        dueno = await asyncio.to_thread(usuario_que_puede, scope)
        if dueno is None:
            # Sin sesión o sin permiso: la ruta contesta lo de siempre.
            await self.app(scope, receive, send)
            return
        # Una descarga que la misma persona ya pidió y sigue corriendo (cerró la
        # página o recargó): se engancha a esa en vez de contestar «ya tiene un
        # trabajo corriendo» o de repetirla desde cero. Solo las descargas: un
        # envío puede traer otro archivo (revisión del 23-10).
        # 18-12-2026 (Fase 7 del agente, sección 18 del prompt maestro): el mismo pedido,
        # repetido con la misma clave de idempotencia, se engancha al trabajo que ya pidió,
        # siga corriendo o ya haya terminado. Antes recibía el 409 de uno por persona y la
        # pantalla perdía la respuesta del primero. Con «en_curso», la pantalla pregunta
        # por ese trabajo y baja su respuesta, como siempre.
        clave = _clave_de_idempotencia(scope) if es_siempre else None
        mismo = None
        if metodo == "GET":
            mismo = registro.el_mismo_en_curso(dueno, metodo, scope["path"])
        elif clave:
            mismo = registro.el_de_la_clave(dueno, metodo, scope["path"], clave)
        if mismo is not None:
            await self._enganchar(send, mismo)
            return
        # Antes de recibir el archivo: si no hay cupo, no se guarda nada.
        try:
            registro.puede_empezar(dueno)
        except registro.Ocupado as e:
            await self._sin_cupo(send, e, dueno, metodo, scope["path"], clave)
            return

        cuerpo = bytearray()
        while True:
            mensaje = await receive()
            if mensaje["type"] == "http.disconnect":
                # La pantalla se fue antes de terminar de mandar. Se contesta
                # igual (nadie lo va a leer): sin respuesta, las capas de afuera
                # lo anotan como una falla del motor.
                await self._contestar(send, 400, "La subida se cortó antes de terminar.")
                return
            cuerpo += mensaje.get("body", b"")
            if not mensaje.get("more_body", False):
                break

        try:
            trabajo = registro.nuevo(dueno, metodo, scope["path"], clave=clave)
        except registro.Ocupado as e:
            await self._sin_cupo(send, e, dueno, metodo, scope["path"], clave)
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

    @staticmethod
    async def _enganchar(send: Any, trabajo: registro.Trabajo) -> None:
        """Contesta con un trabajo que ya existe: la pantalla pregunta por él y baja su
        respuesta, como si lo hubiera empezado ahora."""
        for m in _json(
            202,
            {"trabajo_id": trabajo.id, "estado": registro.EN_CURSO},
            [(b"x-trabajo-id", trabajo.id.encode())],
        ):
            await send(m)

    async def _sin_cupo(
        self,
        send: Any,
        e: registro.Ocupado,
        dueno: str,
        metodo: str,
        ruta: str,
        clave: Optional[str],
    ) -> None:
        """No hay cupo. Si es el mismo pedido, que llegó dos veces casi a la vez y el otro
        ya empezó su trabajo, se engancha a ese (Fase 7 del agente); si no, contesta el 409
        o el 503 de siempre."""
        mismo = registro.el_de_la_clave(dueno, metodo, ruta, clave)
        if mismo is not None:
            await self._enganchar(send, mismo)
            return
        await self._contestar(send, e.status, str(e))

    @staticmethod
    async def _contestar(send: Any, status: int, detalle: str) -> None:
        for m in _json(status, {"detail": detalle}):
            await send(m)
