"""juntar_pendientes.py — Todos los PENDIENTE de la bitácora en un solo archivo (E2, 27-11-2026).

POR QUÉ. Cada chat deja lo que quedó pendiente en su propio archivo de `bitacora/`, en
la sección «#### PENDIENTE». Son cientos de archivos: para saber qué falta hay que
abrirlos uno por uno. Este programa los junta en un solo archivo, con la fecha y el tema
de cada uno, del más nuevo al más viejo.

Solo LEE la bitácora: no la cambia, no la junta en BITACORA.md (eso es
`tools/juntar_bitacora.py --juntar`) y no decide qué ya se hizo.

DÓNDE QUEDA. Fuera del repositorio, porque el autodespliegue del PC deja la copia del
motor igual a GitHub y borraría lo que se guarde adentro:
- en el PC de cartera: `D:\\USUARIO CARTERA\\Documents\\PENDIENTES DEL MOTOR\\`
  (las rutas de G-10);
- en otro equipo: la carpeta `PENDIENTES DEL MOTOR` de la carpeta del usuario.
Con `--salida` se escoge otro archivo, siempre fuera del repositorio.

USO
    cd C:\\motor-glosas\\repo
    python tools\\juntar_pendientes.py
    python tools\\juntar_pendientes.py --salida "D:\\USUARIO CARTERA\\Documents\\pendientes.md"

PERMISOS: sesión normal. No toca portales, ni la base, ni claves.

No incluye las notas que están en ramas sin fusionar (las de OpenCode, `opencode/*`) ni
lo que ya se pasó a BITACORA.md.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

_AQUI = str(Path(__file__).resolve().parent)
if _AQUI not in sys.path:
    sys.path.append(_AQUI)  # al final: así no tapa ningún otro módulo

from juntar_bitacora import CARPETA, RAIZ, BitacoraError, leer_fragmento  # noqa: E402

#: Las rutas de G-10 (docs/DECISIONES_DEL_AUDITOR.md): lo del PC va en Documents.
DOCUMENTOS_DEL_PC = Path(r"D:\USUARIO CARTERA\Documents")
NOMBRE_DE_LA_CARPETA = "PENDIENTES DEL MOTOR"

#: «#### PENDIENTE» y sus variantes («#### PENDIENTE (segundo piloto)», 09-11-2026).
_TITULO_PENDIENTE = re.compile(r"^\s{0,3}####\s+PENDIENTE\b(.*)$", re.IGNORECASE)
#: Cualquier otro título de nivel 1 a 4 cierra el pendiente.
_OTRO_TITULO = re.compile(r"^\s{0,3}#{1,4}\s")


def bloques_pendientes(texto: str) -> list[tuple[str, str]]:
    """Cada «#### PENDIENTE…» del archivo, con lo que dice debajo hasta el próximo título.

    Devuelve (lo que sigue a «PENDIENTE» en el título, el texto). Se lee así, y no con la
    sección del lector de la bitácora, porque ese lector deja dentro del pendiente lo que
    venga después con otro título («#### REVISIÓN EN CONTRA (28-10)»), y no ve los
    pendientes que llevan algo más en el título.
    """
    bloques: list[tuple[str, list[str]]] = []
    dentro = False
    for linea in texto.replace("\r\n", "\n").split("\n"):
        titulo = _TITULO_PENDIENTE.match(linea)
        if titulo:
            bloques.append((titulo.group(1).strip(), []))
            dentro = True
        elif _OTRO_TITULO.match(linea):
            dentro = False
        elif dentro:
            bloques[-1][1].append(linea)
    textos = [(rotulo, "\n".join(lineas).strip()) for rotulo, lineas in bloques]
    return [(rotulo, texto) for rotulo, texto in textos if texto]


@dataclass
class Pendiente:
    fecha: str  # DD-MM-AAAA, la del nombre del archivo
    hora: str  # HH:MM
    tema: str
    archivo: str  # bitacora/<nombre>
    bloques: list[tuple[str, str]]  # (lo que sigue a «PENDIENTE» en el título, el texto)

    @property
    def texto(self) -> str:
        return "\n\n".join(
            f"**PENDIENTE {rotulo}**\n\n{texto}" if rotulo else texto
            for rotulo, texto in self.bloques
        )


@dataclass
class Lectura:
    pendientes: list[Pendiente]
    sin_pendiente: int
    ilegibles: list[str]  # «archivo: por qué», para que no se pierdan callados


def leer_pendientes(carpeta: Path | None = None) -> Lectura:
    """Los PENDIENTE de cada archivo, del más nuevo al más viejo.

    Un archivo que no se deja leer (nombre mal puesto, sin título) no tumba el resto:
    queda en `ilegibles`, con su razón, y el reporte lo dice.
    """
    carpeta = carpeta or CARPETA
    archivos = sorted(
        (p for p in carpeta.glob("*.md") if p.name.lower() != "readme.md"),
        key=lambda p: p.name,
        reverse=True,
    )
    pendientes: list[Pendiente] = []
    ilegibles: list[str] = []
    sin_pendiente = 0
    for archivo in archivos:
        try:
            frag = leer_fragmento(archivo)
        except (BitacoraError, UnicodeDecodeError, ValueError) as e:
            ilegibles.append(f"{archivo.name}: {e}")
            continue
        bloques = bloques_pendientes(archivo.read_text(encoding="utf-8"))
        if not bloques:
            sin_pendiente += 1
            continue
        hhmm = archivo.name[11:15]
        pendientes.append(
            Pendiente(
                fecha=frag.fecha,
                hora=f"{hhmm[:2]}:{hhmm[2:]}",
                tema=frag.titulo,
                archivo=f"bitacora/{archivo.name}",
                bloques=bloques,
            )
        )
    return Lectura(pendientes=pendientes, sin_pendiente=sin_pendiente, ilegibles=ilegibles)


def armar_reporte(lectura: Lectura, ahora: datetime | None = None) -> str:
    ahora = ahora or datetime.now()
    total = len(lectura.pendientes) + lectura.sin_pendiente + len(lectura.ilegibles)
    renglones = [
        f"# Pendientes de la bitácora — juntados el {ahora:%d-%m-%Y %H:%M}",
        "",
        f"De `bitacora/`: {sum(len(p.bloques) for p in lectura.pendientes)} pendientes, en "
        f"{len(lectura.pendientes)} archivos de {total} (los demás tienen la sección vacía o "
        "no se dejaron leer). Van del más nuevo al más viejo, con la fecha y el tema de cada "
        "uno.",
        "",
        "Es una lectura: no dice qué ya se hizo. Lo que se cierre se anota en la "
        "bitácora del chat que lo cierre. No incluye las notas de ramas sin fusionar "
        "(OpenCode) ni lo que ya se pasó a BITACORA.md.",
        "",
    ]
    if lectura.ilegibles:
        renglones += ["## Archivos que no se pudieron leer", ""]
        renglones += [f"- {x}" for x in lectura.ilegibles]
        renglones.append("")
    for p in lectura.pendientes:
        renglones += [f"## {p.fecha} {p.hora} · {p.tema}", "", f"`{p.archivo}`", "", p.texto, ""]
    return "\n".join(renglones).rstrip() + "\n"


def carpeta_de_salida() -> Path:
    """En el PC de cartera, Documents de D: (G-10); en otro equipo, la del usuario."""
    if os.name == "nt" and DOCUMENTOS_DEL_PC.is_dir():
        return DOCUMENTOS_DEL_PC / NOMBRE_DE_LA_CARPETA
    return Path.home() / NOMBRE_DE_LA_CARPETA


def dentro_del_repositorio(ruta: Path) -> bool:
    return ruta.resolve().is_relative_to(RAIZ.resolve())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--salida", type=Path, help="archivo .md donde se escribe (fuera del repo)")
    parser.add_argument("--carpeta", type=Path, help=argparse.SUPPRESS)  # para las pruebas
    args = parser.parse_args(argv)

    ahora = datetime.now()
    salida = args.salida or carpeta_de_salida() / f"PENDIENTES_{ahora:%d%m%Y}.md"
    if dentro_del_repositorio(salida):
        print(
            f"[ERROR] {salida} queda dentro del repositorio: el autodespliegue lo borraría. "
            "Escoja una ruta afuera, por ejemplo en D:\\USUARIO CARTERA\\Documents."
        )
        return 2

    lectura = leer_pendientes(args.carpeta)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(armar_reporte(lectura, ahora), encoding="utf-8")
    bloques = sum(len(p.bloques) for p in lectura.pendientes)
    print(f"{bloques} pendientes, en {len(lectura.pendientes)} archivos → {salida}")
    if lectura.ilegibles:
        print(f"[!] {len(lectura.ilegibles)} archivos no se pudieron leer: van al principio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
