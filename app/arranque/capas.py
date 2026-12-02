"""Los manejadores de errores y las capas (middlewares) de cada petición.

Salió de `app/main.py` el 28-11-2026 (F1), tal cual. `instalar_capas(app, cfg)` las
pone en el mismo orden de siempre. El orden importa: Starlette monta las capas al
revés de como se declaran, y la última que se declara envuelve a todas las demás.
"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError as _RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.cabeceras_seguridad import CabecerasDeSeguridad
from app.core.correlation import CorrelationIdMiddleware
from app.core.logging_utils import logger
from app.core.por_detras import PorDetras


# 24-10-2026: los errores que el motor no traduce, en palabras del auditor.
# Ver app/core/errores_para_el_auditor.py: un dato rechazado salía en pantalla
# como «[object Object]», y un error no previsto como «Internal Server Error»
# en texto plano.
async def _dato_rechazado(request, exc):
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse

    from app.core.errores_para_el_auditor import texto_de_validacion

    errores = exc.errors() if isinstance(exc, RequestValidationError) else []
    # Revisión en contra del 24-10-2026: al registro va solo dónde y de qué
    # tipo fue cada error. El «input» de Pydantic trae lo que mandó el usuario:
    # el texto de la glosa, con el nombre del paciente, o el cuerpo entero.
    donde = [(e.get("loc"), e.get("type")) for e in errores]
    logger.info(f"[422] {request.method} {request.url.path}: {donde}")
    return JSONResponse(status_code=422, content={"detail": texto_de_validacion(errores)})


async def _error_inesperado(request, exc):
    from fastapi.responses import JSONResponse

    from app.core.errores_para_el_auditor import respuesta_de_error_no_previsto

    # El detalle técnico va al registro (Starlette lo vuelve a anotar después
    # de este manejador); a la pantalla, lo que sirve para actuar. 18-11-2026:
    # si lo que falló es una carpeta del servidor del hospital, se dice eso.
    codigo, texto = respuesta_de_error_no_previsto(request.method, request.url.path, exc)
    logger.error(f"[{codigo}] {request.method} {request.url.path}: {exc!r}")
    return JSONResponse(status_code=codigo, content={"detail": texto})


# Ronda 50 Paso 10: middleware de tenant.
# Resuelve el tenant_id desde header X-Tenant-ID, query ?tenant=, o
# subdominio (hus.ia-glosas.com → 'HUS'). Por defecto 'HUS' para no
# romper el flujo single-tenant actual. Cuando entre cliente #2 solo
# hay que setear tenant_id en sus glosas y este middleware ya filtra.
# Saber si hay alguien trabajando, para que un despliegue no le tumbe la
# pagina a las gestoras en plena jornada (24-08-2026). Ver
# app/services/actividad.py: distingue lo que pide una persona de lo que el
# propio portal se pregunta solo cada tanto.
#
# Va antes de todo y no puede fallar: si algo se rompe aca, el portal entero
# deja de responder. Por eso no lanza el error; pero ya no lo calla (A4).
#: Los middlewares que ya avisaron de su falla (A4 del plan, 27-11-2026). Un aviso
#: por cada uno: si fallan en todas las peticiones, la consola no se llena.
_AVISADOS: set[str] = set()


def _avisar_una_vez(cual: str, error: Exception) -> None:
    """El primer error de un middleware va al registro; los siguientes, no."""
    if cual in _AVISADOS:
        return
    _AVISADOS.add(cual)
    logger.warning(f"[MIDDLEWARE] {cual} falló (la petición sigue; no se repite el aviso): {error}")


async def _actividad_middleware(request, call_next):
    try:
        from app.services.actividad import marcar_actividad

        marcar_actividad(request.method, request.url.path)
    except Exception as e:
        # Sin la actividad, el autodespliegue puede reiniciar con alguien trabajando.
        _avisar_una_vez("la actividad (la que mira el autodespliegue)", e)
    return await call_next(request)


async def _tenant_middleware(request, call_next):
    try:
        from app.services.tenancy import (
            resolver_tenant_desde_request,
            set_tenant_id,
        )

        tenant = resolver_tenant_desde_request(request)
        set_tenant_id(tenant)
    except Exception as e:
        # No bloquear request si algo en la resolución falla; pero se dice (A4).
        _avisar_una_vez("la entidad de la petición (tenant)", e)
    response = await call_next(request)
    return response


async def _cronometro_middleware(request, call_next):
    """Cuánto tardó el motor en contestar. 11-09-2026.

    Cuando la plataforma se pone lenta no había con qué saber QUÉ estaba
    lento: se podía mirar memoria, procesador y servidor de archivos, pero
    no la única pregunta que importa. Ahora cada petición se cronometra —son
    microsegundos—, las que pasan de 2 segundos quedan anotadas en el
    registro, y el resumen por pantalla se ve en «Diagnóstico del sistema».

    Va declarado DE ÚLTIMO a propósito. Starlette monta los middlewares al
    revés de como se escriben: el último que se declara es el que envuelve a
    todos los demás. Así este cronómetro mide lo que de verdad esperó el
    auditor —compresión, cabeceras, tenant y todo— y no solo el último trozo.
    """
    import time as _t

    from app.core.vigia_conexiones import peticion_actual

    _inicio = _t.perf_counter()
    _estado = 500
    _por_detras = False
    # Para que el vigía de conexiones sepa de qué petición es cada una
    # (26-10-2026). La marca viaja con la petición hasta su hilo.
    _marca = peticion_actual.set(f"{request.method} {request.url.path}")
    try:
        respuesta = await call_next(request)
        _estado = getattr(respuesta, "status_code", 200)
        # El «empecé» de un trabajo por detrás no se anota: lo que de verdad
        # tardó lo anota el trabajo al terminar (app/core/por_detras.py). Si
        # no, «Diagnóstico» lo contaba dos veces (revisión del 23-10).
        _por_detras = "x-trabajo-id" in respuesta.headers
        return respuesta
    finally:
        try:
            from app.services.tiempos_peticiones import anotar

            if not _por_detras:
                anotar(
                    request.method,
                    request.url.path,
                    _estado,
                    _t.perf_counter() - _inicio,
                )
        except Exception as e:  # noqa: BLE001 — medir no puede tumbar una petición
            _avisar_una_vez("el cronómetro de las peticiones", e)
        # F8 (02-12-2026): cuántas veces se usa cada ruta, por su plantilla y por día.
        # Solo suma en memoria; la base la escribe un hilo aparte (app/services/uso_rutas.py).
        try:
            from app.services.uso_rutas import anotar_peticion

            anotar_peticion(request)
        except Exception as e:  # noqa: BLE001 — contar no puede tumbar una petición
            _avisar_una_vez("el contador de uso de las rutas (F8)", e)
        peticion_actual.reset(_marca)


def instalar_capas(app: FastAPI, cfg) -> None:
    """Los manejadores de errores y las capas, en el orden en que estaban en
    `app/main.py` (F1, 28-11-2026)."""
    app.add_exception_handler(_RequestValidationError, _dato_rechazado)
    app.add_exception_handler(Exception, _error_inesperado)

    # 23-10-2026: el trabajo pesado (la hoja de trabajo grande de Conciliación)
    # corre por detrás y la pantalla pregunta cómo va. El túnel corta a los 100
    # segundos, y en el PC de cartera «Abrir mesa en pantalla» los pasaba. Ver
    # app/core/por_detras.py. Se declara PRIMERO a propósito: Starlette pone el
    # primero que se declara más cerca de las rutas, y el trabajo de atrás tiene
    # que ir directo a la ruta, sin la compresión ni las demás capas.
    app.add_middleware(PorDetras)

    # CORRECCIÓN: CORS restringido a orígenes configurados, no "*"
    allowed_origins = cfg.get_allowed_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        # 09-09-2026 — FALTABA «PUT», Y HAY CUATRO ENDPOINTS QUE LO USAN:
        # metadatos de contrato, notas privadas de una glosa, presets de filtros y
        # el estado de las sugerencias. Hoy la pantalla se sirve desde este mismo
        # servidor —mismo origen— así que CORS no se aplica y no se nota; el día
        # que la pantalla salga de otro dominio, esos cuatro empiezan a fallar sin
        # explicación, porque el navegador ni siquiera manda la petición.
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Por-Detras"],
        # El identificador de la petición, para que la pantalla pueda mostrarlo
        # cuando algo falla y el auditor tenga qué pasarnos.
        expose_headers=["X-Request-ID", "X-Trabajo-Id"],
    )

    # R61 P2: GZip para responses >1KB. Reduce ~70% el peso de payloads
    # JSON grandes (historial-paginado, dashboard, dictamenes HTML largos).
    # El umbral 1024 evita comprimir respuestas pequeñas donde el overhead
    # de CPU supera el ahorro de bytes.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(CorrelationIdMiddleware)
    # 09-09-2026: el motor no enviaba NINGUNA cabecera de seguridad. Ver
    # app/core/cabeceras_seguridad.py — cada una tapa una forma concreta de
    # atacar a quien tiene la sesión abierta.
    app.add_middleware(CabecerasDeSeguridad)

    # Las tres capas «http», en el orden en que estaban declaradas. El cronómetro va
    # de último a propósito: así envuelve a todas y mide lo que de verdad esperó el
    # auditor (ver su docstring).
    app.middleware("http")(_actividad_middleware)
    app.middleware("http")(_tenant_middleware)
    app.middleware("http")(_cronometro_middleware)
