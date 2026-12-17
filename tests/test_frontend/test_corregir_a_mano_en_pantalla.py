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
import re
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
        assert (
            'data-pa-accion="abrir-corregir-amano" data-pa-dato="\'+r.glosa_id+\'" '
            "data-pa-dato2=\"lote-'+j+'\"" in lote
        )
        assert "id=\"amano-lote-'+j+'\"" in lote
        assert "id=\"lote-veredicto-'+j+'\"" in lote
        assert 'id="lote-veredicto-al-dia"' in lote

    def test_en_la_pestana_herramientas_del_resultado(self):
        render = _funcion("function renderResult(")
        assert (
            'data-pa-accion="abrir-corregir-amano" data-pa-dato="\'+_idDeLaGlosa+\'" '
            "data-pa-dato2=\"inline-'+_idDeLaGlosa+'\"" in render
        )
        assert "id=\"amano-inline-'+_idDeLaGlosa+'\"" in render
        # 01-12-2026: Yesid: «quita refinar mejor». En su lugar, «📋 Respuesta de DGH».
        assert 'onclick="toggleRefinarInline(this)"' not in render
        assert (
            'data-pa-accion="abrir-respuesta-dgh" data-pa-dato="\'+_idDeLaGlosa+\'" '
            "data-pa-dato2=\"inline-'+_idDeLaGlosa+'\"" in render
        )

    def test_en_la_tarjeta_del_dictamen_ya_generado(self):
        assert (
            'data-pa-accion="abrir-corregir-amano" data-pa-dato="\' + g.id + \'" data-pa-dato2="previo"'
            in HTML
        )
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
        assert (
            'data-pa-accion="lote-marcar-respondida" data-pa-dato="41" data-pa-dato2="HUS0000577566"'
            in r["caja"]
        )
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

    # 28-11-2026: con el cuadro del fundamento normativo.
    def _con_normas(self, texto, normas, normas_antes, confirma=True,
                    original="EL ESCRITO DE ANTES, TAL CUAL.") -> dict:  # fmt: skip
        js = (
            self.BASE
            + f"var preguntas = []; function confirm(m){{ preguntas.push(m); return {json.dumps(confirma)}; }}"
            + "var ta = _el('amano-texto-lote-0'); var st = _el('amano-status-lote-0');"
            + "var nt = _el('amano-normas-lote-0');"
            + f"ta.value = {json.dumps(texto)}; ta.setAttribute('data-original', {json.dumps(original)});"
            + f"nt.value = {json.dumps(normas)}; nt.setAttribute('data-original', {json.dumps(normas_antes)});"
            + "guardarCorregirAMano(5, 'lote-0', null).then(function(){"
            + "  process.stdout.write(JSON.stringify({pedidos: pedidos, estado: st.textContent,"
            + "   preguntas: preguntas})); });"
        )
        return json.loads(_correr(js))

    def test_cambiar_solo_las_normas_se_manda(self):
        original = "EL ESCRITO DE ANTES, TAL CUAL."
        r = self._con_normas(
            original, "LEY 1751 DE 2015\n\n", "LEY 1751 DE 2015\nDECRETO 4747 DE 2007"
        )
        assert r["pedidos"] == [
            [
                "/glosas/5/escrito-a-mano",
                "POST",
                {"texto": original, "normas": ["LEY 1751 DE 2015"]},
            ]
        ]

    def test_si_nada_cambio_lo_dice_y_no_manda(self):
        r = self._con_normas(
            "EL ESCRITO DE ANTES, TAL CUAL.", "  LEY 1751   DE 2015 \n\n", "LEY 1751 DE 2015"
        )
        assert r["pedidos"] == []
        assert "Ni el escrito ni el fundamento normativo cambiaron" in r["estado"]

    def test_vaciar_el_fundamento_pregunta_antes(self):
        r = self._con_normas(
            "EL ESCRITO DE ANTES, TAL CUAL.", "", "LEY 1751 DE 2015", confirma=False
        )
        assert r["pedidos"] == [] and len(r["preguntas"]) == 1
        assert "sale del escrito y del PDF radicable" in r["preguntas"][0]
        r = self._con_normas(
            "EL ESCRITO DE ANTES, TAL CUAL.", "", "LEY 1751 DE 2015", confirma=True
        )
        assert r["pedidos"][0][2]["normas"] == []


