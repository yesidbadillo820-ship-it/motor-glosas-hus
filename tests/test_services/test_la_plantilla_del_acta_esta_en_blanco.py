"""La plantilla del acta SINAC no puede traer datos de ninguna mesa.

CASO REAL (05-10-2026). La plantilla vieja (`ACTA_SINAC_modelo.xlsm`) —el
«formato oficial en blanco» sobre el que el motor escribe cada acta— era en
realidad la copia de un acta trabajada. Traía 45.658 celdas de otras
entidades: una nota del acta N° 710 de la Secretaría de Salud de Santander,
173 renglones de la tabla con fechas y respuestas de otra mesa (la primera
factura de TODA acta generada salía con una respuesta que no era suya), y
hojas ocultas con exportes del DGH y notas crédito del Dispensario.

DESDE EL 06-10-2026 la plantilla es `ACTA_SINAC_2026.xlsx`: el
MODELO_ACTA_2026 que pasó Yesid, en .xlsx («que no sea en xlsm sino en
xlsx»). Llegó con un renglón de ejemplo (10.000 / 1.000 / 9.000), un «º»
suelto en el pie y sin hojas de apoyo. Se le quitaron los valores de ejemplo
y se dejó todo lo demás: logos, fórmulas, formatos, celdas combinadas y área
de impresión.

Esta prueba no deja volver a subir una plantilla sucia: si alguien la
reemplaza por la copia de un acta real, el gate local se pone en ROJO.
"""

from __future__ import annotations

import re
import zipfile
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from app.services import acta_conciliacion_armar as armador

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"

pytestmark = pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")

UNA_FACTURA = re.compile(r"HUS0*\d{5,}")

# Las 21 columnas de la tabla del acta N° 868 (COLMENA ARL), en su orden.
COLUMNAS_2026 = (
    "ITEM",
    "RADICADO",
    "NUMERO FACTURA",
    "FECHA FACTURA",
    "TIPO DE GLOSA",
    "TIPIFICACION",
    "COD GLOSA",
    "DESCRIPCION GLOSA",
    "VALOR FACTURA",
    "VALOR GLOSA INICIAL",
    "VALOR PENDIENTE POR CONCILIAR",
    "VALOR ACEPTA IPS",
    "VALOR LEVANTA",
    "VALOR RATIFICADO",
    "DESCRIPCION DE CONCILIACION",
    "OBSERVACION NOTA CREDITO",
    "ABOGADO ASIGNADO",
    "VALOR ACEPTADO EN GLOSA INICIAL",
    "CENTRO DE COSTO",
    "CUENTA CONTABLE",
    "VALOR REFACTURAR",
)


def _libro():
    return openpyxl.load_workbook(MODELO)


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
    """Ni de otra mesa ni el renglón de ejemplo del modelo (10.000 / 1.000 /
    9.000): solo queda la fórmula del ratificado."""
    ws = _libro()["ACTA"]
    fila_enc, columnas = armador._fila_encabezado_tabla(ws)
    assert fila_enc and "factura" in columnas, "la plantilla perdió la tabla del acta"
    fin = armador._fin_de_la_banda_de_datos(ws, fila_enc)
    sobrantes = _constantes(ws, fila_enc + 1, fin)
    assert not sobrantes, f"la tabla trae datos de otra mesa: {sobrantes[:5]}"


def test_no_trae_la_nota_suelta_de_otra_acta_encima_del_titulo():
    ws = _libro()["ACTA"]
    assert ws["R1"].value in (None, ""), f"R1 trae: {str(ws['R1'].value)[:80]}"


def test_no_trae_hojas_de_apoyo_ni_ocultas():
    """Las hojas ocultas eran las que se llevaban datos de otras mesas sin
    que nadie las viera. El modelo 2026 no las necesita."""
    wb = _libro()
    assert wb.sheetnames == ["ACTA"]


def test_el_pie_no_trae_caracteres_sueltos():
    """El modelo traía un «º» en L34, entre las firmas."""
    ws = _libro()["ACTA"]
    sueltos = [c for c in _constantes(ws, 18, ws.max_row) if len(c.split("=", 1)[1].strip()) < 3]
    assert not sueltos, sueltos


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


def test_es_xlsx_sin_macros_y_con_sus_logos():
    with zipfile.ZipFile(MODELO) as z:
        nombres = z.namelist()
    assert "xl/vbaProject.bin" not in nombres, "la plantilla volvió a traer macros"
    assert sum(1 for n in nombres if n.startswith("xl/media/")) == 2, "se perdieron los logos"


def test_la_limpieza_no_se_llevo_la_estructura():
    """Lo que hace que el acta funcione en Excel sigue ahí: las 21 columnas
    del acta N° 868, la fórmula del ratificado (P = M − N − O), la fila TOTAL
    y el área de impresión."""
    ws = _libro()["ACTA"]
    titulos = [armador._sin_tildes(c.value) for c in ws[11] if c.value not in (None, "")]
    assert len(titulos) == len(COLUMNAS_2026)
    for titulo, esperado in zip(titulos, COLUMNAS_2026):
        assert re.sub(r"\s+", " ", titulo).startswith(esperado), (titulo, esperado)
    assert ws["P12"].value == "=M12-N12-O12"
    assert armador._sin_tildes(ws["I13"].value).startswith("TOTAL")
    assert "$B$2:$X$" in str(ws.print_area)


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
    ws = openpyxl.load_workbook(BytesIO(libro))["ACTA"]
    assert ws["E12"].value == "HUS0000515888"
    for col in ("Q", "R", "S", "T", "U", "V", "W", "X", "Y", "AA"):
        assert ws[f"{col}12"].value in (None, "", 0), f"{col}12 trae un dato ajeno"
