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
    rescatar.
  - **SOLO VERSIONES VIEJAS**: cambia archivos, pero la principal ya los tiene
    todos. Es una rama que quedó atrás; traerla DEVOLVERÍA el trabajo de hoy.
  - **CON ALGO QUE LA PRINCIPAL NO TIENE**: lo único que de verdad puede estar
    perdido. Cada archivo sale marcado.
- `BITACORA.md` y `CHANGELOG.md` van **aparte**: son los archivos juntados del
  proyecto y no se fusionan a mano nunca (`CLAUDE.md`). La copia que trae una
  rama vieja es la de ese día y borraría todo lo posterior.

TRES TRAMPAS, LAS TRES PAGADAS CON UN INFORME FALSO
---------------------------------------------------
1. **Filtrar por archivos nuevos.** El primer barrido buscó solo notas
   **nuevas** en `bitacora/`, y así no se ve una rama que **amplía** una nota
   que ya existe. Se escapó la del Dispensario del acta 910, con 89 líneas de
   conocimiento real. Por eso aquí se mira **todo el diff**.
2. **Tragarse el error de git.** `git diff A...B` falla con «no merge base», y
   la primera versión devolvía cadena vacía: 186 ramas «vacías» que no lo
   estaban. Ahora `git()` grita con `GitFallo`.
3. **El clon recortado.** Arreglado lo anterior, el informe seguía mintiendo:
   en un clon *shallow* git no ve los commits viejos, `merge-base` falla de
   todas formas y toda rama antigua sale «sin historia común». Desde la nube
   dio 186 ramas sin historia común; en el PC de cartera, con el clon completo,
   eran 23 ramas y UNA sin historia. Ahora el bot detecta el clon recortado y
   lo grita arriba del informe. La lección de las tres es la misma: **no basta
   con que el bot no se calle el error; tiene que saber de qué error se trata.**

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

#: Archivos JUNTADOS del proyecto: no se rescatan a mano nunca. La copia que
#: trae una rama vieja es el archivo de ESE día, así que fusionarla DEVUELVE la
#: bitácora para atrás. Se arman con `python tools/juntar_bitacora.py --juntar`,
#: y la regla de `CLAUDE.md` es no escribirlos a mano.
JUNTADOS = ("BITACORA.md", "CHANGELOG.md")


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
        # Sin decir que es UTF-8, Windows lee la salida con la codificación
        # de la consola (cp1252 en el PC de cartera): revienta con tildes y
        # el bot muere con un error que no dice la causa (04-11-2026).
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if salida.returncode != 0:
        detalle = (salida.stderr or salida.stdout).strip()
        if tolerar:
            raise GitFallo(detalle or f"git {' '.join(args)} falló")
        raise GitFallo(f"git {' '.join(args)}: {detalle}")
    return salida.stdout.strip()


def clon_recortado(repo: Path | None = None) -> bool:
    """True si el clon tiene la historia CORTADA (un clon «shallow»).

    Esto importa muchísimo. En un clon recortado git no alcanza a ver los
    commits viejos, así que `git merge-base` falla y toda rama antigua sale
    como «sin historia común». El 04-11-2026 ese fue el informe que se le dio
    a Yesid desde la nube: 186 ramas «sin historia común», cuando en su PC
    —con el clon completo— eran 23 ramas y una sola sin historia. El dato era
    falso y el bot no tenía forma de advertirlo. Ahora sí.
    """
    try:
        return git("rev-parse", "--is-shallow-repository", repo=repo) == "true"
    except GitFallo:
        return False


def archivos_de_la_principal(principal: str, repo: Path | None = None) -> set[str]:
    """Todos los archivos que la principal tiene HOY.

    Sirve para no gritar por nada: una rama vieja que trae `app/main.py` casi
    siempre trae una VERSIÓN VIEJA de un archivo que ya existe, no trabajo
    perdido. Lo que de verdad hay que mirar es lo que no está en ninguna parte.
    """
    try:
        return set(
            git("ls-tree", "-r", "--name-only", f"origin/{principal}", repo=repo).splitlines()
        )
    except GitFallo:
        return set()


