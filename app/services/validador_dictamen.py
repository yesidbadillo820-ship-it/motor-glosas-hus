"""
validador_dictamen.py — Checklist pre-radicación de 10 puntos
==============================================================
Evalúa un dictamen antes de radicarlo ante la EPS. Cada check tiene peso
diferente según criticidad. Score total 0-100.

Umbrales:
  • 90-100: APROBADO — listo para radicar
  • 70-89:  ACEPTABLE — radicar con observaciones menores
  • 50-69:  REQUIERE REFINAR — corregir antes de radicar
  • 0-49:   RECHAZADO — reescribir
"""

from __future__ import annotations
import logging
import re
from html import unescape
from typing import Optional
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas")


def _limpiar_html(html: str) -> str:
    """Extrae texto plano del HTML del dictamen."""
    if not html:
        return ""
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", unescape(txt)).strip()
    return txt


def _contar_palabras(texto: str) -> int:
    """Cuenta palabras (separadas por espacios)."""
    if not texto:
        return 0
    return len(texto.split())


# Cada check retorna {nombre, peso, aprobado, mensaje, sugerencia}
def check_apertura(texto: str) -> dict:
    nombre = "Apertura institucional correcta"
    peso = 10
    tiene = "ESE HUS NO ACEPTA" in texto.upper()
    sin_respetuosamente = not re.search(
        r"\bESE\s+HUS\s+RESPETUOSAMENTE\s+NO\s+ACEPTA\b", texto, re.IGNORECASE
    )
    aprobado = tiene and sin_respetuosamente
    if not tiene:
        msg = "Apertura debe iniciar con 'ESE HUS NO ACEPTA...'"
    elif not sin_respetuosamente:
        msg = "No usar 'RESPETUOSAMENTE' en la apertura (va solo en el cierre)"
    else:
        msg = "Apertura correcta"
    return {
        "id": "apertura",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else "Verifica el inicio del argumento",
    }


def check_cups_real(texto: str, cups_esperado: Optional[str]) -> dict:
    nombre = "CUPS del expediente citado correctamente"
    peso = 10
    t = texto.upper()
    if cups_esperado and cups_esperado != "N/A":
        aprobado = cups_esperado in t
        msg = (
            f"CUPS {cups_esperado} citado correctamente"
            if aprobado
            else f"No se encontró el CUPS {cups_esperado} en el texto"
        )
    else:
        # No hay CUPS específico; verificar que no haya CUPS inventado
        inventados = re.findall(r"\bCUPS\s+\d{6}\b", t)
        aprobado = len(inventados) == 0 or "CUPS INDICADO EN EL EXPEDIENTE" in t
        msg = (
            "No se detectaron CUPS inventados"
            if aprobado
            else f"Posible CUPS inventado: {', '.join(set(inventados[:3]))}"
        )
    return {
        "id": "cups",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else "Cita SOLO el CUPS que aparece en el texto de la glosa",
    }


def check_sin_cifras_inventadas(texto: str, valor_original: Optional[str]) -> dict:
    nombre = "Sin cifras monetarias inventadas"
    peso = 15
    # Extraer todas las cifras tipo $NNN.NNN
    cifras = re.findall(r"\$\s*\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?", texto)
    valor_real_limpio = (valor_original or "").replace(" ", "").replace(".", "").replace(",", "")
    if not cifras:
        aprobado = True
        msg = "Sin cifras monetarias"
    elif valor_real_limpio and valor_real_limpio not in ("$0", "$000"):
        # Hay valor real en la glosa — permitido usar cifras
        aprobado = True
        msg = f"{len(cifras)} cifra(s) citada(s) (glosa tiene valor original)"
    else:
        # No hay valor real pero se citan cifras
        aprobado = False
        msg = f"Posibles cifras inventadas: {', '.join(cifras[:3])}"
    return {
        "id": "cifras",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else 'Usa "EL VALOR INDICADO EN EL EXPEDIENTE"',
    }


def check_normas_citadas(texto: str, codigo_glosa: str) -> dict:
    nombre = "Al menos 3 normas del catálogo vigente"
    peso = 15
    t = texto.upper()
    # Conteo de referencias normativas
    # 14-10-2026 (batería b5dd0fd1, H04): también la forma «LEY 1562/2012». Sin
    # ella, un escrito con tres normas así decía «0 referencia(s)», y la
    # sugerencia («cita artículos») empujaba a la autocrítica a ponerles uno.
    patrones = [
        r"LEY\s+\d+\s+DE\s+\d{4}",
        r"DECRETO\s+\d+\s+DE\s+\d{4}",
        r"RESOLUCI[ÓO]N\s+\d+\s+DE\s+\d{4}",
        r"(?:LEY|DECRETO|RESOLUCI[ÓO]N|RES\.)\s*\d+\s*/\s*\d{4}",
        r"ART[ÍI]?CULO\s+\d+",
        r"ART\.\s*\d+",
        r"CIRCULAR\s+\d+",
        r"SENTENCIA\s+T[-\s]?\d+",
        r"C[ÓO]DIGO\s+DE\s+COMERCIO",
        r"C[ÓO]DIGO\s+CIVIL",
    ]
    total = sum(len(re.findall(p, t)) for p in patrones)
    aprobado = total >= 3
    msg = f"{total} referencia(s) normativa(s) detectada(s)"
    return {
        "id": "normas",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": ""
        if aprobado
        else (
            "Cita al menos 3 normas por su número (leyes, decretos, resoluciones o "
            "sentencias); el artículo, solo si el prompt lo trae con su texto"
        ),
    }


def check_enumeracion(texto: str) -> dict:
    nombre = "Refutación enumerada (EN PRIMER/SEGUNDO/TERCER LUGAR)"
    peso = 10
    t = texto.upper()
    tiene = "EN PRIMER LUGAR" in t and "EN SEGUNDO LUGAR" in t
    # Auditoría jul-2026: el caso SIMPLE (2 párrafos) tiene PROHIBIDA la
    # enumeración por el propio prompt — exento del check.
    if not tiene and _contar_palabras(texto) <= 210:
        tiene = True
    msg = "Enumeración presente" if tiene else "Falta enumeración técnica en P2"
    return {
        "id": "enumeracion",
        "nombre": nombre,
        "peso": peso,
        "aprobado": tiene,
        "mensaje": msg,
        "sugerencia": "" if tiene else "Usa 'EN PRIMER LUGAR... EN SEGUNDO LUGAR...'",
    }


def check_invitacion_conciliacion(texto: str) -> dict:
    nombre = "Invitación a conciliación de auditoría"
    peso = 10
    t = texto.upper()
    tiene = (
        "CONCILIACI" in t
        or "ART. 20 DEC. 4747" in t
        or "ART\u00cdCULO 20 DEL DECRETO 4747" in t
        or "ARTÍCULO 20 DEL DECRETO 4747" in t
        # Ronda 29: el cierre de plantilla BANCO HUS no lleva invitación a
        # conciliación por diseño — no castigarlo.
        or "PAGO ÍNTEGRO DE LO FACTURADO" in t[-140:]
    )
    msg = (
        "Invitación a conciliación presente" if tiene else "Falta invitación a mesa de conciliación"
    )
    return {
        "id": "conciliacion",
        "nombre": nombre,
        "peso": peso,
        "aprobado": tiene,
        "mensaje": msg,
        "sugerencia": ""
        if tiene
        else "Incluye invitación a mesa de conciliación (Art. 23 Dec. 4747/2007)",
    }


def check_extension(texto: str) -> dict:
    nombre = "Extensión 230-310 palabras"
    peso = 8
    palabras = _contar_palabras(texto)
    # Auditoría jul-2026: el prompt EXIGE 2 párrafos de 130-180 palabras
    # en casos simples — el check castigaba al dictamen por obedecer.
    aprobado = 130 <= palabras <= 320
    if palabras < 130:
        msg = f"Demasiado corto ({palabras} palabras)"
    elif palabras > 320:
        msg = f"Demasiado largo ({palabras} palabras)"
    else:
        msg = f"{palabras} palabras — dentro del rango"
    return {
        "id": "extension",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else "Ajustar a 230-310 palabras",
    }


