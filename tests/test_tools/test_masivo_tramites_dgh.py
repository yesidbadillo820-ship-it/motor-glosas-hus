"""MASIVO de trámites para el Ing. de DGH con una sola respuesta (28-10-2026, CLINICA CHICAMOCHA).

Con un export de SEGUIMIENTO armado a propósito (34 columnas, como el de DGH):
el archivo sale como el de COOSALUD (CO-26), con las 34 columnas intactas, las
cuatro del cargue llenas, RE9901 y 0, la causal de cada concepto en la
observación, las anuladas fuera y máximo 400 facturas por archivo (CO-27).
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import masivo_tramites_dgh as m  # noqa: E402

COLUMNAS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "Referencia",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Saldo",
    "UsuarioConfirmacion.Descripcion",
    "UsuarioConfirmacion.Nombre",
    "UsuarioCreacion.Descripcion",
    "UsuarioCreacion.Nombre",
    "FacturaCartera.PlanBeneficio.CodigoNombrePlanBeneficios",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.CodigoEntidad",
    "FacturaCartera.Factura",
    "FechaDocumento",
    "Consecutivo",
    "Observaciones",
    "EstadoActual",
    "FacturaCartera.Valor",
    "FacturaCartera.Fecha",
    "FacturaCartera.Tercero.Documento",
    "FacturaCartera.Tercero.NombreCompletoAN",
    "FechaObjecion",
    "ConceptoObjecion.Codigo",
    "Oid",
    "ConceptoObjecion.Nombre",
    "ValorObjecion",
    "FacturaCartera.Tercero.NombreCompletoNA",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]
NOMBRE_TA = (
    "Los cargos por apoyo diagnóstico que vienen relacionados o justificados en los "
    "soportes de cobro presentan diferencias con los valores pactados o establecidos por la norma"
)


def _renglon(factura: str, oid: int, valor: float, estado: str = "Confirmado") -> list:
    fila = dict.fromkeys(COLUMNAS)
    fila.update(
        {
            "EstadoCxCObjecion": "Glosa_Inicial",
            "TipoObjecionTramite": "Administrativo",
            "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad": "CLINICA PRUEBA",
            "FacturaCartera.Factura": factura,
            "FechaDocumento": datetime(2026, 10, 1, 11, 52, 26),
            "Consecutivo": 196756,
            "EstadoActual": estado,
            "FechaObjecion": datetime(2026, 10, 1),
            "Oid": 637422,
            "ValorObjecion": 0,
            "ListadoConceptos.ConceptoObjecion.Codigo": "TA0801",
            "ListadoConceptos.Oid": oid,
            "ListadoConceptos.ConceptoObjecion.Nombre": NOMBRE_TA,
            "ListadoConceptos.ServicioProductoFactura.Codigo": "911116",
            "ListadoConceptos.ValorObjecion": valor,
            "ListadoConceptos.Observaciones": "Concepto de la Glosa: se glosa la diferencia_x000d_\nde tarifa.",
        }
    )
    return [fila[c] for c in COLUMNAS]


def _export(tmp_path: Path, renglones: list[list], columnas: list[str] = COLUMNAS) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = m.HOJA
    ws.append(columnas)
    for r in renglones:
        ws.append(r)
    ruta = tmp_path / "export.xlsx"
    wb.save(ruta)
    return ruta


def _correr(tmp_path: Path, renglones: list[list], *extra: str) -> tuple[int, Path]:
    salida = tmp_path / "salida"
    codigo = m.main(
        [
            "--export",
            str(_export(tmp_path, renglones)),
            "--entidad",
            "Clinica Prueba",
            "--fecha-cargue",
            "02/10/2026",
            "--salida",
            str(salida),
            *extra,
        ]
    )
    return codigo, salida


def _leer(ruta: Path) -> tuple[str, list, list[tuple]]:
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    hoja = wb.sheetnames[0]
    filas = list(wb[hoja].iter_rows(values_only=True))
    wb.close()
    return hoja, list(filas[0]), filas[1:]


def test_sale_como_el_masivo_de_coosalud(tmp_path):
    renglones = [
        _renglon("HUS0000461709", 1562429, 208728),
        _renglon("HUS0000461709", 1562430, 0.98),
    ]
    codigo, salida = _correr(tmp_path, renglones)
    assert codigo == 0
    hoja, cabeza, filas = _leer(salida / "MASIVO CLINICA PRUEBA 02102026.xlsx")
    assert hoja == "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    assert cabeza == COLUMNAS + [
        "FECHA DE CARGUE ",
        "CODIGO RESPUESTA ",
        "VALOR ACEPTADO",
        "OBSERVACION",
    ]
    assert len(filas) == 2
    for leida, original in zip(filas, renglones):
        assert list(leida[:34]) == original
        assert leida[34] == datetime(2026, 10, 2)
        assert leida[35:37] == ("RE9901", 0)
        assert leida[37] == "ESE HUS NO ACEPTA GLOSA TA0801 - " + NOMBRE_TA.upper()


def test_la_fecha_del_cargue_se_ve_dia_mes_ano(tmp_path):
    _, salida = _correr(tmp_path, [_renglon("HUS1", 1, 100)])
    ws = openpyxl.load_workbook(salida / "MASIVO CLINICA PRUEBA 02102026.xlsx").active
    assert ws.cell(row=2, column=35).number_format == "DD/MM/YYYY"


def test_la_anulada_no_va_y_queda_en_el_revisar(tmp_path):
    renglones = [_renglon("HUS1", 1, 100), _renglon("HUS2", 2, 50, estado="Anulado")]
    codigo, salida = _correr(tmp_path, renglones)
    assert codigo == 0
    _, _, filas = _leer(salida / "MASIVO CLINICA PRUEBA 02102026.xlsx")
    assert [f[27] for f in filas] == [1]
    _, cabeza, fuera = _leer(salida / "MASIVO CLINICA PRUEBA 02102026 - REVISAR (no se sube).xlsx")
    assert cabeza == m.COLS_REVISAR
    assert fuera == [("HUS2", 2, "TA0801", 50, "Objeción anulada en DGH")]


def test_sin_anuladas_no_hay_revisar(tmp_path):
    _, salida = _correr(tmp_path, [_renglon("HUS1", 1, 100)])
    assert not list(salida.glob("*REVISAR*"))


def test_cuatrocientas_facturas_por_archivo_sin_partir_ninguna():
    por_factura = {f"HUS{n}": [[n]] for n in range(401)}
    grupos = m.lotes(list(por_factura))
    assert [len(g) for g in grupos] == [400, 1]
    assert grupos[0][0] == "HUS0" and grupos[1] == ["HUS400"]


def test_con_mas_de_400_facturas_salen_lotes(tmp_path):
    renglones = [_renglon(f"HUS{n}", n, 10) for n in range(401)]
    renglones.append(_renglon("HUS0", 9999, 5))  # otro concepto de la primera factura
    codigo, salida = _correr(tmp_path, renglones)
    assert codigo == 0
    _, _, uno = _leer(salida / "MASIVO CLINICA PRUEBA 02102026 LOTE 01.xlsx")
    _, _, dos = _leer(salida / "MASIVO CLINICA PRUEBA 02102026 LOTE 02.xlsx")
    assert len({f[11] for f in uno}) == 400 and len(uno) == 401
    assert [f[11] for f in dos] == ["HUS400"]


def test_el_export_de_recepcion_no_sirve(tmp_path):
    columnas = [c for c in COLUMNAS if c != "ListadoConceptos.Oid"]
    ruta = _export(tmp_path, [], columnas)
    with pytest.raises(ValueError, match="RECEPCIÓN"):
        m.leer_export(ruta)


def test_un_masivo_ya_armado_no_se_vuelve_a_armar(tmp_path):
    ruta = _export(tmp_path, [], COLUMNAS + ["FECHA DE CARGUE ", "CODIGO RESPUESTA "])
    with pytest.raises(ValueError, match="ya trae las columnas del cargue"):
        m.leer_export(ruta)


def test_un_codigo_que_acepta_plata_no_se_deja():
    with pytest.raises(ValueError, match="acepta plata"):
        m.armar(COLUMNAS, [], date(2026, 10, 2), "RE9801", m.TEXTO_POR_DEFECTO)


def test_el_correo_para_el_ingeniero(tmp_path):
    _, salida = _correr(tmp_path, [_renglon("HUS1", 1, 1000.5), _renglon("HUS1", 2, 2000)])
    texto = (salida / "MASIVO CLINICA PRUEBA 02102026 - CORREO ING NELSON.txt").read_text(
        encoding="utf-8"
    )
    assert "Asunto: Cargue masivo trámite de objeciones - CLINICA PRUEBA" in texto
    assert "Buen día Ing. Nelson" in texto
    assert "1 facturas, 2 ítems, valor $3.000,50" in texto
    assert "Todas las glosas van con valor aceptado en 0." in texto
    assert "Quedo atento, gracias" in texto


def test_la_comprobacion_ve_una_celda_cambiada(tmp_path):
    renglones = [_renglon("HUS1", 1, 100)]
    filas = [r + [date(2026, 10, 2), "RE9901", 0, "X"] for r in renglones]
    ruta = tmp_path / "masivo.xlsx"
    m.escribir(ruta, m.HOJA, COLUMNAS, filas)
    assert m.comprobar(ruta, COLUMNAS, filas) == []
    otra = [list(f) for f in filas]
    otra[0][31] = 999
    assert any("cambiaron" in q for q in m.comprobar(ruta, COLUMNAS, otra))
