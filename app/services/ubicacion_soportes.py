"""Dónde está, exactamente, el soporte dentro de los PDF radicados de la factura.

Es la búsqueda de P-117 (Yesid, 27-10-2026): el soporte que invoca la respuesta
se NOMBRA en el texto, con el archivo y la página del PDF donde está, contada
desde 1:

    «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO DQX_900006037_HUS568235.PDF,
     PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA.»

y, si no se halla, va la frase de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA
ENTIDAD …») y la glosa queda para revisar.

La usan dos:
- el bot del Dispensario (`tools/glosas_dispensario/ubicar_pruebas.py`), con su
  catálogo, que va por defecto;
- «Analizar glosa» (MP-13, «sí, también quiero que la pantalla nombre el archivo
  y la página», Yesid 27-10-2026), con `DOCUMENTOS_DE_LA_PANTALLA`, sobre los PDF
  de la factura que tiene el índice de Y: (`leer_los_radicados`). «Solo se nombra
  lo de Y:» (Yesid, 27-10): un PDF subido con el «+» no se nombra con archivo y
  página, porque la frase dice «de los soportes radicados con la factura».

Desde la revisión en contra del 28-10-2026, la pantalla busca más estricto que el
bot (el bot sigue igual): el término cuenta solo si abre un renglón de la página
(así se titula un documento; una nota que lo nombra de paso no es el documento),
primero en el archivo propio del documento según el índice (EPI para la
epicrisis) y la historia clínica solo en el HEV. Y lee Y: en un lector propio,
por bloques y con plazo, para no frenar al resto del motor.

La segunda revisión en contra del 28-10 afinó lo de la pantalla (el bot sigue
igual): «abre un renglón» quiere decir «es un título», y eso se lee de la
estructura de la página (un párrafo partido por el ancho vuelve a ser uno; un
campo «EPICRISIS: PENDIENTE» no es un título); el MIPRES hallado fuera de un
archivo propio va «para revisar»; lo que escribe la IA con la forma de P-117 se
corrige solo en su tramo, juzgando por el archivo y la página; y el plazo de
lectura de cada glosa empieza cuando su lectura arranca.

Es la misma disciplina de siempre: **Python encuentra el hecho, la IA no lo
inventa**. Si el título no aparece en ninguna página, no se cita página: un PDF
escaneado sin capa de texto no da página.

Nada del texto de las páginas se guarda en disco ni se imprime: trae datos del
paciente. Solo salen el nombre del archivo, la página y el término con que se
halló. (Reemplaza la frase del 03-09-2026, «ÍNTEGRAMENTE VISIBLE … EN EL FOLIO n
DEL ARCHIVO ADJUNTO», que decía «adjunto» sin que nada se adjuntara.)

Diferencia con `extractor_folios.py` (que sigue igual): aquel detecta folios
*mencionados* en el texto («folio 59») para vigilar que el dictamen no los
invente; este ubica la POSICIÓN FÍSICA de un documento dentro del PDF.
"""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import NamedTuple, Optional

from app.core.logging_utils import logger


def _sin_tildes(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def _paginas_de(pdf_bytes: bytes) -> list[str]:
    """Texto de cada página del PDF, en orden. Lista vacía si no se puede leer.

    Nunca lanza: un PDF escaneado sin capa de texto, corrupto o protegido
    simplemente no aporta ubicaciones — y el dictamen entonces no cita folio.
    """
    return _por_pagina(pdf_bytes, lambda pagina: pagina.get_text() or "")


def _por_pagina(pdf_bytes: bytes, extraer) -> list:
    """`extraer(página)` de cada página del PDF, en orden; vacía si no se lee."""
    try:
        import pymupdf  # PyMuPDF
    except Exception as e:  # noqa: BLE001 — sin la librería, se degrada elegante
        logger.debug(f"[FOLIOS] PyMuPDF no disponible: {e}")
        return []
    # 27-10-2026 (revisión en contra de P-117): con una página mal escrita,
    # MuPDF imprime cada palabra que no entiende («unknown keyword: 'ZACARIAS'»),
    # o sea texto de la página, con datos del paciente, en la pantalla. Se apaga
    # como en herramientas_pdf.py.
    try:
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
    except Exception:  # noqa: BLE001 — versiones viejas: se lee igual
        pass
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            return [extraer(pagina) for pagina in doc]
    except Exception as e:  # noqa: BLE001
        logger.debug(f"[FOLIOS] PDF ilegible: {e}")
        return []


def paginas_planas(pdf_bytes: bytes) -> list[str]:
    """El texto de cada página, en mayúsculas y sin tildes. Vacía si no se lee.

    27-10-2026 (P-117): el lote del Dispensario busca varios documentos en los
    mismos PDF de una factura; así cada PDF se lee una sola vez.
    """
    return [_sin_tildes(p) for p in _paginas_de(pdf_bytes)]


def paginas_con_renglones(pdf_bytes: bytes) -> list[str]:
    """Como `paginas_planas`, pero cada renglón en su línea («\n» entre uno y
    otro). Es la que lee la pantalla: necesita saber qué es un título (revisión
    del 28-10, MP-13). Sin los saltos de renglón es la misma página de
    `paginas_planas` (comprobado en 2.901 páginas de prueba).

    Segunda revisión del 28-10: el renglón que sigue el párrafo del anterior se
    le junta (`_sigue_el_parrafo`). Así, una nota de egreso que el PDF parte por
    el ancho de la caja («… SE ENTREGA» / «EPICRISIS, FORMULA MEDICA …») vuelve
    a ser un solo renglón, y «EPICRISIS» no queda abriendo uno."""
    salida = []
    for renglones in _por_pagina(pdf_bytes, _renglones_de):
        logicos: list[str] = []
        anterior = None
        for r in renglones:
            if anterior is not None and _sigue_el_parrafo(logicos[-1], anterior, r):
                logicos[-1] += " " + r.texto
            else:
                logicos.append(r.texto)
            anterior = r
        salida.append("\n".join(logicos))
    return salida


class _Renglon(NamedTuple):
    texto: str  # en mayúsculas y sin tildes
    bloque: int
    x0: float
    y0: float
    x1: float
    y1: float
    derecha: float  # el borde derecho de su bloque (donde acaba el renglón más ancho)
    tamano: float
    negrilla: bool


def _es_negrilla(span: dict) -> bool:
    return bool(int(span.get("flags") or 0) & 16) or "BOLD" in str(span.get("font") or "").upper()


def _renglones_de(pagina) -> list[_Renglon]:
    """Los renglones de la página como los arma PyMuPDF (bloques, renglones,
    tamaño de letra y negrilla), en el orden del texto de `get_text()`."""
    import pymupdf

    banderas = getattr(pymupdf, "TEXTFLAGS_TEXT", None)
    datos = (
        pagina.get_text("dict", flags=banderas) if banderas is not None else pagina.get_text("dict")
    )
    salida: list[_Renglon] = []
    for numero, bloque in enumerate(datos.get("blocks") or ()):
        lineas = bloque.get("lines") or ()
        if not lineas:
            continue
        derecha = max(float(linea["bbox"][2]) for linea in lineas)
        for linea in lineas:
            spans = linea.get("spans") or ()
            texto = _sin_tildes("".join(str(s.get("text") or "") for s in spans))
            if not texto:
                continue
            con_letra = [s for s in spans if str(s.get("text") or "").strip()]
            x0, y0, x1, y1 = (float(v) for v in linea["bbox"])
            salida.append(
                _Renglon(
                    texto,
                    numero,
                    x0,
                    y0,
                    x1,
                    y1,
                    derecha,
                    max((float(s.get("size") or 0) for s in con_letra), default=0.0),
                    bool(con_letra) and all(_es_negrilla(s) for s in con_letra),
                )
            )
    return salida


# Palabras con que un renglón deja la frase abierta, si es la última: un
# artículo, una preposición o una conjunción («… CON», «… DE», «… Y»).
_NEXOS = frozenset(
    "DE DEL LA EL LOS LAS AL A Y E O U NI CON SIN POR PARA EN QUE SE SU SUS UN UNA LO LE "
    "LES COMO SEGUN".split()
)
# Verbos, negaciones y estados de una nota clínica: un renglón con uno de estos es
# una frase, no un título ni un encabezado («SE ENTREGA», «PENDIENTE POR
# REALIZAR», «NO FIRMADO»). Lo propuso Claude (28-10): la lista sale de las notas
# que el revisor usó para probar; lo que falte se equivoca hacia citar menos.
_DE_UNA_FRASE = frozenset(
    """SE QUE NO NI SIN ES SON ESTA ESTAN FUE FUERON HAY TIENE TIENEN DA DAN DEJA DEJAN
    ENTREGA ENTREGAN ENTREGO ENTREGAR ENTREGADA ENTREGADO ENTREGADAS ENTREGADOS
    REALIZA REALIZAN REALIZO REALIZAR REALIZADA REALIZADO
    DILIGENCIA DILIGENCIAN DILIGENCIAR DILIGENCIADA DILIGENCIADO
    ELABORA ELABORAN ELABORAR ELABORADA ELABORADO
    FIRMA FIRMAN FIRMO FIRMAR FIRMADA FIRMADO
    ANEXA ANEXAN ANEXAR ANEXADA ANEXADO ADJUNTA ADJUNTAN ADJUNTAR ADJUNTADA ADJUNTADO
    APORTA APORTAN APORTAR APORTADA APORTADO EXPLICA EXPLICAN
    SOLICITA SOLICITAN SOLICITADA SOLICITADO INDICA ORDENA GENERA GENERADA GENERADO
    EXPIDE REVISA REVISADA REVISADO ENVIA ENVIADA ENVIADO RECIBE RECIBIDA RECIBIDO
    IMPRIME IMPRESA OBTIENE INGRESA EGRESA SALE CONTINUA
    PENDIENTE PENDIENTES FALTA FALTAN FALTANTE""".split()
)
# Lo que no va después del término en un título: lo de una frase, una conjunción
# (es una lista: «EPICRISIS Y FORMULA MEDICA»), el valor de una lista de chequeo
# (SI, NA, X) o el número de un campo («MIPRES No. 2026…»).
_NO_VA_EN_UN_TITULO = _DE_UNA_FRASE | frozenset(
    "Y E O U CON SEGUN POR AL A SI NA X N NRO NUM NUMERO".split()
)
# «1.», «1.2)», «IV.», «A)» antes del título.
_RE_NUMERAL = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})*[.)]?|[IVX]{1,4}[.)]|[A-Z][.)])\s+")
# Un rótulo corto con guion antes del título: «HISTORIA CLINICA - EPICRISIS».
_RE_ROTULO = re.compile(r"^(?P<rotulo>[A-Z0-9][A-Z0-9 .]{0,60}?)\s*[-/|]\s*")


def _palabras(texto: str) -> list[str]:
    return [p for p in (w.strip("()[]\"'.,;:-/°¿?¡!") for w in texto.split()) if p]


