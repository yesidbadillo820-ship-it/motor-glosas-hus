"""radiografia_botones.py — Los botones de las páginas del motor y qué los hace funcionar (B2, 27-11-2026).

POR QUÉ. El plan del fin de semana del 27-11-2026 (tareas B2 y B3) parte del
diagnóstico de ese día: 17 botones sin manejador y 34 marcados ROTO, en un
`artifacts/diagnostico/botones.csv` que no quedó en el repositorio. Esta herramienta
lo rehace con lo que se puede leer sin abrir un navegador.

QUÉ MIRA. Cada página (`static/*.html` y `static/v2/*.html`, sin lista: la que se
agregue mañana entra sola) con los scripts que de verdad carga (`<script src>`), y
los botones que hay en ella o que sus scripts pintan: `<button` dentro de un texto,
lo que tiene `role="button"` y los que el código crea con
`document.createElement('button')`. De cada botón dice cómo funciona:
  - en línea: trae su `onclick` (o `onchange`…), y la función existe en esa página;
  - ROTO: su `onclick` llama a una función que esa página no carga;
  - por su id: un script lo busca por su id (`getElementById`, `#id`);
  - por delegación: un script escucha por su clase o su `data-…`;
  - formulario: es `type="submit"` y envía el formulario;
  - por el código que lo crea: `createElement('button')`, y unas líneas después
    `.onclick =` o `.addEventListener('click', …)`;
  - sin manejador: nada de lo anterior. Puede ser decorativo, o puede estar muerto:
    lo dice una persona, botón por botón.
Lo que se lee aquí es una pista: un botón «sin manejador» se mira en la página.

LOS TRES PUNTOS CIEGOS QUE TENÍA (03-12-2026). Contaba 787 botones, y había más:
  - los 89 que llevan un dibujo adentro (un `<svg>`): solo veía el botón si su
    `</button>` estaba a menos de 120 letras, y esos se saltaban sin decir nada;
  - las páginas que no estaban en su lista de seis (`presentacion-ia.html`,
    `terapia-fisica-paciente-encamado.html`), y la que se agregara después;
  - los botones que el código crea con `createElement('button')` (9) y lo que se
    porta como botón con `role="button"` (2).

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
#: Dónde están las páginas. Sin lista fija (03-12-2026): la que se agregue entra sola.
PATRONES_DE_PAGINAS = ("static/*.html", "static/v2/*.html")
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
#: La etiqueta de apertura de un botón, o de lo que se porta como botón. Lo de adentro
#: se lee aparte, sin límite de largo: un botón con su dibujo pasa de 120 letras.
_RE_BOTON = re.compile(r"<button\b([^>]*)>", re.I)
_RE_ROL_BOTON = re.compile(
    r"<(?!button\b)([a-z][\w-]*)\b([^>]*\brole=\\?[\"']button\\?[\"'][^>]*)>", re.I
)
_RE_CREADO = re.compile(
    r"\b([A-Za-z_$][\w$]*)\s*=\s*document\.createElement\(\s*['\"]button['\"]\s*\)"
)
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


def paginas(raiz: Path = RAIZ) -> list[str]:
    """Las páginas del motor, sin lista fija."""
    salida: list[str] = []
    for patron in PATRONES_DE_PAGINAS:
        for p in sorted(raiz.glob(patron)):
            rel = p.relative_to(raiz).as_posix()
            if "/vendor/" not in rel and rel not in salida:
                salida.append(rel)
    return salida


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


def _hasta(texto: str, desde: int, lineas: int) -> str:
    """El texto desde `desde` hasta `lineas` renglones después."""
    fin = desde
    for _ in range(lineas):
        sig = texto.find("\n", fin + 1)
        fin = len(texto) if sig < 0 else sig
    return texto[desde:fin]


def _adentro(texto: str, desde: int, etiqueta: str = "button") -> str:
    """Lo que hay entre la apertura de un botón y su cierre (o el botón siguiente)."""
    cierre = texto.lower().find(f"</{etiqueta.lower()}>", desde)
    otro = _RE_BOTON.search(texto, desde)
    tope = min(x for x in (cierre, otro.start() if otro else -1, desde + 2000) if x >= 0)
    return texto[desde:tope]


def _creados(texto: str) -> list[tuple[int, str, str, str]]:
    """Los botones que el código crea: (posición, variable, cómo funciona, detalle)."""
    salida = []
    for m in _RE_CREADO.finditer(texto):
        var = re.escape(m.group(1))
        luego = _hasta(texto, m.end(), 25)
        conecta = re.search(
            rf"\b{var}\.(?:onclick\s*=|addEventListener\(\s*['\"]click['\"])", luego
        )
        if conecta:
            salida.append((m.start(), m.group(1), "por el código que lo crea", conecta.group(0)))
        elif re.search(rf"\b{var}\.type\s*=\s*['\"]submit['\"]", luego):
            salida.append((m.start(), m.group(1), "formulario", "envía el formulario"))
        else:
            salida.append((m.start(), m.group(1), "sin manejador", ""))
    return salida


def _rotulo_creado(texto: str, desde: int, var: str) -> str:
    luego = _hasta(texto, desde, 25)
    m = re.search(
        rf"\b{re.escape(var)}\.(?:textContent|title)\s*=\s*['\"]([^'\"]+)|"
        rf"\b{re.escape(var)}\.setAttribute\(\s*['\"]aria-label['\"]\s*,\s*['\"]([^'\"]+)",
        luego,
    )
    return _limpio(next((g for g in m.groups() if g), "")) if m else ""


def radiografia(raiz: Path = RAIZ) -> list[Boton]:
    botones: list[Boton] = []
    for rel in paginas(raiz):
        pagina = raiz / rel
        if not pagina.is_file():
            continue
        archivos = [pagina, *_scripts_de(pagina)]
        textos = {a: a.read_text(encoding="utf-8") for a in archivos}
        js = "\n".join(textos.values())
        defs = _definidas(js)
        for archivo, texto in textos.items():
            nombre = archivo.relative_to(raiz).as_posix()
            etiquetas = [(m, "button", m.group(1)) for m in _RE_BOTON.finditer(texto)]
            etiquetas += [(m, m.group(1), m.group(2)) for m in _RE_ROL_BOTON.finditer(texto)]
            for m, etiqueta, crudo in etiquetas:
                attrs = {k.lower(): v for k, v in _RE_ATRIB.findall(crudo)}
                adentro = _adentro(texto, m.end(), etiqueta)
                despues = _hasta(texto, m.end() + len(adentro), _LINEAS_DESPUES)
                como, detalle = _como_funciona(attrs, crudo, js, defs, despues)
                botones.append(
                    Boton(
                        pagina=rel,
                        archivo=nombre,
                        linea=texto.count("\n", 0, m.start()) + 1,
                        texto=_limpio(adentro)
                        or attrs.get("title", "")
                        or attrs.get("aria-label", ""),
                        como=como,
                        detalle=detalle,
                    )
                )
            for pos, var, como, detalle in _creados(texto):
                botones.append(
                    Boton(
                        pagina=rel,
                        archivo=nombre,
                        linea=texto.count("\n", 0, pos) + 1,
                        texto=_rotulo_creado(texto, pos, var) or var,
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
