"""El FUR de servicios del robot lleva los nombres de la plantilla del prevalidador
(07-12-2026, AD-28).

LO QUE PASÓ. Yesid subió la `Plantilla_SER.xlsx` del prevalidador para pasarla a JSON. Al
compararla con el robot del motor (`tools/adres/generar_fur_servicios.py`) salió que el
robot escribía «Descripción_del_servicio_o_elemento_reclamado» con tilde, y la plantilla
lo trae sin tilde. Los otros 12 campos eran iguales y en el mismo orden. Yesid: «si es el
de la plantilla, arregle el robot».

Lo que se cuida aquí:
- los 13 encabezados son los de la plantilla, en su orden;
- la fila que arma el robot trae exactamente esos campos: si un nombre cambia en un lado y
  no en el otro, la columna saldría vacía en el Excel sin que nadie lo note;
- en el Excel, la descripción queda en su columna.

La factura y el servicio son inventados.
"""

from __future__ import annotations

import sys
from pathlib import Path

import openpyxl

_ADRES = str(Path(__file__).resolve().parent.parent.parent / "tools" / "adres")
if _ADRES not in sys.path:
    sys.path.insert(0, _ADRES)

import generar_fur_servicios as gfs  # noqa: E402

#: La fila 1 de la `Plantilla_SER.xlsx` que subió Yesid el 07-12-2026, tal cual.
PLANTILLA_SER = [
    "NUM_FACTURA",
    "NIT_PRESTADOR",
    "Tipo_de_servicio",
    "Codigo_general_del_procedimiento_quirurgico",
    "Consecutivo_procedimiento_quirurgico",
    "Codigo_del_servicio",
    "Codificacion_CUPS",
    "Descripcion_del_servicio_o_elemento_reclamado",
    "Cantidad_de_servicios",
    "Valor_unitario_facturado",
    "Valor_unitario_reclamado",
    "Valor_total_facturado",
    "Valor_total_reclamado",
]

LINEA = {
    "num_factura": "HUS999001",
    "nit_prestador": "900006037",
    "tipo_servicio_fur": "2",
    "cod_servicio": "29112",
    "cups": "931001",
    "descripcion": "TERAPIA FÍSICA INTEGRAL",
    "cantidad": "1",
    "vr_unitario": "35100",
    "vr_total": "35100",
}


def test_los_encabezados_son_los_de_la_plantilla():
    assert [nombre for nombre, _auto in gfs.COLUMNAS] == PLANTILLA_SER


def test_la_fila_trae_los_mismos_campos_en_el_mismo_orden():
    assert list(gfs.fila_desde_linea(LINEA)) == PLANTILLA_SER


def test_en_el_excel_la_descripcion_queda_en_su_columna(tmp_path):
    ruta = tmp_path / "HUS999001_FURSERVICIOS.xlsx"
    gfs.escribir_excel([gfs.fila_desde_linea(LINEA)], ruta, {"num_factura": "HUS999001"})

    hoja = openpyxl.load_workbook(ruta)["FUR_SERVICIOS"]
    encabezados = [c.value for c in hoja[1]]
    assert encabezados == PLANTILLA_SER
    # Fila 2: la leyenda de qué se llenó solo; fila 3: el primer servicio.
    columna = encabezados.index("Descripcion_del_servicio_o_elemento_reclamado") + 1
    assert hoja.cell(row=3, column=columna).value == "TERAPIA FÍSICA INTEGRAL"
