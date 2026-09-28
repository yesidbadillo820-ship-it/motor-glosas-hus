"""Detector de copia textual entre el dictamen IA y los ejemplos Gold
inyectados (R-cerebro mejora #7).

Cuando se inyectan ejemplos Gold como few-shot, el LLM puede caer en
la tentación de copiarlos casi tal cual. Eso es PELIGROSO porque:
  - el dictamen ya no se adapta a los datos reales (CUPS, EPS, valor)
  - la EPS detecta el patrón y ratifica más fácil
  - viola el contrato de "no inventes datos" si el ejemplo tenía
    cifras distintas

Aquí calculamos similitud sobre 5-gramas (jaccard) entre el argumento
generado y cada ejemplo. Si alguna pasa de un umbral (0.55 = 55%
solapamiento), forzamos retry con instrucción de adaptar.
"""

from __future__ import annotations

import re
from typing import Optional


def _normalizar(texto: str) -> str:
    """Pasa a mayúsculas, colapsa espacios y elimina puntuación leve."""
    if not texto:
        return ""
    t = texto.upper()
    t = re.sub(r"[^A-ZÁÉÍÓÚÜÑ0-9 ]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _ngramas(texto: str, n: int = 5) -> set:
    """Conjunto de n-gramas de palabras."""
    palabras = _normalizar(texto).split()
    if len(palabras) < n:
        return set()
    return {" ".join(palabras[i : i + n]) for i in range(len(palabras) - n + 1)}


def similitud_jaccard(
    texto1: str,
    texto2: str,
    n: int = 5,
) -> float:
    """Jaccard similarity sobre n-gramas. 0..1."""
    a = _ngramas(texto1, n)
    b = _ngramas(texto2, n)
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def detectar_copia_gold(
    dictamen: str,
    ejemplos: list[dict],
    *,
    umbral: float = 0.55,
    n: int = 5,
) -> Optional[dict]:
    """Si el dictamen es >=umbral parecido a algún ejemplo Gold,
    retorna {"similitud": x, "ejemplo_id": id, "fuente": ...}.
    Si no, None.
    """
    if not dictamen or not ejemplos:
        return None
    # 28-09-2026 — con solo plantillas del banco HUS, el prompt manda copiarlas
    # palabra por palabra (decisión de Yesid del 21-05-2026): ahí copiar es la
    # instrucción, no un defecto. Marcarlo pedía un reintento con «reformula
    # con vocabulario propio», o sea, reescribir las citas verificadas, y
    # costaba una llamada más a la IA. El CL0101 de la HUS0000538275 (GL-4653)
    # se parecía 0,91 a su plantilla; con el párrafo de la razón clínica que
    # ahora se pide en CL, seguiría por encima del umbral.
    from app.services.few_shot_gold import es_modo_plantilla

    if es_modo_plantilla(ejemplos):
        return None
    peor: Optional[dict] = None
    for ej in ejemplos:
        arg_ej = ej.get("argumento") or ""
        s = similitud_jaccard(dictamen, arg_ej, n=n)
        if s >= umbral and (peor is None or s > peor["similitud"]):
            peor = {
                "similitud": round(s, 3),
                "ejemplo_id": ej.get("id"),
                "fuente": ej.get("fuente", "?"),
            }
    return peor
