"""La lista pegada en la Bandeja se analiza de una vez (E2 del lote, 16-12-2026).

Yesid, 16-12-2026: que el motor «lea el excel, identifique el problema de cada glosa,
encuentre la solución y radique por lote». En la Bandeja se pega la lista de facturas (E1) y
«Analizar estas N» manda sus glosas a «Analizar»: la página de siempre abre cada una
(`responderGlosa`) y corre su «Analizar todos», sin preguntar en cada una
(`analizarLaCola` en static/index.html).

Las pruebas de la cola corren las funciones de verdad de la página con Node, con el banco de
`test_analizar_todos_una_vez_por_glosa.py`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.test_frontend.test_analizar_todos_una_vez_por_glosa import PIEZAS, _bloque

RAIZ = Path(__file__).resolve().parents[2]
INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")
EMBEBIDAS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")

COLA = [
    "function _colaEsperarConceptos(",
    "function _colaPintar(",
    "function detenerLaCola(",
    "function cerrarLaCola(",
    "async function analizarLaCola(",
]

# Lo que necesita la cola además del banco: abrir una glosa (como `responderGlosa`), el
# letrero y escHtml. CONCEPTOS_DE[id] son los renglones de cada glosa; sin entrada, la glosa
# no trae conceptos. NO_ABRE: las que no se pueden abrir; con esas, `responderGlosa` avisa
# con un alert(), como la de la página. ALERTAS: los alert() que llegaron a la pantalla.
ARRIBA = """
  globalThis.escHtml = function(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); };
  var LETRERO = null, ABIERTAS = [], NO_ABRE = [], CONCEPTOS_DE = {}, ALERTAS = [];
  var _ALERTA_DE_LA_PAGINA = window.alert = function(m){ ALERTAS.push(String(m)); };
  var _buscar = document.getElementById;
  document.getElementById = function(id){ return id === 'cola-letrero' ? LETRERO : _buscar(id); };
  document.createElement = function(){ return { style: {}, setAttribute: function(){}, remove: function(){ LETRERO = null; } }; };
  document.body = { appendChild: function(el){ LETRERO = el; } };
  globalThis.responderGlosa = async function(id){
    ABIERTAS.push(id);
    if(NO_ABRE.indexOf(id) !== -1){ window.alert('No se pudo cargar la glosa'); return; }
    window._glosa_id_actual = id;
    _factura.value = 'HUS' + id;
    setTimeout(function(){ window._factura_conceptos = (CONCEPTOS_DE[id] || []).slice(); }, 1);
  };
"""


def _guion(cuerpo: str) -> str:
    return (
        ARRIBA
        + cuerpo
        + """
  var C = window._cola || {};
  process.stdout.write(JSON.stringify({
    abiertas: ABIERTAS, llamadas: LLAMADAS.slice(), confirmar: CONFIRMAR.slice(), avisos: AVISOS.slice(),
    hechas: C.hechas, fallas: C.fallas, activa: C.activa, letrero: LETRERO ? LETRERO.innerHTML : null,
    alertas: ALERTAS.slice(), alerta_de_vuelta: window.alert === _ALERTA_DE_LA_PAGINA,
  }));
"""
    )


@pytest.fixture
def con_la_cola(monkeypatch):
    """El banco de «Analizar todos» con las funciones de la cola."""
    import tests.test_frontend.test_analizar_todos_una_vez_por_glosa as banco

    monkeypatch.setattr(banco, "PIEZAS", PIEZAS + COLA)
    # La espera por los conceptos, corta: la de la página es de 30 s.
    monkeypatch.setattr(banco, "BANCO", banco.BANCO + "\nvar _COLA_ESPERA_MS = 60;\n")
    return banco


DOS_GLOSAS = """
  CONCEPTOS_DE = {
    11: [renglon(1, 'CO2301', 'NO SE ENCUENTRA CONTRATADA'), renglon(2, 'CO2301', 'NO SE ENCUENTRA CONTRATADA')],
    33: [renglon(3, 'SO2103', 'AUTORIZACION NO CORRESPONDE')],
  };