def check_codigo_respuesta_coherente(texto: str, codigo_respuesta: Optional[str]) -> dict:
    nombre = "Código RE coherente con tono del argumento"
    peso = 8
    t = texto.upper()
    if not codigo_respuesta:
        return {
            "id": "codigo_re",
            "nombre": nombre,
            "peso": peso,
            "aprobado": True,
            "mensaje": "Sin código RE asignado",
            "sugerencia": "",
        }
    reglas = {
        "RE9502": ("EXTEMPOR", "Debe mencionar 'EXTEMPORÁNEA' o plazo vencido"),
        "RE9602": ("INJUSTIFIC", "Debe mencionar 'INJUSTIFICADA'"),
        "RE9901": (None, "OK"),
    }
    patron, sugerencia = reglas.get(codigo_respuesta.upper(), (None, ""))
    if patron is None:
        aprobado = True
        msg = "Coherencia no verificable"
    else:
        aprobado = patron in t
        msg = "Coherente" if aprobado else sugerencia
    return {
        "id": "codigo_re",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else sugerencia,
    }


def check_contrato_mencionado(texto: str, eps: str) -> dict:
    nombre = "Menciona contrato o tarifa pactada si aplica"
    peso = 7
    t = texto.upper()
    # Solo aplica si la EPS tiene contrato conocido
    try:
        from app.services.glosa_ia_prompts import get_contrato

        contrato = get_contrato(eps)
        numero = contrato.get("numero", "")
        # 20-08-2026: cuando el contrato existió pero su vigencia terminó, la
        # ficha nombra el contrato vencido en vez de mentir con «SIN CONTRATO
        # PACTADO». Acá NO se puede exigir que el dictamen lo cite: no se sabe
        # si el servicio cae dentro de la vigencia, y obligar a citarlo sería
        # empujar a afirmar una cobertura que nadie verificó.
        if contrato.get("_vigencia_vencida"):
            numero = ""
    except Exception:
        numero = ""
    if numero and numero != "SIN CONTRATO PACTADO":
        # Extraer primer token distintivo del número de contrato
        token = numero.split()[0] if numero else ""
        aprobado = token.upper() in t or "CONTRATO" in t
        msg = "Contrato mencionado" if aprobado else f"Omite contrato {numero[:40]}"
    else:
        aprobado = True
        msg = "Sin contrato aplicable (SOAT pleno)"
    return {
        "id": "contrato",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else "Menciona el número de contrato en el P3",
    }


def check_placeholders(texto: str) -> dict:
    nombre = "Sin placeholders ni corchetes"
    peso = 7
    # Detectar [ALGO] que no sea parte de cita legal común
    placeholders = re.findall(r"\[[A-Z_]{3,}\]", texto)
    # 11-11-2026 (batería masiva, tanda 2, M150): el corchete del nombre oficial de
    # un servicio («… COLGAJO [DELAY]», «… DE MEMBRANA [ECMO]») no es un placeholder.
    if placeholders:
        from app.utils.marcas_sin_llenar import marcas_sin_llenar

        _reales = set(marcas_sin_llenar(texto))
        placeholders = [p for p in placeholders if p in _reales]
    dollar_ph = re.findall(r"\$\s*\[[A-Z_]+\]", texto)
    todos = placeholders + dollar_ph
    aprobado = len(todos) == 0
    msg = (
        "Sin placeholders" if aprobado else f"Placeholders detectados: {', '.join(set(todos[:3]))}"
    )
    return {
        "id": "placeholders",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": "" if aprobado else "Elimina [CORCHETES] y $[PLACEHOLDERS]",
    }


# 08-10-2026 — se retiró `check_cita_literal_normativa` («Cita literal de
# normativa entre comillas», peso 8). Pedía al menos una cita textual entre
# comillas, y la autocrítica de `glosa_service` le mandaba a la IA «Ninguna
# cita textual detectada»: la IA ponía una sin tener el texto de la norma, o
# sea inventada (batería del 08-10, código 272c2759: 35 de 63 escritos con
# citas inventadas). Contradecía el D7 de Yesid (08-10): entre comillas va
# solo lo que el motor le entrega a la IA al pie de la letra, y si no está, se
# nombra la norma sin comillas. Las citas las juzga el revisor de citas.


def check_anti_rebatimiento(texto: str) -> dict:
    """Verifica que el dictamen anticipe la réplica de la entidad.

    25-09-2026 (GL-4643): se llamaba «Cláusula anti-rebatimiento preventiva»,
    y cuando fallaba la auto-crítica le pedía a la IA «Añade una cláusula
    anti-rebatimiento preventiva». La IA la inventaba en el contrato («ESTA
    RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI-REBATIMIENTO…»; en un papel de
    FAMISANAR, «ESTA DISPOSICIÓN ES PREVENTIVA Y ANTI-REBATIMIENTO»). Lo que se
    mide es un argumento del hospital, y así se nombra.
    """
    nombre = "Argumento que anticipa la réplica de la entidad"
    peso = 7
    t = texto.upper()
    patrones = [
        "SIN QUE SEA ADMISIBLE",
        "NO SIENDO PROCEDENTE",
        "NO PUEDE TRASLADARSE",
        "CARECE DE RESPALDO CONTRACTUAL",
        "NO RESULTA PROCEDENTE",
        "SIN PERJUICIO DE LO ANTERIOR",
    ]
    aprobado = any(p in t for p in patrones)
    msg = (
        "Anticipa la réplica de la entidad ✓"
        if aprobado
        else "No anticipa la réplica de la entidad"
    )
    return {
        "id": "anti_rebatimiento",
        "nombre": nombre,
        "peso": peso,
        "aprobado": aprobado,
        "mensaje": msg,
        "sugerencia": ""
        if aprobado
        else (
            "Añade un argumento del hospital que anticipe la réplica de la entidad "
            "(p. ej. «SIN QUE SEA ADMISIBLE…»); no es una cláusula del contrato"
        ),
    }


def evaluar_dictamen(
    argumento_html: str,
    codigo_glosa: str = "",
    cups_esperado: Optional[str] = None,
    valor_original: Optional[str] = None,
    codigo_respuesta: Optional[str] = None,
    eps: str = "",
) -> dict:
    """Corre los 10 checks sobre un dictamen y retorna score + detalles."""
    texto = _limpiar_html(argumento_html)

    checks = [
        check_apertura(texto),
        check_cups_real(texto, cups_esperado),
        check_sin_cifras_inventadas(texto, valor_original),
        check_normas_citadas(texto, codigo_glosa),
        check_enumeracion(texto),
        check_invitacion_conciliacion(texto),
        check_extension(texto),
        check_codigo_respuesta_coherente(texto, codigo_respuesta),
        check_contrato_mencionado(texto, eps),
        check_placeholders(texto),
        # v2: checks adicionales de blindaje (la cita literal entre comillas se
        # retiró el 08-10-2026: contradecía el D7; ver arriba).
        check_anti_rebatimiento(texto),
    ]

    peso_total = sum(c["peso"] for c in checks)
    peso_aprobado = sum(c["peso"] for c in checks if c["aprobado"])
    score = round(peso_aprobado / peso_total * 100, 1) if peso_total else 0
    # 08-10-2026: sin texto no hay escrito. Varios puntos pasan solos con el
    # texto vacío (no hay cifras ni marcas que revisar), y al retirar el de la
    # cita literal un escrito vacío llegó a 53,3.
    if not texto.strip():
        score = 0

    if score >= 90:
        veredicto = "APROBADO"
        color = "#10b981"
    elif score >= 70:
        veredicto = "ACEPTABLE"
        color = "#3b82f6"
    elif score >= 50:
        veredicto = "REQUIERE REFINAR"
        color = "#f59e0b"
    else:
        veredicto = "RECHAZADO"
        color = "#dc2626"

    return {
        "score": score,
        "veredicto": veredicto,
        "color": color,
        "checks": checks,
        "aprobados": sum(1 for c in checks if c["aprobado"]),
        "total": len(checks),
        "palabras": _contar_palabras(texto),
    }


# ═══════════════════════════════════════════════════════════════════════
#  Validación para RETRY automático del cerebro IA (R-cerebro mejora #1)
# ═══════════════════════════════════════════════════════════════════════
#  Diferente al `evaluar_dictamen()` (informativo, score 0-100): aquí
#  detectamos defectos CRÍTICOS que justifican re-llamar al modelo con
#  una instrucción de corrección. Evita que dictámenes con tags faltantes,
#  frases prohibidas o cifras inventadas lleguen al gestor.

# Frases prohibidas según el system prompt (registro hostil/coloquial)
_FRASES_PROHIBIDAS_CRITICAS = [
    "SE EXIGE",
    "ACTO ABUSIVO",
    "OBLIGA A",
    "INCUMPLIMIENTO INJUSTIFICADO",
    "ELLA MISMA FIRMÓ",
    "AFECTA DIRECTAMENTE EL FLUJO DE RECURSOS",
    "CARECE DE SUSTENTO LEGAL",
    "NO FUE RESPETADA",
]

