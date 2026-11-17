"""Las palabras del escrito que la IA escribió mal.

Es el paso 10 de la limpieza del escrito de la IA en `glosa_service`
(«Typos inventados por la IA»), que antes vivía allá como una lista fija de
cinco palabras. Esa lista sigue igual (`_TYPOS_IA`).

28-10-2026 (prueba a mano de Yesid, caso 1, NUEVA EPS SO0801). La IA escribió
«LOS ERRORES FORMLES EN LA PRESENTACIÓN DE SOPORTES SON SUBSANABLES» y el
escrito salió «LISTO». Se probó a corregir, en las palabras frecuentes del
escrito, toda errata a una letra de distancia (unas 4.200 generadas). La
verificación del mismo día, con el motor completo, mostró que así se cambiaban
palabras que existen y el sentido del escrito: «LA ENTIDAD HA RESTADO $ 5.000»
quedaba «HA PRESTADO», «OBERTURA» quedaba «COBERTURA», «FORALES» quedaba
«FORMALES», «EVOLUCIONE» quedaba «EVOLUCIONES» y «DISPON» quedaba «DISPONE».
Eso es una red que reescribe el escrito. Se volvió a una LISTA FIJA: solo las
erratas que se vieron de verdad (`_ERRATAS_VISTAS`), cada una con dónde se vio.
Nada se genera. Una errata nueva se agrega a la lista cuando aparezca en un
escrito real, con su fuente.

No se toca:
  · lo que va entre comillas: es una cita, y se revisa contra la norma tal cual;
  · lo que va dentro de una etiqueta (los estilos del papel);
  · las palabras con mayúscula inicial y lo demás en minúscula (los nombres
    propios), salvo las de la lista con su forma exacta («GLosas»).

La comparación es sin tildes («RESOLUCON» con o sin tilde); lo que se pone es la
palabra corregida, con sus tildes, en la misma caja (mayúscula o minúscula) que
traía. Lo que se cambió lo ve el auditor en «lo que el motor corrigió». Lo
propuso Claude el 28-10; Yesid no lo ha revisado (P-137 de
docs/DECISIONES_DEL_AUDITOR.md, con las dos que escogen la palabra: DISCUERNE →
DISPONE y «SUJETIVA AL» → «SUJETA AL»).
"""

from __future__ import annotations

import re
import unicodedata

# El paso 10 de antes, tal cual: palabras que la IA inventó y su arreglo.
_TYPOS_IA = {
    r"\bSERJURAR\b": "ESTAR SUJETA A",
    r"\bSERJUROS\b": "SUJETOS",
    r"\bREINTEGRAMENTE\b": "ÍNTEGRAMENTE",
    r"\bDISPUSIO\b": "DISPONE",
    r"\bCONFIGURANDO\s+UN\s+INCUMPLIMIENTO\b": "CONFIGURA UN INCUMPLIMIENTO",
}

