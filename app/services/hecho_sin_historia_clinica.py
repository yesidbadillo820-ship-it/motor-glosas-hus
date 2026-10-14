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
  (`recuadro_no_listo`, con la marca de `marcas_de_bloqueo`).

Solo cuando no hay historia clínica a la vista: el motor no leyó ningún
soporte (ni texto ni PDF directo). Con soportes leídos, la IA puede contestar
con lo que dicen, y nada de esto se aplica.

Lo que este módulo no hace (preguntas abiertas para Yesid, en el informe del
14-10-2026): no cambia la acción recomendada a REVISAR, no cuenta como negar
el pasarle a la entidad la carga de probar el hecho, y en la autorización no
mira las glosas de cantidad («se autorizaron 3 días y se facturan 5»).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from html import escape as _escape

# Los dos hechos de la decisión del 14-10-2026.
HECHO_EVENTO = "evento"  # ARL (o SOAT): «el servicio no se relaciona con el accidente»
HECHO_AUTORIZACION = "autorizacion"  # AU: «la autorización es de otro estudio»

# La marca del recuadro rojo del final: la misma de `marcas_de_bloqueo`, que la
# convierte en el motivo del NO LISTO.
MARCA_NO_LISTO = "NIEGA UN HECHO QUE SOLO PRUEBA LA HISTORIA CLÍNICA"

# La regla del segundo intento (`_bloquea` de `glosa_service` la cuenta).
REGLA_DEL_SEGUNDO_INTENTO = "niega_un_hecho_sin_historia_clinica"

# ── 1. ¿Qué hecho afirma la entidad? ─────────────────────────────────────

# El accidente o el evento. «EVENTO» a secas solo cuenta en una glosa de
# riesgos laborales o de tránsito (ver `_habla_de_un_accidente`): en una EPS,
# «no relacionado con el evento» es una glosa de pertinencia clínica, que se
# defiende con la autonomía del médico y que la decisión del 14-10 no tocó.
_ACCIDENTE = r"(?:ACCIDENTE|SINIESTRO|ENFERMEDAD\s+LABORAL|ATEL)\b"
_EVENTO = r"(?:ACCIDENTE|SINIESTRO|ENFERMEDAD\s+LABORAL|ATEL|EVENTO|LESI[ÓO]N(?:ES)?)\b"
_ART = r"(?:(?:EL|LA|LOS|LAS|UN|UNA|DICHO|DICHA|ESE|ESA|ESTE|ESTA|SU)\s+)?"
_ADJ = (
    r"(?:(?:MISMO|MISMA|PRESUNTO|PRESUNTA|CITADO|CITADA|REFERIDO|REFERIDA|REPORTADO|REPORTADA)\s+)?"
)


def _con(evento: str) -> str:
    return rf"(?:CON|A|AL|DEL?|POR)\s+{_ART}{_ADJ}(?P<evento>{evento})"


_RE_NO_SE_RELACIONA = re.compile(
    r"(?:\b(?:NO|SIN)\s+(?:SE\s+)?(?:(?:EST[ÁA]N?|ES|SON|SE\s+ENCUENTRA[N]?)\s+)?"
    r"(?:RELACIONAD[OA]S?|RELACIONA[N]?|RELACI[ÓO]N|VINCULAD[OA]S?|V[ÍI]NCULO|NEXO|"
    r"ASOCIAD[OA]S?|(?:GUARDA|TIENE)[N]?\s+(?:RELACI[ÓO]N|V[ÍI]NCULO|NEXO)|"
    r"CORRESPONDE[N]?|DERIVA[N]?|DERIVAD[OA]S?|ES\s+CONSECUENCIA)"
    r"(?:\s+(?:DIRECTA(?:MENTE)?|CAUSAL))?|\bAJEN[OA]S?)\s+" + _con(_EVENTO),
    re.IGNORECASE,
)
_RE_HABLA_DE_UN_ACCIDENTE = re.compile(
    _ACCIDENTE + r"|\bARL\b|RIESGOS\s+(?:LABORALES|PROFESIONALES)|ORIGEN\s+LABORAL|"
    r"\bFURAT\b|\bFURIPS\b|\bSOAT\b",
    re.IGNORECASE,
)

