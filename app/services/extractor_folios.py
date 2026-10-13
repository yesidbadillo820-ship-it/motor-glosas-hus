"""
extractor_folios.py — Detecta folios, páginas y referencias documentales
=========================================================================
Analiza el texto extraído de los PDFs adjuntos para identificar:
  • Números de folio ("folio 59", "fl. 15", "hoja 23")
  • Números de página ("pág. 7", "página 3")
  • Fechas específicas (dd/mm/yyyy)
  • Firmas ("firmado por Dr. X")

Estos datos se inyectan al prompt IA para que la respuesta cite
referencias documentales específicas del expediente, haciendo la
respuesta casi imposible de ratificar por la EPS.
"""

from __future__ import annotations
import re
import unicodedata
from collections import Counter


_PATRON_FOLIO = re.compile(
    r"(?:folio|fl\.?|hoja|página|pagina|pág\.?|pag\.?)\s*(?:no?\.?|número|num\.?)?\s*(\d{1,4})",
    re.IGNORECASE,
)
_PATRON_FECHA = re.compile(r"\b(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{2,4})\b")
_PATRON_CIE10 = re.compile(r"\b([A-Z]\d{2}(?:\.\d)?)\b")
_PATRON_CUPS_6D = re.compile(r"\b(\d{6})\b")
_PATRON_HC = re.compile(
    r"(?:hist\.?\s*cl[íi]nica|historia\s*cl[íi]nica|HC)[\s#:]*(\d{4,12})", re.IGNORECASE
)
_PATRON_FIRMA = re.compile(
    r"(?:firmado|firma|suscrito|expedido)\s+por[\s:]*(Dr\.?\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3})",
    re.IGNORECASE,
)


def extraer_referencias_documentales(contexto_pdf: str) -> dict:
    """Escanea el contexto PDF y retorna referencias documentales estructuradas.

    Returns:
        {
            "folios_citables": [list of int],     # folios mencionados
            "fechas_citables": [list of str],     # fechas DD/MM/YYYY
            "cie10_encontrados": [list of str],   # códigos CIE-10
            "cups_encontrados": [list of str],    # CUPS de 6 dígitos
            "historias_clinicas": [list of str],
            "firmas_medicos": [list of str],
            "resumen_citable": str,               # texto listo para prompt IA
        }
    """
    if not contexto_pdf:
        return {
            "folios_citables": [],
            "fechas_citables": [],
            "cie10_encontrados": [],
            "cups_encontrados": [],
            "historias_clinicas": [],
            "firmas_medicos": [],
            "resumen_citable": "",
        }

    # Folios (top 5 más frecuentes)
    folios = [int(m) for m in _PATRON_FOLIO.findall(contexto_pdf) if 1 <= int(m) <= 9999]
    folios_top = [f for f, _ in Counter(folios).most_common(5)]

    # Fechas (únicas)
    fechas_raw = _PATRON_FECHA.findall(contexto_pdf)
    fechas_norm = []
    for d, m, y in fechas_raw:
        try:
            dia, mes, ano = int(d), int(m), int(y)
            if len(y) == 2:
                ano = 2000 + ano if ano < 50 else 1900 + ano
            if 1 <= dia <= 31 and 1 <= mes <= 12 and 2020 <= ano <= 2030:
                fechas_norm.append(f"{dia:02d}/{mes:02d}/{ano}")
        except ValueError:
            continue
    fechas_unicas = list(dict.fromkeys(fechas_norm))[:8]

    # CIE-10
    cie10 = list(dict.fromkeys(_PATRON_CIE10.findall(contexto_pdf)))[:6]

    # CUPS
    cups = list(dict.fromkeys(_PATRON_CUPS_6D.findall(contexto_pdf)))[:10]

    # Historias clínicas
    hc = list(dict.fromkeys(_PATRON_HC.findall(contexto_pdf)))[:3]

    # Firmas
    firmas = list(dict.fromkeys(_PATRON_FIRMA.findall(contexto_pdf)))[:3]

    # Resumen citable para el prompt
    lineas = []
    if folios_top:
        lineas.append(
            f"  • Folios del expediente referenciables: {', '.join(str(f) for f in folios_top)}"
        )
    if fechas_unicas:
        lineas.append(f"  • Fechas documentales: {', '.join(fechas_unicas[:5])}")
    if hc:
        lineas.append(f"  • Historia(s) clínica(s) N°: {', '.join(hc)}")
    if firmas:
        lineas.append(f"  • Firma(s) identificada(s): {'; '.join(firmas)}")
    if cie10:
        lineas.append(f"  • Diagnóstico(s) CIE-10: {', '.join(cie10)}")
    if cups:
        lineas.append(f"  • CUPS presentes en soporte: {', '.join(cups[:5])}")

    resumen = (
        "\n".join(lineas) if lineas else "  (sin referencias documentales específicas detectadas)"
    )

    return {
        "folios_citables": folios_top,
        "fechas_citables": fechas_unicas,
        "cie10_encontrados": cie10,
        "cups_encontrados": cups,
        "historias_clinicas": hc,
        "firmas_medicos": firmas,
        "resumen_citable": resumen,
    }


