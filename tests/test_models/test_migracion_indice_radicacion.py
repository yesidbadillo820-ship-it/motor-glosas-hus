"""El índice de `preaud_fuente_radicacion.factura`.

23-09-2026, caso real: la alerta de facturas sin enviar cruza esta tabla
contra `preaud_facturas` por `factura`. Sin índice, ese cruce recorre la
tabla entera — con miles de filas, el registro real mostró ese cruce
tardando hasta 144 segundos, dejando el motor sin atender a nadie más
mientras corría. `create_all()` no agrega un índice a una tabla que ya
existía (misma lección del hotfix de ayer, pero para un índice en vez de
una columna): hace falta el `CREATE INDEX IF NOT EXISTS` manual en
`app/main.py`.
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.models.db import Base, RadicacionCuentaRecord


def _migrar(engine) -> None:
    """La misma lógica del arranque real: crea el índice si la tabla existe."""
    inspector = inspect(engine)
    if not inspector.has_table("preaud_fuente_radicacion"):
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_preaud_fuente_radicacion_factura "
                "ON preaud_fuente_radicacion (factura)"
            )
        )


def _tabla_sin_el_indice_nuevo(engine) -> None:
    """El esquema de antes de este cambio: la tabla, pero sin el índice
    (el modelo viejo no tenía `index=True` en `factura`)."""
    Base.metadata.create_all(engine, tables=[RadicacionCuentaRecord.__table__])
    with engine.begin() as conn:
        conn.execute(text("DROP INDEX IF EXISTS ix_preaud_fuente_radicacion_factura"))


def _tiene_el_indice(engine) -> bool:
    nombres = {i["name"] for i in inspect(engine).get_indexes("preaud_fuente_radicacion")}
    return "ix_preaud_fuente_radicacion_factura" in nombres


class TestElIndiceSeCreaSolo:
    def test_sin_la_migracion_la_tabla_vieja_no_tiene_el_indice(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_el_indice_nuevo(engine)
        assert not _tiene_el_indice(engine)

    def test_con_la_migracion_queda_creado(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_el_indice_nuevo(engine)
        _migrar(engine)
        assert _tiene_el_indice(engine)

    def test_correrla_dos_veces_no_revienta(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_el_indice_nuevo(engine)
        _migrar(engine)
        _migrar(engine)  # no debe reventar por "índice duplicado"
        assert _tiene_el_indice(engine)

    def test_una_base_nueva_ya_trae_el_indice_sin_necesitar_el_create(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine, tables=[RadicacionCuentaRecord.__table__])
        assert _tiene_el_indice(engine)

    def test_las_consultas_de_verdad_siguen_funcionando_con_el_indice(self):
        """El índice no cambia lo que se puede consultar, solo qué tan
        rápido — esta prueba lo confirma insertando y leyendo una fila."""
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_el_indice_nuevo(engine)
        _migrar(engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        db.add(RadicacionCuentaRecord(factura="HUS0000900001", envio="1", valor=1000.0))
        db.commit()
        fila = (
            db.query(RadicacionCuentaRecord)
            .filter(RadicacionCuentaRecord.factura == "HUS0000900001")
            .one()
        )
        assert fila.envio == "1"
        db.close()
