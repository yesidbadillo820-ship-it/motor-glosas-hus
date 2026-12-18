"""la clave de idempotencia de los trabajos del agente de IA

Revision ID: agente_clave_18122026
Revises: agente_lotes_entidad_18122026
Create Date: 2026-12-18 12:00:00

Qué es (18-12-2026). Fase 7 del agente de IA del motor, que Yesid pidió con el «PROMPT
MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS» (G-80), sección 18: «usa una clave de
idempotencia por petición; repetir la misma petición devuelve el mismo trabajo, no crea
otro».

- `agente_trabajos.clave_idempotencia`: la clave con que la pantalla pidió el trabajo.
- `ux_agente_trabajos_clave`: una misma clave no se repite para una misma persona (solo
  cuenta donde hay clave; los trabajos de antes no tienen).

Sin datos de pacientes. Mira antes de crear (alembic/README): el arranque corre create_all
antes que Alembic y, en una base nueva, la tabla ya viene con la columna. No toca ningún
dato.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "agente_clave_18122026"
down_revision: Union[str, Sequence[str], None] = "agente_lotes_entidad_18122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLA = "agente_trabajos"
_COLUMNA = "clave_idempotencia"
_INDICE = "ux_agente_trabajos_clave"
_DONDE = "clave_idempotencia IS NOT NULL"


def upgrade() -> None:
    """Agrega la columna y su índice, solo lo que falte."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(_TABLA):
        return  # la crea create_all, ya con la columna y el índice
    columnas = {c["name"] for c in inspector.get_columns(_TABLA)}
    if _COLUMNA not in columnas:
        with op.batch_alter_table(_TABLA, schema=None) as batch_op:
            batch_op.add_column(sa.Column(_COLUMNA, sa.String(length=100), nullable=True))
    hechos = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(_TABLA)}
    if _INDICE not in hechos:
        op.create_index(
            _INDICE,
            _TABLA,
            ["usuario_id", _COLUMNA],
            unique=True,
            sqlite_where=sa.text(_DONDE),
            postgresql_where=sa.text(_DONDE),
        )


def downgrade() -> None:
    """No hace nada, a propósito, como las demás del agente: la columna es del modelo y
    quitarla al bajar dejaría la base distinta del modelo
    (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`)."""
