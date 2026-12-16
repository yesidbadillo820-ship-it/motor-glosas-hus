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
from datetime import date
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
_X000D = re.compile(r"\bX000D\b")


def _normalizado(texto: str | None) -> str:
    t = str(texto or "").replace("_x000D_", " ")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    t = t.replace("−", "-")
    t = _PUNTO_DE_MILES.sub("", t)
    # El salto de Excel que otra limpieza ya dejó sin los guiones («VALOR X000D
    # COBRADO»): sin esto, «$ X000D 4661400» no es una cifra.
    t = _X000D.sub(" ", t)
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
    "y no hay contrato que rija. Sin contrato, la referencia es la tarifa propia del "
    "hospital y el SOAT rige solo en su defecto (MG-06): un escrito que diga que se "
    "facturó a SOAT pleno, o que pida el pago conforme al manual SOAT, le da la razón "
    "a la entidad. La diferencia se defiende con la tarifa propia del hospital para "
    "ese servicio. Compruebe que el código SOAT y la UVB que usó la entidad son los "
    "del servicio y los del año de la atención. "
)
# Sin la tarifa propia en el catálogo del motor: el escrito no tiene con qué
# defender la diferencia (como el «sin la tarifa se pierde» del 16-09). NO LISTO.
EXPLICACION = _LO_QUE_DICE_LA_GLOSA + (
    "El motor no tiene la tarifa propia del hospital para ese servicio, y el escrito "
    "no la puede citar: solo dice que el hospital la aportará y pide la mesa de "
    "conciliación. Avise para cargarla y vuelva a analizar. Desde el motor no se "
    "acepta nada (Yesid, 24-11-2026)."
)
# Con la tarifa propia en el catálogo: el escrito la puede citar, como referencia
# (MG-06). Si se defiende o se acepta es plata (P-247): REVISAR, sin frenar el
# escrito. El título no lleva la marca de arriba; sale del papel por el apellido
# «LO DECIDE EL AUDITOR» (`html_a_texto._CUADROS_DE_TRABAJO`).
TITULO_CON_TARIFA_PROPIA = "LA ENTIDAD PAGA EL SOAT PLENO Y EL HOSPITAL COBRA SU TARIFA PROPIA"
EXPLICACION_CON_TARIFA_PROPIA = _LO_QUE_DICE_LA_GLOSA + (
    "El motor tiene la tarifa propia del hospital para ese servicio y se la da a la "
    "IA para que la cite. Antes de radicar, compruebe en el escrito la cifra y su "
    "fuente."
)


# ── La tarifa de la Unidad de Quemados (24-11-2026) ─────────────────────────
#
# De dónde sale el $ 1.553.800 del día del 106M02 de PROTEGER. Lo encontró el
# comando que Yesid corrió sobre las 404 resoluciones del HUS en \\Prime. Los
# correos de Costos y de Contratación del HUS a las EPS, de enero de 2020
# («CONTRATACION 31 ENERO 2020.docx» y «tarifas cups.docx»), citan:
#   - el Acuerdo de Junta Directiva No. 03 del 14 de febrero de 2018, artículo 1,
#     parágrafo primero: «Los servicios de la Unidad de Quemados serán facturados
#     a la tarifa establecida en el Decreto 2423 de 1996 (SOAT) (Compilado en el
#     Decreto 780 de 2016 del Ministerio de Salud y protección social, Título 3,
#     Capítulo 6, Anexo técnico 1.) vigente, más el 15%.»;
#   - (corregido el 24-11 en la tarde, con el acuerdo leído: el ajuste anual es el
#     art. 4 del propio acuerdo y el art. 4 de la Resolución 450 de 2024; la 159 es
#     el listado de tarifas) la Resolución 159 del 14 de marzo de 2018: las tarifas institucionales se
#     ajustan cada año con el incremento del SMLMV, «con base en lo establecido en
#     el Decreto 2423 de 1996».
# En el Decreto 2423 el SOAT se expresaba en salarios mínimos legales diarios: el
# 38625 (cuidado intermedio, Unidad de Quemados) son 26,64 y el 38635 (cuidado
# intensivo) 49,71 (hoja del HUS «VARIACION SOAT 2020_2023.xlsx»). La hoja del HUS
# «Manual Tarifario SOAT 2025 UVB OFICIAL.xlsx» pone el 106M02 y el 107M02 con el
# 38625, y el 111A01 y el 125A01 con el 38635.
# Yesid, 24-11-2026: «desde el motor no vamos aceptar nada ni parcial ni nada»
# (MG-25). Con estos datos la IA defiende la diferencia completa sin inventar la
# tarifa. El mismo día otra sesión dejó el aviso del SOAT en UVB (MG-23,
# `soat_sin_contrato`): su segundo intento se dispara si el escrito defiende con
# «SOAT pleno», «manual tarifario SOAT» o «Circular 047». Por eso la regla pide
# nombrar el Decreto 2423 por su número.
SOAT_DE_QUEMADOS: dict[str, tuple[str, float]] = {
    # CUPS del HUS: (código SOAT, salarios mínimos legales diarios del Decreto 2423)
    "106M02": ("38625", 26.64),
    "107M02": ("38625", 26.64),
    "111A01": ("38635", 49.71),
    "125A01": ("38635", 49.71),
}
# Salario mínimo legal mensual: 2025, Decreto 1572 de 2024; 2026, Decreto 1469 de 2025,
# mantenido por el Decreto 159 de 2026. Desde el 09-12-2026 (P-100) sale de
# `uvb.SMLMV_POR_VIGENCIA`: una sola cifra en todo el motor, con su fuente.
from app.services.uvb import SMLMV_POR_VIGENCIA as SMLMV  # noqa: E402

