"""Qué está pidiendo la entidad, en sus propias palabras.

POR QUÉ EXISTE (15-09-2026, señalado por el auditor).

    Glosa:     «SE OBJETA TRASLADO EN AMBULANCIA SIN SOPORTE DE RESOLUCIÓN
                INTERNA DE TARIFAS PRESENTADA EN FACTURA»

    Dictamen:  «...PRESUNTA AUSENCIA DE SOPORTE EN HISTORIA CLÍNICA, DADO QUE LA
                HISTORIA CLÍNICA INTEGRAL DEL USUARIO FUE EFECTIVAMENTE
                REMITIDA... EN CUMPLIMIENTO DE LA RESOLUCIÓN 1995 DE 1999... DE
                LA RESOLUCIÓN 839 DE 2017... DEL ANEXO TÉCNICO NO. 5 DE LA
                RESOLUCIÓN 3047 DE 2008...»

196 palabras, siete normas, y ni una sola vez las palabras «traslado»,
«ambulancia», «resolución interna» o «tarifas». Tres veces «historia clínica»,
que la entidad nunca nombró.

Ese es el defecto de fondo, y no es de redacción: el motor responde al TIPO de
glosa —«esto es una SO, hablemos de soportes»— y no a LA glosa. Recita normas
correctas sobre un asunto que nadie discutió. La entidad lo lee, ve que no le
contestaron lo que preguntó, y ratifica sin entrar al fondo. Todas las mallas de
seguridad del motor pueden estar en verde y la glosa se pierde igual.

QUÉ HACE ESTE MÓDULO. Una sola cosa, y no inventa nada: lee el texto de la
entidad y devuelve, CON LAS PALABRAS DE ELLA, qué documento o qué hecho está
echando de menos. Eso entra al prompt como lo primero que hay que contestar, y
sirve además para comprobar al final si el escrito lo contestó.

LO QUE NO HACE. No interpreta, no resume, no traduce a lenguaje jurídico y no
adivina: si el texto no trae una fórmula reconocible, devuelve vacío y el motor
sigue como antes. Preferimos no decir nada a decir lo que no está escrito.
"""

from __future__ import annotations

import re
import unicodedata

# Dónde termina lo que la entidad está pidiendo: en el punto, o en cuanto aparece
# el código del servicio, el valor objetado o el comienzo de la objeción
# siguiente. Sin este corte el «objeto» se tragaba media glosa —«la epicrisis que
# soporta la estancia u observación de urgencias 105M01 INTERNACION EN UNIDAD DE
# CUIDADO INTERMEDIO NEONATAL $ 4»— y dejaba de servir para comprobar nada.
_HASTA_AQUI = (
    r"(?=\s*[.;]"
    r"|\s*[-–—]\s*CUPS"
    r"|\s+CUPS\b"
    r"|\s+VALOR\s+OBJETADO"
    r"|\s+\d{3}[A-Z]\d{2}\b"  # 105M01, 120B01
    r"|\s+\d{6}\b"  # 740001, 903809
    r"|\s*\$"
    r"|\s+SERVICIO\s+SIN\b"
    r"|\s+SE\s+(?:OBJETA|RECONOCE|REALIZA|GLOSA)\b"
    r"|$)"
)

