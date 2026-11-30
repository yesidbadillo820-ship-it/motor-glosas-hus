"""La pantalla espera al servidor en vez de dar el concepto por perdido.

05-10-2026, factura HUS0000549506 (FAMISANAR, 22 conceptos). «Analizar todos»
entregó 2. El autodespliegue reinició el servidor en plena corrida: el concepto 3
se perdió a medias («El análisis no quedó registrado») y del 4 al 22 cada uno
falló en dos segundos con «Error desconocido» —el túnel contestaba con su página
de error, no el motor—. El lote siguió de largo y gastó los 20 conceptos.

Lo que aprobó Yesid («El lote aguanta el reinicio»), y lo que se prueba aquí
corriendo el JavaScript de verdad en node, con un reloj de mentiras:

  · si el servidor no contesta (caído, 502/503/504 o los 52x del túnel), el
    envío se reintenta cada 5 segundos, hasta 3 minutos, con el mismo número de
    análisis;
  · si el servidor se reinició con el concepto a medias, la espera lo dice
    (`relanzar`) y el concepto se repite una vez;
  · si a los 3 minutos no volvió, el lote se detiene: los que faltan quedan en
    la lista roja con el motivo, en vez de esperar 3 minutos cada uno;
  · el aviso dice lo que pasó, no «Error desconocido».
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"
HTML = INDEX.read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    """El código de una función de la página, contando llaves."""
    m = re.search(r"(?:async\s+)?function\s+" + re.escape(nombre) + r"\s*\(", HTML)
    assert m, f"no existe {nombre} en index.html"
    i = HTML.index("{", m.end())
    nivel, j, comilla = 0, i, None
    while j < len(HTML):
        c = HTML[j]
        if comilla:
            if c == "\\":
                j += 2
                continue
            if c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
        elif c == "{":
            nivel += 1
        elif c == "}":
            nivel -= 1
            if nivel == 0:
                return HTML[m.start() : j + 1]
        j += 1
    raise AssertionError(f"no cierra {nombre}")


def _variable(nombre: str) -> str:
    m = re.search(r"var\s+" + re.escape(nombre) + r"\s*=[^;]+;", HTML)
    assert m, nombre
    return m.group(0)


ARNES = r"""
var window = {};
var avisos = [];
function toast(t, m, k){ avisos.push([t, m, k]); }
function authH(){ return {}; }
var ahora = 0;
Date.now = function(){ return ahora; };
var setTimeout = function(fn, ms){ ahora += ms; Promise.resolve().then(fn); };
var guion = __GUION__;
var pedidos = 0;
async function fetch(url, opts){
  pedidos++;
  var r = guion.length ? guion.shift() : __SIEMPRE__;
  if(r === 'red') throw new TypeError('Failed to fetch');
  return {ok: r.status >= 200 && r.status < 300, status: r.status,
          json: async function(){ if(r.body === undefined) throw new SyntaxError('no es JSON'); return r.body; }};
}
__CODIGO__
(async function(){
  var r = await __LLAMADA__;
  var cuerpo = null;
  try{ cuerpo = await r.json(); }catch(e){ cuerpo = null; }
  console.log(JSON.stringify({ok: r.ok, status: r.status, relanzar: !!r.relanzar, cuerpo: cuerpo,
    avisos: avisos, pedidos: pedidos, noVolvio: !!window._servidorNoVolvio, ahora: ahora}));
})();
"""


def _correr(llamada: str, guion: list, siempre=None) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    codigo = "\n".join(
        [
            _variable("_ESPERA_DEL_SERVIDOR_MS"),
            _variable("_REINTENTO_DEL_SERVIDOR_MS"),
            _funcion("_servidorNoDisponible"),
            _funcion("_respuestaSinExplicacion"),
            _funcion("_enviarAnalisis"),
            _funcion("esperarResultadoAnalisis"),
        ]
    )
    js = (
        ARNES.replace("__CODIGO__", codigo)
        .replace("__GUION__", json.dumps(guion))
        .replace("__SIEMPRE__", json.dumps(siempre or {"status": 502}))
        .replace("__LLAMADA__", llamada)
    )
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


ACUSE = {"status": 202, "body": {"trace_id": "t", "estado": "en_curso"}}


class TestElEnvioEsperaAlServidor:
    def test_un_corte_y_un_502_no_pierden_el_concepto(self):
        r = _correr("_enviarAnalisis({})", ["red", {"status": 502}, ACUSE])
        assert r["ok"] and r["status"] == 202
        assert r["pedidos"] == 3
        assert [a[0] for a in r["avisos"]] == ["El servidor no contesta"], "un solo aviso"
        assert not r["noVolvio"]

    def test_a_los_tres_minutos_se_rinde_y_dice_por_que(self):
        r = _correr("_enviarAnalisis({})", [], siempre={"status": 502})
        assert not r["ok"]
        assert r["noVolvio"], "el lote se entera y se detiene"
        assert r["ahora"] >= 3 * 60 * 1000
        assert "no contestó en 3 minutos" in r["cuerpo"]["detail"]
        assert "502" in r["cuerpo"]["detail"]

    def test_los_errores_del_tunel_tambien_se_esperan(self):
        r = _correr("_enviarAnalisis({})", [{"status": 530}, {"status": 524}, ACUSE])
        assert r["ok"] and r["pedidos"] == 3

    def test_un_error_del_motor_no_se_reintenta(self):
        """Un 500 o un 422 es una respuesta del motor: se muestra, no se espera."""
        r = _correr("_enviarAnalisis({})", [{"status": 422, "body": {"detail": "falta la EPS"}}])
        assert not r["ok"] and r["status"] == 422 and r["pedidos"] == 1
        assert r["cuerpo"] == {"detail": "falta la EPS"}


class TestLaEsperaSabeSiElServidorSeReinicio:
    def test_caido_y_despues_no_existe_es_un_reinicio(self):
        r = _correr(
            "esperarResultadoAnalisis('t')",
            [
                {"status": 200, "body": {"estado": "en_curso"}},
                "red",
                {"status": 502},
                {"status": 404},
            ],
        )
        assert r["relanzar"] is True and r["status"] == 410
        assert "se reinició" in r["cuerpo"]["detail"]

    def test_sin_caida_el_404_sigue_siendo_no_quedo_registrado(self):
        r = _correr("esperarResultadoAnalisis('t')", [{"status": 404}] * 8)
        assert r["relanzar"] is False and r["status"] == 404
        assert "no quedó registrado" in r["cuerpo"]["detail"]

    def test_el_dictamen_listo_llega(self):
        r = _correr(
            "esperarResultadoAnalisis('t')",
            ["red", {"status": 200, "body": {"estado": "listo", "resultado": {"dictamen": "d"}}}],
        )
        assert r["ok"] and r["cuerpo"] == {"dictamen": "d"}


class TestElLote:
    def test_el_concepto_cortado_se_repite_una_sola_vez(self):
        cuerpo = _funcion("analizar")
        assert cuerpo.count("if(r.relanzar){") == 1
        bloque = cuerpo[cuerpo.index("if(r.relanzar){") :]
        bloque = bloque[: bloque.index("if(r.status===401)")]
        assert bloque.count("_enviarAnalisis(fd)") == 1, "una vez, no en bucle"

    def test_el_envio_pasa_por_la_espera(self):
        cuerpo = _funcion("analizar")
        assert "_enviarAnalisis(fd)" in cuerpo
        assert "fetch('/analizar/async'" not in cuerpo

    def test_ya_no_dice_error_desconocido(self):
        cuerpo = _funcion("analizar")
        assert "Error desconocido" not in cuerpo
        assert cuerpo.count("_respuestaSinExplicacion(") == 2

    def test_si_el_servidor_no_volvio_el_lote_se_detiene(self):
        lote = _funcion("procesarConceptosSecuencial")
        i = lote.index("if(window._servidorNoVolvio){")
        resto = lote[i : i + 600]
        assert "_anotarFalta(conceptos[k]" in resto
        assert "no se intentó: el servidor no volvió" in resto
        assert "break;" in resto


class TestCadaConceptoDelLoteImprimeElSuyo:
    """Auditoría visual del 05-10: los botones de cada concepto del lote usaban
    `lastResult` —el último concepto analizado—, así que imprimir o copiar en
    cualquier otro concepto entregaba el escrito del último."""

    def test_el_lote_guarda_el_resultado_entero_de_cada_concepto(self):
        lote = _funcion("procesarConceptosSecuencial")
        assert "completo: lastResult" in lote

    def test_cada_concepto_lleva_su_numero(self):
        assert "'<details data-lote-idx=\"' + j + '\" '" in _funcion("procesarConceptosSecuencial")

    def test_el_clic_pone_el_resultado_de_ese_concepto_antes_que_el_boton(self):
        lote = _funcion("procesarConceptosSecuencial")
        i = lote.index("_envolturaLote.addEventListener('click'")
        # 26-11-2026 (P-256): el oyente también pone la glosa del concepto
        # (`CURRENT_GLOSA_ID`), y el bloque ya no cabe en 400 caracteres.
        bloque = lote[i : i + 600]
        assert "closest('details[data-lote-idx]')" in bloque
        assert "lastResult = item.completo" in bloque
        assert "}, true);" in bloque, "en la fase de captura, antes del botón"

    def test_y_el_javascript_corre(self):
        """El clic en el segundo concepto deja como resultado el del segundo."""
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        js = r"""
        var lastResult = {dictamen: 'ULTIMO'};
        var window = {_lote_resultados: [{completo: {dictamen: 'PRIMERO'}}, {completo: {dictamen: 'SEGUNDO'}}]};
        var oyente = null;
        var area = {querySelector: function(){ return {addEventListener: function(t, f, c){ oyente = f; }}; }};
        var details = {getAttribute: function(){ return '1'; }};
        var boton = {closest: function(sel){ return sel === 'details[data-lote-idx]' ? details : null; }};
        __BLOQUE__
        oyente({target: boton});
        console.log(lastResult.dictamen);
        """
        lote = _funcion("procesarConceptosSecuencial")
        i = lote.index("var _envolturaLote")
        f = lote.index("}, true);", i) + len("}, true);\n    }")
        p = subprocess.run(
            ["node", "-e", js.replace("__BLOQUE__", lote[i:f])],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert p.returncode == 0, p.stderr
        assert p.stdout.strip() == "SEGUNDO"
