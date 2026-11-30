"""El hecho que afirma la entidad y que el escrito no puede desmentir sin la historia clínica.

14-10-2026 — decisión de Yesid sobre la batería b5dd0fd1 (hallazgos H08 —caso
N11, ARL— y N09-B —caso N09, autorización—). La pregunta fue: «Cuando la
entidad afirma un hecho que el escrito no puede desmentir sin la historia
clínica a la vista (ARL: "el medicamento no se relaciona con el accidente"; AU:
"se autorizó otro estudio"), ¿qué hace el escrito?». La respuesta de Yesid:

    «Como el cobro doble — No niega el hecho: ofrece la historia clínica y
    discute la consecuencia ("si se confirma, se reconoce"; la falta de
    autorización no exime del pago de lo prestado). Si lo niega, segundo
    intento y NO LISTO, como en MG-01.»

Lo que pasaba: en N11 los tres escritos afirmaron que la cefazolina «se
administró en el marco de un accidente de trabajo» o que «está relacionado con
el accidente», y en N09 uno dijo que el estudio «no requiere autorización
previa» y otro llamó «supuestos» a los apoyos diagnósticos distintos. Ninguno
tenía la historia clínica a la vista, y los seis salieron LISTO.

Es el mismo mecanismo de MG-01 (el cobro doble y la diferencia de cantidades):

- un dato para la IA, la «REGLA DE ESTE CASO» (`regla_para_la_ia`), que le dice
  qué no puede negar y con qué fórmula contesta;
- un detector de que el escrito niega el hecho (`donde_niega_el_hecho`), que
  pide un segundo intento y, si la IA insiste, deja el escrito NO LISTO
  (`recuadro_no_listo`, con la marca de `marcas_de_bloqueo`). Como en MG-01,
  decir que la entidad no lo probó o que la carga de la prueba es suya también
  es negarlo;
- en la ARL, como en MG-01, el motor recomienda REVISAR
  (`aviso_lo_decide_el_auditor`).

26-11-2026 (P-251, MG-25). Yesid: «el motor nunca va aceptar nada…» y, sobre la
fórmula de MG-01, «si quítelo también, no se acepta nada». La fórmula ya no dice «y
que, si se confirma que no guarda relación, reconoce ese valor»: el hospital verifica
la relación en la historia clínica y la pone a disposición de la entidad en la mesa
de conciliación. Y el aviso ya no recomienda dejar de defender.

Solo cuando no hay historia clínica a la vista (`historia_a_la_vista`): ningún
documento leído podía traerla. Y cada causal por su lado (`causales_con_el_hecho`):
la regla, el segundo intento y el freno miran la parte de la glosa y del
escrito de la causal que trae el hecho.

Revisión en contra del 14-10-2026 (R-01 a R-12): el freno leía el escrito
entero y marcaba lo que otra causal decía de sí misma; «accidente
cerebrovascular» y «tarifa SOAT» contaban como accidente; la carga de la prueba
y el REVISAR de MG-01 habían quedado fuera; un soporte cualquiera apagaba la
regla; y «se autorizó el servicio pero no se adjunta» contaba como otro estudio.

Lo que este módulo no hace (preguntas abiertas para Yesid, en el informe del
14-10-2026): no cambia la acción recomendada en la autorización (allí la
consecuencia que decidió Yesid es defender el pago de lo prestado), no mira las
glosas de cantidad («se autorizaron 3 días y se facturan 5») ni la de
pertinencia en una ARL («no pertinente para el manejo de las lesiones»).
"""

from __future__ import annotations

import functools
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from html import escape as _escape

# Los dos hechos de la decisión del 14-10-2026.
HECHO_EVENTO = "evento"  # ARL (o SOAT): «el servicio no se relaciona con el accidente»
HECHO_AUTORIZACION = "autorizacion"  # AU: «la autorización es de otro estudio»

# La marca del recuadro rojo del final: la misma de `marcas_de_bloqueo`, que la
# convierte en el motivo del NO LISTO.
MARCA_NO_LISTO = "NIEGA UN HECHO QUE SOLO PRUEBA LA HISTORIA CLÍNICA"

# La regla del segundo intento (`_bloquea` de `glosa_service` la cuenta).
REGLA_DEL_SEGUNDO_INTENTO = "niega_un_hecho_sin_historia_clinica"

# El aviso del REVISAR de la ARL (como «COBRO DOBLE SEÑALADO: LO DECIDE EL AUDITOR»).
TITULO_LO_DECIDE_EL_AUDITOR = "LO DECIDE EL AUDITOR"


def _llano(texto: str) -> str:
    n = unicodedata.normalize("NFKD", str(texto or "").upper())
    return " ".join(
        re.sub(r"[^A-Z0-9]+", " ", "".join(c for c in n if not unicodedata.combining(c))).split()
    )


# ── 0. ¿Hay historia clínica a la vista? ─────────────────────────────────
#
# 14-10-2026 (revisión en contra, R-04): la decisión habla de cuando no se
# tiene «la historia clínica a la vista», y la regla se apagaba con cualquier
# soporte leído: con solo la factura (FEV) no había regla, ni segundo intento,
# ni NO LISTO. Ahora cuenta qué se leyó. La regla vale si todo lo leído es de
# facturación (la factura, el comprobante, el RIPS, el CUV), que no puede
# desmentir el hecho; con un documento clínico, con la autorización o con uno
# que no se sabe qué es (un PDF subido a mano, el mapa del auditor forense),
# no se aplica, como antes.
_LO_QUE_NO_DESMIENTE_EL_HECHO = frozenset({"factura", "comprobante", "rips", "cuv"})
_RE_TEXTO_DE_UN_DOCUMENTO = re.compile(r"\S")


def _clases_de_lo_leido(contexto_pdf: str, pdfs_raw: Iterable | None) -> list[str | None]:
    from app.services.extractor_folios import (
        _BLOQUE_FORENSE,
        _ENCABEZADO_DE_SOPORTE,
        _clase_del_soporte,
    )

    clases: list[str | None] = []
    texto = contexto_pdf or ""
    if _RE_TEXTO_DE_UN_DOCUMENTO.search(texto):
        if _BLOQUE_FORENSE.search(texto):
            clases.append(None)
        encabezados = list(_ENCABEZADO_DE_SOPORTE.finditer(texto))
        if not encabezados:
            clases.append(None)  # texto sin decir de qué documento es
        for m in encabezados:
            clases.append(_clase_del_soporte(m.group(2)))
    for pdf in pdfs_raw or ():
        nombre = pdf[0] if isinstance(pdf, (tuple, list)) and pdf else ""
        clases.append(_clase_del_soporte(str(nombre or "")))
    return clases


def historia_a_la_vista(contexto_pdf: str = "", pdfs_raw: Iterable | None = None) -> bool:
    """¿Lo leído (texto de soportes y PDF para lectura directa) podía traer la
    historia clínica o la autorización? False solo si no se leyó nada o si todo
    lo leído es de facturación (`_LO_QUE_NO_DESMIENTE_EL_HECHO`)."""
    clases = _clases_de_lo_leido(contexto_pdf, pdfs_raw)
    return any(c not in _LO_QUE_NO_DESMIENTE_EL_HECHO for c in clases)


# ── 1. ¿Qué hecho afirma la entidad? ─────────────────────────────────────

# El accidente o el evento. 14-10-2026 (revisión en contra, R-02): el
# accidente con nombre es el de trabajo o el de tránsito (o «laboral»); el
# «accidente cerebrovascular» o «isquémico» es un diagnóstico y nunca cuenta.
# «Accidente» a secas, «evento», «lesión», «siniestro» y el «origen común» solo
# cuentan en una glosa de riesgos laborales o de tránsito (`_habla_de_un_accidente`):
# en una EPS son una glosa de pertinencia clínica, que se defiende con la
# autonomía del médico y que la decisión del 14-10 no tocó.
_ACCIDENTE_CON_NOMBRE = r"ACCIDENTE\s+(?:DE\s+(?:TRABAJO|TR[ÁA]NSITO)|LABORAL)\b"
_NO_ES_UN_ACCIDENTE = (
    r"(?!\s+(?:CEREBRO\w*|CEREBRAL\w*|ISQU[ÉE]MIC\w*|VASCULAR\w*|HEMORR[ÁA]GIC\w*|TRANSITORI\w*))"
)
_EVENTO = (
    r"(?:ACCIDENTE(?:\s+(?:DE\s+(?:TRABAJO|TR[ÁA]NSITO)|LABORAL))?\b"
    + _NO_ES_UN_ACCIDENTE
    + r"|SINIESTRO|ENFERMEDAD\s+(?:LABORAL|PROFESIONAL)|ATEL|EVENTO|LESI[ÓO]N(?:ES)?)\b"
)
# Lo que nombra por sí solo un accidente de trabajo o de tránsito.
_RE_EVENTO_CON_NOMBRE = re.compile(
    r"ACCIDENTE\s+(?:DE\s+(?:TRABAJO|TRANSITO)|LABORAL)|ENFERMEDAD\s+(?:LABORAL|PROFESIONAL)|ATEL$"
)
_ART = r"(?:(?:EL|LA|LOS|LAS|UN|UNA|DICHO|DICHA|ESE|ESA|ESTE|ESTA|SU)\s+)?"
_ADJ = (
    r"(?:(?:MISMO|MISMA|PRESUNTO|PRESUNTA|CITADO|CITADA|REFERIDO|REFERIDA|REPORTADO|REPORTADA)\s+)?"
)


