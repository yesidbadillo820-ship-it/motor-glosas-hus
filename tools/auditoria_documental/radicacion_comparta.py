"""La fecha en que Comparta recibió y radicó cada factura, según sus propias hojas.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). En lo que se bajó del NAS de Comparta (origen 5) hay
hojas de cálculo con «NIT | … IPS | Factura | Fecha Recepción | Fecha Radicación |
Consecutivo de Rad»: 94 hojas y 1,16 millones de renglones, según el bloque 3 del
16-12-2026. Claude propuso cruzarlas con las glosadas, y Yesid contestó el 17-12-2026:
«Sí, haga el cruce».

SOLO LEE. La base se abre en modo de solo consulta, y los originales solo se abren para
leer: un archivo de adentro de un ZIP se lee en memoria o por partes, sin sacarlo al disco.

QUÉ HACE:
1. Toma lo que ya leyó QUE_TRAE_EL_ORIGEN (el bloque 3) y escoge las hojas de radicación:
   las que, por los títulos de sus columnas, traen el número de la factura y una fecha de
   radicación o de recepción.
2. De cada renglón de esas hojas donde está el número de una factura reclamada, vuelve a
   leer en el archivo el renglón entero: el NIT, la factura, las dos fechas y el
   consecutivo de la radicación.
3. Separa los renglones de la Clínica (su NIT, con o sin el dígito de verificación) de los
   de otra IPS con el mismo número de factura. Si la hoja no trae NIT, el renglón queda
   aparte, para revisarlo.
4. Una columna de fechas con casi todas el día 1 del mes es la fecha de corte de un informe
   (el mes), no el día de la radicación: va aparte y no cuenta como radicación. El
   17-12-2026 eran 3 hojas con «FECHA RADICA», y en 90 de sus 92 glosadas la hoja ESCANER
   traía la otra fecha.
5. De cada glosada (8.1) dice si Comparta la recibió y la radicó, en qué fecha y con qué
   consecutivo. Con `--conciliacion`, dice también si la fecha que anotó la Clínica en la
   hoja ESCANER es la misma de la recepción o de la radicación de Comparta.

QUÉ ENTREGA:
- `RADICACION_DE_COMPARTA_<fecha>.xlsx` en `08_CRUCE_DEMANDA_FACTURAS_SOPORTES`, con las
  hojas Glosadas, Sin_la_81, Renglones, Hojas_de_radicacion y Por_fecha;
- `RESUMEN_PARA_EL_CHAT_RADICACION_<fecha>.txt` en `00_CONTROL_Y_BITACORA`, solo con
  cifras: los títulos van enmascarados y no salen nombres de archivo (GC-03).

LO QUE NO DICE (GC-06 y GC-07):
- La fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban
  con ella.
- Una glosada que no aparece no prueba que no se radicó: puede estar en una hoja sin
  títulos, en una que falta leer o en un archivo que no se bajó.

ANTES: RECONOCIMIENTO, PROCESAR, LEER_SOPORTES y QUE_TRAE_EL_ORIGEN con el origen. Si a
QUE_TRAE_EL_ORIGEN le faltan hojas por leer, el resumen lo dice y las cifras pueden subir.

CÓMO SE CORRE (en el PC del motor, en PowerShell, sesión normal, sin administrador):
    .\\tools\\RADICACION_DE_COMPARTA_AUDITORIA.cmd --destino "D:\\AUDITORIA_GUANE_COMPARTA_2026"
Con --origen se escoge el origen (por defecto, el último que se sumó). Con --conciliacion
"<ruta de CONCILIACION GUANE.xlsx>" compara con la hoja ESCANER de la Clínica.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import html
import io
import json
import re
import sqlite3
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import buscar_pendientes as bp  # noqa: E402
import glosadas_soportes as gs  # noqa: E402
import leer_hojas as lh  # noqa: E402
import leer_soportes as ls  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402
import relacionar as rl  # noqa: E402
import sellos_radicacion as ss  # noqa: E402

VERSION = "2026-12-17.2"

# Las columnas que importan en una hoja de radicación, por su título.
FACTURA = "factura"
RADICACION = "fecha de radicación"
RECEPCION = "fecha de recepción"
CONSECUTIVO = "consecutivo de radicación"
NIT = "NIT"

# De quién es un renglón.
DE_LA_CLINICA = "de la Clínica"
DE_OTRA_IPS = "de otra IPS"
SIN_NIT = "la hoja no trae NIT"
NIT_VACIO = "el renglón no trae NIT"
NO_LEIDO = "no se pudo volver a leer"

# Lo que dicen las hojas de cada factura: la primera que cumpla. Así cada factura cae en
# una sola fila y las cifras suman al total.
RADICADA = "radicada por Comparta"
SOLO_RECIBIDA = "recibida, sin fecha de radicación"
SOLO_CORTE = "solo con una fecha de corte (día 1 del mes)"
SIN_FECHA = "en una hoja de radicación, sin fecha legible"
SOLO_SIN_NIT = "solo en renglones sin NIT: revisar"
SOLO_OTRA_IPS = "solo con el NIT de otra IPS"
NO_APARECE = "no aparece en las hojas de radicación"
ESTADOS = (
    RADICADA,
    SOLO_RECIBIDA,
    SOLO_CORTE,
    SIN_FECHA,
    SOLO_SIN_NIT,
    SOLO_OTRA_IPS,
    NO_APARECE,
)

# Una columna de fechas es de corte (el mes de un informe), y no del día de la radicación, si
# trae al menos CORTE_DESDE fechas y casi todas (CORTE_PARTE) caen el día 1 del mes. En una
# columna de radicaciones de verdad, el día 1 es uno de cada 22 días hábiles. Lo mostró la
# revisión del 17-12-2026: 92 glosadas con una primera «radicación» el 01/11/2019, el
# 01/12/2019 o el 01/01/2020, de 3 hojas con la columna «FECHA RADICA», y en 90 de ellas la
# hoja ESCANER traía su otra fecha.
CORTE_DESDE = 5
CORTE_PARTE = 0.8

# La fecha de Comparta frente a la de la hoja ESCANER de la Clínica.
LA_MISMA = "la misma fecha"
OTRA_FECHA = "otra fecha"
SIN_FECHA_ESC = ss.SIN_FECHA_ESC
NO_ESTA = ss.NO_ESTA
SIN_COMPARTA = "sin esa fecha de Comparta"
FRENTE = (LA_MISMA, OTRA_FECHA, SIN_FECHA_ESC, NO_ESTA, SIN_COMPARTA)
CERCA = ss.CERCA  # días: «otra fecha» a 3 días o menos

# Las fechas que se toman: las de un año posible para una radicación.
ANOS = range(2000, 2031)
_SERIE_DE_EXCEL = (20_000, 80_000)  # de 1954 a 2119
_MESES = {
    "ENE": 1,
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "ABR": 4,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AGO": 8,
    "AUG": 8,
    "SEP": 9,
    "SET": 9,
    "OCT": 10,
    "NOV": 11,
    "DIC": 12,
    "DEC": 12,
}
_FECHA_AMD = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")
_FECHA_DMA = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)")
_FECHA_CON_MES = re.compile(
    r"(\d{1,2})[-/. ]+(?:DE\s+)?([A-Z]{3})[A-Z]*\.?[-/. ]+(?:DE\s+)?(\d{4})(?!\d)"
)
_SERIE = re.compile(r"(\d{5})(?:\.\d+)?")

_FILA = re.compile(rb"<row\b([^>]*?)(?<!/)>(.*?)</row>", re.S)
_NUMERO_DE_FILA = re.compile(rb'\sr="(\d+)"')

# Títulos de otra entidad: un NIT así no es el de la IPS.
_NO_ES_DE_LA_IPS = frozenset({"EPS", "ENTIDAD", "PAGADOR", "ASEGURADORA", "ERP", "EAPB"})


# ═══════════════════════════════════════════════════════════════════════
#  Las hojas de radicación, por los títulos de sus columnas
# ═══════════════════════════════════════════════════════════════════════


def _palabras(texto) -> str:
    """El texto sin tildes, en mayúsculas y con un espacio entre palabras: «Fecha
    Radicación» es «FECHA RADICACION»."""
    return " ".join(re.findall(r"[A-Z0-9]+", rl._sin_tildes(str(texto or "")).upper()))


def clase_del_titulo(titulo) -> str | None:
    """Qué es una columna de una hoja de radicación, por su título: FACTURA, RADICACION,
    RECEPCION, CONSECUTIVO, NIT, o None. «Valor factura» y «Fecha factura» no son la
    factura; «NIT EPS» no es el de la IPS."""
    p = _palabras(titulo)
    if not p:
        return None
    palabras = set(p.split())
    if "FECHA" in palabras or "FEC" in palabras:
        if re.search(r"\bRADIC", p):
            return RADICACION
        if re.search(r"\bRECEP|\bRECIB", p):
            return RECEPCION
        return None
    if (
        "CONSECUTIVO" in palabras
        or re.search(r"\b(NO|NRO|NUM|NUMERO|N)\s+(DE\s+)?RADICA", p)
        or p in ("RADICADO", "RADICACION", "RAD")
    ):
        return CONSECUTIVO
    if "NIT" in palabras:
        return None if palabras & _NO_ES_DE_LA_IPS else NIT
    if palabras & {"FACTURA", "FACTURAS", "FACT", "FRA", "FV", "FEV"}:
        return None if lh._TITULO_DE_PLATA.search(p) else FACTURA
    return None


def columnas_de_radicacion(hoja: dict) -> dict | None:
    """Las columnas de una hoja ya leída por QUE_TRAE_EL_ORIGEN ({clase: índice o None}),
    si es una hoja de radicación: trae la columna de la factura y una fecha de radicación
    o de recepción. Si no, None. Con dos columnas de una clase vale la primera; con dos de
    factura, la que trae más facturas reclamadas."""
    por_clase: dict[str, list[int]] = defaultdict(list)
    for i, titulo in enumerate(hoja.get("titulos") or []):
        clase = clase_del_titulo(titulo)
        if clase:
            por_clase[clase].append(i)
    if not (por_clase[RADICACION] or por_clase[RECEPCION]):
        return None
    con_facturas = {int(k): x for k, x in (hoja.get("columnas") or {}).items()}
    candidatas = por_clase[FACTURA] or [
        i for i, x in con_facturas.items() if x.get("clase") == lh.DE_FACTURAS
    ]
    if not candidatas:
        return None
    factura = max(candidatas, key=lambda i: (con_facturas.get(i, {}).get("distintas", 0), -i))
    salida = {FACTURA: factura}
    for clase in (RADICACION, RECEPCION, CONSECUTIVO, NIT):
        salida[clase] = por_clase[clase][0] if por_clase[clase] else None
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Las fechas y el NIT de una celda
# ═══════════════════════════════════════════════════════════════════════


def _fecha(a: int, m: int, d: int) -> dt.date | None:
    if a not in ANOS:
        return None
    try:
        return dt.date(a, m, d)
    except ValueError:
        return None


def dia_primero(valores) -> bool:
    """Si las fechas escritas de una columna van con el día primero (24/09/2021, como se
    escribe aquí) o con el mes primero (09/24/2021, como las saca un sistema en inglés).
    Lo dice la columna entera: si alguna trae más de 12 en el segundo lugar y ninguna en
    el primero, van con el mes primero."""
    primero_mayor = segundo_mayor = False
    for v in valores:
        m = _FECHA_DMA.match(str(v or "").strip())
        if m:
            primero_mayor |= int(m[1]) > 12
            segundo_mayor |= int(m[2]) > 12
    return not (segundo_mayor and not primero_mayor)


def fecha_de_celda(valor, con_dia_primero: bool = True) -> dt.date | None:
    """La fecha de una celda: el número de serie de Excel (44463, con o sin la hora),
    2021-09-24, 24/09/2021 o 24-09-21, y 24-SEP-2021 o 24 de septiembre de 2021. Lo que
    no es una fecha posible da None: no se adivina."""
    v = str(valor or "").strip().upper()
    if not v:
        return None
    m = _SERIE.fullmatch(v)
    if m:
        n = int(m[1])
        if _SERIE_DE_EXCEL[0] <= n <= _SERIE_DE_EXCEL[1]:
            return dt.date(1899, 12, 30) + dt.timedelta(days=n)
        return None
    m = _FECHA_AMD.match(v)
    if m:
        return _fecha(int(m[1]), int(m[2]), int(m[3]))
    m = _FECHA_DMA.match(v)
    if m:
        a, b = int(m[1]), int(m[2])
        ano = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        return _fecha(ano, b, a) if con_dia_primero else _fecha(ano, a, b)
    m = _FECHA_CON_MES.match(v)
    if m and m[2] in _MESES:
        return _fecha(int(m[3]), _MESES[m[2]], int(m[1]))
    return None


def es_fecha_de_corte(fechas: list[dt.date]) -> bool:
    """Si las fechas de una columna son de corte: al menos CORTE_DESDE, y casi todas el día
    1 del mes."""
    return len(fechas) >= CORTE_DESDE and (
        sum(1 for f in fechas if f.day == 1) >= CORTE_PARTE * len(fechas)
    )


def _fechas_de_la_columna(filas: dict[int, dict], i: int, primero: bool) -> list[dt.date]:
    """Las fechas que se leen en la columna `i` de esos renglones."""
    fechas = (fecha_de_celda(str(celdas.get(i, "")).strip(), primero) for celdas in filas.values())
    return [f for f in fechas if f]


def _numero(valor) -> str:
    """Un número como lo guarda Excel («1001», «1001.0», «8.04006936E8») sin decimales; un
    texto, tal cual."""
    v = str(valor or "").strip()
    if re.fullmatch(r"\d+(\.0+)?|\d(\.\d+)?E\+?\d+", v, flags=re.I):
        n = lh._numero_de_excel(v.encode())
        if n is not None:
            return n
    return v


def es_de_la_clinica(valor, nit: str) -> bool | None:
    """Si el NIT de una celda es el de la Clínica, con o sin el dígito de verificación
    (804006936, 8040069361, «804.006.936-1»). None si la celda está vacía."""
    cifras = re.sub(r"\D", "", _numero(valor))
    if not cifras:
        return None
    return cifras == nit or (len(cifras) == len(nit) + 1 and cifras.startswith(nit))


# ═══════════════════════════════════════════════════════════════════════
#  Lo que ya leyó QUE_TRAE_EL_ORIGEN
# ═══════════════════════════════════════════════════════════════════════


def leidas_de_radicacion(guardadas: Path, lista: str) -> tuple[dict[str, list[dict]], set[str]]:
    """De lo que anotó QUE_TRAE_EL_ORIGEN con esta lista de facturas: (de cada documento,
    por su clave, sus hojas de radicación con los renglones donde está una factura
    reclamada; y las claves de todo lo leído). De cada documento se guarda solo eso, para
    no llenar la memoria con todo lo que se leyó."""
    hojas: dict[str, list[dict]] = {}
    leidas: set[str] = set()
    if not guardadas.exists():
        return hojas, leidas
    with open(guardadas, encoding="utf-8") as f:
        for linea in f:
            try:
                r = json.loads(linea)
            except ValueError:
                continue  # adorno: un renglón cortado por un Ctrl+C; QUE_TRAE lo vuelve a leer
            if r.get("lista") != lista or r.get("version") != lh.VERSION:
                continue
            clave = r.get("clave")
            leidas.add(clave)
            de_esta: list[dict] = []
            for h in r.get("hojas") or []:
                columnas = columnas_de_radicacion(h)
                if columnas is None:
                    continue
                pedidos: dict[int, set[str]] = defaultdict(set)
                for numero, nombre, renglon, col, _valor, _texto in r.get("hallados") or []:
                    if nombre == h["hoja"] and col == columnas[FACTURA]:
                        pedidos[int(renglon)].add(str(numero))
                de_esta.append(
                    {
                        "hoja": h["hoja"],
                        "renglones": h.get("renglones") or 0,
                        "titulos": h.get("titulos") or [],
                        "columnas": columnas,
                        "pedidos": dict(pedidos),
                        "de_mas": r.get("de_mas") or 0,
                    }
                )
            if de_esta:
                hojas[clave] = de_esta
            else:
                hojas.pop(clave, None)
    return hojas, leidas


# ═══════════════════════════════════════════════════════════════════════
#  Volver a leer los renglones en el archivo
# ═══════════════════════════════════════════════════════════════════════


def _numero_de_fila(atributos: bytes, adentro: bytes) -> int | None:
    m = _NUMERO_DE_FILA.search(atributos)
    if m:
        return int(m[1])
    m = lh._REFERENCIA.search(adentro)  # un renglón sin r="…": el de su primera celda
    return int(m[2]) if m else None


def _texto_de_celda(tipo: str, valor: bytes, compartidos: dict[int, str]) -> str:
    if tipo == "s":
        return compartidos.get(int(valor), "") if valor.isdigit() else ""
    if tipo == "t":
        return html.unescape(valor.decode("utf-8", "replace"))
    if tipo == "n":
        n = lh._numero_de_excel(valor)  # «1001.0» es 1001; una fecha con hora queda como está
        return n if n is not None else valor.decode("ascii", "replace")
    return ""


def renglones_del_libro(fuente, pedidos: dict[str, set[int]]) -> dict[str, dict[int, dict]]:
    """De un Excel, los renglones pedidos de cada hoja: {hoja: {renglón: {columna: lo que
    dice la celda}}}. Un número va como lo guarda Excel: una fecha es su número de serie."""
    salida: dict[str, dict[int, dict]] = {}
    with zipfile.ZipFile(fuente) as z:
        rutas = dict(lh._hojas_del_libro(z))
        for hoja, renglones in pedidos.items():
            ruta = rutas.get(hoja)
            if ruta is None or not renglones:
                continue
            crudos: dict[int, list] = {}
            with z.open(ruta) as f:
                for bloque in lh._por_bloques(f, b"</row>"):
                    for m in _FILA.finditer(bloque):
                        n = _numero_de_fila(m[1], m[2])
                        if n in renglones:
                            crudos[n] = lh._celdas_del_renglon(m[2])
                    if len(crudos) == len(renglones):
                        break  # ya están todos: no hace falta leer el resto de la hoja
            posiciones = {
                int(v)
                for celdas in crudos.values()
                for _c, t, v in celdas
                if t == "s" and v.isdigit()
            }
            compartidos = lh._mas_textos(z, posiciones)
            salida[hoja] = {
                n: {c: _texto_de_celda(t, v, compartidos) for c, t, v in celdas}
                for n, celdas in crudos.items()
            }
    return salida


def renglones_del_texto(f, renglones: set[int]) -> dict[int, dict]:
    """De un CSV o TXT, los renglones pedidos partidos en sus campos ({renglón: {campo:
    texto}}), contados como los cuenta QUE_TRAE_EL_ORIGEN: el primero es el 1."""
    salida: dict[int, dict] = {}
    separador: str | None = None
    base = 1
    primero = True
    for bloque in lh._por_bloques(f, b"\n"):
        if primero:
            primero = False
            separador = lh._separador(lh._decodificar(bloque[:65536]))
        lineas = bloque.split(b"\n")
        if bloque.endswith(b"\n"):
            lineas.pop()
        for k, linea in enumerate(lineas):
            if base + k in renglones:
                texto = lh._decodificar(linea).rstrip("\r")
                campos = texto.split(separador) if separador else [texto]
                salida[base + k] = {i: c.strip().strip('"') for i, c in enumerate(campos)}
        base += bloque.count(b"\n")
        if len(salida) == len(renglones):
            break
    return salida


@contextlib.contextmanager
def _abierto(raiz: Path, d: dict):
    """El documento para leer, como lo abre QUE_TRAE_EL_ORIGEN: su ruta si es un Excel
    suelto; si va adentro de un ZIP, en memoria si cabe y si no por partes."""
    archivo, interno = d["archivo"], d["ruta_interna"]
    if not interno:
        ruta = rc.ruta_para_abrir(raiz, archivo)
        if d["extension"] in lh.DE_LIBRO:
            yield ruta
        else:
            with open(ruta, "rb") as f:  # solo lectura
                yield f
        return
    if "!/" in interno:  # de un ZIP de adentro de otro ZIP
        lector = ls.Lector({0: raiz})
        try:
            datos = lector.leer(0, archivo, interno)
        finally:
            lector.cerrar()
        yield io.BytesIO(datos)
        return
    with zipfile.ZipFile(rc.ruta_para_abrir(raiz, archivo)) as zf:
        miembro = zf.getinfo(interno)
        if miembro.file_size <= rc.TOPE_EN_MEMORIA:
            yield io.BytesIO(zf.read(miembro))
        else:
            with zf.open(miembro) as f:
                yield f


def leer_renglones(raiz: Path, d: dict, pedidos: dict[str, set[int]]) -> dict[str, dict]:
    """Los renglones pedidos de un documento, por hoja: {hoja: {renglón: {columna:
    texto}}}. Un CSV o TXT tiene una sola hoja, «(texto)»."""
    with _abierto(raiz, d) as fuente:
        if d["extension"] in lh.DE_LIBRO:
            return renglones_del_libro(fuente, pedidos)
        return {hoja: renglones_del_texto(fuente, rs) for hoja, rs in pedidos.items()}


# ═══════════════════════════════════════════════════════════════════════
#  El cruce
# ═══════════════════════════════════════════════════════════════════════


def _forma_de_las_fechas(valores: list[str]) -> str:
    if not valores:
        return ""
    if all(_SERIE.fullmatch(v.strip()) for v in valores):
        return "número de serie de Excel"
    return "día primero" if dia_primero(valores) else "mes primero"


def _renglon_para_ver(celdas: dict, titulos: list[str], de_fecha: set[int], primero: bool) -> str:
    """Lo que dice un renglón, celda por celda: «título: valor | …». Las fechas van como
    dd/mm/aaaa."""
    partes = []
    for c in sorted(celdas):
        texto = str(celdas[c] or "").strip()
        if not texto:
            continue
        if c in de_fecha:
            f = fecha_de_celda(texto, primero)
            texto = f"{f:%d/%m/%Y}" if f else texto
        titulo = titulos[c] if c < len(titulos) else ""
        partes.append(f"{titulo}: {texto[:120]}" if titulo else texto[:120])
    return " | ".join(partes)[: lh.LARGO_DE_RENGLON]


def cruzar(
    raices: dict[int, Path],
    docs_por_clave: dict[str, list[dict]],
    leidas: dict[str, list[dict]],
    nit: str,
    avance: rc.Avance,
) -> tuple[list[dict], list[dict]]:
    """(los renglones de las hojas de radicación con una factura reclamada, y las hojas de
    radicación). Cada documento se lee una vez aunque tenga copias."""
    renglones: list[dict] = []
    hojas: list[dict] = []
    claves = [c for c in leidas if c in docs_por_clave]
    for k, clave in enumerate(sorted(claves, key=lambda c: qo._ruta(docs_por_clave[c][0])), 1):
        d = docs_por_clave[clave][0]
        de_esta = leidas[clave]
        pedidos = {h["hoja"]: set(h["pedidos"]) for h in de_esta if h["pedidos"]}
        leido: dict[str, dict] = {}
        error = ""
        if pedidos:
            avance.cada_tanto(f"{k} de {len(claves)} archivos con hojas de radicación")
            try:
                leido = leer_renglones(raices[d["origen"]], d, pedidos)
            except Exception as e:  # noqa: BLE001 — dañado, movido o en otro formato: se dice y sigue
                error = f"{type(e).__name__}: {e}"[:200]
        for h in de_esta:
            col = h["columnas"]
            titulos = h["titulos"]
            filas = leido.get(h["hoja"], {})
            de_fecha = {i for i in (col[RADICACION], col[RECEPCION]) if i is not None}
            escritas = [
                str(filas[n].get(i, ""))
                for n in filas
                for i in de_fecha
                if str(filas[n].get(i, "")).strip()
            ]
            primero = dia_primero(escritas)
            de_corte = [
                clase
                for clase in (RADICACION, RECEPCION)
                if col[clase] is not None
                and es_fecha_de_corte(_fechas_de_la_columna(filas, col[clase], primero))
            ]
            cuantos = Counter()
            for n, numeros in sorted(h["pedidos"].items()):
                celdas = filas.get(n)

                def celda(clase: str, celdas=celdas) -> str:
                    i = col[clase]
                    return str((celdas or {}).get(i, "") if i is not None else "").strip()

                if col[NIT] is None:
                    de = SIN_NIT
                else:
                    es = es_de_la_clinica(celda(NIT), nit)
                    de = NIT_VACIO if es is None else DE_LA_CLINICA if es else DE_OTRA_IPS
                if celdas is None:
                    de = NO_LEIDO
                cuantos[de] += 1
                fechas = {c: fecha_de_celda(celda(c), primero) for c in (RECEPCION, RADICACION)}
                corte = next((fechas[c] for c in de_corte if fechas[c]), None)
                for c in de_corte:
                    fechas[c] = None
                for numero in sorted(numeros):
                    renglones.append(
                        {
                            "numero": numero,
                            "clave": clave,
                            "archivo": qo._ruta(d),
                            "hoja": h["hoja"],
                            "renglon": n,
                            "de": de,
                            "nit": _numero(celda(NIT)),
                            "factura": celda(FACTURA),
                            "recepcion": fechas[RECEPCION],
                            "recepcion_texto": celda(RECEPCION),
                            "radicacion": fechas[RADICACION],
                            "radicacion_texto": celda(RADICACION),
                            "corte": corte,
                            "consecutivo": celda(CONSECUTIVO),
                            "texto": _renglon_para_ver(celdas, titulos, de_fecha, primero)
                            if celdas
                            else ("" if not error else f"no se pudo leer el archivo: {error}"),
                            "leido": celdas is not None,
                        }
                    )
            hojas.append(
                {
                    "clave": clave,
                    "archivo": qo._ruta(d),
                    "copias": len(docs_por_clave[clave]),
                    "hoja": h["hoja"],
                    "renglones": h["renglones"],
                    "titulos": titulos,
                    "columnas": col,
                    "forma": _forma_de_las_fechas(escritas),
                    "corte": de_corte,
                    "pedidos": len(h["pedidos"]),
                    "cuantos": cuantos,
                    "error": error,
                    "de_mas": h["de_mas"],
                }
            )
    return renglones, hojas


def renglones_de_radicacion(
    guardadas: Path,
    raices: dict[int, Path],
    info: dict[int, dict],
    origenes: set[int],
    buscados: frozenset[str],
    nit: str,
    avance: rc.Avance,
) -> tuple[list[dict], list[dict], int]:
    """(los renglones de las hojas de radicación de esos orígenes donde está una factura
    reclamada, esas hojas, y cuántas hojas de cálculo distintas le faltan por leer a
    QUE_TRAE_EL_ORIGEN). Lo usan este cruce y las carpetas de evidencia por factura."""
    avance.decir("  Lo que leyó QUE_TRAE_EL_ORIGEN: buscando las hojas de radicación…")
    leidas, ya = leidas_de_radicacion(guardadas, qo._huella_de_la_lista(buscados, nit))
    docs_por_clave: dict[str, list[dict]] = defaultdict(list)
    for d in sorted(info.values(), key=lambda d: d["id"]):
        if d["origen"] in origenes and d["extension"] in lh.SE_LEEN and d["tamano"]:
            docs_por_clave[qo._clave(d)].append(d)
    faltan = sum(1 for c in docs_por_clave if c not in ya)
    de_aqui = sum(len(leidas[c]) for c in leidas if c in docs_por_clave)
    avance.decir(
        f"  {rc._miles(de_aqui)} hojas de radicación; volviendo a leer sus renglones con una"
        " factura reclamada…"
    )
    renglones, hojas = cruzar(raices, docs_por_clave, leidas, nit, avance)
    return renglones, hojas, faltan


def por_factura(renglones: list[dict]) -> dict[str, dict[str, list[dict]]]:
    """Los renglones de cada factura, según de quién son: «clinica», «sin_nit» y «otra»."""
    lado = {
        DE_LA_CLINICA: "clinica",
        SIN_NIT: "sin_nit",
        NIT_VACIO: "sin_nit",
        NO_LEIDO: "sin_nit",
        DE_OTRA_IPS: "otra",
    }
    salida: dict[str, dict[str, list[dict]]] = defaultdict(
        lambda: {"clinica": [], "sin_nit": [], "otra": []}
    )
    for r in renglones:
        salida[r["numero"]][lado[r["de"]]].append(r)
    return salida


def estado_de(x: dict | None) -> str:
    """Lo que dicen las hojas de radicación de una factura (`ESTADOS`)."""
    if not x:
        return NO_APARECE
    if x["clinica"]:
        if any(r["radicacion"] for r in x["clinica"]):
            return RADICADA
        if any(r["recepcion"] for r in x["clinica"]):
            return SOLO_RECIBIDA
        if any(r.get("corte") for r in x["clinica"]):
            return SOLO_CORTE
        return SIN_FECHA
    if x["sin_nit"]:
        return SOLO_SIN_NIT
    if x["otra"]:
        return SOLO_OTRA_IPS
    return NO_APARECE


def frente_al_escaner(fechas: list[dt.date], del_escaner: list[tuple] | None) -> dict:
    """Unas fechas de Comparta frente a la que anotó la Clínica en la hoja ESCANER:
    {estado, dias, texto}. Con varias fechas vale el par más cercano; `dias` es la de
    Comparta menos la del escáner."""
    if not del_escaner:
        return {"estado": NO_ESTA, "dias": None, "texto": ""}
    esc = sorted({f for f, *_resto in del_escaner if f})
    if not esc:
        texto = " · ".join(sorted({e for _f, e, *_resto in del_escaner}))
        return {"estado": SIN_FECHA_ESC, "dias": None, "texto": texto}
    texto = " · ".join(f"{f:%d/%m/%Y}" for f in esc)
    if not fechas:
        return {"estado": SIN_COMPARTA, "dias": None, "texto": texto}
    dias = min(((c - e).days for c in fechas for e in esc), key=abs)
    return {"estado": LA_MISMA if dias == 0 else OTRA_FECHA, "dias": dias, "texto": texto}


def _dias(c: dict | None) -> str:
    if not c or c["dias"] is None:
        return c["estado"] if c else ""
    if c["dias"] == 0:
        return LA_MISMA
    n = abs(c["dias"])
    return f"{n} día{'s' if n > 1 else ''} {'después' if c['dias'] > 0 else 'antes'}"


def armar_filas(
    facturas: list[dict],
    con_81: set[str],
    grupos: dict[str, str],
    recurso: dict | None,
    renglones: list[dict],
    escaner: dict[str, list[tuple]] | None,
) -> list[dict]:
    """Una fila por factura reclamada, en el orden del CSV de la acreencia."""
    de = por_factura(renglones)
    filas = []
    for f in facturas:
        n = f["numero"]
        x = de.get(n)
        estado = estado_de(x)
        mios = (x or {}).get("clinica") or []
        radicaciones = sorted({r["radicacion"] for r in mios if r["radicacion"]})
        recepciones = sorted({r["recepcion"] for r in mios if r["recepcion"]})
        consecutivos = sorted({r["consecutivo"] for r in mios if r["consecutivo"]})
        cortes = sorted({r["corte"] for r in mios if r.get("corte")})
        mostrar = mios or (x or {}).get("sin_nit") or []
        cruce_rec = cruce_rad = None
        if escaner is not None:
            cruce_rec = frente_al_escaner(recepciones, escaner.get(n))
            cruce_rad = frente_al_escaner(radicaciones, escaner.get(n))
        filas.append(
            {
                "numero": n,
                "con_81": n in con_81,
                "letra": grupos.get(n, ""),
                "en_juego": rl.en_juego(f, recurso),
                "reclamado": f["reclamado"] or 0,
                "estado": estado,
                "radicaciones": radicaciones,
                "recepciones": recepciones,
                "consecutivos": consecutivos,
                "cortes": cortes,
                "archivos": len({r["clave"] for r in mios}),
                "cruce_rec": cruce_rec,
                "cruce_rad": cruce_rad,
                "valores": [
                    gs.NOMBRE.get(grupos.get(n, ""), "") if n in con_81 else "",
                    ls._factura(f),
                    f["fecha"],
                    f["reclamado"] or 0,
                    rl.en_juego(f, recurso),
                    estado,
                    radicaciones[0].strftime("%d/%m/%Y") if radicaciones else "",
                    " · ".join(f"{d:%d/%m/%Y}" for d in radicaciones[1:]),
                    recepciones[0].strftime("%d/%m/%Y") if recepciones else "",
                    " · ".join(f"{d:%d/%m/%Y}" for d in recepciones[1:]),
                    " · ".join(f"{d:%d/%m/%Y}" for d in cortes),
                    " · ".join(consecutivos),
                    len(mios),
                    len({r["clave"] for r in mios}),
                    len((x or {}).get("sin_nit") or []),
                    len((x or {}).get("otra") or []),
                    cruce_rad["texto"] if cruce_rad else "",
                    _dias(cruce_rec),
                    _dias(cruce_rad),
                    " || ".join(
                        f"{r['archivo']} › {r['hoja']} › renglón {r['renglon']}"
                        for r in mostrar[:3]
                    ),
                    mostrar[0]["texto"] if mostrar else "",
                ],
            }
        )
    return filas


TITULOS = [
    "grupo (sin este origen)",
    "factura",
    "fecha de la factura",
    "reclamado",
    "en juego",
    "lo que dicen las hojas de radicación",
    "radicación de Comparta (la primera)",
    "otras fechas de radicación",
    "recepción de Comparta (la primera)",
    "otras fechas de recepción",
    "fecha de corte de un informe (día 1 del mes; no es la radicación)",
    "consecutivo de radicación",
    "renglones de la Clínica",
    "en cuántos archivos distintos",
    "renglones sin NIT o sin volver a leer",
    "renglones con el NIT de otra IPS",
    "fecha de la hoja ESCANER (Clínica)",
    "ESCANER frente a la recepción",
    "ESCANER frente a la radicación",
    "dónde (hasta 3)",
    "lo que dice el renglón (el primero)",
]


# ═══════════════════════════════════════════════════════════════════════
#  El resumen para el chat (solo cifras, GC-03)
# ═══════════════════════════════════════════════════════════════════════


def _plata(n: int) -> str:
    return "$" + rc._miles(n)


def _tramo(dias: int) -> str:
    if dias == 0:
        return "el mismo día"
    if 1 <= dias <= 30:
        return "de 1 a 30 días"
    if dias > 30:
        return "más de 30 días"
    return "la radicación antes de la recepción"


def armar_resumen(
    origen: int,
    raiz: Path,
    nit: str,
    filas: list[dict],
    renglones: list[dict],
    hojas: list[dict],
    faltan: int,
    con_escaner: bool,
) -> str:
    L: list[str] = []
    L.append(f"RADICACIÓN DE COMPARTA, SEGÚN SUS HOJAS (versión {VERSION})")
    L.append(
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}. Solo se leyó: nada se escribió en los"
        " orígenes."
    )
    L.append(f"ORIGEN {origen}: {raiz}")
    if faltan:
        L.append(
            f"  OJO: faltan {rc._miles(faltan)} hojas de cálculo por leer en QUE_TRAE_EL_ORIGEN:"
            " las cifras pueden subir."
        )
    L.append("")
    L.append("1. LAS HOJAS DE RADICACIÓN (con la factura y una fecha de radicación o de recepción)")
    if not hojas:
        L.append("  No hay ninguna: ninguna hoja leída trae esos títulos.")
    else:
        archivos = len({h["clave"] for h in hojas})
        L.append(
            f"  hojas: {rc._miles(len(hojas))}, en {rc._miles(archivos)} archivos distintos ·"
            f" renglones: {rc._miles(sum(h['renglones'] for h in hojas))}"
        )
        con = Counter()
        for h in hojas:
            for clase in (RADICACION, RECEPCION, CONSECUTIVO, NIT):
                con[clase] += h["columnas"][clase] is not None
        L.append(
            f"  traen fecha de radicación: {rc._miles(con[RADICACION])} · de recepción:"
            f" {rc._miles(con[RECEPCION])} · consecutivo: {rc._miles(con[CONSECUTIVO])} ·"
            f" NIT: {rc._miles(con[NIT])}"
        )
        cortes = Counter(c for h in hojas for c in h.get("corte") or ())
        if cortes:
            L.append(
                "  fecha de corte (día 1 del mes), no la del día: "
                + " · ".join(
                    f"la {c[9:]} en {rc._miles(n)} hoja{'s' if n > 1 else ''}"
                    for c, n in sorted(cortes.items())
                )
            )
        de = Counter()
        for h in hojas:
            de.update(h["cuantos"])
        L.append(
            f"  renglones con el número de una factura reclamada: {rc._miles(sum(de.values()))}"
        )
        L.append(
            f"    de la Clínica (NIT {nit}): {rc._miles(de[DE_LA_CLINICA])} · de otra IPS:"
            f" {rc._miles(de[DE_OTRA_IPS])} · sin NIT: {rc._miles(de[SIN_NIT] + de[NIT_VACIO])}"
            + (f" · no se volvieron a leer: {rc._miles(de[NO_LEIDO])}" if de[NO_LEIDO] else "")
        )
        sin_reclamadas = sum(1 for h in hojas if not h["pedidos"])
        if sin_reclamadas:
            L.append(f"  hojas sin ninguna factura reclamada: {rc._miles(sin_reclamadas)}")
        malos = {h["clave"] for h in hojas if h["error"]}
        if malos:
            L.append(f"  archivos que no se dejaron leer otra vez: {rc._miles(len(malos))}")
        formas = Counter(
            " | ".join(qo.titulo_para_el_chat(t) for t in h["titulos"] if t)[:78] for h in hojas
        )
        L.append("  forma de los títulos (las 5 más comunes):")
        for forma, n in formas.most_common(5):
            L.append(f"  - {rc._miles(n)} hojas: {forma}")
    L.append("")
    glosadas = [x for x in filas if x["con_81"]]
    L.append("2. LAS GLOSADAS (8.1), POR LO QUE DICEN ESAS HOJAS")
    L.append("  en juego: la regla del recurso")
    L.append(f"  {'lo que dicen las hojas':<46}{'glosadas':>9}  {'en juego':>14}")
    for estado in ESTADOS:
        xs = [x for x in glosadas if x["estado"] == estado]
        L.append(
            f"  {estado:<46}{rc._miles(len(xs)):>9}  {_plata(sum(x['en_juego'] for x in xs)):>14}"
        )
    L.append(
        f"  {'Total':<46}{rc._miles(len(glosadas)):>9}"
        f"  {_plata(sum(x['en_juego'] for x in glosadas)):>14}"
    )
    L.append("")
    L.append("  por grupo (el que tenían sin este origen):")
    L.append(
        f"  {'grupo':<36}{'glosadas':>9}{'radicadas':>11}  {'en juego radicadas':>19}"
        f"{'no aparecen':>13}"
    )
    for letra, nombre, _h, _q in gs.GRUPOS:
        xs = [x for x in glosadas if x["letra"] == letra]
        if not xs:
            continue
        rad = [x for x in xs if x["estado"] == RADICADA]
        no = [x for x in xs if x["estado"] == NO_APARECE]
        L.append(
            f"  {gs.NOMBRE[letra][:35]:<36}{rc._miles(len(xs)):>9}{rc._miles(len(rad)):>11}"
            f"  {_plata(sum(x['en_juego'] for x in rad)):>19}{rc._miles(len(no)):>13}"
        )
    L.append("")
    rad = [x for x in glosadas if x["radicaciones"]]
    L.append("3. LAS FECHAS DE COMPARTA (de las glosadas con fecha de radicación)")
    if not rad:
        L.append("  Ninguna glosada tiene fecha de radicación en estas hojas.")
    else:
        primeras = [x["radicaciones"][0] for x in rad]
        L.append(
            f"  la primera radicación: {min(primeras):%d/%m/%Y} · la última:"
            f" {max(primeras):%d/%m/%Y}"
        )
        anos = Counter(f.year for f in primeras)
        L.append(
            "  por año: " + " · ".join(f"{a}: {rc._miles(n)}" for a, n in sorted(anos.items()))
        )
        L.append(
            "  con más de una fecha de radicación:"
            f" {rc._miles(sum(1 for x in rad if len(x['radicaciones']) > 1))} · con más de un"
            f" consecutivo: {rc._miles(sum(1 for x in rad if len(x['consecutivos']) > 1))}"
        )
        con_corte = sum(1 for x in rad if x["cortes"])
        if con_corte:
            L.append(
                "  con una fecha de corte además (no cuenta como radicación):"
                f" {rc._miles(con_corte)}"
            )
        tramos = Counter(
            _tramo((x["radicaciones"][0] - x["recepciones"][0]).days)
            if x["recepciones"]
            else "sin fecha de recepción"
            for x in rad
        )
        L.append(
            "  de la recepción a la radicación: "
            + " · ".join(
                f"{t}: {rc._miles(tramos[t])}"
                for t in (
                    "el mismo día",
                    "de 1 a 30 días",
                    "más de 30 días",
                    "la radicación antes de la recepción",
                    "sin fecha de recepción",
                )
                if tramos[t]
            )
        )
        por_fecha = Counter(x["radicaciones"][0] for x in rad)
        plata = Counter()
        for x in rad:
            plata[x["radicaciones"][0]] += x["en_juego"]
        L.append("  las 10 fechas de radicación con más glosadas:")
        for f, n in sorted(por_fecha.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
            L.append(f"    {f:%d/%m/%Y}: {rc._miles(n)} glosadas ({_plata(plata[f])})")
    L.append("")
    L.append("4. FRENTE A LA HOJA ESCANER DE LA CLÍNICA")
    if not con_escaner:
        L.append(
            "  No se dio el libro de conciliación: para compararlas, se corre con --conciliacion."
        )
    else:
        rec = Counter(x["cruce_rec"]["estado"] for x in glosadas)
        rad_ = Counter(x["cruce_rad"]["estado"] for x in glosadas)
        L.append(
            f"  {'la fecha del ESCANER, de las glosadas':<40}{'frente a la recepción':>24}"
            f"{'frente a la radicación':>25}"
        )
        for e in FRENTE:
            L.append(f"  {e:<40}{rc._miles(rec[e]):>24}{rc._miles(rad_[e]):>25}")
        cerca = sum(
            1
            for x in glosadas
            if x["cruce_rad"]["estado"] == OTRA_FECHA and abs(x["cruce_rad"]["dias"]) <= CERCA
        )
        L.append(
            f"  de las glosadas con otra fecha de radicación, a {CERCA} días o menos:"
            f" {rc._miles(cerca)}"
        )
        L.append("  (la fecha del ESCANER la anotó la Clínica: es su registro, no el de Comparta)")
    L.append("")
    otras = [x for x in filas if not x["con_81"]]
    L.append("5. LAS RECLAMADAS SIN LA 8.1")
    cuenta = Counter(x["estado"] for x in otras)
    L.extend(
        qo._envolver(
            f"  {rc._miles(len(otras))} reclamadas: ",
            [f"{e}: {rc._miles(cuenta[e])}" for e in ESTADOS if cuenta[e]],
        )
    )
    L.append("")
    L.append("LO QUE ESTO NO DICE")
    L.append("  - La fecha de radicación dice cuándo recibió Comparta la factura, no qué")
    L.append("    soportes iban con ella (GC-07).")
    L.append("  - Una glosada que no aparece no prueba que no se radicó (GC-06): puede estar")
    L.append("    en una hoja sin títulos, en una que falta leer o en un archivo que no se bajó.")
    L.append("  - Un renglón sin NIT puede ser de otra IPS con el mismo número: va aparte.")
    L.append("  - Una columna con casi todas sus fechas el día 1 del mes se toma como fecha de")
    L.append("    corte de un informe, no como el día de la radicación: va aparte.")
    L.append("  - Las columnas se reconocen por las palabras de su título: se revisa a mano una")
    L.append("    muestra, en la hoja Hojas_de_radicacion del Excel.")
    return "\n".join(L) + "\n"


# ═══════════════════════════════════════════════════════════════════════
#  El Excel
# ═══════════════════════════════════════════════════════════════════════


def _titulo_de(h: dict, clase: str) -> str:
    i = h["columnas"][clase]
    if i is None:
        return ""
    titulo = h["titulos"][i] if i < len(h["titulos"]) else ""
    return f"{titulo} ({lh.indice_a_letra(i)})"


def exportar(
    carpeta: Path,
    marca: str,
    resumen: str,
    filas: list[dict],
    renglones: list[dict],
    hojas: list[dict],
    con_81: set[str],
) -> Path:
    mem = sqlite3.connect(":memory:")
    orden = {e: i for i, e in enumerate(ESTADOS)}

    def ordenadas(xs: list[dict]) -> list[list]:
        return [
            x["valores"]
            for x in sorted(xs, key=lambda x: (orden[x["estado"]], -x["en_juego"], x["numero"]))
        ]

    consultas = {
        "Glosadas": rl._hoja(
            mem, "glosadas", TITULOS, ordenadas([x for x in filas if x["con_81"]])
        ),
        "Sin_la_81": rl._hoja(
            mem, "sin_la_81", TITULOS, ordenadas([x for x in filas if not x["con_81"]])
        ),
        "Renglones": rl._hoja(
            mem,
            "renglones",
            [
                "factura reclamada",
                "con la 8.1",
                "de quién es el renglón",
                "archivo",
                "hoja",
                "renglón",
                "NIT en la hoja",
                "factura en la hoja",
                "fecha de recepción",
                "lo que dice la celda de recepción",
                "fecha de radicación",
                "lo que dice la celda de radicación",
                "fecha de corte (día 1 del mes; no es la radicación)",
                "consecutivo de radicación",
                "lo que dice el renglón",
            ],
            [
                [
                    r["numero"],
                    "sí" if r["numero"] in con_81 else "no",
                    r["de"],
                    r["archivo"],
                    r["hoja"],
                    r["renglon"],
                    r["nit"],
                    r["factura"],
                    f"{r['recepcion']:%d/%m/%Y}" if r["recepcion"] else "",
                    r["recepcion_texto"],
                    f"{r['radicacion']:%d/%m/%Y}" if r["radicacion"] else "",
                    r["radicacion_texto"],
                    f"{r['corte']:%d/%m/%Y}" if r.get("corte") else "",
                    r["consecutivo"],
                    r["texto"],
                ]
                for r in sorted(
                    renglones, key=lambda r: (r["numero"], r["archivo"], r["hoja"], r["renglon"])
                )
            ],
        ),
        "Hojas_de_radicacion": rl._hoja(
            mem,
            "hojas",
            [
                "archivo",
                "copias iguales",
                "hoja",
                "renglones",
                "títulos de las columnas",
                "columna de la factura",
                "columna de la fecha de radicación",
                "columna de la fecha de recepción",
                "columna del consecutivo",
                "columna del NIT",
                "cómo van las fechas",
                "fecha de corte (día 1 del mes), no la del día",
                "renglones con una factura reclamada",
                "de la Clínica",
                "de otra IPS",
                "sin NIT",
                "nota",
            ],
            [
                [
                    h["archivo"],
                    h["copias"],
                    h["hoja"],
                    h["renglones"],
                    " | ".join(t for t in h["titulos"] if t)[:2000],
                    _titulo_de(h, FACTURA),
                    _titulo_de(h, RADICACION),
                    _titulo_de(h, RECEPCION),
                    _titulo_de(h, CONSECUTIVO),
                    _titulo_de(h, NIT),
                    h["forma"],
                    " · ".join(h.get("corte") or ()),
                    h["pedidos"],
                    h["cuantos"][DE_LA_CLINICA],
                    h["cuantos"][DE_OTRA_IPS],
                    h["cuantos"][SIN_NIT] + h["cuantos"][NIT_VACIO],
                    "; ".join(
                        x
                        for x in (
                            f"no se pudo leer otra vez: {h['error']}" if h["error"] else "",
                            f"{h['de_mas']} celdas más con números de facturas que el bloque 3"
                            " no guardó"
                            if h["de_mas"]
                            else "",
                        )
                        if x
                    ),
                ]
                for h in sorted(hojas, key=lambda h: (h["archivo"], h["hoja"]))
            ],
        ),
    }
    por_fecha: dict[dt.date, list[dict]] = defaultdict(list)
    for x in filas:
        if x["radicaciones"]:
            por_fecha[x["radicaciones"][0]].append(x)
    consultas["Por_fecha"] = rl._hoja(
        mem,
        "por_fecha",
        [
            "fecha de radicación de Comparta (la primera de cada factura)",
            "reclamadas",
            "glosadas (8.1)",
            "en juego de las glosadas",
            "glosadas con la misma fecha en la hoja ESCANER",
        ],
        [
            [
                f"{f:%d/%m/%Y}",
                len(xs),
                sum(1 for x in xs if x["con_81"]),
                sum(x["en_juego"] for x in xs if x["con_81"]),
                sum(
                    1
                    for x in xs
                    if x["con_81"] and x["cruce_rad"] and x["cruce_rad"]["estado"] == LA_MISMA
                ),
            ]
            for f, xs in sorted(por_fecha.items())
        ],
    )
    salida = rc.escribir_excel(mem, carpeta / f"RADICACION_DE_COMPARTA_{marca}", resumen, consultas)
    mem.close()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Todo junto
# ═══════════════════════════════════════════════════════════════════════


def _leer_escaner(a, avance: rc.Avance) -> dict | str | None:
    """Lo de la hoja ESCANER, si se dio el libro de conciliación; un texto si no se puede."""
    if a.conciliacion is None:
        return None
    ruta = Path(a.conciliacion.strip()).expanduser()
    if not a.conciliacion.strip():
        return "no se encontró el libro de conciliación: dé su ruta con --conciliacion"
    if not ruta.is_file():
        return f"no existe el libro de conciliación: {ruta}"
    escaner = ss.leer_escaner(ruta)
    if isinstance(escaner, dict):
        con_fecha = sum(1 for rs in escaner.values() if any(r[0] for r in rs))
        avance.decir(
            f"  La hoja ESCANER: {rc._miles(len(escaner))} números de factura,"
            f" {rc._miles(con_fecha)} con fecha de radicación."
        )
    return escaner


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría: la fecha en que Comparta recibió y radicó cada factura, según las hojas"
            " de radicación de un origen (solo lee)."
        )
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--origen", type=int, help="el número del origen (por defecto, el último que se sumó)"
    )
    ap.add_argument("--facturas", help="el CSV de las facturas reclamadas, si hay más de uno")
    ap.add_argument(
        "--sabana", action="append", default=[], help="una sábana de Comparta (se puede repetir)"
    )
    ap.add_argument(
        "--conciliacion",
        help="el libro CONCILIACION GUANE.xlsx, para comparar con su hoja ESCANER",
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"La radicación de Comparta, según sus hojas (versión {VERSION}). Solo lee.")
    escaner = _leer_escaner(a, avance)
    if isinstance(escaner, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {escaner}")
        return 2
    guardadas = destino / "14_BASE_DE_DATOS" / qo.LEIDAS
    if not guardadas.exists():
        avance.decir(
            "[NO SE PUEDE SEGUIR] falta el bloque 3 (QUE_TRAE_EL_ORIGEN_AUDITORIA): sin él no se"
            " sabe qué hojas de cálculo hay ni dónde están las facturas"
        )
        return 2
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        tablas = rl._tablas(con)
        if "documentos" not in tablas:
            avance.decir("[NO SE PUEDE SEGUIR] falta la etapa 2 (PROCESAR_AUDITORIA)")
            return 2
        if not {"folios", "folios_hechos"} <= tablas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 5 (LEER_SOPORTES_AUDITORIA): sin ella no"
                " se sabe el grupo de cada glosada"
            )
            return 2
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        origen = a.origen or max(raices, default=0)
        if origen not in raices:
            avance.decir(
                f"[NO SE PUEDE SEGUIR] la base no tiene el origen {origen}. Tiene: "
                + ", ".join(f"{n} ({r})" for n, r in raices.items())
            )
            return 2
        lista = rl.buscar_lista_de_facturas(con, raices, Path(a.facturas) if a.facturas else None)
        if isinstance(lista, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {lista}")
            return 2
        facturas, _alertas, _fuente = lista
        nits = Counter(f["nit"] for f in facturas if f["nit"])
        nit = nits.most_common(1)[0][0] if nits else ""
        if not nit:
            avance.decir(
                "[NO SE PUEDE SEGUIR] la lista de facturas no trae el NIT de la Clínica: sin él"
                " no se separan sus renglones de los de otra IPS"
            )
            return 2
        inicial, recurso, _ = rl.buscar_sabanas(con, raices, [Path(s) for s in a.sabana])
        con_81 = rl.con_la_81(facturas, recurso, inicial)
        if con_81 is None:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana"
            )
            return 2
        avance.decir(f"  Origen {origen}: {raices[origen]}")
        info = qo.documentos_de_la_etapa2(con)
        docs = rl.documentos_de_los_origenes(con)
        avance.decir("  El grupo de cada glosada sin este origen…")
        grupos = qo.grupos_sin_el_origen(con, facturas, docs, con_81, nit, origen)
    except BaseException:
        con.close()
        raise
    con.close()
    buscados = frozenset(f["numero"] for f in facturas if len(f["numero"]) >= bp.MIN_CIFRAS)
    renglones, hojas, faltan = renglones_de_radicacion(
        guardadas, raices, info, {origen}, buscados, nit, avance
    )
    filas = armar_filas(facturas, con_81, grupos, recurso, renglones, escaner)
    resumen = armar_resumen(
        origen, raices[origen], nit, filas, renglones, hojas, faltan, escaner is not None
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_RADICACION_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel…")
        carpeta = destino / rl.CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        with qo.temporales_en(destino):
            generados.append(exportar(carpeta, marca, resumen, filas, renglones, hojas, con_81))
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(qo.__file__), qo.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(lh.__file__), lh.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ss.__file__), ss.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"La radicación de Comparta, según sus hojas (versión {VERSION})",
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_RADICACION (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
