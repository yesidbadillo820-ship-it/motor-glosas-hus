"""«Objeciones DGH» avisa si el total no cuadra, las otras hojas y las celdas combinadas.

P-04 (06-10-2026): «¿Cada bot de OBJECIONES compara su total con el de la entidad?».
Ninguno lo hacía, y así pasó el descuadre de MUTUAL del 24-09: al archivo le faltaron
$357.700 y solo se supo sumando a mano.

P-19 (06-10-2026): cómo se lee el Excel de la entidad. Solo se lee una hoja; una factura
en celda combinada no entra; en EMSSANAR la pantalla no mostraba el «NO CUADRA» y un
segundo PDF de la misma factura se descartaba sin aviso.

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «E: de acuerdo con la propuesta de cada
una». P-04: «Sí, cada bot avisa si su total no cuadra (no cambia el archivo)». P-19:
«Que el bot lea todas las hojas y avise las celdas combinadas, solo avisando: no cambia
lo que entra sin que usted lo vea».

LO QUE HACE. Todo son avisos en la tarjeta del resultado. Ningún valor cambia y ningún
renglón entra o sale por esto (regla 5).
"""

from __future__ import annotations

import inspect
import io
import sys
from pathlib import Path

import openpyxl

from app.services import objeciones_dgh_service as svc

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import _cruce_dgh as cruce  # noqa: E402

FACTURA = "HUS0000548556"


def _libro(hojas: dict[str, list[list]], combinar: tuple[str, ...] = ()) -> bytes:
    wb = openpyxl.Workbook()
    primera = True
    for nombre, filas in hojas.items():
        ws = wb.active if primera else wb.create_sheet(nombre)
        ws.title = nombre
        primera = False
        for f in filas:
            ws.append(f)
    for rango in combinar:
        wb.worksheets[0].merge_cells(rango)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _dgh() -> bytes:
    return _libro(
        {
            "DGDATATABLE": [
                ["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                 "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                 "Vr_SERVICIO", "SALDO_FACT"],
                ["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", "", "", FACTURA, 1, 5800, 90000],
                ["903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", "903883", "", "", FACTURA,
                 1, 4700, 90000],
            ]
        }
    )  # fmt: skip


CAPITAL = ["FACTURA", "servicio", "Cantidad", "DescripcionGlosa", "OBSERVACION", "VALOR GLOSA"]
MUTUAL = ["Número de factura", "Tecnología", "Valor glosado", "Código de glosa", "Observacion"]


def _capital(valor: int = 5800) -> list:
    return [FACTURA, "CATETER-INTRAVENOSO-20", 1, "SO4201 - Ausencia de soporte", "sin soporte",
            valor]  # fmt: skip


# ─── P-04: el total ───────────────────────────────────────────────────────────


class TestElTotal:
    def test_si_cuadra_no_dice_nada(self):
        assert cruce.aviso_del_total(10_500, 10_500) == []

    def test_si_falta_lo_dice_con_la_cifra(self):
        (aviso,) = cruce.aviso_del_total(29_517_105, 29_159_405)
        assert aviso.startswith("El total NO CUADRA")
        assert "$29.517.105" in aviso and "$29.159.405" in aviso
        assert "Faltan $357.700" in aviso

    def test_si_sobra_tambien(self):
        (aviso,) = cruce.aviso_del_total(1_000, 1_500)
        assert "Sobran $500" in aviso

    def test_lo_que_quedo_fuera_a_la_vista_cuenta(self):
        """Los dobles de FAMISANAR y las ratificaciones de MUNDIAL no van en el
        archivo, pero se ven en «Para revisar»: con ellos cuadra."""
        assert cruce.aviso_del_total(10_000, 7_000, 3_000) == []
        (aviso,) = cruce.aviso_del_total(10_000, 6_000, 3_000)
        assert "$3.000 quedaron fuera" in aviso and "Faltan $1.000" in aviso


def test_la_pantalla_avisa_cuando_el_bot_junta_y_el_total_no_cuadra():
    """MUTUAL junta las dobles glosas de contrato (lote del 7-sep): el archivo queda
    por debajo de lo que trae MUTUAL, y la pantalla lo dice."""
    lote = _libro(
        {
            "GLOSAS": [
                MUTUAL,
                [FACTURA, "FMQ0113", 5800, "TA0201", "Tarifa"],
                [FACTURA, "FMQ0113", 3000, "TA0601", "Tarifa del contrato"],
            ]
        }
    )
    r = svc.procesar(lote, _dgh(), entidad_id="mutual", fecha="2026-12-09")
    total = [a for a in r.avisos if a.startswith("El total NO CUADRA")]
    assert len(total) == 1, r.avisos
    assert "Faltan $3.000" in total[0]
    assert r.valor_total == 5800  # el archivo no cambió por el aviso


