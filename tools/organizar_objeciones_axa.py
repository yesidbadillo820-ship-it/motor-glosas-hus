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

LO QUE AXA NO MANDA, Y CÓMO SE RESUELVE:

1. **El código de glosa (TA, SO, CL…).** AXA escribe la causal en palabras.
   El código sale de la clasificación que aprobó Yesid el 19-10-2026
   (`CODIGO_POR_CAUSAL`, abajo). Una causal que no esté en esa lista no se
   inventa: el renglón sale sin código y el bot lo avisa.

2. **El servicio del DGH.** AXA cobra por el tarifario SOAT y parte cada
   cirugía en sus pedazos (cirujano, anestesiólogo, ayudante, sala,
   materiales). El DGH tiene la cirugía en un solo renglón. El renglón se
   ubica así, de más firme a menos:
     a. **Varios renglones de AXA con el mismo texto** suman exactamente un
        servicio del DGH: son los pedazos de esa cirugía (39118 + 39105 +
        14330 = la CAPSULORRAFIA DE CADERA, $380.400).
     b. **El código SOAT de AXA es el de un servicio del DGH**, según la
        homologación CUPS→SOAT del Ministerio (21722 = la tomografía en
        reconstrucción tridimensional, 879910), y el valor cobrado cuadra.
     c. **El motor común** (`_cruce_dgh`), con el nombre (el del PDF, o el del
        manual SOAT para ese código) y el valor cobrado.
     d. Si varios servicios empatan, **no se adivina**: se completa con uno de
        ellos (regla 3, ninguna celda vacía) y va a `REVISAR`.

3. **Medicamentos y materiales: ítem por ítem** (lo escogió Yesid el
   19-10-2026). Cada ítem que nombra AXA va a su renglón del DGH:
     - MVC (precio): lo facturado menos lo que AXA dice que reconoce por
       unidad × las unidades facturadas;
     - no pertinente, incluido en el procedimiento, o en los derechos de sala
       (Art. 49 del Decreto 2423): el valor completo del renglón.
   Lo que AXA glosó de más de lo que eso da **no se carga**: se lista como
   NO CUADRA, para aclararlo con AXA.

REGLAS FIJAS DEL FORMATO (ver CLAUDE.md, valen para todas las entidades):
    CTNCENCOS  → siempre vacía
    CROTIPOBJ  → por factura: 0 = ADMINISTRATIVA, 1 = MEDICA, 2 = MIXTA
    SLNSERPRO  → el código del export del DGH de esa factura; nunca inventado
                 y ninguna celda vacía.
    CROVALOBJ  → nunca más de lo que vale el servicio en el DGH (DGH rechaza
                 «El VALOR OBJECION no puede ser mayor al valor del servicio»).
                 Una glosa que pasa el valor de un servicio se reparte entre
                 los servicios que le corresponden; lo que no cabe en ninguno
                 se lista como NO CUADRA (regla DGH-09).

OJO, sin comprobar contra el DGH: AXA es un seguro SOAT, como el ADRES, y en
el ADRES el DGH sólo aceptó el código del tarifario SOAT en SLNSERPRO. Este bot
pone el código del DGH, que es la regla para las demás entidades. Si el cargue
contesta «la cuenta por cobrar no tiene asociado el servicio», es eso.

USO:
    py tools\\organizar_objeciones_axa.py ^
        --entrada       "D:\\...\\GLOSA_AXA.xlsx" ^
        --servicios-dgh "D:\\...\\SERVICIOS_FACTURADOS_DGH.xlsx" ^
        --salida        "D:\\...\\OBJECIONES_AXA_19102026.xlsx" --consolidado ^
        --reporte-cruce "D:\\...\\CRUCE_AXA_19102026.xlsx" ^
        --fecha 2026-10-19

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
from _dinero import a_entero, a_texto  # noqa: E402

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


# ─── Los códigos de glosa que aprobó Yesid (19-10-2026) ──────────────────────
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

# Palabras enteras que dicen que la glosa es de un apoyo diagnóstico. Enteras:
# «ANGIOTAC» aparece en el texto de la reconstrucción vascular y no la vuelve
# una glosa de imágenes.
_APOYO_DX = re.compile(
    r"\b(TAC|RX|RADIOGRAF\w*|TOMOGRAF\w*|LABORATORIO\w*|ECOGRAF\w*|RESONANCIA\w*|IMAGEN\w*)\b"
)
_URGENCIAS = re.compile(r"\bCONSULTA\s+DE\s+URGENCIAS?\b")
_ART_75 = re.compile(r"\bART(ICULO)?\.?\s*75\b|\bINCLUID[OA]S?\s+EN\s+(LOS\s+)?HONORARIOS\b")
_INCLUIDO_EN_PRINCIPAL = re.compile(
    r"\bINCLUID[OA]S?\s+(EN|DENTRO\s+DEL?)\s+(EL\s+)?PROCEDIMIENTO\s+(QUIRURGICO\s+)?PRINCIPAL\b"
)
_TARIFA = re.compile(r"\b(SOBRECOSTO|MVC|TARIFA\w*)\b")
_PERTINENCIA = re.compile(r"\b(PERTINEN\w*|NO\s+PERTINENTE)\b")


def _grande(texto: object) -> str:
    """MAYÚSCULAS sin tildes, con la puntuación cambiada por espacios."""
    return norm_desc(texto)


