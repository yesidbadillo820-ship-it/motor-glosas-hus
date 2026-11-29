"""Los índices que el arranque les pone a las bases que ya existían.

Salió de `app/main.py` el 28-11-2026 (F1), tal cual. `app/main.py` los sigue
entregando: `from app.main import SQL_INDICE_ORDEN_BANDEJA` sigue sirviendo.
"""

# Índices calientes de historial, creados de forma idempotente en el
# lifespan (CREATE INDEX IF NOT EXISTS) porque create_all() no agrega
# índices a tablas pre-existentes. Los nombres DEBEN coincidir con los
# Index() declarados en GlosaRecord.__table_args__ (app/models/db.py)
# para que ambos mecanismos converjan sin duplicados.
_INDICES_HISTORIAL = [
    ("ix_historial_creado_en", "creado_en"),
    ("ix_historial_fecha_recepcion", "fecha_recepcion"),
    ("ix_historial_factura", "factura"),
    ("ix_historial_workflow_state", "workflow_state"),
    ("ix_historial_numero_radicado", "numero_radicado"),
    ("ix_historial_responde_concepto", "responde_concepto_id"),
]

SQL_INDICE_FACTURA_NORMALIZADA = (
    "CREATE INDEX IF NOT EXISTS ix_historial_factura_norm ON historial (upper(trim(factura)))"
)

# 23-11-2026 (T4.2 del encargo): el orden de la bandeja, con las MISMAS tres partes
# del ORDER BY de `bandeja_glosas.lista`. Es el mismo Index() de
# GlosaRecord.__table_args__ («ix_glosa_orden_bandeja»), que lo crea en las bases nuevas.
SQL_INDICE_ORDEN_BANDEJA = (
    "CREATE INDEX IF NOT EXISTS ix_glosa_orden_bandeja ON historial ("
    "coalesce(fecha_recepcion, fecha_radicacion_factura) IS NULL, "
    "coalesce(fecha_recepcion, fecha_radicacion_factura), id DESC)"
)
