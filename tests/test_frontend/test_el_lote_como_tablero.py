"""El lote «Analizar todos» como tablero: detener y seguir (06-10-2026).

Plan de estética, etapa 7, aprobado por Yesid. Mientras el lote corría, lo
único que se veía era un aviso por concepto que se borraba solo; no había cómo
saber cuántos iban ni cómo parar. Ahora la lista de conceptos de la izquierda
es el tablero (estado de cada renglón y la cuenta), y hay dos botones:

* **Detener después de este concepto.** El concepto en curso termina; los
  demás quedan «sin intentar», con ese motivo en la lista roja.
* **Seguir con los que faltan.** Analiza SOLO los que no tienen dictamen y los
  junta con los de la vuelta anterior, en el orden del lote. Lo que ya salió
  bien no se repite: no se le paga dos veces a la IA por lo mismo, y el PDF
  consolidado los trae todos.

Estas pruebas corren las funciones **de verdad** de `static/index.html` con
Node, con un DOM de mentiras y un `analizar()` que cumple el mismo contrato que
el real (ver `test_un_concepto_no_contesta_la_glosa_de_otro.py`): cuando el
análisis falla no lanza, no devuelve `true` y deja la pantalla como estaba. Lo
que se ve en pantalla lo prueba el navegador, en
`test_todo_se_lee_y_se_entra_sin_estorbos.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _bloque(nombre: str) -> str:
    """Saca un bloque de index.html tal cual está, balanceando llaves."""
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    i = pagina.index(nombre)
    prof, k = 0, pagina.index("{", i)
    while k < len(pagina):
        if pagina[k] == "{":
            prof += 1
        elif pagina[k] == "}":
            prof -= 1
            if prof == 0:
                break
        k += 1
    return pagina[i : k + 1]


PIEZAS = [
    "var _LOTE_TEXTO",
    "function _loteClave(",
    # MG-24 (24-11-2026): «Analizar todos» agrupa la misma glosa. Aquí ningún
    # concepto trae observación, así que cada uno va solo, como antes.
    "function _loteObservacion(",
    "function _loteLlaveDelGrupo(",
    "function _loteAgrupar(",
    "function _textoDelGrupo(",
    "async function _loteCopiarAlGrupo(",
    "function _loteMarcar(",
    "function _lotePintarProgreso(",
    "function _correrLote(",
    "function detenerLote(",
    "function seguirLote(",
    # 01-12-2026: lo que ya está respondido se trae como está, sin IA.
    "async function _loteRespuestasGuardadas(",
    "function _loteCambioLaAccion(",
    "function _lotePartir(",
    "function _loteEstadoGuardado(",
    "function _loteItemGuardado(",
    "async function responderTodosLosConceptos(",
    "async function procesarConceptosSecuencial(",
]

BANCO = """
// ── DOM de mentiras: lo mínimo que tocan el lote y su tablero ─────────────
var _area = { innerHTML: '', querySelector: function(){ return { scrollTop: 0, addEventListener: function(){} }; } };
var _textarea = { value: '' };
var _factura = { value: 'HUS0000999950' };
// PN-60 (19-11-2026): sin la fecha de recepción, «Analizar todos» arranca igual
// (el motor la toma del libro de recepción).
var _recepcion = { value: '2026-11-03' };
var document = {
  getElementById: function(id){
    if(id === 'result-area') return _area;
    if(id === 'f-glosa') return _textarea;
    if(id === 'f-factura') return _factura;
    if(id === 'f-rec') return _recepcion;
    return null;   // sin lista de conceptos: el tablero no pinta, pero cuenta
  },
  querySelector: function(){ return null; },
};
var window = {};
var lastResult = null;
var AVISOS = [];
function toast(titulo){ AVISOS.push(titulo); }
function confirm(){ return true; }
function fmtCOP(v){ return '$' + v; }
function escHtml(v){ if(v===null||v===undefined) return ''; return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function cargarConceptoDeFactura(k){ _textarea.value = 'TEXTO DE LA GLOSA DEL CONCEPTO ' + k; }
// 01-12-2026: «Analizar todos» pregunta primero qué está respondido (aquí, nada).
function authH(){ return { Authorization: 'Bearer x' }; }
async function fetch(url){
  if(url === '/glosas/respuestas-guardadas'){
    return { ok: true, status: 200, json: async function(){ return { respuestas: [] }; } };
  }
  throw new Error('fetch de prueba sin respuesta para ' + url);
}

// ── analizar() con el mismo contrato que el real ──────────────────────────
var FALLAN = [], BLOQUEADOS = [], DETENER_EN = 0, LLAMADAS = [], _id = 5000;
async function analizar(){
  var quien = _textarea.value.replace('TEXTO DE LA GLOSA DEL CONCEPTO ', '');
  LLAMADAS.push(quien);
  if(DETENER_EN && LLAMADAS.length === DETENER_EN) detenerLote();
  window._ultimoErrorAnalisis = null;
  if(FALLAN.indexOf(quien) !== -1){ window._ultimoErrorAnalisis = 'falla de prueba de ' + quien; return; }
  _id++;
  lastResult = { glosa_id: _id, dictamen: 'DICTAMEN DE ' + quien, codigo_glosa: 'X',
                 valor_objetado: '$0', paciente: 'P', tipo: 'T',
                 bloqueado_para_radicar: BLOQUEADOS.indexOf(quien) !== -1 };
  _area.innerHTML = '<div>DICTAMEN DE ' + quien + '</div>' + '.'.repeat(300);
  return true;
}

function conceptos(n){
  var lista = [];
  for(var i = 1; i <= n; i++){
    lista.push({ id: 100 + i, concepto_id: i, codigo_glosa: 'G' + i, cups: 'CUPS' + i, valor_objetado: 1000 * i });
  }
  return lista;
}
function esperarQueTermine(){
  return new Promise(function(listo){
    (function mirar(){ if(window._lote && !window._lote.activo) listo(); else setTimeout(mirar, 5); })();
  });
}
function informe(){
  return {
    llamadas: LLAMADAS.slice(),
    estados: window._lote ? window._lote.estados : null,
    activo: window._lote ? window._lote.activo : null,
    resultados: (window._lote_resultados || []).map(function(r){
      return { n: r.n, dictamen: r.snap ? r.snap.dictamen : null };
    }),
    avisos: AVISOS.slice(),
    pantalla: _area.innerHTML,
  };
}
"""


def _correr(tmp_path: Path, guion: str) -> dict:
    codigo = "\n".join(_bloque(p) for p in PIEZAS)
    codigo = codigo.replace("setTimeout(r, 1500)", "setTimeout(r, 0)").replace(
        "setTimeout(r, 300)", "setTimeout(r, 0)"
    )
    archivo = tmp_path / "tablero.mjs"
    archivo.write_text(
        BANCO + codigo + "\n(async function(){\n" + guion + "\n})();\n", encoding="utf-8"
    )
    r = subprocess.run(
        ["node", str(archivo)], capture_output=True, encoding="utf-8", timeout=120, check=False
    )
    assert r.returncode == 0, f"El lote reventó:\n{r.stderr[:2000]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestDetener:
    GUION = """
  window._factura_conceptos = conceptos(6);
  DETENER_EN = 2;
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
"""

    def test_termina_el_concepto_en_curso_y_no_sigue(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["llamadas"] == ["c1", "c2"], "siguió analizando después de detener"
        assert [x["n"] for x in r["resultados"]] == [1, 2]

    def test_los_demas_quedan_sin_intentar_con_su_motivo(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert [r["estados"][str(n)] for n in range(1, 7)] == ["listo", "listo"] + [
            "no_intentado"
        ] * 4
        assert r["pantalla"].count("se detuvo a pedido del auditor") == 4
        assert "Lote incompleto — 2 de 6" in r["pantalla"]

    def test_al_final_el_lote_ya_no_esta_activo(self, tmp_path):
        assert _correr(tmp_path, self.GUION)["activo"] is False


class TestSeguirConLosQueFaltan:
    GUION = """
  window._factura_conceptos = conceptos(5);
  FALLAN = ['c2', 'c4'];
  responderTodosLosConceptos();
  await esperarQueTermine();
  var primera = informe();
  FALLAN = [];
  seguirLote();
  await esperarQueTermine();
  var segunda = informe();
  process.stdout.write(JSON.stringify({ primera: primera, segunda: segunda }));
"""

    def test_solo_analiza_los_que_faltan(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["primera"]["llamadas"] == ["c1", "c2", "c3", "c4", "c5"]
        assert r["segunda"]["llamadas"][5:] == ["c2", "c4"], "repitió conceptos que ya estaban"

    def test_junta_todo_en_orden_y_cada_uno_con_su_dictamen(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["segunda"]["resultados"] == [
            {"n": n, "dictamen": f"DICTAMEN DE c{n}"} for n in range(1, 6)
        ]

    def test_la_tarjeta_final_cuenta_el_lote_entero(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert "Lote incompleto — 3 de 5" in r["primera"]["pantalla"]
        assert "✓ Lote completado — 5 dictámenes generados" in r["segunda"]["pantalla"]
        assert set(r["segunda"]["estados"].values()) == {"listo"}

    def test_la_lista_roja_ofrece_seguir(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert "Seguir con los que faltan" in r["primera"]["pantalla"]


class TestLoQueNoSeDebePermitir:
    def test_no_sigue_si_la_factura_en_pantalla_ya_es_otra(self, tmp_path):
        """El dictamen quedaría guardado con el número de la otra factura."""
        r = _correr(
            tmp_path,
            """
  window._factura_conceptos = conceptos(3);
  FALLAN = ['c2'];
  responderTodosLosConceptos();
  await esperarQueTermine();
  _factura.value = 'HUS0000111111';
  FALLAN = [];
  seguirLote();
  await new Promise(function(r){ setTimeout(r, 50); });
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == ["c1", "c2", "c3"], "siguió con otra factura en pantalla"
        assert "No se puede seguir" in r["avisos"]

    def test_no_arranca_un_segundo_lote_encima_del_primero(self, tmp_path):
        r = _correr(
            tmp_path,
            """
  window._factura_conceptos = conceptos(3);
  responderTodosLosConceptos();
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == ["c1", "c2", "c3"]
        assert "Ya hay un lote analizándose" in r["avisos"]

    def test_sin_la_fecha_de_recepcion_arranca_igual(self, tmp_path):
        """PN-60 (19-11-2026): la fecha ya no es obligatoria; el motor la toma del
        libro de recepción. Cambia PN-51, que no dejaba arrancar el lote."""
        r = _correr(
            tmp_path,
            """
  window._factura_conceptos = conceptos(3);
  _recepcion.value = '';
  responderTodosLosConceptos();
  await new Promise(function(r){ setTimeout(r, 20); });
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == ["c1", "c2", "c3"]
        assert "Falta la fecha de recepción" not in r["avisos"]

    def test_un_lote_nuevo_no_hereda_los_dictamenes_de_otra_factura(self, tmp_path):
        r = _correr(
            tmp_path,
            """
  window._lote_resultados = [{ n: 1, snap: { dictamen: 'DE OTRA FACTURA' } }];
  window._factura_conceptos = conceptos(2);
  FALLAN = ['c1', 'c2'];
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["resultados"] == []


class TestConUnBloqueoNadaDiceListo:
    """Etapa 8 (06-10). Al terminar el lote, el resumen decía «✓ Lote
    completado… listo para radicar ante la EPS» aunque los conceptos dijeran
    «NO LISTO PARA RADICAR». Con un bloqueo, ningún indicador dice listo
    (decisión del 28-09)."""

    def _pantalla(self, tmp_path, bloqueados: str) -> dict:
        return _correr(
            tmp_path,
            """
  window._factura_conceptos = conceptos(3);
  BLOQUEADOS = """
            + bloqueados
            + """;
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )

    def test_con_un_concepto_no_listo_el_resumen_no_dice_listo(self, tmp_path):
        r = self._pantalla(tmp_path, "['c2']")
        assert "listo para radicar ante la EPS" not in r["pantalla"]
        assert "✓ Lote completado" not in r["pantalla"]
        assert "⚠ Lote completado — 3 dictámenes generados" in r["pantalla"]
        assert "1 de ellos dicen «NO LISTO PARA RADICAR»" in r["pantalla"]
        assert r["estados"] == {"1": "listo", "2": "no_listo", "3": "listo"}

    def test_sin_bloqueos_sigue_igual(self, tmp_path):
        r = self._pantalla(tmp_path, "[]")
        assert "✓ Lote completado — 3 dictámenes generados" in r["pantalla"]
        assert "listo para radicar ante la EPS" in r["pantalla"]

    def test_con_un_concepto_no_listo_no_se_ofrece_marcar_la_factura(self, tmp_path):
        """Decisión de Yesid (06-10): mientras haya conceptos «NO LISTO PARA
        RADICAR», «Marcar factura como RESPONDIDA» se esconde. Un clic la
        sacaba de pendientes con escritos que no se pueden radicar."""
        r = self._pantalla(tmp_path, "['c2']")
        assert "Marcar factura como RESPONDIDA" not in r["pantalla"]
        assert (
            "No se puede marcar como RESPONDIDA: 1 concepto(s) dicen «NO LISTO PARA RADICAR»."
            in r["pantalla"]
        )

    def test_sin_bloqueos_si_se_ofrece_marcar_la_factura(self, tmp_path):
        r = self._pantalla(tmp_path, "[]")
        assert "✅ Marcar factura como RESPONDIDA" in r["pantalla"]
        assert "No se puede marcar como RESPONDIDA" not in r["pantalla"]
