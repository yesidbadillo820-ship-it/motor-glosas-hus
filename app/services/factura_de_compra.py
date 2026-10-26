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
_RE_PRECIOS = re.compile(r"LISTA\s+DE\s+PRECIOS|SOBRECOSTO|PRECIO\s+EFECTIVO", re.I)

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
        r"\b(?:EL\s+)?(?:MATERIAL\s+DE\s+PROCEDIMIENTO|DISPOSITIVOS?\s+M[ÉE]DICOS?"
        r"|INSUMOS?\s+(?:Y\s+O\s+|Y/O\s+)?MATERIAL\s+DE\s+OSTEOS[ÍI]NTESIS"
        r"|INSUMOS?\s+M[ÉE]DICO\s*-?\s*QUIR[ÚU]RGICOS?|MATERIAL\s+DE\s+OSTEOS[ÍI]NTESIS"
        r"|MAOS)\b",
        r"\b(?:Y|NI|Y/O)\s+(?:LA\s+|UNA\s+)?COTIZACI[ÓO]N(?:ES)?(?:\s+AVALADAS?)?"
        r"(?:\s+POR\s+SANIDAD\s+MILITAR)?",
        r"\bPARA\s+SU\s+RESPECTIVO\s+COBRO\b",
        r"\bDEL\s+PROVEEDOR\b|\bDE\s+(?:LA\s+)?CASA\s+COMERCIAL\b",
    )
)
_PALABRAS_VACIAS = frozenset(
    "DE LA EL LOS LAS DEL AL Y O E A EN CON POR PARA SU SUS UN UNA".split()
)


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
            + "TARIFA INSTITUCIONAL, Y ESE ACTO CON SU ANEXO TARIFARIO LE FUE "
            + "COMUNICADO A SU ENTIDAD POR CORREO ELECTRÓNICO EL "
            + f"{maos.NOTIFICACION['fecha_texto'].upper()}, CON LO CUAL SE CUMPLIÓ EL "
            + "PRINCIPIO DE PUBLICIDAD. EN CONSECUENCIA NO ES PROCEDENTE NI OBLIGATORIA "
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


def le_toca(texto_glosa: str) -> bool:
    """¿Es un renglón de la caja, de causal SO, que echa de menos la factura de compra?"""
    renglon = renglon_de_la_caja(texto_glosa)
    return bool(
        renglon
        and renglon["causal"].startswith("SO")
        and pide_factura_de_compra(renglon["observacion"])
    )


def respuesta_para_el_motor(
    texto_glosa: str,
    fecha: Any = None,
    numero_factura: str | None = None,
    fecha_limite: Any = None,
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
    renglon = renglon_de_la_caja(texto_glosa)
    if not renglon or not le_toca(texto_glosa):
        return None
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
    caso = clasificar_renglon(
        codigo=renglon["codigo"],
        descripcion=renglon["descripcion"],
        observacion=renglon["observacion"],
        causal=renglon["causal"],
        fecha=dia,
        objetado=renglon["objetado"],
    )
    if caso["tipo"] == "OTRA CAUSAL":  # pragma: no cover - la observación pide la factura
        return None
    argumento = redactar(caso)
    # «IPS sin acuerdo de voluntades» (17-09, texto del área): si la entidad
    # dice además que no hay contrato, va el párrafo de Cartera. No con el
    # material del anexo, que se defiende con el precio de la Resolución 100
    # —defensa de tarifa, no de contrato—. En mayúsculas como el resto del
    # escrito, sin cambiarle una palabra.
    # En el material del anexo, el «sin contrato» lo contesta el precio de la
    # Resolución 100 (la excepción del área); en lo demás, el párrafo de Cartera.
    contesta_el_contrato = caso["tipo"] != "FUERA DEL ANEXO"
    if caso["tipo"] == "FUERA DEL ANEXO":
        from app.services import acuerdo_de_voluntades

        if acuerdo_de_voluntades.objeta_falta_de_contrato(renglon["observacion"]):
            argumento = argumento + " " + acuerdo_de_voluntades.parrafo().upper()
            contesta_el_contrato = True
    tipos = tipos_del_expediente(numero_factura) if caso["tipo"] == "FUERA DEL ANEXO" else None
    faltan, confirmar = _lo_que_falta(caso, tipos)
    if not forma_vista(renglon["observacion"]):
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
    return {
        "argumento": argumento,
        "tipo": caso["tipo"],
        "faltan": faltan,
        "confirmar": confirmar,
        "no_contesta": lo_que_el_texto_no_contesta(
            renglon["observacion"],
            contesta_la_cotizacion=bool(caso["cotizacion"]),
            contesta_el_contrato=contesta_el_contrato,
        ),
        "no_exigibles": no_exigibles,
        "nota": "",
    }