# Fase 2 Soportes (jul-2026): andamiaje del prompt (aviso de expediente,
# reglas anti-invención, fallback sin-OCR) que NUNCA debe salir como texto
# radicable si el modelo lo eco-ea. El repo ya tuvo fugas de prompt (bugs
# EE/GG); este backstop las caza y fuerza reintento.
_FRASES_FUGA_PROMPT_SOPORTES = [
    "AVISO DE EXPEDIENTE",
    "ALERTA DE EXPEDIENTE",
    "DETECTOR DETERMINISTA",
    "SOPORTES QUE RESPALDARÍAN",
    "SOPORTES QUE RESPALDARIAN",
    "SOPORTES QUE EL GESTOR",
    "SIN TEXTO OCR",
    "REGLA ANTI-INVENCIÓN",
    "REGLA ANTI-INVENCION",
    "REGLAS PARA ESTE DICTAMEN",
    "NO SE ADJUNTARON DOCUMENTOS COMPLEMENTARIOS",
    "PROHIBIDO CITAR FOLIOS",
    "NO INVENTES FOLIOS",
    "EVIDENCIA FORENSE (FOLIOS AUDITADOS",
    "FIN EVIDENCIA FORENSE",
]

# 13-11-2026 (batería «al límite», sexta corrida, L002). El escrito decía «…Y,
# CONFORME A LA REGLA DE ESTE CASO, EL HOSPITAL VERIFICARÁ EL REGISTRO…»: el
# nombre que lleva la instrucción del cobro doble y de las cantidades dentro del
# prompt (y en el encabezado de Groq desde el #1154). Es la primera vez en 809
# escritos guardados, y salió LISTO. Igual que la fuga de arriba, pide un segundo
# intento y no deja el escrito NO LISTO.
_FRASES_FUGA_DEL_PROMPT_DEL_CASO = [
    "REGLA DE ESTE CASO",
    "MOLDE DE REFUTACIÓN",
    "MOLDE DE REFUTACION",
    "ORACIÓN DEL PUNTO 3",
    "ORACION DEL PUNTO 3",
]

# Errores típicos de citación legal (incorrecto → correcto)
_CITAS_INCORRECTAS = [
    ("ART. 1601 ", "ART. 1602 "),
    ("ARTÍCULO 1601 ", "ART. 1602 "),
    ("ARTICULO 1601 ", "ART. 1602 "),
    ("LEY 1438 DE 2015", "LEY 1438 DE 2011"),
    ("RES. 2284 DE 2024", "RES. 2284 DE 2023"),
    ("RESOLUCIÓN 2284/2024", "RESOLUCIÓN 2284/2023"),
]

_EMAILS_CONTACTO = ("CARTERA@HUS.GOV.CO", "GLOSASYDEVOLUCIONES@HUS.GOV.CO")

# 29-09-2026 (GL-4680, HUS0000548749) — el encabezado de la casa, dos veces.
# En una CL con la plantilla del banco HUS, la IA puso la razón clínica
# ARRIBA con su propio «ESE HUS NO ACEPTA LA GLOSA CL0801 POR CONCEPTO DE…» y
# debajo copió la plantilla, que trae el suyo. Salió un escrito que se lee como
# dos pegados, con ✓ VALIDADO: la regla ④ pide la razón clínica y la razón
# estaba, así que nadie miró dónde.
#
# Cuenta como encabezado «ESE HUS NO ACEPTA [LA] GLOSA» al comienzo del texto,
# de un párrafo o de una oración (después de un punto que no sea de una sigla
# como «E.P.S.»). No cuenta el que va dentro de una oración —«POR LO ANTERIOR,
# LA ESE HUS NO ACEPTA LA GLOSA…»— ni el de una enumeración —«PRIMERO: ESE HUS
# NO ACEPTA…; SEGUNDO: …»—. Las etiquetas de formato (<b>, <span>) no parten
# el texto; las de párrafo o renglón (<br>, <p>, <div>) sí.
#
# Es un AVISO, no un defecto que pida reintento: la cuenta del reintento no
# vuelve a mirar la regla ④, y un reintento con un solo encabezado pero sin la
# razón clínica ganaba (lo mostró la revisión del 29-09). Perder la razón es
# peor que un encabezado de más, que el auditor arregla en un minuto.
_RE_ENCABEZADO_DE_LA_CASA = re.compile(
    r"(?:LA\s+)?(?:ESE|E\.\s?S\.\s?E\.?)\s+HUS\s+NO\s+ACEPTA\s+(?:LA\s+)?GLOSA\b",
    re.IGNORECASE,
)
_RE_ETIQUETA_DE_BLOQUE = re.compile(
    r"</?(?:br|p|div|li|tr|td|th|h[1-6]|ul|ol|table|blockquote)\b[^<>]{0,500}>", re.IGNORECASE
)
_RE_SIGLA_CON_PUNTOS = re.compile(r"(?:\b[A-ZÁÉÍÓÚÑ]\.){2,}$")


def contar_encabezados_de_la_casa(argumento: str) -> int:
    """Cuántas veces arranca el escrito con el encabezado «ESE HUS NO ACEPTA…».

    Solo cuentan los que abren el texto, un párrafo o una oración.
    """
    texto = _RE_ETIQUETA_DE_BLOQUE.sub("\n", argumento or "")
    texto = re.sub(r"<[^<>]{0,500}>", " ", texto)
    n = 0
    for m in _RE_ENCABEZADO_DE_LA_CASA.finditer(texto):
        antes = texto[: m.start()]
        pegado = antes.rstrip()
        if (
            not pegado
            or "\n" in antes[len(pegado) :]
            or (pegado.endswith(".") and not _RE_SIGLA_CON_PUNTOS.search(pegado))
        ):
            n += 1
    return n


