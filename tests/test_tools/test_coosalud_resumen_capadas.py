"""El resumen del consolidado no puede decir «47 de esas 38».

Lección del lote del 15-09-2026: el resumen decía «38 objeciones se CAPARON al
valor que DGH acepta» y en el renglón siguiente «47 de esas objeciones se
caparon por COPAGO». 47 de 38 no se puede. Se estaba contando cada vez que el
copago era el tope más bajo, aunque la glosa ya viniera por debajo y no hubiera
que ajustar nada. El auditor usa esas cifras para saber qué revisar en DGH, así
que tienen que cuadrar.

Es el camino CON base DGH: sin base, el tope del portal ya trae el copago
descontado (eso lo cubre test_coosalud_copago_sin_base_dgh.py).
"""

from __future__ import annotations

import importlib
import logging
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FACTURA = "HUS0000538766"


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


@pytest.fixture
def cruces(coo, tmp_path):
    """Cruces reales, leídos de una base DGH mínima: un servicio de $4.700."""
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for codigo, valor in (("903883", 4700), ("890201", 9000)):
        fila = [""] * len(cols)
        fila[cols.index("FACTURA")] = FACTURA
        fila[cols.index("SLNSERPRO_SERVICIO")] = codigo
        fila[cols.index("Vr_SERVICIO")] = valor
        fila[cols.index("SALDO_FACT")] = 999_999
        ws.append(fila)
    ruta = tmp_path / "DGReport.xlsx"
    wb.save(ruta)
    wb.close()
    _filas, cruce = coo.cargar_base_dgh(ruta, {coo.norm_factura(FACTURA)})
    return cruce


def _servicio(codigo: str, valor_servicio: float, copago: float, glosado: float) -> dict:
    return {
        "factura": FACTURA,
        "id_detalle": f"det-{codigo}-{int(glosado)}",
        "codigo_servicio": codigo,
        "descripcion": "SERVICIO DE PRUEBA",
        "valor_glosado": glosado,
        "valor_servicio": valor_servicio,
        "copago": copago,
        "observacion": "TA2901 MAYOR VALOR COBRADO",
        "conceptos": ["TA2901"],
        "codigo_mayor": "TA2901",
    }


def test_cuenta_la_objecion_capada_por_copago(coo, cruces, caplog):
    # DGH acepta hasta $4.700, pero $470 los paga el paciente: el tope real es
    # $4.230 y la glosa viene por los $4.700 completos.
    with caplog.at_level(logging.INFO):
        filas, _no_cruzados, ajustados = coo.generar_objeciones(
            [_servicio("903883", 4700, 470, 4700)], datetime(2026, 9, 15), cruces=cruces
        )

    assert [float(f[13]) for f in filas] == [4230]
    assert len(ajustados) == 1
    assert "1 objeciones se CAPARON" in caplog.text
    assert "1 de esas objeciones se caparon por COPAGO" in caplog.text


def test_si_la_glosa_ya_viene_por_debajo_no_cuenta(coo, cruces, caplog):
    # El copago pone el tope más bajo, pero la EPS glosó menos: no hay ajuste,
    # así que no hay nada que reportar. Este era el caso que inflaba la cuenta.
    with caplog.at_level(logging.INFO):
        _filas, _no_cruzados, ajustados = coo.generar_objeciones(
            [_servicio("903883", 4700, 470, 1000)], datetime(2026, 9, 15), cruces=cruces
        )

    assert ajustados == []
    assert "COPAGO" not in caplog.text


def test_las_de_copago_nunca_pasan_de_las_capadas(coo, cruces, caplog):
    # Una se capa, la otra no: el resumen tiene que decir 1 y 1.
    glosados = [_servicio("903883", 4700, 470, 4700), _servicio("890201", 9000, 900, 500)]

    with caplog.at_level(logging.INFO):
        _filas, _no_cruzados, ajustados = coo.generar_objeciones(
            glosados, datetime(2026, 9, 15), cruces=cruces
        )

    assert len(ajustados) == 1
    assert "1 objeciones se CAPARON" in caplog.text
    assert "1 de esas objeciones se caparon por COPAGO" in caplog.text


# ─── El motivo que sale en REVISAR cuando la objeción no cabe ────────────────
#
# Lección del lote del 15-09-2026: dos electrodos de $2.400 (HUS547681 y
# HUS549446) salieron de los OBJECIONES con el motivo «servicio o saldo ya
# cubierto por otras glosas». Era falso: no había otras glosas. Los $2.400
# completos eran cuota moderadora, o sea plata del paciente. Con el motivo
# viejo el auditor se iba a buscar unas glosas que no existían, o peor, a
# cargar a mano una objeción que DGH le iba a rechazar.


def test_si_el_copago_se_come_el_servicio_el_motivo_lo_dice(coo, cruces):
    # El caso de los electrodos: valor del servicio $4.700, copago $4.700.
    _filas, no_cruzados, _ajustados = coo.generar_objeciones(
        [_servicio("903883", 4700, 4700, 4700)], datetime(2026, 9, 15), cruces=cruces
    )

    assert len(no_cruzados) == 1
    motivo = no_cruzados[0][5]
    assert "COPAGO" in motivo
    assert "la paga el paciente" in motivo
    assert "otras glosas" not in motivo


def test_si_otra_glosa_se_comio_el_cupo_el_motivo_sigue_siendo_ese(coo, cruces):
    # Dos glosas sobre el mismo servicio de $9.000: la primera lo agota.
    glosados = [_servicio("890201", 9000, 0, 9000), _servicio("890201", 9000, 0, 9000)]
    glosados[1]["id_detalle"] = "det-890201-segunda"

    filas, no_cruzados, _ajustados = coo.generar_objeciones(
        glosados, datetime(2026, 9, 15), cruces=cruces
    )

    assert len(filas) == 1, "solo cabe una objeción de $9.000"
    assert len(no_cruzados) == 1
    assert "ya cubierto por otras glosas" in no_cruzados[0][5]
