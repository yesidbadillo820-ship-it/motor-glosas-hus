#!/usr/bin/env bash
# El Quality Gate local del Motor de Glosas HUS.
#
# Un solo comando que deja el entorno listo y corre TODO lo que hay que correr
# antes de dar un cambio por bueno: formato, errores, las 13.800 pruebas y el
# juego dorado con los papeles reales. Termina diciendo VERDE o ROJO.
#
# Por qué existe (21-09-2026, Fase 0). El CI de GitHub lleva una semana caído y
# los minutos de la cuenta se agotaron. Pero además, el local es MÁS RÁPIDO: la
# batería entera corre en menos de cuatro minutos repartida entre los núcleos.
# El CI nunca fue el gate real — este sí.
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
if ! python3 -c "import fastapi, sqlalchemy, pytest, pdfplumber" >/dev/null 2>&1; then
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

# ── 2. Formato y errores ───────────────────────────────────────────────────
# ruff puede estar como programa suelto o como módulo de Python según la
# máquina. Se prueban los dos: la primera versión de este script daba ROJO en
# este contenedor por llamarlo de una sola forma.
if command -v ruff >/dev/null 2>&1; then
  RUFF="ruff"
elif python3 -c "import ruff" >/dev/null 2>&1; then
  RUFF="python3 -m ruff"
else
  azul "── Instalando ruff"
  python3 -m pip install -q ruff && RUFF="ruff"
fi
paso "Formato (ruff format)"     $RUFF format --check .
paso "Errores (ruff check F,W6)" $RUFF check . --select F,W6

# ── 3. El juego dorado: los papeles REALES, sin llamar a la IA ─────────────
paso "Juego dorado (papeles reales, sin costo)" \
  python3 -m pytest tests/test_golden_set.py -q --no-header

# ── 4. La batería completa ─────────────────────────────────────────────────
if [ "$RAPIDO" -eq 0 ]; then
  paso "Batería completa" python3 -m pytest -q -n auto --no-header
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
