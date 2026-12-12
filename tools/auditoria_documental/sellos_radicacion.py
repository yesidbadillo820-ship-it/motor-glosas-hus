"""El sello de recibido de Comparta en el PDF de cada factura: cuáles muestran que se
radicaron, y con qué fecha. SOLO LEE la base de la auditoría: la abre en modo de solo
consulta, no abre los originales y no repite el OCR.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). El 10-12-2026 Claude propuso buscar en las facturas
escaneadas el sello de recibido de Comparta, para saber factura por factura cuáles
quedaron radicadas, sin repetir el OCR. Yesid contestó: «si hazlo».

QUÉ HACE, con lo que ya guardaron las etapas 1, 2 y 5:
 1. Toma las facturas reclamadas (el CSV de la acreencia) y, si está la sábana del
    recurso, cuáles tienen la glosa 8.1.
 2. Junta el texto de cada página de los dos PDF de cada factura:
    - el de la descarga de la acreencia (`D07_<NIT>_número.pdf`);
    - el del archivo de facturación de la Clínica (`139632.pdf`, `CGU183478.pdf`).
    Es el texto que ya está en la base: el digital de la etapa 2 y el del OCR de la
    etapa 5 (`leer_soportes.py` con `--todas`; el archivo de la Clínica, con `--demas`).
 3. En cada página busca una palabra de recibido (RECIBIDO, RADICADO, RADICACIÓN,
    RECEPCIÓN, VENTANILLA) con una fecha cerca, a no más de `VENTANA` letras:
    - si cerca está también el nombre de Comparta, es «SELLO DE COMPARTA»;
    - si no, «POSIBLE SELLO», para revisarlo a mano: el sello pudo salir partido en el
      OCR, o puede ser otra cosa;
    - con «NO» justo antes («NO RADICADO») queda como posible, con su aviso;
    - no cuentan el recibido del paciente («RECIBÍ A SATISFACCIÓN», «COMPROBANTE DE
      RECIBIDO», la firma del usuario) ni el texto clínico («PACIENTE RECIBIDO EN
      URGENCIAS», «MUESTRA RECIBIDA»);
    - una fecha con su propio rótulo (vencimiento, emisión, ingreso…) no es la del sello;
    - tampoco las que imprime el sistema de la Clínica: el encabezado de impresión
      («USUARIO: … FECHA: … HORA: … PAGINA:») y la de la factura electrónica
      («DOCUMENTO GENERADO EL … POR EL PROVEEDOR TECNOLOGICO»);
    - el año que el fechador pone con el mes en letras y el OCR lee con un 7
      («10 MAR 2070») se toma como 2020;
    - sin fecha cerca, cuenta como sello sin fecha legible si la palabra va junto a
      «CUENTAS MÉDICAS» o pegada a «COMPARTA».
 4. De cada factura dice si hay sello, la fecha que trae, en qué PDF y en qué página, qué
    es esa página, la frase donde lo vio y dónde está ese PDF. Avisa:
    - si la fecha del sello es anterior a la de la factura (casi siempre, el OCR) o la
      misma (puede ser la fecha impresa de la factura y no la del sello);
    - si dice «NO» antes de la palabra;
    - si cerca dice devolución, rechazo o anulación;
    - si la página es un soporte de la atención (historia, epicrisis, resultados…),
      donde la palabra puede ser texto clínico.
 5. Con `--conciliacion` (versión 2026-12-10.2) lee la hoja ESCANER del libro de
    conciliación de la Clínica (CONCILIACION_GUANE.xlsx) y compara la fecha del sello de
    cada factura con la fecha de radicación que anotó la Clínica. De esa hoja solo toma
    NRO FACTURA, FECHA RADICACION y OBSERVACION: la columna del paciente no se lee
    (GC-03), y el libro no se cambia (GC-02). Arma además una tabla por lote (cada fecha
    de radicación del escáner): dónde el sello coincide, dónde dice otra fecha y dónde no
    se vio sello. Lo propuso Claude el 10-12-2026, al ver en la primera corrida real que
    el escáner trae solo 29 fechas de radicación (GC-08: «te autorizo para todo arranca
    con todo»).
 6. El diagnóstico de las fechas (versión 2026-12-10.3). La primera corrida con el libro
    mostró que solo 62 de 830 sellos coinciden con la fecha del escáner. Para entender
    por qué sin mirar nombres, el resumen dice:
    - cuántos días separan el sello de la factura y del escáner, por tramos;
    - la fecha de sello que más se repite en cada lote. Un recibido por lote se vería
      como una sola fecha repetida;
    - lo que hay justo antes de la fecha y justo después de la palabra, con solo los
      rótulos de una lista fija a la vista. Lo demás sale como «…» y cada número como
      «#» (GC-03).
 7. La fecha del sello (versión 2026-12-10.4). Yesid subió el Excel de la corrida de las
    12:43, y sus frases mostraron que el detector casi siempre tomaba una fecha impresa
    cerca del sello (la de impresión en 393 de los 958, la de la factura electrónica en
    281), porque la del sello, con el mes en letras, salía del OCR con el año «2070». Con
    la fecha propia del sello, 165 de 203 coincidían con la hoja ESCANER. Desde esta
    versión:
    - no se toman las fechas impresas, y el año «207x» del fechador se lee como «202x»;
    - el sello cuya fecha no se lee queda como sello, sin fecha y con su aviso, y en el
      cruce y en los lotes va en su propia columna («ilegible»);
    - entre dos sellos del mismo nivel gana el que trae fecha, en la página, entre las
      páginas y entre los dos lugares.
 8. Entrega:
    - `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/SELLOS_DE_RADICACION_<fecha>.xlsx`;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

LO QUE NO HACE. No mira la imagen: busca en el texto. Un sello que el OCR no leyó no
aparece, así que «sin sello en el texto» no prueba que la factura no se radicó (GC-06).
Las palabras son PRELIMINARES: la frase de cada una va en el Excel para revisarla a mano,
y la primera corrida con el caso real es la que dice si hay que afinarlas. Un sello puede
ser de otro trámite (la acreencia, el recurso): por eso van la frase y el año. Y nada de
esto dice qué se envió con la acreencia (GC-07). La fecha del escáner es el registro de
la Clínica, no el recibido de Comparta: donde coincide con el sello, las dos fuentes dicen
lo mismo.

PRIVACIDAD (GC-03): el resumen para el chat solo trae cifras. Las frases se quedan en el
Excel, en el PC.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sqlite3
import sys
import textwrap
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import leer_soportes as ls  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-10.4"

SELLO = "SELLO DE COMPARTA"
POSIBLE = "POSIBLE SELLO"
SIN_SELLO = "SIN SELLO EN EL TEXTO"
SIN_LEER = "PDF SIN LEER"
SIN_PDF = "SIN PDF"
ORDEN = (SELLO, POSIBLE, SIN_SELLO, SIN_LEER, SIN_PDF)
ETIQUETAS = {
    SELLO: "sello de Comparta",
    POSIBLE: "posible sello",
    SIN_SELLO: "sin sello en el texto",
    SIN_LEER: "PDF sin leer",
    SIN_PDF: "sin PDF",
}
ACREENCIA = "acreencia"
CLINICA = "archivo de la Clínica"
# Los avisos de cada sello, con el nombre corto con que se cuentan en el resumen.
ANTERIOR = "la fecha del sello es anterior a la factura: revisar (puede ser el OCR)"
LA_MISMA = "la fecha del sello es la misma de la factura: puede ser la fecha impresa"
CON_NO = "dice «NO» antes de la palabra: puede ser «no radicado» (queda como posible)"
DEVOLUCION = "cerca dice devolución, rechazo o anulación: revisar"
DE_LA_ATENCION = "está en una página de la atención: puede ser texto clínico, no el sello"
# Versión 2026-12-10.4: el sello cuya fecha el OCR no deja leer, pero con la palabra junto a
# «CUENTAS MÉDICAS» o a «COMPARTA». Antes no contaba, o se llevaba una fecha impresa cercana.
SIN_FECHA = "la fecha del sello no se lee: se ve la palabra junto a «CUENTAS MÉDICAS» o «COMPARTA»"
# El cruce con la hoja ESCANER del libro de conciliación de la Clínica (versión
# 2026-12-10.2): cómo se ve la fecha del sello frente a la fecha de radicación que anotó
# la Clínica para esa factura.
COINCIDE = "coincide"
OTRA_FECHA = "otra fecha"
SOLO_ESCANER = "sin sello: solo la fecha del escáner"
SELLO_SIN_FECHA = "sello sin fecha legible: solo la fecha del escáner"
SIN_FECHA_ESC = "sin fecha en el escáner"
NO_ESTA = "no está en el escáner"
NO_REPORTA = "NO REPORTA"
MAL_ESCRITA = "mal escrita"
EN_BLANCO = "en blanco"
# A cuántos días un sello con otra fecha se cuenta como «cerca» de la del escáner.
CERCA = 3
ALERTAS = {
    ANTERIOR: "fecha anterior a la factura",
    LA_MISMA: "la misma fecha de la factura",
    CON_NO: "«NO» antes de la palabra",
    DEVOLUCION: "devolución o rechazo cerca",
    DE_LA_ATENCION: "en una página de la atención",
    SIN_FECHA: "sin fecha legible",
}

# Cuántas letras alrededor de la palabra de recibido se miran: la fecha y el nombre de
# Comparta tienen que caer ahí. El texto ya va en una sola línea (`ls.normalizar`).
VENTANA = 150
# Los años en que puede caer un sello de este caso: las facturas son de 2019 a 2021, y
# la acreencia y el recurso, de 2021 y 2022. Una fecha fuera de ahí es ruido del OCR.
ANOS = range(2018, 2025)

# El OCR confunde la O con el cero y la I con el uno o la L.
_RECIBIDO = re.compile(
    r"\b(REC[I1L]B[I1L]D[OA0]S?|RAD[I1L]CAD[OA0]S?|RAD[I1L]CAC[I1L][O0]N|RECEPC[I1L][O0]N"
    r"|VENTAN[I1L]LLA)\b"
)
_COMPARTA = re.compile(r"C[O0]MP[A4]RT[A4]")
# Lo que dice una palabra de recibido sin ser el sello de Comparta: el recibido del
# paciente y el texto clínico de la atención («paciente recibido en urgencias», «muestra
# recibida»). Se busca alrededor de la palabra.
_NO_ES_SELLO = re.compile(
    r"REC[I1L]B[I1L](D[OA0])?\s+A\s+SAT[I1L]SFACC[I1L][O0]N"
    r"|COMPROBANTE\s+DE\s+REC[I1L]B[I1L]D[OA0]"
    r"|FIRMA\s+DEL\s+(USUARIO|PACIENTE)"
    r"|\b(PACIENTE|USUARIO|NEONATO|MUESTRA)S?\s+(ES\s+|FUE\s+)?(REC[I1L]B[I1L]D|RECEPC)"
    r"|\b(REC[I1L]B[I1L]D[OA0]S?|RECEPC[I1L][O0]N)\s+((DEL?|EN)\s+(LA\s+|EL\s+|LOS\s+)?"
    r"(PACIENTE|USUARIO|NEONATO|MUESTRA|URGENCIAS|SALA|UCI|QUIROFANO|CIRUGIA|HOSPITALIZACION"
    r"|OBSERVACION)|PACIENTE|NEONATO|MUESTRA)S?\b"
)
# «NO RADICADO» justo antes de la palabra: puede ser lo contrario de un sello.
_NO_ANTES = re.compile(r"(^|\s)N[O0]\s+(FUE\s+)?$")
_DEVOLUCION = re.compile(r"DEVOL|DEVUEL|RECHAZ|ANULAD")
# Una fecha con su rótulo no es la del sello: «FECHA DE VENCIMIENTO: 01/03/2019». ATENCIÓN y
# SERVICIO solo con «FECHA» delante: sueltos pueden ser del sello («OFICINA DE ATENCIÓN»).
_ROTULO = re.compile(
    r"(\b(EMISION|EXPEDICION|VENCIMIENTO|VENCE|IMPRESION|NACIMIENTO|NAC|INGRESO|EGRESO"
    r"|GENERACION|ELABORACION|FACTURA|FACTURACION|GENERAD[OA]\s+EL)"
    r"|\bFECHA\s+(DE\s+|DEL\s+)?(LA\s+)?(ATENCION|SERVICIO))\.?\s*[:.\-]?\s*$"
)
# Las fechas que imprime el sistema de la Clínica cerca del sello (versión 2026-12-10.4):
# el encabezado de impresión («USUARIO: … FECHA: 05/03/2020 HORA: 10:21 PAGINA: 1») y la
# de la factura electrónica («DOCUMENTO GENERADO EL 16/04/2021 … POR EL PROVEEDOR
# TECNOLOGICO …»). No son la del sello: el Excel de las 12:43 mostró que el detector las
# tomaba en 674 de los 958 sellos.
_FECHA_SOLA = re.compile(r"\bFECHA\s*[:.\-]?\s*$")
_USUARIO = re.compile(r"\bUSUAR[I1L][O0]\b")
_PAGINA = re.compile(r"\bPAG([I1L]NA)?\b")
_PROVEEDOR = re.compile(r"\bPROVEEDOR\s+TECN[O0]L")
# Lo que sigue a la palabra en el sello de Comparta: «RADICADO CUENTAS MÉDICAS». Con eso, o
# con «COMPARTA» a no más de `PEGADO` letras, cuenta como sello aunque su fecha no se lea
# (versión 2026-12-10.4).
PEGADO = 40
_CUENTAS_MEDICAS = re.compile(r"\bCUENTAS?\b|\bMEDICAS?\b")
# El OCR lee a veces una O por un cero y una I o una L por un uno dentro de una fecha
# («15/O2/2O19»). Se cambian solo entre cifras o separadores, y sin mover nada de sitio.
_CERO_DEL_OCR = re.compile(r"(?<=[\d/.\-])[OQ](?=[\d/.\-])")
_UNO_DEL_OCR = re.compile(r"(?<=[\d/.\-])[IL](?=[\d/.\-])")
MESES = {
    "ENE": 1,
    "FEB": 2,
    "MAR": 3,
    "ABR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AGO": 8,
    "SEP": 9,
    "SET": 9,
    "OCT": 10,
    "NOV": 11,
    "DIC": 12,
}
_MES = (
    r"(ENE(?:RO)?|FEB(?:RERO)?|MAR(?:ZO)?|ABR(?:IL)?|MAY(?:O)?|JUN(?:IO)?|JUL(?:IO)?"
    r"|AGO(?:STO)?|SEPT?(?:IEMBRE)?|SET(?:IEMBRE)?|OCT(?:UBRE)?|NOV(?:IEMBRE)?|DIC(?:IEMBRE)?)"
)
_FECHA_DMA = re.compile(r"\b(\d{1,2})\s?[/.\-]\s?(\d{1,2})\s?[/.\-]\s?(\d{4}|\d{2})\b")
_FECHA_AMD = re.compile(r"\b(\d{4})\s?[/.\-]\s?(\d{1,2})\s?[/.\-]\s?(\d{1,2})\b")
_FECHA_MES = re.compile(
    rf"\b(\d{{1,2}})\s?(?:DE\s|[/.\-]\s?)?{_MES}\.?\s?(?:DE\s|DEL\s|[/.\-]\s?)?(\d{{4}}|\d{{2}})\b"
)
# El mes primero («FEB 15 2019», «FEBRERO 15 DE 2019»). El \b después del día impide
# partir el año: en «15 FEB 2019» no se lee un 20 de febrero del 19.
_FECHA_MES_DIA = re.compile(
    rf"\b{_MES}\.?\s?[/.\-]?\s?(\d{{1,2}})\b\s?(?:DE\s|DEL\s|,\s?|[/.\-]\s?)?(\d{{4}}|\d{{2}})\b"
)
# El año primero, con el nombre del mes («2019 FEB 15»).
_FECHA_ANO_MES = re.compile(rf"\b(\d{{4}})\s?[/.\-]?\s?{_MES}\.?\s?[/.\-]?\s?(\d{{1,2}})\b")


def _ano(texto: str) -> int:
    a = int(texto)
    return a + 2000 if a < 100 else a


def _ano_del_fechador(texto: str) -> int:
    """El año de una fecha con el mes en letras, la que pone el fechador del sello. El OCR
    lee su «2» como un «7» («10 MAR 2070»): un año de cuatro cifras entre 2070 y 2079 se
    toma como 2020 a 2029. Solo en esta forma, que es la del sello (versión 2026-12-10.4)."""
    a = _ano(texto)
    return a - 50 if len(texto) == 4 and 2070 <= a <= 2079 else a


def _fecha_impresa(texto: str, desde: int, hasta: int) -> bool:
    """La fecha que imprime el sistema de la Clínica, no la del sello: la del encabezado
    de impresión («USUARIO: … FECHA: 05/03/2020 HORA: … PAGINA: 1»), con «FECHA:» delante
    y «USUARIO» antes o «PAGINA» después, y la de la factura electrónica, con «PROVEEDOR
    TECNOLOGICO» después."""
    antes, despues = texto[max(0, desde - 60) : desde], texto[hasta : hasta + 60]
    if _FECHA_SOLA.search(antes) and (_USUARIO.search(antes) or _PAGINA.search(despues)):
        return True
    return bool(_PROVEEDOR.search(despues))


def _fecha(a: int, m: int, d: int) -> dt.date | None:
    if a not in ANOS:
        return None
    try:
        return dt.date(a, m, d)
    except ValueError:
        return None


def fechas_en(texto: str) -> list[tuple[int, int, dt.date]]:
    """Las fechas que se dejan leer en un texto ya normalizado, con dónde empiezan y
    terminan: 15/02/2019, 15-02-19, 2019-02-15, 15 FEB 2019, 15 DE FEBRERO DE 2019,
    FEB 15 2019, FEBRERO 15 DE 2019 y 2019 FEB 15, también con la O o la I que el OCR pone
    en vez de un cero o un uno. Solo las de `ANOS` y que existan en el calendario."""
    texto = _UNO_DEL_OCR.sub("1", _CERO_DEL_OCR.sub("0", texto))
    salida: list[tuple[int, int, dt.date]] = []
    formas = (
        (_FECHA_DMA, lambda m: (_ano(m[3]), int(m[2]), int(m[1]))),
        (_FECHA_AMD, lambda m: (int(m[1]), int(m[2]), int(m[3]))),
        (_FECHA_MES, lambda m: (_ano_del_fechador(m[3]), MESES[m[2][:3]], int(m[1]))),
        (_FECHA_MES_DIA, lambda m: (_ano_del_fechador(m[3]), MESES[m[1][:3]], int(m[2]))),
        (_FECHA_ANO_MES, lambda m: (_ano_del_fechador(m[1]), MESES[m[2][:3]], int(m[3]))),
    )
    for patron, partes in formas:
        for m in patron.finditer(texto):
            f = _fecha(*partes(m))
            if f:
                salida.append((m.start(), m.end(), f))
    return salida


def _palabra(leida: str) -> str:
    """La palabra de recibido como se escribe, aunque el OCR la haya leído con un cero o
    un uno: así se cuentan juntas."""
    if leida.startswith("RECE"):
        return "RECEPCIÓN"
    if leida.startswith("REC"):
        return "RECIBIDO"
    if leida.startswith("VEN"):
        return "VENTANILLA"
    return "RADICACIÓN" if "CAC" in leida else "RADICADO"


def _rango(s: dict) -> tuple[bool, bool]:
    """Para escoger entre dos sellos: el de Comparta antes que el posible y, a igual nivel,
    el que trae fecha antes que el que no la deja leer (versión 2026-12-10.4)."""
    return (s["nivel"] == SELLO, s["fecha"] is not None)


def sello_en(texto: str) -> dict | None:
    """El sello de recibido de una página, o None. {nivel, fecha, palabra, frase,
    alertas}: nivel SELLO si cerca de la palabra de recibido está el nombre de Comparta, y
    POSIBLE si no. La fecha es la más cercana a la palabra, sin contar las que traen su
    propio rótulo (vencimiento, emisión, ingreso…) ni las que imprime el sistema de la
    Clínica (el encabezado de impresión, la factura electrónica). Sin fecha cerca solo
    cuenta si justo después de la palabra dice «CUENTAS MÉDICAS», como en el sello de
    Comparta, o si «COMPARTA» está pegado a ella: queda sin fecha y con su aviso. Con «NO» justo antes de la palabra queda
    como POSIBLE. De varios, el de Comparta; a igual nivel, el que trae fecha, y si no,
    el primero."""
    t = ls.normalizar(texto)
    fechas = [
        (d, h, f)
        for d, h, f in fechas_en(t)
        if not _ROTULO.search(t[max(0, d - 30) : d]) and not _fecha_impresa(t, d, h)
    ]
    mejor = None
    for m in _RECIBIDO.finditer(t):
        if _NO_ES_SELLO.search(t, max(0, m.start() - 25), m.end() + 45):
            continue
        inicio, fin = max(0, m.start() - VENTANA), m.end() + VENTANA
        cerca = sorted(
            (m.start() - hasta if hasta <= m.start() else max(0, desde - m.end()), desde, f)
            for desde, hasta, f in fechas
            if desde >= inicio and hasta <= fin
        )
        if not cerca and not (
            _CUENTAS_MEDICAS.search(t, m.end(), m.end() + PEGADO)
            or _COMPARTA.search(t, max(0, m.start() - PEGADO), m.end() + PEGADO)
        ):
            continue
        nivel = SELLO if _COMPARTA.search(t, inicio, fin) else POSIBLE
        alertas = []
        if _NO_ANTES.search(t[max(0, m.start() - 9) : m.start()]):
            nivel = POSIBLE
            alertas.append(CON_NO)
        if _DEVOLUCION.search(t, inicio, fin):
            alertas.append(DEVOLUCION)
        if not cerca:
            alertas.append(SIN_FECHA)
        candidato = {
            "nivel": nivel,
            "fecha": cerca[0][2] if cerca else None,
            "palabra": _palabra(m[1]),
            "frase": t[inicio:fin].strip(),
            "alertas": alertas,
            # Para el diagnóstico (versión 2026-12-10.3): lo que hay justo antes de la
            # fecha y justo después de la palabra. Sale sin nombres (forma_sin_nombres).
            "antes": t[max(0, cerca[0][1] - 40) : cerca[0][1]] if cerca else "",
            "despues": t[m.end() : m.end() + 40],
        }
        if mejor is None or _rango(candidato) > _rango(mejor):
            mejor = candidato
            if _rango(mejor) == (True, True):
                break
    return mejor


def sello_de_los_pdf(
    documentos: list[int], folios: dict[int, list[tuple]], leidos: set[int]
) -> dict:
    """El mejor sello de los PDF de una factura en un mismo lugar (la acreencia o el
    archivo de la Clínica): {resultado, documento, pagina, clase, fecha, palabra, frase}.
    Sin PDF, SIN_PDF; con PDF pero ninguno leído por la etapa 5, SIN_LEER."""
    if not documentos:
        return {"resultado": SIN_PDF}
    leidos_aca = [d for d in documentos if folios.get(d) or d in leidos]
    if not leidos_aca:
        return {"resultado": SIN_LEER}
    mejor = None
    paginas = ((d, *pagina) for d in leidos_aca for pagina in folios.get(d, []))
    for d, p, clase, _frase, _metodo, _calidad, texto in paginas:
        s = sello_en(texto)
        if s and (mejor is None or _rango(s) > _rango(mejor)):
            alertas = [*s["alertas"], *([DE_LA_ATENCION] if clase in ls.ATENCION else [])]
            mejor = {**s, "alertas": alertas, "documento": d, "pagina": p, "clase": clase}
            if _rango(s) == (True, True):
                break
    if mejor is None:
        return {"resultado": SIN_SELLO}
    resultado = mejor.pop("nivel")
    return {"resultado": resultado, **mejor}


def _en(r: dict) -> str:
    """Lo que hay en los PDF de un lugar, para su columna: el resultado, la página y la
    fecha. Así se ven las dos fechas cuando hay sello en los dos lugares."""
    if r["resultado"] in (SELLO, POSIBLE):
        fecha = f"{r['fecha']:%d/%m/%Y}" if r.get("fecha") else "sin fecha legible"
        return f"{r['resultado']} (pág. {r['pagina']}, {fecha})"
    return r["resultado"]


def resultado_de_factura(acreencia: dict, clinica: dict) -> tuple[dict, str]:
    """El resultado de la factura y de qué lugar sale: el sello de Comparta antes que el
    posible; a igual nivel, el que trae fecha (versión 2026-12-10.4) y, si los dos la
    traen o ninguno, el PDF de la acreencia antes que el de la Clínica. Sin sello, lo más
    avanzado de los dos lugares: sin sello en el texto, sin leer, sin PDF."""
    for nivel in (SELLO, POSIBLE):
        de_este = [
            (r, lugar)
            for r, lugar in ((acreencia, ACREENCIA), (clinica, CLINICA))
            if r["resultado"] == nivel
        ]
        if de_este:
            con_fecha = [x for x in de_este if x[0].get("fecha")]
            return (con_fecha or de_este)[0]
    for nivel in (SIN_SELLO, SIN_LEER):
        if nivel in (acreencia["resultado"], clinica["resultado"]):
            return {"resultado": nivel}, ""
    return {"resultado": SIN_PDF}, ""


def juntar_lugares(
    *partes: dict[tuple[str, int], list[str]],
) -> dict[tuple[str, int], list[str]]:
    """Dónde está cada PDF de cada factura, de la acreencia y de la Clínica juntos. Si un
    mismo documento sale en los dos (dos copias idénticas), se suman sus lugares, sin
    repetir ninguno: no se pisa uno con el otro."""
    juntos: dict[tuple[str, int], list[str]] = {}
    for parte in partes:
        for clave, donde in parte.items():
            lista = juntos.setdefault(clave, [])
            lista += [x for x in donde if x not in lista]
    return juntos


def _donde(lugares: list[str]) -> str:
    if not lugares:
        return ""
    mas = len(lugares) - 1
    return lugares[0] + (f" (y {mas} copia{'s' if mas > 1 else ''} más)" if mas else "")


def alerta_de_la_fecha(sello: dt.date | None, factura_iso: str | None) -> str:
    """El aviso de la fecha del sello frente a la de la factura, o ""."""
    if not sello or not factura_iso:
        return ""
    if sello.isoformat() < factura_iso:
        return ANTERIOR
    return LA_MISMA if sello.isoformat() == factura_iso else ""


def _numero_del_escaner(valor) -> str | None:
    """El número de una factura de la hoja ESCANER, sin «CGU» ni ceros a la izquierda:
    183478, «183478» y «CGU183478» son la misma. Lo que no tiene esa forma («1}2149») no se
    toma: no se adivina el número."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else None
    m = re.fullmatch(r"[A-Z]{0,4}[\s\-]*(\d+)", str(valor or "").strip().upper())
    return str(int(m[1])) if m else None


