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

import functools
import os
import re
import threading
import time
import unicodedata
from typing import Optional

from app.core.logging_utils import logger


def _sin_tildes(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def _paginas_de(pdf_bytes: bytes) -> list[str]:
    """Texto de cada página del PDF, en orden. Lista vacía si no se puede leer.

    Nunca lanza: un PDF escaneado sin capa de texto, corrupto o protegido
    simplemente no aporta ubicaciones — y el dictamen entonces no cita folio.
    """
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
            return [(pagina.get_text() or "") for pagina in doc]
    except Exception as e:  # noqa: BLE001
        logger.debug(f"[FOLIOS] PDF ilegible: {e}")
        return []


def paginas_planas(pdf_bytes: bytes) -> list[str]:
    """El texto de cada página, en mayúsculas y sin tildes. Vacía si no se lee.

    27-10-2026 (P-117): el lote del Dispensario busca varios documentos en los
    mismos PDF de una factura; así cada PDF se lee una sola vez.
    """
    return [_sin_tildes(p) for p in _paginas_de(pdf_bytes)]


def primera_pagina(
    planas: list[str],
    terminos: tuple[str, ...],
    junto_a: str = "",
    solo_junto_a: bool = False,
) -> Optional[tuple[int, str, bool]]:
    """(índice de página, término, ¿la página nombra `junto_a`?) del primer
    término que aparezca, o None.

    Con `junto_a` (por ejemplo, el CUPS de la fila) gana la página que además lo
    nombra; con `solo_junto_a`, una página que no lo nombra no cuenta.
    """
    junto = _sin_tildes(junto_a)
    for termino in terminos:
        t = _sin_tildes(termino)
        con_termino = [i for i, p in enumerate(planas) if t in p]
        if not con_termino:
            continue
        if junto:
            con_los_dos = [i for i in con_termino if junto in planas[i]]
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
) -> dict:
    """{documento: {archivo, pagina, termino}} de lo que se halló.

    Entre varios archivos gana el primero cuya página trae el título y nombra
    el CUPS; si ninguna lo nombra, el primer título en el orden del índice
    (salvo con `exige`, como en el SOPORTE genérico, que exige el CUPS). Lo que
    así no se halla se busca en el archivo de ese documento (`_en_su_archivo`).
    """
    if not leidos:
        return {}
    if exige and not str(cups or "").strip():
        return {}
    hallazgos: dict = {}
    for documento in documentos:
        mejor = None
        for nombre, planas in leidos:
            h = primera_pagina(planas, terminos[documento], junto_a=cups or "", solo_junto_a=exige)
            if h is None:
                continue
            pagina, termino, con_el_servicio = h
            if mejor is None or (con_el_servicio and not mejor[3]):
                mejor = (nombre, pagina, termino, con_el_servicio)
            if con_el_servicio:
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
            if junto in pagina and vale_por_el_archivo(documento, planas, i, titulos=titulos):
                return {**_hallazgo(nombre, i, prefijo), "por_el_archivo": True}
    return {}


def _titulos_de(pagina: str, titulos: dict[str, tuple[str, ...]] = TITULOS_DEL_DISPENSARIO) -> set:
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
# FACTURA OBRA EN…»). Los prefijos de archivo son los 4 del bot, sin agregar
# ninguno: uno nuevo (EPI para la epicrisis) sería una regla sin caso real.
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


def _leer_bytes(ruta: str) -> bytes:
    from pathlib import Path

    return Path(ruta).read_bytes()


@functools.lru_cache(maxsize=64)
def _planas_cacheadas(ruta: str, tamano_kb: int, fecha_mod: float) -> tuple[str, ...]:
    # Un OSError sube y no se guarda: el archivo cuenta como «no se pudo abrir».
    datos = _leer_bytes(ruta)
    # PyMuPDF no promete ser seguro con hilos, y un lote analiza varias glosas
    # a la vez: se abre un PDF a la vez (lo propuso Claude, 27-10).
    with _CANDADO_PYMUPDF:
        return tuple(paginas_planas(datos))


