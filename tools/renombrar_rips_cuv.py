r"""renombrar_rips_cuv.py — Deja el RIPS y el CUV con el nombre corto del paquete.

Recorre una carpeta y todas sus subcarpetas y renombra dos archivos de cada
factura:

    ResultadosDoker_HUS576137_141026084742091.json  ->  CUV_HUS576137.json
    Rips_HUS576137.json                             ->  HUS576137.json

El número de la factura (`HUS576137`) se conserva tal cual. Lo que se quita es
el pegote de fecha y hora del final (`_141026084742091`), que es el momento en
que el validador del Ministerio corrió, y el prefijo `Rips_`.

Lo pidió Yesid el 05-11-2026. Antes de aplicarlo, lea el AVISO de abajo.

AVISO — lo que los datos dicen de estos dos nombres
---------------------------------------------------
Las carpetas de envíos ya radicados del hospital (`ENV-225060-OK`, en el share)
traen los archivos así:

    FEV_900006037_HUS487523.xml
    Rips_HUS487523.json              <- el RIPS **con** su prefijo
    CUV_900006037_HUS487523.json     <- el CUV **con** el NIT

O sea que de los dos renombres que se piden, uno arregla y el otro rompe:

* **El CUV: arregla.** `ResultadosDoker_...json` no lo reconoce nadie: el
  armador de paquetes (`tools/radicar_facturacion.py`) lo deja «Sin clasificar»
  y la factura sale `SIN_CUV`. Con el nombre nuevo ya lo reconoce como CUV.
* **El RIPS: rompe.** `Rips_HUS576137.json` se reconoce como RIPS;
  `HUS576137.json`, a secas, no. Sin un arreglo, la factura saldría `SIN_RIPS`.
  Por eso este cambio **también** le enseña al armador que un `HUS<número>.json`
  pelado es el RIPS (ver `_PREFIJOS_SOPORTE` en `radicar_facturacion.py`).

Se aplica lo que pidió el auditor, que es la regla del repositorio. Si alguna
entidad rechaza el nombre corto, `--formato con-nit` deja los dos nombres como
los traen los envíos ya radicados, sin tocar este bot.

CÓMO SE CORRE (Windows, sesión normal, SIN administrador)
---------------------------------------------------------
    cd C:\motor-glosas\repo\tools

    REM 1) Simulacro: dice qué haría y NO toca ningún archivo. Siempre primero.
    py renombrar_rips_cuv.py "D:\USUARIO CARTERA\Documents\PRUEBA RIPS"

    REM 2) Copiar con el nombre nuevo, sin tocar el origen (lo más seguro)
    py renombrar_rips_cuv.py "<origen>" --copiar-a "D:\USUARIO CARTERA\Documents\RIPS RENOMBRADOS"

    REM 3) Renombrar de verdad, en el sitio
    py renombrar_rips_cuv.py "<origen>" --aplicar

OJO CON DÓNDE SE CORRE
----------------------
Los archivos de verdad viven en el sistema de Facturación
(`\\172.16.32.83\factura_electronica_net22\...`). Renombrar ahí le cambia los
nombres a Facturación, no solo a Cartera. Para eso está `--copiar-a`: se lleva
una copia con el nombre nuevo y el original se queda quieto. `--aplicar` sobre
net22 solo con la orden expresa de Yesid.

LO QUE NUNCA HACE
-----------------
* No pisa un archivo que ya exista con contenido distinto: lo reporta y sigue.
* No borra nada.
* No adivina cuál de dos validaciones de la misma factura vale: se queda con la
  más nueva (la del número más alto del final) y deja dicha la otra por nombre.
* Correrlo dos veces no hace daño: lo ya renombrado sale «YA_ESTABA».

Deja un informe `.csv` con un renglón por archivo, para poder revisar sin fe
ciega. Puro Python de la librería estándar: no instala nada.
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import logging
import os
import re
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

logger = logging.getLogger("renombrar_rips_cuv")

#: NIT del prestador (E.S.E. HUS). Sale del propio RIPS: `numDocumentoIdObligado`.
NIT_HUS = "900006037"

#: `ResultadosDoker_HUS576137_141026084742091.json`. Se acepta «Doker» (como lo
#: escribe el validador de verdad) y «Docker», por si lo corrigen algún día.
RE_CUV_ORIGEN = re.compile(r"^resultados?doc?ker_(hus\d+)_(\d+)\.json$", re.IGNORECASE)
#: `Rips_HUS576137.json`
RE_RIPS_ORIGEN = re.compile(r"^rips_(hus\d+)\.json$", re.IGNORECASE)
#: Los que ya quedaron con el nombre nuevo, para no volver a tocarlos.
RE_CUV_LISTO = re.compile(r"^cuv_(?:\d+_)?(hus\d+)\.json$", re.IGNORECASE)
RE_RIPS_LISTO = re.compile(r"^(hus\d+)\.json$", re.IGNORECASE)

#: La convención de Yesid para lo que producen los bots (G-42, 04-11-2026):
#: `D:\USUARIO CARTERA\Documents\<FRENTE> <DD-MM-AAAA>\`. Nunca dentro del
#: repositorio: el autodespliegue hace `git reset --hard`.
BASE_SALIDA = Path(r"D:\USUARIO CARTERA\Documents")
FRENTE = "RENOMBRAR RIPS CUV"

CADA_CUANTO_AVISA = 2000


@dataclass
class Fila:
    """Un renglón del informe: un archivo y qué se hizo (o se haría) con él."""

    carpeta: str
    nombre_viejo: str
    nombre_nuevo: str
    tipo: str
    estado: str
    detalle: str = ""


def se_puede_escribir(carpeta: Path) -> bool:
    """Si de verdad se puede escribir en esa carpeta.

    Se prueba escribiendo un archivo y borrándolo, no con `os.access`, porque
    en los recursos de red de Windows `os.access` contesta que sí y después la
    escritura falla.
    """
    testigo = carpeta / f".prueba_escritura_{os.getpid()}"
    try:
        testigo.touch()
        testigo.unlink()
        return True
    except OSError:
        return False


def carpeta_alterna(fecha: date | None = None) -> Path:
    r"""Dónde se guarda el informe cuando no se puede escribir donde se leyó.

    Sigue la convención de Yesid (G-42): «usa
    `D:\USUARIO CARTERA\Documents\<FRENTE> <fecha>\`». Si ese disco no existe
    —en el contenedor, o en otro equipo— se cae a Documentos del usuario, con
    la misma forma de nombre.

    Está aparte a propósito: así una prueba puede cambiarla sin tocar
    `Path.home`, que es de toda la librería estándar.
    """
    nombre = f"{FRENTE} {(fecha or date.today()):%d-%m-%Y}"
    if BASE_SALIDA.is_dir():
        return BASE_SALIDA / nombre
    return Path.home() / "Documents" / nombre


def nombre_cuv(factura: str, formato: str, nit: str = NIT_HUS) -> str:
    """El nombre nuevo del CUV. `corto` es el que pidió Yesid; `con-nit`, el de
    los envíos ya radicados (`CUV_900006037_HUS487523.json`)."""
    if formato == "con-nit":
        return f"CUV_{nit}_{factura}.json"
    return f"CUV_{factura}.json"


def nombre_rips(factura: str, formato: str) -> str:
    """El nombre nuevo del RIPS. `corto` lo deja pelado, como pidió Yesid;
    `con-nit` lo deja como está en los envíos ya radicados (`Rips_...`)."""
    if formato == "con-nit":
        return f"Rips_{factura}.json"
    return f"{factura}.json"


def _mas_nueva(archivos: list[tuple[Path, str]]) -> tuple[Path, str]:
    """De varias validaciones de la misma factura, la del número más alto del
    final, que es la más reciente. Se devuelve con su marca, para poder decir
    en el informe cuál ganó."""
    return max(archivos, key=lambda par: (int(par[1]), par[0].name))


def planear(raiz: Path, formato: str, nit: str = NIT_HUS) -> list[Fila]:
    """Recorre `raiz` y decide, archivo por archivo, qué habría que hacer.

    No toca el disco: solo mira nombres. Así el simulacro y la corrida de
    verdad deciden exactamente lo mismo.
    """
    cuv_por_factura: dict[tuple[Path, str], list[tuple[Path, str]]] = defaultdict(list)
    cuv_ya_listos: set[tuple[Path, str]] = set()
    filas: list[Fila] = []
    vistos = 0

    for carpeta_actual, _dirs, nombres in os.walk(raiz):
        aqui = Path(carpeta_actual)
        for nombre in sorted(nombres):
            vistos += 1
            if vistos % CADA_CUANTO_AVISA == 0:
                logger.info(f"  … {vistos} archivos revisados, sigo en {aqui}")
            if (m := RE_CUV_ORIGEN.match(nombre)) is not None:
                cuv_por_factura[(aqui, m.group(1).upper())].append((aqui / nombre, m.group(2)))
            elif (m := RE_RIPS_ORIGEN.match(nombre)) is not None:
                factura = m.group(1).upper()
                filas.append(
                    Fila(str(aqui), nombre, nombre_rips(factura, formato), "RIPS", "POR_HACER")
                )
            elif (m := RE_CUV_LISTO.match(nombre)) is not None:
                cuv_ya_listos.add((aqui, m.group(1).upper()))
                filas.append(Fila(str(aqui), nombre, nombre, "CUV", "YA_ESTABA"))
            elif (m := RE_RIPS_LISTO.match(nombre)) is not None:
                filas.append(Fila(str(aqui), nombre, nombre, "RIPS", "YA_ESTABA"))

    for (aqui, factura), candidatos in cuv_por_factura.items():
        gana, _marca = _mas_nueva(candidatos)
        if (aqui, factura) in cuv_ya_listos:
            # La carpeta ya tiene su CUV renombrado (de una corrida anterior).
            # No se pisa: si esta validación fuera la buena, lo decide el auditor.
            filas.append(
                Fila(
                    str(aqui),
                    gana.name,
                    "",
                    "CUV",
                    "DUPLICADO_NO_TOCADO",
                    f"la carpeta ya tiene el CUV de {factura}: no se pisa. Si esta "
                    f"validación es la buena, borre el CUV viejo y vuelva a correr",
                )
            )
        else:
            filas.append(
                Fila(str(aqui), gana.name, nombre_cuv(factura, formato, nit), "CUV", "POR_HACER")
            )
        for otro, _m in candidatos:
            if otro != gana:
                filas.append(
                    Fila(
                        str(aqui),
                        otro.name,
                        "",
                        "CUV",
                        "DUPLICADO_NO_TOCADO",
                        f"hay varias validaciones de {factura}; se usa la más nueva, {gana.name}",
                    )
                )

    filas.sort(key=lambda f: (f.carpeta, f.nombre_viejo))
    return filas


def _ya_es_el_mismo(viejo: Path, nuevo: Path) -> bool:
    """Si el destino ya existe y es el mismo archivo, byte por byte."""
    try:
        return filecmp.cmp(viejo, nuevo, shallow=False)
    except OSError:
        return False


def ejecutar(filas: list[Fila], aplicar: bool, copiar_a: Path | None) -> list[Fila]:
    """Hace (o simula) lo que `planear` decidió, y deja cada renglón con su
    estado final. Nunca pisa un archivo distinto y nunca borra nada."""
    hechos = 0
    for fila in filas:
        if fila.estado != "POR_HACER":
            continue
        viejo = Path(fila.carpeta) / fila.nombre_viejo
        destino_dir = copiar_a if copiar_a is not None else Path(fila.carpeta)
        nuevo = destino_dir / fila.nombre_nuevo

        if nuevo.exists() and nuevo != viejo:
            if _ya_es_el_mismo(viejo, nuevo):
                fila.estado = "YA_ESTABA"
                fila.detalle = f"{nuevo} ya existe y es el mismo archivo"
            else:
                fila.estado = "CHOCA"
                fila.detalle = f"{nuevo} ya existe con contenido distinto: no se pisa"
            continue

        if not aplicar:
            fila.estado = "SIMULACRO"
            continue

        try:
            if copiar_a is not None:
                destino_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(viejo, nuevo)
                fila.estado = "COPIADO"
            else:
                viejo.rename(nuevo)
                fila.estado = "RENOMBRADO"
            hechos += 1
            if hechos % 200 == 0:
                logger.info(f"  … {hechos} archivos listos")
        except OSError as exc:
            fila.estado = "ERROR"
            fila.detalle = str(exc)
    return filas


def escribir_informe(filas: list[Fila], destino: Path) -> Path:
    """Deja el informe `.csv`, un renglón por archivo. Si no se puede escribir
    donde se pidió, se va a la carpeta de la convención (G-42) y se dice."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["CARPETA", "NOMBRE ANTERIOR", "NOMBRE NUEVO", "TIPO", "ESTADO", "DETALLE"])
        for f in filas:
            w.writerow([f.carpeta, f.nombre_viejo, f.nombre_nuevo, f.tipo, f.estado, f.detalle])
    return destino


def resumen(filas: list[Fila]) -> dict[str, int]:
    """Cuántos archivos quedaron en cada estado."""
    cuenta: dict[str, int] = defaultdict(int)
    for f in filas:
        cuenta[f.estado] += 1
    return dict(cuenta)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Renombra ResultadosDoker_HUS…_….json -> CUV_HUS….json y "
            "Rips_HUS….json -> HUS….json, en una carpeta y sus subcarpetas."
        )
    )
    ap.add_argument("carpeta", type=Path, help="Carpeta raíz que se recorre.")
    ap.add_argument(
        "--aplicar",
        action="store_true",
        help="Renombrar de verdad. Sin esto es un simulacro y no se toca nada.",
    )
    ap.add_argument(
        "--copiar-a",
        type=Path,
        default=None,
        metavar="CARPETA",
        help="En vez de renombrar en el sitio, copiar con el nombre nuevo acá. "
        "Es lo recomendado cuando el origen es el sistema de Facturación.",
    )
    ap.add_argument(
        "--formato",
        choices=("corto", "con-nit"),
        default="corto",
        help="corto (por omisión): CUV_HUS….json y HUS….json, lo que pidió Yesid. "
        "con-nit: CUV_<NIT>_HUS….json y Rips_HUS….json, como los envíos ya radicados.",
    )
    ap.add_argument("--nit", default=NIT_HUS, help=f"NIT del prestador (por omisión {NIT_HUS}).")
    ap.add_argument("--informe", type=Path, default=None, help="Dónde dejar el .csv del informe.")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    if not args.carpeta.is_dir():
        logger.error(f"No existe la carpeta: {args.carpeta}")
        return 2

    copiar_a = args.copiar_a
    if copiar_a is not None and args.aplicar is False:
        logger.info("Simulacro: se dice qué se copiaría, sin copiar nada.")

    logger.info(f"Revisando {args.carpeta} y sus subcarpetas…")
    filas = planear(args.carpeta, args.formato, args.nit)
    if not filas:
        logger.info("No se encontró ningún Rips_HUS….json ni ResultadosDoker_….json.")
        return 0

    filas = ejecutar(filas, args.aplicar, copiar_a)

    hoy = date.today()
    nombre_csv = f"RENOMBRAR_RIPS_CUV_{hoy:%d%m%Y}.csv"
    if args.informe is not None:
        destino = args.informe
    elif se_puede_escribir(args.carpeta):
        destino = args.carpeta / nombre_csv
    else:
        destino = carpeta_alterna(hoy) / nombre_csv
        logger.warning(f"No se puede escribir en {args.carpeta}: el informe se va a {destino}")
    escribir_informe(filas, destino)

    cuenta = resumen(filas)
    logger.info("")
    logger.info("── Resumen ──")
    for estado in sorted(cuenta):
        logger.info(f"  {estado:22s} {cuenta[estado]}")
    logger.info(f"  Informe: {destino}")
    if not args.aplicar:
        logger.info("")
        logger.info("Fue un SIMULACRO: no se tocó ningún archivo.")
        logger.info("Para hacerlo de verdad, repita el comando con  --aplicar")

    hay_que_revisar = cuenta.get("CHOCA", 0) + cuenta.get("ERROR", 0)
    return 1 if hay_que_revisar else 0


if __name__ == "__main__":
    raise SystemExit(main())
