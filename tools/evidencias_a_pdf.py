"""Consolida varias imágenes (PNG/JPG) en un único PDF multipágina.

Pensado para juntar los pantallazos de evidencia que dejan los bots del
portal (uno por factura cerrada) en un solo PDF para el expediente.

Uso típico:

    py tools\\evidencias_a_pdf.py --carpeta EVIDENCIAS --salida GI-33-5487-2026.pdf ^
        --gi GI-33-5487-2026
    py tools\\evidencias_a_pdf.py --lista lista.txt --salida out.pdf
    py tools\\evidencias_a_pdf.py --paginas a.png b.png --salida out.pdf

Orden de las páginas:
- Con --lista: el del archivo (una ruta por línea), conserva el orden de lectura.
- Con --paginas: el de la línea de comandos.
- Con --carpeta: ordenado por nombre de archivo ascendente.

Con --gi se le pone el código del paquete a TODAS las páginas (pie de página)
y se antepone una carátula. Un folio suelto sigue diciendo de qué expediente
salió, que es lo que pide una conciliación.

17-09-2026 — POR QUÉ ESTO YA NO USA PILLOW PARA ESCRIBIR EL PDF.
El auditor pidió unir 706 pantallazos de un solo paquete. Con Pillow no se
podía: su escritor de PDF acumula el documento en memoria, y el consumo crece
LINEAL con las páginas —medido acá: 50 → 302 MB, 150 → 852 MB, 300 → 1.677 MB,
o sea unos 5,6 MB por página—. A 706 páginas son cerca de 4 GB y el PC del
auditor se cae. Pasarle las imágenes de a una con un generador no cambia nada:
lo que acumula es el escritor, no la lectura.

Con reportlab —que ya es dependencia del proyecto— cada página se escribe y se
suelta: medido con las mismas imágenes, **38 MB planos** con 50, 150 y 300
páginas. Además permite escribir el GI encima, que con Pillow no se podía.

Requiere reportlab (ya está en requirements.txt).

23-11-2026 — TODOS LOS GI CON ESTE FORMATO. Yesid, con el GI-33-5738-2026 en la mano:
«que todos los GI que saquemos ya sean por comandos o por el motor [...] tenga asi
este mismo formato que se vean asi, con caractula con numero de factura asi bien
organizado». `consolidar_pdfs()` hace lo mismo con PDF (uno por factura) en vez de
pantallazos: la misma carátula y, al pie de cada hoja, el GI y la factura y «Página N
de M». Lo usa el GI del motor (`tools/carpeta_gi_gr.py`, `<GI>_SOPORTES.pdf`), y el
robot del lote del Dispensario usa `consolidar()` (G-53).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape as _escapar

EXTS = {".png", ".jpg", ".jpeg"}
# Margen de la hoja y alto reservado al pie donde va el GI.
MARGEN = 28
ALTO_PIE = 26
NOTA_DE_LA_CARATULA = "Cada folio lleva el código del paquete y el número de factura al pie."


@dataclass
class ResumenDelEnvio:
    """El resumen contable que va en la carátula del GI (MG-27, 25-11-2026).

    Yesid: «el del GI al principio tenga en su caractula las facturas lo que se
    acepto com un resumen pequeño contable del envio». Las cifras las calcula quien
    las conoce, el motor (`app/services/carpeta_del_gi.py`). Esta herramienta solo
    las dibuja: arriba, el cuadro con los totales del envío, que siempre cabe en la
    primera hoja; debajo, el detalle por factura, que sigue en otra hoja si son muchas.
    """

    # El cuadro de los totales: [(«Objetado», «$ 1.512.500»), …].
    cifras: list[tuple[str, str]]
    columnas: list[str]
    filas: list[list[str]]
    # El renglón TOTAL al final del detalle; vacío, no va (con una sola factura, el
    # cuadro de arriba ya lo dice).
    total: list[str] = field(default_factory=list)
    # Desde esta columna del detalle, los valores van a la derecha (la plata).
    numeros_desde: int = 2
    # Un renglón sobre el cuadro, por ejemplo «Entidad: PROTEGER».
    encabezado: str = ""
    # Debajo del cuadro: de dónde salen las cifras y lo que no cuadra.
    notas: list[str] = field(default_factory=list)


def _exigir_reportlab():
    try:
        import reportlab  # noqa: F401
    except ImportError:
        print(
            "ERROR: este script requiere reportlab.\n       pip install reportlab",
            file=sys.stderr,
        )
        sys.exit(2)


def leer_lista(ruta: Path) -> list[Path]:
    items: list[Path] = []
    for ln in ruta.read_text(encoding="utf-8-sig").splitlines():
        s = ln.strip().strip('"').strip("'")
        if not s or s.startswith("#"):
            continue
        items.append(Path(s))
    return items


def reunir_paginas(args) -> list[Path]:
    if args.lista is not None:
        return leer_lista(args.lista)
    if args.paginas:
        return [Path(p) for p in args.paginas]
    if args.carpeta is not None:
        if not args.carpeta.is_dir():
            print(f"ERROR: --carpeta no es directorio: {args.carpeta}", file=sys.stderr)
            sys.exit(2)
        return sorted(p for p in args.carpeta.iterdir() if p.suffix.lower() in EXTS)
    print("ERROR: pasá --lista, --paginas o --carpeta.", file=sys.stderr)
    sys.exit(2)


def leer_facturas(ruta: Path) -> set[str]:
    """Las facturas de un TXT, normalizadas (HUS0000547990 == HUS547990)."""
    fuera: set[str] = set()
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = ruta.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"No pude leer: {ruta}")
    for t in re.findall(r"HUS\d+", texto, re.IGNORECASE):
        fuera.add(normalizar_factura(t))
    return fuera


def normalizar_factura(valor: str) -> str:
    m = re.match(r"^HUS0*(\d+)$", str(valor).strip().upper())
    return "HUS" + m.group(1) if m else str(valor).strip().upper()


def factura_de(ruta: Path) -> str:
    """La factura que nombra el archivo, para que el pie diga a cuál pertenece."""
    m = re.search(r"(HUS\d+)", ruta.name, re.IGNORECASE)
    return m.group(1).upper() if m else ""


def _caratula(
    c,
    gi: str,
    total: int,
    ancho: float,
    alto: float,
    titulo: str = "EVIDENCIAS DE RESPUESTA EN EL PORTAL",
    detalle: str = "",
) -> None:
    """La carátula del GI (la del GI-33-5738-2026): el código, qué trae, el hospital,
    cuántos folios y la fecha."""
    y = alto - 150
    c.setFont("Helvetica-Bold", 26)
    c.drawCentredString(ancho / 2, y, gi)
    y -= 46
    c.setFont("Helvetica", 14)
    c.drawCentredString(ancho / 2, y, titulo)
    y -= 22
    c.drawCentredString(ancho / 2, y, "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER")
    y -= 60
    c.setFont("Helvetica", 11)
    c.drawCentredString(ancho / 2, y, detalle or f"{total} pantallazos de cierre, uno por factura")
    y -= 20
    c.drawCentredString(ancho / 2, y, f"Documento generado el {date.today().strftime('%d/%m/%Y')}")
    c.setFont("Helvetica-Oblique", 9)
    c.drawCentredString(ancho / 2, 70, NOTA_DE_LA_CARATULA)
    c.showPage()


def _caratula_con_resumen(
    gi: str,
    titulo: str,
    detalle: str,
    resumen: ResumenDelEnvio,
    ancho: float,
    alto: float,
) -> bytes:
    """La carátula del GI con el resumen del envío debajo (MG-27).

    Arriba va lo mismo que en `_caratula` (el código, qué trae, el hospital, los
    folios y la fecha), un poco más arriba para que quepa el resumen. Después, el
    cuadro con los totales y sus notas, que caben en la primera hoja, y el detalle
    por factura. Si las facturas no caben, el detalle sigue en la hoja siguiente con
    sus títulos. Devuelve el PDF de la carátula, de una o más hojas.
    """
    import io

    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    gris = colors.HexColor("#334155")
    fondo = colors.HexColor("#f1f5f9")
    linea = colors.HexColor("#cbd5e1")
    rejilla = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, -1), gris),
        ("BACKGROUND", (0, 0), (-1, 0), fondo),
        ("GRID", (0, 0), (-1, -1), 0.4, linea),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]

    def nota_de_abajo(c) -> None:
        c.setFont("Helvetica-Oblique", 9)
        c.drawCentredString(ancho / 2, 70, NOTA_DE_LA_CARATULA)

    def primera(c, _doc) -> None:
        c.saveState()
        y = alto - 90
        c.setFont("Helvetica-Bold", 26)
        c.drawCentredString(ancho / 2, y, gi)
        y -= 34
        c.setFont("Helvetica", 14)
        c.drawCentredString(ancho / 2, y, titulo)
        y -= 20
        c.drawCentredString(ancho / 2, y, "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER")
        y -= 30
        c.setFont("Helvetica", 11)
        c.drawCentredString(ancho / 2, y, detalle)
        y -= 18
        c.drawCentredString(
            ancho / 2, y, f"Documento generado el {date.today().strftime('%d/%m/%Y')}"
        )
        nota_de_abajo(c)
        c.restoreState()

    def siguientes(c, _doc) -> None:
        c.saveState()
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(ancho / 2, alto - 50, f"{gi} · resumen del envío (continuación)")
        nota_de_abajo(c)
        c.restoreState()

    st_titulo = ParagraphStyle(
        "rt", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=gris, spaceAfter=4
    )
    st_linea = ParagraphStyle("rl", fontName="Helvetica", fontSize=9.5, leading=12, textColor=gris)
    st_nota = ParagraphStyle("rn", fontName="Helvetica", fontSize=8, leading=10.5, textColor=gris)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=(ancho, alto),
        leftMargin=2 * MARGEN,
        rightMargin=2 * MARGEN,
        topMargin=70,
        bottomMargin=90,
        title=f"{gi} - carátula",
    )
    # La primera hoja deja libre lo que ocupa el encabezado que dibuja `primera`.
    story: list = [Spacer(1, 130), Paragraph("RESUMEN DEL ENVÍO", st_titulo)]
    if resumen.encabezado:
        story += [Paragraph(_escapar(resumen.encabezado), st_linea), Spacer(1, 6)]

    # ── El cuadro de los totales: títulos arriba, cifras abajo, en negrita.
    cuadro = Table(
        [[t for t, _ in resumen.cifras], [v for _, v in resumen.cifras]],
        colWidths=[60.0] + [105.0] * (len(resumen.cifras) - 1),
        hAlign="LEFT",
    )
    cuadro.setStyle(
        TableStyle(
            rejilla
            + [
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, 1), 10),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(cuadro)
    for nota in resumen.notas:
        story += [Spacer(1, 4), Paragraph(_escapar(nota), st_nota)]

    # ── El detalle por factura, en renglones compactos.
    story += [Spacer(1, 10), Paragraph("DETALLE POR FACTURA", st_titulo)]
    datos = [resumen.columnas, *resumen.filas] + ([resumen.total] if resumen.total else [])
    n = len(resumen.columnas)
    # «#» angosta, la factura más ancha y la plata en partes iguales.
    angostas = {0: 24.0, 1: 100.0}
    resto = n - len([i for i in angostas if i < n])
    libre = ancho - 4 * MARGEN - sum(v for i, v in angostas.items() if i < n)
    cada = min(95.0, libre / resto) if resto else 0.0
    anchos = [angostas.get(i, cada) for i in range(n)]
    estilo = rejilla + [
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (resumen.numeros_desde, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    if resumen.total:
        estilo += [
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("BACKGROUND", (0, -1), (-1, -1), fondo),
        ]
    detalle_tabla = Table(datos, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    detalle_tabla.setStyle(TableStyle(estilo))
    story.append(detalle_tabla)
    doc.build(story, onFirstPage=primera, onLaterPages=siguientes)
    return buf.getvalue()


def consolidar(paginas: list[Path], salida: Path, gi: str = "") -> int:
    """Escribe el PDF página por página. Devuelve cuántas quedaron dentro."""
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    if not paginas:
        print("ERROR: no hay páginas para consolidar.", file=sys.stderr)
        sys.exit(1)

    faltan = [p for p in paginas if not p.is_file()]
    if faltan:
        print(f"ERROR: no existen {len(faltan)} de los {len(paginas)} archivos:", file=sys.stderr)
        for p in faltan[:10]:
            print(f"  - {p}", file=sys.stderr)
        if len(faltan) > 10:
            print(f"  ... y {len(faltan) - 10} más", file=sys.stderr)
        sys.exit(1)

    salida.parent.mkdir(parents=True, exist_ok=True)
    ancho, alto = landscape(letter)
    c = canvas.Canvas(str(salida), pagesize=landscape(letter))
    if gi:
        _caratula(c, gi, len(paginas), ancho, alto)

    y0 = MARGEN + (ALTO_PIE if gi else 0)
    alto_util = alto - MARGEN - y0
    hechas = 0
    dañadas: list[tuple[Path, str]] = []
    for i, p in enumerate(paginas, 1):
        try:
            img = ImageReader(str(p))
            c.drawImage(
                img,
                MARGEN,
                y0,
                width=ancho - 2 * MARGEN,
                height=alto_util,
                preserveAspectRatio=True,
                anchor="c",
            )
        except Exception as e:
            # Un pantallazo dañado no puede tumbar un expediente de 700 folios:
            # se anota, se sigue, y al final se dice cuáles fueron.
            dañadas.append((p, str(e).split("\n")[0][:80]))
            continue
        if gi:
            c.setFont("Helvetica", 8)
            c.drawString(MARGEN, MARGEN + 8, _pie(gi, factura_de(p)))
            c.drawRightString(ancho - MARGEN, MARGEN + 8, f"Página {i} de {len(paginas)}")
        c.showPage()
        hechas += 1
    c.save()

    print(f"OK: {hechas} paginas -> {salida}")
    if gi:
        print(f"    con el codigo {gi} al pie y caratula")
    if dañadas:
        print(f"\n⚠ {len(dañadas)} imagenes NO se pudieron abrir y quedaron FUERA:")
        for p, err in dañadas[:15]:
            print(f"    {p.name}: {err}")
        if len(dañadas) > 15:
            print(f"    ... y {len(dañadas) - 15} mas")
        print("  Revise esas facturas antes de entregar el expediente.")
    return hechas


def _pie(gi: str, factura: str) -> str:
    return f"{gi}   ·   {factura}" if factura else gi


def consolidar_pdfs(
    documentos: list[tuple[str, Path]],
    salida: Path,
    gi: str,
    titulo: str = "SOPORTES DE LA RESPUESTA A LAS GLOSAS",
    *,
    cuantas_facturas: int | None = None,
    que_trae: str = "el de cada factura, en orden",
    resumen: ResumenDelEnvio | None = None,
) -> tuple[int, int, list[tuple[Path, str]]]:
    """Une PDF, uno por factura, en el formato del GI-33-5738-2026 (G-53): la
    carátula y, al pie de cada hoja, el GI y la factura a la izquierda y «Página N
    de M» a la derecha. Cada hoja se achica lo justo para dejar libre la franja del
    pie: el pie no tapa nada del documento.

    `documentos` va en el orden en que se quieren las facturas: [(«HUS554729»,
    ruta del PDF)]. Nada de lo que traiga un PDF tumba el paquete, y todo se
    devuelve en la lista de dañados, con lo que pasó, para que se diga cuál fue:
    - si no se puede abrir, o pide clave para leerlo, queda por fuera;
    - si una hoja no se deja copiar, en su lugar queda una hoja con el aviso y con
      su pie, para que la numeración no se corra.

    Devuelve (hojas escritas sin contar la carátula, facturas que entraron, dañados).

    24-11-2026: la carpeta del GI que arma el motor al radicar
    (`app/services/carpeta_del_gi.py`) trae varios documentos de una misma factura
    (el pantallazo y el PDF de la respuesta). `cuantas_facturas` y `que_trae`
    hacen que la carátula diga cuántas facturas son de verdad y qué trae.

    25-11-2026 (MG-27): con `resumen`, la carátula lleva además la tabla de las
    facturas con lo objetado, lo aceptado y lo no aceptado (`ResumenDelEnvio`).
    Sin él, la carátula es la de siempre.
    """
    import io

    try:
        import pymupdf as fitz  # type: ignore[import-not-found]
    except ImportError:  # PyMuPDF viejo
        import fitz  # type: ignore[import-not-found,no-redef]
    from reportlab.pdfgen import canvas

    abiertos = []
    dañados: list[tuple[Path, str]] = []
    for factura, ruta in documentos:
        try:
            doc = fitz.open(str(ruta))
            # 23-11-2026: un PDF con clave de apertura se abría, pero al copiar su
            # hoja PyMuPDF decía «document closed or encrypted» y se caía todo el
            # paquete. Se prueba la clave vacía; si no basta, queda por fuera.
            if doc.needs_pass and not doc.authenticate(""):
                doc.close()
                dañados.append((Path(ruta), "pide clave para abrirlo: quedó por fuera"))
                continue
            if doc.page_count == 0:
                raise ValueError("no tiene hojas")
            abiertos.append((factura, doc))
        except Exception as e:  # noqa: BLE001 — un PDF dañado no tumba el paquete
            motivo = str(e).split("\n")[0][:80]
            dañados.append((Path(ruta), f"no se pudo abrir ({motivo}): quedó por fuera"))
    if not abiertos:
        return 0, 0, dañados
    total = sum(doc.page_count for _, doc in abiertos)

    # La carátula, del tamaño de la primera hoja (la misma de los pantallazos).
    r0 = abiertos[0][1][0].rect
    facturas = cuantas_facturas or len(abiertos)
    detalle = (
        f"{facturas} {'factura' if facturas == 1 else 'facturas'}, "
        f"{total} {'folio' if total == 1 else 'folios'}: {que_trae}"
    )
    if resumen is not None:
        tapa_pdf = _caratula_con_resumen(gi, titulo, detalle, resumen, r0.width, r0.height)
    else:
        tapa = io.BytesIO()
        c = canvas.Canvas(tapa, pagesize=(r0.width, r0.height))
        _caratula(c, gi, total, r0.width, r0.height, titulo=titulo, detalle=detalle)
        c.save()
        tapa_pdf = tapa.getvalue()

    salida.parent.mkdir(parents=True, exist_ok=True)
    nuevo = fitz.open()
    nuevo.insert_pdf(fitz.open("pdf", tapa_pdf))
    n = 0
    for factura, doc in abiertos:
        for pno in range(doc.page_count):
            n += 1
            try:
                w, h = doc[pno].rect.width, doc[pno].rect.height
            except Exception:  # noqa: BLE001 — la hoja no se deja leer: tamaño carta
                w, h = r0.width, r0.height
            hoja = nuevo.new_page(width=w, height=h)
            # El pie va PRIMERO. Si el trámite trae su propia letra con el mismo nombre
            # («helv», la que pone PyMuPDF), escribir el pie después de pegar la hoja
            # reusaba esa letra sin anotarla en la hoja, y las tildes salían mal
            # («PÆgina»). Escrito antes, el pie tiene su letra y la hoja la suya.
            base = h - (MARGEN + 8)
            hoja.insert_text((MARGEN, base), _pie(gi, factura), fontsize=8, fontname="helv")
            derecha = f"Página {n} de {total}"
            largo = fitz.get_text_length(derecha, fontname="helv", fontsize=8)
            hoja.insert_text((w - MARGEN - largo, base), derecha, fontsize=8, fontname="helv")
            try:
                # Lo de arriba del pie: el documento entero, achicado y centrado.
                hoja.show_pdf_page(fitz.Rect(0, 0, w, h - (MARGEN + ALTO_PIE - 6)), doc, pno)
            except Exception as e:  # noqa: BLE001 — una hoja mala no tumba el paquete
                motivo = str(e).split("\n")[0][:80]
                hoja.insert_text(
                    (MARGEN, MARGEN + 40),
                    f"La hoja {pno + 1} del trámite de {factura} no se pudo copiar aquí.",
                    fontsize=12,
                    fontname="helv",
                )
                hoja.insert_text(
                    (MARGEN, MARGEN + 60),
                    "Revise el PDF original del trámite.",
                    fontsize=12,
                    fontname="helv",
                )
                ruta = Path(getattr(doc, "name", "") or factura)
                dañados.append(
                    (ruta, f"la hoja {pno + 1} no se pudo copiar ({motivo}): quedó el aviso")
                )
    nuevo.save(str(salida), garbage=3, deflate=True)
    nuevo.close()
    for _, doc in abiertos:
        doc.close()
    return n, len(abiertos), dañados


def main(argv: list[str] | None = None) -> int:
    _exigir_reportlab()
    p = argparse.ArgumentParser(
        description="Consolida PNG/JPG en un solo PDF multipagina.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    fuente = p.add_mutually_exclusive_group(required=True)
    fuente.add_argument(
        "--lista", type=Path, help="TXT con una ruta por linea (preserva el orden)."
    )
    fuente.add_argument("--paginas", nargs="+", help="Rutas inline separadas por espacio.")
    fuente.add_argument("--carpeta", type=Path, help="Carpeta con PNG/JPG, ordenadas por nombre.")
    p.add_argument("--salida", type=Path, required=True, help="Ruta del PDF de salida.")
    p.add_argument(
        "--excluir",
        type=Path,
        help="TXT con facturas que NO van en este expediente (una por linea). "
        "Sirve para que no se cuelen folios de otro paquete.",
    )
    p.add_argument(
        "--gi",
        default="",
        help="Codigo del paquete (ej. GI-33-5487-2026). Se escribe al pie de "
        "cada folio y se antepone una caratula.",
    )
    args = p.parse_args(argv)

    paginas = reunir_paginas(args)
    if args.excluir is not None:
        fuera = leer_facturas(args.excluir)
        antes = len(paginas)
        paginas = [p for p in paginas if normalizar_factura(factura_de(p)) not in fuera]
        quitadas = antes - len(paginas)
        print(f"Se dejaron FUERA {quitadas} folios que no son de este paquete.")
        if quitadas == 0:
            print("  (ninguno de los que figuran en la lista estaba en la carpeta)")
    salida = args.salida
    if salida.suffix.lower() != ".pdf":
        salida = salida.with_suffix(".pdf")
    consolidar(paginas, salida, args.gi.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
