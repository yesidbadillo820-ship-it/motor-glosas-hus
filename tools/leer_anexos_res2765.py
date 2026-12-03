"""Los anexos 2 y 3 de la Resolución 2765 de 2025, como datos del motor (tarea 54).

El Anexo 2 es el «Listado de procedimientos en salud financiados con recursos de la UPC»:
viene por categorías CUPS («04.0.3.»), y algunas traen una nota con las subcategorías que
NO están financiadas («salvo la Subcategoría 04.0.3.02»). El Anexo 3 es el «Listado de
procedimientos de laboratorio clínico financiados con recursos de la UPC»: viene código por
código («90.1.0.01»). Con los dos, el motor puede decir si un procedimiento o un examen de
laboratorio objetado por cobertura (CO0801, CO0201…) está financiado con la UPC, con la
página de la norma, en vez de dejarlo a la IA.

DE DÓNDE SALE. La copia escaneada y firmada de la resolución con sus cuatro anexos (151
páginas), la misma del Anexo 1 (`app/data/pbs_res2765_2025_anexo1.json`):
https://normograma.com/documentospdf/PDF/R_MSPS_2765_2025.pdf. El texto es el del
reconocimiento de caracteres que trae el PDF (`pdftotext -layout`).

QUÉ SE LIMPIA, Y QUÉ NO.
- Los códigos: comas por puntos («01,0.1.» → «01.0.1»), espacios sobrantes («09.0.1 .») y
  rayas pegadas a la izquierda («__ 49.2.1.»). Un código que no tiene la forma de un CUPS
  no entra, y se cuenta en el informe.
- Las notas. La de una categoría del Anexo 2 dice qué subcategorías NO están financiadas.
  Cada una va a la categoría que le da su propio código. Si la nota nombra otra, se deja
  un aviso: la de la anoscopia (49.2.1.02) nombra la 45.6.5, que es la nota de arriba
  copiada. Una nota que no es de «salvo» es una condición del código de arriba. En el
  Anexo 3, el 90.8.8.56 solo está financiado «exclusivamente para SARS Cov2».
- Las descripciones se dejan como se leyeron, sin las rayas de relleno, y uniendo las que
  siguen en el renglón de abajo. Pueden traer errores de lectura («lilOPSIA» por
  «BIOPSIA»): para afirmar una cobertura manda el código, nunca la descripción.
- Cada código lleva la página de la resolución donde está.
- Se cruza contra la tabla CUPS-SOAT del motor: lo que no aparece ahí se cuenta para
  revisar (esa tabla no trae todos los CUPS, así que no es un error por sí solo).

Uso (en el contenedor, donde está pdftotext; el resultado se versiona):
    python tools/leer_anexos_res2765.py --pdf R_MSPS_2765_2025.pdf --guardar
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "app" / "data"
SALIDA_ANEXO_2 = DATOS / "pbs_res2765_2025_anexo2.json"
SALIDA_ANEXO_3 = DATOS / "pbs_res2765_2025_anexo3.json"
FUENTE = "https://normograma.com/documentospdf/PDF/R_MSPS_2765_2025.pdf"
NORMA = "Resolución 2765 del 30 de diciembre de 2025 del Ministerio de Salud y Protección Social"
RIGE = "2026-01-01"

# Un dígito del escaneo: a veces sale como letra («29.6.S.» es 29.6.5; «B3.9.9.», 83.9.9).
_D = r"[0-9SOoIlB]"
_SEP = r"\s*[.,;:]\s*"
# «01.0.1.», «01,0.1.», «09.0.1 .», «79.1.9;», con o sin la descripción a la derecha.
# A la izquierda, el escaneo a veces pega rayas o comillas («__ 49.2.1.     ANOSCOPIA»).
_ANTES = r"^[\s_|'\"•]*"
_CATEGORIA = re.compile(rf"{_ANTES}({_D}{_D}){_SEP}({_D}){_SEP}({_D})\s*[.,;:]?(?:\s+(\S.*))?\s*$")
# «90.1.0.01», «04.0.3.02», con o sin la descripción a la derecha.
_CODIGO = re.compile(
    rf"{_ANTES}({_D}{_D}){_SEP}({_D}){_SEP}({_D}){_SEP}({_D}{_D})\s*[.,;:]?(?:\s+(\S.*))?\s*$"
)
_LETRA_A_DIGITO = str.maketrans({"S": "5", "O": "0", "o": "0", "I": "1", "l": "1", "B": "8"})
_PAGINA = re.compile(r"P[áa]gina\s+(\d{1,3})\s+de\s+151", re.IGNORECASE)
_NOTA = re.compile(r"^\s*Nota\s*:", re.IGNORECASE)
# La nota de «salvo» lo dice en sus primeros renglones; a veces el escaneo la parte en tres.
_SALVO = re.compile(r"\bsalvo\b", re.IGNORECASE)
# Un renglón de texto con un código adentro, en sus primeras letras: un código que no entró.
_CODIGO_ADENTRO = re.compile(r"\d{2}\s*[.,]\s*\d\s*[.,]\s*\d\b")
_NOTA_CATEGORIA = re.compile(
    r"Categor[íi]a\s*\(\s*(\d{2})\s*[.,]\s*(\d)\s*[.,]\s*(\d)\s*[.,]?\s*\)"
)
_RELLENO = re.compile(r"_{2,}.*$|\s{3,}_+.*$")
_DE_LA_PAGINA = (
    re.compile(r"RESOLUCI[ÓO]N\s+N[ÚU]MERO", re.IGNORECASE),
    re.compile(r"Continuaci[óo]n de la Resoluci[óo]n", re.IGNORECASE),
    re.compile(r"financiados con recursos de la Unidad de Pago por Capitaci[óo]n", re.IGNORECASE),
    re.compile(r"^\s*C[ÓO]DIGO\s+DESCRIPCI[ÓO]N\s*$", re.IGNORECASE),
    re.compile(r"^\s*ANEXO\s+No\.", re.IGNORECASE),
    re.compile(r"^\s*LISTADO DE PROCEDIMIENTOS", re.IGNORECASE),
    re.compile(r"^\s*LA\s*UPC\s*$", re.IGNORECASE),
    re.compile(r"^\s*Subcategor[íi]as?\s*$", re.IGNORECASE),
)
#: Los dígitos que el escaneo confunde entre sí (visto en este PDF: 5↔6, 3↔8, 6↔8, 5↔8).
_CONFUSIONES = {
    "0": "689",
    "1": "47",
    "2": "7",
    "3": "58",
    "4": "1",
    "5": "368",
    "6": "058",
    "7": "12",
    "8": "0356",
    "9": "04",
}


class SinTexto(Exception):
    """No se pudo sacar el texto del PDF."""


@dataclass
class Lectura:
    categorias: dict = field(default_factory=dict)  # «04.0.3» → {descripcion, pagina, salvo}
    codigos: dict = field(default_factory=dict)  # «90.1.0.01» → {descripcion, pagina}
    paginas: list = field(default_factory=list)
    descartados: list = field(default_factory=list)  # renglones con forma de código que no entraron
    repetidos: list = field(default_factory=list)
    correcciones: list = field(default_factory=list)  # (leído, corregido, por qué)
    dudosos: list = field(default_factory=list)  # (leído, por qué), sin corregir
    avisos: list = field(default_factory=list)  # (código, qué pasa), para que lo vea alguien


def texto_del_pdf(pdf: Path) -> str:
    try:
        r = subprocess.run(
            ["pdftotext", "-layout", str(pdf), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=300,
        )
    except FileNotFoundError as e:
        raise SinTexto("Falta pdftotext (poppler-utils) en este equipo.") from e
    if r.returncode != 0 or not r.stdout.strip():
        raise SinTexto(f"pdftotext no pudo leer {pdf.name}: {r.stderr.strip()[:200]}")
    return r.stdout


def _limpia(descripcion: Optional[str]) -> str:
    texto = _RELLENO.sub("", descripcion or "").strip()
    return re.sub(r"\s{2,}", " ", texto).strip(" _\"'|")


def _es_de_la_pagina(renglon: str) -> bool:
    return any(p.search(renglon) for p in _DE_LA_PAGINA)


def _tramo(texto: str, desde: str, hasta: Optional[str]) -> list[str]:
    """Los renglones entre el título de un anexo y el del siguiente."""
    renglones = texto.splitlines()
    inicio = next(i for i, r in enumerate(renglones) if re.search(desde, r))
    fin = len(renglones)
    if hasta:
        fin = next(
            i for i, r in enumerate(renglones[inicio + 1 :], inicio + 1) if re.search(hasta, r)
        )
    # La página donde empieza: el último «Página N de 151» antes del título.
    pagina = None
    for r in renglones[: inicio + 1]:
        m = _PAGINA.search(r)
        if m:
            pagina = int(m.group(1))
    return [f"\x00PAGINA {pagina}"] + renglones[inicio:fin] if pagina else renglones[inicio:fin]


def _llave(partes) -> str:
    return ".".join(p.translate(_LETRA_A_DIGITO) for p in partes)


@dataclass
class _Renglon:
    tipo: str  # «codigo», «categoria», «texto», «nota», «salvo», «condicion»
    llave: str = ""
    texto: str = ""
    pagina: Optional[int] = None
    nota_de: Optional[str] = None  # la categoría de la nota que lo contiene


def _nota(renglones: list[str], i: int, salida: list[_Renglon], lectura: Lectura, pagina):
    """Una nota: la de «salvo» de una categoría o la condición del código de arriba.

    Devuelve las categorías a las que puede pertenecer una subcategoría de la nota: la que
    la nota nombra y la que está arriba. Una condición no abre nota (devuelve ())."""
    renglon = renglones[i]
    arriba = next((r for r in reversed(salida) if r.tipo in ("codigo", "categoria")), None)
    seguidos = " ".join(renglones[i : i + 3])
    if not _SALVO.search(seguidos):
        llave = arriba.llave if arriba else ""
        texto = _limpia(re.sub(r"^\s*Nota\s*:\s*", "", renglon, flags=re.IGNORECASE))
        salida.append(_Renglon("condicion", llave, texto, pagina))
        if not llave or not texto.endswith("."):
            lectura.avisos.append((llave, f"nota de condición para revisar: «{texto}»"))
        return ()
    m = _NOTA_CATEGORIA.search(seguidos)
    nombrada = ".".join(m.groups()) if m else None
    ultima = next((r.llave for r in reversed(salida) if r.tipo == "categoria"), None)
    salida.append(_Renglon("nota", nombrada or ultima or "", renglon.strip(), pagina))
    if nombrada and ultima and nombrada != ultima:
        lectura.avisos.append(
            (
                ultima,
                f"la nota de esta categoría nombra la {nombrada}; cada subcategoría de la "
                "nota va a la categoría de su propio código",
            )
        )
    return tuple(c for c in (nombrada, ultima) if c)


def _clasificar(renglones: list[str], lectura: Lectura) -> list[_Renglon]:
    """Cada renglón con lo que es; sin encabezados de página ni renglones vacíos."""
    salida: list[_Renglon] = []
    pagina: Optional[int] = None
    en_nota: tuple[str, ...] = ()
    for i, renglon in enumerate(renglones):
        if renglon.startswith("\x00PAGINA "):
            pagina = int(renglon.split()[1])
            lectura.paginas.append(pagina)
            continue
        m = _PAGINA.search(renglon)
        if m:
            pagina = int(m.group(1))
            if pagina not in lectura.paginas:
                lectura.paginas.append(pagina)
            continue
        if not renglon.strip() or _es_de_la_pagina(renglon):
            continue
        if _NOTA.search(renglon):
            en_nota = _nota(renglones, i, salida, lectura, pagina)
            continue
        m = _CODIGO.match(renglon)
        if m:
            llave = _llave(m.groups()[:4])
            if llave[:6] in en_nota:
                salida.append(_Renglon("salvo", llave, _limpia(m.group(5)), pagina, llave[:6]))
                continue
            en_nota = ()
            salida.append(_Renglon("codigo", llave, _limpia(m.group(5)), pagina))
            continue
        m = _CATEGORIA.match(renglon)
        if m:
            en_nota = ()
            salida.append(
                _Renglon("categoria", _llave(m.groups()[:3]), _limpia(m.group(4)), pagina)
            )
            continue
        if _CODIGO_ADENTRO.search(renglon[:20]):
            lectura.descartados.append(renglon.strip()[:80])
            continue
        if en_nota:
            continue  # el resto de la nota («Subcategorías»…), que no es una descripción
        salida.append(_Renglon("texto", texto=_limpia(renglon), pagina=pagina))
    return salida


def _descripciones(renglones: list[_Renglon]) -> list[_Renglon]:
    """La descripción de cada código, con los renglones de texto que le tocan.

    El escaneo centra el código en su celda: si la descripción ocupa dos renglones, el
    código queda solo, entre los dos. Por eso un código sin texto se lleva el renglón de
    arriba y el de abajo; los demás renglones sueltos siguen al código de arriba."""
    codigos = [r for r in renglones if r.tipo in ("codigo", "categoria")]
    dueno: dict[int, int] = {}  # índice del renglón de texto → índice del código
    for i, r in enumerate(renglones):
        if r.tipo not in ("codigo", "categoria") or r.texto:
            continue
        if i > 0 and renglones[i - 1].tipo == "texto" and (i - 1) not in dueno:
            dueno[i - 1] = i
        if i + 1 < len(renglones) and renglones[i + 1].tipo == "texto":
            dueno[i + 1] = i
    actual: Optional[int] = None
    for i, r in enumerate(renglones):
        if r.tipo in ("codigo", "categoria"):
            actual = i
        elif r.tipo == "texto" and i not in dueno and actual is not None:
            dueno[i] = actual
        elif r.tipo in ("nota", "salvo", "condicion"):
            actual = None
    partes: dict[int, list[str]] = {}
    for t, c in sorted(dueno.items()):
        partes.setdefault(c, [])
        if t < c:
            partes[c].insert(0, renglones[t].texto)
        else:
            partes[c].append(renglones[t].texto)
    for c, extra in partes.items():
        r = renglones[c]
        if r.texto:
            r.texto = " ".join([r.texto] + extra).strip()
        else:
            r.texto = " ".join(extra).strip()
    return codigos


def _orden(llave: str) -> tuple[int, ...]:
    return tuple(int(p) for p in llave.split("."))


def _creciente(llaves: list[str]) -> set[int]:
    """Los índices de la subsecuencia creciente más larga: los códigos en su sitio."""
    import bisect

    colas: list[tuple] = []
    indices: list[int] = []
    previo = [-1] * len(llaves)
    for i, k in enumerate(llaves):
        clave = _orden(k)
        j = bisect.bisect_left(colas, clave)
        if j == len(colas):
            colas.append(clave)
            indices.append(i)
        else:
            colas[j] = clave
            indices[j] = i
        previo[i] = indices[j - 1] if j > 0 else -1
    en_su_sitio = set()
    i = indices[-1] if indices else -1
    while i != -1:
        en_su_sitio.add(i)
        i = previo[i]
    return en_su_sitio


def _candidatos(llave: str) -> list[str]:
    digitos = llave.replace(".", "")
    salida = []
    for i, d in enumerate(digitos):
        for otro in _CONFUSIONES.get(d, ""):
            cambiado = digitos[:i] + otro + digitos[i + 1 :]
            partes = (
                [cambiado[:2], cambiado[2], cambiado[3]]
                if len(cambiado) == 4
                else [cambiado[:2], cambiado[2], cambiado[3], cambiado[4:]]
            )
            salida.append(".".join(partes))
    return salida


def _palabras(texto: str) -> set[str]:
    import unicodedata

    plano = unicodedata.normalize("NFKD", texto.upper()).encode("ascii", "ignore").decode()
    return {p for p in re.findall(r"[A-Z]{5,}", plano)}


def _parecido(texto: str, llave: str, cups: dict) -> int:
    """Cuántas palabras comparte la descripción leída con las de la tabla CUPS."""
    prefijo = llave.replace(".", "")
    nuestras = _palabras(texto)
    return max(
        (
            len(nuestras & _palabras(v[0].get("desc_cups", "")))
            for k, v in cups.items()
            if k.startswith(prefijo) and v
        ),
        default=0,
    )


def _en_cups(llave: str, cups: dict) -> bool:
    """La categoría tiene algún CUPS en la tabla; el código completo está en ella."""
    digitos = llave.replace(".", "")
    if len(digitos) == 6:
        return digitos in cups
    return any(k.startswith(digitos) for k in cups)


def _corregir(codigos: list[_Renglon], cups: dict, lectura: Lectura) -> None:
    """Corrige los dígitos mal leídos, con el orden del anexo y la tabla CUPS.

    El anexo va de menor a mayor. Los códigos que están en la tabla CUPS y siguen ese orden
    son el esqueleto. Un código fuera de orden, repetido o que no está en la tabla se
    cambia solo si hay un único candidato seguro: el mismo código con un dígito de los que
    el escaneo confunde, que quepa entre sus vecinos y que esté en la tabla. Si no, se deja
    como se leyó y queda en la lista para revisar."""
    if not codigos:
        return
    conocidos = [i for i, r in enumerate(codigos) if _en_cups(r.llave, cups)]
    esqueleto = {conocidos[i] for i in _creciente([codigos[i].llave for i in conocidos])}
    vistos: set[str] = set()
    antes: tuple = ()
    for i, r in enumerate(codigos):
        propio = _orden(r.llave)
        despues = next(
            (_orden(codigos[j].llave) for j in range(i + 1, len(codigos)) if j in esqueleto),
            (99, 9, 9, 99),
        )
        nuevo_ok = r.llave not in vistos and antes < propio <= despues
        if (i in esqueleto and r.llave not in vistos) or (nuevo_ok and _en_cups(r.llave, cups)):
            vistos.add(r.llave)
            antes = propio
            continue
        posibles = [
            c
            for c in _candidatos(r.llave)
            if antes < _orden(c) < despues and c not in vistos and _en_cups(c, cups)
        ]
        if len(posibles) > 1:
            puntos = {c: _parecido(r.texto, c, cups) for c in posibles}
            mejor = max(puntos.values())
            posibles = [c for c in posibles if puntos[c] == mejor and mejor > 0]
        if len(posibles) == 1:
            nuevo = posibles[0]
            lectura.correcciones.append(
                (
                    r.llave,
                    nuevo,
                    "fuera de orden, repetido o sin CUPS; el único que cabe y está en CUPS",
                )
            )
            r.llave = nuevo
        elif nuevo_ok:
            lectura.dudosos.append((r.llave, "no está en la tabla CUPS-SOAT; se deja como se leyó"))
        else:
            motivo = "repetido" if r.llave in vistos else "fuera de orden"
            lectura.dudosos.append((r.llave, f"{motivo}; sin un candidato seguro"))
        vistos.add(r.llave)
        antes = max(antes, _orden(r.llave))


def leer(renglones: list[str], cups: Optional[dict] = None) -> Lectura:
    """Lee un anexo: categorías (Anexo 2) y códigos completos (Anexo 3 y las excepciones)."""
    lectura = Lectura()
    todos = _clasificar(renglones, lectura)
    codigos = _descripciones(todos)
    if cups is not None:
        _corregir(codigos, cups, lectura)
    for r in todos:
        if r.tipo == "categoria":
            if r.llave in lectura.categorias:
                lectura.repetidos.append(r.llave)
            previa = lectura.categorias.get(r.llave, {})
            lectura.categorias[r.llave] = {"descripcion": r.texto, "pagina": r.pagina}
            if previa.get("salvo"):
                lectura.categorias[r.llave]["salvo"] = previa["salvo"]
        elif r.tipo == "codigo":
            if r.llave in lectura.codigos:
                lectura.repetidos.append(r.llave)
            lectura.codigos[r.llave] = {"descripcion": r.texto, "pagina": r.pagina}
        elif r.tipo == "salvo":
            categoria = lectura.categorias.setdefault(
                r.nota_de, {"descripcion": "", "pagina": r.pagina}
            )
            categoria.setdefault("salvo", {})[r.llave] = r.texto
        elif r.tipo == "condicion" and r.llave:
            donde = lectura.codigos if r.llave.count(".") == 3 else lectura.categorias
            if r.llave in donde:
                donde[r.llave]["condicion"] = r.texto
    return lectura


def cups_conocidos() -> dict:
    """Los CUPS de seis cifras de la tabla CUPS-SOAT del motor, con su descripción."""
    ruta = DATOS / "cups_soat_homologacion.json.gz"
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        return json.load(f).get("cups_a_soat", {})


def sin_puntos(llave: str) -> str:
    return llave.replace(".", "")


def revisar(anexo2: Lectura, anexo3: Lectura, conocidos) -> dict:
    """Lo que no se encuentra en la tabla CUPS-SOAT, para revisarlo a mano."""
    prefijos = {c[:4] for c in conocidos}
    return {
        "categorias_sin_cups": sorted(
            k for k in anexo2.categorias if sin_puntos(k) not in prefijos
        ),
        "codigos_sin_cups": sorted(k for k in anexo3.codigos if sin_puntos(k) not in conocidos),
        "salvo_sin_cups": sorted(
            s
            for c in anexo2.categorias.values()
            for s in c.get("salvo", {})
            if sin_puntos(s) not in conocidos
        ),
    }


def _metadatos(anexo: str, lectura: Lectura, nota: str) -> dict:
    return {
        "norma": NORMA,
        "anexo": anexo,
        "rige": RIGE,
        "fuente": (
            "Copia escaneada y firmada de la resolución, con sus cuatro anexos (151 páginas), "
            f"publicada en {FUENTE}. Texto del reconocimiento de caracteres que trae el PDF, "
            f"páginas {min(lectura.paginas or [0])} a {max(lectura.paginas or [0])}."
        ),
        "leido": date.today().isoformat(),
        "advertencia": (
            "Los códigos se limpiaron (comas por puntos, espacios sobrantes). Las descripciones "
            "se dejaron como se leyeron y pueden traer errores del reconocimiento de caracteres: "
            "para afirmar una cobertura manda el código. " + nota
        ),
    }


def a_json(anexo2: Lectura, anexo3: Lectura) -> tuple[dict, dict]:
    dos = _metadatos(
        "Anexo 2: Listado de procedimientos en salud financiados con recursos de la UPC",
        anexo2,
        "Cada categoría cubre todos sus procedimientos, salvo las subcategorías de su nota "
        "(«salvo»), que no están financiadas con recursos de la UPC, y las de un ámbito "
        "diferente al de salud (artículo 6, parágrafo 1).",
    )
    dos["correcciones"] = [
        {"leido": a, "corregido": b, "por": c} for a, b, c in anexo2.correcciones
    ]
    # En el Anexo 2, un código completo solo va en la nota de su categoría. Uno suelto no se
    # sabe qué es: no se pierde callado.
    sueltos = [(k, "código completo fuera de la nota de su categoría") for k in anexo2.codigos]
    dos["para_revisar"] = [
        {"codigo": a, "por": b} for a, b in anexo2.dudosos + anexo2.avisos + sueltos
    ] + [{"renglon": d, "por": "forma de código que no entró"} for d in anexo2.descartados]
    dos["categorias"] = dict(sorted(anexo2.categorias.items()))
    tres = _metadatos(
        "Anexo 3: Listado de procedimientos de laboratorio clínico financiados con recursos de "
        "la UPC",
        anexo3,
        "Cada código es un procedimiento de laboratorio financiado con recursos de la UPC; "
        "si trae «condicion», solo con esa condición (la nota del anexo).",
    )
    tres["correcciones"] = [
        {"leido": a, "corregido": b, "por": c} for a, b, c in anexo3.correcciones
    ]
    tres["para_revisar"] = [{"codigo": a, "por": b} for a, b in anexo3.dudosos + anexo3.avisos] + [
        {"renglon": d, "por": "forma de código que no entró"} for d in anexo3.descartados
    ]
    tres["procedimientos"] = dict(sorted(anexo3.codigos.items()))
    return dos, tres


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    origen = parser.add_mutually_exclusive_group(required=True)
    origen.add_argument("--pdf", type=Path, help="la resolución en PDF (con su texto)")
    origen.add_argument("--texto", type=Path, help="el texto ya sacado con pdftotext -layout")
    parser.add_argument("--guardar", action="store_true", help="escribe los dos JSON en app/data")
    args = parser.parse_args(argv)
    try:
        texto = texto_del_pdf(args.pdf) if args.pdf else args.texto.read_text(encoding="utf-8")
    except (SinTexto, OSError) as e:
        print(f"No se pudo leer: {e}")
        return 2
    cups = cups_conocidos()
    anexo2 = leer(_tramo(texto, r"ANEXO\s+No\.\s*2", r"ANEXO\s+No\.\s*3"), cups)
    anexo3 = leer(_tramo(texto, r"ANEXO\s+No\.\s*3", r"ANEXO\s+No\.\s*4"), cups)
    revision = revisar(anexo2, anexo3, cups)
    salvo = sum(len(c.get("salvo", {})) for c in anexo2.categorias.values())
    print(
        f"Anexo 2: {len(anexo2.categorias)} categorías, {salvo} subcategorías que no van "
        f"(páginas {min(anexo2.paginas)} a {max(anexo2.paginas)}).\n"
        f"Anexo 3: {len(anexo3.codigos)} procedimientos de laboratorio "
        f"(páginas {min(anexo3.paginas)} a {max(anexo3.paginas)}).\n"
        f"Renglones con forma de código que no entraron: "
        f"{len(anexo2.descartados) + len(anexo3.descartados)}. Repetidos: "
        f"{len(anexo2.repetidos) + len(anexo3.repetidos)}.\n"
        f"Corregidos por el orden y la tabla CUPS: {len(anexo2.correcciones) + len(anexo3.correcciones)}; "
        f"dudosos: {len(anexo2.dudosos) + len(anexo3.dudosos)}.\n"
        f"Avisos de las notas: {len(anexo2.avisos) + len(anexo3.avisos)}; códigos completos "
        f"sueltos en el Anexo 2: {len(anexo2.codigos)}.\n"
        f"Para revisar contra la tabla CUPS-SOAT: {len(revision['categorias_sin_cups'])} "
        f"categorías, {len(revision['codigos_sin_cups'])} códigos de laboratorio y "
        f"{len(revision['salvo_sin_cups'])} subcategorías."
    )
    if not args.guardar:
        return 0
    dos, tres = a_json(anexo2, anexo3)
    SALIDA_ANEXO_2.write_text(
        json.dumps(dos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    SALIDA_ANEXO_3.write_text(
        json.dumps(tres, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"Guardado: {SALIDA_ANEXO_2.name} y {SALIDA_ANEXO_3.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