def _extraer_argumento_xml(xml: str) -> Optional[str]:
    """Extrae el contenido de <argumento>...</argumento>."""
    if not xml:
        return None
    m = re.search(
        r"<argumento>(.*?)</argumento>",
        xml,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return None
    return (m.group(1) or "").strip()


# Palabras del nombre de una entidad que no la distinguen de otra.
_PALABRAS_QUE_NO_NOMBRAN = frozenset(
    {"EPS", "EPSS", "SAS", "ENTIDAD", "PROMOTORA", "SALUD", "NUEVA", "MEDICO", "NACIONAL"}
)


def _sin_tildes_mayus(texto: str) -> str:
    import unicodedata

    return "".join(
        c
        for c in unicodedata.normalize("NFD", str(texto or "").upper())
        if not unicodedata.combining(c)
    )


# 29-10-2026 (batería del 29-10, N17-2; Yesid: «dale, arregla lo del N17-2»). El
# escrito cerró con «SE SOLICITA RESPETUOSAMENTE UNA REVISIÓN CONJUNTA DE LA GLOSA
# EN MESA DE AUDITORÍA MÉDICA» y salió LISTO: no le pedía a la entidad que
# levantara la glosa. Es el mismo chequeo de la batería (`tools/probar_ia.py`,
# `pide_levantamiento`): en una ratificación también vale pedir la conciliación.
_PIDE_EL_LEVANTAMIENTO = re.compile(r"LEVANTAMIENTO|LEVANTAR\s+LA\s+GLOSA", re.IGNORECASE)
_PIDE_LA_CONCILIACION = re.compile(r"SE\s+SOLICITA[^.]{0,80}?CONCILIACI", re.IGNORECASE)
_ACEPTA = re.compile(r"\bACEPTA\b", re.IGNORECASE)
_NO_ACEPTA = re.compile(r"\bNO\s+ACEPTA\b", re.IGNORECASE)


def pide_el_levantamiento(argumento: str, ratificacion: bool = False) -> bool:
    """¿El escrito de defensa le pide a la entidad que levante la glosa?

    True también cuando no hay nada que pedir: el escrito vacío (de eso se ocupa
    `argumento_vacio`) o el que acepta la glosa sin defender nada.
    """
    texto = argumento or ""
    if not texto.strip() or _PIDE_EL_LEVANTAMIENTO.search(texto):
        return True
    if ratificacion and _PIDE_LA_CONCILIACION.search(texto):
        return True
    return bool(_ACEPTA.search(texto)) and not _NO_ACEPTA.search(texto)


def _nombra_la_entidad(argumento: str, eps: str) -> bool:
    """¿El escrito nombra a la entidad? Basta su nombre entero o una palabra que
    la distinga («FAMISANAR», «DISPENSARIO», «POLICIA»). Si su nombre no tiene
    ninguna («NUEVA EPS»), tiene que ir entero. Sin entidad conocida («OTRA / SIN
    DEFINIR»), no se pide nada."""
    nombre = re.sub(r"\s+", " ", _sin_tildes_mayus(eps)).strip()
    if not nombre or "SIN DEFINIR" in nombre:
        return True
    texto = re.sub(r"\s+", " ", _sin_tildes_mayus(argumento))
    if nombre in texto:
        return True
    distintivas = [
        w
        for w in re.findall(r"[A-Z0-9]+", nombre)
        if len(w) >= 4 and w not in _PALABRAS_QUE_NO_NOMBRAN
    ]
    return bool(distintivas) and any(re.search(rf"\b{w}\b", texto) for w in distintivas)


#: Lo que `_defectos_la_longitud_y_lo_que_no_esta` le devuelve a `detectar_defectos_criticos`.
_SALIDAS_DE_DEFECTOS_3 = ()


def _defectos_la_longitud_y_lo_que_no_esta(
    *,
    arg,
    defectos,
    documento_que_precisa,
    evidencia,
    regla_del_caso,
) -> dict:
    """Los defectos críticos, 3 de 3: la respuesta demasiado larga, los folios que no
    existen y las afirmaciones documentales sin respaldo (10 a 12).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `detectar_defectos_criticos`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `detectar_defectos_criticos` lee después.
    """
    # 10. Anti-divagación: la respuesta excesivamente larga oculta el
    #     argumento central. Más de 340 palabras = retry. Subido de
    #     290 a 340 (27-abr-2026) porque retries solo por longitud
    #     casi nunca mejoraban y desperdiciaban ~$0.05 por llamada.
    n_palabras = _contar_palabras(arg)
    if n_palabras > 340:
        defectos.append(
            {
                "regla": "demasiado_largo",
                "mensaje": (
                    f"El argumento tiene {n_palabras} palabras: divaga "
                    "y diluye el alegato. Máximo 320."
                ),
                "sugerencia": (
                    "Compacta: una idea por oración, sin repetir código/EPS/"
                    "servicio. Elimina conectores redundantes y suprime la "
                    "segunda cita literal si hay dos. Objetivo: 190-240 "
                    "palabras (caso complejo) o 130-180 (caso simple)."
                ),
            }
        )

    # 11. Folios inventados (20-08-2026). El dictamen no puede afirmar
    #     «SEGÚN CONSTA EN EL FOLIO 25» si en el expediente que se leyó no
    #     hay ningún folio 25 — y menos aún si no se leyó ningún soporte.
    #     Es la afirmación que la EPS verifica primero y la que tumba la
    #     defensa entera. La revisión es confiable porque la IA y este
    #     validador leen EL MISMO texto: lo que no esté ahí, la IA no lo
    #     leyó. Se corrige por reintento —no reescribiendo el dictamen a
    #     mano— para que la redacción jurídica la rehaga la IA.
    if evidencia is not None:
        try:
            from app.services.extractor_folios import folios_inventados

            _inventados = folios_inventados(arg, evidencia)
        except Exception:  # pragma: no cover - sin extractor no se inventa un fallo
            _inventados = []
        if _inventados:
            _lista = ", ".join(str(f) for f in _inventados[:8])
            _plural = "s" if len(_inventados) > 1 else ""
            defectos.append(
                {
                    "regla": "folio_inventado",
                    "mensaje": (
                        f"El dictamen cita el{'os' if _plural else ''} folio{_plural} "
                        f"{_lista}, que no aparece{'n' if _plural else ''} en los "
                        "soportes leídos."
                        if (evidencia or "").strip()
                        else (
                            f"El dictamen cita el{'os' if _plural else ''} folio{_plural} "
                            f"{_lista} y en este caso NO se leyó ningún soporte."
                        )
                    ),
                    "sugerencia": (
                        (
                            "NO cites números de folio. Refiérete al documento por su "
                            "nombre ('LA HISTORIA CLÍNICA ACREDITA...', 'LA EPICRISIS "
                            "REGISTRA...') sin inventar en qué folio consta. Un folio "
                            "que la EPS busca y no encuentra ratifica la glosa completa."
                        )
                        if (evidencia or "").strip()
                        # 20-08-2026: sin un solo soporte leído, mandar a escribir
                        # «LA HISTORIA CLÍNICA ACREDITA…» es cambiar una afirmación
                        # sin respaldo por otra. Acá la salida es no afirmar.
                        else (
                            "NO cites números de folio NI afirmes qué dice la "
                            "historia clínica: en este caso no se leyó ningún "
                            "soporte. "
                            + _fundamenta_y_ofrece(
                                regla_del_caso,
                                documento_que_precisa,
                                "exige a la EPS que precise qué documento echa de menos",
                            )
                        )
                    ),
                }
            )

    # 12. Afirmaciones documentales sin respaldo (20-08-2026). Hermano del
    #     check 11, para la mentira que va SIN número. Caso real de Yesid
    #     (CL0801, AXA COLPATRIA), analizada sin adjuntar un solo soporte:
    #
    #         «…CUMPLE CON LOS CRITERIOS CLÍNICOS DEL MÉDICO TRATANTE, QUIEN
    #          DOCUMENTÓ LA INDICACIÓN EN LA HISTORIA CLÍNICA INTEGRAL.»
    #
    #     Sin folio que verificar, el check 11 la deja pasar. Pero el hospital
    #     está certificando el contenido de una historia clínica que nadie
    #     abrió, y en una glosa de pertinencia eso ES el punto en disputa.
    #     Solo se mira cuando no se leyó expediente: con soportes a la vista
    #     haría falta leerlos para saber si la frase es fiel.
    if evidencia is not None:
        try:
            from app.services.extractor_folios import (
                afirmaciones_documentales_sin_respaldo,
                listas_de_soportes_sin_respaldo,
            )

            _sin_respaldo = afirmaciones_documentales_sin_respaldo(arg, evidencia)
            _listas = listas_de_soportes_sin_respaldo(arg, evidencia)
        except Exception:  # pragma: no cover - sin extractor no se inventa un fallo
            _sin_respaldo, _listas = [], []
        # 01-10-2026: la lista de documentos que la factura «incorpora», sin
        # ningún soporte leído (la plantilla SO-G02). Antes la marcaba la regla
        # de abajo solo de casualidad, por la palabra «REGISTRO».
        if _listas:
            defectos.append(
                {
                    "regla": "lista_de_soportes_sin_respaldo",
                    "mensaje": (
                        "El dictamen dice que la factura trae una lista de documentos, "
                        "pero en este caso NO se leyó ningún soporte. Frase: "
                        f"«{_listas[0][:160]}»"
                    ),
                    "sugerencia": (
                        "NO enumeres los documentos que trae la factura ni digas que se "
                        "radicó con la totalidad de los soportes: no se leyó ninguno. Di "
                        "lo que el hospital sí puede probar (la validación del CUV) y "
                        + _como_ofrecer(
                            regla_del_caso,
                            documento_que_precisa,
                            "exige a la EPS que precise qué documento y qué folio echa de menos",
                        )
                        + "."
                    ),
                }
            )
        # 13-10-2026 (batería 9c39ebc3, N14; decisión de Yesid: «Sí, también el
        # RIPS»). Si lo afirmado es lo que dice el RIPS, se le pide a la IA la
        # salida aprobada el 30-09: ofrecer el RIPS sin decir qué contiene.
        _del_rips = False
        if _sin_respaldo:
            try:
                from app.services.extractor_folios import solo_afirma_lo_que_dice_el_rips

                _del_rips = solo_afirma_lo_que_dice_el_rips(arg, evidencia)
            except Exception:  # noqa: BLE001 — sin saberlo, el pedido de siempre
                _del_rips = False
        if _del_rips:
            defectos.append(
                {
                    "regla": "afirmacion_sin_soporte",
                    "mensaje": (
                        "El dictamen afirma qué dice el RIPS, pero en este caso NO se leyó "
                        f"ningún soporte. Frase: «{_sin_respaldo[0][:160]}»"
                    ),
                    "sugerencia": _NO_AFIRMAR_EL_RIPS,
                }
            )
        elif _sin_respaldo:
            defectos.append(
                {
                    "regla": "afirmacion_sin_soporte",
                    "mensaje": (
                        "El dictamen afirma qué dice un documento clínico, pero en "
                        "este caso NO se leyó ningún soporte. Frase: "
                        f"«{_sin_respaldo[0][:160]}»"
                    ),
                    "sugerencia": (
                        "NO afirmes qué dice la historia clínica, la epicrisis ni "
                        "ningún otro documento: no se leyó ninguno. "
                        + _fundamenta_y_ofrece(
                            regla_del_caso,
                            documento_que_precisa,
                            "ofrece el soporte y exige a la EPS que precise qué echa de menos",
                        )[:-1]
                        + ", pero sin decir qué contiene."
                    ),
                }
            )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_DEFECTOS_3}


