"""La prueba rápida dice la hora, cabe en 3 minutos y no nombra pruebas que no existen.

POR QUÉ EXISTE (D1 del plan del fin de semana, 27-11-2026). El gate entero tarda unos
18 minutos; mientras se trabaja hace falta algo que diga en menos de 3 si algo se rompió.
La lista vive en `tests/prueba_rapida.txt` y la corre `tools/prueba_rapida.py` (o el doble
clic `tools/PRUEBA_RAPIDA.cmd`). Medida el 27-11-2026 en el contenedor de Claude Code
(4 núcleos): 1.013 pruebas en 1 min 54 s.

Si alguien cambia de nombre una prueba de la lista, esta prueba lo dice aquí, y no el
auditor con la ventana del PC en rojo.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CMD = RAIZ / "tools" / "PRUEBA_RAPIDA.cmd"


def _modulo():
    spec = importlib.util.spec_from_file_location(
        "prueba_rapida", RAIZ / "tools" / "prueba_rapida.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_la_lista_no_nombra_pruebas_que_no_existen():
    pr = _modulo()
    lista = pr.pruebas()
    assert len(lista) >= 10
    faltan = [p for p in lista if not (RAIZ / p).exists()]
    assert not faltan, f"tests/prueba_rapida.txt nombra pruebas que no existen: {faltan}"


def test_la_lista_trae_el_juego_dorado_y_las_guardias():
    lista = _modulo().pruebas()
    assert "tests/test_golden_set.py" in lista, "sin el juego dorado no es la prueba rápida"
    assert "tests/test_calidad/" in lista, "las guardias del plan van siempre"


def test_los_comentarios_y_los_renglones_vacios_no_cuentan(tmp_path):
    lista = tmp_path / "lista.txt"
    lista.write_text("# titulo\n\ntests/a.py  # por qué\n   \ntests/b/\n", encoding="utf-8")
    assert _modulo().pruebas(lista) == ["tests/a.py", "tests/b/"]


def test_dice_la_hora_de_inicio_y_la_de_fin(monkeypatch, capsys):
    pr = _modulo()
    monkeypatch.setattr(pr.subprocess, "call", lambda *a, **k: 0)
    assert pr.main() == 0
    salida = capsys.readouterr().out
    assert "Empezó:" in salida and "Terminó:" in salida and "VERDE" in salida


def test_si_una_prueba_falla_dice_rojo(monkeypatch, capsys):
    pr = _modulo()
    monkeypatch.setattr(pr.subprocess, "call", lambda *a, **k: 1)
    assert pr.main() == 1
    assert "ROJO" in capsys.readouterr().out


def test_el_doble_clic_llama_al_programa_y_dice_sus_permisos():
    texto = CMD.read_bytes().decode("utf-8")
    assert r"tools\prueba_rapida.py" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto.lower(), "la ventana espera antes de cerrarse"
    assert 'cd /d "%~dp0\\.."' in texto, "se para en la carpeta del repositorio"
