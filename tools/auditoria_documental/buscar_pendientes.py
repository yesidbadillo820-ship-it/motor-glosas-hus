"""Etapa 4, segunda parte, de una auditoría documental: buscar por otros caminos las
facturas glosadas que no tienen un PDF con su número en la descarga de la acreencia.
SOLO LEE: la base se abre en modo de solo consulta y los originales no se abren.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS. Las reglas
están en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12. Lo pidió Yesid el 20-11-2026,
sobre las partes D07_804006936_SOPORTES.1 a .5 y el PDF suelto de la carpeta
SoportesDetalle de la descarga de la acreencia: «revisar bien en esta rutas ... si de
esas 609 que quedaron pendientes se puede encontrar algo cualquier archivo y con nombre
de su pdf nos sirve».

QUÉ HACE, con lo que ya está en la base de las etapas 1, 2 y 5:
 1. Las facturas pendientes: las de la glosa 8.1 que no tienen un PDF con su número
    (D07_<NIT>_número.pdf) en la descarga de la acreencia. Con `--todas`, todas las
    reclamadas que no lo tienen.
 2. Busca el número de cada una en el NOMBRE de cada archivo de los tres orígenes,
    suelto, dentro de un ZIP o dentro de un ZIP de adentro, con cualquier forma de
    nombre: «HISTORIA 150000.pdf», «FE150000.pdf», una carpeta «150000/» adentro del
    ZIP, un ZIP que lleve el número.
 3. Busca el número en el TEXTO de las páginas que ya están en la base: el texto
    digital de la etapa 2 y el del OCR de la etapa 5. Un documento que nombra muchas
    facturas reclamadas (la resolución, un listado de radicación) se cuenta aparte,
    porque no es un soporte.
 4. Los PDF con forma de factura cuyo número no está en la lista: si se parece al de
    una pendiente (un dígito cambiado, dos dígitos al revés, uno de más o de menos), se
    anota como posible error de digitación.
 5. El inventario de cada archivo de los orígenes, y en el resumen, los de la descarga
    de la acreencia: cuántos archivos trae cada ZIP, cuántos son PDF de factura,
    cuántos tienen otro nombre y cuántos están vacíos.
 6. Entrega `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/PENDIENTES_BUSQUEDA_<fecha>.xlsx` y el
    resumen para el chat, solo con cifras y con los nombres enmascarados (GC-03).

LO QUE NO HACE. No abre los ZIP ni los PDF: todo sale de la base. No hace OCR: lo que
la etapa 5 no ha leído no tiene texto, y el resumen dice cuántas páginas son (hoja
Sin_texto). Que un archivo lleve el número de una factura no prueba que sea su
soporte, ni que se haya entregado con la acreencia (GC-06, GC-07): se abre y se revisa.

EL NÚMERO QUE PONE CHROME (16-12-2026). Lo que Chrome baja y nadie confirma queda como
«Sin confirmar 123456.crdownload». Ese número lo pone Chrome al azar: no es una factura, y
no se busca. Del NAS de Comparta llegaron 281 con un nombre de esa forma.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import leer_soportes as ls  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-16"
# Un documento que nombra tantas facturas reclamadas, o más, es una lista (la resolución,
# un listado de radicación, una relación de cuentas), no el soporte de una factura.
LISTA_DESDE = 20
CONTEXTO = 70  # letras a cada lado del número, en el Excel
LARGO_PARA_PARECIDOS = (5, 7)  # números de factura de 5 a 7 cifras
# Un número de menos cifras sale en cualquier parte («2021», «12»): no se busca, y el
# resumen dice cuántas facturas quedaron sin buscar por eso.
MIN_CIFRAS = 5
_CIFRAS = re.compile(r"\d+")
_FACTURA_CERCA = re.compile(r"FACTURA|\bFACT\b|\bFE\b|\bFEV\b|\bFV\b")
# Lo que Chrome bajó y nadie confirmó: «Sin confirmar 123456.crdownload» (en inglés,
# «Unconfirmed 123456.crdownload»). El número es de Chrome, no de una factura.
_NOMBRE_DE_CHROME = re.compile(r"(?:sin confirmar|unconfirmed)\s+\d+\.crdownload", re.I)

# Las palabras de los nombres de Comparta que se pueden mostrar en el chat, además de
# las del cruce. Cualquier otra sale enmascarada (GC-03).
_MAS_PALABRAS_SEGURAS = frozenset(
    "SOPORTESDETALLE DETALLE RESOLUCION SABANA CALIFICACION NOTIFICACION FUPD FUPRR "
    "LISTADO EXPEDIENTE DIGITAL PDF ZIP XLSX XLS CSV DOCX DOC".split()
)
_EXTENSIONES_VISIBLES = frozenset("pdf zip xlsx xls csv docx doc txt jpg jpeg png tif tiff".split())


# ═══════════════════════════════════════════════════════════════════════
#  Piezas
# ═══════════════════════════════════════════════════════════════════════


def numeros_en(texto: str) -> list[tuple[str, int, int]]:
    """Cada número entero que trae un texto, sin ceros a la izquierda, con dónde está.
    «FE0150000-1» trae «150000» y «1». Un valor con puntos («150.000») no es un número
    de factura: salen «150» y «000»."""
    return [(str(int(m.group())), m.start(), m.end()) for m in _CIFRAS.finditer(texto or "")]


def parecidos(numero: str, candidatos: set[str]) -> list[tuple[str, str]]:
    """Los números de `candidatos` que se diferencian de `numero` en un solo error de
    digitación, con cuál: un dígito cambiado, dos seguidos al revés, uno de más o uno
    de menos."""
    salida: dict[str, str] = {}
    n = len(numero)
    digitos = "0123456789"
    for i in range(n):
        for d in digitos:
            if d != numero[i]:
                otro = numero[:i] + d + numero[i + 1 :]
                if otro in candidatos:
                    salida.setdefault(otro, "un dígito cambiado")
        if i + 1 < n and numero[i] != numero[i + 1]:
            otro = numero[:i] + numero[i + 1] + numero[i] + numero[i + 2 :]
            if otro in candidatos:
                salida.setdefault(otro, "dos dígitos al revés")
        otro = numero[:i] + numero[i + 1 :]
        if otro in candidatos and not otro.startswith("0"):
            salida.setdefault(otro, "un dígito de más en el nombre")
    for i in range(n + 1):
        for d in digitos:
            otro = numero[:i] + d + numero[i:]
            if otro in candidatos and not otro.startswith("0"):
                salida.setdefault(otro, "un dígito de menos en el nombre")
    salida.pop(numero, None)
    return sorted(salida.items())


def nombre_para_el_chat(ruta: str, nit: str = "") -> str:
    """Una ruta para el chat: las palabras de Comparta, los años, el NIT y la extensión
    se ven; lo demás sale enmascarado (letras = A, números = 9), porque puede ser el
    nombre o la cédula de un paciente (GC-03)."""
    salida = []
    for trozo in re.split(r"([/\\\s_.\-]+)", ruta or ""):
        limpio = rl._sin_tildes(trozo).upper()
        if (
            not trozo
            or re.fullmatch(r"[/\\\s_.\-]+", trozo)
            or (trozo.isdigit() and (len(trozo) <= 4 or trozo == nit))
            or limpio in rl._PALABRAS_SEGURAS
            or limpio in _MAS_PALABRAS_SEGURAS
            or trozo.lower() in _EXTENSIONES_VISIBLES
        ):
            salida.append(trozo)
        else:
            salida.append(rc._enmascarar(trozo))
    return "".join(salida)


def _contexto(texto: str, ini: int, fin: int) -> str:
    return re.sub(r"\s+", " ", texto[max(0, ini - CONTEXTO) : fin + CONTEXTO]).strip()


def _ruta(d: dict) -> str:
    """Dónde está un documento: el archivo del origen y, si va en un ZIP, adentro."""
    return d["archivo"] + (f" → {d['ruta_interna']}" if d["ruta_interna"] else "")


# ═══════════════════════════════════════════════════════════════════════
#  Las pendientes
# ═══════════════════════════════════════════════════════════════════════


def pendientes(
    facturas: list[dict],
    rel: dict,
    mirar: set[int],
    con_81: set[str] | None,
    todas: bool,
) -> list[dict]:
    """Las facturas (con la 8.1, o todas) sin un PDF con contenido y con su número en
    los orígenes `mirar` (la descarga de la acreencia)."""
    salida = []
    for f in facturas:
        if not todas and (con_81 is None or f["numero"] not in con_81):
            continue
        if any(d["origen"] in mirar for d in rl.con_contenido(rel["pdf_de"].get(f["numero"], []))):
            continue
        salida.append(f)
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Por el nombre
# ═══════════════════════════════════════════════════════════════════════


def zips_de_los_origenes(con: sqlite3.Connection) -> list[dict]:
    """Los ZIP de los orígenes (no los de adentro: esos van entre los documentos)."""
    return [
        {
            "archivo_id": i,
            "origen": o,
            "archivo": r,
            "ruta_interna": "",
            "nombre": rc._base_del_nombre(n or ""),
            "extension": "zip",
            "tamano": t or 0,
            "nivel": 0,
            "es_zip": True,
        }
        for i, o, r, n, t in con.execute(
            "SELECT id, origen, ruta_relativa, nombre, tamano FROM archivos WHERE tipo = 'ZIP'"
        )
    ]


def por_el_nombre(docs: list[dict], zips: list[dict], buscados: set[str], nit: str) -> list[dict]:
    """Cada archivo que lleva en su nombre, o en la carpeta de adentro del ZIP donde va,
    el número de una factura buscada. Lo que va dentro de un ZIP se busca en su ruta de
    adentro; el nombre del ZIP se busca aparte, una sola vez."""
    hallados = []
    for d in zips + docs:
        # Lo de un ZIP de adentro se busca en su ruta dentro de ese ZIP: el nombre del
        # ZIP de adentro se busca una vez, con él mismo.
        ruta = d["ruta_interna"].split("!/", 1)[-1] if d["nivel"] else d["archivo"]
        base = rc._base_del_nombre(ruta)
        carpeta = ruta[: len(ruta) - len(base)]
        vistos: set[str] = set()
        de_chrome = bool(_NOMBRE_DE_CHROME.fullmatch(base))
        for donde, texto in (("nombre", "" if de_chrome else base), ("carpeta", carpeta)):
            for numero, _i, _f in numeros_en(texto):
                if numero not in buscados or numero in vistos or numero == nit:
                    continue
                vistos.add(numero)
                forma = rl.factura_del_nombre(base) if d["extension"] == "pdf" else None
                if d.get("es_zip") or d["extension"] == "zip":
                    que = "un ZIP con su número"
                elif donde == "carpeta":
                    que = "dentro de una carpeta con su número"
                elif forma and forma["numero"] == numero:
                    que = "un PDF con forma de factura"
                elif d["extension"] == "pdf":
                    que = "un PDF con otro nombre"
                else:
                    que = f"un archivo {d['extension'] or 'sin extensión'}"
                hallados.append({"numero": numero, "doc": d, "que": que, "donde": donde})
    return hallados


def parecidos_en_los_nombres(rel: dict, buscados: set[str]) -> list[dict]:
    """Los PDF con forma de factura cuyo número no está en la lista y se parece al de una
    factura buscada: puede ser un error de digitación."""
    salida = []
    for d in rel["sin_reclamar"]:
        numero = d["factura"]["numero"]
        if not LARGO_PARA_PARECIDOS[0] <= len(numero) <= LARGO_PARA_PARECIDOS[1]:
            continue
        for otro, como in parecidos(numero, buscados):
            salida.append({"numero_del_nombre": numero, "numero": otro, "como": como, "doc": d})
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Por el texto
# ═══════════════════════════════════════════════════════════════════════


def documentos_de_la_base(con: sqlite3.Connection) -> dict[int, dict]:
    """Cada documento de la etapa 2: dónde está, y de cuál es copia."""
    salida = {}
    for i, archivo_id, interno, nombre, ext, tamano, paginas, igual_a in con.execute(
        "SELECT id, archivo_id, ruta_interna, nombre, extension, tamano, paginas, igual_a "
        "FROM documentos"
    ):
        salida[i] = {
            "id": i,
            "archivo_id": archivo_id,
            "ruta_interna": interno or "",
            "nombre": nombre or "",
            "extension": (ext or "").lower(),
            "tamano": tamano or 0,
            "paginas": paginas or 0,
            "original": igual_a or i,
        }
    return salida


def por_el_texto(
    con: sqlite3.Connection,
    reclamadas: set[str],
    buscados: set[str],
    clases: dict[tuple[int, int], str],
) -> tuple[list[dict], dict[int, int]]:
    """(cada página que nombra una factura buscada, y de cada documento cuántas facturas
    reclamadas distintas nombra). Se lee el texto de todas las páginas que lo tienen,
    digital u OCR; de una página con varias lecturas se toma la mejor que nombre el
    número (la segunda pasada, luego el OCR, luego el texto digital)."""
    orden = {ls.METODO_OCR2: 0, ls.METODO_OCR: 1, ls.METODO_DIGITAL: 2}
    por_pagina: dict[tuple[int, int, str], dict] = {}
    nombradas: dict[int, set[str]] = defaultdict(set)
    for doc, pagina, metodo, texto in con.execute(
        "SELECT documento_id, pagina, metodo, texto FROM paginas WHERE texto IS NOT NULL"
    ):
        t = ls.normalizar(texto)
        for numero, ini, fin in numeros_en(t):
            if numero not in reclamadas:
                continue
            nombradas[doc].add(numero)
            if numero not in buscados:
                continue
            clave = (doc, pagina, numero)
            previo = por_pagina.get(clave)
            if previo and orden.get(previo["metodo"], 3) <= orden.get(metodo, 3):
                continue
            antes = t[max(0, ini - 40) : ini]
            por_pagina[clave] = {
                "numero": numero,
                "documento": doc,
                "pagina": pagina,
                "metodo": metodo,
                "factura_cerca": bool(_FACTURA_CERCA.search(antes)),
                "clase": clases.get((doc, pagina)) or ls.clasificar_pagina(texto)[0],
                "contexto": _contexto(t, ini, fin),
            }
    cuantas = {d: len(v) for d, v in nombradas.items()}
    return sorted(
        por_pagina.values(), key=lambda h: (h["numero"], h["documento"], h["pagina"])
    ), cuantas


def paginas_sin_texto(con: sqlite3.Connection, documentos: dict[int, dict]) -> list[dict]:
    """Los documentos distintos con páginas sin texto en la base (ni digital ni por
    OCR): ahí no se pudo buscar."""
    con_texto: dict[int, set[int]] = defaultdict(set)
    for doc, pagina in con.execute(
        "SELECT documento_id, pagina FROM paginas WHERE texto IS NOT NULL "
        "AND length(trim(texto)) >= ?",
        (ls.MIN_CARACTERES,),
    ):
        con_texto[doc].add(pagina)
    salida = []
    for d in documentos.values():
        if d["original"] != d["id"] or not d["paginas"]:
            continue
        faltan = d["paginas"] - len(con_texto.get(d["id"], ()))
        if faltan > 0:
            salida.append({**d, "sin_texto": faltan})
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  El inventario de los archivos de los orígenes
# ═══════════════════════════════════════════════════════════════════════


def inventario(
    docs: list[dict],
    zips: list[dict],
    reclamadas: set[str],
    nit: str,
    hallados: list[dict],
    parecidos_: list[dict] | None = None,
) -> list[dict]:
    """De cada archivo de los orígenes: si es un ZIP, lo que trae adentro (contando los
    ZIP de adentro); si va suelto, él mismo. Con las facturas buscadas que salen en sus
    nombres, y las que se parecen a un número de sus nombres."""
    filas: dict[tuple[int, str], dict] = {}

    def fila(origen: int, archivo: str, tipo: str, tamano: int) -> dict:
        return filas.setdefault(
            (origen, archivo),
            {
                "origen": origen,
                "archivo": archivo,
                "tipo": tipo,
                "tamano": tamano,
                "adentro": 0,
                "pdf": 0,
                "factura_reclamada": 0,
                "factura_no_reclamada": 0,
                "otro_nombre": 0,
                "otros": 0,
                "vacios": 0,
                "huellas": set(),
                "meses": Counter(),
                "buscadas": set(),
                "parecidas": set(),
            },
        )

    for z in zips:
        fila(z["origen"], z["archivo"], "ZIP", z["tamano"])
    for d in docs:
        f = (
            fila(d["origen"], d["archivo"], "ZIP", 0)
            if d["nivel"]
            else fila(
                d["origen"], d["archivo"], (d["extension"] or "sin extensión").upper(), d["tamano"]
            )
        )
        if d["nivel"]:
            f["adentro"] += 1
        if not d["tamano"]:
            f["vacios"] += 1
        if d.get("sha256"):
            f["huellas"].add(d["sha256"])
        if d.get("fecha_en_zip"):
            f["meses"][str(d["fecha_en_zip"])[:7]] += 1
        if d["extension"] != "pdf":
            f["otros"] += d["extension"] != "zip"
            continue
        f["pdf"] += 1
        forma = rl.factura_del_nombre(d["nombre"])
        if forma is None or (nit and forma["nit"] != nit):
            f["otro_nombre"] += 1
        elif forma["numero"] in reclamadas:
            f["factura_reclamada"] += 1
        else:
            f["factura_no_reclamada"] += 1
    for h in hallados:
        d = h["doc"]
        f = filas.get((d["origen"], d["archivo"]))
        if f is not None:
            f["buscadas"].add(h["numero"])
    for p in parecidos_ or []:
        d = p["doc"]
        f = filas.get((d["origen"], d["archivo"]))
        if f is not None:
            f["parecidas"].add(p["numero"])
    return sorted(filas.values(), key=lambda f: (f["origen"], f["archivo"]))


# ═══════════════════════════════════════════════════════════════════════
#  El resumen y el Excel
# ═══════════════════════════════════════════════════════════════════════


def _plata(n: int) -> str:
    return "$" + rc._miles(n)


def _dijo(recurso: dict | None, numero: str) -> str:
    s = ((recurso or {}).get("facturas") or {}).get(numero) or {}
    return rl.lo_que_dijo_en_el_recurso(s.get("observacion", "")) or "sin observación"


def resultado_por_factura(
    buscadas: list[dict],
    rel: dict,
    mirar: set[int],
    hallados: list[dict],
    texto: list[dict],
    cuantas: dict[int, int],
    parecidos_: list[dict],
) -> dict[str, dict]:
    """Lo que se halló de cada factura buscada, por cada camino."""
    r: dict[str, dict] = {
        f["numero"]: {
            "otro_origen": sorted(
                {d["origen"] for d in rl.con_contenido(rel["pdf_de"].get(f["numero"], []))} - mirar
            ),
            "nombre": [],
            "texto": [],
            "listas": set(),
            "parecidos": [],
        }
        for f in buscadas
    }
    for h in hallados:
        r[h["numero"]]["nombre"].append(h)
    for h in texto:
        if cuantas.get(h["documento"], 0) >= LISTA_DESDE:
            r[h["numero"]]["listas"].add(h["documento"])
        else:
            r[h["numero"]]["texto"].append(h)
    for p in parecidos_:
        r[p["numero"]]["parecidos"].append(p)
    return r


def estado(x: dict) -> str:
    if x["otro_origen"]:
        return "TIENE SU PDF EN OTRO ORIGEN: revisar si sirve"
    if x["nombre"] or x["texto"]:
        return "HAY ALGO CON SU NÚMERO: abrir y revisar"
    if x["parecidos"]:
        return "SOLO UN NOMBRE PARECIDO: posible error de digitación"
    if x["listas"]:
        return "SOLO EN LISTAS (resolución o listados): no es un soporte"
    return "NADA CON SU NÚMERO en los orígenes, ni en el nombre ni en el texto leído"


def armar_resumen(
    destino: Path,
    buscadas: list[dict],
    todas: bool,
    recurso: dict | None,
    mirar: set[int],
    resultados: dict[str, dict],
    docs: list[dict],
    zips: list[dict],
    texto_cuentas: dict,
    sin_texto: list[dict],
    inventario_: list[dict],
    sin_reclamar: int,
    nit: str,
) -> str:
    L: list[str] = []
    L.append(
        f"BÚSQUEDA DE LAS FACTURAS PENDIENTES POR OTROS CAMINOS (versión {VERSION}) — PRELIMINAR"
    )
    L.append(f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}")
    L.append(f"Base: {destino / '14_BASE_DE_DATOS' / rc.NOMBRE_BASE}")
    donde = ", ".join(f"origen {o}" for o in sorted(mirar))
    L.append("")
    que = "reclamadas" if todas else "con la glosa 8.1"
    L.append(f"LAS PENDIENTES: {rc._miles(len(buscadas))} facturas {que}")
    L.append(f"  sin un PDF con su número en la descarga de la acreencia ({donde})")
    en_juego = {f["numero"]: rl.en_juego(f, recurso) for f in buscadas}
    L.append(
        f"  reclamado {_plata(sum(f['reclamado'] or 0 for f in buscadas))}"
        f" · en juego {_plata(sum(en_juego.values()))}"
    )
    anios = Counter((f["fecha_iso"] or "")[:4] or "sin fecha" for f in buscadas)
    L.append("  por año: " + " · ".join(f"{a}: {rc._miles(n)}" for a, n in sorted(anios.items())))
    dijo = Counter(_dijo(recurso, f["numero"]) for f in buscadas)
    for d, n in dijo.most_common():
        L.append(f"  Comparta dijo «{d}»: {rc._miles(n)}")
    cortas = sum(1 for f in buscadas if len(f["numero"]) < MIN_CIFRAS)
    if cortas:
        L.append(
            f"  con un número de menos de {MIN_CIFRAS} cifras, que no se busca porque sale en"
            f" cualquier parte: {rc._miles(cortas)}"
        )

    def plata_de(numeros) -> str:
        return _plata(sum(en_juego[n] for n in numeros))

    otro = [n for n, x in resultados.items() if x["otro_origen"]]
    if otro:
        por_origen = Counter(o for n in otro for o in resultados[n]["otro_origen"])
        L.append(
            f"  con su PDF (forma de factura) en otro origen: {rc._miles(len(otro))}"
            f" ("
            + ", ".join(f"origen {o}: {rc._miles(v)}" for o, v in sorted(por_origen.items()))
            + ")"
        )
    L.append("")
    L.append("POR EL NOMBRE (cualquier archivo, suelto, dentro de un ZIP o de un ZIP de adentro)")
    L.append(
        f"  nombres revisados: {rc._miles(len(docs) + len(zips))}"
        f" ({rc._miles(len(zips))} ZIP de los orígenes y {rc._miles(len(docs))} archivos)"
    )
    con_nombre = [n for n, x in resultados.items() if x["nombre"]]
    L.append(
        f"  facturas pendientes con algún archivo que lleva su número: {rc._miles(len(con_nombre))}"
        + (f" (en juego {plata_de(con_nombre)})" if con_nombre else "")
    )
    if con_nombre:
        ques = Counter(h["que"] for n in con_nombre for h in resultados[n]["nombre"])
        L.append("    los archivos, por lo que son:")
        for q, v in ques.most_common():
            L.append(f"      {q}: {rc._miles(v)}")
        origen_de = Counter(h["doc"]["origen"] for n in con_nombre for h in resultados[n]["nombre"])
        L.append(
            "    por origen: "
            + " · ".join(f"origen {o}: {rc._miles(v)}" for o, v in sorted(origen_de.items()))
        )
        vacios = sum(
            1 for n in con_nombre for h in resultados[n]["nombre"] if not h["doc"]["tamano"]
        )
        if vacios:
            L.append(f"    de esos archivos, vacíos (0 bytes): {rc._miles(vacios)}")
    L.append(
        f"  PDF con forma de factura y un número que no está en la lista: {rc._miles(sin_reclamar)}"
    )
    con_parecido = [n for n, x in resultados.items() if x["parecidos"]]
    if con_parecido:
        L.append(
            f"    con un número parecido al de una pendiente (posible error de digitación):"
            f" tocan {rc._miles(len(con_parecido))} pendientes"
        )
    L.append("")
    L.append("POR EL TEXTO (las páginas que ya tienen texto en la base, digital o por OCR)")
    L.append(f"  páginas con texto: {rc._miles(texto_cuentas['con_texto'])}")
    L.append(
        f"  páginas sin texto, donde no se pudo buscar:"
        f" {rc._miles(sum(d['sin_texto'] for d in sin_texto))}, de"
        f" {rc._miles(len(sin_texto))} documentos (hoja Sin_texto)"
    )
    L.append(
        f"  listas (documentos que nombran {LISTA_DESDE} o más facturas reclamadas):"
        f" {rc._miles(texto_cuentas['listas'])}"
    )
    con_texto = [n for n, x in resultados.items() if x["texto"]]
    L.append(
        f"  facturas pendientes nombradas en un documento que no es una lista: {rc._miles(len(con_texto))}"
        + (f" (en juego {plata_de(con_texto)})" if con_texto else "")
    )
    if con_texto:
        cerca = sum(1 for n in con_texto if any(h["factura_cerca"] for h in resultados[n]["texto"]))
        L.append(f"    con la palabra «factura» al lado del número: {rc._miles(cerca)}")
        clases = Counter(h["clase"] for n in con_texto for h in resultados[n]["texto"])
        L.append(
            "    páginas, por lo que son: "
            + " · ".join(f"{c}: {rc._miles(v)}" for c, v in clases.most_common(6))
        )
    solo_listas = [n for n, x in resultados.items() if x["listas"] and not x["texto"]]
    L.append(f"  facturas pendientes que solo salen en listas: {rc._miles(len(solo_listas))}")
    L.append("")
    L.append("EN CONJUNTO")
    estados = Counter(estado(x) for x in resultados.values())
    for e, n in estados.most_common():
        numeros = [k for k, x in resultados.items() if estado(x) == e]
        L.append(f"  {e}")
        L.append(f"      {rc._miles(n)} facturas · en juego {plata_de(numeros)}")
    L.append("")
    L.append("LOS ARCHIVOS DE LA DESCARGA DE LA ACREENCIA")
    L.append(
        "  (las palabras que pueden ser un nombre salen enmascaradas: letras = A, números = 9)"
    )
    zips_o = [f for f in inventario_ if f["origen"] in mirar and f["tipo"] == "ZIP"]
    for f in zips_o:
        L.append(f"  {nombre_para_el_chat(f['archivo'], nit)}")
        meses = (
            ", ".join(f"{m}: {rc._miles(v)}" for m, v in sorted(f["meses"].items())) or "sin fecha"
        )
        L.append(
            f"      {rc._miles(f['adentro'])} archivos adentro ({rc._miles(len(f['huellas']))}"
            f" distintos) · vacíos: {rc._miles(f['vacios'])}"
        )
        L.append(
            f"      PDF de facturas reclamadas: {rc._miles(f['factura_reclamada'])}"
            f" · de números fuera de la lista: {rc._miles(f['factura_no_reclamada'])}"
            f" · con otro nombre: {rc._miles(f['otro_nombre'])}"
        )
        L.append(f"      fecha adentro del ZIP: {meses}")
        L.append(
            f"      pendientes por el nombre: {rc._miles(len(f['buscadas']))}"
            f" · con un número parecido en el nombre: {rc._miles(len(f['parecidas']))}"
        )
    sueltos = [f for f in inventario_ if f["origen"] in mirar and f["tipo"] != "ZIP"]
    pdf_sueltos = [f for f in sueltos if f["tipo"] == "PDF"]
    for f in pdf_sueltos:
        if f["factura_reclamada"] or f["factura_no_reclamada"] or f["buscadas"]:
            como = (
                "PDF de una factura reclamada"
                if f["factura_reclamada"]
                else "PDF con forma de factura, de un número que no está en la lista"
                if f["factura_no_reclamada"]
                else "PDF con otro nombre"
            )
            L.append(f"  {nombre_para_el_chat(f['archivo'], nit)}")
            L.append(f"      suelto: {como}")
            L.append(
                f"      vacío: {'sí' if f['vacios'] else 'no'}"
                f" · pendientes por el nombre: {rc._miles(len(f['buscadas']))}"
                f" · se parece al de una pendiente: {'sí' if f['parecidas'] else 'no'}"
            )
    otros = Counter(f["tipo"] for f in sueltos)
    if otros:
        L.append(
            "  los archivos sueltos, por tipo: "
            + " · ".join(f"{t}: {rc._miles(v)}" for t, v in sorted(otros.items()))
        )
    L.append("")
    L.append("LO QUE ESTO NO DICE")
    L.append("  - Que un archivo lleve el número no prueba que sea el soporte de esa factura:")
    L.append("    se abre y se revisa (hojas Por_el_nombre y En_el_texto del Excel).")
    L.append(
        "  - Las páginas escaneadas que no pasaron por el OCR no tienen texto: ahí no se buscó."
    )
    L.append("  - Un número parecido es solo una pista de un error de digitación.")
    L.append(
        "  - No dice si lo hallado se entregó con la acreencia (GC-07) ni si cumple el Anexo 5."
    )
    L.append(
        "  - Que no aparezca nada no prueba que no se envió: pudo ir en papel o en el CD (GC-06)."
    )
    return "\n".join(x.rstrip() for x in L) + "\n"


def exportar(
    carpeta: Path,
    marca: str,
    resumen: str,
    buscadas: list[dict],
    recurso: dict | None,
    resultados: dict[str, dict],
    documentos: dict[int, dict],
    ubicacion: dict[int, list[str]],
    factura_del_documento: dict[int, set[str]],
    cuantas: dict[int, int],
    sin_texto: list[dict],
    inventario_: list[dict],
) -> Path:
    mem = sqlite3.connect(":memory:")
    filas = []
    for f in buscadas:
        x = resultados[f["numero"]]
        filas.append(
            [
                f"{f['prefijo']}-{f['tal_cual']}" if f["prefijo"] else f["tal_cual"],
                f["fecha"],
                (f["fecha_iso"] or "")[:4],
                f["reclamado"],
                rl.en_juego(f, recurso),
                _dijo(recurso, f["numero"]),
                ", ".join(f"origen {o}" for o in x["otro_origen"]),
                len(x["nombre"]),
                " || ".join(_ruta(h["doc"]) for h in x["nombre"][:3]),
                len(x["texto"]),
                " || ".join(
                    f"{' | '.join(ubicacion.get(h['documento'], [])[:1])}, pág. {h['pagina']}"
                    for h in x["texto"][:3]
                ),
                len(x["listas"]),
                ", ".join(f"{p['numero_del_nombre']} ({p['como']})" for p in x["parecidos"]),
                estado(x),
            ]
        )
    consultas = {
        "Pendientes": rl._hoja(
            mem,
            "pendientes",
            [
                "factura",
                "fecha de la factura",
                "año",
                "valor reclamado",
                "en juego",
                "lo que dijo Comparta en el recurso",
                "PDF con su número en otro origen",
                "archivos con su número en el nombre",
                "dónde (los 3 primeros)",
                "páginas que lo nombran (fuera de listas)",
                "dónde (las 3 primeras)",
                "listas que lo nombran",
                "nombres parecidos (posible error de digitación)",
                "estado",
            ],
            filas,
        )
    }
    filas = []
    for f in buscadas:
        for h in resultados[f["numero"]]["nombre"]:
            d = h["doc"]
            filas.append(
                [
                    f["numero"],
                    d["origen"],
                    d["archivo"],
                    d["ruta_interna"],
                    d["nombre"],
                    d["extension"],
                    d["tamano"],
                    "sí" if not d["tamano"] else "no",
                    d.get("paginas"),
                    d.get("fecha_en_zip"),
                    h["que"],
                ]
            )
    consultas["Por_el_nombre"] = rl._hoja(
        mem,
        "nombre",
        [
            "factura buscada",
            "origen",
            "archivo del origen",
            "adentro del ZIP",
            "nombre",
            "extensión",
            "tamaño (bytes)",
            "vacío",
            "páginas",
            "fecha adentro del ZIP",
            "qué es",
        ],
        filas,
    )
    filas = []
    for f in buscadas:
        x = resultados[f["numero"]]
        for h in x["texto"] + [{"documento": d, "lista": True} for d in sorted(x["listas"])]:
            d = documentos.get(h["documento"], {})
            filas.append(
                [
                    f["numero"],
                    " | ".join(ubicacion.get(h["documento"], [])),
                    d.get("nombre"),
                    h.get("pagina"),
                    h.get("metodo"),
                    h.get("clase"),
                    ("sí" if h.get("factura_cerca") else "no") if not h.get("lista") else "",
                    cuantas.get(h["documento"], 0),
                    "sí (resolución, listado o relación)" if h.get("lista") else "no",
                    ", ".join(sorted(factura_del_documento.get(h["documento"], ()))),
                    h.get("contexto", ""),
                ]
            )
    consultas["En_el_texto"] = rl._hoja(
        mem,
        "texto",
        [
            "factura buscada",
            "dónde está el documento (y sus copias)",
            "nombre",
            "página",
            "cómo se leyó",
            "qué es la página (preliminar)",
            "«factura» al lado del número",
            "facturas reclamadas que nombra el documento",
            "es una lista",
            "el documento es el PDF de la factura",
            "el texto alrededor del número",
        ],
        filas,
    )
    filas = [
        [
            p["numero"],
            p["numero_del_nombre"],
            p["como"],
            p["doc"]["origen"],
            _ruta(p["doc"]),
            p["doc"]["tamano"],
        ]
        for f in buscadas
        for p in resultados[f["numero"]]["parecidos"]
    ]
    consultas["Parecidos"] = rl._hoja(
        mem,
        "parecidos",
        [
            "factura buscada",
            "número del nombre",
            "la diferencia",
            "origen",
            "dónde",
            "tamaño (bytes)",
        ],
        filas,
    )
    filas = [
        [
            f["origen"],
            f["archivo"],
            f["tipo"],
            f["tamano"],
            f["adentro"],
            len(f["huellas"]),
            f["pdf"],
            f["factura_reclamada"],
            f["factura_no_reclamada"],
            f["otro_nombre"],
            f["otros"],
            f["vacios"],
            ", ".join(f"{m}: {v}" for m, v in sorted(f["meses"].items())),
            len(f["buscadas"]),
            len(f["parecidas"]),
        ]
        for f in inventario_
    ]
    consultas["Archivos_de_los_origenes"] = rl._hoja(
        mem,
        "archivos",
        [
            "origen",
            "archivo",
            "tipo",
            "tamaño (bytes)",
            "archivos adentro",
            "distintos por la huella",
            "PDF",
            "PDF de factura reclamada",
            "PDF con forma de factura, no reclamada",
            "PDF con otro nombre",
            "otros archivos",
            "vacíos",
            "fecha adentro del ZIP, por mes",
            "facturas buscadas por el nombre",
            "facturas buscadas con un número parecido en el nombre",
        ],
        filas,
    )
    filas = [
        [
            " | ".join(ubicacion.get(d["id"], [])),
            d["nombre"],
            d["paginas"],
            d["sin_texto"],
            ", ".join(sorted(factura_del_documento.get(d["id"], ()))),
        ]
        for d in sorted(sin_texto, key=lambda d: -d["sin_texto"])
    ]
    consultas["Sin_texto"] = rl._hoja(
        mem,
        "sin_texto",
        [
            "dónde está el documento (y sus copias)",
            "nombre",
            "páginas",
            "páginas sin texto (no se pudo buscar)",
            "es el PDF de la factura",
        ],
        filas,
    )
    salida = rc.escribir_excel(mem, carpeta / f"PENDIENTES_BUSQUEDA_{marca}", resumen, consultas)
    mem.close()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  El programa
# ═══════════════════════════════════════════════════════════════════════


def _ubicaciones(con: sqlite3.Connection, documentos: dict[int, dict]) -> dict[int, list[str]]:
    """De cada documento original, dónde están él y sus copias («origen N: archivo →
    adentro»)."""
    archivos = {
        i: (o, r) for i, o, r in con.execute("SELECT id, origen, ruta_relativa FROM archivos")
    }
    salida: dict[int, list[str]] = defaultdict(list)
    for d in sorted(documentos.values(), key=lambda d: d["id"]):
        o, r = archivos.get(d["archivo_id"], (0, "?"))
        salida[d["original"]].append(
            f"origen {o}: {r}" + (f" → {d['ruta_interna']}" if d["ruta_interna"] else "")
        )
    return salida


def _facturas_de_los_documentos(
    con: sqlite3.Connection, rel: dict, documentos: dict[int, dict]
) -> dict[int, set[str]]:
    """De cada documento original, de qué facturas es el PDF (por el nombre de él o de
    sus copias)."""
    por_lugar = {(d["archivo_id"], d["ruta_interna"]): d["original"] for d in documentos.values()}
    salida: dict[int, set[str]] = defaultdict(set)
    for numero, docs in rel["pdf_de"].items():
        for d in docs:
            original = por_lugar.get((d["archivo_id"], d["ruta_interna"]))
            if original is not None:
                salida[original].add(numero)
    return salida


def _clases_de_la_etapa5(con: sqlite3.Connection) -> dict[tuple[int, int], str]:
    if "folios" not in rl._tablas(con):
        return {}
    return {(d, p): c for d, p, c in con.execute("SELECT documento_id, pagina, clase FROM folios")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría: buscar por cualquier nombre y por el texto las facturas que no tienen"
            " un PDF con su número en la descarga de la acreencia (solo lee)."
        )
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--todas",
        action="store_true",
        help="buscar todas las reclamadas sin PDF, no solo las de la glosa 8.1",
    )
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
    avance.decir(
        f"Búsqueda de las facturas pendientes por otros caminos (versión {VERSION}). Solo lee."
    )
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        if "documentos" not in rl._tablas(con):
            avance.decir(
                "[NO SE PUEDE SEGUIR] falta la etapa 2 (PROCESAR_AUDITORIA): sin ella no se"
                " sabe qué hay adentro de cada ZIP ni el texto de las páginas"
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
        if con_81 is None and not a.todas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana, o busque todas las facturas con --todas"
            )
            return 2
        docs = rl.documentos_de_los_origenes(con)
        rel = rl.relacionar(facturas, docs, nit)
        origenes = {n: (r, rl.pista_del_origen(con, n)) for n, r in raices.items()}
        mirar = set(rl.origenes_de_la_acreencia(origenes) or raices)
        buscadas = pendientes(facturas, rel, mirar, con_81, a.todas)
        numeros = {f["numero"] for f in buscadas if len(f["numero"]) >= MIN_CIFRAS}
        reclamadas = {f["numero"] for f in facturas}
        avance.decir(
            f"  {rc._miles(len(facturas))} facturas reclamadas; pendientes: {rc._miles(len(buscadas))}."
        )
        avance.decir("  Buscando su número en el nombre de cada archivo…")
        zips = zips_de_los_origenes(con)
        hallados = por_el_nombre(docs, zips, numeros, nit)
        parecidos_ = parecidos_en_los_nombres(rel, numeros)
        avance.decir("  Buscando su número en el texto de las páginas…")
        documentos = documentos_de_la_base(con)
        texto, cuantas = por_el_texto(con, reclamadas, numeros, _clases_de_la_etapa5(con))
        sin_texto = paginas_sin_texto(con, documentos)
        con_texto = con.execute(
            "SELECT COUNT(DISTINCT documento_id || '/' || pagina) FROM paginas "
            "WHERE texto IS NOT NULL AND length(trim(texto)) >= ?",
            (ls.MIN_CARACTERES,),
        ).fetchone()[0]
        ubicacion = _ubicaciones(con, documentos)
        factura_del_documento = _facturas_de_los_documentos(con, rel, documentos)
    finally:
        con.close()
    resultados = resultado_por_factura(buscadas, rel, mirar, hallados, texto, cuantas, parecidos_)
    inventario_ = inventario(docs, zips, reclamadas, nit, hallados, parecidos_)
    texto_cuentas = {
        "con_texto": con_texto,
        "listas": sum(1 for v in cuantas.values() if v >= LISTA_DESDE),
    }
    resumen = armar_resumen(
        destino,
        buscadas,
        a.todas,
        recurso,
        mirar,
        resultados,
        docs,
        zips,
        texto_cuentas,
        sin_texto,
        inventario_,
        len(rel["sin_reclamar"]),
        nit,
    )
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_PENDIENTES_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    if not a.sin_excel:
        avance.decir("  Armando el Excel…")
        carpeta = destino / rl.CARPETA_SALIDA
        carpeta.mkdir(parents=True, exist_ok=True)
        generados.append(
            exportar(
                carpeta,
                marca,
                resumen,
                buscadas,
                recurso,
                resultados,
                documentos,
                ubicacion,
                factura_del_documento,
                cuantas,
                sin_texto,
                inventario_,
            )
        )
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ls.__file__), ls.VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"Etapa 4, segunda parte: las facturas pendientes, por otros caminos (versión {VERSION})",
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_PENDIENTES (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