# ─────────────────────────────────────────────────────────────────────────
#  VERIFICACIÓN DE FOLIOS CITADOS — 20-08-2026
#
#  Hasta hoy el motor ya no inventaba CUPS ni soportes, pero SÍ folios. Un
#  dictamen podía decir «SEGÚN CONSTA EN EL FOLIO 25 DE LA HISTORIA CLÍNICA»
#  sin que nadie hubiera abierto una historia clínica. Es la afirmación más
#  fácil de tumbar que existe: la EPS pide el folio 25, no está, y ratifica
#  la glosa completa — además de dejar en el expediente una afirmación
#  documental falsa firmada por el hospital.
#
#  La clave que hace segura la verificación: **la IA y el verificador leen
#  exactamente el mismo texto**. Si el folio no aparece en lo que la IA
#  pudo leer, la IA no lo leyó: se lo inventó.
# ─────────────────────────────────────────────────────────────────────────

# Palabras con las que un documento —o un dictamen— nombra un folio.
# El \b inicial evita que "PORTAFOLIO 5" cuente como folio.
_PALABRA_FOLIO = r"(?:folios?|fls?\.|hojas?|p[áa]ginas?|p[áa]gs?\.|pags?\.)"

# Un folio citado puede venir suelto ("FOLIO 25"), en lista ("FOLIOS 3, 5 Y 7")
# o en rango ("FOLIOS 12 AL 15"). Se capturan TODOS los números escritos; los
# rangos NO se expanden a propósito: un dictamen que dice «FOLIOS 1 A 40»
# afirma esos dos extremos, no cuarenta folios, y expandirlos llenaría la
# pantalla del auditor de avisos que no puede atender.
_PATRON_FOLIO_CITADO = re.compile(
    r"\b" + _PALABRA_FOLIO + r"\s*(?:nros?\.?|n[oº°]s?\.?|n[uú]meros?|nums?\.?)?\s*"
    r"(\d{1,4}(?:\s*(?:,|y|a|al|-|–|—|hasta)\s*\d{1,4})*)",
    re.IGNORECASE,
)


def _numeros_de(bruto: str) -> list[int]:
    """Los números escritos dentro de una lista/rango de folios."""
    return [int(n) for n in re.findall(r"\d{1,4}", bruto or "") if 1 <= int(n) <= 9999]


def folios_citados(texto: str) -> list[int]:
    """Folios que un texto AFIRMA, en orden y sin repetir.

    Se usa sobre el dictamen: es lo que el hospital le está diciendo a la EPS
    que revise.
    """
    if not texto:
        return []
    vistos: list[int] = []
    for bruto in _PATRON_FOLIO_CITADO.findall(texto):
        for n in _numeros_de(bruto):
            if n not in vistos:
                vistos.append(n)
    return vistos


def folios_en_evidencia(texto: str) -> set[int]:
    """Folios que de verdad aparecen en el texto leído del expediente.

    A diferencia de `extraer_referencias_documentales`, que devuelve solo los
    5 más frecuentes para no saturar el prompt, aquí se devuelven TODOS: si se
    comparara contra la lista recortada, un folio real pero poco repetido se
    marcaría como inventado.
    """
    if not texto:
        return set()
    return {int(m) for m in _PATRON_FOLIO.findall(texto) if 1 <= int(m) <= 9999}


def folios_inventados(dictamen: str, evidencia: str) -> list[int]:
    """Folios que el dictamen cita y que NO están en el expediente leído.

    `evidencia` es el texto que la IA tuvo a la vista (contexto de los PDF y
    el texto de la glosa). Vacío significa que no se leyó ningún soporte: ahí
    CUALQUIER folio citado es inventado, porque no había de dónde sacarlo.
    """
    citados = folios_citados(dictamen)
    if not citados:
        return []
    reales = folios_en_evidencia(evidencia)
    return [f for f in citados if f not in reales]