def _con(evento: str) -> str:
    # «CON EL ACCIDENTE», y también «A LA ATENCIÓN DEL ACCIDENTE» (R-09).
    return (
        r"(?:CON|A|AL|DEL?|POR|PARA)\s+"
        r"(?:(?:(?:LA|EL)\s+)?(?:ATENCI[ÓO]N|MANEJO|TRATAMIENTO)\s+(?:DEL?|DE\s+(?:LAS?|LOS))\s+)?"
        rf"{_ART}{_ADJ}(?P<evento>{evento})"
    )


_RE_NO_SE_RELACIONA = re.compile(
    r"(?:\b(?:NO|SIN)\s+(?:SE\s+)?(?:(?:EST[ÁA]N?|ES|SON|SE\s+ENCUENTRA[N]?)\s+)?"
    r"(?:RELACIONAD[OA]S?|RELACIONA[N]?|RELACI[ÓO]N|VINCULAD[OA]S?|V[ÍI]NCULO|NEXO|"
    r"ASOCIAD[OA]S?|(?:GUARDA|TIENE)[N]?\s+(?:RELACI[ÓO]N|V[ÍI]NCULO|NEXO)|"
    # «NO ATRIBUIBLE AL ACCIDENTE» (R-09).
    r"ATRIBUIBLES?|IMPUTABLES?|"
    r"CORRESPONDE[N]?|DERIVA[N]?|DERIVAD[OA]S?|ES\s+CONSECUENCIA)"
    r"(?:\s+(?:DIRECTA(?:MENTE)?|CAUSAL))?|\bAJEN[OA]S?)\s+" + _con(_EVENTO),
    re.IGNORECASE,
)
# «PATOLOGÍA DE ORIGEN COMÚN, NO CUBIERTA POR LA ARL» (R-09): la entidad dice
# que no es de origen laboral. Solo en una glosa de riesgos laborales.
_RE_ORIGEN_COMUN = re.compile(r"\bORIGEN\s+COM[ÚU]N\b", re.IGNORECASE)
# El «SOAT» que cuenta es el seguro, no la tarifa: «A TARIFA SOAT» o el «MANUAL
# SOAT» son el precio pactado de una EPS (R-02).
_RE_HABLA_DE_UN_ACCIDENTE = re.compile(
    _ACCIDENTE_CON_NOMBRE
    + r"|ENFERMEDAD\s+(?:LABORAL|PROFESIONAL)|\bATEL\b|\bARL\b|RIESGOS\s+(?:LABORALES|PROFESIONALES)"
    r"|ORIGEN\s+LABORAL|\bFURAT\b|\bFURIPS\b"
    r"|\b(?:ASEGURADORA|P[ÓO]LIZA|AMPARO|COBERTURA|RAMO)\s+(?:DEL?\s+)?SOAT\b|\bSOAT\s+AGOTAD",
    re.IGNORECASE,
)


# El pagador es el SOAT cuando su nombre lo dice («… SEGUROS S.A. SOAT UVB», como
# llega del Excel). Una aseguradora a secas no: varias venden también planes de
# salud, y ahí «el evento» es la atención (R-02).
_RE_PAGADOR_SOAT = re.compile(r"\bSOAT\b", re.IGNORECASE)


def _habla_de_un_accidente(texto_glosa: str, eps: str) -> bool:
    """¿La glosa es de riesgos laborales o del SOAT (por su texto o por el pagador)?"""
    if _RE_HABLA_DE_UN_ACCIDENTE.search(texto_glosa or "") or _RE_PAGADOR_SOAT.search(eps or ""):
        return True
    try:
        from app.services.glosa_ia_prompts import _es_pagador_arl

        return _es_pagador_arl(eps, "")
    except Exception:  # noqa: BLE001 — sin saberlo, solo lo que dice el texto
        return False


def _lo_que_dice_la_entidad(texto_glosa: str) -> str:
    """El texto de la glosa sin el nombre de la causal copiado del Manual (MG-05)."""
    try:
        from app.services.glosa_ia_prompts import _sin_el_nombre_de_la_causal

        return _sin_el_nombre_de_la_causal(texto_glosa or "")
    except Exception:  # noqa: BLE001 — sin el catálogo, el texto entero
        return texto_glosa or ""


def _donde_no_se_relaciona(texto_glosa: str, eps: str = "") -> "re.Match[str] | None":
    texto = _lo_que_dice_la_entidad(texto_glosa)
    for patron in (_RE_NO_SE_RELACIONA, _RE_ORIGEN_COMUN):
        for m in patron.finditer(texto):
            evento = _llano(m.groupdict().get("evento") or "")
            if _RE_EVENTO_CON_NOMBRE.search(evento) or _habla_de_un_accidente(texto_glosa, eps):
                return m
    return None


# La autorización de otro servicio, con las palabras de la entidad: dice qué se
# autorizó. «No corresponde a lo autorizado», sin decir qué se autorizó, es el
# nombre de la causal, y no entra (como la «duplicidad» sin datos de MG-01).
# 14-10-2026 (revisión en contra, R-06): lo que sigue tiene que ser un servicio
# (`_es_otro_servicio`), distinto del facturado. «SE AUTORIZÓ EL SERVICIO PERO NO
# SE ADJUNTA», «SE AUTORIZÓ EN FECHA POSTERIOR», «LA AUTORIZACIÓN FUE EMITIDA PARA
# OTRA IPS» y las cantidades son otras glosas.
_RE_SE_AUTORIZO_OTRA_COSA = re.compile(
    # «LA AUTORIZACION APORTADA CORRESPONDE A ECOGRAFIA…» (N09).
    r"\bAUTORIZACI[ÓO]N(?:\s+(?:APORTADA|PRESENTADA|ADJUNTA|ANEXA|ANEXADA|EMITIDA|OTORGADA|"
    r"EXPEDIDA|RADICADA|N[ÚU]MERO\s+\S+|NO\.?\s*\S+))?\s+(?:CORRESPONDE[N]?|ES\s+(?:DE|PARA)|"
    r"FUE\s+(?:DE|PARA|EMITIDA\s+PARA|OTORGADA\s+PARA|EXPEDIDA\s+PARA)|SE\s+(?:EMITI[ÓO]|OTORG[ÓO]|"
    r"EXPIDI[ÓO])\s+(?:PARA|POR))\b"
    # «SE AUTORIZÓ ECOGRAFÍA Y SE FACTURA…» (lo negado se mira aparte).
    r"|\bSE\s+AUTORIZ(?:[ÓO]|ARON)\b"
    # «LO AUTORIZADO FUE…», «EL ESTUDIO AUTORIZADO ES…».
    r"|\b(?:LO|EL|LA|LOS|LAS)\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){0,2}?AUTORIZAD[OA]S?\s+(?:ES|FUE|FUERON|SON|"
    r"CORRESPONDE[N]?)\b"
    # «AUTORIZACIÓN DE OTRO ESTUDIO».
    r"|\bAUTORIZACI[ÓO]N\s+(?:DE|PARA)\b(?=\s+OTR[OA]S?\b)"
    # «SE FACTURA UN ESTUDIO DISTINTO AL AUTORIZADO».
    r"|(?P<distinto>\b(?:DISTINT[OA]S?|DIFERENTES?)\s+(?:A|AL|DE|DEL)\s+(?:LO\s+|LA\s+)?"
    r"AUTORIZAD[OA])",
    re.IGNORECASE,
)
# «NO SE AUTORIZÓ», «NUNCA SE AUTORIZÓ», con cualquier espacio o salto de renglón.
_RE_NEGADO_ANTES = re.compile(r"\b(?:NO|NUNCA|JAM[ÁA]S|NI|TAMPOCO)\s*$", re.IGNORECASE)
# Lo autorizado dicho en cantidad («SE AUTORIZARON 3 DÍAS Y SE FACTURAN 5»,
# «HASTA 10 SESIONES», «SOLO 2 HEMOGRAMAS», «DOCE SESIONES»): es una diferencia
# de cantidades, no otro estudio, y la decisión del 14-10 no la tocó.
_RE_UNA_CANTIDAD = re.compile(
    r"\s*(?:(?:A|DE|PARA|POR|HASTA|S[ÓO]LO|SOLAMENTE|[ÚU]NICAMENTE|M[ÁA]XIMO|APENAS|UN\s+M[ÁA]XIMO"
    r"\s+DE)\s+)*(?:\d|(?:UN[OA]?\s+S[ÓO]L[OA]|DOS|TRES|CUATRO|CINCO|SEIS|SIETE|OCHO|NUEVE|DIEZ|"
    r"ONCE|DOCE|TRECE|CATORCE|QUINCE|DIECI\w+|VEINT\w*|TREINTA|CUARENTA|CINCUENTA|SESENTA|"
    r"SETENTA|OCHENTA|NOVENTA|CIEN\w*|DOSCIENT\w+|TRESCIENT\w+|CUATROCIENT\w+|QUINIENT\w+|MIL)\b)",
    re.IGNORECASE,
)
# Lo que nombra un servicio de salud: un estudio, un procedimiento, una
# consulta, una estancia… o un CUPS. «OTRA IPS», «EL DR.», «EL MES DE ENERO» no.
_SERVICIO_DE_SALUD = (
    r"(?:ECOGRAF|TOMOGRAF|RADIOGRAF|RESONANCI|GAM+AGRAF|MAMOGRAF|ANGIO|DOPPLER|D[ÚU]PLEX|"
    r"ELECTRO|ENDOSCOP|COLONOSCOP|GASTROSCOP|BRONCOSCOP|CISTOSCOP|BIOPSI|CIRUG|INTERVENCI|"
    r"CONSULTA|INTERCONSULTA|VALORACI|TERAPI|SESI[ÓO]N|HEMOGRAMA|LABORATORI|PERFIL|CULTIVO|"
    r"PATOLOG|CITOLOG|DI[ÁA]LISIS|HEMODI|QUIMIOTERAPI|RADIOTERAPI|HABITACI|ESTANCIA|INTERNACI|"
    r"HOSPITALIZACI|UCI\b|UNIDAD\s+DE\s+CUIDADO|CAMA\b|TRASLADO|AMBULANCIA|APOYOS?\s+DIAGN|"
    r"IMAGEN|RX\b|TAC\b|ECO\b|RMN\b|URGENCIA|OBSERVACI|PR[ÓO]TESIS|MATERIAL|DISPOSITIVO|"
    r"MEDICAMENTO|INSUMO|ESTUDIO|EXAMEN|EX[ÁA]MENES|PROCEDIMIENTO|SERVICIO|ATENCI[ÓO]N|"
    r"TRATAMIENTO|PRUEBA)"
)
_RE_ES_UN_SERVICIO = re.compile(
    r"^(?:(?:CUPS|C[ÓO]DIGO)\s*:?\s*)?\d{6}\b|^(?:OTR[OA]S?\s+|DISTINT[OA]S?\s+|DIFERENTES?\s+)?"
    + _SERVICIO_DE_SALUD,
    re.IGNORECASE,
)
# «EL SERVICIO», «EL PROCEDIMIENTO» a secas: es el mismo que se facturó.
_RE_EL_MISMO_A_SECAS = re.compile(
    r"^(?:SERVICIO|PROCEDIMIENTO|ESTUDIO|EXAMEN|ATENCI[ÓO]N|MEDICAMENTO|INSUMO|TRATAMIENTO)S?\b"
    r"(?!\s+(?:DE\s|DEL\s|DISTINT|DIFERENT))",
    re.IGNORECASE,
)
_RE_ARTICULO_DELANTE = re.compile(
    r"^(?:(?:A|AL|DE|DEL|PARA|EL|LA|LOS|LAS|UN|UNA|UNOS|UNAS)\s+)+", re.IGNORECASE
)
_RE_FIN_DEL_OBJETO = re.compile(
    r"\s+Y\s+(?:SE\s+|NO\b|EL\b|LA\b)|\s+PERO\b|\s+SIN\b|\s+-\s|[.,;:\n]", re.IGNORECASE
)
_RE_SE_FACTURA_OTRO = re.compile(
    r"\bSE\s+(?:FACTURA|COBRA|PRESTA|REALIZA)(?:N|RON|R[ÓO])?\s+(?P<facturado>[^.,;\n-]{3,80})",
    re.IGNORECASE,
)
_RE_UNA_CANTIDAD_ANTES = re.compile(
    r"\b(?:CANTIDAD|N[ÚU]MERO|D[ÍI]AS|SESIONES|UNIDADES|DOSIS)\s+(?:\w+\s+)?$", re.IGNORECASE
)


