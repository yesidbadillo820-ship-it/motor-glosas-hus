"""Objeciones para DGH — armar el archivo de cargue desde la aplicación.

Es el mismo trabajo que el auditor hacía pidiendo el cruce por chat: sube el
Excel de glosas que mandó la entidad y el export de servicios facturados del
DGH, y la pantalla devuelve los dos archivos de siempre —el que se sube y el
respaldo con la hoja REVISAR— más el resumen del cruce para mirarlo antes de
descargar nada.

**No reimplementa nada.** Los bots de `tools/` son la única fuente de la
verdad: este servicio los importa, les pasa los dos archivos y recoge lo que
producen. Si una regla cambia, cambia en el bot y la pantalla la hereda.

Entidades que sabe leer hoy:

    FAMISANAR    4 columnas; el servicio va escondido en el texto de la glosa
    DISPENSARIO  5 columnas; trae el nombre del servicio en columna propia
    SAVIA SALUD  8 columnas; trae código y nombre del servicio
    SALUD TOTAL  6 columnas; sólo el nombre del servicio, sin código
    SANITAS      7 columnas; ojo, la 2ª se llama «NUMERO DE FACTURA» pero trae
                 el código de glosa
    VCO          consolidado del acta del portal VCO (COOSALUD, FIDUPREVISORA,
                 SAVIA…): 10 columnas, con el acta en la primera
    EMSSANAR     no manda Excel: son los PDF de objeción de ripslink, uno por
                 factura. Se pueden subir varios de una vez.
    CAPITAL      6 columnas. No manda código de servicio (sólo el nombre, con
                 guiones) ni columna de código de glosa: ese va dentro de
                 «DescripcionGlosa».
    ADRES        Excel de glosas del ADRES. Tiene motor propio (homologación
                 SOAT↔CUPS, topes de valor); acepta el homologador Gold
                 Standard como segundo archivo.
    MUTUAL SER   consolidado de 5 o 7 columnas, según el lote. La columna del
                 servicio («SERVICIO» o «Tecnología») trae el código, no el
                 nombre: el nombre va dentro de la observación.
    SEGUROS      tampoco manda Excel: la liquidación de siniestros SOAT en PDF
    MUNDIAL      («LIQ-…»), con varias reclamaciones por PDF. Se reconoce por
                 su texto.
    POSITIVA     la ARL: la «Notificación de glosa» en PDF («ESTADO_DE_GLOSA_
                 INICIAL…»), con un cuadro por cada glosa. Se reconoce por su
                 texto.
    AXA          el Excel de la hoja GLOSA o, desde el 25-11-2026, la
    COLPATRIA    «Liquidación de reclamación SOAT» en PDF, una por
                 reclamación. Se reconoce por su texto; un PDF que no es de
                 MUNDIAL, de POSITIVA ni de AXA es de EMSSANAR.
    POLICÍA      la «Certificación de auditoría médica – glosa» en Excel
    NACIONAL     (desde el 14-12-2026). Arriba va el membrete y no los
                 encabezados: se reconoce por el membrete cuando los
                 encabezados no dicen de quién es.
    SECRETARÍA   un renglón por factura, con bloques de OBJ. GENERAL, OBJ.
    DE SALUD     ESPECIFICA y VALOR hacia la derecha y el VALOR TOTAL GLOSA al
                 final (desde el 17-12-2026). Cada valor del texto va en su
                 renglón, con su código de glosa y el servicio que nombra.

Las reglas fijas del formato (CTNCENCOS vacía, CROTIPOBJ por factura,
SLNSERPRO sin códigos inventados, el 100% de los renglones) están en CLAUDE.md
y las aplica y comprueba el propio bot: acá solo se recoge el veredicto.
"""

from __future__ import annotations

import importlib
import sys
import tempfile
from contextvars import ContextVar
from dataclasses import dataclass, field
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.core.tz import ahora_bogota
from app.utils.salida_de_bot import mensaje_de_salida

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"

# Tamaño máximo por archivo. El export del DGH más grande visto ronda los 2 MB
# (2.264 servicios); 25 MB deja margen sobrado sin permitir un volcado entero.
MAX_BYTES = 25 * 1024 * 1024

CONFIANZAS = ("ALTA", "MEDIA", "BAJA", "SIN CRUCE")

# Tope del DGH: no recibe más de 300 facturas en un archivo de cargue.
MAX_FACTURAS_DGH = 300


class ErrorObjeciones(RuntimeError):
    """Algo que el auditor puede entender y corregir."""


def _cargar(modulo: str):
    """Importa un bot de `tools/` sin dejar `sys.path` sucio."""
    ruta = str(_TOOLS)
    agregado = ruta not in sys.path
    if agregado:
        sys.path.insert(0, ruta)
    try:
        return importlib.import_module(modulo)
    finally:
        if agregado and ruta in sys.path:
            sys.path.remove(ruta)


# ─── Qué entidad mandó el archivo ────────────────────────────────────────────


@dataclass(frozen=True)
class Entidad:
    """Una entidad que el motor sabe procesar."""

    id: str
    nombre: str
    # Nombre corto para los archivos, el mismo que usa el bot por consola
    # (OBJECIONES_SALUDTOTAL_…, no OBJECIONES_SALUD_…).
    corto: str
    modulo: str
    # Cómo se reconoce su archivo: encabezados que deben estar (normalizados).
    senas: tuple[str, ...]
    columnas: int
    ayuda: str
    # "xlsx" (un Excel) o "pdf" (uno o varios PDF, como EMSSANAR).
    formato: str = "xlsx"

    def como_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "corto": self.corto,
            "columnas": self.columnas,
            "ayuda": self.ayuda,
            "formato": self.formato,
        }


