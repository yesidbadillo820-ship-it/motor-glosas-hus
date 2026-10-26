"""Los errores que el motor no traduce, dichos en palabras del auditor.

24-10-2026, inventario con evidencia: un dato rechazado (422) salía en pantalla
como «Error · [object Object]», porque el detalle era una lista en inglés; y un
error no previsto (500) salía como «Internal Server Error» en texto plano, que
la pantalla no podía leer. Ver app/core/errores_para_el_auditor.py.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.errores_para_el_auditor import texto_de_validacion
from app.database import Base, get_db
from app.models.db import UsuarioRecord


@pytest.fixture
def cliente():
    from app.api import deps
    from app.main import app

    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng)()
    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    for d in (deps.get_auditor_o_superior, deps.get_coordinador_o_admin, deps.get_usuario_actual):
        app.dependency_overrides[d] = lambda: usuario
    try:
        yield app
    finally:
        app.dependency_overrides.clear()
        db.close()
        eng.dispose()


def test_un_texto_muy_largo_dice_el_tope_y_no_object_object(cliente):
    """El caso del 25-08: la respuesta en lote de ADRES con el texto largo de
    ADRES SIA (tope de 4.000 caracteres)."""
    r = TestClient(cliente).post(
        "/glosas-adres/glosas/respuesta-en-lote",
        json={"glosa_ids": [1], "observacion_tecnico": "x" * 4001},
    )
    assert r.status_code == 422
    detalle = r.json()["detail"]
    assert isinstance(detalle, str)  # la pantalla espera un texto
    assert "4000" in detalle and "Observación" in detalle
    assert "String should" not in detalle


def test_un_dato_que_falta_lo_nombra(cliente):
    r = TestClient(cliente).post("/glosas-adres/glosas/respuesta-en-lote", json={"glosa_ids": [1]})
    assert r.status_code == 422
    assert "Falta el dato «Observación»" in r.json()["detail"]


def test_un_error_no_previsto_sale_en_json_y_en_palabras(cliente, monkeypatch):
    """El caso del inventario: la base ocupada en la respuesta en lote."""
    from app.api.routers import glosas_adres

    def falla(*a, **k):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(glosas_adres.svc, "responder_en_lote", falla)
    r = TestClient(cliente, raise_server_exceptions=False).post(
        "/glosas-adres/glosas/respuesta-en-lote",
        json={"glosa_ids": [1], "observacion_tecnico": "ok"},
    )
    assert r.status_code == 500
    assert r.headers["content-type"].startswith("application/json")
    detalle = r.json()["detail"]
    assert "no terminó lo que pidió" in detalle and "revise si quedó hecho" in detalle
    assert "POST /glosas-adres/glosas/respuesta-en-lote" in detalle
    assert "locked" not in detalle  # el detalle técnico se queda en el registro


@pytest.mark.parametrize(
    "error, esperado",
    [
        ({"type": "missing", "loc": ("body", "etapa")}, "Falta el dato «Etapa»."),
        (
            {
                "type": "string_too_long",
                "loc": ("body", "tabla_excel"),
                "ctx": {"max_length": 20000},
            },
            "«Texto de la glosa» es muy largo: máximo 20000 caracteres.",
        ),
        (
            {"type": "too_long", "loc": ("body", "glosa_ids"), "ctx": {"max_length": 500}},
            "«Glosas escogidas» trae demasiados: máximo 500.",
        ),
        (
            {"type": "float_parsing", "loc": ("body", "valor_objetado")},
            "«Valor objetado» debe ser un número (en pesos, sin puntos de miles).",
        ),
        (
            {"type": "value_error", "loc": ("body",), "msg": "Value error, La fecha va al revés"},
            "La fecha va al revés",
        ),
        ({"type": "raro", "loc": ("query", "nit_eps")}, "Revise «nit eps»."),
    ],
)
def test_cada_tipo_de_error_en_palabras(error, esperado):
    assert texto_de_validacion([error]) == esperado


def test_sin_errores_da_un_texto_de_respaldo():
    assert "Revise los campos" in texto_de_validacion([])


@pytest.mark.parametrize(
    "cuerpo",
    [
        # Un dato que falta: Pydantic guarda en el error el cuerpo entero.
        {"glosa_ids": [1], "otro_campo": "PACIENTE-MARCADOR-XYZ"},
        # Un texto muy largo: guarda el texto mismo.
        {"glosa_ids": [1], "observacion_tecnico": "PACIENTE-MARCADOR-XYZ " * 400},
    ],
)
def test_el_registro_no_copia_lo_que_mando_el_usuario(cliente, caplog, cuerpo):
    """Revisión en contra del 24-10-2026 (arreglo 17). El manejador del 422
    anotaba en el registro del motor los errores de Pydantic con su «input»:
    el texto de la glosa (con el nombre del paciente) o el cuerpo entero de la
    petición, claves incluidas. En el registro va solo dónde y de qué tipo fue
    el error."""
    import logging

    with caplog.at_level(logging.INFO):
        r = TestClient(cliente).post("/glosas-adres/glosas/respuesta-en-lote", json=cuerpo)
    assert r.status_code == 422
    anotado = " ".join(rec.getMessage() for rec in caplog.records)
    assert "[422]" in anotado
    assert "PACIENTE-MARCADOR-XYZ" not in anotado
