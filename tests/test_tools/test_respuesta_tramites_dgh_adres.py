"""Ningún renglón del trámite de DGH puede quedar en blanco, y la plata no se repite.

El auditor devolvió el archivo diciendo «no me sirven datos vacíos, todo debe ir
diligenciado sin saltarse nada». Un renglón sin FECHA DE CARGUE, sin CÓDIGO
RESPUESTA, sin VALOR ACEPTADO o sin OBSERVACIÓN no se puede subir a DGH: el
cargue lo rechaza y la glosa se queda sin responder.

Lo que se cuida aquí:

  · los cuatro campos salen llenos en TODOS los renglones, incluidos los que la
    ADRES glosó por el formulario FURIPS (causales 2102/2103), que no tienen
    respuesta servicio por servicio;
  · una aceptación de la ADRES se aplica UNA sola vez aunque la cuenta la tenga
    partida en varios renglones — repetirla regalaría plata que nadie aceptó;
  · nadie acepta más de lo que objetó, y el código concuerda con el valor;
  · las columnas A..AH del export quedan intactas y el libro conserva
    `mc:Ignorable`, que es lo que evita el letrero «[Reparado]» de Excel.
"""

from __future__ import annotations

import datetime as dt
import re
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import fromstring
from xml.sax.saxutils import escape

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import respuesta_tramites_dgh_adres as bot  # noqa: E402

FECHA = dt.date(2026, 9, 14)
SERIAL = 46279

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.'
    'openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
)
_RAIZ_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
)
_LIBRO_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
)
# La cabecera real del export de DGH: trae mc:Ignorable, que es justo lo que se
# pierde al guardar con openpyxl y hace que Excel diga «[Reparado]».
_CABECERA_HOJA = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'mc:Ignorable="x14ac" '
    'xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac"><sheetData>'
)


def _libro(tmp: Path, nombre: str, hoja: str, filas: list[dict[str, str]]) -> str:
    """Un .xlsx mínimo pero con la misma estructura del export de DGH."""
    cuerpo = []
    for n, celdas in enumerate(filas, start=1):
        trozos = "".join(
            f'<c r="{col}{n}" s="1" t="inlineStr"><is><t xml:space="preserve">'
            f"{escape(str(v))}</t></is></c>"
            for col, v in celdas.items()
        )
        cuerpo.append(f'<row r="{n}" spans="1:40">{trozos}</row>')
    libro = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{hoja}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    ruta = tmp / nombre
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RAIZ_RELS)
        z.writestr("xl/workbook.xml", libro)
        z.writestr("xl/_rels/workbook.xml.rels", _LIBRO_RELS)
        z.writestr(
            "xl/worksheets/sheet1.xml",
            _CABECERA_HOJA + "".join(cuerpo) + "</sheetData></worksheet>",
        )
    return str(ruta)


def _renglon(
    factura: str,
    codigo: str,
    servicio: str,
    valor: str,
    observaciones: str,
    concepto: str = "SO0301",
) -> dict[str, str]:
    return {
        bot.COL_FACTURA: factura,
        bot.COL_CONCEPTO: concepto,
        bot.COL_CODIGO: codigo,
        bot.COL_SERVICIO: servicio,
        bot.COL_VALOR: valor,
        bot.COL_OBSERVACIONES: observaciones,
    }


def _respuesta(
    factura: str,
    codigo: str,
    servicio: str,
    glosado: str,
    glosa: str,
    anotacion: str,
    decision: str,
    texto: str,
    aceptado: str,
    tipo: str = "ÍTEM",
    declarado: str | None = None,
) -> dict[str, str]:
    fila = {
        bot.R_FACTURA: factura,
        bot.R_GLOSADO: glosado,
        bot.R_CODIGO: codigo,
        bot.R_SERVICIO: servicio,
        bot.R_GLOSA: glosa,
        bot.R_ANOTACION: anotacion,
        bot.R_DECISION: decision,
        bot.R_RESPUESTA: texto,
        bot.R_ACEPTADO: aceptado,
        bot.R_TIPO: tipo,
    }
    if declarado is not None:
        fila[bot.R_DECLARADO] = declarado
    return fila


CAB_TRAMITE = {
    bot.COL_FACTURA: "FacturaCartera.Factura",
    bot.COL_CONCEPTO: "ListadoConceptos.ConceptoObjecion.Codigo",
    bot.COL_CODIGO: "ListadoConceptos.ServicioProductoFactura.Codigo",
    bot.COL_SERVICIO: "ListadoConceptos.ServicioProductoFactura.Descripcion",
    bot.COL_VALOR: "ListadoConceptos.ValorObjecion",
    bot.COL_OBSERVACIONES: "ListadoConceptos.Observaciones",
    "AI": "FECHA DE CARGUE ",
    "AJ": "CODIGO RESPUESTA ",
    "AK": "VALOR ACEPTADO",
    "AL": "OBSERVACION",
}
CAB_RESPUESTAS = {
    bot.R_FACTURA: "Número Factura",
    bot.R_GLOSADO: "Valor Glosado",
    bot.R_CODIGO: "Cod Elemento",
    bot.R_SERVICIO: "Descripción Elemento",
    bot.R_GLOSA: "Descripción Glosa",
    bot.R_ANOTACION: "Descripción Anotación",
    bot.R_DECISION: "OBSERVACION",
    bot.R_RESPUESTA: "RTA GLOSA COMPLETA",
    bot.R_ACEPTADO: "VALOR ACEPTADO",
    bot.R_TIPO: "TIPO DE RENGLÓN",
}

