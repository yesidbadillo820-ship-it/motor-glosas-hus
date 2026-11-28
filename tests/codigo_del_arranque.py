"""El texto del arranque del motor: `app/main.py` y las piezas que salieron de él.

POR QUÉ EXISTE (28-11-2026, F1 del plan del fin de semana). `app/main.py` se partió en
`app/arranque/` (el arranque, las semillas, los índices, las capas y las rutas), sin
cambiar lo que hace. Varias pruebas leían el texto de `app/main.py` para comprobar que
el arranque hace algo (agrega una columna, siembra una cuenta, enciende el vigía) o
que ya no lo hace (no monta un router que se quitó). Leen esto: así siguen cuidando lo
mismo, esté el renglón en `main.py` o en una de sus piezas.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

#: `app/main.py` primero y después sus piezas, siempre en el mismo orden.
ARCHIVOS = (
    RAIZ / "app" / "main.py",
    *sorted((RAIZ / "app" / "arranque").glob("*.py")),
)


def codigo_del_arranque() -> str:
    """El texto de todos los archivos del arranque, uno detrás del otro."""
    return "\n".join(p.read_text(encoding="utf-8") for p in ARCHIVOS)
