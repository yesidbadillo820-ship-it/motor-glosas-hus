"""El FUR de servicios del robot es igual a la plantilla del prevalidador (07-12-2026,
AD-28 y AD-29).

LO QUE PASÓ. Yesid subió la `Plantilla_SER.xlsx` del prevalidador para pasarla a JSON. Al
compararla con el robot del motor (`tools/adres/generar_fur_servicios.py`) salió que el
robot escribía «Descripción_del_servicio_o_elemento_reclamado» con tilde, y la plantilla
lo trae sin tilde. Los otros 12 campos eran iguales y en el mismo orden. Yesid: «si es el
de la plantilla, arregle el robot».

Después, Yesid dijo que ese Excel se sube tal cual al prevalidador: «se sube tal cual,
déjelo igual a la plantilla» (AD-29). El robot le ponía una fila 2 de leyenda, colores y
una hoja INFO; subido tal cual, la leyenda habría salido como un servicio.

Lo que se cuida aquí:
- los 13 encabezados son los de la plantilla, en su orden;
- la fila que arma el robot trae exactamente esos campos: si un nombre cambia en un lado y
  no en el otro, la columna saldría vacía en el Excel sin que nadie lo note;
- el Excel es como la plantilla: una sola hoja, «Hoja»; los servicios desde la fila 2;
  todo como texto; la celda sin dato, vacía; la letra, el fondo de los títulos, el ancho
  y el filtro;
- lo que antes decían los colores lo dice el programa al terminar.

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


def _excel(tmp_path, filas) -> Path:
    ruta = tmp_path / "HUS999001_FURSERVICIOS.xlsx"
    gfs.escribir_excel(filas, ruta)
    return ruta


def test_en_el_excel_la_descripcion_queda_en_su_columna(tmp_path):
    hoja = openpyxl.load_workbook(_excel(tmp_path, [gfs.fila_desde_linea(LINEA)]))["Hoja"]
    encabezados = [c.value for c in hoja[1]]
    assert encabezados == PLANTILLA_SER
    columna = encabezados.index("Descripcion_del_servicio_o_elemento_reclamado") + 1
    assert hoja.cell(row=2, column=columna).value == "TERAPIA FÍSICA INTEGRAL"


def test_el_excel_es_igual_a_la_plantilla(tmp_path):
    otra = dict(LINEA, cod_servicio="FMO123", tipo_servicio_fur="", cantidad="2")
    libro = openpyxl.load_workbook(
        _excel(tmp_path, [gfs.fila_desde_linea(LINEA), gfs.fila_desde_linea(otra)])
    )

    # Una sola hoja, como la plantilla: nada de hoja INFO.
    assert libro.sheetnames == ["Hoja"]
    hoja = libro["Hoja"]
    # Los títulos y, desde la fila 2, un servicio por fila: nada de fila de leyenda.
    assert hoja.max_row == 3 and hoja.max_column == 13
    assert [c.value for c in hoja[2]][:3] == ["HUS999001", "900006037", "2"]

    # Todo como texto; la celda sin dato, vacía (sin un texto vacío adentro).
    for fila in hoja.iter_rows(min_row=2):
        for c in fila:
            assert c.value is None or c.data_type == "s", c.coordinate
    vacias = {c.column_letter for c in hoja[2] if c.value is None}
    assert vacias == {"D", "E"}  # los dos del procedimiento quirúrgico

    titulo, dato = hoja["A1"], hoja["A2"]
    assert (titulo.font.name, titulo.font.sz, titulo.font.b) == ("Century Gothic", 11, True)
    assert (titulo.fill.fill_type, titulo.fill.fgColor.rgb) == ("solid", "FFBDD7EE")
    assert (dato.font.name, dato.font.sz, dato.font.b) == ("Century Gothic", 11, False)
    assert dato.fill.fill_type is None
    assert hoja.freeze_panes is None
    assert hoja.auto_filter.ref == "A1:M3"
    assert {hoja.column_dimensions[c].width for c in "ABCDEFGHIJKLM"} == {21.43}


def test_sin_servicios_quedan_solo_los_titulos(tmp_path):
    hoja = openpyxl.load_workbook(_excel(tmp_path, []))["Hoja"]
    assert [c.value for c in hoja[1]] == PLANTILLA_SER and hoja.max_row == 1


def test_lo_que_decian_los_colores_lo_dice_el_programa():
    """Cada columna que no se llena del RIPS sale nombrada en el mensaje final."""
    mensaje = "\n".join(gfs.QUE_COMPLETAR)
    for nombre, auto in gfs.COLUMNAS:
        if not auto:
            assert nombre in mensaje, nombre
    assert "SOAT" in mensaje and "Tipo_de_servicio" in mensaje
