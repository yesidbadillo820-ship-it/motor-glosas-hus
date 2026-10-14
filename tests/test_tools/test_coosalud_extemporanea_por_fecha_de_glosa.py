"""La extemporaneidad se cuenta hasta la fecha de CADA glosa, no hasta el --fecha.

Lección del paquete COOSALUD del 09-10-2026 (399 facturas, 48.801 glosas).
Las glosas eran del 12-09 al 07-10 y el paquete se trabajó el 09-10.

El consolidado contaba los días hábiles desde la radicación hasta el --fecha
del día de trabajo. Así salían 37.054 glosas EXTEMPORÁNEAS (RE9502). Contando
hasta la fecha_glosa que trae cada glosa del portal no lo era ninguna: todas
llegaron entre 2 y 18 días hábiles después de la radicación.

Contestar con RE9502 una glosa que llegó a tiempo deja sin defensa de fondo
la glosa entera.
"""

from __future__ import annotations

import importlib
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"

H_GLOSAS = [
    "id_glosa",
    "id_cuenta",
    "id_detalle",
    "numero_factura",
    "codigo_glosa",
    "tipo_glosa",
    "valor_total_glosa",
    "fecha_glosa",
    "OBSERVACION FINAL",
]
H_FACT = ["id_cuenta", "numero_radicacion", "fecha_radicacion", "numero_factura"]


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def _glosa(id_glosa: int, factura: str, fecha_glosa, tipo: str = "TARIFAS") -> list:
    codigo = {"TARIFAS": "TA2901", "CALIDAD": "CL0101", "DEVOLUCION": "DE5601"}[tipo]
    return [id_glosa, 1, 100 + id_glosa, factura, codigo, tipo, 20300, fecha_glosa, "OBS"]


def _fila(headers: list[str], fila: list, columna: str):
    return fila[headers.index(columna)]


def test_glosa_a_tiempo_aunque_el_paquete_se_trabaje_semanas_despues(coo):
    # La forma real del paquete: factura re-radicada el 11-09, glosa del 20-09,
    # trabajada el 09-10. Contando hasta el 09-10 salía extemporánea; contando
    # hasta su fecha_glosa son 5 días hábiles.
    glosas = [_glosa(1, "HUS347159", "2026-09-20 12:07:14")]
    facturas = [[1, "RAD-608435_20260911_171543", "2026-09-11", "HUS347159"]]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )

    fila = filas[0]
    assert _fila(h, fila, "FECHA GLOSA") == date(2026, 9, 20)
    assert _fila(h, fila, "DIA") == 5
    assert _fila(h, fila, "EXTEMPORANEA") == "NO"
    assert _fila(h, fila, "COD") == "RE9901"
    assert _fila(h, fila, "OBSERVACION RTA GLOSA") == coo.OBS_POR_TIPO["TARIFAS"]
    # El plazo del hospital (15 días hábiles) también corre desde la glosa.
    assert _fila(h, fila, "FECHA DE VENCIMIENTO") == date(2026, 10, 9)
    assert resumen["extemporaneas"] == 0
    assert resumen["a_tiempo"] == 1
    assert resumen["sin_fecha_glosa"] == 0


def test_glosa_que_si_llego_tarde_sigue_siendo_extemporanea(coo):
    # Radicada el 03-08 y glosada el 12-09: pasaron más de 20 días hábiles.
    glosas = [_glosa(1, "HUS540001", datetime(2026, 9, 12, 8, 0))]
    facturas = [[1, "RAD-1", "2026-08-03", "HUS540001"]]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 9, 12)
    )

    fila = filas[0]
    dia = _fila(h, fila, "DIA")
    assert dia == coo.dias_habiles_entre(date(2026, 8, 3), date(2026, 9, 12))
    assert dia > coo.DIAS_HABILES_EPS
    assert _fila(h, fila, "EXTEMPORANEA") == "SI"
    assert _fila(h, fila, "COD") == "RE9502"
    assert f"HAN TRANSCURRIDO {dia} DÍAS HÁBILES" in _fila(h, fila, "OBSERVACION RTA GLOSA")
    assert resumen["extemporaneas"] == 1