# Las fórmulas con que las entidades escriben lo que echan de menos. Salieron de
# las glosas reales de FAMISANAR, el Dispensario Médico, COOSALUD y el Hospital
# Naval que pasaron por la mesa de pruebas. El orden importa: la más específica
# primero, porque «SIN SOPORTE DE X» dice más que «AUSENCIA DE X».
_FORMULAS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "sin el soporte que piden",
        re.compile(
            r"\bSIN\s+(?:EL\s+|LA\s+|LOS\s+|LAS\s+)?SOPORTES?\s+(?:DE\s+|DEL\s+)?(?P<obj>.+?)"
            + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "no se evidencia",
        re.compile(
            r"\bNO\s+SE\s+(?:EVIDENCIA|APORTA|ADJUNTA|ALLEGA|ANEXA|ACREDITA|SOPORTA|REGISTRA)N?\s+"
            r"(?:EL\s+|LA\s+|LOS\s+|LAS\s+)?(?P<obj>.+?)" + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "ausencia o inconsistencia",
        re.compile(
            r"\bAUSENCIA\s+(?:TOTAL,?\s*)?(?:PARCIAL\s+)?(?:O\s+INCONSISTENCIA\s+)?"
            r"(?:DE|EN|DEL)\s+(?:LA\s+|EL\s+|LOS\s+|LAS\s+)?(?P<obj>.+?)" + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "falta el documento",
        re.compile(
            r"\b(?:FALTA|CARECE)\s+(?:DE\s+)?(?:LA\s+|EL\s+|LOS\s+|LAS\s+)?(?P<obj>.+?)"
            + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "mayor valor cobrado",
        re.compile(
            r"\bMAYOR\s+VALOR\s+COBRADO\s+(?:DE\s+ACUERDO\s+A\s+|SEG[ÚU]N\s+|FRENTE\s+A\s+)?"
            r"(?P<obj>.+?)" + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "no está en la cobertura",
        re.compile(
            r"\bNO\s+EST[ÁA]N?\s+INCLUID[OA]S?\s+EN\s+(?P<obj>LA\s+RESPECTIVA\s+COBERTURA"
            r"|EL\s+PLAN\s+DE\s+BENEFICIOS(?:\s+EN\s+SALUD)?)" + _HASTA_AQUI,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
)

# Palabras que salen en CUALQUIER dictamen y por eso no prueban que el escrito
# haya ido al punto. Si lo único que coincide es «RESOLUCIÓN» o «FACTURA», el
# escrito no contestó nada: esas dos aparecen hasta cuando habla de otra cosa.
_PALABRAS_DE_RELLENO = frozenset(
    """RESOLUCION RESOLUCIONES DECRETO DECRETOS LEY LEYES ARTICULO ARTICULOS NORMA
    NORMAS NORMATIVA FACTURA FACTURAS FACTURADO FACTURACION GLOSA GLOSAS OBJECION
    OBJETADO SOPORTE SOPORTES SERVICIO SERVICIOS VALOR VALORES ENTIDAD ENTIDADES
    SALUD CONTRATO CONTRATOS CONTRATADA CONTRATADO PACTADO PACTADA PACTADOS ANEXO
    ANEXOS TECNICO CODIGO CODIGOS CUPS PESOS TOTAL PARCIAL PRESENTADA PRESENTADO
    RESPECTIVA RESPECTIVO ACUERDO USUARIO PACIENTE ATENCION COBRO COBRADO
    PROCEDIMIENTO PROCEDIMIENTOS INCONSISTENCIA AUSENCIA DEMAS SEGUN PARA POR CON
    ESTABLECIDOS ESTABLECIDO RELACIONADOS RELACIONADO JUSTIFICADOS JUSTIFICADO
    INCLUIDOS INCLUIDO VIENEN RESPECTIVA RESPECTIVO PRESUNTA PRESUNTO
    LOS LAS DEL QUE UNA UNO SUS ENTRE SOBRE COMO ESTE ESTA ESTOS ESTAS""".split()
)

_MIN_LETRAS = 4


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn"
    )


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", _sin_tildes(texto or "").upper()).strip()


def _palabras_que_importan(frase: str) -> list[str]:
    """Las palabras de la frase que de verdad distinguen ESTE reclamo de otro.

    Se descartan las que salen en cualquier dictamen: si el escrito sólo coincide
    en «RESOLUCIÓN» y «FACTURA», no contestó nada.
    """
    vistas: dict[str, None] = {}
    for palabra in re.findall(r"[A-ZÑ]{%d,}" % _MIN_LETRAS, _normalizar(frase)):
        if palabra not in _PALABRAS_DE_RELLENO:
            vistas.setdefault(palabra, None)
    return list(vistas)


def lo_que_echa_de_menos(texto_glosa: str) -> dict:
    """Qué reclama la entidad, con sus palabras. Diccionario vacío si no se sabe.

    Devuelve:
      · `formula`  — con qué fórmula lo escribió la entidad (para la bitácora).
      · `objeto`   — la frase literal, tal cual la escribió ella.
      · `claves`   — las palabras que de verdad distinguen este reclamo.
    """
    texto = (texto_glosa or "").strip()
    if not texto:
        return {}
    for nombre, patron in _FORMULAS:
        m = patron.search(texto)
        if not m:
            continue
        objeto = re.sub(r"\s+", " ", (m.group("obj") or "").strip(" -–—.,;:")).strip()
        # Una palabra suelta no es un reclamo; una parrafada tampoco es el objeto.
        if not (6 <= len(objeto) <= 220):
            continue
        claves = _palabras_que_importan(objeto)
        if not claves:
            continue
        return {"formula": nombre, "objeto": objeto, "claves": claves}
    return {}


def el_escrito_contesta(dictamen: str, reclamo: dict) -> bool:
    """¿El escrito habla de lo que la entidad reclamó?

    Basta con que nombre UNA de las palabras que distinguen el reclamo. Es a
    propósito un listón bajo: se trata de cazar al escrito que se fue por otro
    lado por completo, no de calificar la redacción.
    """
    if not reclamo or not reclamo.get("claves"):
        return True  # sin reclamo reconocido no hay nada que exigir
    texto = _normalizar(dictamen)
    return any(clave in texto for clave in reclamo["claves"])


def instruccion_para_la_ia(reclamo: dict) -> str:
    """Lo primero que tiene que leer la IA: qué le preguntaron."""
    if not reclamo:
        return ""
    return (
        "═══ LO QUE LA ENTIDAD ESTÁ RECLAMANDO — CONTESTÁ ESTO ═══\n"
        f"Con sus palabras: «{reclamo['objeto']}»\n\n"
        "ESTA ES LA PREGUNTA. No la reformules ni la cambies por otra parecida.\n"
        "1. El PRIMER párrafo tiene que hablar de eso, nombrándolo con esas mismas "
        "palabras. Si la entidad pidió una resolución interna de tarifas, el escrito "
        "dice «resolución interna de tarifas» — no «los soportes» ni «la historia "
        "clínica».\n"
        "2. Citar normas NO es contestar. Un escrito con siete resoluciones que no "
        "nombra lo que le pidieron es un escrito que la entidad da por no contestado, "
        "y descuenta. Las normas van DESPUÉS del argumento, y sólo las que sostienen "
        "ESE argumento.\n"
        "3. Si el documento que piden no está, decilo y ofrecelo. Eso vale más que "
        "una página de normas: la entidad discute con quien le contesta.\n"
        "═══════════════════════════════════════════════════════\n"
    )


def aviso_de_que_no_contesto(reclamo: dict) -> str:
    """El motivo de bloqueo cuando el escrito se fue por otro lado."""
    if not reclamo:
        return ""
    return (
        "EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ. La entidad reclama "
        f"«{reclamo['objeto']}» y el escrito no lo nombra ni una vez. Responde a otra "
        "cosa —normalmente al tipo de glosa, no a esta glosa— y cita normas correctas "
        "sobre un asunto que nadie discutió. La entidad lo lee, ve que no le "
        "contestaron, y ratifica sin entrar al fondo. Use «Refinar con IA» y pídale "
        "que conteste eso, con esas palabras."
    )
