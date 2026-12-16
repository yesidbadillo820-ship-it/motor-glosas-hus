"""La segunda revisión en contra de «Analizar glosa» (static/index.html), 19-10-2026.

Confirmó nueve defectos de la pantalla (los números 9 a 17 de la revisión b).
Los más serios eran de plata:

- si re-analizar fallaba mientras el gestor ya estaba en otra glosa, la página
  volvía a abrir la vieja y la flecha le mandaba la plata de la que se veía;
- «450.000» escrito en «Valor aceptado» viajaba como $450 en los botones del
  dictamen, y «80.000» en la cajita de «Aceptar parcial» llegaba como $80;
- «Volver a intentar» mandaba la plata del intento fallido aunque el gestor ya
  la hubiera corregido en la pastilla.

Estas pruebas EJECUTAN con Node las funciones de la página contra datos armados
(los arneses de test_analizar_como_claude.py y test_revision_pantalla_1910.py)
y fallan con el código de antes. Lo mismo se comprobó en Chromium con el
servidor simulado.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_analizar_como_claude import HTML, _PAGINA, _funcion, _json
from test_revision_pantalla_1910 import _MAS, _async, _esperar

# La glosa #1 abierta, como la deja responderGlosa: con la página de mentira
# lista para reanalizarConIA, la tarjeta del aviso del PDF y la de errores.
_ABIERTA = (
    _PAGINA
    + _MAS
    + _async("reanalizarConIA")
    + _funcion("paReintentarReanalisis")
    + _funcion("paDictamenRehechoFuera")
    + "_campo('tono-v', 'conciliador'); _el2('btn-analizar', {disabled: false});"
    + "_el2('f-pdf'); _campo('f-valacp', '0'); _campo('f-glosa', '');"
    + "_el2('pa-guia', {hidden: true}); _el2('pa-guia-hilo'); _el2('pa-guia-paso');"
    + "var _editado = []; paEditar = function(id){ _editado.push(id); };"
    + "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;"
    + "window._concepto_modo_actual = null; window._concepto_valor_parcial = 0;"
    + "PA_SALTADOS = {};"
)

_SALIDA = (
    "return {pedidos: _pedidos.map(function(p){ return {url: p.url, cuerpo: p.cuerpo}; }),"
    " errores: _errores, abierta: window._glosa_id_actual, abiertas: _abiertas,"
    " avisos: _avisos, editado: _editado, saltados: PA_SALTADOS, modo_ia: PA_IA.modo};"
)


def _abierta(tmp_path: Path, preparar: str, cuerpo: str):
    """Corre `cuerpo` (async) con la glosa #1 abierta y devuelve lo que pasó."""
    return _esperar(cuerpo + _SALIDA, tmp_path, _ABIERTA + preparar)


def _reanalisis(r: dict) -> list:
    return [p for p in r["pedidos"] if p["url"] == "/glosas/1/reanalizar"]


