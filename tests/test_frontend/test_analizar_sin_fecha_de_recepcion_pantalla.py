"""La pantalla de «Analizar glosa» ya no exige la fecha de recepción (19-11-2026, PN-60).

Yesid: «quitar lo de las fechas mejor que no sea obligatorio colocarla en su
lugar como yo subo el excel ya deberia leer la fecha y traerla
automaticamente». Cambia PN-51, del mismo día:

- la guía vuelve a ofrecer «Seguir sin este dato» para las fechas y las pide
  una sola vez;
- la flecha, «Analizar con IA» y «Analizar todos» ya no frenan;
- el campo «F. Recepción» dice qué pasa si se deja vacío.

Lo que el motor hace con ella (la toma del libro y avisa en «Revise»):
`tests/test_api/test_la_fecha_de_recepcion_no_se_pide.py`.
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


def _que_falta(datos: dict, saltados: dict | None = None) -> list:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("paQueFalta")
        + f"process.stdout.write(JSON.stringify(paQueFalta({json.dumps(datos)}, "
        + f"{json.dumps(saltados or {})})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


_COMPLETA = {"eps": "COOSALUD", "factura": "HUS0000538275", "f_rad": "2026-09-01"}


class TestLaGuia:
    def test_sin_la_de_recepcion_la_pregunta_una_vez(self):
        assert "fechas" in _que_falta(_COMPLETA)

    def test_si_se_salta_no_la_vuelve_a_pedir(self):
        assert "fechas" not in _que_falta(_COMPLETA, {"fechas": True})

    def test_con_las_dos_no_la_pide(self):
        assert "fechas" not in _que_falta({**_COMPLETA, "f_rec": "2026-10-03"})

    def test_las_fechas_se_pueden_saltar(self):
        control = _funcion("paGuiaControl")
        assert "if(p.opcional){" in control
        assert "p.tipo !== 'fechas'" not in control

    def test_la_ayuda_dice_que_el_motor_la_toma_del_libro(self):
        pasos = _funcion("paGuiaPasos")
        assert "el motor la toma del libro de recepción de esa factura" in pasos
        assert "La de recepción hace falta" not in HTML

    def test_continuar_sin_la_de_recepcion_sigue(self):
        responder = _funcion("paGuiaResponder")
        i = responder.index("else if(p.tipo === 'fechas'){")
        tramo = responder[i : responder.index("d.f_rad = v.rad", i)]
        assert "return;" not in tramo


class TestYaNoFrena:
    def test_el_freno_de_pn51_no_quedo_en_ningun_lado(self):
        for viejo in ("paFaltaLaRecepcion", "PA_SIN_RECEPCION", "falta la fecha de recepción"):
            assert viejo not in HTML, viejo

    def test_el_campo_dice_que_pasa_si_queda_vacio(self):
        assert (
            '<input type="date" id="f-rec" onchange="paPintarPastillas()" title="Si la deja '
            'vacía, el motor la toma del libro de recepción de esa factura (PN-60)."/>'
        ) in HTML
