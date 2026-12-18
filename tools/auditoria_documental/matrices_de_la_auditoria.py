"""Las cinco matrices de la auditoría Guane–Comparta (GC-05), con lo que ya dejaron las demás
herramientas en sus Excel.

Yesid pidió el 18-11-2026, en GC-05, estos entregables como mínimo, además del informe:
- `MATRIZ_MAESTRA_FACTURAS` (en `04_BASE_MAESTRA_FACTURAS`): una fila por factura reclamada,
  con todo lo que se sabe de ella;
- `AUDITORIA_SERVICIOS_Y_SOPORTES` (en `05_AUDITORIA_CLINICA`): una fila por glosada (8.1),
  con lo que traen sus PDF;
- `AUDITORIA_ECONOMICA` (en `06_AUDITORIA_ECONOMICA`): cada valor por separado (GC-06), los
  totales y los cuadres;
- `MATRIZ_DEMANDA_Y_PRUEBAS` (en `07_AUDITORIA_JURIDICA`): de cada glosada, la prueba que hay
  de cada cosa y lo que falta, y las huellas del expediente;
- `MATRIZ_HALLAZGOS` (en `09_HALLAZGOS_E_INCONSISTENCIAS`): lo encontrado, con cuántas
  facturas, la plata, de dónde sale y lo que no dice.

Además saca `EVIDENCIA_FACTURA_POR_FACTURA` (en `10_INFORMES_POR_FACTURA`), que pidió Yesid el
17-12-2026 «con la factura por factura de lo que se evidencio de cada una», con el formato del
Excel de SIIFA que le sacó otro chat: la hoja RESUMEN con los totales y lo que quiere decir cada
uno, y una hoja por grupo con cada glosada, en palabras, lo que se encontró de ella.

Y, desde el 18-12-2026, `SUBSANAR_FACTURA_POR_FACTURA` (en `10_INFORMES_POR_FACTURA`): de las
4.395 reclamadas, qué se puede subsanar y en qué archivo está la evidencia, con su nombre (GC-14),
con portada, semáforo y una fila corta por factura (GC-15). Lo arma
`subsanar_factura_por_factura.py`.

Con `--copia-en "E:\\NAS_COMPARTA\\SOPORTES"` deja también una copia de los dos Excel de factura
por factura donde están las carpetas de evidencia (GC-12), comprobada por su huella, y los enlaces
de «Abrir carpeta» apuntan allá.

No vuelve a leer los orígenes: junta, factura por factura, los Excel que dejaron las otras
herramientas (el cruce por factura, las glosadas, la radicación de Comparta, los sellos, el NAS
y el índice de las carpetas de evidencia). Tarda un par de minutos y no escribe nada en ellos
ni en la base (GC-02). De cada Excel toma el más nuevo; del índice de las carpetas, el que
tiene más facturas, para no tomar el de un piloto.

Cada matriz dice en su hoja «Léame» de dónde sale cada columna, y en «Fuentes», el archivo de
cada dato con su huella (mandamiento 10). Lleva el identificador interno de cada factura
(F-0001…) además de su número (GC-03): con él se puede compartir una matriz sin el número,
y la equivalencia queda en la maestra. No copia frases de las páginas, que pueden traer el
nombre de un paciente.

Lo que no dice (GC-06 y GC-07): que un PDF traiga un soporte no prueba que se haya entregado
con la acreencia, ni que sea el que pide el Anexo Técnico 5 para ese servicio, que no está
cargado. La clase de cada página sale de sus palabras: es preliminar.

Uso (PowerShell, sesión normal, sin administrador):
    cd C:\\motor-glosas\\repo
    .\\tools\\MATRICES_AUDITORIA.cmd --destino "D:\\AUDITORIA_GUANE_COMPARTA_2026" --copia-en "E:\\NAS_COMPARTA\\SOPORTES"
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)

import carpetas_de_evidencia as ce  # noqa: E402
import glosadas_soportes as gs  # noqa: E402
import leer_soportes as ls  # noqa: E402
import radicacion_comparta as rd  # noqa: E402
import relacionar as rl  # noqa: E402
import sellos_radicacion as ss  # noqa: E402

VERSION = "2026-12-18"

CRUCE = "08_CRUCE_DEMANDA_FACTURAS_SOPORTES"
POR_FACTURA = "10_INFORMES_POR_FACTURA"

# De dónde sale cada dato: la carpeta, el comienzo del nombre del Excel, sus hojas, qué es y
# la herramienta que lo hace. «{n}» es el número del origen del NAS.
FUENTES = {
    "relacion": (
        CRUCE,
        "RELACION_FACTURA_SOPORTE_",
        ("Facturas",),
        "el cruce por factura: los valores de las sábanas y los PDF de cada origen",
        "RELACIONAR_AUDITORIA.cmd",
    ),
    "glosadas": (
        CRUCE,
        "GLOSADAS_CON_Y_SIN_SOPORTES_",
        ("Todas",),
        "las glosadas con y sin soportes: el grupo y lo que trae el PDF",
        "GLOSADAS_SOPORTES_AUDITORIA.cmd",
    ),
    "radicacion": (
        CRUCE,
        "RADICACION_DE_COMPARTA_",
        ("Glosadas", "Sin_la_81"),
        "la radicación según las hojas de Comparta, y la hoja ESCANER de la Clínica",
        "RADICACION_DE_COMPARTA_AUDITORIA.cmd",
    ),
    "sellos": (
        CRUCE,
        "SELLOS_DE_RADICACION_",
        ("Todas",),
        "el sello de recibido en los PDF",
        "SELLOS_RADICACION_AUDITORIA.cmd",
    ),
    "nas": (
        CRUCE,
        "QUE_TRAE_EL_ORIGEN_{n}_",
        ("Glosadas", "Sin_la_81_con_algo"),
        "lo que trae el NAS de Comparta",
        "QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd",
    ),
    "indice": (
        POR_FACTURA,
        "INDICE_DE_EVIDENCIA_POR_FACTURA_",
        ("Facturas",),
        "las carpetas de evidencia por factura",
        "CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd",
    ),
}
# Las que pueden quedar a medias (un piloto, una sola factura): se toma la más completa.
A_MEDIAS = ("indice",)

# Los valores que escriben las herramientas y que aquí se miran.
RADICADA = rd.RADICADA
SOLO_SIN_NIT = rd.SOLO_SIN_NIT
SOLO_OTRA_IPS = rd.SOLO_OTRA_IPS
LA_MISMA = rd.LA_MISMA
SIN_FECHA_ESC = rd.SIN_FECHA_ESC
NO_ESTA = rd.NO_ESTA
CON_SOPORTES = ls.CON_SOPORTES
SELLOS = (ss.SELLO, ss.POSIBLE)
NADA_DIJO = "no se aportó nada para esta factura"  # relacionar._LO_QUE_DIJO_EN_EL_RECURSO
NADA_EN_EL_NAS = "nada de este origen"  # que_trae_el_origen.LO_QUE_HAY
SIN_PDF_EN_LA_CLINICA = "sin PDF en el archivo"  # glosadas_soportes.TIPOS_DE_LA_CLINICA
_OTRA_FECHA = re.compile(r"^\d+ días? (antes|después)$")
_MARCA = re.compile(r"(\d{8}_\d{6})(?:_(\d+))?\.xlsx$")
SIN_CALIFICAR = "sin calificar: falta cargar el texto oficial del Anexo Técnico 5 (GC-07)"
LARGO_MAXIMO = 1000  # lo más largo que se copia de una celda de texto

# Dónde va cada matriz (las carpetas de GC-01).
MATRICES = {
    "maestra": ("04_BASE_MAESTRA_FACTURAS", "MATRIZ_MAESTRA_FACTURAS"),
    "soportes": ("05_AUDITORIA_CLINICA", "AUDITORIA_SERVICIOS_Y_SOPORTES"),
    "economica": ("06_AUDITORIA_ECONOMICA", "AUDITORIA_ECONOMICA"),
    "pruebas": ("07_AUDITORIA_JURIDICA", "MATRIZ_DEMANDA_Y_PRUEBAS"),
    "hallazgos": ("09_HALLAZGOS_E_INCONSISTENCIAS", "MATRIZ_HALLAZGOS"),
    "evidencia": (POR_FACTURA, "EVIDENCIA_FACTURA_POR_FACTURA"),
    "subsanar": (POR_FACTURA, "SUBSANAR_FACTURA_POR_FACTURA"),
}

LO_QUE_NO_DICEN = [
    "Lo que no dicen (GC-06 y GC-07):",
    "- Que un PDF traiga un soporte no prueba que se entregó con la acreencia.",
    "- No dicen si el soporte es el que pide el Anexo Técnico 5 para ese servicio: el texto",
    "  oficial no está cargado, y la clase de cada página sale de sus palabras (preliminar).",
    "- La fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban.",
    "- Que algo no aparezca no prueba que no exista, ni que el servicio no se prestó.",
    "- No recomiendan aceptar, desistir ni renunciar a ningún valor: eso lo decide la apoderada.",
]


# ═══════════════════════════════════════════════════════════════════════
#  Los Excel de las herramientas
# ═══════════════════════════════════════════════════════════════════════


def candidatos(destino: Path, clave: str, nas: int | None) -> list[Path]:
    """Los Excel de esa fuente, del más viejo al más nuevo, por la fecha de su nombre."""
    carpeta, comienzo, *_ = FUENTES[clave]
    if "{n}" in comienzo:
        if nas is None:
            return []
        comienzo = comienzo.format(n=nas)
    salida = []
    for p in (destino / carpeta).glob(comienzo + "*.xlsx"):
        m = _MARCA.search(p.name)
        if m and p.name[: m.start()] == comienzo:
            salida.append(p)
    return sorted(salida, key=_orden)


def _orden(p: Path) -> tuple[str, int]:
    m = _MARCA.search(p.name)
    return (m.group(1), int(m.group(2) or 1)) if m else ("", 0)


def leer_hojas(ruta: Path, hojas: tuple[str, ...]) -> dict[str, list[dict]] | str:
    """Esas hojas del Excel (con las que siguen, «Nombre_2»…), como una lista de filas con sus
    títulos. Un texto, si el archivo no se deja leer."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(ruta, read_only=True, data_only=True)
    except Exception as e:  # un Excel dañado o a medio copiar: se dice y se toma otro
        return f"no se deja abrir ({type(e).__name__})"
    try:
        salida: dict[str, list[dict]] = {}
        for nombre in hojas:
            filas: list[dict] = []
            for ws in wb.worksheets:
                if ws.title != nombre and not re.fullmatch(re.escape(nombre) + r"_\d+", ws.title):
                    continue
                renglones = ws.iter_rows(values_only=True)
                titulos = next(renglones, None)
                if not titulos:
                    continue
                titulos = ["" if t is None else str(t) for t in titulos]
                for r in renglones:
                    if r and any(v is not None and v != "" for v in r):
                        filas.append(dict(zip(titulos, r)))
            salida[nombre] = filas
        return salida
    finally:
        wb.close()


