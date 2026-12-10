"""El resultado avisa cuando el texto mandó otra etapa que la marcada (P-105, 09-12-2026).

LA PREGUNTA (P-105, 20-10-2026). Si se escoge «Inicial» y el texto dice que es
ratificación («RATIFICA», «MANTIENE LA GLOSA», «RESPUESTA A CONCILIACIÓN»), ¿cuál manda?
Hoy manda el texto (Caso Q, 02-09). La pantalla manda «Inicial» por defecto, así que el
servidor no distingue si se escogió o si quedó así.

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «R: de acuerdo con las 54. Hágalas con su
prueba y en PR en borrador». P-105 se queda así, con un aviso de que se tomó como
ratificación.

LO QUE HACE. El motor no cambia: sigue mandando el texto. La pantalla guarda con el
resultado la etapa que se marcó en el formulario (`_etapa_marcada`, solo en la página:
el servidor no la devuelve, y el contrato congelado de «Analizar» no cambia). El letrero
de la cabecera, que ya decía «⚠️ ETAPA: RATIFICACIÓN DETECTADA», ahora dice además «se tomó
como ratificación, aunque se marcó «Inicial»», y al pasar el mouse explica por qué y qué
hacer si no lo es.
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


def _en_node(resultados: list[dict]) -> list[str]:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("_avisoDeLaEtapa")
        + f"var rs = {json.dumps(resultados)};"
        + "console.log(JSON.stringify(rs.map(_avisoDeLaEtapa)));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_el_aviso_dice_que_se_tomo_como_ratificacion():
    inicial, ratif_marcada_inicial, respuesta_conciliacion, ratif_marcada_ratif, sin_marca = (
        _en_node(
            [
                {"etapa_procesal": "INICIAL", "_etapa_marcada": "INICIAL"},
                {"etapa_procesal": "RATIFICACION", "_etapa_marcada": "INICIAL"},
                {"etapa_procesal": "CONCILIACION", "_etapa_marcada": "RESPUESTA"},
                {"etapa_procesal": "RATIFICACION", "_etapa_marcada": "RATIFICACION"},
                {"etapa_procesal": "RATIFICACION"},
            ]
        )
    )
    # Inicial y tomada como inicial: no hay letrero, como antes.
    assert inicial == ""
    # Marcada «Inicial», el texto dice ratificación: el aviso lo dice.
    assert "ETAPA: RATIFICACIÓN DETECTADA" in ratif_marcada_inicial
    assert "se tomó como ratificación, aunque se marcó «Inicial»" in ratif_marcada_inicial
    assert "Manda el texto" in ratif_marcada_inicial
    assert "corrija el texto de la glosa y vuelva a analizar" in ratif_marcada_inicial
    # La conciliación también, con su nombre y el del botón que se marcó.
    assert "ETAPA: CONCILIACIÓN DETECTADA" in respuesta_conciliacion
    assert "se tomó como conciliación, aunque se marcó «Respuesta»" in respuesta_conciliacion
    # Marcada como ratificación, o sin saber qué se marcó: el letrero de siempre.
    letrero = '<span class="pill pill-etapa">⚠️ ETAPA: RATIFICACIÓN DETECTADA</span>'
    assert ratif_marcada_ratif == letrero
    assert sin_marca == letrero


def test_la_cabecera_usa_el_aviso():
    cabecera = _funcion("pintarCabeceraResultado")
    assert "+_avisoDeLaEtapa(d)" in cabecera


def test_analizar_guarda_la_etapa_que_se_marco_antes_de_pintar():
    analizar = HTML[HTML.index("async function analizar(modoOverride){") :]
    analizar = analizar[: analizar.index("\n}\n")]
    i_envio = analizar.index("fd.append('etapa',")
    i_marca = analizar.index("d._etapa_marcada = String(fd.get('etapa') || '')")
    i_ultimo = analizar.index("lastResult=d;", i_marca)
    i_pinta = analizar.index("renderResult(d);", i_marca)
    assert i_envio < i_marca < i_ultimo < i_pinta


def test_la_etapa_marcada_no_viaja_al_servidor_en_la_respuesta():
    """Es un dato de la página: el servidor no la devuelve, y el contrato de
    «Analizar» (tests/golden/contrato_de_analizar.json) no la conoce."""
    contrato = (
        Path(__file__).resolve().parents[2] / "tests" / "golden" / "contrato_de_analizar.json"
    ).read_text(encoding="utf-8")
    assert "_etapa_marcada" not in contrato
    from app.models.schemas import GlosaResult

    assert "_etapa_marcada" not in GlosaResult.model_fields