ENTIDADES: tuple[Entidad, ...] = (
    Entidad(
        id="famisanar",
        nombre="FAMISANAR",
        corto="FAMISANAR",
        modulo="organizar_objeciones_famisanar",
        senas=("NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"),
        columnas=4,
        ayuda="Export DEVYGLOSAS: factura, código de devolución, valor y observación.",
    ),
    Entidad(
        id="dispensario",
        nombre="Dispensario Médico",
        corto="DISPENSARIO",
        modulo="organizar_objeciones_dispensario",
        senas=("FACTURA", "VALOR GLOSA INICIAL", "SERVICIO OBJETADO", "CODIGO GLOSA INICIAL"),
        columnas=5,
        ayuda="Excel de glosa inicial, con el servicio objetado en su propia columna.",
    ),
    Entidad(
        id="savia",
        nombre="SAVIA SALUD",
        corto="SAVIA",
        modulo="organizar_objeciones_savia",
        senas=("NUMERO_FACTURA", "COD_SERVICIO", "VALOR_GLOSA", "MOTIVO_ESP_GLOSA_VALOR_A"),
        columnas=8,
        ayuda="Export de 8 columnas, con el código y el nombre del servicio en columnas propias.",
    ),
    Entidad(
        id="saludtotal",
        nombre="SALUD TOTAL",
        corto="SALUDTOTAL",
        modulo="organizar_objeciones_saludtotal",
        # SALUD TOTAL rebautizó tres columnas en septiembre (NumeroFac_ →
        # FACTURA, ValorGlosaTotalxServ → VALOR GLOSA, CodMotvGlosaEspc →
        # CODIGO). Se listan los dos juegos: las de ambos formatos reconocen
        # cualquiera de los dos y las que cambiaron sólo suman.
        senas=(
            "NUMEROFAC_",
            "VALORGLOSATOTALXSERV",
            "CODMOTVGLOSAESPC",
            "FACTURA",
            "VALOR GLOSA",
            "NOMBRESERVICIO",
            "CANTIDADFAC",
            "OBSERVACIONES",
        ),
        columnas=6,
        ayuda=(
            "Export NotificacionGLS (los encabezados cambian entre lotes). No manda "
            "código de servicio: se ubica por nombre y valor."
        ),
    ),
    Entidad(
        id="sanitas",
        nombre="SANITAS",
        corto="SANITAS",
        modulo="organizar_objeciones_sanitas",
        senas=("NUMERO DE FACTURA", "VALOR REAL GLOSA", "CODIGO PROCEDIMIENTO"),
        columnas=7,
        ayuda="Hoja «Glosa». Ojo: la 2ª columna dice «NUMERO DE FACTURA» pero trae el código de glosa.",
    ),
    Entidad(
        id="vco",
        nombre="VCO (acta del portal)",
        corto="VCO",
        modulo="organizar_objeciones_vco",
        senas=("NUMERO FACTURA", "VALOR GLOSA", "CODIGO GLOSA ESPECIFICA", "DESCRIPCION SERVICIO"),
        columnas=10,
        ayuda=(
            "Consolidado del acta del portal VCO (COOSALUD, FIDUPREVISORA, SAVIA…). El paquete "
            "de COOSALUD que se baja del portal (el ZIP) se sube en «Subir Excel»: allí salen sus "
            "OBJECIONES, con la base de DGH (CO-32)."
        ),
    ),
    Entidad(
        id="emssanar",
        nombre="EMSSANAR",
        corto="EMSSANAR",
        modulo="organizar_objeciones_emssanar",
        # No se reconoce por encabezados: llega en PDF y se detecta por eso.
        senas=(),
        columnas=0,
        ayuda="PDF de objeción de ripslink («Objeción a Factura N° HUS…»), uno por factura.",
        formato="pdf",
    ),
    Entidad(
        id="adres",
        nombre="ADRES",
        corto="ADRES",
        modulo="organizar_objeciones_adres",
        senas=("COD ELEMENTO", "VALOR GLOSADO", "VALOR ACEPTADO", "CODIGO NUMERICO"),
        columnas=0,
        ayuda=(
            "Excel de glosas del ADRES. Se puede subir además el Homologador "
            "Gold Standard CUPS↔SOAT como segundo archivo."
        ),
    ),
    Entidad(
        id="mutual",
        nombre="MUTUAL SER",
        corto="MUTUAL",
        modulo="organizar_objeciones_mutual",
        # MUTUAL cambia las columnas entre lotes (7 el 7-sep, 5 el 8-sep, con
        # «SERVICIO» rebautizada «Tecnología»). Se listan las de los dos
        # formatos: las estables reconocen ambos y las que varían sólo suman.
        senas=(
            "NUMERO DE FACTURA",
            "VALOR GLOSADO",
            "CODIGO DE GLOSA",
            "TECNOLOGIA",
            "CANTIDAD FACTURADA",
            "CONCEPTO DE GLOSA",
        ),
        columnas=0,  # varía entre lotes
        ayuda=(
            "Consolidado de MUTUAL SER (5 o 7 columnas, según el lote). La columna "
            "«SERVICIO» o «Tecnología» trae el código, no el nombre; el nombre se "
            "saca de la observación."
        ),
    ),
    Entidad(
        id="cajacopi",
        nombre="CAJACOPI",
        corto="CAJACOPI",
        modulo="organizar_objeciones_cajacopi",
        # «CANTIDAD DE SERVICIOS» y «CODIGO SERVICIO» no las usa ninguna otra
        # entidad: son las que separan este archivo del de CAPITAL SALUD, que
        # también empieza por FACTURA y termina en VALOR GLOSA.
        senas=(
            "FACTURA",
            "CODIGO GLOSA",
            "CODIGO SERVICIO",
            "SERVICIO",
            "CANTIDAD DE SERVICIOS",
            "VALOR GLOSA",
        ),
        columnas=6,
        ayuda=(
            "Export de CAJACOPI (hoja «Servicios Glosados»). Manda el código Y el "
            "nombre del servicio en columnas propias, que es el mejor caso del cruce. "
            "No trae columna de observación."
        ),
    ),
    Entidad(
        id="norsalud",
        nombre="UT NORSALUD",
        corto="NORSALUD",
        modulo="organizar_objeciones_norsalud",
        # «Cód. glosa» con el punto y el encabezado largo del motivo no los usa
        # ninguna otra entidad: son los que separan este archivo del de CAPITAL
        # y CAJACOPI, que también empiezan por FACTURA y traen VALOR GLOSA.
        senas=(
            "FACTURA",
            "COD. GLOSA",
            "VALOR GLOSA",
            "MOTIVO DE LA GLOSA (TEXTO UT NORSALUD)",
            "MOTIVO DE LA GLOSA",
        ),
        columnas=4,
        ayuda=(
            "Glosas de la Unión Temporal NORSALUD (PPL), hoja «DETALLE_GLOSA». No manda "
            "el servicio en ninguna columna: va dentro del texto del motivo, junto con "
            "la tarifa SOAT que reconoce. El bot lo saca de ahí."
        ),
    ),
    Entidad(
        id="familiar",
        nombre="FAMILIAR",
        corto="FAMILIAR",
        modulo="organizar_objeciones_familiar",
        # Encabezados con guion bajo (VALOR_GLOSA, COD_GLOSA) y NOMBRE/CANT: no
        # los usa ninguna otra entidad junta. SAVIA también trae VALOR_GLOSA,
        # pero con NUMERO_FACTURA y COD_SERVICIO.
        senas=("FACTURA", "NOMBRE", "CANT", "VALOR_GLOSA", "COD_GLOSA", "CONCEPTO"),
        columnas=6,
        ayuda=(
            "Consolidado de glosas de FAMILIAR (FACTURA, NOMBRE, CANT, VALOR_GLOSA, "
            "COD_GLOSA, CONCEPTO). No manda el código del servicio, sólo el nombre: el "
            "renglón se ubica por el porcentaje de la glosa sobre lo facturado y, donde "
            "varios dan ese valor, por el nombre."
        ),
    ),
    Entidad(
        id="axa",
        nombre="AXA COLPATRIA (SOAT)",
        corto="AXA",
        modulo="organizar_objeciones_axa",
        # El código SOAT, lo cobrado y lo liquidado no los usa ninguna otra
        # entidad: son los que separan este archivo del de NORSALUD o CAPITAL,
        # que también traen VALOR GLOSA. Van también los nombres cortos que el
        # bot ya lee («Código SOAT», «Liquidado»): sin ellos, un archivo con
        # FACTURA y OBSERVACIONES se iba a SALUD TOTAL y salía en ceros.
        senas=(
            "NO. FACTURA",
            "CODIGO PROCE. (SOAT)",
            "CODIGO SOAT",
            "COD. SOAT",
            "OBSERVACIONES DE AXA (TEXTO LITERAL DEL PDF)",
            "COBRADO",
            "VALOR COBRADO",
            "LIQUIDADO (RECONOCIDO AXA)",
            "LIQUIDADO",
            "VALOR LIQUIDADO",
            "VALOR GLOSA",
        ),
        columnas=9,
        ayuda=(
            "Glosa de AXA COLPATRIA (SOAT): la liquidación de reclamación en PDF, una o "
            "varias, o el Excel con la hoja GLOSA y, si viene, la hoja DETALLE ITEMS con "
            "los medicamentos y materiales. AXA no manda el código de glosa (sale de la "
            "clasificación por causal que aprobó Yesid, OT-05) y cobra por código "
            "SOAT: los procedimientos van con ese código, y los medicamentos y materiales "
            "con el del DGH, por el nombre."
        ),
    ),
    Entidad(
        id="mundial",
        nombre="SEGUROS MUNDIAL (SOAT)",
        # Como lo pidió Yesid el 28-10-2026: «OBJECIONES_SEGUROS MUNDIAL_[Fecha]».
        corto="SEGUROS MUNDIAL",
        modulo="organizar_objeciones_mundial",
        # No se reconoce por encabezados: llega en PDF y se reconoce por su
        # texto («LIQUIDACION DE SINIESTROS SOAT»).
        senas=(),
        columnas=0,
        ayuda=(
            "Liquidación de siniestros SOAT de SEGUROS MUNDIAL en PDF («LIQ-…»), una o "
            "varias, cada una con sus reclamaciones. Se cargan los renglones objetados; "
            "los procedimientos van con el SOAT que nombra MUNDIAL y los medicamentos e "
            "insumos con el código del DGH."
        ),
        formato="pdf",
    ),
    Entidad(
        id="positiva",
        nombre="POSITIVA (ARL)",
        corto="POSITIVA",
        modulo="organizar_objeciones_positiva",
        # Tampoco se reconoce por encabezados: llega en PDF y se reconoce por
        # su texto («Notificación de glosa» de Positiva Compañía de Seguros).
        senas=(),
        columnas=0,
        ayuda=(
            "Notificación de glosa de POSITIVA en PDF («ESTADO_DE_GLOSA_INICIAL…»), una "
            "o varias. Cada registro trae el código de glosa, el servicio con su "
            "código, la observación y el valor: va con el código que nombra POSITIVA "
            "si la factura lo tiene en DGH, y si no, por el nombre y el valor."
        ),
        formato="pdf",
    ),
    Entidad(
        id="capital",
        nombre="CAPITAL SALUD",
        corto="CAPITAL_SALUD",
        modulo="organizar_objeciones_capital",
        # «DESCRIPCIONGLOSA» (sin espacio) es la seña que no comparte con nadie:
        # ahí adentro va el código de glosa, que no viene en columna propia.
        senas=("FACTURA", "DESCRIPCIONGLOSA", "VALOR GLOSA", "OBSERVACION"),
        columnas=6,
        ayuda=(
            "Export de CAPITAL SALUD. No manda código de servicio (sólo el nombre, "
            "con guiones) ni columna de código de glosa: ese va dentro de "
            "«DescripcionGlosa»."
        ),
    ),
    Entidad(
        id="policia",
        nombre="POLICÍA NACIONAL",
        corto="POLICIA",
        modulo="organizar_objeciones_policia",
        # No se reconoce por encabezados: el primer renglón es el membrete. Se
        # reconoce por él («POLICÍA NACIONAL», «CERTIFICACIÓN DE AUDITORÍA
        # MÉDICA») y por el cuadro de abajo (14-12-2026, radicación 4436).
        senas=(),
        columnas=0,
        ayuda=(
            "Certificación de auditoría médica – glosa de la POLICÍA NACIONAL (Excel, hoja "
            "CONTRATOS). Cada glosa del MOTIVO va en su renglón; la hoja de gastos, ítem "
            "por ítem, con el código del DGH de cada uno, si las piezas suman el VR. GLOSA."
        ),
    ),
    Entidad(
        id="secretaria",
        nombre="SECRETARÍA DE SALUD",
        corto="SECRETARIA",
        modulo="organizar_objeciones_secretaria",
        # Los bloques de tres columnas hacia la derecha y el total al final: OBJ.
        # GENERAL y OBJ. ESPECIFICA no los trae nadie más (17-12-2026, 68 facturas).
        senas=("FACTURA", "OBJ. GENERAL", "OBJ. ESPECIFICA", "VALOR TOTAL GLOSA"),
        columnas=9,
        ayuda=(
            "Glosa de la SECRETARÍA DE SALUD (Excel): por factura, bloques de OBJ. GENERAL, "
            "OBJ. ESPECIFICA y VALOR hacia la derecha, y el VALOR TOTAL GLOSA al final. Cada "
            "valor del texto va en su renglón, con su código de glosa y el servicio del DGH "
            "que nombra, y cada factura suma su VALOR TOTAL GLOSA."
        ),
    ),
)


