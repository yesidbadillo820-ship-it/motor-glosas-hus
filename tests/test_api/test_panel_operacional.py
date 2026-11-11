"""El Mando dice dónde está el trabajo abierto y quién lleva cuánto.

Justificación de diseño: ya existía «Mando ejecutivo» (pantalla única que se
actualiza sola); crear otra pantalla operacional habría duplicado. Se amplió
el Mando con las dos cosas que ninguna vista mostraba: en qué estado están las
glosas abiertas (con la antigüedad de la más vieja) y la carga real de cada
gestor (abiertas, vencidas y valor).

11-11-2026 (prueba en vivo de «7 · Informes»). Esto venía en una ruta aparte
(`/dashboard-ejecutivo/operacion`) con su propia cuenta: «abierta» era todo lo
que no estuviera en la lista de resueltas de Vencimientos, y «vencida», los
días guardados al importar. Daba casi todo por vencido (598 de 611 a un
gestor). Ahora viene en la foto del Mando (`/dashboard-ejecutivo/vivo`), con la
cuenta de Inicio: abierta es lo que «Mi día» no da por cerrado, y vencida, la
de Vencimientos. Las pruebas de la foto completa están en
`test_mando_ejecutivo.py`.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord


@pytest.fixture
def db_session():
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    S = sessionmaker(bind=engine)
    s = S()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _glosa(db, estado, auditor=None, valor=1_000_000, dias_restantes=5, dias_vieja=0):
    g = GlosaRecord(
        eps="COMPENSAR",
        codigo_glosa="TA0601",
        etapa="RESPUESTA",
        estado=estado,
        valor_objetado=valor,
        auditor_email=auditor,
        dias_restantes=dias_restantes,
        creado_en=ahora_utc() - timedelta(days=dias_vieja),
    )
    db.add(g)
    db.commit()
    return g


def _cliente(db_session, rol="COORDINADOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="coord@hus.gov.co", nombre="C", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return TestClient(app)


class TestEnQueEstadoEstanLasAbiertas:
    def test_agrupa_por_estado_con_valor_y_antiguedad(self, db_session):
        from app.main import app

        _glosa(db_session, "RADICADA", valor=5_000_000, dias_vieja=40)
        _glosa(db_session, "RADICADA", valor=1_000_000, dias_vieja=2)
        _glosa(db_session, "RESPONDIDA", valor=800_000, dias_vieja=3)
        _glosa(db_session, "LEVANTADA", valor=9_000_000)  # cerrada: no cuenta

        with _cliente(db_session) as c:
            d = c.get("/dashboard-ejecutivo/vivo").json()
        app.dependency_overrides.clear()

        assert d["plazos"]["abiertas"] == 3
        estados = {x["estado"]: x for x in d["por_estado"]}
        assert "LEVANTADA" not in estados  # lo cerrado no es trabajo abierto
        assert estados["RADICADA"]["glosas"] == 2
        assert estados["RADICADA"]["valor"] == 6_000_000
        assert estados["RADICADA"]["mas_vieja_dias"] >= 40
        assert estados["RADICADA"]["nombre"] == "Radicada"
        # Ordenado por la plata que hay en cada estado
        assert d["por_estado"][0]["estado"] == "RADICADA"


class TestCargaPorGestor:
    def test_cuenta_abiertas_vencidas_y_valor(self, db_session):
        from app.main import app

        _glosa(db_session, "RADICADA", auditor="ana@hus.gov.co", dias_restantes=-3)
        _glosa(db_session, "RADICADA", auditor="ana@hus.gov.co", dias_restantes=4)
        _glosa(db_session, "RADICADA", auditor="luis@hus.gov.co", dias_restantes=6)
        _glosa(db_session, "RADICADA", auditor=None)

        with _cliente(db_session) as c:
            d = c.get("/dashboard-ejecutivo/vivo").json()
        app.dependency_overrides.clear()

        carga = {a["clave"]: a for a in d["por_gestor"]}
        assert carga["ana@hus.gov.co"]["abiertas"] == 2
        assert carga["ana@hus.gov.co"]["vencidas"] == 1
        assert carga["ana@hus.gov.co"]["valor"] == 2_000_000
        assert carga["luis@hus.gov.co"]["vencidas"] == 0
        assert d["sin_gestor"]["abiertas"] == 1
        # Quien tiene vencidas aparece primero
        assert d["por_gestor"][0]["clave"] == "ana@hus.gov.co"

    def test_el_gestor_no_ve_el_mando(self, db_session):
        from app.main import app

        with _cliente(db_session, rol="AUDITOR") as c:
            assert c.get("/dashboard-ejecutivo/vivo").status_code == 403
        app.dependency_overrides.clear()


class TestPantalla:
    def test_el_mando_lo_muestra(self):
        html = (Path(__file__).resolve().parent.parent.parent / "static" / "index.html").read_text(
            encoding="utf-8", errors="ignore"
        )
        assert 'id="mando-estados"' in html
        assert 'id="mando-gestores"' in html
        assert "function pintarMando" in html
        assert "/dashboard-ejecutivo/vivo" in html
        # 11-11-2026: una sola foto. La consulta aparte ya no existe.
        assert "loadOperacion" not in html
        assert "/dashboard-ejecutivo/operacion" not in html
