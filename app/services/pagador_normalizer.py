"""Normaliza el nombre de la EPS / entidad pagadora.

El motor recibe el nombre del pagador en varios formatos según la fuente:
  • Plan EPS completo desde DGH: "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG"
  • Tercero comercial corto: "DISPENSARIO MEDICO BUCARAMANGA"
  • Variantes con/sin tilde, mayúsculas inconsistentes, espacios extra.

Sin un normalizador único, distintas vistas (UI de conceptos, prompt al LLM,
PDF, export) pintan formas diferentes y la IA termina generando dictámenes
inconsistentes — el caso real fue glosa #2511 donde un dictamen citó
"DISPENSARIO MEDICO" y otro "U220311 - DIRECCION DE SANIDAD EJERCITO -
DISPENSARIO MEDICO BUCARAMANG" para la misma factura.

Este módulo expone tres formas canónicas:
  • codigo(): solo el código EPS si está embebido (ej. "U220311")
  • nombre_corto(): la marca comercial limpia (ej. "DISPENSARIO MÉDICO BUCARAMANGA")
  • nombre_largo(): forma completa "<código> · <nombre_corto>" para encabezados
"""

from __future__ import annotations

import re
import unicodedata


_RE_CODIGO_EPS = re.compile(r"^([A-Z]\d{6})\s*[-·:]\s*", re.IGNORECASE)
_RE_PREFIJO_DIRECCION = re.compile(
    r"^(DIRECCION|DIRECCIÓN)\s+(DE\s+)?SANIDAD\s+(EJERCITO|EJÉRCITO|"
    r"ARMADA|FUERZA\s+AEREA|FUERZA\s+AÉREA|POLICIA|POLICÍA)\s*[-·:]\s*",
    re.IGNORECASE,
)
_TRUNCADOS = {
    "BUCARAMANG": "BUCARAMANGA",
    "MEDELLI": "MEDELLÍN",
    "MEDELLIN": "MEDELLÍN",
    "BOGOTA": "BOGOTÁ",
}


