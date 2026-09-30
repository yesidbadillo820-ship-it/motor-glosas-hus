"""La herramienta que pasa un .md del repositorio a Word (30-09-2026).

Yesid pidió el plan del motor «ojalá en un Word». Lo que importa del Word es
que se lea como documento: sin asteriscos ni comillas invertidas sueltas, con
las tablas en tablas, y con un pie que diga de dónde salió y cuándo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Donde no esté python-docx (la verificación de un PC sin la suite), se salta.
pytest.importorskip("docx")

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import md_a_word  # noqa: E402

MD = """# El título

Un párrafo con **negrilla**, `código` y
una segunda línea del mismo párrafo.

## Una sección

- un punto
  - un subpunto con ~~**hecho**~~ adentro
1. **Correr `tools\\\\ALGO.cmd`** con doble clic

| # | Qué | Estado |
|---|---|---|
| 0.1 | **Una cosa** larga que ocupa más | Hecho |

> una cita
"""


def _textos(doc) -> list[str]:
    return [p.text for p in doc.paragraphs] + [
        c.text for t in doc.tables for r in t.rows for c in r.cells
    ]


def test_no_quedan_marcas_sin_convertir():
    doc = md_a_word.convertir(MD, "docs/EJEMPLO.md")
    for texto in _textos(doc):
        assert "**" not in texto and "`" not in texto and "~~" not in texto, texto


def test_titulos_listas_y_tabla():
    doc = md_a_word.convertir(MD, "docs/EJEMPLO.md")
    estilos = [p.style.name for p in doc.paragraphs if p.text]
    assert estilos[0] == "Title"
    assert "Heading 1" in estilos and "List Bullet 2" in estilos and "List Number" in estilos
    (tabla,) = doc.tables
    assert [c.text for c in tabla.rows[1].cells] == ["0.1", "Una cosa larga que ocupa más", "Hecho"]
    # La columna del texto largo es más ancha que la del número.
    assert tabla.columns[1].width > tabla.columns[0].width


def test_el_parrafo_junta_sus_lineas_y_respeta_el_formato():
    doc = md_a_word.convertir(MD, "docs/EJEMPLO.md")
    (p,) = [p for p in doc.paragraphs if p.text.startswith("Un párrafo")]
    assert p.text.endswith("una segunda línea del mismo párrafo.")
    assert any(r.bold and r.text == "negrilla" for r in p.runs)
    (sub,) = [p for p in doc.paragraphs if "subpunto" in p.text]
    assert any(r.text == "hecho" and r.bold and r.font.strike for r in sub.runs)


def test_el_pie_dice_de_donde_salio(tmp_path):
    md = tmp_path / "PLAN.md"
    md.write_text(MD, encoding="utf-8")
    salida = tmp_path / "PLAN.docx"
    assert md_a_word.main([str(md), "--salida", str(salida)]) == 0
    from docx import Document

    pie = Document(str(salida)).sections[0].footer.paragraphs[0].text
    assert "Generado desde" in pie and "PLAN.md" in pie


def test_sin_el_archivo_avisa(tmp_path, capsys):
    assert md_a_word.main([str(tmp_path / "no_existe.md")]) == 2
    assert "No encuentro" in capsys.readouterr().out
