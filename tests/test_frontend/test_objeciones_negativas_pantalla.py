"""Objeciones DGH: la pantalla lista los renglones por aclarar (19-11-2026, PN-59).

Yesid, sobre P-111, escogió «Aclararlos antes de subir»: «El archivo no se sube
hasta aclararlos con la entidad; la pantalla los lista para eso». Hasta el
09-12-2026 los botones del archivo para DGH y del ZIP salían apagados mientras
no se marcara «Ya los aclaré con la entidad». Ese día, con un lote de SALUD
TOTAL que traía 5 renglones en $0, Yesid pidió: «quitale la prohibicion y que
si se pueda descargar ese archivo» (DGH-20).

- La lista sigue: factura, glosa, servicio y valor de cada renglón negativo o
  en cero, escapado, y dice que el archivo los lleva tal cual y se baja igual.
- Ya no hay casilla, y los tres botones salen siempre encendidos.
- La descarga ya no le manda nada de eso al motor.

El motor: `tests/test_api/test_objeciones_negativas_no_frenan_la_descarga.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


_BASE = (
    "var OBJ = { resultado: null, entidades: [] };\n"
    "var _caja = {innerHTML: ''};\n"
    "var document = {getElementById: function(){ return _caja; }};\n"
    "function fmtCOP(v){ return '$ ' + String(Math.round(Number(v)||0)); }\n"
    "var OBJ_COLOR = {'ALTA':'g','MEDIA':'a','BAJA':'r','SIN CRUCE':'r'};\n"
)


def _correr(cuerpo: str) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _BASE
        + "".join(
            _funcion(n)
            for n in (
                "objEsc",
                "objChip",
                "objLoQueFaltaDelServicio",
                "objPorAclarar",
                "objPintar",
            )
        )
        + cuerpo
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _resultado(**campos) -> dict:
    base = {
        "entidad": "FAMISANAR",
        "fecha": "2026-09-04",
        "objeciones": 3,
        "facturas": 1,
        "valor_total": 0,
        "confianza": {"ALTA": 3},
        "reglas_ok": True,
        "fallas_reglas": [],
        "avisos": [],
        "revisar": [],
        "por_factura": [],
        "por_aclarar": [
            {
                "factura": "HUS0000548556",
                "codigo_glosa": "CO0601",
                "servicio": "<b>FMQ0113</b>",
                "valor": -5800,
            }
        ],
        "nombre_objeciones": "OBJECIONES_FAMISANAR_04092026.xlsx",
        "nombre_cruce": "CRUCE_FAMISANAR_04092026.xlsx",
    }
    base.update(campos)
    return base


def _pintado(resultado: dict) -> str:
    return _correr(
        f"objPintar({json.dumps(resultado)});\n"
        "process.stdout.write(JSON.stringify(_caja.innerHTML));"
    )


class TestLaLista:
    def test_dice_cada_renglon_escapado_y_que_se_baja_igual(self):
        html = _pintado(_resultado())
        assert '<div class="obj-por-aclarar" role="alert">' in html
        assert (
            "<b>Por aclarar con la entidad (1):</b> un renglón con valor negativo o en cero. "
            "El archivo lo lleva tal cual, con su valor, y se baja igual. "
            "Si la entidad lo corrige, arme el archivo otra vez con el corregido." in html
        )
        assert "<td>HUS0000548556</td><td>CO0601</td><td>&lt;b&gt;FMQ0113&lt;/b&gt;</td>" in html
        assert "$ -5800" in html

    def test_con_varios_habla_en_plural(self):
        otro = {"factura": "HUS0000581273", "codigo_glosa": "TA0601", "servicio": "", "valor": 0}
        html = _pintado(_resultado(por_aclarar=[otro] * 5))
        assert (
            "<b>Por aclarar con la entidad (5):</b> renglones con valor negativo o en cero. "
            "El archivo los lleva tal cual, con su valor, y se baja igual. "
            "Si la entidad los corrige, arme el archivo otra vez con el corregido." in html
        )

    def test_el_valor_que_no_es_numero_va_con_su_texto(self):
        """09-12-2026 (P-266, G-73): también va, con su texto tal cual y escapado."""
        texto = {
            "factura": "HUS0000581274",
            "codigo_glosa": "TA0201",
            "servicio": "",
            "valor": None,
            "valor_texto": "<abc>",
        }
        html = _pintado(_resultado(por_aclarar=[texto]))
        assert (
            "<b>Por aclarar con la entidad (1):</b> un renglón con valor negativo, en cero o "
            "que no es un número. El archivo lo lleva tal cual" in html
        )
        assert "&lt;abc&gt; (no es un número)" in html and "NaN" not in html

    def test_ya_no_trae_la_casilla(self):
        html = _pintado(_resultado())
        assert "obj-aclarado" not in html
        assert "Ya los aclaré" not in html
        assert "checkbox" not in html

    def test_sin_renglones_por_aclarar_no_aparece(self):
        html = _pintado(_resultado(por_aclarar=[]))
        assert "obj-por-aclarar" not in html
        assert "disabled" not in html


class TestLosBotones:
    def test_los_tres_salen_encendidos_aunque_haya_renglones_por_aclarar(self):
        html = _pintado(_resultado())
        for cual in ("objeciones.xlsx", "cruce.xlsx", "paquete.zip"):
            i = html.index(f"objDescargar(this,'{cual}')")
            boton = html[html.rfind("<button", 0, i) : i]
            assert "disabled" not in boton, cual
        assert "data-necesita-aclarar" not in html


class TestLaDescarga:
    def test_ya_no_le_manda_el_aclarado_al_motor(self):
        descargar = _funcion("objDescargar")
        assert "aclarado" not in descargar
        assert (
            "var url = '/objeciones-dgh/' + encodeURIComponent(OBJ.resultado.id) + '/' + cual;"
            in descargar
        )

    def test_no_queda_rastro_de_la_casilla_en_la_pagina(self):
        assert "function objMarcarAclarado(" not in HTML
        assert "OBJ.aclarado" not in HTML
        assert "data-necesita-aclarar" not in HTML
        assert ".obj-aclarado{" not in HTML
