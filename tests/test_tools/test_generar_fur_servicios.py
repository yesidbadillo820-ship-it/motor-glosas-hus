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


# ── El piloto con la HUS593343 (07-12-2026) ──────────────────────────────────
#
# En el PC, el robot leyó el RIPS de la HUS593343 (20 sesiones de terapia de $35.100)
# y dejó vacías la descripción y el código del servicio de las 20: la factura junta las
# sesiones en una línea (20 × $35.100 = $702.000, código propio del HUS 85000000). La
# plantilla de Yesid trae «TERAPIA FÍSICA INTEGRAL» y el SOAT 29112, que es lo que da la
# tabla oficial CUPS→SOAT del motor para el CUPS 931001.

#: Una fila de la `Plantilla_SER.xlsx` de Yesid, tal cual (son las 20 iguales).
FILA_DE_LA_PLANTILLA = [
    "HUS593343",
    "900006037",
    "2",
    None,
    None,
    "29112",
    "931001",
    "TERAPIA FÍSICA INTEGRAL",
    "1",
    "35100",
    "35100",
    "35100",
    "35100",
]

SESION = {
    "num_factura": "HUS593343",
    "nit_prestador": "900006037",
    "tipo_rips": "procedimientos",
    "tipo_servicio_fur": "2",
    "cod_servicio": "",
    "cups": "931001",
    "descripcion": "",
    "cantidad": "1",
    "vr_unitario": "35100",
    "vr_total": "35100",
}
LINEA_DE_LA_FACTURA = {
    "85000000": {
        "descripcion": "TERAPIA FÍSICA INTEGRAL",
        "cantidad": "20.00",
        "vr_unitario": "35100.00",
        "vr_total": "702000.00",
    }
}


def test_la_linea_que_junta_las_sesiones_les_da_su_descripcion():
    lineas = [dict(SESION) for _ in range(20)]
    usadas: set = set()
    lineas = [gfs.enriquecer_con_factura(ln, LINEA_DE_LA_FACTURA, usadas) for ln in lineas]
    assert not any(ln["descripcion"] for ln in lineas), "una por una no se emparejan"
    lineas = gfs.agrupar_con_factura(lineas, LINEA_DE_LA_FACTURA, usadas)
    assert {ln["descripcion"] for ln in lineas} == {"TERAPIA FÍSICA INTEGRAL"}
    # El código de la factura (el propio del HUS) no va como código del servicio.
    assert {ln["cod_servicio"] for ln in lineas} == {""}


def test_si_las_cantidades_no_cuadran_no_se_adivina():
    lineas = [dict(SESION) for _ in range(19)]
    assert not any(
        ln["descripcion"] for ln in gfs.agrupar_con_factura(lineas, LINEA_DE_LA_FACTURA, set())
    )
    otra_tarifa = [dict(SESION, vr_unitario="36000", vr_total="36000") for _ in range(20)]
    assert not any(
        ln["descripcion"] for ln in gfs.agrupar_con_factura(otra_tarifa, LINEA_DE_LA_FACTURA, set())
    )


def test_el_codigo_soat_sale_de_la_tabla_oficial():
    assert gfs.codigo_soat("931001") == "29112"
    assert gfs.codigo_soat("890201") == "39141"
    # Varios SOAT (1101, 1102 y 1103) o ninguno: vacío, nunca se adivina.
    assert gfs.codigo_soat("012403") == ""
    assert gfs.codigo_soat("999999") == "" and gfs.codigo_soat("") == ""
    assert gfs.con_codigo_soat(dict(SESION))["cod_servicio"] == "29112"
    # El medicamento conserva el código que trae el RIPS.
    medicamento = dict(SESION, tipo_rips="medicamentos", cod_servicio="19938542-01")
    assert gfs.con_codigo_soat(medicamento)["cod_servicio"] == "19938542-01"


