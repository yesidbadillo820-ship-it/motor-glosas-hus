"""
clausulas_anti_rebatimiento.py — Pre-anulación de contra-argumentos EPS típicos
==============================================================================
Cuando una EPS recibe una respuesta a glosa, típicamente responde con
contra-argumentos predecibles. Este módulo pre-anula los más comunes.

Uso:
    from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo
    extra = clausulas_para_codigo("TA0801")  # → "SIN QUE SEA ADMISIBLE..."
"""

import re

# Contra-argumentos típicos EPS y cláusula de pre-anulación por tipo de glosa.
# 13-10-2026 (revisión en contra de la batería 9c39ebc3, R1-15): la historia
# clínica ya no se llama «PLENA PRUEBA» (SO y CL), sino «PRUEBA DOCUMENTAL
# IDÓNEA», como manda la regla 8.quaterdecies (d) del system prompt.
# 14-10-2026 (batería b5dd0fd1, H14): y esa calificación ya no va pegada a la
# Res. 1995 («… IDÓNEA (RES. 1995/1999)», «EL VALOR PROBATORIO QUE LE CONFIERE»):
# su art. 1 solo define la historia clínica, y la IA le atribuía lo otro.
# 14-10-2026 (N09-A y CON-05): la réplica de urgencias ya no cita el art. 20 del
# Decreto 4747, que es el del RIPS.
CLAUSULAS_POR_TIPO: dict[str, list[dict]] = {
    "TA": [
        {
            "contra": "La EPS aduce 'interpretación del manual tarifario' para justificar el descuento.",
            "preanulacion": "SIN QUE SEA ADMISIBLE ADUCIR INTERPRETACIÓN UNILATERAL DEL MANUAL TARIFARIO EN VÍA DE GLOSA, PUES ELLO CONTRAVIENE EL PRINCIPIO DE BUENA FE CONTRACTUAL (ART. 871 C.COMERCIO) Y LA FUERZA VINCULANTE DEL CONTRATO (ART. 1602 C.CIVIL).",
        },
        {
            "contra": "La EPS argumenta que el descuento aplicado está 'alineado con el IPC o los indicadores del sector'.",
            "preanulacion": "EL IPC O CUALQUIER INDICADOR MACROECONÓMICO CONSTITUYE MERO REFERENTE QUE NO OBLIGA A LA IPS A REDUCIR TARIFAS CONTRACTUALMENTE PACTADAS.",
        },
        {
            "contra": "La EPS pretende aplicar una tarifa sustitutiva no pactada en el contrato.",
            "preanulacion": "LA SUSTITUCIÓN DE LA TARIFA PACTADA POR OTRA DISTINTA REQUIERE ACUERDO MODIFICATORIO ENTRE LAS PARTES, NO SIENDO PROCEDENTE SU IMPOSICIÓN UNILATERAL EN VÍA DE GLOSA.",
        },
    ],
    "SO": [
        {
            "contra": "La EPS alega que los soportes 'no son legibles' o 'no son suficientes'.",
            "preanulacion": "SIN QUE SEA ADMISIBLE RECHAZAR SOPORTES QUE OBRAN EN EL EXPEDIENTE INSTITUCIONAL BAJO ARGUMENTOS DE LEGIBILIDAD O FORMATO, PUES LA HISTORIA CLÍNICA, QUE LA RESOLUCIÓN 1995 DE 1999 DEFINE COMO DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA, ES PRUEBA DOCUMENTAL IDÓNEA.",
            "afirma_soportes": True,
        },
        {
            "contra": "La EPS exige soportes adicionales no contemplados en la Res. 2284/2023.",
            "preanulacion": "LOS SOPORTES EXIGIBLES A LA IPS SON TAXATIVAMENTE LOS SEÑALADOS EN LA RESOLUCIÓN 2284 DE 2023 (MANUAL ÚNICO DE GLOSAS), NO SIENDO ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA NORMATIVAMENTE.",
            # 13-10-2026 (batería 9c39ebc3; decisión de Yesid: «Quitar el
            # empuje»): solo si lo que pide la entidad NO está en la lista del
            # anexo de ese servicio (ver `clausulas_para_codigo`).
            "niega_exigibilidad": True,
        },
    ],
    "AU": [
        {
            "contra": "La EPS alega que 'no se solicitó autorización previa' pese a ser urgencia.",
            "preanulacion": "LA AUTORIZACIÓN PREVIA NO CONSTITUYE REQUISITO LEGAL EN LA ATENCIÓN DE URGENCIAS (ART. 168 LEY 100/1993), SIENDO LA SOLA CONFIGURACIÓN DEL HECHO VITAL LA QUE ACTIVA LA COBERTURA OBLIGATORIA.",
        },
        {
            "contra": "La EPS argumenta que 'el paciente debió ser remitido a red contratada'.",
            "preanulacion": "NO PUEDE TRASLADARSE A LA IPS LA CARGA DE UN TRÁMITE ADMINISTRATIVO PROPIO DE LA ENTIDAD PAGADORA CUANDO LA CONDICIÓN DEL PACIENTE EXIGE ATENCIÓN INMEDIATA E INDIVISIBLE.",
        },
    ],
    "CO": [
        {
            "contra": "La EPS alega que 'el servicio está excluido del PBS'.",
            "preanulacion": "LAS EXCLUSIONES DEL PLAN DE BENEFICIOS SON TAXATIVAS SEGÚN EL ARTÍCULO 15 DE LA LEY 1751 DE 2015 Y DEBEN ESTAR EXPRESAMENTE LISTADAS, NO SIENDO ADMISIBLE UNA INTERPRETACIÓN RESTRICTIVA.",
        },
        {
            "contra": "La EPS traslada a la IPS la gestión ante ADRES de servicios no PBS.",
            "preanulacion": "LA GESTIÓN DE SERVICIOS NO INCLUIDOS EN EL PBS ANTE LA ADRES ES RESPONSABILIDAD EXCLUSIVA DE LA ENTIDAD PAGADORA CONFORME AL DECRETO 780 DE 2016, NO SIENDO PROCEDENTE SU TRASLADO A LA IPS.",
        },
    ],
    "CL": [
        {
            "contra": "La EPS sostiene que 'el procedimiento no era pertinente según guía clínica'.",
            "preanulacion": "NO SIENDO PROCEDENTE SUSTITUIR EL CRITERIO DEL MÉDICO TRATANTE POR UNA REVISIÓN ADMINISTRATIVA QUE NO EXAMINÓ AL PACIENTE (ART. 17 LEY 1751/2015), LA AUDITORÍA DEBE APORTAR CONTRADICCIÓN CIENTÍFICA CON SUSTENTO CLÍNICO EQUIVALENTE.",
        },
        {
            "contra": "La EPS alega 'falta de indicación clínica' pese a la historia clínica.",
            "preanulacion": "LA HISTORIA CLÍNICA, QUE LA RESOLUCIÓN 1995 DE 1999 DEFINE COMO DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA, DOCUMENTA LA INDICACIÓN CLÍNICA Y ES PRUEBA DOCUMENTAL IDÓNEA, NO SIENDO ADMISIBLE DESCONOCERLA POR REVISIÓN DOCUMENTAL ADMINISTRATIVA.",
            "afirma_soportes": True,
        },
    ],
    "PE": [
        {
            "contra": "La EPS sostiene que 'el procedimiento no era pertinente según guía clínica'.",
            "preanulacion": "NO SIENDO PROCEDENTE SUSTITUIR EL CRITERIO DEL MÉDICO TRATANTE POR UNA REVISIÓN ADMINISTRATIVA QUE NO EXAMINÓ AL PACIENTE (ART. 17 LEY 1751/2015).",
        },
    ],
    "FA": [
        {
            "contra": "La EPS alega que el servicio 'está incluido en paquete' o 'duplicado'.",
            "preanulacion": "SIN QUE SEA ADMISIBLE SUBSUMIR EL SERVICIO FACTURADO EN UN PAQUETE CONTRACTUAL QUE NO LO CONTEMPLA, PUES LA NATURALEZA DEL CUPS FACTURADO Y LA HISTORIA CLÍNICA (RES. 1995/1999) ACREDITAN SU INDEPENDENCIA.",
            "afirma_soportes": True,
        },
        # 28-10-2026: aquí iba «LA CIRCULAR 030 DE 2013 APLICA TAXATIVAMENTE A
        # ERRORES FORMALES SUBSANABLES…». Esa circular es de aclaración de
        # cartera y no dice nada de errores formales (texto oficial, normograma
        # de la Supersalud). Se quitó sin reemplazo: no hay norma verificada que
        # diga eso. Lo mismo con el final de la primera cláusula SO.
    ],
    "IN": [
        {
            "contra": "La EPS argumenta que 'los insumos estaban incluidos en el procedimiento'.",
            "preanulacion": "LOS INSUMOS INHERENTES AL ACTO MÉDICO SE FACTURAN CONFORME AL COSTO DE ADQUISICIÓN MÁS PORCENTAJE ADMINISTRATIVO PACTADO (DEC. 780/2016; ART. 871 C.COMERCIO), SIENDO IMPROCEDENTE SUBSUMIRLOS SIN SOPORTE CONTRACTUAL EXPRESO.",
        },
    ],
    "ME": [
        {
            "contra": "La EPS alega que 'el medicamento es No PBS y debe gestionarse por otra vía'.",
            "preanulacion": "LA GESTIÓN DE MEDICAMENTOS NO PBS ANTE LA ADRES ES RESPONSABILIDAD DE LA ENTIDAD PAGADORA (DEC. 780/2016), SIN QUE PUEDA TRASLADARSE A LA IPS QUE DISPENSÓ EN CUMPLIMIENTO DE LA PRESCRIPCIÓN MÉDICA.",
        },
        {
            "contra": "La EPS dice que 'no se aportó evidencia de necesidad clínica'.",
            "preanulacion": "LA FÓRMULA MÉDICA EXPEDIDA POR EL MÉDICO TRATANTE EN EJERCICIO DE SU AUTONOMÍA PROFESIONAL (ART. 17 LEY 1751/2015) ES EVIDENCIA SUFICIENTE DE LA NECESIDAD CLÍNICA, NO SIENDO EXIGIBLE DOCUMENTACIÓN ADICIONAL A LA EXPRESAMENTE ESTABLECIDA EN LA RES. 2284/2023.",
            "afirma_soportes": True,
        },
    ],
}


