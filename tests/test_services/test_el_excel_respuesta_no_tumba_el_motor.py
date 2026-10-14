"""El Excel-respuesta de recepción ya no reescribe el export del DGH.

14-10-2026, importaciones #11 a #13 de Yesid: «cada vez que le di
descargar el archivo se cayó la página». El Excel del 13 de octubre trae,
además de INICIAL, RATIFICADA y DEVOLUCIONES, la hoja «i» del DGH con
38.417 renglones. Para anotar las tres hojas chicas, openpyxl abría y
volvía a escribir el libro entero: 52 segundos y unos 900 MB por cada clic,
con el motor sin atender a nadie más.

Ahora se anotan solo las hojas de recepción y lo demás se copia tal como
llegó. Estas pruebas comprueban que:
  - el export del DGH sale idéntico, byte por byte (no se abrió);
  - las celdas nuevas dicen lo mismo y con el mismo formato que antes;
  - un archivo como los que guarda Excel (con sus espacios de nombres,
    «spans» y «x14ac») se conserva y sigue abriendo;
  - lo raro (macros, prefijos) se resuelve o cae al camino de antes;
  - el correo arma el Excel en un hilo aparte.
"""

import asyncio
import re
import zipfile
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from app.services import recepcion_excel_response as rer
from app.services.recepcion_excel_response import generar_excel_con_respuestas

_HEADERS = [
    "GESTOR",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "FECHA RECEPCION",
    "VENCE",
]
_HEADERS_DGH = [
    "EstadoCxCObjecion",
    "FacturaCartera.Factura",
    "Consecutivo",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]


def _libro(filas_dgh: int = 600) -> bytes:
    """INICIAL con título en la fila 1, RATIFICADA y un export del DGH."""
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"])
    ws.merge_cells("A1:G1")
    ws.append(_HEADERS)
    ws.append(["ANA RUIZ", "EPS UNO", "HUS0000000001", "100001", 1000, "01/10/2026", "20/10/2026"])
    ws.append(
        ["LUIS GOMEZ", "EPS UNO", "HUS0000000002", "100002", 2000, "01/10/2026", "20/10/2026"]
    )
    ws.append([None] * 7)  # renglón vacío en medio
    ws.append(["ANA RUIZ", "EPS DOS", "HUS0000000003", "100003", 3000, "02/10/2026", "21/10/2026"])
    ws.append(["ANA RUIZ", "EPS DOS", None, None, None, None, None])  # sin factura: no se anota
    ws.append(
        ["LUIS GOMEZ", "EPS DOS", "HUS0000000004", "100099", 4000, "02/10/2026", "21/10/2026"]
    )
    ws.column_dimensions["C"].width = 18

    ws = wb.create_sheet("RATIFICADA")
    ws.append(["ENTREGA GLOSA RATIFICADA"])
    ws.append(["RESPONSABLE", "EMPRESA", "NUMERO DE FACTURA", "CONSECUTIVO DGH", "VALOR GLOSA"])
    ws.append(["LUIS GOMEZ", "EPS UNO", "HUS0000000005", "100005", 5000])

    ws = wb.create_sheet("i")
    ws.append(_HEADERS_DGH)
    for n in range(filas_dgh):
        ws.append(["Glosa_Inicial", f"HUS{n:010d}", 190000 + n, "AU0101", 1000 + n, "texto " * 5])
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _respuestas() -> dict:
    return {
        ("HUS0000000001", "100001"): {
            "glosa_id": 11,
            "estado": "RESPONDIDA",
            "dictamen": "<p>Primera respuesta &amp; algo más</p>",
            "gestor_asignado": "ana@hus.gov.co",
        },
        ("HUS0000000002", "100002"): {
            "glosa_id": 12,
            "estado": "REQUIERE_SOPORTES",
            "dictamen": 'Segunda <b>respuesta</b> con <menor> y comillas "dobles"',
            "gestor_asignado": "luis@hus.gov.co",
        },
        ("HUS0000000003", "100003"): {
            "glosa_id": 13,
            "estado": "EXTEMPORANEA",
            "dictamen": "GLOSA EXTEMPORÁNEA (25 DÍAS HÁBILES)",
            "gestor_asignado": "",
        },
        # La 0004 llega con otro consecutivo: entra por el match degradado.
        ("HUS0000000004", "100004"): {
            "glosa_id": 14,
            "estado": "RESPONDIDA",
            "dictamen": "Cuarta respuesta",
            "gestor_asignado": "luis@hus.gov.co",
        },
        ("HUS0000000005", "100005"): {
            "glosa_id": 15,
            "estado": "RATIFICADA",
            "dictamen": "Respuesta a la ratificada",
            "gestor_asignado": "luis@hus.gov.co",
        },
    }


