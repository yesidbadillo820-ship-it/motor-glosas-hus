"""El visor de JSON (RIPS) del Centro de Automatización cuenta bien.

07-10-2026. El resumen del RIPS dice cuántos servicios hay por tipo y cuánto
suman sus vrServicio. Esos números se usan para cotejar contra la factura, así
que se prueban con las funciones REALES de la página, corridas en node.

El resumen del XML de la DIAN necesita DOMParser, que node no trae: ese se
comprobó en un navegador de verdad (Chromium) con un AttachedDocument que
trae la factura adentro.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TEXTO = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

# Lo mínimo de la página que usan las funciones probadas.
_STUBS = r"""
function escHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtCOP(v){ return '$' + Math.round(v); }
"""


def _fuente_de(nombre: str) -> str:
    m = re.search(r"\nfunction " + nombre + r"\([^)]*\)\s*\{", TEXTO)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", TEXTO[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return TEXTO[m.start() : m.end() + fin.end()]


def _correr(expresion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = "\n".join(
        [
            _STUBS,
            _fuente_de("visorPlata"),
            _fuente_de("visorResumenRips"),
            _fuente_de("visorRutaTexto"),
            f"console.log(JSON.stringify({expresion}));",
        ]
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló:\n{r.stderr[:600]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


RIPS = {
    "numDocumentoIdObligado": "900000001",
    "numFactura": "HUS0000999001",
    "usuarios": [
        {
            "servicios": {
                "consultas": [
                    {"codConsulta": "890201", "vrServicio": 45000, "numAutorizacion": "A1"}
                ],
                "procedimientos": [
                    {"codProcedimiento": "871121", "vrServicio": 120000, "numAutorizacion": ""},
                    {"codProcedimiento": "903841", "vrServicio": 15000},
                ],
            }
        },
        {"servicios": {"medicamentos": [{"vrServicio": 8250.5, "numAutorizacion": "A2"}]}},
        {"servicios": {}},  # usuario sin servicios: cuenta como usuario, no rompe
    ],
}


class TestResumenRips:
    def test_cuenta_y_suma_por_tipo(self):
        html = _correr(f"visorResumenRips({json.dumps(RIPS)})")
        assert "RIPS de la factura HUS0000999001" in html
        assert "3 usuario(s) · 4 servicio(s)" in html
        # Procedimientos: 2 servicios, $135000, y 2 sin número de autorización
        # (uno vacío y uno que no lo trae).
        fila = re.search(r"<tr><td>Procedimientos</td>(.*?)</tr>", html).group(1)
        assert re.findall(r'<td class="num">([^<]*)', fila) == ["2", "$135000", "2"]
        # El total con centavos se muestra también exacto, para cotejarlo.
        assert "exacto: 188250,50" in html

    def test_si_no_es_un_rips_no_inventa_resumen(self):
        assert _correr('visorResumenRips({"numFactura": "X"})') == ""
        assert _correr("visorResumenRips([1, 2, 3])") == ""
        assert _correr("visorResumenRips(null)") == ""

    def test_un_vrservicio_que_no_es_numero_no_daña_la_suma(self):
        rips = {
            "numFactura": "F",
            "usuarios": [
                {"servicios": {"consultas": [{"vrServicio": "abc"}, {"vrServicio": 100}]}}
            ],
        }
        html = _correr(f"visorResumenRips({json.dumps(rips)})")
        assert "2 servicio(s)" in html and "suma de vrServicio: <b>$100</b>" in html


class TestPlataYRuta:
    def test_sin_centavos_no_se_agrega_nada(self):
        assert _correr("visorPlata(45000)") == "$45000"
        assert "exacto" not in _correr("visorPlata('188250.00')")
        assert _correr("visorPlata('no es plata')") == "—"

    def test_la_ruta_se_lee_como_en_el_archivo(self):
        ruta = ["usuarios", 0, "servicios", "procedimientos", 1, "codProcedimiento"]
        assert (
            _correr(f"visorRutaTexto({json.dumps(ruta)})")
            == "usuarios[0].servicios.procedimientos[1].codProcedimiento"
        )
        assert _correr("visorRutaTexto([])") == "(raíz)"


class TestPantalla:
    def test_el_visor_y_sus_piezas_estan(self):
        assert 'id="visor-zona"' in TEXTO
        for fn in ("visorPintar", "visorAbrirTexto", "visorBuscar", "visorIrA", "visorResumenDian"):
            assert f"function {fn}(" in TEXTO, f"falta {fn}"
        # El toggle de <details> no burbujea: sin la fase de captura, el árbol
        # no pintaría los hijos al abrir un nodo.
        assert "arbol.addEventListener('toggle'" in TEXTO and "}, true);" in TEXTO
