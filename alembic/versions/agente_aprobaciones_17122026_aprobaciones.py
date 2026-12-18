"""las aprobaciones de los trabajos del agente de IA

Revision ID: agente_aprobaciones_17122026
Revises: agente_nucleo_17122026
Create Date: 2026-12-17 23:40:00

Qué es (17-12-2026). Fase 4 del agente de IA del motor (radicación asistida y aprobación
humana), que Yesid pidió con el «PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS»
(G-80):

- `agente_aprobaciones`: cada aprobación o rechazo de una persona sobre un trabajo del
  agente, con la huella del contenido exacto que aprobó, la huella del token de un solo uso
  (nunca el token), cuándo vence y qué pasó al usarlo (sección 5.5).

Sin datos de pacientes. Mira antes de crear (alembic/README): el arranque corre
create_all antes que Alembic y puede encontrar la tabla hecha. No toca ningún dato.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "agente_aprobaciones_17122026"
down_revision: Union[str, Sequence[str], None] = "agente_nucleo_17122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _crear_indice(tabla: str, nombre: str, columnas: list[str], unico: bool) -> None:
    hechos = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(tabla)}
    if nombre not in hechos:
        with op.batch_alter_table(tabla, schema=None) as batch_op:
            batch_op.create_index(nombre, columnas, unique=unico)


def upgrade() -> None:
    """Crea la tabla y sus índices, solo lo que falte."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("agente_aprobaciones"):
        op.create_table(
            "agente_aprobaciones",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("trabajo_id", sa.Integer(), nullable=False),
            sa.Column("glosa_id", sa.Integer(), nullable=False),
            sa.Column("accion", sa.String(length=30), nullable=False),
            sa.Column("estado", sa.String(length=20), server_default="aprobada", nullable=False),
            sa.Column("aprobado_por", sa.String(length=200), nullable=True),
            sa.Column("rol", sa.String(length=50), nullable=True),
            sa.Column(
                "aprobado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.Column("payload_hash", sa.String(length=64), nullable=True),
            sa.Column("token_hash", sa.String(length=64), nullable=True),
            sa.Column("expira_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("usada_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("con_bloqueos", sa.Integer(), server_default="0", nullable=False),
            sa.Column("igual", sa.Integer(), server_default="0", nullable=False),
            sa.Column("motivo_rechazo", sa.String(length=500), nullable=True),
            sa.Column("resultado", sa.String(length=500), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
    _crear_indice("agente_aprobaciones", "ix_agente_aprobaciones_trabajo_id", ["trabajo_id"], False)
    _crear_indice("agente_aprobaciones", "ux_agente_aprobaciones_token_hash", ["token_hash"], True)


def downgrade() -> None:
    """No hace nada, a propósito, como `agente_nucleo_17122026`: la tabla es del modelo y
    el arranque la vuelve a crear con create_all antes de Alembic. Quitarla al bajar dejaría
    la base distinta del modelo (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`) y
    borraría quién aprobó qué."""
