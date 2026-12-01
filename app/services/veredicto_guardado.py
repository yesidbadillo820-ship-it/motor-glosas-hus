"""El veredicto del motor, guardado con la glosa (29-10-2026).

Plan de la página nueva (`docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`), paso 3.1. La
bandeja muestra en la lista y en la ficha si el escrito está LISTO o NO LISTO
para radicar, y por qué. Hasta hoy ese dato solo existía mientras se analizaba:
la bitácora del 06-10 lo dejó escrito («el motor no guarda si el escrito salió
NO LISTO»), y por eso no se pudo usar en Mis glosas ni en el tablero.

Se guarda en tres momentos, que son los que tienen el veredicto en la mano:
«Analizar» (`analizar._persistir_y_responder`), «Re-analizar» y el lote
(`glosas.py`). Con el veredicto va la HUELLA del escrito calificado: si el
escrito cambia después por cualquier otro camino (editado a mano, una versión
restaurada, el texto fijo, la respuesta automática), la huella deja de
coincidir y `leer` dice «el escrito cambió después de calificarlo». Así nunca
se muestra un LISTO que ya no corresponde al papel, sin tener que tocar cada
camino que escribe.

No se adivina el veredicto de las glosas viejas leyendo solo su texto: esa
lectura (`confianza_dictamen._motivos_de_bloqueo`) no ve los hallazgos de la
revisión de citas, y un LISTO adivinado sería peor que un «sin calificar».

30-10-2026, Yesid, revisando la bandeja: «los contadores Listas/No listas
sirven poco porque casi todo está "sin calificar": agrega una forma de
calificar en lote las que ya tienen escrito, sin llamar a la IA».
`calificar_sin_ia` lo hace con las mismas dos piezas del análisis que no son
IA: las marcas que el motor dejó en el escrito y la revisión de citas contra
el corpus de normas (`citation_verifier.verificar_citas`). Lo que NO puede
mirar sin el análisis: los folios contra los PDF que se leyeron y los
documentos que le llegaron a la IA. Por eso el veredicto queda marcado
(`veredicto_origen = LOTE_SIN_IA`) y la ficha lo dice. Si la revisión de
citas no corre, no se califica: queda «sin calificar».

17-11-2026 (recorrido paso a paso). La respuesta que el motor escribe solo al
importar (`auto_responder_service`) también lo guarda: con `guardar` cuando la
escribió la IA, y con `calificar_sin_ia` cuando salió de un texto fijo o del
escrito de una glosa gemela. Antes toda glosa recién importada llegaba «sin
calificar», y la ficha decía que se había analizado «antes de que el motor
guardara su veredicto».
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from app.core.tz import a_utc, ahora_utc

LISTO = "LISTO"
NO_LISTO = "NO_LISTO"
SIN_CALIFICAR = "SIN_CALIFICAR"
ESCRITO_CAMBIO = "ESCRITO_CAMBIO"
#: Calificado después, sobre el escrito guardado, sin IA (30-10-2026).
LOTE_SIN_IA = "LOTE_SIN_IA"


def huella(dictamen: Optional[str]) -> str:
    """La huella del escrito: igual aunque cambien los espacios."""
    texto = re.sub(r"\s+", " ", dictamen or "").strip()
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _a_json(valor: Any) -> Optional[str]:
    if valor is None:
        return None
    if hasattr(valor, "model_dump"):
        valor = valor.model_dump(mode="json")
    elif isinstance(valor, list):
        valor = [v.model_dump(mode="json") if hasattr(v, "model_dump") else v for v in valor]
    try:
        return json.dumps(valor, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return None


def guardar(glosa, resultado, dictamen: Optional[str]) -> None:
    """Pone en la glosa el veredicto con que salió el análisis.

    Si el análisis no lo trajo (los caminos que no pasan por los frenos), no
    se escribe nada: el veredicto anterior queda con su huella vieja y `leer`
    dirá que el escrito cambió."""
    bloqueado = getattr(resultado, "bloqueado_para_radicar", None)
    if bloqueado is None:
        return
    glosa.veredicto_radicar = NO_LISTO if bloqueado else LISTO
    glosa.veredicto_motivos = _a_json(list(getattr(resultado, "motivos_bloqueo", None) or [])[:30])
    glosa.veredicto_faltan = _a_json(list(getattr(resultado, "faltan_datos", None) or [])[:30])
    glosa.veredicto_soportes = _a_json(getattr(resultado, "soportes_citados", None))
    glosa.veredicto_en = ahora_utc()
    glosa.veredicto_huella = huella(dictamen)
    glosa.veredicto_origen = None  # al analizar, con todo lo que el motor leyó


def tiene_texto(dictamen: Optional[str]) -> bool:
    """¿El escrito guardado dice algo? (sin etiquetas ni espacios)."""
    return bool(re.sub(r"(?s)<[^>]+>|&nbsp;|\s+", "", dictamen or ""))


def calificar_sin_ia(glosa) -> Optional[str]:
    """Califica el escrito guardado de una glosa, sin IA (30-10-2026).

    Devuelve LISTO o NO_LISTO, o None si no se pudo calificar (sin escrito, o
    la revisión de citas no corrió). Ver el encabezado: qué mira y qué no."""
    dictamen = getattr(glosa, "dictamen", None) or ""
    if not tiene_texto(dictamen):
        return None
    from app.services.citation_verifier import verificar_citas
    from app.services.glosa_service import _bloqueos_para_radicar
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    try:
        revision = verificar_citas(dictamen, eps=getattr(glosa, "eps", None))
    except Exception:  # noqa: BLE001 — sin revisión de citas no se califica
        return None
    if not isinstance(revision, dict) or not revision.get("verificado"):
        return None
    motivos, faltan = separar_datos_y_defectos(_bloqueos_para_radicar(dictamen, revision))
    glosa.veredicto_radicar = NO_LISTO if motivos else LISTO
    glosa.veredicto_motivos = _a_json(list(motivos)[:30])
    glosa.veredicto_faltan = _a_json(list(faltan)[:30])
    glosa.veredicto_soportes = None
    glosa.veredicto_en = ahora_utc()
    glosa.veredicto_huella = huella(dictamen)
    glosa.veredicto_origen = LOTE_SIN_IA
    return glosa.veredicto_radicar


def _de_json(texto: Optional[str], vacio: Any) -> Any:
    if not texto:
        return vacio
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return vacio


def leer(glosa) -> dict:
    """El veredicto para la pantalla.

    `estado`: LISTO, NO_LISTO, SIN_CALIFICAR (nunca se calificó, o se calificó
    antes del 29-10-2026) o ESCRITO_CAMBIO (el escrito de hoy no es el que se
    calificó). En los dos últimos casos los motivos de antes se devuelven
    aparte, como historia, y no como el veredicto de hoy."""
    guardado = getattr(glosa, "veredicto_radicar", None)
    en = getattr(glosa, "veredicto_en", None)
    salida = {
        "estado": SIN_CALIFICAR,
        "motivos": [],
        "faltan": [],
        "soportes_citados": None,
        # 01-12-2026: con su zona. La base del PC la devuelve sin ella, y la pantalla
        # leía la hora UTC como hora de Colombia («01:36 p. m.» a las 8:51 a. m.).
        "calificado_en": a_utc(en).isoformat() if en else None,
        "veredicto_anterior": None,
        "origen": getattr(glosa, "veredicto_origen", None),
    }
    if guardado not in (LISTO, NO_LISTO):
        return salida
    motivos = _de_json(getattr(glosa, "veredicto_motivos", None), [])
    faltan = _de_json(getattr(glosa, "veredicto_faltan", None), [])
    soportes = _de_json(getattr(glosa, "veredicto_soportes", None), None)
    if getattr(glosa, "veredicto_huella", None) != huella(getattr(glosa, "dictamen", None)):
        salida["estado"] = ESCRITO_CAMBIO
        salida["veredicto_anterior"] = guardado
        salida["motivos"] = motivos
        return salida
    salida.update(
        {"estado": guardado, "motivos": motivos, "faltan": faltan, "soportes_citados": soportes}
    )
    return salida
