"""«Analizar todos» analiza una sola vez cada glosa igual (MG-24, 24-11-2026).

Yesid, a «¿Cómo quiere que el motor responda los renglones con la misma glosa?»:
«Una vez por glosa igual (Recomendado)». La HUS0000574344 tardó 10 minutos en 3
conceptos; las 15 facturas del 17-11 son unos 2.000 renglones y unas 445 glosas
distintas (SANITAS: 40 renglones, una glosa; SEGUROS DEL ESTADO: 136, una).

Estas pruebas corren las funciones de verdad de `static/index.html` con Node,
como `test_el_lote_como_tablero.py`, con un `analizar()` y un `fetch` de mentira.
Lo que hace el servidor con la copia lo prueba
`tests/test_services/test_la_misma_glosa_se_contesta_una_vez.py`.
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
var _area = { innerHTML: '', querySelector: function(){ return { scrollTop: 0, addEventListener: function(){} }; } };
var _textarea = { value: '' };
var _factura = { value: 'HUS0000999960' };
var document = {
  getElementById: function(id){
    if(id === 'result-area') return _area;
    if(id === 'f-glosa') return _textarea;
    if(id === 'f-factura') return _factura;
    return null;
  },
  querySelector: function(){ return null; },
};
var window = {};
var lastResult = null;
var AVISOS = [], CONFIRMAR = [];
function toast(titulo){ AVISOS.push(titulo); }
function confirm(texto){ CONFIRMAR.push(texto); return true; }
function fmtCOP(v){ return '$ ' + v; }
function escHtml(v){ if(v===null||v===undefined) return ''; return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function authH(){ return { Authorization: 'Bearer x' }; }
var MODOS = {};
function paModoDeLaFila(clave){ return MODOS[clave] || 'defender'; }
var _actual = null;
function cargarConceptoDeFactura(k){ _actual = k; _textarea.value = 'TEXTO DE LA GLOSA DEL CONCEPTO ' + k; }

var FALLAN = [], TEXTOS = {}, LLAMADAS = [], _id = 7000, ID_DE = {};
async function analizar(){
  var quien = _actual;
  LLAMADAS.push(quien);
  TEXTOS[quien] = _textarea.value;
  window._ultimoErrorAnalisis = null;
  if(FALLAN.indexOf(quien) !== -1){ window._ultimoErrorAnalisis = 'falla de prueba de ' + quien; return; }
  _id++;
  ID_DE[quien] = _id;
  lastResult = { glosa_id: _id, dictamen: 'DICTAMEN DE ' + quien, codigo_glosa: 'X',
                 valor_objetado: '$0', paciente: 'P', tipo: 'T', bloqueado_para_radicar: false };
  _area.innerHTML = '<div>DICTAMEN DE ' + quien + '</div>' + '.'.repeat(300);
  return true;
}

var PEDIDOS = [], FETCH_FALLA = false, SALTAR = {};
// 01-12-2026: lo que el servidor dice que ya está respondido (vacío: nada).
var GUARDADAS = [], LEIDOS = [];
async function fetch(url, opciones){
  if(url === '/glosas/respuestas-guardadas'){
    LEIDOS.push(JSON.parse(opciones.body).conceptos);
    return { ok: true, status: 200, json: async function(){ return { respuestas: GUARDADAS }; } };
  }
  var cuerpo = JSON.parse(opciones.body);
  PEDIDOS.push({ url: url, cuerpo: cuerpo });
  if(FETCH_FALLA){
    return { ok: false, status: 422, json: async function(){ return { detail: 'falla de prueba de la copia' }; } };
  }
  var copiados = [], saltados = [];
  cuerpo.conceptos.forEach(function(c){
    if(SALTAR[c]) saltados.push({ concepto_id: c, motivo: SALTAR[c] });
    else copiados.push({ concepto_id: c, glosa_id: 9000 + c });
  });
  return { ok: true, status: 200, json: async function(){ return { copiados: copiados, saltados: saltados }; } };
}

function renglon(cid, codigo, obs, cups, valor){
  return { id: 50, concepto_id: cid, codigo_glosa: codigo, nombre_glosa: 'NOMBRE ' + codigo,
           cups: cups || ('C' + cid), servicio: 'SERVICIO ' + cid, observacion_eps: obs,
           valor_objetado: valor || (1000 * cid) };
}
function esperarQueTermine(){
  return new Promise(function(listo){
    (function mirar(){ if(window._lote && !window._lote.activo) listo(); else setTimeout(mirar, 5); })();
  });
}
function informe(){
  return {
    llamadas: LLAMADAS.slice(),
    textos: TEXTOS,
    pedidos: PEDIDOS.slice(),
    ids: ID_DE,
    estados: window._lote ? window._lote.estados : null,
    resultados: (window._lote_resultados || []).map(function(r){
      return { n: r.n, renglones: r.renglones, valor: r.valor, glosa_id: r.glosa_id };
    }),
    confirmar: CONFIRMAR.slice(),
    pantalla: _area.innerHTML,
  };
}
"""


