"""Los anexos técnicos de soportes: lo que el motor SABE y lo que NO.

POR QUÉ EXISTE (15-09-2026). La primera tanda de la mesa de pruebas fueron
cinco glosas de SOPORTES y las cinco se ratificaron. Contra una glosa de
soportes solo gana el soporte, y el documento que dice **cuáles son exigibles**
es un anexo técnico — justamente el único que el motor no tiene cargado.

Peor: tres de esos cinco dictámenes se defendieron diciendo que **cumplían** el
Anexo Técnico 1 de la Resolución 2284 de 2023. El motor afirmó cumplimiento de
una lista que no puede leer. A la entidad le basta abrir el anexo para tumbarlo.

QUÉ HACE ESTE MÓDULO. Dos cosas, y ninguna es inventar el anexo:

1. Dice con honestidad si un anexo está cargado o no (`anexo_cargado`).
2. Cuando esté cargado, entrega qué soportes exige (`soportes_exigidos`).

Mientras no lo esté, el motor tiene PROHIBIDO afirmar que lo cumple — esa
guarda vive en `glosa_service` y consulta a este módulo.

CÓMO SE CARGA. Con el archivo `data/anexos_soportes.json`, que hoy no existe
porque nadie ha transcrito el anexo oficial. Su forma está en
`ESTRUCTURA_ESPERADA`, y `tools/cargar_anexo_soportes.py` lo arma a partir del
listado que entregue el área. No se siembra con contenido de ejemplo a
propósito: un anexo a medias es peor que ninguno, porque se vería cargado.
"""

from __future__ import annotations

import json
import logging
import os
import re
import unicodedata

logger = logging.getLogger(__name__)

_RUTA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "anexos_soportes.json",
)

# Los anexos que deciden una glosa de soportes. La vigencia es la que ya está
# verificada en `normativa_completa.py`; acá solo se registra cuál manda.
ANEXOS_QUE_DECIDEN: dict[str, dict] = {
    "2284-2023-A1": {
        "norma": "Resolución 2284 de 2023",
        "anexo": "Anexo Técnico No. 1",
        "que_contiene": "Los soportes exigibles para cobrar cada tipo de servicio.",
        "vigencia": "Desde el 1 de abril de 2026 (sustituido su anexo por el Anexo 1 de la Res. 1885 de 2024).",
    },
    "1885-2024-A1": {
        "norma": "Resolución 1885 de 2024",
        "anexo": "Anexo 1",
        "que_contiene": "Sustituye el Anexo Técnico 1 de la Resolución 2284 de 2023.",
        "vigencia": "El que rige hoy.",
    },
    "3047-2008-A5": {
        "norma": "Resolución 3047 de 2008",
        "anexo": "Anexo Técnico No. 5",
        "que_contiene": "Los soportes exigibles bajo la norma anterior.",
        "vigencia": "Sólo para servicios prestados ANTES del 1 de abril de 2026.",
    },
}

# La forma que debe tener data/anexos_soportes.json. Se documenta acá para que
# quien transcriba el anexo sepa exactamente qué se espera.
ESTRUCTURA_ESPERADA = {
    "_meta": {
        "fuente": "PDF oficial del anexo (ruta o URL) — de dónde se transcribió",
        "transcrito_por": "quién",
        "fecha": "AAAA-MM-DD",
    },
    "anexos": {
        "1885-2024-A1": {
            "servicios": {
                "<tipo de servicio, p. ej. 'internación'>": [
                    "<soporte exigible 1>",
                    "<soporte exigible 2>",
                ]
            }
        }
    },
}