def catalogo_entidades() -> list[dict[str, Any]]:
    """Las entidades que la pantalla puede ofrecer."""
    return [e.como_dict() for e in ENTIDADES]


def _encabezados(datos: bytes) -> list[str]:
    """Los encabezados de la primera hoja con contenido, normalizados.

    Sin los vínculos a otros libros (`keep_links=False`): la certificación de la
    Policía del 14-12-2026 trae la copia de uno de 87 MB, y solo abrirla tardaba
    13 segundos. Los encabezados salen de la propia hoja.
    """
    from openpyxl import load_workbook

    cruce = _cargar("_cruce_dgh")
    with tempfile.TemporaryDirectory(prefix="objeciones-") as carpeta:
        ruta = Path(carpeta) / "entrada.xlsx"
        ruta.write_bytes(datos)
        try:
            wb = load_workbook(filename=str(ruta), data_only=True, read_only=True, keep_links=False)
        except Exception as exc:  # archivo corrupto o que no es Excel
            raise ErrorObjeciones(
                "No pude abrir el archivo: ¿seguro que es un Excel (.xlsx)?"
            ) from exc
        try:
            # Una hoja que se llama GLOSA va primero: en el archivo de AXA la de
            # los ítems (DETALLE ITEMS) puede quedar adelante, y con ésa el
            # archivo no se reconocía.
            hojas = sorted(wb.worksheets, key=lambda w: cruce.norm_header(w.title) != "GLOSA")
            for ws in hojas:
                fila = next(ws.iter_rows(values_only=True), None)
                if fila and any(fila):
                    return [cruce.norm_header(c) for c in fila if c is not None]
            return []
        finally:
            wb.close()


def es_pdf(datos: bytes) -> bool:
    """Un PDF empieza por %PDF: es lo único que no llega en Excel."""
    return datos[:4] == b"%PDF"


def detectar_entidad(datos: bytes) -> Entidad:
    """Adivina de quién es el archivo por sus encabezados.

    Gana la entidad que tenga más señas presentes; si ninguna llega a dos, se
    devuelve un error que dice qué se leyó, en vez de procesar a ciegas con el
    lector equivocado (que es como salen los archivos malos sin que se note).

    Un PDF es de SEGUROS MUNDIAL si es su liquidación de siniestros SOAT, de
    POSITIVA si es su notificación de glosa, de AXA COLPATRIA si es su
    liquidación de reclamación SOAT, y si no, de EMSSANAR. Hasta el 28-10-2026
    todo PDF se tomaba como de EMSSANAR, y la liquidación de MUNDIAL no pasaba;
    con la notificación de POSITIVA pasaba lo mismo hasta el 10-11-2026, y con
    la liquidación de AXA hasta el 25-11-2026.

    Un Excel que ninguna entidad reconoce por los encabezados puede ser la
    certificación de glosa de la POLICÍA: su primer renglón es el membrete, y
    se reconoce por él (14-12-2026). Se mira solo entonces, para no abrir dos
    veces el Excel de las demás.
    """
    if es_pdf(datos):
        if _cargar("organizar_objeciones_mundial").es_liquidacion_mundial(datos):
            return entidad_por_id("mundial")
        if _cargar("organizar_objeciones_positiva").es_notificacion_positiva(datos):
            return entidad_por_id("positiva")
        if _cargar("organizar_objeciones_axa").es_liquidacion_axa(datos):
            return entidad_por_id("axa")
        return entidad_por_id("emssanar")

    cabecera = set(_encabezados(datos))
    puntajes = [(sum(1 for s in e.senas if s in cabecera), e) for e in ENTIDADES]
    puntajes.sort(key=lambda p: p[0], reverse=True)
    mejor, entidad = puntajes[0]
    # Antes de decir que está vacío: `_encabezados` lee solo el primer renglón de
    # cada hoja, y el de la certificación de la Policía puede venir en blanco.
    if mejor < 2 and _cargar("organizar_objeciones_policia").es_certificacion_policia(datos):
        return entidad_por_id("policia")
    if not cabecera:
        raise ErrorObjeciones("El archivo de la entidad está vacío.")
    if mejor < 2:
        leidos = ", ".join(sorted(cabecera)[:8])
        raise ErrorObjeciones(
            "No reconozco de qué entidad es este archivo. Encabezados leídos: "
            f"{leidos}. Escoja la entidad a mano si el formato cambió."
        )
    return entidad


