"""Motor de prueba para «Preparar paquete de radicación» (17-11-2026, RF-17).

El motor de verdad, con una base vacía y un servidor de carpetas INVENTADO (Y: y
net22) dentro de la carpeta que se le pase: el de las pruebas del servicio
(`tests/test_services/test_paquete_radicacion.py`), con facturas de entidades
que sí tienen instructivo. La carpeta de los paquetes queda también ahí
(`<carpeta>/RADICACION`).

El índice de soportes, el informe de lo radicado en Y: y la preparación de los
paquetes son los de verdad, sobre esas carpetas: la pantalla se prueba contra
el proceso real, no contra respuestas armadas. El día se deja fijo (el
04-11-2026) para que los 22 días hábiles no dependan de cuándo corra la prueba.

    python tests/test_frontend/navegador/motor_de_los_paquetes.py <carpeta> <puerto>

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

import app.services.soportes_autodiscovery_service as sas  # noqa: E402
from app.main import app  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)

from app.auth import get_password_hash  # noqa: E402
from app.models.db import RadicacionCuentaRecord, UsuarioRecord  # noqa: E402
from app.services import armar_paquete  # noqa: E402
from app.services import informe_radicacion_y as svc  # noqa: E402
from app.services import radicar_facturas, rips_localizador  # noqa: E402
from tests.test_services.test_paquete_radicacion import HOY, armar_servidor  # noqa: E402

servidor = armar_servidor(CARPETA / "servidor")
raiz, net22 = servidor["raiz"], servidor["net22"]

db = SessionLocal()
for r in servidor["db"].query(RadicacionCuentaRecord).all():
    db.add(
        RadicacionCuentaRecord(
            factura=r.factura,
            envio=r.envio,
            valor=r.valor,
            f_factura=r.f_factura,
            f_recibido=r.f_recibido,
            entidad=r.entidad,
            nit=r.nit,
        )
    )
clave = secrets.token_urlsafe(12)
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
servidor["db"].close()

indice = sas.SoportesIndexer(raiz=str(raiz))
indice.rebuild()
sas.get_indexer = lambda: indice
svc.carpeta_informes = lambda: CARPETA / "informes"
svc.carpeta_notificaciones = lambda: None
rips_localizador.raiz_facturacion_electronica = lambda: str(net22)
armar_paquete.carpeta_paquetes = lambda: CARPETA / "RADICACION"
radicar_facturas.hoy = lambda: HOY
# La clave se escribe al final: es la señal de que todo quedó listo.
(CARPETA / "clave.txt").write_text(clave, encoding="utf-8")

from arranque import servir  # noqa: E402

servir(app, CARPETA, PUERTO)