# La autorización de otro servicio, con las palabras de la entidad: dice qué se
# autorizó. «No corresponde a lo autorizado», sin decir qué se autorizó, es el
# nombre de la causal, y no entra (como la «duplicidad» sin datos de MG-01).
_RE_SE_AUTORIZO_OTRA_COSA = re.compile(
    # «LA AUTORIZACION APORTADA CORRESPONDE A ECOGRAFIA…» (N09).
    r"\bAUTORIZACI[ÓO]N(?:\s+(?:APORTADA|PRESENTADA|ADJUNTA|ANEXA|ANEXADA|EMITIDA|OTORGADA|"
    r"EXPEDIDA|RADICADA|N[ÚU]MERO\s+\S+|NO\.?\s*\S+))?\s+(?:CORRESPONDE|ES\s+(?:DE|PARA)|"
    r"FUE\s+(?:DE|PARA|EMITIDA\s+PARA|OTORGADA\s+PARA)|SE\s+(?:EMITI[ÓO]|OTORG[ÓO]|EXPIDI[ÓO])\s+"
    r"(?:PARA|POR))\b"
    # «SE AUTORIZÓ ECOGRAFÍA Y SE FACTURA…» (no «NO SE AUTORIZÓ»: eso es otra glosa).
    r"|(?<!NO\s)\bSE\s+AUTORIZ(?:[ÓO]|ARON)\b"
    # «LO AUTORIZADO FUE…», «EL ESTUDIO AUTORIZADO ES…».
    r"|\b(?:LO|EL|LA|LOS|LAS)\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){0,2}?AUTORIZAD[OA]S?\s+(?:ES|FUE|FUERON|SON|"
    r"CORRESPONDE[N]?)\b"
    # «AUTORIZACIÓN DE OTRO ESTUDIO», «SE FACTURA UN ESTUDIO DISTINTO AL AUTORIZADO».
    r"|\bAUTORIZACI[ÓO]N\s+(?:DE|PARA)\s+OTR[OA]\b"
    r"|\b(?:DISTINT[OA]S?|DIFERENTES?)\s+(?:A|AL|DE|DEL)\s+(?:LO\s+|LA\s+)?AUTORIZAD[OA]",
    re.IGNORECASE,
)


# Lo autorizado dicho en cantidad («SE AUTORIZARON 3 DÍAS Y SE FACTURAN 5»): es
# una diferencia de cantidades, no otro estudio, y la decisión del 14-10 no la
# tocó (queda como pregunta para Yesid).
_RE_UNA_CANTIDAD = re.compile(
    # «UN», «UNA» no: «SE AUTORIZÓ UNA ECOGRAFÍA» es otro estudio.
    r"\s*(?:A\s+|DE\s+|PARA\s+)?(?:\d|(?:DOS|TRES|CUATRO|CINCO|SEIS|SIETE|OCHO|NUEVE|DIEZ)\b)",
    re.IGNORECASE,
)


def _autorizo_otra_cosa(texto: str) -> "re.Match[str] | None":
    for m in _RE_SE_AUTORIZO_OTRA_COSA.finditer(texto or ""):
        if not _RE_UNA_CANTIDAD.match(texto, m.end()):
            return m
    return None


def _habla_de_un_accidente(texto_glosa: str, eps: str) -> bool:
    if _RE_HABLA_DE_UN_ACCIDENTE.search(texto_glosa or ""):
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
    for m in _RE_NO_SE_RELACIONA.finditer(texto):
        if m.group("evento").upper().startswith(("EVENTO", "LESI")) and not _habla_de_un_accidente(
            texto_glosa, eps
        ):
            continue
        return m
    return None


