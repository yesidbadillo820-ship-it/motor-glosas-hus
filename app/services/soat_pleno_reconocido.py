"""La entidad ya reconoce la tarifa SOAT plena: lo decide el auditor.

24-11-2026 — salió de la primera de las 15 facturas del 17-11, la HUS0000574344
(PROTEGER, TA0101, sin contrato). Yesid: «prueba, error, corrección,
implementación». La glosa dice:

    «… ( IPS NO RED SIN LEGALIZACION DE SERVICIOS CONTRADOS) EL VALOR SE
    RECONOCERA DE ACUERDO AL MANUAL TARIFARIO UVB PLENO POR VALOR DE $ 1.216.300
    SE GLOSA LA DIFERENCIA $ 1.012.500»

Los $ 1.216.300 del día son el código SOAT 38625 (cuidado intermedio en la
unidad de quemados, 100,44 UVB × $ 12.110), y el servicio es del centro de costo
de quemados. El hospital lo cobró a $ 1.553.800 el día con su código propio.

Sin contrato, el motor escribía su texto fijo de tarifa
(`glosa_service.generar_texto_injustificada`), que con esta glosa dice tres
cosas falsas:
- «LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA», cuando el hospital cobró
  por encima del SOAT pleno;
- «LA GLOSA CARECE DE EVIDENCIA DE UNA TARIFA DISTINTA», cuando la glosa dice
  cuál es y cuánto vale;
- pide «EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO CONFORME AL MANUAL
  TARIFARIO SOAT», que es lo que la entidad ya pagó.

Cuando la entidad ya paga el SOAT pleno, la diferencia solo se defiende con la
tarifa propia del hospital para ese servicio (MG-06), y eso es plata: lo decide
el auditor. Por eso:
- este módulo lee la glosa (las palabras de la entidad, no el escrito): es un
  dato, no otra red que reescribe el texto;
- con él, el texto fijo no se usa (`glosa_service.analizar`, como la glosa de
  pertinencia de OT-003);
- el motor recomienda REVISAR y deja el escrito NO LISTO con el recuadro de
  abajo, cuyo título es una marca de `marcas_de_bloqueo` (no viaja en el papel
  que se radica).

No cuenta si la entidad paga el SOAT con un descuento («SOAT −20 %»): ahí el texto
fijo dice lo cierto, que sin contrato no cabe el descuento.
"""

from __future__ import annotations

import re
import unicodedata
from html import escape

from app.services.marcas_de_bloqueo import MARCA_SOAT_PLENO_RECONOCIDO

# Lo que hace la entidad con el valor: lo reconoce, lo paga, lo liquida. Sin
# «PAGADOR» ni «PAGADORA», que es quien paga, no lo que paga.
_VERBO = (
    r"\b(?:RECONOC\w*"
    r"|PAG(?:A|AN|O|AR|ARA|ARAN|ADO|ADA|UE|UEN)"
    r"|LIQUID\w*"
    r"|CANCEL(?:A|AN|O|AR|ARA|ARAN|ADO|ADA))\b"
)
# La tarifa SOAT (o UVB) plena, como la escriben las entidades.
_PLENO = (
    r"(?:\b(?:SOAT|UVB)(?:\s+(?:SOAT|UVB))?\s+PLEN[OA]S?\b"
    r"|\bPLEN[OA]S?\s+(?:DEL?\s+)?(?:MANUAL\s+(?:TARIFARIO\s+)?)?(?:SOAT|UVB)\b)"
)
# Entre el verbo y la tarifa, la misma oración: sin punto ni punto y coma.
_RECONOCE_EL_PLENO = re.compile(rf"{_VERBO}(?P<entre>[^.;]{{0,90}}?){_PLENO}")
_NEGADO = re.compile(r"\b(?:NO|NI)\s+(?:SE\s+)?$")
_NEGACION_ENTRE = re.compile(r"\b(?:NO|NI)\b")
# Un descuento sobre el SOAT («SOAT −20 %», «UVB MENOS 5 %»): no es el pleno.
_DESCUENTO_SOAT = re.compile(r"\b(?:SOAT|UVB)\b[^.;]{0,25}?(?:-|MENOS)\s*\d+(?:,\d+)?\s*%")
# 1.216.300 → 1216300: el punto de miles no corta la oración.
_PUNTO_DE_MILES = re.compile(r"(?<=\d)[.,](?=\d{3}\b)")


def _normalizado(texto: str | None) -> str:
    t = str(texto or "").replace("_x000D_", " ")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    t = t.replace("−", "-")
    t = _PUNTO_DE_MILES.sub("", t)
    return re.sub(r"\s+", " ", t)


def la_entidad_reconoce_el_soat_pleno(texto_glosa: str | None) -> bool:
    """¿La glosa dice que la entidad reconoce (paga, liquida) el servicio a la
    tarifa SOAT o UVB plena?

    Lee la glosa de la entidad, no el escrito del hospital. «IPS FACTURA A SOAT
    PLENO» no cuenta: eso es lo que cobró el hospital, no lo que paga la entidad.
    """
    t = _normalizado(texto_glosa)
    if not t or _DESCUENTO_SOAT.search(t):
        return False
    for m in _RECONOCE_EL_PLENO.finditer(t):
        if _NEGACION_ENTRE.search(m.group("entre")):
            continue
        if _NEGADO.search(t[max(0, m.start() - 12) : m.start()]):
            continue
        return True
    return False


EXPLICACION = (
    "La glosa dice que la entidad reconoce el servicio a la tarifa SOAT (UVB) plena, "
    "y no hay contrato que rija. Sin contrato, ese es el manual que rige: un escrito "
    "que diga que se facturó a SOAT pleno, o que pida el pago conforme al manual "
    "SOAT, le da la razón a la entidad. La diferencia solo se defiende con la tarifa "
    "propia del hospital para ese servicio. Antes de decidir, compruebe que el código "
    "SOAT y la UVB que usó la entidad son los del servicio y los del año de la "
    "atención. Si el hospital tiene esa tarifa, el escrito tiene que citarla, con su "
    "resolución y su valor. Si no la tiene, use «✓ Aceptar 100%» y vuelva a analizar. "
    "El motor no recomienda defender el 100 %."
)


def recuadro() -> str:
    """El aviso para el gestor. No viaja en el papel que se radica: su título es
    una marca de `marcas_de_bloqueo` y `quitar_cuadros_de_trabajo` lo quita."""
    return (
        '<div style="background:#fef3c7;border-left:4px solid #d97706;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ {MARCA_SOAT_PLENO_RECONOCIDO}: '
        "LO DECIDE EL AUDITOR</h4>"
        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
        f"{escape(EXPLICACION)}</p></div>"
    )
