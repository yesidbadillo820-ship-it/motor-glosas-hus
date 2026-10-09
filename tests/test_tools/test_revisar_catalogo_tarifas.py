"""El modo --revisar del generador del catálogo de tarifas propias HUS.

09-10-2026: al generar, cada CUPS se queda con la primera fila del Excel y las
demás se descartan sin aviso. El 890302 (consulta de CONTROL) quedó en el
catálogo con la descripción «CONSULTA DE PRIMERA VEZ…». Este modo solo lee el
Excel y lista lo repetido, para revisarlo contra la fuente. Excel inventado.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import generar_tarifas_propias_hus_json as gen  # noqa: E402


@pytest.fixture
def excel(tmp_path) -> Path:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TARIFAS PROPIAS"
    ws.append(["CUPS", "DESCRIPCION", "CODIGO IPS", "FACTOR", "TARIFA 2026"])
    ws.append(["890302", "CONSULTA DE PRIMERA VEZ POR OTRAS ESPECIALIDADES", "890302H", 1, 254500])
    ws.append(["890302", "CONSULTA DE CONTROL POR ELECTROFISIOLOGIA", "890302H1", 1, 109000])
    ws.append(["512101", "COLECISTECTOMIA VIA ABIERTA", "512101H", 1, 6296900])
    ws.append(["512101", "COLECISTECTOMIA VIA ABIERTA", "512101H", 1, 6296900])  # igual: no cuenta
    ruta = tmp_path / "TARIFAS_HUS.xlsx"
    wb.save(ruta)
    return ruta


def test_lista_los_cups_repetidos_con_codigo_o_valor_distinto(excel):
    rev = gen.revisar(str(excel))
    assert list(rev["repetidos"]) == ["890302"]
    # La primera fila es la que queda en el catálogo.
    assert rev["repetidos"]["890302"][0][3] == "890302H"


def test_muestra_las_filas_de_los_cups_pedidos(excel):
    rev = gen.revisar(str(excel), ["890302", "999999"])
    assert len(rev["pedidos"]["890302"]) == 2
    assert rev["pedidos"]["999999"] == []


def test_no_escribe_el_catalogo(excel, monkeypatch, tmp_path, capsys):
    salida = tmp_path / "no_debe_existir.json.gz"
    monkeypatch.setattr(gen, "_OUT", str(salida))
    gen._imprimir_revision(gen.revisar(str(excel), ["890302"]))
    assert not salida.exists()
    impreso = capsys.readouterr().out
    assert "890302H1 · $109.000" in impreso


def test_revisar_y_generar_leen_las_mismas_filas(excel, tmp_path):
    """El primero de cada lista de --revisar es el que deja `generar`."""
    import gzip
    import json

    out = tmp_path / "cat.json.gz"
    gen.generar(str(excel), out_path=str(out))
    catalogo = json.load(gzip.open(out, "rt", encoding="utf-8"))["tarifas"]
    for cups, filas in gen.revisar(str(excel))["repetidos"].items():
        assert catalogo[cups]["codigo_ips"] == filas[0][3]
