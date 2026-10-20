"""«📜 Versiones → Restaurar esta versión» en pantalla (sexta revisión, 20-10-2026).

Desde la sexta revisión, el servidor no restaura una versión cuyo escrito dice
otra plata que la glosa hoy: contesta 409 con el porqué (las dos platas y que
para cambiar la plata se use «Re-analizar»). Ver
tests/test_api/test_restaurar_version_no_cambia_la_plata.py.

En pantalla, `restaurarVersion` (static/index.html):
- antes de restaurar avisa que solo cambia el texto del escrito, no la plata
  (antes solo preguntaba «¿Restaurar esta versión como la actual?»);
- con el 409 muestra el mensaje del servidor entero, como «No se restauró» y
  no como un error, y por más tiempo, porque es largo; no recarga la lista ni
  cierra nada, porque no cambió nada.

Estas pruebas EJECUTAN con Node la función real de la página contra un
servidor simulado.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

DETALLE = (
    "No se restauró: esa versión del escrito dice RE9901: no acepta la glosa ($0 "
    "aceptados), y la glosa hoy está en RE9702, con $804.000 aceptados de $804.000 "
    "objetados (estado ACEPTADA). Restaurarla dejaría un escrito que dice otra plata que la base y el "
    "Excel del DGH. Restaurar solo cambia el texto, no la plata: para cambiar la plata "
    "use «Re-analizar» con el modo que corresponda. No se cambió nada."
)


def _fuente(nombre: str) -> str:
    if not INDEX.exists():  # pragma: no cover
        pytest.skip("static/index.html no está en este entorno")
    texto = INDEX.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"async function " + nombre + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no existe la función {nombre} en index.html"
    fin = texto.index("\n}\n", m.end())
    return texto[m.start() : fin + 3]


def _correr(tmp_path: Path, respuesta_js: str) -> dict:
    """Corre la `restaurarVersion` REAL con un fetch que devuelve `respuesta_js`."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado")
    js = (
        "var _toasts = [], _confirmados = [], _recargas = 0, _llamadas = 0;"
        "function toast(t, m, tipo, op){ _toasts.push({t: t, m: m, tipo: tipo, op: op || null}); }"
        "function confirm(msg){ _confirmados.push(msg); return true; }"
        "function authH(){ return {}; }"
        "var histPage = 1;"
        "function loadHist(){ _recargas++; } function cerrarModal(){ _recargas++; }"
        "async function fetch(url, op){ _llamadas++; return "
        + respuesta_js
        + "; }\n"
        + _fuente("restaurarVersion")
        + "\n(async function(){ await restaurarVersion(1, 2);"
        " console.log(JSON.stringify({toasts: _toasts, confirmados: _confirmados,"
        " recargas: _recargas, llamadas: _llamadas})); })();"
    )
    archivo = tmp_path / "restaurar.js"
    archivo.write_text(js, encoding="utf-8")
    salida = subprocess.run(
        ["node", str(archivo)], capture_output=True, text=True, timeout=60, check=False
    )
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def _respuesta(status: int, cuerpo: dict) -> str:
    return (
        "{ok: " + ("true" if 200 <= status < 300 else "false") + ", status: " + str(status) + ","
        " json: async function(){ return " + json.dumps(cuerpo, ensure_ascii=False) + "; }}"
    )


def test_con_plata_distinta_muestra_el_porque_del_servidor(tmp_path):
    r = _correr(tmp_path, _respuesta(409, {"detail": DETALLE}))
    assert r["llamadas"] == 1
    assert len(r["toasts"]) == 1
    aviso = r["toasts"][0]
    assert aviso["m"] == DETALLE, "el mensaje del servidor no se mostró entero"
    assert aviso["t"] == "No se restauró", "se mostraba como «Error»"
    assert aviso["tipo"] == "warning"
    assert (aviso["op"] or {}).get("duracion", 0) >= 20000, "un aviso tan largo no alcanza a leerse"
    assert r["recargas"] == 0, "no cambió nada: no hay que recargar ni cerrar"


def test_antes_de_restaurar_avisa_que_la_plata_no_cambia(tmp_path):
    r = _correr(tmp_path, _respuesta(200, {"message": "Dictamen restaurado"}))
    pregunta = r["confirmados"][0]
    assert "solo cambia el texto" in pregunta.lower()
    assert "valor aceptado" in pregunta.lower()
    assert r["toasts"][0]["t"] == "Restaurada"
    assert r["recargas"] == 2


def test_otro_error_sigue_siendo_error(tmp_path):
    r = _correr(tmp_path, _respuesta(404, {"detail": "Versión no encontrada"}))
    assert r["toasts"][0]["t"] == "Error"
    assert r["toasts"][0]["m"] == "Versión no encontrada"
