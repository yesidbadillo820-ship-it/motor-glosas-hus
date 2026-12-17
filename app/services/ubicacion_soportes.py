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

Lo que decidió Yesid el 28-10-2026, después de tres rondas de revisión en contra
(el bot sigue igual):
- «Solo lo seguro». La pantalla nombra un documento solo si está en su propio
  archivo de la Res. 2284 (el EPI para la epicrisis, el DQX, el PDX, el OPF y el
  HAM para los del bot, el HEV para la historia clínica), o si su título está en
  la misma página que el CUPS de la glosa, como el bot. No se adivina si un
  renglón es el título de una hoja sin CUPS (`ubicar_lo_seguro`). La epicrisis
  que solo está como hoja del HEV sale en la pantalla como pista, no en el
  escrito, y el «NO RADICAR» se queda.
- «Frenar, no corregir». Si la IA escribe una ubicación que el motor no halló en
  Y:, el motor no toca el texto: el escrito queda NO LISTO con la frase señalada
  (`ubicaciones_sin_hallar`).

Y lee Y: en un lector propio, por bloques y con plazo, para no frenar al resto
del motor; el plazo de cada glosa empieza cuando su lectura arranca.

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
from typing import Optional

from app.core.logging_utils import logger
from app.services.extractor_folios import _PALABRA_FOLIO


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
        pass  # adorno: en las versiones viejas de PyMuPDF no existe: se lee igual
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
        except OSError as e:
            # Se dice (28-11-2026): ese PDF no entra a la búsqueda de páginas.
            logger.warning(f"[SOPORTES-PAGINAS] no se pudo leer {Path(ruta).name}: {e}")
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


def es_del_tipo(nombre: str, prefijos: tuple[str, ...]) -> bool:
    """¿El archivo es de alguno de esos tipos de la Res. 2284/2023? Como lo
    clasifica el índice de soportes: el prefijo seguido de «_» o de espacio."""
    from pathlib import Path

    n = Path(str(nombre or "")).name.upper()
    return any(n.startswith(p + "_") or n.startswith(p + " ") for p in prefijos)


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
    if hallazgo.get("sin_titulo"):  # solo la pantalla (`_por_su_archivo`)
        return (
            f"Archivo {hallazgo['termino']} de la Res. 2284/2023: ninguna página trae el "
            "título, se cita la página 1"
        )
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

# El archivo propio de cada documento, como lo clasifica el índice de soportes
# (Res. 2284/2023): EPI_ es la epicrisis; DQX, PDX, HAM y OPF, los del bot; el HEV,
# la historia clínica. Desde la revisión en contra del 28-10 se busca primero ahí
# (con el EPI y el HEV en Y:, ganaba el HEV, que va antes en el índice), y la
# historia clínica se nombra solo en el HEV (cada hoja del HUS trae ese
# encabezado, y salía en el OPF).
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

# ─── «SOLO LO SEGURO» (Yesid, 28-10-2026) ──────────────────────────────────
# Después de tres rondas de revisión en contra, Claude le mostró a Yesid que
# reconocer «el título» de una hoja sin CUPS falla con listas («2. EPICRISIS»),
# menciones («… FAMILIAR LLEVA» / «EPICRISIS») y campos, y que leer la estructura
# de la página costaba 2,5 veces más. Yesid escogió «Solo lo seguro»: un documento
# se nombra en dos casos, y en ningún otro:
# (a) está en su propio archivo de la Res. 2284 (`ARCHIVOS_PROPIOS_DE_LA_PANTALLA`);
# (b) su título está en la misma página que el CUPS de la glosa, que es la regla
#     del bot del Dispensario (P-117: `primera_pagina` con `solo_junto_a`).
# Lo que no tiene archivo propio (el consentimiento, el MIPRES, el récord de
# anestesia…) solo se nombra así; si no, va la frase de MG-02. La epicrisis que
# solo está como hoja dentro del HEV no se nombra en el escrito, aunque la hoja
# traiga el CUPS: sale en la pantalla como pista («puede estar en el HEV, página
# n: revísela»), y el «⛔ NO RADICAR … hace falta la epicrisis» se queda hasta
# que él la confirme. Esto reemplaza el «Se quita, pero queda para revisar» del
# 27-10, y el MIPRES «para revisar» de la segunda revisión.
_PISTA_EN_EL_HEV: tuple[str, ...] = ("LA EPICRISIS",)
_HEV = ("HEV",)
_MAX_PAGINAS_DE_LA_PISTA = 5


def _de_su_archivo(documento: str, leidos: list[tuple[str, list[str]]]) -> list:
    suyos = ARCHIVOS_PROPIOS_DE_LA_PANTALLA.get(documento, ())
    return [x for x in leidos if suyos and es_del_tipo(x[0], suyos)]


def _los_demas(documento: str, leidos: list[tuple[str, list[str]]], propios: list) -> list:
    """Los archivos que no son del documento, donde vale la regla (b). Para la
    epicrisis, sin el HEV: ahí es solo pista."""
    return [
        x
        for x in leidos
        if x not in propios and not (documento in _PISTA_EN_EL_HEV and es_del_tipo(x[0], _HEV))
    ]


def _por_titulo(documento: str, grupo: list, cups: str, solo_con_el_cups: bool) -> dict | None:
    """El título del documento en `grupo`, como lo busca el bot: gana la página
    que además nombra el CUPS; con `solo_con_el_cups`, sin el CUPS no cuenta."""
    mejor = None
    for nombre, planas in grupo:
        h = primera_pagina(
            planas,
            DOCUMENTOS_DE_LA_PANTALLA[documento],
            junto_a=cups,
            solo_junto_a=solo_con_el_cups,
        )
        if h is None:
            continue
        pagina, termino, con_el_servicio = h
        if mejor is None or (con_el_servicio and not mejor[3]):
            mejor = (nombre, pagina, termino, con_el_servicio)
        if con_el_servicio:
            break
    return _hallazgo(mejor[0], mejor[1], mejor[2]) if mejor else None


