"""Arma un documento de Word con el membrete de SINAC SC SAS.

Toma la plantilla ``plantilla/FORMATO_OFICIOS_SINAC.docx`` tal cual (logo,
«S» de fondo, pie con dirección, NIT, celulares y correo, tamaño carta y
márgenes) y le pone el texto en el cuerpo. No cambia nada del membrete.

No necesita instalar nada: solo Python 3.

Uso::

    python armar_oficio.py contenido.md salida.docx
    python armar_oficio.py contenido.md salida.docx --pdf   # además el PDF, si hay LibreOffice

El contenido se escribe en un texto sencillo (ver ``SKILL.md``):

- un renglón en blanco separa párrafos;
- renglones seguidos sin blanco quedan juntos, uno debajo del otro (para el
  destinatario y la firma);
- ``# Título`` va centrado y en negrita; ``## Subtítulo``, en negrita;
- ``- algo`` es una viñeta y ``1. algo`` un punto numerado;
- ``| a | b |`` es una tabla (si el segundo renglón es ``|---|---|``, el primero
  es el encabezado);
- ``**negrita**`` y ``*cursiva*`` dentro del texto;
- ``<espacio>`` deja un renglón vacío (por ejemplo, para firmar);
- ``---`` solo en su renglón pasa a una hoja nueva.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

#: La plantilla que mandó el auditor el 26-10-2026, sin tocar.
PLANTILLA = Path(__file__).resolve().parent.parent / "plantilla" / "FORMATO_OFICIOS_SINAC.docx"

#: El logo ocupa la parte de arriba de la hoja y queda «detrás del texto»: con
#: el margen de la plantilla (1,74 cm) el primer renglón caía encima del logo.
#: Solo en el documento que se arma, el texto empieza más abajo.
MARGEN_SUPERIOR_TWIPS = 2400  # 4,23 cm

#: La letra de todo el texto del cuerpo. Lo pidió Yesid el 26-10-2026: «como
#: cambiarle aca para que el tipo de letra sea Bookman Old Style». El pie del
#: membrete sigue en la letra que trae la plantilla.
FUENTE = "Bookman Old Style"
_FUENTE_XML = (
    f'<w:rFonts w:ascii="{FUENTE}" w:hAnsi="{FUENTE}" w:eastAsia="{FUENTE}" w:cs="{FUENTE}"/>'
)

#: Sangría de las viñetas y los puntos numerados.
SANGRIA, COLGANTE = 567, 284  # 1 cm y 0,5 cm

_FILA_SEPARADORA = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_NUMERADO = re.compile(r"^(\d{1,3}[.)])\s+(.*)$")
_EN_LINEA = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*)")


class OficioInvalido(Exception):
    """El contenido o la plantilla no sirven para armar el documento."""


# ------------------------------------------------------------------ texto


def _runs(texto: str, negrita: bool = False, cursiva: bool = False, tam: int | None = None) -> str:
    """El texto de un renglón, con **negrita** y *cursiva* donde se marcó."""
    partes = []
    for trozo in _EN_LINEA.split(texto):
        if not trozo:
            continue
        b, i = negrita, cursiva
        if trozo.startswith("**") and trozo.endswith("**") and len(trozo) > 4:
            trozo, b = trozo[2:-2], True
        elif trozo.startswith("*") and trozo.endswith("*") and len(trozo) > 2:
            trozo, i = trozo[1:-1], True
        props = _FUENTE_XML
        if b:
            props += "<w:b/><w:bCs/>"
        if i:
            props += "<w:i/><w:iCs/>"
        if tam:
            props += f'<w:sz w:val="{tam}"/><w:szCs w:val="{tam}"/>'
        partes.append(
            f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(trozo)}</w:t></w:r>'
        )
    return "".join(partes)


def _parrafo(
    renglones: list[str],
    alinear: str = "both",
    negrita: bool = False,
    cursiva: bool = False,
    tam: int | None = None,
    sangria: str = "",
    despues: int | None = None,
) -> str:
    """Un párrafo; si trae varios renglones, van uno debajo del otro."""
    ppr = f'<w:jc w:val="{alinear}"/>'
    if sangria:
        ppr = sangria + ppr
    if despues is not None:
        ppr = f'<w:spacing w:after="{despues}"/>' + ppr
    cuerpo = "<w:r><w:br/></w:r>".join(_runs(r, negrita, cursiva, tam) for r in renglones)
    # La marca del párrafo también lleva la letra: así un renglón vacío mide lo mismo.
    return f"<w:p><w:pPr>{ppr}<w:rPr>{_FUENTE_XML}</w:rPr></w:pPr>{cuerpo}</w:p>"


def _vineta(texto: str, marca: str) -> str:
    sangria = f'<w:ind w:left="{SANGRIA}" w:hanging="{COLGANTE + 100}"/>'
    tab = f'<w:tabs><w:tab w:val="left" w:pos="{SANGRIA}"/></w:tabs>'
    ppr = f'{tab}<w:spacing w:after="80"/>{sangria}<w:jc w:val="both"/><w:rPr>{_FUENTE_XML}</w:rPr>'
    return (
        f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:rPr>{_FUENTE_XML}</w:rPr>"
        f'<w:t xml:space="preserve">{escape(marca)}</w:t></w:r>'
        f"<w:r><w:rPr>{_FUENTE_XML}</w:rPr><w:tab/></w:r>{_runs(texto)}</w:p>"
    )


def _celdas(renglon: str) -> list[str]:
    r = renglon.strip()
    if r.startswith("|"):
        r = r[1:]
    if r.endswith("|"):
        r = r[:-1]
    return [c.strip() for c in r.split("|")]


def _tabla(renglones: list[str]) -> str:
    filas = [_celdas(r) for r in renglones if not _FILA_SEPARADORA.match(r.strip())]
    con_encabezado = len(renglones) > 1 and bool(_FILA_SEPARADORA.match(renglones[1].strip()))
    columnas = max(len(f) for f in filas)
    ancho_total = 12240 - 2 * 1701  # ancho útil de la hoja carta con los márgenes de la plantilla
    ancho = ancho_total // columnas
    borde = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
    bordes = "".join(
        borde.format(b) for b in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    xml = [
        f'<w:tbl><w:tblPr><w:tblW w:w="{ancho * columnas}" w:type="dxa"/>'
        f"<w:tblBorders>{bordes}</w:tblBorders>"
        '<w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar>'
        "</w:tblPr><w:tblGrid>" + f'<w:gridCol w:w="{ancho}"/>' * columnas + "</w:tblGrid>"
    ]
    for n, fila in enumerate(filas):
        es_encabezado = con_encabezado and n == 0
        xml.append("<w:tr>")
        for c in range(columnas):
            texto = fila[c] if c < len(fila) else ""
            sombra = (
                '<w:shd w:val="clear" w:color="auto" w:fill="E7EEF5"/>' if es_encabezado else ""
            )
            xml.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{ancho}" w:type="dxa"/>{sombra}</w:tcPr>'
                + _parrafo([texto], "left", negrita=es_encabezado, tam=20, despues=0)
                + "</w:tc>"
            )
        xml.append("</w:tr>")
    xml.append("</w:tbl>")
    # Word exige un párrafo entre una tabla y lo que sigue.
    xml.append(_parrafo([""], "left", despues=0))
    return "".join(xml)


def cuerpo_xml(contenido: str) -> str:
    """Convierte el texto sencillo en los párrafos y tablas de Word."""
    bloques: list[list[str]] = []
    actual: list[str] = []
    for renglon in contenido.replace("\r\n", "\n").split("\n"):
        if renglon.strip():
            actual.append(renglon.rstrip())
        elif actual:
            bloques.append(actual)
            actual = []
    if actual:
        bloques.append(actual)
    if not bloques:
        raise OficioInvalido("El contenido está vacío: no hay nada que poner en el oficio.")

    xml: list[str] = []
    salto = False  # el siguiente párrafo empieza hoja nueva

    def poner(trozo: str) -> None:
        nonlocal salto
        if salto:
            if trozo.startswith("<w:tbl>"):
                xml.append('<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:after="0"/></w:pPr></w:p>')
            else:
                trozo = trozo.replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1)
            salto = False
        xml.append(trozo)

    for bloque in bloques:
        pendientes: list[str] = []

        def soltar() -> None:
            if pendientes:
                poner(_parrafo(list(pendientes), "both" if len(pendientes) == 1 else "left"))
                pendientes.clear()

        i = 0
        while i < len(bloque):
            r = bloque[i].strip()
            if r.startswith("|"):
                soltar()
                tabla = []
                while i < len(bloque) and bloque[i].strip().startswith("|"):
                    tabla.append(bloque[i])
                    i += 1
                poner(_tabla(tabla))
                continue
            if r == "---":
                soltar()
                salto = True
            elif r.lower() == "<espacio>":
                soltar()
                poner(_parrafo([""], "left", despues=0))
            elif r.startswith("## "):
                soltar()
                poner(_parrafo([r[3:].strip()], "left", negrita=True, despues=120))
            elif r.startswith("# "):
                soltar()
                poner(_parrafo([r[2:].strip()], "center", negrita=True, tam=24))
            elif r.startswith(("- ", "* ", "• ")):
                soltar()
                poner(_vineta(r[2:].strip(), "•"))
            elif _NUMERADO.match(r):
                soltar()
                marca, texto = _NUMERADO.match(r).groups()
                poner(_vineta(texto, marca))
            elif r.startswith("> "):
                soltar()
                poner(
                    _parrafo(
                        [r[2:].strip()],
                        "both",
                        cursiva=True,
                        sangria=f'<w:ind w:left="{SANGRIA}"/>',
                    )
                )
            else:
                pendientes.append(r)
            i += 1
        soltar()
    return "".join(xml)


# ------------------------------------------------------------------ documento


def armar(contenido: str, salida: Path, plantilla: Path = PLANTILLA) -> Path:
    """Escribe ``salida`` (.docx): la plantilla con el contenido en el cuerpo."""
    if not plantilla.is_file():
        raise OficioInvalido(f"No encuentro la plantilla: {plantilla}")
    with zipfile.ZipFile(plantilla) as zin:
        documento = zin.read("word/document.xml").decode("utf-8")
        inicio = documento.index("<w:body>") + len("<w:body>")
        sect = documento.rindex("<w:sectPr")
        seccion = documento[sect : documento.index("</w:body>")]
        seccion = re.sub(r'w:top="\d+"', f'w:top="{MARGEN_SUPERIOR_TWIPS}"', seccion, count=1)
        nuevo = (
            documento[:inicio]
            + cuerpo_xml(contenido)
            + seccion
            + documento[documento.index("</w:body>") :]
        )
        salida.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                datos = (
                    nuevo.encode("utf-8")
                    if info.filename == "word/document.xml"
                    else zin.read(info.filename)
                )
                zout.writestr(info, datos, compress_type=zipfile.ZIP_DEFLATED)
    return salida


def a_pdf(docx: Path) -> Path | None:
    """El mismo documento en PDF, si el equipo tiene LibreOffice. Si no, None."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
        check=False,
        capture_output=True,
        timeout=180,
    )
    pdf = docx.with_suffix(".pdf")
    return pdf if pdf.is_file() else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Documento de Word con el membrete de SINAC SC SAS.")
    p.add_argument("contenido", type=Path, help="Texto del oficio (formato de SKILL.md), en UTF-8.")
    p.add_argument("salida", type=Path, help="Dónde dejar el .docx.")
    p.add_argument("--pdf", action="store_true", help="Además, el PDF (necesita LibreOffice).")
    args = p.parse_args(argv)
    try:
        docx = armar(args.contenido.read_text(encoding="utf-8"), args.salida)
    except (OficioInvalido, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"Listo: {docx}")
    if args.pdf:
        pdf = a_pdf(docx)
        print(f"PDF: {pdf}" if pdf else "No hice el PDF: este equipo no tiene LibreOffice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