def _fecha_del_escaner(valor) -> tuple[dt.date | None, str, str]:
    """(la fecha de radicación, su estado, lo que dice la celda). El estado es «con
    fecha» si hay una fecha, NO_REPORTA, MAL_ESCRITA («10-03-202») o EN_BLANCO."""
    if isinstance(valor, dt.datetime):
        return valor.date(), "con fecha", ""
    if isinstance(valor, dt.date):
        return valor, "con fecha", ""
    texto = str(valor if valor is not None else "").strip()
    if not texto:
        return None, EN_BLANCO, ""
    if ls.normalizar(texto) == NO_REPORTA:
        return None, NO_REPORTA, texto
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", texto)
    f = _fecha(int(m[3]), int(m[2]), int(m[1])) if m else None
    return (f, "con fecha", "") if f else (None, MAL_ESCRITA, texto)


def leer_escaner(ruta: Path) -> dict[str, list[tuple]] | str:
    """La hoja ESCANER del libro de conciliación de la Clínica: de cada número de factura,
    sus renglones (fecha de radicación, estado, lo que dice la celda, observación). Solo
    lee las columnas NRO FACTURA, FECHA RADICACION y OBSERVACION: la del paciente no se
    toca (GC-03). Un texto si no se puede leer."""
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        with warnings.catch_warnings():
            # El libro trae formatos condicionales que openpyxl no maneja y lo avisa en
            # pantalla. No cambia nada de lo que se lee.
            warnings.simplefilter("ignore", UserWarning)
            wb = load_workbook(ruta, read_only=True, data_only=True)
    except (OSError, zipfile.BadZipFile, InvalidFileException, KeyError, ValueError) as e:
        return f"no se pudo abrir el libro de conciliación ({type(e).__name__}): {ruta}"
    try:
        hoja = next(
            (ws for ws in wb.worksheets if ls.normalizar(ws.title).startswith("ESCANER")), None
        )
        if hoja is None:
            return f"el libro de conciliación no tiene la hoja ESCANER: {ruta}"
        filas = hoja.iter_rows(values_only=True)
        titulos = [rl._clave(c) for c in next(filas, ())]
        if "nrofactura" not in titulos or "fecharadicacion" not in titulos:
            return "la hoja ESCANER no tiene las columnas NRO FACTURA y FECHA RADICACION"
        i_fac, i_rad = titulos.index("nrofactura"), titulos.index("fecharadicacion")
        i_obs = titulos.index("observacion") if "observacion" in titulos else None

        def celda(fila: tuple, i: int | None):
            return fila[i] if i is not None and i < len(fila) else None

        salida: dict[str, list[tuple]] = defaultdict(list)
        for fila in filas:
            n = _numero_del_escaner(celda(fila or (), i_fac))
            if n:
                obs = str(celda(fila, i_obs) or "").strip()
                salida[n].append((*_fecha_del_escaner(celda(fila, i_rad)), obs))
        return dict(salida)
    finally:
        wb.close()


