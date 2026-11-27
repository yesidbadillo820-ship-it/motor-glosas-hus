"""La prueba rápida corre lo que cubre el cambio, dice la hora y cabe en 3 minutos.

POR QUÉ EXISTE (D1 del plan del fin de semana, 27-11-2026). El gate entero tarda unos
18 minutos; mientras se trabaja hace falta algo que diga en menos de 3 si algo se rompió.
El plan lo pidió así: «un comando que corra en menos de 3 minutos lo que cubre el cambio
que se está haciendo: pruebas de tests/test_frontend/, de rutas y de los bots tocados».

`tools/prueba_rapida.py` (o el doble clic `tools/PRUEBA_RAPIDA.cmd`) corre dos cosas: la
lista fija de `tests/prueba_rapida.txt` y las pruebas que nombran lo que la rama cambió.

Si alguien cambia de nombre una prueba de la lista, esta prueba lo dice aquí, y no el
auditor con la ventana del PC en rojo.
"""

from __future__ import annotations

from pathlib import Path

from tools import prueba_rapida as pr

RAIZ = Path(__file__).resolve().parents[2]
CMD = RAIZ / "tools" / "PRUEBA_RAPIDA.cmd"


def test_la_lista_no_nombra_pruebas_que_no_existen():
    lista = pr.pruebas()
    assert len(lista) >= 10
    faltan = [p for p in lista if not (RAIZ / p).exists()]
    assert not faltan, f"tests/prueba_rapida.txt nombra pruebas que no existen: {faltan}"


def test_la_lista_trae_el_juego_dorado_las_guardias_las_rutas_y_los_robots():
    lista = pr.pruebas()
    assert "tests/test_golden_set.py" in lista, "sin el juego dorado no es la prueba rápida"
    assert "tests/test_calidad/" in lista, "las guardias del plan van siempre"
    assert "tests/test_frontend/test_el_portal_no_llama_rutas_que_no_existen.py" in lista
    assert "tests/test_tools/test_robots_no_confirmada.py" in lista


def test_los_comentarios_y_los_renglones_vacios_no_cuentan(tmp_path):
    lista = tmp_path / "lista.txt"
    lista.write_text("# titulo\n\ntests/a.py  # por qué\n   \ntests/b/\n", encoding="utf-8")
    assert pr.pruebas(lista) == ["tests/a.py", "tests/b/"]


TEXTOS = {
    "tests/test_tools/test_un_robot.py": "from tools import responder_glosas_simed as r",
    "tests/test_frontend/test_inicio.py": "js = leer('static/v2/v2-inicio.js')",
    "tests/test_api/test_arranque.py": "from app.main import app",
    "tests/test_api/test_otra_cosa.py": "def main(): pass  # nombra «main» y nada más",
    "tests/test_tools/test_cambiada.py": "def test_x(): pass",
}


def test_suma_las_pruebas_que_nombran_lo_que_cambio():
    cambiados = [
        "tests/test_tools/test_cambiada.py",
        "tools/responder_glosas_simed.py",
        "static/v2/v2-inicio.js",
        "app/main.py",
        "docs/algo.md",
    ]
    elegidas, fuera, de_todos = pr.pruebas_del_cambio(cambiados, TEXTOS)
    assert elegidas[0] == "tests/test_tools/test_cambiada.py", "primero la prueba que cambió"
    assert set(elegidas) == {
        "tests/test_tools/test_cambiada.py",
        "tests/test_tools/test_un_robot.py",
        "tests/test_frontend/test_inicio.py",
        "tests/test_api/test_arranque.py",
    }
    assert "tests/test_api/test_otra_cosa.py" not in elegidas, "«main» suelto sale en todo"
    assert fuera == 0 and de_todos == {}


def test_el_tope_deja_fuera_lo_que_no_cabe_y_lo_cuenta():
    textos = {f"tests/test_tools/test_{i:02d}.py": "import radiografia_errores" for i in range(9)}
    elegidas, fuera, _ = pr.pruebas_del_cambio(["tools/radiografia_errores.py"], textos, tope=5)
    assert len(elegidas) == 5 and fuera == 4


def test_el_archivo_de_todo_el_mundo_no_llena_el_cupo():
    """app/main.py lo nombran mil pruebas: no caben en 3 minutos, las corre el gate."""
    textos = {f"tests/test_api/test_{i:02d}.py": "from app.main import app" for i in range(30)}
    textos["tests/test_tools/test_robot.py"] = "import responder_glosas_dgh"
    elegidas, fuera, de_todos = pr.pruebas_del_cambio(
        ["app/main.py", "tools/responder_glosas_dgh.py"], textos, tope_por_archivo=25
    )
    assert elegidas == ["tests/test_tools/test_robot.py"]
    assert de_todos == {"app/main.py": 30} and fuera == 0


def test_en_la_copia_del_motor_no_se_corre_git():
    assert pr.es_la_copia_del_motor(Path(r"C:\motor-glosas\repo"))
    assert not pr.es_la_copia_del_motor(RAIZ)


def test_dice_la_hora_de_inicio_y_la_de_fin(monkeypatch, capsys):
    llamadas = []
    monkeypatch.setattr(pr, "archivos_cambiados", lambda: ["tools/prueba_rapida.py"])
    monkeypatch.setattr(pr.subprocess, "call", lambda c, **k: llamadas.append(c) or 0)
    assert pr.main() == 0
    salida = capsys.readouterr().out
    assert "Empezó:" in salida and "Terminó:" in salida and "VERDE" in salida
    assert "tests/test_golden_set.py" in llamadas[0], "corre la lista fija"
    assert "Cambió: 1 archivos" in salida


def test_sin_git_corre_la_lista_fija_y_lo_dice(monkeypatch, capsys):
    monkeypatch.setattr(pr, "archivos_cambiados", lambda: None)
    monkeypatch.setattr(pr.subprocess, "call", lambda *a, **k: 0)
    assert pr.main() == 0
    assert "Va solo la lista fija" in capsys.readouterr().out


def test_si_una_prueba_falla_dice_rojo(monkeypatch, capsys):
    monkeypatch.setattr(pr, "archivos_cambiados", lambda: [])
    monkeypatch.setattr(pr.subprocess, "call", lambda *a, **k: 1)
    assert pr.main() == 1
    assert "ROJO" in capsys.readouterr().out


def test_el_doble_clic_llama_al_programa_y_dice_sus_permisos():
    texto = CMD.read_bytes().decode("utf-8")
    assert r"tools\prueba_rapida.py" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto.lower(), "la ventana espera antes de cerrarse"
    assert 'cd /d "%~dp0\\.."' in texto, "se para en la carpeta del repositorio"
