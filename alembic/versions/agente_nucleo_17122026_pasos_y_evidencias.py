"""los pasos y la evidencia de los trabajos del agente de IA

Revision ID: agente_nucleo_17122026
Revises: agente_trabajos_17122026
Create Date: 2026-12-17 23:10:00

Qué es (17-12-2026). Fase 1 del agente de IA del motor (el núcleo), que Yesid pidió con
el «PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS» (G-80):

- `agente_pasos`: cada herramienta que corrió un trabajo, con la huella y el resumen de
  sus argumentos, el resumen de lo que salió, el estado y cuánto tardó (sección 5.3).
- `agente_evidencias`: cada prueba que el agente encontró, con su fuente, su página y la
  afirmación que sustenta (sección 5.4).

Sin datos de pacientes en ninguna de las dos. Mira antes de crear (alembic/README): el
arranque corre create_all antes que Alembic y puede encontrar las tablas hechas. No toca
ningún dato.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "agente_nucleo_17122026"
down_revision: Union[str, Sequence[str], None] = "agente_trabajos_17122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _crear_indice(tabla: str, nombre: str, columnas: list[str]) -> None:
    hechos = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(tabla)}
    if nombre not in hechos:
        with op.batch_alter_table(tabla, schema=None) as batch_op:
            batch_op.create_index(nombre, columnas, unique=False)


def upgrade() -> None:
    """Crea las dos tablas y sus índices, solo lo que falte."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("agente_pasos"):
        op.create_table(
            "agente_pasos",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("trabajo_id", sa.Integer(), nullable=False),
            sa.Column("orden", sa.Integer(), nullable=False),
            sa.Column("herramienta", sa.String(length=60), nullable=False),
            sa.Column("argumentos_hash", sa.String(length=64), nullable=True),
            sa.Column("argumentos_resumen", sa.String(length=500), nullable=True),
            sa.Column("resultado_resumen", sa.Text(), nullable=True),
            sa.Column("estado", sa.String(length=20), nullable=False),
            sa.Column("duracion_ms", sa.Integer(), nullable=True),
            sa.Column("tokens_entrada", sa.Integer(), nullable=True),
            sa.Column("tokens_salida", sa.Integer(), nullable=True),
            sa.Column("error_codigo", sa.String(length=60), nullable=True),
            sa.Column("error_mensaje", sa.String(length=500), nullable=True),
            sa.Column(
                "creado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    if not inspector.has_table("agente_evidencias"):
        op.create_table(
            "agente_evidencias",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("trabajo_id", sa.Integer(), nullable=False),
            sa.Column("tipo", sa.String(length=20), nullable=False),
            sa.Column("fuente", sa.String(length=200), nullable=False),
            sa.Column("referencia", sa.String(length=200), nullable=True),
            sa.Column("pagina", sa.Integer(), nullable=True),
            sa.Column("articulo", sa.String(length=100), nullable=True),
            sa.Column("cita_textual", sa.String(length=500), nullable=True),
            sa.Column("afirmacion_que_sustenta", sa.String(length=500), nullable=True),
            sa.Column("vigente_hasta", sa.Date(), nullable=True),
            sa.Column("verificada", sa.Integer(), server_default="0", nullable=False),
            sa.Column(
                "creado_en",
                sa.DateTime(timezone=True),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=True,
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _crear_indice("agente_pasos", "ix_agente_pasos_trabajo_id", ["trabajo_id"])
    _crear_indice("agente_evidencias", "ix_agente_evidencias_trabajo_id", ["trabajo_id"])


def downgrade() -> None:
    """No hace nada, a propósito, como `agente_trabajos_17122026`: las tablas son del
    modelo y el arranque las vuelve a crear con create_all antes de Alembic. Quitarlas al
    bajar dejaría la base distinta del modelo
    (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`) y borraría la historia de los
    trabajos del agente."""
