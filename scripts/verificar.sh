#!/usr/bin/env bash
# El Quality Gate local del Motor de Glosas HUS.
#
# Un solo comando que deja el entorno listo y corre TODO lo que hay que correr
# antes de dar un cambio por bueno: formato, errores, las más de 36.000 pruebas
# y el juego dorado con los papeles reales. Termina diciendo VERDE o ROJO.
#
# Por qué existe (21-09-2026, Fase 0). El CI de GitHub lleva una semana caído y
# los minutos de la cuenta se agotaron. El CI nunca fue el gate real — este sí.
#
# Cuánto tarda (F9, medido el 02-12-2026). La batería se reparte entre los
# núcleos (-n auto), y un trabajador que termina le quita pruebas al que va
# atrasado (--dist worksteal). Con 4 núcleos, en el mismo commit y con el mismo
# VERDE: 929 s con el reparto de antes y 877 s con worksteal. No caben más
# trabajadores que núcleos: cada uno usa cerca de 1,6 GB de memoria, y con 8 en
# un equipo de 16 GB se acabó la memoria antes de terminar.
#
#   bash scripts/verificar.sh            todo
#   bash scripts/verificar.sh --rapido   sin la batería completa (~15 s)
set -uo pipefail
cd "$(dirname "$0")/.."

RAPIDO=0
[ "${1:-}" = "--rapido" ] && RAPIDO=1

azul()  { printf '\033[1;34m%s\033[0m\n' "$*"; }
verde() { printf '\033[1;32m%s\033[0m\n' "$*"; }
rojo()  { printf '\033[1;31m%s\033[0m\n' "$*"; }

FALLOS=0
paso() {
  azul "── $1"
  shift
  if "$@"; then
    verde "   OK"
  else
    rojo  "   FALLÓ"
    FALLOS=$((FALLOS + 1))
  fi
}

echo
azul "=============================================================="
azul "  VERIFICAR — Motor de Glosas HUS"
azul "=============================================================="
echo

# ── 1. El entorno ──────────────────────────────────────────────────────────
# El 21-09 un contenedor nuevo amaneció sin NINGUNA dependencia y no corría ni
# una prueba. Media hora de cavar. No vuelve a pasar: se comprueba y se instala.
if ! python3 -c "import fastapi, sqlalchemy, pytest, pdfplumber, pytest_cov" >/dev/null 2>&1; then
  azul "── Instalando lo que falta (una sola vez)"
  # feedparser y pywebpush no compilan con el setuptools de Debian y no los
  # necesita la batería: se instalan aparte si alguna vez hacen falta.
  grep -v -iE '^(feedparser|pywebpush)' requirements.txt > /tmp/_req_verificar.txt
  grep -vE '^#|^-r|^$' requirements-dev.txt >> /tmp/_req_verificar.txt
  python3 -m pip install -q --ignore-installed -r /tmp/_req_verificar.txt \
    || { rojo "No se pudieron instalar las dependencias."; exit 1; }
  rm -f /tmp/_req_verificar.txt
  verde "   Entorno listo"
  echo
fi

# ── 1b. Las herramientas de prueba: LibreOffice completo y extract-msg ─────
# 04-11-2026 (G-41). Yesid: «Haz esta tarea aquí: “Hacer que verificar.sh
# prepare LibreOffice y extract-msg”». En un contenedor nuevo faltaban (ese
# día extract-msg; la noche del 09 al 10-10, LibreOffice a medias) y la
# batería salía en ROJO
# por `test_este_entorno_tiene_las_herramientas`, sin que el código tuviera
# nada malo.
#
# Se mira con la MISMA regla de esa prueba (`tests/test_tools/_entorno.py`), y
# lo que falte lo pone `scripts/preparar_entorno_pruebas.sh`, el mismo del CI,
# con el Python de este gate. Solo lo usa la batería completa: con --rapido no
# se toca nada.
#
# LibreOffice se instala con apt-get, que pide ser administrador. En un
# contenedor se es root; con un usuario normal, solo si sudo no pide clave.
# El gate no se queda esperando una clave a la mitad: dice qué correr.
# extract-msg va con pip y no necesita nada de eso.
herramientas_que_faltan() {
  python3 - 2>/dev/null <<'PY' || echo "LibreOffice y extract-msg"
import sys

sys.path.insert(0, ".")
from tests.test_tools import _entorno

faltan = []
if _entorno.falta_libreoffice():
    faltan.append("LibreOffice")
if _entorno.falta_extract_msg():
    faltan.append("extract-msg")
print(" y ".join(faltan))
PY
}

