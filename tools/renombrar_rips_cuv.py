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

Se aplica lo que pidió el auditor, que es la regla del repositorio. Y para que
no haya que tocar código si una entidad pide otra cosa, las dos cosas que
cambian de entidad a entidad quedaron **marcables** (lo pidió Yesid el
05-11-2026: «que marque las dos opciones, que si va el NIT o no va el ZIP»):

    --nit si | no            CUV_900006037_HUS576137.json  ó  CUV_HUS576137.json
    --zip si | no            además HUS576137.zip con los archivos dentro
    --prefijo-rips si | no   Rips_HUS576137.json           ó  HUS576137.json

Por omisión las tres van en `no`, que es lo que pidió primero: nombre corto,
RIPS pelado y carpeta sin ZIP (RF-10, «una carpeta, no un ZIP»). El doble clic
`RENOMBRAR_RIPS_CUV.cmd` pregunta las dos primeras, para marcarlas sin
acordarse de ningún comando.

CÓMO SE CORRE (Windows, sesión normal, SIN administrador)
---------------------------------------------------------
    cd C:\motor-glosas\repo\tools

    REM 1) Simulacro: dice qué haría y NO toca ningún archivo. Siempre primero.
    py renombrar_rips_cuv.py "D:\USUARIO CARTERA\Documents\PRUEBA RIPS"

    REM 2) Copiar con el nombre nuevo, sin tocar el origen (lo más seguro)
    py renombrar_rips_cuv.py "<origen>" --copiar-a "D:\USUARIO CARTERA\Documents\RIPS RENOMBRADOS"

    REM 3) Renombrar de verdad, en el sitio
    py renombrar_rips_cuv.py "<origen>" --aplicar

    REM 4) Con el NIT en el CUV y con un ZIP por factura
    py renombrar_rips_cuv.py "<origen>" --aplicar --nit si --zip si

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
import zipfile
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
    factura: str = ""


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


@dataclass(frozen=True)
class Opciones:
    """Las dos opciones que Yesid pidió poder marcar (05-11-2026), más la del
    prefijo del RIPS.

    * `con_nit`: el CUV lleva el NIT del hospital en el nombre
      (`CUV_900006037_HUS487523.json`), como los envíos ya radicados. Sin esto
      queda corto (`CUV_HUS487523.json`), que es lo que pidió primero.
    * `con_zip`: además de los archivos, se deja un ZIP por factura con sus
      archivos dentro. Sin esto queda la carpeta pelada, que es lo que manda
      RF-10 («una carpeta, no un ZIP»).
    * `con_prefijo_rips`: el RIPS conserva su `Rips_`. Sin esto queda pelado
      (`HUS487523.json`), que es lo que pidió.
    """

    con_nit: bool = False
    con_zip: bool = False
    con_prefijo_rips: bool = False
    nit: str = NIT_HUS

    def como_se_llama(self) -> str:
        """Una línea para que quede dicho en pantalla con qué se corrió."""
        return (
            f"CUV {'CON' if self.con_nit else 'SIN'} el NIT · "
            f"RIPS {'con' if self.con_prefijo_rips else 'sin'} el prefijo «Rips_» · "
            f"{'CON' if self.con_zip else 'SIN'} ZIP por factura"
        )


def nombre_cuv(factura: str, opciones: Opciones) -> str:
    """El nombre nuevo del CUV, según las opciones marcadas."""
    if opciones.con_nit:
        return f"CUV_{opciones.nit}_{factura}.json"
    return f"CUV_{factura}.json"


def nombre_rips(factura: str, opciones: Opciones) -> str:
    """El nombre nuevo del RIPS, según las opciones marcadas."""
    if opciones.con_prefijo_rips:
        return f"Rips_{factura}.json"
    return f"{factura}.json"


