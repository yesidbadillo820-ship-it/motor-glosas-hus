"""Qué código está corriendo: el commit que hay en disco.

Vivía en el router de sistema (`/sistema/version`). Se trajo aquí el 28-09-2026
porque la grabadora de glosas también lo necesita —cada glosa grabada dice con
qué código salió— y un servicio no debe importar un router.
"""

from __future__ import annotations

from pathlib import Path


def commit_del_repo() -> str:
    """El commit que hay en disco, leído del `.git` del repositorio.

    Se leen los archivos directamente en vez de llamar a `git`: no depende de
    que git esté en el PATH del servicio y no lanza un proceso por consulta.
    Devuelve "" si no se puede determinar — nunca revienta.
    """
    try:
        raiz = Path(__file__).resolve().parents[2] / ".git"
        cabeza = (raiz / "HEAD").read_text(encoding="utf-8").strip()
        if cabeza.startswith("ref:"):
            ref = cabeza.split(" ", 1)[1].strip()
            destino = raiz / ref
            if destino.exists():
                return destino.read_text(encoding="utf-8").strip()
            # Referencia empaquetada (packed-refs)
            for linea in (raiz / "packed-refs").read_text(encoding="utf-8").splitlines():
                if linea.endswith(" " + ref):
                    return linea.split(" ", 1)[0].strip()
            return ""
        return cabeza  # HEAD suelto (detached)
    except OSError:
        return ""
