r"""Consolidado en Excel de los certificados de radicación de NUEVA EPS (portal FACTRAMED).

QUÉ ES
------
Lee los certificados de radicación que entrega FACTRAMED, uno por lote
(«Certificado_Radicacion_<lote>_<guid>.pdf»), y arma un solo Excel. Lo pidió Yesid
el 03-12-2026: «luego de tener todo estos certificados vamos hacer un consolidado en
excel donde me traiga el numero del lote - numero de radicado - numero de factura -
valor radicado». Los certificados los baja descargar_certificados_nueva_eps.py, una
carpeta por número de lote; este programa también sirve con certificados bajados a
mano.

El Excel (CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_<DDMMAAAA>.xlsx) lleva estas hojas:
  FACTURAS RADICADAS  una fila por factura, con las cuatro columnas pedidas: LOTE,
                      N. RADICADO, N. FACTURA y VALOR RADICADO. Para rastrear cada
                      dato van además la FECHA RADICACIÓN, la factura escrita como en
                      Dinámica (HUS y diez dígitos) y el certificado de donde salió,
                      con enlace al PDF.
  RESUMEN POR LOTE    cada certificado con su cuadre: las facturas que dice el
                      certificado contra las que se leyeron, y el «Total Radicado»
                      contra la suma de las filas.
  NO RADICADAS        lo que el certificado trae en «FACTURAS NO RADICADAS».
  REVISAR             lo que no cuadró o no se pudo leer, y las facturas que salen en
                      más de un lote.
  LEEME               qué es, de dónde salió y cómo leerlo.

CÓMO LEE EL CERTIFICADO
-----------------------
El certificado lo genera el portal con Reporting Services. La página 1 trae el lote,
el código de habilitación, la fecha de radicación, la cantidad de facturas y el
«Total Radicado». Después vienen las secciones:
  - FACTURAS RADICADAS: N. Radicado | N. Factura | Razón social | Valor Radicado;
  - FACTURAS NO RADICADAS;
  - SOPORTES, con los archivos de cada factura. Esta no se lee.

Las fechas y los valores vienen en formato de Estados Unidos. El certificado del lote
657906 dice «11/5/2026 7:45:53 AM» y «$ 6,516,200.00»; Mis Radicaciones dice
«5/11/2026» para ese lote. Es decir, el 5 de noviembre de 2026 y seis millones
quinientos dieciséis mil doscientos pesos. En el Excel van como fecha y como número.

Cada lectura queda guardada en _robot\lecturas\. Si se vuelve a correr, solo se leen
los certificados nuevos o cambiados.

CÓMO SE CORRE
-------------
PowerShell, sesión normal (sin administrador), en la carpeta del robot:

    py consolidar_certificados_nueva_eps.py
    py consolidar_certificados_nueva_eps.py "D:\USUARIO CARTERA\Documents\NUEVA EPS CERTIFICADOS DE RADICACION"

Sin carpeta, usa la del robot de los certificados. El lanzador
DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd lo trae en su menú.
Necesita pdfplumber y openpyxl: py -m pip install --user pdfplumber openpyxl
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
import time
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

VERSION = "03-12-2026-A"

NOMBRE_CARPETA = "NUEVA EPS CERTIFICADOS DE RADICACION"
RAIZ_CARTERA = Path(r"D:\USUARIO CARTERA\Documents")
CARPETA_ROBOT = "_robot"
CARPETA_LECTURAS = "lecturas"
PREFIJO_EXCEL = "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS"

# Los rótulos del certificado (Reporting Services, formato de Estados Unidos).
RE_GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
RE_PLATA = re.compile(r"\$\s?-?\d[\d.,]*")
RE_LOTE = re.compile(r"Lote\s+radicaci[oó]n\s+(\d+)", re.I)
RE_LOTE_ENCABEZADO = re.compile(r"\bLOTE:\s*(\d+)", re.I)
RE_HABILITACION = re.compile(r"C[oó]digo\s+de\s+habilitaci[oó]n\s+(\d+)", re.I)
RE_ENTIDAD = re.compile(r"\bENTIDAD:\s*(\d+)", re.I)
RE_FECHA = re.compile(
    r"Fecha\s+radicaci[oó]n\s+(\d{1,2}/\d{1,2}/\d{4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?"
    r"(?:\s*[AaPp]\.?\s*[Mm]\.?)?)?)",
    re.I,
)
RE_GENERADO = re.compile(r"Generado:\s*(\d{1,2})/(\d{1,2})/(\d{4})", re.I)
RE_CANTIDAD = re.compile(r"Cantidad\s+de\s+facturas\s+(\d+)", re.I)
RE_TOTAL = re.compile(r"Total\s+Radicado[^$]*?(\$\s?-?\d[\d.,]*)", re.I | re.S)
RE_USUARIO = re.compile(r"Usuario\s+radica\s*\n\s*([^\n]+)", re.I)
RE_ES_CERTIFICADO = re.compile(r"CERTIFICADO\s+DE[\s\S]{0,80}?RADICACI[OÓ]N", re.I)

RE_SECCION_RADICADAS = re.compile(r"^-?\s*FACTURAS\s+RADICADAS\b", re.I)
RE_SECCION_NO_RADICADAS = re.compile(r"^-?\s*FACTURAS\s+NO\s+RADICADAS\b", re.I)
RE_SECCION_SOPORTES = re.compile(r"^-?\s*SOPORTES\b", re.I)
# Encabezado y pie de cada página, y los títulos de las columnas: no son datos.
RE_RENGLON_DE_ADORNO = re.compile(
    r"^(?:CERTIFICADO\s+DE\b.*|LOTE:\s*\d+|ENTIDAD:\s*\d+.*|RADICACI[OÓ]N|Generado:.*"
    r"|\d+\s+de\s+\d+|N\.\s*Radicado\b.*|N\.\s*Fact\w*\b.*|Valor\s+Radicado|Raz[oó]n\s+social)$",
    re.I,
)
RE_FILA_RADICADA = re.compile(
    r"^(?P<radicado>[A-Z]{2,}\d{4,})\s+(?P<factura>[A-Z]{1,6}-?\s?\d{3,})\b\s*(?P<resto>.*)$"
)
RE_FILA_NO_RADICADA = re.compile(r"^(?P<factura>[A-Z]{1,6}-?\s?\d{3,})\b\s*(?P<resto>.*)$")
RE_SOLO_PLATA = re.compile(r"^\$\s?-?\d[\d.,]*$")
RE_NOMBRE_ARCHIVO = re.compile(r"Certificado_Radicacion_(\d+)", re.I)


def a_pesos(texto: str | None) -> Decimal | None:
    """«$254,500.00» (Estados Unidos) o «$ 254.500,00» (Colombia) → 254500.00.

    El separador decimal es el último de los dos que aparezca; si solo hay uno y lo
    siguen exactamente tres dígitos en cada grupo, es de miles."""
    if not texto:
        return None
    limpio = re.sub(r"[^\d.,-]", "", texto)
    if not re.search(r"\d", limpio):
        return None
    negativo = limpio.startswith("-")
    limpio = limpio.lstrip("-")
    coma, punto = limpio.rfind(","), limpio.rfind(".")
    if coma >= 0 and punto >= 0:
        decimal = "." if punto > coma else ","
        miles = "," if decimal == "." else "."
        limpio = limpio.replace(miles, "").replace(decimal, ".")
    elif coma >= 0 or punto >= 0:
        sep = "," if coma >= 0 else "."
        if re.fullmatch(rf"\d{{1,3}}(?:\{sep}\d{{3}})+", limpio):
            limpio = limpio.replace(sep, "")
        else:
            limpio = limpio.replace(sep, ".")
    try:
        valor = Decimal(limpio)
    except InvalidOperation:
        return None
    return -valor if negativo else valor


def factura_dgh(factura: str) -> str:
    """HUS578845 → HUS0000578845, como la escribe Dinámica Gerencial."""
    m = re.fullmatch(r"\s*(HUS)\s*0*(\d{1,10})\s*", factura or "", re.I)
    if not m:
        return (factura or "").strip()
    return "HUS" + m.group(2).zfill(10)


def _orden_de_fecha(primero: int, segundo: int, generado: tuple[int, int] | None) -> str:
    """«MD» (Estados Unidos, lo que trae el certificado) o «DM». Solo cambia si los
    números lo prueban: un mes no pasa de 12."""
    if primero > 12 >= segundo:
        return "DM"
    if segundo > 12 >= primero:
        return "MD"
    if generado:
        g1, g2 = generado
        if g1 > 12 >= g2:
            return "DM"
        if g2 > 12 >= g1:
            return "MD"
    return "MD"


def leer_fecha(texto: str, generado: tuple[int, int] | None = None) -> datetime | None:
    m = re.match(
        r"\s*(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp])?)?",
        texto or "",
    )
    if not m:
        return None
    a, b, anio = int(m.group(1)), int(m.group(2)), int(m.group(3))
    mes, dia = (a, b) if _orden_de_fecha(a, b, generado) == "MD" else (b, a)
    hora = int(m.group(4) or 0)
    minuto = int(m.group(5) or 0)
    segundo = int(m.group(6) or 0)
    ampm = (m.group(7) or "").upper()
    if ampm == "P" and hora < 12:
        hora += 12
    elif ampm == "A" and hora == 12:
        hora = 0
    try:
        return datetime(anio, mes, dia, hora, minuto, segundo)
    except ValueError:
        return None


@dataclass
class FilaRadicada:
    radicado: str
    factura: str
    valor: Decimal | None
    razon_social: str = ""


@dataclass
class FilaNoRadicada:
    factura: str
    valor: Decimal | None
    texto: str = ""


@dataclass
class Certificado:
    archivo: str
    lote: str = ""
    lote_del_nombre: str = ""
    codigo_habilitacion: str = ""
    fecha_texto: str = ""
    fecha: datetime | None = None
    cantidad: int | None = None
    total: Decimal | None = None
    total_tabla: Decimal | None = None
    guid: str = ""
    usuario: str = ""
    radicadas: list[FilaRadicada] = field(default_factory=list)
    no_radicadas: list[FilaNoRadicada] = field(default_factory=list)
    sin_entender: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def suma(self) -> Decimal:
        return sum((f.valor or Decimal(0) for f in self.radicadas), Decimal(0))

    def problemas(self) -> list[str]:
        if self.error:
            return [self.error]
        p: list[str] = []
        if not self.lote:
            p.append("no se encontró el número del lote")
        if self.lote and self.lote_del_nombre and self.lote != self.lote_del_nombre:
            p.append(f"el archivo dice lote {self.lote_del_nombre} y el certificado {self.lote}")
        if not self.radicadas and not self.no_radicadas:
            p.append("no se leyó ninguna factura")
        sin_valor = [f.factura for f in self.radicadas if f.valor is None]
        if sin_valor:
            p.append("facturas sin valor: " + ", ".join(sin_valor[:10]))
        if self.cantidad is not None:
            n_rad, n_todas = len(self.radicadas), len(self.radicadas) + len(self.no_radicadas)
            if self.cantidad not in (n_rad, n_todas):
                p.append(f"el certificado dice {self.cantidad} facturas y se leyeron {n_rad}")
        if self.total is not None and self.suma != self.total:
            p.append(
                f"el Total Radicado es {_pesos(self.total)} y las filas suman {_pesos(self.suma)}"
            )
        if self.total_tabla is not None and self.suma != self.total_tabla:
            p.append(
                f"el total de la tabla es {_pesos(self.total_tabla)} y las filas suman "
                f"{_pesos(self.suma)}"
            )
        if self.sin_entender:
            p.append(f"{len(self.sin_entender)} renglón(es) sin entender")
        return p

    @property
    def cuadra(self) -> bool:
        return not self.problemas()


def _pesos(valor: Decimal | None) -> str:
    if valor is None:
        return "—"
    entero = f"{valor:,.2f}"  # 6,516,200.00
    return "$ " + entero.replace(",", "X").replace(".", ",").replace("X", ".")


def _plata_al_final(resto: str) -> tuple[str, Decimal | None]:
    montos = list(RE_PLATA.finditer(resto))
    if not montos:
        return resto.strip(), None
    ultimo = montos[-1]
    return (resto[: ultimo.start()] + resto[ultimo.end() :]).strip(), a_pesos(ultimo.group())


def leer_texto_certificado(texto: str, archivo: str = "") -> Certificado:
    """El texto del certificado (como lo saca pdfplumber, página tras página) → los datos."""
    cert = Certificado(archivo=archivo)
    m = RE_NOMBRE_ARCHIVO.search(Path(archivo).name) if archivo else None
    cert.lote_del_nombre = m.group(1) if m else ""
    if not RE_ES_CERTIFICADO.search(texto or ""):
        cert.error = "no es un certificado de radicación de FACTRAMED"
        return cert
    m = RE_LOTE.search(texto) or RE_LOTE_ENCABEZADO.search(texto)
    cert.lote = m.group(1) if m else ""
    m = RE_HABILITACION.search(texto) or RE_ENTIDAD.search(texto)
    cert.codigo_habilitacion = m.group(1) if m else ""
    m = RE_GENERADO.search(texto)
    generado = (int(m.group(1)), int(m.group(2))) if m else None
    m = RE_FECHA.search(texto)
    if m:
        cert.fecha_texto = m.group(1).strip()
        cert.fecha = leer_fecha(cert.fecha_texto, generado)
    m = RE_CANTIDAD.search(texto)
    cert.cantidad = int(m.group(1)) if m else None
    m = RE_TOTAL.search(texto)
    cert.total = a_pesos(m.group(1)) if m else None
    m = RE_GUID.search(texto)
    cert.guid = m.group(0).lower() if m else ""
    m = RE_USUARIO.search(texto)
    cert.usuario = m.group(1).strip() if m else ""

    seccion = ""
    for crudo in texto.splitlines():
        linea = re.sub(r"\s+", " ", crudo).strip()
        if not linea:
            continue
        if RE_SECCION_NO_RADICADAS.match(linea):
            seccion = "no"
            continue
        if RE_SECCION_RADICADAS.match(linea):
            seccion = "si"
            continue
        if RE_SECCION_SOPORTES.match(linea):
            break
        if not seccion or RE_RENGLON_DE_ADORNO.match(linea):
            continue
        if seccion == "si":
            _renglon_radicadas(cert, linea)
        else:
            _renglon_no_radicadas(cert, linea)
    return cert


def _renglon_radicadas(cert: Certificado, linea: str) -> None:
    fila = RE_FILA_RADICADA.match(linea)
    if fila:
        razon, valor = _plata_al_final(fila.group("resto"))
        cert.radicadas.append(
            FilaRadicada(
                radicado=fila.group("radicado"),
                factura=re.sub(r"\s+", "", fila.group("factura")),
                valor=valor,
                razon_social=razon,
            )
        )
        return
    ultima = cert.radicadas[-1] if cert.radicadas else None
    resto, valor = _plata_al_final(linea)
    if valor is None:
        if ultima is not None:
            # La razón social que no cupo en un renglón («SANTANDER»).
            ultima.razon_social = f"{ultima.razon_social} {linea}".strip()
            return
    elif ultima is not None and ultima.valor is None:
        # El valor quedó en el renglón de abajo, solo o con el resto de la razón social.
        ultima.valor = valor
        if resto:
            ultima.razon_social = f"{ultima.razon_social} {resto}".strip()
        return
    elif not resto:
        cert.total_tabla = valor  # el total, debajo de la última factura
        return
    cert.sin_entender.append(linea)


def _renglon_no_radicadas(cert: Certificado, linea: str) -> None:
    fila = RE_FILA_NO_RADICADA.match(linea)
    if fila:
        _, valor = _plata_al_final(fila.group("resto"))
        cert.no_radicadas.append(
            FilaNoRadicada(
                factura=re.sub(r"\s+", "", fila.group("factura")), valor=valor, texto=linea
            )
        )
        return
    if RE_SOLO_PLATA.match(linea):
        ultima = cert.no_radicadas[-1] if cert.no_radicadas else None
        if ultima is not None and ultima.valor is None:
            ultima.valor = a_pesos(linea)
        return  # el total de las no radicadas no hace falta
    if cert.no_radicadas:
        ultima = cert.no_radicadas[-1]
        ultima.texto = f"{ultima.texto} {linea}".strip()
        return
    cert.sin_entender.append(linea)


# ─── Leer los PDF ───────────────────────────────────────────────────────────


def _exigir_pdfplumber():
    try:
        import pdfplumber  # noqa: PLC0415
    except ImportError:
        sys.stderr.write(
            "ERROR: falta pdfplumber, el lector de PDF. Instálelo con:\n"
            "    py -m pip install --user pdfplumber openpyxl\n"
            "O corra DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd, que lo instala solo.\n"
        )
        raise SystemExit(2) from None
    return pdfplumber


def texto_del_pdf(ruta: Path) -> str:
    """El texto de las páginas, hasta la sección SOPORTES: lo de después no se usa y es
    lo más largo del certificado (en el del lote 657906, cuatro de sus seis páginas)."""
    pdfplumber = _exigir_pdfplumber()
    partes: list[str] = []
    with pdfplumber.open(str(ruta)) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text() or ""
            partes.append(texto)
            if any(RE_SECCION_SOPORTES.match(r.strip()) for r in texto.splitlines()):
                break
    return "\n".join(partes)


def leer_certificado(ruta: Path, base: Path | None = None) -> Certificado:
    nombre = str(ruta.relative_to(base)) if base and ruta.is_relative_to(base) else ruta.name
    try:
        texto = texto_del_pdf(ruta)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — un PDF dañado no tumba el consolidado
        return Certificado(archivo=nombre, error=f"no se pudo leer el PDF: {e}"[:300])
    return leer_texto_certificado(texto, nombre)


def _a_json(cert: Certificado) -> dict:
    datos = asdict(cert)
    datos["fecha"] = cert.fecha.isoformat() if cert.fecha else None
    for clave in ("total", "total_tabla"):
        datos[clave] = str(datos[clave]) if datos[clave] is not None else None
    for fila in datos["radicadas"] + datos["no_radicadas"]:
        fila["valor"] = str(fila["valor"]) if fila["valor"] is not None else None
    return datos


def _de_json(datos: dict) -> Certificado:
    dec = lambda v: Decimal(v) if v is not None else None  # noqa: E731
    return Certificado(
        archivo=datos["archivo"],
        lote=datos.get("lote", ""),
        lote_del_nombre=datos.get("lote_del_nombre", ""),
        codigo_habilitacion=datos.get("codigo_habilitacion", ""),
        fecha_texto=datos.get("fecha_texto", ""),
        fecha=datetime.fromisoformat(datos["fecha"]) if datos.get("fecha") else None,
        cantidad=datos.get("cantidad"),
        total=dec(datos.get("total")),
        total_tabla=dec(datos.get("total_tabla")),
        guid=datos.get("guid", ""),
        usuario=datos.get("usuario", ""),
        radicadas=[
            FilaRadicada(f["radicado"], f["factura"], dec(f["valor"]), f.get("razon_social", ""))
            for f in datos.get("radicadas", [])
        ],
        no_radicadas=[
            FilaNoRadicada(f["factura"], dec(f["valor"]), f.get("texto", ""))
            for f in datos.get("no_radicadas", [])
        ],
        sin_entender=list(datos.get("sin_entender", [])),
        error=datos.get("error", ""),
    )


def _huella(ruta: Path) -> str:
    est = ruta.stat()
    return f"{est.st_size}-{int(est.st_mtime)}"


def _ruta_lectura(base: Path, ruta: Path) -> Path:
    relativo = ruta.relative_to(base) if ruta.is_relative_to(base) else Path(ruta.name)
    nombre = "__".join(relativo.with_suffix("").parts) + ".json"
    return base / CARPETA_ROBOT / CARPETA_LECTURAS / nombre


def leer_con_memoria(ruta: Path, base: Path) -> Certificado:
    """Como leer_certificado, pero guarda la lectura en _robot\\lecturas\\ y la reusa si
    el PDF no cambió. Así el consolidado de miles de lotes no se relee entero."""
    destino = _ruta_lectura(base, ruta)
    huella = _huella(ruta)
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        guardado = json.loads(destino.read_text(encoding="utf-8"))
        if guardado.get("huella") == huella and guardado.get("version") == VERSION:
            return _de_json(guardado["certificado"])
    cert = leer_certificado(ruta, base)
    if not cert.error.startswith("no se pudo leer"):
        with contextlib.suppress(OSError):
            destino.parent.mkdir(parents=True, exist_ok=True)
            temporal = destino.with_name(destino.name + ".tmp")
            temporal.write_text(
                json.dumps(
                    {"version": VERSION, "huella": huella, "certificado": _a_json(cert)},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            temporal.replace(destino)
    return cert


def buscar_certificados(base: Path) -> list[Path]:
    """Los PDF de la carpeta y sus subcarpetas, sin la del robot ni los parciales."""
    encontrados = []
    for ruta in base.rglob("*"):
        if ruta.suffix.lower() != ".pdf" or not ruta.is_file():
            continue
        if CARPETA_ROBOT in ruta.relative_to(base).parts:
            continue
        encontrados.append(ruta)
    return sorted(encontrados)


# ─── El Excel ───────────────────────────────────────────────────────────────


@dataclass
class Consolidado:
    base: Path
    certificados: list[Certificado]
    no_son: list[Certificado]

    def filas(self) -> list[tuple[Certificado, FilaRadicada]]:
        pares = [(c, f) for c in self.certificados for f in c.radicadas]
        pares.sort(
            key=lambda p: (
                p[0].fecha or datetime.max,
                int(p[0].lote) if p[0].lote.isdigit() else 0,
                p[1].radicado,
            )
        )
        return pares

    def repetidas(self) -> dict[str, list[str]]:
        """Factura → lotes, para las que salen radicadas en más de un lote."""
        lotes: dict[str, list[str]] = defaultdict(list)
        for c in self.certificados:
            for f in c.radicadas:
                if c.lote not in lotes[factura_dgh(f.factura)]:
                    lotes[factura_dgh(f.factura)].append(c.lote)
        return {k: v for k, v in lotes.items() if len(v) > 1}

    def lotes_repetidos(self) -> dict[str, list[str]]:
        """Lote → archivos, cuando el mismo lote está en más de un PDF."""
        archivos: dict[str, list[str]] = defaultdict(list)
        for c in self.certificados:
            if c.lote:
                archivos[c.lote].append(c.archivo)
        return {k: v for k, v in archivos.items() if len(v) > 1}


def consolidar(base: Path, avisar_cada_s: float = 10.0) -> Consolidado:
    rutas = buscar_certificados(base)
    certificados: list[Certificado] = []
    no_son: list[Certificado] = []
    ultimo = time.monotonic()
    for i, ruta in enumerate(rutas, 1):
        cert = leer_con_memoria(ruta, base)
        (no_son if cert.error.startswith("no es un certificado") else certificados).append(cert)
        if time.monotonic() - ultimo >= avisar_cada_s:
            print(f"   … leyendo certificados: {i:,} de {len(rutas):,}".replace(",", "."))
            ultimo = time.monotonic()
    return Consolidado(base=base, certificados=certificados, no_son=no_son)


FORMATO_PESOS = '"$" #,##0.00'
FORMATO_FECHA = "dd/mm/yyyy hh:mm"


def _hoja(libro, titulo: str, encabezados: list[str], anchos: list[int]):
    from openpyxl.styles import Alignment, Font, PatternFill  # noqa: PLC0415

    hoja = libro.create_sheet(titulo)
    hoja.append(encabezados)
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E78")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[hoja.cell(row=1, column=i).column_letter].width = ancho
    hoja.freeze_panes = "A2"
    return hoja


def _numero_de_lote(lote: str) -> int | str:
    return int(lote) if lote.isdigit() else lote


def _enlazar(celda, archivo: str) -> None:
    celda.value = archivo
    celda.hyperlink = archivo.replace("\\", "/")
    celda.style = "Hyperlink"


def escribir_excel(consolidado: Consolidado, destino: Path) -> Path:
    try:
        import openpyxl  # noqa: PLC0415
    except ImportError:
        sys.stderr.write(
            "ERROR: falta openpyxl. Instálelo con: py -m pip install --user openpyxl\n"
        )
        raise SystemExit(2) from None
    from openpyxl.styles import PatternFill  # noqa: PLC0415

    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    amarillo = PatternFill("solid", fgColor="FFF2CC")

    hoja = _hoja(
        libro,
        "FACTURAS RADICADAS",
        [
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
            "CERTIFICADO (DE DONDE SALE LA FILA)",
        ],
        [10, 16, 14, 18, 18, 20, 70],
    )
    for cert, fila in consolidado.filas():
        hoja.append(
            [
                _numero_de_lote(cert.lote),
                fila.radicado,
                fila.factura,
                float(fila.valor) if fila.valor is not None else None,
                cert.fecha,
                factura_dgh(fila.factura),
                None,
            ]
        )
        n = hoja.max_row
        hoja.cell(row=n, column=4).number_format = FORMATO_PESOS
        hoja.cell(row=n, column=5).number_format = FORMATO_FECHA
        _enlazar(hoja.cell(row=n, column=7), cert.archivo)
    hoja.auto_filter.ref = hoja.dimensions

    hoja = _hoja(
        libro,
        "RESUMEN POR LOTE",
        [
            "LOTE",
            "FECHA RADICACIÓN",
            "FECHA COMO LA TRAE EL CERTIFICADO",
            "FACTURAS SEGÚN EL CERTIFICADO",
            "FACTURAS RADICADAS LEÍDAS",
            "NO RADICADAS",
            "TOTAL RADICADO (CERTIFICADO)",
            "SUMA DE LAS FILAS",
            "¿CUADRA?",
            "LO QUE NO CUADRA",
            "CÓDIGO DE HABILITACIÓN",
            "USUARIO QUE RADICÓ",
            "CERTIFICADO",
        ],
        [10, 18, 24, 14, 14, 12, 20, 20, 10, 60, 16, 18, 70],
    )
    for cert in sorted(
        consolidado.certificados,
        key=lambda c: (c.fecha or datetime.max, _numero_de_lote(c.lote) if c.lote.isdigit() else 0),
    ):
        problemas = cert.problemas()
        hoja.append(
            [
                _numero_de_lote(cert.lote),
                cert.fecha,
                cert.fecha_texto,
                cert.cantidad,
                len(cert.radicadas),
                len(cert.no_radicadas),
                float(cert.total) if cert.total is not None else None,
                float(cert.suma),
                "SÍ" if not problemas else "NO",
                "; ".join(problemas),
                cert.codigo_habilitacion,
                cert.usuario,
                None,
            ]
        )
        n = hoja.max_row
        hoja.cell(row=n, column=2).number_format = FORMATO_FECHA
        for col in (7, 8):
            hoja.cell(row=n, column=col).number_format = FORMATO_PESOS
        _enlazar(hoja.cell(row=n, column=13), cert.archivo)
        if problemas:
            for col in range(1, 13):
                hoja.cell(row=n, column=col).fill = amarillo
    hoja.auto_filter.ref = hoja.dimensions

    no_radicadas = [(c, f) for c in consolidado.certificados for f in c.no_radicadas]
    hoja = _hoja(
        libro,
        "NO RADICADAS",
        ["LOTE", "N. FACTURA", "VALOR", "LO QUE DICE EL CERTIFICADO", "CERTIFICADO"],
        [10, 14, 18, 80, 70],
    )
    for cert, fila in no_radicadas:
        hoja.append(
            [
                _numero_de_lote(cert.lote),
                fila.factura,
                float(fila.valor) if fila.valor is not None else None,
                fila.texto,
                None,
            ]
        )
        hoja.cell(row=hoja.max_row, column=3).number_format = FORMATO_PESOS
        _enlazar(hoja.cell(row=hoja.max_row, column=5), cert.archivo)
    if not no_radicadas:
        hoja.append(["", "", None, "Ningún certificado trae facturas no radicadas.", ""])

    revisar = _filas_revisar(consolidado)
    hoja = _hoja(libro, "REVISAR", ["QUÉ", "LOTE", "DETALLE", "CERTIFICADO"], [28, 10, 90, 70])
    for que, lote, detalle, archivo in revisar:
        hoja.append([que, _numero_de_lote(lote) if lote else "", detalle, None])
        if archivo:
            _enlazar(hoja.cell(row=hoja.max_row, column=4), archivo)
    if not revisar:
        hoja.append(["Nada para revisar", "", "Todos los certificados cuadran.", None])

    _hoja_leeme(libro, consolidado, destino, len(revisar))
    libro.move_sheet("LEEME", offset=-(len(libro.sheetnames) - 1))
    libro.active = 1  # abre en FACTURAS RADICADAS
    return _guardar_libro(libro, destino)


def _filas_revisar(consolidado: Consolidado) -> list[tuple[str, str, str, str]]:
    filas: list[tuple[str, str, str, str]] = []
    for cert in consolidado.certificados:
        for problema in cert.problemas():
            filas.append(("NO CUADRA O NO SE LEYÓ", cert.lote, problema, cert.archivo))
        for renglon in cert.sin_entender[:20]:
            filas.append(("RENGLÓN SIN ENTENDER", cert.lote, renglon, cert.archivo))
    for factura, lotes in sorted(consolidado.repetidas().items()):
        filas.append(("FACTURA EN VARIOS LOTES", "", f"{factura}: lotes {', '.join(lotes)}", ""))
    for lote, archivos in sorted(consolidado.lotes_repetidos().items()):
        filas.append(
            (
                "LOTE EN VARIOS ARCHIVOS",
                lote,
                "sus filas salen una vez por archivo: " + " | ".join(archivos),
                archivos[0],
            )
        )
    for cert in consolidado.no_son:
        filas.append(("NO ES UN CERTIFICADO", "", cert.error, cert.archivo))
    return filas


def _hoja_leeme(libro, consolidado: Consolidado, destino: Path, n_revisar: int) -> None:
    from openpyxl.styles import Alignment, Font  # noqa: PLC0415

    certs = consolidado.certificados
    n_facturas = sum(len(c.radicadas) for c in certs)
    total = sum((c.suma for c in certs), Decimal(0))
    fechas = [c.fecha for c in certs if c.fecha]
    rango = (
        f"del {min(fechas):%d-%m-%Y} al {max(fechas):%d-%m-%Y}" if fechas else "sin fechas leídas"
    )
    lineas = [
        ("CONSOLIDADO DE CERTIFICADOS DE RADICACIÓN - NUEVA EPS (FACTRAMED)", True),
        (
            f"Hecho el {datetime.now():%d-%m-%Y a las %H:%M} con consolidar_certificados_nueva_eps.py, "
            f"versión {VERSION}.",
            False,
        ),
        (f"Carpeta leída: {consolidado.base}", False),
        ("", False),
        ("QUÉ ES", True),
        (
            "Una fila por cada factura radicada que traen los certificados de radicación que "
            "entrega FACTRAMED, un certificado por lote. Lo pidió Yesid el 03-12-2026: lote, "
            "número de radicado, número de factura y valor radicado.",
            False,
        ),
        ("", False),
        ("LAS CIFRAS", True),
        (
            f"Certificados leídos: {len(certs):,}. Facturas radicadas: {n_facturas:,}. "
            f"Valor radicado: {_pesos(total)}. Fechas de radicación {rango}.".replace(",", "."),
            False,
        ),
        (f"Para revisar: {n_revisar} renglón(es) en la hoja REVISAR.", False),
        ("", False),
        ("LAS HOJAS", True),
        (
            "FACTURAS RADICADAS: las cuatro columnas pedidas y, para rastrear, la fecha de "
            "radicación, la factura como la escribe Dinámica (HUS y diez dígitos) y el "
            "certificado de donde salió la fila. El enlace abre el PDF si el Excel está en la "
            "misma carpeta de los certificados.",
            False,
        ),
        (
            "RESUMEN POR LOTE: lo que dice cada certificado (cantidad de facturas y Total "
            "Radicado) contra lo que se leyó. En amarillo, lo que no cuadra.",
            False,
        ),
        ("NO RADICADAS: lo que el certificado trae en «FACTURAS NO RADICADAS».", False),
        (
            "REVISAR: lo que no cuadró o no se pudo leer, y las facturas que salen en más de "
            "un lote.",
            False,
        ),
        ("", False),
        ("CÓMO SE LEYÓ", True),
        (
            "El certificado trae las fechas y los valores en formato de Estados Unidos: "
            "«11/5/2026 7:45:53 AM» es el 5 de noviembre de 2026 (Mis Radicaciones dice "
            "5/11/2026 para ese mismo lote, el 657906) y «$ 6,516,200.00» son seis millones "
            "quinientos dieciséis mil doscientos pesos. Aquí van como fecha y como número.",
            False,
        ),
        (
            "No se cambió ningún dato: lote, radicado, factura y valor van como los trae el "
            "certificado. La columna «FACTURA COMO EN DINÁMICA» solo agrega los ceros.",
            False,
        ),
    ]
    hoja = libro.create_sheet("LEEME")
    hoja.column_dimensions["A"].width = 120
    for texto, negrita in lineas:
        hoja.append([texto])
        celda = hoja.cell(row=hoja.max_row, column=1)
        celda.alignment = Alignment(wrap_text=True, vertical="top")
        if negrita:
            celda.font = Font(bold=True)


def _guardar_libro(libro, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.stem + ".tmp.xlsx")
    libro.save(temporal)
    try:
        temporal.replace(destino)
        return destino
    except PermissionError:
        # El Excel de hoy está abierto: se deja al lado, con la hora.
        otro = destino.with_name(f"{destino.stem}_{datetime.now():%H%M%S}.xlsx")
        temporal.replace(otro)
        return otro


def carpeta_por_defecto(raices: Iterable[Path] | None = None) -> Path:
    """D:\\USUARIO CARTERA\\Documents\\NUEVA EPS CERTIFICADOS DE RADICACION; en otro PC,
    Documentos\\NUEVA EPS CERTIFICADOS DE RADICACION."""
    for raiz in raices if raices is not None else (RAIZ_CARTERA, Path.home() / "Documents"):
        if Path(raiz).is_dir():
            return Path(raiz) / NOMBRE_CARPETA
    return Path.cwd() / NOMBRE_CARPETA


def nombre_del_excel(base: Path, hoy: datetime | None = None) -> Path:
    return base / f"{PREFIJO_EXCEL}_{(hoy or datetime.now()):%d%m%Y}.xlsx"


def resumen_en_texto(consolidado: Consolidado) -> list[str]:
    certs = consolidado.certificados
    n_facturas = sum(len(c.radicadas) for c in certs)
    total = sum((c.suma for c in certs), Decimal(0))
    no_cuadran = [c for c in certs if not c.cuadra]
    lineas = [
        f"Certificados leídos: {len(certs):,}".replace(",", "."),
        f"Facturas radicadas: {n_facturas:,}".replace(",", "."),
        f"Valor radicado: {_pesos(total)}",
        f"Certificados que no cuadran o no se leyeron: {len(no_cuadran)}",
        f"Facturas que salen en más de un lote: {len(consolidado.repetidas())}",
    ]
    if consolidado.no_son:
        lineas.append(f"PDF que no son certificados de radicación: {len(consolidado.no_son)}")
    return lineas


def armar_consolidado(base: Path, destino: Path | None = None) -> tuple[Path, Consolidado]:
    consolidado = consolidar(base)
    ruta = escribir_excel(consolidado, destino or nombre_del_excel(base))
    return ruta, consolidado


def main(argv: list[str] | None = None) -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    ap = argparse.ArgumentParser(
        description="Consolidado en Excel de los certificados de radicación de NUEVA EPS."
    )
    ap.add_argument(
        "carpeta",
        nargs="?",
        type=Path,
        help=f"carpeta de los certificados (por defecto, la del robot: {NOMBRE_CARPETA})",
    )
    ap.add_argument("--salida", type=Path, help="el Excel que se arma (por defecto, en la carpeta)")
    args = ap.parse_args(argv)
    base = (args.carpeta or carpeta_por_defecto()).resolve()
    print(f"\nConsolidado de certificados de NUEVA EPS (versión {VERSION})")
    print(f"Carpeta: {base}")
    if not base.is_dir():
        print("ERROR: esa carpeta no existe. Revise la ruta.")
        return 2
    _exigir_pdfplumber()
    if not buscar_certificados(base):
        print("ERROR: en esa carpeta no hay ningún PDF.")
        return 2
    ruta, consolidado = armar_consolidado(base, args.salida)
    if not consolidado.certificados:
        print("ERROR: ningún PDF de la carpeta es un certificado de radicación de FACTRAMED.")
        return 2
    for linea in resumen_en_texto(consolidado):
        print("   " + linea)
    print(f"\nListo. El Excel quedó en:\n   {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