# ─────────────────────────────────────────────────────────────────────────
#  AFIRMACIONES DOCUMENTALES SIN RESPALDO — 20-08-2026
#
#  Hermano del control de folios, para el caso que aquel no ve. Yesid probó
#  una glosa de pertinencia (CL0801, AXA COLPATRIA) SIN adjuntar un solo
#  soporte, y el dictamen salió afirmando:
#
#      «…CUMPLE CON LOS CRITERIOS CLÍNICOS DEL MÉDICO TRATANTE, QUIEN
#       DOCUMENTÓ LA INDICACIÓN EN LA HISTORIA CLÍNICA INTEGRAL.»
#
#  Nadie abrió una historia clínica. La medalla decía «7 citas contra corpus ·
#  0 hallazgos» y el sello «VALIDADO POR QUALITY GATE». No cita ningún folio,
#  así que el control de folios la deja pasar limpia.
#
#  Es la misma mentira sin el número: el hospital certifica ante la EPS lo que
#  dice un documento que no leyó. Y en pertinencia es justo el punto en
#  disputa, así que la EPS pide la historia, ve que la afirmación no sale de
#  ahí, y ratifica.
#
#  REGLA DELIBERADAMENTE ESTRECHA: solo se marca cuando NO se leyó ningún
#  soporte. Con soportes a la vista no se puede saber sin leerlos de verdad si
#  la afirmación es fiel, y un aviso equivocado es peor que ninguno — enseña
#  al auditor a ignorar los avisos. Media verificación honesta vale más que
#  una completa que se inventa la mitad.
# ─────────────────────────────────────────────────────────────────────────

# Documentos clínicos cuyo CONTENIDO solo se puede afirmar habiéndolos leído.
_DOC_CLINICO = (
    r"(?:historias?\s+cl[íi]nicas?|epicrisis|hojas?\s+de\s+atenci[óo]n"
    r"|descripci[óo]n\s+quir[úu]rgica|hojas?\s+de\s+administraci[óo]n"
    r"|registros?\s+de\s+enfermer[íi]a|notas?\s+m[ée]dicas?"
    r"|notas?\s+de\s+evoluci[óo]n|evoluci[óo]n\s+m[ée]dica"
    r"|record\s+anest[ée]sico|f[óo]rmulas?\s+m[ée]dicas?)"
)

# Verbos con los que un dictamen AFIRMA lo que un documento dice. No entran
# los que solo lo anuncian u ofrecen ("se anexa", "se remite", "obra en el
# expediente", "está a disposición"): esos no afirman contenido.
# Se listan las formas conjugadas una por una, con y sin tilde: muchos
# dictámenes salen en mayúsculas y sin acentos. No entra "DOCUMENTAL" ni
# "DOCUMENTACIÓN" (adjetivo y sustantivo, no afirman nada).
_VERBO_AFIRMA = (
    r"(?:acredit(?:a|an|[óo]|aron)"
    # 01-10-2026 (aprobado por Yesid): sin tilde, «DOCUMENTO» y «REGISTRO»
    # son también el sustantivo. «LA HISTORIA CLÍNICA ES DOCUMENTO DE PLENA
    # PRUEBA» y «(VII) DESCRIPCIÓN QUIRÚRGICA Y REGISTRO ANESTÉSICO» salían
    # como si la historia «documentó» o «registró» algo. Con tilde es el
    # verbo siempre; sin tilde, solo con su complemento detrás («EL MÉDICO
    # DOCUMENTO LA INDICACIÓN»). «QUE» no cuenta: «LA EPICRISIS, DOCUMENTO
    # QUE RESUME LA ATENCIÓN» es el sustantivo.
    r"|document(?:a|an|ó|aron)|documento(?=\s+(?:el|la|los|las|un|una)\s)"
    r"|registr(?:a|an|ó|aron)|registro(?=\s+(?:el|la|los|las|un|una)\s)"
    r"|consign(?:a|an|[óo]|aron)"
    r"|certific(?:a|an|[óo]|aron)"
    r"|evidenci(?:a|an|[óo]|aron)"
    r"|describ(?:e|en|i[óo])"
    r"|demuestra[n]?|reflej(?:a|an)|const(?:a|an|[óo])"
    r"|da\s+cuenta|dan\s+cuenta|deja\s+constancia"
    r"|cumpl(?:e|en|i[óo])|contien(?:e|en)|inclu(?:ye|yen)"
    r"|(?:indicad|consignad|registrad|documentad|descrit|acreditad|evidenciad"
    r"|soportad|sustentad|plasmad|anotad|demostrad|justificad|certificad"
    r"|contenid)(?:o|a|os|as)"
    r"|se\s+(?:observa|evidencia|consigna|describe|registra|acredita))\b"
)

# "EL DOCUMENTO DE LA HISTORIA CLÍNICA" es un sustantivo, no una afirmación.
# Sin esta guarda, «SE APORTA EL DOCUMENTO DE LA HISTORIA CLÍNICA» —que no
# afirma ningún contenido— saldría marcado.
_NO_TRAS_ARTICULO = (
    r"(?<!\bEL )(?<!\bUN )(?<!\bDEL )(?<!\bLOS )(?<!\bel )(?<!\bun )(?<!\bdel )(?<!\blos )"
)