def hechos_del_caso(texto_glosa: str, codigos: Iterable[str], eps: str = "") -> list[str]:
    """Los hechos de la decisión del 14-10 que afirma la entidad en esta glosa.

    - `HECHO_EVENTO`: dice que el servicio no se relaciona con el accidente (de
      trabajo o de tránsito), el siniestro o la enfermedad laboral; o con el
      «evento», en una glosa que habla de un accidente o de una ARL.
    - `HECHO_AUTORIZACION`: en una causal AU, dice qué otro servicio se autorizó
      (no una cantidad distinta de lo autorizado).

    Lista vacía si no afirma ninguno. No mira si hay soportes: eso lo decide quien
    la llama (la regla vale solo sin la historia clínica a la vista).
    """
    hechos: list[str] = []
    if _donde_no_se_relaciona(texto_glosa, eps):
        hechos.append(HECHO_EVENTO)
    if any(str(c or "").strip().upper().startswith("AU") for c in codigos or ()):
        if _autorizo_otra_cosa(_lo_que_dice_la_entidad(texto_glosa)):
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


def _llano(texto: str) -> str:
    n = unicodedata.normalize("NFKD", str(texto or "").upper())
    return " ".join(
        re.sub(r"[^A-Z0-9]+", " ", "".join(c for c in n if not unicodedata.combining(c))).split()
    )


def _lo_que_no_se_relaciona(texto_glosa: str, eps: str = "") -> str:
    m = _donde_no_se_relaciona(texto_glosa, eps)
    if m:
        antes = _llano(m.string[max(0, m.start() - 40) : m.start()]).split()
        if antes:
            for raiz, sustantivo in _SUSTANTIVOS:
                if antes[-1].startswith(raiz):
                    return sustantivo
    return "servicio"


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
        else _autorizo_otra_cosa(texto)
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
            f"{_del(s)} con el accidente y que, si se confirma que no guarda relación, "
            "reconoce ese valor"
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
        return (
            f"no escribas que {s} sí se relaciona con el accidente, que guarda relación con "
            "él, que es consecuencia suya o que se administró o se prestó en el marco del "
            "accidente"
        )
    # En urgencias, que no requiere autorización es la norma (art. 168, MG-05):
    # eso no es negar el hecho.
    sin_autorizacion = (
        "" if _art_168_viene_al_caso(texto_glosa) else ", que no requería autorización"
    )
    return (
        "no escribas que el servicio corresponde a lo autorizado, que sí fue autorizado o "
        f"estaba autorizado, que la autorización lo cubre{sin_autorizacion}, ni que la "
        "diferencia o los servicios distintos son «supuestos»"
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
            titulo = (
                f"═══ LA ENTIDAD AFIRMA QUE {_el(s).upper()} NO SE RELACIONA CON EL ACCIDENTE ═══\n"
            )
            por_que = (
                "Eso solo lo prueba o lo desmiente la historia clínica, y no la tienes a la "
                "vista. Si es cierto, corresponde reconocer ese valor; si no lo es, lo prueba la "
                "historia clínica. Eso lo decide el auditor.\n"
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
            + "1. No niegues lo que afirma la entidad: "
            + _lo_que_no_se_escribe(hecho, texto_glosa, eps)
            + ", ni que lo que afirma la entidad «no se ajusta» o que el supuesto de la causal "
            "no concurre. Lo dicho en condicional sí se puede.\n"
            + "2. "
            + lo_que_si[0].upper()
            + lo_que_si[1:]
            + ".\n"
        )
    return "\n".join(bloques)


# ── 3. ¿El escrito niega el hecho? ───────────────────────────────────────

# ARL: el escrito afirma la relación con el accidente («ESTÁ RELACIONADO CON EL
# ACCIDENTE DE TRABAJO», N11-2; «SE ADMINISTRA EN EL MARCO DE UN ACCIDENTE DE
# TRABAJO», N11-1 y N11-3).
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
    r"|\bOBEDECEN?"
    r")\s+" + _con(_EVENTO) + r"|\b(?:SE\s+(?:ADMINISTR|SUMINISTR|APLIC|PRESCRIB|ORDEN|FORMUL|"
    r"REALIZ|PRACTIC|PREST|UTILIZ)\w*"
    r"|(?:FUE|FUERON)\s+(?:ADMINISTRAD|SUMINISTRAD|APLICAD|PRESCRIT|ORDENAD|FORMULAD|REALIZAD|"
    r"PRACTICAD|PRESTAD|UTILIZAD)[OA]S?"
    r"|(?:ADMINISTRAD|SUMINISTRAD|APLICAD|PRESCRIT|ORDENAD|FORMULAD|REALIZAD|PRACTICAD|"
    r"PRESTAD|UTILIZAD)[OA]S?)\s+"
    r"(?:EN\s+EL\s+MARCO|CON\s+OCASI[ÓO]N|COMO\s+CONSECUENCIA|A\s+CAUSA|EN\s+RAZ[ÓO]N|"
    r"PARA\s+(?:EL\s+)?(?:MANEJO|TRATAMIENTO|ATENCI[ÓO]N))\s+(?:DEL?|A)\s+"
    + _ART
    + _ADJ
    + r"(?:ACCIDENTE|SINIESTRO|ENFERMEDAD\s+LABORAL|ATEL|EVENTO|LESI[ÓO]N(?:ES)?)\b",
    re.IGNORECASE,
)