def _huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def escoger(destino: Path, clave: str, nas: int | None, avance: rc.Avance) -> dict:
    """El Excel de esa fuente que se usa: el más nuevo que se deja leer; si la fuente puede
    quedar a medias, el que trae más filas (entre iguales, el más nuevo)."""
    _carpeta, _c, hojas, que_es, herramienta = FUENTES[clave]
    hay = candidatos(destino, clave, nas)
    elegido: dict = {
        "clave": clave,
        "que_es": que_es,
        "herramienta": herramienta,
        "ruta": None,
        "hojas": {h: [] for h in hojas},
        "filas": 0,
        "avisos": [],
    }
    for ruta in reversed(hay):
        avance.cada_tanto(f"leyendo {ruta.name}")
        datos = leer_hojas(ruta, hojas)
        if isinstance(datos, str):
            elegido["avisos"].append(f"{ruta.name}: {datos}")
            continue
        filas = sum(len(v) for v in datos.values())
        if elegido["ruta"] is None or filas > elegido["filas"]:
            elegido.update(ruta=ruta, hojas=datos, filas=filas)
        if clave not in A_MEDIAS:
            break
    if elegido["ruta"] is not None:
        st = elegido["ruta"].stat()
        elegido["fecha"] = dt.datetime.fromtimestamp(st.st_mtime).strftime("%d-%m-%Y %H:%M")
        elegido["sha256"] = _huella(elegido["ruta"])
        elegido["bytes"] = st.st_size
    return elegido


# ═══════════════════════════════════════════════════════════════════════
#  La factura, con lo de cada fuente
# ═══════════════════════════════════════════════════════════════════════


def clave_de(factura) -> str:
    """El número de la factura sin el prefijo, como lo usan todas las herramientas."""
    return re.sub(r"\D", "", "" if factura is None else str(factura))


def _por_factura(filas: list[dict]) -> dict[str, dict]:
    salida = {}
    for f in filas:
        n = clave_de(f.get("factura"))
        if n:
            salida.setdefault(n, f)
    return salida


def _entero(v) -> int | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return round(v)
    texto = re.sub(r"[^\d-]", "", str(v))
    return int(texto) if re.fullmatch(r"-?\d+", texto) else None


def _texto(v) -> str:
    if v is None:
        return ""
    texto = str(v)
    return texto if len(texto) <= LARGO_MAXIMO else texto[: LARGO_MAXIMO - 1] + "…"


def _letra(grupo: str) -> str:
    """La letra del grupo («A. con soportes de la atención» → «A»)."""
    m = re.match(r"^([A-F])\.", grupo or "")
    return m.group(1) if m else ""


def origenes_de_la_relacion(filas: list[dict]) -> list[int]:
    """Los orígenes que trae el cruce por factura, por sus columnas «origen N: …»."""
    numeros = set()
    for f in filas[:1]:
        for t in f:
            m = re.match(r"^origen (\d+): PDF con su número$", t)
            if m:
                numeros.add(int(m.group(1)))
    return sorted(numeros)


def armar_facturas(fuentes: dict[str, dict]) -> list[dict]:
    """Una por factura reclamada, en el orden del CSV de la acreencia, con lo de cada fuente."""
    relacion = fuentes["relacion"]["hojas"]["Facturas"]
    glosadas = _por_factura(fuentes["glosadas"]["hojas"].get("Todas", []))
    rad_hojas = fuentes["radicacion"]["hojas"]
    rad_81 = _por_factura(rad_hojas.get("Glosadas", []))
    rad_sin = _por_factura(rad_hojas.get("Sin_la_81", []))
    sellos = _por_factura(fuentes["sellos"]["hojas"].get("Todas", []))
    nas_hojas = fuentes["nas"]["hojas"]
    nas = {
        **_por_factura(nas_hojas.get("Sin_la_81_con_algo", [])),
        **_por_factura(nas_hojas.get("Glosadas", [])),
    }
    indice = _por_factura(fuentes["indice"]["hojas"].get("Facturas", []))
    hay_radicacion = fuentes["radicacion"]["ruta"] is not None
    hay_glosadas = fuentes["glosadas"]["ruta"] is not None
    orden = sorted(relacion, key=lambda r: _entero(r.get("renglón del CSV")) or 0)
    salida = []
    vistas: set[str] = set()
    for k, r in enumerate(orden, 1):
        n = clave_de(r.get("factura"))
        if not n or n in vistas:
            continue
        vistas.add(n)
        codigos = _texto(r.get("recurso: códigos de glosa"))
        if hay_radicacion:
            con_81 = n in rad_81
        elif hay_glosadas:
            con_81 = n in glosadas
        else:
            con_81 = "8.1" in codigos
        rad = rad_81.get(n) or rad_sin.get(n) or {}
        g = glosadas.get(n) or {}
        en_juego = _entero(rad.get("en juego"))
        if en_juego is None:
            en_juego = _entero(g.get("en juego"))
        salida.append(
            {
                "id": f"F-{len(salida) + 1:04d}",
                "renglon": k,
                "clave": n,
                "factura": _texto(r.get("factura")),
                "fecha": _texto(r.get("fecha de la factura")),
                "valor": _entero(r.get("valor de la factura")),
                "reclamado": _entero(r.get("valor reclamado")),
                "pagos_acreencia": _entero(r.get("acreencia: pagos y retenciones")),
                "saldo_acreencia": _entero(r.get("acreencia: saldo (título − pagos)")),
                "pagos_recurso": _entero(r.get("recurso: pagos y retenciones")),
                "glosas": _entero(r.get("recurso: glosas")),
                "aceptado": _entero(r.get("recurso: aceptado")),
                "codigos": codigos,
                "dijo": _texto(r.get("recurso: lo que dijo Comparta")),
                "en_juego": en_juego,
                "con_81": con_81,
                "pdf": {
                    o: _entero(r.get(f"origen {o}: PDF con su número")) or 0
                    for o in origenes_de_la_relacion([r])
                },
                "donde_pdf": {
                    o: _texto(r.get(f"origen {o}: dónde está (el primero)"))
                    for o in origenes_de_la_relacion([r])
                },
                "g": g,
                "rad": rad,
                "sello": sellos.get(n) or {},
                "nas": nas.get(n) or {},
                "indice": indice.get(n) or {},
            }
        )
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Lo que se mira de cada factura
# ═══════════════════════════════════════════════════════════════════════


def grupo(x: dict) -> str:
    """El grupo de la glosada por el PDF de la acreencia, sin el NAS: el del informe. Lo dan
    el cruce de radicación y el índice de las carpetas; si no están, GLOSADAS_SOPORTES."""
    return (
        _texto(x["rad"].get("grupo (sin este origen)"))
        or _texto(x["indice"].get("grupo en GLOSADAS_SOPORTES (sin el NAS)"))
        or _texto(x["g"].get("grupo"))
    )


def estado_rad(x: dict) -> str:
    return _texto(x["rad"].get("lo que dicen las hojas de radicación"))


def frente_al_escaner(x: dict) -> str:
    return _texto(x["rad"].get("ESCANER frente a la radicación"))


def tipo_clinica(x: dict) -> str:
    return _texto(x["g"].get("tipo del PDF de la Clínica"))


def lo_del_nas(x: dict) -> str:
    return _texto(x["nas"].get("lo que hay en este origen"))


def tiene_pdf(x: dict) -> bool:
    return (
        any(v for v in x["pdf"].values())
        or x["g"].get("¿PDF en el archivo de la Clínica?") == "sí"
        or lo_del_nas(x).startswith("su PDF")
    )


def lo_que_falta(x: dict) -> str:
    """De la lista de pruebas de la glosada, lo que no hay en ninguna fuente (sin juzgar)."""
    faltas = []
    if not tiene_pdf(x):
        faltas.append("el PDF de la factura")
    if estado_rad(x) != RADICADA:
        faltas.append("la radicación con el NIT de la Clínica en las hojas de Comparta")
    if _letra(grupo(x)) != "A":
        faltas.append("los soportes de la atención en el PDF de la acreencia")
        if tipo_clinica(x) != CON_SOPORTES and not lo_del_nas(x).startswith("su PDF, con soportes"):
            faltas.append("los soportes de la atención en todos los orígenes")
    return " · ".join(faltas) if faltas else "nada de esta lista"


