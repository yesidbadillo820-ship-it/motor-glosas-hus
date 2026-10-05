"""La bitácora sin choques: cada tema se anota en un archivo NUEVO de `bitacora/`.

POR QUÉ EXISTE (05-10-2026). Yesid: «corrige esto, que por más que se trabaje
en otras ramas no vuelva a salir conflictos». Cada chat escribía su entrada
en el MISMO sitio de `BITACORA.md` y de `CHANGELOG.md` (arriba del todo), así
que cuando dos ramas estaban abiertas a la vez, la segunda en fusionarse
salía en GitHub con «Esta rama tiene conflictos».

El 10-09 se puso `merge=union` en `.gitattributes` para que git juntara las
dos entradas solo. En el PC y en los chats funciona, pero GITHUB NO LO
APLICA. Se comprobó el 05-10 con el PR #867: GitHub lo marcaba con conflicto
y el mismo merge, hecho con git, salía limpio. Sin la regla, git choca en
BITACORA.md.

La salida es no escribir dos veces en el mismo renglón. Cada tema va en SU
archivo de `bitacora/`, con un nombre que nadie más usa. Dos archivos nuevos
distintos nunca chocan, ni en GitHub ni en ningún lado. De vez en cuando
este programa los pasa a `BITACORA.md` y a `CHANGELOG.md`, en un PR que solo
hace eso.

USO (sesión normal, desde la carpeta del repositorio):

    python tools/juntar_bitacora.py --nueva "tema corto"   crea el archivo del chat
    python tools/juntar_bitacora.py                        muestra qué se juntaría (no escribe)
    python tools/juntar_bitacora.py --juntar               lo pasa a BITACORA.md / CHANGELOG.md
                                                           y borra los archivos ya pasados

FORMATO DE CADA ARCHIVO (`bitacora/AAAA-MM-DD_HHMM_tema.md`):

    ### Título de lo trabajado (05-10, noche)

    Lo que se hizo, en español claro.

    #### PENDIENTE
    Lo que quedó esperando una decisión o un dato.   (opcional)

    #### LO QUE SIGUE
    Lo que hay que hacer ya mismo.                   (opcional)

    #### CHANGELOG
    El detalle técnico de los cambios.               (opcional)
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = RAIZ / "bitacora"
BITACORA = RAIZ / "BITACORA.md"
CHANGELOG = RAIZ / "CHANGELOG.md"

NOMBRE_VALIDO = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}_[a-z0-9][a-z0-9-]*\.md$")
SECCIONES = ("PENDIENTE", "LO QUE SIGUE", "CHANGELOG")

# Los renglones de BITACORA.md y CHANGELOG.md donde se pega cada parte.
ANCLA_FECHA = "**Última actualización:**"
ANCLA_PENDIENTE = "## 3) PENDIENTE"
ANCLA_SIGUE = "## 4) LO QUE SIGUE"
ANCLA_CHANGELOG = "# Registro de cambios"


class BitacoraError(ValueError):
    """Un archivo de la bitácora que no se puede juntar, dicho en claro."""


@dataclass
class Fragmento:
    archivo: Path
    titulo: str
    hecho: str
    pendiente: str = ""
    sigue: str = ""
    changelog: str = ""

    @property
    def fecha(self) -> str:
        """«2026-10-05_2240_x.md» → «05-10-2026», como la escribe la bitácora."""
        a, m, d = self.archivo.name[:10].split("-")
        return f"{d}-{m}-{a}"


# ─── Leer ────────────────────────────────────────────────────────────────


def leer_fragmento(archivo: Path) -> Fragmento:
    if not NOMBRE_VALIDO.match(archivo.name):
        raise BitacoraError(
            f"{archivo.name}: el nombre debe ser AAAA-MM-DD_HHMM_tema.md "
            "(minúsculas, sin tildes ni espacios). Use --nueva para crearlo."
        )
    lineas = archivo.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    if not lineas or not lineas[0].startswith("### "):
        raise BitacoraError(f"{archivo.name}: la primera línea debe ser el título («### …»).")
    titulo = lineas[0][4:].strip()
    if not titulo:
        raise BitacoraError(f"{archivo.name}: el título está vacío.")

    partes: dict[str, list[str]] = {"hecho": []}
    actual = "hecho"
    for linea in lineas[1:]:
        rotulo = linea.strip().upper()
        if rotulo.startswith("#### ") and rotulo[5:].strip() in SECCIONES:
            actual = rotulo[5:].strip()
            if actual in partes:
                raise BitacoraError(f"{archivo.name}: la sección «{actual}» está dos veces.")
            partes[actual] = []
            continue
        partes[actual].append(linea)

    texto = {k: "\n".join(v).strip() for k, v in partes.items()}
    if not texto["hecho"]:
        raise BitacoraError(f"{archivo.name}: falta lo que se hizo, debajo del título.")
    return Fragmento(
        archivo=archivo,
        titulo=titulo,
        hecho=texto["hecho"],
        pendiente=texto.get("PENDIENTE", ""),
        sigue=texto.get("LO QUE SIGUE", ""),
        changelog=texto.get("CHANGELOG", ""),
    )


def fragmentos(carpeta: Path | None = None) -> list[Fragmento]:
    """Los archivos por juntar, del más NUEVO al más viejo (así van arriba).

    La carpeta se toma al momento de usarla, no al cargar el programa: con
    `carpeta: Path = CARPETA` quedaba fija la del repositorio, y una prueba
    que la cambiaba terminó juntando —y borrando— un archivo real (05-10).
    """
    carpeta = carpeta or CARPETA
    if not carpeta.is_dir():
        return []
    archivos = sorted(
        (p for p in carpeta.glob("*.md") if p.name.lower() != "readme.md"),
        key=lambda p: p.name,
        reverse=True,
    )
    return [leer_fragmento(p) for p in archivos]


# ─── Juntar ──────────────────────────────────────────────────────────────


def _renglon(lineas: list[str], empieza: str, archivo: str) -> int:
    for i, linea in enumerate(lineas):
        if linea.startswith(empieza):
            return i
    raise BitacoraError(f"No encontré «{empieza}» en {archivo}: no se toca nada.")


def _pegar(lineas: list[str], despues_de: int, bloques: list[str]) -> list[str]:
    """Pega los bloques debajo del renglón indicado, con su renglón en blanco."""
    nuevo: list[str] = []
    for b in bloques:
        nuevo += b.split("\n") + [""]
    i = despues_de + 1
    while i < len(lineas) and not lineas[i].strip():
        i += 1
    return lineas[:i] + nuevo + lineas[i:]


def juntar_en_bitacora(texto: str, frags: list[Fragmento]) -> str:
    lineas = texto.split("\n")

    # Lo que se hizo: arriba de todo, debajo de la raya que sigue a la fecha.
    i_fecha = _renglon(lineas, ANCLA_FECHA, "BITACORA.md")
    lineas[i_fecha] = f"{ANCLA_FECHA} {frags[0].fecha}"
    i_raya = next((i for i in range(i_fecha + 1, len(lineas)) if lineas[i].strip() == "---"), None)
    if i_raya is None:
        raise BitacoraError("No encontré la raya «---» debajo de la fecha en BITACORA.md.")
    lineas = _pegar(lineas, i_raya, [f"### {f.titulo}\n\n{f.hecho}" for f in frags])

    pendientes = [f"### {f.titulo} — lo pendiente\n\n{f.pendiente}" for f in frags if f.pendiente]
    if pendientes:
        lineas = _pegar(lineas, _renglon(lineas, ANCLA_PENDIENTE, "BITACORA.md"), pendientes)

    siguen = [f"**{f.titulo} — ya mismo:**\n{f.sigue}" for f in frags if f.sigue]
    if siguen:
        i = _renglon(lineas, ANCLA_SIGUE, "BITACORA.md")
        # La nota «Se llamaba PARA MAÑANA…» queda primera: se pega debajo.
        j = i + 1
        while j < len(lineas) and (not lineas[j].strip() or lineas[j].startswith(">")):
            j += 1
        lineas = _pegar(lineas, j - 1, siguen)
    return "\n".join(lineas)


def juntar_en_changelog(texto: str, frags: list[Fragmento]) -> str:
    # Si la parte técnica trae su propio título («## Sesión 05-oct-2026 — …»),
    # se respeta; si no, lleva el del archivo.
    bloques = [
        f.changelog if f.changelog.startswith("## ") else f"## {f.titulo}\n\n{f.changelog}"
        for f in frags
        if f.changelog
    ]
    if not bloques:
        return texto
    lineas = texto.split("\n")
    return "\n".join(_pegar(lineas, _renglon(lineas, ANCLA_CHANGELOG, "CHANGELOG.md"), bloques))


# ─── Crear el archivo del chat ───────────────────────────────────────────


def _ahora() -> datetime:
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo("America/Bogota"))
    except Exception:  # noqa: BLE001 - un Windows sin la base de zonas usa su hora
        return datetime.now()


def _tema(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plano.lower()).strip("-")[:60] or "sesion"


def nueva(tema: str, carpeta: Path | None = None, ahora: datetime | None = None) -> Path:
    carpeta = carpeta or CARPETA
    ahora = ahora or _ahora()
    carpeta.mkdir(exist_ok=True)
    archivo = carpeta / f"{ahora:%Y-%m-%d_%H%M}_{_tema(tema)}.md"
    if archivo.exists():
        raise BitacoraError(f"Ya existe {archivo.name}: escriba en ese o use otro tema.")
    archivo.write_text(
        f"### {tema} ({ahora:%d-%m})\n\n"
        "Lo que se hizo, en español claro.\n\n"
        "#### PENDIENTE\n\n"
        "#### LO QUE SIGUE\n\n"
        "#### CHANGELOG\n",
        encoding="utf-8",
    )
    return archivo


# ─── Programa ────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--nueva", metavar="TEMA", help="crea el archivo de la bitácora de este chat")
    p.add_argument("--juntar", action="store_true", help="escribe y borra lo juntado")
    a = p.parse_args(argv)

    try:
        if a.nueva:
            print(f"Creado: {nueva(a.nueva).relative_to(RAIZ)}")
            return 0
        frags = fragmentos()
        if not frags:
            print("No hay nada por juntar: la carpeta bitacora/ está al día.")
            return 0
        bitacora = juntar_en_bitacora(BITACORA.read_text(encoding="utf-8"), frags)
        changelog = juntar_en_changelog(CHANGELOG.read_text(encoding="utf-8"), frags)
    except BitacoraError as e:
        print(f"NO SE JUNTÓ NADA. {e}")
        return 1

    print(f"{len(frags)} archivo(s) por juntar, del más nuevo al más viejo:")
    for f in frags:
        partes = [
            n
            for n, t in (("pendiente", f.pendiente), ("sigue", f.sigue), ("changelog", f.changelog))
            if t
        ]
        print(f"  · {f.archivo.name}: {f.titulo}" + (f"  [{', '.join(partes)}]" if partes else ""))
    if not a.juntar:
        print("\nNo se escribió nada. Para juntarlos: python tools/juntar_bitacora.py --juntar")
        return 0

    BITACORA.write_text(bitacora, encoding="utf-8")
    CHANGELOG.write_text(changelog, encoding="utf-8")
    for f in frags:
        f.archivo.unlink()
    print("\nListo: BITACORA.md y CHANGELOG.md quedaron al día y la carpeta, vacía.")
    print("Súbalo en un PR que no lleve nada más, para que no choque con otro.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
