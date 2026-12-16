"""La Bandeja con una lista de facturas pegada (E1 del lote, 16-12-2026).

Yesid, 16-12-2026, con el Excel de Cartera de las facturas por vencer: que el motor «lea
el excel, identifique el problema de cada glosa, encuentre la solución y radique por
lote». El primer paso: pegar la columna de facturas del Excel en la Bandeja y ver solo
esas, con lo que pasó con cada una (en esta pestaña, en otra, o no está).

Las facturas, los pacientes y los correos de aquí son inventados.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services.bandeja_glosas import MAX_FACTURAS_PEGADAS, facturas_de_la_lista

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
OTRO = dict(id=8, email="gestora.dos@hus.gov.co", nombre="Gestora Dos", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app
    from app.services import bandeja_glosas

    bandeja_glosas.olvidar_resumen()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    cliente = TestClient(app, raise_server_exceptions=False)

    def _como(usuario: dict):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**usuario)
        return cliente

    yield _como
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)
    bandeja_glosas.olvidar_resumen()


def _glosa(db, factura, **kw) -> GlosaRecord:
    base = dict(
        eps="SANITAS",
        paciente="PACIENTE DE PRUEBA",
        factura=factura,
        codigo_glosa="CO2301",
        valor_objetado=100000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="PENDIENTE",
        creado_en=ahora_utc(),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


# ── Leer la lista pegada ─────────────────────────────────────────────────────────────


class TestLaListaPegada:
    def test_la_columna_del_excel_tal_cual(self):
        pegado = "HUS0000585496\r\nHUS0000582761\r\n\r\nHUS0000583503\r\n"
        assert facturas_de_la_lista(pegado) == ["HUS0000585496", "HUS0000582761", "HUS0000583503"]

    def test_cualquier_forma_de_la_factura_y_sin_repetir(self):
        pegado = "hus585496, 585496; HUS-585335\tHUS0000585496 HUS_580254"
        assert facturas_de_la_lista(pegado) == ["HUS0000585496", "HUS0000585335", "HUS0000580254"]

    def test_lo_que_no_es_una_factura_no_cuenta(self):
        pegado = "FACTURA SANITAS 16/12/2026 18.992.698 $14.100 123 HUS0000585496"
        assert facturas_de_la_lista(pegado) == ["HUS0000585496"]

    def test_vacio(self):
        assert facturas_de_la_lista("") == [] and facturas_de_la_lista(None) == []

    def test_hasta_el_tope(self):
        pegado = " ".join(str(500000 + i) for i in range(MAX_FACTURAS_PEGADAS + 50))
        assert len(facturas_de_la_lista(pegado)) == MAX_FACTURAS_PEGADAS


# ── La lista de la Bandeja ───────────────────────────────────────────────────────────


class TestLaBandejaConLaLista:
    def test_solo_las_pegadas_y_lo_que_paso_con_cada_una(self, como, db_session):
        a = _glosa(db_session, "HUS0000585496")
        b = _glosa(db_session, "HUS582761")  # guardada en la forma corta
        _glosa(db_session, "HUS0000583503", estado="LEVANTADA")  # cerrada: otra pestaña
        _glosa(db_session, "HUS0000599999")  # no se pegó
        pegado = "HUS0000585496\nHUS0000582761\nHUS0000583503\nHUS0000585876"
        r = como(GESTOR).get("/bandeja-glosas", params={"facturas": pegado})
        assert r.status_code == 200, r.text
        d = r.json()
        assert sorted(i["id"] for i in d["items"]) == sorted([a.id, b.id])
        lote = dict(d["lista_pegada"])
        # E2: las glosas de esta pestaña, para «Analizar estas N».
        assert sorted(lote.pop("glosas")) == sorted([a.id, b.id])
        assert lote == {
            "pedidas": 4,
            "en_esta_vista": 2,
            "en_otra_vista": 1,
            "no_estan": ["HUS0000585876"],
            "tope": MAX_FACTURAS_PEGADAS,
        }

    def test_en_todas_sale_tambien_la_cerrada(self, como, db_session):
        _glosa(db_session, "HUS0000585496")
        cerrada = _glosa(db_session, "HUS0000583503", estado="LEVANTADA")
        d = (
            como(GESTOR)
            .get("/bandeja-glosas", params={"facturas": "HUS0000583503", "vista": "todas"})
            .json()
        )
        assert [i["id"] for i in d["items"]] == [cerrada.id]
        assert d["lista_pegada"]["en_esta_vista"] == 1

    def test_el_gestor_no_ve_la_del_otro_ni_con_la_lista(self, como, db_session):
        _glosa(
            db_session, "HUS0000585496", auditor_email=OTRO["email"], gestor_nombre="Gestora Dos"
        )
        d = como(GESTOR).get("/bandeja-glosas", params={"facturas": "HUS0000585496"}).json()
        assert d["items"] == []
        assert d["lista_pegada"]["no_estan"] == ["HUS0000585496"]
        # Coordinación sí la ve.
        d = como(COORDINACION).get(
            "/bandeja-glosas", params={"facturas": "HUS0000585496", "alcance": "todas"}
        )
        assert d.json()["lista_pegada"]["en_esta_vista"] == 1

    def test_sin_lista_todo_sigue_igual(self, como, db_session):
        _glosa(db_session, "HUS0000585496")
        _glosa(db_session, "HUS0000599999")
        d = como(GESTOR).get("/bandeja-glosas").json()
        assert d["total"] == 2 and d["lista_pegada"] is None

    def test_las_cifras_de_las_pestanas_son_las_de_la_lista(self, como, db_session):
        _glosa(db_session, "HUS0000585496")
        _glosa(db_session, "HUS0000599999")
        _glosa(db_session, "HUS0000599998")
        todas = como(GESTOR).get("/bandeja-glosas/resumen").json()
        assert todas["abiertas"]["glosas"] == 3
        lote = como(GESTOR).get("/bandeja-glosas/resumen", params={"facturas": "585496"}).json()
        assert lote["abiertas"]["glosas"] == 1
        # Y la cifra de siempre no se pisó con la de la lista (la caché no la guarda).
        assert como(GESTOR).get("/bandeja-glosas/resumen").json()["abiertas"]["glosas"] == 3

    def test_la_pagina_de_una_glosa_dentro_de_la_lista(self, como, db_session):
        dentro = _glosa(db_session, "HUS0000585496")
        fuera = _glosa(db_session, "HUS0000599999")
        c = como(GESTOR)
        r = c.get(
            "/bandeja-glosas/ubicacion", params={"glosa": dentro.id, "facturas": "HUS0000585496"}
        ).json()
        assert r["pagina"] == 1 and r["total"] == 1
        r = c.get(
            "/bandeja-glosas/ubicacion", params={"glosa": fuera.id, "facturas": "HUS0000585496"}
        ).json()
        assert r["pagina"] == 0

    def test_una_lista_demasiado_larga_se_rechaza(self, como, db_session):
        r = como(GESTOR).get("/bandeja-glosas", params={"facturas": "1" * 5000})
        assert r.status_code == 422


class TestLasGlosasParaAnalizar:
    """E2 del lote: «Analizar estas N» lleva las glosas de la pestaña, en el orden de la
    bandeja (las que la página de siempre analiza una tras otra)."""

    def test_en_el_orden_de_la_lista_y_solo_las_de_la_pestana(self, como, db_session):
        a = _glosa(db_session, "HUS0000585496")
        b = _glosa(db_session, "HUS0000582761")
        _glosa(db_session, "HUS0000583503", estado="LEVANTADA")  # cerrada: no va en «Abiertas»
        d = (
            como(GESTOR)
            .get(
                "/bandeja-glosas",
                params={"facturas": "HUS0000585496 HUS0000582761 HUS0000583503"},
            )
            .json()
        )
        assert d["lista_pegada"]["glosas"] == [i["id"] for i in d["items"]]
        assert sorted(d["lista_pegada"]["glosas"]) == sorted([a.id, b.id])

    def test_sin_lista_no_hay_glosas_que_ofrecer(self, como, db_session):
        _glosa(db_session, "HUS0000585496")
        assert como(GESTOR).get("/bandeja-glosas").json()["lista_pegada"] is None
