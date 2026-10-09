"""El consolidado tiene que decir CUÁNTAS facturas trae la base y cuáles faltan.

Lección del lote del 15-09-2026: el aviso decía «3039 de las 504 facturas
trabajadas», pero 3.039 eran RENGLONES, no facturas. Con ese texto el auditor
no tenía cómo saber que a la base le faltaba una factura (la HUS550811) y que
sus servicios iban a salir sin `SLNSERPRO`. Ahora se dicen las dos cifras y se
nombra la que falta.
"""

from __future__ import annotations

import importlib
import logging
import sys
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def _base(path: Path, coo, renglones: list[tuple[str, str]]) -> Path:
    """Base DGH mínima: (factura, código de servicio) por renglón."""
    wb = openpyxl.Workbook()
    ws = wb.active
    cols = list(coo.COLS_SERVICIOS)
    ws.append(cols)
    for factura, codigo in renglones:
        fila = [""] * len(cols)
        fila[cols.index("FACTURA")] = factura
        fila[cols.index("SLNSERPRO_SERVICIO")] = codigo
        fila[cols.index("Vr_SERVICIO")] = 1000
        ws.append(fila)
    wb.save(path)
    wb.close()
    return path


def test_dice_renglones_y_facturas_por_separado(coo, tmp_path, caplog):
    # 4 renglones, pero de 2 facturas: el aviso viejo decía "4 de las 3".
    base = _base(
        tmp_path / "DGReport.xlsx",
        coo,
        [("HUS0000546717", "903883"), ("HUS0000546717", "890201"), ("HUS0000546718", "903883")],
    )
    with caplog.at_level(logging.INFO):
        filas, _cruces = coo.cargar_base_dgh(base, {"HUS546717", "HUS546718", "HUS550811"})
    assert len(filas) == 3
    assert "3 renglones de 2 de las 3 facturas trabajadas" in caplog.text


def test_nombra_la_factura_que_la_base_no_trae(coo, tmp_path, caplog):
    # El caso real: la base cubría 503 de 504 y la que faltaba era la HUS550811.
    base = _base(tmp_path / "DGReport.xlsx", coo, [("HUS0000546717", "903883")])
    with caplog.at_level(logging.WARNING):
        coo.cargar_base_dgh(base, {"HUS546717", "HUS550811"})
    assert "1 factura(s) del cargue NO están en la base DGH" in caplog.text
    assert "HUS550811" in caplog.text
    # Dice lo que de verdad pasa (09-10-2026): esos servicios no salen «sin
    # SLNSERPRO» para completarlos a mano; quedan FUERA, en NO_INCLUIDOS.
    assert "quedan FUERA del OBJECIONES" in caplog.text
    assert "NO_INCLUIDOS" in caplog.text
    assert "saldrán sin SLNSERPRO" not in caplog.text


def test_si_la_base_las_trae_todas_no_alarma(coo, tmp_path, caplog):
    base = _base(
        tmp_path / "DGReport.xlsx",
        coo,
        [("HUS0000546717", "903883"), ("HUS0000546718", "890201")],
    )
    with caplog.at_level(logging.WARNING):
        coo.cargar_base_dgh(base, {"HUS546717", "HUS546718"})
    assert "NO están en la base DGH" not in caplog.text


def test_muchas_faltantes_se_muestran_recortadas(coo, tmp_path, caplog):
    base = _base(tmp_path / "DGReport.xlsx", coo, [("HUS0000546717", "903883")])
    objetivo = {"HUS546717"} | {f"HUS55{i:04d}" for i in range(20)}
    with caplog.at_level(logging.WARNING):
        coo.cargar_base_dgh(base, objetivo)
    assert "20 factura(s) del cargue NO están en la base DGH" in caplog.text
    assert "…" in caplog.text
