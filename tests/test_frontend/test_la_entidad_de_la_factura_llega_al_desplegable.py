"""El motor sabía quién era la entidad y el escrito decía que no la conocía.

17-09-2026. El auditor analizó cuatro facturas del DISPENSARIO MEDICO
BUCARAMANGA —548636, 548638, 548808 y 555368— y los catorce dictámenes
salieron con dos avisos rojos:

    «⚠ REVISAR ANTES DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA
     (quedó como «OTRA / SIN DEFINIR»). Sin saber quién es, no se puede
     afirmar qué contrato rige ni qué tarifa se pactó»

y, dentro del escrito, «Contrato: SIN CONTRATO PACTADO». Mientras tanto la
caja de conceptos, dos centímetros más arriba en la misma pantalla, decía
«Entidad: DISPENSARIO MEDICO BUCARAMANGA · Plan: DIRECCION DE SANIDAD
EJERCITO - DISPENSARIO MEDICO BUCARAMANGA».

El motor tenía el dato y el escrito afirmaba lo contrario.

De dónde salía: el auto-seleccionado comparaba con `===` contra el valor de
la opción. La glosa guarda el PLAN y el desplegable ofrece el nombre con el
que está FIRMADO el contrato —así lo resuelve a propósito `eps_seleccionables`
(app/api/routers/contratos.py), para que el dictamen cite el nombre del
contrato—. Dos grafías de la misma entidad que no son la misma cadena: el
`===` no acertaba nunca y el desplegable se quedaba en «OTRA / SIN DEFINIR».

Se prueba la función de verdad de la página, corrida en Node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "index.html"
TEXTO = PAGINA.read_text(encoding="utf-8")

PLAN_DISPENSARIO = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"
CORTO_DISPENSARIO = "DISPENSARIO MEDICO BUCARAMANGA"
GENERICA = "OTRA / SIN DEFINIR"


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", TEXTO, re.S))


def _fuente_de(nombre: str) -> str:
    m = re.search(r"function " + nombre + r"\([^)]*\)\s*\{", _script())
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", _script()[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return _script()[m.start() : m.end() + fin.end()]


def _elegir(opciones: list[str], plan: str, corto: str = "", ya_elegido: str = "") -> str:
    """Corre la función real con un desplegable de mentira y devuelve lo que quedó."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = """
%s
var _sel = {
  options: %s.map(function(v){ return {value: v}; }),
  selectedIndex: 0,
  get value(){ return this.options[this.selectedIndex] ? this.options[this.selectedIndex].value : ''; }
};
var _ya = %s;
if(_ya){ for(var k=0;k<_sel.options.length;k++){ if(_sel.options[k].value === _ya) _sel.selectedIndex = k; } }
global.document = { getElementById: function(id){ return id === 'eps-sel' ? _sel : null; } };
seleccionarEntidadEnDesplegable(%s, %s);
console.log(JSON.stringify(_sel.value));
""" % (
        _fuente_de("seleccionarEntidadEnDesplegable"),
        json.dumps(opciones, ensure_ascii=False),
        json.dumps(ya_elegido, ensure_ascii=False),
        json.dumps(plan, ensure_ascii=False),
        json.dumps(corto, ensure_ascii=False),
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló:\n{r.stderr[:600]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


# ── El caso que lo destapó ───────────────────────────────────────────


def test_el_dispensario_queda_elegido_aunque_el_contrato_use_otro_nombre():
    """Lo del 17-09: el plan en la glosa, el nombre corto en el desplegable."""
    quedo = _elegir([GENERICA, "DISPENSARIO MEDICO", "SURA"], PLAN_DISPENSARIO)
    assert quedo == "DISPENSARIO MEDICO"


def test_tambien_sirve_el_nombre_comercial_de_la_caja_de_conceptos():
    quedo = _elegir([GENERICA, "DISPENSARIO MEDICO"], "", CORTO_DISPENSARIO)
    assert quedo == "DISPENSARIO MEDICO"


def test_el_nombre_largo_del_desplegable_tambien_cruza():
    """Si no hay contrato cargado, el desplegable trae la grafía del historial."""
    quedo = _elegir([GENERICA, PLAN_DISPENSARIO], PLAN_DISPENSARIO)
    assert quedo == PLAN_DISPENSARIO


# ── Lo que no se puede romper ────────────────────────────────────────


def test_no_se_pisa_lo_que_el_auditor_ya_escogio():
    quedo = _elegir([GENERICA, "DISPENSARIO MEDICO", "SURA"], PLAN_DISPENSARIO, ya_elegido="SURA")
    assert quedo == "SURA"


def test_si_empatan_dos_entidades_no_se_adivina():
    """Regla 6 del repo: si el nombre no desempata, la celda queda vacía."""
    quedo = _elegir(
        [GENERICA, "DISPENSARIO MEDICO", "DISPENSARIO MEDICO BUCARAMANGA"],
        PLAN_DISPENSARIO,
    )
    assert quedo == GENERICA


def test_una_entidad_desconocida_no_elige_nada():
    quedo = _elegir([GENERICA, "SURA", "SALUD TOTAL"], "EPS QUE NADIE CARGÓ")
    assert quedo == GENERICA


def test_sin_nombre_no_toca_el_desplegable():
    assert _elegir([GENERICA, "SURA"], "") == GENERICA
    assert _elegir([GENERICA, "SURA"], GENERICA) == GENERICA


def test_una_sigla_corta_no_se_engancha_dentro_de_otra_razon_social():
    """El filtro de 5 letras.

    Sin él, la opción «EPS» casaría por contención dentro de cualquier
    razón social que la lleve, y el dictamen saldría a nombre de otra
    entidad. El nombre exacto sí sigue valiendo (prueba de abajo).
    """
    quedo = _elegir([GENERICA, "EPS", "SURA"], "EPS SANITAS S.A.")
    assert quedo == GENERICA


def test_el_nombre_exacto_vale_aunque_sea_corto():
    assert _elegir([GENERICA, "EPS", "SURA"], "EPS") == "EPS"


def test_no_importan_mayusculas_ni_espacios_de_sobra():
    quedo = _elegir([GENERICA, "Dispensario  Medico"], PLAN_DISPENSARIO)
    assert quedo == "Dispensario  Medico"
