"""Las rutas del paso 3 de «Radicar facturas»: Radicar (04-11-2026, RF-10 y RF-12).

El radicador ve los paquetes armados de una entidad y marca los que ya subió.
Carpetas inventadas en una temporal y una base de datos en memoria.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import UsuarioRecord
from app.services import armar_paquete as ap
from app.services import radicar_facturas as rf


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    destino = tmp_path / "RADICACION"
    for factura in ("HUS571114", "HUS571115"):
        c = destino / "COOSALUD" / "2026-11-04" / factura
        c.mkdir(parents=True)
        (c / ap.MANIFIESTO).write_text(
            json.dumps(
                {
                    "factura": factura,
                    "entidad": "COOSALUD",
                    "valor": 100.0,
                    "f_factura": "2026-10-01",
                    "estado": ap.ARMADA,
                    "archivos": [{"nombre": f"{factura}.pdf", "origen": "ZIP de net22"}],
                    "faltantes": [],
                    "notas": [],
                }
            ),
            encoding="utf-8",
        )
    monkeypatch.setenv("RADICACION_PAQUETES_ROOT", str(destino))
    contenido = {"generado_en": "2026-11-04T16:00:00", "filas": [], "radicadas": {}}
    monkeypatch.setattr(rf, "leer", lambda origen=None: contenido)

    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: sesion

    def como(rol: str):
        u = UsuarioRecord(id=1, email="radicador@hus.gov.co", nombre="R", rol=rol, activo=1)
        app.dependency_overrides[get_usuario_actual] = lambda: u
        return TestClient(app)

    yield como, contenido
    app.dependency_overrides.clear()
    sesion.close()


def _hoy() -> str:
    return date.today().isoformat()


def test_ve_marca_y_quita(cliente):
    como, contenido = cliente
    c = como("AUDITOR")
    v = c.get("/radicar-facturas/radicar", params={"entidad": "COOSALUD"})
    assert v.status_code == 200, v.text
    d = v.json()
    assert d["totales"]["paquetes"] == 2 and d["totales"]["por_radicar"] == 2
    assert d["canal"]["link"].startswith("https://")
    assert {f["situacion"] for f in d["filas"]} == {"POR RADICAR"}

    r = c.post(
        "/radicar-facturas/radicadas",
        json={
            "entidad": "COOSALUD",
            "facturas": ["HUS571114", "HUS000"],
            "fecha_radicacion": _hoy(),
            "radicado": "RAD-77",
            "observacion": "por el portal",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["marcadas"] == ["HUS571114"]
    assert r.json()["rechazadas"] == [{"factura": "HUS000", "motivo": "no es un número de factura"}]

    d = c.get("/radicar-facturas/radicar", params={"entidad": "COOSALUD"}).json()
    f = next(x for x in d["filas"] if x["factura"] == "HUS571114")
    assert f["situacion"] == "RADICADA SEGÚN EL RADICADOR"
    assert f["marca"]["radicado"] == "RAD-77"
    assert f["marca"]["marcada_por"] == "radicador@hus.gov.co"

    # El informe de Y: la ve radicada: queda confirmada.
    contenido["radicadas"] = {"571114": {"por_que": "el envío dice «OK»", "f_radicacion": None}}
    d = c.get("/radicar-facturas/radicar", params={"entidad": "COOSALUD"}).json()
    assert d["filas"][-1]["situacion"] == "RADICADA Y CONFIRMADA"

    q = c.post(
        f"/radicar-facturas/radicadas/{f['marca']['id']}/quitar",
        json={"motivo": "Se marcó la que no era"},
    )
    assert q.status_code == 200, q.text
    assert q.json()["quitada"] is True
    otra = c.post(
        f"/radicar-facturas/radicadas/{f['marca']['id']}/quitar", json={"motivo": "otra vez"}
    )
    assert otra.status_code == 409
    assert (
        c.post("/radicar-facturas/radicadas/999/quitar", json={"motivo": "no existe"}).status_code
        == 404
    )


def test_lo_que_no_pasa(cliente):
    como, _ = cliente
    c = como("AUDITOR")
    manana = (date.today() + timedelta(days=1)).isoformat()
    base = {"entidad": "COOSALUD", "facturas": ["HUS571114"], "fecha_radicacion": _hoy()}
    r = c.post("/radicar-facturas/radicadas", json=base | {"fecha_radicacion": manana})
    assert r.status_code == 422 and "después de hoy" in r.json()["detail"]
    assert c.post("/radicar-facturas/radicadas", json=base | {"facturas": []}).status_code == 422
    assert c.post("/radicar-facturas/radicadas", json=base | {"entidad": ""}).status_code == 422
    assert (
        c.post("/radicar-facturas/radicadas", json=base | {"fecha_radicacion": "ayer"}).status_code
        == 422
    )
    assert c.get("/radicar-facturas/radicar").status_code == 422  # sin entidad
    assert c.post("/radicar-facturas/radicadas/1/quitar", json={"motivo": "  "}).status_code == 422


def test_el_viewer_ni_ve_ni_marca(cliente):
    como, _ = cliente
    c = como("VIEWER")
    assert c.get("/radicar-facturas/radicar", params={"entidad": "COOSALUD"}).status_code == 403
    r = c.post(
        "/radicar-facturas/radicadas",
        json={"entidad": "COOSALUD", "facturas": ["HUS571114"], "fecha_radicacion": _hoy()},
    )
    assert r.status_code == 403
    assert (
        c.post("/radicar-facturas/radicadas/1/quitar", json={"motivo": "error"}).status_code == 403
    )
