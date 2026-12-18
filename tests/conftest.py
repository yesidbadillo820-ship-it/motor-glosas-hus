"""
Pytest configuration and shared fixtures for Motor Glosas HUS tests.
"""

import atexit
import os
import pytest
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# 05-10-2026: LAS PRUEBAS NUNCA USAN LA BASE NI EL .env DEL MOTOR.
# En el PC de cartera, VERIFICAR.cmd corre desde C:\motor-glosas\repo, donde
# está el .env del motor: la base real (data/motorglosas.db), las claves de la
# IA, las del correo y la que firma las sesiones. La configuración lo leía, y
# la batería entera trabajaba sobre la base real: creaba tablas, sembraba
# usuarios, y una prueba le cambiaba por unos segundos la clave al primer
# usuario, con el motor publicado en internet. Si la corrida se cortaba en ese
# momento, la clave se quedaba cambiada.
# Ahora cada corrida usa una base temporal propia y no lee el .env: el PC
# prueba lo mismo que el contenedor. Para probar contra otra base a propósito
# (Postgres, por ejemplo), se pide con MOTOR_PRUEBAS_DATABASE_URL.
_CARPETA_DE_PRUEBA = tempfile.mkdtemp(prefix="motor_pruebas_")
atexit.register(shutil.rmtree, _CARPETA_DE_PRUEBA, True)
os.environ["DATABASE_URL"] = os.environ.get("MOTOR_PRUEBAS_DATABASE_URL") or (
    "sqlite:///" + Path(_CARPETA_DE_PRUEBA, "pruebas.db").as_posix()
)
for _clave in (
    "GROQ_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GEMINI_API_KEY_DICTAMEN",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "AGENTE_LOTES_TOKEN",
):
    os.environ.pop(_clave, None)
os.environ.setdefault("DISABLE_SCHEDULERS", "1")

from app.core import config as _config  # noqa: E402

_config.Settings.model_config["env_file"] = None
_config.get_settings.cache_clear()

# 28-09-2026: la grabadora de glosas (app/services/grabadora_glosas.py) guarda
# cada análisis en data/grabaciones_glosas.db. En las pruebas va apagada: la
# batería corre miles de análisis simulados y no pueden ir a parar al archivo
# del PC. Las pruebas de la grabadora la encienden con una ruta temporal.
os.environ["GLOSA_GRABAR_GLOSAS"] = "0"
# 05-10-2026: lo mismo con los resultados terminados que el motor guarda en
# disco para que un reinicio no los pierda (app/services/resultados_analisis.py).
# Las pruebas de eso lo encienden con una carpeta temporal.
os.environ["RESULTADOS_ANALISIS_EN_DISCO"] = "0"
# 08-10-2026: el índice de soportes de Y: (data/soportes_indice.json) tampoco.
# Varias pruebas reconstruyen un índice de juguete y lo guardaban ahí; en el PC
# del motor eso pisaba el índice real y obligaba a recorrer Y: entero otra vez.
os.environ["SOPORTES_INDICE_RUTA"] = str(Path(_CARPETA_DE_PRUEBA, "soportes_indice.json"))
# 19-10-2026: lo mismo con el índice de las respuestas de glosa enviadas (MC-16):
# en el PC del motor las pruebas no deben leer ni pisar el real, ni recorrer Z:.
os.environ["RESPUESTAS_GLOSA_INDICE"] = str(Path(_CARPETA_DE_PRUEBA, "respuestas_glosa.json"))
os.environ["RESPUESTAS_GLOSA_RAIZ"] = str(Path(_CARPETA_DE_PRUEBA, "no_existe_respuestas"))
# 06-11-2026: los libros de «Subir Excel» y las evidencias de los envíos que el
# motor guarda en data/entrada_unica (app/services/envios_factura.py). Las pruebas
# no escriben en la carpeta del PC.
os.environ["ENTRADA_UNICA_DIR"] = str(Path(_CARPETA_DE_PRUEBA, "entrada_unica"))
# 17-11-2026 (MG-21): en el PC el escrito del cobro doble y de las cantidades lo
# arma el motor, sin la IA (app/services/cobro_doble_y_cantidades.py). En las
# pruebas va apagado: las de antes le dan a una IA de mentira el escrito de esos
# casos para probar los frenos de MG-01 y MG-02, que siguen valiendo cuando el
# motor no lo arma (con PDF, con aceptación parcial, en la tarifa con la cantidad
# adentro). Las pruebas de MG-21 lo encienden.
os.environ["COBRO_DOBLE_Y_CANTIDADES_SIN_IA"] = "0"