def cruce_con_el_escaner(
    sello: dt.date | None, renglones: list[tuple], hay_sello: bool = False
) -> dict:
    """La fecha del sello frente a la de radicación que anotó la Clínica en la hoja ESCANER:
    {estado, fechas, texto, dias, observacion}. Con varios renglones del mismo número vale
    la fecha más cercana a la del sello. `dias` es el sello menos el escáner. `hay_sello`
    dice si hay sello aunque su fecha no se lea (versión 2026-12-10.4)."""
    observacion = " · ".join(sorted({o for *_r, o in renglones if o}))
    if not renglones:
        return {"estado": NO_ESTA, "fechas": [], "texto": NO_ESTA, "dias": None, "observacion": ""}
    fechas = sorted({f for f, _e, _t, _o in renglones if f})
    if not fechas:
        texto = " · ".join(
            sorted({f"{e}: {t}" if e == MAL_ESCRITA else e for _f, e, t, _o in renglones})
        )
        return {
            "estado": SIN_FECHA_ESC,
            "fechas": [],
            "texto": texto,
            "dias": None,
            "observacion": observacion,
        }
    texto = " · ".join(f"{f:%d/%m/%Y}" for f in fechas)
    if sello is None:
        return {
            "estado": SELLO_SIN_FECHA if hay_sello else SOLO_ESCANER,
            "fechas": fechas,
            "texto": texto,
            "dias": None,
            "observacion": observacion,
        }
    dias = min(((sello - f).days for f in fechas), key=abs)
    estado = COINCIDE if dias == 0 else OTRA_FECHA
    return {
        "estado": estado,
        "fechas": fechas,
        "texto": texto,
        "dias": dias,
        "observacion": observacion,
    }


