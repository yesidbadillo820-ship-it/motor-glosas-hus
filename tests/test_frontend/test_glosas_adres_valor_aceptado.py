"""El valor aceptado de Glosas ADRES se lee como se escriben los pesos en Colombia.

13-11-2026, paquete ADRES 31112, factura HUS466438: el gestor escribió
«138.829» —con el punto de miles— en la casilla del valor aceptado. La casilla
era numérica y se leía con `parseFloat`, así que se guardaron $138,83 y la
carta salió «POR VALOR $139». Con «1.200.000» era peor: el campo numérico del
navegador no lo deja pasar y se guardaba en cero.

Se corre la `gaValorAceptado` DE VERDAD, sacada del HTML, con Node.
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


def _html() -> str:
    if not INDEX.exists():  # pragma: no cover
        pytest.skip("static/index.html no está en este entorno")
    return INDEX.read_text(encoding="utf-8", errors="ignore")


def _fuente_de(nombre: str, texto: str) -> str:
    """La función tal como está en index.html, con su `async` si lo tiene."""
    m = re.search(r"(?:async\s+)?function " + nombre + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no existe la función {nombre} en index.html"
    fin = re.search(r"\n\}\n", texto[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return texto[m.start() : m.end() + fin.end()]


ESCENARIO = """
var GA_DATOS = {glosas: [{id: 7, valor_glosado: 2000000, valor_aceptado: 0}]};
var CAMPOS = {'ga-val-7': {value: ''}};
var document = {getElementById: function(id){ return CAMPOS[id] || null; }};
var AVISOS = [], ENVIADOS = [];
function toast(titulo, msg, tipo){ AVISOS.push({titulo: titulo, msg: msg, tipo: tipo}); }
function authH(){ return {}; }
function fmtCOP(n){ return '$' + n; }
function gaBuscar(){}
function _respuestaSinExplicacion(s){ return 'HTTP ' + s; }
async function fetch(url, op){
  ENVIADOS.push(JSON.parse(op.body));
  return {ok: true, json: async function(){ return {}; }};
}
"""


def _escribir(escritos: list[str]) -> list[dict]:
    """Lo que la página manda al servidor (o el aviso) por cada cifra escrita."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    texto = _html()
    funciones = "\n".join(
        _fuente_de(n, texto)
        for n in (
            "paLeerPesos",
            "paPesosParaElCampo",
            "gaGlosaDe",
            "gaMotivoDelError",
            "gaValorAceptado",
        )
    )
    guion = (
        ESCENARIO
        + funciones
        + """
(async function(){
  var salida = [];
  for (var escrito of %s){
    AVISOS = []; ENVIADOS = []; CAMPOS['ga-val-7'].value = escrito;
    await gaValorAceptado(7, escrito);
    salida.push({enviado: ENVIADOS[0] || null, avisos: AVISOS, campo: CAMPOS['ga-val-7'].value});
  }
  console.log(JSON.stringify(salida));
})();
"""
        % json.dumps(escritos, ensure_ascii=False)
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló al ejecutarse:\n{r.stderr[:600]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestLaCifraComoSeEscribeEnColombia:
    def test_el_punto_de_miles_son_pesos_no_centavos(self):
        """El caso real: «138.829» son $138.829, no $138,83."""
        (r,) = _escribir(["138.829"])
        assert r["enviado"] == {"valor_aceptado": 138829}

    def test_un_millon_con_puntos_ya_no_queda_en_cero(self):
        (r,) = _escribir(["1.200.000"])
        assert r["enviado"] == {"valor_aceptado": 1200000}

    def test_sin_puntos_y_con_signo_de_pesos(self):
        sin_puntos, con_signo = _escribir(["138829", "$ 138.829"])
        assert sin_puntos["enviado"] == {"valor_aceptado": 138829}
        assert con_signo["enviado"] == {"valor_aceptado": 138829}

    def test_los_centavos_con_coma(self):
        (r,) = _escribir(["85.000,50"])
        assert r["enviado"] == {"valor_aceptado": 85000.5}

    def test_vacia_es_cero(self):
        (r,) = _escribir([""])
        assert r["enviado"] == {"valor_aceptado": 0}

    def test_lo_que_no_se_deja_leer_no_se_guarda_y_se_avisa(self):
        """«12.5» puede ser doce mil quinientos o doce con cincuenta: no se adivina."""
        for r in _escribir(["12.5", "abc", "-5000"]):
            assert r["enviado"] is None
            assert r["avisos"][0]["tipo"] == "error"
            assert "No se entiende" in r["avisos"][0]["titulo"]
            assert r["campo"] == "0"  # vuelve a lo que estaba guardado

    def test_el_tope_de_lo_glosado_sigue_mandando(self):
        (r,) = _escribir(["2.500.000"])
        assert r["enviado"] is None
        assert "No se puede aceptar" in r["avisos"][0]["titulo"]


class TestLaCasilla:
    def test_es_de_texto_y_no_numerica(self):
        """El campo numérico del navegador es el que leía mal el punto de miles."""
        celda = _fuente_de("gaCeldaAceptado", _html())
        assert "'<input id=\"ga-val-'" in celda
        assert 'type="number"' not in celda
        assert 'inputmode="decimal"' in celda
        # Lo guardado se muestra en el mismo formato que se lee.
        assert "paPesosParaElCampo(valor)" in celda

    def test_ya_no_se_lee_con_parsefloat(self):
        codigo = re.sub(r"//[^\n]*", "", _fuente_de("gaValorAceptado", _html()))
        assert "parseFloat" not in codigo
        assert "paLeerPesos(" in codigo
