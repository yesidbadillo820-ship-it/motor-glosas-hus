"""«📋 Respuesta de DGH» en la pantalla, y «Refinar» fuera (01-12-2026).

Yesid: «colocaque reescribir ditamen con soporte de DGH o algo asi no crees? y quita
refinar mejor». El botón está donde estaba «Refinar»: en cada concepto del lote, en el
resultado, en la tarjeta del dictamen ya generado y en la ventana de Historial. Sube el
trámite de DGH a `/glosas/{id}/respuesta-dgh`, primero como ensayo, y solo «Guardar»
cambia algo.

Las funciones se corren con Node, sacadas tal cual de `static/index.html`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")


def _funcion(nombre: str) -> str:
    i = HTML.index(nombre)
    prof, k = 0, HTML.index("{", i)
    while k < len(HTML):
        if HTML[k] == "{":
            prof += 1
        elif HTML[k] == "}":
            prof -= 1
            if prof == 0:
                break
        k += 1
    return HTML[i : k + 1]


def _correr(js: str) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


class TestDondeEstaElBoton:
    def test_en_los_cuatro_lugares_de_refinar(self):
        assert (
            'data-pa-accion="abrir-respuesta-dgh" data-pa-dato="\'+r.glosa_id+\'" '
            "data-pa-dato2=\"lote-'+j+'\"" in _funcion("async function procesarConceptosSecuencial")
        )
        assert (
            'data-pa-accion="abrir-respuesta-dgh" data-pa-dato="\'+_idDeLaGlosa+\'" '
            "data-pa-dato2=\"inline-'+_idDeLaGlosa+'\"" in _funcion("function renderResult(")
        )
        assert (
            'data-pa-accion="abrir-respuesta-dgh" data-pa-dato="\' + g.id + \'" data-pa-dato2="previo"'
            in HTML
        )
        assert "abrirRespuestaDGH(CURRENT_GLOSA_ID,'modal')" in HTML

    def test_ningun_boton_abre_refinar(self):
        """Los paneles de «Refinar» siguen en el archivo, pero nada los abre: ningún
        botón llama a lo que los abre ni a lo que refina."""
        abridores = re.findall(
            r"onclick=\\?[\"']\s*(toggleRefinarPanel|toggleRefinarInline|"
            r"refinarDictamenPrevio|aplicarRefinarLote)\(",
            HTML,
        )
        assert abridores == [], abridores
        for llamada in (
            'onclick="toggleRefinarPanel()"',
            'onclick="toggleRefinarInline(this)"',
            "refinarDictamenPrevio(' + g.id + ')",
            "aplicarRefinarLote('+r.glosa_id+','+j+')",
        ):
            assert llamada not in HTML, llamada

    def test_va_a_la_ruta_con_ensayo_primero(self):
        enviar = _funcion("async function _respuestaDGHEnviar(")
        assert "'/respuesta-dgh'" in enviar
        assert "fd.append('aplicar', aplicar ? 'true' : 'false')" in enviar
        abrir = _funcion("function abrirRespuestaDGH(")
        assert "_respuestaDGHEnviar(glosaId, clave, archivo, false)" in abrir
        assert "_respuestaDGHEnviar(p.glosaId, clave, p.archivo, true)" in _funcion(
            "function _respuestaDGHGuardar("
        )


PINTAR = (
    _funcion("function escHtml(v)")
    + "function fmtCOP(v){return '$ ' + String(Math.round(v||0)).replace(/\\B(?=(\\d{3})+(?!\\d))/g,'.');}"
    + _funcion("function pintarRespuestaDGH(")
)

ENSAYO = {
    "factura": "HUS0000990088",
    "aplicado": False,
    "tramites": ["197001"],
    "se_pegan": 1,
    "renglones": [
        {
            "codigo": "CL0801",
            "valor_objetado": 90728,
            "servicio": "HEMOGLOBINA <b>GLICOSILADA</b>",
            "que_hace": "pega",
            "despues": "LISTO",
            "motivos_despues": [],
        },
        {
            "codigo": "CL0101",
            "valor_objetado": 1315200,
            "servicio": "HABITACION",
            "que_hace": "no se toca",
            "motivo": "el trámite de DGH está «Registrado», no «Confirmado»",
        },
    ],
    "de_otras_facturas": [],
}


class TestLaCaja:
    def _pintar(self, d) -> str:
        return _correr(
            PINTAR + f"process.stdout.write(pintarRespuestaDGH({json.dumps(d)}, 'lote-0'));"
        )

    def test_el_ensayo_dice_que_pasa_en_cada_renglon_y_ofrece_guardar(self):
        html = self._pintar(ENSAYO)
        assert "Ensayo: todavía no se guardó nada." in html
        assert "Trámite N.º 197001" in html
        assert "Se pone la respuesta de la médica" in html and "LISTO" in html
        assert "No se toca: el trámite de DGH está «Registrado»" in html
        assert "$ 90.728" in html
        assert "Guardar en 1 renglón(es)" in html
        # El servicio llega de un Excel: se escapa.
        assert "<b>GLICOSILADA</b>" not in html

    def test_guardado_ya_no_ofrece_guardar(self):
        d = dict(ENSAYO, aplicado=True)
        html = self._pintar(d)
        assert "Guardado." in html and "Quedó con la respuesta de la médica" in html
        assert "Guardar en" not in html

    def test_sin_nada_que_pegar_no_ofrece_guardar(self):
        d = dict(ENSAYO, se_pegan=0, renglones=ENSAYO["renglones"][1:])
        assert "Guardar en" not in self._pintar(d)

    def test_avisa_los_renglones_que_el_tramite_no_trae(self):
        assert "no vienen en este trámite" not in self._pintar(ENSAYO)
        html = self._pintar(dict(ENSAYO, renglones_sin_tramite=2))
        assert "2 renglón(es) de la factura no vienen en este trámite" in html
