# -*- coding: utf-8 -*-
"""paquete_coosalud_al_pc.py - Deja en Documentos todo un paquete de COOSALUD (CO-02).

DESDE EL MOTOR (03-12-2026, CO-32). El paquete de COOSALUD se arma en el motor, en
«Subir Excel». CO-02 pide que quede todo junto en el PC:

    D:\\USUARIO CARTERA\\Documents\\COOSALUD <DD-MM-AAAA>\\

con el ZIP de VCO, lo que se entrega (en la carpeta del paquete, no en una subcarpeta),
la base de DGH, los OBJECIONES, el MASIVO y el Excel del GI. El motor no escribe en el
disco del auditor: «Guardar en el PC», en la página del paquete, encola este robot en el
Centro de robots, y el robot baja del motor todo el paquete y lo deja ahí. El motor
guarda solo los últimos 30 paquetes: la copia del PC es la que queda.

Se puede correr otra vez cuando el motor arme algo más (los OBJECIONES, el MASIVO, el GI):
  - lo que ya está igual no se toca;
  - si un archivo cambió, el de antes queda con «(anterior DD-MM-AAAA HH-MM)» en el
    nombre: no se pierde lo que el auditor le haya anotado;
  - si la carpeta de esa fecha es de otro paquete, o se armó a mano, se usa
    «COOSALUD <fecha> (2)» (CO-02: «la subcarpeta cambia»).
No borra nada.

USO (PowerShell, sesion normal, sin administrador):
    cd C:\\motor-glosas\\repo
    py tools\\paquete_coosalud_al_pc.py --proceso 123
    py tools\\paquete_coosalud_al_pc.py --proceso 123 --destino "D:\\USUARIO CARTERA\\Documents"

Necesita el agente del motor (MOTOR_URL y AGENTE_LOTES_TOKEN), como todos los robots que
corren desde el Centro de robots. Desde la consola sin el agente, baje el paquete con
«Bajar todo» en la página del paquete.
"""

from __future__ import annotations

import argparse
import io
import sys
import urllib.error
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import al_motor  # noqa: E402

DESTINO_DEFECTO = r"D:\USUARIO CARTERA\Documents"
# El primer renglón dice de qué paquete es la carpeta (paquete_coosalud.MARCA_AL_PC).
MARCA = "PAQUETE DEL MOTOR.txt"


def _parte_segura(parte: str) -> bool:
    """Un pedazo de ruta que no se sale de la carpeta: ni «..», ni «C:», ni «\\»."""
    return parte not in ("", ".", "..", "/") and not any(c in parte for c in ":\\")


def _marca_de(carpeta: Path) -> str:
    try:
        return (carpeta / MARCA).read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return ""


def carpeta_libre(destino: Path, nombre: str, marca: str) -> Path:
    """La carpeta del paquete: la de su fecha, o la siguiente libre si esa es de otro
    paquete o se armó a mano."""
    n = 1
    while True:
        candidata = destino / (nombre if n == 1 else f"{nombre} ({n})")
        if not candidata.exists() or (candidata.is_dir() and _marca_de(candidata) == marca):
            return candidata
        n += 1


def _anterior(ruta: Path, cuando: datetime) -> Path:
    base = f"{ruta.stem} (anterior {cuando:%d-%m-%Y %H-%M})"
    nueva = ruta.with_name(base + ruta.suffix)
    n = 2
    while nueva.exists():
        nueva = ruta.with_name(f"{base} {n}{ruta.suffix}")
        n += 1
    return nueva


def copiar(contenido: bytes, destino: Path, ahora: datetime | None = None) -> dict:
    """Abre el ZIP del motor en `destino`. Devuelve la carpeta y lo que hizo."""
    ahora = ahora or datetime.now()
    zf = zipfile.ZipFile(io.BytesIO(contenido))
    nombres = [n for n in zf.namelist() if not n.endswith("/")]
    raices = {PurePosixPath(n).parts[0] for n in nombres}
    if len(raices) != 1:
        raise ValueError("el ZIP del motor no trae una sola carpeta del paquete")
    raiz = raices.pop()
    if not _parte_segura(raiz):
        raise ValueError(f"el ZIP trae una carpeta que no se puede abrir: {raiz}")
    marca = ""
    if f"{raiz}/{MARCA}" in nombres:
        marca = zf.read(f"{raiz}/{MARCA}").decode("utf-8").splitlines()[0].strip()
    carpeta = carpeta_libre(destino, raiz, marca)
    hecho = {"carpeta": carpeta, "nuevos": 0, "iguales": 0, "cambiados": 0}
    for nombre in nombres:
        partes = PurePosixPath(nombre).parts[1:]
        if not partes or not all(_parte_segura(p) for p in partes):
            raise ValueError(f"el ZIP trae una ruta que no se puede abrir: {nombre}")
        datos = zf.read(nombre)
        ruta = carpeta.joinpath(*partes)
        if ruta.is_file():
            if ruta.read_bytes() == datos:
                hecho["iguales"] += 1
                continue
            ruta.rename(_anterior(ruta, ahora))
            hecho["cambiados"] += 1
        else:
            hecho["nuevos"] += 1
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(datos)
    return hecho


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--proceso", type=int, required=True, help="el paquete en «Subir Excel»")
    ap.add_argument(
        "--destino",
        type=Path,
        default=Path(DESTINO_DEFECTO),
        help="donde se crea la carpeta COOSALUD <fecha> (CO-02)",
    )
    a = ap.parse_args(argv)
    n = int(a.proceso)
    print(f"Bajando del motor el paquete del proceso {n}...")
    try:
        contenido = al_motor.pedir(f"/entrada-unica/agente/procesos/{n}/al-pc", timeout=900)
    except al_motor.SinMotor as e:
        print(f"{e}. Desde la consola, baje el paquete con «Bajar todo» en su página.")
        return 2
    except urllib.error.HTTPError as e:
        print(f"El motor no dio el paquete del proceso {n} ({e.code}): {e.read()[:300]!r}")
        return 2
    except (urllib.error.URLError, OSError) as e:
        print(f"No pude bajar del motor el paquete del proceso {n}: {e}")
        return 2
    print(f"Recibido: {len(contenido) / (1024 * 1024):,.1f} MB.")
    try:
        hecho = copiar(contenido, a.destino)
    except (zipfile.BadZipFile, ValueError) as e:
        print(f"No se copió nada: {e}.")
        return 1
    except OSError as e:
        print(f"No pude escribir en {a.destino}: {e}")
        return 1
    carpeta = hecho["carpeta"]
    if hecho["cambiados"]:
        print(
            f"{hecho['cambiados']} archivo(s) habían cambiado: el de antes quedó con "
            "«(anterior …)» en el nombre."
        )
    print(
        f"Quedó en «{carpeta.name}», dentro de «{carpeta.parent.name}»: "
        f"{hecho['nuevos']} archivo(s) nuevo(s), {hecho['iguales']} igual(es) y "
        f"{hecho['cambiados']} cambiado(s)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
