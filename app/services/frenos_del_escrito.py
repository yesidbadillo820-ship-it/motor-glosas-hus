"""Frenos del escrito que escribió la IA, sin llamar a la IA (25-11-2026, tarea 55).

Yesid, 25-11-2026, con el lote de la HUS0000577566 (FAMISANAR): «como se supone que
yo no se nada si estuviera en estos mismos momentos trabajando en el motor hubiera
enviado eso que salio a la entidad, entonces como saber que si efectivamente estaba
mal sin tener que copiar 43 conceptos…». El TA0201 de esa factura salió NO LISTO por
las normas derogadas, pero traía otras dos cosas que el motor no vio:

1. «PRIMERO, LA EPS APLICÓ UN CÓDIGO SOAT DIFERENTE AL CUPS FACTURADO (CÓDIGO 39130)».
   El 39130 no lo inventó la IA: el motor se lo dio en la «HOMOLOGACIÓN OFICIAL CUPS →
   SOAT» del prompt, porque es el SOAT del mismo servicio que el CUPS 890602 (se
   comprobó con el motor completo el 25-11). Lo falso es de quién es: lo que hizo la
   entidad solo consta en su glosa (`codigos_que_le_atribuye`). Y un código que no sale
   de ninguna parte (ni de la glosa, ni del expediente, ni de lo que el motor le dio a
   la IA) la entidad lo busca, no lo encuentra y ratifica (`codigos_sin_fuente`).
2. «TERCERO, EL DOCUMENTO SOLICITADO, FEV_…, SE ENCUENTRA ADJUNTO Y CUMPLE CON LO
   REQUERIDO POR LA ENTIDAD». La glosa de tarifa no pidió ningún documento
   (`documento_que_nadie_pidio`).
3. Y el bicarbonato salió LISTO sin la fila del Anexo 1 que el motor le había dado a
   la IA (P-253). El escrito que no nombra la fila no muestra por qué está financiado
   (`filas_que_no_nombra`).

Frenan y no corrigen, como en MP-13 («Frenar, no corregir», Yesid, 28-10): el escrito
queda NO LISTO con el motivo en una frase, y el auditor lo arregla o vuelve a
analizar. Aplicarlo a estos casos lo propuso Claude el 25-11. No reescriben el texto,
así que no son una red más (CLAUDE.md, «la regla de las redes»).
"""

from __future__ import annotations

import re
import unicodedata

# Las marcas van en el título del recuadro rojo, y `marcas_de_bloqueo` las lee.
MARCA_CODIGO_SIN_FUENTE = "EL ESCRITO NOMBRA UN CÓDIGO QUE NO SALE DE LA GLOSA NI DEL EXPEDIENTE"
MOTIVO_CODIGO_SIN_FUENTE = (
    "Nombra un código que no está en la glosa, ni en el expediente, ni en lo que el motor "
    "le dio a la IA"
)
MARCA_CODIGO_DE_LA_ENTIDAD = "EL ESCRITO LE ATRIBUYE A LA ENTIDAD UN CÓDIGO QUE LA GLOSA NO TRAE"
MOTIVO_CODIGO_DE_LA_ENTIDAD = "Dice que la entidad aplicó o usó un código que no está en su glosa"
MARCA_DOCUMENTO_QUE_NADIE_PIDIO = "EL ESCRITO HABLA DE UN DOCUMENTO QUE LA GLOSA NO PIDE"
MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO = (
    "Dice que la entidad pidió un documento, y la glosa no pide ninguno"
)
# 27-11-2026 (FOMAG HUS0000580849, P-44): el escrito que afirma el −15 % o el −20 % del
# contrato de FOMAG, que no está decidido.
MARCA_DESCUENTO_DE_FOMAG = (
    "EL ESCRITO AFIRMA EL DESCUENTO DEL CONTRATO DE FOMAG, QUE NO ESTÁ DECIDIDO"
)
MOTIVO_DESCUENTO_DE_FOMAG = (
    "Afirma el −15 % o el −20 % del contrato de FOMAG, que no está decidido (P-44)"
)
MARCA_FILA_QUE_NO_NOMBRA = "EL ESCRITO NO NOMBRA LA FILA DEL PLAN QUE LE DIO EL MOTOR"
MOTIVO_FILA_QUE_NO_NOMBRA = (
    "No nombra la fila del Anexo 1 (Res. 2765 de 2025) que el motor encontró para lo objetado"
)
# 09-12-2026 (P-43, G-73): el escrito que reconoce que lo facturado supera la tarifa de
# referencia y aun así pide el pago completo.
MARCA_EXCEDENTE_Y_PIDE_TODO = (
    "EL ESCRITO RECONOCE QUE LO FACTURADO SUPERA LA TARIFA DE REFERENCIA Y PIDE TODO"
)
MOTIVO_EXCEDENTE_Y_PIDE_TODO = (
    "Reconoce que lo facturado supera la tarifa de referencia y aun así pide el pago completo"
)


