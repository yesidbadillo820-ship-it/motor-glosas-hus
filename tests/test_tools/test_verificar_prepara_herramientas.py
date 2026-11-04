"""`scripts/verificar.sh` deja listas LibreOffice y extract-msg antes de la batería (G-41).

04-11-2026. Yesid: «Haz esta tarea aquí: “Hacer que verificar.sh prepare
LibreOffice y extract-msg”». En un contenedor nuevo faltaban (ese día
extract-msg; la noche del 09 al 10-10, LibreOffice a medias), y la batería
salía en ROJO por `test_este_entorno_tiene_las_herramientas` sin que el código
tuviera nada malo.

Aquí se corre el gate DE VERDAD, pero sobre un repositorio de mentiras armado en
una carpeta temporal:

* `tests/test_tools/_entorno.py` dice que falta lo que diga cada prueba;
* `scripts/preparar_entorno_pruebas.sh` solo anota que lo llamaron, y con qué
  Python;
* `ruff`, `id` y `sudo` son guiones, y `python3 -m pytest` contesta «pasó» sin
  correr nada: lo que se prueba es el paso nuevo del gate, no la batería.

No instala nada, no usa la red y tarda segundos.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
VERIFICAR = RAIZ / "scripts" / "verificar.sh"

# Si faltaran estas, el gate se pondría a instalarlas con pip, o sea a la red.
_DEPENDENCIAS = ("fastapi", "sqlalchemy", "pytest", "pdfplumber")

pytestmark = pytest.mark.skipif(
    os.name == "nt"
    or not shutil.which("bash")
    or not all(importlib.util.find_spec(m) for m in _DEPENDENCIAS),
    reason="verificar.sh es del contenedor y de Linux (en Windows está tools\\VERIFICAR.cmd)",
)

ENTORNO_DE_MENTIRAS = '''"""Dice que falta lo que diga la prueba."""
import os

if os.environ.get("ENTORNO_REVIENTA"):
    # Como el de verdad cuando EXIGIR_HERRAMIENTAS_DE_PRUEBA=1 y falta algo.
    raise RuntimeError("no se puede saltar")


def falta_libreoffice():
    return os.environ.get("FALTA_LIBREOFFICE", "")


def falta_extract_msg():
    return os.environ.get("FALTA_EXTRACT_MSG", "")
'''

PREPARAR_DE_MENTIRAS = """#!/bin/sh
# Anota que lo llamaron, y con qué Python.
echo "PYTHON=${PYTHON:-}" >> "$REGISTRO_PREPARAR"
exit "${SALIDA_PREPARAR:-0}"
"""

FALTA_LO = "LibreOffice incompleto, faltan: Writer (Word, HTML, texto)"
FALTA_MSG = "no está instalado extract-msg"


def _guion(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto)
    ruta.chmod(0o755)


def _lineas(ruta: Path) -> list[str]:
    return ruta.read_text().splitlines() if ruta.exists() else []


def _gate(
    tmp_path: Path,
    *args: str,
    falta_lo: str = "",
    falta_msg: str = "",
    uid: int = 0,
    sudo_sin_clave: bool = False,
    preparar_falla: bool = False,
    entorno_revienta: bool = False,
) -> tuple[subprocess.CompletedProcess, list[str], list[str]]:
    """Corre verificar.sh y devuelve la corrida, las llamadas a la preparación
    y las de pytest."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFICAR, repo / "scripts" / "verificar.sh")
    _guion(repo / "scripts" / "preparar_entorno_pruebas.sh", PREPARAR_DE_MENTIRAS)
    (repo / "tests" / "test_tools").mkdir(parents=True)
    (repo / "tests" / "__init__.py").write_text("")
    (repo / "tests" / "test_tools" / "__init__.py").write_text("")
    (repo / "tests" / "test_tools" / "_entorno.py").write_text(ENTORNO_DE_MENTIRAS)

    bin_ = tmp_path / "bin"
    _guion(bin_ / "ruff", "#!/bin/sh\nexit 0\n")
    _guion(bin_ / "id", f"#!/bin/sh\necho {uid}\n")  # el gate solo pregunta `id -u`
    _guion(
        bin_ / "sudo",
        f'#!/bin/sh\nif [ "$1" = "-n" ]; then exit {0 if sudo_sin_clave else 1}; fi\nexec "$@"\n',
    )
    _guion(
        bin_ / "python3",
        "#!/bin/sh\n"
        'if [ "$1" = "-m" ] && [ "$2" = "pytest" ]; then\n'
        '  echo "$*" >> "$REGISTRO_PYTEST"\n'
        "  exit 0\n"
        "fi\n"
        f'exec "{sys.executable}" "$@"\n',
    )

    entorno = dict(os.environ)
    entorno.update(
        PATH=f"{bin_}{os.pathsep}{os.environ.get('PATH', '')}",
        FALTA_LIBREOFFICE=falta_lo,
        FALTA_EXTRACT_MSG=falta_msg,
        REGISTRO_PREPARAR=str(tmp_path / "preparar.log"),
        SALIDA_PREPARAR="1" if preparar_falla else "0",
        REGISTRO_PYTEST=str(tmp_path / "pytest.log"),
    )
    if entorno_revienta:
        entorno["ENTORNO_REVIENTA"] = "1"
    corrida = subprocess.run(
        ["bash", str(repo / "scripts" / "verificar.sh"), *args],
        cwd=repo,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return corrida, _lineas(tmp_path / "preparar.log"), _lineas(tmp_path / "pytest.log")


def _todo(corrida: subprocess.CompletedProcess) -> str:
    return f"--- salida ---\n{corrida.stdout}\n--- errores ---\n{corrida.stderr}"


class TestEnUnContenedorNuevo:
    def test_prepara_lo_que_falta_antes_de_la_bateria(self, tmp_path):
        corrida, preparar, pytest_ = _gate(tmp_path, falta_lo=FALTA_LO, falta_msg=FALTA_MSG)
        assert corrida.returncode == 0, _todo(corrida)
        assert "VERDE" in corrida.stdout, _todo(corrida)
        assert preparar == ["PYTHON=python3"], (
            "tiene que llamar una vez a la preparación, con el Python del gate: " + repr(preparar)
        )
        salida = corrida.stdout
        assert "Preparando lo que falta para las pruebas: LibreOffice y extract-msg" in salida
        assert salida.index("Preparando") < salida.index("Batería completa"), (
            "las herramientas tienen que quedar listas ANTES de la batería"
        )
        assert any("-n auto" in p for p in pytest_), "la batería completa no corrió"

    def test_si_la_preparacion_falla_sale_rojo(self, tmp_path):
        corrida, preparar, _ = _gate(
            tmp_path, falta_lo=FALTA_LO, falta_msg=FALTA_MSG, preparar_falla=True
        )
        assert corrida.returncode != 0, "sin herramientas el gate no puede dar VERDE"
        assert "ROJO" in corrida.stdout and "FALLÓ" in corrida.stdout, _todo(corrida)
        assert len(preparar) == 1, preparar

    def test_si_no_se_puede_mirar_prepara_igual(self, tmp_path):
        """Como el `_entorno` de verdad, que revienta si se exige y falta algo."""
        corrida, preparar, _ = _gate(tmp_path, entorno_revienta=True)
        assert corrida.returncode == 0, _todo(corrida)
        assert preparar == ["PYTHON=python3"], preparar


class TestCuandoNoHaceFalta:
    def test_si_no_falta_nada_no_toca_nada(self, tmp_path):
        """El contenedor ya preparado: ni un renglón de más."""
        corrida, preparar, _ = _gate(tmp_path)
        assert corrida.returncode == 0, _todo(corrida)
        assert preparar == [], preparar
        assert "Preparando" not in corrida.stdout

    def test_con_rapido_no_se_prepara(self, tmp_path):
        """--rapido no corre la batería, que es la única que las necesita."""
        corrida, preparar, pytest_ = _gate(
            tmp_path, "--rapido", falta_lo=FALTA_LO, falta_msg=FALTA_MSG
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert preparar == [], preparar
        assert not any("-n auto" in p for p in pytest_), "con --rapido no va la batería"


class TestSinSerAdministrador:
    def test_falta_libreoffice_dice_que_correr_y_sale_rojo(self, tmp_path):
        """El gate no se queda esperando una clave de sudo a la mitad."""
        corrida, preparar, _ = _gate(tmp_path, falta_lo=FALTA_LO, uid=1000)
        assert preparar == [], "sin clave de administrador no debía intentar instalar"
        assert corrida.returncode != 0, "sin LibreOffice el gate no puede dar VERDE"
        assert "bash scripts/preparar_entorno_pruebas.sh" in corrida.stdout, _todo(corrida)

    def test_con_sudo_sin_clave_si_prepara(self, tmp_path):
        corrida, preparar, _ = _gate(tmp_path, falta_lo=FALTA_LO, uid=1000, sudo_sin_clave=True)
        assert corrida.returncode == 0, _todo(corrida)
        assert preparar == ["PYTHON=python3"], preparar

    def test_si_solo_falta_extract_msg_no_hace_falta_administrador(self, tmp_path):
        """extract-msg va con pip, que no pide clave."""
        corrida, preparar, _ = _gate(tmp_path, falta_msg=FALTA_MSG, uid=1000)
        assert corrida.returncode == 0, _todo(corrida)
        assert preparar == ["PYTHON=python3"], preparar
        assert "Preparando lo que falta para las pruebas: extract-msg" in corrida.stdout