# AU: el escrito dice que el servicio sí estaba autorizado, que no hacía falta
# autorización o que la diferencia es «supuesta» («NO REQUIERE AUTORIZACIÓN
# PREVIA», N09-2; «SUPUESTOS APOYOS DIAGNÓSTICOS DIFERENTES», N09-1).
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
    r"|\b(?:ESTABA|SE\s+ENCONTRABA|HAB[ÍI]A\s+SIDO)\s+(?:DEBIDAMENTE\s+|PREVIAMENTE\s+)?"
    r"AUTORIZAD[OA]"
    r"|\bCONTABAN?\s+CON\s+(?:LA\s+|SU\s+|UNA\s+)?(?:DEBIDA\s+|RESPECTIVA\s+|CORRESPONDIENTE\s+|"
    r"PREVIA\s+)?AUTORIZACI[ÓO]N"
    r"|\bDEBIDAMENTE\s+AUTORIZAD[OA]"
    r"|\bAUTORIZACI[ÓO]N(?:\s+(?:APORTADA|PRESENTADA|EMITIDA|OTORGADA|EXPEDIDA))?\s+"
    r"(?:CUBRE|CUBR[ÍI]A|AMPARA|AMPARABA|INCLUYE|INCLU[ÍI]A|COMPRENDE|COMPREND[ÍI]A|ABARCA)\b"
    r"|\b(?:AMPARAD|CUBIERT)[OA]S?\s+POR\s+(?:LA|UNA|DICHA|ESA)\s+AUTORIZACI[ÓO]N"
    r"|(?P<sin_aut>\bNO\s+(?:REQUER[ÍI]AN?|REQUIEREN?|NECESITA(?:BA)?N?|EXIG[ÍI]AN?|EXIGEN?|"
    r"ERA\s+(?:NECESARIA|EXIGIBLE|REQUERIDA)|SE\s+REQUER[ÍI]A|SE\s+REQUIERE|"
    r"EST(?:[ÁA]|ABA)N?\s+SUJET[OA]S?\s+A)\s+(?:DE\s+)?(?:LA\s+|UNA\s+|NINGUNA\s+)?"
    r"(?:PREVIA\s+)?AUTORIZACI[ÓO]N"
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
# 14-10 ya no se le dan en estos casos (`regla_para_la_ia`).
_RE_AFIRMACION_NO_SE_AJUSTA = re.compile(
    r"\bAFIRMACI[OÓ]N\s+DE\s+(?:LA\s+)?(?:AUDITOR[IÍ]A|ENTIDAD|ARL|EPS|ASEGURADORA)\s+DE\s+QUE\b"
    r"(?P<lo_que>[^.]{0,200}?)\bNO\s+SE\s+AJUSTA",
    re.IGNORECASE,
)
_RE_EL_SUPUESTO_NO_CONCURRE = re.compile(
    r"\bSUPUESTO\s+F[ÁA]CTICO\b[^.;]{0,120}?\bNO\s+(?:CONCURRE|SE\s+CONFIGURA|SE\s+PRESENTA|"
    r"SE\s+CUMPLE|EXISTE|SE\s+DA)\b"
    r"|\bNO\s+(?:CONCURRE|SE\s+CONFIGURA|SE\s+PRESENTA|SE\s+CUMPLE|EXISTE|SE\s+DA)\s+EL\s+"
    r"SUPUESTO\s+F[ÁA]CTICO\b",
    re.IGNORECASE,
)
# Lo que afirma la entidad, dicho por el molde, sobre cada hecho; y la
# consecuencia, que sí se discute (la falta de autorización «impide el pago»).
_DE_QUE_HABLA = {
    HECHO_EVENTO: re.compile(r"RELACI|ACCIDENTE|EVENTO|SINIESTRO|LABORAL", re.IGNORECASE),
    HECHO_AUTORIZACION: re.compile(
        r"AUTORIZ|CORRESPONDE|DISTINT|DIFERENT|\bOTR[OA]\b", re.IGNORECASE
    ),
}
_RE_LA_CONSECUENCIA = re.compile(
    r"\bPAGO\b|\bPAGAR\b|\bEXIM|\bIMPID|\bIMPIDE|\bEXCLU|\bRECONOC|\bREEMBOLS|\bCOBERTURA\b",
    re.IGNORECASE,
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
_RE_COMIENZO_DE_LA_CLAUSULA = re.compile(
    _FIN_DE_ORACION + r"|\bPERO\b|\bSIN\s+EMBARGO\b|\bNO\s+OBSTANTE\b|\bDADO\s+QUE\b|\bYA\s+QUE\b|"
    r"\bPUESTO\s+QUE\b|\bPORQUE\b|\bTODA\s+VEZ\s+QUE\b|\bMIENTRAS\s+QUE\b",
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


def donde_niega_el_hecho(
    texto: str, hechos: Iterable[str], texto_glosa: str = ""
) -> "re.Match[str] | None":
    """Dónde niega el texto (plano) el hecho que afirma la entidad; o None.

    No cuentan: lo condicionado («SI SE CONFIRMA QUE…», como en MG-01), lo
    negado («NO SE RELACIONA», que es repetir a la entidad), lo que la cláusula
    le atribuye a la entidad («LA ARL AFIRMA QUE…»), lo que no dice del servicio
    glosado (la norma general, la lesión) y lo que el escrito copia de la glosa. En urgencias, «no requiere autorización» es la norma (MG-05), no
    negar el hecho. Lo usa el freno del segundo intento y el del final.
    """
    from app.services.glosa_service import _RE_CONDICIONAL_DELANTE

    hechos = [h for h in (hechos or ()) if h in (HECHO_EVENTO, HECHO_AUTORIZACION)]
    if not hechos:
        return None
    texto = texto or ""
    glosa_llana = _llano(texto_glosa)
    urgencia = HECHO_AUTORIZACION in hechos and _art_168_viene_al_caso(texto_glosa)
    patrones: list[re.Pattern[str]] = []
    if HECHO_EVENTO in hechos:
        patrones.append(_RE_AFIRMA_LA_RELACION)
    if HECHO_AUTORIZACION in hechos:
        patrones.append(_RE_NIEGA_LO_DE_LA_AUTORIZACION)
    for patron in patrones:
        for m in patron.finditer(texto):
            delante = texto[max(0, m.start() - 80) : m.start()]
            if _RE_CONDICIONAL_DELANTE.search(delante) or _RE_NEGADO_DELANTE.search(delante):
                continue
            if urgencia and m.groupdict().get("sin_aut"):
                continue
            clausula = _clausula_de_delante(texto, m.start())
            if _RE_LO_DICE_LA_ENTIDAD.search(clausula):
                continue
            if m.groupdict().get("discrepancia"):
                # La oración entera: «… ENTRE EL APOYO DIAGNÓSTICO AUTORIZADO Y…».
                desde = max((f.end() for f in _RE_FIN.finditer(texto, 0, m.start())), default=0)
                fin = _RE_FIN.search(texto, m.end())
                if not _DE_LA_AUTORIZACION.search(texto[desde : fin.start() if fin else None]):
                    continue
            elif not m.groupdict().get("supuesto") and not _habla_del_servicio(
                clausula, texto_glosa
            ):
                continue
            pedazo = _llano(m.group(0))
            if len(pedazo) >= 12 and pedazo in glosa_llana:
                continue
            return m
    for m in _RE_AFIRMACION_NO_SE_AJUSTA.finditer(texto):
        lo_que = m.group("lo_que") or ""
        if _RE_LA_CONSECUENCIA.search(lo_que):
            continue
        if any(_DE_QUE_HABLA[h].search(lo_que) for h in hechos):
            return m
    for m in _RE_EL_SUPUESTO_NO_CONCURRE.finditer(texto):
        if not _RE_CONDICIONAL_DELANTE.search(texto[max(0, m.start() - 80) : m.start()]):
            return m
    return None


def niega_el_hecho(
    dictamen_html: str, hechos: Iterable[str], texto_glosa: str = ""
) -> "re.Match[str] | None":
    """Lo mismo, sobre lo que el hospital le dice a la entidad (la argumentación,
    sin los avisos del motor), como `_niega_la_duplicidad` de MG-01."""
    from app.services.dictamen_secciones import argumentacion_html
    from app.services.glosa_service import _sin_la_voz_del_motor

    argumento = argumentacion_html(dictamen_html) or _sin_la_voz_del_motor(dictamen_html or "")
    return donde_niega_el_hecho(re.sub(r"<[^>]+>", " ", argumento), hechos, texto_glosa)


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


# ── 4. El segundo intento y el recuadro del NO LISTO ─────────────────────


def _que_niega(hechos: Iterable[str], texto_glosa: str, eps: str = "") -> str:
    partes = []
    for hecho in hechos:
        if hecho == HECHO_EVENTO:
            s = _el(_lo_que_no_se_relaciona(texto_glosa, eps))
            partes.append(f"que {s} no se relaciona con el accidente")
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
            "No lo niegues: "
            + "; ".join(_lo_que_no_se_escribe(h, texto_glosa, eps) for h in hechos)
            + ", ni que lo que afirma la entidad «no se ajusta». En su lugar, "
            + "; además, ".join(formula(h, texto_glosa, eps) for h in hechos)
            + "."
        ),
    }


