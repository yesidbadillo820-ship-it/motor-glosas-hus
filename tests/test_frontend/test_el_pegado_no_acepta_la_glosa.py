"""Pegar una fila de Excel no puede convertir lo objetado en aceptado.

06-10-2026, corridas GL-4961 a GL-4966. Al pegar una fila del Excel de la
entidad, la pantalla ofrecía «Quick-paste detectado · Aplicar». Ese botón:

- escribía la cifra de la fila en «Valor aceptado» (`f-valacp`), y le quitaba
  los puntos y la coma: la fila de COOSALUD dice « 157.659,00 » y el campo
  quedaba en 15765900. El motor recibe eso como aceptación y da la glosa por
  ACEPTADA AL 100 %, por cien veces su valor;
- tomaba por factura cualquier número de cinco a nueve cifras, y el primero de
  la fila de COOSALUD es el CUPS 906231.

El botón «Valor objetado» que sale de los PDF también apuntaba a «Valor
aceptado». No hacía daño de casualidad: el campo es numérico y rechazaba el
texto «$ 157.659».
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

FILA_COOSALUD = (
    "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. \tCL0801\tLos cargos por apoyo diagnóstico "
    "que vienen relacionados en los soportes de cobro no son pertinentes\t906231\tHERPES II "
    'ANTICUERPOS IG M SEMIAUTOMATIZADO O AUTOMATIZADO\t 157.659,00 \t"TA2901 MAYOR VALOR '
    "COBRADO EN SERVICIO$40659"
)
FILA_DISPENSARIO = (
    "HUS0000533024\tDISPENSARIO MEDICO BUCARAMANGA \tSO0801\tExiste ausencia total, parcial "
    "o inconsistencia en los soportes de cobro\t898201\tESTUDIO DE COLORACION BASICA EN "
    'ESPECIMEN DE RECONOCIMIENTO\t 190.964,00 \t"SE OBJETA ESTUDIO NO SOPORTADO'
)


def _html() -> str:
    if not INDEX.exists():  # pragma: no cover
        pytest.skip("static/index.html no está en este entorno")
    return INDEX.read_text(encoding="utf-8", errors="ignore")


def _fuente_de(nombre: str, texto: str) -> str:
    m = re.search(r"function " + nombre + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no existe la función {nombre} en index.html"
    fin = re.search(r"\n\}\n", texto[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return texto[m.start() : m.end() + fin.end()]


def _detectar(fila: str) -> dict:
    """Corre la `quickPasteDetectar` REAL con Node."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _fuente_de("quickPasteDetectar", _html())
        + f"\nconsole.log(JSON.stringify(quickPasteDetectar({json.dumps(fila, ensure_ascii=False)})));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló:\n{r.stderr[:600]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestLoQueSeReconoce:
    def test_la_cifra_de_la_fila_no_se_lleva_a_ningun_campo(self):
        assert "valor" not in _detectar(FILA_COOSALUD)

    def test_el_cups_no_es_la_factura(self):
        assert _detectar(FILA_COOSALUD)["factura"] == ""

    def test_la_factura_hus_si_se_reconoce(self):
        assert _detectar(FILA_DISPENSARIO)["factura"] == "HUS0000533024"


class TestNingunAtajoEscribeEnValorAceptado:
    def test_el_aplicar_del_pegado(self):
        cuerpo = _fuente_de("_initQuickPaste", _html())
        assert "f-valacp" not in cuerpo

    def test_el_boton_del_valor_objetado_de_los_pdf(self):
        cuerpo = _fuente_de("renderPrefillSoportes", _html())
        assert not re.search(r"chip\('Valor objetado'[^;]*'f-valacp'", cuerpo)