def _queda_abierto(texto: str) -> bool:
    """¿El renglón deja la frase sin terminar, de modo que el siguiente la sigue?

    Sí, si termina en coma, punto y coma, dos puntos o guion; si su última
    palabra es un nexo («DE», «Y», «CON»); o si su última frase trae un verbo,
    una negación o un estado («SE ENTREGA», «PENDIENTE»). No, si termina en
    punto, ni si es un campo («PACIENTE: XXXX») o un encabezado («HISTORIA
    CLINICA»): por eso el título que va debajo del encabezado del HUS cuenta.
    «No.» seguido de un número es un número, no una negación."""
    t = texto.rstrip()
    if not t or t.endswith((".", "!", "?")):
        return False
    if t.endswith((",", ";", ":", "-")):
        return True
    crudas = re.split(r"[.!?;]\s+", t)[-1].split()
    palabras = [w.strip("()[]\"'.,;:-/°¿?¡!") for w in crudas]
    if palabras and palabras[-1] in _NEXOS:
        return True
    for i, (cruda, palabra) in enumerate(zip(crudas, palabras)):
        siguiente = crudas[i + 1] if i + 1 < len(crudas) else ""
        if palabra == "NO" and (cruda.endswith((".", ":")) or siguiente[:1].isdigit()):
            continue
        if palabra in _DE_UNA_FRASE:
            return True
    return False


def _sigue_el_parrafo(abierto: str, anterior: _Renglon, renglon: _Renglon) -> bool:
    """¿`renglon` sigue el párrafo de `anterior` (el renglón de arriba)?

    `abierto` es lo que va de ese párrafo. Lo sigue si va pegado debajo (en el
    mismo bloque de PyMuPDF, o justo debajo y con el mismo margen), no se ve
    distinto (letra más grande o negrilla abren algo nuevo, como un título), y
    el párrafo quedó abierto (`_queda_abierto`) o el renglón de arriba se cortó
    por el ancho: empieza en el mismo margen y su primera palabra no cabía al
    final de aquel."""
    alto = max(1.0, anterior.y1 - anterior.y0)
    if renglon.y0 < anterior.y0 + 0.5 * alto:
        return False  # va al lado, no debajo: es otra casilla
    if renglon.bloque != anterior.bloque and (
        renglon.y0 - anterior.y1 > 0.6 * alto or abs(renglon.x0 - anterior.x0) > 3
    ):
        return False
    if renglon.tamano > anterior.tamano * 1.15 or (renglon.negrilla and not anterior.negrilla):
        return False
    if _queda_abierto(abierto):
        return True
    if (
        renglon.bloque == anterior.bloque
        and abs(renglon.x0 - anterior.x0) <= 3
        and anterior.x1 < anterior.derecha - 1
    ):
        primera = renglon.texto.split()[0]
        ancho = (renglon.x1 - renglon.x0) * len(primera) / max(1, len(renglon.texto))
        return anterior.x1 + ancho > anterior.derecha
    return False


def _calificativo_corto(cola: str) -> bool:
    """¿Lo que va después del término cabe en un título? Nada, o pocas palabras
    sin «:», sin coma y sin nada de una frase («DE EGRESO», «PARA PROCEDIMIENTO
    QUIRURGICO», un número)."""
    cola = cola.strip()
    if not cola:
        return True
    if re.search(r"[:;,]", cola) or cola.endswith("."):
        return False
    palabras = _palabras(cola)
    if len(palabras) > 6 or any(p in _NO_VA_EN_UN_TITULO for p in palabras):
        return False
    return not palabras or palabras[-1] not in _NEXOS


def _es_titulo(renglon: str, termino: str) -> bool:
    """¿El renglón es un título del término? El término solo, o con un
    calificativo corto (`_calificativo_corto`), y si acaso con un número o un
    rótulo corto delante («1. EPICRISIS», «HISTORIA CLINICA - EPICRISIS»). Un
    campo («EPICRISIS: PENDIENTE POR REALIZAR») o una lista («EPICRISIS, FORMULA
    MEDICA») no lo es."""
    renglon = renglon.strip()
    if len(renglon) > 90 or termino not in renglon:
        return False
    nucleo = _RE_NUMERAL.sub("", renglon, count=1)
    candidatos = [nucleo]
    m = _RE_ROTULO.match(nucleo)
    if m and len(m.group("rotulo").split()) <= 6 and not _queda_abierto(m.group("rotulo")):
        candidatos.append(nucleo[m.end() :])
    return any(
        (c == termino or c.startswith(termino + " ")) and _calificativo_corto(c[len(termino) :])
        for c in candidatos
    )


def _plana(pagina: str) -> str:
    """La página sin los saltos de renglón (la del bot ya viene así)."""
    return pagina.replace("\n", " ") if "\n" in pagina else pagina


def _lo_titula(pagina: str, termino: str) -> bool:
    """¿Algún renglón de la página es un título del término (`_es_titulo`)? Un
    título de varias palabras partido en dos renglones cortos («DESCRIPCION» /
    «QUIRURGICA») se lee junto. Una nota que lo nombra de paso no lo titula."""
    if termino.split(" ", 1)[0] not in pagina:
        return False
    renglones = pagina.split("\n")
    for i, renglon in enumerate(renglones):
        if _es_titulo(renglon, termino):
            return True
        nucleo = _RE_NUMERAL.sub("", renglon.strip(), count=1)
        if (
            i + 1 < len(renglones)
            and nucleo
            and termino.startswith(nucleo + " ")
            and _es_titulo(renglon + " " + renglones[i + 1], termino)
        ):
            return True
    return False


def primera_pagina(
    planas: list[str],
    terminos: tuple[str, ...],
    junto_a: str = "",
    solo_junto_a: bool = False,
    *,
    como_titulo: bool = False,
) -> Optional[tuple[int, str, bool]]:
    """(índice de página, término, ¿la página nombra `junto_a`?) del primer
    término que aparezca, o None.

    Con `junto_a` (por ejemplo, el CUPS de la fila) gana la página que además lo
    nombra; con `solo_junto_a`, una página que no lo nombra no cuenta. Con
    `como_titulo` (la pantalla, con las páginas de `paginas_con_renglones`), el
    término cuenta solo si titula la página (`_lo_titula`); sin él (el bot), en
    cualquier parte.
    """
    junto = _sin_tildes(junto_a)
    for termino in terminos:
        t = _sin_tildes(termino)
        if como_titulo:
            con_termino = [i for i, p in enumerate(planas) if _lo_titula(p, t)]
        else:
            con_termino = [i for i, p in enumerate(planas) if t in _plana(p)]
        if not con_termino:
            continue
        if junto:
            con_los_dos = [i for i in con_termino if junto in _plana(planas[i])]
            if con_los_dos:
                return con_los_dos[0], termino, True
            if solo_junto_a:
                continue
        return con_termino[0], termino, False
    return None


# ─── LA BÚSQUEDA DE P-117: el bot del Dispensario y la pantalla ─────────────
# 27-10-2026 (MP-13). Vivía en `tools/glosas_dispensario` (glosa_motor y
# ubicar_pruebas). Pasa aquí, con el mismo texto y la misma lógica, para que
# «Analizar glosa» busque con el mismo código del bot: `app/` no puede importar
# `tools/` (en la VM no viaja), y el bot ya importaba de aquí. El bot la usa con
# su catálogo, que va por defecto y no se mezcla con el de la pantalla: con los
# títulos de la pantalla, `vale_por_el_archivo` descartaría páginas que el bot
# hoy acepta. Este módulo sigue liviano a propósito (el bot corre con el `py`
# del PC): lo que es solo de la web se importa dentro de su función.

# Cómo se titula cada documento dentro de un expediente del HUS (sin tildes).
TERMINOS_DE_LOS_DOCUMENTOS: dict[str, tuple[str, ...]] = {
    "LA DESCRIPCIÓN QUIRÚRGICA": (
        "DESCRIPCION QUIRURGICA",
        "NOTA OPERATORIA",
        "PROTOCOLO QUIRURGICO",
    ),
    "LA ORDEN MÉDICA": ("ORDEN MEDICA", "FORMULA MEDICA", "PRESCRIPCION"),
    "EL REPORTE DE RESULTADO": (
        "REPORTE DE RESULTADO",
        "INFORME DE RESULTADO",
        "RESULTADO DE LABORATORIO",
        "RESULTADOS DE LABORATORIO",
    ),
    "LA NOTA DE INGRESO": ("NOTA DE INGRESO",),
    "LAS NOTAS DE ENFERMERÍA": ("NOTAS DE ENFERMERIA", "NOTA DE ENFERMERIA"),
    "EL REGISTRO DE ADMINISTRACIÓN": (
        "HOJA DE ADMINISTRACION DE MEDICAMENTOS",
        "REGISTRO DE ADMINISTRACION",
        "KARDEX",
    ),
    "LA HOJA DE GASTO": ("HOJA DE GASTO", "HOJA DE GASTOS"),
    "LA HISTORIA CLÍNICA": ("HISTORIA CLINICA",),
}
# El tipo de archivo de la Res. 2284/2023 (el prefijo del nombre: DQX_…, PDX_…)
# también dice qué documento es. Se usa solo con una página que nombra el CUPS y
# no trae el título de otro documento (lo propuso Claude, 27-10-2026: en el lote
# del 26-10 la descripción quirúrgica titulaba la página 1 y nombraba el CUPS en
# la 3, y el resultado del PDX no decía «REPORTE DE RESULTADO»). El HEV y el PDE
# no van: traen de todo.
PREFIJOS_DE_LOS_DOCUMENTOS: dict[str, tuple[str, ...]] = {
    "LA DESCRIPCIÓN QUIRÚRGICA": ("DQX",),
    "EL REPORTE DE RESULTADO": ("PDX",),
    "EL REGISTRO DE ADMINISTRACIÓN": ("HAM",),
    "LA ORDEN MÉDICA": ("OPF",),
}
# Los del SOPORTE genérico son alternativos —el resultado para un estudio, la
# descripción quirúrgica y la hoja de gasto para un insumo, la hoja de
# administración para un medicamento—: se nombra el que se halle, y si no se
# halla ninguno se ofrece el soporte específico.
SOPORTE_GENERICO: tuple[str, ...] = (
    "EL REPORTE DE RESULTADO",
    "LA DESCRIPCIÓN QUIRÚRGICA",
    "LA HOJA DE GASTO",
    "EL REGISTRO DE ADMINISTRACIÓN",
)
SOPORTE_ESPECIFICO = "EL SOPORTE ESPECÍFICO DE LA PRESTACIÓN"
# La frase de MG-02. Es la misma de `glosa_ia_prompts._PONE_A_DISPOSICION` (una
# prueba lo exige); no se importa de allá porque ese módulo es pesado para el bot.
PONE_A_DISPOSICION = "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD"
HOJA_DE_GASTO = "LA HOJA DE GASTO"


def titulos_de(
    terminos: dict[str, tuple[str, ...]], sin: tuple[str, ...] = ("LA HISTORIA CLÍNICA",)
) -> dict[str, tuple[str, ...]]:
    """Los títulos que marcan dónde empieza cada documento, sin tildes.

    El encabezado de cada hoja del HUS dice «HISTORIA CLÍNICA»: ese no cuenta.
    """
    return {d: tuple(_sin_tildes(t) for t in ts) for d, ts in terminos.items() if d not in set(sin)}


TITULOS_DEL_DISPENSARIO = titulos_de(TERMINOS_DE_LOS_DOCUMENTOS)