def _plata(n: int | None) -> str:
    n = n or 0
    return ("-$" if n < 0 else "$") + rc._miles(abs(n))


def _suma(xs: list[dict], campo: str) -> int:
    return sum(x[campo] or 0 for x in xs)


# ═══════════════════════════════════════════════════════════════════════
#  Las cinco matrices
# ═══════════════════════════════════════════════════════════════════════


def _etiqueta(o: int, etiquetas: dict[int, str]) -> str:
    e = etiquetas.get(o, "")
    nombres = {
        ce.ACREENCIA: "la acreencia",
        ce.RECURSO: "el recurso",
        ce.NAS: "el NAS de Comparta",
    }
    return f"{nombres[e]} (origen {o})" if e in nombres else f"origen {o}"


def matriz_maestra(facturas: list[dict], etiquetas: dict[int, str]) -> tuple[list, list]:
    origenes = sorted({o for x in facturas for o in x["pdf"]})
    titulos = [
        "ID",
        "factura",
        "fecha de la factura",
        "valor de la factura",
        "valor reclamado",
        "en juego",
        "glosa 8.1",
        "códigos de glosa (recurso)",
        "lo que dijo Comparta en el recurso",
        "grupo por el PDF de la acreencia",
        *(f"PDF con su número en {_etiqueta(o, etiquetas)}" for o in origenes),
        "PDF en el archivo de la Clínica (tipo)",
        "radicación según las hojas de Comparta",
        "fecha de radicación de Comparta (la primera)",
        "consecutivo de radicación",
        "fecha de recepción de Comparta (la primera)",
        "fecha de la hoja ESCANER (Clínica)",
        "ESCANER frente a la radicación",
        "sello de recibido",
        "fecha del sello",
        "¿el sello coincide con el ESCANER?",
        "lo que hay en el NAS",
        "carpeta de evidencia",
    ]
    filas = []
    for x in facturas:
        filas.append(
            [
                x["id"],
                x["factura"],
                x["fecha"],
                x["valor"],
                x["reclamado"],
                x["en_juego"],
                "sí" if x["con_81"] else "no",
                x["codigos"],
                x["dijo"],
                grupo(x),
                *(x["pdf"].get(o, 0) for o in origenes),
                tipo_clinica(x),
                estado_rad(x),
                _texto(x["rad"].get("radicación de Comparta (la primera)")),
                _texto(x["rad"].get("consecutivo de radicación")),
                _texto(x["rad"].get("recepción de Comparta (la primera)")),
                _texto(x["rad"].get("fecha de la hoja ESCANER (Clínica)")),
                frente_al_escaner(x),
                _texto(x["sello"].get("sello")),
                _texto(x["sello"].get("fecha del sello")),
                _texto(x["sello"].get("¿el sello coincide con el ESCANER?")),
                lo_del_nas(x),
                _texto(x["indice"].get("carpeta")),
            ]
        )
    return titulos, filas


def matriz_de_soportes(glosadas: list[dict]) -> tuple[list, list]:
    trae = (
        "trae factura",
        "trae detalle de cargos",
        "trae registros clínicos",
        "trae autorización",
        "trae orden o fórmula",
        "trae resultados de apoyo diagnóstico",
    )
    titulos = [
        "ID",
        "factura",
        "grupo por el PDF de la acreencia",
        "en juego",
        "lo que dijo Comparta en el recurso",
        "PDF de la acreencia: qué trae y en qué página (preliminar)",
        "páginas del PDF",
        "páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)",
        "dónde está el PDF",
        *(f"carpeta de evidencia: {t}" for t in trae),
        "archivo de la Clínica: tipo del PDF",
        "archivo de la Clínica: qué trae (preliminar)",
        "NAS: lo que hay",
        "NAS: qué trae su PDF (preliminar)",
        "lo que pide el Anexo Técnico 5 para el servicio",
        "revisión a mano (la llena el auditor)",
        "carpeta de evidencia",
    ]
    filas = []
    for x in glosadas:
        g = x["g"]
        filas.append(
            [
                x["id"],
                x["factura"],
                grupo(x),
                x["en_juego"],
                x["dijo"],
                _texto(g.get("qué trae y en qué página del PDF (preliminar)")),
                _entero(g.get("páginas del PDF")),
                _entero(
                    g.get(
                        "páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)"
                    )
                ),
                _texto(g.get("dónde está el PDF")),
                *(_texto(x["indice"].get(t)) for t in trae),
                tipo_clinica(x),
                _texto(g.get("qué trae el PDF de la Clínica (preliminar)")),
                lo_del_nas(x),
                _texto(x["nas"].get("qué trae su PDF (preliminar)")),
                SIN_CALIFICAR,
                "",
                _texto(x["indice"].get("carpeta")),
            ]
        )
    return titulos, filas


def _que_revisar(x: dict) -> str:
    """Lo que no cuadra en la plata de una factura, dicho sin juzgar."""
    notas = []
    if x["reclamado"] is not None and x["en_juego"] is not None and x["reclamado"] > x["en_juego"]:
        notas.append("se reclamó más que el saldo que registra Comparta")
    if x["glosas"] is not None and x["reclamado"] is not None and x["glosas"] != x["reclamado"]:
        notas.append("lo glosado no es lo reclamado")
    if (
        x["pagos_acreencia"] is not None
        and x["pagos_recurso"] is not None
        and x["pagos_acreencia"] != x["pagos_recurso"]
    ):
        notas.append("los pagos de las dos sábanas no son iguales")
    if x["aceptado"]:
        notas.append("aceptada en el recurso")
    return " · ".join(notas)


def _resta(a: int | None, b: int | None) -> int | None:
    return None if a is None or b is None else a - b


def matriz_economica(facturas: list[dict]) -> dict[str, tuple[list, list]]:
    glosadas = [x for x in facturas if x["con_81"]]
    sin_81 = [x for x in facturas if not x["con_81"]]
    campos = (
        ("valor", "valor de la factura"),
        ("reclamado", "valor reclamado"),
        ("pagos_acreencia", "pagos y retenciones (sábana de la acreencia)"),
        ("glosas", "glosado (sábana del recurso)"),
        ("aceptado", "aceptado (sábana del recurso)"),
        ("en_juego", "en juego"),
    )
    cuadro = []
    for nombre, xs in (("con la glosa 8.1", glosadas), ("sin la 8.1", sin_81), ("total", facturas)):
        cuadro.append([nombre, len(xs), *(_suma(xs, c) for c, _t in campos)])
    por_grupo = []
    for letra in "ABCDEF":
        xs = [x for x in glosadas if _letra(grupo(x)) == letra]
        if not xs:
            continue
        radicadas = [x for x in xs if estado_rad(x) == RADICADA]
        por_grupo.append(
            [
                grupo(xs[0]),
                len(xs),
                _suma(xs, "reclamado"),
                _suma(xs, "en_juego"),
                len(radicadas),
                _suma(radicadas, "en_juego"),
                len(xs) - len(radicadas),
                _suma(xs, "en_juego") - _suma(radicadas, "en_juego"),
            ]
        )
    sin_grupo = [x for x in glosadas if not _letra(grupo(x))]
    if sin_grupo:
        por_grupo.append(
            ["sin grupo en GLOSADAS_SOPORTES", len(sin_grupo), _suma(sin_grupo, "reclamado"),
             _suma(sin_grupo, "en_juego"), "", "", "", ""]
        )  # fmt: skip
    t_factura = [
        "ID",
        "factura",
        "fecha de la factura",
        "glosa 8.1",
        "valor de la factura",
        "valor reclamado",
        "pagos y retenciones (sábana de la acreencia)",
        "saldo (título − pagos, sábana de la acreencia)",
        "pagos y retenciones (sábana del recurso)",
        "glosado (sábana del recurso)",
        "aceptado (sábana del recurso)",
        "en juego",
        "reclamado menos en juego",
        "glosado menos reclamado",
        "pagos: acreencia menos recurso",
        "qué revisar",
    ]

    def fila(x: dict) -> list:
        return [
            x["id"],
            x["factura"],
            x["fecha"],
            "sí" if x["con_81"] else "no",
            x["valor"],
            x["reclamado"],
            x["pagos_acreencia"],
            x["saldo_acreencia"],
            x["pagos_recurso"],
            x["glosas"],
            x["aceptado"],
            x["en_juego"],
            _resta(x["reclamado"], x["en_juego"]),
            _resta(x["glosas"], x["reclamado"]),
            _resta(x["pagos_acreencia"], x["pagos_recurso"]),
            _que_revisar(x),
        ]

    distintas = [x for x in facturas if _resta(x["glosas"], x["reclamado"])]
    distintas.sort(key=lambda x: -abs(_resta(x["glosas"], x["reclamado"]) or 0))
    return {
        "Cuadro": (["parte", "facturas", *(t for _c, t in campos)], cuadro),
        "Glosadas_por_grupo": (
            [
                "grupo por el PDF de la acreencia",
                "glosadas",
                "reclamado",
                "en juego",
                "radicadas por Comparta",
                "en juego de las radicadas",
                "sin radicación con el NIT de la Clínica",
                "en juego sin radicación",
            ],
            por_grupo,
        ),
        "Por_factura": (t_factura, [fila(x) for x in facturas]),
        "Glosado_y_reclamado": (t_factura, [fila(x) for x in distintas]),
        "Sin_la_81": (t_factura, [fila(x) for x in sin_81]),
    }