GLOSA_3206 = "3206- El material no esta justificado"
ANOT_3206 = "MATERIAL (CATETER INTRAVENOSO 22) NO ESTA JUSTIFICADO"
OBS_3206 = f"{GLOSA_3206}-{ANOT_3206}"
RTA_3206 = (
    "3206-SE ACEPTA CATETER INTRAVENOSO 22 CANTIDAD ACEPTADA 1 . POR VALOR $5.100 "
    "INSUMO QUE NO ESTA JUSTIFICADO SU USO EN LAS NOTAS DE ENFERMERIA."
)
GLOSA_2102 = "2102- La reclamación presenta formulario de reclamación con inconsistencias"
OBS_2102 = f"{GLOSA_2102}-EL FORMULARIO FURIPS PRESENTA INCONSISTENCIAS"


@pytest.fixture
def libros(tmp_path: Path):
    def armar(renglones, respuestas):
        tramite = _libro(
            tmp_path, "tramite.xlsx", bot.HOJA_TRAMITE, [CAB_TRAMITE] + list(renglones)
        )
        rtas = _libro(
            tmp_path, "respuestas.xlsx", bot.HOJA_RESPUESTAS, [CAB_RESPUESTAS] + list(respuestas)
        )
        return tramite, rtas, str(tmp_path / "salida.xlsx")

    return armar


def _leidas(ruta: str) -> dict[int, dict[str, str]]:
    return {n: c for n, c in bot.filas_de(ruta, bot.HOJA_TRAMITE) if n != 1 and c}


class TestNoQuedanVacios:
    def test_la_glosa_del_formulario_furips_tambien_se_diligencia(self, libros):
        """Causal 2102: la ADRES glosó la reclamación entera y no hay respuesta de
        un solo renglón. Aun así el renglón sale lleno, con el porqué escrito."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000411355", "FMQ0114", "CATETER INTRAVENOSO 22", "34942962", OBS_2102)],
            [
                _respuesta(
                    "HUS411355",
                    "",
                    "",
                    "34942962",
                    GLOSA_2102,
                    "",
                    "",
                    "2102--POR VALOR DE  $34.942.962",
                    "0",
                )
            ],
        )
        assert (
            bot.main(
                [
                    tramite,
                    rtas,
                    salida,
                    "--fecha-cargue",
                    "14/09/2026",
                    "--radicado",
                    "31078",
                    "--revisar",
                ]
            )
            == 0
        )
        fila = _leidas(salida)[2]
        assert fila["AI"] == str(SERIAL)
        assert fila["AJ"] == "RE9901"
        assert fila["AK"] == "0"
        assert "NO SE ACEPTA" in fila["AL"]
        assert "FURIPS" in fila["AL"]
        assert "31078" in fila["AL"]

    def test_sin_ninguna_respuesta_igual_queda_diligenciado(self, libros):
        """Aunque el export del motor llegue vacío, no se deja un solo hueco."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert all(str(fila.get(col, "")).strip() for col in bot.DESTINO)
        assert fila["AJ"] == "RE9901"

    def test_el_tramite_vacio_se_avisa_y_no_escribe(self, libros, capsys):
        tramite, rtas, salida = libros([], [])
        assert bot.main([tramite, rtas, salida]) == 1
        assert "no trae renglones" in capsys.readouterr().out
        assert not Path(salida).exists()


