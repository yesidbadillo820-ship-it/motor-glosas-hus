"""Objeciones DGH: la pantalla lista los renglones por aclarar (19-11-2026, PN-59).

Yesid, sobre P-111, escogió «Aclararlos antes de subir»: «El archivo no se sube
hasta aclararlos con la entidad; la pantalla los lista para eso».

- La lista dice factura, glosa, servicio y valor de cada renglón negativo o en
  cero, escapado.
- Los botones del archivo para DGH y del ZIP salen apagados hasta marcar «Ya
  los aclaré con la entidad»; el respaldo (CRUCE) siempre se puede bajar.
- Marcada la casilla, la descarga lo dice al motor (`?aclarado=1`).
- Cada archivo nuevo se aclara otra vez.

El freno del motor: `tests/test_api/test_objeciones_negativas_se_aclaran_antes.py`.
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
    "var OBJ = { resultado: null, entidades: [], aclarado: false };\n"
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


def _pintado(resultado: dict, aclarado: bool = False) -> str:
    return _correr(
        f"OBJ.aclarado = {json.dumps(aclarado)};\n"
        f"objPintar({json.dumps(resultado)});\n"
        "process.stdout.write(JSON.stringify(_caja.innerHTML));"
    )


class TestLaLista:
    def test_dice_cada_renglon_escapado_y_trae_la_casilla(self):
        html = _pintado(_resultado())
        assert '<div class="obj-por-aclarar" role="alert">' in html
        assert (
            "<b>Por aclarar con la entidad (1):</b> un renglón con valor negativo o en cero."
            in html
        )
        assert "<td>HUS0000548556</td><td>CO0601</td><td>&lt;b&gt;FMQ0113&lt;/b&gt;</td>" in html
        assert "$ -5800" in html
        assert 'id="obj-aclarado" onchange="objMarcarAclarado(this.checked)"' in html
        assert "Ya los aclaré con la entidad: van así" in html

    def test_sin_renglones_por_aclarar_no_aparece(self):
        html = _pintado(_resultado(por_aclarar=[]))
        assert "obj-por-aclarar" not in html
        assert "disabled" not in html


class TestLosBotones:
    def test_el_archivo_para_dgh_y_el_zip_salen_apagados(self):
        html = _pintado(_resultado())
        assert html.count('data-necesita-aclarar="1" disabled') == 2
        assert "objDescargar(this,'objeciones.xlsx')" in html
        i = html.index("objDescargar(this,'cruce.xlsx')")
        assert "disabled" not in html[html.rfind("<button", 0, i) : i]

    def test_aclarado_salen_encendidos_y_la_casilla_marcada(self):
        html = _pintado(_resultado(), aclarado=True)
        assert "disabled" not in html
        assert 'onchange="objMarcarAclarado(this.checked)" checked>' in html


class TestLaDescarga:
    def test_lleva_el_aclarado_salvo_el_respaldo(self):
        descargar = _funcion("objDescargar")
        assert "(OBJ.aclarado && cual !== 'cruce.xlsx' ? '?aclarado=1' : '')" in descargar

    def test_la_casilla_enciende_y_apaga_los_dos_botones(self):
        marcar = _funcion("objMarcarAclarado")
        assert "OBJ.aclarado = !!si;" in marcar
        assert "document.querySelectorAll('[data-necesita-aclarar]')" in marcar

    def test_cada_archivo_nuevo_se_aclara_otra_vez(self):
        assert "OBJ.resultado = d;\n    OBJ.aclarado = false;" in HTML