def matriz_de_pruebas(glosadas: list[dict]) -> tuple[list, list]:
    titulos = [
        "ID",
        "factura",
        "grupo por el PDF de la acreencia",
        "en juego",
        "lo que dijo Comparta en el recurso",
        "1. la factura: ¿su PDF está en la descarga de la acreencia?",
        "1. la factura: dónde está su PDF",
        "2. la radicación: lo que dicen las hojas de Comparta",
        "2. la radicación: fecha (Comparta)",
        "2. la radicación: consecutivo",
        "2. la radicación: dónde consta (hasta 3)",
        "2. la radicación: sello de recibido",
        "2. la radicación: fecha del sello",
        "2. la radicación: registro de la Clínica (ESCANER)",
        "2. la radicación: el ESCANER frente a Comparta",
        "3. los soportes en la acreencia: lo que trae su PDF (preliminar)",
        "4. lo que existe hoy (no prueba el envío): archivo de la Clínica",
        "4. lo que existe hoy (no prueba el envío): NAS de Comparta",
        "lo que falta",
        "carpeta de evidencia",
    ]
    filas = []
    for x in glosadas:
        g = x["g"]
        donde = _texto(g.get("dónde está el PDF")) or next(
            (d for d in x["donde_pdf"].values() if d), ""
        )
        filas.append(
            [
                x["id"],
                x["factura"],
                grupo(x),
                x["en_juego"],
                x["dijo"],
                _texto(g.get("¿el PDF está en la descarga de la acreencia?")),
                donde,
                estado_rad(x),
                _texto(x["rad"].get("radicación de Comparta (la primera)")),
                _texto(x["rad"].get("consecutivo de radicación")),
                _texto(x["rad"].get("dónde (hasta 3)")),
                _texto(x["sello"].get("sello")),
                _texto(x["sello"].get("fecha del sello")),
                _texto(x["rad"].get("fecha de la hoja ESCANER (Clínica)")),
                frente_al_escaner(x),
                _texto(g.get("qué trae y en qué página del PDF (preliminar)")),
                tipo_clinica(x),
                lo_del_nas(x),
                lo_que_falta(x),
                _texto(x["indice"].get("carpeta")),
            ]
        )
    return titulos, filas


# Los hallazgos: (id, lo que se encontró, en qué facturas, la regla, el dato que se muestra,
# la plata que se suma, lo que no dice, qué hacer). Se sacan de los datos, sin juzgar.
def hallazgos(facturas: list[dict]) -> list[dict]:
    glosadas = [x for x in facturas if x["con_81"]]
    sin_81 = [x for x in facturas if not x["con_81"]]

    def h(id_, que, base, regla, dato, plata, no_dice, hacer, fuente):
        xs = [x for x in base if regla(x)]
        return {
            "id": id_,
            "que": que,
            "en": "glosadas (8.1)" if base is glosadas else (
                "reclamadas sin la 8.1" if base is sin_81 else "todas las reclamadas"
            ),
            "facturas": xs,
            "dato": dato,
            "plata": plata,
            "suma": sum(plata(x) or 0 for x in xs),
            "no_dice": no_dice,
            "hacer": hacer,
            "fuente": fuente,
        }  # fmt: skip

    en_juego = lambda x: x["en_juego"]  # noqa: E731
    return [
        h("H01", "El PDF de la acreencia trae soportes de la atención (grupo A).", glosadas,
          lambda x: _letra(grupo(x)) == "A",
          lambda x: _texto(x["g"].get("qué trae y en qué página del PDF (preliminar)")), en_juego,
          "No dice si el soporte es el que pide el Anexo Técnico 5 para el servicio.",
          "Revisar a mano cada carpeta con el texto oficial del Anexo Técnico 5.", "glosadas"),
        h("H02", "Comparta escribió en el recurso que no se aportó nada, y el PDF de la acreencia"
          " trae algo (grupos A y B).", glosadas,
          lambda x: x["dijo"] == NADA_DIJO and _letra(grupo(x)) in ("A", "B"),
          grupo, en_juego,
          "No prueba que Comparta haya recibido ese PDF con la acreencia.",
          "Mostrarle a la apoderada las páginas de su carpeta.", "relacion, glosadas"),
        h("H03", "Las hojas de radicación de Comparta las registran como radicadas, con el NIT de"
          " la Clínica.", glosadas, lambda x: estado_rad(x) == RADICADA,
          lambda x: _texto(x["rad"].get("radicación de Comparta (la primera)")), en_juego,
          "No dice qué soportes iban con la factura.",
          "Revisar a mano una muestra de las hojas, en el Excel del cruce de radicación.",
          "radicacion"),
        h("H04", "La fecha de radicación de Comparta es la misma del registro de la Clínica"
          " (hoja ESCANER).", glosadas, lambda x: frente_al_escaner(x) == LA_MISMA,
          lambda x: _texto(x["rad"].get("radicación de Comparta (la primera)")), en_juego,
          "Son dos registros que coinciden; ninguno dice qué soportes iban.",
          "Nada: es un dato a favor de la fecha.", "radicacion"),
        h("H05", "La fecha de radicación de Comparta no es la del registro de la Clínica.",
          glosadas, lambda x: bool(_OTRA_FECHA.match(frente_al_escaner(x))),
          frente_al_escaner, en_juego,
          "No dice cuál de los dos registros está bien.",
          "Revisar con la Clínica su registro, factura por factura.", "radicacion"),
        h("H06", "No aparecen radicadas con el NIT de la Clínica, y el registro de la Clínica"
          " tampoco trae su fecha.", glosadas,
          lambda x: estado_rad(x) != RADICADA and frente_al_escaner(x) in (SIN_FECHA_ESC, NO_ESTA),
          estado_rad, en_juego,
          "No prueba que no se radicaron: puede faltar una hoja o un archivo.",
          "Preguntar a la Clínica cómo se presentaron esas facturas.", "radicacion"),
        h("H07", "Solo salen en renglones sin NIT de las hojas de Comparta: por revisar.",
          glosadas, lambda x: estado_rad(x) == SOLO_SIN_NIT,
          lambda x: _texto(x["rad"].get("dónde (hasta 3)")), en_juego,
          "El renglón puede ser de otra IPS con el mismo número.",
          "Revisar cada renglón a mano antes de usarlo.", "radicacion"),
        h("H08", "Solo salen con el NIT de otra IPS que tiene una factura con el mismo número.",
          glosadas, lambda x: estado_rad(x) == SOLO_OTRA_IPS,
          lambda x: _texto(x["rad"].get("renglones con el NIT de otra IPS")), en_juego,
          "Esos renglones no son de la Clínica: no prueban su radicación.",
          "No usarlos como prueba de la radicación de la Clínica.", "radicacion"),
        h("H09", "El PDF trae un sello o un posible sello de recibido.", glosadas,
          lambda x: _texto(x["sello"].get("sello")) in SELLOS,
          lambda x: _texto(x["sello"].get("fecha del sello")), en_juego,
          "Sale del texto de la página: el OCR no siempre lee un sello, y falta verlo en la"
          " imagen.", "Mirar la página del sello en la carpeta.", "sellos"),
        h("H10", "La fecha del sello no es la del registro de la Clínica.", glosadas,
          lambda x: _texto(x["sello"].get("¿el sello coincide con el ESCANER?")).startswith("no:"),
          lambda x: _texto(x["sello"].get("¿el sello coincide con el ESCANER?")), en_juego,
          "La fecha que lee el detector puede ser otra fecha impresa en la página.",
          "Mirar el sello en la imagen.", "sellos"),
        h("H11", "Soportes de la atención solo en el archivo de facturación de la Clínica, no en"
          " el PDF de la acreencia.", glosadas,
          lambda x: _letra(grupo(x)) in ("B", "C", "D") and tipo_clinica(x) == CON_SOPORTES,
          grupo, en_juego,
          "El archivo es de la Clínica de hoy: no prueba lo enviado con la acreencia.",
          "Revisarlos a mano; si se pueden presentar ahora lo decide la apoderada.", "glosadas"),
        h("H12", "El NAS de Comparta trae su PDF.", glosadas,
          lambda x: lo_del_nas(x).startswith("su PDF"),
          lambda x: f"{lo_del_nas(x)} · {_texto(x['nas'].get('¿nuevo o copia?'))}", en_juego,
          "Que Comparta lo tenga no dice cuándo ni con qué trámite le llegó.",
          "Abrirlo en la carpeta de evidencia.", "nas"),
        h("H13", "Se reclamó más que el saldo que registra Comparta en la sábana del recurso.",
          facturas, lambda x: (_resta(x["reclamado"], x["en_juego"]) or 0) > 0,
          lambda x: _plata(_resta(x["reclamado"], x["en_juego"])),
          lambda x: _resta(x["reclamado"], x["en_juego"]),
          "No dice cuál saldo está bien: se cruza con la cartera de la Clínica.",
          "Revisar los pagos de esas facturas.", "relacion, radicacion"),
        h("H14", "Lo glosado no es lo reclamado (sábana del recurso).", facturas,
          lambda x: bool(_resta(x["glosas"], x["reclamado"])),
          lambda x: _plata(_resta(x["glosas"], x["reclamado"])),
          lambda x: _resta(x["glosas"], x["reclamado"]),
          "La plata es lo glosado menos lo reclamado, sumado: puede compensarse entre facturas.",
          "Pedir la explicación de la diferencia.", "relacion"),
        h("H15", "Los pagos de las dos sábanas (acreencia y recurso) no son iguales.", facturas,
          lambda x: bool(_resta(x["pagos_acreencia"], x["pagos_recurso"])),
          lambda x: _plata(_resta(x["pagos_acreencia"], x["pagos_recurso"])),
          lambda x: _resta(x["pagos_acreencia"], x["pagos_recurso"]),
          "No dice cuál de las dos sábanas está bien.", "Revisar los comprobantes de pago.",
          "relacion"),
        h("H16", "Aceptadas en el recurso.", facturas, lambda x: bool(x["aceptado"]),
          lambda x: _plata(x["aceptado"]), lambda x: x["aceptado"],
          "Lo aceptado es lo que reconoció Comparta; si ya se pagó no consta aquí.",
          "Nada.", "relacion"),
        h("H17", "Sin la 8.1 y sin radicación con el NIT de la Clínica en las hojas de Comparta.",
          sin_81, lambda x: bool(x["rad"]) and estado_rad(x) != RADICADA, estado_rad,
          lambda x: x["reclamado"],
          "No prueba que no se radicaron.", "Revisar a mano en el Excel del cruce de radicación.",
          "radicacion"),
    ]  # fmt: skip