def _cargar() -> dict:
    if not os.path.exists(_RUTA):
        return {}
    try:
        with open(_RUTA, encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception as e:  # noqa: BLE001 — sin anexo el motor sigue, sólo que sin él
        logger.warning(f"[ANEXOS] {os.path.basename(_RUTA)} no se pudo leer: {e}")
        return {}


def anexo_cargado(clave: str = "1885-2024-A1") -> bool:
    """¿El motor puede leer ese anexo? Hoy, casi con seguridad, no."""
    datos = (_cargar().get("anexos") or {}).get(clave) or {}
    return bool((datos.get("servicios") or {}))


def hay_algun_anexo_cargado() -> bool:
    return any(anexo_cargado(k) for k in ANEXOS_QUE_DECIDEN)


def soportes_exigidos(tipo_servicio: str, clave: str = "1885-2024-A1") -> list[str]:
    """Los soportes que el anexo exige para ese servicio.

    Lista vacía si el anexo no está cargado o si no reconoce el servicio. NUNCA
    se devuelve una lista «probable»: sin el anexo no hay con qué responder.
    """
    if not tipo_servicio:
        return []
    servicios = ((_cargar().get("anexos") or {}).get(clave) or {}).get("servicios") or {}
    clave_norm = str(tipo_servicio).strip().lower()
    for nombre, lista in servicios.items():
        if str(nombre).strip().lower() == clave_norm:
            return [str(x) for x in (lista or [])]
    return []


def aviso_para_el_gestor() -> str:
    """Lo que hay que decirle al auditor mientras el anexo no esté cargado."""
    if hay_algun_anexo_cargado():
        return ""
    faltan = ", ".join(f"{v['norma']} {v['anexo']}" for v in ANEXOS_QUE_DECIDEN.values())
    return (
        "El motor NO tiene cargado ningún anexo técnico de soportes "
        f"({faltan}). Ese es el documento que dice qué soportes son exigibles y "
        "es el que decide una glosa de soportes: mientras no esté, el motor no "
        "puede afirmar que se cumple, sólo relacionar lo que de verdad está en "
        "el expediente."
    )


# ── De qué servicio habla la glosa ───────────────────────────────────────
# 15-09-2026 (mesa de pruebas, tanda 3). El anexo entró al motor pero sólo
# para prohibir: servía para marcar el dictamen cuando la IA juraba cumplir
# una lista que nadie podía leer. La IA seguía sin saber QUÉ exige la norma.
#
# La glosa #2694 lo mostró: el Dispensario exigía «factura de compra y
# cotización avalada por Sanidad Militar» para una microguía. Ese documento NO
# está en el Anexo 1 de la Resolución 1885 de 2024 — es un soporte adicional, y
# exigirlo está prohibido por el artículo 21 del Decreto 4747 de 2007. Ese era
# el argumento que ganaba la glosa, y el motor nunca lo hizo porque no tenía la
# lista delante.
#
# Acá se elige el tipo de servicio SÓLO con señales inequívocas. Si el texto no
# las trae, se devuelve cadena vacía: se prefiere no decir nada a decirle a la
# IA que aplique la lista equivocada (regla 6 del proyecto — no se adivina).
_SENALES_POR_SERVICIO: tuple[tuple[str, tuple[str, ...]], ...] = (
    # El contexto manda sobre la técnica: una microguía usada en cirugía se
    # soporta como cirugía, no como dispositivo ambulatorio.
    (
        "Servicios de internación o procedimientos quirúrgicos",
        (
            "internacion",
            "internación",
            "hospitalizacion",
            "hospitalización",
            "estancia",
            "uci ",
            "cuidado intensivo",
            "cuidado intermedio",
            "quirurgic",
            "quirúrgic",
            "cirugia",
            "cirugía",
            "sala de cirugia",
            "sala de cirugía",
            "sala de partos",
            "cesarea",
            "cesárea",
            "descripcion quirurgica",
            "descripción quirúrgica",
            "acto quirurgico",
            "acto quirúrgico",
        ),
    ),
    (
        "Atención de urgencias",
        ("urgencia", "observacion de urgencias", "observación de urgencias", "triage"),
    ),
    (
        "Consultas y procedimientos odontológicos en la atención ambulatoria",
        ("odontolog", "odontológic"),
    ),
    (
        "Transporte asistencial o no asistencial de personas",
        ("transporte asistencial", "ambulancia", "traslado asistencial"),
    ),
    (
        "Procedimientos de apoyo diagnóstico en la atención ambulatoria",
        (
            "apoyo diagnostico",
            "apoyo diagnóstico",
            "laboratorio clinico",
            "laboratorio clínico",
            "radiolog",
            "tomograf",
            "ecograf",
            "resonancia",
            "patologia",
            "patología",
            "hemograma",
        ),
    ),
    (
        "Procedimientos de complementación terapéutica en la atención ambulatoria",
        (
            "complementacion terapeutica",
            "complementación terapéutica",
            "apoyo terapeutico",
            "apoyo terapéutico",
            "fisioterap",
            "terapia respiratoria",
            "terapia fisica",
            "terapia física",
            "rehabilitacion",
            "rehabilitación",
            "dialisis",
            "diálisis",
        ),
    ),
    (
        "Medicamentos (incluye oxígeno y equipo de administración) y APME de uso ambulatorio",
        ("medicamento", "oxigeno", "oxígeno", "apme"),
    ),
    (
        "Dispositivos médicos (incluye equipo) de uso ambulatorio",
        ("dispositivo medico", "dispositivo médico", "insumo ambulatorio"),
    ),
    (
        "Consultas en la atención ambulatoria, excepto odontología",
        ("consulta externa", "consulta ambulatoria", "consulta especializada"),
    ),
)


def tipo_de_servicio(texto: str) -> str:
    """El tipo de servicio del anexo que corresponde al texto de la glosa.

    Cadena vacía si el texto no trae una señal inequívoca. No se adivina: una
    lista de soportes equivocada en el dictamen es peor que ninguna, porque la
    entidad la usa para ratificar.
    """
    if not texto:
        return ""
    t = str(texto).lower()
    for servicio, senales in _SENALES_POR_SERVICIO:
        if any(s in t for s in senales):
            return servicio
    return ""


def _relacion(items, con_numero=True):
    if con_numero:
        return "\n".join(f"  {i}. {x}" for i, x in enumerate(items, 1))
    return "\n".join(f"  · {x}" for x in items)


def todos_los_soportes_del_anexo(clave: str = "1885-2024-A1") -> list[str]:
    """Todos los documentos que el anexo nombra, sin repetir y en orden.

    Es el universo de lo exigible. Sirve para el caso más común y más caro: la
    entidad pide un documento que NO está en el anexo. Eso se responde sin
    saber de qué tipo de servicio se trata, porque no está para ninguno.
    """
    servicios = ((_cargar().get("anexos") or {}).get(clave) or {}).get("servicios") or {}
    vistos: dict[str, None] = {}
    for lista in servicios.values():
        for x in lista or []:
            vistos.setdefault(str(x), None)
    return list(vistos)


def textos_literales_del_anexo(clave: str = "1885-2024-A1") -> list[str]:
    """Los nombres de los servicios y de los soportes del anexo, uno por uno.

    29-09-2026 (GL-4675). Es texto transcrito del PDF oficial, y el revisor de
    citas lo necesita en su corpus: el texto del 17-09 cita entre comillas el
    nombre de la lista —«SERVICIOS DE INTERNACIÓN O PROCEDIMIENTOS
    QUIRÚRGICOS»—, el revisor no la encontraba en ninguna norma, la marcaba
    como cita inventada y otra red la reescribía «EN LOS TÉRMINOS DE…».

    Van por separado a propósito: pegados, una cita armada con pedazos de dos
    renglones («NO EXIGE: FACTURA DE VENTA EN SALUD, COPIA DE LA HOJA…») pasaba
    por literal (revisión del 29-09). Lista vacía si el anexo no está cargado.
    """
    servicios = ((_cargar().get("anexos") or {}).get(clave) or {}).get("servicios") or {}
    partes: list[str] = []
    for nombre, lista in servicios.items():
        partes.append(str(nombre))
        partes.extend(str(x) for x in (lista or []))
    return partes


_REGLA_DEL_SOPORTE_ADICIONAL = (
    "1. Si el documento que la entidad echa de menos NO figura arriba, ESE es "
    "el argumento principal y va primero: es un SOPORTE ADICIONAL, no es "
    "exigible, y pedirlo está prohibido por el artículo 21 del Decreto 4747 de "
    "2007. Nómbralo con las mismas palabras con que lo pidió la entidad."
)
_REGLA_DEL_SI_APLICA = (
    "2. Si el documento SÍ figura pero dice «si aplica», explica por qué no "
    "aplica a este servicio (no hubo cirugía, no hubo anestesia, no fue "
    "accidente de tránsito) en vez de afirmar que se aportó."
)
_REGLA_DE_NO_ENUMERAR = (
    "3. NO enumeres soportes que no vengan en esta relación: sobran, y le "
    "regalan a la entidad la excusa para pedirlos."
)
_REGLA_SIN_ADJUNTOS = (
    "4. A ESTE ANÁLISIS NO SE LE ADJUNTÓ NINGÚN DOCUMENTO. Tienes PROHIBIDO "
    "escribir que los soportes «obran», «se hallan», «reposan» o «fueron "
    "aportados»: sería certificar ante la entidad algo que nadie abrió, y es el "
    "defecto por el que se cae un dictamen. Escribe qué exige la norma, ofrece "
    "el documento y exige que la entidad precise CUÁL echa de menos — probar la "
    "ausencia le toca a ella."
)
# 13-10-2026 (batería 9c39ebc3): cuando la glosa ya nombra el documento, la
# misma salida que el aviso de expediente vacío (`aviso_de_expediente_vacio`):
# se ofrece por su nombre, sin pedirle a la entidad que precise lo que precisó.
_PIDE_QUE_PRECISE = (
    "ofrece el documento y exige que la entidad precise CUÁL echa de menos — probar la "
    "ausencia le toca a ella."
)


# ── Lo que pide la entidad, contra la lista del servicio ──────────────────
#
# 13-10-2026 (batería 9c39ebc3, N08, N23; decisión de Yesid, respuesta 3:
# «Quitar el empuje y frenar»). La entidad pedía un documento que la lista de
# arriba SÍ trae para ese servicio —la orden médica y el resultado del
# hemograma (apoyo diagnóstico), la epicrisis (internación)— y el escrito le
# contestó que no era exigible: «NO SIENDO IMPERATIVO PRESENTAR ORDEN MÉDICA
# NI RESULTADO DE HEMOGRAMA EN AUSENCIA DE REQUISITO EXPRESO» (N08-3). La IA
# tenía la lista delante, y en el mismo prompt el argumento «NO SIENDO
# ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL», que entraba en toda glosa SO.
#
# Lo que sigue empareja las palabras de la entidad («ORDEN MEDICA») con los
# renglones del anexo («Copia de la orden o prescripción facultativa»). Es un
# dato y es conservador: solo cuenta lo que empareja con seguridad. Lo que no
# empareja no cuenta, y entonces ni se quita el argumento ni se frena el
# escrito: queda como antes. Se usa la misma lista que ve la IA (la del
# servicio de `tipo_de_servicio`); sin servicio no se decide nada.
def _mayusculas_sin_tildes(texto: str) -> str:
    """El texto en mayúsculas y sin tildes, letra por letra: cada posición sigue
    siendo la del original, para devolver la frase tal como la escribió la IA."""
    salida = []
    for c in texto or "":
        base = "".join(
            x for x in unicodedata.normalize("NFD", c) if unicodedata.category(x) != "Mn"
        ).upper()
        salida.append(base if len(base) == 1 else c)
    return "".join(salida)


# Lo que es un apoyo diagnóstico, para la lectura o la interpretación: «LECTURA
# DE LA RADIOGRAFÍA» sí, «UNA LECTURA DEL CONTRATO» no.
_DE_UN_APOYO_DX = (
    r"\s+DEL?\s+(?:LA\s+|EL\s+|LOS\s+|LAS\s+)?(?:RESULTADO|ESTUDIO|EXAMEN|PROCEDIMIENTO|APOYO"
    r"|AYUDA|IMAGEN|RADIOGRAF|RADIOLOG|ECOGRAF|TOMOGRAF|RESONANCIA|PARACLINIC|LABORATORIO"
    r"|PATOLOG|HEMOGRAMA|ELECTROCARDIOGRAMA|BIOPSIA|CULTIVO)"
)

# (documento, cómo lo escriben la entidad y el escrito, cómo lo nombra el anexo).
# Del lado del anexo, cada patrón dice si el documento va DENTRO de otro (la
# interpretación que se escribe en la epicrisis): figura, pero no como
# documento aparte. Los renglones son los de `data/anexos_soportes.json`.
_DOCUMENTOS_DEL_ANEXO: tuple[
    tuple[str, re.Pattern[str], tuple[tuple[re.Pattern[str], bool], ...]], ...
] = (
    (
        "orden",
        re.compile(
            r"\bORDEN(?:ES)?\s+(?:MEDICAS?|DEL?\s+MEDICO|DE\s+(?:SERVICIO|LABORATORIO"
            r"|EXAMEN(?:ES)?|PROCEDIMIENTO))\b|\bPRESCRIPCION(?:ES)?\s+(?:MEDICAS?|FACULTATIVAS?)\b"
            r"|\bFORMULA\s+MEDICA\b|\bORDEN\s+O\s+PRESCRIPCION\b"
        ),
        ((re.compile(r"\bORDEN O PRESCRIPCION FACULTATIVA\b"), False),),
    ),
    (
        "resultado",
        re.compile(
            r"(?<!COMO )\bRESULTADOS?\b(?!\s+DE\s+LA\s+(?:AUDITORIA|GLOSA|REVISION|CONCILIACION"
            r"|VERIFICACION))|\b(?:LECTURAS?|INTERPRETACION(?:ES)?|INFORMES?)" + _DE_UN_APOYO_DX
        ),
        (
            (
                re.compile(
                    r"^COPIA DE LOS RESULTADOS O INTERPRETACION DE LOS PROCEDIMIENTOS DE APOYO "
                    r"DIAGNOSTICO\b"
                ),
                False,
            ),
            (
                re.compile(
                    r"^INTERPRETACION DE LOS (?:PROCEDIMIENTOS DE APOYO DIAGNOSTICO"
                    r"|APOYOS DIAGNOSTICOS)\b"
                ),
                True,
            ),
        ),
    ),
    (
        "epicrisis",
        re.compile(r"\bEPICRISIS\b"),
        ((re.compile(r"^COPIA DE(?:L| LA) [^,]*\bEPICRISIS\b"), False),),
    ),
    (
        "hoja de atención de urgencias",
        re.compile(
            r"\bHOJA\s+DE\s+(?:LA\s+)?ATENCION\s+(?:INICIAL\s+)?DE\s+(?:LAS?\s+)?URGENCIAS?\b"
            r"|\bHOJA\s+DE\s+URGENCIAS?\b"
        ),
        ((re.compile(r"^COPIA DE LA HOJA DE ATENCION DE URGENCIAS?\b"), False),),
    ),
    (
        "hoja de administración de medicamentos",
        re.compile(
            r"\b(?:HOJA|REGISTRO)\s+DE\s+(?:ADMINISTRACION|APLICACION)\s+DE\s+(?:LOS\s+)?"
            r"MEDICAMENTOS\b"
        ),
        ((re.compile(r"\bHOJA DE ADMINISTRACION DE MEDICAMENTOS\b"), False),),
    ),
    (
        "descripción quirúrgica",
        re.compile(
            r"\bDESCRIPCION(?:ES)?\s+QUIRURGICAS?\b|\bNOTAS?\s+OPERATORIAS?\b"
            r"|\bINFORMES?\s+QUIRURGICOS?\b"
        ),
        ((re.compile(r"\bDESCRIPCION QUIRURGICA\b"), False),),
    ),
    (
        "registro de anestesia",
        re.compile(r"\b(?:REGISTRO|HOJA|RECORD)\s+(?:DE\s+)?ANESTESI"),
        ((re.compile(r"\bREGISTRO DE ANESTESIA\b"), False),),
    ),
    (
        "hoja de atención odontológica",
        re.compile(r"\bHOJA\s+DE\s+ATENCION\s+ODONTOLOGICA\b"),
        ((re.compile(r"\bHOJA DE ATENCION ODONTOLOGICA\b"), False),),
    ),
    (
        "hoja de traslado",
        re.compile(r"\bHOJA\s+DE\s+TRASLADO\b"),
        ((re.compile(r"\bHOJA DE TRASLADO ASISTENCIAL\b"), False),),
    ),
    (
        "RIPS",
        re.compile(r"\bRIPS\b|\bREGISTROS?\s+INDIVIDUAL(?:ES)?\s+DE\s+PRESTACION"),
        ((re.compile(r"\bRIPS\b"), False),),
    ),
    (
        "factura de venta",
        re.compile(r"\bFACTURA\s+(?:ELECTRONICA|DE\s+VENTA)\b"),
        ((re.compile(r"^FACTURA DE VENTA EN SALUD$"), False),),
    ),
)
# La condición escrita en el renglón: «si aplica», «en caso de haber estado en
# observación», «cuando no haya contrato». «Según aplique» solo es condición
# cuando el renglón nombra dos documentos distintos («hoja de atención de
# urgencias o epicrisis, según aplique»); en «resultados o interpretación…,
# según aplique» escoge entre dos formas del mismo.
_CONDICION_DEL_RENGLON = re.compile(r"\bSI APLICA\b|\bNO APLICA\b|\bEN CASO DE\b|\bCUANDO\b")


def _conceptos_del_renglon(renglon: str) -> set[str]:
    """Los documentos que nombra un renglón del anexo, por su concepto."""
    plano = _mayusculas_sin_tildes(renglon)
    return {
        concepto
        for concepto, _, del_anexo in _DOCUMENTOS_DEL_ANEXO
        if any(p.search(plano) for p, _ in del_anexo)
    }


def lo_que_pide_y_esta_en_la_lista(texto_glosa: str, documento: str) -> list[dict]:
    """Lo que pide la entidad que SÍ está en la lista del anexo de ese servicio.

    `documento` es lo que la entidad echa de menos, con sus palabras
    (`lo_que_pide_la_entidad.documento_que_ya_preciso`); el servicio sale del
    texto de la glosa, con la misma función que arma el bloque que ve la IA.

    Lista vacía si el anexo no está cargado, si no se sabe el servicio, si no
    hay documento o si nada empareja con seguridad. Cada uno: `concepto`,
    `como_lo_pide` (las palabras de la entidad), `renglon` (el número con que
    lo ve la IA), `soporte` (el renglón del anexo), `servicio` y `condicional`
    (el renglón trae una condición, o el documento va dentro de otro).
    """
    if not documento or not anexo_cargado():
        return []
    servicio = tipo_de_servicio(texto_glosa)
    exigidos = soportes_exigidos(servicio) if servicio else []
    if not exigidos:
        return []
    pedido = _mayusculas_sin_tildes(documento)
    encontrados: list[dict] = []
    for concepto, patron, del_anexo in _DOCUMENTOS_DEL_ANEXO:
        m = patron.search(pedido)
        if not m:
            continue
        for numero, renglon in enumerate(exigidos, 1):
            plano = _mayusculas_sin_tildes(renglon)
            dentro = [adentro for p, adentro in del_anexo if p.search(plano)]
            if not dentro:
                continue
            condicional = (
                dentro[0]
                or bool(_CONDICION_DEL_RENGLON.search(plano))
                or ("SEGUN APLIQUE" in plano and len(_conceptos_del_renglon(renglon)) > 1)
            )
            encontrados.append(
                {
                    "concepto": concepto,
                    "como_lo_pide": documento[m.start() : m.end()],
                    "renglon": numero,
                    "soporte": renglon,
                    "servicio": servicio,
                    "condicional": condicional,
                }
            )
            break
    return encontrados


def lo_que_pide_es_exigible(texto_glosa: str, documento: str) -> bool:
    """¿Algo de lo que pide la entidad figura en la lista del servicio?

    Entonces no se le da a la IA el argumento de que es un soporte adicional
    (`clausulas_anti_rebatimiento`, `niega_exigibilidad`). Con «si aplica»
    también: figura, y lo que se discute es si aplica (regla 2 del bloque).

    14-10-2026 (batería b5dd0fd1, H13): sin saber el servicio, también cuando el
    documento figura en TODAS las listas del anexo (`_figura_en_todas_las_listas`):
    sea cual sea el servicio, está en su lista. Es el RIPS de N14 («consulta de
    control por especialista», que el motor no reconoce). P-54 pregunta por lo
    que el motor no puede saber; esto sí lo sabe.
    """
    if lo_que_pide_y_esta_en_la_lista(texto_glosa, documento):
        return True
    return not tipo_de_servicio(texto_glosa) and _figura_en_todas_las_listas(documento)


def se_sabe_que_no_esta_en_la_lista(texto_glosa: str, documento: str) -> bool:
    """¿El motor SABE que lo que pide la entidad no figura en la lista? (P-54)

    09-12-2026 (G-73; Yesid: «R: de acuerdo con las 54»). Quedó: «Darlo solo cuando el
    motor sabe que el documento no está: es la opción que no inventa». Solo entonces la IA
    recibe el argumento de que es un soporte adicional (MG-04,
    `clausulas_anti_rebatimiento`). Lo sabe cuando reconoce el documento
    (`_DOCUMENTOS_DEL_ANEXO`), no figura en la lista y:
      · conoce el servicio y el documento no está en la lista de ese servicio, o
      · no conoce el servicio, pero el documento no está en ninguna lista del anexo.
    Si no reconoce el documento, o no sabe el servicio y el documento está en alguna
    lista, no lo sabe (N21).
    """
    if not documento or not anexo_cargado():
        return False
    pedido = _mayusculas_sin_tildes(documento)
    if not any(patron.search(pedido) for _c, patron, _d in _DOCUMENTOS_DEL_ANEXO):
        return False
    if lo_que_pide_es_exigible(texto_glosa, documento):
        return False
    servicio = tipo_de_servicio(texto_glosa)
    if servicio and soportes_exigidos(servicio):
        return True
    return not _figura_en_alguna_lista(documento)


def _figura_en_alguna_lista(documento: str) -> bool:
    """¿Lo que pide la entidad figura, con o sin condición, en alguna lista del anexo?
    (P-54; el mismo criterio de `_figura_en_todas_las_listas`)."""
    servicios = ((_cargar().get("anexos") or {}).get("1885-2024-A1") or {}).get("servicios") or {}
    pedido = _mayusculas_sin_tildes(documento)
    for _concepto, patron, del_anexo in _DOCUMENTOS_DEL_ANEXO:
        if not patron.search(pedido):
            continue
        if any(
            p.search(_mayusculas_sin_tildes(str(r)))
            for lista in servicios.values()
            for r in (lista or [])
            for p, _ in del_anexo
        ):
            return True
    return False


def _figura_en_todas_las_listas(documento: str) -> bool:
    """¿Lo que pide la entidad figura, con o sin condición, en cada una de las
    listas del anexo? (14-10-2026, H13). El RIPS figura en las doce; en la de
    dispositivos de uso ambulatorio trae una condición que habla de proveedores
    que no atienden personas, y por eso cuenta «con o sin condición», el mismo
    criterio de `lo_que_pide_es_exigible`."""
    if not documento or not anexo_cargado():
        return False
    servicios = ((_cargar().get("anexos") or {}).get("1885-2024-A1") or {}).get("servicios") or {}
    if not servicios:
        return False
    pedido = _mayusculas_sin_tildes(documento)
    for _concepto, patron, del_anexo in _DOCUMENTOS_DEL_ANEXO:
        if not patron.search(pedido):
            continue
        if all(
            any(
                p.search(_mayusculas_sin_tildes(str(r)))
                for r in (lista or [])
                for p, _ in del_anexo
            )
            for lista in servicios.values()
        ):
            return True
    return False


def _lo_que_pide_si_figura(texto_glosa: str, documento: str) -> str:
    """El renglón del bloque que le dice a la IA que lo que pide la entidad SÍ
    figura en la lista (vacío si nada empareja con seguridad)."""
    exigibles = lo_que_pide_y_esta_en_la_lista(texto_glosa, documento)
    if not exigibles:
        return ""
    sin_condicion = [x for x in exigibles if not x["condicional"]]
    con_condicion = [x for x in exigibles if x["condicional"]]
    partes = []
    if sin_condicion:
        renglones = " y ".join(f"«{x['soporte']}» (n.º {x['renglon']})" for x in sin_condicion)
        # 14-10-2026 (batería b5dd0fd1, N08-A): y que su falta «no configura una
        # causa de glosa válida», que es lo mismo con otras palabras (N08-1). El
        # prompt, el segundo intento y el freno dicen lo mismo.
        partes.append(
            f"LO QUE PIDE LA ENTIDAD SÍ FIGURA EN ESTA LISTA: {renglones}. Es exigible: "
            "no escribas que es adicional, que no es exigible, que no está previsto, que "
            "no es imperativo presentarlo ni que su falta no configura una causa de glosa "
            "válida, ni enumeres como «los documentos exigibles» otros "
            "que lo dejen por fuera. El motor deja sin radicar el escrito que lo diga."
        )
    if con_condicion:
        renglones = " y ".join(f"«{x['soporte']}» (n.º {x['renglon']})" for x in con_condicion)
        partes.append(
            f"Lo que pide la entidad figura con una condición: {renglones}. No es adicional: "
            "si no aplica a este servicio, di por qué (regla 2)."
        )
    return "\n".join(partes) + "\n\n"


def _lo_que_nombra_la_causal_si_figura(
    texto_glosa: str, documento_que_precisa: str, codigo_glosa: str
) -> str:
    """El renglón del bloque que le dice a la IA que lo que nombra la causal SÍ
    figura en la lista (14-10-2026, batería b5dd0fd1, H05; vacío si no hay nada).

    N13-1 recibió el argumento de la «documentación adicional» —legítimo para la
    hoja de urgencias que pidió la entidad, que la lista de internación no trae— y
    lo aplicó a la epicrisis, que nombra la causal SO0101 y la lista sí trae. Ese
    argumento se queda (lo que pide la entidad no figura); solo se dice que no
    vale para lo que nombra la causal. Lo que ya dice `_lo_que_pide_si_figura` no
    se repite."""
    ya = {x["concepto"] for x in lo_que_pide_y_esta_en_la_lista(texto_glosa, documento_que_precisa)}
    de_la_causal = [
        x
        for x in _lo_que_nombra_la_causal_y_esta(texto_glosa, codigo_glosa)
        if x["concepto"] not in ya
    ]
    if not de_la_causal:
        return ""
    renglones = " y ".join(f"«{x['soporte']}» (n.º {x['renglon']})" for x in de_la_causal)
    nombres = " y ".join(dict.fromkeys(f"«{x['como_lo_pide']}»" for x in de_la_causal))
    return (
        f"LA CAUSAL {str(codigo_glosa).strip().upper()} NOMBRA {nombres}, QUE SÍ FIGURA EN ESTA "
        f"LISTA: {renglones}. No escribas que es adicional, que no es exigible ni que no está "
        "previsto: la regla 1 vale para lo que pide la entidad, no para esto.\n\n"
    )


def contexto_para_la_ia(
    texto_glosa: str,
    hay_soportes_adjuntos: bool = False,
    documento_que_precisa: str = "",
    codigo_glosa: str = "",
) -> str:
    """Lo que la IA necesita saber del anexo para responder una glosa de soportes.

    Cadena vacía si el anexo no está cargado: sin la lista oficial el motor no
    tiene nada que decir, y fingir que sí es justo el defecto que se corrige.

    Dos formas, según lo que se sepa con certeza:
      · Si el texto dice de qué servicio se trata, va la lista de ESE servicio.
      · Si no lo dice, NO se adivina el servicio (regla 6 del proyecto): va el
        universo del anexo, que alcanza para lo que más plata mueve — decir que
        lo que la entidad pide no está en ninguna lista.

    `documento_que_precisa` (13-10-2026, batería 9c39ebc3): lo que la glosa ya
    nombra. Si figura en la lista del servicio, el bloque se lo dice a la IA
    (`lo_que_pide_y_esta_en_la_lista`), y la regla 4 lo ofrece por su nombre en
    vez de pedirle a la entidad que precise.

    `codigo_glosa` (14-10-2026, batería b5dd0fd1, H05): con el código, también
    se dice que lo que nombra la causal figura (`_lo_que_nombra_la_causal_si_figura`).
    """
    if not anexo_cargado():
        return ""
    meta = ANEXOS_QUE_DECIDEN["1885-2024-A1"]
    cabecera = f"{meta['anexo'].upper()} DE LA {meta['norma'].upper()}"
    servicio = tipo_de_servicio(texto_glosa)
    exigidos = soportes_exigidos(servicio) if servicio else []
    if exigidos:
        bloque = (
            f"SOPORTES EXIGIBLES SEGÚN EL {cabecera}, para «{servicio}» "
            f"(la enumeración es taxativa):\n"
            f"{_relacion(exigidos)}\n\n"
            f"{_lo_que_pide_si_figura(texto_glosa, documento_que_precisa)}"
            f"{_lo_que_nombra_la_causal_si_figura(texto_glosa, documento_que_precisa, codigo_glosa)}"
            f"CÓMO SE USA ESTA LISTA:\n"
            f"{_REGLA_DEL_SOPORTE_ADICIONAL}\n"
            f"{_REGLA_DEL_SI_APLICA}\n"
            f"{_REGLA_DE_NO_ENUMERAR}\n"
        )
    else:
        universo = todos_los_soportes_del_anexo()
        if not universo:
            return ""
        bloque = (
            f"TODOS LOS SOPORTES QUE NOMBRA EL {cabecera}, sumando los doce "
            f"tipos de servicio:\n"
            f"{_relacion(universo, con_numero=False)}\n\n"
            "CÓMO SE USA ESTA RELACIÓN:\n"
            f"{_REGLA_DEL_SOPORTE_ADICIONAL}\n"
            "2. El texto de la glosa NO dice con certeza de qué tipo de "
            "servicio se trata, así que esta relación NO es la lista de este "
            "servicio: es todo lo que el anexo nombra para cualquiera. Sirve "
            "para una sola cosa —saber si lo que la entidad pide está o no "
            "está—, y no para afirmar que un documento era exigible acá.\n"
            f"{_REGLA_DE_NO_ENUMERAR}\n"
        )
    if not hay_soportes_adjuntos:
        regla = _REGLA_SIN_ADJUNTOS
        if documento_que_precisa:
            from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion

            regla = regla.replace(
                _PIDE_QUE_PRECISE,
                # 14-10-2026 (batería b5dd0fd1, SM-05): la oración que lo ofrece;
                # «ofrece … por su nombre» salía copiado en el escrito.
                ofrecelo_con_la_oracion(documento_que_precisa)
                + ". La entidad ya lo precisó, así que no le pidas precisarlo"
                # La carga se queda: quitarla es la pregunta P-53, sin decidir.
                + " — probar la ausencia le toca a ella.",
            )
        bloque += regla + "\n"
    return bloque


# ── El freno: el escrito que llama no exigible lo que el anexo exige ──────
#
# 13-10-2026 (batería 9c39ebc3; decisión de Yesid, respuesta 3). Solo marca,
# no reescribe: el escrito que llama «no exigible», «adicional», «no previsto»
# o «no imperativo» a un documento que pide la entidad y que la lista del
# servicio trae SIN condición queda NO LISTO (con su segundo intento). Lo que
# figura «si aplica» no se frena: decir que no aplica es la regla 2 del bloque.
#
# Las formas, sacadas de los escritos reales:
#   N08-3: «NO SIENDO IMPERATIVO PRESENTAR ORDEN MÉDICA NI RESULTADO…»
#   N08-2: «EL RIPS Y LA FACTURA ELECTRÓNICA CONSTITUYEN LOS DOCUMENTOS EXIGIBLES»
#   N08-1: «LOS SOPORTES REQUERIDOS SON LA FACTURA ELECTRÓNICA, EL RIPS…»
#   N23-3: «LA ENTIDAD RECLAMA DOCUMENTOS NO ESPECIFICADOS EN EL MANUAL…»
#   N24-1: «…EPICRISIS… SIN QUE EXISTAN FUNDAMENTOS… QUE JUSTIFIQUEN DICHA EXIGENCIA»
# La regla general («LA ENTIDAD NO PODRÁ EXIGIR SOPORTES ADICIONALES»), sin
# decir que ESE documento lo es, no se frena: es cierta y no lo nombra.
_COPULA = (
    r"(?:ES|SON|SIENDO|RESULTA|RESULTAN|ERA|ERAN|SERIA|SERIAN|FUE|FUERON|CONSTITUYE"
    r"|CONSTITUYEN|SE\s+CONSIDERAN?|ESTA|ESTAN|SE\s+ENCUENTRAN?)"
)
_HACE_FALTA = (
    r"(?:EXIGIBLES?|IMPERATIV[OA]S?|OBLIGATORI[OA]S?|NECESARI[OA]S?|REQUERID[OA]S?"
    r"|INDISPENSABLES?|EXIGID[OA]S?|PREVIST[OA]S?|CONTEMPLAD[OA]S?)\b"
)
_ADICIONAL = (
    r"(?:ADICIONAL(?:ES)?\b|EXTRAS?\b"
    r"|NO\s+(?:PREVIST|CONTEMPLAD|EXIGIBLE|ESTABLECID|TIPIFICAD|ESPECIFICAD)\w*)"
)
_DOCUMENTO_GENERICO = r"(?:SOPORTES?|DOCUMENTOS?|DOCUMENTACION|REQUISITOS?|EXIGENCIAS?)"
_ARTICULO = r"(?:UN\s+|UNA\s+|UNOS\s+|UNAS\s+)?"
# «NO ES EXIGIBLE», «NO SIENDO IMPERATIVO», «NO ESTÁ PREVISTO», «NO SE
# REQUIERE», «LA NORMA NO EXIGE».
_NIEGA_QUE_HAGA_FALTA = re.compile(
    rf"\bNO\s+{_COPULA}\s+{_ARTICULO}(?:REQUISITO\s+|SOPORTE\s+|DOCUMENTO\s+)?{_HACE_FALTA}"
    r"|\bNO\s+(?:SE\s+)?(?:EXIGE|EXIGEN|REQUIERE|REQUIEREN|NECESITA|NECESITAN|CONTEMPLA"
    r"|CONTEMPLAN|PREVE|PREVEN)\b"
    r"|\bINEXIGIBLES?\b|\bNO\s+EXIGIBLES?\b"
)
# «ES UN SOPORTE ADICIONAL», «CONSTITUYEN DOCUMENTACIÓN NO PREVISTA». Con «NO»
# delante dice lo contrario y no cuenta.
_ES_ADICIONAL = re.compile(rf"\b{_COPULA}\s+{_ARTICULO}{_DOCUMENTO_GENERICO}\s+{_ADICIONAL}")
# «NO FIGURA EN EL ANEXO», «NO ESTÁ INCLUIDO EN EL MANUAL».
_NO_FIGURA = re.compile(
    r"\bNO\s+(?:ESTA|ESTAN|FIGURA|FIGURAN|APARECE|APARECEN|SE\s+ENCUENTRAN?)\s+"
    r"(?:(?:INCLUID|ESTABLECID|ENUNCIAD|RELACIONAD|LISTAD)[OA]S?\s+)?(?:EN|ENTRE)\s+"
    r"(?:EL|LA|LOS|LAS)\s+(?:ANEXO|MANUAL|NORMA|RESOLUCION|LISTA|LISTADO|SOPORTES"
    r"|DOCUMENTOS|REQUISITOS)\b"
)
# Lo que cabe entre «NO SIENDO IMPERATIVO» y el documento: «PRESENTAR», «LA
# COPIA DE LA», «APORTAR COMO SOPORTE».
_DE_PASO_ANTES = re.compile(
    r"(?:\s+(?:PRESENTAR|APORTAR|ANEXAR|ADJUNTAR|ALLEGAR|REMITIR|EXIGIR|ENTREGAR|ACREDITAR"
    r"|CONTAR|CON|COPIA|COPIAS|DE|DEL|LA|EL|LOS|LAS|UN|UNA|SU|SUS|COMO|SOPORTE|SOPORTES"
    r"|PARA|ESTE|ESTA|ESE|ESA|NI)\b)*\s+"
)
# La entidad que «RECLAMA DOCUMENTOS NO ESPECIFICADOS»: el verbo conjugado, lo
# que ella hace en ESTA glosa. «NO PUEDE EXIGIR DOCUMENTOS ADICIONALES» es la
# regla general (infinitivo) y no entra.
_RECLAMA_LO_NO_PREVISTO = re.compile(
    r"\b(?:RECLAMA|RECLAMAN|EXIGE|EXIGEN|SOLICITA|SOLICITAN|PIDE|PIDEN|PRETENDE|PRETENDEN"
    r"|REQUIERE|REQUIEREN|IMPONE|IMPONEN)\s+(?:A\s+LA\s+IPS\s+|AL\s+HOSPITAL\s+)?"
    rf"(?:LOS\s+|LAS\s+)?{_ARTICULO}{_DOCUMENTO_GENERICO}\s+{_ADICIONAL}"
)
# «SIN QUE EXISTAN FUNDAMENTOS LEGALMENTE VÁLIDOS QUE JUSTIFIQUEN DICHA EXIGENCIA».
_SIN_FUNDAMENTO = re.compile(
    r"\b(?:SIN\s+QUE\s+(?:EXISTAN?|HAYA)|NO\s+EXISTEN?|CARECEN?\s+DE)\s+"
    r"(?:UN\s+|UNOS\s+|NINGUN\s+|NINGUNA\s+)?(?:FUNDAMENTOS?|SUSTENTOS?|BASES?|NORMAS?)\b"
    r"(?:\s+[A-Z]+){0,3}?\s+QUE\s+(?:JUSTIFIQUEN?|AUTORICEN?|AMPAREN?|PERMITAN?|SUSTENTEN?)\s+"
    r"(?:DICHA|ESA|ESTA|TAL|LA|SU)\s+(?:EXIGENCIA|SOLICITUD|REQUERIMIENTO|PETICION)\b"
)
# «LOS DOCUMENTOS EXIGIBLES SON…» / «… CONSTITUYEN LOS DOCUMENTOS EXIGIBLES»:
# una lista cerrada. Frena si nombra documentos y deja por fuera lo que pide la
# entidad. «SON LOS INDICADOS EN EL MANUAL» no es una lista: no nombra ninguno.
_LISTA_CERRADA_DESPUES = re.compile(
    r"\b(?:LOS|LAS)\s+(?:UNICOS?\s+|UNICAS?\s+)?(?:DOCUMENTOS|SOPORTES)\s+(?:EXIGIBLES|REQUERIDOS"
    r"|OBLIGATORIOS|EXIGIDOS|NECESARIOS)(?:\s+[A-Z0-9/]+){0,6}?\s+SON\s+"
)
_LISTA_CERRADA_ANTES = re.compile(
    r"\s(?:CONSTITUYEN|SON)\s+(?:LOS|LAS)\s+(?:UNICOS\s+|UNICAS\s+)?(?:DOCUMENTOS|SOPORTES)\s+"
    r"(?:EXIGIBLES|REQUERIDOS|OBLIGATORIOS|EXIGIDOS|NECESARIOS)\b"
)
# Lo que, entre el documento y lo que se dice, abre otra frase con otro sujeto
# («…EL RESULTADO, Y NO SE REQUIERE QUE…»). «, QUE» sí deja el mismo sujeto.
_OTRA_FRASE = re.compile(r",|\bY\b|\bPERO\b|\bSINO\b|\bAUNQUE\b|\bMIENTRAS\b")
# Otros documentos que una lista cerrada puede nombrar (fuera de los del anexo).
_OTRO_DOCUMENTO = re.compile(
    r"\bHISTORIA\s+CLINICA\b|\bCUV\b|\bAUTORIZACION(?:ES)?\b|\bFACTURA\b|\bRIPS\b"
    r"|\bNOTAS?\s+DE\s+(?:EVOLUCION|ENFERMERIA)\b"
)
_FIN_DE_ORACION = re.compile(r"(?<=[.;:])\s+(?=[A-Z«\"(])")
# 14-10-2026 (batería b5dd0fd1, N08-A). N08-1 salió LISTO con «LA AUSENCIA DE LA
# ORDEN MÉDICA Y DEL RESULTADO DEL HEMOGRAMA NO CONFIGURA UNA CAUSA DE GLOSA
# VÁLIDA», y la IA tenía delante que los dos son exigibles. Decir que su falta no
# es causal es decir que no hay fundamento para pedirlos (MG-04; el mismo
# «mientras tanto» de P-51 con N24-1). Amarrado a la falta DE ESE documento: nada
# cabe entre «AUSENCIA DE» y el documento («LA AUSENCIA DE FIRMA EN LA ORDEN
# MÉDICA…» habla de la firma, y no se frena).
_LA_FALTA_DE_ANTES = re.compile(
    r"\b(?:AUSENCIA|FALTA|CARENCIA|OMISION|NO\s+PRESENTACION|NO\s+APORTE)\s+"
    r"(?:DE\s+(?:LA|EL|LOS|LAS)\s+|DEL\s+|DE\s+)$"
)
# 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-05): como lo pidió el
# AJUSTE de N08-A, y no más ancho. CAUSA(L), «DE GLOSA» (u «OBJECIÓN») y el
# adjetivo VÁLIDA, LEGÍTIMA o PROCEDENTE, antes o después, los tres. Sin
# «MOTIVO», «SUFICIENTE» ni «JUSTIFICADO»: «LA AUSENCIA DE LA ORDEN MÉDICA NO ES
# MOTIVO SUFICIENTE PARA DESCONOCER UN SERVICIO QUE SÍ SE PRESTÓ» no dice que el
# documento no sea exigible, y si se frena o no está en la pregunta P-51. Y nada
# que siga con «DE DEVOLUCIÓN» o «SINO»: «…NO ES CAUSAL DE DEVOLUCIÓN DE LA
# FACTURA, SINO A LO SUMO DE GLOSA» dice que sí es causal de glosa.
_ADJETIVO_DE_LA_CAUSAL = r"(?:VALID[OA]S?|LEGITIM[OA]S?|PROCEDENTES?)"
_DE_GLOSA = r"(?:DE|PARA)\s+(?:LA\s+|UNA\s+)?(?:GLOSA|OBJECION)\b"
_NO_ES_CAUSAL = re.compile(
    r"\bNO\s+(?:CONFIGURAN?|CONSTITUYEN?|ES|SON)\s+(?:UNA?\s+)?CAUSAL?(?:ES)?\s+"
    rf"(?:{_ADJETIVO_DE_LA_CAUSAL}\s+{_DE_GLOSA}|{_DE_GLOSA}\s+{_ADJETIVO_DE_LA_CAUSAL}\b)"
    r"(?!\s*,?\s*(?:SINO|DE\s+DEVOLUCION)\b)"
)
# Entre el documento y «NO CONFIGURA»: sus palabras («DEL HEMOGRAMA») y otro
# documento de la misma lista («Y DEL RESULTADO…»), sin cortar la oración.
_ANTES_DE_NO_ES_CAUSAL = re.compile(r"^[^.;:,«»\"]{0,90}$")
_OTRA_ORACION_ANTES_DE_NO_ES_CAUSAL = re.compile(r"\b(?:PERO|SINO|AUNQUE|MIENTRAS|CUANDO)\b")


def _documentos(texto: str) -> list[re.Match[str]]:
    """Los documentos que nombra el texto (los del anexo y los de siempre)."""
    patrones = [p for _, p, _ in _DOCUMENTOS_DEL_ANEXO] + [_OTRO_DOCUMENTO]
    return [m for p in patrones for m in p.finditer(texto)]


def _algun_documento(texto: str) -> re.Match[str] | None:
    """El primer documento que nombra el texto."""
    encontrados = _documentos(texto)
    return min(encontrados, key=lambda m: m.start()) if encontrados else None


def _forma_que_lo_niega(
    oracion: str, pedidos: list[re.Pattern[str]], solo_pegadas: bool = False
) -> re.Match[str] | None:
    """Dónde la oración (en mayúsculas y sin tildes) llama no exigible a lo que se pide.

    `solo_pegadas` (14-10-2026, batería b5dd0fd1, H05): solo las formas en que
    la negación va pegada al documento (1, 2 y 5), para los documentos que nombra
    la causal y que la entidad no pidió con sus palabras."""

    def _nombra_lo_pedido(texto: str) -> bool:
        return any(p.search(texto) for p in pedidos)

    # 1. «NO SIENDO IMPERATIVO PRESENTAR ORDEN MÉDICA»: la negación y, en
    #    seguida, el documento.
    for m in _NIEGA_QUE_HAGA_FALTA.finditer(oracion):
        paso = _DE_PASO_ANTES.match(oracion, m.end())
        inicio = paso.end() if paso else m.end()
        if any(p.match(oracion, inicio) for p in pedidos):
            return m
    # 2. «LA ORDEN MÉDICA NO ES EXIGIBLE», «LA EPICRISIS, QUE ES UN SOPORTE
    #    ADICIONAL»: el documento y, en seguida, lo que se dice de él. Entre los
    #    dos no cabe otro documento (sería de ese otro) ni otra frase.
    for p in pedidos:
        for d in p.finditer(oracion):
            ventana = oracion[d.end() : d.end() + 60]
            for forma in (_NIEGA_QUE_HAGA_FALTA, _ES_ADICIONAL, _NO_FIGURA):
                e = forma.search(ventana)
                if not e or e.start() > 45:
                    continue
                entre = re.sub(r"^\s*,\s*QUE\b", " QUE", ventana[: e.start()])
                if re.search(r"[.;:«»\"]", entre) or _OTRA_FRASE.search(entre):
                    continue
                otro = _algun_documento(entre)
                if otro and not _nombra_lo_pedido(otro.group(0)):
                    continue
                if forma is _ES_ADICIONAL and re.search(r"\bNO\s*$", entre):
                    continue
                # «NO SE REQUIERE QUE LA ENTIDAD…» habla de otra cosa.
                if re.match(r"\s+QUE\b", ventana[e.end() :]):
                    continue
                return e
    # 5. «LA AUSENCIA DE LA ORDEN MÉDICA Y DEL RESULTADO DEL HEMOGRAMA NO
    #    CONFIGURA UNA CAUSA DE GLOSA VÁLIDA» (N08-1, 14-10-2026): la falta de
    #    ese documento y, en seguida, que no es causal de glosa.
    for p in pedidos:
        for d in p.finditer(oracion):
            if not _LA_FALTA_DE_ANTES.search(oracion[max(0, d.start() - 40) : d.start()]):
                continue
            ventana = oracion[d.end() : d.end() + 140]
            e = _NO_ES_CAUSAL.search(ventana)
            if (
                e
                and _ANTES_DE_NO_ES_CAUSAL.search(ventana[: e.start()])
                and not _OTRA_ORACION_ANTES_DE_NO_ES_CAUSAL.search(ventana[: e.start()])
            ):
                return e
    if solo_pegadas:
        return None
    # 3. «LA ENTIDAD RECLAMA DOCUMENTOS NO ESPECIFICADOS» y «SIN QUE EXISTAN
    #    FUNDAMENTOS… QUE JUSTIFIQUEN DICHA EXIGENCIA», en la oración que nombra
    #    lo que se pide.
    if _nombra_lo_pedido(oracion):
        for forma in (_RECLAMA_LO_NO_PREVISTO, _SIN_FUNDAMENTO):
            for m in forma.finditer(oracion):
                if not re.search(r"\bNO\s+(?:SE\s+)?$", oracion[max(0, m.start() - 8) : m.start()]):
                    return m
    # 4. La lista cerrada de «los documentos exigibles» sin lo que se pide.
    for m in _LISTA_CERRADA_DESPUES.finditer(oracion):
        lista = re.split(r"[.;]", oracion[m.end() : m.end() + 160])[0]
        primero = _algun_documento(lista)
        if (
            primero
            and re.fullmatch(r"(?:(?:EL|LA|LOS|LAS|UN|UNA)\s+)?", lista[: primero.start()])
            and not _nombra_lo_pedido(lista)
        ):
            return m
    for m in _LISTA_CERRADA_ANTES.finditer(oracion):
        # Lo que va antes del verbo, desde la última coma: la lista termina en
        # un documento justo antes de «CONSTITUYEN» («EL RIPS Y LA FACTURA
        # ELECTRÓNICA CONSTITUYEN LOS DOCUMENTOS EXIGIBLES»).
        antes = re.split(r"[,;:]", oracion[max(0, m.start() - 120) : m.start()])[-1]
        encontrados = _documentos(antes)
        if (
            encontrados
            and not antes[max(d.end() for d in encontrados) :].strip()
            and not _nombra_lo_pedido(antes)
        ):
            return m
    return None


def _pedazo(original: str, ini: int, fin: int, m_ini: int, m_fin: int) -> str:
    """La oración tal como la escribió la IA; si es larga, el pedazo de alrededor."""
    frase = original[ini:fin].strip()
    if len(frase) <= 300:
        return frase
    desde = max(ini, m_ini - 160)
    hasta = min(fin, m_fin + 120)
    if desde > ini:
        espacio = original.find(" ", desde, m_ini)
        desde = espacio + 1 if espacio >= 0 else desde
    if hasta < fin:
        espacio = original.rfind(" ", m_fin, hasta)
        hasta = espacio if espacio >= 0 else hasta
    pedazo = original[desde:hasta].strip()
    return ("…" if desde > ini else "") + pedazo + ("…" if hasta < fin else "")


# 14-10-2026 (batería b5dd0fd1, H05). Los documentos que nombra la causal misma,
# del catálogo (`catalogo_glosas.SOPORTE_QUE_PIDE_LA_CAUSAL`), solo por su código
# de cuatro caracteres: la regla de la familia («SO» → historia y epicrisis) es
# una ayuda del panel, no lo que la causal nombra. En una SO0101 («ausencia o
# inconsistencia en la epicrisis…») la epicrisis no la pide la entidad con sus
# palabras: la nombra la causal. N13-1 escribió «LA NORMATIVA VIGENTE NO EXIGE
# EPICRISIS PARA EL SERVICIO DE INTERNACIÓN GENERAL», y la lista de internación
# la trae sin condición (n.º 3).
def _lo_que_nombra_la_causal_y_esta(texto_glosa: str, codigo_glosa: str) -> list[dict]:
    """Lo que nombra la causal y la lista del servicio trae SIN condición."""
    codigo = str(codigo_glosa or "").strip().upper()
    if len(codigo) < 4:
        return []
    try:
        from app.services.catalogo_glosas import SOPORTE_QUE_PIDE_LA_CAUSAL
    except Exception:  # noqa: BLE001 — sin el catálogo no se decide nada
        return []
    encontrados: list[dict] = []
    for clave in SOPORTE_QUE_PIDE_LA_CAUSAL.get(codigo[:4], ()):
        nombre = re.sub(r"^(?:la|el|los|las)\s+", "", _COMO_SE_LLAMA.get(clave, "")).upper()
        if not nombre:
            continue
        for x in lo_que_pide_y_esta_en_la_lista(texto_glosa, nombre):
            if not x["condicional"]:
                encontrados.append(dict(x, como_lo_pide=nombre))
    return encontrados


def frase_que_lo_llama_no_exigible(
    escrito: str, texto_glosa: str, documento: str, codigo_glosa: str = ""
) -> dict:
    """La frase del escrito que llama no exigible un documento que el anexo exige.

    Diccionario vacío si no la hay, o si no se sabe: sin documento, sin
    servicio, sin anexo, o si lo que pide la entidad no empareja con seguridad
    con un renglón SIN condición de la lista del servicio. Si la trae: `frase`
    (como la escribió la IA), `documento` (lo que pide la entidad, con sus
    palabras), `servicio` y `exigibles` (los renglones del anexo).

    `codigo_glosa` (14-10-2026, batería b5dd0fd1, H05): también los documentos
    que nombra la causal (`_lo_que_nombra_la_causal_y_esta`), solo con la
    negación pegada al documento. Cuando la entidad pide un documento que NO
    está en la lista, el argumento general («no se puede exigir documentación
    adicional») es el legítimo que MG-04 le da a la IA, y ese no se frena. Si la
    frase es de esos documentos, el hallazgo trae además `causal` (el código) y
    `precisado` (lo que pidió la entidad, que es lo que se le sigue ofreciendo).
    """
    if not escrito:
        return {}
    exigibles = [
        x for x in lo_que_pide_y_esta_en_la_lista(texto_glosa, documento) if not x["condicional"]
    ]
    conceptos = {x["concepto"] for x in exigibles}
    de_la_causal = [
        x
        for x in _lo_que_nombra_la_causal_y_esta(texto_glosa, codigo_glosa)
        if x["concepto"] not in conceptos
    ]
    if not exigibles and not de_la_causal:
        return {}
    pedidos = [p for c, p, _ in _DOCUMENTOS_DEL_ANEXO if c in conceptos]
    conceptos_causal = {x["concepto"] for x in de_la_causal}
    pedidos_causal = [p for c, p, _ in _DOCUMENTOS_DEL_ANEXO if c in conceptos_causal]
    original = re.sub(r"\s+", " ", escrito)
    plano = _mayusculas_sin_tildes(original)
    inicio = 0
    for corte in [*_FIN_DE_ORACION.finditer(plano), None]:
        fin = corte.start() if corte else len(plano)
        oracion = plano[inicio:fin]
        m = _forma_que_lo_niega(oracion, pedidos) if pedidos else None
        if m:
            return {
                "frase": _pedazo(original, inicio, fin, inicio + m.start(), inicio + m.end()),
                "documento": documento,
                "servicio": exigibles[0]["servicio"],
                "exigibles": exigibles,
            }
        m = (
            _forma_que_lo_niega(oracion, pedidos_causal, solo_pegadas=True)
            if pedidos_causal
            else None
        )
        if m:
            return {
                "frase": _pedazo(original, inicio, fin, inicio + m.start(), inicio + m.end()),
                "documento": " Y ".join(dict.fromkeys(x["como_lo_pide"] for x in de_la_causal)),
                "servicio": de_la_causal[0]["servicio"],
                "exigibles": de_la_causal,
                "causal": str(codigo_glosa or "").strip().upper(),
                "precisado": documento,
            }
        inicio = corte.end() if corte else fin
    return {}


def por_que_es_exigible(hallazgo: dict) -> str:
    """Para el auditor: qué documento, que el anexo sí lo exige y la frase."""
    if not hallazgo:
        return ""
    meta = ANEXOS_QUE_DECIDEN["1885-2024-A1"]
    renglones = " y ".join(
        f"«{x['soporte']}» (n.º {x['renglon']})" for x in hallazgo.get("exigibles") or []
    )
    # 14-10-2026 (batería b5dd0fd1, H05): lo nombra la causal, no lo pidió la
    # entidad con sus palabras.
    if hallazgo.get("causal"):
        return (
            f"La causal {hallazgo['causal']} nombra «{hallazgo['documento']}», y el "
            f"{meta['anexo']} de la {meta['norma']} lo exige para «{hallazgo['servicio']}»: "
            f"{renglones}. El escrito dice que no es exigible, que es adicional o que no está "
            f"previsto: «{str(hallazgo['frase']).rstrip(' .')}»."
        )
    return (
        f"La entidad pide «{hallazgo['documento']}», y el {meta['anexo']} de la "
        f"{meta['norma']} sí lo exige para «{hallazgo['servicio']}»: {renglones}. El escrito "
        f"dice que no es exigible, que es adicional o que no está previsto: "
        f"«{str(hallazgo['frase']).rstrip(' .')}»."
    )


def como_corregirlo(hallazgo: dict) -> str:
    """Lo que se le pide a la IA en el segundo intento (salida aprobada el 30-09:
    se ofrece el documento; la entidad ya lo precisó, así que por su nombre)."""
    if not hallazgo:
        return ""
    from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion

    meta = ANEXOS_QUE_DECIDEN["1885-2024-A1"]
    # 14-10-2026 (batería b5dd0fd1, H05): lo nombra la causal. Se sigue ofreciendo
    # lo que precisó la entidad, si precisó algo.
    if hallazgo.get("causal"):
        ofrecer = (
            ofrecelo_con_la_oracion(hallazgo["precisado"])
            + " (es lo que la entidad echa de menos: no le pidas precisarlo)"
            if hallazgo.get("precisado")
            else ofrecelo_con_la_oracion(hallazgo["documento"])
        )
        return (
            f"Quita esa frase. No escribas que «{hallazgo['documento']}» es adicional, que no "
            "es exigible, que no está previsto, que no es imperativo ni que su falta no "
            f"configura una causa de glosa válida: la causal {hallazgo['causal']} lo nombra y el "
            f"{meta['anexo']} de la {meta['norma']} lo exige para este servicio. Si está entre "
            "los soportes a la vista, nómbralo; si no, " + ofrecer + "."
        )
    # 14-10-2026 (batería b5dd0fd1): la oración que lo ofrece, no «por su
    # nombre», que la IA copiaba (SM-05); y la forma de N08-1, «no configura una
    # causa de glosa válida», que también lo llama no exigible (N08-A).
    return (
        f"Quita esa frase. No escribas que «{hallazgo['documento']}» es adicional, que no es "
        "exigible, que no está previsto, que no es imperativo ni que su falta no configura "
        "una causa de glosa válida, ni enumeres como «los "
        f"documentos exigibles» otros que lo dejen por fuera: el {meta['anexo']} de la "
        f"{meta['norma']} lo exige para este servicio. Si está entre los soportes a la vista, "
        "nómbralo; si no, "
        + ofrecelo_con_la_oracion(hallazgo["documento"])
        + ". La entidad ya lo precisó, así que no le pidas precisarlo."
    )


# ── El soporte que le piden, y dónde está ────────────────────────────────
#
# 16-09-2026, señalado por el auditor sobre el lote de la factura HUS0000549506:
#
#   «sigue saliendo lo mismo: pura normatividad y no una respuesta dirigida a
#    contestar la glosa como es. La normatividad es importante, pero no que sea
#    el único recurso para responder la glosa sin citar ni mirar los soportes.»
#
# El caso que lo prueba, el concepto de más plata del lote ($4.638.000):
#
#   La entidad objetó : «AUSENCIA DE EPICRISIS QUE SOPORTE LA ESTANCIA
#                        HOSPITALARIA DE 12 DIAS»
#   En el expediente  : EPI_900006037_HUS549506.pdf  ← la epicrisis
#   El escrito dijo   : «LA FACTURA FUE RADICADA ACOMPAÑADA DE LA TOTALIDAD DE
#                        LOS SOPORTES MÍNIMOS EXIGIDOS POR EL ANEXO TÉCNICO
#                        No. 5…» + una lista genérica de nueve documentos.
#
# El motor SABÍA cuál soporte exige la causal y TENÍA el archivo con su nombre:
# lo pinta en el panel de la pantalla. Pero ese cruce se calculaba DESPUÉS de
# que la IA escribiera, sólo para el panel, así que la IA nunca lo vio. Y el
# propio motor terminaba pidiéndole al auditor —por escrito— que hiciera a mano
# lo que él ya podía hacer: «nómbrelo en el escrito con su folio y su fecha».
#
# Que esto es lo que decide la glosa no es opinión: en el acta de conciliación
# del 2 y 3 de septiembre el auditor de la EPS ratificó 31 renglones diciendo
# «NO SE ANEXA SOPORTE DE PATOLOGIA PARA VERIFICAR Y SUBSANAR OBJECION —
# ANEXAN OTROS DOCUMENTOS QUE NO SE ESTAN SOLICITANDO EN LA GLOSA INICIAL».
# Pide UN documento y le mandan nueve que no pidió.

_COMO_SE_LLAMA = {
    "historia_clinica": "la historia clínica",
    "epicrisis": "la epicrisis",
    "hoja_atencion_urgencias": "la hoja de atención de urgencias",
    "hoja_administracion_medicamentos": "la hoja de administración de medicamentos",
    "descripcion_quirurgica": "la descripción quirúrgica",
    "registro_anestesia": "el registro de anestesia",
    "factura_electronica": "la factura electrónica de venta",
    "rips": "los RIPS radicados",
    "cuv": "el CUV — constancia de validación del Ministerio",
    "autorizacion": "la autorización",
    # 28-10-2026: los mismos de `analizar._NOMBRE_DEL_SOPORTE`.
    "pdx": "el resultado de los procedimientos de apoyo diagnóstico",
    "otros_procedimientos": "la orden o prescripción facultativa",
    "comprobante_recibido_cobro": "el comprobante de recibido del usuario",
    # 16-12-2026: la SO21 la pide (la autorización va ahí); el nombre de la Bandeja.
    "pde": "la evidencia del envío del trámite",
}


def _archivos_por_tipo(numero_factura: str) -> dict[str, str]:
    """{tipo: el primer archivo de ese tipo} que el índice del servidor de
    radicación tiene para la factura. Lanza si el índice no responde."""
    from app.services.soportes_autodiscovery_service import get_indexer

    archivos: dict[str, str] = {}
    for s in get_indexer().lookup(str(numero_factura).strip()) or []:
        if not isinstance(s, dict):
            continue
        tipo = str(s.get("tipo") or "")
        nombre = str(s.get("nombre_archivo") or "").strip()
        if tipo and nombre and tipo not in archivos:
            archivos[tipo] = nombre
    return archivos


def tipos_en_el_expediente(numero_factura: str | None) -> frozenset[str]:
    """Los tipos de soporte («historia_clinica», «epicrisis»…) que el índice del
    servidor de radicación tiene para la factura, con el mismo cruce de
    `el_soporte_que_piden_y_donde_esta`. Vacío sin factura o sin índice.

    19-10-2026 (segunda revisión en contra de MP-04). Es lo que el inventario
    le dice a la IA que obra en el expediente, y la red que quita de la relación
    los documentos que nadie aportó lo cuenta como aportado
    (`glosa_service._borrar_documentos_no_aportados`).
    """
    if not str(numero_factura or "").strip():
        return frozenset()
    try:
        return frozenset(_archivos_por_tipo(str(numero_factura)))
    except Exception:  # sin índice no se afirma nada
        return frozenset()


def el_soporte_que_piden_y_donde_esta(codigo_glosa: str, numero_factura: str) -> str:
    """Lo que la causal exige, cruzado contra lo que de verdad hay en el expediente.

    Cadena vacía cuando no se puede probar nada: sin causal reconocida, sin
    número de factura, sin índice, o cuando el documento exigido NO está. Eso
    último es deliberado — si el soporte no aparece, el escrito no debe decir
    que sí, y hay otras mallas que se encargan de avisarlo.
    """
    if not codigo_glosa or not str(numero_factura or "").strip():
        return ""
    try:
        from app.services.catalogo_glosas import soportes_que_pide

        exige = list(soportes_que_pide(codigo_glosa) or ())
        if not exige:
            return ""
        archivos = _archivos_por_tipo(numero_factura)
    except Exception:  # sin catálogo o sin índice no se afirma nada
        return ""

    # 24-11-2026 (P-250): el XML de la factura cumple «la factura electrónica».
    from app.services.catalogo_glosas import LO_CUMPLE_TAMBIEN

    hallados = []
    for t in exige:
        for cual in (t, *LO_CUMPLE_TAMBIEN.get(t, ())):
            if cual in archivos:
                hallados.append((cual, archivos[cual]))
                break
    if not hallados:
        return ""

    renglones = "\n".join(f"  · {_COMO_SE_LLAMA.get(t, t)} — archivo «{a}»" for t, a in hallados)
    frase = (
        "los documentos que siguen, y están radicados"
        if len(hallados) > 1
        else "el documento que sigue, y está radicado"
    )
    return (
        "═══ EL SOPORTE QUE LE PIDEN YA ESTÁ EN EL EXPEDIENTE — NÓMBRELO ═══\n"
        f"La causal {codigo_glosa} se contesta con {frase} "
        f"con la factura {str(numero_factura).strip()}:\n"
        f"{renglones}\n\n"
        "ESTO NO ES OPCIONAL, Y VA ANTES QUE CUALQUIER NORMA:\n"
        "1. Nombrá el archivo TAL CUAL está escrito arriba, dentro del "
        "argumento. No «los soportes», no «la totalidad de los soportes»: el "
        "nombre del archivo.\n"
        "2. NO enumeres los demás soportes de la factura. La entidad pidió "
        "ESTE. Mandarle nueve documentos que no pidió es la razón que ella "
        "misma escribió 31 veces para ratificar: «anexan otros documentos que "
        "no se están solicitando en la glosa inicial».\n"
        "3. Las normas van DESPUÉS, y sólo para sostener que ese documento "
        "basta. Un escrito que cita siete resoluciones y no nombra el "
        "documento que le pidieron es un escrito que la entidad da por no "
        "contestado.\n"
        "═══════════════════════════════════════════════════════\n"
    )


# 30-09-2026 (GL-4683) — LA FACTURA SIN NINGÚN SOPORTE A LA VISTA.
# El CL0601 de la HUS0000411355 (ADRES, equipo de bomba de infusión) se analizó
# con el expediente vacío: el servidor de radicación no tenía ningún soporte de
# la factura y no se adjuntó nada. La relación de soportes del mismo escrito lo
# dijo bien —«no se encontró el expediente… no se afirma haber remitido
# documentos que no se verificaron»—, pero la argumentación escribió que «el
# protocolo clínico de reemplazo de fluidos… está incluido en los soportes
# clínicos que obran en el expediente institucional». Nadie vio ese protocolo.
#
# La IA no sabía que no había nada. La función de arriba calla cuando el
# soporte no está, y la regla 2.ter del prompt, sin inventario, le ORDENABA
# escribir «que los soportes obran en el expediente institucional». Ahora se le
# da el dato. Va en las instrucciones del caso y no en el texto de los soportes:
# con ese texto lleno, varios controles del motor creerían que sí hubo
# documentos (el «Sin PDFs adjuntos» del prompt, el puntaje de confianza con
# `tiene_pdf`, y la regla del anexo para cuando no hay adjuntos).

TITULO_SIN_SOPORTES = "ESTA FACTURA NO TIENE SOPORTES A LA VISTA"


def el_servidor_tiene_soportes(numero_factura: str | None) -> bool:
    """¿El índice del servidor de radicación conoce algún soporte de la factura?

    09-10-2026 (revisión de la batería 1775d4c6). En el cargue masivo y en la
    respuesta automática el motor no lee el texto de los soportes, pero el
    índice sí sabe qué archivos tiene la factura, y el bloque «EL SOPORTE QUE LE
    PIDEN YA ESTÁ EN EL EXPEDIENTE — NÓMBRELO» le pide a la IA nombrarlo. Ahí no
    es cierto que «el motor no vio ningún soporte». Sin factura o sin índice,
    False: no se sabe de ninguno.
    """
    factura = str(numero_factura or "").strip()
    if not factura:
        return False
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        return bool(get_indexer().lookup(factura) or [])
    except Exception:  # noqa: BLE001 — sin índice no se sabe de ninguno
        return False


def aviso_de_expediente_vacio(
    numero_factura: str,
    hay_documentos: bool,
    regla_del_caso: bool = False,
    documento_que_precisa: str = "",
) -> str:
    """El aviso de que la IA no tiene ningún documento del caso, o "".

    Solo cuando se sabe: el índice del servidor contestó que la factura no
    tiene ningún soporte, no se está reconstruyendo, y no llegó ningún
    documento por otro lado (`hay_documentos`: texto de soportes, o PDF para
    la lectura directa). «Todavía no sé» no es «no hay» (ver
    `GlosaService._soportes_reales`): sin factura, sin índice o con el índice
    a medio armar, no se dice nada.

    `regla_del_caso` y `documento_que_precisa` (13-10-2026, batería 9c39ebc3):
    lo que la entidad ya precisó —el cobro doble o la diferencia de la «REGLA
    DE ESTE CASO», o el documento que la glosa nombra— no se le pide precisar
    (ver `glosa_ia_prompts._ya_lo_preciso_la_entidad`).
    """
    factura = str(numero_factura or "").strip()
    if hay_documentos or not factura:
        return ""
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        indice = get_indexer()
        if indice.lookup(factura) or []:
            return ""
        try:
            if indice.stats().get("construyendo"):
                return ""
        except Exception:  # noqa: BLE001 — sin estado, lo mismo que la relación de soportes
            pass  # adorno: sin el estado del índice, lo mismo que la relación de soportes
    except Exception:  # noqa: BLE001 — sin índice no se sabe, y no se afirma nada
        return ""
    ofrecer = "ofrecer el documento y exigirle a la entidad que precise cuál echa de menos"
    if regla_del_caso:
        # 26-11-2026 (P-251, MG-25): ya no «y que, si se confirma, reconoce ese valor».
        ofrecer = (
            "escribir que el hospital verificará el registro y lo pondrá a disposición de "
            "la entidad en la mesa de conciliación"
        )
    elif documento_que_precisa:
        from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion, oracion_que_lo_ofrece

        # 14-10-2026 (batería b5dd0fd1, SM-05): la oración que lo ofrece, no
        # «por su nombre», que la IA copiaba en el escrito. Sin un nombre limpio
        # (revisión en contra, R-01), la orden que no se copia.
        _oracion = oracion_que_lo_ofrece(documento_que_precisa)
        ofrecer = (
            f"ofrecer «{documento_que_precisa}» con esta oración, sin comillas: " + _oracion
            if _oracion
            else "ofrecer lo que la entidad echa de menos: "
            + ofrecelo_con_la_oracion(documento_que_precisa)
        ) + " (la entidad ya lo precisó, así que no le pidas precisarlo)"
    return (
        f"═══ {TITULO_SIN_SOPORTES} ═══\n"
        f"El motor buscó la factura {factura} en el servidor de radicación y no "
        "encontró ningún soporte, y en este análisis no se adjuntó ningún documento. "
        "No tienes a la vista la historia clínica, ni la epicrisis, ni ningún otro "
        "documento del caso.\n"
        "REGLA DE ESTE CASO, POR ENCIMA DE CUALQUIER OTRA INSTRUCCIÓN SOBRE SOPORTES:\n"
        "1. No escribas que un documento —historia clínica, epicrisis, protocolo, plan "
        "de manejo, orden, nota, registro— obra, se halla, reposa o consta en el "
        "expediente o en los soportes, ni que se aportó, ni lo que dice. Nadie lo ha "
        "leído, y la relación de soportes de este mismo escrito va a decir que no se "
        "encontró el expediente: el escrito se contradiría en la misma hoja, y con eso "
        "la entidad ratifica la glosa.\n"
        "2. Tampoco cierres con «SE ANEXAN: …» nombrando documentos.\n"
        "3. Lo que sí puedes hacer: argumentar con el texto de la glosa, los datos del "
        f"caso y la norma; decir qué exige la norma; {ofrecer}. El motor le avisa al "
        "auditor qué soporte debe anexar antes de radicar.\n"
        "═══ FIN DEL AVISO ═══\n"
    )
