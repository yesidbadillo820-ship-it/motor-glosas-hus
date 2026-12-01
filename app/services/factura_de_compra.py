"""La glosa del Dispensario por «dispositivo sin factura de compra»: el texto del 17-09.

DE DÓNDE SALE (17-09-2026). El Dispensario Médico de Bucaramanga objeta el
material de osteosíntesis y los insumos médico-quirúrgicos diciendo que no
están soportados con la factura de compra del proveedor. Ese día se armó la
respuesta y quedó en el bot `tools/glosas_dispensario/respuestas_osteosintesis.py`
(RESPONDER_OSTEOSINTESIS.cmd), que contesta los lotes del export del DGH:

  · si el código es un FMO del Anexo No. 9, con el precio del anexo, la
    Resolución 100 de 2026 y la fecha en que se le comunicó a la entidad;
  · si no lo es (los FMQ), solo con lo que es cierto: la factura de compra no
    es un soporte exigible.

POR QUÉ VIVE ACÁ (29-09-2026, GL-4675). El motor de la pantalla no tenía ese
texto. Con la microguía FMQ6276 de la HUS0000541440 —«NO SE EVIDENCIA FRA DE
COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR»— escribió la IA: dijo que la
factura de compra y la cotización «HAN SIDO ENTREGADOS EN LOS CATORCE SOPORTES
LISTADOS» y salió con 81 % ENVIAR. Yesid lo había decidido el 28-09: esa glosa
se contesta con el argumento del 17-09. Ahora el bot y el motor escriben con
este mismo módulo; no hay dos copias del texto que se puedan separar.

LO QUE SE LE AGREGÓ EL 29-09. Si la entidad pide también la cotización, el
escrito la nombra junto a la factura de compra. La cotización tampoco está en
el Anexo Técnico 1 de la Resolución 1885 de 2024, en ninguna de sus listas (lo
comprueba una prueba contra `data/anexos_soportes.json`).
"""

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.services import maos

# ─── El sustento que se cita, verificado contra la fuente ─────────────────
# No se parafrasea: si el hospital lo pone entre comillas, la entidad lo
# compara contra el original.
SOPORTES_QUIRURGICOS = (
    "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO DEL ANEXO TÉCNICO No. 1 "
    "DE LA RESOLUCIÓN 1885 DE 2024 —«SERVICIOS DE INTERNACIÓN O PROCEDIMIENTOS "
    "QUIRÚRGICOS»— ENUMERA DE MANERA TAXATIVA LOS SOPORTES DE COBRO EXIGIBLES, "
    "Y LA FACTURA DE COMPRA DEL PROVEEDOR NO FIGURA ENTRE ELLOS. EL ARTÍCULO 21 "
    "DEL DECRETO 4747 DE 2007 DISPONE QUE «LA ENTIDAD RESPONSABLE DEL PAGO NO "
    "PODRÁ EXIGIR SOPORTES ADICIONALES A LOS DEFINIDOS PARA EL EFECTO POR EL "
    "MINISTERIO DE LA PROTECCIÓN SOCIAL»"
)
# La misma frase cuando la entidad pide también la cotización.
_NO_FIGURA = "Y LA FACTURA DE COMPRA DEL PROVEEDOR NO FIGURA ENTRE ELLOS"
_NO_FIGURAN = "Y NI LA FACTURA DE COMPRA DEL PROVEEDOR NI LA COTIZACIÓN FIGURAN ENTRE ELLOS"

SUSTENTO_TARIFARIO = (
    "LA TARIFA INSTITUCIONAL SE SUSTENTA EN EL ARTÍCULO 87 DEL DECRETO 2423 DE "
    "1996, QUE FACULTA A LA INSTITUCIÓN PRESTADORA PARA FIJAR EL VALOR DE LO NO "
    "PREVISTO EN EL MANUAL TARIFARIO, EN CONCORDANCIA CON EL ARTÍCULO 1 DEL "
    "DECRETO 887 DE 2001"
)

# El listado del Anexo Técnico 1 de la Resolución 1885 de 2024 rige para los
# servicios prestados desde el 1 de abril de 2026; los anteriores van con el
# Anexo Técnico 5 de la Resolución 3047 de 2008 (`anexos_soportes.ANEXOS_QUE_DECIDEN`),
# que el motor no tiene cargado. Para esos no se escribe este texto.
RIGE_EL_ANEXO_DE_LA_1885 = date(2026, 4, 1)

# Lo que el panel de soportes llama así (`catalogo_glosas.SOPORTE_QUE_EL_MOTOR_NO_VE`).
# Con estas mismas palabras el panel deja de pedirlos cuando el escrito
# contesta que no son exigibles.
NO_EXIGIBLE_FACTURA = "la factura de compra del material"
NO_EXIGIBLE_COTIZACION = "la cotización avalada por la entidad"

# ─── Lo que pide la causal cuando no es de tarifa ─────────────────────────
# Sólo las que están verificadas contra el Anexo Técnico No. 1 de la
# Resolución 1885 de 2024. Las demás no llevan pista: el auditor la busca.
OTRO_SOPORTE: dict[str, str] = {
    "SO08": (
        " Esta causal es de apoyo diagnóstico: el Anexo Técnico No. 1 exige que "
        "tanto el RESULTADO como la INTERPRETACIÓN queden consignados en la "
        "historia clínica (numeral 2.8.5 para internación y cirugía). Se contesta "
        "anexando el informe del estudio y señalando la evolución donde se "
        "interpretó. Si no existen, la glosa está bien puesta."
    ),
}


# ─── Lo que dice la observación ───────────────────────────────────────────

_RE_PCT = re.compile(r"(?<![\d.,])(\d{1,3})\s*(?:%|PORCIENTO|POR\s*CIENTO)", re.I)
# Un porcentaje escrito, se entienda o no («12,5 %» no se entiende como entero).
_RE_ALGUN_PCT = re.compile(r"\d\s*(?:%|PORCIENTO|POR\s*CIENTO)", re.I)
_RE_COMPRA = re.compile(r"FACTURA\s+DE\s+COMPRA|FRA\s+DE\s+COMPRA", re.I)
# 30-11-2026 (lote DETALLE del Dispensario, HUS0000569247 #3, FMQ1352): el
# Dispensario escribe también «SIN LISTADO DE PRECIOS». Con «LISTA» solo, ese
# insumo no llegaba a PARA CONFIRMAR con el aviso del numeral 2.8.8 (P-24).
_RE_PRECIOS = re.compile(r"LISTA(?:DO)?\s+DE\s+PRECIOS|SOBRECOSTO|PRECIO\s+EFECTIVO", re.I)

