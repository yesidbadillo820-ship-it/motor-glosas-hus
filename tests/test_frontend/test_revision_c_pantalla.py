"""La tercera revisión en contra de «Analizar glosa» (static/index.html), 20-10-2026.

Confirmó, entre otros, estos defectos de la pantalla (los números 3 a 6 de la
revisión c):

- 3 y 5: en un análisis NUEVO, el segundo «Continuar» de la guía dejaba pasar
  lo aceptado mayor que lo objetado que leyó la vista previa. /analizar lo
  niega siempre (422 «Lo aceptado … pasa lo objetado …»), así que el gestor
  pagaba la IA para nada, y «Volver a intentar» mandaba la misma cifra y la
  volvía a pagar. Decisión del frente: con un objetado conocido la guía no lo
  deja pasar en ningún caso y dice por qué; tras ese 422, «Volver a intentar»
  abre la pregunta del valor, y lo objetado que nombra el «no» del servidor
  queda como el conocido de ese texto (si la vista previa no lo había leído).
- 4: re-analizar salía bien, pero si el gestor ya había pasado a un concepto,
  la tarjeta de la glosa seguía con el dictamen viejo y «Copiar texto» copiaba
  ese, mientras la base ya tenía el nuevo.
- 6: la página escribía «500.5» o «512.4» en «Valor aceptado» y su propio
  lector (paLeerPesos) no lo lee: la pastilla culpaba al gestor de una cifra
  que había escrito ella y no dejaba analizar.

Estas pruebas EJECUTAN con Node las funciones de la página contra datos armados
(los arneses de test_analizar_como_claude.py y test_revision_pantalla_1910.py)
y fallan con el código de antes. El 4 y el 5 se comprobaron además en Chromium
con el servidor simulado.
"""

from __future__ import annotations

import json
from pathlib import Path

from test_analizar_como_claude import HTML, _PAGINA, _funcion, _json
from test_revision_pantalla_1910 import _MAS, _async, _esperar

TEXTO = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"
NIEGA = "Lo aceptado ($900.000) pasa lo objetado ($804.000). Revise el valor aceptado."


def _si_hay(nombre: str) -> str:
    """La función de la página, o nada si todavía no existe (así la prueba
    falla por lo que pasa en pantalla y no por un nombre que falta)."""
    return _funcion(nombre) if ("function " + nombre + "(") in HTML else ""


