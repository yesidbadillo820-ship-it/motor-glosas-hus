"""La ficha del expediente dice de dónde salió la fecha con que se escogió el contrato.

25-09-2026, factura HUS0000538275. Cuando el formulario no trae fecha, el motor
toma ahora la de ingreso del RIPS del expediente. La ficha del expediente
(«✏ Abrir en Analizar») decía en ese caso «fecha tomada del día del análisis»,
que ya no era cierto: el auditor habría creído que el contrato se escogió con
la fecha de hoy.

Esta prueba corre el pintor de verdad con Node y lee lo que ve el auditor.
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

DEL_RIPS = "fecha de ingreso tomada del RIPS del expediente"
DE_HOY = "fecha tomada del día del análisis"


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _renglon_del_contrato(constancia: dict, tmp_path: Path) -> str:
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    ini = pagina.index("function expPintar(")
    fin = (
        pagina.index("}", pagina.index("document.getElementById('exp-cuerpo').innerHTML", ini)) + 1
    )
    datos = {
        "glosa_id": 4646,
        "ficha": {
            "codigo_glosa": "AU0602",
            "factura": "HUS0000538275",
            "eps": "DISPENSARIO MEDICO",
        },
        "versiones_dictamen": 1,
        "constancia_contractual": constancia,
        "contrato": None,
        "conciliaciones": [],
        "timeline": [],
        "total_eventos": 0,
    }
    guion = tmp_path / "ficha.mjs"
    guion.write_text(
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
        "function fmtCOP(v){return '$ '+v}\n"
        "var cuerpo={innerHTML:''};\n"
        "var document={getElementById:function(){return cuerpo}};\n"
        "var EXP={datos:"
        + json.dumps(datos, ensure_ascii=False)
        + ",filtro:''};\n"
        + pagina[ini:fin]
        + "\nexpPintar();\nprocess.stdout.write(cuerpo.innerHTML);\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La ficha reventó:\n{r.stderr}"
    assert "undefined" not in r.stdout
    m = re.search(r'<div class="exp-contrato"[^>]*>(.*?)</div>', r.stdout, re.S)
    assert m, "No se pintó el renglón del contrato"
    return re.sub(r"<[^>]+>", "", m.group(1))


def _constancia(**fecha) -> dict:
    return {
        "veredicto": "VIGENTE",
        "resumen": "Contrato 440-DIGSA/DMBUG-2025 vigente el 2026-04-02 (factor 1.0)",
        "fecha_hecho": "2026-04-02",
        "contrato": None,
        "malla_al": "2026-09-01",
        **fecha,
    }


def test_la_del_rips_se_dice(tmp_path):
    txt = _renglon_del_contrato(
        _constancia(fecha_es_del_formulario=False, fecha_es_del_rips=True), tmp_path
    )
    assert DEL_RIPS in txt
    assert DE_HOY not in txt


def test_la_del_formulario_no_lleva_nota(tmp_path):
    txt = _renglon_del_contrato(
        _constancia(fecha_es_del_formulario=True, fecha_es_del_rips=False), tmp_path
    )
    assert DEL_RIPS not in txt and DE_HOY not in txt


def test_sin_ninguna_sigue_diciendo_que_es_la_de_hoy(tmp_path):
    txt = _renglon_del_contrato(
        _constancia(fecha_es_del_formulario=False, fecha_es_del_rips=False), tmp_path
    )
    assert DE_HOY in txt
    assert DEL_RIPS not in txt


def test_las_constancias_de_antes_no_cambian(tmp_path):
    """Las guardadas antes del 25-09 no traen la llave del RIPS; entonces no
    había RIPS, así que sin fecha del formulario era la del día del análisis."""
    txt = _renglon_del_contrato(_constancia(fecha_es_del_formulario=False), tmp_path)
    assert DE_HOY in txt
