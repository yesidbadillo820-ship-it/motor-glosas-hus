"""El grabador puede guardar el caso fuera del repositorio (26-10-2026).

En el PC de cartera, `C:\\motor-glosas\\repo` es la copia del motor: el
autodespliegue la deja igual a GitHub con `git reset --hard`, y ahí no se edita
nada. Por eso, si el grabador escribe en `tests/golden/casos_glosas.json` de
esa copia, el caso se pierde en la siguiente vuelta. Pasó con el GL-6763.

Con `--salida`, el caso queda en un archivo aparte, por ejemplo en Documentos,
ya sin el nombre del paciente. Ese archivo se sube al chat, y `--juntar` lo
pasa al juego dorado del repositorio, sin repetir lo que ya estaba.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import grabar_caso_real as g  # noqa: E402

PAPEL = (
    "EMPRESA SOCIAL DEL ESTADO\n"
    "Pág. 1 / 1\n"
    "EPS / PAGADOR: ASMET SALUD\n"
    "N/A $ 50.000 RE9901\n"
    "ESE HUS NO ACEPTA LA GLOSA APLICADA A LA RADIOGRAFIA DE CADERA.\n"
    "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA.\n"
)


@pytest.fixture
def repo_falso(tmp_path, monkeypatch):
    juego = tmp_path / "repo" / "casos_glosas.json"
    juego.parent.mkdir()
    juego.write_text(json.dumps({"papeles_reales": [{"id": "real_viejo"}]}), encoding="utf-8")
    monkeypatch.setattr(g, "JUEGO", juego)
    monkeypatch.setattr(g, "_texto_del_pdf", lambda pdf: PAPEL)
    pdf = tmp_path / "GL-6763.pdf"
    pdf.write_bytes(b"%PDF")
    return juego, pdf


def test_con_salida_no_toca_el_juego_del_repositorio(repo_falso, tmp_path):
    juego, pdf = repo_falso
    antes = juego.read_text(encoding="utf-8")
    salida = tmp_path / "Documentos" / "caso_GL-6763.json"
    assert g.grabar(pdf, salida=salida) == 1
    assert juego.read_text(encoding="utf-8") == antes
    (caso,) = json.loads(salida.read_text(encoding="utf-8"))["papeles_reales"]
    assert caso["eps"] == "ASMET SALUD" and caso["fuente"] == "GL-6763.pdf"


def test_juntar_pasa_el_caso_al_juego_sin_repetir(repo_falso, tmp_path):
    juego, pdf = repo_falso
    salida = tmp_path / "caso.json"
    g.grabar(pdf, salida=salida)
    assert g.juntar(salida) == 1
    assert g.juntar(salida) == 0
    ids = [c["id"] for c in json.loads(juego.read_text(encoding="utf-8"))["papeles_reales"]]
    assert ids[0] == "real_viejo" and len(ids) == 2


def test_el_caso_que_ya_esta_en_el_repositorio_no_se_vuelve_a_sacar(repo_falso, tmp_path):
    juego, pdf = repo_falso
    g.grabar(pdf)
    salida = tmp_path / "caso.json"
    assert g.grabar(pdf, salida=salida) == 0


def test_la_linea_de_comandos_acepta_salida_y_juntar(repo_falso, tmp_path, monkeypatch, capsys):
    juego, pdf = repo_falso
    salida = tmp_path / "caso.json"
    monkeypatch.setattr(sys, "argv", ["grabar", str(pdf), "--salida", str(salida)])
    g.main()
    assert salida.exists()
    monkeypatch.setattr(sys, "argv", ["grabar", "--juntar", str(salida)])
    g.main()
    assert "1 escrito(s) nuevo(s)" in capsys.readouterr().out