def _quitar_diacriticos(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _limpiar(s: str) -> str:
    s = (s or "").strip()
    if not s:
        return ""
    # Colapsar espacios múltiples
    s = re.sub(r"\s+", " ", s)
    return s


def codigo(nombre: str) -> str:
    """Extrae el código EPS si el nombre comienza con uno (ej. 'U220311')."""
    s = _limpiar(nombre).upper()
    m = _RE_CODIGO_EPS.match(s)
    return m.group(1).upper() if m else ""


def nombre_corto(nombre: str) -> str:
    """Devuelve la marca comercial limpia, sin código EPS ni prefijo de dirección.

    Idempotente: nombre_corto(nombre_corto(x)) == nombre_corto(x).
    Repara truncamientos comunes ('BUCARAMANG' → 'BUCARAMANGA').
    """
    s = _limpiar(nombre)
    if not s:
        return ""
    s_upper = s.upper()
    # 1) Quitar código EPS al inicio
    s_upper = _RE_CODIGO_EPS.sub("", s_upper)
    # 2) Quitar prefijo "DIRECCION DE SANIDAD <FUERZA> -" para dejar solo la unidad
    s_upper = _RE_PREFIJO_DIRECCION.sub("", s_upper)
    # 3) Reparar truncamientos comunes (palabras finales recortadas)
    palabras = s_upper.split()
    if palabras and palabras[-1] in _TRUNCADOS:
        palabras[-1] = _TRUNCADOS[palabras[-1]]
    s_upper = " ".join(palabras)
    return s_upper.strip(" -·:")


def nombre_largo(nombre: str) -> str:
    """Forma canónica para encabezados: '<código> · <nombre_corto>'.

    Si no hay código EPS embebido, devuelve solo el nombre corto.
    """
    cod = codigo(nombre)
    corto = nombre_corto(nombre)
    if cod and corto:
        return f"{cod} · {corto}"
    return corto


def son_equivalentes(a: str, b: str) -> bool:
    """True si dos nombres distintos refieren al mismo pagador (matching laxo).

    Útil para deduplicar listas de EPS importadas con grafías distintas.
    """
    if not a or not b:
        return False
    na = _quitar_diacriticos(nombre_corto(a)).upper()
    nb = _quitar_diacriticos(nombre_corto(b)).upper()
    if not na or not nb:
        return False
    if na == nb:
        return True
    # Subsumido: una cadena contiene a la otra y la diferencia es ≤ 6 chars
    if (na in nb or nb in na) and abs(len(na) - len(nb)) <= 6:
        return True
    return False


# ─── El Dispensario de Bucaramanga, por su nombre (P-116, 27-10-2026) ────────
# Yesid, 26-10: «las de dispensario deben decir, DISPENSARIO MEDICO BUCARAMANGA
# porque tambien hay dispensario naval y aero»; el 27-10: «determinar». Lo que
# se determinó (lo propuso Claude): la clave interna «DISPENSARIO MEDICO» no se
# toca (la malla, la llave del contrato en la base, las cláusulas); lo que se
# muestra y se escribe dice «DISPENSARIO MEDICO BUCARAMANGA», y al leer se
# reconocen los dos nombres. Una sola tabla para todo el motor.
NOMBRE_DEL_DMBUG = "DISPENSARIO MEDICO BUCARAMANGA"
_NOMBRES_VIEJOS_DEL_DMBUG = ("DISPENSARIO MEDICO", "DMBUG")


def _clave_sin_tildes(nombre: str) -> str:
    return re.sub(r"\s+", " ", _quitar_diacriticos(nombre or "")).strip().upper()


def nombre_visible(nombre: str) -> str:
    """El nombre que se muestra y se escribe. Los nombres viejos del Dispensario
    de Bucaramanga («DISPENSARIO MEDICO», «DMBUG») salen con el suyo; lo demás
    sale igual."""
    if _clave_sin_tildes(nombre) in _NOMBRES_VIEJOS_DEL_DMBUG:
        return NOMBRE_DEL_DMBUG
    return nombre


def mismos_nombres(nombre: str) -> list[str]:
    """Los nombres con que puede estar guardada la misma entidad (para buscar
    por igualdad en la base: Historial, duplicados, plantillas)."""
    if _clave_sin_tildes(nombre) in (*_NOMBRES_VIEJOS_DEL_DMBUG, NOMBRE_DEL_DMBUG):
        return [NOMBRE_DEL_DMBUG, *_NOMBRES_VIEJOS_DEL_DMBUG, "DISPENSARIO MÉDICO"]
    return [nombre]


# Lo que nombra a OTRA unidad militar: con esto, el nombre no es el del
# Dispensario de Bucaramanga aunque diga «DISPENSARIO» (Yesid: «tambien hay
# dispensario naval y aero»). En la Suite están con NIT propio: Nivel II
# Bogotá, Bahía Málaga, ESM CACOM 3, Hospital Naval Cartagena.
_OTRA_UNIDAD = re.compile(
    r"\b(?:NIVEL\s+I{1,3}|BOGOTA|BAHIA|MALAGA|NAVAL|ARMADA|AERE[OA]|FUERZA\s+AEREA|CACOM|"
    r"COMANDO\s+AEREO|CARTAGENA|MEDELLIN|CALI|BARRANQUILLA|POLICIA)\b"
)
# U220311 (su código en el DGH) y DMBUG son solo suyos. DIGSA (la Dirección
# General de Sanidad Militar) y la ciudad cuentan solo si no se nombra otra unidad.
_SENAS_PROPIAS_DEL_DMBUG = re.compile(r"U220311|\bDMBUG\b")
_SENAS_DEL_DMBUG = re.compile(r"\bDIGSA\b|BUCARAMANG")


def es_el_dmbug(nombre: str) -> bool:
    """¿El nombre es el del Dispensario Médico de Bucaramanga (DMBUG)?

    Sí con sus señas (U220311, DMBUG, DIGSA, BUCARAMANGA) o con la clave vieja
    a secas; no si nombra otra unidad o ciudad, aunque diga «DISPENSARIO».
    """
    n = _clave_sin_tildes(nombre)
    if not n:
        return False
    if _SENAS_PROPIAS_DEL_DMBUG.search(n):
        return True
    if _OTRA_UNIDAD.search(n):
        return False
    if _SENAS_DEL_DMBUG.search(n):
        return True
    return n in _NOMBRES_VIEJOS_DEL_DMBUG


def nombra_otra_unidad(nombre: str) -> bool:
    """¿El nombre es el de otra unidad militar o de policía, y no el del DMBUG?
    Con esto, «DISPENSARIO MEDICO NIVEL II BOGOTA» no recibe el contrato, el
    texto fijo ni la sigla del de Bucaramanga."""
    n = _clave_sin_tildes(nombre)
    return bool(n) and not es_el_dmbug(n) and bool(_OTRA_UNIDAD.search(n))
