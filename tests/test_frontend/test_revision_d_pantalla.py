"""La cuarta revisión en contra de «Analizar glosa» (static/index.html), 20-10-2026.

Confirmó estos dos defectos de la guía (los números 3 y 4 de la revisión d):

- 3: el tope de lo aceptado salía de la vista previa, que lee lo objetado con
  otro lector que el freno de /analizar. Con tres renglones «TA0201 … $ 4.500»
  y «TOTAL OBJETADO: $ 13.500» (la GL-4919 real), la vista previa leía 4.500 y
  el freno 13.500: la guía negaba 13.500 o 9.000 diciendo que «el análisis no
  lo deja pasar», y el servidor sí los dejaba pasar y los guardaba. Ahora
  /analizar/preview devuelve también `objetado_del_freno` (el de
  `objetado_del_texto`, el mismo del freno) y ese es el tope. El recuadro
  sigue mostrando su cifra. Sin ese dato no hay tope: la guía no afirma algo
  que no sabe.
- 4: en «Dato por dato» (el «+»), el valor se pregunta ANTES que el texto. Con
  la glosa anterior todavía en la caja, el tope era lo objetado de esa otra
  glosa: 300.000 de una glosa de $804.000 se negaba porque la anterior era de
  $50.000. Ahora, mientras no se haya contestado el texto de esta vuelta, el
  paso del valor no usa lo de la caja (con la glosa abierta sí usa lo
  guardado de esa glosa); la cuenta se hace en el resumen y otra vez al
  «Analizar con IA», cuando ya está el texto.

Estas pruebas EJECUTAN con Node las funciones de la página contra datos armados
(los arneses de test_analizar_como_claude.py y test_revision_pantalla_1910.py)
y fallan con el código de 791e1083. Las dos se comprobaron además en Chromium
con el servidor simulado.
"""

from __future__ import annotations

import json

from test_analizar_como_claude import _PAGINA, _funcion
from test_revision_pantalla_1910 import _MAS, _async, _esperar

TOTAL = (
    "TA0201 - CUPS 903809 - TIEMPO DE PROTROMBINA - Valor objetado: $ 4.500\n" * 3
    + "TOTAL OBJETADO: $ 13.500"
)
B = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"
A = (
    "TA0201 - CUPS 890201 - CONSULTA - Valor objetado: $ 50.000"
    " - la tarifa no corresponde a la pactada"
)

# La vista previa: el recuadro, la etapa y el panel, sin pintar nada.
_VISTA_PREVIA = (
    _async("paPreviewLive")
    + "let _paLastPreviewText = '';"
    + "function _paPreviewPanel(){ return document.getElementById('pa-preview-vivo'); }"
    + "var _recuadros = []; function paRenderPreview(d){ _recuadros.push(d.valor_objetado); }"
    + "_el2('pa-preview-vivo', {classList: {add: function(){}, remove: function(){}}});"
)


