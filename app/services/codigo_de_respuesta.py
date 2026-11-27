"""El código de respuesta de un texto fijo, cuando la glosa no lo tiene guardado.

CASO REAL (PC de cartera, 12-11-2026). La consulta que corrió Yesid mostró
1.919 glosas con el escrito de extemporánea («ESE HUS NO ACEPTA GLOSA
EXTEMPORÁNEA…») y el código de respuesta vacío; solo 16 tenían RE9502. Son las
que contesta la importación de la recepción: escribe el texto fijo y no guarda
el código, porque para la importación un código guardado quiere decir «esta
glosa ya la decidió una persona» (`auto_responder_service.decision_ya_tomada`).

Sin código guardado, el Formato DGH ponía RE9901 de relleno y el robot de
radicación recibía el código vacío. La decisión de Yesid es otra (CO-04:
«DEBEN IR TODAS CON LA RESPUESTA RE9502 EL CODIGO DE EXTEMPORANEDAD»).

Aquí no se guarda nada: se LEE del escrito. Solo de los dos textos fijos del
área, que son los únicos cuyo código no depende de nada más:

  · «NO ACEPTA GLOSA EXTEMPORÁNEA»  → RE9502
  · «NO ACEPTA GLOSA RATIFICADA»    → RE9901

De cualquier otro escrito no se saca código: lo que va al DGH cuando no hay
código guardado sigue siendo DGH-18 (RE9901) mientras Yesid decide P-07.

27-11-2026, el ensayo de FOMAG en Horus (HUS0000580849): el robot que ESCRIBE la
respuesta en el portal paró con «el motor no tiene su código de respuesta», y el
escrito que iba a escribir traía en su cuadro «CÓDIGO RESPUESTA RE9901»: el que la
Bandeja ya muestra «leído del escrito» (30-10-2026) y el que dice el PDF que se sube.
Para ese robot vale también el del cuadro (`del_cuadro_del_escrito`), y solo si es un
código del manual. Nunca de las frases del argumento: solo de la celda del cuadro.
"""

from __future__ import annotations

from typing import Optional

EXTEMPORANEA = "RE9502"
RATIFICADA = "RE9901"


def del_texto_fijo(dictamen_html: Optional[str]) -> str:
    """RE9502 o RE9901 si el escrito es uno de los dos textos fijos del área; si no, ""."""
    if not dictamen_html:
        return ""
    from app.services.dictamen_stale import (
        _CANONICA_EXTEMPORANEA,
        _CANONICA_RATIFICADA,
        _texto_dictamen_normalizado,
    )

    texto = _texto_dictamen_normalizado(dictamen_html)
    # La ratificada manda: su texto nunca habla de extemporaneidad, pero una
    # glosa que fue extemporánea y después se ratificó lleva el de ratificada.
    if _CANONICA_RATIFICADA in texto:
        return RATIFICADA
    if _CANONICA_EXTEMPORANEA in texto:
        return EXTEMPORANEA
    return ""


def guardado_o_del_texto_fijo(glosa) -> str:
    """El código guardado; si no hay, el del texto fijo; si tampoco, ""."""
    guardado = (getattr(glosa, "codigo_respuesta", "") or "").strip().upper()
    return guardado or del_texto_fijo(getattr(glosa, "dictamen", None))


def del_cuadro_del_escrito(dictamen_html: Optional[str]) -> str:
    """El código de la celda «CÓDIGO RESPUESTA» del cuadro del escrito, si es un código
    del manual (`catalogo_glosas.CODIGOS_RESPUESTA`); si no, "". Se lee el del cuadro y
    no el primero que aparezca: el argumento puede nombrar otro código
    (`plata_de_la_version.codigo_de_respuesta_del_papel`)."""
    if not dictamen_html:
        return ""
    from app.services.catalogo_glosas import CODIGOS_RESPUESTA
    from app.services.plata_de_la_version import codigo_de_respuesta_del_papel

    codigo = (codigo_de_respuesta_del_papel(dictamen_html) or "").strip().upper()
    return codigo if codigo in CODIGOS_RESPUESTA else ""


def para_el_portal(guardado: Optional[str], dictamen_html: Optional[str]) -> str:
    """El código que el robot pone en el portal donde escribe la respuesta: el guardado;
    si no hay, el del texto fijo; si tampoco, el del cuadro del escrito que se escribe.
    Si no sale de ninguno, "": el robot no adivina (`motivo_de_los_renglones`)."""
    return (
        (guardado or "").strip().upper()
        or del_texto_fijo(dictamen_html)
        or del_cuadro_del_escrito(dictamen_html)
    )
