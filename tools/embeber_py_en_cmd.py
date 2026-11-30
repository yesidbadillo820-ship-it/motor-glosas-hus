"""embeber_py_en_cmd.py — Pone al día el motor (.py) que llevan dentro los bots de doble clic.

POR QUÉ EXISTE (28-11-2026). Varios bots de doble clic (`tools/*.cmd`) llevan su motor
de Python adentro, después del renglón `#PYSTART#`, porque el auditor copia solo el
.cmd al PC. Si alguien cambia el .py y no pone al día el .cmd, el PC corre el código
viejo sin que nadie lo note. El 28-11 pasó con cuatro bots, al escribir las razones de
los errores callados: la batería lo vio en tres, y el cuarto (ANEXAR_NOTAS_CREDITO.cmd)
solo se habría visto en un equipo con pypdf, porque su prueba se salta sin él. Desde
ese día, `tests/test_tools/test_los_bots_cmd_llevan_su_motor_al_dia.py` mira todos los
bots, y este comando los pone al día.

SE USA EN EL REPOSITORIO DE TRABAJO (una rama), no en C:\\motor-glosas\\repo: allá no
se edita nada, y el autodespliegue lo deja igual a GitHub.

    python tools/embeber_py_en_cmd.py              # dice cuáles están desfasados (solo lee)
    python tools/embeber_py_en_cmd.py --escribir   # los pone al día, con CRLF

Cada bot conserva su parte de arriba (el batch) byte por byte; solo cambia lo que va
después de `#PYSTART#`, que queda igual al .py, renglón por renglón, con CRLF.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MARCA = "#PY" + "START#"  # partido, para que este archivo no se tome por un bot

#: Cada bot y el .py que lleva adentro (todos en tools/).
PARES = {
    "ANEXAR_NOTAS_CREDITO.cmd": "anexar_notas_credito_adres.py",
    "AUDITAR_DEV_EPS.cmd": "auditar_devoluciones_eps.py",
    "BUSCAR_FACTURA.cmd": "buscar_facturas.py",
    "COMPRIMIR_ZIP.cmd": "comprimir_zip.py",
    "CRUZAR_GLOSAS.cmd": "cruzar_glosas_xml.py",
    "EXCEL_A_CMD.cmd": "excel_a_cmd.py",
    "EXCEL_A_CSV.cmd": "excel_a_csv.py",
    "INFORME_GERENCIA.cmd": "informe_gerencia.py",
    "PARTIR_ZIP_30MB.cmd": "partir_zip.py",
    "PDF_A_CMD.cmd": "pdf_a_cmd.py",
    "REVISAR_XML.cmd": "revisar_xml_facturas.py",
    "SEMAFORO_GLOSAS.cmd": "semaforo_vencimientos.py",
    "TXT_A_EXCEL.cmd": "txt_a_excel.py",
    "UNIR_PDFS.cmd": "unir_pdfs_carpetas.py",
    "VERIFICAR_RADICACION.cmd": "verificar_radicacion.py",
}

#: Bots cuyo motor solo vive dentro del .cmd (no hay un .py aparte en el repositorio).
SOLO_DENTRO_DEL_CMD = ("PDF_A_CMD_EN_CARPETA.cmd",)


def embebido(texto_cmd: str) -> str:
    """Lo que va después del renglón `#PYSTART#`, sin los saltos de los extremos."""
    lineas = texto_cmd.splitlines()
    i = next(i for i, ln in enumerate(lineas) if MARCA in ln)
    return "\n".join(lineas[i + 1 :]).strip("\n")


def _del_py(texto_py: str) -> str:
    return texto_py.replace("\r\n", "\n").strip("\n")


def armar(cmd_bytes: bytes, texto_py: str) -> bytes:
    """El bot con su parte de arriba intacta y el .py después de la marca, con CRLF."""
    marca = MARCA.encode("ascii")
    i = cmd_bytes.index(marca)
    fin = cmd_bytes.index(b"\r\n", i) + 2  # el renglón de la marca, entero
    cuerpo = texto_py.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
    return cmd_bytes[:fin] + cuerpo


def desfasados(raiz: Path = RAIZ) -> list[str]:
    """Los bots cuya copia no es igual a su .py."""
    malos = []
    for cmd, py in PARES.items():
        texto_cmd = (raiz / "tools" / cmd).read_text(encoding="utf-8")
        texto_py = (raiz / "tools" / py).read_text(encoding="utf-8")
        if embebido(texto_cmd) != _del_py(texto_py):
            malos.append(cmd)
    return malos


def sin_tabla(raiz: Path = RAIZ) -> list[str]:
    """Bots con motor adentro que no están en la tabla: alguien agregó uno nuevo."""
    conocidos = set(PARES) | set(SOLO_DENTRO_DEL_CMD)
    return sorted(
        p.name
        for p in (raiz / "tools").glob("*.cmd")
        if p.name not in conocidos and MARCA in p.read_text(encoding="utf-8", errors="replace")
    )


def escribir(raiz: Path = RAIZ, solo: list[str] | None = None) -> list[str]:
    """Pone al día los bots desfasados (o los de `solo`). Devuelve los que cambió."""
    cambiados = []
    for cmd in solo if solo is not None else desfasados(raiz):
        ruta = raiz / "tools" / cmd
        nuevo = armar(ruta.read_bytes(), (raiz / "tools" / PARES[cmd]).read_text(encoding="utf-8"))
        if nuevo != ruta.read_bytes():
            ruta.write_bytes(nuevo)
            cambiados.append(cmd)
    return cambiados


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="El motor que llevan dentro los bots .cmd, al día.")
    p.add_argument("--escribir", action="store_true", help="poner al día los desfasados")
    args = p.parse_args(argv)
    nuevos = sin_tabla()
    if nuevos:
        print(f"Bots con motor adentro que no están en PARES: {', '.join(nuevos)}. Agréguelos.")
    malos = desfasados()
    if not malos:
        print("Todos los bots llevan su .py al día.")
        return 1 if nuevos else 0
    print("Desfasados: " + ", ".join(malos))
    if not args.escribir:
        print("Solo se leyó. Para ponerlos al día: --escribir")
        return 1
    for cmd in escribir(solo=malos):
        print(f"  {cmd}: al día con tools/{PARES[cmd]}")
    return 1 if nuevos else 0


if __name__ == "__main__":
    sys.exit(main())
