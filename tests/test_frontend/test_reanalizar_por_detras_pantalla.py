"""La pantalla de «Re-analizar» ya no depende de que la conexión aguante
(18-11-2026, glosa #9444).

Yesid abrió la glosa #9444, escogió «IA de pago» y oprimió la flecha. A los
100 s el túnel cortó la petición («error 524») y la pantalla dijo «No se pudo
regenerar el dictamen… El dictamen anterior sigue vigente». El motor siguió,
llamó a la IA y cambió el escrito: la pantalla afirmaba algo que no sabía.

Ahora la pantalla manda su número, el motor contesta «empecé» y el resultado se
recoge con consultas cortas, como en «Analizar». Y cuando no llega resultado,
solo dice que el escrito anterior sigue si de verdad se sabe. Lo del motor está
en `tests/test_api/test_reanalizar_por_detras.py`.

La página corre en node con un servidor de mentira; las esperas van cortas.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_analizar_como_claude import HTML, _PAGINA, _funcion, _json
from test_revision_pantalla_1910 import _MAS, _async, _esperar

RAIZ = Path(__file__).resolve().parents[2]
CSS = (RAIZ / "static" / "sinac-ds.css").read_text(encoding="utf-8")

# El reloj de la página, acelerado: las esperas de 2,5 s y de 400 ms duran 3 ms.
_RAPIDO = (
    "var _st0 = setTimeout; setTimeout = function(f, ms){ return _st0(f, Math.min(ms || 0, 3)); };"
)
_ACUSE = "_respuestas.push(_contesta(202, {trace_id: 'n-1', estado: 'en_curso'}));"
_LISTO = (
    "_respuestas.push(_contesta(200, {estado: 'listo', glosa_id: 1, resultado: "
    "{message: 'Glosa reanalizada', glosa_id: 1, dictamen: '<div>nuevo</div>'%s}}));"
)


def _rehacer(tmp_path: Path, preparar: str, modo_ia: str = ""):
    antes = (
        _PAGINA
        + _MAS
        + _RAPIDO
        + _async("esperarResultadoAnalisis")
        + _async("reanalizarConIA")
        + _funcion("paReintentarReanalisis")
        + _funcion("paDictamenRehechoFuera")
        + "_campo('tono-v', 'conciliador'); _el2('btn-analizar', {disabled: false});"
        + "_el2('f-pdf'); _campo('f-valacp', '0'); _campo('f-glosa', '');"
        + "window._glosa_id_actual = 1; PA_SALTADOS = {};"
        + (f"PA_IA.modo = {json.dumps(modo_ia)};" if modo_ia else "")
        + preparar
    )
    cuerpo = (
        "await reanalizarConIA(1, true, {modo: 'defender', valor: 0, parcial: 0});"
        "await new Promise(function(ok){ _st0(ok, 60); });"
        "return {pedidos: _pedidos, errores: _errores, abiertas: _abiertas, notas: _notas,"
        " modo_ia: PA_IA.modo};"
    )
    return _esperar(cuerpo, tmp_path, antes)


class TestElCaminoNuevo:
    def test_manda_su_numero_y_recoge_el_resultado_con_consultas_cortas(self, tmp_path):
        en_curso = "_respuestas.push(_contesta(200, {estado: 'en_curso', nota: ''}));"
        r = _rehacer(tmp_path, _ACUSE + en_curso + en_curso + _LISTO % "")

        pedido, *consultas = r["pedidos"]
        assert pedido["url"] == "/glosas/1/reanalizar" and pedido["numero"] == "n-1"
        assert pedido["cuerpo"] == {"tono": "conciliador", "modo_respuesta": "defender"} | {
            "valor_aceptado": "0"
        }
        assert [c["url"] for c in consultas] == ["/analizar/resultado/n-1"] * 3
        assert r["errores"] == []
        assert r["abiertas"] == [1], "al terminar se vuelve a pintar la glosa con su escrito nuevo"

    def test_mientras_espera_dice_lo_que_el_motor_esta_haciendo(self, tmp_path):
        nota = (
            "El motor está poniendo al día la lista de soportes del servidor (lleva 40 s): no se "
            "alcanzó a recorrer en la madrugada. Tarda; después sigue solo."
        )
        esperando = (
            f"_respuestas.push(_contesta(200, {{estado: 'en_curso', nota: {json.dumps(nota)}}}));"
        )
        r = _rehacer(tmp_path, _ACUSE + esperando + _LISTO % "")

        assert nota in r["notas"]

    def test_con_la_ia_de_pago_viaja_el_modo_y_vuelve_a_automatico(self, tmp_path):
        r = _rehacer(tmp_path, _ACUSE + _LISTO % "", modo_ia="pago")

        assert r["pedidos"][0]["cuerpo"]["modo_ia"] == "pago"
        assert r["modo_ia"] == "automatico"

    def test_un_motor_sin_la_mejora_contesta_de_una_y_se_toma_tal_cual(self, tmp_path):
        """La pantalla nueva con un motor que todavía espera hasta el final:
        contesta 200 con el resultado, y no se le pregunta nada más."""
        r = _rehacer(tmp_path, "_respuestas.push(_contesta(200, {message: 'Glosa reanalizada'}));")

        assert [p["url"] for p in r["pedidos"]] == ["/glosas/1/reanalizar"]
        assert r["errores"] == [] and r["abiertas"] == [1]


class TestCuandoNoLlegaElResultado:
    def test_lo_que_el_motor_freno_dice_que_el_escrito_sigue(self, tmp_path):
        freno = (
            "_respuestas.push(_contesta(200, {estado: 'error', status: 422, "
            "detail: 'Lo aceptado no puede pasar de lo objetado.'}));"
        )
        r = _rehacer(tmp_path, _ACUSE + freno)

        (err,) = r["errores"]
        assert err["titulo"] == "No se pudo regenerar el dictamen de la glosa #1"
        assert err["motivo"] == (
            "Lo aceptado no puede pasar de lo objetado. Corrija eso y vuelva a tocar la flecha. "
            "El dictamen anterior sigue vigente."
        )

    def test_si_la_ia_no_respondio_ofrece_volver_a_intentar(self, tmp_path):
        caida = (
            "_respuestas.push(_contesta(200, {estado: 'error', status: 503, "
            "detail: 'Ningún proveedor de IA respondió.'}));"
        )
        r = _rehacer(tmp_path, _ACUSE + caida)

        (err,) = r["errores"]
        assert "El dictamen anterior sigue vigente" in err["motivo"]
        assert err["reintento"] == "paReintentarReanalisis(1)"

    def test_un_error_por_dentro_no_afirma_que_el_escrito_sigue(self, tmp_path):
        """Pudo fallar después de guardar: no se sabe."""
        interno = (
            "_respuestas.push(_contesta(200, {estado: 'error', status: 500, "
            "detail: 'El motor tuvo un error interno al analizar esta glosa.'}));"
        )
        r = _rehacer(tmp_path, _ACUSE + interno)

        (err,) = r["errores"]
        assert err["titulo"] == "No llegó el resultado del re-análisis de la glosa #1"
        assert "El dictamen anterior sigue vigente" not in err["motivo"]
        assert "No se sabe si el motor alcanzó a cambiar el escrito" in err["motivo"]
        assert not err["reintento"]

    def test_si_ya_se_esta_re_analizando_lo_dice_el_motor_y_nada_mas(self, tmp_path):
        ya = (
            "La glosa #1 ya se está re-analizando desde hace 35 s. No se lanzó otra vez. Espere "
            "a que termine y ábrala de nuevo: el escrito nuevo queda guardado en la glosa."
        )
        r = _rehacer(tmp_path, f"_respuestas.push(_contesta(409, {{detail: {json.dumps(ya)}}}));")

        (err,) = r["errores"]
        assert err["titulo"] == "La glosa #1 no se volvió a lanzar"
        assert err["motivo"] == ya
        assert not err["reintento"]

    def test_con_la_ia_de_pago_avisa_que_pudo_cobrarse(self, tmp_path):
        """Lo del 18-11: el túnel cortó (524) y el motor siguió con la IA de pago."""
        r = _rehacer(tmp_path, "_respuestas.push(_contesta(524, {}));", modo_ia="pago")

        (err,) = r["errores"]
        assert "No se sabe si el motor alcanzó a cambiar el escrito" in err["motivo"]
        assert (
            "Si el motor terminó, ese análisis con la IA de pago ya se cobró: no lo lance otra "
            "vez sin mirar." in err["motivo"]
        )
        # La opción se queda escogida: no salió.
        assert r["modo_ia"] == "pago"

    def test_sin_la_ia_de_pago_no_habla_de_cobros(self, tmp_path):
        r = _rehacer(tmp_path, "_respuestas.push(_contesta(524, {}));")

        assert "se cobró" not in r["errores"][0]["motivo"]


class TestSiElMotorNoContesta:
    """Se está reiniciando por una actualización: el túnel contesta con su
    propia página (502), sin explicación del motor."""

    _PAGINA_DEL_TUNEL = (
        "function _tunel(){ return {ok: false, status: 502, json: async function(){ "
        "throw new Error('no es JSON'); }}; }"
    )

    def test_reintenta_con_el_mismo_numero_y_lo_dice(self, tmp_path):
        r = _rehacer(
            tmp_path,
            self._PAGINA_DEL_TUNEL
            + "_respuestas.push(_tunel()); _respuestas.push(_tunel());"
            + _ACUSE
            + _LISTO % "",
        )

        envios = [p for p in r["pedidos"] if p["url"] == "/glosas/1/reanalizar"]
        assert len(envios) == 3
        assert {p["numero"] for p in envios} == {"n-1"}, "cada reintento llevó otro número"
        assert any("El motor no contesta" in (n or "") for n in r["notas"])
        assert r["errores"] == [] and r["abiertas"] == [1]

    def test_si_nunca_contesta_no_se_sabe_si_recibio_el_pedido(self, tmp_path):
        siempre = (
            "var fetch = async function(url, op){ _pedidos.push({url: url}); return _tunel(); };"
        )
        r = _rehacer(tmp_path, self._PAGINA_DEL_TUNEL + siempre)

        (err,) = r["errores"]
        assert "el motor no contestó en 3 minutos (error 502)" in err["motivo"]
        assert "No se sabe si el motor alcanzó a cambiar el escrito" in err["motivo"]
        assert not err["reintento"]

    def test_lo_que_contesto_el_propio_motor_no_se_repite(self, tmp_path):
        """Un 503 con su explicación es del motor (la IA no respondió), no del
        túnel: repetirlo solo volvería a gastar."""
        r = _rehacer(
            tmp_path,
            "_respuestas.push(_contesta(503, {detail: 'Ningún proveedor de IA respondió.'}));",
        )

        assert len(r["pedidos"]) == 1
        (err,) = r["errores"]
        assert err["motivo"].startswith("Ningún proveedor de IA respondió")
        assert "El dictamen anterior sigue vigente" in err["motivo"]


class TestQueSeSabeDelEscrito:
    """La regla, sola: cuándo se puede decir «el dictamen anterior sigue»."""

    @pytest.mark.parametrize(
        "estado, lanzado, esperado",
        [
            # El pedido no alcanzó a quedar aceptado por el motor.
            (404, False, "sigue"),  # la glosa no existe
            (422, False, "sigue"),
            (429, False, "sigue"),  # sin cupo
            (500, False, "sigue"),  # falló antes de empezar
            (409, False, "ya_lo_dice"),  # ya hay otro corriendo: ese sí la cambia
            (0, False, "no_se_sabe"),  # sin respuesta
            (504, False, "no_se_sabe"),
            (524, False, "no_se_sabe"),  # lo del 18-11
            (520, False, "no_se_sabe"),
            # El motor lo aceptó y después no llegó resultado.
            (422, True, "sigue"),
            (424, True, "sigue"),  # no alcanza el servidor de soportes
            (409, True, "sigue"),  # falta la clave de la IA de pago
            (503, True, "sigue"),  # la IA no respondió
            (410, True, "sigue"),  # el motor se reinició a mitad
            (500, True, "no_se_sabe"),
            (401, True, "no_se_sabe"),  # venció la sesión; el motor sigue
            (404, True, "no_se_sabe"),
            (504, True, "no_se_sabe"),  # veinte minutos esperando
        ],
    )
    def test_la_tabla(self, tmp_path, estado, lanzado, esperado):
        js = _funcion("paQueSeSabeDelEscrito")
        llamada = f"paQueSeSabeDelEscrito({estado}, {json.dumps(lanzado)})"
        assert _json(llamada, tmp_path, antes=js) == esperado

    def test_lo_que_se_le_dice_al_gestor(self, tmp_path):
        js = _funcion("paLoQueNoSeSabe")
        assert _json("paLoQueNoSeSabe('ya_lo_dice', 9444, true)", tmp_path, antes=js) == ""
        sin_pago = _json("paLoQueNoSeSabe('no_se_sabe', 9444, false)", tmp_path, antes=js)
        assert sin_pago == (
            " No se sabe si el motor alcanzó a cambiar el escrito: pudo seguir trabajando. Antes "
            "de volver a intentar, abra la glosa #9444 desde «Mis glosas» y mire la fecha del "
            "escrito."
        )
        con_pago = _json("paLoQueNoSeSabe('no_se_sabe', 9444, true)", tmp_path, antes=js)
        assert con_pago.startswith(sin_pago) and con_pago.endswith(
            "ese análisis con la IA de pago ya se cobró: no lo lance otra vez sin mirar."
        )


class TestLoQueLeyoElMotor:
    """Quien rehace el escrito tiene que saber si la IA vio el soporte. Desde el
    19-11-2026 se lee también con «Automático» (PN-47, Yesid: «si claro debe
    leer los soportes»), así que el aviso ya no nombra la IA de pago."""

    def _renglones(self, tmp_path, data) -> list:
        js = _funcion("paLoQueLeyoElMotor")
        return _json(f"paLoQueLeyoElMotor({json.dumps(data)})", tmp_path, antes=js)

    def test_dice_cuantos_documentos_leyo(self, tmp_path):
        assert self._renglones(
            tmp_path, {"soportes_leidos": 5, "soportes_en_el_indice": 13, "avisos": []}
        ) == ["Para este escrito la IA leyó 5 documentos de los soportes de la factura."]
        assert self._renglones(tmp_path, {"soportes_leidos": 1})[0].startswith(
            "Para este escrito la IA leyó 1 documento de"
        )

    def test_si_el_indice_no_tiene_ninguno_lo_dice_asi(self, tmp_path):
        """Y por qué puede faltar uno que se subió hoy (G-50: el índice se pone
        al día en la madrugada)."""
        assert self._renglones(tmp_path, {"soportes_leidos": 0, "soportes_en_el_indice": 0}) == [
            "El índice de soportes no tiene ningún documento de esta factura, así que la IA "
            "escribió sin leer soportes. Lo que se haya subido hoy al servidor entra en el "
            "recorrido de la madrugada, o antes con «Volver a armar el índice»."
        ]

    def test_si_el_indice_los_tiene_no_dice_que_no_hay(self, tmp_path):
        """Con el servidor caído el índice tiene los documentos, pero no se abre
        ninguno: decir «no encontró soportes» sería falso."""
        renglones = self._renglones(
            tmp_path,
            {
                "soportes_leidos": 0,
                "soportes_en_el_indice": 13,
                "avisos": ["No se pudieron abrir 5 soportes: el motor no alcanza el servidor."],
            },
        )
        assert renglones == [
            "El motor no leyó ningún soporte de esta factura (el índice tiene 13 documentos): "
            "la IA escribió sin leerlos.",
            "No se pudieron abrir 5 soportes: el motor no alcanza el servidor.",
        ]
        assert not any("no tiene ningún" in r or "no encontró" in r for r in renglones)

    def test_sin_la_cuenta_del_indice_dice_lo_general(self, tmp_path):
        """Un motor que todavía no manda la cuenta (la pantalla se actualizó antes)."""
        assert self._renglones(tmp_path, {"soportes_leidos": 0}) == [
            "El motor no leyó ningún soporte de esta factura: la IA escribió sin leerlos."
        ]

    def test_los_avisos_van_despues(self, tmp_path):
        aviso = "No se pudo leer «EPI_900006037_HUS538275.pdf» del servidor."
        assert self._renglones(tmp_path, {"soportes_leidos": 2, "avisos": [aviso, "  "]})[1:] == [
            aviso
        ]

    @pytest.mark.parametrize("data", [None, {}, {"soportes_leidos": None, "avisos": []}])
    def test_sin_factura_no_dice_nada(self, tmp_path, data):
        """Sin factura guardada no hubo soportes que buscar (o un motor viejo)."""
        assert self._renglones(tmp_path, data) == []

    def test_ya_no_nombra_la_ia_de_pago(self):
        assert "la IA de pago leyó" not in _funcion("paLoQueLeyoElMotor")
        assert "la IA de pago escribió sin leer" not in HTML

    def test_al_terminar_se_pinta_y_va_escapado(self):
        rehacer = _funcion("reanalizarConIA")
        # P-89 (09-12-2026): después de la de los soportes va la de lo objetado.
        assert (
            "Promise.resolve(responderGlosa(glosaId)).then(function(){ "
            "paNotaDeSoportes(glosaId, data); if(typeof paNotaDeLoObjetado === 'function') "
            "paNotaDeLoObjetado(glosaId, data); });" in rehacer
        )
        nota = _funcion("paNotaDeSoportes")
        assert "renglones.map(function(t){ return '<li>' + escHtml(t) + '</li>'; })" in nota
        assert "tarjeta.setAttribute('role', 'status');" in nota

    def test_al_abrir_otra_glosa_la_nota_se_quita(self):
        olvidar = _funcion("paOlvidarLaGlosaAnterior")
        # P-89 (09-12-2026): se quitan todas las notas de la glosa, también la de lo objetado.
        assert "document.querySelectorAll('#result-area .res-nota[data-glosa]')" in olvidar

    def test_la_nota_usa_los_colores_del_sistema_de_diseno(self):
        i = HTML.index(".res-nota{")
        regla = HTML[i : HTML.index("}", i)]
        for token in ("--sds-blue-50", "--sds-blue-700", "--sds-blue-900"):
            assert f"var({token})" in regla and f"{token}:" in CSS


class TestLaTarjetaDeEspera:
    def test_sabe_decir_lo_que_el_motor_esta_haciendo(self):
        espera = _funcion("_esperaEnResultado")
        assert '<div class="res-espera-nota"></div>' in espera
        # Como texto, no como HTML: lo que diga el motor no se interpreta.
        assert "if(nota) nota.textContent = String(texto || '');" in espera
        assert ".res-espera-nota:empty{display:none}" in HTML


class TestElPanelReanalizar:
    """El botón «Reanalizar» del detalle de la glosa tenía la misma petición
    larga: va por el mismo camino."""

    def _panel(self) -> str:
        i = HTML.index("async function aplicarReanalizar(loAceptado){")
        return HTML[i : HTML.index("\n}\n", i)]

    def test_va_por_detras_con_su_numero(self):
        panel = self._panel()
        assert "cuerpo.trace_id = paNumeroDeAnalisis();" in panel
        assert "await paRehacerPorDetras(idDeEsta, cuerpo," in panel
        assert "fetch('/glosas/' + CURRENT_GLOSA_ID + '/reanalizar'" not in panel

    def test_tampoco_afirma_lo_que_no_sabe(self):
        panel = self._panel()
        assert "paQueSeSabeDelEscrito(r.status, !!r.lanzado)" in panel
        assert "paLoQueNoSeSabe(_queSeSabe, idDeEsta, false)" in panel

    def test_no_pinta_el_dictamen_en_otra_glosa(self):
        """Mientras esperaba, el gestor abrió otra en el mismo panel."""
        panel = self._panel()
        guarda = panel.index("if(String(CURRENT_GLOSA_ID) !== String(idDeEsta)){")
        assert guarda < panel.index(
            "document.getElementById('modal-body').innerHTML = data.dictamen"
        )


class TestNingunBotonEsperaLaRespuestaLarga:
    def test_la_ruta_de_reanalizar_solo_se_pide_por_detras(self):
        """Guardia: que nadie vuelva a pedirla con un `fetch` que espere hasta
        el final."""
        directos = [
            trozo[:120]
            for trozo in HTML.split("fetch(")[1:]
            if trozo.lstrip().startswith("'/glosas/'") and "/reanalizar'" in trozo[:80]
        ]
        assert directos == [], directos
        assert HTML.count("await paRehacerPorDetras(") == 2
