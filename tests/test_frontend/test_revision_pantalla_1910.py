"""La revisión en contra de «Analizar glosa» (static/index.html), 19-10-2026.

Una revisión encontró que lo que dicen las pastillas no siempre era lo que se
mandaba al servidor, que un re-análisis negado dejaba la glosa suelta, que
«Pensar a fondo» se perdía o se quedaba pegado, y que el menú «Automático» y
la pregunta de la etapa no se podían usar bien con el teclado. Estas pruebas
EJECUTAN con Node las funciones de la página contra datos armados (el arnés
es el de test_analizar_como_claude.py) y fallan con el código de antes.

El contrato con el servidor que siguen (lo fijó quien coordina el frente):
1. El modo manda sobre el valor: con «Aceptar 100 %» o «Aceptar parcial»,
   /analizar recibe valor_aceptado='0' y /glosas/{id}/reanalizar no lo recibe.
2. /reanalizar recibe modo_ia y modelo_groq; «Pensar a fondo» vuelve a
   «Automático» solo si la respuesta fue 2xx (en /analizar, cuando llega el
   resultado: la revisión b del 19-10 encontró que volvía con el 202).
3. Un 422 de /reanalizar no ofrece «Volver a intentar»; los demás errores
   reintentan con lo que digan las pastillas en ese momento (antes, con la
   MISMA plata; revisión b del 19-10). La glosa sigue abierta.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_analizar_como_claude import HTML, _PAGINA, _funcion, _json, _trozo, correr

_AYUDAS = (
    "function escHtml(v){if(v===null||v===undefined)return '';"
    "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
    "function fmtCOP(n){return '$ ' + Number(n||0).toLocaleString('es-CO');}\n"
    "var document = {addEventListener:function(){}, getElementById:function(){return null;},"
    " querySelector:function(){return null;}, querySelectorAll:function(){return [];}};\n"
)


def _async(nombre: str) -> str:
    """Una función `async` de la página, fuera del tramo de `correr()`."""
    return "async " + _funcion(nombre)


def _esperar(cuerpo: str, tmp_path: Path, antes: str = ""):
    """Como `correr()`, pero `cuerpo` es el de una función async: lo que
    devuelve se imprime como JSON cuando termina."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guia = _trozo("var PA_GUIA = { i: 0, datos: {}, arrancada: false };", "// ─── CONTRATOS ───")
    caja = _trozo(
        "// ─── ANALIZAR AL ESTILO CLAUDE (19-10-2026) ───",
        "// ─── CONTRATOS · Metadatos enriquecidos",
    )
    guion = tmp_path / "caja_async.js"
    guion.write_text(
        _AYUDAS
        + guia
        + caja
        + antes
        + "\n(async function(){ var r = await (async function(){ "
        + cuerpo
        + " })(); process.stdout.write(JSON.stringify(r)); process.exit(0); })()"
        + ".catch(function(e){ process.stderr.write(String((e && e.stack) || e)); process.exit(1); });\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La página reventó:\n{r.stderr}"
    return json.loads(r.stdout)


# Más piezas de la página de mentira: elementos que reciben el foco, se
# esconden, tienen archivos y avisos; fetch que guarda lo que se mandó.
_MAS = r"""
document.body = {id: 'body'};
document.activeElement = document.body;
function _el2(id, props){
  var e = _campo(id, (props && props.value !== undefined) ? props.value : '');
  e.hidden = false; e.focos = 0; e.insertados = []; e.files = [];
  e.focus = function(){ this.focos++; document.activeElement = this; };
  e.querySelector = function(){ return null; };
  e.insertAdjacentHTML = function(p, h){ this.insertados.push(h); };
  e.contains = function(x){ return x === this; };
  Object.keys(props || {}).forEach(function(k){ e[k] = props[k]; });
  return e;
}
var _pedidos = [];
var _respuestas = [];
function _contesta(status, cuerpo){
  return {ok: status >= 200 && status < 300, status: status, json: async function(){ return cuerpo || {}; }};
}
var fetch = async function(url, op){
  var c = null; try{ c = JSON.parse(op && op.body); }catch(e){ c = op && op.body; }
  // 18-11-2026: el número del re-análisis (`trace_id`) se guarda aparte, para
  // que estas pruebas sigan comparando el cuerpo que les importa.
  var pedido = {url: url, cuerpo: c};
  if(c && typeof c === 'object' && 'trace_id' in c){ pedido.numero = c.trace_id; delete c.trace_id; }
  _pedidos.push(pedido);
  return _respuestas.length ? _respuestas.shift() : _contesta(200, {});
};
function authH(){ return {}; }
function confirm(){ return true; }
var _notas = [];
function _esperaEnResultado(){ return {cerrar: function(){}, decir: function(t){ _notas.push(t); }}; }
function _respuestaSinExplicacion(s){ return 'el servidor respondió con error ' + s; }
var _abiertas = []; function responderGlosa(id){ _abiertas.push(id); }
var _errores = [];
function _errorEnResultado(t, m, r){ _errores.push({titulo: t, motivo: m, reintento: r}); }
"""

# 18-11-2026 (glosa #9444): «Re-analizar» va por detrás. Sus piezas salen de la
# página; el número del análisis es fijo aquí para poder compararlo, y las
# esperas son cortas. En estas pruebas el motor de mentira contesta de una vez
# (200, 422, 500…), como un motor sin la mejora: la pantalla lo toma tal cual.
# El camino nuevo, con su «empecé» (202) y la recogida del resultado, está en
# `test_reanalizar_por_detras_pantalla.py`.
_MAS += (
    "var _ESPERA_DEL_SERVIDOR_MS = 60; var _REINTENTO_DEL_SERVIDOR_MS = 5;\n"
    + _funcion("_servidorNoDisponible")
    + _funcion("paRespuestaArmada")
    + _async("paRehacerPorDetras")
    + _funcion("paQueSeSabeDelEscrito")
    + _funcion("paLoQueNoSeSabe")
    + _funcion("paLoQueLeyoElMotor")
    + _funcion("paNotaDeSoportes")
    + "function paNumeroDeAnalisis(){ return 'n-1'; }\n"
)


def _reanalizar(antes_js: str, llamada: str, tmp_path: Path):
    """Corre `reanalizarConIA` con la glosa #1 abierta y devuelve lo que pasó."""
    antes = (
        _PAGINA
        + _MAS
        + _async("reanalizarConIA")
        + "_campo('tono-v', 'conciliador'); _el2('btn-analizar', {disabled: false});"
        + "_el2('f-pdf'); _campo('f-valacp', '0');"
        + "window._glosa_id_actual = 1; PA_SALTADOS = {};"
        + antes_js
    )
    cuerpo = (
        "await "
        + llamada
        + "; return {pedidos: _pedidos, errores: _errores, abierta: window._glosa_id_actual,"
        " ultima: window._paUltimaPlata || null, modo_ia: PA_IA.modo};"
    )
    return _esperar(cuerpo, tmp_path, antes)


class TestElModoMandaSobreElValor:
    """Contrato 1. La pastilla decía «Acepta: todo el concepto» y viajaba la
    cifra escondida del campo (los $300.000 guardados): el servidor dejaba una
    parcial de $300.000 en vez de aceptar los $804.000."""

    def test_al_reanalizar_aceptar_100_no_lleva_la_cifra_del_campo(self, tmp_path):
        r = _reanalizar(
            "",
            "reanalizarConIA(1, true, {modo: 'aceptar_total', valor: 300000, parcial: 0})",
            tmp_path,
        )
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert r["pedidos"][0]["url"] == "/glosas/1/reanalizar"
        assert cuerpo["modo_respuesta"] == "aceptar_total"
        assert "valor_aceptado" not in cuerpo

    def test_al_reanalizar_la_parcial_lleva_solo_su_valor(self, tmp_path):
        r = _reanalizar(
            "",
            "reanalizarConIA(1, true, {modo: 'aceptar_parcial', valor: 300000, parcial: 200000})",
            tmp_path,
        )
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert cuerpo["valor_aceptado_parcial"] == 200000
        assert "valor_aceptado" not in cuerpo

    def test_al_reanalizar_defender_lleva_lo_de_la_pastilla(self, tmp_path):
        r = _reanalizar(
            "", "reanalizarConIA(1, true, {modo: 'defender', valor: 85000, parcial: 0})", tmp_path
        )
        assert r["pedidos"][0]["cuerpo"]["valor_aceptado"] == "85000"

    @staticmethod
    def _analizar(tmp_path, modo, valor="50000", parcial=0, respuesta="503", archivos=0):
        """Corre analizar() hasta el envío: devuelve lo que llevaba la FormData."""
        antes = (
            _PAGINA
            + _MAS
            + _async("analizar")
            + "var _fd = null, _r0 = _contesta("
            + respuesta
            + ", {detail: 'caído'});"
            + "async function _enviarAnalisis(fd){ _fd = fd; return _r0; }"
            + "async function esperarResultadoAnalisis(){ return _contesta(500, {detail: 'no'}); }"
            + "function mostrarErrorAnalisis(){} function hideLoading(){} function logout(){}"
            + "function _motivoDelError(d){ return String(d); } function renderResult(){}"
            + "_campo('eps-sel', 'COOSALUD EPS'); _campo('f-glosa', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 85.000');"
            # PN-51 (19-11-2026): sin la fecha de recepción, «Analizar» no lanza.
            + "_el2('btn-analizar'); _campo('etapa-v', 'INICIAL'); _campo('f-rad', ''); _campo('f-rec', '2026-11-03');"
            + "_campo('f-valacp', '"
            + valor
            + "'); _campo('f-factura', 'HUS1'); _campo('f-radicado', ''); _campo('tono-v', 'conciliador');"
            + "_el2('f-pdf', {files: Array.from({length: "
            + str(archivos)
            + "}, function(){ return {size: 1, name: 'x.pdf'}; })});"
            + "window._glosa_id_actual = null; window._conceptoEnCurso = null;"
            + "window._concepto_modo_actual = "
            + json.dumps(modo)
            + "; window._concepto_valor_parcial = "
            + str(parcial)
            + ";"
        )
        cuerpo = (
            "PA_IA.modo = 'profundo'; await analizar();"
            "return {valor: _fd && _fd.get('valor_aceptado'), parcial: _fd && _fd.get('valor_aceptado_parcial'),"
            " modo: _fd && _fd.get('modo_respuesta'), modo_ia: _fd && _fd.get('modo_ia'), queda: PA_IA.modo};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    @pytest.mark.parametrize("modo", ["aceptar_total", "aceptar_parcial"])
    def test_en_un_analisis_nuevo_el_campo_no_viaja_con_aceptar(self, tmp_path, modo):
        r = self._analizar(tmp_path, modo, parcial=20000)
        assert r["modo"] == modo and r["valor"] == "0"

    def test_en_un_analisis_nuevo_defender_lleva_el_campo(self, tmp_path):
        r = self._analizar(tmp_path, None, parcial=20000)
        assert r["valor"] == "50000" and r["modo"] is None
        assert r["parcial"] is None, "lo parcial solo viaja con «Aceptar parcial»"


class TestPensarAFondo:
    """Contrato 2 y los hallazgos de «Pensar a fondo» (MP-06)."""

    def test_al_reanalizar_viaja_y_vuelve_a_automatico_si_salio(self, tmp_path):
        r = _reanalizar(
            "PA_IA.modo = 'profundo'; PA_IA.modelo = 'openai/gpt-oss-20b';",
            "reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0})",
            tmp_path,
        )
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert cuerpo["modo_ia"] == "profundo" and cuerpo["modelo_groq"] == "openai/gpt-oss-20b"
        assert r["modo_ia"] == "automatico"

    def test_al_reanalizar_si_no_salio_se_queda(self, tmp_path):
        r = _reanalizar(
            "PA_IA.modo = 'profundo'; _respuestas.push(_contesta(503, {detail: 'caído'}));",
            "reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0})",
            tmp_path,
        )
        assert r["modo_ia"] == "profundo"

    def test_en_automatico_no_se_manda_modo_ia(self, tmp_path):
        r = _reanalizar(
            "", "reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0})", tmp_path
        )
        assert "modo_ia" not in r["pedidos"][0]["cuerpo"]

    def test_un_freno_de_tamano_no_la_apaga(self, tmp_path):
        """Con 11 PDF, analizar() se frena antes de mandar: la opción se queda."""
        r = TestElModoMandaSobreElValor._analizar(tmp_path, None, archivos=11)
        assert r["queda"] == "profundo"

    def test_si_el_servidor_no_lo_recibe_se_queda(self, tmp_path):
        r = TestElModoMandaSobreElValor._analizar(tmp_path, None, respuesta="429")
        assert r["modo_ia"] == "profundo" and r["queda"] == "profundo"

    def test_si_la_ia_falla_despues_del_202_se_queda(self, tmp_path):
        """Revisión b del 19-10: antes volvía a «Automático» con el 202 y, si la
        IA fallaba al recoger el resultado, el reintento salía sin él. La vuelta
        cuando sí sale está en test_revision_b_pantalla.py."""
        r = TestElModoMandaSobreElValor._analizar(tmp_path, None, respuesta="202")
        assert r["modo_ia"] == "profundo" and r["queda"] == "profundo"

    def test_analizar_todos_va_en_automatico_y_lo_dice(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + _funcion("_correrLote")
            + "function _loteMarcar(){} function _lotePintarProgreso(){}"
            # MG-24 (24-11-2026): _correrLote junta la misma glosa antes de analizar.
            + "function _loteAgrupar(lista){ return lista; }"
            + "function procesarConceptosSecuencial(){ return Promise.resolve(); }"
            + "window._lote = {total: 2}; PA_IA.modo = 'profundo';"
        )
        r = _esperar(
            "await _correrLote([{_lote_n: 1}, {_lote_n: 2}], null);"
            "return {modo: PA_IA.modo, avisos: _avisos};",
            tmp_path,
            antes,
        )
        assert r["modo"] == "automatico"
        assert "«Analizar todos» va en Automático" in r["avisos"]


class TestElReanalisisQueFalla:
    """Contrato 3. Tras un 422 la pastilla decía «Glosa #1 abierta» y la flecha
    pedía «mínimo 15 caracteres»; «Volver a intentar» mandaba una defensa con
    lo guardado; y el aviso decía «…nota.. El dictamen…»."""

    PLATA = "{modo: 'aceptar_parcial', valor: 0, parcial: 100000}"

    def test_un_422_no_ofrece_volver_a_intentar_y_la_glosa_sigue_abierta(self, tmp_path):
        r = _reanalizar(
            "_respuestas.push(_contesta(422, {detail: 'Lo aceptado en parte tiene que ser"
            " menos que lo objetado. Para aceptar todo, use «Aceptar 100 %».'}));",
            "reanalizarConIA(1, true, " + self.PLATA + ")",
            tmp_path,
        )
        err = r["errores"][0]
        assert err["reintento"] == ""
        assert "Corrija eso y vuelva a tocar la flecha" in err["motivo"]
        assert ".." not in err["motivo"]
        assert r["abierta"] == 1

    def test_otro_error_ofrece_volver_a_intentar(self, tmp_path):
        """El reintento ya no lleva la plata de este intento: la toma de las
        pastillas cuando se toca (revisión b del 19-10; lo que manda se prueba
        en test_revision_b_pantalla.py)."""
        r = _reanalizar(
            "_respuestas.push(_contesta(503, {detail: 'La IA no contestó.'}));",
            "reanalizarConIA(1, true, " + self.PLATA + ")",
            tmp_path,
        )
        err = r["errores"][0]
        assert err["reintento"] == "reintentar-reanalisis"
        assert r["ultima"] is None
        assert ".." not in err["motivo"] and r["abierta"] == 1

    def test_la_tarjeta_sin_reintento_no_tiene_boton(self, tmp_path):
        antes = (
            _PAGINA
            + _funcion("_errorEnResultado")
            + "var _tarjeta = null;"
            + "_campo('result-area').querySelector = function(){ return null; };"
            + "_el['result-area'].insertBefore = function(t){ _tarjeta = t; };"
            + "document.createElement = function(){ return {setAttribute: function(){}, innerHTML: ''}; };"
            + "_errorEnResultado('No se pudo', 'Lo negó el servidor.', '');"
            + "var sin = _tarjeta.innerHTML;"
            + "_errorEnResultado('No se pudo', 'Se cayó la red.', 'reanalizarConIA(1, true, window._paUltimaPlata)');"
        )
        r = _json("{sin: sin, con: _tarjeta.innerHTML}", tmp_path, antes)
        assert "Volver a intentar" not in r["sin"]
        assert "Volver a intentar" in r["con"]

    def test_la_flecha_no_suelta_la_glosa_antes_de_rehacerla(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + _async("analizar")
            + "var _alLlamar = null;"
            + "reanalizarConIA = async function(id, ya, plata){ _alLlamar = {id: id, abierta: window._glosa_id_actual, plata: plata}; };"
            + "_campo('f-valacp', '85000'); window._glosa_id_actual = 1;"
            + "window._concepto_modo_actual = 'aceptar_total'; window._concepto_valor_parcial = 0;"
        )
        r = _esperar("await analizar(); return _alLlamar;", tmp_path, antes)
        assert r["abierta"] == 1
        assert r["plata"] == {"modo": "aceptar_total", "valor": 85000, "parcial": 0}


class TestLosDemasBotonesDeReanalizar:
    """Contrato 4. «🧠 Re-analizar con IA» de la tarjeta y el aviso de dictamen
    obsoleto llaman reanalizarConIA(id) sin plata: mandaban «defender»."""

    def test_con_la_glosa_abierta_usan_lo_de_las_pastillas(self, tmp_path):
        r = _reanalizar(
            "window._concepto_modo_actual = 'aceptar_total'; _el['f-valacp'].value = '85000';",
            "reanalizarConIA(1)",
            tmp_path,
        )
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert cuerpo["modo_respuesta"] == "aceptar_total" and "valor_aceptado" not in cuerpo

    def test_otra_glosa_no_toma_las_pastillas_de_la_abierta(self, tmp_path):
        r = _reanalizar(
            "window._concepto_modo_actual = 'aceptar_total';", "reanalizarConIA(2)", tmp_path
        )
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert cuerpo["modo_respuesta"] == "defender" and "valor_aceptado" not in cuerpo


class TestLoPegadoNoArrastraLaPlata:
    """Glosa #1 abierta con $85.000 aceptados; se pega un concepto de $4.500
    de la misma factura: la pastilla seguía en $85.000 y la guía los traía."""

    def test_pegar_un_concepto_suelta_el_valor_y_el_modo(self, tmp_path):
        antes = (
            _PAGINA
            + "function paOlvidarLaGlosaAnterior(){}"
            + "_campo('eps-sel', 'COOSALUD', ['OTRA / SIN DEFINIR', 'COOSALUD']);"
            + "_campo('f-factura', 'HUS0000541440'); _campo('f-valacp', '85000');"
            + "_campo('f-glosa', 'SO3401 FALTA SOPORTE DE LA ORDEN MEDICA DEL LABORATORIO CUPS 903809 VALOR 4.500');"
            + "window._glosa_id_actual = 1; window._concepto_modo_actual = 'aceptar_total';"
            + "window._conceptoClaveActual = 'g1'; window._concepto_valor_parcial = 9;"
            + "PA_SALTADOS = {_texto: '', valor: true}; _paTextoPrevio = '';"
            + "paCambioDeTexto({inputType: 'insertFromPaste'});"
        )
        r = _json(
            "{abierta: window._glosa_id_actual, valor: _el['f-valacp'].value,"
            " modo: window._concepto_modo_actual, clave: window._conceptoClaveActual,"
            " parcial: window._concepto_valor_parcial, valor_contestado: !!PA_SALTADOS.valor}",
            tmp_path,
            antes,
        )
        assert r == {
            "abierta": None,
            "valor": "0",
            "modo": None,
            "clave": None,
            "parcial": 0,
            "valor_contestado": False,
        }


class TestAbrirLaGlosaTomaSuFila:
    """La fila «g1» marcada «✓ Aceptar 100%» seguía activa en la lista al abrir
    la glosa, y la pastilla decía «se defiende todo»."""

    def test_responder_glosa_sincroniza_su_propia_fila(self):
        cuerpo = _funcion("responderGlosa")
        limpia = cuerpo.index("window._concepto_modo_actual = null;")
        sincroniza = cuerpo.index("paSincronizarModo('g' + id)")
        assert limpia < sincroniza < cuerpo.index("paPintarPastillas();", sincroniza)

    def test_la_fila_marcada_de_la_abierta_manda(self, tmp_path):
        js = (
            "var window = globalThis; function paPintarPastillas(){}"
            "function paLeerPesos(v){ return Number(v) || null; }"
            + _funcion("paModoDeLaFila")
            + _funcion("paSincronizarModo")
            + "window._concepto_modos = {g1: 'aceptar_total'}; window._concepto_parciales = {};"
            "window._glosa_id_actual = 1; window._concepto_modo_actual = null;"
            "paSincronizarModo('g1');"
        )
        assert correr("window._concepto_modo_actual", tmp_path, js) == "aceptar_total"


class TestBorrarLaCifraEsCero:
    """Con la glosa abierta la pregunta trae «85.000»; borrarla y dar
    «Continuar» dejaba los $85.000 (la caja vacía contaba como «sin dato»)."""

    def test_continuar_con_la_caja_vacia_es_cero(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '85000'); _el2('pg-val', {value: ''}); _el2('pa-guia-paso');"
            + "function paEnviar(){} PA_SALTADOS = {};"
            + "PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + "var _html = paGuiaControl(paGuiaPaso('valor'));"
            + 'if(_html.indexOf(\'data-pa-accion="guia-responder-valor-campo"\') === -1) throw new Error("sin botón Continuar");'
            + "paGuiaResponder(document.getElementById('pg-val').value || '0');"
        )
        r = _json(
            "{valor: _el['f-valacp'].value, contestado: !!PA_SALTADOS.valor}", tmp_path, antes
        )
        assert r == {"valor": "0", "contestado": True}

    def test_seguir_sin_el_dato_deja_lo_que_habia(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '85000'); _el2('pa-guia-paso'); function paEnviar(){}"
            + "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + "paGuiaResponder(null);"
        )
        assert correr("_el['f-valacp'].value", tmp_path, antes) == "85000"


