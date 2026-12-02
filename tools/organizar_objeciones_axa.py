"""organizar_objeciones_axa.py — Glosas de AXA COLPATRIA (SOAT) → OBJECIONES (DGH).

Toma la glosa de **AXA COLPATRIA** (seguro SOAT) y la convierte al formato de
trabajo de 16 columnas (hoja `OBJECIONES`) que se importa en Dinámica
Gerencial, el mismo de FAMILIAR, MUTUAL, SANITAS y las demás entidades.

CÓMO VIENE EL ARCHIVO DE AXA (lote del 19-10-2026):

  Hoja GLOSA, un renglón por cada cosa que objeta AXA:
    No. factura                     → HUS0000554411
    Código proce. (SOAT)            → 39118, 21722, 777100… (tarifario SOAT)
    Descripción (PDF)               → sólo en algunos (PLACA DE RECONSTRUCCION…)
    Observaciones de AXA (texto…)   → el texto de la glosa, tal cual
    Cobrado / Liquidado             → lo que cobró el hospital y lo que paga AXA
    Tipo de objeción (clasificación de trabajo) → la causal, en palabras
    VALOR GLOSA                     → valor objetado
  Hoja DETALLE ITEMS (opcional): los medicamentos y materiales que AXA nombra
  dentro de un solo renglón de la hoja GLOSA (77705 medicamentos, 77702
  materiales), con el precio al que AXA dice que los reconoce.

CÓMO VIENE LA LIQUIDACIÓN EN PDF (lote del 25-11-2026):

  La «LIQUIDACIÓN DE RECLAMACIÓN SOAT», una por reclamación, con el No. de
  factura y una tabla con TODOS los servicios de la cuenta: Cant., Código
  (SOAT), Procedimiento, Observaciones, Cobrado, Objetado, Liquidado y
  Aceptado. Entran los renglones con Objetado, iguales a los de la hoja
  GLOSA y sin causal de trabajo: el código de glosa sale del texto de AXA. El
  DETALLE de un grupo (los materiales de osteosíntesis, «MAOS») trae cada ítem
  con el código del hospital. Si los renglones no suman al peso los totales
  del PDF, el bot se para (`leer_axa_pdf`).

LO QUE AXA NO MANDA, Y CÓMO SE RESUELVE:

1. **El código de glosa (TA, SO, CL…).** AXA escribe la causal en palabras.
   El código sale de la clasificación que aprobó Yesid el 19-10 y el 25-11-2026 (registro
   OT-05; las constantes de abajo). Una causal que no esté en esa lista no se
   inventa: el renglón sale sin código y el bot lo avisa.

2. **El código de SLNSERPRO.** El primer cargue (19-10-2026) lo dijo (P-80):
   la cuenta por cobrar de AXA tiene los PROCEDIMIENTOS por el código SOAT,
   como la del ADRES, y DGH rechazó todos los que llevaban el código del DGH
   (831207A, 879910…). Un procedimiento va con el código SOAT que nombra AXA
   (14330, 21722, 39140…), con lo que AXA dice que se cobró como tope; el
   reporte de cruce dice cuál es en el DGH. Los honorarios y la sala por
   grupo quirúrgico («Grupo 07»: 39118, 39105…) no son servicios aparte en la
   cuenta (los rechazó el segundo cargue): van con el código del procedimiento
   de su cirugía, el renglón de AXA con el mismo texto (14330), y el tope es
   toda la cirugía (`codigos_en_la_cuenta`). Los medicamentos, materiales y OPF
   van con el código del DGH, que sí pasó, menos los que DGH dijo que no
   están en la cuenta o que no se pueden escoger (`--errores`, con el archivo
   de errores del cargue anterior). Para ésos, el renglón se ubica así, de más
   firme a menos:
     a. **El código SOAT de AXA es el de un servicio del DGH**, según la
        homologación CUPS→SOAT del Ministerio (21722 = la tomografía en
        reconstrucción tridimensional, 879910), y el valor cobrado cuadra; o
        el motor común (`_cruce_dgh`) lo encuentra con certeza por el nombre y
        el valor.
     b. **Varios renglones de AXA con el mismo texto**, que no se resolvieron
        solos, suman exactamente un servicio del DGH: son los pedazos de ése
        (39118 + 39105 + 14330 = la CAPSULORRAFIA DE CADERA, $380.400; hoy eso
        sólo informa el reporte, porque los pedazos de una cirugía van con su
        SOAT). Un cruce exacto va antes que unos pedazos.
     c. Lo demás, con menos certeza (MEDIA o BAJA, siempre en `REVISAR`). Si
        varios servicios empatan, **no se adivina**: se completa con uno de
        ellos (regla 3, ninguna celda vacía) y se dice entre cuáles.
   El cupo de cada servicio se reparte en ese orden: primero lo seguro. Un
   renglón dudoso nunca le quita el cupo a uno seguro.

3. **Medicamentos y materiales: ítem por ítem** (lo escogió Yesid el
   19-10-2026, registro OT-06). Cada ítem que nombra AXA va a su renglón del
   DGH:
     - MVC (precio): lo facturado menos lo que AXA dice que reconoce por
       unidad × las unidades facturadas;
     - no pertinente, incluido en el procedimiento, o en los derechos de sala
       (Art. 49 del Decreto 2423): el valor completo del renglón.
   El ítem se busca por el nombre, nunca por el valor (AXA no lo da por
   ítem). Una medida distinta en la misma unidad (250 ML no es 100 ML), una
   marca SIN/CON opuesta o un nombre que sólo comparte la primera palabra
   genérica (ÁCIDO, AGUJA, SONDA…) es otro producto: no se carga y se dice
   qué se parece. Lo que AXA glosó de más de lo que dan los ítems se completa
   con medicamentos, materiales y OPF de la factura que tengan cupo, cada uno
   con el código aprobado de su clase (OT-06), en BAJA y a REVISAR.

REGLAS FIJAS DEL FORMATO (ver CLAUDE.md, valen para todas las entidades):
    CTNCENCOS  → siempre vacía
    CROTIPOBJ  → por factura: 0 = ADMINISTRATIVA, 1 = MEDICA, 2 = MIXTA
    SLNSERPRO  → el código del export del DGH de esa factura, o el SOAT que
                 nombra AXA en un procedimiento (P-80); nunca inventado y
                 ninguna celda vacía.
    CROVALOBJ  → nunca más de lo que vale el servicio en el DGH (DGH rechaza
                 «El VALOR OBJECION no puede ser mayor al valor del servicio»).
                 Una glosa que pasa el valor de un servicio se reparte entre
                 los servicios que le corresponden; lo que no cabe en ninguno
                 se lista como NO CUADRA (regla DGH-09).

4. **Lo que AXA paga por cada servicio** (P-82, tercer cargue del 19-10-2026).
   DGH no mide contra lo facturado sino contra la cuenta de AXA: la factura de
   la entidad en DGH (`--factura-dgh`, con VR ENT) dice qué códigos son de AXA
   y cuánto paga por cada uno; lo que no está ahí no se usa. DGH junta los
   renglones del mismo servicio con el mismo código de glosa y reparte la suma
   entre las líneas de ese servicio en la cuenta (la importación del cuarto
   archivo partió la tomografía de $2.217.000 en dos líneas de $1.108.500): el
   tope es todo el VR ENT del código. El valor del mensaje al grabar es sólo
   la última línea, donde cayó lo que sobraba (la ENOXAPARINA: $9.672). Si DGH
   rechaza algo que cabía en el VR ENT, ese código queda topado en lo que dijo
   (`--errores-al-grabar`). El MVC se mide con las unidades que se le cobraron
   a AXA.

Lo del código SOAT en los procedimientos, `--errores`, `--factura-dgh` y
`--errores-al-grabar` lo propuso Claude con los cargues del 19-10-2026; falta
que Yesid lo confirme (registro P-80 y P-82).

USO:
    py tools\\organizar_objeciones_axa.py ^
        --entrada       "D:\\...\\GLOSA_AXA.xlsx" ^   (o una o varias liquidaciones .pdf)
        --servicios-dgh "D:\\...\\SERVICIOS_FACTURADOS_DGH.xlsx" ^
        --salida        "D:\\...\\OBJECIONES_AXA_19102026.xlsx" ^
        --reporte-cruce "D:\\...\\CRUCE_AXA_19102026.xlsx" ^
        --fecha 2026-10-19

    Si DGH devolvió errores, se vuelve a armar el archivo COMPLETO (DGH-01) con
    el archivo de errores (el OBJECIONES con la columna MensajeValidacion):
        ... --errores "D:\\...\\errores_axa.xlsx"
    Si los devolvió al GRABAR (la hoja VALIDACIONIMPORTACION, «El VALOR OBJECION
    no puede ser mayor…»), con la factura de la entidad en DGH exportada a Excel
    y el par (errores al grabar, archivo que se subió):
        ... --factura-dgh "D:\\...\\HUS0000554411.xlsx" ^
            --errores-al-grabar "D:\\...\\errores_axa_1.xlsx" "D:\\...\\OBJECIONES_subido.xlsx"

INSTALACIÓN (una vez):  py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import functools
import gzip
import json
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    OMITIDO_SIN_FACTURA,
    OMITIDO_TOTAL,
    PRESENTACION_DESC,
    Cruce,
    LineaDgh,
    anotar_omitido,
    avisos_de_omitidos,
    avisos_de_valor,
    es_renglon_de_total,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    norm_desc,
    norm_header,
    palabras_desc,
    resolver_servicio,
    traza,
    verificar_reglas,
)
from _dinero import a_entero, a_numero, a_texto  # noqa: E402
from _topes_dgh import RE_TOPE_DGH as _RE_TOPE_DGH  # noqa: E402, F401
from _topes_dgh import leer_errores_al_grabar  # noqa: E402

logger = logging.getLogger("organizar_axa")

ENTIDAD = "AXA"


# ─── Formato de salida: layout de 16 columnas (hoja OBJECIONES) ──────────────

COLUMNAS_OBJECIONES: tuple[str, ...] = (
    "CDCONSEC",
    "CDFECDOC",
    "CRNCXC",
    "CROFECOBJ",
    "CROREFERE",
    "CROOBSERV",
    "CROCLAOBJ",
    "CRNCLAOBJ",
    "GENUSUARIO4",
    "CRNCONOBJ",
    "SLNSERPRO",
    "IDRIPS",
    "CTNCENCOS",
    "CROVALOBJ",
    "CRDOBSERV",
    "CROTIPOBJ",
)

FORMATOS: dict[str, str] = {
    "CDCONSEC": "@",
    "CDFECDOC": "mm-dd-yy",
    "CRNCXC": "@",
    "CROFECOBJ": "mm-dd-yy",
    "CROREFERE": "@",
    "CROOBSERV": "@",
    "CROCLAOBJ": "General",
    "CRNCLAOBJ": "@",
    "GENUSUARIO4": "@",
    "CRNCONOBJ": "@",
    "SLNSERPRO": "@",
    "IDRIPS": "@",
    "CTNCENCOS": "@",
    "CROVALOBJ": '_-* #,##0_-;\\-* #,##0_-;_-* "-"_-;_-@_-',
    "CRDOBSERV": "@",
    "CROTIPOBJ": "0",
}

CROCLAOBJ_CONST = 0
GENUSUARIO4_CONST = "999"
GRUPO_CLINICO = "CL"


# ─── Los códigos de glosa que aprobó Yesid (19-10 y 25-11-2026, OT-05) ──────
#
# AXA no manda el código del Manual Único: escribe la causal en palabras. Esta
# es la clasificación que se le propuso y que aprobó, por causal. Una causal
# que no está acá NO se inventa: el renglón sale sin código y se avisa.

PERTINENCIA_CIRUGIA = "CL5801"  # cirugía no pertinente (neurolisis, reconstrucción vascular)
PERTINENCIA_APOYO_DX = "CL0801"  # TAC 3D, RX adicionales, laboratorios
PERTINENCIA_URGENCIAS = "CL5301"  # consulta de urgencias que no era urgencia
INCLUIDO_EN_CIRUGIA = "FA5802"  # capsulorrafia incluida en la cirugía principal
INCLUIDO_EN_HONORARIOS = "FA0202"  # interconsultas incluidas en honorarios (Art. 75)
TARIFA_DISPOSITIVO = "TA0601"  # sobrecosto de OPF y MVC de materiales
TARIFA_MEDICAMENTO = "TA0701"  # MVC de medicamentos
PERTINENCIA_MEDICAMENTO = "CL0701"  # medicamento no pertinente (paracetamol)
MEDICAMENTO_INCLUIDO = "FA0705"  # medicamento incluido en el procedimiento (bupivacaína)
PERTINENCIA_DISPOSITIVO = "CL0601"  # dispositivo no pertinente (prótesis vascular)
INCLUIDO_EN_SALA = "FA0502"  # incluido en los derechos de sala (Art. 49 Dec. 2423)
# Las dos que agregó Yesid el 25-11-2026, con la liquidación en PDF:
INTERCONSULTA_QUE_DERIVO = "FA0206"  # interconsulta que originó el procedimiento
TARIFA_CONSULTA = "TA0201"  # consulta con diferencia de tarifa (MVC), como en MUNDIAL
# Las que escogió Yesid el 28-11-2026, con la Liquidacion_23274873.pdf. El
# apoyo terapéutico son las terapias y la sangre.
PERTINENCIA_APOYO_TERAPEUTICO = "CL5701"  # terapia en simultáneo con otra; sangre no pertinente
TARIFA_APOYO_TERAPEUTICO = "TA5701"  # MVC de la aplicación de glóbulos rojos
SOPORTE_APOYO_DX = "SO0801"  # laboratorio sin el soporte de que se hizo (el Coombs sin el RAI)

# Grupos de AXA para los renglones que juntan varios ítems.
GRUPO_MEDICAMENTOS = "MEDICAMENTOS"
GRUPO_MATERIALES = "MATERIALES"
CODIGOS_GRUPO = {"77705": GRUPO_MEDICAMENTOS, "77702": GRUPO_MATERIALES}

# Causas de un ítem, leídas de lo que AXA objeta.
CAUSA_MVC = "MVC"
CAUSA_SALA = "SALA"
CAUSA_INCLUIDO = "INCLUIDO"
CAUSA_PERTINENCIA = "PERTINENCIA"

CODIGO_DEL_ITEM: dict[tuple[str, str], str] = {
    (GRUPO_MEDICAMENTOS, CAUSA_MVC): TARIFA_MEDICAMENTO,
    (GRUPO_MEDICAMENTOS, CAUSA_PERTINENCIA): PERTINENCIA_MEDICAMENTO,
    (GRUPO_MEDICAMENTOS, CAUSA_INCLUIDO): MEDICAMENTO_INCLUIDO,
    (GRUPO_MATERIALES, CAUSA_MVC): TARIFA_DISPOSITIVO,
    (GRUPO_MATERIALES, CAUSA_PERTINENCIA): PERTINENCIA_DISPOSITIVO,
    (GRUPO_MATERIALES, CAUSA_SALA): INCLUIDO_EN_SALA,
}

# Qué se objeta, en palabras enteras. «ANGIOTAC» aparece en el texto de la
# reconstrucción vascular y no la vuelve una glosa de imágenes; «IMÁGENES
# DIAGNÓSTICAS» aparece en el de la neurolisis como lo que faltó, y tampoco.
_APOYO_DX = re.compile(
    r"(?<!ANGIO )\b(TAC|RX|RADIOGRAF\w*|TOMOGRAF\w*|LABORATORIO\w*|ECOGRAF\w*|RESONANCIA\w*)\b"
)
_CIRUGIA = re.compile(
    r"\b(NEUROLISIS|RECONSTRUCCION\w*|ANASTOMOSIS|CIRUGI\w*|QUIRURGIC\w*"
    r"|CAPSULORRAFIA|OSTEOSINTESIS|REDUCCION\s+ABIERTA)\b"
)
# Lo que nombra «cirugía» o «procedimiento» sin ser la cirugía: los derechos de
# sala, el ayudante, los honorarios, la terapia, la curación. CL5801 se aprobó
# sólo para la cirugía no pertinente (revisión del 19-10-2026).
_NO_ES_LA_CIRUGIA = re.compile(
    r"\b(TERAPI\w*|ENFERMERI\w*|CURACION\w*|SALAS?|AYUDANT\w*|HONORARIO\w*)\b"
)
_URGENCIAS = re.compile(r"\bCONSULTA\s+DE\s+URGENCIAS?\b")
_ART_75 = re.compile(
    r"\bART(ICULO)?\s*75\b|\bINCLUID[OA]S?\s+EN\s+(LOS\s+)?HONORARIOS\b"
    r"|\bINCLUIDOS\s+EN\s+LAS\s+TARIFAS\s+DE\s+SERVICIOS\s+PROFESIONALES\b"
)
# «HACE PARTE INTEGRAL DE LA CIRUGÍA MAYOR» es lo mismo, dicho de otra manera
# (lote del 25-11-2026: la ligamentorrafia y la sutura, y AXA escribió
# «PROCEDIMIMIENTO»).
_INCLUIDO_EN_PRINCIPAL = re.compile(
    r"\bINCLUID[OA]S?\s+(EN|DENTRO\s+DEL?)\s+(EL\s+)?PROCEDIMIENTO\s+(QUIRURGICO\s+)?PRINCIPAL\b"
    r"|\bHACEN?\s+PARTE\s+INTEGRAL\s+DEL?\s+(LA\s+|EL\s+)?(CIRUGIA|PROCEDIM\w*)\s+(MAYOR|PRINCIPAL)\b"
)
_TARIFA = re.compile(r"\b(SOBRECOSTO|MVC|MAYOR\s+VALOR\s+COBRADO|TARIFA\w*)\b")
# «OSTEOSÍNTESIS» sola es la cirugía; el material va con MATERIAL u OPF.
_DISPOSITIVO = re.compile(
    r"\b(OPF|MATERIAL\w*|DISPOSITIVO\w*|INSUMO\w*|PLACA\w*|TORNILLO\w*|PROTESIS)\b"
)
# Una tarifa de honorarios, de derechos de sala o de estancia no es la de un
# dispositivo ni la de un medicamento: queda sin código (OT-05).
_OTRA_TARIFA = re.compile(r"\b(HONORARIO\w*|SALAS?|ESTANCIA\w*)\b")
_MEDICAMENTO = re.compile(r"\bMEDICAMENTO\w*\b")
_CONSULTA = re.compile(r"\b(INTER)?CONSULTA\w*\b")
# «SE TRATÓ DE UNA INTERCONSULTA, QUE DERIVÓ EN PROCEDIMIENTO» (FA0206).
_INTERCONSULTA_QUE_DERIVO = re.compile(
    r"\bINTERCONSULTA\w*\b.*\b(DERIV|ORIGIN)\w*\s+(EN\s+|A\s+)?(UN\s+|EL\s+|LA\s+)?"
    r"(PROCEDIM\w*|CIRUGIA|INTERVENCION)"
)
_PERTINENCIA = re.compile(r"\bPERTINEN\w*\b")
# La pertinencia dicha en el porqué, con otras palabras (lote del 25-11-2026):
# «…YA QUE NO SON PERTINENTES», «TODA VEZ QUE SE EVIDENCIA EN EL EXAMEN
# FÍSICO… SIN DÉFICIT», «NO SE CUMPLEN CRITERIOS DE COSTO EFICIENCIA Y
# RACIONALIDAD». Si el porqué es que falta un soporte, es otra causal.
_SIN_JUSTIFICACION = re.compile(
    r"\b(PERTINEN\w*|JUSTIFI\w*|CRITERIOS|RACIONALIDAD|COSTO\s+EFICIEN\w*|EXAMEN\s+FISICO"
    r"|SIN\s+INDICACION\s+CLINICA)\b"
)
_FALTA_SOPORTE = re.compile(
    r"\b(SIN|FALTA\s+DE|NO\s+SE\s+(APORTA|ANEXA|ADJUNTA|ENCUENTRA)N?)\s+(EL\s+|LA\s+|LOS\s+|LAS\s+)?"
    r"(SOPORTE|LECTURA|RESULTADO|INFORME|REPORTE)\w*"
)
# Hasta dónde llega «lo que se objeta» en el texto de AXA: lo que sigue es la
# justificación («…NEUROLISIS, YA QUE NO SE APORTAN IMÁGENES DIAGNÓSTICAS»).
_FIN_DEL_OBJETO = re.compile(
    r"\s(YA\s+QUE|DADO\s+QUE|PORQUE|PUES|POR\s+(FALTA|INSUFICIENCIA|NO)|SIN\s|AL\s+ESTAR)\b|[,.;:]"
)
# Lo del lote del 28-11-2026 (Liquidacion_23274873.pdf). AXA nombra por su
# código la cirugía que sí pagó: «NO SE RECONOCE COD 13766, HACE PARTE INTEGRAL
# DE 13581».
_PARTE_INTEGRAL_DE_OTRO = re.compile(r"\bHACEN?\s+PARTE\s+INTEGRAL\s+DEL?\s+(COD\w*\s+)?\d{4,6}\b")
# «HACE PARTE DE DERECHOS DE SALA PARA COLOCACION DE CATETER» (FA0502).
_EN_LA_SALA = re.compile(
    r"\b(HACEN?\s+PARTE|INCLUID[OA]S?)\s+(DE|EN)\s+(LOS\s+)?DERECHOS\s+DE\s+SALA\b"
)
# «SIN HALLAZGOS EN RAI QUE SOPORTE SU REALIZACION» (SO0801).
_SOPORTE_DE_LA_REALIZACION = re.compile(r"\bSOPORTEN?\s+(DE\s+)?SU\s+REALIZACION\b")
# «NO SE RECONOCE EN SIMULTANEO CON TERAPIAS FISICAS» (CL5701).
_SIMULTANEO = re.compile(r"\bSIMULTANE\w*\b")
_TERAPIA = re.compile(r"\bTERAPI\w*\b")
_SANGRE = re.compile(
    r"\b(GLOBULOS\s+ROJOS|SANGRE|PLAQUETAS?|PLASMA|CRIO\s*PRECIPITADOS?|HEMOCOMPONENTES?)\b"
)

# Qué es el renglón, por el capítulo del manual SOAT de su código
# (app/data/soat_uvb_2026.json.gz): 19 laboratorio clínico, 20 patología, 21
# imágenes, 22 medicina nuclear, 31 ecografía y doppler, y 32 genética son apoyo
# diagnóstico; el 30 es el banco de sangre. El 29 no se toma por el código: junta
# las terapias con la electromiografía. Los códigos por debajo del 19000 son las
# cirugías: el manual no les da tarifa propia (se pagan por grupo quirúrgico).
APOYO_DX = "APOYO_DX"
TERAPIA = "TERAPIA"
SANGRE = "SANGRE"
_CAPITULOS_APOYO_DX = frozenset({"19", "20", "21", "22", "31", "32"})
_CAPITULO_SANGRE = "30"


def _grande(texto: object) -> str:
    """MAYÚSCULAS sin tildes, con la puntuación cambiada por espacios."""
    return norm_desc(texto)


def _objeto(texto: object) -> str:
    """La primera parte del texto de AXA: QUÉ objeta, sin el porqué."""
    t = norm_header(texto)
    m = _FIN_DEL_OBJETO.search(t)
    return _grande(t[: m.start()] if m else t)


def _primera_clausula(texto: object) -> str:
    """El texto de AXA hasta la primera coma o punto («SE GLOSA POR NO
    PERTINENCIA EL COBRO DE CAPSULORRAFIA»): ahí nombra lo que cobra."""
    return _grande(re.split(r"[,.;:]", norm_header(texto), maxsplit=1)[0])


_RE_CODIGO_GLOSA = re.compile(r"^([A-Z]{2})\s*(\d{2})\s*(\d{2})\b")


def codigo_limpio(valor: object) -> str:
    """«CL08 01 PERTINENCIA…» → «CL0801». Lo que no tiene esa forma → «»."""
    m = _RE_CODIGO_GLOSA.match(norm_header(valor))
    return f"{m.group(1)}{m.group(2)}{m.group(3)}" if m else ""


def clase_del_renglon(o: dict) -> str:
    """APOYO_DX, TERAPIA, SANGRE o «»: qué es el renglón de AXA, por el capítulo
    del manual SOAT de su código o, si no, por su nombre."""
    soat = str(o.get("soat") or "").strip()
    capitulo = soat[:2] if len(soat) == 5 and soat.isdigit() else ""
    if capitulo == _CAPITULO_SANGRE:
        return SANGRE
    if capitulo in _CAPITULOS_APOYO_DX:
        return APOYO_DX
    nombre = _grande(f"{o.get('descripcion') or ''} {nombre_soat().get(soat, '')}")
    if _TERAPIA.search(nombre):
        return TERAPIA
    if _SANGRE.search(nombre):
        return SANGRE
    return ""


def es_procedimiento_quirurgico(soat: object) -> bool:
    """¿El código SOAT es el de una cirugía (del 1000 al 18999)?"""
    s = str(soat or "").strip()
    return s.isdigit() and 1000 <= int(s) < 19000


def _es_de_la_cirugia(o: dict) -> bool:
    """¿El renglón es la cirugía, o una de sus tarifas por grupo (los honorarios,
    la sala, los materiales)?"""
    soat = o.get("soat")
    return (
        es_procedimiento_quirurgico(soat)
        or es_tarifa_por_grupo(soat)
        or bool(_CIRUGIA.search(_grande(o.get("descripcion"))))
    )


def _habla_del_renglon(o: dict, texto: str) -> bool:
    """¿AXA nombra el renglón por su código («NO SE RECONOCE COD 19911, 19332,
    19169…»)? Entonces lo que se objeta es ese servicio, y lo que es lo dice el
    manual SOAT aunque el texto no diga «laboratorio». Si el texto nombra otra
    cosa («SE OBJETA ESTANCIA…»), el renglón no cuenta."""
    codigos = {str(o.get(k) or "").strip() for k in ("soat", "soat_axa")} - {""}
    return any(re.search(rf"\b{re.escape(c)}\b", texto) for c in codigos)


def _causa_de_la_pertinencia(
    objeto: str, o: dict | None = None, texto: str = ""
) -> tuple[str, str]:
    if _URGENCIAS.search(objeto):
        return PERTINENCIA_URGENCIAS, "consulta de urgencias no pertinente"
    if _APOYO_DX.search(objeto):
        return PERTINENCIA_APOYO_DX, "apoyo diagnóstico no pertinente"
    if _CIRUGIA.search(objeto) and not _NO_ES_LA_CIRUGIA.search(objeto):
        return PERTINENCIA_CIRUGIA, "procedimiento quirúrgico no pertinente"
    # El texto no dice qué es, pero nombra el renglón por su código (lote del
    # 28-11-2026: cuatro laboratorios «SIN INDICACION CLINICA RELACIONADA CON EL
    # AT» y la unidad de glóbulos rojos «NO PERTINENTE»).
    if o is not None and _habla_del_renglon(o, texto):
        clase = clase_del_renglon(o)
        if clase == APOYO_DX:
            return PERTINENCIA_APOYO_DX, "apoyo diagnóstico no pertinente"
        if clase in (TERAPIA, SANGRE):
            return PERTINENCIA_APOYO_TERAPEUTICO, "apoyo terapéutico no pertinente"
    return "", ""


def codigo_de_glosa(o: dict) -> tuple[str, str]:
    """(código, por qué) para un renglón de la hoja GLOSA que no se parte en ítems.

    Manda la causal de trabajo («Tipo de objeción»); si viene vacía, lo que
    AXA dice que objeta (la primera parte de su texto, sin el porqué). Sólo da
    los códigos que aprobó Yesid (19-10 y 25-11-2026), cada uno para su causal: si la
    causal es otra (una estancia, un traslado, una tarifa de honorarios),
    devuelve («», «») y el bot avisa. El orden importa: la capsulorrafia dice
    «NO PERTINENCIA» y también «INCLUIDOS DENTRO DEL PROCEDIMIENTO QUIRÚRGICO
    PRINCIPAL», y es lo segundo.
    """
    if o.get("codigo"):
        return o["codigo"], "el código que trae el archivo"
    grupo = CODIGOS_GRUPO.get(str(o.get("soat") or "").strip(), "")
    if grupo:
        # Un medicamento o un material solo en su renglón: va con su ítem.
        causa = causa_del_item(
            {"que": o.get("tipo"), "referencia": "", "texto": o.get("observacion")}
        )
        codigo = CODIGO_DEL_ITEM.get((grupo, causa), "")
        return (codigo, f"{grupo.lower()}, {causa.lower()}") if codigo else ("", "")
    # La causal de trabajo, si viene, manda sola: el texto de AXA puede decir
    # «incluida en el procedimiento principal» de un TAC que es de pertinencia
    # (revisión del 19-10-2026).
    completo = _grande(o.get("tipo")) or _grande(o.get("observacion"))
    if _INTERCONSULTA_QUE_DERIVO.search(completo):
        return INTERCONSULTA_QUE_DERIVO, "interconsulta que originó el procedimiento"
    if _ART_75.search(completo):
        return INCLUIDO_EN_HONORARIOS, "incluido en los honorarios (Art. 75)"
    if _INCLUIDO_EN_PRINCIPAL.search(completo):
        return INCLUIDO_EN_CIRUGIA, "incluido en el procedimiento principal"
    # Lo del lote del 28-11-2026: la cirugía que hace parte de otra que AXA nombra
    # por su código, y lo que va en los derechos de sala (Yesid: FA0502).
    if _PARTE_INTEGRAL_DE_OTRO.search(completo) and _es_de_la_cirugia(o):
        return INCLUIDO_EN_CIRUGIA, "incluido en el procedimiento principal"
    if _EN_LA_SALA.search(completo):
        return INCLUIDO_EN_SALA, "incluido en los derechos de sala"
    clase = clase_del_renglon(o) if _habla_del_renglon(o, completo) else ""
    if clase == APOYO_DX and _SOPORTE_DE_LA_REALIZACION.search(completo):
        # Yesid, 28-11-2026: el Coombs «SIN HALLAZGOS EN RAI QUE SOPORTE SU
        # REALIZACION» es falta de soporte (SO0801), no pertinencia.
        return SOPORTE_APOYO_DX, "apoyo diagnóstico sin el soporte de su realización"
    if clase == TERAPIA and _SIMULTANEO.search(completo):
        # Yesid, 28-11-2026: la terapia ocupacional que AXA no reconoce «EN
        # SIMULTANEO CON TERAPIAS FISICAS» (CL5701).
        return PERTINENCIA_APOYO_TERAPEUTICO, "apoyo terapéutico no pertinente"
    objeto = _grande(o.get("tipo")) or _objeto(o.get("observacion"))
    if _PERTINENCIA.search(objeto):
        return _causa_de_la_pertinencia(objeto, o, completo)
    if _TARIFA.search(objeto):
        cosa = f"{objeto} {_grande(o.get('descripcion'))}"
        if _OTRA_TARIFA.search(cosa):
            return "", ""
        if _CONSULTA.search(cosa):
            # La consulta de urgencias que AXA reliquida porque no era urgencia
            # es pertinencia (CL5301); el MVC de la consulta, tarifa.
            if _SIN_JUSTIFICACION.search(completo):
                return _causa_de_la_pertinencia(cosa)
            return TARIFA_CONSULTA, "tarifa de consultas"
        if _MEDICAMENTO.search(cosa):
            return TARIFA_MEDICAMENTO, "tarifa de medicamentos"
        if _DISPOSITIVO.search(cosa):
            return TARIFA_DISPOSITIVO, "tarifa de dispositivos (OPF, materiales)"
        if clase_del_renglon(o) == SANGRE:
            # Yesid, 28-11-2026: el MVC de la aplicación de glóbulos rojos (TA5701).
            return TARIFA_APOYO_TERAPEUTICO, "tarifa del apoyo terapéutico (la sangre)"
        return "", ""
    # Sin causal de trabajo (el PDF no la trae), AXA dice QUÉ objeta y el porqué
    # clínico va después: «SE OBJETAN RX DE COMPARATIVAS YA QUE NO SON
    # PERTINENTES». Es la misma causal aprobada, y el código sale de lo que
    # objeta (el RX, el TAC).
    if (
        not _grande(o.get("tipo"))
        and _SIN_JUSTIFICACION.search(completo)
        and not _FALTA_SOPORTE.search(completo)
    ):
        return _causa_de_la_pertinencia(objeto, o, completo)
    return "", ""


_OTRA_CAUSAL = re.compile(r"\b(ESTANCIA\w*|PAQUETE\w*|NO\s+PBS|MIPRES|DUPLIC\w*)\b")


def causa_del_item(item: dict) -> str:
    """Qué objeta AXA de un ítem: MVC, derechos de sala, incluido o pertinencia.

    El orden importa: los ítems del Art. 49 dicen «NO ES PERTINENTE EL PAGO» y
    lo que los define es que van en los derechos de sala. «Incluido» sólo
    cuenta si es en el procedimiento («no está incluido en el escalonamiento»
    o «incluido en la estancia» no es eso, y «cobro adicional» solo tampoco).
    Si no se reconoce, «»: el ítem no se carga y va a REVISAR.
    """
    t = _grande(" ".join(str(item.get(k) or "") for k in ("que", "referencia", "texto")))
    if re.search(r"\bMVC\b|\bMAYOR\s+VALOR\s+COBRADO\b", t):
        return CAUSA_MVC
    if item.get("reconocido") is not None and re.search(r"\bA\s+PRECIO\s+DE\b", t):
        return CAUSA_MVC
    if re.search(r"\bART(ICULO)?\s*49\b|\bDERECHOS\s+DE\s+SALA\b", t):
        return CAUSA_SALA
    if re.search(
        r"\bINCLUID[OA]S?\s+(EN|DENTRO\s+DEL?)\s+(EL\s+)?(PROCEDIMIENTO|CIRUGIA|ACTO\s+QUIRURGICO)\b",
        t,
    ):
        return CAUSA_INCLUIDO
    # «No es pertinente el pago» es la frase de siempre de AXA: si el texto
    # nombra otra causal (la estancia, un paquete, un no PBS, una duplicidad),
    # es ésa, y no está en la lista aprobada (revisión del 19-10-2026).
    if _OTRA_CAUSAL.search(t):
        return ""
    if _PERTINENCIA.search(t):
        return CAUSA_PERTINENCIA
    return ""


def _grupo_de_texto(texto: object) -> str:
    t = _grande(texto)
    if t.startswith("MEDICAMENTO"):
        return GRUPO_MEDICAMENTOS
    if t.startswith("MATERIAL") or t.startswith("INSUMO") or t.startswith("DISPOSITIVO"):
        return GRUPO_MATERIALES
    return ""


def grupo_del_renglon(o: dict) -> str:
    """MEDICAMENTOS o MATERIALES si el renglón de AXA junta varios ítems.

    Por el código de grupo de AXA (77705, 77702) o, si el renglón trae ítems de
    la hoja DETALLE, por la columna «Grupo» de esos ítems. Nunca por una
    palabra suelta de la causal: «TAC 3D… (incluye medio de contraste e
    insumos)» no es un renglón de materiales.
    """
    grupo = CODIGOS_GRUPO.get(str(o.get("soat") or "").strip())
    if grupo:
        return grupo
    grupos = {_grupo_de_texto(i.get("grupo")) for i in o.get("items") or []} - {""}
    return grupos.pop() if len(grupos) == 1 else ""


def crotipobj_factura(codigos: set[str]) -> int:
    """0 = ADMINISTRATIVA, 1 = MEDICA (sólo CL), 2 = MIXTA.

    Por las dos primeras letras de cada código, como `verificar_reglas`.
    """
    grupos = {str(c)[:2].upper() for c in codigos if c}
    clinicas = GRUPO_CLINICO in grupos
    administrativas = any(g != GRUPO_CLINICO for g in grupos)
    if clinicas and administrativas:
        return 2
    if clinicas:
        return 1
    return 0


def construir_crdobserv(codigo: str, nombre: str, texto: str, valor: int) -> str:
    """CRDOBSERV = ``<código> <servicio>: <texto de AXA>$<valor>``.

    Si el texto de AXA termina en una cifra («…MINSALUD $ 90.000»), va un
    espacio antes del valor: «$ 90.000$566800» se leía como una sola cifra.
    """
    # «…AL VALOR DE LA REGIÓN AGREGAR:» (el nombre SOAT del PDF) no lleva dos
    # puntos dobles antes del texto.
    partes = [p for p in (_texto(nombre).rstrip(" :;,"), _texto(texto)) if p]
    cuerpo = ": ".join(partes)
    prefijo = f"{codigo} " if codigo else ""
    separa = " " if cuerpo[-1:].isdigit() else ""
    return f"{prefijo}{cuerpo}{separa}${valor}"


# ─── Los catálogos del Ministerio que ya están en el repositorio ─────────────

_DATOS = Path(__file__).resolve().parent.parent / "app" / "data"


@functools.lru_cache(maxsize=None)
def soat_a_cups(ruta: str | None = None) -> dict[str, frozenset[str]]:
    """{código SOAT: CUPS que le corresponden}, de la homologación oficial
    CUPS→SOAT (`app/data/cups_soat_homologacion.json.gz`), al revés."""
    archivo = Path(ruta) if ruta else _DATOS / "cups_soat_homologacion.json.gz"
    if not archivo.is_file():
        return {}
    with gzip.open(archivo, "rt", encoding="utf-8") as fh:
        datos = json.load(fh)
    inverso: dict[str, set[str]] = defaultdict(set)
    for cups, mapeos in (datos.get("cups_a_soat") or {}).items():
        for m in mapeos:
            soat = str(m.get("soat") or "").strip()
            if soat:
                inverso[soat].add(str(cups).strip())
    return {k: frozenset(v) for k, v in inverso.items()}


@functools.lru_cache(maxsize=None)
def nombre_soat(ruta: str | None = None) -> dict[str, str]:
    """{código SOAT: su nombre en el manual tarifario SOAT 2026}."""
    archivo = Path(ruta) if ruta else _DATOS / "soat_uvb_2026.json.gz"
    if not archivo.is_file():
        return {}
    with gzip.open(archivo, "rt", encoding="utf-8") as fh:
        datos = json.load(fh)
    return {
        str(k): str(v.get("descripcion") or "")
        for k, v in (datos.get("tarifas") or {}).items()
        if isinstance(v, dict)
    }


def va_con_codigo_soat(o: dict) -> bool:
    """¿El renglón de AXA va en SLNSERPRO con su propio código SOAT?

    Sí, si es un código del tarifario SOAT (está en el manual o en la
    homologación oficial): un procedimiento, una consulta, un laboratorio. La
    cuenta por cobrar de AXA los tiene por el SOAT, como la del ADRES (AD-01):
    el cargue del 19-10-2026 rechazó con «la cuenta por cobrar no tiene
    asociado el servicio» los 19 renglones que llevaban el código del DGH de un
    procedimiento (831207A, 042313, 879910…) y aceptó el del DGH en los
    medicamentos, materiales y OPF (P-80). No, si es uno de los códigos con que
    AXA junta suministros (77705, 77702, 777100), que no están en el
    tarifario: ésos van con el código del DGH.
    """
    soat = str(o.get("soat") or "").strip()
    if not soat or soat in CODIGOS_GRUPO:
        return False
    return soat in nombre_soat() or soat in soat_a_cups()


def es_tarifa_por_grupo(soat: object) -> bool:
    """¿El código SOAT es una tarifa por grupo quirúrgico (los honorarios del
    cirujano, del anestesiólogo o del ayudante, los derechos de sala)?

    El manual los llama «Grupo 07», «Grupo 13», «GRUPOS 10-11-12-13». El
    segundo cargue de AXA (19-10-2026, `errores_axaa.xlsx`) rechazó los 8 que
    se escribieron así (39118, 39105, 39106, 39119, 39304, 39215, 39124,
    39111) con «la cuenta por cobrar no tiene asociado el servicio», y aceptó
    el código del procedimiento de esas mismas cirugías (14330, 13881, 5160):
    en la cuenta, cada cirugía es UN servicio, y estas tarifas son partes de él.
    """
    return norm_header(nombre_soat().get(str(soat or "").strip(), "")).startswith("GRUPO")


@functools.lru_cache(maxsize=None)
def _cups_a_soat() -> dict[str, frozenset[str]]:
    """{CUPS: códigos SOAT}, la homologación oficial al derecho."""
    salida: dict[str, set[str]] = defaultdict(set)
    for soat, cups in soat_a_cups().items():
        for c in cups:
            salida[c].add(soat)
    return {k: frozenset(v) for k, v in salida.items()}


def codigos_en_la_cuenta(
    suyas: list[dict],
    lineas_dgh: list[LineaDgh],
    fuera: set[str] | None = None,
    en_la_cuenta: set[str] | None = None,
) -> dict[int, tuple[str, str, bool]]:
    """{id(renglón): (código SOAT que tiene la cuenta, por qué, ¿seguro?)} de
    los procedimientos de UNA factura (P-80).

    Un procedimiento va con su propio código SOAT. Si ése es una tarifa por
    grupo quirúrgico (`es_tarifa_por_grupo`), DGH ya lo rechazó en esta cuenta
    (`fuera`) o no está en la factura de la entidad (`en_la_cuenta`), va con el
    código del procedimiento de SU cirugía: el renglón de
    AXA con el mismo texto cuyo código sí sirve (los pedazos de la
    capsulorrafia, 39118 y 39105, van con el 14330). Si AXA no lo nombra, con
    el que la homologación oficial le da al servicio del DGH que suman los
    pedazos, como no seguro. Si tampoco, «»: no se sabe qué código tiene la
    cuenta y el renglón no va en el archivo.
    """
    fuera = fuera or set()
    propios = [o for o in suyas if va_con_codigo_soat(o) and not grupo_del_renglon(o)]

    def sirve(soat: str) -> bool:
        if en_la_cuenta is not None and soat not in en_la_cuenta:
            return False
        return soat not in fuera and not es_tarifa_por_grupo(soat)

    por_texto: dict[str, set[str]] = defaultdict(set)
    for o in propios:
        if sirve(o["soat"]):
            por_texto[norm_desc(o["observacion"])].add(o["soat"])
    pedazos = _pedazos_de_cirugia(propios, servicios_de_la_factura(lineas_dgh), set())
    salida: dict[int, tuple[str, str, bool]] = {}
    for o in propios:
        if sirve(o["soat"]):
            salida[id(o)] = (o["soat"], "", True)
            continue
        if es_tarifa_por_grupo(o["soat"]):
            porque = "una tarifa por grupo quirúrgico (honorarios o sala)"
        elif o["soat"] in fuera:
            porque = "un código que DGH ya rechazó en esta cuenta"
        else:
            porque = "un código que no está en la factura de la entidad en DGH"
        mismos = por_texto.get(norm_desc(o["observacion"]), set())
        if len(mismos) == 1:
            destino = next(iter(mismos))
            salida[id(o)] = (
                destino,
                MOTIVO_EN_LA_CIRUGIA.format(soat=o["soat"], porque=porque, destino=destino),
                True,
            )
            continue
        if id(o) in pedazos:
            s = pedazos[id(o)][0]
            hom = {x for c in s.cups() for x in _cups_a_soat().get(c, ()) if sirve(x)}
            if len(hom) == 1:
                destino = hom.pop()
                salida[id(o)] = (
                    destino,
                    MOTIVO_POR_HOMOLOGACION.format(
                        soat=o["soat"], porque=porque, dgh=s.codigo, destino=destino
                    ),
                    False,
                )
                continue
        salida[id(o)] = ("", porque, False)
    return salida


# Lo que DGH contesta cuando el código no está en la cuenta por cobrar, o está
# pero no se puede escoger (DGH-14). Ese código no se vuelve a usar en ESA factura.
_NO_SIRVE_EN_LA_CUENTA = re.compile(
    r"no\s+tiene\s+asociado\s+el\s+servicio|no\s+se\s+encontraron\s+servicios\s+seleccionables",
    re.IGNORECASE,
)


def leer_rechazados(rutas: list[Path]) -> dict[str, set[str]]:
    """{factura: códigos que DGH no deja usar}, de los archivos de errores.

    El archivo de errores es el que se subió con una columna más,
    `MensajeValidacion`. Sólo cuentan los dos mensajes que dicen que el código
    no sirve en esa cuenta por cobrar; uno de valor («El VALOR OBJECION no puede
    ser mayor…») no saca el código.
    """
    from openpyxl import load_workbook

    rechazados: dict[str, set[str]] = defaultdict(set)
    for ruta in rutas:
        wb = load_workbook(str(ruta), read_only=True, data_only=True)
        try:
            filas = wb.worksheets[0].iter_rows(values_only=True)
            cabecera = [norm_header(c) for c in (next(filas, ()) or ())]
            try:
                i_fac = cabecera.index("CRNCXC")
                i_ser = cabecera.index("SLNSERPRO")
                i_msg = cabecera.index("MENSAJEVALIDACION")
            except ValueError:
                raise ValueError(
                    f"{ruta.name} no parece un archivo de errores de DGH: le faltan las "
                    "columnas CRNCXC, SLNSERPRO o MensajeValidacion."
                ) from None
            for f in filas:
                if not f or len(f) <= max(i_fac, i_ser, i_msg) or not f[i_fac]:
                    continue
                servicio = _codigo_de_celda(f[i_ser])
                if servicio and _NO_SIRVE_EN_LA_CUENTA.search(str(f[i_msg] or "")):
                    rechazados[factura_larga(_texto(f[i_fac]))].add(servicio)
        finally:
            wb.close()
    return dict(rechazados)


# ─── Lo que AXA paga por cada servicio: la factura de la entidad en DGH ──────
#
# El tercer cargue de AXA (19-10-2026, `errores_axa_1.xlsx`) volvió con 54
# «El VALOR OBJECION no puede ser mayor al valor del servicio (X)». El export
# de servicios facturados trae lo facturado, y la cuenta de AXA es menos: la
# factura vale $36.749.788 para AXA y el export suma $42.741.986 (lo que pasa
# del tope del SOAT no se le cobra a AXA). Lo que AXA paga por cada código
# está en la factura de la entidad en DGH (reporte FCRPFacturaEntidad,
# columnas CANT, VR UNIT, VR PAC y VR ENT), que Yesid exportó a Excel.
#
# DGH junta los renglones del mismo servicio con el mismo código de glosa y
# reparte la suma entre las líneas de ese código en la cuenta de AXA: el tope
# es todo el VR ENT. Lo comprobaron el 19-10 los 54 mensajes (fallan justo los
# grupos que pasan el VR ENT o que no son de AXA) y la importación del cuarto
# archivo, que partió solita la tomografía de $2.217.000 en sus dos líneas de
# $1.108.500. El valor del mensaje es la última línea, donde cayó lo que
# sobraba: la PIPERACILINA vale $231.000 para AXA y el mensaje dijo $77.000.

_RE_CODIGO_FACTURA = re.compile(r"^[0-9A-Z][0-9A-Z-]{2,}$")
_RE_NUMERO_FACTURA = re.compile(r"^HUS\d{3,}$")
_RE_CIFRA_FACTURA = re.compile(r"^-?\$?\s*[\d.,]+$")


def leer_factura_dgh(ruta: Path) -> tuple[str, dict[str, dict]]:
    """(factura, {código: {"cant", "unitario", "ent", "nombre"}}) de la factura
    de la entidad en DGH exportada a Excel.

    Cada renglón de la factura lleva su número de ítem, el código, el nombre,
    y al final CANT, VR UNIT, VR PAC y VR ENT. Los renglones sin número de ítem
    son las partes de una cirugía (los honorarios por grupo): no son servicios
    de la cuenta y no se toman. La hoja trae los datos del paciente: no se leen
    ni se escriben en ninguna parte.

    Se para, en vez de leer mal, si un renglón no cuadra consigo mismo (el VR
    ENT tiene que ser la cantidad por el unitario, o la última unidad cortada),
    o si los renglones no dan el VALOR TOTAL ORDEN DE SERVICIO de la factura.
    Un código repetido en dos renglones se suma.
    """
    from openpyxl import load_workbook

    def numero(c: object) -> int | None:
        if isinstance(c, bool):
            return None
        if isinstance(c, (int, float)):
            return int(round(c))
        if isinstance(c, str) and _RE_CIFRA_FACTURA.match(c.strip()):
            return a_entero(c)
        return None

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        factura = ""
        items: dict[str, dict] = {}
        total_dicho = None
        for fila in wb.worksheets[0].iter_rows(values_only=True):
            celdas = list(fila)
            textos = [norm_header(c) for c in celdas if isinstance(c, str)]
            if not factura:
                factura = next((x for x in textos if _RE_NUMERO_FACTURA.match(x)), "")
            if any(x.startswith("VALOR TOTAL ORDEN") for x in textos):
                total_dicho = next(
                    (n for n in map(numero, reversed(celdas)) if n is not None), None
                )
                continue
            pos_item = next(
                (i for i, c in enumerate(celdas[:12]) if isinstance(c, int) and c > 0), None
            )
            if pos_item is None:
                continue
            resto = [c for c in celdas[pos_item + 1 :] if c not in (None, "")]
            if len(resto) < 6:
                continue
            # El código puede venir como texto o como número (39140); el nombre
            # es el texto que sigue; al final, CANT, VR UNIT, VR PAC y VR ENT.
            codigo = _codigo_de_celda(resto[0]).upper()
            if not _RE_CODIGO_FACTURA.match(codigo) or not isinstance(resto[1], str):
                continue
            numeros = [n for n in map(numero, resto[2:]) if n is not None]
            if len(numeros) != 4:
                raise ValueError(
                    f"{ruta.name}: el ítem {celdas[pos_item]} ({codigo}) no trae justo CANT, "
                    f"VR UNIT, VR PAC y VR ENT (trae {len(numeros)} cifras). No se leyó."
                )
            cant, unitario, _pac, ent = numeros
            if cant <= 0 or not (cant - 1) * unitario < ent <= cant * unitario + 1:
                raise ValueError(
                    f"{ruta.name}: el ítem {celdas[pos_item]} ({codigo}) dice {cant} × "
                    f"{a_texto(unitario)} y VR ENT {a_texto(ent)}: no cuadra. No se leyó."
                )
            d = items.setdefault(
                codigo, {"cant": 0, "unitario": unitario, "ent": 0, "nombre": _texto(resto[1])}
            )
            d["cant"] += cant
            d["ent"] += ent
    finally:
        wb.close()
    if not factura or not items:
        raise ValueError(
            f"{ruta.name} no parece la factura de la entidad en DGH: no se encontró el número "
            "de factura (HUS…) o los renglones con CANT, VR UNIT, VR PAC y VR ENT."
        )
    suma = sum(d["ent"] for d in items.values())
    if total_dicho is None:
        raise ValueError(
            f"{ruta.name}: no se encontró el VALOR TOTAL ORDEN DE SERVICIO, y sin él no se "
            "puede comprobar que la factura se leyó completa."
        )
    if suma != total_dicho:
        raise ValueError(
            f"{ruta.name}: los renglones suman {a_texto(suma)} y la factura dice "
            f"{a_texto(total_dicho)}. No se leyó bien: revisar el archivo."
        )
    return factura_larga(factura), items


def _lineas_posibles(info: dict) -> list[int]:
    """Lo que puede valer UNA línea de ese código en la cuenta, de menos a más:
    unidades enteras, todo el código, y el pedazo de la última línea cuando la
    cuenta la cortó (la ENOXAPARINA: 4 de $13.978 y una de $9.672)."""
    ent, cant, unit = info["ent"], max(1, info["cant"]), info["unitario"]
    posibles = {ent}
    if unit > 0:
        posibles |= {k * unit for k in range(1, cant + 1) if k * unit <= ent}
        posibles |= {ent - k * unit for k in range(1, cant) if ent - k * unit > 0}
    return sorted(posibles)


def tope_en_la_cuenta(codigo: str, info: dict, tope_dgh: int | None = None) -> int:
    """Lo más que se puede objetar en ese código sin que DGH lo rechace: lo que
    AXA paga por todo el código (VR ENT), porque DGH reparte lo objetado entre
    todas sus líneas. Sólo si DGH rechazó al grabar algo que cabía en el VR ENT,
    lo que dijo (`topes_al_grabar`)."""
    if tope_dgh is not None:
        return min(tope_dgh, info["ent"])
    return info["ent"]


def _detalles_del_archivo(ruta: Path) -> dict[str, tuple[str, list[tuple[str, int]]]]:
    """{documento: (factura, [(SLNSERPRO, suma)…])} del OBJECIONES que se subió.

    DGH junta los renglones del mismo servicio con el mismo código de glosa en
    un solo detalle, y lo valida en el puesto de su primer renglón.
    """
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        filas = wb.worksheets[0].iter_rows(values_only=True)
        cab = [norm_header(c) for c in (next(filas, ()) or ())]
        try:
            i_doc, i_fac = cab.index("CDCONSEC"), cab.index("CRNCXC")
            i_ser, i_cod, i_val = (
                cab.index("SLNSERPRO"),
                cab.index("CRNCONOBJ"),
                cab.index("CROVALOBJ"),
            )
        except ValueError:
            raise ValueError(
                f"{ruta.name} no parece un archivo de OBJECIONES: le faltan CDCONSEC, CRNCXC, "
                "SLNSERPRO, CRNCONOBJ o CROVALOBJ."
            ) from None
        docs: dict[str, tuple[str, dict]] = {}
        for f in filas:
            if not f or f[i_fac] is None:
                continue
            doc = _texto(f[i_doc])
            factura, detalles = docs.setdefault(doc, (factura_larga(_texto(f[i_fac])), {}))
            clave = (_codigo_de_celda(f[i_ser]), _texto(f[i_cod]))
            detalles[clave] = detalles.get(clave, 0) + a_entero(f[i_val])
    finally:
        wb.close()
    return {d: (fac, [(k[0], v) for k, v in det.items()]) for d, (fac, det) in docs.items()}


def _mensajes_al_grabar(ruta: Path) -> tuple[dict[str, list[int]], dict[str, int]]:
    """({documento: [tope de cada «no puede ser mayor al valor del servicio»…]},
    {documento: cuántos errores de otra clase trae}).

    El lector es el mismo del copago de FAMISANAR (`tools/_topes_dgh.py`)."""
    topes, otros = leer_errores_al_grabar([ruta])
    return topes, {documento: len(mensajes) for documento, mensajes in otros.items()}


def _alinear(detalles: list[tuple[str, int]], topes: list[int], items: dict[str, dict]):
    """A qué detalle le toca cada mensaje, si hay UNA sola manera.

    Los mensajes vienen en el orden de los detalles. Un código que no está en
    la factura sale con tope 0. Uno que sí está sólo puede tener por tope el
    valor de una de sus líneas (`_lineas_posibles`), y si lo objetado pasa lo
    que AXA paga por todo el código, tiene que haber fallado. Devuelve la
    lista de puestos, o None si no cuadra o hay más de una manera.
    """
    n, m = len(topes), len(detalles)

    def puede(x: int, j: int) -> bool:
        codigo, suma = detalles[j]
        if codigo not in items or items[codigo]["ent"] <= 0:
            return x == 0
        return 0 < x < suma and x in _lineas_posibles(items[codigo])

    def obligado(j: int) -> bool:
        codigo, suma = detalles[j]
        return codigo not in items or suma > items[codigo]["ent"]

    # maneras[k][j]: de cuántas maneras (0, 1 o «2 o más») se reparten los
    # mensajes k… entre los detalles j…. Se llena de atrás hacia adelante, sin
    # recursión: un documento puede traer más de mil detalles.
    maneras = [[0] * (m + 1) for _ in range(n + 1)]
    maneras[n][m] = 1
    for j in range(m - 1, -1, -1):
        for k in range(n, -1, -1):
            total = 0
            if k < n and puede(topes[k], j):
                total += maneras[k + 1][j + 1]
            if not obligado(j):
                total += maneras[k][j + 1]
            maneras[k][j] = min(total, 2)
    if maneras[0][0] != 1:
        return None
    puestos, k = [], 0
    for j in range(m):
        if k < n and puede(topes[k], j) and maneras[k + 1][j + 1] == 1:
            puestos.append(j)
            k += 1
    return puestos


def topes_al_grabar(
    errores: Path, subido: Path, facturas: dict[str, dict[str, dict]]
) -> tuple[dict[str, dict[str, int]], list[str]]:
    """(topes, avisos) de un cargue que DGH devolvió al grabar.

    `errores` es la hoja VALIDACIONIMPORTACION y `subido` el OBJECIONES que se
    subió: la hoja sólo dice el documento y un valor, no el servicio. Con la
    factura de DGH (`leer_factura_dgh`) se sabe a qué servicio le toca cada
    mensaje (`_alinear`). Si lo objetado pasaba el VR ENT, el mensaje no enseña
    nada: el valor es la última línea, donde cayó lo que sobraba, y el tope
    sigue siendo el VR ENT (así se explicaron los 54 del tercer cargue). Sólo
    si DGH rechazó algo que cabía en el VR ENT, su valor es un tope de verdad.
    """
    mensajes, otros = _mensajes_al_grabar(errores)
    topes: dict[str, dict[str, int]] = defaultdict(dict)
    avisos: list[str] = []
    documentos = _detalles_del_archivo(subido)
    sueltos = sorted(set(mensajes) - set(documentos))
    if sueltos:
        avisos.append(
            f"Los errores al grabar traen el documento {', '.join(sueltos)}, que no está en "
            f"{subido.name}: ¿es el archivo que se subió? Esos errores no se usaron."
        )
    for doc, (factura, detalles) in documentos.items():
        items = facturas.get(factura)
        if items is None:
            avisos.append(
                f"{factura}: no vino su factura de DGH: no se sabe a qué servicio le toca cada "
                "error al grabar."
            )
            continue
        dichos = mensajes.get(doc, [])
        puestos = _alinear(detalles, dichos, items)
        if puestos is None:
            avisos.append(
                f"{factura}: los {len(dichos)} errores al grabar no se pueden repartir con "
                "certeza entre sus servicios: no se usaron."
            )
            continue
        # Un código que no está en la factura sale con 0: ya no se usa. Uno que
        # pasaba el VR ENT no enseña nada, contando todos sus grupos (con dos
        # códigos de glosa, el segundo puede caer en lo que sobró del primero).
        # Uno que cabía entero y aun así falló queda topado en lo que dijo DGH
        # (si falló en dos grupos, el menor).
        del_codigo: dict[str, int] = defaultdict(int)
        for codigo, suma in detalles:
            del_codigo[codigo] += suma
        for k, j in enumerate(puestos):
            codigo, suma = detalles[j]
            if codigo not in items or del_codigo[codigo] > items[codigo]["ent"]:
                continue
            topes[factura][codigo] = min(dichos[k], topes[factura].get(codigo, dichos[k]))
            avisos.append(
                f"{factura}: DGH rechazó {a_texto(suma)} en el {codigo}, que cabía en lo que "
                f"AXA paga por él ({a_texto(items[codigo]['ent'])}), y dijo "
                f"{a_texto(dichos[k])}: queda topado ahí. No es lo que se esperaba (P-82): "
                "avisar."
            )
        if otros.get(doc):
            avisos.append(
                f"{factura}: DGH devolvió además {otros[doc]} error(es) que no son de valor: "
                "este bot no los lee; revisarlos en el archivo de errores."
            )
    return dict(topes), avisos


def ajustar_a_la_cuenta(s: Servicio, info: dict, tope_dgh: int | None) -> None:
    """El servicio, como lo tiene la cuenta de AXA: lo que AXA paga por él
    (la cantidad y el VR ENT de la factura) y su tope."""
    codigos = set().union(*(x.codigos for x in s.lineas)) if s.lineas else set()
    linea = LineaDgh(
        s.codigo, s.descripcion or info["nombre"], "", "", "", "", "", info["cant"], info["ent"]
    )
    linea.codigos |= codigos  # los CUPS del export, para la homologación
    s._facturado = info["ent"]
    s.cantidad = info["cant"]
    s.lineas = [linea]
    s.valor = tope_en_la_cuenta(s.codigo, info, tope_dgh)


# ─── Lectura del Excel de AXA ────────────────────────────────────────────────


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


def _codigo_de_celda(v: object) -> str:
    """Un código leído de una celda: 39140.0 (número con decimal) → «39140»."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return _texto(v)


