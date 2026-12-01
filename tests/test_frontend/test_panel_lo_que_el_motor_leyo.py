"""El panel «Lo que el motor leyó» con el contrato confirmado y las cifras de la glosa.

MG-13 pieza 3a (26-10-2026). Decisión de Yesid: el archivo, el año y quién
confirmó el contrato se ven en la pantalla del auditor (no en el papel). Y el
panel muestra lo cobrado y lo pactado que escribe la propia entidad: en GL-6763
lo cobrado ($50.000) estaba por debajo de lo pactado ($80.000).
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


def _pintar(datos: dict) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        "var _c = {};"
        "var document = {getElementById: function(id){ return _c[id] = _c[id] || "
        "{innerHTML:'', style:{}}; }};"
        + "function fmtCOP(v){ return '$' + String(Math.round(v)).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }"
        + _funcion("escHtml")
        + _funcion("paFmtCOP")
        + _funcion("paPrevRow")
        + _funcion("paEtiquetasDelContrato")
        + _funcion("paRenderPreview")
        + f"paRenderPreview({json.dumps(datos)});"
        "console.log(JSON.stringify({detec: _c['pa-prev-detec'].innerHTML,"
        " contrato: (_c['pa-prev-contrato'] || {}).innerHTML || ''}));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


BASE = {"codigo": "", "valor_objetado": 50000, "valor_facturado": 0}


def test_muestra_el_contrato_confirmado_con_su_archivo_anio_y_quien():
    r = _pintar(
        {
            **BASE,
            "contrato": {
                "numero": "CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD",
                "tarifa": "LA PACTADA EN EL CONTRATO SUSCRITO ENTRE LAS PARTES",
                "confirmado_por_coordinacion": [
                    {
                        "rol": "contrato",
                        "nombre": "CONTRATO ASMED SALUD CONTRIBUTIVO.PDF",
                        "anio": 2020,
                        "confirmado_por": "coord@hus.gov.co",
                    },
                    {
                        "rol": "tarifario",
                        "nombre": "4618 <anexo>.xlsx",
                        "anio": 2019,
                        "confirmado_por": "coord@hus.gov.co",
                    },
                ],
            },
        }
    )
    c = r["contrato"]
    assert "CONTRATO ASMED SALUD CONTRIBUTIVO.PDF · 2020 · confirmado por coord@hus.gov.co" in c
    assert "Tarifario confirmado" in c and "&lt;anexo&gt;" in c
    assert "Tarifa pactada" in c


def test_sin_contrato_la_tarifa_no_se_llama_pactada():
    r = _pintar({**BASE, "contrato": {"numero": "SIN CONTRATO PACTADO", "tarifa": "SOAT PLENO"}})
    assert "Tarifa aplicada" in r["contrato"] and "Tarifa pactada" not in r["contrato"]


def test_el_contrato_terminado_no_se_llama_vigente():
    """01-12-2026: con la vigencia terminada, la fila decía «Contrato vigente: CONTRATO CON
    VIGENCIA TERMINADA…» y «Tarifa pactada: TARIFA NO DETERMINADA…»."""
    r = _pintar(
        {
            **BASE,
            "contrato": {
                "numero": "CONTRATO CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30).",
                "tarifa": "TARIFA NO DETERMINADA — sin la fecha del servicio no se puede afirmar.",
                "vigencia_terminada": True,
            },
        }
    )
    c = r["contrato"]
    assert "Contrato vigente" not in c and "Tarifa pactada" not in c
    assert "CONTRATO CON VIGENCIA TERMINADA" in c


def test_muestra_lo_cobrado_y_lo_pactado_de_la_glosa():
    r = _pintar(
        {
            **BASE,
            "cifras_de_la_entidad": {
                "cobrado": 50000,
                "pactado": 80000,
                "relacion": "MENOR",
                "se_contradice": True,
            },
        }
    )
    d = r["detec"]
    assert "Cobrado (según la glosa)" in d and "Pactado (según la glosa)" in d
    assert "no hay mayor valor cobrado" in d
