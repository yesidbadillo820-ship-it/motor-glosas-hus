"""Preguntarle a los PDF de los soportes desde la caja de «Analizar glosa».

P-80 (MP-09), 19-10-2026. Yesid: «debe el motor tambien permitir en ese mismo
consultas, ejemplo le subo un pdf y le pregunto en donde dice que se le
realiza el procediendo y debe decir la fecha el medico y todo».

Cómo contesta, en este orden:

1. **Lee cada PDF página por página** con PyMuPDF, en un hilo aparte (con el
   texto ya normalizado allá mismo: el hilo del motor no se toca). No usa
   `PdfService.extraer`: ese lector, en un PDF de más de 4 páginas, se salta
   casi todo el medio, que es justo donde suele estar la nota operatoria. Hay
   un tope de páginas por pregunta y un reloj de lectura que le deja su
   tiempo a la IA; lo que no se alcanzó a leer se dice.
   Las páginas sin texto se anotan con su número, y también las escaneadas
   que traen solo un encabezado y un pie de texto (casi toda la página es
   imagen): la lectura de imágenes es de pago y está apagada (G-24).
2. **Python escoge las páginas** que nombran lo que se pregunta (y la vecina
   de cada una), hasta unos 20.000 caracteres, cada una con su rótulo
   «ARCHIVO <nombre> — PÁG <n>». Un término que sale en más de la mitad de
   las páginas («fecha») pesa poco. De una página muy larga va el pedazo
   donde se nombra lo preguntado, y se dice que se recortó. Lo que sobra del
   cupo se llena con las demás páginas enteras: pueden decirlo con otras
   palabras. Una lista corta de sinónimos médicos, a la vista en
   `_SINONIMOS_MEDICOS`, busca también lo mismo dicho de otra forma
   («vacuna antitetánica» → «toxoide tetánico», P-86).
3. **Una sola pregunta a la IA**, que debe contestar en JSON: archivo, página,
   fecha, médico y una cita copiada de la página.
4. **Python comprueba cada hallazgo** contra el texto de la página que la IA
   dice, palabra por palabra y con bordes de palabra. La cita que se muestra
   la toma Python de la página (con lo que va antes y después), no la que
   escribió la IA. Si en la cita o junto a ella la página dice «no», «se
   solicita», «se ordena», «programada», «pendiente»…, el hallazgo no se da
   por comprobado: queda «para revisar» con el contexto a la vista. La fecha
   y el médico solo quedan si están escritos completos en esa página (el
   médico, junto a una marca de profesional); la fecha se reconoce por su
   valor y se muestra como la escribe la página.

Lo que la respuesta nunca hace (regla «no inventar» del CLAUDE.md):
  · decir «no aparece» cuando quedó sin leer algo que podía tenerlo
    (candidatas que no cupieron, páginas que la IA no vio, escaneadas,
    recortadas, más allá del tope, documentos que no se abrieron o no se
    buscaron): eso es «incompleto», con cuáles quedaron por fuera;
  · decir «no aparece» cuando la IA sí dijo dónde y Python no lo pudo
    comprobar: eso es «para revisar», con lo que dijo la IA marcado.

El folio impreso solo se nombra si la página lo trae como rótulo («Folio 59»
en el encabezado o en el pie); si no, la ubicación es «pág. N del archivo».

Privacidad: nada de esto se guarda (ni caché, ni disco, ni base de datos) y
el registro del servidor solo lleva conteos: ni la pregunta (puede traer el
nombre del paciente) ni texto de los soportes.
"""

from __future__ import annotations

import asyncio
import bisect
import hashlib
import logging
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterator, NamedTuple, Optional, Union

import httpx

from app.core.config import espera_maxima

logger = logging.getLogger("motor_glosas")

URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"

ORIGEN_SUBIDO = "subido"
ORIGEN_SERVIDOR = "servidor"

# Lo que se le manda a la IA. El cupo por minuto de la IA también lo gasta el
# dictamen: no se le manda el expediente entero, solo las páginas que nombran
# lo preguntado.
TOPE_TEXTO = 20_000
TOPE_POR_PAGINA = 5_000
# Una página con menos letras que esto no tiene texto que leer (escaneada, o
# solo un sello).
MIN_LETRAS_PAGINA = 20
# Una página casi toda imagen (más de la mitad tapada) y con menos letras que
# esto es una escaneada con un encabezado o un sello de texto encima: lo que
# importa está en la imagen y el motor no lo lee. Salvo que su texto esté en
# el cuerpo (MAX_TEXTO_EN_EL_CUERPO o más) Y cubra MIN_ALTO_DEL_TEXTO del
# alto, o más: es una hoja corta impresa sobre una plantilla (revisión d del
# 19-10, hallazgo 8).
MAX_LETRAS_ESCANEADA = 300
MIN_TAPADO_POR_IMAGEN = 0.5
# Con más letras, también lo es si casi todo su texto está en el encabezado y
# en el pie: el escáner de gestión documental pone arriba hospital, paciente,
# EPS, servicio, cama y médico tratante, y abajo el radicado y «página k de
# n», y eso pasa fácil de 300 letras (revisión del 19-10, hallazgo 21). Se
# mira DÓNDE está el texto, no cuánto hay: si en el cuerpo de la página (la
# franja del medio, de este alto) cae menos de esta parte de sus letras, lo
# que dice la hoja está en la imagen. Un formato con el logo de fondo, o un
# escaneado con OCR, tienen el texto en el cuerpo y sí se leen.
CUERPO_DE_LA_PAGINA = (0.25, 0.75)
MAX_TEXTO_EN_EL_CUERPO = 0.10
# Pero una nota corta impresa sobre un membrete de toda la hoja, o un informe
# con fotos en el medio, también tienen el texto arriba y abajo, y son páginas
# de texto (revisión c del 19-10, hallazgo 8). Lo que las separa del marco del
# escáner es CUÁNTO de la hoja cubre su texto: los renglones de un encabezado
# y un pie (3 a 5 arriba, 1 o 2 abajo, de 7 a 9 puntos) cubren entre el 5 y el
# 9,6 % del alto; la nota y el informe de la revisión, del 11 al 13 %. Con
# esta parte del alto cubierta, o más, la página no es escaneada. Una nota de
# 5 o 6 renglones cubre lo mismo que un marco y sigue saliendo escaneada: es
# el lado seguro («revísela a ojo», nunca «No aparece»).
MIN_ALTO_DEL_TEXTO = 0.10
# El cuerpo y el alto se miden solo con los renglones horizontales: los que
# suben o bajan más que esto (el seno del ángulo; 0,05 son unos 3°) son un
# sello vertical o una marca de agua (revisión d del 19-10, hallazgo 6).
MAX_INCLINACION_DEL_RENGLON = 0.05
# Cuántas páginas se leen, como mucho, en una pregunta (sumando todos los
# PDF). Con más, la lectura no alcanza a terminar antes del corte del túnel.
TOPE_PAGINAS = 2_000
# Un término que sale en más de la mitad de las páginas no distingue nada:
# pesa esta fracción.
FACTOR_TERMINO_COMUN = 0.1
# Una cita con menos palabras o letras que esto no prueba nada («SÍ»,
# «FECHA», «procedimiento»).
MIN_PALABRAS_CITA = 4
MIN_LETRAS_CITA = 12
# Entre dos pedazos de una cita cortada con «…», como mucho esto: no se cosen
# pedazos lejanos.
MAX_HUECO_CITA = 150
# Lo que se muestra antes y después de la cita.
LETRAS_DE_CONTEXTO = 80
# Qué tan cerca del nombre tiene que estar la marca de profesional.
CERCA_DEL_MEDICO = 80
MAX_HALLAZGOS = 8
# Tokens de la respuesta: el razonador gasta también de aquí.
TOPE_RESPUESTA = 2500
# Por debajo de esto ni se intenta otra pregunta a la IA: no alcanza a volver.
MINIMO_PARA_PREGUNTAR_S = 8.0
# La lectura para a tiempo para dejarle esto a la IA (si el presupuesto da).
RESERVA_IA_S = 25.0
# La lectura siempre tiene al menos esto, aunque el presupuesto sea corto.
MINIMO_LECTURA_S = 2.0
# Lo que puede durar toda la consulta si quien llama no dice otra cosa. Corre
# debajo del corte del túnel (ver `espera_maxima`).
PRESUPUESTO_POR_DEFECTO_S = 75.0
# Cuántos soportes del servidor se abren, como mucho (lo mismo que el auditor
# forense).
MAX_DEL_SERVIDOR = 5

NO_APARECE = "No aparece en los documentos leídos."
ESTADO_ENCONTRADO = "encontrado"
# La IA dijo dónde, pero Python no lo pudo dar por comprobado.
ESTADO_PARA_REVISAR = "para_revisar"
# No apareció en lo que se leyó, pero quedaron páginas sin leer que podían
# tenerlo.
ESTADO_INCOMPLETO = "incompleto"
ESTADO_NO_APARECE = "no_aparece"
ESTADO_SIN_RESPUESTA = "sin_respuesta"

CORTE_TOPE = "tope"
CORTE_TIEMPO = "tiempo"

NOTA_PEDAZO = "[Pedazo de una página larga: solo la parte donde se nombra lo preguntado.]"

SYSTEM = """Eres auditor de cuentas médicas de un hospital público colombiano. El gestor te hace una PREGUNTA sobre los soportes (PDF) de una factura. Recibes el TEXTO de algunas páginas de esos PDF. Cada página empieza con el rótulo «=== ARCHIVO <nombre> — PÁG <n> ===», que puso el sistema: PÁG es la página dentro del archivo PDF, no un folio impreso.

REGLAS INNEGOCIABLES:
1. Contesta SOLO con lo que está escrito en esas páginas. Prohibido suponer, deducir o completar con lo que suele pasar.
2. Por cada sitio donde esté lo que se pregunta, da un hallazgo con:
   - "archivo": el nombre exacto que trae el rótulo;
   - "pagina": el número n del rótulo;
   - "fecha": la fecha que esa página trae para lo preguntado, copiada tal como está escrita, o "" si no hay;
   - "medico": el nombre del médico o profesional, copiado tal como está escrito en esa página, o "" si no hay;
   - "cita": un pedazo corto (de 5 a 30 palabras) COPIADO LETRA POR LETRA de esa página, que pruebe lo preguntado. No lo resumas, no lo corrijas, no le cambies palabras.
3. Si lo preguntado no aparece en las páginas, contesta "encontrado": false y "hallazgos": [].
4. No escribas el nombre ni el documento de identidad del paciente.
5. Como máximo 8 hallazgos, los más útiles primero.
6. Responde SOLO con este JSON, sin texto antes ni después:
{"encontrado": true, "respuesta": "una frase corta", "hallazgos": [{"archivo": "...", "pagina": 1, "fecha": "...", "medico": "...", "cita": "..."}]}"""


# ── Lo que se le dice al gestor cuando la IA no contesta ────────────────────
# Sin nombrar proveedor ni modelo: eso solo lo ve el administrador (06-10).
AVISOS_IA = {
    "sin_clave": (
        "La inteligencia artificial no está configurada en este motor. Avísele al administrador."
    ),
    "clave": "La inteligencia artificial rechazó la clave del motor. Avísele al administrador.",
    "cupo": (
        "La inteligencia artificial llegó a su límite de uso por minuto. Espere un minuto y "
        "vuelva a preguntar."
    ),
    "tiempo": (
        "La inteligencia artificial no contestó a tiempo. Vuelva a preguntar en un momento; si "
        "sigue igual, pregunte con un solo PDF."
    ),
    # A la IA nunca se le alcanzó a preguntar: el tiempo se fue en leer los
    # PDF (o en traer los del servidor). No se le echa la culpa a la IA.
    "sin_tiempo": (
        "No alcanzó el tiempo para preguntarle a la inteligencia artificial: leer los PDF (y "
        "traer los del servidor de radicación) se llevó el tiempo de la consulta. Pregunte con "
        "menos PDF, o solo con el que trae lo que busca."
    ),
    "red": "No hubo conexión con la inteligencia artificial. Vuelva a intentar en un momento.",
    "respuesta_rota": (
        "La inteligencia artificial contestó algo que no se pudo leer. Vuelva a preguntar, con "
        "otras palabras si hace falta."
    ),
    "sin_modelo": (
        "La inteligencia artificial no está disponible en este momento. Avísele al administrador."
    ),
}


def _aviso_de(motivo: str) -> str:
    if motivo.startswith("http_"):
        return (
            f"La inteligencia artificial no respondió (error {motivo[5:]}). Vuelva a intentar "
            "en un momento."
        )
    return AVISOS_IA.get(motivo, AVISOS_IA["red"])


# ── Normalizar para comparar ────────────────────────────────────────────────