_CUPS_DE_QUEMADOS = re.compile(r"(?<![A-Z0-9])(" + "|".join(SOAT_DE_QUEMADOS) + r")(?![A-Z0-9])")
_PACIENTE_QUEMADO = re.compile(r"PACIENTE\s+QUEMADO|UNIDAD\s+DE\s+QUEMADOS")
_INTENSIVO = re.compile(r"CUIDADO\s+INTENSIVO|\bUCI\b")


def servicio_de_quemados(texto_glosa: str | None) -> tuple[str, float] | None:
    """(código SOAT, salarios mínimos diarios) si la glosa es de la Unidad de
    Quemados: por el CUPS del HUS o, sin él, por «paciente quemado» o «unidad de
    quemados» en el servicio. None si no lo es."""
    t = _normalizado(texto_glosa)
    m = _CUPS_DE_QUEMADOS.search(t)
    if m:
        return SOAT_DE_QUEMADOS[m.group(1)]
    if _PACIENTE_QUEMADO.search(t):
        return ("38635", 49.71) if _INTENSIVO.search(t) else ("38625", 26.64)
    return None


def tarifa_de_quemados(salarios_diarios: float, anio: int) -> int | None:
    """La tarifa del día: los salarios mínimos diarios por el SMLMV del año sobre
    30, a la centena más próxima. None si no se tiene el salario de ese año."""
    smlmv = SMLMV.get(anio)
    if not smlmv:
        return None
    return int(round(salarios_diarios * smlmv / 30 / 100)) * 100


def _hoy() -> date:
    return date.today()


def anio_para_la_vista_previa(hoy: date | None = None) -> int:
    """El año con que la vista previa mira si el escrito será el de quemados.

    La vista previa todavía no sabe el año del servicio, y miraba con el de hoy. Del
    1 de enero hasta que se cargue el salario mínimo del año nuevo en
    `uvb.SMLMV_POR_VIGENCIA`, ese año no tiene salario: `escrito_de_quemados` no se
    armaba y el recuadro volvía a decir «SOAT PLENO», lo que se arregló el 24-11-2026
    con la HUS0000574344. Salió el 14-12-2026, al correr las pruebas con el reloj
    adelantado al 12-02-2027 (lo propuso Claude).

    En enero, casi todo lo que se glosa es del año anterior: se mira con el último año
    que tiene su salario cargado, sin inventar el del año nuevo. El escrito no cambia:
    lo arma el análisis con el año del servicio.
    """
    anio = (hoy or _hoy()).year
    cargados = [a for a in SMLMV if a <= anio]
    return anio if anio in SMLMV or not cargados else max(cargados)


def _pesos(valor: int) -> str:
    return "$ " + f"{valor:,}".replace(",", ".")


