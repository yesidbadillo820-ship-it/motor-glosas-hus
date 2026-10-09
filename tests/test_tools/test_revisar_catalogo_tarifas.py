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
    assert rev["filas_leidas"] == 4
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


def _excel(tmp_path, filas, hoja="TARIFAS PROPIAS"):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(["CUPS", "DESCRIPCION", "CODIGO IPS", "FACTOR", "TARIFA 2026"])
    for f in filas:
        ws.append(f)
    ruta = tmp_path / f"{hoja}.xlsx"
    wb.save(ruta)
    return ruta


def test_tambien_lista_los_que_solo_cambian_en_la_descripcion(tmp_path):
    """Revisión del 09-10: así fue el 890302 (mismo código y valor, otro texto)."""
    ruta = _excel(
        tmp_path,
        [
            ["890302", "CONSULTA DE PRIMERA VEZ POR OTRAS ESPECIALIDADES", "890302H", 1, 254500],
            ["890302", "CONSULTA DE CONTROL POR OTRAS ESPECIALIDADES", "890302H", 1, 254500],
        ],
    )
    assert list(gen.revisar(str(ruta))["repetidos"]) == ["890302"]


def test_las_comas_de_la_descripcion_no_se_vuelven_puntos(tmp_path, capsys):
    ruta = _excel(
        tmp_path,
        [
            ["890312", "CIRUGIA PLASTICA, ESTETICA Y RECONSTRUCTIVA", "890312H", 1, 1234567],
            ["890312", "CIRUGIA PLASTICA, ESTETICA Y RECONSTRUCTIVA", "890312H1", 1, 25667],
        ],
    )
    gen._imprimir_revision(gen.revisar(str(ruta)))
    impreso = capsys.readouterr().out
    assert "PLASTICA, ESTETICA" in impreso and "$1.234.567" in impreso


def test_un_excel_sin_las_hojas_no_dice_que_todo_esta_limpio(tmp_path, capsys):
    ruta = _excel(tmp_path, [["399802", "HEMOFILTRACION", "399802H", 1, 5450000]], hoja="OTRA")
    gen._imprimir_revision(gen.revisar(str(ruta)))
    impreso = capsys.readouterr().out
    assert "No se leyó ninguna fila" in impreso
    assert "0" not in impreso.split("No se leyó")[0]


def test_dice_lo_que_hay_hoy_en_el_catalogo(excel, capsys):
    """El catálogo de hoy lo pudo cambiar la Res. 283 después de generar."""
    gen._imprimir_revision(gen.revisar(str(excel), ["890302"]))
    assert "HOY en el catálogo:" in capsys.readouterr().out


def test_revisar_despues_de_la_ruta_no_regenera_el_catalogo(excel, tmp_path):
    """Revisión del 09-10: con «RUTA --revisar» el modo viejo tomaba
    «--revisar» por la versión y regeneraba el catálogo desde cero."""
    import shutil
    import subprocess

    herramienta = Path(gen.__file__)
    copia = tmp_path / "tools"
    copia.mkdir()
    shutil.copy(herramienta, copia / herramienta.name)
    shutil.copy(herramienta.parent / "_dinero.py", copia / "_dinero.py")
    datos = tmp_path / "app" / "data"
    datos.mkdir(parents=True)
    catalogo = datos / "tarifas_propias_hus.json.gz"
    catalogo.write_bytes(b"no se toca")
    for args in ([str(excel), "--revisar"], [str(excel), "--otra-cosa"]):
        subprocess.run(
            [sys.executable, "-I", str(copia / herramienta.name), *args],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert catalogo.read_bytes() == b"no se toca", args