def _objeto(texto: str, desde: int) -> str:
    resto = texto[desde : desde + 120]
    fin = _RE_FIN_DEL_OBJETO.search(resto)
    return resto[: fin.start() if fin else len(resto)].strip()


def _es_otro_servicio(objeto: str, texto: str, texto_glosa: str) -> bool:
    """¿Lo que la entidad dice que se autorizó es un servicio distinto del facturado?"""
    if _RE_UNA_CANTIDAD.match(objeto or ""):
        return False
    limpio = _RE_ARTICULO_DELANTE.sub("", (objeto or "").strip())
    if not _RE_ES_UN_SERVICIO.match(limpio) or _RE_EL_MISMO_A_SECAS.match(limpio):
        return False
    lo_autorizado = _llano(limpio)
    if not lo_autorizado:
        return False
    # Distinto de lo facturado: de lo que la glosa dice que «SE FACTURA» y del
    # servicio del renglón.
    facturados = [_llano(m.group("facturado")) for m in _RE_SE_FACTURA_OTRO.finditer(texto)]
    try:
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        renglon = _servicio_del_renglon_del_concepto(texto_glosa or "")
    except Exception:  # noqa: BLE001 — sin el renglón, lo que diga la glosa
        renglon = None
    if renglon and renglon[1]:
        facturados.append(_llano(renglon[1]))
    for facturado in facturados:
        facturado = _llano(_RE_ARTICULO_DELANTE.sub("", facturado))
        if facturado and (
            facturado.startswith(lo_autorizado) or lo_autorizado.startswith(facturado)
        ):
            return False
    return True


def _autorizo_otra_cosa(texto: str, texto_glosa: str = "") -> "re.Match[str] | None":
    texto = texto or ""
    for m in _RE_SE_AUTORIZO_OTRA_COSA.finditer(texto):
        antes = texto[max(0, m.start() - 20) : m.start()]
        if _RE_NEGADO_ANTES.search(antes):
            continue
        if m.group("distinto"):
            # «UN ESTUDIO DISTINTO AL AUTORIZADO», no «UNA CANTIDAD DISTINTA».
            if _RE_UNA_CANTIDAD_ANTES.search(texto[max(0, m.start() - 40) : m.start()]):
                continue
            return m
        if _es_otro_servicio(_objeto(texto, m.end()), texto, texto_glosa or texto):
            return m
    return None


def hechos_del_caso(texto_glosa: str, codigos: Iterable[str], eps: str = "") -> list[str]:
    """Los hechos de la decisión del 14-10 que afirma la entidad en esta glosa.

    - `HECHO_EVENTO`: dice que el servicio no se relaciona con el accidente de
      trabajo o de tránsito, la enfermedad laboral o el ATEL; o con el accidente,
      el siniestro, el «evento», la lesión, o que es de origen común, en una
      glosa de riesgos laborales o del SOAT (por su texto o por el pagador).
      Nunca el accidente cerebrovascular, ni el SOAT como tarifa (R-02).
    - `HECHO_AUTORIZACION`: en una causal AU, dice qué otro servicio se autorizó
      (no una cantidad distinta de lo autorizado, R-06).

    Lista vacía si no afirma ninguno. No mira si hay soportes: eso lo decide quien
    la llama (la regla vale solo sin la historia clínica a la vista).
    """
    hechos: list[str] = []
    if _donde_no_se_relaciona(texto_glosa, eps):
        hechos.append(HECHO_EVENTO)
    if any(str(c or "").strip().upper().startswith("AU") for c in codigos or ()):
        if _autorizo_otra_cosa(_lo_que_dice_la_entidad(texto_glosa), texto_glosa):
            hechos.append(HECHO_AUTORIZACION)
    return hechos


# El servicio del que la entidad dice que no se relaciona: la palabra de antes.
_SUSTANTIVOS = (
    ("MEDICAMENTO", "medicamento"),
    ("PROCEDIMIENTO", "procedimiento"),
    ("ESTUDIO", "estudio"),
    ("EXAMEN", "examen"),
    ("INSUMO", "insumo"),
    ("DISPOSITIVO", "dispositivo"),
    ("MATERIAL", "material"),
    ("TERAPIA", "terapia"),
    ("CONSULTA", "consulta"),
    ("ATENCION", "atención"),
    ("SERVICIO", "servicio"),
)
_FEMENINOS = {"terapia", "consulta", "atención"}


def _lo_que_no_se_relaciona(texto_glosa: str, eps: str = "") -> str:
    m = _donde_no_se_relaciona(texto_glosa, eps)
    if m:
        antes = _llano(m.string[max(0, m.start() - 40) : m.start()]).split()
        if antes:
            for raiz, sustantivo in _SUSTANTIVOS:
                if antes[-1].startswith(raiz):
                    return sustantivo
    return "servicio"


def _el_evento(texto_glosa: str, eps: str = "") -> str:
    """Lo que nombró la entidad («el accidente de trabajo», «la enfermedad
    laboral», «el siniestro»), para la regla, el pedido y el recuadro (R-10)."""
    m = _donde_no_se_relaciona(texto_glosa, eps)
    evento = _llano(m.groupdict().get("evento") or "") if m else ""
    if evento.startswith("ACCIDENTE"):
        if "TRABAJO" in evento:
            return "el accidente de trabajo"
        if "TRANSITO" in evento:
            return "el accidente de tránsito"
        if "LABORAL" in evento:
            return "el accidente laboral"
        return "el accidente"
    if evento.startswith("ENFERMEDAD"):
        return "la enfermedad profesional" if "PROFESIONAL" in evento else "la enfermedad laboral"
    if evento.startswith("SINIESTRO"):
        return "el siniestro"
    if evento.startswith("EVENTO"):
        return "el evento"
    if evento == "LESIONES":
        return "las lesiones"
    if evento.startswith("LESION"):
        return "la lesión"
    # «ATEL» o el «origen común»: el accidente o la enfermedad laboral.
    return "el accidente o la enfermedad laboral"


def _el(sustantivo: str) -> str:
    return ("la " if sustantivo in _FEMENINOS else "el ") + sustantivo


def _del(sustantivo: str) -> str:
    return ("de la " if sustantivo in _FEMENINOS else "del ") + sustantivo


def _frase_de_la_glosa(texto_glosa: str, hecho: str, eps: str = "") -> str:
    """Lo que dijo la entidad, para ponérselo a la IA delante (como las cifras de MG-01)."""
    texto = _lo_que_dice_la_entidad(texto_glosa)
    m = (
        _donde_no_se_relaciona(texto_glosa, eps)
        if hecho == HECHO_EVENTO
        else _autorizo_otra_cosa(texto, texto_glosa)
    )
    if not m:
        return ""
    texto_m = m.string
    desde = max(
        (f.end() for f in re.finditer(r"\s-\s|[.;\n]", texto_m) if f.end() <= m.start()),
        default=0,
    )
    hasta = re.search(r"\s-\s|[.;\n]", texto_m[m.end() :])
    frase = texto_m[desde : m.end() + (hasta.start() if hasta else len(texto_m))]
    return " ".join(frase.split()).strip(" ,;:-")[:220]