class TestLoAceptadoNoPasaLoObjetado:
    """Contrato 5. «8.040.000» en una glosa de $804.000 (un cero de más)
    quedaba ACEPTADA por $8.040.000: la guía no lo comparaba."""

    def _responder(self, tmp_path, preparar, cifras):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '0'); _el2('pa-guia-paso'); function paEnviar(){}"
            + "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + preparar
            + "var _pasos = [];"
            + "".join(
                "paGuiaResponder("
                + json.dumps(c)
                + "); _pasos.push({valor: _el['f-valacp'].value, avisos: _el['pa-guia-paso'].insertados.length});"
                for c in cifras
            )
        )
        return _json("_pasos", tmp_path, antes)

    def test_con_la_glosa_abierta_avisa_y_no_deja_pasar(self, tmp_path):
        """Revisión b del 19-10: con la glosa abierta re-analizar lo niega
        siempre (422), así que el segundo «Continuar» ya no lo deja pasar."""
        pasos = self._responder(
            tmp_path,
            "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
            ["8.040.000", "8.040.000"],
        )
        assert pasos[0] == {"valor": "0", "avisos": 1}, "la primera vez no pasa"
        assert pasos[1] == {"valor": "0", "avisos": 2}, "la segunda tampoco"

    def test_con_lo_que_leyo_la_previsualizacion(self, tmp_path):
        texto = "SO3401 FALTA SOPORTE DE LA ORDEN MEDICA CUPS 903809 VALOR 4.500"
        pasos = self._responder(
            tmp_path,
            "window._glosa_id_actual = null; _campo('f-glosa', "
            + json.dumps(texto)
            + "); PA_OBJETADO = {texto: "
            + json.dumps(texto)
            + ", valor: 4500};",
            ["85.000"],
        )
        assert pasos[0] == {"valor": "0", "avisos": 1}

    def test_lo_que_no_pasa_lo_objetado_entra_de_una(self, tmp_path):
        pasos = self._responder(
            tmp_path,
            "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
            ["300.000"],
        )
        assert pasos[0] == {"valor": "300000", "avisos": 0}

    def test_sin_objetado_conocido_no_se_adivina(self, tmp_path):
        pasos = self._responder(
            tmp_path, "window._glosa_id_actual = null; _campo('f-glosa', 'TA0201 X');", ["85.000"]
        )
        assert pasos[0] == {"valor": "85000", "avisos": 0}


