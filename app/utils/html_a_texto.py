"""Conversión de dictámenes HTML a texto plano legible.

Los dictámenes se guardan como HTML (tabla de cabecera CÓDIGO GLOSA /
VALOR OBJETADO / CÓDIGO RESPUESTA + bloques de argumentación con
estilos inline). Ese HTML es correcto para la UI, pero cuando se vuelca
a una celda de Excel (columna RESPUESTA IA del Excel-respuesta, columna
"Dictamen HUS" del export de historial) o a un PDF radicable, el gestor
recibía `<table border="1" style=...>` literal — inservible.

Este módulo es la única fuente de verdad para esa conversión:

  - `dictamen_a_texto_plano(html)` → texto limpio con saltos de línea
    sensatos. Las tablas se convierten a líneas legibles tipo
    "CÓDIGO GLOSA: TA0801 | VALOR OBJETADO: $36.402 | CÓDIGO RESPUESTA:
    RE9901". Idempotente: texto ya plano pasa sin romperse.
  - `tabla_a_filas(html_tabla)` → matriz de celdas de texto (la usa el
    PDF radicable para reconstruir la tabla de cabecera en reportlab).
  - `extraer_tabla_cabecera(html)` → (filas, html_sin_esa_tabla) para
    render estructurado de la primera tabla del dictamen.
"""

import html as _html
import re

__all__ = [
    "dictamen_a_texto_plano",
    "tabla_a_filas",
    "extraer_tabla_cabecera",
    "quitar_cuadros_de_trabajo",
]

PAT_TABLE = re.compile(r"<table[^>]*>.*?</table>", re.IGNORECASE | re.DOTALL)
_PAT_TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
_PAT_CELDA = re.compile(r"<(td|th)[^>]*>(.*?)</\1>", re.IGNORECASE | re.DOTALL)
# Ronda 30: solo tags reales (</?letra...>) y comentarios. Antes r"<[^>]+>"
# borraba "es < 5% del total y la estancia fue > 20 dias" (todo lo que
# quedaba entre un '<' y un '>' de comparadores) del dictamen.
_PAT_TAG = re.compile(r"</?[A-Za-z][^>]*>|<!--.*?-->", re.DOTALL)


# ── Los cuadros que son para el auditor y NO para la entidad ────────────────
#
# 21-09-2026. El motor antepone al dictamen unos recuadros de colores con
# avisos para quien lo revisa: el cruce de la tarifa contra el contrato, y las
# alarmas de conceptos sin responder, clausulas sin responder, defensa clinica
# debil y entidad corregida. En pantalla estan perfectos. El problema es que
# viven DENTRO del campo `dictamen`, y el PDF radicable imprime ese campo tal
# cual: se comprobo abriendo el PDF generado y leyendole el texto.
#
# Lo que la entidad leia, con la firma del hospital encima:
#
#   «Conceptos de la glosa SIN responder (la EPS los daria por aceptados)»
#   «Clausulas del contrato SIN responder (el silencio equivale a concesion
#    tacita)»
#   «Defensa clinica debil»
#   «Recomendacion: ... la glosa es INJUSTIFICADA» — una maquina aconsejando
#   «Fuente: PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX» — el
#    nombre de nuestro Excel interno
#
# Son tres cosas distintas y las tres son malas: entregarle al pagador nuestra
# deliberacion interna, confesarle por escrito que hay concesion tacita, y
# firmar como hospital el consejo de un programa. El exportador a DGH ya los
# quitaba (`_HEADERS_BASURA` en exportar_dgh.py); el PDF no.
#
# Se borra el recuadro COMPLETO contando la anidacion de <div>, no con un
# recorte por caracteres: un corte a ciegas parte el escrito a la mitad, que
# es el defecto que se arreglo el 17-09 en la red de las clausulas.
_CUADROS_DE_TRABAJO = (
    "tarifa pactada encontrada",
    "conceptos de la glosa sin responder",
    "cláusulas del contrato sin responder",
    "clausulas del contrato sin responder",
    "defensa clínica débil",
    "defensa clinica debil",
    "entidad pagadora corregida",
    # 28-09-2026 — el aviso del freno de la observación es para el auditor. La
    # revisión del cambio lo encontró dentro de la celda del Excel radicable.
    "el escrito no habla de lo que la entidad pidió",
    "el escrito no habla de lo que la entidad pidio",
)
_PAT_DIV = re.compile(r"<div\b[^>]*>|</div\s*>", re.IGNORECASE)
_PAT_DIV_ABRE = re.compile(r"<div\b[^>]*>", re.IGNORECASE)