class TestLoAceptadoDeMasEnUnAnalisisNuevo:
    """Hallazgos 3 y 5. Glosa nueva: la vista previa leyó $804.000 y el gestor
    escribe 900.000 en la guía."""

    PREPARAR = (
        "window._glosa_id_actual = null; _campo('f-glosa', "
        + json.dumps(TEXTO)
        + "); PA_OBJETADO = {texto: "
        + json.dumps(TEXTO)
        + ", valor: 804000};"
    )

    def _guia(self, tmp_path, cifras: list[str], preparar: str = PREPARAR):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '0'); _el2('pa-guia-paso'); var _enviados = 0;"
            + "function paEnviar(){ _enviados++; }"
            + "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + preparar
            + "".join("paGuiaResponder(" + json.dumps(c) + ");" for c in cifras)
        )
        return _json(
            "{valor: _el['f-valacp'].value, avisos: _el['pa-guia-paso'].insertados,"
            " enviados: _enviados}",
            tmp_path,
            antes,
        )

    def test_el_segundo_continuar_tampoco_lo_deja_pasar(self, tmp_path):
        r = self._guia(tmp_path, ["900.000", "900.000"])
        assert r["valor"] == "0", "lo aceptado de más pasó con el segundo «Continuar»"
        assert r["enviados"] == 0, "se lanzó un análisis que el servidor niega siempre"
        assert "otra vez" not in r["avisos"][-1], "invitaba a confirmar lo que se niega"

    def test_dice_por_que(self, tmp_path):
        aviso = self._guia(tmp_path, ["900.000"])["avisos"][-1]
        assert "$ 900.000" in aviso and "$ 804.000" in aviso
        assert "no se puede aceptar más de lo que la entidad objetó" in aviso
        assert "el análisis no lo deja pasar" in aviso

    def test_con_la_glosa_abierta_sigue_diciendo_re_analizar(self, tmp_path):
        aviso = self._guia(
            tmp_path,
            ["900.000"],
            "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
        )["avisos"][-1]
        assert "re-analizar no lo deja pasar" in aviso

    def test_corregida_la_cifra_sigue(self, tmp_path):
        r = self._guia(tmp_path, ["900.000", "300.000"])
        assert r["valor"] == "300000" and r["enviados"] == 1

    # ─── El 422 de /analizar ──────────────────────────────────────────────
    @staticmethod
    def _analizar_con(
        tmp_path,
        status: int,
        detalle: str,
        luego: str = "",
        modo: str = "null",
        objetado_previo: int = 804000,
    ):
        antes = (
            _PAGINA
            + _MAS
            + _async("analizar")
            + _funcion("mostrarErrorAnalisis")
            + _funcion("_motivoDelError")
            + "var _fds = [];"
            + "async function _enviarAnalisis(fd){ _fds.push(fd); return _contesta(202, {trace_id: 't'}); }"
            + "async function esperarResultadoAnalisis(){ return _contesta("
            + str(status)
            + ", {detail: "
            + json.dumps(detalle)
            + "}); }"
            + "function hideLoading(){} function logout(){} function renderResult(){}"
            + "_campo('eps-sel', 'COOSALUD EPS');"
            + "_campo('f-glosa', "
            + json.dumps(TEXTO)
            + "); PA_OBJETADO = {texto: "
            + json.dumps(TEXTO if objetado_previo else "")
            + ", valor: "
            + str(objetado_previo)
            + "};"
            # PN-51 (19-11-2026): sin la fecha de recepción, «Analizar» no lanza.
            + "_el2('btn-analizar'); _campo('etapa-v', 'INICIAL'); _campo('f-rad', ''); _campo('f-rec', '2026-11-03');"
            + "_campo('f-valacp', '900000'); _campo('f-factura', 'HUS1'); _campo('f-radicado', '');"
            + "_campo('tono-v', 'conciliador'); _el2('f-pdf', {files: []}); _el2('result-area');"
            + "_el2('pa-guia', {hidden: true}); _el2('pa-guia-hilo'); _el2('pa-guia-paso');"
            + "var _pintadas = []; paGuiaRender = function(){ _pintadas.push(PA_GUIA.paso); };"
            + "var _enviados = 0; paEnviar = function(){ _enviados++; };"
            + "window._glosa_id_actual = null; window._conceptoEnCurso = null;"
            + "window._concepto_modo_actual = "
            + modo
            + "; window._concepto_valor_parcial = 0;"
        )
        cuerpo = (
            "await analizar();"
            "var tarjeta = _el['result-area'].innerHTML;"
            'var b = /data-pa-accion="([^"]+)"[^>]*>(↻ Volver a intentar[^<]*)</.exec(tarjeta);'
            "var clic = b ? b[1] : ''; var boton = b ? b[2] : '';"
            "if(clic === 'reintentar-analizar') await analizar();"
            "if(clic === 'error-otro-valor') paPedirOtroValor();"
            + luego
            + "return {clic: clic, boton: boton, tarjeta: tarjeta,"
            " envios: _fds.length, guia: PA_GUIA, oculta: _el['pa-guia'].hidden, pintadas: _pintadas,"
            " avisos: _avisos, aviso_guia: _el['pa-guia-paso'].insertados.join(''),"
            " valor: _el['f-valacp'].value, enviados: _enviados};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    def test_volver_a_intentar_no_repite_lo_mismo(self, tmp_path):
        r = self._analizar_con(tmp_path, 422, NIEGA)
        assert r["envios"] == 1, "«Volver a intentar» volvió a mandar $900.000 (y a pagar la IA)"
        assert r["clic"] != "reintentar-analizar"

    def test_volver_a_intentar_abre_la_pregunta_del_valor(self, tmp_path):
        r = self._analizar_con(tmp_path, 422, NIEGA)
        assert r["guia"]["modo"] == "faltan" and r["guia"]["paso"] == "valor"
        assert r["oculta"] is False and r["pintadas"] == ["valor"]
        assert "pasa lo objetado de esta glosa ($ 804.000)" in r["aviso_guia"]
        assert "con otro valor" in r["boton"]
        assert "No se guardó nada" in r["tarjeta"]

    def test_contestado_el_valor_sigue_con_el_analisis(self, tmp_path):
        r = self._analizar_con(tmp_path, 422, NIEGA, luego="paGuiaResponder('300.000');")
        assert r["valor"] == "300000" and r["enviados"] == 1

    def test_sin_la_vista_previa_aprende_lo_objetado_del_servidor(self, tmp_path):
        """La vista previa no había leído lo objetado (o no alcanzó a llegar): el
        «no» del servidor lo nombra ($804.000), y la guía ya no deja pasar otra
        cifra que también lo pase (sería otro 422 pagado)."""
        r = self._analizar_con(tmp_path, 422, NIEGA, objetado_previo=0)
        assert "pasa lo objetado de esta glosa ($ 804.000)" in r["aviso_guia"]
        r2 = self._analizar_con(
            tmp_path,
            422,
            NIEGA,
            luego="paGuiaResponder('850.000'); var _v1 = _el['f-valacp'].value, _e1 = _enviados;"
            "paGuiaResponder('300.000');"
            "_avisos.push(JSON.stringify([_v1, _e1]));",
            objetado_previo=0,
        )
        assert '["900000",0]' in r2["avisos"], "850.000 también pasa lo objetado y se mandaba"
        assert r2["valor"] == "300000" and r2["enviados"] == 1

    def test_sin_cifra_en_el_no_no_se_inventa_el_tope(self, tmp_path):
        r = self._analizar_con(
            tmp_path,
            422,
            "Lo aceptado pasa lo objetado. Revise el valor aceptado.",
            luego="paGuiaResponder('850.000');",
            objetado_previo=0,
        )
        assert "pasa lo objetado de esta glosa:" in r["aviso_guia"]
        assert r["valor"] == "850000" and r["enviados"] == 1

    def test_con_aceptar_parcial_lleva_a_su_cajita(self, tmp_path):
        """Con «Aceptar parcial» lo que pasa lo objetado es la cifra de la
        cajita: preguntar «Valor aceptado» no arreglaría nada (ese no viaja)."""
        r = self._analizar_con(
            tmp_path, 422, NIEGA.replace("$900.000", "$950.000"), modo="'aceptar_parcial'"
        )
        assert r["pintadas"] == [] and r["oculta"] is True
        assert "Revise la cifra de «Aceptar parcial»" in r["avisos"]

    def test_los_demas_errores_siguen_reintentando(self, tmp_path):
        r = self._analizar_con(tmp_path, 500, "La IA no contestó.")
        assert r["clic"] == "reintentar-analizar" and r["envios"] == 2


class TestReanalizarSaleBienConElGestorEnOtraCosa:
    """Hallazgo 4. Glosa #1 abierta con su tarjeta «📜 Dictamen ya generado»;
    mientras se rehace, el gestor pega un concepto o escoge una fila
    (_glosa_id_actual queda en null y la tarjeta se queda). Al salir bien, la
    tarjeta seguía con el dictamen viejo y «Copiar texto» copiaba ese."""

    @staticmethod
    def _rehacer(tmp_path, mientras: str, otra_tarjeta: bool = False):
        antes = (
            _PAGINA
            + _MAS
            + _async("reanalizarConIA")
            + _si_hay("paDictamenRehechoFuera")
            + "_campo('tono-v', 'conciliador'); _el2('btn-analizar', {disabled: false});"
            + "_el2('f-pdf'); _campo('f-valacp', '300000'); _campo('f-glosa', '');"
            + "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;"
            + "window._concepto_modo_actual = null; window._concepto_valor_parcial = 0; PA_SALTADOS = {};"
            # La tarjeta que pintó responderGlosa(1), con su cuerpo y su papel viejo.
            + "var _cuerpo = {id: 'dictamen-previo-body', innerHTML: 'DICTAMEN VIEJO', innerText: 'DICTAMEN VIEJO'};"
            + "var _puesta = null;"
            + "var _tarjeta = {glosa: "
            + ("'2'" if otra_tarjeta else "'1'")
            + ", parentNode: {replaceChild: function(n, v){ _puesta = n; _tarjeta.quitada = true; },"
            + " removeChild: function(){ _tarjeta.quitada = true; }},"
            + " querySelector: function(s){ return s === '#dictamen-previo-body' ? _cuerpo : null; }};"
            + "document.querySelector = function(sel){"
            + " if(_tarjeta.quitada) return null;"
            + " if(sel === '#result-area .dictamen-previo-card[data-glosa=\"' + _tarjeta.glosa + '\"]') return _tarjeta;"
            + " return null; };"
            + "document.getElementById = function(id){"
            + " if(id === 'dictamen-previo-body') return _tarjeta.quitada ? null : _cuerpo;"
            + " return _el[id] || null; };"
            + "document.createElement = function(t){ var a = {};"
            + " return {tag: t, innerHTML: '', className: '', setAttribute: function(k, v){ a[k] = v; }, attrs: a}; };"
            + "var _f0 = fetch; fetch = async function(u, op){ "
            + mientras
            + " return _f0(u, op); };"
            + "_respuestas.push(_contesta(200, {dictamen: '<div>DICTAMEN NUEVO</div>', valor_aceptado: 300000}));"
        )
        cuerpo = (
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});"
            "await new Promise(function(ok){ setTimeout(ok, 500); });"
            "var b = document.getElementById('dictamen-previo-body');"
            "return {abiertas: _abiertas, copia: b ? b.innerText : null, quitada: !!_tarjeta.quitada,"
            " puesta: _puesta ? _puesta.innerHTML : null, avisos: _avisos};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    def test_pegar_un_concepto_no_deja_el_dictamen_viejo(self, tmp_path):
        r = self._rehacer(tmp_path, "window._glosa_id_actual = null;")
        assert r["copia"] != "DICTAMEN VIEJO", "«Copiar texto» copiaría el dictamen viejo"
        assert r["abiertas"] == [], "no se le quita al gestor el concepto que pegó"

    def test_dice_cual_se_rehizo_y_como_verla(self, tmp_path):
        r = self._rehacer(tmp_path, "window._glosa_id_actual = null;")
        assert r["quitada"] is True
        assert "El dictamen de la glosa #1 se regeneró y quedó guardado" in r["puesta"]
        assert 'data-pa-accion="responder-glosa" data-pa-dato="1"' in r["puesta"]

    def test_la_tarjeta_de_otra_glosa_no_se_toca(self, tmp_path):
        """Abrir otra glosa ya cambia la tarjeta (responderGlosa la reemplaza)."""
        r = self._rehacer(tmp_path, "window._glosa_id_actual = 2;", otra_tarjeta=True)
        assert r["quitada"] is False and r["abiertas"] == []

    def test_con_la_glosa_todavia_abierta_la_reabre(self, tmp_path):
        r = self._rehacer(tmp_path, "")
        assert r["abiertas"] == [1] and r["quitada"] is False

    def test_responder_glosa_marca_de_que_glosa_es_la_tarjeta(self, tmp_path):
        r = _abrir_la_glosa(tmp_path, {"valor_aceptado": 300000})
        assert 'class="card-premium dictamen-previo-card" data-glosa="1"' in r["area"]