# ── 28-11-2026 (FAMISANAR HUS0000576192, 27-11) ─────────────────────────────────


RENDERS = (
    "function renderMedallasDictamen(){ return '[MEDALLAS]'; }"
    "function renderRiesgoRatificacion(){ return '[RIESGO]'; }"
    "function renderAccionIA(){ return '[ACCION]'; }"
    "function renderConfianzaPanel(){ return '[CONFIANZA]'; }"
    "function renderVerificacionCitas(){ return '[CITAS]'; }"
    "function renderAutoPilotPanel(){ return '[PILOTO]'; }"
)


class TestPorQueDelEscritoCambiado:
    """Después de «Corregir a mano» o de «Refinar», «Por qué este veredicto» seguía con
    las medallas, el riesgo y la confianza del escrito del análisis, sin decirlo."""

    def _pintar(self, d) -> str:
        js = (
            _funcion("function pintarPorQueDelEscritoCambiado(")
            + RENDERS
            + f"process.stdout.write(pintarPorQueDelEscritoCambiado({json.dumps(d)}, ''));"
        )
        return _correr(js)

    def test_a_mano_lo_dice_y_aparta_lo_del_analisis(self):
        h = self._pintar(
            {
                "escrito_cambiado": "A_MANO",
                "riesgo_ratificacion": {},
                "accion_ia": 1,
                "confianza": {},
                "verificacion_citas": {},
                "auto_pilot": {},
            }  # fmt: skip
        )
        assert "El escrito se cambió a mano después del análisis." in h
        del_analisis = h.index("Del análisis, con el escrito de antes")
        assert h.index("[CITAS]") < del_analisis, "las citas son del escrito nuevo: van antes"
        for viejo in ("[MEDALLAS]", "[RIESGO]", "[ACCION]", "[CONFIANZA]", "[PILOTO]"):
            assert h.index(viejo) > del_analisis, viejo

    def test_con_refinar_tambien(self):
        assert "El escrito se cambió con «Refinar»" in self._pintar({"escrito_cambiado": "REFINAR"})

    def test_el_resultado_la_usa_cuando_el_escrito_cambio(self):
        render = _funcion("function renderResult(")
        assert "d.escrito_cambiado" in render
        assert "pintarPorQueDelEscritoCambiado(d, scoreColor)" in render

    def test_aplicar_el_veredicto_anota_de_donde_salio_el_escrito(self):
        js = (
            _funcion("function aplicarVeredictoAlResultado(")
            + "var r = {dictamen: 'VIEJO'}; var s = {dictamen: 'VIEJO'};"
            + "aplicarVeredictoAlResultado(r, {dictamen_html: 'N', veredicto_origen: 'A_MANO',"
            + " bloqueado_para_radicar: false});"
            + "aplicarVeredictoAlResultado(s, {dictamen_html: 'N'});"
            + "process.stdout.write(JSON.stringify([r.escrito_cambiado || null, s.escrito_cambiado || null]));"
        )
        assert json.loads(_correr(js)) == ["A_MANO", None]


