"""«Radicar facturas nuevas»: de qué envío es cada factura y las urgentes primero.

P-184. Salió en la prueba en vivo del 10-11-2026 y Yesid lo confirmó el 09-12-2026
(G-73: «B: confirmo todas»):
- la pantalla y la lista dicen de qué envío es cada factura: en Y: y en el DGH el
  trabajo va por envío, y el «OK» se le pone al envío;
- las LISTAS a 2 o 3 días de pasar los 22 días hábiles (DE56) salen primero y en
  amarillo.
"""

from __future__ import annotations

import io
from datetime import date, timedelta

import openpyxl

from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf

HOY = date(2026, 11, 4)


def _hace(dias_habiles: int) -> date:
    """El día de la factura para que a HOY lleve esos días hábiles."""
    d = HOY
    while inf._dias_habiles(d, HOY) < dias_habiles:
        d -= timedelta(days=1)
    return d


def _fila(numero: str, dias: int, envio: str, estado: str = rf.LISTA) -> dict:
    return {
        "factura": numero,
        "entidad": "NUEVA EPS",
        "nit": "900156264",
        "mes": "2026-10",
        "estado": estado,
        "motivos": [] if estado == rf.LISTA else ["LE FALTA EL XML"],
        "situacion": inf.ESTADO_PENDIENTE,
        "donde": "En Y:",
        "valor": 100000,
        "f_factura": _hace(dias).isoformat(),
        "dias_desde_factura": dias,
        "envio": envio,
        "codigos": "",
        "falta_en_net22": "",
        "carpeta": "",
        "carpeta_net22": "",
        "archivos": [],
    }


def _contenido() -> dict:
    return {
        "generado_en": "2026-11-04T08:00:00",
        "filas": [
            _fila("HUS0000950001", 5, "1201"),  # lista, a tiempo
            _fila("HUS0000950002", 20, "1203"),  # lista, le quedan 2: urgente
            _fila("HUS0000950003", 19, "1202"),  # lista, le quedan 3: urgente
            _fila("HUS0000950004", 21, "1201", estado=rf.NO_LISTA),  # no lista: no es urgente
        ],
    }


def test_cada_factura_dice_su_envio():
    filas = {f["factura"]: f for f in rf.revisar(_contenido(), dia=HOY)["filas"]}
    assert filas["HUS0000950001"]["envio"] == "1201"
    assert filas["HUS0000950002"]["envio"] == "1203"


def test_las_listas_a_tres_dias_o_menos_van_primero():
    r = rf.revisar(_contenido(), dia=HOY)
    orden = [f["factura"] for f in r["filas"]]
    # Las dos urgentes (por envío: 1202 y 1203), la otra lista y, al final, la no lista.
    assert orden == ["HUS0000950003", "HUS0000950002", "HUS0000950001", "HUS0000950004"]
    quedan = {f["factura"]: (f["quedan"], f["urgente"]) for f in r["filas"]}
    assert quedan["HUS0000950002"] == (2, True)
    assert quedan["HUS0000950003"] == (3, True)
    assert quedan["HUS0000950001"] == (17, False)
    assert quedan["HUS0000950004"][1] is False, "solo las LISTAS"
    assert r["totales"]["urgentes"] == 2


def test_el_excel_trae_el_envio_y_las_urgentes_en_amarillo():
    r = rf.revisar(_contenido(), dia=HOY, tope=None)
    hoja = openpyxl.load_workbook(io.BytesIO(rf.excel(r, dia=HOY)))["POR RADICAR"]
    cabeza = [c.value for c in hoja[1]]
    assert "Envío" in cabeza and "Días hábiles que le quedan" in cabeza
    col_factura = cabeza.index("Factura")
    col_envio = cabeza.index("Envío")
    filas = list(hoja.iter_rows(min_row=2))
    assert filas[0][col_factura].value == "HUS0000950003"
    assert filas[0][col_envio].value == "1202"
    assert filas[0][0].fill.fgColor.rgb.endswith("FFF2CC"), "la urgente va en amarillo"
    assert not filas[2][0].fill.fgColor.rgb.endswith("FFF2CC"), "la que está a tiempo no"
    leame = " ".join(
        str(c.value or "")
        for fila in openpyxl.load_workbook(io.BytesIO(rf.excel(r, dia=HOY)))["LEAME"].iter_rows()
        for c in fila
    )
    assert "En amarillo y primero" in leame