# «LA HISTORIA CLÍNICA ACREDITA…»  y  «…CONSTA EN LA HISTORIA CLÍNICA»
_AFIRMACION_DOCUMENTAL = re.compile(
    rf"(?:{_DOC_CLINICO}[^.;]{{0,60}}?\s{_NO_TRAS_ARTICULO}{_VERBO_AFIRMA}"
    rf"|{_NO_TRAS_ARTICULO}{_VERBO_AFIRMA}\s[^.;]{{0,60}}?"
    # «… SOPORTADA POR LA HISTORIA CLÍNICA» (05-10-2026, batería: B32-1, sin un
    # solo soporte). Solo veía «en/de la historia».
    rf"\b(?:en|de|por)\s+(?:la|el|las|los)\s+{_DOC_CLINICO})",
    re.IGNORECASE,
)

# Señales de que SÍ se leyó un expediente. Si el texto que tuvo la IA a la
# vista trae cualquiera de estas, hubo documento y esta verificación se
# abstiene (la de folios sigue operando por su cuenta).
_SENAL_DE_EXPEDIENTE = re.compile(
    rf"(?:{_PALABRA_FOLIO}\s*\d|═+\s*(?:SOPORTE|DOCUMENTO)"
    r"|SOPORTES\s+DOCUMENTALES|EVIDENCIA\s+FORENSE)",
    re.IGNORECASE,
)


def se_leyo_expediente(evidencia: str) -> bool:
    """¿El texto que la IA tuvo a la vista contiene algún documento clínico?"""
    if not evidencia or not evidencia.strip():
        return False
    return bool(_SENAL_DE_EXPEDIENTE.search(evidencia))


# La lista de documentos que la factura «incorpora», sin ningún soporte a la
# vista (01-10-2026, aprobado por Yesid). Es la plantilla SO-G02: «LA FACTURA
# FUE RADICADA ACOMPAÑADA DE LA TOTALIDAD DE LOS SOPORTES… LA FACTURACIÓN
# INCORPORA: (I) FACTURA ELECTRÓNICA DE VENTA; (II) AUTORIZACIÓN PREVIA…». El
# prompt la prohíbe sin evidencia (regla 8.septdecies), y en la batería del
# 30-09 la IA la copió en cinco escritos sin un solo soporte. El revisor la
# marcaba solo de casualidad, por la palabra «REGISTRO» del renglón (VII).
_LISTA_DE_SOPORTES = re.compile(
    # La factura, la cuenta o el expediente «incorpora: (I)…». No lo que una
    # norma «incluye: (I)…», que describe la norma, ni «incluye: 1.500».
    r"\b(?:FACTURA|FACTURACI[ÓO]N|CUENTA|EXPEDIENTE)\b[^.;:]{0,30}?"
    r"\b(?:INCORPORA|CONTIENE|INCLUYE|COMPRENDE)\b[^.;:]{0,40}:\s*\(?\s*(?:I|1|A)\s*[).](?!\d)"
    r"|ACOMPAÑAD[OA]\s+DE\s+LA\s+TOTALIDAD\s+DE\s+(?:LOS\s+)?SOPORTES",
    re.IGNORECASE,
)


def listas_de_soportes_sin_respaldo(dictamen: str, evidencia: str) -> list[str]:
    """Frases que dicen que la factura trae documentos que nadie vio.

    Como la de abajo, se abstiene cuando se leyó expediente: con soportes a la
    vista, la lista puede ser cierta.
    """
    if not dictamen or se_leyo_expediente(evidencia):
        return []
    hallazgos: list[str] = []
    for frase in re.split(r"(?<=[.;])\s+", dictamen):
        if _LISTA_DE_SOPORTES.search(frase):
            limpia = re.sub(r"\s+", " ", frase).strip()
            if limpia and limpia not in hallazgos:
                hallazgos.append(limpia[:300])
    return hallazgos


def _normal(palabra: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", palabra.upper()) if unicodedata.category(c) != "Mn"
    )