class TestLasNormasQueElEscritoNoNombra:
    BASE = (
        DOM
        + ESC
        + _funcion("function _claveDeLaNorma(")
        + _funcion("function _elEscritoNombraLaNorma(")
        + _funcion("function _amanoNormasQueNoNombra(")
    )

    def _revisar(self, escrito: str, normas: list[str]) -> dict:
        js = (
            self.BASE
            + "_el('amano-normas-aviso-x'); var ta = _el('amano-texto-x'); var nt = _el('amano-normas-x');"
            + f"ta.value = {json.dumps(escrito)}; nt.value = {json.dumps(chr(10).join(normas))};"
            + "var f = _amanoNormasQueNoNombra('x');"
            + "process.stdout.write(JSON.stringify({faltan: f, aviso: _els['amano-normas-aviso-x'].innerHTML}));"
        )
        return json.loads(_correr(js))

    def test_avisa_la_que_el_escrito_no_nombra(self):
        r = self._revisar(
            "ESE HUS NO ACEPTA LA GLOSA, CONFORME A LA LEY 1751 DE 2015.",
            ["LEY 1751 DE 2015, ARTÍCULO 15", "DECRETO 4747 DE 2007, ARTÍCULO 20"],
        )
        assert r["faltan"] == ["DECRETO 4747 DE 2007, ARTÍCULO 20"]
        assert "no nombra esta norma" in r["aviso"] and "quítela" in r["aviso"]

    @pytest.mark.parametrize(
        "escrito",
        ["según la Ley Estatutaria 1751 de 2015", "LEY 1751/2015", "la ley 1751, artículo 15"],
    )
    def test_reconoce_la_ley_escrita_de_otras_formas(self, escrito):
        assert self._revisar(escrito, ["LEY 1751 DE 2015"])["faltan"] == []

    def test_las_abreviaturas_y_las_palabras_de_en_medio(self):
        r = self._revisar(
            "Conforme a la Res. 2765/2025, al Dec. 780 de 2016 y al Decreto 1.011 de 2006.",
            [
                "RESOLUCIÓN 2765 DE 2025",
                "DECRETO ÚNICO REGLAMENTARIO 780 DE 2016",
                "DECRETO 1011 DE 2006",
            ],
        )
        assert r["faltan"] == []

    def test_la_ley_100_no_es_la_ley_1000(self):
        assert self._revisar("LA LEY 1000 DE 2005", ["LEY 100 DE 1993"])["faltan"] == [
            "LEY 100 DE 1993"
        ]

    def test_la_sentencia_con_o_sin_guion(self):
        assert (
            self._revisar("la Sentencia T 760 de 2008", ["SENTENCIA T-760 DE 2008"])["faltan"] == []
        )

    def test_de_un_articulo_de_codigo_no_se_avisa_nada(self):
        r = self._revisar(
            "ESE HUS NO ACEPTA LA GLOSA.",
            ["ARTÍCULO 871 DEL CÓDIGO DE COMERCIO", "CONSTITUCIÓN POLÍTICA, ARTÍCULO 49"],
        )
        assert r == {"faltan": [], "aviso": ""}

    def test_lo_que_se_muestra_va_escapado(self):
        r = self._revisar("NADA", ['LEY 1751 <img src=x onerror="1">'])
        assert "<img" not in r["aviso"] and "&lt;img" in r["aviso"]


class TestElAvisoRojoSeBorraAlEscribir:
    def test_se_borra_el_rojo_y_no_lo_demas(self):
        js = (
            DOM
            + "function _amanoNormasQueNoNombra(){ return []; }"
            + _funcion("function _amanoAlEscribir(")
            + "var st = _el('amano-status-lote-0'); st.className = 'refinar-status err';"
            + "st.textContent = 'El escrito no cambió: no hay nada que guardar.';"
            + "var ok = _el('amano-status-lote-1'); ok.className = 'refinar-status';"
            + "ok.textContent = 'Aquí está el texto que pegó en «Refinar».';"
            + "_amanoAlEscribir('lote-0'); _amanoAlEscribir('lote-1');"
            + "process.stdout.write(JSON.stringify([st.className, st.textContent, ok.textContent]));"
        )
        assert json.loads(_correr(js)) == [
            "refinar-status",
            "",
            "Aquí está el texto que pegó en «Refinar».",
        ]


