"""organizar_objeciones_famisanar.py — Arma las objeciones de FAMISANAR en el
formato de trabajo de 16 columnas (hoja OBJECIONES).

Toma el Excel de devoluciones/glosas que entrega FAMISANAR (export
"DEVYGLOSAS…": 4 columnas — NRO_FACTURA, CODIGO_DEVOLUCION, VALOR DEVOLUCION,
OBSERVACION) y lo convierte al mismo layout de 16 columnas que se usa para
SAVIA y el Dispensario:

    CDCONSEC | CDFECDOC | CRNCXC | CROFECOBJ | CROREFERE | CROOBSERV | CROCLAOBJ |
    CRNCLAOBJ | GENUSUARIO4 | CRNCONOBJ | SLNSERPRO | IDRIPS | CTNCENCOS |
    CROVALOBJ | CRDOBSERV | CROTIPOBJ

La particularidad de FAMISANAR: el Excel NO trae columna de código de servicio.
El código viene EMBEBIDO en el texto de la observación ("… CÓDIGO   903867 …",
"… CÓDIGO   U19965499-11 …"). Este bot lo EXTRAE del texto para llenar
SLNSERPRO. Las filas cortas tipo "AUD EXTRA - …" no traen código: con el
export del DGH (--servicios-dgh) se cruzan por el nombre y el valor, y lo que
ni así se identifica se completa con un servicio de la misma factura y va a
REVISAR (regla 3, DGH-06, desde el 04-11-2026). Con --completar se llena un
OBJECIONES ya armado que trae SLNSERPRO vacíos (ver main y el README).

MAPEO DE CAMPOS (FAMISANAR → 16 columnas):
    CRNCXC       ← NRO_FACTURA          (HUS532670 → HUS0000532670, 10 dígitos)
    CRNCONOBJ    ← CODIGO_DEVOLUCION    (ya viene de 6: CL0801, CO0701, TA0801…)
    CTNCENCOS    ← SIEMPRE vacía (regla del área)
    SLNSERPRO    ← extraído del texto ("CÓDIGO <x>") y HOMOLOGADO al código HUS:
                   CUPS tal cual; medicamentos U/P → se quita la letra
                   (U20162259-04 → 20162259-04); dispositivos 9101xxxx → código
                   FMQ del HUS (equivalencias fijas confirmadas, ver
                   MAPA_SERVICIOS_DEFAULT); los no mapeados quedan tal cual +
                   aviso (completar con --mapa-servicios)
    CROVALOBJ    ← VALOR DEVOLUCION
    CRDOBSERV    ← "<CRNCONOBJ> <OBSERVACION>$<valor>" (formato de trabajo)
    CDFECDOC / CROFECOBJ ← --fecha (default: hoy), en FECHA CORTA
    CDCONSEC     ← consecutivo POR FACTURA (1-1-1 la 1ª, 2-2-2 la 2ª, …), texto
    CROTIPOBJ    ← por factura: solo TA/FA/SO/AU/CO→0, solo CL→1, mezcla con CL→2
    CROCLAOBJ=0, GENUSUARIO4='999' (texto)  |  resto de columnas vacías

Las 7 reglas del formato son las mismas del bot de SAVIA
(`organizar_objeciones_savia.py`) — verificadas contra archivos reales
(OBJECIONES_DISPENSARIO_* y OBJECIONES_EMSSANAR_*). Este tool es autocontenido
a propósito (patrón del repo: un archivo por bot, ejecutable suelto).

USO:
    py organizar_objeciones_famisanar.py \
        --entrada "FAMISANAR_11.35.1.xlsx" \
        --salida  "OBJECIONES_FAMISANAR"      # carpeta destino (o .xlsx con --consolidado)

INSTALACIÓN (una vez):
    py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import logging
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

# Un solo lector de pesos para todos los bots (tools/_dinero.py): la copia
# local multiplicaba por cien los valores con centavos.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    avisar_a_la_pantalla,
    OMITIDO_TOTAL,
    anotar_omitido,
    avisos_de_omitidos,
    Cruce,
    es_renglon_de_total,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    LineaDgh,
    norm_desc,
    palabras_desc,
    resolver_servicio,
    traza,
    variantes_codigo,
    verificar_reglas,
)
from _dinero import a_entero, a_texto  # noqa: E402
from _topes_dgh import (  # noqa: E402
    aplicar_dobles,
    aviso_de_los_dobles,
    aviso_del_tope,
    avisos_del_copago,
    avisos_del_total,
    completar_los_dobles,
    facturas_con_copago,
    leer_errores_al_grabar,
    leer_saldos,
    topar_al_facturado,
    topar_y_completar,
)

logger = logging.getLogger("organizar_famisanar")

ENTIDAD = "FAMISANAR"


# ─── Formato de salida: layout de 16 columnas (hoja OBJECIONES) ──────────────

COLUMNAS_DISPENSARIO: tuple[str, ...] = (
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

# Constantes de la guía. CDCONSEC y GENUSUARIO4 van como TEXTO en los archivos
# reales; CROCLAOBJ/CROVALOBJ/CROTIPOBJ como número.
CDCONSEC_DEFAULT = 1
CROCLAOBJ_CONST = 0
GENUSUARIO4_CONST = "999"
CODIGO_SUFIJO_DEFAULT = "01"

# number_format por columna, copiado 1:1 de los archivos reales (EMSSANAR).
# 'mm-dd-yy' = fecha corta builtin de Excel (se ve dd/mm/yyyy según la config
# regional, sin horas); '@' = texto; CROVALOBJ con formato contable de miles.
FORMATOS_DISPENSARIO: dict[str, str] = {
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


# ─── Lectura del Excel de FAMISANAR (4 columnas) ─────────────────────────────


def _norm_header(h: object) -> str:
    """Normaliza un encabezado: mayúsculas, sin tildes, sin espacios de más."""
    s = unicodedata.normalize("NFKD", str(h or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


# Alias de las columnas del export de FAMISANAR (tolerante a variaciones).
COLUMNAS_FAMISANAR = {
    "factura": {"NRO_FACTURA", "NRO FACTURA", "NUMERO_FACTURA", "NUMERO FACTURA", "FACTURA"},
    "codigo_devolucion": {
        "CODIGO_DEVOLUCION",
        "CODIGO DEVOLUCION",
        "CODIGO_GLOSA",
        "CODIGO GLOSA",
        "COD DEVOLUCION",
    },
    "valor": {"VALOR DEVOLUCION", "VALOR_DEVOLUCION", "VALOR GLOSA", "VALOR_GLOSA", "VALOR"},
    "observacion": {"OBSERVACION", "OBSERVACIONES", "OBSERVACION GLOSA", "DETALLE"},
}
# Índices fijos de respaldo (layout de FAMISANAR_11.35.1.xlsx).
IDX_FALLBACK = {
    "factura": 0,
    "codigo_devolucion": 1,
    "valor": 2,
    "observacion": 3,
}
# La factura y el valor sólo se leen por su nombre (24-10-2026). Antes también
# caían a la posición fija: si FAMISANAR renombraba la columna del valor o metía
# una antes, OBJECIONES salía con el número de otra columna (el valor facturado,
# por ejemplo) y las reglas pasaban en verde, porque no saben de dónde salió
# cada número. Eso es cambiar un valor de la entidad (regla 5 de CLAUDE.md).
# Las demás columnas no ponen plata en el archivo y conservan el respaldo.
COLUMNAS_OBLIGATORIAS = ("factura", "valor")


def _resolver_columnas(headers: list[object], ruta: Path) -> dict[str, int]:
    """Devuelve {clave: indice} mapeando por nombre de encabezado.

    Sin la factura o el valor por su nombre levanta ValueError con lo que se
    leyó (el servicio de la pantalla lo devuelve como un 400). Las columnas
    secundarias que no se reconozcan usan el índice fijo de respaldo."""
    norm = [_norm_header(h) for h in headers]
    idx: dict[str, int] = {}
    faltan: list[str] = []
    for clave, alias in COLUMNAS_FAMISANAR.items():
        encontrado = next((i for i, h in enumerate(norm) if h in alias), None)
        if encontrado is None:
            if clave in COLUMNAS_OBLIGATORIAS:
                faltan.append(clave)
                continue
            encontrado = IDX_FALLBACK[clave]
            logger.debug(
                f"  columna '{clave}' no reconocida por nombre; uso índice fijo {encontrado}"
            )
        idx[clave] = encontrado
    if faltan:
        leidos = [str(h).strip() for h in headers if h is not None and str(h).strip()]
        nombres = "; ".join(f"{c}: {', '.join(sorted(COLUMNAS_FAMISANAR[c]))}" for c in faltan)
        raise ValueError(
            f"{ruta.name}: no encontré la(s) columna(s) {faltan}. "
            f"Encabezados leídos: {leidos}. "
            "Revise que sea el archivo de glosas de FAMISANAR, con los encabezados en la "
            f"primera fila. Los nombres que se reconocen son ({nombres}). Si FAMISANAR le "
            "cambió el nombre a la columna, cámbiele el encabezado en el Excel por uno de "
            "esos y vuelva a cargarlo, o pida que se agregue el nombre nuevo al bot. No se "
            "toma por la posición porque podría ser otra columna con otro valor."
        )
    return idx


def _cell(row: tuple, idx: dict[str, int], clave: str) -> object:
    """Valor de la columna `clave` en `row`, o None si el índice se sale de rango."""
    i = idx[clave]
    return row[i] if i < len(row) else None


def _num(v: object) -> int:
    """Pesos enteros, con el lector único de `tools/_dinero.py` (regla
    colombiana: un separador de miles lleva tres dígitos detrás; uno o dos son
    decimales — así "1.365,50" es 1365 y no 136550)."""
    return a_entero(v)


# ─── Normalización de factura (corta → larga) ────────────────────────────────

# ─── Código de objeción ──────────────────────────────────────────────────────


def codigo_objecion(codigo: str, sufijo: str = CODIGO_SUFIJO_DEFAULT, mapa=None) -> str:
    """FAMISANAR ya entrega el código de 6 caracteres (CL0801, CO0701…): se
    deja tal cual. Red de seguridad: si viniera de 4 (grupo+concepto) se
    completa con el `sufijo`, y `mapa` (--mapa-codigos) fuerza equivalencias
    puntuales — misma semántica que el bot de SAVIA."""
    cod = (codigo or "").strip().upper()
    if mapa and cod in mapa:
        return mapa[cod]
    if re.fullmatch(r"[A-Z]{2}\d{2}", cod):
        return cod + sufijo
    return cod


# ─── Extracción del código de servicio desde la observación ──────────────────

# En los textos de FAMISANAR el código del servicio/insumo viene como
# "… CÓDIGO   903867 SE RECONOCE …" / "… CÓDIGO   U19965499-11 VALOR …".
# Acepta dígitos, letras y guiones (91017235, U19965499-11, P32606-02).
#
# 04-11-2026 — LA Ó PUEDE LLEGAR DAÑADA. En el lote del 28-10-2026, parte de
# los renglones traía «C DIGO», «OBJECI N» y «est n»: la letra con tilde se
# perdió antes de llegar al hospital. Con «C[OÓ]DIGO» el lector no veía ni el
# código ni el nombre, y los renglones quedaban con SLNSERPRO vacío aunque
# nombraban el servicio («CLORURO DE SODIO … C DIGO P29523-05»). Se acepta en
# ese lugar la O, la Ó, un espacio o un símbolo de reemplazo (�).
_CODIGO = r"\bC(?:[OÓ]|[^\w\s]|\s)?DIGO"
_RE_COD_SERVICIO = re.compile(_CODIGO + r"\s+([A-Za-z0-9][A-Za-z0-9.\-]*)", re.IGNORECASE)


def extraer_cod_servicio(observacion: str) -> str:
    """Extrae el código de servicio embebido en el texto de la objeción.
    Devuelve '' si el texto no trae código (p. ej. filas 'AUD EXTRA - …').

    Cuando FAMISANAR deja la etiqueta CÓDIGO vacía —"… CATETER INTRAVENOSO 20
    CÓDIGO    VALOR UNITARIO FACTURADO…"— lo que sigue es la frase siguiente,
    no un código: todo código de servicio trae al menos un dígito, así que sin
    dígitos se descarta (antes entraba la palabra VALOR a SLNSERPRO)."""
    m = _RE_COD_SERVICIO.search(observacion or "")
    if not m:
        return ""
    cod = m.group(1).strip(".-")
    return cod if any(c.isdigit() for c in cod) else ""


# ─── Homologación: código FAMISANAR → código HUS ─────────────────────────────

# Los códigos que FAMISANAR escribe en sus textos NO son (todos) los del HUS:
#   - CUPS de 6 dígitos (890202, 903867, 735301…): son el estándar nacional,
#     los mismos que usa el HUS → tal cual.
#   - Medicamentos con LETRA adelante (U20162259-04, P32606-02…): la letra es
#     de FAMISANAR; sin ella queda el código del HUS. Verificado contra los
#     archivos de trabajo: U20162259-04 → 20162259-04 (METOCLOPRAMIDA, match
#     exacto en OBJECIONES_EMSSANAR) y P32606-02 → raíz 32606 (SODIO LACTATO).
#   - Dispositivos 9101xxxx (catéteres, llaves, electrodos…): catálogo propio
#     de FAMISANAR sin equivalencia conocida → se dejan tal cual y se reportan,
#     hasta tener el maestro (cargarlo vía --mapa-servicios).
_RE_MED_CON_LETRA = re.compile(r"^[A-Za-z](\d[\dA-Za-z.\-]*)$")

# Equivalencias FIJAS dispositivo FAMISANAR → código FMQ del HUS, confirmadas
# por la auditora contra el archivo de trabajo OBJECIONES_LOTE_02 (los insumos
# del HUS van con código FMQ). Evidencia de cada una:
#   91017235 → FMQ0112   CATETER INTRAVENOSO 18 — valor $5.800 idéntico
#   91012136 → FMQ0182-1 LLAVES DE TRES VIAS — nombre exacto (único)
#   91017424 → FMQ0952   ELECTRODO ECG ADULTO — 3×$800 = $2.400 idéntico
#   91017278 → FMQ0159   BOLSA RECOLECTORA DE ORINA ADULTO — $18.100 idéntico
# Un --mapa-servicios de la CLI puede AGREGAR equivalencias o PISAR estas.
MAPA_SERVICIOS_DEFAULT: dict[str, str] = {
    "91017235": "FMQ0112",
    "91012136": "FMQ0182-1",
    "91017424": "FMQ0952",
    "91017278": "FMQ0159",
}


def homologar_cod_servicio(cod: str, mapa: dict[str, str] | None = None) -> tuple[str, str]:
    """Devuelve (codigo_homologado, regla_aplicada). Reglas, en orden:
    'mapa' (equivalencias fijas + las de --mapa-servicios, que pisan a las
    fijas) → 'letra' (quita la letra inicial de medicamentos) → 'igual'
    (CUPS y demás, tal cual)."""
    c = (cod or "").strip()
    if not c:
        return "", "vacio"
    combinado = {**MAPA_SERVICIOS_DEFAULT, **(mapa or {})}
    if c in combinado:
        return combinado[c], "mapa"
    m = _RE_MED_CON_LETRA.match(c)
    if m:
        return m.group(1), "letra"
    return c, "igual"


# ─── Lectura del servicio dentro del texto de la objeción ────────────────────
#
# FAMISANAR no manda el servicio en una columna: el código, el nombre, el valor
# unitario y la cantidad van dentro del texto de la observación. Lo que se saca
# de ahí alimenta el cruce contra el export del DGH (tools/_cruce_dgh.py), que
# es el que traduce todo eso al código que Dinámica Gerencial reconoce.

# Lo que se puede leer del texto de la objeción además del código: el nombre
# del servicio y el valor unitario que FAMISANAR dice haber facturado.
_RE_DESC_TARIFA = re.compile(
    r"PARA\s+EL\s+SERVICIO\s+(?P<desc>.+?)\s+" + _CODIGO, re.IGNORECASE | re.DOTALL
)
_RE_DESC_COBERTURA = re.compile(
    r"SERVICIO\s+SIN\s+COBERTURA\s+(?P<desc>.+?)\s*" + _CODIGO, re.IGNORECASE | re.DOTALL
)
_RE_DESC_AUTORIZACION = re.compile(
    r"(?:\bPOS\b|NO\s+POS)\s+(?P<desc>.+?)\s*" + _CODIGO, re.IGNORECASE | re.DOTALL
)
_RE_DESC_CANTIDAD = re.compile(
    r"CANT\.?\s+DE\s+(?P<desc>.+?)\s+" + _CODIGO, re.IGNORECASE | re.DOTALL
)
# El verbo con el que FAMISANAR abre el renglón cuando no usa ninguna de las
# cuatro plantillas de arriba. Además de «SE OBJETA» y «SE RECONOCE» entra
# «SE GLOSA»: evidencia del lote del 04-09-2026, FA0701 de $51.800 con el texto
# «SE GLOSA ACETAMINOFEN 1000MG/100ML». Sin este verbo el lector no sacaba el
# nombre y el renglón cruzaba SÓLO por valor, quedando en confianza BAJA aunque
# el servicio (20099563-3 PARACETAMOL) estuviera bien identificado.
_RE_DESC_AUD_EXTRA = re.compile(
    r"SE\s+(?:OBJETAN?|RECONOCE|GLOSAN?)\s+(?P<desc>.+?)"
    r"(?=\s+(?:CANT|CNT|CAN)\b|\s+" + _CODIGO + r"\b|\s{3,}|[,\.]\s|$)",
    re.IGNORECASE | re.DOTALL,
)
_RE_UNITARIO = re.compile(
    r"VALOR\s+(?:UNITARIO\s+)?FACTURADO\s+POR\s+(?:LA\s+)?IPS\s*(?:DE)?\s*\$?\s*([\d\.,]+)",
    re.IGNORECASE,
)
# Código pegado adelante del nombre ("FMQ0113 CATETER INTRAVENOSO 20") y
# código IUM largo pegado adelante ("1O1044511000101 OXIGENO").
_RE_COD_PEGADO = re.compile(r"^(?P<cod>[A-Z]{2,4}\d[A-Z0-9\-\.]*)\s+(?P<resto>.{4,})$")


def descripcion_del_texto(observacion: str) -> str:
    """El nombre del servicio tal como lo escribió FAMISANAR, sacado del texto."""
    t = " ".join((observacion or "").split())
    if not t:
        return ""
    for rx in (
        _RE_DESC_TARIFA,
        _RE_DESC_COBERTURA,
        _RE_DESC_AUTORIZACION,
        _RE_DESC_CANTIDAD,
        _RE_DESC_AUD_EXTRA,
    ):
        m = rx.search(t)
        if not m:
            continue
        desc = " ".join(m.group("desc").split()).strip(" .-")
        pegado = _RE_COD_PEGADO.match(desc)
        if pegado:
            desc = pegado.group("resto").strip()
        return desc[:300]
    return ""


def valor_unitario_del_texto(observacion: str) -> int:
    """El valor unitario que FAMISANAR declara haber facturado (0 si no viene)."""
    m = _RE_UNITARIO.search(" ".join((observacion or "").split()))
    return _num(m.group(1)) if m else 0


def codigo_servicio_del_texto(observacion: str) -> str:
    """El código del servicio, venga donde venga: detrás de la etiqueta CÓDIGO
    o pegado adelante del nombre ("… SERVICIO SIN COBERTURA  FMQ0113 CATETER
    INTRAVENOSO 20  CÓDIGO   VALOR UNITARIO…", donde la etiqueta va vacía)."""
    cod = extraer_cod_servicio(observacion)
    if cod:
        return cod
    t = " ".join((observacion or "").split())
    for rx in (_RE_DESC_COBERTURA, _RE_DESC_TARIFA, _RE_DESC_AUTORIZACION, _RE_DESC_CANTIDAD):
        m = rx.search(t)
        if not m:
            continue
        cuerpo = " ".join(m.group("desc").split()).strip(" .-")
        pegado = _RE_COD_PEGADO.match(cuerpo)
        if pegado:
            return pegado.group("cod")
        # "DUN0018" solo: el nombre ES el código.
        if re.fullmatch(r"[A-Z]{2,5}\d[A-Z0-9\-\.]*", cuerpo.upper()):
            return cuerpo.upper()
        break
    return ""


_RE_CANTIDAD_TEXTO = re.compile(r"DE\s+(\d+)\s*UNIDAD\(ES\)", re.IGNORECASE)
_RE_CANTIDAD_FACT = re.compile(r"C(?:ANT|NT)\s*F\w*\s*(\d+)", re.IGNORECASE)


def cantidad_del_texto(observacion: str) -> int:
    """Las unidades que FAMISANAR dice haber objetado (0 si no vienen)."""
    t = " ".join((observacion or "").split())
    m = _RE_CANTIDAD_TEXTO.search(t) or _RE_CANTIDAD_FACT.search(t)
    if not m:
        return 0
    try:
        return int(m.group(1))
    except ValueError:
        return 0


# ─── CROTIPOBJ: tipo de objeción por factura ─────────────────────────────────

GRUPO_CLINICO = "CL"


def crotipobj_factura(grupos: set[str]) -> int:
    """Tipo de objeción de la factura según sus grupos de concepto (2 letras).

    Los tres valores que reconoce DGH: **0 = ADMINISTRATIVA** (sólo TA/FA/SO/
    AU/CO…), **1 = MEDICA** (sólo CL) y **2 = MIXTA** (CL junto con cualquier
    administrativa). Se decide por FACTURA, no por renglón: todas las
    objeciones de una misma factura salen con el mismo valor.
    """
    tiene_cl = GRUPO_CLINICO in grupos
    tiene_admin = any(g != GRUPO_CLINICO for g in grupos)
    if tiene_cl and tiene_admin:
        return 2
    if tiene_cl:
        return 1
    return 0


# ─── Texto de la observación en el formato de trabajo ────────────────────────

_RE_VALOR_FINAL = re.compile(r"\$\s*([\d.,]+)\s*$")


def construir_crdobserv(codigo: str, observacion: str, valor: int) -> str:
    """CRDOBSERV = ``<código> <texto>$<valor>`` (formato de los archivos
    reales). Normaliza las corridas largas de espacios que traen los exports
    de FAMISANAR. Anti-duplicado con cuidado: quita el código del inicio si ya
    viene, y un ``$<monto>`` final SOLO si es el MISMO valor de la objeción.
    Si el monto final es otro (p. ej. "VALOR UNITARIO FACTURADO POR IPS
    $ 244,800" cuando la objeción es 207100), se CONSERVA — es información
    real del texto, no un duplicado (hallazgo de la revisión adversarial:
    18/37 filas del archivo real perdían el valor unitario)."""
    t = " ".join((observacion or "").split())
    cod = (codigo or "").strip()
    if cod and t.upper().startswith(cod.upper()):
        t = t[len(cod) :].strip()
    m = _RE_VALOR_FINAL.search(t)
    if m and _num(m.group(1)) == valor:
        t = t[: m.start()].strip()
    prefijo = f"{cod} " if cod else ""
    return f"{prefijo}{t}${valor}"


# ─── Regla 3 (DGH-06): ninguna celda de SLNSERPRO vacía ──────────────────────
#
# 04-11-2026, lote del 28-10-2026. DGH rechaza el archivo entero si un
# SLNSERPRO va vacío: «no puede ir ninguna celda de SLNSERPRO vacía, por eso le
# envié los archivos necesarios para analizar la glosa y colocar el servicio»
# (Yesid, 17-09-2026). Lo que el texto no identifica se completa con un servicio
# DE ESA MISMA FACTURA y va a REVISAR, como en NORSALUD y SEGUROS MUNDIAL. El
# código sale siempre del export del DGH, nunca de la cabeza.
AVISO_COMPLETADO = (
    "COMPLETADO (regla 3): el texto no identificó el servicio y se puso uno de la "
    "misma factura ({por_que}); confirmar antes de subir"
)


def _existe_en_la_factura(codigo: str | None, lineas: list[LineaDgh]) -> bool:
    """¿Ese código es de un renglón de la factura en el DGH?"""
    variantes = variantes_codigo(codigo) if codigo else set()
    return bool(variantes) and any(variantes & x.codigos for x in lineas)


def _cobertura(mias: set[str], linea: LineaDgh) -> float:
    """0..1 — qué tanto de lo que distingue al renglón del DGH (sus palabras,
    pesadas dentro de la factura) aparece en el texto de la objeción."""
    peso = linea.pesos or {}
    mejor = 0.0
    for tb in linea.palabras.values():
        masa = sum(peso.get(w, 1.0) for w in tb)
        if masa > 0:
            mejor = max(mejor, sum(peso.get(w, 1.0) for w in tb & mias) / masa)
    return mejor


# La causal habla de la estancia («El cargo por estancias…», «días en
# habitación») y el DGH la factura con otro nombre («INTERNACION ADULTOS…»,
# «SALA ESPECIAL»). Sin esto, las dos TA0101 del 28-10 se completaban en una
# GLUCOSA, porque compartían una sola letra suelta («u»).
_PALABRAS_DE_ESTANCIA = {"ESTANCIA", "ESTANCIAS", "HABITACION", "INTERNACION", "CAMA", "CAMAS"}
_RENGLON_DE_ESTANCIA = {"INTERNACION", "HABITACION", "ESTANCIA", "CAMA", "SALA", "CUIDADO"}
# La cobertura cuenta por tramos: un par de palabras sueltas no decide nada.
_LO_NOMBRA = 0.5
_LO_MENCIONA = 0.25


def _es_estancia(linea: LineaDgh) -> bool:
    return any(palabras_desc(d) & _RENGLON_DE_ESTANCIA for d in linea.descripciones)


# El código de glosa dice qué clase de servicio se glosa: la tercera y cuarta
# cifra del Manual Único (CL0101 estancia, CL0201 consulta, CO0601 dispositivo,
# CO0701 medicamento). Lote FAMISANAR_19_NOV (23-11-2026): tres glosas de la
# HUS0000583140 sin código (CL0101 por $1.315.200, y CL0201 y SO0201 por $85.500)
# decían «ESTANCIA … POR INOPORTUNIDAD EN VALORACION POR PSIQUIATRIA», y se
# completaron las tres en la VALORACION POR PSICOLOGO de $35.500: compartían la
# palabra «VALORACION». Eran 3 días de la INTERNACION y la CONSULTA DE URGENCIAS.
_RENGLON_DE_CONSULTA = {"CONSULTA", "INTERCONSULTA", "VALORACION"}
_RE_CODIGO_DE_GLOSA = re.compile(r"[A-Z]{2}(\d{2})\d{2}")
# En la facturación, «incluido en la estancia» no glosa la estancia sino lo que
# va incluido en ella (catálogo del Manual Único): la FA0102 glosa consultas y
# la FA0105 cualquier servicio. Lote del 11-NOV: la FA0105 de la HUS0000579049
# era una GLUCOMETRIA «incluida en control de constantes».
_CLASE_POR_CODIGO: dict[str, str | None] = {"FA0102": "consulta", "FA0105": None}
# El código del medicamento en el DGH: el CUM («211363-3») o el IUM, el código
# largo de una cifra, una letra y 13 o 14 cifras («1P1061681002100», como el
# «1O1044511000101 OXIGENO» de más arriba). Lote FAMISANAR_20_NOV (25-11-2026):
# la HUS0000583234 tiene el POTASIO CLORURO con los dos códigos, y el del IUM no
# contaba como medicamento; las dos glosas del de SICMAFARMA ($3.800 y $7.600)
# se completaron en el del CUM, que ya estaba glosado entero.
_RE_CUM = re.compile(r"\d+-\d+")
_RE_IUM = re.compile(r"\d[A-Z]\d{13,14}")


def clase_de_la_glosa(codigo_glosa: object) -> str | None:
    """La clase de servicio que dice el código de glosa, o None si no dice una
    que se sepa reconocer en el export (los demás grupos no se filtran)."""
    codigo = str(codigo_glosa or "").strip().upper()
    if codigo in _CLASE_POR_CODIGO:
        return _CLASE_POR_CODIGO[codigo]
    m = _RE_CODIGO_DE_GLOSA.fullmatch(codigo)
    if not m:
        return None
    return {"01": "estancia", "02": "consulta", "06": "dispositivo", "07": "medicamento"}.get(
        m.group(1)
    )


def es_de_la_clase(linea: LineaDgh, clase: str | None) -> bool:
    """Si el renglón del DGH es de esa clase de servicio."""
    codigo = str(linea.codigo or "").strip().upper()
    if clase == "estancia":
        return _es_estancia(linea)
    if clase == "consulta":
        return codigo.startswith("890") or any(
            palabras_desc(d) & _RENGLON_DE_CONSULTA for d in linea.descripciones
        )
    if clase == "dispositivo":
        return codigo.startswith(("FMQ", "FMO", "OPF"))
    if clase == "medicamento":
        return bool(linea.cod_med) and bool(_RE_CUM.fullmatch(codigo) or _RE_IUM.fullmatch(codigo))
    return False


def cruce_contra_la_clase(cruce: Cruce, codigo_glosa: object, lineas: list[LineaDgh]) -> str | None:
    """Si el cruce es débil (BAJA) y su renglón no es de la clase que dice el
    código de glosa, aunque la factura sí tiene renglones de esa clase, devuelve
    esa clase: el renglón no vale y la objeción se completa con uno de su clase.

    Lote FAMISANAR_20_NOV (25-11-2026): «SE OBJETA ESTANCIA DEL 22 OCT POR
    INOPORTUNIDAD EN REALIZACION DE RMN», CL0101 por $438.400 en la
    HUS0000581682, cruzó débil con el CATETER INTRAVENOSO 22 ($5.800) por el
    «22» de la fecha. Era un día de la INTERNACION ($438.400 por día). Un cruce
    ALTA o MEDIA no se toca: ahí el texto nombra el servicio (en el lote del
    11-NOV, FAMISANAR glosó con TA0201 la SALA DE OBSERVACION, y así es).
    """
    if cruce.linea is None or cruce.confianza != "BAJA":
        return None
    clase = clase_de_la_glosa(codigo_glosa)
    if clase is None or es_de_la_clase(cruce.linea, clase):
        return None
    if not any(es_de_la_clase(x, clase) for x in lineas):
        return None
    return clase


def nota_del_cruce_descartado(linea: LineaDgh, clase: str, codigo_glosa: object) -> str:
    """Lo que dice REVISAR del cruce débil que no valió por la clase."""
    return (
        f"el cruce débil daba «{linea.descripcion}» ({linea.codigo}), "
        f"que no es de {clase} como dice la glosa {codigo_glosa}"
    )


def _anotar_descartados(
    descartados: dict[int, str], trazas: list[dict] | None, indice_traza: dict[int, int]
) -> None:
    """Pone en la traza de cada renglón la nota del cruce que se descartó."""
    for pos, nota in descartados.items():
        i = indice_traza.get(pos, -1)
        if trazas is not None and 0 <= i < len(trazas):
            tz = trazas[i]
            tz["motivos"] = f"{tz['motivos']}; {nota}" if tz["motivos"] else nota
            tz["aviso"] = f"{tz['aviso']} ({nota})" if tz["aviso"] else nota


def completar_con_la_factura(
    lineas: list[LineaDgh], texto: str, valor: int, cabe=None, codigo_glosa: object = ""
) -> tuple[LineaDgh, str]:
    """El renglón de la factura con que se completa una objeción que no cruzó.

    Primero, si el código de glosa dice la clase de servicio (estancia,
    consulta, dispositivo o medicamento) y la factura tiene renglones de esa
    clase, se escoge entre ellos (`clase_de_la_glosa`).

    Después, como en NORSALUD y MUNDIAL, por puntos: 2 si el texto nombra el
    renglón (sus palabras propias, pesadas dentro de la factura, aparecen en la
    objeción) y 1 si solo lo menciona; 1 más si vale lo mismo que lo objetado
    (2 si además es de la clase del código: pesa tanto como el nombre), y 1 más
    si la objeción es de estancia y el renglón también. Entre iguales: uno donde
    todavía quepa lo objetado (`cabe`, el tope que pone DGH por código), uno
    libre, uno que alcance para lo objetado y el de valor más cercano. Devuelve
    también el porqué, para REVISAR.
    """
    mias = {w for w in palabras_desc(norm_desc(texto)) if len(w) >= 3 or w.isdigit()}
    de_estancia = bool(mias & _PALABRAS_DE_ESTANCIA)
    clase = clase_de_la_glosa(codigo_glosa)
    hay_de_la_clase = clase is not None and any(es_de_la_clase(x, clase) for x in lineas)

    def de_la_clase(x: LineaDgh) -> bool:
        return hay_de_la_clase and es_de_la_clase(x, clase)

    def vale_lo_mismo(x: LineaDgh) -> bool:
        return abs(x.valor - valor) < 1 or abs(x.unitario - valor) < 1

    def nombre(x: LineaDgh) -> int:
        cob = _cobertura(mias, x)
        return 2 if cob >= _LO_NOMBRA else 1 if cob >= _LO_MENCIONA else 0

    def puntos(x: LineaDgh) -> int:
        por_valor = vale_lo_mismo(x) * (2 if de_la_clase(x) else 1)
        return nombre(x) + por_valor + (de_estancia and _es_estancia(x))

    def clave(x: LineaDgh) -> tuple:
        return (
            de_la_clase(x) or not hay_de_la_clase,
            puntos(x),
            cabe(x) if cabe else True,
            x.usos == 0,
            x.valor >= valor,
            -x.usos,
            -abs(x.valor - valor),
        )

    elegido = max(lineas, key=clave)
    partes = []
    if de_la_clase(elegido):
        partes.append(f"la glosa {codigo_glosa} es de {clase}, y «{elegido.descripcion}» también")
    if nombre(elegido) == 2:
        partes.append(f"el texto nombra «{elegido.descripcion}»")
    elif nombre(elegido) == 1:
        partes.append(f"el texto menciona «{elegido.descripcion}»")
    if vale_lo_mismo(elegido):
        partes.append("vale lo mismo que lo objetado")
    if de_estancia and _es_estancia(elegido):
        partes.append(f"la objeción es de estancia y «{elegido.descripcion}» también")
    por_que = (
        " y ".join(partes) if partes else f"ninguno se parece; se puso «{elegido.descripcion}»"
    )
    empatan = sorted(
        {
            x.descripcion
            for x in lineas
            if x.codigo != elegido.codigo and clave(x)[:3] == clave(elegido)[:3]
        }
    )
    if empatan and puntos(elegido) > 0:
        por_que += f"; empata con {' / '.join(empatan[:3])}"
    if cabe and not cabe(elegido):
        por_que += "; OJO: con este, lo objetado del código pasa lo que DGH tiene facturado"
    elif elegido.valor < valor:
        por_que += (
            f"; OJO: el renglón vale ${elegido.valor:,}".replace(",", ".")
            + ", menos de lo objetado"
        )
    return elegido, por_que


def _linea_de(codigo: object, lineas: list[LineaDgh]) -> LineaDgh | None:
    """El renglón del DGH al que corresponde lo escrito (129A02 → 129A02H)."""
    variantes = variantes_codigo(codigo) if codigo else set()
    return next((x for x in lineas if variantes & x.codigos), None)


def _codigo_del_dgh(codigo: object, lineas: list[LineaDgh]) -> str:
    """El código del renglón del DGH al que corresponde lo escrito (129A02 →
    129A02H), o lo escrito tal cual si no está en la factura."""
    linea = _linea_de(codigo, lineas)
    return linea.codigo if linea is not None else str(codigo or "")


def completar_vacios(
    registros: list[dict],
    por_completar: list[tuple[int, str, int]],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    trazas: list[dict] | None,
    indice_traza: dict[int, int] | None = None,
) -> int:
    """Pone en cada registro de `por_completar` (posición, texto, valor) un
    servicio de su misma factura y lo marca en su traza. `indice_traza` dice qué
    traza es de cada registro (por defecto, la de la misma posición). Devuelve
    cuántos completó; los de una factura que no está en el DGH quedan vacíos (y
    `verificar_reglas` lo dice).

    DGH junta lo objetado por código y causal, y no deja pasar lo que el código
    tiene facturado (se vio con AXA, 19-10-2026): se prefiere un renglón donde
    todavía quepa, contando lo que ya tienen los renglones llenos."""
    if servicios_dgh is None:
        return 0
    facturado: dict[tuple[str, str], int] = defaultdict(int)
    for factura, lineas in servicios_dgh.items():
        for x in lineas:
            facturado[(factura, x.codigo)] += x.valor
    objetado: dict[tuple[str, str, str], int] = defaultdict(int)
    for reg in registros:
        if reg["SLNSERPRO"] not in (None, ""):
            fac = factura_larga(reg["CRNCXC"])
            cod = _codigo_del_dgh(reg["SLNSERPRO"], servicios_dgh.get(fac, []))
            objetado[(fac, cod, str(reg["CRNCONOBJ"] or ""))] += _num(reg["CROVALOBJ"])
    hechos = 0
    for pos, texto, valor in por_completar:
        reg = registros[pos]
        fac = factura_larga(reg["CRNCXC"])
        concepto = str(reg["CRNCONOBJ"] or "")
        lineas = servicios_dgh.get(fac, [])
        if not lineas:
            continue

        def cabe(x: LineaDgh) -> bool:
            return objetado[(fac, x.codigo, concepto)] + valor <= facturado[(fac, x.codigo)] + 0.5

        linea, por_que = completar_con_la_factura(lineas, texto, valor, cabe, concepto)
        linea.usos += 1
        objetado[(fac, linea.codigo, concepto)] += valor
        reg["SLNSERPRO"] = linea.codigo
        hechos += 1
        i = (indice_traza or {}).get(pos, pos)
        if trazas is not None and 0 <= i < len(trazas):
            tz = trazas[i]
            tz["cod_dgh"] = linea.codigo
            tz["servicio_dgh"] = linea.descripcion
            tz["unitario_dgh"] = linea.unitario
            tz["centro_costo"] = linea.centro_costo
            tz["confianza"] = "BAJA"
            tz["motivos"] = f"completado con la factura: {por_que}"
            tz["aviso"] = AVISO_COMPLETADO.format(por_que=por_que)
    return hechos


# ─── Transformación FAMISANAR → 16 columnas ──────────────────────────────────


def construir_registros(
    ruta: Path,
    fecha: _dt.datetime,
    consecutivo: int,
    codigo_sufijo: str,
    mapa_codigos: dict[str, str] | None,
    mapa_servicios: dict[str, str] | None = None,
    homologar: bool = True,
    servicios_dgh: dict[str, list[LineaDgh]] | None = None,
    trazas: list[dict] | None = None,
    omitidos: list[dict] | None = None,
) -> list[dict]:
    """Lee el Excel de FAMISANAR y devuelve una lista de dicts, uno por
    objeción, con las 16 columnas del formato de trabajo. Con `homologar`
    (default), el código de servicio extraído del texto se convierte al del
    HUS (ver homologar_cod_servicio); `mapa_servicios` agrega equivalencias
    explícitas (p. ej. los dispositivos 9101xxxx).

    Con `servicios_dgh` (el export de servicios facturados del DGH) se busca
    además, factura por factura, de qué servicio habla cada objeción: cuando
    el cruce es confiable, SLNSERPRO queda con el código REAL del hospital. Si
    no lo es, se deja lo que se sabía por el texto y el renglón queda marcado
    para revisión. CTNCENCOS va siempre vacía (ver el comentario abajo).

    `trazas`, si se pasa, recibe un dict por objeción con el detalle del cruce
    (qué se leyó del texto, con qué renglón del DGH cruzó y por qué). Va aparte
    para que cada registro conserve exactamente las 16 columnas del formato.

    El renglón TOTAL del pie del archivo no es una objeción: no entra, y se
    anota en `omitidos` para avisarlo con la cifra.
    """
    try:
        from openpyxl import load_workbook
    except ImportError:
        sys.stderr.write("ERROR: falta openpyxl. py -m pip install openpyxl\n")
        sys.exit(2)

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    ws = wb.active
    filas = ws.iter_rows(values_only=True)
    try:
        headers = list(next(filas))
    except StopIteration:
        logger.warning(f"  {ruta.name}: hoja vacía")
        return []
    try:
        idx = _resolver_columnas(headers, ruta)
    except ValueError:
        # Se cierra antes de avisar (24-10-2026): en Windows el Excel abierto no
        # deja borrar la carpeta temporal de la pantalla y el aviso se perdía.
        wb.close()
        raise

    consec_por_factura: dict[str, int] = {}
    sin_codigo = 0
    cruces: dict[str, int] = defaultdict(int)
    homologados: dict[str, int] = defaultdict(int)
    sin_regla: dict[str, str] = {}

    registros: list[dict] = []
    por_completar: list[tuple[int, str, int]] = []
    indice_traza: dict[int, int] = {}
    # El cruce débil que se descartó por la clase de la glosa, para decirlo en
    # la traza: {posición del registro: nota}.
    descartados: dict[int, str] = {}
    for n, r in enumerate(filas, start=2):
        if r is None:
            continue
        factura_raw = str(_cell(r, idx, "factura") or "").strip()
        if es_renglon_de_total(factura_raw):
            anotar_omitido(omitidos, n, OMITIDO_TOTAL, _num(_cell(r, idx, "valor")), factura_raw)
            continue
        observacion = str(_cell(r, idx, "observacion") or "").strip()
        cod_dev = str(_cell(r, idx, "codigo_devolucion") or "").strip()
        if not factura_raw and not observacion and not cod_dev:
            continue

        crncxc = factura_larga(factura_raw)
        if crncxc not in consec_por_factura:
            consec_por_factura[crncxc] = consecutivo + len(consec_por_factura)
        codigo = codigo_objecion(cod_dev, codigo_sufijo, mapa_codigos)
        valor = _num(_cell(r, idx, "valor"))
        cod_servicio = codigo_servicio_del_texto(observacion)
        cod_famisanar, regla = "", ""
        if not cod_servicio:
            sin_codigo += 1
        elif homologar:
            cod_famisanar = cod_servicio
            cod_servicio, regla = homologar_cod_servicio(cod_famisanar, mapa_servicios)
            homologados[regla] += 1

        # Cruce contra los servicios que el DGH tiene facturados en ESA factura.
        cruce = Cruce()
        if servicios_dgh is not None:
            cruce = resolver_servicio(
                servicios_dgh.get(crncxc, []),
                codigo=cod_famisanar or cod_servicio,
                descripcion=descripcion_del_texto(observacion),
                valor=valor,
                valor_unitario=valor_unitario_del_texto(observacion),
                cantidad=cantidad_del_texto(observacion),
            )
            clase = cruce_contra_la_clase(cruce, codigo, servicios_dgh.get(crncxc, []))
            if clase is not None and not _existe_en_la_factura(
                cod_servicio, servicios_dgh.get(crncxc, [])
            ):
                descartados[len(registros)] = nota_del_cruce_descartado(cruce.linea, clase, codigo)
                cruce = Cruce()
            cruces[cruce.confianza] += 1
            if cruce.linea is not None:
                # Manda el código del hospital: es el que DGH reconoce.
                cod_servicio = cruce.linea.codigo or cod_servicio
        # Dispositivos FAMISANAR (9101xxxx…) sin equivalencia HUS: se reportan
        # para completar el mapa con el maestro, pero sólo los que el cruce
        # contra el DGH tampoco pudo ubicar — con el export a la mano la
        # mayoría se resuelve sola y no hay nada que cargar al mapa.
        if (
            cod_famisanar
            and regla == "igual"
            and not re.fullmatch(r"\d{6}", cod_famisanar)
            and cruce.linea is None
        ):
            sin_regla[cod_famisanar] = observacion[:60]

        # Regla 3 (DGH-06): si el cruce no dio con el servicio y lo que dice el
        # texto no es un código de ESA factura en el DGH, se completa abajo.
        if (
            servicios_dgh is not None
            and cruce.linea is None
            and not _existe_en_la_factura(cod_servicio, servicios_dgh.get(crncxc, []))
        ):
            por_completar.append((len(registros), observacion, valor))
            # La traza de este registro es la que se agrega enseguida.
            indice_traza[len(registros)] = len(trazas) if trazas is not None else -1
        registros.append(
            {
                "CDCONSEC": str(consec_por_factura[crncxc]),
                "CDFECDOC": fecha,
                "CRNCXC": crncxc,
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": codigo,
                "SLNSERPRO": cod_servicio or None,
                "IDRIPS": None,
                # CTNCENCOS va SIEMPRE vacía en el archivo de FAMISANAR (regla
                # del área). El export del DGH sólo trae el NOMBRE del centro
                # de costo ("URGENCIAS ADULTOS") y esta columna es de código,
                # así que llenarla con el nombre sería escribir un dato que no
                # corresponde. El nombre sí queda en el reporte de cruce, para
                # que el auditor pueda ubicar el renglón.
                "CTNCENCOS": None,
                "CROVALOBJ": valor,
                "CRDOBSERV": construir_crdobserv(codigo, observacion, valor),
                "CROTIPOBJ": 0,  # placeholder: se calcula por factura abajo
            }
        )
        if trazas is not None:
            trazas.append(
                traza(
                    factura=crncxc,
                    codigo_objecion=codigo,
                    valor=valor,
                    cod_entidad=codigo_servicio_del_texto(observacion),
                    desc_entidad=descripcion_del_texto(observacion),
                    unitario_entidad=valor_unitario_del_texto(observacion),
                    observacion=observacion,
                    cruce=cruce,
                )
            )
    wb.close()

    completados = completar_vacios(registros, por_completar, servicios_dgh, trazas, indice_traza)
    _anotar_descartados(descartados, trazas, indice_traza)
    if completados:
        logger.info(
            f"  Regla 3: {completados} objeciones sin servicio identificado se completaron "
            "con un servicio de su misma factura (van a la hoja REVISAR)."
        )

    # CROTIPOBJ por factura según la mezcla de conceptos.
    grupos_por_factura: dict[str, set[str]] = defaultdict(set)
    for reg in registros:
        grupos_por_factura[reg["CRNCXC"]].add(str(reg["CRNCONOBJ"])[:2].upper())
    for reg in registros:
        reg["CROTIPOBJ"] = crotipobj_factura(grupos_por_factura[reg["CRNCXC"]])

    if sin_codigo:
        logger.info(
            f"  ⚠ {sin_codigo} objeciones sin código de servicio en el texto "
            "(filas 'AUD EXTRA'): SLNSERPRO queda vacío."
        )
    if homologar and homologados:
        partes = []
        if homologados.get("igual"):
            partes.append(f"{homologados['igual']} tal cual (CUPS/otros)")
        if homologados.get("letra"):
            partes.append(f"{homologados['letra']} con letra FAMISANAR quitada (U/P…)")
        if homologados.get("mapa"):
            partes.append(f"{homologados['mapa']} por mapa de equivalencias")
        logger.info(f"  Homologación de códigos de servicio: {', '.join(partes)}.")
    if servicios_dgh is not None:
        total = sum(cruces.values()) or 1
        ubicados = cruces["ALTA"] + cruces["MEDIA"]
        logger.info(
            f"  Cruce contra los servicios del DGH: {ubicados} de {total} servicios "
            f"ubicados con confianza alta/media ({ubicados / total:.0%})."
        )
        logger.info(
            f"    ALTA={cruces['ALTA']}  MEDIA={cruces['MEDIA']}  BAJA={cruces['BAJA']}  "
            f"SIN CRUCE={cruces['SIN CRUCE']}  → revisar {cruces['BAJA'] + cruces['SIN CRUCE']}."
        )
    if sin_regla:
        logger.warning(
            f"  ⚠ {len(sin_regla)} códigos de FAMISANAR SIN equivalencia HUS conocida "
            "(dispositivos): quedan tal cual. Completalos con --mapa-servicios:"
        )
        for cod, desc in sorted(sin_regla.items()):
            logger.warning(f"      {cod}  ← {desc}…")
    return registros


# ─── Lo que DGH no deja objetar: los dobles y el copago ──────────────────────
#
# 23-11-2026. Dos lotes seguidos (11-NOV y 18-NOV) volvieron de DGH con «El
# VALOR OBJECION no puede ser mayor al valor del servicio»: eran facturas con
# copago, y DGH no deja objetar más de lo que paga FAMISANAR. Se arreglaron a
# mano, y Yesid pidió que el botón lo haga solo: «dale, póngaselo al botón de
# famisanar». La lógica vive en `tools/_topes_dgh.py`.


def ajustar_lo_que_dgh_no_deja(
    registros: list[dict],
    trazas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]],
    ruta_dgh: Path | None = None,
    errores: list[Path] | None = None,
    avisos: list[str] | None = None,
    fuera: list[dict] | None = None,
) -> None:
    """Sobre los renglones recién armados (uno a uno con `trazas`):

    1. los dobles (DGH-19): el servicio glosado más veces de las que está
       facturado, con la misma glosa o con otra por el mismo valor, queda con
       lo que cabe y la nota; lo que sale va a `fuera`, para la hoja REVISAR.
       Lo de la glosa repetida con otro código se completa en otros servicios
       de la factura (`completar_los_dobles`), después del copago;
    2. el copago: avisa las facturas con un saldo menor que lo facturado y,
       con el archivo de errores de DGH (`errores`), pone el tope y completa
       lo que no cabe en otros suministros de la factura (P-241, OT-11);
    3. el tope por lo facturado (DGH-09): lo que todavía pasa lo que el
       servicio tiene facturado en el DGH baja a lo facturado, y lo bajado se
       completa en otros servicios de la factura (FAMISANAR 23-NOV, 26-11-2026).

    CROTIPOBJ se vuelve a calcular por factura, porque lo completado puede
    traer otra clase de glosa. Lo que pasó va a `avisos`.
    """
    if len(trazas) != len(registros):
        raise ValueError(
            "Los renglones y su detalle del cruce no van uno a uno: no se puede ajustar el "
            "copago ni los dobles."
        )
    if avisos is None:
        avisos = []
    repetidos: list[tuple[dict, dict]] = []
    salidas = aplicar_dobles(registros, trazas, servicios_dgh, repetidos)
    if fuera is not None:
        fuera.extend(salidas)
    saldos = leer_saldos(ruta_dgh) if ruta_dgh is not None else {}
    con_copago = facturas_con_copago((r["CRNCXC"] for r in registros), servicios_dgh, saldos)
    mensajes, otros = leer_errores_al_grabar(errores) if errores else ({}, {})
    resultados = (
        topar_y_completar(
            registros, trazas, servicios_dgh, mensajes, ENTIDAD, con_copago=set(con_copago)
        )
        if mensajes
        else []
    )
    # Lo que todavía pasa lo facturado del servicio baja a lo facturado (DGH-09).
    bajado, salen = topar_al_facturado(registros, trazas, servicios_dgh)
    if fuera is not None:
        fuera.extend(salen)
    # Lo de la glosa repetida con otro código, y lo que bajó el tope, se
    # completa en otros servicios de la factura, después del copago: «la glosa
    # es por 19 y me da un archivo por 15» (Yesid, 25-11-2026).
    tasas = {r.factura: r.tasa for r in resultados if r.tasa is not None}
    completado, _ = completar_los_dobles(
        registros, trazas, servicios_dgh, repetidos, ENTIDAD, tasas, con_copago
    )
    _, no_cabe = completar_los_dobles(
        registros, trazas, servicios_dgh, bajado, ENTIDAD, tasas, con_copago
    )
    avisos.extend(aviso_de_los_dobles(salidas, ENTIDAD, completado))
    avisos.extend(aviso_del_tope(bajado, ENTIDAD, no_cabe))
    documentos = {" ".join(str(r["CDCONSEC"]).split()) for r in registros}
    del_total, otros = avisos_del_total(registros, otros, ENTIDAD)
    avisos.extend(
        avisos_del_copago(
            con_copago, resultados, documentos, mensajes, otros, ENTIDAD, bool(errores)
        )
    )
    avisos.extend(del_total)
    grupos_por_factura: dict[str, set[str]] = defaultdict(set)
    for reg in registros:
        grupos_por_factura[reg["CRNCXC"]].add(str(reg["CRNCONOBJ"])[:2].upper())
    for reg in registros:
        reg["CROTIPOBJ"] = crotipobj_factura(grupos_por_factura[reg["CRNCXC"]])