"""


class TestLaCola:
    def test_cada_glosa_con_su_analizar_todos_y_sin_preguntar(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(tmp_path, _guion(DOS_GLOSAS + "  await analizarLaCola([11, 33]);"))
        assert r["abiertas"] == [11, 33]
        assert r["confirmar"] == []  # se preguntó una vez, en la Bandeja
        # Los dos renglones iguales de la 11 se analizan una vez; la 33, la suya.
        assert r["llamadas"] == ["c1", "c3"]
        assert r["hechas"] == [11, 33] and r["fallas"] == []
        assert r["activa"] is False
        assert "Terminó la lista:</b> 2 de 2 analizadas" in r["letrero"]

    def test_la_que_no_trae_conceptos_se_salta_y_se_dice(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(
            tmp_path, _guion(DOS_GLOSAS + "  await analizarLaCola([11, 22, 33]);")
        )
        assert r["hechas"] == [11, 33]
        (falla,) = r["fallas"]
        assert falla["id"] == 22 and "no trae conceptos" in falla["motivo"]
        assert "HUS22: no trae conceptos" in r["letrero"]

    def test_la_que_no_abre_se_salta_sin_parar_la_lista(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(
            tmp_path, _guion(DOS_GLOSAS + "  NO_ABRE = [11];\n  await analizarLaCola([11, 33]);")
        )
        assert r["hechas"] == [33]
        # El alert() de responderGlosa no sale a la pantalla, donde dejaría la lista parada
        # hasta un clic: su texto va a la lista de las que no se analizaron.
        assert r["fallas"][0]["motivo"] == "no se pudo abrir (No se pudo cargar la glosa)"
        assert r["alertas"] == []
        assert r["alerta_de_vuelta"] is True  # el alert() de la página queda como estaba

    def test_fuera_de_la_lista_el_alert_sigue_saliendo(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(tmp_path, _guion("  NO_ABRE = [11];\n  await responderGlosa(11);"))
        assert r["alertas"] == ["No se pudo cargar la glosa"]

    def test_detener_para_al_terminar_la_que_va(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(
            tmp_path,
            _guion(
                DOS_GLOSAS
                + "  var corre = analizarLaCola([11, 33]);\n  detenerLaCola();\n  await corre;"
            ),
        )
        assert r["abiertas"] == [11]  # la 11 terminó entera; la 33 no se abrió
        assert r["hechas"] == [11]
        assert "(se detuvo)" in r["letrero"]

    def test_no_arranca_con_otro_analisis_corriendo(self, con_la_cola, tmp_path):
        r = con_la_cola._correr(
            tmp_path,
            _guion(
                DOS_GLOSAS
                + "  window._lote = { activo: true };\n"
                + "  var dio = await analizarLaCola([11]);\n"
                + "  AVISOS.push('dio=' + dio);"
            ),
        )
        assert r["abiertas"] == []
        assert "Ya hay un análisis corriendo" in r["avisos"] and "dio=false" in r["avisos"]


class TestAnalizarTodosSinPreguntar:
    def test_solo_la_cola_lo_salta(self):
        f = _bloque("async function responderTodosLosConceptos(")
        assert "if(!opciones.sinPreguntar && !confirm(aviso)) return false;" in f
        assert "return _correrLote(partes.analizar, previos).then(function(){ return true; });" in f

    def test_el_boton_de_siempre_sigue_preguntando(self):
        # Desde el #1534 (CSP) el botón va por data-pa-accion, sin onclick.
        assert 'data-pa-accion="responder-todos-conceptos"' in INDEX


class TestLaPaginaNuevaLaEntrega:
    def test_la_bandeja_ofrece_analizar_las_de_la_pestana(self):
        f = BANDEJA[BANDEJA.index("  function pintarListaPegada(") :]
        assert "lote.glosas && lote.glosas.length && V2.puedeEditar()" in f
        assert "'Analizar estas ' +" in f
        assert "V2.ir('#/analizar?cola=' + ids.join(','));" in BANDEJA

    def test_avisa_el_costo_antes_de_empezar(self):
        f = BANDEJA[BANDEJA.index("  function analizarLaLista(") :]
        assert "Puede tardar varios minutos por glosa" in f and "usa la IA" in f

    def test_el_marco_la_manda_una_vez(self):
        assert "if (cola) estado[marco].pendiente = ['cola', { ids: cola }];" in EMBEBIDAS
        assert "if (cola) history.replaceState(" in EMBEBIDAS
        assert re.search(r"/\^\\d\+\(,\\d\+\)\*\$/", EMBEBIDAS)

    def test_la_de_adentro_la_recibe(self):
        assert "EMBEBIDA.alRecibir('cola', function(d){" in INDEX
        assert "analizarLaCola(ids)" in INDEX

    def test_al_terminar_la_pagina_nueva_lo_dice(self):
        assert "} else if (m.tipo === 'cola') {" in EMBEBIDAS
        assert "Terminó la lista de la Bandeja" in EMBEBIDAS


def test_las_funciones_nuevas_no_se_repiten_en_la_pagina():
    for nombre in ("analizarLaCola", "detenerLaCola", "cerrarLaCola", "_colaPintar"):
        assert len(re.findall(rf"function {nombre}\(", INDEX)) == 1, nombre


def test_el_banco_lee_las_piezas():
    for pieza in COLA:
        assert _bloque(pieza)
    assert "var _COLA_ESPERA_MS = 30000;" in INDEX
    assert json.dumps(COLA)