class TestLaCajaTraeElFundamento:
    BASE = (
        DOM
        + ESC
        + _funcion("function _detalleDelError(")
        + _funcion("function _amanoCaja(")
        + _funcion("async function abrirCorregirAMano(")
        + _funcion("function _amanoConElTextoDeRefinar(")
        + "function toast(){} function resMostrarPestana(){} function cerrarCorregirAMano(){}"
        + "function authH(){ return {}; } function setTimeout(f){ f(); }"
        + "function _amanoAlEscribir(){} function _amanoNormasQueNoNombra(){}"
        + "function _escuchable(e){ e.addEventListener = function(t, f){ e['on' + t] = f; }; return e; }"
    )

    def _abrir(self, normas, texto_previo=None) -> dict:
        respuesta = {"se_puede_corregir": True, "texto": "EL ESCRITO GUARDADO.", "escritos": 1,
                     "normas": normas}  # fmt: skip
        previo = json.dumps(texto_previo) if texto_previo is not None else "undefined"
        js = (
            self.BASE
            + f"async function fetch(){{ return {{ok: true, status: 200, json: async function(){{ return {json.dumps(respuesta)}; }}}}; }}"
            + "var caja = _el('amano-lote-0'); caja.style.display = 'none';"
            + "var ta = _escuchable(_el('amano-texto-lote-0'));"
            # Como el navegador: el cuadro de normas existe solo si se pintó.
            + (
                "var nt = _escuchable(_el('amano-normas-lote-0'));"
                if normas is not None
                else "var nt = {value: null, getAttribute: function(){ return null; }};"
            )
            + "var st = _el('amano-status-lote-0');"
            + f"abrirCorregirAMano(5, 'lote-0', {previo}).then(function(){{"
            + "  process.stdout.write(JSON.stringify({html: caja.innerHTML, texto: ta.value,"
            + "   normas: nt.value, normasAntes: nt.getAttribute('data-original'),"
            + "   escucha: typeof nt.oninput, estado: st.textContent})); });"
        )
        return json.loads(_correr(js))

    def test_con_recuadro_trae_las_normas_una_por_renglon(self):
        r = self._abrir(["LEY 1751 DE 2015", "DECRETO 4747 DE 2007"])
        assert 'id="amano-normas-lote-0"' in r["html"] and "Fundamento normativo" in r["html"]
        assert r["normas"] == r["normasAntes"] == "LEY 1751 DE 2015\nDECRETO 4747 DE 2007"
        assert r["escucha"] == "function"
        assert r["texto"] == "EL ESCRITO GUARDADO."

    def test_sin_recuadro_no_pone_el_cuadro(self):
        r = self._abrir(None)
        assert "amano-normas" not in r["html"]
        assert "Conexión" not in r["html"] and 'id="amano-texto-lote-0"' in r["html"]
        assert r["texto"] == "EL ESCRITO GUARDADO."

    def test_el_texto_que_vino_de_refinar_va_al_cuadro_del_escrito(self):
        r = self._abrir(None, texto_previo="ESE HUS NO ACEPTA LA GLOSA. TEXTO PEGADO EN REFINAR.")
        assert r["texto"] == "ESE HUS NO ACEPTA LA GLOSA. TEXTO PEGADO EN REFINAR."
        assert "pegó en «Refinar»" in r["estado"]


class TestElEscritoPegadoEnRefinar:
    """Yesid pegó el escrito corregido en «Refinar» (27-11): la IA lo tomó como la
    instrucción, devolvió el mismo texto y la llamada se pagó igual."""

    BASE = (
        re.search(r"var REFINAR_PARECE_UN_ESCRITO = \d+;", HTML).group(0)
        + _funcion("function _refinarOCorregirAMano(")
        + "var abiertos = []; function abrirCorregirAMano(g, c, t){ abiertos.push([g, c, t]); }"
    )

    def _decidir(self, msg: str, confirma: bool) -> dict:
        js = (
            self.BASE
            + f"var preguntas = 0; function confirm(){{ preguntas++; return {json.dumps(confirma)}; }}"
            + f"var va = _refinarOCorregirAMano({json.dumps(msg)}, 9, 'inline-9');"
            + "process.stdout.write(JSON.stringify({va: va, abiertos: abiertos, preguntas: preguntas}));"
        )
        return json.loads(_correr(js))

    def test_una_instruccion_corta_va_a_la_ia_sin_preguntar(self):
        assert self._decidir("acorte el segundo párrafo", True) == {
            "va": True,
            "abiertos": [],
            "preguntas": 0,
        }

    def test_un_escrito_largo_va_a_corregir_a_mano_si_lo_acepta(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " * 30
        r = self._decidir(escrito, True)
        assert r["va"] is False and r["preguntas"] == 1
        assert r["abiertos"] == [[9, "inline-9", escrito.strip()]]

    def test_si_no_lo_acepta_va_a_refinar(self):
        r = self._decidir("ESE HUS NO ACEPTA LA GLOSA. " * 30, False)
        assert r["va"] is True and r["abiertos"] == []

    @pytest.mark.parametrize(
        "funcion",
        [
            "async function aplicarRefinarLote(",
            "async function aplicarRefinarInline(",
            "async function refinarDictamenPrevio(",
            "async function aplicarRefinar(",
        ],
    )
    def test_cada_refinar_pregunta_antes_de_llamar_a_la_ia(self, funcion):
        cuerpo = _funcion(funcion)
        assert "_refinarOCorregirAMano(" in cuerpo
        assert cuerpo.index("_refinarOCorregirAMano(") < cuerpo.index("fetch(")