# ═══════════════════════════════════════════════════════════════════════
#  El Excel de cada matriz
# ═══════════════════════════════════════════════════════════════════════

# Las columnas de plata se muestran con separador de miles.
_DE_PLATA = re.compile(
    r"(valor|reclamado|en juego|pagos|saldo|glosado|aceptado|menos|plata)", re.IGNORECASE
)


def escribir_matriz(ruta: Path, leame: list[str], hojas: dict[str, tuple[list, list]]) -> Path:
    """Un Excel con la hoja Léame y una hoja por tabla: títulos en negrita, filtro y la
    primera fila fija. Nunca sobrescribe."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    destino = rc._sin_pisar(ruta)
    wb = Workbook()
    ws = wb.active
    ws.title = "Léame"
    for linea in leame:
        ws.append(rc._para_excel([linea]))
    ws.column_dimensions["A"].width = 120
    if ws.max_row >= 1:
        ws["A1"].font = Font(bold=True, size=12)
    gris = PatternFill("solid", fgColor="D9D9D9")
    for nombre, (titulos, filas) in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(list(titulos))
        for f in filas:
            ws.append(rc._para_excel(f))
        for i, t in enumerate(titulos, 1):
            c = ws.cell(row=1, column=i)
            c.font = Font(bold=True)
            c.fill = gris
            c.alignment = Alignment(wrap_text=True, vertical="top")
            largo = max([len(str(t))] + [len(str(f[i - 1])) for f in filas[:200] if f[i - 1]])
            ws.column_dimensions[get_column_letter(i)].width = max(9, min(55, largo + 2))
            if _DE_PLATA.search(str(t)):
                for fila in ws.iter_rows(min_row=2, min_col=i, max_col=i):
                    for celda in fila:
                        if isinstance(celda.value, int):
                            celda.number_format = "#,##0"
        ws.freeze_panes = "C2" if len(titulos) > 2 and titulos[0] == "ID" else "A2"
        if filas:
            ws.auto_filter.ref = ws.dimensions
    wb.save(destino)
    return destino


def fuentes_como_tabla(fuentes: dict[str, dict]) -> tuple[list, list]:
    titulos = [
        "fuente",
        "qué es",
        "archivo",
        "filas que se tomaron",
        "fecha del archivo",
        "huella SHA-256",
        "la herramienta que lo hace",
        "avisos",
    ]
    filas = []
    for clave, f in fuentes.items():
        filas.append(
            [
                clave,
                f["que_es"],
                f["ruta"].name if f["ruta"] else "NO ESTÁ",
                f["filas"],
                f.get("fecha", ""),
                f.get("sha256", ""),
                f["herramienta"],
                " · ".join(f["avisos"]),
            ]
        )
    return titulos, filas


def _leame(titulo: str, que_es: list[str], columnas: list[str], fuentes: dict[str, dict]) -> list:
    L = [titulo, f"Hecho el {dt.datetime.now():%d-%m-%Y %H:%M} (versión {VERSION}).", ""]
    L += que_es + [""]
    L += ["De dónde sale cada columna:"] + [f"- {c}" for c in columnas] + [""]
    L.append("Las fuentes (el archivo, su fecha y su huella están en la hoja Fuentes):")
    for clave, f in fuentes.items():
        nombre = f["ruta"].name if f["ruta"] else f"NO ESTÁ: se saca con {f['herramienta']}"
        L.append(f"- {clave}: {nombre}")
    L += [""] + LO_QUE_NO_DICEN
    L += [
        "",
        "El ID (F-0001…) sirve para compartir una matriz sin el número de la factura (GC-03): se",
        "borra la columna «factura», y la equivalencia queda en MATRIZ_MAESTRA_FACTURAS. Las",
        "matrices no copian frases de las páginas, que pueden traer el nombre de un paciente.",
    ]
    return L


# ═══════════════════════════════════════════════════════════════════════
#  El Excel de factura por factura, con el formato del de SIIFA (17-12)
# ═══════════════════════════════════════════════════════════════════════

AZUL = "1F4E78"
AZUL_CLARO = "D9E2F3"
PESOS = '"$"#,##0'
MILES = "#,##0"
HOJAS_DE_GRUPO = {letra: hoja.upper() for letra, _n, hoja, _q in gs.GRUPOS}
QUE_DICE_EL_GRUPO = {
    "A": "El PDF de la factura en la descarga de la acreencia trae soportes de la atención"
    " (historia clínica, epicrisis, resultados…). Falta revisar a mano que sean los que pide"
    " el Anexo Técnico 5 para el servicio.",
    "B": "El PDF trae solo papeles administrativos (autorización, orden, afiliación…). Tiene"
    " páginas por mirar a mano: pueden ser hojas clínicas que la lectura no reconoció.",
    "C": "El PDF trae solo la factura.",
    "D": "No hay PDF con su número en la descarga de la acreencia.",
    "E": "Hay PDF, pero no trae nada que se reconozca: se mira a mano.",
    "F": "Hay PDF, todavía sin leer.",
}
QUE_DICE_LA_RADICACION = {
    rd.RADICADA: "Las hojas de radicación de Comparta (en su NAS) la traen con el NIT de la"
    " Clínica, con su fecha y su consecutivo. Dice cuándo la recibió Comparta, no qué soportes"
    " iban.",
    rd.SOLO_RECIBIDA: "Las hojas la traen con el NIT de la Clínica, pero solo con la fecha de"
    " recepción.",
    rd.SOLO_CORTE: "Solo la trae una hoja con la fecha de corte de un informe (el día 1 del mes),"
    " que no es la de la radicación.",
    rd.SIN_FECHA: "Está en una hoja de radicación con el NIT de la Clínica, pero sin fecha"
    " legible.",
    rd.SOLO_SIN_NIT: "Solo sale en renglones sin NIT: puede ser de otra IPS con el mismo número."
    " Se revisa a mano.",
    rd.SOLO_OTRA_IPS: "Solo sale con el NIT de otra IPS que tiene una factura con el mismo número:"
    " no es de la Clínica.",
    rd.NO_APARECE: "No sale en ninguna hoja de radicación. No prueba que no se radicó: puede estar"
    " en una hoja sin títulos o en un archivo que no se bajó.",
}


def lo_que_se_evidencio(x: dict) -> str:
    """Lo que se encontró de una glosada, en palabras y un renglón por cosa."""
    g = x["g"]
    L = []
    trae = _texto(g.get("qué trae y en qué página del PDF (preliminar)"))
    en_la_acreencia = _texto(g.get("¿el PDF está en la descarga de la acreencia?"))
    if en_la_acreencia == "sí":
        L.append(f"PDF de la acreencia: {trae or 'sin páginas que se reconozcan'}.")
    elif trae:
        L.append(f"Su PDF no está en la descarga de la acreencia, sino en otro origen: {trae}.")
    elif g:
        L.append("Sin PDF con su número en la descarga de la acreencia.")
    por_mirar = _entero(
        g.get("páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)")
    )
    if por_mirar:
        L.append(f"Páginas por mirar a mano: {por_mirar}.")
    estado = estado_rad(x)
    rad = x["rad"]
    if estado == RADICADA:
        texto = f"Comparta la radicó el {_texto(rad.get('radicación de Comparta (la primera)'))}"
        consecutivo = _texto(rad.get("consecutivo de radicación"))
        recepcion = _texto(rad.get("recepción de Comparta (la primera)"))
        if consecutivo:
            texto += f" (consecutivo {consecutivo})"
        if recepcion:
            texto += f"; la recibió el {recepcion}"
        L.append(texto + ".")
    elif estado:
        L.append(f"Hojas de radicación de Comparta: {estado}.")
    del_escaner = _texto(rad.get("fecha de la hoja ESCANER (Clínica)"))
    frente = frente_al_escaner(x)
    if del_escaner:
        L.append(
            f"Registro de la Clínica (ESCANER): {del_escaner}" + (f", {frente}." if frente else ".")
        )
    elif frente:
        L.append(f"Registro de la Clínica (ESCANER): {frente}.")
    sello = _texto(x["sello"].get("sello"))
    if sello in SELLOS:
        nombre = "Sello de Comparta" if sello == ss.SELLO else "Posible sello de recibido"
        fecha = _texto(x["sello"].get("fecha del sello"))
        texto = f"{nombre}{f' del {fecha}' if fecha else ', sin fecha legible'}"
        coincide = _texto(x["sello"].get("¿el sello coincide con el ESCANER?"))
        if coincide:
            texto += f" (¿coincide con el ESCANER?: {coincide})"
        L.append(texto + ".")
    tipo = tipo_clinica(x)
    if tipo and tipo != SIN_PDF_EN_LA_CLINICA:
        L.append(f"Archivo de facturación de la Clínica (de hoy, no prueba el envío): {tipo}.")
    nas = lo_del_nas(x)
    if nas and nas != NADA_EN_EL_NAS:
        L.append(f"NAS de Comparta: {nas}.")
    return "\n".join(L)


def _radicacion_corta(x: dict) -> str:
    estado = estado_rad(x)
    fecha = _texto(x["rad"].get("radicación de Comparta (la primera)"))
    return f"{estado}: {fecha}" if estado == RADICADA and fecha else estado


def _escaner_corto(x: dict) -> str:
    fecha = _texto(x["rad"].get("fecha de la hoja ESCANER (Clínica)"))
    frente = frente_al_escaner(x)
    return f"{fecha} ({frente})" if fecha and frente else (fecha or frente)


TITULOS_EVIDENCIA = [
    "N.º",
    "Factura",
    "Fecha de la factura",
    "En juego",
    "Lo que dijo Comparta en el recurso",
    "Radicación según las hojas de Comparta",
    "Registro de la Clínica (ESCANER)",
    "Lo que se evidenció",
    "Lo que falta",
    "Carpeta de evidencia",
    "ID interno",
]
ANCHOS_EVIDENCIA = [6, 14, 12, 15, 26, 24, 20, 90, 34, 40, 10]


def _fila_de_evidencia(k: int, x: dict, con_grupo: bool) -> list:
    fila = [
        k,
        x["factura"],
        x["fecha"],
        x["en_juego"],
        x["dijo"],
        _radicacion_corta(x),
        _escaner_corto(x),
        lo_que_se_evidencio(x),
        lo_que_falta(x),
        _texto(x["indice"].get("carpeta")),
        x["id"],
    ]
    if con_grupo:
        fila.insert(2, grupo(x))
    return fila


def _alto(textos_y_anchos: list[tuple[str, float]]) -> float:
    """El alto de un renglón para que se lea todo el texto (Excel no lo calcula solo)."""
    lineas = 1
    for texto, ancho in textos_y_anchos:
        n = sum(
            max(1, -(-len(parte) // max(1, int(ancho * 1.1)))) for parte in str(texto).split("\n")
        )
        lineas = max(lineas, n)
    return min(409, 15 * lineas)


def excel_factura_por_factura(ruta: Path, facturas: list[dict], fuentes: dict[str, dict]) -> Path:
    """El Excel de lo que se evidenció de cada glosada, con el formato del de SIIFA: la hoja
    RESUMEN con los totales y lo que quiere decir cada uno, una hoja por grupo y TODAS."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    fina = Side(style="thin")
    borde = Border(left=fina, right=fina, top=fina, bottom=fina)
    azul = PatternFill("solid", fgColor=AZUL)
    claro = PatternFill("solid", fgColor=AZUL_CLARO)

    def encabezado(ws, fila: int, titulos: list[str]) -> None:
        for i, t in enumerate(titulos, 1):
            c = ws.cell(row=fila, column=i, value=t)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = azul
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = borde

    def celda(ws, fila: int, col: int, valor, formato: str | None = None, negrita=False):
        c = ws.cell(row=fila, column=col, value=valor)
        c.alignment = Alignment(vertical="top", wrap_text=True)
        c.border = borde
        if negrita:
            c.font = Font(bold=True)
        if formato:
            c.number_format = formato
        return c

    def titulo(ws, fila: int, texto: str, columnas: int, alto: float | None = None) -> None:
        c = ws.cell(row=fila, column=1, value=texto)
        c.font = Font(bold=True, size=12, color=AZUL)
        c.alignment = Alignment(vertical="top", wrap_text=True)
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=columnas)
        if alto:
            ws.row_dimensions[fila].height = alto

    def bloque(ws, fila: int, texto: str, titulos: list[str], filas: list[list], formatos: list):
        """Un cuadro del RESUMEN: título, encabezado, filas y el total con sus fórmulas."""
        titulo(ws, fila, texto, max(4, len(titulos)), _alto([(texto, 110)]))
        fila += 1
        encabezado(ws, fila, titulos)
        fila += 1
        primera = fila
        for valores in filas:
            for col, (v, fmt) in enumerate(zip(valores, formatos), 1):
                celda(ws, fila, col, v, fmt, negrita=(col == 1))
            ws.row_dimensions[fila].height = _alto([(str(valores[0]), 34), (str(valores[1]), 68)])
            fila += 1
        if filas:
            for col, fmt in enumerate(formatos, 1):
                if col == 1:
                    v = "Total"
                elif fmt:
                    letra = get_column_letter(col)
                    v = f"=SUM({letra}{primera}:{letra}{fila - 1})"
                else:
                    v = None
                c = celda(ws, fila, col, v, fmt, negrita=True)
                c.fill = claro
            fila += 1
        return fila + 1

    glosadas = [x for x in facturas if x["con_81"]]
    sin_81 = [x for x in facturas if not x["con_81"]]
    wb = Workbook()
    ws = wb.active
    ws.title = "RESUMEN"
    for letra, ancho in zip("ABCDEFG", (36, 70, 12, 16, 16, 16, 16)):
        ws.column_dimensions[letra].width = ancho
    fila = 1
    letras = [le for le, *_r in gs.GRUPOS if any(_letra(grupo(x)) == le for x in glosadas)]
    sin_letra = [x for x in glosadas if not _letra(grupo(x))]
    filas = [
        [
            gs.NOMBRE[le],
            f"{QUE_DICE_EL_GRUPO[le]} Detalle en la hoja {HOJAS_DE_GRUPO[le]}.",
            len(xs),
            _suma(xs, "en_juego"),
        ]
        for le in letras
        for xs in [[x for x in glosadas if _letra(grupo(x)) == le]]
    ]
    if sin_letra:
        filas.append(
            [
                "sin grupo",
                "Falta GLOSADAS_SOPORTES: se corre GLOSADAS_SOPORTES_AUDITORIA.cmd. Detalle en la"
                " hoja SIN_GRUPO.",
                len(sin_letra),
                _suma(sin_letra, "en_juego"),
            ]
        )
    fila = bloque(
        ws,
        fila,
        f"GLOSADAS POR LA 8.1: {rc._miles(len(glosadas))} facturas, por"
        f" {_plata(_suma(glosadas, 'en_juego'))} en juego ({_plata(_suma(glosadas, 'reclamado'))}"
        " reclamados). Cada factura está en la hoja de su grupo, con lo que se evidenció de ella;"
        " la hoja TODAS las trae juntas.",
        ["Lo que trae el PDF de la acreencia", "Qué quiere decir", "Facturas", "En juego"],
        filas,
        [None, None, MILES, PESOS],
    )
    if fuentes["radicacion"]["ruta"] is not None:
        estados = Counter(estado_rad(x) for x in glosadas)
        filas = [
            [
                e,
                QUE_DICE_LA_RADICACION.get(e, ""),
                estados[e],
                _suma([x for x in glosadas if estado_rad(x) == e], "en_juego"),
            ]
            for e in (*rd.ESTADOS, *sorted(set(estados) - set(rd.ESTADOS)))
            if estados.get(e)
        ]
        fila = bloque(
            ws,
            fila,
            "LA RADICACIÓN, SEGÚN LAS HOJAS DE COMPARTA (en su NAS). La fecha dice cuándo la"
            " recibió Comparta, no qué soportes iban con ella.",
            ["Lo que dicen las hojas", "Qué quiere decir", "Facturas", "En juego"],
            filas,
            [None, None, MILES, PESOS],
        )
        filas = []
        for le in letras:
            xs = [x for x in glosadas if _letra(grupo(x)) == le]
            radicadas = [x for x in xs if estado_rad(x) == RADICADA]
            filas.append(
                [
                    gs.NOMBRE[le],
                    len(xs),
                    len(radicadas),
                    len(xs) - len(radicadas),
                    sum(1 for x in xs if frente_al_escaner(x) == LA_MISMA),
                    _suma(xs, "en_juego"),
                ]
            )
        fila = bloque(
            ws,
            fila,
            "LA RADICACIÓN, POR GRUPO. «La misma fecha» quiere decir que la fecha de Comparta y la"
            " del registro de la Clínica (hoja ESCANER) coinciden: son dos registros que no"
            " dependen uno del otro.",
            [
                "Grupo",
                "Facturas",
                "Radicadas por Comparta",
                "Sin radicación de la Clínica",
                "Con la misma fecha en el ESCANER",
                "En juego",
            ],
            filas,
            [None, MILES, MILES, MILES, MILES, PESOS],
        )
    fuera = [
        (
            "Sello de recibido (de Comparta o posible)",
            "El texto de una página del PDF trae el sello: falta verlo en la imagen.",
            [x for x in glosadas if _texto(x["sello"].get("sello")) in SELLOS],
        ),
        (
            "Soportes de la atención en el archivo de la Clínica",
            "El archivo de facturación de la Clínica, de hoy, los trae. No prueba lo que se envió"
            " con la acreencia.",
            [x for x in glosadas if tipo_clinica(x) == CON_SOPORTES],
        ),
        (
            "Su PDF en el NAS de Comparta",
            "Comparta tiene un PDF con su número. No dice cuándo ni con qué trámite le llegó.",
            [x for x in glosadas if lo_del_nas(x).startswith("su PDF")],
        ),
        (
            "Con carpeta de evidencia",
            "Tiene su carpeta en 10_INFORMES_POR_FACTURA, con sus archivos y su ficha.",
            [x for x in glosadas if _texto(x["indice"].get("carpeta"))],
        ),
    ]
    filas = [[n, q, len(xs), _suma(xs, "en_juego")] for n, q, xs in fuera]
    titulo(
        ws,
        fila,
        "LO QUE SE EVIDENCIÓ FUERA DEL PDF DE LA ACREENCIA (las filas se cruzan: una factura puede"
        " estar en varias, por eso no llevan total).",
        4,
        30,
    )
    fila += 1
    encabezado(ws, fila, ["Lo que se encontró", "Qué quiere decir", "Facturas", "En juego"])
    fila += 1
    for valores in filas:
        for col, (v, fmt) in enumerate(zip(valores, [None, None, MILES, PESOS]), 1):
            celda(ws, fila, col, v, fmt, negrita=(col == 1))
        ws.row_dimensions[fila].height = _alto([(str(valores[0]), 34), (str(valores[1]), 68)])
        fila += 1
    fila += 1
    texto = (
        f"LAS RECLAMADAS SIN LA 8.1: {rc._miles(len(sin_81))} facturas, por"
        f" {_plata(_suma(sin_81, 'reclamado'))} reclamados. No se discuten soportes: Comparta"
        " las da por pagadas. Están, factura por factura, en la MATRIZ_MAESTRA_FACTURAS."
    )
    titulo(ws, fila, texto, 4, _alto([(texto, 110)]))
    fila += 2
    texto = " ".join(linea.lstrip("- ") for linea in LO_QUE_NO_DICEN)
    titulo(ws, fila, texto, 4, _alto([(texto, 110)]))
    ws.cell(row=fila, column=1).font = Font(italic=True, size=10)

    def hoja(nombre: str, encima: str, xs: list[dict], con_grupo: bool) -> None:
        w = wb.create_sheet(nombre)
        titulos = list(TITULOS_EVIDENCIA)
        anchos = list(ANCHOS_EVIDENCIA)
        if con_grupo:
            titulos.insert(2, "Grupo")
            anchos.insert(2, 22)
        for i, ancho in enumerate(anchos, 1):
            w.column_dimensions[get_column_letter(i)].width = ancho
        w.cell(row=1, column=1, value=encima).font = Font(bold=True, size=12, color=AZUL)
        texto = (
            "Lo que se evidenció de cada factura en la descarga de la acreencia, las hojas de"
            " radicación de Comparta, el registro de la Clínica, el sello, el archivo de la"
            " Clínica y el NAS. Que un PDF traiga un soporte no prueba que se entregó con la"
            " acreencia (GC-07). Van primero las de más plata en juego."
        )
        titulo(w, 2, texto, len(titulos), 30)
        w.cell(row=2, column=1).font = Font(size=11)
        encabezado(w, 3, titulos)
        w.row_dimensions[3].height = 30
        ordenadas = sorted(xs, key=lambda x: (-(x["en_juego"] or 0), x["renglon"]))
        if con_grupo:
            orden = {le: i for i, (le, *_r) in enumerate(gs.GRUPOS)}
            ordenadas.sort(key=lambda x: orden.get(_letra(grupo(x)), 9))
        for k, x in enumerate(ordenadas, 1):
            valores = _fila_de_evidencia(k, x, con_grupo)
            for col, v in enumerate(valores, 1):
                fmt = PESOS if titulos[col - 1] == "En juego" else None
                celda(w, k + 3, col, v, fmt)
            w.row_dimensions[k + 3].height = _alto(
                [(str(v), a) for v, a in zip(valores, anchos) if isinstance(v, str)]
            )
        w.freeze_panes = "A4"
        if ordenadas:
            w.auto_filter.ref = f"A3:{get_column_letter(len(titulos))}{len(ordenadas) + 3}"

    for le in letras:
        xs = [x for x in glosadas if _letra(grupo(x)) == le]
        hoja(
            HOJAS_DE_GRUPO[le],
            f"{gs.NOMBRE[le]}: {rc._miles(len(xs))} glosadas, por {_plata(_suma(xs, 'en_juego'))}"
            " en juego",
            xs,
            False,
        )
    if sin_letra:
        hoja("SIN_GRUPO", "Glosadas sin grupo (falta GLOSADAS_SOPORTES)", sin_letra, False)
    hoja(
        "TODAS",
        f"Las {rc._miles(len(glosadas))} glosadas, por grupo, con lo que se evidenció de cada una",
        glosadas,
        True,
    )
    for w in wb.worksheets:
        # Para imprimir: hoja carta horizontal, todas las columnas en el ancho de la hoja.
        w.page_setup.orientation = "landscape"
        w.page_setup.paperSize = w.PAPERSIZE_LETTER
        w.page_setup.fitToWidth = 1
        w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
        if w.title != "RESUMEN":
            w.print_title_rows = "3:3"
    destino = rc._sin_pisar(ruta)
    wb.save(destino)
    return destino


