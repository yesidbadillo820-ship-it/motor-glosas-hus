"""La pantalla de la «Importación masiva» ya no pide la fecha de recepción (19-11-2026, PN-60).

Yesid: «quitar lo de las fechas mejor que no sea obligatorio colocarla en su
lugar como yo subo el excel ya deberia leer la fecha y traerla
automaticamente». Cambia PN-55, del mismo día.

- El campo ya no dice «obligatoria» ni lo exige, y explica qué pasa si se deja
  vacío.
- La vista previa muestra, como información (escapada), cuántas filas
  encontraron la fecha en el libro; el botón de procesar no depende de ella.

El motor: `tests/test_api/test_importacion_masiva_sin_fecha_la_toma_del_libro.py`.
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
        "filas_sin_fecha_recepcion": 0,
        "filas_con_fecha_del_libro": 0,
        "aviso_fecha_recepcion": "",
        "ok_para_procesar": True,
    }
    base.update(campos)
    return base


class TestElFormulario:
    def test_el_campo_ya_no_es_obligatorio_y_dice_que_pasa_si_queda_vacio(self):
        assert '<label for="im-fecha-rec">Fecha recepción</label>' in HTML
        assert (
            '<input type="date" id="im-fecha-rec" aria-describedby="im-fecha-rec-ayuda"/>' in HTML
        )
        assert "Fecha recepción (obligatoria)" not in HTML
        assert "Si la deja vacía, el motor la toma del libro de recepción de cada factura." in HTML


class TestLaVistaPrevia:
    def test_sin_la_fecha_informa_y_deja_procesar(self):
        html = _vista_previa(
            _datos(
                filas_sin_fecha_recepcion=2,
                filas_con_fecha_del_libro=1,
                aviso_fecha_recepcion="Sin «Fecha recepción», el motor la busca <b>x</b>.",
            )
        )
        assert '<div class="im-falta-fecha" role="status">📅 ' in html
        assert "el motor la busca &lt;b&gt;x&lt;/b&gt;." in html
        assert "confirmarImportMasiva()" in html
        assert "✅ Confirmar y procesar 2 glosas" in html

    def test_con_la_fecha_no_dice_nada(self):
        html = _vista_previa(_datos())
        assert "im-falta-fecha" not in html
        assert "confirmarImportMasiva()" in html

    def test_sin_filas_validas_dice_lo_de_siempre(self):
        html = _vista_previa(_datos(filas_validas=0, ok_para_procesar=False))
        assert ">No hay filas válidas para procesar</button>" in html
        assert "Falta la fecha de recepción del lote" not in HTML

    def test_el_aviso_usa_los_colores_del_sistema_de_diseno(self):
        i = HTML.index(".im-falta-fecha{")
        regla = HTML[i : HTML.index("}", i)]
        assert "var(--sds-amber-bg" in regla and "var(--sds-amber," in regla