class TestElTopeEsElDelFreno:
    """Hallazgo 3. La guía (la flecha, modo «faltan») pregunta el valor de una
    glosa nueva cuya vista previa ya llegó."""

    @staticmethod
    def _guia(tmp_path, texto: str, vista: dict, cifras: list[str]):
        antes = (
            _PAGINA
            + _MAS
            + _VISTA_PREVIA
            + "_campo('eps-sel', 'COOSALUD EPS'); _campo('f-valacp', '0'); _el2('pa-guia-paso');"
            + "var _enviados = 0; function paEnviar(){ _enviados++; }"
            + "window._glosa_id_actual = null; _campo('f-glosa', "
            + json.dumps(texto)
            + ");"
            + "_respuestas.push(_contesta(200, "
            + json.dumps(vista)
            + "));"
        )
        cuerpo = (
            "await paPreviewLive();"
            "var tope = paObjetadoConocido();"
            "PA_SALTADOS = {}; PA_GUIA = {i: 0, datos: {}, arrancada: true, modo: 'faltan',"
            " cola: ['valor'], paso: 'valor'};"
            + "".join("paGuiaResponder(" + json.dumps(c) + ");" for c in cifras)
            + "return {tope: tope, recuadro: _recuadros, valor: _el['f-valacp'].value,"
            " avisos: _el['pa-guia-paso'].insertados, enviados: _enviados};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    VISTA_TOTAL = {
        "detectado": True,
        "codigo": "TA0201",
        "valor_objetado": 4500,
        "objetado_del_freno": 13500,
        "etapa_sugerida": "INICIAL",
    }

    def test_el_tope_es_el_que_lee_el_freno(self, tmp_path):
        r = self._guia(tmp_path, TOTAL, self.VISTA_TOTAL, [])
        assert r["tope"] == 13500, "el tope seguía siendo el primer renglón ($4.500)"
        assert r["recuadro"] == [4500], "el recuadro no cambia su cifra"

    def test_aceptar_todo_el_total_pasa(self, tmp_path):
        r = self._guia(tmp_path, TOTAL, self.VISTA_TOTAL, ["13.500"])
        assert r["avisos"] == [], "negaba lo que el análisis sí guarda"
        assert r["valor"] == "13500" and r["enviados"] == 1

    def test_aceptar_una_parte_del_total_pasa(self, tmp_path):
        r = self._guia(tmp_path, TOTAL, self.VISTA_TOTAL, ["9.000"])
        assert r["valor"] == "9000" and r["enviados"] == 1

    def test_lo_que_pasa_lo_objetado_del_freno_sigue_negado(self, tmp_path):
        vista = {"detectado": True, "valor_objetado": 804000, "objetado_del_freno": 804000}
        r = self._guia(tmp_path, B, vista, ["900.000"])
        assert r["valor"] == "0" and r["enviados"] == 0
        assert "$ 900.000" in r["avisos"][-1] and "$ 804.000" in r["avisos"][-1]
        assert "el análisis no lo deja pasar" in r["avisos"][-1]

    def test_sin_el_dato_del_freno_no_afirma_lo_que_no_sabe(self, tmp_path):
        """Una vista previa sin `objetado_del_freno` (un servidor viejo): la cifra
        del recuadro no es la del freno, así que no se niega con «el análisis no
        lo deja pasar». Si de verdad pasa, el 422 del servidor llega antes de la
        IA y nombra lo objetado (paEsLoAceptadoDeMas)."""
        vista = {"detectado": True, "valor_objetado": 4500}
        r = self._guia(tmp_path, TOTAL, vista, ["13.500"])
        assert r["tope"] == 0
        assert not any("no lo deja pasar" in a for a in r["avisos"])
        assert r["valor"] == "13500" and r["enviados"] == 1

    def test_la_vista_previa_guarda_el_del_freno(self):
        cuerpo = _funcion("paPreviewLive")
        assert "valor: Number(d.objetado_del_freno) || 0 }" in cuerpo
        assert "valor: Number(d.valor_objetado) || 0 }" not in cuerpo