def y_mayusculas(nombres: list[str]) -> str:
    """«A», «A Y B», «A, B Y C»."""
    nombres = list(nombres)
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " Y " + nombres[-1]


def oracion_de_un_hallazgo(documento: str, hallazgo: dict) -> str:
    """La frase de P-117: «<DOCUMENTO> OBRA EN EL ARCHIVO <ARCHIVO>, PÁGINA <n>,
    DE LOS SOPORTES RADICADOS CON LA FACTURA.» («OBRAN» con LAS/LOS)."""
    verbo = "OBRAN" if documento.startswith(("LAS ", "LOS ")) else "OBRA"
    return (
        f"{documento} {verbo} EN EL ARCHIVO {str(hallazgo['archivo']).upper()}, "
        f"PÁGINA {int(hallazgo['pagina'])}, DE LOS SOPORTES RADICADOS CON LA FACTURA."
    )


def oracion_que_ofrece(documentos: list[str]) -> str:
    """La frase de MG-02 para lo que no se halló."""
    return f"{PONE_A_DISPOSICION} {y_mayusculas(list(documentos))}."


def oracion_de_lo_hallado(
    documentos: tuple[str, ...], alternativos: bool, hallazgos: dict | None = None
) -> str:
    """Lo hallado se nombra con su archivo y su página; lo que no, se ofrece
    (MG-02). Con documentos alternativos, se ofrece el soporte específico solo
    si no se halló ninguno."""
    hallazgos = hallazgos or {}
    partes = [oracion_de_un_hallazgo(d, hallazgos[d]) for d in documentos if hallazgos.get(d)]
    if alternativos:
        if not partes:
            partes.append(oracion_que_ofrece([SOPORTE_ESPECIFICO]))
    else:
        faltan = [d for d in documentos if not hallazgos.get(d)]
        if faltan:
            partes.append(oracion_que_ofrece(faltan))
    return " ".join(partes)


def leer_pdfs(rutas: list) -> list[tuple[str, list[str]]]:
    """[(nombre del archivo, páginas en mayúsculas sin tildes)] de los PDF que
    se puedan leer, en el orden en que vienen (el del índice: la factura
    electrónica primero)."""
    from pathlib import Path

    leidos = []
    for ruta in rutas:
        try:
            datos = Path(ruta).read_bytes()
        except OSError:
            continue
        planas = paginas_planas(datos)
        if planas:
            leidos.append((Path(ruta).name, planas))
    return leidos


def ubicar_en_los_pdf(
    documentos: tuple[str, ...],
    leidos: list[tuple[str, list[str]]],
    cups: str = "",
    *,
    alternativos: bool = False,
    exige: bool = False,
    terminos: dict[str, tuple[str, ...]] = TERMINOS_DE_LOS_DOCUMENTOS,
    prefijos: dict[str, tuple[str, ...]] = PREFIJOS_DE_LOS_DOCUMENTOS,
    titulos: dict[str, tuple[str, ...]] = TITULOS_DEL_DISPENSARIO,
    como_titulo: bool = False,
    propios: dict[str, tuple[str, ...]] | None = None,
    solo_en_los_propios: tuple[str, ...] = (),
) -> dict:
    """{documento: {archivo, pagina, termino}} de lo que se halló.

    Entre varios archivos gana el primero cuya página trae el título y nombra
    el CUPS; si ninguna lo nombra, el primer título en el orden del índice
    (salvo con `exige`, como en el SOPORTE genérico, que exige el CUPS). Lo que
    así no se halla se busca en el archivo de ese documento (`_en_su_archivo`).

    Lo que usa solo la pantalla (revisión del 28-10; los valores por defecto
    dejan al bot como siempre):
    - `como_titulo`: el término cuenta si abre un renglón (`primera_pagina`);
    - `propios`: los archivos propios de cada documento según el índice (EPI
      para la epicrisis…), donde se busca primero; solo si ahí no está, en los
      demás. Con `solo_en_los_propios`, únicamente ahí.
    """
    if not leidos:
        return {}
    if exige and not str(cups or "").strip():
        return {}
    hallazgos: dict = {}
    for documento in documentos:
        mejor = None
        for grupo in _en_orden_de_busqueda(documento, leidos, propios, solo_en_los_propios):
            for nombre, planas in grupo:
                h = primera_pagina(
                    planas,
                    terminos[documento],
                    junto_a=cups or "",
                    solo_junto_a=exige,
                    como_titulo=como_titulo,
                )
                if h is None:
                    continue
                pagina, termino, con_el_servicio = h
                if mejor is None or (con_el_servicio and not mejor[3]):
                    mejor = (nombre, pagina, termino, con_el_servicio)
                if con_el_servicio:
                    break
            if mejor:
                break
        if mejor:
            hallazgos[documento] = _hallazgo(mejor[0], mejor[1], mejor[2])
    # Revisión en contra del 27-10: la regla del archivo solo llena huecos. Si
    # cambiara o se sumara a una cita por título, una página de insumos del DQX
    # de la HUS0000565790 saldría como «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN…» al
    # lado de su hoja de gasto, que ya estaba bien citada.
    if alternativos and hallazgos:
        return hallazgos
    for documento in documentos:
        if documento not in hallazgos:
            por_archivo = _en_su_archivo(
                documento, leidos, cups, prefijos=prefijos, titulos=titulos
            )
            if por_archivo:
                hallazgos[documento] = por_archivo
    return hallazgos


def _hallazgo(archivo: str, indice: int, termino: str) -> dict:
    return {"archivo": archivo, "pagina": indice + 1, "termino": termino}


def es_del_tipo(nombre: str, prefijos: tuple[str, ...]) -> bool:
    """¿El archivo es de alguno de esos tipos de la Res. 2284/2023? Como lo
    clasifica el índice de soportes: el prefijo seguido de «_» o de espacio."""
    from pathlib import Path

    n = Path(str(nombre or "")).name.upper()
    return any(n.startswith(p + "_") or n.startswith(p + " ") for p in prefijos)


def _en_orden_de_busqueda(
    documento: str,
    leidos: list[tuple[str, list[str]]],
    propios: dict[str, tuple[str, ...]] | None,
    solo_en_los_propios: tuple[str, ...],
) -> list[list[tuple[str, list[str]]]]:
    """Los archivos donde se busca el documento, en tandas: sin `propios` (el
    bot), una sola, en el orden del índice; con ellos, primero los del archivo
    propio del documento y después los demás (o solo los propios)."""
    suyos = (propios or {}).get(documento, ())
    if not suyos:
        return [] if documento in solo_en_los_propios else [leidos]
    primero = [x for x in leidos if es_del_tipo(x[0], suyos)]
    if documento in solo_en_los_propios:
        return [primero]
    return [primero, [x for x in leidos if not es_del_tipo(x[0], suyos)]]


def prefijo_del_archivo(nombre: str) -> str:
    """«PDX_900006037_HUS1.PDF» → «PDX»; vacío si el nombre no tiene «_»."""
    from pathlib import Path

    nombre = Path(str(nombre)).name
    return nombre.split("_", 1)[0].strip().upper() if "_" in nombre else ""


def _en_su_archivo(
    documento: str,
    leidos: list[tuple[str, list[str]]],
    cups: str,
    prefijos: dict[str, tuple[str, ...]] = PREFIJOS_DE_LOS_DOCUMENTOS,
    titulos: dict[str, tuple[str, ...]] = TITULOS_DEL_DISPENSARIO,
) -> dict:
    """La primera página que nombra el CUPS en el archivo de ese documento según
    la Res. 2284/2023 y que `vale_por_el_archivo`; vacío si no hay."""
    prefijos_del_doc = prefijos.get(documento, ())
    junto = _sin_tildes(cups)
    if not prefijos_del_doc or not junto:
        return {}
    for nombre, planas in leidos:
        prefijo = prefijo_del_archivo(nombre)
        if prefijo not in prefijos_del_doc:
            continue
        for i, pagina in enumerate(planas):
            if junto in _plana(pagina) and vale_por_el_archivo(
                documento, planas, i, titulos=titulos
            ):
                return {**_hallazgo(nombre, i, prefijo), "por_el_archivo": True}
    return {}


def _titulos_de(pagina: str, titulos: dict[str, tuple[str, ...]] = TITULOS_DEL_DISPENSARIO) -> set:
    pagina = _plana(pagina)
    return {d for d, ts in titulos.items() if any(t in pagina for t in ts)}


def vale_por_el_archivo(
    documento: str,
    planas: list[str],
    i: int,
    titulos: dict[str, tuple[str, ...]] = TITULOS_DEL_DISPENSARIO,
) -> bool:
    """¿La página `i` se puede citar como `documento` por el tipo de archivo?

    No vale si trae el título de otro documento, ni si está dentro de una hoja
    de gasto: en el HUS la hoja de gasto lleva el título solo en su primera
    hoja (en el lote del 26-10, cada PDE lo trae en la página 1 y los códigos
    en las demás) y en el DQX va después de la descripción quirúrgica. Otro
    título más atrás no la descarta: en el PDX de la HUS0000568218,
    «DESCRIPCION QUIRURGICA» está en la página 9 y la 10 es el resultado (lo
    miró Yesid el 27-10).
    """
    if _titulos_de(planas[i], titulos) - {documento}:
        return False
    for j in range(i, -1, -1):
        antes = _titulos_de(planas[j], titulos)
        if antes:
            return documento in antes or HOJA_DE_GASTO not in antes
    return True


def como_se_hallo(hallazgo: dict) -> str:
    """Cómo se halló, en claro, para la hoja SOPORTES CITADOS y el diagnóstico."""
    if hallazgo.get("por_el_archivo"):
        return f"Archivo {hallazgo['termino']} de la Res. 2284/2023 y la página nombra el CUPS"
    return f"Título «{hallazgo['termino']}» en esa página"


# ─── «ANALIZAR GLOSA» (MP-13, 27-10-2026) ──────────────────────────────────
# Yesid: «sí, también quiero que la pantalla nombre el archivo y la página». Se
# busca con el mismo código del bot, con este catálogo (lo propuso Claude): los 8
# del bot, con el mismo nombre y los mismos títulos, y los 5 que solo tenía la
# frase del 03-09. No van «los RIPS» (son JSON: no tienen página) ni «la factura»
# (FACTURA ELECTRONICA sale en casi toda glosa y llenaría el escrito de «LA
# FACTURA OBRA EN…»). Los prefijos de la regla del tipo de archivo (citar una
# página sin título porque nombra el CUPS) son los 4 del bot, sin agregar ninguno.
DOCUMENTOS_DE_LA_PANTALLA: dict[str, tuple[str, ...]] = {
    **TERMINOS_DE_LOS_DOCUMENTOS,
    "LA EPICRISIS": ("EPICRISIS", "RESUMEN DE EGRESO", "RESUMEN DE HISTORIA CLINICA"),
    "EL FORMATO MIPRES": ("MIPRES",),
    "EL RÉCORD DE ANESTESIA": (
        "RECORD DE ANESTESIA",
        "REGISTRO DE ANESTESIA",
        "HOJA DE ANESTESIA",
    ),
    "EL CONSENTIMIENTO INFORMADO": ("CONSENTIMIENTO INFORMADO",),
    "EL CERTIFICADO DE AGOTAMIENTO DEL SOAT": (
        "CERTIFICADO DE AGOTAMIENTO",
        "CERTIFICACION DE AGOTAMIENTO",
        "AGOTAMIENTO DE LA COBERTURA",
    ),
}
TITULOS_DE_LA_PANTALLA = titulos_de(DOCUMENTOS_DE_LA_PANTALLA)

