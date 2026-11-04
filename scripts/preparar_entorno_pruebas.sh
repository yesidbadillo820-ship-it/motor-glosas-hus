#!/usr/bin/env bash
# Deja el entorno listo para que la suite de pruebas corra COMPLETA.
#
# Sin esto, doce pruebas fallan por motivos que no tienen nada que ver con el
# código: `tests/test_tools/test_office_tools.py` y `test_dividir_y_pdf.py`
# necesitan LibreOffice de verdad (no solo el ejecutable: Writer, Calc y Draw),
# y `test_msg_tools.py` necesita extract-msg.
#
# Lo usa el CI (.github/workflows/ci.yml), lo llama `scripts/verificar.sh`
# cuando falta algo (desde el 04-11-2026, G-41) y sirve igual a mano en un
# contenedor de desarrollo:  bash scripts/preparar_entorno_pruebas.sh
set -euo pipefail

# Con qué Python se mira y se instala. El CI usa `python`, el de setup-python.
# `verificar.sh` pasa PYTHON=python3, que es con el que corre la batería: así
# extract-msg queda instalado donde las pruebas lo van a buscar.
PY="${PYTHON:-python}"

echo "== LibreOffice (Writer, Calc, Draw, Impress) =="
# LibreOffice se puede instalar a pedazos: es normal quedarse con
# `libreoffice-core` —el ejecutable— sin ningún módulo que abra documentos.
# Ahí `soffice` arranca y la conversión falla con «source file could not be
# loaded», que parece un archivo dañado y no lo es.
#
# Se MIRA antes de instalar: apt-get depende de la red, que se puede caer sin
# que nada esté mal, y en un contenedor de desarrollo LibreOffice puede estar
# ya completo.
#
# El runner de GitHub NO lo trae completo. Aquí decía que sí, y no era cierto:
# en los registros del CI, la imagen ubuntu-24.04 (14-09-2026) y la
# ubuntu-26.04 (04-11-2026) dicen las dos «Faltan módulos: instalando…». En
# el CI se instala en cada corrida, y tarda entre 20 y 45 segundos por máquina.
falta_lo() {
  "$PY" - <<'PYCHK'
import sys
sys.path.insert(0, "tools/suite_cartera_hus")
try:
    from nucleo import office_tools
except Exception:
    sys.exit(0)  # no se pudo mirar: mejor instalar
sys.exit(0 if (not office_tools.hay_libreoffice() or office_tools.modulos_libreoffice_faltantes()) else 1)
PYCHK
}

# Un aviso que se vea. En GitHub queda además en el resumen de la corrida
# (en amarillo, no en rojo), para que no se pierda dentro del registro.
avisar() {
  if [ "${GITHUB_ACTIONS:-}" = "true" ]; then
    echo "::warning title=Preparar herramientas de prueba::$*"
  else
    echo "   AVISO: $*"
  fi
}

if falta_lo; then
  if command -v apt-get >/dev/null 2>&1; then
    echo "   Faltan módulos: instalando…"
    SUDO=""
    [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    # 04-11-2026: UNA FUENTE AJENA QUE FALLA NO TUMBA EL PASO. El runner trae
    # fuentes de paquetes que no son de Ubuntu, como la de Microsoft. Ese día
    # packages.microsoft.com le contestó 403 a una de las cuatro máquinas del
    # PR #1069: `apt-get update` terminó en 100 y, con `set -e`, el job se
    # cayó sin correr una sola prueba, aunque las fuentes de Ubuntu —de donde
    # sale LibreOffice— sí habían bajado. Las otras tres máquinas de la misma
    # corrida instalaron sin problema.
    #
    # Por eso un error de `apt-get update` es un aviso y no un fallo. Lo que
    # decide es si LibreOffice quedó completo, y eso lo mira la «Comprobación»
    # del final: si no quedó, el paso sale en rojo y dice qué falta. No se
    # borra la fuente de Microsoft: hoy falló esa y mañana puede ser otra, y
    # en un contenedor de desarrollo no se tocan las fuentes de quien trabaja.
    if ! $SUDO apt-get update -qq; then
      avisar "apt-get update terminó con error: alguna fuente de paquetes no respondió (cuál, en las líneas de arriba). Se sigue con las que sí bajaron: LibreOffice sale de las de Ubuntu."
    fi
    if ! $SUDO apt-get install -y --no-install-recommends \
      libreoffice-writer libreoffice-calc libreoffice-draw libreoffice-impress; then
      echo "   apt-get no pudo instalar LibreOffice (el motivo, arriba). La comprobación del final dice qué falta."
    fi
  else
    echo "   FALTAN módulos de LibreOffice y no hay apt-get para instalarlos."
    echo "   En Windows: reinstale LibreOffice con la instalación completa."
  fi
else
  echo "   Ya está completo, no hay nada que instalar."
fi

echo "== extract-msg (lectura de correos .msg) =="
if "$PY" -c "
import sys; sys.path.insert(0,'tools/suite_cartera_hus')
from nucleo import msg_tools
sys.exit(0 if msg_tools.extract_msg is not None else 1)" 2>/dev/null; then
  echo "   Ya está instalado."
else
# extract-msg declara como obligatoria `red-black-tree-mod`, cuyo instalador
# antiguo (setup.py install) ya no compila con setuptools moderno. Esa pieza
# solo hace falta para RE-ESCRIBIR archivos .msg; `nucleo/msg_tools.py` solo
# los LEE. Por eso se instala sin sus dependencias y se ponen a mano las que
# de verdad se usan.
  "$PY" -m pip install --no-deps extract-msg
  "$PY" -m pip install olefile beautifulsoup4 compressed-rtf ebcdic RTFDE tzlocal
fi

echo "== Comprobación =="
"$PY" - <<'PY'
import shutil
import sys

sys.path.insert(0, "tools/suite_cartera_hus")
from nucleo import office_tools  # noqa: E402

faltan = office_tools.modulos_libreoffice_faltantes()
problemas = []
if not shutil.which("soffice"):
    problemas.append("no se encuentra el ejecutable de LibreOffice")
if faltan:
    problemas.append("faltan módulos de LibreOffice: " + ", ".join(faltan))
# Se importa POR msg_tools y no directo: `red-black-tree-mod` sigue sin
# instalarse (su setup.py ya no compila), y msg_tools pone un stub en su
# lugar porque esa pieza solo hace falta para re-escribir .msg, no para
# leerlos. Comprobar el import a secas daría una falla que no existe.
from nucleo import msg_tools  # noqa: E402

if msg_tools.extract_msg is None:
    problemas.append("extract-msg no quedó instalado (msg_tools no lo encuentra)")

if problemas:
    for p in problemas:
        print("   FALTA:", p)
    sys.exit(1)
print("   Todo listo: LibreOffice completo y extract_msg disponible.")
PY
