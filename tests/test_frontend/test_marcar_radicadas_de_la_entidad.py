"""«Radicar respuestas por entidad»: «Ya las radiqué: marcarlas con un GI» (01-12-2026, «la 3»).

El servicio y la ruta se prueban en `tests/test_services/test_radicar_por_entidad.py`.
Aquí se corre en node la ventana (`marcarHtml`) y se mira el cableado: se marcan solo
las facturas que el gestor escoge, con el GI, la evidencia y su confirmación.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")

_ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var V2 = {
  num: function(n){ return String(n); },
  cop: function(v){ return '$ ' + v; },
  hoyISO: function(){ return '2026-12-01'; }
};
"""


def _funcion(nombre: str) -> str:
    i = JS.index(f"  function {nombre}(")
    return JS[i : JS.index("\n  }\n", i) + 5]


def _ventana(listas, gd=None) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    tope = JS[JS.index("  var TOPE_MARCAR") : JS.index(";", JS.index("  var TOPE_MARCAR")) + 1]
    guion = (
        _ENTORNO
        + tope
        + _funcion("marcarHtml")
        + "process.stdout.write(JSON.stringify(marcarHtml({entidad: 'FAMISANAR <EPS>'}, "
        + f"{json.dumps(listas)}, {json.dumps(gd)})));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _listas(n: int) -> list[dict]:
    return [
        {"id": i + 1, "factura": f"HUS00009900{i:02d}", "codigo": "TA0201", "valor": 1000}
        for i in range(n)
    ]


def test_cada_factura_con_su_casilla_y_las_primeras_30_escogidas():
    html = _ventana(_listas(32))
    assert html.count('data-glosa="') == 32
    assert html.count('" checked/>') == 30, "se escogen las primeras 30, el tope"
    assert "HUS0000990000 · TA0201 · $ 1000" in html
    assert "No envía nada." in html
    # La entidad va escapada, en el texto y en la confirmación.
    assert "FAMISANAR &lt;EPS&gt;" in html and "<EPS>" not in html
    assert '<input type="checkbox" name="confirmo" required/>' in html
    assert 'name="archivos" multiple required' in html
    assert 'value="2026-12-01"' in html


def test_propone_el_gi_del_dia_y_dice_de_donde_sale():
    html = _ventana(_listas(2), {"consecutivo": "GI-33-5800-2026", "factura": "HUS0000990077"})
    assert 'value="GI-33-5800-2026"' in html
    assert "Es el GI con que usted radicó hoy la HUS0000990077" in html
    sin = _ventana(_listas(2))
    assert (
        'name="gi" required maxlength="40" autocomplete="off" placeholder="GI-__-____-2026" value=""'
        in sin
    )
    assert "radicó hoy" not in sin


def test_el_cableado():
    assert (
        "if (bm) bm.onclick = function () { marcarRadicadas(cont, ent, listas, d.gi_del_dia); };"
        in JS
    )
    assert (
        "api('/radicacion/entidades/marcar-radicadas', { method: 'POST', body: fd, blob: true })"
        in JS
    )
    for campo in ("entidad", "glosa_ids", "consecutivo", "fecha", "observacion", "confirmo"):
        assert f"fd.append('{campo}'" in JS, campo
    assert "fd.append('archivos', f)" in JS
    # El tope de la pantalla es el del motor.
    from app.services.radicar_por_entidad import TOPE

    assert f"var TOPE_MARCAR = {TOPE};" in JS
    # Solo para quien puede editar, y apagado sin LISTO.
    assert (
        '(V2.puedeEditar()\n            ? \' <button type="button" class="btn-secondary" id="rd-marcar"\''
        in JS
    )
    # Mientras marca lo dice; si falla, el error del motor queda en la ventana.
    assert "b.textContent = 'Marcando y armando la carpeta…';" in JS
    assert "err.textContent = (ex && ex.message) || String(ex);" in JS
    assert ".rd-marcar-lista {" in CSS
