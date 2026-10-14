#!/bin/bash
# Cola del piloto del capítulo 1: espera a que termine la tanda que está corriendo
# y lanza la siguiente. Una sola carga a la vez (la RAM de esta máquina no da para dos).
# Uso: setsid nohup bash cola.sh <pid_a_esperar> trabajos_X.json log_X.txt [...] &
cd "$(dirname "$0")"
PID="$1"; shift
while kill -0 "$PID" 2>/dev/null; do sleep 60; done
echo "$(date +%H:%M:%S) cola: terminó el proceso $PID" >> cola.log
while [ $# -ge 2 ]; do
  T="$1"; L="$2"; shift 2
  echo "$(date +%H:%M:%S) cola: reviso $T" >> cola.log
  if ../../arte-local/venv/bin/python generador.py "$T" --revisar >> "$L" 2>&1; then
    echo "$(date +%H:%M:%S) cola: lanzo $T (log $L)" >> cola.log
    ../../arte-local/venv/bin/python generador.py "$T" >> "$L" 2>&1
    rc=$?  # se guarda ya: dentro de la línea de abajo, $? sería el de $(date), siempre 0
    if [ "$rc" -eq 137 ]; then
      echo "$(date +%H:%M:%S) cola: $T terminó con código 137: lo cerró el sistema (casi siempre, falta de memoria); al relanzar retoma donde iba" >> cola.log
    else
      echo "$(date +%H:%M:%S) cola: $T terminó con código $rc" >> cola.log
    fi
  else
    echo "$(date +%H:%M:%S) cola: $T NO pasó la revisión; ver $L" >> cola.log
  fi
done
echo "$(date +%H:%M:%S) cola: vacía" >> cola.log