# ─── Completar un OBJECIONES ya armado (--completar) ──────────────────────────
#
# 04-11-2026. Yesid mandó el OBJECIONES del lote del 28-10 ya armado (760
# renglones, de la pantalla «Objeciones DGH»), con 62 SLNSERPRO vacíos, y el
# export de servicios del DGH. No hace falta el archivo de FAMISANAR: el texto
# de cada objeción viaja en CRDOBSERV («<código> <texto>$<valor>»). Solo se
# llenan las celdas de SLNSERPRO vacías; una celda que ya viene llena no se
# toca nunca (regla de oro de Yesid), ni se cambia un valor ni se quita un
# renglón (DGH-08).
_RE_VALOR_AL_FINAL = re.compile(r"\$\s*[\d.,]+\s*$")


def _texto_de_crdobserv(crdobserv: object, codigo: str) -> str:
    """El texto de FAMISANAR que guarda CRDOBSERV, sin el código del principio
    ni el «$valor» del final (lo que agrega `construir_crdobserv`)."""
    t = " ".join(str(crdobserv or "").split())
    if codigo and t.upper().startswith(codigo.upper()):
        t = t[len(codigo) :].strip()
    return _RE_VALOR_AL_FINAL.sub("", t).strip()


def completar_objeciones_armadas(
    ruta: Path,
    servicios_dgh: dict[str, list[LineaDgh]],
    homologar: bool = True,
    mapa_servicios: dict[str, str] | None = None,
    trazas: list[dict] | None = None,
    recruzar: bool = False,
) -> list[dict]:
    """Los renglones de un OBJECIONES de 16 columnas ya armado, con el SLNSERPRO
    vacío completado: primero por el cruce de siempre con el texto de CRDOBSERV,
    y lo que no cruce, con un servicio de su misma factura (regla 3). `trazas`
    recibe una fila por cada renglón que estaba vacío (los llenos no se tocan).

    Con `recruzar` se cruzan otra vez TODOS los renglones, también los llenos, y
    el que cambia de código va a REVISAR diciendo qué traía. Solo cuando el
    auditor dice que esas celdas salieron del botón y no las llenó él: el
    04-11-2026, del OBJECIONES del 28-10, «Salieron del botón: cruzar todo»."""
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        ws = wb["OBJECIONES"] if "OBJECIONES" in wb.sheetnames else wb.active
        filas = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    encabezado = [str(h or "").strip().upper() for h in (filas[0] if filas else ())][:16]
    if encabezado != list(COLUMNAS_DISPENSARIO):
        raise ValueError(
            f"{ruta.name} no es un OBJECIONES de 16 columnas (CDCONSEC … CROTIPOBJ): "
            "--completar es para el archivo ya armado. El archivo de FAMISANAR va con --entrada."
        )
    registros = [
        dict(zip(COLUMNAS_DISPENSARIO, list(r[:16]) + [None] * (16 - len(r[:16]))))
        for r in filas[1:]
        if r and any(c not in (None, "") for c in r[:16])
    ]

    # Con --recruzar, lo que traía cada celda se guarda para decir qué cambió, y
    # la celda se cruza como si viniera vacía (antes de contar los usados).
    traian: dict[int, str] = {}
    if recruzar:
        for pos, reg in enumerate(registros):
            if reg["SLNSERPRO"] not in (None, ""):
                traian[pos] = str(reg["SLNSERPRO"])
                reg["SLNSERPRO"] = None

    # Los renglones del DGH que ya tienen su objeción en el archivo cuentan como
    # usados: así lo que se completa busca primero uno libre.
    for reg in registros:
        cod = reg["SLNSERPRO"]
        if cod in (None, ""):
            continue
        lineas = [
            x
            for x in servicios_dgh.get(factura_larga(reg["CRNCXC"]), [])
            if variantes_codigo(cod) & x.codigos
        ]
        if not lineas:
            continue
        valor = a_entero(reg["CROVALOBJ"])
        libres = [x for x in lineas if x.usos == 0]
        usado = next((x for x in libres if abs(x.valor - valor) < 1), None)
        usado = usado or (libres[0] if libres else min(lineas, key=lambda x: x.usos))
        usado.usos += 1

    por_completar: list[tuple[int, str, int]] = []
    dejados: list[tuple[int, str, int]] = []
    indice_traza: dict[int, int] = {}
    # El cruce débil que no valió por la clase de la glosa (como al armar).
    descartados: dict[int, str] = {}
    clase_descartada: dict[int, str] = {}
    venian = {pos for pos, reg in enumerate(registros) if reg["SLNSERPRO"] not in (None, "")}
    for pos, reg in enumerate(registros):
        if pos in venian:
            continue
        codigo = str(reg["CRNCONOBJ"] or "").strip()
        texto = _texto_de_crdobserv(reg["CRDOBSERV"], codigo)
        valor = a_entero(reg["CROVALOBJ"])
        crncxc = factura_larga(reg["CRNCXC"])
        cod_texto = codigo_servicio_del_texto(texto)
        cod_hus = cod_texto
        if homologar and cod_texto:
            cod_hus, _ = homologar_cod_servicio(cod_texto, mapa_servicios)
        de_la_factura = servicios_dgh.get(crncxc, [])
        cruce = resolver_servicio(
            de_la_factura,
            codigo=cod_texto or cod_hus,
            descripcion=descripcion_del_texto(texto),
            valor=valor,
            valor_unitario=valor_unitario_del_texto(texto),
            cantidad=cantidad_del_texto(texto),
        )
        clase = cruce_contra_la_clase(cruce, codigo, de_la_factura)
        if clase is not None and not _existe_en_la_factura(cod_hus, de_la_factura):
            descartados[pos] = nota_del_cruce_descartado(cruce.linea, clase, codigo)
            clase_descartada[pos] = clase
            cruce = Cruce()
        if trazas is not None:
            indice_traza[pos] = len(trazas)
            trazas.append(
                traza(
                    factura=crncxc,
                    codigo_objecion=codigo,
                    valor=valor,
                    cod_entidad=cod_texto,
                    desc_entidad=descripcion_del_texto(texto),
                    unitario_entidad=valor_unitario_del_texto(texto),
                    observacion=texto,
                    cruce=cruce,
                )
            )
        if cruce.linea is not None:
            reg["SLNSERPRO"] = cruce.linea.codigo
        elif (
            pos in traian
            and _existe_en_la_factura(traian[pos], de_la_factura)
            and (
                pos not in clase_descartada
                or es_de_la_clase(_linea_de(traian[pos], de_la_factura), clase_descartada[pos])
            )
        ):
            # Con --recruzar, si el cruce no identifica el servicio, cambiar lo
            # que traía la celda por otro relleno sería cambiar una adivinanza
            # por otra: se queda lo que traía, si es de la factura y cabe, con
            # la forma del código que usa el DGH (129A02 → 129A02H). Si el cruce
            # se descartó por la clase, solo si lo que traía es de esa clase.
            reg["SLNSERPRO"] = _codigo_del_dgh(traian[pos], de_la_factura)
            dejados.append((pos, texto, valor))
        else:
            por_completar.append((pos, texto, valor))
    por_completar += _los_que_no_caben(registros, dejados, servicios_dgh)
    completar_vacios(registros, por_completar, servicios_dgh, trazas, indice_traza)
    if trazas is not None:
        for pos, _texto, _valor in dejados:
            lineas = servicios_dgh.get(factura_larga(registros[pos]["CRNCXC"]), [])
            dejado = _codigo_del_dgh(traian[pos], lineas)
            if registros[pos]["SLNSERPRO"] != dejado or pos not in indice_traza:
                continue
            tz = trazas[indice_traza[pos]]
            linea = next((x for x in lineas if x.codigo == dejado), None)
            tz["cod_dgh"] = dejado
            tz["servicio_dgh"] = linea.descripcion if linea else ""
            tz["unitario_dgh"] = linea.unitario if linea else ""
            tz["centro_costo"] = linea.centro_costo if linea else ""
            tz["confianza"] = "YA VENÍA"
            tz["aviso"] = (
                f"{AVISO_DEJADO} ({traian[pos]}"
                + (f", que en el DGH es {dejado}" if dejado != traian[pos] else "")
                + "); confirmar antes de subir"
            )
    if trazas is not None:
        for pos, antes in traian.items():
            ahora = str(registros[pos]["SLNSERPRO"] or "")
            if ahora == antes or pos not in indice_traza:
                continue
            tz = trazas[indice_traza[pos]]
            cambio = f"CAMBIÓ: el archivo traía {antes} y ahora va {ahora}"
            tz["aviso"] = f"{cambio} — {tz['aviso']}" if tz["aviso"] else cambio
        _anotar_descartados(descartados, trazas, indice_traza)
        trazas.extend(revisar_lo_que_venia(registros, venian, servicios_dgh))
        _avisar_doble_glosa(registros, servicios_dgh, trazas, indice_traza)
    return registros


