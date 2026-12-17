#!/usr/bin/env python3
r"""revision_previa_nueva_eps.py — Revisa cada envío de NUEVA EPS antes de radicarlo en
FACTRAMED, y dice qué facturas están listas y cuáles se retienen.

Lo pidió Yesid el 16-12-2026 (sección 5.20 de docs/DECISIONES_DEL_AUDITOR.md):
- NE-12: «cargue por envio, que se identifique el contenido del envio la cantidad de
  facturas»;
- NE-13: «que el robot revise la informacion contenida en sus pdf tener en cuenta que
  pueden venir en OCR y los rips y json»;
- NE-14: que cada servicio del RIPS vaya «con su respectiva autorizacion que concuerde
  con el servicio»;
- NE-15: «analizar todo bien antes de radicar sacar el informe de los errores o de lo
  que se envia y enviar a radicar»;
- NE-16 a NE-18: lo que aprobó el mismo día («de acuerdo con sus propuestas»): se suben
  solo las facturas listas; la estancia sin autorización va en rojo y se retiene; el
  RIPS en .txt se sube como una copia .json.

Qué revisa, por cada carpeta ENV-… (la de Z:, con RIPS\ y SOPORTES\):
1. El inventario: qué facturas trae y qué archivos tiene cada una.
2. El RIPS: que se lea, que sea de esa factura y del NIT del hospital, y desde qué
   fecha es la atención (FACTRAMED solo recibe desde el 01-09-2025).
3. El CUV del Ministerio (ResultadosDoker_…): que diga ResultState verdadero, sin
   rechazos, y de esa factura. Las notificaciones van en su hoja.
4. Los PDF: que abran, que su nombre sea <TIPO>_900006037_<factura>.pdf, que esté la
   FEV con el número de la factura, que el total de la FEV cuadre con el RIPS y que el
   documento del paciente aparezca en cada soporte, con el mismo tipo (CC, TI, RC…) que
   en el RIPS. Yesid, 16-12-2026: «QUE EL TIPO DE DOCUMENTO Y EL DOCUMENTO SEA EL MISMO
   EN TODOS LOS SOPORTES EN SUS PDF Y EN LOS JSON». Las hojas escaneadas se leen con
   OCR, y la hoja donde no aparece el documento se vuelve a mirar con OCR.
5. Las autorizaciones: el cruce de la sección 5.15 (cruzar_autorizaciones_eps.py), y
   además la estancia sin autorización en rojo siempre, con los días contados, y las
   solicitudes del Anexo 3 leídas aparte, como prueba de que se pidió (NE-17).

Cada factura queda LISTA (sin rojos) o RETENIDA (con al menos un rojo). El amarillo no
retiene: es para mirar. Sale un Excel por envío (CO-40):
    REVISION_PREVIA_NUEVA_EPS_<ENV>_<DDMMAAAA>.xlsx
No toca el portal ni cambia nada en Z: (solo lee). Lo leído con OCR queda guardado al
lado del Excel: si se corta o se vuelve a correr, no se repite.

USO (PC de NUEVA EPS, PowerShell normal, sin administrador):
    cd C:\motor-glosas\repo
    py tools\revision_previa_nueva_eps.py --carpeta "Z:\12. DICIEMBRE  2026 - SOPORTES RADICACION\<carpeta>"
El robot que radica (radicar_nueva_eps.py) corre esta misma revisión antes de subir.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditar_devoluciones_eps as ade  # noqa: E402
import cruzar_autorizaciones_eps as cae  # noqa: E402
from _dinero import a_numero  # noqa: E402

VERSION = "17-12-2026 (9)"  # la misma del robot que radica (radicar_nueva_eps.py)
NIT_HUS = "900006037"
# Pantallazo 3 de la guía del portal (16-12-2026): «FACTRAMED solo recibirá facturas con
# fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025».
FECHA_DESDE = date(2025, 9, 1)
HOJAS_PACIENTE = 3  # hojas del comienzo de cada PDF donde se busca el documento del paciente
NOMBRE_CACHE = "cache_lectura_nueva_eps.json"
RAIZ_CARTERA = Path(r"D:\USUARIO CARTERA\Documents")

ROJO, AMARILLO, INFO = "ROJO", "AMARILLO", "INFO"
LISTA, RETENIDA = "LISTA", "RETENIDA"

# Los 17 tipos de soporte del Anexo Técnico 2 (Res. 2284 de 2023), los mismos del robot de
# COOSALUD (tools/radicar_coosalud_portal.py).
PREFIJOS = (
    "HEV", "EPI", "PDX", "DQX", "RAN", "CRC", "TAP", "TNA", "FAT",
    "FMO", "OPF", "LDP", "HAU", "HAO", "HAM", "PDE", "FEV",
)  # fmt: skip
RE_SOPORTE = re.compile(
    r"^(?P<pre>[A-Za-z]{3})_(?P<nit>\d+)_(?P<fac>[A-Za-z]+\d+)"
    r"(?P<multi>_[A-Za-z]{1,3}_[0-9A-Za-z]+)?\.pdf$",
    re.I,
)
RE_ENV = re.compile(r"^ENV[-_ ]?\d+", re.I)
RE_FACTURA = re.compile(r"\b([A-Za-z]{2,5}\d{4,12})\b")

# Tipos de hallazgo propios de este robot (los del cruce de autorizaciones vienen de cae).
SIN_RIPS = "FALTA EL RIPS"
RIPS_ILEGIBLE = "RIPS ILEGIBLE"
RIPS_DE_OTRA = "EL RIPS ES DE OTRA FACTURA"
RIPS_OTRO_NIT = "EL RIPS ES DE OTRO PRESTADOR"
RIPS_REPETIDO = "MÁS DE UN RIPS DE LA FACTURA"
RIPS_TXT = "RIPS EN .TXT"
SIN_CUV = "FALTA EL CUV"
CUV_ILEGIBLE = "CUV ILEGIBLE"
CUV_RECHAZADO = "CUV RECHAZADO"
CUV_DE_OTRA = "EL CUV ES DE OTRA FACTURA"
CUV_REPETIDO = "MÁS DE UN CUV DE LA FACTURA"
CUV_AVISO_CONTRATO = "EL CUV AVISA DEL CONTRATO"
CUV_NOTIFICACIONES = "NOTIFICACIONES DEL CUV"
FECHA_VIEJA = "ATENCIÓN ANTERIOR AL 01-09-2025"
SIN_FEV = "FALTA LA FEV"
FEV_DE_OTRA = "LA FEV NO TRAE EL NÚMERO DE LA FACTURA"
FEV_SIN_LEER = "NO SE LEYÓ LA FEV"
TOTAL_DISTINTO = "EL TOTAL DE LA FEV NO CUADRA CON EL RIPS"
TOTAL_SIN_LEER = "NO SE LEYÓ EL TOTAL DE LA FEV"
PDF_DANADO = "PDF QUE NO ABRE"
PDF_VACIO = "PDF SIN HOJAS"
NOMBRE_MALO = "NOMBRE DEL PDF FUERA DEL FORMATO"
NIT_MALO = "NIT EQUIVOCADO EN EL NOMBRE DEL PDF"
TIPO_DESCONOCIDO = "TIPO DE SOPORTE QUE NO ESTÁ EN EL ANEXO TÉCNICO 2"
PACIENTE_NO_HALLADO = "NO SE HALLÓ EL DOCUMENTO DEL PACIENTE"
PACIENTE_A_OJO = "HOJA ESCANEADA: EL DOCUMENTO SE MIRA A OJO"
OTRO_PACIENTE_PDF = "EL PDF PARECE DE OTRO PACIENTE"
TIPO_DOC_DISTINTO = "EL TIPO DE DOCUMENTO NO ES EL DEL RIPS"
NACIMIENTO_DISTINTO = "LA FECHA DE NACIMIENTO NO ES LA DEL RIPS"
# Versión (9), con lo que salió de la corrida de las 205 de NUEVA EPS GLOSAS (17-12-2026):
TIPO_DOC_LISTA_CHEQUEO = "LA LISTA DE CHEQUEO DEL HUS TRAE OTRO TIPO DE DOCUMENTO"
DOC_PARECIDO = "EL DOCUMENTO DEL PDF SE PARECE AL DEL RIPS"
RIPS_DOS_TIPOS = "EL RIPS TRAE DOS TIPOS DE DOCUMENTO PARA EL MISMO NÚMERO"
RIPS_VARIOS_PACIENTES = "EL RIPS TRAE MÁS DE UN PACIENTE"
SIN_PDE = "HAY AUTORIZACIONES EN EL RIPS Y NO HAY PDE"
ESTANCIA_SIN_AUT = "ESTANCIA SIN AUTORIZACIÓN"
SIN_SOPORTES = "SIN SOPORTES"

# Del cruce de autorizaciones (cae) a semáforo. Lo que el cruce llama «grave» va en rojo,
# salvo la autorización del PDE que el RIPS no usa: Yesid aprobó dejarla en amarillo, para
# decidir (16-12-2026: servicios autorizados que no se cobran no son motivo de glosa).
NIVEL_DEL_CRUCE = {cae.PDE_SIN_USAR: AMARILLO}

QUE_HACER = {
    SIN_RIPS: "Poner el RIPS de la factura en la carpeta RIPS del envío.",
    RIPS_ILEGIBLE: "Volver a generar el RIPS: el archivo no se pudo leer.",
    RIPS_DE_OTRA: "Revisar el RIPS: el número de factura de adentro no es el del nombre.",
    RIPS_OTRO_NIT: "Revisar el RIPS: el NIT del obligado no es el del hospital.",
    RIPS_REPETIDO: "Dejar un solo RIPS de la factura en la carpeta.",
    SIN_CUV: "Validar el RIPS en el Ministerio y poner el ResultadosDoker en la carpeta RIPS.",
    CUV_ILEGIBLE: "Volver a bajar el resultado del Ministerio (ResultadosDoker).",
    CUV_RECHAZADO: "Corregir lo que rechazó el Ministerio y volver a validar.",
    CUV_DE_OTRA: "Revisar el ResultadosDoker: es de otra factura.",
    FECHA_VIEJA: "Radicar por el aplicativo anterior de NUEVA EPS (apprips y solucionjb).",
    SIN_FEV: "Poner la factura en PDF (FEV_900006037_<factura>.pdf) en SOPORTES.",
    FEV_DE_OTRA: "Revisar la FEV: puede ser de otra factura.",
    PDF_DANADO: "Volver a generar o escanear el PDF.",
    PDF_VACIO: "Volver a generar o escanear el PDF.",
    NOMBRE_MALO: "Renombrar el PDF como <TIPO>_900006037_<factura>.pdf.",
    NIT_MALO: "Renombrar el PDF con el NIT 900006037.",
    OTRO_PACIENTE_PDF: "Revisar el PDF: parece de otro paciente.",
    PACIENTE_A_OJO: "Mirar la imagen en la hoja MIRAR A OJO: si el número escrito es el del RIPS, "
    "no hay que hacer nada; si es otro, corregir el soporte.",
    TIPO_DOC_DISTINTO: "Revisar el tipo de documento del paciente y dejar el mismo en el RIPS "
    "y en los soportes.",
    NACIMIENTO_DISTINTO: "Revisar la fecha de nacimiento del paciente y dejar la misma en el RIPS "
    "y en los soportes.",
    TIPO_DOC_LISTA_CHEQUEO: "Corregir la lista de chequeo del HUS (GFI-FAC-FO-04): es interna y "
    "no frena la radicación (NE-20).",
    DOC_PARECIDO: "Mirar el número en el PDF: si es el del RIPS mal leído, no hay que hacer "
    "nada; si es otro, corregir el soporte.",
    RIPS_DOS_TIPOS: "Revisar el RIPS: el mismo número va con dos tipos de documento.",
    RIPS_VARIOS_PACIENTES: "Revisar el RIPS: trae el documento de más de un paciente.",
    ESTANCIA_SIN_AUT: "Pedir a Autorizaciones el número de la EPS para esos días, o ajustar el RIPS.",
    SIN_SOPORTES: "Poner los soportes de la factura en SOPORTES.",
}


# ─── Los datos ───────────────────────────────────────────────────────────────


@dataclass
class Hallazgo:
    factura: str
    nivel: str
    tipo: str
    detalle: str
    archivo: str = ""
    pagina: str = ""
    que_hacer: str = ""


@dataclass
class Soporte:
    ruta: Path
    tipo: str = ""
    paginas: int = 0
    hojas_ocr: int = 0
    paciente: str = ""  # «sí», «sí, con OCR», «no» o «no se leyó»
    tipo_doc: str = ""  # el tipo (CC, TI…) que el PDF escribe junto al número del paciente
    nacimiento: str = ""  # la fecha de nacimiento que escribe el PDF, o «no la escribe»
    error: str = ""
    mirar: int = 0  # la hoja escaneada que va a MIRAR A OJO (0: ninguna)


@dataclass
class Factura:
    numero: str
    rips: list[Path] = field(default_factory=list)
    cuv: list[Path] = field(default_factory=list)
    soportes: list[Soporte] = field(default_factory=list)
    hallazgos: list[Hallazgo] = field(default_factory=list)
    servicios: list[dict] = field(default_factory=list)
    registros: list[dict] = field(default_factory=list)
    solicitudes: list[dict] = field(default_factory=list)
    estancia: list[dict] = field(default_factory=list)
    avisos_cuv: list[dict] = field(default_factory=list)
    datos: dict = field(default_factory=dict)

    @property
    def rojos(self) -> int:
        return sum(h.nivel == ROJO for h in self.hallazgos)

    @property
    def amarillos(self) -> int:
        return sum(h.nivel == AMARILLO for h in self.hallazgos)

    @property
    def veredicto(self) -> str:
        return RETENIDA if self.rojos else LISTA

    @property
    def rips_elegido(self) -> Path | None:
        return self.rips[0] if len(self.rips) == 1 else None

    @property
    def cuv_elegido(self) -> Path | None:
        return self.datos.get("cuv_elegido")

    def anotar(self, nivel: str, tipo: str, detalle: str, archivo: str = "", pagina="") -> None:
        self.hallazgos.append(
            Hallazgo(self.numero, nivel, tipo, detalle, archivo, str(pagina or ""),
                     QUE_HACER.get(tipo, ""))
        )  # fmt: skip


@dataclass
class Envio:
    nombre: str
    carpeta: Path
    facturas: dict[str, Factura] = field(default_factory=dict)
    sueltos: list[tuple[Path, str]] = field(default_factory=list)  # (archivo, por qué no va)

    @property
    def listas(self) -> list[Factura]:
        return [f for f in self.facturas.values() if f.veredicto == LISTA]

    @property
    def retenidas(self) -> list[Factura]:
        return [f for f in self.facturas.values() if f.veredicto == RETENIDA]


def _plano(texto: str) -> str:
    sin = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in sin if not unicodedata.combining(c)).upper()


def norm_factura(valor: str) -> str:
    return re.sub(r"[^0-9A-Z]", "", str(valor or "").upper())


# ─── Encontrar los envíos y armar el inventario ──────────────────────────────


def es_envio(carpeta: Path) -> bool:
    return bool(RE_ENV.match(carpeta.name)) and any(
        (carpeta / sub).is_dir() for sub in ("RIPS", "SOPORTES")
    )


def buscar_envios(base: Path) -> list[Path]:
    """Las carpetas ENV-… que traen RIPS\\ o SOPORTES\\. Si `base` ya es una, solo ella.
    No entra a las carpetas de un envío ya hallado."""
    if es_envio(base):
        return [base]
    hallados: list[Path] = []
    for raiz, dirs, _archivos in os.walk(base):
        carpeta = Path(raiz)
        if es_envio(carpeta):
            hallados.append(carpeta)
            dirs[:] = []
            continue
        dirs.sort()
    return sorted(hallados, key=lambda p: str(p).upper())


def _leer_json(ruta: Path):
    """El JSON de un RIPS o de un CUV, venga como .json o como .txt (NE-18)."""
    crudo = ruta.read_bytes()
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return json.loads(crudo.decode(cod))
        except UnicodeDecodeError:
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo
        except json.JSONDecodeError as e:
            raise ValueError(f"no es un JSON ({e.msg}, renglón {e.lineno})") from e
    raise ValueError("codificación no reconocida")


def clase_de_json(datos) -> str:
    """«RIPS», «CUV» o «». Por lo que trae adentro, no por el nombre."""
    if not isinstance(datos, dict):
        return ""
    if "ResultState" in datos or "CodigoUnicoValidacion" in datos:
        return "CUV"
    if "numFactura" in datos and "usuarios" in datos:
        return "RIPS"
    return ""


def _factura_del_nombre(nombre: str) -> str:
    m = RE_SOPORTE.match(nombre)
    if m:
        return norm_factura(m.group("fac"))
    tokens = RE_FACTURA.findall(Path(nombre).stem.replace("_", " "))
    return norm_factura(tokens[0]) if tokens else ""


def nombre_envio(nombre: str) -> str:
    """«ENV-241772-OK» -> «ENV-241772»; lo que no empieza por ENV queda tal cual."""
    m = RE_ENV.match(str(nombre).strip())
    return re.sub(r"[_ ]", "-", m.group(0).upper()) if m else str(nombre).strip().upper()


def inventario(carpeta: Path) -> Envio:
    """Las facturas del envío con sus archivos. Solo lee."""
    env = Envio(nombre=nombre_envio(carpeta.name), carpeta=carpeta)

    def factura(num: str) -> Factura:
        num = norm_factura(num)
        if num not in env.facturas:
            env.facturas[num] = Factura(numero=num)
        return env.facturas[num]

    leidos: dict[Path, dict] = {}
    rips_dir = carpeta / "RIPS"
    if rips_dir.is_dir():
        for ruta in sorted(p for p in rips_dir.rglob("*") if p.is_file()):
            if ruta.suffix.lower() not in (".json", ".txt"):
                env.sueltos.append((ruta, "en RIPS solo van el RIPS y el CUV"))
                continue
            try:
                datos = _leer_json(ruta)
            except (OSError, ValueError) as e:
                num = _factura_del_nombre(ruta.name)
                if num:
                    f = factura(num)
                    tipo = CUV_ILEGIBLE if "RESULTADO" in ruta.name.upper() else RIPS_ILEGIBLE
                    f.anotar(ROJO, tipo, f"{ruta.name}: {e}", ruta.name)
                else:
                    env.sueltos.append((ruta, f"no se pudo leer ({e})"))
                continue
            clase = clase_de_json(datos)
            leidos[ruta] = datos
            if clase == "RIPS":
                num = norm_factura(datos.get("numFactura")) or _factura_del_nombre(ruta.name)
                factura(num).rips.append(ruta)
            elif clase == "CUV":
                num = norm_factura(datos.get("NumFactura")) or _factura_del_nombre(ruta.name)
                factura(num).cuv.append(ruta)
            else:
                env.sueltos.append((ruta, "no es un RIPS ni un CUV"))
    sop_dir = carpeta / "SOPORTES"
    if sop_dir.is_dir():
        for ruta in sorted(p for p in sop_dir.rglob("*") if p.is_file()):
            if ruta.name.lower() == "thumbs.db":
                continue
            if ruta.suffix.lower() != ".pdf":
                env.sueltos.append((ruta, "en SOPORTES solo van PDF"))
                continue
            num = _factura_del_nombre(ruta.name)
            if not num:
                env.sueltos.append((ruta, "el nombre no dice de qué factura es"))
                continue
            factura(num).soportes.append(Soporte(ruta=ruta))
    env.facturas = dict(sorted(env.facturas.items()))
    for f in env.facturas.values():
        f.datos["json"] = {r: leidos[r] for r in f.rips + f.cuv if r in leidos}
    return env


# ─── La lectura de los PDF (con caché) ───────────────────────────────────────


def _clase_primeras() -> str:
    # «-HOJAS» desde la versión (5): lo guardado antes no dice cómo se leyó cada hoja.
    return f"NEPS-PRIMERAS-{HOJAS_PACIENTE}-HOJAS@{ade._lang_ocr() or 'sin-ocr'}"


DPI_SEGUNDA_MIRADA = 300  # el OCR más fino de `Lector.con_ocr`


def _clase_con_ocr() -> str:
    lang = ade._lang_ocr() or "sin-ocr"
    return f"NEPS-OCR-{HOJAS_PACIENTE}-{DPI_SEGUNDA_MIRADA}-HOJAS@{lang}"


def _clase_completo(max_ocr: int) -> str:
    return f"NEPS-COMPLETO-{max_ocr}@{ade._lang_ocr() or 'sin-ocr'}"


# Cómo se leyó cada hoja del comienzo del PDF. OCR_ESCANER son las letras invisibles que el
# escáner deja encima de la imagen (modo de pintura 3): el PDF las trae como texto, pero son
# OCR y pueden estar mal leídas. Así venían, en ENV-241710 (16-12-2026), la CRC de HUS600029
# (el escáner leyó el número escrito a mano como «10c1SGL/S Zo») y la autorización del PDE
# de HUS600053 («TI.» quedó como «71»).
LETRA, OCR_ROBOT, OCR_ESCANER, IMAGEN, VACIA = "letra", "ocr", "escaner", "imagen", "vacia"
DE_OCR = (OCR_ROBOT, OCR_ESCANER)  # el texto de la hoja salió de un OCR
ESCANEADA = (OCR_ROBOT, OCR_ESCANER, IMAGEN)  # la hoja es una imagen


def _letra_invisible(pg) -> bool:
    """¿Las letras de la hoja son el OCR invisible del escáner (casi ninguna se ve)?"""
    try:
        trazos = pg.get_texttrace()
    except Exception:  # noqa: BLE001 — PyMuPDF viejo u hoja rara: se lee como letra, igual que en la (4)
        return False
    visibles = invisibles = 0
    for tr in trazos:
        n = len(tr.get("chars") or ())
        if tr.get("type") == 3 or tr.get("opacity") == 0:
            invisibles += n
        else:
            visibles += n
    return invisibles >= 20 and visibles < 20


def _como_hoja(pg, texto: str) -> str:
    """LETRA, OCR_ESCANER, IMAGEN o VACIA: lo que trae la hoja, antes del OCR del robot."""
    if len(texto.strip()) >= 20:
        return OCR_ESCANER if _letra_invisible(pg) else LETRA
    return IMAGEN if pg.get_images() else VACIA


def leer_primeras_hojas(ruta: Path, ocr: bool = True, forzar: bool = False, dpi: int = 200) -> dict:
    """{'paginas', 'texto', 'hojas', 'como', 'ocr', 'error', 'fallo_ocr'} de las primeras
    hojas del PDF. 'hojas' trae el texto de cada hoja y 'como', cómo se leyó cada una
    (LETRA, OCR_ROBOT, OCR_ESCANER, IMAGEN o VACIA). 'ocr' cuenta las hojas leídas con OCR,
    el del robot o el que trae el escáner.

    Sin `forzar`, el OCR solo lee la hoja escaneada (sin letras y con imagen). Con `forzar`
    lee todas, aunque traigan letras: es la segunda mirada de `Lector.con_ocr`."""
    vacio = {"paginas": 0, "texto": "", "hojas": [], "como": [], "ocr": 0}
    try:
        import fitz
    except ImportError:
        return {**vacio, "error": "falta pymupdf"}
    try:
        doc = fitz.open(str(ruta))
    except Exception as e:  # noqa: BLE001
        return {**vacio, "error": f"no abre ({type(e).__name__})"}
    partes, comos, fallo = [], [], False
    try:
        paginas = doc.page_count
        for n in range(min(paginas, HOJAS_PACIENTE)):
            pg = doc.load_page(n)
            texto = pg.get_text() or ""
            como = _como_hoja(pg, texto)
            if ocr and (forzar or como == IMAGEN):
                leido = ade._ocr_pagina(pg, dpi)
                fallo = fallo or leido is None
                if leido:
                    texto, como = leido, OCR_ROBOT
            partes.append(texto)
            comos.append(como)
    finally:
        doc.close()
    return {"paginas": paginas, "texto": "\f".join(partes), "hojas": partes, "como": comos,
            "ocr": sum(c in DE_OCR for c in comos), "error": "", "fallo_ocr": fallo}  # fmt: skip


def leer_para_cache(trabajo: tuple) -> tuple[str, object, list[str]]:
    """(llave, clase, rutas) -> (llave, lo leído, lo que falló). Lee lo mismo que el método
    del Lector de esa clase, y va en un proceso aparte (ver `Lector.precargar`). Lo que
    falló no se guarda: el método lo vuelve a leer cuando lo pida."""
    llave, clase, rutas = trabajo
    pdfs = [Path(r) for r in rutas]
    sin_ocr = clase.endswith("-SIN-OCR")
    try:
        if clase.startswith("TEXTO-PDE-HOJAS-"):
            if sin_ocr:
                return llave, Lector._sin_ocr(pdfs), []
            return cae._leer_hojas_trabajo((llave, clase, rutas))
        if clase.startswith("NEPS-COMPLETO-"):
            fallas: list[str] = []
            max_ocr = int(re.match(r"NEPS-COMPLETO-(\d+)", clase).group(1))
            texto = ade._texto_pdf(pdfs[0], ocr=not sin_ocr, max_ocr_pag=max_ocr, fallas=fallas)
            return llave, texto, fallas
        if clase.startswith("NEPS-OCR-"):
            dato = leer_primeras_hojas(pdfs[0], ocr=True, forzar=True, dpi=DPI_SEGUNDA_MIRADA)
            falla = dato["error"] or ("falló el OCR" if dato.get("fallo_ocr") else "")
            return llave, dato, [falla] if falla else []
        if clase.startswith("NEPS-PRIMERAS-"):
            dato = leer_primeras_hojas(pdfs[0], ocr=not sin_ocr)
            return llave, dato, [dato["error"]] if dato["error"] else []
    except Exception as exc:  # noqa: BLE001 — un PDF raro no tumba la corrida: se lee después
        return llave, None, [f"{type(exc).__name__} al leer {', '.join(p.name for p in pdfs)}"]
    return llave, None, [f"no sé leer «{clase}»"]


class Lector:
    """Lee los PDF una sola vez: lo leído queda en el caché, al lado del Excel."""

    def __init__(self, carpeta: Path | None, ocr: bool = True, trabajadores: int | None = None):
        if carpeta:
            # La carpeta de los Excel se crea antes de leer: si no, lo leído no se guarda.
            carpeta.mkdir(parents=True, exist_ok=True)
        self.cache = ade._Cache(carpeta / NOMBRE_CACHE if carpeta else None)
        self.ocr = ocr
        self.trabajadores = trabajadores or 1
        self._sucio = 0

    # ── Las llaves del caché, en un solo lugar ──
    # Las usan los métodos de abajo y la lectura en paralelo (`precargar`), que llena el
    # mismo caché: así lo que se leyó en paralelo lo encuentra el método que lo pide.
    @property
    def _sufijo(self) -> str:
        return "" if self.ocr else "-SIN-OCR"

    def _trabajo(self, clase: str, pdfs: list[Path]) -> tuple[str, str, tuple[str, ...]]:
        return self.cache._llave(clase, pdfs), clase, tuple(str(p) for p in pdfs)

    def trabajo_primeras(self, ruta: Path) -> tuple[str, str, tuple[str, ...]]:
        return self._trabajo(_clase_primeras() + self._sufijo, [ruta])

    def trabajo_con_ocr(self, ruta: Path) -> tuple[str, str, tuple[str, ...]]:
        return self._trabajo(_clase_con_ocr(), [ruta])

    def trabajo_completo(self, ruta: Path, max_ocr: int = 5) -> tuple[str, str, tuple[str, ...]]:
        return self._trabajo(_clase_completo(max_ocr) + self._sufijo, [ruta])

    def trabajo_pde(
        self, pdfs: list[Path], lectura: str = "NORMAL"
    ) -> tuple[str, str, tuple[str, ...]]:
        # «-SIN-OCR» desde el 16-12-2026: antes, una corrida sin OCR dejaba el texto del PDE
        # escaneado (casi vacío) con la misma llave de la lectura con OCR, y la corrida con
        # OCR de después lo tomaba por leído y no lo leía.
        return self._trabajo(cae._clase(lectura) + self._sufijo, pdfs)

    def primeras(self, ruta: Path) -> dict:
        llave = self.trabajo_primeras(ruta)[0]
        dato = self.cache.datos.get(llave)
        if not isinstance(dato, dict):
            dato = leer_primeras_hojas(ruta, self.ocr)
            if not dato["error"]:
                self.cache.datos[llave] = dato
                self._anotar()
        return dato

    @property
    def puede_releer(self) -> bool:
        """¿Hay OCR para la segunda mirada? Sin Tesseract no hay nada que releer."""
        return self.ocr and bool(ade._lang_ocr())

    def con_ocr(self, ruta: Path) -> dict:
        """La segunda mirada: las primeras hojas leídas con OCR más fino, aunque traigan
        letras. Se usa cuando el documento del paciente no aparece en el texto del PDF.

        El 16-12-2026, en ENV-241710, 14 de los 18 CRC traían letras y no el documento, y
        3 más se leyeron con OCR sin hallarlo. Las letras de un PDF no siempre son lo que
        se ve en la hoja. El dato puede ir en una imagen pegada sobre una hoja con letras:
        así se comprobó con un PDF armado, donde las letras no lo traen y el OCR sí. También
        puede ir con letras que el PDF no traduce a texto, aunque eso no se ha comprobado.
        El OCR lee la hoja como se ve. La CRC real de HUS600029, que mandó Yesid ese mismo
        día, mostró una tercera causa: el formato del hospital (GFI-FAC-FO-02) se llena a
        mano, y ni el OCR del escáner ni este leen letra a mano. Desde la versión (5) esa
        hoja va a la hoja MIRAR A OJO del Excel (ver `imagen_para_mirar`)."""
        llave = self.trabajo_con_ocr(ruta)[0]
        dato = self.cache.datos.get(llave)
        if not isinstance(dato, dict):
            dato = leer_primeras_hojas(ruta, ocr=True, forzar=True, dpi=DPI_SEGUNDA_MIRADA)
            if not dato["error"] and not dato.get("fallo_ocr"):
                self.cache.datos[llave] = dato
                self._anotar()
        return dato

    def completo(self, ruta: Path, max_ocr: int = 5) -> str:
        """El texto de todo el PDF (la FEV), con OCR en las primeras hojas escaneadas."""
        llave = self.trabajo_completo(ruta, max_ocr)[0]
        texto = self.cache.datos.get(llave)
        if isinstance(texto, str):
            return texto
        fallas: list[str] = []
        texto = ade._texto_pdf(ruta, ocr=self.ocr, max_ocr_pag=max_ocr, fallas=fallas)
        if not fallas:
            self.cache.datos[llave] = texto
            self._anotar()
        return texto

    def pde(self, pdfs: list[Path], lectura: str = "NORMAL") -> str:
        """El texto del PDE hoja por hoja, como lo lee el cruce de autorizaciones."""
        if not pdfs:
            return ""
        llave = self.trabajo_pde(pdfs, lectura)[0]
        texto = self.cache.datos.get(llave)
        if isinstance(texto, str) and texto.strip():
            return texto
        fallas: list[str] = []
        texto = cae._texto_hojas(pdfs, fallas, lectura) if self.ocr else self._sin_ocr(pdfs)
        if not fallas:
            self.cache.datos[llave] = texto
            self._anotar()
        return texto

    @staticmethod
    def _sin_ocr(pdfs: list[Path]) -> str:
        partes = []
        for p in pdfs:
            texto = ade._texto_pdf(p, ocr=False, separador=cae.SEP_HOJA)
            partes.append(f"{p.name}\n{texto}")
        return cae.SEP_ARCHIVO.join(partes)

    def _anotar(self) -> None:
        self._sucio += 1
        if self._sucio >= 5:
            self.guardar()

    def guardar(self) -> None:
        if self._sucio:
            self.cache.guardar()
            self._sucio = 0

    def ya_leido(self, llave: str) -> bool:
        """¿El caché ya trae esa lectura, como la toma el método que la pide?"""
        dato = self.cache.datos.get(llave)
        if isinstance(dato, dict):
            return True
        # El texto del PDE vacío se vuelve a leer (ver `pde`); el de la FEV, no.
        return isinstance(dato, str) and (bool(dato.strip()) or not llave.startswith("TEXTO-PDE"))

    def precargar(self, trabajos: list[tuple], avisar=print, etiqueta: str = "Lectura",
                  leer=None) -> int:  # fmt: skip
        """Lee varios PDF a la vez (`self.trabajadores` procesos) y deja lo leído en el
        caché, con la llave del método que lo va a pedir (`trabajo_primeras`…). Lo que ya
        está en el caché no se vuelve a leer. Avisa cómo va y guarda cada minuto: si se
        corta, la próxima corrida sigue donde iba. Devuelve cuántas lecturas hizo.

        `leer`: la función que lee un trabajo (por defecto `leer_para_cache`); quien sume
        lecturas propias pasa la suya, que delega en esta lo demás."""
        pendientes, vistas = [], set()
        for tr in trabajos:
            if tr[0] in vistas or self.ya_leido(tr[0]):
                continue
            vistas.add(tr[0])
            pendientes.append(tr)
        n = len(pendientes)
        if not n:
            return 0
        avisar(f"  {etiqueta}: {n} por leer, {self.trabajadores} a la vez...")
        inicio = guardado = avisado = time.time()
        lecturas = ade._leer_en_paralelo(
            pendientes, self.trabajadores, lector=leer or leer_para_cache
        )
        for i, (llave, dato, fallas) in enumerate(lecturas, 1):
            if dato is not None and not fallas:
                self.cache.datos[llave] = dato
            ahora = time.time()
            if ahora - guardado > 60:
                self.cache.guardar()
                guardado = ahora
            if i == n or ahora - avisado > 15:
                avisado = ahora
                pasado = ahora - inicio
                avisar(f"    {i}/{n} leídos ({pasado / 60:.1f} min; faltan unos "
                       f"{pasado / i * (n - i) / 60:.1f} min)")  # fmt: skip
        self.cache.guardar()
        self._sucio = 0
        return n


# ─── Lo que se revisa de cada factura ────────────────────────────────────────


def _fecha(texto: str) -> date | None:
    m = re.match(r"\s*(\d{4})-(\d{2})-(\d{2})", str(texto or ""))
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def revisar_rips(f: Factura) -> dict | None:
    """Devuelve el RIPS leído (ade.leer_rips) o None si no sirve."""
    if not f.rips:
        if not any(h.tipo == RIPS_ILEGIBLE for h in f.hallazgos):
            f.anotar(ROJO, SIN_RIPS, "La carpeta RIPS no trae el RIPS de esta factura.")
        return None
    if len(f.rips) > 1:
        nombres = ", ".join(r.name for r in f.rips)
        f.anotar(ROJO, RIPS_REPETIDO, f"Hay {len(f.rips)} RIPS de la factura: {nombres}.")
        return None
    ruta = f.rips[0]
    crudo = f.datos["json"].get(ruta) or {}
    rips = ade.leer_rips(ruta)
    if rips["error"]:
        f.anotar(ROJO, RIPS_ILEGIBLE, f"{ruta.name}: {rips['error']}.", ruta.name)
        return None
    if norm_factura(rips["factura"]) != f.numero:
        f.anotar(ROJO, RIPS_DE_OTRA, f"{ruta.name} dice factura {rips['factura']}.", ruta.name)
    nit = re.sub(r"\D", "", str(crudo.get("numDocumentoIdObligado") or ""))
    if nit and nit != NIT_HUS:
        f.anotar(ROJO, RIPS_OTRO_NIT, f"{ruta.name} dice NIT obligado {nit}.", ruta.name)
    if ruta.suffix.lower() == ".txt":
        f.anotar(INFO, RIPS_TXT,
                 f"{ruta.name} viene en .txt (adentro es JSON). El portal pide .json: el robot "
                 "sube una copia .json y en Z: no cambia nada (NE-18).", ruta.name)  # fmt: skip
    fechas = [d for u in rips["usuarios"] for s in u["servicios"] if (d := _fecha(s["fecha"]))]
    if fechas:
        f.datos["fecha_desde"], f.datos["fecha_hasta"] = min(fechas), max(fechas)
        if min(fechas) < FECHA_DESDE:
            f.anotar(ROJO, FECHA_VIEJA,
                     f"La atención empieza el {min(fechas):%d-%m-%Y}. FACTRAMED solo recibe desde "
                     "el 01-09-2025 (aviso del portal).", ruta.name)  # fmt: skip
    total = 0.0
    moderador = 0.0
    for u in (crudo.get("usuarios") or []) if isinstance(crudo, dict) else []:
        for grupo in (u.get("servicios") or {}).values() if isinstance(u, dict) else []:
            for s in grupo or []:
                if isinstance(s, dict):
                    total += a_numero(s.get("vrServicio"))
                    moderador += a_numero(s.get("valorPagoModerador"))
    f.datos["total_rips"] = total
    f.datos["moderador_rips"] = moderador
    revisar_documento_rips(f, rips, ruta.name)
    f.datos["nacimientos"] = nacimientos_del_rips(crudo)
    return rips


def nacimientos_del_rips(crudo) -> set[date]:
    """Las fechas de nacimiento de los usuarios del RIPS (fechaNacimiento, AAAA-MM-DD, Res.
    2275 de 2023). El lector común (ade.leer_rips) no las trae: se leen del JSON tal cual."""
    usuarios = (crudo.get("usuarios") or []) if isinstance(crudo, dict) else []
    return {d for u in usuarios if isinstance(u, dict) and (d := _fecha(u.get("fechaNacimiento")))}


def revisar_documento_rips(f: Factura, rips: dict, archivo: str) -> None:
    """El documento del paciente en el RIPS: el tipo (CC, TI…) y el número. Contra él se
    comparan los PDF. Yesid, 16-12-2026: «QUE EL TIPO DE DOCUMENTO Y EL DOCUMENTO SEA EL
    MISMO EN TODOS LOS SOPORTES EN SUS PDF Y EN LOS JSON». El CUV no trae el documento
    del paciente (visto en la muestra ENV-241772): el JSON que se compara es el RIPS."""
    # El número va tal cual: el del pasaporte o el de extranjería puede traer letras.
    documentos = sorted({(u["tipo"], str(u["doc"]).strip()) for u in rips["usuarios"] if u["doc"]})
    f.datos["documentos"] = documentos
    f.datos["pacientes"] = sorted({num for _tipo, num in documentos})
    por_numero: dict[str, set[str]] = defaultdict(set)
    for tipo, num in documentos:
        por_numero[num].add(tipo or "(sin tipo)")
    for num, tipos in sorted(por_numero.items()):
        if len(tipos) > 1:
            f.anotar(ROJO, RIPS_DOS_TIPOS,
                     f"{archivo}: el documento {num} va como {' y como '.join(sorted(tipos))}.",
                     archivo)  # fmt: skip
    if len(por_numero) > 1:
        f.anotar(AMARILLO, RIPS_VARIOS_PACIENTES,
                 f"{archivo} trae {len(por_numero)} pacientes: "
                 + ", ".join(f"{t} {n}" for t, n in documentos) + ".", archivo)  # fmt: skip


def _fecha_cuv(datos: dict) -> str:
    return str(datos.get("FechaRadicacion") or "")


def revisar_cuv(f: Factura) -> None:
    if not f.cuv:
        if not any(h.tipo == CUV_ILEGIBLE for h in f.hallazgos):
            f.anotar(ROJO, SIN_CUV, "La carpeta RIPS no trae el ResultadosDoker de esta factura.")
        return
    validos = [(r, f.datos["json"].get(r) or {}) for r in f.cuv]
    if len(validos) > 1:
        # El más nuevo que pasó: el que el Ministerio dio por bueno de último.
        buenos = [x for x in validos if x[1].get("ResultState") is True]
        elegido = max(buenos or validos, key=lambda x: (_fecha_cuv(x[1]), x[0].name))
        f.anotar(AMARILLO, CUV_REPETIDO,
                 f"Hay {len(validos)} CUV de la factura; se usa el más nuevo que pasó: "
                 f"{elegido[0].name}. Los otros no se suben.", elegido[0].name)  # fmt: skip
    else:
        elegido = validos[0]
    ruta, datos = elegido
    f.datos["cuv_elegido"] = ruta
    f.datos["cuv_codigo"] = str(datos.get("CodigoUnicoValidacion") or "")
    if norm_factura(datos.get("NumFactura")) not in ("", f.numero):
        f.anotar(ROJO, CUV_DE_OTRA, f"{ruta.name} dice factura {datos.get('NumFactura')}.",
                 ruta.name)  # fmt: skip
    resultados = [r for r in datos.get("ResultadosValidacion") or [] if isinstance(r, dict)]
    rechazos = [r for r in resultados if _plano(r.get("Clase")) == "RECHAZADO"]
    if datos.get("ResultState") is not True or rechazos or not f.datos["cuv_codigo"]:
        codigos = ", ".join(sorted({str(r.get("Codigo") or "") for r in rechazos})) or "sin código"
        f.anotar(ROJO, CUV_RECHAZADO,
                 f"{ruta.name}: ResultState {datos.get('ResultState')}, {len(rechazos)} rechazo(s)"
                 f" ({codigos}).", ruta.name)  # fmt: skip
    grupos: dict[tuple, list[str]] = defaultdict(list)
    for r in resultados:
        llave = (str(r.get("Clase") or ""), str(r.get("Codigo") or ""),
                 str(r.get("Descripcion") or ""), str(r.get("Fuente") or ""))  # fmt: skip
        grupos[llave].append(str(r.get("Observaciones") or ""))
    for (clase, codigo, desc, fuente), obs in sorted(grupos.items()):
        f.avisos_cuv.append({"clase": clase, "codigo": codigo, "descripcion": desc,
                             "fuente": fuente, "veces": len(obs),
                             "observaciones": " | ".join(dict.fromkeys(o for o in obs if o))[:900]})  # fmt: skip
        if codigo.upper() == "FED137":
            f.anotar(AMARILLO, CUV_AVISO_CONTRATO,
                     f"{codigo}: {desc}. No frenó la validación.", ruta.name)  # fmt: skip
    notif = [r for r in resultados if _plano(r.get("Clase")) != "RECHAZADO"]
    if notif:
        f.anotar(INFO, CUV_NOTIFICACIONES,
                 f"El CUV trae {len(notif)} notificación(es) del Ministerio (hoja AVISOS CUV).",
                 ruta.name)  # fmt: skip


_RE_TOTAL_FEV = re.compile(
    r"VALOR\s+TOTAL\s+(?:ORDEN\s+DE\s+SERVICIO|A\s+PAGAR|FACTURA)\W{0,40}?\$?\s*([\d.,]+)", re.I
)


def _cifras_iguales(texto: str, numero: str) -> bool:
    """¿El texto trae el número (con o sin puntos o espacios entre las cifras)?"""
    if not numero:
        return False
    entre = r"[\s.,]?"
    patron = entre.join(re.escape(c) for c in numero)
    return re.search(rf"(?<![0-9]){patron}(?![0-9])", texto) is not None


def _trae_paciente(texto: str, pacientes: list[str]) -> bool:
    return bool(texto.strip()) and any(_cifras_iguales(texto, p) for p in pacientes)


# ─── El tipo de documento del paciente en los PDF ────────────────────────────
# Cómo lo escriben los soportes de la muestra real ENV-241772 (16-12-2026), siempre pegado
# al número: «Afiliado: CC 1098…» (PDE), «Identificado con: CC No. 1098…» (CRC, con OCR),
# «Tipo Documento: CédulaCiudadanía Número: 1098…» (EPI), «Identificacion:
# Cédula_Ciudadanía 1098…» (HEV) y, después del número, «1098… Tipo documento
# Cédula_Ciudadanía» (OPF). La FEV del DGH lo escribe en palabras debajo del paciente
# (ade.extraer_documentos_fev). Los códigos son los del RIPS. «DE» y «SI» no se buscan en
# sigla, porque se confunden con «de» y «si» (lo mismo hace ade.TIPOS_DOC).
_TIPO_PALABRAS = (
    ("CC", r"C\S{0,3}ULA ?(?:DE ?)?CIUDADAN[A-Z]*"),
    ("CE", r"C\S{0,3}ULA ?(?:DE ?)?EXTRANJER[A-Z]*"),
    ("TI", r"TARJETA ?(?:DE ?)?[IL1]DENTIDAD"),
    ("RC", r"REGISTRO ?(?:DE ?)?CIVIL(?: ?(?:DE ?)?NACIMIENTO)?"),
    ("CN", r"(?:CERTIFICADO ?(?:DE ?)?)?NACIDO ?VIVO"),
    ("PA", r"PASAPORTE"),
    ("PE", r"PERMISO ?ESPECIAL(?: ?DE ?PERMANENCIA)?"),
    ("PT", r"PERMISO ?(?:POR ?|DE ?)?PROTECCI[O0]N(?: ?TEMPORAL)?"),
    ("SC", r"SA[IL1]VO ?CONDUCTO(?: ?DE ?PERMANENCIA)?"),
    ("CD", r"CARN\S? ?DIPLOMATICO"),
    ("MS", r"MENOR ?SIN ?[IL1]DENTIFIC[A-Z]*"),
    ("AS", r"ADULTO ?SIN ?[IL1]DENTIFIC[A-Z]*"),
    ("DE", r"DOCUMENTO ?EXTRANJERO"),
)
_TIPO_SIGLAS = (
    ("CC", r"C\.? ?C\.?"), ("CE", r"C\.? ?E\.?"), ("TI", r"T\.? ?I\.?"), ("RC", r"R\.? ?C\.?"),
    ("PE", r"PEP|PE"), ("PT", r"PPT|PT"), ("CN", r"CN|NV"), ("PA", r"PA"), ("MS", r"MS"),
    ("AS", r"AS"), ("SC", r"SC"), ("CD", r"CD"),
)  # fmt: skip
# Lo que puede ir entre el tipo y el número: «CC No. 1098», «CC: 1098», «Cédula Número 1098».
_ROTULO = (
    r"(?:[ :.,;\-#°/]|\b(?:N|NO|NRO|NUM|NUMERO|DOCUMENTO|DOC|IDENTIFICACION|IDENT|ID|NUIP)\b)*"
)
_TIPO_ANTES = tuple(
    (codigo, re.compile(rf"(?<![A-Z0-9])(?:{patron}){_ROTULO}$"))
    for codigo, patron in _TIPO_PALABRAS + _TIPO_SIGLAS
)
_TIPO_DESPUES = tuple(
    (codigo, re.compile(
        rf"^[ :.\-]*TIPO ?(?:DE ?)?(?:DOCUMENTO|DOC|IDENTIFICACION|ID)?[ :.\-]*(?:{patron})(?![A-Z])"))
    for codigo, patron in _TIPO_PALABRAS + _TIPO_SIGLAS
)  # fmt: skip
# «No. Historia: CC1098…» es el número de la historia clínica, no el documento.
_RE_HISTORIA = re.compile(r"HISTORIA(?: CLINICA)?[^A-Z0-9]{0,6}$")


def tipos_junto_al_documento(texto: str, numero: str) -> set[str]:
    """Los tipos de documento (CC, TI, RC…) que el texto escribe pegados al número del
    paciente: antes del número, o después con el rótulo «Tipo documento». Un tipo suelto en
    otra parte de la hoja no cuenta: puede ser el del acompañante o el del médico."""
    num = _plano(numero).strip()
    plano = re.sub(r"\s+", " ", _plano(texto).replace("_", " "))
    if not num or not plano.strip():
        return set()
    borde = "0-9" if num.isdigit() else "0-9A-Z"
    cifras = r"[ .,]?".join(re.escape(c) for c in num)
    hallados: set[str] = set()
    for m in re.finditer(rf"(?<![{borde}]){cifras}(?![{borde}])", plano):
        antes = plano[max(0, m.start() - 70) : m.start()]
        for codigo, rx in _TIPO_ANTES:
            t = rx.search(antes)
            if t and not _RE_HISTORIA.search(antes[: t.start()]):
                hallados.add(codigo)
        despues = plano[m.end() : m.end() + 70]
        hallados.update(codigo for codigo, rx in _TIPO_DESPUES if rx.match(despues))
    return hallados


def _tipos_en_hojas(tipos: set[str], donde: dict[str, list[int]]) -> str:
    """«CC (hoja 2)», «TI (hoja 1) y CC (hojas 2, 3)»."""
    return " y ".join(
        f"{t} (hoja{'s' if len(donde[t]) > 1 else ''} {', '.join(map(str, donde[t]))})"
        for t in sorted(tipos)
    )


# La lista de chequeo de la factura (GFI-FAC-FO-04, «GESTIÓN FINANCIERA») es un formato
# interno del HUS. Yesid, 16-12-2026 (NE-20), con la del PDE de HUS600053: «me salio mal
# pero ese archivo es algo interno del hus asi que no deberia afectar la radicacion».
_RE_LISTA_CHEQUEO = re.compile(r"GFI-FAC-FO-04|LISTA DE CHEQUEO DE FACTURA")


def revisar_tipo_documento(f: Factura, s: Soporte, leido: dict) -> None:
    """¿El PDF escribe junto al número del paciente el mismo tipo que el RIPS? Yesid,
    16-12-2026: «QUE EL TIPO DE DOCUMENTO Y EL DOCUMENTO SEA EL MISMO EN TODOS LOS SOPORTES
    EN SUS PDF Y EN LOS JSON». Lo propuso Claude (P-332), mientras Yesid decide: rojo si el
    PDF dice otro tipo; amarillo si la hoja que lo dice se leyó con OCR (el del robot o el
    que trae el escáner) o si el PDF trae también el del RIPS.

    Se mira hoja por hoja desde la versión (5). En la (4) bastaba una hoja con OCR para
    decir «se leyó con OCR» de todo el PDF: en el PDE de HUS600053 (ENV-241710) la CC estaba
    en la letra de la hoja 2 y la hoja con OCR era la 3, que no trae letras.

    Desde la (6), la hoja que es la lista de chequeo de la factura del HUS no retiene: su
    tipo distinto sale en amarillo, para que se corrija (NE-20).

    Desde la (9), si solo la lista de chequeo dice otro tipo, el hallazgo es
    TIPO_DOC_LISTA_CHEQUEO. En la corrida de las 205 (17-12-2026), 15 de los 16 PDE con
    «otro tipo» eran eso, y la columna 3 decía «EL PDE TRAE OTRO TIPO DE DOCUMENTO»,
    aunque las hojas de la autorización traían el tipo del RIPS."""
    documentos = f.datos.get("documentos") or []
    hojas = leido.get("hojas") or [leido.get("texto") or ""]
    comos = leido.get("como") or [LETRA] * len(hojas)
    chequeo = {i for i, texto in enumerate(hojas, 1) if _RE_LISTA_CHEQUEO.search(_plano(texto))}
    vistos: set[str] = set()
    for num in sorted({n for _t, n in documentos}):
        del_rips = {t for t, n in documentos if n == num and t}
        donde: dict[str, list[int]] = defaultdict(list)  # tipo → hojas que lo escriben
        for i, texto in enumerate(hojas, 1):
            escritos = tipos_junto_al_documento(texto, num)
            if s.tipo == "FEV":
                escritos |= {t for t, n in ade.extraer_documentos_fev(texto) if t and n == num}
            for t in escritos:
                donde[t].append(i)
        vistos |= set(donde)
        otros = set(donde) - del_rips
        if not del_rips or not otros:
            continue
        tambien = set(donde) & del_rips
        hojas_otros = sorted({h for t in otros for h in donde[t]})
        nombre = s.ruta.name
        detalle = (
            f"{nombre}: junto al documento {num} dice {_tipos_en_hojas(otros, donde)}"
            + (f" y también {_tipos_en_hojas(tambien, donde)}" if tambien else "")
            + f"; el RIPS dice {' y '.join(sorted(del_rips))}."
        )
        nivel, nota = _como_se_leyo(hojas_otros, comos, chequeo, bool(tambien))
        solo_la_lista = all(h in chequeo for h in hojas_otros)
        f.anotar(nivel, TIPO_DOC_LISTA_CHEQUEO if solo_la_lista else TIPO_DOC_DISTINTO,
                 detalle + nota, nombre, ", ".join(map(str, hojas_otros)))  # fmt: skip
    s.tipo_doc = ", ".join(sorted(vistos)) if vistos else "no lo escribe"


def _como_se_leyo(hojas_otros: list[int], comos: list[str], chequeo: set[int],
                  tambien: bool) -> tuple[str, str]:  # fmt: skip
    """El nivel y la nota de un dato del paciente que no es el del RIPS (el tipo de
    documento, la fecha de nacimiento), por las hojas que lo escriben. Lo propuso Claude
    (P-332), mientras Yesid decide:
    - rojo si está en la letra del PDF;
    - amarillo si todas esas hojas se leyeron con OCR (puede ser un error de lectura) o si
      el PDF escribe también el dato del RIPS;
    - la lista de chequeo del HUS (GFI-FAC-FO-04) es interna y no retiene (NE-20)."""
    internas = [h for h in hojas_otros if h in chequeo]  # NE-20: no retienen
    fuera = [h for h in hojas_otros if h not in chequeo]
    con_ocr = bool(fuera) and all(h <= len(comos) and comos[h - 1] in DE_OCR for h in fuera)
    nota = ""
    if con_ocr:
        nota += (
            " Esa hoja es escaneada y se leyó con OCR: puede ser un error de lectura."
            if len(fuera) == 1
            else " Esas hojas son escaneadas y se leyeron con OCR: puede ser un error de lectura."
        )
    elif fuera:
        nota += " Está en la letra del PDF, no en OCR."
    if internas:
        nota += (
            f" La hoja {internas[0]} es"
            if len(internas) == 1
            else f" Las hojas {', '.join(map(str, internas))} son"
        ) + (
            " la lista de chequeo del HUS (GFI-FAC-FO-04): es interna y no frena la"
            " radicación (NE-20). Conviene corregirla."
        )
    rojo = fuera and not con_ocr and not tambien
    return (ROJO if rojo else AMARILLO), nota


# ─── La fecha de nacimiento del paciente en los PDF ──────────────────────────
# Cómo la escriben los soportes reales, siempre con su rótulo y la fecha enseguida:
# «Edad: 7 Fecha Nacimiento: DD/MM/AAAA» (la autorización de NUEVA EPS, PDE; con OCR, a
# veces sin el espacio: «Edad:28 Fecha Nacimiento: …») y «Fecha Nac D/MM/AAAA» (la FEV del
# DGH, con capa de texto o con OCR). La del día va primero (DD/MM/AAAA), como en Colombia;
# también se lee AAAA-MM-DD y «4 jul 1990». Sin el rótulo, una fecha suelta no cuenta:
# puede ser la del ingreso o la de la autorización. Yesid, 17-12-2026, con la foto de
# HUS602250: el PDE y la factura traían el mismo número, pero otro tipo de documento y otra
# fecha de nacimiento. (Las fechas de estos comentarios son inventadas.)
_MESES_CORTOS = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
                 "AGO": 8, "SEP": 9, "SET": 9, "OCT": 10, "NOV": 11, "DIC": 12}  # fmt: skip
_RE_NACIMIENTO = re.compile(
    r"(?<![A-Z])(?:FECHA|FEC|F)\.? ?(?:DE ?)?NAC(?:IMIENTO|\.|(?![A-Z]))[^A-Z0-9]{0,6}"
    r"(?:(?P<d>\d{1,2}) ?[/.\-] ?(?P<m>\d{1,2}) ?[/.\-] ?(?P<a>\d{4})(?!\d)"
    r"|(?P<a2>\d{4}) ?[/.\-] ?(?P<m2>\d{1,2}) ?[/.\-] ?(?P<d2>\d{1,2})(?!\d)"
    r"|(?P<d3>\d{1,2}) ?(?:DE )?(?P<m3>ENE|FEB|MAR|ABR|MAY|JUN|JUL|AGO|SEP|SET|OCT|NOV|DIC)"
    r"[A-Z]*\.? ?(?:DE )?(?P<a3>\d{4})(?!\d))"
)


def fechas_de_nacimiento(texto: str) -> set[date]:
    """Las fechas que el texto escribe con el rótulo de fecha de nacimiento («Fecha
    Nacimiento:», «Fecha Nac», «F. Nac.»…). Las que no son una fecha de verdad, o que caen
    antes de 1900 o después de hoy (un error del OCR), no cuentan."""
    plano = re.sub(r"\s+", " ", _plano(texto).replace("_", " "))
    hallados: set[date] = set()
    for m in _RE_NACIMIENTO.finditer(plano):
        if m.group("a"):
            a, mes, d = int(m.group("a")), int(m.group("m")), int(m.group("d"))
        elif m.group("a2"):
            a, mes, d = int(m.group("a2")), int(m.group("m2")), int(m.group("d2"))
        else:
            a, mes, d = int(m.group("a3")), _MESES_CORTOS[m.group("m3")], int(m.group("d3"))
        try:
            fecha = date(a, mes, d)
        except ValueError:
            continue  # adorno: el 31/02 o el mes 13 no son una fecha; esa no cuenta
        if date(1900, 1, 1) <= fecha <= date.today():
            hallados.add(fecha)
    return hallados


def _fechas_en_hojas(fechas: set[date], donde: dict[date, list[int]]) -> str:
    """«15-03-2019 (hoja 1)», «15-03-2019 (hoja 1) y 04-07-1990 (hojas 2, 3)»."""
    return " y ".join(
        f"{d:%d-%m-%Y} (hoja{'s' if len(donde[d]) > 1 else ''} {', '.join(map(str, donde[d]))})"
        for d in sorted(fechas)
    )


def _cuanto_difiere(fecha: date, del_rips: set[date]) -> str:
    """Lo que va de la fecha del PDF a la más cercana del RIPS: «1 día», «3 días», «29 años»."""
    dias = min(abs((fecha - d).days) for d in del_rips)
    if dias < 365:
        return f"{dias} día{'' if dias == 1 else 's'}"
    anos = round(dias / 365.25)
    return f"{anos} año{'' if anos == 1 else 's'}"


def revisar_nacimiento(f: Factura, s: Soporte, leido: dict) -> None:
    """¿La fecha de nacimiento que escribe el PDF es la del RIPS? Yesid, 17-12-2026, con la
    foto de HUS602250 («toca estar muy pendientes… mira y dime que esta mal»): el PDE decía
    otra fecha y otro tipo de documento que la factura, con el mismo número. Lo mismo que
    con el tipo de documento: se mira solo en el PDF que trae el número del paciente, hoja
    por hoja. Sin la fecha en el RIPS no hay con qué comparar.

    Desde la (9), la fecha sola va siempre en amarillo y dice cuánto difiere del RIPS. Lo
    propuso Claude (P-338), mientras Yesid decide, con la corrida de las 205 del 17-12-2026:
    en casi todas, el PDE difería del RIPS en 1 a 4 días, con el mismo año y el mismo mes, y
    la FEV, la epicrisis y la historia decían la del RIPS. Tres facturas decían «NO» solo por
    eso. Lo que distingue a otro paciente es el tipo o el número de documento, y eso sigue
    con sus reglas. En la (8) el nivel salía de _como_se_leyo (P-332): rojo en la letra del
    PDF."""
    del_rips = f.datos.get("nacimientos") or set()
    hojas = leido.get("hojas") or [leido.get("texto") or ""]
    comos = leido.get("como") or [LETRA] * len(hojas)
    chequeo = {i for i, texto in enumerate(hojas, 1) if _RE_LISTA_CHEQUEO.search(_plano(texto))}
    donde: dict[date, list[int]] = defaultdict(list)  # fecha → hojas que la escriben
    for i, texto in enumerate(hojas, 1):
        for fecha in fechas_de_nacimiento(texto):
            donde[fecha].append(i)
    s.nacimiento = ", ".join(f"{d:%d-%m-%Y}" for d in sorted(donde)) or "no la escribe"
    otras = set(donde) - del_rips
    if not del_rips or not otras:
        return
    tambien = set(donde) & del_rips
    hojas_otras = sorted({h for d in otras for h in donde[d]})
    nombre = s.ruta.name
    detalle = (
        f"{nombre}: dice que nació el {_fechas_en_hojas(otras, donde)}"
        + (f" y también el {_fechas_en_hojas(tambien, donde)}" if tambien else "")
        + f"; el RIPS dice {' y '.join(f'{d:%d-%m-%Y}' for d in sorted(del_rips))}."
    )
    difiere = [_cuanto_difiere(d, del_rips) for d in sorted(otras)]
    detalle += f" Diferencia{'s' if len(difiere) > 1 else ''} con el RIPS: {' y '.join(difiere)}."
    _nivel, nota = _como_se_leyo(hojas_otras, comos, chequeo, bool(tambien))
    f.anotar(AMARILLO, NACIMIENTO_DISTINTO, detalle + nota + " Sola, no frena la radicación"
             " (P-338).", nombre, ", ".join(map(str, hojas_otras)))  # fmt: skip


# Los rótulos impresos de la CRC del hospital (formato GFI-FAC-FO-02, «CERTIFICACIÓN DEL
# PACIENTE POR SERVICIOS PRESTADOS EN LA ESE HUS»). Sus datos se escriben a mano.
_RE_FORMATO_CRC = re.compile(r"GFI-FAC-FO-02|CERTIFICACION DEL PACIENTE|IDENTIFICADO CON")


def _en_las_primeras(paginas: int) -> str:
    """«en su única hoja», «en sus 2 hojas» o «en las primeras 3 hojas» (antes de la (5)
    decía «en las primeras 1 hojas»)."""
    n = min(paginas, HOJAS_PACIENTE)
    if paginas > HOJAS_PACIENTE:
        return f"en las primeras {n} hojas"
    return "en su única hoja" if n == 1 else f"en sus {n} hojas"


def _detalle_a_ojo(f: Factura, s: Soporte, texto: str, lector: Lector) -> str:
    """El hallazgo de la hoja escaneada donde la máquina no leyó el documento del RIPS."""
    docs = ", ".join(f"{t} {n}".strip() for t, n in f.datos.get("documentos") or [])
    detalle = (
        f"{s.ruta.name}: {_en_las_primeras(s.paginas)} no se leyó el "
        f"documento del RIPS ({docs or 'sin documento'}), y la hoja {s.mirar} es escaneada"
        f"{'' if lector.ocr else ' (corrida sin OCR)'}."
    )
    if s.tipo == "CRC" or _RE_FORMATO_CRC.search(_plano(texto)):
        detalle += " La CRC del hospital se llena a mano, y la máquina no lee letra a mano."
    else:
        detalle += " Puede ir escrito a mano, o la imagen no se deja leer."
    return detalle + " Mírela en la hoja MIRAR A OJO."


def _documento_parecido(otro: str, pacientes: list[str]) -> tuple[str, int]:
    """El documento del RIPS del que `otro` difiere en una o dos cifras (cambiadas, de más o
    de menos) y en cuántas; («», 0) si ninguno está tan cerca. Con números de menos de 6
    cifras no se mide: cualquier par se parece."""
    cerca = sorted(
        (cae.cifras_distintas(otro, p), p) for p in pacientes if min(len(otro), len(p)) >= 6
    )
    if cerca and cerca[0][0] <= 2:
        return cerca[0][1], cerca[0][0]
    return "", 0


def _otro_documento(f: Factura, s: Soporte, leido: dict, otro: str) -> None:
    """La hoja trae otro documento y no el del RIPS. Si difiere en una o dos cifras y solo lo
    escriben hojas leídas con OCR, es amarillo (DOC_PARECIDO): el OCR leyó mal una cifra.
    Lo propuso Claude (P-339), con la corrida de las 205 del 17-12-2026: en HUS587009 el
    PDE escaneado decía un número con una cifra distinta, y la CRC y la FEV traían el del
    paciente; en HUS587170, la historia escaneada, con dos. En la letra del PDF sigue en
    rojo, con la nota: puede ser un error de digitación, o de un hermano (los gemelos
    pueden tener números seguidos)."""
    pacientes = f.datos.get("pacientes") or []
    nombre = s.ruta.name
    detalle = (
        f"{nombre}: en las primeras hojas el documento es {otro} y el del RIPS es "
        f"{', '.join(pacientes)}."
    )
    parecido, cifras = _documento_parecido(otro, pacientes)
    hojas = leido.get("hojas") or [leido.get("texto") or ""]
    comos = leido.get("como") or [LETRA] * len(hojas)
    con_el = [i for i, texto in enumerate(hojas, 1) if _cifras_iguales(texto, otro)]
    con_ocr = bool(con_el) and all(i <= len(comos) and comos[i - 1] in DE_OCR for i in con_el)
    if parecido and con_ocr:
        s.paciente = "parecido, con OCR"
        f.anotar(AMARILLO, DOC_PARECIDO,
                 f"{nombre}: en las primeras hojas el documento es {otro} y el del RIPS es "
                 f"{parecido}: difieren en {cae._cifras(cifras)}."
                 + (" Esa hoja es escaneada y se leyó con OCR" if len(con_el) == 1
                    else " Esas hojas son escaneadas y se leyeron con OCR")
                 + ": puede ser un error de lectura. Mírelo.",
                 nombre, ", ".join(map(str, con_el)))  # fmt: skip
        return
    if parecido:
        detalle += (
            f" Difieren solo en {cae._cifras(cifras)}: puede ser un error de digitación, o el"
            " documento de un hermano. Mírelo."
        )
    f.anotar(ROJO, OTRO_PACIENTE_PDF, detalle, nombre,
             f"1 a {min(s.paginas, HOJAS_PACIENTE)}")  # fmt: skip


def revisar_soportes(f: Factura, lector: Lector) -> None:
    if not f.soportes:
        f.anotar(ROJO, SIN_SOPORTES, "La carpeta SOPORTES no trae ningún PDF de esta factura.")
        return
    pacientes = f.datos.get("pacientes") or []
    fevs = []
    for s in f.soportes:
        nombre = s.ruta.name
        m = RE_SOPORTE.match(nombre)
        if not m:
            f.anotar(
                ROJO, NOMBRE_MALO, f"{nombre} no sigue <TIPO>_{NIT_HUS}_<factura>.pdf.", nombre
            )
        else:
            s.tipo = m.group("pre").upper()
            if m.group("nit") != NIT_HUS:
                f.anotar(ROJO, NIT_MALO, f"{nombre} trae el NIT {m.group('nit')}.", nombre)
            if s.tipo not in PREFIJOS:
                f.anotar(AMARILLO, TIPO_DESCONOCIDO,
                         f"{nombre}: «{s.tipo}» no está entre los 17 tipos del Anexo Técnico 2;"
                         " el portal puede rechazarlo.", nombre)  # fmt: skip
            if s.tipo == "FEV":
                fevs.append(s)
        leido = lector.primeras(s.ruta)
        s.paginas, s.hojas_ocr, s.error = leido["paginas"], leido["ocr"], leido["error"]
        if s.error:
            f.anotar(ROJO, PDF_DANADO, f"{nombre}: {s.error}.", nombre)
            continue
        if not s.paginas:
            f.anotar(ROJO, PDF_VACIO, f"{nombre} no tiene hojas.", nombre)
            continue
        texto = leido["texto"]
        if pacientes and not _trae_paciente(texto, pacientes) and lector.puede_releer:
            # La segunda mirada: la hoja como se ve, con OCR (ver Lector.con_ocr). Solo
            # puede hallar el documento; si no lo halla, sigue lo de siempre con el texto.
            otra = lector.con_ocr(s.ruta)
            if _trae_paciente(otra["texto"], pacientes):
                s.paciente = "sí, con OCR"
                s.hojas_ocr = max(s.hojas_ocr, otra["ocr"])
                revisar_tipo_documento(f, s, otra)
                revisar_nacimiento(f, s, otra)
                continue
        # La primera hoja escaneada donde no se leyó el documento va a MIRAR A OJO (versión 5).
        escaneadas = [i for i, c in enumerate(leido.get("como") or [], 1) if c in ESCANEADA]
        if not texto.strip():
            s.paciente = "no se leyó"
            s.mirar = escaneadas[0] if escaneadas else 0
            f.anotar(AMARILLO, PACIENTE_NO_HALLADO,
                     f"{nombre}: no se pudo leer el texto de las primeras hojas"
                     f"{'' if lector.ocr else ' (corrida sin OCR)'}"
                     + (f". La hoja {s.mirar} va en MIRAR A OJO." if s.mirar else "."),
                     nombre, "1")  # fmt: skip
            continue
        if not pacientes:
            continue
        if any(_cifras_iguales(texto, p) for p in pacientes):
            s.paciente = "sí"
            revisar_tipo_documento(f, s, leido)
            revisar_nacimiento(f, s, leido)
            continue
        s.paciente = "no"
        _tipo, otro = ade.extraer_documento(texto)
        if otro and not any(_cifras_iguales(otro, p) for p in pacientes):
            _otro_documento(f, s, leido, otro)
        elif escaneadas:
            s.mirar = escaneadas[0]
            f.anotar(AMARILLO, PACIENTE_A_OJO, _detalle_a_ojo(f, s, texto, lector), nombre,
                     str(s.mirar))  # fmt: skip
        else:
            f.anotar(AMARILLO, PACIENTE_NO_HALLADO,
                     f"{nombre}: {_en_las_primeras(s.paginas)} no aparece "
                     f"el documento del RIPS ({', '.join(pacientes)}).", nombre)  # fmt: skip
    if not fevs:
        f.anotar(ROJO, SIN_FEV, "SOPORTES no trae la FEV de esta factura.")
        return
    fev = fevs[0]
    if fev.error or not fev.paginas:
        return
    texto = lector.completo(fev.ruta)
    if not texto.strip():
        f.anotar(AMARILLO, FEV_SIN_LEER, f"{fev.ruta.name}: no se pudo leer.", fev.ruta.name)
        return
    if not re.search(rf"(?<![0-9A-Z]){re.escape(f.numero)}(?![0-9])", _plano(texto)):
        f.anotar(ROJO, FEV_DE_OTRA, f"{fev.ruta.name} no trae el número {f.numero}.",
                 fev.ruta.name)  # fmt: skip
    totales = [a_numero(m.group(1).rstrip(".,")) for m in _RE_TOTAL_FEV.finditer(texto)]
    totales = [t for t in totales if t > 0]
    if not totales:
        f.anotar(INFO, TOTAL_SIN_LEER, f"{fev.ruta.name}: no se halló «VALOR TOTAL».",
                 fev.ruta.name)  # fmt: skip
        return
    total_fev = totales[-1]
    f.datos["total_fev"] = total_fev
    if "total_rips" in f.datos:
        rips, mod = f.datos["total_rips"], f.datos.get("moderador_rips", 0.0)
        if abs(total_fev - rips) > 1 and abs(total_fev - (rips - mod)) > 1:
            f.anotar(AMARILLO, TOTAL_DISTINTO,
                     f"La FEV dice {_pesos(total_fev)} y el RIPS suma {_pesos(rips)}"
                     + (f" (con {_pesos(mod)} de cuota moderadora o copago)" if mod else "")
                     + ".", fev.ruta.name)  # fmt: skip


def _pesos(valor: float) -> str:
    return "$" + f"{valor:,.0f}".replace(",", ".")


# ─── Las autorizaciones (NE-14 y NE-17) ──────────────────────────────────────

_RE_NUM_SOLICITUD = re.compile(r"No\.?\s*Solicitud\s*:?\s*(\d{2,10})", re.I)
_RE_FECHA_HORA = re.compile(
    r"Fecha\s+y\s+hora\s*:?\s*(\d{1,2}/\d{1,2}/\d{4}(?:\s+\d{1,2}:\d{2})?)", re.I
)
# La tabla del Anexo 3: «129A02 / 7,0000 / INTERNACION…», en renglones o en uno solo (OCR).
_RE_PIDE = re.compile(r"(?<![\w-])(\d{3}[A-Z]\d{2}|\d{6}|[A-Z]\d{5})\s+(\d{1,4})[.,]\d{2,4}(?!\d)")
_RE_PERIODO = re.compile(r"\bDEL\s+(\d{1,2}/\d{1,2}/\d{4})\s+AL\s+(\d{1,2}/\d{1,2}/\d{4})", re.I)
_RE_ANEXO3_ASUNTO = re.compile(r"\b(?:AT3|ANEXO\s*3)\b.*$", re.I | re.M)
_RE_FECHA_CORREO = re.compile(
    r"\d{1,2}\s+de\s+[a-záéíóú]+\s+de\s+\d{4}\s+a\s+las\s+\d{1,2}:\d{2}", re.I
)
# Qué se pidió, según el asunto del correo. Solo se copia esto: el resto del asunto
# trae el nombre y el documento del paciente.
_MOTIVOS_ANEXO3 = (
    "CAMBIO DE ESTANCIA", "CAMBIO ESTANCIA", "PRORROGA", "INGRESO", "EGRESO",
    "PROCEDIMIENTO", "CIRUGIA", "TRASLADO", "AMPLIACION", "CONTINUIDAD", "UCI",
)  # fmt: skip


def _motivo(texto: str) -> str:
    plano = _plano(texto)
    return next((m for m in _MOTIVOS_ANEXO3 if re.search(rf"\b{m}\b", plano)), "")


def leer_solicitudes(texto_pde: str) -> list[dict]:
    """Las solicitudes del Anexo 3 y los correos con que se mandaron, hoja por hoja.
    Son la prueba de que se pidió; no son autorizaciones (NE-17). La hoja que sigue a
    una solicitud (la firma, sin número ni tabla) no se cuenta aparte."""
    out = []
    for archivo, n, hoja in cae.hojas_de(texto_pde):
        if cae._RE_SOLICITUD.search(hoja):
            num = _RE_NUM_SOLICITUD.search(hoja)
            fecha = _RE_FECHA_HORA.search(hoja)
            pide = [{"cod": c, "cant": float(q)} for c, q in _RE_PIDE.findall(hoja)]
            if not pide:
                pide = [fila for _pos, fila in cae.filas_de_tabla(hoja)]
            if not (num or fecha or pide):
                continue
            periodo = _RE_PERIODO.search(hoja)
            out.append({"tipo": "SOLICITUD (ANEXO 3)", "archivo": archivo, "hoja": n,
                        "numero": num.group(1) if num else "",
                        "fecha": fecha.group(1) if fecha else "",
                        "periodo": f"del {periodo.group(1)} al {periodo.group(2)}" if periodo else "",
                        "motivo": _motivo(hoja[periodo.end():periodo.end() + 60]) if periodo else "",
                        "pide": pide,
                        "texto": "; ".join(f"{x['cod']} ×{cae._num(x['cant'])}" for x in pide)})  # fmt: skip
            continue
        asunto = _RE_ANEXO3_ASUNTO.search(hoja)
        fechas = [re.sub(r"\s+", " ", f) for f in _RE_FECHA_CORREO.findall(hoja)]
        if asunto and fechas:
            sigla = "AT3" if "AT3" in asunto.group(0).upper() else "ANEXO 3"
            motivo = _motivo(asunto.group(0))
            out.append({"tipo": "CORREO DEL ANEXO 3", "archivo": archivo, "hoja": n,
                        "numero": "", "fecha": " | ".join(dict.fromkeys(fechas)), "periodo": "",
                        "motivo": motivo, "pide": [],
                        "texto": f"Asunto: {sigla} {motivo or '(sin el motivo en el asunto)'}"})  # fmt: skip
    return out


def _de_la_solicitud(x: dict, sol: dict) -> str:
    """«129A02 ×7 (sol. 2936 del 25/11/2026, del 24/11/2026 al 30/11/2026, hoja 53)»."""
    partes = [
        f"sol. {sol['numero'] or '?'}" + (f" del {sol['fecha'].split()[0]}" if sol["fecha"] else "")
    ]
    if sol.get("periodo"):
        partes.append(sol["periodo"])
    partes.append(f"hoja {sol['hoja']}")
    return f"{x['cod']} ×{cae._num(x['cant'])} ({', '.join(partes)})"


def es_estancia(servicio: dict) -> bool:
    return servicio.get("grupo") == "otrosServicios" and bool(
        cae._RE_COD_ESTANCIA.match(cae._norm_cod(servicio.get("cod")))
    )


def _valor(s: dict) -> float:
    return a_numero(s.get("valor"))


def revisar_autorizaciones(f: Factura, rips: dict | None, lector: Lector) -> None:
    if rips is None:
        return
    servicios = cae.servicios_del_rips(rips)
    pdes = [s.ruta for s in f.soportes if s.tipo == "PDE" and not s.error]
    esperadas = {s["aut9"] for s in servicios if s["aut9"]}
    texto = lector.pde(pdes) if pdes else ""
    registros = cae.leer_autorizaciones_pde(texto, esperadas) if texto else []
    halladas = {r["aut"] for r in registros if r["aut"]}
    otras: list[str] = []
    # Se relee (más fino y más lento) solo si falta algo del RIPS, como en el cruce.
    if (
        pdes
        and lector.ocr
        and (esperadas - halladas or any(r["aut"] and not r["servicios"] for r in registros))
    ):
        otras = [lector.pde(pdes, n) for n in cae.RELECTURAS]
        registros = cae.leer_autorizaciones_pde(texto, esperadas, otras)  # fmt: skip
    f.solicitudes = leer_solicitudes(texto) if texto else []
    # La hoja del Anexo 3 trae una tabla y dice «AUTORIZACIÓN DE SERVICIOS»: el lector la
    # toma por una autorización sin número. No lo es: es lo que el hospital pidió.
    hojas_solicitud = {(a, n) for a, n, h in cae.hojas_de(texto) if cae._RE_SOLICITUD.search(h)}
    registros = [
        r for r in registros if r["aut"] or (r["archivo"], r["hojas"][0]) not in hojas_solicitud
    ]
    f.registros = registros
    pde_leido = any(r["aut"] for r in registros)
    sin_verificar = ""
    if pdes and not pde_leido and any(cae._RE_SOLICITUD.search(t) for t in [texto, *otras] if t):
        sin_verificar = cae.SOLO_SOLICITUD
    if not pdes and esperadas:
        f.anotar(AMARILLO, SIN_PDE,
                 f"El RIPS cita {len(esperadas)} autorización(es) y SOPORTES no trae el PDE.")  # fmt: skip
    filas, hallazgos = cae.cruzar(servicios, registros, pde_leido, sin_verificar)
    otro = cae.documento_distinto(servicios, registros)
    if otro:
        f.anotar(ROJO, cae.OTRO_PACIENTE, otro, ",".join(p.name for p in pdes))
    archivo_pde = ", ".join(p.name for p in pdes)
    for h in hallazgos:
        if h["tipo"] == cae.OTRO_SERVICIO and not h["cod"]:
            continue  # el registro de urgencias u hospitalización: su autorización es la del ingreso
        if h["tipo"] == cae.SIN_AUT_RIPS and es_estancia(h):
            continue  # la estancia sin número la cuenta _revisar_estancia, día por día (NE-17)
        nivel = NIVEL_DEL_CRUCE.get(h["tipo"], ROJO if h["grave"] else AMARILLO)
        que = f"{h['cod']} " if h["cod"] else ""
        numero = cae.aut9(h["aut"]) or (h["aut"] if h["tipo"] == cae.PDE_SIN_USAR else "")
        aut = f"autorización {numero}: " if numero else ""
        f.anotar(nivel, h["tipo"], f"{que}{aut}{h['detalle']}".strip(), archivo_pde,
                 _hojas_de(registros, numero))  # fmt: skip
    f.servicios = filas
    _revisar_estancia(f, filas, registros, archivo_pde)


def _hojas_de(registros: list[dict], aut: str) -> str:
    hojas = sorted({h for r in registros if aut and r["aut"] == aut for h in r["hojas"]})
    return ", ".join(str(h) for h in hojas)


def _revisar_estancia(f: Factura, filas: list[dict], registros: list[dict], archivo: str) -> None:
    """NE-17: la estancia sin autorización va en rojo siempre, y se cuentan los días."""
    por_codigo: dict[str, list[dict]] = defaultdict(list)
    for s in filas:
        if es_estancia(s):
            por_codigo[cae._norm_cod(s["cod"])].append(s)
    pedidos: dict[str, list[str]] = defaultdict(list)
    for sol in f.solicitudes:
        for x in sol["pide"]:
            if cae._RE_COD_ESTANCIA.match(cae._norm_cod(x["cod"])):
                pedidos[cae._norm_cod(x["cod"])].append(_de_la_solicitud(x, sol))
    for cod, lineas in sorted(por_codigo.items()):
        cobrados = sum(s["cant"] for s in lineas)
        autorizado = 0.0
        auts, hojas = [], set()
        for r in registros:
            for x in r["servicios"]:
                if r["aut"] and cae.mismo_codigo(x["cod"], cod) and x["cant"] is not None:
                    autorizado += x["cant"]
                    auts.append(f"{r['aut']} ({cae._num(x['cant'])})")
                    hojas.update(r["hojas"])
        con_aut = sum(s["cant"] for s in lineas if s["estado"] == cae.OK)
        malas = [s for s in lineas if s["estado"] != cae.OK]
        otros_pedidos = sorted(c for c in pedidos if c != cod and c not in por_codigo)
        f.estancia.append({"codigo": cod, "cobrados": cobrados, "con_aut": con_aut,
                           "autorizado_pde": autorizado, "sin_aut": max(cobrados - con_aut, 0.0),
                           "valor_sin": sum(_valor(s) for s in malas),
                           "autorizaciones": ", ".join(dict.fromkeys(auts)) or "ninguna",
                           "pedido": "; ".join(pedidos.get(cod, [])) or "no se halló",
                           "otros_pedidos": "; ".join(x for c in otros_pedidos for x in pedidos[c])})  # fmt: skip
        # Lo demás (otro número, más días de los autorizados) ya lo dijo el cruce.
        sin_numero = [s for s in malas if s["estado"] == cae.SIN_AUT_RIPS]
        if not sin_numero:
            continue
        dias = sum(s["cant"] for s in sin_numero)
        detalle = (
            f"{cod}: el RIPS cobra {cae._num(cobrados)} día(s) de estancia y {cae._num(dias)} van"
            f" sin número de autorización ({_pesos(sum(_valor(s) for s in sin_numero))})."
        )
        lista = ", ".join(dict.fromkeys(auts))
        if autorizado > con_aut:
            detalle += (
                f" El PDE autoriza {cae._num(autorizado)} día(s) de este código ({lista}), y el"
                f" RIPS usa {cae._num(con_aut)}: si son estos días, basta con ponerles el número."
            )
        elif autorizado:
            detalle += (
                f" El PDE autoriza {cae._num(autorizado)} día(s) de este código ({lista}), ya"
                " cobrados con su número."
            )
        else:
            detalle += " El PDE no trae ninguna autorización de este código."
        if pedidos.get(cod):
            detalle += f" Se pidió en el Anexo 3: {'; '.join(pedidos[cod])}."
        if otros_pedidos:
            detalle += (
                " En el Anexo 3 se pidió otra estancia que el RIPS no cobra: "
                + "; ".join(x for c in otros_pedidos for x in pedidos[c])
                + "."
            )
        f.anotar(ROJO, ESTANCIA_SIN_AUT, detalle, archivo, ", ".join(str(h) for h in sorted(hojas)))


# ─── La revisión de un envío ─────────────────────────────────────────────────


def revisar_factura(f: Factura, lector: Lector) -> None:
    rips = revisar_rips(f)
    revisar_cuv(f)
    revisar_soportes(f, lector)
    revisar_autorizaciones(f, rips, lector)
    orden = {ROJO: 0, AMARILLO: 1, INFO: 2}
    f.hallazgos.sort(key=lambda h: orden.get(h.nivel, 3))


def revisar_envio(carpeta: Path, lector: Lector, avisar=print) -> Envio:
    env = inventario(carpeta)
    n = len(env.facturas)
    avisar(f"  {env.nombre}: {n} factura(s). Revisando...")
    inicio = time.time()
    for i, f in enumerate(env.facturas.values(), 1):
        t0 = time.time()
        revisar_factura(f, lector)
        lector.guardar()
        pasado = time.time() - inicio
        falta = pasado / i * (n - i)
        avisar(
            f"    {i}/{n} {f.numero}: {f.veredicto} ({f.rojos} rojo(s), {f.amarillos} amarillo(s))"
            f" — {time.time() - t0:.0f} s; faltan unos {falta / 60:.1f} min"
        )
    return env


# ─── El Excel ────────────────────────────────────────────────────────────────

_COLOR = {ROJO: "F8CBAD", AMARILLO: "FFF2CC", INFO: "D9D9D9", LISTA: "E2EFDA", RETENIDA: "F8CBAD"}


def celda(valor):
    """Lo que Excel no deja escribir en una celda (letras de control) se quita, y el texto
    se corta a 32.000 letras (el tope de una celda es 32.767). El 17-12-2026 la corrida de
    las 205 facturas de NUEVA EPS leyó todo y se cayó al escribir el Excel: el texto de un
    PDE escaneado traía una de esas letras invisibles (IllegalCharacterError)."""
    if not isinstance(valor, str):
        return valor
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    return ILLEGAL_CHARACTERS_RE.sub("", valor)[:32000]


def _hoja(wb, nombre: str, cabecera: list[str], anchos: list[int], filas: list[list],
          color_col: int | None = None, colores: dict | None = None):  # fmt: skip
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.properties import PageSetupProperties

    ws = wb.create_sheet(nombre)
    ws.append([celda(x) for x in cabecera])
    borde = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = borde
    for fila in filas:
        ws.append([celda(x) for x in fila])
        actual = ws[ws.max_row]
        color = (colores or _COLOR).get(str(fila[color_col])) if color_col is not None else None
        for c in actual:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = borde
            if color:
                c.fill = PatternFill("solid", fgColor=color)
    for i, ancho in enumerate(anchos, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = ancho
    ws.freeze_panes = "A2"
    if filas:
        ws.auto_filter.ref = ws.dimensions
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    return ws


# ─── MIRAR A OJO: la imagen de la hoja escaneada ─────────────────────────────
# La CRC del hospital se llena a mano: «Yo ___ Identificado con T.I ___ C.C ___ / Otro ___
# Cual? ___ No. ___ de ___, / con dirección de residencia ___». El recorte va del renglón
# del nombre al de la dirección: trae el nombre, las casillas del tipo y el número. Si la
# hoja no trae esos rótulos en sus letras (o viene girada), va la hoja entera, en pequeño.
DPI_RECORTE, DPI_HOJA_ENTERA = 150, 90
ANCHO_MAX, ALTO_MAX = 760, 540  # en píxeles: Excel no deja un renglón de más de 409 puntos


def _caja_del_paciente(pg):
    """El rectángulo del bloque del paciente en la CRC del hospital, o None."""
    import fitz

    palabras = sorted(pg.get_text("words"), key=lambda w: (w[1], w[0]))
    arriba = next((w for w in palabras if _plano(w[4]).startswith("IDENTIFICAD")), None)
    if arriba is None:
        return None
    abajo = next(
        (w for w in palabras if _plano(w[4]).startswith("RESIDENCIA") and w[1] > arriba[3]), None
    )
    if abajo is None:
        return None
    alto = max(arriba[3] - arriba[1], 8.0)
    r = pg.rect
    caja = fitz.Rect(
        r.x0 + r.width * 0.02,
        max(r.y0, arriba[1] - 1.6 * alto),
        r.x1 - r.width * 0.02,
        min(r.y1, abajo[1] - 0.1 * alto),
    )
    return caja if caja.height > alto else None


def imagen_para_mirar(ruta: Path, hoja: int) -> tuple[bytes, str]:
    """(PNG en grises, qué muestra) de la hoja escaneada: el bloque del paciente de la CRC
    si se hallan sus rótulos; si no, la hoja entera."""
    import fitz

    doc = fitz.open(str(ruta))
    try:
        pg = doc.load_page(hoja - 1)
        caja = None if pg.rotation else _caja_del_paciente(pg)
        if caja is not None:
            pix = pg.get_pixmap(dpi=DPI_RECORTE, clip=caja, colorspace=fitz.csGRAY)
            return pix.tobytes("png"), "el renglón del paciente"
        pix = pg.get_pixmap(dpi=DPI_HOJA_ENTERA, colorspace=fitz.csGRAY)
        return pix.tobytes("png"), "la hoja entera"
    finally:
        doc.close()


def _hoja_mirar(wb, facturas: list[Factura], max_imagenes: int | None = None):
    """La hoja MIRAR A OJO: una fila por hoja escaneada donde la máquina no leyó el
    documento del paciente, con su imagen al lado del documento del RIPS. Con
    `max_imagenes`, solo las primeras llevan la imagen (cientos harían el Excel muy
    pesado); las demás dicen qué hoja abrir en el PDF."""
    filas = [(f, s) for f in facturas for s in f.soportes if s.mirar]
    datos = []
    for f, s in filas:
        crc = s.tipo == "CRC"
        datos.append([
            f.numero, s.ruta.name, s.mirar,
            ", ".join(f"{t} {n}".strip() for t, n in f.datos.get("documentos") or []),
            "¿El número escrito a mano es el del RIPS? ¿Marcaron el tipo (T.I, C.C u Otro)?"
            if crc else "¿El documento del paciente que se ve es el del RIPS?",
            "",
        ])  # fmt: skip
    ws = _hoja(wb, "MIRAR A OJO",
               ["Factura", "Archivo", "Hoja", "Documento en el RIPS", "Qué mirar", "Imagen"],
               [14, 30, 6, 18, 34, 110], datos)  # fmt: skip
    ws.auto_filter.ref = None  # las imágenes no se mueven con el filtro: mejor sin filtro
    try:
        from openpyxl.drawing.image import Image as ImagenExcel
    except ImportError:
        ImagenExcel = None
    for fila, (_f, s) in enumerate(filas, 2):
        if max_imagenes is not None and fila - 1 > max_imagenes:
            ws.cell(fila, 6, f"(sin imagen: el Excel trae las primeras {max_imagenes}; abra el PDF"
                             f" en la hoja {s.mirar})")  # fmt: skip
            continue
        try:
            if ImagenExcel is None:
                raise ImportError("falta Pillow")
            png, que = imagen_para_mirar(s.ruta, s.mirar)
            img = ImagenExcel(io.BytesIO(png))
        except Exception as e:  # noqa: BLE001
            ws.cell(fila, 6, f"(no se pudo sacar la imagen: {type(e).__name__}; abra el PDF)")
            continue
        escala = min(1.0, ANCHO_MAX / img.width, ALTO_MAX / img.height)
        img.width, img.height = int(img.width * escala), int(img.height * escala)
        ws.add_image(img, f"F{fila}")
        ws.row_dimensions[fila].height = img.height * 0.75 + 6
        ws.cell(fila, 5).value = f"{ws.cell(fila, 5).value} (La imagen es {que}.)"
    return ws


LEEME = [
    "QUÉ ES: la revisión previa de un envío de NUEVA EPS antes de radicarlo en FACTRAMED.",
    "La pidió Yesid el 16-12-2026 (NE-12 a NE-18 de docs/DECISIONES_DEL_AUDITOR.md, 5.20).",
    "La hizo tools/revision_previa_nueva_eps.py. Solo leyó la carpeta del envío; no cambió nada.",
    "",
    "CÓMO SE LEE:",
    "- LISTA: sin rojos. El robot la radica. El amarillo no retiene: es para mirar.",
    "- RETENIDA: con al menos un rojo. No se sube; se corrige y va en un lote posterior (NE-16).",
    "- Cada hallazgo dice el archivo y, cuando se sabe, la hoja del PDF.",
    "",
    "LAS HOJAS:",
    "- RESUMEN: una fila por factura, con su veredicto.",
    "- HALLAZGOS: lo que no cuadra, en rojo, amarillo o gris (informativo), y qué hacer.",
    "- MIRAR A OJO: la imagen de cada hoja escaneada donde la máquina no leyó el documento",
    "  del paciente, al lado del documento del RIPS. La CRC del hospital se llena a mano, y",
    "  la letra a mano no la lee ninguna máquina: se compara a ojo (versión 5).",
    "- ESTANCIA: los días cobrados de cada código de estancia contra los autorizados (NE-17).",
    "- AUTORIZACIONES PDE: lo que autoriza cada número de autorización del PDE.",
    "- SOLICITUDES ANEXO 3: lo que pidió el hospital y los correos con que se mandó.",
    "  Son prueba de que se pidió; no son autorizaciones (NE-17).",
    "- SERVICIOS RIPS: cada renglón del RIPS con su autorización y cómo quedó en el cruce.",
    "- SOPORTES: cada PDF, su tipo, sus hojas, cuántas de las 3 primeras se leyeron con OCR",
    "  (el del robot o el que trae el escáner), si trae el documento del paciente y con qué",
    "  tipo (CC, TI, RC…) lo escribe, al lado del tipo que dice el RIPS.",
    "- AVISOS CUV: las notificaciones del Ministerio en el ResultadosDoker.",
    "- SIN FACTURA: archivos del envío que no se suben (no dicen de qué factura son).",
    "",
    "LAS REGLAS:",
    "- El cruce de autorizaciones es el de la sección 5.15 (CA-01 y CA-02).",
    "- La estancia sin autorización va en rojo siempre, aunque el PDE no traiga ninguna (NE-17).",
    "- La autorización del PDE que el RIPS no usa va en amarillo, para decidir.",
    "- El RIPS en .txt no es error: el robot sube una copia .json (NE-18).",
    "- FACTRAMED solo recibe atenciones desde el 01-09-2025 (aviso del portal).",
    "- El tipo y el número de documento del paciente tienen que ser los mismos en el RIPS",
    "  y en cada PDF (lo pidió Yesid el 16-12-2026). El PDF que escribe otro tipo junto al",
    "  número va en rojo; si la hoja que lo dice se leyó con OCR (el del robot o el que trae",
    "  el escáner) o el PDF trae también el del RIPS, en amarillo. El hallazgo dice la hoja.",
    "  Lo propuso Claude (P-332) mientras Yesid decide.",
    "- La lista de chequeo de la factura del HUS (GFI-FAC-FO-04) es interna: si escribe otro",
    "  tipo, va en amarillo y no frena la radicación (Yesid, 16-12-2026, NE-20).",
    "- El RIPS con dos tipos para el mismo número va en rojo; con más de un paciente, en",
    "  amarillo (P-332).",
    "- Si el documento no aparece en las letras del PDF, se vuelve a mirar la hoja con OCR",
    "  (el dato puede ir en una imagen pegada sobre la hoja): «sí, con OCR».",
    "",
    "LO QUE NO SE PUEDE ASEGURAR:",
    "- Lo leído con OCR puede traer errores: el amarillo de «no se halló» puede ser del OCR.",
    "- Las letras que trae un PDF escaneado son el OCR del escáner, no lo que se ve: el robot",
    "  las cuenta como OCR. La letra a mano no la lee ni ese OCR ni el del robot.",
    "- El documento del paciente se busca en las primeras 3 hojas de cada PDF.",
    "- El tipo solo se compara donde el PDF lo escribe pegado al número del paciente. Si no",
    "  lo escribe, la hoja SOPORTES dice «no lo escribe».",
]


def guardar_libro(wb, ruta: Path, avisar=print) -> Path:
    """Guarda el Excel. Si el de la misma fecha está abierto en Excel, Windows no deja
    reemplazarlo: entonces lo deja al lado, con la hora, y lo dice. Sin esto, un Excel
    abierto tumbaba la corrida al final, ya con todo revisado (16-12-2026: Yesid
    miraba el de la primera corrida mientras se preparaba la segunda)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Con el número del proceso: dos ventanas que terminan a la vez no pisan el mismo.
    temporal = ruta.with_name(f"{ruta.stem}.{os.getpid()}.tmp.xlsx")
    wb.save(temporal)
    try:
        temporal.replace(ruta)
        return ruta
    except PermissionError:
        otra = ruta.with_name(f"{ruta.stem}_{datetime.now():%H%M%S}.xlsx")
        temporal.replace(otra)
        avisar(
            f"   OJO: {ruta.name} está abierto en Excel y no se puede reemplazar. "
            f"Esta vez quedó como {otra.name}."
        )
        return otra


