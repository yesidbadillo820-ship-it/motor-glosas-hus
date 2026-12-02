"""organizar_objeciones_mundial.py — Liquidación SOAT de SEGUROS MUNDIAL (PDF) → OBJECIONES (DGH).

Toma la **liquidación de siniestros SOAT de SEGUROS MUNDIAL** (el PDF
«LIQ-AAAAMMDD…», uno o varios) y la convierte al formato de 16 columnas (hoja
`OBJECIONES`) que se importa en Dinámica Gerencial, el mismo de AXA, NORSALUD y
las demás entidades.

CÓMO VIENE LA LIQUIDACIÓN (lote del 23-10-2026):

  - Una carta de pago con las reclamaciones del PDF (HUS554066…), y después
    una liquidación por reclamación: el siniestro, la factura, y una tabla con
    TODOS los renglones de la cuenta, objetados o no:
        Código (el SOAT en los procedimientos; un código propio en los
        medicamentos e insumos, 00010 «INSUMOS MEDICOS», 00000
        «MEDICAMENTO»…) · Descripción · Cant · Valor Reclamado · Valor
        Aprobado · Valor Objetado · Observación.
  - La observación de lo objetado empieza por la causal, con el código VIEJO de
    cuatro cifras de la Res. 3047 (6072 >> texto general >> lo propio), y casi
    siempre nombra el ítem entre (** **).
  - Cada renglón de la tabla va entre dos rayas: el bot lee por esas rayas, así
    que una descripción en tres líneas sigue siendo un solo renglón.
  - El PDF escribe «ti», «tí», «fi» y «fí» con letras especiales
    (`LIGADURAS`): sin cambiarlas se leería «per nente» o «elas cas».

  El bot comprueba cada liquidación contra sus propios totales (Valor de
  Reclamación y Valor objetado). Si no cuadran al peso, se para: no se leyó
  bien y no se entrega nada.

LO QUE HACE CON CADA RENGLÓN OBJETADO:

1. **El código de glosa (CRNCONOBJ).** DGH usa el Manual Único de la Res. 2284
   (TA0701, CL0801…) y MUNDIAL manda el de la 3047 (6072, 2063…). Se pasa con
   `CODIGO_DE_CAUSAL`: la primera cifra es el concepto (1 facturación → FA,
   2 tarifas → TA, 5 cobertura → CO, 6 pertinencia → CL), las dos siguientes el
   servicio (01 estancia, 06 materiales, 07 medicamentos, 08 apoyo
   diagnóstico…), y el código que queda es el del catálogo oficial
   (`app/services/catalogo_glosas.py`) que dice lo mismo. Donde la causal es
   igual a una de AXA, va el mismo código que Yesid aprobó para AXA (OT-05).
   La tabla la propuso Claude el 28-10-2026 (registro OT-07): falta que Yesid
   la confirme. El 17-11-2026 se le agregaron las causales 2022, 2062 y 6232,
   que trajo el lote del 11-11, y ésas Yesid las confirmó ese mismo día («dale
   con las tres como las propusiste»): no van a REVISAR. Una causal que no
   esté en la tabla sale sin código y se avisa.
2. **El servicio (SLNSERPRO)**, nunca inventado y nunca vacío (DGH-06):
     a. Un procedimiento, una consulta, una estancia o un laboratorio va con el
        código SOAT que nombra MUNDIAL, como en AXA (P-80): la cuenta por
        cobrar de una aseguradora SOAT tiene esos servicios por el SOAT, y DGH
        rechazó el código del DGH en AXA. Las partes de una cirugía (14165C
        cirujano, 14165AN anestesiólogo, 14165AY ayudante, 14165DS sala,
        14165MT materiales) van con el código de la cirugía, 14165.
     b. Un medicamento o un insumo va con el código del DGH de esa factura, por
        el motor común (`_cruce_dgh`): el nombre que MUNDIAL pone entre (** **),
        o su descripción, y lo que MUNDIAL dice que se cobró. Sólo entre los
        medicamentos e insumos de la factura: un insumo nunca cae en una
        estancia.
     c. **Por el valor** (17-11-2026, lo pidió Yesid: «algunos servicios no
        tienen código de servicio entonces tener en cuenta por el valor con el
        archivo de servicios facturados»). MUNDIAL junta en «00000
        MEDICAMENTO» y «00010 INSUMOS MEDICOS» lo que no tiene código propio, y
        muchas veces la observación no dice cuál es («Se objeta tomografía y
        cobros asociados»). Entonces manda el valor: el medicamento o insumo de
        la factura que vale lo que MUNDIAL dice que se cobró. Si es uno solo y
        trae la misma cantidad, queda en ALTA (lo confirmó Yesid el mismo
        día); si hubo que desempatar, o la cantidad o el nombre no coinciden,
        va a REVISAR. Un renglón con código
        propio de MUNDIAL («IC2510 Bureta 150ml») que no cruza por el nombre
        también prueba el valor antes de completarse, y va a REVISAR.
     d. Si la factura tiene UN solo código de medicamentos e insumos en DGH, es
        ése (la HUS0000551657 los tiene todos como «MED MEDICAMENTO ANULAR»).
     e. Lo que no se resuelva se completa con un medicamento o insumo de la
        misma factura, en BAJA y a REVISAR.
3. **El valor** es lo objetado por MUNDIAL, tal cual (DGH-08). Lo que MUNDIAL
   dice que se cobró es el tope: lo objetado nunca lo pasa.
4. **CROTIPOBJ** por factura (0, 1 o 2) y **CTNCENCOS** vacía siempre.

ENTREGA (DGH-11): `OBJECIONES_SEGUROS MUNDIAL_<DDMMAAAA>.xlsx`, el que se sube,
y `CRUCE_SEGUROS MUNDIAL_<DDMMAAAA>.xlsx`, con la hoja REVISAR.

USO:
    py tools\\organizar_objeciones_mundial.py ^
        --pdf "D:\\...\\LIQ-20261023008200.pdf" "D:\\...\\LIQ-20261023007991.pdf" ^
        --servicios-dgh "D:\\...\\SERVICIOS_DE_FACTURAS_DGH.xlsx" ^
        --salida        "D:\\...\\OBJECIONES_SEGUROS MUNDIAL_23102026.xlsx" ^
        --reporte-cruce "D:\\...\\CRUCE_SEGUROS MUNDIAL_23102026.xlsx" ^
        --fecha 2026-10-28

INSTALACIÓN (una vez):  py -m pip install pymupdf openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    Cruce,
    LineaDgh,
    avisos_de_valor,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    norm_desc,
    palabras_del_nombre,
    parecido_desc,
    resolver_servicio,
    traza,
    verificar_reglas,
)
from _dinero import a_entero, a_texto  # noqa: E402
from organizar_objeciones_axa import (  # noqa: E402
    _APOYO_DX,
    CLASE_SERVICIO,
    CROCLAOBJ_CONST,
    GENUSUARIO4_CONST,
    PERTINENCIA_APOYO_DX,
    clase_del_servicio,
    construir_crdobserv,
    crotipobj_factura,
    escribir_objeciones,
    nombre_soat,
    soat_a_cups,
)

logger = logging.getLogger("organizar_mundial")

ENTIDAD = "SEGUROS MUNDIAL"


# ─── Los códigos de glosa: de la Res. 3047 (MUNDIAL) a la Res. 2284 (DGH) ────
#
# Lo propuso Claude el 28-10-2026 (registro OT-07); falta que Yesid lo
# confirme, salvo las causales 2022, 2062 y 6232, que confirmó el 17-11-2026.
# Cada uno sale del catálogo oficial (`app/services/catalogo_glosas`) con lo
# que dice el texto de MUNDIAL. Los marcados (AXA) son los mismos que Yesid
# aprobó para AXA el 19-10-2026 (OT-05).

CODIGO_DE_CAUSAL: dict[str, str] = {
    # Facturación
    "1065": "SO0601",  # osteosíntesis sin el detalle de cargos ni la factura del proveedor
    "1115": "FA0502",  # incluido en derechos de sala, Art. 49 (AXA); en la estancia, FA0105
    "1116": "FA0105",  # servicios incluidos en la estancia
    "1231": "FA5801",  # facturan un código y soportan otro (DUDOSA: o TA5801)
    "1272": "FA5802",  # procedimiento incluido en otro (AXA)
    # Tarifas
    "2012": "TA0101",  # estancia u observación: diferencia de tarifa; en una consulta, TA0201
    "2022": "TA0201",  # consulta o interconsulta: diferencia con la tarifa (Art. 48 Dec. 2423)
    "2062": "TA0601",  # materiales «incluidos en la estancia», con MVC (no FA0105)
    "2063": "TA0601",  # materiales: mayor valor cobrado (AXA)
    "2072": "TA0701",  # medicamentos: mayor valor cobrado (AXA)
    "2084": "TA0801",  # apoyo diagnóstico: diferencia con la tarifa SOAT
    # Soportes: la cuenta de siempre, sin mirar el servicio (Yesid, 25-11-2026)
    "3022": "SO0201",  # soportes que evidencian la realización de la consulta
    "3033": "SO0301",  # soportes que evidencian honorarios profesionales en procedimientos
    # Las ocho que escogió Yesid el 01-12-2026, con la LIQ-20261126015969
    # (preguntas con opciones). Las cinco primeras, por la cuenta de siempre.
    "1026": "FA0206",  # interconsulta que derivó en procedimiento (Art. 76; como AXA, OT-05)
    "1051": "FA0501",  # derechos de sala: diferencia con las cantidades
    "2033": "TA0301",  # honorarios en procedimientos: mayor valor cobrado
    "2064": "TA0601",  # material de osteosíntesis: mayor valor cobrado
    "3412": "SO4101",  # cargos sin soporte en la descripción quirúrgica
    "3012": "SO0101",  # soportes que evidencian la estancia: «SO0101 en todos»
    "9421": "CL0801",  # servicio no habilitado: el laboratorio clínico
    "1121": "CO0601",  # excede el tope de gastos médicos de la póliza: la osteosíntesis
    # Cobertura
    "5072": "CO0701",  # medicamentos sin relación con el siniestro
    # Pertinencia
    "6012": "CL0101",  # estancia no pertinente
    "6022": "CL0201",  # consulta o interconsulta no pertinente
    "6062": "CL0601",  # materiales no pertinentes (AXA); en un laboratorio, CL0801
    "6072": "CL0701",  # medicamentos no pertinentes (AXA)
    "6082": "CL0801",  # apoyo diagnóstico no pertinente (AXA)
    "6232": "CL2301",  # procedimientos o actividades no pertinentes; en una imagen, CL0801
}

# La que no tiene un equivalente claro: se dice en el aviso del lote.
CAUSALES_DUDOSAS = frozenset({"1231"})

# Las que Yesid confirmó, con su código y, en la 6232, con el CL0801 cuando
# cae en una tomografía: «dale con las tres como las propusiste» (17-11-2026,
# registro OT-07). Esos renglones ya no van a REVISAR por el código de glosa.
# La 2062 dice «los materiales están incluidos en la estancia» (FA0105), pero
# el número es de tarifas (TA06) y MUNDIAL paga una parte y escribe «se objeta
# MVC… se reconoce según costo promedio del mercado»: va con TA0601.
# La 3022 y la 3033 las escogió Yesid el 25-11-2026, con el lote
# LIQ-20261119014286: «SO0201 y SO0301», la cuenta de siempre (la primera cifra
# el grupo y las dos siguientes el servicio), aunque MUNDIAL las pusiera sobre
# la sangre de la HUS0000569913.
# Las ocho del 01-12-2026 también: «Sí, así (Recomendado)», «SO0101 en todos
# (Recomendado)», «CL0801 (Recomendado)» y «CO0601 (Recomendado)».
CAUSALES_CONFIRMADAS = frozenset(
    {"2022", "2062", "6232", "3022", "3033", "1026", "1051", "2033", "2064", "3412", "3012"}
    | {"9421", "1121"}
)

# Las que Yesid decidió sobre un servicio: en otro, `codigo_de_glosa` las deja
# sin código (01-12-2026). La 9421 la escogió sobre el laboratorio clínico que
# MUNDIAL dice no habilitado, y la 1121 sobre los materiales de osteosíntesis
# que pasan del tope de la póliza.
SOLO_PARA = {
    "9421": "el laboratorio clínico no habilitado",
    "1121": "los materiales de osteosíntesis",
}


def codigo_de_glosa(o: dict, es_servicio: bool) -> str:
    """El código de la 2284 de un renglón: el de su causal, salvo cuando MUNDIAL
    usa la causal en otro servicio del que nombra su texto general (revisión
    del 28-10-2026):
    - 1115 (incluido en derechos de sala) sobre laboratorios que, dice el
      propio texto, van incluidos en la ESTANCIA → FA0105;
    - 2012 (tarifa de estancia) sobre una CONSULTA → TA0201;
    - 6062 (materiales no pertinentes) sobre un laboratorio o un procedimiento
      (la glucometría) → CL0801;
    - 6232 (procedimientos o actividades no pertinentes) sobre una tomografía,
      una radiografía o un laboratorio → CL0801, el de apoyo diagnóstico no
      pertinente que Yesid aprobó para AXA (OT-05). Lote del 11-11-2026: el
      TAC de columna de la HUS570805. Ésta la confirmó Yesid el 17-11-2026
      (`CAUSALES_CONFIRMADAS`): no va a REVISAR; las otras tres, sí.
    """
    codigo = CODIGO_DE_CAUSAL.get(o["causal"], "")
    texto = norm_desc(f"{o['descripcion']} {o['detalle']}")
    if o["causal"] == "1115" and "ESTANCIA" in norm_desc(o["detalle"]):
        return "FA0105"
    if o["causal"] == "2012" and "CONSULTA" in texto:
        return "TA0201"
    if o["causal"] == "6062" and es_servicio:
        return "CL0801"
    if o["causal"] == "6232" and _APOYO_DX.search(norm_desc(o["descripcion"])):
        return PERTINENCIA_APOYO_DX
    # La 9421 y la 1121 se decidieron sobre un servicio (01-12-2026, `SOLO_PARA`).
    # En otro, no se sabe: sale sin código y se pregunta.
    if o["causal"] == "9421" and "LABORATORIO" not in norm_desc(o["detalle"]):
        return ""
    if o["causal"] == "1121" and es_servicio:
        return ""
    return codigo


# ─── Lectura del PDF ─────────────────────────────────────────────────────────

# El PDF escribe estas sílabas con letras especiales (lo que pymupdf entrega).
LIGADURAS = {
    "\u099e": "ti",
    "\u09a0": "tí",
    "\u08f1": "fí",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb00": "ff",
}

# Las columnas de la tabla, en orden.
COLUMNAS_PDF = ("codigo", "descripcion", "cantidad", "reclamado", "aprobado", "objetado", "texto")

_RE_PLATA = re.compile(r"^-?[\d,]+\.\d{2}$")
_RE_SINIESTRO = re.compile(r"siniestro\s+No\.\s*([\d-]+)", re.IGNORECASE)
_RE_FACTURA = re.compile(r"\bHUS\d{5,}\b")
_RE_LIQUIDACION = re.compile(r"\bLIQ-\d{8,}\b")
_RE_CAUSAL = re.compile(r"^\s*(\d{4})\s*>>")
_RE_NOMBRE = re.compile(r"\(\s*\*+\s*(.*?)\s*\*+\s*\)", re.DOTALL)
_TOTALES = {
    "t_reclamado": "Valor de Reclamación",
    "t_objetado": "Valor objetado",
    "t_pagado": "Valor Pagado",
}
# La ratificación: la segunda vuelta, cuando MUNDIAL contesta la respuesta del
# hospital («9991 >> El prestador … informa que la objeción … no ha sido
# aceptada», «SE RATIFICA OBJECION»). No trae «Valor objetado» sino estos dos,
# y su tabla dice «Objetado Inicial» y «Objetado Actual» donde la liquidación
# dice «Aprobado» y «Objetado». La primera llegó el 25-11-2026, en la
# LIQ-20261119014286: la HUS556325 y la HUS555686, $79.100 cada una.
_TOTALES_RATIFICACION = {
    "t_objetado_anterior": "Valor Objetado Anterior",
    "t_objetado_actual": "Valor Objetado Actual",
}

# Códigos con que MUNDIAL junta lo que no tiene código propio: el ítem de
# verdad está en la observación. Los tres primeros son medicamentos e insumos;
# «00014 OTROS CONCEPTOS» puede ser cualquier cosa (en la HUS551657, las
# glucometrías).
CODIGOS_GENERICOS = frozenset({"00000", "00009", "00010", "00014"})
GENERICOS_DE_SUMINISTRO = frozenset({"00000", "00009", "00010"})
# Lo que MUNDIAL pone entre (** **) sin nombrar un ítem.
# Lo que MUNDIAL pone en la observación sin nombrar un ítem: con eso no se
# busca por nombre, sólo por lo que se cobró.
_NOMBRES_QUE_NO_SON_ITEM = (
    "ELEMENTOS PROPIOS",
    "AYUDAS DIAGNOS",
    "MEDICAMENTO",
    "MATERIAL",
    "INSUMO",
    "OTROS CONCEPTOS",
)
# Las partes de una cirugía en el SOAT: cirujano, anestesiólogo, ayudante,
# derechos de sala y materiales.
SUFIJOS_DE_CIRUGIA = frozenset({"C", "CX", "AN", "AY", "DS", "MT"})
_RE_CODIGO_SOAT = re.compile(r"^(\d{4,5})([A-Z]{1,2})?$")
# Un código ATC (V03AN01, el OXIGENO MEDICINAL) es de un medicamento, aunque el
# export no traiga su código de medicamento: el bot lo tomaba por un
# procedimiento y completaba el oxígeno con una placa bipolar (lote del 26-11,
# HUS0000554611; DGH lo rechazó el 02-12-2026).
_RE_ATC = re.compile(r"^[A-Z]\d{2}[A-Z]{2}\d{2}$")
# La glucometría (903883H en el DGH) no tiene código SOAT: se cobra por el
# Art. 87 (LA PREVISORA la liquida como «ART8703 … ARTICULO 87 GLUCOMETRIA»), y
# en la cuenta SOAT de DGH queda con su CUPS. El 02-12-2026 (ERRORES_1.xlsx del
# lote del 26-11) DGH aceptó el 903883 en la HUS0000584292 y rechazó el SOAT
# 19490, que es como MUNDIAL la llama, en la HUS0000576100.
GLUCOMETRIA = "903883"
# «p/e.c.g»: las siglas con puntos y las abreviaturas «p/» y «c/».
_RE_SIGLA_CON_PUNTOS = re.compile(r"\b(?:[A-Za-z]\.)+[A-Za-z]\b\.?")
_RE_ABREVIATURA = re.compile(r"\b[A-Za-z]/")


def _limpio(texto: str) -> str:
    for raro, bien in LIGADURAS.items():
        texto = texto.replace(raro, bien)
    return texto


def _ligadura_partida(texto: str) -> str:
    """«examenfí sico» → «examen físico»: cuando la letra especial cae al final
    de una línea, queda pegada a la palabra de antes. Ninguna palabra termina
    en «fí» o «tí» seguida de otra que empieza en minúscula."""
    return re.sub(r"(\w)(fí|tí) (?=[a-záéíóúñ])", r"\1 \2", texto)


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


def _exigir_pymupdf():
    try:
        import pymupdf
    except ImportError:  # pragma: no cover - depende de la instalación
        sys.stderr.write("ERROR: falta pymupdf.\n    py -m pip install pymupdf\n")
        raise
    return pymupdf


def es_liquidacion_mundial(datos: bytes) -> bool:
    """¿Este PDF es una liquidación de siniestros SOAT de SEGUROS MUNDIAL?"""
    pymupdf = _exigir_pymupdf()
    try:
        with pymupdf.open(stream=datos, filetype="pdf") as doc:
            texto = " ".join(_limpio(doc[i].get_text()) for i in range(min(2, len(doc))))
    except Exception:  # un PDF dañado no es de nadie: lo dice el lector que toque
        return False
    texto = texto.upper()
    return "LIQUIDACION DE SINIESTROS SOAT" in texto and (
        "SEGUROSMUNDIAL" in texto or "SINIESTRO NO." in texto
    )


def _palabras(pagina) -> list[tuple[float, float, str]]:
    """(x de inicio, y del centro, texto) de cada palabra, armadas letra por
    letra. `get_text("words")` bota la letra especial de «fí» («Radiogra a»),
    y esa letra no tiene ancho: la que sigue queda separada aunque sea de la
    misma palabra."""
    letras = []
    for bloque in pagina.get_text("rawdict").get("blocks", ()):
        for linea in bloque.get("lines", ()):
            for span in linea.get("spans", ()):
                for c in span.get("chars", ()):
                    x0, y0, x1, y1 = c["bbox"]
                    letras.append((x0, x1, (y0 + y1) / 2, c["c"]))
    renglones: list[tuple[float, list]] = []
    for x0, x1, y, ch in sorted(letras, key=lambda c: (c[2], c[0])):
        if renglones and abs(renglones[-1][0] - y) <= 1.5:
            renglones[-1][1].append((x0, x1, ch))
        else:
            renglones.append((y, [(x0, x1, ch)]))
    palabras = []
    for y, letras_del_renglon in renglones:
        actual, inicio, fin, previa = [], 0.0, None, ""
        for x0, x1, ch in sorted(letras_del_renglon):
            separa = ch.isspace() or (
                fin is not None and x0 - fin > 1.2 and not (previa in LIGADURAS and x0 - fin < 6)
            )
            if separa and actual:
                palabras.append((inicio, y, _limpio("".join(actual))))
                actual = []
            if ch.isspace():
                fin, previa = x1, ch
                continue
            if not actual:
                inicio = x0
            actual.append(ch)
            fin, previa = x1, ch
        if actual:
            palabras.append((inicio, y, _limpio("".join(actual))))
    return palabras


def _rayas(pagina) -> list[tuple[float, float, float]]:
    """(alto, desde x, hasta x) de cada raya horizontal de la página."""
    rayas = []
    for dibujo in pagina.get_drawings():
        for item in dibujo.get("items", ()):
            if item[0] == "re":
                r = item[1]
                if r.height <= 1.5 and r.width > 5:
                    rayas.append((round(r.y0, 1), r.x0, r.x1))
    return rayas


def _bordes_de_columnas(rayas) -> list[float] | None:
    """Dónde empieza cada una de las 7 columnas: las rayas de un renglón vienen
    partidas por columna (código, descripción, cant, los tres valores y la
    observación)."""
    por_alto: dict[float, list[float]] = defaultdict(list)
    for alto, x0, x1 in rayas:
        por_alto[alto].append(x0)
    for alto in sorted(por_alto):
        inicios = sorted({round(x) for x in por_alto[alto]})
        if len(inicios) >= 7:
            return [float(x) for x in inicios[:7]]
    return None


def leer_liquidacion(ruta: Path) -> list[dict]:
    """Las reclamaciones de un PDF de liquidación, con todos sus renglones.

    Cada una: {"factura", "siniestro", "liquidacion", "archivo", "pagina",
    "renglones": [...], y sus totales}. Para cuando no cuadra al peso con los
    totales del propio PDF.
    """
    pymupdf = _exigir_pymupdf()
    reclamos: list[dict] = []
    actual: dict | None = None
    bordes: list[float] | None = None
    with pymupdf.open(str(ruta)) as doc:
        for npag, pagina in enumerate(doc, start=1):
            palabras = _palabras(pagina)
            texto = " ".join(p[2] for p in palabras)
            m = _RE_SINIESTRO.search(texto)
            if m:
                previo = texto[: m.start()]
                liq = _RE_LIQUIDACION.findall(previo)
                fac = _RE_FACTURA.search(texto[m.end() :])
                actual = {
                    "factura": factura_larga(fac.group(0)) if fac else "",
                    "siniestro": m.group(1),
                    "liquidacion": liq[-1] if liq else "",
                    "archivo": ruta.name,
                    "pagina": npag,
                    "renglones": [],
                }
                reclamos.append(actual)
            if actual is None:
                continue
            for clave, etiqueta in {**_TOTALES, **_TOTALES_RATIFICACION}.items():
                mt = re.search(re.escape(etiqueta) + r"\s*:\s*\$\s*([\d,]+(?:\.\d{2})?)", texto)
                if mt:
                    actual[clave] = a_entero(mt.group(1))
            rayas = _rayas(pagina)
            bordes = _bordes_de_columnas(rayas) or bordes
            if not bordes:
                continue
            altos = sorted(
                {a for a, x0, x1 in rayas if x0 <= bordes[0] + 5 and x1 >= bordes[1] - 5}
            )
            for arriba, abajo in zip(altos, altos[1:]):
                _leer_renglon([p for p in palabras if arriba <= p[1] < abajo], bordes, actual, npag)
    for r in reclamos:
        # La ratificación no trae «Valor objetado»: lo que sigue objetado es el
        # «Valor Objetado Actual», y es lo que suman sus renglones.
        if "t_objetado" not in r and "t_objetado_actual" in r:
            r["ratificada"] = True
            r["t_objetado"] = r["t_objetado_actual"]
    return reclamos


def _columna(x: float, bordes: list[float]) -> str:
    nombre = COLUMNAS_PDF[0]
    for borde, columna in zip(bordes, COLUMNAS_PDF):
        if x >= borde - 2:
            nombre = columna
    return nombre


def _leer_renglon(palabras, bordes, actual: dict, npag: int) -> None:
    if not palabras:
        return
    celdas: dict[str, list[str]] = {c: [] for c in COLUMNAS_PDF}
    for x, y, t in sorted(palabras, key=lambda p: (round(p[1]), p[0])):
        celdas[_columna(x, bordes)].append(t)
    if "Observación" in celdas["texto"] or "Código" in celdas["codigo"]:
        return  # el encabezado de la tabla
    if (celdas["codigo"] or celdas["descripcion"])[:1] == ["Total"]:
        actual["fila_total"] = [
            a_entero(t)
            for c in ("reclamado", "aprobado", "objetado")
            for t in celdas[c]
            if _RE_PLATA.match(t)
        ]
        return
    plata = {
        c: [a_entero(t) for t in celdas[c] if _RE_PLATA.match(t)]
        for c in ("reclamado", "aprobado", "objetado")
    }
    texto = _ligadura_partida(_texto(" ".join(celdas["texto"])))
    if not any(plata.values()) and not celdas["cantidad"]:
        # El renglón siguió en la página de abajo: es el mismo, aunque traiga
        # el pedazo que sobró del código («14165C» arriba y «X» abajo).
        if actual["renglones"]:
            previo = actual["renglones"][-1]
            previo["codigo"] += "".join(celdas["codigo"]).upper()
            previo["texto"] = _ligadura_partida(_texto(f"{previo['texto']} {texto}"))
            previo["descripcion"] = _texto(
                f"{previo['descripcion']} {' '.join(celdas['descripcion'])}"
            )
            if not previo["causal"]:
                causal = _RE_CAUSAL.match(previo["texto"])
                previo["causal"] = causal.group(1) if causal else ""
        return
    cantidad = "".join(celdas["cantidad"])
    causal = _RE_CAUSAL.match(texto)
    actual["renglones"].append(
        {
            # El código puede venir partido en dos líneas: «14165A» y «N».
            "codigo": "".join(celdas["codigo"]).upper(),
            "descripcion": _texto(" ".join(celdas["descripcion"])),
            "cantidad": int(cantidad) if cantidad.isdigit() else 0,
            "reclamado": sum(plata["reclamado"]),
            "aprobado": sum(plata["aprobado"]),
            "objetado": sum(plata["objetado"]),
            "causal": causal.group(1) if causal else "",
            "texto": texto,
            "pagina": npag,
        }
    )


def comprobar_reclamo(r: dict) -> list[str]:
    """Lo que no cuadra entre los renglones leídos y los totales del PDF."""
    fallas = []
    for clave, campo in (("t_reclamado", "reclamado"), ("t_objetado", "objetado")):
        suma = sum(x[campo] for x in r["renglones"])
        dicho = r.get(clave)
        if dicho is None:
            fallas.append(f"no se encontró el «{_TOTALES[clave]}»")
        elif suma != dicho:
            fallas.append(
                f"los renglones suman {a_texto(suma)} de {campo} y el PDF dice {a_texto(dicho)}"
            )
    if not r["factura"]:
        fallas.append("no se encontró el número de la reclamación (HUS…)")
    return fallas


def leer_liquidaciones(
    rutas: list[Path], avisos: list[str] | None = None, ratificadas: list[dict] | None = None
) -> list[dict]:
    """Todas las reclamaciones de los PDF, comprobadas al peso.

    Una reclamación repetida (el mismo PDF subido dos veces) se lee una vez.
    Dos liquidaciones distintas de la misma factura paran todo.

    Las ratificaciones (la segunda vuelta de una glosa que ya existía) no son
    glosas nuevas y no vuelven: van a `ratificadas`, y el aviso lo dice. Yesid,
    25-11-2026, escogió «No, aparte (Recomendado)»: subidas como objeción nueva,
    DGH puede devolver todo el archivo con «La FACTURA se encuentra (Objetada)».
    La misma ratificación repetida se aparta una vez; dos distintas de la misma
    factura salen las dos, a la vista.
    """
    reclamos: list[dict] = []
    vistas: dict[str, tuple] = {}
    apartadas: list[dict] = []
    huellas_apartadas: set[tuple] = set()
    for ruta in rutas:
        leidos = leer_liquidacion(ruta)
        if not leidos:
            raise ValueError(
                f"{ruta.name} no parece una liquidación de siniestros SOAT de SEGUROS MUNDIAL: "
                "no se encontró ninguna «Liquidación de siniestro No.»."
            )
        for r in leidos:
            fallas = comprobar_reclamo(r)
            if fallas:
                raise ValueError(
                    f"{ruta.name}, siniestro {r['siniestro']} ({r['factura'] or 'sin factura'}): "
                    + "; ".join(fallas)
                    + ". No se leyó bien: no se entrega nada."
                )
            if r.get("ratificada"):
                huella = (r["factura"], r["siniestro"], r["liquidacion"], r["t_objetado"])
                if huella not in huellas_apartadas:
                    huellas_apartadas.add(huella)
                    apartadas.append(r)
                continue
            huella = (r["siniestro"], r["liquidacion"], r["t_reclamado"], r["t_objetado"])
            if r["factura"] in vistas:
                if vistas[r["factura"]] != huella:
                    raise ValueError(
                        f"{r['factura']} viene en dos liquidaciones distintas (siniestros "
                        f"{vistas[r['factura']][0]} y {r['siniestro']}). ¿Es una "
                        "reliquidación? Lo decide el auditor: no se entrega nada."
                    )
                if avisos is not None:
                    avisos.append(
                        f"{r['factura']} viene dos veces, igual (siniestro {r['siniestro']}): "
                        "se leyó una vez."
                    )
                continue
            vistas[r["factura"]] = huella
            reclamos.append(r)
    if ratificadas is not None:
        ratificadas.extend(apartadas)
    if avisos is not None:
        avisos.extend(aviso_de_ratificadas(apartadas))
    return reclamos


AVISO_RATIFICADA = (
    "RATIFICADA: MUNDIAL ratifica la objeción después de la respuesta del hospital. No es "
    "glosa nueva y no va en el OBJECIONES (Yesid, 25-11-2026): se trabaja como ratificada"
)


def aviso_de_ratificadas(ratificadas: list[dict]) -> list[str]:
    """El aviso del lote con las ratificaciones que no van en el OBJECIONES."""
    if not ratificadas:
        return []
    cuales = ", ".join(f"{r['factura']} ({a_texto(r['t_objetado'])})" for r in ratificadas)
    total = sum(r["t_objetado"] for r in ratificadas)
    return [
        f"{len(ratificadas)} reclamación(es) del PDF son RATIFICACIONES de MUNDIAL, no glosas "
        f"nuevas: {cuales}, {a_texto(total)} en total. No van en el OBJECIONES (Yesid, "
        "25-11-2026): la objeción de cada una ya existía, y DGH puede devolver el archivo con "
        "«La FACTURA se encuentra (Objetada)». Están en «Para revisar», para trabajarlas como "
        "ratificadas."
    ]


def trazas_de_ratificadas(ratificadas: list[dict]) -> list[dict]:
    """Un renglón por cada servicio ratificado, para la hoja REVISAR (no van en
    el archivo)."""
    salida = []
    for r in ratificadas:
        for x in r["renglones"]:
            # En la ratificación, la quinta columna es el «Valor Objetado
            # Inicial» (en la liquidación es «Aprobado») y la sexta el «Actual».
            inicial = x["aprobado"]
            salida.append(
                {
                    "factura": r["factura"],
                    "codigo_objecion": "",
                    "valor": x["objetado"],
                    "cod_entidad": x["codigo"],
                    "desc_entidad": x["descripcion"],
                    "unitario_entidad": "",
                    "cod_dgh": "",
                    "servicio_dgh": "",
                    "unitario_dgh": "",
                    "centro_costo": "",
                    "confianza": "",
                    "motivos": (
                        f"siniestro {r['siniestro']}, {r['liquidacion'] or r['archivo']}: "
                        f"objetado inicial {a_texto(inicial)}, actual {a_texto(x['objetado'])}"
                    ),
                    "puntaje": 0,
                    "aviso": f"{AVISO_RATIFICADA}.",
                    "observacion": x["texto"],
                }
            )
    return salida


# «Se objeta medicamento Iobitridol 300mg/50 ml ( 2 )»: el ítem es lo que sigue.
_RE_PALABRA_GENERICA = re.compile(r"(?i)^(?:medicamentos?|insumos?)\s+(?!(?:de|del|y|no)\b)")


def nombre_del_item(renglon: dict) -> str:
    """El ítem que MUNDIAL nombra en su observación, entre (** **), o lo que
    sigue a «Se objeta» cuando no lo encierra. Vacío si no nombra uno.

    En un renglón de código genérico de medicamentos o insumos (00010 «INSUMOS
    MEDICOS»), una tomografía o un laboratorio no es el ítem: es el examen con
    que se usó («Se objeta tomografía y cobros asociados»). El ítem lo dice el
    valor (`_por_el_valor`).
    """
    propio = renglon["texto"].split(">>")[-1]
    m = _RE_NOMBRE.search(propio)
    if m:
        nombre = _texto(m.group(1).strip("* "))
        # «elementos propios de sala de cirugía BAYONETA…»: el ítem es lo que sigue.
        nombre = re.sub(r"(?i)^elementos\s+propios\s+de\s+sala\s+de\s+cirug\S*\s*", "", nombre)
    else:
        m = re.search(r"Se\s+objeta(?:\(n\)|n)?\s+(.+?)(?:,|\.|\bno\s+pert)", propio, re.I)
        nombre = _texto(m.group(1)) if m else ""
    nombre = re.sub(r"^(?:IC\w+|\d+)\s+", "", nombre)  # «52 DEXTROSA…», «IC2920 Cateter…»
    nombre = _RE_PALABRA_GENERICA.sub("", nombre)
    if not nombre or nombre.isdigit() or norm_desc(nombre).startswith(_NOMBRES_QUE_NO_SON_ITEM):
        return ""
    if renglon.get("codigo") in GENERICOS_DE_SUMINISTRO and _APOYO_DX.search(norm_desc(nombre)):
        return ""
    return nombre


def objeciones_de(reclamos: list[dict]) -> list[dict]:
    """Un renglón por cada cosa que MUNDIAL objetó, en el orden del PDF."""
    salida = []
    for r in reclamos:
        for x in r["renglones"]:
            if x["objetado"] <= 0:
                continue
            salida.append(
                {
                    "cxc": r["factura"],
                    "siniestro": r["siniestro"],
                    "liquidacion": r["liquidacion"],
                    "archivo": r["archivo"],
                    "pagina": x["pagina"],
                    "codigo_mundial": x["codigo"],
                    "descripcion": x["descripcion"],
                    "nombre": nombre_del_item(x),
                    "cantidad": x["cantidad"],
                    "reclamado": x["reclamado"],
                    "aprobado": x["aprobado"],
                    "valor": x["objetado"],
                    "causal": x["causal"],
                    "codigo": CODIGO_DE_CAUSAL.get(x["causal"], ""),
                    "texto": x["texto"],
                    "detalle": _texto(x["texto"].split(">>")[-1]),
                }
            )
    return salida


# ─── El servicio de cada renglón ─────────────────────────────────────────────

MOTIVO_SOAT = "va con el código SOAT que nombra MUNDIAL (P-80)"
MOTIVO_CIRUGIA = "parte de la cirugía {soat}: va con el código de la cirugía (P-80)"
MOTIVO_SIN_CUPO = (
    "el {codigo} ya no tenía cupo (lo que se cobró por él ya está objetado): va con "
    "{otro}, la variante del mismo nombre y precio"
)
AVISO_OTRA_VARIANTE = (
    "va con otra variante del mismo producto, porque la que cruzó ya no tenía cupo: confirmar"
)
MOTIVO_GLUCOMETRIA = (
    "la glucometría va con su CUPS 903883: no tiene código SOAT (se cobra por el "
    "Art. 87), y así la aceptó DGH el 02-12-2026"
)
MOTIVO_UNICO = "es el único código de medicamentos e insumos que la factura tiene en DGH"
AVISO_UNICO = (
    "DGH tiene todos los medicamentos e insumos de esta factura como «{nombre}»: confirmar"
)
AVISO_COMPLETADO = (
    "lo completó el bot con un medicamento o insumo de esta factura ({porque}): confirmar"
)
AVISO_SIN_NOMBRE = (
    "MUNDIAL no nombra el ítem ({codigo} «{desc}»): cruzó por lo que dice que se cobró; confirmar"
)
AVISO_MEDIA = "confianza MEDIA: confirmar el renglón"
MOTIVO_VALOR_UNICO = "es el único {clase} de la factura que vale {valor}"
MOTIVO_VALOR_CANTIDAD = "de los que valen {valor}, es el único con la cantidad {cantidad}"
MOTIVO_VALOR_NOMBRE = "de los que valen {valor}, es el que nombra MUNDIAL"
MOTIVO_SIN_CODIGO_DEL_ITEM = "MUNDIAL no le pone código al ítem ({codigo} «{desc}»): {porque}"
AVISO_POR_EL_VALOR = (
    "cruzó por el valor: MUNDIAL lo llama «{mundial}» y en el DGH es «{dgh}»; confirmar"
)
AVISO_OTRA_CANTIDAD = (
    "cruzó por el valor, pero MUNDIAL dice {mundial} y el renglón del DGH trae {dgh}; confirmar"
)
AVISO_PROCEDIMIENTO_DGH = (
    "procedimiento con el código del DGH: en AXA, DGH sólo aceptó el SOAT en los "
    "procedimientos (P-80); si lo rechaza, MUNDIAL no dijo el SOAT"
)
AVISO_SIN_CODIGO = "la causal {causal} no está en la tabla: sin código de glosa, DGH lo rechaza"
AVISO_SIN_CODIGO_ACA = (
    "Yesid decidió la causal {causal} para {para}, y MUNDIAL la usa en otro servicio: "
    "sin código de glosa, DGH lo rechaza"
)
AVISO_SIN_FACTURA = "la factura no está en el export del DGH: SLNSERPRO vacío, DGH lo rechaza"
AVISO_OTRO_SERVICIO = (
    "MUNDIAL usa la causal {causal} en otro servicio: va con {codigo} y no con {tabla}; confirmar"
)
AVISO_DUDOSA = "código de glosa propuesto sin equivalente claro ({causal} → {codigo}): confirmar"


def codigo_soat(o: dict, lineas: list[LineaDgh] | None = None) -> tuple[str, str]:
    """(código SOAT para SLNSERPRO, por qué), o ("", "") si no es un servicio
    del tarifario SOAT.

    Lo es si el código de MUNDIAL está en el manual SOAT con un nombre que se
    parece a la descripción; o si es una parte de cirugía (14165C, 14165AN…)
    de un código que está en la homologación CUPS→SOAT; o si la factura tiene
    en el DGH un procedimiento homologado a ese código. Un código propio de
    MUNDIAL para un medicamento (1551, 3014…) puede coincidir con un código
    SOAT, pero su nombre no, ni la factura tiene ese procedimiento: por eso se
    mira.

    Si lo único que la factura tiene homologado a ese SOAT es la glucometría,
    es ella, y va con su CUPS (`GLUCOMETRIA`): MUNDIAL la llama «19490
    GLUCOSA», y DGH rechazó ese SOAT (02-12-2026).
    """
    m = _RE_CODIGO_SOAT.match(o["codigo_mundial"])
    if not m or o["codigo_mundial"] in CODIGOS_GENERICOS:
        return "", ""
    base, sufijo = m.group(1), m.group(2) or ""
    cups = soat_a_cups().get(base, frozenset())
    homologadas = [x for x in lineas or () if not es_suministro(x) and x.codigos & cups]
    if not sufijo and homologadas and all(_es_glucometria(x) for x in homologadas):
        return GLUCOMETRIA, MOTIVO_GLUCOMETRIA
    nombre = nombre_soat().get(base, "")
    if nombre and parecido_desc(norm_desc(o["descripcion"]), norm_desc(nombre)) >= 0.35:
        return base, MOTIVO_SOAT
    if cups and sufijo in SUFIJOS_DE_CIRUGIA:
        return base, MOTIVO_CIRUGIA.format(soat=base)
    if cups and not sufijo:
        procedimientos = [x for x in lineas or () if not es_suministro(x)]
        desc = norm_desc(o["descripcion"])
        if any(x.codigos & cups for x in procedimientos) or any(
            parecido_desc(desc, d) >= 0.35 for x in procedimientos for d in x.descripciones
        ):
            return base, MOTIVO_SOAT
    return "", ""


def es_suministro(linea: LineaDgh) -> bool:
    """Un medicamento, un material o una OPF del DGH: lo que trae código de
    medicamento en el export (2024000965, MG0038, 150101… no tienen la forma de
    uno), o la forma de su código. «MED» («MEDICAMENTO ANULAR») es como DGH
    tiene los de la HUS0000551657. Un código ATC (V03AN01, el oxígeno) también
    es un medicamento (`_RE_ATC`)."""
    codigo = str(linea.codigo or "").upper()
    return (
        bool(getattr(linea, "cod_med", None))
        or codigo == "MED"
        or bool(_RE_ATC.match(codigo))
        or clase_del_servicio(codigo) != CLASE_SERVICIO
    )


def _es_glucometria(linea: LineaDgh) -> bool:
    """La glucometría del DGH (903883H, CUPS 903883): va con su CUPS."""
    return GLUCOMETRIA in linea.codigos and not es_suministro(linea)


def _variante_con_cupo(
    o: dict,
    elegida: LineaDgh,
    lineas: list[LineaDgh],
    objetado: dict[tuple[str, str], int],
) -> LineaDgh | None:
    """Otra variante del mismo producto, si la que cruzó ya no tiene cupo.

    DGH rechaza el archivo si lo objetado a un código pasa lo que se cobró por
    él (DGH-09). En la HUS0000554611 (lote del 26-11) dos catéteres de $11.600
    iban al FMQ0112, que se cobró una sola vez, por $11.600. Yesid, 02-12-2026:
    «arregla lo del catéter FMQ0112 en el bot».

    Variante es otro código de la factura que comparte el nombre con el que
    cruzó y vale lo mismo por unidad: el CATETER INTRAVENOSO 18, 20 o 22, a
    $5.800. Entre las que tienen cupo, primero la que tiene una línea igual al
    renglón (valor y cantidad), después la que ya usan otros renglones del lote,
    y después la de más cupo. `None` si la que cruzó alcanza, o si ninguna otra
    tiene cupo: no se inventa, y el aviso del lote dice que pasa el tope.
    """
    cxc = o["cxc"]

    def cupo(codigo: str) -> float:
        cobrado = sum(x.valor for x in lineas if x.codigo == codigo)
        return cobrado - objetado.get((cxc, codigo), 0)

    if cupo(elegida.codigo) >= o["valor"]:
        return None
    nombre = palabras_del_nombre(elegida.descripcion)
    candidatas = [
        x
        for x in lineas
        if x.codigo != elegida.codigo
        and es_suministro(x)
        and abs(x.unitario - elegida.unitario) < 1
        and nombre & palabras_del_nombre(x.descripcion)
        and cupo(x.codigo) >= o["valor"]
    ]
    if not candidatas:
        return None
    return max(
        candidatas,
        key=lambda x: (
            abs(x.valor - o["reclamado"]) < 1 and x.cantidad == o["cantidad"],
            objetado.get((cxc, x.codigo), 0) > 0,
            cupo(x.codigo),
        ),
    )


def _para_cruzar(texto: str) -> str:
    """El nombre de MUNDIAL listo para buscarlo en el DGH: «p/e.c.g» es «ECG».

    El motor común cuenta las letras sueltas como palabras, y la «E» de
    «e.c.g» señalaba la BUPIVACAINA «C/ E» como el único servicio con esas
    palabras (lote del 26-11, HUS0000554611; DGH lo rechazó el 02-12-2026). Las
    siglas con puntos se juntan y se quitan las abreviaturas «p/» y «c/». Sólo
    para buscar: el CRDOBSERV lleva el nombre como lo escribe MUNDIAL.
    """
    juntas = _RE_SIGLA_CON_PUNTOS.sub(lambda m: m.group(0).replace(".", ""), texto or "")
    return " ".join(_RE_ABREVIATURA.sub(" ", juntas).split())


def _completar(o: dict, nombre: str, suministros: list[LineaDgh]) -> tuple[LineaDgh, str]:
    """El suministro de la factura con que se completa un renglón que no cruzó.

    Como en NORSALUD: palabras en común con el ítem (2 puntos), y lo que
    MUNDIAL dice que se cobró igual a la línea (1 punto). Entre iguales, uno
    que alcance para lo objetado y que menos se haya usado. Nunca sale de la
    factura: el código es del export del DGH.
    """
    # «00014 OTROS CONCEPTOS» no nombra nada: sus palabras hacían ganar a la
    # CREATININA «… U OTROS FLUIDOS» (HUS0000584292, 02-12-2026).
    sin_item = o.get("codigo_mundial") in CODIGOS_GENERICOS - GENERICOS_DE_SUMINISTRO
    mias = palabras_del_nombre(_para_cruzar(nombre or ("" if sin_item else o["descripcion"])))

    def puntos(x: LineaDgh) -> int:
        # «ML» o «18» los comparte cualquiera: la «Bureta 150ml» no es la
        # JERINGA DESECHABLE 10 ML (lote del 11-11-2026, HUS570805).
        p = 2 if mias & palabras_del_nombre(x.descripcion) else 0
        return p + (1 if abs(x.valor - o["reclamado"]) < 1 else 0)

    def clave(x: LineaDgh):
        alcanza = x.valor >= o["valor"]
        # Si alcanza, el más cercano a lo objetado; si ninguno alcanza, el mayor.
        return (puntos(x), alcanza, -x.usos, -x.valor if alcanza else x.valor)

    elegido = max(suministros, key=clave)
    gano = puntos(elegido)
    por_que = (
        "lo nombra y vale lo mismo"
        if gano >= 3
        else "lo nombra"
        if gano == 2
        else "vale lo mismo"
        if gano == 1
        else "ninguno se parece"
    )
    if elegido.valor < o["valor"]:
        por_que += f"; OJO: vale {a_texto(elegido.valor)}, menos de lo objetado"
    return elegido, por_que


def _suministros(o: dict, lineas: list[LineaDgh]) -> list[LineaDgh]:
    """Entre qué renglones de la factura se busca: los medicamentos e
    insumos; con «00014 OTROS CONCEPTOS», que puede ser cualquier cosa, todos."""
    if o["codigo_mundial"] in CODIGOS_GENERICOS - GENERICOS_DE_SUMINISTRO:
        return list(lineas)
    return [x for x in lineas if es_suministro(x)]


def _por_el_valor(o: dict, candidatos: list[LineaDgh]) -> tuple[Cruce, str] | None:
    """(el cruce, el aviso) por lo que MUNDIAL dice que se cobró, o `None`.

    Lo pidió Yesid el 17-11-2026, con la liquidación LIQ-20261111012689:
    «algunos servicios no tienen código de servicio entonces tener en cuenta
    por el valor con el archivo de servicios facturados para saber que
    servicio estan glosando». MUNDIAL trae «00010 INSUMOS MEDICOS» o «00000
    MEDICAMENTO» sin decir cuál; el renglón de la factura que vale lo mismo
    lo dice.

    - Si un solo servicio de los candidatos vale eso, es ése.
    - Si varios distintos valen eso, decide la cantidad, y después el nombre
      que da MUNDIAL. Si siguen varios, `None`: no se adivina.

    Queda en ALTA cuando el código es genérico, el valor señala uno solo, la
    cantidad es la misma y, si MUNDIAL nombra el ítem, el nombre no lo
    contradice. Lo demás queda en MEDIA y va a REVISAR.
    """
    iguales = [x for x in candidatos if abs(x.valor - o["reclamado"]) < 1]
    if not iguales:
        return None
    valor = a_texto(o["reclamado"])
    clase = (
        "servicio"
        if o["codigo_mundial"] in CODIGOS_GENERICOS - GENERICOS_DE_SUMINISTRO
        else "medicamento o insumo"
    )
    porque = MOTIVO_VALOR_UNICO.format(clase=clase, valor=valor)
    # ¿Lo dijo el valor solo? Si hubo que desempatar, no es tan seguro.
    solo_el_valor = len({x.codigo for x in iguales}) == 1
    if not solo_el_valor and o["cantidad"]:
        misma = [x for x in iguales if x.cantidad == o["cantidad"]]
        if misma:
            iguales = misma
            porque = MOTIVO_VALOR_CANTIDAD.format(valor=valor, cantidad=o["cantidad"])
    mias = palabras_del_nombre(o["nombre"]) if o["nombre"] else set()
    if len({x.codigo for x in iguales}) > 1 and mias:
        nombrados = [x for x in iguales if mias & palabras_del_nombre(x.descripcion)]
        if nombrados:
            iguales = nombrados
            porque = MOTIVO_VALOR_NOMBRE.format(valor=valor)
    if len({x.codigo for x in iguales}) > 1:
        return None
    linea = min(iguales, key=lambda x: x.usos)
    linea.usos += 1
    generico = o["codigo_mundial"] in CODIGOS_GENERICOS
    misma_cantidad = not o["cantidad"] or linea.cantidad == o["cantidad"]
    lo_contradice = bool(mias) and not mias & palabras_del_nombre(linea.descripcion)
    if generico:
        porque = MOTIVO_SIN_CODIGO_DEL_ITEM.format(
            codigo=o["codigo_mundial"], desc=o["descripcion"], porque=porque
        )
    if not misma_cantidad:
        aviso = AVISO_OTRA_CANTIDAD.format(mundial=o["cantidad"], dgh=linea.cantidad)
    elif lo_contradice or not generico:
        # Como en el CRDOBSERV: del genérico, el ítem que nombra; de lo demás,
        # su descripción («Bureta 150ml»).
        mundial = (
            (o["nombre"] or o["descripcion"]) if generico else (o["descripcion"] or o["nombre"])
        )
        aviso = AVISO_POR_EL_VALOR.format(mundial=mundial, dgh=linea.descripcion)
    else:
        aviso = ""
    confianza = "ALTA" if generico and solo_el_valor and not aviso else "MEDIA"
    if confianza == "MEDIA" and not aviso:
        aviso = AVISO_MEDIA
    return Cruce(linea, confianza, porque, 9.0 if confianza == "ALTA" else 6.0), aviso


def _cruzar_suministro(o: dict, lineas: list[LineaDgh]):
    """El renglón del DGH de un medicamento o insumo, por el motor común, sólo
    entre los suministros de la factura. Con el nombre de la observación si el
    código de MUNDIAL es genérico (00010 «INSUMOS MEDICOS»)."""
    suministros = _suministros(o, lineas)
    generico = o["codigo_mundial"] in CODIGOS_GENERICOS
    nombre = o["nombre"] if (generico or not o["descripcion"]) else o["descripcion"]
    cruce = resolver_servicio(
        suministros,
        descripcion=_para_cruzar(nombre) if not (generico and not o["nombre"]) else "",
        valor=o["reclamado"],
        cantidad=o["cantidad"],
    )
    return cruce, suministros, nombre


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]],
    trazas: list[dict] | None = None,
    avisos: list[str] | None = None,
) -> list[dict]:
    """Los renglones del formato OBJECIONES, uno por cosa objetada."""
    consec: dict[str, int] = {}
    for lineas in servicios_dgh.values():
        for x in lineas:
            x.usos = 0

    filas: list[dict] = []
    por_el_valor = 0
    sin_codigo_aca: dict[str, int] = defaultdict(int)
    # Lo objetado a cada código hasta ahora, para no pasar lo cobrado (DGH-09).
    objetado: dict[tuple[str, str], int] = defaultdict(int)
    for o in objeciones:
        consec.setdefault(o["cxc"], len(consec) + 1)
        lineas = servicios_dgh.get(o["cxc"], [])
        soat, porque = codigo_soat(o, lineas)
        aviso = ""
        if soat:
            # El servicio del DGH sólo va al reporte, para saber cuál es.
            cruce = resolver_servicio(
                [x for x in lineas if not es_suministro(x)],
                descripcion=o["descripcion"],
                valor=o["reclamado"],
                cantidad=o["cantidad"],
            )
            slnserpro, confianza, motivo = soat, "ALTA", porque
            nombre = o["descripcion"]
            if cruce.linea is None:
                # Para el reporte: las líneas del DGH homologadas a ese SOAT.
                cups = soat_a_cups().get(soat, frozenset()) or frozenset({soat})
                cruce.linea = next(
                    (x for x in lineas if not es_suministro(x) and x.codigos & cups), None
                )
        else:
            generico = o["codigo_mundial"] in CODIGOS_GENERICOS
            por_valor = None
            if generico and o["codigo_mundial"] not in GENERICOS_DE_SUMINISTRO:
                # «00014 OTROS CONCEPTOS» no es un medicamento ni un insumo
                # (MUNDIAL tiene 00000, 00009 y 00010 para eso): primero los
                # servicios. La glucometría de $5.800 de la HUS0000584292
                # empataba con un «MED» del mismo valor (02-12-2026).
                por_valor = _por_el_valor(o, [x for x in lineas if not es_suministro(x)])
            if por_valor is None and generico:
                por_valor = _por_el_valor(o, _suministros(o, lineas))
            if por_valor is not None:
                (cruce, aviso), suministros = por_valor, _suministros(o, lineas)
                nombre = o["nombre"] or o["descripcion"]
                por_el_valor += 1
            else:
                cruce, suministros, nombre = _cruzar_suministro(o, lineas)
                aviso = cruce.aviso
                if cruce.linea is None:
                    # El nombre no cruzó: lo que se cobró, antes de completar.
                    por_valor = _por_el_valor(o, suministros)
                    if por_valor is not None:
                        cruce, aviso = por_valor
                        por_el_valor += 1
            slnserpro, confianza, motivo = "", cruce.confianza, cruce.motivos
            if cruce.linea is not None:
                slnserpro = cruce.linea.codigo
            elif len({x.codigo for x in suministros}) == 1:
                unico = suministros[0]
                unico.usos += 1
                cruce.linea = unico
                slnserpro, confianza, motivo = unico.codigo, "MEDIA", MOTIVO_UNICO
                aviso = AVISO_UNICO.format(nombre=f"{unico.codigo} {unico.descripcion}")
            elif suministros or lineas:
                # DGH-06: ninguna celda vacía. Un suministro de la misma
                # factura —o, si no tiene ninguno, cualquier servicio suyo—:
                # el que más se parece (DGH-10, se completa, no se cruza).
                elegido, por_que = _completar(o, nombre, suministros or lineas)
                elegido.usos += 1
                cruce.linea = elegido
                slnserpro, confianza = elegido.codigo, "BAJA"
                aviso = AVISO_COMPLETADO.format(porque=por_que)
            if cruce.linea is not None and es_suministro(cruce.linea):
                otra = _variante_con_cupo(o, cruce.linea, lineas, objetado)
                if otra is not None:
                    cambio = MOTIVO_SIN_CUPO.format(codigo=cruce.linea.codigo, otro=otra.codigo)
                    motivo = "; ".join(m for m in (motivo, cambio) if m)
                    aviso = "; ".join(a for a in (aviso, AVISO_OTRA_VARIANTE) if a)
                    otra.usos += 1
                    cruce.linea, slnserpro = otra, otra.codigo
            if cruce.linea is not None and _es_glucometria(cruce.linea):
                slnserpro = GLUCOMETRIA
                motivo = "; ".join(m for m in (motivo, MOTIVO_GLUCOMETRIA) if m)
            elif cruce.linea is not None and not es_suministro(cruce.linea):
                aviso = "; ".join(a for a in (aviso, AVISO_PROCEDIMIENTO_DGH) if a)
            if confianza != "ALTA" and not aviso:
                # Todo lo que no es seguro va a REVISAR, con su porqué.
                aviso = (
                    AVISO_SIN_NOMBRE.format(codigo=o["codigo_mundial"], desc=o["descripcion"])
                    if o["codigo_mundial"] in CODIGOS_GENERICOS and not o["nombre"]
                    else AVISO_MEDIA
                )
        es_servicio = bool(soat) or (cruce.linea is not None and not es_suministro(cruce.linea))
        codigo = codigo_de_glosa(o, es_servicio)
        if not slnserpro:
            aviso = "; ".join(a for a in (aviso, AVISO_SIN_FACTURA) if a)
        if not codigo and o["codigo"]:
            # Está en la tabla, pero Yesid la decidió para otro servicio.
            sin_codigo_aca[o["causal"]] += 1
            texto_aviso = AVISO_SIN_CODIGO_ACA.format(
                causal=o["causal"], para=SOLO_PARA.get(o["causal"], "otro servicio")
            )
            aviso = "; ".join(a for a in (aviso, texto_aviso) if a)
        elif not codigo:
            aviso = "; ".join(a for a in (aviso, AVISO_SIN_CODIGO.format(causal=o["causal"])) if a)
        elif o["causal"] in CAUSALES_DUDOSAS:
            aviso = "; ".join(
                a for a in (aviso, AVISO_DUDOSA.format(causal=o["causal"], codigo=codigo)) if a
            )
        elif codigo != o["codigo"] and o["causal"] not in CAUSALES_CONFIRMADAS:
            aviso = "; ".join(
                a
                for a in (
                    aviso,
                    AVISO_OTRO_SERVICIO.format(
                        causal=o["causal"], tabla=o["codigo"], codigo=codigo
                    ),
                )
                if a
            )
        # La etiqueta del CRDOBSERV: el ítem que nombra MUNDIAL si su código
        # es genérico (00010 «INSUMOS MEDICOS»); si no, su descripción.
        etiqueta = (
            o["nombre"] or o["descripcion"]
            if o["codigo_mundial"] in CODIGOS_GENERICOS
            else o["descripcion"] or o["nombre"]
        )
        objetado[(o["cxc"], str(slnserpro))] += int(o["valor"] or 0)
        filas.append(
            {
                "CDCONSEC": str(consec[o["cxc"]]),
                "CDFECDOC": fecha,
                "CRNCXC": o["cxc"],
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": codigo or None,
                "SLNSERPRO": slnserpro or None,
                "IDRIPS": None,
                "CTNCENCOS": None,  # siempre vacía (DGH-04)
                "CROVALOBJ": o["valor"],
                "CRDOBSERV": construir_crdobserv(
                    codigo,
                    etiqueta,
                    f"MUNDIAL {o['causal']} {o['detalle']}".strip(),
                    o["valor"],
                ),
                "CROTIPOBJ": None,  # por factura, al final
            }
        )
        if trazas is not None:
            tz = traza(
                factura=o["cxc"],
                codigo_objecion=codigo,
                valor=o["valor"],
                cod_entidad=f"{o['codigo_mundial']} (causal {o['causal']})",
                desc_entidad=nombre or o["descripcion"],
                unitario_entidad=round(o["reclamado"] / o["cantidad"])
                if o["cantidad"]
                else o["reclamado"],
                observacion=o["texto"],
                cruce=cruce,
            )
            tz["cod_dgh"] = slnserpro
            if soat and cruce.linea is not None:
                tz["servicio_dgh"] = (
                    f"SOAT {soat}; en el DGH: {cruce.linea.codigo} {cruce.linea.descripcion}"
                )
            elif soat:
                tz["servicio_dgh"] = f"SOAT {soat} {nombre_soat().get(soat, '')}".strip()
            tz["confianza"], tz["motivos"], tz["aviso"] = confianza, motivo, aviso
            trazas.append(tz)
    # CROTIPOBJ por factura, con los códigos que de verdad quedaron (DGH-05).
    por_factura: dict[str, set[str]] = defaultdict(set)
    for f in filas:
        if f["CRNCONOBJ"]:
            por_factura[f["CRNCXC"]].add(f["CRNCONOBJ"])
    for f in filas:
        f["CROTIPOBJ"] = crotipobj_factura(por_factura[f["CRNCXC"]])
    if sin_codigo_aca and avisos is not None:
        avisos.extend(
            f"{n} renglón(es) de la causal {causal} salen sin código de glosa: Yesid la "
            f"decidió para {SOLO_PARA.get(causal, 'otro servicio')}, y aquí MUNDIAL la usa en "
            "otro servicio. DGH los rechaza así: falta que Yesid diga el código (van a REVISAR)."
            for causal, n in sorted(sin_codigo_aca.items())
        )
    if por_el_valor and avisos is not None:
        avisos.append(
            f"{por_el_valor} renglón(es) se ubicaron por el valor en el export del DGH: el "
            "medicamento o insumo de la factura que vale lo que MUNDIAL dice que se cobró "
            "(sobre todo los «00000 MEDICAMENTO» y «00010 INSUMOS MEDICOS», que no dicen "
            "cuál es). Lo que no quedó seguro está en REVISAR."
        )
    return filas


def lineas_para_verificar(
    reclamos: list[dict], servicios_dgh: dict[str, list[LineaDgh]]
) -> dict[str, list[LineaDgh]]:
    """El export del DGH más los códigos SOAT de cada factura, con lo que
    MUNDIAL dice que se cobró por ellos: un código SOAT no está en el export,
    pero no es inventado (lo nombra MUNDIAL). No cambia `servicios_dgh`."""
    salida = {cxc: list(lineas) for cxc, lineas in servicios_dgh.items()}
    cobrado: dict[tuple[str, str], int] = defaultdict(int)
    for r in reclamos:
        for x in r["renglones"]:
            soat, _ = codigo_soat(
                {**x, "codigo_mundial": x["codigo"]}, servicios_dgh.get(r["factura"])
            )
            # La glucometría no es un SOAT: su 903883 ya está en el export
            # (903883H), con su valor, y la mide `avisos_de_valor`.
            if soat and soat != GLUCOMETRIA:
                cobrado[(r["factura"], soat)] += x["reclamado"]
    for (cxc, soat), valor in cobrado.items():
        salida.setdefault(cxc, []).append(
            LineaDgh(
                soat, f"SOAT {soat} {nombre_soat().get(soat, '')}", "", "", "", "", "", 1, valor
            )
        )
    return salida


def topes_del_lote(
    filas: list[dict], reclamos: list[dict], servicios_dgh: dict[str, list[LineaDgh]]
) -> list[str]:
    """Lo objetado por código nunca pasa lo que MUNDIAL dice que se cobró por él
    (DGH-09). Los SOAT, contra lo cobrado en toda la reclamación por ese
    código; los del DGH no se pueden medir así y los mide `avisos_de_valor`."""
    cobrado: dict[tuple[str, str], int] = defaultdict(int)
    for r in reclamos:
        for x in r["renglones"]:
            soat, _ = codigo_soat(
                {**x, "codigo_mundial": x["codigo"]}, servicios_dgh.get(r["factura"])
            )
            # La glucometría no se mide como un SOAT: también le llegan los
            # «OTROS CONCEPTOS» que valen lo mismo, y su tope es el del export.
            if soat and soat != GLUCOMETRIA:
                cobrado[(r["factura"], soat)] += x["reclamado"]
    objetado: dict[tuple[str, str], int] = defaultdict(int)
    for f in filas:
        objetado[(f["CRNCXC"], str(f["SLNSERPRO"]))] += int(f["CROVALOBJ"] or 0)
    return [
        f"{cxc}: el SOAT {cod} lleva {a_texto(v)} objetado y MUNDIAL dice que se cobraron "
        f"{a_texto(cobrado[(cxc, cod)])}: DGH lo rechaza así."
        for (cxc, cod), v in objetado.items()
        if (cxc, cod) in cobrado and v > cobrado[(cxc, cod)]
    ]


def avisos_del_lote(
    objeciones: list[dict], reclamos: list[dict], servicios_dgh: dict[str, list[LineaDgh]]
) -> list[str]:
    """Lo que el auditor tiene que ver antes de subir."""
    avisos: list[str] = []
    sin_codigo = sorted({o["causal"] or "(sin causal)" for o in objeciones if not o["codigo"]})
    if sin_codigo:
        avisos.append(
            f"Causales de MUNDIAL sin código de glosa en la tabla: {', '.join(sin_codigo)}. Esos "
            "renglones salen sin CRNCONOBJ y DGH los rechaza: falta que Yesid diga el código."
        )
    con_soat = [
        o
        for o in objeciones
        if codigo_soat(o, servicios_dgh.get(o["cxc"]))[0] not in ("", GLUCOMETRIA)
    ]
    if con_soat:
        avisos.append(
            f"{len(con_soat)} renglón(es), por {a_texto(sum(o['valor'] for o in con_soat))}, van "
            "con el código SOAT que nombra MUNDIAL, como en AXA (P-80). DGH lo aceptó así en el "
            "primer cargue de MUNDIAL (lote del 26-11, 02-12-2026: 96 renglones). El verificador "
            "de OBJECIONES los marca en ROJO porque el export trae el CUPS: es lo normal."
        )
    dudosas = sorted({o["causal"] for o in objeciones if o["causal"] in CAUSALES_DUDOSAS})
    if dudosas:
        avisos.append(
            "Códigos de glosa sin equivalente claro en la Res. 2284 (en REVISAR): "
            + ", ".join(f"{c} → {CODIGO_DE_CAUSAL[c]}" for c in dudosas)
            + "."
        )
    por_confirmar = sorted(
        {
            o["causal"]
            for o in objeciones
            if o["causal"] in CODIGO_DE_CAUSAL and o["causal"] not in CAUSALES_CONFIRMADAS
        }
    )
    if por_confirmar:
        avisos.append(
            f"Los códigos de glosa de las causales {', '.join(por_confirmar)} salen de la tabla "
            "de la Res. 3047 a la 2284 que propuso Claude el 28-10-2026 (P-124): falta que "
            "Yesid la confirme."
        )
    for r in reclamos:
        lineas = servicios_dgh.get(r["factura"])
        if lineas is None:
            avisos.append(
                f"{r['factura']} (siniestro {r['siniestro']}) no está en el export del DGH: sus "
                "renglones no tienen de dónde sacar el servicio."
            )
            continue
        anular = [x for x in lineas if str(x.codigo).upper() == "MED"]
        if anular:
            avisos.append(
                f"{r['factura']}: DGH tiene {len(anular)} medicamento(s) e insumo(s), por "
                f"{a_texto(sum(x.valor for x in anular))}, con el código MED «{anular[0].descripcion}». "
                "Van con ese código, que es el que tiene la factura: confirmar en DGH que no "
                "estén anulados."
            )
    return avisos


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (use AAAA-MM-DD, p. ej. 2026-10-28)", texto)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--pdf", type=Path, nargs="+", required=True, help="Liquidación(es) de MUNDIAL en PDF"
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        required=True,
        help="Export de servicios facturados del DGH de esas facturas",
    )
    ap.add_argument("--salida", type=Path, required=True, help="OBJECIONES_….xlsx que se sube")
    ap.add_argument(
        "--reporte-cruce", type=Path, default=None, help="CRUCE_….xlsx, con la hoja REVISAR"
    )
    ap.add_argument("--fecha", default=None, help="Fecha del cargue (AAAA-MM-DD)")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    for ruta in [*args.pdf, args.servicios_dgh]:
        if not ruta.is_file():
            logger.error("No existe el archivo: %s", ruta)
            return 1

    avisos: list[str] = []
    ratificadas: list[dict] = []
    try:
        reclamos = leer_liquidaciones(args.pdf, avisos, ratificadas)
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1
    for r in reclamos:
        logger.info(
            "  %s (siniestro %s, %s): %d renglones, %s objetado — cuadra con el PDF.",
            r["factura"],
            r["siniestro"],
            r["liquidacion"] or r["archivo"],
            len(r["renglones"]),
            a_texto(r["t_objetado"]),
        )
    objeciones = objeciones_de(reclamos)
    if not objeciones:
        logger.error(
            "Las liquidaciones no traen glosas nuevas"
            + (" (solo ratificaciones)." if ratificadas else ".")
        )
        for aviso in avisos:
            logger.warning("  ⚠ %s", aviso)
        return 1

    trazas: list[dict] = []
    filas = construir_filas(objeciones, _parse_fecha(args.fecha), servicios_dgh, trazas, avisos)
    cuenta = {k: sum(1 for t in trazas if t["confianza"] == k) for k in ("ALTA", "MEDIA", "BAJA")}
    logger.info("    ALTA=%d  MEDIA=%d  BAJA=%d", cuenta["ALTA"], cuenta["MEDIA"], cuenta["BAJA"])
    vacias = sum(1 for f in filas if not f["SLNSERPRO"])
    logger.info(
        "  SLNSERPRO: %d de %d con código%s",
        len(filas) - vacias,
        len(filas),
        f"  ⚠ {vacias} EN BLANCO: DGH rechaza el archivo así" if vacias else " (ninguna vacía)",
    )
    revision = [
        {
            "factura": f["CRNCXC"],
            "slnserpro": f["SLNSERPRO"],
            "ctncencos": f["CTNCENCOS"],
            "crotipobj": f["CROTIPOBJ"],
            "codigo_glosa": f["CRNCONOBJ"],
            "valor": f["CROVALOBJ"],
        }
        for f in filas
    ]
    para_verificar = lineas_para_verificar(reclamos, servicios_dgh)
    verificar_reglas(revision, para_verificar, avisar=logger.info)
    avisos.extend(avisos_de_valor(revision, para_verificar))
    avisos.extend(topes_del_lote(filas, reclamos, servicios_dgh))
    avisos.extend(avisos_del_lote(objeciones, reclamos, servicios_dgh))
    for aviso in avisos:
        logger.warning("  ⚠ %s", aviso)

    escribir_objeciones(filas, args.salida)
    glosado = sum(r["t_objetado"] for r in reclamos)
    va = sum(int(f["CROVALOBJ"] or 0) for f in filas)
    logger.info("\nOBJECIONES: %d renglones → %s", len(filas), args.salida)
    if args.reporte_cruce is not None:
        fuera = trazas_de_ratificadas(ratificadas)
        escribir_reporte_cruce(trazas, args.reporte_cruce, entidad=ENTIDAD, fuera=fuera)
        revisar = len(fuera) + sum(
            1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE")
        )
        logger.info("Detalle del cruce: %s (%d en la hoja REVISAR).", args.reporte_cruce, revisar)
    logger.info(
        "  Facturas: %d  |  Objetado por MUNDIAL: %s  |  En el archivo: %s%s",
        len(reclamos),
        a_texto(glosado),
        a_texto(va),
        "  (cuadra)" if va == glosado else f"  NO CUADRA por {a_texto(glosado - va)}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