def _parrafo_de_quemados(soat: str, salarios_diarios: float) -> str:
    factor = f"{salarios_diarios:.2f}".replace(".", ",")
    valores = "; ".join(
        f"{anio}: {_pesos(tarifa_de_quemados(salarios_diarios, anio))} por día"
        f" (salario mínimo {_pesos(SMLMV[anio])})"
        for anio in sorted(SMLMV)
    )
    return (
        "4. ESTE SERVICIO ES DE LA UNIDAD DE QUEMADOS, y la tarifa propia del hospital "
        "está en sus actos. Defiende TODA la diferencia con estos datos, citados así:\n"
        "   - el Acuerdo de Junta Directiva de la ESE HUS No. 03 del 14 de febrero de "
        "2018, artículo 1, parágrafo primero: los servicios de la Unidad de Quemados se "
        "facturan a la tarifa establecida en el Decreto 2423 de 1996 (SOAT), compilado "
        "en el Decreto 780 de 2016, Título 3, Capítulo 6, Anexo Técnico 1, vigente, más "
        "el 15 %;\n"
        "   - el artículo 4 del mismo acuerdo: las tarifas institucionales se ajustan cada "
        "año con el incremento del salario mínimo legal mensual vigente, con base en el "
        "Decreto 2423 de 1996. El acuerdo sigue vigente: la Resolución 054 del 30 de enero "
        "de 2026 de la ESE HUS (art. 38), que adopta el Manual de Tarifas Institucionales, "
        "y la Resolución 283 del 6 de agosto de 2026 (art. 37) hacen ese ajuste «de "
        "conformidad con el Acuerdo de Junta Directiva No. 003 de 2018»;\n"
        f"   - en el Decreto 2423 de 1996, el código SOAT {soat} vale {factor} salarios "
        f"mínimos legales diarios. Con el salario mínimo del año de la atención: "
        f"{valores};\n"
        "   - compara lo que facturó el hospital por día con esa tarifa. Si no la "
        "supera, dilo: el hospital facturó sin el 15 % adicional que el acuerdo "
        "autoriza para la Unidad de Quemados;\n"
        "   - el SOAT que el Decreto 780 de 2016, art. 2.5.3.6.1 (antes Decreto 887 de "
        "2001, art. 1) hace obligatorio sin acuerdo es el de la atención inicial de "
        "urgencias. Una estancia de varios días en la Unidad de Quemados ya no es esa "
        "atención inicial: dilo, salvo que la glosa diga que fue la atención inicial de "
        "urgencias.\n"
        "   Nombra el Decreto 2423 de 1996 por su número: no escribas «manual tarifario "
        "SOAT», «SOAT pleno» ni «Circular 047» para la tarifa del hospital. No escribas "
        "que el hospital aportará su tarifa después: ya está aquí. Pide el pago de toda "
        "la diferencia glosada y, si persiste la glosa, la mesa de conciliación."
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


def regla_para_la_ia(texto_glosa: str | None = None) -> str:
    """La regla del caso para la IA cuando, sin contrato, la entidad ya paga el
    SOAT pleno y glosa lo que el hospital cobró por encima. Con un servicio de la
    Unidad de Quemados (`servicio_de_quemados`), el punto 4 trae la tarifa del
    hospital y su fuente."""
    quemados = servicio_de_quemados(texto_glosa)
    punto_4 = (
        _parrafo_de_quemados(*quemados)
        if quemados
        else (
            "4. La diferencia solo se sostiene con la tarifa propia del hospital para ese "
            "servicio. Si el contexto trae esa tarifa (su resolución y su valor), cítala tal "
            "cual y compárala con lo que reconoce la entidad. Si no la trae, no la inventes "
            "ni afirmes que el valor cobrado se ajusta a una tarifa: escribe que el hospital "
            "aportará su tarifa institucional del servicio y solicita la mesa de "
            "conciliación."
        )
    )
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
        "contractual, ni una modificación unilateral del contrato.\n" + punto_4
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


# ── El escrito de la Unidad de Quemados lo arma el motor (24-11-2026) ────────
#
# La corrida real de la HUS0000574344 después del PR #1270, ya con la regla de
# arriba: la IA (gpt-oss-120b, en Groq) escribió «CÓDIGO 18300», un «vicio de
# modificación unilateral del contrato» con los arts. 1602 del C.C. y 871 del
# C.Co. (no hay contrato) y ninguna cifra, y el motor dejó el escrito NO LISTO.
# Todo lo que el escrito necesita está en la glosa (los días, lo facturado y lo
# que reconoce la entidad) y en este módulo (el acuerdo, la resolución y los
# salarios mínimos diarios). Yesid: «vamos paso a paso … hasta radicarla por
# medio del motor». Como el cobro doble (MG-21), el escrito lo arma el motor, sin
# la IA. Si falta un dato o las cifras no cuadran, no hay escrito: escribe la IA,
# con la regla.
#
# Lo que no se sabe no se escribe: el código SOAT sale del CUPS del HUS (no de
# «paciente quemado»), el año del salario mínimo lo da el análisis y, si lo que
# facturó el hospital pasa la tarifa del Decreto 2423 de ese año, el motor no
# afirma que no la pasa: escribe la IA.

_SERVICIO_SOAT: dict[str, str] = {
    "38625": "CUIDADO INTERMEDIO EN LA UNIDAD DE QUEMADOS",
    "38635": "CUIDADO INTENSIVO EN LA UNIDAD DE QUEMADOS",
}
# «IPS FACTURA 3 DIAS $ 4.661.400» (y «FACTURA 3DIAS 4661400», como lo muestra el
# portal de la entidad).
_FACTURADO_POR_DIAS = re.compile(
    r"\bFACTUR\w*\s+(?P<dias>\d{1,3})\s*DIAS?\b[^$\d]{0,15}\$?\s*(?P<valor>\d{5,})"
)
# «EL VALOR SE RECONOCERA DE ACUERDO AL MANUAL TARIFARIO UVB PLENO POR VALOR DE
# $ 1.216.300»: el valor que sigue al verbo, en la misma oración.
_RECONOCIDO_POR_DIA = re.compile(
    r"\bRECONOC\w*[^.;$]{0,120}?\bVALOR\s+DE\s*\$?\s*(?P<valor>\d{5,})"
)
# «SE GLOSA LA DIFERENCIA $ 1.012.500»
_DIFERENCIA_GLOSADA = re.compile(r"\bDIFERENCIA\s*(?:DE\s*)?\$?\s*(?P<valor>\d{4,})")

# 24-11-2026 (tarde): con los actos leídos (los subió Yesid). El ajuste anual con el
# salario mínimo está en el art. 4 del propio acuerdo; la Resolución 054 del 30-01-2026
# (art. 38), que unifica las tarifas institucionales y deroga las resoluciones que las
# crearon (art. 36: la 159 de 2018, la 450 de 2024), y la 283 del 06-08-2026 (art. 37)
# lo hacen «de conformidad con el Acuerdo de Junta Directiva No. 003 de 2018». La 124
# y la 283 de 2026 nombran además un «Acuerdo 002 de enero 30 de 2026» que no está en
# la carpeta de normatividad del HUS; la 054, del mismo día, cita en ese lugar el de 2018.
NORMAS_DE_QUEMADOS = (
    "ACUERDO 03 DE 2018 DE LA JUNTA DIRECTIVA DE LA ESE HUS, ART. 1, PARÁGRAFO PRIMERO, Y ART. 4",
    "RESOLUCIÓN 054 DE 2026 DE LA ESE HUS (MANUAL DE TARIFAS INSTITUCIONALES), ART. 38, Y "
    "RESOLUCIÓN 283 DE 2026, ART. 37 (AJUSTE ANUAL CON EL SALARIO MÍNIMO)",
    "DECRETO 2423 DE 1996 Y DECRETO 887 DE 2001, ART. 1 (HOY DECRETO 780 DE 2016, ART. 2.5.3.6.1)",
)


def _pesos_con_centavos(valor: float) -> str:
    entero, decimales = f"{valor:,.2f}".split(".")
    return "$ " + entero.replace(",", ".") + ("," + decimales if decimales != "00" else "")


# «CÓDIGO SOAT 38625», nunca «CÓDIGO 38625»: la red de los códigos de la glosa
# (`glosa_service._normalizar_codigo_dictamen`) cambia un número que no es CUPS
# por la causal, y el escrito decía «EL CÓDIGO TA0101 VALE 26,64 SALARIOS».
# Lo que dice «Lo que el motor leyó en la glosa» cuando el escrito es el de quemados
# (24-11-2026): sin cifras, porque ahí todavía no se sabe el año del servicio.
TARIFA_DE_QUEMADOS_EN_LA_PANTALLA = (
    "TARIFA INSTITUCIONAL DE LA UNIDAD DE QUEMADOS (ACUERDO 03 DE 2018 DE LA JUNTA "
    "DIRECTIVA DE LA ESE HUS, ART. 1, PARÁGRAFO PRIMERO): SOAT VIGENTE MÁS EL 15 %"
)


def escrito_de_quemados(
    texto_glosa: str | None,
    *,
    codigo: str,
    entidad: str,
    valor_objetado: str,
    anio: int | None,
) -> dict[str, str] | None:
    """El escrito para la glosa de tarifa de un servicio de la Unidad de Quemados,
    sin contrato, cuando la entidad reconoce el SOAT pleno y glosa la diferencia.

    Devuelve el argumento y los renglones del papel (servicio, contrato, tarifa,
    normas), o None si falta un dato o las cifras de la glosa no cuadran."""
    t = _normalizado(texto_glosa)
    if not t or not anio or not la_entidad_reconoce_el_soat_pleno(texto_glosa):
        return None
    m_cups = _CUPS_DE_QUEMADOS.search(t)
    m_fac = _FACTURADO_POR_DIAS.search(t)
    m_rec = _RECONOCIDO_POR_DIA.search(t)
    if not (m_cups and m_fac and m_rec):
        return None
    cups = m_cups.group(1)
    soat, salarios_diarios = SOAT_DE_QUEMADOS[cups]
    dias = int(m_fac.group("dias"))
    facturado = int(m_fac.group("valor"))
    reconocido = int(m_rec.group("valor"))
    if not 1 <= dias <= 90:
        return None
    por_dia = round(facturado / dias)
    # Lo facturado tiene que ser días enteros de una misma tarifa (a un peso por día).
    if abs(por_dia * dias - facturado) > dias or not 0 < reconocido < por_dia:
        return None
    m_dif = _DIFERENCIA_GLOSADA.search(t)
    if m_dif and abs(int(m_dif.group("valor")) - (por_dia - reconocido) * dias) > 100 * dias:
        return None
    tarifa = tarifa_de_quemados(salarios_diarios, anio)
    if not tarifa or por_dia > tarifa:
        return None
    smlmv = SMLMV[anio]
    con_el_15 = int(round(salarios_diarios * smlmv / 30 * 1.15 / 100)) * 100
    factor = f"{salarios_diarios:.2f}".replace(".", ",")
    servicio = _SERVICIO_SOAT[soat]
    glosa = f"LA GLOSA {codigo}" if codigo else "LA GLOSA"
    valor = str(valor_objetado or "").strip()
    por_valor = (
        f"POR VALOR OBJETADO DE {valor}"
        if valor and valor not in ("$ 0.00", "$0.00", "$ 0", "0")
        else "POR EL VALOR OBJETADO QUE CONSTA EN EL EXPEDIENTE"
    )
    pide = (
        f"DEL VALOR OBJETADO DE {valor}"
        if por_valor.startswith("POR VALOR")
        else "DEL VALOR OBJETADO"
    )
    unidad = "DÍA" if dias == 1 else "DÍAS"
    no_es_la_inicial = (
        f"UNA ESTANCIA DE {dias} DÍAS EN {servicio} NO ES LA ATENCIÓN INICIAL DE URGENCIAS: "
        "PARA ESTE SERVICIO RIGE LA TARIFA INSTITUCIONAL DEL HOSPITAL. "
        if dias >= 2
        else ""
    )
    argumento = (
        f"ESE HUS NO ACEPTA {glosa} APLICADA POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
        f"{entidad}, {por_valor}, SOBRE EL SERVICIO {cups} ({servicio}, CÓDIGO SOAT {soat}). "
        f"LA ENTIDAD RECONOCE {_pesos(reconocido)} POR DÍA, CON LA TARIFA SOAT EN UVB, Y GLOSA "
        f"LA DIFERENCIA CON LO FACTURADO: {dias} {unidad} POR {_pesos(facturado)}, ES DECIR, "
        f"{_pesos(por_dia)} POR DÍA. "
        "ENTRE EL HOSPITAL Y LA ENTIDAD NO HAY CONTRATO. SIN CONTRATO, EL SERVICIO SE "
        "FACTURA A LA TARIFA INSTITUCIONAL DEL HOSPITAL, Y LA DE LA UNIDAD DE QUEMADOS LA "
        "FIJÓ LA JUNTA DIRECTIVA DE LA ESE HUS EN EL ACUERDO 03 DEL 14 DE FEBRERO DE "
        "2018, ARTÍCULO 1, PARÁGRAFO PRIMERO: LOS SERVICIOS DE LA UNIDAD DE QUEMADOS SE "
        "FACTURAN A LA TARIFA ESTABLECIDA EN EL DECRETO 2423 DE 1996 (SOAT), COMPILADO EN "
        "EL DECRETO 780 DE 2016, TÍTULO 3, CAPÍTULO 6, ANEXO TÉCNICO 1, VIGENTE, MÁS EL 15 %. "
        "EL ARTÍCULO 4 DEL MISMO ACUERDO DISPONE QUE LAS TARIFAS INSTITUCIONALES SE "
        "AJUSTAN CADA AÑO DE ACUERDO CON EL INCREMENTO DEL SALARIO MÍNIMO LEGAL MENSUAL "
        "VIGENTE, CON BASE EN EL DECRETO 2423 DE 1996. EL ACUERDO SIGUE VIGENTE: LA "
        "RESOLUCIÓN 054 DEL 30 DE ENERO DE 2026 DE LA ESE HUS, QUE ADOPTA EL MANUAL DE "
        "TARIFAS INSTITUCIONALES (ART. 38), Y LA RESOLUCIÓN 283 DEL 6 DE AGOSTO DE 2026 "
        "(ART. 37) AJUSTAN LAS TARIFAS CADA AÑO CON EL INCREMENTO DEL SALARIO MÍNIMO, DE "
        "CONFORMIDAD CON EL ACUERDO 003 DE 2018. "
        f"EN ESE DECRETO, EL CÓDIGO SOAT {soat} VALE {factor} SALARIOS MÍNIMOS LEGALES DIARIOS. "
        f"CON EL SALARIO MÍNIMO DE {anio} ({_pesos(smlmv)}; "
        f"{_pesos_con_centavos(smlmv / 30)} DIARIOS) SON {_pesos(tarifa)} POR DÍA, Y CON EL "
        f"15 % DEL ACUERDO, {_pesos(con_el_15)}. "
        f"EL HOSPITAL FACTURÓ {_pesos(por_dia)} POR DÍA: NO SUPERA LA TARIFA DEL DECRETO "
        "2423 DE 1996 Y NO INCLUYE EL 15 % ADICIONAL QUE EL ACUERDO AUTORIZA PARA LA "
        "UNIDAD DE QUEMADOS. "
        # El considerando 5 del propio acuerdo transcribe el art. 1 del Decreto 887.
        "SEGÚN EL ARTÍCULO 1 DEL DECRETO 887 DE 2001 (HOY DECRETO 780 DE 2016, ART. "
        "2.5.3.6.1), QUE EL MISMO ACUERDO TRANSCRIBE, LAS TARIFAS DEL DECRETO 2423 DE 1996 "
        "SON DE OBLIGATORIO CUMPLIMIENTO EN LOS ACCIDENTES DE TRÁNSITO, LOS EVENTOS "
        "CATASTRÓFICOS Y LA ATENCIÓN INICIAL DE URGENCIAS SI NO HAY ACUERDO ENTRE LAS "
        "PARTES; EN LAS DEMÁS PRESTACIONES DE SERVICIOS DE SALUD SOLO SE UTILIZAN COMO "
        "TARIFAS DE REFERENCIA. "
        f"{no_es_la_inicial}"
        f"POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO {pide}. "
        "SE APORTA COPIA DEL ACUERDO 03 DE 2018. DE PERSISTIR LA OBJECIÓN, SE INVITA "
        "A MESA DE CONCILIACIÓN DE AUDITORÍA (ART. 23 DEC. 4747/2007). COMUNICACIONES: "
        "CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )
    return {
        "argumento": argumento,
        "servicio": f"{cups} — {servicio} (CÓDIGO SOAT {soat})",
        "contrato": "SIN CONTRATO PACTADO",
        "tarifa": (
            "TARIFA INSTITUCIONAL DE LA UNIDAD DE QUEMADOS (ACUERDO 03 DE 2018 DE LA JUNTA "
            f"DIRECTIVA DE LA ESE HUS, ART. 1, PARÁGRAFO PRIMERO): DECRETO 2423 DE 1996, CÓDIGO SOAT {soat}, {factor} "
            f"SALARIOS MÍNIMOS DIARIOS = {_pesos(tarifa)} POR DÍA EN {anio}, MÁS EL 15 %"
        ),
        "normas": "|".join(NORMAS_DE_QUEMADOS),
    }