def _planas_en_cache(ruta: str, tamano_kb: int, fecha_mod: float) -> tuple[str, ...]:
    """Las páginas del PDF, de la caché si el archivo no cambió (misma ruta,
    mismo tamaño y misma fecha): las glosas de una misma factura no vuelven a
    leer el mismo PDF del servidor. Solo en memoria: nada va a disco."""
    return _planas_cacheadas(ruta, tamano_kb, fecha_mod)


def limpiar_cache() -> None:
    _planas_cacheadas.cache_clear()


def _vacio(motivo: str | None = None) -> dict:
    return {"leidos": [], "en_el_servidor": 0, "sin_texto": 0, "sin_leer": 0, "motivo": motivo}


def sin_leer(motivo: str = NO_SE_ALCANZO) -> dict:
    """Lo que queda cuando la lectura no terminó: nada leído, con su motivo."""
    return _vacio(motivo)


def leer_los_radicados(numero_factura: str, *, reloj=time.monotonic) -> dict:
    """Las páginas de los PDF de la factura que tiene el índice de Y:.

    Devuelve `{"leidos": [(nombre real, páginas)], "en_el_servidor": n,
    "sin_texto": k, "sin_leer": m, "motivo": str | None}`. Primero los PDF que
    nombran la factura, en el orden del índice (factura electrónica, historia…),
    y después los compartidos de la carpeta del lote. Con topes: 25 PDF, 15 MB
    por archivo y 10 s (se revisa entre archivo y archivo). «Todavía no sé» no es
    «no está»: si el índice se está armando, lo dice. Nunca guarda ni imprime el
    texto de las páginas; el registro lleva solo los conteos y los segundos.
    """
    inicio = reloj()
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
        return _vacio()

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

    salida = _vacio()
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
        if reloj() - inicio > tope_s:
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
            planas = _planas_en_cache(s["ruta"], kb, fecha)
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
            "hallado": True,
            "archivo": hallazgo["archivo"],
            "pagina": int(hallazgo["pagina"]),
            "como_se_hallo": como_se_hallo(hallazgo),
            "oracion": oracion_de_un_hallazgo(documento, hallazgo),
        }
    return {
        "documento": documento,
        "hallado": False,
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
    )
    citas = [_cita(d, hallazgos[d]) for d in documentos if hallazgos.get(d)]
    if alternativos:
        if not citas:
            citas.append(_cita(SOPORTE_ESPECIFICO, None))
    else:
        citas += [_cita(d, None) for d in documentos if not hallazgos.get(d)]
    en_el_servidor = int(radicados.get("en_el_servidor") or 0)
    return {
        "pdf_en_el_servidor": en_el_servidor,
        "pdf_leidos": max(0, en_el_servidor - int(radicados.get("sin_leer") or 0)),
        "pdf_sin_texto": int(radicados.get("sin_texto") or 0),
        "motivo": radicados.get("motivo"),
        "citas": citas,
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


def _ya_lo_nombra(oraciones: list[str], cita: dict) -> bool:
    archivo = _sin_tildes(cita["archivo"])
    if archivo.endswith(".PDF"):
        archivo = archivo[:-4]
    pagina = re.compile(rf"\bPAGINA {int(cita['pagina'])}\b")
    return any(f"ARCHIVO {archivo}" in o and pagina.search(o) for o in oraciones)


def _lo_ofrece(oraciones: list[str], documento: str) -> bool:
    if documento == SOPORTE_ESPECIFICO:
        nombres = ["SOPORTE ESPECIFICO"] + [_sin_articulo(d) for d in SOPORTE_GENERICO]
    else:
        nombres = [_sin_articulo(documento)]
    return any("A DISPOSICION" in o and any(n in o for n in nombres) for o in oraciones)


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


def con_las_citas(argumento: str, ubicacion: dict | None, poner=None) -> tuple[str, list[str]]:
    """El escrito con la garantía de P-117, y las notas para el auditor.

    - Lo hallado: si el escrito no lo nombra ya con su archivo y su página, se le
      pone la oración (con `poner`, antes de la petición; si no, al final).
    - Lo no hallado: si el escrito no lo ofrece ya, se le pone la frase de MG-02,
      y la nota «Revise» pide buscarlo antes de radicar.
    - Si el escrito ofrece algo que sí se halló, no se reescribe: queda la nota.
    El sello no cambia: es la marca «para revisar» de P-117, como la columna
    Aviso del bot.
    """
    if not argumento or not ubicacion or not ubicacion.get("citas"):
        return argumento, []
    oraciones = _oraciones(argumento)
    halladas, faltan = _halladas(ubicacion), _no_halladas(ubicacion)
    texto = argumento
    parrafo = parrafo_que_agrega(argumento, ubicacion)
    if parrafo:
        texto = poner(texto, parrafo) if poner else (texto.rstrip() + " " + parrafo)

    notas: list[str] = []
    if halladas:
        lista = "; ".join(
            f"{c['documento']} → {c['archivo']}, página {c['pagina']}" for c in halladas[:3]
        )
        mas = f" … y {len(halladas) - 3} más" if len(halladas) > 3 else ""
        notas.append(
            f"Nombré en el escrito dónde está cada soporte que pide la glosa: {lista}{mas}."
        )
    por_que = _por_que_no_se_hallo(ubicacion)
    for c in faltan:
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
    return texto, notas


def parrafo_que_agrega(argumento: str, ubicacion: dict | None) -> str:
    """Lo que `con_las_citas` le pone al escrito: la oración de lo hallado que el
    escrito no nombra, y la de MG-02 de lo no hallado que no ofrece. Vacío si el
    escrito ya lo trae todo."""
    if not argumento or not ubicacion:
        return ""
    oraciones = _oraciones(argumento)
    agregar = [c["oracion"] for c in _halladas(ubicacion) if not _ya_lo_nombra(oraciones, c)]
    sin_ofrecer = [
        c["documento"] for c in _no_halladas(ubicacion) if not _lo_ofrece(oraciones, c["documento"])
    ]
    if sin_ofrecer:
        agregar.append(oracion_que_ofrece(sin_ofrecer))
    return " ".join(agregar)


def sin_el_parrafo(texto: str, parrafo: str) -> str:
    """El texto sin el párrafo que puso el motor (en mayúscula o minúscula y con
    cualquier espacio). Lo usan los frenos que juzgan lo que escribió la IA: la
    frase del motor trae las palabras de la objeción y no puede callarlos."""
    if not texto or not parrafo:
        return texto or ""
    patron = r"\s+".join(re.escape(p) for p in parrafo.split())
    return re.sub(patron, " ", texto, flags=re.IGNORECASE)


def lo_que_suple(ubicacion: dict | None) -> dict[str, dict]:
    """{tipo del índice: cita} de lo hallado que cuenta como ese soporte aunque
    no tenga archivo propio. Hoy solo la epicrisis dentro del HEV (Yesid,
    27-10-2026: «Se quita, pero queda para revisar»). Hallada en otro archivo
    (un resultado, una descripción quirúrgica) no suple nada: eso no lo decidió,
    y salen las dos cosas para que el auditor decida."""
    from pathlib import Path

    return {
        _LO_QUE_SUPLE[c["documento"]]: c
        for c in _halladas(ubicacion)
        if c.get("documento") in _LO_QUE_SUPLE
        and _RE_ARCHIVO_HEV.match(Path(str(c.get("archivo") or "")).name)
    }


def nota_de_lo_que_suple(suple: dict[str, dict]) -> str:
    """La nota «Revise» cuando una página dentro de otro archivo suple el soporte
    de la causal y por eso el escrito no dice «NO RADICAR»."""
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