# Revisión en contra del 28-10-2026 (lo propuso Claude). La pantalla citaba como
# el documento cualquier página que trajera su nombre: «SE ENTREGA EPICRISIS» en
# la nota de egreso salía como «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…» y quitaba
# el «NO RADICAR»; con el EPI y el HEV en Y:, ganaba el HEV, que va antes en el
# índice; y «LA HISTORIA CLÍNICA» salía en el OPF por el encabezado de la hoja.
# Por eso, en la pantalla:
# - el término cuenta si abre un renglón de la página (`como_titulo`);
# - primero se busca en el archivo propio del documento, como lo clasifica el
#   índice de soportes (EPI_ es la epicrisis; DQX, PDX, HAM y OPF, los del bot),
#   y solo si ahí no está, en los demás;
# - la historia clínica se nombra solo en el HEV.
ARCHIVOS_PROPIOS_DE_LA_PANTALLA: dict[str, tuple[str, ...]] = {
    **PREFIJOS_DE_LOS_DOCUMENTOS,
    "LA EPICRISIS": ("EPI",),
    "LA HISTORIA CLÍNICA": ("HEV",),
}
SOLO_EN_SU_ARCHIVO: tuple[str, ...] = ("LA HISTORIA CLÍNICA",)
# El tipo con que el índice de soportes clasifica el archivo propio de cada
# documento (`soportes_autodiscovery_service.TIPOS_SOPORTE`; una prueba lo
# compara). Con él la pantalla sabe si lo citado es lo que exige la causal.
TIPO_DEL_INDICE: dict[str, str] = {
    "LA EPICRISIS": "epicrisis",
    "LA HISTORIA CLÍNICA": "historia_clinica",
    "EL REGISTRO DE ADMINISTRACIÓN": "hoja_administracion_medicamentos",
    "EL REPORTE DE RESULTADO": "pdx",
    "LA ORDEN MÉDICA": "otros_procedimientos",
}

# Topes de la lectura de Y:, por glosa. Se cambian con variables de entorno.
MAX_PDF_POR_GLOSA = 25
SEGUNDOS_DE_LECTURA = 10.0
TOPE_KB = 15 * 1024  # un PDF de más de 15 MB no se abre (el tamaño lo dice el índice)

SE_ESTA_ARMANDO = (
    "El índice de soportes se está armando: todavía no se sabe. Vuelva a analizar "
    "cuando la pantalla de Soportes diga que terminó."
)
NO_SE_PUDO_CONSULTAR = (
    "No se pudo consultar el servidor de radicación: el motor no sabe qué PDF tiene la factura."
)
NO_SE_ALCANZO = "No se alcanzaron a leer los PDF radicados de la factura: se acabó el tiempo."

# Yesid, 27-10-2026: la epicrisis que es una página titulada EPICRISIS dentro del
# HEV, sin archivo EPI, «Se quita, pero queda para revisar»: cuenta como la
# epicrisis para el «NO RADICAR», y la glosa queda para revisar esa página. Solo
# la epicrisis y solo dentro del HEV: lo demás no lo decidió. El HEV se reconoce
# como lo clasifica el índice de soportes: el nombre empieza por «HEV_» o «HEV ».
_LO_QUE_SUPLE = {"LA EPICRISIS": "epicrisis"}
_RE_ARCHIVO_HEV = re.compile(r"HEV[_ ]", re.IGNORECASE)


def _dentro_del_hev(documento: str, archivo) -> bool:
    """¿Es la epicrisis hallada dentro del HEV? Va «para revisar» (Yesid, 27-10)."""
    from pathlib import Path

    return documento in _LO_QUE_SUPLE and bool(_RE_ARCHIVO_HEV.match(Path(str(archivo or "")).name))


# Segunda revisión en contra del 28-10 (lo propuso Claude; decide Yesid): el
# formato MIPRES no tiene archivo propio en el índice de soportes. Hallado en una
# página titulada MIPRES de otro archivo (el OPF), el escrito lo nombra, pero va
# «para revisar», como la epicrisis del HEV, y el párrafo del Caso N no pide
# levantar la glosa con base en esa página. No suple nada para el «NO RADICAR».
_PARA_REVISAR_FUERA_DE_SU_ARCHIVO: tuple[str, ...] = ("EL FORMATO MIPRES",)


def _para_revisar(documento: str, archivo) -> bool:
    """¿Lo hallado se nombra «para revisar», y no como probado?"""
    if _dentro_del_hev(documento, archivo):
        return True
    return documento in _PARA_REVISAR_FUERA_DE_SU_ARCHIVO and not es_del_tipo(
        archivo, ARCHIVOS_PROPIOS_DE_LA_PANTALLA.get(documento, ())
    )


_RE_CODIGO_SO = re.compile(r"\bSO\d{2}")
_CANDADO_PYMUPDF = threading.Lock()


def esta_prendido() -> bool:
    """`GLOSA_NOMBRAR_SOPORTES=0` lo apaga: no se lee Y: ni se nombra nada."""
    return os.getenv("GLOSA_NOMBRAR_SOPORTES", "1").strip() != "0"


def _de_entorno(nombre: str, defecto: float) -> float:
    try:
        valor = float(os.getenv(nombre, "") or defecto)
        return valor if valor > 0 else defecto
    except ValueError:
        return defecto


def segundos_de_lectura() -> float:
    return _de_entorno("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", SEGUNDOS_DE_LECTURA)


def _nombrados(texto: str) -> tuple[str, ...]:
    u = _sin_tildes(texto)
    return tuple(
        d
        for d, terminos in DOCUMENTOS_DE_LA_PANTALLA.items()
        if any(_sin_tildes(t) in u for t in terminos)
    )


def hay_que_buscar(texto: str) -> bool:
    """¿La glosa nombra un documento del catálogo o trae un código SO? Si no, no
    se lee Y: (es un filtro barato, antes de saber el código principal)."""
    return bool(_nombrados(texto)) or bool(_RE_CODIGO_SO.search(_sin_tildes(texto)))


def documentos_que_busca_la_pantalla(texto: str, codigo: str) -> tuple:
    """`(documentos, alternativos, exige)` que se buscan para esta glosa, o `()`.

    - Los documentos que nombra la glosa, cada uno por su lado (como las
      plantillas del bot que no son el SOPORTE genérico).
    - Si no nombra ninguno y es una SO, el soporte genérico del bot (el
      resultado, la descripción quirúrgica, la hoja de gasto o la de
      administración, el que se halle, en una página que nombre el CUPS). No en
      las SO que piden otra cosa: la SO4201 pide la lista de precios y la SO61 el
      RIPS.
    - Cualquier otra glosa: nada.
    """
    nombrados = _nombrados(texto)
    if nombrados:
        return (nombrados, False, False)
    cod = _sin_tildes(codigo).replace(" ", "")
    if re.match(r"SO\d{2}", cod):
        from app.services.catalogo_glosas import soporte_que_el_motor_no_ve, soportes_que_pide

        if not soporte_que_el_motor_no_ve(cod) and "rips" not in soportes_que_pide(cod):
            return (SOPORTE_GENERICO, True, True)
    return ()


class SeAcaboElTiempo(Exception):
    """La lectura de un archivo llegó al plazo de la glosa antes de terminar."""


# Revisión en contra del 28-10-2026 (lo propuso Claude). Medido con un share lento:
# - la lectura iba en el ejecutor que comparte todo el motor (`asyncio.to_thread`):
#   el tope soltaba la espera, pero el hilo seguía leyendo, y ocho SO con un PDF
#   de 40 s dejaban a una TA, que no pide soportes, 23 s esperando turno;
# - en el masivo (`asyncio.run` por fila), al cerrar se esperaba ese hilo: el tope
#   no cortaba;
# - cinco glosas de la misma factura a la vez leían cuatro o cinco veces lo mismo;
# - la caché de 64 PDF no acertaba si el lote alternaba facturas, y sin tope de
#   tamaño guardaba unos 350 MB con historias largas.
# Por eso: un lector propio y pequeño, cada archivo por bloques mirando el reloj,
# las lecturas en curso del mismo archivo juntas, y la caché con tope en MB.
#
# Segunda revisión en contra del 28-10 (lo propuso Claude): con 2 hilos, y el
# plazo corriendo mientras la glosa esperaba en la fila, el masivo con 8 filas a
# la vez dejaba 4 de 8 glosas leyendo 0, 10 u 11 de sus 25 PDF, y ofrecían una
# epicrisis que sí estaba en Y:. Lo que protege al motor es que el lector vaya
# aparte, no que tenga 2 hilos. Ahora tiene tantos como la concurrencia más alta
# que lo llama (8, la del masivo), con un tope de lo leído que se tiene en
# memoria a la vez (`TOPE_EN_VUELO_MB`); el plazo de cada glosa empieza cuando su
# lectura arranca, y la espera en la fila tiene su propio tope.
BLOQUE_DE_LECTURA = 1024 * 1024
HILOS_DEL_LECTOR = 8
# Lo que se espera, además del plazo, a que el lector entregue: el último bloque
# y abrir el PDF (PyMuPDF no se puede cortar a la mitad).
MARGEN_DE_ESPERA = 5.0
# Lo que una glosa espera en la fila del lector a que le toque turno.
ESPERA_EN_LA_FILA = 10.0
TOPE_DE_LA_CACHE_MB = 64
# Lo leído del servidor que se tiene en memoria a la vez, entre todos los hilos
# del lector (por el tamaño que dice el índice). Uno solo más grande sí se lee.
TOPE_EN_VUELO_MB = 64
LECTORES_OCUPADOS = (
    "No se alcanzaron a leer los PDF radicados de la factura: las lecturas anteriores del "
    "servidor de radicación todavía no terminan."
)

_CANDADO_CACHE = threading.Lock()
_CACHE: "OrderedDict[tuple, tuple[tuple[str, ...], int]]" = OrderedDict()
_BYTES_EN_CACHE = 0
_EN_CURSO: dict[tuple, Future] = {}
_EN_MARCHA: dict[int, float] = {}
_LECTOR: list[ThreadPoolExecutor] = []
_VUELO = threading.Condition()
_BYTES_EN_VUELO = 0


def espera_en_la_fila() -> float:
    return _de_entorno("GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS", ESPERA_EN_LA_FILA)


def bytes_en_vuelo() -> int:
    """Lo leído del servidor que está en memoria ahora (para pruebas y diagnóstico)."""
    return _BYTES_EN_VUELO


