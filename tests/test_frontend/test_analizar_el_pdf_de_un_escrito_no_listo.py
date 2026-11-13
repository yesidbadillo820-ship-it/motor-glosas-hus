"""«Analizar glosa»: el PDF y la copia de un escrito «NO LISTO PARA RADICAR» (13-11-2026).

Prueba y error de «Analizar glosa» con los escritos reales de la quinta corrida de la
batería «al límite». El caso L001 (FAMISANAR, FA0801) salió «⛔ NO LISTO PARA RADICAR —
Niega el cobro doble que precisa la entidad sin un registro que lo pruebe». Desde el
06-10, por decisión de Yesid, a un escrito así no se le ofrece «Marcar respondida».

Pero el botón verde «🖨 Imprimir / PDF radicable» bajaba el PDF sin decir nada y avisaba
«✔ PDF listo — Respuesta radicable descargada». El papel no dice que no está listo: sale
con el encabezado y la firma del hospital, y con la frase por la que el motor lo frenó.
«Copiar texto» avisaba «Quedó copiado solo el escrito», sin más.

Ahora, con un escrito NO LISTO, el PDF pregunta antes de bajarse y los dos avisos dicen
para qué sirve lo que se llevó. Con un escrito listo, todo sigue igual. Si debe bloquearse
del todo, o el PDF debe llevar una marca de borrador, lo decide Yesid (P-210).

Las funciones se corren en Node tal como están en la página, con una pantalla de mentira.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.end()) + 3]


def _correr(guion: str, tmp_path: Path) -> dict:
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        encoding="utf-8",
    )
    assert r.returncode == 0, f"La pantalla reventó:\n{r.stderr[-2000:]}"
    return json.loads(r.stdout)


_PANTALLA = r"""
var avisos = [], preguntas = [], pedidos = [], copiado = [];
var contestar = true;
function toast(t, d, tipo){ avisos.push([t, d || '', tipo || '']); }
function confirm(m){ preguntas.push(m); return contestar; }
var campos = {'eps-sel': {value: 'FAMISANAR EPS'}, 'f-factura': {value: 'HUS0000996001'},
              'f-radicado': {value: ''}, 'etapa-v': {value: 'INICIAL'}};
var document = {
  getElementById: function(id){ return campos[id] || null; },
  createElement: function(){ return {click: function(){}, remove: function(){}}; },
  body: {appendChild: function(){}},
};
var URL = {createObjectURL: function(){ return 'blob:x'; }, revokeObjectURL: function(){}};
function setTimeout(f){ }
function authH(){ return {}; }
function _extraerArgumentoLimpio(){ return 'ESE HUS NO ACEPTA LA GLOSA.'; }
function exitoBoton(){}
var navigator = {clipboard: {writeText: async function(t){ copiado.push(t); }}};
async function fetch(url, op){
  pedidos.push(url);
  if (url.indexOf('/escrito-para-copiar') >= 0) {
    return {ok: true, json: async function(){ return {texto: 'ESE HUS NO ACEPTA LA GLOSA.', se_quitaron_avisos: true}; }};
  }
  return {ok: true, blob: async function(){ return {}; },
          headers: {get: function(){ return 'attachment; filename="respuesta_glosa.pdf"'; }}};
}
"""


def _guion(paso: str) -> str:
    funciones = "\n".join(
        _funcion(n)
        for n in (
            "loQueLeFaltaParaRadicar",
            "imprimirDictamen",
            "descargarPdfRespuesta",
            "copiarEscritoLimpio",
            "copiarDictamen",
        )
    )
    return (
        _PANTALLA
        + funciones
        + "\n(async function(){\n"
        + paso
        + "\nawait new Promise(function(r){ setImmediate(r); });"
        + "\nprocess.stdout.write(JSON.stringify({avisos: avisos, preguntas: preguntas,"
        + " pedidos: pedidos, copiado: copiado}));\n})();\n"
    )


_NO_LISTO = (
    "globalThis.lastResult = {glosa_id: 7936, codigo_glosa: 'FA0801', valor_objetado: '$ 77.600',"
    " dictamen: '<p>ESE HUS NO ACEPTA LA GLOSA.</p>', bloqueado_para_radicar: true,"
    " motivos_bloqueo: ['Niega el cobro doble que precisa la entidad sin un registro que lo"
    " pruebe']};"
)
_LISTO = _NO_LISTO.replace("bloqueado_para_radicar: true", "bloqueado_para_radicar: false")


class TestElPdfDeUnEscritoNoListo:
    def test_pregunta_antes_y_dice_por_que(self, tmp_path):
        r = _correr(_guion(_NO_LISTO + "\ncontestar = false; imprimirDictamen();"), tmp_path)
        assert len(r["preguntas"]) == 1
        pregunta = r["preguntas"][0]
        assert "NO LISTO PARA RADICAR" in pregunta
        assert "Niega el cobro doble" in pregunta
        assert "para revisarlo, no para radicarlo" in pregunta

    def test_si_dice_que_no_no_baja_nada(self, tmp_path):
        r = _correr(_guion(_NO_LISTO + "\ncontestar = false; imprimirDictamen();"), tmp_path)
        assert not [p for p in r["pedidos"] if "dictamen.pdf" in p]
        assert r["avisos"] == []

    def test_si_dice_que_si_baja_y_no_lo_llama_radicable(self, tmp_path):
        r = _correr(_guion(_NO_LISTO + "\ncontestar = true; await imprimirDictamen();"), tmp_path)
        assert [p for p in r["pedidos"] if p.endswith("/glosas/7936/dictamen.pdf")]
        titulo, detalle, tipo = r["avisos"][-1]
        assert (titulo, tipo) == ("PDF descargado", "warning")
        assert "NO LISTO PARA RADICAR" in detalle
        assert "radicable descargada" not in detalle


class TestConUnEscritoListoTodoSigueIgual:
    def test_no_pregunta_y_avisa_como_siempre(self, tmp_path):
        r = _correr(_guion(_LISTO + "\nawait imprimirDictamen();"), tmp_path)
        assert r["preguntas"] == []
        assert r["avisos"][-1] == ["PDF listo", "Respuesta radicable descargada", "success"]

    def test_desde_mis_glosas_tambien_como_siempre(self, tmp_path):
        """`descargarPdfRespuesta(id)` sin opciones es la de «Mis glosas»."""
        r = _correr(_guion("await descargarPdfRespuesta(10);"), tmp_path)
        assert r["avisos"][-1] == ["PDF listo", "Respuesta radicable descargada", "success"]


class TestCopiarTexto:
    @pytest.mark.parametrize(
        ("resultado", "aviso"),
        [
            (_NO_LISTO, ("Copiado, pero NO LISTO", "warning")),
            (_LISTO, ("Copiado", "success")),
        ],
    )
    def test_copia_y_el_aviso_dice_si_esta_listo(self, tmp_path, resultado, aviso):
        r = _correr(_guion(resultado + "\nawait copiarDictamen({target: null});"), tmp_path)
        assert r["copiado"] == ["ESE HUS NO ACEPTA LA GLOSA."]
        titulo, detalle, tipo = r["avisos"][-1]
        assert (titulo, tipo) == aviso
        if tipo == "warning":
            assert "antes de pegarlo en el portal" in detalle
