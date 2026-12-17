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

from tools.evidencias_a_pdf import (
    MARGEN,
    ResumenDelEnvio,
    consolidar_pdfs,
    factura_de,
    normalizar_factura,
)

# El PC de cartera (G-10). En otro PC o en la nube, la carpeta `data` del motor.
DOCUMENTOS_DEL_PC = Path(r"D:\USUARIO CARTERA\Documents")
_RAIZ_DEL_REPO = Path(__file__).resolve().parents[2]

TITULO_DEL_PDF = "EVIDENCIAS DE LA RADICACIÓN ANTE LA ENTIDAD"

# Lo que entra al <GI>.pdf y lo que solo se guarda en SOPORTES.
PANTALLAZOS = {".png", ".jpg", ".jpeg"}
EN_EL_PDF = PANTALLAZOS | {".pdf"}
# 30-11-2026 (PN-90): el .txt es la respuesta misma de Salud Total (el RTAGLOSA que se
# sube a su FTP); antes la carpeta no lo recibía y Yesid tuvo que meterlo en un Word.
SOLO_EN_SOPORTES = {
    ".zip",
    ".json",
    ".xml",
    ".msg",
    ".eml",
    ".docx",
    ".doc",
    ".xlsx",
    ".xls",
    ".txt",
}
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
                continue  # adorno: un archivo que no se deja leer no cuenta como ya puesto: a lo sumo se copia otra vez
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


@dataclass
class FilaDelGI:
    """Una factura del GI en el resumen contable de su carátula (MG-27, 25-11-2026).

    Los valores salen del motor. `None` quiere decir que el motor no lo sabe, y en la
    carátula sale «sin dato»: no se pone un cero que nadie calculó."""

    factura: str
    entidad: str = ""
    # None: la factura tiene soportes en la carpeta, pero en el motor no está
    # radicada con este GI.
    objetado: float | None = None
    # None: se marcó radicada sin respuesta en el motor (P-238).
    aceptado: float | None = None
    # Lo de los conceptos que no llevan respuesta.
    sin_responder: float = 0.0


def es_de_otro_gi(numero: str | None, gi: str) -> bool:
    """¿El número de radicación de la glosa es OTRO GI (o GR)?

    Una glosa radicada con un GI es de ese GI, aunque su observación nombre otro. El
    número de un portal (SIMED-582761, HORUS-…) no es un GI: esa glosa sí puede ser del
    GI que nombra su observación («Carpeta del GI» lo anota ahí)."""
    n = re.sub(r"\s+", "", str(numero or "")).upper()
    return bool(_CONSECUTIVO.match(n)) and n != re.sub(r"\s+", "", str(gi or "")).upper()


def filas_del_gi(db, gi: str, glosa) -> list[FilaDelGI]:
    """Las facturas radicadas con este GI, con lo objetado y lo aceptado (MG-27).

    Son la glosa que se está radicando, las que ya llevan el GI en la observación
    de la radicación, que es donde lo anota «Carpeta del GI», y las que se radicaron
    con el GI como número (P-257: «Marcar radicada» y el envío desde el buzón). De cada
    una, lo mismo que dice la carátula de su respuesta: con sus conceptos contestados,
    la suma de sus hojas y lo que quedó sin responder; si no, lo de la glosa."""
    from sqlalchemy import or_

    from app.models.db import GlosaRecord
    from app.services import respuesta_del_concepto as rdc
    from app.services.dictamen_pdf import entidad_para_el_papel

    glosas = {glosa.id: glosa}
    # 26-11-2026 (PN-87): con el mismo GI en dos envíos del mismo día, la carátula del
    # segundo decía «sin dato» en la factura del primero si el asunto de su correo no
    # llevaba el GI. El número de la radicación sí lo lleva siempre.
    for g in db.query(GlosaRecord).filter(
        or_(GlosaRecord.radicado_observacion.contains(gi), GlosaRecord.numero_radicado == gi)
    ):
        if es_de_otro_gi(g.numero_radicado, gi):
            # 17-12-2026 (GI-33-5881-2026): la HUS0000585876 de FOMAG pasó al GI-33-5883-2026
            # con `corregir_el_gi.py`, y su observación dice «la ventana tenía el
            # GI-33-5881-2026». La carátula del 5881 la contaba por esa frase: decía «2
            # facturas, 77 folios» y su resumen traía 3. Manda el GI de su radicación.
            continue
        glosas.setdefault(g.id, g)
    filas: list[FilaDelGI] = []
    # Una consulta por glosa: un GI trae las facturas que se radicaron con él, una
    # por cada «Carpeta del GI».
    for g in glosas.values():
        entidad = entidad_para_el_papel(getattr(g, "tercero_nombre", None) or g.eps)
        # 26-11-2026: la misma cuenta que el correo de la respuesta (PN-85).
        v = rdc.valores_del_papel(db, g)
        if v.por_conceptos:
            filas.append(
                FilaDelGI(
                    factura=g.factura or "",
                    entidad=entidad,
                    objetado=v.objetado,
                    aceptado=v.aceptado,
                    sin_responder=v.sin_responder,
                )
            )
            continue
        por_fuera = "sin respuesta en el motor" in (g.radicado_observacion or "").lower()
        filas.append(
            FilaDelGI(
                factura=g.factura or "",
                entidad=entidad,
                objetado=v.objetado,
                aceptado=None if por_fuera else v.aceptado,
            )
        )
    return sorted(filas, key=lambda f: normalizar_factura(f.factura))