@dataclass
class Rama:
    """Una rama sin fusionar, con lo que de verdad trae."""

    nombre: str
    fecha: str = ""
    #: True cuando la rama no comparte NI UN commit con la principal: viene de
    #: otra historia (el repositorio se rehízo en algún momento) y no hay forma
    #: de decir qué le falta a la principal. No es lo mismo que estar vacía.
    sin_historia_comun: bool = False
    #: True cuando el motivo de no poder comparar es que el CLON está recortado,
    #: no que las historias sean distintas. Son cosas muy diferentes y el
    #: informe tiene que decir cuál es.
    por_clon_recortado: bool = False
    notas_nuevas: list[str] = field(default_factory=list)
    notas_ampliadas: list[str] = field(default_factory=list)
    documentos: list[str] = field(default_factory=list)
    codigo: list[str] = field(default_factory=list)
    otros: list[str] = field(default_factory=list)
    #: Los archivos juntados (BITACORA.md, CHANGELOG.md): aparte, porque NO se
    #: fusionan a mano.
    juntados: list[str] = field(default_factory=list)
    #: De los archivos de arriba, los que la principal YA tiene hoy. Traer una
    #: versión vieja de ellos no rescata nada.
    ya_en_principal: set[str] = field(default_factory=set)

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
            *self.juntados,
        ]

    @property
    def archivos_que_faltan(self) -> list[str]:
        """Lo que la principal NO tiene en ninguna parte: lo único que de
        verdad puede estar perdido. Los juntados nunca cuentan."""
        return [
            a for a in self.archivos if a not in self.ya_en_principal and a not in self.juntados
        ]

    @property
    def _propios(self) -> list[str]:
        """Sus archivos, sin contar los juntados del proyecto."""
        return [a for a in self.archivos if a not in self.juntados]

    @property
    def solo_juntados(self) -> bool:
        """Lo único que cambia es BITACORA.md o CHANGELOG.md. No es trabajo
        que se pueda rescatar: esos archivos se arman, no se fusionan."""
        return bool(self.juntados) and not self._propios

    @property
    def solo_versiones_viejas(self) -> bool:
        """Trae cambios propios, pero de archivos que la principal ya tiene
        todos. Es una rama que quedó atrás, no trabajo perdido."""
        return bool(self._propios) and not self.archivos_que_faltan

    @property
    def tiene_codigo(self) -> bool:
        return bool(self.codigo)

    @property
    def tiene_bitacora(self) -> bool:
        return bool(self.notas_nuevas or self.notas_ampliadas)

    def resumen(self) -> str:
        if self.sin_historia_comun:
            if self.por_clon_recortado:
                return "no se puede comparar: el clon está recortado (no es que esté vacía)"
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
        if self.juntados:
            partes.append(f"{len(self.juntados)} juntado(s) (no se fusionan a mano)")
        if self.solo_juntados:
            return ", ".join(partes) + ": nada que rescatar"
        faltan = len(self.archivos_que_faltan)
        if faltan:
            partes.append(f"**{faltan} que la principal NO tiene**")
        elif self.archivos:
            partes.append("todos ya están en la principal (versiones viejas)")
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


def clasificar(
    rama: str,
    principal: str,
    repo: Path | None = None,
    recortado: bool = False,
    en_principal: set[str] | None = None,
) -> Rama:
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
        # En un clon recortado esto NO quiere decir que las historias sean
        # distintas: quiere decir que no se ve tan atrás. Hay que distinguirlo.
        r.por_clon_recortado = recortado
        return r
    salida = git("diff", "--name-status", f"origin/{principal}...{rama}", repo=repo)
    for linea in salida.splitlines():
        partes = linea.split("\t")
        if len(partes) < 2:
            continue
        estado, ruta = partes[0].strip(), partes[-1].strip()
        if ruta in JUNTADOS:
            r.juntados.append(ruta)
        elif ruta.startswith("bitacora/") and ruta.endswith(".md"):
            (r.notas_nuevas if estado.startswith("A") else r.notas_ampliadas).append(ruta)
        elif ruta.startswith("docs/") or ruta.endswith(".md"):
            r.documentos.append(ruta)
        elif ruta.endswith(CODIGO):
            r.codigo.append(ruta)
        else:
            r.otros.append(ruta)
    if en_principal:
        r.ya_en_principal = {a for a in r.archivos if a in en_principal}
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

    recortado = clon_recortado(repo=repo)
    if recortado and aviso:
        aviso("  OJO: este clon tiene la historia recortada; el informe avisa al final.")
    en_principal = archivos_de_la_principal(principal, repo=repo)
    ramas = listar_ramas(principal, repo=repo)
    if solo:
        aguja = solo.removeprefix("origin/").lower()
        ramas = [b for b in ramas if aguja in b.lower()]
    resultado = []
    for i, rama in enumerate(ramas, start=1):
        if aviso and (i == 1 or i % 25 == 0 or i == len(ramas)):
            aviso(f"  revisando {i} de {len(ramas)}…")
        resultado.append(
            clasificar(rama, principal, repo=repo, recortado=recortado, en_principal=en_principal)
        )
    # Primero lo que de verdad puede estar perdido (archivos que la principal no
    # tiene), después las ramas que solo traen versiones viejas, después las que
    # no se pueden comparar y al final las vacías.
    resultado.sort(
        key=lambda r: (
            not r.hay_que_mirarla,
            r.sin_historia_comun,
            not r.archivos_que_faltan,
            [-ord(c) for c in r.fecha],
        )
    )
    return resultado


