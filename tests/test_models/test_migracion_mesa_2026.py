"""Las columnas del acta 2026 llegan a la base que ya estaba en producción.

06-10-2026: la mesa guarda ahora lo aceptado en trámite, el abogado, el
valor a refacturar y las firmas. `Base.metadata.create_all()` no agrega
columnas a una tabla que ya existe (el caso del 23-09, ver
`test_migracion_generado_por_codigo.py`): sin el ALTER TABLE del arranque,
la primera mesa que se abriera después de desplegar daría error 500.

La lista de columnas vive en `app.models.db.COLUMNAS_NUEVAS_MESA` y la usa
el arranque real (`app/main.py`). Esta prueba arma las tablas como estaban
ANTES, corre la misma lista y comprueba que la mesa vuelve a funcionar.
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.models.db import (
    COLUMNAS_NUEVAS_MESA,
    Base,
    MesaConciliacionRecord,
    MesaLineaRecord,
)

TABLAS = [MesaConciliacionRecord.__table__, MesaLineaRecord.__table__]


def _base_de_antes(engine) -> None:
    Base.metadata.create_all(engine, tables=TABLAS)
    with engine.begin() as conn:
        for tabla, columnas in COLUMNAS_NUEVAS_MESA.items():
            for nombre, _ddl in columnas:
                conn.execute(text(f"ALTER TABLE {tabla} DROP COLUMN {nombre}"))


def _migrar(engine) -> None:
    """La misma lógica del arranque real."""
    inspector = inspect(engine)
    with engine.begin() as conn:
        for tabla, columnas in COLUMNAS_NUEVAS_MESA.items():
            tiene = {c["name"] for c in inspector.get_columns(tabla)}
            for nombre, ddl in columnas:
                if nombre not in tiene:
                    conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {ddl}"))


def test_cada_columna_de_la_lista_existe_en_el_modelo():
    for tabla, columnas in COLUMNAS_NUEVAS_MESA.items():
        modelo = next(t for t in TABLAS if t.name == tabla)
        for nombre, _ddl in columnas:
            assert nombre in modelo.c, f"{tabla}.{nombre} no está en el modelo"


def test_la_base_vieja_vuelve_a_funcionar_con_la_migracion():
    engine = create_engine("sqlite:///:memory:")
    _base_de_antes(engine)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO mesas_conciliacion (id, estado) VALUES (1, 'ABIERTA')"))
        conn.execute(
            text(
                "INSERT INTO mesa_conciliacion_lineas (id, mesa_id, glosa_inicial) "
                "VALUES (1, 1, 25100)"
            )
        )
    _migrar(engine)
    _migrar(engine)  # correr dos veces no hace nada la segunda

    db = sessionmaker(bind=engine)()
    linea = db.query(MesaLineaRecord).one()
    assert linea.valor_aceptado_tramite in (0, None)
    assert linea.por_conciliar == 25100
    assert linea.pendiente == 25100
    linea.abogado = "GROW"
    linea.valor_refacturar = 5000
    mesa = db.query(MesaConciliacionRecord).one()
    mesa.firmas = '[{"nombre": "JOHAN"}]'
    db.commit()
    assert db.query(MesaLineaRecord).one().abogado == "GROW"