def _clave(h: object) -> str:
    """Encabezado sin tildes ni puntuación: «Código proce. (SOAT)» → «CODIGO PROCE SOAT»."""
    return norm_desc(h)


ALIAS_GLOSA: dict[str, set[str]] = {
    "factura": {"NO FACTURA", "N FACTURA", "NUMERO FACTURA", "NRO FACTURA", "FACTURA"},
    "valor_factura": {"VALOR FACTURA"},
    "soat": {
        "CODIGO PROCE SOAT",
        "CODIGO PROCEDIMIENTO SOAT",
        "CODIGO SOAT",
        "COD SOAT",
        "CODIGO PROCE",
    },
    "descripcion": {"DESCRIPCION PDF", "DESCRIPCION"},
    "observacion": {
        "OBSERVACIONES DE AXA TEXTO LITERAL DEL PDF",
        "OBSERVACIONES DE AXA",
        "OBSERVACIONES",
        "OBSERVACION",
    },
    "cobrado": {"COBRADO", "VALOR COBRADO"},
    "liquidado": {"LIQUIDADO RECONOCIDO AXA", "LIQUIDADO", "VALOR LIQUIDADO", "RECONOCIDO"},
    "tipo": {
        "TIPO DE OBJECION CLASIFICACION DE TRABAJO",
        "TIPO DE OBJECION",
        "CLASIFICACION",
    },
    "valor": {"VALOR GLOSA", "VALOR GLOSADO", "VALOR OBJETADO"},
    # Si un lote llega con el código de glosa ya puesto, manda ese.
    "codigo": {"CODIGO GLOSA", "COD GLOSA", "CODIGO DE GLOSA", "CRNCONOBJ"},
}