def test_cada_glosa_lleva_su_propia_fecha_y_su_propio_vencimiento(coo):
    # Una misma factura con glosas de dos fechas: cada una con lo suyo.
    glosas = [
        _glosa(1, "HUS550001", "2026-09-12 07:00:00"),
        _glosa(2, "HUS550001", "2026-09-21 09:30:00"),
    ]
    facturas = [[1, "RAD-2", "2026-09-01", "HUS550001"]]

    h, filas, _ = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )

    assert [_fila(h, f, "FECHA GLOSA") for f in filas] == [date(2026, 9, 12), date(2026, 9, 21)]
    # El 12-10 es festivo: la del 21-09 vence el martes 13-10.
    assert [_fila(h, f, "FECHA DE VENCIMIENTO") for f in filas] == [
        date(2026, 10, 2),
        date(2026, 10, 13),
    ]
    assert [_fila(h, f, "EXTEMPORANEA") for f in filas] == ["NO", "NO"]


def test_sin_la_columna_fecha_glosa_se_cuenta_hasta_el_parametro(coo):
    # Un archivo sin fecha_glosa sigue funcionando como antes.
    h_glosas = [c for c in H_GLOSAS if c != "fecha_glosa"]
    glosas = [[1, 1, 101, "HUS560001", "TA2901", "TARIFAS", 20300, "OBS"]]
    facturas = [[1, "RAD-3", "2026-09-11", "HUS560001"]]

    # Del 11-09 al 13-10 hay 21 días hábiles (el 12-10 es festivo).
    h, filas, resumen = coo.generar_respuestas_glosas(
        h_glosas, glosas, H_FACT, facturas, datetime(2026, 10, 13)
    )

    fila = filas[0]
    assert _fila(h, fila, "FECHA GLOSA") == date(2026, 10, 13)
    assert _fila(h, fila, "DIA") == 21
    assert _fila(h, fila, "EXTEMPORANEA") == "SI"
    assert resumen["sin_fecha_glosa"] == 1


@pytest.mark.parametrize("vacia", [None, "", "  ", "sin fecha", "2026-13-40", "31/02/2026"])
def test_fecha_de_glosa_ilegible_se_contesta_de_fondo_y_nunca_como_extemporanea(coo, vacia):
    # El portal trae la columna, pero esta celda no se puede leer. Suponer el
    # --fecha (aquí el 30-10, muy tarde) la volvería extemporánea. Sin fecha
    # no se puede afirmar eso: se contesta de fondo y se avisa.
    glosas = [_glosa(1, "HUS560002", vacia)]
    facturas = [[1, "RAD-4", "2026-09-11", "HUS560002"]]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 30)
    )

    fila = filas[0]
    assert _fila(h, fila, "FECHA GLOSA") is None
    assert _fila(h, fila, "FECHA DE VENCIMIENTO") is None
    assert _fila(h, fila, "DIA") is None
    assert _fila(h, fila, "EXTEMPORANEA") == "SIN FECHA"
    assert _fila(h, fila, "COD") == "RE9901"
    assert _fila(h, fila, "OBSERVACION RTA GLOSA") == coo.OBS_POR_TIPO["TARIFAS"]
    assert resumen["fecha_glosa_ilegible"] == [(coo.norm_factura("HUS560002"), 1, vacia)]
    assert resumen["sin_fecha_glosa"] == 0
    assert resumen["extemporaneas"] == 0
    assert resumen["a_tiempo"] == 1


def test_con_la_fecha_ilegible_la_devolucion_sigue_marcada(coo):
    glosas = [_glosa(1, "HUS560003", None, tipo="DEVOLUCION")]
    facturas = [[1, "RAD-6", "2026-09-11", "HUS560003"]]

    h, filas, _ = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )

    assert _fila(h, filas[0], "DEVOLUCIONES") == "SI"


