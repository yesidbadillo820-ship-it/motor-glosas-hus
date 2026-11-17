"""Lo que salió en la pantalla al recorrer los pasos que faltaban de la cadena
(17-11-2026): el correo de conciliación y la mesa (pasos 10 y 11).

Yesid, 17-11-2026: «ya lo fusione, sigamos con lo que falta». Lo del motor
está en `tests/test_api/test_lo_que_faltaba_de_la_cadena.py`,
`tests/test_api/test_mesa_la_primera_respuesta_y_el_cierre.py` y en las pruebas
del calendario (`tests/test_services/test_calendario_de_conciliaciones.py`).

Aquí, tres cosas de la página de «Conciliaciones»:

- el panel de un renglón de la mesa muestra la respuesta que se dio a la glosa
  inicial, cuando la glosa llegó después ratificada;
- al cerrar la mesa se avisa también el renglón que reparte de más;
- «Ver qué sale» decía «1 líneas de glosa».
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

ESC_HTML = """
function escHtml(s){
  return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
"""


def _node(guion: str, tmp_path: Path) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(["node", str(archivo)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _funcion(nombre: str) -> str:
    """El código de una función de primer nivel, hasta su llave de cierre."""
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _llamar(tmp_path, nombre: str, *argumentos) -> object:
    args = ", ".join(json.dumps(a) for a in argumentos)
    guion = ESC_HTML + _funcion(nombre) + f"\nconsole.log(JSON.stringify({nombre}({args})));"
    return json.loads(_node(guion, tmp_path))


# ── Paso 11: la respuesta de la glosa inicial, en el panel del renglón ─────


class TestLaPrimeraRespuestaEnElPanel:
    RESPUESTA = "<div>EL VALOR FACTURADO ES LA TARIFA PACTADA</div>"

    def test_se_pinta_con_su_titulo_y_su_nota(self, tmp_path):
        html = _llamar(
            tmp_path,
            "mesaHtmlRespuestaInicial",
            {"respuesta_inicial": {"dictamen": self.RESPUESTA, "nota": "Radicado R-9."}},
        )
        assert "La respuesta que se dio a la glosa inicial" in html
        assert self.RESPUESTA in html  # el escrito, como lo guardó el motor
        assert "Radicado R-9." in html

    def test_la_nota_va_como_texto_y_no_como_codigo(self, tmp_path):
        html = _llamar(
            tmp_path,
            "mesaHtmlRespuestaInicial",
            {"respuesta_inicial": {"dictamen": self.RESPUESTA, "nota": "<img src=x onerror=1>"}},
        )
        assert "<img" not in html.replace(self.RESPUESTA, "") and "&lt;img" in html

    def test_sin_nota_dice_de_donde_salio(self, tmp_path):
        html = _llamar(
            tmp_path, "mesaHtmlRespuestaInicial", {"respuesta_inicial": {"dictamen": "<p>x</p>"}}
        )
        assert "Guardada al llegar la ratificación." in html

    @pytest.mark.parametrize(
        "glosa",
        [None, {}, {"respuesta_inicial": None}, {"respuesta_inicial": {"dictamen": ""}}],
    )
    def test_sin_respuesta_guardada_no_pinta_nada(self, tmp_path, glosa):
        assert _llamar(tmp_path, "mesaHtmlRespuestaInicial", glosa) == ""

    def test_el_panel_la_pone_despues_de_nuestro_dictamen(self):
        panel = _funcion("mesaPintarPanel")
        assert panel.index("Nuestro dictamen") < panel.index("mesaHtmlRespuestaInicial(d.glosa)")
        assert panel.index("mesaHtmlRespuestaInicial(d.glosa)") < panel.index(
            "Soportes de la factura"
        )


# ── Paso 11: lo que se avisa antes de cerrar la mesa ────────────────────────


class TestElAvisoAlCerrarLaMesa:
    def test_con_todo_decidido_y_cuadrado_no_avisa_nada(self, tmp_path):
        assert _llamar(tmp_path, "mesaAvisoAlCerrar", {"sin_repartir": 0, "de_mas": 0}) == ""

    def test_lo_que_queda_sin_decidir_se_sigue_avisando(self, tmp_path):
        aviso = _llamar(tmp_path, "mesaAvisoAlCerrar", {"sin_repartir": 2, "de_mas": 0})
        assert "Quedan 2 renglón(es) sin decidir" in aviso and "ratificados" in aviso

    def test_un_renglon_que_reparte_de_mas(self, tmp_path):
        aviso = _llamar(tmp_path, "mesaAvisoAlCerrar", {"sin_repartir": 0, "de_mas": 1})
        assert aviso == (
            "Hay 1 renglón que reparte más de lo que entró a la mesa: con eso el acta no cuadra. "
        )

    def test_varios_renglones_que_reparten_de_mas(self, tmp_path):
        aviso = _llamar(tmp_path, "mesaAvisoAlCerrar", {"sin_repartir": 0, "de_mas": 3})
        assert "Hay 3 renglones que reparten más de lo que entró a la mesa" in aviso

    def test_las_dos_cosas_a_la_vez(self, tmp_path):
        aviso = _llamar(tmp_path, "mesaAvisoAlCerrar", {"sin_repartir": 1, "de_mas": 1})
        assert aviso.index("sin decidir") < aviso.index("reparte más")

    @pytest.mark.parametrize("resumen", [None, {}])
    def test_un_resumen_de_un_motor_viejo_no_revienta(self, tmp_path, resumen):
        assert _llamar(tmp_path, "mesaAvisoAlCerrar", resumen) == ""

    def test_cerrar_pregunta_con_ese_aviso(self):
        cerrar = _funcion("mesaCerrar")
        assert "confirm(mesaAvisoAlCerrar(MESA.resumen) + " in cerrar


# ── Paso 11: «1 línea de glosa» ────────────────────────────────────────────


class TestCuantasLineasDeGlosa:
    @pytest.mark.parametrize(
        "n, esperado",
        [
            (1, "1 línea de glosa"),
            (2, "2 líneas de glosa"),
            (0, "0 líneas de glosa"),
            (11239, "11239 líneas de glosa"),
            (None, "0 líneas de glosa"),
        ],
    )
    def test_el_singular_y_el_plural(self, tmp_path, n, esperado):
        assert _llamar(tmp_path, "armarCuantasLineas", n) == esperado

    def test_las_dos_frases_de_la_pagina_la_usan(self):
        assert HTML.count("armarCuantasLineas(d.lineas)") == 2
        assert "+ ' líneas de glosa'" not in HTML.replace(_funcion("armarCuantasLineas"), "")
