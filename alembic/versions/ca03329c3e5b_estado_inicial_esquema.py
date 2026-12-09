"""estado_inicial_esquema

Revision ID: ca03329c3e5b
Revises:
Create Date: 2026-05-20 15:21:20.110207

08-12-2026 (Fase 4.1 de la auditoría): esta migración se generó comparando una
base ya hecha con el modelo, y por eso daba por hecho que la tabla `usuarios`
existía. Sobre una base vacía reventaba («no such table: usuarios»), y así
ninguna base se podía construir desde cero con Alembic. Ahora mira antes de
quitar: hace lo mismo donde las columnas existen, y nada donde no.
La base completa la construye la migración siguiente (`base_08122026`).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ca03329c3e5b'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columnas_de_usuarios() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('usuarios'):
        return set()
    return {c['name'] for c in inspector.get_columns('usuarios')}


def upgrade() -> None:
    """Upgrade schema."""
    columnas = _columnas_de_usuarios()
    for columna in ('nota_workflow', 'workload'):
        if columna in columnas:
            op.drop_column('usuarios', columna)


def downgrade() -> None:
    """Downgrade schema."""
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('usuarios'):
        return
    columnas = _columnas_de_usuarios()
    if 'workload' not in columnas:
        op.add_column('usuarios', sa.Column('workload', sa.INTEGER(), server_default=sa.text('(100)'), nullable=True))
    if 'nota_workflow' not in columnas:
        op.add_column('usuarios', sa.Column('nota_workflow', sa.TEXT(), nullable=True))
