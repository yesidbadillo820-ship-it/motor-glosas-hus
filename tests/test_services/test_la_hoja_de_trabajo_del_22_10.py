"""La hoja de trabajo del 22-10-2026: lo que traía y el motor no leía.

Yesid subió «HOJA_DE_TRABAJO_OCT_22_2026.xlsx» (32 columnas, 11.239 renglones,
73 facturas) y pidió: «que la ia reconozca todo lo que ya trae … y mire las
columnas que ya tenemos». De 32 columnas el motor leía 13. Las que se perdían
y sí tienen dónde ir:

- el motivo de la glosa (columna T, «MOTIVO GLOSA CONCATENADO ( R + S )», y la
  R, «OBSERVACION GLOSA INICIAL»): sin ellos, los 11.239 renglones del acta
  salían SIN descripción;
- el servicio (S, «SERVICO», así escrito);
- la nota crédito de la factura (AC «OBSERBACION DE NOTA CREDITO TOTALES» y
  AD «VALOR TOTALES NC»).

Y un error que ya estaba: un «#N/A» de Excel se tomaba como dato. El abogado
salía «#N/A» en 1.005 renglones, y la nota crédito decía «#N/A» en 11.044.

La hoja de estas pruebas trae los MISMOS títulos que la real (con sus dobles
espacios, saltos de línea y erratas), pero datos inventados.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

import openpyxl
from openpyxl.utils import get_column_letter

from app.services import acta_conciliacion_armar as armador

# Los 32 títulos tal cual vienen en la fila 5 de la hoja real.
TITULOS_22_10 = [
    "N°",
    "NIT",
    "FACTURA",
    "FECHA DE INGRESO",
    "FECHA DE EGRESO",
    "FECHA DE FACTURA",
    "FECHA DE RADICACION",
    "VALOR FACTURA",
    "SALDO (ACTUALIZADO A LA CONCILIACION)",
    "TIPO NOTIFICACION ( DEVOLUCION SIN GLOSA O SIN DEV NI GLOSA )",
    "GLOSA TOTAL\nSI / NO",
    "FECHA DE OBJECCION GLOSA TOTAL ( ULTIMA GLOSA)",
    "FECHA DE RESPUESTA GLOSA TOTAL  ( ULTIMA RESPUESTA )",
    "FECHA DE OBJECCION GLOSA INICIAL ( LA ULTIMA REGISTRADA EN DGH",
    "CODIGO DE GLOSA ",
    "TIPO GLOSA \nADM-MIX-MED",
    "TIPIFICACION",
    "OBSERVACION  GLOSA INICIAL  ",
    "SERVICO",
    "MOTIVO GLOSA   CONCATENADO ( R + S )",
    "VALOR DE LA GLOSA INICIAL ",
    "VALOR ACEPTADO EN TRAMITE INICIAL ",
    "RESPUESTA GLOSA  INICIAL  ",
    "FECHA DE RESPUESTA GLOSA INICILA ENTIDAD",
    "FECHA RATIFICACION ( LA ULTIMA )",
    "VALOR TOTAL GLOSA  RATIFICACION",
    "VALOR TOTAL ACEPTADA EN RATIFICACION",
    "ABOGADO ASIGNADO (ACTUALIZADO)",
    "OBSERBACION  DE NOTA CREDITO TOTALES",
    "VALOR TOTALES  NC",
    "CONCEPTO DE NOTA DEBITO TOTALES ",
    "VALOR TOTALES  ND",
]


def _renglon(
    n, factura, observacion, servicio, valor, abogado="ABOGADO UNO", nc_obs="#N/A", nc_val=0
):
    f = datetime(2026, 5, 1)
    return [
        n,
        "800130907",
        factura,
        f,
        f,
        f,
        f,
        500000,
        500000,
        "GLOSA",
        "NO",
        None,
        None,
        f,
        "TA0201",
        "ADM",
        "TARIFAS",
        observacion,
        servicio,
        f"{observacion} {servicio}",  # T = R + S, como en la hoja real
        valor,
        0,
        "NO SE ACEPTA",
        f,
        "#N/A",
        "#N/A",
        0,
        abogado,
        nc_obs,
        nc_val,
        "ND",
        "ND",
    ]


def _hoja(*renglones) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "HOJA DE TRABAJO"
    for _ in range(4):  # el encabezado va en la fila 5, como en la real
        ws.append([None])
    ws.append(TITULOS_22_10)
    for r in renglones:
        ws.append(r)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _lineas(*renglones):
    entrada = armador.preparar_un_archivo(_hoja(*renglones), armador.Encabezado())
    assert entrada.forma == armador.FORMA_HOJA_DE_TRABAJO
    return entrada.resultado.acta.lineas


class TestLoQueSePerdia:
    def test_la_descripcion_sale_del_motivo_concatenado(self):
        (linea,) = _lineas(_renglon(1, "HUS0000100001", "SE GLOSA TARIFA", "HEMOGRAMA", 4500))
        assert linea.descripcion == "SE GLOSA TARIFA HEMOGRAMA"

    def test_el_motivo_propio_sigue_mandando_si_la_hoja_lo_trae(self):
        """Una hoja con «MOTIVO GLOSA» y la concatenada: manda «MOTIVO GLOSA»,
        como antes (el alias nuevo va al final de la lista)."""
        indice = armador._indice_columnas(
            ("FACTURA", "VALOR GLOSA INICIAL", "MOTIVO GLOSA", "MOTIVO GLOSA CONCATENADO ( R + S )")
        )
        assert indice["motivo"] == 2

    def test_se_leen_el_servicio_y_la_nota_credito_de_la_factura(self):
        indice = armador._indice_columnas(tuple(TITULOS_22_10))
        letras = {campo: get_column_letter(i + 1) for campo, i in indice.items()}
        assert letras["motivo"] == "T"
        assert letras["servicio"] == "S"
        assert letras["nota_credito_previa"] == "AC"
        assert letras["valor_nc_previa"] == "AD"
        # Lo que ya se leía sigue igual.
        assert letras["factura"] == "C"
        assert letras["valor_objetado"] == "U"
        assert letras["abogado"] == "AB"

    def test_la_nota_credito_de_la_factura_llega_a_sus_renglones(self):
        lineas = _lineas(
            _renglon(
                1, "HUS0000100001", "OBS A", "SERV A", 1000, nc_obs="NC 123 TARIFAS", nc_val=9000
            ),
            _renglon(
                2, "HUS0000100001", "OBS B", "SERV B", 2000, nc_obs="NC 123 TARIFAS", nc_val=9000
            ),
            _renglon(3, "HUS0000100002", "OBS C", "SERV C", 3000),
        )
        assert [x.valor_nc_previa for x in lineas] == [9000, 9000, 0]
        assert lineas[0].nota_credito_previa == "NC 123 TARIFAS"
        assert lineas[2].nota_credito_previa == ""


class TestUnErrorDeExcelNoEsUnDato:
    def test_el_abogado_na_queda_vacio(self):
        (linea,) = _lineas(_renglon(1, "HUS0000100001", "OBS", "SERV", 1000, abogado="#N/A"))
        assert linea.abogado == ""

    def test_la_nota_credito_na_no_se_muestra(self):
        (linea,) = _lineas(_renglon(1, "HUS0000100001", "OBS", "SERV", 1000, nc_obs="#N/A"))
        assert linea.nota_credito_previa == ""

    def test_otros_errores_de_excel_tampoco(self):
        for error in ("#REF!", "#VALUE!", "#DIV/0!", "#NAME?"):
            (linea,) = _lineas(_renglon(1, "HUS0000100001", "OBS", "SERV", 1000, abogado=error))
            assert linea.abogado == "", error

    def test_la_plata_no_cambia(self):
        lineas = _lineas(
            _renglon(1, "HUS0000100001", "OBS", "SERV", 4500),
            _renglon(2, "HUS0000100002", "OBS", "SERV", 13500),
        )
        assert sum(x.glosa_inicial for x in lineas) == 18000