class TestLaPlataNoSeRepite:
    def test_una_aceptacion_no_se_paga_dos_veces(self, libros):
        """La ADRES aceptó $5.100 una vez; la cuenta tiene el mismo catéter en dos
        renglones. El segundo NO puede volver a aceptar los $5.100."""
        renglon = _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)
        tramite, rtas, salida = libros(
            [renglon, dict(renglon)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        assert [filas[2]["AK"], filas[3]["AK"]] == ["5100", "0"]
        assert [filas[2]["AJ"], filas[3]["AJ"]] == ["RE9702", "RE9901"]
        assert "una sola vez" in filas[3]["AL"]

    def test_nadie_acepta_mas_de_lo_que_objeto(self, libros):
        """La ADRES aceptó $903.800 pero en DGH ese servicio solo se objetó por
        $30.200: se acepta el tope, no lo que dice la respuesta."""
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000410476",
                    "FMQ0169",
                    "KIT DE MONITOREO DE PRESION",
                    "30200",
                    "3206- El material no esta justificado-EL MATERIAL NO ESTA JUSTIFICADO",
                )
            ],
            [
                _respuesta(
                    "HUS410476",
                    "2017DM-0016044",
                    "KIT DE MONITOREO DE PRESION",
                    "903800",
                    "3206- El material no esta justificado",
                    "EL MATERIAL NO ESTA JUSTIFICADO",
                    "SE ACEPTA",
                    "3206-SE ACEPTA KIT DE MONITOREO POR VALOR $903.800",
                    "903800",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AK"] == "30200"
        assert fila["AJ"] == "RE9702"

    def test_la_factura_en_cero_no_acepta_nada(self, libros):
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "0", OBS_3206)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert (fila["AK"], fila["AJ"]) == ("0", "RE9901")

    def test_se_acepta_una_parte(self, libros):
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000405724",
                    "39145",
                    "CONSULTA DE URGENCIAS",
                    "85900",
                    "3202- La consulta no esta justificada-CONSULTA NO JUSTIFICADA",
                )
            ],
            [
                _respuesta(
                    "HUS405724",
                    "39145",
                    "Consulta de urgencias",
                    "85900",
                    "3202- La consulta no esta justificada",
                    "CONSULTA NO JUSTIFICADA",
                    "SE ACEPTA",
                    "3202-SE ACEPTA Consulta de urgencias POR VALOR $2.500",
                    "2500",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert (fila["AK"], fila["AJ"]) == ("2500", "RE9801")


class TestElAmarre:
    def test_el_texto_de_la_glosa_amarra_aunque_el_codigo_sea_distinto(self, libros):
        """DGH dice FMQ0114 y la ADRES 2016DM-0000215-R2: es el mismo catéter y lo
        prueba el texto de la glosa que el auditor pegó al objetar."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        renglones = bot.leer_tramite(tramite)
        decisiones = bot.decidir(renglones, bot.leer_respuestas(rtas), "31078")
        assert decisiones[2].via == "respuesta radicada"
        assert decisiones[2].observacion == RTA_3206

    def test_no_se_amarra_solo_porque_coincida_la_plata(self, libros):
        """Dos servicios distintos de $5.100 en la misma factura no son el mismo."""
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000405724",
                    "FMQ0999",
                    "JERINGA 10ML",
                    "5100",
                    "4506- El material hace parte de otro servicio-OTRO MATERIAL",
                )
            ],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        decisiones = bot.decidir(bot.leer_tramite(tramite), bot.leer_respuestas(rtas), "31078")
        assert decisiones[2].via != "respuesta radicada"
        # El cruce no lo amarra; si acaso recibe plata es por el cuadre de la
        # factura, y entonces su texto tiene que decir de dónde salió.
        if decisiones[2].aceptado:
            assert "para que la factura cuadre" in decisiones[2].observacion

    def test_la_cirugia_bajo_codigo_soat_usa_los_codigos_que_ella_misma_cita(self, libros):
        obs = (
            "Drenaje, curetaje, secuestrectomía, de húmero - cirugia objetada bajo el codigo "
            "SOAT del procedimiento; la cuenta por cobrar la tiene como un solo servicio "
            "(796101 LAVADO Y DESBRIDAMIENTO) y no desglosada en 39005, 39118"
        )
        tramite, rtas, salida = libros(
            [_renglon("HUS0000406048", "13101", "LAVADO Y DESBRIDAMIENTO", "1035000", obs)],
            [
                _respuesta(
                    "HUS406048",
                    "39005",
                    "Honorarios Cirujano Grupo 07",
                    "341100",
                    "4404- Honorarios no pertinentes",
                    "HONORARIOS NO PERTINENTES",
                    "SE ACEPTA",
                    "4404-SE ACEPTA Honorarios Cirujano POR VALOR $341.100",
                    "341100",
                ),
                _respuesta(
                    "HUS406048",
                    "39118",
                    "Derechos de sala",
                    "120000",
                    "4404- Honorarios no pertinentes",
                    "DERECHOS DE SALA",
                    "SE OBJETA",
                    "4404-SE OBJETA-Derechos de sala POR VALOR $120.000",
                    "0",
                ),
            ],
        )
        assert bot.main([tramite, rtas, salida, "--radicado", "31078", "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AK"] == "341100"
        assert "39005" in fila["AL"] and "39118" in fila["AL"]

    def test_la_respuesta_sin_decision_no_sirve_de_soporte(self, libros):
        """«2102--POR VALOR DE $34.942.962» es el esqueleto de un renglón que el
        gestor nunca trabajó: no puede quedar como sustento de nadie."""
        vacia = bot.Respuesta(
            fila=2,
            factura="HUS411355",
            codigo="",
            servicio="",
            glosado=1,
            causal="2102",
            texto_adres="X",
            respuesta="2102--POR VALOR DE $1",
            aceptado=0,
            tipo="ÍTEM",
        )
        buena = bot.Respuesta(
            fila=3,
            factura="HUS411355",
            codigo="",
            servicio="",
            glosado=1,
            causal="3206",
            texto_adres="X",
            respuesta="3206-SE OBJETA-algo",
            aceptado=0,
            tipo="ÍTEM",
        )
        assert not vacia.decidida
        assert buena.decidida

    def test_los_renglones_de_glosa_total_no_entran_como_respuesta(self, libros):
        """Los de tipo GLOSA TOTAL son servicios arrastrados por la glosa del
        formulario: no llevan respuesta propia y no deben usarse como soporte."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000406456", "39108", "Honorarios Anestesiólogo", "186100", OBS_2102)],
            [
                _respuesta(
                    "HUS406456",
                    "39108",
                    "Honorarios Anestesiólogo Grupo 10",
                    "186100",
                    "",
                    "",
                    "",
                    "--Honorarios Anestesiólogo Grupo 10POR VALOR DE $186.100",
                    "0",
                    tipo="GLOSA TOTAL",
                )
            ],
        )
        assert bot.leer_respuestas(rtas) == []


