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

import hashlib
import io
import os
import re
import shutil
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


class NoSeArmoElPDF(RuntimeError):
    """Los archivos quedaron en SOPORTES, pero el `<GI>.pdf` no se pudo armar.

    25-11-2026, HUS0000574344: la carpeta del GI falló a las 13:16 en el PC de cartera y
    la pantalla solo dijo «El motor tuvo un problema al responder». Ahora se dice qué
    quedó guardado y qué falta, y volver a intentarlo no duplica nada.
    """

    def __init__(self, carpeta: Path, guardados: list[str], ya_estaban: list[str], causa: str):
        self.carpeta = carpeta
        self.guardados = guardados
        self.ya_estaban = ya_estaban
        self.causa = causa
        super().__init__(causa)


def explicar_error_de_disco(e: OSError) -> str:
    """Un error del disco en una frase, con qué hacer (PRI-06)."""
    nombre = Path(str(getattr(e, "filename", "") or "")).name
    archivo = f"«{nombre}»" if nombre else "un archivo de la carpeta del GI"
    if getattr(e, "winerror", None) == 32:  # Windows: el archivo está abierto en otro programa
        return (
            f"Windows no dejó tocar {archivo} porque está abierto en otro programa. "
            "Ciérrelo y vuelva a intentarlo con «Carpeta del GI»: lo que ya se guardó no se "
            "repite."
        )
    if isinstance(e, PermissionError):
        return (
            f"El motor no tiene permiso para escribir {archivo} en la carpeta del GI. Si "
            "está abierto en otro programa, ciérrelo y vuelva a intentarlo con «Carpeta del "
            "GI»; si no, avise con la hora."
        )
    if getattr(e, "errno", None) == 28:  # ENOSPC
        return "El disco del motor está lleno: no cupo la carpeta del GI. Avise con la hora."
    motivo = (getattr(e, "strerror", "") or str(e))[:120]
    return f"No se pudo escribir la carpeta del GI en el disco del motor ({motivo}). Avise con la hora."


def huella(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _huellas_de(soportes: Path) -> dict[str, str]:
    """{huella: nombre} de lo que ya está en SOPORTES."""
    vistas: dict[str, str] = {}
    for p in soportes.glob("*") if soportes.is_dir() else []:
        if p.is_file():
            try:
                vistas.setdefault(huella(p.read_bytes()), p.name)
            except OSError:
                continue
    return vistas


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
    # Lo que se volvió a subir y ya estaba en SOPORTES, con el mismo contenido: no se
    # guarda dos veces, y el PDF no repite hojas.
    ya_estaban: list[str] = field(default_factory=list)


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
        # 25-11-2026, GI-33-5751-2026 en el PC de cartera: el PDF se arma en la carpeta
        # temporal de Windows (C:) y la del GI está en D:. `Path.replace` no mueve entre
        # unidades («No se puede mover el archivo a una unidad de disco distinta»): la
        # carpeta quedó sin su PDF y la pantalla solo dijo que el motor tuvo un problema.
        # `shutil.move` copia cuando son discos distintos.
        shutil.move(str(nuevo), str(salida))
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
    vistas = _huellas_de(soportes)
    guardados: list[str] = []
    ya_estaban: list[str] = []
    fuera: list[str] = []
    for n, (nombre, datos) in enumerate(archivos, 1):
        raiz_nombre, ext = _nombre_limpio(nombre)
        h = huella(datos)
        if h in vistas:
            # Un reintento (o el mismo archivo subido dos veces) no duplica la evidencia.
            ya_estaban.append(vistas[h])
            continue
        destino = _libre(soportes / f"{corta}_{sello}_{n}_{raiz_nombre}{ext}")
        destino.write_bytes(datos)
        vistas[h] = destino.name
        guardados.append(destino.name)
        if ext not in EN_EL_PDF:
            fuera.append(destino.name)

    try:
        pdf, hojas, facturas, danados, apartado = armar_el_pdf(carpeta, gi)
    except OSError:
        raise
    except Exception as e:  # noqa: BLE001 — lo guardado queda, y se dice qué faltó
        raise NoSeArmoElPDF(
            carpeta, guardados, ya_estaban, f"{type(e).__name__}: {str(e)[:160]}"
        ) from e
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
        ya_estaban=ya_estaban,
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
