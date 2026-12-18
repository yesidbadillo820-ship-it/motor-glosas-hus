"""los trabajos del agente de IA (agente_trabajos)

Revision ID: agente_trabajos_17122026
Revises: indices_pc_09122026
Create Date: 2026-12-17 21:56:12

Qué es (17-12-2026). Fase 0 del agente de IA del motor, que Yesid pidió ese día con el
«PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS» y la auditoría del piloto del
agente de bandeja (PR #1547). La tabla guarda el estado del TRABAJO del agente sobre una
glosa (`app/services/agente/estado.py`); el de la glosa sigue en `historial`.

El índice único parcial `ux_agente_trabajos_glosa_activa` es la reclamación atómica que
pedía el hallazgo A10: una glosa no puede tener dos trabajos activos (`activo = 1`) a la
vez, ni desde dos procesos del motor.

Mira antes de crear (alembic/README): el arranque corre create_all antes que Alembic y
puede encontrar la tabla hecha. No toca ningún dato.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "agente_trabajos_17122026"
down_revision: Union[str, Sequence[str], None] = "indices_pc_09122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLA = "agente_trabajos"


def upgrade() -> None:
    """Crea la tabla y sus índices, solo lo que falte."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(TABLA):
        op.create_table(
            TABLA,
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("glosa_id", sa.Integer(), nullable=False),
            sa.Column("usuario_id", sa.Integer(), nullable=True),
            sa.Column("usuario_email", sa.String(length=200), nullable=True),
            sa.Column("modo", sa.String(length=20), server_default="asistido", nullable=False),
            sa.Column("estado", sa.String(length=40), server_default="RECIBIDO", nullable=False),
            sa.Column("activo", sa.Integer(), server_default="1", nullable=False),
            sa.Column("estado_glosa_previo", sa.String(length=50), nullable=True),
            sa.Column("workflow_previo", sa.String(length=50), nullable=True),
            sa.Column("nota_workflow_previo", sa.Text(), nullable=True),
            sa.Column("huella_inicial", sa.String(length=64), nullable=True),
            sa.Column("actualizado_en_glosa", sa.DateTime(timezone=True), nullable=True),
            sa.Column("plan_json", sa.Text(), nullable=True),
            sa.Column("resultado_json", sa.Text(), nullable=True),
            sa.Column("confianza", sa.Float(), nullable=True),
            sa.Column("riesgo", sa.String(length=10), nullable=True),
            sa.Column(
                "iniciado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.Column("terminado_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "actualizado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.Column("error_codigo", sa.String(length=60), nullable=True),
            sa.Column("error_mensaje", sa.String(length=500), nullable=True),
            sa.Column("aprobado_por", sa.String(length=200), nullable=True),
            sa.Column("aprobado_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("aprobacion_token_hash", sa.String(length=64), nullable=True),
            sa.Column("aprobacion_payload_hash", sa.String(length=64), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        inspector = sa.inspect(op.get_bind())
    hechos = {i["name"] for i in inspector.get_indexes(TABLA)}
    with op.batch_alter_table(TABLA, schema=None) as batch_op:
        if "ix_agente_trabajos_estado" not in hechos:
            batch_op.create_index("ix_agente_trabajos_estado", ["estado"], unique=False)
        if "ix_agente_trabajos_glosa_id" not in hechos:
            batch_op.create_index("ix_agente_trabajos_glosa_id", ["glosa_id"], unique=False)
        if "ux_agente_trabajos_glosa_activa" not in hechos:
            batch_op.create_index(
                "ux_agente_trabajos_glosa_activa",
                ["glosa_id"],
                unique=True,
                sqlite_where=sa.text("activo = 1"),
                postgresql_where=sa.text("activo = 1"),
            )


def downgrade() -> None:
    """No hace nada, a propósito, como `indices_pc_09122026`: la tabla es del modelo, y el
    arranque la vuelve a crear con create_all antes de Alembic. Quitarla al bajar dejaría
    la base distinta del modelo (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`)
    y borraría la historia de los trabajos del agente."""