# Sin estas tres el archivo no sirve: se para antes de entregar algo malo.
OBLIGATORIAS_GLOSA = ("factura", "soat", "valor")


def _detalle_campo(clave: str) -> str:
    """El campo de la hoja DETALLE ITEMS que corresponde a un encabezado.

    El orden importa: «Valor reconocido por AXA (tarifa SOAT)» es el precio,
    no el código SOAT.
    """
    if clave.startswith("LINEA"):
        return "linea"
    if "RECONOCIDO" in clave:
        return "reconocido"
    if clave.startswith("QUE OBJETA"):
        return "que"
    if clave.startswith("REFERENCIA"):
        return "referencia"
    if clave.startswith("TEXTO"):
        return "texto"
    if clave.startswith("NOTA"):
        return "nota"
    if clave.startswith("GRUPO"):
        return "grupo"
    if "ITEM" in clave.split() or clave.startswith("NOMBRE"):
        return "item"
    if "SOAT" in clave:
        return "soat"
    return ""


def mapear_columnas(encabezados: tuple, estricto: bool = True) -> dict[str, int]:
    """{campo: posición} de la hoja GLOSA. Si falta alguna indispensable se
    detiene diciendo cuál, en vez de entregar un archivo incompleto."""
    claves = [_clave(h) for h in encabezados]
    indices: dict[str, int] = {}
    for campo, nombres in ALIAS_GLOSA.items():
        pos = next((i for i, h in enumerate(claves) if h in nombres), None)
        if pos is not None:
            indices[campo] = pos
    faltan = [c for c in OBLIGATORIAS_GLOSA if c not in indices]
    if faltan and estricto:
        raise ValueError(
            "El archivo de AXA no trae las columnas "
            f"{', '.join(faltan)}. Encabezados leídos: {[h for h in claves if h]}. "
            "Se esperaba la glosa de AXA (No. factura, Código proce. (SOAT), "
            "Observaciones de AXA, Cobrado, Liquidado, VALOR GLOSA)."
        )
    return indices