class TestUnaVezPorGlosa:
    """MP-03: la etapa y el valor se confirman «una vez por glosa». Corregir una
    letra los volvía a pedir y, con el aviso de «concepto muy corto», el gestor
    quedaba dando vueltas."""

    TODO = (
        "_campo('eps-sel', 'COOSALUD EPS', ['OTRA / SIN DEFINIR', 'COOSALUD EPS']);"
        "_campo('f-factura', 'HUS0000541440'); _campo('f-rad', '2026-09-01'); _campo('f-rec', '2026-10-01');"
        "_el2('btn-analizar'); _el2('pa-form-clasico', {hidden: true}); _el2('pa-guia', {hidden: true});"
        "_el2('pa-guia-hilo'); _el2('pa-guia-paso'); _el2('f-pdf');"
        "var _lanzado = 0, _avisado = 0, _guia = 0;"
        "paGuiaLanzar = function(){ _lanzado++; }; paMostrarAvisos = function(){ _avisado++; };"
        "paGuiaRender = function(){ _guia++; };"
        "window._glosa_id_actual = null; window._concepto_modo_actual = null;"
    )

    def test_corregir_una_letra_no_vuelve_a_preguntar(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + self.TODO
            + "PA_SALTADOS = {_texto: 'TA0201 DIFERENCIA EN TARIFA', etapa: true, valor: true, _avisos: true};"
            + "_campo('f-glosa', 'TA0201 DIFERENCIA EN TARIFA PACTADA');"
            + "paEnviar();"
        )
        r = _json("{guia: _guia, avisos: _avisado, lanzado: _lanzado}", tmp_path, antes)
        assert r["guia"] == 0, "volvió a preguntar la etapa o el valor"
        # El aviso del concepto corto sí se repite: el texto corregido sigue corto.
        assert r["avisos"] == 1 and r["lanzado"] == 0

    def test_lo_saltado_que_no_es_etapa_ni_valor_se_renueva(self, tmp_path):
        antes = (
            "PA_SALTADOS = {_texto: 'A', eps: true, etapa: true, valor: true, _avisos: true};"
            "paSaltadosDelTexto('AB');"
        )
        assert _json("PA_SALTADOS", tmp_path, antes) == {
            "_texto": "AB",
            "etapa": True,
            "valor": True,
        }

    def test_otro_concepto_de_la_lista_se_confirma_otra_vez(self):
        cuerpo = _funcion("cargarConceptoDeFactura")
        assert "PA_SALTADOS = {};" in cuerpo