def escribir_excel(env: Envio, salida: Path, hoy: date | None = None, avisar=print) -> Path:
    from openpyxl import Workbook

    hoy = hoy or date.today()
    salida.mkdir(parents=True, exist_ok=True)
    ruta = salida / f"REVISION_PREVIA_NUEVA_EPS_{env.nombre}_{hoy:%d%m%Y}.xlsx"
    wb = Workbook()
    wb.remove(wb.active)
    facturas = list(env.facturas.values())
    resumen = []
    for f in facturas:
        primero = next((h for h in f.hallazgos if h.nivel == ROJO), None)
        desde, hasta = f.datos.get("fecha_desde"), f.datos.get("fecha_hasta")
        resumen.append([
            f.numero, f.veredicto, f.rojos, f.amarillos, f.datos.get("total_rips", ""),
            f.datos.get("total_fev", ""),
            ", ".join(f"{t} {n}".strip() for t, n in f.datos.get("documentos") or []),
            f"{desde:%d-%m-%Y} a {hasta:%d-%m-%Y}" if desde and hasta else "",
            len(f.soportes), f"{primero.tipo}: {primero.detalle}" if primero else "",
        ])  # fmt: skip
    ws = _hoja(wb, "RESUMEN",
               ["Factura", "Veredicto", "Rojos", "Amarillos", "Valor RIPS", "Valor FEV",
                "Documento del paciente", "Atención", "PDF", "Primer rojo"],
               [14, 11, 7, 10, 14, 14, 18, 24, 6, 80], resumen, color_col=1)  # fmt: skip
    for fila in ws.iter_rows(min_row=2, min_col=5, max_col=6):
        for c in fila:
            c.number_format = "#,##0"
    total_listas = sum(f.datos.get("total_rips", 0) for f in env.listas)
    ws.append([])
    ws.append(["Envío", env.nombre, "", "", "Carpeta", str(env.carpeta)])
    ws.append(["Facturas", len(facturas), "", "", "Listas", len(env.listas)])
    ws.append(["Retenidas", len(env.retenidas), "", "", "Valor de las listas", total_listas])
    ws.cell(ws.max_row, 6).number_format = "#,##0"
    ws.append(["Revisado", datetime.now().strftime("%d-%m-%Y %H:%M"), "", "", "Versión", VERSION])
    hojas_de_detalle(wb, facturas)
    _hoja(
        wb,
        "SIN FACTURA",
        ["Archivo", "Por qué no se sube"],
        [60, 50],
        [[str(p.relative_to(env.carpeta)), por_que] for p, por_que in env.sueltos],
    )
    hoja = wb.create_sheet("LEEME")
    for renglon in LEEME:
        hoja.append([renglon])
    hoja.column_dimensions["A"].width = 110
    return guardar_libro(wb, ruta, avisar)