def _correr(tmp_path: Path, guion: str) -> dict:
    codigo = "\n".join(_bloque(p) for p in PIEZAS)
    codigo = codigo.replace("setTimeout(r, 1500)", "setTimeout(r, 0)").replace(
        "setTimeout(r, 300)", "setTimeout(r, 0)"
    )
    archivo = tmp_path / "grupo.mjs"
    archivo.write_text(
        BANCO + codigo + "\n(async function(){\n" + guion + "\n})();\n", encoding="utf-8"
    )
    r = subprocess.run(
        ["node", str(archivo)], capture_output=True, encoding="utf-8", timeout=120, check=False
    )
    assert r.returncode == 0, f"El lote reventó:\n{r.stderr[:2000]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


# Tres renglones con la misma glosa (CO0701, la misma observación) y uno distinto.
CUATRO = """
  window._factura_conceptos = [
    renglon(1, 'CO0701', 'SERVICIO NO CUBIERTO POR EL PLAN'),
    renglon(2, 'CO0701', 'SERVICIO NO CUBIERTO  POR EL PLAN'),
    renglon(3, 'CO0601', 'OTRA COSA'),
    renglon(4, 'CO0701', 'servicio no cubierto por el plan'),
  ];
"""


class TestUnaVezPorGlosa:
    GUION = (
        CUATRO
        + """
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
"""
    )

    def test_analiza_una_vez_cada_glosa(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["llamadas"] == ["c1", "c3"]

    def test_el_aviso_dice_cuantos_analisis_seran(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert "serán 2 análisis" in r["confirmar"][0]

    def test_el_texto_del_grupo_trae_sus_servicios_y_su_valor(self, tmp_path):
        texto = _correr(tmp_path, self.GUION)["textos"]["c1"]
        assert "LA MISMA GLOSA EN 3 RENGLONES DE LA FACTURA" in texto
        for servicio in ("CUPS C1 SERVICIO 1", "CUPS C2 SERVICIO 2", "CUPS C4 SERVICIO 4"):
            assert servicio in texto
        assert "Valor objetado: $ 7000" in texto  # 1.000 + 2.000 + 4.000
        assert "SERVICIO NO CUBIERTO POR EL PLAN" in texto

    def test_el_concepto_solo_va_con_su_texto_de_siempre(self, tmp_path):
        assert _correr(tmp_path, self.GUION)["textos"]["c3"] == "TEXTO DE LA GLOSA DEL CONCEPTO c3"

    def test_pide_la_copia_a_los_demas_renglones(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["pedidos"] == [
            {
                "url": "/analizar/copiar-al-grupo",
                "cuerpo": {"glosa_id": r["ids"]["c1"], "conceptos": [2, 4]},
            }
        ]

    def test_todos_los_renglones_quedan_con_dictamen(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert r["estados"] == {"1": "listo", "2": "listo", "3": "listo", "4": "listo"}
        assert r["resultados"][0]["renglones"] == 3
        assert r["resultados"][0]["valor"] == 7000

    def test_la_tarjeta_cuenta_los_renglones(self, tmp_path):
        r = _correr(tmp_path, self.GUION)
        assert "✓ Lote completado — 2 dictámenes generados para 4 renglones" in r["pantalla"]
        assert "la misma glosa en <b>3 renglones</b>" in r["pantalla"]


class TestLoQueNoSeJunta:
    @pytest.mark.parametrize(
        "conceptos, llamadas",
        [
            # De tarifa: con otro servicio, otra tarifa.
            (
                "[renglon(1, 'TA0101', 'MAYOR VALOR', '106M02'), renglon(2, 'TA0101', 'MAYOR VALOR', '107M02')]",
                ["c1", "c2"],
            ),
            # De tarifa con el mismo servicio: sí.
            (
                "[renglon(1, 'TA0101', 'MAYOR VALOR', '106M02'), renglon(2, 'TA0101', 'MAYOR VALOR', '106M02')]",
                ["c1"],
            ),
            # Sin observación no se adivina.
            ("[renglon(1, 'CO0701', ''), renglon(2, 'CO0701', '')]", ["c1", "c2"]),
            # Otra observación.
            ("[renglon(1, 'CO0701', 'UNA'), renglon(2, 'CO0701', 'OTRA')]", ["c1", "c2"]),
            # 24-11-2026: el valor del propio renglón al final no separa (SALUD TOTAL,
            # SO3601: 181 grupos de una sola objeción).
            (
                "[renglon(1, 'SO3601', 'FACTURA TOPE SOAT$47800', '', 47800), "
                "renglon(2, 'SO3601', 'FACTURA TOPE SOAT$111400', '', 111400)]",
                ["c1"],
            ),
            # Pegada a la palabra, aunque sea la suma de varios renglones, no separa.
            (
                "[renglon(1, 'SO3601', 'FACTURA TOPE SOAT$47800', '', 47800), "
                "renglon(2, 'SO3601', 'FACTURA TOPE SOAT$222800', '', 111400)]",
                ["c1"],
            ),
            # Con espacio y sin ser el valor del renglón, sí separa: no se adivina.
            (
                "[renglon(1, 'SO3601', 'FACTURA TOPE SOAT $ 47800', '', 47800), "
                "renglon(2, 'SO3601', 'FACTURA TOPE SOAT $ 99', '', 111400)]",
                ["c1", "c2"],
            ),
        ],
    )
    def test_cuando_se_junta(self, tmp_path, conceptos, llamadas):
        r = _correr(
            tmp_path,
            f"""
  window._factura_conceptos = {conceptos};
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == llamadas

    def test_lo_que_no_va_en_defender_va_solo(self, tmp_path):
        r = _correr(
            tmp_path,
            """
  window._factura_conceptos = [renglon(1, 'CL0801', 'NO PERTINENTE'), renglon(2, 'CL0801', 'NO PERTINENTE')];
  MODOS['c2'] = 'aceptar_total';
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == ["c1", "c2"]
        assert r["pedidos"] == []


class TestCuandoAlgoFalla:
    def test_si_falla_el_que_se_analiza_fallan_sus_renglones(self, tmp_path):
        r = _correr(
            tmp_path,
            CUATRO
            + """
  FALLAN = ['c1'];
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["estados"]["2"] == "fallo" and r["estados"]["4"] == "fallo"
        assert "su glosa es la misma del concepto 1, que falló" in r["pantalla"]
        assert r["pedidos"] == []

    def test_si_falla_la_copia_los_renglones_quedan_en_la_lista_roja(self, tmp_path):
        r = _correr(
            tmp_path,
            CUATRO
            + """
  FETCH_FALLA = true;
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["estados"]["1"] == "listo"
        assert r["estados"]["2"] == "fallo" and r["estados"]["4"] == "fallo"
        assert "no recibió la respuesta de su glosa: falla de prueba de la copia" in r["pantalla"]
        assert "Lote incompleto — 2 de 4 renglones" in r["pantalla"]

    def test_el_renglon_que_el_servidor_no_copia_dice_por_que(self, tmp_path):
        r = _correr(
            tmp_path,
            CUATRO
            + """
  SALTAR[4] = 'ya tiene la decisión de la entidad (LEVANTADA)';
  responderTodosLosConceptos();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["estados"]["2"] == "listo" and r["estados"]["4"] == "fallo"
        assert "ya tiene la decisión de la entidad (LEVANTADA)" in r["pantalla"]

    def test_seguir_vuelve_a_juntar_los_que_faltan(self, tmp_path):
        r = _correr(
            tmp_path,
            CUATRO
            + """
  FETCH_FALLA = true;
  responderTodosLosConceptos();
  await esperarQueTermine();
  FETCH_FALLA = false;
  seguirLote();
  await esperarQueTermine();
  process.stdout.write(JSON.stringify(informe()));
""",
        )
        assert r["llamadas"] == ["c1", "c3", "c2"]
        assert "LA MISMA GLOSA EN 2 RENGLONES DE LA FACTURA" in r["textos"]["c2"]
        assert r["pedidos"][-1]["cuerpo"]["conceptos"] == [4]
        assert set(r["estados"].values()) == {"listo"}