def test_ninguna_factura_se_pierde_para_el_bot_de_vco(coo, tmp_path):
    # Lo que encontró la revisión del 09-10: una glosa sin respuesta, el bot de
    # VCO la ignora. Una factura con todas sus fechas ilegibles desaparecía
    # de la corrida, y una con calidad salía SOLO_CALIDAD con su glosa de
    # cartera sin contestar. Con la respuesta de fondo, las dos entran.
    import openpyxl

    glosas = [
        _glosa(1, "HUS700001", None),
        _glosa(2, "HUS700001", "dato raro"),
        _glosa(3, "HUS700003", "2026-09-21 10:00:00", tipo="CALIDAD"),
        _glosa(4, "HUS700003", ""),
    ]
    facturas = [
        [1, "RAD-7", "2026-09-10", "HUS700001"],
        [2, "RAD-8", "2026-09-10", "HUS700003"],
    ]
    h, filas, _ = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )
    wb = openpyxl.Workbook()
    wb.active.title = "BASE"
    coo.escribir_hoja(wb.active, h, filas)
    ruta = tmp_path / "RESPUESTAS.xlsx"
    wb.save(ruta)

    bot = importlib.import_module("responder_glosas_coosalud")
    datos = bot.leer_excel(ruta, "BASE")

    assert sorted(datos) == ["HUS700001", "HUS700003"]
    assert sum(len(g["ids"]) for g in datos["HUS700001"]["grupos"]) == 2
    assert sum(len(g["ids"]) for g in datos["HUS700003"]["grupos"]) == 1
    assert datos["HUS700003"]["calidad"] == 1


@pytest.mark.parametrize(
    "celda",
    ["2026-09-20T12:07:14", "2026/09/20", "20/09/2026 12:07 p. m.", "20-09-2026 12:07", 46285],
)
def test_otros_formatos_de_fecha_de_glosa_se_leen(coo, celda):
    # Si el portal cambia el formato, la fecha se sigue leyendo en vez de
    # quedar para revisar. 46285 es el número de serie de Excel del 20-09-2026.
    glosas = [_glosa(1, "HUS347159", celda)]
    facturas = [[1, "RAD-608435_20260911_171543", "2026-09-11", "HUS347159"]]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )

    fila = filas[0]
    assert _fila(h, fila, "FECHA GLOSA") == date(2026, 9, 20)
    assert _fila(h, fila, "COD") == "RE9901"
    assert resumen["fecha_glosa_ilegible"] == []


@pytest.mark.parametrize("valor", [12, True, 3.5, 25000, 60000, "31/02/2026", "texto 2026"])
def test_lo_que_no_es_una_fecha_no_se_vuelve_fecha(coo, valor):
    assert coo.a_fecha(valor) is None


def test_factura_sin_radicacion_igual_muestra_la_fecha_de_su_glosa(coo):
    # Sin radicación no hay cómo decidir: la respuesta queda vacía para revisar,
    # pero la fecha y el vencimiento que se muestran son los de la glosa.
    glosas = [_glosa(1, "HUS570001", "2026-09-21 10:00:00")]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, [], datetime(2026, 10, 9)
    )

    fila = filas[0]
    assert _fila(h, fila, "FECHA GLOSA") == date(2026, 9, 21)
    assert _fila(h, fila, "FECHA DE VENCIMIENTO") == date(2026, 10, 13)
    assert _fila(h, fila, "COD") == ""
    assert resumen["sin_radicacion"] == {coo.norm_factura("HUS570001")}


def test_la_calidad_a_tiempo_sigue_quedando_para_las_medicas(coo):
    glosas = [_glosa(1, "HUS580001", "2026-09-21 10:00:00", tipo="CALIDAD")]
    facturas = [[1, "RAD-5", "2026-09-01", "HUS580001"]]

    h, filas, resumen = coo.generar_respuestas_glosas(
        H_GLOSAS, glosas, H_FACT, facturas, datetime(2026, 10, 9)
    )

    fila = filas[0]
    assert _fila(h, fila, "EXTEMPORANEA") == "NO"
    assert _fila(h, fila, "COD") == ""
    assert _fila(h, fila, "OBSERVACION RTA GLOSA") == ""
    assert resumen["sin_texto"] == {"CALIDAD": 1}
