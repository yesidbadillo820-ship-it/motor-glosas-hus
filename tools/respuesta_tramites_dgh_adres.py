"""respuesta_tramites_dgh_adres.py — Llena el trámite de DGH con la respuesta que se le dio a la ADRES.

ÚLTIMO PASO del ciclo ADRES/FURIPS: después de objetar en DGH y de radicar ante
la ADRES la respuesta a las glosas, DGH pide registrar la RESPUESTA del trámite.
Se descarga de DGH el export de seguimiento (hoja CRRPSEGUIMIENTORECEPCIONOBJECIO,
una fila por concepto/servicio objetado) y este bot le llena las cuatro columnas
del cargue, TODAS, en TODOS los renglones:

    FECHA DE CARGUE   la fecha en que se radica la respuesta (--fecha-cargue)
    CODIGO RESPUESTA  RE9901 no se acepta nada · RE9801 se acepta una parte
                      · RE9702 se acepta todo lo objetado
    VALOR ACEPTADO    lo que el hospital reconoció, con tope en lo objetado
    OBSERVACION       la respuesta que se radicó ante la ADRES, o el porqué de
                      que no haya reconocimiento de valor en ese renglón

Cada columna se halla por su ENCABEZADO, a la derecha de AH. La plantilla del
31112 (18-11-2026) trajo tres, sin FECHA DE CARGUE: AI CODIGO DE RESPUESTA,
AJ VALOR ACEPTADO, AK OBSERVACION. Si no trae encabezados, van AI..AL.

EL PROBLEMA QUE RESUELVE: DGH y la ADRES no llaman igual a los servicios. DGH usa
su código interno (FMQ0114) y la ADRES el del INVIMA o el CUPS (2016DM-0000215-R2),
y encima una glosa de la ADRES puede venir partida en varios renglones de la
cuenta por cobrar. Lo único que sí viaja igual es el TEXTO DE LA GLOSA: cuando el
auditor cargó la objeción en DGH pegó en «Observaciones» la causal y la anotación
tal como las escribió la ADRES. Ese texto es la huella que permite el amarre.

CÓMO SE DECIDE CADA RENGLÓN (en este orden, y parando en el primero que resuelva):

 1. AMARRE DIRECTO. El renglón se casa con la respuesta radicada de la misma
    factura, puntuando texto de la glosa, causal, valor, servicio y código. Se
    escribe esa respuesta tal cual y su valor aceptado.
 2. CIRUGÍA BAJO CÓDIGO SOAT. El renglón no trae causal porque la cirugía se
    objetó bajo un solo código; su propia observación dice en qué códigos de la
    ADRES venía desglosada. Se usan las respuestas de esos códigos.
 3. REPARTO. Una misma glosa de la ADRES quedó partida en varios renglones de
    DGH (la ADRES glosa $209.100 de radiografías y la cuenta los tiene en tres
    líneas de $69.700). Se le pone a cada uno la respuesta de esa glosa y se
    reparte el valor aceptado sin repetirlo.
 4. SIN RECONOCIMIENTO. Causales de reclamación completa (2102, 2103, 2010,
    3122): la ADRES glosó el FURIPS entero, no servicio por servicio, así que
    esas glosas no tienen respuesta de un solo renglón. Revisada la respuesta
    radicada no hay un peso reconocido sobre ellas, así que no se acepta nada y
    la objeción se sostiene completa. La observación lo dice con todas sus letras.

REGLAS DE PLATA que se cumplen siempre (y que verifica `--revisar`):
  · ningún renglón acepta más de lo que objetó (tope ListadoConceptos.ValorObjecion);
  · una aceptación de la ADRES se aplica UNA sola vez aunque toque varios renglones;
  · el código concuerda con el valor: 0 → RE9901, todo → RE9702, parte → RE9801;
  · las columnas A..AH del export quedan intactas, byte por byte.

POR QUÉ NO SE USA openpyxl PARA ESCRIBIR: este export trae
`mc:Ignorable="x14ac xr xr2 xr3"` y su tabla de textos compartidos. Al guardarlo
con openpyxl se pierden las dos cosas y Excel lo abre diciendo «[Reparado]». Se
reescribe la hoja como texto por dentro del zip, dejando igual todo lo demás.

USO:
    py tools/respuesta_tramites_dgh_adres.py RECEPCION.xlsx RTA_GLOSA_ADRES_PAQ_31078.xlsx SALIDA.xlsx \
        --fecha-cargue 14/09/2026 --radicado 31078 [--pdfs CARPETA_EVIDENCIAS] [--revisar]

    --pdfs     carpeta con los RTA_ADRES_HUS*.pdf radicados. Es la respuesta
               firmada: cuando un renglón está en el PDF, su texto y su valor
               aceptado mandan sobre lo que traiga el export del motor.
    --revisar  vuelve a leer el archivo escrito y comprueba las reglas de plata.
    --solo     solo estas facturas (HUS461980,HUS461905): el piloto de G-31.
    --sin      todas menos estas: lo que se sube después del piloto.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import re
import sys
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_entero  # noqa: E402

HOJA_TRAMITE = "CRRPSEGUIMIENTORECEPCIONOBJECIO"
HOJA_RESPUESTAS = "Hoja1"

# Columnas del export de seguimiento de DGH.
COL_FACTURA = "L"
COL_CONCEPTO = "AA"
COL_CODIGO = "AD"
COL_SERVICIO = "AE"
COL_VALOR = "AF"
COL_OBSERVACIONES = "AH"
DESTINO = ("AI", "AJ", "AK", "AL")

# Las columnas de la respuesta se buscan por su encabezado, a la derecha de AH.
# Hasta el 31078 la plantilla traía cuatro: AI FECHA DE CARGUE, AJ CODIGO
# RESPUESTA, AK VALOR ACEPTADO y AL OBSERVACION. La del 31112 (18-11-2026) trajo
# tres, sin la fecha: AI CODIGO DE RESPUESTA, AJ VALOR ACEPTADO y AK OBSERVACION.
# Con las letras fijas, cada dato caía en la columna de al lado.
ENCABEZADOS_DESTINO = {
    "FECHADECARGUE": "fecha",
    "FECHACARGUE": "fecha",
    "CODIGORESPUESTA": "codigo",
    "CODIGODERESPUESTA": "codigo",
    "VALORACEPTADO": "valor",
    "OBSERVACION": "observacion",
    "OBSERVACIONES": "observacion",
}

# Columnas del export del motor (Glosas ADRES → Exportar Excel), hoja «Hoja1».
R_FACTURA, R_GLOSADO, R_CODIGO, R_SERVICIO = "C", "I", "M", "N"
R_GLOSA, R_ANOTACION, R_CODIGO_NUM = "O", "P", "Q"
R_DECISION, R_RESPUESTA, R_ACEPTADO, R_TIPO = "S", "U", "W", "AG"
# El export trae la plata aceptada en dos columnas que SUMAN LO MISMO, solo que
# repartida distinto: VALOR ACEPTADO (W) la trae renglón por renglón —es la que
# el auditor filtra y suma en pantalla— y VALOR ACEPTADO QUE SE DECLARA (AI) la
# trae consolidada, con el total del servicio en un renglón y ceros en los demás.
# Se lee la W, que es la que el auditor cuadra; la AI queda de respaldo por si un
# export no la trajera, y entonces hay que volver a repartirla (ver abajo).
#
# Única diferencia real entre las dos, medida sobre el paquete 31078: la AI topa
# cada renglón en lo glosado y la W no. En la HUS413877 el gestor homologó una
# ayuda diagnóstica y declaró $551.400 sobre una glosa de $162.300. NO se topa
# aquí a propósito: el tope que de verdad manda es lo OBJETADO en DGH, que se
# aplica al colocar, y topar dos veces escondería el descuadre en vez de
# informarlo.
R_DECLARADO = "AI"

# Causales en que la ADRES glosa la reclamación ENTERA por el formulario FURIPS:
# no hay —ni puede haber— una respuesta servicio por servicio.
RECLAMACION_COMPLETA = ("2102", "2103", "2010", "3122")

PUNTAJE_MINIMO = 40
DECISION = re.compile(r"SE\s+(ACEPTA|OBJETA|SUBSANA)")
SIN_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
EPOCA_EXCEL = dt.date(1899, 12, 30)


# ── lectura ────────────────────────────────────────────────────────────────
def sin_tildes(texto: object) -> str:
    plano = unicodedata.normalize("NFKD", str(texto or "").replace("\xa0", " "))
    return "".join(c for c in plano if not unicodedata.combining(c))


def clave(texto: object) -> str:
    """Solo letras y números: compara textos sin que estorbe el formato."""
    return re.sub(r"[^A-Z0-9]", "", sin_tildes(texto).upper())


def numero_factura(texto: object) -> str:
    """`HUS0000405724` y `HUS405724` son la misma factura."""
    m = re.search(r"HUS\s*0*(\d+)", str(texto or ""), re.I)
    return "HUS" + m.group(1) if m else ""


def causal(texto: object) -> str:
    """`3209- La ayuda diagnóstica…` → `3209`."""
    m = re.match(r"\s*(\d{3,4})\s*-", sin_tildes(texto).strip())
    return m.group(1) if m else ""


def pesos(valor: int) -> str:
    return f"${valor:,}".replace(",", ".")


def serial_excel(fecha: dt.date) -> int:
    return (fecha - EPOCA_EXCEL).days


@dataclass
class Renglon:
    """Un renglón del trámite de DGH: un servicio objetado de una factura."""

    fila: int
    factura: str
    concepto: str
    codigo: str
    servicio: str
    valor: int
    observaciones: str
    causal: str = ""
    observaciones_clave: str = ""

    def __post_init__(self) -> None:
        self.causal = self.causal or causal(self.observaciones)
        self.observaciones_clave = clave(self.observaciones)


@dataclass
class Respuesta:
    """Lo que el hospital le contestó a la ADRES sobre una glosa."""

    fila: int
    factura: str
    codigo: str
    servicio: str
    glosado: int
    causal: str
    texto_adres: str
    respuesta: str
    aceptado: int
    tipo: str
    radicada: bool = False
    saldo: int = field(default=0)

    def __post_init__(self) -> None:
        self.saldo = self.aceptado

    @property
    def decidida(self) -> bool:
        """¿Trae de verdad una decisión? Hay renglones que el gestor nunca
        trabajó y solo dejaron el esqueleto («2102--POR VALOR DE $7.609.496»):
        ese texto no le sirve de soporte a nadie."""
        return bool(DECISION.search(sin_tildes(self.respuesta).upper()))


@dataclass
class Decision:
    """Lo que se va a escribir en las cuatro columnas de un renglón."""

    codigo: str
    aceptado: int
    observacion: str
    via: str


def _hojas(ruta: str | Path) -> dict[str, str]:
    z = zipfile.ZipFile(ruta)
    try:
        libro = z.read("xl/workbook.xml").decode("utf-8", "ignore")
        rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8", "ignore")
    finally:
        z.close()
    destino = {}
    for m in re.finditer(r"<Relationship[^>]*>", rels):
        ident = re.search(r'Id="([^"]+)"', m.group(0))
        blanco = re.search(r'Target="([^"]+)"', m.group(0))
        if ident and blanco:
            ruta_hoja = blanco.group(1).lstrip("/")
            destino[ident.group(1)] = (
                ruta_hoja if ruta_hoja.startswith("xl/") else "xl/" + ruta_hoja
            )
    fuera = {}
    for m in re.finditer(r"<sheet\b[^>]*>", libro):
        nombre = re.search(r'name="([^"]+)"', m.group(0))
        ident = re.search(r'r:id="([^"]+)"', m.group(0))
        if nombre and ident and ident.group(1) in destino:
            fuera[nombre.group(1)] = destino[ident.group(1)]
    return fuera


_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_LETRAS = re.compile(r"[A-Z]+")


def filas_de(ruta: str | Path, hoja: str):
    """Cada fila del export como {columna: texto}. Se lee con iterparse y no con
    openpyxl porque hay celdas de 26.000 caracteres y no hace falta el formato."""
    from xml.etree.ElementTree import iterparse

    z = zipfile.ZipFile(ruta)
    try:
        compartidas: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as f:
                for evento, el in iterparse(f, events=("end",)):
                    if el.tag == _MAIN + "si":
                        compartidas.append("".join(t.text or "" for t in el.iter(_MAIN + "t")))
                        el.clear()
        interna = _hojas(ruta).get(hoja)
        if interna is None:
            raise KeyError(f"el libro no trae la hoja «{hoja}»")
        with z.open(interna) as f:
            numero, celdas = 0, {}
            for evento, el in iterparse(f, events=("start", "end")):
                if evento == "start" and el.tag == _MAIN + "row":
                    numero, celdas = int(el.get("r") or 0), {}
                elif evento == "end" and el.tag == _MAIN + "c":
                    col = _LETRAS.match(el.get("r") or "")
                    if col:
                        tipo = el.get("t") or "n"
                        if tipo == "inlineStr":
                            valor = "".join(t.text or "" for t in el.iter(_MAIN + "t"))
                        else:
                            v = el.find(_MAIN + "v")
                            valor = v.text if v is not None and v.text is not None else ""
                            if tipo == "s" and valor != "":
                                valor = compartidas[int(valor)]
                        if valor != "":
                            celdas[col.group(0)] = valor
                    el.clear()
                elif evento == "end" and el.tag == _MAIN + "row":
                    yield numero, celdas
                    el.clear()
    finally:
        z.close()


def leer_tramite(ruta: str | Path, hoja: str = HOJA_TRAMITE) -> list[Renglon]:
    fuera = []
    for numero, celdas in filas_de(ruta, hoja):
        if numero == 1 or not celdas:
            continue
        fuera.append(
            Renglon(
                fila=numero,
                factura=numero_factura(celdas.get(COL_FACTURA)),
                concepto=str(celdas.get(COL_CONCEPTO) or "").strip(),
                codigo=str(celdas.get(COL_CODIGO) or "").strip(),
                servicio=str(celdas.get(COL_SERVICIO) or "").strip(),
                valor=a_entero(celdas.get(COL_VALOR)),
                observaciones=str(celdas.get(COL_OBSERVACIONES) or ""),
            )
        )
    return fuera


@dataclass(frozen=True)
class Destino:
    """Dónde va cada dato de la respuesta. `fecha` es None cuando la plantilla
    no trae FECHA DE CARGUE (la del 31112, 18-11-2026)."""

    fecha: str | None
    codigo: str
    valor: str
    observacion: str

    @property
    def columnas(self) -> tuple[str, ...]:
        return tuple(c for c in (self.fecha, self.codigo, self.valor, self.observacion) if c)


DESTINO_DE_SIEMPRE = Destino(*DESTINO)


def indice_columna(col: str) -> int:
    """A=1, Z=26, AA=27, AH=34."""
    n = 0
    for letra in col:
        n = n * 26 + ord(letra) - 64
    return n


def leer_destino(ruta: str | Path, hoja: str = HOJA_TRAMITE) -> Destino:
    """Las columnas de la respuesta, por su encabezado: fila 1, a la derecha de AH.

    Si la plantilla no trae ningún encabezado de respuesta, van las de siempre
    (AI..AL). Si trae algunos y le falta el código, el valor o la observación,
    no se adivina dónde va lo que falta: ValueError, y no se escribe nada.
    """
    filas = filas_de(ruta, hoja)
    try:
        cabecera = next((celdas for numero, celdas in filas if numero == 1), {})
    finally:
        filas.close()
    hallados: dict[str, str] = {}
    for col in sorted(cabecera, key=indice_columna):
        if indice_columna(col) <= indice_columna(COL_OBSERVACIONES):
            continue
        papel = ENCABEZADOS_DESTINO.get(clave(cabecera[col]))
        if papel is None:
            continue
        if papel in hallados:
            raise ValueError(
                f"la plantilla trae dos columnas de «{str(cabecera[col]).strip()}» "
                f"({hallados[papel]} y {col}): no se adivina cuál es"
            )
        hallados[papel] = col
    if not hallados:
        return DESTINO_DE_SIEMPRE
    faltan = [
        nombre
        for papel, nombre in (
            ("codigo", "CODIGO RESPUESTA"),
            ("valor", "VALOR ACEPTADO"),
            ("observacion", "OBSERVACION"),
        )
        if papel not in hallados
    ]
    if faltan:
        raise ValueError(
            f"la plantilla no trae la columna {' ni la '.join(faltan)} después de "
            f"{COL_OBSERVACIONES}: no se adivina dónde va"
        )
    return Destino(
        hallados.get("fecha"), hallados["codigo"], hallados["valor"], hallados["observacion"]
    )


def leer_respuestas(ruta: str | Path, hoja: str = HOJA_RESPUESTAS) -> list[Respuesta]:
    """Los renglones ÍTEM del export del motor. Los de tipo GLOSA TOTAL se dejan
    fuera: son los servicios que arrastró una glosa de reclamación completa y no
    llevan respuesta propia."""
    fuera = []
    for numero, celdas in filas_de(ruta, hoja):
        if numero == 1 or not celdas:
            continue
        if str(celdas.get(R_TIPO) or "").strip().upper() not in ("", "ÍTEM", "ITEM"):
            continue
        glosa = str(celdas.get(R_GLOSA) or "").strip()
        anotacion = str(celdas.get(R_ANOTACION) or "").strip()
        fuera.append(
            Respuesta(
                fila=numero,
                factura=numero_factura(celdas.get(R_FACTURA)),
                codigo=str(celdas.get(R_CODIGO) or "").strip(),
                servicio=str(celdas.get(R_SERVICIO) or "").strip(),
                glosado=a_entero(celdas.get(R_GLOSADO)),
                causal=causal(glosa) or str(celdas.get(R_CODIGO_NUM) or "").strip(),
                texto_adres=clave(glosa + anotacion),
                respuesta=str(celdas.get(R_RESPUESTA) or "").strip(),
                aceptado=a_entero(celdas.get(R_ACEPTADO) or celdas.get(R_DECLARADO)),
                tipo=str(celdas.get(R_TIPO) or "").strip(),
            )
        )
    return _repartir_lo_declarado(fuera)


def _repartir_lo_declarado(respuestas: list[Respuesta]) -> list[Respuesta]:
    """Reparte la plata que venga CONSOLIDADA en un solo renglón del servicio.

    Solo hace falta si el export no trajo VALOR ACEPTADO (W) y hubo que caer a
    VALOR ACEPTADO QUE SE DECLARA (AI), que pone el total del servicio en un
    renglón y ceros en los demás: los cuatro catéteres de $5.100 salen como
    $20.400 en el primero y $0 en los otros tres. Dejado así, ese renglón solo
    podría descontar $5.100 —su tope— y $15.300 se perderían.

    Se reparte de vuelta, mismo total, sin pasar de lo glosado de cada renglón.
    Si el grupo ya viene renglón por renglón —el caso normal, con la W— esto no
    cambia nada: cada renglón se queda con lo suyo."""
    grupos: dict[tuple, list[Respuesta]] = collections.defaultdict(list)
    for r in respuestas:
        grupos[(r.factura, clave(r.codigo), r.glosado)].append(r)
    for grupo in grupos.values():
        if len(grupo) == 1 or all(r.aceptado <= r.glosado for r in grupo):
            continue  # ya viene renglón por renglón
        queda = sum(r.aceptado for r in grupo)
        for r in grupo:
            toma = min(r.glosado, queda) if r.glosado else queda
            r.aceptado, r.saldo = toma, toma
            queda -= toma
    return respuestas


def aplicar_pdfs_radicados(respuestas: list[Respuesta], carpeta: str | Path) -> int:
    """Completa con el PDF radicado los renglones que el motor dejó SIN DECIDIR.

    El PDF es la respuesta firmada, pero se imprime en un momento dado: si el
    gestor decidió después, el motor va más adelante. Por eso el PDF ya no pisa
    un renglón decidido —eso devolvía la cifra vieja— y solo llena los huecos.

    Devuelve cuántas respuestas quedaron respaldadas por su PDF."""
    from leer_evidencias_adres import leer_carpeta  # noqa: PLC0415

    libres = leer_carpeta(carpeta)
    for exigir_causal in (True, False):
        for pdf in list(libres):
            suya = causal(pdf["respuesta"])
            for r in respuestas:
                if r.radicada or r.decidida or r.factura != pdf["factura"]:
                    continue
                if r.glosado != pdf["glosado"]:
                    continue
                if exigir_causal and suya and r.causal != suya:
                    continue
                if clave(r.servicio) != clave(pdf["servicio"]):
                    continue
                r.respuesta, r.aceptado, r.saldo, r.radicada = (
                    pdf["respuesta"],
                    pdf["aceptado"],
                    pdf["aceptado"],
                    True,
                )
                libres.remove(pdf)
                break
    return sum(1 for r in respuestas if r.radicada)


# ── decisión ───────────────────────────────────────────────────────────────
def codigo_respuesta(aceptado: int, objetado: int) -> str:
    if aceptado <= 0:
        return "RE9901"
    if objetado and aceptado >= objetado:
        return "RE9702"
    return "RE9801"


def puntaje(renglon: Renglon, resp: Respuesta) -> int:
    """Cuánta prueba hay de que este renglón y esta respuesta son lo mismo."""
    p = 0
    if resp.texto_adres and resp.texto_adres in renglon.observaciones_clave:
        p += 100
    if renglon.causal and renglon.causal == resp.causal:
        p += 40
    if renglon.valor and renglon.valor == resp.glosado:
        p += 30
    suyo, otro = clave(renglon.servicio), clave(resp.servicio)
    if suyo and otro:
        if suyo == otro:
            p += 25
        elif len(suyo) > 8 and len(otro) > 8 and (suyo in otro or otro in suyo):
            p += 12
    if renglon.codigo and clave(renglon.codigo) == clave(resp.codigo):
        p += 15
    return p


def prueba_fuerte(renglon: Renglon, resp: Respuesta) -> bool:
    """Sin el texto, la causal o el servicio no se casa: coincidir solo en plata
    no prueba nada, hay cientos de renglones de $5.100."""
    if resp.texto_adres and resp.texto_adres in renglon.observaciones_clave:
        return True
    if renglon.causal and renglon.causal == resp.causal:
        return True
    suyo = clave(renglon.servicio)
    return bool(suyo) and suyo == clave(resp.servicio)


def grupo_de_servicio(resp: "Respuesta") -> tuple[str, str, str, int] | None:
    """El servicio al que pertenece una respuesta: misma factura, mismo código,
    MISMO NOMBRE y mismo valor glosado. Es la unidad con la que la ADRES repite
    un cobro —los cinco catéteres de $5.100 de una factura son un solo grupo— y
    por eso es también la unidad con la que se puede mover plata sin cambiarla
    de servicio.

    El nombre del servicio no sobra en la clave: el CATETER INTRAVENOSO 18 y el
    20 comparten el código del INVIMA (2016DM-0000215-R2) y el mismo precio, así
    que sin el nombre quedarían en el mismo grupo y la plata de uno podría caer
    en el otro. Lo mismo con las respuestas que vienen sin código (115 en el
    paquete 31078): agrupadas solo por código vacío se juntarían todas.

    Devuelve None cuando no se puede formar un grupo de confianza —factura
    ilegible, o ni código ni nombre—: sin factura se mezclarían dos cuentas."""
    if not resp.factura or not (clave(resp.codigo) or clave(resp.servicio)):
        return None
    return (resp.factura, clave(resp.codigo), clave(resp.servicio), resp.glosado)


def codigos_citados(observaciones: str) -> list[str]:
    """Los códigos de la ADRES que la propia observación de la cirugía enumera."""
    m = re.search(r"no desglosada en\s*(.+)$", observaciones, re.S)
    if not m:
        return []
    vistos, fuera = set(), []
    for cod in re.findall(r"\b\d{4,6}\b", m.group(1)):
        if cod not in vistos:
            vistos.add(cod)
            fuera.append(cod)
    return fuera


def es_cirugia_bajo_soat(renglon: Renglon) -> bool:
    """¿La propia observación de DGH dice que es una cirugía objetada bajo el
    código SOAT, o enumera los códigos en que la ADRES la desglosó? (31078)"""
    return bool(codigos_citados(renglon.observaciones)) or (
        "CIRUGIAOBJETADABAJOELCODIGOSOAT" in renglon.observaciones_clave
    )


def lineas_citadas(texto: str) -> list[str]:
    """Las líneas de la observación de DGH que terminan en «$valor»: una por cada
    glosa del ADRES que el auditor pegó al objetar («…-Procedimientos-39005$371300»)."""
    lineas = str(texto or "").replace("_x000D_", "\n").splitlines()
    return [x.strip() for x in lineas if re.search(r"\$\d+\s*$", x)]


def primera_linea(texto: str, largo: int = 200) -> str:
    """La primera línea con texto, sin el «_x000D_» con que Excel guarda el salto."""
    for linea in str(texto or "").replace("_x000D_", "\n").splitlines():
        if linea.strip():
            return linea.strip()[:largo]
    return ""


def decidir(
    renglones: list[Renglon], respuestas: list[Respuesta], radicado: str = ""
) -> dict[int, Decision]:
    """La decisión de CADA renglón. No devuelve huecos: `len(salida) == len(renglones)`."""
    por_factura: dict[str, list[Respuesta]] = collections.defaultdict(list)
    for r in respuestas:
        por_factura[r.factura].append(r)
    glosas = {}
    for r in respuestas:
        if r.causal and r.texto_adres:
            glosas.setdefault(r.causal, r.respuesta.split("-", 1)[0])
    texto_causal: dict[str, str] = {}
    for renglon in renglones:
        if renglon.causal and renglon.causal not in texto_causal:
            cabeza = renglon.observaciones.strip().split("-", 2)[:2]
            texto_causal[renglon.causal] = "-".join(cabeza).strip()[:200]
    con_glosa_total = {r.factura for r in respuestas if r.causal in RECLAMACION_COMPLETA}

    fallo: dict[int, Decision] = {}
    # De qué grupos de servicio salió cada renglón. Es lo que después deja
    # derramar un sobrante SIN sacarlo del servicio que lo generó.
    grupos_de_fila: dict[int, set[tuple[str, str, int]]] = collections.defaultdict(set)
    # Renglones resueltos por reparto: su nota se escribe AL FINAL, cuando ya se
    # sabe cuánto les quedó, para que el texto no contradiga al valor.
    base_reparto: dict[int, str] = {}
    marca = f"RADICADO {radicado}" if radicado else "RADICADO ADRES"

    # 0. las glosas que nombra la propia observación de DGH. El auditor que objetó
    #    escribió una línea por glosa del ADRES, con «código$valor» al final; si
    #    esas glosas suman lo del renglón, ese renglón ES esas glosas, y lleva sus
    #    respuestas tal cual, una tras otra (31112, 18-11-2026: la NASOSINUSCOPIA
    #    de la HUS462027 son los honorarios y la sala, y llevaba solo una).
    usadas: set[int] = set()
    for renglon in renglones:
        lineas = lineas_citadas(renglon.observaciones)
        if not lineas:
            continue
        elegidas: list[Respuesta] = []
        for linea in lineas:
            candidatas = [
                r
                for r in por_factura[renglon.factura]
                if r.decidida
                and r.codigo
                and r.fila not in usadas
                and all(r.fila != e.fila for e in elegidas)
                and linea.endswith(f"-{r.codigo}${r.glosado}")
            ]
            # El mismo servicio glosado por dos causales (HUS464606: 3209 y 4010):
            # manda la causal que dice la línea.
            de_su_causal = [
                r for r in candidatas if r.causal and re.search(rf"(?<!\d){r.causal}\s*-", linea)
            ]
            resp = (de_su_causal or candidatas or [None])[0]
            if resp is None:
                elegidas = []
                break
            elegidas.append(resp)
        if not elegidas or sum(r.glosado for r in elegidas) != renglon.valor:
            continue
        acepta = 0
        for resp in elegidas:
            usadas.add(resp.fila)
            toma = min(resp.saldo, renglon.valor - acepta)
            if toma > 0:
                resp.saldo -= toma
                acepta += toma
                if (g := grupo_de_servicio(resp)) is not None:
                    grupos_de_fila[renglon.fila].add(g)
        fallo[renglon.fila] = Decision(
            codigo_respuesta(acepta, renglon.valor),
            acepta,
            " || ".join(r.respuesta for r in elegidas),
            "las glosas que nombra la observación de DGH",
        )

    # 1. amarre directo, de mayor a menor prueba
    parejas = []
    for renglon in renglones:
        for resp in por_factura[renglon.factura]:
            if resp.decidida and prueba_fuerte(renglon, resp):
                p = puntaje(renglon, resp)
                if p >= PUNTAJE_MINIMO:
                    parejas.append((-p, renglon.fila, resp.fila, renglon, resp))
    parejas.sort(key=lambda x: x[:3])
    for _, fila, suya, renglon, resp in parejas:
        if fila in fallo or suya in usadas:
            continue
        usadas.add(suya)
        acepta = min(resp.saldo, renglon.valor) if renglon.valor else resp.saldo
        resp.saldo -= acepta
        if (g := grupo_de_servicio(resp)) is not None:
            grupos_de_fila[fila].add(g)
        # Si la respuesta que quedó libre es de OTRA causal, hay que decirlo: el
        # renglón está objetado por una causal y el soporte habla de otra.
        distinta = (
            ""
            if not renglon.causal or not resp.causal or renglon.causal == resp.causal
            else (
                f"  [Este renglón se objetó por la causal {renglon.causal} y la respuesta "
                f"radicada que le corresponde es la de la causal {resp.causal} sobre el mismo "
                f"servicio: la ADRES glosó el servicio por las dos.]"
            )
        )
        fallo[fila] = Decision(
            codigo_respuesta(acepta, renglon.valor),
            acepta,
            resp.respuesta + distinta,
            "respuesta radicada",
        )

    # 2. cirugías objetadas bajo el código SOAT del procedimiento
    for renglon in renglones:
        if renglon.fila in fallo or renglon.causal:
            continue
        citados = codigos_citados(renglon.observaciones)
        elegidas = [
            r
            for cod in citados
            for r in por_factura[renglon.factura]
            if r.decidida and clave(r.codigo) == clave(cod)
        ]
        if not elegidas:
            continue
        acepta, partes = 0, []
        for resp in elegidas:
            toma = min(resp.saldo, renglon.valor - acepta)
            if toma > 0:
                resp.saldo -= toma
                acepta += toma
                # Solo los grupos que DE VERDAD le dieron plata: inscribirlo en
                # los que aportaron $0 le abriría la puerta a recibir derrame de
                # servicios que no son suyos.
                if (g := grupo_de_servicio(resp)) is not None:
                    grupos_de_fila[renglon.fila].add(g)
            partes.append(f"{resp.codigo}: {resp.respuesta}")
        fallo[renglon.fila] = Decision(
            codigo_respuesta(acepta, renglon.valor),
            acepta,
            "Cirugía objetada bajo el código SOAT del procedimiento, porque la cuenta por "
            "cobrar la tiene como un solo servicio. La ADRES la glosó desglosada en "
            + ", ".join(citados)
            + f". Respuesta radicada en el {marca} — "
            + " || ".join(partes),
            "cirugía bajo código SOAT",
        )

    # 3. reparto: una misma glosa de la ADRES partida en varios renglones
    for renglon in renglones:
        if renglon.fila in fallo or not renglon.causal:
            continue
        if renglon.causal in RECLAMACION_COMPLETA:
            continue
        candidatas = [
            r
            for r in por_factura[renglon.factura]
            if r.causal == renglon.causal
            and r.decidida
            and (
                clave(r.servicio) == clave(renglon.servicio)
                or clave(r.codigo) == clave(renglon.codigo)
                or (r.texto_adres and r.texto_adres in renglon.observaciones_clave)
            )
        ]
        if not candidatas:
            continue
        candidatas.sort(key=lambda r: (-r.saldo, -puntaje(renglon, r)))
        resp = candidatas[0]
        acepta = min(resp.saldo, renglon.valor)
        resp.saldo -= acepta
        if (g := grupo_de_servicio(resp)) is not None:
            grupos_de_fila[renglon.fila].add(g)
        base_reparto[renglon.fila] = resp.respuesta
        fallo[renglon.fila] = Decision(
            codigo_respuesta(acepta, renglon.valor),
            acepta,
            resp.respuesta,
            "reparto de una misma glosa",
        )

    # 3b. derrame: el sobrante vuelve a los renglones de SU MISMO servicio
    _derramar(renglones, respuestas, fallo, grupos_de_fila)

    # 3c. y lo que aun así no cupo, a otros renglones de la MISMA factura, para
    #     que la cuenta cierre con lo que se le respondió a la ADRES.
    _cuadrar_la_factura(renglones, respuestas, fallo)

    # La nota del reparto se escribe ahora, con el valor ya definitivo.
    for fila, texto in base_reparto.items():
        agotado = fallo[fila].aceptado == 0
        fallo[fila].observacion = texto + (
            "  [La glosa de la ADRES cubre varios renglones de la cuenta en DGH; "
            + (
                "el valor aceptado se aplica una sola vez y en este renglón ya está agotado.]"
                if agotado
                else "aquí se aplica la parte que corresponde a este renglón.]"
            )
        )

    # 4. lo que la respuesta radicada no reconoce
    cierre = (
        "Revisada la respuesta radicada —los soportes de respuesta a la ADRES y el "
        "detalle renglón por renglón del motor—, NO hay reconocimiento de valor sobre "
        "este renglón: NO SE ACEPTA. El hospital sostiene el cobro de {servicio} por "
        "{valor} y mantiene la objeción completa."
    )
    furips = (
        "La ADRES glosó la reclamación COMPLETA por el formulario FURIPS, no servicio "
        "por servicio, de modo que esta glosa no tiene una respuesta de un solo renglón. "
    )
    # Lo que se le contestó a la ADRES sobre la glosa de la reclamación completa.
    # Va en la observación de cada servicio que esa glosa arrastró (31112: «2103-SE
    # SUBSANA-… AJUSTE … PARA LA VALIDACION DEL FURIPS»).
    de_la_reclamacion: dict[str, list[Respuesta]] = collections.defaultdict(list)
    for r in respuestas:
        if r.causal in RECLAMACION_COMPLETA and r.decidida:
            de_la_reclamacion[r.factura].append(r)
    for renglon in renglones:
        if renglon.fila in fallo:
            continue
        total = renglon.causal in RECLAMACION_COMPLETA or (
            not renglon.causal and renglon.factura in con_glosa_total
        )
        if renglon.causal:
            cabeza = (
                texto_causal.get(renglon.causal)
                or glosas.get(renglon.causal)
                or f"Causal {renglon.causal} de la ADRES"
            )
            cabeza = f"{marca} — " + cabeza.rstrip(". ") + ". "
        elif es_cirugia_bajo_soat(renglon):
            citados = codigos_citados(renglon.observaciones)
            cabeza = (
                f"{marca} — Cirugía objetada bajo el código SOAT del procedimiento, "
                "porque la cuenta por cobrar la tiene como un solo servicio"
                + (f"; la ADRES la glosó desglosada en {', '.join(citados)}" if citados else "")
                + ". "
            )
        else:
            # Ni causal ni cirugía: se dice lo que dice la observación de DGH, sin
            # suponer nada. En el 31112 este renglón era una terapia o una glosa
            # ratificada, y el texto decía «Cirugía objetada…».
            cabeza = f"{marca} — " + primera_linea(renglon.observaciones).rstrip(". ") + ". "
        suyas = (
            [
                r
                for r in de_la_reclamacion.get(renglon.factura, [])
                if not renglon.causal or r.causal == renglon.causal
            ]
            if total
            else []
        )
        if suyas:
            # Lo que se le contestó al ADRES sobre la reclamación completa, tal
            # cual, sin texto del bot: «el excel que me dio no tiene las mismas
            # respuestas que le dimos en el portal del motor» (Yesid, 18-11-2026).
            observacion = " || ".join(r.respuesta for r in suyas)
        else:
            observacion = (
                cabeza
                + (furips if total else "")
                + cierre.format(servicio=renglon.servicio.strip(), valor=pesos(renglon.valor))
            )
        fallo[renglon.fila] = Decision(
            "RE9901",
            0,
            observacion,
            "glosa total del FURIPS" if total else "sin reconocimiento en la respuesta radicada",
        )

    # tope y coherencia, pase lo que pase
    for renglon in renglones:
        d = fallo[renglon.fila]
        d.aceptado = max(0, min(d.aceptado, renglon.valor))
        d.codigo = codigo_respuesta(d.aceptado, renglon.valor)
    return fallo


ACEPTA = re.compile(r"(?<!NO )SE ACEPTA")


def _acepta(observacion: str) -> bool:
    """¿El texto ya escrito reconoce valor? «NO SE ACEPTA» no cuenta."""
    return bool(ACEPTA.search(sin_tildes(observacion).upper()))


def _es_del_servicio(renglon: Renglon, resp: Respuesta) -> bool:
    """¿Este renglón de DGH es de verdad del servicio de esta respuesta?

    Que el cruce lo haya amarrado a alguna respuesta del grupo no basta: el
    auditor pega en «Observaciones» el texto de la glosa, así que un renglón de
    OTRO servicio puede quedar amarrado por el texto y terminar recibiendo plata
    que no es suya (pasó con un KIT DE MONITOREO que iba a recibir el aceptado
    del AGUA OXIGENADA). Se le exige prueba propia:

      · el mismo nombre de servicio, o el mismo código; o
      · que el renglón sea exactamente esa glosa (mismo valor que lo glosado); o
      · que lleve pegado en sus observaciones el texto de esa glosa del ADRES.
    """
    if clave(renglon.servicio) and clave(renglon.servicio) == clave(resp.servicio):
        return True
    if clave(renglon.codigo) and clave(renglon.codigo) == clave(resp.codigo):
        return True
    if resp.glosado and renglon.valor == resp.glosado:
        return True
    return bool(resp.texto_adres) and resp.texto_adres in renglon.observaciones_clave


def _derramar(
    renglones: list[Renglon],
    respuestas: list[Respuesta],
    fallo: dict[int, Decision],
    grupos_de_fila: dict[int, set[tuple[str, str, int]]],
) -> None:
    """Devuelve a la cuenta el sobrante que el cruce 1 a 1 dejó colgando.

    El cruce casa UNA respuesta con UN renglón, pero la ADRES y DGH no siempre
    parten el cobro igual. Caso real de la HUS405724: la ADRES glosó el catéter
    CINCO veces de $5.100 —y aceptó las cinco, $25.500— mientras que DGH lo
    cargó en CUATRO líneas: $5.100, $5.100, $10.200 y $5.100, que también suman
    $25.500. El cruce puso $5.100 en cada línea y dejó la quinta respuesta sin
    usar, aunque la línea de $10.200 tenía hueco justo para ella: el trámite
    declaraba $99.800 donde el motor declaraba $104.900.

    El sobrante se vierte SOLO en renglones del mismo grupo de servicio (misma
    factura, mismo código, mismo valor glosado) y SOLO hasta el hueco que le
    quede a cada uno. Así nunca se mueve plata de un servicio a otro, nunca se
    acepta más de lo objetado y nunca se pasa de lo que el motor declara: el
    sobrante ya estaba declarado, solo que sin un sitio donde caer.

    Los renglones sin respuesta —los de glosa total del FURIPS, que dicen «NO SE
    ACEPTA»— no pertenecen a ningún grupo y por eso no reciben nada: su texto no
    puede quedar contradiciendo al valor.
    """
    por_grupo: dict[tuple[str, str, str, int], list[Renglon]] = collections.defaultdict(list)
    for renglon in renglones:
        for g in grupos_de_fila.get(renglon.fila, ()):
            por_grupo[g].append(renglon)

    for resp in sorted(respuestas, key=lambda r: r.fila):
        if resp.saldo <= 0:
            continue
        g = grupo_de_servicio(resp)
        if g is None:
            continue
        candidatos = [r for r in por_grupo.get(g, []) if _es_del_servicio(r, resp)]
        # Primero el hueco más grande: deja menos renglones a medio aceptar, que
        # es lo que el auditor tiene que revisar uno por uno en DGH.
        for renglon in sorted(
            candidatos, key=lambda x: (-(x.valor - fallo[x.fila].aceptado), x.fila)
        ):
            hueco = renglon.valor - fallo[renglon.fila].aceptado
            toma = min(resp.saldo, hueco)
            if toma <= 0:
                continue
            _anotar_origen(fallo[renglon.fila], resp, mismo_servicio=True)
            fallo[renglon.fila].aceptado += toma
            resp.saldo -= toma
            if resp.saldo <= 0:
                break


def _anotar_origen(decision: Decision, resp: Respuesta, mismo_servicio: bool) -> None:
    """Deja escrito de qué respuesta salió la plata que acaba de entrar.

    Sin esto un renglón podía quedar con $2.692.000 aceptados bajo un texto que
    empieza «SE SUBSANA», que es decir lo contrario del valor. Si el texto que ya
    tenía NIEGA el reconocimiento, se reescribe encabezando con la respuesta que
    paga; si ya reconocía, basta con añadir de dónde vino el resto."""
    de_donde = (
        "la ADRES glosó el mismo servicio por otra causal y la cuenta por cobrar lo tiene repartido"
        if mismo_servicio
        else "ese servicio no tiene en DGH un renglón con saldo donde descontarlo, así que se "
        "aplica aquí para que la factura cuadre con lo que se le respondió a la ADRES"
    )
    if not _acepta(decision.observacion):
        decision.observacion = (
            f"{resp.respuesta}  || Este renglón se objetó en DGH por otro concepto; "
            f"{de_donde}. La respuesta de su propia causal fue: {decision.observacion}"
        )
    elif resp.respuesta not in decision.observacion:
        decision.observacion += (
            f"  || Parte del valor aceptado sale de la respuesta a la causal "
            f"{resp.causal or 'del ADRES'}: {de_donde} — {resp.respuesta}"
        )


def _cuadrar_la_factura(
    renglones: list[Renglon],
    respuestas: list[Respuesta],
    fallo: dict[int, Decision],
) -> int:
    """Último paso: que la factura cuadre con lo que se le respondió a la ADRES.

    Después del derrame por servicio puede quedar plata aceptada sin colocar,
    porque ese servicio no tiene en DGH un renglón con saldo. Caso real del
    paquete 31078: la ADRES glosó «Abdomen total» CUATRO veces por $2.692.000 y
    el hospital aceptó $3.443.900, mientras DGH tiene UNA sola línea de
    $2.692.000 que ya quedó llena.

    Cargar en DGH la objeción que falta ya no es posible, así que el sobrante se
    aplica en otros renglones de LA MISMA FACTURA que todavía tengan saldo, de
    mayor a menor. Se sigue respetando lo único que DGH no perdona —ningún
    renglón acepta más de lo que objetó— y la factura cierra con la cifra que el
    hospital le declaró a la ADRES. Cada renglón que recibe deja escrito de qué
    respuesta salió esa plata y por qué cayó ahí, para que el soporte se pueda
    seguir renglón por renglón.

    Devuelve cuánta plata se colocó por esta vía."""
    por_factura: dict[str, list[Renglon]] = collections.defaultdict(list)
    for renglon in renglones:
        por_factura[renglon.factura].append(renglon)

    movido = 0
    for resp in sorted(respuestas, key=lambda r: r.fila):
        if resp.saldo <= 0 or not resp.factura:
            continue
        # Solo renglones que ya tienen una respuesta de verdad: los que todavía
        # no se han decidido son los de glosa total del FURIPS, que dicen «NO SE
        # ACEPTA», y ahí no se mete plata.
        abiertos = [x for x in por_factura.get(resp.factura, []) if x.fila in fallo]
        for renglon in sorted(
            abiertos, key=lambda x: (-(x.valor - fallo[x.fila].aceptado), x.fila)
        ):
            hueco = renglon.valor - fallo[renglon.fila].aceptado
            toma = min(resp.saldo, hueco)
            if toma <= 0:
                continue
            _anotar_origen(fallo[renglon.fila], resp, mismo_servicio=False)
            fallo[renglon.fila].aceptado += toma
            resp.saldo -= toma
            movido += toma
            if resp.saldo <= 0:
                break
    return movido


# ── escritura ──────────────────────────────────────────────────────────────
def _celda(col: str, fila: int, valor: str | int, estilo: str) -> str:
    ref = f"{col}{fila}"
    if isinstance(valor, str):
        limpio = SIN_XML.sub(" ", valor).replace("\xa0", " ").strip()
        return (
            f'<c r="{ref}"{estilo} t="inlineStr"><is><t xml:space="preserve">'
            f"{escape(limpio)}</t></is></c>"
        )
    return f'<c r="{ref}"{estilo}><v>{valor}</v></c>'


_CELDA = re.compile(r'<c r="([A-Z]+)\d+"(?: [^>]*?)?(?:/>|>.*?</c>)', re.S)


def escribir(
    origen: str | Path,
    salida: str | Path,
    decisiones: dict[int, Decision],
    fecha_cargue: dt.date,
    hoja: str = HOJA_TRAMITE,
    destino: Destino | None = None,
) -> None:
    """Reescribe la hoja como texto por dentro del zip: lo demás queda idéntico.

    Cada dato va en la columna que dice su encabezado (`leer_destino`). Las
    celdas de la fila quedan en el orden de sus columnas, como lo exige Excel.
    """
    destino = destino or leer_destino(origen, hoja)
    interna = _hojas(origen)[hoja]
    fecha = serial_excel(fecha_cargue)
    z = zipfile.ZipFile(origen)
    try:
        xml = z.read(interna).decode("utf-8")

        def rehacer(m: re.Match) -> str:
            bloque, fila = m.group(0), int(m.group(1))
            d = decisiones.get(fila)
            if d is None:
                return bloque
            # Se copia el estilo de una celda que ya exista en la fila, para que
            # las nuevas se vean igual que el resto.
            e = re.search(r'<c r="[A-Z]+%d"( s="\d+")' % fila, bloque)
            estilo = e.group(1) if e else ""
            if bloque.endswith("/>"):  # fila vacía autocerrada
                apertura, dentro = bloque[:-2] + ">", ""
            else:
                apertura = bloque[: bloque.index(">") + 1]
                dentro = bloque[len(apertura) : -len("</row>")]
            celdas = [(c.group(1), c.group(0)) for c in _CELDA.finditer(dentro)]
            if "".join(x for _col, x in celdas) != dentro:
                raise ValueError(f"la fila {fila} trae algo que no es una celda: no se reescribe")
            # Lo que ya traía la plantilla en las columnas de la respuesta se cambia.
            celdas = [(col, x) for col, x in celdas if col not in destino.columnas]
            for col, valor in (
                (destino.fecha, fecha),
                (destino.codigo, d.codigo),
                (destino.valor, d.aceptado),
                (destino.observacion, d.observacion),
            ):
                if col:
                    celdas.append((col, _celda(col, fila, valor, estilo)))
            celdas.sort(key=lambda c: indice_columna(c[0]))
            return apertura + "".join(x for _col, x in celdas) + "</row>"

        xml = re.sub(r'<row r="(\d+)"[^>]*?(?:/>|>.*?</row>)', rehacer, xml, flags=re.S)
        with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as sal:
            for nombre in z.namelist():
                sal.writestr(nombre, xml.encode("utf-8") if nombre == interna else z.read(nombre))
    finally:
        z.close()


def _letra(indice: int) -> str:
    """27 → AA. Lo contrario de `indice_columna`."""
    letras = ""
    while indice:
        indice, resto = divmod(indice - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def recortar(
    origen: str | Path,
    salida: str | Path,
    facturas: set[str],
    quedarse: bool = True,
    hoja: str = HOJA_TRAMITE,
) -> int:
    """Copia del export de DGH con solo las filas de esas facturas (o sin ellas, con
    `quedarse=False`). Es para el piloto de una factura antes del cargue (G-31).

    Las filas que quedan se numeran seguidas desde la 2, porque una fila vacía en
    medio puede cortar la lectura del cargue. Con ellas se ajustan el rango de la
    hoja, el del filtro y el de los avisos de Excel; el resto del libro queda
    igual. Un libro con celdas combinadas, formatos condicionales, listas o
    vínculos no se recorta: no se adivina cómo moverlos. Devuelve cuántas filas
    de datos quedaron.
    """
    quiero = {numero_factura(f) for f in facturas}
    filas = {n: c for n, c in filas_de(origen, hoja)}
    nuevo = {1: 1}
    for n in sorted(filas):
        if (
            n != 1
            and filas[n]
            and (numero_factura(filas[n].get(COL_FACTURA)) in quiero) == quedarse
        ):
            nuevo[n] = len(nuevo) + 1
    interna = _hojas(origen)[hoja]
    z = zipfile.ZipFile(origen)
    try:
        xml = z.read(interna).decode("utf-8")
        for etiqueta in (
            "mergeCell",
            "conditionalFormatting",
            "dataValidation",
            "hyperlink",
            "tablePart",
        ):
            if re.search(r"<%s\b" % etiqueta, xml):
                raise ValueError(f"el libro trae {etiqueta}: no se recorta")

        def renumerar(m: re.Match) -> str:
            viejo = int(m.group(1))
            if viejo not in nuevo:
                return ""
            n = nuevo[viejo]
            bloque = re.sub(r'(<c r="[A-Z]+)%d"' % viejo, lambda c: f'{c.group(1)}{n}"', m.group(0))
            return f'<row r="{n}"' + bloque[len(f'<row r="{viejo}"') :]

        xml = re.sub(r'<row r="(\d+)"[^>]*?(?:/>|>.*?</row>)', renumerar, xml, flags=re.S)
        ultima = max(nuevo.values())
        ancho = max((indice_columna(col) for c in filas.values() for col in c), default=1)
        xml = re.sub(r'(<dimension ref=")[^"]*"', rf'\g<1>A1:{_letra(ancho)}{ultima}"', xml)
        xml = re.sub(r'(<autoFilter ref="[A-Z]+1:[A-Z]+)\d+"', rf'\g<1>{ultima}"', xml)
        if "<pane" not in xml:  # que abra arriba, y no en una fila que ya no existe
            xml = re.sub(r"<selection\b[^>]*/>", '<selection activeCell="A1" sqref="A1"/>', xml)
            xml = re.sub(r' topLeftCell="[A-Z]+\d+"', "", xml)
        libro = z.read("xl/workbook.xml").decode("utf-8")
        libro = re.sub(
            r"(_xlnm\._FilterDatabase[^>]*>[^<]*!\$[A-Z]+\$1:\$[A-Z]+\$)\d+",
            rf"\g<1>{ultima}",
            libro,
        )
        with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as sal:
            for nombre in z.namelist():
                if nombre == interna:
                    sal.writestr(nombre, xml.encode("utf-8"))
                elif nombre == "xl/workbook.xml":
                    sal.writestr(nombre, libro.encode("utf-8"))
                else:
                    sal.writestr(nombre, z.read(nombre))
    finally:
        z.close()
    return len(nuevo) - 1


def revisar(
    origen: str | Path,
    salida: str | Path,
    hoja: str = HOJA_TRAMITE,
    destino: Destino | None = None,
) -> list[str]:
    """Las reglas de plata, releídas del archivo escrito. Lista vacía = todo bien.

    Las columnas de la respuesta se leen de los encabezados del ORIGEN, no de
    letras fijas: así se caza un dato escrito en la columna de al lado.
    """
    destino = destino or leer_destino(origen, hoja)
    intocables = (
        "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z AA AB AC AD AE AF AG AH"
    ).split()
    antes = {n: c for n, c in filas_de(origen, hoja)}
    ahora = {n: c for n, c in filas_de(salida, hoja)}
    quejas = []

    movidas = sum(
        1
        for n, c in antes.items()
        for col in intocables
        if str(c.get(col, "")) != str(ahora.get(n, {}).get(col, ""))
    )
    if movidas:
        quejas.append(f"se movieron {movidas} celdas de las columnas A..AH")
    if antes.get(1, {}) != ahora.get(1, {}):
        quejas.append("cambió la fila de los encabezados")
    fuera = sum(
        1
        for n in set(antes) | set(ahora)
        for col in set(antes.get(n, {})) | set(ahora.get(n, {}))
        if col not in intocables
        and col not in destino.columnas
        and str(antes.get(n, {}).get(col, "")) != str(ahora.get(n, {}).get(col, ""))
    )
    if fuera:
        quejas.append(f"se escribieron {fuera} celdas fuera de las columnas de la respuesta")

    datos = [n for n in ahora if n != 1 and ahora[n]]
    for col in destino.columnas:
        vacias = sum(1 for n in datos if not str(ahora[n].get(col, "")).strip())
        if vacias:
            quejas.append(f"quedaron {vacias} renglones sin {col}")

    for n in datos:
        objetado = a_entero(ahora[n].get(COL_VALOR))
        acepta = a_entero(ahora[n].get(destino.valor))
        if not re.fullmatch(r"\d+", str(ahora[n].get(destino.valor, "")).strip()):
            quejas.append(f"la fila {n} no trae un número en {destino.valor} (VALOR ACEPTADO)")
        if acepta > objetado:
            quejas.append(f"la fila {n} acepta {pesos(acepta)} y solo objetó {pesos(objetado)}")
        if str(ahora[n].get(destino.codigo, "")).strip() != codigo_respuesta(acepta, objetado):
            quejas.append(f"la fila {n} tiene un código que no concuerda con su valor")

    hojas_antes, hojas_ahora = zipfile.ZipFile(origen), zipfile.ZipFile(salida)
    try:
        if set(hojas_antes.namelist()) != set(hojas_ahora.namelist()):
            quejas.append("se perdieron o sobran partes del libro")
        cruda = hojas_ahora.read(_hojas(salida)[hoja]).decode("utf-8")
        if (
            "mc:Ignorable" in hojas_antes.read(_hojas(origen)[hoja]).decode("utf-8")
            and "mc:Ignorable" not in cruda
        ):
            quejas.append("se perdió mc:Ignorable: Excel diría «[Reparado]»")
    finally:
        hojas_antes.close()
        hojas_ahora.close()
    return quejas


@dataclass
class Cuadre:
    """Lo que el motor declara aceptado de una factura contra lo que se pudo
    escribir en su trámite."""

    factura: str
    declarado: int
    colocado: int

    @property
    def hueco(self) -> int:
        return self.declarado - self.colocado


def cuadre_por_factura(
    renglones: list[Renglon], decisiones: dict[int, Decision], declarado: dict[str, int]
) -> list[Cuadre]:
    """El control que el auditor hacía a mano: filtrar una factura en los dos
    Excel y comparar las dos sumas de la barra de estado.

    Así se descubrió que a la HUS405724 le faltaban $5.100 — el motor declaraba
    $104.900 y el trámite escribía $99.800—. Un descuadre no siempre es un
    error: cuando la ADRES glosa el MISMO servicio dos veces con causales
    distintas y la cuenta por cobrar tiene una sola línea, esa plata no tiene
    dónde descontarse en DGH y es correcto que quede fuera. Por eso se informa
    factura por factura en vez de hacer fallar la corrida: lo que sí es un error
    —escribir MÁS de lo que el motor declara— lo caza `revisar()`.
    """
    colocado: dict[str, int] = collections.defaultdict(int)
    for renglon in renglones:
        colocado[renglon.factura] += decisiones[renglon.fila].aceptado
    facturas = sorted(set(declarado) | set(colocado))
    return [Cuadre(f, declarado.get(f, 0), colocado.get(f, 0)) for f in facturas]


def falta_por_objetar(
    renglones: list[Renglon],
    respuestas: list[Respuesta],
    decisiones: dict[int, Decision],
) -> list[tuple[str, str, str, int, int, int]]:
    """Qué servicio se quedó sin dónde descontar, y cuánto le falta a DGH.

    Cuando el trámite no cuadra no es que el cruce fallara: es que el hospital
    aceptó de un servicio MÁS de lo que ese servicio tiene objetado en la cuenta
    por cobrar. Caso real de la HUS407666: la ADRES glosó «Abdomen total»
    (código 21715) CUATRO veces por $2.692.000 cada una, el hospital aceptó
    $3.443.900 entre dos de ellas, y en DGH ese código tiene UNA sola línea de
    $2.692.000. Los $751.900 que sobran no caben en ningún renglón sin aceptar
    más de lo objetado, que DGH rechaza.

    Esto NO se arregla en el archivo: se arregla cargando en DGH la objeción que
    falta. Por eso se devuelve el detalle —factura, código, servicio, declarado,
    objetado y faltante— para que el área lo cargue y la próxima corrida cuadre.

    Devuelve tuplas (factura, código, servicio, declarado, objetado, falta).
    """
    objetado: dict[tuple[str, str], int] = collections.defaultdict(int)
    for renglon in renglones:
        objetado[(renglon.factura, clave(renglon.codigo))] += renglon.valor
    colocado: dict[tuple[str, str], int] = collections.defaultdict(int)
    for renglon in renglones:
        colocado[(renglon.factura, clave(renglon.codigo))] += decisiones[renglon.fila].aceptado

    fuera = []
    for resp in respuestas:
        if resp.saldo <= 0:
            continue
        llave = (resp.factura, clave(resp.codigo))
        fuera.append(
            (
                resp.factura,
                resp.codigo,
                resp.servicio,
                colocado[llave] + resp.saldo,
                objetado[llave],
                resp.saldo,
            )
        )
    return sorted(fuera, key=lambda x: -x[5])


def declarado_por_factura(respuestas: list[Respuesta]) -> dict[str, int]:
    """Lo que el motor declara aceptado de cada factura. Hay que llamarla ANTES
    de `decidir()`: decidir gasta el saldo de cada respuesta al colocarlo."""
    fuera: dict[str, int] = collections.defaultdict(int)
    for r in respuestas:
        fuera[r.factura] += r.aceptado
    return dict(fuera)


# ── línea de comandos ──────────────────────────────────────────────────────
def _fecha(texto: str) -> dt.date:
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, abajo se dice «fecha no entendida»
    raise argparse.ArgumentTypeError(f"fecha no entendida: {texto} (use 14/09/2026)")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("tramite", help="export de seguimiento de DGH (la recepción)")
    p.add_argument("respuestas", help="export del motor: Glosas ADRES → Exportar Excel")
    p.add_argument("salida", help="archivo que queda listo para subir a DGH")
    p.add_argument(
        "--fecha-cargue",
        type=_fecha,
        default=dt.date.today(),
        help="fecha que va en FECHA DE CARGUE (por defecto, hoy)",
    )
    p.add_argument("--radicado", default="", help="número del paquete, p. ej. 31078")
    p.add_argument("--pdfs", default="", help="carpeta con los RTA_ADRES_HUS*.pdf radicados")
    p.add_argument("--revisar", action="store_true", help="comprobar el archivo escrito")
    p.add_argument(
        "--solo",
        default="",
        help="solo estas facturas, separadas por coma: el piloto (p. ej. HUS461980)",
    )
    p.add_argument(
        "--sin", default="", help="todas menos estas facturas: lo que sigue después del piloto"
    )
    a = p.parse_args(argv)
    if a.solo and a.sin:
        print("Use --solo o --sin, no los dos.")
        return 1
    if not (a.solo or a.sin):
        return _correr(a)
    import tempfile

    # El piloto (G-31): se recorta una copia del export y se trabaja sobre ella, así
    # `--revisar` compara el archivo escrito con lo que de verdad le dio origen.
    facturas = {f.strip() for f in (a.solo or a.sin).split(",") if f.strip()}
    with tempfile.TemporaryDirectory() as carpeta:
        recortado = Path(carpeta) / Path(a.tramite).name
        try:
            quedan = recortar(a.tramite, recortado, facturas, quedarse=bool(a.solo))
        except ValueError as e:
            print(f"No se escribió nada: {e}.")
            return 1
        print(
            f"{'solo' if a.solo else 'sin'} {', '.join(sorted(facturas))}: "
            f"quedan {quedan} renglones del trámite"
        )
        a.tramite = str(recortado)
        return _correr(a)


def _correr(a: argparse.Namespace) -> int:
    renglones = leer_tramite(a.tramite)
    respuestas = leer_respuestas(a.respuestas)
    if not renglones:
        print(f"El trámite no trae renglones: revise la hoja «{HOJA_TRAMITE}».")
        return 1
    try:
        destino = leer_destino(a.tramite)
    except ValueError as e:
        print(f"No se escribió nada: {e}.")
        return 1
    if a.pdfs:
        print(
            f"respuestas respaldadas por su PDF radicado: "
            f"{aplicar_pdfs_radicados(respuestas, a.pdfs)} de {len(respuestas)}"
        )

    # Antes de decidir: decidir gasta el saldo de cada respuesta al colocarlo.
    declarado = declarado_por_factura(respuestas)
    decisiones = decidir(renglones, respuestas, a.radicado)
    escribir(a.tramite, a.salida, decisiones, a.fecha_cargue, destino=destino)

    aceptado = sum(d.aceptado for d in decisiones.values())
    print(Path(a.salida).name)
    print(f"   renglones diligenciados : {len(decisiones)} de {len(renglones)}")
    print(
        "   columnas de la respuesta: "
        + " · ".join(
            f"{col} {nombre}"
            for col, nombre in (
                (destino.fecha, "FECHA DE CARGUE"),
                (destino.codigo, "CODIGO DE RESPUESTA"),
                (destino.valor, "VALOR ACEPTADO"),
                (destino.observacion, "OBSERVACION"),
            )
            if col
        )
    )
    if destino.fecha:
        print(f"   fecha de cargue         : {a.fecha_cargue:%d/%m/%Y}")
    else:
        print("   fecha de cargue         : la plantilla no trae FECHA DE CARGUE (no se escribe)")
    print(f"   valor aceptado total    : {pesos(aceptado)}")
    print(f"   valor objetado total    : {pesos(sum(r.valor for r in renglones))}")
    print()
    cuenta = collections.Counter(d.codigo for d in decisiones.values())
    for cod in sorted(cuenta):
        plata = sum(d.aceptado for d in decisiones.values() if d.codigo == cod)
        print(f"   {cod}: {cuenta[cod]:>5} renglones   {pesos(plata):>15}")
    print()
    print("   de dónde salió cada respuesta:")
    for via, cuantos in collections.Counter(d.via for d in decisiones.values()).most_common():
        plata = sum(d.aceptado for d in decisiones.values() if d.via == via)
        print(f"   · {via:<44} {cuantos:>5}   {pesos(plata):>15}")

    cuadres = cuadre_por_factura(renglones, decisiones, declarado)
    faltantes = falta_por_objetar(renglones, respuestas, decisiones)
    descuadradas = [c for c in cuadres if c.hueco > 0]
    de_mas = [c for c in cuadres if c.hueco < 0]
    print()
    print("   cuadre contra el motor (lo que el hospital declara aceptado):")
    print(
        f"   · facturas que cuadran exacto . {len(cuadres) - len(descuadradas) - len(de_mas)}"
        f" de {len(cuadres)}"
    )
    print(f"   · declarado por el motor ...... {pesos(sum(c.declarado for c in cuadres)):>15}")
    print(f"   · colocado en el trámite ...... {pesos(sum(c.colocado for c in cuadres)):>15}")
    print(f"   · sin colocar ................. {pesos(sum(c.hueco for c in descuadradas)):>15}")
    if descuadradas:
        print()
        print("   Las que no cuadran, y POR QUÉ. No es que el cruce falle: el hospital")
        print("   aceptó MÁS de lo que hay objetado en DGH, y un renglón no puede aceptar")
        print("   por encima de lo que objetó — DGH rechaza el cargue:")
        print()
        objetado_factura: dict[str, int] = collections.defaultdict(int)
        for renglon in renglones:
            objetado_factura[renglon.factura] += renglon.valor
        for c in sorted(descuadradas, key=lambda x: -x.hueco):
            print(
                f"   · {c.factura:<12} declarado {pesos(c.declarado):>14}"
                f"   colocado {pesos(c.colocado):>14}   falta {pesos(c.hueco):>12}"
            )
            if c.colocado >= objetado_factura[c.factura]:
                print(
                    f"        LA FACTURA ENTERA YA ESTÁ ACEPTADA AL TOPE: en DGH solo tiene"
                    f" {pesos(objetado_factura[c.factura])} objetados y el hospital le declaró"
                    f" {pesos(c.declarado)} a la ADRES. No cabe un peso más en ningún renglón."
                )
                for fac, cod, serv, decl, obj, falta in faltantes:
                    if fac == c.factura:
                        print(
                            f"        Viene del servicio {cod} ({serv[:30]}): tiene objetados"
                            f" {pesos(obj)} y se le aceptaron {pesos(decl)}. Hay que revisar si"
                            f" faltó cargar objeción o si esa aceptación quedó de más."
                        )
            else:
                for fac, cod, serv, decl, obj, falta in faltantes:
                    if fac == c.factura:
                        print(
                            f"        el servicio {cod} ({serv[:32]}) tiene objetados {pesos(obj)}"
                            f" en DGH y el hospital le aceptó {pesos(decl)}:"
                            f" FALTA CARGAR {pesos(falta)} de objeción."
                        )

    if a.revisar:
        quejas = revisar(a.tramite, a.salida, destino=destino)
        for c in de_mas:
            quejas.append(
                f"la factura {c.factura} acepta {pesos(c.colocado)} y el motor solo "
                f"declara {pesos(c.declarado)}"
            )
        print()
        for q in quejas:
            print(f"   ✗ {q}")
        if quejas:
            return 1
        print("   ✓ columnas A..AH intactas, sin celdas vacías y la plata cuadra")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
