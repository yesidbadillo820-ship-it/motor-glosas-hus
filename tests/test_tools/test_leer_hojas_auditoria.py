"""La lectura rápida de hojas de cálculo y textos (auditoría Guane / Comparta, 16-12-2026).

La usa `que_trae_el_origen.py` para buscar los números de las facturas reclamadas dentro de
lo que se bajó del NAS de Comparta: 4.183 Excel (61 GB), 376 TXT, 49 correos y 57 Word. Con
openpyxl, un Excel de 12 MB tardaba 31 segundos; esta lectura, de 1 a 1,5.

Lo que se comprueba aquí, con archivos inventados (ninguna factura ni paciente de verdad):
- encuentra el número en celdas de número, de texto compartido, de texto escrito en la
  celda y de fórmula, con su hoja, su renglón y su columna;
- no lo encuentra dentro de un número más largo, y sí con ceros a la izquierda;
- la columna de plata se marca como tal, y la de facturas por su título o por lo que trae;
- el renglón completo sale con los títulos, y la fecha de Excel como fecha;
- lo mismo en un CSV, un TXT sin separador, un correo con su adjunto, un Word y un JSON;
- el árbol de cifras encuentra lo mismo que buscar número por número.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import random
import re
import sys
import zipfile
from email.message import EmailMessage
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import leer_hojas as lh  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_BUSCADAS = frozenset({"139632", "150000", "183132"})
_NIT = "804006936"


def _libro(hojas: dict[str, list[list]], solo_escritura: bool = False) -> bytes:
    """Un Excel inventado. Con `solo_escritura`, openpyxl escribe los textos dentro de cada
    celda (inlineStr), como lo hacen algunos programas que sacan reportes."""
    wb = openpyxl.Workbook(write_only=solo_escritura)
    if not solo_escritura:
        wb.remove(wb.active)
    for nombre, filas in hojas.items():
        ws = wb.create_sheet(nombre)
        for fila in filas:
            ws.append(fila)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _libro_como_excel(hojas: dict[str, list[list]]) -> bytes:
    """Un Excel armado a mano como lo guarda Excel: los textos van en la lista de textos
    compartidos (xl/sharedStrings.xml) y la celda lleva su posición (`t="s"`); las fechas
    van como número con un estilo. openpyxl no sirve para esto: escribe los textos dentro de
    cada celda. Un texto que empieza con «RICO:» va con formato por partes (<r><t>…</t></r>),
    y uno que empieza con «FONETICO:» trae una lectura fonética que no es parte del texto."""
    compartidos: list[str] = []

    def posicion(texto: str) -> int:
        if texto not in compartidos:
            compartidos.append(texto)
        return compartidos.index(texto)

    def celda(ref: str, valor) -> str:
        if valor is None:
            return ""
        if isinstance(valor, dt.date):
            serie = (valor - dt.date(1899, 12, 30)).days
            return f'<c r="{ref}" s="1"><v>{serie}</v></c>'
        if isinstance(valor, (int, float)):
            return f'<c r="{ref}" s="0"><v>{valor}</v></c>'
        return f'<c r="{ref}" s="0" t="s"><v>{posicion(str(valor))}</v></c>'

    def si(texto: str) -> str:
        texto = texto.replace("&", "&amp;").replace("<", "&lt;")
        if texto.startswith("RICO:"):
            a, b = texto[5:].split(" ", 1)
            return (
                f'<si><r><rPr><b/></rPr><t>{a}</t></r><r><t xml:space="preserve"> {b}</t></r></si>'
            )
        if texto.startswith("FONETICO:"):
            return f'<si><t>{texto[9:]}</t><rPh sb="0" eb="1"><t>139632</t></rPh></si>'
        return f"<si><t>{texto}</t></si>"

    archivos: dict[str, str] = {}
    hojas_xml, relaciones = [], []
    for n, (nombre, filas) in enumerate(hojas.items(), 1):
        renglones = []
        for r, fila in enumerate(filas, 1):
            celdas = "".join(celda(f"{lh.indice_a_letra(c)}{r}", v) for c, v in enumerate(fila))
            renglones.append(f'<row r="{r}" spans="1:{max(len(fila), 1)}">{celdas}</row>')
        archivos[f"xl/worksheets/sheet{n}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<dimension ref="A1:F{len(filas)}"/><sheetData>{"".join(renglones)}</sheetData>'
            "</worksheet>"
        )
        hojas_xml.append(f'<sheet name="{nombre}" sheetId="{n}" r:id="rId{n}"/>')
        relaciones.append(
            f'<Relationship Id="rId{n}" Type="http://schemas.openxmlformats.org/officeDocument/'
            f'2006/relationships/worksheet" Target="worksheets/sheet{n}.xml"/>'
        )
    archivos["xl/workbook.xml"] = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r='
        '"http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(hojas_xml)
        + "</sheets></workbook>"
    )
    archivos["xl/_rels/workbook.xml.rels"] = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(relaciones)
        + "</Relationships>"
    )
    archivos["xl/sharedStrings.xml"] = (
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="1396320"'
        f' uniqueCount="{len(compartidos)}">' + "".join(si(t) for t in compartidos) + "</sst>"
    )
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    return salida.getvalue()


_RADICACION = [
    ["RELACION DE CUENTAS RADICADAS"],
    [],
    ["NIT", "IPS", "No. FACTURA", "FECHA RADICACION", "VALOR", "OBSERVACION"],
    [804006936, "CLINICA DE PRUEBA", "CGU183132", dt.date(2021, 9, 24), 139632, "CON SOPORTES"],
    [804006936, "CLINICA DE PRUEBA", 139632, dt.date(2021, 9, 24), 51500, "FALTA 150000"],
    [804006936, "CLINICA DE PRUEBA", "150000", None, 30000, ""],
]


def _por_celda(r: dict) -> dict[tuple, list]:
    return {(h[1], h[2], h[3]): h for h in r["hallados"]}


_ARMADORES = {
    "como_excel": lambda hojas: _libro_como_excel(hojas),
    "openpyxl": lambda hojas: _libro(hojas),
    "openpyxl_solo_escritura": lambda hojas: _libro(hojas, solo_escritura=True),
}


@pytest.mark.parametrize("armador", sorted(_ARMADORES))
def test_encuentra_cada_factura_con_su_hoja_renglon_y_columna(armador):
    r = lh.leer(
        io.BytesIO(_ARMADORES[armador]({"RADICACION": _RADICACION})), "xlsx", _BUSCADAS, _NIT
    )
    celdas = _por_celda(r)
    assert set(celdas) == {
        ("RADICACION", 4, 2),  # CGU183132, en la columna de facturas
        ("RADICACION", 4, 4),  # 139632 como valor: columna de plata
        ("RADICACION", 5, 2),  # 139632
        ("RADICACION", 5, 5),  # «FALTA 150000», en la observación
        ("RADICACION", 6, 2),  # «150000» escrito como texto
    }
    assert celdas[("RADICACION", 4, 2)][0] == "183132"
    assert celdas[("RADICACION", 4, 2)][4] == "CGU183132"
    assert celdas[("RADICACION", 5, 5)][0] == "150000"
    hoja = r["hojas"][0]
    assert hoja["renglon_de_titulos"] == 3
    assert hoja["titulos"][:3] == ["NIT", "IPS", "No. FACTURA"]
    columnas = {x["titulo"]: x for x in hoja["columnas"].values()}
    assert columnas["No. FACTURA"]["clase"] == lh.DE_FACTURAS
    assert columnas["No. FACTURA"]["distintas"] == 3
    assert columnas["VALOR"]["clase"] == lh.DE_PLATA
    assert columnas["OBSERVACION"]["clase"] == lh.OTRA


@pytest.mark.parametrize("armador", sorted(_ARMADORES))
def test_el_renglon_sale_completo_con_los_titulos_y_la_fecha_como_fecha(armador):
    r = lh.leer(
        io.BytesIO(_ARMADORES[armador]({"RADICACION": _RADICACION})), "xlsx", _BUSCADAS, _NIT
    )
    renglon = _por_celda(r)[("RADICACION", 5, 2)][5]
    assert renglon == (
        "NIT: 804006936 | IPS: CLINICA DE PRUEBA | No. FACTURA: 139632 |"
        " FECHA RADICACION: 2021-09-24 | VALOR: 51500 | OBSERVACION: FALTA 150000"
    )


def test_los_textos_compartidos_con_formato_y_mas_alla_de_los_guardados(monkeypatch):
    """Un texto con formato por partes se lee entero; la lectura fonética no cuenta; y el
    texto de un renglón se completa aunque su posición pase de los textos guardados."""
    monkeypatch.setattr(lh, "TEXTOS_GUARDADOS", 3)
    filas = [
        ["FACTURA", "ESTADO", "NOTA"],
        ["RICO:CGU 183132", "RECIBIDA", "FONETICO:SIN NADA"],
        ["OTRO", "PENDIENTE", "VA LA 150000"],
    ]
    r = lh.leer(io.BytesIO(_libro_como_excel({"H": filas})), "xlsx", _BUSCADAS, _NIT)
    celdas = _por_celda(r)
    assert set(celdas) == {("H", 2, 0), ("H", 3, 2)}, "la lectura fonética no es una factura"
    assert celdas[("H", 2, 0)][0] == "183132"
    assert celdas[("H", 2, 0)][5] == "FACTURA: CGU 183132 | ESTADO: RECIBIDA | NOTA: SIN NADA"
    assert celdas[("H", 3, 2)][5] == "FACTURA: OTRO | ESTADO: PENDIENTE | NOTA: VA LA 150000"


def test_el_nit_de_la_clinica_no_es_una_factura():
    r = lh.leer(io.BytesIO(_libro({"H": [["NIT"], [804006936]]})), "xlsx", {_NIT, "139632"}, _NIT)
    assert r["hallados"] == []


def test_un_numero_dentro_de_otro_mas_largo_no_cuenta_y_con_ceros_si():
    libro = _libro(
        {"H": [["DOCUMENTO", "TEXTO"], [10139632, "CC 1013963200"], [139632, "0139632"]]}
    )
    r = lh.leer(io.BytesIO(libro), "xlsx", _BUSCADAS, _NIT)
    assert sorted((h[2], h[3]) for h in r["hallados"]) == [(3, 0), (3, 1)]
    texto = lh.leer(io.BytesIO(b"10139632;0139632;139632\n"), "csv", _BUSCADAS, _NIT)
    assert [(h[3], h[4]) for h in texto["hallados"]] == [(1, "0139632"), (2, "139632")]


def test_una_columna_sin_titulo_es_de_facturas_si_casi_todo_son_facturas():
    filas = [[n, "X"] for n in (139632, 150000, 183132, 139632, 150000)]
    r = lh.leer(io.BytesIO(_libro({"H": filas})), "xlsx", _BUSCADAS, _NIT)
    columna = r["hojas"][0]["columnas"]["0"]
    assert columna["titulo"] == ""
    assert columna["clase"] == lh.DE_FACTURAS
    assert columna["distintas"] == 3


def test_la_formula_que_da_un_texto_tambien_se_mira():
    """Excel guarda el resultado de una fórmula de texto como `t="str"`. openpyxl no calcula
    fórmulas, así que la celda se escribe a mano, como la dejaría Excel."""
    origen = zipfile.ZipFile(io.BytesIO(_libro({"H": [["FACTURA", "NOTA"], [1, "x"]]})))
    nuevo = io.BytesIO()
    with zipfile.ZipFile(nuevo, "w") as z:
        for item in origen.infolist():
            contenido = origen.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                contenido = re.sub(
                    rb'<c r="B2"[^>]*>.*?</c>',
                    b'<c r="B2" t="str"><f>"FACT "&amp;"139632"</f><v>FACT 139632</v></c>',
                    contenido,
                    flags=re.S,
                )
            z.writestr(item, contenido)
    r = lh.leer(io.BytesIO(nuevo.getvalue()), "xlsx", _BUSCADAS, _NIT)
    assert [(h[0], h[2], h[3], h[4]) for h in r["hallados"]] == [("139632", 2, 1, "FACT 139632")]


def test_varias_hojas_y_la_que_no_tiene_titulos():
    libro = _libro({"UNO": _RADICACION, "DOS": [["sin títulos", 150000]]})
    r = lh.leer(io.BytesIO(libro), "xlsx", _BUSCADAS, _NIT)
    assert [h["hoja"] for h in r["hojas"]] == ["UNO", "DOS"]
    dos = r["hojas"][1]
    assert dos["renglon_de_titulos"] is None and dos["titulos"] == []
    assert [(h[0], h[1], h[2], h[3]) for h in r["hallados"] if h[1] == "DOS"] == [
        ("150000", "DOS", 1, 1)
    ]


def test_un_csv_con_titulos_va_por_columnas():
    datos = (
        "FACTURA;FECHA RADICACION;VALOR;ESTADO\r\n"
        "139632;2021-09-24;51500;CON SOPORTES\r\n"
        "150000;2021-09-24;139632;SIN SOPORTES\r\n"
    ).encode("cp1252")
    r = lh.leer(io.BytesIO(datos), "csv", _BUSCADAS, _NIT)
    hoja = r["hojas"][0]
    assert hoja["titulos"] == ["FACTURA", "FECHA RADICACION", "VALOR", "ESTADO"]
    assert hoja["renglones"] == 3
    columnas = {x["titulo"]: x for x in hoja["columnas"].values()}
    assert columnas["FACTURA"]["clase"] == lh.DE_FACTURAS
    assert columnas["VALOR"]["clase"] == lh.DE_PLATA
    primero = next(h for h in r["hallados"] if h[0] == "139632" and h[3] == 0)
    assert primero[2] == 2
    assert primero[5] == (
        "FACTURA: 139632 | FECHA RADICACION: 2021-09-24 | VALOR: 51500 | ESTADO: CON SOPORTES"
    )


def test_un_txt_sin_separador_va_por_renglones():
    datos = b"ACTA DE ENTREGA\nSe entregan las facturas 139632 y CGU-183132.\nFin\n"
    r = lh.leer(io.BytesIO(datos), "txt", _BUSCADAS, _NIT)
    assert [(h[0], h[2], h[3]) for h in r["hallados"]] == [("139632", 2, 0), ("183132", 2, 0)]
    assert r["hallados"][0][5] == "Se entregan las facturas 139632 y CGU-183132."


def test_un_texto_grande_por_bloques_cuenta_bien_los_renglones(monkeypatch):
    monkeypatch.setattr(lh, "BLOQUE", 64)  # bloques diminutos: los cortes caen en cualquier parte
    lineas = [f"{i},CC,{10000000 + i},PEREZ" for i in range(1, 300)]
    lineas[149] = "150,CC,150000,PEREZ"
    r = lh.leer(io.BytesIO(("\n".join(lineas) + "\n").encode()), "txt", _BUSCADAS, _NIT)
    assert [(h[0], h[2], h[3]) for h in r["hallados"]] == [("150000", 150, 2)]
    assert r["hojas"][0]["renglones"] == 299


def test_un_correo_con_su_asunto_y_sus_adjuntos():
    m = EmailMessage()
    m["Subject"] = "Radicación de la acreencia, factura 139632"
    m["From"] = "radicacion@eps.example"
    m["To"] = "cartera@clinica.example"
    m["Date"] = "Fri, 24 Sep 2021 10:00:00 -0500"
    m.set_content("Se recibe la factura 150000 con sus soportes.")
    m.add_attachment(
        b"%PDF-1.4 de prueba", maintype="application", subtype="pdf", filename="acuse_183132.pdf"
    )
    r = lh.leer(io.BytesIO(bytes(m)), "eml", _BUSCADAS, _NIT)
    assert r["correo"]["asunto"] == "Radicación de la acreencia, factura 139632"
    assert r["correo"]["adjuntos"] == ["acuse_183132.pdf (18 bytes)"]
    assert sorted(h[0] for h in r["hallados"]) == ["139632", "150000", "183132"]


def test_un_word_y_un_json():
    word = io.BytesIO()
    with zipfile.ZipFile(word, "w") as z:
        z.writestr(
            "word/document.xml",
            "<w:document><w:body><w:p><w:r><w:t>ACTA</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>Facturas 139632 y 150000</w:t></w:r></w:p></w:body></w:document>",
        )
    r = lh.leer(io.BytesIO(word.getvalue()), "docx", _BUSCADAS, _NIT)
    assert [(h[0], h[2]) for h in r["hallados"]] == [("139632", 2), ("150000", 2)]
    rips = json.dumps({"numFactura": "CGU183132", "usuarios": [{"numDocumento": "1013963200"}]})
    r = lh.leer(io.BytesIO(rips.encode()), "json", _BUSCADAS, _NIT)
    assert [h[0] for h in r["hallados"]] == ["183132"]


def test_el_tope_de_hallazgos_cuenta_los_de_mas(monkeypatch):
    monkeypatch.setattr(lh, "TOPE_DE_HALLAZGOS", 2)
    r = lh.leer(io.BytesIO(b"139632\n150000\n183132\n139632\n"), "txt", _BUSCADAS, _NIT)
    assert len(r["hallados"]) == 2
    assert r["de_mas"] == 2


def test_el_arbol_de_cifras_encuentra_lo_mismo_que_buscar_uno_por_uno():
    azar = random.Random(16122026)
    buscadas = {str(azar.randint(10_000, 9_999_999)) for _ in range(800)} | {"13963", "139632"}
    texto = " ".join(
        str(azar.choice([azar.randint(1, 99_999_999), int(azar.choice(sorted(buscadas)))]))
        for _ in range(5_000)
    )
    b = lh.Buscador(buscadas)
    hallados = [n for _p, n in b.en(texto.encode())]
    esperados = [n for n in texto.split() if n in buscadas]
    assert hallados == esperados


def test_un_archivo_que_no_es_excel_falla_con_un_error_que_se_entiende():
    with pytest.raises(zipfile.BadZipFile):
        lh.leer(io.BytesIO(b"PK\x03\x04 cortado a la mitad"), "xlsx", _BUSCADAS, _NIT)
    with pytest.raises(ValueError, match="no se sabe leer"):
        lh.leer(io.BytesIO(b"x"), "xls", _BUSCADAS, _NIT)


def test_de_una_columna_que_no_es_de_facturas_queda_solo_una_muestra():
    """En una base de afiliados, una cédula vieja de 6 cifras puede ser igual al número de una
    factura. De esa columna quedan 50 de muestra y los demás se cuentan; los de la columna de
    facturas quedan todos, con su renglón."""
    buscadas = frozenset(str(n) for n in range(130_000, 130_400))
    filas = [["DOCUMENTO", "NOMBRE", "FACTURA"]]
    filas += [[130_000 + i, "AFILIADO DE PRUEBA", ""] for i in range(200)]
    filas += [[99_999_999, "OTRO", 130_000 + i] for i in range(300)]
    filas += [[88_000_000 + i, "OTRO", ""] for i in range(500)]  # 200 de 1.000: el 20 %
    r = lh.leer(io.BytesIO(_libro_como_excel({"BASE": filas})), "xlsx", buscadas, _NIT)
    por_columna: dict[int, int] = {}
    for h in r["hallados"]:
        por_columna[h[3]] = por_columna.get(h[3], 0) + 1
    assert por_columna == {0: lh.MUESTRA_DE_OTRAS, 2: 300}
    assert r["de_mas"] == 200 - lh.MUESTRA_DE_OTRAS
    columnas = r["hojas"][0]["columnas"]
    assert columnas["0"]["clase"] == lh.OTRA and columnas["0"]["con_factura"] == 200
    assert columnas["2"]["clase"] == lh.DE_FACTURAS and columnas["2"]["distintas"] == 300
    assert all(h[5] for h in r["hallados"]), "cada hallazgo que queda trae su renglón"
    texto = "\n".join(f"{130_000 + i};X" for i in range(120)).encode()
    t = lh.leer(io.BytesIO(texto), "csv", buscadas, _NIT)
    assert len(t["hallados"]) == 120, "toda la columna son facturas: es de facturas, quedan todas"
