"""Auditoría jun-2026 P2 #10: índices para los caminos calientes de
historial — creado_en (orden de /historial), factura (responder por
factura) y workflow_state (tablero de workflow).

Dos mecanismos que deben converger con los MISMOS nombres:
  - GlosaRecord.__table_args__ → DBs nuevas vía create_all().
  - _INDICES_HISTORIAL en app/main.py → DBs pre-existentes vía
    CREATE INDEX IF NOT EXISTS en el lifespan.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.db import GlosaRecord  # registra historial en Base.metadata

INDICES_ESPERADOS = {
    "ix_historial_creado_en": ["creado_en"],
    "ix_historial_factura": ["factura"],
    "ix_historial_workflow_state": ["workflow_state"],
    # 24-10-2026: el seguimiento del lote masivo busca por radicado cada 2 s.
    "ix_historial_numero_radicado": ["numero_radicado"],
    # 11-11-2026: el mes de las cuentas va por la fecha de llegada de la glosa,
    # y el encabezado lo pide cada 30 s.
    "ix_historial_fecha_recepcion": ["fecha_recepcion"],
    # 23-11-2026 (PN-82): cada análisis de un concepto busca la glosa que ya lo
    # contesta.
    "ix_historial_responde_concepto": ["responde_concepto_id"],
}


@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    try:
        yield eng
    finally:
        eng.dispose()


def _indices_de_historial(engine) -> dict[str, list[str]]:
    return {ix["name"]: list(ix["column_names"]) for ix in inspect(engine).get_indexes("historial")}


class TestIndicesEnModelo:
    def test_create_all_crea_los_indices(self, engine):
        """DB nueva: create_all() debe dejar los 3 índices declarados
        en GlosaRecord.__table_args__."""
        Base.metadata.create_all(bind=engine)
        indices = _indices_de_historial(engine)
        for nombre, columnas in INDICES_ESPERADOS.items():
            assert nombre in indices, f"falta índice {nombre} (hay: {sorted(indices)})"
            assert indices[nombre] == columnas


class TestIndicesLifespanIdempotentes:
    def test_ddl_del_lifespan_repone_indices_en_tabla_preexistente(self, engine):
        """DB pre-existente SIN los índices (simulada borrándolos): el
        mismo DDL que corre el lifespan debe crearlos."""
        from app.main import _INDICES_HISTORIAL

        # El constante del lifespan debe cubrir exactamente los esperados
        assert {n: [c] for n, c in _INDICES_HISTORIAL} == INDICES_ESPERADOS

        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        try:
            for nombre in INDICES_ESPERADOS:
                db.execute(text(f"DROP INDEX {nombre}"))
            db.commit()
            assert not (set(INDICES_ESPERADOS) & set(_indices_de_historial(engine)))

            # Mismo loop que el lifespan (app/main.py)
            for _ix_nombre, _ix_col in _INDICES_HISTORIAL:
                db.execute(
                    text(f"CREATE INDEX IF NOT EXISTS {_ix_nombre} ON historial ({_ix_col})")
                )
                db.commit()
        finally:
            db.close()

        indices = _indices_de_historial(engine)
        for nombre, columnas in INDICES_ESPERADOS.items():
            assert nombre in indices
            assert indices[nombre] == columnas

    def test_ddl_es_idempotente_sobre_db_ya_indexada(self, engine):
        """Correr el DDL del lifespan sobre una DB que YA tiene los índices
        (creados por create_all) no debe fallar — es el caso de cada boot."""
        from app.main import _INDICES_HISTORIAL

        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        try:
            for _ in range(2):  # dos boots seguidos
                for _ix_nombre, _ix_col in _INDICES_HISTORIAL:
                    db.execute(
                        text(f"CREATE INDEX IF NOT EXISTS {_ix_nombre} ON historial ({_ix_col})")
                    )
                    db.commit()
        finally:
            db.close()

        assert set(INDICES_ESPERADOS) <= set(_indices_de_historial(engine))


class TestLasConsultasQueLosNecesitan:
    """24-10-2026, inventario con evidencia: dos consultas frecuentes recorrían
    toda la tabla de glosas. Se mira el plan de SQLite, en una base en disco
    y con un historial ya existente, como el del PC."""

    @staticmethod
    def _plan(engine, consulta) -> str:
        sql = str(consulta.statement.compile(engine, compile_kwargs={"literal_binds": True}))
        with engine.connect() as c:
            return " ".join(str(f) for f in c.exec_driver_sql("EXPLAIN QUERY PLAN " + sql))

    @pytest.fixture
    def en_disco(self, tmp_path):
        eng = create_engine(f"sqlite:///{tmp_path / 'motor.db'}")
        Base.metadata.create_all(bind=eng)
        try:
            yield eng
        finally:
            eng.dispose()

    def test_el_aviso_de_factura_ya_cargada(self, en_disco):
        from app.repositories.glosa_repository import buscar_duplicados_factura

        from sqlalchemy import event

        s = sessionmaker(bind=en_disco)()
        planes = []

        @event.listens_for(en_disco, "before_cursor_execute")
        def plan(conn, cursor, sentencia, parametros, *a):
            # Solo el SELECT: el EXPLAIN de abajo también pasa por acá.
            if sentencia.lstrip().upper().startswith("SELECT") and "upper(trim(" in sentencia:
                planes.append(
                    " ".join(
                        str(f)
                        for f in conn.exec_driver_sql(
                            "EXPLAIN QUERY PLAN " + sentencia, parametros
                        ).fetchall()
                    )
                )

        buscar_duplicados_factura(s, " hus0000542497 ")
        s.close()
        assert planes and "ix_historial_factura_norm" in planes[0], planes

    def test_el_seguimiento_del_lote_por_radicado(self, en_disco):
        s = sessionmaker(bind=en_disco)()
        q = s.query(GlosaRecord).filter(GlosaRecord.numero_radicado == "RAD-1")
        assert "ix_historial_numero_radicado" in self._plan(en_disco, q)
        s.close()

    def test_el_lifespan_lo_crea_en_una_base_que_ya_existe(self, en_disco):
        from app.main import SQL_INDICE_FACTURA_NORMALIZADA

        with en_disco.begin() as c:
            c.exec_driver_sql("DROP INDEX ix_historial_factura_norm")
            c.exec_driver_sql(SQL_INDICE_FACTURA_NORMALIZADA)
            c.exec_driver_sql(SQL_INDICE_FACTURA_NORMALIZADA)  # cada arranque: sin error
            nombres = {f[1] for f in c.exec_driver_sql("PRAGMA index_list('historial')").fetchall()}
        assert "ix_historial_factura_norm" in nombres


class TestElOrdenDeLaBandeja:
    """23-11-2026, T4.2 del encargo del 23-11: la lista de la bandeja ordena por
    (fecha base vacía), fecha base, id DESC. Sin un índice con esas MISMAS tres partes,
    SQLite ordenaba toda la tabla en cada página («USE TEMP B-TREE FOR ORDER BY»). El
    índice que traía el encargo, sin la primera parte, tampoco lo usaba la base: se
    comprobó con el mismo EXPLAIN."""

    @pytest.fixture
    def en_disco(self, tmp_path):
        eng = create_engine(f"sqlite:///{tmp_path / 'motor.db'}")
        Base.metadata.create_all(bind=eng)
        try:
            yield eng
        finally:
            eng.dispose()

    @staticmethod
    def _plan_de_la_lista(engine) -> str:
        from sqlalchemy import event

        from app.models.db import UsuarioRecord
        from app.services import bandeja_glosas as svc

        s = sessionmaker(bind=engine)()
        s.add(
            UsuarioRecord(email="coord@prueba.local", nombre="COORD", rol="COORDINADOR", activo=1)
        )
        s.commit()
        coord = s.query(UsuarioRecord).one()
        capturadas = []

        def anotar(conn, cursor, sql, params, *a):
            if "ORDER BY" in sql and "LIMIT" in sql and "historial" in sql:
                capturadas.append((sql, params))

        event.listen(engine, "before_cursor_execute", anotar)
        try:
            svc.lista(s, coord, alcance="todas", vista="abiertas", pagina=1, por_pagina=30)
        finally:
            event.remove(engine, "before_cursor_execute", anotar)
            s.close()
        sql, params = capturadas[0]
        with engine.connect() as c:
            return " | ".join(
                str(f[-1]) for f in c.exec_driver_sql("EXPLAIN QUERY PLAN " + sql, params)
            )

    def test_la_lista_usa_el_indice_y_no_ordena_toda_la_tabla(self, en_disco):
        plan = self._plan_de_la_lista(en_disco)
        assert "ix_glosa_orden_bandeja" in plan, plan
        assert "TEMP B-TREE" not in plan, plan

    def test_sin_el_indice_ordenaba_toda_la_tabla(self, en_disco):
        """La prueba de que el índice es lo que cambia el plan."""
        with en_disco.begin() as c:
            c.exec_driver_sql("DROP INDEX ix_glosa_orden_bandeja")
        assert "USE TEMP B-TREE FOR ORDER BY" in self._plan_de_la_lista(en_disco)

    def test_el_lifespan_lo_crea_en_una_base_que_ya_existe(self, en_disco):
        from app.main import SQL_INDICE_ORDEN_BANDEJA

        with en_disco.begin() as c:
            c.exec_driver_sql("DROP INDEX ix_glosa_orden_bandeja")
            c.exec_driver_sql(SQL_INDICE_ORDEN_BANDEJA)
            c.exec_driver_sql(SQL_INDICE_ORDEN_BANDEJA)  # cada arranque: sin error
        assert "ix_glosa_orden_bandeja" in self._plan_de_la_lista(en_disco)

    def test_el_del_arranque_es_el_mismo_del_modelo(self):
        """Los dos caminos tienen que dar el mismo índice: si uno cambia y el otro no,
        las bases viejas y las nuevas quedarían distintas."""
        from sqlalchemy.schema import CreateIndex

        from app.main import SQL_INDICE_ORDEN_BANDEJA

        (ix,) = [i for i in GlosaRecord.__table__.indexes if i.name == "ix_glosa_orden_bandeja"]
        del_modelo = str(CreateIndex(ix).compile(create_engine("sqlite://")))
        del_arranque = SQL_INDICE_ORDEN_BANDEJA.replace("IF NOT EXISTS ", "")
        assert " ".join(del_modelo.split()) == " ".join(del_arranque.split())
