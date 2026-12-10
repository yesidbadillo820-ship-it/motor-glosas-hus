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
    - una fecha con su propio rótulo (vencimiento, emisión, ingreso…) no es la del sello.
 4. De cada factura dice si hay sello, la fecha que trae, en qué PDF y en qué página, qué
    es esa página, la frase donde lo vio y dónde está ese PDF. Avisa:
    - si la fecha del sello es anterior a la de la factura (casi siempre, el OCR) o la
      misma (puede ser la fecha impresa de la factura y no la del sello);
    - si dice «NO» antes de la palabra;
    - si cerca dice devolución, rechazo o anulación;
    - si la página es un soporte de la atención (historia, epicrisis, resultados…),
      donde la palabra puede ser texto clínico.
 5. Entrega:
    - `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/SELLOS_DE_RADICACION_<fecha>.xlsx`;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

LO QUE NO HACE. No mira la imagen: busca en el texto. Un sello que el OCR no leyó no
aparece, así que «sin sello en el texto» no prueba que la factura no se radicó (GC-06).
Las palabras son PRELIMINARES: la frase de cada una va en el Excel para revisarla a mano,
y la primera corrida con el caso real es la que dice si hay que afinarlas. Un sello puede
ser de otro trámite (la acreencia, el recurso): por eso van la frase y el año. Y nada de
esto dice qué se envió con la acreencia (GC-07).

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
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import leer_soportes as ls  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-10"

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
ALERTAS = {
    ANTERIOR: "fecha anterior a la factura",
    LA_MISMA: "la misma fecha de la factura",
    CON_NO: "«NO» antes de la palabra",
    DEVOLUCION: "devolución o rechazo cerca",
    DE_LA_ATENCION: "en una página de la atención",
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
    r"|GENERACION|ELABORACION|FACTURA|FACTURACION)"
    r"|\bFECHA\s+(DE\s+|DEL\s+)?(LA\s+)?(ATENCION|SERVICIO))\.?\s*[:.\-]?\s*$"
)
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
        (_FECHA_MES, lambda m: (_ano(m[3]), MESES[m[2][:3]], int(m[1]))),
        (_FECHA_MES_DIA, lambda m: (_ano(m[3]), MESES[m[1][:3]], int(m[2]))),
        (_FECHA_ANO_MES, lambda m: (int(m[1]), MESES[m[2][:3]], int(m[3]))),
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


def sello_en(texto: str) -> dict | None:
    """El sello de recibido de una página, o None. {nivel, fecha, palabra, frase,
    alertas}: nivel SELLO si cerca de la palabra de recibido están una fecha y el nombre de
    Comparta, y POSIBLE si solo está la fecha. La fecha es la más cercana a la palabra,
    sin contar las que traen su propio rótulo (vencimiento, emisión, ingreso…). Con «NO»
    justo antes de la palabra queda como POSIBLE. De varios, el de Comparta y, a igual
    nivel, el primero."""
    t = ls.normalizar(texto)
    fechas = [(d, h, f) for d, h, f in fechas_en(t) if not _ROTULO.search(t[max(0, d - 30) : d])]
    mejor = None
    for m in _RECIBIDO.finditer(t):
        if _NO_ES_SELLO.search(t, max(0, m.start() - 25), m.end() + 45):
            continue
        inicio, fin = max(0, m.start() - VENTANA), m.end() + VENTANA
        cerca = sorted(
            (m.start() - hasta if hasta <= m.start() else max(0, desde - m.end()), f)
            for desde, hasta, f in fechas
            if desde >= inicio and hasta <= fin
        )
        if not cerca:
            continue
        nivel = SELLO if _COMPARTA.search(t, inicio, fin) else POSIBLE
        alertas = []
        if _NO_ANTES.search(t[max(0, m.start() - 9) : m.start()]):
            nivel = POSIBLE
            alertas.append(CON_NO)
        if _DEVOLUCION.search(t, inicio, fin):
            alertas.append(DEVOLUCION)
        if mejor is None or (nivel == SELLO and mejor["nivel"] != SELLO):
            mejor = {
                "nivel": nivel,
                "fecha": cerca[0][1],
                "palabra": _palabra(m[1]),
                "frase": t[inicio:fin].strip(),
                "alertas": alertas,
            }
            if nivel == SELLO:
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
        if s and (mejor is None or s["nivel"] == SELLO):
            alertas = [*s["alertas"], *([DE_LA_ATENCION] if clase in ls.ATENCION else [])]
            mejor = {**s, "alertas": alertas, "documento": d, "pagina": p, "clase": clase}
            if s["nivel"] == SELLO:
                break
    if mejor is None:
        return {"resultado": SIN_SELLO}
    resultado = mejor.pop("nivel")
    return {"resultado": resultado, **mejor}


