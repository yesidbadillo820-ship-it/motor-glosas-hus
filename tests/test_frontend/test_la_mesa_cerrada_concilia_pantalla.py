"""La pantalla del cierre de la mesa dice qué pasa con las glosas (19-11-2026, PN-49).

Yesid, sobre P-113, escogió «CONCILIADA + valor del acta»: «La glosa pasa a
CONCILIADA y su valor aceptado queda el que aceptó el hospital en el acta».

- Antes de cerrar, la pregunta lo dice: es plata, y no se cambia en silencio.
- Al cerrar, el aviso dice cuántas glosas quedaron conciliadas, cuántas siguen
  como estaban (renglones sin decidir) y de cuáles hay que revisar la nota
  crédito.

Por dentro: `tests/test_services/test_la_mesa_cerrada_concilia_la_glosa.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")

_PESOS = (
    "function fmtCOP(v){ return '$ ' + String(Math.round(Number(v)||0))"
    ".replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }\n"
)


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _texto(glosas) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _PESOS
        + _funcion("mesaTextoDeLasGlosas")
        + f"process.stdout.write(JSON.stringify(mesaTextoDeLasGlosas({json.dumps(glosas)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestAntesDeCerrar:
    def test_la_pregunta_dice_que_las_glosas_quedan_conciliadas(self):
        cerrar = _funcion("mesaCerrar")
        assert (
            "confirm(mesaAvisoAlCerrar(MESA.resumen) + MESA_AVISO_GLOSAS_AL_CERRAR + "
            "'¿Cerrar la mesa?" in cerrar
        )
        i = HTML.index("var MESA_AVISO_GLOSAS_AL_CERRAR = ")
        aviso = HTML[i : HTML.index(";\n", i)]
        assert "quedan CONCILIADAS" in aviso
        assert "lo que aceptó el hospital en el acta (al responder y en la mesa)" in aviso
        assert "Las que tienen renglones sin decidir siguen como están." in aviso


class TestAlCerrar:
    def test_cuantas_quedaron_conciliadas_y_con_cuanto(self):
        assert _texto({"conciliadas": 3, "valor_aceptado": 450000, "con_pendientes": 0}) == (
            "3 glosas del motor quedaron CONCILIADAS, con lo que aceptó el hospital en el acta "
            "($ 450.000 en total)."
        )
        assert _texto({"conciliadas": 1, "valor_aceptado": 0}).startswith(
            "1 glosa del motor quedó CONCILIADA"
        )

    def test_las_que_siguen_como_estaban(self):
        assert _texto({"conciliadas": 0, "con_pendientes": 2}) == (
            "2 glosas siguen como estaban: tienen renglones sin decidir."
        )
        assert _texto({"con_pendientes": 1}) == (
            "1 glosa sigue como estaba: tiene renglones sin decidir."
        )

    def test_la_nota_credito_que_hay_que_revisar(self):
        texto = _texto(
            {
                "conciliadas": 1,
                "valor_aceptado": 150000,
                "revisar_la_nota": [{"glosa_id": 12, "nota": "NC-77"}],
            }
        )
        assert texto.endswith("Revise la nota crédito de la glosa #12 (NC-77): lo aceptado cambió.")

    @pytest.mark.parametrize("glosas", [None, {}, {"conciliadas": 0, "con_pendientes": 0}])
    def test_un_motor_viejo_o_sin_glosas_no_dice_nada(self, glosas):
        assert _texto(glosas) == ""

    def test_se_pinta_escapado_y_con_su_aviso_si_fallo(self):
        cerrar = _funcion("mesaCerrar")
        assert "if(deLasGlosas) msg += ' ' + escHtml(deLasGlosas);" in cerrar
        assert "if(d.aviso_glosas) msg += ' ' + escHtml(d.aviso_glosas);" in cerrar
        assert "(d.aviso_memoria || d.aviso_glosas) ? 'auto-error' : 'auto-ok'" in cerrar