def _partes(contenido: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        return {n: z.read(n) for n in z.namelist()}


def _ruta_de_la_hoja(contenido: bytes, nombre: str) -> str:
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        partes, _estilos = rer._partes_del_libro(z)
    return partes[nombre]


def _sin_openpyxl(monkeypatch):
    def _no(*a, **k):
        raise AssertionError("se usó el camino lento de openpyxl")

    monkeypatch.setattr(rer, "_anotar_con_openpyxl", _no)


def _valor(v):
    return None if v == "" else v


def _celdas(contenido: bytes, hoja: str) -> list[list]:
    ws = load_workbook(BytesIO(contenido))[hoja]
    return [[_valor(c.value) for c in fila] for fila in ws.iter_rows()]


# ── El export del DGH no se toca ───────────────────────────────────────────


def test_el_export_del_dgh_sale_identico_byte_por_byte(monkeypatch):
    _sin_openpyxl(monkeypatch)
    original = _libro()
    salida = generar_excel_con_respuestas(original, _respuestas())

    antes, despues = _partes(original), _partes(salida)
    ruta_dgh = _ruta_de_la_hoja(original, "i")
    assert despues[ruta_dgh] == antes[ruta_dgh]
    assert (
        despues[_ruta_de_la_hoja(original, "INICIAL")]
        != antes[_ruta_de_la_hoja(original, "INICIAL")]
    )
    assert set(despues) == set(antes)


def test_el_export_del_dgh_no_se_lee_entero(monkeypatch):
    """De la hoja «i» solo se miran los primeros 20 renglones (para ver que
    no es una hoja de recepción): con 600 renglones, nunca pasa del 21."""
    _sin_openpyxl(monkeypatch)
    vistos = []
    real = rer.load_workbook

    def _espia(*a, **k):
        wb = real(*a, **k)
        if k.get("read_only"):
            ws = wb["i"]
            original = ws.iter_rows

            def _iter(*aa, **kk):
                for fila in original(*aa, **kk):
                    vistos.append(next((c.row for c in fila if getattr(c, "row", None)), 0))
                    yield fila

            ws.iter_rows = _iter
        return wb

    monkeypatch.setattr(rer, "load_workbook", _espia)
    generar_excel_con_respuestas(_libro(), _respuestas())
    assert vistos and max(vistos) <= 21


# ── Lo mismo que el camino de antes ────────────────────────────────────────


@pytest.mark.parametrize("gestor", [None, "LUIS GOMEZ"])
def test_dice_lo_mismo_que_el_camino_de_openpyxl(gestor):
    original = _libro(filas_dgh=50)
    rapido = rer._anotar_en_sitio(original, _respuestas(), gestor)
    lento = rer._anotar_con_openpyxl(original, _respuestas(), gestor)
    for hoja in ("INICIAL", "RATIFICADA"):
        assert _celdas(rapido, hoja) == _celdas(lento, hoja), hoja
        a, b = load_workbook(BytesIO(rapido))[hoja], load_workbook(BytesIO(lento))[hoja]
        assert a.max_column == b.max_column
        for fa, fb in zip(a.iter_rows(), b.iter_rows()):
            for ca, cb in zip(fa, fb):
                assert (ca.fill.fill_type, (ca.fill.fgColor.rgb or "")[-6:]) == (
                    cb.fill.fill_type,
                    (cb.fill.fgColor.rgb or "")[-6:],
                ), ca.coordinate
                assert bool(ca.font.b) == bool(cb.font.b), ca.coordinate
                assert ca.alignment.wrap_text == cb.alignment.wrap_text, ca.coordinate
                assert ca.border.left.style == cb.border.left.style, ca.coordinate
        for letra in ("H", "I", "J", "K"):
            if hoja == "INICIAL":
                assert a.column_dimensions[letra].width == b.column_dimensions[letra].width
        assert a.column_dimensions["C"].width == 18 if hoja == "INICIAL" else True


def test_las_cuatro_columnas_nuevas_de_inicial():
    salida = generar_excel_con_respuestas(_libro(), _respuestas())
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    assert [c.value for c in ws[2]][-4:] == [
        "RESPUESTA IA",
        "ESTADO IA",
        "ID GLOSA",
        "GESTOR ASIGNADO",
    ]
    f3 = [c.value for c in ws[3]]
    assert f3[-4] == "Primera respuesta & algo más"
    assert f3[-3:] == ["RESPONDIDA", 11, "ana@hus.gov.co"]
    f4 = [c.value for c in ws[4]]
    assert f4[-4] == 'Segunda respuesta con y comillas "dobles"'  # el HTML se va, como antes
    assert f4[-3] == "REQUIERE_SOPORTES"
    # renglón vacío y renglón sin factura: sin anotar
    assert all(c.value is None for c in ws[5])
    assert [c.value for c in ws[7]][-4:] == [None, None, None, None]
    # match degradado por factura
    assert [c.value for c in ws[8]][-3:] == ["RESPONDIDA", 14, "luis@hus.gov.co"]
    # colores por estado
    assert ws.cell(3, 9).fill.fgColor.rgb.endswith("DCFCE7")
    assert ws.cell(4, 9).fill.fgColor.rgb.endswith("FEE2E2")
    assert ws.cell(2, 8).fill.fgColor.rgb.endswith("1E40AF")
    assert ws.cell(3, 8).alignment.wrap_text
    # el título combinado sigue combinado
    assert "A1:G1" in {str(r) for r in ws.merged_cells.ranges}


def test_el_resaltado_del_gestor_conserva_el_resto_del_formato():
    wb = load_workbook(BytesIO(_libro()))
    ws = wb["INICIAL"]
    for fila in (4, 8):
        ws.cell(fila, 1).number_format = "@"
        ws.cell(fila, 1).font = ws.cell(fila, 1).font.copy(italic=True)
    out = BytesIO()
    wb.save(out)
    salida = rer._anotar_en_sitio(out.getvalue(), _respuestas(), "LUIS GOMEZ")
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    for fila in (4, 8):
        celda = ws.cell(fila, 1)
        assert celda.fill.fgColor.rgb.endswith("FEF3C7")
        assert celda.font.b and celda.font.color.rgb.endswith("92400E")
        assert celda.number_format == "@"
    assert ws.cell(3, 1).fill.fill_type is None  # ANA RUIZ no se resalta


def test_sin_gestor_que_resaltar_no_se_pinta_nada():
    salida = rer._anotar_en_sitio(_libro(), _respuestas(), None)
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    assert all(ws.cell(f, 1).fill.fill_type is None for f in range(3, 9))


# ── Como lo guarda Excel ───────────────────────────────────────────────────

_RAIZ_EXCEL = (
    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'mc:Ignorable="x14ac xr xr2 xr3" '
    'xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac" '
    'xmlns:xr="http://schemas.microsoft.com/office/spreadsheetml/2014/revision" '
    'xmlns:xr2="http://schemas.microsoft.com/office/spreadsheetml/2015/revision2" '
    'xmlns:xr3="http://schemas.microsoft.com/office/spreadsheetml/2016/revision3" '
    'xr:uid="{00000000-0001-0000-0000-000000000000}">'
)


def _rehacer(contenido: bytes, hoja: str, transformar) -> bytes:
    ruta = _ruta_de_la_hoja(contenido, hoja)
    out = BytesIO()
    with zipfile.ZipFile(BytesIO(contenido)) as zin, zipfile.ZipFile(out, "w") as zout:
        for info in zin.infolist():
            datos = zin.read(info.filename)
            if info.filename == ruta:
                datos = transformar(datos.decode("utf-8")).encode("utf-8")
            zout.writestr(info, datos)
    return out.getvalue()


def _como_excel(xml: str) -> str:
    xml = re.sub(r"<worksheet\b[^>]*>", _RAIZ_EXCEL, xml, count=1)
    return re.sub(
        r'<row r="(\d+)"', r'<row r="\1" spans="1:7" x14ac:dyDescent="0.25"', xml
    ).replace("<sheetData/>", "<sheetData></sheetData>")


def test_un_archivo_guardado_por_excel_conserva_sus_espacios_de_nombres(monkeypatch):
    _sin_openpyxl(monkeypatch)
    original = _rehacer(_libro(), "INICIAL", _como_excel)
    salida = generar_excel_con_respuestas(original, _respuestas())
    xml = _partes(salida)[_ruta_de_la_hoja(original, "INICIAL")].decode("utf-8")
    assert xml.count(_RAIZ_EXCEL) == 1
    assert 'x14ac:dyDescent="0.25"' in xml
    # A los renglones anotados se les quita «spans» (quedaría corta);
    # a los demás no se les toca.
    for num in (2, 3, 4, 6, 8):
        fila = re.search(rf'<row r="{num}"[^>]*>', xml).group(0)
        assert "spans=" not in fila, fila
    assert 'spans="1:7"' in re.search(r'<row r="5"[^>]*>', xml).group(0)
    assert _celdas(salida, "INICIAL")[2][-3:] == ["RESPONDIDA", 11, "ana@hus.gov.co"]


def test_el_prefijo_x_tambien_se_anota(monkeypatch):
    _sin_openpyxl(monkeypatch)

    def _con_prefijo(xml: str) -> str:
        xml = re.sub(
            r'<worksheet xmlns="([^"]+)"',
            r'<x:worksheet xmlns:x="\1"',
            xml,
            count=1,
        )
        xml = re.sub(r"<(/?)(?!x:)([a-zA-Z]+)([\s/>])", r"<\1x:\2\3", xml)
        return xml.replace("<x:worksheet xmlns:x", "<x:worksheet xmlns:x", 1)

    original = _rehacer(_libro(), "INICIAL", _con_prefijo)
    assert "<x:row" in _partes(original)[_ruta_de_la_hoja(original, "INICIAL")].decode()
    salida = generar_excel_con_respuestas(original, _respuestas())
    assert _celdas(salida, "INICIAL")[2][-3:] == ["RESPONDIDA", 11, "ana@hus.gov.co"]


def test_los_conteos_de_styles_cuadran_con_lo_que_hay():
    salida = generar_excel_con_respuestas(_libro(), _respuestas(), "LUIS GOMEZ")
    estilos = next(v for k, v in _partes(salida).items() if k.endswith("styles.xml")).decode()
    for contenedor, hijo in (
        ("fonts", "font"),
        ("fills", "fill"),
        ("borders", "border"),
        ("cellXfs", "xf"),
    ):
        m = re.search(rf'<{contenedor} count="(\d+)">(.*?)</{contenedor}>', estilos, re.S)
        assert m, contenedor
        assert int(m.group(1)) == len(re.findall(rf"<{hijo}\b", m.group(2))), contenedor


# ── Lo raro ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("anotar", ["_anotar_en_sitio", "_anotar_con_openpyxl"])
def test_un_caracter_de_control_en_el_dictamen_no_tumba_la_descarga(anotar):
    resp = _respuestas()
    resp[("HUS0000000001", "100001")]["dictamen"] = "Texto con campana\x07 y\x0b tab vertical"
    salida = getattr(rer, anotar)(_libro(filas_dgh=5), resp, None)
    texto = load_workbook(BytesIO(salida))["INICIAL"].cell(3, 8).value
    assert texto == "Texto con campana y tab vertical"


def test_un_libro_con_macros_usa_el_camino_de_openpyxl(monkeypatch):
    original = _libro(filas_dgh=5)
    out = BytesIO()
    with zipfile.ZipFile(BytesIO(original)) as zin, zipfile.ZipFile(out, "w") as zout:
        for info in zin.infolist():
            datos = zin.read(info.filename)
            if info.filename == "[Content_Types].xml":
                datos = datos.replace(
                    b"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
                    b"application/vnd.ms-excel.sheet.macroEnabled.main+xml",
                )
            zout.writestr(info, datos)
    llamado = []
    real = rer._anotar_con_openpyxl

    def _espia(*a, **k):
        llamado.append(True)
        return real(*a, **k)

    monkeypatch.setattr(rer, "_anotar_con_openpyxl", _espia)
    generar_excel_con_respuestas(out.getvalue(), _respuestas())
    assert llamado


def test_un_archivo_que_no_es_xlsx_sigue_fallando_como_antes():
    with pytest.raises(Exception):
        generar_excel_con_respuestas(b"esto no es un excel", _respuestas())


def test_sin_respuestas_las_filas_quedan_no_procesadas(monkeypatch):
    _sin_openpyxl(monkeypatch)
    salida = generar_excel_con_respuestas(_libro(filas_dgh=5), {})
    filas = _celdas(salida, "INICIAL")
    assert filas[2][-4:] == ["—", "NO_PROCESADA", None, None]


# ── El correo arma el Excel en un hilo aparte ─────────────────────────────


def test_el_correo_arma_el_excel_fuera_del_motor(monkeypatch):
    from app.services import email_service

    en_hilo = []
    real = asyncio.to_thread

    async def _espia(func, *a, **k):
        en_hilo.append(getattr(func, "__name__", ""))
        return await real(func, *a, **k)

    monkeypatch.setattr(email_service.asyncio, "to_thread", _espia)

    class _Cfg:
        smtp_user = "u"
        smtp_password = "p"
        alertas_email = "coordinacion@hus.gov.co"

    monkeypatch.setattr(email_service, "get_settings", lambda: _Cfg())

    async def _enviar(*a, **k):
        return True

    monkeypatch.setattr(email_service, "enviar_email", _enviar)
    monkeypatch.setattr(email_service, "_mapear_gestor_a_emails", lambda db: {})
    monkeypatch.setattr(
        "app.services.recepcion_excel_response.construir_respuestas_por_clave",
        lambda db, ids: _respuestas(),
    )
    asyncio.run(
        email_service.enviar_excel_recepcion_con_respuestas(
            resumen={"total": 1, "por_gestor": {}},
            excel_original=_libro(filas_dgh=5),
            glosa_ids=[11],
            db=None,
        )
    )
    assert "generar_excel_con_respuestas" in en_hilo
