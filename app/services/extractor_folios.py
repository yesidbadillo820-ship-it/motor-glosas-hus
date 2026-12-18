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
import functools
import re
import unicodedata
from collections import Counter


# Un folio o una página escritos en el documento. 18-12-2026 (primer lote real del
# agente, HUS0000568218): también con dos puntos, «N°», «Nº», «Nro.», «#» o «Fol.»
# antes del número («Folio: 369», «FOLIO N° 362»), como los imprime una historia
# clínica. Antes solo se reconocían «FOLIO 369» y «FOLIO NO. 369», mientras que
# el escrito sí se revisaba con «N°»: el folio que la historia trae así salía
# como inventado. El número va entero: de «126232» no se toma «1262».
_PATRON_FOLIO = re.compile(
    r"(?:folio|fol\.|fl\.?|hoja|página|pagina|pág\.?|pag\.?)\s*"
    r"(?:(?:n[oº°]?|nro|n[uú]m(?:ero)?)\.?\s*)?[:#]?\s*(\d{1,6})(?!\d)",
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
            continue  # adorno: una fecha que no existe no se toma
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
    r"(\d+(?:\s*(?:,|y|a|al|-|–|—|hasta)\s*\d+)*)",
    re.IGNORECASE,
)

# Una fecha o una hora no es un folio. 18-12-2026 (primer lote real del agente,
# HUS0000571992): el prompt le pide a la IA el documento, la página y la fecha de
# cada dato, y la IA escribe «(DQX_….PDF, PÁG. 1, 9/09/2026)». La lista de folios
# seguía después de la coma y tomaba el 9 del día como el folio 9; como la página 9
# no estaba en lo leído, el escrito salía con «FOLIO INVENTADO», el quality gate lo
# hacía reescribir y quedaba NO LISTO por un folio que nunca citó. Antes de buscar
# los folios, las fechas y las horas se cambian por una palabra.
_FECHA_U_HORA = re.compile(
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"
    r"|\b\d{1,2}[-.]\d{1,2}[-.]\d{4}\b"
    r"|\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b"
    r"|\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto"
    r"|septiembre|setiembre|octubre|noviembre|diciembre)\b",
    re.IGNORECASE,
)


def _numeros_de(bruto: str) -> list[int]:
    """Los números escritos dentro de una lista/rango de folios, cada uno entero:
    «FOLIO 126232» cita el 126232, no el 1262 (18-12-2026)."""
    return [int(n) for n in re.findall(r"\d+", bruto or "") if int(n) >= 1]


def folios_citados(texto: str) -> list[int]:
    """Folios que un texto AFIRMA, en orden y sin repetir.

    Se usa sobre el dictamen: es lo que el hospital le está diciendo a la EPS
    que revise. Las fechas y las horas no cuentan («PÁG. 1, 9/09/2026» cita la
    página 1, no el folio 9).
    """
    if not texto:
        return []
    vistos: list[int] = []
    for bruto in _PATRON_FOLIO_CITADO.findall(_FECHA_U_HORA.sub(" (fecha) ", texto)):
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
    return {int(m) for m in _PATRON_FOLIO.findall(texto) if int(m) >= 1}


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
    # 13-10-2026 (batería 9c39ebc3, SOP-4): «…QUE ATESTIGUAN LA ESTANCIA».
    r"|atestigu(?:a|an|ó)"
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