AVISO_DOBLE_GLOSA = (
    "LA ENTIDAD GLOSA DOS VECES EL MISMO SERVICIO ({causales}): suman {suma} y el "
    "DGH tiene facturado {tope}. DGH suma los códigos de un servicio y devuelve el "
    "archivo («El TOTAL de conceptos objetados al servicio…», lote FAMISANAR del "
    "20-NOV). Aquí no se quita ningún renglón (DGH-08): si es la misma glosa con otro "
    "código, arme el lote otra vez desde el archivo de FAMISANAR, que deja una, con la "
    "nota (DGH-19)"
)


def _avisar_doble_glosa(
    registros: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]],
    trazas: list[dict],
    indice_traza: dict[int, int],
) -> None:
    """Marca en REVISAR el servicio glosado con dos o más causales cuya suma pasa
    lo facturado. No cambia la plata: lo decide el auditor."""
    facturado: dict[tuple[str, str], int] = defaultdict(int)
    for factura, lineas in servicios_dgh.items():
        for x in lineas:
            facturado[(factura, x.codigo)] += x.valor
    por_servicio: dict[tuple[str, str], list[int]] = defaultdict(list)
    for pos, reg in enumerate(registros):
        if reg["SLNSERPRO"] not in (None, ""):
            fac = factura_larga(reg["CRNCXC"])
            por_servicio[
                (fac, _codigo_del_dgh(reg["SLNSERPRO"], servicios_dgh.get(fac, [])))
            ].append(pos)
    for (fac, cod), posiciones in por_servicio.items():
        causales = sorted({str(registros[p]["CRNCONOBJ"] or "") for p in posiciones})
        suma = sum(_num(registros[p]["CROVALOBJ"]) for p in posiciones)
        if len(causales) < 2 or suma <= facturado[(fac, cod)] + 0.5:
            continue
        aviso = AVISO_DOBLE_GLOSA.format(
            causales=" y ".join(causales), suma=a_texto(suma), tope=a_texto(facturado[(fac, cod)])
        )
        for p in posiciones:
            i = indice_traza.get(p)
            if i is not None:
                tz = trazas[i]
                tz["aviso"] = f"{tz['aviso']} — {aviso}" if tz["aviso"] else aviso