#: Lo que `_defectos_la_fuga_las_citas_y_la_plata` le devuelve a `detectar_defectos_criticos`.
_SALIDAS_DE_DEFECTOS_2 = ()


def _defectos_la_fuga_las_citas_y_la_plata(
    *,
    arg,
    arg_up,
    codigo_glosa,
    defectos,
    eps,
    tiene_contrato,
    valor_facturado,
    valor_objetado,
    frase=_NO_EXISTE,
) -> dict:
    """Los defectos críticos, 2 de 3: la fuga del andamiaje del prompt, las citas mal
    escritas, los marcadores entre corchetes, el código de la glosa, el nombre de la entidad,
    el valor y la tarifa (4-bis a 9c).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `detectar_defectos_criticos`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `detectar_defectos_criticos` lee después.
    """
    # Lo que no existía en `detectar_defectos_criticos` tampoco existe aquí.
    if frase is _NO_EXISTE:
        del frase
    # 4-bis. Fuga del andamiaje del prompt de soportes (Fase 2, jul-2026)
    for frase in _FRASES_FUGA_PROMPT_SOPORTES:
        if frase in arg_up:
            defectos.append(
                {
                    "regla": "fuga_prompt_soportes",
                    "mensaje": (
                        f'Se filtró andamiaje del prompt al dictamen: "{frase}". '
                        "Es una instrucción interna, no texto radicable."
                    ),
                    "sugerencia": (
                        "Redacta el argumento SIN mencionar avisos de expediente, "
                        "reglas anti-invención ni la ausencia de OCR: si no hay "
                        "evidencia clínica a la vista, defiende con contrato y norma "
                        "de forma natural."
                    ),
                }
            )
            break

    # 4-sexies. El nombre de una instrucción del caso, copiado al escrito (13-11-2026).
    for frase in _FRASES_FUGA_DEL_PROMPT_DEL_CASO:
        if frase in arg_up:
            defectos.append(
                {
                    "regla": "fuga_prompt_del_caso",
                    "mensaje": (
                        f'Se copió al escrito el nombre de una instrucción interna: "{frase}". '
                        "No es texto radicable."
                    ),
                    "sugerencia": (
                        "Escribe la oración que se te pidió tal cual, sin decir de qué "
                        "regla, molde o punto sale: el escrito habla por el hospital."
                    ),
                }
            )
            break

    # 5. Citas legales con sintaxis incorrecta
    for incorrecto, correcto in _CITAS_INCORRECTAS:
        if incorrecto.upper() in arg_up:
            defectos.append(
                {
                    "regla": "cita_incorrecta",
                    "mensaje": f'Cita normativa incorrecta: "{incorrecto.strip()}".',
                    "sugerencia": f'Usa "{correcto.strip()}".',
                }
            )

    # 6. Placeholders con corchetes
    if re.search(r"\$\s*\[[^\]]+\]", arg) or re.search(
        r"\[(VALOR|CIFRA|MONTO|PACIENTE|PACINTE|MEDICO|CUPS|CODIGO|FECHA|NOMBRE)\]",
        arg.upper(),
    ):
        defectos.append(
            {
                "regla": "placeholder_corchete",
                "mensaje": "Hay placeholders sin reemplazar (corchetes [VALOR], $[X], etc.).",
                "sugerencia": (
                    "Si no tienes el dato exacto, usa frases neutras: "
                    '"EL VALOR INDICADO EN EL EXPEDIENTE", '
                    '"PACIENTE IDENTIFICADO EN EXPEDIENTE", "MÉDICO TRATANTE".'
                ),
            }
        )

    # 7. Código de glosa correcto debe aparecer
    if codigo_glosa and codigo_glosa not in ("", "N/A"):
        if codigo_glosa.upper() not in arg_up:
            defectos.append(
                {
                    "regla": "codigo_glosa_no_mencionado",
                    "mensaje": (f'El dictamen no menciona el código solicitado "{codigo_glosa}".'),
                    # 28-09-2026: sin fijar el párrafo. En una glosa con
                    # plantilla del banco HUS el encabezado y el cierre se
                    # copian tal cual, y el código va en el párrafo ④.
                    "sugerencia": (f'Cita explícitamente "GLOSA {codigo_glosa}" en el escrito.'),
                }
            )

    # 7b. 28-10-2026 (batería del 28-10; Yesid: «dale, haz la tanda de la batería»).
    # Nueve escritos no nombraban la entidad (NUEVA EPS en N08 ×3, N13 ×2 y N19 ×2,
    # y FOMAG en N12-2), aunque el molde pide «INTERPUESTA POR <ENTIDAD>». Como el
    # código de arriba: solo pide el segundo intento, no deja el escrito NO LISTO.
    if eps and not _nombra_la_entidad(arg, eps):
        defectos.append(
            {
                "regla": "entidad_no_mencionada",
                "mensaje": f'El escrito no nombra a la entidad que glosó ("{eps}").',
                "sugerencia": f"Nómbrala en el primer párrafo: «INTERPUESTA POR {eps.upper()}».",
            }
        )

    # 8. Si hay valor numérico exacto pedido, debe aparecer
    if valor_objetado and not str(valor_objetado).upper().startswith("EL VALOR"):
        digitos = re.sub(r"[^\d]", "", str(valor_objetado))
        if len(digitos) >= 4:
            arg_digitos = re.sub(r"[^\d]", "", arg)
            if digitos not in arg_digitos:
                defectos.append(
                    {
                        "regla": "valor_no_textual",
                        "mensaje": (
                            f'El valor objetado exacto "{valor_objetado}" '
                            "no aparece en el dictamen."
                        ),
                        "sugerencia": (f"Incluye textualmente {valor_objetado} en el escrito."),
                    }
                )

    # 9. Anti-contradicción: "tarifa propia" + "contrato" cuando hay contrato.
    #    Si el caso tiene contrato vigente, decir "tarifa propia
    #    institucional" es contradictorio: la tarifa pactada nace del
    #    contrato, no es unilateral. (Feedback del usuario 27-abr-2026.)
    if tiene_contrato:
        menciona_propia = re.search(
            r"TARIFA\s+PROPIA(?:\s+INSTITUCIONAL)?",
            arg_up,
        )
        # 9a. Auto-contradicción dentro de la misma frase:
        #     "TARIFA PROPIA INSTITUCIONAL PACTADA" — "propia" implica
        #     fijación unilateral, "pactada" implica acuerdo bilateral.
        #     Esto NO requiere mencionar contrato a parte; ya es
        #     contradictorio en sí mismo.
        propia_pactada = re.search(
            r"TARIFA\s+PROPIA(?:\s+INSTITUCIONAL)?\s+PACTADA",
            arg_up,
        )
        # 9b. Mención de contrato en cualquier forma habitual.
        menciona_contrato = re.search(
            r"(?:EN\s+VIRTUD\s+DEL\s+CONTRATO|CONFORME\s+AL\s+CONTRATO|"
            r"CONTRATO\s+(?:N[OUÚ]MERO|No\.?|NRO\.?|VIGENTE|"
            r"INTERADMINISTRATIVO|SUSCRITO|CELEBRADO)|"
            r"CONTRATO\s+\d|CL[ÁA]USULA\s+CONTRACTUAL)",
            arg_up,
        )
        if propia_pactada or (menciona_propia and menciona_contrato):
            defectos.append(
                {
                    "regla": "tarifa_propia_con_contrato",
                    "mensaje": (
                        'El dictamen menciona "TARIFA PROPIA" '
                        "junto al contrato, lo cual es CONTRADICTORIO: "
                        "si hay contrato, la tarifa es PACTADA, no propia."
                    ),
                    "sugerencia": (
                        'Reescribe usando exclusivamente "TARIFA PACTADA EN '
                        'EL CONTRATO No. [X]". NUNCA escribas '
                        '"TARIFA PROPIA INSTITUCIONAL" cuando hay contrato; '
                        "tampoco lo combines con la palabra PACTADA: "
                        '"propia" implica fijación unilateral y "pactada" '
                        "implica acuerdo, no pueden coexistir. Si necesitas "
                        "referenciar la Resolución 054/2026, dilo como "
                        '"tarifas incorporadas al contrato a través de la '
                        'Resolución 054/2026".'
                    ),
                }
            )

    # 9c. Confusión "FACTURADO POR $X" donde $X = valor objetado.
    #     Es un error conceptual GRAVE: el valor facturado es lo que HUS
    #     cobró (ej. $247.663); el valor objetado es lo que la EPS dice
    #     que es excedente (ej. $168.563). El LLM tiende a confundirlos
    #     cuando solo recibe el valor objetado del input.
    #     Heurística: si el dictamen dice "FACTURAD[O|A] POR $X" Y ese
    #     mismo $X coincide con el valor_objetado del input, marcamos
    #     defecto. Solo aplica cuando ADEMÁS conocemos el valor_facturado
    #     real y es DISTINTO del objetado, o no lo conocemos pero el
    #     número exacto del objetado aparece como "facturado por".
    if valor_objetado and not str(valor_objetado).upper().startswith("EL VALOR"):
        digitos_obj = re.sub(r"[^\d]", "", str(valor_objetado))
        digitos_fact = re.sub(r"[^\d]", "", str(valor_facturado)) if valor_facturado else ""
        # Solo activamos la regla si:
        #   - hay un número claro de valor_objetado (≥4 dígitos),
        #   - NO conocemos un valor_facturado distinto, o lo conocemos y
        #     es distinto del objetado (caso real).
        if len(digitos_obj) >= 4 and digitos_obj != digitos_fact:
            # Patrón laxo: detecta "FACTURADO POR ... $<digitos_obj>"
            # permitiendo puntos como separadores de miles entre dígitos.
            laxo = r"FACTURAD[OA]S?\s+POR\b[^.\n]{0,40}?\$\s*" + r"[\.,]?".join(list(digitos_obj))
            if re.search(laxo, arg_up):
                obj_clean = str(valor_objetado).lstrip("$").strip()
                defectos.append(
                    {
                        "regla": "facturado_es_objetado",
                        "mensaje": (
                            f'El dictamen dice "FACTURADO POR ${obj_clean}" '
                            f"pero ${obj_clean} es el VALOR OBJETADO "
                            "(lo que la EPS rechaza pagar), NO el valor que "
                            "HUS facturó. Son conceptos distintos."
                        ),
                        "sugerencia": (
                            'Reescribe el párrafo 1 usando: "RESPECTO DEL '
                            f'CUAL LA ENTIDAD PAGADORA OBJETA ${obj_clean}" '
                            "(sin la palabra FACTURADO antes del valor "
                            "objetado). Si conoces el valor facturado real, "
                            'úsalo así: "FACTURADO POR $[REAL], RESPECTO '
                            f'DEL CUAL OBJETA ${obj_clean}".'
                        ),
                    }
                )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_DEFECTOS_2}