# CLAUSULAS TRANSVERSALES (aplican a cualquier tipo de glosa)
CLAUSULAS_TRANSVERSALES = [
    "LA INTERPRETACIÓN RESTRICTIVA DEL CONTRATO EN PERJUICIO DEL PRESTADOR DE SERVICIOS, SIN SOPORTE DOCUMENTAL EXPRESO, CONTRAVIENE EL PRINCIPIO DE BUENA FE CONTRACTUAL CONSAGRADO EN EL ARTÍCULO 871 DEL CÓDIGO DE COMERCIO.",
    "NO RESULTA PROCEDENTE QUE LA ENTIDAD PAGADORA MODIFIQUE UNILATERALMENTE LOS CRITERIOS DE RECONOCIMIENTO ECONÓMICO SIN ACUERDO MODIFICATORIO FORMAL ENTRE LAS PARTES.",
    "EL SILENCIO DE LA ENTIDAD PAGADORA DENTRO DEL PLAZO ESTABLECIDO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 OPERA A FAVOR DEL PRESTADOR, GENERANDO EL LEVANTAMIENTO TÁCITO DE LA OBJECIÓN.",
]


def clausulas_transversales(max_n: int = 1) -> list[str]:
    """Retorna cláusulas transversales aplicables a cualquier glosa."""
    return CLAUSULAS_TRANSVERSALES[:max_n]


