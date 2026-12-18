"""los lotes del agente de IA: responder una entidad completa

Revision ID: agente_lotes_entidad_18122026
Revises: agente_aprobaciones_17122026
Create Date: 2026-12-18 08:30:00

Qué es (18-12-2026). Fase 6 del agente de IA del motor (G-81). Yesid: «que entre el gestor
pueda seleccionar digamos sanitas [...] así de esta manera el gestor no tendría que estar
haciéndolo uno a uno las facturas».

- `agente_lotes_por_entidad`: un lote por entidad. Qué glosas trae, qué pasó con cada una al
  prepararla (para seguir donde iba si el motor se reinicia), el Excel que mandó la
  entidad (solo hasta el envío), el GI y el resultado del envío.

Sin datos de pacientes en el avance. Mira antes de crear (alembic/README): el arranque
corre create_all antes que Alembic y puede encontrar la tabla hecha. No toca ningún dato.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "agente_lotes_entidad_18122026"
down_revision: Union[str, Sequence[str], None] = "agente_aprobaciones_17122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Crea la tabla y su índice, solo lo que falte."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("agente_lotes_por_entidad"):
        op.create_table(
            "agente_lotes_por_entidad",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("entidad", sa.String(length=200), nullable=False),
            sa.Column("creado_por", sa.String(length=200), nullable=False),
            sa.Column(
                "creado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("estado", sa.String(length=20), server_default="ARMADO", nullable=False),
            sa.Column("glosa_ids_json", sa.Text(), server_default="[]", nullable=False),
            sa.Column("avance_json", sa.Text(), server_default="{}", nullable=False),
            sa.Column("excel_nombre", sa.String(length=200), nullable=True),
            sa.Column("excel", sa.LargeBinary(), nullable=True),
            sa.Column("gi", sa.String(length=40), nullable=True),
            sa.Column("enviado_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resultado", sa.String(length=1000), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
    hechos = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("agente_lotes_por_entidad")}
    if "ix_agente_lotes_por_entidad_creado_por" not in hechos:
        with op.batch_alter_table("agente_lotes_por_entidad", schema=None) as batch_op:
            batch_op.create_index(
                "ix_agente_lotes_por_entidad_creado_por", ["creado_por"], unique=False
            )


def downgrade() -> None:
    """No hace nada, a propósito, como las de las fases 1 y 4: la tabla es del modelo y el
    arranque la vuelve a crear con create_all antes de Alembic. Quitarla al bajar dejaría la
    base distinta del modelo (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`)."""