def _prefijo_propio(documento: str, nombre: str) -> str:
    suyos = ARCHIVOS_PROPIOS_DE_LA_PANTALLA.get(documento, ())
    return next((p for p in suyos if es_del_tipo(nombre, (p,))), "")


def _por_su_archivo(documento: str, propios: list, cups: str, exige: bool) -> dict | None:
    """La página del archivo propio cuando ninguna trae el título del documento
    (`_por_titulo` ya lo buscó, con el CUPS si lo hay):

    - la primera que nombra el CUPS y que `vale_por_el_archivo` (la regla del bot:
      en el DQX del lote del 26-10 la descripción quirúrgica nombraba el CUPS en
      la página 3);
    - si no, la página 1, porque el archivo entero es ese documento. No con
      `exige` (el soporte genérico, que exige el CUPS), ni en un escaneado.

    En suma, la página que se cita en el archivo propio (lo propuso Claude,
    28-10): la que trae el título y el CUPS; si no, la primera que trae el título
    (dentro de su propio archivo el título no puede ser la mención de otro
    documento); si no, la que nombra el CUPS; si no, la página 1.
    """
    junto = _sin_tildes(cups)
    if junto:
        for nombre, planas in propios:
            for i, pagina in enumerate(planas):
                if junto in pagina and vale_por_el_archivo(
                    documento, planas, i, titulos=TITULOS_DE_LA_PANTALLA
                ):
                    return {
                        **_hallazgo(nombre, i, _prefijo_propio(documento, nombre)),
                        "por_el_archivo": True,
                    }
    # Un escaneado sin capa de texto no da página (P-126): ahí va la frase de MG-02.
    con_texto = [x for x in propios if any(p.strip() for p in x[1])]
    if exige or not con_texto:
        return None
    nombre = con_texto[0][0]
    return {
        **_hallazgo(nombre, 0, _prefijo_propio(documento, nombre)),
        "por_el_archivo": True,
        "sin_titulo": True,
    }


def ubicar_lo_seguro(
    documentos: tuple[str, ...],
    leidos: list[tuple[str, list[str]]],
    cups: str = "",
    *,
    alternativos: bool = False,
    exige: bool = False,
) -> dict:
    """{documento: {archivo, pagina, termino}} de lo que la pantalla puede nombrar
    («Solo lo seguro», Yesid, 28-10-2026). Por cada documento, en este orden:

    1. su archivo propio, por el título (gana la página con el CUPS);
    2. su archivo propio, sin el título (`_por_su_archivo`);
    3. los demás archivos, solo con el título y el CUPS en la misma página (la
       regla del bot). La historia clínica, solo en el HEV; la epicrisis, nunca en
       el HEV (ahí va la pista, `pista_en_el_hev`).

    Con `alternativos` (el soporte genérico de una SO), el paso 2 solo llena el
    hueco si no se halló ninguno por título, como en el bot: si no, una página de
    insumos del DQX saldría como la descripción quirúrgica al lado de su hoja de
    gasto (revisión en contra del 27-10). Con `exige`, sin CUPS no se nombra nada.
    """
    cups = str(cups or "")
    if not leidos or (exige and not cups.strip()):
        return {}
    hallazgos: dict = {}
    for documento in documentos:
        propios = _de_su_archivo(documento, leidos)
        h = _por_titulo(documento, propios, cups, exige)
        if not h and not alternativos:
            h = _por_su_archivo(documento, propios, cups, exige)
        if not h and cups.strip() and documento not in SOLO_EN_SU_ARCHIVO:
            h = _por_titulo(documento, _los_demas(documento, leidos, propios), cups, True)
        if h:
            hallazgos[documento] = h
    if alternativos and not hallazgos:
        for documento in documentos:
            h = _por_su_archivo(documento, _de_su_archivo(documento, leidos), cups, exige)
            if h:
                hallazgos[documento] = h
    return hallazgos