AVISO_VENIA = "VENÍA LLENO y no se tocó: {que}. Decide el auditor"
AVISO_DEJADO = "El cruce no identificó el servicio: se dejó el que traía el archivo"


def _los_que_no_caben(
    registros: list[dict], dejados: list[tuple[int, str, int]], servicios_dgh
) -> list[tuple[int, str, int]]:
    """De los renglones que se quedaron con lo que traían, los que hacen pasar lo
    objetado del código y la causal de lo que el DGH tiene facturado: se vacían
    para completarlos con otro renglón de la factura (DGH los rechazaría)."""
    facturado: dict[tuple[str, str], int] = defaultdict(int)
    for factura, lineas in servicios_dgh.items():
        for x in lineas:
            facturado[(factura, x.codigo)] += x.valor
    grupo: dict[tuple[str, str, str], int] = defaultdict(int)
    for reg in registros:
        if reg["SLNSERPRO"] not in (None, ""):
            fac = factura_larga(reg["CRNCXC"])
            cod = _codigo_del_dgh(reg["SLNSERPRO"], servicios_dgh.get(fac, []))
            grupo[(fac, cod, str(reg["CRNCONOBJ"] or ""))] += _num(reg["CROVALOBJ"])
    sacar: list[tuple[int, str, int]] = []
    for pos, texto, valor in dejados:
        reg = registros[pos]
        fac = factura_larga(reg["CRNCXC"])
        cod = _codigo_del_dgh(reg["SLNSERPRO"], servicios_dgh.get(fac, []))
        clave = (fac, cod, str(reg["CRNCONOBJ"] or ""))
        if grupo[clave] > facturado[(fac, cod)] + 0.5:
            grupo[clave] -= valor
            reg["SLNSERPRO"] = None
            sacar.append((pos, texto, valor))
    return sacar


