"""La base de DGH con la columna del código llamada «SERVICIOS DGH» (09-11-2026).

El export «10-OCTUBRE … SERVICIOS FACTURADOS DGH» que Yesid tenía en el PC
trae el código de servicio de DGH en «SERVICIOS DGH», no en
«SLNSERPRO_SERVICIO». El buscador lo descartó como «no es la base de
servicios». El motor común (`_cruce_dgh.py`) ya conocía ese nombre y los demás
que DGH le pone a la columna; las tres herramientas de COOSALUD no.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FACT = "HUS0000561646"
# El encabezado tal cual del export real del 21-10-2026.
COLS = [
    "SERVICIOS DGH",
    "DESCRIPCION INSTITUCIONAL",
    "SLNSERPRO_CUPS",
    "DESCRIPCION CUPS",
    "CODIGO_MEDICAMENTO",
    "FACTURA",
    "CAT_SERVICIOS",
    "Vr_SERVICIO",
    "SALDO_FACT",
]
FILAS = [
    ["903883H", "GLUCOSA SEMIAUTOMATIZADA", "903883", "GLUCOSA", None, FACT, 1, 11523, 900000],
    ["1982214-2", "DEXTROSA AL 10%", "1982214-2", "DEXTROSA", "1982214-2", FACT, 2, 10200, 900000],
]


@pytest.fixture(scope="module")
def tools():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield {
            n: importlib.import_module(n)
            for n in ("_cruce_dgh", "filtrar_base_dgh", "consolidar_coosalud")
        } | {"verificar": importlib.import_module("verificar_objeciones_dgh")}
    finally:
        sys.path.remove(str(_TOOLS))


def _base(ruta: Path) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(COLS)
    for f in FILAS:
        ws.append(f)
    wb.save(ruta)
    wb.close()
    return ruta


def test_los_nombres_del_codigo_quedan_como_slnserpro_servicio(tools):
    cr = tools["_cruce_dgh"]
    assert cr.con_codigo_slnserpro(COLS)[0] == "SLNSERPRO_SERVICIO"
    assert cr.con_codigo_slnserpro(["FACTURA", "servicos dgh"]) == ["FACTURA", "SLNSERPRO_SERVICIO"]
    # Si ya viene la columna con su nombre, no se toca nada.
    ya = ["FACTURA", "SLNSERPRO_SERVICIO", "SERVICIOS DGH"]
    assert cr.con_codigo_slnserpro(ya) == ya


def test_el_buscador_usa_la_base_y_la_entrega_con_slnserpro(tools, tmp_path, capsys):
    fb = tools["filtrar_base_dgh"]
    _base(tmp_path / "PC" / "SERVICIOS FACTURADOS DGH.xlsx")

    codigo = fb.main(
        [
            "--buscar",
            "--raiz",
            str(tmp_path / "PC"),
            "--catalogo",
            str(tmp_path / "memoria.json"),
            "--facturas",
            FACT,
            "--salida",
            str(tmp_path / "salida.xlsx"),
        ]
    )

    assert codigo == 0
    assert "no es la base de servicios" not in capsys.readouterr().out
    wb = openpyxl.load_workbook(tmp_path / "salida.xlsx", read_only=True)
    filas = [list(r) for r in wb["BASE"].iter_rows(values_only=True)]
    wb.close()
    col = filas[0].index("SLNSERPRO_SERVICIO")
    assert [f[col] for f in filas[1:]] == ["903883H", "1982214-2"]


def test_el_consolidado_cruza_con_el_codigo_de_dgh(tools, tmp_path):
    coo = tools["consolidar_coosalud"]
    filas, cruce = coo.cargar_base_dgh(_base(tmp_path / "DGReport.xlsx"), {coo.norm_factura(FACT)})
    cols = list(coo.COLS_SERVICIOS)
    assert [f[cols.index("SLNSERPRO_SERVICIO")] for f in filas] == ["903883H", "1982214-2"]
    # El portal dice 903883 y DGH tiene 903883H: el cruce lleva al código de DGH,
    # que es el que va al OBJECIONES.
    f = coo.norm_factura(FACT)
    assert cruce["srv_exact"][(f, "903883H")] == "903883H"
    assert cruce["exact"][(f, "903883")] == "903883H"


def test_el_verificador_lee_la_base(tools, tmp_path):
    ind = tools["verificar"].indice_desde_base(_base(tmp_path / "DGReport.xlsx"))
    assert ind.codigos[next(iter(ind.codigos))] == {"903883H", "1982214-2"}