# Las erratas que se vieron de verdad: la palabra mal escrita (en mayúscula y sin
# tildes), cómo queda, y dónde se vio. Ninguna es una palabra del español.
_ERRATAS_VISTAS: dict[str, tuple[str, str]] = {
    "FORMLES": (
        "FORMALES",
        "Prueba a mano de Yesid del 28-10-2026, caso 1 (NUEVA EPS SO0801), y batería "
        "del 28-10 (294d4772): N13 ×3, N18-3, N19 ×3 y N24-1.",
    ),
    "SULETORIA": (
        "SUPLETORIA",
        "Batería del 28-10 (294d4772), N17-1 y N17-2: «LA TARIFA APLICABLE ES LA "
        "SULETORIA SOAT PLENO».",
    ),
    # «DISCUERNE» (N16-1) se quitó el 28-10-2026 (P-137, MG-16): podía ser
    # «DISPONE» o «DISCIERNE», y escoger cambia lo que dice el escrito.
    "INPERTINENCIA": (
        "IMPERTINENCIA",
        "Batería del 28-10 (294d4772), N04-3 («LA ALEGACIÓN DE INPERTINENCIA DEL "
        "MEDICAMENTO»), y GL-4662 del 28-09-2026 («NO EXISTE IMPERIO DE "
        "INPERTINENCIA», tests/test_services/test_la_observacion_de_la_entidad.py).",
    ),
    "CORRESPONDENTES": (
        "CORRESPONDIENTES",
        "Batería b5dd0fd1 del 14-10-2026, N09-3: «APOYOS DIAGNÓSTICOS NO "
        "CORRESPONDENTES A LOS AUTORIZADOS» "
        "(tests/test_services/test_bateria_b5dd_hecho_sin_hc.py).",
    ),
    # 12-11-2026. No es «DISCUERNE» (arriba): aquí no hay otro verbo posible. Las
    # tres veces es el verbo de lo que dice una norma, y «DISPUSIO» ya se corrige
    # igual desde antes (`_TYPOS_IA`).
    "DISPOSA": (
        "DISPONE",
        "Batería «al límite» del 12-11-2026: segunda corrida (c6d42050), L001 («LA LEY "
        "1438 DE 2011, QUE DISPOSA EN SU ARTÍCULO 57…»); tercera corrida (55a85054), L010 "
        "(«EL ARTÍCULO 1602 DEL CÓDIGO CIVIL QUE DISPOSA…») y L087 («EL CÓDIGO DE "
        "COMERCIO ART. 871 DISPOSA QUE LOS CONTRATOS SE EJECUTEN DE BUENA FE»).",
    ),
    # 13-11-2026 (batería «al límite», quinta corrida). Tres más que no son palabras
    # del español y no dejan duda de cuál era. «DISPOSICIONA» es otra vez el verbo de
    # lo que dice una norma, como «DISPOSA».
    "DISPOSICIONA": (
        "DISPONE",
        "Batería masiva, tanda 1 (10-11-2026), M094 («…QUE DISPOSICIONA EL TRÁMITE DE "
        "RESPUESTA…»); batería «al límite», quinta corrida (367919ab, 13-11-2026), L087 "
        "(«LA LEY 1438/2011, ARTÍCULO 57, QUE DISPOSICIONA LOS PLAZOS Y PROCEDIMIENTOS…»).",
    ),
    "COMPROVAN": (
        "COMPRUEBAN",
        "Batería «al límite», quinta corrida (367919ab, 13-11-2026), L003 («…SOLO APLICA "
        "CUANDO SE COMPROVAN DOS PRESTACIONES INDEPENDIENTES»).",
    ),
    # 13-11-2026 (octava corrida). La misma frase, con otra errata del mismo verbo.
    # «COMPROBE» no va: sin la tilde que se le quita para buscar, es «COMPROBÉ».
    "COMPROBEN": (
        "COMPRUEBEN",
        "Batería «al límite», primera corrida (882aecf7, 12-11-2026), L003 («…LA CAUSAL "
        "FA2702 SOLO ES APLICABLE CUANDO SE COMPROBEN DUPLICIDADES REALES»), y octava "
        "corrida (62486ea4, 13-11-2026), L086 («…COMO VÁLIDA SOLO CUANDO SE COMPROBEN "
        "DISCREPANCIAS REALES»).",
    ),
    "CORRESPONEN": (
        "CORRESPONDEN",
        "Batería «al límite», quinta corrida (367919ab, 13-11-2026), L009 («…A ESE CUPS "
        "CORRESPONEN TARIFAS INSTITUCIONALES»).",
    ),
    # 17-11-2026 (décima corrida). No es una errata sino la palabra en inglés, y en un
    # escrito en español no hay dónde vaya.
    "REFERENCE": (
        "REFERENCIA",
        "Batería «al límite», décima corrida (1724c45e, 17-11-2026), L086, sección "
        "TA0801 («…EL MANUAL SOAT PLENO VIGENTE EN 2026, EL CUAL ESTABLECE EL VALOR DE "
        "REFERENCE»).",
    ),
    # Estas tres no salieron en un escrito de la IA: las armó la verificación del
    # 28-10 (r3_variantes_motor) a partir del caso 1, para ver si el corrector las
    # veía. Van porque son erratas de las mismas palabras del caso 1 y ninguna es
    # una palabra del español.
    "SUBSANBLES": (
        "SUBSANABLES",
        "Variante del caso 1 de la prueba a mano, armada en la verificación del "
        "28-10-2026 (no vista todavía en un escrito real).",
    ),
    "PRESENTACON": (
        "PRESENTACIÓN",
        "Variante del caso 1 de la prueba a mano, armada en la verificación del "
        "28-10-2026 (no vista todavía en un escrito real).",
    ),
    "RESOLUCON": (
        "RESOLUCIÓN",
        "Variante del caso 1 de la prueba a mano, armada en la verificación del "
        "28-10-2026 (no vista todavía en un escrito real).",
    ),
}