# ── La definición de la historia clínica no es una lectura (11-11-2026) ──
# Batería masiva, tanda 2 (M113, M130 y M153, tres de los cuatro escritos de
# Claude): quedaron NO LISTO por la definición del art. 1 de la Res. 1995 de 1999
# dicha con otras palabras:
# - «LA HISTORIA CLÍNICA ES EL DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA
#   EN EL QUE SE REGISTRAN LOS ACTOS MÉDICOS Y PROCEDIMIENTOS EJECUTADOS…» (M113);
# - «…RECONOCE LA HISTORIA CLÍNICA COMO DOCUMENTO PRIVADO Y OBLIGATORIO DONDE SE
#   REGISTRAN LOS ACTOS MÉDICOS DEL EQUIPO DE SALUD» (M130);
# - «…ES EL DOCUMENTO QUE REGISTRA CRONOLÓGICAMENTE LOS ACTOS Y PROCEDIMIENTOS
#   EJECUTADOS» (M153).
# Dice qué es ese documento, no qué dice el de este paciente. `glosa_service` ya
# apartaba la definición copiada palabra por palabra (30-09-2026); el revisor de
# citas, ninguna. Aquí se aparta la misma idea con otra redacción, y solo ella:
# la oración de relativo que cuelga de la palabra DOCUMENTO («…DOCUMENTO … EN EL
# QUE SE REGISTRAN…») cuando lo registrado es lo que nombra la norma, en general
# (las condiciones de salud, los actos, los procedimientos ejecutados). Se tapa
# con espacios, sin correr las letras, y lo de detrás se sigue mirando: «…LOS
# ACTOS MÉDICOS, Y EN ELLA CONSTA QUE EL PACIENTE…» sigue contando, igual que «LA
# HISTORIA CLÍNICA REGISTRA EL DOLOR ABDOMINAL». No reescribe nada.
_DEFINICION_DE_LA_HISTORIA = re.compile(
    r"(?P<antes>\bDOCUMENTO\b[^.;]{0,80}?)"
    r"\b(?:EN\s+(?:EL|LA)\s+(?:QUE|CUAL)|DONDE|QUE)\s+(?:SE\s+)?REGISTRAN?\s+"
    r"(?:CRONOL[ÓO]GICAMENTE\s+)?"
    r"(?:LAS\s+CONDICIONES\s+DE\s+SALUD|LOS\s+ACTOS"
    r"|(?:LOS\s+)?(?:DEM[ÁA]S\s+)?PROCEDIMIENTOS\s+EJECUTADOS)\b",
    re.IGNORECASE,
)


def sin_la_definicion_de_la_historia(texto: str) -> str:
    """El texto, con la definición legal de la historia clínica tapada con
    espacios (ver arriba). Lo usan el revisor de citas y el freno de
    `glosa_service`, para que los dos vean lo mismo."""

    def _tapar(m: "re.Match[str]") -> str:
        return m.group("antes") + " " * (len(m.group(0)) - len(m.group("antes")))

    return _DEFINICION_DE_LA_HISTORIA.sub(_tapar, texto or "")


# «LA HISTORIA CLÍNICA ACREDITA…»  y  «…CONSTA EN LA HISTORIA CLÍNICA»
_AFIRMACION_DOCUMENTAL = re.compile(
    rf"(?:{_DOC_CLINICO}[^.;]{{0,60}}?\s{_NO_TRAS_ARTICULO}{_VERBO_AFIRMA}"
    rf"|{_NO_TRAS_ARTICULO}{_VERBO_AFIRMA}\s[^.;]{{0,60}}?"
    # «… SOPORTADA POR LA HISTORIA CLÍNICA» (05-10-2026, batería: B32-1, sin un
    # solo soporte). Solo veía «en/de la historia».
    rf"\b(?:en|de|por)\s+(?:la|el|las|los)\s+{_DOC_CLINICO})",
    re.IGNORECASE,
)

# ─────────────────────────────────────────────────────────────────────────
#  LO QUE DICE EL RIPS — 13-10-2026 (batería 9c39ebc3, N14). Decisión de Yesid
#  del 13-10, respuesta 2: «Sí, también el RIPS».
#
#  Sin un solo soporte a la vista, N14-1 dijo «EL RIPS PRESENTADO CUMPLE CON LA
#  ESTRUCTURA… Y EL CAMPO DE FINALIDAD CORRESPONDE AL SERVICIO DE CONSULTA DE
#  CONTROL», y N14-2 «EL CAMPO DE FINALIDAD REFLEJA CORRECTAMENTE…». Nadie abrió
#  ese RIPS. Lo que el escrito afirma del RIPS (estructura, campos, finalidad)
#  sin haberlo leído queda NO LISTO, igual que con la historia clínica.
#
#  Va aparte de `_DOC_CLINICO` y es más estrecho: «CORRESPONDE» es verbo de
#  todos los días, y en N14-3 («…LOS CAMPOS DE RIPS, DADO QUE EL PROCEDIMIENTO…
#  CORRESPONDE») lo que corresponde es el procedimiento. Entre el RIPS y su verbo
#  no puede haber coma ni otra oración. No cuenta lo negado («EL RIPS NO CUMPLE…»,
#  que es lo que dice la entidad), lo que dice la norma («LA RESOLUCIÓN…
#  ESTABLECE QUE EL RIPS CONTIENE…»), lo que se le pide a la entidad que precise
#  («CUÁL DE LOS CAMPOS DEL RIPS CONTIENE EL ERROR») ni el ofrecimiento («EL
#  HOSPITAL PONE A DISPOSICIÓN EL RIPS…», aprobado el 30-09).
# ─────────────────────────────────────────────────────────────────────────