# 29-09-2026 — PARA EL MOTOR NO BASTA CON QUE LA NOMBRE: TIENE QUE ECHARLA DE
# MENOS. El escrito arranca «SU ENTIDAD OBJETA… POR NO ENCONTRARLO SOPORTADO
# CON LA FACTURA DE COMPRA». Si la entidad escribió «SE ANEXA FACTURA DE COMPRA
# PERO EL VALOR LA SUPERA», eso es falso, y es lo primero que ella lee.
#
# La negación tiene que caer SOBRE la factura de compra: entre las dos solo
# caben palabras de paso («LA», «DE», «SOPORTE DE», «LA RESPECTIVA», «EN LOS
# SOPORTES») u otro documento que también echa de menos («COTIZACION AVALADA
# NI FRA DE COMPRA»). O va detrás: «FACTURA DE COMPRA NO APORTADA». Lo
# enseñaron las dos revisiones del 29-09: «NO SE EVIDENCIA AUTORIZACION, SE
# ADJUNTA FACTURA DE COMPRA» niega la autorización, «FALTA FIRMA EN LA FACTURA
# DE COMPRA APORTADA» dice que la factura sí está, y «POR FALTA DE FACTURA DE
# COMPRA», «NO HAY FACTURA DE COMPRA» o «NO SE ANEXA LA RESPECTIVA…» sí la
# echan de menos.
_NEGACION = (
    r"(?:\bSIN|\bNO\s+(?:SE\s+)?(?:EVIDENCIAN?|APORTAN?|ADJUNTAN?|ALLEGAN?|ANEXAN?"
    r"|ACREDITAN?|PRESENTAN?|SOPORTAD[OA]S?|SOPORTAN?|REGISTRAN?|ENCUENTRAN?)"
    r"|\bNO\s+(?:HAY|EXISTEN?)|\bFALTAN?|\bAUSENCIA|\bCARECEN?)"
)
# Una palabra por vuelta y nunca dos maneras de leer la misma: sin eso, «CON LA»
# repetido hacía que la búsqueda tardara segundos (revisión del 29-09).
# «EN» sí, pero no «EN LA FACTURA DE COMPRA»: «NO SE EVIDENCIA EL LOTE EN LA
# FACTURA DE COMPRA» dice dónde se buscó, o sea que la factura está (tercera
# revisión del 29-09).
# «EVIDENCIA» también: «SIN EVIDENCIA DE FACTURA DE COMPRA DE CASA COMERCIAL»
# (HUS0000568235, lote del Dispensario del 26-10-2026).
_DE_PASO = (
    r"(?:(?:EL|LA|LOS|LAS|UN|UNA|DE|DEL|CON|SU|SUS|COPIA|SOPORTE|SOPORTES|EVIDENCIA|RESPECTIVA"
    r"|RESPECTIVO|RESPECTIVAS|RESPECTIVOS|CORRESPONDIENTE|CORRESPONDIENTES|DEBIDA|DEBIDO"
    r"|EN(?!\s+(?:(?:LA|LAS|SU|SUS)\s+)?(?:FACTURAS?|FRA|FACT)\b))"
    r"\s+){0,6}"
)
_LA_FACTURA_DE_COMPRA = r"(?:FACTURAS?|FRA\.?|FACT\.?)\s+DE\s+COMPRA"
_Y_O = r"(?:Y/O|Y|NI|O|E|ASI\s+COMO|ASÍ\s+COMO)"
_LA_COTIZACION = r"COTIZACI[ÓO]N(?:ES)?"
# Otro documento que también echa de menos, pegado con «Y», «NI», «Y/O»…:
# «NO SE EVIDENCIA COTIZACION AVALADA POR SANIDAD MILITAR NI FRA DE COMPRA»,
# «NO SE EVIDENCIA CONTRATO NI FACTURA DE COMPRA». Hasta seis palabras.
# El conector va aparte, con espacio o coma: pegado a la palabra anterior, la
# «E» final de «DE» contaba como «E» de conector (tercera revisión del 29-09).
_OTRO_DOCUMENTO = (
    r"(?:(?:[A-ZÁÉÍÓÚÑ]+\s+){0,5}[A-ZÁÉÍÓÚÑ]+(?:\s*,\s*|\s+)" + _Y_O + r"\s+" + _DE_PASO + r")?"
)
_FALTA_LA_COMPRA = re.compile(
    _NEGACION + r"\s+" + _DE_PASO + _OTRO_DOCUMENTO + _LA_FACTURA_DE_COMPRA,
    re.I,
)
# Detrás de la factura: el participio («NO APORTADA»), o el verbo con «SE»
# («NO SE APORTA»). Sin el «SE», «LA FACTURA DE COMPRA NO PRESENTA REGISTRO
# SANITARIO» habla de lo que dice la factura, que sí está.
_COMPRA_NO_APORTADA = re.compile(
    _LA_FACTURA_DE_COMPRA
    + r"(?:\s+DEL\s+PROVEEDOR)?\s+NO\s+(?:(?:APORTAD|ANEXAD|ADJUNTAD|ALLEGAD|EVIDENCIAD)[OA]S?"
    r"|SE\s+(?:APORTAN?|ANEXAN?|ADJUNTAN?|EVIDENCIAN?|PRESENTAN?|ENCUENTRAN?|ALLEGAN?))\b",
    re.I,
)
# La cotización cuenta si la niega su propia frase («NO SE EVIDENCIA COTIZACION
# AVALADA…») o si va pegada a la factura que falta («…FACTURA DE COMPRA Y/O
# COTIZACION», «…DEL PROVEEDOR NI COTIZACION», «, ASI COMO COTIZACION»). En «SIN
# FACTURA DE COMPRA, SE ADJUNTA COTIZACION» la cotización está.
_FALTA_LA_COTIZACION = re.compile(_NEGACION + r"\s+" + _DE_PASO + _LA_COTIZACION, re.I)
_COMPRA_Y_COTIZACION = re.compile(
    _LA_FACTURA_DE_COMPRA
    + r"(?:\s+DEL\s+PROVEEDOR)?\s*,?\s*"
    + _Y_O
    + r"\s+"
    + _DE_PASO
    + _LA_COTIZACION,
    re.I,
)

# Las formas con que el Dispensario la pide, vistas en lotes reales. Solo con
# una de ellas el texto puede salir LISTO. Con cualquier otra que el motor
# reconozca, sale igual pero NO LISTO, pidiendo confirmar que la entidad echa
# de menos la factura: el escrito empieza diciendo eso, y tres revisiones
# encontraron frases donde la factura sí estaba (29-09). Un error de lectura
# nunca sale en verde.
_FORMAS_VISTAS = (
    re.compile(r"\bNO\s+SOPORTAD[OA]\s+CON\s+(?:LA\s+)?FACTURA\s+DE\s+COMPRA\b", re.I),
    re.compile(r"\bSIN\s+SOPORTE\s+DE\s+(?:LA\s+)?FACTURA\s+DE\s+COMPRA\b", re.I),
    re.compile(r"\bNO\s+SE\s+EVIDENCIA\s+(?:LA\s+)?(?:FRA|FACTURA)\s+DE\s+COMPRA\b", re.I),
    re.compile(r"\bNO\s+HAY\s+FACTURA\s+DE\s+COMPRA\b", re.I),
    # HUS0000568235, lote del 26-10-2026.
    re.compile(r"\bSIN\s+EVIDENCIA\s+DE\s+(?:LA\s+)?FACTURA\s+DE\s+COMPRA\b", re.I),
)

# ─── Lo que sobra de la observación ───────────────────────────────────────
# 29-09-2026 (cuarta revisión). El seguro de las formas vistas pedía que la
# frase conocida APARECIERA, no que fuera toda la observación: «…AUTORIZACION
# VENCIDA, NO HAY FACTURA DE COMPRA» o «… ADEMAS EL MATERIAL ESTA INCLUIDO EN
# LOS DERECHOS DE SALA» salían listos sin contestar lo otro. Ahora se le quita
# a la observación todo lo que el texto del 17-09 contesta —la frase de la
# factura, la cotización, el porcentaje, el nombre del servicio, las fórmulas
# de siempre del Dispensario— y si sobra una palabra con contenido, el escrito
# no puede salir listo: se pide confirmar, con lo que sobró a la vista.
_LO_QUE_EL_TEXTO_EXPLICA = tuple(
    re.compile(p, re.I)
    for p in (
        r"\bSE\s+(?:OBJETA|GLOSA)N?\b",
        r"\b(?:EL\s+)?\d{1,3}(?:[.,]\d+)?\s*(?:%|PORCIENTO|POR\s*CIENTO)"
        r"(?:\s+DE\s+SU\s+PRECIO\s+FACTURADO)?",
        # 24-11-2026 (HUS0000574715): «…INSUMOS Y O MATERIAL PARA CIRUGÍA NO SOPORTADO
        # CON FACTURA DE COMPRA» es la misma frase con otra palabra.
        r"\b(?:EL\s+)?(?:MATERIAL\s+DE\s+PROCEDIMIENTO|DISPOSITIVOS?\s+M[ÉE]DICOS?"
        r"|INSUMOS?\s+(?:Y\s+O\s+|Y/O\s+)?MATERIAL\s+(?:DE\s+OSTEOS[ÍI]NTESIS|PARA\s+CIRUG[ÍI]A)"
        r"|INSUMOS?\s+M[ÉE]DICO\s*-?\s*QUIR[ÚU]RGICOS?|MATERIAL\s+DE\s+OSTEOS[ÍI]NTESIS"
        r"|MATERIAL\s+PARA\s+CIRUG[ÍI]A|MAOS)\b",
        r"\b(?:Y|NI|Y/O)\s+(?:LA\s+|UNA\s+)?COTIZACI[ÓO]N(?:ES)?(?:\s+AVALADAS?)?"
        r"(?:\s+POR\s+SANIDAD\s+MILITAR)?",
        r"\bPARA\s+SU\s+RESPECTIVO\s+COBRO\b",
        r"\bDEL\s+PROVEEDOR\b|\bDE\s+(?:LA\s+)?CASA\s+COMERCIAL\b",
        # Lote del 03-11-2026 (HUS0000570417, HUS0000569605): «SE OBJETA INSUMOS
        # DE MOT SIN SOPORTE DE FACTURA DE COMPRA NO SE RECONOCE PRECIO
        # INSTITUCIONAL EN ATENCION SIN CONTRATO SE RECONOCERA VALOR FACTURA
        # OBJETANDO EL 30% DEL VALOR PRESENTADO QUE DE NO PRESENTARSE SERA
        # OBJECCION TOTAL». El precio institucional lo contesta el anexo (o el
        # acto de Costos), y el «sin contrato» lo mira además
        # `lo_que_el_texto_no_contesta`, que sabe si el escrito lo contesta.
        r"\bINSUMOS?\s+DE\s+(?:MOT|QUI\w*RGICOS?)\b",
        r"\bNO\s+SE\s+RECONOCE\s+(?:EL\s+)?PRECIO\s+INSTITUCIONAL\s+EN\s+ATENCI[ÓO]N"
        r"\s+SIN\s+CONTRATO\b",
        r"\bSE\s+RECONOCER[ÁA]\s+(?:EL\s+)?VALOR\s+(?:DE\s+LA\s+)?FACTURA\s+OBJETANDO\b",
        r"\bDEL\s+VALOR\s+PRESENTADO\b",
        r"\bQUE\s+DE\s+NO\s+PRESENTARSE\s+SER[ÁA]\s+OBJECC?I[ÓO]N\s+TOTAL\b",
    )
)
_PALABRAS_VACIAS = frozenset(
    "DE LA EL LOS LAS DEL AL Y O E A EN CON POR PARA SU SUS UN UNA".split()
)