# ═══════════════════════════════════════════════════════════════════════
#  El resumen para el chat (solo cifras, GC-03)
# ═══════════════════════════════════════════════════════════════════════


def armar_resumen(
    facturas: list[dict],
    fuentes: dict[str, dict],
    lista: list[dict],
    salidas: dict[str, Path],
    extra: list[str] | None = None,
) -> str:
    glosadas = [x for x in facturas if x["con_81"]]
    L = [
        f"MATRICES DE LA AUDITORÍA (GC-05) · versión {VERSION}",
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}. No se leyeron los orígenes: se juntaron los"
        " Excel de las herramientas.",
        "",
        "LAS FUENTES",
    ]
    faltan = []
    for clave, f in fuentes.items():
        if f["ruta"]:
            L.append(f"  {clave:<11}{f['ruta'].name} ({rc._miles(f['filas'])} filas)")
        else:
            L.append(f"  {clave:<11}NO ESTÁ: se saca con {f['herramienta']}")
            faltan.append(clave)
        for aviso in f["avisos"]:
            L.append(f"  {'':<11}OJO: {aviso}")
    L += [
        "",
        f"Facturas reclamadas: {rc._miles(len(facturas))} · reclamado"
        f" {_plata(_suma(facturas, 'reclamado'))}",
        f"Con la glosa 8.1: {rc._miles(len(glosadas))} · reclamado"
        f" {_plata(_suma(glosadas, 'reclamado'))} · en juego {_plata(_suma(glosadas, 'en_juego'))}",
        "",
        "LO QUE SE ENTREGA",
    ]
    for clave, ruta in salidas.items():
        L.append(f"  {MATRICES[clave][0]}\\{ruta.name}")
    L += ["", "LOS HALLAZGOS (las facturas de cada uno, en la hoja Facturas_por_hallazgo)"]
    L.append(f"  {'':<5}{'en':<22}{'facturas':>9}  {'plata':>16}")
    for h in lista:
        L.append(
            f"  {h['id']:<5}{h['en']:<22}{rc._miles(len(h['facturas'])):>9}  {_plata(h['suma']):>16}"
        )
        L.append(f"       {h['que']}")
    if extra:
        L += [""] + extra
    if faltan:
        L += [
            "",
            "OJO: faltan fuentes, y las columnas que salen de ellas van vacías. Se corre la",
            "herramienta que dice arriba y después otra vez esta.",
        ]
    L += [""] + LO_QUE_NO_DICEN
    return "\n".join(L) + "\n"


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def copiar_y_comprobar(origen: Path, carpeta: Path) -> str:
    """Copia un Excel a la carpeta de las carpetas de evidencia (GC-12), sin pisar nada, y
    compara las huellas. Devuelve el renglón del resumen."""
    import shutil

    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = rc._sin_pisar(carpeta / origen.name)
        shutil.copy2(origen, destino)
    except OSError as e:
        return (
            f"  OJO: no se pudo copiar {origen.name} a {carpeta} ({e}). El disco ¿está conectado?"
        )
    iguales = (
        hashlib.sha256(origen.read_bytes()).hexdigest()
        == hashlib.sha256(destino.read_bytes()).hexdigest()
    )
    return f"  {destino.name}: " + ("igual, por su huella" if iguales else "OJO: NO ES IGUAL")