# ── Bifurcación AU (12-jun-2026, ronda 2) ───────────────────────────────
# Evidencia de producción: glosa "TA0201, SO0601, AU0301 ... sin autorización
# previa para procedimiento PROGRAMADO" salió con "LA ATENCIÓN DE URGENCIAS,
# COMO LA PRESTADA, NO REQUIERE AUTORIZACIÓN PREVIA" — la IA copió la
# cláusula AU de urgencias que este módulo inyectaba SIN mirar el supuesto
# fáctico, pisando la bifurcación del SYSTEM_AU (PR #103). La misma regla
# del system aplica aquí: urgencias SOLO si consta en el texto de la glosa.
_PAT_AU_URGENCIAS = re.compile(
    r"URGENCIA|URGENTE|EMERGENCIA|TRIAGE|C[ÓO]DIGO\s+AZUL|REANIMACI[ÓO]N|\bRCP\b",
    re.IGNORECASE,
)
_PAT_AU_ELECTIVO = re.compile(
    r"PROGRAMAD[OA]|ELECTIV[OA]|AMBULATORI[OA]",
    re.IGNORECASE,
)

# Cláusulas AU para el supuesto ELECTIVO/desconocido (caso B del SYSTEM_AU):
# silencio administrativo positivo + la autorización como trámite del
# pagador, NUNCA la afirmación de que la atención fue de urgencias.
_CLAUSULAS_AU_ELECTIVO: list[dict] = [
    {
        "contra": "La EPS alega 'falta de autorización previa' en servicio electivo/programado.",
        "preanulacion": (
            "LA FALTA DE RESPUESTA OPORTUNA DE LA ENTIDAD PAGADORA A LA SOLICITUD DE "
            "AUTORIZACIÓN, EN LOS PLAZOS DE LA RESOLUCIÓN 2284 DE 2023, CONFIGURA "
            "AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO POSITIVO, SIN QUE LA "
            "FALTA DE AUTORIZACIÓN EXIMA DEL PAGO DEL SERVICIO EFECTIVAMENTE PRESTADO "
            "CON PERTINENCIA MÉDICA."
        ),
    },
    {
        "contra": "La EPS traslada a la IPS el trámite administrativo de autorización.",
        "preanulacion": (
            "NO PUEDE TRASLADARSE A LA IPS LA CARGA DE UN TRÁMITE ADMINISTRATIVO PROPIO "
            "DE LA ENTIDAD PAGADORA: LA AUTORIZACIÓN ES UN TRÁMITE ENTRE PAGADOR Y "
            "AFILIADO, NO UNA CONDICIÓN DE EXISTENCIA DE LA PRESTACIÓN, POR LO QUE "
            "CORRESPONDE VERIFICAR EL TRÁMITE EN LOS SISTEMAS DE LA ENTIDAD ANTES DE "
            "RATIFICAR."
        ),
    },
]