def _reservar(peso: int, limite: float | None, reloj) -> None:
    """Espera a que lo leído en memoria deje lugar para `peso` bytes (o a que no
    haya nada en vuelo), sin pasar el plazo de la glosa."""
    global _BYTES_EN_VUELO
    tope = int(_de_entorno("GLOSA_NOMBRAR_SOPORTES_VUELO_MB", TOPE_EN_VUELO_MB) * 1024 * 1024)
    with _VUELO:
        while _BYTES_EN_VUELO and _BYTES_EN_VUELO + peso > tope:
            if limite is not None and reloj() > limite:
                raise SeAcaboElTiempo()
            _VUELO.wait(0.05)
        _BYTES_EN_VUELO += peso


def _soltar(peso: int) -> None:
    global _BYTES_EN_VUELO
    with _VUELO:
        _BYTES_EN_VUELO -= peso
        _VUELO.notify_all()


def _abrir(ruta: str):
    return open(ruta, "rb")


def _leer_bytes(ruta: str, limite: float | None = None, reloj=time.monotonic) -> bytes:
    """El archivo entero, leído por bloques de 1 MB. Si pasa el plazo (`limite`),
    para: un share lento no deja el hilo leyendo después de que la glosa se fue."""
    partes: list[bytes] = []
    with _abrir(ruta) as archivo:
        while True:
            if limite is not None and reloj() > limite:
                raise SeAcaboElTiempo()
            bloque = archivo.read(BLOQUE_DE_LECTURA)
            if not bloque:
                return b"".join(partes)
            partes.append(bloque)


def _tope_de_la_cache() -> int:
    return int(_de_entorno("GLOSA_NOMBRAR_SOPORTES_CACHE_MB", TOPE_DE_LA_CACHE_MB) * 1024 * 1024)


def _cuanto_pesa(planas: tuple[str, ...]) -> int:
    # El texto es ASCII (sin tildes): un byte por letra, más lo que pesa cada cadena.
    return sum(len(p) for p in planas) + 64 * (len(planas) + 1)


def _guardar(clave: tuple, planas: tuple[str, ...]) -> None:
    global _BYTES_EN_CACHE
    tope, peso = _tope_de_la_cache(), _cuanto_pesa(planas)
    if peso > tope:
        return
    with _CANDADO_CACHE:
        if clave in _CACHE:
            return
        _CACHE[clave] = (planas, peso)
        _BYTES_EN_CACHE += peso
        while _BYTES_EN_CACHE > tope and _CACHE:
            _, (_, viejo) = _CACHE.popitem(last=False)
            _BYTES_EN_CACHE -= viejo


def _planas_en_cache(
    ruta: str,
    tamano_kb: int,
    fecha_mod: float,
    *,
    limite: float | None = None,
    reloj=time.monotonic,
) -> tuple[str, ...]:
    """Las páginas del PDF (con sus renglones), de la caché si el archivo no cambió
    (misma ruta, mismo tamaño y misma fecha): las glosas de una misma factura no
    vuelven a leer el mismo PDF del servidor. Si otra glosa lo está leyendo, se
    espera a esa lectura en vez de hacer otra. Solo en memoria: nada va a disco.

    Un `OSError` sube y no se guarda: el archivo cuenta como «no se pudo abrir».
    `SeAcaboElTiempo` sube si se llega al plazo.
    """
    clave = (str(ruta), int(tamano_kb or 0), float(fecha_mod or 0))
    while True:
        with _CANDADO_CACHE:
            if clave in _CACHE:
                _CACHE.move_to_end(clave)
                return _CACHE[clave][0]
            en_curso = _EN_CURSO.get(clave)
            duenio = en_curso is None
            if duenio:
                en_curso = _EN_CURSO[clave] = Future()
        if duenio:
            break
        espera = None if limite is None else limite - reloj()
        if espera is not None and espera <= 0:
            raise SeAcaboElTiempo()
        try:
            return en_curso.result(timeout=espera)
        except SeAcaboElTiempo:
            continue  # al que leía se le acabó su plazo: si queda tiempo, se lee aquí
        except FuturesTimeout as e:
            # Desde Python 3.11 es el mismo `TimeoutError` del share (un OSError).
            # Si la lectura ya terminó, el error es del servidor: «no se pudo
            # abrir», como para el que leía (segunda revisión del 28-10).
            if en_curso.done():
                raise
            raise SeAcaboElTiempo() from e
    peso = max(1, int(tamano_kb or 0)) * 1024
    try:
        _reservar(peso, limite, reloj)
        try:
            datos = _leer_bytes(ruta, limite=limite, reloj=reloj)
            # PyMuPDF no promete ser seguro con hilos, y un lote analiza varias
            # glosas a la vez: se abre un PDF a la vez (lo propuso Claude, 27-10).
            with _CANDADO_PYMUPDF:
                planas = tuple(paginas_con_renglones(datos))
        finally:
            _soltar(peso)
    except BaseException as e:
        with _CANDADO_CACHE:
            _EN_CURSO.pop(clave, None)
        en_curso.set_exception(e)
        raise
    _guardar(clave, planas)
    with _CANDADO_CACHE:
        _EN_CURSO.pop(clave, None)
    en_curso.set_result(planas)
    return planas


def bytes_en_cache() -> int:
    """Cuánto ocupa la caché de páginas (para las pruebas y el diagnóstico)."""
    return _BYTES_EN_CACHE


def limpiar_cache() -> None:
    global _BYTES_EN_CACHE
    with _CANDADO_CACHE:
        _CACHE.clear()
        _BYTES_EN_CACHE = 0


def _lector() -> ThreadPoolExecutor:
    with _CANDADO_CACHE:
        if not _LECTOR:
            _LECTOR.append(
                ThreadPoolExecutor(max_workers=HILOS_DEL_LECTOR, thread_name_prefix="soportes-y")
            )
        return _LECTOR[0]


def _leer_en_el_lector(numero_factura: str, tope: float, fila_hasta: float, avisar) -> dict:
    """En el hilo del lector. El plazo de la glosa empieza aquí, cuando su lectura
    arranca, no cuando entró a la fila (segunda revisión del 28-10)."""
    avisar()
    ahora = time.monotonic()
    if ahora > fila_hasta:
        return sin_leer(LECTORES_OCUPADOS)  # la glosa ya se fue de la fila
    limite = ahora + tope
    ficha = object()
    with _CANDADO_CACHE:
        _EN_MARCHA[id(ficha)] = limite
    try:
        return leer_los_radicados(numero_factura, limite=limite)
    finally:
        with _CANDADO_CACHE:
            _EN_MARCHA.pop(id(ficha), None)


async def leer_sin_estorbar(numero_factura: str) -> dict:
    """`leer_los_radicados` en el lector propio del módulo, con su plazo.

    No usa el ejecutor que comparte el motor: una lectura lenta de Y: no le quita
    hilos a las demás glosas, y `asyncio.run` (el masivo) no la espera al cerrar.
    Se espera en la fila hasta `ESPERA_EN_LA_FILA`, y desde que la lectura
    arranca, su plazo más el margen. Si los lectores siguen ocupados con lecturas
    que ya pasaron su plazo (el share no contesta), no se espera en la fila: se
    dice que no se alcanzó a leer.
    """
    tope = segundos_de_lectura()
    tope_fila = espera_en_la_fila()
    ahora = time.monotonic()
    with _CANDADO_CACHE:
        colgados = sum(1 for lim in _EN_MARCHA.values() if lim + MARGEN_DE_ESPERA < ahora)
    if colgados >= HILOS_DEL_LECTOR:
        logger.warning(
            f"[SOPORTES-PAGINAS] factura {numero_factura}: no se leyó Y:, los lectores siguen "
            "ocupados con lecturas que pasaron su plazo"
        )
        return sin_leer(LECTORES_OCUPADOS)
    loop = asyncio.get_running_loop()
    arranco = asyncio.Event()

    def avisar() -> None:
        try:
            loop.call_soon_threadsafe(arranco.set)
        except RuntimeError:  # el lazo de la glosa ya cerró: la glosa se fue
            pass

    futuro = loop.run_in_executor(
        _lector(), _leer_en_el_lector, numero_factura, tope, ahora + tope_fila, avisar
    )
    try:
        await asyncio.wait_for(arranco.wait(), timeout=tope_fila)
    except asyncio.TimeoutError:
        futuro.cancel()  # si todavía no arrancó, ya no arranca
        logger.warning(
            f"[SOPORTES-PAGINAS] factura {numero_factura}: no se leyó Y:, esperó turno "
            f"{tope_fila:g} s"
        )
        return sin_leer(LECTORES_OCUPADOS)
    try:
        return await asyncio.wait_for(futuro, timeout=tope + MARGEN_DE_ESPERA)
    except asyncio.TimeoutError:
        logger.warning(
            f"[SOPORTES-PAGINAS] factura {numero_factura}: no se alcanzaron a leer en "
            f"{tope + MARGEN_DE_ESPERA:g} s"
        )
        return sin_leer()


def _vacio(motivo: str | None = None, nombres: list[str] | None = None) -> dict:
    """Sin nada leído. `nombres`: los PDF que el índice tiene de la factura, o None
    si no se sabe (el índice no se pudo consultar, se está armando, no hubo tiempo)."""
    return {
        "leidos": [],
        "en_el_servidor": 0,
        "sin_texto": 0,
        "sin_leer": 0,
        "motivo": motivo,
        "nombres": nombres,
    }


def sin_leer(motivo: str = NO_SE_ALCANZO) -> dict:
    """Lo que queda cuando la lectura no terminó: nada leído, con su motivo."""
    return _vacio(motivo)


