"""Pruebas de tools/sacar_de_bd_radicacion.py.

Desde el 09-11-2026 el bot vive en el repositorio. Antes iba por el chat, y se
perdió con el contenedor. La trampa que ya hizo daño el 19-10: tomar
«Valor Factura» como si fuera el número de la factura. Así salió un renglón de
2021, de otra factura, para la HUS520200.
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import sacar_de_bd_radicacion as bd  # noqa: E402

ENC_RAD = [
    "NO RADICACION",
    "FECHA RADICACION",
    "FACTURA",
    "FECHA FACTURA",
    "Valor Factura",
    "NIT",
    "ENTIDAD",
]


def _bd(tmp_path: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BD RADICACION"
    ws.append(["BASE DE RADICACION DE CARTERA"])  # un título arriba del encabezado
    ws.append(ENC_RAD)
    ws.append(
        [
            "209451",
            datetime(2025, 4, 23),
            "HUS0000365639",
            "03/04/2025",
            2412312,
            "900226715",
            "COOSALUD",
        ]
    )
    # La trampa: otra factura que vale $520.200.
    ws.append(
        [
            "29524",
            datetime(2021, 4, 8),
            "HUS0000011032",
            "27/01/2021",
            520200,
            "900226715",
            "COOSALUD",
        ]
    )
    ws.append(
        [
            "228904",
            datetime(2026, 6, 6),
            "HUS0000520200",
            "29/05/2026",
            3864466,
            "900226715",
            "COOSALUD",
        ]
    )
    # Las series viejas con el mismo número (09-11-2026): no son la factura.
    ws.append(
        [
            "16813",
            datetime(2016, 3, 18),
            "EHUS0000365639",
            "09/09/2011",
            26600,
            "899999026",
            "CAPRECOM",
        ]
    )
    ws.append(
        [
            "17938",
            datetime(2016, 7, 8),
            "HUSE0000365639",
            "23/06/2016",
            33801,
            "800140949",
            "CAFESALUD",
        ]
    )
    ws2 = wb.create_sheet("DEVOLUCIONES")
    ws2.append(["ESTADO", "FACTURA", "FECHA RECEPCION DGH GLOSA Y/O DEV.", "NIT"])
    ws2.append(["Factura_Devuelta", 365639, datetime(2025, 6, 16), "900226715"])
    ruta = tmp_path / "DB GLOSAS Y RADICACION OCT 2026.xlsx"
    wb.save(ruta)
    return ruta


def _correr(tmp_path: Path, facturas: list[str]) -> tuple[int, list[list[str]]]:
    lista = tmp_path / "LISTA.txt"
    lista.write_text("\n".join(facturas) + "\n", encoding="utf-8")
    salida = tmp_path / "sub" / "BD_RADICACION.csv"
    codigo = bd.main(
        ["--excel", str(_bd(tmp_path)), "--lista", str(lista), "--salida", str(salida)]
    )
    with salida.open(encoding="utf-8-sig") as fh:
        return codigo, list(csv.reader(fh, delimiter=";"))


def test_valor_factura_no_es_el_numero_de_la_factura(tmp_path):
    codigo, filas = _correr(tmp_path, ["HUS0000520200", "HUS365639"])
    assert codigo == 0
    datos = [f for f in filas if f[0] != "HOJA"]
    rad = [f for f in datos if f[0] == "BD RADICACION"]
    # La HUS520200 sale una sola vez, con su renglón de 2026; nunca el de $520.200.
    assert [(f[2], f[1], f[3]) for f in rad if f[2] == "HUS0000520200"] == [
        ("HUS0000520200", "5", "SÍ")
    ]
    assert not any("HUS0000011032" in f for f in datos)


def test_saca_todas_las_hojas_con_su_renglon(tmp_path):
    _, filas = _correr(tmp_path, ["365639"])
    datos = [f for f in filas if f[0] != "HOJA"]
    assert [(f[0], f[1], f[2], f[3]) for f in datos] == [
        ("BD RADICACION", "3", "HUS0000365639", "SÍ"),
        ("DEVOLUCIONES", "2", "HUS0000365639", "SÍ"),
    ]
    # Cada hoja escribe su encabezado antes de sus renglones.
    assert [f[4:] for f in filas if f[0] == "HOJA"][0] == ENC_RAD


def test_la_columna_factura_ignora_valor_fecha_y_total():
    assert bd.columnas_factura(
        ["FACTURA", "Valor Factura", "FECHA FACTURA", "TOTAL FACTURA", "NUMERO FACTURA"]
    ) == {0, 4}


def test_lista_vacia_o_excel_que_no_existe(tmp_path):
    vacia = tmp_path / "VACIA.txt"
    vacia.write_text("\n", encoding="utf-8")
    salida = str(tmp_path / "x.csv")
    assert bd.main(["--excel", str(_bd(tmp_path)), "--lista", str(vacia), "--salida", salida]) == 1
    assert (
        bd.main(["--excel", str(tmp_path / "no.xlsx"), "--lista", str(vacia), "--salida", salida])
        == 1
    )


def test_las_series_viejas_ehus_y_huse_no_son_la_factura(tmp_path):
    # En la BD de octubre salieron 674 renglones de «HUSE…» y «EHUS…» de otras
    # entidades (2011-2018), marcados como si fueran las facturas de COOSALUD.
    _, filas = _correr(tmp_path, ["HUS365639"])
    datos = [f for f in filas if f[0] != "HOJA"]
    assert not any("EHUS0000365639" in f or "HUSE0000365639" in f for f in datos)
    assert bd.numero("EHUS0000365639") == bd.numero("HUSE0000365639") == ""
    assert bd.numero("HUS0000365639") == bd.numero("365639") == "365639"