class TestLaEtapaComoLaLeeElServidor:
    """La regla corta de la página no decía lo mismo que el servidor: la etapa
    marcada dependía de qué tan rápido se tocara la flecha."""

    @pytest.mark.parametrize(
        "texto",
        [
            "LA EPS NO ACEPTA LA RESPUESTA DEL PRESTADOR Y SOSTIENE LA OBJECION",
            "SEGUNDA RESPUESTA A LA GLOSA TA0201",
            "COOSALUD RATIFICA LA GLOSA TA0201",
            # El servidor pasó a `RATIFIC\w*` el 19-10: las dos dicen lo mismo.
            "LA EPS RATIFICÓ LA GLOSA TA0201",
            "LA EPS RATIFICO LA GLOSA TA0201",
            "SE MANTIENE LA GLOSA SO3401 POR FALTA DE EPICRISIS",
            "RESPUESTA A LA RATIFICACIÓN DE LA GLOSA",
            "ACTA DE CONCILIACION COOSALUD RATIFICA",
            "MESA DE CONCILIACIÓN DEL 10-10-2026",
            "TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA",
            "LA ENTIDAD INSISTE EN LA GLOSA",
        ],
    )
    def test_dice_lo_mismo_que_el_servidor(self, tmp_path, texto):
        from app.services.reglas_casos_fno import clasificar_etapa_procesal

        servidor = clasificar_etapa_procesal(texto)
        pagina = correr("paEtapaDelTexto(" + json.dumps(texto) + ")", tmp_path)
        assert pagina == ("RATIFICACION" if servidor == "RATIFICACION" else ""), servidor

    def _llega(self, tmp_path, abierta: bool, paso: str, etapa: str):
        texto = "TA0201 LA ENTIDAD SOSTIENE LA OBJECION DE LA CONSULTA"
        antes = (
            _PAGINA
            + _MAS
            + "_el2('pa-guia', {hidden: "
            + ("false" if abierta else "true")
            + "}); _campo('f-glosa', "
            + json.dumps(texto)
            + ");"
            + "var _pintadas = 0; paGuiaRender = function(){ _pintadas++; };"
            + "PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['"
            + paso
            + "'], paso: '"
            + paso
            + "'};"
            + "paEtapaSugeridaLlego("
            + json.dumps(texto)
            + ", '"
            + etapa
            + "');"
        )
        return _json(
            "{pintadas: _pintadas, marcada: paEtapaDelTexto(" + json.dumps(texto) + ")}",
            tmp_path,
            antes,
        )

    def test_si_llega_con_la_pregunta_abierta_se_repinta(self, tmp_path):
        assert self._llega(tmp_path, True, "etapa", "RATIFICACION") == {
            "pintadas": 1,
            "marcada": "RATIFICACION",
        }

    def test_si_no_cambia_nada_no_se_repinta(self, tmp_path):
        assert self._llega(tmp_path, True, "etapa", "INICIAL")["pintadas"] == 0

    def test_con_la_guia_en_otra_pregunta_no_se_repinta(self, tmp_path):
        assert self._llega(tmp_path, True, "valor", "RATIFICACION")["pintadas"] == 0

    def test_con_la_guia_cerrada_no_se_repinta(self, tmp_path):
        assert self._llega(tmp_path, False, "etapa", "RATIFICACION")["pintadas"] == 0

    def test_la_vista_previa_lo_avisa(self):
        cuerpo = _funcion("paPreviewLive")
        assert "paEtapaSugeridaLlego(texto, d.etapa_sugerida || '')" in cuerpo
        # Desde la revisión d del 19-10, lo objetado del freno, no el del recuadro
        # (test_revision_d_pantalla.py).
        assert "PA_OBJETADO = { texto: texto, valor: Number(d.objetado_del_freno) || 0 }" in cuerpo


