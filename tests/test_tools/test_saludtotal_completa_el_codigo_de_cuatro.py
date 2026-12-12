"""SALUD TOTAL: el código de glosa de 4 caracteres se completa con «01» (P-81, 09-12-2026).

LO QUE PASABA. En el lote de SALUD TOTAL del 13-10-2026 el código de glosa vino de 4
caracteres: TA02, SO34, CO07. El archivo que subió Yesid los llevaba completados (TA0201,
SO3401, CO0701) y DGH los aceptó. El bot los pasaba tal cual, así que desde el botón
salían de 4 y había que revisar esa columna antes de subir.

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «E: de acuerdo con la propuesta de cada
una». P-81: el bot completa con «01», como SAVIA (P-22).

LO QUE HACE. La regla vive una sola vez, en el motor común (`_cruce_dgh`), y la usan
los dos bots. El código que ya viene de 6, o que no tiene la forma de dos letras y dos
números, se deja tal cual: no se adivina.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cruce  # noqa: E402
import organizar_objeciones_saludtotal as st  # noqa: E402
import organizar_objeciones_savia as savia  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_HEADERS = [
    "NumeroFac_",
    "NombreServicio",
    "CantidadFac",
    "ValorGlosaTotalxServ",
    "Observaciones",
    "CodMotvGlosaEspc",
]


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("TA02", "TA0201"),
        ("so34", "SO3401"),
        (" CO07 ", "CO0701"),
        ("CL0801", "CL0801"),  # ya viene de 6: no se toca
        ("TA0601", "TA0601"),
        ("TA2", "TA2"),  # no tiene la forma: no se adivina
        ("T402", "T402"),
        ("", ""),
        (None, ""),
    ],
)
def test_la_regla_comun(entrada, esperado):
    assert cruce.completar_codigo_de_cuatro(entrada) == esperado


def test_savia_sigue_igual_con_la_regla_comun():
    """P-22: SAVIA ya completaba así; ahora con la misma función."""
    assert savia.codigo_dispensario("TA08") == "TA0801"
    assert savia.codigo_dispensario("TA08", sufijo="03") == "TA0803"
    assert savia.codigo_dispensario("TA08", mapa={"TA08": "TA0805"}) == "TA0805"
    assert savia.codigo_dispensario("CL0801") == "CL0801"


def _lote(tmp_path: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(_HEADERS)
    ws.append([464306, "CONSULTA DE MEDICINA GENERAL", 1, 41500, "TARIFA", "TA02"])
    ws.append([464306, "HEMOGRAMA", 1, 18000, "SOPORTE", "SO34"])
    ws.append([464307, "ACETAMINOFEN 500 MG", 10, 3000, "COBERTURA", "CO07"])
    ws.append([464308, "ESTANCIA", 1, 357700, "PERTINENCIA", "CL0801"])
    ruta = tmp_path / "saludtotal.xlsx"
    wb.save(str(ruta))
    return ruta


def test_el_bot_completa_el_codigo_de_cuatro(tmp_path):
    regs = st.construir_registros(_lote(tmp_path), fecha=dt.datetime(2026, 12, 9), consecutivo=1)
    assert [r["CRNCONOBJ"] for r in regs] == ["TA0201", "SO3401", "CO0701", "CL0801"]
    # La observación del formato empieza con el mismo código que la columna.
    for r in regs:
        assert str(r["CRDOBSERV"]).startswith(r["CRNCONOBJ"])
    # No cambia ningún valor ni el tipo de objeción por factura.
    assert [r["CROVALOBJ"] for r in regs] == [41500, 18000, 3000, 357700]
    assert {r["CRNCXC"]: r["CROTIPOBJ"] for r in regs} == {
        "HUS0000464306": 0,
        "HUS0000464307": 0,
        "HUS0000464308": 1,
    }


def test_la_traza_del_cruce_lleva_el_codigo_completo(tmp_path):
    trazas: list[dict] = []
    st.construir_registros(
        _lote(tmp_path),
        fecha=dt.datetime(2026, 12, 9),
        consecutivo=1,
        servicios_dgh={},
        trazas=trazas,
    )
    assert [t["codigo_objecion"] for t in trazas] == ["TA0201", "SO3401", "CO0701", "CL0801"]


def test_las_reglas_de_dgh_pasan_con_el_codigo_completo(tmp_path):
    """La regla 4 (el código va limpio, de 6) se cumple sobre el archivo terminado."""
    regs = st.construir_registros(_lote(tmp_path), fecha=dt.datetime(2026, 12, 9), consecutivo=1)
    assert all(len(str(r["CRNCONOBJ"])) == 6 for r in regs)
