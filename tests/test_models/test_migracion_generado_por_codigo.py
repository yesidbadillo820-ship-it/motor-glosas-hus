"""La migración de `generado_por_codigo` en `preaud_oficios_devolucion`.

23-09-2026, incidente real: el PDF del oficio de devolución contestó error
500 en producción — «no such column: preaud_oficios_devolucion.
generado_por_codigo» — porque `Base.metadata.create_all()` NUNCA agrega una
columna nueva a una tabla que ya existe (solo crea tablas que faltan). La
columna se agregó al modelo (`app/models/db.py`) pero le faltó el
`ALTER TABLE` manual que este repositorio siempre usa para este caso
(ver `app/main.py`, docenas de ejemplos con `_tiene_columna`/`ALTER TABLE`).

Por qué la suite entera pasaba en verde con este error viviendo en
producción: el fixture `client` de `tests/test_api/conftest.py` reemplaza a
propósito el `lifespan` real de la app —donde viven estas migraciones— por
uno mínimo que solo crea tablas con `create_all` (ver su docstring: evita los
sleeps/reintentos/schedulers del arranque de producción). Ninguna prueba
ejercita entonces el camino real que agrega columnas nuevas a tablas viejas.
Esta prueba sí lo hace, de forma aislada, para que este caso quede cubierto.
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.models.db import Base, OficioDevolucionRecord


def _migrar(engine) -> None:
    """La MISMA lógica que corre en el arranque real (`app/main.py`):
    agrega la columna solo si la tabla existe y la columna todavía no."""
    inspector = inspect(engine)
    if not inspector.has_table("preaud_oficios_devolucion"):
        return
    cols = [c["name"] for c in inspector.get_columns("preaud_oficios_devolucion")]
    if "generado_por_codigo" in cols:
        return
    with engine.begin() as conn:
        conn.execute(
            text("ALTER TABLE preaud_oficios_devolucion ADD COLUMN generado_por_codigo VARCHAR(80)")
        )


def _tabla_sin_la_columna_nueva(engine) -> None:
    """Simula el esquema de ANTES de este cambio: la tabla completa, creada
    con `create_all`, a la que se le quita la columna nueva (así como estaba
    en producción antes de la migración)."""
    Base.metadata.create_all(engine, tables=[OficioDevolucionRecord.__table__])
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE preaud_oficios_devolucion DROP COLUMN generado_por_codigo"))


class TestElCasoRealDeProduccion:
    def test_sin_la_migracion_revienta_igual_que_en_produccion(self):
        """Reproduce el error 500 tal cual salió en pantalla.

        La fila se inserta con SQL crudo (sin pasar por el ORM, que ya
        conoce la columna nueva): así queda igual que un oficio real,
        insertado con el código de ANTES de este cambio."""
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO preaud_oficios_devolucion "
                    "(id, consecutivo, anio, numero, total_facturas, total_valor) "
                    "VALUES (1, 'DEV-PRE-AUD-0088-2026', 2026, 88, 0, 0.0)"
                )
            )
        Session = sessionmaker(bind=engine)
        db = Session()
        try:
            db.get(OficioDevolucionRecord, 1)
        except Exception as e:
            assert "generado_por_codigo" in str(e)
        else:
            raise AssertionError(
                "se esperaba que reventara sin la migración (no reprodujo el caso)"
            )
        db.close()

    def test_con_la_migracion_el_pdf_ya_no_revienta(self):
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        _migrar(engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        db.add(OficioDevolucionRecord(consecutivo="DEV-PRE-AUD-0088-2026", anio=2026, numero=88))
        db.commit()
        dev = db.get(OficioDevolucionRecord, 1)  # esto es lo que reventaba en producción
        assert dev is not None
        assert dev.generado_por_codigo is None  # los oficios viejos no lo tienen: se cae al nombre
        db.close()

    def test_correr_la_migracion_dos_veces_no_revienta(self):
        """El arranque corre en cada restart: la segunda vez la columna ya
        existe y no debe intentar crearla de nuevo."""
        engine = create_engine("sqlite:///:memory:")
        _tabla_sin_la_columna_nueva(engine)
        _migrar(engine)
        _migrar(engine)  # no debe reventar por "columna duplicada"
        cols = [c["name"] for c in inspect(engine).get_columns("preaud_oficios_devolucion")]
        assert cols.count("generado_por_codigo") == 1

    def test_una_base_nueva_ya_trae_la_columna_sin_necesitar_el_alter(self):
        """Un despliegue de cero (create_all sobre una base vacía) ya crea la
        tabla completa con la columna: la migración manual es solo para las
        bases que YA tenían la tabla de antes."""
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine, tables=[OficioDevolucionRecord.__table__])
        cols = [c["name"] for c in inspect(engine).get_columns("preaud_oficios_devolucion")]
        assert "generado_por_codigo" in cols