# 25-09-2026, decisión de Yesid tras el AU0601 de la HUS0000538275 (GL-4639).
# La cláusula del silencio administrativo positivo se le ofrecía a la IA en
# toda glosa AU que no fuera de urgencias. La IA la escribía («…SE ACTIVÓ LA
# AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO POSITIVO») sin un solo dato de la
# solicitud, y la red del motor que borra esa afirmación la partía a pedazos.
# El módulo AU del prompt ya lo decía: el silencio administrativo va «SOLO si
# el caso trae datos de la solicitud». Ahora la cláusula solo se ofrece si la
# glosa habla de la solicitud de autorización; la otra cláusula del supuesto B
# (el trámite es del pagador) se sigue ofreciendo siempre.
_PAT_HAY_DATOS_DE_LA_SOLICITUD = re.compile(
    r"SOLICITUD(?:ES)?\s+DE\s+(?:LA\s+)?AUTORIZACI|AUTORIZACI[ÓO]N\s+SOLICITADA|"
    r"SE\s+SOLICIT[ÓO]\s+(?:LA\s+)?AUTORIZACI|SILENCIO\s+ADMINISTRATIVO",
    re.IGNORECASE,
)


# «SIN SOLICITUD DE AUTORIZACIÓN», «NO SE EVIDENCIA SOLICITUD…», «NO APLICA
# SILENCIO ADMINISTRATIVO» dicen lo contrario: no cuentan (revisión corta del
# 25-09-2026).
_NEGACION_JUSTO_ANTES = re.compile(
    r"\b(?:SIN|NO|NI|NINGUNA|NUNCA|CARECE\s+DE|FALTA\s+DE|AUSENCIA\s+DE|"
    r"INEXISTENCIA\s+DE)\b[^.;]{0,40}$",
    re.IGNORECASE,
)


# Lo que se niega es la RESPUESTA, no la solicitud: eso es justo el dato.
_LA_RESPUESTA_NEGADA = re.compile(
    r"(?:SIN|NO\s+(?:HUBO|SE\s+DIO|DIO|EMITI[ÓO]))\s+(?:NINGUNA\s+)?RESPUESTA|"
    r"NO\s+SE\s+PRONUNCI[ÓO]|NO\s+RESPONDI[ÓO]",
    re.IGNORECASE,
)


