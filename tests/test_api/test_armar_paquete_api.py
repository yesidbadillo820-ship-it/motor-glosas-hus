"""Las rutas del paso 2 de «Radicar facturas»: armar el paquete (04-11-2026, RF-10).

Se arma en segundo plano y la pantalla pregunta cómo va; el piloto con la
factura falsa (RF-04) se arma al momento. Carpetas inventadas en una temporal.
"""

from __future__ import annotations

import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.models.db import UsuarioRecord
from app.services import armar_paquete as ap
from app.services import radicar_facturas as rf


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    destino = tmp_path / "RADICACION"
    net22 = tmp_path / "net22"
    carpeta = net22 / "pdf" / "2026" / "10" / "01" / "HUS571114"
    carpeta.mkdir(parents=True)
    with zipfile.ZipFile(carpeta / "HUS571114.zip", "w") as z:
        z.writestr("HUS571114.pdf", "%PDF")
        z.writestr("RIPS_900006037_HUS571114.json", "{}")
    contenido = {
        "generado_en": "2026-11-04T15:41:00",
        "filas": [
            {
                "factura": "HUS571114",
                "entidad": "COOSALUD",
                "mes": "2026-11",
                "estado": "LISTA",
                "valor": 100.0,
                "f_factura": "2026-10-01",
                "archivos": [],
            }
        ],
    }
    monkeypatch.setenv("RADICACION_PAQUETES_ROOT", str(destino))
    monkeypatch.setattr(ap, "_raiz_net22", lambda: str(net22))
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [str(net22)])
    monkeypatch.setattr(rf, "leer", lambda origen=None: contenido)
    ap._ESTADO.update(estado="LIBRE", avance="", resultado=None, error=None)
    from app.api.deps import get_usuario_actual
    from app.main import app

    def como(rol: str):
        u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol=rol, activo=1)
        app.dependency_overrides[get_usuario_actual] = lambda: u
        return TestClient(app)

    yield como, destino
    app.dependency_overrides.clear()


def _esperar(c) -> dict:
    for _ in range(200):
        e = c.get("/radicar-facturas/armar/estado").json()
        if e["estado"] != "ARMANDO":
            return e
        time.sleep(0.02)
    return e


def test_arma_en_segundo_plano_y_se_baja_la_lista(cliente):
    como, destino = cliente
    c = como("AUDITOR")
    r = c.post("/radicar-facturas/armar", json={"entidad": "COOSALUD", "mes": "2026-11"})
    assert r.status_code == 200, r.text
    e = _esperar(c)
    assert e["estado"] == "LISTO", e
    assert e["resultado"]["facturas"] == 1 and e["resultado"]["armadas"] == 1
    assert (destino / "COOSALUD").is_dir()
    lista = c.get("/radicar-facturas/armar/lista")
    assert lista.status_code == 200
    assert lista.content[:2] == b"PK"  # un .xlsx


def test_sin_entidad_o_con_el_mes_mal_escrito_no_pasa(cliente):
    como, _ = cliente
    c = como("AUDITOR")
    assert (
        c.post("/radicar-facturas/armar", json={"entidad": "", "mes": "2026-11"}).status_code == 422
    )
    assert (
        c.post("/radicar-facturas/armar", json={"entidad": "X", "mes": "noviembre"}).status_code
        == 422
    )


def test_el_piloto_arma_la_factura_falsa(cliente):
    como, destino = cliente
    r = como("AUDITOR").post("/radicar-facturas/piloto")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["factura"] == "HUS9999999" and d["entidad"] == "COOSALUD"
    assert (destino / "PILOTO" / "COOSALUD").is_dir()


def test_el_viewer_no_arma(cliente):
    como, _ = cliente
    c = como("VIEWER")
    assert (
        c.post("/radicar-facturas/armar", json={"entidad": "X", "mes": "2026-11"}).status_code
        == 403
    )
    assert c.post("/radicar-facturas/piloto").status_code == 403