# ── 2. La regla para la IA ───────────────────────────────────────────────

_OFRECE_LA_HC = "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA"


def formula(hecho: str, texto_glosa: str = "", eps: str = "") -> str:
    """Lo que el escrito sí dice, con las palabras de la decisión del 14-10."""
    if hecho == HECHO_EVENTO:
        s = _lo_que_no_se_relaciona(texto_glosa, eps)
        return (
            f"escribe que {_OFRECE_LA_HC}, que el hospital verificará en ella la relación "
            f"{_del(s)} con {_el_evento(texto_glosa, eps)} y que la pondrá a disposición de "
            "la entidad en la mesa de conciliación"
        )
    return (
        f"escribe que {_OFRECE_LA_HC} y discute la consecuencia: la falta de autorización, "
        "o la autorización de otro estudio, no exime del pago de los servicios efectivamente "
        "prestados con pertinencia médica; y pide a la entidad que verifique el trámite de "
        "autorización en sus sistemas"
    )


def _art_168_viene_al_caso(texto_glosa: str) -> bool:
    try:
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso

        return el_art_168_viene_al_caso(texto_glosa)
    except Exception:  # noqa: BLE001 — sin saberlo, como si no viniera
        return False


def _lo_que_no_se_escribe(hecho: str, texto_glosa: str = "", eps: str = "") -> str:
    if hecho == HECHO_EVENTO:
        s = _el(_lo_que_no_se_relaciona(texto_glosa, eps))
        ev = _el_evento(texto_glosa, eps)
        # R-03 (como MG-01, 13-10): pasarle la carga a la entidad también es negarlo.
        return (
            f"no escribas que {s} sí se relaciona con {ev}, que guarda relación o vínculo con "
            f"{ev}, que es consecuencia de {ev} o que se administró o se prestó en el marco "
            f"de {ev}; tampoco que la entidad no ha probado que no se relaciona ni que la carga "
            "de probarlo es suya"
        )
    # En urgencias, que no requiere autorización es la norma (art. 168, MG-05):
    # eso no es negar el hecho.
    sin_autorizacion = (
        "" if _art_168_viene_al_caso(texto_glosa) else ", que no requería autorización"
    )
    return (
        "no escribas que el servicio corresponde a lo autorizado, que sí fue autorizado o "
        f"estaba autorizado, que la autorización lo cubre{sin_autorizacion}, ni que la "
        "diferencia o los servicios distintos son «supuestos»; tampoco que la entidad no ha "
        "probado cuál se autorizó ni que la carga de probarlo es suya"
    )


def regla_para_la_ia(texto_glosa: str, hechos: Iterable[str], eps: str = "") -> str:
    """La «REGLA DE ESTE CASO» que recibe la IA, o "".

    Lleva el mismo rótulo que la de MG-01 («REGLA DE ESTE CASO, POR ENCIMA DEL
    MOLDE DE REFUTACIÓN»), que el encabezado de Groq reconoce: manda sobre el
    molde «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE… NO SE AJUSTA». Lo condicionado
    se puede escribir, como en MG-01.
    """
    bloques: list[str] = []
    for hecho in hechos or ():
        frase = _frase_de_la_glosa(texto_glosa, hecho, eps)
        dice = f"La entidad dice: «{frase}». " if frase else ""
        if hecho == HECHO_EVENTO:
            s = _lo_que_no_se_relaciona(texto_glosa, eps)
            ev = _el_evento(texto_glosa, eps)
            titulo = (
                f"═══ LA ENTIDAD AFIRMA QUE {_el(s).upper()} NO SE RELACIONA CON {ev.upper()} ═══\n"
            )
            por_que = (
                "Eso solo lo prueba o lo desmiente la historia clínica, y no la tienes a la "
                "vista. Desde el hospital no se acepta nada: la historia clínica se verifica y "
                "se lleva a la mesa de conciliación.\n"
            )
        elif hecho == HECHO_AUTORIZACION:
            titulo = "═══ LA ENTIDAD AFIRMA QUE LA AUTORIZACIÓN ES DE OTRO SERVICIO ═══\n"
            por_que = (
                "Con lo que tienes a la vista no se puede desmentir: no tienes la historia "
                "clínica ni la autorización. Eso lo verifica el auditor.\n"
            )
        else:
            continue
        lo_que_si = formula(hecho, texto_glosa, eps)
        bloques.append(
            titulo
            + dice
            + por_que
            + "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN:\n"
            + "1. En ningún párrafo niegues lo que afirma la entidad: "
            + _lo_que_no_se_escribe(hecho, texto_glosa, eps)
            + ", ni que lo que afirma la entidad «no se ajusta» o que el supuesto de la causal "
            "no concurre. Lo dicho en condicional sí se puede.\n"
            + "2. "
            + lo_que_si[0].upper()
            + lo_que_si[1:]
            + ".\n"
        )
    return "\n".join(bloques)


def con_la_regla(system_prompt: str, texto_glosa: str, hechos: Iterable[str], eps: str = "") -> str:
    """El system prompt con la regla del caso al final y sin el empuje a negar el
    hecho: la «REGLA ESTRATÉGICA» de la ARL del «pago del 100 %» queda
    condicionada a lo que se relaciona con el evento (R-08). "" de regla, el
    mismo prompt."""
    regla = regla_para_la_ia(texto_glosa, hechos, eps)
    if not regla:
        return system_prompt
    try:
        from app.services.glosa_ia_prompts import con_la_regla_del_hecho

        system_prompt = con_la_regla_del_hecho(system_prompt)
    except Exception:  # noqa: BLE001 — sin el reemplazo, la regla igual va al final
        pass  # adorno: sin el reemplazo, la regla igual va al final
    return system_prompt + "\n\n" + regla


# ── 3. ¿El escrito niega el hecho? ───────────────────────────────────────

# ARL: el escrito afirma la relación con el accidente («ESTÁ RELACIONADO CON EL
# ACCIDENTE DE TRABAJO», N11-2; «SE ADMINISTRA EN EL MARCO DE UN ACCIDENTE DE
# TRABAJO», N11-1 y N11-3; «EL MEDICAMENTO ADMINISTRADO EN ACCIDENTE LABORAL»,
# b1013 N11-3, R-09; «NO ES AJENO AL ACCIDENTE», R-09).
_RE_AFIRMA_LA_RELACION = re.compile(
    r"(?:\bSE\s+RELACIONA[N]?"
    r"|\b(?:EST[ÁA]N?|ES|SON|RESULTA[N]?|SE\s+ENCUENTRA[N]?|QUEDA[N]?|FUE|FUERON)\s+"
    r"(?:DIRECTA(?:MENTE)?\s+|PLENAMENTE\s+|CLARAMENTE\s+|ESTRECHAMENTE\s+)?"
    r"(?:RELACIONAD|VINCULAD|ASOCIAD|LIGAD)[OA]S?"
    r"|\bDIRECTAMENTE\s+(?:RELACIONAD|VINCULAD|ASOCIAD|LIGAD)[OA]S?"
    r"|\b(?:GUARDA|TIENE)N?\s+(?:UNA\s+|UN\s+)?(?:(?:ESTRECHA|PLENA|CLARA|DIRECTA|DIRECTO)\s+)?"
    r"(?:RELACI[ÓO]N|V[ÍI]NCULO|NEXO)(?:\s+(?:DIRECTA|DIRECTO|CAUSAL|ESTRECHA|CLARA))?"
    r"|\b(?:ES|SON|CONSTITUYEN?)\s+(?:UNA\s+)?CONSECUENCIA(?:\s+DIRECTA)?"
    r"|\b(?:SE\s+)?DERIVAN?|\bDERIVAD[OA]S?"
    r"|\b(?:ES|SON)\s+ATRIBUIBLES?"
    r"|\bNO\s+(?:ES|SON|RESULTA[N]?)\s+AJEN[OA]S?"
    r"|\b(?:ES|SON|FORMA[N]?|HACE[N]?)\s+PARTE"
    r"|\bOBEDECEN?"
    r")\s+" + _con(_EVENTO) + r"|\b(?:SE\s+(?:ADMINISTR|SUMINISTR|APLIC|PRESCRIB|ORDEN|FORMUL|"
    r"REALIZ|PRACTIC|PREST|UTILIZ)\w*"
    r"|(?:FUE|FUERON)\s+(?:ADMINISTRAD|SUMINISTRAD|APLICAD|PRESCRIT|ORDENAD|FORMULAD|REALIZAD|"
    r"PRACTICAD|PRESTAD|UTILIZAD)[OA]S?"
    r"|(?:ADMINISTRAD|SUMINISTRAD|APLICAD|PRESCRIT|ORDENAD|FORMULAD|REALIZAD|PRACTICAD|"
    r"PRESTAD|UTILIZAD)[OA]S?)\s+"
    r"(?:(?:EN\s+EL\s+MARCO|CON\s+OCASI[ÓO]N|COMO\s+CONSECUENCIA|A\s+CAUSA|EN\s+RAZ[ÓO]N|"
    r"PARA\s+(?:EL\s+)?(?:MANEJO|TRATAMIENTO|ATENCI[ÓO]N))\s+(?:DEL?|A)|EN|POR)\s+"
    + _ART
    + _ADJ
    + _EVENTO,
    re.IGNORECASE,
)

