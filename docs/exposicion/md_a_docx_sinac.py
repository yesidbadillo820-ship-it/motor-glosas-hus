"""La exposición integral en Word, con el membrete de SINAC SC SAS.

Toma ``docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`` y arma
``docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.docx`` sobre la plantilla de la
habilidad oficios-sinac (logo, «S» de fondo y pie, sin tocarlos), igual que
``armar_oficio.py``: copia la plantilla y solo cambia el cuerpo. Lo pidió Yesid
el 09-11-2026: «pásamelo también en Word para presentarlo».

Además de lo que hace el oficio sencillo:
- títulos de capítulo con nivel de esquema (el panel de navegación de Word los
  muestra) y el índice con enlaces a cada capítulo;
- listas anidadas, citas, tablas con anchos según el contenido y encabezado que
  se repite en cada hoja;
- bloques de código en letra fija;
- los diagramas como imágenes (``img/``, dibujados con ``diagramas.html``), en
  lugar del texto Mermaid y de los dos dibujos en texto que no caben a lo ancho
  de la hoja. Las frases «La misma … en texto» y su bloque no se ponen, porque
  en Word el dibujo sí se ve.

Solo usa la biblioteca estándar de Python. Se corre desde la raíz del repositorio:

    python docs/exposicion/md_a_docx_sinac.py

Cuando cambie el .md, se vuelve a correr y se sube el .docx nuevo junto con el .md.
"""

from __future__ import annotations

import math
import re
import struct
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

FUENTE = "Bookman Old Style"
FIJA = "Consolas"
EMOJI = "Segoe UI Emoji"
AZUL = "1B4F72"
AZUL2 = "2B6A8F"
ENLACE = "1F5F8B"
CELESTE = "E3F2FB"
MARGEN_SUPERIOR = 2400  # 4,23 cm, como armar_oficio.py
ANCHO_UTIL = 12240 - 2 * 1701  # twips: hoja carta con los márgenes de la plantilla
EMU_POR_TWIP = 635

# Los diagramas, en el orden en que aparecen los bloques que reemplazan.
# (archivo, texto alternativo, pie de figura, ancho en cm)
FIGURAS = {
    "integracion": [
        (
            "d4.png",
            "Cómo se integra el motor en el hospital",
            "Figura 1. Cómo se integra el motor en el hospital.",
            15.59,
        )
    ],
    "mermaid1": [
        (
            "d1.png",
            "El camino de una glosa, paso a paso",
            "Figura 2. El camino de una glosa, desde que llega hasta el historial.",
            14.6,
        )
    ],
    "bot": [
        (
            "d5.png",
            "Cómo se lanza un bot desde la página",
            "Figura 3. Cómo se lanza un bot desde la página.",
            15.59,
        )
    ],
    "mermaid2": [
        (
            "d2.png",
            "Cómo se relacionan los componentes",
            "Figura 4. Cómo se relacionan los componentes.",
            15.59,
        )
    ],
    "mermaid3": [
        (
            "d3a.png",
            "El recorrido de una factura, primera parte",
            "Figura 5. El recorrido de una factura por los componentes (primera parte).",
            15.59,
        ),
        (
            "d3b.png",
            "El recorrido de una factura, segunda parte",
            "Figura 6. El recorrido de una factura por los componentes (segunda parte).",
            15.59,
        ),
    ],
}
# Frases que en el .md presentan la versión en texto de un dibujo. En Word el
# dibujo sí se ve, así que la frase y el bloque de texto que sigue no se ponen.
RESPALDOS_EN_TEXTO = {
    "La misma secuencia, en texto, por si el dibujo no se ve:",
    "La misma idea, en texto:",
}

_EMOJI = re.compile("([\U0001f300-\U0001faff☀-➿⬀-⯿]️?)")
_MARCA = re.compile(r"^(\s*)([-*]|\d{1,3}[.)])\s+(.*)$")
_SEPARADOR = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def slug(texto: str) -> str:
    """El ancla que GitHub le da a un título (para los enlaces del índice)."""
    t = texto.strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def sin_marcas(texto: str) -> str:
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    return t.replace("**", "").replace("`", "").replace("~~", "").replace("*", "")