# responderGlosa(1) de verdad, con un GET /glosas/1 armado.
_GLOSA = {
    "id": 1,
    "eps": "COOSALUD EPS",
    "factura": "HUS0000541440",
    "numero_radicado": "R-1",
    "valor_objetado": 804000,
    "estado": "PARCIALMENTE_ACEPTADA",
    "etapa": "RESPUESTA",
    "codigo_glosa": "TA0201",
    "dictamen": "<div>" + "DICTAMEN ANTERIOR DE LA GLOSA, CON SU ARGUMENTACION. " * 4 + "</div>",
    "creado_en": "2026-10-02T10:00:00",
}


def _abrir_la_glosa(tmp_path: Path, cambios: dict, luego: str = ""):
    glosa = dict(_GLOSA, **cambios)
    antes = (
        _PAGINA
        + _MAS
        # 17-11-2026 (P-221): responderGlosa pregunta si la glosa se rehace
        # como ratificación con esta función de la página.
        + _si_hay("paEsRatificacion")
        # 18-11-2026 (MC-24): y qué fecha va al campo que cuenta el plazo.
        + _si_hay("paRadicacionParaElPlazo")
        # 23-11-2026: y escoge la entidad con la regla de la caja de conceptos.
        + _si_hay("seleccionarEntidadEnDesplegable")
        # 04-12-2026: y si la tarjeta ofrece «Marcar factura como RESPONDIDA».
        + _si_hay("_avisoEnVezDeMarcarRespondida")
        + _async("responderGlosa")
        + _async("reanalizarConIA")
        + "function _mostrarBannerAutopilot(){} function _cargarNotaPrivada(){}"
        + "function _trackRecentGlosa(){} function alert(m){ _avisos.push('ALERTA ' + m); }"
        + "window.scrollTo = function(){}; paOlvidarLaGlosaAnterior = function(){};"
        + "paPintarPastillas = function(){};"
        + "_campo('eps-sel', '', ['OTRA / SIN DEFINIR', 'COOSALUD EPS']); _campo('etapa-v', '');"
        + "_campo('f-rad', ''); _campo('f-rec', ''); _campo('f-factura', ''); _campo('f-radicado', '');"
        + "_campo('f-glosa', ''); _campo('f-valacp', '0'); _campo('tono-v', 'conciliador');"
        + "_el2('btn-analizar', {disabled: false}); _el2('f-pdf'); _el2('result-area');"
        + "_el['result-area'].querySelectorAll = function(){ return []; };"
        + "_respuestas.push(_contesta(200, "
        + json.dumps(glosa)
        + "));"
    )
    cuerpo = (
        "await responderGlosa(1); var tras = {campo: _el['f-valacp'].value,"
        " leido: paValorAceptadoDelCampo(), area: _el['result-area'].innerHTML};"
        + luego
        + "return Object.assign(tras, {pedidos: _pedidos, avisos: _avisos});"
    )
    return _esperar(cuerpo, tmp_path, antes)