def _en(r: dict) -> str:
    """Lo que hay en los PDF de un lugar, para su columna: el resultado, la página y la
    fecha. Así se ven las dos fechas cuando hay sello en los dos lugares."""
    if r["resultado"] in (SELLO, POSIBLE):
        return f"{r['resultado']} (pág. {r['pagina']}, {r['fecha']:%d/%m/%Y})"
    return r["resultado"]


def resultado_de_factura(acreencia: dict, clinica: dict) -> tuple[dict, str]:
    """El resultado de la factura y de qué lugar sale: el sello de Comparta antes que el
    posible y, a igual nivel, el PDF de la acreencia antes que el de la Clínica. Sin
    sello, lo más avanzado de los dos lugares: sin sello en el texto, sin leer, sin PDF."""
    for nivel in (SELLO, POSIBLE):
        for r, lugar in ((acreencia, ACREENCIA), (clinica, CLINICA)):
            if r["resultado"] == nivel:
                return r, lugar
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
) -> list[dict]:
    """Una fila por factura reclamada, en el orden del CSV de la acreencia. `lugares` es,
    de cada factura y PDF, dónde están sus copias (de la acreencia y de la Clínica)."""
    filas = []
    for f in facturas:
        n = f["numero"]
        acreencia = sello_de_los_pdf(de_la_acreencia.get(n) or [], folios, leidos)
        clinica = sello_de_los_pdf(de_la_clinica.get(n) or [], folios, leidos)
        r, lugar = resultado_de_factura(acreencia, clinica)
        fecha = r.get("fecha")
        alertas = [*r.get("alertas", []), alerta_de_la_fecha(fecha, f.get("fecha_iso"))]
        alertas = [a for a in alertas if a]
        filas.append(
            {
                "resultado": r["resultado"],
                "con_81": bool(con_81 and n in con_81),
                "fecha": fecha,
                "alertas": alertas,
                "valores": [
                    ls._factura(f),
                    f["fecha"],
                    ("sí" if n in con_81 else "no") if con_81 is not None else "",
                    f["reclamado"] or 0,
                    rl.en_juego(f, recurso),
                    r["resultado"],
                    fecha.strftime("%d/%m/%Y") if fecha else "",
                    lugar,
                    r.get("pagina", ""),
                    r.get("clase", ""),
                    r.get("palabra", ""),
                    r.get("frase", ""),
                    _donde(lugares.get((n, r["documento"]), [])) if lugar else "",
                    _en(acreencia),
                    _en(clinica),
                    "; ".join(alertas),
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


def armar_resumen(filas: list[dict], con_81: set[str] | None) -> str:
    """El resumen para el chat: solo cifras (GC-03)."""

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
        por_ano = Counter(f["fecha"].year for f in vistos)
        L += _renglones("la fecha del sello, por año", sorted(por_ano.items()))
        for titulo, i in (
            ("en qué PDF", _EN_QUE_PDF),
            ("qué es esa página", _CLASE),
            ("la palabra que lo marcó", _PALABRA),
        ):
            L += _renglones(titulo, Counter(f["valores"][i] for f in vistos).most_common())
        alertas = Counter(a for f in vistos for a in f["alertas"])
        L += _renglones("con alerta", [(corto, alertas[a]) for a, corto in ALERTAS.items()])
    L += [
        "",
        "LO QUE ESTO NO DICE",
        "  - Un sello que el OCR no leyó no aparece: «sin sello en el texto» no prueba que",
        "    la factura no se radicó (GC-06).",
        "  - Las palabras son preliminares: se revisa a mano una muestra, con la frase y la",
        "    página que trae el Excel.",
        "  - Un sello puede ser de otro trámite (la acreencia, el recurso): se mira el año.",
        "  - No dice qué se envió con la acreencia (GC-07).",
    ]
    return "\n".join(x.rstrip() for x in L) + "\n"


def exportar(carpeta: Path, marca: str, resumen: str, filas: list[dict]) -> Path:
    """El Excel: Todas, y aparte las de sello y las de posible sello, de más plata a menos."""
    mem = sqlite3.connect(":memory:")
    consultas = {"Todas": rl._hoja(mem, "todas", TITULOS, [f["valores"] for f in filas])}
    for estado, hoja in ((SELLO, "Con_sello"), (POSIBLE, "Posible_sello")):
        de_este = sorted(
            (f for f in filas if f["resultado"] == estado),
            key=lambda f: (-(f["valores"][_RECLAMADO] or 0), f["valores"][0]),
        )
        consultas[hoja] = rl._hoja(mem, hoja.lower(), TITULOS, [f["valores"] for f in de_este])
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
    ap.add_argument("--sin-excel", action="store_true", help="no armar el Excel")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"El sello de recibido de Comparta (versión {VERSION}). Solo lee.")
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
        facturas, con_81, recurso, de_la_acreencia, de_la_clinica, lugares, folios, leidos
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
