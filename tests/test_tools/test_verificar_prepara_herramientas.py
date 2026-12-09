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
# pytest_cov desde el 07-12-2026: la batería mide la cobertura de glosa_service.py.
_DEPENDENCIAS = ("fastapi", "sqlalchemy", "pytest", "pdfplumber", "pytest_cov")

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
    ruff_fijo: str = "",
    version_ruff: str = "",
    version_python_ruff: str = "",
    pip_falla: bool = False,
    piso_falla: bool = False,
) -> tuple[subprocess.CompletedProcess, list[str], list[str]]:
    """Corre verificar.sh y devuelve la corrida, las llamadas a la preparación
    y las de pytest.

    `ruff_fijo` escribe la versión fija del CI; `version_ruff` y
    `version_python_ruff` son lo que contestan `ruff --version` y
    `python3 -m ruff --version` (vacío: el primero no dice versión y el segundo
    no está). Las instalaciones de ruff con pip quedan en `pip.log`.

    `tools/piso_de_cobertura.py` (07-12-2026) solo anota que lo llamaron, en
    `piso.log`, y sale con error si `piso_falla`."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    if ruff_fijo:
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text(
            f"      - run: pip install ruff=={ruff_fijo}\n"
        )
    shutil.copy2(VERIFICAR, repo / "scripts" / "verificar.sh")
    _guion(repo / "scripts" / "preparar_entorno_pruebas.sh", PREPARAR_DE_MENTIRAS)
    (repo / "tests" / "test_tools").mkdir(parents=True)
    (repo / "tests" / "__init__.py").write_text("")
    (repo / "tests" / "test_tools" / "__init__.py").write_text("")
    (repo / "tests" / "test_tools" / "_entorno.py").write_text(ENTORNO_DE_MENTIRAS)

    bin_ = tmp_path / "bin"
    _guion(
        bin_ / "ruff",
        "#!/bin/sh\n"
        f'if [ "$1" = "--version" ] && [ -n "{version_ruff}" ]; then echo "ruff {version_ruff}"; fi\n'
        "exit 0\n",
    )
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
        'if [ "$1" = "-m" ] && [ "$2" = "ruff" ]; then\n'
        '  if [ "$3" = "--version" ]; then\n'
        f'    [ -n "{version_python_ruff}" ] || exit 1\n'
        f'    echo "ruff {version_python_ruff}"\n'
        "  fi\n"
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "-m" ] && [ "$2" = "pip" ] && echo "$*" | grep -q ruff; then\n'
        '  echo "$*" >> "$REGISTRO_PIP"\n'
        f"  exit {1 if pip_falla else 0}\n"
        "fi\n"
        'if [ "$1" = "tools/piso_de_cobertura.py" ]; then\n'
        '  echo "$*" >> "$REGISTRO_PISO"\n'
        f"  exit {1 if piso_falla else 0}\n"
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
        REGISTRO_PIP=str(tmp_path / "pip.log"),
        REGISTRO_PISO=str(tmp_path / "piso.log"),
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


class TestElPisoDeCobertura:
    """07-12-2026, Fase 1.3 de la auditoría de Yesid: la batería mide la cobertura de
    glosa_service.py, y `tools/piso_de_cobertura.py` la compara con su piso."""

    def test_la_bateria_mide_y_despues_compara_con_el_piso(self, tmp_path):
        corrida, _, pytest_ = _gate(tmp_path)
        assert corrida.returncode == 0 and "VERDE" in corrida.stdout, _todo(corrida)
        bateria = [p for p in pytest_ if "-n auto" in p]
        assert bateria and "--cov=app.services.glosa_service" in bateria[0], pytest_
        assert _lineas(tmp_path / "piso.log") == ["tools/piso_de_cobertura.py"]
        salida = corrida.stdout
        assert salida.index("Batería completa") < salida.index(
            "La cobertura de glosa_service.py no bajó del piso"
        ), "el piso se mira con la medición de esta batería, no con una vieja"

    def test_si_la_cobertura_bajo_sale_rojo(self, tmp_path):
        corrida, _, _ = _gate(tmp_path, piso_falla=True)
        assert corrida.returncode != 0, _todo(corrida)
        assert "ROJO" in corrida.stdout and "FALLÓ" in corrida.stdout, _todo(corrida)

    def test_con_rapido_no_se_mide(self, tmp_path):
        corrida, _, _ = _gate(tmp_path, "--rapido")
        assert corrida.returncode == 0, _todo(corrida)
        assert _lineas(tmp_path / "piso.log") == [], "sin batería no hay medición que mirar"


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


class TestLaVersionDeRuff:
    """La versión de ruff es la que fija el CI (20-11-2026, PN-62).

    El 19-11-2026 este gate dio VERDE con ruff 0.11.8 sobre un archivo que con la
    0.16.0 del repositorio estaba mal acomodado, y así llegó a la rama principal
    con el #1216: otra sesión tuvo que arreglarlo después."""

    def test_con_otra_version_pone_la_que_fija_el_ci(self, tmp_path):
        corrida, _, _ = _gate(
            tmp_path,
            "--rapido",
            ruff_fijo="0.16.0",
            version_ruff="0.11.8",
            version_python_ruff="0.11.8",
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert "Instalando ruff 0.16.0 (la versión que fija el CI)" in corrida.stdout
        assert any("install -q ruff==0.16.0" in linea for linea in _lineas(tmp_path / "pip.log"))

    def test_con_la_version_fija_no_instala_nada(self, tmp_path):
        corrida, _, _ = _gate(tmp_path, "--rapido", ruff_fijo="0.16.0", version_ruff="0.16.0")
        assert corrida.returncode == 0, _todo(corrida)
        assert "Instalando ruff" not in corrida.stdout
        assert _lineas(tmp_path / "pip.log") == []

    def test_la_del_modulo_de_python_tambien_sirve(self, tmp_path):
        corrida, _, _ = _gate(
            tmp_path,
            "--rapido",
            ruff_fijo="0.16.0",
            version_ruff="0.11.8",
            version_python_ruff="0.16.0",
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert _lineas(tmp_path / "pip.log") == []

    def test_si_no_se_puede_poner_sale_rojo(self, tmp_path):
        """Mejor ROJO que un VERDE con el formato de otra versión."""
        corrida, _, _ = _gate(
            tmp_path, "--rapido", ruff_fijo="0.16.0", version_ruff="0.11.8", pip_falla=True
        )
        assert corrida.returncode != 0, _todo(corrida)
        assert "No se pudo poner ruff 0.16.0" in corrida.stdout, _todo(corrida)
        assert "ROJO" in corrida.stdout


def test_las_dos_baterias_usan_la_version_que_fija_el_ci():
    """`tools\\VERIFICAR.cmd` (Windows) dice la versión a mano: tiene que ser la del CI."""
    import re

    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    (fija,) = set(re.findall(r"pip install ruff==([0-9][0-9.]*)", ci))
    cmd = (RAIZ / "tools" / "VERIFICAR.cmd").read_text(encoding="utf-8")
    assert set(re.findall(r"ruff==([0-9][0-9.]*)", cmd)) == {fija}
    assert re.search(r"pdfplumber ruff\s*$", cmd, re.M) is None, "ruff sin versión fija"
    sh = VERIFICAR.read_text(encoding="utf-8")
    assert ".github/workflows/ci.yml" in sh and "ruff==" in sh
    assert "pip install -q ruff &&" not in sh, "ruff sin versión fija"
