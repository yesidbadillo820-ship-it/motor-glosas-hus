"""La pantalla de la «Importación masiva» pide la fecha de recepción (19-11-2026, PN-55).

Yesid escogió «Sí, que también la pida»: «La fila sin fecha de recepción no se
analiza ni se guarda, y el resumen dice cuáles fueron». La fecha es una sola
para todo el lote, la del formulario:

- el campo dice que es obligatorio;
- la vista previa muestra el aviso del motor (escapado) y el botón dice por qué
  no se puede procesar, en vez de «No hay filas válidas».

El freno del motor: `tests/test_api/test_importacion_masiva_pide_la_fecha.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _vista_previa(datos: dict) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        "var _caja = {innerHTML: ''};\n"
        "var document = {getElementById: function(){ return _caja; }};\n"
        "function fmtFecha(v){ return String(v); }\n"
        + _funcion("escHtml")
        + _funcion("_imRenderPreviewModal")
        + f"_imRenderPreviewModal({json.dumps(datos)});\n"
        "process.stdout.write(JSON.stringify(_caja.innerHTML));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _datos(**campos) -> dict:
    base = {
        "filas_validas": 2,
        "filas_invalidas": [],
        "filas_invalidas_total": 0,
        "eps_detectadas": {"COOSALUD": 2},
        "facturas_unicas": 2,
        "posibles_duplicados": [],
        "posibles_duplicados_total": 0,
        "costo_estimado_usd": 0.1,
        "costo_por_glosa_usd": 0.05,
        "flags_activos": {"multi_agent": False, "tool_use": False},
        "umbral_alerta_usd": 20.0,
        "bloquear": False,
        "falta_fecha_recepcion": False,
        "aviso_fecha_recepcion": "",
        "ok_para_procesar": True,
    }
    base.update(campos)
    return base


class TestElFormulario:
    def test_el_campo_dice_que_es_obligatorio(self):
        assert '<label for="im-fecha-rec">Fecha recepción (obligatoria)</label>' in HTML
        assert '<input type="date" id="im-fecha-rec" required aria-required="true"/>' in HTML


class TestLaVistaPrevia:
    def test_sin_la_fecha_lo_dice_y_no_deja_procesar(self):
        html = _vista_previa(
            _datos(
                falta_fecha_recepcion=True,
                aviso_fecha_recepcion="Falta la fecha de recepción del lote <b>x</b>.",
                ok_para_procesar=False,
            )
        )
        assert (
            '<div class="im-falta-fecha" role="alert">📅 <b>Falta la fecha de recepción.</b>'
            in html
        )
        assert "Falta la fecha de recepción del lote &lt;b&gt;x&lt;/b&gt;." in html
        assert ">Falta la fecha de recepción del lote</button>" in html
        assert "confirmarImportMasiva()" not in html
        assert "No hay filas válidas para procesar" not in html

    def test_con_la_fecha_sigue_como_antes(self):
        html = _vista_previa(_datos())
        assert "im-falta-fecha" not in html
        assert "confirmarImportMasiva()" in html
        assert "✅ Confirmar y procesar 2 glosas" in html

    def test_sin_filas_validas_dice_lo_de_siempre(self):
        html = _vista_previa(_datos(filas_validas=0, ok_para_procesar=False))
        assert ">No hay filas válidas para procesar</button>" in html

    def test_el_aviso_usa_los_colores_del_sistema_de_diseno(self):
        i = HTML.index(".im-falta-fecha{")
        regla = HTML[i : HTML.index("}", i)]
        assert "var(--sds-amber-bg" in regla and "var(--sds-amber," in regla
