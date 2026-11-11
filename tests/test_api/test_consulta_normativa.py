"""Tests de los endpoints de consulta normativa.

La UI (panel Consulta Normativa) ya llamaba a estos endpoints, pero el
backend solo tenía /normas/export.json → el panel daba 404 ("de lujo, no
genera nada funcional" — feedback Yesid). Estos tests fijan el contrato:

  POST /consulta-normativa          → buscar en la biblioteca
  GET  /consulta-normativa/normas   → índice de normas
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="auditor@hus.com", nombre="A", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class TestBuscarBiblioteca:
    def test_busqueda_historia_clinica(self, client):
        r = client.post("/consulta-normativa", json={"pregunta": "historia clinica", "limite": 5})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total_encontrados"] >= 1
        # La Res. 1995/1999 (HC) debe estar entre los resultados
        nombres = " ".join(x["norma"] for x in d["resultados"])
        assert "1995" in nombres

    def test_cada_resultado_tiene_contrato(self, client):
        r = client.post("/consulta-normativa", json={"pregunta": "glosa tarifas plazo"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["resultados"], "esperaba al menos un resultado"
        res = d["resultados"][0]
        for campo in ("norma", "articulo", "titulo", "texto", "score"):
            assert campo in res

    def test_pregunta_vacia_devuelve_vacio(self, client):
        r = client.post("/consulta-normativa", json={"pregunta": "   "})
        assert r.status_code == 200
        assert r.json()["total_encontrados"] == 0

    def test_pregunta_sin_match_devuelve_vacio(self, client):
        r = client.post("/consulta-normativa", json={"pregunta": "xyzzy zxcvb qwerty"})
        assert r.status_code == 200
        assert r.json()["total_encontrados"] == 0

    def test_limite_respetado(self, client):
        r = client.post("/consulta-normativa", json={"pregunta": "salud", "limite": 3})
        assert r.status_code == 200
        assert len(r.json()["resultados"]) <= 3


class TestListarNormas:
    def test_lista_no_vacia(self, client):
        r = client.get("/consulta-normativa/normas")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total"] >= 100  # >100 normas en el catálogo HUS
        assert len(d["normas"]) == d["total"]

    def test_cada_norma_tiene_campos(self, client):
        r = client.get("/consulta-normativa/normas")
        n = r.json()["normas"][0]
        assert "nombre" in n
        assert "titulo" in n
        assert "num_articulos" in n

    def test_orden_alfabetico(self, client):
        r = client.get("/consulta-normativa/normas")
        nombres = [n["nombre"] for n in r.json()["normas"]]
        assert nombres == sorted(nombres)


class TestLasCircularesQueEntregoElAuditor:
    """24-08-2026: Yesid entregó los PDF reales de la Circular 047/2025
    (UVB, Manual SOAT 2026) y la Circular 19/2024 CNPMDM (precio máximo de
    medicamentos) para que la biblioteca conteste cuando las busquen."""

    # 11-11-2026 (P-119): la biblioteca busca en las normas verificadas del
    # motor. Lo que estas pruebas cuidan no cambió: que las dos circulares que
    # entregó el auditor contesten, y con sustancia.

    def test_buscar_uvb_encuentra_la_047_con_sustancia(self):
        from app.services.biblioteca_normas import buscar

        r = buscar("valor UVB manual tarifario SOAT 2026")["resultados"]
        assert r, "la búsqueda no devolvió nada"
        top = r[0]
        assert "047" in top["norma"] and top["vigente"] is True
        assert "12.110" in top["texto"], "no cita el valor de la UVB 2026"
        # La del año anterior también sale, y dice que ya no rige.
        vieja = next(n for n in r if n["norma"].startswith("Circular 025"))
        assert vieja["vigente"] is False and vieja["estado"] == "No vigente"

    def test_buscar_precio_maximo_de_medicamentos_encuentra_la_19(self):
        from app.services.biblioteca_normas import buscar

        r = buscar("precio máximo de venta medicamentos control directo")["resultados"]
        assert "Circular 19 de 2024" in r[0]["norma"], (
            "la Circular 19/2024 CNPMDM no sale primero: es la defensa de las "
            "glosas de medicamentos regulados"
        )

    def test_la_19_cita_el_margen_de_la_ips(self):
        """El arma concreta: Parágrafo 2 del Art. 1 — la IPS puede adicionar
        el margen del Art. 11 de la Circular 18 de 2024. Sin eso en la
        tarjeta, la biblioteca da el nombre pero no la defensa."""
        from app.services.biblioteca_normas import buscar

        tarjeta = buscar("circular 19 de 2024")["resultados"][0]
        assert "margen" in tarjeta["notas"] and "Circular 18 de 2024" in tarjeta["notas"]
        assert "deroga la Circular 13 de 2022" in tarjeta["notas"]


class TestQuienPuedeBuscar:
    def test_el_de_solo_consulta_tambien_busca(self, db_session):
        """11-11-2026: a ese usuario «Consultar» le contestaba «Error 403». Es
        solo leer, que es para lo que está."""
        from app.api.deps import get_usuario_actual
        from app.main import app

        u = UsuarioRecord(id=7, email="consulta@hus.com", nombre="C", rol="VIEWER", activo=1)
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: u
        try:
            with TestClient(app) as c:
                r = c.post(
                    "/consulta-normativa", json={"pregunta": "plazo para responder una glosa"}
                )
                assert r.status_code == 200, r.text
                assert r.json()["total_encontrados"] >= 1
                assert c.get("/consulta-normativa/normas").status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_sin_sesion_no_contesta(self):
        from app.main import app

        with TestClient(app) as c:
            r = c.post("/consulta-normativa", json={"pregunta": "glosa"})
            assert r.status_code in (401, 403)
