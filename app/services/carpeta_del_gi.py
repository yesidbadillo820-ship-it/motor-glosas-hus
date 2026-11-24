"""La carpeta del GI que arma el motor al marcar radicada una respuesta (24-11-2026).

Yesid, 24-11-2026, con el GI-33-5751-2026 de la HUS0000574344 (PROTEGER): «LA IDEA
ES QUE EL MOTOR PIDA ESE DATO CUANDO YA RADIQUE LA RESPUESTA ANTE LA ENTIDAD Y
TENGA LA CARPETA CON LOS SOPORTE DE EVIDENCIA TAL CUAL SE LOS PASAMOS EN EL FORMATO
QUE SACO LO DE LOS DISPENSARIO».

El dato es el consecutivo del GI (o del GR, si es una ratificada). Lo da el gestor:
el motor no lo inventa ni lo adivina, y uno mal escrito no pasa.

La carpeta es la del Dispensario (`tools/armar_gi_notificacion.py` y el robot del
lote, G-53):

    <raíz>\\<GI>\\SOPORTES\\HUS<número>_<AAAAMMDD>_<HHMMSS>_<n>_<nombre>.<ext>
        lo que se subió al marcarla radicada, tal cual: el pantallazo del portal o
        del correo, el PDF de la respuesta, el ZIP que se le mandó a la entidad…
    <raíz>\\<GI>\\<GI>.pdf
        los pantallazos y los PDF de SOPORTES en un solo PDF, con el formato del
        GI-33-5738-2026: la carátula y, al pie de cada hoja, el GI y la factura y
        «Página N de M» (`tools/evidencias_a_pdf.consolidar_pdfs`). Un pantallazo
        va en una hoja carta horizontal, como en el 5738.

La raíz es la carpeta de Documentos del PC de cartera (G-10), donde deja sus GI el
robot del Dispensario. Varias facturas con el mismo GI van en la misma carpeta:
cada radicación agrega lo suyo y el `<GI>.pdf` se vuelve a armar con todo.

Nada se reemplaza (PN-04): un archivo que ya está no se pisa, y el `<GI>.pdf`
anterior se aparta como «<GI> (anterior AAAAMMDD HHMMSS).pdf».
"""

from __future__ import annotations

import io
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from tools.evidencias_a_pdf import MARGEN, consolidar_pdfs, factura_de, normalizar_factura

# El PC de cartera (G-10). En otro PC o en la nube, la carpeta `data` del motor.
DOCUMENTOS_DEL_PC = Path(r"D:\USUARIO CARTERA\Documents")
_RAIZ_DEL_REPO = Path(__file__).resolve().parents[2]

TITULO_DEL_PDF = "EVIDENCIAS DE LA RADICACIÓN ANTE LA ENTIDAD"

# Lo que entra al <GI>.pdf y lo que solo se guarda en SOPORTES.
PANTALLAZOS = {".png", ".jpg", ".jpeg"}
EN_EL_PDF = PANTALLAZOS | {".pdf"}
SOLO_EN_SOPORTES = {".zip", ".json", ".xml", ".msg", ".eml", ".docx", ".doc", ".xlsx", ".xls"}
PERMITIDOS = EN_EL_PDF | SOLO_EN_SOPORTES
MAXIMO_DE_ARCHIVOS = 20
MAXIMO_POR_ARCHIVO = 25 * 1024 * 1024

_CONSECUTIVO = re.compile(r"^(GI|GR)-(\d{1,3})-(\d{3,6})-(20\d{2})$")
_CARTA_HORIZONTAL = (792.0, 612.0)


class DatoMalo(ValueError):
    """Lo que mandó el gestor no sirve para armar la carpeta (se le dice por qué)."""


@dataclass
class CarpetaDelGI:
    consecutivo: str
    carpeta: Path
    pdf: Path | None
    guardados: list[str] = field(default_factory=list)
    hojas: int = 0
    facturas: int = 0
    fuera_del_pdf: list[str] = field(default_factory=list)
    danados: list[str] = field(default_factory=list)
    apartado: str = ""