def _fecha_de_la_marca(marca: str) -> tuple[int, ...]:
    """La marca del final va DÍA-MES-AÑO hora-min-seg milésimas
    (`141026084742091` = 14-10-26 08:47:42). Se devuelve en orden año-mes-día
    para poder compararla. Si no tiene esa forma, cuenta como la más vieja.

    Es la misma regla de `verificar_cuv_notas.fecha_de_la_validacion`; está
    repetida a propósito porque este bot se usa suelto, sin el repositorio, y
    una prueba vigila que las dos digan lo mismo.
    """
    if len(marca) < 12 or not marca[:12].isdigit():
        return (0,)
    dd, mm, aa, hh, mi, ss = (int(marca[i : i + 2]) for i in range(0, 12, 2))
    if not (1 <= dd <= 31 and 1 <= mm <= 12):
        return (0,)
    return (2000 + aa, mm, dd, hh, mi, ss, int(marca[12:] or 0))


def _mas_nueva(archivos: list[tuple[Path, str]]) -> tuple[Path, str]:
    """De varias validaciones de la misma factura, la más reciente por FECHA.
    Se devuelve con su marca, para poder decir en el informe cuál ganó.

    09-11-2026: antes comparaba el número tal cual, y como va día-mes-año, una
    del 30-10 (`301026…`) le ganaba a una del 05-11 (`051126…`)."""
    return max(archivos, key=lambda par: (_fecha_de_la_marca(par[1]), par[0].name))


def planear(raiz: Path, opciones: Opciones) -> list[Fila]:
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
                    Fila(
                        str(aqui),
                        nombre,
                        nombre_rips(factura, opciones),
                        "RIPS",
                        "POR_HACER",
                        factura=factura,
                    )
                )
            elif (m := RE_CUV_LISTO.match(nombre)) is not None:
                cuv_ya_listos.add((aqui, m.group(1).upper()))
                filas.append(
                    Fila(str(aqui), nombre, nombre, "CUV", "YA_ESTABA", factura=m.group(1).upper())
                )
            elif (m := RE_RIPS_LISTO.match(nombre)) is not None:
                filas.append(
                    Fila(str(aqui), nombre, nombre, "RIPS", "YA_ESTABA", factura=m.group(1).upper())
                )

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
                Fila(
                    str(aqui),
                    gana.name,
                    nombre_cuv(factura, opciones),
                    "CUV",
                    "POR_HACER",
                    factura=factura,
                )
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


