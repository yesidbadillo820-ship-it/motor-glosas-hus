"""Convierte un documento .md del repositorio en Word (.docx).

30-09-2026. Yesid pidió el plan del motor «ojalá en un Word»: los documentos
del repositorio están en Markdown, que en el PC se lee como texto con
asteriscos. Esto los pasa a Word con títulos, listas, tablas y negrillas, para
leerlos, imprimirlos o reenviarlos.

Uso (en cualquier PC con Python, sesión normal):

    python tools\\md_a_word.py docs\\PLAN_MOTOR_SIN_IA_DE_PAGO.md
    python tools\\md_a_word.py docs\\PLAN_MOTOR_SIN_IA_DE_PAGO.md --salida "D:\\plan.docx"

Sin `--salida`, el Word queda al lado del .md, con el mismo nombre. Al pie de
cada página dice de qué archivo salió y cuándo se generó, para que quien lo
abra dentro de seis meses sepa si está al día.

Entiende lo que usan los documentos del repositorio: títulos (#, ##, ###),
párrafos, listas con viñetas o números (con sangría), tablas, citas (>),
bloques de código (```), **negrilla**, `código` y ~~tachado~~.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

_AZUL = RGBColor(0x1F, 0x3A, 0x5F)
_GRIS = RGBColor(0x55, 0x55, 0x55)

# **negrilla**, `código`, ~~tachado~~ (en ese orden de prioridad).
_EN_LINEA = re.compile(r"(\*\*.+?\*\*|~~.+?~~|`[^`]+`)")
_VINETA = re.compile(r"^(\s*)[-*]\s+(.*)$")
_NUMERO = re.compile(r"^(\s*)(\d+)\.\s+(.*)$")
_SEPARADOR_TABLA = re.compile(r"^\s*\|?\s*:?-{3,}")


def _texto_con_formato(parrafo, texto: str, negrilla: bool = False, tachado: bool = False) -> None:
    """Agrega `texto` al párrafo respetando **negrilla**, `código` y ~~tachado~~,
    también uno dentro de otro («~~**hecho**~~», «**corra `esto`**»)."""
    for pedazo in _EN_LINEA.split(texto):
        if not pedazo:
            continue
        if pedazo.startswith("**") and pedazo.endswith("**") and len(pedazo) > 4:
            _texto_con_formato(parrafo, pedazo[2:-2], True, tachado)
        elif pedazo.startswith("~~") and pedazo.endswith("~~") and len(pedazo) > 4:
            _texto_con_formato(parrafo, pedazo[2:-2], negrilla, True)
        elif pedazo.startswith("`") and pedazo.endswith("`") and len(pedazo) > 2:
            run = parrafo.add_run(pedazo[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
            run.bold = negrilla
            run.font.strike = tachado
        else:
            run = parrafo.add_run(pedazo)
            run.bold = negrilla
            run.font.strike = tachado


def _sombrear(celda, color_hex: str) -> None:
    tc_pr = celda._tc.get_or_add_tcPr()
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:color"), "auto")
    sombra.set(qn("w:fill"), color_hex)
    tc_pr.append(sombra)


def _celdas(linea: str) -> list[str]:
    linea = linea.strip()
    if linea.startswith("|"):
        linea = linea[1:]
    if linea.endswith("|"):
        linea = linea[:-1]
    return [c.strip() for c in linea.split("|")]


def _tabla(doc: Document, filas: list[list[str]]) -> None:
    columnas = max(len(f) for f in filas)
    tabla = doc.add_table(rows=len(filas), cols=columnas)
    tabla.style = "Table Grid"
    tabla.autofit = False
    # Cada columna, ancha según lo que lleva (el «#» angosto, el «Qué» ancho).
    largo = [
        min(max((len(f[j]) if j < len(f) else 0) for f in filas), 120) + 4 for j in range(columnas)
    ]
    anchos = [max(0.5, 6.5 * x / sum(largo)) for x in largo]
    for j, ancho in enumerate(anchos):
        tabla.columns[j].width = Inches(ancho)  # Word y LibreOffice leen esta
    for i, fila in enumerate(filas):
        for j in range(columnas):
            celda = tabla.cell(i, j)
            celda.width = Inches(anchos[j])
            celda.text = ""
            p = celda.paragraphs[0]
            _texto_con_formato(p, fila[j] if j < len(fila) else "", negrilla=(i == 0))
            for run in p.runs:
                run.font.size = Pt(9.5)
            if i == 0:
                _sombrear(celda, "DCE6F1")
    doc.add_paragraph()


def _pie(doc: Document, origen: str) -> None:
    pie = doc.sections[0].footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = pie.add_run(
        f"Generado desde {origen} el {datetime.now():%d-%m-%Y %H:%M}. "
        "Si el archivo del repositorio cambió después, esta copia está vieja."
    )
    run.font.size = Pt(8)
    run.font.color.rgb = _GRIS


def convertir(md: str, origen: str) -> Document:
    """El documento Word de un texto Markdown (solo lo que usan los .md del repo)."""
    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(11)
    _pie(doc, origen)

    lineas = md.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        limpia = linea.strip()

        if limpia.startswith("```"):
            i += 1
            codigo: list[str] = []
            while i < len(lineas) and not lineas[i].strip().startswith("```"):
                codigo.append(lineas[i])
                i += 1
            p = doc.add_paragraph()
            run = p.add_run("\n".join(codigo))
            run.font.name = "Consolas"
            run.font.size = Pt(9)
            i += 1
            continue

        if not limpia or limpia == "---":
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", limpia)
        if m:
            nivel = len(m.group(1))
            titulo = doc.add_heading(level=0 if nivel == 1 else nivel - 1)
            _texto_con_formato(titulo, m.group(2))
            for run in titulo.runs:
                run.font.color.rgb = _AZUL
            i += 1
            continue

        if limpia.startswith("|") and i + 1 < len(lineas) and _SEPARADOR_TABLA.match(lineas[i + 1]):
            filas = [_celdas(linea)]
            i += 2
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                filas.append(_celdas(lineas[i]))
                i += 1
            _tabla(doc, filas)
            continue

        if limpia.startswith(">"):
            cita: list[str] = []
            while i < len(lineas) and lineas[i].strip().startswith(">"):
                cita.append(lineas[i].strip()[1:].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(24)
            _texto_con_formato(p, " ".join(cita))
            for run in p.runs:
                run.italic = True
                run.font.color.rgb = _GRIS
            continue

        m_v, m_n = _VINETA.match(linea), _NUMERO.match(linea)
        if m_v or m_n:
            sangria = len((m_v or m_n).group(1))
            texto = m_v.group(2) if m_v else m_n.group(3)
            # Las líneas que siguen con más sangría y sin viñeta son del mismo punto.
            i += 1
            while (
                i < len(lineas)
                and lineas[i].strip()
                and not _VINETA.match(lineas[i])
                and not _NUMERO.match(lineas[i])
                and len(lineas[i]) - len(lineas[i].lstrip()) > sangria
            ):
                texto += " " + lineas[i].strip()
                i += 1
            nivel = min(sangria // 2, 2)
            if m_v:
                estilo_lista = "List Bullet" if nivel == 0 else f"List Bullet {nivel + 1}"
            else:
                estilo_lista = "List Number" if nivel == 0 else f"List Number {nivel + 1}"
            p = doc.add_paragraph(style=estilo_lista)
            _texto_con_formato(p, texto)
            continue

        # Párrafo: se juntan las líneas seguidas hasta una en blanco o un bloque nuevo.
        texto = limpia
        i += 1
        while i < len(lineas):
            sig = lineas[i].strip()
            if (
                not sig
                or sig == "---"
                or sig.startswith(("#", "|", ">", "```"))
                or _VINETA.match(lineas[i])
                or _NUMERO.match(lineas[i])
            ):
                break
            texto += " " + sig
            i += 1
        _texto_con_formato(doc.add_paragraph(), texto)

    return doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("md", help="el documento .md")
    parser.add_argument("--salida", help="dónde dejar el Word (por defecto, al lado del .md)")
    args = parser.parse_args(argv)

    origen = Path(args.md)
    if not origen.is_file():
        print(f"No encuentro {origen}.")
        return 2
    salida = Path(args.salida) if args.salida else origen.with_suffix(".docx")
    raiz = Path(__file__).resolve().parents[1]
    try:
        nombre = origen.resolve().relative_to(raiz).as_posix()
    except ValueError:
        nombre = origen.name
    convertir(origen.read_text(encoding="utf-8"), nombre).save(str(salida))
    print(f"Word: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
