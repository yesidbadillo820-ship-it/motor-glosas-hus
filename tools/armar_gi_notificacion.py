# -*- coding: utf-8 -*-
"""armar_gi_notificacion.py - Pone el GI a las glosas ya subidas y arma su paquete.

Sobre la hoja INICIAL del consolidado de glosas (por ejemplo 09_SEPTIEMBRE.xlsx):

  1. Toma SOLO las filas del RESPONSABLE pedido (por defecto YESID) que tienen
     el CONSECUTIVO GI VACIO. Las que ya tienen algo escrito en esa celda
     (un GI, o un #N/A) no se tocan.
  2. Les pone el GI que el auditor indica por entidad, tal cual:
       --gi-dispensario  -> filas del Dispensario (U220311)
       --gi-coosalud     -> filas de COOSALUD (C2400xx)
  3. Busca la evidencia de lo que ya se subio al portal:
       COOSALUD (VCO) ...... HUS<numero>_cierre.png      (fecha = la del archivo)
       Dispensario (SIMED) . HUS<numero>_<AAAAMMDD>_<HHMMSS>.png (fecha = la del nombre)
     en D:\\USUARIO CARTERA\\Documents y en las carpetas por defecto de los
     robots (evidencias_glosa y EVIDENCIA, en C:\\motor-glosas\\repo). Con
     ella llena FECHA NOTIFICACION ENTIDAD (el dia del pantallazo) y MEDIO DE
     NOTIFICACION = PLATAFORMA. Si una factura no tiene pantallazo, esas dos
     celdas quedan vacias y la factura sale en el control como SIN EVIDENCIA:
     no se inventa una fecha. Si la fecha o el medio ya estaban escritos, se
     dejan como estan.
  4. Arma el paquete de cada GI, como el GI-33-5487-2026:
       <raiz>\\<GI>\\SOPORTES\\   los pantallazos de esas facturas, con el
                                 nombre corto: HUS570247.png (P-242)
       <raiz>\\<GI>\\<GI>.pdf     la evidencia en un solo PDF
     Si esa carpeta ya es el paquete de otras facturas (de otra entidad, como
     el GI-33-5531-2026 del Dispensario el 07-10), no la toca: lo dice y no
     crea ni cambia nada (P-11).
  5. Guarda el Excel como <nombre>_GI.xlsx junto al original (el original no
     se toca) y, al lado, <nombre>_GI_CONTROL.xlsx: factura por factura, con y
     sin evidencia, una hoja por GI.

Una carpeta de la red (\\\\Prime\\...) se lee en su forma larga, \\\\?\\UNC\\...:
escrita corta, un pantallazo dentro de SOPORTES de un GI de octubre llega a 261
letras, Windows no pasa de 259 y el bot no lo ve (P-12). Con la letra Z: no hace
falta.

USO (PowerShell, sesion normal, sin administrador):
    cd C:\\motor-glosas\\repo
    py tools\\armar_gi_notificacion.py --excel "D:\\...\\09_SEPTIEMBRE.xlsx" `
        --gi-dispensario GI-33-5531-2026 --gi-coosalud GI-33-5532-2026

DESDE EL MOTOR (03-12-2026, CO-31 y CO-32): el paquete de COOSALUD de «Subir Excel» lo
pide con «Armar la carpeta del GI», y el agente del PC lo corre asi:

    py tools\\armar_gi_notificacion.py --proceso 123 --gi-coosalud GI-33-5701-2026

Con --proceso, el Excel de entrada (hoja INICIAL) lo arma el motor con las facturas del
paquete, como el de las 808 del 09-11, y el robot lo baja. Arma la carpeta del GI como
siempre, en Documentos, y le sube al motor el control: con y sin pantallazo. La direccion
y la llave del motor se las da el agente: desde la consola, sin ellas, no sirve.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import al_motor  # noqa: E402 — el que le habla al motor, junto a este robot

RAIZ_DEFECTO = r"D:\USUARIO CARTERA\Documents"
# Donde dejan sus pantallazos los robots cuando se corren desde el repo sin
# indicarles carpeta: evidencias_glosa (SIMED) y EVIDENCIA (COOSALUD).
EVIDENCIAS_ROBOT = [
    raiz / carpeta
    for raiz in (Path(__file__).resolve().parent.parent, Path(r"C:\motor-glosas\repo"))
    for carpeta in ("evidencias_glosa", "EVIDENCIA")
]
MEDIO = "PLATAFORMA"

# Carpetas que no tienen evidencia y solo hacen lento el recorrido.
SALTAR = {".git", "node_modules", "node", "__pycache__", "debug_screenshots", ".venv", "venv"}

RE_VCO = re.compile(r"^HUS0*(\d+)_cierre(?: \(\d+\))?\.png$", re.IGNORECASE)
RE_SIMED = re.compile(r"^HUS0*(\d+)_(\d{8})_\d{6}(?:_[^.]*)?\.png$", re.IGNORECASE)
IMAGENES = {".png", ".jpg", ".jpeg"}
RE_GI = re.compile(r"^G[IR]-\d+-\d+-\d{4}$", re.IGNORECASE)
# P-242 (Yesid, 23-11-2026, confirmado el 09-12 en G-73): en <GI>\SOPORTES el
# pantallazo lleva solo el prefijo y el número de la factura, «HUS570247.png», y no
# el nombre con que lo guarda el robot del SIMED (HUS570247_20261123_102904.png).
# Si una factura trae dos pantallazos distintos en el mismo GI, el segundo es
# «HUS570247 (2).png».
RE_SOPORTE_GI = re.compile(r"^HUS0*(\d+)(?: \(\d+\))?\.(?:png|jpe?g)$", re.IGNORECASE)


def forma_larga(ruta: Path | str, es_windows: bool | None = None) -> Path:
    """P-12 (G-73): una carpeta de la red se lee como «\\\\?\\UNC\\Prime\\...», que no
    tiene el tope de 259 letras de Windows. Lo demás (la Z:, Documentos) queda igual.

    Es la regla de `ruta_larga` del motor (app/services/respuestas_glosa_enviadas.py)
    para las rutas de red; una prueba cuida que digan lo mismo."""
    texto = str(ruta)
    if not (os.name == "nt" if es_windows is None else es_windows):
        return Path(texto)
    if texto.startswith("\\\\") and not texto.startswith("\\\\?\\"):
        return Path("\\\\?\\UNC\\" + texto[2:])
    return Path(texto)


def nombre_en_soportes(num: str, origen: Path, vez: int = 1) -> str:
    """El nombre del pantallazo dentro de <GI>\\SOPORTES (P-242): HUS570247.png."""
    otra = f" ({vez})" if vez > 1 else ""
    return f"HUS{num}{otra}{origen.suffix.lower()}"


def es_soportes_de_un_gi(carpeta: Path) -> bool:
    return carpeta.name.upper() == "SOPORTES" and bool(RE_GI.match(carpeta.parent.name))


@contextmanager
def numeros_exactos() -> Iterator[None]:
    """openpyxl guarda los decimales con 16 cifras y Excel los escribe con 17:
    al guardar de nuevo, un VALOR de 13166821.620000001 quedaria en
    13166821.62. En pantalla no se nota, pero en el consolidado no se cambia
    ni un digito de lo que ya estaba: mientras se guarda, los decimales se
    escriben completos."""
    try:
        from openpyxl.cell import _writer
    except ImportError:
        yield
        return
    original = _writer.safe_string

    def exacto(valor):
        if isinstance(valor, float) and valor == valor and abs(valor) != float("inf"):
            return repr(valor)
        return original(valor)

    _writer.safe_string = exacto
    try:
        yield
    finally:
        _writer.safe_string = original


@dataclass
class Evidencia:
    ruta: Path
    fecha: date


def normal(texto) -> str:
    """El encabezado en mayusculas, sin tildes y sin espacios de sobra."""
    t = unicodedata.normalize("NFKD", str(texto or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.upper().split())


def numero(factura) -> str | None:
    """HUS0000546717 -> '546717'."""
    m = re.search(r"HUS0*(\d+)", str(factura or ""), re.IGNORECASE)
    return m.group(1) if m else None


def entidad(empresa) -> str | None:
    e = str(empresa or "").upper()
    if e.startswith("U220311"):
        return "DISPENSARIO"
    if "COOSALUD" in e:
        return "COOSALUD"
    return None


def vacia(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def como_fecha(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def indexar(raices: list[Path]) -> dict[str, dict[str, list[Evidencia]]]:
    """Un solo recorrido: numero de factura -> pantallazos, por plataforma.

    Tambien entran las carpetas de los GI (incluso la que se esta armando):
    lo que el auditor haya puesto a mano en SOPORTES cuenta como evidencia, y
    las copias guardan la fecha del original, asi que no la cambian."""
    idx: dict[str, dict[str, list[Evidencia]]] = {"COOSALUD": {}, "DISPENSARIO": {}}
    vistos: set[Path] = set()
    pendientes = list(raices)
    while pendientes:
        carpeta = pendientes.pop()
        # Lo que no se deja abrir se dice (28-11-2026): antes la evidencia salía «no
        # encontrada» sin haber mirado todo.
        try:
            clave = carpeta.resolve()
        except OSError as err:
            print(f"    (no pude abrir {carpeta}: {err}; su evidencia no entra)")
            continue
        if clave in vistos:
            continue
        vistos.add(clave)
        try:
            with os.scandir(carpeta) as it:
                entradas = list(it)
        except OSError as err:
            print(f"    (no pude abrir {carpeta}: {err}; su evidencia no entra)")
            continue
        for e in entradas:
            try:
                if e.is_dir(follow_symlinks=False):
                    p = Path(e.path)
                    if e.name not in SALTAR:
                        pendientes.append(p)
                    continue
            except OSError:
                continue  # adorno: una entrada que no se deja mirar se salta
            m = RE_VCO.match(e.name)
            if m:
                try:
                    f = datetime.fromtimestamp(e.stat().st_mtime).date()
                except OSError:
                    continue  # adorno: un archivo que no se deja mirar no es evidencia
                idx["COOSALUD"].setdefault(m.group(1), []).append(Evidencia(Path(e.path), f))
                continue
            m = RE_SIMED.match(e.name)
            if m:
                try:
                    f = datetime.strptime(m.group(2), "%Y%m%d").date()
                except ValueError:
                    continue  # adorno: un nombre con una fecha que no existe no es evidencia
                idx["DISPENSARIO"].setdefault(m.group(1), []).append(Evidencia(Path(e.path), f))
                continue
            # La copia con el nombre corto (P-242) solo cuenta dentro del SOPORTES de un
            # GI: así, correr el bot otra vez no pierde el pantallazo. Su fecha es la del
            # archivo, que la copia trae del original. El nombre no dice la entidad,
            # pero la factura sí: entra en las dos y la busca solo su fila.
            m = RE_SOPORTE_GI.match(e.name)
            if m and es_soportes_de_un_gi(carpeta):
                try:
                    f = datetime.fromtimestamp(e.stat().st_mtime).date()
                except OSError:
                    continue  # adorno: un archivo que no se deja mirar no es evidencia
                for ent in idx:
                    idx[ent].setdefault(m.group(1), []).append(Evidencia(Path(e.path), f))
    return idx


def _de_quien(nombres: list[str]) -> str:
    """Por el nombre que les pone cada robot, de qué entidad son unos pantallazos."""
    if any(RE_SIMED.match(n) for n in nombres):
        return " (por el nombre, del Dispensario)"
    if any(RE_VCO.match(n) for n in nombres):
        return " (por el nombre, de COOSALUD)"
    return ""


def paquete_ajeno(carpeta_gi: Path, gi: str, propias: set[str]) -> str | None:
    """P-11 (G-73): ¿armar aquí el paquete reemplazaría o revolvería el de otras facturas?

    El 07-10 casi se pisa el GI-33-5531-2026.pdf del Dispensario al armar con ese
    mismo número las de COOSALUD. Una carpeta es de otro paquete si su SOPORTES trae
    pantallazos de facturas que no son de estas filas, o si ya tiene el <GI>.pdf y
    SOPORTES no tiene pantallazos (no se sabe de qué facturas es ese PDF).
    Devuelve el motivo, o None si se puede armar."""
    soportes = carpeta_gi / "SOPORTES"
    try:
        imagenes = (
            [p.name for p in soportes.iterdir() if p.suffix.lower() in IMAGENES]
            if soportes.is_dir()
            else []
        )
    except OSError as err:
        return f"no se deja mirar ({err})"
    ajenas = sorted({n for nombre in imagenes if (n := numero(nombre)) and n not in propias})
    if ajenas:
        de_ellas = [nombre for nombre in imagenes if numero(nombre) in ajenas]
        lista = ", ".join(f"HUS{n}" for n in ajenas[:5]) + (" ..." if len(ajenas) > 5 else "")
        return (
            f"ya es el paquete de otras facturas{_de_quien(de_ellas)}: su SOPORTES trae "
            f"pantallazos de {len(ajenas)} que no son de estas filas ({lista})"
        )
    pdf = carpeta_gi / f"{gi}.pdf"
    if pdf.is_file() and not imagenes:
        return f"ya tiene {pdf.name} y su SOPORTES no tiene pantallazos: no se sabe de quién es"
    return None


def elegir(
    cands: list[Evidencia], glosa: date | None, radicacion: date | None
) -> tuple[Evidencia | None, str]:
    """El primer pantallazo desde la fecha de la glosa: es el de la respuesta a
    esa glosa (uno anterior seria de otra ronda; uno posterior, de una
    ratificacion). Si solo hay pantallazos de antes de la fecha de la glosa
    pero despues de la radicacion, se toma el primero y se deja la alerta."""
    orden = sorted(cands, key=lambda c: (c.fecha, c.ruta.name))
    for c in orden:
        if glosa is None or c.fecha >= glosa:
            return c, ""
    for c in orden:
        if radicacion is None or c.fecha >= radicacion:
            return c, "REVISAR: el pantallazo es de antes de la fecha de la glosa"
    return None, ""


def sitios_excel() -> list[Path]:
    return [
        Path(r"D:\USUARIO CARTERA\Downloads"),
        Path(r"D:\USUARIO CARTERA\Desktop"),
        Path.home() / "Downloads",
        Path.home() / "Desktop",
    ]


def buscar_excel() -> list[Path]:
    """Si no se pasa --excel: los 09_SEPTIEMBRE*.xlsx de Descargas y Escritorio,
    sin las salidas de este bot. Si hay mas de uno, el bot NO escoge: el
    28-09 tomo solo el mas reciente, que era otro archivo."""
    hallados: dict[Path, Path] = {}
    for s in sitios_excel():
        if s.is_dir():
            # Con espacio o con guion bajo: el del 28-09 era «09 SEPTIEMBRE.xlsx».
            for p in s.glob("09*SEPTIEMBRE*.xlsx"):
                if not p.stem.upper().endswith(("_GI", "_CONTROL")):
                    hallados.setdefault(p.resolve(), p)
    return sorted(hallados.values(), key=lambda p: p.stat().st_mtime, reverse=True)


def _en(ruta: Path, carpeta: Path) -> bool:
    """¿El archivo esta directamente en esa carpeta?"""
    try:
        return ruta.parent.resolve() == carpeta.resolve()
    except OSError:
        return False


def copiar(origen: Path, destino: Path) -> None:
    """Copia conservando la fecha; si ya esta igual, no la toca."""
    if destino.exists() and destino.stat().st_size == origen.stat().st_size:
        return
    shutil.copy2(origen, destino)


def armar_pdf(gi: str, carpeta_gi: Path, paginas: list[Path]) -> str:
    """Usa la herramienta de siempre (tools/evidencias_a_pdf.py), con la lista
    exacta de pantallazos de este GI: si en SOPORTES hay algo mas, no entra."""
    candidatos = [
        Path(__file__).resolve().parent / "evidencias_a_pdf.py",
        Path(r"C:\motor-glosas\repo\tools\evidencias_a_pdf.py"),
    ]
    tool = next((c for c in candidatos if c.is_file()), None)
    if tool is None:
        return "NO SE HALLO evidencias_a_pdf.py: arme el PDF a mano desde SOPORTES"
    pdf = carpeta_gi / f"{gi}.pdf"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as lista:
        lista.write("\n".join(str(p) for p in paginas))
    try:
        r = subprocess.run(
            [
                sys.executable,
                str(tool),
                "--lista",
                lista.name,
                "--salida",
                str(pdf),
                "--gi",
                gi,
            ],
            capture_output=True,
            text=True,
            # Sin decir que es UTF-8, Windows lee la salida con la codificación
            # de la consola (cp1252 en el PC de cartera): revienta con tildes y
            # el bot muere con un error que no dice la causa (04-11-2026).
            encoding="utf-8",
            errors="replace",
        )
    finally:
        os.unlink(lista.name)
    salida = ((r.stdout or "") + (r.stderr or "")).strip()
    if r.returncode != 0:
        return f"ERROR al armar el PDF: {salida or r.returncode}"
    return salida.splitlines()[0] if salida else str(pdf)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--excel", type=Path, help="consolidado de glosas (hoja INICIAL)")
    ap.add_argument("--responsable", default="YESID")
    ap.add_argument("--gi-dispensario", help="GI para las vacias del Dispensario")
    ap.add_argument("--gi-coosalud", help="GI para las vacias de COOSALUD")
    ap.add_argument(
        "--raiz",
        type=Path,
        default=Path(RAIZ_DEFECTO),
        help="donde se busca la evidencia y se crean las carpetas de los GI",
    )
    ap.add_argument(
        "--buscar-tambien",
        type=Path,
        action="append",
        default=[],
        help="otra carpeta donde buscar pantallazos (se puede repetir)",
    )
    ap.add_argument(
        "--proceso",
        type=int,
        default=None,
        help="el paquete de COOSALUD en «Subir Excel»: el Excel de entrada sale del motor y el "
        "control vuelve al motor (va con --gi-coosalud; lo pone la pagina del paquete)",
    )
    a = ap.parse_args(argv)
    a.raiz = forma_larga(a.raiz)
    a.buscar_tambien = [forma_larga(p) for p in a.buscar_tambien]

    if a.proceso is not None:
        if not a.gi_coosalud or a.excel or a.gi_dispensario:
            ap.error("--proceso va con --gi-coosalud, sin --excel ni --gi-dispensario")
        return main_proceso(a)

    gis = {"DISPENSARIO": a.gi_dispensario, "COOSALUD": a.gi_coosalud}
    if not any(gis.values()):
        ap.error("falta --gi-dispensario y/o --gi-coosalud")
    if (
        a.gi_dispensario
        and a.gi_coosalud
        and a.gi_dispensario.strip().upper() == a.gi_coosalud.strip().upper()
    ):
        ap.error(
            f"el mismo GI ({a.gi_coosalud}) no puede ser del Dispensario y de COOSALUD: "
            "las dos irian a la misma carpeta y un paquete pisaria al otro (P-11)"
        )
    if a.excel:
        excel = a.excel
    else:
        hallados = buscar_excel()
        if len(hallados) > 1:
            print('Hay varios archivos 09_SEPTIEMBRE. Diga cual con --excel "ruta":')
            for p in hallados:
                print(f"  {p}   ({datetime.fromtimestamp(p.stat().st_mtime):%d/%m/%Y %H:%M})")
            print("No se creo ni se cambio nada.")
            return 2
        excel = hallados[0] if hallados else None
    if excel is None or not excel.is_file():
        ap.error("no encontre el Excel: paselo con --excel")
    print(f"Excel : {excel}")

    wb = openpyxl.load_workbook(excel)
    if "INICIAL" not in wb.sheetnames:
        ap.error("el Excel no tiene hoja INICIAL")
    ws = wb["INICIAL"]
    col = {normal(c.value): c.column for c in ws[1] if c.value is not None}
    faltan = [
        n
        for n in (
            "RESPONSABLE",
            "EMPRESA",
            "NUMERO DE FACTURA",
            "FECHA DE RADICACION",
            "CONSECUTIVO DGH",
            "VALOR",
            "CONSECUTIVO GI",
            "FECHA NOTIFICACION ENTIDAD",
            "MEDIO DE NOTIFICACION",
        )
        if n not in col
    ]
    if faltan:
        ap.error("a la hoja INICIAL le faltan las columnas: " + ", ".join(faltan))
    c_resp = col["RESPONSABLE"]
    c_emp = col["EMPRESA"]
    c_fac = col["NUMERO DE FACTURA"]
    c_rad = col["FECHA DE RADICACION"]
    c_glo = col.get("FECHA NOTIFICACION OBJECION")
    c_dgh = col["CONSECUTIVO DGH"]
    c_val = col["VALOR"]
    c_gi = col["CONSECUTIVO GI"]
    c_fno = col["FECHA NOTIFICACION ENTIDAD"]
    c_med = col["MEDIO DE NOTIFICACION"]

    # Formato de fecha que ya usa la columna, para que quede igual a las demas.
    fmt_fecha = "dd/mm/yyyy"
    for r in range(2, ws.max_row + 1):
        if isinstance(ws.cell(r, c_fno).value, (datetime, date)):
            fmt_fecha = ws.cell(r, c_fno).number_format
            break

    # Filas a trabajar: las del responsable con el GI vacio.
    filas: dict[str, list[int]] = {"DISPENSARIO": [], "COOSALUD": []}
    con_algo = otras = 0
    for r in range(2, ws.max_row + 1):
        if a.responsable.upper() not in str(ws.cell(r, c_resp).value or "").upper():
            continue
        if not vacia(ws.cell(r, c_gi).value):
            con_algo += 1
            continue
        ent = entidad(ws.cell(r, c_emp).value)
        if ent and gis[ent]:
            filas[ent].append(r)
        else:
            otras += 1
    print(
        f"Filas de {a.responsable} con el GI vacio: "
        + ", ".join(f"{k} {len(v)}" for k, v in filas.items())
    )
    print(f"  no se tocan: {con_algo} que ya tienen algo en el GI, {otras} de otras entidades")
    if not any(filas.values()):
        print("\nNo hay filas vacias que llenar: no se creo ni se cambio nada.")
        return 0

    # P-11 (G-73): antes de escribir nada, que ninguna carpeta de GI sea el paquete de
    # otras facturas. El bot no reemplaza ni revuelve el paquete de otra entidad.
    choques = []
    for ent, gi in gis.items():
        if gi and filas[ent]:
            propias = {n for r in filas[ent] if (n := numero(ws.cell(r, c_fac).value))}
            motivo = paquete_ajeno(a.raiz / gi, gi, propias)
            if motivo:
                choques.append((gi, ent, motivo))
    if choques:
        print()
        for gi, ent, motivo in choques:
            print(f"NO SE ARMA {gi} ({ent}): la carpeta {a.raiz / gi} {motivo}.")
        print("Este bot no reemplaza ni revuelve el paquete de otra entidad (P-11).")
        print("Para armar el GI aparte, en otra carpeta, sin dejar de buscar los pantallazos:")
        for gi, ent, _ in choques:
            otra = a.raiz / f"GI {ent} {date.today():%d-%m-%Y}"
            print(f'  --raiz "{otra}" --buscar-tambien "{a.raiz}"')
        print("No se creo ni se cambio nada.")
        return 2

    raices: list[Path] = []
    for p in [a.raiz, *a.buscar_tambien, *(e for e in EVIDENCIAS_ROBOT if e.is_dir())]:
        if p.resolve() not in {q.resolve() for q in raices}:
            raices.append(p)
    print("Buscando pantallazos en:")
    for p in raices:
        print(f"  {p}")
    idx = indexar(raices)
    print(f"  COOSALUD   : {len(idx['COOSALUD'])} facturas con pantallazo")
    print(f"  DISPENSARIO: {len(idx['DISPENSARIO'])} facturas con pantallazo")

    wc = openpyxl.Workbook()
    wc.remove(wc.active)
    for ent, gi in gis.items():
        if not gi:
            continue
        carpeta_gi = a.raiz / gi
        soportes = carpeta_gi / "SOPORTES"
        soportes.mkdir(parents=True, exist_ok=True)
        control = []
        paginas: dict[str, Path] = {}
        hecho: dict[Path, Path] = {}  # el pantallazo -> su copia con el nombre corto
        usados: set[str] = set()
        renombrados: set[Path] = set()
        con = sin = alertas = 0
        for r in filas[ent]:
            fac = ws.cell(r, c_fac).value
            num = numero(fac)
            glosa = como_fecha(ws.cell(r, c_glo).value) if c_glo else None
            cands = idx[ent].get(num, []) if num else []
            ev, nota = elegir(cands, glosa, como_fecha(ws.cell(r, c_rad).value))
            ws.cell(r, c_gi).value = gi
            fuente = ev.ruta if ev else None
            if ev:
                if vacia(ws.cell(r, c_fno).value) and vacia(ws.cell(r, c_med).value):
                    ws.cell(r, c_fno).value = datetime(ev.fecha.year, ev.fecha.month, ev.fecha.day)
                    ws.cell(r, c_fno).number_format = fmt_fecha
                    ws.cell(r, c_med).value = MEDIO
                else:
                    # Lo que el auditor ya escribio no se toca.
                    nota = ("YA TENIA FECHA O MEDIO: se dejo lo que habia. " + nota).strip()
                if ev.ruta in hecho:
                    destino = hecho[ev.ruta]  # la misma factura en otra fila: ya esta
                else:
                    vez = 1
                    nombre = nombre_en_soportes(num, ev.ruta)
                    while nombre in usados:
                        vez += 1
                        nombre = nombre_en_soportes(num, ev.ruta, vez)
                    usados.add(nombre)
                    destino = soportes / nombre
                    if _en(ev.ruta, soportes) and ev.ruta != destino and not destino.exists():
                        # El que el auditor puso a mano en SOPORTES toma el nombre corto:
                        # es el mismo pantallazo, con el nombre que pidio (P-242).
                        ev.ruta.rename(destino)
                        renombrados.add(ev.ruta)
                    else:
                        copiar(ev.ruta, destino)
                    hecho[ev.ruta] = destino
                if ev.ruta in renombrados:
                    fuente = destino
                paginas[destino.name] = destino
                con += 1
                alertas += bool(nota)
            else:
                sin += 1
            otras_fechas = sorted({c.fecha for c in cands} - ({ev.fecha} if ev else set()))
            control.append(
                [
                    r,
                    fac,
                    ws.cell(r, c_dgh).value,
                    ws.cell(r, c_val).value,
                    glosa,
                    "CON EVIDENCIA" if ev else "SIN EVIDENCIA",
                    ev.fecha if ev else None,
                    ", ".join(f.strftime("%d/%m/%Y") for f in otras_fechas) or None,
                    nota or None,
                    str(fuente) if fuente else None,
                ]
            )

        hc = wc.create_sheet(gi[:31])
        hc.append(
            [
                "FILA INICIAL",
                "FACTURA",
                "CONSECUTIVO DGH",
                "VALOR",
                "FECHA GLOSA",
                "ESTADO",
                "FECHA PANTALLAZO",
                "OTRAS FECHAS",
                "OBSERVACION",
                "PANTALLAZO",
            ]
        )
        for fila in sorted(control, key=lambda x: (x[5] != "SIN EVIDENCIA", not x[8], x[0])):
            hc.append(fila)
        for letra, ancho in zip("ABCDEFGHIJ", (12, 16, 16, 14, 13, 16, 13, 22, 48, 90)):
            hc.column_dimensions[letra].width = ancho
        for fila in hc.iter_rows(min_row=2):
            for celda in (fila[4], fila[6]):
                celda.number_format = "dd/mm/yyyy"
        hc.freeze_panes = "A2"

        sobran = [
            p.name
            for p in soportes.iterdir()
            if p.suffix.lower() in IMAGENES and p.name not in paginas
        ]
        orden = [paginas[n] for n in sorted(paginas)]
        pdf = armar_pdf(gi, carpeta_gi, orden) if orden else "sin pantallazos: no hay PDF"
        print()
        print(f"{gi} ({ent})")
        print(f"  filas con GI puesto : {len(filas[ent])}")
        print(f"  con evidencia       : {con}  (fecha y PLATAFORMA puestas)")
        if alertas:
            print(f"    de esas, a revisar: {alertas}  (ver OBSERVACION en el control)")
        print(f"  SIN evidencia       : {sin}  (fecha y medio vacios, ver CONTROL)")
        print(f"  SOPORTES            : {soportes}  ({len(paginas)} pantallazos)")
        if sobran:
            print(f"    OJO: {len(sobran)} imagenes de SOPORTES no son la evidencia de estas filas")
            print("         y no entraron al PDF: " + ", ".join(sobran[:5]))
        print(f"  PDF                 : {pdf}")

    salida = excel.with_name(f"{excel.stem}_GI.xlsx")
    salida_control = excel.with_name(f"{excel.stem}_GI_CONTROL.xlsx")
    for libro, ruta in ((wb, salida), (wc, salida_control)):
        try:
            with numeros_exactos():
                libro.save(ruta)
        except PermissionError:
            print(f"\nNO SE PUDO GUARDAR {ruta}: esta abierto en Excel. Cierrelo y corra de nuevo.")
            return 1
    print()
    print(f"Excel listo : {salida}")
    print(f"Control     : {salida_control}")
    return 0


# El RESPONSABLE que pone el motor en el Excel de un paquete (paquete_coosalud.RESPONSABLE_GI).
RESPONSABLE_DEL_MOTOR = "PAQUETE COOSALUD"


def carpeta_del_paquete(proceso: int) -> Path:
    """Donde deja el robot, en el PC, el Excel del paquete y lo que sale de el."""
    base = os.environ.get("LOCALAPPDATA")
    raiz = Path(base) / "MotorGlosas" if base else Path.home() / ".motor_glosas"
    return raiz / "paquetes" / f"proceso {int(proceso)}"


def main_proceso(a: argparse.Namespace) -> int:
    """--proceso N: el Excel sale del motor; la carpeta del GI queda en el PC, como
    siempre, y el control vuelve al motor."""
    import urllib.error

    n = int(a.proceso)
    try:
        datos = al_motor.pedir(f"/entrada-unica/agente/procesos/{n}/excel-gi")
    except al_motor.SinMotor as e:
        print(f"{e}. Desde la consola, use --excel.")
        return 2
    except (urllib.error.URLError, OSError) as e:
        print(f"No pude bajar del motor el Excel del GI del proceso {n}: {e}")
        return 2
    carpeta = carpeta_del_paquete(n)
    carpeta.mkdir(parents=True, exist_ok=True)
    excel = carpeta / f"FACTURAS DEL PROCESO {n}.xlsx"
    excel.write_bytes(datos)
    con_gi = excel.with_name(f"{excel.stem}_GI.xlsx")
    control = excel.with_name(f"{excel.stem}_GI_CONTROL.xlsx")
    for viejo in (con_gi, control):
        viejo.unlink(missing_ok=True)  # que no se suba lo de una corrida anterior
    otros = [x for b in a.buscar_tambien for x in ("--buscar-tambien", str(b))]
    codigo = main(
        [
            "--excel",
            str(excel),
            "--gi-coosalud",
            a.gi_coosalud,
            "--responsable",
            RESPONSABLE_DEL_MOTOR,
            "--raiz",
            str(a.raiz),
            *otros,
        ]
    )
    if codigo != 0:
        return codigo
    if not control.is_file():
        print("No quedo el control del GI: el Excel del motor no traia facturas sin GI.")
        return 1
    carpeta_gi = a.raiz / a.gi_coosalud
    pdf = carpeta_gi / f"{a.gi_coosalud}.pdf"
    try:
        al_motor.subir(
            f"/entrada-unica/agente/procesos/{n}/gi",
            {"control": control, "excel": con_gi},
            {
                "gi": a.gi_coosalud,
                "carpeta": str(carpeta_gi),
                "pdf": pdf.name if pdf.is_file() else "",
            },
        )
    except (al_motor.SinMotor, urllib.error.URLError, OSError) as e:
        print(f"La carpeta del GI quedo en {carpeta_gi}, pero no pude avisarle al motor ({e}).")
        return 3
    print("\nEl motor ya sabe como quedo el GI: con y sin pantallazo, factura por factura.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