def entidad_por_id(id_entidad: str) -> Entidad:
    for e in ENTIDADES:
        if e.id == id_entidad:
            return e
    raise ErrorObjeciones(f"No conozco la entidad '{id_entidad}'.")


# ─── Utilidades ──────────────────────────────────────────────────────────────


def _fecha(valor: str | date | datetime | None) -> datetime:
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)
    texto = (valor or "").strip()
    if not texto:
        # Hoy en Bogotá: es la fecha del cargue (G-01). La del servidor en UTC ya
        # es mañana después de las 7 p. m. (10-11-2026).
        hoy = ahora_bogota().date()
        return datetime(hoy.year, hoy.month, hoy.day)
    try:
        return datetime.strptime(texto, "%Y-%m-%d")
    except ValueError as exc:
        raise ErrorObjeciones(f"Fecha inválida: '{texto}'. Se espera AAAA-MM-DD.") from exc


# ─── El resultado ────────────────────────────────────────────────────────────


@dataclass
class Resultado:
    """Lo que la pantalla necesita mostrar y lo que el auditor descarga."""

    entidad: str
    entidad_id: str
    fecha: str
    facturas: int
    objeciones: int
    valor_total: int
    confianza: dict[str, int] = field(default_factory=dict)
    revisar: list[dict[str, Any]] = field(default_factory=list)
    por_factura: list[dict[str, Any]] = field(default_factory=list)
    reglas_ok: bool = True
    fallas_reglas: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    # PN-59: los renglones negativos o en cero, para aclararlos con la entidad.
    # Solo se listan: desde el 09-12-2026 no frenan la descarga (DGH-20).
    por_aclarar: list[dict[str, Any]] = field(default_factory=list)
    nombre_objeciones: str = ""
    nombre_cruce: str = ""
    objeciones_xlsx: bytes = b""
    cruce_xlsx: bytes = b""

    @property
    def ubicadas(self) -> int:
        return self.confianza.get("ALTA", 0) + self.confianza.get("MEDIA", 0)

    @property
    def pendientes(self) -> int:
        """Lo que hay que mirar a mano: cruce débil, sin cruce o con alerta."""
        return len(self.revisar)

    def resumen(self) -> dict[str, Any]:
        """El resultado SIN los archivos, para responder en JSON."""
        return {
            "entidad": self.entidad,
            "entidad_id": self.entidad_id,
            "fecha": self.fecha,
            "facturas": self.facturas,
            "objeciones": self.objeciones,
            "valor_total": self.valor_total,
            "confianza": self.confianza,
            "ubicadas": self.ubicadas,
            "pendientes": self.pendientes,
            "revisar": self.revisar,
            "por_factura": self.por_factura,
            "reglas_ok": self.reglas_ok,
            "fallas_reglas": self.fallas_reglas,
            "avisos": self.avisos,
            "por_aclarar": self.por_aclarar,
            "nombre_objeciones": self.nombre_objeciones,
            "nombre_cruce": self.nombre_cruce,
        }


# ─── El armado, entidad por entidad ──────────────────────────────────────────
#
# Todos reciben la LISTA de archivos que subió el auditor: casi todas las
# entidades mandan uno solo, pero EMSSANAR manda un PDF por factura.


def _uno(rutas: list[Path]) -> Path:
    """El único archivo esperado; si vienen varios se avisa en vez de ignorarlos."""
    if len(rutas) > 1:
        raise ValueError(
            f"Esta entidad manda un solo Excel por lote. Subió {len(rutas)} archivos: deje uno."
        )
    return rutas[0]


# Lo que el bot leyó como objeción en el archivo de la entidad, antes de juntar
# dobles glosas o poner topes: con eso se compara el total del archivo (P-04).
_LO_QUE_TRAE_LA_ENTIDAD: ContextVar[int | None] = ContextVar("lo_que_trae_la_entidad", default=None)


def _avisar_omitidos(bot, omitidos: list[dict], valores, avisos: list[str]) -> None:
    """Lo que el archivo de la entidad trae y no es objeción se dice en pantalla.

    El renglón TOTAL del pie no entra (entraba como objeción, con «TOTAL» por
    factura, y el total salía más del doble) y se compara con la suma; una fila
    con valor pero sin factura ya no se pierde en silencio (06-10-2026).

    09-12-2026 (P-04): la suma queda guardada para compararla con el total del
    archivo terminado.
    """
    suma = sum(int(v or 0) for v in valores)
    _LO_QUE_TRAE_LA_ENTIDAD.set(suma)
    avisos.extend(bot.avisos_de_omitidos(omitidos, suma))


def _filas_famisanar(
    bot,
    rutas: list[Path],
    ruta_dgh: Path,
    fecha: datetime,
    servicios,
    trazas,
    avisos,
    errores: Sequence[Path] = (),
    fuera: list[dict] | None = None,
) -> list[dict]:
    ruta = _uno(rutas)
    omitidos: list[dict] = []
    registros = bot.construir_registros(
        ruta,
        fecha=fecha,
        consecutivo=1,
        codigo_sufijo="01",
        mapa_codigos=None,
        servicios_dgh=servicios,
        trazas=trazas,
        omitidos=omitidos,
    )
    # El TOTAL del pie se compara con lo que glosó FAMISANAR, antes de ajustar.
    _avisar_omitidos(bot, omitidos, (r["CROVALOBJ"] for r in registros), avisos)
    # 23-11-2026: los dobles (DGH-19) y el copago (P-241, OT-11). Con el
    # archivo de errores de DGH se pone el tope y se completa lo que no cabe.
    bot.ajustar_lo_que_dgh_no_deja(
        registros,
        trazas,
        servicios,
        ruta_dgh=ruta_dgh,
        errores=list(errores),
        avisos=avisos,
        fuera=fuera,
    )
    return registros


