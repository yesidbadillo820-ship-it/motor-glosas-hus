"""Lo que las páginas del motor traen escrito «en línea»: el inventario para la CSP.

**Qué es.** La Fase 3.1 del plan de la auditoría del motor que hizo Yesid el 07-12-2026
(`docs/AUDITORIA_DEL_MOTOR_07122026.md`): «Inventario de scripts y estilos en línea de
index.html y v2. Lista cerrada, con dueño».

La CSP (Content-Security-Policy) es la defensa del navegador contra un script ajeno que
se cuele en la página y se lleve la sesión (hallazgo 4.2). El motor no la tiene porque
sus páginas traen JavaScript y estilos escritos dentro del HTML: un `<script>` sin
archivo, un `onclick="…"`, un `style="…"`. Una CSP estricta los bloquea todos, y una con
`unsafe-inline` no protege. Antes de ponerla hay que saber cuántos son y dónde están:
eso cuenta esta herramienta, archivo por archivo (el «dueño» es el archivo).

Solo lee: no cambia ninguna página.

    python tools/inventario_en_linea.py            la tabla
    python tools/inventario_en_linea.py --json     lo mismo, en JSON
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

RAIZ = Path(__file__).resolve().parents[1]

#: Las páginas que sirve el motor, y el JavaScript de la página nueva.
CARPETAS = (("static", "*.html"), ("static", "*.js"), ("static/v2", "*.js"))

_SCRIPT = re.compile(r"<script\b([^>]*)>", re.I)
_TIENE_SRC = re.compile(r"\bsrc\s*=", re.I)
_MANEJADOR = re.compile(r"""\son[a-z]+\s*=\s*["']""", re.I)
_ESTILO_ATRIBUTO = re.compile(r"""\sstyle\s*=\s*["']""", re.I)
_BLOQUE_ESTILO = re.compile(r"<style\b", re.I)
_JAVASCRIPT_URL = re.compile(r"""(?:href|src|action)\s*=\s*["']\s*javascript:""", re.I)
_EVAL = re.compile(r"\beval\s*\(|\bnew\s+Function\s*\(")
_ORIGEN_EXTERNO = re.compile(
    r"""<(?:script|link)\b[^>]*\b(?:src|href)\s*=\s*["'](https?://[^/"']+)""", re.I
)
# En el JavaScript: lo que se arma con HTML dentro de un texto (cuenta como en línea
# cuando llega a la página).
_MANEJADOR_EN_TEXTO = re.compile(r"""on[a-z]+\s*=\s*\\?["']""", re.I)


@dataclass
class Archivo:
    """Lo que trae un archivo."""

    ruta: str
    scripts_en_linea: int = 0
    manejadores_en_linea: int = 0
    estilos_en_atributo: int = 0
    bloques_de_estilo: int = 0
    urls_javascript: int = 0
    eval_o_function: int = 0
    origenes_externos: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return (
            self.scripts_en_linea
            + self.manejadores_en_linea
            + self.estilos_en_atributo
            + self.bloques_de_estilo
            + self.urls_javascript
            + self.eval_o_function
        )


def contar(ruta: Path, raiz: Path = RAIZ) -> Archivo:
    texto = ruta.read_text(encoding="utf-8", errors="ignore")
    a = Archivo(ruta=ruta.relative_to(raiz).as_posix())
    if ruta.suffix == ".html":
        a.scripts_en_linea = sum(
            1 for m in _SCRIPT.finditer(texto) if not _TIENE_SRC.search(m.group(1))
        )
        a.manejadores_en_linea = len(_MANEJADOR.findall(texto))
        a.origenes_externos = sorted(set(_ORIGEN_EXTERNO.findall(texto)))
    else:
        a.manejadores_en_linea = len(_MANEJADOR_EN_TEXTO.findall(texto))
    a.estilos_en_atributo = len(_ESTILO_ATRIBUTO.findall(texto))
    a.bloques_de_estilo = len(_BLOQUE_ESTILO.findall(texto))
    a.urls_javascript = len(_JAVASCRIPT_URL.findall(texto))
    a.eval_o_function = len(_EVAL.findall(texto))
    return a


def inventario(raiz: Path = RAIZ) -> list[Archivo]:
    archivos: list[Archivo] = []
    for carpeta, patron in CARPETAS:
        for ruta in sorted((raiz / carpeta).glob(patron)):
            archivos.append(contar(ruta, raiz))
    return archivos


def tabla(archivos: list[Archivo]) -> str:
    filas = [
        "Lo que las páginas traen en línea (lo que una CSP estricta bloquearía)",
        "",
        f"{'archivo':45s} {'scripts':>8s} {'onclick…':>9s} {'style=':>7s} "
        f"{'<style>':>8s} {'js:':>4s} {'eval':>5s}  orígenes de afuera",
    ]
    for a in sorted(archivos, key=lambda x: -x.total):
        filas.append(
            f"{a.ruta:45s} {a.scripts_en_linea:8d} {a.manejadores_en_linea:9d} "
            f"{a.estilos_en_atributo:7d} {a.bloques_de_estilo:8d} {a.urls_javascript:4d} "
            f"{a.eval_o_function:5d}  {', '.join(a.origenes_externos) or '—'}"
        )
    total = Archivo(ruta="TOTAL")
    for a in archivos:
        total.scripts_en_linea += a.scripts_en_linea
        total.manejadores_en_linea += a.manejadores_en_linea
        total.estilos_en_atributo += a.estilos_en_atributo
        total.bloques_de_estilo += a.bloques_de_estilo
        total.urls_javascript += a.urls_javascript
        total.eval_o_function += a.eval_o_function
    filas.append(
        f"{'TOTAL':45s} {total.scripts_en_linea:8d} {total.manejadores_en_linea:9d} "
        f"{total.estilos_en_atributo:7d} {total.bloques_de_estilo:8d} {total.urls_javascript:4d} "
        f"{total.eval_o_function:5d}"
    )
    return "\n".join(filas)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cuenta lo que las páginas del motor traen en línea (Fase 3.1)."
    )
    parser.add_argument("--json", action="store_true", help="la salida en JSON")
    args = parser.parse_args(argv)
    archivos = inventario()
    if args.json:
        print(
            json.dumps(
                [dict(asdict(a), total=a.total) for a in archivos], ensure_ascii=False, indent=2
            )
        )
    else:
        print(tabla(archivos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
