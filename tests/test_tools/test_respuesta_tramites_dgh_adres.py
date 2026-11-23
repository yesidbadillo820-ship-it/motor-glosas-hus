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


# La plantilla del trámite del paquete 31112, como llegó el 18-11-2026: tres
# columnas de respuesta, sin FECHA DE CARGUE.
CAB_TRAMITE_SIN_FECHA = {
    **{col: texto for col, texto in CAB_TRAMITE.items() if col not in bot.DESTINO},
    "AI": "CODIGO DE RESPUESTA ",
    "AJ": "VALOR ACEPTADO",
    "AK": "OBSERVACION ",
}
GLOSA_4010 = (
    "4010- La reclamación presenta ítem de servicio o procedimiento ya cobrado en la "
    "misma u otra factura"
)
ANOT_4010 = (
    "LA RECLAMACIÓN PRESENTA ÍTEM DE SERVICIO OPROCEDIMIENTO (JUNTA MÉDICO QUIRÚRGICA "
    "(CADA ESPECIALISTA POR REUNIÓN)) YA COBRADO EN LA FACTURA (HUS300690) EN EL "
    "RADICADO (13803124)."
)
RTA_4010 = (
    "4010-SE OBJETA-Junta Médico Quirúrgica (cada especialista por reunión)POR VALOR DE  "
    "$720.000 No se acepta la glosa 4010. El ítem [código 39144] no se está cobrando dos "
    "veces. La factura anterior HUS300690 fue anulada y se expidió la factura HUS461905."
)


