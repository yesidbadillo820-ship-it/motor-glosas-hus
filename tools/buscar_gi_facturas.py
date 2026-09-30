# -*- coding: utf-8 -*-
"""buscar_gi_facturas.py - En que paquete GI quedo la respuesta de una factura.

Para las filas del consolidado que tienen el GI en #N/D (o vacio) y hay que
MIRAR antes de ponerle un numero. El bot no escribe nada: solo busca y
muestra, factura por factura, la evidencia que hay en el disco.

Donde busca (un solo recorrido, igual que armar_gi_notificacion.py):
  D:\\USUARIO CARTERA\\Documents  y las carpetas de pantallazos de los robots
  (C:\\motor-glosas\\repo\\evidencias_glosa y EVIDENCIA).

Que muestra de cada factura:
  - PANTALLAZOS de respuesta (SIMED: HUS<n>_<AAAAMMDD>_<HHMMSS>.png, con su
    fecha; COOSALUD: HUS<n>_cierre.png, con la fecha del archivo) y en que
    carpeta GI esta cada uno, si esta en una.
  - REPORTES del robot (reporte*.csv: factura, objeciones, estado, detalle):
    que estado le dio el robot a la factura en cada corrida.
  - ARCHIVOS de las carpetas GI (Excel, CSV, JSON, TXT) que la nombran.
  - Y al final una lectura: en que carpetas GI aparece. Si aparece en una
    sola, ese es el GI que la evidencia sostiene; si en varias o en ninguna,
    lo decide el auditor con lo que se muestra.

USO (PowerShell, sesion normal, sin administrador):
    cd C:\\motor-glosas\\repo
    py tools\\buscar_gi_facturas.py HUS0000549713 551425 548749
    py tools\\buscar_gi_facturas.py --excel "D:\\USUARIO CARTERA\\Downloads\\09 SEPTIEMBRE.xlsx"

Con --excel toma de la hoja INICIAL las filas del responsable (por defecto
YESID) cuyo CONSECUTIVO GI dice #N/D o #N/A (las vacias son trabajo de
armar_gi_notificacion.py), y muestra ademas la fecha de la glosa de cada una.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armar_gi_notificacion import (  # noqa: E402
    EVIDENCIAS_ROBOT,
    RAIZ_DEFECTO,
    SALTAR,
    como_fecha,
    indexar,
    normal,
    numero,
)

RE_GI = re.compile(r"^GI-\d+-\d+-\d{4}$", re.IGNORECASE)
TEXTO = {".csv", ".txt", ".json"}
TOPE_BYTES = 25 * 1024 * 1024  # un archivo mas grande no es un reporte
# Como llega el error de un BUSCARV: el archivo lo guarda en ingles (#N/A)
# aunque Excel en espanol lo muestre como #N/D.
GI_EN_ERROR = {"#N/A", "#N/D"}
RE_NUM = re.compile(r"(?:HUS0*|FACTURA\s+0*)(\d+)(?!\d)", re.IGNORECASE)


@dataclass
class Rastro:
    """Lo que se encontro de una factura."""

    pantallazos: list[tuple[date, Path]] = field(default_factory=list)
    reportes: list[tuple[Path, str]] = field(default_factory=list)
    archivos: list[tuple[Path, str]] = field(default_factory=list)


def gi_de(ruta: Path) -> str | None:
    """La carpeta GI-..-....-.... que contiene la ruta, si hay una."""
    for parte in reversed(ruta.parts):
        if RE_GI.match(parte):
            return parte.upper()
    return None


def numeros_en(texto: str) -> set[str]:
    """Las facturas que nombra un texto: HUS0000549713, HUS549713 o
    'Factura 549713' (el detalle del reporte del robot), nunca un numero suelto."""
    return {m.lstrip("0") for m in RE_NUM.findall(texto)}


def archivos_a_leer(raices: list[Path]) -> list[Path]:
    """Los reportes del robot en cualquier parte, y los Excel/CSV/JSON/TXT que
    estan dentro de una carpeta GI."""
    salida: list[Path] = []
    vistos: set[Path] = set()
    pendientes = list(raices)
    while pendientes:
        carpeta = pendientes.pop()
        try:
            clave = carpeta.resolve()
        except OSError:
            continue
        if clave in vistos:
            continue
        vistos.add(clave)
        try:
            with os.scandir(carpeta) as it:
                entradas = list(it)
        except OSError:
            continue
        for e in entradas:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in SALTAR:
                        pendientes.append(Path(e.path))
                    continue
                p = Path(e.path)
                ext = p.suffix.lower()
                if ext not in TEXTO | {".xlsx"} or e.name.startswith("~$"):
                    continue
                if e.stat().st_size > TOPE_BYTES:
                    continue
            except OSError:
                continue
            es_reporte = ext == ".csv" and e.name.lower().startswith("reporte")
            if es_reporte or gi_de(p):
                salida.append(p)
    return salida


def leer_texto(p: Path) -> str:
    for cod in ("utf-8-sig", "latin-1"):
        try:
            return p.read_text(encoding=cod)
        except UnicodeDecodeError:
            continue
        except OSError:
            return ""
    return ""


def filas_de(p: Path) -> list[str]:
    """El archivo como renglones de texto (un Excel, celda por celda)."""
    if p.suffix.lower() == ".xlsx":
        try:
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        except Exception:  # noqa: BLE001 - un Excel danado no tumba la busqueda
            return []
        filas = []
        try:
            for ws in wb.worksheets:
                for fila in ws.iter_rows(values_only=True):
                    filas.append(
                        f"[{ws.title}] " + " | ".join(str(v) for v in fila if v is not None)
                    )
        finally:
            wb.close()
        return filas
    texto = leer_texto(p)
    if p.suffix.lower() == ".json":
        try:
            texto = json.dumps(json.loads(texto), ensure_ascii=False)
        except ValueError:
            pass
    return texto.splitlines()


def estados_del_reporte(p: Path) -> dict[str, list[str]]:
    """Del reporte del robot (factura, objeciones, estado, detalle): lo que
    dijo de cada factura."""
    salida: dict[str, list[str]] = {}
    try:
        for fila in csv.DictReader(io.StringIO(leer_texto(p))):
            for n in numeros_en(str(fila.get("factura") or "")):
                obj = fila.get("objeciones") or "?"
                detalle = (fila.get("detalle") or "").strip()
                texto = f"{fila.get('estado')} ({obj} objeciones) {detalle}".strip()
                salida.setdefault(n, []).append(texto)
    except csv.Error:
        pass
    return salida


def filas_con_gi_pendiente(excel: Path, responsable: str) -> list[tuple[str, date | None]]:
    """Las facturas del responsable cuyo GI quedo en #N/D (#N/A en el archivo)."""
    wb = openpyxl.load_workbook(excel, read_only=True, data_only=True)
    try:
        if "INICIAL" not in wb.sheetnames:
            raise SystemExit(f"{excel.name} no tiene hoja INICIAL")
        filas = wb["INICIAL"].iter_rows(values_only=True)
        col = {normal(v): i for i, v in enumerate(next(filas)) if v is not None}
        for n in ("RESPONSABLE", "NUMERO DE FACTURA", "CONSECUTIVO GI"):
            if n not in col:
                raise SystemExit(f"a la hoja INICIAL le falta la columna {n}")
        c_glo = col.get("FECHA NOTIFICACION OBJECION")
        salida = []
        for f in filas:
            if responsable.upper() not in str(f[col["RESPONSABLE"]] or "").upper():
                continue
            if str(f[col["CONSECUTIVO GI"]] or "").strip().upper() not in GI_EN_ERROR:
                continue
            fac = f[col["NUMERO DE FACTURA"]]
            if fac:
                salida.append(
                    (str(fac).strip(), como_fecha(f[c_glo]) if c_glo is not None else None)
                )
        return salida
    finally:
        wb.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("facturas", nargs="*", help="HUS0000549713, HUS549713 o 549713")
    ap.add_argument("--excel", type=Path, help="consolidado: toma las filas con el GI en #N/D")
    ap.add_argument("--responsable", default="YESID")
    ap.add_argument("--raiz", type=Path, default=Path(RAIZ_DEFECTO))
    ap.add_argument("--buscar-tambien", type=Path, action="append", default=[])
    a = ap.parse_args(argv)

    pedidas: list[tuple[str, date | None]] = []
    if a.excel:
        if not a.excel.is_file():
            ap.error(f"no encontre el Excel: {a.excel}")
        pedidas += filas_con_gi_pendiente(a.excel, a.responsable)
    for f in a.facturas:
        pedidas.append((f, None))
    nums: dict[str, tuple[str, date | None]] = {}
    for fac, glosa in pedidas:
        n = numero(fac if str(fac).upper().startswith("HUS") else f"HUS{fac}")
        if n and n not in nums:
            nums[n] = (fac, glosa)
    if not nums:
        ap.error("no hay facturas que buscar: paselas o use --excel")
    print(f"Facturas a buscar: {len(nums)}")

    raices: list[Path] = []
    for p in [a.raiz, *a.buscar_tambien, *(e for e in EVIDENCIAS_ROBOT if e.is_dir())]:
        if p.resolve() not in {q.resolve() for q in raices}:
            raices.append(p)
    print("Buscando en:")
    for p in raices:
        print(f"  {p}")

    rastro = {n: Rastro() for n in nums}
    print("  1/2 pantallazos ...", flush=True)
    idx = indexar(raices)
    for n in nums:
        for plataforma in ("DISPENSARIO", "COOSALUD"):
            for ev in idx[plataforma].get(n, []):
                rastro[n].pantallazos.append((ev.fecha, ev.ruta))

    leer = archivos_a_leer(raices)
    print(f"  2/2 {len(leer)} reportes y archivos de carpetas GI ...", flush=True)
    for i, p in enumerate(leer, 1):
        if i % 50 == 0:
            print(f"      {i} de {len(leer)}", flush=True)
        cuantas: dict[str, int] = {}
        for fila in filas_de(p):
            for n in numeros_en(fila) & nums.keys():
                cuantas[n] = cuantas.get(n, 0) + 1
        if not cuantas:
            continue
        es_reporte = p.suffix.lower() == ".csv" and p.name.lower().startswith("reporte")
        estados = estados_del_reporte(p) if es_reporte else {}
        for n, k in cuantas.items():
            if es_reporte:
                for estado in estados.get(n) or [f"{k} renglones"]:
                    rastro[n].reportes.append((p, estado))
            else:
                rastro[n].archivos.append((p, f"{k} renglones"))

    print()
    resumen = []
    for n, (fac, glosa) in nums.items():
        r = rastro[n]
        print("=" * 78)
        print(f"HUS{int(n):010d}" + (f"   (glosa notificada el {glosa:%d/%m/%Y})" if glosa else ""))
        gis: set[str] = set()
        if not (r.pantallazos or r.reportes or r.archivos):
            print("  SIN RASTRO: ni pantallazo, ni reporte, ni archivo de una carpeta GI.")
        for f, p in sorted(r.pantallazos):
            g = gi_de(p)
            if g:
                gis.add(g)
            aviso = "  <- ANTES de la glosa" if glosa and f < glosa else ""
            print(f"  pantallazo  {f:%d/%m/%Y}  {g or '(fuera de carpeta GI)'}  {p}{aviso}")
        for p, estado in r.reportes:
            g = gi_de(p)
            if g:
                gis.add(g)
            print(f"  reporte     {g or '(fuera de carpeta GI)'}  {p.name}: {estado}")
        for p, detalle in r.archivos:
            g = gi_de(p)
            if g:
                gis.add(g)
            print(f"  archivo     {g}  {p.name}: {detalle}")
        if len(gis) == 1:
            lectura = f"aparece en {next(iter(gis))}"
        elif gis:
            lectura = "aparece en VARIOS: " + ", ".join(sorted(gis)) + " -> decide el auditor"
        else:
            lectura = "no aparece en ninguna carpeta GI"
        print(f"  => {lectura}")
        resumen.append((f"HUS{int(n):010d}", lectura))

    print("=" * 78)
    print("RESUMEN")
    for fac, lectura in resumen:
        print(f"  {fac}  {lectura}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
