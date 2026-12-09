"""La ruta que revisa el FUR y el FUR de servicios: POST /validador-adres/fur (09-12-2026).

Lo que se fija aquí, además de que responda:
- pide sesión, como todo el validador ADRES (por ahí entran datos de pacientes);
- sin archivos, con un archivo que no es .xlsx o con uno demasiado grande, lo dice;
- un Excel que no abre sale como 400 con su porqué, no como error del motor;
- el validador de los FURIPS en TXT, si recibe solo el Excel, dice dónde se revisa.

Los datos son inventados.
"""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.api.deps import get_auditor_o_superior
from app.main import app
from app.models.db import UsuarioRecord
from app.services import prevalidador_fur as pf

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _ser() -> bytes:
    libro = Workbook()
    h = libro.active
    h.title = pf.HOJA_SER
    h.append(list(pf.TITULOS_SER))
    h.append(
        [
            "HUS999001",
            "900006037",
            "2",
            None,
            None,
            "29112",
            "931001",
            "TERAPIA FÍSICA INTEGRAL",
            "1",
            "35100",
            "35100",
            "35100",
            "35100",
        ]
    )
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


@pytest.fixture
def cliente():
    usuario = UsuarioRecord(id=1, email="auditor@hus.test", rol="SUPER_ADMIN", activo=1)
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_sin_sesion_no_se_pasa():
    r = TestClient(app).post("/validador-adres/fur", files={"ser": ("s.xlsx", _ser(), XLSX)})
    assert r.status_code in (401, 403), r.status_code


def test_revisa_el_de_servicios(cliente):
    r = cliente.post(
        "/validador-adres/fur",
        files={"ser": ("HUS999001_FURSERVICIOS.xlsx", _ser(), XLSX)},
        data={"cruzar_rips": "false"},
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert (datos["veredicto"], datos["factura"], datos["servicios"]) == (
        "SIN_REPAROS",
        "HUS999001",
        1,
    )
    assert datos["titulo"] == "Sin reparos en lo que se pudo revisar"
    assert "El cruce con el RIPS: no se pidió." in datos["no_revisado"]


def test_sin_archivos_lo_dice(cliente):
    r = cliente.post("/validador-adres/fur", data={"cruzar_rips": "false"})
    assert r.status_code == 400 and "Suba el FUR" in r.json()["detail"]


def test_solo_excel_xlsx(cliente):
    r = cliente.post("/validador-adres/fur", files={"fur": ("fur.xls", b"viejo", "application/x")})
    assert r.status_code == 400 and "«fur.xls» no es un Excel .xlsx." in r.json()["detail"]


def test_el_excel_que_no_abre_es_400(cliente):
    r = cliente.post("/validador-adres/fur", files={"ser": ("roto.xlsx", b"no", XLSX)})
    assert r.status_code == 400 and "«roto.xlsx» no se pudo abrir" in r.json()["detail"]


def test_el_archivo_demasiado_grande(cliente, monkeypatch):
    monkeypatch.setattr(pf, "MAX_MB", 0)
    r = cliente.post("/validador-adres/fur", files={"ser": ("s.xlsx", _ser(), XLSX)})
    assert r.status_code == 413


def test_el_validador_de_furips_dice_donde_va_el_excel(cliente):
    r = cliente.post(
        "/validador-adres/validar",
        files=[("archivos", ("HUS999001_FURSERVICIOS.xlsx", _ser(), XLSX))],
    )
    assert r.status_code == 400
    assert "«Revisar el FUR y el FUR de servicios»" in r.json()["detail"]