def pista_en_el_hev(documento: str, leidos: list[tuple[str, list[str]]]) -> dict | None:
    """{archivo, paginas} del HEV donde aparece el documento, o None. Es solo una
    pista para la pantalla (Yesid, 28-10: «puede estar en el HEV, página n:
    revísela»): no va al escrito, no quita el «NO RADICAR» y no adivina si la hoja
    es la epicrisis o una nota que la nombra. Por eso vale cualquier página que
    traiga el término, en su orden, hasta 5."""
    if documento not in _PISTA_EN_EL_HEV:
        return None
    terminos = tuple(_sin_tildes(t) for t in DOCUMENTOS_DE_LA_PANTALLA[documento])
    for nombre, planas in leidos:
        if not es_del_tipo(nombre, _HEV):
            continue
        paginas = [i + 1 for i, p in enumerate(planas) if any(t in p for t in terminos)]
        if paginas:
            return {"archivo": nombre, "paginas": paginas[:_MAX_PAGINAS_DE_LA_PISTA]}
    return None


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
#
# Simplificación del 28-10 (lo propuso Claude). Con 8 hilos, PyMuPDF (que abre un
# PDF a la vez entre todos) se repartía entre 8 glosas, y todas llegaban juntas al
# plazo: con PDF de tamaño real (22 PDF, 802 páginas por factura) el masivo de 8
# filas leía 0 de 8 completas. Con la lectura plana y 4 hilos leen todas, con el
# share normal y con uno de 0,15 s por PDF: 4, 5 y 8 filas, 8 de 8. Con 2 hilos,
# las últimas se quedaban en la fila (6 de 8; con el share lento, 4 de 8).
BLOQUE_DE_LECTURA = 1024 * 1024
HILOS_DEL_LECTOR = 4
# Lo que se espera, además del plazo, a que el lector entregue: el último bloque
# y abrir el PDF (PyMuPDF no se puede cortar a la mitad).
MARGEN_DE_ESPERA = 5.0
# Lo que una glosa espera en la fila del lector a que le toque turno, además de
# una vuelta entera de los lectores (`espera_en_la_fila`).
VUELTA_DE_MAS = 1.0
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
    """Lo que una glosa espera turno en el lector: por defecto, una vuelta entera
    de los lectores (el plazo de lectura, su margen y 1 s), 16 s con los topes de
    siempre. Cuarta revisión del 28-10 (lo propuso Claude): con la fila de 10 s,
    igual al plazo, y un share de 0,45 s por PDF, las filas 5.ª a 8.ª del masivo
    se iban justo cuando les llegaba el turno, sin leer nada, y ofrecían con
    MG-02 un soporte que sí estaba en Y:. Si el share no contesta, no se espera la
    vuelta: `leer_sin_estorbar` se va en cuanto todos los lectores pasan su plazo
    y su margen. `GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS` lo cambia."""
    return _de_entorno(
        "GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS",
        segundos_de_lectura() + MARGEN_DE_ESPERA + VUELTA_DE_MAS,
    )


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
    """Las páginas del PDF (`paginas_planas`), de la caché si el archivo no cambió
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
            continue  # adorno: al que leía se le acabó su plazo: si queda tiempo, se lee aquí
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
                planas = tuple(paginas_planas(datos))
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


def _lectores_colgados(ahora: float) -> int:
    """Cuántos hilos del lector siguen con una lectura que ya pasó su plazo y su
    margen (el share no contesta)."""
    with _CANDADO_CACHE:
        return sum(1 for lim in _EN_MARCHA.values() if lim + MARGEN_DE_ESPERA < ahora)


async def leer_sin_estorbar(numero_factura: str) -> dict:
    """`leer_los_radicados` en el lector propio del módulo, con su plazo.

    No usa el ejecutor que comparte el motor: una lectura lenta de Y: no le quita
    hilos a las demás glosas, y `asyncio.run` (el masivo) no la espera al cerrar.
    Se espera en la fila hasta `espera_en_la_fila()`, y desde que la lectura
    arranca, su plazo más el margen. Si los lectores siguen ocupados con lecturas
    que ya pasaron su plazo (el share no contesta), no se espera en la fila: se
    dice que no se alcanzó a leer. Eso se mira también mientras la glosa espera
    turno (simplificación del 28-10: con 4 hilos, las filas 5.ª a 8.ª del masivo
    esperaban los 10 s de la fila con el share colgado).
    """
    tope = segundos_de_lectura()
    tope_fila = espera_en_la_fila()
    ahora = time.monotonic()
    if _lectores_colgados(ahora) >= HILOS_DEL_LECTOR:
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
            pass  # adorno: el lazo de la glosa ya cerró: la glosa se fue, no hay a quién avisar

    futuro = loop.run_in_executor(
        _lector(), _leer_en_el_lector, numero_factura, tope, ahora + tope_fila, avisar
    )
    fin_de_la_fila = ahora + tope_fila
    while not arranco.is_set():
        resto = fin_de_la_fila - time.monotonic()
        if resto <= 0 or _lectores_colgados(time.monotonic()) >= HILOS_DEL_LECTOR:
            futuro.cancel()  # si todavía no arrancó, ya no arranca
            logger.warning(
                f"[SOPORTES-PAGINAS] factura {numero_factura}: no se leyó Y:, esperó turno "
                f"{time.monotonic() - ahora:.1f} s"
            )
            return sin_leer(LECTORES_OCUPADOS)
        try:
            await asyncio.wait_for(arranco.wait(), timeout=min(0.25, resto))
        except asyncio.TimeoutError:
            pass  # adorno: se espera un rato a que arranque; si no, se sigue esperando el resultado abajo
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
        except Exception:  # noqa: BLE001  # adorno: sin el estado del índice se dice «no hay», como antes; no se inventa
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


def _cita(documento: str, hallazgo: dict | None, pista: dict | None = None) -> dict:
    if hallazgo:
        return {
            "documento": documento,
            "tipo": TIPO_DEL_INDICE.get(documento),
            "hallado": True,
            "archivo": hallazgo["archivo"],
            "pagina": int(hallazgo["pagina"]),
            "como_se_hallo": como_se_hallo(hallazgo),
            "oracion": oracion_de_un_hallazgo(documento, hallazgo),
            "pista": None,
        }
    return {
        "documento": documento,
        "tipo": TIPO_DEL_INDICE.get(documento),
        "hallado": False,
        "archivo": None,
        "pagina": None,
        "como_se_hallo": None,
        "oracion": oracion_que_ofrece([documento]),
        "pista": pista,
    }


def ubicar_para_la_pantalla(
    texto: str, codigo: str, radicados: dict | None, cups: str = ""
) -> dict | None:
    """Dónde está cada soporte que pide la glosa, con la forma de
    `schemas.SoportesCitados`; None si la glosa no pide documentos o no se leyó
    Y:. Solo cálculo: los PDF ya se leyeron (`leer_los_radicados`). Lo que se
    nombra es solo lo seguro (`ubicar_lo_seguro`); la epicrisis no hallada lleva
    la pista del HEV, si la hay (`pista_en_el_hev`)."""
    if not radicados:
        return None
    busca = documentos_que_busca_la_pantalla(texto, codigo)
    if not busca:
        return None
    documentos, alternativos, exige = busca
    leidos = list(radicados.get("leidos") or [])
    hallazgos = ubicar_lo_seguro(
        documentos, leidos, cups or "", alternativos=alternativos, exige=exige
    )
    citas = [_cita(d, hallazgos[d]) for d in documentos if hallazgos.get(d)]
    if alternativos:
        if not citas:
            citas.append(_cita(SOPORTE_ESPECIFICO, None))
    else:
        citas += [
            _cita(d, None, pista_en_el_hev(d, leidos)) for d in documentos if not hallazgos.get(d)
        ]
    return ubicacion_con(citas, radicados)


def ubicacion_con(citas: list[dict], radicados: dict) -> dict:
    """La ubicación de `ubicar_para_la_pantalla` con esas citas y lo que se leyó de Y:.
    También la arma `autorizacion_del_rips` (SO21), con sus propias citas."""
    leidos = list(radicados.get("leidos") or [])
    en_el_servidor = int(radicados.get("en_el_servidor") or 0)
    # Los PDF de la factura en Y: (leídos o no), para «Solo se nombra lo de Y:»
    # (`ubicaciones_sin_hallar`); None si no se sabe.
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


def sin_ofrecer(ubicacion: dict | None, documento: str) -> dict | None:
    """La ubicación sin la cita de `documento` si no se halló: el escrito no lo ofrece.

    01-12-2026 (Caso P, HUS0000570942): el certificado de agotamiento lo expide la
    aseguradora del SOAT. Cuando ella misma glosa diciendo que agotó la póliza, la oración
    de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL CERTIFICADO…») le ofrecía su
    propio documento: a ella se le pide. Si se halló en los PDF radicados, se nombra igual."""
    if not ubicacion:
        return ubicacion
    citas = [
        c
        for c in ubicacion.get("citas") or []
        if c.get("hallado") or c.get("documento") != documento
    ]
    return {**ubicacion, "citas": citas}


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


# La página, el folio o la hoja con su número, con las mismas palabras del revisor
# de citas (`extractor_folios._PALABRA_FOLIO`), más «PÁG» sin punto y «FOLS.»
# (cuarta revisión del 28-10: «FLS. 2 A 3» y «PÁGS. 2 Y 3» pasaban sin freno).
_PALABRA_PAGINA = r"(?:" + _PALABRA_FOLIO + r"|P[ÁA]GS?\b|FOLS?\b\.?)"
_NUMERO_DE = r"(?:N(?:O|RO|UM|[UÚ]MERO)?S?\.?\s*[°º]?\s*)?"
_PAGINA_N = r"(?i:" + _PALABRA_PAGINA + r")\s*" + _NUMERO_DE
# Palabras tras las que un punto no cierra la frase («PÁG. 7», «N.° 3», «ART. 5»,
# «FLS. 2»).
_ABREVIATURAS = frozenset(
    "PAG PAGS FL FLS FOL FOLS N NO NOS NRO NROS NUM ART ARTS DR DRA SR SRA INC LIT PAR".split()
)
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
    sus títulos del catálogo («EPICRISIS», «RESUMEN DE EGRESO»…). El nombre va como
    la frase con que se compara (`_comparable`): «LA AUTORIZACIÓN NÚMERO 5251-313608762»
    (`autorizacion_del_rips`) tiene un guion."""
    return (_comparable(_sin_articulo(documento)),) + tuple(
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


# ─── «FRENAR, NO CORREGIR» (Yesid, 28-10-2026) ─────────────────────────────
# Solo el motor sabe qué está en Y: y en qué página («Solo se nombra lo de Y:»,
# Yesid, 27-10). Hasta la segunda revisión del 28-10, el motor cambiaba en su
# sitio la frase de la IA que daba otra ubicación; la tercera mostró que así se
# borraban la petición y una norma que iban en la misma oración. Yesid escogió
# «Frenar, no corregir»: el motor no toca el texto, señala la frase y deja el
# escrito NO LISTO con el freno que ya existía para un dato que el motor no pudo
# confirmar («⛔ CONFIRME ESTE DATO ANTES DE RADICAR», `marcas_de_bloqueo`).
#
# Una ubicación es un archivo («ARCHIVO X», «X.PDF», «EPI_900006037_…») o una
# página, un folio o una hoja con su número. Se juzga contra lo que halló el
# motor (lo propuso Claude, 28-10):
# - la página va con el archivo más cercano de la misma frase, y ese par tiene
#   que ser un hallazgo del motor; sin archivo, alguna página hallada. Una página
#   o un folio sin archivo cuenta solo si la frase habla de un soporte (un
#   documento del catálogo, «SOPORTES», «RADICADO», «EXPEDIENTE», «ANEXO»): «EL
#   FOLIO 2 DE SU COMUNICACIÓN» no es una ubicación en Y:;
# - un archivo sin página tiene que ser uno de los PDF de la factura en Y:;
# - lo que la frase nombra para esa ubicación tiene que ser lo que el motor halló
#   ahí: «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO EPI_…, PÁGINA 1» no vale
#   aunque esa página sea la epicrisis.
#
# Cuarta revisión en contra del 28-10 (lo propuso Claude):
# - Qué nombra la frase para la ubicación (`_lo_que_nombra`): el pedazo justo
#   antes, desde la última coma; si no nombra ningún documento, todo lo de antes,
#   desde la ubicación anterior de la misma frase o desde su inicio; si tampoco,
#   lo de después, hasta la ubicación siguiente o el fin de la frase. Con el
#   corte en la coma a secas pasaban «LA DESCRIPCIÓN QUIRÚRGICA, QUE OBRA EN EL
#   ARCHIVO EPI_…, PÁGINA 1» y «EN EL ARCHIVO HEV_…, PÁGINA 1, OBRAN LA HISTORIA
#   CLÍNICA Y LA EPICRISIS». Sin el corte en la coma frenaría la frase buena que
#   abre con lo que pidió la entidad («RESPECTO DE LA HISTORIA CLÍNICA Y LA
#   EPICRISIS, LA EPICRISIS OBRA EN EL ARCHIVO EPI_…, PÁGINA 1»).
# - La página se reconoce con las mismas palabras que el revisor de citas
#   (`extractor_folios._PALABRA_FOLIO`: «FLS.», «PÁGS.»…), más «PÁG» sin punto y
#   «FOLS.», y con el número escrito «NÚMERO». «FLS. 2 A 3» pasaba sin freno.
# - Un archivo sin página vale también para el documento cuyo archivo propio es
#   ese (`ARCHIVOS_PROPIOS_DE_LA_PANTALLA`: la historia clínica en el HEV, la
#   epicrisis en el EPI…), que es la regla (a) de «Solo lo seguro». Es lo que le
#   pide a la IA el bloque «EL SOPORTE QUE LE PIDEN YA ESTÁ EN EL EXPEDIENTE —
#   NÓMBRELO»: nombrar el HEV dejaba el escrito NO LISTO.
# - Un folio sin archivo que trae el mapa del auditor forense (`folios_del_forense`)
#   no frena: ese mapa lo arma el motor leyendo los PDF de Y:, y la regla
#   8.septdecies del prompt le pide a la IA citarlo así («… EN LA DESCRIPCIÓN
#   QUIRÚRGICA, FOLIO 47, …»). El revisor de citas ya mira ese folio contra la
#   evidencia. Lo tiene que confirmar Yesid (P-129).
_RE_ARCHIVO = re.compile(
    r"\bARCHIVO\s+(?P<nombre>[^,;\n<>]+?)(?=\s*[,;]|\s+(?:P[ÁA]GINAS?|P[ÁA]GS?\b|FOLIOS?|FOLS?\b"
    r"|FLS?\b|HOJAS?|DE\s+LOS\s+SOPORTES|RADICAD)|\.(?:\s|$)|$)",
    re.IGNORECASE,
)
_RE_UN_PDF = re.compile(r"[\w\-]+\.\s?PDF\b", re.IGNORECASE)
_RE_NOMBRE_2284 = re.compile(r"\b[A-Z]{2,6}_\d{5,}\w*", re.IGNORECASE)
_RE_PAGINA = re.compile(
    r"\b" + _PALABRA_PAGINA + r"\s*" + _NUMERO_DE + r"(?P<n>\d{1,4}(?:\s*(?:,|Y|AL|A|-|–|—|HASTA)"
    r"\s*\d{1,4})*)",
    re.IGNORECASE,
)


def _parece_un_archivo(nombre: str) -> bool:
    """«SOPORTES.PDF», «EPI_900006037_HUS1» o «EPI 900006037 HUS1»; no «DE LA
    ENTIDAD» ni «CLÍNICO DEL PACIENTE»."""
    n = _sin_tildes(nombre)
    return bool(re.search(r"\.\s*PDF\b|_|\b[A-Z]{2,6}[\s-]+\d{6,}", n))


def _archivos_nombrados(texto: str) -> list[tuple[int, int, str]]:
    """(inicio, fin, nombre comparable) de cada archivo que nombra el texto."""
    vistos: list[tuple[int, int, str]] = []

    def _ya(ini: int, fin: int) -> bool:
        return any(ini < f and i < fin for i, f, _ in vistos)

    for m in _RE_ARCHIVO.finditer(texto):
        nombre = m.group("nombre").strip()
        if _parece_un_archivo(nombre):
            vistos.append((m.start(), m.end(), _archivo_comparable(nombre)))
    for patron in (_RE_UN_PDF, _RE_NOMBRE_2284):
        for m in patron.finditer(texto):
            if not _ya(m.start(), m.end()):
                vistos.append((m.start(), m.end(), _archivo_comparable(m.group())))
    return sorted(vistos)


def _el_mas_cercano(pagina: re.Match, archivos: list[tuple[int, int, str]]):
    """El archivo de la misma frase más cercano a la página (antes gana si empatan)."""

    def distancia(a):
        return pagina.start() - a[1] if a[1] <= pagina.start() else a[0] - pagina.end() + 0.5

    return min(archivos, key=distancia) if archivos else None


_RE_HABLA_DE_UN_SOPORTE = re.compile(r"\bSOPORTE|\bRADICAD|\bEXPEDIENTE|\bANEXO")


def _habla_de_un_soporte(frase: str) -> bool:
    c = _comparable(frase)
    return bool(_RE_HABLA_DE_UN_SOPORTE.search(c)) or any(
        _nombra_al_documento(c, d) for d in DOCUMENTOS_DE_LA_PANTALLA
    )


def _documentos_en(tramo: str) -> set[str]:
    c = _comparable(tramo)
    return {d for d in DOCUMENTOS_DE_LA_PANTALLA if _nombra_al_documento(c, d)}


def _lo_que_nombra(
    texto: str, frase: tuple[int, int], lugar: tuple[int, int], cortes: list[tuple[int, int]]
) -> set[str]:
    """Los documentos del catálogo que la frase nombra para la ubicación que ocupa
    `lugar`: los del pedazo justo antes, desde la última coma o los dos puntos; si
    no nombra ninguno, los de todo lo de antes, desde la ubicación anterior de la
    misma frase (`cortes`) o desde su inicio; si tampoco, los de después, hasta la
    ubicación siguiente o el fin de la frase."""
    ini, fin = frase
    desde, hasta = lugar
    antes = max([ini] + [e for _, e in cortes if e <= desde])
    despues = min([fin] + [s for s, _ in cortes if s >= hasta])
    previo = texto[antes:desde]
    k = max(previo.rfind(","), previo.rfind(";"), previo.rfind(":"))
    for tramo in (previo[k + 1 :], previo, texto[hasta:despues]):
        nombrados = _documentos_en(tramo)
        if nombrados:
            return nombrados
    return set()


def _propios_del_archivo(nombre: str) -> set[str]:
    """Los documentos cuyo archivo propio de la Res. 2284 es ese («HEV_…»: la
    historia clínica; «EPI_…»: la epicrisis). Regla (a) de «Solo lo seguro»."""
    return {d for d, suyos in ARCHIVOS_PROPIOS_DE_LA_PANTALLA.items() if es_del_tipo(nombre, suyos)}


def folios_del_forense(evidencia: str) -> frozenset[int]:
    """Los folios del mapa del auditor forense: el bloque «EVIDENCIA FORENSE (folios
    auditados de los soportes)» que el router pone en el contexto, armado leyendo
    los PDF de Y:. No cuenta el mapa que armó Groq con el texto (su encabezado lo
    dice, y no es evidencia de folios: revisión del 28-09), ni un bloque sin su
    cierre, ni las marcas «--- PÁG n ---» de cada PDF, que están en casi cualquier
    PDF y no dicen de cuál."""
    from app.services.extractor_folios import _BLOQUE_FORENSE, folios_en_evidencia

    folios: set[int] = set()
    for m in _BLOQUE_FORENSE.finditer(str(evidencia or "")):
        bloque = m.group()
        if "ARMADA POR GROQ" in bloque[:200].upper() or "FIN EVIDENCIA FORENSE" not in bloque:
            continue
        folios |= folios_en_evidencia(bloque)
    return frozenset(folios)


def ubicaciones_sin_hallar(
    argumento: str, ubicacion: dict | None, folios_forense: frozenset[int] | set[int] = frozenset()
) -> list[dict]:
    """[{frase, lugar}] de cada frase del escrito que da una ubicación (un archivo,
    una página o un folio) que el motor no halló en Y:. No cambia nada: es para
    frenar («Frenar, no corregir», Yesid, 28-10-2026). Vacía si no se buscó.
    `folios_forense`: los del mapa del auditor forense (`folios_del_forense`); un
    folio sin archivo que esté ahí lo halló el motor."""
    if not argumento or not ubicacion or not ubicacion.get("citas"):
        return []
    halladas = _halladas(ubicacion)
    en_el_lugar: dict[tuple[str, int], set[str]] = {}
    en_el_archivo: dict[str, set[str]] = {}
    for c in halladas:
        archivo = _archivo_comparable(c["archivo"])
        en_el_lugar.setdefault((archivo, int(c["pagina"])), set()).add(c["documento"])
        en_el_archivo.setdefault(archivo, set()).add(c["documento"])
    en_y = ubicacion.get("archivos_en_y")
    conocidos = None if en_y is None else {_archivo_comparable(n) for n in en_y}
    texto = str(argumento)
    archivos = _archivos_nombrados(texto)
    paginas_del_texto = list(_RE_PAGINA.finditer(texto))
    cortes = [(a[0], a[1]) for a in archivos] + [(p.start(), p.end()) for p in paginas_del_texto]
    salida: list[dict] = []

    def frase_de(pos: int) -> tuple[int, int]:
        return _inicio_de_frase(texto, pos), _fin_de_frase(texto, pos)

    def senalar(ini: int, fin: int, lugar: str) -> None:
        frase = " ".join(texto[ini:fin].split())
        if frase and all(x["frase"] != frase for x in salida):
            salida.append({"frase": frase, "lugar": " ".join(lugar.split())})

    con_pagina: set[tuple[int, int, str]] = set()
    for p in paginas_del_texto:
        ini, fin = frase_de(p.start())
        de_la_frase = [a for a in archivos if ini <= a[0] and a[1] <= fin]
        archivo = _el_mas_cercano(p, de_la_frase)
        paginas = [int(n) for n in re.findall(r"\d{1,4}", p.group("n"))]
        if archivo:
            con_pagina.add(archivo)
            docs = [en_el_lugar.get((archivo[2], n)) for n in paginas]
            desde, hasta = min(archivo[0], p.start()), max(archivo[1], p.end())
        else:
            if not _habla_de_un_soporte(texto[ini:fin]):
                continue
            if paginas and all(n in folios_forense for n in paginas):
                continue  # el folio del mapa forense: lo halló el motor (P-129)
            docs = [
                set().union(*[d for (_, pag), d in en_el_lugar.items() if pag == n] or [set()])
                or None
                for n in paginas
            ]
            desde, hasta = p.start(), p.end()
        nombrados = _lo_que_nombra(texto, (ini, fin), (desde, hasta), cortes)
        if any(d is None for d in docs) or any(not nombrados <= d for d in docs):
            senalar(ini, fin, texto[desde:hasta])
    for archivo in archivos:
        if archivo in con_pagina:
            continue
        ini, fin = frase_de(archivo[0])
        fuera_de_y = conocidos is not None and archivo[2] not in conocidos
        nombrados = _lo_que_nombra(texto, (ini, fin), (archivo[0], archivo[1]), cortes)
        valen = en_el_archivo.get(archivo[2], set()) | _propios_del_archivo(archivo[2])
        if fuera_de_y or not nombrados <= valen:
            senalar(ini, fin, texto[archivo[0] : archivo[1]])
    return salida


def para_el_freno(*ubicaciones: dict | None) -> dict | None:
    """Una sola ubicación con las citas de todas: la del código principal y la de
    cada código adicional. Con ella se juzga la sección que la IA escribió para
    cada adicional (cuarta revisión del 28-10). None si ninguna buscó."""
    validas = [u for u in ubicaciones if u and u.get("citas")]
    if not validas:
        return None
    en_y = next((u["archivos_en_y"] for u in validas if u.get("archivos_en_y") is not None), None)
    return {**validas[0], "citas": [c for u in validas for c in u["citas"]], "archivos_en_y": en_y}


def texto_del_html(html: str) -> str:
    """El texto de un pedazo de HTML del dictamen, con cada etiqueta como un salto
    de renglón (que corta la frase, como en el escrito)."""
    from html import unescape

    return unescape(re.sub(r"<[^>]+>", "\n", str(html or "")))


def nota_de_ubicacion_sin_hallar(item: dict, ubicacion: dict | None) -> str:
    """La nota «Revise» de una frase de `ubicaciones_sin_hallar`."""
    halladas = _halladas(ubicacion)
    lo_hallado = (
        " El motor halló en Y: "
        + "; ".join(f"{c['documento']} → {c['archivo']}, página {c['pagina']}" for c in halladas)
        + "."
        if halladas
        else " El motor no halló en Y: lo que pide la glosa."
    )
    return (
        f"Revise: la IA escribió una ubicación que el motor no halló en Y: «{item['frase']}». "
        "El motor no tocó el texto, y el escrito queda NO LISTO." + lo_hallado + " Corrija "
        "esa frase con el archivo y la página que halló el motor, o quítela, antes de radicar."
    )


def aviso_de_ubicaciones(items: list[dict], sin_buscar: bool = False) -> str:
    """El aviso del motor (con la marca de `marcas_de_bloqueo` que deja el escrito
    NO LISTO) para las frases de `ubicaciones_sin_hallar`. Va en un solo renglón:
    la voz del motor se quita del papel renglón por renglón. `sin_buscar`: las de
    `ubicaciones_sin_buscar`, en una glosa que no busca en Y: (P-128)."""
    from html import escape

    frases = " · ".join(f"«{escape(x['frase'])}»" for x in items)
    if sin_buscar:
        return (
            "⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la IA escribió el archivo y la página de "
            "un soporte, y en esta glosa el motor no busca en los PDF radicados en Y:, así que "
            f"no lo comprobó. El motor no cambió el texto: {frases}. Compruébelo en el "
            "soporte, o quítelo."
        )
    return (
        "⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la IA escribió una ubicación que el motor "
        f"no halló en los PDF radicados en Y:, y el motor no cambió el texto: {frases}. "
        "Corríjala con el archivo y la página de «Lo que el escrito cita», o quítela."
    )


# 30-11-2026 (HUS0000566818, SALUD TOTAL). Al corregir a mano, el aviso de arriba se
# quedaba pegado con la frase del escrito de antes: el gestor quitó la frase, y tres
# conceptos (53 renglones) siguieron NO LISTO con «solo se quita volviendo a analizar»,
# que borra lo que él escribió. El aviso trae sus frases: se vuelven a buscar en el
# escrito nuevo (`escrito_cambiado`). Si ya no están, el aviso sale; si siguen, vuelve.
_RE_AVISO_DE_UBICACIONES = re.compile(
    r"(?P<abre><div class=\"aviso-no-radicar\"[^>]*>)?"
    r"⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la IA escribió (?P<cual>una ubicación que el "
    r"motor no halló en los PDF radicados en Y:, y el motor no cambió el texto|el archivo y "
    r"la página de un soporte, y en esta glosa el motor no busca en los PDF radicados en Y:, "
    r"así que no lo comprobó\. El motor no cambió el texto): (?P<frases>«.*?»)\. "
    r"(?:Corríjala con el archivo y la página de «Lo que el escrito cita», o quítela\."
    r"|Compruébelo en el soporte, o quítelo\.)(?(abre)</div>)",
    re.DOTALL,
)
_RE_AVISO_VACIO = re.compile(r"<div class=\"aviso-no-radicar\"[^>]*>\s*</div>")


def quitar_el_aviso_de_ubicaciones(dictamen: str) -> tuple[str, list[str], bool]:
    """El dictamen sin el aviso de `aviso_de_ubicaciones`, las frases que señalaba y si
    era el de una glosa que no busca en Y: (`sin_buscar`). Los otros avisos «CONFIRME
    ESTE DATO» (el artículo que no existe, la factura de compra) se quedan."""
    from html import unescape

    frases: list[str] = []
    sin_buscar = False

    def _quitar(m: "re.Match[str]") -> str:
        nonlocal sin_buscar
        if m.group("cual").startswith("el archivo"):
            sin_buscar = True
        cuerpo = m.group("frases").strip()[1:-1]  # sin la « del inicio ni la » del final
        for frase in cuerpo.split("» · «"):
            frase = unescape(frase).strip()
            if frase and frase not in frases:
                frases.append(frase)
        return ""

    limpio = _RE_AVISO_DE_UBICACIONES.sub(_quitar, str(dictamen or ""))
    if not frases:
        return str(dictamen or ""), [], False
    return _RE_AVISO_VACIO.sub("", limpio), frases, sin_buscar


def frases_que_siguen(frases: list[str], escrito: str | None) -> list[str]:
    """Las `frases` que siguen en `escrito` (texto o HTML), comparadas como en
    `siguen_en_el_escrito`: sin tildes, sin comillas y sin fijarse en los espacios."""
    items = [{"frase": f, "lugar": f} for f in frases]
    return [x["frase"] for x in siguen_en_el_escrito(items, escrito)]


# 28-10-2026 (MG-16: Yesid delegó en Claude las preguntas abiertas del motor;
# P-128). En una glosa que no busca en Y: (una CL de estancia), la IA puede escribir
# «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…PDF, PÁGINA 2» con la forma de P-117, y nadie
# lo comprueba. La salida mínima que se propuso: frenar solo esa forma (un PDF
# nombrado con su página), sin leer los PDF. Un folio suelto («FOLIO 25 DE LA
# HISTORIA») no cuenta: en una CL es normal citar lo que la IA sí leyó.
_RE_FORMA_DE_P117 = re.compile(
    r"\bOBRAN?\s+EN\s+EL\s+ARCHIVO\s+[«\"]?[A-Z0-9][\w\- ]{2,80}?\.PDF[»\"]?\s*,?\s*"
    r"(?:P[ÁA]GINAS?|P[ÁA]GS?\.?|FOLIOS?|FLS?\.?)\s+(?:N[UÚ]MERO\s+)?\d+",
    re.IGNORECASE,
)


def ubicaciones_sin_buscar(argumento: str) -> list[dict]:
    """[{frase, lugar}] de cada frase con la forma de P-117 en una glosa en la que el
    motor no buscó en Y:. No cambia nada: es para frenar, como `ubicaciones_sin_hallar`."""
    items: list[dict] = []
    for frase in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ«])", str(argumento or "")):
        m = _RE_FORMA_DE_P117.search(frase)
        if m:
            items.append({"frase": frase.strip(), "lugar": m.group(0)})
    return items