def leer_los_radicados(
    numero_factura: str, *, reloj=time.monotonic, limite: float | None = None
) -> dict:
    """Las páginas de los PDF de la factura que tiene el índice de Y:.

    Devuelve `{"leidos": [(nombre real, páginas)], "en_el_servidor": n,
    "sin_texto": k, "sin_leer": m, "motivo": str | None, "nombres": [todos los
    PDF del índice, leídos o no]}`. Primero los PDF que
    nombran la factura, en el orden del índice (factura electrónica, historia…),
    y después los compartidos de la carpeta del lote. Con topes: 25 PDF, 15 MB
    por archivo y 10 s, o hasta `limite` (en el reloj de `reloj`), que se revisa
    entre archivo y archivo y, dentro de cada archivo, entre bloque y bloque.
    «Todavía no sé» no es «no está»: si el índice se está armando, lo dice. Nunca
    guarda ni imprime el texto de las páginas; el registro lleva solo los conteos y
    los segundos.
    """
    inicio = reloj()
    if limite is None:
        limite = inicio + segundos_de_lectura()
    try:
        from app.services.soportes_autodiscovery_service import get_indexer, normalizar_factura

        indice = get_indexer()
        entradas = indice.lookup(numero_factura, auto_rebuild=False) or []
    except Exception as e:  # noqa: BLE001 — sin índice se dice, no se inventa
        logger.debug(f"[SOPORTES-PAGINAS] índice no consultable: {type(e).__name__}")
        return _vacio(NO_SE_PUDO_CONSULTAR)
    if not entradas:
        try:
            if indice.stats().get("construyendo"):
                return _vacio(SE_ESTA_ARMANDO)
        except Exception:  # noqa: BLE001 — sin estado, se sigue como antes
            pass
        return _vacio(nombres=[])

    from pathlib import Path

    digitos = normalizar_factura(numero_factura)
    pdfs: list[dict] = []
    rutas: set[str] = set()
    nombres: set[str] = set()
    for s in entradas:
        if not isinstance(s, dict):
            continue
        ruta = str(s.get("ruta") or "").strip()
        nombre = str(s.get("nombre_archivo") or "").strip() or Path(ruta).name
        extension = str(s.get("extension") or Path(nombre).suffix.lstrip(".")).lower()
        if extension != "pdf" or not ruta:
            continue
        # El índice puede traer el mismo archivo dos veces (GL-4677).
        if ruta in rutas or nombre.upper() in nombres:
            continue
        rutas.add(ruta)
        nombres.add(nombre.upper())
        pdfs.append({**s, "ruta": ruta, "nombre_archivo": nombre})
    pdfs.sort(key=lambda s: 0 if digitos and digitos in s["nombre_archivo"] else 1)

    salida = _vacio(nombres=[s["nombre_archivo"] for s in pdfs])
    total = salida["en_el_servidor"] = len(pdfs)
    max_pdf = int(_de_entorno("GLOSA_NOMBRAR_SOPORTES_MAX_PDF", MAX_PDF_POR_GLOSA))
    tope_s = segundos_de_lectura()
    razones: list[str] = []
    pesados = no_abiertos = 0
    for i, s in enumerate(pdfs):
        if i >= max_pdf:
            salida["sin_leer"] += total - i
            razones.append(f"el tope es de {max_pdf} PDF por glosa")
            break
        if reloj() > limite:
            salida["sin_leer"] += total - i
            razones.append(f"se acabó el tiempo de lectura ({tope_s:g} s)")
            break
        try:
            kb = int(s.get("tamano_kb") or 0)
            fecha = float(s.get("fecha_mod") or 0)
        except (TypeError, ValueError):
            kb, fecha = 0, 0.0
        if kb > TOPE_KB:
            salida["sin_leer"] += 1
            pesados += 1
            continue
        try:
            planas = _planas_en_cache(s["ruta"], kb, fecha, limite=limite, reloj=reloj)
        except SeAcaboElTiempo:
            salida["sin_leer"] += total - i
            razones.append(f"se acabó el tiempo de lectura ({tope_s:g} s)")
            break
        except OSError:
            salida["sin_leer"] += 1
            no_abiertos += 1
            continue
        if not any(p.strip() for p in planas):
            salida["sin_texto"] += 1
            continue
        salida["leidos"].append((s["nombre_archivo"], list(planas)))
    if pesados:
        razones.append(f"{pesados} {'pesa' if pesados == 1 else 'pesan'} más de 15 MB")
    if no_abiertos:
        razones.append(
            f"{no_abiertos} no se {'pudo' if no_abiertos == 1 else 'pudieron'} abrir en el servidor"
        )
    if razones:
        salida["motivo"] = (
            f"Se leyeron {total - salida['sin_leer']} de {total} PDF radicados de la "
            f"factura: {'; '.join(razones)}."
        )
    segundos = f"{reloj() - inicio:.1f}".replace(".", ",")
    logger.info(
        f"[SOPORTES-PAGINAS] factura {numero_factura}: {total} PDF, "
        f"{total - salida['sin_leer']} leídos, {salida['sin_texto']} sin texto, {segundos} s"
    )
    return salida


def _cita(documento: str, hallazgo: dict | None) -> dict:
    if hallazgo:
        return {
            "documento": documento,
            "tipo": TIPO_DEL_INDICE.get(documento),
            "hallado": True,
            "para_revisar": _para_revisar(documento, hallazgo["archivo"]),
            "archivo": hallazgo["archivo"],
            "pagina": int(hallazgo["pagina"]),
            "como_se_hallo": como_se_hallo(hallazgo),
            "oracion": oracion_de_un_hallazgo(documento, hallazgo),
        }
    return {
        "documento": documento,
        "tipo": TIPO_DEL_INDICE.get(documento),
        "hallado": False,
        "para_revisar": False,
        "archivo": None,
        "pagina": None,
        "como_se_hallo": None,
        "oracion": oracion_que_ofrece([documento]),
    }


def ubicar_para_la_pantalla(
    texto: str, codigo: str, radicados: dict | None, cups: str = ""
) -> dict | None:
    """Dónde está cada soporte que pide la glosa, con la forma de
    `schemas.SoportesCitados`; None si la glosa no pide documentos o no se leyó
    Y:. Solo cálculo: los PDF ya se leyeron (`leer_los_radicados`)."""
    if not radicados:
        return None
    busca = documentos_que_busca_la_pantalla(texto, codigo)
    if not busca:
        return None
    documentos, alternativos, exige = busca
    leidos = list(radicados.get("leidos") or [])
    hallazgos = ubicar_en_los_pdf(
        documentos,
        leidos,
        cups or "",
        alternativos=alternativos,
        exige=exige,
        terminos=DOCUMENTOS_DE_LA_PANTALLA,
        titulos=TITULOS_DE_LA_PANTALLA,
        como_titulo=True,
        propios=ARCHIVOS_PROPIOS_DE_LA_PANTALLA,
        solo_en_los_propios=SOLO_EN_SU_ARCHIVO,
    )
    citas = [_cita(d, hallazgos[d]) for d in documentos if hallazgos.get(d)]
    if alternativos:
        if not citas:
            citas.append(_cita(SOPORTE_ESPECIFICO, None))
    else:
        citas += [_cita(d, None) for d in documentos if not hallazgos.get(d)]
    en_el_servidor = int(radicados.get("en_el_servidor") or 0)
    # Los PDF de la factura en Y: (leídos o no), para «Solo se nombra lo de Y:»
    # por el archivo (segunda revisión del 28-10); None si no se sabe.
    nombres = radicados.get("nombres") if "nombres" in radicados else None
    if nombres is None and leidos:
        nombres = [n for n, _ in leidos]
    return {
        "pdf_en_el_servidor": en_el_servidor,
        "pdf_leidos": max(0, en_el_servidor - int(radicados.get("sin_leer") or 0)),
        "pdf_sin_texto": int(radicados.get("sin_texto") or 0),
        "motivo": radicados.get("motivo"),
        "citas": citas,
        "archivos_en_y": None if nombres is None else list(nombres),
    }


def _halladas(ubicacion: dict | None) -> list[dict]:
    return [c for c in (ubicacion or {}).get("citas") or [] if c.get("hallado")]


def _no_halladas(ubicacion: dict | None) -> list[dict]:
    return [c for c in (ubicacion or {}).get("citas") or [] if not c.get("hallado")]


def instruccion_para_la_ia(ubicacion: dict) -> str:
    """El dato para la IA: la oración exacta de cada documento (la de P-117 si se
    halló y la de MG-02 si no). Sin esto, la IA ofrecería un documento que Python
    sí halló y el escrito se contradiría."""
    halladas, faltan = _halladas(ubicacion), _no_halladas(ubicacion)
    lineas: list[str] = []
    if halladas:
        lineas.append(
            "═══ DÓNDE ESTÁ CADA SOPORTE QUE PIDE LA GLOSA (lo halló el motor en los PDF "
            "radicados con la factura) ═══"
        )
        lineas.append("Escriba en el argumento, TAL CUAL, sin cambiar el archivo ni la página:")
        lineas += [f"  · {c['oracion']}" for c in halladas]
        lineas.append(
            "No diga que se anexa, se adjunta o se aporta: se nombra. No lo ofrezca: ya está radicado."
        )
    if faltan:
        if not halladas:
            lineas.append(
                "═══ LOS SOPORTES QUE PIDE LA GLOSA (el motor NO los halló en los PDF radicados "
                "con la factura) ═══"
            )
        lineas.append(
            "Lo que el motor NO halló se ofrece con esta oración, tal cual (no diga que está "
            "en el expediente):"
        )
        lineas.append(f"  · {oracion_que_ofrece([c['documento'] for c in faltan])}")
    lineas.append("═══")
    return "\n".join(lineas)


def paginas_como_evidencia(ubicacion: dict | None) -> str:
    """Un renglón por página hallada, para el revisor de citas: así esa página no
    sale como «FOLIO INVENTADO» (la ubicó el motor, no la IA)."""
    return "\n".join(
        f"PÁGINA {c['pagina']} DEL ARCHIVO {str(c['archivo']).upper()} "
        "(la ubicó el motor en los PDF radicados)"
        for c in _halladas(ubicacion)
    )


def _oraciones(texto: str) -> list[str]:
    return [o for o in re.split(r"(?<=[.;])\s+", _sin_tildes(texto)) if o]


def _sin_articulo(nombre: str) -> str:
    return re.sub(r"^(LA|EL|LAS|LOS)\s+", "", _sin_tildes(nombre))


def _archivo_comparable(nombre) -> str:
    """El nombre del archivo para comparar: en mayúsculas, sin tildes, sin comillas
    y sin «.PDF», con el espacio, el guion y el guion bajo como iguales («EPI
    900006037 HUS1» y «"EPI-900006037-HUS1.PDF"» son «EPI_900006037_HUS1.PDF»)."""
    n = re.sub(r"[\"'`]", " ", _sin_tildes(str(nombre or "")))
    n = re.sub(r"[_\-]", " ", n).strip()
    n = re.sub(r"\s*\.\s*PDF$", "", n)
    return re.sub(r"\s+", " ", n).strip()


def _comparable(texto: str) -> str:
    """El escrito para buscar en él: sin tildes, sin comillas, y el guion y el
    guion bajo como espacios."""
    return re.sub(r"[_\-]", " ", re.sub(r"[\"'`]", "", _sin_tildes(texto)))


_PAGINA_N = r"(?:PAGINA|PAG\.?|FOLIO)\s*(?:NO\.?\s*)?"
# Palabras tras las que un punto no cierra la frase («PÁG. 7», «N.° 3», «ART. 5»).
_ABREVIATURAS = frozenset("PAG N NO NRO NUM ART ARTS DR DRA SR SRA INC LIT PAR".split())
_RE_SIGNO = re.compile(r"\.(?=\s|$)|[;\n<>]")


def _es_fin(texto: str, m: re.Match) -> bool:
    if m.group() != ".":
        return True
    antes = re.search(r"([^\W\d_]+)\Z", texto[max(0, m.start() - 12) : m.start()])
    return not (antes and _sin_tildes(antes.group(1)) in _ABREVIATURAS)


def _fin_de_frase(texto: str, desde: int) -> int:
    """Dónde termina la frase que sigue a `desde`, con su punto. Un punto dentro de
    un número («2.5.3.4.2.4»), de un nombre («.PDF») o tras una abreviatura
    («PÁG. 7») no la termina."""
    for m in _RE_SIGNO.finditer(texto, desde):
        if _es_fin(texto, m):
            return m.end() if m.group() in ".;" else m.start()
    return len(texto)


def _inicio_de_frase(texto: str, hasta: int) -> int:
    """Dónde empieza la frase que contiene la posición `hasta`."""
    inicio = 0
    for m in _RE_SIGNO.finditer(texto, 0, hasta):
        if _es_fin(texto, m):
            inicio = m.end()
    return inicio


