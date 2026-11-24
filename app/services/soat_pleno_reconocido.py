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
- el motor recomienda REVISAR con el recuadro de abajo, que no viaja en el papel
  que se radica;
- si el catálogo de tarifas propias del motor no trae el servicio (el 106M02 de
  PROTEGER no está), el título del recuadro es una marca de `marcas_de_bloqueo`
  y el escrito queda NO LISTO: no tiene con qué defender la diferencia. Si lo
  trae, el escrito la puede citar como referencia y queda solo el REVISAR, como
  los demás avisos de tarifa «LO DECIDE EL AUDITOR». Así no se tranca al que
  decide defenderla y corrige con «Refinar».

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


_LO_QUE_DICE_LA_GLOSA = (
    "La glosa dice que la entidad reconoce el servicio a la tarifa SOAT (UVB) plena, "
    "y no hay contrato que rija. Sin contrato, ese es el manual que rige: un escrito "
    "que diga que se facturó a SOAT pleno, o que pida el pago conforme al manual "
    "SOAT, le da la razón a la entidad. La diferencia solo se defiende con la tarifa "
    "propia del hospital para ese servicio. Antes de decidir, compruebe que el código "
    "SOAT y la UVB que usó la entidad son los del servicio y los del año de la "
    "atención. "
)
# Sin la tarifa propia en el catálogo del motor: el escrito no tiene con qué
# defender la diferencia (como el «sin la tarifa se pierde» del 16-09). NO LISTO.
EXPLICACION = _LO_QUE_DICE_LA_GLOSA + (
    "El catálogo de tarifas propias del motor no trae ese servicio. Si el hospital "
    "tiene la tarifa, avise para cargarla en el catálogo y vuelva a analizar; sin "
    "ella, el escrito no la puede citar. Si no la tiene, use «✓ Aceptar 100%» y vuelva "
    "a analizar. El motor no recomienda defender el 100 %."
)
# Con la tarifa propia en el catálogo: el escrito la puede citar, como referencia
# (MG-06). Si se defiende o se acepta es plata (P-247): REVISAR, sin frenar el
# escrito. El título no lleva la marca de arriba; sale del papel por el apellido
# «LO DECIDE EL AUDITOR» (`html_a_texto._CUADROS_DE_TRABAJO`).
TITULO_CON_TARIFA_PROPIA = "LA ENTIDAD PAGA EL SOAT PLENO Y EL HOSPITAL COBRA SU TARIFA PROPIA"
EXPLICACION_CON_TARIFA_PROPIA = _LO_QUE_DICE_LA_GLOSA + (
    "El catálogo del motor sí trae la tarifa propia del hospital para ese servicio, y "
    "el escrito la puede citar como referencia. Si se defiende esa tarifa o se acepta "
    "la diferencia lo decide el auditor: si la acepta, use «✓ Aceptar 100%» y vuelva "
    "a analizar. El motor no recomienda defender el 100 %."
)


# ── La regla para la IA ─────────────────────────────────────────────────────
# 24-11-2026, la corrida real de la HUS0000574344 con el arreglo anterior ya
# puesto. Sin el texto fijo escribió la IA, y escribió lo mismo con otras
# palabras: «aplicada con tarifa supletoria SOAT pleno», «la entidad intenta una
# modificación unilateral del contrato» (con «no existe contrato» en la misma
# frase), los arts. 1602 del C.C. y 871 del C.Co., y «la normativa exige cumplir
# los topes del manual SOAT». Era el motor el que se lo decía: la calculadora
# del prompt de tarifas trae «Sin contrato pactado: aplica SOAT PLENO… cualquier
# descuento de la EPS es UNILATERAL». Yesid: «no vamos aceptar nada, sigue con
# los arreglos pertinentes». La regla es un dato del caso, como la del cobro
# doble: va al final del prompt del sistema y manda sobre esa calculadora.
TITULO_DE_LA_REGLA = (
    "LA ENTIDAD YA RECONOCE EL SERVICIO A TARIFA SOAT (UVB) PLENA. ESTE DATO MANDA "
    "SOBRE LA CALCULADORA TARIFARIA DE ARRIBA."
)


def regla_para_la_ia() -> str:
    """La regla del caso para la IA cuando, sin contrato, la entidad ya paga el
    SOAT pleno y glosa lo que el hospital cobró por encima."""
    return (
        f"{TITULO_DE_LA_REGLA}\n"
        "La glosa dice que la entidad liquida el servicio con el manual tarifario SOAT "
        "(UVB) pleno y glosa la diferencia con lo que cobró el hospital. No hay contrato "
        "que rija.\n"
        "REGLA DE ESTE CASO:\n"
        "1. No escribas que el hospital facturó a SOAT pleno, a tarifa supletoria SOAT "
        "ni conforme al manual SOAT: cobró más que ese manual, y decirlo le da la razón "
        "a la entidad. En la casilla <tarifa> no escribas SOAT ni UVB.\n"
        "2. No escribas que la entidad aplicó un descuento, que no señala la norma o que "
        "no aporta el desglose: la entidad nombró el manual y el valor que reconoce.\n"
        "3. Sin contrato, no invoques los principios de un contrato: ni el art. 1602 del "
        "Código Civil, ni el art. 871 del Código de Comercio, ni la buena fe "
        "contractual, ni una modificación unilateral del contrato.\n"
        "4. La diferencia solo se sostiene con la tarifa propia del hospital para ese "
        "servicio. Si el contexto trae esa tarifa (su resolución y su valor), cítala tal "
        "cual y compárala con lo que reconoce la entidad. Si no la trae, no la inventes "
        "ni afirmes que el valor cobrado se ajusta a una tarifa: escribe que el hospital "
        "aportará su tarifa institucional del servicio y solicita la mesa de "
        "conciliación."
    )


def recuadro(*, con_tarifa_propia: bool = False) -> str:
    """El aviso para el gestor. No viaja en el papel que se radica:
    `quitar_cuadros_de_trabajo` lo quita por su título.

    Sin la tarifa propia en el catálogo, el título es la marca de
    `marcas_de_bloqueo` y el escrito queda NO LISTO. Con ella, solo REVISAR."""
    titulo = TITULO_CON_TARIFA_PROPIA if con_tarifa_propia else MARCA_SOAT_PLENO_RECONOCIDO
    texto = EXPLICACION_CON_TARIFA_PROPIA if con_tarifa_propia else EXPLICACION
    return (
        '<div style="background:#fef3c7;border-left:4px solid #d97706;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ {titulo}: '
        "LO DECIDE EL AUDITOR</h4>"
        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
        f"{escape(texto)}</p></div>"
    )