if [ "$RAPIDO" -eq 0 ]; then
  FALTAN="$(herramientas_que_faltan)"
  if [ -n "$FALTAN" ]; then
    if [[ " $FALTAN " != *" LibreOffice "* ]] || [ "$(id -u)" -eq 0 ] \
       || sudo -n true 2>/dev/null; then
      paso "Preparando lo que falta para las pruebas: $FALTAN (una sola vez)" \
        env PYTHON=python3 bash scripts/preparar_entorno_pruebas.sh
    else
      rojo "── Falta LibreOffice completo, y aquí no se puede instalar solo"
      echo "   apt-get pide la clave de administrador. Corra esto y repita el gate:"
      echo "     PYTHON=python3 bash scripts/preparar_entorno_pruebas.sh"
      rojo "   FALLÓ"
      FALLOS=$((FALLOS + 1))
    fi
    echo
  fi
fi

# ── 2. Formato y errores ───────────────────────────────────────────────────
# ruff puede estar como programa suelto o como módulo de Python según la
# máquina. Se prueban los dos: la primera versión de este script daba ROJO en
# este contenedor por llamarlo de una sola forma.
#
# Y tiene que ser la versión que fija el CI (.github/workflows/ci.yml): cada
# versión acomoda distinto algunas líneas. El 19-11-2026 este gate dio VERDE con
# ruff 0.11.8 sobre un archivo que con la 0.16.0 del repositorio estaba mal, y
# así llegó a la rama principal con el #1216. Si la que hay es otra, se pone la fija.
RUFF_FIJO=$(grep -oE 'ruff==[0-9][0-9.]*' .github/workflows/ci.yml 2>/dev/null | head -1 | cut -d= -f3)
sirve_ruff() {  # sirve si responde y, si el CI fija versión, es esa
  local v
  v=$("$@" --version 2>/dev/null | awk '{print $2}') || return 1
  [ -n "$v" ] || [ -z "$RUFF_FIJO" ] || return 1
  [ -z "$RUFF_FIJO" ] || [ "$v" = "$RUFF_FIJO" ]
}
RUFF=""
if command -v ruff >/dev/null 2>&1 && sirve_ruff ruff; then
  RUFF="ruff"
elif sirve_ruff python3 -m ruff; then
  RUFF="python3 -m ruff"
else
  azul "── Instalando ruff ${RUFF_FIJO:-} (la versión que fija el CI)"
  python3 -m pip install -q "ruff${RUFF_FIJO:+==$RUFF_FIJO}" && RUFF="python3 -m ruff"
fi
if [ -z "$RUFF" ]; then
  rojo "── No se pudo poner ruff ${RUFF_FIJO:-}: el formato no se puede revisar"
  RUFF="false"
fi
paso "Formato (ruff format)"     $RUFF format --check .
paso "Errores (ruff check F,W6)" $RUFF check . --select F,W6

# ── 3. El juego dorado: los papeles REALES, sin llamar a la IA ─────────────
paso "Juego dorado (papeles reales, sin costo)" \
  python3 -m pytest tests/test_golden_set.py -q --no-header

# ── 4. La batería completa, midiendo la cobertura de glosa_service.py ──────
# 07-12-2026, Fase 1.3 de la auditoría del motor de Yesid (del mismo día): «Medir
# cobertura real de glosa_service.py y fijar un umbral que no baje. El CI falla
# si la cobertura del módulo baja». Se mide solo ese archivo, donde vive
# «analizar»: medir todo `app/` alarga la batería una cuarta parte (19 → 24 min
# el 07-12). Después, tools/piso_de_cobertura.py compara con el piso guardado en
# tests/golden/piso_de_cobertura.json: si bajó, el gate sale ROJO.
# tools\VERIFICAR.cmd, el gate del PC, no la mide; allá dice por qué.
if [ "$RAPIDO" -eq 0 ]; then
  paso "Batería completa (midiendo la cobertura de glosa_service.py)" \
    python3 -m pytest -q -n auto --dist worksteal --no-header \
    --cov=app.services.glosa_service --cov-report=
  paso "La cobertura de glosa_service.py no bajó del piso" python3 tools/piso_de_cobertura.py
else
  echo
  azul "── Batería completa: SALTADA (--rapido)"
fi

# ── El veredicto ───────────────────────────────────────────────────────────
echo
if [ "$FALLOS" -eq 0 ]; then
  verde "=============================================================="
  verde "  VERDE — el cambio se puede dar por bueno."
  verde "=============================================================="
  echo
  exit 0
fi
rojo "=============================================================="
rojo "  ROJO — $FALLOS comprobación(es) fallaron. NO radicar."
rojo "=============================================================="
echo
exit 1