#: Lo que `_defectos_el_inicio_el_correo_y_las_frases` le devuelve a `detectar_defectos_criticos`.
_SALIDAS_DE_DEFECTOS_1 = (
    "arg_up",
    "frase",
)


def _defectos_el_inicio_el_correo_y_las_frases(
    *,
    arg,
    codigos_validos_extra,
    defectos,
    es_extemporanea,
    es_ratificacion,
    texto_glosa,
) -> dict:
    """Los defectos críticos, 1 de 3: el inicio obligatorio, el correo institucional, las
    frases prohibidas, el CUPS fantasma, el sub-concepto sin refutar y el marcador dentro de
    una fórmula (2 a 4-quinquies).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `detectar_defectos_criticos`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `detectar_defectos_criticos` lee después.
    """
    arg_up = arg.upper()

    # 2. Inicio obligatorio: el system prompt exige "ESE HUS NO ACEPTA"
    # como PRIMERAS palabras, sin antefijos como "RESPETUOSAMENTE".
    primeras = arg.strip()[:50].upper()
    if not primeras.startswith("ESE HUS NO ACEPTA"):
        defectos.append(
            {
                "regla": "inicio_invalido",
                "mensaje": 'El dictamen no inicia con "ESE HUS NO ACEPTA".',
                "sugerencia": (
                    "Comienza el primer párrafo: "
                    '"ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE..."'
                ),
            }
        )

    # 3. Email institucional de contacto: solo en RATIFICADAS / EXTEMPORÁNEAS,
    # como dice el encabezado de esta función (directiva de Yesid, mayo 2026).
    # 08-10-2026 (batería 55f35501): aquí decía `True` para todo escrito, y el
    # prompt prohíbe los correos y `limpiar_cierre_extemporanea_indebido` los
    # borra en una defensa normal. El reintento le pedía a la IA un correo que
    # el motor tiraba después: al repetir esa batería sin IA, salió en 43 de las
    # 58 primeras respuestas con defectos, y en 24 era el único que hacía pedir
    # otra llamada.
    # Por las banderas y no por el código de respuesta: el RE9602 lo lleva
    # también la defensa de tarifa sin contrato, que no es ratificada
    # (revisión del 08-10).
    requiere_email = es_ratificacion or es_extemporanea
    # Ronda 29: si el dictamen usa el cierre del BANCO HUS ("...PAGO ÍNTEGRO
    # DE LO FACTURADO."), la plantilla jurídica manda — no exigir email.
    _cierre_banco_hus = "PAGO ÍNTEGRO DE LO FACTURADO" in arg_up[-140:]
    if requiere_email and not _cierre_banco_hus and not any(e in arg_up for e in _EMAILS_CONTACTO):
        defectos.append(
            {
                "regla": "sin_email_contacto",
                "mensaje": "El dictamen no incluye el email institucional de contacto.",
                "sugerencia": (
                    "Cierra el último párrafo con: "
                    "COMUNICACIONES: CARTERA@HUS.GOV.CO, "
                    "GLOSASYDEVOLUCIONES@HUS.GOV.CO."
                ),
            }
        )

    # 4. Frases prohibidas (registro hostil)
    for frase in _FRASES_PROHIBIDAS_CRITICAS:
        if frase in arg_up:
            defectos.append(
                {
                    "regla": f"frase_prohibida_{frase.lower().replace(' ', '_')[:30]}",
                    "mensaje": f'Detectada frase prohibida: "{frase}".',
                    "sugerencia": (
                        f'Reemplaza "{frase}" por una expresión institucional '
                        "conciliadora (ver system prompt §USA SIEMPRE)."
                    ),
                }
            )

    # 4-ter. CUPS fantasma (Ronda 26, 2-jul-2026): el modelo etiquetó como
    # "código CUPS 27535" un número que no existe en la glosa ni en ningún
    # dato del caso (alucinación verificable por la EPS en segundos). Solo
    # se validan números explícitamente rotulados "CUPS" — los SOAT
    # homólogos, valores y CUM no se tocan.
    if texto_glosa:
        # Los códigos pueden venir con separadores de miles ("27.535") en la
        # glosa: se indexan ambas formas. Además, códigos verificados por el
        # motor (CUPS de factura, homólogos tarifarios) cuentan como válidos.
        _sin_sep = re.sub(r"(?<=\d)[.,\s](?=\d)", "", texto_glosa)
        _digitos_glosa = set(re.findall(r"\d{4,7}", texto_glosa)) | set(
            re.findall(r"\d{4,7}", _sin_sep)
        )
        for _cv in codigos_validos_extra or ():
            _cv_dig = re.sub(r"\D", "", str(_cv))
            if _cv_dig:
                _digitos_glosa.add(_cv_dig)
        for _m_cups in re.finditer(r"CUPS\s*[:#]?\s*(\d{4,7})\b", arg_up):
            _num = _m_cups.group(1)
            if _num not in _digitos_glosa:
                defectos.append(
                    {
                        "regla": "cups_fantasma",
                        "mensaje": (
                            f'El dictamen cita "CUPS {_num}", código que NO aparece '
                            "en la glosa ni en los datos del caso."
                        ),
                        "sugerencia": (
                            "Usa ÚNICAMENTE el CUPS del BLOQUE 1. Si te refieres al "
                            "homólogo SOAT, rotúlalo 'código SOAT', nunca 'CUPS'."
                        ),
                    }
                )
                break

    # 4-quater. Sub-concepto sin refutar (Ronda 27, 2-jul-2026): la glosa
    # trae 2+ conceptos y el argumento ignora alguno — la prótesis de $3.9M
    # quedó MUDA en producción. Anclas = palabras DISTINTIVAS del fragmento
    # (las que no aparecen en los otros conceptos) + sus montos; si ninguna
    # aparece en el argumento, el concepto no fue respondido.
    if texto_glosa:
        try:
            from app.services.subconceptos_glosa import detectar_subconceptos

            _subs = detectar_subconceptos(texto_glosa)
            if len(_subs) >= 2:
                _palabras_por_sub = [
                    set(re.findall(r"[A-ZÁÉÍÓÚÑ]{6,}", (s.get("texto") or "").upper()))
                    for s in _subs
                ]
                # Solo los conceptos ADICIONALES (2º en adelante): el primero
                # siempre se responde (aunque parafraseado); el bug real de
                # producción fue el ADICIONAL mudo. Orden determinista.
                for _i, _sc in list(enumerate(_subs))[1:]:
                    _otras = set().union(*(p for _j, p in enumerate(_palabras_por_sub) if _j != _i))
                    _distintivas = sorted(
                        _palabras_por_sub[_i] - _otras, key=lambda w: (-len(w), w)
                    )[:8]
                    _montos = re.findall(r"\$\s*[\d\.,]{5,}", (_sc.get("texto") or ""))
                    _anclas = _distintivas + [m.replace(" ", "") for m in _montos]
                    if not _anclas:
                        continue
                    _arg_compacto = arg_up.replace(" ", "")
                    if not any(
                        (a in arg_up) or (a.replace(" ", "") in _arg_compacto) for a in _anclas
                    ):
                        defectos.append(
                            {
                                "regla": "subconcepto_sin_respuesta",
                                "mensaje": (
                                    f"La glosa trae {len(_subs)} conceptos y el argumento "
                                    f"NO responde el concepto '{_sc.get('id', '?')}' "
                                    f"(esperaba mención de: {', '.join(_anclas[:4])})."
                                ),
                                "sugerencia": (
                                    "Refuta CADA concepto de la glosa por separado. El "
                                    f"concepto omitido dice: «{(_sc.get('texto') or '')[:180]}»"
                                ),
                            }
                        )
                        break
        except Exception:
            logger.warning(
                "[SUBCONCEPTO-VALIDADOR] chequeo subconcepto_sin_respuesta no evaluado",
                exc_info=True,
            )

    # 4-quinquies. Placeholder dentro de una fórmula (Ronda 27): Groq produjo
    # "(el valor objetado consignado en el expediente - 10% = el valor
    # objetado consignado en el expediente)" — la frase neutra anti-invención
    # usada como operando de una ecuación sin sentido.
    _FRASES_NEUTRAS_FORMULA = (
        "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE",
        "EL VALOR INDICADO EN EL EXPEDIENTE",
        "EL CUPS DE LA FACTURA",
    )
    for _fn in _FRASES_NEUTRAS_FORMULA:
        _fn_re = re.escape(_fn)
        if (
            re.search(_fn_re + r"\s*[-−+*/=]\s*[\d$%(]", arg_up)
            or re.search(r"[\d$%)]\s*[-−+*/=]\s*" + _fn_re, arg_up)
            or re.search(_fn_re + r"\s*[-−+*/=]\s*" + _fn_re, arg_up)
        ):
            defectos.append(
                {
                    "regla": "placeholder_en_formula",
                    "mensaje": (
                        f'La frase neutra "{_fn.title()}" aparece como operando de una '
                        "fórmula/ecuación — texto sin sentido para la EPS."
                    ),
                    "sugerencia": (
                        "Si no tienes las cifras exactas, describe la operación en prosa "
                        "('aplicando el descuento pactado del 10% sobre la tarifa SOAT') "
                        "sin ecuaciones con frases genéricas."
                    ),
                }
            )
            break
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_DEFECTOS_1}


