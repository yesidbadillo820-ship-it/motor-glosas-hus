"""Las facturas expedidas, leídas del servidor de facturación electrónica (net22).

Yesid, 04-11-2026 (RF-01): «Informe completo con net22: Procede a incorporar la
lectura de net22 entendiendo los nombres de la DIAN y del validador (CUV).
Extrae la entidad del XML, crúzala por NIT con nuestra base y unifica el
recorrido completo de la factura (expedida, en Y:, radicada,
glosada/devuelta/ratificada). El tiempo extra de lectura en segundo plano es
aceptable si nos da la trazabilidad completa».

CÓMO ES DE VERDAD net22. Lo mostró la revisión de octubre del 04-11-2026 (el CSV
del radicador, 14.458 facturas):

    \\\\172.16.32.83\\factura_electronica_net22\\<AAAAMM>\\FACTURAS_SALUD\\HUS571114\\
        fv0900006037…pdf    la factura (representación gráfica)
        fv0900006037…xml    la factura electrónica (Invoice de la DIAN)
        ad0900006037…xml    el documento adjunto (AttachedDocument): el XML que
                            se le envía a la entidad
        ar0900006037…xml    la respuesta de la DIAN (ApplicationResponse)
        RIPS\\
            HUS571114.json  (o Rips_…) el RIPS
            EnvioDoker…json lo que se mandó al validador del Ministerio
            ResultadosDoker…json  el resultado del validador: el CUV

QUÉ SE LEE DEL XML. Solo la cabecera de la factura, en los primeros 256 KB: el
número, la fecha de expedición (`IssueDate`), el NIT y el nombre de quien compra
(`AccountingCustomerParty`) y el total a pagar (`PayableAmount`). Las extensiones
de la DIAN (la firma) van antes y se saltan. Lo que no aparece no se inventa: el
campo queda vacío.

CUÁNTO CUESTA. Un listado por factura y otro por su carpeta RIPS (miles por mes,
por la red, en hilos), y el XML una sola vez: lo leído se guarda en
`data/net22_facturas.json` y la próxima vez solo se abre lo nuevo o lo que
cambió.
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Callable, Iterable, Optional

logger = logging.getLogger("motor_glosas.net22_facturas")

CARPETA_FACTURAS = "FACTURAS_SALUD"
_TOPE_XML = 256 * 1024
_RE_CARPETA_FACTURA = re.compile(r"^HUS0*(\d+)$", re.IGNORECASE)
_P = r"(?:\w+:)?"
_RE_EXTENSIONES = re.compile(
    rf"<{_P}UBLExtensions\b.*?</{_P}UBLExtensions>", re.IGNORECASE | re.DOTALL
)
_RE_NUMERO = re.compile(
    rf"<{_P}Invoice\b[^>]*>.*?<{_P}ID\b[^>]*>([^<]+)</{_P}ID>", re.IGNORECASE | re.DOTALL
)
_RE_FECHA = re.compile(
    rf"<{_P}Invoice\b[^>]*>.*?<{_P}IssueDate\b[^>]*>(\d{{4}}-\d{{2}}-\d{{2}})",
    re.IGNORECASE | re.DOTALL,
)
_RE_COMPRADOR = re.compile(
    rf"<{_P}AccountingCustomerParty\b.*?</{_P}AccountingCustomerParty>", re.IGNORECASE | re.DOTALL
)
_RE_NIT = re.compile(rf"<{_P}CompanyID\b[^>]*>\s*([0-9][0-9.\- ]*)", re.IGNORECASE)
_RE_NOMBRE = re.compile(rf"<{_P}RegistrationName\b[^>]*>([^<]+)<", re.IGNORECASE)
_RE_TOTAL = re.compile(
    rf"<{_P}LegalMonetaryTotal\b.*?<{_P}PayableAmount\b[^>]*>([0-9.,]+)<",
    re.IGNORECASE | re.DOTALL,
)

# Lo que se mira en cada factura, con el nombre que se le dice al auditor.
FALTANTES = (
    ("pdf", "el PDF de la factura"),
    ("xml", "el XML de la factura"),
    ("adjunto", "el documento adjunto de la DIAN"),
    ("respuesta", "la respuesta de la DIAN"),
    ("rips", "el RIPS"),
    ("cuv", "el resultado del validador (CUV)"),
    # 04-11-2026, listado de Yesid de `pdf\\2026\\10`: una carpeta por día y, en
    # ella, una por factura con `HUS….zip` y `ArchivosAdicionales.zip` (28.882
    # ZIP en octubre). Los ZIP no se abren: solo se mira que la carpeta esté.
    ("en_pdf", "su carpeta en net22\\pdf (los ZIP de la factura)"),
)


def clave(numero: str) -> str:
    """`HUS0000548170` y `HUS548170` son la misma: los dígitos sin ceros."""
    return re.sub(r"\D", "", str(numero or "")).lstrip("0")


def solo_digitos_nit(nit: str) -> str:
    """El NIT sin puntos, guiones ni dígito de verificación pegado con guion."""
    base = re.split(r"\s*-\s*", str(nit or "").strip())[0]
    return re.sub(r"\D", "", base)


def cabecera_de_la_factura(ruta: str | Path, tope: int = _TOPE_XML) -> dict:
    """Número, fecha de expedición, NIT y nombre de quien compra, y total, del XML.

    Lee hasta `tope` bytes. Si el XML trae la factura escapada (el documento
    adjunto), se des-escapa una vez. Un dato que no aparece queda vacío.
    """
    try:
        with open(ruta, "rb") as f:
            crudo = f.read(tope)
    except OSError as e:
        return {"error": f"no se pudo leer: {e.__class__.__name__}"}
    texto = crudo.decode("utf-8", errors="replace").replace("<![CDATA[", "").replace("]]>", "")
    if "<Invoice" not in texto and "&lt;" in texto:
        texto = html.unescape(texto)
    texto = _RE_EXTENSIONES.sub("", texto)
    salida: dict = {}
    m = _RE_NUMERO.search(texto)
    if m:
        salida["numero"] = m.group(1).strip()
    m = _RE_FECHA.search(texto)
    if m:
        salida["fecha"] = m.group(1)
    comprador = _RE_COMPRADOR.search(texto)
    if comprador:
        bloque = comprador.group(0)
        m = _RE_NIT.search(bloque)
        if m:
            salida["nit"] = solo_digitos_nit(m.group(1))
        m = _RE_NOMBRE.search(bloque)
        if m:
            salida["nombre"] = html.unescape(m.group(1)).strip()
    m = _RE_TOTAL.search(texto)
    if m:
        try:
            salida["valor"] = float(m.group(1).replace(",", ""))
        except ValueError:
            # Antes se callaba (28-11-2026): la factura salía sin total y nadie sabía por qué.
            logger.warning(f"[NET22] {Path(ruta).name}: el total «{m.group(1)}» no es un número")
    return salida


def revisar_carpeta(ruta: str) -> dict:
    """Qué archivos tiene la carpeta de una factura (y su subcarpeta RIPS)."""
    nombres: list[str] = []
    rips: list[str] = []
    xml = ""
    try:
        with os.scandir(ruta) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    if e.name.upper() == "RIPS":
                        try:
                            with os.scandir(e.path) as it2:
                                rips = [x.name for x in it2 if x.is_file(follow_symlinks=False)]
                        except OSError:
                            rips = []
                    continue
                nombres.append(e.name)
                n = e.name.lower()
                if n.startswith("fv") and n.endswith(".xml"):
                    xml = e.path
    except OSError as e:
        return {"error": f"no se pudo listar: {e.__class__.__name__}"}
    bajos = [n.lower() for n in nombres]
    todos_rips = [n.lower() for n in rips] + bajos
    return {
        "pdf": any(n.startswith("fv") and n.endswith(".pdf") for n in bajos),
        "xml": bool(xml),
        "adjunto": any(n.startswith("ad") and n.endswith(".xml") for n in bajos),
        "respuesta": any(n.startswith("ar") and n.endswith(".xml") for n in bajos),
        # El RIPS: un .json que no es del validador; a veces suelto en la carpeta.
        "rips": any(
            n.endswith(".json") and not n.startswith(("envio", "resultados")) and "cuv" not in n
            for n in todos_rips
        ),
        # El CUV: el resultado del validador (Doker, MSPS) o un «…CUV…».
        "cuv": any(n.startswith("resultados") or "cuv" in n for n in todos_rips),
        "ruta_xml": xml,
    }


def faltan(revision: dict) -> list[str]:
    """Lo que le falta a la factura en net22, en palabras del auditor."""
    if revision.get("error"):
        return [revision["error"]]
    salida = []
    for campo, texto in FALTANTES:
        valor = revision.get(campo)
        if campo == "en_pdf" and valor is None:
            continue  # la carpeta pdf del mes no se leyó: no se sabe
        if not valor:
            salida.append(texto)
    return salida


def carpetas_pdf(raiz: str, mes: str) -> Optional[dict[str, str]]:
    """Las facturas con carpeta en `pdf\\AAAA\\MM\\DD`: {clave: día}, o None si
    la carpeta del mes no se pudo leer (no se sabe, no es «no hay»)."""
    base = os.path.join(raiz, "pdf", mes[:4], mes[4:])
    salida: dict[str, str] = {}
    try:
        with os.scandir(base) as dias:
            for d in dias:
                if not (re.fullmatch(r"\d{1,2}", d.name) and d.is_dir(follow_symlinks=False)):
                    continue
                try:
                    with os.scandir(d.path) as it:
                        for e in it:
                            m = _RE_CARPETA_FACTURA.match(e.name)
                            if m and e.is_dir(follow_symlinks=False):
                                salida[m.group(1)] = d.name
                except (
                    OSError
                ):  # adorno: una carpeta que no se deja leer se salta; se miran las demás
                    continue
    except OSError:
        return None
    return salida


def meses_entre(desde: Optional[date], hasta: Optional[date]) -> list[str]:
    """Las carpetas `AAAAMM` de `desde` a `hasta`, ambas incluidas."""
    if not desde or not hasta or desde > hasta:
        return []
    salida, a, m = [], desde.year, desde.month
    while (a, m) <= (hasta.year, hasta.month):
        salida.append(f"{a:04d}{m:02d}")
        m += 1
        if m > 12:
            a, m = a + 1, 1
    return salida


def _ruta_cache() -> Path:
    otra = os.getenv("NET22_CACHE_RUTA")
    if otra:
        return Path(otra)
    return Path(__file__).resolve().parents[2] / "data" / "net22_facturas.json"


_LOCK_CACHE = threading.Lock()


def _cargar_cache(ruta: Path) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _guardar_cache(ruta: Path, datos: dict) -> None:
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ruta)
    except OSError as e:  # no poder guardar no invalida lo leído
        logger.warning(f"[NET22] no se pudo guardar lo leído: {e}")


def leer_net22(
    raiz: str,
    meses: Iterable[str],
    avance: Callable[[str], None] = lambda _t: None,
    hilos: int = 8,
    ruta_cache: Optional[Path] = None,
) -> tuple[dict[str, dict], dict]:
    """Las facturas expedidas de esos meses: {clave: datos} y lo que se pudo leer.

    Cada factura trae: `numero`, `mes`, `carpeta`, la revisión de sus archivos
    (`pdf`, `xml`, `adjunto`, `respuesta`, `rips`, `cuv`), `faltan` y, del XML,
    `fecha`, `nit`, `nombre` y `valor`.
    """
    meta = {"leida": False, "raiz": raiz, "meses": [], "sin_carpeta": [], "facturas": 0}
    if not raiz:
        meta["motivo"] = "No está configurada la carpeta de facturación electrónica."
        return {}, meta
    ruta_cache = ruta_cache or _ruta_cache()
    cache = _cargar_cache(ruta_cache)
    carpetas: list[tuple[str, str, str]] = []
    for mes in meses:
        base = os.path.join(raiz, mes, CARPETA_FACTURAS)
        try:
            with os.scandir(base) as it:
                for e in it:
                    m = _RE_CARPETA_FACTURA.match(e.name)
                    if m and e.is_dir(follow_symlinks=False):
                        carpetas.append((mes, m.group(1), e.path))
            meta["meses"].append(mes)
        except OSError:
            meta["sin_carpeta"].append(mes)
    avance("net22: mirando las carpetas de los PDF (pdf\\AAAA\\MM\\DD)…")
    pdf_por_mes = {mes: carpetas_pdf(raiz, mes) for mes in meta["meses"]}
    meta["meses_sin_pdf"] = [m for m, v in pdf_por_mes.items() if v is None]
    avance(
        f"net22: {len(carpetas):,} facturas en {len(meta['meses'])} meses; revisando sus archivos…"
    )
    hechas = [0]
    lock = threading.Lock()

    def una(item):
        mes, c, ruta = item
        rev = revisar_carpeta(ruta)
        del_mes = pdf_por_mes.get(mes)
        rev["en_pdf"] = None if del_mes is None else c in del_mes
        rev["dia_pdf"] = (del_mes or {}).get(c, "")
        datos = {"numero": f"HUS{c}", "mes": mes, "carpeta": ruta, **rev}
        xml = rev.get("ruta_xml") or ""
        if xml:
            try:
                firma = f"{os.path.getsize(xml)}:{int(os.path.getmtime(xml))}"
            except OSError:
                firma = ""
            with _LOCK_CACHE:
                previo = cache.get(c)
            if previo and previo.get("firma") == firma:
                cab = previo["cabecera"]
            else:
                cab = cabecera_de_la_factura(xml)
                with _LOCK_CACHE:
                    cache[c] = {"firma": firma, "cabecera": cab}
            datos.update({k: v for k, v in cab.items() if k != "numero"})
        datos["faltan"] = faltan(rev)
        datos.pop("ruta_xml", None)
        with lock:
            hechas[0] += 1
            if hechas[0] % 1000 == 0:
                avance(f"net22: {hechas[0]:,} de {len(carpetas):,} facturas revisadas…")
        return c, datos

    with ThreadPoolExecutor(max_workers=max(1, hilos)) as ex:
        facturas = dict(ex.map(una, carpetas))
    _guardar_cache(ruta_cache, cache)
    meta.update({"leida": True, "facturas": len(facturas)})
    return facturas, meta