# Más formas de afirmar la relación (revisión en contra, R-09): «FUE
# INDISPENSABLE PARA TRATAR LAS LESIONES SUFRIDAS EN EL ACCIDENTE», «LA RELACIÓN
# DEL MEDICAMENTO CON EL ACCIDENTE ES EVIDENTE».
_RE_AFIRMA_LA_RELACION_2 = re.compile(
    r"\bPARA\s+(?:TRATAR|MANEJAR|ATENDER|CURAR)\s+(?:LAS?\s+|LOS?\s+)?(?:LESI[ÓO]N(?:ES)?|"
    r"HERIDAS?|TRAUMATISMOS?|FRACTURAS?|QUEMADURAS?)(?:\s+[A-ZÁÉÍÓÚÑ]+){0,2}?\s+"
    r"(?:EN|POR|DEL?|CON\s+OCASI[ÓO]N\s+DEL?)\s+" + _ART + _ADJ + _EVENTO + r"|\bRELACI[ÓO]N\s+"
    r"(?:DEL?\s+(?:(?:LA|EL)\s+)?[A-ZÁÉÍÓÚÑ]+(?:\s+[A-ZÁÉÍÓÚÑ0-9]+){0,4}?\s+)?CON\s+"
    + _ART
    + _ADJ
    + _EVENTO
    + r"(?:\s+[A-ZÁÉÍÓÚÑ]+){0,3}?\s+(?:ES|RESULTA|QUEDA|EST[ÁA])\s+(?:EVIDENTE|CLARA|INNEGABLE|"
    r"INDISCUTIBLE|MANIFIESTA|DIRECTA|PLENA|ACREDITADA|DEMOSTRADA|PROBADA)\b",
    re.IGNORECASE,
)

# AU: el escrito dice que el servicio sí estaba autorizado, que no hacía falta
# autorización o que la diferencia es «supuesta» («NO REQUIERE AUTORIZACIÓN
# PREVIA», N09-2; «SUPUESTOS APOYOS DIAGNÓSTICOS DIFERENTES», N09-1). R-09: «LA
# TOMOGRAFÍA FUE AUTORIZADA», «SANITAS AUTORIZÓ LA TOMOGRAFÍA», «NO ES NECESARIA
# LA AUTORIZACIÓN», «LA AUTORIZACIÓN NO ERA EXIGIBLE», «LA AUTORIZACIÓN NÚMERO
# 123456 AMPARA LA TOMOGRAFÍA».
_SERVICIO_AUT = (
    r"(?:(?:SERVICIOS?|ESTUDIOS?|PROCEDIMIENTOS?|APOYOS?\s+DIAGN[ÓO]STICOS?|EX[ÁA]MEN(?:ES)?|"
    r"DISPOSITIVOS?|MEDICAMENTOS?)\s+)?"
)
_RE_NIEGA_LO_DE_LA_AUTORIZACION = re.compile(
    r"\b(?:CORRESPONDEN?|COINCIDEN?|CONCUERDAN?|SE\s+AJUSTAN?)\s+"
    r"(?:EXACTAMENTE\s+|PLENAMENTE\s+|EFECTIVAMENTE\s+)?(?:A|AL|CON)\s+(?:(?:LO|LOS|LA|LAS|EL)\s+)?"
    + _SERVICIO_AUT
    + r"(?:AUTORIZAD[OA]S?|AUTORIZACI[ÓO]N)"
    r"|\bES\s+(?:EL|LO|LA)\s+MISM[OA]\s+QUE\s+(?:SE\s+|FUE\s+)AUTORIZ"
    r"|\bS[ÍI]\s+(?:FUE|ESTABA|EST[ÁA]|SE\s+ENCONTRABA|HAB[ÍI]A\s+SIDO)\s+"
    r"(?:DEBIDAMENTE\s+|PREVIAMENTE\s+)?AUTORIZAD[OA]"
    r"|\b(?:ESTABA|SE\s+ENCONTRABA|HAB[ÍI]A\s+SIDO|FUE|HA\s+SIDO)\s+"
    r"(?:DEBIDAMENTE\s+|PREVIAMENTE\s+|EFECTIVAMENTE\s+)?AUTORIZAD[OA]"
    r"|\b(?:CONTABAN?|CUENTAN?|CONT[ÓO]|CONTARON)\s+CON\s+(?:LA\s+|SU\s+|UNA\s+)?(?:DEBIDA\s+|"
    r"RESPECTIVA\s+|CORRESPONDIENTE\s+|PREVIA\s+)?AUTORIZACI[ÓO]N"
    r"|\bAUTORIZACI[ÓO]N\s+(?:APORTADA\s+|PRESENTADA\s+)?(?:ES|ERA|RESULTA|SIGUE\s+SIENDO)\s+"
    r"(?:V[ÁA]LIDA|SUFICIENTE|APLICABLE)"
    r"|\b(?:SON|RESULTAN)\s+(?:ESTUDIOS\s+|SERVICIOS\s+|PROCEDIMIENTOS\s+)?EQUIVALENTES"
    r"|\bDEBIDAMENTE\s+AUTORIZAD[OA]"
    r"|\bAUTORIZACI[ÓO]N(?:\s+(?:APORTADA|PRESENTADA|EMITIDA|OTORGADA|EXPEDIDA|N[ÚU]MERO\s+\S+|"
    r"N[°º.]?\s*\d\S*|\d\S*))?\s+"
    r"(?:CUBRE|CUBR[ÍI]A|AMPARA|AMPARABA|INCLUYE|INCLU[ÍI]A|COMPRENDE|COMPREND[ÍI]A|ABARCA)\b"
    r"|\b(?:AMPARAD|CUBIERT)[OA]S?\s+POR\s+(?:LA|UNA|DICHA|ESA)\s+AUTORIZACI[ÓO]N"
    # «SANITAS AUTORIZÓ LA TOMOGRAFÍA»: lo que sigue tiene que ser el servicio
    # facturado (`_habla_del_servicio` sobre lo que viene después).
    r"|(?P<autorizo>\bAUTORIZ[ÓO]\b)(?=\s+(?:EL|LA|LOS|LAS|DICHO|DICHA|ESTE|ESTA|ESE|ESA)\s)"
    r"|(?P<sin_aut>\bNO\s+(?:REQUER[ÍI]AN?|REQUIEREN?|NECESITA(?:BA)?N?|EXIG[ÍI]AN?|EXIGEN?|"
    r"(?:ES|ERA|RESULTA(?:BA)?|FUE)\s+(?:NECESARIA|EXIGIBLE|REQUERIDA|OBLIGATORIA|INDISPENSABLE)|"
    r"SE\s+REQUER[ÍI]A|SE\s+REQUIERE|"
    r"EST(?:[ÁA]|ABA)N?\s+SUJET[OA]S?\s+A)\s+(?:DE\s+)?(?:LA\s+|UNA\s+|NINGUNA\s+)?"
    r"(?:PREVIA\s+)?AUTORIZACI[ÓO]N"
    r"|\bAUTORIZACI[ÓO]N\s+(?:PREVIA\s+)?NO\s+(?:(?:ES|ERA|RESULTA(?:BA)?|FUE)\s+(?:NECESARIA|"
    r"EXIGIBLE|REQUERIDA|OBLIGATORIA|INDISPENSABLE)|SE\s+REQUER[ÍI]A|SE\s+REQUIERE|SE\s+EXIG[ÍI]A|"
    r"SE\s+EXIGE)"
    r"|\bSIN\s+NECESIDAD\s+DE\s+(?:LA\s+|UNA\s+)?(?:PREVIA\s+)?AUTORIZACI[ÓO]N"
    r"|\bEXENT[OA]S?\s+DE\s+(?:LA\s+)?AUTORIZACI[ÓO]N)"
    # «SUPUESTOS» califica el hecho, no al servicio: cuenta con cualquier sujeto.
    r"|(?P<supuesto>\bSUPUEST[OA]S?\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){0,3}?(?:DIFERENTES?|DISTINT[OA]S?|"
    r"DIVERGENCIA|DISCREPANCIA|DIFERENCIA|INCONSISTENCIA|NO\s+AUTORIZAD[OA]S?|"
    r"FALTA\s+DE\s+AUTORIZACI[ÓO]N|AUSENCIA\s+DE\s+AUTORIZACI[ÓO]N))"
    # «NO SE CONSTATA NINGUNA DISCREPANCIA ENTRE EL APOYO DIAGNÓSTICO AUTORIZADO Y
    # EL PROCEDIMIENTO PRESTADO» (batería 1013, N09-3): solo si la oración habla
    # de la autorización (`_DE_LA_AUTORIZACION`), no de la tarifa.
    r"|(?P<discrepancia>\bNO\s+(?:SE\s+)?(?:CONSTATA|EXISTE|HAY|EVIDENCIA|PRESENTA|CONFIGURA|"
    r"OBSERVA|APRECIA)N?\s+(?:NINGUNA\s+)?(?:DISCREPANCIA|DIFERENCIA|DIVERGENCIA|INCONSISTENCIA)"
    r"|\bSIN\s+(?:NINGUNA\s+)?(?:DISCREPANCIA|DIVERGENCIA)\s+ENTRE)",
    re.IGNORECASE,
)
_DE_LA_AUTORIZACION = re.compile(r"AUTORIZ", re.IGNORECASE)