def _de_iso(texto: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(texto) if texto else None
    except ValueError:
        return None  # una fecha de factura que no se entiende no entra en el diagnóstico


def _coincide(c: dict | None) -> str:
    """Lo que dice la columna «¿el sello coincide con el ESCANER?»."""
    if c and c["estado"] == SELLO_SIN_FECHA:
        return "no se sabe: la fecha del sello no se lee"
    if not c or c["dias"] is None:
        return ""
    if c["dias"] == 0:
        return "sí"
    cuantos = abs(c["dias"])
    return f"no: el sello es {cuantos} día{'s' if cuantos > 1 else ''} {'después' if c['dias'] > 0 else 'antes'}"


# El diagnóstico de las fechas (versión 2026-12-10.3). La primera corrida con el libro de
# conciliación mostró que solo 62 de 830 sellos coinciden con la fecha del escáner: hace
# falta ver, sin nombres, cómo se separan las fechas y qué rodea a la fecha del sello.
TRAMOS = (
    (-(10**6), -366, "más de un año antes"),
    (-365, -31, "1 a 12 meses antes"),
    (-30, -8, "8 a 30 días antes"),
    (-7, -1, "1 a 7 días antes"),
    (0, 0, "el mismo día"),
    (1, 7, "1 a 7 días después"),
    (8, 30, "8 a 30 días después"),
    (31, 365, "1 a 12 meses después"),
    (366, 10**6, "más de un año después"),
)


def tramo(dias: int) -> str:
    """El tramo de una diferencia en días: «1 a 7 días antes», «el mismo día»…"""
    return next(n for desde, hasta, n in TRAMOS if desde <= dias <= hasta)


# Las palabras que se dejan ver en lo que rodea al sello: rótulos y palabras comunes de
# una factura o de un sello. Todo lo demás (un nombre, por ejemplo) sale como «…», y cada
# número como «#», así el resumen sigue sin datos de pacientes (GC-03).
_PALABRAS_QUE_SE_VEN = frozenset(
    """
    A AL AM ANO ATENCION AUTORIZACION CARTERA CC CLIENTE CLINICA CODIGO COBRO COMPARTA CON
    CONTRATO COPIA CORTE CUENTA CUENTAS CUFE DE DEL DESDE DEVOLUCION DIA DIAN EGRESO EL
    ELECTRONICA EMISION EN ENTIDAD EPS EPSS EXPEDICION FACTURA FACTURACION FACTURAS FECHA
    FIRMA FOLIO FOLIOS GENERACION GLOSA GUANE H HASTA HORA IMPRESION INGRESO IPS IVA LA LAS
    LOS MEDICAS MES N NIT NO NRO NUMERO ORDEN ORIGINAL PACIENTE PAG PAGINA PAGO PARA PERIODO
    PM POR RADICACION RADICADA RADICADAS RADICADO RADICADOS RECEPCION RECIBIDA RECIBIDAS
    RECIBIDO RECIBIDOS REGIMEN S SAS SELLO SERVICIO SERVICIOS SIN SUBSIDIADO TOTAL UNICA
    USUARIO VALIDACION VALOR VENCE VENCIMIENTO VENTA VENTANILLA Y
    ENE FEB MAR ABR MAY JUN JUL AGO SEP SEPT SET OCT NOV DIC ENERO FEBRERO MARZO ABRIL MAYO
    JUNIO JULIO AGOSTO SEPTIEMBRE SETIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE
    """.split()
)


def forma_sin_nombres(texto: str, cuantas: int, del_final: bool) -> str:
    """La forma de un pedazo de texto, sin nombres: las palabras de la lista se ven, las
    demás van como «…» (varias seguidas, una sola vez) y cada número como «#». Se queda con
    las `cuantas` últimas piezas (`del_final`) o con las primeras."""
    piezas: list[str] = []
    for f in re.findall(r"[A-Z]+|\d+|[^\sA-Z\d]", ls.normalizar(texto)):
        x = "#" if f.isdigit() else (f if f in _PALABRAS_QUE_SE_VEN else "…") if f.isalpha() else f
        if not (x == "…" and piezas and piezas[-1] == "…"):
            piezas.append(x)
    return " ".join(piezas[-cuantas:] if del_final else piezas[:cuantas])


TITULOS = [
    "factura",
    "fecha de la factura",
    "¿glosa 8.1?",
    "valor reclamado",
    "en juego",
    "sello",
    "fecha del sello",
    "en qué PDF",
    "página",
    "qué es esa página (preliminar)",
    "palabra que lo marcó",
    "frase donde se vio (preliminar)",
    "dónde está ese PDF",
    "en el PDF de la acreencia",
    "en el PDF del archivo de la Clínica",
    "alerta",
    "radicación según el ESCANER",
    "¿el sello coincide con el ESCANER?",
    "observación del ESCANER",
]
_RECLAMADO, _EN_JUEGO, _EN_QUE_PDF, _CLASE, _PALABRA = 3, 4, 7, 9, 10


def armar_filas(
    facturas: list[dict],
    con_81: set[str] | None,
    recurso: dict | None,
    de_la_acreencia: dict[str, list[int]],
    de_la_clinica: dict[str, list[int]],
    lugares: dict[tuple[str, int], list[str]],
    folios: dict[int, list[tuple]],
    leidos: set[int],
    escaner: dict[str, list[tuple]] | None = None,
) -> list[dict]:
    """Una fila por factura reclamada, en el orden del CSV de la acreencia. `lugares` es,
    de cada factura y PDF, dónde están sus copias (de la acreencia y de la Clínica).
    `escaner`, si se dio el libro de conciliación, es lo de su hoja ESCANER."""
    filas = []
    for f in facturas:
        n = f["numero"]
        acreencia = sello_de_los_pdf(de_la_acreencia.get(n) or [], folios, leidos)
        clinica = sello_de_los_pdf(de_la_clinica.get(n) or [], folios, leidos)
        r, lugar = resultado_de_factura(acreencia, clinica)
        fecha = r.get("fecha")
        hay_sello = r["resultado"] in (SELLO, POSIBLE)
        alertas = [*r.get("alertas", []), alerta_de_la_fecha(fecha, f.get("fecha_iso"))]
        alertas = [a for a in alertas if a]
        cruce = (
            None if escaner is None else cruce_con_el_escaner(fecha, escaner.get(n, []), hay_sello)
        )
        filas.append(
            {
                "resultado": r["resultado"],
                "con_81": bool(con_81 and n in con_81),
                "fecha": fecha,
                "alertas": alertas,
                "cruce": cruce,
                "fecha_factura": _de_iso(f.get("fecha_iso")),
                "contexto": (r.get("antes", ""), r.get("despues", "")),
                "valores": [
                    ls._factura(f),
                    f["fecha"],
                    ("sí" if n in con_81 else "no") if con_81 is not None else "",
                    f["reclamado"] or 0,
                    rl.en_juego(f, recurso),
                    r["resultado"],
                    fecha.strftime("%d/%m/%Y") if fecha else ("no se lee" if hay_sello else ""),
                    lugar,
                    r.get("pagina", ""),
                    r.get("clase", ""),
                    r.get("palabra", ""),
                    r.get("frase", ""),
                    _donde(lugares.get((n, r["documento"]), [])) if lugar else "",
                    _en(acreencia),
                    _en(clinica),
                    "; ".join(alertas),
                    cruce["texto"] if cruce else "",
                    _coincide(cruce),
                    cruce["observacion"] if cruce else "",
                ],
            }
        )
    return filas


def _renglones(titulo: str, cuentas: list[tuple[str, int]]) -> list[str]:
    """Un renglón «titulo: a: 1 · b: 2», partido para que quepa en la pantalla del PC."""
    texto = " · ".join(f"{k}: {rc._miles(v)}" for k, v in cuentas)
    return textwrap.wrap(
        f"{titulo}: {texto}", width=96, initial_indent="  ", subsequent_indent="    "
    )


TITULOS_LOTES = [
    "fecha de radicación (ESCANER)",
    "facturas reclamadas",
    "con sello o posible que coincide",
    "con sello o posible de otra fecha",
    "con sello o posible sin fecha legible",
    "sin sello ni posible",
    "valor reclamado",
    "con la 8.1",
    "en juego (8.1)",
]


def lotes_del_escaner(filas: list[dict]) -> list[list]:
    """Una fila por cada fecha de radicación de la hoja ESCANER (cada lote que radicó la
    Clínica): cuántas facturas reclamadas trae, en cuántas el sello coincide con esa fecha,
    en cuántas dice otra, en cuántas no se lee, cuántas no muestran sello, y su plata. Una
    factura con dos fechas en el escáner cuenta en los dos lotes."""
    lotes: dict[dt.date, list] = {}
    for f in filas:
        for fecha in (f.get("cruce") or {}).get("fechas", []):
            lote = lotes.setdefault(fecha, [fecha.strftime("%d/%m/%Y"), 0, 0, 0, 0, 0, 0, 0, 0])
            lote[1] += 1
            if f["resultado"] in (SELLO, POSIBLE):
                lote[4 if f["fecha"] is None else 2 if f["fecha"] == fecha else 3] += 1
            else:
                lote[5] += 1
            lote[6] += f["valores"][_RECLAMADO] or 0
            if f["con_81"]:
                lote[7] += 1
                lote[8] += f["valores"][_EN_JUEGO] or 0
    return [lotes[k] for k in sorted(lotes)]


def _tabla(titulos: list[str], filas: list[list[str]], primera: int) -> list[str]:
    """Una tabla de texto: la primera columna a la izquierda, las demás a la derecha."""
    anchos = [max([len(t)] + [len(f[i]) for f in filas]) + 2 for i, t in enumerate(titulos)]
    anchos[0] = max(anchos[0], primera)

    def renglon(celdas: list[str]) -> str:
        return (
            "  "
            + f"{celdas[0]:<{anchos[0]}}"
            + "".join(f"{c:>{a}}" for c, a in zip(celdas[1:], anchos[1:]))
        )

    return [renglon(titulos)] + [renglon(f) for f in filas]


def _tramos(dias: list[int]) -> list[tuple[str, int]]:
    """Cuántas diferencias caen en cada tramo, en el orden de TRAMOS."""
    cuentas = Counter(tramo(d) for d in dias)
    return [(nombre, cuentas[nombre]) for _a, _b, nombre in TRAMOS]


def seccion_de_lo_que_rodea(vistos: list[dict]) -> list[str]:
    """Las formas más comunes, sin nombres, de lo que hay justo antes de la fecha del sello
    y justo después de la palabra que lo marcó."""
    L = [
        "",
        "LO QUE RODEA AL SELLO: los rótulos se ven; lo demás va como «…» y cada número como «#»",
    ]
    for titulo, i, del_final in (
        ("justo antes de la fecha", 0, True),
        ("justo después de la palabra", 1, False),
    ):
        # Lo de antes de la fecha, solo de los sellos que la traen (versión 2026-12-10.4).
        de_estos = [f for f in vistos if f["fecha"]] if i == 0 else vistos
        formas = Counter(forma_sin_nombres(f["contexto"][i], 6, del_final) for f in de_estos)
        L += _tabla(
            [titulo, "sellos"],
            [[forma or "(nada)", rc._miles(n)] for forma, n in formas.most_common(8)],
            0,
        )
    return L


def seccion_de_la_fecha_mas_repetida(vistos: list[dict]) -> list[str]:
    """Por cada lote del escáner, la fecha de sello que más se repite entre sus facturas con
    sello, y a cuántos días del lote queda. Un recibido de Comparta por lote se vería como
    una sola fecha que se repite; una fecha distinta en cada factura, no."""
    por_lote: dict[dt.date, Counter] = defaultdict(Counter)
    for f in vistos:
        if f["fecha"] is None:
            continue  # un sello sin fecha legible no tiene fecha que repetir
        for lote in (f.get("cruce") or {}).get("fechas", []):
            por_lote[lote][f["fecha"]] += 1
    if not por_lote:
        return []
    tabla = []
    for lote in sorted(por_lote):
        cuentas = por_lote[lote]
        fecha, n = max(cuentas.items(), key=lambda kv: (kv[1], -kv[0].toordinal()))
        tabla.append(
            [
                lote.strftime("%d/%m/%Y"),
                rc._miles(sum(cuentas.values())),
                rc._miles(len(cuentas)),
                fecha.strftime("%d/%m/%Y"),
                rc._miles(n),
                f"{(fecha - lote).days:+d}",
            ]
        )
    return [
        "",
        "LA FECHA DE SELLO QUE MÁS SE REPITE EN CADA LOTE (días: esa fecha menos la del lote)",
        *_tabla(
            ["lote", "sellos", "fechas distintas", "la más repetida", "cuántas", "días"], tabla, 0
        ),
    ]


def seccion_del_escaner(filas: list[dict], con_81: set[str] | None) -> list[str]:
    """Lo del cruce con la hoja ESCANER para el resumen: solo cifras y fechas de lote."""
    L = [
        "",
        "EL CRUCE CON LA HOJA ESCANER (la fecha de radicación que anotó la Clínica)",
    ]
    filas_tabla = []
    for etiqueta, fs in [
        (ETIQUETAS[e], [f for f in filas if f["resultado"] == e]) for e in ORDEN
    ] + [("total", filas)]:
        estados = Counter(f["cruce"]["estado"] for f in fs)
        con_sello = any(f["resultado"] in (SELLO, POSIBLE) for f in fs) or etiqueta == "total"
        filas_tabla.append(
            [
                etiqueta,
                rc._miles(len(fs)),
                rc._miles(sum(1 for f in fs if f["cruce"]["fechas"])),
                rc._miles(estados[COINCIDE]) if con_sello else "-",
                rc._miles(estados[OTRA_FECHA]) if con_sello else "-",
                rc._miles(estados[SELLO_SIN_FECHA]) if con_sello else "-",
                rc._miles(estados[SIN_FECHA_ESC]),
                rc._miles(estados[NO_ESTA]),
            ]
        )
    L += _tabla(
        [
            "sello",
            "facturas",
            "con fecha",
            "coincide",
            "otra fecha",
            "ilegible",
            "sin fecha",
            "no está",
        ],
        filas_tabla,
        0,
    )
    L += textwrap.wrap(
        "«con fecha» y «sin fecha» hablan de la fecha del escáner; «ilegible»: hay sello,"
        " pero su fecha no se lee.",
        width=96,
        initial_indent="  ",
        subsequent_indent="  ",
    )
    otras = [f for f in filas if f["cruce"]["estado"] == OTRA_FECHA]
    if otras:
        fechas_de_lote = {d for f in filas for d in f["cruce"]["fechas"]}
        cerca = sum(1 for f in otras if abs(f["cruce"]["dias"]) <= CERCA)
        de_otro_lote = sum(
            1 for f in otras if abs(f["cruce"]["dias"]) > CERCA and f["fecha"] in fechas_de_lote
        )
        L += _renglones(
            "de los sellos con otra fecha",
            [
                (f"a {CERCA} días o menos", cerca),
                ("en la fecha de otro lote", de_otro_lote),
                ("el resto", len(otras) - cerca - de_otro_lote),
            ],
        )
    con_escaner = [f["cruce"]["dias"] for f in filas if f["cruce"]["dias"] is not None]
    if con_escaner:
        L += _renglones("el sello frente al escáner", _tramos(con_escaner))
    devueltas = [f for f in filas if "DEVOLUCION" in ls.normalizar(f["cruce"]["observacion"])]
    if devueltas:
        L += _renglones(
            "con «DEVOLUCION» en la observación del escáner",
            [
                ("facturas", len(devueltas)),
                (
                    "de ellas con sello o posible",
                    sum(1 for f in devueltas if f["resultado"] in (SELLO, POSIBLE)),
                ),
            ],
        )
    lotes = lotes_del_escaner(filas)
    if lotes:
        con_coincidencia = sum(1 for lo in lotes if lo[2])
        L += [
            "",
            f"LOS LOTES DEL ESCÁNER: {rc._miles(len(lotes))} FECHAS DE RADICACIÓN"
            f" (en {rc._miles(con_coincidencia)} hay al menos un sello que coincide)",
        ]
        titulos = ["fecha", "facturas", "coincide", "otra fecha", "ilegible", "sin sello"]
        titulos += ["reclamado"]
        if con_81 is not None:
            titulos += ["8.1", "en juego"]
        tabla = []
        for lo in lotes:
            celdas = [lo[0], *(rc._miles(x) for x in lo[1:6]), ls._plata(lo[6])]
            if con_81 is not None:
                celdas += [rc._miles(lo[7]), ls._plata(lo[8])]
            tabla.append(celdas)
        L += _tabla(titulos, tabla, 0)
    L += seccion_de_la_fecha_mas_repetida([f for f in filas if f["resultado"] in (SELLO, POSIBLE)])
    return L


def armar_resumen(filas: list[dict], con_81: set[str] | None) -> str:
    """El resumen para el chat: solo cifras (GC-03). Con el libro de conciliación, también
    el cruce con su hoja ESCANER."""

    def cifras(fs: list[dict], i: int) -> list[str]:
        return [rc._miles(len(fs)), ls._plata(sum(f["valores"][i] or 0 for f in fs))]

    L = [
        f"EL SELLO DE RECIBIDO DE COMPARTA EN EL PDF DE CADA FACTURA (versión {VERSION})",
        "PRELIMINAR: busca en el texto que ya está en la base; no mira la imagen.",
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}",
        "",
        f"FACTURAS RECLAMADAS: {rc._miles(len(filas))}",
    ]
    columnas = ["reclamadas", "reclamado"]
    if con_81 is not None:
        columnas += ["con la 8.1", "en juego"]
    tabla = []
    for etiqueta, fs in [
        (ETIQUETAS[e], [f for f in filas if f["resultado"] == e]) for e in ORDEN
    ] + [("total", filas)]:
        c = cifras(fs, _RECLAMADO)
        if con_81 is not None:
            c += cifras([f for f in fs if f["con_81"]], _EN_JUEGO)
        tabla.append((etiqueta, c))
    ancho = max([len("sello")] + [len(e) for e, _c in tabla]) + 2
    anchos = [max([len(t)] + [len(c[i]) for _e, c in tabla]) + 2 for i, t in enumerate(columnas)]
    L.append("  " + f"{'sello':<{ancho}}" + "".join(f"{t:>{a}}" for t, a in zip(columnas, anchos)))
    for etiqueta, c in tabla:
        L.append("  " + f"{etiqueta:<{ancho}}" + "".join(f"{x:>{a}}" for x, a in zip(c, anchos)))
    if con_81 is None:
        L.append("  (sin la sábana del recurso no se sabe cuáles tienen la 8.1)")
    vistos = [f for f in filas if f["resultado"] in (SELLO, POSIBLE)]
    if vistos:
        L += ["", f"DE LAS {rc._miles(len(vistos))} CON SELLO O POSIBLE SELLO"]
        con_fecha = [f for f in vistos if f["fecha"]]
        por_ano = Counter(f["fecha"].year for f in con_fecha)
        L += _renglones(
            "la fecha del sello, por año",
            [*sorted(por_ano.items()), ("sin fecha legible", len(vistos) - len(con_fecha))],
        )
        for titulo, i in (
            ("en qué PDF", _EN_QUE_PDF),
            ("qué es esa página", _CLASE),
            ("la palabra que lo marcó", _PALABRA),
        ):
            L += _renglones(titulo, Counter(f["valores"][i] for f in vistos).most_common())
        alertas = Counter(a for f in vistos for a in f["alertas"])
        L += _renglones("con alerta", [(corto, alertas[a]) for a, corto in ALERTAS.items()])
        dias_factura = [
            (f["fecha"] - f["fecha_factura"]).days for f in con_fecha if f["fecha_factura"]
        ]
        if dias_factura:
            L += _renglones("el sello frente a la factura", _tramos(dias_factura))
        L += seccion_de_lo_que_rodea(vistos)
    if filas and filas[0].get("cruce") is not None:
        L += seccion_del_escaner(filas, con_81)
    L += [
        "",
        "LO QUE ESTO NO DICE",
        "  - Un sello que el OCR no leyó no aparece: «sin sello en el texto» no prueba que",
        "    la factura no se radicó (GC-06).",
        "  - Las palabras son preliminares: se revisa a mano una muestra, con la frase y la",
        "    página que trae el Excel.",
        "  - Un sello puede ser de otro trámite (la acreencia, el recurso): se mira el año.",
        "  - Las fechas que imprime el sistema de la Clínica cerca del sello (la de impresión,",
        "    la de la factura electrónica) no se toman. Si la del sello no se lee, va en blanco.",
        "  - No dice qué se envió con la acreencia (GC-07).",
    ]
    if filas and filas[0].get("cruce") is not None:
        L += [
            "  - La fecha del escáner la anotó la Clínica: muestra su registro, no el recibido",
            "    de Comparta. Donde coincide con el sello, las dos fuentes dicen lo mismo.",
        ]
    return "\n".join(x.rstrip() for x in L) + "\n"


