"""«Corregir a mano» y el veredicto de «Refinar», en la pantalla (P-256, 26-11-2026).

Yesid, 26-11-2026: «ya vimos que el boton refinar empeora el escrito en vez de
mejorarlo», y sobre las dos propuestas: «haga las dos».

- El botón «✍ Corregir a mano» está donde está «Refinar»: en el resultado
  (pestaña «Herramientas»), en cada concepto del lote, en la tarjeta «Dictamen ya
  generado» y en la ventana de Historial.
- Después de «Refinar» o de «Corregir a mano», la pantalla dice el veredicto nuevo
  (LISTO, o NO LISTO y por qué), y lo que depende de él se pone al día.
- En el lote, la copia de «Herramientas» de cada concepto abría el «Refinar» del
  primero de la lista: ahora lleva al del propio concepto.

Las funciones se corren de verdad con Node, sacadas tal cual de `static/index.html`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")


def _funcion(nombre: str) -> str:
    """Una función de index.html tal cual, balanceando llaves."""
    i = HTML.index(nombre)
    prof, k = 0, HTML.index("{", i)
    while k < len(HTML):
        if HTML[k] == "{":
            prof += 1
        elif HTML[k] == "}":
            prof -= 1
            if prof == 0:
                break
        k += 1
    return HTML[i : k + 1]


def _correr(js: str) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


ESC = _funcion("function escHtml(v)")


class TestDondeEstaElBoton:
    def test_en_cada_concepto_del_lote(self):
        lote = _funcion("async function procesarConceptosSecuencial")
        assert "abrirCorregirAMano('+r.glosa_id+',\\'lote-'+j+'\\')" in lote
        assert "id=\"amano-lote-'+j+'\"" in lote
        assert "id=\"lote-veredicto-'+j+'\"" in lote
        assert 'id="lote-veredicto-al-dia"' in lote

    def test_en_la_pestana_herramientas_del_resultado(self):
        render = _funcion("function renderResult(")
        assert "abrirCorregirAMano('+_idDeLaGlosa+',\\'inline-'+_idDeLaGlosa+'\\')" in render
        assert "id=\"amano-inline-'+_idDeLaGlosa+'\"" in render
        assert 'onclick="toggleRefinarInline(this)"' in render

    def test_en_la_tarjeta_del_dictamen_ya_generado(self):
        assert "abrirCorregirAMano(' + g.id + ',\\'previo\\')" in HTML
        assert 'id="dictamen-previo-veredicto"' in HTML and 'id="amano-previo"' in HTML

    def test_en_la_ventana_de_historial(self):
        assert "abrirCorregirAMano(CURRENT_GLOSA_ID,'modal')" in HTML
        assert 'id="amano-modal"' in HTML
        assert "cerrarCorregirAMano('modal')" in _funcion("async function verDictamen(")

    def test_llama_a_la_ruta_del_servidor(self):
        assert "'/escrito-a-mano'" in _funcion("async function abrirCorregirAMano(")
        assert "method: 'POST'" in _funcion("async function guardarCorregirAMano(")


class TestCadaRefinarDiceElVeredicto:
    @pytest.mark.parametrize(
        "funcion",
        [
            "async function aplicarRefinarLote(",
            "async function aplicarRefinarInline(",
            "async function refinarDictamenPrevio(",
        ],
    )
    def test_pone_el_escrito_y_el_veredicto(self, funcion):
        cuerpo = _funcion(funcion)
        assert "despuesDelCambio(" in cuerpo
        assert "avisarVeredictoDelCambio(" in cuerpo

    def test_la_ventana_de_historial_tambien(self):
        cuerpo = _funcion("async function aplicarRefinar(")
        assert "pintarVeredictoDelCambio(d)" in cuerpo
        assert "avisarVeredictoDelCambio(" in cuerpo

    def test_la_tarjeta_ya_no_le_pone_a_lastresult_el_escrito_de_otra_glosa(self):
        assert "if(lastResult) lastResult.dictamen = d.dictamen_html;" not in _funcion(
            "async function refinarDictamenPrevio("
        )
        previo = _funcion("function despuesDelCambio(")
        assert "String(lastResult.glosa_id) === String(glosaId)" in previo


VEREDICTO = ESC + _funcion("function pintarVeredictoDelCambio(")


class TestLaCajaDelVeredicto:
    def _pintar(self, d) -> str:
        return _correr(
            VEREDICTO + f"process.stdout.write(pintarVeredictoDelCambio({json.dumps(d)}));"
        )

    def test_no_listo_dice_por_que_y_no_deja_pasar_html(self):
        h = self._pintar(
            {"bloqueado_para_radicar": True, "motivos_bloqueo": ['El escrito <img onerror="x">']}
        )
        assert "NO LISTO PARA RADICAR" in h
        assert "&lt;img" in h and "<img" not in h
        assert "veredicto-cambio-bloqueado" in h

    def test_listo(self):
        h = self._pintar({"bloqueado_para_radicar": False, "motivos_bloqueo": []})
        assert "LISTO PARA RADICAR" in h and "NO LISTO" not in h

    def test_listo_con_datos_por_completar(self):
        h = self._pintar({"bloqueado_para_radicar": False, "faltan_datos": ["Falta el soporte"]})
        assert "complete" in h and "Falta el soporte" in h
        assert "veredicto-cambio-falta" in h

    def test_lo_que_no_se_puede_volver_a_mirar_se_dice(self):
        h = self._pintar(
            {
                "bloqueado_para_radicar": True,
                "motivos_bloqueo": ["La fila del plan"],
                "sin_revisar": ["La fila del plan"],
            }
        )
        assert "Esto lo marcó el análisis" in h
        assert "volviendo a analizar el concepto, y eso rehace el escrito" in h

    def test_sin_veredicto_no_pinta_nada(self):
        assert self._pintar({"dictamen_html": "x"}) == ""


class TestElResultadoQuedaAlDia:
    def test_aplicar_el_veredicto(self):
        js = (
            _funcion("function aplicarVeredictoAlResultado(")
            + "var r = {dictamen: 'VIEJO', bloqueado_para_radicar: false, motivos_bloqueo: []};"
            + "aplicarVeredictoAlResultado(r, {dictamen_html: 'NUEVO', bloqueado_para_radicar: true,"
            + " motivos_bloqueo: ['M'], faltan_datos: ['F'], verificacion_citas: {verificado: true}});"
            + "process.stdout.write(JSON.stringify(r));"
        )
        r = json.loads(_correr(js))
        assert r["dictamen"] == "NUEVO"
        assert r["bloqueado_para_radicar"] is True
        assert r["motivos_bloqueo"] == ["M"] and r["faltan_datos"] == ["F"]
        assert r["verificacion_citas"] == {"verificado": True}


# Un DOM de mentiras: lo mínimo que tocan las funciones del lote.
DOM = r"""
var _els = {};
function _el(id){
  if(!_els[id]) _els[id] = {id: id, innerHTML: '', style: {}, value: '', disabled: false,
    attrs: {}, className: '', textContent: '',
    setAttribute: function(k, v){ this.attrs[k] = String(v); },
    getAttribute: function(k){ return this.attrs[k] === undefined ? null : this.attrs[k]; },
    removeAttribute: function(k){ delete this.attrs[k]; },
    closest: function(){ return null; },
    focus: function(){ window._enfocado = this.id; },
    scrollIntoView: function(){}};
  return _els[id];
}
var window = {};
var document = {
  getElementById: function(id){ return _els[id] || null; },
  querySelector: function(sel){ return _els['q:' + sel] || null; }
};
"""


class TestLaTarjetaDelLote:
    BASE = DOM + _funcion("function _loteVeredictoAlDia(")

    def _correr_lote(self, lote, al_pintar, faltaron=0) -> dict:
        js = (
            self.BASE
            + "_el('lote-veredicto-al-dia'); var boton = _el('btn-marcar-respondida');"
            + "var sinMarcar = _el('q:.batch-results-wrap .lote-sin-marcar');"
            + f"window._lote_resultados = {json.dumps(lote)};"
            + f"window._lote_no_listos_al_pintar = {al_pintar};"
            + f"window._lote_faltaron = {faltaron};"
            + "window._lote_padre = {id: 41, factura: 'HUS0000577566'};"
            + "_loteVeredictoAlDia();"
            + "process.stdout.write(JSON.stringify({caja: _els['lote-veredicto-al-dia'].innerHTML,"
            + " boton: boton.style.display || '', sinMarcar: sinMarcar.style.display || '',"
            + " faltan: window._faltanDatosLote}));"
        )
        return json.loads(_correr(js))

    def test_si_el_ultimo_no_listo_quedo_listo_ofrece_marcar_la_factura(self):
        r = self._correr_lote([{"n": 1, "codigo": "TA0201", "bloqueado": False}], al_pintar=1)
        assert "ningún concepto dice" in r["caja"]
        assert "confirmarDatosLoteYMarcar(41,'HUS0000577566',this)" in r["caja"]
        assert r["sinMarcar"] == "none"

    def test_si_un_listo_quedo_no_listo_esconde_el_boton(self):
        r = self._correr_lote([{"n": 1, "codigo": "TA0201", "bloqueado": True}], al_pintar=0)
        assert "1 concepto(s) dicen" in r["caja"]
        assert r["boton"] == "none"
        assert "confirmarDatosLoteYMarcar" not in r["caja"]

    def test_con_conceptos_que_fallaron_no_ofrece_marcar(self):
        r = self._correr_lote([{"n": 1, "codigo": "TA0201", "bloqueado": False}], 1, faltaron=2)
        assert "ningún concepto dice" in r["caja"]
        assert "confirmarDatosLoteYMarcar" not in r["caja"]

    def test_si_quedo_como_al_pintar_no_dice_nada(self):
        r = self._correr_lote([{"n": 1, "codigo": "TA0201", "bloqueado": True}], al_pintar=1)
        assert r["caja"] == "" and r["boton"] == ""

    def test_cuenta_los_datos_pendientes_de_los_listos(self):
        lote = [{"n": 3, "codigo": "SO0101", "bloqueado": False,
                 "completo": {"faltan_datos": ["Falta el soporte"]}}]  # fmt: skip
        r = self._correr_lote(lote, al_pintar=1)
        assert r["faltan"] == ["Concepto 3 (SO0101): Falta el soporte"]


class TestElConceptoDelLoteSeVuelveAPintar:
    def test_lleva_el_escrito_el_veredicto_y_el_letrero_nuevos(self):
        js = (
            DOM
            + _funcion("function aplicarVeredictoAlResultado(")
            + _funcion("function _loteDespuesDelCambio(")
            + "var pintado = null, cerrado = null, letrero = 0, alDia = 0;"
            + "function renderResult(d, destino){ pintado = destino.id; destino.innerHTML = 'RESULTADO:' + d.dictamen; }"
            + "function cerrarCorregirAMano(c){ cerrado = c; }"
            + "function cargarBadgesConfianza(){ letrero++; }"
            + "function _loteVeredictoAlDia(){ alDia++; }"
            + "var badge = _el('badge'); var det = {querySelector: function(){ return badge; }};"
            + "_els['q:details[data-lote-idx=\"0\"]'] = det;"
            + "_el('lote-body-0'); _el('lote-veredicto-0');"
            + "var completo = {glosa_id: 9, dictamen: 'VIEJO', bloqueado_para_radicar: false};"
            + "window._lote_resultados = [{n: 1, bloqueado: false, html: 'VIEJO', completo: completo,"
            + " snap: {dictamen: 'VIEJO'}}];"
            + "_loteDespuesDelCambio(0, {dictamen_html: 'NUEVO', bloqueado_para_radicar: true,"
            + " motivos_bloqueo: ['M']}, '<b>CAJA</b>');"
            + "var it = window._lote_resultados[0];"
            + "process.stdout.write(JSON.stringify({pintado: pintado, cuerpo: _els['lote-body-0'].innerHTML,"
            + " html: it.html, bloqueado: it.bloqueado, snap: it.snap.dictamen,"
            + " completo: it.completo.bloqueado_para_radicar, caja: _els['lote-veredicto-0'].innerHTML,"
            + " cerrado: cerrado, bq: badge.getAttribute('data-conf-bloqueado'), letrero: letrero, alDia: alDia}));"
        )
        r = json.loads(_correr(js))
        assert r["pintado"] == "lote-body-0", "se pinta en la caja del concepto, no en toda el área"
        assert r["cuerpo"] == r["html"] == "RESULTADO:NUEVO"
        assert r["bloqueado"] is True and r["completo"] is True
        assert r["snap"] == "NUEVO"
        assert r["caja"] == "<b>CAJA</b>" and r["cerrado"] == "lote-0"
        assert r["bq"] == "1" and r["letrero"] == 1 and r["alDia"] == 1


class TestElRefinarDeLaCopiaDelLote:
    def test_lleva_al_refinar_del_propio_concepto(self):
        js = (
            DOM
            + _funcion("function toggleRefinarInline(")
            + "var llamado = false; function resMostrarPestana(){ llamado = true; }"
            + "function setTimeout(f){ f(); }"
            + "_el('lote-refinar-msg-2'); _el('refinar-inline');"
            + "var det = {getAttribute: function(){ return '2'; }};"
            + "var btn = {closest: function(s){ return s === 'details[data-lote-idx]' ? det : null; }};"
            + "toggleRefinarInline(btn);"
            + "process.stdout.write(JSON.stringify({foco: window._enfocado || '', llamado: llamado,"
            + " panel: _els['refinar-inline'].style.display || ''}));"
        )
        r = json.loads(_correr(js))
        assert r == {"foco": "lote-refinar-msg-2", "llamado": False, "panel": ""}


class TestGuardarACorregirAMano:
    BASE = (
        DOM
        + _funcion("function _detalleDelError(")
        + _funcion("async function guardarCorregirAMano(")
        + "var pedidos = []; var cambios = []; var avisos = [];"
        + "function authH(){ return {Authorization: 'x'}; }"
        + "function despuesDelCambio(c, g, d, a){ cambios.push([c, g, a]); }"
        + "function avisarVeredictoDelCambio(d, t){ avisos.push(t); }"
        + "function _amanoCaja(){ return null; } function cerrarCorregirAMano(){}"
        + "function pintarVeredictoDelCambio(){ return ''; }"
        + "async function fetch(url, op){ pedidos.push([url, op.method, JSON.parse(op.body)]);"
        + "  return {ok: true, status: 200, json: async function(){"
        + "    return {dictamen_html: 'NUEVO', bloqueado_para_radicar: false, gemelos: 0}; }}; }"
    )

    def _guardar(self, texto: str, original: str = "EL ESCRITO DE ANTES, TAL CUAL.") -> dict:
        js = (
            self.BASE
            + "var ta = _el('amano-texto-lote-0'); var st = _el('amano-status-lote-0');"
            + f"ta.value = {json.dumps(texto)}; ta.setAttribute('data-original', {json.dumps(original)});"
            + "guardarCorregirAMano(5, 'lote-0', null).then(function(){"
            + "  process.stdout.write(JSON.stringify({pedidos: pedidos, cambios: cambios,"
            + "   avisos: avisos, estado: st.textContent})); });"
        )
        return json.loads(_correr(js))

    def test_corto_no_se_manda(self):
        r = self._guardar("corto")
        assert r["pedidos"] == [] and "menos de 20 letras" in r["estado"]

    def test_igual_no_se_manda(self):
        r = self._guardar("  EL ESCRITO   DE ANTES, TAL CUAL. ")
        assert r["pedidos"] == [] and "no cambió" in r["estado"]

    def test_cambiado_se_manda_tal_cual_y_se_pone_en_su_sitio(self):
        texto = "ESE HUS NO ACEPTA LA GLOSA.\nSEGUNDO RENGLÓN DEL ESCRITO."
        r = self._guardar(texto + "\r\n")
        assert r["pedidos"] == [["/glosas/5/escrito-a-mano", "POST", {"texto": texto}]]
        assert r["cambios"][0][:2] == ["lote-0", 5]
        assert "Corregido a mano" in r["cambios"][0][2]
        assert r["avisos"] == ["Escrito corregido a mano"]
