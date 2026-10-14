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


# ── Lo que encontró la revisión en contra (14-10-2026) ─────────────────────


def _xml_de(contenido: bytes, hoja: str) -> str:
    return _partes(contenido)[_ruta_de_la_hoja(contenido, hoja)].decode("utf-8")


def test_un_rango_de_columnas_que_cubre_las_nuevas_se_parte(monkeypatch):
    """Excel escribe min="3" max="16384" cuando se cambia toda la hoja: la
    columna RESPUESTA IA no puede heredar ese ancho ni quedar oculta."""
    _sin_openpyxl(monkeypatch)

    def _rango(xml: str) -> str:
        xml = re.sub(r"<cols>.*?</cols>", "", xml, flags=re.S)
        return xml.replace(
            "<sheetData>",
            '<cols><col min="1" max="2" width="20" customWidth="1"/>'
            '<col min="3" max="16384" width="11.42578125" style="0" hidden="1"/></cols><sheetData>',
        )

    original = _rehacer(_libro(filas_dgh=5), "INICIAL", _rango)
    salida = generar_excel_con_respuestas(original, _respuestas())
    cols = re.findall(r"<col [^>]*/>", _xml_de(salida, "INICIAL"))
    rangos = [
        (int(re.search(r'min="(\d+)"', c).group(1)), int(re.search(r'max="(\d+)"', c).group(1)), c)
        for c in cols
    ]
    assert [r[:2] for r in rangos] == [
        (1, 2),
        (3, 7),
        (8, 8),
        (9, 9),
        (10, 10),
        (11, 11),
        (12, 16384),
    ]
    nuevas = {a: c for a, _b, c in rangos if a in (8, 9, 10, 11)}
    assert 'width="80"' in nuevas[8] and "hidden" not in nuevas[8]
    assert 'hidden="1"' in dict((a, c) for a, _b, c in rangos)[12]
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    assert ws.column_dimensions["H"].width == 80


def test_dos_cols_en_la_misma_hoja_cae_al_camino_de_antes():
    def _dos(xml: str) -> str:
        xml = re.sub(r"<cols>.*?</cols>", "", xml, flags=re.S)
        return xml.replace(
            "<sheetData>",
            '<cols><col min="1" max="2" width="20" customWidth="1"/></cols>'
            '<cols><col min="8" max="9" width="5" customWidth="1"/></cols><sheetData>',
        )

    original = _rehacer(_libro(filas_dgh=5), "INICIAL", _dos)
    with pytest.raises(rer._NoSeAnotaEnSitio):
        rer._anotar_en_sitio(original, _respuestas(), None)


def test_un_hipervinculo_en_celda_vacia_corre_las_columnas_nuevas(monkeypatch):
    _sin_openpyxl(monkeypatch)

    def _con_link(xml: str) -> str:
        return xml.replace(
            "</sheetData>",
            '</sheetData><hyperlinks><hyperlink ref="H3" display="portal"/></hyperlinks>',
        )

    original = _rehacer(_libro(filas_dgh=5), "INICIAL", _con_link)
    salida = generar_excel_con_respuestas(original, _respuestas())
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    assert ws.cell(2, 9).value == "RESPUESTA IA"  # una más a la derecha que sin el vínculo


def test_una_nota_en_celda_vacia_corre_las_columnas_nuevas(monkeypatch):
    from openpyxl.comments import Comment

    _sin_openpyxl(monkeypatch)
    wb = load_workbook(BytesIO(_libro(filas_dgh=5)))
    wb["INICIAL"]["I3"].comment = Comment("revisar con cartera", "recepción")
    out = BytesIO()
    wb.save(out)
    salida = generar_excel_con_respuestas(out.getvalue(), _respuestas())
    ws = load_workbook(BytesIO(salida))["INICIAL"]
    assert ws.cell(2, 10).value == "RESPUESTA IA"
    assert ws["I3"].comment is not None and ws["I3"].value is None


def test_un_renglon_con_extlst_lleva_las_celdas_antes(monkeypatch):
    _sin_openpyxl(monkeypatch)

    def _ext(xml: str) -> str:
        return re.sub(
            r'(<row r="3"[^>]*>)(.*?)</row>',
            r'\1\2<extLst><ext uri="{X}"/></extLst></row>',
            xml,
            count=1,
            flags=re.S,
        )

    original = _rehacer(_libro(filas_dgh=5), "INICIAL", _ext)
    salida = generar_excel_con_respuestas(original, _respuestas())
    fila = re.search(r'<row r="3"[^>]*>(.*?)</row>', _xml_de(salida, "INICIAL"), re.S).group(1)
    assert fila.index("<extLst>") > fila.rindex("<c ")


def test_un_texto_con_forma_de_clave_de_caracter_sale_tal_cual():
    resp = _respuestas()
    resp[("HUS0000000001", "100001")]["dictamen"] = "SE ANEXA _x000D_ COMO TEXTO"
    salida = rer._anotar_en_sitio(_libro(filas_dgh=5), resp, None)
    assert "SE ANEXA _x005F_x000D_ COMO TEXTO" in _xml_de(salida, "INICIAL")


def test_el_recorte_cuenta_como_excel_los_emojis():
    texto = "🙂" * 20000  # 40.000 unidades UTF-16 para Excel
    recortado = rer._truncar_para_celda(texto)
    assert len(recortado.encode("utf-16-le")) // 2 <= 32000
    assert recortado.endswith("[... TRUNCADO — VER DICTAMEN COMPLETO EN LA APP]")
    corto = "Á" * 31999
    assert rer._truncar_para_celda(corto) == corto


def test_el_camino_de_antes_no_se_cae_con_una_hoja_de_grafico():
    from openpyxl.chart import BarChart, Reference

    wb = load_workbook(BytesIO(_libro(filas_dgh=5)))
    cs = wb.create_chartsheet("GRAFICO")
    grafico = BarChart()
    grafico.add_data(Reference(wb["i"], min_col=5, min_row=1, max_row=5), titles_from_data=True)
    cs.add_chart(grafico)
    out = BytesIO()
    wb.save(out)
    for anotar in (rer._anotar_en_sitio, rer._anotar_con_openpyxl):
        salida = anotar(out.getvalue(), _respuestas(), None)
        assert _celdas(salida, "INICIAL")[2][-3:] == ["RESPONDIDA", 11, "ana@hus.gov.co"]


def test_no_se_pasa_de_la_ultima_columna_de_excel():
    def _al_final(xml: str) -> str:
        return re.sub(
            r'(<row r="3"[^>]*>)(.*?)</row>',
            r'\1\2<c r="XFA3" s="0"/></row>',
            xml,
            count=1,
            flags=re.S,
        )

    original = _rehacer(_libro(filas_dgh=5), "INICIAL", _al_final)
    with pytest.raises(rer._NoSeAnotaEnSitio):
        rer._anotar_en_sitio(original, _respuestas(), None)