_EL_ARCHIVO_RIPS = r"(?:(?:archivos?|registros?)\s+(?:del?\s+)?)?rips\b"
_CAMPO_DEL_RIPS = (
    r"(?:finalidad|causa\s+externa|diagn[óo]stico(?:\s+(?:principal|relacionado))?"
    r"|tipo\s+de\s+diagn[óo]stico|modalidad|grupo\s+de\s+servicios?|v[íi]a\s+de\s+ingreso"
    r"|tipo\s+de\s+usuario|c[óo]digo\s+de\s+(?:la\s+)?(?:consulta|procedimiento|servicio))\b"
)
# El RIPS, sus campos o su estructura como SUJETO de la frase.
_EL_RIPS_COMO_SUJETO = (
    rf"(?:\b(?:el|los|este|estos|dicho|dichos|su|sus)\s+{_EL_ARCHIVO_RIPS}"
    r"|\bregistros?\s+individual(?:es)?\s+de\s+prestaci[óo]n\s+de\s+servicios"
    r"(?:\s+de\s+salud)?(?:\s*\(\s*rips\s*\))?"
    rf"|\b(?:el|los)\s+campos?\s+(?:(?:del?\s+)?(?:los\s+)?rips\b|(?:del?\s+)?{_CAMPO_DEL_RIPS}"
    r"(?:\s+del?\s+(?:los\s+)?rips\b)?)"
    r"|\bla\s+estructura\s+del?\s+(?:los\s+)?rips\b"
    r"|\bla\s+(?:finalidad|causa\s+externa)\b"
    r"(?:\s+(?:registrad|reportad|consignad|informad)[oa]\s+en\s+(?:el|los)\s+rips\b)?"
    r"|\b(?:el|la|los|las)(?:\s+[\wáéíóúñ]+){1,3}\s+(?:registrad|reportad|consignad|informad)[oa]s?"
    rf"\s+en\s+(?:el|los)\s+{_EL_ARCHIVO_RIPS})"
)
# Los verbos con que se dice qué trae el RIPS o cómo está. Solo formas conjugadas
# (el infinitivo es lo que la norma pide: «DEBE CUMPLIR»), y el pasado con tilde:
# «REGISTRO», «REPORTE» y «DOCUMENTO» son sustantivos.
# 14-10-2026 (batería b5dd0fd1, H01): «EL RIPS PRESENTA LA ESTRUCTURA ESTABLECIDA»
# (N14-3). Solo «presenta(n)» sin «SE» delante: «EL RIPS SE PRESENTÓ CON LA
# CUENTA» habla de la radicación, no de lo que trae. Revisión en contra (R-06):
# tampoco «PRESENTA UN ERROR / INCONSISTENCIAS / DIFERENCIAS»: así describe la
# entidad lo que objeta, y el escrito que lo repite no afirma lo que trae el RIPS.
_VERBO_DEL_RIPS = (
    r"(?:cumpl(?:e|en|i[óo])|correspond(?:e|en|i[óo])|coincid(?:e|en|i[óo])|concuerd(?:a|an)"
    r"|(?<!\bse\s)present(?:a|an)(?!\s+(?:(?:un|una|unos|unas|alg[úu]n|alguna|algunos|algunas"
    r"|varios|varias|el|la|los|las)\s+)?(?:errore?s?|inconsistencias?|diferencias?|fallas?"
    r"|defectos?|novedad(?:es)?|glosas?|observaci[óo]n(?:es)?|incongruencias?)\b)"
    r"|reflej(?:a|an|ó)|contien(?:e|en)|inclu(?:ye|yen|y[óo])|registr(?:a|an|ó)"
    r"|consign(?:a|an|ó)|report(?:a|an|ó)|acredit(?:a|an|ó)|certific(?:a|an|ó)"
    r"|demuestra[n]?|demostr[óo]|document(?:a|an|ó)|describ(?:e|en|i[óo])|indic(?:a|an|ó)"
    r"|se[ñn]al(?:a|an|ó)|atestigu(?:a|an|ó)|evidenci(?:an|ó)|se\s+evidencia"
    r"|dan?\s+cuenta|dejan?\s+constancia|se\s+ajustan?"
    r"|(?:est[áa]n?|se\s+encuentran?)\s+(?:correcta|debida|adecuada)mente"
    r"|(?:es|son)\s+(?:consistentes?|coherentes?|congruentes?|correct[oa]s?))\b"
)
# Lo que el RIPS y otro documento «atestiguan»: el verbo va en plural.
_VERBO_DEL_RIPS_EN_PLURAL = (
    r"(?:cumplen|corresponden|coinciden|concuerdan|reflejan|contienen|incluyen|registran"
    r"|consignan|reportan|acreditan|certifican|demuestran|documentan|describen|indican"
    r"|se[ñn]alan|atestiguan|evidencian|dan\s+cuenta|dejan\s+constancia|se\s+ajustan)\b"
)
# Entre el sujeto y el verbo, hasta cinco palabras de la misma oración: sin
# signos y sin palabras que abren otra («QUE», «DADO», «Y»…) ni el «NO» de la
# negación. Tampoco «ES» o «CONSTITUYE»: en «EL RIPS ES EL SOPORTE QUE ACREDITA
# LA ATENCIÓN» lo que acredita es el soporte en general, no lo que trae este RIPS.
_PALABRA_DE_LA_MISMA_ORACION = (
    r"\s+(?!(?:que|dado|ya|pues|porque|puesto|y|e|o|u|ni|no|sin|pero|sino|cual|cuales"
    r"|donde|mientras|aunque|si|es|son|fue|fueron|ser[áa]n?|constituyen?)\b)"
    r"[^\s,;:.()«»\"“”<>]+"
)
_HUECO_DE_LA_MISMA_ORACION = rf"(?:{_PALABRA_DE_LA_MISMA_ORACION}){{0,5}}?"
# 13-10-2026 (revisión en contra de la batería 9c39ebc3, R1-01). El ANCLAJE
# PROBATORIO del system prompt ofrecía la frase «LOS RIPS RADICADOS CONFORME A LA
# NORMA VIGENTE AL MOMENTO DE LA PRESTACIÓN (RES. 948/2026…) CON CUV EXPEDIDO POR
# ADRES CONSIGNAN…», y el hueco de cinco palabras sin signos no la alcanzaba: con
# la historia clínica leída y el RIPS no, ese escrito salía LISTO. Entre el sujeto
# y el verbo caben también esos complementos: «CONFORME A…» (hasta diez palabras
# de la misma oración), un paréntesis y «CON (EL) CUV…».
_COMPLEMENTO_DEL_RIPS = (
    rf"(?:\s+conforme\s+al?(?:{_PALABRA_DE_LA_MISMA_ORACION}){{1,10}}?"
    r"|\s*\([^()]{1,200}\)"
    r"|\s+con\s+(?:el\s+)?(?:cuv|c[óo]digo\s+[úu]nico\s+de\s+validaci[óo]n)\b"
    rf"(?:\s*\(\s*cuv\s*\))?(?:{_PALABRA_DE_LA_MISMA_ORACION}){{0,4}}?)"
)
# 14-10-2026 (batería b5dd0fd1, H01): «EL RIPS CORRESPONDIENTE A LA ATENCIÓN ESTÁ
# DISPONIBLE Y CUMPLE CON LA ESTRUCTURA REQUERIDA» (N14-1). La «Y» abre otra
# oración en el hueco de cinco palabras, y «ESTÁ DISPONIBLE» no es lo que trae el
# RIPS. Justo antes del verbo, y fuera de las cinco palabras, cabe «ESTÁ (o SE
# ENCUENTRA) <una palabra> Y». No entra «ESTÁ DISPONIBLE PARA QUE…» ni «ESTÁ A
# DISPOSICIÓN Y SE OFRECE» (lo que sigue no es un verbo de lo que trae).
_ESTA_DISPONIBLE_Y = (
    r"(?:\s+(?:est[áa]n?|se\s+encuentran?)\s+(?!(?:a|para|en|de|que)\b)[^\s,;:.()«»\"“”<>]+"
    r"\s+(?:y|e))?"
)
_AFIRMACION_DEL_RIPS = re.compile(
    rf"{_EL_RIPS_COMO_SUJETO}{_HUECO_DE_LA_MISMA_ORACION}"
    rf"(?:{_COMPLEMENTO_DEL_RIPS}{_HUECO_DE_LA_MISMA_ORACION}){{0,3}}"
    rf"{_ESTA_DISPONIBLE_Y}(?:\s+que)?\s+{_VERBO_DEL_RIPS}"
    # «EL RIPS Y LA FACTURA ELECTRÓNICA QUE ATESTIGUAN LA ESTANCIA» (N23-3).
    rf"|{_EL_RIPS_COMO_SUJETO}\s*(?:,|\by\b)\s*(?:el|la|los|las)(?:\s+[^\s,;:.]+){{1,3}}?"
    rf"\s+que\s+{_VERBO_DEL_RIPS_EN_PLURAL}"
    # «TAL COMO CONSTA EN EL RIPS», «EN EL RIPS SE REGISTRA…», «SEGÚN EL RIPS…».
    r"|\b(?:const(?:a|an)|figuran?|aparecen?|se\s+(?:registra|reporta|consigna)n?)\s+en\s+"
    rf"(?:el|los)\s+{_EL_ARCHIVO_RIPS}"
    rf"|\ben\s+(?:el|los)\s+{_EL_ARCHIVO_RIPS}\s+(?:se\s+(?:registra|reporta|consigna)n?"
    r"|const(?:a|an)|figuran?|aparecen?)\b"
    rf"|\b(?:seg[úu]n|de\s+acuerdo\s+con|conforme\s+a)\s+(?:el|los)\s+{_EL_ARCHIVO_RIPS}"
    rf"|\bconforme\s+al\s+{_EL_ARCHIVO_RIPS}",
    re.IGNORECASE,
)
# Lo que va justo antes y dice que no es el hospital afirmando lo que trae este
# RIPS: la norma («ESTABLECE QUE…»), la entidad («LA EPS ALEGA QUE…»), una
# condición o una pregunta («SI…», «CUÁL DE…»), un pedido a la entidad («…QUE
# PRECISE…», «INDICAR…») o la invitación a verificarlo («…PARA QUE VERIFIQUE QUE…»).
# Y la negación pegada («NO CONSTA EN EL RIPS»), y la preposición que dice que el
# RIPS no es el sujeto («LAS INCONSISTENCIAS EN EL RIPS CORRESPONDEN…», «LA NORMA
# DE LOS RIPS INCLUYE…»).
_LA_NORMA_O_LA_ENTIDAD_ANTES = re.compile(
    r"(?:\b(?:establec|dispon|exig|prev|orden|requier|determin|regul|consagr|defin)\w*\s+que\s*$"
    r"|\b(?:entidad|eps|auditor\w*|aseguradora|pagador|glosa)\b[^,;.]*\b"
    r"(?:aleg|afirm|sostien|argument|manifiest|aduc|reclam|objet|glos|plante|pretend|se[ñn]al"
    r"|indic|consider)\w*\s+(?:de\s+)?que\s*$"
    # 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-06): la objeción
    # repetida con su porqué, «LA ENTIDAD OBJETA PORQUE EL RIPS PRESENTA UNA
    # FINALIDAD…», «LA GLOSA SE FUNDA EN QUE EL RIPS…» (MG-03: lo que repite la
    # glosa no cuenta).
    r"|\b(?:entidad|eps|auditor\w*|aseguradora|pagador|glosa)\b[^,;.]*\b"
    r"(?:objet|glos|aleg|argument|aduc|devuelv|descuent|se\s+fund|se\s+bas|se\s+sustent)\w*"
    r"(?:\s+(?!(?:hospital|hus|pero|sin|no)\b)[^\s,;.]+){0,4}?\s*,?\s*"
    r"(?:(?:en\s+)?que|porque|ya\s+que|dado\s+que|puesto\s+que)\s*$"
    r"|\b(?:si|cu[áa]l(?:es)?\s+de|qué)\s*$"
    r"|\b(?:indicar|precisar|especificar|se[ñn]alar|identificar|determinar|demostrar|probar"
    r"|acreditar|verificar|comprobar|constatar|revisar|validar|indique|precise|especifique"
    r"|se[ñn]ale|identifique|demuestre|pruebe|acredite|verifique|compruebe|constate|revise"
    r"|valide)\b[^,;.]*$"
    r"|\bno\s+(?:se\s+)?$"
    r"|\b(?:de|del|en|por|con|sobre|para|ante|entre|contra|desde|hasta)\s+$)",
    re.IGNORECASE,
)
# La definición legal del RIPS (Res. 3374 de 2000) no habla de este RIPS.
_DEFINICION_DEL_RIPS = re.compile(r"\bconjunto\s+de\s+datos\b|\bdatos\s+m[íi]nimos\b", re.I)


