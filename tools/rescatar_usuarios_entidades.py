"""rescatar_usuarios_entidades.py — Saca los usuarios de portal del repositorio.

El 04-11-2026 se encontró que `tools/suite_cartera_hus/config/entidades.json`
tenía **53 usuarios de portal** escritos dentro. Las claves no: ningún campo
de clave traía valor, y las que alguien había escrito dentro de una nota ya
estaban tapadas por el importador. La regla del proyecto, eso sí, es clara:
«Nunca commitear usuarios ni contraseñas», y los usuarios cuentan. Yesid lo
decidió el mismo día: «Quítelos ya del archivo».

La ficha del repositorio quedó sin ellos. Este bot los **rescata** para el PC
de cartera, leyéndolos del commit anterior, y los deja en el archivo local que
no se versiona, el mismo que ya usa la Suite para las claves:

    config/entidades.credenciales.json

OJO, lo que este bot NO hace
---------------------------
Quitarlos del archivo de hoy **no los borra del historial de git**: siguen en
los commits viejos y cualquiera con acceso al repositorio los puede sacar.
Limpiar el historial es otra operación, que reescribe todo y rompe las copias
de los demás. Esa la decide Yesid aparte.

USO (PC de cartera, sesión normal, sin administrador)::

    cd C:\\motor-glosas\\repo
    py tools\\rescatar_usuarios_entidades.py
    py tools\\rescatar_usuarios_entidades.py --simulacro

Nunca escribe un usuario ni una clave en la pantalla: solo dice cuántos.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FICHA = "tools/suite_cartera_hus/config/entidades.json"
#: El archivo local de la Suite, que NO se versiona (`CLAUDE.md`, «Secretos»).
DESTINO = RAIZ / "config" / "entidades.credenciales.json"
#: El commit que todavía los tenía. Se puede cambiar con --desde.
POR_DEFECTO = "HEAD~1"
CAMPOS = ("usuario", "contrasena", "clave", "credenciales")


def ficha_de(commit: str) -> dict:
    """La ficha de entidades tal como estaba en ese commit."""
    salida = subprocess.run(
        ["git", "-C", str(RAIZ), "show", f"{commit}:{FICHA}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if salida.returncode != 0:
        detalle = (salida.stderr or "").strip()
        raise SystemExit(f"ERROR: no pude leer la ficha de {commit}: {detalle}")
    return json.loads(salida.stdout)


def recoger(nodo, camino: str = "") -> dict[str, str]:
    """Los campos sensibles con algo escrito, por su camino dentro del archivo.

    Devuelve {camino: valor}. El valor NO se imprime nunca.
    """
    encontrados: dict[str, str] = {}
    if isinstance(nodo, dict):
        for clave, valor in nodo.items():
            paso = f"{camino}.{clave}" if camino else str(clave)
            if clave in CAMPOS and isinstance(valor, str) and valor.strip():
                encontrados[paso] = valor
            else:
                encontrados.update(recoger(valor, paso))
    elif isinstance(nodo, list):
        for i, valor in enumerate(nodo):
            encontrados.update(recoger(valor, f"{camino}[{i}]"))
    return encontrados


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--desde", default=POR_DEFECTO, help=f"Commit a leer (por defecto {POR_DEFECTO})"
    )
    p.add_argument("--salida", type=Path, default=DESTINO, help="Dónde dejarlos")
    p.add_argument("--simulacro", action="store_true", help="Solo cuenta; no escribe nada")
    args = p.parse_args(argv)

    hallados = recoger(ficha_de(args.desde))
    print(f"En {args.desde} había {len(hallados)} usuario(s) de portal guardado(s).")
    if not hallados:
        print("Nada que rescatar: esa versión ya estaba limpia.")
        return 0
    if args.simulacro:
        print("Simulacro: no se escribió nada.")
        return 0

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    anterior = {}
    if args.salida.exists():
        with open(args.salida, encoding="utf-8") as f:
            anterior = json.load(f)
    # Lo que ya estuviera ahí manda: no se pisa lo que el auditor escribió.
    nuevos = {k: v for k, v in hallados.items() if k not in anterior}
    anterior.update(nuevos)
    args.salida.write_text(
        json.dumps(anterior, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Guardados {len(nuevos)} nuevo(s) en: {args.salida}")
    print(f"Ya estaban y no se tocaron: {len(hallados) - len(nuevos)}")
    print("\nOJO: ese archivo NO se sube al repositorio. Y esto no los borra del")
    print("historial de git: siguen en los commits viejos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