def hojas_de_detalle(wb, facturas: list[Factura], max_imagenes: int | None = None) -> None:
    """Las hojas del detalle, de HALLAZGOS a AVISOS CUV. Las usa también
    verificar_glosas_nueva_eps.py, con las facturas de su Excel."""
    _hoja(wb, "HALLAZGOS",
          ["Factura", "Nivel", "Tipo", "Detalle", "Archivo", "Hoja", "Qué hacer"],
          [14, 10, 30, 80, 34, 8, 45],
          [[h.factura, h.nivel, h.tipo, h.detalle, h.archivo, h.pagina, h.que_hacer]
           for f in facturas for h in f.hallazgos], color_col=1)  # fmt: skip
    _hoja_mirar(wb, facturas, max_imagenes)
    _hoja(wb, "ESTANCIA",
          ["Factura", "Código", "Días cobrados", "Días con autorización", "Autorizados en el PDE",
           "Días sin autorizar", "Valor sin autorizar", "Autorizaciones del PDE",
           "Pedido en el Anexo 3", "Otra estancia pedida"],
          [14, 10, 9, 12, 12, 10, 14, 30, 45, 40],
          [[f.numero, e["codigo"], e["cobrados"], e["con_aut"], e["autorizado_pde"],
            e["sin_aut"], e["valor_sin"], e["autorizaciones"], e["pedido"], e["otros_pedidos"]]
           for f in facturas for e in f.estancia])  # fmt: skip
    usadas = {(f.numero, s["aut9"]) for f in facturas for s in f.servicios if s.get("aut9")}
    _hoja(wb, "AUTORIZACIONES PDE",
          ["Factura", "Autorización", "Fecha", "Archivo", "Hojas", "Qué autoriza", "La usa el RIPS"],
          [14, 14, 12, 34, 10, 70, 10],
          [[f.numero, r["aut"] or "(no se leyó)", r.get("fecha", ""), r["archivo"],
            ", ".join(str(h) for h in r["hojas"]),
            "; ".join(f"{x['cod']} ×{cae._num(x['cant'])} {x.get('desc', '')}".strip()
                      for x in r["servicios"]),
            "sí" if (f.numero, r["aut"]) in usadas else "no"]
           for f in facturas for r in f.registros])  # fmt: skip
    _hoja(wb, "SOLICITUDES ANEXO 3",
          ["Factura", "Qué es", "Archivo", "Hoja", "Número", "Fecha", "Periodo", "Motivo",
           "Lo que pide o el asunto"],
          [14, 20, 34, 6, 10, 30, 26, 20, 60],
          [[f.numero, x["tipo"], x["archivo"], x["hoja"], x["numero"], x["fecha"],
            x.get("periodo", ""), x.get("motivo", ""), x["texto"]]
           for f in facturas for x in f.solicitudes])  # fmt: skip
    _hoja(wb, "SERVICIOS RIPS",
          ["Factura", "Grupo", "Código", "Nombre", "Cantidad", "Valor", "Fecha", "Autorización",
           "Estado", "Detalle"],
          [14, 14, 10, 30, 8, 12, 18, 14, 30, 70],
          [[f.numero, s["grupo"], s["cod"], s.get("nombre", ""), s["cant"], a_numero(s.get("valor")),
            s.get("fecha", ""), s.get("autoriz", ""), s["estado"], s.get("detalle", "")]
           for f in facturas for s in f.servicios])  # fmt: skip
    _hoja(wb, "SOPORTES",
          ["Factura", "Archivo", "Tipo", "Hojas", "Hojas con OCR (de las 3 primeras)", "MB",
           "Trae el documento del paciente", "Tipo de documento junto al número",
           "Tipo de documento en el RIPS", "Fecha de nacimiento que escribe",
           "Fecha de nacimiento en el RIPS", "Problema"],
          [14, 40, 6, 7, 12, 7, 14, 14, 12, 14, 12, 40],
          [[f.numero, s.ruta.name, s.tipo, s.paginas, s.hojas_ocr,
            round(_tamano(s.ruta) / 1048576, 2), s.paciente, s.tipo_doc,
            ", ".join(sorted({t for t, _n in f.datos.get("documentos") or [] if t})),
            s.nacimiento,
            ", ".join(f"{d:%d-%m-%Y}" for d in sorted(f.datos.get("nacimientos") or ())),
            s.error]
           for f in facturas for s in f.soportes])  # fmt: skip
    _hoja(wb, "AVISOS CUV",
          ["Factura", "Clase", "Código", "Descripción", "Fuente", "Veces", "Observaciones"],
          [14, 14, 9, 60, 16, 7, 80],
          [[f.numero, a["clase"], a["codigo"], a["descripcion"], a["fuente"], a["veces"],
            a["observaciones"]] for f in facturas for a in f.avisos_cuv])  # fmt: skip