def informe(
    ramas: list[Rama],
    principal: str,
    solo_con_contenido: bool,
    recortado: bool = False,
) -> list[str]:
    """El texto que ve el auditor (también es lo que se guarda con --salida)."""
    con = [r for r in ramas if r.archivos]
    con_faltantes = [r for r in con if r.archivos_que_faltan]
    viejas = [r for r in con if r.solo_versiones_viejas]
    juntadas = [r for r in con if r.solo_juntados]
    sueltas = [r for r in ramas if r.sin_historia_comun]
    vacias = [r for r in ramas if r.vacia]
    lineas = [
        "=" * 72,
        "  RAMAS SIN FUSIONAR — qué trabajo quedó por fuera",
        "=" * 72,
    ]
    if recortado:
        lineas += [
            "  !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!",
            "  OJO: ESTE CLON TIENE LA HISTORIA RECORTADA. El informe de abajo NO",
            "  es de fiar: git no ve los commits viejos, así que las ramas",
            "  antiguas van a salir como «no se pueden comparar» aunque sí tengan",
            "  historia en común, y la cuenta de ramas sin fusionar sale inflada.",
            "  Córralo en el PC de cartera (C:\\motor-glosas\\repo), que tiene el",
            "  clon completo. Para arreglar ESTE clon: git fetch --unshallow",
            "  !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!",
        ]
    lineas += [
        f"  Rama principal: {principal}",
        f"  Ramas que git da por no fusionadas: {len(ramas)}",
        f"  CON ALGO QUE LA PRINCIPAL NO TIENE (mirar primero): {len(con_faltantes)}",
        f"  SOLO VERSIONES VIEJAS de archivos que ya existen: {len(viejas)}",
        f"  SOLO BITACORA.md / CHANGELOG.md (no se fusionan a mano): {len(juntadas)}",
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
        if r.solo_versiones_viejas:
            marcas.append("SOLO VERSIONES VIEJAS")
        if r.solo_juntados:
            marcas.append("SOLO BITACORA/CHANGELOG")
        marca = ("  [" + " + ".join(marcas) + "]") if marcas else ""
        lineas.append(f"\n  {r.fecha}  {r.nombre}{marca}")
        lineas.append(f"      {r.resumen()}")
        for titulo, archivos in (
            ("nota nueva", r.notas_nuevas),
            ("nota ampliada", r.notas_ampliadas),
            ("documento", r.documentos),
            ("código", r.codigo),
            ("otro", r.otros),
            ("juntado", r.juntados),
        ):
            for a in archivos:
                if a in r.juntados:
                    nota = "  <- NO se fusiona a mano (se arma con juntar_bitacora.py)"
                elif a in r.ya_en_principal:
                    nota = "  (ya está en la principal)"
                else:
                    nota = "  <- LA PRINCIPAL NO LO TIENE"
                lineas.append(f"        · {titulo}: {a}{nota}")

    if sueltas:
        lineas.append("\n" + "-" * 72)
        lineas.append(f"  SIN HISTORIA COMÚN ({len(sueltas)}): git no puede decir qué les falta.")
        if recortado:
            lineas.append("  CUIDADO: en este clon recortado la mayoría de estas salen así solo")
            lineas.append("  porque no se ve tan atrás, no porque vengan de otra historia. En el")
            lineas.append("  PC de cartera, con el clon completo, casi todas sí se comparan.")
        else:
            lineas.append("  No comparten ni un commit con la principal: suelen ser ramas de antes")
            lineas.append("  de que se rehiciera el repositorio.")
        lineas.append("  Si una guarda algo que todavía sirva, hay que mirarla a mano; no se")
        lineas.append("  puede dar por vacía.")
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
        lineas.append("    · mire primero lo que dice «LA PRINCIPAL NO LO TIENE»: es lo único")
        lineas.append("      que de verdad puede estar perdido;")
        lineas.append("    · una rama marcada [SOLO VERSIONES VIEJAS] no tiene nada que")
        lineas.append("      rescatar: quedó atrás, y traerla DEVOLVERÍA el trabajo de hoy;")
        lineas.append("    · BITACORA.md y CHANGELOG.md NO se fusionan a mano nunca: la copia")
        lineas.append("      de una rama vieja es la de ese día y borraría lo de después;")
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

    texto = "\n".join(
        informe(
            ramas,
            args.principal,
            args.solo_con_contenido,
            recortado=clon_recortado(repo=repo),
        )
    )
    print(texto)
    if args.salida:
        destino = Path(args.salida).expanduser()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto + "\n", encoding="utf-8")
        print(f"\nInforme guardado en: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