# Lo que el DGH le pega a la observación y que no es lo que objeta la entidad
# (lote del 03-11-2026): el nombre de la causal al comienzo —«SO4201
# SOPORTES-LISTA DE PRECIOS - EXISTE AUSENCIA TOTAL PARCIAL O INCONSISTENCIA DE
# LA LISTA DE PRECIOS:»— y el valor al final —«…OBJECCION TOTAL$390420»—. Con
# ellos, «AUSENCIA» e «INCONSISTENCIA DE LA LISTA DE PRECIOS» salían como
# objeciones que el texto no contesta, y el escrito quedaba NO LISTO.
# 24-11-2026: hasta 400 letras. La descripción oficial de la SO0601 que trae el
# Dispensario («…DISPOSITIVOS MÉDICOS - EXISTE AUSENCIA TOTAL PARCIAL O
# INCONSISTENCIA… QUE SEAN MOTIVO DE COBRO ADICIONAL:») tiene 229, y con el tope de
# 160 se quedaba en la observación y se leía como otra objeción: los cuatro
# tornillos de la HUS0000574715 salían NO LISTO, «responde a otra cosa», en la
# medición del libro del 17-11. Termina en el primer «:», que es donde empieza el
# motivo.
_NOMBRE_DE_LA_CAUSAL = re.compile(
    r"^\s*(?P<causal>[A-Z]{2}\d{4})\s+SOPORTES\s*-\s*[^:]{3,400}:\s*", re.IGNORECASE
)
_VALOR_AL_FINAL = re.compile(r"\s*\$\s*\d[\d.,]*\s*$")


def observacion_limpia(observacion: str, causal: str = "") -> str:
    """La observación sin el nombre de su propia causal ni el valor del final."""
    t = re.sub(r"\s+", " ", observacion or "").strip()
    m = _NOMBRE_DE_LA_CAUSAL.match(t)
    if m and (not causal or m.group("causal").upper() == causal.upper()):
        t = t[m.end() :]
    return _VALOR_AL_FINAL.sub("", t).strip()


