"""«Importar recepción» dice cuántas devoluciones trae el libro (18-11-2026, PN-45).

Yesid: «tiene que identificar las devoluciones y las glosas por eso el excel
biene con sus hojas donde detalla las ratificadas las glosas y las
devoluciones».

Con el libro del 17-11-2026 la pantalla mostraba 26 avisos rojos «Fila N:
fechas VENCE/RECEPCION inválidas», uno por cada devolución. El motor ya las
reconoce (`tests/test_services/test_las_devoluciones_no_son_glosas.py`); aquí se
cuida lo que pinta la pantalla, con su función corrida en node y con el
resumen de una importación de verdad.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.recepcion_service import RecepcionService
from tests.test_services.test_las_devoluciones_no_son_glosas import (  # noqa: F401 — fixture
    _como_el_del_17_11,
    _glosa,
    _libro,
    db,
)

PAGINA = (Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html").read_text(
    encoding="utf-8"
)


def _funcion(nombre: str) -> str:
    i = PAGINA.index(f"function {nombre}(")
    return PAGINA[i : PAGINA.index("\n}\n", i) + 3]


def _pintar(resumen: dict) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("esc")
        + _funcion("htmlDevoluciones")
        + f"process.stdout.write(JSON.stringify(htmlDevoluciones({json.dumps(resumen)})));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_dice_cuantas_son_con_su_causal_y_que_no_son_glosas(db):  # noqa: F811
    resumen = RecepcionService(db).procesar_excel(_como_el_del_17_11()).to_dict()
    html = _pintar(resumen)
    assert html.startswith('<div id="devoluciones-aviso"')
    assert (
        "<b>El libro trae 2 devoluciones (hoja DEVOLUCIONES). Causales: DE1601 (1), DE5601 (1). "
        "No son glosas: no entraron a la bandeja y el motor no les arma respuesta de glosa. Se "
        "trabajan aparte.</b>" in html
    )
    # Cada una con su factura, su entidad, su causal y su vencimiento.
    assert "<li>HUS0000560001 — S230011 - MUTUAL SER EPS — DE1601 — vence 2026-12-04</li>" in html
    assert "HUS0000560002" in html and "DE5601" in html


def test_dice_las_que_vienen_marcadas_en_la_hoja_de_glosas(db):  # noqa: F811
    resumen = RecepcionService(db).procesar_excel(_como_el_del_17_11()).to_dict()
    html = _pintar(resumen)
    assert "1 fila de la hoja de glosas viene marcada «S» en «DEVOLUCION S/N»" in html
    assert "revísela antes de enviarla." in html


def test_solo_las_marcadas_sin_hoja_de_devoluciones(db):  # noqa: F811
    libro = _libro(inicial=[_glosa("HUS0000570001", "200001", devolucion="S")], devoluciones=None)
    html = _pintar(RecepcionService(db).procesar_excel(libro).to_dict())
    assert "El libro trae" not in html and "<ul" not in html
    assert "1 fila de la hoja de glosas viene marcada «S»" in html


@pytest.mark.parametrize("resumen", [{}, None, {"devoluciones": 0, "devoluciones_aviso": ""}])
def test_sin_devoluciones_no_pinta_nada(resumen):
    assert _pintar(resumen) == ""


def test_con_muchas_muestra_ocho_y_dice_cuantas_mas():
    detalle = [
        {"factura": f"HUS00005600{n:02d}", "entidad": "ENTIDAD", "causal": "DE1601", "vence": None}
        for n in range(26)
    ]
    html = _pintar(
        {
            "devoluciones": 26,
            "devoluciones_aviso": "El libro trae 26 devoluciones (hoja DEVOLUCIONES).",
            "devoluciones_detalle": detalle,
        }
    )
    assert html.count("<li>") == 8 and "… y 18 más." in html
    assert "vence" not in html  # sin fecha de vencimiento no se inventa el renglón


def test_lo_que_viene_del_libro_va_escapado():
    """La entidad y la factura salen de un Excel que llena una persona."""
    html = _pintar(
        {
            "devoluciones": 1,
            "devoluciones_aviso": 'aviso <img src=x onerror="alert(1)">',
            "devoluciones_detalle": [
                {"factura": "<b>X</b>", "entidad": '"><script>x</script>', "causal": "DE1601"}
            ],
            "marcadas_devolucion_aviso": "<i>marcadas</i>",
        }
    )
    assert "<img" not in html and "<script>" not in html and "<i>marcadas</i>" not in html
    assert "&lt;img" in html and "&lt;b&gt;X&lt;/b&gt;" in html


def test_la_pantalla_lo_pinta_al_mostrar_el_resultado():
    i = PAGINA.index("function mostrarResultado(d){")
    cuerpo = PAGINA[i : PAGINA.index("\n}\n", i)]
    assert "om.innerHTML += htmlDevoluciones(d);" in cuerpo
    # Va después de las glosas ya contestadas y antes de los errores.
    assert (
        cuerpo.index("htmlContestadasParaRevisar(d)")
        < cuerpo.index("htmlDevoluciones(d)")
        < cuerpo.index("const errs = document.getElementById('errores');")
    )


def test_usa_los_colores_del_sistema_de_diseno():
    css = (Path(__file__).resolve().parents[2] / "static" / "sinac-ds.css").read_text(
        encoding="utf-8"
    )
    aviso = _funcion("htmlDevoluciones")
    for token in ("--sds-blue-50", "--sds-blue-700", "--sds-blue-900"):
        assert token in aviso and f"{token}:" in css