def codigo_de_glosa(o: dict) -> tuple[str, str]:
    """(código, por qué) para un renglón de la hoja GLOSA que no se parte en ítems.

    Manda la causal de trabajo («Tipo de objeción»); si viene vacía, el texto de
    AXA. El orden importa: la capsulorrafia dice «NO PERTINENCIA» y también
    «INCLUIDOS DENTRO DEL PROCEDIMIENTO QUIRÚRGICO PRINCIPAL», y es lo segundo.
    """
    if o.get("codigo"):
        return o["codigo"], "el código que trae el archivo"
    for texto in (o.get("tipo"), o.get("observacion")):
        t = _grande(texto)
        if not t:
            continue
        if _ART_75.search(t):
            return INCLUIDO_EN_HONORARIOS, "incluido en los honorarios (Art. 75)"
        if _INCLUIDO_EN_PRINCIPAL.search(t):
            return INCLUIDO_EN_CIRUGIA, "incluido en el procedimiento principal"
        if _TARIFA.search(t):
            if grupo_del_renglon(o) == GRUPO_MEDICAMENTOS:
                return TARIFA_MEDICAMENTO, "tarifa de medicamentos"
            return TARIFA_DISPOSITIVO, "tarifa de dispositivos (OPF, materiales)"
        if _PERTINENCIA.search(t):
            if _URGENCIAS.search(t):
                return PERTINENCIA_URGENCIAS, "consulta de urgencias no pertinente"
            if _APOYO_DX.search(t):
                return PERTINENCIA_APOYO_DX, "apoyo diagnóstico no pertinente"
            return PERTINENCIA_CIRUGIA, "procedimiento no pertinente"
    return "", ""


def causa_del_item(item: dict) -> str:
    """Qué objeta AXA de un ítem: MVC, derechos de sala, incluido o pertinencia.

    El orden importa: los ítems del Art. 49 dicen «NO ES PERTINENTE EL PAGO» y
    lo que los define es que van en los derechos de sala.
    """
    t = _grande(" ".join(str(item.get(k) or "") for k in ("que", "referencia", "texto")))
    if re.search(r"\bMVC\b", t):
        return CAUSA_MVC
    if re.search(r"\bART\s*49\b|\bDERECHOS\s+DE\s+SALA\b", t):
        return CAUSA_SALA
    if re.search(r"\bINCLUID[OA]S?\b", t) or re.search(r"\bCOBRO\s+ADICIONAL\b", t):
        return CAUSA_INCLUIDO
    if _PERTINENCIA.search(t):
        return CAUSA_PERTINENCIA
    return ""


def grupo_del_renglon(o: dict) -> str:
    """MEDICAMENTOS o MATERIALES si el renglón de AXA junta varios ítems."""
    grupo = CODIGOS_GRUPO.get(str(o.get("soat") or "").strip())
    if grupo:
        return grupo
    t = _grande(f"{o.get('tipo') or ''} {o.get('grupo') or ''}")
    if re.search(r"\bMEDICAMENTO", t):
        return GRUPO_MEDICAMENTOS
    if re.search(r"\b(MATERIAL\w*|INSUMO\w*)\b", t) and not re.search(r"\bOPF\b", t):
        return GRUPO_MATERIALES
    return ""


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
    """CRDOBSERV = ``<código> <servicio>: <texto de AXA>$<valor>``."""
    partes = [p for p in (_texto(nombre), _texto(texto)) if p]
    cuerpo = ": ".join(partes)
    prefijo = f"{codigo} " if codigo else ""
    return f"{prefijo}{cuerpo}${valor}"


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


# ─── Lectura del Excel de AXA ────────────────────────────────────────────────


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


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
    """El campo de la hoja DETALLE ITEMS que corresponde a un encabezado."""
    if clave.startswith("LINEA"):
        return "linea"
    if "SOAT" in clave:
        return "soat"
    if clave.startswith("ITEM"):
        return "item"
    if clave.startswith("QUE OBJETA"):
        return "que"
    if clave.startswith("REFERENCIA"):
        return "referencia"
    if "RECONOCIDO" in clave:
        return "reconocido"
    if clave.startswith("TEXTO"):
        return "texto"
    if clave.startswith("NOTA"):
        return "nota"
    if clave.startswith("GRUPO"):
        return "grupo"
    return ""


def mapear_columnas(encabezados: tuple) -> dict[str, int]:
    """{campo: posición} de la hoja GLOSA. Si falta alguna indispensable se
    detiene diciendo cuál, en vez de entregar un archivo incompleto."""
    claves = [_clave(h) for h in encabezados]
    indices: dict[str, int] = {}
    for campo, nombres in ALIAS_GLOSA.items():
        pos = next((i for i, h in enumerate(claves) if h in nombres), None)
        if pos is not None:
            indices[campo] = pos
    faltan = [c for c in OBLIGATORIAS_GLOSA if c not in indices]
    if faltan:
        raise ValueError(
            "El archivo de AXA no trae las columnas "
            f"{', '.join(faltan)}. Encabezados leídos: {[h for h in claves if h]}. "
            "Se esperaba la glosa de AXA (No. factura, Código proce. (SOAT), "
            "Observaciones de AXA, Cobrado, Liquidado, VALOR GLOSA)."
        )
    return indices