# Los verbos con que se afirma lo que dice un documento: los de arriba y los
# del freno de hechos clínicos (`glosa_service._PAT_AFIRMACION_CLINICA`).
_VERBO_EN_LO_COPIADO = re.compile(
    rf"\b{_VERBO_AFIRMA}|\b(?:detallan?|reportan?|indican?)\b", re.IGNORECASE
)
_NEGACION = frozenset({"NO", "SIN", "NI"})
# Lo copiado tiene que llegar hasta donde termina la frase o el inciso: «LA
# EPICRISIS REGISTRA EGRESO EL DÍA 5» copia el comienzo de la glosa («…EL DÍA 3»)
# y le cambia el dato (revisión del 08-10).
# 13-10-2026 (batería 9c39ebc3, SOP-5): también cierra el molde de Groq, «LA
# AFIRMACIÓN DE LA AUDITORÍA DE QUE [lo copiado] NO SE AJUSTA…». El N19-2 de la
# batería anterior quedó NO LISTO («afirma lo que dice un documento») por «LA
# EPICRISIS REGISTRA EGRESO AL TERCER DÍA», que eran las palabras de la glosa.
_CIERRA_LA_FRASE = re.compile(
    r"\s*(?:$|[.,;:)»\"”\]]|(?:Y|E|O|U|NI)\b|NO\s+SE\s+AJUSTA\b)", re.IGNORECASE
)


def _sin_lo_que_dice_la_glosa(frase: str, glosa: str, minimo: int = 4) -> str:
    """La frase con las afirmaciones copiadas de la glosa en blanco.

    08-10-2026 (batería 55f35501, N23-3). El escrito decía «LA ENTIDAD RECLAMA
    (1) AUSENCIA DE EPICRISIS… (3) NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA», y la
    revisión lo marcaba como si el hospital afirmara lo que dice la epicrisis.
    Son las palabras de la entidad, copiadas de su glosa: repetirlas no es
    certificar el contenido de un documento.

    Solo se tapa un pedazo de `minimo` palabras seguidas o más que esté en la
    glosa Y traiga el verbo de la afirmación. El nombre del documento solo no se
    tapa: la glosa casi siempre lo nombra, y «LA EPICRISIS DE LA ESTANCIA
    REGISTRA QUE…» es una afirmación del hospital aunque «EPICRISIS DE LA
    ESTANCIA» venga de la glosa (revisión del 08-10). Tampoco se tapa si en la
    glosa iba negado y el escrito le quitó el «NO», ni si lo copiado no llega
    hasta el final de la frase o del inciso (el dato de después es del escrito).
    """
    if not frase or not glosa:
        return frase
    palabras = list(re.finditer(r"\w+", frase))
    if len(palabras) < minimo:
        return frase
    normales = [_normal(m.group()) for m in palabras]
    de_la_glosa = [_normal(w) for w in re.findall(r"\w+", glosa)]
    en_la_glosa = " " + " ".join(de_la_glosa) + " "

    def _copiado(i: int, j: int) -> bool:
        trozo = " " + " ".join(normales[i:j]) + " "
        pos = en_la_glosa.find(trozo)
        while pos != -1:
            k = en_la_glosa[:pos].count(" ")  # palabras de la glosa antes del pedazo
            # La negación puede ir hasta cuatro palabras antes («NO SE HA
            # DOCUMENTADO», «NO SE ENCUENTRA REGISTRADO»): si la glosa la trae,
            # el escrito también, en el mismo sitio.
            if all(
                de_la_glosa[k - d] not in _NEGACION
                or (i - d >= 0 and normales[i - d] == de_la_glosa[k - d])
                for d in (1, 2, 3, 4)
                if k - d >= 0
            ):
                return True
            pos = en_la_glosa.find(trozo, pos + 1)
        return False

    tapar: list[tuple[int, int]] = []
    i = 0
    while i <= len(palabras) - minimo:
        fin = 0
        for j in range(len(palabras), i + minimo - 1, -1):
            if _copiado(i, j):
                fin = j
                break
        inicio_c, final_c = palabras[i].start(), palabras[fin - 1].end() if fin else 0
        if (
            fin
            and _VERBO_EN_LO_COPIADO.search(frase[inicio_c:final_c])
            and _CIERRA_LA_FRASE.match(frase[final_c:])
        ):
            tapar.append((inicio_c, final_c))
            i = fin
        else:
            i += 1
    for inicio, final in reversed(tapar):
        frase = frase[:inicio] + " " * (final - inicio) + frase[final:]
    return frase


def afirmaciones_documentales_sin_respaldo(dictamen: str, evidencia: str) -> list[str]:
    """Frases del dictamen que afirman lo que dice un documento no leído.

    Devuelve la frase completa (recortada) de cada afirmación, para que el
    auditor vea en pantalla exactamente qué se está diciendo de más. Lista
    vacía cuando sí se leyó expediente: ahí esta verificación se abstiene.
    """
    if not dictamen or se_leyo_expediente(evidencia):
        return []
    hallazgos: list[str] = []
    for frase in re.split(r"(?<=[.;])\s+", dictamen):
        if _AFIRMACION_DOCUMENTAL.search(_sin_lo_que_dice_la_glosa(frase, evidencia)):
            limpia = re.sub(r"\s+", " ", frase).strip()
            if limpia and limpia not in hallazgos:
                hallazgos.append(limpia[:300])
    return hallazgos


