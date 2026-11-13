"""El robot del SIMED no sube el «_x000D_» que Excel guarda escrito.

11-11-2026, lote DISPENSARIO_RTA_11112026: el export del DGH trae cada
respuesta en dos párrafos, separados por un retorno de carro. Excel lo guarda
como «_x000D_» y openpyxl lo entrega así, escrito. `sanitizar()` cambiaba el
guion bajo por espacio y dejaba «x000D» en medio del texto. Así se subieron 65
de las 68 respuestas de ese lote, y el SIMED no deja corregir una respuesta ya
enviada. El lote del 13-11 traía lo mismo en las 44.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_simed as bot  # noqa: E402

# Cómo lo entrega openpyxl, tal cual (texto real del lote, recortado).
_REAL = (
    "EN CONSECUENCIA, SE RATIFICA EL VALOR FACTURADO EN SU TOTALIDAD Y SE ANEXA "
    "COPIA DE LA RESOLUCIÓN TARIFARIA COMO SOPORTE._x000D_\nNOTA: CONFORME AL "
    "TRÁMITE DE GLOSAS PREVISTO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011"
)


def test_el_caso_real_del_11_11_no_deja_x000d():
    limpio = bot.sanitizar(_REAL)
    assert "x000D" not in limpio and "X000D" not in limpio
    assert "COMO SOPORTE NOTA CONFORME AL TRAMITE" in limpio


@pytest.mark.parametrize(
    "crudo",
    ["A_x000D_B", "A_x000d_B", "A_X000D_B", "A_x000A_B", "A_x0009_B", "A_x000D__x000A_B"],
)
def test_los_codigos_de_control_de_excel_se_vuelven_espacio(crudo):
    assert bot.sanitizar(crudo) == "A B"


def test_un_texto_sin_codigos_queda_igual_que_antes():
    texto = "LA E.S.E. HOSPITAL NO ACEPTA LA GLOSA (890701 - CONSULTA), 20% [ACAF]."
    assert bot.sanitizar(texto) == "LA E S E HOSPITAL NO ACEPTA LA GLOSA 890701 CONSULTA 20 ACAF"


def test_un_texto_que_es_solo_el_codigo_queda_vacio():
    assert bot.sanitizar("_x000D_") == ""


def test_el_lector_del_excel_entrega_el_texto_limpio(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(["Factura", "# Objeción", "Valor Objetado", "Valor Aceptado", "Detalle Respuesta"])
    ws.append(["HUS0000572991", 1, 1700, 0, _REAL])
    ruta = tmp_path / "respuestas.xlsx"
    wb.save(ruta)
    detalle = bot.leer_excel_respuestas(ruta)["572991"][0]["detalle"]
    assert "x000D" not in detalle
    assert detalle.startswith("EN CONSECUENCIA SE RATIFICA")
