"""Las marcas de trabajo pendiente en el código (Fase 5 de la auditoría, 08-12-2026).

La auditoría del 07-12-2026 (hallazgo 4.9) contó 213 «TODO / FIXME / HACK» y pidió
convertirlos en tareas con dueño o borrarlos. Al revisarlos uno por uno, el 08-12, casi
todos resultaron ser la palabra «TODO» del español escrita en mayúscula: «devuelve TODO
lo que…», «TODO el proceso», `acepta == "TODO"`. En `app/` no quedaba ninguna marca de
programador: 0 FIXME, 0 HACK y ningún `# TODO:`. Los «XXX» son ejemplos de formato
(«CTR-XXXX-XXX-HUS», «Circular XXX de YYYY»).

Lo que se cuida aquí: que en `app/` no aparezcan marcas de trabajo pendiente. Lo que
queda por hacer va en `PROYECTO.md` o en la bitácora, con fecha y dueño, no escondido en
un comentario que nadie va a leer.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

# Una marca de programador: «FIXME» o «HACK» en cualquier parte, o «TODO» seguido de
# dos puntos o de un paréntesis («TODO:», «TODO(portal)»), que es como se escribe en
# inglés. «TODO el proceso» y «devuelve TODO lo que» no cuentan: son español.
_MARCA = re.compile(r"\b(FIXME|HACK)\b|\bTODO\s*[:(]")


def _marcas(carpeta: Path) -> list[str]:
    halladas = []
    for archivo in sorted(carpeta.rglob("*.py")):
        for n, renglon in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
            if _MARCA.search(renglon):
                halladas.append(f"{archivo.relative_to(RAIZ)}:{n}: {renglon.strip()[:100]}")
    return halladas


def test_app_no_tiene_marcas_de_trabajo_pendiente():
    halladas = _marcas(RAIZ / "app")
    # Un renglón de glosa_service que es texto que se le muestra a la IA, no una marca.
    halladas = [h for h in halladas if '"TODO:",' not in h]
    assert not halladas, (
        "Marcas de trabajo pendiente en app/ (lo que falta va en PROYECTO.md o en la "
        "bitácora, con fecha y dueño):\n" + "\n".join(halladas)
    )


def test_la_palabra_todo_del_espanol_no_cuenta_como_marca():
    for frase in ("devuelve TODO lo que", "TODO el proceso", 'acepta == "TODO"'):
        assert not _MARCA.search(frase), frase
    for marca in ("# TODO: revisar", "# TODO(portal): calibrar", "# FIXME", "un HACK"):
        assert _MARCA.search(marca), marca
