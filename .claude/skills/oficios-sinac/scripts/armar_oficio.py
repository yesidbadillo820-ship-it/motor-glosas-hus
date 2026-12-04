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
  es el encabezado). Cada columna toma el ancho que pide su contenido, el
  encabezado se repite en cada hoja y un renglón corto no se parte entre dos hojas;
- ``**negrita**`` y ``*cursiva*`` dentro del texto;
- ``<espacio>`` deja un renglón vacío (por ejemplo, para firmar);
- ``---`` solo en su renglón pasa a una hoja nueva.
"""

from __future__ import annotations

import argparse
import math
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

#: El ancho útil de la hoja carta con los márgenes de la plantilla (3 cm a cada lado),
#: y el margen de cada celda de una tabla, a cada lado. En twips (1 cm = 567).
ANCHO_UTIL = 12240 - 2 * 1701
MARGEN_CELDA = 80
#: La letra de las tablas: 10 puntos (en Word se escribe en medios puntos).
TAM_TABLA = 20

#: Lo que mide cada letra de Bookman Old Style, como parte del tamaño de la letra.
#: Medido el 04-12-2026 con TeX Gyre Bonum, que es la misma Bookman: los dígitos 0,62;
#: las mayúsculas 0,71 en promedio; las minúsculas 0,55; el espacio y el punto 0,32.
#: Se redondea hacia arriba, porque es mejor que sobre a que el número se parta.
_ANCHO_DIGITO, _ANCHO_MAYUSCULA, _ANCHO_MINUSCULA = 0.62, 0.74, 0.56
_ANCHO_ESTRECHA, _ANCHO_GUION, _ANCHO_OTRA = 0.34, 0.40, 0.62
_ESTRECHAS = frozenset(" .,;:'!|()[]{}«»\"")
#: La negrita mide un 6 % más (medido igual); el encabezado de la tabla va en negrita.
_NEGRITA = 1.08
#: Holgura: Word y LibreOffice no miden exactamente igual que esta cuenta.
_HOLGURA = 1.08
#: Lo que no se parte en dos renglones: un valor en pesos con su signo, o una palabra.
_PALABRA = re.compile(r"\$\s?\d[\d.,]*|\S+")

_FILA_SEPARADORA = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
#: Un renglón que es todo negrita, como «**Esta semana**»: va pegado a lo que sigue.
_ETIQUETA = re.compile(r"^\*\*[^*]+\*\*:?$")
#: Un renglón de tabla de hasta estas líneas no se parte entre dos hojas. Uno más largo
#: sí puede partirse: entero, dejaría un hueco grande al pie de la hoja (se vio el
#: 04-12-2026 en el documento para validar el mapa de defensa).
LINEAS_SIN_PARTIR = 10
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
    con_lo_que_sigue: bool = False,
) -> str:
    """Un párrafo; si trae varios renglones, van uno debajo del otro. Con
    ``con_lo_que_sigue`` no se queda solo al pie de una hoja (los títulos)."""
    ppr = f'<w:jc w:val="{alinear}"/>'
    if sangria:
        ppr = sangria + ppr
    if despues is not None:
        ppr = f'<w:spacing w:after="{despues}"/>' + ppr
    if con_lo_que_sigue:
        ppr = "<w:keepNext/>" + ppr  # el formato de Word lo pide de primero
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


def medida(texto: str, tam: int = TAM_TABLA, negrita: bool = False) -> int:
    """Lo que ocupa un texto en un renglón, en twips. Es una cuenta por clase de letra
    (dígito, mayúscula, minúscula…), con las medidas de Bookman Old Style: alcanza para
    repartir el ancho de las columnas sin tener la letra instalada."""
    em = 0.0
    for letra in texto:
        if letra.isdigit():
            em += _ANCHO_DIGITO
        elif letra.isupper():
            em += _ANCHO_MAYUSCULA
        elif letra.islower():
            em += _ANCHO_MINUSCULA
        elif letra in _ESTRECHAS:
            em += _ANCHO_ESTRECHA
        elif letra == "-":
            em += _ANCHO_GUION
        else:
            em += _ANCHO_OTRA
    # tam va en medios puntos; un punto son 20 twips.
    return round(em * tam * 10 * (_NEGRITA if negrita else 1.0))


def _visible(texto: str) -> str:
    """El texto de una celda sin las marcas de negrita y cursiva."""
    return _EN_LINEA.sub(lambda m: m.group(0).strip("*"), texto)


def anchos_de_columnas(filas: list[list[str]], con_encabezado: bool = False) -> list[int]:
    """El ancho de cada columna, en twips, según lo que trae. Siempre suman ANCHO_UTIL.

    Cada columna recibe primero lo de su palabra más larga, para que un número de
    factura o un valor en pesos no se parta en dos renglones. Lo que sobra se reparte
    según cuánto texto le falta a cada una para caber en un renglón. Si ni siquiera lo
    mínimo cabe, se reparte en proporción a lo mínimo. Antes todas las columnas medían
    lo mismo, y «HUS0000572027» salía partido en una tabla de cinco columnas
    (informe de pendientes del 04-12-2026).
    """
    columnas = max((len(f) for f in filas), default=1) or 1
    relleno = 2 * MARGEN_CELDA
    minimo = [relleno] * columnas
    maximo = [relleno] * columnas
    for n, fila in enumerate(filas):
        negrita = con_encabezado and n == 0
        for c, celda in enumerate(fila[:columnas]):
            texto = _visible(celda).strip()
            if not texto:
                continue
            palabra = max(medida(p, negrita=negrita) for p in _PALABRA.findall(texto))
            minimo[c] = max(minimo[c], round(palabra * _HOLGURA) + relleno)
            maximo[c] = max(maximo[c], round(medida(texto, negrita=negrita) * _HOLGURA) + relleno)
    maximo = [max(alto, bajo) for alto, bajo in zip(maximo, minimo, strict=True)]
    if sum(maximo) <= ANCHO_UTIL:
        base, peso = maximo, maximo  # todo cabe en un renglón: el resto, en proporción
    elif sum(minimo) >= ANCHO_UTIL:
        base, peso = [0] * columnas, minimo  # ni lo mínimo cabe
    else:
        base = minimo
        peso = [alto - bajo for alto, bajo in zip(maximo, minimo, strict=True)]
    sobra = ANCHO_UTIL - sum(base)
    total = sum(peso)
    anchos = [
        int(b + sobra * (p / total if total else 1 / columnas))
        for b, p in zip(base, peso, strict=True)
    ]
    anchos[anchos.index(max(anchos))] += ANCHO_UTIL - sum(anchos)  # lo que quitó el redondeo
    return anchos


def lineas(texto: str, ancho: int, negrita: bool = False) -> int:
    """Cuántas líneas ocupa más o menos un texto en una celda de ese ancho (en twips)."""
    util = max(ancho - 2 * MARGEN_CELDA, 1)
    return max(1, math.ceil(medida(_visible(texto), negrita=negrita) * _HOLGURA / util))


def _tabla(renglones: list[str]) -> str:
    filas = [_celdas(r) for r in renglones if not _FILA_SEPARADORA.match(r.strip())]
    con_encabezado = len(renglones) > 1 and bool(_FILA_SEPARADORA.match(renglones[1].strip()))
    columnas = max(len(f) for f in filas)
    anchos = anchos_de_columnas([f + [""] * (columnas - len(f)) for f in filas], con_encabezado)
    borde = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
    bordes = "".join(
        borde.format(b) for b in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    margen = (
        f'<w:left w:w="{MARGEN_CELDA}" w:type="dxa"/><w:right w:w="{MARGEN_CELDA}" w:type="dxa"/>'
    )
    xml = [
        f'<w:tbl><w:tblPr><w:tblW w:w="{sum(anchos)}" w:type="dxa"/>'
        f"<w:tblBorders>{bordes}</w:tblBorders>"
        # Ancho fijo: Word y LibreOffice respetan el de cada columna. Va después de los
        # bordes y antes de los márgenes de celda, que es el orden que pide Word.
        '<w:tblLayout w:type="fixed"/>'
        f"<w:tblCellMar>{margen}</w:tblCellMar>"
        "</w:tblPr><w:tblGrid>"
        + "".join(f'<w:gridCol w:w="{a}"/>' for a in anchos)
        + "</w:tblGrid>"
    ]
    for n, fila in enumerate(filas):
        es_encabezado = con_encabezado and n == 0
        # Un renglón corto no se parte entre dos hojas, y el encabezado se repite en cada una.
        largo = max(
            (lineas(t, a, es_encabezado) for t, a in zip(fila, anchos, strict=False)), default=1
        )
        entero = "<w:cantSplit/>" if es_encabezado or largo <= LINEAS_SIN_PARTIR else ""
        repetir = "<w:tblHeader/>" if es_encabezado else ""
        xml.append(f"<w:tr><w:trPr>{entero}{repetir}</w:trPr>")
        for c in range(columnas):
            texto = fila[c] if c < len(fila) else ""
            sombra = (
                '<w:shd w:val="clear" w:color="auto" w:fill="E7EEF5"/>' if es_encabezado else ""
            )
            xml.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{anchos[c]}" w:type="dxa"/>{sombra}</w:tcPr>'
                + _parrafo(
                    [texto],
                    "left",
                    negrita=es_encabezado,
                    tam=TAM_TABLA,
                    despues=0,
                    con_lo_que_sigue=es_encabezado,  # el encabezado no queda solo al pie
                )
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
                # Después de keepNext, si lo hay: el formato de Word pide ese orden.
                trozo = re.sub(
                    r"(<w:pPr>(?:<w:keepNext/>)?)", r"\1<w:pageBreakBefore/>", trozo, count=1
                )
            salto = False
        xml.append(trozo)

    for bloque in bloques:
        pendientes: list[str] = []

        def soltar() -> None:
            if pendientes:
                etiqueta = len(pendientes) == 1 and bool(_ETIQUETA.match(pendientes[0].strip()))
                poner(
                    _parrafo(
                        list(pendientes),
                        "both" if len(pendientes) == 1 else "left",
                        con_lo_que_sigue=etiqueta,
                    )
                )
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
                poner(
                    _parrafo(
                        [r[3:].strip()], "left", negrita=True, despues=120, con_lo_que_sigue=True
                    )
                )
            elif r.startswith("# "):
                soltar()
                poner(
                    _parrafo([r[2:].strip()], "center", negrita=True, tam=24, con_lo_que_sigue=True)
                )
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
