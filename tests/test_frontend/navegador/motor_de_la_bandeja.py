"""Motor de prueba para la bandeja en el navegador (F-07, fase F0, 20-11-2026).

Levanta el motor de verdad, como `motor_de_prueba.py`, con:
- una base vacía en la carpeta que se le pase (nada del PC, ningún paciente real),
- sin claves de IA (la bandeja no la llama),
- un gestor y un coordinador de prueba, con una clave al azar que queda en
  `clave.txt`, junto a la base. La clave se escribe al final: es la señal de que
  todo quedó listo;
- glosas inventadas para recorrer la bandeja por su dirección:
  - 70 de COOSALUD, causal TA, vencidas (recibidas en 2020), del gestor: dan
    tres páginas de 30;
  - 8 de SANITAS, causal SO, recibidas hoy, del gestor: 3 «listas para
    radicar» y 2 «no listas»;
  - los NIT son inventados (900000001-1 y 900000002-1), para buscar por NIT;
  - 5 de NUEVA EPS de otra persona: solo las ve «Todas». Su nombre no se
    parece al del gestor: hasta el 20-11-2026, «Mis glosas» y la bandeja
    contaban como suyas las glosas cuyo gestor contenía el comienzo de su
    correo, y con «OTRA GESTORA» le salían a «gestor@…». Desde PN-70 la regla
    es estricta (`GlosaRepository._condiciones_de_gestor`).

Lo usa `tests/test_frontend/test_la_bandeja_recuerda_donde_estaba.py`. Se corre así:

    python tests/test_frontend/navegador/motor_de_la_bandeja.py <carpeta> <puerto>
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
        "DATABASE_URL": f"sqlite:///{(CARPETA / 'motor_de_la_bandeja.db').as_posix()}",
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


class _SinSoportes:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


sas.get_indexer = lambda: _SinSoportes()

from app.main import app  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)

from app.auth import get_password_hash  # noqa: E402
from app.core.tz import ahora_utc  # noqa: E402
from app.models.db import GlosaRecord, UsuarioRecord  # noqa: E402

GESTOR = ("GESTOR DE PRUEBA", "gestor@prueba.local")
db = SessionLocal()
clave = secrets.token_urlsafe(12)
for nombre, email, rol in (
    (GESTOR[0], GESTOR[1], "AUDITOR"),
    ("COORDINADOR DE PRUEBA", "coordinador@prueba.local", "COORDINADOR"),
):
    u = db.query(UsuarioRecord).filter_by(email=email).first()
    if u is None:
        u = UsuarioRecord(nombre=nombre, email=email, rol=rol, activo=1)
        db.add(u)
    u.password_hash = get_password_hash(clave)
    u.must_change_password = 0


def _glosa(factura, eps, codigo, recibida, email=GESTOR[1], gestor=GESTOR[0], **kw):
    db.add(
        GlosaRecord(
            eps=eps,
            paciente="PACIENTE DE PRUEBA",
            factura=factura,
            codigo_glosa=codigo,
            valor_objetado=100000,
            valor_aceptado=0,
            etapa="RESPUESTA",
            estado="PENDIENTE",
            creado_en=ahora_utc(),
            fecha_recepcion=recibida,
            auditor_email=email,
            gestor_nombre=gestor,
            **kw,
        )
    )


hoy = datetime.now()
for i in range(1, 71):
    _glosa(
        f"HUS0000910{i:03d}", "COOSALUD", "TA0201", datetime(2020, 1, 2), tercero_nit="900000001-1"
    )
for i in range(1, 9):
    veredicto = "LISTO" if i <= 3 else "NO_LISTO" if i <= 5 else None
    _glosa(
        f"HUS0000920{i:03d}",
        "SANITAS",
        "SO0101",
        hoy,
        veredicto_radicar=veredicto,
        tercero_nit="900000002-1",
    )
for i in range(1, 6):
    _glosa(
        f"HUS0000930{i:03d}",
        "NUEVA EPS",
        "TA0801",
        hoy,
        email="otra@prueba.local",
        gestor="OTRA PERSONA DE PRUEBA",
    )
db.commit()
db.close()
# La clave se escribe al final: es la señal de que todo quedó listo.
(CARPETA / "clave.txt").write_text(clave, encoding="utf-8")

import uvicorn  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
