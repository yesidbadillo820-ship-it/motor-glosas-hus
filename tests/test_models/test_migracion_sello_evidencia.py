"""Las columnas del sello de la evidencia llegan a la base del PC (F2, PU-32).

`Base.metadata.create_all()` no agrega columnas a una tabla que ya existe: la base
del PC tiene `conceptos_glosa` e `historial` de antes, y sin el `ALTER TABLE` del
arranque (`app/arranque/ciclo.py`) el motor se cae con «no such column» (así pasó
el 23-09-2026, ver `test_migracion_generado_por_codigo.py`).

Lo que se cuida:
  · cada columna nueva está en la lista de migraciones del arranque, con su tipo;
  · sobre una tabla vieja, esos `ALTER TABLE` dejan la base lista para guardar y
    leer el sello.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.models.db import ConceptoGlosaRecord

RAIZ = Path(__file__).resolve().parents[2]
CICLO = (RAIZ / "app" / "arranque" / "ciclo.py").read_text(encoding="utf-8")

COLUMNAS_DEL_ITEM = (
    ("sello_evidencia", "VARCHAR(16)"),
    ("sello_motivo", "TEXT"),
    ("sello_soportes", "TEXT"),
    ("sello_huella", "VARCHAR(64)"),
    ("sello_en", "TIMESTAMP WITH TIME ZONE"),
)


def test_cada_columna_nueva_tiene_su_migracion():
    for columna, tipo in COLUMNAS_DEL_ITEM:
        assert f'("{columna}", "{tipo}")' in CICLO, columna
        assert columna in ConceptoGlosaRecord.__table__.columns
    assert '("veredicto_sello", "TEXT")' in CICLO


def test_una_tabla_vieja_queda_lista_para_el_sello(tmp_path):
    motor = create_engine(f"sqlite:///{(tmp_path / 'vieja.db').as_posix()}")
    with motor.begin() as conn:
        # La tabla como estaba antes de F2 (solo las columnas que hacen falta aquí).
        conn.execute(
            text(
                "CREATE TABLE conceptos_glosa (id INTEGER PRIMARY KEY, glosa_id INTEGER, "
                "oid_dgh VARCHAR(50), consecutivo_dgh VARCHAR(50), factura VARCHAR(50), "
                "codigo_glosa VARCHAR(20), codigo_syscafe VARCHAR(20), nombre_glosa TEXT, "
                "cups_codigo VARCHAR(50), cups_descripcion TEXT, centro_costo VARCHAR(200), "
                "valor_objetado FLOAT, observacion_eps TEXT, dictamen_html TEXT, score FLOAT, "
                "respondido_en TIMESTAMP, respondido_por VARCHAR(200), creado_en TIMESTAMP)"
            )
        )
        conn.execute(text("INSERT INTO conceptos_glosa (id, glosa_id) VALUES (1, 10)"))
        # Lo mismo que hace el arranque: solo las que faltan.
        tiene = {c["name"] for c in inspect(conn).get_columns("conceptos_glosa")}
        for columna, tipo in COLUMNAS_DEL_ITEM:
            if columna not in tiene:
                conn.execute(text(f"ALTER TABLE conceptos_glosa ADD COLUMN {columna} {tipo}"))
    s = sessionmaker(bind=motor)()
    try:
        item = s.get(ConceptoGlosaRecord, 1)
        assert item.sello_evidencia is None  # el ítem viejo queda «sin sello»
        item.sello_evidencia = "VERIFICADO"
        item.sello_huella = "a" * 64
        s.commit()
        s.expire_all()
        assert s.get(ConceptoGlosaRecord, 1).sello_evidencia == "VERIFICADO"
    finally:
        s.close()
        motor.dispose()
