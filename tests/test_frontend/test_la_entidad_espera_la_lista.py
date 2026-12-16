"""El primer concepto de «Analizar todos» no se va sin entidad.

16-12-2026, HUS0000582761 (Dispensario, glosa #10113). «Analizar todos» dejó 23 dictámenes.
El del CL0101, el primer concepto, decía «LA ENTIDAD RESPONSABLE DE PAGO» y «⚠ REVISAR ANTES
DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA». Los otros 22 salieron a nombre del
DISPENSARIO MEDICO BUCARAMANGA. El aviso queda por fuera del escrito: cambiar el escrito no
lo quitaba, y había que volver a analizar.

De dónde salía: al abrir la factura desde la Bandeja (/?responder=<id>) el concepto se carga
a los 120 ms, mientras `loadContratos` todavía arma la lista de entidades. En ese rato el
desplegable solo tiene «OTRA / SIN DEFINIR», `seleccionarEntidadEnDesplegable` no encuentra
con qué y el primer análisis se va sin entidad. Cuando la lista termina, ya nadie vuelve a
poner la del concepto.

El arreglo: la entidad del concepto en pantalla se guarda (`window._entidadDelConcepto`, en
la caja de conceptos y en la glosa abierta desde la Bandeja), `loadContratos` la vuelve a poner
al terminar si el desplegable quedó en «OTRA / SIN DEFINIR», y «Analizar todos» y «Analizar»
esperan la lista antes de leer el desplegable.

Se prueban las funciones de verdad de la página, corridas en Node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TEXTO = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
SCRIPT = "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", TEXTO, re.S))

PLAN = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"
CORTO = "DISPENSARIO MEDICO BUCARAMANGA"
GENERICA = "OTRA / SIN DEFINIR"


def _fuente_de(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + nombre + r"\([^)]*\)\s*\{", SCRIPT)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", SCRIPT[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return SCRIPT[m.start() : m.end() + fin.end()]


ARNES = r"""
function Desplegable(opciones){
  this._opts = []; this.selectedIndex = -1; this._html = '';
  this.innerHTML = opciones.map(function(v){ return '<option value="' + v + '">' + v + '</option>'; }).join('');
}
Object.defineProperty(Desplegable.prototype, 'innerHTML', {
  get: function(){ return this._html; },
  set: function(h){
    this._html = h; this._opts = [];
    var re = /<option value="([^"]*)"/g, m;
    while((m = re.exec(h))) this._opts.push({value: m[1]});
    this.selectedIndex = this._opts.length ? 0 : -1;
  }
});
Object.defineProperty(Desplegable.prototype, 'options', {get: function(){ return this._opts; }});
Object.defineProperty(Desplegable.prototype, 'value', {
  get: function(){ var o = this._opts[this.selectedIndex]; return o ? o.value : ''; },
  set: function(v){ this.selectedIndex = this._opts.findIndex(function(o){ return o.value === v; }); }
});
var _sel = new Desplegable(['OTRA / SIN DEFINIR']);
var _hEps = new Desplegable(['']);
var _otros = {};
global.window = global;
global.document = {getElementById: function(id){
  if(id === 'eps-sel') return _sel;
  if(id === 'h-eps') return _hEps;
  return _otros[id] || (_otros[id] = {innerHTML: '', textContent: ''});
}};
global.authH = function(){ return {}; };
global.escHtml = function(s){ return String(s); };
global.AVISOS = [];
global.avisarNoCargo = function(que){ AVISOS.push(que); };
var _respuestas = {
  '/contratos/': [{eps: 'DISPENSARIO MEDICO', detalles: 'contrato', malla: null}],
  '/contratos/eps-seleccionables': ['SANITAS', 'DISPENSARIO MEDICO', 'FAMISANAR']
};
var _soltar = null;
// Lo que hacen la caja de conceptos y la glosa abierta (`cargarConceptoDeFactura`,
// `responderGlosa`): guardar la entidad del concepto y buscarla en el desplegable.
function ponerConcepto(plan, corto){
  window._entidadDelConcepto = {plan: plan || '', corto: corto || ''};
  return seleccionarEntidadEnDesplegable(plan, corto);
}
global.fetch = function(url){
  return new Promise(function(resolve){
    var dar = function(){ resolve({ok: true, json: function(){ return Promise.resolve(_respuestas[url]); }}); };
    if(url === '/contratos/' && ESPERAR) _soltar = dar; else dar();
  });
};
"""


def _correr(cuerpo: str, *, esperar: bool = False) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        f"var ESPERAR = {json.dumps(esperar)};\n"
        + ARNES
        + "\n".join(
            _fuente_de(n)
            for n in (
                "etiquetaEntidad",
                "seleccionarEntidadEnDesplegable",
                "loadContratos",
            )
        )
        + "\n(async function(){\n"
        + cuerpo
        + "\n})().catch(function(e){ console.log(JSON.stringify({error: String(e)})); });\n"
    )
    salida = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, check=False
    )
    assert salida.returncode == 0, salida.stderr
    linea = salida.stdout.strip().splitlines()[-1]
    datos = json.loads(linea)
    assert "error" not in datos, datos
    return datos


class TestLaListaQueTodaviaCarga:
    def test_el_concepto_cargado_antes_de_la_lista_queda_con_su_entidad(self):
        """El caso de la 582761: el concepto llega antes que la lista de entidades."""
        datos = _correr(
            f"""
            var antes = ponerConcepto({json.dumps(PLAN)}, {json.dumps(CORTO)});
            var enEseMomento = _sel.value;
            await loadContratos();
            console.log(JSON.stringify({{antes: antes, enEseMomento: enEseMomento,
                                         despues: _sel.value, avisos: AVISOS}}));
            """
        )
        assert datos["antes"] == "" and datos["enEseMomento"] == GENERICA
        assert datos["despues"] == "DISPENSARIO MEDICO"
        assert datos["avisos"] == []

    def test_mientras_carga_avisa_que_carga_y_al_terminar_ya_no(self):
        """«Analizar todos» y «Analizar» esperan esta promesa antes de leer la entidad."""
        datos = _correr(
            f"""
            ponerConcepto({json.dumps(PLAN)}, {json.dumps(CORTO)});
            var corriendo = loadContratos();
            var cargando = !!window._contratosCargando;
            var esperada = window._contratosCargando;
            _soltar();
            await esperada;
            var tras = _sel.value;
            await corriendo;
            console.log(JSON.stringify({{cargando: cargando, tras: tras,
                                         alFinal: window._contratosCargando}}));
            """,
            esperar=True,
        )
        assert datos["cargando"] is True
        # Quien espera la promesa ya encuentra la entidad puesta.
        assert datos["tras"] == "DISPENSARIO MEDICO"
        assert datos["alFinal"] is None

    def test_lo_que_el_auditor_ya_escogio_no_se_toca(self):
        datos = _correr(
            f"""
            ponerConcepto({json.dumps(PLAN)}, {json.dumps(CORTO)});
            await loadContratos();
            _sel.value = 'SANITAS';
            await loadContratos();
            console.log(JSON.stringify({{despues: _sel.value}}));
            """
        )
        assert datos["despues"] == "SANITAS"

    def test_sin_concepto_en_pantalla_no_se_inventa_una_entidad(self):
        datos = _correr(
            """
            await loadContratos();
            console.log(JSON.stringify({despues: _sel.value}));
            """
        )
        assert datos["despues"] == GENERICA

    def test_la_lista_que_no_carga_avisa_y_no_deja_a_nadie_esperando(self):
        datos = _correr(
            """
            global.fetch = function(){ return Promise.reject(new Error('red caída')); };
            await loadContratos();
            console.log(JSON.stringify({avisos: AVISOS, alFinal: window._contratosCargando}));
            """
        )
        assert datos["avisos"] == ["los contratos"]
        assert datos["alFinal"] is None


class TestQuienLeeLaEntidadEspera:
    def test_analizar_todos_espera_la_lista_antes_de_cada_concepto(self):
        cuerpo = _fuente_de("procesarConceptosSecuencial")
        i = cuerpo.index("cargarConceptoDeFactura(key);")
        antes = cuerpo[max(0, i - 400) : i]
        assert "await window._contratosCargando" in antes

    def test_analizar_espera_la_lista_antes_de_leer_el_desplegable(self):
        cuerpo = _fuente_de("analizar")
        i = cuerpo.index("var eps=document.getElementById('eps-sel').value;")
        assert "await window._contratosCargando" in cuerpo[max(0, i - 400) : i]

    def test_los_dos_sitios_que_ponen_la_entidad_la_guardan(self):
        """La caja de conceptos y la glosa abierta desde la Bandeja: guardan la entidad justo
        antes de buscarla, igual que `ponerConcepto` de la prueba."""
        guardar = "window._entidadDelConcepto = {plan: g.eps || '', corto: g.tercero_nombre || ''};"
        for funcion in ("cargarConceptoDeFactura", "responderGlosa"):
            cuerpo = _fuente_de(funcion)
            i = cuerpo.index("seleccionarEntidadEnDesplegable(g.eps, g.tercero_nombre);")
            assert guardar in cuerpo[max(0, i - 200) : i], funcion
        llamadas = re.findall(r"seleccionarEntidadEnDesplegable\(g\.eps", SCRIPT)
        assert len(llamadas) == 2, "una llamada nueva tiene que guardar la entidad pendiente"

    def test_otra_glosa_no_hereda_la_entidad_pendiente(self):
        assert "window._entidadDelConcepto = null;" in _fuente_de("paOlvidarLaGlosaAnterior")