class TestElTecladoEnLaGuiaYElMenu:
    def test_la_pregunta_de_la_etapa_recibe_el_foco(self):
        cuerpo = _funcion("paGuiaRender")
        assert "caja.querySelector('.pa-op-sugerida') || caja.querySelector('.pa-op')" in cuerpo

    def test_escoger_cierra_el_menu_y_el_foco_vuelve_al_boton(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + "_el2('pa-menu-modelo', {hidden: false}); _el2('pa-modelo'); _el2('pa-modelo-cuerpo');"
            + "_el2('pa-menu-mas', {hidden: true}); _el2('pa-mas');"
            + "paIAEscoger('profundo');"
        )
        r = _json(
            "{modo: PA_IA.modo, cerrado: _el['pa-menu-modelo'].hidden,"
            " foco: document.activeElement && document.activeElement.id}",
            tmp_path,
            antes,
        )
        assert r == {"modo": "profundo", "cerrado": True, "foco": "pa-modelo"}

    def test_al_pintar_las_opciones_el_foco_entra_al_menu(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + "_el2('pa-modelo-punto'); _el2('pa-modelo'); _el2('pa-menu-modelo', {hidden: false});"
            + "var _op = {id: 'op-automatico', focus: function(){ document.activeElement = this; }};"
            + "_el2('pa-modelo-cuerpo', {querySelector: function(){ return _op; }});"
            + "_respuestas.push(_contesta(200, {estado: 'LISTA', mensaje: 'Lista.', es_admin: false}));"
            + "document.activeElement = _el['pa-modelo'];"
        )
        r = _esperar("await paModeloEstado(); return document.activeElement.id;", tmp_path, antes)
        assert r == "op-automatico"