def _nombres_del_documento(documento: str) -> tuple[str, ...]:
    """Cómo se puede nombrar el documento en el escrito: su nombre sin artículo y
    sus títulos del catálogo («EPICRISIS», «RESUMEN DE EGRESO»…)."""
    return (_sin_articulo(documento),) + tuple(
        _sin_tildes(t) for t in DOCUMENTOS_DE_LA_PANTALLA.get(documento, ())
    )


def _nombra_al_documento(frase_comparable: str, documento: str) -> bool:
    return any(
        re.search(rf"\b{re.escape(n)}\b", frase_comparable)
        for n in _nombres_del_documento(documento)
    )


def _ya_lo_nombra(texto_comparable: str, cita: dict) -> bool:
    """¿El escrito ya dice que ESE documento está en ese archivo y esa página?
    Acepta lo que la IA suele cambiar de la oración: minúsculas, sin «.PDF»,
    espacios o guiones en vez de guiones bajos, comillas, «PÁG. 7» o «EN EL FOLIO
    7 DEL ARCHIVO …» (revisión del 28-10: con esas formas el escrito traía la cita
    dos veces). Con otra página, no. Y desde la segunda revisión, el nombre del
    documento tiene que ir en la misma frase: nombrar esa hoja para otra cosa
    («TAL COMO CONSTA EN EL ARCHIVO HEV_…, PÁGINA 4, EL PACIENTE EGRESÓ…») no es
    decir que ahí está la epicrisis."""
    archivo = re.escape(_archivo_comparable(cita["archivo"])).replace(r"\ ", r"\s+")
    nombre = rf"ARCHIVO\s+{archivo}(?:\s*\.\s*PDF)?\b"
    pagina = rf"\b{_PAGINA_N}{int(cita['pagina'])}\b"
    for patron in (rf"{nombre}[^.;]{{0,40}}?{pagina}", rf"{pagina}[^.;]{{0,40}}?{nombre}"):
        for m in re.finditer(patron, texto_comparable):
            frase = texto_comparable[
                _inicio_de_frase(texto_comparable, m.start()) : _fin_de_frase(
                    texto_comparable, m.end()
                )
            ]
            if _nombra_al_documento(frase, cita["documento"]):
                return True
    return False


def _lo_ofrece(oraciones: list[str], documento: str) -> bool:
    if documento == SOPORTE_ESPECIFICO:
        nombres = ["SOPORTE ESPECIFICO"] + [_sin_articulo(d) for d in SOPORTE_GENERICO]
    else:
        nombres = [_sin_articulo(documento)]
    return any("A DISPOSICION" in o and any(n in o for n in nombres) for o in oraciones)


# Lo que dice dónde obra un soporte: «… OBRA(N) EN …», con un archivo y una
# página en la misma frase («ARCHIVO X, PÁGINA n», «FOLIO n DEL ARCHIVO X»,
# «PÁGINAS 3 Y 4», «PÁGINA N.° 3»), con o sin «DE LOS SOPORTES RADICADOS…».
_RE_OBRA = re.compile(r"\bOBRAN?\s+EN\b", re.IGNORECASE)
_RE_ARCHIVO = re.compile(
    r"\bARCHIVO\s+(?P<nombre>[^,;\n<>]+?)(?=\s*[,;]|\s+(?:P[ÁA]GINAS?|P[ÁA]G\b|FOLIOS?|HOJAS?"
    r"|DE\s+LOS\s+SOPORTES|RADICAD)|\.(?:\s|$)|$)",
    re.IGNORECASE,
)
_RE_PAGINA = re.compile(
    r"\b(?:P[ÁA]GINAS?|P[ÁA]G\.?|FOLIOS?|HOJAS?)\s*(?:N(?:O|RO|UM)?\.?\s*[°º]?\s*)?(?P<n>\d+)",
    re.IGNORECASE,
)
_RE_RADICADOS = re.compile(r"\bRADICAD[OA]S?\b", re.IGNORECASE)
_ANTES_DEL_DOCUMENTO = frozenset(
    "LA EL LOS LAS SU SUS DICHO DICHA DICHOS DICHAS ESTE ESTA ESTOS ESTAS ESE ESA ESOS ESAS".split()
)


def _parece_un_archivo(nombre: str) -> bool:
    """«SOPORTES.PDF», «EPI_900006037_HUS1» o «EPI 900006037 HUS1»; no «DE LA
    ENTIDAD» ni «CLÍNICO DEL PACIENTE»."""
    n = _sin_tildes(nombre)
    return bool(re.search(r"\.\s*PDF\b|_|\b[A-Z]{2,6}[\s-]+\d{6,}", n))


def _documentos_del_sujeto(sujeto: str) -> list[str]:
    s = _comparable(sujeto)
    return [d for d in DOCUMENTOS_DE_LA_PANTALLA if _nombra_al_documento(s, d)]


def _inicio_del_sujeto(texto: str, obra: int) -> int:
    """Dónde empieza el documento que «OBRA»: desde el nombre del documento del
    catálogo («LA EPICRISIS», «EL FORMATO MIPRES») que va justo antes, sin cruzar
    una coma, un punto y coma, dos puntos ni el fin de la frase anterior (un punto
    dentro de «2.5.3.4.2.4» no la termina). Así no se toca la cláusula legal que
    va antes. Sin documento del catálogo, el artículo o demostrativo más cercano
    («DICHO SOPORTE»); sin eso, «OBRA»."""
    corte = _inicio_de_frase(texto, obra)
    previo = texto[corte:obra]
    k = max(previo.rfind(","), previo.rfind(";"), previo.rfind(":"))
    if k >= 0:
        corte += k + 1
    palabras = [(corte + m.start(), m.group()) for m in re.finditer(r"\S+", texto[corte:obra])]
    palabras = palabras[-12:]
    for i, (ini, _) in enumerate(palabras):
        resto = _comparable(texto[ini:obra]).strip()
        if any(
            re.match(rf"{re.escape(n)}\b", resto)
            for d in DOCUMENTOS_DE_LA_PANTALLA
            for n in _nombres_del_documento(d)
        ):
            if i and _sin_tildes(palabras[i - 1][1]) in _ANTES_DEL_DOCUMENTO:
                return palabras[i - 1][0]
            return ini
    for ini, palabra in reversed(palabras[-4:]):
        if _sin_tildes(palabra) in _ANTES_DEL_DOCUMENTO:
            return ini
    return obra


def _cambiar_tramo(texto: str, ini: int, fin: int, nuevo: str) -> tuple[str, int]:
    """El texto con `nuevo` en lugar de [ini, fin), y dónde sigue la búsqueda. Si
    se quita una frase que cerraba la oración, lo de antes cierra con punto, sin
    la coma o la «Y» que quedaría colgando."""
    izquierda, derecha = texto[:ini], texto[fin:]
    if nuevo:
        izq = izquierda if not izquierda or izquierda[-1].isspace() else izquierda + " "
        der = derecha if not derecha or derecha[0].isspace() else " " + derecha
        return izq + nuevo + der, len(izq) + len(nuevo)
    izquierda = izquierda.rstrip()
    if texto[ini:fin].rstrip().endswith((".", ";")):
        izquierda = re.sub(
            r"(?:\s*[,;:]|\s+(?:Y|E|O|U|NI|QUE))+$", "", izquierda, flags=re.IGNORECASE
        ).rstrip()
        if izquierda and izquierda[-1] not in ".;:!?":
            izquierda += "."
    derecha = derecha.lstrip()
    if izquierda and derecha:
        return izquierda + " " + derecha, len(izquierda) + 1
    return izquierda or derecha, len(izquierda)


def _corregir_las_frases(argumento: str, ubicacion: dict) -> tuple[str, list[str], list[str]]:
    """El escrito con cada frase que dice dónde obra un soporte comprobada contra
    lo que halló el motor en Y:, sus notas, y las oraciones que puso el motor.

    «Solo se nombra lo de Y:» (Yesid, 27-10-2026): solo el motor sabe qué está en
    Y: y en qué página. Una frase de la IA con un archivo y una página que no son
    un hallazgo del motor para ese documento (el PDF subido con el «+», otra
    página, otro documento) se cambia en su sitio por la oración del motor, si el
    motor halló ese documento; si no, se quita solo ese tramo. Lo que va antes en
    la oración (la norma, el artículo) no se toca (segunda revisión del 28-10:
    quitar desde el punto anterior se llevaba «ARTÍCULO 2.5.3.4.2.4» y la Ley
    1438). Se juzga por el archivo y la página, no por la forma exacta.
    """
    halladas = _halladas(ubicacion)
    por_lugar: dict[tuple[str, int], list[str]] = {}
    for c in halladas:
        por_lugar.setdefault((_archivo_comparable(c["archivo"]), int(c["pagina"])), []).append(
            c["documento"]
        )
    notas: list[str] = []
    puestas: list[str] = []
    texto, pos = argumento, 0
    while True:
        m = _RE_OBRA.search(texto, pos)
        if not m:
            break
        fin = _fin_de_frase(texto, m.end())
        pos = fin
        tramo = texto[m.start() : fin]
        a, p = _RE_ARCHIVO.search(tramo), _RE_PAGINA.search(tramo)
        if not a or not p:
            continue
        archivo, pagina = a.group("nombre").strip(), int(p.group("n"))
        if not (_parece_un_archivo(archivo) or _RE_RADICADOS.search(tramo)):
            continue  # «EL CONTRATO OBRA EN EL ARCHIVO DE LA ENTIDAD, FOLIO 12»
        ini = max(_inicio_del_sujeto(texto, m.start()), 0)
        sujeto = texto[ini : m.start()].strip()
        nombrados = _documentos_del_sujeto(sujeto)
        ahi = por_lugar.get((_archivo_comparable(archivo), pagina))
        if ahi is not None and (not nombrados or set(nombrados) & set(ahi)):
            continue  # es lo que halló el motor
        cita = next((c for c in halladas if c["documento"] in nombrados), None)
        resto = _comparable(texto[:ini] + " " + texto[fin:])
        quien = sujeto or "un soporte"
        if cita and not _ya_lo_nombra(resto, cita):
            texto, pos = _cambiar_tramo(texto, ini, fin, cita["oracion"])
            puestas.append(cita["oracion"])
            notas.append(
                f"Cambié en el escrito la frase que decía que {quien} obra en el archivo "
                f"{archivo}, página {pagina}: el motor halló {cita['documento']} en "
                f"{cita['archivo']}, página {cita['pagina']}, de los PDF radicados en Y:, y "
                "solo se nombra lo de Y:. Lo que va antes en esa oración no se tocó."
            )
            continue
        texto, pos = _cambiar_tramo(texto, ini, fin, "")
        notas.append(
            f"Quité del escrito una frase que decía que {quien} obra en el archivo {archivo}, "
            f"página {pagina}: el motor no lo halló así en los PDF radicados en Y:, y solo se "
            "nombra lo de Y:. Si el soporte está, nómbrelo con su archivo y su página antes de "
            "radicar."
        )
    return texto, notas + _otros_archivos(texto, ubicacion), puestas


