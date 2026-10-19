"""/analizar no pisa la plata de una glosa ya cerrada (revisión del 19-10-2026).

El anti-duplicado de /analizar reutiliza la fila guardada de la misma factura,
código, etapa y CUPS. Así, «⚡ Analizar todos» sobre una fila «g» ya ACEPTADA
con la nota NC-77 la dejaba RESPONDIDA, con $0 y RE9901, y la nota puesta. Y una
LEVANTADA quedaba RESPONDIDA. Ahora aplica el mismo freno de re-analizar (MP-08):
lo aceptado no cambia si hay nota crédito o veredicto de la EPS, y el veredicto
no se pisa.

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord

FACTURA = "HUS0000538275"
TEXTO = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"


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
def client(db_session, monkeypatch):
    from app.api import routers as _r  # noqa: F401
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    from app.main import app
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ "
            "CON LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
            "</argumento>",
            "prueba/fija",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    usuario = UsuarioRecord(id=1, email="gestor@hus.gov.co", nombre="G", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _guardada(db_session, **campos):
    base = dict(
        eps="COOSALUD",
        codigo_glosa="AU0601",
        valor_objetado=804_000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        dictamen="<div>papel de antes</div>",
        factura=FACTURA,
        cups_servicio="890201",
        texto_glosa_original=TEXTO,
        creado_en=ahora_utc(),
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db_session.add(g)
    db_session.commit()
    db_session.refresh(g)
    return g


def _analizar(client, **campos):
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=TEXTO + " - SIN AUTORIZACION",
        numero_factura=FACTURA,
        modo_respuesta="defender",
    )
    datos.update(campos)
    return client.post("/analizar", data=datos)


def test_con_nota_credito_no_se_baja_lo_aceptado(client, db_session):
    g = _guardada(
        db_session,
        valor_aceptado=804_000,
        estado="ACEPTADA",
        codigo_respuesta="RE9702",
        numero_nota_credito="NC-77",
    )
    r = _analizar(client)
    assert r.status_code == 422, r.text
    assert "NC-77" in r.json()["detail"]
    db_session.refresh(g)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("ACEPTADA", 804_000, "RE9702")
    assert db_session.query(GlosaRecord).count() == 1


def test_una_levantada_sigue_levantada(client, db_session):
    g = _guardada(db_session, estado="LEVANTADA", decision_eps="LEVANTADA")
    r = _analizar(client)
    assert r.status_code == 200, r.text
    db_session.refresh(g)
    assert g.estado == "LEVANTADA"
    assert db_session.query(GlosaRecord).count() == 1


def test_sin_nada_cerrado_se_actualiza_como_siempre(client, db_session):
    g = _guardada(db_session, valor_aceptado=100_000, estado="PARCIALMENTE_ACEPTADA")
    r = _analizar(client)
    assert r.status_code == 200, r.text
    db_session.refresh(g)
    assert g.valor_aceptado == 0
    assert g.estado == "RESPONDIDA"


def test_aceptar_100_el_papel_nombra_la_glosa(client, db_session):
    """Por /analizar, con el motor de verdad: antes salía «ESE HUS ACEPTA LA GLOSA
    APLICADA BAJO POR $ 804.000» y la corrección falsa «el escrito presentaba el
    código de la glosa como si fuera el del procedimiento»."""
    r = _analizar(
        client,
        numero_factura="HUS0000538299",
        tabla_excel="AU0601 - SERVICIO SIN AUTORIZACION - CUPS 890201 - CONSULTA - "
        "Valor objetado: $ 804.000",
        modo_respuesta="aceptar_total",
        valor_aceptado="100000",
    )
    assert r.status_code == 200, r.text
    j = r.json()
    papel = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", j.get("dictamen", "")))
    assert "ESE HUS ACEPTA LA GLOSA AU0601 POR" in papel
    assert "BAJO POR" not in papel
    assert not any("código de la glosa" in c for c in (j.get("correcciones") or []))
    g = db_session.query(GlosaRecord).one()
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("ACEPTADA", 804_000, "RE9702")