def _fin_del_div(html: str, inicio: int) -> int | None:
    """Posicion siguiente al </div> que cierra el <div> abierto en `inicio`."""
    profundidad = 0
    for m in _PAT_DIV.finditer(html, inicio):
        if m.group(0).lstrip("<").startswith("/"):
            profundidad -= 1
            if profundidad == 0:
                return m.end()
        else:
            profundidad += 1
    return None


# Señales de que un bloque ES el escrito, no un recuadro. Importan porque si
# un aviso quedara ANIDADO dentro del dictamen, el bloque de afuera también
# contendría la marca y borrarlo se llevaría la respuesta entera. Cuando el
# bloque trae el escrito, no se borra: se mira adentro.
_SENALES_DEL_ESCRITO = (
    "código glosa",
    "codigo glosa",
    "argumentación",
    "argumentacion",
)


def _texto_plano_de(bloque: str) -> str:
    return _PAT_TAG.sub(" ", bloque).lower()


def _tiene_marca_de_cuadro(bloque: str) -> bool:
    texto = _texto_plano_de(bloque)
    return any(marca in texto for marca in _CUADROS_DE_TRABAJO)


def _contiene_el_escrito(bloque: str) -> bool:
    texto = _texto_plano_de(bloque)
    return any(senal in texto for senal in _SENALES_DEL_ESCRITO)


def quitar_cuadros_de_trabajo(html: str) -> str:
    """Quita del dictamen los recuadros internos, dejando intacto el escrito.

    Se usa en los documentos que SALEN del hospital. En pantalla no: ahi los
    avisos son justamente lo que el auditor necesita ver antes de radicar.
    """
    if not html or not any(m in html.lower() for m in _CUADROS_DE_TRABAJO):
        return html
    partes: list[str] = []
    i, n = 0, len(html)
    while i < n:
        m = _PAT_DIV_ABRE.search(html, i)
        if not m:
            partes.append(html[i:])
            break
        fin = _fin_del_div(html, m.start())
        if fin is None:  # <div> sin cerrar: no se adivina donde termina
            partes.append(html[i:])
            break
        bloque = html[m.start() : fin]
        if not _tiene_marca_de_cuadro(bloque):
            partes.append(html[i:fin])  # nada que buscar acá adentro
            i = fin
        elif _contiene_el_escrito(bloque):
            # Trae la marca PERO también el escrito: es el dictamen con un
            # aviso adentro. Se conserva la apertura y se mira lo de adentro,
            # en vez de borrar la respuesta entera.
            partes.append(html[i : m.end()])
            i = m.end()
        else:
            partes.append(html[i : m.start()])
            i = fin
    return "".join(partes).strip()


def _texto_celda(html_celda: str) -> str:
    """Texto plano de una celda: tags fuera, entities decodificadas,
    espacios colapsados (los <br> internos pasan a espacio simple)."""
    txt = re.sub(r"<br\s*/?>", " ", html_celda or "", flags=re.IGNORECASE)
    txt = _PAT_TAG.sub(" ", txt)
    txt = _html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def tabla_a_filas(html_tabla: str) -> list[list[str]]:
    """Convierte un `<table>...</table>` en matriz de celdas de texto.

    Filas sin ninguna celda con contenido se descartan (separadores
    visuales, filas de línea decorativa, etc.).
    """
    filas: list[list[str]] = []
    for m in _PAT_TR.finditer(html_tabla or ""):
        celdas = [_texto_celda(c) for _tag, c in _PAT_CELDA.findall(m.group(1))]
        if any(celdas):
            filas.append(celdas)
    return filas