def _hay_datos_de_la_solicitud(texto_glosa: str) -> bool:
    """¿La glosa habla de una solicitud de autorización (y no para negarla)?"""
    for m in _PAT_HAY_DATOS_DE_LA_SOLICITUD.finditer(texto_glosa or ""):
        ventana = texto_glosa[max(0, m.start() - 60) : m.start()]
        # Lo que manda es la negación más cercana a la solicitud: se mira
        # después de la última «respuesta negada» («NO SE DIO RESPUESTA PORQUE
        # NO EXISTE SOLICITUD» sigue negando la solicitud; 3.ª revisión).
        ultima = None
        for ultima in _LA_RESPUESTA_NEGADA.finditer(ventana):
            pass
        if ultima:
            ventana = ventana[ultima.end() :]
        if not _NEGACION_JUSTO_ANTES.search(ventana):
            return True
    return False


def _clausulas_au_segun_supuesto(texto_glosa: str) -> list[dict]:
    """Bifurcación del SYSTEM_AU aplicada a las cláusulas anti-rebatimiento.

    (A) URGENCIAS consta en el texto Y no se declara programado/electivo →
        cláusulas AU clásicas (urgencia vital, Art. 168 Ley 100).
    (B) Electivo declarado, o supuesto desconocido (texto vacío) → PROHIBIDO
        afirmar urgencias: cláusulas de silencio administrativo positivo.
    """
    t = texto_glosa or ""
    es_urgencias = bool(_PAT_AU_URGENCIAS.search(t)) and not _PAT_AU_ELECTIVO.search(t)
    if es_urgencias:
        return CLAUSULAS_POR_TIPO.get("AU", [])
    if _hay_datos_de_la_solicitud(t):
        return _CLAUSULAS_AU_ELECTIVO
    return [c for c in _CLAUSULAS_AU_ELECTIVO if "SILENCIO" not in c["preanulacion"]]


def clausulas_para_codigo(
    codigo: str,
    max_clausulas: int = 2,
    texto_glosa: str = "",
    sin_soportes: bool = False,
    lo_que_pide_es_exigible: bool = False,
) -> list[str]:
    """Retorna las cláusulas anti-rebatimiento aplicables a un código de glosa.

    Args:
        codigo: código de glosa (TA0801, AU0301, ...).
        max_clausulas: tope de cláusulas a retornar.
        texto_glosa: texto de la objeción — OBLIGATORIO para que la familia
            AU evalúe el supuesto fáctico (urgencias vs electivo). Si no se
            pasa, AU asume supuesto DESCONOCIDO y usa la defensa electiva
            (la opción conservadora: jamás inventa que fue urgencias).
        sin_soportes: la factura no tiene ningún soporte a la vista
            (`anexos_soportes.aviso_de_expediente_vacio`). Ahí no se ofrecen
            las que afirman que los soportes obran o lo que dice la historia
            clínica (`afirma_soportes`): serían justo lo que el aviso prohíbe
            (30-09-2026, revisión de la GL-4683).
        lo_que_pide_es_exigible: el documento que pide la entidad figura en
            la lista del Anexo 1 de la Res. 1885 de 2024 para ese servicio
            (`anexos_soportes.lo_que_pide_es_exigible`). Ahí no se ofrece la
            que dice que pedirlo es exigir documentación adicional
            (`niega_exigibilidad`): la IA la escribía sobre la orden médica y
            el resultado de un hemograma (13-10-2026, batería 9c39ebc3, N08).
            Desde P-54 (09-12-2026), el prompt lo pasa también cuando el motor
            no SABE que el documento falta en la lista
            (`anexos_soportes.se_sabe_que_no_esta_en_la_lista`).

    Ejemplo:
        clausulas_para_codigo("TA0801", 2)  # → 2 cláusulas TA más relevantes
    """
    prefijo = (codigo or "")[:2].upper()
    if prefijo == "AU":
        cls = _clausulas_au_segun_supuesto(texto_glosa)
    else:
        cls = CLAUSULAS_POR_TIPO.get(prefijo, [])
    if sin_soportes:
        cls = [c for c in cls if not c.get("afirma_soportes")]
    if lo_que_pide_es_exigible:
        cls = [c for c in cls if not c.get("niega_exigibilidad")]
    return [c["preanulacion"] for c in cls[:max_clausulas]]


def todas_las_clausulas() -> dict[str, list[dict]]:
    """Retorna el diccionario completo para consultas."""
    return CLAUSULAS_POR_TIPO