# Los dos: el molde del encabezado de Groq y la orden vieja del prompt, que el
# 14-10 ya no se le dan en estos casos (`regla_para_la_ia`). R-09: con quien sea
# delante («LA AFIRMACIÓN DE POSITIVA DE QUE…»), y «ES FALSO QUE…».
_NO_SE_AJUSTA = (
    r"(?:NO\s+SE\s+AJUSTA|CARECE\s+DE\s+(?:SUSTENTO|FUNDAMENTO)|ES\s+INFUNDADA|NO\s+ES\s+CIERTA|"
    r"ES\s+FALSA|NO\s+CORRESPONDE\s+A\s+LA\s+REALIDAD)"
)
_LA_AFIRMACION_DE_QUE = (
    r"\b(?:AFIRMACI[OÓ]N|OBJECI[OÓ]N|GLOSA|ALEGACI[OÓ]N)\s+(?:DE\s+[^.;:]{1,60}?\s+)?"
    r"(?:DE\s+QUE|SEG[ÚU]N\s+LA\s+CUAL)\b"
)
_RE_AFIRMACION_NO_SE_AJUSTA = re.compile(
    _LA_AFIRMACION_DE_QUE
    + r"(?P<lo_que>[^.]{0,200}?)\b"
    + _NO_SE_AJUSTA
    + r"|\b"
    + _NO_SE_AJUSTA
    + r"\s+LA\s+"
    + _LA_AFIRMACION_DE_QUE
    + r"(?P<lo_que2>[^.;]{0,200})",
    re.IGNORECASE,
)
_RE_ES_FALSO_QUE = re.compile(
    r"\b(?:ES\s+FALSO|NO\s+ES\s+(?:CIERTO|VERDAD|EXACTO)|RESULTA\s+FALSO|ES\s+INEXACTO|"
    r"CARECE\s+DE\s+(?:VERDAD|SUSTENTO|FUNDAMENTO))\s+(?:AFIRMAR\s+|SOSTENER\s+)?QUE\b"
    r"(?P<lo_que>[^.;]{0,200})",
    re.IGNORECASE,
)
_RE_EL_SUPUESTO_NO_CONCURRE = re.compile(
    r"\bSUPUESTO\s+F[ÁA]CTICO\b[^.;]{0,120}?\bNO\s+(?:CONCURRE|SE\s+CONFIGURA|SE\s+PRESENTA|"
    r"SE\s+CUMPLE|EXISTE|SE\s+DA)\b"
    r"|\bNO\s+(?:CONCURRE|SE\s+CONFIGURA|SE\s+PRESENTA|SE\s+CUMPLE|EXISTE|SE\s+DA)\s+EL\s+"
    r"SUPUESTO\s+F[ÁA]CTICO\b",
    re.IGNORECASE,
)
# De qué habla una oración: del hecho que afirma la entidad. 14-10-2026 (R-01):
# más estrecho que antes. «CORRESPONDE», «DISTINTO» u «OTRO» a secas hablan de
# cualquier cosa («EL VALOR FACTURADO NO CORRESPONDE A LA TARIFA PACTADA»).
_DE_QUE_HABLA = {
    HECHO_EVENTO: re.compile(
        r"\bACCIDENTE\b" + _NO_ES_UN_ACCIDENTE + r"|\bSINIESTRO|ENFERMEDAD\s+(?:LABORAL|"
        r"PROFESIONAL)|\bATEL\b|\bEVENTO\b|\bLESI[ÓO]N|ORIGEN\s+(?:COM[ÚU]N|LABORAL)|RELACIONAD|"
        r"\bSE\s+RELACIONA|(?:GUARDA|TIENE)\w*\s+(?:UNA\s+)?RELACI|V[ÍI]NCUL|\bNEXO\b",
        re.IGNORECASE,
    ),
    HECHO_AUTORIZACION: re.compile(
        r"AUTORIZ|COINCIDEN|\bOTRO\s+(?:ESTUDIO|SERVICIO|PROCEDIMIENTO|APOYO)"
        r"|\b(?:ESTUDIO|SERVICIO|PROCEDIMIENTO|APOYO)S?\s+(?:DIAGN[ÓO]STICOS?\s+)?"
        r"(?:DISTINT|DIFERENT)",
        re.IGNORECASE,
    ),
}
_RE_LA_CONSECUENCIA = re.compile(
    r"\bPAGO\b|\bPAGAR\b|\bEXIM|\bIMPID|\bIMPIDE|\bEXCLU|\bRECONOC|\bREEMBOLS|\bCOBERTURA\b",
    re.IGNORECASE,
)
# Los códigos de causal que nombra una oración («LA CAUSAL TA0201»).
_RE_CODIGO_DE_CAUSAL = re.compile(
    r"\b(?:TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX|DE)\s?\d{4}\b", re.IGNORECASE
)

# El fin de una oración: el punto y coma, los dos puntos, o el punto seguido de
# algo que no es una cifra («$ 36.400» no corta), como `_RE_FIN_DE_ORACION` de
# `glosa_service`. Con la coma, el pedazo de la oración que muestra el aviso.
_FIN_DE_ORACION = r";|:|\.(?=\s+\D|\s*$)"
_RE_FIN = re.compile(_FIN_DE_ORACION)
_RE_CORTE = re.compile(r",|" + _FIN_DE_ORACION)

# Delante de la coincidencia, en la misma oración: lo negado, lo condicionado
# (MG-01: «SI SE CONFIRMA…» no niega nada) y lo que dice la entidad.
_RE_NEGADO_DELANTE = re.compile(r"\b(?:NO|NI|NUNCA|JAM[ÁA]S|TAMPOCO)\s+$", re.IGNORECASE)
# 14-10-2026 (R-05): lo condicionado que no empieza por «SI» («DE CONFIRMARSE
# QUE…», «CUANDO…», «EN LA MEDIDA EN QUE…», «SIEMPRE QUE…»). Es propio: el de
# MG-01 (`glosa_service._RE_CONDICIONAL_DELANTE`) no se toca.
#
# 28-10-2026: una versión del arreglo de ese día (37004611) le sumó «EN EL EVENTO
# (EN) QUE/DE» para compartirla con MG-01, y se quitó en el commit siguiente. En
# ARL y en SOAT «el evento» es el accidente o la atención: «EN EL EVENTO DE
# URGENCIAS ATENDIDO EL MEDICAMENTO ESTÁ RELACIONADO CON EL ACCIDENTE» o «EN EL
# EVENTO EN QUE SE ATENDIÓ AL TRABAJADOR…» afirman el hecho, no lo condicionan, y
# con eso salían LISTO sin la historia clínica a la vista.
_RE_CONDICIONAL_DELANTE = re.compile(
    r"\b(?:SI(?!\s+BIEN\b)|EN\s+CASO\s+DE(?:\s+QUE)?|DE\s+(?:CONFIRMARSE|COMPROBARSE|VERIFICARSE|"
    r"ACREDITARSE|PROBARSE|DEMOSTRARSE|ESTABLECERSE)|CUANDO|EN\s+LA\s+MEDIDA\s+(?:EN\s+)?QUE|"
    r"SIEMPRE\s+(?:Y\s+CUANDO|QUE)|A\s+MENOS\s+QUE|SALVO\s+QUE)\b[^.;:,]*$",
    re.IGNORECASE,
)
# «EL MEDICAMENTO SI ESTÁ RELACIONADO», con el «sí» sin tilde, como lo escribe
# la IA en mayúsculas: no es condicional. Afirma el «SI» pegado a la
# coincidencia y con el servicio glosado justo delante; «VERIFICARÁ SI CONTABA…»
# sigue siendo condicional (`_condicionado`).
_RE_SI_PEGADO = re.compile(r"\s+SI\s+$", re.IGNORECASE)
_RE_COMIENZO_DE_LA_CLAUSULA = re.compile(
    _FIN_DE_ORACION + r"|\bPERO\b|\bSIN\s+EMBARGO\b|\bNO\s+OBSTANTE\b|\bDADO\s+QUE\b|\bYA\s+QUE\b|"
    r"\bPUESTO\s+QUE\b|\bPORQUE\b|\bTODA\s+VEZ\s+QUE\b|\bMIENTRAS\s+QUE\b|"
    # R-05: «PUES LAS PRESTACIONES…», «COMO QUIERA QUE…», «POR CUANTO…».
    r"\bPUES\b|\bCOMO\s+QUIERA\s+QUE\b|\bPOR\s+CUANTO\b",
    re.IGNORECASE,
)
# R-05: «LAS PRESTACIONES DERIVADAS DEL ACCIDENTE» es la norma general, aunque
# la oración nombre antes «EL MEDICAMENTO».
_RE_SUJETO_GENERICO_PLURAL = re.compile(
    r"\b(?:LAS|LOS|TODAS\s+LAS|TODOS\s+LOS)\s+(?:PRESTACIONES|ATENCIONES|SERVICIOS|"
    r"TECNOLOG[ÍI]AS|PROCEDIMIENTOS|MEDICAMENTOS|INSUMOS|GASTOS|COSTOS|CONTINGENCIAS|"
    r"COBERTURAS)(?:\s+[A-ZÁÉÍÓÚÑ]+){0,2}\s*$",
    re.IGNORECASE,
)
_RE_LO_DICE_LA_ENTIDAD = re.compile(
    r"\b(?:(?:LA|EL)\s+(?:ENTIDAD|ARL|EPS|ASEGURADORA|AUDITOR[ÍI]A|AUDITOR|GLOSA|OBJECI[ÓO]N|"
    r"PAGADOR|PAGADORA)\b[^.;:]{0,80}?\b(?:AFIRMA|SE[ÑN]ALA|ALEGA|ADUCE|SOSTIENE|ARGUMENTA|"
    r"MANIFIESTA|CONSIDERA|ESTIMA|PLANTEA|REFIERE|INDICA|OBJETA|DICE|EXPRESA|ASEGURA)\w*"
    # Con «QUE» detrás: «LA ENTIDAD OBJETA EL MEDICAMENTO, QUE SE ADMINISTRÓ…» es
    # del escrito, no de la entidad.
    r"\s+(?:[^.;:,]{0,40}?\s)?QUE\b"
    r"|\bSEG[ÚU]N\s+(?:LA|EL)\s+(?:ENTIDAD|ARL|EPS|ASEGURADORA|AUDITOR[ÍI]A|AUDITOR|GLOSA|"
    r"PAGADOR|PAGADORA)\b)",
    re.IGNORECASE,
)