class TestLaPaginaEscribeLoQueSuLectorLee:
    """Hallazgo 6. Menos de $1.000 con centavos, como vienen de la base: la
    página escribía «512.4» y paLeerPesos no lo lee (con menos de cuatro cifras
    delante, el punto podría ser de miles). paLeerPesos no se toca: «450.000»
    sigue siendo cuatrocientos cincuenta mil."""

    def test_lo_que_escribe_se_lee_igual(self, tmp_path):
        cifras = [0, 300000, 804000, 500.5, 512.4, 999.99, 0.5, 1234.5, 85000.5, 1200000]
        r = _json(
            "[" + ",".join("paLeerPesos(paPesosParaElCampo(" + str(n) + "))" for n in cifras) + "]",
            tmp_path,
        )
        assert r == cifras

    def test_el_lector_no_cambia(self, tmp_path):
        r = _json("[paLeerPesos('450.000'), paLeerPesos('500.5'), paLeerPesos('1234.5')]", tmp_path)
        assert r == [450000, None, 1234.5]

    def test_la_guia_con_centavos(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '0'); _el2('pa-guia-paso'); function paEnviar(){}"
            + "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + "window._glosa_id_actual = null; paGuiaResponder('500,50');"
        )
        r = _json(
            "{campo: _el['f-valacp'].value, leido: paValorAceptadoDelCampo()}", tmp_path, antes
        )
        assert r == {"campo": "500,50", "leido": 500.5}

    def test_la_glosa_guardada_con_centavos_abre_y_se_re_analiza(self, tmp_path):
        r = _abrir_la_glosa(
            tmp_path,
            {"valor_aceptado": 512.4},
            luego="await reanalizarConIA(1);",
        )
        assert r["campo"] == "512,40" and r["leido"] == 512.4
        rehecho = [p for p in r["pedidos"] if p["url"] == "/glosas/1/reanalizar"]
        assert rehecho, "«No pude leer «512.4» como pesos»: la página culpó al gestor"
        assert rehecho[0]["cuerpo"]["valor_aceptado"] == "512.4"

    def test_la_glosa_guardada_sin_centavos_queda_como_antes(self, tmp_path):
        assert _abrir_la_glosa(tmp_path, {"valor_aceptado": 300000})["campo"] == "300000"

    def test_cargar_la_fila_de_una_glosa_guardada(self, tmp_path):
        fila = {
            "id": 1,
            "concepto_id": None,
            "codigo_glosa": "TA0201",
            "servicio": "CONSULTA",
            "eps": "COOSALUD",
            "valor_aceptado": 512.4,
            "valor_objetado": 804000,
        }
        antes = (
            _PAGINA
            + _MAS
            + _funcion("paModoDeLaFila")
            + _funcion("cargarConceptoDeFactura")
            + "function seleccionarEntidadEnDesplegable(){}"
            + "_campo('f-valacp', '0'); _campo('f-glosa', '');"
            + "window._factura_conceptos = ["
            + json.dumps(fila)
            + "]; window._concepto_modos = {}; window._concepto_parciales = {};"
            + "cargarConceptoDeFactura('g1');"
        )
        r = _json(
            "{campo: _el['f-valacp'].value, leido: paValorAceptadoDelCampo()}", tmp_path, antes
        )
        assert r == {"campo": "512,40", "leido": 512.4}

    def test_aplicar_la_recomendacion_de_la_ia(self, tmp_path):
        antes = (
            _PAGINA
            + _MAS
            + _funcion("aplicarRecomendacionIA")
            + "_campo('f-valacp', '0');"
            + "_el['f-valacp'].dispatchEvent = function(){}; _el['f-valacp'].scrollIntoView = function(){};"
            + "aplicarRecomendacionIA(512.4, 'ACEPTAR_PARCIAL');"
        )
        r = _json(
            "{campo: _el['f-valacp'].value, leido: paValorAceptadoDelCampo()}", tmp_path, antes
        )
        assert r == {"campo": "512,40", "leido": 512.4}