def revisar_lo_que_venia(
    registros: list[dict], venian: set[int], servicios_dgh: dict[str, list[LineaDgh]]
) -> list[dict]:
    """Filas para REVISAR con lo que no cuadra en los renglones que YA venían
    llenos. No cambia nada (la celda llena no se pisa): lo dice, con la evidencia.

    - el texto nombra un servicio de la factura y la celda trae otro;
    - lo objetado del código con esa causal pasa lo que DGH tiene facturado
      (DGH rechaza el cargue, como con AXA el 19-10-2026);
    - la celda trae una forma del código que no es la del DGH (129A02 / 129A02H).
    """
    facturado: dict[tuple[str, str], int] = defaultdict(int)
    for factura, lineas in servicios_dgh.items():
        for x in lineas:
            facturado[(factura, x.codigo)] += x.valor
    grupo: dict[tuple[str, str, str], int] = defaultdict(int)
    for reg in registros:
        if reg["SLNSERPRO"] in (None, ""):
            continue
        fac = factura_larga(reg["CRNCXC"])
        cod = _codigo_del_dgh(reg["SLNSERPRO"], servicios_dgh.get(fac, []))
        grupo[(fac, cod, str(reg["CRNCONOBJ"] or ""))] += _num(reg["CROVALOBJ"])

    filas: list[dict] = []
    for pos in sorted(venian):
        reg = registros[pos]
        fac = factura_larga(reg["CRNCXC"])
        lineas = servicios_dgh.get(fac, [])
        escrito = str(reg["SLNSERPRO"])
        cod = _codigo_del_dgh(escrito, lineas)
        concepto = str(reg["CRNCONOBJ"] or "")
        texto = _texto_de_crdobserv(reg["CRDOBSERV"], concepto)
        cod_texto = codigo_servicio_del_texto(texto)
        que: list[str] = []
        nombrado = _codigo_del_dgh(cod_texto, lineas) if cod_texto else ""
        if nombrado and _existe_en_la_factura(cod_texto, lineas) and nombrado != cod:
            que.append(
                f"el texto nombra {cod_texto} (en el DGH, {nombrado}) y la celda trae {escrito}"
            )
        suma, tope = grupo[(fac, cod, concepto)], facturado[(fac, cod)]
        if suma > tope + 0.5:
            que.append(
                f"lo objetado de {cod} con {concepto} suma {a_texto(suma)} y el DGH tiene "
                f"facturado {a_texto(tope)}: DGH lo rechaza"
            )
        if cod != escrito and _existe_en_la_factura(escrito, lineas):
            que.append(f"la celda trae {escrito} y en el DGH el servicio es {cod}")
        if not que:
            continue
        linea = next((x for x in lineas if x.codigo == cod), None)
        filas.append(
            {
                "factura": fac,
                "codigo_objecion": concepto,
                "valor": _num(reg["CROVALOBJ"]),
                "cod_entidad": cod_texto,
                "desc_entidad": descripcion_del_texto(texto),
                "unitario_entidad": valor_unitario_del_texto(texto),
                "cod_dgh": escrito,
                "servicio_dgh": linea.descripcion if linea else "",
                "unitario_dgh": linea.unitario if linea else "",
                "centro_costo": linea.centro_costo if linea else "",
                "confianza": "YA VENÍA",
                "motivos": "venía lleno en el archivo",
                "puntaje": "",
                "aviso": AVISO_VENIA.format(que="; ".join(que)),
                "observacion": texto,
            }
        )
    return filas