def _tamano(ruta: Path) -> int:
    try:
        return ruta.stat().st_size
    except OSError:
        return 0


def carpeta_salida_por_defecto(hoy: date | None = None) -> Path:
    hoy = hoy or date.today()
    raiz = RAIZ_CARTERA if RAIZ_CARTERA.is_dir() else Path.home() / "Documents"
    return raiz / f"RADICACION NUEVA EPS {hoy:%d-%m-%Y}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Revisión previa de NUEVA EPS, envío por envío.")
    ap.add_argument("--carpeta", required=True, help="Un ENV-… o la carpeta que los contiene.")
    ap.add_argument("--salida", default="", help="Dónde dejar los Excel (fuera del repositorio).")
    ap.add_argument("--envio", nargs="*", default=[], help="Solo estos envíos (ENV-241772 …).")
    ap.add_argument("--sin-ocr", action="store_true", help="Más rápido: no lee lo escaneado.")
    args = ap.parse_args(argv)
    base = Path(args.carpeta)
    if not base.is_dir():
        print(f"[ERROR] No encuentro la carpeta: {base}")
        return 2
    salida = Path(args.salida) if args.salida else carpeta_salida_por_defecto()
    ade._silenciar_mupdf()
    print("=" * 70)
    print("  REVISIÓN PREVIA NUEVA EPS — lo que se va a radicar, envío por envío")
    print("=" * 70)
    print(f"  Carpeta (solo se lee): {base}")
    print(f"  Los Excel quedan en:  {salida}")
    if not args.sin_ocr and not ade._lang_ocr():
        print("  [OJO] No hay OCR (Tesseract): lo escaneado queda sin leer y sale en amarillo.")
    faltan = cae.catalogos_que_faltan()
    if faltan:
        print(
            f"  [OJO] Falta el catálogo CUPS ({', '.join(faltan)}): un código mal leído por el "
            "OCR no se reconoce por su descripción y puede salir en rojo."
        )
    envios = buscar_envios(base)
    pedidos = {nombre_envio(e) for e in args.envio}
    if pedidos:
        envios = [e for e in envios if nombre_envio(e.name) in pedidos]
    if not envios:
        print("  No hallé carpetas ENV-… con RIPS\\ o SOPORTES\\.")
        return 1
    print(f"  Envíos: {len(envios)}")
    lector = Lector(salida, ocr=not args.sin_ocr)
    for carpeta in envios:
        env = revisar_envio(carpeta, lector)
        ruta = escribir_excel(env, salida)
        print(f"  {env.nombre}: {len(env.listas)} lista(s), {len(env.retenidas)} retenida(s).")
        print(f"  Excel: {ruta}")
    lector.guardar()
    print("  Listo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