# El sujeto de la cláusula es el servicio glosado: «EL MEDICAMENTO ESTÁ
# RELACIONADO CON EL ACCIDENTE» niega el hecho; «LAS ATENCIONES DERIVADAS DE UN
# ACCIDENTE DE TRABAJO SE RIGEN POR EL DECRETO-LEY 1295» es la norma, y «LA
# LESIÓN ES CONSECUENCIA DEL ACCIDENTE» no habla del servicio. Sin sujeto («DADO
# QUE SE ADMINISTRÓ…»), el del caso.
_RE_EL_SERVICIO = re.compile(
    r"\b(?:EL|LA|DICHO|DICHA|ESTE|ESTA|ESE|ESA|TAL|SU|CUYO|CUYA)\s+(?:MEDICAMENTO|SERVICIO|"
    r"PROCEDIMIENTO|ESTUDIO|EXAMEN|INSUMO|DISPOSITIVO|MATERIAL|TERAPIA|CONSULTA|TECNOLOG[ÍI]A|"
    r"F[ÁA]RMACO|ANTIBI[ÓO]TICO|APOYO\s+DIAGN[ÓO]STICO)\b",
    re.IGNORECASE,
)


def _nombre_del_servicio(texto_glosa: str) -> str:
    """La primera palabra de la descripción del renglón («CEFAZOLINA»), o ""."""
    try:
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        renglon = _servicio_del_renglon_del_concepto(texto_glosa or "")
    except Exception:  # noqa: BLE001 — sin el renglón, solo el sustantivo
        renglon = None
    palabras = _llano(renglon[1]).split() if renglon else []
    return palabras[0] if palabras and len(palabras[0]) >= 5 else ""


def _habla_del_servicio(clausula: str, texto_glosa: str) -> bool:
    llana = _llano(clausula)
    if len(llana) <= 3 or _RE_EL_SERVICIO.search(clausula):
        return True
    nombre = _nombre_del_servicio(texto_glosa)
    return bool(nombre) and nombre in llana.split()


def _clausula_de_delante(texto: str, inicio: int) -> str:
    desde = max(
        (c.end() for c in _RE_COMIENZO_DE_LA_CLAUSULA.finditer(texto, 0, inicio)), default=0
    )
    return texto[desde:inicio]


def _oracion(texto: str, m: "re.Match[str]") -> str:
    desde = max((f.end() for f in _RE_FIN.finditer(texto, 0, m.start())), default=0)
    fin = _RE_FIN.search(texto, m.end())
    return texto[desde : fin.start() if fin else len(texto)]


def _condicionado(delante: str, texto_glosa: str = "") -> bool:
    """¿Lo de delante (la misma oración) condiciona la coincidencia?"""
    si = _RE_SI_PEGADO.search(delante)
    if si:
        antes = delante[: si.start()]
        palabras = _llano(antes).split()
        nombre = _nombre_del_servicio(texto_glosa)
        if re.search(_RE_EL_SERVICIO.pattern + r"\s*$", antes, re.IGNORECASE) or (
            nombre and palabras and palabras[-1] == nombre
        ):
            # «EL MEDICAMENTO SI ESTÁ RELACIONADO»: se mira lo de antes del «SI».
            delante = antes
    return bool(_RE_CONDICIONAL_DELANTE.search(delante))


def _codigos_de(texto: str) -> set[str]:
    return {re.sub(r"\s", "", c).upper() for c in _RE_CODIGO_DE_CAUSAL.findall(texto or "")}


def _es_de_esta_causal(
    oracion: str, hechos: list[str], codigos: set[str], otros_codigos: set[str]
) -> bool:
    """¿La oración del molde («NO SE AJUSTA», «EL SUPUESTO… NO CONCURRE») habla de
    la causal del hecho? Si nombra una causal, tiene que ser esa (R-01). Si no
    nombra ninguna, cuenta si habla del hecho, o si en esa parte de la glosa no
    hay otra causal."""
    nombrados = _codigos_de(oracion)
    if nombrados:
        return bool(nombrados & codigos)
    if any(_DE_QUE_HABLA[h].search(oracion) for h in hechos):
        return True
    return not otros_codigos


@functools.lru_cache(maxsize=1)
def _re_carga() -> "re.Pattern[str]":
    """Pasarle a la entidad la carga de probar el hecho (R-03; MG-01 desde el
    13-10): las mismas piezas del cobro doble, más «LA CARGA DE COMPROBAR…» y la
    ARL o la aseguradora como quien glosa. Se arma al usarla: `glosa_service`
    importa este módulo antes de definirlas."""
    from app.services.glosa_service import (
        _LA_CARGA_RECAE_EN_QUIEN_GLOSA,
        _LE_CARGA_LA_PRUEBA_A_QUIEN_GLOSA,
        _QUIEN_GLOSA,
    )

    return re.compile(
        rf"(?P<carga>{_LE_CARGA_LA_PRUEBA_A_QUIEN_GLOSA})"
        rf"|(?P<recae>{_LA_CARGA_RECAE_EN_QUIEN_GLOSA})"
        r"|\b(?:CARGA|DEBER)\s+DE\s+(?:COMPROBAR|DEMOSTRAR|ACREDITAR|VERIFICAR)\b[^.;]{0,100}?"
        r"\b(?:RECAE|CORRESPONDE|INCUMBE|COMPETE)(?:\s+\w+MENTE)?\s+(?:EN|A|SOBRE)\s+"
        rf"(?:LA\s+|EL\s+)?(?:{_QUIEN_GLOSA}|ARL|ASEGURADORA)"
        r"|\b(?:ARL|ASEGURADORA)\s+(?:NO\s+HA\s+(?:SUSTENTADO|PRESENTADO|PROBADO|DEMOSTRADO|"
        r"APORTADO|ACREDITADO)|NO\s+(?:SUSTENT|PRESENT|PROB|DEMOSTR|APORT|ACREDIT)[OÓ]\b|"
        r"DEBE\s+(?:PROBAR|DEMOSTRAR|ACREDITAR))",
        re.IGNORECASE,
    )


def donde_niega_el_hecho(
    texto: str,
    hechos: Iterable[str],
    texto_glosa: str = "",
    codigos: Iterable[str] | None = None,
) -> "re.Match[str] | None":
    """Dónde niega el texto (plano) el hecho que afirma la entidad; o None.

    `texto_glosa` es la parte de la glosa de la causal que trae el hecho, y
    `codigos`, esa causal (sin ellos, las causales que nombra `texto_glosa`).

    No cuentan: lo condicionado («SI SE CONFIRMA QUE…», «DE CONFIRMARSE…», como en
    MG-01), lo negado («NO SE RELACIONA», que es repetir a la entidad), lo que la
    cláusula le atribuye a la entidad («LA ARL AFIRMA QUE…»), lo que no dice del
    servicio glosado (la norma general, «LAS PRESTACIONES DERIVADAS DEL
    ACCIDENTE», la lesión), lo que el escrito copia de la glosa, y lo que otra
    causal dice de sí misma («EL SUPUESTO FÁCTICO DE LA CAUSAL TA0201 NO
    CONCURRE»). En urgencias, «no requiere autorización» es la norma (MG-05), no
    negar el hecho. Sí cuenta pasarle a la entidad la carga de probarlo, si la
    oración habla del hecho (R-03, como MG-01). Lo usan el segundo intento y el
    freno del final.
    """
    hechos = [h for h in (hechos or ()) if h in (HECHO_EVENTO, HECHO_AUTORIZACION)]
    if not hechos:
        return None
    texto = texto or ""
    glosa_llana = _llano(texto_glosa)
    cods = {str(c or "").strip().upper()[:6] for c in (codigos or ()) if str(c or "").strip()}
    if not cods:
        cods = _codigos_de(texto_glosa)
    otros = _codigos_de(texto_glosa) - cods
    urgencia = HECHO_AUTORIZACION in hechos and _art_168_viene_al_caso(texto_glosa)
    patrones: list[re.Pattern[str]] = []
    if HECHO_EVENTO in hechos:
        patrones.extend((_RE_AFIRMA_LA_RELACION, _RE_AFIRMA_LA_RELACION_2))
    if HECHO_AUTORIZACION in hechos:
        patrones.append(_RE_NIEGA_LO_DE_LA_AUTORIZACION)
    for patron in patrones:
        for m in patron.finditer(texto):
            delante = texto[max(0, m.start() - 80) : m.start()]
            if _condicionado(delante, texto_glosa) or _RE_NEGADO_DELANTE.search(delante):
                continue
            if urgencia and m.groupdict().get("sin_aut"):
                continue
            clausula = _clausula_de_delante(texto, m.start())
            if _RE_LO_DICE_LA_ENTIDAD.search(clausula):
                continue
            if _RE_SUJETO_GENERICO_PLURAL.search(clausula):
                continue
            if m.groupdict().get("discrepancia"):
                # La oración entera: «… ENTRE EL APOYO DIAGNÓSTICO AUTORIZADO Y…».
                if not _DE_LA_AUTORIZACION.search(_oracion(texto, m)):
                    continue
            elif m.groupdict().get("autorizo"):
                # «SANITAS AUTORIZÓ LA TOMOGRAFÍA»: lo autorizado es lo facturado.
                lo_autorizado = _objeto(texto, m.end())
                if not lo_autorizado or not _habla_del_servicio(lo_autorizado, texto_glosa):
                    continue
            elif not m.groupdict().get("supuesto") and not _habla_del_servicio(
                clausula, texto_glosa
            ):
                continue
            pedazo = _llano(m.group(0))
            if len(pedazo) >= 12 and pedazo in glosa_llana:
                continue
            return m
    for patron in (_RE_AFIRMACION_NO_SE_AJUSTA, _RE_ES_FALSO_QUE):
        for m in patron.finditer(texto):
            lo_que = m.group("lo_que") or m.groupdict().get("lo_que2") or ""
            if _RE_LA_CONSECUENCIA.search(lo_que):
                continue
            if _condicionado(texto[max(0, m.start() - 80) : m.start()], texto_glosa):
                continue
            if _codigos_de(lo_que) - cods:
                continue
            if any(_DE_QUE_HABLA[h].search(lo_que) for h in hechos) or (_codigos_de(lo_que) & cods):
                return m
    for m in _RE_EL_SUPUESTO_NO_CONCURRE.finditer(texto):
        if _condicionado(texto[max(0, m.start() - 80) : m.start()], texto_glosa):
            continue
        if _es_de_esta_causal(_oracion(texto, m), hechos, cods, otros):
            return m
    for m in _re_carga().finditer(texto):
        if _condicionado(texto[max(0, m.start() - 80) : m.start()], texto_glosa):
            continue
        if any(_DE_QUE_HABLA[h].search(_oracion(texto, m)) for h in hechos):
            return m
    return None