def _afirmacion_del_rips(frase: str) -> re.Match | None:
    """Dónde dice la frase qué trae este RIPS o cómo está (sin mirar si se leyó)."""
    if not frase or _DEFINICION_DEL_RIPS.search(frase):
        return None
    for m in _AFIRMACION_DEL_RIPS.finditer(frase):
        if not _LA_NORMA_O_LA_ENTIDAD_ANTES.search(frase[max(0, m.start() - 120) : m.start()]):
            return m
    return None


# Un paréntesis corto y cerrado. El punto de la abreviatura en «(RES. 948/2026…)»
# no termina la frase: partida ahí, la del ANCLAJE PROBATORIO dejaba el RIPS en un
# pedazo y su verbo en el otro (13-10-2026, revisión en contra de la batería
# 9c39ebc3, R1-01). El punto y coma de adentro sí parte, como siempre: en N14-1
# separa «(VIGENTE PARA… DE 2026; DESDE ESA FECHA RIGE…)» y el aviso muestra las
# dos afirmaciones.
_PARENTESIS_CORTO = re.compile(r"\([^()]{1,200}\)")


def _partir_en_frases(texto: str) -> list[str]:
    """Las frases de `texto`, partidas en el punto o el punto y coma, como
    siempre, salvo en el punto que queda dentro de un paréntesis corto y cerrado."""
    texto = texto or ""
    dentro = [(m.start(), m.end()) for m in _PARENTESIS_CORTO.finditer(texto)]
    frases: list[str] = []
    inicio = 0
    for m in re.finditer(r"(?<=[.;])\s+", texto):
        if texto[m.start() - 1] == "." and any(a < m.start() < b for a, b in dentro):
            continue
        frases.append(texto[inicio : m.start()])
        inicio = m.end()
    frases.append(texto[inicio:])
    return frases