def exportar(carpeta: Path, marca: str, resumen: str, filas: list[dict]) -> Path:
    """El Excel: Todas, y aparte las de sello y las de posible sello, de más plata a menos.
    Con el libro de conciliación, también la hoja de los lotes del escáner."""
    mem = sqlite3.connect(":memory:")
    consultas = {"Todas": rl._hoja(mem, "todas", TITULOS, [f["valores"] for f in filas])}
    for estado, hoja in ((SELLO, "Con_sello"), (POSIBLE, "Posible_sello")):
        de_este = sorted(
            (f for f in filas if f["resultado"] == estado),
            key=lambda f: (-(f["valores"][_RECLAMADO] or 0), f["valores"][0]),
        )
        consultas[hoja] = rl._hoja(mem, hoja.lower(), TITULOS, [f["valores"] for f in de_este])
    if filas and filas[0].get("cruce") is not None:
        consultas["Por_lote_del_escaner"] = rl._hoja(
            mem, "lotes", TITULOS_LOTES, lotes_del_escaner(filas)
        )
    salida = rc.escribir_excel(mem, carpeta / f"SELLOS_DE_RADICACION_{marca}", resumen, consultas)
    mem.close()
    return salida


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría: el sello de recibido de Comparta en el PDF de cada factura, con el texto"
            " que ya está en la base (solo lee)."
        )
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument("--facturas", help="el CSV de las facturas reclamadas, si hay más de uno")
    ap.add_argument(
        "--sabana", action="append", default=[], help="una sábana de Comparta (se puede repetir)"
    )
    ap.add_argument(
        "--conciliacion",
        help="el libro CONCILIACION_GUANE.xlsx, para cruzar el sello con su hoja ESCANER",
    )
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"El sello de recibido de Comparta (versión {VERSION}). Solo lee.")
    escaner = None
    if a.conciliacion is not None:
        ruta_libro = Path(a.conciliacion.strip()).expanduser()
        if not a.conciliacion.strip():
            escaner = "no se encontró el libro de conciliación: dé su ruta con --conciliacion"
        elif not ruta_libro.is_file():
            escaner = f"no existe el libro de conciliación: {ruta_libro}"
        else:
            escaner = leer_escaner(ruta_libro)
        if isinstance(escaner, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {escaner}")
            return 2
        con_fecha = sum(1 for rs in escaner.values() if any(r[0] for r in rs))
        avance.decir(
            f"  La hoja ESCANER: {rc._miles(len(escaner))} números de factura,"
            f" {rc._miles(con_fecha)} con fecha de radicación."
        )
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        tablas = rl._tablas(con)
        if "documentos" not in tablas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 2 (PROCESAR_AUDITORIA): sin ella no se"
                " sabe qué hay adentro de cada ZIP"
            )
            return 2
        if not {"folios", "folios_hechos"} <= tablas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 5 (LEER_SOPORTES_AUDITORIA): sin ella no"
                " está el texto de las páginas escaneadas"
            )
            return 2
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        lista = rl.buscar_lista_de_facturas(con, raices, Path(a.facturas) if a.facturas else None)
        if isinstance(lista, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {lista}")
            return 2
        facturas, _alertas, _fuente = lista
        nits = Counter(f["nit"] for f in facturas if f["nit"])
        nit = nits.most_common(1)[0][0] if nits else ""
        inicial, recurso, _ = rl.buscar_sabanas(con, raices, [Path(s) for s in a.sabana])
        con_81 = rl.con_la_81(facturas, recurso, inicial)
        docs = rl.documentos_de_los_origenes(con)
        rel = rl.relacionar(facturas, docs, nit)
        origenes = {n: (r, rl.pista_del_origen(con, n)) for n, r in raices.items()}
        mirar = set(rl.origenes_de_la_acreencia(origenes) or raices)
        _lista, de_la_acreencia, lugares, _vacios = ls.objetivos(
            con, facturas, rel, con_81 or set(), True
        )
        de_la_clinica, lugares_clinica = ls.documentos_de(
            con,
            rl.pdfs_con_solo_el_numero(docs, {f["numero"] for f in facturas}, frozenset(mirar)),
        )
        lugares = juntar_lugares(lugares, lugares_clinica)
        todos = sorted(
            {d for ds in de_la_acreencia.values() for d in ds}
            | {d for ds in de_la_clinica.values() for d in ds}
        )
        avance.decir(
            f"  {rc._miles(len(facturas))} facturas reclamadas; buscando el sello en el texto de"
            f" {rc._miles(len(todos))} PDF…"
        )
        folios = ls.folios_de(con, todos)
        leidos = ls.documentos_leidos(con, todos)
    finally:
        con.close()
    filas = armar_filas(
        facturas, con_81, recurso, de_la_acreencia, de_la_clinica, lugares, folios, leidos, escaner
    )
    resumen = armar_resumen(filas, con_81)
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_SELLOS_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel…")
        carpeta = destino / rl.CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        generados.append(exportar(carpeta, marca, resumen, filas))
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ls.__file__), ls.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"El sello de recibido de Comparta (versión {VERSION})",
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_SELLOS (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