def _plano(texto: str) -> str:
    """En mayúsculas y sin tildes, para comparar."""
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


# ── 1 · El código sin fuente ─────────────────────────────────────────────
#
# Solo el número que el escrito presenta como código: «CÓDIGO 39130», «CÓDIGO SOAT
# 39130», «CUPS 890602», «CUM 20004032-4». Un número suelto no: puede ser una cifra,
# un folio o un año. Los códigos de glosa y de respuesta (TA0201, RE9901) tampoco:
# esos los pone el motor.
_RE_CODIGO = re.compile(
    r"\b(?:CODIGOS?|CUPS|CUM|SOAT)\b"
    r"(?:\s+(?:DE\s+LA\s+FACTURA|DEL\s+SERVICIO|SOAT|CUPS|CUM|IPS|INSTITUCIONAL|"
    r"INTERNO|PROPIO|UNICO\s+DE\s+MEDICAMENTOS))*"
    r"\s*(?:N[°ºO]?\.?\s*)?[:#]?\s*"
    r"(?P<codigo>[A-Z]{0,4}\d[0-9A-Z]*(?:-\d{1,3})?)\b"
)
_RE_CODIGO_DE_GLOSA = re.compile(r"^[A-Z]{2}\d{4}$")
#: 27-11-2026 (la recalificación del PC): «MANUAL TARIFARIO SOAT 2026» no nombra el
#: código 2026, nombra el año. Un SOAT tiene 5 cifras, un CUPS 6 y un CUM 8: cuatro
#: cifras entre 1990 y 2099 son un año.
_RE_UN_ANIO = re.compile(r"^(?:19[9]\d|20\d{2})$")


def _codigos_del_escrito(escrito: str) -> list[str]:
    vistos: list[str] = []
    for m in _RE_CODIGO.finditer(_plano(escrito)):
        codigo = m.group("codigo")
        if sum(ch.isdigit() for ch in codigo) < 4:
            continue
        if _RE_CODIGO_DE_GLOSA.match(codigo) or _RE_UN_ANIO.match(codigo):
            continue
        if codigo not in vistos:
            vistos.append(codigo)
    return vistos


def _esta_en(codigo: str, fuentes: str) -> bool:
    """¿El código sale en las fuentes? Al empezar una palabra: el CUPS 890602 sale en
    el código institucional 890602S1, y el 20004032 en el CUM 20004032-4."""
    base = codigo.split("-")[0]
    return bool(re.search(rf"(?<![0-9A-Z]){re.escape(base)}", fuentes))


def codigos_sin_fuente(escrito: str, fuentes: str) -> list[str]:
    """Los códigos que nombra el escrito y que no salen en ninguna de las fuentes.

    `fuentes` es todo lo que el escrito puede mostrar: el texto de la glosa, el de los
    soportes que se leyeron y lo que el motor le dio a la IA (el prompt, la tarifa).
    """
    todo = _plano(fuentes)
    return [c for c in _codigos_del_escrito(escrito) if not _esta_en(c, todo)]