# ─────────────────────────────────────────────────────────────────────────
#  LO QUE EL ESCRITO DICE QUE CONSTA EN UN DOCUMENTO QUE LA IA NO RECIBIÓ
#  28-09-2026 — decisión de Yesid, después de la sexta corrida de la
#  HUS0000538275. Solo avisa: no borra nada.
#
#  La regla de arriba se abstiene cuando se leyó expediente. Pero «se leyó
#  expediente» no quiere decir «se leyó ESE documento»: el lector le pasa a
#  la IA a lo sumo 5 soportes, y en una glosa simple el prompt corta en
#  12.000 caracteres. El AU0601 (GL-4651) decía «LA AUTORIZACIÓN EMITIDA POR
#  EL SISTEMA DEL CONTRATANTE INCLUYE EXPRESAMENTE EL DRENAJE», y en el
#  expediente no hay ninguna autorización.
#
#  Qué recibió la IA se sabe exacto: el encabezado de cada soporte va dentro
#  del prompt («═══ SOPORTE AUTO (EPI): EPI_….pdf ═══», «═══ DOCUMENTO: … ═══»),
#  y lo que el tope cortó no aparece.
# ─────────────────────────────────────────────────────────────────────────

# Las partes de la historia clínica: si la IA leyó cualquiera, leyó historia
# clínica (el propio banco HUS lo dice en la plantilla SO-G05, y el servidor
# rotula el HEV como «historia clínica / epicrisis»).
_PARTES_DE_LA_HC = frozenset(
    {
        "historia_clinica",
        "epicrisis",
        "hoja_atencion_urgencias",
        "hoja_administracion_medicamentos",
        "descripcion_quirurgica",
        "registro_anestesia",
        "otros_procedimientos",
    }
)

# (cómo se le nombra al auditor, cómo se nombra en el escrito, cómo se nombra
# cuando es el SUJETO de la frase, qué soportes lo contienen).
#
# Revisión del 28-09: la primera versión avisaba en 12 de 15 frases típicas.
# La «autorización» como sujeto solo cuenta en su forma de documento
# («LA AUTORIZACIÓN N°…», «…EMITIDA…», «…INCLUYE…»), no como figura legal
# («autorización por silencio administrativo») ni como trámite. En el HUS la
# autorización viaja dentro de los PDF OPF y PDE (ver
# tools/auditar_devoluciones_eps.py), así que esos también cuentan.
_AUTORIZACION = r"autorizaci[óo]n(?:es)?"
_AUTORIZACION_COMO_DOCUMENTO = (
    _AUTORIZACION + r"(?=\s+(?:n[°º.]|no\.|n[úu]mero|emitida|expedida|otorgada|aprobada"
    r"|de\s+servicios|inclu(?:ye|yen)|registra|consigna|contiene|describe))"
)
_NOTAS = (
    r"registros?\s+de\s+enfermer[íi]a|notas?\s+m[ée]dicas?|notas?\s+de\s+evoluci[óo]n"
    r"|evoluci[óo]n\s+m[ée]dica|f[óo]rmulas?\s+m[ée]dicas?"
)
_DOCUMENTOS_NOMBRABLES: tuple[tuple[str, str, str, frozenset[str]], ...] = (
    (
        "la historia clínica",
        r"historias?\s+cl[íi]nicas?",
        r"historias?\s+cl[íi]nicas?",
        _PARTES_DE_LA_HC,
    ),
    ("la epicrisis", r"epicrisis", r"epicrisis", frozenset({"epicrisis", "historia_clinica"})),
    (
        "la hoja de atención de urgencias",
        r"hojas?\s+de\s+atenci[óo]n",
        r"hojas?\s+de\s+atenci[óo]n",
        frozenset({"hoja_atencion_urgencias", "historia_clinica"}),
    ),
    (
        "la descripción quirúrgica",
        r"descripci[óo]n(?:es)?\s+quir[úu]rgicas?",
        r"descripci[óo]n(?:es)?\s+quir[úu]rgicas?",
        frozenset({"descripcion_quirurgica", "historia_clinica"}),
    ),
    (
        "la hoja de administración de medicamentos",
        r"hojas?\s+de\s+administraci[óo]n",
        r"hojas?\s+de\s+administraci[óo]n",
        frozenset({"hoja_administracion_medicamentos", "historia_clinica"}),
    ),
    (
        "la autorización",
        _AUTORIZACION,
        _AUTORIZACION_COMO_DOCUMENTO,
        frozenset({"autorizacion", "otros_procedimientos", "pde"}),
    ),
    ("las notas de la historia clínica", _NOTAS, _NOTAS, _PARTES_DE_LA_HC),
    (
        "el récord anestésico",
        r"r[ée]cord\s+anest[ée]sico|registro\s+de\s+anestesia",
        r"r[ée]cord\s+anest[ée]sico|registro\s+de\s+anestesia",
        frozenset({"registro_anestesia", "historia_clinica", "descripcion_quirurgica"}),
    ),
)

