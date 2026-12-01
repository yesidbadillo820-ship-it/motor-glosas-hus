"""«Subir Excel»: el botón «⬇ MASIVO para el Ing.» (01-12-2026).

Yesid: «SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID EN EL MOTOR», y «dale, hágalo
primero». El servicio y las rutas se prueban en `tests/test_services/test_masivo_del_ing.py`
y `tests/test_api/test_masivo_del_ing_api.py`. Aquí se corren en node las funciones de la
pantalla que dicen qué trae el ZIP y qué ya salió, y se mira el cableado.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-entrada.js").read_text(encoding="utf-8")

_ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var COORD = true;
var V2 = {
  num: function(n){ return String(n); },
  cop: function(v){ return '$ ' + v; },
  vacio: function(t, p){ return '<div class="vacio">' + t + ' · ' + p + '</div>'; },
  icono: function(n){ return '[' + n + ']'; },
  esCoordinacion: function(){ return COORD; }
};
function fechaHora(iso){ return iso ? 'FECHA(' + iso + ')' : '—'; }
"""


def _funcion(nombre: str) -> str:
    i = JS.index(f"  function {nombre}(")
    return JS[i : JS.index("\n  }\n", i) + 5]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", _ENTORNO + guion],
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _resumen(cabeceras: dict) -> dict:
    return _node(
        _funcion("resumenMasivo")
        + f"var C = {json.dumps(cabeceras)};"
        + "process.stdout.write(JSON.stringify(resumenMasivo(function (k) { return C[k] || ''; })));"
    )


def test_el_aviso_dice_que_trae_el_zip():
    r = _resumen(
        {
            "X-Masivo-Facturas": "54",
            "X-Masivo-Renglones": "122",
            "X-Masivo-Archivos": "1",
            "X-Masivo-Entidades": "1",
            "X-Masivo-Por-Revisar": "6",
            "X-Masivo-Facturas-Por-Revisar": "4",
            "X-Masivo-Ya-Salieron": "2",
        }
    )
    assert r["tipo"] == "ok"
    assert r["texto"].startswith("MASIVO listo: 54 facturas (122 ítems) en 1 archivo(s)")
    assert "6 renglones de 4 facturas quedaron en el REVISAR" in r["texto"]
    assert "2 facturas ya habían salido en un MASIVO anterior" in r["texto"]


def test_sin_facturas_listas_lo_dice_y_no_es_un_exito():
    r = _resumen({"X-Masivo-Facturas": "0", "X-Masivo-Por-Revisar": "3"})
    assert r["tipo"] == "aviso"
    assert "Ninguna factura tiene listos todos sus renglones" in r["texto"]


def test_si_la_comprobacion_encontro_algo_es_un_error():
    r = _resumen({"X-Masivo-Facturas": "3", "X-Masivo-Quejas": "1"})
    assert r["tipo"] == "error" and "Lea el LEAME antes de mandarlo" in r["texto"]


def test_lo_que_ya_salio_se_lista_con_fecha_y_quien():
    html = _node(
        _funcion("masivosAnterioresHtml")
        + "process.stdout.write(JSON.stringify(masivosAnterioresHtml(["
        + '{"en": "2026-12-01T15:00:00+00:00", "por": "<b>Coord</b>", "facturas": 3}])));'
    )
    assert "FECHA(2026-12-01T15:00:00+00:00) (&lt;b&gt;Coord&lt;/b&gt;), 3 facturas" in html
    assert "no van otra vez" in html
    assert (
        _node(
            _funcion("masivosAnterioresHtml")
            + "process.stdout.write(JSON.stringify(masivosAnterioresHtml([])));"
        )
        == ""
    )


def _como_va(coord: bool) -> str:
    var = re.search(r"  var PESTANA_DEL_GRUPO = \{[^}]*\};\n", JS).group(0)
    avance = {
        "disponible": True,
        "contado_en": "2026-12-01T15:30:00+00:00",
        "grupos": [{"clave": "listo", "nombre": "LISTO", "explicacion": "Listo."}],
        "entidades": [
            {
                "entidad": "DISPENSARIO",
                "glosas": 1,
                "valor": 1.0,
                "cuentas": {"listo": 1},
                "valores": {"listo": 1.0},
            }
        ],
        "total": {"entidad": "TOTAL", "glosas": 1, "cuentas": {"listo": 1}, "valores": {}},
        "en_el_motor": 1,
    }
    return _node(
        var
        + "".join(_funcion(n) for n in ("enlaceBandeja", "celdaComoVa", "comoVaHtml"))
        + f"COORD = {json.dumps(coord)};"
        + f"process.stdout.write(JSON.stringify(comoVaHtml({json.dumps(avance)})));"
    )


def test_el_boton_del_libro_es_de_coordinacion():
    assert 'id="eu-masivo-libro"' in _como_va(True)
    assert "MASIVO para el Ing." in _como_va(True)
    assert "eu-masivo-libro" not in _como_va(False)


def test_el_cableado_de_la_pantalla():
    # El botón de cada libro y el del export suelto abren la misma ventana.
    assert "if (masivo) masivo.onclick = function () { ventanaMasivo(d); };" in JS
    assert "if (masivoExport) masivoExport.onclick = function () { ventanaMasivo(null); };" in JS
    assert "api('/entrada-unica/procesos/' + d.id + '/masivo-del-ing', {" in JS
    assert "api('/entrada-unica/masivo-del-ing', { method: 'POST', body: fd, blob: true })" in JS
    assert "incluir_ya_salieron: !!(form.incluir && form.incluir.checked)" in JS
    assert "fecha_cargue: form.fecha.value || null" in JS
    # Mientras arma: el botón lo dice; si falla, el error del motor queda en la ventana.
    assert "b.textContent = 'Armando el MASIVO…';" in JS
    assert "err.textContent = (ex && ex.message) || String(ex);" in JS
    assert "V2.aviso(res.texto, res.tipo, 15000);" in JS
    # La ventana recuerda lo de las médicas (DS-28): el motor no ve DGH.
    assert "saque las facturas que las médicas ya trabajaron en DGH" in JS