class TestElBotonDiceLoEscogido:
    def _reflejar(self, tmp_path, rol: str, modo: str, modelo: str):
        antes = (
            _PAGINA
            + _MAS
            + "_el2('pa-modelo-txt'); _el2('pa-modelo-corto'); _el2('pa-modelo');"
            + "window.USER_ROL = "
            + json.dumps(rol)
            + "; PA_IA.modo = "
            + json.dumps(modo)
            + "; PA_IA.modelo = "
            + json.dumps(modelo)
            + ";"
            + "_paModeloDato = {mensaje: 'Lista.', detalle: {cadena: [{id: 'openai/gpt-oss-20b', nombre: 'GPT-OSS 20B'}]}};"
            + "_el['pa-modelo-txt'].textContent = ''; _el['pa-modelo-corto'].textContent = '';"
            + "paIAReflejar();"
        )
        return _json(
            "{txt: _el['pa-modelo-txt'].textContent, corto: _el['pa-modelo-corto'].textContent,"
            " nombre: _el['pa-modelo'].getAttribute('aria-label'), globo: _el['pa-modelo'].title}",
            tmp_path,
            antes,
        )

    def test_pensar_a_fondo_se_dice_tambien_en_el_celular(self, tmp_path):
        r = self._reflejar(tmp_path, "AUDITOR", "profundo", "")
        assert r["corto"] == "A fondo"
        assert "Pensar a fondo" in r["nombre"] and "Pensar a fondo" in r["globo"]

    def test_al_administrador_se_le_dice_el_modelo_escogido(self, tmp_path):
        r = self._reflejar(tmp_path, "SUPER_ADMIN", "automatico", "openai/gpt-oss-20b")
        assert "GPT-OSS 20B" in r["txt"] and "GPT-OSS 20B" in r["nombre"]

    def test_al_gestor_nunca_se_le_nombra_el_modelo(self, tmp_path):
        r = self._reflejar(tmp_path, "AUDITOR", "automatico", "openai/gpt-oss-20b")
        assert "GPT" not in json.dumps(r, ensure_ascii=False)

    def test_el_celular_tiene_donde_decirlo(self):
        assert 'id="pa-modelo-corto"' in HTML
        assert ".pa-modelo-corto:not(:empty){display:inline" in HTML


