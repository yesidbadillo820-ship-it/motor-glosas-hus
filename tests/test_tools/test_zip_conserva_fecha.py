"""Lo que sale de un ZIP conserva la fecha que trae el ZIP.

Revisión del 09-10-2026: el buscador de bases DGH (filtrar_base_dgh.py
--buscar) toma, de cada factura, la base con fecha de archivo más nueva. Los
organizadores escribían lo extraído con la fecha de hoy, así que una base DGH
vieja que llegaba dentro de un ZIP —como la de CARGUE MASIVO
COOSALUD\\SIN_CLASIFICAR— pasaba por la más nueva del PC y se usaban sus
códigos viejos sin aviso.
"""

from __future__ import annotations

import importlib
import sys
import time
import zipfile
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FECHA = (2026, 9, 15, 10, 30, 0)
TS = time.mktime(FECHA + (0, 0, -1))


@pytest.fixture(scope="module")
def modulos():
    sys.path.insert(0, str(_TOOLS))
    sys.path.insert(0, str(_TOOLS / "suite_cartera_hus"))
    try:
        yield (
            importlib.import_module("organizar_cargue_masivo_coosalud"),
            importlib.import_module("nucleo.archivos"),
        )
    finally:
        sys.path.remove(str(_TOOLS))
        sys.path.remove(str(_TOOLS / "suite_cartera_hus"))


def _zip(ruta: Path) -> Path:
    interno = ruta.parent / "interno.zip"
    with zipfile.ZipFile(interno, "w") as z:
        z.writestr(zipfile.ZipInfo("SERVICIOS FACTURADOS COOSALUD DGH.xlsx", FECHA), b"base")
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr(zipfile.ZipInfo("HUS0000548741.xlsx", FECHA), b"cabecera")
        z.write(interno, "interno.zip")
    return ruta


def test_el_organizador_de_coosalud_conserva_la_fecha(modulos, tmp_path):
    org, _ = modulos
    org.organizar_zip(_zip(tmp_path / "masivo.zip"), tmp_path / "salida", "CARGUE")

    escritos = [p for p in (tmp_path / "salida").rglob("*") if p.is_file() and p.suffix == ".xlsx"]
    assert {p.name for p in escritos} >= {
        "HUS0000548741.xlsx",
        "SERVICIOS FACTURADOS COOSALUD DGH.xlsx",
    }
    for p in escritos:
        assert abs(p.stat().st_mtime - TS) < 2, p.name


def test_la_suite_conserva_la_fecha(modulos, tmp_path):
    _, archivos = modulos
    extraidos = archivos.extraer_zip_recursivo(
        str(_zip(tmp_path / "masivo.zip")), str(tmp_path / "salida"), log=lambda *_: None
    )

    assert extraidos
    for p in map(Path, extraidos):
        assert abs(p.stat().st_mtime - TS) < 2, p.name
