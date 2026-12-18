"""Una fuente de paquetes ajena que falle no puede tumbar el CI.

04-11-2026, PR #1069 (corrida 41900019011, «Tests (pytest · grupo 4 de 4)»):
el job se cayó antes de correr una sola prueba. El runner de GitHub no trae
LibreOffice completo, así que `scripts/preparar_entorno_pruebas.sh` corrió
`apt-get update`. La fuente de Microsoft que viene en el runner contestó 403
y apt terminó en 100. Con `set -e`, eso tumbaba el paso, aunque las fuentes
de Ubuntu —de donde sale LibreOffice— sí habían bajado. Las otras tres
máquinas de la misma corrida instalaron sin problema: el 403 iba y venía.

Lo que se exige ahora, con un `apt-get` de mentiras que contesta lo mismo que
contestó ese día:

* el error de `apt-get update` es un aviso, no un fallo: se instala igual;
* si al final LibreOffice no queda completo, el script SÍ falla y dice qué
  falta;
* si ya está completo, ni se llama a apt-get (el contenedor de quien trabaja).

No toca la red ni el sistema. El LibreOffice «a medias» es una carpeta
temporal, y `apt-get`, `sudo` y `python` son guiones que solo anotan lo que se
les pide. `PIP_NO_INDEX=1` deja a pip sin a dónde ir, por si acaso.

Desde el 04-11-2026 (G-41) también lo llama `scripts/verificar.sh`, con
`PYTHON=python3`, para que extract-msg quede en el Python que corre la
batería. Eso también se prueba aquí.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from . import _entorno

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "preparar_entorno_pruebas.sh"

pytestmark = [
    pytest.mark.skipif(
        os.name == "nt" or not shutil.which("bash"),
        reason="el script es de Linux (el CI y los contenedores): en Windows no se usa",
    ),
    # Si extract-msg no está, el script iría a instalarlo con pip, o sea a la
    # red. Se pide igual que en las demás pruebas de herramientas.
    _entorno.SIN_EXTRACT_MSG,
]

# Lo que contestó apt el 04-11 en la máquina que se cayó (job 126819615236).
SALIDA_DEL_403 = (
    "E: Failed to fetch https://packages.microsoft.com/ubuntu/26.04/prod/dists/"
    "resolute/InRelease  403  Forbidden [IP: 13.107.246.71 443]\n"
    "E: The repository 'https://packages.microsoft.com/ubuntu/26.04/prod "
    "resolute InRelease' is no longer signed."
)
PAQUETES = ("libreoffice-writer", "libreoffice-calc", "libreoffice-draw", "libreoffice-impress")
MODULOS = ("libswlo.so", "libsclo.so", "libsdlo.so")

APT_DE_MENTIRAS = """#!/bin/sh
# Anota lo que le piden y contesta lo que diga la prueba.
echo "$*" >> "$APT_REGISTRO"
case "$1" in
  update)
    if [ "$APT_UPDATE" = "falla" ]; then
      printf '%s\\n' "$APT_SALIDA_403" >&2
      exit 100
    fi
    ;;
  install)
    if [ "$APT_INSTALL" = "falla" ]; then
      echo "E: Unable to locate package libreoffice-writer" >&2
      exit 100
    fi
    for lib in libswlo.so libsclo.so libsdlo.so; do : > "$LO_PROGRAMA/$lib"; done
    ;;
esac
exit 0
"""

# 18-12-2026: el node de mentiras para la parte del navegador. El navegador todavía
# no está bajado (la pregunta por su ruta falla), abre en cuanto se pide abrirlo, y
# cada instalación queda anotada con quién la pidió: «con-sudo» si pasó por sudo.
NODE_DE_MENTIRAS = """#!/bin/sh
if [ "$1" = "-e" ]; then
  case "$2" in
    *executablePath*) exit 1 ;;
    *) exit 0 ;;
  esac