def detectar_defectos_criticos(
    dictamen_xml: str,
    *,
    codigo_glosa: str = "",
    valor_objetado: Optional[str] = None,
    tiene_contrato: bool = False,
    valor_facturado: Optional[str] = None,
    es_ratificacion: bool = False,
    es_extemporanea: bool = False,
    codigo_respuesta: str = "",
    texto_glosa: str = "",
    codigos_validos_extra: Optional[list] = None,
    evidencia: Optional[str] = None,
    documento_que_precisa: str = "",
    regla_del_caso: bool = False,
    eps: str = "",
) -> list[dict]:
    """Detecta defectos CRÍTICOS que justifican retry de la IA.

    `documento_que_precisa` y `regla_del_caso` (revisión en contra del 13-10):
    lo que la entidad ya precisó. Con eso, el pedido de los soportes no
    afirmados dice lo mismo que el system prompt del caso
    (`glosa_ia_prompts.como_ofrecer_el_soporte`).

    Cada defecto retorna un dict con:
      regla: id corto
      mensaje: descripción legible
      sugerencia: cómo arreglarlo en el reintento

    Filosofía:
      - solo defectos que el LLM PUEDE corregir si se le indica
      - no incluye warnings "soft" (longitud, mayúsculas) que no
        afectan utilidad legal
      - resultado vacío [] significa que el dictamen es usable
      - email_contacto NO se exige en defensas normales (directiva
        Yesid mayo 2026): solo para RATIFICADAS / EXTEMPORÁNEAS.

    `evidencia` (20-08-2026) es el texto que la IA tuvo a la vista para
    redactar: contexto de los PDF más el texto de la glosa. Sirve para el
    check 11 (folios inventados). Si no se pasa, ese check no corre — sin
    saber qué leyó la IA no se puede afirmar que inventó nada.
    """
    defectos: list[dict] = []
    if not dictamen_xml or not dictamen_xml.strip():
        return [
            {
                "regla": "vacio",
                "mensaje": "La respuesta de la IA está vacía.",
                "sugerencia": "Genera el dictamen completo en el formato XML del contrato.",
            }
        ]

    # 1. Tag <argumento> obligatorio
    arg = _extraer_argumento_xml(dictamen_xml)
    if arg is None:
        defectos.append(
            {
                "regla": "sin_argumento",
                "mensaje": "Falta el tag <argumento>...</argumento>.",
                "sugerencia": (
                    "Incluye obligatoriamente <argumento>...</argumento> "
                    "con el dictamen completo en MAYÚSCULAS."
                ),
            }
        )
        return defectos  # sin argumento, los demás checks no aplican

    if len(arg) < 80:
        defectos.append(
            {
                "regla": "argumento_vacio",
                "mensaje": "El tag <argumento> tiene menos de 80 caracteres.",
                "sugerencia": "Redacta el dictamen completo según las reglas del system prompt.",
            }
        )
        return defectos

    # Fase 2b: movido tal cual a `_defectos_el_inicio_el_correo_y_las_frases`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _defectos_1 = _defectos_el_inicio_el_correo_y_las_frases(
        arg=arg,
        codigos_validos_extra=codigos_validos_extra,
        defectos=defectos,
        es_extemporanea=es_extemporanea,
        es_ratificacion=es_ratificacion,
        texto_glosa=texto_glosa,
    )
    arg_up = _defectos_1["arg_up"]
    if _defectos_1["frase"] is not _NO_EXISTE:
        frase = _defectos_1["frase"]

    # Fase 2b: movido tal cual a `_defectos_la_fuga_las_citas_y_la_plata`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _defectos_2 = _defectos_la_fuga_las_citas_y_la_plata(
        arg=arg,
        arg_up=arg_up,
        codigo_glosa=codigo_glosa,
        defectos=defectos,
        eps=eps,
        tiene_contrato=tiene_contrato,
        valor_facturado=valor_facturado,
        valor_objetado=valor_objetado,
        frase=locals().get("frase", _NO_EXISTE),
    )

    # Fase 2b: movido tal cual a `_defectos_la_longitud_y_lo_que_no_esta`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _defectos_3 = _defectos_la_longitud_y_lo_que_no_esta(
        arg=arg,
        defectos=defectos,
        documento_que_precisa=documento_que_precisa,
        evidencia=evidencia,
        regla_del_caso=regla_del_caso,
    )

    return defectos