def lo_que_sobra(observacion: str, descripcion: str = "", codigo: str = "") -> str:
    """Lo que dice la observación además de lo que contesta el texto del 17-09.

    Cadena vacía si no sobra nada con contenido.
    """
    t = re.sub(r"\s+", " ", observacion or "").upper()
    for patron in _FORMAS_VISTAS + _LO_QUE_EL_TEXTO_EXPLICA:
        t = patron.sub(" ", t)
    del_servicio = set(re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", f"{descripcion} {codigo}".upper()))
    palabras = [
        p
        for p in re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", t)
        if p not in _PALABRAS_VACIAS and p not in del_servicio and len(p) > 1
    ]
    resto = " ".join(palabras)
    return resto if len(resto) <= 100 else resto[:100].rsplit(" ", 1)[0] + "…"


# Lo que el texto del 17-09 no contesta aunque la frase no empiece con una
# negación: objeciones de otra familia que el Dispensario mete en la misma
# observación. Si aparecen, el escrito queda NO LISTO y lo dice.
_OTRA_OBJECION = re.compile(
    r"\bAUTORIZACI[ÓO]N|\bORDEN(?:ES)?\s+M[ÉE]DICAS?|\bPERTINEN|\bCANTIDAD(?:ES)?\b"
    r"|\bDUPLICAD|\bRE[ÚU]SO\b|\bNO\s+CORRESPONDE|\bNO\s+SE\s+(?:UTILIZ|REALIZ|USO|USÓ)",
    re.I,
)
# Lo que la entidad dice que SÍ está: no es una objeción.
_LO_TIENE = re.compile(
    r"(?<!NO\s)\bSE\s+(?:ADJUNTAN?|ANEXAN?|APORTAN?|ALLEGAN?|EVIDENCIAN?|ENCUENTRAN?|PRESENTAN?)\b"
    r"|(?<!NO\s)\b(?:ADJUNTAD|ANEXAD|APORTAD|ALLEGAD)[OA]S?\b",
    re.I,
)
_NEGACION_AL_INICIO = re.compile(_NEGACION + r"\b", re.I)
# «SIN» que no niega un documento.
_SIN_QUE_NO_OBJETA = re.compile(
    r"\bSIN\s+(?:EMBARGO|PERJUICIO|IVA|EXCEPCI[ÓO]N|DUDA|LUGAR)\b", re.I
)


def porcentaje_objetado(observacion: str) -> int | None:
    """El porcentaje que la entidad dice estar objetando, si lo dice sin dudas.

    Con decimales («12,5 %») o con dos porcentajes distintos («SE RECONOCE EL
    75 % Y SE GLOSA EL 25 %») no se escoge uno: se devuelve None.
    """
    vistos = {int(m.group(1)) for m in _RE_PCT.finditer(observacion or "")}
    vistos = {p for p in vistos if 1 <= p <= 100}
    if len(vistos) != 1:
        return None
    if len(_RE_ALGUN_PCT.findall(observacion or "")) != len(_RE_PCT.findall(observacion or "")):
        return None  # hay uno que no se entendió, como «12,5 %»
    return vistos.pop()


def es_de_este_lote(observacion: str) -> bool:
    """¿La observación habla de factura de compra o de lista de precios?"""
    t = observacion or ""
    return bool(_RE_COMPRA.search(t) or _RE_PRECIOS.search(t))


def pide_factura_de_compra(observacion: str) -> bool:
    """¿La entidad echa de menos la factura de compra? Es lo que dispara el texto."""
    t = re.sub(r"\s+", " ", observacion or "")
    return bool(_FALTA_LA_COMPRA.search(t) or _COMPRA_NO_APORTADA.search(t))


def forma_vista(observacion: str) -> bool:
    """¿La pide con una de las formas vistas en lotes reales del Dispensario?"""
    t = re.sub(r"\s+", " ", observacion or "")
    return any(p.search(t) for p in _FORMAS_VISTAS)


def pide_cotizacion(observacion: str) -> bool:
    """¿Echa de menos también una cotización? Entonces el escrito la nombra."""
    t = re.sub(r"\s+", " ", observacion or "")
    if _FALTA_LA_COTIZACION.search(t):
        return True
    return pide_factura_de_compra(t) and bool(_COMPRA_Y_COTIZACION.search(t))


def lo_que_el_texto_no_contesta(
    observacion: str, *, contesta_la_cotizacion: bool = False, contesta_el_contrato: bool = False
) -> list[str]:
    """Lo demás que la entidad objeta y el texto del 17-09 no contesta.

    29-09-2026 (revisiones). «…NO SOPORTADO CON FACTURA DE COMPRA. ADEMAS NO SE
    EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO NI ORDEN MEDICA»: el texto contesta
    la factura de compra y nada de lo otro. En auditoría callar sobre un
    concepto es aceptarlo.

    Se parte cada frase por sus conectores («Y», «NI», «Y/O», comas), porque lo
    que va pegado a la factura también cuenta: «…FACTURA DE COMPRA NI
    AUTORIZACION». Contestado queda: la factura de compra, la cotización si el
    escrito la nombra, y el «sin contrato» si el escrito lleva su respuesta.
    """
    t = re.sub(r"\s+", " ", observacion or "")
    faltan: list[str] = []

    def _anotar(pedazo: str) -> None:
        pedazo = pedazo.strip(" ,-–—")
        if len(pedazo) < 4 or (not _NEGACION_AL_INICIO.match(pedazo) and _LO_TIENE.search(pedazo)):
            return
        if re.search(_LA_FACTURA_DE_COMPRA, pedazo, re.I):
            return
        if contesta_la_cotizacion and re.search(_LA_COTIZACION, pedazo, re.I):
            return
        if contesta_el_contrato and re.search(
            r"\bCONTRATO\b|ACUERDO\s+DE\s+VOLUNTADES|\bCONVENIO\b", pedazo, re.I
        ):
            return
        corto = pedazo if len(pedazo) <= 80 else pedazo[:80].rsplit(" ", 1)[0] + "…"
        if corto not in faltan:
            faltan.append(corto)

    for frase in re.split(r"[.;:]", t):
        if not frase.strip():
            continue
        negaciones = [
            m
            for m in re.finditer(_NEGACION + r"\b", frase, re.I)
            if not _SIN_QUE_NO_OBJETA.match(frase, m.start())
        ]
        for i, m in enumerate(negaciones):
            fin = negaciones[i + 1].start() if i + 1 < len(negaciones) else len(frase)
            trozo = frase[m.start() : fin]
            pedazos = re.split(r",|\s(?:Y/O|Y|NI|O|E|ASI COMO|ASÍ COMO)\s", trozo, flags=re.I)
            # El primero lleva la negación. Los demás son lo que va pegado a
            # ella si son cortos («NI AUTORIZACION», «, ORDEN MEDICA»); uno
            # largo ya es otra frase, y de esa se mira solo lo de abajo.
            _anotar(pedazos[0])
            for pedazo in pedazos[1:]:
                if len(pedazo.split()) <= 6:
                    _anotar(pedazo)
        # Las objeciones de otra familia, aunque no empiecen con una negación.
        # Se anota desde la palabra misma: con lo de antes, «…FACTURA DE COMPRA
        # AUTORIZACION» se daba por contestado por traer la factura.
        for m in _OTRA_OBJECION.finditer(frase):
            if any(m.group(0).upper() in f.upper() for f in faltan):
                continue
            fin = frase.find(" ", min(len(frase), m.end() + 40))
            _anotar(frase[m.start() : fin if fin != -1 else len(frase)])
    return faltan


def _pesos(valor: Any) -> str:
    """`$1.234.567`, igual que `tools/_dinero.a_texto`: punto de miles y sin centavos."""
    if valor is None:
        return ""
    pesos = Decimal(str(valor)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return "$" + f"{int(pesos):,}".replace(",", ".")


# ─── La clasificación ─────────────────────────────────────────────────────


def clasificar_renglon(**kw: Any) -> dict[str, Any]:
    """Decide con qué se contesta este renglón, y qué hay que verificar antes.

    A «Verificar» se le suma, fuera de lo del precio, lo que el texto no puede
    dar por cierto (29-09): que la observación de verdad eche de menos la
    factura de compra —el escrito empieza diciéndolo— y lo que la observación
    dice además. El bot lo muestra en su columna; el motor, en «confirme».
    """
    caso = _clasificar_renglon(**kw)
    if caso["tipo"] == "OTRA CAUSAL":
        return caso
    avisos: list[str] = []
    obs = str(caso["observacion"])
    if not pide_factura_de_compra(obs):
        avisos.append(
            "La observación no dice que falte la factura de compra, y el escrito empieza "
            "diciendo que el insumo no está soportado con ella: confirme antes de radicar."
        )
    resto = lo_que_sobra(obs, str(caso["descripcion"]), str(caso["codigo"]))
    if resto:
        avisos.append(
            f"La observación dice además «{resto}», y el texto del 17-09 no lo contesta: "
            "contéstelo, o confirme que no hace falta, antes de radicar."
        )
    if avisos:
        caso["verificar"] = (str(caso["verificar"]) + " " + " ".join(avisos)).strip()
    return caso


def _clasificar_renglon(
    *,
    codigo: str,
    descripcion: str,
    observacion: str,
    causal: str = "",
    fecha: Any = None,
    objetado: int | None = None,
) -> dict[str, Any]:
    """Decide con qué se contesta este renglón, o si no se contesta con este texto."""
    codigo = (codigo or "").strip()
    descripcion = re.sub(r"\s+", " ", descripcion or "").strip()
    observacion = re.sub(r"\s+", " ", observacion or "").strip()
    causal = (causal or "").strip().upper()
    pct = porcentaje_objetado(observacion)

    base: dict[str, Any] = {
        "fecha": fecha,
        "causal": causal,
        "codigo": codigo,
        "descripcion": descripcion,
        "observacion": observacion,
        "valor_objetado": objetado,
        "porcentaje": pct,
        "cotizacion": pide_cotizacion(observacion),
        # Dice un porcentaje que no se pudo leer («12,5 %», o dos distintos).
        "porcentaje_ilegible": pct is None and bool(_RE_ALGUN_PCT.search(observacion)),
        "facturado": None,
        "ficha": None,
        "verificar": "",
    }

    if not es_de_este_lote(observacion):
        base["tipo"] = "OTRA CAUSAL"
        base["verificar"] = (
            "La observación no habla de factura de compra ni de lista de precios, "
            "así que esta glosa NO se contesta con el tarifario institucional ni se "
            "radica con la plantilla de este lote."
            + OTRO_SOPORTE.get(causal[:4], OTRO_SOPORTE.get(causal[:2], ""))
        )
        return base

    # 1) El código FMO, tal cual, en el anexo que regía ese día.
    ficha = maos.buscar(codigo, fecha) if codigo.upper().startswith("FMO") else None
    if ficha:
        base["tipo"] = "TARIFA LISTADA"
        base["ficha"] = ficha
        base["facturado"] = ficha["precio"]
        if pct and objetado and round(ficha["precio"] * pct / 100) != objetado:
            base["verificar"] = (
                f"El {pct} % de la tarifa del anexo ({_pesos(ficha['precio'])}) no da "
                f"{_pesos(objetado)}. Puede ser más de una unidad: confirme la cantidad "
                "facturada antes de radicar."
            )
        # 29-09-2026 — sin porcentaje, la entidad objeta el valor entero, y el
        # escrito dice que lo facturado es «EXACTAMENTE» el precio del anexo.
        # Eso solo es cierto si los dos valores son iguales.
        if not pct and objetado and int(round(float(ficha["precio"]))) != int(objetado):
            base["verificar"] = (
                f"Lo objetado ({_pesos(objetado)}) no es el precio del anexo "
                f"({_pesos(ficha['precio'])}). Puede ser más de una unidad o un "
                "porcentaje que la observación no dice: confirme la cantidad "
                "facturada antes de radicar."
            )
        if base["porcentaje_ilegible"]:
            base["verificar"] = (
                "La observación dice un porcentaje que el motor no pudo leer (con "
                "decimales, o dos porcentajes distintos): confirme cuánto objeta y la "
                "cantidad facturada antes de radicar."
            )
        if ficha.get("advertencia"):
            base["verificar"] = (base["verificar"] + " " + str(ficha["advertencia"])).strip()
        return base

    # 2) El renglón vino con el CUPS del procedimiento: se busca por valor.
    #
    # Ojo con la aritmética: el 30 % de un valor entero tiene que dar un valor
    # entero. Si no cuadra, el porcentaje que escribió la entidad no es el que
    # aplicó, o la factura trae más de una unidad — y en ese caso NO se deduce
    # el valor facturado, se avisa. Caso real: FMQ5118, $494.155 objetados
    # bajo un texto que dice 30 %.
    if pct and objetado and objetado * 100 % pct != 0:
        base["verificar"] = (
            f"La entidad escribió que objeta el {pct} %, pero {_pesos(objetado)} no es "
            f"el {pct} % de ningún valor entero. Revise en la factura el valor y la "
            "cantidad de este renglón: el porcentaje que aplicaron no es el que dicen."
        )
    if pct and objetado and objetado * 100 % pct == 0:
        facturado = objetado * 100 // pct
        candidatos = maos.precio_por_valor(facturado, fecha)
        if len(candidatos) == 1:
            base["tipo"] = "TARIFA POR VALOR"
            base["ficha"] = maos.buscar(candidatos[0]["codigo"], fecha)
            base["facturado"] = facturado
            base["verificar"] = (
                f"El renglón llegó rotulado «{descripcion}» pero su valor es, una sola "
                f"vez en todo el anexo, el de {candidatos[0]['codigo']} — "
                f"{candidatos[0]['descripcion']}. CONFIRME contra la descripción "
                "quirúrgica si lo facturado fue el insumo antes de radicar."
            )
            return base
        base["facturado"] = facturado
        if len(candidatos) > 1:
            base["verificar"] = (
                f"{len(candidatos)} materiales del anexo valen {_pesos(facturado)}: "
                "el motor no elige. Desempate con la descripción quirúrgica."
            )

    # 3) No es osteosíntesis del anexo. Se responde sólo lo que es cierto.
    base["tipo"] = "FUERA DEL ANEXO"
    cuanto = (
        f" Según el {pct} % objetado, el renglón se facturó en {_pesos(base['facturado'])}."
        if base["facturado"]
        else ""
    )
    base["verificar"] = (
        str(base["verificar"])
        + (" " if base["verificar"] else "")
        + "No es material del Anexo 09 (la Resolución 100 cubre osteosíntesis). "
        "El numeral 2.8.8 de la Resolución 1885 de 2024 SÍ hace exigible la lista "
        "de precios: pídale a Costos el acto administrativo que fija el precio de "
        "este insumo y anéxelo. Sin él, la respuesta va incompleta." + cuanto
    ).strip()
    return base


# ─── La redacción ─────────────────────────────────────────────────────────


def _encabezado(caso: dict[str, Any]) -> str:
    pct = caso["porcentaje"]
    if pct:
        cuanto = f"EL {pct} % DEL VALOR"
    elif caso.get("porcentaje_ilegible"):
        cuanto = "UNA PARTE DEL VALOR"
    else:
        cuanto = "EL VALOR"
    que = f"{caso['descripcion']} ({caso['codigo']})" if caso["codigo"] else caso["descripcion"]
    ni_cotizacion = " NI CON UNA COTIZACIÓN AVALADA" if caso.get("cotizacion") else ""
    return (
        f"SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA. SU ENTIDAD OBJETA {cuanto} "
        f"DE {que} POR NO ENCONTRARLO SOPORTADO CON LA FACTURA DE COMPRA DEL "
        f"PROVEEDOR{ni_cotizacion}."
    )


def _soportes_quirurgicos(caso: dict[str, Any]) -> str:
    if caso.get("cotizacion"):
        return SOPORTES_QUIRURGICOS.replace(_NO_FIGURA, _NO_FIGURAN)
    return SOPORTES_QUIRURGICOS


def redactar(caso: dict[str, Any]) -> str:
    """El párrafo que se radica, según lo que de verdad se puede probar."""
    tipo = caso["tipo"]
    objetado = _pesos(caso["valor_objetado"]) if caso["valor_objetado"] else "EL VALOR RETENIDO"
    cierre = f" SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE {objetado} RETENIDOS."
    soportes = _soportes_quirurgicos(caso)

    if tipo == "OTRA CAUSAL":
        return "SIN RESPUESTA AUTOMÁTICA — " + str(caso["verificar"])

    if tipo in ("TARIFA LISTADA", "TARIFA POR VALOR"):
        ficha = caso["ficha"]
        res = ficha["resolucion"]
        precio = _pesos(ficha["precio"])
        origen = (
            "ES EXACTAMENTE EL PRECIO DE VENTA UNITARIO QUE PARA ESE MISMO CÓDIGO FIJA"
            if tipo == "TARIFA LISTADA"
            else (
                f"CORRESPONDE, PESO POR PESO, AL PRECIO DE VENTA UNITARIO DEL CÓDIGO "
                f"INSTITUCIONAL {ficha['codigo']} — {ficha['descripcion']}, FIJADO EN"
            )
        )
        exigencia = (
            "FACTURAS DE COMPRA NI DE COTIZACIONES"
            if caso.get("cotizacion")
            else "FACTURAS DE COMPRA"
        )
        return (
            _encabezado(caso)
            + f" EL VALOR FACTURADO, {precio}, {origen} EL ANEXO No. 9 DE LA "
            + f"{maos.cita(res)} "
            + f"(GRUPO {ficha['grupo'].upper()}), ACTO ADMINISTRATIVO EN FIRME EXPEDIDO "
            + "POR LA GERENCIA DE LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER. "
            + "NO SE TRATA DE UNA COTIZACIÓN UNILATERAL NI DE UN SOBRECOSTO: ES LA "
            + "TARIFA INSTITUCIONAL"
            + (
                ", Y ESE ACTO CON SU ANEXO TARIFARIO LE FUE "
                + "COMUNICADO A SU ENTIDAD POR CORREO ELECTRÓNICO EL "
                + f"{maos.NOTIFICACION['fecha_texto'].upper()}, CON LO CUAL SE CUMPLIÓ EL "
                + "PRINCIPIO DE PUBLICIDAD"
                if caso.get("comunicada", True)
                else ""
            )
            + ". EN CONSECUENCIA NO ES PROCEDENTE NI OBLIGATORIA "
            + f"LA EXIGENCIA DE {exigencia} POR PACIENTE O POR EVENTO PARA EL "
            + f"RECONOCIMIENTO DEL PAGO: {soportes}. {SUSTENTO_TARIFARIO}."
            + cierre
        )

    # FUERA DEL ANEXO: nada de Anexo 09. Sólo lo que se sostiene.
    return (
        _encabezado(caso)
        + f" {soportes}. EL DISPOSITIVO SE ENCUENTRA SOPORTADO EN LA "
        + "DESCRIPCIÓN QUIRÚRGICA Y EN LA EPICRISIS APORTADAS CON LA FACTURA, QUE SON "
        + "LOS SOPORTES QUE ACREDITAN SU EMPLEO EN EL PROCEDIMIENTO. EL PRECIO "
        + "FACTURADO CORRESPONDE A LA TARIFA INSTITUCIONAL VIGENTE DE LA E.S.E. "
        + "HOSPITAL UNIVERSITARIO DE SANTANDER, QUE SE APORTA CON ESTA RESPUESTA "
        + "[ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS QUE FIJA EL PRECIO DE "
        + "ESTE INSUMO]."
        + cierre
    )


# ─── Para el motor de la pantalla ─────────────────────────────────────────
# La caja de conceptos arma el texto así (static/index.html, `partes.join(' - ')`):
#
#     SO4201 - <causal> - CUPS FMQ6276 - <servicio> - Valor objetado: $ N - <observación>
#
# El servicio puede traer « - » adentro («MICROGUÍA CON PUNTA 0,10 - 14 REGULAR»),
# así que va de «CUPS <código> - » hasta el valor.
_CUPS_EN_LA_CAJA = re.compile(
    r"\s[-–—]\s+CUPS\s+(?P<codigo>\S+)\s+[-–—]\s+(?P<descripcion>.+?)[\s\-–—]*$",
    re.IGNORECASE | re.DOTALL,
)
_CAUSAL_EN_LA_CAJA = re.compile(r"\s*(?P<causal>[A-Z]{2}\d{4})\b", re.IGNORECASE)
_VALOR_EN_LA_CAJA = re.compile(r"\bVALOR\s+OBJETADO\s*:\s*\$\s*(?P<valor>\d[\d.,]*)", re.IGNORECASE)


def renglon_de_la_caja(texto_glosa: str) -> dict[str, Any] | None:
    """Causal, código, servicio, valor y observación del renglón, o None.

    Solo con el orden de la caja de conceptos. En un texto pegado a mano no se
    sabe qué es el servicio y qué la observación, y no se adivina.
    """
    from app.services.lo_que_pide_la_entidad import observacion_de_la_entidad
    from app.utils.moneda import parse_valor_cop

    observacion, cabeza = observacion_de_la_entidad(texto_glosa or "")
    if not observacion:
        return None
    causal = _CAUSAL_EN_LA_CAJA.match(cabeza)
    servicio = _CUPS_EN_LA_CAJA.search(cabeza)
    valor = _VALOR_EN_LA_CAJA.search(texto_glosa or "")
    if not (causal and servicio and valor):
        return None
    try:
        objetado = int(round(parse_valor_cop(valor.group("valor")) or 0)) or None
    except Exception:  # noqa: BLE001 — un valor ilegible no se inventa
        objetado = None
    return {
        "causal": causal.group("causal").upper(),
        "codigo": servicio.group("codigo").strip(),
        "descripcion": re.sub(r"\s+", " ", servicio.group("descripcion")).strip(),
        "observacion": observacion,
        "objetado": objetado,
    }


def tipos_del_expediente(numero_factura: str | None) -> set[str] | None:
    """Qué documentos tiene el expediente de la factura, o None si no se sabe.

    La descripción quirúrgica se reconoce por el nombre (DQX_…), igual que al
    escoger lo que lee la IA (`auditor_forense._tipo_para_la_ia`). «No se
    sabe» —sin número, sin índice o con el índice a medio armar— no es «no hay».
    """
    if not numero_factura:
        return None
    try:
        from app.services.auditor_forense import _tipo_para_la_ia
        from app.services.soportes_autodiscovery_service import get_indexer

        indice = get_indexer()
        encontrados = indice.lookup(str(numero_factura).strip()) or []
        if not encontrados:
            return None
        return {_tipo_para_la_ia(s) for s in encontrados if isinstance(s, dict)}
    except Exception:  # noqa: BLE001 — sin índice se dice que no se sabe
        return None


_QUE_ES = {"epicrisis": "la epicrisis", "descripcion_quirurgica": "la descripción quirúrgica"}


def _lo_que_falta(caso: dict[str, Any], tipos: set[str] | None) -> tuple[list[str], list[str]]:
    """(lo que falta en el expediente, lo que hay que confirmar), en palabras del gestor.

    Lo de la clasificación va tal cual, que es lo mismo que lee el auditor en
    la columna «Verificar antes de radicar» del bot. Acá solo se agrega lo que
    el motor sí puede mirar y el bot no: el expediente de la factura.
    """
    faltan: list[str] = []
    confirmar: list[str] = []
    if caso["tipo"] == "FUERA DEL ANEXO":
        faltan.append(
            str(caso["verificar"])
            + " Cuando lo tenga, cambie por su número el corchete [ANEXAR EL ACTO "
            "ADMINISTRATIVO…] del escrito."
        )
        if tipos is None:
            faltan.append(
                "No se pudo consultar el expediente de la factura: confirme que la "
                "descripción quirúrgica y la epicrisis están radicadas con ella, porque "
                "el escrito dice que ahí está soportado el dispositivo."
            )
        else:
            no_estan = [
                _QUE_ES[t] for t in ("descripcion_quirurgica", "epicrisis") if t not in tipos
            ]
            if no_estan:
                faltan.append(
                    "El escrito dice que el dispositivo está soportado en la descripción "
                    "quirúrgica y en la epicrisis, y en el expediente de la factura no está "
                    + " ni ".join(no_estan)
                    + "."
                )
        faltan.append("Confirme también que la descripción quirúrgica registra el dispositivo.")
    elif caso["verificar"]:
        confirmar.append(str(caso["verificar"]))
    return faltan, confirmar


# ─── El texto que arma la importación del Excel de recepción ──────────────
# `recepcion_service.componer_texto_desde_conceptos` (03-11-2026). Hasta ese
# día el texto del 17-09 solo se usaba con la caja de «Analizar glosa»: las
# glosas del Excel de recepción —la mayoría— nunca lo recibían.
#
#     CONCEPTO 1: SO4201 — <nombre de la causal>
#     Servicio/CUPS: FMO01645 — INSERTO TIBIAL
#     Valor objetado: $390.420
#     Observación EPS: <la observación>
#
# El motor lo recibe en MAYÚSCULAS (`glosa_service`, `texto_base`).
_CONCEPTO_DEL_LOTE = re.compile(
    r"^CONCEPTO\s+\d+:\s*(?P<causal>[A-Z]{2}\d{4})\b", re.MULTILINE | re.IGNORECASE
)
_SERVICIO_DEL_LOTE = re.compile(
    r"^Servicio/CUPS:\s*(?P<codigo>(?=\S*\d)\S+)(?:\s+[—–-]\s+(?P<descripcion>[^\n]+))?\s*$",
    re.MULTILINE | re.IGNORECASE,
)
_VALOR_DEL_LOTE = re.compile(
    r"^Valor objetado:\s*\$\s*(?P<valor>\d[\d.,]*)", re.MULTILINE | re.IGNORECASE
)
_OBSERVACION_DEL_LOTE = re.compile(
    r"^Observación EPS:\s*(?P<obs>.+)\Z", re.MULTILINE | re.DOTALL | re.IGNORECASE
)
#: Con más renglones que estos ya no es un escrito sino un listado: lo escribe
#: la IA, o el gestor, como antes.
MAX_RENGLONES = 8


def renglones_del_lote(texto_glosa: str) -> list[dict[str, Any]]:
    """Los renglones del texto de la importación, o [] si no se leen todos."""
    from app.utils.moneda import parse_valor_cop

    texto = texto_glosa or ""
    # En MAYÚSCULAS también: así lo recibe el motor (01-12-2026).
    if "[... TRUNCADO]" in texto.upper():
        return []  # faltan renglones: no se contesta una parte como si fuera todo
    from app.utils.parsers_glosa import renglones_del_bloque

    marcas = list(_CONCEPTO_DEL_LOTE.finditer(texto))
    renglones: list[dict[str, Any]] = []
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        bloque = texto[m.start() : fin].strip()
        valor = _VALOR_DEL_LOTE.search(bloque)
        obs = _OBSERVACION_DEL_LOTE.search(bloque)
        # 01-12-2026: el bloque que junta varios renglones con la misma glosa trae
        # cada servicio con su valor; cada uno es un renglón, como antes de juntarlos.
        agrupados = renglones_del_bloque(bloque)
        if agrupados is not None:
            if not (agrupados and valor and obs):
                return []  # un renglón que no se lee entero: no se adivina
            for r in agrupados:
                try:
                    objetado = int(round(parse_valor_cop(r["valor"]) or 0)) or None
                except Exception:  # noqa: BLE001 — un valor ilegible no se inventa
                    objetado = None
                renglones.append(
                    {
                        "causal": m.group("causal").upper(),
                        "codigo": r["codigo"],
                        "descripcion": re.sub(r"\s+", " ", r["descripcion"]).strip(),
                        "observacion": re.sub(r"\s+", " ", obs.group("obs")).strip(),
                        "objetado": objetado,
                    }
                )
            continue
        servicio = _SERVICIO_DEL_LOTE.search(bloque)
        if not (servicio and valor and obs):
            return []  # un renglón que no se lee entero: no se adivina
        try:
            objetado = int(round(parse_valor_cop(valor.group("valor")) or 0)) or None
        except Exception:  # noqa: BLE001 — un valor ilegible no se inventa
            objetado = None
        renglones.append(
            {
                "causal": m.group("causal").upper(),
                "codigo": servicio.group("codigo").strip(),
                "descripcion": re.sub(r"\s+", " ", servicio.group("descripcion") or "").strip(),
                "observacion": re.sub(r"\s+", " ", obs.group("obs")).strip(),
                "objetado": objetado,
            }
        )
    return renglones


# 24-11-2026: el texto del grupo de «⚡ Analizar todos» (MG-24), con cada servicio y
# su valor:
#     SO0601 - <causal> - LA MISMA GLOSA EN 4 RENGLONES DE LA FACTURA: CUPS FMO00839
#     CLAVO … ($ 1.010.725); CUPS FMO00842 … ($ 463.450) - Valor objetado: $ … - <obs>
# Sin entenderlo, el grupo de cuatro tornillos de la HUS0000574715 lo escribía la IA,
# y DS-10 dice que con varios códigos va un solo escrito con el precio de cada uno.
_GRUPO = re.compile(
    r"^\s*(?P<causal>[A-Z]{2}\d{4})\b.*?\bLA\s+MISMA\s+GLOSA\s+EN\s+\d+\s+RENGLONES\s+DE\s+LA\s+"
    r"FACTURA:\s*(?P<lista>.+?)\s+[-–—]\s+Valor\s+objetado:\s*\$\s*[\d.,]+\s+[-–—]\s+(?P<obs>.+)$",
    re.IGNORECASE | re.DOTALL,
)
_SERVICIO_DEL_GRUPO = re.compile(
    r"^CUPS\s+(?P<codigo>\S+)\s+(?P<descripcion>.*?)(?:\s+\(\$\s*(?P<valor>\d[\d.,]*)\))?$",
    re.IGNORECASE | re.DOTALL,
)


def renglones_del_grupo(texto_glosa: str) -> list[dict[str, Any]]:
    """Los renglones del texto de un grupo, o [] si no se leen todos (o vienen
    recortados con «…y N servicios más»: no se contesta una parte como si fuera todo)."""
    from app.utils.moneda import parse_valor_cop

    m = _GRUPO.match(texto_glosa or "")
    if not m:
        return []
    lista = m.group("lista").strip()
    if re.search(r";\s*y\s+\d+\s+servicios\s+m[áa]s\s*$", lista, re.IGNORECASE):
        return []
    renglones: list[dict[str, Any]] = []
    for parte in lista.split("; "):
        s = _SERVICIO_DEL_GRUPO.match(parte.strip())
        if not s:
            return []
        try:
            objetado = (
                int(round(parse_valor_cop(s.group("valor")) or 0)) or None
                if s.group("valor")
                else None
            )
        except Exception:  # noqa: BLE001 — un valor ilegible no se inventa
            objetado = None
        renglones.append(
            {
                "causal": m.group("causal").upper(),
                "codigo": s.group("codigo").strip(),
                "descripcion": re.sub(r"\s+", " ", s.group("descripcion")).strip(),
                "observacion": re.sub(r"\s+", " ", m.group("obs")).strip(),
                "objetado": objetado,
            }
        )
    return renglones


def renglones_de_la_glosa(texto_glosa: str) -> list[dict[str, Any]]:
    """El renglón de la caja de «Analizar glosa», los de un grupo de «Analizar todos»
    o los del Excel de recepción."""
    renglon = renglon_de_la_caja(texto_glosa)
    if renglon:
        return [renglon]
    return renglones_del_grupo(texto_glosa) or renglones_del_lote(texto_glosa)


def le_toca(texto_glosa: str) -> bool:
    """¿Todos los renglones son de causal SO y echan de menos la factura de compra?

    Con uno solo que no lo sea, el texto del 17-09 no contesta toda la glosa: la
    escribe la IA, o el gestor, como antes.
    """
    return _todos_le_tocan(renglones_de_la_glosa(texto_glosa))


def _todos_le_tocan(renglones: list[dict[str, Any]]) -> bool:
    return bool(
        renglones
        and len(renglones) <= MAX_RENGLONES
        and all(
            r["causal"].startswith("SO")
            and pide_factura_de_compra(observacion_limpia(r["observacion"], r["causal"]))
            for r in renglones
        )
    )


def respuesta_para_el_codigo(
    texto_glosa: str,
    codigo: str,
    fecha: Any = None,
    numero_factura: str | None = None,
    fecha_limite: Any = None,
    eps: str | None = None,
) -> dict[str, Any] | None:
    """La sección de UN código en una glosa con varias causales (03-11-2026).

    La HUS0000570417 y la HUS0000569605 traen un TA0301 junto a los SO4201: la
    glosa entera no le toca al texto del 17-09, pero la sección del SO4201 sí,
    si todos sus renglones echan de menos la factura de compra.
    """
    renglones = [
        r for r in renglones_de_la_glosa(texto_glosa) if r["causal"] == (codigo or "").upper()
    ]
    if not _todos_le_tocan(renglones):
        return None
    return _respuesta_de_renglones(renglones, fecha, numero_factura, fecha_limite, eps)


def avisos_del_texto(respuesta: dict[str, Any] | None) -> str:
    """Los avisos que dejan el escrito NO LISTO, con las palabras de siempre
    (`marcas_de_bloqueo`): lo que la entidad pidió y el texto no contesta, el
    dato que falta y lo que hay que confirmar."""
    from html import escape

    if not respuesta:
        return ""
    avisos = []
    if respuesta.get("no_contesta"):
        avisos.append(
            "⛔ EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ: la entidad objeta además "
            + "; ".join(f"«{escape(x)}»" for x in respuesta["no_contesta"])
            + ", y el texto del 17-09 no lo contesta. Contéstelo antes de radicar: en "
            "auditoría, callar sobre un concepto es aceptarlo."
        )
    if respuesta.get("faltan"):
        avisos.append(
            "⚠ FALTA UN DATO PARA EL TEXTO DE FACTURA DE COMPRA: " + " ".join(respuesta["faltan"])
        )
    if respuesta.get("confirmar"):
        avisos.append("⛔ CONFIRME ESTE DATO ANTES DE RADICAR: " + " ".join(respuesta["confirmar"]))
    return "\n\n".join(avisos)


def respuesta_para_el_motor(
    texto_glosa: str,
    fecha: Any = None,
    numero_factura: str | None = None,
    fecha_limite: Any = None,
    eps: str | None = None,
) -> dict[str, Any] | None:
    """El texto del 17-09 para una glosa de la pantalla, o None si no le toca.

    Le toca cuando el texto viene de la caja de conceptos, la causal es de
    soportes (SO) y la observación echa de menos la factura de compra. Si la
    entidad es el Dispensario y si la glosa trae un solo código lo decide
    quien llama, que es quien lo sabe.

    `fecha` es la del SERVICIO (la de ingreso del RIPS), o None si no se sabe.
    `fecha_limite` es una fecha que el servicio no pudo pasar —la radicación
    de la factura o la recepción de la glosa del formulario—: sirve para
    descartar, nunca para afirmar (revisión del 29-09: con la radicación del
    06-04 el motor daba por hecho que el servicio del 16-03 era de abril).

    Devuelve:
      · `argumento` — el texto que se radica (vacío si no se puede usar);
      · `tipo` — la clasificación del 17-09;
      · `faltan` — un dato que el gestor completa antes de radicar (el acto
        de Costos, un soporte del expediente): el dictamen sale «LISTO — antes
        de radicar, complete…» (07-10-2026, `marcas_de_bloqueo`);
      · `confirmar` — algo que puede volver falso el escrito (lo que sobra en
        la observación, una forma no vista, un valor que no cuadra, la fecha
        del servicio que no se sabe): el dictamen sale NO LISTO;
      · `no_contesta` — lo demás que la entidad echa de menos y el texto no
        contesta; también deja el dictamen NO LISTO;
      · `no_exigibles` — lo que la entidad pidió y el escrito contesta que no
        es exigible, con las palabras del panel de soportes;
      · `nota` — por qué no se usó el texto, cuando no se usó.
    """
    renglones = renglones_de_la_glosa(texto_glosa)
    if not renglones or not le_toca(texto_glosa):
        return None
    return _respuesta_de_renglones(renglones, fecha, numero_factura, fecha_limite, eps)


def _respuesta_de_renglones(
    renglones: list[dict[str, Any]],
    fecha: Any,
    numero_factura: str | None,
    fecha_limite: Any,
    eps: str | None = None,
) -> dict[str, Any] | None:
    """El texto del 17-09 para estos renglones (ver `respuesta_para_el_motor`)."""
    # La misma lectura de fechas del anexo tarifario: date, ISO o dd/mm/aaaa.
    dia = maos._a_fecha(fecha)
    tope = maos._a_fecha(fecha_limite)
    anterior = (
        dia
        if dia is not None
        else (tope if tope is not None and tope < RIGE_EL_ANEXO_DE_LA_1885 else None)
    )
    if anterior is not None and anterior < RIGE_EL_ANEXO_DE_LA_1885:
        cual = "el servicio es del" if dia is not None else "la factura se radicó el"
        return {
            "argumento": "",
            "nota": (
                f"No usé el texto del 17-09 para la factura de compra: {cual} "
                f"{anterior.strftime('%d-%m-%Y')}, antes del 1 de abril de 2026, y para esa "
                "fecha los soportes exigibles eran los del Anexo Técnico 5 de la Resolución "
                "3047 de 2008, que el motor no tiene cargado. El escrito lo redactó la IA: "
                "revíselo antes de radicar."
            ),
        }
    partes = [_respuesta_de_un_renglon(r, dia, numero_factura, eps) for r in renglones]
    if any(p is None for p in partes):  # pragma: no cover - le_toca ya lo miró
        return None
    if len(partes) == 1:
        return partes[0][0]
    return _una_sola_respuesta(partes)


def _respuesta_de_un_renglon(
    renglon: dict[str, Any], dia: Any, numero_factura: str | None, eps: str | None = None
) -> tuple[dict[str, Any], dict[str, Any], bool] | None:
    """(la respuesta, el caso clasificado, si lleva el párrafo de Cartera)."""
    obs = observacion_limpia(renglon["observacion"], renglon["causal"])
    caso = clasificar_renglon(
        codigo=renglon["codigo"],
        descripcion=renglon["descripcion"],
        observacion=obs,
        causal=renglon["causal"],
        fecha=dia,
        objetado=renglon["objetado"],
    )
    if caso["tipo"] == "OTRA CAUSAL":  # pragma: no cover - la observación pide la factura
        return None
    # 03-11-2026: el correo del 10-03 solo se le dice a quien lo recibió.
    if caso.get("ficha"):
        caso["comunicada"] = maos.se_le_comunico(eps, caso["ficha"]["resolucion"])
    argumento = redactar(caso)
    # «IPS sin acuerdo de voluntades» (17-09, texto del área): si la entidad
    # dice además que no hay contrato, va el párrafo de Cartera. No con el
    # material del anexo, que se defiende con el precio de la Resolución 100
    # —defensa de tarifa, no de contrato—. En mayúsculas como el resto del
    # escrito, sin cambiarle una palabra.
    # En el material del anexo, el «sin contrato» lo contesta el precio de la
    # Resolución 100 (la excepción del área); en lo demás, el párrafo de Cartera.
    contesta_el_contrato = caso["tipo"] != "FUERA DEL ANEXO"
    con_cartera = False
    if caso["tipo"] == "FUERA DEL ANEXO":
        from app.services import acuerdo_de_voluntades

        # 24-11-2026 — decisión de Yesid: solo si el motor le conoce un contrato a
        # la entidad (`la_entidad_tiene_contrato`).
        if acuerdo_de_voluntades.objeta_falta_de_contrato(
            obs
        ) and acuerdo_de_voluntades.la_entidad_tiene_contrato(eps):
            argumento = argumento + " " + acuerdo_de_voluntades.parrafo().upper()
            contesta_el_contrato = True
            con_cartera = True
    tipos = tipos_del_expediente(numero_factura) if caso["tipo"] == "FUERA DEL ANEXO" else None
    faltan, confirmar = _lo_que_falta(caso, tipos)
    if not forma_vista(obs):
        confirmar.append(
            "La entidad pide la factura de compra con una forma que el motor no ha visto "
            "en los lotes reales: confirme en su observación que de verdad la echa de "
            "menos. El escrito empieza diciendo eso, y si la factura está, es falso."
        )
    # 08-10-2026 (revisión del cambio del 07-10): la fecha sigue en `confirmar`.
    # Sin ella no se sabe si regía el Anexo Técnico 1 de la 1885 (desde el
    # 01-04-2026): si el servicio es de antes, el texto es falso y ni siquiera
    # se usa (ver arriba). Completarla puede obligar a rehacer el escrito.
    if dia is None:
        confirmar.append(
            "No se sabe la fecha del servicio (el RIPS del expediente no la dio). El "
            "escrito cita el Anexo Técnico 1 de la Resolución 1885 de 2024, que rige para "
            "los servicios desde el 1 de abril de 2026"
            + (
                ", y la Resolución 100 de 2026, que rige desde el 7 de marzo"
                if caso["tipo"] in ("TARIFA LISTADA", "TARIFA POR VALOR")
                else ""
            )
            + ": confírmela antes de radicar."
        )
    no_exigibles = [NO_EXIGIBLE_FACTURA]
    if caso["cotizacion"]:
        no_exigibles.append(NO_EXIGIBLE_COTIZACION)
    return (
        {
            "argumento": argumento,
            "tipo": caso["tipo"],
            "faltan": faltan,
            "confirmar": confirmar,
            "no_contesta": lo_que_el_texto_no_contesta(
                obs,
                contesta_la_cotizacion=bool(caso["cotizacion"]),
                contesta_el_contrato=contesta_el_contrato,
            ),
            "no_exigibles": no_exigibles,
            "nota": "",
        },
        caso,
        con_cartera,
    )


def _una_sola_respuesta(
    partes: list[tuple[dict[str, Any], dict[str, Any], bool]],
) -> dict[str, Any]:
    """Varios renglones en un solo escrito: lo de cada uno, y lo demás una vez."""
    casos = [caso for _, caso, _ in partes]

    def _juntar(clave: str, con_codigo: bool = False) -> list[str]:
        salida: list[str] = []
        for respuesta, caso, _ in partes:
            for x in respuesta.get(clave) or []:
                if con_codigo and caso["codigo"] and caso["codigo"] not in x:
                    x = f"{caso['codigo']}: {x}"
                if x not in salida:
                    salida.append(x)
        return salida

    tipos = {caso["tipo"] for caso in casos}
    return {
        "argumento": redactar_varios(casos, con_cartera=any(c for *_, c in partes)),
        "tipo": tipos.pop() if len(tipos) == 1 else "VARIOS",
        "faltan": _juntar("faltan", con_codigo=True),
        "confirmar": _juntar("confirmar", con_codigo=True),
        "no_contesta": _juntar("no_contesta"),
        "no_exigibles": _juntar("no_exigibles"),
        "nota": "",
    }


def _una_unidad_del_anexo(caso: dict[str, Any]) -> bool:
    """¿Lo objetado es el porcentaje (o el total) de UNA unidad al precio del anexo?"""
    precio, pct, objetado = caso["facturado"], caso["porcentaje"], caso["valor_objetado"]
    if caso["tipo"] != "TARIFA LISTADA" or not precio or not objetado:
        return True
    if pct:
        return round(float(precio) * pct / 100) == int(objetado)
    return int(round(float(precio))) == int(objetado)


def _las_unidades(caso: dict[str, Any]) -> str:
    """«; LO OBJETADO, $X, ES EL 30 % DE $Y, ESTO ES, N UNIDADES A ESE PRECIO», si cuadra."""
    precio, pct, objetado = (
        float(caso["facturado"]),
        caso["porcentaje"],
        int(caso["valor_objetado"]),
    )
    base = objetado * 100 / pct if pct else float(objetado)
    unidades = base / precio
    if abs(unidades - round(unidades)) > 1e-9 or round(unidades) < 2:
        return ""
    if pct:
        return (
            f"; LO OBJETADO, {_pesos(objetado)}, ES EL {pct} % DE {_pesos(round(base))}, "
            f"ESTO ES, {round(unidades)} UNIDADES A ESE PRECIO"
        )
    return (
        f"; LO OBJETADO, {_pesos(objetado)}, CORRESPONDE A {round(unidades)} UNIDADES A ESE PRECIO"
    )


def redactar_varios(casos: list[dict[str, Any]], con_cartera: bool = False) -> str:
    """El escrito de una glosa de varios renglones (03-11-2026).

    Cada código lleva lo suyo —su precio del Anexo No. 9, o el espacio para el
    acto de Costos— y el sustento va una sola vez, con las mismas palabras de
    `redactar`: en una glosa de siete tornillos, siete veces el numeral 2.8 no
    lo lee nadie.
    """
    del_anexo = [c for c in casos if c["tipo"] in ("TARIFA LISTADA", "TARIFA POR VALOR")]
    fuera = [i for i, c in enumerate(casos, start=1) if c["tipo"] == "FUERA DEL ANEXO"]
    cotizacion = any(c.get("cotizacion") for c in casos)
    pcts = {c["porcentaje"] for c in casos}
    if len(pcts) == 1 and None not in pcts:
        cuanto = f"EL {pcts.pop()} % DEL VALOR"
    elif any(c["porcentaje"] or c.get("porcentaje_ilegible") for c in casos):
        cuanto = "UNA PARTE DEL VALOR"
    else:
        cuanto = "EL VALOR"
    ni_cotizacion = " NI CON UNA COTIZACIÓN AVALADA" if cotizacion else ""
    partes = [
        f"SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA. SU ENTIDAD OBJETA {cuanto} DE LOS "
        f"{len(casos)} DISPOSITIVOS QUE SE RELACIONAN A CONTINUACIÓN POR NO ENCONTRARLOS "
        f"SOPORTADOS CON LA FACTURA DE COMPRA DEL PROVEEDOR{ni_cotizacion}:"
    ]
    for i, caso in enumerate(casos, start=1):
        que = f"{caso['descripcion']} ({caso['codigo']})" if caso["codigo"] else caso["descripcion"]
        if caso in del_anexo and not _una_unidad_del_anexo(caso):
            # Lo objetado no es el porcentaje de UNA unidad: «EXACTAMENTE EL
            # PRECIO» sería falso. Se dice solo lo que es cierto por cuenta, y el
            # gestor confirma la cantidad (va en `confirmar`).
            ficha = caso["ficha"]
            partes.append(
                f"({i}) {que}: EL ANEXO No. 9 DE LA {maos.cita(ficha['resolucion'])} "
                f"(GRUPO {ficha['grupo'].upper()}) FIJA PARA ESE CÓDIGO UN PRECIO DE VENTA "
                f"UNITARIO DE {_pesos(ficha['precio'])}" + _las_unidades(caso) + "."
            )
        elif caso in del_anexo:
            ficha = caso["ficha"]
            origen = (
                "ES EXACTAMENTE EL PRECIO DE VENTA UNITARIO QUE PARA ESE MISMO CÓDIGO FIJA"
                if caso["tipo"] == "TARIFA LISTADA"
                else (
                    f"CORRESPONDE, PESO POR PESO, AL PRECIO DE VENTA UNITARIO DEL CÓDIGO "
                    f"INSTITUCIONAL {ficha['codigo']} — {ficha['descripcion']}, FIJADO EN"
                )
            )
            partes.append(
                f"({i}) {que}: EL VALOR FACTURADO, {_pesos(ficha['precio'])}, {origen} EL "
                f"ANEXO No. 9 DE LA {maos.cita(ficha['resolucion'])} "
                f"(GRUPO {ficha['grupo'].upper()})."
            )
        else:
            partes.append(
                f"({i}) {que}: EL PRECIO FACTURADO CORRESPONDE A LA TARIFA INSTITUCIONAL "
                "VIGENTE DE LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER, QUE SE APORTA CON "
                "ESTA RESPUESTA [ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS QUE FIJA EL "
                "PRECIO DE ESTE INSUMO]."
            )
    if del_anexo:
        partes.append(
            "EL ANEXO No. 9 ES ACTO ADMINISTRATIVO EN FIRME EXPEDIDO POR LA GERENCIA DE LA "
            "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER. NO SE TRATA DE UNA COTIZACIÓN "
            "UNILATERAL NI DE UN SOBRECOSTO: ES LA TARIFA INSTITUCIONAL"
            + (
                ", Y ESE ACTO CON SU ANEXO TARIFARIO LE FUE COMUNICADO A SU ENTIDAD POR CORREO "
                f"ELECTRÓNICO EL {maos.NOTIFICACION['fecha_texto'].upper()}, CON LO CUAL SE "
                "CUMPLIÓ EL PRINCIPIO DE PUBLICIDAD"
                if all(c.get("comunicada", True) for c in del_anexo)
                else ""
            )
            + "."
        )
    exigencia = "FACTURAS DE COMPRA NI DE COTIZACIONES" if cotizacion else "FACTURAS DE COMPRA"
    soportes = (
        SOPORTES_QUIRURGICOS.replace(_NO_FIGURA, _NO_FIGURAN)
        if cotizacion
        else (SOPORTES_QUIRURGICOS)
    )
    partes.append(
        f"EN CONSECUENCIA NO ES PROCEDENTE NI OBLIGATORIA LA EXIGENCIA DE {exigencia} POR "
        f"PACIENTE O POR EVENTO PARA EL RECONOCIMIENTO DEL PAGO: {soportes}."
    )
    if del_anexo:
        partes.append(f"{SUSTENTO_TARIFARIO}.")
    if fuera:
        cuales = ", ".join(f"({i})" for i in fuera)
        partes.append(
            (
                f"EL DISPOSITIVO {cuales} SE ENCUENTRA SOPORTADO"
                if len(fuera) == 1
                else f"LOS DISPOSITIVOS {cuales} SE ENCUENTRAN SOPORTADOS"
            )
            + " EN LA DESCRIPCIÓN QUIRÚRGICA Y EN LA EPICRISIS APORTADAS CON LA FACTURA, QUE "
            "SON LOS SOPORTES QUE ACREDITAN SU EMPLEO EN EL PROCEDIMIENTO."
        )
    if con_cartera:
        from app.services import acuerdo_de_voluntades

        partes.append(acuerdo_de_voluntades.parrafo().upper())
    total = sum(int(c["valor_objetado"] or 0) for c in casos)
    objetado = (
        _pesos(total) if total and all(c["valor_objetado"] for c in casos) else "EL VALOR RETENIDO"
    )
    partes.append(f"SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE {objetado} RETENIDOS.")
    return " ".join(partes)
