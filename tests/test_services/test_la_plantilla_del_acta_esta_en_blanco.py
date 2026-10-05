"""La plantilla del acta SINAC no puede traer datos de ninguna mesa.

CASO REAL (05-10-2026). `plantillas/ACTA_SINAC_modelo.xlsm` —el «formato
oficial en blanco» sobre el que el motor escribe cada acta— era en realidad
la copia de un acta trabajada. Traía 45.658 celdas de otras entidades:

  · en la hoja ACTA, una nota del acta N° 710 de la Secretaría de Salud de
    Santander (celda R1) y, en 173 renglones de la tabla, fechas de
    radicación, fechas de objeción y respuestas de glosa de otra mesa. Esos
    renglones se le pegaban a las facturas del acta nueva: la primera factura
    de TODA acta generada salía con una respuesta que no era suya;
  · en Hoja1, Hoja2 y Hoja3, las líneas de otra acta (Seguros del Estado,
    el Dispensario);
  · en GLOSAS, TRAMITES y NOTAS —hojas OCULTAS— los exportes del DGH y las
    notas crédito del Dispensario.

Toda acta que el motor entregaba a una EPS llevaba esos datos adentro.

Se limpiaron los VALORES dejando la estructura (encabezados, fórmulas,
formatos, celdas combinadas, nombres definidos y macros). Esta prueba no
deja volver a subir una plantilla sucia: si alguien la reemplaza por la copia
de un acta real, el gate local se pone en ROJO.
"""

from __future__ import annotations

import re
import zipfile
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from app.services import acta_conciliacion_armar as armador

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_modelo.xlsm"

pytestmark = pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")

# Desde qué fila empiezan los datos en cada hoja de apoyo (antes van los
# encabezados, que sí se conservan).
DATOS_DESDE = {"Hoja1": 1, "Hoja2": 1, "Hoja3": 1, "GLOSAS": 4, "TRAMITES": 4, "NOTAS": 3}

UNA_FACTURA = re.compile(r"HUS0*\d{5,}")


def _libro():
    return openpyxl.load_workbook(MODELO, keep_vba=True)


def _constantes(ws, desde_fila: int, hasta_fila: int) -> list[str]:
    """Las celdas con un valor escrito (no fórmula) en ese tramo de filas."""
    salida = []
    for fila in ws.iter_rows(min_row=desde_fila, max_row=hasta_fila):
        for celda in fila:
            v = celda.value
            if v in (None, "") or (isinstance(v, str) and v.startswith("=")):
                continue
            salida.append(f"{celda.coordinate}={str(v)[:40]}")
    return salida


def test_la_tabla_del_acta_no_trae_renglones_de_otra_mesa():
    ws = _libro()["ACTA"]
    fila_enc, columnas = armador._fila_encabezado_tabla(ws)
    assert fila_enc and "factura" in columnas, "la plantilla perdió la tabla del acta"
    fin = armador._fin_de_la_banda_de_datos(ws, fila_enc)
    sobrantes = _constantes(ws, fila_enc + 1, fin)
    assert not sobrantes, f"la tabla trae datos de otra mesa: {sobrantes[:5]}"


def test_no_trae_la_nota_suelta_de_otra_acta_encima_del_titulo():
    ws = _libro()["ACTA"]
    assert ws["R1"].value in (None, ""), f"R1 trae: {str(ws['R1'].value)[:80]}"


@pytest.mark.parametrize("hoja", sorted(DATOS_DESDE))
def test_las_hojas_de_apoyo_solo_traen_su_encabezado(hoja):
    wb = _libro()
    ws = wb[hoja]
    sobrantes = _constantes(ws, DATOS_DESDE[hoja], ws.max_row)
    assert not sobrantes, f"{hoja} trae datos de otra mesa: {sobrantes[:5]}"


def test_ninguna_hoja_trae_un_numero_de_factura():
    """El guardián general: cualquier HUS con número es dato de una mesa."""
    wb = openpyxl.load_workbook(MODELO, read_only=True)
    try:
        for ws in wb.worksheets:
            for fila in ws.iter_rows(values_only=True):
                for v in fila:
                    if isinstance(v, str) and UNA_FACTURA.search(v):
                        pytest.fail(f"La hoja {ws.title} trae la factura «{v[:40]}»")
    finally:
        wb.close()


def test_la_limpieza_no_se_llevo_la_estructura():
    """Los encabezados de las hojas ocultas, las fórmulas de apoyo y las
    macros siguen ahí: el acta tiene que seguir funcionando en Excel."""
    wb = _libro()
    assert wb["GLOSAS"]["G3"].value == "FACTURA"
    assert wb["TRAMITES"]["P3"].value == "FACTURA"
    assert wb["TRAMITES"]["Q4"].value == "=P4&AE4&AC4"
    assert wb["NOTAS"]["A2"].value == "FacturaN"
    assert wb["GLOSAS"].sheet_state == "hidden"
    with zipfile.ZipFile(MODELO) as z:
        assert "xl/vbaProject.bin" in z.namelist(), "se perdieron las macros"


def test_un_acta_armada_sobre_la_plantilla_sale_sin_datos_ajenos():
    """De punta a punta: la primera factura del acta nueva ya no hereda la
    fecha ni la respuesta de otra mesa (antes salía con «ESE HUS NO ACEPTA
    GLOSA POR MAYOR VALOR COBRADO EN CONSULTA…» del 11-09-2025)."""
    fila = {
        "fila_excel": 2,
        "prefijo": "HUS",
        "factura": "HUS0000515888",
        "radicado": None,
        "numero_acta": None,
        "fecha_atencion": None,
        "fecha_radicacion": None,
        "valor_factura": 555100,
        "cod_glosa": "CO0801",
        "motivo": "SERVICIO NO SE ENCUENTRA EN EL ACUERDO DE VOLUNTADES",
        "valor_objetado": 25100,
        "servicio": None,
        "respuesta_ips": None,
        "respuesta_auditor": None,
    }
    enc = armador.Encabezado(razon_social="S.O.S.", numero_acta="PRUEBA")
    resultado = armador.armar(["515888"], [fila], enc)
    libro = armador.escribir_en_modelo(resultado, MODELO.read_bytes(), enc)
    ws = openpyxl.load_workbook(BytesIO(libro), keep_vba=True)["ACTA"]
    assert ws["E12"].value == "HUS0000515888"
    for col in ("AA", "AB", "AC"):
        assert ws[f"{col}12"].value in (None, ""), f"{col}12 trae un dato ajeno"
