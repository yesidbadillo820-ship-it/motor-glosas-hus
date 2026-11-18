"""Las pantallas dicen cuándo el motor no alcanza el servidor (18-11-2026).

Ese día el PC del motor perdió la entrada a `\\\\Prime`. «Soportes» mostró «El
motor tuvo un error inesperado» y la ficha de la bandeja, el error crudo de
Windows. El motor ya contesta en claro
(`tests/test_api/test_el_motor_sin_el_servidor_de_archivos.py`); aquí se cuida
lo que pintan las dos pantallas, con sus funciones corridas en node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")

WINDOWS = "Windows contestó: El nombre de la cuenta destino es incorrecto."
ESCAPE = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
"""


def _funcion(fuente: str, nombre: str, sangria: str = "") -> str:
    i = fuente.index(f"{sangria}function {nombre}(")
    return fuente[i : fuente.index(f"\n{sangria}}}\n", i) + len(sangria) + 3]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaPantallaDeSoportes:
    def _texto(self, estado: dict) -> str:
        return _node(
            _funcion(INDEX, "sopSinServidorTexto")
            + f"process.stdout.write(JSON.stringify(sopSinServidorTexto({json.dumps(estado)})));"
        )

    def test_dice_que_no_lo_alcanza_y_lo_que_contesto_windows(self):
        texto = self._texto({"raiz_existe": False, "raiz_motivo": WINDOWS})
        assert texto.startswith("El motor no alcanza el servidor de soportes. " + WINDOWS)
        assert "Se puede seguir buscando con lo que el motor ya conocía" in texto
        assert "los archivos no se pueden abrir y los análisis salen sin leerlos" in texto
        assert texto.endswith("Avise a sistemas.")

    def test_sin_motivo_no_deja_un_hueco(self):
        texto = self._texto({"raiz_existe": False})
        assert texto.startswith("El motor no alcanza el servidor de soportes. Se puede seguir")
        assert "undefined" not in texto and "  " not in texto

    def test_sale_solo_cuando_no_lo_alcanza_y_va_escapado(self):
        estado = _funcion(INDEX, "cargarSoportesEstado")
        assert (
            "(!alcanza ? '<div class=\"sop-ancho\">' + _sopAviso('es-error', "
            "escHtml(sopSinServidorTexto(s))) + '</div>' : '')" in estado
        )

    def test_el_estado_ya_no_llega_como_error(self):
        """Lo que llega del motor trae `raiz_existe` y `raiz_motivo`; la pantalla
        ya sabía pintar «El motor no lo alcanza», pero el motor se caía antes."""
        estado = _funcion(INDEX, "cargarSoportesEstado")
        assert "var alcanza = !!s.raiz_existe;" in estado
        assert "'El motor lo alcanza' : 'El motor no lo alcanza'" in estado


class TestLasCarpetasQueNoSeDejaronLeer:
    """Si el servidor se cae a mitad del recorrido, el motor conserva lo que
    sabía de esas carpetas (antes lo borraba callado). La pantalla lo dice."""

    def _texto(self, n) -> str:
        return _node(
            _funcion(INDEX, "sopCarpetasSinLeerTexto")
            + f"process.stdout.write(JSON.stringify(sopCarpetasSinLeerTexto({json.dumps(n)})));"
        )

    def test_una_carpeta(self):
        assert self._texto(1) == (
            "En el último recorrido el servidor no dejó leer una carpeta. Lo que el motor ya "
            "sabía de ella se conservó; lo nuevo que haya ahí entra en el próximo recorrido."
        )

    def test_varias(self):
        texto = self._texto(37)
        assert "no dejó leer 37 carpetas." in texto and "sabía de ellas se conservó" in texto

    def test_sale_como_aviso_y_no_mientras_se_arma(self):
        estado = _funcion(INDEX, "cargarSoportesEstado")
        assert (
            "(!armando && s.carpetas_no_leidas ? '<div class=\"sop-ancho\">' + _sopAviso('', "
            "escHtml(sopCarpetasSinLeerTexto(s.carpetas_no_leidas))) + '</div>' : '')" in estado
        )


class TestLaFichaDeLaBandeja:
    def _aviso(self, datos) -> str:
        return _node(
            ESCAPE
            + _funcion(BANDEJA, "avisoSinServidorHtml", "  ")
            + f"process.stdout.write(JSON.stringify(avisoSinServidorHtml({json.dumps(datos)})));"
        )

    def test_el_aviso_sale_como_aviso_y_no_como_error(self):
        texto = (
            "El motor no alcanza el servidor de soportes en este momento. "
            + WINDOWS
            + " La lista sale de lo que el motor ya conocía; los archivos no se pueden abrir"
            " hasta que vuelva."
        )
        html = self._aviso({"soportes": [], "sin_servidor": texto})
        assert html == f'<div class="v2-estado v2-estado-aviso" role="status">{texto}</div>'

    @pytest.mark.parametrize("datos", [{"soportes": []}, {"sin_servidor": None}, {}, None])
    def test_con_el_servidor_bien_no_pinta_nada(self, datos):
        assert self._aviso(datos) == ""

    def test_lo_que_viene_del_motor_va_escapado(self):
        html = self._aviso({"sin_servidor": '<img src=x onerror="alert(1)">'})
        assert "<img" not in html and "&lt;img" in html

    def test_va_arriba_haya_o_no_soportes(self):
        cargar = _funcion(BANDEJA, "cargarSoportes", "  ")
        assert (
            "div.innerHTML = avisoSinServidorHtml(d) + '<p class=\"v2-tenue\">' + "
            "esc(d.motivo || 'No hay soportes.')" in cargar
        )
        assert "var html = avisoSinServidorHtml(d);" in cargar

    def test_usa_el_aviso_ambar_que_ya_tenia_la_pagina(self):
        css = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
        assert ".v2-estado-aviso {" in css