class TestElReanalisisQueFallaNoReabreLaGlosa:
    """Hallazgo 9 (alta). El re-análisis tarda (el túnel lo corta a los 100 s);
    mientras tanto el gestor abre otra glosa, toca «Nueva glosa» o pega un
    concepto. Llegaba el error y la página volvía a abrir la #1: la flecha le
    mandaba a la #1 la plata de lo que se veía ($0 o los $50.000 de la #2)."""

    # fetch de mentira: mientras «espera» al servidor, el gestor hace otra cosa.
    @staticmethod
    def _mientras(js: str) -> str:
        return "var _f0 = fetch; fetch = async function(u, op){ " + js + " return _f0(u, op); };"

    def test_el_error_no_reabre_la_glosa_si_el_gestor_abrio_otra(self, tmp_path):
        r = _abierta(
            tmp_path,
            self._mientras("window._glosa_id_actual = 2;")
            + "_respuestas.push(_contesta(500, {detail: 'La IA no contestó.'}));",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});",
        )
        assert r["abierta"] == 2, "la página volvió a abrir la glosa #1"
        err = r["errores"][0]
        assert "#1" in err["titulo"]
        assert err["reintento"] == "", "no se ofrece rehacer una glosa que ya no está en pantalla"
        assert "La glosa #1 ya no está abierta" in err["motivo"]

    def test_el_error_no_reabre_la_glosa_si_se_pego_un_concepto(self, tmp_path):
        r = _abierta(
            tmp_path,
            self._mientras("window._glosa_id_actual = null; _el['f-valacp'].value = '0';")
            + "_respuestas.push(_contesta(502, {}));",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});",
        )
        assert r["abierta"] is None

    def test_con_la_glosa_todavia_abierta_ofrece_volver_a_intentar(self, tmp_path):
        """Con un error que contestó el propio motor: el escrito anterior sigue."""
        r = _abierta(
            tmp_path,
            "_respuestas.push(_contesta(500, {detail: 'El motor tuvo un error interno'}));",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});",
        )
        assert r["abierta"] == 1
        err = r["errores"][0]
        assert err["titulo"] == "No se pudo regenerar el dictamen de la glosa #1"
        assert "El dictamen anterior sigue vigente" in err["motivo"]
        assert err["reintento"] == "reintentar-reanalisis"

    @pytest.mark.parametrize("estado", [504, 524])
    def test_si_la_corto_el_tunel_no_dice_que_el_escrito_sigue(self, tmp_path, estado):
        """18-11-2026 (glosa #9444). Un 504 o un 524 es el túnel cortando una
        petición que el motor pudo seguir atendiendo: antes la pantalla decía
        «el dictamen anterior sigue vigente» y ofrecía repetir, y el motor
        mientras tanto lo cambiaba (y la IA de pago se cobraba)."""
        r = _abierta(
            tmp_path,
            f"_respuestas.push(_contesta({estado}, {{}}));",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});",
        )
        assert len(r["pedidos"]) == 1, "un pedido que la cortó el túnel no se repite solo"
        err = r["errores"][0]
        assert err["titulo"] == "No llegó el resultado del re-análisis de la glosa #1"
        assert "El dictamen anterior sigue vigente" not in err["motivo"]
        assert "No se sabe si el motor alcanzó a cambiar el escrito" in err["motivo"]
        assert "abra la glosa #1 desde «Mis glosas» y mire la fecha del escrito" in err["motivo"]
        assert not err["reintento"], "no se ofrece repetir lo que pudo haber terminado"

    def test_el_exito_no_reabre_si_el_gestor_ya_esta_en_otra(self, tmp_path):
        r = _abierta(
            tmp_path,
            self._mientras("window._glosa_id_actual = 2;"),
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0});"
            "await new Promise(function(ok){ setTimeout(ok, 500); });",
        )
        assert r["abiertas"] == [], "responderGlosa(1) le quitó al gestor la glosa #2"

    def test_el_exito_si_la_reabre_si_nada_cambio(self, tmp_path):
        r = _abierta(
            tmp_path,
            "",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0});"
            "await new Promise(function(ok){ setTimeout(ok, 500); });",
        )
        assert r["abiertas"] == [1]

    def test_la_tarjeta_lleva_el_numero_y_se_va_con_la_glosa(self, tmp_path):
        antes = (
            _PAGINA
            + _funcion("_errorEnResultado")
            + "var _attrs = {}, _quitada = 0;"
            + "var _tarjeta = {setAttribute: function(k, v){ _attrs[k] = v; }, innerHTML: '',"
            + " parentNode: {removeChild: function(){ _quitada++; }}};"
            + "_campo('result-area').querySelector = function(){ return null; };"
            + "_el['result-area'].insertBefore = function(){};"
            + "document.createElement = function(){ return _tarjeta; };"
            + "_errorEnResultado('No se pudo regenerar el dictamen de la glosa #1', 'x', '', 1);"
            + "document.querySelector = function(sel){"
            + " return sel === '#result-area .res-error[data-glosa]' ? _tarjeta : null; };"
            + "_campo('eps-sel', ''); paOlvidarLaGlosaAnterior();"
        )
        r = _json("{glosa: _attrs['data-glosa'], quitada: _quitada}", tmp_path, antes)
        assert r == {"glosa": "1", "quitada": 1}


