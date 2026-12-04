"""Motor de prueba para «Radicación y plazos» como asistente (17-11-2026).

El motor de verdad, con una base vacía y un servidor de carpetas INVENTADO (Y: y
net22) dentro de la carpeta que se le pase: el de las pruebas del servicio
(`tests/test_services/test_asistente_radicacion.py`) y, además, 60 facturas
radicadas con una evidencia que no dice qué es, para que una lista pase de una
página.

A diferencia de `motor_de_prueba.py`, aquí el índice de soportes y el informe de
lo radicado en Y: son los de verdad, sobre esas carpetas: la pantalla se prueba
contra el proceso real, no contra respuestas armadas.

    python tests/test_frontend/navegador/motor_del_asistente.py <carpeta> <puerto>

Con el puerto 0 el sistema escoge uno libre; el que quede se escribe en
`<carpeta>/puerto.txt` (`arranque.py`).
"""

import os
import secrets
import sys
from datetime import datetime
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
from app.services import informe_radicacion_y as svc  # noqa: E402
from app.services import rips_localizador  # noqa: E402
from tests.test_services.test_asistente_radicacion import (  # noqa: E402
    armar_servidor,
    completa,
    poner,
)

servidor = armar_servidor(CARPETA / "servidor")
raiz, net22 = servidor["raiz"], servidor["net22"]

# 60 radicadas más, con un PDF en el envío que no dice qué es: «por aclarar».
OCT = "10. OCTUBRE 2026 - SOPORTES RADICACION"
QUIENES = ("KARIN", "LILIANA", "SOFIA")
mas = []
for i in range(60):
    numero = str(930001 + i)
    envio = f"{OCT}/SANITAS/{QUIENES[i % 3]}/ENV-{250000 + i // 6}-OK"
    completa(raiz, f"{envio}/HUS{numero}", numero)
    poner(raiz, f"{envio}/{250000 + i // 6}.pdf", "no dice qué es")
    mas.append(numero)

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
        )
    )
for numero in mas:
    db.add(
        RadicacionCuentaRecord(
            factura=f"HUS0000{numero}",
            envio="250000",
            valor=150000.0,
            f_factura=datetime(2026, 10, 1),
            f_recibido=datetime(2026, 10, 9),
            entidad="SANITAS",
        )
    )
clave = secrets.token_urlsafe(12)
for nombre, email, rol in (
    ("GESTOR DE PRUEBA", "gestor@prueba.local", "AUDITOR"),
    ("COORDINADOR DE PRUEBA", "coordinador@prueba.local", "COORDINADOR"),
    ("CONSULTA DE PRUEBA", "consulta@prueba.local", "VIEWER"),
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
# La clave se escribe al final: es la señal de que todo quedó listo.
(CARPETA / "clave.txt").write_text(clave, encoding="utf-8")

from arranque import servir  # noqa: E402

servir(app, CARPETA, PUERTO)