def resumen_del_envio(filas: list[FilaDelGI], en_soportes: set[str]) -> ResumenDelEnvio:
    """Las filas del GI en pesos: el cuadro de los totales y el detalle por factura
    (MG-27).

    `en_soportes` son las facturas que tienen archivos en SOPORTES. Una que no esté
    entre las filas también sale, con «sin dato»: el resumen nombra todo lo que va en
    el PDF. «sin dato» en lo aceptado es una factura marcada radicada sin respuesta
    en el motor (P-238): lo que no se sabe no suma en el total.

    La carátula no lleva notas debajo del cuadro. Yesid, 25-11-2026, con la muestra:
    «quitale este parrafo»."""
    from app.services.dictamen_pdf import formatear_cop

    filas = list(filas)
    conocidas = {normalizar_factura(f.factura) for f in filas}
    for factura in sorted(en_soportes):
        if factura and normalizar_factura(factura) not in conocidas:
            filas.append(FilaDelGI(factura=factura))
            conocidas.add(normalizar_factura(factura))
    con_sin_responder = any(f.sin_responder for f in filas)

    def plata(valor: float | None) -> str:
        return "sin dato" if valor is None else formatear_cop(valor)

    columnas = ["#", "Factura", "Objetado", "Aceptado", "No aceptado"]
    if con_sin_responder:
        columnas.append("Sin responder")
    renglones: list[list[str]] = []
    objetado = aceptado = no_aceptado = sin = 0.0
    for i, f in enumerate(filas, 1):
        sabido = f.objetado is not None and f.aceptado is not None
        no = max(f.objetado - f.aceptado - f.sin_responder, 0.0) if sabido else None
        renglon = [str(i), f.factura, plata(f.objetado), plata(f.aceptado), plata(no)]
        if con_sin_responder:
            renglon.append(formatear_cop(f.sin_responder))
        renglones.append(renglon)
        objetado += f.objetado or 0.0
        if sabido:
            aceptado += f.aceptado or 0.0
            no_aceptado += no or 0.0
        sin += f.sin_responder
    cifras = [
        ("Facturas", str(len(filas))),
        ("Objetado", formatear_cop(objetado)),
        ("Aceptado", formatear_cop(aceptado)),
        ("No aceptado", formatear_cop(no_aceptado)),
    ]
    if con_sin_responder:
        cifras.append(("Sin responder", formatear_cop(sin)))
    # Con una sola factura, el cuadro de arriba ya dice el total.
    total: list[str] = []
    if len(filas) > 1:
        total = ["", "TOTAL", *(v for _, v in cifras[1:])]

    entidades = sorted({f.entidad for f in filas if f.entidad})
    encabezado = ""
    if entidades:
        encabezado = ("Entidad: " if len(entidades) == 1 else "Entidades: ") + ", ".join(entidades)
    return ResumenDelEnvio(
        cifras=cifras, columnas=columnas, filas=renglones, total=total, encabezado=encabezado
    )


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