class TestDatoPorDatoConLaGlosaAnteriorEnLaCaja:
    """Hallazgo 4. «+ › Que el motor me pregunte dato por dato» (paGuiaArrancar):
    el valor es el 5.º paso y el texto el 6.º. La vista previa del texto nuevo
    llega cuando se la pide paPintarPastillas; aquí se corre a mano."""

    @staticmethod
    def _lineal(tmp_path, preparar: str, pasos: str):
        antes = (
            _PAGINA
            + _MAS
            + _VISTA_PREVIA
            + "_campo('eps-sel', 'COOSALUD EPS', ['OTRA / SIN DEFINIR', 'COOSALUD EPS']);"
            + "_campo('etapa-v', 'INICIAL'); _campo('tono-v', 'conciliador');"
            + "_campo('f-rad', ''); _campo('f-rec', ''); _campo('f-factura', '');"
            + "_campo('f-radicado', ''); _campo('f-valacp', '0'); _el2('f-pdf', {files: []});"
            + "_el2('pa-guia', {hidden: true}); _el2('pa-guia-hilo'); _el2('pa-guia-paso');"
            + "_el2('pa-pastillas');"
            + "var _lanzados = []; function analizar(){ _lanzados.push(_el['f-valacp'].value); }"
            + "function paPintarPastillas(){}"
            + "window._glosa_id_actual = null; PA_SALTADOS = {};"
            + preparar
        )
        cuerpo = (
            "var _marcas = {};"
            "function _aviso(){ var a = _el['pa-guia-paso'].insertados; return a.length ? a[a.length - 1] : ''; }"
            "function _id(){ var ps = paGuiaPasos(); return ps[PA_GUIA.i] ? ps[PA_GUIA.i].id : 'resumen'; }"
            "async function _vista(objetado){ _respuestas.push(_contesta(200, {detectado: true,"
            " valor_objetado: objetado, objetado_del_freno: objetado})); await paPreviewLive(); }"
            "paGuiaArrancar();"
            "paGuiaResponder('COOSALUD EPS'); paGuiaResponder('INICIAL');"
            "paGuiaResponder({rad: '2026-09-05', rec: '2026-10-05'});"
            "paGuiaResponder({factura: 'HUS0000777001', radicado: ''});"
            + pasos
            + "return {marcas: _marcas, paso: _id(), lanzados: _lanzados, valor: _el['f-valacp'].value,"
            " glosa: _el['f-glosa'].value};"
        )
        return _esperar(cuerpo, tmp_path, antes)

    CON_A = (
        "_campo('f-glosa', "
        + json.dumps(A)
        + "); PA_OBJETADO = {texto: "
        + json.dumps(A)
        + ", valor: 50000};"
    )
    VACIA = "_campo('f-glosa', ''); PA_OBJETADO = {texto: '', valor: 0};"

    def test_con_a_en_la_caja_el_valor_de_b_llega_al_resumen_y_se_manda(self, tmp_path):
        r = self._lineal(
            tmp_path,
            self.CON_A,
            "paGuiaResponder('300.000'); _marcas.tras_valor = [_id(), _aviso()];"
            "paGuiaResponder(" + json.dumps(B) + "); await _vista(804000);"
            "paGuiaResponder(null); _marcas.resumen = _id();"
            "paGuiaLanzar();",
        )
        assert r["marcas"]["tras_valor"] == ["texto", ""], (
            "negó 300.000 con lo objetado de la glosa anterior ($50.000)"
        )
        assert r["marcas"]["resumen"] == "resumen"
        assert r["lanzados"] == ["300000"] and r["glosa"] == B

    def test_con_a_en_la_caja_aunque_la_vista_previa_de_b_no_llegue(self, tmp_path):
        r = self._lineal(
            tmp_path,
            self.CON_A,
            "paGuiaResponder('300.000'); paGuiaResponder(" + json.dumps(B) + ");"
            "paGuiaResponder(null); paGuiaLanzar();",
        )
        assert r["lanzados"] == ["300000"]

    def test_con_la_caja_vacia_el_resumen_pide_otra_cifra(self, tmp_path):
        r = self._lineal(
            tmp_path,
            self.VACIA,
            "paGuiaResponder('900.000'); paGuiaResponder(" + json.dumps(B) + ");"
            "await _vista(804000); paGuiaResponder(null);"
            "_marcas.devuelto = [_id(), _aviso()]; paGuiaLanzar(); _marcas.lanzados = _lanzados.length;"
            "paGuiaResponder('300.000'); _marcas.corregido = _id();"
            "paGuiaLanzar();",
        )
        paso, aviso = r["marcas"]["devuelto"]
        assert paso == "valor", "el resumen dejaba mandar 900.000 de una glosa de $804.000"
        assert "$ 900.000" in aviso and "$ 804.000" in aviso
        assert "el análisis no lo deja pasar" in aviso
        assert r["marcas"]["lanzados"] == 0, "se lanzó un análisis que el servidor niega"
        assert r["marcas"]["corregido"] == "resumen", "corregida la cifra vuelve al resumen"
        assert r["lanzados"] == ["300000"]

    def test_si_la_vista_previa_llega_con_el_resumen_pintado(self, tmp_path):
        r = self._lineal(
            tmp_path,
            self.VACIA,
            "paGuiaResponder('900.000'); paGuiaResponder(" + json.dumps(B) + ");"
            "paGuiaResponder(null); _marcas.resumen = _id();"
            "await _vista(804000); paGuiaLanzar();",
        )
        assert r["marcas"]["resumen"] == "resumen"
        assert r["paso"] == "valor" and r["lanzados"] == []

    def test_con_la_glosa_abierta_usa_lo_guardado_de_esa_glosa(self, tmp_path):
        r = self._lineal(
            tmp_path,
            self.CON_A + "window._glosa_id_actual = 1; window._glosa_abierta_objetado = 804000;",
            "paGuiaResponder('900.000'); _marcas.tras_valor = [_id(), _aviso()];",
        )
        paso, aviso = r["marcas"]["tras_valor"]
        assert paso == "valor" and "re-analizar no lo deja pasar" in aviso