def _encabezados(ws) -> tuple:
    return next(ws.iter_rows(values_only=True, max_row=1), ()) or ()


def _hoja_glosa(wb, hoja: str | None):
    """La hoja GLOSA por su nombre; si no, la que tenga las columnas de la glosa."""
    if hoja:
        objetivo = _texto(hoja).upper()
        ws = next((x for x in wb.worksheets if _texto(x.title).upper() == objetivo), None)
        if ws is None:
            raise ValueError(f"La hoja '{hoja}' no existe en el archivo de AXA.")
        return ws
    con_nombre = next((x for x in wb.worksheets if norm_header(x.title) == "GLOSA"), None)
    if con_nombre is not None:
        return con_nombre
    for ws in wb.worksheets:
        idx = mapear_columnas(_encabezados(ws), estricto=False)
        if all(c in idx for c in OBLIGATORIAS_GLOSA):
            return ws
    return wb.active


def _hoja_detalle(wb, glosa):
    """La hoja de los ítems: por el nombre (DETALLE, ITEMS) o porque trae la
    columna del ítem y la de la línea o el precio."""
    for ws in wb.worksheets:
        if ws is glosa:
            continue
        campos = {_detalle_campo(_clave(h)) for h in _encabezados(ws)}
        nombre = norm_header(ws.title)
        if "item" in campos and ("DETALLE" in nombre or "ITEM" in nombre):
            return ws
        if "item" in campos and ({"linea", "reconocido"} & campos):
            return ws
    return next(
        (
            x
            for x in wb.worksheets
            if x is not glosa
            and ("DETALLE" in norm_header(x.title) or "ITEM" in norm_header(x.title))
        ),
        None,
    )


