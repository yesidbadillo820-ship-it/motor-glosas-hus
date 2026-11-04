"""Las rutas del paso 1 de «Radicar facturas» (04-11-2026, RF-10).

Yesid: «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el porqué».
Datos inventados: los del informe de Y: (`pendientes`).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.models.db import UsuarioRecord
from app.services import radicar_facturas as rf
from tests.test_services.test_informe_radicacion_y import (  # noqa: F401 — fixtures
    db_vacia,
    pendientes,
)


@pytest.fixture
def cliente(request, tmp_path, monkeypatch):
    destino = tmp_path / "revisar.json"
    rf.guardar(request.getfixturevalue("pendientes"), destino)
    monkeypatch.setattr(rf, "ruta", lambda: destino)
    from app.api.deps import get_usuario_actual
    from app.main import app

    def como(rol: str):
        u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol=rol, activo=1)
        app.dependency_overrides[get_usuario_actual] = lambda: u
        return TestClient(app)

    yield como
    app.dependency_overrides.clear()


def test_las_entidades_y_los_meses(cliente):
    r = cliente("AUDITOR").get("/radicar-facturas/opciones")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["hay_informe"] is True
    nueva = next(e for e in d["entidades"] if e["nombre"] == "NUEVA EPS")
    assert (nueva["facturas"], nueva["listas"]) == (4, 1)
    assert d["meses"][0] == {
        "clave": "2026-11",
        "texto": "NOVIEMBRE 2026",
        "facturas": 3,
        "listas": 1,
    }


def test_revisar_una_entidad_y_un_mes(cliente):
    r = cliente("AUDITOR").get("/radicar-facturas/revisar?entidad=NUEVA%20EPS&mes=2026-11")
    assert r.status_code == 200, r.text
    d = r.json()
    assert [f["factura"] for f in d["filas"]] == ["HUS910001", "HUS910002", "HUS910003"]
    assert d["filas"][0]["estado"] == "LISTA"
    assert d["filas"][1]["estado"] == "NO LISTA" and d["filas"][1]["motivos"]
    assert d["totales"]["listas"] == 1 and d["totales"]["no_listas"] == 2
    # Sin rutas del disco (la regla de la bandeja).
    assert all("carpeta" not in f for f in d["filas"])


def test_el_mes_mal_escrito_no_pasa(cliente):
    r = cliente("AUDITOR").get("/radicar-facturas/revisar?mes=noviembre")
    assert r.status_code == 422


def test_el_viewer_no_entra(cliente):
    assert cliente("VIEWER").get("/radicar-facturas/opciones").status_code == 403


def test_sin_informe_lo_dice(tmp_path, monkeypatch):
    from app.api.deps import get_usuario_actual
    from app.main import app

    monkeypatch.setattr(rf, "ruta", lambda: tmp_path / "no_existe.json")
    u = UsuarioRecord(id=1, email="a@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_usuario_actual] = lambda: u
    try:
        c = TestClient(app)
        assert c.get("/radicar-facturas/opciones").json()["hay_informe"] is False
        d = c.get("/radicar-facturas/revisar").json()
        assert (d["hay_informe"], d["filas"]) == (False, [])
    finally:
        app.dependency_overrides.clear()
