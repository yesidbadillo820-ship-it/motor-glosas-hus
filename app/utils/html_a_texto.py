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
  - `extracto_del_dictamen(html, largo)` → el comienzo del escrito en un
    renglón de texto, para mostrar un dictamen de muestra (los «Casos
    similares» del asistente). Recorta el TEXTO, nunca el HTML.
"""

import html as _html
import re

__all__ = [
    "dictamen_a_texto_plano",
    "tabla_a_filas",
    "extraer_tabla_cabecera",
    "quitar_cuadros_de_trabajo",
    "escrito_para_la_entidad",
    "extracto_del_dictamen",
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
    # 07-10-2026 — el recuadro de soportes cuando no hay expediente le pide al
    # auditor «antes de radicarlo, anexe la relación real de lo aportado»; el
    # de cuando el índice se está armando, que espere y vuelva a analizar.
    # Son para el auditor, no para la entidad.
    "relación de soportes — por verificar",
    "relación de soportes — el índice se está reconstruyendo",
    # 08-10-2026 (revisión del cambio del 07-10). Más recuadros que le hablan
    # al auditor y llegaban al papel de la entidad. El de la cuenta que
    # favorece a la entidad, además, le confesaba «el motor no recomienda
    # defender el 100 %».
    "la cuenta de la tarifa favorece a la entidad",
    "cobro doble señalado: lo decide el auditor",
    "aceptación parcial declarada en el texto de la glosa",
    "la glosa supera el valor facturado",
    "la cuenta soat del motor",
    "esto es una devolución, no una glosa",
    "no pudieron procesarse automáticamente",
    "escalado por quality gate",
    # La nota que acompaña a la relación de soportes cuando el auditor adjuntó
    # archivos: remite a «el aviso siguiente», que ya no sale.
    "el aviso siguiente es sobre el expediente",
    # 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-02): el aviso de
    # la orden «por su nombre» copiada es para el auditor.
    "el escrito repite una orden del motor",
    # 13-11-2026 (prueba y error de «Analizar glosa» con los escritos reales de
    # la quinta corrida). La familia «…: LO DECIDE EL AUDITOR» sale entera, por
    # el apellido. Arriba estaban dos («cobro doble señalado» y «la cuenta de la
    # tarifa favorece a la entidad», 08-10); después se agregaron cuatro sin
    # anotarlos: «DIFERENCIA DE CANTIDADES SEÑALADA» y «LO OBJETADO SUPERA LA
    # TARIFA DE REFERENCIA» (09-10), el de la ARL «… NO SE RELACIONA CON …»
    # (14-10) y «LA TARIFA DEPENDE DE LA FECHA DEL SERVICIO» (11-11). Llegaban al
    # PDF radicable, al Excel, al Formato DGH y a «Copiar texto», con «esa cifra
    # le da la razón a la entidad en parte… El motor no recomienda defender el
    # 100 %». Un recuadro nuevo de esa familia sale solo.
    "lo decide el auditor",
    # 26-11-2026 (MG-25, P-251): el título que tuvo hasta ese día el aviso de la
    # entidad sin contrato (`soat_sin_contrato.MARCA`). Los escritos guardados antes
    # lo traen, y no puede llegar al papel que se radica.
    "decida si acepta la diferencia con el soat en uvb",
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


def _marcas_del_motor() -> tuple[str, ...]:
    """Los títulos de los avisos con que el motor frena un escrito.

    07-10-2026. La lista de arriba tenía 9 títulos y el motor pega muchos más
    avisos («NO RADICAR TODAVÍA», «FALTA LA FECHA DEL SERVICIO…», «COMPLETE LA
    CUENTA DE TARIFA…», «NO SE IDENTIFICÓ LA ENTIDAD PAGADORA»): llegaban a la
    celda del Excel radicable que lee la entidad. Ahora se toman de la misma
    lista con que el motor decide el NO LISTO (`marcas_de_bloqueo`). Van los
    títulos y no los emojis sueltos: un «⚠» también lo trae el recuadro que
    lleva adentro el escrito.
    """
    try:
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO

        return tuple(m.lower() for m, _ in MARCAS_DE_BLOQUEO)
    except Exception:  # noqa: BLE001 — sin la lista, los recuadros de siempre
        return ()


def _tiene_marca_de_cuadro(bloque: str) -> bool:
    texto = _texto_plano_de(bloque)
    return any(marca in texto for marca in _CUADROS_DE_TRABAJO + _marcas_del_motor())


_EMOJIS_DE_AVISO = ("⛔", "⚠", "🚨")


def _sin_renglones_del_motor(html: str) -> str:
    """Quita los avisos del motor que viajan como texto suelto, sin recuadro.

    El motor pega muchos al final del dictamen, o del escrito, como párrafo de
    texto plano («\n\n⛔ NO RADICAR TODAVÍA: …», «\n\n⚠ ANTES DE RADICAR,
    LÉALO COMO EL AUDITOR…» con sus viñetas debajo): no están en un <div>, así
    que la búsqueda por recuadros no los veía. Se quita el párrafo que empieza
    con el emoji de un aviso, hasta la primera etiqueta HTML: lo que venga
    pegado detrás con etiquetas (otro recuadro, el cierre del escrito) se queda
    y lo resuelven los recuadros. Un párrafo que empieza con una etiqueta no se
    toca aunque adentro diga «⚠»: el recuadro de los conceptos sin responder
    va en el mismo renglón que la tabla del dictamen, y quitar el renglón se
    llevaba el escrito entero.
    """
    if not any(e in html for e in _EMOJIS_DE_AVISO):
        return html
    parrafos = html.split("\n\n")
    for i, parrafo in enumerate(parrafos):
        texto, etiqueta, resto = parrafo.partition("<")
        if texto.lstrip().startswith(_EMOJIS_DE_AVISO):
            parrafos[i] = etiqueta + resto
    return "\n\n".join(p for p in parrafos if p.strip())


# 08-10-2026 (revisión del cambio del 07-10). El escrito va en un <div> con
# «white-space:pre-wrap» (`_generar_dictamen_html` y `multi_codigo`), y ese div
# NO lleva «argumentación» ni «código glosa»: esas palabras están en el título
# de afuera. Con las marcas del freno en la lista, un escrito que decía «LA
# ENTIDAD AFIRMA SIN PROBAR…» (una marca) se borraba entero del papel. Un
# bloque que trae el escrito nunca se borra completo: se mira adentro.
_PAT_ESCRITO = re.compile(r"white-space\s*:\s*pre-wrap", re.IGNORECASE)


def _contiene_el_escrito(bloque: str) -> bool:
    if _PAT_ESCRITO.search(bloque):
        return True
    texto = _texto_plano_de(bloque)
    return any(senal in texto for senal in _SENALES_DEL_ESCRITO)


def quitar_cuadros_de_trabajo(html: str) -> str:
    """Quita del dictamen los recuadros internos, dejando intacto el escrito.

    Se usa en los documentos que SALEN del hospital. En pantalla no: ahi los
    avisos son justamente lo que el auditor necesita ver antes de radicar.
    """
    if not html:
        return html
    html = _sin_renglones_del_motor(html)
    if not any(m in html.lower() for m in _CUADROS_DE_TRABAJO + _marcas_del_motor()):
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


def quitar_recuadros_con_marcas(html: str, marcas) -> str:
    """Quita del dictamen solo los recuadros que traen alguna de `marcas`.

    26-11-2026 (P-256). Cuando el escrito cambia sin el análisis («Refinar», «Corregir a
    mano»), los recuadros de los frenos que se vuelven a mirar son del escrito de antes:
    se quitan esos, y la revisión pone los que salgan del escrito nuevo. Los demás se
    quedan. Nunca se quita un bloque que trae el escrito (`_contiene_el_escrito`), ni
    el <div> que cambian «Refinar» y «Corregir a mano» (`PATRON_DEL_ESCRITO`), aunque
    el gestor escriba en él la frase de un recuadro.
    """
    from app.services.escrito_del_dictamen import PATRON_DEL_ESCRITO

    marcas = [m.lower() for m in marcas if m]
    if not html or not marcas or not any(m in html.lower() for m in marcas):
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
        bajo = bloque.lower()
        if not any(mk in bajo for mk in marcas):
            partes.append(html[i:fin])
            i = fin
        elif _contiene_el_escrito(bloque) or PATRON_DEL_ESCRITO.match(bloque):
            partes.append(html[i : m.end()])
            i = m.end()
        else:
            partes.append(html[i : m.start()])
            i = fin
    return "".join(partes)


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


def extracto_del_dictamen(html, largo: int = 160) -> str:
    """El comienzo del escrito en un renglón de texto, para mostrar un dictamen de muestra.

    03-12-2026. La tarjeta «Asistente IA» de «Analizar glosa» mostraba en «Casos
    similares» los primeros 160 caracteres del campo `dictamen`, que es HTML. Lo que
    se leía era «<div style="background:#ede9fe;border-left:4px solid…» y no el
    dictamen (pantallazo de Yesid del 01-12-2026). Recortar el HTML deja etiquetas a
    medias y casi nada de texto: aquí se saca primero el texto y después se recorta.

    No lleva los recuadros de trabajo ni la tabla de cabecera (CÓDIGO GLOSA / VALOR
    OBJETADO / CÓDIGO RESPUESTA): en un caso similar el código es el mismo, y lo que
    se quiere ver es cómo se respondió. Si al quitarlos no queda nada, va el texto de
    lo que haya: un extracto vacío diría «sin dictamen», y sí lo hay.
    """
    if not html:
        return ""
    crudo = str(html)
    limpio = quitar_cuadros_de_trabajo(crudo) or crudo
    _, resto = extraer_tabla_cabecera(limpio)
    texto = dictamen_a_texto_plano(resto) or dictamen_a_texto_plano(limpio)
    texto = re.sub(r"\s+", " ", texto or dictamen_a_texto_plano(crudo)).strip()
    if len(texto) <= largo:
        return texto
    return texto[:largo].rstrip() + "…"


def escrito_para_la_entidad(html: str) -> str:
    """El escrito en texto, como se le puede pegar a la entidad (12-11-2026).

    Prueba y error de «Analizar glosa», punto 2. «Copiar texto» se llevaba al
    portapapeles todo lo que el dictamen muestra en pantalla: detrás del
    escrito iban «⛔ NO RADICAR TODAVÍA… este documento argumenta, pero no
    prueba», «⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD», con
    los flancos por los que la entidad lo tumbaría, y la nota «Verificar antes
    de radicar ante la EPS». Ese botón es para pegar la respuesta en el portal.

    Es la misma limpieza del PDF y del Excel radicables
    (`quitar_cuadros_de_trabajo`), más la nota del pie, que es un aviso para el
    gestor. Los renglones se conservan.
    """
    if not html:
        return ""
    from app.services import nota_del_pie

    limpio = nota_del_pie.quitar(quitar_cuadros_de_trabajo(str(html)))
    texto = nota_del_pie.quitar(dictamen_a_texto_plano(limpio))
    return re.sub(r"\n{3,}", "\n\n", texto).strip()
