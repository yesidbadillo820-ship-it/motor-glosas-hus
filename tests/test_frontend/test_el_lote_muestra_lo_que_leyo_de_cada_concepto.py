"""«Analizar todos»: «Lo que el motor leyó en la glosa» es del concepto que se analiza (25-11-2026).

Tarea 51. En el lote de la HUS0000577566 (FAMISANAR, 44 conceptos) la espera de cada
concepto mostraba el recuadro «Lo que el motor leyó en la glosa» del concepto ANTERIOR.
Lo que se analizaba sí era lo de la caja (`analizar()` lee `f-glosa`); lo que salía mal
era lo que se veía:
- el lote carga el concepto en la caja y arranca a los 300 ms;
- el recuadro se pone al día 450 ms después de que cambia la caja
  (`paPreviewLiveDebounced`), y su respuesta tarda lo que tarde el servidor;
- la espera (`iniciarNarracion`) copiaba el recuadro que hubiera.

Ahora el lote pone al día el recuadro antes de analizar, el recuadro no pinta una
respuesta que llegó cuando la caja ya tenía otro texto, y la espera solo lo copia si es
del texto que se va a analizar. Las funciones se corren en Node tal como están en la
página, con una pantalla de mentira.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.end()) + 3]


_PANTALLA = r"""
var pintados = [];
var caja = {value: ''};
var entidad = {value: 'FAMISANAR EPS'};
var recuadro = {
  _attr: {}, _clases: {},
  classList: {
    add: function (c) { recuadro._clases[c] = true; },
    remove: function (c) { delete recuadro._clases[c]; },
    contains: function (c) { return !!recuadro._clases[c]; },
  },
  setAttribute: function (k, v) { recuadro._attr[k] = v; },
  getAttribute: function (k) { return k in recuadro._attr ? recuadro._attr[k] : null; },
};
var document = {getElementById: function (id) {
  return {'f-glosa': caja, 'eps-sel': entidad, 'pa-preview-vivo': recuadro}[id] || null;
}};
function authH() { return {}; }
function _paPreviewPanel() { return recuadro; }
function paRenderPreview(d) { pintados.push(d.codigo); }
var _paLastPreviewText = '';
// El servidor contesta cuando se le diga: así se ve qué pasa si la caja cambió antes.
var pendientes = [];
function fetch(url, op) {
  var texto = JSON.parse(op.body).texto;
  return new Promise(function (r) {
    pendientes.push(function () {
      r({ok: true, json: async function () { return {detectado: true, codigo: texto.slice(0, 6)}; }});
    });
  });
}
"""


def _correr(paso: str, tmp_path: Path) -> dict:
    guion = (
        _PANTALLA
        + _funcion("_paClaveActual")
        + _funcion("paPreviewLive")
        + "\n(async function(){\n"
        + paso
        + "\nprocess.stdout.write(JSON.stringify({pintados: pintados, clave: recuadro.getAttribute('data-clave'),"
        + " activo: recuadro.classList.contains('active'), actual: _paClaveActual()}));\n})();\n"
    )
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)], capture_output=True, text=True, timeout=60, check=False
    )
    assert r.returncode == 0, f"La pantalla reventó:\n{r.stderr[-2000:]}"
    return json.loads(r.stdout)


_ESPERAR = "await new Promise(function (r) { setImmediate(r); });"


class TestElRecuadro:
    def test_pinta_el_concepto_y_guarda_de_que_texto_es(self, tmp_path):
        r = _correr(
            "caja.value = 'TA0201 - CONCEPTO 42';\nvar p = paPreviewLive();\n"
            + _ESPERAR
            + "\npendientes.shift()();\nawait p;",
            tmp_path,
        )
        assert r["pintados"] == ["TA0201"]
        assert r["activo"] is True
        assert r["clave"] == r["actual"]

    def test_la_respuesta_que_llega_tarde_no_pinta_el_concepto_anterior(self, tmp_path):
        """El lote carga el 43 mientras el servidor todavía contesta el 42."""
        r = _correr(
            "caja.value = 'TA0201 - CONCEPTO 42';\nvar p = paPreviewLive();\n"
            + _ESPERAR
            + "\ncaja.value = 'CO0701 - CONCEPTO 43';\npendientes.shift()();\nawait p;",
            tmp_path,
        )
        assert r["pintados"] == []
        assert r["clave"] is None

    def test_el_siguiente_si_se_pinta(self, tmp_path):
        r = _correr(
            "caja.value = 'TA0201 - CONCEPTO 42';\nvar p = paPreviewLive();\n"
            + _ESPERAR
            + "\ncaja.value = 'CO0701 - CONCEPTO 43';\npendientes.shift()();\nawait p;"
            + "\nvar q = paPreviewLive();\n"
            + _ESPERAR
            + "\npendientes.shift()();\nawait q;",
            tmp_path,
        )
        assert r["pintados"] == ["CO0701"]
        assert r["clave"] == r["actual"]


class TestLaEsperaYElLote:
    def test_la_espera_solo_copia_el_recuadro_del_texto_que_se_analiza(self):
        cuerpo = _funcion("iniciarNarracion")
        i = cuerpo.index("var _alDia = ")
        assert "_prev.getAttribute('data-clave') === _paClaveActual()" in cuerpo[i : i + 200]
        assert "(_prev && _alDia && _prev.classList.contains('active'))" in cuerpo

    def test_el_lote_pone_al_dia_el_recuadro_antes_de_analizar(self):
        cuerpo = _funcion("procesarConceptosSecuencial")
        al_dia = cuerpo.index("try{ await paPreviewLive(); }")
        assert cuerpo.index("cargarConceptoDeFactura(key);") < al_dia
        assert al_dia < cuerpo.index("var _pintoAlgo = await analizar();")
        # Y no queda una actualización vieja pendiente.
        assert "clearTimeout(_paPreviewTimer)" in cuerpo[al_dia - 200 : al_dia]