def siguen_en_el_escrito(items: list[dict], escrito: str | None) -> list[dict]:
    """Las de `items` que siguen en el escrito final (en texto o HTML): una red de
    más adelante pudo quitar la frase, y entonces no hay nada que frenar."""
    if not items or not escrito:
        return []
    from html import unescape

    def plano(t: str) -> str:
        return " ".join(_comparable(unescape(re.sub(r"<[^>]+>", " ", str(t)))).split())

    todo = plano(escrito)
    return [x for x in items if plano(x["frase"]) in todo or plano(x["lugar"]) in todo]


def _por_que_no_se_hallo(ubicacion: dict) -> str:
    partes: list[str] = []
    en_el_servidor = int(ubicacion.get("pdf_en_el_servidor") or 0)
    sin_texto = int(ubicacion.get("pdf_sin_texto") or 0)
    motivo = ubicacion.get("motivo")
    if not en_el_servidor and not motivo:
        partes.append("La factura no tiene PDF en el servidor de radicación.")
    # 16-12-2026 (Yesid: «cuando no se encuentre por ningun lado o archivo diga esta
    # peticion de soporte no se encuentra por ningun archivo»): en cuántos se buscó.
    con_texto = int(ubicacion.get("pdf_leidos") or 0) - sin_texto
    if con_texto > 0:
        partes.append(
            (
                "Se buscó en el único PDF radicado de la factura."
                if en_el_servidor == 1
                else f"Se buscó en los {con_texto} PDF radicados de la factura."
            )
            if con_texto == en_el_servidor
            else f"Se buscó en {con_texto} de los {en_el_servidor} PDF radicados de la factura."
        )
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