# ── 1 bis · El código que el escrito le atribuye a la entidad ────────────
#
# 25-11-2026. El 39130 del TA0201 no lo inventó la IA: el motor se lo dio en la
# «HOMOLOGACIÓN OFICIAL CUPS → SOAT» del prompt, porque es el SOAT del mismo
# servicio que el CUPS 890602. Lo que la IA escribió mal es de quién es: «LA EPS
# APLICÓ UN CÓDIGO SOAT DIFERENTE AL CUPS FACTURADO (CÓDIGO 39130)». Lo que hizo la
# entidad solo consta en su glosa.
_RE_LA_ENTIDAD = re.compile(
    r"\bLA\s+(?:EPS|ENTIDAD|AUDITORIA|ASEGURADORA|ARL|PAGADORA)\b|\bEL\s+AUDITOR\b"
)
_RE_LO_QUE_HIZO = re.compile(
    r"\b(?:APLIC|LIQUID|UTILIZ|HOMOLOG|CAMBI|ASIGN|EMPLE|RECONOC|CODIFIC|RECODIFIC|"
    r"SUSTITU|REEMPLAZ)|\bUS(?:O|A|ARON)\b|\bTOM(?:O|A|ARON)\b"
)


def codigos_que_le_atribuye(escrito: str, texto_glosa: str) -> list[str]:
    """Los códigos que el escrito dice que la entidad aplicó, liquidó o usó, y que su
    glosa no trae. Se mira oración por oración: la entidad, lo que hizo y el código.
    """
    glosa = _plano(texto_glosa)
    hallados: list[str] = []
    for oracion in re.split(r"(?<=[.;])\s+", _plano(escrito)):
        if not (_RE_LA_ENTIDAD.search(oracion) and _RE_LO_QUE_HIZO.search(oracion)):
            continue
        for codigo in _codigos_del_escrito(oracion):
            if not _esta_en(codigo, glosa) and codigo not in hallados:
                hallados.append(codigo)
    return hallados


# ── 2 · El documento que nadie pidió ─────────────────────────────────────
#
# El escrito dice que la entidad pidió un documento: «EL DOCUMENTO SOLICITADO» (el
# del TA0201), «LOS SOPORTES REQUERIDOS POR LA ENTIDAD», «LO REQUERIDO POR LA
# ENTIDAD». «Los soportes que exige la Res. 2284» no: eso lo pide la norma.
_RE_DOCUMENTO_PEDIDO = re.compile(
    r"\bEL\s+DOCUMENTO\s+SOLICITADO\b|\bLOS\s+DOCUMENTOS\s+SOLICITADOS\b"
    r"|\b(?:EL|LOS|LA|LAS)\s+(?:DOCUMENTOS?|SOPORTES?)\s+(?:SOLICITAD|REQUERID|PEDID|EXIGID)"
    r"[OA]S?\s+POR\s+LA\s+(?:ENTIDAD|EPS|AUDITORIA)\b"
    r"|\bLO\s+(?:REQUERIDO|SOLICITADO|PEDIDO)\s+POR\s+LA\s+(?:ENTIDAD|EPS|AUDITORIA)\b"
)
# La glosa que habla de un documento: lo nombra, dice que falta o lo pide. Ante la
# duda cuenta como que lo pide, y el freno no sale. «ANEXO TARIFARIO» no cuenta: es
# el del contrato, no un documento que se aporte.
_RE_GLOSA_QUE_PIDE = re.compile(
    r"\b(?:SOPORT|DOCUMENT|ADJUNT|APORT|ALLEG|REMIT|ENVI[AEO]|SOLICIT|REQUIER|REQUERI|"
    r"FALTA|AUSENCIA|EVIDENCIA|HISTORIA\s+CLINICA|EPICRISIS|ORDEN|AUTORIZACI|MIPRES|"
    r"FORMULA\s+MEDICA|RESULTADO|DESCRIPCION\s+QUIRURGICA|REGISTRO|HOJA|COPIA|CERTIFICA)"
    r"|\bNO\s+SE\s+OBSERVA|\bNOTAS?\b|\bRIPS\b|\bCUV\b"
    r"|\bANEX(?:A|AN|AR|ARON|E|EN|ADOS?|ADAS?)\b|\bANEXO\s+TECNICO\b"
)
# Las causales cuyo objeto es un documento (soportes, autorización, pertinencia
# clínica), o la factura misma: ahí el documento lo pide la causal, aunque el texto
# no lo nombre.
_FAMILIAS_QUE_PIDEN_DOCUMENTOS = ("SO", "AU", "CL", "PE", "FA", "DE")


