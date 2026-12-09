"""Pruebas del verificador de cargue de SIIFA.

Lo que se cuida acá es que la hoja de verificación diga la verdad: que el
bot haya contestado OK no prueba nada en una conciliación —lo que vale es
lo que SIIFA tiene guardado—. Y sobre todo la FECHA: una respuesta que
quedó registrada con la fecha corrida es una respuesta que la EPS puede
alegar como dada fuera del término.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import siifa_verificar_cargue as ver  # noqa: E402


def _excel_cargado(tmp_path: Path, filas: list[dict]) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "RESPUESTAS"
    cols = [
        "ID_SEGUIMIENTO_FACTURA_GLOSA",
        "NUMERO_FACTURA",
        "CODIGO_GLOSA",
        "VALOR_GLOSA",
        "CODIGO_RESPUESTA",
        "FECHA_RESPUESTA",
        "OBSERVACION_RESPUESTA",
    ]
    ws.append(cols)
    for f in filas:
        ws.append([f.get(c) for c in cols])
    ruta = tmp_path / "respuestas_GLOSAS.xlsx"
    wb.save(ruta)
    return ruta


def _cargada(ident=15110544, factura="HUS454747", codigo="RE9602", fecha="2026-05-11"):
    return {
        "ID_SEGUIMIENTO_FACTURA_GLOSA": ident,
        "NUMERO_FACTURA": factura,
        "CODIGO_GLOSA": "TA0801",
        "VALOR_GLOSA": 22200,
        "CODIGO_RESPUESTA": codigo,
        "FECHA_RESPUESTA": fecha,
        "OBSERVACION_RESPUESTA": "ESE HUS NO ACEPTA...",
    }


def _en_siifa(codigo="RE9602", fecha="2026-05-11T00:00:00", tiene="SI"):
    return {
        "tiene_respuesta": tiene,
        "codigo_respuesta": codigo,
        "fecha_respuesta": fecha,
        "observacion_respuesta": "ESE HUS NO ACEPTA...",
    }


def test_lo_que_quedo_igual_sale_como_registrada():
    fila = ver.comparar(
        {
            "id": 1,
            "factura": "HUS454747",
            "codigo_glosa": "TA0801",
            "valor_glosa": 22200,
            "codigo": "RE9602",
            "fecha": "2026-05-11",
        },
        _en_siifa(),
    )

    assert fila["RESULTADO"] == ver.REGISTRADA
    assert fila["DIFERENCIAS"] == ""


def test_una_glosa_que_sigue_sin_respuesta_se_marca_para_volver_a_subir():
    fila = ver.comparar(
        {
            "id": 1,
            "factura": "HUS454747",
            "codigo_glosa": "TA0801",
            "valor_glosa": 22200,
            "codigo": "RE9602",
            "fecha": "2026-05-11",
        },
        _en_siifa(tiene="NO", codigo="", fecha=""),
    )

    assert fila["RESULTADO"] == ver.SIN_RESPUESTA
    assert "volver a subirla" in fila["DIFERENCIAS"]


def test_si_la_fecha_quedo_corrida_se_avisa_del_termino():
    """El riesgo concreto: que la EPS alegue respuesta fuera de término."""
    fila = ver.comparar(
        {
            "id": 1,
            "factura": "HUS454747",
            "codigo_glosa": "TA0801",
            "valor_glosa": 22200,
            "codigo": "RE9602",
            "fecha": "2026-05-11",
        },
        _en_siifa(fecha="2026-08-03T00:00:00"),
    )

    assert fila["RESULTADO"] == ver.CON_DIFERENCIAS
    assert "2026-08-03" in fila["DIFERENCIAS"]
    assert "término" in fila["DIFERENCIAS"]


def test_si_el_codigo_quedo_distinto_tambien_se_avisa():
    fila = ver.comparar(
        {
            "id": 1,
            "factura": "HUS454747",
            "codigo_glosa": "TA0801",
            "valor_glosa": 22200,
            "codigo": "RE9602",
            "fecha": "2026-05-11",
        },
        _en_siifa(codigo="RE9901"),
    )

    assert fila["RESULTADO"] == ver.CON_DIFERENCIAS
    assert "RE9901" in fila["DIFERENCIAS"]


def test_una_glosa_que_siifa_no_devuelve_no_se_da_por_buena():
    fila = ver.comparar(
        {
            "id": 99,
            "factura": "HUS454747",
            "codigo_glosa": "TA0801",
            "valor_glosa": 22200,
            "codigo": "RE9602",
            "fecha": "2026-05-11",
        },
        None,
    )

    assert fila["RESULTADO"] == ver.NO_ESTA


def test_se_lee_el_mismo_excel_que_uso_el_bot_de_cargue(tmp_path):
    ruta = _excel_cargado(tmp_path, [_cargada(), _cargada(ident=15110545)])

    cargado = ver.leer_cargado(ruta)

    assert [c["id"] for c in cargado] == [15110544, 15110545]
    assert cargado[0]["fecha"] == "2026-05-11"
    assert cargado[0]["codigo"] == "RE9602"


def test_con_el_reporte_del_cargue_solo_se_verifica_lo_que_dio_ok(tmp_path):
    reporte = tmp_path / "reporte.csv"
    reporte.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\n"
        "15110544,HUS454747,OK,,2026-08-03T16:43:43\n"
        "15110545,HUS454747,ERROR,se cayo la conexion,2026-08-03T16:43:44\n",
        encoding="utf-8",
    )

    assert ver.ids_del_reporte(reporte) == {15110544}


def test_lo_que_venia_cargado_de_una_corrida_anterior_tambien_se_verifica(tmp_path):
    """El caso real: el reporte del cargue del ISABU del 07-12-2026.

    La glosa del piloto quedó como YA_OK_PREVIO, porque el cargue completo la
    saltó. Está en SIIFA igual que las demás, y sin esto quedaba sin comprobar y
    sin su constancia.
    """
    reporte = tmp_path / "glosas_cargue.csv"
    reporte.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\n"
        "25891143,ISFE7127226,YA_OK_PREVIO,saltada por --saltar-csv,2026-12-07T10:09:08\n"
        "32914366,ISFE7186289,OK,,2026-12-07T10:09:08\n",
        encoding="utf-8",
    )

    assert ver.ids_del_reporte(reporte) == {25891143, 32914366}


def test_lo_que_siifa_ya_tenia_respondido_es_justo_lo_que_hay_que_verificar(tmp_path):
    """SIIFA rechazó la respuesta porque el seguimiento ya tenía una. Puede ser
    la del bot (entró y SIIFA contestó tarde) o la de alguien más. La hoja de
    verificación lo dice: compara el código y la fecha con lo que se mandó.

    Va con el estado nuevo y con el renglón viejo, que quedaba como ERROR.
    """
    rechazo = (
        "HTTP 400: Errores de validación — [{'field': 'IdSeguimientoFacturaGlosa', 'error': "
        "'El seguimiento de factura con glosa especificado ya tiene un registro previo de "
        "respuesta y no se puede modificar.'}]"
    )
    reporte = tmp_path / "reporte.csv"
    reporte.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\n"
        "15110544,HUS454747,OK,,2026-12-07T11:06:00\n"
        f'26718769,ISFE7178792,YA_TENIA_RESPUESTA,"{rechazo}",2026-12-07T11:12:00\n'
        f'26718770,ISFE7178792,ERROR,"{rechazo}",2026-12-07T11:06:01\n'
        "26718771,ISFE7178792,ERROR,HTTP 0: se cayo la conexion,2026-12-07T11:06:02\n",
        encoding="utf-8",
    )

    assert ver.ids_del_reporte(reporte) == {15110544, 26718769, 26718770}
    # Y se pueden pedir solo esas, para no consultar otra vez todo el cargue.
    assert ver.ids_del_reporte(reporte, solo_ya_tenian=True) == {26718769, 26718770}


def test_pedir_solo_las_que_ya_tenian_respuesta_exige_el_reporte(tmp_path, monkeypatch):
    """Sin el reporte no se sabe cuáles rechazó SIIFA: se dice, y no se consulta nada."""
    excel = _excel_cargado(tmp_path, [_cargada()])
    salida = tmp_path / "verificacion.xlsx"
    orden = ["siifa_verificar_cargue.py", "--excel", str(excel), "--salida", str(salida)]
    monkeypatch.setattr(sys, "argv", [*orden, "--solo-ya-tenian"])
    monkeypatch.setattr(ver, "SiifaClient", lambda: pytest.fail("no debió llegar a SIIFA"))

    with pytest.raises(SystemExit, match="necesita --reporte"):
        ver.main()

    assert not salida.exists()


def test_si_la_respuesta_que_quedo_es_de_otro_la_hoja_lo_muestra():
    """La que SIIFA ya tenía resultó ser de alguien más: otro código y otra fecha."""
    fila = ver.comparar(
        {
            "id": 26718769,
            "factura": "ISFE7178792",
            "codigo_glosa": "FA0203",
            "valor_glosa": 122300,
            "codigo": "RE9901",
            "fecha": "2026-09-03",
        },
        _en_siifa(codigo="RE9702", fecha="2026-12-01T00:00:00"),
    )

    assert fila["RESULTADO"] == ver.CON_DIFERENCIAS
    assert "RE9702" in fila["DIFERENCIAS"]


def test_la_hoja_pinta_de_rojo_lo_que_no_quedo(tmp_path):
    """El auditor tiene que ver de un vistazo qué falta por volver a subir."""
    filas = [
        ver.comparar(
            {
                "id": 1,
                "factura": "HUS454747",
                "codigo_glosa": "TA0801",
                "valor_glosa": 22200,
                "codigo": "RE9602",
                "fecha": "2026-05-11",
            },
            _en_siifa(),
        ),
        ver.comparar(
            {
                "id": 2,
                "factura": "HUS454747",
                "codigo_glosa": "TA0801",
                "valor_glosa": 22200,
                "codigo": "RE9602",
                "fecha": "2026-05-11",
            },
            _en_siifa(tiene="NO"),
        ),
    ]
    salida = tmp_path / "verificacion.xlsx"

    ver.escribir(filas, salida)

    ws = load_workbook(salida).active
    col = [c.value for c in ws[1]].index("RESULTADO") + 1
    assert ws.cell(row=2, column=col).value == ver.REGISTRADA
    assert ws.cell(row=3, column=col).value == ver.SIN_RESPUESTA
    assert (
        ws.cell(row=2, column=col).fill.fgColor.rgb != ws.cell(row=3, column=col).fill.fgColor.rgb
    )


def test_la_constancia_sale_una_por_factura(tmp_path):
    """Es lo que reemplaza al pantallazo: se anexa a los soportes."""
    import pytest

    pytest.importorskip("reportlab")

    filas = [
        ver.comparar(
            {
                "id": i,
                "factura": factura,
                "codigo_glosa": "TA0801",
                "valor_glosa": 22200,
                "codigo": "RE9602",
                "fecha": "2026-05-11",
            },
            _en_siifa(),
        )
        for i, factura in ((1, "HUS454747"), (2, "HUS454747"), (3, "HUS497119"))
    ]
    carpeta = tmp_path / "EVIDENCIAS"

    hechas = ver.constancias(filas, carpeta, "03/08/2026 17:00")

    assert hechas == 2
    assert (carpeta / "CONSTANCIA_SIIFA_HUS_HUS454747.pdf").is_file()
    assert (carpeta / "CONSTANCIA_SIIFA_HUS_HUS497119.pdf").is_file()


@pytest.mark.parametrize(
    "valor, esperado",
    [
        (1479360, "$1.479.360"),
        ("1.479.360", "$1.479.360"),  # como viene de un Excel con formato
        ("$ 1.479.360", "$1.479.360"),
        (22200.0, "$22.200"),
        (None, ""),
    ],
)
def test_el_valor_de_la_constancia_se_lee_venga_como_venga(valor, esperado):
    """La constancia se anexa a soportes: el valor no puede salir mal.

    Se lee con a_entero, el único lector de pesos del repo. Leerlo aparte es
    justo lo que produjo cifras multiplicadas por cien en otros módulos.
    """
    assert ver._pesos(valor) == esperado