def _expediente(con: sqlite3.Connection | None) -> tuple[list, list]:
    titulos = [
        "documento (índice de SAMAI)",
        "huella publicada (columna «Certificado»)",
        "huella del PC (SHA-256)",
        "¿coincide?",
    ]
    if con is None or "huellas_oficiales" not in rl._tablas(con):
        return titulos, []
    filas = [
        [nombre, cert or "", sha or "", "sí" if coincide else ("no" if sha else "no está en el PC")]
        for nombre, cert, sha, coincide in con.execute(
            "SELECT nombre_en_indice, certificado, sha256, coincide FROM huellas_oficiales"
            " ORDER BY indice_id, nombre_en_indice"
        )
    ]
    return titulos, filas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría Guane–Comparta: las cinco matrices de GC-05, con los Excel que ya dejaron"
            " las herramientas (no se leen los orígenes)."
        )
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--copia-en",
        help=(
            "la carpeta de las carpetas de evidencia (GC-12), por ejemplo E:\\NAS_COMPARTA\\SOPORTES:"
            " ahí van también los dos Excel de factura por factura, y allá apuntan sus enlaces"
        ),
    )
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(f"Las matrices de la auditoría (versión {VERSION}). No se leen los orígenes.")
    if not destino.is_dir():
        avance.decir(f"[NO SE PUEDE SEGUIR] no existe la carpeta {destino}")
        return 2
    import importlib.util

    if importlib.util.find_spec("openpyxl") is None:
        avance.decir("[NO SE PUEDE SEGUIR] falta openpyxl, que lee y escribe los Excel")
        return 2
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"  OJO: {con}. Sigue sin los nombres de los orígenes ni el expediente.")
        con = None
    etiquetas: dict[int, str] = {}
    try:
        if con is not None:
            raices = {
                n: Path(r)
                for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
            }
            etiquetas = ce.etiquetas_de_los_origenes(con, raices)
        expediente = _expediente(con)
    finally:
        if con is not None:
            con.close()
    del_nas = [n for n, e in etiquetas.items() if e == ce.NAS]
    nas = del_nas[-1] if del_nas else None
    fuentes = {}
    for clave in FUENTES:
        fuentes[clave] = escoger(destino, clave, nas, avance)
        f = fuentes[clave]
        avance.decir(
            f"  {clave}: {f['ruta'].name} ({rc._miles(f['filas'])} filas)"
            if f["ruta"]
            else f"  {clave}: NO ESTÁ (se saca con {f['herramienta']})"
        )
    if fuentes["relacion"]["ruta"] is None:
        avance.decir(
            "[NO SE PUEDE SEGUIR] falta el cruce por factura (RELACION_FACTURA_SOPORTE_…xlsx):"
            " se saca con RELACIONAR_AUDITORIA.cmd"
        )
        return 2
    facturas = armar_facturas(fuentes)
    if not facturas:
        avance.decir("[NO SE PUEDE SEGUIR] el cruce por factura no trae facturas")
        return 2
    glosadas = [x for x in facturas if x["con_81"]]
    lista = hallazgos(facturas)
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    hoja_fuentes = fuentes_como_tabla(fuentes)
    salidas: dict[str, Path] = {}

    def guardar(clave: str, leame: list[str], hojas: dict) -> None:
        carpeta, nombre = MATRICES[clave]
        (destino / carpeta).mkdir(parents=True, exist_ok=True)
        salidas[clave] = escribir_matriz(
            destino / carpeta / f"{nombre}_{marca}.xlsx", leame, {**hojas, "Fuentes": hoja_fuentes}
        )
        avance.decir(f"  {nombre}: lista")

    t, f = matriz_maestra(facturas, etiquetas)
    guardar(
        "maestra",
        _leame(
            "MATRIZ MAESTRA DE FACTURAS (GC-05)",
            [
                f"Una fila por factura reclamada: {rc._miles(len(facturas))}, en el orden del CSV"
                " de la acreencia.",
                "Junta lo que se sabe de cada una: la plata, la glosa, lo que trae su PDF, la",
                "radicación de Comparta, el sello, el NAS y su carpeta de evidencia.",
            ],
            [
                "valores, códigos y lo que dijo Comparta: relacion (las sábanas)",
                "en juego y glosa 8.1: radicacion (si no está, glosadas)",
                "grupo y archivo de la Clínica: glosadas",
                "PDF con su número en cada origen: relacion",
                "radicación, recepción, consecutivo y ESCANER: radicacion",
                "sello: sellos · NAS: nas · carpeta de evidencia: indice",
            ],
            fuentes,
        ),
        {"Facturas": (t, f)},
    )
    t, f = matriz_de_soportes(glosadas)
    guardar(
        "soportes",
        _leame(
            "AUDITORÍA DE SERVICIOS Y SOPORTES (GC-05)",
            [
                f"Una fila por glosada (8.1): {rc._miles(len(glosadas))}.",
                "Las facturas no vienen con el detalle de servicios (RIPS ni XML), así que la",
                "matriz va por factura: lo que trae cada PDF y en qué página.",
                "La columna del Anexo Técnico 5 queda sin calificar hasta que se cargue su texto",
                "oficial, y la de la revisión a mano la llena el auditor.",
            ],
            [
                "grupo, lo que trae el PDF de la acreencia, páginas y archivo de la Clínica:"
                " glosadas",
                "lo que trae cada carpeta (acreencia, recurso y NAS): indice",
                "lo que hay en el NAS: nas",
            ],
            fuentes,
        ),
        {"Glosadas": (t, f)},
    )
    guardar(
        "economica",
        _leame(
            "AUDITORÍA ECONÓMICA (GC-05)",
            [
                "Cada valor por separado (GC-06): el de la factura, lo reclamado, los pagos, lo",
                "glosado, lo aceptado y lo que está en juego.",
                "«En juego» es el menor entre lo reclamado y el saldo que registra Comparta en la",
                "sábana del recurso (título menos pagos), la regla con que aceptó en el recurso.",
                "Lo reclamado judicialmente no va por factura en estas fuentes: sale de la demanda.",
                "Hojas: Cuadro (los totales), Glosadas_por_grupo, Por_factura (todas),",
                "Glosado_y_reclamado (donde no son iguales) y Sin_la_81 (los pagos por auditar).",
            ],
            [
                "valores y pagos: relacion (las sábanas de la acreencia y del recurso)",
                "en juego y radicadas: radicacion · grupo: glosadas",
                "las restas y «qué revisar»: cuenta de esta herramienta",
            ],
            fuentes,
        ),
        matriz_economica(facturas),
    )
    t, f = matriz_de_pruebas(glosadas)
    guardar(
        "pruebas",
        _leame(
            "MATRIZ DE DEMANDA Y PRUEBAS (GC-05)",
            [
                f"Una fila por glosada (8.1): {rc._miles(len(glosadas))}. Por cada una, la prueba",
                "que hay de cuatro cosas: 1, que la factura existe; 2, que Comparta la recibió y",
                "la radicó; 3, que los soportes iban en la acreencia; y 4, los soportes que",
                "existen hoy, que no prueban el envío. «Lo que falta» dice qué no aparece en",
                "ninguna fuente, sin juzgar si alcanza.",
                "La hoja Expediente trae cada documento del índice de SAMAI con su huella: si",
                "coincide con la del PC, la copia del PC es la publicada.",
            ],
            [
                "la factura y los soportes: glosadas y relacion",
                "la radicación: radicacion (hojas de Comparta y ESCANER) y sellos",
                "lo que existe hoy: glosadas (archivo de la Clínica) y nas",
                "Expediente: la base de la auditoría (tabla huellas_oficiales)",
            ],
            fuentes,
        ),
        {"Pruebas_por_glosada": (t, f), "Expediente": expediente},
    )
    t_h = [
        "hallazgo",
        "lo que se encontró",
        "en qué facturas",
        "facturas",
        "plata",
        "de dónde sale",
        "lo que no dice",
        "qué hacer",
    ]
    f_h = [
        [h["id"], h["que"], h["en"], len(h["facturas"]), h["suma"], h["fuente"], h["no_dice"],
         h["hacer"]]
        for h in lista
    ]  # fmt: skip
    t_d = ["hallazgo", "ID", "factura", "en juego", "plata del hallazgo", "el dato"]
    f_d = [
        [h["id"], x["id"], x["factura"], x["en_juego"], h["plata"](x), _texto(h["dato"](x))]
        for h in lista
        for x in h["facturas"]
    ]
    guardar(
        "hallazgos",
        _leame(
            "MATRIZ DE HALLAZGOS (GC-05)",
            [
                "Lo encontrado, sacado de los datos con una regla fija para cada hallazgo: cuántas",
                "facturas, la plata, de dónde sale, lo que no dice y qué hacer para verificarlo.",
                "La hoja Facturas_por_hallazgo trae las facturas de cada uno.",
                "«Plata» es lo que está en juego, salvo en H13 a H16, que suman la diferencia o",
                "lo aceptado, y en H17, que suma lo reclamado.",
            ],
            ["cada hallazgo dice su fuente en la columna «de dónde sale»"],
            fuentes,
        ),
        {"Hallazgos": (t_h, f_h), "Facturas_por_hallazgo": (t_d, f_d)},
    )
    (destino / POR_FACTURA).mkdir(parents=True, exist_ok=True)
    salidas["evidencia"] = excel_factura_por_factura(
        destino / POR_FACTURA / f"{MATRICES['evidencia'][1]}_{marca}.xlsx", facturas, fuentes
    )
    avance.decir(f"  {MATRICES['evidencia'][1]}: listo")
    import subsanar_factura_por_factura as sb

    copia_en = Path(a.copia_en).expanduser() if a.copia_en else None
    salidas["subsanar"], extra = sb.escribir(
        destino / POR_FACTURA / f"{MATRICES['subsanar'][1]}_{marca}.xlsx",
        facturas,
        sys.modules[__name__],
        etiquetas,
        hoja_fuentes,
        copia_en or destino / POR_FACTURA,
    )
    avance.decir(f"  {MATRICES['subsanar'][1]}: listo")
    if copia_en is not None:
        extra += ["", f"LA COPIA EN {copia_en} (GC-12)"]
        for clave in ("evidencia", "subsanar"):
            extra.append(copiar_y_comprobar(salidas[clave], copia_en))
    resumen = armar_resumen(facturas, fuentes, lista, salidas, extra)
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_MATRICES_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r, *salidas.values()]
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(sb.__file__), sb.VERSION))
    rc.anotar_en_la_bitacora(
        control, resumen, generados, etapa=f"Matrices de la auditoría (versión {VERSION})"
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_MATRICES (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