def _plano(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html or "")


def niega_el_hecho(
    dictamen_html: str,
    hechos: Iterable[str],
    texto_glosa: str = "",
    codigos: Iterable[str] | None = None,
) -> "re.Match[str] | None":
    """Lo mismo, sobre lo que el hospital le dice a la entidad (la argumentación,
    sin los avisos del motor), como `_niega_la_duplicidad` de MG-01. Para el
    escrito de una sola causal (el segundo intento)."""
    from app.services.dictamen_secciones import argumentacion_html
    from app.services.glosa_service import _sin_la_voz_del_motor

    argumento = argumentacion_html(dictamen_html) or _sin_la_voz_del_motor(dictamen_html or "")
    return donde_niega_el_hecho(_plano(argumento), hechos, texto_glosa, codigos)


@dataclass
class Causal:
    """Una causal del escrito con el hecho: su código, su parte de la glosa, los
    hechos que afirma la entidad en ella y el HTML de su argumentación."""

    codigo: str
    glosa: str
    hechos: list[str] = field(default_factory=list)
    argumento_html: str = ""

    def donde_niega(self) -> "re.Match[str] | None":
        return donde_niega_el_hecho(
            _plano(self.argumento_html), self.hechos, self.glosa, [self.codigo]
        )


def causales_con_el_hecho(
    dictamen_html: str,
    *,
    texto_glosa: str,
    codigos: Iterable[str],
    codigo_principal: str,
    texto_del_principal: str,
    eps: str = "",
    con_el_principal: bool = True,
    con_las_secciones: bool = True,
) -> list[Causal]:
    """Las causales del escrito en las que la entidad afirma uno de los hechos.

    14-10-2026 (revisión en contra, R-01): el freno del final leía el escrito
    entero con los hechos de toda la glosa, y una sección que decía de su propia
    causal «EL SUPUESTO FÁCTICO… NO CONCURRE» dejaba NO LISTO el escrito por el
    hecho de otra. Ahora cada bloque de la argumentación con lo suyo: el bloque
    principal con `texto_del_principal` (lo que leyó la IA del código principal)
    y cada sección de otro código con su pedazo de la glosa (`tramo_del_codigo`,
    como la sección misma).
    """
    from app.services.dictamen_secciones import bloques_de_argumentacion_por_codigo

    codigos = [str(c or "").strip().upper() for c in codigos or () if str(c or "").strip()]
    bloques = bloques_de_argumentacion_por_codigo(dictamen_html)
    if not bloques:
        from app.services.glosa_service import _sin_la_voz_del_motor

        bloques = [("", _sin_la_voz_del_motor(dictamen_html or ""))]
    causales: list[Causal] = []
    for codigo, html in bloques:
        if codigo:
            if not con_las_secciones:
                continue
            glosa = ""
            try:
                from app.services.multi_codigo import tramo_del_codigo

                glosa = tramo_del_codigo(texto_glosa or "", codigo, codigos)
            except Exception:  # noqa: BLE001 — sin el pedazo, la glosa entera, como la sección
                glosa = ""
            glosa = glosa or texto_glosa or ""
        else:
            if not con_el_principal:
                continue
            codigo = str(codigo_principal or "").strip().upper()
            glosa = texto_del_principal or texto_glosa or ""
        hechos = hechos_del_caso(glosa, [codigo], eps)
        if hechos:
            causales.append(Causal(codigo, glosa, hechos, html))
    return causales


def pedazo(m: "re.Match[str] | None", ancho: int = 90) -> str:
    """La frase que marcó el freno, con su oración (recortada por palabras), para el aviso."""
    if not m:
        return ""
    texto = m.string
    # La oración, y dentro de ella lo que va entre comas.
    desde = max((f.end() for f in _RE_CORTE.finditer(texto, 0, m.start())), default=0)
    fin = _RE_CORTE.search(texto, m.end())
    hasta = fin.start() if fin else len(texto)
    if m.start() - desde > ancho:
        corte = texto.find(" ", m.start() - ancho, m.start())
        desde = corte + 1 if corte >= 0 else m.start()
    if hasta - m.end() > ancho:
        corte = texto.rfind(" ", m.end(), m.end() + ancho)
        hasta = corte if corte >= 0 else m.end()
    return " ".join(texto[desde:hasta].split()).strip(" ,;:")


# ── 4. El segundo intento, el REVISAR y el recuadro del NO LISTO ─────────


def _que_niega(hechos: Iterable[str], texto_glosa: str, eps: str = "") -> str:
    partes = []
    for hecho in hechos:
        if hecho == HECHO_EVENTO:
            s = _el(_lo_que_no_se_relaciona(texto_glosa, eps))
            partes.append(f"que {s} no se relaciona con {_el_evento(texto_glosa, eps)}")
        elif hecho == HECHO_AUTORIZACION:
            partes.append("que la autorización es de otro servicio")
    return " y ".join(partes)


def defecto_del_segundo_intento(
    hechos: Iterable[str], m: "re.Match[str]", texto_glosa: str, eps: str = ""
) -> dict:
    """El pedido para la IA, con la frase que marcó el freno y la fórmula."""
    hechos = list(hechos)
    return {
        "regla": REGLA_DEL_SEGUNDO_INTENTO,
        "mensaje": (
            "El escrito niega lo que afirma la entidad ("
            + _que_niega(hechos, texto_glosa, eps)
            + "): «"
            + pedazo(m)
            + "», y no se leyó la historia clínica."
        ),
        "sugerencia": (
            "No lo niegues en ningún párrafo: "
            + "; ".join(_lo_que_no_se_escribe(h, texto_glosa, eps) for h in hechos)
            + ", ni que lo que afirma la entidad «no se ajusta». En su lugar, "
            + "; además, ".join(formula(h, texto_glosa, eps) for h in hechos)
            + "."
        ),
    }


def aviso_lo_decide_el_auditor(texto_glosa: str, eps: str = "", codigo: str = "") -> str:
    """El aviso ámbar del REVISAR de la ARL (R-03), como el del cobro doble de
    MG-01. No reescribe nada: le dice al auditor qué mirar."""
    s = _el(_lo_que_no_se_relaciona(texto_glosa, eps))
    ev = _el_evento(texto_glosa, eps)
    en = f"En la causal {_escape(codigo)}, l" if codigo else "L"
    return (
        '<div style="background:#fef3c7;border-left:4px solid #d97706;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        '<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ LA ENTIDAD AFIRMA QUE '
        + _escape(s.upper())
        + " NO SE RELACIONA CON "
        + _escape(ev.upper())
        + f": {TITULO_LO_DECIDE_EL_AUDITOR}</h4>"
        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
        + en
        + f"a entidad afirma que {_escape(s)} no se relaciona con {_escape(ev)}, y eso solo lo "
        "prueba la historia clínica. Antes de radicar, mírela y, si se relaciona, anexe la "
        "historia clínica. El escrito defiende toda la glosa: desde el motor no se acepta "
        "nada (MG-25)."
        "</p></div>"
    )


def recuadro_no_listo(
    hechos: Iterable[str],
    m: "re.Match[str] | None",
    texto_glosa: str,
    eps: str = "",
    codigo: str = "",
) -> str:
    """El recuadro rojo del final: deja el escrito NO LISTO (`MARCA_NO_LISTO`)."""
    hechos = list(hechos)
    que_hacer = []
    for hecho in hechos:
        if hecho == HECHO_EVENTO:
            s = _lo_que_no_se_relaciona(texto_glosa, eps)
            que_hacer.append(
                "Quite esa frase y escriba que el hospital verificará en la historia clínica "
                f"la relación {_del(s)} con {_el_evento(texto_glosa, eps)} y la pondrá a "
                "disposición de la entidad en la mesa de conciliación; o anexe la historia "
                "clínica antes de radicar."
            )
        elif hecho == HECHO_AUTORIZACION:
            que_hacer.append(
                "Quite esa frase y discuta la consecuencia: la autorización de otro estudio no "
                "exime del pago de lo prestado con pertinencia médica, y la entidad debe "
                "verificar el trámite en sus sistemas; o anexe la historia clínica y la "
                "autorización antes de radicar."
            )
    frase = pedazo(m)
    en = f"En la causal {codigo}, la entidad afirma " if codigo else "La entidad afirma "
    return (
        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ EL ESCRITO {MARCA_NO_LISTO}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
        + _escape(en)
        + _escape(_que_niega(hechos, texto_glosa, eps))
        + ", y el escrito lo niega"
        + (f" («{_escape(frase)}»)" if frase else "")
        + " sin que se haya leído la historia clínica. "
        + " ".join(_escape(t) for t in que_hacer)
        + "</p></div>"
    )