def test_un_lote_que_cuadra_no_lleva_el_aviso():
    r = svc.procesar(
        _libro({"GLOSAS": [CAPITAL, _capital()]}), _dgh(), entidad_id="capital", fecha="2026-12-09"
    )
    assert not [a for a in r.avisos if "NO CUADRA" in a], r.avisos


def test_el_total_se_mide_con_lo_que_leyo_el_bot():
    """La suma de lo que trae la entidad sale del mismo sitio donde se avisa lo que no
    entra (el TOTAL del pie, la fila sin factura), antes de juntar o poner topes."""
    fuente = inspect.getsource(svc._avisar_omitidos)
    assert "_LO_QUE_TRAE_LA_ENTIDAD.set(suma)" in fuente
    procesar = inspect.getsource(svc.procesar)
    assert "cruce.aviso_del_total(" in procesar
    assert "_LO_QUE_TRAE_LA_ENTIDAD.reset(lectura)" in procesar


# ─── P-19: las hojas y las celdas combinadas ──────────────────────────────────


def test_otra_hoja_con_datos_se_avisa(tmp_path):
    ruta = tmp_path / "lote.xlsx"
    ruta.write_bytes(
        _libro(
            {
                "GLOSAS": [CAPITAL, _capital(), _capital(4700)],
                "Hoja2": [CAPITAL, _capital(1000)],
                "Vacia": [],
            }
        )
    )
    (aviso,) = cruce.avisos_del_libro(ruta)
    assert "trae 2 hojas con datos" in aviso
    assert "«GLOSAS» (3 renglones)" in aviso and "«Hoja2» (2 renglones)" in aviso
    assert "Vacia" not in aviso


def test_una_sola_hoja_no_se_avisa(tmp_path):
    ruta = tmp_path / "lote.xlsx"
    ruta.write_bytes(_libro({"GLOSAS": [CAPITAL, _capital()]}))
    assert cruce.avisos_del_libro(ruta) == []


def test_la_celda_combinada_hacia_abajo_se_avisa_y_el_titulo_no(tmp_path):
    ruta = tmp_path / "lote.xlsx"
    ruta.write_bytes(
        _libro(
            {
                "GLOSAS": [
                    ["NOTIFICACION"],
                    CAPITAL,
                    _capital(),
                    [None, "OTRO", 1, "SO4201", "", 100],
                ]
            },
            combinar=("A1:F1", "A3:A4"),
        )
    )
    (aviso,) = cruce.avisos_del_libro(ruta)
    assert "celdas combinadas hacia abajo (A3:A4)" in aviso
    assert "A1:F1" not in aviso


def test_un_archivo_que_no_abre_no_se_avisa_aca(tmp_path):
    ruta = tmp_path / "roto.xlsx"
    ruta.write_bytes(b"no es un excel")
    assert cruce.avisos_del_libro(ruta) == []


def test_la_pantalla_lo_dice_y_no_cambia_lo_que_entra():
    con_dos = _libro({"GLOSAS": [CAPITAL, _capital()], "Hoja2": [CAPITAL, _capital(1000)]})
    r = svc.procesar(con_dos, _dgh(), entidad_id="capital", fecha="2026-12-09")
    assert any("trae 2 hojas con datos" in a for a in r.avisos), r.avisos
    # Entró solo la hoja que el bot lee: el aviso no agregó nada.
    assert r.objeciones == 1 and r.valor_total == 5800


# ─── EMSSANAR ─────────────────────────────────────────────────────────────────


def test_emssanar_no_cuadra_sale_en_pantalla():
    aviso = svc._aviso_emssanar_no_cuadra(
        FACTURA, {"suma": 90_000, "encabezado": {"valor_objetado": 100_000}}
    )
    assert aviso.startswith(f"{FACTURA}: los renglones del PDF de EMSSANAR suman $90.000")
    assert "encabezado dice $100.000: NO CUADRA por $10.000 (faltan en el archivo)" in aviso


def test_emssanar_el_pdf_repetido_ya_no_se_descarta_callado():
    fuente = inspect.getsource(svc._filas_emssanar)
    i = fuente.index("if factura in vistas:")
    tramo = fuente[i : fuente.index("continue", i)]
    assert "avisos.append(" in tramo and "no se tomó dos" in tramo
    assert "_aviso_emssanar_no_cuadra(factura, res)" in fuente