def documento_que_nadie_pidio(escrito: str, texto_glosa: str, codigo: str) -> str:
    """La frase del escrito que dice que la entidad pidió un documento, cuando la glosa
    no pide ninguno; "" si no hay.

    Solo en las causales que no son de documentos (tarifa, cobertura) y con una glosa
    que no nombra ni echa de menos ningún documento. Ante la duda, no frena.
    """
    familia = _plano(codigo)[:2]
    if not familia or familia in _FAMILIAS_QUE_PIDEN_DOCUMENTOS:
        return ""
    if _RE_GLOSA_QUE_PIDE.search(_plano(texto_glosa)):
        return ""
    m = _RE_DOCUMENTO_PEDIDO.search(_plano(escrito))
    return m.group(0) if m else ""


# ── 2b · El descuento de FOMAG que no está decidido (P-44) ─────────────────

#: Cuando Yesid decida P-44 (¿el SOAT −15 % de la malla o el −20 % del catálogo y del
#: Acta 012?), este freno se cambia por la cuenta del que rija.
DESCUENTO_DE_FOMAG_DECIDIDO = False

_RE_PORCENTAJE_DE_DESCUENTO = re.compile(
    r"(?:[-\u2212\u2013]\s*|\bMENOS\s+(?:EL\s+)?|\bDESCUENTO\s+DEL?\s+)"
    r"(?:\d{1,2}|VEINTE|QUINCE|DIEZ|CINCO)\s*(?:%|POR\s*CIENTO)"
)
_RE_EL_CONTRATO = re.compile(r"PACTAD|CONTRAT|\bACTA\b|ACUERDO|CONVENI|NEGOCIACI|TARIFA|\bSOAT\b")
#: «La entidad liquidó con el −20 %» cuenta lo que hizo la entidad: no lo afirma el HUS.
_RE_LO_HIZO_LA_ENTIDAD = re.compile(
    r"\b(?:LA\s+ENTIDAD|FOMAG|LA\s+EPS|EL\s+PAGADOR|LA\s+FIDUPREVISORA)\b[^.;]{0,60}?"
    r"\b(?:LIQUID|APLIC[OÓ]|RECONOC|PAG[OÓ]|DESCONT)"
)


def descuento_de_fomag_que_afirma(escrito: str, eps: str) -> str:
    """La frase con que el escrito afirma el −X % del contrato de FOMAG; "" si no hay.

    27-11-2026 (HUS0000580849). La IA escribió que lo facturado «corresponde
    exactamente» al Acta 012 con el −15 % y, en el mismo escrito, citó el −20 %. El
    descuento de FOMAG no está decidido (P-44), y el motor no da por buena ninguna
    cuenta del −X % hasta que se decida (P-103). Solo con FOMAG, y no cuando el escrito
    cuenta lo que hizo la entidad."""
    if DESCUENTO_DE_FOMAG_DECIDIDO or "FOMAG" not in _plano(eps):
        return ""
    # Sin partir en «NO. 012»: el punto de una abreviatura antes de un número no cierra.
    for frase in re.split(r"(?<=[.;])\s+(?!\d)|\n+", _plano(escrito)):
        if (
            _RE_PORCENTAJE_DE_DESCUENTO.search(frase)
            and _RE_EL_CONTRATO.search(frase)
            and not _RE_LO_HIZO_LA_ENTIDAD.search(frase)
        ):
            return frase.strip()[:200]
    return ""


# ── 2c · El escrito que reconoce el excedente y pide todo (P-43) ──────────
#
# Yesid, 09-12-2026 (G-73: «E: de acuerdo con la propuesta de cada una»); lo propuesto:
# «Se frena (NO LISTO), para que el auditor lo mire. Un escrito que se contradice en la
# cifra le da a la entidad el argumento para ratificar». Salió de la batería 9c39ebc3
# (13-10-2026, N17): el escrito reconocía que lo facturado supera la tarifa de
# referencia (MG-06) y pedía el pago íntegro, y salía LISTO.

