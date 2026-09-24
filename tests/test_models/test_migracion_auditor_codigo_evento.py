"""La migración de `auditor_codigo` en `preaud_factura_eventos`.

23-09-2026, caso real: el PDF del oficio de devolución mostró "EDGAR SILVA"
(el nombre real) en vez de un código, en una entidad entregada a
Facturación. La causa no fue un defecto del código de reconstrucción por
nombre —ese ya funcionaba bien—: "EDGAR SILVA" resultó ser el nombre de
DOS cuentas a la vez (`carterahus02` y `devoluciones1`), el mismo tipo de
ambigüedad que ya se conocía del "EQUIPO ASEGURADORAS". Reconstruir el
código DESPUÉS del hecho, buscando solo por nombre, no puede distinguir
cuál de las dos decidió — por diseño, se niega a adivinar.

La solución de fondo: guardar el código en el propio evento, al momento en
que se crea (cuando sí se sabe con certeza qué cuenta está actuando), en
vez de reconstruirlo después. Esta prueba cubre la migración de esa columna
nueva con el mismo patrón de siempre: `Base.metadata.create_all()` NUNCA
agrega una columna a una tabla que ya existe, así que hace falta el
`ALTER TABLE` manual (`app/main.py`) — sin él, cada intento de leer un
evento de factura revienta con «no such column».
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.models.db import Base, FacturaEventoRecord


def _migrar(engine) -> None:
    """La MISMA lógica que corre en el arranque real (`app/main.py`)."""
    inspector = inspect(engine)
    if not inspector.has_table("preaud_factura_eventos"):
        return
    cols = [c["name"] for c in inspector.get_columns("preaud_factura_eventos")]
    if "auditor_codigo" in cols:
        return
    with engine.begin() as conn:
        conn.execute(
            text("ALTER TABLE preaud_factura_eventos ADD COLUMN auditor_codigo VARCHAR(80)")
        )


def _tabla_sin_la_columna_nueva(engine) -> None:
    """El esquema de antes de este cambio: la tabla completa, sin la columna."""
    Base.metadata.create_all(engine, tables=[FacturaEventoRecord.__table__])
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE preaud_factura_eventos DROP COLUMN auditor_codigo"))


class TestElCasoRealDeEdgarSilva:
    def test_sin_la_migracion_revienta_igual_que_en_produccion(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO preaud_factura_eventos "
                    "(id, factura_id, factura, tipo_evento, subsanacion_num, ronda, auditor) "
                    "VALUES (1, 1, 'HUS0000560475', 'DEVUELTA', 0, 1, 'EDGAR SILVA')"
                )
            )
        Session = sessionmaker(bind=engine)
        db = Session()
        try:
            db.get(FacturaEventoRecord, 1)
        except Exception as e:
            assert "auditor_codigo" in str(e)
        else:
            raise AssertionError(
                "se esperaba que reventara sin la migración (no reprodujo el caso)"
            )
        db.close()

    def test_con_la_migracion_no_revienta_y_los_eventos_viejos_quedan_sin_codigo(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        _migrar(engine)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO preaud_factura_eventos "
                    "(id, factura_id, factura, tipo_evento, subsanacion_num, ronda, auditor) "
                    "VALUES (1, 1, 'HUS0000560475', 'DEVUELTA', 0, 1, 'EDGAR SILVA')"
                )
            )
        Session = sessionmaker(bind=engine)
        db = Session()
        evento = db.get(FacturaEventoRecord, 1)
        assert evento is not None
        assert evento.auditor == "EDGAR SILVA"
        # El evento viejo no tiene el código: el PDF lo reconstruye por
        # nombre, con el riesgo de ambigüedad de siempre. Los eventos NUEVOS
        # (creados después de la migración) sí lo traen directo.
        assert evento.auditor_codigo is None
        db.close()

    def test_correr_la_migracion_dos_veces_no_revienta(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        _migrar(engine)
        _migrar(engine)
        cols = [c["name"] for c in inspect(engine).get_columns("preaud_factura_eventos")]
        assert cols.count("auditor_codigo") == 1

    def test_una_base_nueva_ya_trae_la_columna_sin_necesitar_el_alter(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine, tables=[FacturaEventoRecord.__table__])
        cols = [c["name"] for c in inspect(engine).get_columns("preaud_factura_eventos")]
        assert "auditor_codigo" in cols