def _hoja_glosa(wb, hoja: str | None):
    if hoja:
        objetivo = _texto(hoja).upper()
        ws = next((x for x in wb.worksheets if _texto(x.title).upper() == objetivo), None)
        if ws is None:
            raise ValueError(f"La hoja '{hoja}' no existe en el archivo de AXA.")
        return ws
    con_nombre = next((x for x in wb.worksheets if norm_header(x.title) == "GLOSA"), None)
    return con_nombre or wb.active


def _hoja_detalle(wb):
    return next((x for x in wb.worksheets if "DETALLE" in norm_header(x.title)), None)


def _precio(valor: object) -> int | None:
    """El precio al que AXA reconoce el ítem, o None si AXA no da precio."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    return a_entero(valor)


def leer_detalle(ws) -> list[dict]:
    """Los ítems de la hoja DETALLE ITEMS, cada uno con la línea de la hoja GLOSA
    a la que pertenece (la posición del renglón, sin contar el encabezado)."""
    filas = list(ws.iter_rows(values_only=True))
    if not filas:
        return []
    campos = [_detalle_campo(_clave(h)) for h in filas[0]]
    items: list[dict] = []
    for n, fila in enumerate(filas[1:], start=2):
        if not any(fila):
            continue
        d: dict = {"fila_detalle": n}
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
                "soat": _texto(d.get("soat")),
                "item": nombre,
                "que": _texto(d.get("que")),
                "referencia": _texto(d.get("referencia")),
                "reconocido": _precio(d.get("reconocido")),
                "texto": _texto(d.get("texto")),
                "nota": _texto(d.get("nota")),
            }
        )
    return items


# Lo que dice AXA de cada medicamento o insumo en el texto de un renglón de
# grupo, por si el archivo llega sin la hoja DETALLE ITEMS.
_RE_ITEM_MVC = re.compile(
    r"^(?:SE\s+OBJETA|NO\s+SE\s+RECONOCE)\s+MVC\s+(?:EN\s+)?(?P<item>.+?)\s*"
    r"SE\s+RECONOC\w*\s+A\s+PRECIO\b.*?\$\s*(?P<precio>[\d.,]+)"
)
_RE_ITEM_NO_PERTINENTE = re.compile(r"^NO\s+ES\s+PERTINENTE\s+(?:EL\s+)?PAGO\s+DE\s+(?P<item>\S+)")
_RE_ITEM_INCLUIDO = re.compile(
    r"^NO\s+SE\s+RECONOCE\s+COBRO\s+ADICIONAL\s+DE\s+(?P<item>.+?)\s+INCLUID"
)


def items_del_texto(observacion: str) -> list[dict]:
    """Los ítems que AXA nombra uno por renglón en el texto de un grupo.

    Sólo los de forma fija (MVC con su precio, «no es pertinente el pago de…»,
    «no se reconoce cobro adicional de… incluida…»). Lo que no tiene esa forma
    no se adivina: queda fuera y el renglón lo dice.
    """
    items: list[dict] = []
    for crudo in str(observacion or "").splitlines():
        renglon = norm_header(crudo)
        if not renglon:
            continue
        m = _RE_ITEM_MVC.match(renglon)
        if m:
            items.append(
                {
                    "item": m.group("item").strip(),
                    "que": "SE OBJETA MVC",
                    "referencia": "",
                    "reconocido": a_entero(m.group("precio")),
                    "texto": _texto(crudo),
                    "nota": "",
                }
            )
            continue
        m = _RE_ITEM_INCLUIDO.match(renglon)
        if m:
            items.append(
                {
                    "item": m.group("item").strip(),
                    "que": "NO SE RECONOCE COBRO ADICIONAL",
                    "referencia": "INCLUIDA DENTRO DEL PROCEDIMIENTO",
                    "reconocido": None,
                    "texto": _texto(crudo),
                    "nota": "",
                }
            )
            continue
        m = _RE_ITEM_NO_PERTINENTE.match(renglon)
        if m:
            items.append(
                {
                    "item": m.group("item").strip(),
                    "que": "NO ES PERTINENTE PAGO",
                    "referencia": "PERTINENCIA",
                    "reconocido": None,
                    "texto": _texto(crudo),
                    "nota": "",
                }
            )
    return items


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
        detalle_ws = _hoja_detalle(wb)
        detalle = leer_detalle(detalle_ws) if detalle_ws is not None else []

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
            if es_renglon_de_total(factura) or (
                not factura and es_renglon_de_total(_texto(dato("soat")))
            ):
                anotar_omitido(omitidos, n, OMITIDO_TOTAL, valor, factura or _texto(dato("soat")))
                continue
            if not factura:
                if valor:
                    anotar_omitido(omitidos, n, OMITIDO_SIN_FACTURA, valor, _texto(dato("soat")))
                continue
            o = {
                "fila_excel": n,
                "linea": linea,
                "cxc": factura_larga(factura),
                "valor_factura": a_entero(dato("valor_factura")),
                "soat": _texto(dato("soat")),
                "descripcion": _texto(dato("descripcion")),
                "observacion": str(dato("observacion") or "").strip(),
                "cobrado": a_entero(dato("cobrado")),
                "liquidado": a_entero(dato("liquidado")),
                "tipo": _texto(dato("tipo")),
                "valor": valor,
                "codigo": re.sub(r"\s+", "", norm_header(dato("codigo"))),
                "items": [],
                "items_de": "",
                "avisos_lectura": [],
            }
            objeciones.append(o)

        _pegar_items(objeciones, detalle)
        return objeciones
    finally:
        wb.close()


def _pegar_items(objeciones: list[dict], detalle: list[dict]) -> None:
    """Cada ítem de la hoja DETALLE va con su renglón de grupo de la hoja GLOSA.

    La hoja DETALLE dice la línea (el puesto del renglón en la hoja GLOSA). Si
    esa línea no es un renglón de grupo con el mismo código SOAT, el ítem no se
    pega a ciegas: se avisa en el renglón.
    """
    por_linea = {o["linea"]: o for o in objeciones}
    for item in detalle:
        o = por_linea.get(item["linea"])
        if o is None or (item["soat"] and item["soat"] != o["soat"]):
            destino = next(
                (x for x in objeciones if grupo_del_renglon(x) and x["soat"] == item["soat"]),
                None,
            )
            if destino is None:
                continue
            destino["avisos_lectura"].append(
                f"el ítem «{item['item']}» de la hoja DETALLE dice la línea "
                f"{item['linea']}, que no es este renglón: se pegó por el código "
                f"SOAT {item['soat']}"
            )
            o = destino
        o["items"].append(item)
        o["items_de"] = "DETALLE"
    for o in objeciones:
        if grupo_del_renglon(o) and not o["items"]:
            o["items"] = items_del_texto(o["observacion"])
            o["items_de"] = "TEXTO" if o["items"] else ""


# ─── El DGH de la factura, por servicio ──────────────────────────────────────


class Servicio:
    """Un código del DGH en una factura: todos sus renglones juntos.

    El DGH mide el tope de la objeción por servicio («El VALOR OBJECION no
    puede ser mayor al valor del servicio»), y el mismo código puede venir en
    varios renglones: el cupo es la suma.
    """

    __slots__ = ("codigo", "lineas", "valor", "cantidad", "usado")

    def __init__(self, codigo: str):
        self.codigo = codigo
        self.lineas: list[LineaDgh] = []
        self.valor = 0
        self.cantidad = 0
        self.usado = 0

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


def _numeros(texto: str) -> set[str]:
    """Las cifras de un nombre, con «5.000» = 5000 y «2.5» = 2.5."""
    salida = set()
    for m in _RE_NUMERO.findall(str(texto or "")):
        crudo = m.replace(",", ".")
        if re.fullmatch(r"\d{1,3}\.\d{3}", crudo):
            crudo = crudo.replace(".", "")
        try:
            valor = float(crudo)
        except ValueError:
            continue
        salida.add(f"{valor:g}")
    return salida


def _palabras_que_nombran(texto: str) -> list[str]:
    """Las palabras que dicen QUÉ es (no cómo viene), en orden."""
    vistas: list[str] = []
    for w in norm_desc(texto).split():
        if w.isdigit() or len(w) < 3 or w in PRESENTACION_DESC:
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


def servicios_del_item(nombre: str, servicios: dict[str, Servicio]) -> tuple[list[Servicio], bool]:
    """(servicios del DGH que son el ítem que nombra AXA, ¿el cruce es firme?).

    Pueden ser varios códigos del mismo producto: la DIPIRONA viene con dos,
    los GUANTES con cinco tallas.

    Manda la primera palabra que nombra (el principio activo o el insumo): sin
    ella no hay cruce. Entre los que la tienen, ganan los que comparten más
    palabras con el nombre de AXA, y si AXA da cifras (50 MG, X500 ML) las que
    más cifras comparten. Nunca se escoge por el valor: AXA no lo da por ítem.

    Es firme si esa primera palabra sólo está en los escogidos (la ENOXAPARINA
    es una sola en la factura, aunque AXA agregue «JERINGA PRELLENADA»), si
    comparten más de una palabra, o si las cifras de AXA están todas en el
    nombre del DGH. Si no, el cruce queda en MEDIA y va a REVISAR.
    """
    nombran = _palabras_que_nombran(nombre)
    if not nombran:
        return [], False
    primera = nombran[0]
    candidatos = []
    for s in servicios.values():
        palabras = set(norm_desc(s.descripcion).split())
        if not _contiene(primera, palabras):
            continue
        comunes = sum(1 for w in nombran if _contiene(w, palabras))
        candidatos.append((comunes, s))
    if not candidatos:
        return [], False
    mejor = max(c for c, _ in candidatos)
    elegidos = [s for c, s in candidatos if c == mejor]
    cifras = _numeros(norm_header(nombre))
    if cifras and len(elegidos) > 1:
        puntos = [(len(cifras & _numeros(norm_header(s.descripcion))), s) for s in elegidos]
        tope = max(p for p, _ in puntos)
        if tope:
            elegidos = [s for p, s in puntos if p == tope]
    unica = len(elegidos) == len(candidatos)
    cifras_completas = bool(cifras) and all(
        cifras <= _numeros(norm_header(s.descripcion)) for s in elegidos
    )
    firme = unica or mejor >= 2 or len(nombran) == 1 or cifras_completas
    return elegidos, firme


def glosa_del_item(item: dict, servicio: Servicio) -> tuple[int, str]:
    """(valor, cuenta) de la glosa de un ítem sobre un servicio del DGH.

    MVC: lo facturado menos lo que AXA reconoce por unidad, renglón por renglón
    (un renglón nunca queda negativo). Lo demás (no pertinente, incluido, Art.
    49): el valor completo.
    """
    if causa_del_item(item) == CAUSA_MVC:
        precio = item.get("reconocido")
        if precio is None:
            return 0, "AXA no dice a qué precio lo reconoce"
        glosa = sum(max(0, x.valor - precio * (x.cantidad or 1)) for x in servicio.lineas)
        return glosa, (
            f"MVC: facturado {a_texto(servicio.valor)} ({servicio.cantidad} und) menos "
            f"{a_texto(precio)} por unidad que reconoce AXA"
        )
    return servicio.valor, "AXA no reconoce el valor completo"


# ─── El cruce de cada renglón de AXA ─────────────────────────────────────────

MOTIVO_PEDAZOS = (
    "los {n} renglones de AXA con este mismo texto suman {total}, que es lo que vale "
    "este servicio en el DGH"
)
MOTIVO_HOMOLOGACION = "el SOAT {soat} de AXA es este CUPS (homologación oficial)"
MOTIVO_VALOR = " y el valor cobrado cuadra"
MOTIVO_ITEM = "el ítem que nombra AXA es este servicio"
AVISO_EMPATE = (
    "AXA no dice cuál de estos servicios es ({cuales}): se puso en {elegidos}. "
    "No se adivina: confirmar antes de subir"
)
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura: confirmar antes de subir"
AVISO_NO_CABE = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: AXA glosa {total} y {donde} no tiene con "
    "qué ({cabe} de cupo en el DGH). Aclarar con AXA"
)
AVISO_SIN_DGH = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» no está en el DGH de esta factura. Aclarar con AXA"
)
AVISO_ITEM_EN_CERO = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: «{item}» — {cuenta}: no queda glosa ({cuanto})"
)
AVISO_GRUPO_DE_MAS = (
    "NO VA EN EL ARCHIVO DE OBJECIONES: AXA glosó {total} en {grupo} y los ítems que "
    "nombra dan {items} en el DGH. La diferencia ({resto}) no está en ningún ítem. "
    "Aclarar con AXA"
)
AVISO_SIN_CODIGO = (
    "la causal de AXA no está en la clasificación aprobada el 19-10-2026: falta el "
    "código de glosa (no se inventa)"
)
AVISO_NOMBRE_PARCIAL = "el nombre de AXA no coincide del todo con el del DGH: confirmar"
AVISO_NOTA = "nota de la transcripción: {nota}"
AVISO_VALOR_COBRADO = (
    "AXA dice cobrado {cobrado} y el DGH tiene {dgh} en este servicio: confirmar el renglón"
)


def _pedazos_de_cirugia(suyas: list[dict], servicios: dict[str, Servicio]) -> dict[int, tuple]:
    """Renglones de AXA con el MISMO texto que, juntos, son un servicio del DGH.

    AXA parte cada cirugía en cirujano, anestesiólogo, ayudante, sala y
    materiales, y les pone el mismo texto a todos. Si la suma de lo cobrado es
    exactamente lo que vale UN servicio del DGH, son los pedazos de ése. Se
    confirma con el nombre (la palabra del DGH está en el texto de AXA) o con la
    homologación (uno de los códigos SOAT es ese CUPS); sin confirmación el
    cruce queda en MEDIA.

    Devuelve {id(renglón): (Servicio, confianza, motivo)}.
    """
    grupos: dict[str, list[dict]] = defaultdict(list)
    for o in suyas:
        if o["items"] or grupo_del_renglon(o):
            continue
        clave = norm_desc(o["observacion"])
        if clave:
            grupos[clave].append(o)
    hom = soat_a_cups()
    salida: dict[int, tuple] = {}
    for clave, rs in grupos.items():
        if len(rs) < 2:
            continue
        total = sum(r["cobrado"] for r in rs)
        if not total:
            continue
        cuadran = [s for s in servicios.values() if _mismo(s.valor, total)]
        if len(cuadran) != 1:
            continue
        s = cuadran[0]
        palabras = set(clave.split())
        por_nombre = any(
            len(w) >= 6 and w in palabras for w in _palabras_que_nombran(s.descripcion)
        )
        por_hom = any(s.cups() & hom.get(r["soat"], frozenset()) for r in rs)
        confianza = "ALTA" if (por_nombre or por_hom) else "MEDIA"
        motivo = MOTIVO_PEDAZOS.format(n=len(rs), total=a_texto(total))
        for r in rs:
            salida[id(r)] = (s, confianza, motivo)
    return salida


def _por_homologacion(o: dict, servicios: dict[str, Servicio]) -> tuple[list[Servicio], str, str]:
    """Los servicios del DGH cuyo CUPS es el código SOAT de AXA.

    Si con el valor cobrado queda uno, es ése (ALTA). Si quedan varios, se
    devuelven todos y el que llama decide sin adivinar.
    """
    cups = soat_a_cups().get(o["soat"], frozenset())
    if not cups:
        return [], "", ""
    suyos = [s for s in servicios.values() if s.cups() & cups]
    if not suyos:
        return [], "", ""
    motivo = MOTIVO_HOMOLOGACION.format(soat=o["soat"])
    if o["cobrado"]:
        exactos = [s for s in suyos if _mismo(s.valor, o["cobrado"])]
        if len(exactos) == 1:
            return exactos, "ALTA", motivo + MOTIVO_VALOR
        por_renglon = [s for s in suyos if any(_mismo(x.valor, o["cobrado"]) for x in s.lineas)]
        if len(por_renglon) == 1:
            return por_renglon, "ALTA", motivo + MOTIVO_VALOR
    if len(suyos) == 1:
        return suyos, "MEDIA", motivo
    return suyos, "EMPATE", motivo


def _por_el_motor(o: dict, lineas: list[LineaDgh], servicios: dict[str, Servicio]) -> tuple:
    """El motor común, con el nombre del PDF o el del manual SOAT y el cobrado."""
    nombre = o["descripcion"] or nombre_soat().get(o["soat"], "")
    cruce = resolver_servicio(lineas, descripcion=nombre, valor=o["cobrado"] or o["valor"])
    if cruce.linea is None:
        return None, cruce
    return servicios.get(cruce.linea.codigo), cruce


def _repartir(valor: int, candidatos: list[Servicio]) -> tuple[list[tuple[Servicio, int]], int]:
    """Pone el valor en los servicios, en orden, sin pasar el cupo de ninguno.

    Devuelve ([(servicio, pedazo)], lo que no cupo).
    """
    pedazos: list[tuple[Servicio, int]] = []
    resto = valor
    for s in candidatos:
        if resto <= 0:
            break
        cabe = min(resto, s.libre)
        if cabe <= 0:
            continue
        s.usado += cabe
        pedazos.append((s, cabe))
        resto -= cabe
    return pedazos, resto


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
        "SLNSERPRO": servicio.codigo if servicio is not None else "",
        "IDRIPS": "",
        "CTNCENCOS": "",
        "CROVALOBJ": valor,
        "CRDOBSERV": construir_crdobserv(codigo, nombre, texto, valor),
        "CROTIPOBJ": 0,
    }


def _rastro(
    o: dict,
    codigo: str,
    valor: int,
    nombre: str,
    servicio: Servicio | None,
    confianza: str,
    motivos: str,
    aviso: str,
    texto: str,
    unitario_axa: int = 0,
) -> dict:
    """Una fila del reporte de cruce (la de los demás bots)."""
    linea = servicio.lineas[0] if servicio is not None and servicio.lineas else None
    tz = traza(
        factura=o["cxc"],
        codigo_objecion=codigo,
        valor=valor,
        cod_entidad=o["soat"],
        desc_entidad=nombre,
        unitario_entidad=unitario_axa,
        observacion=texto,
        cruce=Cruce(linea=linea, confianza=confianza, motivos=motivos, aviso=aviso),
    )
    if servicio is not None:
        # En el reporte va el servicio entero (todos sus renglones), no uno solo.
        tz["unitario_dgh"] = servicio.valor
    return tz


def _juntar(*avisos: str) -> str:
    return " — ".join(a for a in avisos if a)


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict | None = None,
    trazas: list[dict] | None = None,
    avisos: list[str] | None = None,
) -> list[dict]:
    """Los renglones del formato OBJECIONES.

    Un renglón de AXA puede volverse varios (los ítems de un grupo, o una glosa
    que pasa el valor de un servicio y se reparte), y lo que no cabe en el DGH
    no se carga: va al reporte con su motivo y a `avisos`.
    """
    servicios_dgh = servicios_dgh or {}
    trazas_locales: list[dict] = []
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for o in objeciones:
        por_factura[o["cxc"]].append(o)

    filas: list[dict] = []
    for cxc, suyas in por_factura.items():
        lineas = servicios_dgh.get(cxc, [])
        servicios = servicios_de_la_factura(lineas)
        pedazos = _pedazos_de_cirugia(suyas, servicios)
        for o in suyas:
            nuevas, rastros = _armar_renglon(o, fecha, lineas, servicios, pedazos)
            filas.extend(nuevas)
            trazas_locales.extend(rastros)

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
        trazas.extend(trazas_locales)
    if avisos is not None:
        avisos.extend(avisos_del_lote(objeciones, filas, trazas_locales))
    return filas


def _armar_renglon(o: dict, fecha, lineas, servicios, pedazos) -> tuple[list[dict], list[dict]]:
    """Las filas y el rastro de UN renglón de la hoja GLOSA."""
    if grupo_del_renglon(o) and (o["items"] or not o["descripcion"]):
        return _armar_grupo(o, fecha, servicios)

    codigo, _ = codigo_de_glosa(o)
    aviso_codigo = "" if codigo else AVISO_SIN_CODIGO
    nombre = o["descripcion"] or _nombre_del_soat(o["soat"])
    texto = o["observacion"]
    if not lineas:
        tz = _rastro(
            o,
            codigo,
            o["valor"],
            nombre,
            None,
            "SIN CRUCE",
            "",
            _juntar(
                "NO VA EN EL ARCHIVO DE OBJECIONES: la factura no está en el export del DGH",
                aviso_codigo,
            ),
            texto,
        )
        return [], [tz]

    candidatos: list[Servicio] = []
    confianza, motivo, aviso = "SIN CRUCE", "", ""
    if id(o) in pedazos:
        s, confianza, motivo = pedazos[id(o)]
        candidatos = [s]
    else:
        suyos, conf, mot = _por_homologacion(o, servicios)
        if suyos and conf != "EMPATE":
            candidatos, confianza, motivo = suyos, conf, mot
        else:
            s, cruce = _por_el_motor(o, lineas, servicios)
            if s is not None:
                candidatos, confianza, motivo = [s], cruce.confianza, cruce.motivos
                aviso = cruce.aviso
            elif suyos:
                # Varios servicios son ese código SOAT y el valor no desempata:
                # no se adivina, se completa con ellos y va a REVISAR.
                candidatos, confianza, motivo = suyos, "BAJA", mot
            else:
                # Regla 3: ninguna celda vacía. El servicio de la factura con
                # cupo cuyo valor más se acerca a lo cobrado, marcado.
                objetivo = o["cobrado"] or o["valor"]
                con_cupo = [x for x in servicios.values() if x.libre >= min(o["valor"], 1)]
                con_cupo.sort(key=lambda x: (abs(x.valor - objetivo), -x.libre))
                candidatos = con_cupo[:1]
                confianza, aviso = "BAJA", AVISO_COMPLETADO

    if (
        candidatos
        and o["cobrado"]
        and confianza in ("ALTA", "MEDIA")
        and len(candidatos) == 1
        and id(o) not in pedazos
        and not _mismo(candidatos[0].valor, o["cobrado"])
        and not any(_mismo(x.valor, o["cobrado"]) for x in candidatos[0].lineas)
    ):
        aviso = _juntar(
            aviso,
            AVISO_VALOR_COBRADO.format(
                cobrado=a_texto(o["cobrado"]), dgh=a_texto(candidatos[0].valor)
            ),
        )

    colocados, resto = _repartir(o["valor"], candidatos)
    if len(candidatos) > 1 and colocados:
        aviso = _juntar(
            aviso,
            AVISO_EMPATE.format(
                cuales=", ".join(f"{s.codigo} {s.descripcion[:40]}" for s in candidatos[:6]),
                elegidos=", ".join(s.codigo for s, _ in colocados),
            ),
        )
        confianza = "BAJA"

    filas, rastros = [], []
    for s, valor in colocados:
        filas.append(_fila(o, fecha, codigo, s, valor, nombre, texto))
        rastros.append(
            _rastro(
                o, codigo, valor, nombre, s, confianza, motivo, _juntar(aviso, aviso_codigo), texto
            )
        )
    if resto > 0:
        donde = (
            (
                f"el servicio {candidatos[0].codigo}"
                if len(candidatos) == 1
                else "ninguno de los servicios que le corresponden"
            )
            if candidatos
            else "la factura"
        )
        cabe = sum(v for _, v in colocados)
        rastros.append(
            _rastro(
                o,
                codigo,
                resto,
                nombre,
                None,
                "SIN CRUCE",
                motivo,
                AVISO_NO_CABE.format(total=a_texto(o["valor"]), donde=donde, cabe=a_texto(cabe)),
                texto,
            )
        )
    return filas, rastros


def _nombre_del_soat(soat: str) -> str:
    nombre = nombre_soat().get(soat, "")
    return f"SOAT {soat} {nombre}".strip()


def _armar_grupo(o: dict, fecha, servicios: dict[str, Servicio]) -> tuple[list[dict], list[dict]]:
    """Un renglón de AXA que junta medicamentos o materiales: ítem por ítem."""
    grupo = grupo_del_renglon(o)
    filas: list[dict] = []
    rastros: list[dict] = []
    colocado = 0
    pendientes: list[dict] = []

    for item in o["items"]:
        causa = causa_del_item(item)
        codigo = CODIGO_DEL_ITEM.get((grupo, causa), "")
        aviso_codigo = "" if codigo else AVISO_SIN_CODIGO
        nota = AVISO_NOTA.format(nota=item["nota"]) if item.get("nota") else ""
        texto = item.get("texto") or o["observacion"]
        suyos, firme = servicios_del_item(item["item"], servicios)
        if not suyos:
            rastros.append(
                _rastro(
                    o,
                    codigo,
                    0,
                    item["item"],
                    None,
                    "SIN CRUCE",
                    "",
                    _juntar(AVISO_SIN_DGH.format(item=item["item"]), nota, aviso_codigo),
                    texto,
                    item.get("reconocido") or 0,
                )
            )
            continue
        for s in suyos:
            valor, cuenta = glosa_del_item(item, s)
            if valor <= 0:
                rastros.append(
                    _rastro(
                        o,
                        codigo,
                        0,
                        item["item"],
                        s,
                        "SIN CRUCE",
                        cuenta,
                        _juntar(
                            AVISO_ITEM_EN_CERO.format(
                                item=item["item"],
                                cuenta=cuenta,
                                cuanto=f"facturado {a_texto(s.valor)}",
                            ),
                            nota,
                        ),
                        texto,
                        item.get("reconocido") or 0,
                    )
                )
                continue
            aviso = _juntar("" if firme else AVISO_NOMBRE_PARCIAL, nota, aviso_codigo)
            confianza = "ALTA" if firme else "MEDIA"
            pendientes.append(
                {
                    "item": item,
                    "servicio": s,
                    "valor": valor,
                    "codigo": codigo,
                    "cuenta": cuenta,
                    "confianza": confianza,
                    "aviso": aviso,
                }
            )

    # Lo que dan los ítems nunca pasa lo que AXA glosó en el grupo: si pasa, se
    # rebaja en proporción (y se dice).
    suma_items = sum(p["valor"] for p in pendientes)
    factor = 1.0
    if suma_items > o["valor"] and suma_items:
        factor = o["valor"] / suma_items
    for p in pendientes:
        item, s, valor, codigo = p["item"], p["servicio"], p["valor"], p["codigo"]
        cuenta, confianza, aviso = p["cuenta"], p["confianza"], p["aviso"]
        if factor < 1.0:
            valor = int(valor * factor)
            aviso = _juntar(
                aviso, "rebajado en proporción: los ítems daban más de lo que AXA glosó"
            )
        cabe = min(valor, s.libre)
        if cabe <= 0:
            continue
        s.usado += cabe
        colocado += cabe
        filas.append(_fila(o, fecha, codigo, s, cabe, item["item"], item.get("texto") or ""))
        rastros.append(
            _rastro(
                o,
                codigo,
                cabe,
                item["item"],
                s,
                confianza,
                f"{MOTIVO_ITEM}; {cuenta}",
                aviso,
                item.get("texto") or "",
                item.get("reconocido") or 0,
            )
        )
        if cabe < valor:
            rastros.append(
                _rastro(
                    o,
                    codigo,
                    valor - cabe,
                    item["item"],
                    None,
                    "SIN CRUCE",
                    cuenta,
                    AVISO_NO_CABE.format(
                        total=a_texto(valor), donde=f"el servicio {s.codigo}", cabe=a_texto(cabe)
                    ),
                    item.get("texto") or "",
                )
            )

    if factor < 1.0 and colocado < o["valor"]:
        # Redondeo de la proporción: el peso que falta va al pedazo más grande.
        falta = o["valor"] - colocado
        mayor = max(filas, key=lambda f: f["CROVALOBJ"], default=None)
        if mayor is not None:
            s = servicios.get(mayor["SLNSERPRO"])
            extra = min(falta, s.libre if s else 0)
            if extra > 0:
                s.usado += extra
                mayor["CROVALOBJ"] += extra
                colocado += extra
    resto = o["valor"] - colocado
    if resto > 0:
        nombre_grupo = "medicamentos" if grupo == GRUPO_MEDICAMENTOS else "materiales"
        rastros.append(
            _rastro(
                o,
                "",
                resto,
                f"{nombre_grupo.upper()} (renglón {o['soat']} de AXA)",
                None,
                "SIN CRUCE",
                "",
                _juntar(
                    AVISO_GRUPO_DE_MAS.format(
                        total=a_texto(o["valor"]),
                        grupo=nombre_grupo,
                        items=a_texto(colocado),
                        resto=a_texto(resto),
                    ),
                    "" if o["items"] else "el archivo no trae el detalle de los ítems",
                ),
                o["observacion"],
            )
        )
    # CRDOBSERV con el valor final de cada pedazo.
    for f in filas:
        f["CRDOBSERV"] = re.sub(r"\$\d+$", f"${f['CROVALOBJ']}", f["CRDOBSERV"])
    return filas, rastros


# ─── Avisos del lote ─────────────────────────────────────────────────────────


def avisos_del_lote(objeciones: list[dict], filas: list[dict], rastros: list[dict]) -> list[str]:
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
        for o in suyas:
            if o["cobrado"] and o["valor"] and o["cobrado"] - o["liquidado"] != o["valor"]:
                avisos.append(
                    f"{cxc} fila {o['fila_excel']} (SOAT {o['soat']}): cobrado "
                    f"{a_texto(o['cobrado'])} menos liquidado {a_texto(o['liquidado'])} no da "
                    f"la glosa {a_texto(o['valor'])}. Se carga la glosa tal cual."
                )
            for a in o.get("avisos_lectura") or []:
                avisos.append(f"{cxc} fila {o['fila_excel']}: {a}.")
    sin_codigo = sum(1 for f in filas if not f["CRNCONOBJ"])
    if sin_codigo:
        avisos.append(
            f"{sin_codigo} renglón(es) sin código de glosa: la causal de AXA no está en la "
            "clasificación aprobada el 19-10-2026. DGH los rechaza así: falta el código."
        )
    if filas:
        avisos.append(
            "Los códigos de glosa no los manda AXA: salen de la clasificación por causal que "
            "aprobó Yesid el 19-10-2026 (ver la hoja CRUCE)."
        )
        avisos.append(
            "SLNSERPRO lleva el código del DGH. Sin comprobar: AXA es SOAT, como el ADRES, y al "
            "ADRES el DGH sólo le aceptó el código SOAT. Si el cargue dice «la cuenta por cobrar "
            "no tiene asociado el servicio», es eso."
        )
    return avisos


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
    ap.add_argument("--entrada", type=Path, required=True, help="Glosa de AXA (Excel)")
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

    for ruta, que in ((args.entrada, "la glosa de AXA"), (args.servicios_dgh, "el export del DGH")):
        if not ruta.is_file():
            logger.error("No existe %s: %s", que, ruta)
            return 1

    logger.info("Leyendo servicios facturados del DGH: %s", args.servicios_dgh.name)
    try:
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1

    logger.info("Leyendo la glosa de AXA: %s", args.entrada.name)
    omitidos: list[dict] = []
    try:
        objeciones = leer_axa(args.entrada, args.hoja, omitidos)
    except ValueError as e:
        logger.error(str(e))
        return 1
    if not objeciones:
        logger.error("No se encontró ninguna glosa en %s", args.entrada.name)
        return 1
    for aviso in avisos_de_omitidos(omitidos, sum(o["valor"] for o in objeciones)):
        logger.warning("  ⚠ %s", aviso)

    trazas: list[dict] = []
    avisos: list[str] = []
    filas = construir_filas(objeciones, _parse_fecha(args.fecha), servicios_dgh, trazas, avisos)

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
    verificar_reglas(revision, servicios_dgh, avisar=logger.info)
    for aviso in avisos_de_valor(revision, servicios_dgh):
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
