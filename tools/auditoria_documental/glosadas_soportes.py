"""Las facturas con la glosa 8.1, separadas por lo que trae su PDF: cuáles traen
soportes de la atención y cuáles no, para buscarlas. SOLO LEE la base de la auditoría:
la abre en modo de solo consulta y no abre los originales.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). Lo pidió Yesid el 20-11-2026, con el cruce del 19-11 en
la mano: «aca sale esto chorro de facturas y supestamenta todas tienen soporte yo solo
necesito las que me glosaron y de esas cuales tienen y cuales no para buscarlas». El cruce
(`relacionar.py`) dice si hay un PDF con el número de cada factura, pero no qué trae. Lo
que trae lo dice la lectura por página (`leer_soportes.py`, la etapa 5).

QUÉ HACE, con lo que ya guardaron las etapas 1, 2 y 5:
 1. Toma las facturas con la glosa 8.1, la de los soportes.
 2. Pone cada una en un grupo, por el tipo de su PDF (el de la etapa 5):
    A. con soportes de la atención;
    B. solo papeles administrativos;
    C. solo la factura;
    D. sin PDF con su número en ningún origen.
    Las que tienen PDF sin leer, o sin nada que se reconozca, van aparte, para mirarlas
    a mano.
 3. De cada una dice lo reclamado y lo que está en juego, lo que dijo Comparta en el
    recurso, qué trae su PDF y en qué página, dónde está el PDF, si está en la descarga de
    la acreencia, y qué hacer para buscarla. A las que no tienen PDF en la descarga de la
    acreencia les suma lo que halló la búsqueda de las pendientes, con las mismas reglas de
    `buscar_pendientes.py`.
 4. El archivo de facturación de la Clínica (versión 2026-12-10; el ZIP «CONSOLIDADO
    FACTURACION» que Yesid sumó el 09-12 como origen 4). De cada glosada dice si hay, fuera
    de la descarga de la acreencia, un PDF con solo su número por nombre («139632.pdf»,
    «CGU183478.pdf»), qué trae según la lectura (`leer_soportes.py --demas`) y dónde está.
    El grupo no cambia: estar en el archivo de la Clínica no prueba que se haya enviado con
    la acreencia (GC-07). El resumen dice cuántas hay de cada tipo y la plata, en todas y
    en las que hay que buscar (B, C y D).
    Desde la versión 2026-12-16, lo que se bajó del NAS de Comparta (un origen con «NAS» en
    la ruta) no cuenta como archivo de la Clínica, porque es de Comparta. Lo que trae lo
    dice `que_trae_el_origen.py`.
 5. Entrega:
    - `08_CRUCE_DEMANDA_FACTURAS_SOPORTES/GLOSADAS_CON_Y_SIN_SOPORTES_<fecha>.xlsx`, con la
      hoja Todas, una hoja por grupo y la hoja Archivo_de_la_Clinica;
    - el resumen para el chat, solo con cifras, y la anotación en la bitácora.

LO QUE NO HACE. No vuelve a leer los PDF ni hace OCR: si falta la etapa 5, lo dice. La clase
de cada página sale de palabras clave: es preliminar y se revisa a mano. Que una factura esté
en el grupo A no prueba que el soporte cumpla el Anexo Técnico 5, ni que Comparta lo
recibiera con la acreencia. Que esté en el C o en el D no prueba que no se atendió ni que no
se envió (GC-06).

PRIVACIDAD (GC-03): el resumen para el chat solo trae cifras.

PERMISOS: sesión normal, sin administrador.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)
import buscar_pendientes as bp  # noqa: E402
import leer_soportes as ls  # noqa: E402
import relacionar as rl  # noqa: E402

VERSION = "2026-12-16"

# (letra, nombre del grupo, hoja del Excel, qué hacer para buscarla)
GRUPOS = (
    (
        "A",
        "con soportes de la atención",
        "A_Con_soportes",
        "No hay que buscarla: revisar a mano que el soporte sea de esa atención",
    ),
    (
        "B",
        "solo papeles administrativos",
        "B_Solo_administrativos",
        "Mirar a mano las páginas sin clase; si no hay soporte, buscarlo en el archivo de la"
        " Clínica",
    ),
    (
        "C",
        "solo la factura",
        "C_Solo_la_factura",
        "Buscar los soportes de la atención en el archivo de la Clínica",
    ),
    (
        "D",
        "sin PDF con su número",
        "D_Sin_PDF",
        "Buscar los soportes y la constancia de radicación en el archivo de la Clínica",
    ),
    (
        "E",
        "nada que se reconozca",
        "E_Nada_que_se_reconozca",
        "Mirar a mano todas sus páginas",
    ),
    (
        "F",
        "con PDF todavía sin leer",
        "F_Sin_leer",
        "Correr primero LEER_SOPORTES_AUDITORIA.cmd",
    ),
)
NOMBRE = {letra: f"{letra}. {nombre}" for letra, nombre, _h, _q in GRUPOS}
QUE_HACER = {letra: que for letra, _n, _h, que in GRUPOS}
DEL_TIPO = {ls.CON_SOPORTES: "A", ls.SOLO_ADMINISTRATIVOS: "B", ls.SOLO_COBRO: "C", ls.NADA: "E"}
POR_BUSCAR = ("B", "C", "D")

TITULOS = [
    "grupo",
    "factura",
    "fecha de la factura",
    "año",
    "valor reclamado",
    "en juego",
    "lo que dijo Comparta en el recurso",
    "qué trae y en qué página del PDF (preliminar)",
    "páginas del PDF",
    "páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)",
    "¿el PDF está en la descarga de la acreencia?",
    "dónde está el PDF",
    "lo que halló la búsqueda de las pendientes",
    "listas que la nombran",
    "qué hacer para buscarla",
    "¿PDF en el archivo de la Clínica?",
    "qué trae el PDF de la Clínica (preliminar)",
    "tipo del PDF de la Clínica",
    "dónde está el PDF de la Clínica",
]

# Lo que trae el PDF del archivo de la Clínica (09-12), en el orden del resumen. La clave es
# la letra del grupo que tendría si fuera el PDF de la factura; «sin leer», que la lectura
# todavía no pasó por él, y «», que no hay PDF con su número en ese archivo.
TIPOS_DE_LA_CLINICA = (
    ("A", "con soportes de la atención"),
    ("B", "solo papeles administrativos"),
    ("C", "solo la factura"),
    ("E", "nada que se reconozca"),
    ("sin leer", "todavía sin leer"),
    ("", "sin PDF en el archivo"),
)
SIN_LEER_EN_LA_CLINICA = "todavía sin leer: correr LEER_SOPORTES_AUDITORIA.cmd con --demas"


def grupo_de(
    numero: str,
    por_factura: dict[str, list[int]],
    resumenes: dict[str, dict],
    errores: dict[int, str],
    leidos: set[int],
    vacios: dict[str, list[str]],
) -> str:
    """La letra del grupo de una factura, por el tipo de su PDF. Sin PDF con contenido en
    ningún origen, D; con PDF que abre bien pero sin páginas, E; sin leer o con error, F."""
    docs = por_factura.get(numero) or []
    if not docs:
        return "D"
    r = resumenes[numero]
    if r["leidas"]:
        return DEL_TIPO.get(r["tipo_de_pdf"], "E")
    estado = ls.estado_de_factura(docs, r, errores, leidos, bool(vacios.get(numero)))
    return "E" if estado == ls.SIN_PAGINAS else "F"


def _donde(numero: str, docs: list[int], lugares: dict[tuple[str, int], list[str]]) -> str:
    """Dónde está cada PDF distinto de la factura, como lo dice el Excel de la etapa 5."""
    partes = []
    for i, d in enumerate(docs, 1):
        texto = " | ".join(lugares.get((numero, d), []))
        partes.append(f"PDF {i}: {texto}" if len(docs) > 1 else texto)
    return " || ".join(partes)


def armar_filas(
    facturas: list[dict],
    con_81: set[str],
    recurso: dict | None,
    rel: dict,
    mirar: set[int],
    por_factura: dict[str, list[int]],
    lugares: dict[tuple[str, int], list[str]],
    vacios: dict[str, list[str]],
    resumenes: dict[str, dict],
    errores: dict[int, str],
    leidos: set[int],
    busqueda: dict[str, dict],
    clinica: dict[str, list[int]] | None = None,
    resumenes_clinica: dict[str, dict] | None = None,
    lugares_clinica: dict[tuple[str, int], list[str]] | None = None,
) -> list[dict]:
    """Una fila por factura con la 8.1, en el orden del CSV de la acreencia. `clinica` son,
    de cada factura, los PDF distintos con solo su número del archivo de la Clínica."""
    clinica = clinica or {}
    resumenes_clinica = resumenes_clinica or {}
    filas = []
    for f in facturas:
        n = f["numero"]
        if n not in con_81:
            continue
        docs = por_factura.get(n) or []
        r = resumenes.get(n)
        leida = bool(r and r["leidas"])
        letra = grupo_de(n, por_factura, resumenes, errores, leidos, vacios)
        en_acreencia = any(d["origen"] in mirar for d in rl.con_contenido(rel["pdf_de"].get(n, [])))
        b = busqueda.get(n)
        de_la_clinica = clinica.get(n) or []
        rc_ = resumenes_clinica.get(n)
        if not de_la_clinica:
            tipo_clinica = ""
        elif rc_ and rc_["leidas"]:
            tipo_clinica = DEL_TIPO.get(rc_["tipo_de_pdf"], "E")
        else:
            tipo_clinica = "sin leer"
        filas.append(
            {
                "letra": letra,
                "clinica": tipo_clinica,
                "valores": [
                    NOMBRE[letra],
                    ls._factura(f),
                    f["fecha"],
                    (f.get("fecha_iso") or "")[:4],
                    f["reclamado"] or 0,
                    rl.en_juego(f, recurso),
                    ls._dijo(recurso, n),
                    r["tipos"] if leida else "",
                    r["paginas"] if leida else None,
                    r["por_mirar"] if leida else None,
                    "sí" if en_acreencia else ("no: solo en otro origen" if docs else "no"),
                    _donde(n, docs, lugares),
                    bp.estado(b) if b else "",
                    len(b["listas"]) if b else None,
                    QUE_HACER[letra],
                    "sí" if de_la_clinica else "no",
                    (
                        (rc_["tipos"] or "sin páginas con clase")
                        if tipo_clinica not in ("", "sin leer")
                        else (SIN_LEER_EN_LA_CLINICA if de_la_clinica else "")
                    ),
                    dict(TIPOS_DE_LA_CLINICA)[tipo_clinica] if de_la_clinica else "",
                    _donde(n, de_la_clinica, lugares_clinica or {}),
                ],
            }
        )
    return filas


def _en_orden(filas: list[dict]) -> list[list]:
    """Lo que más plata tiene en juego, primero; a igual plata, por la factura."""
    return [f["valores"] for f in sorted(filas, key=lambda f: (-f["valores"][5], f["valores"][1]))]


def _seccion_de_la_clinica(filas: list[dict], origenes: list[int]) -> list[str]:
    """Lo que trae el PDF del archivo de la Clínica, en todas las glosadas y en las que hay
    que buscar (09-12). Solo cifras."""
    if not any(f.get("clinica") for f in filas):
        return []
    donde = ", ".join(str(o) for o in origenes)
    L = [
        "",
        f"EL ARCHIVO DE LA CLÍNICA: PDF CON SOLO EL NÚMERO DE LA FACTURA (origen {donde})",
        "  Estar ahí no prueba que se haya enviado con la acreencia (GC-07): el grupo no cambia.",
    ]
    columnas = ["glosadas", "en juego", "por buscar", "en juego"]
    tabla = []
    for clave, nombre in TIPOS_DE_LA_CLINICA:
        todas = [f for f in filas if f.get("clinica", "") == clave]
        buscar = [f for f in todas if f["letra"] in POR_BUSCAR]
        tabla.append(
            (
                nombre,
                [
                    rc._miles(len(todas)),
                    ls._plata(sum(f["valores"][5] or 0 for f in todas)),
                    rc._miles(len(buscar)),
                    ls._plata(sum(f["valores"][5] or 0 for f in buscar)),
                ],
            )
        )
    ancho = max([len("lo que trae ese PDF")] + [len(n) for n, _c in tabla]) + 2
    anchos = [max([len(t)] + [len(c[i]) for _n, c in tabla]) + 2 for i, t in enumerate(columnas)]
    L.append(
        "  "
        + f"{'lo que trae ese PDF':<{ancho}}"
        + "".join(f"{t:>{a}}" for t, a in zip(columnas, anchos))
    )
    for nombre, cifras in tabla:
        L.append("  " + f"{nombre:<{ancho}}" + "".join(f"{c:>{a}}" for c, a in zip(cifras, anchos)))
    L.append("  «por buscar» son las de los grupos B, C y D.")
    if any(f.get("clinica") == "sin leer" for f in filas):
        L.append("  Para leer las que faltan: LEER_SOPORTES_AUDITORIA.cmd con --demas.")
    return L


def armar_resumen(filas: list[dict], origenes_clinica: list[int] | None = None) -> str:
    """El resumen para el chat: solo cifras (GC-03)."""
    por_letra: dict[str, list[dict]] = {letra: [] for letra, *_ in GRUPOS}
    for f in filas:
        por_letra[f["letra"]].append(f)

    def plata(fs: list[dict], i: int) -> int:
        return sum(f["valores"][i] or 0 for f in fs)

    L = [
        f"LAS FACTURAS CON LA GLOSA 8.1, CON Y SIN SOPORTES (versión {VERSION}) — PRELIMINAR",
        f"Hecho: {dt.datetime.now():%d-%m-%Y %H:%M}",
        "",
        f"GLOSADAS CON LA 8.1: {rc._miles(len(filas))} · reclamado {ls._plata(plata(filas, 4))}"
        f" · en juego {ls._plata(plata(filas, 5))}",
    ]
    tabla = [
        (NOMBRE[letra], [rc._miles(len(fs)), ls._plata(plata(fs, 4)), ls._plata(plata(fs, 5))])
        for letra, fs in por_letra.items()
        if fs or letra in "ABCD"
    ]
    titulos = ["facturas", "reclamado", "en juego"]
    ancho = max([len("grupo")] + [len(nombre) for nombre, _c in tabla]) + 2
    anchos = [
        max([len(t)] + [len(cifras[i]) for _n, cifras in tabla]) + 2 for i, t in enumerate(titulos)
    ]
    L.append("  " + f"{'grupo':<{ancho}}" + "".join(f"{t:>{a}}" for t, a in zip(titulos, anchos)))
    for nombre, cifras in tabla:
        L.append("  " + f"{nombre:<{ancho}}" + "".join(f"{c:>{a}}" for c, a in zip(cifras, anchos)))
    fuera = [f for f in filas if f["letra"] != "D" and f["valores"][10] != "sí"]
    if fuera:
        L.append(
            f"  con PDF, pero no en la descarga de la acreencia: {rc._miles(len(fuera))}"
            " (su PDF solo está en otro origen)"
        )
    buscar = [f for f in filas if f["letra"] in POR_BUSCAR]
    L += [
        "",
        "QUÉ HACER CON CADA GRUPO",
        "  A. No hay que buscarlas: se revisa a mano una muestra de sus soportes.",
        "  B. Mirar a mano las páginas sin clase; si no hay soporte, buscarlo.",
        "  C. Buscar los soportes de la atención en el archivo de la Clínica.",
        "  D. Buscar los soportes y la constancia de radicación en el archivo de la Clínica.",
        f"  Para buscar (B, C y D): {rc._miles(len(buscar))} facturas · en juego"
        f" {ls._plata(plata(buscar, 5))}",
    ]
    estados = Counter(f["valores"][12] for f in filas if f["valores"][12])
    if estados:
        L += ["", "LAS QUE NO TIENEN PDF EN LA DESCARGA DE LA ACREENCIA, SEGÚN LA BÚSQUEDA"]
        for estado, n in estados.most_common():
            L.append(f"  {estado.split(':')[0]}: {rc._miles(n)}")
    L += _seccion_de_la_clinica(filas, origenes_clinica or [])
    L += [
        "",
        "LO QUE ESTO NO DICE",
        "  - La clase de cada página sale de palabras clave: se revisa a mano antes de usarla.",
        "  - Que el PDF traiga un soporte no prueba que cumpla el Anexo Técnico 5, ni que",
        "    Comparta lo recibiera con la acreencia.",
        "  - Que no lo traiga no prueba que no se atendió ni que no se envió (GC-06).",
    ]
    return "\n".join(x.rstrip() for x in L) + "\n"


def exportar(carpeta: Path, marca: str, resumen: str, filas: list[dict]) -> Path:
    """El Excel: la hoja Todas, por grupo, y una hoja por cada grupo que tenga facturas
    (las de A a D siempre)."""
    mem = sqlite3.connect(":memory:")
    todas = [
        f["valores"]
        for f in sorted(filas, key=lambda f: (f["letra"], -f["valores"][5], f["valores"][1]))
    ]
    consultas = {"Todas": rl._hoja(mem, "todas", TITULOS, todas)}
    for letra, _nombre, hoja, _que in GRUPOS:
        del_grupo = [f for f in filas if f["letra"] == letra]
        if del_grupo or letra in "ABCD":
            consultas[hoja] = rl._hoja(mem, hoja.lower(), TITULOS, _en_orden(del_grupo))
    orden = {clave: i for i, (clave, _n) in enumerate(TIPOS_DE_LA_CLINICA)}
    de_la_clinica = [
        f["valores"]
        for f in sorted(
            (f for f in filas if f.get("clinica")),
            key=lambda f: (orden[f["clinica"]], -f["valores"][5], f["valores"][1]),
        )
    ]
    if de_la_clinica:
        consultas["Archivo_de_la_Clinica"] = rl._hoja(
            mem, "archivo_de_la_clinica", TITULOS, de_la_clinica
        )
    salida = rc.escribir_excel(
        mem, carpeta / f"GLOSADAS_CON_Y_SIN_SOPORTES_{marca}", resumen, consultas
    )
    mem.close()
    return salida


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Auditoría: las facturas con la glosa 8.1, separadas por lo que trae su PDF,"
            " para buscar las que no tienen soportes (solo lee)."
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
    avance.decir(f"Las facturas glosadas, con y sin soportes (versión {VERSION}). Solo lee.")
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
                " se sabe qué trae el PDF de cada factura"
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
        if con_81 is None:
            avance.decir(
                "[NO SE PUEDE SEGUIR] no se encontró la sábana con los códigos de glosa (la del"
                " recurso). Désela con --sabana"
            )
            return 2
        docs = rl.documentos_de_los_origenes(con)
        rel = rl.relacionar(facturas, docs, nit)
        origenes = {n: (r, rl.pista_del_origen(con, n)) for n, r in raices.items()}
        mirar = set(rl.origenes_de_la_acreencia(origenes) or raices)
        _lista, por_factura, lugares, vacios = ls.objetivos(con, facturas, rel, con_81, False)
        # El archivo de facturación de la Clínica (09-12): sus PDF con solo el número de la
        # factura, fuera de la descarga de la acreencia. No cambian el grupo (GC-07). Lo del
        # NAS de Comparta (16-12) no es de la Clínica: lo dice QUE_TRAE_EL_ORIGEN_AUDITORIA.
        pdfs_clinica = rl.pdfs_con_solo_el_numero(
            docs, con_81, frozenset(mirar | set(rl.origenes_del_nas(origenes)))
        )
        origenes_clinica = sorted({d["origen"] for ds in pdfs_clinica.values() for d in ds})
        clinica, lugares_clinica = ls.documentos_de(con, pdfs_clinica)
        folios_clinica = ls.folios_de(con, sorted({d for ds in clinica.values() for d in ds}))
        todos = sorted({d for ds in por_factura.values() for d in ds})
        folios = ls.folios_de(con, todos)
        errores = ls.errores_de(con, todos)
        leidos = ls.documentos_leidos(con, todos)
        avance.decir(
            f"  {rc._miles(len(facturas))} facturas reclamadas; con la glosa 8.1:"
            f" {rc._miles(len(con_81))}."
        )
        # Las que no tienen PDF en la descarga de la acreencia, con las reglas de la búsqueda
        # de las pendientes: así las cifras son las mismas de su resumen.
        avance.decir(
            "  Buscando el número de las que no tienen PDF en la descarga de la acreencia…"
        )
        buscadas = bp.pendientes(facturas, rel, mirar, con_81, False)
        numeros = {f["numero"] for f in buscadas if len(f["numero"]) >= bp.MIN_CIFRAS}
        hallados = bp.por_el_nombre(docs, bp.zips_de_los_origenes(con), numeros, nit)
        parecidos_ = bp.parecidos_en_los_nombres(rel, numeros)
        texto, cuantas = bp.por_el_texto(
            con, {f["numero"] for f in facturas}, numeros, bp._clases_de_la_etapa5(con)
        )
    finally:
        con.close()
    busqueda = bp.resultado_por_factura(buscadas, rel, mirar, hallados, texto, cuantas, parecidos_)
    resumenes = {n: ls.resumen_de_factura(n, ds, folios) for n, ds in por_factura.items()}
    resumenes_clinica = {
        n: ls.resumen_de_factura(n, ds, folios_clinica) for n, ds in clinica.items()
    }
    filas = armar_filas(
        facturas,
        con_81,
        recurso,
        rel,
        mirar,
        por_factura,
        lugares,
        vacios,
        resumenes,
        errores,
        leidos,
        busqueda,
        clinica,
        resumenes_clinica,
        lugares_clinica,
    )
    resumen = armar_resumen(filas, origenes_clinica)
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    control = destino / "00_CONTROL_Y_BITACORA"
    control.mkdir(parents=True, exist_ok=True)
    r = rc._sin_pisar(control / f"RESUMEN_PARA_EL_CHAT_GLOSADAS_{marca}.txt")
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
    generados.append(rc.copiar_este_programa(herramientas, Path(bp.__file__), bp.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(ls.__file__), ls.VERSION))
    generados.append(rc.copiar_este_programa(herramientas, Path(rl.__file__), rl.VERSION))
    generados.append(rc.copiar_este_programa(herramientas))
    rc.anotar_en_la_bitacora(
        control,
        resumen,
        generados,
        etapa=f"Las facturas glosadas, con y sin soportes (versión {VERSION})",
    )
    avance.decir("")
    avance.decir(resumen)
    avance.decir(
        "Listo. Lo que se pega en el chat es el RESUMEN_PARA_EL_CHAT_GLOSADAS (solo cifras):"
    )
    for g in generados:
        avance.decir(f"  {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
