"""Arma los zip de las habilidades (skills) que se suben a claude.ai.

Tres habilidades, para que cualquier chat de claude.ai trabaje igual que este
repositorio:

- ``oficios-sinac``: el membrete de SINAC SC SAS (``.claude/skills/oficios-sinac``).
- ``contexto-cartera-hus``: la memoria del trabajo. Lleva el registro de
  decisiones del auditor, las guías por plataforma y la bitácora de los últimos
  días, para que un chat nuevo ya sepa de qué se habla sin volver a subir nada.
  Lo pidió Yesid el 26-10-2026: «que cada vez que yo abra un chat no relea lo que
  ya se ha subido si no al contrario ya tenga clara esa información».
- ``humanizar-texto``: que lo que él envía o firma no suene a IA, con el catálogo
  de la página de Wikipedia «Signs of AI writing» pasado al español
  (``docs/skills_claude_ai/humanizar-texto``). Lo pidió el 19-11-2026: «necesito
  que me ayudes hacer esto para crear el skill y que empiece a funcionar ya».

La memoria es una foto del día en que se arma. Cuando cambien las decisiones,
se vuelve a correr y se reemplaza la habilidad en claude.ai.

Uso (en el PC de cartera, sesión normal, sin administrador)::

    cd C:\\motor-glosas\\repo
    py tools\\empaquetar_skills_claude.py

Los zip quedan en ``Documentos\\SKILLS_CLAUDE`` (fuera del repositorio).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

#: Las guías por plataforma que viajan con la memoria.
GUIAS = (
    "docs/DECISIONES_DEL_AUDITOR.md",
    "docs/CONTEXTO_COOSALUD.md",
    "docs/CONTEXTO_DISPENSARIO_GLOSAS.md",
    "docs/CONTEXTO_DISPENSARIO_NOTAS.md",
    "docs/CONTEXTO_SIIFA.md",
    "docs/CONTEXTO_FEV_RIPS_CUV.md",
)

#: Notas de bitácora que no viajan: los frentes personales (el cuidado médico de
#: una familiar, el manga, los cursos y la hoja de vida) y las de la red del
#: hospital, que el auditor pidió no volver a tocar. Ojo: «familiar» a secas no
#: sirve de filtro, porque FAMILIAR también es una entidad de trabajo.
NO_VIAJAN = re.compile(
    r"icfes|noruego|mercados|academia|estudio-personal|hoja-de-vida|manga|guerra-del-dios"
    r"|cuidados-medicos|red-del-hospital|vertex",
    re.IGNORECASE,
)

_FECHA_NOTA = re.compile(r"^(\d{4}-\d{2}-\d{2})_")


def notas_recientes(carpeta: Path, dias: int, hoy: date | None = None) -> list[Path]:
    """Las notas de ``bitacora/`` de los últimos ``dias``, sin las personales."""
    hoy = hoy or date.today()
    desde = hoy - timedelta(days=dias)
    elegidas = []
    for nota in sorted(carpeta.glob("*.md")):
        m = _FECHA_NOTA.match(nota.name)
        if not m or NO_VIAJAN.search(nota.name):
            continue
        if datetime.strptime(m.group(1), "%Y-%m-%d").date() >= desde:
            elegidas.append(nota)
    return elegidas


def _commit(raiz: Path) -> str:
    try:
        salida = subprocess.run(
            ["git", "-C", str(raiz), "log", "-1", "--format=%h %cs"],
            capture_output=True,
            text=True,
            # Sin decir que es UTF-8, Windows lee la salida con la codificación
            # de la consola (cp1252 en el PC de cartera): revienta con tildes y
            # el bot muere con un error que no dice la causa (04-11-2026).
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        return salida.stdout.strip() or "sin dato"
    except (OSError, subprocess.SubprocessError):
        return "sin dato"


def _agregar_carpeta(z: zipfile.ZipFile, carpeta: Path, prefijo: str) -> None:
    for archivo in sorted(carpeta.rglob("*")):
        if archivo.is_file() and "__pycache__" not in archivo.parts:
            z.write(archivo, f"{prefijo}/{archivo.relative_to(carpeta).as_posix()}")


def zip_oficios(raiz: Path, salida: Path) -> Path:
    """El zip de la habilidad del membrete, tal como está en el repositorio."""
    destino = salida / "oficios-sinac.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        _agregar_carpeta(z, raiz / ".claude" / "skills" / "oficios-sinac", "oficios-sinac")
    return destino


def zip_humanizar(raiz: Path, salida: Path) -> Path:
    """El zip de la habilidad para humanizar textos, tal como está en el repositorio."""
    nombre = "humanizar-texto"
    destino = salida / f"{nombre}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        _agregar_carpeta(z, raiz / "docs" / "skills_claude_ai" / nombre, nombre)
    return destino


def zip_contexto(raiz: Path, salida: Path, dias: int, hoy: date | None = None) -> tuple[Path, int]:
    """El zip de la memoria del trabajo. Devuelve la ruta y cuántas notas lleva."""
    nombre = "contexto-cartera-hus"
    destino = salida / f"{nombre}.zip"
    notas = notas_recientes(raiz / "bitacora", dias, hoy)
    hoy = hoy or date.today()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(raiz / "docs" / "skills_claude_ai" / nombre / "SKILL.md", f"{nombre}/SKILL.md")
        for guia in GUIAS:
            ruta = raiz / guia
            if ruta.is_file():
                z.write(ruta, f"{nombre}/referencias/{ruta.name}")
        for nota in notas:
            z.write(nota, f"{nombre}/referencias/bitacora_reciente/{nota.name}")
        z.writestr(
            f"{nombre}/referencias/FECHA_DEL_PAQUETE.txt",
            f"Paquete armado el {hoy.strftime('%d-%m-%Y')} con el repositorio en {_commit(raiz)}.\n"
            f"Lleva las notas de bitácora de los últimos {dias} días ({len(notas)} notas).\n"
            "Si tiene más de una semana, puede haber decisiones nuevas que no están aquí.\n",
        )
    return destino, len(notas)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Zip de las habilidades para subir a claude.ai.")
    p.add_argument(
        "--salida",
        type=Path,
        default=Path.home() / "Documents" / "SKILLS_CLAUDE",
        help="Carpeta donde dejar los zip (fuera del repositorio).",
    )
    p.add_argument("--dias", type=int, default=30, help="Días de bitácora que viajan (30).")
    args = p.parse_args(argv)
    args.salida.mkdir(parents=True, exist_ok=True)

    oficios = zip_oficios(RAIZ, args.salida)
    contexto, n = zip_contexto(RAIZ, args.salida, args.dias)
    humanizar = zip_humanizar(RAIZ, args.salida)
    print("Listo. Zip para subir a claude.ai:")
    print(f"  {oficios}  ({oficios.stat().st_size // 1024} KB)")
    print(f"  {contexto}  ({contexto.stat().st_size // 1024} KB, {n} notas de bitácora)")
    print(f"  {humanizar}  ({max(1, humanizar.stat().st_size // 1024)} KB)")
    print()
    print("En claude.ai: Configuración → Skills. Si la habilidad ya estaba, bórrela")
    print("(menú de los tres puntos) y suba el zip nuevo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
