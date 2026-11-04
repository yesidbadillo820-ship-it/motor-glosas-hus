"""revisar_ramas_sin_fusionar.py — Qué trabajo quedó en ramas que nadie fusionó.

El 04-11-2026 Yesid decidió dejar solo 3 chats y borrar los demás, con la regla
de dejar la nota en la bitácora antes de borrar cada uno. Al revisar antes de
borrar aparecieron **seis ramas con notas que nunca llegaron a `motor-glosas`**,
entre ellas las dos de SANITAS y UISALUD, que eran el único registro del canal
de respuesta de esas entidades. Estuvieron a un clic de perderse.

De ahí la regla, y de ahí este bot:

> **Una nota no está a salvo por estar escrita, sino por estar fusionada.**

Antes de borrar el chat de un trabajo, se corre esto y se mira si su rama
aparece con contenido.

QUÉ HACE
--------
- Trae las novedades del repositorio remoto (se salta con `--sin-traer`).
- Lista las ramas que git da por **no fusionadas** en la rama principal.
- De cada una calcula el **diff completo** contra la principal y la clasifica:
  - **VACÍA**: no cambia ni un archivo. Su trabajo ya está en la principal; git
    la sigue listando solo porque se fusionó con *squash*. No hay nada que
    rescatar. Suelen ser la enorme mayoría.
  - **CON CONTENIDO**: dice cuántas notas de bitácora trae (nuevas y
    ampliadas), cuántos documentos, cuánto código y qué más.

OJO CON ESTO (la lección que costó un PR)
-----------------------------------------
El primer barrido buscó solo notas **nuevas** en `bitacora/`. Con ese filtro no
se ve una rama que **amplía** una nota que ya existe, ni una que mejora una guía
de `docs/`. Así se escapó la del Dispensario del acta 910, con 89 líneas de
conocimiento real. Por eso aquí se mira **todo el diff**, no un filtro.

USO (PC de cartera, sesión normal, sin administrador)::

    cd C:\\motor-glosas\\repo
    py tools\\revisar_ramas_sin_fusionar.py
    py tools\\revisar_ramas_sin_fusionar.py --solo-con-contenido
    py tools\\revisar_ramas_sin_fusionar.py --rama claude/mi-chat
    py tools\\revisar_ramas_sin_fusionar.py --salida "D:\\USUARIO CARTERA\\Documents\\ramas.txt"

Solo lee: no fusiona, no borra y no escribe nada en el repositorio.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

#: La rama principal del proyecto.
PRINCIPAL = "motor-glosas"

#: Extensiones que cuentan como código (lo que exige revisar con cuidado).
CODIGO = (".py", ".js", ".cmd", ".bat", ".ps1", ".css", ".html", ".sh", ".yml", ".yaml")


class GitFallo(RuntimeError):
    """git contestó con error. NUNCA se traga en silencio.

    Así nació este bot roto: `git diff A...B` falla con «no merge base» cuando
    las dos ramas no comparten historia, y la primera versión devolvía cadena
    vacía. El informe daba 186 ramas «vacías» que no lo estaban. Un error que
    se esconde miente con la cara de un dato.
    """


def git(*args: str, repo: Path | None = None, timeout: int = 120, tolerar: bool = False) -> str:
    """Corre git y devuelve su salida. Con `tolerar`, avisa del fallo con GitFallo."""
    salida = subprocess.run(
        ["git", "-C", str(repo or RAIZ), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if salida.returncode != 0:
        detalle = (salida.stderr or salida.stdout).strip()
        if tolerar:
            raise GitFallo(detalle or f"git {' '.join(args)} falló")
        raise GitFallo(f"git {' '.join(args)}: {detalle}")
    return salida.stdout.strip()


@dataclass
class Rama:
    """Una rama sin fusionar, con lo que de verdad trae."""

    nombre: str
    fecha: str = ""
    #: True cuando la rama no comparte NI UN commit con la principal: viene de
    #: otra historia (el repositorio se rehízo en algún momento) y no hay forma
    #: de decir qué le falta a la principal. No es lo mismo que estar vacía.
    sin_historia_comun: bool = False
    notas_nuevas: list[str] = field(default_factory=list)
    notas_ampliadas: list[str] = field(default_factory=list)
    documentos: list[str] = field(default_factory=list)
    codigo: list[str] = field(default_factory=list)
    otros: list[str] = field(default_factory=list)

    @property
    def vacia(self) -> bool:
        """Comparte historia con la principal y no le cambia ni un archivo."""
        return not self.sin_historia_comun and not self.archivos

    @property
    def hay_que_mirarla(self) -> bool:
        return self.sin_historia_comun or bool(self.archivos)

    @property
    def archivos(self) -> list[str]:
        return [
            *self.notas_nuevas,
            *self.notas_ampliadas,
            *self.documentos,
            *self.codigo,
            *self.otros,
        ]

    @property
    def tiene_codigo(self) -> bool:
        return bool(self.codigo)

    @property
    def tiene_bitacora(self) -> bool:
        return bool(self.notas_nuevas or self.notas_ampliadas)

    def resumen(self) -> str:
        if self.sin_historia_comun:
            return "no comparte historia con la principal: no se puede comparar"
        if self.vacia:
            return "vacía (su trabajo ya está en la principal)"
        partes = []
        if self.notas_nuevas:
            partes.append(f"{len(self.notas_nuevas)} nota(s) nueva(s)")
        if self.notas_ampliadas:
            partes.append(f"{len(self.notas_ampliadas)} nota(s) ampliada(s)")
        if self.documentos:
            partes.append(f"{len(self.documentos)} documento(s)")
        if self.codigo:
            partes.append(f"{len(self.codigo)} de código")
        if self.otros:
            partes.append(f"{len(self.otros)} archivo(s) más")
        return ", ".join(partes)


def listar_ramas(principal: str, repo: Path | None = None) -> list[str]:
    """Las ramas remotas que git da por no fusionadas en `principal`."""
    salida = git("branch", "-r", "--no-merged", f"origin/{principal}", repo=repo)
    ramas = []
    for linea in salida.splitlines():
        nombre = linea.strip()
        if not nombre or "->" in nombre:  # origin/HEAD -> origin/main
            continue
        ramas.append(nombre)
    return ramas


def clasificar(rama: str, principal: str, repo: Path | None = None) -> Rama:
    """El diff COMPLETO de la rama contra la principal, repartido por tipo.

    Se mira todo el diff a propósito: un filtro por archivos nuevos deja por
    fuera las ramas que amplían una nota o una guía que ya existe.
    """
    r = Rama(nombre=rama.removeprefix("origin/"))
    try:
        r.fecha = git("log", "-1", "--format=%cs", rama, repo=repo)
    except GitFallo:
        r.fecha = "?"
    # Sin un commit en común no hay con qué comparar, y `git diff A...B` falla.
    # Se marca y se sigue: decir «vacía» aquí sería mentir.
    try:
        git("merge-base", f"origin/{principal}", rama, repo=repo)
    except GitFallo:
        r.sin_historia_comun = True
        return r
    salida = git("diff", "--name-status", f"origin/{principal}...{rama}", repo=repo)
    for linea in salida.splitlines():
        partes = linea.split("\t")
        if len(partes) < 2:
            continue
        estado, ruta = partes[0].strip(), partes[-1].strip()
        if ruta.startswith("bitacora/") and ruta.endswith(".md"):
            (r.notas_nuevas if estado.startswith("A") else r.notas_ampliadas).append(ruta)
        elif ruta.startswith("docs/") or ruta.endswith(".md"):
            r.documentos.append(ruta)
        elif ruta.endswith(CODIGO):
            r.codigo.append(ruta)
        else:
            r.otros.append(ruta)
    return r


def revisar(
    principal: str = PRINCIPAL,
    repo: Path | None = None,
    traer: bool = True,
    solo: str | None = None,
    aviso=None,
) -> list[Rama]:
    """Devuelve todas las ramas sin fusionar, ya clasificadas."""
    if traer:
        if aviso:
            aviso("Trayendo las novedades del repositorio…")
        git("fetch", "origin", "--prune", repo=repo, timeout=300)

    ramas = listar_ramas(principal, repo=repo)
    if solo:
        aguja = solo.removeprefix("origin/").lower()
        ramas = [b for b in ramas if aguja in b.lower()]
    resultado = []
    for i, rama in enumerate(ramas, start=1):
        if aviso and (i == 1 or i % 25 == 0 or i == len(ramas)):
            aviso(f"  revisando {i} de {len(ramas)}…")
        resultado.append(clasificar(rama, principal, repo=repo))
    # Primero lo que hay que mirar, y dentro de eso lo más nuevo.
    resultado.sort(
        key=lambda r: (not r.hay_que_mirarla, r.sin_historia_comun, [-ord(c) for c in r.fecha])
    )
    return resultado


def informe(ramas: list[Rama], principal: str, solo_con_contenido: bool) -> list[str]:
    """El texto que ve el auditor (también es lo que se guarda con --salida)."""
    con = [r for r in ramas if r.archivos]
    sueltas = [r for r in ramas if r.sin_historia_comun]
    vacias = [r for r in ramas if r.vacia]
    lineas = [
        "=" * 72,
        "  RAMAS SIN FUSIONAR — qué trabajo quedó por fuera",
        "=" * 72,
        f"  Rama principal: {principal}",
        f"  Ramas que git da por no fusionadas: {len(ramas)}",
        f"  CON CONTENIDO (hay que mirarlas): {len(con)}",
        f"  VACÍAS (nada que rescatar): {len(vacias)}",
        f"  SIN HISTORIA COMÚN (no se pueden comparar): {len(sueltas)}",
        "-" * 72,
    ]
    if not con:
        lineas.append("  Ninguna rama comparable trae trabajo sin fusionar.")
    for r in con:
        marcas = []
        if r.tiene_codigo:
            marcas.append("CÓDIGO")
        if r.tiene_bitacora:
            marcas.append("BITÁCORA")
        marca = ("  [" + " + ".join(marcas) + "]") if marcas else ""
        lineas.append(f"\n  {r.fecha}  {r.nombre}{marca}")
        lineas.append(f"      {r.resumen()}")
        for titulo, archivos in (
            ("nota nueva", r.notas_nuevas),
            ("nota ampliada", r.notas_ampliadas),
            ("documento", r.documentos),
            ("código", r.codigo),
            ("otro", r.otros),
        ):
            for a in archivos:
                lineas.append(f"        · {titulo}: {a}")

    if sueltas:
        lineas.append("\n" + "-" * 72)
        lineas.append(f"  SIN HISTORIA COMÚN ({len(sueltas)}): no comparten ni un commit con la")
        lineas.append("  principal, así que git no puede decir qué les falta. Suelen ser ramas")
        lineas.append("  de antes de que se rehiciera el repositorio. Si una guarda algo que")
        lineas.append("  todavía sirva, hay que mirarla a mano; no se puede dar por vacía.")
        for r in sueltas[:40]:
            lineas.append(f"      {r.fecha}  {r.nombre}")
        if len(sueltas) > 40:
            lineas.append(f"      … y {len(sueltas) - 40} más.")

    if vacias and not solo_con_contenido:
        lineas.append("\n" + "-" * 72)
        lineas.append(f"  VACÍAS ({len(vacias)}): su trabajo ya está en la principal.")
        lineas.append(
            "  Git las lista porque se fusionaron con «squash». No hay nada que rescatar."
        )
        for r in vacias:
            lineas.append(f"      {r.fecha}  {r.nombre}")

    lineas.append("\n" + "-" * 72)
    if con:
        lineas.append("  QUÉ HACER con las de arriba, antes de borrar su chat:")
        lineas.append("    · si trae solo notas o documentos, se fusionan y listo;")
        lineas.append("    · si trae CÓDIGO, ese chat tiene que cerrar con su propio PR y su")
        lineas.append("      gate (tools\\VERIFICAR.cmd). No se traiga a medias desde otro lado.")
    lineas.append("  Este bot solo lee: no fusionó, no borró y no cambió nada.")
    lineas.append("=" * 72)
    return lineas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Revisa qué trabajo quedó en ramas que nadie fusionó.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--principal", default=PRINCIPAL, help=f"Rama principal (por defecto {PRINCIPAL})."
    )
    p.add_argument("--rama", default=None, help="Revisar solo las ramas cuyo nombre contenga esto.")
    p.add_argument(
        "--solo-con-contenido",
        action="store_true",
        help="No listar las ramas vacías (suelen ser la gran mayoría).",
    )
    p.add_argument(
        "--sin-traer",
        action="store_true",
        help="No traer las novedades del remoto; usar lo que ya hay bajado.",
    )
    p.add_argument("--salida", default=None, help="Guardar el informe en este archivo de texto.")
    p.add_argument(
        "--repo", default=None, help="Carpeta del repositorio (por defecto, la de este bot)."
    )
    args = p.parse_args(argv)

    repo = Path(args.repo).expanduser().resolve() if args.repo else RAIZ
    if not (repo / ".git").exists():
        sys.stderr.write(f"ERROR: no parece un repositorio de git: {repo}\n")
        return 2

    ramas = revisar(
        principal=args.principal,
        repo=repo,
        traer=not args.sin_traer,
        solo=args.rama,
        aviso=lambda t: print(t, flush=True),
    )
    if not ramas:
        print(f"No hay ramas sin fusionar en origin/{args.principal}.")
        return 0

    texto = "\n".join(informe(ramas, args.principal, args.solo_con_contenido))
    print(texto)
    if args.salida:
        destino = Path(args.salida).expanduser()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto + "\n", encoding="utf-8")
        print(f"\nInforme guardado en: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
