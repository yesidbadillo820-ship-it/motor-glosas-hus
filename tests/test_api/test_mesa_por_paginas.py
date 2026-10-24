"""La mesa de conciliación por páginas, y lo que se ve de la hoja de trabajo.

23-10-2026. La hoja de trabajo del 22-10 trajo 11.239 renglones. Dibujar todos
de una vez le tomaba al navegador unos 40 s (medido en Chromium). Yesid escogió
«paginas» (MC-22). Con la mesa real de 11.239 renglones cargada en la página
de verdad: dibujar la primera página tarda 0,11 s, ir a la última 0,05 s y
filtrar una factura 0,02 s.

Estas pruebas corren con Node las funciones de verdad de static/index.html
(como test_revision_f_reimportar_recepcion), sin servidor ni navegador.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGINA = Path(__file__).resolve().parents[2] / "static" / "index.html"

_FUNCIONES = (
    "mesaPagina",
    "mesaHtmlPaginas",
    "mesaPasaFiltro",
    "mesaHtmlConsulta",
    "mesaRatificacionHoja",
    "mesaNotaRatificacionHoja",
)

_STUBS = r"""
function escHtml(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function fmtCOP(v){ return '$ ' + Number(v||0).toLocaleString('es-CO'); }
function mesaSinDecidir(l){ return !!l.sin_decidir; }
"""


def _funcion(texto: str, nombre: str) -> str:
    i = texto.index(f"function {nombre}(")
    return texto[i : texto.index("\n}\n", i) + 3]


def _correr(expresion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    t = PAGINA.read_text(encoding="utf-8")
    guion = (
        _STUBS
        + "\n".join(_funcion(t, n) for n in _FUNCIONES)
        + f"\nconsole.log(JSON.stringify({expresion}));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLasPaginas:
    def test_la_mesa_de_11239_renglones_son_38_paginas(self):
        p = _correr("mesaPagina(11239, 0, 300)")
        assert p == {"pagina": 0, "paginas": 38, "desde": 0, "hasta": 300}

    def test_la_ultima_pagina_trae_lo_que_sobra(self):
        p = _correr("mesaPagina(11239, 37, 300)")
        assert (p["desde"], p["hasta"]) == (11100, 11239)

    def test_nunca_una_pagina_que_no_existe(self):
        assert _correr("mesaPagina(11239, 999, 300)")["pagina"] == 37
        assert _correr("mesaPagina(11239, -3, 300)")["pagina"] == 0
        assert _correr("mesaPagina(0, 5, 300)") == {
            "pagina": 0,
            "paginas": 1,
            "desde": 0,
            "hasta": 0,
        }

    def test_una_mesa_que_cabe_en_una_pagina_no_muestra_la_barra(self):
        """Las mesas de siempre (hasta 300 renglones) se ven igual que antes."""
        assert _correr("mesaHtmlPaginas(mesaPagina(250, 0, 300), 250)") == ""

    def test_la_barra_dice_donde_va(self):
        html = _correr("mesaHtmlPaginas(mesaPagina(11239, 1, 300), 11239)")
        assert "Página <b>2</b> de <b>38</b>" in html
        assert "renglones 301 a 600 de 11239" in html
        assert html.count("<option") == 38


class TestElFiltroEsElDeSiempre:
    L = {
        "factura": "HUS0000100001",
        "cod_glosa": "TA0201",
        "descripcion": "SE GLOSA TARIFA HEMOGRAMA",
        "tipificacion": "TARIFAS",
        "abogado": "ABOGADO UNO",
        "aviso": "",
        "valor_aceptado_tramite": 0,
        "nota_credito_previa": "",
        "sin_decidir": True,
    }

    def _pasa(self, filtro: dict) -> bool:
        f = {"factura": "", "texto": "", "estado": "", **filtro}
        return _correr(f"mesaPasaFiltro({json.dumps(self.L)}, {json.dumps(f)})")

    def test_por_factura_texto_y_estado(self):
        assert self._pasa({}) is True
        assert self._pasa({"factura": "HUS0000100001"}) is True
        assert self._pasa({"factura": "HUS0000999999"}) is False
        assert self._pasa({"texto": "HEMOGRAMA"}) is True
        assert self._pasa({"texto": "RADIOGRAFIA"}) is False
        assert self._pasa({"estado": "sin"}) is True
        assert self._pasa({"estado": "hechos"}) is False
        assert self._pasa({"estado": "aviso"}) is False
        assert self._pasa({"estado": "previo"}) is False


class TestLoDeLaHojaSoloParaConsulta:
    TITULOS = [
        "FECHA DE INGRESO",
        "SALDO (ACTUALIZADO A LA CONCILIACION)",
        "VALOR TOTAL GLOSA RATIFICACION",
        "VALOR TOTAL ACEPTADA EN RATIFICACION",
        "CONCEPTO DE NOTA DEBITO TOTALES",
    ]

    def _consulta(self, valores) -> str:
        l = {"consulta": valores}
        return _correr(f"mesaHtmlConsulta({json.dumps(l)}, {json.dumps(self.TITULOS)})")

    def test_se_muestra_con_su_titulo_y_la_plata_como_plata(self):
        html = self._consulta(["2025-12-11", 5604940, 64611411, 0, "ND"])
        assert "solo para consulta" in html
        assert "no entra en ninguna cuenta ni va al acta" in html
        assert "<b>FECHA DE INGRESO:</b> 2025-12-11" in html
        assert "<b>SALDO (ACTUALIZADO A LA CONCILIACION):</b> $ " in html
        assert "<b>CONCEPTO DE NOTA DEBITO TOTALES:</b> ND" in html

    def test_lo_vacio_no_sale(self):
        html = self._consulta(["2025-12-11", None, None, None, None])
        assert "SALDO" not in html and "RATIFICACION" not in html

    def test_sin_consulta_no_sale_nada(self):
        assert self._consulta(None) == ""

    def test_la_ratificacion_de_la_factura_se_ve_en_el_renglon(self):
        """MC-20: la ratificación es «solo informacion para tener en cuenta de
        los gestores». Se ve junto a la factura, como el abogado."""
        l = {"consulta": ["2025-12-11", 5604940, 64611411, 0, "ND"]}
        nota = _correr(f"mesaNotaRatificacionHoja({json.dumps(l)}, {json.dumps(self.TITULOS)})")
        assert "Ratif. hoja (factura)" in nota and "64" in nota
        assert "no entra en ninguna cuenta" in nota

    def test_lo_aceptado_en_ratificacion_no_se_confunde_con_lo_ratificado(self):
        l = {"consulta": ["2025-12-11", 0, None, 900000, "ND"]}
        assert _correr(f"mesaRatificacionHoja({json.dumps(l)}, {json.dumps(self.TITULOS)})") == 0


def test_la_pantalla_dibuja_solo_la_pagina():
    """mesaPintar ya no arma la tabla entera: llama a mesaPintarFilas, que
    corta la lista filtrada a la página."""
    t = PAGINA.read_text(encoding="utf-8")
    pintar = _funcion(t, "mesaPintar")
    assert "mesaPintarFilas()" in pintar
    assert "MESA.lineas.map(" not in pintar
    filas = _funcion(t, "mesaPintarFilas")
    assert re.search(r"visibles\.slice\(pag\.desde, pag\.hasta\)", filas)
    assert re.search(r"var MESA_POR_PAGINA = 300;", t)


# ── Lo que encontró la revisión en contra del 23-10 ──────────────────────

_VARIABLES = (
    "var MESA_POR_PAGINA",
    "var MESA_PAGINA =",
    "var MESA_VISIBLES =",
    "var MESA_DIBUJOS =",
    "var MESA_GUARDANDO =",
)

# Lo mínimo de la página para correr el dibujo de la tabla: cada caja es un
# objeto que guarda lo que se le escribe.
_STUBS_TABLA = r"""
var CAJAS = {};
var document = {
  getElementById: function(id){
    return CAJAS[id] || (CAJAS[id] = {id: id, value: '', innerHTML: '', hidden: false, scrollIntoView: function(){}});
  },
  querySelector: function(){ return null; }
};
function mesaFilaHtml(l){ return '<tr data-id="' + l.id + '"></tr>'; }
function mesaPorConciliar(l){ return l.glosa_inicial || 0; }
function idsEnPantalla(){
  return (CAJAS['mesa-filas'].innerHTML.match(/data-id="\d+"/g) || []).map(function(x){ return +x.match(/\d+/)[0]; });
}
var MESA = null;
"""


def _funcion_con_async(texto: str, nombre: str) -> str:
    i = texto.index(f"function {nombre}(")
    if texto[i - 6 : i] == "async ":
        i -= 6
    return texto[i : texto.index("\n}\n", i) + 3]


def _correr_guion(stubs: str, funciones: tuple[str, ...], cuerpo: str):
    """Corre `cuerpo` (puede usar await) y devuelve lo que deje en RESULTADO."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    t = PAGINA.read_text(encoding="utf-8")
    variables = "\n".join(
        next(linea for linea in t.splitlines() if linea.startswith(v)) for v in _VARIABLES
    )
    guion = (
        _STUBS
        + stubs
        + variables
        + "\n"
        + "\n".join(_funcion_con_async(t, n) for n in funciones)
        + "\n(async function(){ var RESULTADO;\n"
        + cuerpo
        + "\nconsole.log(JSON.stringify(RESULTADO)); })().catch(function(e){ console.error(e); process.exit(1); });"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


_TABLA = (
    "mesaFiltroActual",
    "mesaPasaFiltro",
    "mesaPagina",
    "mesaEscogerVisibles",
    "mesaPintarFilas",
    "mesaPintarCuenta",
    "mesaHtmlPaginas",
    "mesaPintarPaginas",
    "mesaIrAPagina",
    "mesaFiltrar",
    "mesaFiltroCuenta",
)

_MESA_DE_900 = """
MESA = {id: 1, estado: 'ABIERTA', lineas: []};
for(var i = 1; i <= 900; i++) MESA.lineas.push({id: i, factura: 'HUS0000100001', sin_decidir: true, glosa_inicial: 1});
document.getElementById('mesa-f-estado').value = 'sin';
mesaFiltrar();
"""


class TestSiguienteNoSeSaltaRenglones:
    """Con «Solo los sin decidir», el gestor decide la página 1 y pulsa
    «Siguiente ›». Antes la lista se volvía a escoger en cada clic: los 300
    decididos salían, todo se corría y la página 2 mostraba del 601 al 900.
    Del 301 al 600 no se veían nunca, y la barra decía «Página 2 de 2»."""

    def test_la_pagina_dos_trae_del_301_al_600(self):
        r = _correr_guion(
            _STUBS_TABLA,
            _TABLA,
            _MESA_DE_900
            + """
MESA.lineas.slice(0, 300).forEach(function(l){ l.sin_decidir = false; });
mesaFiltroCuenta();   // lo que hace mesaGuardar después de cada casilla
mesaIrAPagina(1);
var ids = idsEnPantalla();
RESULTADO = {primero: ids[0], ultimo: ids[ids.length - 1], cuantos: ids.length,
             barra: CAJAS['mesa-paginas-arriba'].innerHTML, cuenta: CAJAS['mesa-f-cuenta'].innerHTML};
""",
        )
        assert (r["primero"], r["ultimo"], r["cuantos"]) == (301, 600, 300)
        assert "Página <b>2</b> de <b>3</b>" in r["barra"]
        # La cuenta habla de los mismos renglones que la barra.
        assert "Mostrando <b>900</b>" in r["cuenta"]

    def test_al_volver_a_filtrar_salen_los_ya_decididos(self):
        r = _correr_guion(
            _STUBS_TABLA,
            _TABLA,
            _MESA_DE_900
            + """
MESA.lineas.slice(0, 300).forEach(function(l){ l.sin_decidir = false; });
mesaFiltrar();
var ids = idsEnPantalla();
RESULTADO = {primero: ids[0], barra: CAJAS['mesa-paginas-arriba'].innerHTML};
""",
        )
        assert r["primero"] == 301
        assert "Página <b>1</b> de <b>2</b>" in r["barra"]

    def test_la_mesa_que_llega_de_nuevo_se_vuelve_a_escoger(self):
        """«Completar con la hoja» trae la mesa otra vez (otro objeto, mismo
        número): la lista se escoge de nuevo con el filtro puesto."""
        r = _correr_guion(
            _STUBS_TABLA,
            _TABLA,
            _MESA_DE_900
            + """
var nueva = {id: 1, estado: 'ABIERTA', lineas: MESA.lineas.map(function(l){ return Object.assign({}, l); })};
nueva.lineas.slice(0, 300).forEach(function(l){ l.sin_decidir = false; });
MESA = nueva;
mesaPintarFilas();
RESULTADO = idsEnPantalla()[0];
""",
        )
        assert r == 301


_STUBS_GUARDAR = r"""
var RESPONDER = null, REPINTADAS = [];
var document = {querySelector: function(){ return null; }, getElementById: function(){ return null; }};
function fetch(){
  return new Promise(function(res){
    RESPONDER = function(){
      res({ok: true, json: function(){ return Promise.resolve({valores: {acepta_ips: 1000}, pendiente: 0, resumen: {}}); }});
    };
  });
}
function authH(){ return {}; }
function mesaEstado(){}
function fmtNum(v){ return String(v); }
function mesaRepintarTexto(){}
function mesaCeldaRatificado(){ return ''; }
function mesaCifras(){}
function mesaFiltroCuenta(){}
function mesaRepintarFila(l){ REPINTADAS.push([l.id, l.acepta_ips]); }
var MESA = {id: 1, lineas: [{id: 4, acepta_ips: 0}]};
"""


_GUARDAR = ("mesaAnotarGuardado", "mesaGuardar", "_mesaGuardar")


class TestCambiarElFiltroMientrasSeGuarda:
    """El gestor escribe 1000 en «Acepta IPS» y, sin pulsar Tab, escoge una
    factura en el filtro. La tabla se vuelve a dibujar antes de que conteste
    el servidor, con el 0 de antes. Antes la casilla seguía diciendo 0 aunque
    se había guardado 1000."""

    def test_el_renglon_se_repinta_con_lo_guardado(self):
        r = _correr_guion(
            _STUBS_GUARDAR,
            _GUARDAR,
            """
var guardando = mesaGuardar(4, {acepta_ips: '1000'}, {value: '1000'});
MESA_DIBUJOS += 1;   // el filtro volvió a dibujar la tabla
RESPONDER();
await guardando;
RESULTADO = REPINTADAS;
""",
        )
        assert r == [[4, 1000]]

    def test_sin_volver_a_dibujar_no_se_repinta_nada(self):
        """Lo de siempre: el renglón que se está escribiendo no se toca."""
        r = _correr_guion(
            _STUBS_GUARDAR,
            _GUARDAR,
            """
var guardando = mesaGuardar(4, {acepta_ips: '1000'}, {value: '1000'});
RESPONDER();
await guardando;
RESULTADO = REPINTADAS;
""",
        )
        assert r == []


def test_un_valor_ratificado_por_renglon_no_se_rotula_como_total_de_la_factura():
    """Revisión del 23-10: un «VALOR RATIFICADO» por renglón (300 en una glosa,
    2.000 en otra) salía como «Ratif. hoja (factura)». MC-20 es la columna del
    TOTAL de la factura; lo demás se ve solo en el detalle, con su título."""
    l = {"consulta": [300]}
    assert _correr(f"mesaRatificacionHoja({json.dumps(l)}, ['VALOR RATIFICADO'])") == 0
    assert _correr(f"mesaNotaRatificacionHoja({json.dumps(l)}, ['VALOR RATIFICADO'])") == ""
    total = _correr(f"mesaRatificacionHoja({json.dumps(l)}, ['VALOR TOTAL GLOSA RATIFICACION'])")
    assert total == 300


def test_la_barra_escondida_no_ocupa_lugar():
    """`.mesa-paginas{display:flex}` le ganaba al atributo hidden: la barra
    vacía dejaba espacio arriba y abajo de la tabla."""
    t = PAGINA.read_text(encoding="utf-8")
    assert ".mesa-paginas[hidden]{display:none}" in t


class TestLaDescargaEsperaLoQueSeEstaGuardando:
    """24-10-2026. Cada casilla se guarda al salir de ella. Si el gestor
    escribía y pulsaba enseguida «Descargar acta» con la red lenta, el acta se
    armaba antes de que llegara el último valor: ese renglón salía ratificado
    y sin su frase, y la pantalla decía «Guardado.»."""

    def test_espera_a_que_termine_el_guardado(self):
        r = _correr_guion(
            _STUBS_GUARDAR,
            _GUARDAR + ("mesaEsperarGuardados",),
            """
var orden = [];
var guardando = mesaGuardar(4, {acepta_ips: '1000'}, {value: '1000'});
var espera = mesaEsperarGuardados().then(function(ok){ orden.push('descarga:' + ok); });
await new Promise(function(r){ setTimeout(r, 20); });
orden.push('respondió el motor');
RESPONDER();
await espera;
RESULTADO = {orden: orden, quedan: MESA_GUARDANDO.size};
""",
        )
        assert r == {"orden": ["respondió el motor", "descarga:true"], "quedan": 0}

    def test_si_no_se_guardo_no_sigue(self):
        falla = (
            _STUBS_GUARDAR.replace("res({ok: true, json:", "res({ok: false, status: 500, json:")
            + "function _respuestaSinExplicacion(){ return 'error'; }"
        )
        r = _correr_guion(
            falla,
            _GUARDAR + ("mesaEsperarGuardados",),
            """
var guardando = mesaGuardar(4, {acepta_ips: '1000'}, {value: '1000'});
var espera = mesaEsperarGuardados();
RESPONDER();
RESULTADO = await espera;
""",
        )
        assert r is False

    def test_sin_nada_pendiente_sigue_de_una(self):
        assert (
            _correr_guion(
                _STUBS_GUARDAR,
                _GUARDAR + ("mesaEsperarGuardados",),
                "RESULTADO = await mesaEsperarGuardados();",
            )
            is True
        )


def test_las_descargas_y_el_cierre_esperan_lo_que_se_guarda():
    t = PAGINA.read_text(encoding="utf-8")
    for nombre in ("mesaDescargar", "mesaDescargarPdf", "mesaDescargarOptimizada", "mesaCerrar"):
        cuerpo = _funcion_con_async(t, nombre)
        primera = cuerpo.split("\n")[1]
        assert "await mesaEsperarGuardados()" in primera, nombre
    # Los datos del acta también se anotan mientras se guardan.
    assert "return mesaAnotarGuardado(_mesaGuardarDatosActa());" in t


# ── Revisión en contra del 24-10-2026: las firmas también se esperan ─────

_STUBS_FIRMAS = r"""
var ORDEN = [], RESPONDER = null, RESPUESTA = 'bien';
var document = {
  querySelector: function(){ return null; },
  querySelectorAll: function(){ return []; },
  getElementById: function(){ return null; }
};
function fetch(url, op){
  ORDEN.push(((op && op.method) || 'GET') + ' ' + url);
  return new Promise(function(res, rej){
    RESPONDER = function(){
      ORDEN.push('respondió el motor');
      if(RESPUESTA === 'sin red'){ rej(new Error('sin red')); return; }
      if(RESPUESTA === 'mal'){
        res({ok: false, status: 500, json: function(){ return Promise.resolve({detail: 'base ocupada'}); }});
        return;
      }
      res({ok: true, json: function(){ return Promise.resolve({firmas: [{nombre: 'ANA'}]}); }});
    };
  });
}
function fetchPorDetras(url){
  ORDEN.push('GET ' + url);
  return Promise.resolve({ok: false, status: 500, json: function(){ return Promise.resolve({detail: 'x'}); }});
}
function porDetrasTexto(t){ return t; }
function authH(){ return {}; }
function mesaEstado(){}
function _respuestaSinExplicacion(){ return 'error'; }
function mesaAvisarDatosQueFaltan(){ return true; }
var MESA_FIRMANTES = {hospital: [], entidad: []};
var MESA = {id: 7, firmas: [], resumen: {}};
"""

_FIRMAS = (
    "mesaAnotarGuardado",
    "mesaEsperarGuardados",
    "mesaFirmanteElegido",
    "mesaGuardarFirmas",
    "_mesaGuardarFirmas",
    "mesaDescargarPdf",
)


class TestLaDescargaEsperaLasFirmas:
    """24-10-2026, revisión en contra. El gestor escribía el último nombre en
    «Quién firma el acta» y pulsaba enseguida «Descargar acta en PDF». Las
    firmas se guardaban por su cuenta, sin anotarse entre los guardados en
    camino: la descarga salía de una vez y el acta podía llegar sin esa
    firma. Y si el guardado de las firmas fallaba, tampoco frenaba nada."""

    def test_el_pdf_sale_despues_de_guardar_la_firma(self):
        r = _correr_guion(
            _STUBS_FIRMAS,
            _FIRMAS,
            """
mesaFirmanteElegido(3, 'ANA');           // el gestor suelta la casilla del nombre
var descarga = mesaDescargarPdf();       // y pulsa enseguida el botón
await new Promise(function(r){ setTimeout(r, 20); });
RESPONDER();
await descarga;
RESULTADO = {orden: ORDEN, quedan: MESA_GUARDANDO.size};
""",
        )
        assert r == {
            "orden": [
                "PUT /conciliaciones/mesa/7/firmas",
                "respondió el motor",
                "GET /conciliaciones/mesa/7/acta.pdf",
            ],
            "quedan": 0,
        }

    @pytest.mark.parametrize("respuesta", ["mal", "sin red"])
    def test_si_las_firmas_no_se_guardaron_no_sigue(self, respuesta):
        r = _correr_guion(
            _STUBS_FIRMAS,
            _FIRMAS,
            f"""
RESPUESTA = '{respuesta}';
mesaGuardarFirmas();
var descarga = mesaDescargarPdf();
RESPONDER();
await descarga;
RESULTADO = ORDEN;
""",
        )
        assert r == ["PUT /conciliaciones/mesa/7/firmas", "respondió el motor"]
