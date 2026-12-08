"""El piso de cobertura de `glosa_service.py`: la cobertura no baja sin que se note.

**Qué es.** La Fase 1.3 del plan de la auditoría del motor que hizo Yesid el 07-12-2026
(`docs/AUDITORIA_DEL_MOTOR_07122026.md`): «Medir cobertura real de glosa_service.py y fijar
un umbral que no baje. El CI falla si la cobertura del módulo baja».

`app/services/glosa_service.py` es donde vive «analizar», el corazón del motor. La
cobertura dice qué parte de sus renglones recorre al menos una prueba de la batería. La
línea base del 07-12-2026 fue 87,7 % (`docs/COBERTURA_LINEA_BASE_07122026.md`).

**Cómo funciona.** El gate (`bash scripts/verificar.sh`) corre la batería completa midiendo
solo ese archivo, y después corre esta herramienta, que lee la medición (el archivo
`.coverage`, que git no sube) y la compara con el piso guardado en
`tests/golden/piso_de_cobertura.json`:

- si la cobertura quedó en el piso o por encima, sigue;
- si bajó del piso, el gate sale ROJO y dice cuánto bajó.

Bajar suele querer decir código nuevo en `glosa_service.py` sin su prueba, o una prueba
borrada. Lo que se hace es escribir la prueba que falta, no bajar el piso.

**El piso solo sube.** Cuando la cobertura sube, esta herramienta lo dice, y el piso se sube
con `--subir`. El piso queda un poco por debajo de lo medido (`MARGEN`, 0,3 puntos, unos 24
renglones del archivo): hay renglones que recorre o no una prueba según la fecha del día, y
eso no es una baja de verdad.

**Dónde no corre.** `tools\\VERIFICAR.cmd`, el gate del PC, no mide la cobertura. OpenCode le
da 20 minutos a ese gate, y medir alarga la batería. Además, en Windows se saltan otras
pruebas y el número sale distinto. Si se quiere también en el PC, lo decide Yesid (P-311).

Uso:

    python tools/piso_de_cobertura.py            compara la última medición con el piso
    python tools/piso_de_cobertura.py --subir    sube el piso a lo medido (menos el margen)

Se usa en el contenedor o en una copia de trabajo, nunca en `C:\\motor-glosas\\repo`.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVO_DEL_PISO = RAIZ / "tests" / "golden" / "piso_de_cobertura.json"
MEDICION = RAIZ / ".coverage"
MODULO = "app/services/glosa_service.py"
MARGEN = 0.3  # puntos por debajo de lo medido
# La fecha de Colombia (UTC-5, sin horario de verano). El contenedor va en UTC: de
# noche ya marca el día siguiente.
_COLOMBIA = timezone(timedelta(hours=-5))

QUE_ES = (
    "El piso de cobertura de app/services/glosa_service.py: el porcentaje de sus renglones "
    "que recorre la batería no puede bajar de aquí. Fase 1.3 de la auditoría del motor de "
    "Yesid (07-12-2026). Lo compara tools/piso_de_cobertura.py después de la batería del "
    "gate (scripts/verificar.sh). El piso solo sube, con --subir."
)


@dataclass(frozen=True)
class Medida:
    """Lo que midió la batería en el archivo."""

    renglones: int
    sin_recorrer: int

    @property
    def porcentaje(self) -> float:
        if self.renglones == 0:
            return 0.0
        return 100.0 * (self.renglones - self.sin_recorrer) / self.renglones


def _pct(x: float) -> str:
    """87.74 → «87,74 %»."""
    return f"{x:.2f}".replace(".", ",") + " %"


def medir(medicion: Path = MEDICION, modulo: str = MODULO) -> Optional[Medida]:
    """Los renglones del módulo y los que ninguna prueba recorrió, según la medición.
    None si no hay medición o no trae el módulo."""
    if not medicion.exists():
        return None
    import coverage

    datos = coverage.Coverage(data_file=str(medicion))
    datos.load()
    objetivo = (RAIZ / modulo).resolve()
    for archivo in datos.get_data().measured_files():
        if Path(archivo).resolve() == objetivo:
            _, renglones, _, faltan, _ = datos.analysis2(archivo)
            return Medida(renglones=len(renglones), sin_recorrer=len(faltan))
    return None


def leer_piso(archivo: Path = ARCHIVO_DEL_PISO) -> dict[str, Any]:
    return json.loads(archivo.read_text(encoding="utf-8"))


def piso_para(medida: Medida, margen: float = MARGEN) -> float:
    """El piso que corresponde a una medida: lo medido menos el margen, hacia abajo, con
    un decimal."""
    # El redondeo a seis decimales quita el ruido de la coma flotante (94,7 × 10 puede
    # salir 946,99999…), que de otro modo bajaría el piso una décima.
    return math.floor(round((medida.porcentaje - margen) * 10, 6)) / 10


def _commit() -> str:
    try:
        salida = subprocess.run(
            ["git", "rev-parse", "--short=9", "HEAD"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return salida.stdout.strip() or "(sin git)"
    except (OSError, subprocess.SubprocessError):
        return "(sin git)"


def escribir_piso(
    piso: float, medida: Medida, archivo: Path = ARCHIVO_DEL_PISO, commit: str = ""
) -> None:
    contenido = {
        "_que_es": QUE_ES,
        "archivo": MODULO,
        "piso": piso,
        "margen": MARGEN,
        "medido": {
            "porcentaje": round(medida.porcentaje, 2),
            "renglones": medida.renglones,
            "sin_recorrer": medida.sin_recorrer,
            "fecha": datetime.now(_COLOMBIA).strftime("%d-%m-%Y"),
            "commit": commit or _commit(),
        },
    }
    archivo.write_text(
        json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def veredicto(medida: Optional[Medida], guardado: dict[str, Any]) -> tuple[bool, str]:
    """Si la medida pasa el piso, y el mensaje para el gate."""
    piso = float(guardado["piso"])
    antes = guardado.get("medido") or {}
    if medida is None:
        return False, (
            f"No hay medición de {MODULO}. La batería tiene que correr con "
            "--cov=app.services.glosa_service (así la corre scripts/verificar.sh); si se "
            "cortó a la mitad, no queda medición."
        )
    actual = medida.porcentaje
    linea = (
        f"Cobertura de {MODULO}: {_pct(actual)} "
        f"({medida.renglones - medida.sin_recorrer} de {medida.renglones} renglones). "
        f"Piso: {_pct(piso)}."
    )
    if actual + 1e-9 < piso:
        mas = ""
        if antes.get("sin_recorrer") is not None:
            mas = (
                f" Sin recorrer: {medida.sin_recorrer} renglones; cuando se fijó el piso "
                f"({antes.get('fecha', '¿?')}) eran {antes['sin_recorrer']} de "
                f"{antes.get('renglones', '¿?')}."
            )
        return False, (
            f"{linea} BAJÓ.{mas} Suele ser código nuevo en {MODULO} sin su prueba, o una "
            "prueba que se borró: escriba la prueba que falta. El piso no se baja para "
            "pasar el gate."
        )
    sube = piso_para(medida)
    if sube > piso:
        return True, (
            f"{linea} Subió: el piso puede quedar en {_pct(sube)} con "
            "python tools/piso_de_cobertura.py --subir (y se sube en el mismo PR)."
        )
    return True, linea


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"El piso de cobertura de {MODULO}: compara la última medición con él."
    )
    parser.add_argument(
        "--subir",
        action="store_true",
        help="sube el piso a lo medido, menos el margen (nunca lo baja)",
    )
    args = parser.parse_args(argv)
    medida = medir(MEDICION, MODULO)
    guardado = leer_piso(ARCHIVO_DEL_PISO)
    if args.subir:
        if medida is None:
            print(veredicto(None, guardado)[1])
            return 1
        nuevo = piso_para(medida)
        if nuevo <= float(guardado["piso"]):
            print(
                f"El piso se queda en {_pct(float(guardado['piso']))}: lo medido "
                f"({_pct(medida.porcentaje)}) menos el margen no lo pasa. El piso solo sube."
            )
            return 0
        escribir_piso(nuevo, medida, ARCHIVO_DEL_PISO)
        print(f"Piso subido a {_pct(nuevo)} (medido {_pct(medida.porcentaje)}).")
        return 0
    pasa, mensaje = veredicto(medida, guardado)
    print(mensaje)
    return 0 if pasa else 1


if __name__ == "__main__":
    sys.exit(main())