class TestElModeloSoloElAdministrador:
    """Regla del 06-10: el proveedor y el modelo de IA solo los ve SUPER_ADMIN."""

    def test_la_tarjeta_del_dictamen_guardado(self):
        cuerpo = _funcion("responderGlosa")
        linea = next(x for x in cuerpo.splitlines() if "var modeloUsado =" in x)
        assert "SUPER_ADMIN" in linea and "escHtml(g.modelo_ia)" in linea

    @pytest.mark.parametrize("rol,ve", [("AUDITOR", False), ("SUPER_ADMIN", True)])
    def test_el_panel_viejo_de_reanalizar(self, tmp_path, rol, ve):
        r = _panel_viejo(
            tmp_path,
            "defender",
            {"id": 5, "valor_aceptado": 0},
            "",
            rol=rol,
            respuesta={"dictamen": "x", "modelo_ia": "groq/openai/gpt-oss-120b"},
        )
        assert ("gpt-oss" in r["estado"]) is ve


def _panel_viejo(tmp_path, modo, glosa, llamada, rol="AUDITOR", respuesta=None):
    antes = (
        _PAGINA
        + _MAS
        + _async("aplicarReanalizar")
        + "var CURRENT_GLOSA_ID = 5, CURRENT_GLOSA_DATA = "
        + json.dumps(glosa)
        + ";"
        + "window.USER_ROL = "
        + json.dumps(rol)
        + ";"
        + "_campo('reanalizar-modo', "
        + json.dumps(modo)
        + "); _campo('reanalizar-tono', 'conciliador');"
        + "_el2('reanalizar-status', {textContent: ''}); _el2('btn-aplicar-reanalizar'); _campo('modal-body', '');"
        + "_respuestas.push(_contesta(200, "
        + json.dumps(respuesta or {"dictamen": "x", "valor_aceptado": 0})
        + "));"
    )
    cuerpo = (
        "await aplicarReanalizar("
        + llamada
        + "); return {pedidos: _pedidos, estado: _el['reanalizar-status'].textContent || '',"
        " pregunta: _el['reanalizar-status'].innerHTML || ''};"
    )
    return _esperar(cuerpo, tmp_path, antes)


class TestDefenderEnElPanelViejo:
    """Glosa ACEPTADA con $804.000; «Defender (dictamen formal)» devolvía otra
    vez la aceptación: el servidor usaba lo guardado."""

    GLOSA = {"id": 5, "valor_aceptado": 804000}

    def test_primero_pregunta_que_hacer_con_lo_aceptado(self, tmp_path):
        r = _panel_viejo(tmp_path, "defender", self.GLOSA, "")
        assert r["pedidos"] == []
        assert "Defender todo ($ 0)" in r["pregunta"] and "804.000" in r["pregunta"]

    @pytest.mark.parametrize("eleccion,valor", [("'todo'", "0"), ("'mantener'", "804000")])
    def test_manda_lo_escogido(self, tmp_path, eleccion, valor):
        r = _panel_viejo(tmp_path, "defender", self.GLOSA, eleccion)
        assert r["pedidos"][0]["cuerpo"]["valor_aceptado"] == valor

    def test_sin_nada_aceptado_no_pregunta(self, tmp_path):
        r = _panel_viejo(tmp_path, "defender", {"id": 5, "valor_aceptado": 0}, "")
        assert len(r["pedidos"]) == 1 and "valor_aceptado" not in r["pedidos"][0]["cuerpo"]

    def test_aceptar_100_no_manda_valor(self, tmp_path):
        r = _panel_viejo(tmp_path, "aceptar_total", self.GLOSA, "")
        cuerpo = r["pedidos"][0]["cuerpo"]
        assert cuerpo["modo_respuesta"] == "aceptar_total" and "valor_aceptado" not in cuerpo


class TestCargarUnaGlosaGuardadaDeLaLista:
    """Una fila «g» (glosa ya guardada sin conceptos) ACEPTADA con $804.000
    salía con $0 y «defender»: «Analizar todos» la re-escribía como defensa."""

    def _cargar(self, tmp_path, fila: dict, clave: str, marcado: str = ""):
        antes = (
            _PAGINA
            + _MAS
            + _funcion("paModoDeLaFila")
            + _funcion("cargarConceptoDeFactura")
            + "function seleccionarEntidadEnDesplegable(){}"
            + "_campo('f-valacp', '123'); _campo('f-glosa', '');"
            + "window._factura_conceptos = ["
            + json.dumps(fila)
            + "]; window._concepto_modos = "
            + (json.dumps({clave: marcado}) if marcado else "{}")
            + "; window._concepto_parciales = {};"
            + "cargarConceptoDeFactura("
            + json.dumps(clave)
            + ");"
        )
        return _json(
            "{valor: _el['f-valacp'].value, modo: window._concepto_modo_actual}", tmp_path, antes
        )

    BASE = {"codigo_glosa": "TA0201", "servicio": "CONSULTA ESPECIALIZADA", "eps": "COOSALUD"}

    def test_aceptada_del_todo_se_carga_como_aceptar_100(self, tmp_path):
        fila = dict(self.BASE, id=1, concepto_id=None, valor_aceptado=804000, valor_objetado=804000)
        assert self._cargar(tmp_path, fila, "g1") == {"valor": "804000", "modo": "aceptar_total"}

    def test_aceptada_en_parte_trae_su_valor(self, tmp_path):
        fila = dict(self.BASE, id=1, concepto_id=None, valor_aceptado=300000, valor_objetado=804000)
        assert self._cargar(tmp_path, fila, "g1") == {"valor": "300000", "modo": "defender"}

    def test_lo_marcado_en_la_fila_manda(self, tmp_path):
        fila = dict(self.BASE, id=1, concepto_id=None, valor_aceptado=804000, valor_objetado=804000)
        assert self._cargar(tmp_path, fila, "g1", marcado="defender") == {
            "valor": "0",
            "modo": "defender",
        }

    def test_un_concepto_sigue_arrancando_en_cero(self, tmp_path):
        fila = dict(self.BASE, id=9, concepto_id=7, valor_aceptado=5000, valor_objetado=804000)
        assert self._cargar(tmp_path, fila, "c7") == {"valor": "0", "modo": "defender"}

    def test_la_lista_muestra_lo_mismo(self):
        assert "var modoActual = paModoDeLaFila(key, g);" in HTML