def _primera_fila_es_encabezado(html_tabla: str) -> bool:
    """True si la primera <tr> con contenido usa celdas <th>."""
    for m in _PAT_TR.finditer(html_tabla or ""):
        celdas = _PAT_CELDA.findall(m.group(1))
        if not celdas:
            continue
        if any(_texto_celda(c) for _tag, c in celdas):
            return any(tag.lower() == "th" for tag, _c in celdas)
    return False


def _tabla_a_lineas(html_tabla: str) -> str:
    """Tabla HTML → líneas de texto legibles.

    Si la primera fila son encabezados (<th>), cada fila de datos sale
    como "HEADER1: valor1 | HEADER2: valor2 | ...". Filas con distinto
    número de celdas (p. ej. la fila de trazabilidad con colspan=3)
    salen como línea propia con sus celdas unidas por " | ".
    """
    filas = tabla_a_filas(html_tabla)
    if not filas:
        return ""
    encabezados: list[str] | None = None
    datos = filas
    if _primera_fila_es_encabezado(html_tabla) and len(filas) >= 2:
        encabezados = filas[0]
        datos = filas[1:]
    lineas = []
    for fila in datos:
        celdas = [c for c in fila if c]
        if encabezados and len(fila) == len(encabezados):
            lineas.append(" | ".join(f"{h}: {v}" for h, v in zip(encabezados, fila) if v))
        elif celdas:
            lineas.append(" | ".join(celdas))
    return "\n".join(lineas)


def extraer_tabla_cabecera(html: str) -> tuple[list[list[str]] | None, str]:
    """Separa la PRIMERA tabla del dictamen (la cabecera CÓDIGO GLOSA /
    VALOR OBJETADO / CÓDIGO RESPUESTA) del resto del HTML.

    Devuelve (filas_de_la_tabla | None, html_restante). Si no hay tabla
    o la primera tabla no parece la cabecera, devuelve (None, html).
    """
    if not html:
        return None, ""
    m = PAT_TABLE.search(html)
    if not m:
        return None, html
    filas = tabla_a_filas(m.group(0))
    texto_tabla = " ".join(" ".join(f) for f in filas).upper()
    if "CÓDIGO GLOSA" not in texto_tabla and "CODIGO GLOSA" not in texto_tabla:
        return None, html
    resto = html[: m.start()] + html[m.end() :]
    return filas, resto


def dictamen_a_texto_plano(contenido) -> str:
    """HTML del dictamen → texto plano con saltos de línea sensatos.

    - Tablas → líneas legibles ("CÓDIGO GLOSA: TA0801 | VALOR OBJETADO:
      $36.402 | CÓDIGO RESPUESTA: RE9901").
    - <br>, </p>, </div>, </li>, </h*> → saltos de línea.
    - <li> → viñeta "• ".
    - Resto de tags eliminados, entities decodificadas.
    - Idempotente: texto sin tags HTML pasa sin alterarse (más allá de
      trim de espacios en los extremos).
    """
    if not contenido:
        return ""
    texto = str(contenido)
    if "<" not in texto:
        # Ya es texto plano — no tocar (idempotencia).
        return texto.strip()

    # 1. Tablas → líneas legibles (antes de tocar el resto de tags).
    texto = PAT_TABLE.sub(lambda m: "\n" + _tabla_a_lineas(m.group(0)) + "\n", texto)

    # 2. Tags estructurales → saltos de línea / viñetas.
    texto = re.sub(r"<br\s*/?>", "\n", texto, flags=re.IGNORECASE)
    texto = re.sub(
        r"</(p|div|section|article|h[1-6]|li|ul|ol|tr)>", "\n", texto, flags=re.IGNORECASE
    )
    texto = re.sub(r"<li[^>]*>", "• ", texto, flags=re.IGNORECASE)

    # 3. Resto de tags fuera + entities decodificadas.
    texto = _PAT_TAG.sub(" ", texto)
    texto = _html.unescape(texto)

    # 4. Normalizar espacios: colapsar horizontales, limpiar bordes de
    #    línea, máximo un renglón en blanco seguido.
    texto = texto.replace("\xa0", " ")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r" ?\n ?", "\n", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()
