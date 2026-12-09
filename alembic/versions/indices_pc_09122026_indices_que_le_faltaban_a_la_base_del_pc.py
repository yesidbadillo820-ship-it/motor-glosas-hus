"""los cuatro índices que le faltaban a la base del PC

Revision ID: indices_pc_09122026
Revises: base_08122026
Create Date: 2026-12-09 09:00:00

Qué es (09-12-2026). Al arrancar, el motor sella en base_08122026 la base del PC
de cartera, que nunca tuvo Alembic: anota que ya está en ese punto, sin tocar
nada (app/arranque/esquema_alembic.py). El sello daba por hecho que create_all y
los ALTER del arranque habían dejado esa base con todo lo de base_08122026.

No era así. COMPARAR_LA_BASE.cmd, corrido en el PC el 09-12-2026, mostró cuatro
índices del modelo que esa base nunca tuvo. create_all no le agrega un índice a
una tabla que ya existe, y ningún ALTER del arranque los creaba:

- ix_glosas_adres_cuenta_valor, ix_glosas_adres_glosa_total e
  ix_glosas_adres_requiere_asignacion: sus columnas llegaron al modelo el
  04-08-2026 con index=True (commit 63d297ca8), cuando la tabla ya existía en
  el PC;
- ix_mesa_conciliacion_lineas_glosa_id.

Esta migración los crea, y solo los que no estén. En una base nueva ya los creó
base_08122026 (o create_all, en el arranque), y aquí no pasa nada. No toca
ningún dato.

No se deshace: los cuatro son parte de base_08122026. Quitarlos al bajar dejaría
la base en ese punto sin algo que ese punto tiene.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "indices_pc_09122026"
down_revision: Union[str, Sequence[str], None] = "base_08122026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

#: (índice, tabla, columna), tal como los define el modelo (app/models/db.py).
INDICES = (
    ("ix_glosas_adres_cuenta_valor", "glosas_adres", "cuenta_valor"),
    ("ix_glosas_adres_glosa_total", "glosas_adres", "glosa_total"),
    ("ix_glosas_adres_requiere_asignacion", "glosas_adres", "requiere_asignacion"),
    ("ix_mesa_conciliacion_lineas_glosa_id", "mesa_conciliacion_lineas", "glosa_id"),
)


def upgrade() -> None:
    """Crea los índices que falten (mirar antes de crear, como pide alembic/README)."""
    inspector = sa.inspect(op.get_bind())
    for nombre, tabla, columna in INDICES:
        if not inspector.has_table(tabla):
            continue  # la tabla la crean base_08122026 o create_all; sin ella no hay índice
        if nombre not in {i["name"] for i in inspector.get_indexes(tabla)}:
            op.create_index(nombre, tabla, [columna], unique=False)


def downgrade() -> None:
    """No hace nada, a propósito: los cuatro índices son parte de base_08122026."""
