"""La cabecera del resultado dice qué es cada dato (26-10-2026, GL-6763).

Yesid vio, debajo de «Tarifa pactada», un renglón «DEFENSA TÉCNICA: PACIENTE NO
IDENTIFICADO EN LOS SOPORTES» con «N/A», «Fechas no ingresadas» y «$ 50.000»:
era la cabecera del resultado, con los datos sin rótulo. El «N/A» era el código
de glosa que el texto no traía, y «Fechas no ingresadas» salía en verde.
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


def _cabecera(d: dict) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    # P-105 (09-12-2026): la cabecera pinta el aviso de la etapa con
    # `_avisoDeLaEtapa`; sin ella, Node no encuentra la función.
    guion = (
        "var window = {USER_ROL: ''};"
        + _funcion("escHtml")
        + _funcion("_avisoDeLaEtapa")
        + _funcion("pintarCabeceraResultado")
        + f"console.log(JSON.stringify(pintarCabeceraResultado({json.dumps(d)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


GL_6763 = {
    "resumen": "DEFENSA TÉCNICA: PACIENTE NO IDENTIFICADO EN LOS SOPORTES",
    "paciente": "PACIENTE NO IDENTIFICADO EN LOS SOPORTES",
    "codigo_glosa": "N/A",
    "mensaje_tiempo": "Fechas no ingresadas",
    "color_tiempo": "bg-slate-500",
    "valor_objetado": "$ 50.000",
}


def test_cada_dato_con_su_nombre():
    h = _cabecera(GL_6763)
    assert "Sin código de glosa" in h and ">N/A<" not in h
    assert "Términos: Fechas no ingresadas" in h
    assert "Valor objetado: $ 50.000" in h
    assert "Paciente: no identificado en los soportes" in h
    assert "DEFENSA TÉCNICA: PACIENTE NO IDENTIFICADO" not in h


def test_el_color_de_los_terminos_es_el_que_manda_el_motor():
    assert "pill-time ok" not in _cabecera(GL_6763)
    assert "pill-time ok" in _cabecera({**GL_6763, "color_tiempo": "bg-emerald-500"})
    rojo = _cabecera({**GL_6763, "color_tiempo": "bg-red-600"})
    assert "pill-time" in rojo and "pill-time ok" not in rojo
    viejo = _cabecera({**GL_6763, "color_tiempo": None, "mensaje_tiempo": "EXTEMPORÁNEA"})
    assert "pill-time ok" not in viejo


def test_con_codigo_y_paciente():
    h = _cabecera({**GL_6763, "codigo_glosa": "TA0201", "paciente": "<b>ANA</b>"})
    assert "Código TA0201" in h and "&lt;b&gt;ANA&lt;/b&gt;" in h


def test_render_result_la_usa():
    i = HTML.index("function renderResult(")
    cuerpo = HTML[i : HTML.index("\nfunction ", i + 10)]
    assert "var cabecera = pintarCabeceraResultado(d);" in cuerpo


def test_el_ambar_del_motor_se_ve_como_aviso():
    """POSIBLE EXTEMPORÁNEA … VERIFICAR llega en ámbar: no puede quedar gris."""
    h = _cabecera(
        {**GL_6763, "mensaje_tiempo": "POSIBLE EXTEMPORÁNEA", "color_tiempo": "bg-amber-500"}
    )
    assert "pill-time warn" in h
    assert ".pill-time.warn{" in HTML


def test_la_familia_del_codigo_sigue_dando_su_color():
    js = (Path(__file__).resolve().parents[2] / "static" / "sinac-analizar-pro.js").read_text(
        encoding="utf-8"
    )
    i = js.index("function transformarChips(")
    assert "C[ÓO]DIGO" in js[i : i + 600]


def test_sin_paciente_en_los_soportes_dice_el_de_la_ficha():
    """02-12-2026: decía «no identificado en los soportes» con el nombre en la ficha."""
    h = _cabecera({**GL_6763, "paciente_de_la_ficha": "<b>JUAN</b> FICTICIO"})
    assert "&lt;b&gt;JUAN&lt;/b&gt; FICTICIO (de la ficha; no aparece en los soportes)" in h
    # Si los soportes sí lo nombran, manda ese, y sin la ficha queda como antes.
    h = _cabecera({**GL_6763, "paciente": "ANA", "paciente_de_la_ficha": "JUAN"})
    assert "Paciente: ANA<" in h and "JUAN" not in h
    assert "Paciente: no identificado en los soportes" in _cabecera(GL_6763)