_RE_LO_FACTURADO = re.compile(
    r"\b(?:LO\s+FACTURADO|(?:EL\s+)?VALOR\s+FACTURADO|LO\s+COBRADO|(?:EL\s+)?VALOR\s+COBRADO)\b"
)
_RE_SUPERA = re.compile(
    r"\b(?:SUPERA|EXCEDE|SOBREPASA|ES\s+SUPERIOR\s+A|ES\s+MAYOR\s+(?:A|QUE)|"
    r"ESTA\s+POR\s+ENCIMA\s+DE)\b"
)
_RE_LA_REFERENCIA = re.compile(
    r"\bTARIFA\s+(?:INSTITUCIONAL\s+)?(?:DE\s+)?REFERENCIA\b|\bVALOR\s+DE\s+REFERENCIA\b|"
    r"\bTARIFA\s+INSTITUCIONAL\b"
)
#: «La entidad afirma que lo facturado supera…» cuenta lo que dice la entidad, y el
#: escrito lo está refutando: no lo reconoce el HUS.
_RE_LO_DICE_LA_ENTIDAD = re.compile(
    r"\b(?:LA\s+ENTIDAD|LA\s+EPS|EL\s+PAGADOR)\b[^.;]{0,40}?"
    r"\b(?:AFIRMA|SENALA|ALEGA|ARGUMENTA|SOSTIENE|INDICA|MANIFIESTA|CONSIDERA|GLOSA|OBJETA)"
)
_RE_LO_NIEGA = re.compile(
    r"\bNO\s+(?:SUPERA|EXCEDE|SOBREPASA|ES\s+SUPERIOR|ES\s+MAYOR|ESTA\s+POR\s+ENCIMA)\b|"
    r"\bSIN\s+SUPERAR\b"
)
#: El escrito que acepta algo (la diferencia, una parte) no pide todo.
_RE_ACEPTA_ALGO = re.compile(
    r"\bACEPTA(?:\s+LA)?\s+(?:DIFERENCIA|PARCIAL|EL\s+EXCEDENTE|EL\s+MAYOR\s+VALOR)|"
    r"\bACEPTA\s+GLOSA\s+\$|\bRE9801\b|\bRE970[12]\b"
)
_RE_PIDE_TODO = re.compile(
    r"\bNO\s+ACEPTA\b|\bRE9901\b|\bRE9602\b|\bPAGO\s+(?:TOTAL|INTEGRO|INTEGRAL|COMPLETO)\b|"
    r"\bLEVANTAMIENTO\s+(?:TOTAL|INTEGRAL|DE\s+LA\s+TOTALIDAD)\b"
)


def reconoce_el_excedente_y_pide_todo(escrito: str) -> str:
    """La frase con que el escrito reconoce que lo facturado supera la tarifa de
    referencia, si además pide el pago completo; "" si no hay (P-43).

    No cuenta la frase que cuenta lo que afirma la entidad, la que lo niega («NO
    SUPERA»), ni el escrito que acepta algo: la diferencia, una parte o el excedente.
    """
    plano = _plano(escrito)
    if _RE_ACEPTA_ALGO.search(plano) or not _RE_PIDE_TODO.search(plano):
        return ""
    for frase in re.split(r"(?<=[.;])\s+(?!\d)|\n+", plano):
        if (
            _RE_LO_FACTURADO.search(frase)
            and _RE_SUPERA.search(frase)
            and _RE_LA_REFERENCIA.search(frase)
            and not _RE_LO_DICE_LA_ENTIDAD.search(frase)
            and not _RE_LO_NIEGA.search(frase)
        ):
            return frase.strip()[:200]
    return ""


# ── 3 · La fila del plan que el escrito no nombra ────────────────────────


def filas_que_no_nombra(escrito: str, filas: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Las filas del Anexo 1 (número, nombre) que el escrito no nombra por su número.

    `filas` son las que el motor le dio a la IA con «SE PUEDE AFIRMAR» o «SE PUEDE
    AFIRMAR SOLO CON ESA CONDICIÓN» (`cobertura_pbs.filas_que_se_le_dieron`). El número
    cuenta suelto, no dentro de una cifra («$ 974.000») ni de otro número.
    """
    plano = _plano(escrito)
    faltan: list[tuple[int, str]] = []
    for n, nombre in filas:
        # «N.° 974,» sí; «$ 974.000» y «1974» no.
        if not re.search(rf"(?<![\d$])(?<!\d[.,]){n}(?!\d)(?![.,]\d)", plano):
            faltan.append((n, nombre))
    return faltan