class Documento:
    def __init__(self, carpeta_png: Path):
        self.xml: list[str] = []
        self.salto = False
        self.marcadores: dict[str, str] = {}
        self.n_marcador = 0
        self.imagenes: list[tuple[str, Path]] = []  # (rId, ruta)
        self.n_dibujo = 1000
        self.carpeta_png = carpeta_png
        self.titulo_documento = ""

    # ------------------------------------------------------------ texto
    def runs(self, texto: str, base: dict | None = None) -> str:
        """El texto con **negrita**, *cursiva*, ~~tachado~~, `código` y enlaces."""
        base = dict(base or {})
        out: list[str] = []
        i, n = 0, len(texto)
        estado = {"b": base.get("b", False), "i": base.get("i", False), "s": False}
        buf: list[str] = []

        def soltar():
            if buf:
                out.append(self._run("".join(buf), {**base, **estado}))
                buf.clear()

        while i < n:
            c = texto[i]
            if c == "`":
                j = texto.find("`", i + 1)
                if j > i:
                    soltar()
                    out.append(self._run(texto[i + 1 : j], {**base, **estado, "code": True}))
                    i = j + 1
                    continue
            if texto.startswith("**", i):
                soltar()
                estado["b"] = not estado["b"]
                i += 2
                continue
            if texto.startswith("~~", i):
                soltar()
                estado["s"] = not estado["s"]
                i += 2
                continue
            if c == "*":
                abre = not estado["i"] and i + 1 < n and not texto[i + 1].isspace()
                cierra = estado["i"] and i > 0 and not texto[i - 1].isspace()
                if abre or cierra:
                    soltar()
                    estado["i"] = not estado["i"]
                    i += 1
                    continue
            if c == "[":
                m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", texto[i:])
                if m:
                    soltar()
                    destino = m.group(2)
                    interno = self.runs(m.group(1), {**base, **estado, "link": True})
                    if destino.startswith("#"):
                        nombre = self.marcadores.get(destino[1:])
                        if nombre:
                            out.append(
                                f'<w:hyperlink w:anchor="{nombre}" w:history="1">{interno}</w:hyperlink>'
                            )
                        else:
                            out.append(interno)
                    else:
                        out.append(interno)
                    i += m.end()
                    continue
            if texto.startswith("<br/>", i) or texto.startswith("<br>", i):
                soltar()
                out.append("<w:r><w:br/></w:r>")
                i += 5 if texto.startswith("<br/>", i) else 4
                continue
            buf.append(c)
            i += 1
        soltar()
        return "".join(out)

    def _run(self, texto: str, f: dict) -> str:
        partes = []
        for trozo in _EMOJI.split(texto):
            if not trozo:
                continue
            es_emoji = bool(_EMOJI.fullmatch(trozo))
            fuente = EMOJI if es_emoji else (FIJA if f.get("code") else FUENTE)
            props = f'<w:rFonts w:ascii="{fuente}" w:hAnsi="{fuente}" w:eastAsia="{fuente}" w:cs="{fuente}"/>'
            if f.get("b"):
                props += "<w:b/><w:bCs/>"
            if f.get("i"):
                props += "<w:i/><w:iCs/>"
            if f.get("s"):
                props += "<w:strike/>"
            color = f.get("color")
            if f.get("link"):
                color = ENLACE
            elif f.get("code") and not es_emoji:
                color = color or "7A2E2E"
            if color:
                props += f'<w:color w:val="{color}"/>'
            tam = f.get("tam", 22)
            if f.get("code") and not es_emoji:
                tam = max(tam - 2, 14)
            props += f'<w:sz w:val="{tam}"/><w:szCs w:val="{tam}"/>'
            if f.get("link") and not f.get("sin_u"):
                props += '<w:u w:val="single"/>'
            partes.append(
                f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(trozo)}</w:t></w:r>'
            )
        return "".join(partes)

    # ------------------------------------------------------------ bloques
    SALTO = "\x00SALTO\x00"

    def poner(self, trozo: str) -> None:
        if self.salto:
            if trozo.startswith("<w:tbl>"):
                self.xml.append(
                    '<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:after="0"/></w:pPr></w:p>'
                )
            else:
                trozo = trozo.replace(self.SALTO, "<w:pageBreakBefore/>", 1)
            self.salto = False
        self.xml.append(trozo.replace(self.SALTO, ""))

    def parrafo(
        self,
        contenido_runs: str,
        *,
        jc="both",
        antes=0,
        despues=120,
        linea=264,
        izq=0,
        colgante=0,
        derecha=0,
        seguir=False,
        entero=False,
        borde="",
        sombra="",
        tabs="",
        esquema=None,
    ) -> str:
        """Un párrafo. Las propiedades van en el orden que exige Word."""
        ppr = (
            ("<w:keepNext/>" if seguir else "") + ("<w:keepLines/>" if entero else "") + self.SALTO
        )
        ppr += borde + sombra + tabs
        ppr += f'<w:spacing w:before="{antes}" w:after="{despues}" w:line="{linea}" w:lineRule="auto"/>'
        if izq or colgante or derecha:
            ppr += (
                f'<w:ind w:left="{izq}" w:right="{derecha}"'
                + (f' w:hanging="{colgante}"' if colgante else "")
                + "/>"
            )
        ppr += f'<w:jc w:val="{jc}"/>'
        if esquema is not None:
            ppr += f'<w:outlineLvl w:val="{esquema}"/>'
        rpr = f'<w:rPr><w:rFonts w:ascii="{FUENTE}" w:hAnsi="{FUENTE}" w:eastAsia="{FUENTE}" w:cs="{FUENTE}"/></w:rPr>'
        return f"<w:p><w:pPr>{ppr}{rpr}</w:pPr>{contenido_runs}</w:p>"

    def regla(self) -> None:
        borde = '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="A6B8C8"/></w:pBdr>'
        self.poner(self.parrafo("", antes=120, despues=200, linea=240, borde=borde))

    def titulo(self, nivel: int, texto: str) -> None:
        nombre = None
        if nivel >= 2:
            self.n_marcador += 1
            nombre = f"_cap{self.n_marcador:03d}"
        tam = {1: 44, 2: 32, 3: 26, 4: 23}[nivel]
        color = AZUL if nivel <= 3 else AZUL2
        base = {"b": True, "tam": tam, "color": color}
        cuerpo = self.runs(texto, base)
        if nombre:
            cuerpo = (
                f'<w:bookmarkStart w:id="{self.n_marcador}" w:name="{nombre}"/>'
                + cuerpo
                + f'<w:bookmarkEnd w:id="{self.n_marcador}"/>'
            )
        if nivel == 1:
            self.poner(self.parrafo(cuerpo, jc="center", antes=600, despues=200, linea=276))
            return
        k = dict(jc="left", linea=252, seguir=True, entero=True, esquema=nivel - 2)
        if nivel == 2:
            borde = (
                '<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="74C4EA"/></w:pBdr>'
            )
            self.poner(self.parrafo(cuerpo, antes=0, despues=240, borde=borde, **k))
        elif nivel == 3:
            self.poner(self.parrafo(cuerpo, antes=280, despues=120, **k))
        else:
            self.poner(self.parrafo(cuerpo, antes=220, despues=80, **k))

    def texto(self, t: str, izq=0, jc="both") -> None:
        self.poner(self.parrafo(self.runs(t), izq=izq, jc=jc))

    def item(self, marca: str, t: str, nivel: int) -> None:
        izq = 425 + nivel * 400
        colg = 283
        tab = f'<w:tabs><w:tab w:val="left" w:pos="{izq}"/></w:tabs>'
        marca_runs = self._run(marca, {"tam": 22, "color": AZUL2 if marca in "•–" else None})
        cuerpo = (
            marca_runs
            + f'<w:r><w:rPr><w:rFonts w:ascii="{FUENTE}" w:hAnsi="{FUENTE}"/></w:rPr><w:tab/></w:r>'
            + self.runs(t)
        )
        self.poner(self.parrafo(cuerpo, despues=70, izq=izq, colgante=colg, tabs=tab))

    def entrada_indice(self, t: str) -> None:
        self.poner(
            self.parrafo(self.runs(t, {"tam": 22, "sin_u": True}), jc="left", despues=100, izq=284)
        )

    def cita(self, lineas: list[str]) -> None:
        bloques, actual = [], []
        for ln in lineas:
            if ln.strip():
                actual.append(ln.strip())
            elif actual:
                bloques.append(" ".join(actual))
                actual = []
        if actual:
            bloques.append(" ".join(actual))
        for k, b in enumerate(bloques):
            borde = (
                '<w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="2FAA5F"/></w:pBdr>'
            )
            sombra = '<w:shd w:val="clear" w:color="auto" w:fill="F1F8F3"/>'
            self.poner(
                self.parrafo(
                    self.runs(b),
                    izq=340,
                    derecha=170,
                    antes=120 if k == 0 else 0,
                    despues=160 if k == len(bloques) - 1 else 80,
                    borde=borde,
                    sombra=sombra,
                )
            )

    def codigo(self, lineas: list[str], izq=0) -> None:
        largo = max((len(x) for x in lineas), default=1)
        ancho_pt = (ANCHO_UTIL - izq) / 20
        tam_pt = min(9.0, math.floor(ancho_pt / (max(largo, 1) * 0.55) * 2) / 2)
        tam = int(tam_pt * 2)
        props = (
            f'<w:rFonts w:ascii="{FIJA}" w:hAnsi="{FIJA}" w:eastAsia="{FIJA}" w:cs="{FIJA}"/>'
            f'<w:color w:val="1E2B3C"/><w:sz w:val="{tam}"/><w:szCs w:val="{tam}"/>'
        )
        partes = []
        for k, ln in enumerate(lineas):
            if k:
                partes.append(f"<w:r><w:rPr>{props}</w:rPr><w:br/></w:r>")
            partes.append(
                f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(ln)}</w:t></w:r>'
            )
        borde = (
            '<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="D5DCE4"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="4" w:color="D5DCE4"/></w:pBdr>'
        )
        sombra = '<w:shd w:val="clear" w:color="auto" w:fill="F4F6F8"/>'
        self.poner(
            self.parrafo(
                "".join(partes),
                jc="left",
                antes=60,
                despues=160,
                linea=240,
                izq=izq,
                entero=True,
                borde=borde,
                sombra=sombra,
            )
        )

    def figura(self, clave: str) -> None:
        for archivo, alt, pie, ancho_cm in FIGURAS[clave]:
            self.imagen(self.carpeta_png / archivo, alt, pie, ancho_cm)

    def imagen(self, ruta: Path, alt: str, pie: str, ancho_cm: float = 15.59) -> None:
        """Una imagen centrada, al ancho pedido, con su pie de figura debajo."""
        archivo = ruta.name
        w_px, h_px = tamano_png(ruta)
        cx = int(ancho_cm * 360000)
        cy = int(cx * h_px / w_px)
        rid = f"rIdFig{len(self.imagenes) + 1}"
        self.imagenes.append((rid, ruta))
        self.n_dibujo += 1
        n = self.n_dibujo
        dibujo = (
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{n}" name="Figura {n}" descr="{escape(alt)}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="{archivo}" descr="{escape(alt)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
        )
        self.poner(self.parrafo(dibujo, jc="center", antes=120, despues=60, linea=240, seguir=True))
        self.poner(
            self.parrafo(
                self.runs(pie, {"i": True, "tam": 19, "color": "4B5563"}),
                jc="center",
                despues=200,
                linea=240,
            )
        )

    def tabla(self, renglones: list[str], izq=0) -> None:
        filas = [celdas(r) for r in renglones if not _SEPARADOR.match(r.strip())]
        con_encabezado = len(renglones) > 1 and bool(_SEPARADOR.match(renglones[1].strip()))
        alineacion = []
        if con_encabezado:
            for c in celdas(renglones[1]):
                c = c.strip()
                alineacion.append(
                    "center"
                    if c.startswith(":") and c.endswith(":")
                    else "right"
                    if c.endswith(":")
                    else "left"
                )
        if con_encabezado and all(not c for c in filas[0]):
            filas = filas[1:]
            con_encabezado = False
        columnas = max(len(f) for f in filas)
        for f in filas:
            f.extend([""] * (columnas - len(f)))
        ancho_total = ANCHO_UTIL - izq
        pesos = []
        for c in range(columnas):
            largos = [len(sin_marcas(f[c])) for f in filas]
            largo = max(largos)
            medio = sum(largos) / len(largos)
            pesos.append(max(6.0, min(55.0, 0.55 * largo + 0.45 * medio)) ** 0.85)
        # Ninguna columna más angosta que su palabra más larga (sin contar el código,
        # que sí se puede partir): así no sale «Identificació / n».
        minimos = []
        for c in range(columnas):
            palabra = 0
            for f in filas:
                texto = re.sub(r"`[^`]*`", " ", f[c])
                texto = sin_marcas(texto)
                for pal in texto.split():
                    palabra = max(palabra, min(len(pal), 16))
            minimos.append(max(700, palabra * 125 + 190))
        if sum(minimos) > ancho_total:
            factor = ancho_total / sum(minimos)
            minimos = [int(m * factor) for m in minimos]
        sobra = ancho_total - sum(minimos)
        total = sum(pesos)
        ideales = [ancho_total * p / total for p in pesos]
        faltan = [max(0.0, ideal - m) for ideal, m in zip(ideales, minimos)]
        suma_faltan = sum(faltan) or 1.0
        anchos = [int(m + sobra * f / suma_faltan) for m, f in zip(minimos, faltan)]
        anchos[anchos.index(max(anchos))] += ancho_total - sum(anchos)
        borde = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="A6B8C8"/>'
        bordes = "".join(
            borde.format(b) for b in ("top", "left", "bottom", "right", "insideH", "insideV")
        )
        xml = [
            f'<w:tbl><w:tblPr><w:tblW w:w="{ancho_total}" w:type="dxa"/>'
            + (f'<w:tblInd w:w="{izq}" w:type="dxa"/>' if izq else "")
            + f'<w:tblBorders>{bordes}</w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="85" w:type="dxa"/>'
            '<w:bottom w:w="40" w:type="dxa"/><w:right w:w="85" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
            "</w:tblPr><w:tblGrid>"
            + "".join(f'<w:gridCol w:w="{a}"/>' for a in anchos)
            + "</w:tblGrid>"
        ]
        for n, fila in enumerate(filas):
            enc = con_encabezado and n == 0
            xml.append("<w:tr>" + ("<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if enc else ""))
            for c in range(columnas):
                sombra = f'<w:shd w:val="clear" w:color="auto" w:fill="{CELESTE}"/>' if enc else ""
                cuerpo = self.runs(fila[c], {"b": enc, "tam": 20})
                jc = alineacion[c] if c < len(alineacion) else "left"
                par = self.parrafo(cuerpo, jc=jc, despues=0, linea=240)
                xml.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{anchos[c]}" w:type="dxa"/>{sombra}</w:tcPr>{par}</w:tc>'
                )
            xml.append("</w:tr>")
        xml.append("</w:tbl>")
        self.poner("".join(xml))
        # Word pide un párrafo entre una tabla y lo que sigue.
        self.xml.append(self.parrafo("", despues=60, linea=240))


def celdas(renglon: str) -> list[str]:
    r = renglon.strip()
    if r.startswith("|"):
        r = r[1:]
    if r.endswith("|"):
        r = r[:-1]
    return [c.strip() for c in r.split("|")]


def tamano_png(ruta: Path) -> tuple[int, int]:
    with open(ruta, "rb") as f:
        cab = f.read(24)
    return struct.unpack(">II", cab[16:24])


# ---------------------------------------------------------------- lectura del .md


def convertir(md: str, doc: Documento, carpeta_md: Path | None = None) -> None:
    lineas = md.replace("\r\n", "\n").split("\n")
    # Primera pasada: los marcadores de los títulos, para que el índice los encuentre.
    n = 0
    en_codigo = False
    for ln in lineas:
        if ln.lstrip().startswith("```"):
            en_codigo = not en_codigo
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", ln)
        if m and not en_codigo:
            n += 1
            doc.marcadores.setdefault(slug(m.group(2)), f"_cap{n:03d}")

    i = 0
    pila: list[tuple[int, int]] = []  # (sangría de la marca, columna del texto)
    n_mermaid = 0
    seccion = ""
    en_portada = False  # entre el título (#) y el primer capítulo (##)
    saltar_codigo = False
    while i < len(lineas):
        ln = lineas[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        sangria = len(ln) - len(ln.lstrip(" "))

        # Bloque de código
        if s.startswith("```"):
            lang = s[3:].strip()
            j = i + 1
            cuerpo = []
            while j < len(lineas) and not lineas[j].strip().startswith("```"):
                cuerpo.append(
                    lineas[j][sangria:] if lineas[j][:sangria].strip() == "" else lineas[j]
                )
                j += 1
            i = j + 1
            if saltar_codigo:
                saltar_codigo = False
                continue
            if lang == "mermaid":
                n_mermaid += 1
                doc.figura(f"mermaid{n_mermaid}")
            elif any("Personas" in c and "┌" in c for c in cuerpo):
                doc.figura("integracion")
            elif any("Página (tarjeta del bot)" in c for c in cuerpo):
                doc.figura("bot")
            else:
                izq = (425 + (len(pila) - 1) * 400) if (pila and sangria) else 0
                doc.codigo(cuerpo, izq=izq)
            continue

        if s == "---":
            pila.clear()
            k = i + 1
            while k < len(lineas) and not lineas[k].strip():
                k += 1
            if k < len(lineas) and lineas[k].startswith("## "):
                doc.salto = True
            else:
                doc.regla()
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m and sangria == 0:
            pila.clear()
            nivel = len(m.group(1))
            seccion = m.group(2)
            en_portada = nivel == 1
            if nivel == 1:
                doc.titulo_documento = m.group(2).strip()
            doc.titulo(nivel, m.group(2))
            i += 1
            continue

        if s.startswith("|"):
            tabla = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                tabla.append(lineas[i])
                i += 1
            izq = (425 + (len(pila) - 1) * 400) if (pila and sangria) else 0
            doc.tabla(tabla, izq=izq)
            continue

        img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s)
        if img and sangria == 0:
            pila.clear()
            ruta = (carpeta_md or Path(".")) / img.group(2)
            pie = img.group(1).strip()
            doc.imagen(ruta, pie, pie)
            i += 1
            continue

        if s.startswith(">"):
            cita = []
            while i < len(lineas) and lineas[i].strip().startswith(">"):
                cita.append(lineas[i].strip()[1:])
                i += 1
            doc.cita(cita)
            continue

        mm = _MARCA.match(ln)
        if mm:
            ind = len(mm.group(1))
            marca = mm.group(2)
            col = ind + len(marca) + 1
            while pila:
                m_ind, m_col = pila[-1]
                if ind >= m_col:
                    break  # anidada
                pila.pop()
                if ind >= m_ind:
                    break  # hermana
            nivel = len(pila)
            pila.append((ind, col))
            texto = [mm.group(3).strip()]
            i += 1
            while i < len(lineas):
                sig = lineas[i]
                if (
                    not sig.strip()
                    or _MARCA.match(sig)
                    or sig.strip().startswith(("```", "|", ">"))
                ):
                    break
                if re.match(r"^#{1,4}\s", sig.strip()) and not sig.startswith(" "):
                    break
                texto.append(sig.strip())
                i += 1
            t = " ".join(texto)
            if seccion == "Contenido" and re.fullmatch(r"\[[^\]]+\]\(#[^)]+\)", t):
                doc.entrada_indice(t)
                continue
            if marca in ("-", "*"):
                simbolo = "•" if nivel == 0 else ("–" if nivel == 1 else "◦")
            else:
                simbolo = marca
            doc.item(simbolo, t, nivel)
            continue

        # Párrafo (dentro de una lista si viene con sangría)
        texto = [s]
        i += 1
        while i < len(lineas):
            sig = lineas[i]
            if (
                not sig.strip()
                or _MARCA.match(sig)
                or sig.strip().startswith(("```", "|", ">", "#"))
            ):
                break
            if sig.strip() == "---":
                break
            texto.append(sig.strip())
            i += 1
        t = " ".join(texto)
        if en_portada:
            doc.texto(t, jc="center")
            continue
        if t in RESPALDOS_EN_TEXTO:
            saltar_codigo = True
            continue
        if sangria and pila:
            # el párrafo pertenece al ítem más hondo cuya columna de texto alcanza
            while pila and sangria < pila[-1][1] - 1:
                pila.pop()
            izq = 425 + (len(pila) - 1) * 400 if pila else 0
            doc.texto(t, izq=izq)
        else:
            pila.clear()
            doc.texto(t)


def armar(md_path: Path, salida: Path, plantilla: Path, carpeta_png: Path) -> Path:
    doc = Documento(carpeta_png)
    convertir(md_path.read_text(encoding="utf-8"), doc, md_path.parent)
    with zipfile.ZipFile(plantilla) as zin:
        documento = zin.read("word/document.xml").decode("utf-8")
        inicio = documento.index("<w:body>") + len("<w:body>")
        sect = documento.rindex("<w:sectPr")
        seccion = documento[sect : documento.index("</w:body>")]
        seccion = re.sub(r'w:top="\d+"', f'w:top="{MARGEN_SUPERIOR}"', seccion, count=1)
        cuerpo = "".join(doc.xml).replace(Documento.SALTO, "")
        nuevo = documento[:inicio] + cuerpo + seccion + documento[documento.index("</w:body>") :]

        rels = zin.read("word/_rels/document.xml.rels").decode("utf-8")
        extra = "".join(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{ruta.name}"/>'
            for rid, ruta in doc.imagenes
        )
        rels = rels.replace("</Relationships>", extra + "</Relationships>")
        tipos = zin.read("[Content_Types].xml").decode("utf-8")
        if 'Extension="png"' not in tipos:
            tipos = tipos.replace(
                '<Default Extension="jpg"',
                '<Default Extension="png" ContentType="image/png"/><Default Extension="jpg"',
                1,
            )
        core = zin.read("docProps/core.xml").decode("utf-8")
        core = core.replace(
            "<dc:title></dc:title>",
            f"<dc:title>{escape(doc.titulo_documento)}</dc:title>",
        )

        salida.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                nombre = info.filename
                if nombre == "word/document.xml":
                    datos = nuevo.encode("utf-8")
                elif nombre == "word/_rels/document.xml.rels":
                    datos = rels.encode("utf-8")
                elif nombre == "[Content_Types].xml":
                    datos = tipos.encode("utf-8")
                elif nombre == "docProps/core.xml":
                    datos = core.encode("utf-8")
                else:
                    datos = zin.read(nombre)
                zout.writestr(info, datos, compress_type=zipfile.ZIP_DEFLATED)
            for _rid, ruta in doc.imagenes:
                zout.write(ruta, f"word/media/{ruta.name}")
    return salida


RAIZ = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description="La exposición integral en Word con el membrete SINAC.")
    p.add_argument(
        "--md", type=Path, default=RAIZ / "docs" / "EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md"
    )
    p.add_argument(
        "--salida", type=Path, default=RAIZ / "docs" / "EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.docx"
    )
    p.add_argument(
        "--plantilla",
        type=Path,
        default=RAIZ
        / ".claude"
        / "skills"
        / "oficios-sinac"
        / "plantilla"
        / "FORMATO_OFICIOS_SINAC.docx",
    )
    p.add_argument("--imagenes", type=Path, default=Path(__file__).resolve().parent / "img")
    a = p.parse_args(argv)
    print(f"Listo: {armar(a.md, a.salida, a.plantilla, a.imagenes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