def armar_el_pdf(
    carpeta: Path, consecutivo: str, resumen: list[FilaDelGI] | None = None
) -> tuple[Path | None, int, int, list[str], str]:
    """Vuelve a armar `<GI>.pdf` con todo lo de SOPORTES. Aparta el anterior.

    Con `resumen`, la carátula lleva las facturas del GI con lo objetado, lo aceptado
    y lo no aceptado (MG-27).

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
        envio = None
        if resumen is not None:
            envio = resumen_del_envio(resumen, {f for f, _ in documentos if f})
        hojas, _, malos = consolidar_pdfs(
            documentos,
            nuevo,
            consecutivo,
            TITULO_DEL_PDF,
            cuantas_facturas=facturas,
            que_trae="lo que se radicó de cada factura, en orden",
            resumen=envio,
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


def revisar_la_evidencia(archivos: list[tuple[str, bytes]]) -> None:
    """`DatoMalo` si la evidencia no sirve: ninguna, demasiados archivos, uno de un tipo
    que no se guarda, vacío o de más de 25 MB. La usan `agregar_a_la_carpeta` y el paso
    de la entidad (`radicar_por_entidad`), que la revisa antes de marcar nada."""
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
                "(PNG, JPG, PDF, ZIP, JSON, XML, MSG, EML, TXT, Word o Excel)."
            )
        if not datos:
            raise DatoMalo(f"«{nombre}» llegó vacío.")
        if len(datos) > MAXIMO_POR_ARCHIVO:
            raise DatoMalo(f"«{nombre}» pesa más de 25 MB.")


def agregar_a_la_carpeta(
    consecutivo: str,
    factura: str,
    archivos: list[tuple[str, bytes]],
    *,
    raiz: Path | None = None,
    ahora: datetime | None = None,
    resumen: list[FilaDelGI] | None = None,
    armar_pdf: bool = True,
) -> CarpetaDelGI:
    """Guarda lo que se subió en `<GI>\\SOPORTES` y vuelve a armar `<GI>.pdf`.

    `resumen` son las facturas del GI para la carátula (`filas_del_gi`, MG-27).
    `armar_pdf=False` solo guarda: el correo de varias facturas (PN-87) guarda las de
    cada una y arma el PDF una sola vez al final, con `armar_la_carpeta`."""
    gi = consecutivo_valido(consecutivo)
    corta = normalizar_factura(factura or "")
    if not re.match(r"^HUS\d+$", corta):
        raise DatoMalo(f"La glosa no tiene una factura del hospital («{factura}»).")
    revisar_la_evidencia(archivos)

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

    if not armar_pdf:
        return CarpetaDelGI(
            consecutivo=gi,
            carpeta=carpeta,
            pdf=None,
            guardados=guardados,
            fuera_del_pdf=fuera,
            ya_estaban=ya_estaban,
        )
    return _con_su_pdf(carpeta, gi, resumen, guardados, ya_estaban, fuera)


def armar_la_carpeta(
    consecutivo: str,
    *,
    raiz: Path | None = None,
    resumen: list[FilaDelGI] | None = None,
    guardados: list[str] | None = None,
    ya_estaban: list[str] | None = None,
    fuera_del_pdf: list[str] | None = None,
) -> CarpetaDelGI:
    """Vuelve a armar `<GI>.pdf` con lo que ya está en SOPORTES, sin guardar nada nuevo
    (PN-87). `guardados`, `ya_estaban` y `fuera_del_pdf` son lo que dijeron las
    llamadas a `agregar_a_la_carpeta(..., armar_pdf=False)`, para el informe."""
    gi = consecutivo_valido(consecutivo)
    carpeta = (raiz or raiz_de_las_carpetas()) / gi
    return _con_su_pdf(
        carpeta,
        gi,
        resumen,
        list(guardados or []),
        list(ya_estaban or []),
        list(fuera_del_pdf or []),
    )


def _con_su_pdf(
    carpeta: Path,
    gi: str,
    resumen: list[FilaDelGI] | None,
    guardados: list[str],
    ya_estaban: list[str],
    fuera: list[str],
) -> CarpetaDelGI:
    try:
        pdf, hojas, facturas, danados, apartado = armar_el_pdf(carpeta, gi, resumen)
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
