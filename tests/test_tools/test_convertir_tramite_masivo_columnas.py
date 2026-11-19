"""convertir_tramite_masivo.py lee cada columna por su nombre, no por su lugar.

19-11-2026: el export del DGH del Dispensario («RTA_GLOSA_DISPENSARIO.xlsx»)
llegó con una columna de más, «CCCC» (una copia de la factura), metida justo
después de la factura. Todo lo de la derecha quedó corrido un lugar. Leyendo
por posición, el «valor objetado» salía del nombre del Dispensario y la
«respuesta» era el código del centro de costo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import convertir_tramite_masivo as conv  # noqa: E402

# Los 33 encabezados del export, en el orden de siempre (los de en medio no
# los usa el convertidor; se ponen para que las posiciones sean las reales).
_ENCABEZADO = [f"Otra.Columna{i}" for i in range(33)]
_ENCABEZADO[7] = "RecepcionObjecion.FacturaCartera.Factura"
_ENCABEZADO[23] = "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion"
_ENCABEZADO[24] = "ListadoConceptos.ValorAceptado"
_ENCABEZADO[25] = "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo"
_ENCABEZADO[30] = "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion"
_ENCABEZADO[32] = "ListadoConceptos.Observaciones"
_ENCABEZADO[20] = "RecepcionObjecion.FacturaCartera.Tercero.NombreCompletoAN"
_ENCABEZADO[31] = (
    "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.CentroCosto.Codigo"
)


def _renglon(factura: str, objetado: int, aceptado: int, codigo: str, servicio: str, texto: str):
    r = [None] * 33
    r[7] = factura
    r[20] = "DISPENSARIO MEDICO BUCARAMANGA "
    r[23] = objetado
    r[24] = aceptado
    r[25] = codigo
    r[30] = servicio
    r[31] = "731101"
    r[32] = texto
    return r


_RENGLONES = [
    _renglon(
        "HUS0000566666", 16209, 0, "TA0201", "CONSULTA DE CONTROL", "NO SE ACEPTA LA GLOSA UNO"
    ),
    _renglon("HUS0000566666", 7473, 0, "TA0801", "ECOGRAFIA", "NO SE ACEPTA LA GLOSA DOS"),
    _renglon("HUS0000569738", 1700, 0, "TA0801", "CITOLOGIA", "NO SE ACEPTA LA GLOSA TRES"),
]


def _export(tmp_path: Path, encabezado: list, renglones: list, columna_extra: bool) -> Path:
    wb = Workbook()
    ws = wb.active
    enc = list(encabezado)
    if columna_extra:
        enc.insert(8, "CCCC")
    ws.append(enc)
    for r in renglones:
        fila = list(r)
        if columna_extra:
            fila.insert(8, r[7])
        ws.append(fila)
    ruta = tmp_path / ("con_cccc.xlsx" if columna_extra else "normal.xlsx")
    wb.save(ruta)
    return ruta


def _salida(ruta: Path) -> list[tuple]:
    ws = load_workbook(ruta)["Respuestas Glosa"]
    return [tuple(r) for r in ws.iter_rows(min_row=2, values_only=True)]


_ESPERADO = [
    ("HUS0000566666", 1, "TA0201", "CONSULTA DE CONTROL", 16209, 0, "NO SE ACEPTA LA GLOSA UNO"),
    ("HUS0000566666", 2, "TA0801", "ECOGRAFIA", 7473, 0, "NO SE ACEPTA LA GLOSA DOS"),
    ("HUS0000569738", 1, "TA0801", "CITOLOGIA", 1700, 0, "NO SE ACEPTA LA GLOSA TRES"),
]


@pytest.mark.parametrize("columna_extra", [False, True], ids=["export_normal", "con_columna_CCCC"])
def test_lee_lo_mismo_con_o_sin_la_columna_de_mas(tmp_path, columna_extra):
    origen = _export(tmp_path, _ENCABEZADO, _RENGLONES, columna_extra)
    destino = tmp_path / "salida.xlsx"
    assert conv.convertir(origen, destino) == (2, 3)
    assert _salida(destino) == _ESPERADO


def test_un_export_sin_esos_nombres_se_lee_por_las_posiciones_de_siempre(tmp_path):
    sin_nombres = [f"Columna{i}" for i in range(33)]
    origen = _export(tmp_path, sin_nombres, _RENGLONES, columna_extra=False)
    destino = tmp_path / "salida.xlsx"
    conv.convertir(origen, destino)
    assert _salida(destino) == _ESPERADO


def test_un_export_con_algunos_nombres_y_otros_no_se_detiene():
    incompleto = list(_ENCABEZADO)
    incompleto[32] = "Observaciones del detalle"
    with pytest.raises(ValueError, match="ListadoConceptos.Observaciones"):
        conv.indices_de_columnas(incompleto)


def test_los_indices_con_la_columna_de_mas_quedan_corridos_un_lugar():
    enc = list(_ENCABEZADO)
    enc.insert(8, "CCCC")
    col = conv.indices_de_columnas(enc)
    assert col == {
        "factura": 7,
        "objetado": 24,
        "aceptado": 25,
        "codigo": 26,
        "servicio": 31,
        "obs": 33,
    }