class TestElArchivoQueSeEntrega:
    def test_las_columnas_del_origen_no_se_tocan_y_no_sale_reparado(self, libros):
        tramite, rtas, salida = libros(
            [
                _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206),
                _renglon(
                    "HUS0000411355", "FMQ0114", "CATETER INTRAVENOSO 22", "34942962", OBS_2102
                ),
            ],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        assert bot.revisar(tramite, salida) == []
        with zipfile.ZipFile(salida) as z:
            hoja = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "mc:Ignorable" in hoja
        antes, ahora = _leidas(tramite), _leidas(salida)
        for n, celdas in antes.items():
            for col, valor in celdas.items():
                assert ahora[n][col] == valor

    def test_volver_a_correrlo_no_duplica_las_columnas(self, libros):
        """El auditor puede correr el bot dos veces sobre el mismo archivo."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        otra = str(Path(salida).with_name("salida2.xlsx"))
        assert bot.main([salida, rtas, otra, "--revisar"]) == 0
        with zipfile.ZipFile(otra) as z:
            hoja = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert hoja.count('<c r="AJ2"') == 1

    def test_el_texto_con_caracteres_raros_no_rompe_el_libro(self, libros):
        """Un soporte pegado del portal puede traer `&`, `<` y caracteres de
        control. Si se escriben tal cual, Excel abre el libro diciendo
        «[Reparado]» y la hoja sale vacía."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [],
        )
        sucia = '3206-SE OBJETA-CATETER\x07 INTRAVENOSO\x00 22 & <soporte> "comillas"'
        bot.escribir(tramite, salida, {2: bot.Decision("RE9901", 0, sucia, "prueba")}, FECHA)
        with zipfile.ZipFile(salida) as z:
            fromstring(z.read("xl/worksheets/sheet1.xml"))  # no se rompe el XML
        escrita = _leidas(salida)[2]["AL"]
        assert "\x07" not in escrita and "\x00" not in escrita
        assert "&" in escrita and "<soporte>" in escrita and '"comillas"' in escrita


class TestLaFecha:
    @pytest.mark.parametrize("texto", ["14/09/2026", "2026-09-14", "14-09-2026"])
    def test_las_formas_de_escribir_la_fecha(self, texto):
        assert bot._fecha(texto) == FECHA

    def test_la_fecha_al_reves_se_rechaza(self):
        """`2026/09/14` no es una fecha colombiana: mejor parar que escribir
        cualquier cosa en FECHA DE CARGUE de 2.109 renglones."""
        with pytest.raises(Exception):
            bot._fecha("2026/09/14")

    def test_el_serial_de_excel(self):
        assert bot.serial_excel(FECHA) == SERIAL


class TestLecturaDeTextos:
    @pytest.mark.parametrize(
        "crudo,esperado",
        [
            ("HUS0000405724", "HUS405724"),
            ("HUS405724", "HUS405724"),
            ("hus 0000405724", "HUS405724"),
            ("", ""),
        ],
    )
    def test_la_factura_se_lee_igual_con_ceros_y_sin_ceros(self, crudo, esperado):
        assert bot.numero_factura(crudo) == esperado

    @pytest.mark.parametrize(
        "crudo,esperado",
        [
            ("3209- La ayuda diagnóstica no tiene justificación", "3209"),
            ("  2102 - El formulario", "2102"),
            ("Corrección quirúrgica - sin causal", ""),
        ],
    )
    def test_la_causal_sale_del_texto_de_la_glosa(self, crudo, esperado):
        assert bot.causal(crudo) == esperado

    def test_el_espacio_duro_no_rompe_la_comparacion(self):
        """El export de DGH mete `\\xa0` en medio del texto de la glosa."""
        assert bot.clave("3209- La ayuda\xa0diagnóstica") == bot.clave("3209- La ayuda diagnostica")