_CLASE_POR_PREFIJO = {
    "HEV": "historia_clinica",
    "EPI": "epicrisis",
    "HAU": "hoja_atencion_urgencias",
    "HAM": "hoja_administracion_medicamentos",
    "DQX": "descripcion_quirurgica",
    "RAN": "registro_anestesia",
    "AUT": "autorizacion",
    "FEV": "factura",
    "FVS": "factura",
    "CRC": "comprobante",
    "OPF": "otros_procedimientos",
    "PDE": "pde",
    "PDX": "pdx",
    "RIPS": "rips",
    "CUV": "cuv",
}
# Un PDF que el auditor sube a mano puede llamarse de cualquier forma.
_CLASE_POR_PALABRA = (
    (r"EPICRISIS", "epicrisis"),
    (r"HISTORIA|\bHC\b", "historia_clinica"),
    (r"QUIR[UÚ]RGIC", "descripcion_quirurgica"),
    (r"MEDICAMENT", "hoja_administracion_medicamentos"),
    (r"URGENCIA", "hoja_atencion_urgencias"),
    (r"AUTORIZ", "autorizacion"),
    (r"ANESTES", "registro_anestesia"),
    (r"FACTURA", "factura"),
)
_ENCABEZADO_DE_SOPORTE = re.compile(
    r"═+\s*(SOPORTE AUTO\s*\([^)]*\)|DOCUMENTO)\s*:\s*([^═\n]+?)\s*═+", re.IGNORECASE
)
_BLOQUE_FORENSE = re.compile(
    r"═+\s*EVIDENCIA FORENSE.*?(?:═+\s*FIN EVIDENCIA FORENSE\s*═+|$)", re.IGNORECASE | re.DOTALL
)


def _clase_del_soporte(nombre: str) -> str | None:
    n = (nombre or "").upper()
    prefijo = re.split(r"[_\s.\-]", n, maxsplit=1)[0]
    if prefijo in _CLASE_POR_PREFIJO:
        return _CLASE_POR_PREFIJO[prefijo]
    for patron, clase in _CLASE_POR_PALABRA:
        if re.search(patron, n):
            return clase
    return None


def documentos_a_la_vista(prompt: str) -> set[str] | None:
    """Las clases de soporte que de verdad le llegaron a la IA en `prompt`.

    None cuando no se puede saber, y entonces no se opina (revisión del
    28-09):
    - hay mapa del auditor forense: nombra los documentos por su tipo y la IA
      pudo saber de ellos por ahí, aunque el tope cortara su texto;
    - hay PDF subidos a mano: pueden ir enteros a la IA (vía multimodal) y su
      nombre no dice qué traen («FACTURA … CON SOPORTES.pdf»).
    Un soporte cuyo texto el tope dejó en casi nada no cuenta como leído.
    """
    if not prompt:
        return set()
    if _BLOQUE_FORENSE.search(prompt):
        return None
    clases: set[str] = set()
    for m in _ENCABEZADO_DE_SOPORTE.finditer(prompt):
        tipo, nombre = m.group(1), m.group(2)
        if tipo.upper().startswith("DOCUMENTO"):
            return None
        cuerpo = prompt[m.end() :].split("═══", 1)[0]
        if len(re.sub(r"\s+", "", cuerpo)) < _CUERPO_MINIMO:
            continue
        clase = _clase_del_soporte(nombre)
        if clase:
            clases.add(clase)
    return clases


# Menos que esto, del documento solo llegó el encabezado.
_CUERPO_MINIMO = 200

