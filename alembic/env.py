"""Cómo corre Alembic: desde la consola o desde el arranque del motor.

08-12-2026 (Fase 4.1 de la auditoría, `docs/AUDITORIA_DEL_MOTOR_07122026.md`):
Alembic es la única vía para cambiar el esquema de la base. Tres cosas cambiaron
aquí, y las tres evitan daños que este proyecto ya conoce:

1. **La base es la misma del motor.** Antes salía de `alembic.ini`
   (`sqlite:///./glosas.db`, una ruta relativa a la carpeta desde la que se
   corriera el comando). Es el error de las dos bases del 20-08-2026: un
   `alembic upgrade head` lanzado desde otra carpeta habría creado y migrado
   una base vacía, y el motor seguiría en la suya. Ahora se usa la conexión
   de `app/database.py`, la misma del motor: la misma ruta (y la variable
   `DATABASE_URL`, si está puesta, sigue mandando), y la misma espera de 30
   segundos si el motor tiene la base ocupada.
2. **El arranque le presta su conexión.** `app/arranque/esquema_alembic.py`
   pasa la conexión en `config.attributes["connection"]`, así la migración
   corre sobre la misma base y en la misma transacción.
3. **No se tocan los registros del motor.** `fileConfig()` (que lee la
   sección de registros de `alembic.ini`) apaga los registros que ya existen.
   Solo se llama cuando Alembic corre desde la consola, con `alembic.ini`.
"""

from logging.config import fileConfig

from alembic import context

# Importar modelos para autogenerate de migraciones
from app.database import Base
import app.models.db  # noqa: F401 — registra todos los modelos en Base.metadata

config = context.config

if config.config_file_name is not None and config.attributes.get("connection") is None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _opciones(dialecto: str) -> dict:
    # En SQLite, cambiar o quitar una columna exige rehacer la tabla: el modo
    # «batch» de Alembic lo hace solo. En PostgreSQL no hace falta.
    return {
        "target_metadata": target_metadata,
        "compare_type": True,
        "render_as_batch": dialecto == "sqlite",
    }


def run_migrations_offline() -> None:
    from app.database import engine

    context.configure(
        url=engine.url,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_opciones(engine.dialect.name),
    )
    with context.begin_transaction():
        context.run_migrations()


def _migrar(conexion) -> None:
    context.configure(connection=conexion, **_opciones(conexion.dialect.name))
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    conexion_prestada = config.attributes.get("connection")
    if conexion_prestada is not None:
        _migrar(conexion_prestada)
        return

    from app.database import engine

    with engine.connect() as conexion:
        _migrar(conexion)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
