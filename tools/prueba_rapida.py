"""prueba_rapida.py — Las pruebas que dicen en menos de 3 minutos si algo se rompió (D1, 27-11-2026).

POR QUÉ. El gate (`tools\\VERIFICAR.cmd`, la batería entera) tarda unos 18 minutos.
Mientras se trabaja hace falta algo más corto, que corra lo que cubre el cambio que se
está haciendo. Son dos partes:

1. **La lista fija** (`tests/prueba_rapida.txt`, con la razón de cada grupo): el juego
   dorado, las guardias, las pruebas de rutas y de botones del frontend, y las de los
   robots.
2. **Las pruebas del cambio:** lo que esta rama cambió frente a `origin/motor-glosas`,
   más lo que todavía no se ha guardado. De cada archivo cambiado se suman las pruebas
   que lo nombran, y las pruebas que se cambiaron. Hay un tope, para que quepa en
   3 minutos, y lo que quede fuera se dice: eso lo cubre el gate.

NO reemplaza al gate: antes de fusionar, el gate.

En la copia del motor del PC (`C:\\motor-glosas\\repo`) no se corre git (AGENTS.md): allá
va solo la lista fija.

USO
    python tools/prueba_rapida.py        (o doble clic en tools\\PRUEBA_RAPIDA.cmd)

Dice la hora de inicio y la de fin, y termina en VERDE o ROJO.
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path, PureWindowsPath

RAIZ = Path(__file__).resolve().parent.parent
LISTA = RAIZ / "tests" / "prueba_rapida.txt"
#: Lo que se le promete a quien la corre (D1).
TOPE_S = 180
#: Contra qué se mira qué cambió.
RAMA_BASE = "origin/motor-glosas"
#: Cuántos archivos de prueba se suman por el cambio, como mucho.
TOPE_POR_EL_CAMBIO = 40
#: Un archivo que nombran más pruebas que esto (app/main.py, glosa_service.py) es de
#: todo el mundo: sus pruebas no caben en 3 minutos y se dejan al gate.
TOPE_POR_ARCHIVO = 25
#: La copia del motor del PC: ahí no se corre git (AGENTS.md, secciones 3 y 4).
COPIA_DEL_MOTOR = PureWindowsPath(r"C:\motor-glosas\repo")
_CARPETAS_CON_CODIGO = ("app", "tools", "static")
_EXTENSIONES_DE_CODIGO = (".py", ".js", ".html", ".css", ".cmd")


def pruebas(lista: Path = LISTA) -> list[str]:
    """Los renglones de la lista, sin comentarios ni renglones vacíos."""
    salida = []
    for renglon in lista.read_text(encoding="utf-8").splitlines():
        limpio = renglon.split("#", 1)[0].strip()
        if limpio:
            salida.append(limpio)
    return salida


def es_la_copia_del_motor(raiz: Path = RAIZ) -> bool:
    return str(raiz).lower().rstrip("\\/") == str(COPIA_DEL_MOTOR).lower()


def _git(*args: str) -> list[str] | None:
    """Los renglones que contesta git, o None si no contestó (y se dice por qué)."""
    try:
        r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"[i] git no contestó ({e}).")
        return None
    if r.returncode != 0:
        print(f"[i] git {' '.join(args[:2])}: {r.stderr.strip()[:200]}")
        return None
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


def archivos_cambiados() -> list[str] | None:
    """Lo que esta rama cambió frente a motor-glosas, más lo que aún no se guarda."""
    de_la_rama = _git("diff", "--name-only", f"{RAMA_BASE}...HEAD")
    if de_la_rama is None:
        return None
    sin_guardar = _git("diff", "--name-only", "HEAD") or []
    nuevos = _git("ls-files", "--others", "--exclude-standard") or []
    return sorted(set(de_la_rama) | set(sin_guardar) | set(nuevos))


def _lo_que_se_busca(ruta: str) -> re.Pattern[str] | None:
    """Cómo nombran las pruebas a un archivo de código: su módulo o su nombre."""
    p = Path(ruta)
    if p.parts[:1] not in [(c,) for c in _CARPETAS_CON_CODIGO]:
        return None
    if p.suffix not in _EXTENSIONES_DE_CODIGO or p.name == "__init__.py":
        return None
    if p.suffix != ".py":
        return re.compile(re.escape(p.name))
    punteado = ".".join(p.with_suffix("").parts)
    nombres = [re.escape(punteado), re.escape(p.as_posix())]
    if "_" in p.stem or len(p.stem) >= 8:  # un nombre corto («main», «deps») sale en todo
        nombres.append(rf"\b{re.escape(p.stem)}\b")
    return re.compile("|".join(nombres))


def pruebas_del_cambio(
    cambiados: list[str],
    textos: dict[str, str],
    tope: int = TOPE_POR_EL_CAMBIO,
    tope_por_archivo: int = TOPE_POR_ARCHIVO,
) -> tuple[list[str], int, dict[str, int]]:
    """Las pruebas que cubren lo que cambió.

    Devuelve las elegidas, cuántas quedaron fuera por el tope y los archivos «de todo el
    mundo» (los que nombran más de `tope_por_archivo` pruebas), con cuántas los nombran.
    Primero van las pruebas que se cambiaron; después, las que nombran un archivo cambiado.
    """
    directas = [r for r in cambiados if r in textos]
    por_nombre: list[str] = []
    de_todos: dict[str, int] = {}
    for ruta in cambiados:
        patron = _lo_que_se_busca(ruta)
        if patron is None:
            continue
        lo_nombran = [t for t, texto in textos.items() if patron.search(texto)]
        if len(lo_nombran) > tope_por_archivo:
            de_todos[ruta] = len(lo_nombran)
            continue
        por_nombre += lo_nombran
    todas = list(dict.fromkeys(directas + por_nombre))
    return todas[:tope], max(0, len(todas) - tope), de_todos


def _textos_de_las_pruebas() -> dict[str, str]:
    textos = {}
    for archivo in sorted((RAIZ / "tests").rglob("test_*.py")):
        textos[archivo.relative_to(RAIZ).as_posix()] = archivo.read_text(
            encoding="utf-8", errors="replace"
        )
    return textos


def main() -> int:
    lista = pruebas()
    faltan = [p for p in lista if not (RAIZ / p).exists()]
    if faltan:
        print(f"[ERROR] La lista nombra pruebas que no existen: {', '.join(faltan)}")
        return 2
    inicio = time.perf_counter()
    print(f"Empezó: {datetime.now():%H:%M:%S}")

    del_cambio: list[str] = []
    if es_la_copia_del_motor():
        print("[i] Esta es la copia del motor: aquí no se corre git. Va solo la lista fija.")
    else:
        cambiados = archivos_cambiados()
        if cambiados is None:
            print(f"[i] No pude ver qué cambió frente a {RAMA_BASE}. Va solo la lista fija.")
        else:
            del_cambio, fuera, de_todos = pruebas_del_cambio(cambiados, _textos_de_las_pruebas())
            del_cambio = [p for p in del_cambio if p not in lista]
            print(f"Cambió: {len(cambiados)} archivos · {len(del_cambio)} pruebas los cubren")
            for ruta, cuantas in de_todos.items():
                print(f"[i] {ruta}: lo nombran {cuantas} pruebas, no caben en 3 minutos: el gate.")
            if fuera:
                print(f"[i] {fuera} pruebas más los nombran y no caben en 3 minutos: el gate.")
    print(f"Lista fija: {len(lista)} grupos de pruebas")

    comando = [
        sys.executable,
        "-m",
        "pytest",
        *lista,
        *del_cambio,
        "-q",
        "-n",
        "auto",
        "--no-header",
    ]
    codigo = subprocess.call(comando, cwd=RAIZ)
    dura = time.perf_counter() - inicio
    print(f"Terminó: {datetime.now():%H:%M:%S} · tardó {int(dura // 60)} min {int(dura % 60)} s")
    if dura > TOPE_S:
        print(f"[!] Pasó de {TOPE_S // 60} minutos: quite algo de tests/prueba_rapida.txt.")
    print("VERDE" if codigo == 0 else "ROJO — mire arriba qué prueba falló.")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