fi
shift
echo "${QUIEN_DE_MENTIRAS:-sin-sudo} $*" >> "$NODE_REGISTRO"
exit 0
"""
SUDO_DE_ADMINISTRADOR = """#!/bin/sh
[ "$1" = "-n" ] && shift
QUIEN_DE_MENTIRAS=con-sudo exec "$@"
"""
SUDO_SIN_PERMISO = "#!/bin/sh\nexit 1\n"


def _guion(ruta: Path, texto: str) -> None:
    ruta.write_text(texto)
    ruta.chmod(0o755)


def _correr(
    tmp_path: Path,
    *,
    update: str,
    install: str,
    completo: bool = False,
    github: bool = False,
    python_del_gate: bool = False,
    navegador: str | None = None,
) -> tuple[subprocess.CompletedProcess, list[str]]:
    """Corre el script de verdad en una máquina de mentiras.

    `update` e `install` dicen cómo contesta apt-get («bien»/«falla» y
    «instala»/«falla»). Con `python_del_gate`, el script recibe PYTHON como se
    lo pasa verificar.sh. Con `navegador` («usuario», «root» o «sin_sudo»), la parte
    del navegador corre con un node, un npm, un id y un sudo de mentiras, y lo que se
    le pidió a node queda en node.log. Devuelve la corrida y lo que se le pidió a
    apt-get.
    """
    programa = tmp_path / "libreoffice" / "program"
    programa.mkdir(parents=True)
    _guion(programa / "soffice", "#!/bin/sh\nexit 0\n")
    (programa / "services.rdb").write_text("")  # una instalación real, pero pelada
    if completo:
        for lib in MODULOS:
            (programa / lib).write_text("")

    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "soffice").symlink_to(programa / "soffice")
    _guion(bin_ / "apt-get", APT_DE_MENTIRAS)
    _guion(bin_ / "sudo", '#!/bin/sh\nexec "$@"\n')  # el runner no es root
    if navegador is not None:
        modulos = tmp_path / "modulos"
        (modulos / "playwright").mkdir(parents=True)
        _guion(bin_ / "npm", f'#!/bin/sh\n[ "$1" = root ] && echo "{modulos}"\nexit 0\n')
        _guion(bin_ / "node", NODE_DE_MENTIRAS)
        _guion(bin_ / "id", f"#!/bin/sh\necho {0 if navegador == 'root' else 1001}\n")
        _guion(
            bin_ / "sudo",
            SUDO_SIN_PERMISO if navegador == "sin_sudo" else SUDO_DE_ADMINISTRADOR,
        )
    # El script llama a `python` (o al que diga PYTHON): que sea el mismo que
    # corre estas pruebas, y que quede anotado cuál se usó.
    for nombre in ("python", "python-del-gate"):
        _guion(
            bin_ / nombre,
            f'#!/bin/sh\necho {nombre} >> "$PY_REGISTRO"\nexec "{sys.executable}" "$@"\n',
        )

    registro = tmp_path / "apt-get.log"
    entorno = dict(os.environ)
    # Sin esto, en el CI el aviso del script se volvería un aviso de la
    # corrida de verdad, que no tuvo ningún problema.
    entorno.pop("GITHUB_ACTIONS", None)
    entorno.pop("PYTHON", None)
    if github:
        entorno["GITHUB_ACTIONS"] = "true"
    if python_del_gate:
        entorno["PYTHON"] = "python-del-gate"
    entorno.update(
        PATH=f"{bin_}{os.pathsep}{os.environ.get('PATH', '')}",
        APT_REGISTRO=str(registro),
        APT_UPDATE=update,
        APT_INSTALL=install,
        APT_SALIDA_403=SALIDA_DEL_403,
        LO_PROGRAMA=str(programa),
        PY_REGISTRO=str(tmp_path / "python.log"),
        NODE_REGISTRO=str(tmp_path / "node.log"),
        PIP_NO_INDEX="1",
    )
    corrida = subprocess.run(
        ["bash", str(SCRIPT)],
        cwd=RAIZ,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=120,
    )
    llamadas = registro.read_text().splitlines() if registro.exists() else []
    return corrida, llamadas


def _todo(corrida: subprocess.CompletedProcess) -> str:
    return f"--- salida ---\n{corrida.stdout}\n--- errores ---\n{corrida.stderr}"


class TestUnaFuenteAjenaQueFallaNoTumbaElPaso:
    def test_el_403_del_04_11_ya_no_tumba_el_paso(self, tmp_path):
        """El caso real: falla `update`, pero LibreOffice sí se instala."""
        corrida, llamadas = _correr(tmp_path, update="falla", install="instala")
        assert corrida.returncode == 0, _todo(corrida)
        assert "Todo listo" in corrida.stdout, _todo(corrida)
        assert llamadas[0] == "update -qq", llamadas
        assert len(llamadas) == 2 and llamadas[1].startswith("install"), (
            "después del error de update había que instalar igual: " + repr(llamadas)
        )
        for paquete in PAQUETES:
            assert paquete in llamadas[1], f"no pidió {paquete}: {llamadas[1]}"

    def test_el_error_no_se_calla(self, tmp_path):
        """Se sigue, pero diciendo qué pasó: ni rojo ni silencio."""
        corrida, _ = _correr(tmp_path, update="falla", install="instala")
        assert "AVISO: apt-get update terminó con error" in corrida.stdout, _todo(corrida)
        assert "packages.microsoft.com" in corrida.stderr, "apt dice cuál fuente falló"

    def test_en_github_el_aviso_queda_en_el_resumen(self, tmp_path):
        corrida, _ = _correr(tmp_path, update="falla", install="instala", github=True)
        assert corrida.returncode == 0, _todo(corrida)
        avisos = [r for r in corrida.stdout.splitlines() if r.startswith("::warning")]
        assert len(avisos) == 1 and "apt-get update" in avisos[0], _todo(corrida)


class TestElPasoSigueFallandoCuandoDebe:
    def test_si_libreoffice_no_queda_completo_falla_y_dice_que_falta(self, tmp_path):
        """Seguir tras el aviso no puede volverse un verde sin LibreOffice."""
        corrida, llamadas = _correr(tmp_path, update="falla", install="falla")
        assert corrida.returncode != 0, "sin LibreOffice el paso tiene que quedar en rojo"
        assert "FALTA: faltan módulos de LibreOffice" in corrida.stdout, _todo(corrida)
        assert "Writer" in corrida.stdout, "no dice cuál módulo falta"
        assert "apt-get no pudo instalar LibreOffice" in corrida.stdout, _todo(corrida)
        assert len(llamadas) == 2, llamadas


class TestElCaminoDeSiempre:
    def test_sin_tropiezos_instala_sin_avisos(self, tmp_path):
        corrida, llamadas = _correr(tmp_path, update="bien", install="instala")
        assert corrida.returncode == 0, _todo(corrida)
        assert "AVISO" not in corrida.stdout and "::warning" not in corrida.stdout
        assert len(llamadas) == 2, llamadas

    def test_si_ya_esta_completo_no_llama_a_apt(self, tmp_path):
        """El contenedor de quien trabaja: no se instala ni se toca nada."""
        corrida, llamadas = _correr(tmp_path, update="falla", install="falla", completo=True)
        assert corrida.returncode == 0, _todo(corrida)
        assert "Ya está completo" in corrida.stdout, _todo(corrida)
        assert llamadas == [], f"no debía llamar a apt-get: {llamadas}"


class TestElPythonQueManda:
    """Si el script mira con un Python y la batería corre con otro,
    extract-msg puede quedar instalado donde las pruebas no lo buscan."""

    def _usados(self, tmp_path) -> set[str]:
        return set((tmp_path / "python.log").read_text().split())

    def test_sin_python_usa_el_de_siempre(self, tmp_path):
        """El CI no pasa PYTHON: sigue con `python`, el de setup-python."""
        corrida, _ = _correr(tmp_path, update="bien", install="instala")
        assert corrida.returncode == 0, _todo(corrida)
        assert self._usados(tmp_path) == {"python"}

    def test_con_python_usa_ese_y_ningun_otro(self, tmp_path):
        """verificar.sh pasa PYTHON=python3: mirar e instalar van con ese."""
        corrida, _ = _correr(tmp_path, update="bien", install="instala", python_del_gate=True)
        assert corrida.returncode == 0, _todo(corrida)
        assert self._usados(tmp_path) == {"python-del-gate"}


class TestElNavegadorQuedaParaQuienCorreLasPruebas:
    """18-12-2026, PR #1572 (corrida 50348107490): la primera corrida de verdad del CI,
    después de meses sin minutos, se cayó en las cuatro partes antes de la primera
    prueba. El runner no es root: el script bajaba el navegador con
    `sudo ... install --with-deps chromium`, y quedaba en la carpeta del administrador
    (/root/.cache/ms-playwright). Las pruebas, que corren como el usuario del runner, lo
    buscaban en la suya: «Executable doesn't exist at /home/runner/.cache/…».

    Ahora las bibliotecas del sistema se piden con sudo y el navegador se baja como el
    usuario que corre las pruebas."""

    def _pedidos(self, tmp_path) -> list[str]:
        registro = tmp_path / "node.log"
        return registro.read_text().splitlines() if registro.exists() else []

    def test_las_bibliotecas_con_sudo_y_el_navegador_como_el_usuario(self, tmp_path):
        corrida, _ = _correr(
            tmp_path, update="bien", install="instala", completo=True, navegador="usuario"
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert self._pedidos(tmp_path) == [
            "con-sudo install-deps chromium",
            "sin-sudo install chromium",
        ], _todo(corrida)
        assert "Listo: el navegador abre." in corrida.stdout, _todo(corrida)

    def test_como_administrador_no_hace_falta_sudo(self, tmp_path):
        """En un contenedor que corre como root, las dos van derecho y quedan en la
        carpeta de root, que es la de quien corre las pruebas."""
        corrida, _ = _correr(
            tmp_path, update="bien", install="instala", completo=True, navegador="root"
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert self._pedidos(tmp_path) == [
            "sin-sudo install-deps chromium",
            "sin-sudo install chromium",
        ], _todo(corrida)

    def test_sin_permiso_de_administrador_baja_solo_el_navegador(self, tmp_path):
        corrida, _ = _correr(
            tmp_path, update="bien", install="instala", completo=True, navegador="sin_sudo"
        )
        assert corrida.returncode == 0, _todo(corrida)
        assert self._pedidos(tmp_path) == ["sin-sudo install chromium"], _todo(corrida)
