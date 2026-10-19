"""/glosas/duplicados contestaba 422: la ruta /glosas/{glosa_id} se la comía.

19-10-2026, revisión en contra del rediseño de Analizar. Al escribir la factura,
la pantalla pregunta /glosas/duplicados para avisar «esta factura ya fue cargada
como glosa». La ruta GET /{glosa_id} estaba declarada antes, tomaba la palabra
«duplicados» como id y contestaba 422; la pantalla se tragaba el error y el aviso
naranja no salía nunca. Lo mismo le pasaba a /glosas/mi-estilo.
"""

from __future__ import annotations

import pytest

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord


@pytest.fixture
def con_sesion(client):
    from app.main import app

    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=991, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    yield client
    app.dependency_overrides.pop(get_usuario_actual, None)


def test_duplicados_ya_no_es_un_id(con_sesion):
    r = con_sesion.get("/glosas/duplicados", params={"factura": "HUS0000541440"})
    assert r.status_code != 422, r.text[:300]


def test_mi_estilo_ya_no_es_un_id(con_sesion):
    r = con_sesion.get("/glosas/mi-estilo")
    assert r.status_code != 422, r.text[:300]


def test_un_id_de_verdad_sigue_llegando_a_su_ruta(con_sesion):
    """Un número va a /glosas/{id}: si no existe, 404 y no 422."""
    r = con_sesion.get("/glosas/987654321")
    assert r.status_code == 404