# Verbos con que el escrito AFIRMA lo que dice un documento. Más estrictos
# que `_VERBO_AFIRMA`: «REGISTRO», «DOCUMENTO» y «EVIDENCIA» son sustantivos
# (revisión del 28-09), así que el pasado va con tilde y «evidencia» solo en
# «SE EVIDENCIA».
_VERBO_ESTRICTO = (
    r"(?:acredit(?:a|an|ó|aron)|document(?:a|an|ó|aron)|registr(?:a|an|ó|aron)"
    r"|consign(?:a|an|ó|aron)|certific(?:a|an|ó|aron)|evidenci(?:an|ó|aron)"
    r"|describ(?:e|en|ió)|demuestra[n]?|reflej(?:a|an)|const(?:a|an|ó)"
    r"|da\s+cuenta|dan\s+cuenta|deja\s+constancia|contien(?:e|en)|inclu(?:ye|yen)"
    r"|(?:consignad|registrad|documentad|descrit|acreditad|anotad)(?:o|a|os|as)"
    r"|se\s+(?:evidencia|observa|consigna|describe|registra|acredita))\b"
)
# No afirman lo que dice un documento: la frase que dice que algo NO está o
# no se probó («LA ENTIDAD NO DEMUESTRA…»), y la definición legal del
# documento («LA HISTORIA CLÍNICA, EN LA CUAL SE REGISTRAN…, ES UN DOCUMENTO
# PRIVADO»), que no habla de este paciente.
_NO_AFIRMA = re.compile(
    r"\bno\s+(?:se\s+)?(?:encontr|exist|evidenci|aport|obr|const|alleg|anex|adjunt|demostr"
    r"|demuestr|acredit|hay|trae|tiene|estuv)|\bsin\s+(?:la|el|que)\b|\bausencia\b"
    r"|\bfalta\s+de\b|\b(?:es|son)\s+(?:un|una|el|la)\s+documento\b"
    r"|\ben\s+(?:la|el)\s+cual(?:es)?\s+se\b",
    re.IGNORECASE,
)

# El punto de una abreviatura no cierra la frase: «PÁG. 2», «N°. 123»,
# «ART. 57», «DR. PÉREZ». Se le quita antes de cortar y de buscar; si no, la
# forma que pide la regla ④ («SEGÚN LA EPICRISIS, PÁG. 1, …») quedaba partida
# (revisión del 28-09).
_PUNTO_DE_ABREVIATURA = re.compile(
    r"\b(P[ÁA]GS?|N[°º]|NO|ART|FLS?|FOL)\.(?=\s*\d)|\b(DRA?)\.(?=\s*[A-ZÁÉÍÓÚÑ])",
    re.IGNORECASE,
)


def _frases(texto: str) -> list[str]:
    sin_abreviaturas = _PUNTO_DE_ABREVIATURA.sub(lambda m: m.group(1) or m.group(2), texto)
    return re.split(r"(?<=[.;])\s+", sin_abreviaturas)


def _afirma_sobre(documento: str, como_sujeto: str) -> re.Pattern:
    otro = "|".join(f"(?:{d[1]})" for d in _DOCUMENTOS_NOMBRABLES)
    # El verbo no es del documento si lleva su propio lugar: «LA AUTORIZACIÓN…
    # TAL COMO CONSTA EN LA HOJA DE URGENCIAS» habla de la hoja.
    verbo_propio = (
        rf"{_NO_TRAS_ARTICULO}{_VERBO_ESTRICTO}"
        rf"(?!\s+(?:en|de)\s+(?:la|el|las|los)\s+(?:{otro}|factura|orden|formato|plataforma))"
    )
    return re.compile(
        rf"(?:(?:{como_sujeto})[^.;]{{0,60}}?\s{verbo_propio}"
        rf"|{_NO_TRAS_ARTICULO}{_VERBO_ESTRICTO}\s[^.;]{{0,60}}?"
        rf"\b(?:en|de)\s+(?:la|el|las|los)\s+(?:{documento})"
        rf"|\b(?:seg[úu]n|de\s+acuerdo\s+con)\s+(?:la|el|las|los)\s+(?:{documento}))",
        re.IGNORECASE,
    )


_AFIRMA_SOBRE = tuple(
    (quien, _afirma_sobre(documento, como_sujeto), contenido)
    for quien, documento, como_sujeto, contenido in _DOCUMENTOS_NOMBRABLES
)


def afirmaciones_de_documentos_no_recibidos(
    dictamen: str, recibidos: set[str] | None
) -> list[tuple[str, str]]:
    """(documento, frase) de lo que el escrito afirma de un documento que no
    le llegó a la IA.

    Con `recibidos` vacío o None no opina: sin soportes a la vista ya responde
    `afirmaciones_documentales_sin_respaldo`, y sin saber qué se leyó no se
    puede decir que algo no se leyó.
    """
    if not dictamen or not recibidos:
        return []
    hallazgos: list[tuple[str, str]] = []
    for frase in _frases(dictamen):
        if _NO_AFIRMA.search(frase):
            continue
        for quien, patron, contenido in _AFIRMA_SOBRE:
            if contenido & recibidos or not patron.search(frase):
                continue
            limpia = re.sub(r"\s+", " ", frase).strip()[:300]
            if limpia and (quien, limpia) not in hallazgos:
                hallazgos.append((quien, limpia))
    return hallazgos