def _filas_dispensario(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    ruta = _uno(rutas)
    omitidos: list[dict] = []
    objeciones = bot.leer_excel_glosa_inicial(ruta, omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    filas = bot.filas_desde_excel(objeciones, fecha, servicios, trazas)
    # Ese bot devuelve listas posicionales; acá se usan dicts como los demás.
    return [dict(zip(bot.ENCABEZADOS, f, strict=True)) for f in filas]


def _filas_savia(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    ruta = _uno(rutas)
    omitidos: list[dict] = []
    registros = bot.construir_registros(
        ruta,
        fecha=fecha,
        consecutivo=1,
        codigo_sufijo="01",
        mapa_codigos=None,
        servicios_dgh=servicios,
        trazas=trazas,
        omitidos=omitidos,
    )
    _avisar_omitidos(bot, omitidos, (r["CROVALOBJ"] for r in registros), avisos)
    return registros


def _filas_saludtotal(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    ruta = _uno(rutas)
    omitidos: list[dict] = []
    registros = bot.construir_registros(
        ruta,
        fecha=fecha,
        consecutivo=1,
        servicios_dgh=servicios,
        trazas=trazas,
        omitidos=omitidos,
    )
    _avisar_omitidos(bot, omitidos, (r["CROVALOBJ"] for r in registros), avisos)
    return registros


def _filas_mutual(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    # MUTUAL lista el mismo servicio bajo varios conceptos de glosa pero lo
    # cuenta una sola vez: sin fusionar, el archivo reclamaría de más.
    omitidos: list[dict] = []
    leidas = bot.leer_mutual(_uno(rutas), omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in leidas), avisos)
    objeciones = bot.fusionar_dobles_glosas(leidas)
    # Y si junta algo, el auditor lo ve en pantalla con la diferencia exacta
    # (24-09: la encontró sumando a mano).
    if resumen := bot.resumen_dobles_glosas(objeciones):
        avisos.append(resumen)
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


def _filas_sanitas(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    ruta = _uno(rutas)
    omitidos: list[dict] = []
    objeciones = bot.leer_sanitas(ruta, omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


# GENUSUARIO4 con el que la pantalla firma todos los cargues, el mismo de los
# demás bots (el de VCO por consola escribe "CARTERA").
GENUSUARIO4_PANTALLA = "999"


@dataclass
class _ConfigVco:
    """Lo que el bot de VCO espera de su `argparse` cuando lo llama la pantalla."""

    fecha_documento: date
    fecha_objecion: date
    consecutivo_inicial: int = 1
    referencia: str = ""
    usuario: str = GENUSUARIO4_PANTALLA
    centro_costos: str = ""  # regla fija: CTNCENCOS va vacía
    tipo_objecion: str = ""  # vacío = se decide por factura (0/1/2)
    sin_prefijo: bool = False
    detalle_servicio: bool = False


def _filas_vco(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    ruta = _uno(rutas)
    formato, filas, idx = bot.leer_entrada(ruta, None)
    if formato != "consolidado":
        raise ValueError(
            "Ese archivo ya viene en formato OBJECIONES (16 columnas). Acá se "
            "sube el consolidado del acta del portal VCO, el de NUMERO FACTURA "
            "y VALOR GLOSA."
        )
    cfg = _ConfigVco(fecha_documento=fecha.date(), fecha_objecion=fecha.date())
    omitidos: list[dict] = []
    registros = bot.consolidado_a_registros(
        filas, idx, cfg, servicios_dgh=servicios, trazas=trazas, omitidos=omitidos
    )
    _avisar_omitidos(bot, omitidos, (r["CROVALOBJ"] for r in registros), avisos)
    return registros


def _aviso_emssanar_no_cuadra(factura: str, res: dict) -> str:
    """Los renglones del PDF de EMSSANAR no suman lo que dice su encabezado (P-04).

    El bot lo dice en la consola desde siempre («NO CUADRA»); la pantalla no lo
    mostraba (lo vieron los revisores el 06-10-2026). Solo avisa: los renglones
    entran como vienen (regla 5).
    """
    dinero = _cargar("_dinero")
    suma = int(res.get("suma") or 0)
    esperado = int((res.get("encabezado") or {}).get("valor_objetado") or 0)
    diferencia = esperado - suma
    return (
        f"{factura}: los renglones del PDF de EMSSANAR suman {dinero.a_texto(suma)} y el "
        f"encabezado dice {dinero.a_texto(esperado)}: NO CUADRA por "
        f"{dinero.a_texto(abs(diferencia))} "
        f"({'faltan' if diferencia > 0 else 'sobran'} en el archivo). Revise el PDF."
    )


def _filas_emssanar(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    """EMSSANAR manda un PDF por factura; se procesan todos de una vez."""
    filas: list[dict] = []
    vistas: set[str] = set()
    for consec, ruta in enumerate(sorted(rutas), start=1):
        try:
            res = bot.procesar_pdf(ruta)
        except Exception as exc:
            raise ValueError(
                f"No pude leer el PDF «{ruta.name}»: ¿es una objeción de ripslink "
                f"(«Objeción a Factura N° HUS…»)? ({exc})"
            ) from exc
        factura = res["encabezado"].get("factura") or bot.normalizar_factura(
            ruta.stem.split("_")[-1]
        )
        if factura in vistas:  # el mismo PDF subido dos veces
            # P-19 (G-73): ya no se descarta callado (06-10-2026).
            avisos.append(
                f"El PDF número {consec} es otra vez la factura {factura}: no se tomó dos "
                "veces. Si es otra objeción de la misma factura, revísela a mano."
            )
            continue
        vistas.add(factura)
        # P-04 (G-73): la consola decía «NO CUADRA» y la pantalla no.
        if not res.get("cuadra", True):
            avisos.append(_aviso_emssanar_no_cuadra(factura, res))
        for renglon in res["renglones"]:
            filas.append(
                bot.renglon_a_fila(
                    renglon,
                    consec=consec,
                    factura=factura,
                    fecha=res["encabezado"].get("fecha_objecion") or fecha,
                    usuario=GENUSUARIO4_PANTALLA,
                    tipobj=0,  # provisional: la regla lo decide por factura
                    servicios_dgh=servicios,
                    trazas=trazas,
                )
            )
    return bot.aplicar_crotipobj_por_factura(filas)


# El ADRES tiene su propio motor de homologación (SOAT↔CUPS, topes de valor,
# lotes de 300 facturas), así que no usa el cruce de `_cruce_dgh`. Para que la
# pantalla muestre el mismo resumen, sus métodos se traducen a confianzas.
_CONFIANZA_ADRES = {
    "codigo directo": "ALTA",
    "homologado SOAT→CUPS": "ALTA",
    "descripcion igual": "ALTA",
    "descripcion empieza igual": "MEDIA",
    "valor + palabras en comun": "MEDIA",
    "descripcion parecida": "MEDIA",
}


def _filas_adres(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
):
    """El Excel de glosas del ADRES, más el homologador CUPS↔SOAT si lo suben.

    El segundo archivo (opcional) es el Homologador Gold Standard: sin él, los
    códigos SOAT del ADRES sólo cruzan por nombre y valor.
    """
    glosas = rutas[0]
    homologador = rutas[1] if len(rutas) > 1 else None
    if len(rutas) > 2:
        raise ValueError(
            "Para el ADRES se suben uno o dos archivos: el Excel de glosas y, "
            f"si lo tiene, el homologador CUPS↔SOAT. Subió {len(rutas)}."
        )

    filas_adres = bot.leer_adres(glosas)
    if not filas_adres:
        raise ValueError(
            "No encontré ninguna glosa en ese archivo. ¿Es el Excel de glosas "
            "del ADRES, el que arma el auditor con la clasificación y el valor "
            "aceptado de cada renglón?"
        )
    soat_a_cups = bot.leer_homologador(homologador) if homologador else {}
    conversion = bot.construir_registros(
        filas_adres,
        bot.leer_dgh(ruta_dgh),
        soat_a_cups,
        fecha=fecha,
    )

    for registro, resolucion in zip(conversion.registros, conversion.resoluciones, strict=True):
        factura = str(registro["CRNCXC"])
        # El grupo no sale del código (el ADRES usa 3106, 3209…): lo dice la
        # clasificación, que el bot ya resumió por factura.
        registro["_grupos"] = sorted(conversion.grupos.get(factura, set()))
        trazas.append(
            {
                "factura": factura,
                "codigo_objecion": registro["CRNCONOBJ"] or "",
                "valor": int(registro["CROVALOBJ"] or 0),
                "cod_entidad": "",
                "desc_entidad": "",
                "unitario_entidad": 0,
                "observacion": registro["CRDOBSERV"] or "",
                "servicio_dgh": resolucion.candidato_desc or "",
                "cod_dgh": registro["SLNSERPRO"] or "",
                "unitario_dgh": int(resolucion.tope_servicio or 0),
                "centro_costo": resolucion.centro_costo or "",
                "confianza": _CONFIANZA_ADRES.get(resolucion.metodo, "SIN CRUCE")
                if registro["SLNSERPRO"]
                else "SIN CRUCE",
                "motivos": resolucion.metodo or "",
                "puntaje": 0,
                "aviso": "" if registro["SLNSERPRO"] else _cargar("_cruce_dgh").AVISO_SIN_CRUCE,
            }
        )
    return conversion.registros


def _filas_capital(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    omitidos: list[dict] = []
    objeciones = bot.leer_capital(_uno(rutas), omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


def _filas_cajacopi(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    omitidos: list[dict] = []
    objeciones = bot.leer_cajacopi(_uno(rutas), omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


def _filas_norsalud(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    omitidos: list[dict] = []
    objeciones = bot.leer_norsalud(_uno(rutas), omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


def _filas_familiar(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    omitidos: list[dict] = []
    objeciones = bot.leer_familiar(_uno(rutas), omitidos=omitidos)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    # Que la pantalla diga cómo glosó FAMILIAR: el 08-10 repartió el saldo
    # entero de cada factura al 38 % de cada renglón.
    avisos.extend(bot.avisos_del_lote(objeciones, servicios))
    return bot.construir_filas(objeciones, fecha, servicios, trazas)


def _filas_axa(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    omitidos: list[dict] = []
    pdfs = [r for r in rutas if r.suffix.lower() == ".pdf"]
    if pdfs and len(pdfs) != len(rutas):
        raise ErrorObjeciones(
            "De AXA suba las liquidaciones en PDF o el Excel de la hoja GLOSA, no los dos."
        )
    if pdfs:
        # La liquidación en PDF (25-11-2026), una o varias: el bot se para si
        # una no cuadra con sus propios totales.
        objeciones = bot.leer_axa_pdf(pdfs, avisos)
        if not objeciones:
            raise ValueError("Las liquidaciones de AXA no traen ningún renglón objetado.")
    else:
        objeciones = bot.leer_axa(_uno(rutas), omitidos=omitidos)
        _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    # La pantalla dice cuánto de la glosa de AXA no cabe en el DGH (NO CUADRA)
    # y de dónde salen los códigos de glosa, que AXA no manda.
    filas = bot.construir_filas(objeciones, fecha, servicios, trazas, avisos)
    # Los procedimientos van con el código SOAT que nombra AXA (P-80): para
    # las reglas, ése tampoco es un código inventado.
    servicios.update(bot.lineas_para_verificar(objeciones, servicios))
    return filas


def _filas_mundial(
    bot,
    rutas: list[Path],
    ruta_dgh: Path,
    fecha: datetime,
    servicios,
    trazas,
    avisos,
    fuera: list[dict] | None = None,
) -> list[dict]:
    """Las liquidaciones de SEGUROS MUNDIAL, todas juntas (varias por PDF).

    Las ratificaciones no van en el archivo (Yesid, 25-11-2026): salen en
    «Para revisar» y en la hoja REVISAR."""
    ratificadas: list[dict] = []
    reclamos = bot.leer_liquidaciones(rutas, avisos, ratificadas)
    if fuera is not None:
        fuera.extend(bot.trazas_de_ratificadas(ratificadas))
    if not reclamos and ratificadas:
        raise ValueError(
            "El PDF solo trae ratificaciones de MUNDIAL ("
            + ", ".join(r["factura"] for r in ratificadas)
            + "): no hay glosas nuevas para el OBJECIONES. Se trabajan como ratificadas."
        )
    objeciones = bot.objeciones_de(reclamos)
    if not objeciones:
        return []
    filas = bot.construir_filas(objeciones, fecha, servicios, trazas, avisos)
    avisos.extend(bot.topes_del_lote(filas, reclamos, servicios))
    avisos.extend(bot.avisos_del_lote(objeciones, reclamos, servicios))
    # Los procedimientos van con el SOAT que nombra MUNDIAL (P-80): para las
    # reglas, ése tampoco es un código inventado. Va después del cruce, para
    # que no cuente como un servicio del DGH.
    servicios.update(bot.lineas_para_verificar(reclamos, servicios))
    return filas


def _filas_positiva(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    """Las notificaciones de glosa de POSITIVA, todas juntas (una por PDF)."""
    notificaciones = bot.leer_notificaciones(rutas, avisos)
    objeciones = bot.objeciones_de(notificaciones)
    if not objeciones:
        return []
    filas = bot.construir_filas(objeciones, fecha, servicios, trazas)
    # Qué código quedó en lugar del que nombró POSITIVA, y lo que DGH puede
    # devolver por el valor.
    avisos.extend(bot.avisos_del_lote(notificaciones, objeciones, filas, servicios))
    return filas


def _filas_policia(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    """La certificación de glosa de la POLICÍA NACIONAL (un Excel)."""
    omitidos: list[dict] = []
    certificacion = bot.leer_certificacion(_uno(rutas), omitidos=omitidos)
    objeciones = bot.objeciones_de(certificacion)
    _avisar_omitidos(bot, omitidos, (o["valor"] for o in objeciones), avisos)
    filas = bot.construir_filas(objeciones, fecha, servicios, trazas)
    # Lo que se partió por ítems, los códigos que quedaron distintos y las
    # facturas que no están en el export.
    avisos.extend(bot.avisos_del_lote(certificacion, objeciones, filas, servicios))
    return filas


def _filas_secretaria(
    bot, rutas: list[Path], ruta_dgh: Path, fecha: datetime, servicios, trazas, avisos
) -> list[dict]:
    """La glosa de la SECRETARÍA DE SALUD (un Excel, los bloques hacia la derecha).

    Cada «$…» del texto va en su renglón, con el código de glosa y el servicio del
    DGH que le corresponden, y cada factura suma su VALOR TOTAL GLOSA, en pesos
    enteros (17-12-2026)."""
    facturas, avisos_lectura = bot.leer_secretaria(_uno(rutas))
    avisos.extend(avisos_lectura)
    # Lo que glosó la Secretaría, sin los centavos que DGH no recibe (P-04).
    _LO_QUE_TRAE_LA_ENTIDAD.set(bot.lo_glosado_en_pesos(facturas))
    filas, suma = bot.construir_filas(facturas, fecha, servicios, trazas)
    # Factura por factura, si suma su VALOR TOTAL GLOSA, y los centavos que no van.
    avisos.extend(bot.avisos_del_lote(facturas, suma))
    return filas


_ARMADORES = {
    "famisanar": _filas_famisanar,
    "dispensario": _filas_dispensario,
    "savia": _filas_savia,
    "saludtotal": _filas_saludtotal,
    "sanitas": _filas_sanitas,
    "vco": _filas_vco,
    "emssanar": _filas_emssanar,
    "adres": _filas_adres,
    "mutual": _filas_mutual,
    "capital": _filas_capital,
    "cajacopi": _filas_cajacopi,
    "norsalud": _filas_norsalud,
    "familiar": _filas_familiar,
    "axa": _filas_axa,
    "mundial": _filas_mundial,
    "positiva": _filas_positiva,
    "policia": _filas_policia,
    "secretaria": _filas_secretaria,
}

# Cuántas facturas se nombran en el aviso; las demás se cuentan.
_FACTURAS_EN_EL_AVISO = 10

# Las entidades cuyo bot sabe leer el archivo de errores de DGH (la hoja
# VALIDACIONIMPORTACION) para poner el tope del copago. 23-11-2026: FAMISANAR.
CON_ERRORES_DGH = frozenset({"famisanar"})
# Las que pueden dejar renglones de la entidad fuera del archivo, a la vista en
# «Para revisar»: FAMISANAR (DGH-19) y MUNDIAL (las ratificaciones, 25-11-2026).
CON_FUERA = frozenset({"famisanar", "mundial"})


def renglones_por_aclarar(revision: list[dict]) -> list[dict]:
    """Los renglones con valor negativo o en cero, tal como van en el archivo.

    24-10-2026. Un archivo de la entidad con −5.800 en una glosa salía tal
    cual en el cargue, sin que la pantalla dijera nada. Qué es ese renglón
    (un reverso, un error de la entidad, algo que ya no se objeta) no se sabe
    sin mirarlo. Por la regla 5 el archivo lleva el 100% de los renglones y
    no se cambia ningún valor: no se tocan.

    19-11-2026 (PN-59). Yesid, sobre P-111, escogió «Aclararlos antes de
    subir»: «El archivo no se sube hasta aclararlos con la entidad; la
    pantalla los lista para eso». Esta es la lista.

    09-12-2026 (DGH-20). La lista frenaba la descarga hasta marcar «Ya los
    aclaré con la entidad», y Yesid pidió «quitale la prohibicion y que si se
    pueda descargar ese archivo». Desde entonces solo informa.

    09-12-2026 (P-266, G-73: «B: confirmo todas»). El renglón cuyo valor no es un
    número («abc», un texto pegado) también entra: tampoco se puede subir sin saber
    qué es. Va con `valor` en `None` y su texto tal cual en `valor_texto`.
    """
    salida: list[dict] = []
    for r in revision:
        try:
            valor = float(r["valor"] or 0)
        except (TypeError, ValueError):
            salida.append(
                {
                    "factura": str(r["factura"] or ""),
                    "codigo_glosa": str(r.get("codigo_glosa") or ""),
                    "servicio": str(r.get("slnserpro") or ""),
                    "valor": None,
                    "valor_texto": str(r["valor"])[:60],
                }
            )
            continue
        if valor > 0:
            continue
        salida.append(
            {
                "factura": str(r["factura"] or ""),
                "codigo_glosa": str(r.get("codigo_glosa") or ""),
                "servicio": str(r.get("slnserpro") or ""),
                "valor": valor,
            }
        )
    return salida


def _avisos_de_valor_no_positivo(revision: list[dict]) -> list[str]:
    """El aviso del lote con los renglones por aclarar (ver `renglones_por_aclarar`)."""
    por_aclarar = renglones_por_aclarar(revision)
    renglones = len(por_aclarar)
    facturas: list[str] = []
    for r in por_aclarar:
        if r["factura"] not in facturas:
            facturas.append(r["factura"])
    if not renglones:
        return []
    nombradas = ", ".join(f for f in facturas[:_FACTURAS_EN_EL_AVISO] if f) or "sin número"
    if len(facturas) > _FACTURAS_EN_EL_AVISO:
        nombradas += f" y {len(facturas) - _FACTURAS_EN_EL_AVISO} más"
    cuales = "factura" if len(facturas) == 1 else "facturas"
    # P-266: lo dice solo si hay alguno cuyo valor no es un número.
    como = (
        "con valor negativo, en cero o que no es un número"
        if any(r["valor"] is None for r in por_aclarar)
        else "con valor negativo o en cero"
    )
    if renglones == 1:
        return [
            f"1 renglón {como} ({cuales} {nombradas}): "
            "aclárelo con la entidad antes de subir el archivo a DGH."
        ]
    return [
        f"{renglones} renglones {como} ({cuales} {nombradas}): "
        "aclárelos con la entidad antes de subir el archivo a DGH."
    ]


def procesar(
    archivo_entidad: bytes | Sequence[bytes],
    archivo_dgh: bytes,
    entidad_id: str | None = None,
    fecha: str | date | datetime | None = None,
    errores: Sequence[bytes] = (),
) -> Resultado:
    """Arma los dos archivos a partir de lo que subió el auditor.

    `archivo_entidad` es el Excel de glosas de la entidad; EMSSANAR manda PDF
    en vez de Excel, y uno por factura, así que también se acepta una lista.

    `errores` son los archivos de errores que devolvió DGH al grabar el cargue
    de este mismo lote (FAMISANAR, desde el 23-11-2026): con ellos se pone el
    tope del copago y se completa lo que no cabe.
    """
    crudos = (
        [archivo_entidad]
        if isinstance(archivo_entidad, (bytes, bytearray))
        else list(archivo_entidad)
    )
    archivos = [bytes(a) for a in crudos if a]
    if not archivos:
        raise ErrorObjeciones("Falta el archivo de glosas de la entidad.")
    if not archivo_dgh:
        raise ErrorObjeciones(
            "Falta el export de servicios facturados del DGH. Sin él no se puede "
            "saber a qué servicio va cada objeción y el archivo saldría sin códigos."
        )
    de_errores = [bytes(e) for e in errores if e]
    for datos, cual in (
        [(a, "de la entidad") for a in archivos]
        + [(archivo_dgh, "del DGH")]
        + [(e, "de errores de DGH") for e in de_errores]
    ):
        if len(datos) > MAX_BYTES:
            raise ErrorObjeciones(f"El archivo {cual} pesa más de {MAX_BYTES // (1024 * 1024)} MB.")

    entidad = entidad_por_id(entidad_id) if entidad_id else detectar_entidad(archivos[0])
    if de_errores and entidad.id not in CON_ERRORES_DGH:
        raise ErrorObjeciones(
            f"El archivo de errores de DGH, por ahora, solo lo usa FAMISANAR (el tope del "
            f"copago). Para {entidad.nombre}, quítelo y vuelva a armar el archivo; los errores "
            "mándelos al chat con el OBJECIONES que se subió."
        )
    momento = _fecha(fecha)
    cruce = _cargar("_cruce_dgh")
    bot = _cargar(entidad.modulo)
    avisos: list[str] = []

    # Todo pasa dentro de una carpeta temporal que se borra sola: los archivos
    # del auditor no quedan tirados en el servidor.
    # 10-12-2026: si Windows no deja borrar un archivo porque quedó abierto, ese
    # error no puede tapar el de verdad. Ese día tapó el aviso de DGH-13 («no
    # trae la columna del código») y la pantalla dijo «error inesperado». Con
    # ignore_cleanup_errors se borra lo que se deja y el aviso llega al auditor.
    # El archivo que quedó abierto ese día ya se cierra
    # (`_cruce_dgh.leer_servicios_dgh`).
    with tempfile.TemporaryDirectory(prefix="objeciones-", ignore_cleanup_errors=True) as carpeta:
        base = Path(carpeta)
        ruta_dgh = base / "servicios_dgh.xlsx"
        salida_obj = base / "objeciones.xlsx"
        salida_cruce = base / "cruce.xlsx"
        ruta_dgh.write_bytes(archivo_dgh)
        rutas_errores = []
        for n, datos in enumerate(de_errores, start=1):
            ruta = base / f"errores_dgh_{n:02d}.xlsx"
            ruta.write_bytes(datos)
            rutas_errores.append(ruta)
        rutas_entidad = []
        for n, datos in enumerate(archivos, start=1):
            # El nombre importa: el bot de EMSSANAR saca la factura del PDF,
            # pero si el encabezado no la trae cae al nombre del archivo.
            ruta = base / f"glosas_{n:03d}{'.pdf' if es_pdf(datos) else '.xlsx'}"
            ruta.write_bytes(datos)
            rutas_entidad.append(ruta)

        try:
            # Sin la columna del código del DGH se para (DGH-13): con el CUPS, DGH
            # rechaza los procedimientos (FAMISANAR 23-NOV, 26-11-2026).
            servicios = cruce.leer_servicios_dgh(ruta_dgh, avisar=avisos.append, exigir_codigo=True)
        except ValueError as exc:
            raise ErrorObjeciones(str(exc)) from exc

        trazas: list[dict] = []
        # Los renglones de la entidad que no van en el archivo (los dobles de
        # FAMISANAR, DGH-19, y las ratificaciones de MUNDIAL): se muestran en
        # «Para revisar» y en la hoja REVISAR.
        fuera: list[dict] = []
        extra: dict[str, Any] = {}
        if entidad.id in CON_ERRORES_DGH:
            extra["errores"] = rutas_errores
        if entidad.id in CON_FUERA:
            extra["fuera"] = fuera
        # P-19 (G-73): las otras hojas con datos y las celdas combinadas del Excel de
        # la entidad se avisan; no cambia lo que entra. Del ADRES, solo su Excel de
        # glosas (el segundo archivo es el homologador).
        for ruta in rutas_entidad[:1] if entidad.id == "adres" else rutas_entidad:
            if ruta.suffix.lower() == ".xlsx":
                avisos.extend(cruce.avisos_del_libro(ruta))
        lectura = _LO_QUE_TRAE_LA_ENTIDAD.set(None)
        try:
            filas = _ARMADORES[entidad.id](
                bot, rutas_entidad, ruta_dgh, momento, servicios, trazas, avisos, **extra
            )
            lo_de_la_entidad = _LO_QUE_TRAE_LA_ENTIDAD.get()
        except ValueError as exc:
            # El aviso nombra el archivo de errores por lo que es, no por el
            # nombre que lleva en la carpeta temporal.
            texto = str(exc)
            for n, ruta in enumerate(rutas_errores, start=1):
                cual = "El archivo de errores de DGH"
                if len(rutas_errores) > 1:
                    cual += f" número {n}"
                texto = texto.replace(ruta.name, cual)
            raise ErrorObjeciones(texto) from exc
        except SystemExit as exc:
            # 24-10-2026. El bot de VCO, si no reconoce el Excel (un título
            # cambiado, una hoja sin filas), se despide como en la consola,
            # con SystemExit. Sin esto pasaba de largo por la ruta y apagaba
            # el motor para todos; ahora es el 400 de siempre, con su texto.
            rutas = {str(r): "el archivo de la entidad" for r in rutas_entidad}
            rutas |= {r.name: "el archivo de la entidad" for r in rutas_entidad}
            rutas |= {str(ruta_dgh): "el export del DGH", ruta_dgh.name: "el export del DGH"}
            raise ErrorObjeciones(
                mensaje_de_salida(
                    exc,
                    rutas=rutas,
                    que_hacer=(
                        "Revise que sea el archivo que mandó la entidad, sin cambiarle los "
                        "títulos de las columnas, y vuelva a subirlo."
                    ),
                )
            ) from exc
        finally:
            _LO_QUE_TRAE_LA_ENTIDAD.reset(lectura)
        if not filas:
            raise ErrorObjeciones("El archivo de la entidad no trae ninguna objeción.")
        # P-04 (Yesid, 09-12-2026, G-73): si el archivo no suma lo que trae la entidad,
        # se dice. Las que no pasan por esa lectura (EMSSANAR, MUNDIAL, POSITIVA, el PDF
        # de AXA y el ADRES) no tienen esta cuenta; EMSSANAR y el PDF de AXA comparan
        # con el total de su propio documento.
        if lo_de_la_entidad is not None:
            avisos.extend(
                cruce.aviso_del_total(
                    lo_de_la_entidad,
                    sum(int(f["CROVALOBJ"] or 0) for f in filas),
                    sum(int(t.get("valor") or 0) for t in fuera),
                )
            )

        # Las reglas fijas se comprueban sobre lo que se va a entregar.
        revision = [
            {
                "factura": f["CRNCXC"],
                "slnserpro": f["SLNSERPRO"],
                "ctncencos": f["CTNCENCOS"],
                "crotipobj": f["CROTIPOBJ"],
                "codigo_glosa": f["CRNCONOBJ"],
                "valor": f["CROVALOBJ"],
                # El ADRES no dice el grupo en el código: lo trae aparte.
                "grupos": f.get("_grupos"),
            }
            for f in filas
        ]
        fallas = cruce.verificar_reglas(revision, servicios)
        # Un servicio glosado por más de lo facturado es doble glosa: no cambia
        # el archivo, pero el auditor tiene que verlo antes de subirlo.
        avisos.extend(cruce.avisos_de_valor(revision, servicios))
        avisos.extend(_avisos_de_valor_no_positivo(revision))

        _escribir_objeciones(bot, entidad.id, filas, salida_obj)
        cruce.escribir_reporte_cruce(trazas, salida_cruce, entidad=entidad.nombre, fuera=fuera)

        sufijo = momento.strftime("%d%m%Y")
        corto = entidad.corto
        facturas = sorted({f["CRNCXC"] for f in filas})
        if len(facturas) > MAX_FACTURAS_DGH:
            avisos.append(
                f"El lote trae {len(facturas)} facturas y el DGH no recibe más de "
                f"{MAX_FACTURAS_DGH} por archivo: hay que partirlo antes de subirlo."
            )
        return Resultado(
            entidad=entidad.nombre,
            entidad_id=entidad.id,
            fecha=momento.strftime("%Y-%m-%d"),
            facturas=len(facturas),
            objeciones=len(filas),
            valor_total=sum(int(f["CROVALOBJ"] or 0) for f in filas),
            confianza={k: sum(1 for t in trazas if t["confianza"] == k) for k in CONFIANZAS},
            revisar=_filas_revisar(trazas) + _filas_revisar(fuera),
            por_factura=_por_factura(filas, trazas),
            reglas_ok=not fallas,
            fallas_reglas=fallas,
            avisos=avisos,
            por_aclarar=renglones_por_aclarar(revision),
            nombre_objeciones=f"OBJECIONES_{corto}_{sufijo}.xlsx",
            nombre_cruce=f"CRUCE_{corto}_{sufijo}.xlsx",
            objeciones_xlsx=salida_obj.read_bytes(),
            cruce_xlsx=salida_cruce.read_bytes(),
        )


def _escribir_objeciones(bot, entidad_id: str, filas: list[dict], salida: Path) -> None:
    """Cada bot escribe su Excel; el formato de celdas es el suyo."""
    if entidad_id == "saludtotal":
        bot.escribir_consolidado(filas, salida)
    elif entidad_id == "dispensario":
        bot.escribir_excel([[f[c] for c in bot.ENCABEZADOS] for f in filas], salida)
    elif entidad_id in (
        "sanitas",
        "mutual",
        "capital",
        "cajacopi",
        "norsalud",
        "familiar",
        "axa",
        "mundial",
        "positiva",
        "policia",
        "secretaria",
    ):
        bot.escribir_objeciones(filas, salida)
    elif entidad_id == "vco":
        bot.escribir_cargue([[f[c] for c in bot.COLUMNAS_CARGUE] for f in filas], salida)
    elif entidad_id == "emssanar":
        bot.escribir_excel(filas, salida)
    elif entidad_id == "adres":
        bot.escribir_objeciones(filas, salida)
    else:
        bot.escribir_consolidado(filas, salida)


def _filas_revisar(trazas: list[dict]) -> list[dict[str, Any]]:
    """Lo que el auditor tiene que mirar, listo para la tabla de la pantalla."""
    return [
        {
            "factura": t["factura"],
            "codigo_glosa": t["codigo_objecion"],
            "valor": t["valor"],
            "servicio_entidad": t["desc_entidad"],
            "codigo_entidad": t["cod_entidad"],
            "servicio_dgh": t["servicio_dgh"],
            "codigo_dgh": t["cod_dgh"],
            "confianza": t["confianza"],
            "motivos": t["motivos"],
            "aviso": t["aviso"],
        }
        for t in trazas
        if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE")
    ]


def _por_factura(filas: list[dict], trazas: list[dict]) -> list[dict[str, Any]]:
    """Una línea por factura: cuántas objeciones, cuánto y qué falta."""
    resumen: dict[str, dict[str, Any]] = {}
    for f in filas:
        d = resumen.setdefault(
            f["CRNCXC"],
            {"factura": f["CRNCXC"], "objeciones": 0, "valor": 0, "sin_codigo": 0, "tipo": 0},
        )
        d["objeciones"] += 1
        d["valor"] += int(f["CROVALOBJ"] or 0)
        d["sin_codigo"] += 1 if not f["SLNSERPRO"] else 0
        d["tipo"] = f["CROTIPOBJ"]
    pendientes: dict[str, int] = {}
    for t in trazas:
        if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"):
            pendientes[t["factura"]] = pendientes.get(t["factura"], 0) + 1
    for factura, d in resumen.items():
        d["revisar"] = pendientes.get(factura, 0)
    return sorted(resumen.values(), key=lambda d: d["factura"])