class TestUnSoloLectorDePesos:
    """Hallazgos 10 y 12 (media). «Valor aceptado» era un campo numérico: con
    «450.000» la pastilla decía «$ 450» y los botones del dictamen mandaban
    «450»; un análisis nuevo mandaba el texto tal cual. «80.000» en la cajita de
    «Aceptar parcial» viajaba como $80 si el concepto se cargaba después."""

    @staticmethod
    def _analizar(tmp_path, valor="0", modo=None, parcial="0", lote=False, ia=""):
        antes = (
            _PAGINA
            + _MAS
            + _async("analizar")
            + "var _fds = [], _r0 = _contesta(503, {detail: 'caído'});"
            + "async function _enviarAnalisis(fd){ _fds.push(fd); return _r0; }"
            + "async function esperarResultadoAnalisis(){ return _contesta(500, {detail: 'no'}); }"
            + "function mostrarErrorAnalisis(){} function hideLoading(){} function logout(){}"
            + "function _motivoDelError(d){ return String(d); } function renderResult(){}"
            + "_campo('eps-sel', 'COOSALUD EPS');"
            + "_campo('f-glosa', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 850.000');"
            # PN-51 (19-11-2026): sin la fecha de recepción, «Analizar» no lanza.
            + "_el2('btn-analizar'); _campo('etapa-v', 'INICIAL'); _campo('f-rad', ''); _campo('f-rec', '2026-11-03');"
            + "_campo('f-valacp', "
            + json.dumps(valor)
            + "); _campo('f-factura', 'HUS1'); _campo('f-radicado', ''); _campo('tono-v', 'conciliador');"
            + "_el2('f-pdf', {files: []}); _el2('pa-guia-paso');"
            + "var _editado = []; paEditar = function(id){ _editado.push(id); };"
            + "window._glosa_id_actual = null; window._conceptoEnCurso = null;"
            + "window._concepto_modo_actual = "
            + json.dumps(modo)
            + "; window._concepto_valor_parcial = "
            + parcial
            + ";"
            + ("window._lote = {activo: true};" if lote else "")
            + ia
        )
        cuerpo = (
            "await analizar(); var fd = _fds[0] || null;"
            "return {enviado: !!fd, valor: fd && fd.get('valor_aceptado'),"
            " parcial: fd && fd.get('valor_aceptado_parcial'), modelo: fd && fd.get('modelo_groq'),"
            " modo_ia: fd && fd.get('modo_ia'), editado: _editado, avisos: _avisos,"
            " error: window._ultimoErrorAnalisis,"
            " pregunta: _el['pa-guia-paso'].insertados.join('')};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    def test_un_analisis_nuevo_manda_los_pesos(self, tmp_path):
        for escrito, viaja in (("300.000", "300000"), ("1.200.000", "1200000"), ("85000", "85000")):
            r = self._analizar(tmp_path, valor=escrito)
            assert r["valor"] == viaja, escrito

    def test_la_cifra_que_no_se_deja_leer_no_viaja_y_se_pregunta(self, tmp_path):
        """«1.200000» es lo que dejaba el campo numérico de Chromium con
        «1.200.000». La pastilla decía «$ 1,20» y viajaba «1.200000»."""
        r = self._analizar(tmp_path, valor="1.200000")
        assert r["enviado"] is False
        assert r["editado"] == ["valor"], "no se abrió la pregunta del valor"
        assert "No pude leer «1.200000» como pesos" in r["pregunta"]
        assert "no se deja leer" in r["error"]

    def test_la_parcial_que_no_se_deja_leer_no_viaja(self, tmp_path):
        r = self._analizar(tmp_path, modo="aceptar_parcial", parcial="null")
        assert r["enviado"] is False
        assert "Revise la cifra de «Aceptar parcial»" in r["avisos"]

    def test_la_parcial_viaja_en_pesos(self, tmp_path):
        r = self._analizar(tmp_path, modo="aceptar_parcial", parcial="80000")
        assert r["parcial"] == "80000" and r["valor"] == "0"

    def test_los_botones_del_dictamen_mandan_los_pesos(self, tmp_path):
        r = _abierta(tmp_path, "_el['f-valacp'].value = '450.000';", "await reanalizarConIA(1);")
        assert _reanalisis(r)[0]["cuerpo"]["valor_aceptado"] == "450000"

    def test_desde_el_dictamen_la_cifra_ilegible_se_pregunta(self, tmp_path):
        r = _abierta(tmp_path, "_el['f-valacp'].value = '1.200000';", "await reanalizarConIA(1);")
        assert _reanalisis(r) == [], "re-analizó con una cifra que no se deja leer"
        assert r["editado"] == ["valor"]

    def test_la_pastilla_dice_lo_que_viaja(self, tmp_path):
        def pintar(valor: str, extra: str = "") -> str:
            antes = (
                _PAGINA
                + _MAS
                + "_el2('pa-pastillas'); _campo('eps-sel', 'COOSALUD', ['OTRA / SIN DEFINIR', 'COOSALUD']);"
                + "_campo('f-glosa', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 850.000');"
                + "_campo('f-factura', ''); _campo('f-valacp', "
                + json.dumps(valor)
                + "); _el2('f-pdf'); window._glosa_id_actual = null;"
                + extra
                + "paPintarPastillas();"
            )
            return _json("_el['pa-pastillas'].innerHTML", tmp_path, antes)

        assert "Acepta: <b>$ 450.000</b>" in pintar("450.000")
        assert "no se deja leer «1.200000»" in pintar("1.200000")
        parcial = pintar(
            "0",
            "window._concepto_modo_actual = 'aceptar_parcial'; window._concepto_valor_parcial = null;",
        )
        assert "la cifra no se deja leer" in parcial and "$ 0" not in parcial

    def test_la_guia_trae_la_cifra_como_se_lee(self, tmp_path):
        def control(valor: str) -> str:
            antes = _PAGINA + _MAS + "_campo('f-valacp', " + json.dumps(valor) + ");"
            return _json("paGuiaControl(paGuiaPaso('valor'))", tmp_path, antes)

        assert 'value="450.000"' in control("450.000"), "la guía traía «450»"
        assert 'value="1.200000"' in control("1.200000"), "lo ilegible se trae tal cual"

    def test_cargar_el_concepto_lee_la_parcial_en_pesos(self, tmp_path):
        """El camino de «Analizar todos»: marcar «Aceptar parcial», escribir
        80.000 y cargar el concepto después."""
        fila = {"id": 1, "concepto_id": 11, "codigo_glosa": "TA0201", "servicio": "CONSULTA"}

        def cargar(escrito: str):
            antes = (
                _PAGINA
                + _MAS
                + _funcion("paModoDeLaFila")
                + _funcion("cargarConceptoDeFactura")
                + "function seleccionarEntidadEnDesplegable(){}"
                + "_campo('f-valacp', '0'); _campo('f-glosa', '');"
                + "window._factura_conceptos = ["
                + json.dumps(fila)
                + "]; window._concepto_modos = {c11: 'aceptar_parcial'};"
                + "window._concepto_parciales = {c11: "
                + json.dumps(escrito)
                + "}; cargarConceptoDeFactura('c11');"
            )
            return _json("window._concepto_valor_parcial", tmp_path, antes)

        assert cargar("80.000") == 80000
        assert cargar("80.0") is None, "lo que no se deja leer queda marcado, no en $0"
        assert cargar("") == 0

    def test_los_campos_son_de_texto(self):
        """El navegador ya no se come los puntos de miles."""
        assert '<input type="text" inputmode="decimal" id="f-valacp"' in HTML
        assert '<input type="text" inputmode="decimal" class="parcial-input"' in HTML
        assert "value=\"'+escHtml(valorParcial)+'\"" in HTML

    def test_el_lote_manda_el_modelo_del_administrador(self, tmp_path):
        """Hallazgo 16. El botón decía «Automático · GPT-OSS 20B» y «Analizar
        todos» corría con la cadena. MP-06: el modelo «vale hasta que lo cambie,
        y el botón lo dice»; lo que el lote no usa es «Pensar a fondo»."""
        r = self._analizar(
            tmp_path,
            valor="0",
            lote=True,
            ia="PA_IA.modelo = 'openai/gpt-oss-20b'; PA_IA.modo = 'profundo';",
        )
        assert r["modelo"] == "openai/gpt-oss-20b"
        assert r["modo_ia"] is None, "«Pensar a fondo» sigue fuera del lote"


class TestVolverAIntentarMandaLoQueSeVe:
    """Hallazgo 11 (media). Tras un 500, el gestor corrigió la pastilla a $0
    («se defiende todo») y «Volver a intentar» mandó otra vez $300.000."""

    PRIMERO = (
        "_respuestas.push(_contesta(500, {detail: 'La IA no contestó.'}));"
        "await reanalizarConIA(1, true, {modo: 'defender', valor: 300000, parcial: 0});"
    )

    def test_con_la_glosa_abierta_manda_lo_corregido(self, tmp_path):
        r = _abierta(
            tmp_path,
            "",
            self.PRIMERO + "_el['f-valacp'].value = '0'; await paReintentarReanalisis(1);",
        )
        cuerpos = [p["cuerpo"] for p in _reanalisis(r)]
        assert [c["valor_aceptado"] for c in cuerpos] == ["300000", "0"]

    def test_si_ya_no_esta_abierta_no_rehace_nada(self, tmp_path):
        r = _abierta(
            tmp_path,
            "",
            self.PRIMERO + "window._glosa_id_actual = 2; await paReintentarReanalisis(1);",
        )
        assert len(_reanalisis(r)) == 1, "rehízo la #1 con lo que había en pantalla"
        assert "La glosa #1 ya no está abierta" in r["avisos"]


class TestElAvisoDelPdfConLaGlosaAbierta:
    """Hallazgos 13 y 14 (baja). Glosa abierta, un PDF subido con «+» y el botón
    «🧠 Re-analizar con IA» del dictamen. «Re-analizar sin leer el PDF» llamaba
    a la flecha: con una pregunta en la caja se la mandaba a los PDF (con el
    PDF), y sin pregunta el mismo aviso salía otra vez."""

    PREPARAR = (
        "_el['f-pdf'].files = [{name: 'historia_clinica.pdf'}];"
        "var _preguntas = 0; paPreguntarALosSoportes = function(){ _preguntas++; };"
        "var _nAvisos = 0, _avisoReal = paAvisarPdfDeLaAbierta;"
        "paAvisarPdfDeLaAbierta = function(){ _nAvisos++; return _avisoReal.apply(this, arguments); };"
    )

    def _clic(self, tmp_path, caja: str):
        cuerpo = (
            "await reanalizarConIA(1);"
            'var b = /data-pa-accion="([^"]+)" data-pa-dato="([^"]*)" data-pa-dato2="([^"]*)">Re-analizar sin leer el PDF/.exec(_el[\'pa-guia-paso\'].innerHTML);'
            "var clic = b ? b[1] + ':' + b[2] + ':' + b[3] : '';"
            "if(b){ PA_SALTADOS._pdfNoSeLee = true; paGuiaCerrar(); reanalizarConIA(parseInt(b[2],10), b[3] === '1'); }"
            "_avisos.push('AVISOS=' + _nAvisos, 'PREGUNTAS=' + _preguntas, 'CLIC=' + clic);"
        )
        return _abierta(
            tmp_path, self.PREPARAR + "_el['f-glosa'].value = " + json.dumps(caja) + ";", cuerpo
        )

    def test_con_una_pregunta_en_la_caja_re_analiza(self, tmp_path):
        r = self._clic(tmp_path, "¿En qué folio está la orden médica?")
        assert "PREGUNTAS=0" in r["avisos"], "le mandó la pregunta a los PDF"
        assert len(_reanalisis(r)) == 1
        assert [p for p in r["pedidos"] if "soportes" in p["url"]] == []

    def test_desde_el_dictamen_el_aviso_sale_una_sola_vez(self, tmp_path):
        r = self._clic(tmp_path, "")
        assert "AVISOS=1" in r["avisos"], "el aviso salió dos veces"
        assert len(_reanalisis(r)) == 1

    def test_desde_la_flecha_sigue_con_la_flecha(self, tmp_path):
        antes = _PAGINA + _MAS + "_el2('pa-guia'); _el2('pa-guia-hilo'); _el2('pa-guia-paso');"
        html = _json("(paAvisarPdfDeLaAbierta(), _el['pa-guia-paso'].innerHTML)", tmp_path, antes)
        assert 'data-pa-accion="avisar-pdf-reanalizar" data-pa-dato="0" data-pa-dato2="0"' in html


class TestPensarAFondoHastaQueSalga:
    """Hallazgo 15 (baja). «Pensar a fondo» volvía a «Automático» con el 202 de
    /analizar/async; si la IA fallaba al recoger el resultado, el reintento de
    la tarjeta salía sin él. MP-06: vuelve «cuando el análisis salió»."""

    @staticmethod
    def _dos_veces(tmp_path, resultado: str):
        antes = (
            _PAGINA
            + _MAS
            + _async("analizar")
            + "var _fds = [];"
            + "async function _enviarAnalisis(fd){ _fds.push(fd); return _contesta(202, {trace_id: 't'}); }"
            + "async function esperarResultadoAnalisis(){ return "
            + resultado
            + "; }"
            + "function mostrarErrorAnalisis(){} function hideLoading(){} function logout(){}"
            + "function _motivoDelError(d){ return String(d); } function renderResult(){}"
            + "_campo('eps-sel', 'COOSALUD EPS');"
            + "_campo('f-glosa', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 85.000');"
            # PN-51 (19-11-2026): sin la fecha de recepción, «Analizar» no lanza.
            + "_el2('btn-analizar'); _campo('etapa-v', 'INICIAL'); _campo('f-rad', ''); _campo('f-rec', '2026-11-03');"
            + "_campo('f-valacp', '0'); _campo('f-factura', ''); _campo('f-radicado', '');"
            + "_campo('tono-v', 'conciliador'); _el2('f-pdf', {files: []});"
            + "_el2('pa-modelo-txt'); _el2('pa-modelo-corto'); _el2('pa-modelo');"
            + "window._glosa_id_actual = null; window._concepto_modo_actual = null;"
            + "window._concepto_valor_parcial = 0; PA_IA.modo = 'profundo';"
        )
        cuerpo = (
            "await analizar(); var tras = PA_IA.modo; await analizar();"
            "return {tras: tras, envios: _fds.map(function(f){ return f.get('modo_ia'); })};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    def test_si_la_ia_falla_se_queda_para_el_reintento(self, tmp_path):
        r = self._dos_veces(tmp_path, "_contesta(500, {detail: 'La IA no contestó'})")
        assert r["tras"] == "profundo"
        assert r["envios"] == ["profundo", "profundo"], "el reintento salió sin «Pensar a fondo»"

    def test_cuando_sale_vuelve_a_automatico(self, tmp_path):
        r = self._dos_veces(tmp_path, "_contesta(200, {dictamen: 'x'})")
        assert r["tras"] == "automatico"
        assert r["envios"] == ["profundo", None]


class TestLoQuePasaLoObjetadoConLaGlosaAbierta:
    """Hallazgo 17 (baja). Con la glosa abierta la guía decía «si de verdad es
    esa, toque «Continuar» otra vez», y /reanalizar la niega siempre con 422
    («Lo aceptado ($900.000) pasa lo objetado ($804.000)»). Después la flecha ya
    no preguntaba el valor y el gestor quedaba dando vueltas."""

    def _guia(self, tmp_path, preparar: str, cifras: list[str]):
        antes = (
            _PAGINA
            + _MAS
            + "_campo('f-valacp', '0'); _el2('pa-guia-paso'); function paEnviar(){}"
            + "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan', cola: ['valor'], paso: 'valor'};"
            + preparar
            + "".join("paGuiaResponder(" + json.dumps(c) + ");" for c in cifras)
        )
        return _json(
            "{valor: _el['f-valacp'].value, avisos: _el['pa-guia-paso'].insertados}",
            tmp_path,
            antes,
        )

    def test_con_la_glosa_abierta_no_lo_deja_pasar(self, tmp_path):
        r = self._guia(
            tmp_path,
            "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
            ["900.000", "900.000"],
        )
        assert r["valor"] == "0"
        assert "re-analizar no lo deja pasar" in r["avisos"][-1]
        assert "otra vez" not in r["avisos"][-1], "invitaba a confirmar lo que el servidor niega"

    def test_corregida_la_cifra_si_pasa(self, tmp_path):
        r = self._guia(
            tmp_path,
            "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
            ["900.000", "300.000"],
        )
        assert r["valor"] == "300000"

    def test_en_un_analisis_nuevo_tampoco_lo_deja_pasar(self, tmp_path):
        """Antes, sin glosa abierta, el segundo «Continuar» lo dejaba pasar. Desde
        que /analizar también lo niega (422, después de pagar la IA), la guía
        tampoco lo deja pasar en un análisis nuevo (revisión c del 19-10,
        hallazgos 3 y 5; test_revision_c_pantalla.py)."""
        texto = "SO3401 FALTA SOPORTE DE LA ORDEN MEDICA CUPS 903809 VALOR 4.500"
        r = self._guia(
            tmp_path,
            "window._glosa_id_actual = null; _campo('f-glosa', "
            + json.dumps(texto)
            + "); PA_OBJETADO = {texto: "
            + json.dumps(texto)
            + ", valor: 4500};",
            ["85.000", "85.000"],
        )
        assert r["valor"] == "0"
        assert "el análisis no lo deja pasar" in r["avisos"][-1]

    def test_tras_un_422_con_cifra_la_flecha_vuelve_a_preguntar(self, tmp_path):
        r = _abierta(
            tmp_path,
            "PA_SALTADOS = {_texto: '', valor: true};"
            "_respuestas.push(_contesta(422, {detail: 'Lo aceptado ($900.000) pasa lo objetado"
            " ($804.000). Revise el valor aceptado.'}));",
            "await reanalizarConIA(1, true, {modo: 'defender', valor: 900000, parcial: 0});",
        )
        assert not r["saltados"].get("valor"), "la flecha mandaría otra vez $900.000 sin preguntar"
        assert r["errores"][0]["reintento"] == ""

    def test_un_422_sin_cifra_no_toca_lo_contestado(self, tmp_path):
        r = _abierta(
            tmp_path,
            "PA_SALTADOS = {_texto: '', valor: true};"
            "_respuestas.push(_contesta(422, {detail: 'Ya hay nota crédito.'}));",
            "await reanalizarConIA(1, true, {modo: 'aceptar_total', valor: 0, parcial: 0});",
        )
        assert r["saltados"].get("valor") is True