def _servidor(raiz: Path) -> Path:
    """La carpeta de la HUS593343 como la deja el servidor de facturación electrónica."""
    import json

    carpeta = raiz / "202611" / "FACTURAS_SALUD" / "HUS593343"
    (carpeta / "RIPS").mkdir(parents=True)
    procedimientos = [{"codProcedimiento": "931001", "vrServicio": 35100} for _ in range(20)]
    rips = {
        "numDocumentoIdObligado": "900006037",
        "numFactura": "HUS593343",
        "usuarios": [
            {"numDocumentoIdentificacion": "0", "servicios": {"procedimientos": procedimientos}}
        ],
    }
    (carpeta / "RIPS" / "Rips_HUS593343.json").write_text(json.dumps(rips), encoding="utf-8")
    # Lo que se mandó al validador y lo que contestó: no son el RIPS.
    (carpeta / "RIPS" / "EnvioDoker_HUS593343.json").write_text("{}", encoding="utf-8")
    (carpeta / "RIPS" / "ResultadosDoker_HUS593343.json").write_text("{}", encoding="utf-8")
    factura = (
        "<Invoice><cac:InvoiceLine><cbc:InvoicedQuantity>20.00</cbc:InvoicedQuantity>"
        "<cbc:LineExtensionAmount>702000.00</cbc:LineExtensionAmount><cac:Item>"
        "<cbc:Description>TERAPIA FÍSICA INTEGRAL</cbc:Description>"
        "<cac:SellersItemIdentification><cbc:ID>85000000</cbc:ID>"
        "</cac:SellersItemIdentification></cac:Item><cac:Price>"
        "<cbc:PriceAmount>35100.00</cbc:PriceAmount></cac:Price></cac:InvoiceLine></Invoice>"
    )
    (carpeta / "fv09000060370002600625120.xml").write_text(factura, encoding="utf-8")
    (carpeta / "ad09000060370002600625120.xml").write_text("<AttachedDocument/>", "utf-8")
    return carpeta


def _correr(monkeypatch, *argumentos: str) -> int:
    monkeypatch.setattr(sys, "argv", ["generar_fur_servicios.py", *argumentos])
    return gfs.main()


def test_de_punta_a_punta_sale_igual_a_la_plantilla(tmp_path, monkeypatch):
    raiz = tmp_path / "net22"
    _servidor(raiz)
    salida = tmp_path / "HUS593343_FURSERVICIOS.xlsx"
    assert (
        _correr(
            monkeypatch,
            "--factura",
            "HUS593343",
            "--mes",
            "202611",
            "--net22",
            str(raiz),
            "--salida",
            str(salida),
        )
        == 0
    )
    hoja = openpyxl.load_workbook(salida)["Hoja"]
    filas = [list(f) for f in hoja.iter_rows(min_row=2, values_only=True)]
    assert len(filas) == 20
    assert all(f == FILA_DE_LA_PLANTILLA for f in filas)


def test_la_carpeta_del_servidor_tambien_sirve_con_carpeta(tmp_path, monkeypatch):
    carpeta = _servidor(tmp_path / "net22")
    assert gfs.hallar_rips(carpeta).name == "Rips_HUS593343.json"
    salida = tmp_path / "salida.xlsx"
    assert _correr(monkeypatch, "--carpeta", str(carpeta), "--salida", str(salida)) == 0
    fila = next(openpyxl.load_workbook(salida)["Hoja"].iter_rows(min_row=2, values_only=True))
    assert list(fila) == FILA_DE_LA_PLANTILLA


def test_la_factura_que_no_esta_lo_dice(tmp_path, monkeypatch):
    _servidor(tmp_path / "net22")
    salida = tmp_path / "salida.xlsx"
    codigo = _correr(
        monkeypatch,
        "--factura",
        "HUS111111",
        "--mes",
        "202611",
        "--net22",
        str(tmp_path / "net22"),
        "--salida",
        str(salida),
    )
    assert codigo == 1 and not salida.exists()


def test_los_meses_recientes():
    from datetime import date

    meses = gfs.periodos_recientes(date(2026, 2, 10), 4)
    assert meses == ["202602", "202601", "202512", "202511"]