# ─── Escritura ───────────────────────────────────────────────────────────────


def _escribir_hoja(registros: list[dict], salida: Path) -> None:
    """Escribe UN .xlsx con hoja OBJECIONES y las 16 columnas del formato."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"

    fill_hdr = PatternFill("solid", fgColor="1F4E78")
    font_hdr = Font(bold=True, color="FFFFFF")
    for col, nombre in enumerate(COLUMNAS_DISPENSARIO, start=1):
        c = ws.cell(row=1, column=col, value=nombre)
        c.fill = fill_hdr
        c.font = font_hdr

    fila = 2
    for reg in registros:
        for col, nombre in enumerate(COLUMNAS_DISPENSARIO, start=1):
            celda = ws.cell(row=fila, column=col, value=reg.get(nombre))
            celda.number_format = FORMATOS_DISPENSARIO[nombre]
        fila += 1

    ws.freeze_panes = "A2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


PREFIJO_DEFAULT = "OBJECIONES_FAMISANAR"


def escribir_por_factura(
    registros: list[dict],
    carpeta: Path,
    prefijo: str = PREFIJO_DEFAULT,
    consecutivo: int = CDCONSEC_DEFAULT,
) -> list[Path]:
    """Un archivo <prefijo>_<CRNCXC>.xlsx por factura. Cada archivo standalone
    lleva UNA factura, así que su CDCONSEC se reinicia a `consecutivo` (texto)."""
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for reg in registros:
        por_factura[reg["CRNCXC"]].append(reg)

    generados: list[Path] = []
    for crncxc, regs in sorted(por_factura.items()):
        # Copia por registro: NO se muta la lista original — un consolidado
        # posterior sobre los mismos registros perdería el 1,2,3… por factura
        # (hallazgo de la revisión adversarial).
        regs_out = [{**reg, "CDCONSEC": str(consecutivo)} for reg in regs]
        destino = carpeta / f"{prefijo}_{crncxc}.xlsx"
        _escribir_hoja(regs_out, destino)
        generados.append(destino)
        logger.info(f"  {destino.name}: {len(regs)} objeciones")
    return generados


def escribir_consolidado(registros: list[dict], salida: Path) -> None:
    """Un único archivo con todas las facturas (CDCONSEC 1,2,3… por factura)."""
    _escribir_hoja(registros, salida)


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _cargar_mapa(ruta: Path | None) -> dict[str, str]:
    if ruta is None:
        return {}
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.error(f"No pude leer el mapa de códigos {ruta}: {e}")
        sys.exit(2)
    if not isinstance(data, dict):
        logger.error('El mapa de códigos debe ser un objeto JSON {"CL08": "CL0801", ...}')
        sys.exit(2)
    return {str(k).strip().upper(): str(v).strip() for k, v in data.items()}


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error(f"--fecha inválida: {texto!r} (usá YYYY-MM-DD, p.ej. 2026-08-13)")
        sys.exit(2)


def _resumen(registros: list[dict]) -> None:
    facturas = defaultdict(int)
    codigos = defaultdict(int)
    total = 0
    for reg in registros:
        facturas[reg["CRNCXC"]] += 1
        codigos[reg["CRNCONOBJ"]] += 1
        total += reg["CROVALOBJ"]
    logger.info(f"  Facturas: {len(facturas)}  |  Objeciones: {len(registros)}")
    logger.info(f"  Valor glosado total: ${total:,.0f}")
    logger.info("  Códigos de objeción (CRNCONOBJ):")
    for cod, n in sorted(codigos.items(), key=lambda kv: (-kv[1], kv[0])):
        logger.info(f"    {cod or '(sin código)'}: {n}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--entrada",
        type=Path,
        default=None,
        help="Excel de FAMISANAR (4 columnas: NRO_FACTURA, CODIGO_DEVOLUCION, "
        "VALOR DEVOLUCION, OBSERVACION).",
    )
    parser.add_argument(
        "--completar",
        type=Path,
        default=None,
        help="En vez de --entrada: un OBJECIONES de 16 columnas ya armado, con "
        "SLNSERPRO vacío en algunos renglones. Solo se llenan esos (con "
        "--servicios-dgh); lo que ya viene lleno no se toca. --salida es el .xlsx.",
    )
    parser.add_argument(
        "--recruzar",
        action="store_true",
        help="Con --completar: cruza otra vez también los SLNSERPRO que ya vienen "
        "llenos, y el que cambia va a REVISAR con lo que traía. Solo si esas celdas "
        "salieron del botón y no las llenó el auditor a mano.",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        required=True,
        help="Carpeta destino (un archivo <prefijo>_<factura>.xlsx por factura), "
        "o archivo .xlsx si se usa --consolidado.",
    )
    parser.add_argument(
        "--prefijo",
        default=PREFIJO_DEFAULT,
        help=f"Prefijo del nombre de cada archivo por factura. Default: {PREFIJO_DEFAULT}.",
    )
    parser.add_argument(
        "--consolidado",
        action="store_true",
        help="En vez de un archivo por factura, junta todo en un solo Excel (--salida es el .xlsx).",
    )
    parser.add_argument(
        "--fecha",
        default=None,
        help="Fecha para CDFECDOC/CROFECOBJ (YYYY-MM-DD). Default: hoy.",
    )
    parser.add_argument(
        "--codigo-sufijo",
        default=CODIGO_SUFIJO_DEFAULT,
        help="Consecutivo con que se completaría un código de 4 chars (red de seguridad). "
        f"Default: {CODIGO_SUFIJO_DEFAULT}.",
    )
    parser.add_argument(
        "--mapa-codigos",
        type=Path,
        default=None,
        help='JSON opcional para forzar códigos de objeción: {"CO0701": "CO0702", ...}.',
    )
    parser.add_argument(
        "--mapa-servicios",
        type=Path,
        default=None,
        help="JSON con equivalencias FAMISANAR→HUS para códigos de SERVICIO sin regla "
        '(los dispositivos 9101xxxx): {"91017235": "<código HUS>", ...}.',
    )
    parser.add_argument(
        "--servicios-dgh",
        type=Path,
        default=None,
        help="Export de servicios facturados del DGH (columnas SERVICIOS DGH, "
        "DESCRIPCION INSTITUCIONAL, NOM_CENTRO_COSTO, FACTURA, CAT_SERVICIOS, "
        "Vr_SERVICIO). Con él, SLNSERPRO queda con el código real del hospital.",
    )
    parser.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="Excel de trabajo con el detalle del cruce (hojas CRUCE, REVISAR y "
        "RESUMEN). Requiere --servicios-dgh.",
    )
    parser.add_argument(
        "--errores-dgh",
        type=Path,
        action="append",
        default=None,
        help="El archivo de errores que devolvió DGH al grabar (hoja "
        "VALIDACIONIMPORTACION), del cargue que se armó con estos mismos archivos. "
        "Con él se pone el tope del copago y lo que no cabe se completa en otros "
        "insumos y medicamentos de la factura. Va con --entrada, --servicios-dgh y "
        "--consolidado. Se puede repetir.",
    )
    parser.add_argument(
        "--sin-homologar",
        action="store_true",
        help="Deja en SLNSERPRO el código tal cual viene de FAMISANAR (sin quitar la "
        "letra de medicamentos ni aplicar el mapa de servicios).",
    )
    parser.add_argument(
        "--consecutivo",
        type=int,
        default=CDCONSEC_DEFAULT,
        help=f"Número inicial del consecutivo por factura (CDCONSEC). Default: {CDCONSEC_DEFAULT}.",
    )
    parser.add_argument("--log", type=Path, default=None, help="Guarda un log adicional a archivo.")
    args = parser.parse_args(argv)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=handlers
    )

    if (args.entrada is None) == (args.completar is None):
        logger.error(
            "Use --entrada (el archivo de FAMISANAR) o --completar (el OBJECIONES ya armado)."
        )
        return 1
    entrada = args.entrada or args.completar
    if not entrada.is_file():
        logger.error(f"No existe el archivo de entrada: {entrada}")
        return 1
    if args.recruzar and args.completar is None:
        logger.error("--recruzar va con --completar (el OBJECIONES ya armado).")
        return 1
    if args.completar is not None and args.servicios_dgh is None:
        logger.error("--completar necesita --servicios-dgh: el servicio sale del export del DGH.")
        return 1

    if args.reporte_cruce is not None and args.servicios_dgh is None:
        logger.error("--reporte-cruce necesita --servicios-dgh (es el detalle de ese cruce).")
        return 1
    if args.errores_dgh and (
        args.entrada is None or args.servicios_dgh is None or not args.consolidado
    ):
        logger.error(
            "--errores-dgh va con --entrada, --servicios-dgh y --consolidado: los errores "
            "dicen el documento del archivo que se subió, que es el consolidado."
        )
        return 1
    for ruta in args.errores_dgh or []:
        if not ruta.is_file():
            logger.error(f"No existe el archivo de errores de DGH: {ruta}")
            return 1

    fecha = _parse_fecha(args.fecha)
    mapa = _cargar_mapa(args.mapa_codigos)
    mapa_servicios = _cargar_mapa(args.mapa_servicios)

    servicios_dgh = None
    if args.servicios_dgh is not None:
        if not args.servicios_dgh.is_file():
            logger.error(f"No existe el export del DGH: {args.servicios_dgh}")
            return 1
        logger.info(f"Leyendo servicios facturados del DGH: {args.servicios_dgh.name}")
        try:
            servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
        except ValueError as e:
            logger.error(str(e))
            return 1
        logger.info(
            f"  {sum(len(v) for v in servicios_dgh.values())} renglones de servicio "
            f"en {len(servicios_dgh)} facturas."
        )

    trazas: list[dict] = []
    fuera: list[dict] = []
    logger.info(f"Leyendo glosas de FAMISANAR: {entrada.name}")
    omitidos: list[dict] = []
    try:
        if args.completar is not None:
            registros = completar_objeciones_armadas(
                args.completar,
                servicios_dgh,
                homologar=not args.sin_homologar,
                mapa_servicios=mapa_servicios,
                trazas=trazas,
                recruzar=args.recruzar,
            )
            vacios = [t for t in trazas if not t["aviso"].startswith("VENÍA LLENO")]
            if args.recruzar:
                logger.info(
                    f"  Se cruzaron otra vez los {len(vacios)} renglones: cambiaron "
                    f"{sum(1 for t in vacios if 'CAMBIÓ' in t['aviso'])} frente al archivo, y "
                    f"en {sum(1 for t in vacios if AVISO_DEJADO in t['aviso'])} el "
                    "cruce no identificó el servicio y se dejó lo que traían (todos van a la "
                    "hoja REVISAR)."
                )
            else:
                logger.info(
                    f"  {len(vacios)} renglones venían sin SLNSERPRO: se completaron "
                    f"{sum(1 for t in vacios if t['cod_dgh'])}; los demás quedan como venían."
                )
            venian = len(trazas) - len(vacios)
            if venian:
                logger.warning(
                    f"  ⚠ {venian} renglones que ya venían llenos no cuadran (no se "
                    "tocaron): van a la hoja REVISAR para que los mire el auditor."
                )
        else:
            registros = construir_registros(
                args.entrada,
                fecha=fecha,
                consecutivo=args.consecutivo,
                codigo_sufijo=args.codigo_sufijo,
                mapa_codigos=mapa,
                mapa_servicios=mapa_servicios,
                homologar=not args.sin_homologar,
                servicios_dgh=servicios_dgh,
                trazas=trazas,
                omitidos=omitidos,
            )
            # El TOTAL del pie se compara con lo que glosó FAMISANAR, antes de
            # los ajustes de DGH.
            for aviso in avisos_de_omitidos(omitidos, sum(_num(r["CROVALOBJ"]) for r in registros)):
                logger.warning("  ⚠ %s", aviso)
            if servicios_dgh is not None:
                avisos_lote: list[str] = []
                ajustar_lo_que_dgh_no_deja(
                    registros,
                    trazas,
                    servicios_dgh,
                    ruta_dgh=args.servicios_dgh,
                    errores=args.errores_dgh,
                    avisos=avisos_lote,
                    fuera=fuera,
                )
                for aviso in avisos_lote:
                    logger.warning("  ⚠ %s", aviso)
    except ValueError as e:
        # Falta la factura o el valor por su nombre (24-10-2026): se dice
        # claro y no se escribe nada, en vez del volcado de Python. También le
        # llega a la pantalla Automatizaciones (revisión en contra del 24-10).
        logger.error(str(e))
        avisar_a_la_pantalla(str(e))
        return 1
    if not registros:
        logger.error("No se encontró ninguna objeción en el archivo de entrada.")
        return 1
    # Las reglas fijas del área se comprueban sobre lo que se va a entregar,
    # no de memoria (ver verificar_reglas en tools/_cruce_dgh.py).
    verificar_reglas(
        [
            {
                "factura": reg["CRNCXC"],
                "slnserpro": reg["SLNSERPRO"],
                "ctncencos": reg["CTNCENCOS"],
                "crotipobj": reg["CROTIPOBJ"],
                "codigo_glosa": reg["CRNCONOBJ"],
            }
            for reg in registros
        ],
        servicios_dgh,
        avisar=logger.info,
    )

    if args.consolidado or args.completar is not None:
        escribir_consolidado(registros, args.salida)
        logger.info(f"\nExcel de FAMISANAR (consolidado, formato de trabajo): {args.salida}")
    else:
        generados = escribir_por_factura(
            registros, args.salida, prefijo=args.prefijo, consecutivo=args.consecutivo
        )
        logger.info(f"\n{len(generados)} archivo(s) de FAMISANAR en: {args.salida}")

    if args.reporte_cruce is not None:
        escribir_reporte_cruce(trazas, args.reporte_cruce, entidad="FAMISANAR", fuera=fuera)
        pendientes = len(fuera) + sum(
            1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE")
        )
        logger.info(
            f"Detalle del cruce: {args.reporte_cruce} "
            f"({pendientes} renglón(es) en la hoja REVISAR)."
        )

    _resumen(registros)
    return 0


if __name__ == "__main__":
    sys.exit(main())
