"""radiografia_botones.py — Los botones de las páginas del motor y qué los hace funcionar (B2, 27-11-2026).

POR QUÉ. El plan del fin de semana del 27-11-2026 (tareas B2 y B3) parte del
diagnóstico de ese día: 17 botones sin manejador y 34 marcados ROTO, en un
`artifacts/diagnostico/botones.csv` que no quedó en el repositorio. Esta herramienta
lo rehace con lo que se puede leer sin abrir un navegador.

QUÉ MIRA. Cada página (`static/*.html`) con los scripts que de verdad carga
(`<script src>`), y los botones que hay en ella o que sus scripts pintan
(`<button` dentro de un texto). De cada botón dice cómo funciona:
  - en línea: trae su `onclick` (o `onchange`…), y la función existe en esa página;
  - ROTO: su `onclick` llama a una función que esa página no carga;
  - por su id: un script lo busca por su id (`getElementById`, `#id`);
  - por delegación: un script escucha por su clase o su `data-…`;
  - formulario: es `type="submit"` y envía el formulario;
  - sin manejador: nada de lo anterior. Puede ser decorativo, o puede estar muerto:
    lo dice una persona, botón por botón.
Lo que se lee aquí es una pista: un botón «sin manejador» se mira en la página.

USO
    python tools/radiografia_botones.py
        deja artifacts/revisar/botones.csv y dice cuántos hay de cada clase.

No toca ningún archivo del motor.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAGINAS = (
    "static/index.html",
    "static/v2.html",
    "static/preauditoria.html",
    "static/importar-masiva.html",
    "static/importar-recepcion.html",
    "static/glosas-a-tiempo.html",
)
#: Lo que el navegador ya trae: no es una función del motor que pueda faltar.
NATIVAS = {
    "alert",
    "confirm",
    "prompt",
    "setTimeout",
    "clearTimeout",
    "fetch",
    "parseInt",
    "parseFloat",
    "String",
    "Number",
    "Array",
    "Object",
    "Boolean",
    "Date",
    "encodeURIComponent",
    "decodeURIComponent",
    "open",
    "print",
    "if",
    "void",
    "typeof",
    "event",
}
_RE_SCRIPT = re.compile(r'<script[^>]*\bsrc="(/static/[^"]+)"')
_RE_BOTON = re.compile(r"<button\b([^>]*)>(.{0,120}?)</button>", re.S | re.I)
_RE_ATRIB = re.compile(r"([\w:-]+)\s*=\s*\\?[\"']([^\"'\\]*)")
#: Un `data-…` sin valor (`<button data-cancelar>`): el motor los usa como marca.
_RE_DATA_SUELTO = re.compile(r"(?:^|\s)(data-[\w-]+)(?=[\s'\"+/]|$)")
_RE_EN_LINEA = re.compile(r"\bon(?:click|change|input|submit|keydown|keyup|mousedown)\s*=", re.I)
#: El contenedor que, justo después de pintarlo, busca su botón y lo conecta.
_RE_CONTENEDOR = re.compile(r"querySelector(?:All)?\(\s*['\"][^'\"]*\bbutton\b")
_LINEAS_DESPUES = 15


@dataclass
class Boton:
    pagina: str
    archivo: str
    linea: int
    texto: str
    como: str
    detalle: str


def _definidas(texto: str) -> set[str]:
    d = set(re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(", texto))
    d |= set(re.findall(r"\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=", texto))
    d |= set(re.findall(r"\bwindow\.([A-Za-z_$][\w$]*)\s*=", texto))
    d |= set(re.findall(r"\bwindow\[['\"]([A-Za-z_$][\w$]*)['\"]\]\s*=", texto))
    return d


def _scripts_de(pagina: Path) -> list[Path]:
    salida = []
    for src in _RE_SCRIPT.findall(pagina.read_text(encoding="utf-8")):
        p = RAIZ / src.lstrip("/")
        if p.is_file() and "/vendor/" not in src:
            salida.append(p)
    return salida


def _limpio(texto: str) -> str:
    sin_html = re.sub(r"<[^>]+>|\$\{[^}]*\}|&\w+;", " ", texto)
    return " ".join(sin_html.split())[:60]


def _como_funciona(
    attrs: dict[str, str], crudo: str, js: str, defs: set[str], despues: str = ""
) -> tuple[str, str]:
    if _RE_EN_LINEA.search(crudo):
        codigo = " ".join(v for k, v in attrs.items() if k.lower().startswith("on"))
        faltan = sorted(
            {
                fn
                for fn in re.findall(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(", codigo)
                if fn not in NATIVAS and fn not in defs
            }
        )
        if faltan:
            return "ROTO", "llama a lo que la página no carga: " + ", ".join(faltan)
        return "en línea", codigo[:80]
    if attrs.get("type", "").lower() == "submit":
        return "formulario", "envía el formulario"
    ident = attrs.get("id", "")
    if ident and "${" not in ident:
        if re.search(
            r"getElementById\(\s*['\"`]"
            + re.escape(ident)
            + r"['\"`]|['\"`]#"
            + re.escape(ident)
            + r"\b",
            js,
        ):
            return "por su id", ident
    datos = [k for k in attrs if k.startswith("data-")] + _RE_DATA_SUELTO.findall(crudo)
    for k in datos:
        if re.search(r"\[" + re.escape(k) + r"\b", js):
            return "por delegación", k
    for clase in attrs.get("class", "").split():
        if "${" in clase or len(clase) < 3:
            continue
        if re.search(r"['\"`][^'\"`]*\." + re.escape(clase) + r"\b", js):
            return "por delegación", "." + clase
    if _RE_CONTENEDOR.search(despues):
        return "por el contenedor", "lo conecta el código que lo pinta, justo después"
    return "sin manejador", ""


def radiografia(raiz: Path = RAIZ) -> list[Boton]:
    botones: list[Boton] = []
    for rel in PAGINAS:
        pagina = raiz / rel
        if not pagina.is_file():
            continue
        archivos = [pagina, *_scripts_de(pagina)]
        textos = {a: a.read_text(encoding="utf-8") for a in archivos}
        js = "\n".join(textos.values())
        defs = _definidas(js)
        for archivo, texto in textos.items():
            for m in _RE_BOTON.finditer(texto):
                crudo = m.group(1)
                attrs = {k.lower(): v for k, v in _RE_ATRIB.findall(crudo)}
                fin = m.end()
                for _ in range(_LINEAS_DESPUES):
                    sig = texto.find("\n", fin + 1)
                    fin = len(texto) if sig < 0 else sig
                como, detalle = _como_funciona(attrs, crudo, js, defs, texto[m.end() : fin])
                botones.append(
                    Boton(
                        pagina=rel,
                        archivo=archivo.relative_to(raiz).as_posix(),
                        linea=texto.count("\n", 0, m.start()) + 1,
                        texto=_limpio(m.group(2))
                        or attrs.get("title", "")
                        or attrs.get("aria-label", ""),
                        como=como,
                        detalle=detalle,
                    )
                )
    return botones


def guardar(botones: list[Boton], salida: Path) -> None:
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pagina", "archivo", "linea", "texto", "como", "detalle", "revisado"])
        for b in botones:
            w.writerow([b.pagina, b.archivo, b.linea, b.texto, b.como, b.detalle, ""])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--raiz", type=Path, default=RAIZ)
    p.add_argument("--salida", type=Path, default=None)
    a = p.parse_args(argv)
    raiz = a.raiz.resolve()
    botones = radiografia(raiz)
    salida = a.salida or (raiz / "artifacts" / "revisar" / "botones.csv")
    guardar(botones, salida)
    print(f"Botones en las páginas del motor: {len(botones)}")
    for como, n in Counter(b.como for b in botones).most_common():
        print(f"  {n:5}  {como}")
    print(f"Lista: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
