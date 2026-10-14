"""Qué código está corriendo: el commit que hay en disco.

Vivía en el router de sistema (`/sistema/version`). Se trajo aquí el 28-09-2026
porque la grabadora de glosas también lo necesita —cada glosa grabada dice con
qué código salió— y un servicio no debe importar un router.
"""

from __future__ import annotations

from pathlib import Path


def _carpetas_git(punto_git: Path) -> tuple[Path, Path]:
    """(carpeta del HEAD, carpeta común de las ramas) del repositorio.

    En un repositorio normal las dos son `.git`. En un `git worktree` (copia de
    trabajo aparte del mismo repositorio), `.git` es un ARCHIVO que dice
    «gitdir: <ruta>»: el HEAD vive en esa ruta y las ramas en la carpeta común
    que señala su `commondir`. Sin esto, en un worktree el commit salía vacío,
    la versión decía «dev» y el gate daba ROJO aunque el código estuviera bien
    (09-10-2026).
    """
    if punto_git.is_dir():
        return punto_git, punto_git
    texto = punto_git.read_text(encoding="utf-8").strip()
    if not texto.startswith("gitdir:"):
        raise OSError(f"{punto_git} no es un repositorio git")
    gitdir = Path(texto.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (punto_git.parent / gitdir).resolve()
    comun = gitdir
    archivo_comun = gitdir / "commondir"
    if archivo_comun.is_file():
        comun = (gitdir / archivo_comun.read_text(encoding="utf-8").strip()).resolve()
    return gitdir, comun


def commit_del_repo(punto_git: Path | None = None) -> str:
    """El commit que hay en disco, leído del `.git` del repositorio.

    Se leen los archivos directamente en vez de llamar a `git`: no depende de
    que git esté en el PATH del servicio y no lanza un proceso por consulta.
    Devuelve "" si no se puede determinar — nunca revienta.
    """
    try:
        if punto_git is None:
            punto_git = Path(__file__).resolve().parents[2] / ".git"
        raiz, comun = _carpetas_git(punto_git)
        cabeza = (raiz / "HEAD").read_text(encoding="utf-8").strip()
        if cabeza.startswith("ref:"):
            ref = cabeza.split(" ", 1)[1].strip()
            for carpeta in (raiz, comun):
                destino = carpeta / ref
                if destino.exists():
                    return destino.read_text(encoding="utf-8").strip()
            # Referencia empaquetada (packed-refs)
            for linea in (comun / "packed-refs").read_text(encoding="utf-8").splitlines():
                if linea.endswith(" " + ref):
                    return linea.split(" ", 1)[0].strip()
            return ""
        return cabeza  # HEAD suelto (detached)
    except OSError:
        return ""