def consecutivo_valido(texto: str | None) -> str:
    """«gi 33 5751 2026» → «GI-33-5751-2026». Si no tiene la forma de un GI o de un
    GR (GI-33-5751-2026, GR-19-2236-2026), no pasa: el motor no lo corrige a ojo."""
    t = re.sub(r"[\s_–—]+", "-", str(texto or "").strip().upper())
    t = re.sub(r"-{2,}", "-", t).strip("-")
    if not _CONSECUTIVO.match(t):
        raise DatoMalo(
            "El consecutivo no tiene la forma de un GI o de un GR (por ejemplo, "
            "GI-33-5751-2026 o GR-19-2236-2026). Escríbalo como se lo dio el gestor."
        )
    return t


def raiz_de_las_carpetas() -> Path:
    """Dónde quedan las carpetas: `CARPETA_DE_LOS_GI` si se configuró; si no, los
    Documentos del PC de cartera; y si el motor no corre allá, `data\\carpetas_gi`."""
    propia = (os.environ.get("CARPETA_DE_LOS_GI") or "").strip()
    if propia:
        return Path(propia)
    if DOCUMENTOS_DEL_PC.is_dir():
        return DOCUMENTOS_DEL_PC
    return _RAIZ_DEL_REPO / "data" / "carpetas_gi"


def _nombre_limpio(nombre: str) -> tuple[str, str]:
    base = Path(str(nombre or "archivo").replace("\\", "/")).name
    raiz, ext = os.path.splitext(base)
    raiz = re.sub(r"[^\w .()-]+", "_", raiz, flags=re.UNICODE).strip(" ._") or "archivo"
    return raiz[:60], ext.lower()


def _libre(ruta: Path) -> Path:
    """La misma ruta, o con « (2)», « (3)»… si ya hay un archivo con ese nombre."""
    if not ruta.exists():
        return ruta
    n = 2
    while True:
        otra = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
        if not otra.exists():
            return otra
        n += 1


def _pantallazo_en_carta(ruta: Path, destino: Path) -> None:
    """El pantallazo en una hoja carta horizontal, centrado, como en el 5738."""
    try:
        import pymupdf as fitz  # type: ignore[import-not-found]
    except ImportError:  # PyMuPDF viejo
        import fitz  # type: ignore[import-not-found,no-redef]

    ancho, alto = _CARTA_HORIZONTAL
    doc = fitz.open()
    hoja = doc.new_page(width=ancho, height=alto)
    hoja.insert_image(
        fitz.Rect(MARGEN, MARGEN, ancho - MARGEN, alto - MARGEN),
        filename=str(ruta),
        keep_proportion=True,
    )
    doc.save(str(destino))
    doc.close()


def armar_el_pdf(carpeta: Path, consecutivo: str) -> tuple[Path | None, int, int, list[str], str]:
    """Vuelve a armar `<GI>.pdf` con todo lo de SOPORTES. Aparta el anterior.

    Devuelve (el PDF o None si no hay qué poner, hojas, facturas, dañados, el
    nombre con que se apartó el anterior)."""
    soportes = carpeta / "SOPORTES"
    archivos = sorted(
        (p for p in soportes.glob("*") if p.is_file() and p.suffix.lower() in EN_EL_PDF),
        key=lambda p: p.name.upper(),
    )
    if not archivos:
        return None, 0, 0, [], ""
    salida = carpeta / f"{consecutivo}.pdf"
    apartado = ""
    with tempfile.TemporaryDirectory(prefix="gi_") as tmp:
        documentos: list[tuple[str, Path]] = []
        danados: list[str] = []
        for i, p in enumerate(archivos):
            if p.suffix.lower() in PANTALLAZOS:
                hoja = Path(tmp) / f"{i:04d}.pdf"
                try:
                    _pantallazo_en_carta(p, hoja)
                except Exception as e:  # noqa: BLE001 — un pantallazo dañado no tumba el GI
                    danados.append(f"{p.name}: no se pudo abrir ({str(e)[:80]}); quedó por fuera")
                    continue
                documentos.append((factura_de(p), hoja))
            else:
                documentos.append((factura_de(p), p))
        nuevo = Path(tmp) / "nuevo.pdf"
        # La carátula cuenta facturas, no documentos: una factura trae el pantallazo
        # y el PDF de la respuesta.
        facturas = len({f for f, _ in documentos}) or None
        hojas, _, malos = consolidar_pdfs(
            documentos,
            nuevo,
            consecutivo,
            TITULO_DEL_PDF,
            cuantas_facturas=facturas,
            que_trae="lo que se radicó de cada factura, en orden",
        )
        danados += [f"{Path(r).name}: {motivo}" for r, motivo in malos]
        if not hojas:
            return None, 0, 0, danados, ""
        if salida.exists():
            sello = datetime.now().strftime("%Y%m%d %H%M%S")
            anterior = _libre(carpeta / f"{consecutivo} (anterior {sello}).pdf")
            salida.rename(anterior)
            apartado = anterior.name
        nuevo.replace(salida)
    return salida, hojas, facturas or 0, danados, apartado


