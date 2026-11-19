"""La pantalla de «Analizar glosa» pide la fecha de recepción (19-11-2026, PN-51).

Yesid, sobre P-207: «"Analizar" no guarda la glosa hasta que tenga la fecha de
recepción». La pantalla lo dice antes de lanzar, en sus tres puertas:
- la guía («¿cuándo se radicó la factura y cuándo nos llegó la glosa?») ya no
  ofrece «Seguir sin este dato» para las fechas, y sin la de recepción no sigue;
- la flecha y «Analizar con IA» (`analizar()`);
- «Analizar todos» los conceptos de una factura, una sola vez antes de empezar.

La de radicación sigue siendo opcional. El motor también lo frena:
`tests/test_api/test_analizar_pide_la_fecha_de_recepcion.py`.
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


def _sin_recepcion(valor: str) -> bool:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        "var document = {getElementById: function(id){ return id === 'f-rec' ? {value: "
        + json.dumps(valor)
        + "} : null; }};\n"
        + _funcion("paFaltaLaRecepcion")
        + "process.stdout.write(JSON.stringify(paFaltaLaRecepcion()));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaFechaQueFalta:
    @pytest.mark.parametrize("valor", ["", "   "])
    def test_sin_fecha_falta(self, valor):
        assert _sin_recepcion(valor) is True

    def test_con_fecha_no_falta(self):
        assert _sin_recepcion("2026-11-10") is False

    def test_el_aviso_dice_por_que(self):
        i = HTML.index("var PA_SIN_RECEPCION = ")
        aviso = HTML[i : HTML.index("\n", i)]
        assert "Falta la fecha de recepción de la glosa" in aviso
        assert "«Analizar glosa» no guarda la glosa" in aviso


class TestLaGuia:
    def test_las_fechas_no_se_saltan(self):
        control = _funcion("paGuiaControl")
        assert "if(p.opcional && p.tipo !== 'fechas'){" in control

    def test_la_ayuda_dice_que_la_de_recepcion_hace_falta(self):
        pasos = _funcion("paGuiaPasos")
        assert "La de recepción hace falta" in pasos
        assert "Si no las tiene a la mano, siga sin ellas." not in HTML

    def test_sin_la_de_recepcion_continuar_no_sigue(self):
        responder = _funcion("paGuiaResponder")
        i = responder.index("else if(p.tipo === 'fechas'){")
        tramo = responder[i : responder.index("d.f_rad = v.rad", i)]
        assert "if(!String(v.rec || '').trim()){" in tramo
        assert "escHtml(PA_SIN_RECEPCION)" in tramo and "return;" in tramo


class TestAnalizar:
    def test_no_lanza_sin_la_fecha(self):
        analizar = _funcion("analizar")
        # Después de la glosa abierta (que se rehace) y antes del texto.
        i_abierta = analizar.index("if(window._glosa_id_actual){")
        i_fecha = analizar.index("if(paFaltaLaRecepcion()){")
        i_texto = analizar.index("if(glosa.length<15){")
        assert i_abierta < i_fecha < i_texto
        tramo = analizar[i_fecha:i_texto]
        assert "window._ultimoErrorAnalisis = 'falta la fecha de recepción de la glosa';" in tramo
        assert "return;" in tramo

    def test_analizar_todos_lo_dice_una_vez_antes_de_empezar(self):
        todos = _funcion("responderTodosLosConceptos")
        assert todos.index("if(paFaltaLaRecepcion()){") < todos.index("if(!confirm(")