def _precio(valor: object) -> int | None:
    """El precio al que AXA reconoce el ítem, o None si AXA no da precio."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    return a_entero(valor)


def leer_detalle(ws) -> tuple[list[dict], str]:
    """(ítems de la hoja DETALLE ITEMS, aviso si la hoja no se pudo leer).

    Cada ítem lleva la línea de la hoja GLOSA a la que pertenece (el puesto del
    renglón, sin contar el encabezado).
    """
    filas = list(ws.iter_rows(values_only=True))
    if not filas:
        return [], ""
    campos = [_detalle_campo(_clave(h)) for h in filas[0]]
    if "item" not in campos:
        return [], (
            f"la hoja «{ws.title}» parece el detalle de los ítems, pero no tiene una "
            "columna con el nombre del ítem: no se leyó"
        )
    items: list[dict] = []
    for n, fila in enumerate(filas[1:], start=2):
        if not any(fila):
            continue
        d: dict = {}
        for campo, valor in zip(campos, fila):
            if campo and campo not in d:
                d[campo] = valor
        nombre = _texto(d.get("item"))
        if not nombre:
            continue
        items.append(
            {
                "fila_detalle": n,
                "linea": a_entero(d.get("linea")) or None,
                "soat": _codigo_de_celda(d.get("soat")),
                "grupo": _texto(d.get("grupo")),
                "item": nombre,
                "que": _texto(d.get("que")),
                "referencia": _texto(d.get("referencia")),
                "reconocido": _precio(d.get("reconocido")),
                "texto": _texto(d.get("texto")),
                "nota": _texto(d.get("nota")),
                "de": "DETALLE",
            }
        )
    return items, ""


# Lo que dice AXA de cada medicamento o insumo en el texto de un renglón de
# grupo, por si el archivo llega sin la hoja DETALLE ITEMS. El nombre llega
# hasta donde empieza el porqué («…DE ACIDO TRANEXAMICO YA QUE…»).
# Un punto o una coma entre dos cifras es de la cifra («DIPIRONA 2.5 G», «0,9%»).
_HASTA_EL_PORQUE = (
    r"(?=\s+(?:YA\s+QUE|DADO\s+QUE|PORQUE|PUES|POR\s|INCLUID|SIN\s)"
    r"|\s*(?:(?<!\d)[,.;]|[,.;](?!\d))|$)"
)
_RE_ITEM_MVC = re.compile(
    r"^(?:SE\s+OBJETA|NO\s+SE\s+RECONOCE)\s+MVC\s+(?:EN\s+)?(?P<item>.+?)\s*"
    r"SE\s+RECONOC\w*\s+A\s+PRECIO\b.*?\$\s*(?P<precio>[\d.,]+)"
)
_RE_ITEM_NO_PERTINENTE = re.compile(
    r"^NO\s+ES\s+PERTINENTE\s+(?:EL\s+)?PAGO\s*,?\s+DE(?:L)?\s+(?P<item>.+?)" + _HASTA_EL_PORQUE
)
_RE_ITEM_OBJETA_COBRO = re.compile(
    r"^SE\s+OBJETA\s+EL\s+COBRO\s+DE(?:L)?\s+(?P<item>.+?)\s+POR\s+(?:FALTA\s+DE\s+)?PERTINENCIA"
)
_RE_ITEM_INCLUIDO = re.compile(
    r"^NO\s+SE\s+RECONOCE\s+COBRO\s+ADICIONAL\s+DE(?:L)?\s+(?P<item>.+?)\s+(?P<ref>INCLUID.*)$"
)
_RE_LISTA_ART_49 = re.compile(r"\bART(?:ICULO)?\.?\s*49\b.*\bREUTILIZABLES\b\s*(?P<lista>.+)$")


def _item_de_texto(nombre: str, que: str, referencia: str, crudo: str, precio=None) -> dict:
    return {
        "item": _texto(nombre),
        "que": que,
        "referencia": referencia,
        "reconocido": precio,
        "texto": _texto(crudo),
        "nota": "",
        "grupo": "",
        "de": "TEXTO",
    }


def items_del_texto(observacion: str) -> list[dict]:
    """Los ítems que AXA nombra uno por renglón en el texto de un grupo.

    Sólo los de forma fija (MVC con su precio, «no es pertinente el pago
    de…», «se objeta el cobro de… por falta de pertinencia», «no se reconoce
    cobro adicional de… incluida…» y la lista del Art. 49). Lo que no tiene
    esa forma no se adivina: queda fuera y el renglón lo dice.
    """
    items: list[dict] = []
    for crudo in str(observacion or "").splitlines():
        renglon = norm_header(crudo)
        if not renglon:
            continue
        m = _RE_ITEM_MVC.match(renglon)
        if m:
            items.append(
                _item_de_texto(
                    m.group("item"), "SE OBJETA MVC", "", crudo, a_entero(m.group("precio"))
                )
            )
            continue
        m = _RE_ITEM_INCLUIDO.match(renglon)
        if m:
            # La referencia es lo que AXA escribió («INCLUIDA DENTRO DEL
            # PROCEDIMIENTO…» o «INCLUIDO EN LA ESTANCIA»), no una fija.
            items.append(
                _item_de_texto(
                    m.group("item"),
                    "NO SE RECONOCE COBRO ADICIONAL",
                    _texto(re.split(r"(?<!\d)[,.;]|[,.;](?!\d)", m.group("ref"))[0]),
                    crudo,
                )
            )
            continue
        m = _RE_LISTA_ART_49.search(renglon)
        if m:
            for nombre in re.split(r"(?<!\d),|,(?!\d)", m.group("lista")):
                nombre = nombre.strip(" :;.")
                if _texto(nombre):
                    items.append(
                        _item_de_texto(
                            nombre, "NO ES PERTINENTE EL PAGO", "ART. 49 DERECHOS DE SALA", crudo
                        )
                    )
            continue
        m = _RE_ITEM_NO_PERTINENTE.match(renglon) or _RE_ITEM_OBJETA_COBRO.match(renglon)
        if m:
            items.append(
                _item_de_texto(m.group("item"), "NO ES PERTINENTE PAGO", "PERTINENCIA", crudo)
            )
    return items


def _es_total(*celdas: object) -> bool:
    return any(es_renglon_de_total(_texto(c)) for c in celdas if c is not None)


def leer_axa(ruta: Path, hoja: str | None = None, omitidos: list[dict] | None = None) -> list[dict]:
    """Lee la glosa de AXA y devuelve sus renglones, cada uno con sus ítems si
    es un renglón de grupo (medicamentos o materiales).

    Lo que no es objeción (el renglón TOTAL del pie, una fila con valor pero
    sin factura) no entra, y se anota en `omitidos` para avisarlo.
    """
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        ws = _hoja_glosa(wb, hoja)
        filas = list(ws.iter_rows(values_only=True))
        if not filas:
            raise ValueError(f"La hoja '{ws.title}' de {ruta.name} está vacía.")
        idx = mapear_columnas(filas[0])
        detalle_ws = _hoja_detalle(wb, ws)
        detalle, aviso_detalle = leer_detalle(detalle_ws) if detalle_ws is not None else ([], "")

        objeciones: list[dict] = []
        linea = 0
        for n, fila in enumerate(filas[1:], start=2):
            if not any(fila):
                continue
            linea += 1

            def dato(campo, f=fila):
                pos = idx.get(campo)
                return f[pos] if pos is not None and pos < len(f) else None

            factura = _texto(dato("factura"))
            valor = a_entero(dato("valor"))
            # El pie de TOTAL: dice TOTAL en la factura, o no trae código SOAT y
            # dice TOTAL en otra columna (puede repetir la factura). Un renglón
            # con su código SOAT es una glosa aunque el texto empiece por
            # «TOTAL DEL ESTUDIO…» (revisión del 19-10-2026).
            if _es_total(dato("factura")) or (
                not _texto(dato("soat")) and _es_total(dato("descripcion"), dato("observacion"))
            ):
                anotar_omitido(omitidos, n, OMITIDO_TOTAL, valor, "TOTAL")
                continue
            if not factura:
                if valor:
                    anotar_omitido(omitidos, n, OMITIDO_SIN_FACTURA, valor, _texto(dato("soat")))
                continue
            crudo_codigo = dato("codigo")
            o = {
                "fila_excel": n,
                "linea": linea,
                "cxc": factura_larga(factura),
                "valor_factura": a_entero(dato("valor_factura")),
                "soat": _codigo_de_celda(dato("soat")),
                "descripcion": _texto(dato("descripcion")),
                "observacion": str(dato("observacion") or "").strip(),
                "cobrado": a_entero(dato("cobrado")),
                "liquidado": a_entero(dato("liquidado")),
                "tipo": _texto(dato("tipo")),
                "valor": valor,
                "codigo": codigo_limpio(crudo_codigo),
                "items": [],
                "avisos_lectura": [],
            }
            if _texto(crudo_codigo) and not o["codigo"]:
                o["avisos_lectura"].append(
                    f"la celda del código de glosa dice «{_texto(crudo_codigo)}», que no es un "
                    "código del Manual Único: no se usó"
                )
            objeciones.append(o)

        _pegar_items(objeciones, detalle)
        if aviso_detalle:
            for o in objeciones:
                if grupo_del_renglon(o):
                    o["avisos_lectura"].append(aviso_detalle)
        return objeciones
    finally:
        wb.close()


def _pegar_items(objeciones: list[dict], detalle: list[dict]) -> None:
    """Cada ítem de la hoja DETALLE va con su renglón de grupo de la hoja GLOSA.

    La hoja DETALLE dice la línea (el puesto del renglón en la hoja GLOSA) y no
    dice la factura. El ítem se pega a esa línea sólo si es un renglón de grupo
    y el código SOAT coincide. Si no, sólo si hay UN renglón de grupo con ese
    código (o con ese grupo): con dos, sería adivinar la factura. Lo que no se
    pega no se pierde en silencio: queda en `huerfanos` del primer renglón para
    el aviso del lote.
    """
    por_linea = {o["linea"]: o for o in objeciones}

    def es_de_grupo(o: dict) -> bool:
        return bool(CODIGOS_GRUPO.get(o["soat"]))

    for item in detalle:
        o = por_linea.get(item["linea"])
        bueno = o is not None and (item["soat"] == o["soat"] if item["soat"] else es_de_grupo(o))
        if not bueno:
            grupo_item = _grupo_de_texto(item.get("grupo"))
            posibles = [
                x
                for x in objeciones
                if es_de_grupo(x)
                and (
                    x["soat"] == item["soat"]
                    if item["soat"]
                    else CODIGOS_GRUPO[x["soat"]] == grupo_item
                )
            ]
            if len(posibles) != 1:
                if objeciones:
                    objeciones[0].setdefault("huerfanos", []).append(item)
                continue
            o = posibles[0]
            item["aviso_lectura"] = (
                f"la hoja DETALLE dice la línea {item['linea']}, que no es este renglón: "
                f"se pegó al único renglón de grupo {o['soat']}"
            )
        o["items"].append(item)
    for o in objeciones:
        if CODIGOS_GRUPO.get(o["soat"]) and not o["items"]:
            o["items"] = items_del_texto(o["observacion"])


# ─── La liquidación de AXA en PDF (lote del 25-11-2026) ─────────────────────
#
# AXA también llega como la manda: la «LIQUIDACIÓN DE RECLAMACIÓN SOAT» en PDF,
# una por reclamación (Liquidacion_23191148.pdf). Trae el encabezado (No.
# Reclamación, No. Factura, Fecha Liquidación) y una tabla con TODOS los
# servicios de la cuenta, objetados o no:
#     Cant. · Código (SOAT) · Procedimiento · Observaciones · Cobrado ·
#     Objetado · Liquidado · Aceptado
# Debajo, los totales y, si hay, el DETALLE de un grupo ítem por ítem (los
# materiales de osteosíntesis: «VISUALIZAR DETALLE LIQUIDACION MAOS»), con el
# código del hospital (FMO…) y la referencia de su renglón (MAOS). La tabla es
# una cuadrícula dibujada y el bot la lee por sus rayas: un texto en seis
# líneas sigue siendo un solo renglón. Sólo entran los renglones con Objetado;
# lo demás AXA lo pagó. Si los renglones no suman al peso los totales del PDF,
# el bot se para: no se leyó bien y no se entrega nada.

COLUMNAS_PDF = (
    "cantidad",
    "soat",
    "descripcion",
    "observacion",
    "cobrado",
    "objetado",
    "liquidado",
    "aceptado",
)
COLUMNAS_DETALLE_PDF = (
    "cantidad",
    "codigo",
    "descripcion",
    "observacion",
    "cobrado",
    "objetado",
    "liquidado",
    "aceptado",
    "referencia",
)
_PLATA_PDF = ("cobrado", "objetado", "liquidado", "aceptado")
# Las cifras de AXA van con punto de miles («1.130.700»).
_RE_PLATA_PDF = re.compile(r"^-?\$?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")
_RE_RECLAMACION = re.compile(r"NO\s+RECLAMACION\s+(\d+)")
_RE_FACTURA_PDF = re.compile(r"NO\s+FACTURA\s+([A-Z]{2,4})\s*(\d+)")
_RE_FECHA_LIQUIDACION = re.compile(r"FECHA\s+LIQUIDACION\s+(\d{4})\s+(\d{2})\s+(\d{2})")
_RE_TOTAL_PDF = re.compile(r"^(COBRADO|OBJETADO|LIQUIDADO|ACEPTADO)\s+(-?[\d.,]+)$")


def _exigir_pymupdf():
    try:
        import pymupdf
    except ImportError:  # pragma: no cover - depende de la instalación
        sys.stderr.write("ERROR: falta pymupdf.\n    py -m pip install pymupdf\n")
        raise
    return pymupdf


def es_liquidacion_axa(datos: bytes) -> bool:
    """¿Este PDF es la liquidación de reclamación SOAT de AXA COLPATRIA?"""
    pymupdf = _exigir_pymupdf()
    try:
        with pymupdf.open(stream=datos, filetype="pdf") as doc:
            texto = doc[0].get_text() if len(doc) else ""
    except Exception:  # un PDF dañado no es de nadie: lo dice el lector que toque
        return False
    t = _grande(texto)
    return "LIQUIDACION DE RECLAMACION SOAT" in t and "AXA" in t and "COLPATRIA" in t


def _rayas_pdf(pagina) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    """(verticales, horizontales) de la cuadrícula de una página: (x, y0, y1) y
    (y, x0, x1). Las líneas sueltas y los lados de cada rectángulo."""
    verticales: list[tuple[float, float, float]] = []
    horizontales: list[tuple[float, float, float]] = []

    def raya(x0: float, y0: float, x1: float, y1: float) -> None:
        if abs(x0 - x1) < 0.6 and abs(y1 - y0) >= 0.6:
            verticales.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1)))
        elif abs(y0 - y1) < 0.6 and abs(x1 - x0) >= 0.6:
            horizontales.append(((y0 + y1) / 2, min(x0, x1), max(x0, x1)))

    for dibujo in pagina.get_drawings():
        for item in dibujo.get("items", ()):
            if item[0] == "l":
                raya(item[1].x, item[1].y, item[2].x, item[2].y)
            elif item[0] == "re":
                r = item[1]
                if r.width <= 1.5:
                    raya((r.x0 + r.x1) / 2, r.y0, (r.x0 + r.x1) / 2, r.y1)
                elif r.height <= 1.5:
                    raya(r.x0, (r.y0 + r.y1) / 2, r.x1, (r.y0 + r.y1) / 2)
                else:
                    raya(r.x0, r.y0, r.x0, r.y1)
                    raya(r.x1, r.y0, r.x1, r.y1)
                    raya(r.x0, r.y0, r.x1, r.y0)
                    raya(r.x0, r.y1, r.x1, r.y1)
    return verticales, horizontales


def _renglones_visuales(palabras: list[tuple]) -> list[list[tuple]]:
    """Las palabras (x del centro, y del centro, texto) por renglón a la vista."""
    renglones: list[list[tuple]] = []
    for p in sorted(palabras, key=lambda p: (p[1], p[0])):
        if renglones and abs(renglones[-1][0][1] - p[1]) <= 2.0:
            renglones[-1].append(p)
        else:
            renglones.append([p])
    return [sorted(r, key=lambda p: p[0]) for r in renglones]


def _bordes_en(verticales, y: float) -> list[float]:
    """Dónde empieza cada columna: las rayas verticales que cruzan la altura `y`."""
    bordes: list[float] = []
    for x in sorted(x for x, y0, y1 in verticales if y0 - 0.5 <= y <= y1 + 0.5):
        if not bordes or x - bordes[-1] > 1.5:
            bordes.append(x)
    return bordes


def _franjas(horizontales, verticales, bordes: list[float], desde: float):
    """Los renglones de una tabla, de raya a raya, desde su encabezado hasta
    donde se acaba la cuadrícula (la raya entre las dos primeras columnas).

    El último renglón de una página, si sigue en la otra, puede venir sin la raya
    de abajo. Entonces llega hasta donde baja esa raya vertical. En la
    `Liquidacion_23274873.pdf` (28-11-2026) así venía el 29113 de la página 1, y
    se perdía."""
    altos: list[float] = []
    for y, x0, x1 in sorted(horizontales):
        if y > desde and x0 <= bordes[0] + 3 and x1 >= bordes[1] - 3:
            if not altos or y - altos[-1] > 0.8:
                altos.append(y)
    franjas: list[tuple[float, float]] = []
    for arriba, abajo in zip(altos, altos[1:]):
        medio = (arriba + abajo) / 2
        if not any(
            abs(x - bordes[1]) <= 1.5 and y0 - 0.5 <= medio <= y1 + 0.5 for x, y0, y1 in verticales
        ):
            return franjas
        franjas.append((arriba, abajo))
    if altos:
        ultimo = altos[-1]
        fondo = max(
            (
                y1
                for x, y0, y1 in verticales
                if abs(x - bordes[1]) <= 1.5 and y0 - 0.5 <= ultimo + 0.5 and y1 > ultimo + 3
            ),
            default=None,
        )
        if fondo is not None:
            franjas.append((ultimo, fondo))
    return franjas


def _celdas_pdf(palabras, bordes: list[float], columnas: tuple[str, ...], franja) -> dict[str, str]:
    """El texto de cada columna en un renglón de la tabla, línea por línea."""
    arriba, abajo = franja
    por_columna: dict[str, list[tuple]] = {c: [] for c in columnas}
    for p in palabras:
        if not arriba < p[1] < abajo:
            continue
        for k, columna in enumerate(columnas):
            if bordes[k] <= p[0] < bordes[k + 1]:
                por_columna[columna].append(p)
                break
    return {
        c: " ".join(w[2] for r in _renglones_visuales(ps) for w in r)
        for c, ps in por_columna.items()
    }


def _plata_pdf(texto: str, donde: str) -> int:
    if not texto:
        return 0
    if not _RE_PLATA_PDF.match(texto):
        raise ValueError(f"{donde}: «{texto}» no es una cifra. No se leyó bien el PDF de AXA.")
    return a_entero(texto)


def _renglon_pdf(celdas: dict[str, str], donde: str) -> dict:
    cantidad = celdas["cantidad"].replace(" ", "")
    renglon = {
        "cantidad": int(cantidad) if cantidad.isdigit() else 0,
        "descripcion": _texto(celdas["descripcion"]),
        "observacion": _texto(celdas["observacion"]),
    }
    for campo in _PLATA_PDF:
        renglon[campo] = _plata_pdf(celdas[campo].replace(" ", ""), donde)
    return renglon


def leer_liquidacion_axa(ruta: Path) -> list[dict]:
    """Las reclamaciones de un PDF de liquidación de AXA, con todos sus renglones.

    Cada una: {"archivo", "reclamacion", "factura", "fecha", "renglones",
    "detalle", "totales"}. Un renglón: {"fila", "pagina", "cantidad", "soat",
    "descripcion", "observacion", "cobrado", "objetado", "liquidado",
    "aceptado"}; los del DETALLE llevan "codigo" y "referencia" en vez de
    "soat". El nombre del accidentado no se lee.
    """
    pymupdf = _exigir_pymupdf()
    reclamos: list[dict] = []
    actual: dict | None = None
    with pymupdf.open(str(ruta)) as doc:
        for npag, pagina in enumerate(doc, start=1):
            palabras = [
                ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, w[4]) for w in pagina.get_text("words")
            ]
            renglones = _renglones_visuales(palabras)
            lineas = [" ".join(p[2] for p in r) for r in renglones]
            texto = _grande(" ".join(lineas))
            m = _RE_RECLAMACION.search(texto)
            if m and (actual is None or actual["reclamacion"] != m.group(1)):
                fac = _RE_FACTURA_PDF.search(texto)
                fecha = _RE_FECHA_LIQUIDACION.search(texto)
                actual = {
                    "archivo": ruta.name,
                    "reclamacion": m.group(1),
                    "factura": factura_larga(f"{fac.group(1)}{fac.group(2)}") if fac else "",
                    "fecha": "-".join(fecha.groups()) if fecha else "",
                    "renglones": [],
                    "detalle": [],
                    "totales": {},
                }
                reclamos.append(actual)
            if actual is None:
                continue
            verticales, horizontales = _rayas_pdf(pagina)
            for r in renglones:
                cabeza = {_grande(p[2]) for p in r}
                if not {"CODIGO", "COBRADO", "OBJETADO", "LIQUIDADO"} <= cabeza:
                    continue
                if "PROCEDIMIENTO" in cabeza:
                    columnas, destino = COLUMNAS_PDF, actual["renglones"]
                elif "REFERENCIA" in cabeza:
                    columnas, destino = COLUMNAS_DETALLE_PDF, actual["detalle"]
                else:
                    continue
                y = r[0][1]
                bordes = _bordes_en(verticales, y)
                if len(bordes) != len(columnas) + 1:
                    raise ValueError(
                        f"{ruta.name}, página {npag}: la tabla de AXA no tiene las "
                        f"{len(columnas)} columnas de siempre (se ven {max(len(bordes) - 1, 0)}). "
                        "No se leyó: pásele el PDF a Claude."
                    )
                for franja in _franjas(horizontales, verticales, bordes, y):
                    celdas = _celdas_pdf(palabras, bordes, columnas, franja)
                    llave = "soat" if columnas is COLUMNAS_PDF else "codigo"
                    codigo = celdas[llave].replace(" ", "")
                    if not codigo and not any(celdas[c] for c in ("cantidad", *_PLATA_PDF)):
                        # El renglón siguió en la página de abajo: es el mismo.
                        if destino and any(celdas.values()):
                            previo = destino[-1]
                            for campo in ("descripcion", "observacion"):
                                previo[campo] = _texto(f"{previo[campo]} {celdas[campo]}")
                        continue
                    donde = f"{ruta.name}, página {npag}, código {codigo or '(sin código)'}"
                    renglon = _renglon_pdf(celdas, donde)
                    renglon.update({"fila": len(destino) + 1, "pagina": npag, llave: codigo})
                    if llave == "codigo":
                        renglon["referencia"] = _texto(celdas["referencia"])
                    destino.append(renglon)
            for linea in lineas:
                mt = _RE_TOTAL_PDF.match(_grande(linea.replace(".", "")))
                if mt:
                    actual["totales"][mt.group(1).lower()] = a_entero(mt.group(2))
    return reclamos


def comprobar_liquidacion_axa(r: dict) -> list[str]:
    """Lo que no cuadra entre los renglones leídos y los totales del PDF."""
    fallas = []
    if not r["factura"]:
        fallas.append("no se encontró el número de factura")
    for campo in ("cobrado", "objetado", "liquidado"):
        total = r["totales"].get(campo)
        if total is None:
            fallas.append(f"no se encontró el total «{campo.capitalize()}»")
            continue
        suma = sum(x[campo] for x in r["renglones"])
        if suma != total:
            fallas.append(
                f"los renglones suman {a_texto(suma)} de {campo} y el PDF dice {a_texto(total)}"
            )
    return fallas


def _items_del_detalle(r: dict, objeciones: list[dict]) -> None:
    """Los ítems objetados del DETALLE van con su renglón de grupo: el que dice
    «VISUALIZAR DETALLE LIQUIDACION <referencia>». El código del ítem es el del
    hospital (FMO01729): si la factura lo tiene en el DGH, manda ése."""
    for x in r["detalle"]:
        if not x["objetado"]:
            continue
        ref = _grande(x["referencia"])
        padres = [
            o
            for o in objeciones
            if ref and re.search(rf"\bDETALLE\b.*\b{re.escape(ref)}\b", _grande(o["observacion"]))
        ]
        item = {
            "fila_detalle": x["fila"],
            "linea": padres[0]["linea"] if len(padres) == 1 else None,
            "soat": padres[0]["soat"] if len(padres) == 1 else "",
            "grupo": "",
            "item": x["descripcion"],
            "que": x["observacion"],
            "referencia": "",
            # Lo que AXA reconoce por unidad: lo liquidado entre las unidades.
            "reconocido": x["liquidado"] // x["cantidad"] if x["cantidad"] else None,
            "texto": x["observacion"],
            "nota": "",
            "de": "PDF",
            "codigo_dgh": x["codigo"],
            "objetado": x["objetado"],
        }
        if len(padres) != 1:
            if objeciones:
                objeciones[0].setdefault("huerfanos", []).append(item)
            continue
        padre = padres[0]
        item["grupo"] = (
            CODIGOS_GRUPO.get(padre["soat"]) or _grupo_de_texto(padre["descripcion"]) or ""
        )
        padre["items"].append(item)
    for o in objeciones:
        del_pdf = [i for i in o["items"] if i.get("de") == "PDF"]
        if del_pdf and sum(i["objetado"] for i in del_pdf) != o["valor"]:
            o["avisos_lectura"].append(
                f"los ítems del DETALLE suman {a_texto(sum(i['objetado'] for i in del_pdf))} "
                f"objetados y el renglón {a_texto(o['valor'])}"
            )


# «NO SE RECONOCE COD 30105 … SE RECONOCE 30104»: AXA liquidó con otro código lo
# que el hospital cobró, y en su tabla pone el que reconoce. La cuenta por cobrar
# tiene el que se cobró. En el lote del 28-11-2026, el 911107 del DGH (glóbulos
# rojos leucorreducidos) es el SOAT 30105 en la homologación oficial.
_RE_RELIQUIDADO = re.compile(
    r"\bNO\s+SE\s+RECONOCE\s+(EL\s+)?COD\w*\s+(\d{4,6})\b"
    r".*\bSE\s+RECONOCE\s+(EL\s+)?(COD\w*\s+)?(\d{4,6})\b"
)


def codigo_cobrado(renglon: dict) -> str:
    """El código SOAT con que el hospital cobró un renglón que AXA liquidó con
    otro, o «» si AXA no dice eso."""
    m = _RE_RELIQUIDADO.search(_grande(renglon.get("observacion")))
    if not m:
        return ""
    cobrado, reconocido = m.group(2), m.group(5)
    if reconocido != str(renglon.get("soat") or "") or cobrado == reconocido:
        return ""
    return cobrado if cobrado in nombre_soat() or cobrado in soat_a_cups() else ""


def objeciones_de_la_liquidacion(r: dict) -> list[dict]:
    """Los renglones objetados de una reclamación, como los de la hoja GLOSA
    (`leer_axa`): lo que AXA no objetó no es glosa y no entra."""
    objeciones: list[dict] = []
    for x in r["renglones"]:
        if not x["objetado"]:
            continue
        o = {
            "fila_excel": x["fila"],
            "linea": x["fila"],
            "cxc": r["factura"],
            "valor_factura": r["totales"].get("cobrado", 0),
            "soat": x["soat"],
            "descripcion": x["descripcion"],
            "observacion": x["observacion"],
            "cobrado": x["cobrado"],
            "liquidado": x["liquidado"],
            "tipo": "",
            "valor": x["objetado"],
            "codigo": "",
            "items": [],
            "avisos_lectura": [],
            "reclamacion": r["reclamacion"],
            "pagina": x["pagina"],
        }
        if x["aceptado"]:
            o["avisos_lectura"].append(
                f"AXA dice que de este renglón se aceptaron {a_texto(x['aceptado'])}: confirmar"
            )
        cobrado_con = codigo_cobrado(x)
        if cobrado_con:
            o["soat_axa"], o["soat"] = x["soat"], cobrado_con
            o["avisos_lectura"].append(
                f"AXA lo liquidó como {x['soat']}, pero su texto dice que se cobró el "
                f"{cobrado_con}: va con el {cobrado_con}, que es el de la cuenta por cobrar"
            )
        objeciones.append(o)
    _items_del_detalle(r, objeciones)
    for o in objeciones:
        if CODIGOS_GRUPO.get(o["soat"]) and not o["items"]:
            o["items"] = items_del_texto(o["observacion"])
    return objeciones


def leer_axa_pdf(rutas: list[Path], avisos: list[str] | None = None) -> list[dict]:
    """Los renglones objetados de una o varias liquidaciones de AXA en PDF.

    Cada reclamación se comprueba contra sus propios totales: si no cuadra al
    peso, se para sin entregar nada. La misma reclamación subida dos veces
    entra una sola vez."""
    objeciones: list[dict] = []
    vistas: set[str] = set()
    for ruta in rutas:
        reclamos = leer_liquidacion_axa(ruta)
        if not reclamos:
            raise ValueError(
                f"«{ruta.name}» no parece una liquidación de reclamación SOAT de AXA: no trae "
                "«No. Reclamación»."
            )
        for r in reclamos:
            fallas = comprobar_liquidacion_axa(r)
            if fallas:
                raise ValueError(
                    f"La reclamación {r['reclamacion']} de AXA ({ruta.name}) no cuadra: "
                    + "; ".join(fallas)
                    + ". No se leyó bien y no se entrega nada: pásele el PDF a Claude."
                )
            if r["reclamacion"] in vistas:
                if avisos is not None:
                    avisos.append(
                        f"La reclamación {r['reclamacion']} de AXA venía dos veces: entró una."
                    )
                continue
            vistas.add(r["reclamacion"])
            objeciones.extend(objeciones_de_la_liquidacion(r))
    return objeciones


# ─── El DGH de la factura, por servicio ──────────────────────────────────────


class Servicio:
    """Un código del DGH en una factura: todos sus renglones juntos.

    El DGH mide el tope de la objeción por servicio («El VALOR OBJECION no
    puede ser mayor al valor del servicio»), y el mismo código puede venir en
    varios renglones: el cupo es la suma. `valor` es el cupo y `facturado` lo
    que se cobró. Son lo mismo hasta que se lee la factura de la entidad en
    DGH (`ajustar_a_la_cuenta`), donde el cupo puede ser menor.
    """

    __slots__ = ("codigo", "lineas", "valor", "cantidad", "usado", "_facturado")

    def __init__(self, codigo: str):
        self.codigo = codigo
        self.lineas: list[LineaDgh] = []
        self.valor = 0
        self.cantidad = 0
        self.usado = 0
        self._facturado: int | None = None

    @property
    def facturado(self) -> int:
        return self.valor if self._facturado is None else self._facturado

    @property
    def descripcion(self) -> str:
        return self.lineas[0].descripcion if self.lineas else ""

    @property
    def libre(self) -> int:
        return max(0, self.valor - self.usado)

    def cups(self) -> set[str]:
        """Los CUPS de seis dígitos con que el DGH registra este servicio."""
        return {c for x in self.lineas for c in x.codigos if c.isdigit() and len(c) == 6}


def servicios_de_la_factura(lineas: list[LineaDgh]) -> dict[str, Servicio]:
    """{código del DGH: Servicio}, en el orden en que aparecen en el export."""
    servicios: dict[str, Servicio] = {}
    for x in lineas:
        s = servicios.get(x.codigo)
        if s is None:
            s = servicios[x.codigo] = Servicio(x.codigo)
        s.lineas.append(x)
        s.valor += x.valor
        s.cantidad += x.cantidad
    return servicios


def _mismo(a: int, b: int) -> bool:
    return abs(int(a) - int(b)) <= 1


# ─── Los ítems de un grupo, en el DGH ────────────────────────────────────────

_RE_NUMERO = re.compile(r"\d+(?:[.,]\d+)?")

# En un medicamento, estas palabras dicen cómo viene, no qué es («ENOXAPARINA
# 40 MG/0.4 ML SOLUCION INYECTABLE JERINGA PRELLENADA»). En los materiales no:
# allá una JERINGA es el producto.
_PRESENTACION_MEDICAMENTO = frozenset(
    {"JERINGA", "PRELLENADA", "LIOFILI", "LIOFILIZADA", "CAPSUL", "AMPOLLACAPSUL", "AMPOLLAS"}
)


def _cifras(texto: str) -> set[str]:
    """Las cifras de un nombre: «5.000 UI» → 5000, «2.5G/5ML» → 2.5 y 5.

    Cada cifra se lee con el lector único (`_dinero.a_numero`): su regla —un
    separador seguido de tres dígitos es de miles— es justo la que separa
    «HEPARINA 5.000 UI» de «DIPIRONA 2.5 G».
    """
    texto = _RE_FRACCION.sub(_con_fraccion, str(texto or ""))
    return {f"{a_numero(m):g}" for m in _RE_NUMERO.findall(texto)}


# «GUANTES N 7 1/2» es la talla 7.5, no las cifras 7, 1 y 2.
_RE_FRACCION = re.compile(r"(\d+)\s+(\d)/(\d)\b")


def _con_fraccion(m: re.Match) -> str:
    return _numero(m.group(1), f"{m.group(2)}/{m.group(3)}")


# Las medidas de un nombre, por su unidad: «DEXAMETASONA 8 MG/2 ML» → MG 8 y
# ML 2; «GUANTES N 7 1/2» → talla 7.5. Revisión del 19-10-2026: con una sola
# cifra en común bastaba, y la SOLUCIÓN SALINA 0.9 % de 250 ML caía en la de
# 100 ML (las dos dicen 0.9), los GUANTES 7 1/2 en los de 7 y la DEXAMETASONA
# de 8 MG/2 ML en la de 4 MG/2 ML.
_RE_MEDIDA = re.compile(
    r"(?<![\d.,])(\d+(?:[.,]\d+)?)(\s+\d/\d)?\s*(MCG|MG|GRS|GR|G|ML|CC|U\.?\s?I\.?|%|CM|MM|FR)"
    r"(?![A-Z])"
)
_RE_TALLA = re.compile(r"\bN(?:O|°|º)?\.?\s*(\d+(?:[.,]\d+)?)(\s+\d/\d)?(?![\d/])")
_UNIDAD = {"GR": "G", "GRS": "G", "CC": "ML"}


def _numero(entero: str, fraccion: str | None) -> str:
    n = a_numero(entero)
    if fraccion:
        arriba, abajo = fraccion.split("/")
        n += int(arriba) / int(abajo) if int(abajo) else 0
    return f"{n:g}"


def _medidas(texto: str) -> dict[str, set[str]]:
    """{unidad: cifras} de un nombre (MG, ML, G, UI, %, CM, MM, FR y la talla N)."""
    t = norm_header(texto)
    salida: dict[str, set[str]] = defaultdict(set)
    for m in _RE_MEDIDA.finditer(t):
        unidad = re.sub(r"[.\s]", "", m.group(3))
        salida[_UNIDAD.get(unidad, unidad)].add(_numero(m.group(1), m.group(2)))
    for m in _RE_TALLA.finditer(t):
        salida["N"].add(_numero(m.group(1), m.group(2)))
    return salida


# «CON EPINEFRINA» no es «SIN EPINEFRINA», ni «C/ B» (con balón) «S/ B».
# SIN y CON son palabras vacías para el cruce, así que se miran aparte.
_RE_MARCA = re.compile(r"\b(?:(SIN|CON)\s+|([SC])/\s*)([A-Z]+)")


def _marcas(texto: str) -> set[tuple[str, str]]:
    return {
        ("-" if (m.group(1) or m.group(2)) in ("SIN", "S") else "+", m.group(3))
        for m in _RE_MARCA.finditer(norm_header(texto))
    }


def _otro_producto(axa: str, dgh: str) -> bool:
    """¿Las medidas o las marcas SIN/CON dicen que el servicio del DGH es otro
    producto? Con la misma unidad y otra cifra, sí (250 ML no es 100 ML); una
    unidad que sólo trae uno de los dos nombres no dice nada."""
    m1, m2 = _medidas(axa), _medidas(dgh)
    if any(not (m1[u] & m2[u]) for u in m1.keys() & m2.keys()):
        return True
    return any(
        s1 != s2 and (w1.startswith(w2) or w2.startswith(w1))
        for s1, w1 in _marcas(axa)
        for s2, w2 in _marcas(dgh)
    )


# La primera palabra de estos nombres dice la familia, no el producto: ÁCIDO
# TRANEXÁMICO no es ÁCIDO ACETILSALICÍLICO, ni AGUJA ESPINAL una AGUJA
# HIPODÉRMICA, ni SONDA FOLEY una SONDA NASOGÁSTRICA. Con una de éstas,
# compartir sólo la primera palabra (y una cifra) no confirma el ítem.
_CABEZAS_GENERICAS = frozenset(
    {
        "ACIDO", "SULFATO", "CLORURO", "GLUCONATO", "BICARBONATO", "FOSFATO", "CITRATO",
        "INSULINA", "HEPARINA", "SOLUCION", "DEXTROSA", "VITAMINA", "COMPLEJO", "AGUA",
        "EQUIPO", "AGUJA", "ELECTRODO", "GUANTE", "GUANTES", "SONDA", "CATETER", "APOSITO",
        "SUTURA", "JERINGA", "TUBO", "BOLSA", "CANULA", "GASA", "VENDA", "FILTRO", "FILTROS",
        "CIRCUITO", "EXTENSION", "LLAVE", "MASCARA", "CINTA", "COMPRESA", "TORNILLO",
        "PLACA", "CLAVO", "MALLA", "PROTESIS", "TIRA", "TAPON", "BRAZALETE",
    }
)  # fmt: skip


def _palabras_que_nombran(texto: str, grupo: str = "") -> list[str]:
    """Las palabras que dicen QUÉ es (no cómo viene), en orden."""
    vistas: list[str] = []
    for w in norm_desc(texto).split():
        if w.isdigit() or len(w) < 3 or w in PRESENTACION_DESC:
            continue
        if grupo == GRUPO_MEDICAMENTOS and w in _PRESENTACION_MEDICAMENTO:
            continue
        if any(ch.isdigit() for ch in w):
            continue
        if w not in palabras_desc(w) or w in vistas:
            continue
        vistas.append(w)
    return vistas


def _contiene(palabra: str, palabras: set[str]) -> bool:
    """La palabra está, o una escrita casi igual (ELECTROBISTUR/ELECTROBISTURI)."""
    if palabra in palabras:
        return True
    return any(
        len(palabra) >= 6 and (w.startswith(palabra) or palabra.startswith(w)) and len(w) >= 6
        for w in palabras
    )


def servicios_del_item(
    nombre: str, servicios: dict[str, Servicio], grupo: str = ""
) -> tuple[list[Servicio], bool, list[Servicio]]:
    """(servicios del DGH que son el ítem, ¿es firme?, empatados si no se pudo decidir).

    Pueden ser varios códigos del mismo producto: la DIPIRONA viene con dos,
    los GUANTES con cinco tallas, la CEFAZOLINA en vial y en ampolla.

    1. Manda la primera palabra que nombra (el principio activo o el insumo):
       sin ella no hay cruce. Si alguno de los servicios EMPIEZA por ella, se
       prefieren ésos («AGUJA STIMUPLEX» y no «TAPÓN LIBRE DE AGUJA»).
    2. Si AXA da cifras (50 MG, X500 ML) y el nombre del DGH trae otras, es
       otro producto: TRAMADOL 50 no es el de 100.
    3. Ganan los que comparten más palabras y, a igual, más cifras.

    Es firme si están todas las palabras de AXA, o si queda un solo producto
    que comparte al menos la mitad y además otra palabra, o una cifra con una
    primera palabra que no es genérica (`_CABEZAS_GENERICAS`). Si no es firme,
    no se adivina: los parecidos se devuelven como empatados y el ítem no se
    carga (revisión del 19-10-2026: TRANEXÁMICO caía en el ACETILSALICÍLICO).
    Una medida distinta o una marca SIN/CON opuesta dicen que es otro producto
    (`_otro_producto`).
    """
    nombran = _palabras_que_nombran(nombre, grupo)
    if not nombran:
        return [], False, []
    primera = nombran[0]
    cifras = _cifras(norm_header(nombre))
    candidatos: list[tuple[int, Servicio]] = []
    for s in servicios.values():
        palabras = set(norm_desc(s.descripcion).split())
        if not _contiene(primera, palabras):
            continue
        suyas = _cifras(norm_header(s.descripcion))
        if cifras and suyas and not (cifras & suyas):
            continue
        if _otro_producto(nombre, s.descripcion):
            continue
        comunes = sum(1 for w in nombran if _contiene(w, palabras))
        candidatos.append((comunes, s))
    if not candidatos:
        return [], False, []
    empiezan = [
        (c, s)
        for c, s in candidatos
        if (_palabras_que_nombran(s.descripcion, grupo)[:1] or [""])[0] in (primera,)
        or _contiene(primera, set(_palabras_que_nombran(s.descripcion, grupo)[:1]))
    ]
    if empiezan:
        candidatos = empiezan
    mejor = max(c for c, _ in candidatos)
    elegidos = [s for c, s in candidatos if c == mejor]
    if cifras and len(elegidos) > 1:
        puntos = [(len(cifras & _cifras(norm_header(s.descripcion))), s) for s in elegidos]
        tope = max(p for p, _ in puntos)
        if tope:
            elegidos = [s for p, s in puntos if p == tope]
    productos = {norm_desc(s.descripcion) for s in elegidos}
    todas = mejor == len(nombran)
    generica = len(nombran) == 1 and grupo == GRUPO_MATERIALES and len(productos) > 1
    otra_palabra = mejor >= 2
    con_cifra = bool(cifras & _cifras(norm_header(elegidos[0].descripcion)))
    mitad = len(productos) == 1 and 2 * mejor >= len(nombran)
    firme = (todas and not generica) or (
        mitad and (otra_palabra or (con_cifra and primera not in _CABEZAS_GENERICAS))
    )
    if not firme:
        return [], False, elegidos
    return elegidos, firme, []


def _parecidos(nombre: str, servicios: dict[str, Servicio], grupo: str) -> list[Servicio]:
    """Lo más parecido en la factura a un ítem que no está: mismas cifras y el
    nombre empieza igual (IOHEXOL 300 MG → IOBITRIDOL 300MG/50ML). Sólo como
    pista para el auditor: nunca se carga."""
    nombran = _palabras_que_nombran(nombre, grupo)
    cifras = _cifras(norm_header(nombre))
    if not nombran or not cifras:
        return []
    raiz = nombran[0][:2]
    salida = []
    for s in servicios.values():
        suyas = _palabras_que_nombran(s.descripcion, grupo)
        if suyas and suyas[0][:2] == raiz and cifras & _cifras(norm_header(s.descripcion)):
            salida.append(s)
    return salida[:3]


def glosa_del_item(item: dict, servicio: Servicio) -> tuple[int, str]:
    """(valor, cuenta) de la glosa de un ítem sobre un servicio del DGH.

    MVC: lo facturado menos lo que AXA reconoce por unidad, renglón por renglón
    (un renglón nunca queda negativo). Lo demás (no pertinente, incluido, Art.
    49): el valor completo. Si no se sabe qué objeta AXA, 0: no se carga.
    """
    causa = causa_del_item(item)
    if causa == CAUSA_MVC:
        precio = item.get("reconocido")
        if precio is None:
            return 0, "AXA no dice a qué precio lo reconoce"
        glosa = sum(max(0, x.valor - precio * (x.cantidad or 1)) for x in servicio.lineas)
        return glosa, (
            f"MVC: facturado {a_texto(servicio.facturado)} ({servicio.cantidad} und) menos "
            f"{a_texto(precio)} por unidad que reconoce AXA"
        )
    if not causa:
        return 0, "no se reconoce qué objeta AXA de este ítem"
    return servicio.facturado, "AXA no reconoce el valor completo"


# ─── Textos del reporte ──────────────────────────────────────────────────────

MOTIVO_PEDAZOS = (
    "los {n} renglones de AXA con este mismo texto suman {total}, que es lo que vale "
    "este servicio en el DGH"
)
MOTIVO_HOMOLOGACION = "el SOAT {soat} de AXA es este CUPS (homologación oficial)"
MOTIVO_VALOR = " y el valor cobrado cuadra"
MOTIVO_ITEM = "el ítem que nombra AXA es este servicio"
MOTIVO_EN_LA_CIRUGIA = (
    "el SOAT {soat} es {porque}: en la cuenta de AXA va dentro de la cirugía, que AXA "
    "nombra con el SOAT {destino} (P-80, segundo cargue del 19-10-2026)"
)
MOTIVO_POR_HOMOLOGACION = (
    "el SOAT {soat} es {porque} y AXA no nombra el procedimiento: los pedazos suman el "
    "{dgh} del DGH, que en la homologación oficial es el SOAT {destino}"
)
MOTIVO_SOAT = (
    "el SOAT {soat} que nombra AXA: la cuenta por cobrar de AXA tiene los procedimientos "
    "por el tarifario SOAT (P-80, cargue del 19-10-2026)"
)
AVISO_EMPATE = (
    "AXA no dice cuál de estos servicios es ({cuales}): se puso en {elegidos}. "
    "No se adivina: confirmar antes de subir"
)
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura: confirmar antes de subir"
AVISO_RECOMPLETADO = (
    "el servicio que daba ese valor ya lo ocupa otro cruce: lo completó el bot con otro "
    "servicio de esta factura. Confirmar antes de subir"
)
AVISO_SIN_CONFIRMAR = "cruce sin confirmar por el nombre: confirmar antes de subir"
AVISO_NO_CABE = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: {quien} glosa {total} y {donde} ya no tiene "
    "con qué ({cabe} cupieron en el DGH). Aclarar con AXA"
)
AVISO_NO_CABE_COMPLETAR = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: {quien} glosa {total} y no cupo entero en un solo "
    "servicio de la factura ({cabe} cupieron en el DGH). Aclarar con AXA"
)
AVISO_SIN_DGH = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» no está en el DGH de esta factura{pista}. "
    "Aclarar con AXA"
)
AVISO_ITEM_EMPATE = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» puede ser cualquiera de estos servicios "
    "({cuales}). No se adivina: si es uno de ellos, decirlo y se carga"
)
AVISO_ITEM_DUDOSO = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» se parece a {cuales}, pero el nombre no "
    "lo confirma. No se adivina: si es ése, decirlo y se carga"
)
AVISO_VARIAS_PRESENTACIONES = (
    "AXA no dice la presentación y la factura tiene varias ({cuales}): se cargó en todas. "
    "Confirmar antes de subir"
)
AVISO_ITEM_EN_CERO = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» — {cuenta}: no queda glosa ({cuanto})"
)
AVISO_GRUPO_DE_MAS = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: AXA glosó {total} en {grupo} y los ítems que "
    "nombra dan {items} en el DGH. La diferencia ({resto}) no está en ningún ítem. "
    "Aclarar con AXA"
)
AVISO_SIN_DETALLE = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: AXA glosó {total} en {grupo} sin decir qué "
    "ítems: el archivo no trae la hoja DETALLE ni se pudieron leer del texto"
)
AVISO_GLOSA_CERO = "NO VA EN EL ARCHIVO DE OBJECIONES: la glosa de este renglón es $0"
AVISO_EN_LA_CIRUGIA = (
    "va con el código del procedimiento ({destino}), junto con los demás pedazos de la "
    "cirugía: si DGH contesta «El VALOR OBJECION no puede ser mayor…», el valor de ese "
    "servicio en la cuenta no es el de toda la cirugía"
)
AVISO_SIN_SERVICIO_EN_LA_CUENTA = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: el SOAT {soat} es {porque}, y no se sabe con qué "
    "código tiene la cuenta esa cirugía (AXA no nombra el procedimiento). Decir cuál es y "
    "se carga"
)
AVISO_GLOSA_NEGATIVA = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: la glosa de este renglón es negativa y DGH no "
    "recibe una objeción en negativo. Aclarar con AXA"
)
AVISO_SIN_FACTURA_DGH = "NO VA EN EL ARCHIVO DE OBJECIONES: la factura no está en el export del DGH"
AVISO_SIN_CODIGO = (
    "la causal de AXA no está en la clasificación aprobada (OT-05): falta el "
    "código de glosa (no se inventa)"
)
AVISO_NOTA = "nota de la transcripción: {nota}"
AVISO_DEL_TEXTO = "ítem leído del texto de AXA (no venía en la hoja DETALLE): confirmar"
AVISO_VALOR_COBRADO = (
    "AXA dice cobrado {cobrado} y el DGH tiene {dgh} en este servicio: confirmar el renglón"
)
AVISO_REBAJA = "rebajado en proporción: los ítems daban más de lo que AXA glosó"
AVISO_PARA_CUADRAR = (
    "completado para que el archivo cuadre con lo que glosó AXA ({porque}): puede no ser "
    "un servicio que AXA nombre. Confirmar antes de subir"
)

CLASE_MEDICAMENTO = "MEDICAMENTO"
CLASE_MATERIAL = "MATERIAL"
CLASE_OPF = "OPF"
CLASE_SERVICIO = "SERVICIO"
_ORDEN_DE_CLASES = (CLASE_MEDICAMENTO, CLASE_MATERIAL, CLASE_OPF, CLASE_SERVICIO)


def clase_del_servicio(codigo: str) -> str:
    """Qué es un servicio del DGH por la forma de su código: FMQ/QX material,
    FMO osteosíntesis, «19969105-7» o «1R1005521009100» medicamento; lo demás,
    servicio. Sólo sirve para escoger dónde completar primero."""
    c = str(codigo or "").upper()
    if c.startswith(("FMQ", "QX")):
        return CLASE_MATERIAL
    if c.startswith("FMO"):
        return CLASE_OPF
    if re.fullmatch(r"\d+-\d+", c) or (len(c) >= 12 and c[0].isdigit() and c[1].isalpha()):
        return CLASE_MEDICAMENTO
    return CLASE_SERVICIO


# El grupo de AXA al que pertenece cada clase del DGH: con él sale el código de
# glosa aprobado de lo que se completa ahí (un material lleva el código de los
# materiales, nunca el de los medicamentos). Un SERVICIO no tiene: la cuenta
# por cobrar de AXA lo tiene por el SOAT (P-80), y el código del DGH no sirve.
_GRUPO_DE_LA_CLASE = {
    CLASE_MEDICAMENTO: GRUPO_MEDICAMENTOS,
    CLASE_MATERIAL: GRUPO_MATERIALES,
    CLASE_OPF: GRUPO_MATERIALES,
}
# Las clases donde vale cada código de los ítems: TA0601 en un material o una
# OPF, TA0701 en un medicamento.
_CLASES_DEL_CODIGO: dict[str, set[str]] = defaultdict(set)
for (_grupo, _causa), _codigo in CODIGO_DEL_ITEM.items():
    _CLASES_DEL_CODIGO[_codigo] |= {c for c, g in _GRUPO_DE_LA_CLASE.items() if g == _grupo}


_RANGO = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}


def _juntar(*avisos: str) -> str:
    return " — ".join(a for a in avisos if a)


def _nombre_del_soat(soat: str) -> str:
    nombre = nombre_soat().get(soat, "")
    return f"SOAT {soat} {nombre}".strip()


# ─── Paso 1: lo que cada renglón pide, sin tocar el cupo ─────────────────────
#
# Un «pedido» es un pedazo de glosa que quiere ir a uno de sus candidatos (en
# orden). Una «nota» es algo que va sólo al reporte (lo que no se carga).


def _pedido(o, valor, candidatos, codigo, confianza, motivo, aviso, nombre, texto, unitario=0):
    return {
        "o": o,
        "valor": valor,
        "candidatos": candidatos,
        "codigo": codigo,
        "confianza": confianza,
        "motivo": motivo,
        "aviso": aviso,
        "nombre": nombre,
        "texto": texto,
        "unitario": unitario,
        "completar": False,
    }


def _nota(o, codigo, valor, nombre, servicio, motivo, aviso, texto, unitario=0):
    return {
        "o": o,
        "codigo": codigo,
        "valor": valor,
        "nombre": nombre,
        "servicio": servicio,
        "motivo": motivo,
        "aviso": aviso,
        "texto": texto,
        "unitario": unitario,
    }


def _resolver_solo(o: dict, lineas, servicios) -> tuple[list[Servicio], str, str, str, bool]:
    """(candidatos, confianza, motivo, aviso, ¿es completar?) de un renglón solo."""
    cups = soat_a_cups().get(o["soat"], frozenset())
    suyos = [s for s in servicios.values() if cups and s.cups() & cups]
    motivo_hom = MOTIVO_HOMOLOGACION.format(soat=o["soat"])
    if suyos and o["cobrado"]:
        exactos = [s for s in suyos if _mismo(s.facturado, o["cobrado"])]
        if len(exactos) != 1:
            exactos = [s for s in suyos if any(_mismo(x.valor, o["cobrado"]) for x in s.lineas)]
        if len(exactos) == 1:
            return exactos, "ALTA", motivo_hom + MOTIVO_VALOR, "", False

    nombre = o["descripcion"] or nombre_soat().get(o["soat"], "")
    cruce = resolver_servicio(lineas, descripcion=nombre, valor=o["cobrado"] or o["valor"])
    s = servicios.get(cruce.linea.codigo) if cruce.linea is not None else None
    if s is not None and (not suyos or s in suyos):
        aviso = cruce.aviso
        if (
            o["cobrado"]
            and not _mismo(s.facturado, o["cobrado"])
            and not any(_mismo(x.valor, o["cobrado"]) for x in s.lineas)
        ):
            aviso = _juntar(
                aviso,
                AVISO_VALOR_COBRADO.format(cobrado=a_texto(o["cobrado"]), dgh=a_texto(s.facturado)),
            )
        return [s], cruce.confianza, cruce.motivos, aviso, False
    if len(suyos) == 1:
        return (
            suyos,
            "MEDIA",
            motivo_hom,
            AVISO_VALOR_COBRADO.format(
                cobrado=a_texto(o["cobrado"]), dgh=a_texto(suyos[0].facturado)
            ),
            False,
        )
    if suyos:
        return suyos, "BAJA", motivo_hom, "", False
    # Regla 3: ninguna celda vacía. Se escoge al repartir, con el cupo que
    # quede, el servicio cuyo valor más se acerca a lo cobrado. Nunca un
    # SERVICIO del DGH: en la cuenta de AXA los procedimientos están por el
    # SOAT (P-80), y ese código lo rechaza.
    objetivo = o["cobrado"] or o["valor"]
    todos = sorted(
        (s for s in servicios.values() if clase_del_servicio(s.codigo) != CLASE_SERVICIO),
        key=lambda x: abs(x.facturado - objetivo),
    )
    return todos, "BAJA", "", AVISO_COMPLETADO, True


def _pedazos_de_cirugia(suyas: list[dict], servicios, firmes: set[int]) -> dict[int, tuple]:
    """Renglones de AXA con el MISMO texto que, juntos, son un servicio del DGH.

    AXA parte cada cirugía en cirujano, anestesiólogo, ayudante, sala y
    materiales, y les pone el mismo texto a todos. Si la suma de lo cobrado es
    exactamente lo que vale UN servicio del DGH, son los pedazos de ése. Sólo
    entran los renglones que no se resolvieron solos con certeza (`firmes`):
    así una coincidencia de la suma no le gana a un cruce exacto. Se confirma
    con la homologación (uno de los códigos SOAT es ese CUPS) o con el nombre
    del servicio en la primera cláusula del texto de AXA o en la causal; sin
    eso queda en MEDIA.

    Devuelve {id(renglón): (Servicio, confianza, motivo)}.
    """
    grupos: dict[str, list[dict]] = defaultdict(list)
    for o in suyas:
        if id(o) in firmes or grupo_del_renglon(o) or not o["valor"]:
            continue
        clave = norm_desc(o["observacion"])
        if clave:
            grupos[clave].append(o)
    hom = soat_a_cups()
    salida: dict[int, tuple] = {}
    for rs in grupos.values():
        if len(rs) < 2:
            continue
        total = sum(r["cobrado"] for r in rs)
        if not total:
            continue
        cuadran = [s for s in servicios.values() if _mismo(s.facturado, total)]
        if len(cuadran) != 1:
            continue
        s = cuadran[0]
        objeto = set(_primera_clausula(rs[0]["observacion"]).split()) | set(
            _grande(rs[0]["tipo"]).split()
        )
        por_nombre = any(len(w) >= 6 and w in objeto for w in _palabras_que_nombran(s.descripcion))
        por_hom = any(s.cups() & hom.get(r["soat"], frozenset()) for r in rs)
        confianza = "ALTA" if (por_nombre or por_hom) else "MEDIA"
        motivo = MOTIVO_PEDAZOS.format(n=len(rs), total=a_texto(total))
        for r in rs:
            salida[id(r)] = (s, confianza, motivo)
    return salida


def _equivalente_en_el_dgh(o: dict, solos: dict, pedazos: dict) -> str:
    """Qué servicio del DGH es el renglón de AXA, sólo para el reporte."""
    if id(o) in pedazos:
        s = pedazos[id(o)][0]
    else:
        candidatos, confianza = solos[id(o)][:2] if id(o) in solos else ([], "")
        if confianza not in ("ALTA", "MEDIA") or len(candidatos) != 1:
            return ""
        s = candidatos[0]
    return f"en el DGH es el {s.codigo} {s.descripcion[:50]}"


def _planear_renglon(
    o, lineas, servicios, solos, pedazos, soat_axa=None, destino=None
) -> tuple[list[dict], list[dict]]:
    codigo, _ = codigo_de_glosa(o)
    aviso_codigo = "" if codigo else AVISO_SIN_CODIGO
    nombre = o["descripcion"] or _nombre_del_soat(o["soat"])
    texto = o["observacion"]
    lectura = _juntar(*o.get("avisos_lectura", []))
    if o["valor"] <= 0:
        aviso = AVISO_GLOSA_CERO if not o["valor"] else AVISO_GLOSA_NEGATIVA
        return [], [_nota(o, codigo, o["valor"], nombre, None, "", _juntar(aviso, lectura), texto)]
    if destino is not None:
        # P-80: el procedimiento va con el código SOAT con que lo tiene la
        # cuenta por cobrar (`codigos_en_la_cuenta`). El tope es lo que AXA
        # dice que se cobró por los renglones que van a ese código.
        codigo_cuenta, porque, seguro = destino
        if not codigo_cuenta or soat_axa is None:
            aviso = AVISO_SIN_SERVICIO_EN_LA_CUENTA.format(soat=o["soat"], porque=porque)
            return [], [
                _nota(o, codigo, o["valor"], nombre, None, "", _juntar(aviso, lectura), texto)
            ]
        motivo = _juntar(
            porque or MOTIVO_SOAT.format(soat=o["soat"]),
            _equivalente_en_el_dgh(o, solos, pedazos),
        )
        aviso = AVISO_EN_LA_CIRUGIA.format(destino=codigo_cuenta) if porque else ""
        pedido = _pedido(
            o, o["valor"], [soat_axa], codigo, "ALTA" if seguro else "MEDIA", motivo,
            _juntar(aviso, aviso_codigo, lectura), nombre, texto,
        )  # fmt: skip
        pedido["soat_axa"] = True
        return [pedido], []
    if id(o) in pedazos and pedazos[id(o)][0].codigo in servicios:
        s, confianza, motivo = pedazos[id(o)]
        pedido = _pedido(
            o,
            o["valor"],
            [s],
            codigo,
            confianza,
            motivo,
            _juntar(aviso_codigo, lectura),
            nombre,
            texto,
        )
        pedido["pedazo"] = True
        return [pedido], []
    candidatos, confianza, motivo, aviso, completar = solos[id(o)]
    pedido = _pedido(
        o,
        o["valor"],
        candidatos,
        codigo,
        confianza,
        motivo,
        _juntar(aviso, aviso_codigo, lectura),
        nombre,
        texto,
    )
    pedido["completar"] = completar
    pedido["objetivo"] = o["cobrado"] or o["valor"]
    return [pedido], []


def _repartir_en_proporcion(valores: list[int], total: int) -> list[int]:
    """Rebaja los valores para que sumen `total`, en proporción y sin perder
    ni crear un peso (los pesos de redondeo van a los de mayor fracción, y
    ninguno pasa su valor original)."""
    suma = sum(valores)
    if suma <= total or not suma:
        return list(valores)
    exactos = [v * total / suma for v in valores]
    base = [int(x) for x in exactos]
    falta = total - sum(base)
    orden = sorted(range(len(valores)), key=lambda i: exactos[i] - base[i], reverse=True)
    for i in orden:
        if falta <= 0:
            break
        if base[i] < valores[i]:
            base[i] += 1
            falta -= 1
    return base


def _planear_grupo(o: dict, servicios: dict[str, Servicio]) -> tuple[list[dict], list[dict]]:
    """Un renglón de AXA que junta medicamentos o materiales: ítem por ítem."""
    grupo = grupo_del_renglon(o)
    nombre_grupo = "medicamentos" if grupo == GRUPO_MEDICAMENTOS else "materiales"
    lectura = _juntar(*o.get("avisos_lectura", []))
    pedidos: list[dict] = []
    notas: list[dict] = []
    if o["valor"] <= 0:
        aviso = AVISO_GLOSA_CERO if not o["valor"] else AVISO_GLOSA_NEGATIVA
        return [], [
            _nota(o, "", o["valor"], nombre_grupo.upper(), None, "", _juntar(aviso, lectura),
                  o["observacion"])
        ]  # fmt: skip
    if not o["items"]:
        nota = _nota(
            o, "", o["valor"], f"{nombre_grupo.upper()} (renglón {o['soat']} de AXA)", None, "",
            _juntar(AVISO_SIN_DETALLE.format(total=a_texto(o["valor"]), grupo=nombre_grupo), lectura),
            o["observacion"],
        )  # fmt: skip
        nota["faltante"] = {
            "grupo": grupo,
            "causa": _causa_del_renglon(o),
            "propios": {},
            "preferidos": [],
            "excluidos": set(),
            "porque": f"AXA glosó {a_texto(o['valor'])} en {nombre_grupo} sin decir qué ítems",
        }
        notas.append(nota)
        return pedidos, notas

    for item in o["items"]:
        causa = causa_del_item(item)
        codigo = CODIGO_DEL_ITEM.get((grupo, causa), "")
        texto = item.get("texto") or o["observacion"]
        unitario = item.get("reconocido") or 0
        extra = _juntar(
            AVISO_NOTA.format(nota=item["nota"]) if item.get("nota") else "",
            AVISO_DEL_TEXTO if item.get("de") == "TEXTO" else "",
            item.get("aviso_lectura", ""),
            "" if codigo else AVISO_SIN_CODIGO,
        )
        # El DETALLE del PDF trae el código del hospital (FMO00515): si la
        # factura lo tiene, es ése, sin buscar por el nombre.
        propio = servicios.get(item.get("codigo_dgh") or "")
        if propio is not None:
            suyos, firme, empatados = [propio], True, []
        else:
            suyos, firme, empatados = servicios_del_item(item["item"], servicios, grupo)
        if empatados:
            cuales = ", ".join(f"{s.codigo} {s.descripcion[:40]}" for s in empatados[:6])
            molde = AVISO_ITEM_DUDOSO if len(empatados) == 1 else AVISO_ITEM_EMPATE
            notas.append(
                _nota(o, codigo, 0, item["item"], None, "",
                      _juntar(molde.format(item=item["item"], cuales=cuales), extra),
                      texto, unitario)
            )  # fmt: skip
            continue
        if len({frozenset(_cifras(norm_header(s.descripcion))) for s in suyos}) > 1:
            # BUPIVACAINA, sin más, cae en la de 10 ML y en la pesada de 4 ML.
            extra = _juntar(
                extra,
                AVISO_VARIAS_PRESENTACIONES.format(
                    cuales=", ".join(f"{s.codigo} {s.descripcion[:40]}" for s in suyos[:6])
                ),
            )
        if not suyos:
            pista = _parecidos(item["item"], servicios, grupo)
            pista_txt = (
                "; lo más parecido: "
                + ", ".join(
                    f"{s.codigo} {s.descripcion[:40]} ({a_texto(s.facturado)})" for s in pista
                )
                if pista
                else ""
            )
            notas.append(
                _nota(o, codigo, 0, item["item"], None, "",
                      _juntar(AVISO_SIN_DGH.format(item=item["item"], pista=pista_txt), extra),
                      texto, unitario)
            )  # fmt: skip
            continue
        for s in suyos:
            valor, cuenta = glosa_del_item(item, s)
            if valor <= 0:
                notas.append(
                    _nota(o, codigo, 0, item["item"], s, cuenta,
                          _juntar(AVISO_ITEM_EN_CERO.format(item=item["item"], cuenta=cuenta,
                                                            cuanto=f"facturado {a_texto(s.facturado)}"),
                                  extra),
                          texto, unitario)
                )  # fmt: skip
                continue
            confianza = "ALTA" if firme else "MEDIA"
            aviso = _juntar("" if firme else AVISO_SIN_CONFIRMAR, extra)
            pedido = _pedido(o, valor, [s], codigo, confianza, f"{MOTIVO_ITEM}; {cuenta}", aviso,
                             item["item"], texto, unitario)  # fmt: skip
            pedido["causa"] = causa
            pedidos.append(pedido)

    # Lo que dan los ítems nunca pasa lo que AXA glosó en el grupo: si pasa,
    # se rebaja en proporción, sin perder ni crear un peso.
    suma = sum(p["valor"] for p in pedidos)
    if suma > o["valor"]:
        nuevos = _repartir_en_proporcion([p["valor"] for p in pedidos], o["valor"])
        for p, v in zip(pedidos, nuevos):
            p["valor"] = v
            p["aviso"] = _juntar(p["aviso"], AVISO_REBAJA)
        pedidos = [p for p in pedidos if p["valor"] > 0]
    resto = o["valor"] - sum(p["valor"] for p in pedidos)
    if resto > 0:
        nota = _nota(
            o, "", resto, f"{nombre_grupo.upper()} (renglón {o['soat']} de AXA)", None, "",
            _juntar(
                AVISO_GRUPO_DE_MAS.format(
                    total=a_texto(o["valor"]), grupo=nombre_grupo,
                    items=a_texto(o["valor"] - resto), resto=a_texto(resto),
                ),
                lectura,
            ),
            o["observacion"],
        )  # fmt: skip
        nota["faltante"] = {
            "grupo": grupo,
            "causa": _causa_dominante(pedidos) or _causa_del_renglon(o),
            # Un ítem que AXA nombra conserva su propio código.
            "propios": {p["candidatos"][0].codigo: p["codigo"] for p in pedidos if p["codigo"]},
            "preferidos": [p["candidatos"][0] for p in pedidos],
            # Lo que AXA nombró y no queda glosa (lo reconoce a un precio mayor)
            # o no se sabe qué objeta: ahí no se completa, sería contradecirla.
            "excluidos": {n["servicio"].codigo for n in notas if n["servicio"] is not None},
            "porque": f"AXA glosó {a_texto(o['valor'])} en {nombre_grupo} y los ítems que "
            f"nombra dan {a_texto(o['valor'] - resto)}",
        }
        notas.append(nota)
    return pedidos, notas


def _causa_del_renglon(o: dict) -> str:
    """La causa que dice el propio renglón de grupo (la causal de trabajo o el
    texto de AXA), para lo que no está en ningún ítem."""
    return causa_del_item({"que": o.get("tipo"), "referencia": "", "texto": o.get("observacion")})


def _causa_dominante(pedidos: list[dict]) -> str:
    """La causa que más plata lleva entre los ítems del grupo: con ella sale el
    código de lo que se completa (TA0701 en un medicamento, TA0601 en un
    material, si es MVC). Sin ítems con causa, «»."""
    plata: dict[str, int] = defaultdict(int)
    for p in pedidos:
        if p.get("causa"):
            plata[p["causa"]] += p["valor"]
    return max(plata, key=lambda c: plata[c]) if plata else ""


def _codigo_para_completar(f: dict, s: Servicio) -> str:
    """El código de glosa aprobado de lo que se completa en el servicio `s`, o
    «» si no hay uno (y entonces ahí no se completa).

    Un ítem que AXA nombra conserva su código. Lo demás lleva el de su clase
    con la causa del faltante: el resto de un MVC de medicamentos que cae en un
    material va con TA0601 (MVC de materiales), no con TA0701. Un renglón suelto
    (sin causa de ítem) sólo se completa en su misma clase y con su código.
    """
    if s.codigo in f["excluidos"]:
        return ""
    if s.codigo in f["propios"]:
        return f["propios"][s.codigo]
    clase = clase_del_servicio(s.codigo)
    if f["causa"]:
        return CODIGO_DEL_ITEM.get((_GRUPO_DE_LA_CLASE.get(clase, ""), f["causa"]), "")
    validas = _CLASES_DEL_CODIGO.get(f["codigo"], {f["clase"]}) - {CLASE_SERVICIO}
    return f["codigo"] if f["codigo"] and clase in validas else ""


# ─── Paso 2: el cupo, de lo más seguro a lo menos ────────────────────────────


def _asignar(pedido: dict) -> tuple[list[tuple[Servicio, int]], int]:
    """Pone el pedido en sus candidatos sin pasar el cupo de ninguno.

    Un pedido de completar (regla 3) va a UN solo servicio: el primero de su
    lista que tenga cupo para todo, o el de más cupo.
    """
    valor = pedido["valor"]
    candidatos = pedido["candidatos"]
    if pedido["completar"]:
        entero = next((s for s in candidatos if s.libre >= valor), None)
        candidatos = [entero] if entero else sorted(candidatos, key=lambda s: -s.libre)[:1]
    puestos: list[tuple[Servicio, int]] = []
    resto = valor
    for s in candidatos:
        if resto <= 0:
            break
        cabe = min(resto, s.libre)
        if cabe <= 0:
            continue
        s.usado += cabe
        puestos.append((s, cabe))
        resto -= cabe
    return puestos, resto


def _fila(
    o: dict,
    fecha: _dt.datetime,
    codigo: str,
    servicio: Servicio,
    valor: int,
    nombre: str,
    texto: str,
) -> dict:
    return {
        "CDCONSEC": "",
        "CDFECDOC": fecha,
        "CRNCXC": o["cxc"],
        "CROFECOBJ": fecha,
        "CROREFERE": "",
        "CROOBSERV": "",
        "CROCLAOBJ": CROCLAOBJ_CONST,
        "CRNCLAOBJ": "",
        "GENUSUARIO4": GENUSUARIO4_CONST,
        "CRNCONOBJ": codigo,
        "SLNSERPRO": servicio.codigo,
        "IDRIPS": "",
        "CTNCENCOS": "",
        "CROVALOBJ": valor,
        "CRDOBSERV": construir_crdobserv(codigo, nombre, texto, valor),
        "CROTIPOBJ": 0,
    }


def _rastro(
    o, codigo, valor, nombre, servicio, confianza, motivos, aviso, texto, unitario=0
) -> dict:
    """Una fila del reporte de cruce (la de los demás bots)."""
    if confianza in ("MEDIA", "BAJA") and not aviso:
        # Lo que no es seguro siempre va a REVISAR, con su porqué.
        aviso = AVISO_SIN_CONFIRMAR
    linea = servicio.lineas[0] if servicio is not None and servicio.lineas else None
    return traza(
        factura=o["cxc"],
        codigo_objecion=codigo,
        valor=valor,
        cod_entidad=o["soat"],
        desc_entidad=nombre,
        unitario_entidad=unitario,
        observacion=texto,
        cruce=Cruce(linea=linea, confianza=confianza, motivos=motivos, aviso=aviso),
    )


def _servicio_soat(soat: str) -> Servicio:
    """Un código SOAT de la cuenta por cobrar de AXA, como servicio. Vale lo que
    AXA dice que se cobró por los renglones que van a él (se suma afuera)."""
    s = Servicio(soat)
    s.lineas.append(LineaDgh(soat, _nombre_del_soat(soat), "", "", "", "", "", 1, 0))
    return s


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict | None = None,
    trazas: list[dict] | None = None,
    avisos: list[str] | None = None,
    cuadrar: bool = True,
    rechazados: dict[str, set[str]] | None = None,
    cuentas: dict[str, dict] | None = None,
) -> list[dict]:
    """Los renglones del formato OBJECIONES.

    Tres pasos: (1) lo que pide cada renglón de AXA, sin tocar el cupo; (2) el
    cupo de cada servicio, primero para lo seguro (ALTA), después MEDIA y al
    final lo que se completa (BAJA); (3) las filas, en el orden del archivo de
    AXA. Lo que no cabe en el DGH no se carga: va al reporte con su motivo y a
    `avisos`.

    Los procedimientos van con el código SOAT que nombra AXA
    (`va_con_codigo_soat`); los medicamentos, materiales y OPF, con el del DGH,
    sin los códigos que DGH ya dijo que no sirven en esa factura (`rechazados`,
    de `leer_rechazados`).

    `cuentas` es lo que se sabe de la cuenta de AXA en DGH, por factura:
    {"items": la factura de la entidad (`leer_factura_dgh`), "topes": lo que
    DGH contestó al grabar (`topes_al_grabar`)}. Con ella,
    un código que no está en la factura no se usa, y ningún servicio recibe
    más de su tope (`ajustar_a_la_cuenta`).
    """
    servicios_dgh = servicios_dgh or {}
    rechazados = rechazados or {}
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for o in objeciones:
        por_factura[o["cxc"]].append(o)

    planes: list[tuple[dict, list[dict], list[dict]]] = []  # (o, pedidos, notas)
    servicios_por_factura: dict[str, dict[str, Servicio]] = {}
    for cxc, suyas in por_factura.items():
        todas = servicios_dgh.get(cxc, [])
        del_dgh = servicios_de_la_factura(todas)
        # Lo que se puede escribir con el código del DGH: lo que DGH no haya
        # rechazado en esta factura. Un procedimiento no llega acá (va con su
        # SOAT), y lo que se completa nunca cae en un SERVICIO del DGH
        # (`_codigo_para_completar`).
        fuera = rechazados.get(cxc, set())
        cuenta = (cuentas or {}).get(cxc)
        items = cuenta["items"] if cuenta else None
        servicios = {
            c: s for c, s in del_dgh.items() if c not in fuera and (items is None or c in items)
        }
        if cuenta:
            # El servicio, como lo tiene la cuenta de AXA: el VR ENT y el tope.
            for c, s in servicios.items():
                ajustar_a_la_cuenta(s, items[c], cuenta.get("topes", {}).get(c))
        lineas = [x for x in todas if x.codigo in servicios]
        servicios_por_factura[cxc] = servicios
        destinos = codigos_en_la_cuenta(suyas, todas, fuera, set(items) if items else None)
        soat_axa: dict[str, Servicio] = {}
        for o in suyas:
            codigo_cuenta = destinos.get(id(o), ("",))[0]
            if codigo_cuenta:
                s = soat_axa.get(codigo_cuenta) or soat_axa.setdefault(
                    codigo_cuenta, _servicio_soat(codigo_cuenta)
                )
                s.valor += max(0, o["cobrado"] or o["valor"])
        if cuenta:
            for c, s in soat_axa.items():
                ajustar_a_la_cuenta(s, items[c], cuenta.get("topes", {}).get(c))
        if not todas:
            for o in suyas:
                codigo, _ = codigo_de_glosa(o)
                nombre = o["descripcion"] or _nombre_del_soat(o["soat"])
                planes.append(
                    (
                        o,
                        [],
                        [
                            _nota(
                                o,
                                codigo,
                                o["valor"],
                                nombre,
                                None,
                                "",
                                AVISO_SIN_FACTURA_DGH,
                                o["observacion"],
                            )
                        ],
                    )
                )
            continue
        solos: dict[int, tuple] = {}
        firmes: set[int] = set()
        for o in suyas:
            if grupo_del_renglon(o) and (o["items"] or not o["descripcion"]):
                continue
            if id(o) in destinos:
                # Sólo para el reporte: qué servicio del DGH es.
                solos[id(o)] = _resolver_solo(o, todas, del_dgh)
            else:
                solos[id(o)] = _resolver_solo(o, lineas, servicios)
            if solos[id(o)][1] == "ALTA":
                firmes.add(id(o))
        pedazos = _pedazos_de_cirugia(suyas, del_dgh, firmes)
        for o in suyas:
            if id(o) in solos:
                destino = destinos.get(id(o))
                pedidos, notas = _planear_renglon(
                    o, lineas, servicios, solos, pedazos,
                    soat_axa.get(destino[0]) if destino else None, destino,
                )  # fmt: skip
            else:
                pedidos, notas = _planear_grupo(o, servicios)
            planes.append((o, pedidos, notas))

    # Paso 2: el cupo, de lo más seguro a lo menos (y en el orden del archivo).
    # Los pedazos de una cirugía van detrás de lo que cruzó solo con certeza:
    # una coincidencia de la suma no le quita el servicio a un cruce exacto.
    todos = [p for _, pedidos, _ in planes for p in pedidos]

    def rango(i: int) -> tuple[float, int]:
        p = todos[i]
        return _RANGO.get(p["confianza"], 2) + (0.5 if p.get("pedazo") else 0), i

    puestos: dict[int, tuple[list, int]] = {}
    recompletados: dict[int, list[tuple[Servicio, int]]] = {}
    for i in sorted(range(len(todos)), key=rango):
        p = todos[i]
        colocados, resto = _asignar(p)
        if resto > 0 and p.get("objetivo") and p["confianza"] != "ALTA" and not p["completar"]:
            # Un cruce que no era seguro y cuyo servicio ya lo ocupó otro: era
            # otro servicio. Regla 3: se completa con uno de la factura que
            # tenga cupo y donde su código valga, marcado, en vez de dejar la
            # plata por fuera.
            clase = clase_del_servicio(p["candidatos"][0].codigo) if p["candidatos"] else ""
            validas = _CLASES_DEL_CODIGO.get(p["codigo"], {clase}) - {CLASE_SERVICIO}
            otros = sorted(
                (
                    s
                    for s in servicios_por_factura[p["o"]["cxc"]].values()
                    if clase_del_servicio(s.codigo) in validas
                ),
                key=lambda s, obj=p["objetivo"]: abs(s.facturado - obj),
            )
            otros_puestos, resto = _asignar(
                {"valor": resto, "candidatos": otros, "completar": True}
            )
            recompletados[id(p)] = otros_puestos
        puestos[id(p)] = (colocados, resto)

    # Paso 2b (19-10-2026, pedido de Yesid: «la glosa está por $23.595.888 y el
    # archivo da menos»): lo que no cupo se completa con servicios de la misma
    # factura que tengan cupo, para que el archivo cuadre con lo que glosó AXA.
    # Nunca se pasa el cupo de un servicio ni se infla un renglón; va en BAJA y
    # a REVISAR. Cada servicio lleva el código aprobado de SU clase
    # (`_codigo_para_completar`), y donde no hay uno no se completa. Dos
    # vueltas: primero cada faltante en sus propios ítems y en su clase
    # (medicamentos con medicamentos), y sólo después en los demás suministros,
    # para que un grupo no le quite el cupo al otro.
    completados: dict[int, tuple[list[tuple[Servicio, int, str]], int]] = {}
    if cuadrar:
        faltantes: list[dict] = []
        for o, pedidos, notas in planes:
            servicios = servicios_por_factura.get(o["cxc"], {})
            if not servicios:
                continue
            for p in pedidos:
                _, resto = puestos[id(p)]
                if resto > 0 and not p.get("soat_axa"):
                    clase = clase_del_servicio(p["candidatos"][0].codigo) if p["candidatos"] else ""
                    faltantes.append(
                        {
                            "clave": id(p),
                            "cxc": o["cxc"],
                            "valor": resto,
                            "preferidos": list(p["candidatos"]),
                            "clase": clase,
                            "servicios": servicios,
                            "causa": p.get("causa", ""),
                            "codigo": p["codigo"],
                            "propios": {s.codigo: p["codigo"] for s in p["candidatos"]},
                            "excluidos": set(),
                        }
                    )
            for n in notas:
                f = n.get("faltante")
                if f and n["valor"] > 0 and f["causa"]:
                    clase = (
                        CLASE_MEDICAMENTO if f["grupo"] == GRUPO_MEDICAMENTOS else CLASE_MATERIAL
                    )
                    faltantes.append(
                        {
                            **f,
                            "clave": id(n),
                            "cxc": o["cxc"],
                            "valor": n["valor"],
                            "preferidos": list(f["preferidos"]),
                            "clase": clase,
                            "servicios": servicios,
                            "codigo": "",
                        }
                    )

        # Donde AXA nombró el ítem y dijo que no queda glosa (o no se sabe qué
        # objeta) no se completa, venga de donde venga el resto: el de los
        # materiales tampoco cae en el TRAMADOL 100 que AXA reconoce completo.
        excluidos_de: dict[str, set[str]] = defaultdict(set)
        for o, _, notas in planes:
            for n in notas:
                if n["servicio"] is not None:
                    excluidos_de[o["cxc"]].add(n["servicio"].codigo)
        for f in faltantes:
            f["excluidos"] = set(f["excluidos"]) | excluidos_de[f["cxc"]]

        def poner(f: dict, candidatos: list[Servicio], valor: int):
            vale = [(s, c) for s in candidatos if (c := _codigo_para_completar(f, s))]
            puestos_f, resto = _asignar(
                {"valor": valor, "candidatos": [s for s, _ in vale], "completar": False}
            )
            codigo_de = {s.codigo: c for s, c in vale}
            return [(s, v, codigo_de[s.codigo]) for s, v in puestos_f], resto

        def por_cupo(servicios, clase):
            return sorted(
                (s for s in servicios.values() if clase_del_servicio(s.codigo) == clase),
                key=lambda s: -s.libre,
            )

        for f in faltantes:
            candidatos = f["preferidos"] + [
                s for s in por_cupo(f["servicios"], f["clase"]) if s not in f["preferidos"]
            ]
            completados[f["clave"]] = poner(f, candidatos, f["valor"])
        for f in faltantes:
            ya, resto = completados[f["clave"]]
            if resto <= 0:
                continue
            otras = [c for c in _ORDEN_DE_CLASES if c not in (f["clase"], CLASE_SERVICIO)]
            candidatos = [s for c in otras for s in por_cupo(f["servicios"], c)]
            mas, resto = poner(f, candidatos, resto)
            completados[f["clave"]] = (ya + mas, resto)

    # Paso 3: las filas y el reporte, en el orden del archivo de AXA.
    filas: list[dict] = []
    rastros: list[dict] = []
    for o, pedidos, notas in planes:
        for p in pedidos:
            colocados, resto = puestos[id(p)]
            aviso = p["aviso"]
            confianza = p["confianza"]
            if len(p["candidatos"]) > 1 and not p["completar"] and colocados:
                aviso = _juntar(
                    aviso,
                    AVISO_EMPATE.format(
                        cuales=", ".join(
                            f"{s.codigo} {s.descripcion[:40]}" for s in p["candidatos"][:6]
                        ),
                        elegidos=", ".join(s.codigo for s, _ in colocados),
                    ),
                )
                confianza = "BAJA"
            for s, valor in colocados:
                filas.append(_fila(o, fecha, p["codigo"], s, valor, p["nombre"], p["texto"]))
                rastros.append(
                    _rastro(
                        o,
                        p["codigo"],
                        valor,
                        p["nombre"],
                        s,
                        confianza,
                        p["motivo"],
                        aviso,
                        p["texto"],
                        p["unitario"],
                    )
                )
            for s, valor in recompletados.get(id(p), []):
                filas.append(_fila(o, fecha, p["codigo"], s, valor, p["nombre"], p["texto"]))
                rastros.append(
                    _rastro(o, p["codigo"], valor, p["nombre"], s, "BAJA", "",
                            _juntar(AVISO_RECOMPLETADO, p["aviso"]), p["texto"], p["unitario"])
                )  # fmt: skip
            if id(p) in completados:
                extra, resto = completados[id(p)]
                porque = (
                    f"«{p['nombre']}» glosa {a_texto(p['valor'])} y su servicio no tiene con qué"
                )
                for s, valor, codigo in extra:
                    filas.append(_fila(o, fecha, codigo, s, valor, p["nombre"], p["texto"]))
                    rastros.append(
                        _rastro(o, codigo, valor, p["nombre"], s, "BAJA", "",
                                AVISO_PARA_CUADRAR.format(porque=porque), p["texto"], p["unitario"])
                    )  # fmt: skip
            if resto > 0:
                quien = "AXA" if p["nombre"] == o["descripcion"] else f"«{p['nombre']}»"
                if p["completar"]:
                    aviso_fuera = AVISO_NO_CABE_COMPLETAR.format(
                        quien=quien, total=a_texto(p["valor"]), cabe=a_texto(p["valor"] - resto)
                    )
                else:
                    if len(p["candidatos"]) == 1:
                        donde = f"el servicio {p['candidatos'][0].codigo}"
                    else:
                        donde = "ninguno de los servicios que le corresponden"
                    aviso_fuera = AVISO_NO_CABE.format(
                        quien=quien, total=a_texto(p["valor"]), donde=donde,
                        cabe=a_texto(p["valor"] - resto),
                    )  # fmt: skip
                rastros.append(
                    _rastro(o, p["codigo"], resto, p["nombre"], None, "SIN CRUCE", p["motivo"],
                            aviso_fuera, p["texto"], p["unitario"])
                )  # fmt: skip
        for n in notas:
            if id(n) in completados:
                extra, resto = completados[id(n)]
                f = n["faltante"]
                # CRDOBSERV corto: el texto entero del grupo pasa de 2.000
                # caracteres y no se sabe cuánto acepta DGH (P-14).
                texto = f"{f['porque']}: se completa en este servicio para cuadrar con la glosa"
                for s, valor, codigo in extra:
                    filas.append(_fila(o, fecha, codigo, s, valor, n["nombre"], texto))
                    rastros.append(
                        _rastro(o, codigo, valor, n["nombre"], s, "BAJA", "",
                                AVISO_PARA_CUADRAR.format(porque=f["porque"]), n["texto"])
                    )  # fmt: skip
                if resto <= 0:
                    continue
                n = {**n, "valor": resto}
            rastros.append(
                _rastro(o, n["codigo"], n["valor"], n["nombre"], n["servicio"], "SIN CRUCE",
                        n["motivo"], n["aviso"], n["texto"], n["unitario"])
            )  # fmt: skip

    # CROTIPOBJ por factura, con los códigos que quedaron escritos.
    codigos: dict[str, set[str]] = defaultdict(set)
    for f in filas:
        if f["CRNCONOBJ"]:
            codigos[f["CRNCXC"]].add(f["CRNCONOBJ"])
    for f in filas:
        f["CROTIPOBJ"] = crotipobj_factura(codigos[f["CRNCXC"]])

    # CDCONSEC: el mismo número para toda la factura, de 1 a N.
    consec: dict[str, int] = {}
    for f in filas:
        consec.setdefault(f["CRNCXC"], len(consec) + 1)
        f["CDCONSEC"] = str(consec[f["CRNCXC"]])

    if trazas is not None:
        trazas.extend(rastros)
    if avisos is not None:
        avisos.extend(avisos_del_lote(objeciones, filas, rastros, servicios_dgh, cuentas))
    return filas


# ─── Avisos del lote ─────────────────────────────────────────────────────────


def avisos_del_lote(
    objeciones: list[dict],
    filas: list[dict],
    rastros: list[dict],
    servicios_dgh: dict | None = None,
    cuentas: dict[str, dict] | None = None,
) -> list[str]:
    """Lo que el auditor tiene que ver antes de subir, con la cifra."""
    avisos: list[str] = []
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for o in objeciones:
        por_factura[o["cxc"]].append(o)
    cargado: dict[str, int] = defaultdict(int)
    for f in filas:
        cargado[f["CRNCXC"]] += int(f["CROVALOBJ"] or 0)
    for cxc, suyas in sorted(por_factura.items()):
        glosado = sum(o["valor"] for o in suyas)
        va = cargado.get(cxc, 0)
        if va == glosado:
            avisos.append(
                f"{cxc}: AXA glosó {a_texto(glosado)} y el archivo lo carga completo: cuadra."
            )
            completado = sum(
                t["valor"]
                for t in rastros
                if t["factura"] == cxc
                and t["aviso"].startswith("completado para que el archivo cuadre")
            )
            if completado:
                avisos.append(
                    f"{cxc}: de eso, {a_texto(completado)} se completaron en servicios de la "
                    "factura con cupo, porque AXA glosa más de lo que el DGH tiene en lo que AXA "
                    "nombra. Van en BAJA, en la hoja REVISAR: confirmar antes de subir."
                )
        else:
            fuera = [
                t
                for t in rastros
                if t["factura"] == cxc and t["confianza"] == "SIN CRUCE" and t["valor"]
            ]
            desglose = "; ".join(f"{t['desc_entidad']}: {a_texto(t['valor'])}" for t in fuera[:6])
            avisos.append(
                f"{cxc}: AXA glosó {a_texto(glosado)} y el archivo carga {a_texto(va)}. "
                f"NO CUADRA por {a_texto(glosado - va)}: es lo que AXA objeta y el DGH no "
                f"tiene en los servicios que AXA nombra ({desglose}). Está en la hoja REVISAR "
                "con «NO VA EN EL ARCHIVO». Se aclara con AXA; no se infla otro renglón."
            )
        lineas = (servicios_dgh or {}).get(cxc, [])
        facturado = sum(x.valor for x in lineas)
        valor_factura = next((o["valor_factura"] for o in suyas if o["valor_factura"]), 0)
        cuenta = (cuentas or {}).get(cxc)
        if cuenta:
            items = cuenta["items"]
            vr_ent = sum(d["ent"] for d in items.values())
            if valor_factura and not _mismo(vr_ent, valor_factura):
                avisos.append(
                    f"{cxc}: la factura de DGH que se pasó suma {a_texto(vr_ent)} para la "
                    f"entidad y AXA dice que la factura vale {a_texto(valor_factura)}: ¿es la "
                    "factura correcta?"
                )
            # Los procedimientos están en la factura por su SOAT: se cuentan
            # sólo los medicamentos, materiales y OPF que no son de AXA.
            fuera = sorted(
                {x.codigo for x in lineas if clase_del_servicio(x.codigo) != CLASE_SERVICIO}
                - set(cuenta["items"])
            )
            topados = len(cuenta.get("topes", {}))
            avisos.append(
                f"{cxc}: cada servicio se topó con lo que AXA paga por él en la factura de DGH "
                f"({a_texto(vr_ent)} en total, VR ENT)"
                + (f", y {topados} con lo que DGH dijo al grabar" if topados else "")
                + f". {len(fuera)} medicamento(s) y material(es) del export no son de la "
                "cuenta de AXA y no se usan."
                + (" Lo que no cupo es lo que dice NO CUADRA." if va < glosado else "")
            )
        elif lineas and valor_factura and not _mismo(facturado, valor_factura):
            avisos.append(
                f"{cxc}: el export del DGH suma {a_texto(facturado)} y AXA dice que la factura "
                f"vale {a_texto(valor_factura)}. El tope de cada renglón se midió con el export; "
                "DGH lo mide con lo que paga la entidad (VR ENT). Si el cargue dice «El VALOR "
                "OBJECION no puede ser mayor al valor del servicio», es eso: mirar el VR ENT de "
                "ese servicio en DGH."
            )
        for o in suyas:
            if o["cobrado"] and o["valor"] and o["cobrado"] - o["liquidado"] != o["valor"]:
                avisos.append(
                    f"{cxc} fila {o['fila_excel']} (SOAT {o['soat']}): cobrado "
                    f"{a_texto(o['cobrado'])} menos liquidado {a_texto(o['liquidado'])} no da "
                    f"la glosa {a_texto(o['valor'])}. Se carga la glosa tal cual."
                )
            for a in o.get("avisos_lectura") or []:
                avisos.append(f"{cxc} fila {o['fila_excel']}: {a}.")
    del_pdf = [i for o in objeciones for i in o.get("huerfanos", []) if i.get("de") == "PDF"]
    if del_pdf:
        avisos.append(
            f"{len(del_pdf)} ítem(s) objetado(s) del DETALLE del PDF no tienen un renglón "
            "objetado de AXA que diga «VISUALIZAR DETALLE …» con su referencia: "
            + ", ".join(f"«{i['item']}» ({i['codigo_dgh']})" for i in del_pdf[:6])
            + ". No se cargaron: mirar el PDF."
        )
    huerfanos = [i for o in objeciones for i in o.get("huerfanos", []) if i.get("de") != "PDF"]
    if huerfanos:
        avisos.append(
            f"{len(huerfanos)} ítem(s) de la hoja DETALLE no se pudieron pegar a un renglón de "
            "la hoja GLOSA (la línea no cuadra y hay más de un renglón posible): "
            + ", ".join(f"«{i['item']}» (línea {i['linea']})" for i in huerfanos[:6])
            + ". No se cargaron: corregir la línea en la hoja DETALLE."
        )
    sin_codigo = sum(1 for f in filas if not f["CRNCONOBJ"])
    if sin_codigo:
        avisos.append(
            f"{sin_codigo} renglón(es) sin código de glosa: la causal de AXA no está en la "
            "clasificación aprobada (OT-05). DGH los rechaza así: falta el código."
        )
    if filas:
        avisos.append(
            "Los códigos de glosa no los manda AXA: salen de la clasificación por causal que "
            "aprobó Yesid (OT-05: 19-10, 25-11 y 28-11-2026; ver la hoja CRUCE)."
        )
        avisos.append(
            "SLNSERPRO: los procedimientos van con el código SOAT que nombra AXA (los "
            "honorarios y la sala por grupo quirúrgico, con el código del procedimiento de su "
            "cirugía), y los medicamentos, materiales y OPF con el del DGH. Así lo pidieron "
            "los dos cargues del 19-10-2026 (P-80)."
        )
    return avisos


def lineas_para_verificar(
    objeciones: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]],
    rechazados: dict[str, set[str]] | None = None,
) -> dict[str, list[LineaDgh]]:
    """El export del DGH más los códigos SOAT de la cuenta de AXA, por factura.

    Para revisar el archivo terminado (`verificar_reglas`, `avisos_de_valor`):
    un código SOAT de un procedimiento no está en el export, pero tampoco es
    inventado — es el que AXA nombra para esa factura (`codigos_en_la_cuenta`,
    lo mismo que usa `construir_filas`). Vale lo que AXA dice que se cobró por
    los renglones que van a él. No cambia `servicios_dgh`: devuelve listas
    nuevas.
    """
    salida = {cxc: list(lineas) for cxc, lineas in servicios_dgh.items()}
    cobrado: dict[tuple[str, str], int] = defaultdict(int)
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for o in objeciones:
        por_factura[o["cxc"]].append(o)
    for cxc, suyas in por_factura.items():
        destinos = codigos_en_la_cuenta(
            suyas, servicios_dgh.get(cxc, []), (rechazados or {}).get(cxc, set())
        )
        for o in suyas:
            codigo_cuenta = destinos.get(id(o), ("",))[0]
            if codigo_cuenta:
                cobrado[(cxc, codigo_cuenta)] += max(0, o["cobrado"] or o["valor"])
    for (cxc, soat), valor in cobrado.items():
        salida.setdefault(cxc, []).append(
            LineaDgh(soat, _nombre_del_soat(soat), "", "", "", "", "", 1, valor)
        )
    return salida


# ─── Escritura ───────────────────────────────────────────────────────────────


def escribir_objeciones(filas: list[dict], salida: Path) -> None:
    """Un .xlsx con hoja OBJECIONES y las 16 columnas del formato."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"
    fill_hdr = PatternFill("solid", fgColor="1F4E78")
    font_hdr = Font(bold=True, color="FFFFFF")
    for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
        c = ws.cell(row=1, column=col, value=nombre)
        c.fill = fill_hdr
        c.font = font_hdr

    for i, fila in enumerate(filas, start=2):
        for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
            celda = ws.cell(row=i, column=col, value=fila.get(nombre))
            celda.number_format = FORMATOS[nombre]

    ws.freeze_panes = "A2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (usá YYYY-MM-DD, p. ej. 2026-10-19)", texto)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--entrada",
        type=Path,
        nargs="+",
        required=True,
        help="Glosa de AXA: la(s) liquidación(es) en PDF o el Excel de la hoja GLOSA",
    )
    ap.add_argument("--hoja", default=None, help="Hoja de la glosa (por defecto la hoja GLOSA)")
    ap.add_argument("--salida", type=Path, required=True, help="Archivo OBJECIONES .xlsx")
    ap.add_argument(
        "--consolidado",
        action="store_true",
        help="Se acepta por compatibilidad con los demás bots: siempre sale un solo Excel",
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        required=True,
        help="Export de servicios facturados del DGH: sin él no hay de dónde sacar SLNSERPRO",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="Excel de trabajo con el detalle del cruce (hojas CRUCE, REVISAR y RESUMEN)",
    )
    ap.add_argument(
        "--no-cuadrar",
        action="store_true",
        help="No completa con otros servicios lo que AXA glosa de más: lo deja como NO CUADRA",
    )
    ap.add_argument(
        "--errores",
        type=Path,
        nargs="+",
        default=[],
        help="Archivo(s) de errores de DGH de un cargue anterior (el OBJECIONES con la columna "
        "MensajeValidacion): los códigos que DGH dijo que no están en la cuenta, o que no "
        "se pueden escoger, no se vuelven a usar en esa factura",
    )
    ap.add_argument(
        "--factura-dgh",
        type=Path,
        nargs="+",
        default=[],
        help="La factura de la entidad en DGH (FCRPFacturaEntidad, exportada a Excel), una por "
        "factura: lo que AXA paga por cada servicio (VR ENT). Lo que no está ahí no se usa",
    )
    ap.add_argument(
        "--errores-al-grabar",
        type=Path,
        nargs=2,
        action="append",
        default=[],
        metavar=("VALIDACIONIMPORTACION", "SUBIDO"),
        help="Los errores al GRABAR en DGH (la hoja VALIDACIONIMPORTACION) y el OBJECIONES que se "
        "subió. Con la factura de DGH se sabe a qué servicio le toca cada error; si DGH rechazó "
        "algo que cabía en lo que AXA paga, ese servicio queda topado ahí. Se puede repetir",
    )
    ap.add_argument("--fecha", default=None, help="Fecha de la objeción (YYYY-MM-DD)")
    ap.add_argument("--log", type=Path, default=None, help="Guarda un log adicional a archivo")
    args = ap.parse_args(argv)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=handlers
    )

    for ruta, que in (
        *((r, "la glosa de AXA") for r in args.entrada),
        (args.servicios_dgh, "el export del DGH"),
    ):
        if not ruta.is_file():
            logger.error("No existe %s: %s", que, ruta)
            return 1
    pdfs = [r for r in args.entrada if r.suffix.lower() == ".pdf"]
    if (pdfs and len(pdfs) != len(args.entrada)) or (not pdfs and len(args.entrada) > 1):
        logger.error("Pase las liquidaciones de AXA en PDF o UN Excel de la hoja GLOSA.")
        return 1

    logger.info("Leyendo servicios facturados del DGH: %s", args.servicios_dgh.name)
    try:
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1

    nombres = ", ".join(r.name for r in args.entrada)
    logger.info("Leyendo la glosa de AXA: %s", nombres)
    omitidos: list[dict] = []
    lectura: list[str] = []
    try:
        if pdfs:
            objeciones = leer_axa_pdf(pdfs, lectura)
        else:
            objeciones = leer_axa(args.entrada[0], args.hoja, omitidos)
    except ValueError as e:
        logger.error(str(e))
        return 1
    if not objeciones:
        logger.error("No se encontró ninguna glosa en %s", nombres)
        return 1
    for aviso in lectura:
        logger.warning("  ⚠ %s", aviso)
    for aviso in avisos_de_omitidos(omitidos, sum(o["valor"] for o in objeciones)):
        logger.warning("  ⚠ %s", aviso)

    rechazados: dict[str, set[str]] = {}
    for ruta in args.errores:
        if not ruta.is_file():
            logger.error("No existe el archivo de errores de DGH: %s", ruta)
            return 1
    if args.errores:
        try:
            rechazados = leer_rechazados(args.errores)
        except ValueError as e:
            logger.error(str(e))
            return 1
        for cxc, codigos in sorted(rechazados.items()):
            logger.info(
                "  %s: DGH no deja usar %d código(s) de esta factura (no se usan): %s",
                cxc,
                len(codigos),
                ", ".join(sorted(codigos)[:12]) + (" …" if len(codigos) > 12 else ""),
            )

    cuentas: dict[str, dict] = {}
    for ruta in [*args.factura_dgh, *(r for par in args.errores_al_grabar for r in par)]:
        if not ruta.is_file():
            logger.error("No existe el archivo: %s", ruta)
            return 1
    try:
        for ruta in args.factura_dgh:
            factura, items = leer_factura_dgh(ruta)
            cuentas[factura] = {"items": items, "topes": {}}
            logger.info(
                "  %s: factura de DGH con %d servicios y %s para AXA (VR ENT).",
                factura,
                len(items),
                a_texto(sum(d["ent"] for d in items.values())),
            )
        for errores, subido in args.errores_al_grabar:
            topes, dichos = topes_al_grabar(
                errores, subido, {f: c["items"] for f, c in cuentas.items()}
            )
            for aviso in dichos:
                logger.warning("  ⚠ %s", aviso)
            # Lo que dicen varios cargues se junta: el tope menor, nunca el
            # último que se leyó.
            for factura, suyos in topes.items():
                ya = cuentas[factura]["topes"]
                for codigo, x in suyos.items():
                    ya[codigo] = min(x, ya.get(codigo, x))
    except (ValueError, KeyError) as e:
        logger.error(str(e))
        return 1

    trazas: list[dict] = []
    avisos: list[str] = []
    filas = construir_filas(
        objeciones,
        _parse_fecha(args.fecha),
        servicios_dgh,
        trazas,
        avisos,
        cuadrar=not args.no_cuadrar,
        rechazados=rechazados,
        cuentas=cuentas,
    )

    cuenta = {
        k: sum(1 for t in trazas if t["confianza"] == k)
        for k in ("ALTA", "MEDIA", "BAJA", "SIN CRUCE")
    }
    logger.info(
        "    ALTA=%d  MEDIA=%d  BAJA=%d  SIN CRUCE (no va)=%d",
        cuenta["ALTA"],
        cuenta["MEDIA"],
        cuenta["BAJA"],
        cuenta["SIN CRUCE"],
    )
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
    fuentes = lineas_para_verificar(objeciones, servicios_dgh, rechazados)
    verificar_reglas(revision, fuentes, avisar=logger.info)
    for aviso in avisos_de_valor(revision, fuentes):
        logger.warning("  ⚠ %s", aviso)
    for aviso in avisos:
        logger.warning("  ⚠ %s", aviso)

    escribir_objeciones(filas, args.salida)
    logger.info("\nOBJECIONES: %d renglones → %s", len(filas), args.salida)
    if args.reporte_cruce is not None:
        escribir_reporte_cruce(trazas, args.reporte_cruce, entidad=ENTIDAD)
        pendientes = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
        logger.info(
            "Detalle del cruce: %s (%d renglón(es) en la hoja REVISAR).",
            args.reporte_cruce,
            pendientes,
        )
    logger.info(
        "  Facturas: %d  |  Glosado por AXA: %s  |  En el archivo: %s",
        len({o["cxc"] for o in objeciones}),
        a_texto(sum(o["valor"] for o in objeciones)),
        a_texto(sum(int(f["CROVALOBJ"]) for f in filas)),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