def afirmaciones_del_rips(texto: str, glosa: str = "") -> list[str]:
    """Frases de `texto` que afirman lo que dice el RIPS, sin las palabras de la glosa.

    No mira si el RIPS se leyó: eso lo decide quien la llama (sin soportes,
    `afirmaciones_documentales_sin_respaldo`; con otros soportes y sin el RIPS,
    `glosa_service._familias_afirmadas_sin_respaldo`).
    """
    hallazgos: list[str] = []
    for frase in _partir_en_frases(texto):
        m = _afirmacion_del_rips(_sin_lo_que_dice_la_glosa(frase, glosa))
        if m:
            limpia = _la_frase_hasta_lo_que_afirma(frase, m.start())
            if limpia and limpia not in hallazgos:
                hallazgos.append(limpia)
    return hallazgos


def _la_frase_hasta_lo_que_afirma(frase: str, inicio: int) -> str:
    """La frase en 300 letras, como siempre; si lo que afirma queda después del
    corte, desde un poco antes de eso (13-10-2026, N14-1: el encabezado del
    cuadro queda pegado a la primera oración y el aviso no mostraba el RIPS).

    14-10-2026 (batería b5dd0fd1, H02 d): el revisor de citas muestra las
    primeras 160 letras, y eso es lo que lee la IA en el segundo intento. En
    N14-1 lo que afirmaba («EL RIPS… ESTÁ DISPONIBLE Y CUMPLE…») quedaba después
    de las 160: se corta desde un poco antes de eso cuando no cabe en ellas."""
    limpia = re.sub(r"\s+", " ", frase).strip()
    if len(re.sub(r"\s+", " ", frase[:inicio]).lstrip()) + 60 <= 160:
        return limpia[:300]
    desde = frase.rfind(" ", 0, max(0, inicio - 80)) + 1
    return ("…" + re.sub(r"\s+", " ", frase[desde:]).strip())[:300]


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
# 13-10-2026 (batería 9c39ebc3, N14): y los del RIPS («EL CAMPO DE FINALIDAD
# CORRESPONDE…»), para que la glosa repetida tampoco cuente como del hospital.
_VERBO_EN_LO_COPIADO = re.compile(
    rf"\b{_VERBO_AFIRMA}|\b(?:detallan?|reportan?|indican?)\b|\b{_VERBO_DEL_RIPS}",
    re.IGNORECASE,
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
    return [frase for frase, _del_rips in _frases_sin_respaldo(dictamen, evidencia)]


def solo_afirma_lo_que_dice_el_rips(dictamen: str, evidencia: str) -> bool:
    """¿Todo lo que marca `afirmaciones_documentales_sin_respaldo` es lo que dice
    el RIPS, y nada de un documento clínico?

    Para que el aviso y el segundo intento nombren el RIPS y no la historia
    clínica (13-10-2026). Se decide sobre la frase entera, sin las palabras de la
    glosa, no sobre el recorte de 300 letras.
    """
    hallazgos = _frases_sin_respaldo(dictamen, evidencia)
    return bool(hallazgos) and all(del_rips for _frase, del_rips in hallazgos)


@functools.lru_cache(maxsize=64)
def _frases_sin_respaldo(dictamen: str, evidencia: str) -> tuple[tuple[str, bool], ...]:
    """(frase recortada, si es solo del RIPS) de cada afirmación sin respaldo.

    Revisión en contra del 13-10 (R3-04): `afirmaciones_documentales_sin_respaldo`
    y `solo_afirma_lo_que_dice_el_rips` la piden una tras otra con los mismos
    datos, y es lo más caro del revisor (con un escrito y una glosa de 20.000
    letras pasó de 8 a 13 segundos). Se calcula una vez: por eso devuelve una
    tupla, que nadie puede cambiar después."""
    if not dictamen or se_leyo_expediente(evidencia):
        return ()
    hallazgos: list[tuple[str, bool]] = []
    vistas: set[str] = set()
    for frase in _partir_en_frases(dictamen):
        tapada = sin_la_definicion_de_la_historia(_sin_lo_que_dice_la_glosa(frase, evidencia))
        clinica = _AFIRMACION_DOCUMENTAL.search(tapada)
        # 13-10-2026 (decisión de Yesid): también lo que se afirma del RIPS.
        del_rips = None if clinica else _afirmacion_del_rips(tapada)
        if not (clinica or del_rips):
            continue
        limpia = _la_frase_hasta_lo_que_afirma(frase, (clinica or del_rips).start())
        if limpia and limpia not in vistas:
            vistas.add(limpia)
            hallazgos.append((limpia, clinica is None))
    return tuple(hallazgos)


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
    # «HC_538275.pdf»: el «\bHC\b» de abajo no corta antes del guion bajo
    # (tercera revisión en contra de MP-04, 19-10).
    "HC": "historia_clinica",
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
