import logging
from datetime import datetime

MESES_ES = {
    "January": "ENERO",
    "February": "FEBRERO",
    "March": "MARZO",
    "April": "ABRIL",
    "May": "MAYO",
    "June": "JUNIO",
    "July": "JULIO",
    "August": "AGOSTO",
    "September": "SEPTIEMBRE",
    "October": "OCTUBRE",
    "November": "NOVIEMBRE",
    "December": "DICIEMBRE",
}


def fecha_hoy_espanol() -> str:
    now = datetime.now()
    mes_en = now.strftime("%B")
    return f"{now.day} DE {MESES_ES.get(mes_en, mes_en.upper())} DE {now.year}"


# F1 (28-11-2026): los imports de aquí abajo que main.py ya no usa (los que llevan
# «noqa: F401») se dejan en su sitio, para que los módulos se carguen en el mismo orden
# de siempre (antes de Sentry).
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware  # noqa: F401
from fastapi.middleware.gzip import GZipMiddleware  # noqa: F401

from app.core.cabeceras_seguridad import CabecerasDeSeguridad  # noqa: F401
from app.core.por_detras import PorDetras  # noqa: F401
from app.core.correlation import CorrelationIdMiddleware  # noqa: F401
from app.core.estaticos import EstaticosQueSePreguntan
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.database import engine, Base, SessionLocal  # noqa: F401
from app.models.db import ContratoRecord, UsuarioRecord  # noqa: F401
from app.core.config import get_settings, check_security_config  # noqa: F401
from app.auth import get_password_hash  # noqa: F401
from app.core.logging_utils import clave_para_log, logger  # noqa: F401
from app.core.sentry_init import init_sentry
from app.services.posthog_service import init_posthog

# Sentry debe inicializarse ANTES de cualquier import que pueda fallar.
# Si SENTRY_DSN no está definido, no hace nada.
init_sentry()

# PostHog product analytics — server-side event tracking.
# Si POSTHOG_API_KEY no está definida, no hace nada.
init_posthog()


# Ronda 50 Paso 9: parsers extraídos a app/utils/parsers_glosa.py
# para reducir main.py de 1757 → 1280 líneas.
# Re-exports para otros módulos (`from app.main import _extraer_cups_servicio`)
from app.utils.parsers_glosa import (
    _detectar_servicio_desde_texto,
    _extraer_motivo_glosa,
    _concepto_glosa,
    _extraer_valores_glosa,
    _generar_banner_tarifa_html,
    _extraer_cups_servicio,
    _descripcion_servicio,
)

# __all__ declara los nombres públicos del módulo — pyflakes y otras
# herramientas reconocen los re-exports como "usados" para este fin.
__all__ = [
    "_detectar_servicio_desde_texto",
    "_extraer_motivo_glosa",
    "_concepto_glosa",
    "_extraer_valores_glosa",
    "_generar_banner_tarifa_html",
    "_extraer_cups_servicio",
    "_descripcion_servicio",
]


logging.basicConfig(level=logging.INFO)
# F1 del plan del fin de semana (28-11-2026): el arranque, las semillas, los índices,
# las capas y las rutas viven ahora en app/arranque/ (ver su __init__.py). Se movieron
# tal cual. Estos nombres se siguen entregando desde aquí, para quien los importe
# de app.main.
from app.arranque.indices import (  # noqa: E402
    _INDICES_HISTORIAL,
    SQL_INDICE_FACTURA_NORMALIZADA,
    SQL_INDICE_ORDEN_BANDEJA,
)
from app.arranque.semillas import (  # noqa: E402
    _MARCAS_NORMA_VIGENTE,
    CONTRATOS_DEFAULT,
    _sembrar_contratos_default,
)
from app.arranque.ciclo import lifespan  # noqa: E402
from app.arranque.capas import instalar_capas  # noqa: E402
from app.arranque.rutas import incluir_rutas  # noqa: E402

__all__ += [
    "CONTRATOS_DEFAULT",
    "_sembrar_contratos_default",
    "_MARCAS_NORMA_VIGENTE",
    "_INDICES_HISTORIAL",
    "SQL_INDICE_FACTURA_NORMALIZADA",
    "SQL_INDICE_ORDEN_BANDEJA",
    "lifespan",
]


cfg = get_settings()


from app.core.rate_limit import limiter  # noqa: E402

app = FastAPI(
    title="Motor Glosas HUS",
    description="""
## API del Motor de Glosas - ESE Hospital Universitario de Santander

Sistema automatizado de defensa de glosas médicas con asistencia de IA.

### Funcionalidades
- **Análisis automático** de glosas mediante Groq/Anthropic
- **Detección de extemporaneidad** (20 días hábiles - Art. 57 Ley 1438/2011 + Manual Único Res. 2284/2023)
- **Plantillas especializadas** por tipo de glosa
- **Gestión de contratos** EPS con tarifas específicas
- **Historial y métricas** de glosas

### Autenticación
Todos los endpoints excepto `/health` requieren token JWT.
Obtener token en `/api/auth/login`.

### Códigos de Respuesta (Resolución 3047/2008 - Normativa Colombiana)
| Código | Descripción |
|--------|-------------|
| RE9502 | Glosa no procede - Aceptación tácita de la factura (Art. 57 Ley 1438/2011) |
| RE9602 | Glosa Injustificada - Aporta evidencia de que la glosa es injustificada al 100% |
| RE9701 | Devolución aceptada al 100% |
| RE9702 | Glosa aceptada al 100% |
| RE9801 | Glosa aceptada y subsanada parcialmente |
| RE9901 | Glosa no aceptada - Subsanada en su totalidad |
    """,
    version="5.5.0",
    lifespan=lifespan,
    # Ver `Settings.docs_publicos`: apagadas salvo que se pidan expresamente.
    docs_url="/docs" if cfg.docs_publicos else None,
    redoc_url="/redoc" if cfg.docs_publicos else None,
    openapi_url="/openapi.json" if cfg.docs_publicos else None,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Los manejadores de errores y las capas, en el orden de siempre (app/arranque/capas.py).
instalar_capas(app, cfg)

# El CSS y el JS de /static/ salen con «Cache-Control: no-cache»: por el túnel,
# Cloudflare guardaba su copia hasta 2 horas y la recarga por versión nueva
# traía los estilos viejos (MP-14, 28-10-2026). Ver app/core/estaticos.py.
app.mount("/static", EstaticosQueSePreguntan(directory="static"), name="static")

# Las rutas, en el orden de siempre (app/arranque/rutas.py).
incluir_rutas(app)