# Las que solo se corrigen en su frase o con su forma exacta: la palabra sola
# podría ser otra cosa. (patrón, arreglo, dónde se vio)
_ERRATAS_EN_SU_FRASE: tuple[tuple[re.Pattern[str], str, str], ...] = (
    # «SUJETIVA AL MANUAL» → «SUJETA» se quitó el 28-10-2026 (P-137, MG-16): la
    # palabra podía ser «SUBJETIVA», y escogerla cambia lo que dice el escrito.
    (
        # La mayúscula que se soltó a media palabra: se corrige solo así, exacta.
        re.compile(r"\bGLosas\b"),
        "GLOSAS",
        "Batería del 28-10 (294d4772), N24-1: «EL MANUAL ÚNICO DE GLosas».",
    ),
    (
        re.compile(r"\bGLosa\b"),
        "GLOSA",
        "Batería «al límite» del 13-11-2026 (7685e122), L088, sección de soportes: «SE "
        "RECHAZA LA GLosa».",
    ),
    # 13-11-2026 (séptima corrida). La tilde de más no va en la lista de palabras:
    # esa se busca sin tildes, y sin la tilde la palabra está bien escrita.
    (
        re.compile(r"\bGLÓSAS\b"),
        "GLOSAS",
        "Batería masiva, tanda 2 (11-11-2026, a4afc97e), M142, y batería «al límite», "
        "séptima corrida (4f7fa249, 13-11-2026), L001: «MANUAL ÚNICO DE DEVOLUCIONES, "
        "GLÓSAS Y RESPUESTAS».",
    ),
)

_LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
_RE_PALABRA = re.compile(rf"(?<![\w.@/&#-])[{_LETRAS}]+(?![\w@/-])")
# Lo que no se toca: las etiquetas y lo que va entre comillas.
_RE_INTOCABLE = re.compile(r"<[^>]*>|«[^»]*»|“[^”]*”|\"[^\"\n]*\"")


def _sin_tildes(palabra: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", palabra.upper())
        if unicodedata.category(c) != "Mn" or c == "̃"  # la Ñ se queda
    ).replace("Ñ", "Ñ")


def _en_su_caja(palabra: str, como_venia: str) -> str | None:
    if como_venia.isupper():
        return palabra.upper()
    if como_venia.islower():
        return palabra.lower()
    return None  # Mayúscula inicial o mezclada: puede ser un nombre propio.


def _corregir_tramo(tramo: str, cambios: list[tuple[str, str]]) -> str:
    def _sub(m: re.Match[str]) -> str:
        palabra = m.group(0)
        vista = _ERRATAS_VISTAS.get(_sin_tildes(palabra))
        nueva = _en_su_caja(vista[0], palabra) if vista else None
        if not nueva:
            return palabra
        cambios.append((palabra, nueva))
        return nueva

    for patron, arreglo, _donde in _ERRATAS_EN_SU_FRASE:

        def _sub_frase(m: re.Match[str], arreglo: str = arreglo) -> str:
            nueva = _en_su_caja(arreglo, m.group(0)) or arreglo
            cambios.append((m.group(0), nueva))
            return nueva

        tramo = patron.sub(_sub_frase, tramo)
    return _RE_PALABRA.sub(_sub, tramo)


def corregir_palabras_mal_escritas(texto: str) -> tuple[str, list[tuple[str, str]]]:
    """El texto con las palabras mal escritas corregidas, y lo que se cambió.

    `cambios` es la lista de pares (como venía, como quedó), para que el auditor
    lo vea en «lo que el motor corrigió».
    """
    if not texto:
        return texto, []
    cambios: list[tuple[str, str]] = []
    for patron, arreglo in _TYPOS_IA.items():
        texto, n = re.subn(patron, arreglo, texto, flags=re.IGNORECASE)
        if n:
            cambios.append((patron.replace(r"\b", "").replace(r"\s+", " "), arreglo))
    partes: list[str] = []
    ultimo = 0
    for m in _RE_INTOCABLE.finditer(texto):
        partes.append(_corregir_tramo(texto[ultimo : m.start()], cambios))
        partes.append(m.group(0))
        ultimo = m.end()
    partes.append(_corregir_tramo(texto[ultimo:], cambios))
    return "".join(partes), cambios