def _otros_archivos(texto: str, ubicacion: dict) -> list[str]:
    """La nota «Revise» de cada archivo con página que nombra el escrito sin decir
    que algo «obra» ahí, y que no está entre los PDF de la factura en Y: («TAL COMO
    CONSTA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, …»). No se quita: es una frase
    de la IA sobre otra cosa, y quitar solo el archivo la dejaría coja."""
    en_y = ubicacion.get("archivos_en_y")
    if en_y is None:
        return []  # no se sabe qué hay en Y:
    conocidos = {_archivo_comparable(n) for n in en_y}
    notas: list[str] = []
    vistos: set[str] = set()
    for a in _RE_ARCHIVO.finditer(texto):
        archivo = a.group("nombre").strip()
        clave = _archivo_comparable(archivo)
        if clave in conocidos or clave in vistos or not _parece_un_archivo(archivo):
            continue
        frase = texto[_inicio_de_frase(texto, a.start()) : _fin_de_frase(texto, a.end())]
        p = _RE_PAGINA.search(frase)
        if not p:
            continue
        vistos.add(clave)
        notas.append(
            f"El escrito nombra el archivo {archivo}, página {p.group('n')}, que no está entre "
            "los PDF radicados de la factura en Y:, y solo se nombra lo de Y:. Quite esa "
            "referencia, o cámbiela por la de un PDF radicado, antes de radicar."
        )
    return notas


def _por_que_no_se_hallo(ubicacion: dict) -> str:
    partes: list[str] = []
    en_el_servidor = int(ubicacion.get("pdf_en_el_servidor") or 0)
    sin_texto = int(ubicacion.get("pdf_sin_texto") or 0)
    motivo = ubicacion.get("motivo")
    if not en_el_servidor and not motivo:
        partes.append("La factura no tiene PDF en el servidor de radicación.")
    if sin_texto:
        partes.append(
            "1 de los PDF radicados es escaneado y no da página."
            if sin_texto == 1
            else f"{sin_texto} de los {en_el_servidor} PDF radicados son escaneados y no dan página."
        )
    if motivo:
        partes.append(str(motivo))
    return " ".join(partes)


def no_se_busco(ubicacion: dict | None) -> bool:
    """¿No se alcanzó a buscar en ningún PDF? (el índice armándose, el servidor
    caído, el tiempo agotado). «Todavía no sé» no es «no está» (09-09)."""
    u = ubicacion or {}
    return bool(u.get("motivo")) and not int(u.get("pdf_leidos") or 0)


def nota_para_revisar(cita: dict) -> str:
    """La nota «Revise» de lo que se nombró «para revisar»: la epicrisis dentro
    de la historia clínica (Yesid, 27-10-2026, «queda para revisar») o el MIPRES
    en otro archivo (segunda revisión del 28-10)."""
    cual = _sin_tildes(cita["documento"]).lower()
    if _dentro_del_hev(str(cita.get("documento") or ""), cita.get("archivo")):
        return (
            f"El escrito nombra {cita['documento']} en una página de la historia clínica "
            f"({cita['archivo']}, página {cita['pagina']}). Abra esa página y compruebe que es "
            f"{cual} de esta atención antes de radicar."
        )
    return (
        f"El escrito nombra {cita['documento']} en una página de otro archivo "
        f"({cita['archivo']}, página {cita['pagina']}): en el servidor no hay un archivo propio "
        f"de {cual}. Abra esa página y compruebe que es {cual} de esta atención antes de "
        "radicar. Mientras nadie la mire, el motor no pide levantar la glosa con base en esa "
        "página."
    )


def con_las_citas(argumento: str, ubicacion: dict | None, poner=None) -> tuple[str, list[str]]:
    """El escrito con la garantía de P-117 y las notas para el auditor (lo mismo
    de `poner_las_citas`, sin la lista de lo que puso el motor)."""
    texto, notas, _ = poner_las_citas(argumento, ubicacion, poner)
    return texto, notas


def poner_las_citas(
    argumento: str, ubicacion: dict | None, poner=None
) -> tuple[str, list[str], list[str]]:
    """El escrito con la garantía de P-117, las notas para el auditor y las
    oraciones que puso el motor (para los frenos que juzgan lo que escribió la
    IA: `sin_el_parrafo`; segunda revisión del 28-10, se miden sobre el escrito
    ya corregido).

    - Lo hallado: si el escrito no lo nombra ya con su archivo y su página, se le
      pone la oración (con `poner`, antes de la petición; si no, al final).
    - Lo no hallado: si el escrito no lo ofrece ya, se le pone la frase de MG-02,
      y la nota «Revise» pide buscarlo antes de radicar.
    - Si el escrito ofrece algo que sí se halló, no se reescribe: queda la nota.
    - Una frase de la IA que dice dónde obra un soporte, con un archivo y una
      página que no son un hallazgo del motor en Y:, se cambia en su sitio por la
      oración del motor o se quita solo ese tramo, con su nota («Solo se nombra
      lo de Y:», Yesid, 27-10-2026; `_corregir_las_frases`).
    - Lo hallado dentro de la historia clínica (la epicrisis en el HEV) va a
      «Revise», no a «Revisado».
    El sello no cambia: es la marca «para revisar» de P-117, como la columna
    Aviso del bot.
    """
    if not argumento or not ubicacion or not ubicacion.get("citas"):
        return argumento, [], []
    texto, quitadas, puestas = _corregir_las_frases(argumento, ubicacion)
    oraciones = _oraciones(texto)
    halladas, faltan = _halladas(ubicacion), _no_halladas(ubicacion)
    parrafo = parrafo_que_agrega(texto, ubicacion)
    if parrafo:
        texto = poner(texto, parrafo) if poner else (texto.rstrip() + " " + parrafo)
        puestas.append(parrafo)

    notas: list[str] = []
    nombradas = [c for c in halladas if not c.get("para_revisar")]
    if nombradas:
        lista = "; ".join(
            f"{c['documento']} → {c['archivo']}, página {c['pagina']}" for c in nombradas[:3]
        )
        mas = f" … y {len(nombradas) - 3} más" if len(nombradas) > 3 else ""
        notas.append(
            f"Nombré en el escrito dónde está cada soporte que pide la glosa: {lista}{mas}."
        )
    notas += [nota_para_revisar(c) for c in halladas if c.get("para_revisar")]
    por_que = _por_que_no_se_hallo(ubicacion)
    for c in faltan:
        if no_se_busco(ubicacion):
            notas.append(
                f"No se pudo buscar {c['documento']} en los PDF radicados de la factura: el "
                f"escrito lo ofrece («{PONE_A_DISPOSICION}…»). {por_que} Vuelva a analizar, o "
                "búsquelo y, si está, nómbrelo con su archivo y su página antes de radicar."
            )
            continue
        notas.append(
            f"No se halló en los PDF radicados de la factura {c['documento']}: el escrito lo "
            f"ofrece («{PONE_A_DISPOSICION}…»). "
            + (f"{por_que} " if por_que else "")
            + "Búsquelo y, si está, nómbrelo con su archivo y su página antes de radicar."
        )
    for c in halladas:
        if _lo_ofrece(oraciones, c["documento"]):
            notas.append(
                f"El escrito ofrece {c['documento']}, que sí está en los PDF radicados "
                f"({c['archivo']}, página {c['pagina']}): quite el ofrecimiento antes de radicar."
            )
    return texto, notas + quitadas, puestas


def parrafo_que_agrega(argumento: str, ubicacion: dict | None) -> str:
    """Lo que `con_las_citas` le pone al escrito: la oración de lo hallado que el
    escrito no nombra, y la de MG-02 de lo no hallado que no ofrece. Vacío si el
    escrito ya lo trae todo."""
    if not argumento or not ubicacion:
        return ""
    oraciones = _oraciones(argumento)
    comparable = _comparable(argumento)
    agregar = [c["oracion"] for c in _halladas(ubicacion) if not _ya_lo_nombra(comparable, c)]
    sin_ofrecer = [
        c["documento"] for c in _no_halladas(ubicacion) if not _lo_ofrece(oraciones, c["documento"])
    ]
    if sin_ofrecer:
        agregar.append(oracion_que_ofrece(sin_ofrecer))
    return " ".join(agregar)


def sin_el_parrafo(texto: str, parrafo: str | list[str]) -> str:
    """El texto sin el párrafo que puso el motor (en mayúscula o minúscula y con
    cualquier espacio), o sin cada una de las oraciones de la lista
    (`poner_las_citas`). Lo usan los frenos que juzgan lo que escribió la IA: la
    frase del motor trae las palabras de la objeción y no puede callarlos."""
    if isinstance(parrafo, (list, tuple)):
        for p in parrafo:
            texto = sin_el_parrafo(texto, p)
        return texto or ""
    if not texto or not parrafo:
        return texto or ""
    patron = r"\s+".join(re.escape(p) for p in parrafo.split())
    return re.sub(patron, " ", texto, flags=re.IGNORECASE)


def cita_de(ubicacion: dict | None, documento: str) -> dict | None:
    """La cita de ese documento (hallada o no), o None si no se buscó."""
    return next(
        (c for c in (ubicacion or {}).get("citas") or [] if c.get("documento") == documento),
        None,
    )


def lo_que_suple(ubicacion: dict | None, escrito: str | None = None) -> dict[str, dict]:
    """{tipo del índice: cita} de lo hallado que cuenta como ese soporte aunque
    no tenga archivo propio. Hoy solo la epicrisis, en una página titulada
    EPICRISIS dentro del HEV (Yesid, 27-10-2026: «Se quita, pero queda para
    revisar»; desde la revisión del 28-10 la pantalla solo cita una página que el
    término titula, así que una nota que la menciona no cuenta). Hallada en otro
    archivo (un resultado, una descripción quirúrgica) no suple nada: eso no lo
    decidió, y salen las dos cosas para que el auditor decida.

    Con `escrito` (el dictamen final, en texto o HTML), solo lo que ese escrito
    de verdad nombra: la epicrisis con ese archivo y esa página en la misma frase
    (segunda revisión del 28-10). Si el escrito no lo dice, el «NO RADICAR» se
    queda."""
    suple = {
        _LO_QUE_SUPLE[c["documento"]]: c
        for c in _halladas(ubicacion)
        if _dentro_del_hev(str(c.get("documento") or ""), c.get("archivo"))
    }
    if escrito is None or not suple:
        return suple
    comparable = _comparable(re.sub(r"<[^>]+>", " ", str(escrito)))
    return {tipo: c for tipo, c in suple.items() if _ya_lo_nombra(comparable, c)}


def nota_de_lo_que_suple(suple: dict[str, dict]) -> str:
    """La nota «Revise» cuando una página dentro de otro archivo suple el soporte
    de la causal y por eso el escrito no dice «NO RADICAR». Reemplaza la de
    `nota_para_revisar` de esa misma cita: dice lo mismo y además por qué no está
    el «NO RADICAR»."""
    c = suple.get("epicrisis") or next(iter(suple.values()))
    como = str(c.get("como_se_hallo") or "")
    como = (" (" + como[:1].lower() + como[1:] + ")") if como else ""
    return (
        "La causal pide la epicrisis y en el servidor no hay un archivo de epicrisis: el motor "
        f"la halló dentro de la historia clínica, {c['archivo']}, página {c['pagina']}{como}, "
        "y el escrito la nombra "
        "ahí, sin el «NO RADICAR». Abra esa página y compruebe que es la epicrisis de esta "
        "atención antes de radicar."
    )
