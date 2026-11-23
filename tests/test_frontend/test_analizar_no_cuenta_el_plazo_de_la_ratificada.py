"""«Analizar» no cuenta el plazo de una ratificada con la fecha conservada
(18-11-2026, MC-24).

Yesid, sobre qué se conserva de la primera respuesta cuando la glosa llega
ratificada: «todo porque es lo que se va a llevar a conciliar». Desde ese día
la fecha en que se radicó la factura no se borra de la glosa.

Al abrir una glosa guardada, «Analizar» llena «F. Radicación» y «F. Recepción»
con lo guardado, y con esas dos fechas el motor cuenta el plazo. En una glosa
que pasó por la hoja de ratificadas la recepción ya es la de la ratificación:
con la radicación conservada la cuenta daba 36 días hábiles, y la pastilla y el
motor decían «extemporánea» de una glosa que llegó a los 7. El motor dice cuál
fecha cuenta (`radicacion_para_el_plazo`,
`tests/test_api/test_al_ratificar_se_conserva_todo.py`); aquí se cuida que la
pantalla use esa y no la guardada.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
GUARDADA = "2026-08-28T00:00:00"


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _fecha(tmp_path: Path, glosa) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = tmp_path / "guion.js"
    guion.write_text(
        _funcion("paRadicacionParaElPlazo")
        + f"\nconsole.log(JSON.stringify(paRadicacionParaElPlazo({json.dumps(glosa)})));",
        encoding="utf-8",
    )
    r = subprocess.run(["node", str(guion)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_que_paso_por_la_hoja_de_ratificadas_va_sin_fecha(tmp_path):
    glosa = {"fecha_radicacion_factura": GUARDADA, "radicacion_para_el_plazo": None}
    assert _fecha(tmp_path, glosa) == ""


def test_la_glosa_corriente_va_con_su_fecha(tmp_path):
    glosa = {"fecha_radicacion_factura": GUARDADA, "radicacion_para_el_plazo": "2026-08-28"}
    assert _fecha(tmp_path, glosa) == "2026-08-28"


def test_con_un_motor_viejo_vale_la_fecha_guardada(tmp_path):
    """La pantalla puede cargar antes de que el motor se actualice."""
    assert _fecha(tmp_path, {"fecha_radicacion_factura": GUARDADA}) == GUARDADA


@pytest.mark.parametrize("glosa", [None, {}, {"radicacion_para_el_plazo": ""}])
def test_sin_dato_no_revienta(tmp_path, glosa):
    assert _fecha(tmp_path, glosa) == ""


def test_el_campo_del_plazo_se_llena_con_esa_fecha():
    i = HTML.index("async function responderGlosa(id){")
    abrir = HTML[i : HTML.index("\n}\n", i)]
    assert "setFecha('f-rad', paRadicacionParaElPlazo(g));" in abrir
    # La guardada, leída a secas, ya no llena el campo que cuenta el plazo.
    assert "setFecha('f-rad', g.fecha_radicacion_factura);" not in HTML
    # La recepción sigue como estaba.
    assert "setFecha('f-rec', g.fecha_recepcion);" in abrir


def test_la_ficha_de_la_bandeja_sigue_mostrando_la_fecha_guardada():
    """Se conserva para verla: lo único que cambia es que no cuenta el plazo."""
    assert (
        "datoFicha('Radicación de la factura', c.fecha_radicacion_factura ? "
        "V2.fechaDia(c.fecha_radicacion_factura) : '')" in BANDEJA
    )
