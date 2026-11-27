"""prueba_rapida.py — Las pruebas que dicen en menos de 3 minutos si algo se rompió (D1, 27-11-2026).

POR QUÉ. El gate (`tools\\VERIFICAR.cmd`, la batería entera) tarda unos 18 minutos.
Mientras se trabaja hace falta algo más corto: el juego dorado, las guardias y las
pruebas de lo que más duele si se rompe (los robots, el NO LISTO, las rutas). La lista
vive en `tests/prueba_rapida.txt`, con su razón al lado de cada grupo.

NO reemplaza al gate: antes de fusionar, el gate.

USO
    python tools/prueba_rapida.py        (o doble clic en tools\\PRUEBA_RAPIDA.cmd)

Dice la hora de inicio y la de fin, y termina en VERDE o ROJO.
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LISTA = RAIZ / "tests" / "prueba_rapida.txt"
#: Lo que se le promete a quien la corre (D1).
TOPE_S = 180


def pruebas(lista: Path = LISTA) -> list[str]:
    """Los renglones de la lista, sin comentarios ni renglones vacíos."""
    salida = []
    for renglon in lista.read_text(encoding="utf-8").splitlines():
        limpio = renglon.split("#", 1)[0].strip()
        if limpio:
            salida.append(limpio)
    return salida


def main() -> int:
    lista = pruebas()
    faltan = [p for p in lista if not (RAIZ / p).exists()]
    if faltan:
        print(f"[ERROR] La lista nombra pruebas que no existen: {', '.join(faltan)}")
        return 2
    inicio = time.perf_counter()
    print(f"Empezó: {datetime.now():%H:%M:%S} · {len(lista)} grupos de pruebas")
    comando = [sys.executable, "-m", "pytest", *lista, "-q", "-n", "auto", "--no-header"]
    codigo = subprocess.call(comando, cwd=RAIZ)
    dura = time.perf_counter() - inicio
    print(f"Terminó: {datetime.now():%H:%M:%S} · tardó {int(dura // 60)} min {int(dura % 60)} s")
    if dura > TOPE_S:
        print(f"[!] Pasó de {TOPE_S // 60} minutos: quite algo de tests/prueba_rapida.txt.")
    print("VERDE" if codigo == 0 else "ROJO — mire arriba qué prueba falló.")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