class TestLaPlantillaSinFechaDeCargue:
    """El 18-11-2026, en el paquete 31112, la plantilla del trámite trajo tres
    columnas de respuesta y no cuatro: AI CODIGO DE RESPUESTA, AJ VALOR ACEPTADO
    y AK OBSERVACION, sin FECHA DE CARGUE. Con las letras fijas el bot ponía la
    fecha en la columna del código, el código en la del valor y el valor en la de
    la observación, y `--revisar` lo daba por bueno: revisaba las mismas letras
    fijas. Cada dato va en la columna que dice su encabezado."""

    def _libros(self, tmp_path: Path, cabecera: dict[str, str]):
        tramite = _libro(
            tmp_path,
            "tramite.xlsx",
            bot.HOJA_TRAMITE,
            [
                cabecera,
                _renglon(
                    "HUS0000461905",
                    "39144",
                    "PARTICIPACION EN JUNTA MEDICA O EQUIPO INTERDISCIPLINARIO",
                    "720000",
                    f"FA2702 {GLOSA_4010} -{ANOT_4010}-Junta Médico Quirúrgica",
                    concepto="FA2702",
                ),
            ],
        )
        rtas = _libro(
            tmp_path,
            "respuestas.xlsx",
            bot.HOJA_RESPUESTAS,
            [
                CAB_RESPUESTAS,
                _respuesta(
                    "HUS461905",
                    "39144",
                    "Junta Médico Quirúrgica (cada especialista por reunión)",
                    "720000",
                    GLOSA_4010,
                    ANOT_4010,
                    "SE OBJETA",
                    RTA_4010,
                    "0",
                ),
            ],
        )
        return tramite, rtas, str(tmp_path / "salida.xlsx")

    def test_cada_dato_va_en_la_columna_de_su_encabezado(self, tmp_path):
        tramite, rtas, salida = self._libros(tmp_path, CAB_TRAMITE_SIN_FECHA)
        assert bot.main([tramite, rtas, salida, "--radicado", "31112", "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AI"] == "RE9901"
        assert fila["AJ"] == "0"
        assert "4010-SE OBJETA" in fila["AK"]
        assert "AL" not in fila  # nada fuera de la plantilla

    def test_la_pantalla_dice_que_no_trae_fecha_de_cargue(self, tmp_path, capsys):
        tramite, rtas, salida = self._libros(tmp_path, CAB_TRAMITE_SIN_FECHA)
        assert bot.main([tramite, rtas, salida, "--fecha-cargue", "18/11/2026"]) == 0
        texto = capsys.readouterr().out
        assert "la plantilla no trae FECHA DE CARGUE" in texto
        assert "AI CODIGO DE RESPUESTA" in texto

    def test_revisar_caza_un_dato_en_la_columna_equivocada(self, tmp_path):
        """Lo que hacía antes: escribir por letras fijas sobre esta plantilla."""
        tramite, _rtas, salida = self._libros(tmp_path, CAB_TRAMITE_SIN_FECHA)
        bot.escribir(
            tramite,
            salida,
            {2: bot.Decision("RE9901", 0, "No se acepta", "prueba")},
            FECHA,
            destino=bot.DESTINO_DE_SIEMPRE,
        )
        quejas = bot.revisar(tramite, salida)
        assert any("no concuerda" in q or "fuera de las columnas" in q for q in quejas)

    def test_la_plantilla_de_siempre_sigue_igual(self, tmp_path):
        tramite, rtas, salida = self._libros(tmp_path, CAB_TRAMITE)
        assert bot.main([tramite, rtas, salida, "--fecha-cargue", "14/09/2026", "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert (fila["AI"], fila["AJ"], fila["AK"]) == (str(SERIAL), "RE9901", "0")
        assert "4010-SE OBJETA" in fila["AL"]

    def test_una_plantilla_a_medias_no_se_adivina(self, tmp_path, capsys):
        """Si trae el código y el valor pero no la observación, no se escribe nada."""
        a_medias = {col: texto for col, texto in CAB_TRAMITE_SIN_FECHA.items() if col != "AK"}
        tramite, rtas, salida = self._libros(tmp_path, a_medias)
        assert bot.main([tramite, rtas, salida]) == 1
        assert "OBSERVACION" in capsys.readouterr().out
        assert not Path(salida).exists()


GLOSA_2103 = "2103- Existe inconsistencia entre el formulario de reclamación y los soportes"
RTA_2103 = (
    "2103-SE SUBSANA-POR VALOR DE  $604.200 SE IDENTIFICA HALLAZGO, SE REALIZA AJUSTE "
    "CORRESPONDIENTE EN EL MEDIO FISICO Y MAGNETICO PARA LA VALIDACION DEL FURIPS"
)
OBS_SO6101 = (
    "SO6101 SE GLOSA--Terapia física, sesión-Procedimientos-29112$31800_x000D_\n"
    "SO6101 SE GLOSA--Terapia física, sesión-Procedimientos-29112$31800"
)


class TestElRenglonSinCausalNoEsUnaCirugia:
    """Paquete 31112, 18-11-2026. Al renglón de DGH que no trae la causal de la
    ADRES en su observación, el bot le escribía «Cirugía objetada bajo el código
    SOAT del procedimiento», como en el 31078. En el 31112 eran 108 sesiones de
    terapia física de cinco facturas que la ADRES glosó por el FURIPS completo
    (2103), y la glosa ratificada que se metió en DGH para una nota crédito. El
    texto decía una cosa falsa y no traía la respuesta que se le dio a la ADRES."""

    def _libros(self, libros, observaciones: str = OBS_SO6101):
        return libros(
            [
                _renglon(
                    "HUS0000461890",
                    "29112",
                    "TERAPIA FISICA INTEGRAL",
                    "31800",
                    observaciones,
                    concepto="SO6101",
                )
            ],
            [
                _respuesta(
                    "HUS461890", "", "", "604200", GLOSA_2103, "", "SE SUBSANA", RTA_2103, "0"
                ),
                _respuesta(
                    "HUS461890",
                    "29112",
                    "Terapia física, sesión",
                    "31800",
                    "",
                    "",
                    "",
                    "--Terapia física, sesiónPOR VALOR DE  $31.800 ",
                    "0",
                    tipo="GLOSA TOTAL",
                ),
            ],
        )

    def test_la_terapia_de_una_glosa_del_furips_no_dice_cirugia(self, libros):
        tramite, rtas, salida = self._libros(libros)
        assert bot.main([tramite, rtas, salida, "--radicado", "31112", "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert (fila["AJ"], fila["AK"]) == ("RE9901", "0")
        assert "Cirug" not in fila["AL"]
        assert "FURIPS" in fila["AL"]

    def test_lleva_la_respuesta_del_motor_tal_cual(self, libros):
        """«el excel que me dio no tiene las mismas respuestas que le dimos en el
        portal del motor» (Yesid, 18-11-2026): la observación es la respuesta que
        se le dio al ADRES, sin texto del bot."""
        tramite, rtas, salida = self._libros(libros)
        assert bot.main([tramite, rtas, salida, "--radicado", "31112"]) == 0
        assert _leidas(salida)[2]["AL"] == RTA_2103

    def test_la_ratificada_para_una_nota_credito_no_dice_cirugia(self, libros):
        ratificada = (
            "Se ingresa glosa ratificada, correspondiente al paquete de glosa inicial 31112, "
            "con el fin de gestionar la aplicación de una nota crédito de ajuste.\n\nLo "
            "anterior, teniendo en cuenta que la refacturación quedó por un valor superior."
        )
        tramite, rtas, salida = libros(
            [
                _renglon(
                    "HUS0000461861",
                    "31301",
                    "RESONANCIA MAGNETICA DE ARTICULACIONES",
                    "1419900",
                    ratificada,
                    concepto="FA2702",
                )
            ],
            [],
        )
        assert bot.main([tramite, rtas, salida, "--radicado", "31112", "--revisar"]) == 0
        texto = _leidas(salida)[2]["AL"]
        assert "Cirug" not in texto
        assert texto.startswith("RADICADO 31112 — Se ingresa glosa ratificada")
        assert "NO SE ACEPTA" in texto

    def test_la_cirugia_que_la_observacion_nombra_sigue_igual(self, libros):
        obs = (
            "Drenaje de húmero - cirugia objetada bajo el codigo SOAT del procedimiento; la "
            "cuenta por cobrar la tiene como un solo servicio (796101 LAVADO)"
        )
        tramite, rtas, salida = libros(
            [_renglon("HUS0000406048", "13101", "LAVADO Y DESBRIDAMIENTO", "1035000", obs)], []
        )
        assert bot.main([tramite, rtas, salida, "--radicado", "31078"]) == 0
        assert "Cirugía objetada bajo el código SOAT" in _leidas(salida)[2]["AL"]


def _con_filtro(ruta: str, ultima: int, extra: str = "") -> str:
    """Le pone al libro de prueba lo que trae el export de verdad: el rango de la
    hoja, el filtro y su rango con nombre."""
    with zipfile.ZipFile(ruta) as z:
        partes = {n: z.read(n) for n in z.namelist()}
    hoja = partes["xl/worksheets/sheet1.xml"].decode("utf-8")
    hoja = hoja.replace("<sheetData>", f'<dimension ref="A1:AK{ultima}"/><sheetData>', 1)
    hoja = hoja.replace("</sheetData>", f'</sheetData><autoFilter ref="A1:AH{ultima}"/>{extra}', 1)
    partes["xl/worksheets/sheet1.xml"] = hoja.encode("utf-8")
    libro = partes["xl/workbook.xml"].decode("utf-8")
    libro = libro.replace(
        "</sheets>",
        '</sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" '
        f'hidden="1">{bot.HOJA_TRAMITE}!$A$1:$AH${ultima}</definedName></definedNames>',
        1,
    )
    partes["xl/workbook.xml"] = libro.encode("utf-8")
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in partes.items():
            z.writestr(nombre, datos)
    return ruta


class TestElPilotoDeUnaFactura:
    """G-31: antes del cargue masivo, una factura. `--solo` deja el trámite de esa
    factura y `--sin` el de las demás, cada uno en su propio libro, con las filas
    seguidas desde la 2 (31112, 18-11-2026)."""

    def _tres_facturas(self, tmp_path: Path, extra: str = ""):
        renglones = [
            _renglon("HUS0000461905", "39144", "JUNTA MEDICA", "720000", f"{GLOSA_4010}-A"),
            _renglon("HUS0000461980", "21716", "TOMOGRAFIA", "589300", f"{GLOSA_4010}-B"),
            _renglon("HUS0000464206", "21716", "TOMOGRAFIA", "589300", f"{GLOSA_4010}-C"),
        ]
        for n, r in enumerate(renglones):
            r["AB"] = str(1486100 + n)  # ListadoConceptos.Oid
        tramite = _con_filtro(
            _libro(
                tmp_path,
                "tramite.xlsx",
                bot.HOJA_TRAMITE,
                [CAB_TRAMITE_SIN_FECHA, *renglones],
            ),
            4,
            extra,
        )
        rtas = _libro(tmp_path, "respuestas.xlsx", bot.HOJA_RESPUESTAS, [CAB_RESPUESTAS])
        return tramite, rtas

    def test_solo_deja_la_factura_del_piloto_desde_la_fila_2(self, tmp_path):
        tramite, rtas = self._tres_facturas(tmp_path)
        salida = str(tmp_path / "piloto.xlsx")
        assert bot.main([tramite, rtas, salida, "--solo", "HUS461980", "--revisar"]) == 0
        filas = _leidas(salida)
        assert list(filas) == [2]
        assert filas[2]["L"] == "HUS0000461980"
        assert filas[2]["AI"] == "RE9901"
        with zipfile.ZipFile(salida) as z:
            hoja = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
            libro = z.read("xl/workbook.xml").decode("utf-8")
        assert '<dimension ref="A1:AK2"/>' in hoja
        assert '<autoFilter ref="A1:AH2"/>' in hoja
        assert "$A$1:$AH$2<" in libro
        assert "mc:Ignorable" in hoja

    def test_sin_deja_las_demas_y_entre_los_dos_estan_todas(self, tmp_path):
        tramite, rtas = self._tres_facturas(tmp_path)
        piloto, resto = str(tmp_path / "piloto.xlsx"), str(tmp_path / "resto.xlsx")
        assert bot.main([tramite, rtas, piloto, "--solo", "HUS461980"]) == 0
        assert bot.main([tramite, rtas, resto, "--sin", "HUS461980", "--revisar"]) == 0
        de_resto = _leidas(resto)
        assert list(de_resto) == [2, 3]
        assert [de_resto[n]["L"] for n in (2, 3)] == ["HUS0000461905", "HUS0000464206"]
        oids = [c["AB"] for c in _leidas(piloto).values()] + [c["AB"] for c in de_resto.values()]
        assert sorted(oids) == ["1486100", "1486101", "1486102"]

    def test_un_libro_con_celdas_combinadas_no_se_recorta(self, tmp_path, capsys):
        tramite, rtas = self._tres_facturas(
            tmp_path, extra='<mergeCells count="1"><mergeCell ref="A2:B2"/></mergeCells>'
        )
        salida = str(tmp_path / "piloto.xlsx")
        assert bot.main([tramite, rtas, salida, "--solo", "HUS461980"]) == 1
        assert "no se recorta" in capsys.readouterr().out
        assert not Path(salida).exists()

    def test_solo_y_sin_a_la_vez_no(self, tmp_path):
        tramite, rtas = self._tres_facturas(tmp_path)
        salida = str(tmp_path / "x.xlsx")
        assert bot.main([tramite, rtas, salida, "--solo", "HUS461980", "--sin", "HUS461905"]) == 1


def _citada(glosa: str, anotacion: str, servicio: str, codigo: str, valor: str) -> str:
    """Una línea de la observación de DGH, como la escribe el auditor al objetar:
    la glosa, la anotación, el servicio, el tipo y «código$valor» al final."""
    return f"FA2702 {glosa} -{anotacion}-{servicio}-Procedimientos-{codigo}${valor}"


RTA_39006 = (
    "4010-SE OBJETA-Honorarios Cirujano Grupo 08POR VALOR DE  $431.100 Se objeta 4010. "
    "no se está cobrando dos veces."
)
RTA_39210 = (
    "4010-SE OBJETA-Derechos de Sala de Cirugía Grupo 08POR VALOR DE  $344.000 Se objeta "
    "4010. no se está cobrando dos veces."
)


class TestElRenglonQueJuntaVariasGlosas:
    """Paquete 31112, 18-11-2026. En DGH un renglón puede juntar varias glosas del
    ADRES: la NASOSINUSCOPIA de la HUS462027 ($775.100) son los honorarios
    ($431.100) y la sala ($344.000), y su observación lo dice, una línea por glosa
    con «código$valor» al final. El bot le ponía la respuesta de una sola."""

    def _dos_glosas(self, libros, aceptado_honorarios: str = "0"):
        obs = "_x000D_\n".join(
            [
                _citada(
                    GLOSA_4010, "HONORARIOS", "Honorarios Cirujano Grupo 08", "39006", "431100"
                ),
                _citada(
                    GLOSA_4010, "SALA", "Derechos de Sala de Cirugía Grupo 08", "39210", "344000"
                ),
            ]
        )
        return libros(
            [_renglon("HUS0000462027", "18108", "NASOSINUSCOPIA", "775100", obs, "FA2702")],
            [
                _respuesta(
                    "HUS462027",
                    "39006",
                    "Honorarios Cirujano Grupo 08",
                    "431100",
                    GLOSA_4010,
                    "HONORARIOS",
                    "SE ACEPTA" if aceptado_honorarios != "0" else "SE OBJETA",
                    RTA_39006,
                    aceptado_honorarios,
                ),
                _respuesta(
                    "HUS462027",
                    "39210",
                    "Derechos de Sala de Cirugía Grupo 08",
                    "344000",
                    GLOSA_4010,
                    "SALA",
                    "SE OBJETA",
                    RTA_39210,
                    "0",
                ),
            ],
        )

    def test_lleva_las_dos_respuestas_tal_cual(self, libros):
        tramite, rtas, salida = self._dos_glosas(libros)
        assert bot.main([tramite, rtas, salida, "--radicado", "31112", "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert fila["AL"] == f"{RTA_39006} || {RTA_39210}"
        assert (fila["AJ"], fila["AK"]) == ("RE9901", "0")

    def test_lo_aceptado_de_una_de_las_dos_va_en_el_renglon(self, libros):
        tramite, rtas, salida = self._dos_glosas(libros, aceptado_honorarios="431100")
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        fila = _leidas(salida)[2]
        assert (fila["AJ"], fila["AK"]) == ("RE9801", "431100")

    def test_cada_respuesta_va_en_un_solo_renglon(self, libros):
        """La HUS462005: dos resonancias iguales en DGH y dos respuestas iguales en
        el motor. Cada renglón se lleva una, no las dos."""
        obs = _citada(GLOSA_4010, "RM", "Columna lumbosacra", "31303", "3548700")
        renglon = _renglon("HUS0000462005", "31303", "RESONANCIA", "3548700", obs, "FA2702")
        rta = _respuesta(
            "HUS462005",
            "31303",
            "Columna lumbosacra",
            "3548700",
            GLOSA_4010,
            "RM",
            "SE OBJETA",
            "4010-SE OBJETA-Columna POR VALOR DE  $3.548.700",
            "0",
        )
        tramite, rtas, salida = libros([renglon, dict(renglon)], [rta, dict(rta)])
        assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
        filas = _leidas(salida)
        assert filas[2]["AL"] == filas[3]["AL"] == "4010-SE OBJETA-Columna POR VALOR DE  $3.548.700"

    def test_si_la_suma_no_es_la_del_renglon_no_se_usa_la_lista(self, libros):
        """Las terapias de la HUS461890: cada renglón de $31.800 trae en su
        observación las 19 sesiones. Esa lista no es la del renglón."""
        obs = "_x000D_\n".join(
            ["SO6101 SE GLOSA--Terapia física, sesión-Procedimientos-29112$31800"] * 3
        )
        tramite, rtas, salida = libros(
            [_renglon("HUS0000461890", "29112", "TERAPIA FISICA", "31800", obs, "SO6101")],
            [
                _respuesta(
                    "HUS461890",
                    "29112",
                    "Terapia física, sesión",
                    "31800",
                    "",
                    "",
                    "SE OBJETA",
                    "SE OBJETA-Terapia POR VALOR DE  $31.800",
                    "0",
                )
            ],
        )
        decisiones = bot.decidir(bot.leer_tramite(tramite), bot.leer_respuestas(rtas), "31112")
        assert decisiones[2].via != "las glosas que nombra la observación de DGH"


def test_con_dos_glosas_del_mismo_examen_manda_la_causal_de_la_linea(libros):
    """HUS464606, 31112: el ADRES glosó la vitamina D dos veces, por la 3209 y por
    la 4010, y en DGH solo quedó la 4010. La respuesta de la 3209 viene primero en
    el motor; aun así el renglón lleva la de la 4010, que es la que nombra."""
    obs = _citada(GLOSA_4010, "YA COBRADO", "Vitaminas, cada una", "19981", "181700")
    rta_3209 = "3209-SE SUBSANA-Vitaminas, cada unaPOR VALOR DE  $181.700 AYUDAS DIAGNOSTICAS"
    rta_4010 = "4010-SE OBJETA-Vitaminas, cada unaPOR VALOR DE  $181.700 NO SE ACEPTA LA GLOSA 4010"
    tramite, rtas, salida = libros(
        [_renglon("HUS0000464606", "19981", "VITAMINA D", "181700", obs, "FA2702")],
        [
            _respuesta(
                "HUS464606",
                "19981",
                "Vitaminas, cada una",
                "181700",
                "3209- La ayuda diagnóstica no tiene justificación",
                "",
                "SE SUBSANA",
                rta_3209,
                "0",
            ),
            _respuesta(
                "HUS464606",
                "19981",
                "Vitaminas, cada una",
                "181700",
                GLOSA_4010,
                "",
                "SE OBJETA",
                rta_4010,
                "0",
            ),
        ],
    )
    assert bot.main([tramite, rtas, salida, "--revisar"]) == 0
    assert _leidas(salida)[2]["AL"] == rta_4010