class TestElPdfQueNoSeLee:
    """Contrato 6. Con la glosa abierta, /reanalizar no recibe archivos: el PDF
    subido con «+» se veía en la pastilla, no se leía y después se borraba."""

    def test_la_pastilla_de_la_abierta_no_ofrece_subirlos(self, tmp_path):
        datos = {
            "texto": "",
            "factura": "HUS1",
            "glosa_abierta": 1,
            "soportes": {"estado": "listo", "total": 0},
        }
        html = correr("paPastillasHTML(" + json.dumps(datos) + ")", tmp_path)
        assert "El servidor no tiene soportes de esta factura" in html
        assert "súbalos con «+»" not in html and "f-pdf" not in html

    def test_sin_glosa_abierta_si_los_ofrece(self, tmp_path):
        datos = {"texto": "x", "factura": "HUS1", "soportes": {"estado": "listo", "total": 0}}
        html = correr("paPastillasHTML(" + json.dumps(datos) + ")", tmp_path)
        assert "súbalos con «+»" in html

    def _flecha(self, tmp_path, saltado: str = ""):
        antes = (
            _PAGINA
            + _MAS
            + "_el2('btn-analizar'); _el2('f-pdf', {files: [{name: 'historia_clinica.pdf'}]});"
            + "_campo('f-glosa', ''); _campo('f-valacp', '0');"
            + "window._glosa_id_actual = 1; window._concepto_modo_actual = null;"
            + "var _avisos_pdf = 0, _analizado = 0, _guia = 0;"
            + "paAvisarPdfDeLaAbierta = function(){ _avisos_pdf++; };"
            + "analizar = function(){ _analizado++; }; paGuiaRender = function(){ _guia++; };"
            + "PA_SALTADOS = {_texto: '', valor: true"
            + saltado
            + "};"
            + "paEnviar();"
        )
        return _json("{aviso: _avisos_pdf, analizado: _analizado}", tmp_path, antes)

    def test_la_flecha_avisa_antes_de_rehacer(self, tmp_path):
        assert self._flecha(tmp_path) == {"aviso": 1, "analizado": 0}

    def test_si_el_gestor_sigue_sin_el_pdf_se_rehace(self, tmp_path):
        assert self._flecha(tmp_path, ", _pdfNoSeLee: true") == {"aviso": 0, "analizado": 1}

    def _aviso_de_lo_que_se_suma(self, tmp_path, abierta: str, texto: str = "") -> str:
        antes = (
            _PAGINA
            + _MAS
            + "_el2('pa-pastillas'); _campo('eps-sel', 'COOSALUD', ['OTRA / SIN DEFINIR', 'COOSALUD']);"
            + "_campo('f-glosa', "
            + json.dumps(texto)
            + "); _campo('f-factura', 'HUS0000541440');"
            + "_el2('f-pdf', {files: [{name: 'historia_clinica.pdf'}]});"
            + "paSoportesDelServidor = function(){};"
            + "PA_SOPORTES[_paClaveFactura('HUS0000541440')] = {estado: 'listo', total: 3, tipos: []};"
            + "window._glosa_id_actual = "
            + abierta
            + "; paPintarPastillas();"
        )
        return correr("_el['pa-pastillas'].insertados.join('')", tmp_path, antes)

    def test_con_la_glosa_abierta_no_dice_que_se_suma(self, tmp_path):
        """El aviso de P-75 («Lo que subió se suma…») es para un análisis nuevo:
        al re-analizar la glosa abierta el PDF no se lee."""
        assert "se suma" not in self._aviso_de_lo_que_se_suma(tmp_path, "1")

    def test_en_un_analisis_nuevo_si_lo_dice(self, tmp_path):
        assert "se suma" in self._aviso_de_lo_que_se_suma(tmp_path, "null")

    def test_el_aviso_dice_que_hacer(self):
        cuerpo = _funcion("paAvisarPdfDeLaAbierta")
        assert (
            "Re-analizar rehace la glosa con el texto guardado y no lee los PDF que se"
            " suban aquí; para que lea este PDF, use «Nueva glosa»." in cuerpo
        )
        # Re-analizar solo lee el texto de los soportes del servidor con la IA de
        # pago (desde el 19-11-2026, `glosas._soportes_para_rehacer`): el aviso
        # no puede decir que los usa.
        assert "soportes guardados" not in cuerpo

    def test_la_pregunta_a_los_pdf_vuelve_a_automatico(self):
        cuerpo = _funcion("paPreguntarALosSoportes")
        # 17-11-2026: vale para los dos modos de una vez («Pensar a fondo» e «IA
        # de pago»), y vuelve con la misma función de los demás sitios.
        i = cuerpo.index("paIAEsDeUnaVez(PA_IA.modo)")
        assert "paIAVolverAAutomatico();" in cuerpo[i : i + 200]
        assert i < cuerpo.index("fetch('/consultas/soportes'")
        assert "PA_IA.modo = 'automatico';" in _funcion("paIAVolverAAutomatico")

    def test_la_tarjeta_ya_no_ofrece_agregar_pdf_al_reanalizar(self):
        cuerpo = _funcion("responderGlosa")
        assert "agregar PDFs nuevos" not in cuerpo
        assert "Suba los soportes PDF al formulario de la izquierda" not in cuerpo
        assert re.search(r"Para que lea un PDF (nuevo|suyo), use «Nueva glosa»", cuerpo)