def _sin_tildes(texto: str) -> str:
    s = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return s.lower()


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, sin guiones de corte de renglón y con un solo
    espacio entre palabras. Se usa igual para la página y para lo que dice la
    IA, así que «Cirugía» y «CIRUGIA» son lo mismo."""
    s = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)  # «proce-\ndimiento»
    return re.sub(r"\s+", " ", s).strip().lower()


def _letras(texto: str) -> int:
    return sum(1 for c in texto or "" if c.isalpha())


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ── Las palabras de una página, con su posición ─────────────────────────────
#
# La comprobación compara PALABRAS, no pedazos de texto: así «rios» no casa
# dentro de «barrios», «1/03/2026» no casa dentro de «11/03/2026» y una coma
# o unos dos puntos de más o de menos no tumban una cita verdadera. Cada
# palabra guarda dónde está en el texto original, para mostrar el pedazo de
# la propia página.

# Una palabra; si el PDF la partió al final del renglón («proce-\ndimiento»),
# cuenta como una sola. Las tildes sueltas (marcas combinantes: hay PDF que
# escriben «i» + «´» en vez de «í») son parte de la palabra, no la parten.
_LETRA = r"(?:[^\W_]|[̀-ͯ])"
_PALABRA = re.compile(rf"{_LETRA}+(?:-[ \t]*\r?\n\s*{_LETRA}+)*")


class Palabra(NamedTuple):
    texto: str  # sin tildes y en minúsculas
    inicio: int
    fin: int


def palabras(texto: str) -> list[Palabra]:
    salida: list[Palabra] = []
    for m in _PALABRA.finditer(texto or ""):
        limpia = _sin_tildes(re.sub(r"-\s*\n\s*", "", m.group(0)))
        if limpia:
            salida.append(Palabra(limpia, m.start(), m.end()))
    return salida


def _buscar_seguidas(buscadas: list[str], ws: list[Palabra], desde: int = 0) -> Iterator[int]:
    """Dónde empiezan esas palabras, una detrás de otra, sin otra en medio."""
    n = len(buscadas)
    if not n:
        return
    for i in range(max(0, desde), len(ws) - n + 1):
        if all(ws[i + k].texto == buscadas[k] for k in range(n)):
            yield i


def _recorte(texto: str, a: int, b: int) -> str:
    return re.sub(r"\s+", " ", texto[a:b]).strip()


# ── 1. Leer cada PDF página por página ──────────────────────────────────────


@dataclass
class Documento:
    # El rótulo, único en la consulta: si dos archivos distintos se llaman
    # igual, el segundo es «nombre (2)».
    archivo: str
    origen: str
    paginas: list[str] = field(default_factory=list)
    planas: list[str] = field(default_factory=list)
    # Páginas que tiene el PDF (pueden ser más que las leídas). 0 = no abrió.
    total: int = 0
    # Páginas (base 1) casi todas imagen y con poco texto: escaneadas.
    escaneadas: set[int] = field(default_factory=set)
    letras: list[int] = field(default_factory=list)
    # Cómo se llama el archivo de verdad.
    nombre_archivo: str = ""
    # Para los subidos: en qué puesto llegó (0 = el primero), para que la
    # pantalla abra el archivo correcto aunque dos se llamen igual.
    posicion_subido: Optional[int] = None
    # Por qué no se leyeron todas: CORTE_TOPE o CORTE_TIEMPO.
    corte: str = ""
    # No se abrió porque pide clave de apertura (total 0).
    con_clave: bool = False

    def __post_init__(self) -> None:
        if len(self.planas) != len(self.paginas):
            self.planas = [normalizar(p) for p in self.paginas]
        if len(self.letras) != len(self.paginas):
            self.letras = [_letras(p) for p in self.paginas]
        self.total = max(self.total, len(self.paginas))
        self.nombre_archivo = self.nombre_archivo or self.archivo

    @property
    def abierto(self) -> bool:
        return self.total > 0

    def con_texto(self, i: int) -> bool:
        return self.letras[i] >= MIN_LETRAS_PAGINA and (i + 1) not in self.escaneadas

    def sin_texto(self) -> list[int]:
        return [i + 1 for i in range(len(self.paginas)) if not self.con_texto(i)]

    def sin_leer(self) -> Optional[tuple[int, int]]:
        """(primera, última) de las páginas que no se leyeron, o None."""
        if len(self.paginas) < self.total:
            return len(self.paginas) + 1, self.total
        return None


@dataclass
class _Entrada:
    etiqueta: str
    nombre: str
    datos: bytes
    origen: str
    posicion: Optional[int] = None


# (nombre, bytes, origen) o (nombre, bytes, origen, puesto en que llegó).
ArchivoDeEntrada = Union[tuple[str, bytes, str], tuple[str, bytes, str, Optional[int]], _Entrada]


def _entrada(a: ArchivoDeEntrada) -> _Entrada:
    if isinstance(a, _Entrada):
        return a
    nombre, datos, origen = a[0], a[1], a[2]
    posicion = a[3] if len(a) > 3 else None  # type: ignore[misc]
    return _Entrada(etiqueta=nombre, nombre=nombre, datos=datos, origen=origen, posicion=posicion)


def huella(datos: bytes) -> str:
    """La huella del contenido: dos archivos con la misma son el mismo archivo."""
    return hashlib.sha1(datos or b"").hexdigest()


def sin_repetidos(archivos: list[ArchivoDeEntrada]) -> tuple[list[_Entrada], list[dict]]:
    """Quita los archivos repetidos POR CONTENIDO y rotula distinto los que se
    llaman igual sin serlo.

    Un mismo archivo subido dos veces, o subido y también en el servidor, se
    lee una vez (el primero: lo subido va primero) y el repetido se dice en
    `soportes_omitidos`, sin dejar la respuesta incompleta: su texto sí se
    leyó (`podia_tenerlo` falso). Dos archivos distintos con el mismo nombre
    (radicado y vuelto a radicar después de una devolución) se leen los dos:
    el segundo se rotula «nombre (2)», para que la IA y la comprobación no
    los confundan.
    """
    vistos: dict[str, str] = {}
    usados: set[str] = set()
    entradas: list[_Entrada] = []
    omitidos: list[dict] = []
    for a in archivos:
        e = _entrada(a)
        h = huella(e.datos) if e.datos else ""
        if h and h in vistos:
            omitidos.append(
                {
                    "nombre_archivo": e.nombre,
                    "motivo": (
                        f"es el mismo archivo que «{vistos[h]}» (mismo contenido): se leyó una "
                        "sola vez"
                    ),
                    "podia_tenerlo": False,
                }
            )
            continue
        etiqueta, n = e.nombre, 1
        while etiqueta.lower() in usados:
            n += 1
            etiqueta = f"{e.nombre} ({n})"
        e.etiqueta = etiqueta
        usados.add(etiqueta.lower())
        if h:
            vistos[h] = etiqueta
        entradas.append(e)
    return entradas, omitidos


def _hoja(pagina: Any) -> Any:
    """La hoja SIN GIRAR. PyMuPDF da las palabras y las imágenes sin girar,
    pero `pagina.rect` ya viene girado: con /Rotate 90 se medía el alto de
    las palabras contra el ancho de la hoja, y la misma página pasaba de «de
    texto» a «escaneada» (revisión c del 19-10, hallazgo 14)."""
    return pagina.rect * pagina.derotation_matrix


def _tapado_por_imagenes(pagina: Any) -> float:
    """Qué parte de la página tapan las imágenes (0 a 1)."""
    try:
        import pymupdf

        hoja = _hoja(pagina)
        area = hoja.width * hoja.height
        if area <= 0:
            return 0.0
        tapado = 0.0
        for info in pagina.get_image_info():
            r = pymupdf.Rect(info["bbox"]) & hoja
            if not r.is_empty:
                tapado += r.width * r.height
        return min(1.0, tapado / area)
    except Exception:  # noqa: BLE001 — sin medida, se trata como página de texto
        return 0.0


def _renglones_horizontales(pagina: Any) -> list[tuple[float, float, int]]:
    """Los renglones de texto HORIZONTALES de la hoja sin girar: su arriba,
    su abajo y sus letras.

    Un sello vertical en el margen («Radicado 2026-000123», «Documento
    firmado electrónicamente por…») o una marca de agua en diagonal («COPIA
    CONTROLADA») no son el texto de la hoja: su caja es tan alta como el
    texto es largo, y hacían «de texto» a un escaneado (revisión d del
    19-10, hallazgo 6). Una hoja con /Rotate no cuenta como girada (PyMuPDF
    da los renglones sin girar); un texto girado dentro de la hoja sí."""
    import pymupdf

    renglones = []
    # Sin las imágenes: el modo «dict» las trae enteras, y no hacen falta.
    for bloque in pagina.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        for renglon in bloque.get("lines", ()):
            if abs(renglon["dir"][1]) <= MAX_INCLINACION_DEL_RENGLON:
                _, y0, _, y1 = renglon["bbox"]
                letras = sum(_letras(tramo.get("text", "")) for tramo in renglon["spans"])
                renglones.append((y0, y1, letras))
    return renglones


def _texto_en_el_cuerpo(pagina: Any) -> float:
    """Qué parte de las letras de los renglones horizontales cae en el
    cuerpo de la página (la franja del medio, CUERPO_DE_LA_PAGINA), de 0 a
    1. Cada renglón cuenta donde queda su centro."""
    try:
        hoja = _hoja(pagina)
        arriba, abajo = (hoja.y0 + hoja.height * f for f in CUERPO_DE_LA_PAGINA)
        total = en_el_cuerpo = 0
        for y0, y1, n in _renglones_horizontales(pagina):
            total += n
            if arriba <= (y0 + y1) / 2 <= abajo:
                en_el_cuerpo += n
        return en_el_cuerpo / total if total else 0.0
    except Exception:  # noqa: BLE001 — sin medida, se trata como página de texto
        return 1.0


def _alto_del_texto(pagina: Any) -> float:
    """Qué parte del alto de la hoja cubren sus renglones horizontales (0 a
    1), sin contar dos veces el mismo tramo."""
    try:
        hoja = _hoja(pagina)
        if hoja.height <= 0:
            return 1.0
        tramos = sorted(
            (max(y0, hoja.y0), min(y1, hoja.y1)) for y0, y1, _ in _renglones_horizontales(pagina)
        )
        cubierto, hasta = 0.0, hoja.y0
        for a, b in tramos:
            if b > max(a, hasta):
                cubierto += b - max(a, hasta)
                hasta = b
        return cubierto / hoja.height
    except Exception:  # noqa: BLE001 — sin medida, se trata como página de texto
        return 1.0


def _es_escaneada(pagina: Any, letras: int) -> bool:
    """Casi toda imagen (más de la mitad tapada) y con poco texto (menos de
    MAX_LETRAS_ESCANEADA letras) o con el texto solo arriba y abajo
    (encabezado y pie), cubriendo poco de la hoja."""
    if letras < MAX_LETRAS_ESCANEADA:
        # Salvo que el texto esté en el cuerpo Y cubra el alto de una hoja de
        # texto: el registro corto impreso sobre una plantilla de imagen de
        # toda la hoja (revisión d del 19-10, hallazgo 8). Un sello o un
        # encabezado no hacen las dos cosas.
        return _tapado_por_imagenes(pagina) > MIN_TAPADO_POR_IMAGEN and not (
            _texto_en_el_cuerpo(pagina) >= MAX_TEXTO_EN_EL_CUERPO
            and _alto_del_texto(pagina) >= MIN_ALTO_DEL_TEXTO
        )
    try:
        # Barato: una página sin imágenes (casi todas) ni se mide.
        if not pagina.get_images():
            return False
    except Exception:  # noqa: BLE001
        return False
    return (
        _tapado_por_imagenes(pagina) > MIN_TAPADO_POR_IMAGEN
        and _texto_en_el_cuerpo(pagina) < MAX_TEXTO_EN_EL_CUERPO
        and _alto_del_texto(pagina) < MIN_ALTO_DEL_TEXTO
    )


@dataclass
class _Lectura:
    paginas: list[str] = field(default_factory=list)
    planas: list[str] = field(default_factory=list)
    letras: list[int] = field(default_factory=list)
    escaneadas: set[int] = field(default_factory=set)
    total: int = 0
    corte: str = ""
    con_clave: bool = False


def _leer_pdf(datos: bytes, limite: int, hasta: float) -> _Lectura:
    """Lee el PDF página por página. Corre en un hilo aparte.

    Para en `limite` páginas (el tope de la pregunta) o cuando el reloj pasa
    de `hasta` (siempre lee al menos la primera). Nunca lanza: un PDF que no
    se puede abrir devuelve total 0 (y `con_clave` si es porque pide clave de
    apertura: PyMuPDF lo abre y da sus páginas, pero no deja leer ninguna).
    """
    try:
        import pymupdf
    except Exception as e:  # noqa: BLE001 — sin la librería, nada que leer
        logger.debug(f"[CONSULTA-SOPORTES] PyMuPDF no disponible: {type(e).__name__}")
        return _Lectura()
    try:
        with pymupdf.open(stream=datos, filetype="pdf") as pdf:
            if pdf.needs_pass:
                return _Lectura(con_clave=True)
            lectura = _Lectura(total=pdf.page_count)
            for i in range(lectura.total):
                if i >= limite:
                    lectura.corte = CORTE_TOPE
                    break
                if i and time.monotonic() > hasta:
                    lectura.corte = CORTE_TIEMPO
                    break
                try:
                    pagina = pdf.load_page(i)
                    texto = pagina.get_text() or ""
                except Exception:  # noqa: BLE001 — una página dañada queda sin texto
                    pagina, texto = None, ""
                letras = _letras(texto)
                lectura.paginas.append(texto)
                lectura.planas.append(normalizar(texto))
                lectura.letras.append(letras)
                if (
                    pagina is not None
                    and letras >= MIN_LETRAS_PAGINA
                    and _es_escaneada(pagina, letras)
                ):
                    lectura.escaneadas.add(i + 1)
            return lectura
    except Exception as e:  # noqa: BLE001
        logger.debug(f"[CONSULTA-SOPORTES] PDF ilegible: {type(e).__name__}")
        return _Lectura()


async def leer_documentos(
    archivos: list[ArchivoDeEntrada],
    *,
    tope_paginas: Optional[int] = None,
    hasta: Optional[float] = None,
) -> list[Documento]:
    """Lee cada PDF, página por página, en un hilo aparte.

    `archivos` es [(nombre, bytes, origen)] (o las entradas de
    `sin_repetidos`). Un PDF que no se puede abrir queda con total 0
    (`abierto` False): quien llama lo dice. Entre todos se leen como mucho
    `tope_paginas` páginas, y se para de leer cuando el reloj pasa de `hasta`.
    """
    quedan = TOPE_PAGINAS if tope_paginas is None else tope_paginas
    limite_reloj = hasta if hasta is not None else time.monotonic() + 3600.0
    documentos: list[Documento] = []
    for a in archivos:
        e = _entrada(a)
        if e.datos:
            lectura = await asyncio.to_thread(_leer_pdf, e.datos, quedan, limite_reloj)
        else:
            lectura = _Lectura()
        quedan = max(0, quedan - len(lectura.paginas))
        documentos.append(
            Documento(
                archivo=e.etiqueta,
                origen=e.origen,
                paginas=lectura.paginas,
                planas=lectura.planas,
                total=lectura.total,
                escaneadas=lectura.escaneadas,
                letras=lectura.letras,
                nombre_archivo=e.nombre,
                posicion_subido=e.posicion,
                corte=lectura.corte,
                con_clave=lectura.con_clave,
            )
        )
    return documentos


# ── 2. Escoger las páginas que nombran lo que se pregunta ───────────────────

# Palabras que no ayudan a encontrar nada (ya sin tildes).
_VACIAS = frozenset(
    """a al algo algun alguna algunas alguno algunos alla aqui asi aun cada como con contra cual
    cuales cualquier cuando cuanto cuanta cuantos cuantas de del desde dice dicen diga digame dime
    donde dond e el ella ellas ello ellos en entre era eran es esa esas ese eso esos esta estan
    estas este esto estos fue fueron ha han hay hace hacen hizo hicieron la las le les lo los mas
    me mi mis muy muestre muestreme muestrame nos o otra otro para pero por porque que quien
    quienes se sea ser si sin sobre son su sus tambien tiene tienen todo toda todos todas tuvo u
    un una unas uno unos y ya existe existen aparece aparecen aparezca busque buscar busca buscame
    indique indica encuentre ubique decir debe deben favor documento documentos soporte soportes
    archivo archivos pdf paciente pagina paginas folio folios""".split()
)

# (lo que dispara, lo que se busca además). Lo que dispara se compara con el
# comienzo de cada palabra de la pregunta; lo que se busca, con el comienzo de
# cada palabra de la página. «proced» atrapa también «procediendo», como lo
# escribió Yesid.
_SINONIMOS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("proced", "cirug", "quirurg", "operac", "operad", "opero", "interven", "realiz"),
        (
            "cirugia",
            "quirurgic",
            "descripcion quirurgica",
            "nota operatoria",
            "procedimiento",
            "intervencion",
            "operatori",
            "cirujano",
        ),
    ),
    (
        ("medic", "doctor", "dr", "dra", "profesion", "especialist", "cirujan", "firm", "quien"),
        (
            "medico",
            "dr.",
            "dra.",
            "cirujano",
            "especialista",
            "profesional",
            "firma",
            "registro medico",
        ),
    ),
    (("fecha", "cuando", "dia", "hora"), ("fecha", "hora")),
    (("ingres", "admis", "llego", "urgenc"), ("ingreso", "admision", "urgencias", "triage")),
    (("egres", "salida", "alta"), ("egreso", "salida", "alta medica", "epicrisis")),
    (("epicrisis", "resumen"), ("epicrisis", "resumen de egreso", "resumen de historia clinica")),
    (("evoluc",), ("evolucion", "nota de evolucion")),
    (
        ("orden", "ordeno", "formul", "prescri"),
        ("orden medica", "ordenes medicas", "formula medica", "prescripcion", "se ordena"),
    ),
    (("autoriz",), ("autorizacion", "autorizado", "numero de autorizacion")),
    (
        ("anestes",),
        ("anestesia", "anestesiologo", "record de anestesia", "registro de anestesia"),
    ),
    (
        ("medicament", "farmac", "dosis", "kardex", "administr"),
        ("medicamento", "kardex", "administracion de medicamentos", "dosis"),
    ),
    (("consentim",), ("consentimiento informado",)),
    (("diagnost",), ("diagnostico", "impresion diagnostica")),
    (("laborat", "examen", "resultad"), ("laboratorio", "resultado", "examen")),
    (
        ("radiograf", "tomograf", "ecograf", "resonanc", "imagen", "rx"),
        ("radiografia", "tomografia", "ecografia", "resonancia", "imagenes diagnosticas"),
    ),
    (
        ("hospitaliz", "estancia", "uci", "cama"),
        ("hospitalizacion", "estancia", "uci", "cuidado intensivo"),
    ),
    (("material", "insumo", "sutura", "dren"), ("material", "insumo", "sutura", "dren")),
    (
        ("valorac", "interconsult", "consulta"),
        ("valoracion", "interconsulta", "consulta"),
    ),
)

# P-86 (G-73, 09-12-2026): lo mismo dicho con otras palabras. Yesid: «R: de
# acuerdo con las 54»; lo propuesto era «una lista corta de sinónimos médicos,
# a la vista en el código». Con ella, «¿Dónde se aplicó la vacuna
# antitetánica?» encuentra la página que dice «toxoide tetánico». Va aparte de
# la lista de arriba (que nombra las partes de la historia) para que se vea qué
# se agregó y por qué. Mismo formato: lo que dispara se compara con el
# comienzo de cada palabra de la pregunta, y lo que se busca, con el comienzo
# de cada palabra de la página.
# Lo que no esté aquí lo sigue cubriendo el aviso de las páginas «sin ver»: si
# la IA no las vio, la respuesta no puede ser «No aparece». Una sigla de dos
# letras («Td») no entra: atraparía cualquier palabra que empiece igual.
_SINONIMOS_MEDICOS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    # La vacuna antitetánica es el toxoide tetánico.
    (
        ("antitetan", "tetan", "toxoid"),
        ("toxoide tetanico", "toxoide", "antitetanic", "tetan"),
    ),
    # En enfermería y en el carné la vacuna se anota también como «biológico».
    (("vacun", "inmuniz"), ("vacun", "inmunizacion", "biologico")),
    (
        ("transfus", "transfund", "hemoderiv", "hemocomponent"),
        (
            "transfusion",
            "transfund",
            "hemoderivado",
            "hemocomponente",
            "globulos rojos empaquetados",
            "plasma fresco",
            "crioprecipitado",
        ),
    ),
    (("oxigen",), ("oxigeno", "oxigenoterapia", "o2", "canula nasal", "venturi")),
    (("electrocardiog", "ekg", "ecg"), ("electrocardiograma", "ekg", "ecg")),
    # En Colombia la tomografía se llama también escanografía.
    (("tomograf", "escanograf"), ("tomografia", "escanografia")),
    (
        ("glucometr", "glucemi", "glicemi"),
        ("glucometria", "glucemia", "glicemia", "glucosa capilar"),
    ),
    (
        ("nebuliz", "micronebuliz", "inhaloterap"),
        ("nebulizacion", "micronebulizacion", "inhaloterapia", "terapia respiratoria"),
    ),
    # «intuba» atrapa intubación, intubado e intubaron.
    (
        ("intuba", "orotraque", "endotraque", "ventilador"),
        ("intuba", "orotraqueal", "endotraqueal", "ventilacion mecanica", "ventilador"),
    ),
    (
        ("dialisis", "hemodial", "dializ"),
        ("hemodialisis", "dialisis", "terapia de reemplazo renal"),
    ),
    (("hemogram", "hematic"), ("hemograma", "cuadro hematico")),
    (("uroanal", "orina"), ("uroanalisis", "parcial de orina")),
)


def _raiz(palabra: str) -> str:
    """«quirurgico» → «quirurgic»: así atrapa también «quirúrgica»."""
    return palabra if len(palabra) <= 5 else palabra[:-1]


def terminos_de_la_pregunta(pregunta: str) -> list[tuple[str, float]]:
    """Lo que se busca en las páginas, con su peso.

    Las palabras de la pregunta pesan 2 (los números, como un CUPS, 3); los
    sinónimos útiles pesan 1, y 3 si son un título de varias palabras
    («descripción quirúrgica»), que es una señal más fuerte.
    """
    palabras_pregunta = re.findall(r"[a-z0-9]+", normalizar(pregunta))
    terminos: dict[str, float] = {}
    for p in palabras_pregunta:
        if p in _VACIAS:
            continue
        if p.isdigit():
            if len(p) >= 4:
                terminos[p] = max(terminos.get(p, 0), 3.0)
            continue
        if len(p) >= 3:
            r = _raiz(p)
            terminos[r] = max(terminos.get(r, 0), 2.0)
    for disparadores, buscados in _SINONIMOS + _SINONIMOS_MEDICOS:
        if any(p.startswith(d) for p in palabras_pregunta for d in disparadores):
            for b in buscados:
                peso = 3.0 if " " in b else 1.0
                terminos[b] = max(terminos.get(b, 0), peso)
    return sorted(terminos.items(), key=lambda t: (-t[1], t[0]))


def _donde(plana: str, termino: str) -> int:
    """Dónde sale el término al comienzo de una palabra (en un texto ya sin
    tildes y en minúsculas), o -1. «alta» no cuenta dentro de «altamente» ni
    «uci» dentro de «lucia».

    Con `str.find` y el borde mirado a mano, no con una expresión regular: la
    búsqueda hacia atrás de la expresión no deja buscar rápido, y con 2.000
    páginas eran 3,9 s contra 0,05 s (medido el 19-10-2026).
    """
    i = plana.find(termino)
    while i >= 0:
        if i == 0 or not plana[i - 1].isalnum():
            return i
        i = plana.find(termino, i + 1)
    return -1


def rotulo(archivo: str, pagina: int) -> str:
    return f"=== ARCHIVO {archivo} — PÁG {pagina} ==="


def _pedazo(
    texto: str, terminos: list[tuple[str, float]], tope: int = TOPE_POR_PAGINA
) -> tuple[str, bool]:
    """Lo que va de la página a la IA, y si se recortó.

    Si la página cabe, va entera. Si no, va el pedazo que arranca un poco
    antes de la primera vez que sale el término que más pesa (el título
    «DESCRIPCIÓN QUIRÚRGICA» y lo que le sigue), con bordes de renglón. Antes
    iban siempre los primeros 5.000 caracteres: la página se escogía por algo
    que estaba más abajo y la IA nunca lo veía.
    """
    if len(texto) <= tope:
        return texto.strip(), False
    # Las posiciones se buscan en el texto en minúsculas y sin tildes, que
    # mide casi lo mismo que el original: alcanza para ubicar el pedazo.
    bajo = _sin_tildes(texto)
    ancla, ancla_fin, mejor = 0, 0, 0.0
    for termino, peso in terminos:
        if peso < mejor:
            continue
        i = _donde(bajo, termino)
        if i >= 0 and (peso > mejor or i < ancla):
            ancla, ancla_fin, mejor = i, i + len(termino), peso
    ancla = min(ancla, len(texto))
    ancla_fin = min(max(ancla_fin, ancla), len(texto))
    inicio = max(0, ancla - tope // 5)
    fin = min(len(texto), inicio + tope)
    inicio = max(0, fin - tope)
    if inicio > 0:
        salto = texto.find("\n", inicio, ancla)
        if salto < 0:
            salto = texto.find(" ", inicio, ancla)
        inicio = salto + 1 if salto >= 0 else ancla
    if fin < len(texto):
        desde = max(ancla_fin, inicio)
        salto = texto.rfind("\n", desde, fin)
        if salto < 0:
            salto = texto.rfind(" ", desde, fin)
        fin = salto if salto > 0 else fin
    return texto[inicio:fin].strip(), True


@dataclass
class Seleccion:
    # (documento, página base 0) que se le muestran a la IA, en orden.
    elegidas: list[tuple[int, int]] = field(default_factory=list)
    hubo_aciertos: bool = False
    # Páginas con texto que podían tenerlo y no se le mostraron a la IA: las
    # que nombran lo preguntado y no cupieron o, si ninguna lo nombra, todas
    # las que no alcanzaron a entrar.
    por_fuera: list[tuple[int, int]] = field(default_factory=list)
    # Lo que va de cada página elegida (entera o el pedazo).
    pedazos: dict[tuple[int, int], str] = field(default_factory=dict)
    # Las elegidas de las que solo fue un pedazo.
    recortadas: list[tuple[int, int]] = field(default_factory=list)
    # Páginas con texto que NO nombran lo preguntado y que la IA no vio: lo
    # pueden decir con otras palabras que `_SINONIMOS_MEDICOS` no tiene (P-86). Si
    # quedan, la respuesta no puede ser «No aparece».
    sin_ver: list[tuple[int, int]] = field(default_factory=list)


def escoger_paginas(
    documentos: list[Documento], pregunta: str, tope: int = TOPE_TEXTO
) -> Seleccion:
    """Las páginas que se le muestran a la IA, en el orden de los documentos.

    Primero entran las páginas que nombran lo preguntado, de la de más
    puntaje a la de menos; después la vecina de cada una (la nota operatoria
    suele seguir en la página siguiente); y lo que sobre del cupo se llena
    con las demás páginas ENTERAS, por turnos (la primera de cada archivo,
    luego la segunda…): pueden decirlo con otras palabras (revisión del
    19-10, hallazgo 20). Si ninguna página nombra nada, entran las primeras
    de cada archivo, por turnos, hasta el tope.

    Un término que sale en más de la mitad de las páginas («fecha»,
    «aplicado» en un kárdex) pesa la décima parte: no distingue una página de
    otra, y con todas empatadas ganaban siempre las primeras.

    Es trabajo pesado con un PDF grande: se llama en un hilo aparte.
    """
    terminos = terminos_de_la_pregunta(pregunta)
    con_texto = [
        (di, pi)
        for di, doc in enumerate(documentos)
        for pi in range(len(doc.paginas))
        if doc.con_texto(pi)
    ]
    presentes: dict[tuple[int, int], list[int]] = {}
    cuenta = [0] * len(terminos)
    for di, pi in con_texto:
        plana = documentos[di].planas[pi]
        idx = [k for k, (t, _) in enumerate(terminos) if _donde(plana, t) >= 0]
        presentes[(di, pi)] = idx
        for k in idx:
            cuenta[k] += 1
    n = len(con_texto)
    pesos = [
        peso * (FACTOR_TERMINO_COMUN if cuenta[k] * 2 > n else 1.0)
        for k, (_, peso) in enumerate(terminos)
    ]
    pesados = [(t, pesos[k]) for k, (t, _) in enumerate(terminos)]
    candidatas = sorted(
        ((sum(pesos[k] for k in idx), di, pi) for (di, pi), idx in presentes.items() if idx),
        key=lambda c: (-c[0], c[1], c[2]),
    )

    sel = Seleccion(hubo_aciertos=bool(candidatas))
    elegidas: set[tuple[int, int]] = set()
    recortadas: set[tuple[int, int]] = set()
    cuerpos: dict[tuple[int, int], tuple[str, bool]] = {}
    usado = 0

    def entra(di: int, pi: int, solo_entera: bool = False) -> None:
        nonlocal usado
        doc = documentos[di]
        if (di, pi) in elegidas or not (0 <= pi < len(doc.paginas)) or not doc.con_texto(pi):
            return
        fijo = len(rotulo(doc.archivo, pi + 1)) + 3
        # Si no cabe ni el pedazo más corto posible, ni se calcula: una página
        # corta va entera y el pedazo de una larga nunca baja de 3/5 del tope.
        # En el relleno (`solo_entera`) la larga también va entera, si cabe en
        # lo que queda del cupo: se quedaba sin ver aunque sobrara casi todo
        # (revisión c del 19-10, hallazgo 13).
        larga = len(doc.paginas[pi]) > TOPE_POR_PAGINA
        if not larga or solo_entera:
            minimo = len(doc.paginas[pi].strip())
        else:
            minimo = (TOPE_POR_PAGINA * 3) // 5
        if usado + fijo + minimo > tope:
            return
        if larga and solo_entera:
            pedazo, recortada = doc.paginas[pi].strip(), False
        else:
            if (di, pi) not in cuerpos:
                pedazo, recortada = _pedazo(doc.paginas[pi], pesados)
                if recortada:
                    pedazo = f"{NOTA_PEDAZO}\n{pedazo}"
                cuerpos[(di, pi)] = (pedazo, recortada)
            pedazo, recortada = cuerpos[(di, pi)]
        largo = fijo + len(pedazo)
        if usado + largo > tope:
            return
        elegidas.add((di, pi))
        sel.pedazos[(di, pi)] = pedazo
        if recortada:
            recortadas.add((di, pi))
        usado += largo

    for _, di, pi in candidatas:
        entra(di, pi)
    for _, di, pi in candidatas:
        entra(di, pi - 1)
        entra(di, pi + 1)

    # Por turnos: la primera de cada archivo, luego la segunda… Con
    # candidatas, solo páginas enteras: de una que no nombra lo preguntado no
    # hay «pedazo donde se nombra».
    mayor = max((len(d.paginas) for d in documentos), default=0)
    for pi in range(mayor):
        for di in range(len(documentos)):
            entra(di, pi, solo_entera=bool(candidatas))

    if candidatas:
        nombran = {(di, pi) for _, di, pi in candidatas}
        sel.por_fuera = sorted(p for p in nombran if p not in elegidas)
        sel.sin_ver = [p for p in con_texto if p not in elegidas and p not in nombran]
    else:
        sel.por_fuera = [p for p in con_texto if p not in elegidas]
    sel.elegidas = sorted(elegidas)
    sel.recortadas = sorted(recortadas)
    return sel


def armar_texto(
    documentos: list[Documento], seleccion: Union[Seleccion, list[tuple[int, int]]]
) -> str:
    if isinstance(seleccion, Seleccion):
        elegidas, pedazos = seleccion.elegidas, seleccion.pedazos
    else:
        elegidas, pedazos = seleccion, {}
    partes = []
    for di, pi in elegidas:
        doc = documentos[di]
        cuerpo = pedazos.get((di, pi))
        if cuerpo is None:
            cuerpo = doc.paginas[pi][:TOPE_POR_PAGINA].strip()
        partes.append(f"{rotulo(doc.archivo, pi + 1)}\n{cuerpo}")
    return "\n\n".join(partes)


# ── 3. La pregunta a la IA ───────────────────────────────────────────────────


def _cuerpo(modelo: str, user: str) -> dict[str, Any]:
    cuerpo: dict[str, Any] = {
        "model": modelo,
        "temperature": 0.0,
        "max_tokens": TOPE_RESPUESTA,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if "gpt-oss" in modelo:
        # Razonador: que piense poco y no devuelva el razonamiento, para que
        # no se gaste la respuesta pensando (como en mapa_con_groq y en la
        # pre-auditoría).
        cuerpo["reasoning_effort"] = "low"
        cuerpo["include_reasoning"] = False
    return cuerpo


async def preguntar_a_la_ia(user: str, fin: float) -> dict[str, Any]:
    """Una pregunta a Groq, recorriendo la cadena de modelos.

    Ante un 429 (cupo del minuto) pasa al siguiente modelo, que tiene su
    propio cupo. Devuelve {"datos": dict, "modelo": str} o {"motivo": str}.
    `fin` es el reloj (time.monotonic) que no se puede pasar. Si ni siquiera
    alcanzó a preguntar, el motivo es «sin_tiempo», no «tiempo»: la IA no
    tuvo la culpa.
    """
    from app.core.config import get_settings
    from app.services import modelos_groq
    from app.services.preauditoria_cruce_clinico import _json_del_modelo

    ajustes = get_settings()
    clave = os.getenv("GROQ_API_KEY", "") or (ajustes.groq_api_key or "")
    if not clave:
        return {"motivo": "sin_clave"}
    modelos = modelos_groq.cadena(
        (
            ajustes.groq_model,
            ajustes.groq_model_fallback_1,
            ajustes.groq_model_fallback_2,
            getattr(ajustes, "groq_model_fallback_3", ""),
        )
    )
    motivo = "sin_modelo"
    intentos = 0
    for modelo in modelos:
        restante = fin - time.monotonic()
        if restante < MINIMO_PARA_PREGUNTAR_S:
            motivo = "sin_tiempo" if intentos == 0 else motivo
            break
        intentos += 1
        lectura = max(5.0, min(espera_maxima(75.0), restante - 2.0))
        timeout = httpx.Timeout(connect=min(10.0, lectura), read=lectura, write=20.0, pool=5.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as cliente:
                resp = await asyncio.wait_for(
                    cliente.post(
                        URL_GROQ,
                        headers={
                            "Authorization": f"Bearer {clave}",
                            "Content-Type": "application/json",
                        },
                        json=_cuerpo(modelo, user),
                    ),
                    timeout=lectura + 1.0,
                )
        except (httpx.TimeoutException, asyncio.TimeoutError):
            motivo = "tiempo"
            logger.warning("[CONSULTA-SOPORTES] La IA no contestó a tiempo; se prueba el siguiente")
            continue
        except Exception as e:  # noqa: BLE001 — sin red se dice, no se revienta
            motivo = "red"
            logger.warning(f"[CONSULTA-SOPORTES] Sin conexión con la IA: {type(e).__name__}")
            continue
        if resp.status_code == 429:
            motivo = "cupo"
            logger.warning("[CONSULTA-SOPORTES] HTTP 429 (cupo del minuto): siguiente modelo")
            continue
        if resp.status_code in (401, 403):
            motivo = "clave"
            logger.warning(f"[CONSULTA-SOPORTES] HTTP {resp.status_code}: clave rechazada")
            break
        if resp.status_code != 200:
            # El 400 «json_validate_failed» es un JSON roto: otro modelo puede
            # contestarlo bien.
            motivo = "respuesta_rota" if resp.status_code == 400 else f"http_{resp.status_code}"
            logger.warning(f"[CONSULTA-SOPORTES] HTTP {resp.status_code}: siguiente modelo")
            continue
        try:
            contenido = resp.json()["choices"][0]["message"].get("content") or ""
        except Exception:  # noqa: BLE001
            contenido = ""
        datos = _json_del_modelo(contenido)
        if not isinstance(datos, dict) or not ({"encontrado", "hallazgos"} & set(datos)):
            motivo = "respuesta_rota"
            logger.warning("[CONSULTA-SOPORTES] Respuesta vacía o sin el JSON pedido")
            continue
        return {"datos": datos, "modelo": modelo}
    return {"motivo": motivo}


# ── 4. Comprobar cada hallazgo contra su página ─────────────────────────────

_COMILLAS = " \t\"'«»“”‘’`"

# Lo que, dicho en la cita o junto a ella, puede querer decir lo contrario de
# lo que se preguntó: que no se hizo, que solo se pidió, se ordenó o se
# autorizó («autorizo… para que me realice»), que quedó programado o
# pendiente. Con eso el hallazgo no se da por comprobado.
_DUDA_EXACTAS = frozenset(
    "no ni nunca jamas sin niega niegan nego "
    # Lo que se hará o se pide que se haga, no lo que se hizo.
    "realice realicen realizara realizaran realizaria practique practiquen efectue "
    "efectuen".split()
)
_DUDA_RAICES = (
    "descart",
    "solicit",
    "program",
    "reprogram",
    "pendient",
    "suspend",
    "cancel",
    "aplaz",
    "ordena",
    "autoriz",
)
# «No. de autorización 778899» es un número de la EPS, no un permiso.
_NO_SON_DUDA = frozenset("autorizacion autorizaciones".split())
# Cuántas palabras después de la cita se miran (sin pasar el fin de la frase).
PALABRAS_DESPUES = 5
# El fin de una frase: «.», «,» o «;» seguidos de espacio («0.5 ML» no lo es).
_FIN_DE_FRASE = re.compile(r"[;!?]|[.,](?:\s|$)")
# Un renglón que empieza con el rótulo de un campo de OTRO tema
# («Complicaciones:», «Drenes:», «Cama No:») es otra frase, aunque el de
# arriba no termine en punto: en una descripción quirúrgica por campos, el
# «No» de «Complicaciones: No» tumbaba la cita (revisión c del 19-10, hallazgo
# 9). Vale abajo y arriba de la cita («Conversion: No» encima de la
# descripción; revisión d, hallazgo 7). Un renglón cualquiera no corta: en un
# texto en mayúsculas, «…DE URGENCIA\nNO REALIZADA» sigue siendo la misma
# frase. Y el rótulo de lo que pasó con el procedimiento tampoco: «Estado:
# CANCELADA», «Realizado: NO», «PLAN: NO se realiza» o «Nota: no se realiza»
# siguen poniendo en duda (revisión d, hallazgo 5). Por eso la lista de temas
# es cerrada: la primera palabra del rótulo empieza con una de estas raíces.
_ROTULO_DE_CAMPO = re.compile(r"(?:[^\W\d_]+\.?[ \t]+){0,2}[^\W\d_]+\.?[ \t]*:")
_ROTULOS_DE_OTRO_TEMA = (
    "complicac",
    "sangrad",
    "dren",
    "cama",
    "biops",
    "patolog",
    "muestra",
    "transfus",
    "conversi",
    "profilax",
    "antibiot",
    "alergi",
    "implant",
    "recuento",
    "hemoderiv",
    "diuresis",
    "liquido",
)
# «No.» y «Nº» son «número», no una negación; «No: 305» también.
_ABREVIA_NUMERO = (".", "º", "°")
_NO_DE_NUMERO = re.compile(r"[ \t]*:[ \t]*\d")
# Dentro de la cita «sin» no cuenta («sin complicaciones», «sin novedad»),
# salvo cuando lo que no se hizo es el procedimiento: «sin realizar», «sin
# practicarse», «sin haber realizado», «sin intervención» (revisión c del
# 19-10, hallazgo 11). Se mira la palabra que sigue y la otra.
_SIN_HACERLO = ("realiz", "practic", "efectu", "ejecut", "hac", "interven")
PALABRAS_TRAS_SIN = 2


class Casamiento(NamedTuple):
    inicio: int  # índice de la primera palabra en la página
    fin: int  # índice (exclusivo) de la última
    alerta: str  # la palabra de la página que la pone en duda, o «»


def _es_duda(texto_pagina: str, w: Palabra) -> bool:
    if w.texto == "no" and (
        texto_pagina[w.fin : w.fin + 1] in _ABREVIA_NUMERO
        or _NO_DE_NUMERO.match(texto_pagina, w.fin)
    ):
        return False
    if w.texto in _NO_SON_DUDA:
        return False
    return w.texto in _DUDA_EXACTAS or w.texto.startswith(_DUDA_RAICES)


def _rotulo_de_otro_tema(texto_pagina: str, w: Palabra) -> int:
    """Si con la palabra `w` empieza el rótulo de un campo de otro tema
    («Complicaciones:», «Cama No:»; ver _ROTULOS_DE_OTRO_TEMA), dónde
    terminan sus dos puntos; si no, -1."""
    if not w.texto.startswith(_ROTULOS_DE_OTRO_TEMA):
        return -1
    m = _ROTULO_DE_CAMPO.match(texto_pagina, w.inicio)
    return m.end() if m else -1


def _alerta(texto_pagina: str, ws: list[Palabra], i: int, fin: int) -> str:
    """La palabra que pone en duda la cita (de la palabra `i` a la `fin`, sin
    incluirla): una de las 3 de antes, cualquiera de la cita o una de las
    PALABRAS_DESPUES de después, sin pasar al otro lado de un punto o una
    coma. «» si no hay.

    Antes se miraban solo las 3 de antes y las 2 primeras de la cita: con
    «colecistectomía laparoscópica programada: NO REALIZADA, se cancela», o
    con el renglón entero «Paciente estable. NO se realiza…», la cita salía
    comprobada (revisión del 19-10, hallazgo 18). Dentro de la cita y después
    de ella, «sin» no cuenta, ni el «ni» que lo sigue: «se realiza … sin
    complicaciones ni sangrado» es lo normal de una nota operatoria. Sí
    cuenta «sin realizar…» (ver _SIN_HACERLO). Ni antes ni después de la
    cita se pasa a un renglón que empieza con el rótulo de un campo de otro
    tema (ver _ROTULOS_DE_OTRO_TEMA).
    """

    def corta(a: int, b: int) -> bool:
        return bool(_FIN_DE_FRASE.search(texto_pagina[ws[a].fin : ws[b].inicio]))

    def otro_renglon(a: int, b: int) -> bool:
        return "\n" in texto_pagina[ws[a].fin : ws[b].inicio]

    def rotulo_de_otro_campo(a: int, b: int) -> int:
        """Dónde terminan los dos puntos del rótulo de otro tema con que
        empieza el renglón de la palabra `b`, o -1."""
        if not otro_renglon(a, b):
            return -1
        return _rotulo_de_otro_tema(texto_pagina, ws[b])

    def renglon_de_otro_tema(k: int) -> bool:
        """Si el renglón de la palabra `k` empieza con el rótulo de otro
        tema."""
        while k > 0 and not otro_renglon(k - 1, k):
            k -= 1
        return _rotulo_de_otro_tema(texto_pagina, ws[k]) >= 0

    j = i
    while j > 0 and i - j < 3 and not corta(j - 1, j):
        if otro_renglon(j - 1, j) and renglon_de_otro_tema(j - 1):
            # «Conversion: No» encima de la descripción: el valor de otro
            # campo (revisión d del 19-10, hallazgo 7).
            break
        j -= 1
        if _es_duda(texto_pagina, ws[j]):
            return texto_pagina[ws[j].inicio : ws[j].fin]
    hasta = fin
    while hasta < len(ws) and hasta - fin < PALABRAS_DESPUES and not corta(hasta - 1, hasta):
        dos_puntos = rotulo_de_otro_campo(hasta - 1, hasta)
        if dos_puntos >= 0:
            # Las palabras del rótulo sí se miran; lo de después de los dos
            # puntos es el valor de otro campo.
            while hasta < len(ws) and ws[hasta].inicio < dos_puntos:
                hasta += 1
            break
        hasta += 1
    tras_sin = False
    for k in range(i, hasta):
        if k > i and corta(k - 1, k):
            tras_sin = False
        w = ws[k]
        if w.texto == "sin":
            for m in range(k + 1, min(len(ws), k + 1 + PALABRAS_TRAS_SIN)):
                if corta(m - 1, m):
                    break
                if ws[m].texto.startswith(_SIN_HACERLO):
                    return texto_pagina[w.inicio : ws[m].fin]
        if w.texto == "sin" or (w.texto == "ni" and tras_sin):
            tras_sin = True
            continue
        if _es_duda(texto_pagina, w):
            return texto_pagina[w.inicio : w.fin]
    return ""


def ubicar_cita(
    cita: str, texto_pagina: str, ws: Optional[list[Palabra]] = None
) -> Optional[Casamiento]:
    """Dónde está la cita en la página, palabra por palabra, o None.

    Sin mirar mayúsculas, tildes ni puntuación, pero con bordes de palabra.
    Si la IA cortó con «…», cada pedazo tiene que estar en orden y a menos de
    MAX_HUECO_CITA letras del anterior. Si la cita está más de una vez, se
    prefiere donde nada la pone en duda (ver `_alerta`).
    """
    c = unicodedata.normalize("NFKD", str(cita or "").strip(_COMILLAS))
    trozos = [[w.texto for w in palabras(t)] for t in re.split(r"(?:\.\s*){3,}", c)]
    trozos = [t for t in trozos if t]
    if not trozos:
        return None
    total = sum(len(t) for t in trozos)
    letras = sum(len(x) for t in trozos for x in t if not x.isdigit())
    if total < MIN_PALABRAS_CITA or letras < MIN_LETRAS_CITA:
        return None
    if len(trozos) > 1 and any(len(t) < 2 for t in trozos):
        return None
    ws = palabras(texto_pagina) if ws is None else ws
    primera: Optional[Casamiento] = None
    for i in _buscar_seguidas(trozos[0], ws):
        fin = i + len(trozos[0])
        cabe = True
        for t in trozos[1:]:
            j = next(_buscar_seguidas(t, ws, fin), None)
            if j is None or ws[j].inicio - ws[fin - 1].fin > MAX_HUECO_CITA:
                cabe = False
                break
            fin = j + len(t)
        if not cabe:
            continue
        # Toda la cita, también lo que la IA se saltó con «…».
        alerta = _alerta(texto_pagina, ws, i, fin)
        casamiento = Casamiento(i, fin, alerta)
        if not alerta:
            return casamiento
        primera = primera or casamiento
    return primera


def cita_en_pagina(cita: str, texto_pagina: str) -> bool:
    """True si la cita está escrita en la página (ver `ubicar_cita`)."""
    return ubicar_cita(cita, texto_pagina) is not None


# Lo más que se corre el borde del contexto para no partir una fecha, una
# hora o un código («12/07/2026», «08:40», «HUS0000538275»).
MAX_CORRIMIENTO = 30


def _sin_partir(texto: str, a: int, b: int, ini: int, fin: int) -> tuple[int, int]:
    """Corre los bordes del contexto para que no partan algo escrito de
    corrido («12/07/2026» son tres palabras: se mostraba «2026 Hora: 08:40…»,
    revisión del 19-10, hallazgo 22) ni una fecha en letras («12 de julio de
    2026»). Nunca más de MAX_CORRIMIENTO letras."""
    tope = max(0, a - MAX_CORRIMIENTO)
    while a > tope and not texto[a - 1].isspace():
        a -= 1
    tope = min(len(texto), b + MAX_CORRIMIENTO)
    while b < tope and not texto[b].isspace():
        b += 1
    for letras in _NUCLEO_FECHA_PAGINA[2:]:
        for m in letras.finditer(texto, max(0, a - MAX_CORRIMIENTO), min(ini, a + MAX_CORRIMIENTO)):
            if m.start() < a < m.end():
                a = m.start()
        for m in letras.finditer(texto, max(fin, b - MAX_CORRIMIENTO), b + MAX_CORRIMIENTO):
            if m.start() < b < m.end():
                b = m.end()
    return min(a, ini), max(b, fin)


def _con_contexto(texto: str, ws: list[Palabra], casamiento: Casamiento) -> tuple[str, str, str]:
    """(antes, la cita, después), copiados de la página, con bordes de palabra
    y sin partir una fecha, una hora o un código."""
    ini, fin = ws[casamiento.inicio].inicio, ws[casamiento.fin - 1].fin
    inicios = [w.inicio for w in ws]
    finales = [w.fin for w in ws]
    k = bisect.bisect_left(inicios, ini - LETRAS_DE_CONTEXTO)
    a = ws[k].inicio if k < casamiento.inicio else ini
    k2 = bisect.bisect_right(finales, fin + LETRAS_DE_CONTEXTO) - 1
    b = ws[k2].fin if k2 >= casamiento.fin else fin
    if a < ini or b > fin:
        a2, b2 = _sin_partir(texto, a, b, ini, fin)
        a = a2 if a < ini else a
        b = b2 if b > fin else b
    cita = _recorte(texto, ini, fin)
    if len(cita) > 400:
        cita = cita[:400].rsplit(" ", 1)[0] + " …"
    return _recorte(texto, a, ini), cita, _recorte(texto, fin, b)


_MESES = (
    "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|"
    "diciembre|ene|feb|mar|abr|may|jun|jul|ago|sept|sep|set|oct|nov|dic"
)
# Una fecha con día, mes y año: «12/07/2026», «2026-07-12», «12 de marzo de
# 2026» y, con el mes primero, «julio 12 de 2026» (revisión c del 19-10,
# hallazgo 12: la IA la copiaba así de la página y salía «sin comprobar»).
_NUCLEO_FECHA = (
    re.compile(r"(?<![0-9])(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4}|\d{2})(?![0-9])"),
    re.compile(r"(?<![0-9])(\d{4})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{1,2})(?![0-9])"),
    re.compile(
        rf"(?<![0-9])(\d{{1,2}})\s*(?:de\s+)?({_MESES})\b\.?\s*(?:de\s+|del\s+)?(\d{{4}})(?![0-9])"
    ),
    re.compile(
        rf"\b({_MESES})\b\.?\s*(\d{{1,2}})(?![0-9])\s*(?:de\s+|del\s+|,\s*)?(\d{{4}})(?![0-9])"
    ),
)
# Las mismas, para buscar en el texto de la página tal como está («JULIO»).
_NUCLEO_FECHA_PAGINA = tuple(re.compile(p.pattern, re.IGNORECASE) for p in _NUCLEO_FECHA)
_NUMERO_DEL_MES = {
    **{
        m: i
        for i, m in enumerate(
            "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre "
            "diciembre".split(),
            1,
        )
    },
    "setiembre": 9,
    **{m: i for i, m in enumerate("ene feb mar abr may jun jul ago sep oct nov dic".split(), 1)},
    "sept": 9,
    "set": 9,
}


def _fecha_valida(m: re.Match, cual: int) -> bool:
    if cual == 0:
        d, mes = int(m.group(1)), int(m.group(2))
        return 1 <= d <= 31 and 1 <= mes <= 31 and min(d, mes) <= 12
    if cual == 1:
        return 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31
    if cual == 3:
        return 1 <= int(m.group(2)) <= 31
    return 1 <= int(m.group(1)) <= 31


def _valor_de_fecha(m: re.Match, cual: int) -> Optional[tuple[int, int, int]]:
    """(día, mes, año) de una fecha hallada, o None. «12/07/2026» es día 12
    de julio (así se escribe en Colombia); si el segundo número pasa de 12,
    es mes/día. El año de dos cifras es del 2000."""
    try:
        if cual == 0:
            d, mes, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if mes > 12:
                d, mes = mes, d
        elif cual == 1:
            a, mes, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        elif cual == 3:
            d, a = int(m.group(2)), int(m.group(3))
            mes = _NUMERO_DEL_MES.get(_sin_tildes(m.group(1)), 0)
        else:
            d, a = int(m.group(1)), int(m.group(3))
            mes = _NUMERO_DEL_MES.get(_sin_tildes(m.group(2)), 0)
    except (TypeError, ValueError):
        return None
    a = a + 2000 if a < 100 else a
    return (d, mes, a) if 1 <= d <= 31 and 1 <= mes <= 12 else None


def ubicar_fecha(fecha: str, texto_pagina: str, ws: Optional[list[Palabra]] = None) -> str:
    """La fecha tal como está escrita en la página, o «».

    Tiene que traer día, mes y año, y estar en la página con bordes de
    palabra: «1/03/2026» no vale con «11/03/2026» escrito, ni «2026» solo.
    Si la IA le pegó la hora y en la página no van juntas, vale la fecha sola.
    Si la IA la escribió de otra forma («12 de julio de 2026», «2026-07-12»)
    y la página trae ese mismo día, mes y año, vale, y se devuelve como la
    escribe la página (revisión del 19-10, hallazgo 22): lo que se muestra
    sigue siendo lo que está en el papel.
    """
    f = _sin_tildes(str(fecha or "").strip(_COMILLAS))
    nucleo, valor = "", None
    for cual, patron in enumerate(_NUCLEO_FECHA):
        m = patron.search(f)
        if m and _fecha_valida(m, cual):
            nucleo, valor = m.group(0), _valor_de_fecha(m, cual)
            break
    if not nucleo:
        return ""
    ws = palabras(texto_pagina) if ws is None else ws
    for candidata in (f, nucleo):
        buscadas = [w.texto for w in palabras(candidata)]
        for i in _buscar_seguidas(buscadas, ws):
            j = i + len(buscadas)
            if all(ws[k + 1].inicio - ws[k].fin <= 3 for k in range(i, j - 1)):
                return _recorte(texto_pagina, ws[i].inicio, ws[j - 1].fin)
    if valor is None:
        return ""
    hallada: Optional[re.Match] = None
    for cual, patron in enumerate(_NUCLEO_FECHA_PAGINA):
        for m in patron.finditer(texto_pagina or ""):
            if _valor_de_fecha(m, cual) == valor and (
                hallada is None or m.start() < hallada.start()
            ):
                hallada = m
    return _recorte(texto_pagina, hallada.start(), hallada.end()) if hallada else ""


def fecha_en_pagina(fecha: str, texto_pagina: str) -> bool:
    return bool(ubicar_fecha(fecha, texto_pagina))


_TITULOS = frozenset("dr dra doctor doctora md".split())
_MARCAS_PROFESIONAL = frozenset(
    "dr dra doctor doctora medico medica cirujano cirujana especialista profesional firma "
    "firmado firmada".split()
)
_ROTULOS_PACIENTE = frozenset(
    "paciente usuario usuaria afiliado afiliada acompanante acudiente".split()
)


def ubicar_medico(medico: str, texto_pagina: str, ws: Optional[list[Palabra]] = None) -> str:
    """El nombre del médico tal como está en la página, o «».

    Tiene que ser de al menos dos palabras, estar en la página con bordes de
    palabra («Rios» no vale dentro de «Barrios») y tener a menos de
    CERCA_DEL_MEDICO letras una marca de profesional (Dr., médico, cirujano,
    especialista, profesional, firma, registro médico). Un nombre rotulado
    como del paciente no es el del médico.
    """
    nombre = [w.texto for w in palabras(str(medico or ""))]
    while nombre and nombre[0] in _TITULOS | {"medico", "medica"}:
        nombre.pop(0)
    if sum(1 for t in nombre if len(t) >= 2 and t.isalpha()) < 2:
        return ""
    ws = palabras(texto_pagina) if ws is None else ws
    for i in _buscar_seguidas(nombre, ws):
        j = i + len(nombre)
        ini, fin = ws[i].inicio, ws[j - 1].fin
        antes = {w.texto for w in ws[max(0, i - 3) : i] if ini - w.fin <= 40}
        if antes & _ROTULOS_PACIENTE:
            continue
        cerca = {
            w.texto
            for w in ws[max(0, i - 20) : j + 20]
            if ini - CERCA_DEL_MEDICO <= w.fin <= ini or fin <= w.inicio <= fin + CERCA_DEL_MEDICO
        }
        if not cerca & _MARCAS_PROFESIONAL:
            continue
        if i > 0 and ws[i - 1].texto in _TITULOS and ini - ws[i - 1].fin <= 3:
            ini = ws[i - 1].inicio
        return _recorte(texto_pagina, ini, fin)
    return ""


# El folio como rótulo de la página: «Folio 59», «FOLIO No. 12», «Fl. 12».
_FOLIO_ROTULO = re.compile(
    r"(?<![a-z0-9])(?:folio|fl)\s*[.:]?\s*(?:no?\s*[.:]?\s*)?(\d{1,4})(?![0-9])"
)
# Lo que delante lo vuelve una referencia a otro folio: «ver el folio 12».
_REFERENCIA = re.compile(r"(?:^|\s)(?:ver|vease|en|el|la|del|al|de|segun|y|o|a|hasta)$")


def folio_impreso(texto_pagina: str) -> Optional[int]:
    """El folio impreso como rótulo de la página, si hay UNO solo.

    Solo cuenta en el encabezado o en el pie (los 3 primeros o los 3 últimos
    renglones con texto), al comienzo del renglón o al final de él. No cuenta
    «ver el folio 12» (otro folio), «Folio 3 de 15» (la numeración del
    documento) ni «FL 500 cc» (otra cosa). La abreviatura «Fl.» solo vale si
    el número cierra el renglón: «FL 500 cc lactato…» al comienzo de un
    renglón del kárdex es un frasco de líquidos (revisión del 19-10, hallazgo
    23). Sin eso, la ubicación es la página del archivo: decirle a la EPS un
    folio que no es, es peor que no decirlo.
    """
    renglones = [r for r in (normalizar(x) for x in (texto_pagina or "").splitlines()) if r]
    indices = sorted(
        set(range(min(3, len(renglones)))) | set(range(max(0, len(renglones) - 3), len(renglones)))
    )
    hallados: set[int] = set()
    for k in indices:
        r = renglones[k]
        for m in _FOLIO_ROTULO.finditer(r):
            antes, despues = r[: m.start()].strip(), r[m.end() :].strip()
            if re.match(r"(?:de|/)\s*\d", despues) or _REFERENCIA.search(antes):
                continue
            al_comienzo = not antes or antes[-1] in "-|.:"
            al_final = not re.sub(r"[\W_]", "", despues)
            if m.group(0).startswith("fl") and not al_final:
                continue
            if al_comienzo or al_final:
                hallados.add(int(m.group(1)))
    return hallados.pop() if len(hallados) == 1 else None


def ubicacion(pagina: int, folio: Optional[int]) -> str:
    texto = f"pág. {pagina} del archivo"
    return texto + (f" · folio impreso {folio}" if folio else "")


def _documentos_de(nombre: str, documentos: list[Documento]) -> list[Documento]:
    """Los documentos que puede estar nombrando la IA: el del rótulo exacto o,
    si no, los que se llaman igual sin mirar tildes, mayúsculas ni carpeta
    (pueden ser varios si dos archivos distintos se llaman igual)."""
    nombre = str(nombre or "").strip().strip(_COMILLAS)

    def _clave(n: str) -> str:
        return normalizar(os.path.basename(n.replace("\\", "/")))

    exactos = [d for d in documentos if d.archivo == nombre]
    ya = {id(d) for d in exactos}
    clave = _clave(nombre)
    parecidos = [
        d
        for d in documentos
        if id(d) not in ya and clave and clave in (_clave(d.archivo), _clave(d.nombre_archivo))
    ]
    return exactos + parecidos


def _numero_de_pagina(valor: Any) -> int:
    """6, «6», «PÁG 6», 6.0 → 6. Sin número, 0."""
    if isinstance(valor, bool):
        return 0
    m = re.search(r"\d+", str(valor if valor is not None else ""))
    return int(m.group(0)) if m else 0


# Lo que escribe la IA cuando no tiene el dato: no es un dato que dio.
_NADA_DE_DATO = frozenset(
    "no na n a sin dato datos registra registrado aparece consigna reporta especifica "
    "especificado ninguno ninguna desconocido "
    # «No se menciona», «No consta en la página», «No se encuentra»,
    # «Información no disponible» (revisión c del 19-10, hallazgo 12).
    "se menciona consta encuentra indica disponible informacion en la pagina".split()
)


def _la_ia_lo_dio(valor: Any, es_fecha: bool) -> bool:
    """Si la IA dio una fecha (algo con números) o un nombre (alguna palabra
    que no sea «no registra», «N/A», «sin dato»…). Sirve para decirle al
    gestor si el dato no se pudo comprobar en la página o si la IA no lo dio,
    en vez de «no aparece en esa página», que el motor no puede saber."""
    texto = str(valor or "")
    if es_fecha:
        return any(c.isdigit() for c in texto)
    return any(w.texto not in _NADA_DE_DATO for w in palabras(texto) if w.texto.isalpha())


def _es_verdad(valor: Any) -> bool:
    if isinstance(valor, bool):
        return valor
    return str(valor or "").strip().lower() in {"true", "si", "sí", "1", "yes"}


@dataclass
class Comprobacion:
    # Comprobados: la cita está en la página y nada en ella ni junto a ella la
    # contradice.
    hallazgos: list[dict] = field(default_factory=list)
    # La cita está en la página, pero en ella o junto a ella dice «no», «se
    # solicita», «programada»…
    para_revisar: list[dict] = field(default_factory=list)
    # Lo que dijo la IA y no se encontró escrito en la página que nombró.
    sin_comprobar: list[dict] = field(default_factory=list)


_MOTIVO_SIN_ARCHIVO = "el archivo que nombró no está entre los que se leyeron"
_MOTIVO_SIN_PAGINA = "esa página no existe en el archivo o no se leyó"
_MOTIVO_NO_VIO = "la inteligencia artificial no vio esa página"
_MOTIVO_CITA = "lo que copió no está escrito así en esa página"
_MOTIVO_CORTA = "lo que copió es muy corto para probar algo"


def comprobar_hallazgos(
    crudos: Any,
    documentos: list[Documento],
    mostradas: Optional[set[tuple[str, int]]] = None,
) -> Comprobacion:
    """Cada hallazgo de la IA, comprobado contra la página que nombra.

    Tiene que nombrar un archivo y una página que se le mostraron a la IA, y
    su cita tiene que estar escrita en ESA página. Lo que se muestra (cita,
    contexto, fecha y médico) sale de la página, no de lo que escribió la IA.
    Nada se completa ni se corrige con lo que diga otra página.
    """
    comp = Comprobacion()
    if isinstance(crudos, dict):
        crudos = [crudos]
    if not isinstance(crudos, list):
        return comp
    palabras_de: dict[tuple[str, int], list[Palabra]] = {}
    vistos: set[tuple[str, int, int]] = set()
    for h in crudos[: MAX_HALLAZGOS * 2]:
        if not isinstance(h, dict):
            comp.sin_comprobar.append(
                {
                    "archivo": "",
                    "pagina": 0,
                    "cita": str(h)[:300],
                    "motivo": "la inteligencia artificial no dijo en qué archivo ni en qué página",
                }
            )
            continue
        nombre_ia = str(h.get("archivo") or "").strip()
        pagina = _numero_de_pagina(h.get("pagina"))
        cita_ia = str(h.get("cita") or "").strip().strip(_COMILLAS)
        candidatos = _documentos_de(nombre_ia, documentos)
        motivo = _MOTIVO_SIN_ARCHIVO
        dado: Optional[tuple[Documento, list[Palabra], Casamiento]] = None
        for doc in candidatos:
            if not (1 <= pagina <= len(doc.paginas)):
                motivo = _MOTIVO_SIN_PAGINA
                continue
            if mostradas is not None and (doc.archivo, pagina) not in mostradas:
                motivo = _MOTIVO_NO_VIO
                continue
            clave = (doc.archivo, pagina)
            if clave not in palabras_de:
                palabras_de[clave] = palabras(doc.paginas[pagina - 1])
            ws = palabras_de[clave]
            casamiento = ubicar_cita(cita_ia, doc.paginas[pagina - 1], ws)
            if casamiento is None:
                corta = len(palabras(cita_ia)) < MIN_PALABRAS_CITA
                motivo = _MOTIVO_CORTA if corta else _MOTIVO_CITA
                continue
            dado = (doc, ws, casamiento)
            break
        if dado is None:
            comp.sin_comprobar.append(
                {
                    "archivo": (candidatos[0].archivo if candidatos else nombre_ia)[:200],
                    "pagina": pagina,
                    "cita": cita_ia[:300],
                    "motivo": motivo,
                }
            )
            continue
        doc, ws, casamiento = dado
        if (doc.archivo, pagina, casamiento.inicio) in vistos:
            continue
        vistos.add((doc.archivo, pagina, casamiento.inicio))
        texto = doc.paginas[pagina - 1]
        antes, cita, despues = _con_contexto(texto, ws, casamiento)
        folio = folio_impreso(texto)
        fecha = ubicar_fecha(str(h.get("fecha") or ""), texto, ws)[:80]
        medico = ubicar_medico(str(h.get("medico") or ""), texto, ws)[:120]
        item = {
            "archivo": doc.archivo,
            "nombre_archivo": doc.nombre_archivo,
            "posicion_subido": doc.posicion_subido,
            "pagina": pagina,
            "folio": folio,
            "ubicacion": ubicacion(pagina, folio),
            "fecha": fecha,
            "medico": medico,
            # La IA dio uno y no está escrito así en esa página (no se muestra
            # lo que dijo: puede venir de otra página o estar inventado).
            "fecha_sin_comprobar": not fecha and _la_ia_lo_dio(h.get("fecha"), True),
            "medico_sin_comprobar": not medico and _la_ia_lo_dio(h.get("medico"), False),
            "cita": cita,
            "contexto_antes": antes,
            "contexto_despues": despues,
            "origen": doc.origen,
            "motivo": "",
        }
        if casamiento.alerta:
            item["motivo"] = (
                f"La página dice «{casamiento.alerta}» en la cita o junto a ella: puede querer "
                "decir lo contrario de lo que preguntó (que no se hizo, que solo se pidió, se "
                "ordenó o se autorizó, o que quedó programado o pendiente). Léala con el "
                "contexto antes de usarla."
            )
            comp.para_revisar.append(item)
        else:
            comp.hallazgos.append(item)
        if len(comp.hallazgos) + len(comp.para_revisar) >= MAX_HALLAZGOS:
            break
    return comp


# ── Lo que se le dice al gestor ─────────────────────────────────────────────


def _rangos(nums: list[int], maximo: int = 8) -> str:
    """[3, 4, 5, 9, 12] → «3 a 5, 9 y 12»."""
    n = sorted(set(nums))
    grupos: list[str] = []
    i = 0
    while i < len(n):
        j = i
        while j + 1 < len(n) and n[j + 1] == n[j] + 1:
            j += 1
        if j - i >= 2:
            grupos.append(f"{_miles(n[i])} a {_miles(n[j])}")
        else:
            grupos.extend(_miles(x) for x in n[i : j + 1])
        i = j + 1
    if len(grupos) > maximo:
        return ", ".join(grupos[:maximo]) + " y otras"
    if len(grupos) == 1:
        return grupos[0]
    return ", ".join(grupos[:-1]) + " y " + grupos[-1]


def _por_archivo(documentos: list[Documento], pares: list[tuple[int, int]]) -> list[dict]:
    grupos: dict[int, list[int]] = {}
    for di, pi in pares:
        grupos.setdefault(di, []).append(pi + 1)
    return [
        {"archivo": documentos[di].archivo, "paginas": sorted(ps)}
        for di, ps in sorted(grupos.items())
    ]


def _cuales(grupos: list[dict]) -> str:
    """«KARDEX.pdf», págs. 7 a 30; «HC.pdf», pág. 2."""
    partes = []
    for g in grupos:
        ps = g["paginas"]
        partes.append(f"«{g['archivo']}», {'pág.' if len(ps) == 1 else 'págs.'} {_rangos(ps)}")
    return "; ".join(partes)


def _paginas(n: int) -> str:
    return f"{_miles(n)} página{'s' if n != 1 else ''}"


# Cuántos documentos sin leer se nombran, como mucho, en la frase.
MAX_DOCUMENTOS_EN_LA_FRASE = 6


def _que_podian_tenerlo(omitidos: list[dict]) -> list[dict]:
    return [o for o in omitidos if o.get("podia_tenerlo", True)]


def _documentos_sin_leer(omitidos: list[dict]) -> str:
    """Los documentos enteros que no se leyeron y podían tenerlo, en una
    frase, o «». Nombra los primeros MAX_DOCUMENTOS_EN_LA_FRASE; los demás
    los nombra la tarjeta, abajo (`_marcar_los_nombrados`)."""
    faltan = _que_podian_tenerlo(omitidos)
    if not faltan:
        return ""
    n = len(faltan)
    cuales = "; ".join(
        f"«{o.get('nombre_archivo') or 'sin nombre'}»: {o.get('motivo') or 'no se leyó'}"
        for o in faltan[:MAX_DOCUMENTOS_EN_LA_FRASE]
    )
    if n > MAX_DOCUMENTOS_EN_LA_FRASE:
        cuales += f"; y {n - MAX_DOCUMENTOS_EN_LA_FRASE} más, que se nombran abajo"
    if n == 1:
        return f"no se leyó 1 documento que podía tenerlo ({cuales})"
    return f"no se leyeron {n} documentos que podían tenerlo ({cuales})"


def _marcar_los_nombrados(resultado: dict) -> None:
    """Marca `en_la_frase` en los documentos que la frase de arriba nombra:
    la tarjeta no los repite y lista los que la frase dejó en «y N más»
    (revisión c del 19-10, hallazgos 7 y 15: del 7.º en adelante no salían
    en ninguna parte)."""
    for o in _que_podian_tenerlo(resultado.get("soportes_omitidos") or [])[
        :MAX_DOCUMENTOS_EN_LA_FRASE
    ]:
        o["en_la_frase"] = True


def _lo_que_no_se_leyo(resultado: dict, hubo_aciertos: bool) -> list[str]:
    """Lo que podía tener lo preguntado y la IA no leyó, en frases: páginas y
    también documentos enteros que no se abrieron o no se buscaron (revisión
    del 19-10, hallazgo 19)."""
    faltas: list[str] = []
    documentos = _documentos_sin_leer(resultado.get("soportes_omitidos") or [])
    if documentos:
        faltas.append(documentos)
    if resultado.get("servidor_sin_leer"):
        faltas.append(resultado["servidor_sin_leer"])
    por_fuera = resultado.get("paginas_por_fuera") or []
    n = sum(len(g["paginas"]) for g in por_fuera)
    if n and hubo_aciertos:
        faltas.append(
            f"otras {_paginas(n)} también nombran lo que preguntó y no alcanzaron a entrar "
            f"({_cuales(por_fuera)})"
        )
    elif n:
        faltas.append(
            "ninguna página nombra lo que preguntó y la inteligencia artificial leyó solo las "
            f"primeras: quedaron sin leer {_paginas(n)} con texto ({_cuales(por_fuera)})"
        )
    sin_ver = resultado.get("paginas_sin_ver_otras_palabras") or []
    n = sum(len(g["paginas"]) for g in sin_ver)
    if n:
        faltas.append(
            (
                "1 página más no usa las palabras de la pregunta y la inteligencia artificial "
                "no la vio: puede decirlo con otras palabras"
                if n == 1
                else f"otras {_paginas(n)} no usan las palabras de la pregunta y la "
                "inteligencia artificial no las vio: pueden decirlo con otras palabras"
            )
            + f" ({_cuales(sin_ver)})"
        )
    recortadas = resultado.get("paginas_recortadas") or []
    n = sum(len(g["paginas"]) for g in recortadas)
    if n:
        faltas.append(
            f"{'1 página es muy larga' if n == 1 else f'{_paginas(n)} son muy largas'} y la "
            f"inteligencia artificial leyó solo el pedazo donde se nombra lo preguntado "
            f"({_cuales(recortadas)})"
        )
    sin_texto = resultado.get("paginas_sin_texto") or []
    n = sum(len(g["paginas"]) for g in sin_texto)
    if n:
        faltas.append(
            f"{_paginas(n)} no {'tiene' if n == 1 else 'tienen'} texto (parecen escaneadas) y el "
            f"motor no las lee ({_cuales(sin_texto)}): revíselas a ojo"
        )
    sin_leer = resultado.get("paginas_sin_leer") or []
    if sin_leer:
        faltas.append(_frase_sin_leer(sin_leer))
    return faltas


def _frase_sin_leer(sin_leer: list[dict]) -> str:
    n = sum(g["hasta"] - g["desde"] + 1 for g in sin_leer)
    cuales = "; ".join(
        f"«{g['archivo']}», {'pág.' if g['desde'] == g['hasta'] else 'págs.'} "
        f"{_miles(g['desde'])}{'' if g['desde'] == g['hasta'] else ' a ' + _miles(g['hasta'])}"
        for g in sin_leer
    )
    if any(g["motivo"] == CORTE_TIEMPO for g in sin_leer):
        porque = "los PDF son muy grandes para leerlos a tiempo"
    else:
        porque = f"se leen como mucho {_miles(TOPE_PAGINAS)} páginas por pregunta"
    return f"no se alcanzaron a leer {_paginas(n)} porque {porque} ({cuales})"


def _mayuscula(frase: str) -> str:
    """La primera letra en mayúscula, sin tocar el resto (los nombres de
    archivo van tal cual)."""
    return frase[:1].upper() + frase[1:]


def _frase_encontrado(comp: Comprobacion) -> str:
    """La frase de arriba, armada en Python con lo comprobado.

    La frase que escribe la IA no se muestra: puede traer una fecha o un
    nombre que no se puede comprobar, y lo que ve el gestor tiene que estar
    escrito en el soporte.
    """
    h = comp.hallazgos[0]
    partes = [f"Sí aparece en «{h['archivo']}», {h['ubicacion']}"]
    if h.get("fecha"):
        partes.append(f"fecha {h['fecha']}")
    if h.get("medico"):
        partes.append(f"médico {h['medico']}")
    frase = ", ".join(partes) + "."
    otros = len(comp.hallazgos) - 1
    if otros:
        frase += f" Aparece en {otros} sitio{'s' if otros > 1 else ''} más (abajo)."
    dudas = len(comp.para_revisar) + len(comp.sin_comprobar)
    if dudas:
        frase += f" Hay {dudas} sitio{'s' if dudas > 1 else ''} más para revisar a ojo (abajo)."
    return frase


def _frase_para_revisar(comp: Comprobacion) -> str:
    if comp.para_revisar:
        x = comp.para_revisar[0]
        return f"Para revisar: «{x['archivo']}», {x['ubicacion']}, lo nombra. {x['motivo']}"
    if comp.sin_comprobar:
        x = comp.sin_comprobar[0]
        if x["archivo"] and x["pagina"]:
            donde = f"está en «{x['archivo']}», pág. {x['pagina']} del archivo"
        elif x["archivo"]:
            donde = f"está en «{x['archivo']}»"
        else:
            donde = "sí aparece"
        return (
            f"Para revisar: la inteligencia artificial dijo que {donde}, pero no se pudo "
            f"comprobar: {x['motivo']}. Revíselo a ojo antes de usarlo."
        )
    return (
        "Para revisar: la inteligencia artificial dijo que sí aparece, pero no dijo en qué "
        "archivo ni en qué página, ni copió lo que dice. No se pudo comprobar: revise los "
        "soportes a ojo."
    )


def _frase_incompleto(
    enviadas: int,
    faltas: list[str],
    hubo_aciertos: bool,
    por_fuera: bool,
    varios_documentos: bool = True,
) -> str:
    """`por_fuera`: quedaron páginas con texto que la IA no vio (las que lo
    nombran o las que lo pueden decir con otras palabras). Con un solo
    documento leído no se le pide preguntar «solo con el PDF que lo trae»
    (revisión c del 19-10, hallazgo 13)."""
    vistas = "la página" if enviadas == 1 else f"las {_miles(enviadas)} páginas"
    frase = (
        f"No apareció en {vistas} que leyó la inteligencia artificial, pero no se leyó todo lo "
        f"que podía tenerlo: {'; '.join(faltas)}."
    )
    if por_fuera and hubo_aciertos:
        frase += (
            " Pregunte con más detalle (el nombre del procedimiento o del medicamento, o la "
            "fecha) para que el motor escoja mejor las páginas"
            + (", o pregunte solo con el PDF que lo trae." if varios_documentos else ".")
        )
    return frase


# ── Los soportes del servidor de radicación ─────────────────────────────────


def _leer_del_servidor(
    elegidos: list[dict], max_bytes: int
) -> tuple[list[tuple[str, bytes]], list]:
    crudos: list[tuple[str, bytes]] = []
    omitidos: list[dict] = []
    for s in elegidos:
        nombre = (
            s.get("nombre_archivo") or os.path.basename(str(s.get("ruta") or "")) or "soporte.pdf"
        )
        try:
            if os.path.getsize(s["ruta"]) > max_bytes:
                omitidos.append(
                    {"nombre_archivo": nombre, "motivo": "pesa más de 15 MB", "podia_tenerlo": True}
                )
                continue
            with open(s["ruta"], "rb") as fh:
                crudos.append((nombre, fh.read()))
        except (OSError, KeyError, TypeError):
            omitidos.append(
                {
                    "nombre_archivo": nombre,
                    "motivo": "no se pudo leer del servidor",
                    "podia_tenerlo": True,
                }
            )
    return crudos, omitidos


# Un archivo de datos no trae la historia: el resultado del validador del
# Ministerio («ResultadosMSPS_…_CUV.json», que está en la carpeta de cada
# factura) o el FURIPS plano (.txt). Si contaran, casi ninguna pregunta con
# soportes del servidor podía salir «No aparece» (revisión c del 19-10,
# hallazgo 10).
_EXTENSIONES_DE_DATOS = (".json", ".xml", ".txt")


def _podia_tenerlo(soporte: dict) -> bool:
    """Si un soporte del servidor que no se leyó podía traer lo preguntado.
    El RIPS, el XML de la factura (el de la DIAN), el CUV y los demás
    archivos de datos (_EXTENSIONES_DE_DATOS) no: si contaran, toda consulta
    con servidor saldría «incompleto». Lo demás sí, aunque no sea PDF: un
    escaneado guardado como imagen trae la historia."""
    from app.services.auditor_forense import _TIPOS_NO_PDF, _tipo_para_la_ia

    nombre = str(soporte.get("nombre_archivo") or soporte.get("ruta") or "").lower()
    if nombre.endswith(_EXTENSIONES_DE_DATOS):
        return False
    return _tipo_para_la_ia(soporte) not in _TIPOS_NO_PDF


def _buscar_en_el_indice(factura: str) -> list[dict]:
    """La consulta al índice, en un hilo aparte. Sin reconstruirlo aquí: si
    está frío, lo calienta `indice_caliente_sin_congelar`."""
    from app.services import soportes_autodiscovery_service as sas

    return sas.get_indexer().lookup(factura, auto_rebuild=False) or []


async def soportes_del_servidor(
    factura: str,
    cupo: int,
    max_bytes: int,
    espera_s: float,
) -> dict[str, Any]:
    """Los PDF de la factura en el servidor de radicación, en crudo.

    Se SUMAN a lo subido (MP-04). Los repetidos se quitan después, por
    contenido (`sin_repetidos`): un archivo del servidor que se llama como uno
    subido pero es otro (vuelto a radicar) sí se lee. Los escoge
    `escoger_soportes_para_forense` (la historia clínica primero, nada que no
    sea PDF). Nunca revienta ni congela el hilo del motor: devuelve
    {"documentos", "omitidos", "indexados", "aviso", "sin_leer"}.

    Cada omitido dice si podía tener lo preguntado (`podia_tenerlo`), y
    `sin_leer` dice, en una frase, cuándo los soportes no se buscaron o no se
    pudieron leer (el índice abriéndose, demorado o caído): con eso la
    respuesta no puede ser «No aparece» (revisión del 19-10, hallazgo 19).
    """
    from app.services import soportes_autodiscovery_service as sas
    from app.services.auditor_forense import escoger_soportes_para_forense

    salida: dict[str, Any] = {
        "documentos": [],
        "omitidos": [],
        "indexados": 0,
        "aviso": "",
        "sin_leer": "",
    }
    de_la_factura = f"los soportes de la factura {factura} en el servidor de radicación"
    fin = time.monotonic() + max(2.0, espera_s)
    # Con el índice frío, calentarlo puede tardar minutos: se espera un rato
    # y, si no alcanza, se usa lo que el índice ya tenga (la reconstrucción
    # sigue sola para las demás consultas).
    try:
        await asyncio.wait_for(sas.indice_caliente_sin_congelar(), timeout=max(1.0, espera_s / 2))
    except asyncio.TimeoutError:
        if sas._indexer_singleton is None:
            # Todavía se está abriendo del disco (14,6 s medidos el 11-09):
            # pedírselo ahora dejaría el hilo del motor esperando el candado.
            salida["aviso"] = (
                "El índice del servidor de radicación se está abriendo (tarda unos segundos "
                "después de un reinicio del motor): esta vez no se buscaron los soportes de la "
                f"factura {factura}. Vuelva a preguntar en un momento."
            )
            salida["sin_leer"] = f"{de_la_factura} no se buscaron (el índice se estaba abriendo)"
            return salida
        salida["aviso"] = (
            "El índice del servidor de radicación se estaba actualizando: se usó lo que ya tenía."
        )
    try:
        soportes = await asyncio.wait_for(
            asyncio.to_thread(_buscar_en_el_indice, factura),
            timeout=max(1.0, fin - time.monotonic()),
        )
    except asyncio.TimeoutError:
        salida["aviso"] = (
            "El índice del servidor de radicación tardó demasiado en contestar: esta vez no se "
            f"buscaron los soportes de la factura {factura}. Vuelva a preguntar en un momento."
        )
        salida["sin_leer"] = f"{de_la_factura} no se buscaron (el índice tardó demasiado)"
        return salida
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[CONSULTA-SOPORTES] Índice de soportes no disponible: {type(e).__name__}")
        salida["aviso"] = "No se pudo consultar el servidor de radicación."
        salida["sin_leer"] = f"{de_la_factura} no se pudieron buscar (el índice no contestó)"
        return salida
    salida["indexados"] = len(soportes)
    if not soportes:
        if not salida["aviso"]:
            salida["aviso"] = (
                f"El servidor de radicación no tiene soportes de la factura {factura}."
            )
        return salida

    def _nombre(s: dict) -> str:
        return s.get("nombre_archivo") or os.path.basename(str(s.get("ruta") or ""))

    maximo = max(0, min(MAX_DEL_SERVIDOR, cupo))
    try:
        if maximo:
            elegidos, omitidos = await asyncio.wait_for(
                asyncio.to_thread(escoger_soportes_para_forense, list(soportes), maximo),
                timeout=max(1.0, fin - time.monotonic()),
            )
        else:
            elegidos = []
            omitidos = [{**s, "motivo": "ya hay 10 documentos en la consulta"} for s in soportes]
        crudos, sin_leer = await asyncio.wait_for(
            asyncio.to_thread(_leer_del_servidor, elegidos, max_bytes),
            timeout=max(1.0, fin - time.monotonic()),
        )
    except asyncio.TimeoutError:
        salida["aviso"] = (
            "El servidor de radicación tardó demasiado en entregar los PDF de la factura: "
            "no se pudieron leer."
        )
        salida["sin_leer"] = (
            f"{de_la_factura} no se alcanzaron a leer (el servidor tardó demasiado en entregarlos)"
        )
        return salida
    salida["documentos"] = crudos
    # Sin la ruta del servidor: al gestor le basta el nombre y el motivo.
    salida["omitidos"] = [
        {
            "nombre_archivo": _nombre(s),
            "motivo": s.get("motivo", ""),
            "podia_tenerlo": _podia_tenerlo(s),
        }
        for s in omitidos
    ] + sin_leer
    return salida


# ── Todo junto ───────────────────────────────────────────────────────────────


MOTIVO_CON_CLAVE = (
    "no se pudo abrir porque tiene clave: ábralo con ella, guárdelo sin clave y súbalo otra vez"
)
MOTIVO_DANADO = "no se pudo abrir el PDF (parece dañado)"


def _omitido(o: dict) -> dict:
    """El omitido con `podia_tenerlo`. Si quien lo omitió no lo dijo, cuenta
    como que podía tenerlo: es el lado seguro («incompleto», no «No
    aparece»)."""
    return {**o, "podia_tenerlo": bool(o.get("podia_tenerlo", True))}


def _resultado_base(
    documentos: list[Documento], omitidos: list[dict], servidor_sin_leer: str = ""
) -> dict[str, Any]:
    sin_leer = []
    for d in documentos:
        rango = d.sin_leer() if d.abierto else None
        if rango:
            sin_leer.append(
                {"archivo": d.archivo, "desde": rango[0], "hasta": rango[1], "motivo": d.corte}
            )
    return {
        "encontrado": False,
        # «encontrado», «para_revisar», «incompleto», «no_aparece» o
        # «sin_respuesta» (la IA no contestó o no hubo nada legible): la
        # pantalla no puede decir «no aparece» cuando nadie leyó, cuando
        # quedaron páginas sin leer o cuando la IA sí dijo dónde.
        "estado": ESTADO_SIN_RESPUESTA,
        "respuesta": NO_APARECE,
        "hallazgos": [],
        "para_revisar": [],
        "sin_comprobar": [],
        "no_comprobados": 0,
        "paginas_sin_texto": [
            {"archivo": d.archivo, "paginas": d.sin_texto()}
            for d in documentos
            if d.abierto and d.sin_texto()
        ],
        "paginas_por_fuera": [],
        "paginas_sin_ver_otras_palabras": [],
        "paginas_recortadas": [],
        "paginas_sin_leer": sin_leer,
        "documentos": [
            {
                "archivo": d.archivo,
                "nombre_archivo": d.nombre_archivo,
                "posicion_subido": d.posicion_subido,
                "paginas": d.total,
                "paginas_leidas": len(d.paginas),
                "origen": d.origen,
            }
            for d in documentos
            if d.abierto
        ],
        "soportes_usados": [d.archivo for d in documentos if d.abierto],
        "soportes_omitidos": [_omitido(o) for o in omitidos]
        + [
            {
                "nombre_archivo": d.nombre_archivo,
                "motivo": MOTIVO_CON_CLAVE if d.con_clave else MOTIVO_DANADO,
                "podia_tenerlo": True,
            }
            for d in documentos
            if not d.abierto
        ],
        # Cuando los soportes del servidor no se buscaron o no se pudieron
        # leer: la frase, o «».
        "servidor_sin_leer": servidor_sin_leer,
        "paginas_enviadas": 0,
        "aviso": "",
        "modelo": None,
    }


def _sumar_aviso(resultado: dict, texto: str) -> None:
    if texto:
        resultado["aviso"] = (resultado["aviso"] + " " + texto).strip()


def _decidir(
    resultado: dict, comp: Comprobacion, ia_dijo_que_si: bool, hubo_aciertos: bool
) -> None:
    """El estado y la frase de arriba. «No aparece» solo si la IA leyó todo
    lo que podía tenerlo, dijo que no y no se descartó nada."""
    resultado["hallazgos"] = comp.hallazgos
    resultado["para_revisar"] = comp.para_revisar
    resultado["sin_comprobar"] = comp.sin_comprobar
    resultado["no_comprobados"] = len(comp.sin_comprobar)
    resultado["encontrado"] = bool(comp.hallazgos)
    faltas = _lo_que_no_se_leyo(resultado, hubo_aciertos)
    if comp.hallazgos:
        resultado["estado"] = ESTADO_ENCONTRADO
        resultado["respuesta"] = _frase_encontrado(comp)
        if resultado["paginas_sin_leer"]:
            _sumar_aviso(
                resultado,
                f"Puede haber más: {_frase_sin_leer(resultado['paginas_sin_leer'])}.",
            )
    elif comp.para_revisar or comp.sin_comprobar or ia_dijo_que_si:
        resultado["estado"] = ESTADO_PARA_REVISAR
        resultado["respuesta"] = _frase_para_revisar(comp)
        if faltas:
            _sumar_aviso(resultado, f"Además, no se leyó todo: {'; '.join(faltas)}.")
            _marcar_los_nombrados(resultado)
    elif faltas:
        resultado["estado"] = ESTADO_INCOMPLETO
        resultado["respuesta"] = _frase_incompleto(
            resultado["paginas_enviadas"],
            faltas,
            hubo_aciertos,
            bool(resultado["paginas_por_fuera"] or resultado["paginas_sin_ver_otras_palabras"]),
            varios_documentos=len(resultado["documentos"]) > 1,
        )
        _marcar_los_nombrados(resultado)
    else:
        resultado["estado"] = ESTADO_NO_APARECE
        resultado["respuesta"] = NO_APARECE


async def preguntar_a_los_soportes(
    pregunta: str,
    archivos: list[ArchivoDeEntrada],
    *,
    omitidos: Optional[list[dict]] = None,
    aviso_previo: str = "",
    presupuesto_s: Optional[float] = None,
    servidor_sin_leer: str = "",
) -> dict[str, Any]:
    """Contesta la pregunta con lo que dicen los PDF, comprobado en Python.

    `archivos` es [(nombre, bytes, origen)] con origen «subido» o «servidor»
    (y, opcional, el puesto en que llegó el subido). `omitidos` son los
    documentos que no se van a leer, cada uno con `podia_tenerlo`;
    `servidor_sin_leer`, la frase de `soportes_del_servidor` cuando no se
    buscaron o no se leyeron los del servidor. Nunca revienta: si algo
    falla, `aviso` lo dice en palabras del gestor. Todo el trabajo pesado
    (leer, normalizar, escoger, comprobar) corre en hilos aparte: un PDF
    grande no congela el motor.
    """
    presupuesto = presupuesto_s if presupuesto_s is not None else PRESUPUESTO_POR_DEFECTO_S
    inicio = time.monotonic()
    fin = inicio + max(0.0, presupuesto)
    # La lectura para a tiempo para dejarle su tiempo a la IA.
    hasta_lectura = max(inicio + MINIMO_LECTURA_S, fin - RESERVA_IA_S)
    entradas, repetidos = await asyncio.to_thread(sin_repetidos, archivos)
    documentos = await leer_documentos(entradas, hasta=hasta_lectura)
    resultado = _resultado_base(documentos, (omitidos or []) + repetidos, servidor_sin_leer)
    _sumar_aviso(resultado, aviso_previo)
    total_paginas = sum(len(d.paginas) for d in documentos)

    if not documentos:
        resultado["respuesta"] = "No hubo ningún PDF para leer."
        return resultado
    if not any(d.abierto for d in documentos):
        resultado["respuesta"] = "Ninguno de los PDF se pudo abrir."
        return resultado
    if not any(d.con_texto(i) for d in documentos for i in range(len(d.paginas))):
        resultado["respuesta"] = "Ninguna página de los PDF trae texto: parecen escaneados."
        _sumar_aviso(
            resultado,
            "Las páginas escaneadas no tienen texto y el motor no las lee: la lectura de "
            "imágenes es de pago y está apagada. Revíselas a ojo.",
        )
        if resultado["paginas_sin_leer"]:
            _sumar_aviso(
                resultado, _mayuscula(_frase_sin_leer(resultado["paginas_sin_leer"])) + "."
            )
        return resultado

    sel = await asyncio.to_thread(escoger_paginas, documentos, pregunta)
    resultado["paginas_enviadas"] = len(sel.elegidas)
    resultado["paginas_por_fuera"] = _por_archivo(documentos, sel.por_fuera)
    resultado["paginas_sin_ver_otras_palabras"] = _por_archivo(documentos, sel.sin_ver)
    resultado["paginas_recortadas"] = _por_archivo(documentos, sel.recortadas)
    leyo_todas = False
    if not sel.hubo_aciertos and sel.por_fuera:
        _sumar_aviso(
            resultado,
            "Ninguna página nombra lo que preguntó: se leyeron solo las primeras páginas de cada "
            "archivo.",
        )
    elif not sel.hubo_aciertos:
        # Ninguna lo nombra, pero cupieron todas. Que la IA leyó «todo» solo
        # se dice si no quedó un documento ni páginas sin leer (revisión del
        # 19-10, hallazgo 19: lo decía con el 6.º soporte sin abrir), y
        # después de que la IA contestó: si no contesta, nadie leyó nada
        # (revisión c del 19-10, hallazgo 17).
        falto = (
            _documentos_sin_leer(resultado["soportes_omitidos"])
            or resultado["servidor_sin_leer"]
            or resultado["paginas_sin_leer"]
        )
        if falto:
            _sumar_aviso(resultado, "Ninguna de las páginas que se leyeron nombra lo que preguntó.")
        else:
            leyo_todas = True
    user = (
        f"PREGUNTA DEL GESTOR:\n{pregunta.strip()}\n\nPÁGINAS DE LOS SOPORTES:\n\n"
        f"{armar_texto(documentos, sel)}"
    )
    ia = await preguntar_a_la_ia(user, fin)
    if leyo_todas:
        _sumar_aviso(
            resultado,
            "Ninguna página nombra lo que preguntó: la inteligencia artificial leyó todas las "
            "páginas con texto."
            if "datos" in ia
            else "Ninguna página nombra lo que preguntó.",
        )
    if "datos" not in ia:
        resultado["respuesta"] = "No se pudo contestar la pregunta en este momento."
        _sumar_aviso(resultado, _aviso_de(ia.get("motivo", "red")))
        if resultado["paginas_sin_leer"]:
            _sumar_aviso(
                resultado, _mayuscula(_frase_sin_leer(resultado["paginas_sin_leer"])) + "."
            )
        logger.info(
            f"[CONSULTA-SOPORTES] Sin respuesta de la IA: documentos={len(documentos)} "
            f"paginas={total_paginas} enviadas={len(sel.elegidas)} motivo={ia.get('motivo')}"
        )
        return resultado

    resultado["modelo"] = f"groq/{ia['modelo']}"
    datos = ia["datos"]
    mostradas = {(documentos[di].archivo, pi + 1) for di, pi in sel.elegidas}
    comp = await asyncio.to_thread(
        comprobar_hallazgos, datos.get("hallazgos"), documentos, mostradas
    )
    _decidir(resultado, comp, _es_verdad(datos.get("encontrado")), sel.hubo_aciertos)
    logger.info(
        f"[CONSULTA-SOPORTES] documentos={len(documentos)} paginas={total_paginas} "
        f"enviadas={len(sel.elegidas)} por_fuera={len(sel.por_fuera)} sin_ver={len(sel.sin_ver)} "
        f"recortadas={len(sel.recortadas)} hallazgos={len(comp.hallazgos)} "
        f"para_revisar={len(comp.para_revisar)} no_comprobados={len(comp.sin_comprobar)} "
        f"estado={resultado['estado']}"
    )
    return resultado