@pytest.fixture
def glosa_service():
    """Provide GlosaService instance without API keys for testing."""
    from app.services.glosa_service import GlosaService

    return GlosaService(groq_api_key=None, anthropic_api_key=None)


@pytest.fixture
def sample_glosa_input():
    """Sample GlosaInput data for testing."""
    from app.models.schemas import GlosaInput

    return GlosaInput(
        eps="EPS SANITAS",
        fecha_radicacion="2026-03-01",
        fecha_recepcion="2026-03-15",
        numero_factura="FAC-001234",
        numero_radicado="RAD-567890",
        tabla_excel="TA0201 $1,500,000 Diferencia en consulta",
    )


@pytest.fixture
def sample_contratos():
    """Sample contratos database for testing."""
    return {
        "EPS SANITAS": "CONTRATO 2026 - SOAT + 15%",
        "EPS SURA": "CONTRATO 2026 - SOAT + 20%",
        "EPS NUEVA EPS": "SIN CONTRATO - TARIFA SOAT PLENA",
    }


@pytest.fixture
def mock_feriados():
    """Feriado list for testing date calculations."""
    return [
        "2026-01-01",
        "2026-01-12",
        "2026-03-23",
        "2026-04-02",
        "2026-04-03",
        "2026-05-01",
        "2026-05-18",
        "2026-06-08",
        "2026-06-15",
        "2026-06-29",
        "2026-07-20",
        "2026-08-07",
        "2026-08-17",
        "2026-10-12",
        "2026-11-02",
        "2026-11-16",
        "2026-12-08",
        "2026-12-25",
    ]


@pytest.fixture(autouse=True)
def _anthropic_sin_marca_de_caido():
    """19-10-2026: el dictamen recuerda 10 minutos que Anthropic no tuvo red
    (`glosa_service._anthropic_sin_red`). Una prueba que simule un corte no
    puede dejarle esa marca a la siguiente: cada una empieza sin ella."""
    m = sys.modules.get("app.services.glosa_service")
    if m is not None and hasattr(m, "_olvidar_anthropic_sin_red"):
        m._olvidar_anthropic_sin_red()
    yield


@pytest.fixture(autouse=True)
def _limite_de_analisis_en_cero():
    """20-10-2026: el tope de 60 análisis por minuto (`app.core.rate_limit`)
    cuenta en memoria y no se borra entre pruebas. Con las pruebas que corren
    el motor de verdad, un mismo proceso pasaba de 60 en un minuto y las que
    caían de últimas salían 429, según el orden. Cada prueba empieza en cero."""
    m = sys.modules.get("app.core.rate_limit")
    if m is not None and hasattr(m, "limiter"):
        try:
            m.limiter.reset()
        except Exception:  # pragma: no cover - según la versión de slowapi
            pass
    yield


@pytest.fixture(autouse=True)
def _resumen_de_la_bandeja_sin_guardar():
    """23-11-2026 (T4.3 del encargo): el resumen de la bandeja se guarda 30 s en la
    memoria del proceso. Una prueba no puede heredar las cifras que guardó otra, sobre
    otra base: cada una empieza sin ellas."""
    m = sys.modules.get("app.services.bandeja_glosas")
    if m is not None and hasattr(m, "olvidar_resumen"):
        m.olvidar_resumen()
    yield


@pytest.fixture(autouse=True)
def _memoria_corta_sin_guardar():
    """18-12-2026: la campanita, Pre-auditoría y la versión guardan sus resultados un
    rato (`app/core/memoria_corta.py`), y las páginas se arman una vez
    (`app/core/estaticos.py`). Una prueba no puede heredar lo que guardó otra, sobre otra
    base: cada una empieza sin nada guardado."""
    m = sys.modules.get("app.core.memoria_corta")
    if m is not None and hasattr(m, "olvidar_todo"):
        m.olvidar_todo()
    e = sys.modules.get("app.core.estaticos")
    if e is not None and hasattr(e, "_paginas"):
        e._paginas.clear()
    yield


@pytest.fixture(autouse=True)
def _soportes_sin_recordar():
    """03-12-2026: `pdf_service` recuerda el texto de cada archivo que leyó (por la huella
    de sus bytes) mientras el proceso esté vivo, para no leer los mismos soportes en cada
    glosa de una factura. Una prueba que arma un PDF de mentira, o que cambia el lector o
    el OCR, no puede dejarle ese texto a la siguiente: cada una empieza sin nada leído."""
    m = sys.modules.get("app.services.pdf_service")
    if m is not None and hasattr(m, "olvidar_lo_leido"):
        m.olvidar_lo_leido()
    yield
