"""Motor de prueba para abrir la pantalla en un navegador (06-10-2026).

Levanta el motor de verdad con:
- una base vacía en la carpeta que se le pase (nada del PC, ningún paciente),
- sin claves de IA: la IA la reemplaza un escrito fijo e inventado,
- sin soportes del disco y sin RIPS,
- dos usuarios de prueba, un gestor y un coordinador, con una clave al azar
  que queda en `clave.txt`, junto a la base.

Lo usan las pruebas de `tests/test_frontend/` que miden la pantalla con un
navegador. Se corre así:

    python tests/test_frontend/navegador/motor_de_prueba.py <carpeta> <puerto>

Con el puerto 0 el sistema escoge uno libre; el que quede se escribe en
`<carpeta>/puerto.txt` (`arranque.py`).
"""

import os
import secrets
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
CARPETA = Path(sys.argv[1])
PUERTO = int(sys.argv[2])
CARPETA.mkdir(parents=True, exist_ok=True)

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{(CARPETA / 'motor_de_prueba.db').as_posix()}",
        "DISABLE_SCHEDULERS": "1",
        "SECRET_KEY": secrets.token_hex(32),
        "GLOSA_GRABAR_GLOSAS": "0",
        "AUTO_PILOT_ENABLED": "0",
        # 03-12-2026: lo que se suba a «Subir Excel» (libros y paquetes de COOSALUD)
        # queda en la carpeta de la prueba, no en el data/ del repositorio.
        "ENTRADA_UNICA_DIR": str(CARPETA / "entrada_unica"),
    }
)
for _clave in (
    "GROQ_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GEMINI_API_KEY_DICTAMEN",
    "SMTP_USER",
    "SMTP_PASSWORD",
):
    os.environ.pop(_clave, None)
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

from app.core import config as _config  # noqa: E402

_config.Settings.model_config["env_file"] = None
_config.get_settings.cache_clear()

import app.services.glosa_service as gs  # noqa: E402
import app.services.soportes_autodiscovery_service as sas  # noqa: E402


class _SinSoportes:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


sas.get_indexer = lambda: _SinSoportes()
gs._fechas_del_rips = lambda data: None

ESCRITO = (
    # 14-10-2026: con la cifra, como la escribe un escrito bueno. Sin ella el
    # motor pone el aviso «el escrito no dice el valor objetado» encima del
    # escrito, y esta prueba mide el resultado de siempre.
    "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER NO ACEPTA LA GLOSA POR VALOR "
    "DE $ 85.000. EL VALOR "
    "FACTURADO CORRESPONDE A LA TARIFA PACTADA EN EL CONTRATO VIGENTE PARA LA FECHA "
    "DE LA PRESTACIÓN, Y LA ENTIDAD NO SEÑALA CUÁL ES LA DIFERENCIA NI CON QUÉ "
    "TARIFA LA CALCULA, COMO LO EXIGE EL MANUAL ÚNICO DE GLOSAS, DEVOLUCIONES Y "
    "RESPUESTAS (RESOLUCIÓN 2284 DE 2023). EN CONSECUENCIA, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO DEL VALOR OBJETADO."
)


async def _ia_de_prueba(self, system, user, eps="", codigo="", **k):
    return f"<paciente>N/A</paciente><argumento>{ESCRITO}</argumento>", "modelo-de-prueba"


gs.GlosaService._llamar_ia = _ia_de_prueba

from app.main import app  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)

from app.auth import get_password_hash  # noqa: E402
from app.models.db import UsuarioRecord  # noqa: E402

clave = secrets.token_urlsafe(12)
(CARPETA / "clave.txt").write_text(clave, encoding="utf-8")
db = SessionLocal()
for nombre, email, rol in (
    ("GESTOR DE PRUEBA", "gestor@prueba.local", "AUDITOR"),
    ("COORDINADOR DE PRUEBA", "coordinador@prueba.local", "COORDINADOR"),
):
    u = db.query(UsuarioRecord).filter_by(email=email).first()
    if u is None:
        u = UsuarioRecord(nombre=nombre, email=email, rol=rol, activo=1)
        db.add(u)
    u.password_hash = get_password_hash(clave)
    u.must_change_password = 0
db.commit()
db.close()

from arranque import servir  # noqa: E402

servir(app, CARPETA, PUERTO)