def agregar_a_la_carpeta(
    consecutivo: str,
    factura: str,
    archivos: list[tuple[str, bytes]],
    *,
    raiz: Path | None = None,
    ahora: datetime | None = None,
) -> CarpetaDelGI:
    """Guarda lo que se subió en `<GI>\\SOPORTES` y vuelve a armar `<GI>.pdf`."""
    gi = consecutivo_valido(consecutivo)
    corta = normalizar_factura(factura or "")
    if not re.match(r"^HUS\d+$", corta):
        raise DatoMalo(f"La glosa no tiene una factura del hospital («{factura}»).")
    if not archivos:
        raise DatoMalo(
            "Adjunte la evidencia de la radicación: el pantallazo del portal o del "
            "correo, o el PDF de lo que se le mandó a la entidad."
        )
    if len(archivos) > MAXIMO_DE_ARCHIVOS:
        raise DatoMalo(f"Son {len(archivos)} archivos: el máximo es {MAXIMO_DE_ARCHIVOS}.")
    for nombre, datos in archivos:
        _, ext = _nombre_limpio(nombre)
        if ext not in PERMITIDOS:
            raise DatoMalo(
                f"«{nombre}» no es un pantallazo, un PDF ni un soporte que se guarde "
                "(PNG, JPG, PDF, ZIP, JSON, XML, MSG, EML, Word o Excel)."
            )
        if not datos:
            raise DatoMalo(f"«{nombre}» llegó vacío.")
        if len(datos) > MAXIMO_POR_ARCHIVO:
            raise DatoMalo(f"«{nombre}» pesa más de 25 MB.")

    carpeta = (raiz or raiz_de_las_carpetas()) / gi
    soportes = carpeta / "SOPORTES"
    soportes.mkdir(parents=True, exist_ok=True)
    sello = (ahora or datetime.now()).strftime("%Y%m%d_%H%M%S")
    guardados: list[str] = []
    fuera: list[str] = []
    for n, (nombre, datos) in enumerate(archivos, 1):
        raiz_nombre, ext = _nombre_limpio(nombre)
        destino = _libre(soportes / f"{corta}_{sello}_{n}_{raiz_nombre}{ext}")
        destino.write_bytes(datos)
        guardados.append(destino.name)
        if ext not in EN_EL_PDF:
            fuera.append(destino.name)

    pdf, hojas, facturas, danados, apartado = armar_el_pdf(carpeta, gi)
    return CarpetaDelGI(
        consecutivo=gi,
        carpeta=carpeta,
        pdf=pdf,
        guardados=guardados,
        hojas=hojas,
        facturas=facturas,
        fuera_del_pdf=fuera,
        danados=danados,
        apartado=apartado,
    )


def zip_de_la_carpeta(carpeta: Path) -> bytes:
    """La carpeta del GI en un ZIP, como queda en el disco, sin los PDF apartados."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(carpeta.rglob("*")):
            if not p.is_file() or "(anterior " in p.name:
                continue
            z.write(p, f"{carpeta.name}/{p.relative_to(carpeta).as_posix()}")
    return buf.getvalue()