def empaquetar(filas: list[Fila], copiar_a: Path | None, aplicar: bool) -> list[Path]:
    """Deja un ZIP por factura con los archivos de esa factura dentro.

    Es la opción `--zip si`. Por omisión no se arma: RF-10 dice «una carpeta,
    no un ZIP», y el perfil viejo de COOSALUD de junio decía `ZIP_FACTURA`. Con
    esto, el que lo pida lo tiene sin tocar código.

    El ZIP se llama `<factura>.zip` y queda junto a los archivos (o en la
    carpeta de `--copiar-a`, si se copió). Los archivos van planos dentro, sin
    carpetas. No se borra nada: los sueltos se quedan donde están.
    """
    # Una factura con algo por revisar NO se empaqueta, completa. Si el RIPS no
    # se pudo renombrar porque ya había otro archivo con ese nombre, meter ese
    # otro al ZIP radicaría la factura con el RIPS equivocado. Mejor sin ZIP y
    # dicho en el informe, que con un ZIP que parece bueno y no lo es.
    con_problema = {
        (Path(f.carpeta), f.factura) for f in filas if f.estado in {"CHOCA", "ERROR"} and f.factura
    }

    por_factura: dict[tuple[Path, str], list[str]] = defaultdict(list)
    for fila in filas:
        if not fila.factura or fila.estado == "DUPLICADO_NO_TOCADO":
            continue
        if (Path(fila.carpeta), fila.factura) in con_problema:
            continue
        carpeta = copiar_a if copiar_a is not None else Path(fila.carpeta)
        por_factura[(carpeta, fila.factura)].append(fila.nombre_nuevo)

    for _carpeta, factura in sorted(con_problema):
        logger.warning(f"  {factura}: no se arma el ZIP, tiene renglones por revisar")

    hechos: list[Path] = []
    for (carpeta, factura), nombres in sorted(por_factura.items(), key=lambda kv: str(kv[0])):
        zip_destino = carpeta / f"{factura}.zip"
        hechos.append(zip_destino)
        if not aplicar:
            continue
        try:
            with zipfile.ZipFile(zip_destino, "w", zipfile.ZIP_DEFLATED) as z:
                for nombre in sorted(set(nombres)):
                    archivo = carpeta / nombre
                    if archivo.is_file():
                        z.write(archivo, arcname=nombre)
        except OSError as exc:
            logger.warning(f"No se pudo armar {zip_destino}: {exc}")
    return hechos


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
        "--nit",
        choices=("si", "no"),
        default="no",
        help="si: el CUV lleva el NIT (CUV_900006037_HUS576137.json), como los "
        "envíos ya radicados. no (por omisión): corto (CUV_HUS576137.json).",
    )
    ap.add_argument(
        "--zip",
        dest="zip_",
        choices=("si", "no"),
        default="no",
        help="si: además deja un ZIP por factura (HUS576137.zip) con sus archivos "
        "dentro. no (por omisión): la carpeta pelada, como manda RF-10.",
    )
    ap.add_argument(
        "--prefijo-rips",
        choices=("si", "no"),
        default="no",
        help="si: el RIPS conserva su «Rips_» (Rips_HUS576137.json). "
        "no (por omisión): queda pelado (HUS576137.json), lo que pidió Yesid.",
    )
    ap.add_argument(
        "--nit-del-prestador",
        default=NIT_HUS,
        metavar="NIT",
        help=f"El NIT que se escribe cuando --nit si (por omisión {NIT_HUS}, el del HUS).",
    )
    ap.add_argument("--informe", type=Path, default=None, help="Dónde dejar el .csv del informe.")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    if not args.carpeta.is_dir():
        logger.error(f"No existe la carpeta: {args.carpeta}")
        return 2

    copiar_a = args.copiar_a
    if copiar_a is not None and args.aplicar is False:
        logger.info("Simulacro: se dice qué se copiaría, sin copiar nada.")

    opciones = Opciones(
        con_nit=args.nit == "si",
        con_zip=args.zip_ == "si",
        con_prefijo_rips=args.prefijo_rips == "si",
        nit=args.nit_del_prestador,
    )
    logger.info(f"Opciones marcadas: {opciones.como_se_llama()}")
    logger.info(
        f"  Así quedarán:  {nombre_rips('HUS576137', opciones)}  y  "
        f"{nombre_cuv('HUS576137', opciones)}" + ("  +  HUS576137.zip" if opciones.con_zip else "")
    )
    logger.info("")
    logger.info(f"Revisando {args.carpeta} y sus subcarpetas…")
    filas = planear(args.carpeta, opciones)
    if not filas:
        logger.info("No se encontró ningún Rips_HUS….json ni ResultadosDoker_….json.")
        return 0

    filas = ejecutar(filas, args.aplicar, copiar_a)
    zips = empaquetar(filas, copiar_a, args.aplicar) if opciones.con_zip else []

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
    if zips:
        logger.info(f"  {'ZIP por factura':22s} {len(zips)}")
    logger.info(f"  Informe: {destino}")
    if not args.aplicar:
        logger.info("")
        logger.info("Fue un SIMULACRO: no se tocó ningún archivo.")
        logger.info("Para hacerlo de verdad, repita el comando con  --aplicar")

    hay_que_revisar = cuenta.get("CHOCA", 0) + cuenta.get("ERROR", 0)
    return 1 if hay_que_revisar else 0


if __name__ == "__main__":
    raise SystemExit(main())