def con_las_citas(argumento: str, ubicacion: dict | None, poner=None) -> tuple[str, list[str]]:
    """El escrito con la garantía de P-117 y las notas para el auditor (lo mismo
    de `poner_las_citas`, sin la lista de lo que puso el motor)."""
    texto, notas, _ = poner_las_citas(argumento, ubicacion, poner)
    return texto, notas


def poner_las_citas(
    argumento: str,
    ubicacion: dict | None,
    poner=None,
    folios_forense: frozenset[int] | set[int] = frozenset(),
) -> tuple[str, list[str], list[str]]:
    """El escrito con la garantía de P-117, las notas para el auditor y las
    oraciones que puso el motor (para los frenos que juzgan lo que escribió la
    IA: `sin_el_parrafo`).

    - Lo hallado: si el escrito no lo nombra ya con su archivo y su página, se le
      pone la oración (con `poner`, antes de la petición; si no, al final).
    - Lo no hallado: si el escrito no lo ofrece ya, se le pone la frase de MG-02,
      y la nota «Revise» pide buscarlo antes de radicar (con la pista del HEV, si
      la hay).
    - Si el escrito ofrece algo que sí se halló, no se reescribe: queda la nota.
    - Lo que escribió la IA no se toca («Frenar, no corregir», Yesid, 28-10-2026).
      Una frase con una ubicación que el motor no halló en Y: lleva su nota
      «Revise» (`ubicaciones_sin_hallar`, con los folios del mapa forense), y quien
      llama deja el escrito NO LISTO (`aviso_de_ubicaciones`).
    El sello no cambia: es la marca «para revisar» de P-117, como la columna
    Aviso del bot.
    """
    if not argumento or not ubicacion or not ubicacion.get("citas"):
        return argumento, [], []
    sin_hallar = ubicaciones_sin_hallar(argumento, ubicacion, folios_forense)
    texto = argumento
    oraciones = _oraciones(texto)
    halladas, faltan = _halladas(ubicacion), _no_halladas(ubicacion)
    puestas: list[str] = []
    parrafo = parrafo_que_agrega(texto, ubicacion)
    if parrafo:
        texto = poner(texto, parrafo) if poner else (texto.rstrip() + " " + parrafo)
        puestas.append(parrafo)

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
            + (f"{texto_de_la_pista(c['pista'])} " if c.get("pista") else "")
            + "Búsquelo y, si está, nómbrelo con su archivo y su página antes de radicar."
        )
    for c in halladas:
        if _lo_ofrece(oraciones, c["documento"]):
            notas.append(
                f"El escrito ofrece {c['documento']}, que sí está en los PDF radicados "
                f"({c['archivo']}, página {c['pagina']}): quite el ofrecimiento antes de radicar."
            )
    notas += [nota_de_ubicacion_sin_hallar(x, ubicacion) for x in sin_hallar]
    return texto, notas, puestas


def texto_de_la_pista(pista: dict) -> str:
    """«Puede estar en el archivo HEV_…, página 3 (una hoja de la historia
    clínica): revísela.» Es para el auditor, no para el escrito."""
    paginas = [str(n) for n in pista.get("paginas") or []]
    if not paginas:
        return ""
    cuales = (
        f"página {paginas[0]}"
        if len(paginas) == 1
        else "páginas " + ", ".join(paginas[:-1]) + " y " + paginas[-1]
    )
    return (
        f"Puede estar en el archivo {pista['archivo']}, {cuales} (una hoja de la historia "
        f"clínica): {'revísela' if len(paginas) == 1 else 'revíselas'}."
    )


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
