"""Una carpeta por factura con lo que se encontró de ella en la acreencia, el recurso y el
NAS de Comparta, para refutar la glosa 8.1.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). Comparta glosó 1.741 facturas con la causal 8.1: «NO SE
LOGRA EVIDENCIAR SOPORTES QUE VALIDEN LA PRESTACIÓN DEL SERVICIO» (GC-07). Yesid, el
17-12-2026: «lo que sigue es todo lo que evidenciamos lo saquemos en carpetas, ejemplo si
estan soportes de la factura xxxx enfonces se hace una carpeta con estas para poder refutar
lo que llego en la acreencias», con las rutas de la descarga de la acreencia, la del recurso
y la del NAS.

SOLO LEE LOS ORIGINALES (GC-02). Los copia: nunca los mueve, ni los cambia, ni los
renombra. Lo de adentro de un ZIP se saca a la carpeta sin tocar el ZIP. Nada se
sobrescribe: cada corrida va en su propia carpeta, con la fecha y la hora.

QUÉ HACE, de cada glosada (con --todas, de cada factura reclamada):
1. Reúne lo que lleva su número en los orígenes de la evidencia. Son los que traen el FUPD
   (la acreencia) y el FUPRR (el recurso), y el NAS de Comparta; con --origen se escogen
   otros. Reúne:
   - sus PDF: los que llevan su número en el nombre o en su carpeta, con la forma de la
     acreencia (D07_804006936_139632.pdf) o con otra;
   - los demás archivos con su número en el nombre o en su carpeta;
   - las páginas de otros PDF que la nombran en su texto, sin las de las listas (las que
     nombran 20 facturas o más);
   - en el NAS, los renglones de las hojas de cálculo y de los correos que la nombran, de lo
     que ya leyó QUE_TRAE_EL_ORIGEN;
   - en el NAS, lo que dicen las hojas de radicación de Comparta, como en el cruce de
     RADICACION_DE_COMPARTA_AUDITORIA: los renglones con el NIT de la Clínica, con la fecha
     de radicación, la de recepción y el consecutivo. Los renglones con el mismo número y
     el NIT de otra IPS no son de esta factura: no van en la carpeta, solo se cuentan (el
     17-12-2026 eran 62.030 de 77.481). Una fecha de corte (una columna con casi todas sus
     fechas el día 1 del mes) va aparte y no cuenta como radicación. Con --conciliacion,
     también la fecha que anotó la Clínica en su hoja ESCANER.
2. Le arma una carpeta en
   10_INFORMES_POR_FACTURA\\EVIDENCIA_POR_FACTURA_<fecha>\\<grupo>\\<factura>, con:
   - la copia de cada PDF distinto y de cada archivo con su número, una sola vez aunque esté
     repetido en varios lugares;
   - las páginas de los otros PDF que la nombran, sacadas a un PDF aparte;
   - 00_FICHA_<factura>.txt, que dice de dónde sale cada archivo, con su huella SHA-256 (el
     camino a la fuente para el apoderado, GC-03), qué trae cada PDF página por página, la
     radicación de Comparta, los renglones de las hojas de cálculo, lo reclamado, lo que
     está en juego y lo que dijo Comparta en el recurso.
3. El grupo de la carpeta se saca como en GLOSADAS_SOPORTES, pero con los PDF de la carpeta:
   A con soportes de la atención, B solo papeles administrativos, C solo la factura, D sin
   PDF (con otra evidencia), E nada que se reconozca y F sin leer.

Una factura sin nada en esos orígenes no tiene carpeta, y el índice lo dice (GC-06).

QUÉ ENTREGA:
- las carpetas;
- `INDICE_DE_EVIDENCIA_POR_FACTURA_<fecha>.xlsx` en 10_INFORMES_POR_FACTURA, una fila por
  factura;
- `RESUMEN_PARA_EL_CHAT_EVIDENCIA_<fecha>.txt` en 00_CONTROL_Y_BITACORA, solo con cifras.

LO QUE NO DICE (GC-06 y GC-07):
- Que un soporte esté en la descarga de la acreencia o del recurso dice que se presentó en
  ese trámite. Que esté en el NAS dice que Comparta lo tenía. No dice si es el que pide el
  Anexo Técnico 5 para ese servicio: eso se revisa a mano.
- La fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban con
  ella.
- La clase de cada página sale de palabras clave y es preliminar.
- Si a QUE_TRAE_EL_ORIGEN le faltan hojas por leer, el resumen y cada ficha lo dicen: puede
  haber más renglones.

CÓMO SE CORRE (en el PC del motor, en PowerShell, sesión normal, sin administrador):
    .\\tools\\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\\AUDITORIA_GUANE_COMPARTA_2026"
Con --piloto arma solo una, la glosada con más plata en juego que tiene archivos y
radicación, y dice cuánto se copiaría con todas (G-31). Con --solo <factura> arma solo esa.
Con --sin-copiar dice cuánto copiaría, sin copiar nada. Con --conciliacion "<ruta de
CONCILIACION GUANE.xlsx>" pone en cada ficha la fecha de la hoja ESCANER de la Clínica.
Volver a leer los renglones de las hojas de radicación toma unos 8 minutos (lo que tardó el
cruce el 17-12-2026).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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
import radicacion_comparta as rd  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-17.2"

CARPETA = "10_INFORMES_POR_FACTURA"
TOPE_MB = 500  # un archivo más grande no se copia: la ficha dice dónde está
LARGO_DEL_NOMBRE = 90  # letras del nombre de un archivo en la carpeta (Windows y sus 260)
RENGLONES_EN_LA_FICHA = 15
BLOQUE = 8 * 1024 * 1024

# Cómo se llama en la carpeta lo que sale de cada origen.
ACREENCIA = "ACREENCIA"
RECURSO = "RECURSO"
NAS = "NAS_COMPARTA"
QUE_ES = {ACREENCIA: "la acreencia", RECURSO: "el recurso", NAS: "el NAS de Comparta"}
_ORDEN_DE_ORIGEN = {ACREENCIA: 0, RECURSO: 1, NAS: 2}

# Lo que va en la carpeta.
PDF = "su PDF"
OTRO = "otro archivo con su número"
PAGINAS = "páginas de otro PDF que la nombran"

_NO_VA_EN_UN_NOMBRE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


# ═══════════════════════════════════════════════════════════════════════
#  Los orígenes de la evidencia
# ═══════════════════════════════════════════════════════════════════════


def etiquetas_de_los_origenes(con: sqlite3.Connection, raices: dict[int, Path]) -> dict[int, str]:
    """La etiqueta de cada origen por lo que trae: ACREENCIA (el FUPD), RECURSO (el FUPRR),
    NAS_COMPARTA (lo que se bajó del NAS) u ORIGEN_<n>."""
    salida = {}
    for n, raiz in raices.items():
        pista = rl.pista_del_origen(con, n)
        if rl.es_del_nas(raiz):
            salida[n] = NAS
        elif "FUPD" in pista:
            salida[n] = ACREENCIA
        elif "FUPRR" in pista:
            salida[n] = RECURSO
        else:
            salida[n] = f"ORIGEN_{n}"
    return salida


def _que_es(etiqueta: str) -> str:
    return QUE_ES.get(etiqueta, etiqueta.replace("_", " ").lower())


# ═══════════════════════════════════════════════════════════════════════
#  Lo que hay de cada factura
# ═══════════════════════════════════════════════════════════════════════


def _vacio() -> dict:
    return {
        "pdf": [],
        "vacios": [],
        "otros": [],
        "paginas": [],
        "hojas": [],
        "listas": set(),
        "radicacion": {"clinica": [], "sin_nit": [], "otra": []},
    }


def tiene_evidencia(plan: list[dict], x: dict) -> bool:
    """Si la factura lleva carpeta: algo que copiar, un renglón de una hoja de cálculo o un
    renglón de radicación de la Clínica o sin NIT. Los renglones de otra IPS no cuentan."""
    rad = x["radicacion"]
    return bool(plan or x["hojas"] or rad["clinica"] or rad["sin_nit"])


def escoger_piloto(
    elegidas: list[dict], planes: dict[str, list[dict]], hay: dict[str, dict], en_juego
) -> list[dict]:
    """La glosada del piloto (G-31): la de más plata en juego entre las que tienen archivos
    que copiar y renglones de radicación con el NIT de la Clínica, para ver las dos cosas;
    si no hay ninguna así, entre las que tienen algo."""
    con_algo = [f for f in elegidas if tiene_evidencia(planes[f["numero"]], hay[f["numero"]])]
    completas = [
        f for f in con_algo if planes[f["numero"]] and hay[f["numero"]]["radicacion"]["clinica"]
    ]
    return sorted(completas or con_algo, key=lambda f: (-en_juego(f), f["numero"]))[:1]


def proyectar(
    elegidas: list[dict], planes: dict[str, list[dict]], hay: dict[str, dict], tope: int
) -> dict:
    """Lo que se copiaría si se arman todas, sin copiar nada: cuántas carpetas, cuántos
    archivos y cuántos bytes (sin las páginas sueltas, que se saben al sacarlas)."""
    con_algo = [f for f in elegidas if tiene_evidencia(planes[f["numero"]], hay[f["numero"]])]
    cosas = [c for f in con_algo for c in planes[f["numero"]]]
    enteros = [c["doc"].get("tamano") or 0 for c in cosas if c["que"] != PAGINAS]
    return {
        "facturas": len(elegidas),
        "carpetas": len(con_algo),
        "archivos": len(cosas),
        "bytes": sum(t for t in enteros if t <= tope),
        "grandes": sum(1 for t in enteros if t > tope),
    }


def reunir(
    con: sqlite3.Connection,
    facturas: list[dict],
    info: dict[int, dict],
    docs: list[dict],
    zips: list[dict],
    hojas: dict[int, dict],
    origenes: set[int],
    nit: str,
    radicacion: list[dict] | None = None,
) -> dict[str, dict]:
    """De cada factura reclamada, lo que lleva su número en esos orígenes. El texto de las
    páginas se busca una sola vez para todos. `radicacion` son los renglones de las hojas de
    radicación de Comparta (`radicacion_comparta.renglones_de_radicacion`), ya separados por
    el NIT: van aparte, y no se repiten entre los renglones de las hojas de cálculo."""
    reclamadas = {f["numero"] for f in facturas}
    buscados = {n for n in reclamadas if len(n) >= bp.MIN_CIFRAS}
    r: dict[str, dict] = {n: _vacio() for n in reclamadas}
    ya_en_la_radicacion: set[tuple] = set()
    for numero, lados in rd.por_factura(radicacion or []).items():
        if numero in r:
            r[numero]["radicacion"] = lados
    for e in radicacion or []:
        ya_en_la_radicacion.add((e["clave"], e["hoja"], int(e["renglon"]), str(e["numero"])))
    clave_a_id = {(d["archivo_id"], d["ruta_interna"]): i for i, d in info.items()}
    de_aqui = [d for d in docs if d["origen"] in origenes]
    zips_de_aqui = [z for z in zips if z["origen"] in origenes]
    # Por el nombre (o por la carpeta de adentro del ZIP).
    for h in bp.por_el_nombre(de_aqui, zips_de_aqui, buscados, nit):
        d = h["doc"]
        i = clave_a_id.get((d["archivo_id"], d["ruta_interna"]))
        x = r[h["numero"]]
        if not d.get("tamano"):
            x["vacios"].append(d)  # 0 bytes: lleva el nombre, pero no trae nada
        elif d["extension"] == "pdf" and i is not None:
            if i not in x["pdf"]:
                x["pdf"].append(i)
        else:
            x["otros"].append(h)
    # Por el texto de las páginas: se guarda una sola vez por contenido, en el original.
    originales = {d["original"] for d in info.values() if d["origen"] in origenes}
    paginas, cuantas = bp.por_el_texto(con, reclamadas, buscados, bp._clases_de_la_etapa5(con))
    for p in paginas:
        if p["documento"] not in originales:
            continue
        if cuantas.get(p["documento"], 0) >= bp.LISTA_DESDE:
            r[p["numero"]]["listas"].add(p["documento"])
        else:
            r[p["numero"]]["paginas"].append(p)
    # En las hojas de cálculo y los correos (lo que leyó QUE_TRAE_EL_ORIGEN).
    vistos: set[tuple] = set()
    for i, hoja in hojas.items():
        columnas = {(h["hoja"], int(c)): x for h in hoja["hojas"] for c, x in h["columnas"].items()}
        del_documento = qo._clave(info[i])
        for numero, nombre_hoja, renglon, col, valor, texto in hoja["hallados"]:
            clave = (info[i]["sha256"] or i, numero, nombre_hoja, renglon, col)
            if clave in vistos or numero not in r:
                continue
            vistos.add(clave)
            if (del_documento, nombre_hoja, int(renglon), str(numero)) in ya_en_la_radicacion:
                continue  # va en la radicación; o es de otra IPS, y entonces no va

            x = columnas.get((nombre_hoja, col), {})
            clase = x.get("clase", lh.OTRA)
            if info[i]["extension"] in ("eml", "docx", "json", "xml"):
                clase = lh.DE_FACTURAS
            if clase == lh.DE_PLATA:
                continue  # un valor de plata que se escribe igual que la factura
            r[numero]["hojas"].append(
                {
                    "documento": i,
                    "hoja": nombre_hoja,
                    "renglon": renglon,
                    "columna": x.get("titulo") or x.get("letra") or lh.indice_a_letra(col),
                    "clase": clase,
                    "valor": valor,
                    "texto": texto,
                }
            )
    return r


def _nombre_para_la_carpeta(texto: str, largo: int = LARGO_DEL_NOMBRE) -> str:
    """Un nombre que Windows acepta, sin pasar de `largo` letras, con su extensión."""
    limpio = _NO_VA_EN_UN_NOMBRE.sub("_", texto).strip(" .") or "archivo"
    if len(limpio) <= largo:
        return limpio
    base, punto, ext = limpio.rpartition(".")
    if punto and 0 < len(ext) <= 6:
        return base[: largo - len(ext) - 1].rstrip(" .") + "." + ext
    return limpio[:largo].rstrip(" .")


def _rango(paginas: list[int]) -> str:
    """[3, 4, 5, 8] → «3-5_8»."""
    partes, inicio, previo = [], None, None
    for p in sorted(set(paginas)) + [None]:
        if inicio is not None and (p is None or p != previo + 1):
            partes.append(str(inicio) if inicio == previo else f"{inicio}-{previo}")
            inicio = None
        if p is not None and inicio is None:
            inicio = p
        previo = p
    return "_".join(partes)


def _ruta(d: dict) -> str:
    return d["archivo"] + (f" → {d['ruta_interna']}" if d["ruta_interna"] else "")


def armar_plan(
    x: dict, info: dict[int, dict], etiquetas: dict[int, str], copias: dict[int, list[int]]
) -> list[dict]:
    """Lo que va en la carpeta de una factura, en orden: sus PDF (primero los de la
    acreencia, luego los del recurso y los del NAS), los otros archivos con su número y las
    páginas de otros PDF que la nombran. Lo que tiene la misma huella va una sola vez."""
    plan: list[dict] = []
    puestos: set = set()

    def orden_de(i: int) -> tuple:
        d = info[i]
        return (_ORDEN_DE_ORIGEN.get(etiquetas.get(d["origen"], ""), 9), d["origen"], _ruta(d))

    for i in sorted(x["pdf"], key=orden_de):
        original = info[i]["original"]
        if original in puestos:
            continue
        puestos.add(original)
        plan.append(
            {
                "que": PDF,
                "doc": info[i],
                "original": original,
                "copias": [info[c] for c in copias.get(original, []) if c != i],
            }
        )
    for h in sorted(x["otros"], key=lambda h: (h["doc"]["origen"], _ruta(h["doc"]))):
        d = h["doc"]
        clave = d.get("sha256") or (d["archivo_id"], d["ruta_interna"])
        if clave in puestos:
            continue
        puestos.add(clave)
        plan.append({"que": OTRO, "doc": d, "como": h["que"], "copias": []})
    por_documento: dict[int, list[dict]] = defaultdict(list)
    for p in x["paginas"]:
        if p["documento"] not in puestos:
            por_documento[p["documento"]].append(p)
    for original, ps in sorted(por_documento.items()):
        donde = sorted(copias.get(original, []), key=orden_de)
        if not donde:
            continue
        plan.append(
            {
                "que": PAGINAS,
                "doc": info[donde[0]],
                "original": original,
                "paginas": sorted({p["pagina"] for p in ps}),
                "contexto": ps[0]["contexto"],
                "clases": sorted({p["clase"] for p in ps if p["clase"]}),
                "copias": [info[c] for c in donde[1:]],
            }
        )
    return plan


def nombres_en_la_carpeta(plan: list[dict], etiquetas: dict[int, str]) -> None:
    """Le pone a cada cosa del plan su nombre en la carpeta: el número, de qué origen sale
    y el nombre que tenía («01_ACREENCIA__D07_804006936_139632.pdf»)."""
    usados: set[str] = set()
    for k, cosa in enumerate(plan, 1):
        d = cosa["doc"]
        etiqueta = etiquetas.get(d["origen"], f"ORIGEN_{d['origen']}")
        base = rc._base_del_nombre((d["ruta_interna"] or d["archivo"]).split("!/")[-1])
        if cosa["que"] == PAGINAS:
            sin_ext = base.rsplit(".", 1)[0] if "." in base else base
            base = f"PAGINAS_{_rango(cosa['paginas'])}__{sin_ext}.pdf"
        nombre = _nombre_para_la_carpeta(f"{k:02d}_{etiqueta}__{base}")
        n = 2
        while nombre.lower() in usados:
            nombre = _nombre_para_la_carpeta(f"{k:02d}_{n}_{etiqueta}__{base}")
            n += 1
        usados.add(nombre.lower())
        cosa["nombre"] = nombre
        cosa["etiqueta"] = etiqueta


# ═══════════════════════════════════════════════════════════════════════
#  Copiar
# ═══════════════════════════════════════════════════════════════════════


def _leer_entero(raices: dict[int, Path], d: dict) -> bytes:
    lector = ls.Lector(raices)
    try:
        return lector.leer(d["origen"], d["archivo"], d["ruta_interna"])
    finally:
        lector.cerrar()


def _huella_del_archivo(ruta: Path) -> tuple[int, str]:
    huella = hashlib.sha256()
    total = 0
    with open(ruta, "rb") as f:  # solo lectura
        while bloque := f.read(BLOQUE):
            huella.update(bloque)
            total += len(bloque)
    return total, huella.hexdigest()


def copiar_entero(raices: dict[int, Path], d: dict, destino: Path) -> tuple[int, str]:
    """Copia un archivo del origen a `destino`, sin pisar nada, y devuelve (bytes, huella
    SHA-256) de la copia, leída otra vez del disco: así se comprueba lo que quedó escrito. Lo
    de adentro de un ZIP se lee por partes, sin sacarlo al disco ni tocar el ZIP."""
    ruta = rc.ruta_para_abrir(raices[d["origen"]], d["archivo"])
    interno = d["ruta_interna"]
    with open(destino, "xb") as salida:
        if interno and "!/" in interno:  # de un ZIP de adentro de otro ZIP: en memoria
            salida.write(_leer_entero(raices, d))
        elif interno:
            with zipfile.ZipFile(ruta) as zf, zf.open(interno) as f:
                while bloque := f.read(BLOQUE):
                    salida.write(bloque)
        else:
            with open(ruta, "rb") as f:  # solo lectura
                while bloque := f.read(BLOQUE):
                    salida.write(bloque)
    return _huella_del_archivo(destino)


def sacar_paginas(datos: bytes, paginas: list[int]) -> tuple[bytes, list[int]]:
    """Un PDF nuevo con solo esas páginas (contadas desde 1) del PDF de `datos`, y las que
    sí se sacaron. El PDF de origen no se toca."""
    fitz = rc._pymupdf()
    if fitz is None:
        raise RuntimeError("no está PyMuPDF para sacar las páginas")
    puestas: list[int] = []
    with fitz.open(stream=datos, filetype="pdf") as fuente:
        nuevo = fitz.open()
        try:
            for p in paginas:
                if 1 <= p <= fuente.page_count:
                    nuevo.insert_pdf(fuente, from_page=p - 1, to_page=p - 1)
                    puestas.append(p)
            return (nuevo.tobytes() if puestas else b""), puestas
        finally:
            nuevo.close()


def copiar_plan(
    raices: dict[int, Path], plan: list[dict], carpeta: Path, tope: int, sin_copiar: bool
) -> None:
    """Copia lo del plan a la carpeta. A cada cosa le anota los bytes, la huella y, si no
    se copió, por qué."""
    if not sin_copiar:
        carpeta.mkdir(parents=True, exist_ok=True)
    for cosa in plan:
        d = cosa["doc"]
        cosa.update(bytes=0, huella="", error="")
        if cosa["que"] != PAGINAS and (d.get("tamano") or 0) > tope:
            cosa["error"] = (
                f"no se copió: pesa {rc._gb(d['tamano'])} GB (más de {tope // 1024**2} MB)"
            )
            continue
        if sin_copiar:
            cosa["bytes"] = (d.get("tamano") or 0) if cosa["que"] != PAGINAS else 0
            continue
        destino = carpeta / cosa["nombre"]
        try:
            if cosa["que"] == PAGINAS:
                datos, puestas = sacar_paginas(_leer_entero(raices, d), cosa["paginas"])
                if not puestas:
                    cosa["error"] = "no se pudieron sacar sus páginas"
                    continue
                cosa["paginas"] = puestas
                with open(destino, "xb") as f:
                    f.write(datos)
                cosa["bytes"], cosa["huella"] = len(datos), hashlib.sha256(datos).hexdigest()
            else:
                cosa["bytes"], cosa["huella"] = copiar_entero(raices, d, destino)
                if d.get("sha256") and cosa["huella"] != d["sha256"]:
                    cosa["error"] = "la copia no tiene la misma huella del original: revisar"
        except Exception as e:  # noqa: BLE001 — dañado, movido o con clave: se dice y sigue
            cosa["error"] = f"no se pudo copiar ({type(e).__name__}): {e}"[:200]
            try:
                destino.unlink()
            except OSError:
                pass  # adorno: si no quedó nada a medias, no hay qué borrar


# ═══════════════════════════════════════════════════════════════════════
#  La ficha de cada factura
# ═══════════════════════════════════════════════════════════════════════


def _plata(n: int) -> str:
    return "$" + rc._miles(n)


_ES_HUELLA = re.compile(r"[0-9a-f]{64}")


def _fechas(fechas: list[dt.date]) -> str:
    return " · ".join(f"{d:%d/%m/%Y}" for d in fechas)


def radicacion_de(x: dict, del_escaner: list[tuple] | None, con_escaner: bool) -> dict:
    """Lo que dicen de una factura las hojas de radicación de Comparta (solo sus renglones
    con el NIT de la Clínica dan fechas) y, con el libro de conciliación, su hoja ESCANER."""
    clinica = x["radicacion"]["clinica"]
    radicaciones = sorted({e["radicacion"] for e in clinica if e["radicacion"]})
    recepciones = sorted({e["recepcion"] for e in clinica if e["recepcion"]})
    return {
        "estado": rd.estado_de(x["radicacion"]),
        "radicaciones": radicaciones,
        "recepciones": recepciones,
        "consecutivos": sorted({e["consecutivo"] for e in clinica if e["consecutivo"]}),
        "cortes": sorted({e["corte"] for e in clinica if e.get("corte")}),
        "escaner": rd.frente_al_escaner(radicaciones, del_escaner) if con_escaner else None,
        "escaner_recepcion": (
            rd.frente_al_escaner(recepciones, del_escaner) if con_escaner else None
        ),
        "de_otra_ips": len(x["radicacion"]["otra"]),
    }


def _la_radicacion(rad: dict, x: dict) -> list[str]:
    """La parte de la ficha con la radicación de Comparta."""
    L = ["LA RADICACIÓN, SEGÚN LAS HOJAS DE COMPARTA (en el NAS; no se copian)"]
    L.append(f"  lo que dicen: {rad['estado']}")
    if rad["estado"] == rd.NO_APARECE:
        L.append("  (eso no prueba que no se radicó: puede estar en una hoja sin títulos, en una")
        L.append("  que falta leer o en un archivo que no se bajó; GC-06)")
    if rad["radicaciones"]:
        L.append(f"  fecha de radicación: {_fechas(rad['radicaciones'])}")
    if rad["recepciones"]:
        L.append(f"  fecha de recepción: {_fechas(rad['recepciones'])}")
    if rad["consecutivos"]:
        L.append(f"  consecutivo de radicación: {' · '.join(rad['consecutivos'])}")
    if rad["cortes"]:
        L.append(f"  fecha de corte de un informe de Comparta: {_fechas(rad['cortes'])}")
        L.append("    (su columna trae casi todas las fechas el día 1 del mes: no es el día en que")
        L.append("    se radicó, y no cuenta como radicación)")
    esc = rad["escaner"]
    if esc is not None:
        if esc["estado"] == rd.NO_ESTA:
            L.append("  en la hoja ESCANER de la Clínica: no está")
        elif esc["estado"] == rd.SIN_FECHA_ESC:
            L.append(f"  en la hoja ESCANER de la Clínica: sin fecha ({esc['texto']})")
        else:
            L.append(f"  en la hoja ESCANER de la Clínica: {esc['texto']}")
            if rad["radicaciones"]:
                L.append(f"    frente a la radicación de Comparta: {rd._dias(esc)}")
            if rad["recepciones"]:
                L.append(
                    f"    frente a la recepción de Comparta: {rd._dias(rad['escaner_recepcion'])}"
                )
    for titulo, renglones in (
        ("renglones con el NIT de la Clínica", x["radicacion"]["clinica"]),
        (
            "renglones sin NIT (pueden ser de otra IPS con el mismo número: revisar)",
            x["radicacion"]["sin_nit"],
        ),
    ):
        if not renglones:
            continue
        L.append(f"  {titulo}: {len(renglones)}")
        for e in renglones[:RENGLONES_EN_LA_FICHA]:
            L.append(f"  - {e['archivo']} › {e['hoja']} › renglón {e['renglon']}")
            if e["texto"]:
                L.append(f"      {e['texto']}")
            if _ES_HUELLA.fullmatch(e["clave"] or ""):
                L.append(f"      huella SHA-256 del archivo de Comparta: {e['clave']}")
        if len(renglones) > RENGLONES_EN_LA_FICHA:
            L.append(f"  … y {len(renglones) - RENGLONES_EN_LA_FICHA} renglones más")
    if rad["de_otra_ips"]:
        L.append(
            f"  renglones con el mismo número y el NIT de otra IPS: {rc._miles(rad['de_otra_ips'])}"
        )
        L.append("  (no son de esta factura: no se muestran)")
    L.append("")
    return L


def ficha(
    f: dict,
    fila: dict,
    plan: list[dict],
    x: dict,
    resumen_pdf: dict | None,
    info: dict[int, dict],
    etiquetas: dict[int, str],
    aviso: list[str] | None = None,
) -> str:
    """El texto de 00_FICHA_<factura>.txt. `aviso`: lo que le faltaba al bloque 3."""
    L: list[str] = []
    L.append(f"FACTURA {ls._factura(f)} · CARPETA DE EVIDENCIA (versión {VERSION})")
    L.append(
        f"Hecha el {dt.datetime.now():%d-%m-%Y %H:%M}. Se copió de los orígenes: los originales"
        " no se tocaron (GC-02)."
    )
    L.append("")
    L.append("LA FACTURA")
    L.append(
        f"  fecha: {f['fecha'] or '(sin fecha)'} · reclamado: {_plata(f['reclamado'] or 0)}"
        f" · en juego: {_plata(fila['en_juego'])}"
    )
    L.append(f"  con la glosa 8.1: {'sí' if fila['con_81'] else 'no'}")
    if fila["dijo"]:
        L.append(f"  lo que dijo Comparta en el recurso: {fila['dijo']}")
    if fila["grupo_oficial"]:
        L.append(f"  grupo en GLOSADAS_SOPORTES (sin el NAS): {fila['grupo_oficial']}")
    L.append(f"  lo que trae esta carpeta: {gs.NOMBRE.get(fila['letra'], fila['letra'])}")
    L.append("")
    L.append("LO QUE TRAEN SUS PDF (preliminar: la clase de cada página sale de palabras clave)")
    if resumen_pdf and resumen_pdf["leidas"]:
        L.append("  " + " · ".join(f"{p}: {r}" for p, r in resumen_pdf["respuestas"].items() if r))
        L.append(f"  qué hay y en qué página: {resumen_pdf['tipos'] or '(nada que se reconozca)'}")
        if resumen_pdf["por_mirar"]:
            L.append(
                f"  páginas por mirar a mano (sin clase, ilegibles o sin leer):"
                f" {resumen_pdf['por_mirar']}"
            )
    elif x["pdf"]:
        L.append("  Sus PDF no se han leído: se corre LEER_SOPORTES_AUDITORIA.cmd.")
    else:
        L.append("  No hay un PDF con su número en estos orígenes.")
    L.append("  (Los «PDF 1, PDF 2…» van en el orden de los PDF de abajo.)")
    L.append("")
    L.append("LOS ARCHIVOS DE ESTA CARPETA")
    n_pdf = 0
    for cosa in plan:
        d = cosa["doc"]
        if cosa["que"] == PDF:
            n_pdf += 1
            titulo = f"PDF {n_pdf}"
        elif cosa["que"] == PAGINAS:
            titulo = "páginas sueltas"
        else:
            titulo = cosa.get("como", OTRO)
        estado = cosa["error"] or f"{rc._miles(cosa['bytes'])} bytes"
        L.append(f"  {cosa['nombre']}  ({titulo}; {estado})")
        L.append(f"     de: origen {d['origen']} ({_que_es(cosa['etiqueta'])}): {_ruta(d)}")
        if cosa["que"] == PAGINAS:
            L.append(
                "     páginas que la nombran: "
                + ", ".join(str(p) for p in cosa["paginas"])
                + (f" ({', '.join(cosa['clases'])})" if cosa.get("clases") else "")
            )
            L.append(f"     lo que dice cerca del número: «{cosa['contexto']}»")
        for c in cosa.get("copias", [])[:5]:
            L.append(
                f"     la misma, idéntica, también en: origen {c['origen']}"
                f" ({_que_es(etiquetas.get(c['origen'], ''))}): {_ruta(c)}"
            )
        if len(cosa.get("copias", [])) > 5:
            L.append(f"     … y {len(cosa['copias']) - 5} copias idénticas más")
        if cosa["huella"]:
            L.append(f"     huella SHA-256 de la copia: {cosa['huella']}")
    for d in x["vacios"]:
        L.append(f"  (vacío, 0 bytes: no se copió) origen {d['origen']}: {_ruta(d)}")
    if not plan and not x["vacios"]:
        L.append("  (ninguno)")
    L.append("")
    if fila.get("rad") is not None:
        L.extend(_la_radicacion(fila["rad"], x))
    if x["hojas"]:
        L.append("EN LAS HOJAS DE CÁLCULO Y LOS CORREOS (no se copian: están en el bloque 3)")
        hojas = sorted(
            x["hojas"],
            key=lambda e: (e["clase"] != lh.DE_FACTURAS, _ruta(info[e["documento"]]), e["renglon"]),
        )
        for e in hojas[:RENGLONES_EN_LA_FICHA]:
            L.append(
                f"  - {_ruta(info[e['documento']])} › {e['hoja']} › renglón {e['renglon']}"
                f" › columna «{e['columna']}»"
            )
            if e["texto"]:
                L.append(f"      {e['texto']}")
        if len(hojas) > RENGLONES_EN_LA_FICHA:
            L.append(f"  … y {len(hojas) - RENGLONES_EN_LA_FICHA} renglones más")
        L.append("  (aquí no se mira el NIT: un renglón puede ser de otra IPS con el mismo número)")
        L.append("")
    if x["listas"]:
        L.append(
            f"LISTAS QUE LA NOMBRAN (resolución, listados: 20 facturas o más): {len(x['listas'])}"
        )
        L.append("")
    L.append("LO QUE ESTO NO DICE (GC-06 y GC-07)")
    L.append("  - Que un archivo esté en la descarga de la acreencia o del recurso dice que se")
    L.append("    presentó en ese trámite; que esté en el NAS dice que Comparta lo tenía.")
    L.append("  - No dice si el soporte es el que pide el Anexo Técnico 5 para ese servicio:")
    L.append("    eso se revisa a mano, página por página.")
    if fila.get("rad") is not None:
        L.append("  - La fecha de radicación dice cuándo recibió Comparta la factura, no qué")
        L.append("    soportes iban con ella.")
    L.append("  - La clase de cada página es preliminar.")
    for k, linea in enumerate(aviso or []):
        L.append(f"  {'-' if k == 0 else ' '} {linea}")
    return "\n".join(L) + "\n"


# ═══════════════════════════════════════════════════════════════════════
#  El índice y el resumen para el chat
# ═══════════════════════════════════════════════════════════════════════


TITULOS = [
    "lo que trae la carpeta",
    "factura",
    "con la 8.1",
    "grupo en GLOSADAS_SOPORTES (sin el NAS)",
    "fecha de la factura",
    "reclamado",
    "en juego",
    "lo que dijo Comparta en el recurso",
    "radicación, según las hojas de Comparta",
    "fecha de radicación de Comparta",
    "consecutivo de radicación",
    "fecha de recepción de Comparta",
    "fecha de corte de un informe (día 1 del mes; no es la radicación)",
    "fecha de la hoja ESCANER (Clínica)",
    "ESCANER frente a la radicación",
    "renglones de otra IPS con el mismo número (no van)",
    "carpeta",
    "PDF copiados",
    "páginas sueltas de otros PDF",
    "otros archivos copiados",
    "bytes copiados",
    "no se copiaron",
    "trae factura",
    "trae detalle de cargos",
    "trae registros clínicos",
    "trae autorización",
    "trae orden o fórmula",
    "trae resultados de apoyo diagnóstico",
    "qué hay y en qué página (preliminar)",
    "renglones de hojas de cálculo y correos que la nombran",
    "listas que la nombran",
]


def _de_la_radicacion(rad: dict | None) -> list:
    """Las columnas de la radicación en el índice (vacías si no se usó el NAS)."""
    if rad is None:
        return ["", "", "", "", "", "", "", ""]
    esc = rad["escaner"]
    return [
        rad["estado"],
        _fechas(rad["radicaciones"]),
        " · ".join(rad["consecutivos"]),
        _fechas(rad["recepciones"]),
        _fechas(rad["cortes"]),
        "" if esc is None else esc["texto"] or esc["estado"],
        "" if esc is None else rd._dias(esc),
        rad["de_otra_ips"],
    ]


def _valores(fila: dict) -> list:
    r = fila["resumen_pdf"] or {}
    respuestas = r.get("respuestas") or {}
    return [
        gs.NOMBRE.get(fila["letra"], fila["letra"])
        if fila["carpeta"]
        else "sin carpeta: no hay nada",
        fila["factura"],
        "sí" if fila["con_81"] else "no",
        fila["grupo_oficial"],
        fila["fecha"],
        fila["reclamado"],
        fila["en_juego"],
        fila["dijo"],
        *_de_la_radicacion(fila.get("rad")),
        fila["carpeta"],
        fila["n_pdf"],
        fila["n_paginas"],
        fila["n_otros"],
        fila["bytes"],
        fila["errores"],
        *(respuestas.get(p, "") for p, _c in ls.PREGUNTAS[:6]),
        r.get("tipos", ""),
        fila["n_hojas"],
        fila["n_listas"],
    ]


def _radicadas(ys: list[dict]) -> int:
    return sum(1 for y in ys if y.get("rad") and y["rad"]["estado"] == rd.RADICADA)


def _lo_de_la_radicacion(filas: list[dict], glosadas: list[dict]) -> list[str]:
    """La parte del resumen con la radicación de las glosadas (solo cifras)."""
    L = ["LA RADICACIÓN DE LAS GLOSADAS, SEGÚN LAS HOJAS DE COMPARTA"]
    L.append(f"  {'lo que dicen':<40}{'glosadas':>9}  {'en juego':>14}")
    por_estado: dict[str, list[dict]] = defaultdict(list)
    for x in glosadas:
        por_estado[x["rad"]["estado"]].append(x)
    for estado in rd.ESTADOS:
        ys = por_estado.get(estado)
        if ys:
            L.append(
                f"  {estado[:39]:<40}{rc._miles(len(ys)):>9}"
                f"  {_plata(sum(y['en_juego'] for y in ys)):>14}"
            )
    esc = Counter(x["rad"]["escaner"]["estado"] for x in glosadas if x["rad"]["escaner"])
    if esc:
        L.extend(
            qo._envolver(
                "  la hoja ESCANER frente a la radicación: ",
                [f"{e}: {rc._miles(esc[e])}" for e in rd.FRENTE if esc[e]],
            )
        )
    otra = sum(x["rad"]["de_otra_ips"] for x in filas)
    L.append(
        f"  renglones de otra IPS con el mismo número (no van en las carpetas): {rc._miles(otra)}"
    )
    L.append("")
    return L


def armar_resumen(
    filas: list[dict],
    etiquetas: dict[int, str],
    raices: dict[int, Path],
    raiz: str,
    sin_copiar: bool,
    aviso: list[str] | None = None,
    proyeccion: dict | None = None,
    tope: int = TOPE_MB * 1024**2,
) -> str:
    L: list[str] = []
    L.append(f"CARPETAS DE EVIDENCIA POR FACTURA (versión {VERSION})")
    L.append(
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}. Se copió de los orígenes: los originales no"
        " se tocaron (GC-02)."
    )
    if sin_copiar:
        L.append("  CON --sin-copiar: no se copió nada; las cifras dicen lo que se copiaría.")
    L.append(
        "ORÍGENES: "
        + " · ".join(
            f"{n} ({_que_es(e)})" for n, e in sorted(etiquetas.items(), key=lambda kv: kv[0])
        )
    )
    for k, linea in enumerate(aviso or []):
        L.append(f"  {'OJO:' if k == 0 else '    '} {linea}")
    L.append(f"DÓNDE: {CARPETA}\\{raiz}")
    L.append("  una carpeta por factura, dentro de la de su grupo")
    if proyeccion is not None:
        p = proyeccion
        L.append("  PILOTO: se armó solo una, la de más plata en juego con archivos y radicación.")
        L.append(
            f"  Con todas: {rc._miles(p['carpetas'])} carpetas de {rc._miles(p['facturas'])}"
            f" facturas · {rc._miles(p['archivos'])} archivos · {rc._gb(p['bytes'])} GB"
        )
        L.append("  (sin contar las páginas sueltas, que se saben al sacarlas)")
        if p["grandes"]:
            L.append(
                f"  {rc._miles(p['grandes'])} archivos pasan de {tope // 1024**2} MB: no se"
                " copiarían, y la ficha diría dónde están"
            )
    L.append("")
    glosadas = [x for x in filas if x["con_81"]]
    con_rad = any(x.get("rad") is not None for x in filas)

    def renglon(nombre: str, ys: list[dict]) -> str:
        radicadas = f"  {rc._miles(_radicadas(ys)):>9}" if con_rad else ""
        return (
            f"  {nombre:<40}{rc._miles(len(ys)):>9}{radicadas}"
            f"  {_plata(sum(y['en_juego'] for y in ys)):>14}"
        )

    for titulo, xs in (
        ("LAS GLOSADAS (8.1)", glosadas),
        ("LAS DEMÁS RECLAMADAS", [x for x in filas if not x["con_81"]]),
    ):
        if not xs:
            continue
        L.append(f"{titulo}: {rc._miles(len(xs))}")
        L.append(
            f"  {'lo que trae la carpeta':<40}{'facturas':>9}"
            + (f"  {'radicadas':>9}" if con_rad else "")
            + f"  {'en juego':>14}"
        )
        for letra, _nombre, _h, _q in gs.GRUPOS:
            ys = [x for x in xs if x["carpeta"] and x["letra"] == letra]
            if ys:
                L.append(renglon(gs.NOMBRE[letra][:39], ys))
        L.append(
            renglon(
                "sin carpeta: no hay nada en esos orígenes", [x for x in xs if not x["carpeta"]]
            )
        )
        L.append(renglon("Total", xs))
        con_pdf = [x for x in xs if x["resumen_pdf"] and x["resumen_pdf"]["leidas"]]
        if con_pdf:
            cuenta = Counter(
                p for x in con_pdf for p, r in x["resumen_pdf"]["respuestas"].items() if r == "sí"
            )
            L.extend(
                qo._envolver(
                    f"  de las {rc._miles(len(con_pdf))} con PDF leído: ",
                    [f"{p}: {rc._miles(cuenta[p])}" for p, _c in ls.PREGUNTAS[:6]],
                )
            )
        L.append("")
    if con_rad and glosadas:
        L.extend(_lo_de_la_radicacion(filas, glosadas))
    copiado = [c for x in filas for c in x["plan"]]
    hechos = [c for c in copiado if not c["error"]]
    por_que = Counter(c["que"] for c in hechos)
    L.append(
        f"ARCHIVOS {'QUE SE COPIARÍAN' if sin_copiar else 'COPIADOS'}: {rc._miles(por_que[PDF])} PDF"
        f" enteros · {rc._miles(por_que[PAGINAS])} PDF con páginas sueltas ·"
        f" {rc._miles(por_que[OTRO])} otros archivos · {rc._gb(sum(c['bytes'] for c in hechos))} GB"
    )
    por_origen = Counter(c["etiqueta"] for c in hechos)
    L.append(
        "  por origen: "
        + " · ".join(f"{_que_es(e)}: {rc._miles(n)}" for e, n in sorted(por_origen.items()))
    )
    malos = [c for c in copiado if c["error"]]
    if malos:
        L.append(
            f"  no se copiaron: {rc._miles(len(malos))} (el porqué va en la ficha y en el índice)"
        )
    vacios = sum(len(x["x"]["vacios"]) for x in filas)
    if vacios:
        L.append(f"  archivos vacíos (0 bytes), que no se copian: {rc._miles(vacios)}")
    L.append("")
    L.append("LO QUE ESTO NO DICE (GC-06 y GC-07)")
    L.append("  - Que un soporte esté en la acreencia o el recurso dice que se presentó en ese")
    L.append("    trámite; que esté en el NAS, que Comparta lo tenía. No dice si es el que pide")
    L.append("    el Anexo Técnico 5 para ese servicio: eso se revisa a mano.")
    L.append("  - Una factura sin carpeta no prueba que no se envió (GC-06): puede tener otro")
    L.append("    nombre, o estar en una página que el OCR no leyó.")
    if con_rad:
        L.append("  - La fecha de radicación dice cuándo recibió Comparta la factura, no qué")
        L.append("    soportes iban con ella. Que no aparezca no prueba que no se radicó.")
    L.append("  - La clase de cada página es preliminar.")
    return "\n".join(L) + "\n"


# ═══════════════════════════════════════════════════════════════════════
#  Todo junto
# ═══════════════════════════════════════════════════════════════════════


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría: una carpeta por factura con lo que se encontró de ella en la acreencia,"
            " el recurso y el NAS (copia; los originales no se tocan)."
        )
    )
    ap.add_argument("--destino", required=True, help="la carpeta de resultados de la auditoría")
    ap.add_argument(
        "--origen",
        type=int,
        action="append",
        default=[],
        help="un origen de la evidencia (se puede repetir; por defecto, la acreencia, el recurso y el NAS)",
    )
    ap.add_argument("--facturas", help="el CSV de las facturas reclamadas, si hay más de uno")
    ap.add_argument(
        "--sabana", action="append", default=[], help="una sábana de Comparta (se puede repetir)"
    )
    ap.add_argument("--todas", action="store_true", help="también las reclamadas sin la 8.1")
    ap.add_argument(
        "--solo",
        action="append",
        default=[],
        help="solo esta factura (se puede repetir)",
    )
    ap.add_argument(
        "--piloto",
        action="store_true",
        help=(
            "armar solo una (la glosada con más plata en juego que tiene archivos y radicación)"
            " y decir cuánto se copiaría con todas"
        ),
    )
    ap.add_argument(
        "--sin-copiar", action="store_true", help="decir cuánto se copiaría, sin copiar nada"
    )
    ap.add_argument(
        "--tope-mb",
        type=int,
        default=TOPE_MB,
        help=f"lo más grande que se copia (por defecto {TOPE_MB} MB)",
    )
    ap.add_argument(
        "--conciliacion",
        help="el libro CONCILIACION GUANE.xlsx, para la fecha de su hoja ESCANER",
    )
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    avance = rc.Avance()
    destino = Path(a.destino).expanduser()
    avance.decir(
        f"Carpetas de evidencia por factura (versión {VERSION}). Los originales no se tocan."
    )
    escaner = rd._leer_escaner(a, avance)
    if isinstance(escaner, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {escaner}")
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
                " se sabe qué trae cada PDF"
            )
            return 2
        raices = {
            n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes ORDER BY numero")
        }
        todas_las_etiquetas = etiquetas_de_los_origenes(con, raices)
        if a.origen:
            faltan = [o for o in a.origen if o not in raices]
            if faltan:
                avance.decir(
                    f"[NO SE PUEDE SEGUIR] la base no tiene el origen {faltan[0]}. Tiene: "
                    + ", ".join(f"{n} ({r})" for n, r in raices.items())
                )
                return 2
            origenes = set(a.origen)
        else:
            origenes = {n for n, e in todas_las_etiquetas.items() if e in (ACREENCIA, RECURSO, NAS)}
        if not origenes:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se reconoce la acreencia (FUPD), el recurso (FUPRR) ni"
                " el NAS entre los orígenes: dígalos con --origen"
            )
            return 2
        etiquetas = {n: todas_las_etiquetas[n] for n in sorted(origenes)}
        lista = rl.buscar_lista_de_facturas(con, raices, Path(a.facturas) if a.facturas else None)
        if isinstance(lista, str):
            avance.decir(f"[NO SE PUEDE SEGUIR] {lista}")
            return 2
        facturas, _alertas, _fuente = lista
        nits = Counter(f["nit"] for f in facturas if f["nit"])
        nit = nits.most_common(1)[0][0] if nits else ""
        inicial, recurso, _ = rl.buscar_sabanas(con, raices, [Path(s) for s in a.sabana])
        con_81 = rl.con_la_81(facturas, recurso, inicial)
        if con_81 is None:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana"
            )
            return 2
        elegidas = [f for f in facturas if a.todas or f["numero"] in con_81]
        if a.solo:
            pedidas = {re.sub(r"\D", "", s) for s in a.solo}
            elegidas = [
                f for f in facturas if f["numero"] in pedidas or ls._factura(f) in set(a.solo)
            ]
            if not elegidas:
                avance.decir(f"[NO SE PUEDE SEGUIR] no está en la lista de reclamadas: {a.solo}")
                return 2
        avance.decir(
            "  Orígenes de la evidencia: "
            + " · ".join(f"{n} ({_que_es(e)})" for n, e in etiquetas.items())
        )
        info = qo.documentos_de_la_etapa2(con)
        docs = rl.documentos_de_los_origenes(con)
        zips = bp.zips_de_los_origenes(con)
        del_nas = [n for n, e in etiquetas.items() if e == NAS]
        # El grupo de GLOSADAS_SOPORTES se saca sin el NAS, aunque no esté entre los elegidos.
        nas_de_la_base = [n for n, e in todas_las_etiquetas.items() if e == NAS]
        avance.decir("  El grupo de cada glosada en GLOSADAS_SOPORTES (sin el NAS)…")
        oficial = qo.grupos_sin_el_origen(
            con, facturas, docs, con_81, nit, nas_de_la_base[0] if nas_de_la_base else 0
        )
    except BaseException:
        con.close()
        raise
    con.close()
    hojas: dict[int, dict] = {}
    radicacion: list[dict] | None = None  # None: sin el NAS, o sin el bloque 3
    aviso: list[str] = []
    if del_nas:
        guardadas = destino / "14_BASE_DE_DATOS" / qo.LEIDAS
        if guardadas.exists():
            buscados = frozenset(f["numero"] for f in facturas if len(f["numero"]) >= bp.MIN_CIFRAS)
            hojas, faltan = qo.leer_las_hojas(
                raices,
                [d for d in info.values() if d["origen"] in del_nas],
                buscados,
                nit,
                guardadas,
                1,
                0.0,
                avance,
            )
            radicacion, _hojas_de_radicacion, _faltan = rd.renglones_de_radicacion(
                guardadas, raices, info, set(del_nas), buscados, nit, avance
            )
            if faltan:
                cuantas = (
                    "faltaba 1 hoja de cálculo"
                    if faltan == 1
                    else f"faltaban {rc._miles(faltan)} hojas de cálculo"
                )
                aviso = [
                    f"a QUE_TRAE_EL_ORIGEN le {cuantas} del NAS por leer:",
                    "puede haber más renglones y más radicaciones que las de aquí.",
                ]
        else:
            aviso = [
                "QUE_TRAE_EL_ORIGEN (el bloque 3) no se había corrido: no van los renglones de",
                "las hojas de cálculo del NAS ni la radicación de Comparta.",
            ]
        for linea in aviso:
            avance.decir(f"  OJO: {linea}")
    con = rl.abrir_para_consultar(destino)
    if isinstance(con, str):
        avance.decir(f"[NO SE PUEDE SEGUIR] {con}")
        return 2
    try:
        avance.decir("  Lo que lleva el número de cada factura en esos orígenes…")
        hay = reunir(con, elegidas, info, docs, zips, hojas, origenes, nit, radicacion)
        copias: dict[int, list[int]] = defaultdict(list)
        for i, d in sorted(info.items()):
            if d["origen"] in origenes:
                copias[d["original"]].append(i)
        planes = {
            f["numero"]: armar_plan(hay[f["numero"]], info, etiquetas, copias) for f in elegidas
        }
        originales_pdf = sorted(
            {c["original"] for p in planes.values() for c in p if c["que"] == PDF}
        )
        folios = ls.folios_de(con, originales_pdf)
        leidos = ls.documentos_leidos(con, originales_pdf)
        errores = ls.errores_de(con, originales_pdf)
    finally:
        con.close()
    tope = max(0, a.tope_mb) * 1024**2
    proyeccion: dict | None = None
    if a.piloto:
        proyeccion = proyectar(elegidas, planes, hay, tope)
        elegidas = escoger_piloto(elegidas, planes, hay, lambda f: rl.en_juego(f, recurso))
        if not elegidas:
            avance.decir(
                "[NO SE PUEDE SEGUIR] ninguna de esas facturas tiene algo en esos orígenes"
            )
            return 2
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    raiz = rc._sin_pisar(destino / CARPETA / f"EVIDENCIA_POR_FACTURA_{marca}")
    raiz_de_la_corrida = raiz.name
    filas: list[dict] = []
    con_algo = [f for f in elegidas if tiene_evidencia(planes[f["numero"]], hay[f["numero"]])]
    avance.decir(
        f"  {rc._miles(len(elegidas))} facturas; con algo en esos orígenes:"
        f" {rc._miles(len(con_algo))}. {'Contando' if a.sin_copiar else 'Armando las carpetas'}…"
    )
    for k, f in enumerate(elegidas, 1):
        n = f["numero"]
        x = hay[n]
        plan = planes[n]
        pdfs = [c["original"] for c in plan if c["que"] == PDF]
        resumen_pdf = ls.resumen_de_factura(n, pdfs, folios) if pdfs else None
        letra = gs.grupo_de(
            n,
            {n: pdfs},
            {n: resumen_pdf} if resumen_pdf else {},
            errores,
            leidos,
            {n: [_ruta(d) for d in x["vacios"]]},
        )
        fila = {
            "factura": ls._factura(f),
            "con_81": n in con_81,
            "letra": letra,
            "grupo_oficial": gs.NOMBRE.get(oficial.get(n, ""), "") if n in con_81 else "",
            "fecha": f["fecha"],
            "reclamado": f["reclamado"] or 0,
            "en_juego": rl.en_juego(f, recurso),
            "dijo": ls._dijo(recurso, n),
            "carpeta": "",
            "resumen_pdf": resumen_pdf,
            "plan": plan,
            "x": x,
            "rad": (
                radicacion_de(x, (escaner or {}).get(n), escaner is not None)
                if radicacion is not None
                else None
            ),
        }
        if tiene_evidencia(plan, x):
            grupo = next((h for le, _n, h, _q in gs.GRUPOS if le == letra), letra)
            carpeta = raiz / grupo / _nombre_para_la_carpeta(ls._factura(f), 60)
            nombres_en_la_carpeta(plan, etiquetas)
            copiar_plan(raices, plan, carpeta, tope, a.sin_copiar)
            fila["carpeta"] = str(carpeta.relative_to(destino / CARPETA))
            if not a.sin_copiar:
                (carpeta / f"00_FICHA_{carpeta.name}.txt").write_text(
                    ficha(f, fila, plan, x, resumen_pdf, info, etiquetas, aviso),
                    encoding="utf-8-sig",
                )
        fila.update(
            n_pdf=sum(1 for c in plan if c["que"] == PDF and not c["error"]),
            n_paginas=sum(1 for c in plan if c["que"] == PAGINAS and not c["error"]),
            n_otros=sum(1 for c in plan if c["que"] == OTRO and not c["error"]),
            bytes=sum(c["bytes"] for c in plan if not c["error"]),
            errores=" · ".join(f"{c['nombre']}: {c['error']}" for c in plan if c["error"]),
            n_hojas=len(x["hojas"]),
            n_listas=len(x["listas"]),
        )
        filas.append(fila)
        avance.cada_tanto(f"{rc._miles(k)} de {rc._miles(len(elegidas))} facturas")
    resumen = armar_resumen(
        filas, etiquetas, raices, raiz_de_la_corrida, a.sin_copiar, aviso, proyeccion, tope
    )
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_EVIDENCIA_{marca}.txt")
    r.write_text(resumen, encoding="utf-8")
    generados = [r]
    orden = {le: i for i, (le, *_r) in enumerate(gs.GRUPOS)}
    mem = sqlite3.connect(":memory:")
    consultas = {
        "Facturas": rl._hoja(
            mem,
            "facturas",
            TITULOS,
            [
                _valores(x)
                for x in sorted(
                    filas,
                    key=lambda x: (not x["carpeta"], orden.get(x["letra"], 9), -x["en_juego"]),
                )
            ],
        )
    }
    (destino / CARPETA).mkdir(parents=True, exist_ok=True)
    with qo.temporales_en(destino):
        generados.append(
            rc.escribir_excel(
                mem,
                destino / CARPETA / f"INDICE_DE_EVIDENCIA_POR_FACTURA_{marca}",
                resumen,
                consultas,
            )
        )
    mem.close()
    if not a.sin_copiar and raiz.exists():
        generados.append(raiz)
    herramientas = destino / "13_HERRAMIENTAS_Y_SCRIPTS"
    herramientas.mkdir(parents=True, exist_ok=True)
    generados.append(rc.copiar_este_programa(herramientas, Path(__file__), VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(bp.__file__), bp.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ls.__file__), ls.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rd.__file__), rd.VERSION))
    rc.anotar_en_la_bitacora(
        control, resumen, generados, etapa=f"Carpetas de evidencia por factura (versión {VERSION})"
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_EVIDENCIA (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
