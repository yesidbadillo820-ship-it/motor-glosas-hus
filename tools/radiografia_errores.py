"""radiografia_errores.py — Dónde se atrapa un error y no se hace nada (A1, 27-11-2026).

POR QUÉ. El plan del fin de semana del 27-11-2026 (tarea A1) parte de una cuenta:
en `app/` y `tools/` hay sitios donde el código atrapa un error y lo calla. Una
glosa que no subió y nadie supo, un dictamen incompleto que sale como completo, una
semilla que no cargó y el arranque no lo dijo. Sin la lista no se puede arreglar
nada de lo demás (A2 a A5).

QUÉ CUENTA. Un «error tragado» es un `except` cuyo cuerpo no hace nada que se vea:
solo `pass`, `...`, `continue` o un texto suelto. Se lee con `ast`, no con grep:
así un `pass` de un `if` no se confunde con el de un `except`. Un `except` que
registra el error, lo vuelve a lanzar, devuelve algo o cambia una variable no
cuenta: eso ya es una decisión, buena o mala, pero no es silencio.

LA CLASE. Por el nombre de la función que lo contiene (y del archivo, si no hay
función), para revisarla a mano una vez:
  - radicacion: sube o confirma algo en un portal o en el libro de radicación;
  - estado: cambia el estado de una glosa (transiciones, marcar, guardar);
  - plata: mueve o reporta dinero (valores, tarifas, pagos, liquidaciones);
  - adorno: si falla, no pasa nada (cerrar, limpiar, mostrar, registrar).
La clase automática es una pista. La que vale es la que se revisa a mano.

LA RAZÓN (A5, 27-11-2026). Un except mudo que de verdad es de adorno lleva su razón
escrita en el mismo except o en su primera línea: `pass  # adorno: si falla, no pasa
nada (cerrar el navegador)`. La prueba de guardia
(`tests/test_calidad/test_sin_errores_tragados.py`) deja pasar esos y los que ya
estaban en la lista conocida; cualquier otro except mudo nuevo la hace fallar.

USO
    python tools/radiografia_errores.py
        deja artifacts/revisar/errores_tragados.csv y dice cuántos hay por archivo.
    python tools/radiografia_errores.py --raiz <carpeta> --salida <archivo.csv>
        lo mismo sobre otra copia del repositorio (por ejemplo, la base medida).
    python tools/radiografia_errores.py --lista-conocida tests/test_calidad/errores_tragados_conocidos.json
        rehace la lista conocida. Solo cuando se revisaron y bajaron: nunca para
        esconder uno nuevo.

No toca ningún archivo del motor. Tarda unos segundos.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETAS = ("app", "tools")
SALIDA = RAIZ / "artifacts" / "revisar" / "errores_tragados.csv"
#: Lo que no es código del motor: caché, copias de terceros y entornos.
_FUERA = {"__pycache__", "node_modules", ".venv", "venv", "site-packages"}

CLASES = ("radicacion", "estado", "plata", "adorno")
#: Las pistas de cada clase, en el nombre de la función o del archivo. Gana la primera
#: que aparezca en este orden: subir a un portal pesa más que mover plata.
_PISTAS = {
    "radicacion": (
        "radic",
        "subir",
        "portal",
        "cargar",
        "cargue",
        "enviar",
        "guardar_respuesta",
        "guardar_fila",
        "responder",
        "adjunt",
        "confirmar",
        "reclamar",
        "horus",
        "simed",
        "coosalud",
        "dgh",
        "genesis",
    ),
    "estado": (
        "estado",
        "workflow",
        "transic",
        "marcar",
        "guardar",
        "commit",
        "persist",
        "actualizar",
        "veredicto",
        "liberar",
        "cerrar_glosa",
    ),
    "plata": (
        "valor",
        "plata",
        "pesos",
        "tarifa",
        "liquid",
        "factur",
        "pago",
        "monto",
        "acepta",
        "objetado",
        "cop",
        "soat",
        "copago",
        "saldo",
    ),
}


@dataclass
class Tragado:
    archivo: str
    linea: int
    funcion: str
    excepcion: str
    cuerpo: str
    clase: str
    #: Lo que dice «# adorno: …» en el except o en su primera línea (A5, 27-11-2026).
    #: None si no lo dice: ese except no está revisado.
    razon: str | None = None


_RE_ADORNO = re.compile(r"#.*?\badorno:\s*(.*)$")


def _razon_de_adorno(lineas: list[str], nodo: ast.ExceptHandler) -> str | None:
    """La razón escrita del except mudo de adorno, o None si no la tiene.

    Se busca en toda la cabecera del except y en la primera línea del cuerpo. El 28-11-2026
    el formateador (ruff) partió en tres renglones los except con la razón larga
    («except (\n    Exception\n):  # adorno: …»), y la razón quedó en el renglón del
    paréntesis, que antes no se miraba: 13 except con su razón contaban como sin revisar.
    """
    ultimo = nodo.body[0].lineno if nodo.body else nodo.lineno
    for n in range(nodo.lineno, ultimo + 1):
        if 0 < n <= len(lineas):
            m = _RE_ADORNO.search(lineas[n - 1])
            if m:
                return m.group(1).strip()
    return None


def _es_silencio(nodo: ast.stmt) -> bool:
    """¿Esta sentencia no hace nada que se vea?"""
    if isinstance(nodo, (ast.Pass, ast.Continue)):
        return True
    # `...` o un texto suelto (un comentario hecho cadena).
    return isinstance(nodo, ast.Expr) and isinstance(nodo.value, ast.Constant)


def _cuerpo(nodo: ast.ExceptHandler) -> str:
    partes = []
    for s in nodo.body:
        if isinstance(s, ast.Pass):
            partes.append("pass")
        elif isinstance(s, ast.Continue):
            partes.append("continue")
        else:
            partes.append("...")
    return "; ".join(partes)


def clase_de(funcion: str, archivo: str) -> str:
    """La clase que sugiere el nombre de la función (o del archivo, si no hay función)."""
    for nombre in (funcion, Path(archivo).stem):
        n = (nombre or "").lower()
        if not n or n == "<módulo>":
            continue
        for clase in ("radicacion", "estado", "plata"):
            if any(p in n for p in _PISTAS[clase]):
                return clase
    return "adorno"


class _Lector(ast.NodeVisitor):
    def __init__(self, archivo: str, lineas: list[str] | None = None) -> None:
        self.archivo = archivo
        self.lineas = lineas or []
        self.pila: list[str] = []
        self.hallados: list[Tragado] = []

    def _con_nombre(self, nodo: ast.AST, nombre: str) -> None:
        self.pila.append(nombre)
        self.generic_visit(nodo)
        self.pila.pop()

    def visit_FunctionDef(self, nodo: ast.FunctionDef) -> None:  # noqa: N802
        self._con_nombre(nodo, nodo.name)

    def visit_AsyncFunctionDef(self, nodo: ast.AsyncFunctionDef) -> None:  # noqa: N802
        self._con_nombre(nodo, nodo.name)

    def visit_ClassDef(self, nodo: ast.ClassDef) -> None:  # noqa: N802
        self._con_nombre(nodo, nodo.name)

    def visit_ExceptHandler(self, nodo: ast.ExceptHandler) -> None:  # noqa: N802
        if nodo.body and all(_es_silencio(s) for s in nodo.body):
            funcion = ".".join(self.pila) or "<módulo>"
            self.hallados.append(
                Tragado(
                    archivo=self.archivo,
                    linea=nodo.lineno,
                    funcion=funcion,
                    excepcion=ast.unparse(nodo.type) if nodo.type is not None else "(todas)",
                    cuerpo=_cuerpo(nodo),
                    clase=clase_de(self.pila[-1] if self.pila else "", self.archivo),
                    razon=_razon_de_adorno(self.lineas, nodo),
                )
            )
        self.generic_visit(nodo)


def archivos_de(raiz: Path) -> list[Path]:
    salida = []
    for carpeta in CARPETAS:
        base = raiz / carpeta
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            if not _FUERA.intersection(p.relative_to(raiz).parts):
                salida.append(p)
    return salida


def radiografia(raiz: Path = RAIZ) -> list[Tragado]:
    """Todos los errores tragados de `app/` y `tools/`, en orden de archivo y línea."""
    hallados: list[Tragado] = []
    for p in archivos_de(raiz):
        try:
            fuente = p.read_text(encoding="utf-8")
            arbol = ast.parse(fuente, filename=str(p))
        except (SyntaxError, UnicodeDecodeError) as e:
            print(f"  [!] no se pudo leer {p.relative_to(raiz)}: {e}", file=sys.stderr)
            continue
        lector = _Lector(p.relative_to(raiz).as_posix(), fuente.splitlines())
        lector.visit(arbol)
        hallados.extend(lector.hallados)
    return hallados


def sin_razon_por_funcion(hallados: list[Tragado]) -> dict[str, int]:
    """Cuántos except mudos SIN su «# adorno: …» hay en cada función (`archivo::función`).

    Es lo que vigila la prueba de guardia (A5): por función y no por línea, porque las
    líneas se corren con cualquier cambio de arriba.
    """
    conteo = Counter(f"{t.archivo}::{t.funcion}" for t in hallados if t.razon is None)
    return dict(sorted(conteo.items()))


def guardar(hallados: list[Tragado], salida: Path) -> None:
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            ["archivo", "linea", "funcion", "excepcion", "cuerpo", "clase", "razon", "revisado"]
        )
        for t in hallados:
            w.writerow(
                [t.archivo, t.linea, t.funcion, t.excepcion, t.cuerpo, t.clase, t.razon or "", ""]
            )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--raiz", type=Path, default=RAIZ, help="la copia del repositorio a medir")
    p.add_argument(
        "--salida", type=Path, default=None, help="el CSV (por defecto, artifacts/revisar/)"
    )
    p.add_argument("--top", type=int, default=15, help="cuántos archivos mostrar")
    p.add_argument(
        "--lista-conocida",
        type=Path,
        default=None,
        help="escribe aquí la lista de los que todavía no tienen su razón, por función "
        "(la que lee la prueba de guardia, A5)",
    )
    a = p.parse_args(argv)
    inicio = time.perf_counter()
    raiz = a.raiz.resolve()
    hallados = radiografia(raiz)
    salida = a.salida or (raiz / "artifacts" / "revisar" / "errores_tragados.csv")
    guardar(hallados, salida)
    por_archivo = Counter(t.archivo for t in hallados)
    por_clase = Counter(t.clase for t in hallados)
    con_razon = sum(1 for t in hallados if t.razon is not None)
    print(f"Errores tragados en app/ y tools/: {len(hallados)}")
    print(f"Con su razón de adorno escrita: {con_razon} · sin revisar: {len(hallados) - con_razon}")
    print("Por clase: " + " · ".join(f"{c} {por_clase.get(c, 0)}" for c in CLASES))
    if a.lista_conocida is not None:
        a.lista_conocida.parent.mkdir(parents=True, exist_ok=True)
        a.lista_conocida.write_text(
            json.dumps(sin_razon_por_funcion(hallados), ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        print(f"Lista conocida: {a.lista_conocida}")
    print(f"Los {a.top} archivos con más:")
    for archivo, n in por_archivo.most_common(a.top):
        print(f"  {n:4}  {archivo}")
    print(f"Lista: {salida}")
    print(f"Tardó {time.perf_counter() - inicio:.1f} s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