# ── 08-10-2026: lo grave de la revisión de citas, para el reintento ───────
# La batería de verdad del 08-10 (D7) dejó 42 NO LISTO de 78, 32 por citas que
# la IA puso entre comillas como si fueran de una norma y no lo son («LA
# HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL»). La orden
# del prompt no alcanzó. Decisión de Yesid del 08-10: lo que el revisor de citas
# encuentra grave se le devuelve a la IA una vez, con la lista, en el mismo
# reintento de `detectar_defectos_criticos`. Si vuelve a inventar, el escrito
# queda NO LISTO como hoy: el motor no vuelve paráfrasis la cita falsa
# (decisión del 07-10).
_QUITAR_LA_CITA = (
    "Quita esa cita. No repitas ese texto, ni entre comillas ni sin ellas: no es "
    "de la norma ni del contrato. Si necesitas esa norma, nómbrala y di con tus "
    "palabras solo lo que de verdad dispone. Entre comillas va solo texto copiado "
    "al pie de la letra del bloque NORMATIVA CON TEXTO LITERAL o del bloque "
    "[CLÁUSULAS LITERALES DEL CONTRATO]."
)
# 13-10-2026 (batería 9c39ebc3, N19-1). Cuando la cita SÍ empieza con el texto
# literal que el motor le dio y se aparta más adelante, decirle que «no está en
# ninguna norma» es falso, y la IA no sabía qué arreglar: la cita del aviso va
# cortada a 140 letras y lo que se apartaba estaba al final. A esas se les dice
# dónde se aparta (el `detalle` del revisor) y que copie exacto o quite las
# comillas, como manda la regla D7 del 08-10.
_COPIAR_EXACTO_O_SIN_COMILLAS = (
    "Copia ese texto exacto, palabra por palabra, del bloque NORMATIVA CON TEXTO "
    "LITERAL o del bloque [CLÁUSULAS LITERALES DEL CONTRATO], y cierra las "
    "comillas donde termina lo copiado (puedes recortarlo con «…»). Lo que no "
    "está en esos bloques no va entre comillas: si no lo puedes copiar exacto, "
    "quita las comillas y di con tus palabras solo lo que de verdad dispone."
)
_NO_AFIRMAR_EL_SOPORTE = (
    "En este análisis no se leyó ese soporte. Quita la afirmación y redacta sin "
    "afirmar lo que contiene: "
)


def _como_ofrecer(regla_del_caso: bool, documento_que_precisa: str, sin_precisar: str) -> str:
    """El final del pedido, igual que el system prompt del caso (revisión en contra
    del 13-10, R1-04: el segundo intento pedía «que precise» y «la carga de la
    prueba» donde el prompt dice «no le pidas precisarlo» o trae la REGLA DE ESTE
    CASO)."""
    from app.services.glosa_ia_prompts import como_ofrecer_el_soporte

    return como_ofrecer_el_soporte(regla_del_caso, documento_que_precisa, sin_precisar)


def _fundamenta_y_ofrece(
    regla_del_caso: bool, documento_que_precisa: str, sin_precisar: str
) -> str:
    """«Fundamenta en…» y cómo se ofrece el soporte. Con la REGLA DE ESTE CASO (el
    cobro doble o las cantidades) sin la carga de la prueba: la regla lo prohíbe
    (MG-01). En lo demás la carga se queda (P-53, sin decidir)."""
    carga = "" if regla_del_caso else " y la carga de la prueba"
    return (
        f"Fundamenta en el contrato, la normativa{carga}; "
        + _como_ofrecer(regla_del_caso, documento_que_precisa, sin_precisar)
        + "."
    )


# 13-10-2026 (batería 9c39ebc3, N14; decisión de Yesid: «Sí, también el RIPS»).
# La glosa del RIPS ya dice qué campo objeta: pedirle que precise no le dice a la
# IA qué escribir. La salida aprobada el 30-09 es ofrecer el documento sin
# afirmar su contenido.
_NO_AFIRMAR_EL_RIPS = (
    "En este análisis no se leyó el RIPS. Quita esa afirmación: no digas qué dice el "
    "RIPS (ni su estructura, ni sus campos, ni lo que registra). Ofrece el RIPS de la "
    "factura para que la entidad lo verifique, sin decir qué contiene."
)


def defectos_de_la_revision_de_citas(
    respuesta_ia: str,
    *,
    eps: str = "",
    evidencia: Optional[str] = None,
    documentos_recibidos: Optional[set[str]] = None,
    documento_que_precisa: str = "",
    regla_del_caso: bool = False,
    texto_glosa: Optional[str] = None,
) -> list[dict]:
    """Los hallazgos graves (ALTA) del revisor de citas, como defectos del reintento.

    `documento_que_precisa` y `regla_del_caso`: ver `detectar_defectos_criticos`.

    Revisa solo el argumento que escribió la IA, con lo mismo que usa la
    revisión final: la evidencia que la IA tuvo a la vista y los soportes que
    de verdad recibió. Sin la fecha del servicio, la norma derogada sale como
    aviso y no gasta un reintento. Si el revisor falla, no hay defectos: nunca
    se inventa uno.
    """
    argumento = _extraer_argumento_xml(respuesta_ia or "") or (respuesta_ia or "")
    if not argumento.strip():
        return []
    try:
        from app.services.citation_verifier import verificar_citas

        reporte = verificar_citas(
            argumento,
            eps=eps,
            evidencia=evidencia,
            documentos_recibidos=documentos_recibidos,
            # P-66 (09-12-2026): lo que copia de la glosa no es cita falsa.
            texto_glosa=texto_glosa,
        )
    except Exception as e:  # noqa: BLE001 — sin revisión, el reintento sigue como antes
        logger.debug(f"[REINTENTO-CITAS] revisión de citas no disponible: {e}")
        return []
    defectos: list[dict] = []
    vistos: set[tuple[str, str]] = set()
    for i in (reporte or {}).get("issues") or []:
        if not isinstance(i, dict) or str(i.get("severidad", "")).upper() != "ALTA":
            continue
        tipo = str(i.get("tipo") or "HALLAZGO").upper()
        cita = re.sub(r"\s+", " ", str(i.get("cita") or "")).strip()[:300]
        if (tipo, cita) in vistos:
            continue
        vistos.add((tipo, cita))
        detalle = re.sub(r"\s+", " ", str(i.get("detalle") or "")).strip()
        if tipo == "CITA_LITERAL_FALSA" and (
            # La cita copia una norma o una cláusula y se aparta en algún punto:
            # el revisor lo marca con esta forma, o explica dónde («La cita
            # copia…», «La cita coincide con… hasta…», «La cita no sigue igual…»).
            i.get("forma") == "final_que_no_esta_en_la_norma" or detalle.startswith("La cita ")
        ):
            mensaje = (
                "Pusiste entre comillas un texto que no copia al pie de la letra la "
                f"norma o la cláusula que se te entregó: {cita}. {detalle}"
            )
            sugerencia = _COPIAR_EXACTO_O_SIN_COMILLAS
        elif tipo == "CITA_LITERAL_FALSA":
            mensaje = (
                "Pusiste entre comillas un texto que no está en ninguna norma ni "
                f"cláusula que se te entregó: {cita}"
            )
            sugerencia = _QUITAR_LA_CITA
        elif tipo == "AFIRMACION_SIN_SOPORTE" and i.get("documento") == "rips":
            mensaje = f"Afirmas lo que dice el RIPS, que no recibiste: «{cita}»"
            sugerencia = _NO_AFIRMAR_EL_RIPS
        elif tipo == "AFIRMACION_SIN_SOPORTE":
            mensaje = f"Afirmas lo que dice un documento clínico que no recibiste: «{cita}»"
            sugerencia = (
                _NO_AFIRMAR_EL_SOPORTE
                + _como_ofrecer(
                    regla_del_caso,
                    documento_que_precisa,
                    "pide a la entidad que precise qué echa de menos",
                )
                + "."
            )
        else:
            mensaje = f"La revisión de citas encontró un error grave en «{cita}»: {detalle}"
            sugerencia = str(i.get("sugerencia") or "Corrígelo o quítalo.")
        defectos.append(
            {
                "regla": f"revision_de_citas_{tipo.lower()}",
                "mensaje": mensaje,
                "sugerencia": sugerencia,
            }
        )
    return defectos


def construir_instruccion_retry(defectos: list[dict]) -> str:
    """Construye el bloque a anexar al user_prompt para el reintento.

    Reemplaza la respuesta anterior y le indica a la IA exactamente
    qué corregir.
    """
    if not defectos:
        return ""
    partes = [
        "",
        "═══ TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS — REGENERA EL DICTAMEN COMPLETO ═══",
        "",
        "Detectamos los siguientes problemas que DEBES corregir:",
        "",
    ]
    for i, d in enumerate(defectos, 1):
        partes.append(f"{i}. ❌ {d['mensaje']}")
        if d.get("sugerencia"):
            partes.append(f"   ✅ {d['sugerencia']}")
    partes.append("")
    partes.append(
        "Genera de nuevo el dictamen completo en el formato XML "
        "(<paciente>, <servicio>, <contrato>, <tarifa>, <normas_clave>, "
        "<argumento>) corrigiendo TODO lo anterior. Ningún texto fuera "
        "de los tags."
    )
    return "\n".join(partes)


def resumen_defectos(defectos: list[dict]) -> dict:
    """Para logging/observabilidad."""
    return {
        "total": len(defectos),
        "reglas": [d["regla"] for d in defectos],
    }