def recuadro_no_listo(
    hechos: Iterable[str], m: "re.Match[str] | None", texto_glosa: str, eps: str = ""
) -> str:
    """El recuadro rojo del final: deja el escrito NO LISTO (`MARCA_NO_LISTO`)."""
    hechos = list(hechos)
    que_hacer = []
    for hecho in hechos:
        if hecho == HECHO_EVENTO:
            s = _lo_que_no_se_relaciona(texto_glosa, eps)
            que_hacer.append(
                "Quite esa frase y escriba que el hospital verificará en la historia clínica "
                f"la relación {_del(s)} con el accidente y que, si se confirma que no guarda "
                "relación, reconoce ese valor; o anexe la historia clínica antes de radicar."
            )
        elif hecho == HECHO_AUTORIZACION:
            que_hacer.append(
                "Quite esa frase y discuta la consecuencia: la autorización de otro estudio no "
                "exime del pago de lo prestado con pertinencia médica, y la entidad debe "
                "verificar el trámite en sus sistemas; o anexe la historia clínica y la "
                "autorización antes de radicar."
            )
    frase = pedazo(m)
    return (
        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ EL ESCRITO {MARCA_NO_LISTO}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
        "La entidad afirma "
        + _escape(_que_niega(hechos, texto_glosa, eps))
        + ", y el escrito lo niega"
        + (f" («{_escape(frase)}»)" if frase else "")
        + " sin que se haya leído la historia clínica. "
        + " ".join(_escape(t) for t in que_hacer)
        + "</p></div>"
    )