class TestElValorQueSeDeclara:
    """La columna «VALOR ACEPTADO QUE SE DECLARA» (AI) manda sobre «VALOR
    ACEPTADO» (W). W repite la cifra en cada renglón de un servicio cobrado
    varias veces y no está topada; AI viene consolidada y topada."""

    def test_la_columna_declarada_le_gana_a_la_otra(self, libros):
        """En la HUS413877 el motor traía $551.400 aceptados sobre una glosa de
        $162.300: la columna declarada lo topa donde debe."""
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000413877",
                    "21709",
                    "Abdomen total",
                    "162300",
                    "3209- La ayuda diagnóstica no tiene justificación-ABDOMEN TOTAL",
                )
            ],
            [
                _respuesta(
                    "HUS413877",
                    "21709",
                    "Abdomen total",
                    "162300",
                    "3209- La ayuda diagnóstica no tiene justificación",
                    "ABDOMEN TOTAL",
                    "SE ACEPTA",
                    "3209-SE ACEPTA Abdomen total POR VALOR $551.400",
                    "551400",
                    declarado="162300",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AK"] == "162300"
        assert fila["AJ"] == "RE9702"

    def test_lo_consolidado_vuelve_a_repartirse_entre_sus_renglones(self, libros):
        """El motor pone los cuatro catéteres de $5.100 como $20.400 en el primer
        renglón y $0 en los otros tres. Si se dejara así, ese renglón solo podría
        descontar $5.100 —su tope— y $15.300 se perderían en el camino."""
        glosa = "3206- El material no esta justificado"
        anot = "MATERIAL (CATETER INTRAVENOSO 22) NO ESTA JUSTIFICADO"
        renglon = _renglon(
            "HUS0000408762", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", f"{glosa}-{anot}"
        )
        rta = "3206-SE ACEPTA CATETER INTRAVENOSO 22 POR VALOR $5.100"
        respuestas = [
            _respuesta(
                "HUS408762",
                "2016DM-0000215-R2",
                "CATETER INTRAVENOSO 22",
                "5100",
                glosa,
                anot,
                "SE ACEPTA",
                rta,
                "5100",
                declarado=("20400" if i == 0 else "0"),
            )
            for i in range(4)
        ]
        tramite, rtas, salida = libros([dict(renglon) for _ in range(4)], respuestas)
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        assert [filas[n]["AK"] for n in (2, 3, 4, 5)] == ["5100"] * 4
        assert sum(int(filas[n]["AK"]) for n in (2, 3, 4, 5)) == 20400

    def test_el_export_viejo_sin_esa_columna_sigue_sirviendo(self, libros):
        """Un Excel exportado antes de que existiera la columna no puede romper
        el bot: se cae a VALOR ACEPTADO como siempre."""
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        assert _leidas(salida)[2]["AK"] == "5100"

    def test_el_pdf_viejo_no_pisa_una_decision_del_motor(self, tmp_path):
        """El PDF se imprimió antes de que el gestor decidiera. Si pisara al
        motor, devolvería la cifra vieja: solo llena los renglones sin decidir."""
        decidida = bot.Respuesta(
            fila=2,
            factura="HUS405724",
            codigo="19399",
            servicio="Factor Rh anti D o factor D",
            glosado=104300,
            causal="4508",
            texto_adres="X",
            respuesta="4508-SE ACEPTA Factor Rh POR VALOR $104.300",
            aceptado=104300,
            tipo="ÍTEM",
        )
        sin_decidir = bot.Respuesta(
            fila=3,
            factura="HUS405724",
            codigo="19400",
            servicio="Factor Rh (C, c, E, e)",
            glosado=232800,
            causal="4508",
            texto_adres="Y",
            respuesta="4508--Factor Rh (C, c, E, e)POR VALOR DE  $232.800",
            aceptado=0,
            tipo="ÍTEM",
        )
        carpeta = tmp_path / "ev"
        carpeta.mkdir()
        viejos = [
            {
                "factura": "HUS405724",
                "glosado": 104300,
                "servicio": "Factor Rh anti D o factor D",
                "respuesta": "4508-SE OBJETA-Factor Rh POR VALOR $104.300",
                "aceptado": 0,
            },
            {
                "factura": "HUS405724",
                "glosado": 232800,
                "servicio": "Factor Rh (C, c, E, e)",
                "respuesta": "4508-SE ACEPTA Factor Rh (C, c, E, e) POR VALOR $232.800",
                "aceptado": 232800,
            },
        ]
        import leer_evidencias_adres

        original = leer_evidencias_adres.leer_carpeta
        leer_evidencias_adres.leer_carpeta = lambda *a, **k: list(viejos)
        try:
            respaldadas = bot.aplicar_pdfs_radicados([decidida, sin_decidir], carpeta)
        finally:
            leer_evidencias_adres.leer_carpeta = original

        assert respaldadas == 1
        assert decidida.aceptado == 104300 and not decidida.radicada
        assert sin_decidir.aceptado == 232800 and sin_decidir.radicada


class TestElSobranteVuelveASuRenglon:
    """El cruce casa UNA respuesta con UN renglón, pero la ADRES y DGH no
    siempre parten el cobro igual. En la HUS405724 la ADRES glosó el catéter
    CINCO veces de $5.100 —aceptó las cinco, $25.500— y DGH lo cargó en CUATRO
    líneas: $5.100, $5.100, $10.200 y $5.100, que también suman $25.500. El
    cruce puso $5.100 en cada línea y dejó la quinta respuesta colgando, aunque
    la de $10.200 tenía hueco justo para ella: el trámite declaraba $99.800
    donde el motor declaraba $104.900."""

    GLOSA = "3206- El material no esta justificado"
    ANOT = "MATERIAL (CATETER INTRAVENOSO 22) NO ESTA JUSTIFICADO"
    RTA = "3206-SE ACEPTA CATETER INTRAVENOSO 22 POR VALOR $5.100"

    def _cinco_respuestas(self, factura="HUS405724"):
        return [
            _respuesta(
                factura,
                "2016DM-0000215-R2",
                "CATETER INTRAVENOSO 22",
                "5100",
                self.GLOSA,
                self.ANOT,
                "SE ACEPTA",
                self.RTA,
                "5100",
            )
            for _ in range(5)
        ]

    def test_el_caso_de_la_hus405724(self, libros):
        """Cinco glosas de $5.100 contra cuatro líneas de DGH que suman lo mismo:
        se tiene que colocar la plata completa, no $5.100 menos."""
        obs = f"{self.GLOSA}-{self.ANOT}"
        renglones = [
            _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", v, obs)
            for v in ("5100", "5100", "10200", "5100")
        ]
        tramite, rtas, salida = libros(renglones, self._cinco_respuestas())
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        valores = [int(filas[n]["AK"]) for n in (2, 3, 4, 5)]
        assert sum(valores) == 25500
        assert filas[4]["AK"] == "10200"  # la línea doble recibió el sobrante
        assert filas[4]["AJ"] == "RE9702"

    def test_el_sobrante_no_pasa_del_tope_de_cada_renglon(self, libros):
        """Cinco glosas aceptadas de $5.100 ($25.500) contra dos líneas de DGH
        que solo suman $10.200: se coloca $10.200 y el resto se queda fuera,
        porque nadie puede aceptar más de lo que objetó."""
        obs = f"{self.GLOSA}-{self.ANOT}"
        renglones = [
            _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", obs)
            for _ in range(2)
        ]
        tramite, rtas, salida = libros(renglones, self._cinco_respuestas())
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        assert [filas[2]["AK"], filas[3]["AK"]] == ["5100", "5100"]

    def test_lo_que_no_cabe_en_su_servicio_cuadra_la_factura(self, libros):
        """Cuando el servicio propio ya está lleno, el sobrante se aplica en otro
        renglón de LA MISMA FACTURA para que la cuenta cierre con lo que se le
        respondió a la ADRES — cargar la objeción que falta en DGH ya no es
        posible. El renglón que recibe deja escrito de dónde salió la plata."""
        obs = f"{self.GLOSA}-{self.ANOT}"
        tramite, rtas, salida = libros(
            [
                _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", obs),
                _renglon(
                    "HUS0000405724",
                    "FMQ0055",
                    "VENDA ELASTICA 6 X 5 YARDAS",
                    "99000",
                    "3106- Soporte de material-VENDA ELASTICA SIN SOPORTE",
                ),
            ],
            self._cinco_respuestas()
            + [
                _respuesta(
                    "HUS405724",
                    "2017DM-0016044",
                    "VENDA ELASTICA 6 X 5 YARDAS",
                    "99000",
                    "3106- Soporte de material",
                    "VENDA ELASTICA SIN SOPORTE",
                    "SE OBJETA",
                    "3106-SE OBJETA-VENDA ELASTICA POR VALOR DE $99.000",
                    "0",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        # los cinco catéteres de $5.100 son $25.500 y la factura los coloca todos
        assert int(filas[2]["AK"]) + int(filas[3]["AK"]) == 25500
        # el renglón que recibió de otro servicio lo dice
        assert "para que la factura cuadre" in filas[3]["AL"]
        assert "SE ACEPTA" in filas[3]["AL"]

    def test_nunca_pasa_del_tope_de_la_factura(self, libros):
        """Cuadrar la factura no puede convertirse en aceptar más de lo objetado:
        si la factura entera es más chica que lo aceptado, sobra y se informa."""
        obs = f"{self.GLOSA}-{self.ANOT}"
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", obs)],
            self._cinco_respuestas(),
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        assert _leidas(salida)[2]["AK"] == "5100"

    def test_el_renglon_que_dice_no_se_acepta_queda_con_el_texto_que_paga(self, libros):
        """Si al renglón le entra plata, su observación tiene que ENCABEZAR con la
        respuesta que la reconoce: dejarle delante un «NO SE ACEPTA» sería
        falsear el soporte."""
        tramite, rtas, salida = libros(
            [
                _renglon("HUS0000411355", "FMQ0114", "CATETER INTRAVENOSO 22", "500000", OBS_2102),
                _renglon(
                    "HUS0000411355",
                    "FMQ0114",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    f"{self.GLOSA}-{self.ANOT}",
                ),
            ],
            self._cinco_respuestas("HUS411355"),
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        acepta = re.compile(r"(?<!NO )SE ACEPTA")
        for celdas in _leidas(salida).values():
            if int(celdas["AK"]) > 0:
                assert acepta.search(bot.sin_tildes(celdas["AL"]).upper())
                assert not bot.sin_tildes(celdas["AL"]).upper().startswith("RADICADO")

    def test_la_nota_del_reparto_concuerda_con_el_valor_final(self, libros):
        """Si el derrame le devuelve plata a un renglón repartido, su nota no
        puede seguir diciendo que el valor «ya está agotado»."""
        obs = f"{self.GLOSA}-{self.ANOT}"
        renglones = [
            _renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", v, obs)
            for v in ("5100", "5100", "10200", "5100")
        ]
        tramite, rtas, salida = libros(renglones, self._cinco_respuestas())
        assert bot.main([tramite, rtas, salida]) == 0
        for celdas in _leidas(salida).values():
            if "agotado" in celdas["AL"]:
                assert celdas["AK"] == "0"


class TestElCuadreContraElMotor:
    """El auditor cazó el error a mano: filtró la factura en los dos Excel y
    comparó las sumas de la barra de estado ($104.900 contra $99.800). Eso lo
    tiene que hacer el bot solo, para que no se vuelva a entregar en silencio."""

    def test_avisa_la_factura_que_no_cuadra(self, libros, capsys):
        """La ADRES glosó el mismo servicio dos veces con causales distintas y en
        DGH hay una sola línea: esa plata no tiene dónde descontarse. No es un
        error —no hace fallar la corrida— pero tiene que verse."""
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000407666",
                    "21715",
                    "TOMOGRAFIA COMPUTADA DE ABDOMEN",
                    "2692000",
                    "3209- La ayuda diagnóstica no tiene justificación-ABDOMEN TOTAL",
                )
            ],
            [
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    "3209- La ayuda diagnóstica no tiene justificación",
                    "ABDOMEN TOTAL",
                    "SE ACEPTA",
                    "3209-SE ACEPTA Abdomen total POR VALOR $2.692.000",
                    "2692000",
                ),
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    "4404- La reclamación presenta mayor valor",
                    "MAYOR VALOR EN ABDOMEN TOTAL",
                    "SE ACEPTA",
                    "4404-SE ACEPTA Abdomen total POR VALOR $751.900",
                    "751900",
                ),
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        salida_texto = capsys.readouterr().out
        assert "cuadre contra el motor" in salida_texto
        assert "HUS407666" in salida_texto
        assert _leidas(salida)[2]["AK"] == "2692000"

    def test_la_factura_que_cuadra_no_sale_en_la_lista(self, libros, capsys):
        tramite, rtas, salida = libros(
            [_renglon("HUS0000405724", "FMQ0114", "CATETER INTRAVENOSO 22", "5100", OBS_3206)],
            [
                _respuesta(
                    "HUS405724",
                    "2016DM-0000215-R2",
                    "CATETER INTRAVENOSO 22",
                    "5100",
                    GLOSA_3206,
                    ANOT_3206,
                    "SE ACEPTA",
                    RTA_3206,
                    "5100",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        texto = capsys.readouterr().out
        assert "facturas que cuadran exacto . 1 de 1" in texto
        assert "Las que no cuadran" not in texto

    def test_escribir_mas_de_lo_declarado_si_es_un_error(self):
        """Lo contrario del hueco: si el trámite declarara MÁS de lo que el motor
        reconoce, el hospital estaría regalando plata. Eso sí hace fallar."""
        renglon = bot.Renglon(
            fila=2,
            factura="HUS405724",
            concepto="SO0301",
            codigo="FMQ0114",
            servicio="CATETER INTRAVENOSO 22",
            valor=5100,
            observaciones=OBS_3206,
        )
        cuadres = bot.cuadre_por_factura(
            [renglon], {2: bot.Decision("RE9702", 5100, "x", "prueba")}, {"HUS405724": 1000}
        )
        assert len(cuadres) == 1
        assert cuadres[0].hueco == -4100


class TestElSoporteNoContradiceElValor:
    """Un renglón con plata aceptada no puede llevar un texto que diga lo
    contrario. Pasó en la HUS407666: la fila del «Abdomen total» quedó con
    $2.692.000 aceptados y una observación que empezaba «2108-SE SUBSANA»."""

    def test_el_derrame_deja_dicho_de_donde_salio_la_plata(self, libros):
        """La ADRES glosó el mismo servicio por dos causales: subsanó una y
        aceptó la otra. DGH tiene un solo renglón. La plata entra, pero el texto
        tiene que citar la respuesta que SÍ acepta."""
        glosa_sub = "2108- La factura allega soportes incompletos"
        glosa_acp = "3209- La ayuda diagnóstica no tiene justificación"
        anot = "ABDOMEN TOTAL"
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000407666",
                    "21715",
                    "TOMOGRAFIA COMPUTADA DE ABDOMEN",
                    "2692000",
                    f"{glosa_sub}-{anot}",
                )
            ],
            [
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    glosa_sub,
                    anot,
                    "SE SUBSANA",
                    "2108-SE SUBSANA-Abdomen total POR VALOR DE $2.692.000",
                    "0",
                ),
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    glosa_acp,
                    anot,
                    "SE ACEPTA",
                    "3209-SE ACEPTA Abdomen total POR VALOR $1.745.500",
                    "1745500",
                ),
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AK"] == "1745500"
        assert "3209-SE ACEPTA" in fila["AL"]
        assert "3209-SE ACEPTA" in fila["AL"]
        assert "otra causal" in fila["AL"] or "repartido" in fila["AL"]

    def test_ningun_renglon_con_plata_se_queda_sin_sustento_de_aceptacion(self, libros):
        glosa_sub = "2108- La factura allega soportes incompletos"
        glosa_acp = "3209- La ayuda diagnóstica no tiene justificación"
        anot = "ABDOMEN TOTAL"
        tramite, rtas, salida = libros(
            [
                _renglon("HUS0000407666", "21715", "TOMOGRAFIA", "2692000", f"{glosa_sub}-{anot}"),
                _renglon("HUS0000407666", "19827", "PROTROMBINA", "49900", f"{glosa_acp}-PT"),
            ],
            [
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    glosa_sub,
                    anot,
                    "SE SUBSANA",
                    "2108-SE SUBSANA-Abdomen total",
                    "0",
                ),
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    glosa_acp,
                    anot,
                    "SE ACEPTA",
                    "3209-SE ACEPTA Abdomen total POR VALOR $1.745.500",
                    "1745500",
                ),
                _respuesta(
                    "HUS407666",
                    "19827",
                    "Protrombina, tiempo PT",
                    "49900",
                    glosa_acp,
                    "PT",
                    "SE OBJETA",
                    "3209-SE OBJETA-Protrombina POR VALOR DE $49.900",
                    "0",
                ),
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        acepta = re.compile(r"(?<!NO )SE ACEPTA")
        for celdas in _leidas(salida).values():
            if int(celdas["AK"]) > 0:
                assert acepta.search(bot.sin_tildes(celdas["AL"]).upper())

    def test_avisa_cuando_la_respuesta_amarrada_es_de_otra_causal(self, libros):
        """El renglón se objetó por 3209 y la única respuesta libre del servicio
        es de 3109: hay que decirlo, no dejarlo pasar callado."""
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000407666",
                    "21708",
                    "TOMOGRAFIA COMPUTADA DE COLUMNA",
                    "160900",
                    "3209- La ayuda diagnóstica no tiene justificación-COLUMNA",
                )
            ],
            [
                _respuesta(
                    "HUS407666",
                    "21708",
                    "TOMOGRAFIA COMPUTADA DE COLUMNA",
                    "643400",
                    "3109- Soporte de ayuda diagnóstica",
                    "COLUMNA SIN SOPORTE",
                    "SE SUBSANA",
                    "3109-SE SUBSANA-Columna cervical POR VALOR DE $643.400",
                    "0",
                )
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        texto = _leidas(salida)[2]["AL"]
        assert "se objetó por la causal 3209" in texto
        assert "causal 3109" in texto


class TestQueFaltaCargarEnDGH:
    def test_dice_el_servicio_y_cuanto_falta(self, libros, capsys):
        """No basta con avisar que no cuadra: hay que decir QUÉ servicio y
        CUÁNTA objeción falta cargar, que es lo único que lo arregla."""
        glosa = "3209- La ayuda diagnóstica no tiene justificación"
        tramite, rtas, salida = libros(
            [_renglon("HUS0000407666", "21715", "TOMOGRAFIA", "2692000", f"{glosa}-ABDOMEN")],
            [
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    glosa,
                    "ABDOMEN",
                    "SE ACEPTA",
                    "3209-SE ACEPTA Abdomen total POR VALOR $1.745.500",
                    "1745500",
                ),
                _respuesta(
                    "HUS407666",
                    "21715",
                    "Abdomen total",
                    "2692000",
                    "4308- La reclamación presenta mayor valor",
                    "ABDOMEN",
                    "SE ACEPTA",
                    "4308-SE ACEPTA Abdomen total POR VALOR $1.698.400",
                    "1698400",
                ),
            ],
        )
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        texto = capsys.readouterr().out
        assert "FALTA CARGAR" in texto or "ACEPTADA AL TOPE" in texto
        assert "21715" in texto
        assert _leidas(salida)[2]["AK"] == "2692000"
