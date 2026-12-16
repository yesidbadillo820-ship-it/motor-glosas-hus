"""La herramienta que mide la bandeja (`tools/medir_bandeja.py`, P-246 del 23-11-2026).

Yesid autorizó medir la bandeja con la base real («tienes luz verde para empezar y
analisar y corregir todo»), siempre sobre una COPIA. Lo que se cuida aquí, con bases
inventadas:
- con `--copiar-de`, la base «viva» queda igual byte por byte, y la copia se borra al
  final, porque tiene datos de pacientes;
- no mide la base que usa el motor, ni guarda nada dentro del repositorio;
- el resultado trae los tiempos y el plan de la consulta con y sin el índice, y ningún
  dato de paciente.

Cada caso corre la herramienta en su propio proceso, como en el PC, para que la base a la
que apunta el motor no se mezcle con la de las demás pruebas.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HERRAMIENTA = RAIZ / "tools" / "medir_bandeja.py"


def _correr(*args: str, base_del_motor: Path) -> subprocess.CompletedProcess:
    entorno = {**os.environ, "DATABASE_URL": f"sqlite:///{base_del_motor.as_posix()}"}
    return subprocess.run(
        [sys.executable, str(HERRAMIENTA), *args, "--repeticiones", "1"],
        cwd=RAIZ,
        env=entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
    )


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def inventada(tmp_path_factory):
    """Una base con 120 glosas inventadas y su medición."""
    carpeta = tmp_path_factory.mktemp("inventada")
    r = _correr(
        "--glosas", "120", "--carpeta", str(carpeta), base_del_motor=carpeta / "otra.db"
    )  # fmt: skip
    assert r.returncode == 0, r.stderr[-2000:]
    (base,) = carpeta.glob("bandeja_inventada_*.db")
    (salida,) = carpeta.glob("medicion_bandeja_*.json")
    return {"base": base, "salida": salida, "texto": r.stdout}


def test_mide_el_motor_y_la_lista_sola_con_y_sin_el_indice(inventada):
    d = json.loads(inventada["salida"].read_text(encoding="utf-8"))
    assert d["glosas_en_la_base"] == 120
    assert set(d["consultas"]) == {
        "resumen",
        "lista, página 1",
        "lista con q=HUS",
        "lista, página 20",
    }
    for c in d["consultas"].values():
        assert c["mediana_ms"] > 0 and c["en_frio_ms"] > 0
    for c in d["lista_sola"].values():
        assert any("TEMP B-TREE" in p for p in c["sin_indice"]["plan"]), c
        assert any("ix_glosa_orden_bandeja" in p for p in c["con_indice"]["plan"]), c
    assert "El plan de la lista, con el índice" in inventada["texto"]


def test_mide_tambien_el_tablero_la_busqueda_y_las_filas(inventada):
    """4.2 de la auditoría de Yesid: «filas, tiempos de bandeja, dashboard y búsqueda»."""
    d = json.loads(inventada["salida"].read_text(encoding="utf-8"))
    assert set(d["tablero_y_busqueda"]) == {
        "Inicio: cifras del mes",
        "tablero en vivo",
        "historial, 200 glosas",
        "búsqueda en todas, q=HUS",
    }
    for nombre, c in d["tablero_y_busqueda"].items():
        assert c["estado"] == 200, (nombre, c)
        assert c["mediana_ms"] > 0 and c["en_frio_ms"] > 0
    assert d["filas"]["historial"] == 120
    assert d["filas"]["usuarios"] == 7, "la coordinación y los seis gestores inventados"
    assert list(d["filas"].values()) == sorted(d["filas"].values(), reverse=True)
    assert "El tablero y la búsqueda" in inventada["texto"]
    assert "Las tablas con más filas" in inventada["texto"]


def test_no_trae_ningun_dato_de_paciente(inventada):
    """Las glosas inventadas dicen «PACIENTE DE PRUEBA»: si eso sale, saldría un nombre
    de verdad con la copia real."""
    assert "PACIENTE" not in inventada["salida"].read_text(encoding="utf-8")
    assert "PACIENTE" not in inventada["texto"]


def test_con_copiar_de_la_base_viva_queda_igual_y_la_copia_se_borra(inventada, tmp_path):
    viva = inventada["base"]
    antes = _huella(viva)
    r = _correr(
        "--copiar-de", str(viva), "--carpeta", str(tmp_path / "medicion"), base_del_motor=viva
    )  # fmt: skip
    assert r.returncode == 0, r.stderr[-2000:]
    assert _huella(viva) == antes, "la base viva cambió"
    assert "La copia se borró" in r.stdout
    quedaron = sorted(p.name for p in (tmp_path / "medicion").iterdir())
    assert len(quedaron) == 1 and quedaron[0].startswith("medicion_bandeja_"), quedaron
    d = json.loads((tmp_path / "medicion" / quedaron[0]).read_text(encoding="utf-8"))
    assert d["datos"] == "copia de la base real" and d["glosas_en_la_base"] == 120


def test_no_mide_la_base_que_usa_el_motor(inventada, tmp_path):
    viva = inventada["base"]
    r = _correr("--base", str(viva), "--carpeta", str(tmp_path), base_del_motor=viva)
    assert r.returncode == 2
    assert "es la base que usa el motor" in r.stderr
    assert list(tmp_path.iterdir()) == []


def test_no_guarda_nada_dentro_del_repositorio(tmp_path):
    carpeta = RAIZ / "data" / "medicion_de_prueba_que_no_debe_existir"
    r = _correr(
        "--glosas", "10", "--carpeta", str(carpeta), base_del_motor=tmp_path / "x.db"
    )  # fmt: skip
    assert r.returncode == 2
    assert "por fuera del repositorio" in r.stderr
    assert not carpeta.exists()
